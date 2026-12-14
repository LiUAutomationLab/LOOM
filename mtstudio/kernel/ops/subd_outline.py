"""SubD from an outline (Geometry.Solids.SubDFromOutline): a flat closed outline made thick and smoothed into a SubD solid, the way the
Form workspaces of other CAD programs start an organic shape from a sketch (a horse's head from its side view, a handle from its outline).
The kernel makes the quad cage (geometry_subd.outline_cage), so whoever models gives only the outline, the thickness and whether the rim
stays sharp: no point numbering."""
from __future__ import annotations


def op_subd_outline(raw):
    from mtstudio.kernel.geometry_kernel import _num, _point, native_solid
    points = [list(_point(p, 'points')) for p in raw.get('points') or []]
    if len(points) < 3:
        raise ValueError('SubD from outline needs the outline: three or more points in order on one plane')
    normal = [_num(raw.get(k, d), k) for k, d in (('nx', 0.0), ('ny', 1.0), ('nz', 0.0))]
    if not any(normal):
        raise ValueError('The outline plane needs a normal: nx, ny and nz are all 0')
    spec = {'op': 'p38_subd_outline', 'points': points, 'normal': normal, 'thickness': _num(raw.get('thickness'), 'thickness', positive=True),
            'layers': int(round(_num(raw.get('layers') or 2, 'layers', positive=True))), 'levels': int(round(_num(raw.get('levels', 2), 'levels'))),
            'sharpRim': bool(raw.get('sharpRim'))}
    return native_solid(spec)


def make_subd_outline(s):
    from mtstudio.kernel.geometry_subd import outline_cage, subd_shape
    cage, quads, rim = outline_cage(s['points'], s['normal'], s['thickness'], s['layers'])
    return subd_shape(cage, quads, rim if s['sharpRim'] else (), s['levels'])


KERNEL_OPS = {
    'subdFromOutline': ({'points': 'List<Point>', 'nx': 'Real', 'ny': 'Real', 'nz': 'Real', 'thickness': 'Length', 'layers': 'Integer',
                         'levels': 'Integer', 'sharpRim': 'Boolean'}, {'solid': 'Solid'},
                        {key: 'inputs.' + key for key in ('points', 'nx', 'ny', 'nz', 'thickness', 'layers', 'levels', 'sharpRim')}, op_subd_outline,
                        'SubD from a flat outline made thick: the kernel makes the quad cage, and the shape is smoothed like any SubD solid'),
}

BUILDERS = {'p38_subd_outline': make_subd_outline}
