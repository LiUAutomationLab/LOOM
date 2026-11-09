"""Generic native intersection with the directed half-space of a supplied plane."""
import io
import math


def clip_solid_by_plane(solid, plane, keepPositive, *, preview=True):
    from geometry_extrusion import backend
    backend()
    from OCP.TopoDS import TopoDS_Shape, TopoDS
    from OCP.BRep import BRep_Builder
    from OCP.BRepTools import BRepTools
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeHalfSpace
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from OCP.gp import gp_Pnt, gp_Dir, gp_Pln
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    from geometry_mesh import solid_mesh
    if not isinstance(solid,dict) or not isinstance(plane,dict):
        raise ValueError('ClipSolidByPlane requires a native solid and directed plane')
    data=solid.get('native_brep')
    if not solid.get('closed') or not isinstance(data,str) or not 0<len(data)<=8_000_000:
        raise ValueError('ClipSolidByPlane requires exact native solid topology, not a preview mesh')
    shape=TopoDS_Shape()
    try:BRepTools.Read_s(shape,io.BytesIO(data.encode('ascii')),BRep_Builder())
    except Exception as exc:raise ValueError('ClipSolidByPlane could not read native solid topology') from exc
    if shape.IsNull() or shape.ShapeType()!=TopAbs_SOLID or not BRepCheck_Analyzer(shape).IsValid():
        raise ValueError('ClipSolidByPlane requires a valid native solid')
    origin,normal=plane.get('origin'),plane.get('normal')
    if (type(keepPositive) is not bool or not isinstance(origin,list) or not isinstance(normal,list)
            or len(origin)!=3 or len(normal)!=3 or any(type(x) not in {int,float} or not math.isfinite(x) for x in [*origin,*normal])):
        raise ValueError('ClipSolidByPlane requires a finite directed plane and Boolean keepPositive')
    length=math.sqrt(sum(x*x for x in normal))
    if length<=1e-12:raise ValueError('ClipSolidByPlane requires a nonzero plane normal')
    normal=[x/length for x in normal]
    face=BRepBuilderAPI_MakeFace(gp_Pln(gp_Pnt(*origin),gp_Dir(*normal))).Face()
    side=1 if keepPositive else -1
    inside=gp_Pnt(*[a+side*b for a,b in zip(origin,normal)])
    halfspace=BRepPrimAPI_MakeHalfSpace(face,inside).Solid()
    operation=BRepAlgoAPI_Common(shape,halfspace);operation.Build()
    if not operation.IsDone():raise ValueError('ClipSolidByPlane native intersection failed')
    result=operation.Shape();solids=[]
    explorer=TopExp_Explorer(result,TopAbs_SOLID)
    while explorer.More():solids.append(TopoDS.Solid_s(explorer.Current()));explorer.Next()
    if len(solids)!=1:
        raise ValueError('ClipSolidByPlane must retain exactly one solid; cut is empty or disconnected')
    return {**solid_mesh(solids[0],preview=preview),'representation':'plane-trimmed solid',
            'cut_plane':{'origin':origin,'normal':normal},'keep_positive':keepPositive}
