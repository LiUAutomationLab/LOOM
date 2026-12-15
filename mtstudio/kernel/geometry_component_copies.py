"""Copies of parts that stand in an assembly: the component pattern and the component mirror (gap audit 2026-12-13).

Both read the parts where they stand (after their mates and places), so the copies follow the first one: its mate, its place and its sizes.
A copy is the part itself moved: it keeps the part's names, material, holes and joint origins, and drops what is the first one's alone: the
record of the mate that placed it, and that it is fixed.

Component pattern, `kind`:
  row      copy i stands i steps of (dx, dy, dz) further
  round    copy i is turned i times `angle` about an axis (0: evenly round the whole turn)
  points   one copy at each point, moved by the way from `from` (else the first point, where the first part stands) to it
  holes    one copy in each other hole of the same size and direction on a part: click the hole the first part stands in
  curve    copy i stands i steps further along a curve, turned with it (geometry_copies_on_curve)
"""
from __future__ import annotations

import math

KINDS = ('row', 'round', 'points', 'holes', 'curve')
HANDS = ('opposite', 'copy', 'turned')
SAME_RADIUS = 1e-6       # metres: holes this close in size are one size
SAME_WAY = 1 - 1e-9      # the cosine between the axes of two holes that point the same way


def _copy_of(solid, move):
    """`solid` moved by `move(solid)` as a part of its own."""
    from mtstudio.kernel.geometry_mate_check import is_fixed
    made = move(solid)
    made.pop('mated', None)
    made.pop('holds', None)
    made.pop('warnings', None)      # said once, on the first
    if is_fixed(made):
        made['properties'] = {key: value for key, value in made['properties'].items() if key != 'Grounded'}
    if solid.get('mt_call_chain') and not made.get('mt_call_chain'):
        made['mt_call_chain'] = [dict(link) for link in solid['mt_call_chain']]
    return made


def _solids(raw, what):
    solids = list(raw.get('solids') or [])
    if not solids:
        raise ValueError(f'{what} needs the parts to copy (solids)')
    return solids


def _numbers(raw, *keys):
    from mtstudio.kernel.geometry_kernel import _num
    return [_num(raw.get(key) or 0.0, key) for key in keys]


def _unit(vector, what):
    size = math.hypot(*vector)
    if size < 1e-12:
        raise ValueError(f'{what} is (0, 0, 0)')
    return [value / size for value in vector]


# ---------------------------------------------------------------- pattern
def op_component_pattern(raw):
    from mtstudio.kernel.geometry_arrange import _frame_move
    solids = _solids(raw, 'Component pattern')
    kind = str(raw.get('kind') or 'row').strip('"')
    if kind not in KINDS:
        raise ValueError('Component pattern: kind is one of ' + ', '.join(KINDS))
    moves = {'row': _row, 'round': _round, 'points': _points, 'holes': _holes, 'curve': _curve}[kind](raw)      # the moves of copies 1, 2 ...
    skip = {int(value) for value in raw.get('skip') or []}
    wrong = sorted(value for value in skip if not 1 <= value <= len(moves))
    if wrong:
        raise ValueError(f'Component pattern: skip names copy {wrong[0]}, but the copies are 1 to {len(moves)} (the first part is not a copy)')
    return {'copies': [_copy_of(solid, lambda part, trsf=trsf: _frame_move(part, trsf))
                       for number, trsf in enumerate(moves, 1) if number not in skip for solid in solids]}


def _count(raw):
    count = int(raw.get('count') or 0)
    if not 2 <= count <= 500:
        raise ValueError('Component pattern: count is how many there are in all, the first one included: 2 to 500')
    return count


def _row(raw):
    from mtstudio.kernel.geometry_arrange import _translation
    step = _numbers(raw, 'dx', 'dy', 'dz')
    if math.hypot(*step) < 1e-9:
        raise ValueError('Component pattern: give the step from one copy to the next (dx, dy, dz)')
    return [_translation([value * number for value in step]) for number in range(1, _count(raw))]


def _round(raw):
    from mtstudio.kernel.geometry_arrange import _rotation
    from mtstudio.kernel.geometry_axis_pick import axis_line
    from mtstudio.kernel.geometry_kernel import _line, _point
    from mtstudio.kernel.geometry_model_options import _pts
    count, (angle,) = _count(raw), _numbers(raw, 'angle')
    if _pts(raw, 'axisAt') or isinstance(raw.get('axis'), dict):
        start, end = _line(axis_line(raw))
    else:      # the upright axis through a point, or through the origin
        start = list(_point(raw['centre'], 'centre')) if raw.get('centre') else [0.0, 0.0, 0.0]
        end = [start[0], start[1], start[2] + 1.0]
    step = angle if abs(angle) > 1e-12 else 2 * math.pi / count
    return [_rotation(start, end, step * number) for number in range(1, count)]


def _points(raw):
    from mtstudio.kernel.geometry_arrange import _translation
    from mtstudio.kernel.geometry_kernel import _point
    points = [list(_point(point, 'points')) for point in raw.get('points') or []]
    if raw.get('from'):
        base = list(_point(raw['from'], 'from'))
    elif points:
        base, points = points[0], points[1:]
    if not points:
        raise ValueError('Component pattern: give the points, the first where the first part stands (or give that one as from)')
    return [_translation([a - b for a, b in zip(point, base)]) for point in points if math.dist(point, base) > 1e-9]


def _curve(raw):
    from mtstudio.kernel.geometry_copies_on_curve import curve_moves
    if not isinstance(raw.get('path'), dict):
        raise ValueError('Component pattern: choose the curve the copies go along (path)')
    (spacing,) = _numbers(raw, 'spacing')
    if spacing < 0:
        raise ValueError('Component pattern: spacing is a length along the curve, not below 0')
    return curve_moves(raw['path'], _count(raw), spacing, raw.get('turnWithCurve') is not False, raw.get('flip') is True)


def _holes(raw):
    from mtstudio.kernel import geometry_construct as gc
    from mtstudio.kernel.geometry_arrange import _translation
    from mtstudio.kernel.geometry_hole_alignment import holes_of
    from mtstudio.kernel.geometry_model_options import _pts
    near = _pts(raw, 'holeAt')
    if not near or not isinstance(raw.get('holeSolid'), dict):
        raise ValueError('Component pattern: click the hole the first part stands in (holeAt on holeSolid)')
    holes = holes_of(gc.shape_of_input(raw['holeSolid'], 'holeSolid'))
    if not holes:
        raise ValueError('Component pattern: the part clicked has no round holes')
    at = [float(value) for value in near[0]]
    first = min(holes, key=lambda hole: _off_wall(at, hole))
    if _off_wall(at, first) > 1e-3 + 0.25 * first['widest']:
        raise ValueError('Component pattern: there is no round hole at the click: click the wall or the rim of the hole')
    base, way = _mouth(first, first['axis']), first['axis']
    same = [hole for hole in holes if hole is not first and abs(hole['radius'] - first['radius']) <= SAME_RADIUS
            and abs(hole['widest'] - first['widest']) <= SAME_RADIUS and abs(sum(a * b for a, b in zip(hole['axis'], way))) >= SAME_WAY]
    if not same:
        raise ValueError(f'Component pattern: the part has no other hole of {2000 * first["radius"]:g} mm in that direction')
    others = [_mouth(hole, way) for hole in same]
    others.sort(key=lambda mouth: [round(value, 7) for value in mouth])
    return [_translation([a - b for a, b in zip(mouth, base)]) for mouth in others]


def _off_wall(point, hole):
    """How far a point is from the wall of a hole (its narrowest or widest step), or from its end when it is beyond it."""
    away = [p - a for p, a in zip(point, hole['at'])]
    along = sum(a * b for a, b in zip(away, hole['axis']))
    side = math.hypot(*[a - along * b for a, b in zip(away, hole['axis'])])
    beyond = max(hole['from'] - along, along - hole['to'], 0.0)
    return math.hypot(min(abs(side - hole['radius']), abs(side - hole['widest'])), beyond)


def _mouth(hole, way):
    """The end of a hole on its axis that lies furthest along `way`: the same end of every hole, whichever way its own axis is stored."""
    same = sum(a * b for a, b in zip(hole['axis'], way)) > 0
    reach = hole['to'] if same else hole['from']
    return [a + reach * b for a, b in zip(hole['at'], hole['axis'])]


# ---------------------------------------------------------------- mirror
def op_component_mirror(raw):
    """Each part's image on the other side of a plane. hand opposite: the mirror image, the opposite hand; copy: the same part, the same way
    round, where the image is; turned: the same part turned half round to face the first (about `up`, the world's Z unless the plane lies flat)."""
    from mtstudio.kernel.geometry_arrange import _frame_move, _rotation, _translation
    from mtstudio.kernel.geometry_kernel import _transformed
    solids = _solids(raw, 'Component mirror')
    hand = str(raw.get('hand') or 'opposite').strip('"')
    if hand not in HANDS:
        raise ValueError('Component mirror: hand is one of ' + ', '.join(HANDS))
    point, normal = _mirror_plane(raw)
    if hand == 'opposite':
        return {'images': [_copy_of(solid, lambda part: _transformed(part, kind='mirror', point=point, normal=normal)) for solid in solids]}
    centre = _middle(solids)
    away = sum((c - p) * n for c, p, n in zip(centre, point, normal))
    if hand == 'copy':
        trsf = _translation([-2 * away * n for n in normal])
    else:
        up = [0.0, 0.0, 1.0] if abs(normal[2]) < 1 - 1e-6 else [0.0, 1.0, 0.0]
        lean = sum(a * b for a, b in zip(up, normal))
        up = _unit([a - lean * n for a, n in zip(up, normal)], 'The turn axis')      # in the plane
        foot = [c - away * n for c, n in zip(centre, normal)]
        trsf = _rotation(foot, [a + b for a, b in zip(foot, up)], math.pi)
    return {'images': [_copy_of(solid, lambda part: _frame_move(part, trsf)) for solid in solids]}


def _mirror_plane(raw):
    """(a point of the plane, its unit normal): the flat face clicked (faceAt on faceSolid), the plane given, or the point and normal; moved
    out along the normal by `offset`."""
    from mtstudio.kernel.geometry_joint_options import snapped_pick
    from mtstudio.kernel.geometry_kernel import _point
    picks = raw.get('faceAt') or []
    (offset,) = _numbers(raw, 'offset')
    if picks:
        if not isinstance(raw.get('faceSolid'), dict):
            raise ValueError('faceAt is a click on a flat face of faceSolid: give that body')
        point, normal, found = snapped_pick(raw['faceSolid'], picks[0], 'face', None, 'faceAt')
        if not found or found['kind'] != 'plane':
            raise ValueError('Component mirror: the face clicked is not flat')
    elif isinstance(raw.get('plane'), dict):
        point, normal = list(raw['plane']['origin']), list(raw['plane']['normal'])
    else:
        point = list(_point(raw['point'], 'point')) if raw.get('point') else [0.0, 0.0, 0.0]
        normal = _numbers(raw, 'nx', 'ny', 'nz')
    normal = _unit([float(value) for value in normal], 'The direction the mirror plane faces (nx, ny, nz)')
    return [float(p) + offset * n for p, n in zip(point, normal)], normal


def _middle(solids):
    """The middle of the box round the parts together."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from mtstudio.kernel.geometry_kernel import bbox_limits, shape_of
    box = Bnd_Box()
    for solid in solids:
        BRepBndLib.Add_s(shape_of(solid), box, False)
    limits = bbox_limits(box)
    return [(limits[i] + limits[i + 3]) / 2 for i in range(3)]
