"""Assembly: typed joints with limits, and exploded views.

A joint puts a part's frame (a point and an axis in the part's own coordinates) onto the parent's frame, the axes and the
origins coinciding, then leaves the part only the motion its type allows:

- rigid        no motion (a fixed roll about the axis and a fixed offset along it may be set)
- revolute     spins about the shared axis, within angleMin..angleMax
- slider       slides along the shared axis, within offsetMin..offsetMax
- cylindrical  both, each within its limits

A value outside its limits holds the joint at its stop with a warning that names the limit, so a drive or a sweep reports where a mechanism stops
and the rest of the assembly stays on screen (gap audit AS-057, 2026-12-13).
The part moves like any other solid: its sheet-metal record and properties go with it.
"""
from __future__ import annotations

import math

KINDS = ('rigid', 'revolute', 'slider', 'cylindrical')
EXPLODE_DIRECTIONS = ('radial', 'x', 'y', 'z')


def _within(value, low, high, what, unit, scale):
    if low > high:
        raise ValueError(f'The limits of the {what} are the wrong way round: the lower limit {low * scale:g} {unit} is above the upper limit {high * scale:g} {unit}')
    if value < low - 1e-9 * max(1.0, abs(low)) or value > high + 1e-9 * max(1.0, abs(high)):
        from mtstudio.kernel.mate_notes import note
        stop = low if value < low else high
        open_end = lambda end: abs(end) >= 999.0            # the joints write +-1000 m (or 1e9) for no stop
        limits = (f'{low * scale:g} to {high * scale:g} {unit}' if not open_end(low) and not open_end(high) else
                  f'(at most {high * scale:g} {unit}, no lower stop)' if open_end(low) else f'(at least {low * scale:g} {unit}, no upper stop)')
        note(f'The {what} {value * scale:g} {unit} is outside its limits {limits}: held at its stop, {stop * scale:g} {unit}')
        return stop
    return value


def joint(kind):
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _num, op_mate
        angle = offset = 0.0
        if kind in ('revolute', 'cylindrical'):
            angle = _num(raw['angle'], 'angle')
            angle = _within(angle, _num(raw['angleMin'], 'angleMin'), _num(raw['angleMax'], 'angleMax'), 'joint angle', 'deg', 180 / math.pi)
        if kind in ('slider', 'cylindrical'):
            offset = _num(raw['offset'], 'offset')
            offset = _within(offset, _num(raw['offsetMin'], 'offsetMin'), _num(raw['offsetMax'], 'offsetMax'), 'joint offset', 'mm', 1000.0)
        if kind == 'rigid':
            angle, offset = _num(raw.get('angle', 0.0), 'angle'), _num(raw.get('offset', 0.0), 'offset')
        angle += raw.get('baseTurn', 0.0)      # the way round its parent stands (named_faces.placed_on)
        return op_mate({**raw, 'angle': angle, 'offset': offset, 'mateSlides': kind in ('slider', 'cylindrical')})   # a slide along the axis is its motion
    return run


def explode(raw):
    """Move a part away from the explosion centre: radially (along the line from the centre to the middle of the part's box)
    or along one axis only, by `factor` times that distance. A factor of 0 leaves it where it is, 1 doubles its distance."""
    from mtstudio.kernel.geometry_kernel import _num, _point, _transformed
    solid = raw['solid']
    bounds = solid.get('bounds')
    if not bounds:
        raise ValueError('The part has no extent to explode from (re-evaluate it from its MT source)')
    mode = str(raw.get('direction') or 'radial').strip().lower()
    if mode not in EXPLODE_DIRECTIONS:
        raise ValueError(f"direction must be one of: {', '.join(EXPLODE_DIRECTIONS)}")
    centre, factor = _point(raw['centre'], 'centre'), _num(raw['factor'], 'factor')
    away = [(bounds[i] + bounds[i + 3]) / 2 - centre[i] for i in range(3)]
    if mode != 'radial':
        keep = 'xyz'.index(mode)
        away = [value if index == keep else 0.0 for index, value in enumerate(away)]
    return _transformed(solid, kind='translate', vector=[factor * value for value in away])


# ---------------------------------------------------------------- pick-based mates and as-built joints
FACE_MATES = ('mate', 'align')
AS_BUILT = ('revolute', 'slider')


def mate_faces(raw):
    """Mate two flat faces: the part's face nearest `fromPoint` and the parent's face nearest `toPoint` (both points are as the solids sit now). kind mate puts
    the faces against each other (their outward normals opposed); align makes them flush (normals the same way). The picked points are brought together;
    offset is the gap between the faces (mate) or how far the part's face stands out of the parent's (align); angle spins the part about the face normal, counter-clockwise seen from outside the parent's face."""
    from mtstudio.kernel.geometry_frame import _end_face
    from mtstudio.kernel.geometry_hardware import _hole_start
    from mtstudio.kernel.geometry_kernel import _num, op_mate, picked_point, shape_of
    kind = str(raw.get('kind') or 'mate').strip().lower()
    if kind not in FACE_MATES:
        raise ValueError(f"kind must be one of: {', '.join(FACE_MATES)}")
    part, parent = raw['solid'], raw['parent']
    from_point, to_point = picked_point(raw['fromPoint'], 'fromPoint'), picked_point(raw['toPoint'], 'toPoint')
    part_face, part_normal = _end_face(shape_of(part), from_point)
    parent_face, parent_normal = _end_face(shape_of(parent), to_point)
    origin_from, origin_to = _hole_start(part_face, part_normal, from_point), _hole_start(parent_face, parent_normal, to_point)
    gap = _num(raw.get('offset', 0.0), 'offset')
    axis_to = [-c for c in parent_normal] if kind == 'mate' else list(parent_normal)
    slide = -gap if kind == 'mate' else gap
    from mtstudio.kernel.geometry_mate_check import overlap_note
    return overlap_note(op_mate({'solid': part, 'fromPoint': {'coordinates': origin_from}, 'fromNx': part_normal[0], 'fromNy': part_normal[1], 'fromNz': part_normal[2],
                    'toPoint': {'coordinates': origin_to}, 'toNx': axis_to[0], 'toNy': axis_to[1], 'toNz': axis_to[2],
                    'angle': _num(raw.get('angle', 0.0), 'angle') * (-1.0 if kind == 'mate' else 1.0), 'offset': slide}), parent)   # counter-clockwise seen from outside the parent's face: its axis points into it for a mate; an overlap is told (hands-on HA-15)


def as_built(raw):
    """An as-built joint: the part stays where it is drawn and gets the motion of a joint about/along `axis`: revolute turns it about the axis line by angle
    (within angleMin..angleMax), slider slides it along the axis by offset (within offsetMin..offsetMax). At 0 nothing moves."""
    from mtstudio.kernel.geometry_kernel import _line, _num, _transformed
    kind = str(raw.get('kind') or 'revolute').strip().lower()
    if kind not in AS_BUILT:
        raise ValueError(f"kind must be one of: {', '.join(AS_BUILT)}")
    start, end = _line(raw['axis'], 'axis')
    if kind == 'revolute':
        angle = _num(raw['angle'], 'angle')
        angle = _within(angle, _num(raw['angleMin'], 'angleMin'), _num(raw['angleMax'], 'angleMax'), 'joint angle', 'deg', 180 / math.pi)
        return _transformed(raw['solid'], kind='rotate', axis_start=list(start), axis_end=list(end), angle=angle)
    offset = _num(raw['offset'], 'offset')
    offset = _within(offset, _num(raw['offsetMin'], 'offsetMin'), _num(raw['offsetMax'], 'offsetMax'), 'joint offset', 'mm', 1000.0)
    along = [e - s for s, e in zip(start, end)]
    length = math.sqrt(sum(c * c for c in along))
    return _transformed(raw['solid'], kind='translate', vector=[offset * c / length for c in along])
