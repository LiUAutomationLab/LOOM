"""Generic native polyline, sphere and cylinder primitives; placement comes from MT."""
from functools import lru_cache
from importlib.metadata import version
from functools import lru_cache as _lru_cache
version = _lru_cache(maxsize=None)(version)   # looking a package version up reads the installed metadata: do it once
import copy,math
from mtstudio.kernel.geometry_extrusion import backend
from mtstudio.kernel.solid_copy import copy_solid


def coordinates(points):
    result=tuple(tuple(p['coordinates']) for p in points)
    if any(len(p)!=3 or any(type(x) not in {int,float} or not math.isfinite(x) for x in p) for p in result):
        raise ValueError('Geometry requires finite three-dimensional points')
    return result


def polyline_shape(points):
    backend()
    if not 2<=len(points)<=256:raise ValueError('Polyline requires 2..256 ordered points')
    vertices=coordinates(points)
    if math.dist(vertices[0],vertices[-1])<=1e-7:
        raise ValueError('Open polyline endpoints must be distinct')
    if any(math.dist(a,b)<=1e-7 for a,b in zip(vertices,vertices[1:])):
        raise ValueError('Polyline has coincident consecutive points')
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakePolygon
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.gp import gp_Pnt
    builder=BRepBuilderAPI_MakePolygon()
    for p in vertices:builder.Add(gp_Pnt(*p))
    if not builder.IsDone():raise ValueError('Native polyline construction failed')
    shape=builder.Wire()
    if not BRepCheck_Analyzer(shape).IsValid():raise ValueError('Native polyline is invalid')
    return shape


@lru_cache(maxsize=4096)
def _polyline_metadata(vertices):
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    shape=polyline_shape([{'coordinates':list(p)} for p in vertices])
    properties=GProp_GProps();BRepGProp.LinearProperties_s(shape,properties)
    return {'backend':'Open CASCADE / cadquery-ocp '+version('cadquery-ocp'),
            'status':'valid','valid':True,'kind':'polyline','length':properties.Mass(),
            'segment_count':len(vertices)-1}


def native_polyline(points):
    backend()
    if not 2<=len(points)<=256:raise ValueError('Polyline requires 2..256 ordered points')
    return {**_polyline_metadata(coordinates(points)),'points':copy.deepcopy(points)}


def sphere_shape(center,radius):
    backend();coordinates([center])
    if type(radius) not in {int,float} or not math.isfinite(radius) or radius<=1e-7:
        raise ValueError('Sphere requires a finite positive radius')
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeSphere
    from OCP.gp import gp_Pnt
    builder=BRepPrimAPI_MakeSphere(gp_Pnt(*center['coordinates']),radius)
    builder.Build()
    if not builder.IsDone():raise ValueError('Native sphere construction failed')
    return builder.Shape()


@lru_cache(maxsize=4096)
def _sphere_cached(center,radius):
    from mtstudio.kernel.solid_store import remembered
    return remembered('sphere',(center,radius),lambda:_sphere_made(center,radius))   # kept on disk too: see solid_store


def _sphere_made(center,radius):
    from mtstudio.kernel.geometry_mesh import solid_mesh
    result=solid_mesh(sphere_shape({'coordinates':list(center)},radius),deflection=radius*0.03,angular=0.3)
    return {**result,'representation':'sphere','center':list(center),'radius':radius}


def native_sphere(center,radius):
    backend();coordinates([center])
    if type(radius) not in {int,float} or not math.isfinite(radius) or radius<=1e-7:
        raise ValueError('Sphere requires a finite positive radius')
    return copy_solid(_sphere_cached(tuple(center['coordinates']),radius))


def cylinder_shape(axis, radius):
    """A flat-capped solid cylinder on the supplied oriented straight axis."""
    backend()
    start, end = coordinates([axis['startPoint'], axis['endPoint']])
    length = math.dist(start, end)
    if length <= 1e-7:
        raise ValueError('Cylinder requires distinct axis endpoints')
    if type(radius) not in {int, float} or not math.isfinite(radius) or radius <= 1e-7:
        raise ValueError('Cylinder requires a finite positive radius')
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
    direction = gp_Dir(*(b - a for a, b in zip(start, end)))
    builder = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*start), direction), radius, length)
    builder.Build()
    if not builder.IsDone():
        raise ValueError('Native cylinder construction failed')
    return builder.Shape()


@lru_cache(maxsize=4096)
def _cylinder_cached(start, end, radius):
    from mtstudio.kernel.solid_store import remembered
    return remembered('cylinder', (start, end, radius), lambda: _cylinder_made(start, end, radius))   # kept on disk too: see solid_store


def _cylinder_made(start, end, radius):
    from mtstudio.kernel.geometry_mesh import solid_mesh
    axis = {'startPoint': {'coordinates': list(start)}, 'endPoint': {'coordinates': list(end)}}
    result = solid_mesh(cylinder_shape(axis, radius), deflection=radius * .06, angular=.35)
    return {**result, 'representation': 'flat-capped cylinder', 'axis_start': list(start), 'axis_end': list(end),
            'axis_length': math.dist(start, end), 'radius': radius,
            'center': [(a+b)/2 for a, b in zip(start, end)], 'points': [axis['startPoint'], axis['endPoint']]}


def native_cylinder(axis, radius):
    backend()
    start, end = coordinates([axis['startPoint'], axis['endPoint']])
    # Validate before the cache, including a warm-cache call with invalid data.
    if math.dist(start, end) <= 1e-7:
        raise ValueError('Cylinder requires distinct axis endpoints')
    if type(radius) not in {int, float} or not math.isfinite(radius) or radius <= 1e-7:
        raise ValueError('Cylinder requires a finite positive radius')
    return copy_solid(_cylinder_cached(start, end, radius))   # shares the cached mesh arrays (never changed)
