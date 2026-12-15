"""Measured value (audit DM-077, DM-121, DM-131): a distance, length, area, volume, mass or angle read from the model as it is built, for later steps to use.

    measuredValue   one or two things picked on a body, or on two bodies. Each output holds the reading it is named after; one that this pick does
                    not have (the area of an edge) is left out, so a step that reads it stops with a plain sentence instead of taking a zero.

The reading itself is geometry_measure.measure, the one the Measure panel shows."""
from __future__ import annotations

KINDS = {'body': 'body', 'face': 'face', 'edge': 'edge', 'corner': 'vertex'}


def _thing(solid, place, facing, of, what):
    from mtstudio.kernel import geometry_measure as reading
    from mtstudio.kernel.geometry_construct import picked_edge, picked_face, shape_of_input
    shape = shape_of_input(solid, what)
    if of not in KINDS:
        raise ValueError(f'{what}: choose body, face, edge or corner')
    if of == 'body':
        item = shape
    elif place is None:
        raise ValueError(f'Click the {of} to measure')
    elif of == 'face':
        item = picked_face(shape, place, facing)
    elif of == 'edge':
        item = picked_edge(shape, place)
    else:
        item = reading.resolve_pick(shape, place, 'vertex')[1]
    if item is None:
        raise ValueError(f'No {of} was found at the click')
    return KINDS[of], item, reading.describe(KINDS[of], item)


def op_measured_value(raw):
    import math
    from mtstudio.kernel import geometry_measure as reading
    from mtstudio.kernel.geometry_construct import picks, point_value
    points, ways = picks(raw, 'at') if raw.get('at') else ([], [])
    points, ways = list(points), list(ways or []) + [None] * 2
    first = _thing(raw.get('solid'), points[0] if points else None, ways[0], str(raw.get('of') or 'face'), 'solid')
    kind, _, row = first
    out = {}
    for key, name in (('length_m', 'length'), ('area_m2', 'area'), ('volume_m3', 'volume'), ('radius_m', 'radius')):
        if key in row:
            out[name] = row[key]
    if kind == 'body':
        density = raw['solid'].get('density')
        if density:
            out['mass'] = row['volume_m3'] * density
    place = row.get('point_m') or row.get('centre_m') or (points[0] if points else None)
    other, other_at = raw.get('other'), raw.get('otherAt')
    if other or len(points) > 1:
        if other:
            far, far_ways = picks(raw, 'otherAt') if other_at else ([], [])
            second = _thing(other, far[0] if far else None, (far_ways or [None])[0], str(raw.get('otherOf') or 'face'), 'other')
        else:
            second = _thing(raw.get('solid'), points[1], ways[1], str(raw.get('otherOf') or 'face'), 'solid')
        how = str(raw.get('how') or 'shortest')
        between = reading.measure_between(first, second)
        ends = between.get('points_m')
        if how == 'centres':
            ends = [reading._centre(first[1]), reading._centre(second[1])]
        elif how not in ('shortest', 'along x', 'along y', 'along z'):
            raise ValueError('how: shortest, centres, along x, along y or along z')
        if not ends:
            raise ValueError('The distance between these two could not be measured')
        value = math.dist(*ends)
        if how.startswith('along '):
            axis = 'xyz'.index(how[-1])
            value = abs(ends[1][axis] - ends[0][axis])
            ends = [ends[0], [ends[1][i] if i == axis else ends[0][i] for i in range(3)]]
        out.update(distance=value, start=point_value(ends[0]), end=point_value(ends[1]))
        if 'angle_deg' in between:
            out['angle'] = math.radians(between['angle_deg'])
    elif place is not None:
        out.update(start=point_value(place), end=point_value(place))
    return out


def op_driven_size(raw):
    sizes = (raw.get('plane') or {}).get('sizes') or {}
    name = str(raw.get('name') or '').strip()
    if name not in sizes:
        has = ', '.join(sizes)
        raise ValueError(f"The sketch has no driven size called '{name}'" + (f'. It has {has}' if has else ': right-click a driven size in the sketch and give it a name'))
    return dict(sizes[name])


KERNEL_OPS = {
    'drivenSize': ({'plane': 'Plane', 'name': 'String'}, {'length': 'Length', 'angle': 'Angle'}, {'plane': 'inputs.plane', 'name': 'inputs.name'}, op_driven_size,
                   'The value of a named driven dimension of a sketch, for later steps to read'),
    'measuredValue': (
        {'solid': 'Solid', 'at': 'List<Point>', 'of': 'String', 'other': 'Solid', 'otherAt': 'List<Point>', 'otherOf': 'String', 'how': 'String'},
        {'distance': 'Length', 'length': 'Length', 'area': 'Area', 'volume': 'Volume', 'mass': 'Real', 'angle': 'Angle', 'radius': 'Length', 'start': 'Point', 'end': 'Point'},
        {name: 'inputs.' + name for name in ('solid', 'at', 'of', 'other', 'otherAt', 'otherOf', 'how')},
        op_measured_value,
        'The distance, length, area, volume, mass or angle of things picked on the model (Open CASCADE BRepExtrema and GProp), as values later steps can read'),
}
