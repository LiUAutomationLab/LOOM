"""Generic native CAD translations. All nets, sweep paths and sections come from MT."""
import math
import copy

from geometry_extrusion import backend
from geometry_mesh import solid_mesh, single_solid, read_native_solid


def points(values, minimum, maximum):
    if not isinstance(values, list) or not minimum <= len(values) <= maximum:
        raise ValueError(f'Expected {minimum}..{maximum} explicitly supplied points')
    result = [tuple(point['coordinates']) for point in values]
    if any(len(point) != 3 or any(type(x) not in {int, float} or not math.isfinite(x) for x in point) for point in result):
        raise ValueError('Control points must contain three finite coordinates')
    return result


def bezier_curve(controlPoints):
    backend()
    from geometry_splines import _spline_metadata
    poles = tuple(points(controlPoints, 4, 4))
    return {**copy.deepcopy(_spline_metadata(poles)), 'points': copy.deepcopy([controlPoints[0], controlPoints[-1]])}


def bezier_surface(controlPoints):
    backend()
    if not isinstance(controlPoints, list) or len(controlPoints) != 4:
        raise ValueError('BezierSurface requires a 4 by 4 control net')
    net = [points(row, 4, 4) for row in controlPoints]
    from OCP.TColgp import TColgp_Array2OfPnt
    from OCP.gp import gp_Pnt
    from OCP.Geom import Geom_BezierSurface
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.BRepCheck import BRepCheck_Analyzer
    from geometry_surfaces_curves import face_mesh
    poles = TColgp_Array2OfPnt(1, 4, 1, 4)
    for u, row in enumerate(net, 1):
        for v, point in enumerate(row, 1):
            poles.SetValue(u, v, gp_Pnt(*point))
    face = BRepBuilderAPI_MakeFace(Geom_BezierSurface(poles), 1e-8).Face()
    if not BRepCheck_Analyzer(face).IsValid():
        raise ValueError('BezierSurface control net produced an invalid native face')
    return {**face_mesh(face), 'representation': 'native bicubic Bezier face',
            'control_points': [[list(point) for point in row] for row in net]}


def sweep_section(path, section):
    backend()
    if not isinstance(path, list) or not 1 <= len(path) <= 64:
        raise ValueError('SweepSection requires 1..64 ordered native spline segments')
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire, BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeFace
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipe
    from OCP.gp import gp_Pnt
    from geometry_splines import native_curve, curve_geometry, curve_endpoints
    wire = BRepBuilderAPI_MakeWire()
    last = None
    for curve in path:
        spec = native_curve(curve, 'SweepSection requires native spline paths')
        start, end = curve_endpoints(spec)
        if last is not None and math.dist(last, start) > 1e-7:
            raise ValueError('SweepSection path segments must connect in their supplied order')
        wire.Add(BRepBuilderAPI_MakeEdge(curve_geometry(spec)).Edge())
        last = end
    polygon = BRepBuilderAPI_MakePolygon()
    for point in points(section, 3, 64):
        polygon.Add(gp_Pnt(*point))
    polygon.Close()
    face = BRepBuilderAPI_MakeFace(polygon.Wire())
    if not face.IsDone():
        raise ValueError('SweepSection requires a planar closed section')
    pipe = BRepOffsetAPI_MakePipe(wire.Wire(), face.Face())
    if not pipe.IsDone():
        raise ValueError('SweepSection native sweep failed')
    return solid_mesh(single_solid(pipe.Shape(), 'SweepSection'))


def boolean_union(target, tool):
    backend()
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
    fusion = BRepAlgoAPI_Fuse(read_native_solid(target, 'BooleanUnion'), read_native_solid(tool, 'BooleanUnion'))
    fusion.Build()
    if not fusion.IsDone():
        raise ValueError('BooleanUnion native fusion failed')
    # Keep the fusion's native faces. Same-domain face simplification can
    # damage curved junctions, including results that initially pass topology
    # checks but fail in a later cut or tessellation. Validate the real union.
    return solid_mesh(single_solid(fusion.Shape(), 'BooleanUnion'))


def boolean_intersection(target, tool):
    backend()
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    common = BRepAlgoAPI_Common(read_native_solid(target, 'BooleanIntersection'), read_native_solid(tool, 'BooleanIntersection'))
    common.Build()
    if not common.IsDone():
        raise ValueError('BooleanIntersection native intersection failed')
    return solid_mesh(single_solid(common.Shape(), 'BooleanIntersection'))


def scale_solid(solid, factors):
    backend()
    if len(factors) != 3 or any(type(f) not in {int, float} or not math.isfinite(f) or f <= 0 for f in factors):
        raise ValueError('ScaleSolid requires three finite positive factors')
    from OCP.gp import gp_GTrsf
    from OCP.BRepBuilderAPI import BRepBuilderAPI_GTransform
    transform = gp_GTrsf()
    for i, value in enumerate(factors, 1):
        transform.SetValue(i, i, value)
    shape = BRepBuilderAPI_GTransform(read_native_solid(solid, 'ScaleSolid'), transform, True).Shape()
    return solid_mesh(single_solid(shape, 'ScaleSolid'))
