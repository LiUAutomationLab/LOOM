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
