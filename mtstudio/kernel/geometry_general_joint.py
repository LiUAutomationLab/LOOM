"""General joint (gap audit 2026-12-13, AS-063): one joint with a tick for each of the six ways a part can be free, as the bushing or 6-way joints of
other CAD programs. A ball that also slides on an axis is three turns and one slide; a gimbal is three turns."""
from __future__ import annotations

import math

SLIDES = (('freeX', 'offsetX', 0), ('freeY', 'offsetY', 1), ('freeZ', 'offsetZ', 2))
TURNS = (('turnX', 'angleX', 0), ('turnY', 'angleY', 1), ('turnZ', 'angleZ', 2))


def general_joint(raw):
    """The part's frame onto the parent's (Z is the axis), then the turns about the parent's X, the once turned Y and the twice turned Z, then the slides
    along the parent's X, Y and Z. A way that is not ticked is locked, and a value on it is refused."""
    from mtstudio.kernel.geometry_kernel import _num
    from mtstudio.kernel.geometry_mechanism import _add, _frames, _mate_trsf, _mul, _plane_axes, _rotation, _then, _translation, moved
    from_origin, from_axis, to_origin, to_axis = _frames(raw)
    axes = (*_plane_axes(to_axis), list(to_axis))
    values = {}
    for rows, stop, unit, scale, word in ((SLIDES, 'slideMax', 'mm', 1000.0, 'slide'), (TURNS, 'turnMax', 'deg', 180 / math.pi, 'turn')):
        most = abs(_num(raw.get(stop, 0.0), stop))
        for tick, port, k in rows:
            value = _num(raw.get(port, 0.0), port)
            where = ('along ' if word == 'slide' else 'about ') + 'XYZ'[k]
            if abs(value) > 1e-12 and not raw.get(tick):
                raise ValueError(f'This joint does not {word} {where}: set {tick} to true, or {port} to 0')
            if most > 1e-12 and abs(value) > most + 1e-9:
                raise ValueError(f'The {word} {where} is {value * scale:.4g} {unit}, past the stop of {most * scale:.4g} {unit} ({stop})')
            values[port] = value
    shift = [0.0, 0.0, 0.0]
    for _, port, k in SLIDES:
        shift = _add(shift, _mul(axes[k], values[port]))
    return moved(raw['solid'], _then(_mate_trsf(from_origin, from_axis, to_origin, to_axis), _rotation(to_origin, axes[2], values['angleZ']),
                                     _rotation(to_origin, axes[1], values['angleY']), _rotation(to_origin, axes[0], values['angleX']), _translation(shift)))
