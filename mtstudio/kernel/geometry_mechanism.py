"""Mechanisms: the joints, couplings, mates, origins, components and grounding of Assemble (work package P4).

Every move here is rigid and goes through `_transformed(kind='frame')`, so the part keeps its shared geometry (shape.Moved), its material, properties,
ports, holes and sheet-metal record. Angles are radians and lengths metres, as everywhere in the kernel.

Joints (a part's frame onto a parent's frame, as RevoluteJoint does, then the motion the type allows):
- ball       turns about the shared origin in any direction: `tilt` off the axis toward `heading`, then `spin` about its own axis; tilt within `coneAngle`
- planar     slides over the parent's plane by offsetX, offsetY (in the plane's own x and y) and turns about its normal by angle, each within limits
- pin-slot   turns about the pin axis and slides along a slot direction across it

Couplings (a part where it is drawn, moved by another joint's value, so one Drive joints slider moves both):
- gear            turns about its axis by -ratio x the driver's angle (an internal gear or a belt turns the same way: +ratio)
- rack and pinion a rack slides by pitch radius x the pinion angle, or a pinion turns by rack travel / pitch radius
- screw           turns by angle and advances pitch per turn along the axis (right or left hand)
- cam             a follower slides along its line so that it touches the cam turned by the cam angle

A motion link gives a value (an angle and a length) of ratio x driver + offset, to tie one joint to another.

A joint origin is a named frame (a point and an axis) kept on a part (a `ports` record of kind 'joint', so every move carries it); OriginJoint puts a part's
origin onto a parent's origin with a typed joint. Constrain solves one mate (coincident, distance, angle, parallel, perpendicular, tangent, concentric) between
a face or edge picked on the part and one picked on the parent with the smallest rigid move of the part. Ground undoes the moves of one part and makes the
same move on all the others, so that part stays where it was drawn and the joints move the rest. Bodies of one part become components with BodyOfSolid.
"""
from __future__ import annotations

import math

TOL = 1e-9


# ---------------------------------------------------------------- small vector helpers
def _sub(a, b):
    return [a[i] - b[i] for i in range(3)]


def _add(a, b):
    return [a[i] + b[i] for i in range(3)]


def _mul(a, k):
    return [c * k for c in a]


def _dot(a, b):
    return sum(a[i] * b[i] for i in range(3))


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _norm(a):
    return math.sqrt(_dot(a, a))


def _unit(a, what='direction'):
    n = _norm(a)
    if n <= TOL:
        raise ValueError(f'The {what} has no length')
    return [c / n for c in a]


def _perpendicular(a):
    """A unit vector at right angles to `a`: the world axis least along it, made square to it."""
    a = _unit(a)
    world = min(([1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]), key=lambda w: abs(_dot(w, a)))
    return _unit(_sub(world, _mul(a, _dot(world, a))))


def _plane_axes(normal):
    """The x and y directions of a plane with this normal: x is the world X made square to the normal (world Y when the normal is along X)."""
    n = _unit(normal)
    ref = [1.0, 0.0, 0.0] if abs(n[0]) < 0.9 else [0.0, 1.0, 0.0]
    x = _unit(_sub(ref, _mul(n, _dot(ref, n))))
    return x, _cross(n, x)


def _angle_between(a, b):
    c = max(-1.0, min(1.0, _dot(_unit(a), _unit(b))))
    return math.acos(c)


# ---------------------------------------------------------------- transformations
def _rotation(point, axis, angle):
    from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf
    trsf = gp_Trsf()
    if abs(angle) > 0:
        trsf.SetRotation(gp_Ax1(gp_Pnt(*point), gp_Dir(*_unit(axis))), angle)
    return trsf


def _translation(vector):
    from OCP.gp import gp_Trsf, gp_Vec
    trsf = gp_Trsf()
    trsf.SetTranslation(gp_Vec(*vector))
    return trsf


def _then(*steps):
    """The transformation that does `steps` in order (the first one first)."""
    from OCP.gp import gp_Trsf
    total = gp_Trsf()
    for step in steps:
        total = step.Multiplied(total)
    return total


def _matrix(trsf):
    return [[trsf.Value(row, col) for col in range(1, 5)] for row in range(1, 4)]


def start_moves(raw, key, count):
    """The start poses of a solve (audit AS-017, the 3D view's drag): `key` holds 12 numbers per moving part (3 x 4, the turn and then the shift in
    metres), each the move from where the part is drawn to where the solve starts. None when empty: the solve starts where the parts are drawn."""
    from OCP.gp import gp_Trsf
    values = [float(v) for v in raw.get(key) or []]
    if not values:
        return None
    if len(values) != 12 * count:
        raise ValueError(f'{key} has {len(values)} numbers: give 12 per moving part ({12 * count}: a 3 x 4 move each), or leave it empty')
    moves = []
    for k in range(count):
        trsf = gp_Trsf()
        trsf.SetValues(*values[12 * k:12 * k + 12])
        moves.append(trsf)
    return moves


def move_entity(e, trsf):
    """A picked entity (entity()) moved with its part."""
    from OCP.gp import gp_Dir
    out = {**e, 'p': _apply_point(trsf, e['p'])}
    if e.get('d') is not None:
        d = gp_Dir(*e['d']).Transformed(trsf)
        out['d'] = [d.X(), d.Y(), d.Z()]
    return out


def _apply_point(trsf, p):
    from OCP.gp import gp_Pnt
    q = gp_Pnt(*p).Transformed(trsf)
    return [q.X(), q.Y(), q.Z()]


def _apply_vector(trsf, v):
    from OCP.gp import gp_Vec
    q = gp_Vec(*v).Transformed(trsf)
    return [q.X(), q.Y(), q.Z()]


def moved(solid, trsf):
    """The solid moved rigidly by an Open CASCADE transformation, with everything it carries."""
    from mtstudio.kernel.geometry_kernel import _transformed
    return _transformed(solid, kind='frame', matrix=_matrix(trsf))


def _mate_trsf(from_origin, from_axis, to_origin, to_axis):
    """Part frame onto parent frame: axis onto axis, origin onto origin (the same move MateSolid makes at angle 0 and offset 0)."""
    from OCP.gp import gp_Quaternion, gp_Trsf, gp_Vec
    align = gp_Trsf()
    align.SetRotation(gp_Quaternion(gp_Vec(*_unit(from_axis)), gp_Vec(*_unit(to_axis))))
    return _then(_translation(_mul(from_origin, -1.0)), align, _translation(to_origin))


def _frames(raw):
    from mtstudio.kernel.geometry_kernel import _direction, _point
    return (list(_point(raw['fromPoint'], 'fromPoint')), list(_direction([raw['fromNx'], raw['fromNy'], raw['fromNz']], 'from axis')),
            list(_point(raw['toPoint'], 'toPoint')), list(_direction([raw['toNx'], raw['toNy'], raw['toNz']], 'to axis')))


def _within(value, low, high, what, unit, scale):
    from mtstudio.kernel.geometry_assembly import _within as check
    return check(value, low, high, what, unit, scale)


DEG = 180 / math.pi


def _limit(raw, key, low_key, high_key, what, unit='deg', scale=DEG):
    from mtstudio.kernel.geometry_kernel import _num
    value = _num(raw.get(key, 0.0), key)
    if low_key in raw or high_key in raw:
        value = _within(value, _num(raw.get(low_key, -1e9), low_key), _num(raw.get(high_key, 1e9), high_key), what, unit, scale)
    return value


# ---------------------------------------------------------------- joints
def ball_joint(raw):
    """Ball joint: the part's frame onto the parent's (origins coincide, axes coincide), then tilted off the axis by `tilt` toward `heading` (an angle about
    the axis from the parent plane's x direction) and spun about its own axis by `spin`. The tilt may not exceed `coneAngle`."""
    from mtstudio.kernel.geometry_kernel import _num
    from_origin, from_axis, to_origin, to_axis = _frames(raw)
    tilt, heading = _num(raw.get('tilt', 0.0), 'tilt'), _num(raw.get('heading', 0.0), 'heading')
    cone = _num(raw.get('coneAngle', math.pi), 'coneAngle')
    if tilt < -1e-12:
        raise ValueError('tilt must not be negative: turn heading by 180 deg to tilt the other way')
    tilt = _within(tilt, 0.0, cone, 'ball joint tilt', 'deg', DEG)
    spin = _limit(raw, 'spin', 'spinMin', 'spinMax', 'ball joint spin')
    x, y = _plane_axes(to_axis)
    toward = _add(_mul(x, math.cos(heading)), _mul(y, math.sin(heading)))
    trsf = _then(_mate_trsf(from_origin, from_axis, to_origin, to_axis), _rotation(to_origin, to_axis, spin),
                 _rotation(to_origin, _cross(to_axis, toward), tilt))
    return moved(raw['solid'], trsf)


def universal_joint(raw):
    """Universal joint (audit AS-009 round 3): the part's frame onto the parent's (origins and axes coincide), then turned about the parent plane's x
    direction by angle1 and about the cross piece's y direction (which turns with it) by angle2: a Cardan joint, two hinges at right angles through
    one centre, with no spin of its own. Each angle stays within -limit .. limit."""
    from mtstudio.kernel.geometry_kernel import _num
    from_origin, from_axis, to_origin, to_axis = _frames(raw)
    limit = abs(_num(raw.get('limit', math.pi / 4), 'limit'))
    first, second = _num(raw.get('angle1', 0.0), 'angle1'), _num(raw.get('angle2', 0.0), 'angle2')
    first = _within(first, -limit, limit, 'universal joint angle1', 'deg', DEG)
    second = _within(second, -limit, limit, 'universal joint angle2', 'deg', DEG)
    x, y = _plane_axes(to_axis)
    # about the fixed y first, then the fixed x: the same as about x, then about y as it was turned (the cross piece)
    trsf = _then(_mate_trsf(from_origin, from_axis, to_origin, to_axis), _rotation(to_origin, y, second), _rotation(to_origin, x, first))
    return moved(raw['solid'], trsf)


def _picks(raw, key):
    from mtstudio.kernel.geometry_kernel import _point
    values = raw.get(key) or []
    if isinstance(values, dict):
        values = [values]
    return [list(_point(value, key)) for value in values if value is not None]


def _edge_ends(edge):
    """((first point, its tangent), (last point, its tangent)) of an edge, the tangents along the edge's own direction."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.gp import gp_Pnt, gp_Vec
    curve = BRepAdaptor_Curve(edge)
    ends = []
    for parameter in (curve.FirstParameter(), curve.LastParameter()):
        point, vector = gp_Pnt(), gp_Vec()
        curve.D1(parameter, point, vector)
        tangent = [vector.X(), vector.Y(), vector.Z()]
        ends.append(([point.X(), point.Y(), point.Z()], _unit(tangent) if _norm(tangent) > 1e-15 else [0.0, 0.0, 0.0]))
    return ends


SMOOTH_TURN = math.cos(math.radians(3.0))      # edges meeting within 3 deg of straight on run on smoothly (a slot's lines into its arcs)


def tangent_edge_run(shape, picked, edges=None):
    """The picked edges and every edge of shape that runs on smoothly from a free end of them (within 3 deg of straight on), as a CAD tangent
    chain: one click on a slot rim takes the whole rim. Where several edges run on, the straightest; where two are equally straight, it stops."""
    from mtstudio.kernel.geometry_kernel import _unique_edges
    from mtstudio.kernel.geometry_model_options import _seam
    edges = [edge for edge in (edges if edges is not None else _unique_edges(shape)) if not _seam(edge, shape)]
    ends = [_edge_ends(edge) for edge in edges]
    reach = 1e-6 + 1e-6 * max((math.dist(a[0], b[0]) for a, b in ends), default=0.0)
    chosen = []
    for edge in picked:
        index = next((i for i, other in enumerate(edges) if other.IsSame(edge)), None)
        if index is not None and index not in chosen:
            chosen.append(index)
    grew = True
    while grew and len(chosen) < 1000:
        grew = False
        for index in list(chosen):
            for side, (point, tangent) in enumerate(ends[index]):
                if sum(1 for other in chosen for end in ends[other] if math.dist(end[0], point) <= reach) > 1:
                    continue                    # this end already meets another chosen edge (or closes on itself)
                outward = tangent if side == 1 else _mul(tangent, -1.0)
                runs = []
                for other, other_ends in enumerate(ends):
                    if other in chosen:
                        continue
                    for other_side, (other_point, other_tangent) in enumerate(other_ends):
                        if math.dist(other_point, point) <= reach:
                            leaving = other_tangent if other_side == 0 else _mul(other_tangent, -1.0)
                            runs.append((_dot(outward, leaving), other))
                runs = sorted((row for row in runs if row[0] >= SMOOTH_TURN), reverse=True)
                if runs and (len(runs) == 1 or runs[0][0] - runs[1][0] > 1e-9):
                    chosen.append(runs[0][1])
                    grew = True
    return [edges[index] for index in chosen]


def edge_path_points(solid, picks, tangent_chain=True):
    """The points of a path along edges of a body: the edges nearest the picks (and, with tangent_chain, their smooth run), joined end to end in
    the order they meet; curved edges are sampled. The path starts at the end nearer the first pick, measured along the path."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_Line
    from mtstudio.kernel import geometry_construct as gc
    from mtstudio.kernel.geometry_model_options import pick_kind
    shape = gc.shape_of_input(solid, 'pathSolid')
    picked = []
    for pick in picks:
        kind, edge = pick_kind(shape, pick)
        if kind != 'edge':
            raise ValueError('Each pathAt pick must lie on an edge of pathSolid: click the edges the path runs along')
        if not any(edge.IsSame(other) for other in picked):
            picked.append(edge)
    edges = tangent_edge_run(shape, picked) if tangent_chain else picked
    runs = []
    for edge in edges:
        curve = BRepAdaptor_Curve(edge)
        a, b = curve.FirstParameter(), curve.LastParameter()
        count = 1 if curve.GetType() == GeomAbs_Line else 32
        runs.append([gc._xyz(curve.Value(a + (b - a) * k / count)) for k in range(count + 1)])
    size = max((math.dist(p, q) for run in runs for p, q in zip(run, run[1:])), default=1.0)
    near = 1e-6 + 1e-6 * size
    chain, rest = runs[0], runs[1:]
    while rest:
        for index, run in enumerate(rest):
            gaps = [(math.dist(chain[-1], run[0]), 'tail', run), (math.dist(chain[-1], run[-1]), 'tail', run[::-1]),
                    (math.dist(chain[0], run[-1]), 'head', run), (math.dist(chain[0], run[0]), 'head', run[::-1])]
            gap, end, ordered = min(gaps, key=lambda row: row[0])
            if gap <= near:
                chain = chain + ordered[1:] if end == 'tail' else ordered[:-1] + chain
                rest.pop(index)
                break
        else:
            raise ValueError('The picked edges do not join end to end: click edges of one connected chain')
    if len(chain) > 3 and math.dist(chain[0], chain[-1]) <= near:
        # a closed run (a slot rim): it starts at the end of the first clicked edge nearer the click and runs along that edge
        first = runs[0]                 # the run starts with the picked edges, in click order
        start, other = sorted((first[0], first[-1]), key=lambda end: math.dist(end, picks[0]))
        at = min(range(len(chain) - 1), key=lambda i: math.dist(chain[i], start))
        chain = chain[at:] + chain[1:at + 1]
        if math.dist(chain[1], other) > math.dist(chain[-2], other):
            chain.reverse()
        return chain
    # the start is the end nearer the first click, along the path
    lengths = [math.dist(p, q) for p, q in zip(chain, chain[1:])]
    total, best, walked = sum(lengths), (math.inf, 0.0), 0.0
    for p, q, length in zip(chain, chain[1:], lengths):
        t = 0.0 if length <= 1e-15 else min(max(_dot(_sub(picks[0], p), _sub(q, p)) / (length * length), 0.0), 1.0)
        gap = math.dist(picks[0], _add(p, _mul(_sub(q, p), t)))
        if gap < best[0]:
            best = (gap, walked + t * length)
        walked += length
    if best[1] > total / 2 and math.dist(chain[0], chain[-1]) > near:
        chain.reverse()
    return chain


def path_mate(raw):
    """Path mate (audit AS-009 round 3): the part's point (fromPoint) goes along a path (the curves of path, joined end to end in order: an edge
    chain) to `position` (0 at the start, 1 at the end, by length). With align the part's axis (fromNx, fromNy, fromNz) is turned along the path
    there (flip: against it), so a pin or a slider runs along a curved slot."""
    from mtstudio.kernel.geometry_kernel import _direction, _num, _point
    from mtstudio.kernel.geometry_surface_recipes import curve_points
    curves = raw.get('path') or []
    if isinstance(curves, dict):
        curves = [curves]
    curves = [curve for curve in curves if isinstance(curve, dict)]
    chain = []
    picks = _picks(raw, 'pathAt')
    if picks and not curves:       # audit AS-009 (2026-12-09): the path clicked on edges of a body, not drawn as curves
        if not isinstance(raw.get('pathSolid'), dict):
            raise ValueError('pathAt picks edges of pathSolid: give that body (a click on its edge fills it)')
        chain = edge_path_points(raw['pathSolid'], picks, raw.get('tangentChain', True) not in (False, 'false'))
    for index, curve in enumerate(curves):
        points = list(curve_points(curve, f'path {index + 1}'))
        if not chain:
            chain = points
            continue
        # joined at the nearest ends; the first curve may be turned round too, when the second meets its start
        ways = [(math.dist(chain[-1], points[0]), False, False), (math.dist(chain[-1], points[-1]), False, True)]
        if index == 1:
            ways += [(math.dist(chain[0], points[0]), True, False), (math.dist(chain[0], points[-1]), True, True)]
        _, turn_chain, turn_points = min(ways, key=lambda row: row[0])
        if turn_chain:
            chain.reverse()
        if turn_points:
            points.reverse()
        chain.extend(points[1:] if math.dist(chain[-1], points[0]) < 1e-7 else points)
    if len(chain) < 2:
        raise ValueError('A path mate needs a path: one curve or a chain of curves, or clicks on the edges of a body (pathAt)')
    lengths = [math.dist(p, q) for p, q in zip(chain, chain[1:])]
    total = sum(lengths)
    if total <= 1e-12:
        raise ValueError('The path has no length')
    position = _num(raw.get('position', 0.0), 'position')
    if not -1e-9 <= position <= 1 + 1e-9:
        raise ValueError(f'position must be between 0 (the start of the path) and 1 (its end), not {position:g}')
    left, at, tangent = min(max(position, 0.0), 1.0) * total, chain[-1], _unit(_sub(chain[-1], chain[-2]))
    for p, q, length in zip(chain, chain[1:], lengths):
        if length > 1e-15 and left <= length:
            at, tangent = _add(p, _mul(_sub(q, p), left / length)), _unit(_sub(q, p))
            break
        left -= length
    origin = list(_point(raw['fromPoint'], 'fromPoint'))
    trsf = _translation(_sub(at, origin))
    if raw.get('align'):
        axis = list(_direction([raw.get('fromNx', 0.0), raw.get('fromNy', 0.0), raw.get('fromNz', 1.0)], 'from axis'))
        want = _mul(tangent, -1.0) if raw.get('flip') else tangent
        turn_axis, amount = _turn_to(axis, want, 0.0)
        trsf = _then(_rotation(origin, turn_axis, amount), trsf)
    return moved(raw['solid'], trsf)


def planar_joint(raw):
    """Planar joint: the part's frame onto the parent's plane frame (origin on the point, axis along the normal), then slid in the plane by offsetX along the
    plane's x direction and offsetY along its y, and turned about the normal by angle, each within its limits."""
    from_origin, from_axis, to_origin, to_axis = _frames(raw)
    dx = _limit(raw, 'offsetX', 'offsetXMin', 'offsetXMax', 'planar offset x', 'mm', 1000.0)
    dy = _limit(raw, 'offsetY', 'offsetYMin', 'offsetYMax', 'planar offset y', 'mm', 1000.0)
    angle = _limit(raw, 'angle', 'angleMin', 'angleMax', 'planar joint angle')
    x, y = _plane_axes(to_axis)
    trsf = _then(_mate_trsf(from_origin, from_axis, to_origin, to_axis), _rotation(to_origin, to_axis, angle), _translation(_add(_mul(x, dx), _mul(y, dy))))
    return moved(raw['solid'], trsf)


def pin_slot_joint(raw):
    """Pin-slot joint: the part's frame onto the parent's (the pin axis), then turned about the pin by angle and slid along the slot direction (slotX, slotY,
    slotZ, made square to the pin axis) by offset, each within its limits."""
    from mtstudio.kernel.geometry_kernel import _direction
    from_origin, from_axis, to_origin, to_axis = _frames(raw)
    slot = list(_direction([raw.get('slotX', 1.0), raw.get('slotY', 0.0), raw.get('slotZ', 0.0)], 'slot direction'))
    slot = _sub(slot, _mul(to_axis, _dot(slot, to_axis)))
    if _norm(slot) <= 1e-9:
        raise ValueError('The slot direction runs along the pin axis: a pin-slot slides across the pin, so give a direction at an angle to it')
    slot = _unit(slot)
    angle = _limit(raw, 'angle', 'angleMin', 'angleMax', 'pin angle')
    offset = _limit(raw, 'offset', 'offsetMin', 'offsetMax', 'slot offset', 'mm', 1000.0)
    trsf = _then(_mate_trsf(from_origin, from_axis, to_origin, to_axis), _rotation(to_origin, to_axis, angle), _translation(_mul(slot, offset)))
    return moved(raw['solid'], trsf)


# ---------------------------------------------------------------- couplings
def _axis_line(raw, key='axis'):
    from mtstudio.kernel.geometry_kernel import _line
    start, end = _line(raw[key], key)
    return list(start), _unit(_sub(end, start))


def gear_coupling(raw):
    """Gear: the follower (where it is drawn) turns about its axis line by -ratio x driverAngle + phase. ratio is the driver's teeth over the follower's;
    kind internal (a ring gear) or belt (a belt or chain) turns the follower the same way as the driver."""
    from mtstudio.kernel.geometry_kernel import _num
    kind = str(raw.get('kind') or 'external').strip().lower()
    if kind not in ('external', 'internal', 'belt'):
        raise ValueError('kind must be one of: external, internal, belt')
    ratio = _num(raw.get('ratio', 1.0), 'ratio')
    if abs(ratio) <= 1e-12:
        raise ValueError('ratio must not be zero: it is the driver teeth over the follower teeth')
    angle = (-1.0 if kind == 'external' else 1.0) * ratio * _num(raw['driverAngle'], 'driverAngle') + _num(raw.get('phase', 0.0), 'phase')
    start, direction = _axis_line(raw)
    return {'solid': moved(raw['solid'], _rotation(start, direction, angle)), 'angle': angle}


def rack_pinion(raw):
    """Rack and pinion. drive pinion: the rack (solid) slides along the axis line by radius x driverAngle (the pitch radius of the pinion; one turn moves it
    2 pi r). drive rack: the pinion (solid) turns about the axis line by driverOffset / radius."""
    from mtstudio.kernel.geometry_kernel import _num
    drive = str(raw.get('drive') or 'pinion').strip().lower()
    if drive not in ('pinion', 'rack'):
        raise ValueError('drive must be one of: pinion, rack')
    from mtstudio.kernel.geometry_upto import flag
    circles = raw.get('pitchCircle') or []
    if circles and (len(circles) != 1 or not isinstance(circles[0], dict) or 'radius' not in circles[0]):
        raise ValueError('Select one circular pitch profile or leave it empty to use the radius')
    radius = _num(circles[0]['radius'] if circles else raw['radius'], 'pitch radius', positive=True)
    sign = -1 if flag(raw.get('reverse')) else 1
    start, direction = _axis_line(raw)
    if drive == 'pinion':
        travel = sign * radius * _num(raw.get('driverAngle', 0.0), 'driverAngle')
        return {'solid': moved(raw['solid'], _translation(_mul(direction, travel))), 'offset': travel, 'angle': 0.0}
    angle = sign * _num(raw.get('driverOffset', 0.0), 'driverOffset') / radius
    return {'solid': moved(raw['solid'], _rotation(start, direction, angle)), 'offset': 0.0, 'angle': angle}


def screw_joint(raw):
    """Screw joint: the part (where it is drawn) turns about the axis line by angle and advances pitch per turn along it; a right-hand thread advances
    along the axis direction for a positive (counter-clockwise, seen from the end of the axis) turn, a left-hand one backs off."""
    from mtstudio.kernel.geometry_kernel import _num
    hand = str(raw.get('hand') or 'right').strip().lower()
    if hand not in ('right', 'left'):
        raise ValueError('hand must be right or left')
    pitch = _num(raw['pitch'], 'pitch', positive=True)
    angle = _limit(raw, 'angle', 'angleMin', 'angleMax', 'screw angle')
    advance = (1.0 if hand == 'right' else -1.0) * pitch * angle / (2 * math.pi)
    start, direction = _axis_line(raw)
    return {'solid': moved(raw['solid'], _then(_rotation(start, direction, angle), _translation(_mul(direction, advance)))), 'offset': advance}


def _reach_along(shape, start, direction):
    """How far along the line from `start` in `direction` the shape's skin is crossed last (the far side of the shape seen from start), or None."""
    from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
    from OCP.gp import gp_Dir, gp_Lin, gp_Pnt
    hit = IntCurvesFace_ShapeIntersector()
    hit.Load(shape, 1e-7)
    hit.Perform(gp_Lin(gp_Pnt(*start), gp_Dir(*direction)), -1e6, 1e6)
    if not hit.IsDone() or hit.NbPnt() == 0:
        return None
    return max(hit.WParameter(i) for i in range(1, hit.NbPnt() + 1))


def cam_shape(raw):
    from mtstudio.kernel.geometry_kernel import shape_of
    profile, curves, picks = raw.get('profile'), raw.get('curves') or [], raw.get('camAt') or []
    if sum(bool(value) for value in (profile, curves, picks)) > 1:
        raise ValueError('Choose one cam profile, a group of curves, or edges of the cam')
    if not (profile or curves or picks):
        if not raw.get('cam'):
            raise ValueError('Choose a cam solid, profile or curves')
        return shape_of(raw['cam'])
    from OCP.BRep import BRep_Builder
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.TopoDS import TopoDS_Compound
    from OCP.gp import gp_Vec
    from mtstudio.kernel.geometry_construct import _extent_along, picked_edges
    from mtstudio.kernel.geometry_kernel import _unique_edges
    from mtstudio.kernel.geometry_surface_recipes import curve_edges, curve_recipe
    from mtstudio.kernel.ops.sketch import _profile_wires
    if profile:
        edges = [edge for wire in _profile_wires(profile) for edge in _unique_edges(wire)]
    elif curves:
        edges = [edge for curve in curves for edge in curve_edges(curve_recipe(curve))]
    else:
        edges, _ = picked_edges(raw, len(picks), 'camAt', 'cam')
    _, axis = _axis_line(raw, 'camAxis')
    start, direction = _axis_line(raw, 'follower')
    if abs(_dot(axis, direction)) > 1e-7:
        raise ValueError('For a cam profile the follower must travel perpendicular to the cam axis')
    compound, builder = TopoDS_Compound(), BRep_Builder()
    builder.MakeCompound(compound)
    depth = max(0.001, float(raw.get('followerRadius') or 0) * 2)
    for edge in edges:
        low, high = _extent_along(edge, start, axis)
        if high - low > 1e-7:
            raise ValueError('Cam profile edges must lie in planes perpendicular to the cam axis')
        bottom = BRepBuilderAPI_Transform(edge, _translation(_mul(axis, -low - depth)), True).Shape()
        builder.Add(compound, BRepPrimAPI_MakePrism(bottom, gp_Vec(*_mul(axis, depth * 2))).Shape())
    return compound


def cam_follower(raw):
    """Cam: the cam (as drawn at camAngle 0) turns about camAxis by camAngle; the follower slides along its line `follower` (from the cam side outward) so
    that it keeps touching the cam: lift is how far the cam's skin along that line is from where it is at 0. The cam itself is turned by its own joint."""
    from mtstudio.kernel.geometry_kernel import _num
    cam = cam_shape(raw)
    axis_start, axis_dir = _axis_line(raw, 'camAxis')
    start, direction = _axis_line(raw, 'follower')
    angle = _num(raw.get('camAngle', 0.0), 'camAngle')
    home = _reach_along(cam, start, direction)
    if home is None:
        raise ValueError('The follower line does not cross the cam: draw it from inside the cam outward, through the point the follower touches')
    back = _rotation(axis_start, axis_dir, -angle)   # the follower line seen from the cam: turned the other way
    now = _reach_along(cam, _apply_point(back, start), _apply_vector(back, direction))
    if now is None:
        raise ValueError(f'At a cam angle of {angle * DEG:g} deg the follower line misses the cam')
    lift = now - home
    return {'solid': moved(raw['solid'], _translation(_mul(direction, lift))), 'lift': lift}


def motion_link(raw):
    """A motion link: angle = ratio x driver + offsetAngle and length = ratio x driver + offsetLength, where driver is driverAngle (radians) or driverLength
    (metres): bind one of them. A follower joint that reads `angle` or `length` moves whenever the driver does."""
    from mtstudio.kernel.geometry_kernel import _num
    driver = _num(raw.get('driverAngle', 0.0), 'driverAngle') + _num(raw.get('driverLength', 0.0), 'driverLength')
    ratio = _num(raw.get('ratio', 1.0), 'ratio')
    return {'angle': ratio * driver + _num(raw.get('offsetAngle', 0.0), 'offsetAngle'), 'length': ratio * driver + _num(raw.get('offsetLength', 0.0), 'offsetLength')}


# ---------------------------------------------------------------- joint origins
def _origins(solid):
    return [p for p in solid.get('ports') or [] if p.get('kind') == 'joint']


def joint_origin(raw):
    """A named joint origin on a part: a point and an axis (the direction the picked point carries, else nx, ny, nz) kept on the solid, so it moves with it."""
    from mtstudio.kernel.geometry_kernel import _direction, _num, _point
    solid, at = raw['solid'], raw['at']
    name = str(raw.get('name') or '').strip()
    if not name:
        raise ValueError('A joint origin needs a name, for example hinge')
    carried = at.get('direction') if isinstance(at, dict) else None
    direction = list(_direction(carried or [_num(raw.get(k, d), k) for k, d in (('nx', 0.0), ('ny', 0.0), ('nz', 1.0))], 'axis'))
    position = list(_point(at, 'at'))
    record = {'name': name, 'position': position, 'direction': direction, 'size': 0.0, 'kind': 'joint', 'standard': '', 'stub': 0.0}
    result = dict(solid)
    before = next((p for p in solid.get('ports') or [] if p.get('name') == name), None)
    result['ports'] = [*[p for p in solid.get('ports') or [] if p.get('name') != name], record]
    point = {'coordinates': position, 'direction': direction}
    if before and math.dist([*before['position'], *before['direction']], [*position, *direction]) > 1e-9:      # the last one won without a word (MT review B6, 2026-12-13)
        where = ', '.join(f'{c * 1000:g}' for c in before['position'])
        point['warnings'] = [f"The part already has a joint origin called '{name}', at [{where}] mm: this one takes its place, so a joint on '{name}' goes here. Give one of them another name"]
    return {'solid': result, 'point': point}


def _origin_named(solid, name, what):
    name = str(name or '').strip()
    for record in _origins(solid):
        if record['name'] == name:
            return record
    known = ', '.join(r['name'] for r in _origins(solid)) or 'none (add one with Joint origin)'
    raise ValueError(f"The {what} has no joint origin called {name!r}. Its joint origins: {known}")


def origin_point(raw):
    """A joint origin of a part read back where the part is now (after its joints moved it): a point carrying the origin's axis, to trace or to reach with."""
    record = _origin_named(raw['solid'], raw.get('name'), 'part')
    return {'point': {'coordinates': list(record['position']), 'direction': list(record['direction'])}}


def origin_joint(raw):
    """A typed joint between two joint origins: the part's origin `origin` onto the parent's origin `parentOrigin`. flip turns the part's axis against the
    parent's (two faces put against each other). kind rigid, revolute, slider or cylindrical, with angle and offset and their limits as the typed joints."""
    from mtstudio.kernel.geometry_assembly import joint
    kind = str(raw.get('kind') or 'rigid').strip().lower()
    if kind not in ('rigid', 'revolute', 'slider', 'cylindrical'):
        raise ValueError('kind must be one of: rigid, revolute, slider, cylindrical')
    mine, theirs = _origin_named(raw['solid'], raw.get('origin'), 'part'), _origin_named(raw['parent'], raw.get('parentOrigin'), 'parent')
    to_axis = list(theirs['direction'])
    if raw.get('flip'):
        mine = {**mine, 'direction': [-c for c in mine['direction']]}      # the part is turned over: an offset still runs out of the parent's origin
    frame = {'fromPoint': {'coordinates': mine['position']}, 'fromNx': mine['direction'][0], 'fromNy': mine['direction'][1], 'fromNz': mine['direction'][2],
             'toPoint': {'coordinates': theirs['position']}, 'toNx': to_axis[0], 'toNy': to_axis[1], 'toNz': to_axis[2]}
    keys = ('solid', 'angle', 'angleMin', 'angleMax', 'offset', 'offsetMin', 'offsetMax')
    return joint(kind)({**{k: raw[k] for k in keys if k in raw}, **frame})


# ---------------------------------------------------------------- Constrain: one mate between picked faces or edges, by the smallest move
ENTITIES = ('face', 'edge')
CONSTRAINTS = ('coincident', 'distance', 'angle', 'parallel', 'perpendicular', 'tangent', 'concentric')


def _nearest(shape, candidates, point):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from mtstudio.kernel.true_distance import distance as true_distance
    from OCP.gp import gp_Pnt
    vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex()
    best, found = None, None
    for item in candidates:
        measure = true_distance(vertex, item)
        if measure.IsDone() and (best is None or measure.Value() < best - 1e-12):
            best, found = measure.Value(), item
    return found, best


def _facing_planes(shape, faces, facing):
    """The flat faces of `faces` whose outward normal points along `facing` (within about 2 degrees)."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Plane
    from OCP.TopAbs import TopAbs_REVERSED
    want = _unit(list(facing))
    kept = []
    for face in faces:
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() != GeomAbs_Plane:
            continue
        d = surface.Plane().Axis().Direction()
        sign = -1.0 if face.Orientation() == TopAbs_REVERSED else 1.0
        if _dot([sign * d.X(), sign * d.Y(), sign * d.Z()], want) > 0.9994:
            kept.append(face)
    return kept


def _remembered_face(shape, faces, face, point, facing, name=None):
    """A mate's face pick remembers the MT step that made its face, as a feature's pick does (kernel.pick_memory, audit AS-010): when an edit
    changes the parent's topology and the nearest face is now another step's (a new hole closer to the click), the face the remembered step
    made is taken instead, and the pick is listed as re-anchored. A pick the memory does not know yet is remembered as it is."""
    from mtstudio.kernel import pick_memory

    def rows():
        found = []
        for other in faces:
            item, distance = _nearest(shape, [other], point)
            way = _plane_normal(other)
            found.append((distance if distance is not None else math.inf, other, way, way is not None and _dot(way, _unit(list(facing))) > 0.9994))
        return found
    try:
        chosen = pick_memory.prefer('face', point, facing, [face], rows, shape, pick_memory.face_maker(name))[0]   # the name written in the pick (AS-010)
        pick_memory.remember('face', point, facing, [chosen], shape)
        return chosen
    except Exception:       # the memory is a help, never a new way to fail a mate
        return face


def _remembered_edge(shape, edges, edge, point, name=None):
    """A mate's edge pick (a hole's rim), remembered and named as a face pick is: by the steps that made the two faces it lies between. A rim was
    found again by its place only, so a pin jumped to the next hole when its own hole was moved past it."""
    from mtstudio.kernel import pick_memory

    def rows():
        return [(distance if distance is not None else math.inf, other, None, True) for other in edges for _, distance in [_nearest(shape, [other], point)]]
    try:
        chosen = pick_memory.prefer('edge', point, None, [edge], rows, shape, pick_memory.face_maker(name))[0]
        pick_memory.remember('edge', point, None, [chosen], shape)
        return chosen
    except Exception:       # the memory is a help, never a new way to fail a mate
        return edge


def _plane_normal(face):
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Plane
    from OCP.TopAbs import TopAbs_REVERSED
    surface = BRepAdaptor_Surface(face)
    if surface.GetType() != GeomAbs_Plane:
        return None
    d = surface.Plane().Axis().Direction()
    sign = -1.0 if face.Orientation() == TopAbs_REVERSED else 1.0
    return [sign * d.X(), sign * d.Y(), sign * d.Z()]


def entity(solid, point, kind='face', facing=None, name=None):
    """_entity with the memory of picks kept per part: the second of two equal links took the wrong hole, the one the first link was clicked on."""
    from mtstudio.kernel import pick_memory
    from mtstudio.kernel.named_faces import own_step
    token = pick_memory.PART.set(own_step(solid))
    try:
        return _entity(solid, point, kind, facing, name)
    finally:
        pick_memory.PART.reset(token)


def _entity(solid, point, kind='face', facing=None, name=None):
    """What was picked near `point` on the solid, as the solver sees it: {'kind': 'plane', p, d (outward normal)}, {'kind': 'axis', p, d, r (cylinder,
    cone, straight or circular edge)} or {'kind': 'point', p, r (a sphere's centre)}, with `surface` naming what it was.

    `facing` is the outward normal the pick had when it was clicked. A pick is a point, so when the solid changes (the parent of a mate made
    shorter) the point may no longer lie on any face, and the nearest face may be the side, not the end that was clicked: then a flat face
    facing the same way is taken, the nearest of those. A point still on a face keeps that face.

    A name "@seat" is the joint origin called seat on the part: its point, with its axis as the way out of it (gap audit AS-065)."""
    if getattr(name, 'found', None):      # a face given by name and found already (kernel.named_faces)
        return dict(name.found)
    if str(name or '').startswith('@'):
        record = _origin_named(solid, name[1:], 'part')
        place, way = list(record['position']), _unit(list(record['direction']))
        return {'kind': 'axis' if kind == 'edge' else 'plane', 'p': place, 'd': way, 'r': 0.0, 'surface': 'joint origin', **({} if kind == 'edge' else {'c': place})}
    from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
    from OCP.BRepGProp import BRepGProp_Face
    from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Line, GeomAbs_Plane, GeomAbs_Sphere
    from OCP.GeomAPI import GeomAPI_ProjectPointOnSurf
    from OCP.BRep import BRep_Tool
    from OCP.TopAbs import TopAbs_REVERSED
    from OCP.gp import gp_Pnt, gp_Vec
    from mtstudio.kernel.geometry_kernel import _unique_edges, _unique_faces, shape_of
    from mtstudio.kernel.mate_notes import lost_pick
    shape = shape_of(solid)
    if kind == 'edge':
        edges = _unique_edges(shape)
        edge, gap = _nearest(shape, edges, point)
        if edge is None:
            raise ValueError('The solid has no edges to pick')
        edge = _remembered_edge(shape, edges, edge, point, name)
        lost_pick(shape, edge, _nearest(shape, [edge], point)[1], 'edge', name, False)
        curve = BRepAdaptor_Curve(edge)
        if curve.GetType() == GeomAbs_Line:
            line = curve.Line()
            loc, d = line.Location(), line.Direction()
            return {'kind': 'axis', 'p': [loc.X(), loc.Y(), loc.Z()], 'd': [d.X(), d.Y(), d.Z()], 'r': 0.0, 'surface': 'straight edge'}
        if curve.GetType() == GeomAbs_Circle:
            circle = curve.Circle()
            loc, d = circle.Location(), circle.Axis().Direction()
            way = [d.X(), d.Y(), d.Z()]
            return {'kind': 'axis', 'p': [loc.X(), loc.Y(), loc.Z()], 'd': way, 'r': circle.Radius(), 'surface': 'circular edge',
                    'outward': _rim_outward(shape, edge, [loc.X(), loc.Y(), loc.Z()], way)}
        raise ValueError('The picked edge is neither straight nor circular: pick a straight or circular edge, or a face')
    faces = _unique_faces(shape)
    face, gap = _nearest(shape, faces, point)
    if face is None:
        raise ValueError('The solid has no faces to pick')
    if facing is not None and gap is not None:     # the pick is off the solid now, or on the edge of two faces: the face that faces the way it did
        same = _facing_planes(shape, faces, facing)
        if same:
            other, beside = _nearest(shape, same, point)
            if gap > 1e-7 or beside <= 1e-7:
                face, gap = other, beside
    if facing is not None:
        face = _remembered_face(shape, faces, face, point, facing, name)
    normal_now = _plane_normal(face) if facing is not None else None
    lost_pick(shape, face, _nearest(shape, [face], point)[1], 'face', name, normal_now is not None and _dot(normal_now, _unit(list(facing))) > 0.9994)
    surface = BRepAdaptor_Surface(face)
    kind_of = surface.GetType()
    sign = -1.0 if face.Orientation() == TopAbs_REVERSED else 1.0
    if kind_of == GeomAbs_Plane:
        plane = surface.Plane()
        d = plane.Axis().Direction()
        projected = GeomAPI_ProjectPointOnSurf(gp_Pnt(*point), BRep_Tool.Surface_s(face)).NearestPoint()
        return {'kind': 'plane', 'p': [projected.X(), projected.Y(), projected.Z()], 'd': [sign * d.X(), sign * d.Y(), sign * d.Z()], 'r': 0.0, 'surface': 'flat face',
                'c': _face_centre(face)}      # the middle of the face: profile centre (audit AS-009)
    if kind_of in (GeomAbs_Cylinder, GeomAbs_Cone):
        axis = (surface.Cylinder() if kind_of == GeomAbs_Cylinder else surface.Cone()).Axis()
        loc, d = axis.Location(), axis.Direction()
        radius = surface.Cylinder().Radius() if kind_of == GeomAbs_Cylinder else 0.0
        return {'kind': 'axis', 'p': [loc.X(), loc.Y(), loc.Z()], 'd': [d.X(), d.Y(), d.Z()], 'r': radius, 'surface': 'cylinder' if kind_of == GeomAbs_Cylinder else 'cone',
                'outside': sign > 0}
    if kind_of == GeomAbs_Sphere:
        sphere = surface.Sphere()
        loc = sphere.Location()
        return {'kind': 'point', 'p': [loc.X(), loc.Y(), loc.Z()], 'd': None, 'r': sphere.Radius(), 'surface': 'sphere'}
    # any other surface: its tangent plane at the picked point
    projector = GeomAPI_ProjectPointOnSurf(gp_Pnt(*point), BRep_Tool.Surface_s(face))
    u, v = projector.LowerDistanceParameters()
    at, normal = gp_Pnt(), gp_Vec()
    BRepGProp_Face(face).Normal(u, v, at, normal)
    return {'kind': 'plane', 'p': [at.X(), at.Y(), at.Z()], 'd': _unit([normal.X(), normal.Y(), normal.Z()]), 'r': 0.0, 'surface': 'tangent plane'}


ROUND_MATES = ('concentric', 'insert')


def origin_as(pick, kind):
    """A joint origin is a flat place for most mates, and its axis for the ones that line up axes."""
    if pick.get('surface') != 'joint origin' or pick['kind'] == 'axis' or kind not in ROUND_MATES:
        return pick
    return {**{key: value for key, value in pick.items() if key != 'c'}, 'kind': 'axis'}


def _rim_outward(shape, edge, centre, along):
    """+1 when the way out of the part at a circular rim is along `along` (the circle's axis), -1 when it is against it: the outward normal of
    the flat face at the rim, else (a chamfered or rounded rim) the end of the round faces on its axis that the rim is nearer to. The circle's
    own direction says nothing about it, so a gap measured along that went into the plate at one rim and out of it at the other."""
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
    from OCP.TopExp import TopExp
    from mtstudio.kernel.geometry_joint_options import _coaxial, _edges_of, _samples
    from mtstudio.kernel.occ_compat import occ_face, shape_ancestor_map
    ancestors = shape_ancestor_map()
    TopExp.MapShapesAndAncestors_s(shape, TopAbs_EDGE, TopAbs_FACE, ancestors)
    faces = [occ_face(face) for face in ancestors.FindFromKey(edge)] if ancestors.Contains(edge) else []
    for face in faces:
        normal = _plane_normal(face)
        if normal is not None and abs(_dot(normal, along)) > 0.999:
            return 1.0 if _dot(normal, along) > 0 else -1.0
    reach = [_dot(_sub(p, centre), along) for face in faces if _coaxial(face, centre, along) for rim in _edges_of(face) for p in _samples(rim)]
    return -1.0 if reach and max(reach) > -min(reach) else 1.0


def _face_centre(face):
    """The middle of a flat face's outline: a hole in it does not move the middle (gap audit AS-051)."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.BRepGProp import BRepGProp
    from OCP.BRepTools import BRepTools
    from OCP.GProp import GProp_GProps
    props = GProp_GProps()
    outline = BRepBuilderAPI_MakeFace(BRep_Tool.Surface_s(face), BRepTools.OuterWire_s(face), True)
    if outline.IsDone():
        face = outline.Face()
    BRepGProp.SurfaceProperties_s(face, props)
    c = props.CentreOfMass()
    return [c.X(), c.Y(), c.Z()]


def _turn_to(a, target, angle):
    """(axis, turn) that brings direction a to `angle` from target by the smallest turn."""
    now = _angle_between(a, target)
    axis = _cross(a, target)
    if _norm(axis) <= TOL:      # parallel but for rounding, as after an earlier mate: shorter than _unit takes
        axis = _perpendicular(a)
    return _unit(axis), now - angle


def _moved_entity(item, trsf):
    out = dict(item)
    out['p'] = _apply_point(trsf, item['p'])
    if item.get('d') is not None:
        out['d'] = _unit(_apply_vector(trsf, item['d']))
    return out


def _off_axis(p, axis_point, axis_dir):
    """The part of p - axis_point square to the axis: from the axis to p."""
    v = _sub(p, axis_point)
    return _sub(v, _mul(axis_dir, _dot(v, axis_dir)))


def _side_of(kind, gap, side, flip):
    """Which side of a flat face an axis or a centre goes: tangent always on the outside (flip: the inside), wherever the part was drawn, so a
    shaft drawn in the plate does not stay in it; a distance stays on the side the part is on."""
    if kind == 'tangent':
        return -gap if flip else gap
    return math.copysign(gap, side if abs(side) > 1e-12 else 1.0)


def touching(a, b):
    """The distance between two round things that touch (a flat face counts 0): the radii together, or their difference for a pin inside a bore."""
    ra, rb = float(a.get('r') or 0.0), float(b.get('r') or 0.0)
    inside = [e.get('outside') is False for e in (a, b)]
    return abs(ra - rb) if a['kind'] != 'plane' and b['kind'] != 'plane' and inside[0] != inside[1] else ra + rb


def solve_constraint(a, b, kind, distance=0.0, angle=0.0, flip=False, aim=None):
    """The smallest rigid move (an Open CASCADE gp_Trsf) of the part that makes its entity `a` meet the parent's entity `b` the way `kind` says.
    `aim`, for two axes, is the direction a['d'] must end up along (from the picks: the part's clicked end into the parent's clicked opening);
    without it the nearer way round is taken, turned by flip."""
    if kind not in CONSTRAINTS:
        raise ValueError(f"kind must be one of: {', '.join(CONSTRAINTS)}")
    from OCP.gp import gp_Trsf
    ka, kb = a['kind'], b['kind']
    pair = {ka, kb}
    # 1. turn: the directions the constraint needs
    turn = gp_Trsf()
    if a.get('d') is not None and b.get('d') is not None:
        da, db = a['d'], b['d']
        wanted = None
        mixed = pair == {'plane', 'axis'}      # a face is compared as a face: its normal stands square to it, an axis or edge runs along itself
        if kind == 'angle' and mixed:
            wanted = (db, math.pi / 2 + (angle if flip else -angle))        # 0 lies along the face, 90 deg stands on it
        elif kind == 'angle':
            target = _mul(db, -1.0) if ka == kb == 'plane' and not flip else db
            wanted = (target, angle)
        elif kind == 'perpendicular' and mixed:
            wanted = (db if (_dot(da, db) >= 0) != bool(flip) else _mul(db, -1.0), 0.0)     # the axis stands on the face, the nearer way round
        elif kind == 'perpendicular' or (kind == 'parallel' and mixed) or (pair == {'plane', 'axis'} and kind in ('coincident', 'distance', 'tangent')):
            wanted = (db, math.pi / 2)
        elif ka == kb == 'plane' and kind in ('coincident', 'distance'):
            wanted = (db if flip else _mul(db, -1.0), 0.0)        # face against face (normals opposed), or flush with flip
        elif kind == 'parallel' or (ka == kb == 'axis' and kind in ('coincident', 'distance', 'tangent', 'concentric')) or (ka == kb == 'plane' and kind == 'tangent'):
            if aim is not None and ka == kb == 'axis':
                target = list(aim)
            else:
                target = db if (_dot(da, db) >= 0) != bool(flip) else _mul(db, -1.0)   # whichever way round is nearer
            wanted = (target, 0.0)
        if wanted is not None:
            axis, amount = _turn_to(da, *wanted)
            turn = _rotation(a['p'], axis, amount)
    elif kind in ('angle', 'parallel', 'perpendicular'):
        raise ValueError(f'An {kind} constraint needs a direction on both sides: pick a flat face, a cylinder or an edge, not a sphere')
    a2 = _moved_entity(a, turn)
    # 2. shift: the positions the constraint needs, along the fewest directions
    if kind in ('angle', 'parallel', 'perpendicular'):
        return turn
    gap = distance if kind == 'distance' else 0.0
    shift = [0.0, 0.0, 0.0]
    if kind == 'concentric' and not (ka in ('axis', 'point') and kb in ('axis', 'point')):
        raise ValueError('A concentric constraint needs a round face, a circular or straight edge, or a sphere on both sides')
    if kind == 'tangent':
        if ka == 'plane' and kb == 'plane':
            raise ValueError('Two flat faces are not tangent: use coincident (face against face) or distance')
        gap = distance + touching(a2, b)
    if kb == 'plane' and ka in ('plane', 'axis', 'point'):
        side = _dot(_sub(a2['p'], b['p']), b['d'])
        want = gap if ka == 'plane' else _side_of(kind, gap, side, flip)
        shift = _mul(b['d'], want - side)
    elif ka == 'plane' and kb in ('axis', 'point'):
        side = _dot(_sub(b['p'], a2['p']), a2['d'])
        want = _side_of(kind, gap, side, flip)
        shift = _mul(a2['d'], side - want)
    elif kb == 'axis' or ka == 'axis':
        along = b['d'] if kb == 'axis' else a2['d']
        base, moving = (b['p'], a2['p']) if kb == 'axis' else (a2['p'], b['p'])
        off = _off_axis(moving, base, along)               # from the axis to the other entity, square to it
        size = _norm(off)
        unit_off = _unit(off) if size > TOL else _perpendicular(along)
        change = _sub(_mul(unit_off, gap), off)              # how far the other entity must move, square to the axis
        shift = change if kb == 'axis' else _mul(change, -1.0)
    else:                                                    # point and point
        off = _sub(a2['p'], b['p'])
        size = _norm(off)
        unit_off = _unit(off) if size > TOL else [0.0, 0.0, 1.0]
        shift = _sub(_mul(unit_off, gap), off)
    return _then(turn, _translation(shift))


PICK_MATES = ('insert', 'flush')
# Audit AS-009 round 3 (2026-12-09): the advanced mates of a CAD mate command, each on one Constrain. `more` holds the extra picks the
# kind needs: symmetric the plane of symmetry (a face picked on the parent, or any point picked with a direction); width the part's second face
# and then the parent's second face.
#   symmetric       the part's entity is the mirror image of the parent's about the plane: faces flush with the mirrored face, axes on the mirrored axis
#   width           the part's two faces (a tab) centred between the parent's two faces (a slot), the faces turned parallel
#   profileCentre   face against face, and the middle of the part's face on the middle of the parent's (a block centred on a pad)
#   limitDistance   face against face (flip: flush), the gap left where it is when it lies between distance and maxDistance, else the nearer one
#   limitAngle      the angle (as angle: 0 is face against face) left where it is between angle and maxAngle, else the nearer one; the part only turns
ADVANCED_MATES = ('symmetric', 'width', 'profileCentre', 'limitDistance', 'limitAngle')


def _mirror_entity(e, plane_point, plane_normal):
    n = _unit(plane_normal)
    out = dict(e)
    out['p'] = _sub(e['p'], _mul(n, 2.0 * _dot(_sub(e['p'], plane_point), n)))
    if e.get('d') is not None:
        out['d'] = _sub(e['d'], _mul(n, 2.0 * _dot(e['d'], n)))
    return out


def advanced_mate(a, b, kind, extra, distance=0.0, high_distance=0.0, angle=0.0, high_angle=math.pi, flip=False):
    """The gp_Trsf of the part for one of ADVANCED_MATES (see above). `extra` are the extra picked entities (`more`)."""
    if kind == 'symmetric':
        if not extra or extra[0].get('d') is None:
            raise ValueError('A symmetric mate needs the plane of symmetry: pick a flat face (or a point with a direction) as the first of more')
        target = _mirror_entity(b, extra[0]['p'], extra[0]['d'])
        if a['kind'] == target['kind'] == 'plane':
            return solve_constraint(a, target, 'coincident', 0.0, 0.0, not flip)     # flush with the mirrored face: it faces the mirror way
        return solve_constraint(a, target, 'concentric' if a['kind'] == target['kind'] == 'axis' else 'coincident', 0.0, 0.0, flip)
    if kind == 'width':
        if len(extra) < 2 or any(e['kind'] != 'plane' for e in (a, b, *extra[:2])):
            raise ValueError('A width mate needs four flat faces: the part\'s two (fromPoint and the first of more) and the parent\'s two (toPoint and the second of more)')
        turn = solve_constraint(a, b, 'parallel', 0.0, 0.0, flip)
        a1, a2 = _moved_entity(a, turn), _moved_entity(extra[0], turn)
        n = b['d']
        middle = lambda p, q: (_dot(p, n) + _dot(q, n)) / 2
        return _then(turn, _translation(_mul(n, middle(b['p'], extra[1]['p']) - middle(a1['p'], a2['p']))))
    if kind == 'profileCentre':
        if a['kind'] != 'plane' or b['kind'] != 'plane' or not a.get('c') or not b.get('c'):
            raise ValueError('A profile centre mate needs two flat faces: the middle of the part\'s face goes onto the middle of the parent\'s')
        turn = solve_constraint(a, b, 'coincident', distance, 0.0, flip)
        c = _apply_point(turn, a['c'])
        gap = _sub(b['c'], c)
        return _then(turn, _translation(_sub(gap, _mul(b['d'], _dot(gap, b['d'])))))    # in the plane only: the faces stay against each other
    if kind == 'limitDistance':
        if a['kind'] != 'plane' or b['kind'] != 'plane':
            raise ValueError('A limit distance mate needs two flat faces')
        if high_distance < distance:
            raise ValueError('maxDistance is less than distance: give the gap range smallest first')
        turn = solve_constraint(a, b, 'parallel', 0.0, 0.0, False)
        wanted = b['d'] if flip else _mul(b['d'], -1.0)
        axis, amount = _turn_to(_apply_vector(turn, a['d']), wanted, 0.0)
        turn = _then(turn, _rotation(_apply_point(turn, a['p']), axis, amount))
        a2 = _moved_entity(a, turn)
        side = _dot(_sub(a2['p'], b['p']), b['d'])
        return _then(turn, _translation(_mul(b['d'], min(max(side, distance), high_distance) - side)))
    if kind == 'limitAngle':
        if a.get('d') is None or b.get('d') is None:
            raise ValueError('A limit angle mate needs a direction on both sides: a flat face, a cylinder or an edge')
        if high_angle < angle:
            raise ValueError('maxAngle is less than angle: give the angle range smallest first')
        if a['kind'] != b['kind']:       # an axis or edge against a face: the angle to the face itself, as the angle mate has it
            lean = (math.pi / 2 - _angle_between(a['d'], b['d'])) * (-1.0 if flip else 1.0)
            return solve_constraint(a, b, 'angle', 0.0, min(max(lean, angle), high_angle), flip)
        target = _mul(b['d'], -1.0) if a['kind'] == b['kind'] == 'plane' and not flip else b['d']
        now = _angle_between(a['d'], target)
        axis, amount = _turn_to(a['d'], target, min(max(now, angle), high_angle))
        return _rotation(a['p'], axis, amount)
    raise ValueError(f'kind must be one of: {", ".join(ADVANCED_MATES)}')


def pick_mate(a, b, kind, distance=0.0, flip=False, aim=None):
    """The two mates MateSet has that Constrain did not (audit AS-009), on one part: flush puts two flat faces in one plane, facing the same way
    (coincident with flip: the faces lie side by side, not against each other), at `distance` apart along the normal; insert puts a circular rim
    of the part onto one of the parent (a pin into a hole, a bolt head onto its seat): the axes in line and the rim centres together, the part's
    rim `distance` out along the parent's axis. flip turns the part's axis the other way round, as on concentric."""
    if kind == 'flush':
        if (a['kind'], b['kind']) != ('plane', 'plane'):
            raise ValueError('Flush needs two flat faces')
        return solve_constraint(a, b, 'distance' if distance else 'coincident', distance, 0.0, not flip)
    if any(e.get('surface') != 'circular edge' for e in (a, b)):
        raise ValueError('An insert mate needs two circular rims: pick the edge of a hole or of a round end on each part')
    turn = solve_constraint(a, b, 'parallel', 0.0, 0.0, flip, aim)
    a2 = _moved_entity(a, turn)
    return _then(turn, _translation(_sub(_add(b['p'], _mul(b['d'], distance * b.get('outward', 1.0))), a2['p'])))     # the gap goes out of the parent


def _more_picks(raw, kind, start):
    """The extra picks of an advanced mate as entities: symmetric's plane (on the parent, or a point with its direction); width's part face then
    parent face."""
    from mtstudio.kernel.geometry_kernel import _point
    rows = list(raw.get('more') or [])
    out = []
    for index, value in enumerate(rows[:2]):
        on = raw['solid'] if kind == 'width' and index == 0 else raw['parent']
        point = list(_point(value, 'more'))
        carried = value.get('direction') if isinstance(value, dict) else None
        try:
            found = entity(on, point, 'face', facing=carried, name=value.get('face') if isinstance(value, dict) else None)
        except ValueError:
            found = None
        off_face = found is not None and math.dist(point, found['p']) > 1e-6     # a point in space with a direction, not a click on a face
        if kind == 'symmetric' and (found is None or found['kind'] != 'plane' or off_face) and carried:
            found = {'kind': 'plane', 'p': point, 'd': _unit(list(carried)), 'r': 0.0, 'surface': 'picked plane'}
        if found is None:
            raise ValueError('A pick of more is on no face of its part')
        if kind == 'width' and index == 0 and start is not None:
            found = move_entity(found, start)
        out.append(found)
    return out


def _fixed_target(raw):
    """toPlane (a plane of the origin or of a step) or toLine (an axis, a sketch line) as the mate's target."""
    from mtstudio.kernel.geometry_kernel import _line
    if raw.get('toPlane') is not None:
        origin, normal = raw['toPlane']['origin'], raw['toPlane']['normal']
        return {'kind': 'plane', 'p': list(origin), 'd': _unit(list(normal)), 'r': 0.0, 'surface': 'plane', 'c': list(origin)}
    start, end = _line(raw['toLine'], 'toLine')
    return {'kind': 'axis', 'p': list(start), 'd': _unit(_sub(list(end), list(start))), 'r': 0.0, 'surface': 'line'}


def _turn_axis(raw, start):
    """The edge (or round face) picked with `about`, on the part or on its parent, whichever it lies on, as an axis."""
    from mtstudio.kernel.geometry_kernel import _point, shape_of, _unique_edges
    at = list(_point(raw['about'], 'about'))
    sides = [raw['solid'], *([raw['parent']] if raw.get('parent') is not None else [])]
    gaps = [_nearest(shape_of(side), _unique_edges(shape_of(side)), at)[1] for side in sides]
    best = min(range(len(sides)), key=lambda i: gaps[i] if gaps[i] is not None else math.inf)
    found = entity(sides[best], at, 'edge', name=raw['about'].get('face') if isinstance(raw['about'], dict) else None)
    return move_entity(found, start) if best == 0 and start is not None else found


def angle_about(a, b, axis, angle, flip):
    """The turn about the picked axis that brings the part's face (or axis) to `angle` from the parent's, the nearer of the two ways."""
    if a.get('d') is None or b.get('d') is None:
        raise ValueError('An angle mate needs a direction on both sides: pick a flat face, a cylinder or an edge, not a sphere')
    u, da = _unit(axis['d']), a['d']
    if a['kind'] != b['kind']:
        target, wanted = b['d'], math.sin(angle) * (-1.0 if flip else 1.0)      # against a face: 0 lies along it
    else:
        target, wanted = (_mul(b['d'], -1.0) if a['kind'] == 'plane' and not flip else b['d']), math.cos(angle)
    along = _dot(da, u) * _dot(target, u)                        # this part of the direction does not turn
    c, s = _dot(da, target) - along, _dot(_cross(u, da), target)
    reach = math.hypot(c, s)
    if reach < 1e-9:
        raise ValueError('Turning about the picked edge does not change this angle: pick another edge to turn about')
    share = (wanted - along) / reach
    if abs(share) > 1 + 1e-9:
        raise ValueError(f'Turning about the picked edge cannot reach {math.degrees(angle):.4g} deg: pick another edge to turn about')
    middle, half = math.atan2(s, c), math.acos(max(-1.0, min(1.0, share)))
    turns = [math.atan2(math.sin(value), math.cos(value)) for value in (middle + half, middle - half)]
    if angle > math.pi + 1e-9:      # past the half turn: measured on round the edge, so the other side of it (DM-127)
        return _rotation(axis['p'], u, turns[1])
    return _rotation(axis['p'], u, min(turns, key=abs))


def _without_turn(raw, picks, kind, trsf, start, aim):
    """The dragged part of a concentric mate with its turn locked: turned as it is without the drag, slid along the axis as far as it was dragged."""
    from mtstudio.kernel.geometry_kernel import _num
    plain = move_entity(picks[0], start.Inverted())
    rest = solve_constraint(plain, picks[1], kind, _num(raw.get('distance', 0.0), 'distance'), 0.0, bool(raw.get('flip')), aim)
    along = _unit(picks[1]['d'])
    slid = _dot(_sub(_apply_point(trsf, picks[0]['p']), _apply_point(rest, plain['p'])), along)
    return _then(rest, _translation(_mul(along, slid))).Multiplied(start.Inverted())


def _unused_number(raw, kind):
    """A distance or an angle that this kind of mate does not read is told: 3 mm on a coincident mate moved nothing, and nothing said so."""
    from mtstudio.kernel.geometry_kernel import _num
    from mtstudio.kernel.mate_notes import note
    for key, unread, use in (('distance', ('coincident', 'concentric', 'parallel', 'perpendicular', 'angle'), 'distance'),
                             ('angle', ('coincident', 'concentric', 'parallel', 'perpendicular', 'distance', 'tangent', 'insert', 'flush'), 'angle')):
        if kind in unread and abs(_num(raw.get(key) or 0.0, key)) > 1e-12:
            note(f'a {kind} mate does not use its {key}: set kind to "{use}", or take the {key} out')


def constrain(raw):
    from mtstudio.kernel.geometry_kernel import _num, _point
    kind = str(raw.get('kind') or 'coincident').strip().lower()
    kind = {name.lower(): name for name in ADVANCED_MATES}.get(kind, kind)      # profileCentre, limitDistance ... as written
    from mtstudio.kernel.geometry_joint_options import AXIS_ENDS, _word, is_round, picked_axes
    from mtstudio.kernel.geometry_joint_options import on_parent, on_part
    from mtstudio.kernel.named_faces import level_of, line_of, mate_asks, of_this_file, resolve
    line = line_of(raw)
    raw = on_part(on_parent(resolve(raw)))      # picks given in the parts' own coordinates, put where the parts stand
    ends = _word(raw, 'axisEnds', AXIS_ENDS, 'flip')
    picks, clicks = [], []
    for solid_key, point_key, entity_key in (('solid', 'fromPoint', 'fromEntity'), ('parent', 'toPoint', 'toEntity')):
        if solid_key == 'parent' and (raw.get('toPlane') is not None or raw.get('toLine') is not None):
            picks.append(_fixed_target(raw))      # a plane or a line of the assembly itself (AS-069, AS-070)
            clicks.append((list(picks[-1]['p']), 'face' if picks[-1]['kind'] == 'plane' else 'edge'))
            continue
        if raw.get(solid_key) is None or raw.get(point_key) is None:
            raise ValueError('Click a face or an edge on the part to mate to, or choose a plane, an axis or a line of the assembly')
        what = str(raw.get(entity_key) or 'face').strip().lower()
        if what not in ENTITIES:
            raise ValueError(f"{entity_key} must be face or edge")
        clicks.append((list(_point(raw[point_key], point_key)), what))
        carried = raw[point_key].get('direction') if isinstance(raw[point_key], dict) else None
        named = raw[point_key].get('face') if isinstance(raw[point_key], dict) else None     # the face's name in the pick (AS-010)
        picks.append(origin_as(entity(raw[solid_key], clicks[-1][0], what, facing=carried if what == 'face' else None, name=named), kind))
    _unused_number(raw, kind)
    aim = None
    if ends == 'picks' and kind in ('coincident', 'distance', 'concentric', 'insert') and is_round(picks[0]) and is_round(picks[1]) and raw.get('parent') is not None and raw.get('toLine') is None:
        lead, into = picked_axes(raw['solid'], *clicks[0], picks[0], raw['parent'], *clicks[1], picks[1])
        aim = into if _dot(lead, picks[0]['d']) > 0 else _mul(into, -1.0)   # a['d'] turned so that the part's clicked end leads into the opening
    start = (start_moves(raw, 'start', 1) or [None])[0]     # the drag's start pose (AS-017): the part is picked as drawn, then solved from there
    if start is not None:
        picks[0] = move_entity(picks[0], start)
    if kind == 'angle' and raw.get('about') is None and _num(raw.get('angle', 0.0), 'angle') > math.pi + 1e-9:
        raise ValueError('An angle of more than 180 degrees needs an edge to turn about: pick it under about, or use the rest of the full turn')
    if kind == 'angle' and raw.get('about') is not None:      # turned about the edge the user picked, not one the solver chose (AS-043)
        trsf = angle_about(picks[0], picks[1], _turn_axis(raw, start), _num(raw.get('angle', 0.0), 'angle'), bool(raw.get('flip')))
    elif kind in PICK_MATES:   # insert and flush, as in the mate set, on one Constrain too (audit AS-009)
        trsf = pick_mate(picks[0], picks[1], kind, _num(raw.get('distance', 0.0), 'distance'), bool(raw.get('flip')), aim)
    elif kind in ADVANCED_MATES:     # symmetric, width, profile centre, limit distance and angle (audit AS-009 round 3)
        trsf = advanced_mate(picks[0], picks[1], kind, _more_picks(raw, kind, start), _num(raw.get('distance', 0.0), 'distance'),
                             _num(raw.get('maxDistance', 0.0), 'maxDistance'), _num(raw.get('angle', 0.0), 'angle'),
                             _num(raw.get('maxAngle', math.pi), 'maxAngle'), bool(raw.get('flip')))
    else:
        trsf = solve_constraint(picks[0], picks[1], kind, _num(raw.get('distance', 0.0), 'distance'), _num(raw.get('angle', 0.0), 'angle'), bool(raw.get('flip')), aim)
    if raw.get('lockTurn') and start is not None and picks[0].get('d') is not None:      # dragged: it may slide along the axis, not turn about it
        trsf = _without_turn(raw, picks, kind, trsf, start, aim)
    from mtstudio.kernel.mates_together import asked, together
    ask = lambda side: asked(kind, side, picks[1], _num(raw.get('distance', 0.0), 'distance'), _num(raw.get('angle', 0.0), 'angle'), bool(raw.get('flip')))
    if start is None and raw.get('about') is None:      # a move that would undo an earlier mate of this part: solved with it (AS-076)
        trsf = together(of_this_file(raw['solid'], 'holds'), ask(picks[0]), trsf)
    landed = _moved_entity(picks[0], trsf)        # the part's pick where the solve put it (picks[0] is already at the drag's start)
    if start is not None:
        trsf = trsf.Multiplied(start)
    from mtstudio.kernel.geometry_joint_options import _bodies, held_together
    from mtstudio.kernel.geometry_mate_check import overlap_note, stamp_constrain, stamp_turn
    bodies, lead = _bodies(raw)      # a sub-assembly moves as a whole with the part clicked (AS-003)
    placed = [moved(body, trsf) for body in bodies]
    kept = held_together(bodies, placed, lead)
    if kept is not placed:
        return {'solid': kept[lead], 'solids': kept}
    # the Constrain leaves a record on the part, checked again after the build, as a Mate's is (audit AS-002 round 3)
    parent, mine = raw.get('parent'), ask(landed)
    if mine is not None:
        level = level_of(raw['solid'])
        placed[lead]['holds'] = [*(row for row in placed[lead].get('holds') or [] if row.get('level', level) == level), {**mine, 'level': level}]
        if line:      # for a ring of parts (named_faces.ring)
            placed[lead] = mate_asks(placed[lead], bodies[lead], parent, landed, picks[1], line, kind, mine['distance'], mine['angle'], mine['flip'])
    if parent is None:
        return {'solid': placed[lead], 'solids': placed}
    placed[lead] = stamp_constrain(placed[lead], parent, landed, picks[1], kind, bool(raw.get('flip')), _num(raw.get('distance', 0.0), 'distance'))
    if raw.get('lockTurn'):
        placed[lead] = stamp_turn(placed[lead], parent, picks[1])
    from mtstudio.kernel.mate_notes import fit_note
    why = fit_note(picks[0], picks[1], kind)
    if not (line and line['more']):
        placed = [overlap_note(body, parent, why) for body in placed]     # a part left inside its parent is told (hands-on HA-15)
    return {'solid': placed[lead], 'solids': placed}


# ---------------------------------------------------------------- components
def _solids_of(shape):
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_solid
    found, explorer = [], TopExp_Explorer(shape, TopAbs_SOLID)
    while explorer.More():
        found.append(occ_solid(explorer.Current()))
        explorer.Next()
    return found


def body_count(raw):
    from mtstudio.kernel.geometry_kernel import shape_of
    return {'solid': raw['solid'], 'count': len(_solids_of(shape_of(raw['solid'])))}


def make_body(spec):
    """Build op p4_body: the index-th solid body of a multi-body part, in Open CASCADE's order."""
    from mtstudio.kernel.geometry_kernel import build_shape
    bodies = _solids_of(build_shape(spec['base']))
    if not 0 <= spec['index'] < len(bodies):
        raise ValueError(f"The part has {len(bodies)} bod{'y' if len(bodies) == 1 else 'ies'}: there is no body {spec['index'] + 1}")
    return bodies[spec['index']]


def body_of_solid(raw):
    """One body of a part as a component of its own: body index (from 0) of the part, with the property Component = name and the number of the body,
    keeping the part's material and its other properties."""
    from mtstudio.kernel.geometry_kernel import _carry, native_solid, spec_of
    index = raw.get('index', 0)
    if type(index) is float and index.is_integer():
        index = int(index)
    if type(index) is not int:
        raise ValueError('index must be a whole number')
    solid = raw['solid']
    result = _carry(native_solid({'op': 'p4_body', 'base': spec_of(solid), 'index': index}), solid)
    name = str(raw.get('name') or 'Component').strip() or 'Component'
    result['properties'] = {**(solid.get('properties') or {}), 'Component': f'{name} {index + 1}'}
    return result


# ---------------------------------------------------------------- ground
def moves_of(solid):
    """The rigid moves applied to a solid last (joints, mates, places: the transform ops at the top of its build), as one gp_Trsf, and how many there were."""
    from OCP.gp import gp_Trsf
    from mtstudio.kernel.geometry_kernel import _trsf_of, spec_of
    total, spec, count = gp_Trsf(), spec_of(solid), 0
    while isinstance(spec, dict) and spec.get('op') == 'transform':
        step = _trsf_of(spec)
        if abs(step.ScaleFactor() - 1.0) > 1e-12 or step.IsNegative():
            break   # a mirror or a scale is part of the shape, not a pose
        total = total.Multiplied(step)
        spec, count = spec['base'], count + 1
    return total, count


def ground_move(raw):
    """Ground: move `solid` by the inverse of the moves the grounded part was given, so the grounded part is back where it was drawn and this part keeps
    its place relative to it. Give every part of the assembly (the grounded one too) the same grounded part."""
    trsf, count = moves_of(raw['grounded'])
    if count == 0:
        return dict(raw['solid'])
    result = moved(raw['solid'], trsf.Inverted())
    if raw['solid'].get('mated'):      # every part moves the same, so the mates still hold: their records move with the part (audit AS-002)
        from mtstudio.kernel.geometry_mate_check import moved as moved_mates
        result['mated'] = moved_mates(raw['solid']['mated'], trsf.Inverted())
    return result


def joint_position(raw):
    """A named joint position: `values` are "parameter = expression" lines (Capture position writes them); checked here, applied by Revert position."""
    import re
    name = str(raw.get('name') or '').strip()
    if not name:
        raise ValueError('A position needs a name')
    rows = [str(v) for v in raw.get('values') or []]
    for row in rows:
        if not re.fullmatch(r'\s*[A-Za-z_]\w*\s*=\s*\S.*', row):
            raise ValueError(f'A position value is "parameter = expression", for example "crank = 30 deg": {row!r} is not')
    return {'name': name, 'count': len(rows)}
