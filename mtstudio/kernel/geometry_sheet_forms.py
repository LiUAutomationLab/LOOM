"""Sheet-metal forming tools: dimple, bead and louver, pressed out of the base flange.

Each form changes the folded sheet (a raised cone, a raised half-round ridge, a lifted tab) and records what puts the sheet back for the
flat pattern: the blank is the sheet as it was cut, the form is made afterwards. A louver's blank keeps a U-shaped slit round its tab.
Forms work in the base plane (like vent and slot) and press the material toward the side the base flange's normal points to.
"""
from __future__ import annotations

import math

from mtstudio.kernel.geometry_extrusion import TOLERANCE
from mtstudio.kernel.geometry_sheet import _add, _box, _dot, _mul, _sub, sheet_of
from mtstudio.kernel.geometry_sheet_features import MARGIN, _cross, _on_base, _plane_axes


def _apply(solid, sheet, adds, cuts, fill, cut_first=False):
    """The sheet with `adds` joined and `cuts` taken out (cuts first for an opening the added piece then stands in, last for a hollow inside what
    was added), and the form recorded with what restores the blank."""
    from mtstudio.kernel.geometry_kernel import _carry, native_solid, spec_of
    spec = spec_of(solid)
    steps = [('difference', tool) for tool in cuts] + [('union', piece) for piece in adds]
    for kind, tool in (steps if cut_first else steps[len(cuts):] + steps[:len(cuts)]):
        spec = {'op': 'boolean', 'kind': kind, 'a': spec, 'b': tool}
    result = _carry(native_solid(spec), solid)
    result['sheet'] = {**sheet, 'forms': [*(sheet.get('forms') or []), {'fill': fill}]}
    return result


def _base(raw, what):
    from mtstudio.kernel.geometry_kernel import _num
    solid = raw['sheet']
    sheet = sheet_of(solid)
    if sheet.get('flat'):
        raise ValueError(f'{what} is pressed into the folded sheet, not its flat pattern')
    return solid, sheet, _num


def dimple(raw):
    """A conical dimple pressed out of the base flange: a cup `height` high, `diameter` across where it leaves the sheet and `topDiameter` across
    at the top, with the sheet's own wall. The blank has no hole where it was."""
    from mtstudio.kernel.geometry_kernel import _point
    solid, sheet, _num = _base(raw, 'A dimple')
    t, n = sheet['thickness'], sheet['normal']
    diameter, height = _num(raw['diameter'], 'diameter', positive=True), _num(raw['height'], 'height', positive=True)
    top = _num(raw.get('topDiameter', 0.0), 'topDiameter', nonnegative=True) or diameter * 0.4
    if top >= diameter:
        raise ValueError('The top of a dimple must be narrower than its foot (topDiameter < diameter)')
    if height <= t:
        raise ValueError(f'A dimple must stand higher than the sheet is thick ({t * 1000:g} mm): height {height * 1000:g} mm')
    foot = _on_base(sheet, list(_point(raw['at'], 'at')), 'A dimple')
    bottom, upper = foot, _add(foot, _mul(t, n))
    outer = {'op': 'cone', 'start': upper, 'end': _add(upper, _mul(height, n)), 'r1': diameter / 2, 'r2': top / 2}
    inner = {'op': 'cone', 'start': _sub(bottom, _mul(MARGIN * t, n)), 'end': _add(upper, _mul(height - t, n)), 'r1': diameter / 2, 'r2': top / 2}
    fill = {'op': 'cylinder', 'start': bottom, 'end': upper, 'radius': diameter / 2 + t}
    return _apply(solid, sheet, [outer], [inner], [fill])


def bead(raw):
    """A half-round bead along a line in the base flange: a ridge `height` high and of round section, with the sheet's own wall. The blank is flat."""
    from mtstudio.kernel.geometry_kernel import _line
    solid, sheet, _num = _base(raw, 'A bead')
    t, n = sheet['thickness'], sheet['normal']
    start, end = _line(raw['path'], 'path')
    height, radius = _num(raw['height'], 'height', positive=True), _num(raw['radius'], 'radius', positive=True)
    if height > radius + TOLERANCE:
        raise ValueError(f'A half-round bead is at most as high as its radius: height {height * 1000:g} mm over radius {radius * 1000:g} mm')
    if radius <= t:
        raise ValueError(f'The bead radius must be more than the sheet thickness ({t * 1000:g} mm)')
    a, b = _on_base(sheet, list(start), 'A bead'), _on_base(sheet, list(end), 'A bead')
    along = _sub(b, a)
    if _dot(along, along) <= TOLERANCE ** 2:
        raise ValueError('A bead needs a line with two different ends')
    upper = _add(a, _mul(t, n))
    lift = height - radius   # the axis sits this far above the top face (below it when the ridge is lower than its radius)
    axis_a, axis_b = _add(upper, _mul(lift, n)), _add(_add(b, _mul(t, n)), _mul(lift, n))
    side = _cross(along, n)
    norm = math.sqrt(_dot(side, side))
    side = [c / norm for c in side]
    window = _box(_sub(a, _mul(radius + t, side)), _mul(2 * (radius + t), side), along, _mul(height + t, n))   # from the bottom face up: the ridge does not go below the sheet
    outer = {'op': 'boolean', 'kind': 'intersection', 'a': {'op': 'cylinder', 'start': axis_a, 'end': axis_b, 'radius': radius}, 'b': window}
    inner = {'op': 'cylinder', 'start': axis_a, 'end': axis_b, 'radius': radius - t}
    fill = _box(_sub(a, _mul(radius + t, side)), _mul(2 * (radius + t), side), along, _mul(t, n))   # exactly the slab: the blank is the sheet
    return _apply(solid, sheet, [outer], [inner], [fill])


def louver(raw):
    """A louver: an opening `length` long and `width` wide through the base flange, with a tab hinged along one long side and lifted by `angle`.
    The tab is as wide as the opening, so it just covers it when flat. The blank has a U-shaped slit round the tab (three cut sides, the hinge side uncut)."""
    from mtstudio.kernel.geometry_kernel import _point
    solid, sheet, _num = _base(raw, 'A louver')
    t, n = sheet['thickness'], sheet['normal']
    length, width = _num(raw['length'], 'length', positive=True), _num(raw['width'], 'width', positive=True)
    angle = _num(raw['angle'], 'angle')
    gap = _num(raw.get('slit', 0.0), 'slit', nonnegative=True) or max(0.3 * t, 0.0003)
    if not (math.radians(5) <= angle <= math.radians(60)):
        raise ValueError('A louver is lifted between 5 and 60 degrees')
    if width <= 3 * gap or length <= 3 * gap:
        raise ValueError('The louver is too small for its slit')
    centre = _on_base(sheet, list(_point(raw['at'], 'at')), 'A louver')
    turn = _num(raw.get('rotation', 0.0), 'rotation')
    u, v, _ = _plane_axes(sheet, turn)
    rise = _mul(t * (1 + 2 * MARGIN), n)
    low = _sub(centre, _mul(MARGIN * t, n))
    opening = _box(_sub(low, _add(_mul(length / 2, u), _mul(width / 2, v))), _mul(width, v), _mul(length, u), rise)
    hinge = _add(_sub(centre, _mul(width / 2, v)), _mul(t, n))   # the line along u on the top face, at the near long side
    overlap = 0.2 * t
    tab_corner = _sub(_sub(_add(hinge, _mul(-length / 2, u)), _mul(overlap, v)), _mul(t, n))
    tab = {'op': 'transform', 'kind': 'rotate', 'axis_start': hinge, 'axis_end': _add(hinge, u), 'angle': angle,
           'base': _box(tab_corner, _mul(length, u), _mul(width + overlap, v), _mul(t, n))}
    # the blank: the tab lies in the opening with a slit round three sides
    flat_corner = _sub(centre, _add(_mul(length / 2 - gap, u), _mul(width / 2 + overlap, v)))
    fill = _box(flat_corner, _mul(2 * (length / 2 - gap), u), _mul(width + overlap - gap, v), _mul(t, n))   # exactly the slab
    return _apply(solid, sheet, [tab], [opening], [fill], cut_first=True)
