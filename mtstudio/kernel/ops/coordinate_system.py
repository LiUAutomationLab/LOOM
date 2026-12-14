"""Coordinate system (Geometry.Operations.CoordinateSystem, audit PF-038): a named frame kept on a part, moving with it.

A frame is an origin, a Z axis and an X axis (Y = Z x X). It rides on the solid as a port of kind 'csys' (like a joint origin, which has
an axis and an optional X), so it moves when the part moves. Mass properties and Measure read it by name to give their numbers in it
(mtstudio.kernel.frames), and the STEP / STL export can write the part as seen from it."""
from __future__ import annotations

KIND = 'csys'


def op_coordinate_system(raw):
    from mtstudio.kernel.frames import frame_record
    from mtstudio.kernel.geometry_kernel import _num, _point
    solid = raw['solid']
    name = str(raw.get('name') or '').strip()
    if not name:
        raise ValueError('A coordinate system needs a name, for example base')
    at = raw.get('at')
    position = list(_point(at, 'at')) if at not in (None, [], {}) else [0.0, 0.0, 0.0]
    carried = at.get('direction') if isinstance(at, dict) else None
    z = carried or [_num(raw.get(k, d), k) for k, d in (('zx', 0.0), ('zy', 0.0), ('zz', 1.0))]
    x = [_num(raw.get(k, d), k) for k, d in (('xx', 1.0), ('xy', 0.0), ('xz', 0.0))]
    record = frame_record(name, position, z, x, KIND)
    result = dict(solid)
    result['ports'] = [*[p for p in solid.get('ports') or [] if p.get('name') != name], record]
    return {'solid': result, 'point': {'coordinates': position, 'direction': record['direction'], 'xDirection': record['xDirection']}}


KERNEL_OPS = {
    'coordinateSystem': ({'solid': 'Solid', 'at': 'Point', 'name': 'String', 'zx': 'Real', 'zy': 'Real', 'zz': 'Real', 'xx': 'Real', 'xy': 'Real', 'xz': 'Real'},
                         {'solid': 'Solid', 'point': 'Point'},
                         {key: 'inputs.' + key for key in ('solid', 'at', 'name', 'zx', 'zy', 'zz', 'xx', 'xy', 'xz')},
                         op_coordinate_system,
                         'Coordinate system: a named origin with X, Y and Z axes kept on a part, for Measure, Mass properties and export to use'),
}
