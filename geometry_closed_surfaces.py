"""Native face exchange and sewing of explicitly supplied surfaces into one solid."""
import io
import math

from geometry_extrusion import backend


def face_brep(face):
    """Preserve exact native topology, without preview triangles or process-local IDs."""
    from OCP.BRepTools import BRepTools
    from OCP.TopTools import TopTools_FormatVersion_VERSION_3
    stream = io.BytesIO()
    BRepTools.Write_s(face, stream, False, False, TopTools_FormatVersion_VERSION_3)
    return stream.getvalue().decode('ascii')


def read_face(surface):
    from OCP.TopoDS import TopoDS_Shape, TopoDS
    from OCP.BRep import BRep_Builder
    from OCP.BRepTools import BRepTools
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.TopAbs import TopAbs_FACE
    data = surface.get('native_brep')
    if surface.get('status') != 'valid' or not isinstance(data, str) or not 0 < len(data) <= 2_000_000:
        raise ValueError('ClosedSurfaceSolid requires native face topology; preview meshes are insufficient')
    shape = TopoDS_Shape()
    try:
        BRepTools.Read_s(shape, io.BytesIO(data.encode('ascii')), BRep_Builder())
    except Exception as exc:
        raise ValueError('ClosedSurfaceSolid could not read the supplied native face') from exc
    if shape.IsNull() or shape.ShapeType() != TopAbs_FACE or not BRepCheck_Analyzer(shape).IsValid():
        raise ValueError('ClosedSurfaceSolid requires individually valid native faces')
    return TopoDS.Face_s(shape)


def closed_surface_solid(surfaces, sewingTolerance=1e-7):
    backend()
    if not isinstance(surfaces, list) or not 1 <= len(surfaces) <= 128:
        raise ValueError('ClosedSurfaceSolid requires 1..128 explicitly supplied surfaces')
    if any(not isinstance(surface, dict) for surface in surfaces):
        raise ValueError('ClosedSurfaceSolid requires native surface records')
    if (type(sewingTolerance) not in {int, float} or not math.isfinite(sewingTolerance)
            or not 1e-9 <= sewingTolerance <= 1e-3):
        raise ValueError('ClosedSurfaceSolid sewing tolerance must be between 1e-9 and 1e-3 metres')
    if sum(len(data) for surface in surfaces if isinstance(data := surface.get('native_brep'), str)) > 16_000_000:
        raise ValueError('ClosedSurfaceSolid native face data exceeds the input budget')
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Sewing, BRepBuilderAPI_MakeSolid
    from OCP.BRepLib import BRepLib
    from OCP.TopoDS import TopoDS
    from OCP.TopAbs import TopAbs_SHELL
    from OCP.BRepCheck import BRepCheck_Analyzer
    from geometry_mesh import solid_mesh
    sewing = BRepBuilderAPI_Sewing(sewingTolerance)
    for surface in surfaces:
        sewing.Add(read_face(surface))
    sewing.Perform()
    if sewing.NbFreeEdges():
        raise ValueError(f'ClosedSurfaceSolid has {sewing.NbFreeEdges()} free edges: supply all matching caps and skins')
    if sewing.NbMultipleEdges():
        raise ValueError('ClosedSurfaceSolid has non-manifold edges or duplicate faces')
    if sewing.NbDeletedFaces():
        raise ValueError('ClosedSurfaceSolid contains degenerate faces')
    shape = sewing.SewedShape()
    if shape.IsNull() or shape.ShapeType() != TopAbs_SHELL:
        raise ValueError('ClosedSurfaceSolid requires exactly one connected closed shell')
    shell = TopoDS.Shell_s(shape)
    if not shell.Closed() or not BRepCheck_Analyzer(shell).IsValid():
        raise ValueError('ClosedSurfaceSolid shell is open or invalid')
    builder = BRepBuilderAPI_MakeSolid(shell)
    if not builder.IsDone():
        raise ValueError('ClosedSurfaceSolid could not construct a solid from the shell')
    solid = builder.Solid()
    if not BRepLib.OrientClosedSolid_s(solid):
        raise ValueError('ClosedSurfaceSolid could not orient the closed volume')
    result = solid_mesh(solid)
    if result['face_count'] != len(surfaces):
        raise ValueError('ClosedSurfaceSolid did not preserve every supplied face')
    return {**result, 'representation': 'sewn closed surface solid', 'shell_count': 1,
            'free_edge_count': 0, 'multiple_edge_count': 0,
            'input_surface_count': len(surfaces), 'sewing_tolerance': sewingTolerance}


def thicken_surface(surfaces, thickness, towardPoint):
    """Give explicitly supplied open faces a wall of thickness, grown towards towardPoint.

    The faces are sewn into one connected open shell first (they must share their
    common edges exactly), then offset with thickening into one closed solid.
    """
    backend()
    if not isinstance(surfaces, list) or not 1 <= len(surfaces) <= 64:
        raise ValueError('ThickenSurface requires 1..64 explicitly supplied surfaces')
    if type(thickness) not in {int, float} or not math.isfinite(thickness) or not 1e-6 <= thickness <= 100:
        raise ValueError('ThickenSurface thickness must be between 0.000001 m and 100 m')
    target = towardPoint.get('coordinates') if isinstance(towardPoint, dict) else None
    if not target or len(target) != 3 or any(type(x) not in {int, float} or not math.isfinite(x) for x in target):
        raise ValueError('ThickenSurface requires a finite towardPoint')
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Sewing
    from OCP.BRepOffset import BRepOffset_MakeOffset, BRepOffset_Skin
    from OCP.GeomAbs import GeomAbs_Intersection
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from OCP.BRepLProp import BRepLProp_SLProps
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopAbs import TopAbs_FACE, TopAbs_SHELL, TopAbs_SOLID, TopAbs_REVERSED
    from OCP.TopoDS import TopoDS
    from geometry_mesh import solid_mesh
    faces = [read_face(surface) for surface in surfaces]
    if len(faces) == 1:
        shape = faces[0]
    else:
        sewing = BRepBuilderAPI_Sewing(1e-7)
        for face in faces:
            sewing.Add(face)
        sewing.Perform()
        if sewing.NbMultipleEdges():
            raise ValueError('ThickenSurface has non-manifold edges or duplicate faces')
        shape = sewing.SewedShape()
        if shape.IsNull() or shape.ShapeType() != TopAbs_SHELL:
            raise ValueError('ThickenSurface requires faces that join into one connected sheet: neighbouring faces must share their edges')
    # Which way is "towards the point"? Decide it on every face and require one answer.
    signs = set()
    explorer = TopExp_Explorer(shape, TopAbs_FACE)
    count = 0
    while explorer.More():
        face = TopoDS.Face_s(explorer.Current()); count += 1
        adaptor = BRepAdaptor_Surface(face)
        u = (adaptor.FirstUParameter() + adaptor.LastUParameter()) / 2
        v = (adaptor.FirstVParameter() + adaptor.LastVParameter()) / 2
        props = BRepLProp_SLProps(adaptor, u, v, 1, 1e-9)
        if not props.IsNormalDefined():
            raise ValueError('ThickenSurface cannot find a surface normal')
        n = props.Normal(); p = props.Value()
        normal = [n.X(), n.Y(), n.Z()]
        if face.Orientation() == TopAbs_REVERSED:
            normal = [-x for x in normal]
        towards = sum((t - c) * k for t, c, k in zip(target, (p.X(), p.Y(), p.Z()), normal))
        if abs(towards) < 1e-9:
            raise ValueError('ThickenSurface towardPoint lies in the plane of a face; move it to the side the wall should grow')
        signs.add(towards > 0)
        explorer.Next()
    if len(signs) != 1:
        raise ValueError('ThickenSurface towardPoint is on different sides of different faces; it cannot choose one side')
    offset = thickness if signs.pop() else -thickness
    maker = BRepOffset_MakeOffset()
    maker.Initialize(shape, offset, 1e-7, BRepOffset_Skin, False, False, GeomAbs_Intersection, True, False)
    maker.MakeOffsetShape()
    method = 'joined offset'
    if not maker.IsDone():
        from OCP.BRepOffset import BRepOffset_MixedConnectivity
        if maker.Error() == BRepOffset_MixedConnectivity:
            raise ValueError('ThickenSurface cannot offset faces that meet partly tangent and partly at an angle '
                             '(for example a cylinder running into a slanted cone); thicken them separately')
        raise ValueError('ThickenSurface could not offset the faces: the thickness may exceed a radius of curvature')
    solid = maker.Shape()
    if solid.ShapeType() != TopAbs_SOLID:
        explorer = TopExp_Explorer(solid, TopAbs_SOLID)
        solids = []
        while explorer.More():
            solids.append(explorer.Current()); explorer.Next()
        if len(solids) != 1:
            raise ValueError('ThickenSurface did not produce exactly one solid')
        solid = solids[0]
    if not BRepCheck_Analyzer(solid).IsValid():
        raise ValueError('ThickenSurface produced an invalid solid: a sharp fold between faces or a thickness larger than a radius of curvature')
    solid = TopoDS.Solid_s(solid)
    from OCP.BRepLib import BRepLib
    BRepLib.OrientClosedSolid_s(solid)
    props = GProp_GProps(); BRepGProp.VolumeProperties_s(solid, props)
    if props.Mass() <= 1e-15:
        raise ValueError('ThickenSurface produced no volume')
    result = solid_mesh(solid)
    return {**result, 'representation': 'thickened surface solid', 'offset_method': method,
            'input_surface_count': len(surfaces), 'thickness': thickness, 'thickened_towards': list(target)}
