"""Spline cables, route stations, branches, flanges, caps and reducers.

`spline_cable` lays a cable on a smooth curve: a cubic spline through the two ports and the waypoints, leaving and arriving along the ports' directions, swept with a
round section. The curve's tightest bend is measured along its whole length (the curvature is sampled, not only read at the waypoints) and checked against the cable
type's minimum bend radius by the route check. `route_station` finds the point a distance along a route and the direction a branch leaves in; `pipe_branch` puts a tee
there, its branch sized from the same standard, and says what connection the branch table allows (a tee for equal sizes, a reducing tee for a smaller branch, an olet for a
branch no more than half the header). `pipe_flange`, `pipe_cap` and `pipe_reducer` are the fittings at the ends of a run, each with its ports."""
from __future__ import annotations

import json
import math
from functools import lru_cache

from mtstudio.kernel.geometry_pipes import SPECS, _curve_points, _mul, _pack, _sized, _sub, _unit


def _add(*vectors):
    return [sum(c) for c in zip(*vectors)]


# ---------------------------------------------------------------- spline cables
def _rounded(points, radius):
    """The waypoints as a dense run of points on the path rounded at every corner with the cable's minimum radius, so a spline through them keeps to that radius instead
    of overshooting at a waypoint. A route whose corners cannot be rounded that gently (two bends too close, a doubling back) is refused with the numbers."""
    from mtstudio.kernel.geometry_tube import layout
    try:
        pieces, _, _ = layout(points, radius)
    except ValueError as error:
        raise ValueError(f'The cable cannot be routed with its minimum bend radius of {radius * 1000:.1f} mm: {error}')
    total = sum(math.dist(p[1], p[2]) if p[0] == 'line' else math.dist(p[1], p[3]) * 1.2 for p in pieces)
    step = max(radius / 3, total / 220)   # dense enough that the spline follows the arcs (a cubic through sparse points overshoots), within the 256-point limit
    dense = [list(pieces[0][1])]
    for piece in pieces:
        if piece[0] == 'line':
            parts = max(1, math.ceil(math.dist(piece[1], piece[2]) / step))
            dense += [[a + (b_ - a) * k / parts for a, b_ in zip(piece[1], piece[2])] for k in range(1, parts + 1)]
        else:
            a, m, c = piece[1], piece[2], piece[3]
            parts = max(2, math.ceil(math.dist(a, c) * 1.2 / step))
            dense += [_arc_point(a, m, c, k / parts) for k in range(1, parts)] + [list(c)]
    cleaned = [dense[0]]
    for p in dense[1:]:
        if math.dist(p, cleaned[-1]) > 1e-6:
            cleaned.append(p)
    return cleaned


def _arc_point(a, m, c, t):
    """The point a fraction t along the circular arc through a, m, c (t = 0 is a, t = 1 is c)."""
    u, v = _sub(m, a), _sub(c, a)
    uu, vv, uv = sum(x * x for x in u), sum(x * x for x in v), sum(x * y for x, y in zip(u, v))
    det = uu * vv - uv * uv
    s_, t_ = (vv * (uu - uv)) / (2 * det), (uu * (vv - uv)) / (2 * det)
    centre = [a[k] + s_ * u[k] + t_ * v[k] for k in range(3)]
    ra, rc, rm = _sub(a, centre), _sub(c, centre), _sub(m, centre)
    radius = math.sqrt(sum(x * x for x in ra))
    cosine = max(-1.0, min(1.0, sum(x * y for x, y in zip(ra, rc)) / (radius * radius)))
    sweep = math.acos(cosine)
    # which way round: the middle point sits halfway, so the arc is the short way when the middle is on the same side as the chord's midpoint of the short arc
    if sum(x * y for x, y in zip(_add(ra, rc), rm)) < 0:
        sweep = 2 * math.pi - sweep
    axis = [ra[1] * rm[2] - ra[2] * rm[1], ra[2] * rm[0] - ra[0] * rm[2], ra[0] * rm[1] - ra[1] * rm[0]]
    norm = math.sqrt(sum(x * x for x in axis))
    axis = [x / norm for x in axis]
    angle = sweep * t
    c0, s0 = math.cos(angle), math.sin(angle)
    cross = [axis[1] * ra[2] - axis[2] * ra[1], axis[2] * ra[0] - axis[0] * ra[2], axis[0] * ra[1] - axis[1] * ra[0]]
    dot = sum(x * y for x, y in zip(axis, ra))
    rotated = [ra[k] * c0 + cross[k] * s0 + axis[k] * dot * (1 - c0) for k in range(3)]
    return [centre[k] + rotated[k] for k in range(3)]


def _spine(points, d_start, d_end):
    from OCP.GeomAPI import GeomAPI_Interpolate
    from OCP.gp import gp_Pnt, gp_Vec
    from mtstudio.kernel.occ_compat import harray1_pnt
    array = harray1_pnt(1, len(points))
    for i, p in enumerate(points, 1):
        array.SetValue(i, gp_Pnt(*p))
    curves = []
    for pinned in (True, False):   # pinned to the port directions, or with natural ends when the pinned fit loops back on itself near an end
        builder = GeomAPI_Interpolate(array, False, 1e-7)
        if pinned:
            builder.Load(gp_Vec(*d_start), gp_Vec(*d_end), True)
        builder.Perform()
        if builder.IsDone():
            curves.append(builder.Curve())
    if not curves:
        raise ValueError('The cable curve could not be fitted through its points: check that the waypoints are in order and not on top of each other')
    if len(curves) == 1 or _measure(curves[0], 200)[1] >= 0.5 * _measure(curves[1], 200)[1]:
        return curves[0]
    return curves[1]


def _measure(curve, samples=400):
    """(length, tightest radius, sampled points) of a Geom curve: the curvature is read along its whole length."""
    from OCP.GCPnts import GCPnts_AbscissaPoint
    from OCP.Geom import Geom_Curve
    from OCP.GeomAdaptor import GeomAdaptor_Curve
    from OCP.GeomLProp import GeomLProp_CLProps
    first, last = curve.FirstParameter(), curve.LastParameter()
    length = GCPnts_AbscissaPoint.Length_s(GeomAdaptor_Curve(curve))
    properties = GeomLProp_CLProps(curve, 2, 1e-9)
    worst, points = 0.0, []
    for k in range(samples + 1):
        properties.SetParameter(first + (last - first) * k / samples)
        point = properties.Value()
        points.append([point.X(), point.Y(), point.Z()])
        if properties.IsTangentDefined():
            worst = max(worst, properties.Curvature())
    return length, (1.0 / worst if worst > 1e-9 else math.inf), points


def spline_cable(raw):
    from mtstudio.kernel.geometry_kernel import _num, native_solid, op_assign_material
    from mtstudio.kernel.geometry_pipes import _dir, _pt, cable_types
    pack = _pack('cable_types.json')
    cable = str(raw.get('cableType') or '').strip()
    if cable not in pack:
        raise ValueError(f"cableType must be one of: {', '.join(cable_types())}")
    spec = pack[cable]
    motion = str(raw.get('motion') or 'static').strip().lower()
    if motion not in ('static', 'dynamic'):
        raise ValueError('motion must be static or dynamic')
    od = _num(raw.get('outsideDiameter', 0.0), 'outsideDiameter', nonnegative=True) or spec['outsideDiameter'] / 1000
    rule = od * float(spec['minRadiusDynamic' if motion == 'dynamic' else 'minRadiusStatic'])
    start, end = _pt(raw['startPort'], 'startPort'), _pt(raw['endPort'], 'endPort')
    d0, d1 = _dir(raw['startPort'], 'startPort'), _dir(raw['endPort'], 'endPort')
    stub0 = max(_num(raw.get('startStub', 0.0), 'startStub', nonnegative=True), rule * 1.25)   # leave and arrive straight for at least the minimum bend radius
    stub1 = max(_num(raw.get('endStub', 0.0), 'endStub', nonnegative=True), rule * 1.25)
    via = [_pt(p, 'via') for p in raw.get('via') or []]
    chain = [start, _add(start, _mul(stub0, d0)), *via, _add(end, _mul(stub1, d1)), end]
    cleaned = [chain[0]]
    for p in chain[1:]:
        if math.dist(p, cleaned[-1]) > 1e-6:
            cleaned.append(p)
    for k in range(1, len(cleaned) - 1):   # a smooth curve cannot turn back on itself between waypoints
        before, after = _unit(_sub(cleaned[k], cleaned[k - 1])), _unit(_sub(cleaned[k + 1], cleaned[k]))
        if sum(x * y for x, y in zip(before, after)) < -0.5:
            raise ValueError(f'The cable doubles back at waypoint {k}: a smooth curve cannot turn more than 120 degrees at a point; add waypoints to take the turn in steps')
    cleaned = _rounded(cleaned, rule * 1.25)   # (the stubs are longer than the bend reach, so the first bend fits) the cubic through the samples overshoots a little: lay out wider so the measured radius stays above the rule
    curve = _spine(cleaned, d0, [-c for c in d1])
    length, tightest, sampled = _measure(curve)
    if tightest < od / 2:
        raise ValueError(f'The cable curve bends with a radius of {tightest * 1000:.1f} mm, tighter than the cable itself ({od * 500:.1f} mm radius): move the waypoints apart')
    solid = native_solid({'op': 'spline_cable', 'points': cleaned, 'start': d0, 'end': [-c for c in d1], 'od': od})
    slack = _num(raw.get('slack', 0.0), 'slack', nonnegative=True)
    label = str(raw.get('label') or '').strip()
    props = {'Run': 'cable', 'Stock': cable, 'Description': f'Cable {cable} on a spline', 'Cable length': f'{(length + slack) * 1000:.1f} mm', 'Tightest radius': f'{tightest * 1000:.1f} mm'}
    if label:
        props['Wire'] = label
    solid['properties'] = props
    solid['color'] = str(raw.get('color') or spec.get('color') or '#222222')
    sheath = str(raw.get('material') or spec.get('material') or 'Rubber').strip()
    if sheath:
        color = solid['color']
        solid = op_assign_material({'solid': solid, 'material': sheath})
        solid['color'] = color
    thin = sampled[::5] + ([sampled[-1]] if (len(sampled) - 1) % 5 else [])
    solid['run'] = {'kind': 'cable', 'line': label, 'points': thin, 'start': start, 'end': end, 'startDirection': d0, 'endDirection': d1, 'outsideDiameter': od, 'wall': 0.0,
                    'radii': [], 'minBendRadius': rule, 'minCurveRadius': tightest, 'spline': True, 'length': length, 'bends': 0, 'cableType': cable, 'motion': motion, 'slack': slack,
                    'massPerMetre': spec.get('massPerMetre', 0.0), 'cable': cable}
    return solid, length, tightest


LIGHT_TOLERANCE = 1e-4   # a refit may stray from the route by at most 0.1 mm


def _light(curve):
    """The curve refitted with few knots, or the curve itself when no refit keeps to it. A refit is only kept when it stays within
    LIGHT_TOLERANCE of the route: Open CASCADE's approximation reports success with any error, and the RoadBike's rear brake hose was laid
    333 mm off its waypoints (down the front of the seat tube, through the bottle) by a refit asked for 1e-6 (finding F46). The cable is
    swept as straights and bends sampled from this curve, not as the spline, so the original curve is always safe to fall back on; the refit
    only made sense when the spline itself was swept (that crashed Open CASCADE on a long hose, finding F28)."""
    from OCP.GeomAbs import GeomAbs_C2
    from OCP.GeomConvert import GeomConvert_ApproxCurve
    for tolerance, spans in ((1e-6, 30), (1e-5, 60), (1e-4, 120)):
        fit = GeomConvert_ApproxCurve(curve, tolerance, GeomAbs_C2, spans, 5)
        if fit.IsDone() and fit.HasResult() and fit.MaxError() <= LIGHT_TOLERANCE:
            return fit.Curve()
    return curve


def make_spline_cable(s):
    """The cable's solid: its spline sampled every 20 mm or so and swept as straights joined by true bends (the Bent tube build). Sweeping
    the spline itself crashes Open CASCADE (an access violation that ends the program, not an error) on some routes even after a refit:
    a bicycle's front brake hose did, every time (RoadBike build, finding F28). Straights and arcs sweep cleanly."""
    from mtstudio.kernel.geometry_tube import _make_bent_tube
    curve = _light(_spine(s['points'], s['start'], s['end']))
    first, last = curve.FirstParameter(), curve.LastParameter()
    length, _, _ = _measure(curve)
    count = max(8, min(150, int(length / 0.02)))
    points = []
    for i in range(count + 1):
        q = curve.Value(first + (last - first) * i / count)
        points.append([q.X(), q.Y(), q.Z()])
    # a corner that hardly turns has no arc to bend round (three points in a line): leave such samples out, the straight runs through them
    kept = [points[0]]
    for k in range(1, len(points) - 1):
        before, after = _unit(_sub(points[k], kept[-1])), _unit(_sub(points[k + 1], points[k]))
        if sum(x * y for x, y in zip(before, after)) < math.cos(math.radians(0.5)):
            kept.append(points[k])
    kept.append(points[-1])
    points = kept
    # every corner gets the largest bend that fits half of each straight beside it (at most 50 mm); a corner whose bend would be tighter
    # than the cable itself is merged away (its point left out) and the radii found again (RoadBike: one short segment, one radius for all,
    # failed a gear cable)
    for _ in range(len(points)):
        radii, worst = [], None
        for k in range(1, len(points) - 1):
            before, after = _sub(points[k], points[k - 1]), _sub(points[k + 1], points[k])
            turn = math.acos(max(-1.0, min(1.0, sum(x * y for x, y in zip(_unit(before), _unit(after))))))
            reach = 0.45 * min(math.dist(points[k - 1], points[k]), math.dist(points[k], points[k + 1]))
            radius = min(0.05, reach / math.tan(turn / 2)) if turn > 1e-9 else 0.05
            radii.append(radius)
            if radius < s['od'] * 0.6 and (worst is None or radius < radii[worst - 1]):
                worst = k
        if worst is None:
            break
        points = points[:worst] + points[worst + 1:]
    try:
        return _make_bent_tube({'points': points, 'radius': 0.0, 'radii': radii, 'diameter': s['od'], 'wall': 0.0})
    except (ValueError, RuntimeError, Exception):
        pass
    raise ValueError('The cable route turns too sharply between its samples to be swept: move the waypoints apart')


# ---------------------------------------------------------------- stations and branches
def _station(curve, distance, angle):
    points = _curve_points(curve)
    walked = 0.0
    for a, b in zip(points, points[1:]):
        step = math.dist(a, b)
        if distance <= walked + step + 1e-12:
            tangent = _unit(_sub(b, a))
            position = _add(a, _mul(distance - walked, tangent))
            up = [0.0, 0.0, 1.0] if abs(tangent[2]) < 0.99 else [1.0, 0.0, 0.0]
            across = _unit(_sub(up, _mul(sum(u * t for u, t in zip(up, tangent)), tangent)))
            side = [tangent[1] * across[2] - tangent[2] * across[1], tangent[2] * across[0] - tangent[0] * across[2], tangent[0] * across[1] - tangent[1] * across[0]]
            branch = _add(_mul(math.cos(angle), across), _mul(math.sin(angle), side))
            return position, tangent, branch
        walked += step
    raise ValueError(f'The route is only {walked * 1000:.0f} mm long: there is no station {distance * 1000:.0f} mm along it')


def route_station(raw):
    from mtstudio.kernel.geometry_kernel import _num
    position, tangent, branch = _station(raw['route'], _num(raw['distance'], 'distance', nonnegative=True), _num(raw.get('angle', 0.0), 'angle'))
    return {'point': {'coordinates': position, 'direction': branch}, 'header': {'coordinates': position, 'direction': tangent}}


def branch_connection(header_od, branch_od):
    """What the branch table allows for a branch of this size on this header: a tee, a reducing tee, or an olet (a branch no more than half the header)."""
    ratio = branch_od / header_od
    if ratio > 1 + 1e-9:
        raise ValueError(f'A branch of {branch_od * 1000:g} mm cannot come off a header of {header_od * 1000:g} mm: the branch is larger')
    if ratio >= 0.999:
        return 'tee'
    return 'olet' if ratio <= 0.5 else 'reducing tee'


def pipe_branch(raw):
    """A tee on a route at a station: the header runs along the route there, the branch leaves at `angle` round it, sized from the same standard."""
    from mtstudio.kernel.geometry_kernel import _num
    from mtstudio.kernel.geometry_pipefit import pipe_tee
    raw, row = _sized({**raw, 'radius': raw.get('radius') or 1.0})
    standard = str(raw.get('standard') or '').strip()
    from mtstudio.kernel.geometry_pipes import pipe_size
    branch = pipe_size({'standard': standard, 'size': str(raw.get('branchSize') or '').strip()}) if standard else None
    if branch is None:
        raise ValueError('A branch needs a standard and a branchSize, for example EN 10255 medium and DN25')
    od, wall = raw['outsideDiameter'], raw['wall']
    connection = branch_connection(od, branch['outsideDiameter'])
    position, tangent, direction = _station(raw['route'], _num(raw['distance'], 'distance', nonnegative=True), _num(raw.get('angle', 0.0), 'angle'))
    tee = pipe_tee({'at': {'coordinates': position}, 'headerDx': tangent[0], 'headerDy': tangent[1], 'headerDz': tangent[2], 'branchDx': direction[0], 'branchDy': direction[1],
                    'branchDz': direction[2], 'outsideDiameter': od, 'wall': wall, 'branchDiameter': branch['outsideDiameter'], 'branchWall': branch['wall'],
                    'material': raw.get('material') or 'Steel'})
    tee['properties'] = {**tee['properties'], 'Part number': f"{connection.upper()} {od * 1000:g}x{branch['outsideDiameter'] * 1000:g}", 'Description': f'Branch connection: {connection}',
                         'Branch table': f"{raw.get('size')} header, {raw.get('branchSize')} branch: {connection}"}
    return tee


# ---------------------------------------------------------------- flanges, caps and reducers
@lru_cache(maxsize=None)
def _flanges():
    return json.loads((SPECS / 'flanges.json').read_text(encoding='utf-8'))


def _place(raw, name='at'):
    from mtstudio.kernel.geometry_kernel import _point
    point = raw[name]
    direction = point.get('direction') if isinstance(point, dict) else None
    if not direction:
        raise ValueError('Place this fitting with a point that carries a direction (Port in gives one): the direction is the way the pipe runs into the fitting')
    return list(_point(point, name)), _unit([float(c) for c in direction])


def pipe_flange(raw):
    """A weld-neck flange on the end of a pipe: a neck of the pipe's own size, the disc with its bolt holes, a port back to the pipe and one on the raised face."""
    from mtstudio.kernel.geometry_kernel import _num, native_solid, op_assign_material
    raw, row = _sized({**raw, 'radius': raw.get('radius') or 1.0})
    table = _flanges()
    size = str(raw.get('flangeSize') or '').strip()
    if size not in table['sizes']:
        raise ValueError(f"flange size must be one of: {', '.join(table['sizes'])}")
    outer, circle, holes, bolt, thick = (v / 1000 if k != 2 else v for k, v in enumerate(table['sizes'][size]))
    od, wall = raw['outsideDiameter'], raw['wall']
    at, direction = _place(raw)
    neck = max(thick, 0.02)
    solid = native_solid({'op': 'pipe_flange', 'at': at, 'dir': direction, 'od': od, 'wall': wall, 'outer': outer, 'circle': circle, 'holes': int(holes), 'bolt': bolt, 'thick': thick, 'neck': neck})
    solid['properties'] = {'Part number': f"FLANGE {table['standard']} {size}", 'Description': f"Weld-neck flange {table['standard']} {size}, {int(holes)} x {bolt * 1000:g} mm holes on {circle * 1000:g} mm", 'Standard': table['standard']}
    solid['ports'] = [{'name': 'pipe', 'position': at, 'direction': [-c for c in direction], 'size': od, 'kind': 'pipe', 'standard': '', 'stub': 0.0},
                      {'name': 'face', 'position': _add(at, _mul(neck + thick, direction)), 'direction': direction, 'size': od, 'kind': 'flange', 'standard': f"{table['standard']} {size}", 'stub': 0.0}]
    material = str(raw.get('material') or '').strip()
    return op_assign_material({'solid': solid, 'material': material}) if material else solid


def make_flange(s):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _single_solid
    from mtstudio.kernel.sketch import plane_basis

    def cyl(origin, radius, length, direction=None):
        return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*origin), gp_Dir(*(direction or s['dir']))), radius, length).Shape()
    at, d = s['at'], s['dir']
    disc_at = _add(at, _mul(s['neck'], d))
    body = _boolean_shape('union', cyl(at, s['od'] / 2, s['neck'] + 1e-6), cyl(disc_at, s['outer'] / 2, s['thick']))
    bore = cyl(_sub(at, _mul(1e-4, d)), s['od'] / 2 - s['wall'], s['neck'] + s['thick'] + 2e-4)
    body = _boolean_shape('difference', body, bore)
    u, v, _ = plane_basis(list(d))
    for k in range(s['holes']):
        angle = 2 * math.pi * k / s['holes']
        centre = _add(disc_at, _mul(s['circle'] / 2 * math.cos(angle), list(u)), _mul(s['circle'] / 2 * math.sin(angle), list(v)))
        body = _boolean_shape('difference', body, cyl(_sub(centre, _mul(1e-4, d)), s['bolt'] / 2, s['thick'] + 2e-4))
    return _single_solid(body, 'flange')


def pipe_cap(raw):
    """An end cap closing a pipe: a short stub of the pipe's size, closed by a plate one and a half walls thick. One port, back to the pipe."""
    from mtstudio.kernel.geometry_kernel import native_solid, op_assign_material
    raw, row = _sized({**raw, 'radius': raw.get('radius') or 1.0})
    od, wall = raw['outsideDiameter'], raw['wall']
    at, direction = _place(raw)
    plate = max(1.5 * wall, 0.002)
    stub = max(0.3 * od, 0.01)
    solid = native_solid({'op': 'pipe_cap', 'at': at, 'dir': direction, 'od': od, 'wall': wall, 'plate': plate, 'stub': stub})
    solid['properties'] = {'Part number': f'CAP {od * 1000:g}x{wall * 1000:g}', 'Description': 'Pipe end cap', 'Standard': 'butt-weld cap'}
    solid['ports'] = [{'name': 'pipe', 'position': at, 'direction': [-c for c in direction], 'size': od, 'kind': 'pipe', 'standard': '', 'stub': 0.0}]
    material = str(raw.get('material') or '').strip()
    return op_assign_material({'solid': solid, 'material': material}) if material else solid


def make_cap(s):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _single_solid
    at, d = s['at'], s['dir']
    length = s['stub'] + s['plate']
    body = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*at), gp_Dir(*d)), s['od'] / 2, length).Shape()
    bore = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*_sub(at, _mul(1e-4, d))), gp_Dir(*d)), s['od'] / 2 - s['wall'], s['stub'] + 1e-4).Shape()
    return _single_solid(_boolean_shape('difference', body, bore), 'cap')


def pipe_reducer(raw):
    """A concentric reducer between two pipe sizes: a cone shell from the first diameter to the second, three times the difference long (at least the larger diameter)."""
    from mtstudio.kernel.geometry_kernel import _num, native_solid, op_assign_material
    raw, row = _sized({**raw, 'radius': raw.get('radius') or 1.0})
    od, wall = raw['outsideDiameter'], raw['wall']
    od2, wall2 = _num(raw['smallDiameter'], 'smallDiameter', positive=True), _num(raw.get('smallWall', 0.0), 'smallWall', nonnegative=True) or wall
    if od2 >= od:
        raise ValueError('A reducer goes from a larger pipe to a smaller one: smallDiameter must be less than the outside diameter')
    at, direction = _place(raw)
    length = _num(raw.get('length', 0.0), 'length', nonnegative=True) or max(3 * (od - od2), od)
    solid = native_solid({'op': 'pipe_reducer', 'at': at, 'dir': direction, 'od': od, 'wall': wall, 'od2': od2, 'wall2': wall2, 'length': length})
    solid['properties'] = {'Part number': f'REDUCER {od * 1000:g}x{od2 * 1000:g}', 'Description': 'Concentric reducer', 'Standard': 'butt-weld reducer'}
    solid['ports'] = [{'name': 'large', 'position': at, 'direction': [-c for c in direction], 'size': od, 'kind': 'pipe', 'standard': '', 'stub': 0.0},
                      {'name': 'small', 'position': _add(at, _mul(length, direction)), 'direction': direction, 'size': od2, 'kind': 'pipe', 'standard': '', 'stub': 0.0}]
    material = str(raw.get('material') or '').strip()
    return op_assign_material({'solid': solid, 'material': material}) if material else solid


def make_reducer(s):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCone
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _single_solid
    at, d = s['at'], s['dir']
    outer = BRepPrimAPI_MakeCone(gp_Ax2(gp_Pnt(*at), gp_Dir(*d)), s['od'] / 2, s['od2'] / 2, s['length']).Shape()
    inner = BRepPrimAPI_MakeCone(gp_Ax2(gp_Pnt(*_sub(at, _mul(1e-4, d))), gp_Dir(*d)), s['od'] / 2 - s['wall'], s['od2'] / 2 - s['wall2'], s['length'] + 2e-4).Shape()
    return _single_solid(_boolean_shape('difference', outer, inner), 'reducer')
