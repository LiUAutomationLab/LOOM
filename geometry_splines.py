"""Native two-endpoint Hermite splines and ruled faces; all design data comes from MT."""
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
        if value.get('status') != 'valid' or value.get('spline_spec', {}).get('kind') != 'cubic Bezier':
            raise ValueError('RuledSplineSurface requires two native cubic SplineCurve results')
        curves.append(spline_geometry(value['spline_spec']['poles']))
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
        if curve.get('status') != 'valid' or curve.get('spline_spec', {}).get('kind') != 'cubic Bezier':
            raise ValueError('PlanarSplineFace requires native cubic SplineCurve boundaries')
        poles = curve['spline_spec']['poles']
        start, end = (poles[-1], poles[0]) if reverse else (poles[0], poles[-1])
        if endpoints and math.dist(endpoints[-1][1], start) > 1e-7:
            raise ValueError('PlanarSplineFace boundary curves are not connected in the supplied orientation')
        endpoints.append((start, end))
        edge = BRepBuilderAPI_MakeEdge(spline_geometry(curve['spline_spec']['poles'])).Edge()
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
