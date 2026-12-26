"""SubD solid (Geometry.Solids.SubDSolid): a closed control cage of quads smoothed into a solid by Catmull-Clark subdivision, with sharp crease
edges; each face becomes a bicubic B-spline patch and the patches are sewn into one closed solid. Geometry in mtstudio.kernel.geometry_subd."""
from __future__ import annotations


def op_subd(raw):
    from mtstudio.kernel.geometry_kernel import _num, _point, native_solid
    points = [list(_point(p, 'points')) for p in raw.get('points') or []]
    flat = [int(round(_num(v, 'faces'))) for v in raw.get('faces') or []]
    if len(points) < 4 or len(flat) < 4 or len(flat) % 4:
        raise ValueError('A SubD cage needs points and faces: four point numbers (from 0) for every quad, anticlockwise seen from outside')
    if min(flat) < 0 or max(flat) >= len(points):
        raise ValueError(f'faces names point {max(flat)}, but there are only {len(points)} points (numbered from 0)')
    pairs = [int(round(_num(v, 'creases'))) for v in raw.get('creases') or []]
    if len(pairs) % 2:
        raise ValueError('creases is a list of point-number pairs: an even number of values')
    levels = int(round(_num(raw.get('levels', 2), 'levels')))
    weights = [_num(v, 'weights') for v in raw.get('weights') or []]
    if weights and len(weights) != len(pairs) // 2:
        raise ValueError(f'weights gives {len(weights)} values for {len(pairs) // 2} creases: one (0 to 1) for each pair of crease points')
    if any(w < 0 or w > 1 for w in weights):
        raise ValueError('a crease weight is 0 (smooth) to 1 (sharp)')
    mirror = str(raw.get('mirror') or '').strip().upper()
    if mirror not in ('', 'YZ', 'XZ', 'XY'):
        raise ValueError('mirror is "", "YZ", "XZ" or "XY"')
    spec = {'op': 'p29_subd', 'points': points, 'quads': [flat[i:i + 4] for i in range(0, len(flat), 4)],
            'creases': [pairs[i:i + 2] for i in range(0, len(pairs), 2)], 'levels': levels, 'weights': weights, 'mirror': mirror}
    return native_solid(spec)


def make_subd(s):
    from mtstudio.kernel.geometry_subd import subd_shape
    return subd_shape(s['points'], [tuple(q) for q in s['quads']], [tuple(c) for c in s['creases']], s['levels'], s.get('weights') or None, s.get('mirror') or '')


KERNEL_OPS = {
    'subdSolid': ({'points': 'List<Point>', 'faces': 'List<Integer>', 'creases': 'List<Integer>', 'weights': 'List<Real>', 'levels': 'Integer', 'mirror': 'String'}, {'solid': 'Solid'},
                  {key: 'inputs.' + key for key in ('points', 'faces', 'creases', 'weights', 'levels', 'mirror')}, op_subd,
                  'SubD: a closed cage of quads smoothed into a solid (Catmull-Clark), with sharp crease edges'),
}

BUILDERS = {'p29_subd': make_subd}
