"""A direction given by geometry instead of numbers, for tools whose direction is three numbers (2026-11-24).

Extrude surface was first (geometry_extrude_surface.sweep_direction). The same choice now wraps other kernel entries: directionFrom
"plane normal" (the normal of plane: a sketch plane, a datum plane) or "line or edge" (a line, or a click on a straight edge or a round face
of axisSolid: axisAt), and reverse. Before the op runs, the direction is worked out and written into the tool's own numbers, so the op
itself is unchanged and a file that keeps "xyz" (the default) builds exactly as before.
"""

DIRECTION_INPUTS = {'directionFrom': 'String', 'plane': 'Plane', 'axis': 'Line', 'axisSolid': 'Solid', 'axisAt': 'List<Point>', 'reverse': 'Boolean'}


def _is_true(value):
    return value is True or str(value).strip().lower() == 'true'


def resolve_direction(raw, fields=('nx', 'ny', 'nz')):
    """raw with the direction worked out into fields and the geometry inputs taken out."""
    from mtstudio.kernel.geometry_extrude_surface import sweep_direction
    mode = str(raw.get('directionFrom') or 'xyz')
    reverse = _is_true(raw.get('reverse'))
    out = {key: value for key, value in raw.items() if key not in DIRECTION_INPUTS}
    if mode == 'xyz' and not reverse:
        return out
    numbers = [raw.get(name, 0) for name in fields]
    given = {'dx': numbers[0], 'dy': numbers[1], 'dz': numbers[2], 'directionFrom': mode, 'reverse': reverse,
             **{key: raw[key] for key in ('plane', 'axis', 'axisSolid', 'axisAt') if raw.get(key) not in (None, [], '')}}
    if mode == 'plane normal' and not (isinstance(given.get('plane'), dict) and given['plane'].get('normal')):
        raise ValueError('Normal to a plane: give the plane (a sketch plane, a datum plane or Origin.XY)')
    direction = sweep_direction(given)
    out.update(zip(fields, direction))
    return out

