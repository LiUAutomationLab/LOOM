"""Native solid validation, measurements and preview tessellation."""
from importlib.metadata import version


def solid_mesh(shape, *, deflection=0.015, angular=0.15):
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopAbs import TopAbs_SOLID, TopAbs_SHELL, TopAbs_FACE, TopAbs_REVERSED
    from OCP.TopoDS import TopoDS
    from OCP.TopLoc import TopLoc_Location
    from OCP.BRep import BRep_Tool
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
    BRepMesh_IncrementalMesh(shape,deflection,False,angular,False).Perform()
    explorer=TopExp_Explorer(shape,TopAbs_FACE);vertices,triangles,face_count=[],[],0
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
        face_count+=1;explorer.Next()
    if not triangles or len(vertices)>200000:raise ValueError('Native tessellation is empty or exceeds preview limit')
    from geometry_closed_surfaces import face_brep
    return {'native_brep':face_brep(shape),'backend':'Open CASCADE / cadquery-ocp '+version('cadquery-ocp'),
            'status':'valid','valid':True,'closed':True,'kind':'closed solid',
            'bounds':list(box.Get()),'area':area.Mass(),'volume':volume.Mass(),
            'face_count':face_count,'vertices':vertices,'triangles':triangles}
