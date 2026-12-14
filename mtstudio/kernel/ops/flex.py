"""Flex (deform) a whole solid: bend, twist, taper or stretch about an axis line (as SolidWorks Flex, Fusion and CATIA do). For any solid; the
geometry is in mtstudio.kernel.geometry_deform. docs/implementation-notes/APP_GAPS_FROM_BIKE_WORK_2026-11-29.md, "What the app needs", 2.

The axis line sets the zone: it runs from the line's start point to its end point, along its direction. Before the start the solid is left as
it is; past the end it is carried on rigidly, as the end of the zone left it (the trim planes of SolidWorks Flex).
"""
from __future__ import annotations

import math

MODES = ('bend', 'twist', 'taper', 'stretch')


def op_flex(raw):
    from mtstudio.kernel.geometry_kernel import _carry, _line, _num, native_solid, spec_of
    mode = str(raw.get('mode') or 'bend').strip().lower()
    if mode not in MODES:
        raise ValueError(f"Flex mode must be one of: {', '.join(MODES)}")
    start, end = _line(raw['axis'], 'axis')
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


KERNEL_OPS = {
    'flexSolid': ({'solid': 'Solid', 'mode': 'String', 'axis': 'Line', 'angle': 'Angle', 'factor': 'Real', 'nx': 'Real', 'ny': 'Real', 'nz': 'Real'},
                  {'solid': 'Solid'}, {key: 'inputs.' + key for key in ('solid', 'mode', 'axis', 'angle', 'factor', 'nx', 'ny', 'nz')}, op_flex,
                  'Flex: bends, twists, tapers or stretches a whole solid along an axis line (the zone is the line from its start to its end)'),
}

BUILDERS = {'p26_flex': make_flex}
