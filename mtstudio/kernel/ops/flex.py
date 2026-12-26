"""Flex (deform) a whole solid: bend, twist, taper or stretch about an axis line (as SolidWorks Flex, Fusion and CATIA do). For any solid; the
geometry is in mtstudio.kernel.geometry_deform. docs/implementation-notes/APP_GAPS_FROM_BIKE_WORK_2026-11-29.md, "What the app needs", 2.

The axis line sets the zone: it runs from the line's start point to its end point, along its direction. Before the start the solid is left as
it is; past the end it is carried on rigidly, as the end of the zone left it (the trim planes of SolidWorks Flex).

Two more modes need no zone: push moves the skin out (or in) round the places `at`, fading to nothing at `reach`; along lays the body, drawn
straight along the axis line, along the curve `path` instead (what lay a distance along the line lies that far along the curve).
"""
from __future__ import annotations

import math

MODES = ('bend', 'twist', 'taper', 'stretch', 'push', 'along')


def op_flex(raw):
    from mtstudio.kernel.geometry_kernel import _carry, _line, _num, native_solid, spec_of
    mode = str(raw.get('mode') or 'bend').strip().lower()
    if mode not in MODES:
        raise ValueError(f"Flex mode must be one of: {', '.join(MODES)}")
    if mode == 'push':
        return _carry(_push(raw), raw['solid'])
    if raw.get('axis') is None:
        raise ValueError(f'Flex {mode} needs the axis line')
    start, end = _line(raw['axis'], 'axis')
    if mode == 'along':
        from mtstudio.kernel.geometry_surface_recipes import curve_recipe
        if raw.get('path') is None:
            raise ValueError('Flex along needs the curve to lay the body along (path)')
        return _carry(native_solid({'op': 'flex_along', 'solid': spec_of(raw['solid']), 'path': curve_recipe(raw['path'], 'path'),
                                    'start': list(start), 'way': [b - a for a, b in zip(start, end)]}), raw['solid'])
    angle = _num(raw.get('angle', 0.0), 'angle')
    factor = _num(raw.get('factor', 1.0), 'factor')
    if mode in ('bend', 'twist') and abs(angle) < 1e-9:
        raise ValueError(f'Flex {mode} needs an angle')
    if mode in ('taper', 'stretch') and factor <= 0:
        raise ValueError(f'Flex {mode} needs a factor above 0')
    if mode == 'bend' and abs(angle) > 2 * math.pi:
        raise ValueError('Flex bend angle is at most one full turn (360 deg)')
    toward = [_num(raw.get(key, default), key) for key, default in (('nx', 0.0), ('ny', 0.0), ('nz', 1.0))]
    spec = {'op': 'p26_flex', 'solid': spec_of(raw['solid']), 'mode': mode, 'start': list(start), 'end': list(end),
            'angle': angle if mode in ('bend', 'twist') else 0.0, 'factor': factor if mode in ('taper', 'stretch') else 1.0,
            'toward': toward if mode == 'bend' else None}
    return _carry(native_solid(spec), raw['solid'])


def make_flex(s):
    import numpy as np
    from mtstudio.kernel.geometry_deform import flex_shape
    from mtstudio.kernel.geometry_kernel import build_shape
    start, end = np.asarray(s['start'], float), np.asarray(s['end'], float)
    axis = end - start
    length = float(np.linalg.norm(axis))
    toward = s.get('toward')
    if toward is not None:      # a toward along the axis: bend toward any direction square to it
        unit = axis / length
        rest = np.asarray(toward, float) - unit * np.dot(toward, unit)
        if np.linalg.norm(rest) < 1e-9:
            toward = None
    return flex_shape(build_shape(s['solid']), s['mode'], start, axis, 0.0, length, angle=s['angle'], factor=s['factor'], toward=toward)


def _push(raw):
    from mtstudio.kernel.geometry_kernel import _num, _point, native_solid, spec_of
    places = [list(_point(p, 'at')) for p in raw.get('at') or []]
    if not places:
        raise ValueError('Flex push needs the places on the skin to push (at)')
    reach = _num(raw.get('reach') or 0.03, 'reach', positive=True)
    distance = _num(raw.get('distance') or 0, 'distance')
    if abs(distance) < 1e-9:
        raise ValueError('Flex push needs how far (distance; negative pushes in)')
    if abs(distance) > reach:
        raise ValueError('Push it less than the reach, or the skin folds over')
    return native_solid({'op': 'flex_push', 'solid': spec_of(raw['solid']), 'at': places, 'distance': distance, 'reach': reach})


def _checked(solid, size):
    """A pushed or laid-along body that folded or turned inside out is refused, not handed on."""
    from OCP.BRepCheck import BRepCheck_Analyzer
    from mtstudio.kernel.geometry_bodies import _volume
    if not BRepCheck_Analyzer(solid).IsValid():
        raise ValueError(f'The body folds into itself: {size}')
    if _volume(solid) <= 0:
        raise ValueError(f'The body turned inside out: {size}')
    return solid


def make_push(s):
    from mtstudio.kernel.geometry_curve_shape import _Walker
    from mtstudio.kernel.geometry_deform import deform_shape, soft_push
    from mtstudio.kernel.geometry_kernel import build_shape
    body = build_shape(s['solid'])
    walker = _Walker(body)
    fields = []
    for place in s['at']:
        spot, normal = walker.nearest(place)[:2]
        fields.append(soft_push(spot, normal * s['distance'], s['reach']))

    def field(p):
        return p + sum(one(p) - p for one in fields)
    spans = int(min(64, max(16, 16 * _size(body) / s['reach'])))      # enough spans inside the reach for the control points to follow the bump
    return _checked(deform_shape(body, field, spans), 'push it less, or over a longer reach')


def _size(shape):
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    box = Bnd_Box()
    BRepBndLib.Add_s(shape, box)
    low, high = box.CornerMin(), box.CornerMax()
    return max(high.X() - low.X(), high.Y() - low.Y(), high.Z() - low.Z())


def make_along(s):
    from mtstudio.kernel.geometry_deform import along_path, deform_shape
    from mtstudio.kernel.geometry_kernel import build_shape
    return _checked(deform_shape(build_shape(s['solid']), along_path(s['path'], s['start'], s['way']), 32), 'use a gentler curve or a thinner body')


INPUTS = {'solid': 'Solid', 'mode': 'String', 'axis': 'Line', 'angle': 'Angle', 'factor': 'Real', 'nx': 'Real', 'ny': 'Real', 'nz': 'Real',
          'at': 'List<Point>', 'distance': 'Length', 'reach': 'Length', 'path': 'Curve'}
KERNEL_OPS = {
    'flexSolid': (INPUTS, {'solid': 'Solid'}, {key: 'inputs.' + key for key in INPUTS}, op_flex,
                  'Flex: bends, twists, tapers or stretches a whole solid along an axis line, pushes its skin out round places, or lays it along a curve'),
}

BUILDERS = {'p26_flex': make_flex, 'flex_push': make_push, 'flex_along': make_along}
