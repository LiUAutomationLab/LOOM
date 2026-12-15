"""The shapes of a groove weld and the cuts it needs in its plates (audit TR-035, TR-036 and TR-037, 2026-12-13).

Shapes: V (both plates bevelled, angle between them), bevel (one plate), U and J (rounded at the root, radius `rootRadius`). angle is the whole opening of a V or U
and of the one bevelled side of a bevel or J. A bevel or J cuts the plate that was clicked; the other keeps its square edge.

cut takes the groove out of both plates (and the hole or slot of a plug weld out of the top plate), so weld and plates share no volume and the plates have the
mass of the prepared parts.
"""
from __future__ import annotations

import math

SHAPES = ('V', 'bevel', 'U', 'J')


def side_profile(shape, depth, angle, gap, radius, prepared):
    """One half of the section as segments [(from, to)] or [(from, middle, to)] of (out from the middle of the gap, up from the root), root first."""
    if not prepared or shape in ('V', 'bevel'):
        lean = angle / 2 if shape == 'V' else angle
        return [((gap / 2, 0.0), (gap / 2 + (depth * math.tan(lean) if prepared else 0.0), depth))]
    lean = angle / 2 if shape == 'U' else angle
    if radius <= 0:
        raise ValueError(f'A {shape} groove is round at the root: give rootRadius')
    if radius * (1 - math.sin(lean)) >= depth:
        raise ValueError(f'A root radius of {1000 * radius:g} mm does not fit a groove {1000 * depth:g} mm deep')
    on_arc = lambda turn: (gap / 2 + radius * math.sin(turn), radius * (1 - math.cos(turn)))
    foot, middle, top = (on_arc((math.pi / 2 - lean) * k / 2) for k in range(3))
    return [(foot, middle, top), (top, (top[0] + (depth - top[1]) * math.tan(lean), depth))]


def section(shape, depth, angle, gap, radius, cap, clicked):
    """The whole section, closed, as segments of (across, up from the root); `clicked` is +1 or -1, the side of the plate that was clicked."""
    if shape not in SHAPES:
        raise ValueError(f'shape is one of {", ".join(SHAPES)} (got {shape})')
    both = shape in ('V', 'U')
    right = side_profile(shape, depth, angle, gap, radius, both or clicked > 0)
    left = [tuple((-out, up) for out, up in reversed(piece)) for piece in reversed(side_profile(shape, depth, angle, gap, radius, both or clicked < 0))]
    rim, far = right[-1][-1], left[0][0]
    top = [(rim, (0.0, depth + cap)), ((0.0, depth + cap), far)] if cap > 0 else [(rim, far)]
    return [piece for piece in (*right, *top, *left, (left[-1][-1], right[0][0])) if math.dist(piece[0], piece[-1]) > 1e-9]


def cut_by(solid, weld, what):
    """The plate without the room of the weld, with its properties and sheet record kept."""
    from mtstudio.kernel.geometry_kernel import _carry, native_solid, shape_of, spec_of
    from mtstudio.kernel.geometry_surface_quality import faces
    before = solid.get('volume')
    result = _carry(native_solid({'op': 'boolean', 'kind': 'difference', 'a': spec_of(solid), 'b': spec_of(weld)}), solid)
    if before and before - result['volume'] < 1e-12 or not list(faces(shape_of(result))):
        result['warnings'] = [*(result.get('warnings') or []), f'{what} does not touch this plate, so nothing was cut from it']
    return result


def groove_wrap(impl):
    def run(raw):
        weld, cut, other = impl(raw), raw.get('cut') is True, raw.get('other')
        if not cut:
            return {'solid': weld, 'plate': raw['solid'], 'otherPlate': raw['solid'] if other is None else other}      # an output is always a solid: with no second plate it is the first
        if other is None:
            raise ValueError('Click the second plate too (other): the groove is cut in both. Or turn cut off')
        return {'solid': weld, 'plate': cut_by(raw['solid'], weld, 'The groove'), 'otherPlate': cut_by(other, weld, 'The groove')}
    return run


def plug_wrap(impl):
    def run(raw):
        weld = impl(raw)
        return {'solid': weld, 'plate': cut_by(raw['solid'], weld, 'The plug') if raw.get('cut') is True else raw['solid']}
    return run
