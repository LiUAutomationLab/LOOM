"""Generic Open CASCADE faces, bilinear patches, normals and interpolated curves.

MT supplies every point, UV location and ordering. This module has no benchmark,
grid, roof, panel-selection or weaving algorithms.
"""
from mtstudio.kernel.occ_compat import bbox_limits, harray1_pnt, array2_pnt
from mtstudio.kernel.kernel_options import triangulate
import copy
import math
from functools import lru_cache
from importlib.metadata import version
from mtstudio.kernel.geometry_extrusion import backend, polygon_coordinates, polygon_face
from mtstudio.kernel.geometry_curves_solids import coordinates
from mtstudio.kernel.solid_copy import copy_solid
from mtstudio.kernel.kept_solids import kept_on_disk


def face_mesh(face):
    backend()
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from OCP.BRep import BRep_Tool
    from OCP.TopLoc import TopLoc_Location
    from OCP.TopAbs import TopAbs_FACE
    if face.IsNull() or face.ShapeType()!=TopAbs_FACE or not BRepCheck_Analyzer(face).IsValid():
        raise ValueError('Native surface must be a valid face')
    properties=GProp_GProps();BRepGProp.SurfaceProperties_s(face,properties)
    if properties.Mass()<=1e-14:raise ValueError('Native surface has zero area')
    box=Bnd_Box();BRepBndLib.AddOptimal_s(face,box,False,False)
    triangulate(face, .015, .15)
    location=TopLoc_Location();mesh=BRep_Tool.Triangulation_s(face,location)
    if mesh is None:raise ValueError('Native surface has no triangulation')
    vertices=[];triangles=[]
    for i in range(1,mesh.NbNodes()+1):
        p=mesh.Node(i).Transformed(location.Transformation());vertices.append([p.X(),p.Y(),p.Z()])
    for i in range(1,mesh.NbTriangles()+1):triangles.append([v-1 for v in mesh.Triangle(i).Get()])
    if not triangles or len(vertices)>200000:raise ValueError('Surface preview is empty or exceeds budget')
    return {'backend':'Open CASCADE / cadquery-ocp '+version('cadquery-ocp'),
            'status':'valid','valid':True,'kind':'native face','closed':False,
            'face_count':1,'area':properties.Mass(),'bounds':list(bbox_limits(box)),
            'vertices':vertices,'triangles':triangles}


@lru_cache(maxsize=4096)
@kept_on_disk('planar')
def _planar_mesh(vertices):return face_mesh(polygon_face(vertices))


def planar_surface(profile):
    backend()
    return {**copy_solid(_planar_mesh(polygon_coordinates(profile['points']))),
            'points':copy.deepcopy(profile['points']),'representation':'planar polygon face'}


@lru_cache(maxsize=4096)
def patch_geometry(corners):
    backend()
    from OCP.gp import gp_Pnt
    from OCP.Geom import Geom_BezierSurface
    poles=array2_pnt(1,2,1,2)
    for (u,v),point in zip([(1,1),(2,1),(1,2),(2,2)],corners):poles.SetValue(u,v,gp_Pnt(*point))
    return Geom_BezierSurface(poles)


@lru_cache(maxsize=4096)
@kept_on_disk('patch')
def _patch_mesh(corners):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    surface=patch_geometry(corners)
    face=BRepBuilderAPI_MakeFace(surface,1e-7).Face()
    # Sample derivatives to reject a singular or folded bilinear patch.
    for u in [0,.5,1]:
        for v in [0,.5,1]:sample_patch({'surface_spec':{'corners':corners}},u,v)
    return {**face_mesh(face),'surface_spec':{'kind':'bilinear','corners':corners},'representation':'bilinear Bezier face'}


def bilinear_surface(p00,p10,p01,p11):
    corners=coordinates([p00,p10,p01,p11]);backend()
    return copy_solid(_patch_mesh(corners))


def sample_patch(surface,u,v):
    backend()
    if any(type(n) not in {int,float} or not math.isfinite(n) or not 0<=n<=1 for n in [u,v]):
        raise ValueError('Surface sampling requires normalized u and v in [0,1]')
    spec=surface.get('surface_spec',{})
    if 'corners' not in spec:raise ValueError('Surface sampling currently supports native bilinear patches only')
    from OCP.gp import gp_Pnt,gp_Vec
    point,du,dv=gp_Pnt(),gp_Vec(),gp_Vec()
    patch_geometry(tuple(tuple(p) for p in spec['corners'])).D1(u,v,point,du,dv)
    normal=du.Crossed(dv)
    if normal.Magnitude()<1e-10:raise ValueError('Surface has a singular local normal')
    normal.Normalize()
    return {'point':{'coordinates':[point.X(),point.Y(),point.Z()]},
            'normal':[normal.X(),normal.Y(),normal.Z()]}


@lru_cache(maxsize=4096)
def interpolation_geometry(vertices):
    backend()
    if not 2<=len(vertices)<=256:raise ValueError('Interpolation requires 2..256 ordered points')
    if math.dist(vertices[0],vertices[-1])<=1e-7:raise ValueError('Open interpolation requires distinct endpoints')
    if any(math.dist(a,b)<=1e-7 for a,b in zip(vertices,vertices[1:])):
        raise ValueError('Interpolation requires distinct consecutive points')
    from OCP.gp import gp_Pnt
    from OCP.GeomAPI import GeomAPI_Interpolate
    points=harray1_pnt(1,len(vertices))
    for i,p in enumerate(vertices,1):points.SetValue(i,gp_Pnt(*p))
    builder=GeomAPI_Interpolate(points,False,1e-7);builder.Perform()
    if not builder.IsDone():raise ValueError('Open CASCADE interpolation failed')
    return builder.Curve()


@lru_cache(maxsize=4096)
def _interpolation_metadata(vertices):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.GProp import GProp_GProps
    from OCP.BRepGProp import BRepGProp
    from OCP.GeomAPI import GeomAPI_ProjectPointOnCurve
    from OCP.gp import gp_Pnt
    curve=interpolation_geometry(vertices);edge=BRepBuilderAPI_MakeEdge(curve).Edge()
    if not BRepCheck_Analyzer(edge).IsValid():raise ValueError('Interpolated edge is invalid')
    error=max(GeomAPI_ProjectPointOnCurve(gp_Pnt(*p),curve).LowerDistance() for p in vertices)
    if error>1e-6:raise ValueError('Native interpolation missed a supplied point')
    props=GProp_GProps();BRepGProp.LinearProperties_s(edge,props)
    start,end=curve.FirstParameter(),curve.LastParameter();samples=[]
    for i in range(max(65,len(vertices)*16)):
        p=curve.Value(start+(end-start)*i/(max(65,len(vertices)*16)-1));samples.append([p.X(),p.Y(),p.Z()])
    return {'backend':'Open CASCADE / cadquery-ocp '+version('cadquery-ocp'),'status':'valid','valid':True,
            'kind':'interpolated B-spline','length':props.Mass(),'degree':curve.Degree(),
            'segment_count':len(vertices)-1,'interpolation_error':error,'samples':samples}


def interpolated_curve(points):
    vertices=coordinates(points);backend()
    return {**copy.deepcopy(_interpolation_metadata(vertices)),'points':copy.deepcopy(points)}
