"""Sheet-metal features beyond the flange: jog, rip, vent, slot and tab.

All of them keep the sheet record, so they chain with flanges and hems and the flat pattern, DXF and bend table follow.
Rip, vent, slot and tab work in the plane of the base flange (its origin and normal are in the sheet record); the jog works on
any straight edge a flange does.
"""
from __future__ import annotations

import math

from mtstudio.kernel.geometry_extrusion import TOLERANCE
from mtstudio.kernel.geometry_sheet import _add, _bend_points, _box, _dot, _mul, _sub, _unit, edge_frame, flanges, sheet_of

SHAPES = ('slot', 'rect', 'round')
def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


MARGIN = 0.01   # of the thickness: cuts overshoot the sheet by this much so no coplanar faces remain


def _plane_axes(sheet, angle):
    """(u, v, n): the base plane's axes, turned about its normal by angle."""
    from mtstudio.kernel.sketch import plane_basis
    u, v, n = plane_basis(sheet['normal'])
    c, s = math.cos(angle), math.sin(angle)
    return _add(_mul(c, u), _mul(s, v)), _add(_mul(-s, u), _mul(c, v)), n


def _on_base(sheet, point, what):
    """The point's foot on the base's lower face, and how far above it the point is."""
    height = _dot(_sub(point, sheet['origin']), sheet['normal'])
    if -sheet['thickness'] * 0.5 - 1e-6 > height or height > 1.5 * sheet['thickness'] + 1e-6:
        raise ValueError(f'{what} works on the base flange: put the point on the base sheet, not on a flange or away from it')
    return _sub(point, _mul(height, sheet['normal']))


def _cutter(sheet, centre, length, width, shape, angle):
    """The tool specs of one slot, round hole or rectangle centred on a foot point: through the whole thickness."""
    t = sheet['thickness']
    u, v, n = _plane_axes(sheet, angle)
    start = _sub(centre, _mul(MARGIN * t, n))
    rise = _mul(t * (1 + 2 * MARGIN), n)
    if shape == 'round':
        return [{'op': 'cylinder', 'start': start, 'end': _add(start, rise), 'radius': width / 2}]
    if shape == 'rect':
        return [_box(_sub(start, _add(_mul(length / 2, u), _mul(width / 2, v))), _mul(width, v), _mul(length, u), rise)]
    straight = max(length - width, 0.0)
    tools = [_box(_sub(start, _add(_mul(straight / 2, u), _mul(width / 2, v))), _mul(width, v), _mul(straight, u), rise)]
    for sign in (-1.0, 1.0):
        end = _add(start, _mul(sign * straight / 2, u))
        tools.append({'op': 'cylinder', 'start': end, 'end': _add(end, rise), 'radius': width / 2})
    return tools


def _cut(solid, tools):
    from mtstudio.kernel.geometry_kernel import _carry, native_solid, spec_of
    spec = spec_of(solid)
    for tool in tools:
        spec = {'op': 'boolean', 'kind': 'difference', 'a': spec, 'b': tool}
    result = _carry(native_solid(spec), solid)
    result['sheet'] = solid['sheet']
    return result


def _shape(raw):
    shape = str(raw.get('shape') or 'slot').strip().lower()
    if shape not in SHAPES:
        raise ValueError(f"shape must be one of: {', '.join(SHAPES)}")
    return shape


def vent(raw, *, rows=None, columns=None):
    """A grid of slots, rectangles or round holes cut through the base flange, centred on `at`. Slots and rectangles run along
    the base plane's first axis turned by `angle`; pitchU spaces the columns along it and pitchV the rows across it."""
    from mtstudio.kernel.geometry_kernel import _num, _point
    solid = raw['sheet']
    sheet = sheet_of(solid)
    if sheet.get('flat'):
        raise ValueError('Vents are cut in the folded sheet, not its flat pattern')
    rows = int(rows if rows is not None else raw['rows'])
    columns = int(columns if columns is not None else raw['columns'])
    if not (1 <= rows <= 50 and 1 <= columns <= 50 and rows * columns <= 400):
        raise ValueError('A vent has 1 to 50 rows and columns, at most 400 openings')
    length = _num(raw['slotLength'], 'slotLength', positive=True)
    width = _num(raw['slotWidth'], 'slotWidth', positive=True)
    shape = _shape(raw)
    if shape == 'round':
        length = width
    angle = _num(raw.get('angle', 0.0), 'angle')
    pitch_u = _num(raw.get('pitchU', 0.0), 'pitchU', nonnegative=True)
    pitch_v = _num(raw.get('pitchV', 0.0), 'pitchV', nonnegative=True)
    if columns > 1 and pitch_u < length + TOLERANCE:
        raise ValueError(f'pitchU {pitch_u * 1000:g} mm must be more than the opening length {length * 1000:g} mm, or neighbours overlap')
    if rows > 1 and pitch_v < width + TOLERANCE:
        raise ValueError(f'pitchV {pitch_v * 1000:g} mm must be more than the opening width {width * 1000:g} mm, or neighbours overlap')
    centre = _on_base(sheet, list(_point(raw['at'], 'at')), 'A vent')
    u, v, _ = _plane_axes(sheet, angle)
    outline = [_on_base(sheet, list(_point(p, 'outline')), 'A vent outline') for p in raw.get('outline') or []]
    margin = _num(raw.get('margin') or 0.0, 'margin', nonnegative=True)
    if outline and len(outline) < 3:
        raise ValueError('A vent outline needs three or more points round the area to fill')
    flat = [(_dot(_sub(p, centre), u), _dot(_sub(p, centre), v)) for p in outline]
    if outline and raw.get('fill'):      # as many openings as the pitches fit across the outline's box
        if (pitch_u <= 0 and columns > 1) or (pitch_v <= 0 and rows > 1) or pitch_u <= 0 or pitch_v <= 0:
            raise ValueError('To fill an outline give both pitches')
        reach_u = max(abs(x) for x, _ in flat) * 2
        reach_v = max(abs(y) for _, y in flat) * 2
        columns, rows = int(reach_u / pitch_u) + 1, int(reach_v / pitch_v) + 1
        if rows * columns > 4000:
            raise ValueError(f'Filling the outline would make {rows * columns} openings: use bigger pitches')
    tools, count = [], 0
    for row in range(rows):
        for column in range(columns):
            du, dv = (column - (columns - 1) / 2) * pitch_u, (row - (rows - 1) / 2) * pitch_v
            if outline and not _opening_inside(flat, du, dv, length, width, shape, margin):
                continue
            spot = _add(centre, _mul(du, u), _mul(dv, v))
            tools += _cutter(sheet, spot, length, width, shape, angle)
            count += 1
    if not tools:
        raise ValueError('No opening fits inside the outline with that margin')
    if count > 400:
        raise ValueError(f'The vent would cut {count} openings: at most 400')
    result = _cut(solid, tools)
    if outline:
        result['properties'] = {**(result.get('properties') or {}), 'Vent openings': str(count)}
    return result


def _opening_inside(polygon, du, dv, length, width, shape, margin):
    """Whether an opening centred at (du, dv) of the vent's own axes lies inside a polygon (in those axes) with `margin` to spare."""
    def inside(x, y):
        hit = False
        for (x0, y0), (x1, y1) in zip(polygon, polygon[1:] + polygon[:1]):
            if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
                hit = not hit
        return hit

    def gap(x, y):
        best = math.inf
        for (x0, y0), (x1, y1) in zip(polygon, polygon[1:] + polygon[:1]):
            ex, ey = x1 - x0, y1 - y0
            t = max(0.0, min(1.0, ((x - x0) * ex + (y - y0) * ey) / ((ex * ex + ey * ey) or 1.0)))
            best = min(best, math.hypot(x - x0 - t * ex, y - y0 - t * ey))
        return best
    if shape == 'round' or shape == 'slot':      # the centre line of the opening, its half width to spare
        half = width / 2
        straight = 0.0 if shape == 'round' else max(length - width, 0.0) / 2
        ends = [(du - straight, dv), (du + straight, dv)]
        return all(inside(x, y) and gap(x, y) >= half + margin for x, y in ends)
    corners = [(du + sx * length / 2, dv + sy * width / 2) for sx in (-1, 1) for sy in (-1, 1)]
    return all(inside(x, y) and gap(x, y) >= margin - 1e-12 for x, y in corners)


def slot(raw):
    """One slot, rectangle or round hole through the base flange at `at`."""
    return vent(raw, rows=1, columns=1)


def rip(raw):
    """A slit through the base flange along a line, `width` wide: opens a corner or an edge so the part can unfold. The line is `path`, or each
    straight edge clicked (`at`: a pick on the edge, as SolidWorks' Rip takes the edges to rip), or both."""
    from mtstudio.kernel.geometry_kernel import _line, _num
    solid = raw['sheet']
    sheet = sheet_of(solid)
    width = _num(raw['width'], 'width', positive=True)
    t, n = sheet['thickness'], sheet['normal']
    lines = [(_line(raw['path'], 'path'), 'A rip')] if raw.get('path') else []
    lines += [(ends, f'The edge clicked ({number})') for number, ends in enumerate(_picked_edges(solid, raw.get('at')), 1)]
    if not lines:
        raise ValueError('A rip needs the edge to rip: click a straight edge on the base flange (at), or give a line (path)')
    tools = []
    for (start, end), what in lines:
        try:
            start, end = _on_base(sheet, list(start), what), _on_base(sheet, list(end), what)
        except ValueError:
            if what == 'A rip':
                raise
            tools.append(_flange_rip(sheet, list(start), list(end), width, what))      # audit SM-020: an edge of a flat flange is ripped through that flange
            continue
        along = _sub(end, start)
        if _dot(along, along) <= TOLERANCE ** 2:
            raise ValueError(f'{what} stands square to the base flange: a rip runs along a line on the base, so click an edge lying on the base'
                             if what != 'A rip' else 'A rip needs a line with two different ends')
        across = _unit(_cross(along, n), 'Rip')
        corner = _sub(_sub(start, _mul(width / 2, across)), _mul(MARGIN * t, n))
        tools.append(_box(corner, _mul(width, across), along, _mul(t * (1 + 2 * MARGIN), n)))
    return _cut(solid, tools)


def _flange_rip(sheet, start, end, width, what):
    """A rip along a clicked edge of a flat flange (audit SM-020, 2026-12-08: Rip cut the base only): a slit `width` wide centred on the edge, through
    that flange's thickness. The flange is the panel the edge's middle lies on; an edge on a bend is refused."""
    from mtstudio.kernel.geometry_sheet import _bend_points, _panel_of
    t = sheet['thickness']
    try:
        index = _panel_of(sheet, _mul(0.5, _add(start, end)))
    except ValueError:
        raise ValueError(f'{what} lies on a bend: a rip runs along an edge of the base or of a flat flange') from None
    if index < 0:
        raise ValueError(f'{what} stands square to the base flange: a rip runs along a line on the base, so click an edge lying on the base')
    bend = sheet['bends'][index]
    _, _, inner, _ = _bend_points(bend)
    a = bend['angle']
    normal = _add(_mul(-math.sin(a), bend['o']), _mul(math.cos(a), bend['n']))      # the flange's inside face looks this way; its material lies behind it
    onto = lambda p: _sub(p, _mul(_dot(_sub(p, inner), normal), normal))           # onto the inside face's plane
    start, end = onto(start), onto(end)
    along = _sub(end, start)
    if _dot(along, along) <= TOLERANCE ** 2:
        raise ValueError(f"{what} goes through the flange's thickness: click an edge that runs along the flange")
    across = _unit(_cross(along, normal), 'Rip')
    corner = _add(start, _mul(-width / 2, across), _mul(MARGIN * t, normal))
    return _box(corner, _mul(width, across), along, _mul(-t * (1 + 2 * MARGIN), normal))


def _picked_edges(solid, picks):
    """The two ends of the straight edge of the solid nearest each pick (a pick made on an edge carries the way the edge runs, which names
    one edge where several meet at a corner). Hands-on HS-13 (2026-12-08): Rip's edges are clicked, not given as a line."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_Line
    from mtstudio.kernel.geometry_kernel import _facing_of, _nearest_edges, _point, _unique_edges, shape_of
    picks = [picks] if isinstance(picks, dict) else list(picks or [])
    if not picks:
        return []
    shape = shape_of(solid)
    straight = [edge for edge in _unique_edges(shape) if BRepAdaptor_Curve(edge).GetType() == GeomAbs_Line]
    facing = _facing_of(picks)
    out = []
    for index, pick in enumerate(picks):
        point = list(_point(pick, 'at'))
        found = _nearest_edges(shape, straight, [point], [facing[index]] if facing else None)
        if len(found) != 1:
            where = ', '.join(f'{c * 1000:g}' for c in point)
            raise ValueError(f'The point ({where}) mm is at a corner where {len(found)} edges meet: click along the edge to rip, away from its ends')
        curve = BRepAdaptor_Curve(found[0])
        a, b = curve.Value(curve.FirstParameter()), curve.Value(curve.LastParameter())
        out.append(([a.X(), a.Y(), a.Z()], [b.X(), b.Y(), b.Z()]))
    return out


def tab(raw):
    """A rectangular tab standing out of the sheet edge nearest `at`, `width` wide and `length` long, centred where `at` falls along the edge.
    It lies in the sheet's own plane, so it is part of the flat pattern."""
    from mtstudio.kernel.geometry_kernel import _carry, _num, _point, native_solid, shape_of, spec_of
    solid = raw['sheet']
    sheet = sheet_of(solid)
    if sheet.get('flat'):
        raise ValueError('Tabs are added to the folded sheet, not its flat pattern')
    t = sheet['thickness']
    width, length = _num(raw['width'], 'width', positive=True), _num(raw['length'], 'length', positive=True)
    point = list(_point(raw['at'], 'at'))
    start, end, d, o, n = edge_frame(shape_of(solid), point, t)
    run = math.dist(start, end)
    along = min(max(_dot(_sub(point, start), d), width / 2), max(run - width / 2, width / 2))   # keep the tab on the edge
    if width > run + TOLERANCE:
        raise ValueError(f'The tab ({width * 1000:g} mm) is wider than the edge it stands on ({run * 1000:g} mm)')
    foot = _add(start, _mul(along, d))
    overlap = t   # the root goes into the sheet so the tab joins it
    corner = _sub(_sub(foot, _mul(width / 2, d)), _mul(overlap, o))
    piece = _box(corner, _mul(width, d), _mul(length + overlap, o), _mul(-t, n))
    spec = {'op': 'boolean', 'kind': 'union', 'a': spec_of(solid), 'b': piece}
    result = _carry(native_solid(spec), solid)
    from mtstudio.kernel.geometry_sheet import _panel_of
    from mtstudio.kernel.geometry_sheet_joined import with_tab
    result['sheet'] = with_tab(sheet, _panel_of(sheet, foot), piece)      # on a flange the tab is laid out with it (it was missing from the flat pattern)
    return result


def jog(raw):
    """A jog on the edge nearest each point: the sheet steps up by a flange of `height` and runs on flat for `length`, as two chained bends
    (the second turns the opposite way from the first). The step is about height + 2 x (bend radius + thickness)."""
    from mtstudio.kernel.geometry_kernel import _num, _point
    if raw.get('path') is not None and not raw.get('at'):      # audit SM-019 round 3: at a sketch line instead of an edge
        return jog_at_line(raw)
    solid = raw['sheet']
    sheet = sheet_of(solid)
    height, length = _num(raw['height'], 'height', positive=True), _num(raw['length'], 'length', positive=True)
    angle = _num(raw['angle'], 'angle') if raw.get('angle') is not None else math.radians(90.0)      # audit SM-019: a sloping jog, and where its first bend sits
    if not math.radians(1) - 1e-9 <= angle <= math.pi / 2 + 1e-9:
        raise ValueError('A jog bends 1 to 90 degrees each way')
    shared = {key: raw[key] for key in ('bendRadius', 'startInset', 'endInset', 'bendTable', 'kFactor') if key in raw}
    for point in raw.get('at') or []:
        before = len(sheet_of(solid)['bends'])
        solid = flanges({**shared, 'sheet': solid, 'at': [point], 'length': height, 'angle': angle, 'position': raw.get('position')}, what='Jog')
        first = sheet_of(solid)['bends'][before]
        points = _bend_points(first)   # centre, flange direction, inside end, outside end of the bend
        f, outer = points[1], points[3]
        free = _add(outer, _mul(first['length'], f), _mul(first['width'] / 2, first['d']))   # the middle of the flange's free edge on its outer face
        solid = flanges({**shared, 'sheet': solid, 'at': [{'coordinates': free}], 'length': length, 'angle': angle}, what='Jog')
    if not raw.get('at'):
        raise ValueError('A jog needs a point on each edge to step (at), or a sketch line across the sheet (path) and a point on the side that stays (hold)')
    return solid


def path_flange(raw):
    """A sheet made along a path: a strip `width` wide whose centre line follows the polyline `points`, with a bend of the sheet's inside radius at every
    corner. The points are the centre line's corners (they must lie in one plane); the strip extends from that plane along the normal the first turn
    makes (the right-hand side of the first corner), and its thickness lies in the plane. It is built as a base flange of the first segment and one
    chained edge flange per corner, so the flat pattern, DXF and bend table follow."""
    from mtstudio.kernel.geometry_extrusion import closed_polygon
    from mtstudio.kernel.geometry_kernel import _num, _point
    from mtstudio.kernel.geometry_sheet import base
    points = [list(_point(p, 'points')) for p in raw.get('points') or []]
    if len(points) < 3:
        raise ValueError('A path flange needs at least one bend: give 3 or more points')
    rule = str(raw.get('rule') or '').strip()
    if rule:      # a named sheet rule sets the thickness, the radius and the K-factor (and the material), as on a base flange
        from mtstudio.kernel.geometry_sheet import sheet_rules
        named = sheet_rules()
        if rule not in named:
            raise ValueError(f"No sheet rule called {rule!r}. Rules: {', '.join(named)}")
        _, thickness_mm, radius_mm, k_value = named[rule]
        raw = {**raw, 'thickness': thickness_mm / 1000, 'bendRadius': radius_mm / 1000, 'kFactor': k_value}
    t = _num(raw['thickness'], 'thickness', positive=True)
    r = _num(raw['bendRadius'], 'bendRadius', positive=True)
    k = _num(raw['kFactor'], 'kFactor', nonnegative=True)
    width = _num(raw['width'], 'width', positive=True)
    legs = []
    for a, b in zip(points, points[1:]):
        length = math.dist(a, b)
        if length <= TOLERANCE:
            raise ValueError('Two points of the path coincide')
        legs.append((_unit(_sub(b, a)), length))
    normal = None
    turns = []   # (angle, side) at each corner
    for (before, _), (after, _) in zip(legs, legs[1:]):
        across = _cross(before, after)
        sine = math.sqrt(_dot(across, across))
        angle = math.atan2(sine, _dot(before, after))
        if angle < math.radians(1):
            raise ValueError('A corner of the path is straight: leave out the point, or turn by at least 1 degree')
        if angle > math.radians(175):
            raise ValueError('A corner of the path folds back on itself: use a Hem, or turn by less than 175 degrees')
        if normal is None:
            normal = _unit(across)
        if abs(_dot(_unit(across), normal)) < 0.999:
            raise ValueError('The points of the path do not lie in one plane')
        turns.append((angle, 1.0 if _dot(across, normal) > 0 else -1.0))
    setback = [(r + t / 2) * math.tan(angle / 2) for angle, _ in turns]   # how far the centre line's corner is from where each bend starts
    flats = []
    for index, (_, length) in enumerate(legs):
        flat = length - (setback[index - 1] if index > 0 else 0.0) - (setback[index] if index < len(setback) else 0.0)
        if flat <= TOLERANCE:
            raise ValueError(f'Segment {index + 1} of the path ({length * 1000:g} mm) is too short for its bends (they need {(length - flat) * 1000:g} mm)')
        flats.append(flat)
    direction, thickness_axis = legs[0][0], _unit(_cross(normal, legs[0][0]))
    start = _sub(points[0], _mul(t / 2, thickness_axis))   # the centre line runs mid-thickness
    end = _add(start, _mul(flats[0], direction))
    corners = [start, end, _add(end, _mul(width, normal)), _add(start, _mul(width, normal))]
    solid = base({'profile': closed_polygon([{'coordinates': c} for c in corners]), 'plane': {'origin': start, 'normal': thickness_axis},
                  'thickness': t, 'bendRadius': r, 'kFactor': k, **({'rule': rule} if rule else {})})
    free = _add(points[0], _mul(flats[0], direction))   # the centre of the free end of the last panel, before the first bend
    for index, (angle, _) in enumerate(turns):
        towards = _unit(_sub(legs[index + 1][0], _mul(math.cos(angle), legs[index][0])))   # the face the next panel bends toward
        if index == 0:
            side = 1.0 if _dot(thickness_axis, towards) > 0 else -1.0
            pick = _add(_add(free, _mul(side * t / 2, thickness_axis)), _mul(width / 2, normal))
        else:
            last = sheet_of(solid)['bends'][-1]
            centre, f, inner, outer = _bend_points(last)
            a = last['angle']
            picked_normal = _add(_mul(-math.sin(a), last['o']), _mul(math.cos(a), last['n']))   # the normal of the face the last flange was picked on, after its bend
            edge = inner if _dot(picked_normal, towards) > 0 else outer
            pick = _add(_add(edge, _mul(last['length'], f)), _mul(last['width'] / 2, last['d']))
        solid = flanges({'sheet': solid, 'at': [{'coordinates': pick}], 'length': flats[index + 1], 'angle': angle, 'bendRadius': r}, what='Path flange')
    return solid


BEND_LINE_POSITIONS = ('start', 'centreline', 'end', 'mould line')


def _cut_at_line(raw, what, shift_for=None):
    """A plain base sheet cut along the line `path`: {'near': the side of `hold`, still a sheet; 'far_length': how far the other side reaches past
    the line; 'pick': where on the cut edge a flange turns up or down (by `direction`); ...}. The far side must be a rectangle (the line runs square
    across a rectangular sheet), so a flange or jog built on the cut edge, as long as the far side less its bends' allowances, keeps the blank as it
    was. shift_for(away, kept) may move the line in the flat first (a sketched bend's linePosition). Shared by Sketched bend and Jog at a line."""
    from mtstudio.kernel.geometry_kernel import _carry, _line, _point, native_solid, shape_of, spec_of
    from mtstudio.kernel.geometry_sheet import _vertex_points
    solid = raw['sheet']
    sheet = sheet_of(solid)
    if sheet['bends'] or sheet.get('forms') or sheet.get('flat'):
        raise ValueError(f'A {what.lower()} at a line works on a plain base sheet: make it before flanges, hems or forms')
    t, n = sheet['thickness'], sheet['normal']
    direction = str(raw.get('direction') or 'up').strip().lower()
    if direction not in ('up', 'down'):
        raise ValueError('direction must be up or down')
    start, end = _line(raw['path'], 'path')
    a, b = _on_base(sheet, list(start), f'A {what.lower()}'), _on_base(sheet, list(end), f'A {what.lower()}')
    e = _sub(b, a)
    if _dot(e, e) <= TOLERANCE ** 2:
        raise ValueError('A bend line needs two different ends')
    e = _unit(e)
    across = _unit(_cross(n, e))
    if raw.get('hold') is None:
        raise ValueError(f'A {what.lower()} at a line needs a point on the side that stays flat (hold)')
    kept = _dot(_sub(_on_base(sheet, list(_point(raw['hold'], 'hold')), f'A {what.lower()}'), a), across)
    tolerance = 1e-6 + 1e-3 * t
    if abs(kept) <= tolerance:
        raise ValueError('The point that stays flat (hold) lies on the bend line: put it on one side of it')
    away = _mul(-1.0 if kept > 0 else 1.0, across)   # from the line toward the side that bends
    if shift_for is not None:
        shift = shift_for(away, kept)
        a, b = _add(a, _mul(-shift, away)), _add(b, _mul(-shift, away))
    corners = _vertex_points(shape_of(solid))
    reach = [_dot(_sub(list(c), a), away) for c in corners]
    far_length, near_length = max(reach), -min(reach)
    if far_length <= tolerance or near_length <= tolerance:
        raise ValueError('The bend line must cross the sheet, with some of it on each side')
    far = [list(c) for c, r in zip(corners, reach) if r > tolerance]
    along = [_dot(_sub(c, a), e) for c in far]
    width = max(along) - min(along)
    far_spec = {'op': 'trim', 'solid': spec_of(solid), 'origin': a, 'normal': away, 'keep': 'above'}
    if abs(native_solid(far_spec)['volume'] - width * far_length * t) > 1e-3 * width * far_length * t + 1e-12:
        raise ValueError(f'A {what.lower()} needs the bent side to be a rectangle: the line must run square across a rectangular sheet '
                         '(or build it on an edge with Edge flange or Jog)')
    near = _carry(native_solid({'op': 'trim', 'solid': spec_of(solid), 'origin': a, 'normal': _mul(-1.0, away), 'keep': 'above'}), solid)
    near['sheet'] = sheet
    middle = _add(a, _mul((max(along) + min(along)) / 2, e))
    pick = _add(middle, _mul(t if direction == 'up' else 0.0, n))   # on the top face's edge to bend up, the bottom face's to bend down
    return {'near': near, 'far_length': far_length, 'pick': pick, 'sheet': sheet, 'tolerance': tolerance}


def fold(raw):
    """A sketched bend: the base flange is folded along a line. The part on the side of `hold` stays flat; the other side is bent up or down by `angle`
    with the bend starting at the line, as an edge flange on the cut edge. The far side must be a rectangle (the line crosses a rectangular sheet), and the
    flat length of the sheet is kept: the flange is as long as the far side less the bend's allowance, so the blank is the sheet you started with."""
    from mtstudio.kernel.geometry_kernel import _num
    sheet = sheet_of(raw['sheet'])
    if sheet['bends'] or sheet.get('forms') or sheet.get('flat'):
        raise ValueError('A sketched bend folds a plain base sheet: make it before flanges, hems or forms')
    t, k = sheet['thickness'], sheet['k']
    angle = _num(raw['angle'], 'angle')
    if not (math.radians(1) <= angle <= math.pi):
        raise ValueError('A bend angle is between 1 and 180 degrees')
    radius = _num(raw.get('bendRadius', 0.0), 'bendRadius', nonnegative=True) or sheet['radius']
    position = str(raw.get('linePosition') or 'start').strip().lower().replace('center', 'centre')
    if position not in BEND_LINE_POSITIONS:
        raise ValueError(f"linePosition must be one of: {', '.join(BEND_LINE_POSITIONS)}")
    zone = angle * (radius + k * t)

    def shift_for(away, kept):      # where the line lies in the flat: the middle of the bend zone, its far end, or the outer mould line (virtual sharp)
        if position == 'start':
            return 0.0
        if position == 'mould line' and angle > math.radians(179):
            raise ValueError('A bend of nearly 180 degrees has no mould line: put the line at the start, centreline or end of the bend')
        shift = {'centreline': zone / 2, 'end': zone, 'mould line': (radius + t) * math.tan(angle / 2)}[position]
        if shift >= abs(kept) - (1e-6 + 1e-3 * t):
            raise ValueError('With the line there, the bend would start past the point that stays flat (hold): move hold further away')
        return shift
    cut = _cut_at_line(raw, 'Sketched bend', shift_for)
    allowance = angle * (radius + k * t)
    length = cut['far_length'] - allowance
    if length <= cut['tolerance']:
        raise ValueError(f"The bent side ({cut['far_length'] * 1000:g} mm) is too short for a {math.degrees(angle):g} degree bend (its allowance is {allowance * 1000:g} mm)")
    return flanges({'sheet': cut['near'], 'at': [{'coordinates': cut['pick']}], 'length': length, 'angle': angle, 'bendRadius': radius}, what='Sketched bend')


def jog_at_line(raw):
    """A jog at a sketch line (design tools audit SM-019, round 3, 2026-12-09), as SolidWorks' Jog: the side of the line away from `hold` steps up
    (or down) and runs on flat, the first bend starting at the line. height is the flat between the two bends, as on an edge; the flat after them is
    what is left of that side, so the blank stays the sheet you started with (the line must run square across a rectangular base sheet)."""
    from mtstudio.kernel.geometry_kernel import _num
    from mtstudio.kernel.geometry_sheet import bend_allowance
    cut = _cut_at_line(raw, 'Jog', None)
    sheet = cut['sheet']
    angle = _num(raw['angle'], 'angle') if raw.get('angle') is not None else math.pi / 2
    height = _num(raw['height'], 'height', positive=True)
    radius = _num(raw.get('bendRadius') or 0.0, 'bendRadius', nonnegative=True) or sheet['radius']
    own_k = _num(raw['kFactor'], 'kFactor', nonnegative=True) if raw.get('kFactor') is not None else None
    table = str(raw.get('bendTable') or '').strip() or (sheet.get('table') if own_k is None else None)
    bend = {'angle': angle, 'radius': radius, 'thickness': sheet['thickness'], 'k': sheet['k'] if own_k is None else own_k,
            'allow90': sheet.get('allow90') if own_k is None else None, 'table': table}
    length = cut['far_length'] - 2 * bend_allowance(bend) - height
    if length <= cut['tolerance']:
        raise ValueError(f"The side that steps ({cut['far_length'] * 1000:g} mm) is too short for a jog {height * 1000:g} mm high: it needs more than "
                         f"{(height + 2 * bend_allowance(bend)) * 1000:g} mm")
    shared = {key: raw[key] for key in ('bendRadius', 'bendTable', 'kFactor', 'angle') if raw.get(key) is not None}
    return jog({**shared, 'sheet': cut['near'], 'at': [{'coordinates': cut['pick']}], 'height': height, 'length': length})


def convert(raw):
    """Convert a flat plate (a profile extruded by one thickness: two equal, parallel, opposite flat faces and nothing else between them) into a
    sheet-metal part with the given rules, so flanges, vents, tabs and the flat pattern work on it."""
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from mtstudio.kernel.geometry_kernel import _carry, _face_normal, _num, _unique_faces, shape_of
    solid = raw['solid']
    if solid.get('sheet'):
        raise ValueError('This solid is already a sheet-metal part')
    radius, k = _num(raw['bendRadius'], 'bendRadius', positive=True), _num(raw['kFactor'], 'kFactor', nonnegative=True)
    if k > 1:
        raise ValueError('kFactor is the neutral line position as a fraction of the thickness: 0 to 1')
    planar = []
    for face in _unique_faces(shape_of(solid)):
        normal = _face_normal(face)
        if normal is None:
            continue
        props = GProp_GProps()
        BRepGProp.SurfaceProperties_s(face, props)
        centre = props.CentreOfMass()
        planar.append({'normal': list(normal), 'area': props.Mass(), 'centre': [centre.X(), centre.Y(), centre.Z()]})
    problem = ('Convert to sheet metal takes a flat plate: a profile extruded by the sheet thickness. This solid is not one; '
               'build bent parts with Base flange and Edge flange')
    if not planar:
        raise ValueError(problem)
    top = max(planar, key=lambda face: face['area'])
    partner = [face for face in planar if _dot(face['normal'], top['normal']) < -0.9999 and abs(face['area'] - top['area']) <= 1e-3 * top['area']]
    if not partner:
        raise ValueError(problem)
    bottom = partner[0]
    if max(top['normal'], key=abs) < 0:   # the sheet's normal points up (or toward +x or +y), not down
        top, bottom = bottom, top
    thickness = _dot(_sub(top['centre'], bottom['centre']), top['normal'])
    if thickness <= TOLERANCE or abs(solid['volume'] - top['area'] * thickness) > 5e-3 * solid['volume']:
        raise ValueError(problem)
    if thickness > 0.1 * math.sqrt(top['area']):
        raise ValueError(f"This plate is {thickness * 1000:g} mm thick against faces of {top['area'] * 1e6:g} mm2: too thick to be sheet metal")
    result = _carry(dict(solid), solid)      # a copy: the solid it was given (another module's output) stays a plain solid
    result['sheet'] = {'thickness': thickness, 'radius': radius, 'k': k, 'origin': bottom['centre'], 'normal': top['normal'], 'bends': []}
    return result
