"""Generic Open CASCADE planar polygon and normal extrusion operations.

Callers supply all boundary coordinates, plane and distance. No wall/frame
dimensions, layout laws or member connectivity are constructed here.
"""
from functools import lru_cache
from importlib.metadata import version
import copy
import math
from geometry_backend import BackendUnavailable

TOLERANCE = 1e-7


def backend():
    try:
        import OCP
    except ImportError as exc:
        raise BackendUnavailable('Polygon/extrusion unsupported: install requirements-geometry.txt (Open CASCADE)') from exc


def polygon_coordinates(points):
    if not isinstance(points, list) or not 3 <= len(points) <= 128:
        raise ValueError('Closed polygon requires 3..128 ordered vertices, without repeating the first')
    coordinates = tuple(tuple(p['coordinates']) for p in points)
    if any(len(p) != 3 or any(type(v) not in {int,float} or not math.isfinite(v) for v in p) for p in coordinates):
        raise ValueError('Closed polygon requires finite three-dimensional points')
    if any(math.dist(a,b) <= TOLERANCE for a,b in zip(coordinates,coordinates[1:]+coordinates[:1])):
        raise ValueError('Closed polygon has duplicate adjacent vertices or a repeated closing vertex')
    return coordinates


@lru_cache(maxsize=32)
def polygon_face(coordinates):
    backend()
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeFace
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.GProp import GProp_GProps
    from OCP.BRepGProp import BRepGProp
    from OCP.gp import gp_Pnt
    polygon = BRepBuilderAPI_MakePolygon()
    for point in coordinates: polygon.Add(gp_Pnt(*point))
    polygon.Close()
    if not polygon.IsDone(): raise ValueError('Open CASCADE could not close the polygon')
    face_builder = BRepBuilderAPI_MakeFace(polygon.Wire(),True)
    if not face_builder.IsDone(): raise ValueError('Closed polygon must be planar and nondegenerate')
    face = face_builder.Face()
    properties = GProp_GProps(); BRepGProp.SurfaceProperties_s(face,properties)
    if not BRepCheck_Analyzer(face).IsValid() or properties.Mass() <= TOLERANCE*TOLERANCE:
        raise ValueError('Closed polygon is invalid, self-intersecting or degenerate')
    return face


def closed_polygon(points):
    backend()
    polygon_face(polygon_coordinates(points))
    return {'points': copy.deepcopy(points), 'closed': True, 'representation': 'planar polygon'}


def extrusion_key(profile, plane, distance):
    coordinates = polygon_coordinates(profile['points'])
    origin, normal = plane['origin'], plane['normal']
    if len(origin)!=3 or len(normal)!=3 or any(type(x) not in {int,float} or not math.isfinite(x) for x in [*origin,*normal,distance]):
        raise ValueError('Extrusion requires a finite plane and distance')
    length = math.sqrt(sum(x*x for x in normal))
    if length <= TOLERANCE or abs(distance) <= TOLERANCE:
        raise ValueError('Extrusion requires nonzero normal and distance')
    normal = tuple(x/length for x in normal)
    if any(abs(sum((p[i]-origin[i])*normal[i] for i in range(3))) > TOLERANCE for p in coordinates):
        raise ValueError('Extrusion profile must lie on the supplied plane')
    return coordinates, tuple(x*distance for x in normal)


def extrusion_shape(profile, plane, distance):
    coordinates, vector = extrusion_key(profile,plane,distance)
    backend()
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.TopAbs import TopAbs_SOLID, TopAbs_SHELL
    from OCP.TopExp import TopExp_Explorer
    from OCP.gp import gp_Vec
    # Copy the cached face: meshing downstream must not mutate cached topology.
    builder = BRepPrimAPI_MakePrism(polygon_face(coordinates),gp_Vec(*vector),True)
    builder.Build()
    if not builder.IsDone() or builder.Shape().IsNull(): raise ValueError('Open CASCADE extrusion failed')
    shape = builder.Shape()
    shells = TopExp_Explorer(shape,TopAbs_SHELL)
    if shape.ShapeType()!=TopAbs_SOLID or not shells.More() or not BRepCheck_Analyzer(shape).IsValid():
        raise ValueError('Open CASCADE extrusion did not produce a valid solid')
    while shells.More():
        if not shells.Current().Closed(): raise ValueError('Open CASCADE extrusion has an open shell')
        shells.Next()
    return shape


@lru_cache(maxsize=24)
def _extrusion_cached(coordinates, vector):
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED
    from OCP.TopoDS import TopoDS
    from OCP.TopLoc import TopLoc_Location
    from OCP.BRep import BRep_Tool
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from OCP.GProp import GProp_GProps
    from OCP.BRepGProp import BRepGProp
    distance = math.sqrt(sum(x*x for x in vector))
    shape = extrusion_shape({'points':[{'coordinates':list(p)} for p in coordinates]},
                            {'origin':list(coordinates[0]),'normal':list(vector)},distance)
    box = Bnd_Box(); BRepBndLib.AddOptimal_s(shape,box,False,False)
    area, volume = GProp_GProps(), GProp_GProps()
    BRepGProp.SurfaceProperties_s(shape,area); BRepGProp.VolumeProperties_s(shape,volume)
    if volume.Mass() <= 0: raise ValueError('Open CASCADE extrusion has nonpositive volume')
    BRepMesh_IncrementalMesh(shape,0.015,False,0.15,False).Perform()
    explorer = TopExp_Explorer(shape,TopAbs_FACE)
    vertices,triangles,face_count = [],[],0
    while explorer.More():
        face = TopoDS.Face_s(explorer.Current());location = TopLoc_Location()
        mesh = BRep_Tool.Triangulation_s(face,location)
        if mesh is None: raise ValueError('Open CASCADE extrusion has no triangulation')
        offset=len(vertices);transform=location.Transformation()
        for i in range(1,mesh.NbNodes()+1):
            p=mesh.Node(i).Transformed(transform);vertices.append([p.X(),p.Y(),p.Z()])
        for i in range(1,mesh.NbTriangles()+1):
            a,b,c=mesh.Triangle(i).Get()
            if face.Orientation()==TopAbs_REVERSED:b,c=c,b
            triangles.append([offset+a-1,offset+b-1,offset+c-1])
        face_count+=1;explorer.Next()
    if not triangles or len(vertices)>200000: raise ValueError('Extrusion tessellation is empty or exceeds preview limit')
    from geometry_closed_surfaces import face_brep
    return {'native_brep': face_brep(shape),
            'backend':'Open CASCADE / cadquery-ocp '+version('cadquery-ocp'),
            'status':'valid','valid':True,'closed':True,'kind':'closed solid',
            'bounds':list(box.Get()),'area':area.Mass(),'volume':volume.Mass(),
            'face_count':face_count,'vertices':vertices,'triangles':triangles}


def extrude_polygon(profile,plane,distance):
    backend()
    return copy.deepcopy(_extrusion_cached(*extrusion_key(profile,plane,distance)))
