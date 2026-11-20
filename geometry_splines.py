"""Native two-endpoint Hermite splines, circular arcs and ruled faces; all design data comes from MT."""
import copy
import math
from functools import lru_cache
from importlib.metadata import version

from geometry_curves_solids import coordinates
from geometry_extrusion import backend


def spline_geometry(poles):
    backend()
    from OCP.TColgp import TColgp_Array1OfPnt
    from OCP.gp import gp_Pnt
    from OCP.Geom import Geom_BezierCurve
    points = TColgp_Array1OfPnt(1, 4)
    for index, point in enumerate(poles, 1):
        points.SetValue(index, gp_Pnt(*point))
    return Geom_BezierCurve(points)


def arc_frame(normal):
    """In-plane axes of a circle, the same rule as geometry_primitives.circle_samples:
    0 deg along reference x normal (reference Z, or X when the normal is close to Z), 90 deg along normal x that."""
    length = math.sqrt(sum(x * x for x in normal))
    n = [x / length for x in normal]
    reference = [0, 0, 1] if abs(n[2]) < 0.9 else [1, 0, 0]
    u = [reference[1] * n[2] - reference[2] * n[1], reference[2] * n[0] - reference[0] * n[2],
         reference[0] * n[1] - reference[1] * n[0]]
    ul = math.sqrt(sum(x * x for x in u))
    u = [x / ul for x in u]
    v = [n[1] * u[2] - n[2] * u[1], n[2] * u[0] - n[0] * u[2], n[0] * u[1] - n[1] * u[0]]
    return n, u, v


def arc_point(spec, angle):
    c, r, u, v = spec['center'], spec['radius'], spec['x_direction'], spec['y_direction']
    return [c[i] + r * (math.cos(angle) * u[i] + math.sin(angle) * v[i]) for i in range(3)]


def curve_geometry(spec):
    """The exact native curve of a SplineCurve record: a cubic Bezier or a circular arc."""
    if spec.get('kind') == 'cubic Bezier':
        return spline_geometry(spec['poles'])
    if spec.get('kind') == 'B-spline':
        from OCP.TColgp import TColgp_Array1OfPnt
        from OCP.TColStd import TColStd_Array1OfReal, TColStd_Array1OfInteger
        from OCP.gp import gp_Pnt
        from OCP.Geom import Geom_BSplineCurve
        poles=TColgp_Array1OfPnt(1,len(spec['poles']));weights=TColStd_Array1OfReal(1,len(spec['poles']))
        knots=TColStd_Array1OfReal(1,len(spec['knots']));mults=TColStd_Array1OfInteger(1,len(spec['knots']))
        for i,p in enumerate(spec['poles'],1):poles.SetValue(i,gp_Pnt(*p));weights.SetValue(i,spec['weights'][i-1])
        for i,k in enumerate(spec['knots'],1):knots.SetValue(i,k);mults.SetValue(i,spec['multiplicities'][i-1])
        return Geom_BSplineCurve(poles,weights,knots,mults,spec['degree'],False)
    if spec.get('kind') == 'circular arc':
        backend()
        from OCP.gp import gp_Ax2, gp_Pnt, gp_Dir, gp_Circ
        from OCP.Geom import Geom_Circle, Geom_TrimmedCurve
        start, end = spec['start_angle'], spec['end_angle']
        n = spec['normal'] if end > start else [-x for x in spec['normal']]
        # Seen from -normal the angles change sign, so the parameter always increases along the arc.
        a0, a1 = (start, end) if end > start else (-start, -end)
        circle = Geom_Circle(gp_Circ(gp_Ax2(gp_Pnt(*spec['center']), gp_Dir(*n), gp_Dir(*spec['x_direction'])), spec['radius']))
        return Geom_TrimmedCurve(circle, a0, a1, True)
    raise ValueError('Faces require a native SplineCurve: a cubic Bezier spline or a circular arc')


def curve_endpoints(spec):
    if spec.get('kind') == 'cubic Bezier':
        return spec['poles'][0], spec['poles'][-1]
    if spec.get('kind') == 'circular arc':
        return arc_point(spec, spec['start_angle']), arc_point(spec, spec['end_angle'])
    if spec.get('kind') == 'B-spline':
        curve=curve_geometry(spec)
        return [[p.X(),p.Y(),p.Z()] for p in [curve.Value(curve.FirstParameter()),curve.Value(curve.LastParameter())]]
    raise ValueError('Faces require a native SplineCurve: a cubic Bezier spline or a circular arc')


def native_curve(value, message):
    if value.get('status') != 'valid' or value.get('spline_spec', {}).get('kind') not in {'cubic Bezier', 'circular arc', 'B-spline'}:
        raise ValueError(message)
    return value['spline_spec']


def arc_curve(centerPoint, plane, radius, startAngle, endAngle):
    """Exact circular arc around centerPoint in plane, from startAngle towards endAngle (radians)."""
    backend()
    center = list(centerPoint['coordinates'])
    origin, normal = list(plane['origin']), list(plane['normal'])
    values = [*center, *origin, *normal, radius, startAngle, endAngle]
    if len(center) != 3 or any(type(x) not in {int, float} or not math.isfinite(x) for x in values):
        raise ValueError('ArcCurve requires finite geometry')
    if radius <= 1e-7:
        raise ValueError('ArcCurve requires a positive radius')
    if sum(x * x for x in normal) < 1e-20:
        raise ValueError('ArcCurve requires a plane with a nonzero normal')
    n, u, v = arc_frame(normal)
    if abs(sum((a - b) * c for a, b, c in zip(center, origin, n))) > 1e-7:
        raise ValueError('ArcCurve center must lie on its plane')
    sweep = endAngle - startAngle
    if abs(sweep) < 1e-9 or abs(sweep) > 2 * math.pi + 1e-12:
        raise ValueError('ArcCurve needs a turn between 0 and 360 deg from startAngle to endAngle')
    spec = {'kind': 'circular arc', 'center': center, 'normal': n, 'x_direction': u, 'y_direction': v,
            'radius': radius, 'start_angle': startAngle, 'end_angle': endAngle}
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    edge = BRepBuilderAPI_MakeEdge(curve_geometry(spec)).Edge()
    if not BRepCheck_Analyzer(edge).IsValid():
        raise ValueError('Native arc edge is invalid')
    props = GProp_GProps()
    BRepGProp.LinearProperties_s(edge, props)
    s = 1 if sweep > 0 else -1
    derivatives = [[s * radius * (-math.sin(a) * u[i] + math.cos(a) * v[i]) for i in range(3)] for a in (startAngle, endAngle)]
    samples = [arc_point(spec, startAngle + sweep * k / 64) for k in range(65)]
    start, end = samples[0], samples[-1]
    return {'backend': 'Open CASCADE / cadquery-ocp ' + version('cadquery-ocp'),
            'status': 'valid', 'valid': True, 'kind': 'circular arc', 'degree': 2, 'segment_count': 1,
            'length': props.Mass(), 'endpoint_derivatives': derivatives, 'spline_spec': spec, 'samples': samples,
            'points': [{'coordinates': start}, {'coordinates': end}]}


def spline_poles(points, options):
    vertices = coordinates(points)
    if len(vertices) != 2:
        raise ValueError('SplineCurve currently requires exactly two endpoints; use InterpolatedCurve for unconstrained multi-point interpolation')
    if options.get('closed') or options.get('splineType', 'Interpolating') != 'Interpolating':
        raise ValueError('SplineCurve currently supports open Interpolating endpoint splines only')
    if any(options.get(name) is not None for name in ('startTangencyPlane', 'endTangencyPlane')):
        raise ValueError('SplineCurve tangency planes are unsupported; supply explicit tangent vectors')
    chord = math.dist(*vertices)
    if chord < 1e-7:
        raise ValueError('SplineCurve needs distinct endpoints')
    tangents = []
    for side in ('start', 'end'):
        names = [side + 'Tangent' + axis for axis in 'XYZ'] + [side + 'TangencyStrength']
        if any(name not in options for name in names):
            raise ValueError('SplineCurve requires both explicit tangent vectors and strengths')
        values = [options[name] for name in names]
        if any(type(value) not in {int, float} or not math.isfinite(value) for value in values):
            raise ValueError('SplineCurve tangent values must be finite')
        length = math.sqrt(sum(value * value for value in values[:3]))
        if length < 1e-12 or values[3] <= 0:
            raise ValueError('SplineCurve needs nonzero tangent directions and positive strengths')
        tangents.append(tuple(chord * values[3] * value / length for value in values[:3]))
    return (vertices[0], tuple(p + t / 3 for p, t in zip(vertices[0], tangents[0])),
            tuple(p - t / 3 for p, t in zip(vertices[1], tangents[1])), vertices[1])


@lru_cache(maxsize=128)
def _spline_metadata(poles):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from OCP.gp import gp_Pnt, gp_Vec
    curve = spline_geometry(poles)
    edge = BRepBuilderAPI_MakeEdge(curve).Edge()
    if not BRepCheck_Analyzer(edge).IsValid():
        raise ValueError('Native spline edge is invalid')
    props = GProp_GProps()
    BRepGProp.LinearProperties_s(edge, props)
    derivatives = []
    for parameter in (0, 1):
        point, derivative = gp_Pnt(), gp_Vec()
        curve.D1(parameter, point, derivative)
        derivatives.append([derivative.X(), derivative.Y(), derivative.Z()])
    samples = [curve.Value(index / 64) for index in range(65)]
    return {'backend': 'Open CASCADE / cadquery-ocp ' + version('cadquery-ocp'),
            'status': 'valid', 'valid': True, 'kind': 'cubic Hermite spline', 'degree': 3,
            'segment_count': 1, 'length': props.Mass(), 'endpoint_derivatives': derivatives,
            'spline_spec': {'kind': 'cubic Bezier', 'poles': poles},
            'controlPoints': [{'coordinates': list(point)} for point in poles],
            'samples': [[point.X(), point.Y(), point.Z()] for point in samples]}


def native_spline(points, **options):
    backend()
    return {**copy.deepcopy(_spline_metadata(spline_poles(points, options))), 'points': copy.deepcopy(points)}


def native_ruled_surface(first, second):
    backend()
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
    from OCP.BRepFill import BRepFill
    from geometry_surfaces_curves import face_mesh
    curves = []
    for value in (first, second):
        spec = native_curve(value, 'RuledSplineSurface requires two native SplineCurve results (cubic splines or circular arcs)')
        curves.append(curve_geometry(spec))
    face = BRepFill.Face_s(*(BRepBuilderAPI_MakeEdge(curve).Edge() for curve in curves))
    return {**face_mesh(face), 'representation': 'native ruled spline face',
            'boundary_splines': [copy.deepcopy(value['spline_spec']) for value in (first, second)]}


def planar_spline_face(boundaryCurves, reversed):
    """MT supplies the entire boundary and the orientation of every edge."""
    backend()
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire, BRepBuilderAPI_MakeFace
    from geometry_surfaces_curves import face_mesh
    if not 2 <= len(boundaryCurves) <= 128 or len(reversed) != len(boundaryCurves):
        raise ValueError('PlanarSplineFace requires 2..128 curves with one explicit reversal flag each')
    if any(type(flag) is not bool for flag in reversed):
        raise ValueError('PlanarSplineFace reversal flags must be Boolean')
    wire_builder = BRepBuilderAPI_MakeWire()
    endpoints = []
    for curve, reverse in zip(boundaryCurves, reversed):
        spec = native_curve(curve, 'PlanarSplineFace requires native SplineCurve boundaries (cubic splines or circular arcs)')
        first, last = curve_endpoints(spec)
        start, end = (last, first) if reverse else (first, last)
        if endpoints and math.dist(endpoints[-1][1], start) > 1e-7:
            raise ValueError('PlanarSplineFace boundary curves are not connected in the supplied orientation')
        endpoints.append((start, end))
        edge = BRepBuilderAPI_MakeEdge(curve_geometry(spec)).Edge()
        if reverse:
            edge.Reverse()
        wire_builder.Add(edge)
        if not wire_builder.IsDone():
            raise ValueError('PlanarSplineFace boundary curves are not connected in the supplied order')
    if math.dist(endpoints[-1][1], endpoints[0][0]) > 1e-7:
        raise ValueError('PlanarSplineFace boundary must form a closed wire')
    wire = wire_builder.Wire()
    if not wire.Closed():
        raise ValueError('PlanarSplineFace boundary must form a closed wire')
    face_builder = BRepBuilderAPI_MakeFace(wire, True)
    if not face_builder.IsDone():
        raise ValueError('PlanarSplineFace boundary must be planar')
    return {**face_mesh(face_builder.Face()), 'representation': 'planar spline cap',
            'boundary_splines': [copy.deepcopy(curve['spline_spec']) for curve in boundaryCurves],
            'reversed': list(reversed)}
