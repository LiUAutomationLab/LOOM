"""Generic native intersection with the directed half-space of a supplied plane."""
import math


def clip_solid_by_plane(solid, plane, keepPositive, *, preview=True):
    from geometry_extrusion import backend
    backend()
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeHalfSpace
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from OCP.gp import gp_Pnt, gp_Dir, gp_Pln
    from geometry_mesh import read_native_solid, single_solid, solid_mesh
    if not isinstance(solid,dict) or not isinstance(plane,dict):
        raise ValueError('ClipSolidByPlane requires a native solid and directed plane')
    shape = read_native_solid(solid, 'ClipSolidByPlane')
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
    result = single_solid(operation.Shape(), 'ClipSolidByPlane')
    return {**solid_mesh(result,preview=preview),'representation':'plane-trimmed solid',
            'cut_plane':{'origin':origin,'normal':normal},'keep_positive':keepPositive}
