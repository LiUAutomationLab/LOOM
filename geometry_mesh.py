"""Native solid validation, measurements and preview tessellation."""
from importlib.metadata import version


def read_native_solid(solid, operation):
    import io
    from OCP.BRep import BRep_Builder
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.BRepTools import BRepTools
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopoDS import TopoDS_Shape

    if not isinstance(solid, dict):
        raise ValueError(f'{operation} requires a native solid')
    data = solid.get('native_brep')
    if not solid.get('closed') or not isinstance(data, str) or not 0 < len(data) <= 8_000_000:
        raise ValueError(f'{operation} requires exact native solid topology, not a preview mesh')
    shape = TopoDS_Shape()
    try:
        BRepTools.Read_s(shape, io.BytesIO(data.encode('ascii')), BRep_Builder())
    except Exception as exc:
        raise ValueError(f'{operation} could not read native solid topology') from exc
    if shape.IsNull() or shape.ShapeType() != TopAbs_SOLID or not BRepCheck_Analyzer(shape).IsValid():
        raise ValueError(f'{operation} requires a valid native solid')
    return shape


def single_solid(shape, operation):
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS

    if not shape.IsNull():
        explorer = TopExp_Explorer(shape, TopAbs_SOLID)
        if explorer.More():
            solid = TopoDS.Solid_s(explorer.Current())
            explorer.Next()
            if not explorer.More():
                return solid
    raise ValueError(f'{operation} must retain exactly one solid; cut is empty or disconnected')


def place_solid_in_xy(solid, origin, heading, *, preview=True):
    """Map local XYZ into an XY heading and a world-space origin."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.gp import gp, gp_Trsf, gp_Vec

    shape = read_native_solid(solid, 'PlaceSolidInXY')
    transform = gp_Trsf()
    transform.SetRotation(gp.OZ_s(), heading)
    transform.SetTranslationPart(gp_Vec(*origin['coordinates']))
    moved = BRepBuilderAPI_Transform(shape, transform, True).Shape()
    return solid_mesh(moved, preview=preview)


def solid_mesh(shape, *, deflection=0.015, angular=0.15, preview=True):
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopAbs import TopAbs_SOLID, TopAbs_SHELL, TopAbs_FACE
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from OCP.GProp import GProp_GProps
    from OCP.BRepGProp import BRepGProp
    if shape.IsNull() or shape.ShapeType()!=TopAbs_SOLID or not BRepCheck_Analyzer(shape).IsValid():
        raise ValueError('Native operation did not produce a valid solid')
    shells=TopExp_Explorer(shape,TopAbs_SHELL)
    if not shells.More():raise ValueError('Native solid has no shell')
    while shells.More():
        if not shells.Current().Closed():raise ValueError('Native solid has an open shell')
        shells.Next()
    box=Bnd_Box();BRepBndLib.AddOptimal_s(shape,box,False,False)
    area,volume=GProp_GProps(),GProp_GProps()
    BRepGProp.SurfaceProperties_s(shape,area)
    # Thin trimmed spline solids need adaptive native integration; the default
    # fixed-order rule loses precision through cancellation between cut faces.
    BRepGProp.VolumeProperties_s(shape,volume,Eps=1e-10,OnlyClosed=True)
    if volume.Mass()<=0:raise ValueError('Native solid has nonpositive volume')
    explorer=TopExp_Explorer(shape,TopAbs_FACE);face_count=0
    while explorer.More():face_count+=1;explorer.Next()
    from geometry_closed_surfaces import face_brep
    result = {'native_brep':face_brep(shape),'backend':'Open CASCADE / cadquery-ocp '+version('cadquery-ocp'),
              'status':'valid','valid':True,'closed':True,'kind':'closed solid',
              'bounds':list(box.Get()),'area':area.Mass(),'volume':volume.Mass(),'face_count':face_count}
    if preview:
        result.update(tessellate_solid(shape,deflection=deflection,angular=angular))
    else:
        result['_preview_pending']=True
    return result


def tessellate_solid(shape, *, deflection=0.015, angular=0.15):
    """Derive display triangles separately from exact topology and measurements."""
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED
    from OCP.TopoDS import TopoDS
    from OCP.TopLoc import TopLoc_Location
    from OCP.BRep import BRep_Tool
    # Thin Boolean pieces can have a valid trimmed face whose contour is too
    # small for the normal display deflection. Retry native meshing more finely
    # without healing topology, omitting faces or changing the durable B-rep.
    for attempt in range(3):
        BRepMesh_IncrementalMesh(shape,deflection / (10 ** attempt),False,angular,False).Perform()
        faces=TopExp_Explorer(shape,TopAbs_FACE)
        complete=True
        while faces.More():
            mesh=BRep_Tool.Triangulation_s(TopoDS.Face_s(faces.Current()),TopLoc_Location())
            if mesh is None or mesh.NbTriangles()==0:
                complete=False
                break
            faces.Next()
        if complete:break
    if not complete:raise ValueError('Native solid has no complete triangulation after finer preview retries')
    explorer=TopExp_Explorer(shape,TopAbs_FACE);vertices,triangles=[],[]
    while explorer.More():
        face=TopoDS.Face_s(explorer.Current());location=TopLoc_Location()
        mesh=BRep_Tool.Triangulation_s(face,location)
        if mesh is None:raise ValueError('Native solid has no triangulation')
        offset=len(vertices);transform=location.Transformation()
        for i in range(1,mesh.NbNodes()+1):
            p=mesh.Node(i).Transformed(transform);vertices.append([p.X(),p.Y(),p.Z()])
        for i in range(1,mesh.NbTriangles()+1):
            a,b,c=mesh.Triangle(i).Get()
            if face.Orientation()==TopAbs_REVERSED:b,c=c,b
            triangles.append([offset+a-1,offset+b-1,offset+c-1])
        explorer.Next()
    if not triangles or len(vertices)>200000:raise ValueError('Native tessellation is empty or exceeds preview limit')
    return {'vertices':vertices,'triangles':triangles}


def materialize_solid(solid):
    """Finish a validated deferred solid when it crosses the public output boundary.

    The caller retains metadata/provenance; no process-local shape escapes into
    MT values, call-cache entries, source files or API responses.
    """
    if not solid.get('_preview_pending'):return solid
    import io
    from OCP.TopoDS import TopoDS_Shape
    from OCP.BRep import BRep_Builder
    from OCP.BRepTools import BRepTools
    shape=TopoDS_Shape()
    BRepTools.Read_s(shape,io.BytesIO(solid['native_brep'].encode('ascii')),BRep_Builder())
    result={key:value for key,value in solid.items() if key!='_preview_pending'}
    result.update(tessellate_solid(shape))
    return result
