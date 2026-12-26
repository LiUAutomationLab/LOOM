"""Surface recipes: how a Surface value is rebuilt as exact Open CASCADE geometry.

A Surface value is a preview mesh (vertices, triangles, area, bounds) plus `surface_spec`, a small JSON recipe that rebuilds the exact face or
shell: {'kind': 'revolve', 'points': [...], ...}. Recipes nest: a trimmed surface keeps the recipe of the surface it was cut from
({'kind': 'trim', 'surface': {...}, 'tool': {...}, 'keep': [x, y, z]}), so any later operation (Thicken, Stitch, Offset, export) rebuilds the
whole chain. The kinds made before this module (fill, extrude, bilinear, planar polygon) are rebuilt by geometry_thicken.recipe_face; the
kinds registered here with `kind()` are rebuilt by their own function.

A Surface value is never a closed solid: Stitch turns surfaces into a Solid. Built shapes are cached by recipe (they are never changed after
they are made), so a chain of edits does not rebuild its first surface again for every step.
"""
from __future__ import annotations

import json
import math
from functools import lru_cache

LEGACY = ('fill', 'extrude', 'bilinear', 'polygon')
_KINDS = {}
_JOINTS = {}
TOLERANCE = 1e-7


def kind(name):
    """Register the function that rebuilds the exact shape of the recipes of one kind."""
    def register(function):
        _KINDS[name] = function
        return function
    return register


def kinds():
    _load()
    return set(_KINDS) | set(LEGACY)


def _load():
    # the modules that register kinds: imported on first use (this module is imported by them)
    from mtstudio.kernel import geometry_surface_create, geometry_surface_edit, geometry_mesh_import, geometry_point_fit, geometry_surface_options, geometry_surface_fillet, geometry_mesh_tools, geometry_surface_options_more as geometry_surface_options_more, geometry_modify_options as geometry_modify_options, geometry_surface_move as geometry_surface_move, geometry_design_curves as geometry_design_curves, geometry_curve_net as geometry_curve_net, geometry_control_patch as geometry_control_patch  # noqa: F401


def recipe_of(surface, what='This operation'):
    """The rebuildable recipe of a Surface value, or an error that says so."""
    if not isinstance(surface, dict):
        raise ValueError(f'{what} needs a surface')
    spec = surface.get('surface_spec')
    if isinstance(spec, dict) and spec.get('kind') in kinds():
        if spec['kind'] == 'bilinear' and 'corners' not in spec:
            raise ValueError(f'{what}: this bilinear patch has no corners to rebuild it from')
        return json.loads(json.dumps(spec))
    if surface.get('representation') == 'planar polygon face' and surface.get('points'):
        from mtstudio.kernel.geometry_extrusion import polygon_coordinates
        return {'kind': 'polygon', 'points': [list(p) for p in polygon_coordinates(surface['points'])]}
    raise ValueError(f'{what} works on surfaces made by the Surface tools; this surface has no description to rebuild it from')


def shape(recipe):
    """The exact face or shell of a recipe (shared: never change it)."""
    return _shape_cached(json.dumps(recipe, sort_keys=True, separators=(',', ':')))


@kind('body sheet')
def _body_sheet(recipe):
    """A sheet a body tool makes (the run-off of a mould), so the surface tools can work on it."""
    from mtstudio.kernel.geometry_kernel import build_shape
    return build_shape(recipe['build'])


@lru_cache(maxsize=512)
def _shape_cached(key):
    recipe = json.loads(key)
    name = recipe.get('kind')
    _load()
    if name in _KINDS:
        try:
            made = _KINDS[name](recipe)
        except ValueError:
            raise
        except Exception as exc:       # Open CASCADE raises Standard_Failure with terse messages
            raise ValueError(f'Open CASCADE could not build the {name} surface: {exc}') from exc
    elif name in LEGACY:
        from mtstudio.kernel.geometry_thicken import recipe_face
        made = recipe_face(recipe)
    else:
        raise ValueError(f'Unknown surface kind {name!r}')
    if made is None or made.IsNull():
        raise ValueError(f'The {name} surface came out empty')
    return made


def surface_shape(surface, what='This operation'):
    return shape(recipe_of(surface, what))


# ---------------------------------------------------------------- shapes to values
def faces(shape_):
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_face
    found, explorer = [], TopExp_Explorer(shape_, TopAbs_FACE)
    while explorer.More():
        found.append(occ_face(explorer.Current()))
        explorer.Next()
    return found


def area(shape_):
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(shape_, props)
    return props.Mass()


def surface_value(shape_, recipe, representation):
    """The Surface value of an exact face or shell: one preview mesh of all its faces, its area and bounds, and the recipe."""
    from mtstudio.kernel.geometry_surfaces_curves import face_mesh
    found = faces(shape_)
    if not found:
        raise ValueError(f'The {representation} has no faces')
    if len(found) == 1:
        mesh = face_mesh(found[0])
    else:
        vertices, triangles, total, low, high = [], [], 0.0, [math.inf] * 3, [-math.inf] * 3
        for face in found:
            part = face_mesh(face)
            base = len(vertices)
            vertices.extend(part['vertices'])
            triangles.extend([[a + base, b + base, c + base] for a, b, c in part['triangles']])
            total += part['area']
            low = [min(a, b) for a, b in zip(low, part['bounds'][:3])]
            high = [max(a, b) for a, b in zip(high, part['bounds'][3:])]
        if len(vertices) > 200000:
            raise ValueError('Surface preview exceeds the budget')
        mesh = {**face_mesh(found[0]), 'vertices': vertices, 'triangles': triangles, 'area': total, 'bounds': [*low, *high], 'face_count': len(found)}
    mesh.update({'representation': representation, 'surface_spec': recipe})
    return mesh


def joints(name, what):
    """Register the function that lists, for recipes of one kind, the (edge, neighbour, order) joints the surface was asked to make."""
    def register(function):
        _JOINTS[name] = (function, what)
        return function
    return register


@lru_cache(maxsize=512)
def _joints_said(key):
    from mtstudio.kernel.geometry_surface_joints import measure, said
    recipe = json.loads(key)
    out = [text for part in recipe.get('surfaces') or [] for text in _joints_said(json.dumps(part, sort_keys=True, separators=(',', ':')))] if recipe.get('kind') == 'sew' else []
    if recipe.get('kind') in _JOINTS:
        function, what = _JOINTS[recipe['kind']]
        out += said(measure(shape(recipe), function(recipe)), what)
    return out


def make(recipe, representation):
    """Build a recipe and return its Surface value, with a warning where it misses the G1 or G2 it was asked for."""
    value = surface_value(shape(recipe), recipe, representation)
    if missed := _joints_said(json.dumps(recipe, sort_keys=True, separators=(',', ':'))):
        value['warnings'] = list(missed)
    return value


# ---------------------------------------------------------------- inputs
def points_of(raw_points, name='points', least=2):
    from mtstudio.kernel.geometry_kernel import _point
    if not isinstance(raw_points, list):
        raise ValueError(f'{name} must be a list of points')
    points = [list(_point(p, name)) for p in raw_points]
    if len(points) < least:
        raise ValueError(f'{name} needs at least {least} points')
    if any(math.dist(a, b) < 1e-9 for a, b in zip(points, points[1:])):
        raise ValueError(f'Two neighbouring points of {name} are the same point')
    return points


def curve_points(curve, name='curve'):
    """The points along a Curve value (its samples, else its end points)."""
    if isinstance(curve, list):
        return points_of(curve, name)
    if not isinstance(curve, dict):
        raise ValueError(f'{name} must be a curve')
    rows = curve.get('samples') or [p['coordinates'] for p in curve.get('points') or []]
    rows = [list(map(float, p)) for p in rows]
    cleaned = [rows[0]] if rows else []
    for p in rows[1:]:
        if math.dist(p, cleaned[-1]) > 1e-9:
            cleaned.append(p)
    if len(cleaned) < 2:
        raise ValueError(f'{name} has fewer than two distinct points')
    return cleaned


def spline_edge(points, closed=False):
    """An edge through points: a straight line for two, an interpolated spline for more (closed when asked)."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
    from OCP.GeomAPI import GeomAPI_Interpolate
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.occ_compat import harray1_pnt
    if closed and math.dist(points[0], points[-1]) < 1e-9:
        points = points[:-1]
    if len(points) == 2 and not closed:
        return BRepBuilderAPI_MakeEdge(gp_Pnt(*points[0]), gp_Pnt(*points[1])).Edge()
    array = harray1_pnt(1, len(points))
    for number, point in enumerate(points, start=1):
        array.SetValue(number, gp_Pnt(*point))
    interpolation = GeomAPI_Interpolate(array, bool(closed), 1e-9)
    interpolation.Perform()
    if not interpolation.IsDone():
        raise ValueError('A spline could not be fitted through those points: two of them may coincide')
    return BRepBuilderAPI_MakeEdge(interpolation.Curve()).Edge()


def wire_of(edges):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeWire
    maker = BRepBuilderAPI_MakeWire()
    for edge in edges:
        maker.Add(edge)
    if not maker.IsDone():
        raise ValueError('The edges do not join end to end into one wire')
    return maker.Wire()


def vector(raw, names=('dx', 'dy', 'dz'), what='direction'):
    from mtstudio.kernel.geometry_kernel import _direction, _num
    return list(_direction([_num(raw.get(n, 0) or 0, n) for n in names], what))


def edges_of(shape_):
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_edge
    found, explorer = [], TopExp_Explorer(shape_, TopAbs_EDGE)
    while explorer.More():
        edge = occ_edge(explorer.Current())
        if not any(edge.IsSame(e) for e in found):
            found.append(edge)
        explorer.Next()
    return found


def distance(a, b):
    from mtstudio.kernel.true_distance import distance as true_distance
    measure = true_distance(a, b)
    measure.Perform()
    if not measure.IsDone():
        raise ValueError('The distance could not be measured')
    return measure.Value()


def vertex(point):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.gp import gp_Pnt
    return BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex()


def nearest(candidates, point):
    """The shape of a list nearest to a point."""
    target = vertex(point)
    return min(candidates, key=lambda s: distance(s, target))


def face_normal(face, point):
    """The unit normal of a face at the point of it nearest `point`, following the face's orientation."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepLProp import BRepLProp_SLProps
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAPI import GeomAPI_ProjectPointOnSurf
    from OCP.TopAbs import TopAbs_REVERSED
    from OCP.gp import gp_Pnt
    surface = BRep_Tool.Surface_s(face)
    projection = GeomAPI_ProjectPointOnSurf(gp_Pnt(*point), surface)
    u, v = projection.LowerDistanceParameters()
    props = BRepLProp_SLProps(BRepAdaptor_Surface(face), u, v, 1, 1e-9)
    n = props.Normal()
    sign = -1.0 if face.Orientation() == TopAbs_REVERSED else 1.0
    return [sign * n.X(), sign * n.Y(), sign * n.Z()]


def sewn(shapes, tolerance=None):
    """The shapes sewn along the edges they share (BRepBuilderAPI_Sewing): a shell, or a compound of shells when they do not all meet.
    `tolerance` defaults to kernel_options.SEWING."""
    from mtstudio.kernel.kernel_options import sewing as new_sewing
    sewing = new_sewing(tolerance)
    for item in shapes:
        sewing.Add(item)
    sewing.Perform()
    return sewing.SewedShape()


# ---------------------------------------------------------------- curves inside recipes
def curve_recipe(curve, name='curve'):
    """A Curve value as a recipe: {'points': [...], 'mode': 'polyline' | 'spline' | 'fit', 'closed': bool}.

    A polyline keeps its corners (straight segments), an interpolated spline its points (rebuilt exactly), and any other curve (a section line,
    a fitted curve) its samples, approximated by one B-spline within a micrometre. A plain list of points is a spline through them."""
    if isinstance(curve, list):
        return {'points': points_of(curve, name), 'mode': 'spline', 'closed': False}
    if not isinstance(curve, dict):
        raise ValueError(f'{name} must be a curve')
    if isinstance(curve.get('curve_spec'), dict):
        return json.loads(json.dumps(curve['curve_spec']))
    closed = bool(curve.get('closed'))
    if curve.get('kind') == 'polyline' and curve.get('points'):
        return {'points': points_of(curve['points'], name), 'mode': 'polyline', 'closed': closed}
    if curve.get('kind') == 'interpolated B-spline' and curve.get('points'):
        return {'points': points_of(curve['points'], name), 'mode': 'spline', 'closed': closed}
    if curve.get('kind') == 'rounded polyline' and curve.get('points') and curve.get('radius'):
        # its true lines and arcs: one spline fitted through its samples swings far out, since a long side has samples only at its ends
        from mtstudio.kernel.geometry_kernel import _rounded_pieces
        corners = [list(map(float, p)) for p in points_of(curve['points'], name)]
        parts = [{'points': [list(piece[1]), list(piece[2])], 'mode': 'polyline', 'closed': False} if piece[0] == 'line'
                 else {'points': [list(piece[1]), list(piece[2]), list(piece[3])], 'mode': 'arc', 'closed': False}
                 for piece in _rounded_pieces(corners, float(curve['radius']))]
        return {'mode': 'chain', 'parts': parts, 'closed': math.dist(corners[0], corners[-1]) < 1e-9}
    points = curve_points(curve, name)
    if closed and math.dist(points[0], points[-1]) < 1e-9:
        points = points[:-1]
    return {'points': [[round(c, 12) for c in p] for p in points], 'mode': 'fit' if len(points) > 12 else 'spline', 'closed': closed}


def curve_edges(recipe):
    """The edges of a curve recipe, in order."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
    from OCP.gp import gp_Pnt
    if recipe.get('mode') == 'bspline':
        return [BRepBuilderAPI_MakeEdge(bspline_from_recipe(recipe)).Edge()]
    if recipe.get('mode') == 'chain':      # edges of a body end to end (geometry_surface_options_more.chain_recipe), each part exact
        return [edge for part in recipe['parts'] for edge in curve_edges(part)]
    points, closed = [list(p) for p in recipe['points']], bool(recipe.get('closed'))
    if recipe.get('mode') in ('arc', 'circle'):      # through three points (ops/part_link.py)
        from OCP.GC import GC_MakeArcOfCircle, GC_MakeCircle
        made = (GC_MakeArcOfCircle if recipe['mode'] == 'arc' else GC_MakeCircle)(*(gp_Pnt(*p) for p in points[:3]))
        if not made.IsDone():
            raise ValueError('The three points lie on one line, so no arc or circle goes through them')
        return [BRepBuilderAPI_MakeEdge(made.Value()).Edge()]
    if recipe.get('mode') == 'polyline':
        rows = points + ([points[0]] if closed and math.dist(points[0], points[-1]) > 1e-9 else [])
        return [BRepBuilderAPI_MakeEdge(gp_Pnt(*a), gp_Pnt(*b)).Edge() for a, b in zip(rows, rows[1:])]
    if recipe.get('mode') == 'fit':
        return [BRepBuilderAPI_MakeEdge(fitted_curve(points, closed)).Edge()]
    return [spline_edge(points, closed)]


def curve_wire(recipe):
    return wire_of(curve_edges(recipe))


def fitted_curve(points, closed=False, tolerance=1e-6):
    """One B-spline within `tolerance` of many points (a section line, a scanned edge)."""
    from OCP.GeomAPI import GeomAPI_PointsToBSpline
    from OCP.GeomAbs import GeomAbs_C2
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.occ_compat import harray1_pnt
    rows = points + ([points[0]] if closed else [])
    array = harray1_pnt(1, len(rows))
    for number, point in enumerate(rows, start=1):
        array.SetValue(number, gp_Pnt(*point))
    fit = GeomAPI_PointsToBSpline(array, 3, 8, GeomAbs_C2, tolerance)
    if not fit.IsDone():
        raise ValueError('No smooth curve could be fitted through those points')
    return fit.Curve()


def bspline_of_edge(edge):
    """The B-spline curve of an edge, trimmed to the edge."""
    from OCP.BRep import BRep_Tool
    from OCP.Geom import Geom_TrimmedCurve
    from OCP.GeomConvert import GeomConvert
    curve = BRep_Tool.Curve_s(edge, 0.0, 0.0)
    first, last = BRep_Tool.Range_s(edge)
    return GeomConvert.CurveToBSplineCurve_s(Geom_TrimmedCurve(curve, first, last))


def curve_value(edge_or_wire, recipe, kind_name):
    """A Curve value of exact edges: samples for display, true length, end points and the recipe it was made from."""
    from OCP.BRep import BRep_Tool
    from OCP.TopAbs import TopAbs_EDGE
    from mtstudio.kernel.geometry_section_curves import wire_samples, _length
    wire = edge_or_wire if edge_or_wire.ShapeType() != TopAbs_EDGE else wire_of([edge_or_wire])
    length = _length(wire)
    samples = wire_samples(wire, length)
    closed = BRep_Tool.IsClosed_s(wire)
    return {'backend': 'Open CASCADE', 'status': 'valid', 'valid': True, 'kind': kind_name, 'length': length, 'closed': closed,
            'segment_count': len(edges_of(wire)), 'points': [{'coordinates': list(samples[0])}, {'coordinates': list(samples[-1])}],
            'samples': samples, 'curve_spec': recipe}


def bspline_recipe(curve):
    """An exact B-spline curve as a curve recipe: degree, poles, weights, knots and multiplicities."""
    poles = curve.Poles()
    # weights one by one: Weights() hands Python the curve's own array of a rational curve, which Python then frees (a heap corruption)
    weights = [curve.Weight(i) for i in range(1, curve.NbPoles() + 1)] if curve.IsRational() else []
    knots, mults = curve.Knots(), curve.Multiplicities()
    return {'mode': 'bspline', 'degree': curve.Degree(), 'periodic': curve.IsPeriodic(), 'closed': curve.IsClosed(),
            'poles': [[poles.Value(i).X(), poles.Value(i).Y(), poles.Value(i).Z()] for i in range(poles.Lower(), poles.Upper() + 1)],
            'weights': weights,
            'knots': [knots.Value(i) for i in range(knots.Lower(), knots.Upper() + 1)],
            'mults': [mults.Value(i) for i in range(mults.Lower(), mults.Upper() + 1)]}


def arrays():
    """OCP 8 keeps its arrays in OCP.collections; older builds in TColStd / TColgp."""
    try:
        from OCP.collections import Array1_double, Array1_gp_Pnt, Array1_int, Array2_gp_Pnt
        return Array1_double, Array1_int, Array1_gp_Pnt, Array2_gp_Pnt
    except ImportError:
        from OCP.TColStd import TColStd_Array1OfInteger, TColStd_Array1OfReal
        from OCP.TColgp import TColgp_Array1OfPnt, TColgp_Array2OfPnt
        return TColStd_Array1OfReal, TColStd_Array1OfInteger, TColgp_Array1OfPnt, TColgp_Array2OfPnt


def bspline_from_recipe(recipe):
    from OCP.Geom import Geom_BSplineCurve
    from OCP.gp import gp_Pnt
    Reals, Ints, Points, _ = arrays()
    poles = Points(1, len(recipe['poles']))
    for i, p in enumerate(recipe['poles'], start=1):
        poles.SetValue(i, gp_Pnt(*p))
    knots, mults = Reals(1, len(recipe['knots'])), Ints(1, len(recipe['mults']))
    for i, k in enumerate(recipe['knots'], start=1):
        knots.SetValue(i, k)
    for i, m in enumerate(recipe['mults'], start=1):
        mults.SetValue(i, int(m))
    if recipe.get('weights') and any(abs(w - 1.0) > 1e-15 for w in recipe['weights']):
        weights = Reals(1, len(recipe['weights']))
        for i, w in enumerate(recipe['weights'], start=1):
            weights.SetValue(i, w)
        return Geom_BSplineCurve(poles, weights, knots, mults, int(recipe['degree']), bool(recipe.get('periodic')))
    return Geom_BSplineCurve(poles, knots, mults, int(recipe['degree']), bool(recipe.get('periodic')))
