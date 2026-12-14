"""Sheet-metal options of work package P15 (SolidCraft's Unfold, Refold, Convert, Path flange, Contour flange and DXF options).

Unfold with picked bends (Sheet > Flat > Unfold, bends)
    Only the bends picked are laid flat; the others stay bent and move, as they are, with the panel they hang on (geometry_sheet.flat_layout
    kept). fixed names the panel that stays where it is: the whole flat is moved so that panel is back where it lies on the folded part.
    Both are remembered, so Refold folds back exactly, and cuts made meanwhile follow (on a bent bend they are cut as they are).

Refold with picked bends
    The sheet is refolded whole (every cut carried back), then the bends not picked are unfolded again: they stay flat.

Path flange and contour flange from a sheet edge
    A run of chained edge flanges off an edge of an existing sheet whose centre line follows a path of corner points (Path flange: sheet and
    at given) or a sketch polyline (Contour flange), each corner a bend of the sheet's radius.
"""
from __future__ import annotations

import math

from mtstudio.kernel.geometry_extrusion import TOLERANCE
from mtstudio.kernel.geometry_sheet import IDENTITY, _add, _bend_points, _dot, _mul, _sub, _unit, bend_allowance, flat_layout, sheet_of


# ---------------------------------------------------------------- matrices
def compose(a, b):
    """The 3 x 4 rigid matrix of b then a."""
    return [[sum(a[r][k] * b[k][c] for k in range(3)) + (a[r][3] if c == 3 else 0.0) for c in range(4)] for r in range(3)]


def inverse(matrix):
    from mtstudio.kernel.ops.sheet_convert import _inverse
    return _inverse(matrix)


def _matrices(sheet, kept):
    """The matrix that lays each panel flat (folded to flat), base first: {-1: identity, bend index: its panel's matrix}."""
    out = {-1: IDENTITY}
    for item in flat_layout(sheet, kept):
        out[item['index']] = item['matrix']
    return out


# ---------------------------------------------------------------- picking bends and panels
def _points(raw, key):
    from mtstudio.kernel.geometry_kernel import _point
    given = raw.get(key) or []
    given = [given] if isinstance(given, dict) else given
    return [list(_point(p, key)) for p in given]


def bend_nearest_folded(sheet, point):
    """The index of the bend whose material (on the folded part) lies nearest a point."""
    best = None
    for index, bend in enumerate(sheet['bends']):
        C, _, _, _ = _bend_points(bend)
        r, t, a = bend['radius'], bend['thickness'], bend['angle']
        along = min(max(_dot(_sub(point, C), bend['d']), 0.0), bend['width'])
        for k in range(17):
            phi = a * k / 16
            q = _add(C, _mul(along, bend['d']), _mul(r + t / 2, _add(_mul(math.sin(phi), bend['o']), _mul(-math.cos(phi), bend['n']))))
            gap = math.dist(q, point)
            if best is None or gap < best[0]:
                best = (gap, index)
    if best is None:
        raise ValueError('This sheet has no bends')
    return best[1]


def bend_nearest_flat(sheet, kept, point, placement=None):
    """The index of the flat bend zone nearest a point on the flat (bends left bent are not candidates)."""
    if placement:
        point = [sum(inverse(placement)[r][c] * point[c] for c in range(3)) + inverse(placement)[r][3] for r in range(3)]
    best = None
    for item in flat_layout(sheet, kept):
        if item.get('kept'):
            continue
        corner, width, length, _ = item['zone']
        rel = _sub(point, corner)
        u = min(max(_dot(rel, width) / max(_dot(width, width), 1e-18), 0.0), 1.0)
        v = min(max(_dot(rel, length) / max(_dot(length, length), 1e-18), 0.0), 1.0)
        gap = math.dist(point, _add(corner, _mul(u, width), _mul(v, length)))
        if best is None or gap < best[0]:
            best = (gap, item['index'])
    if best is None:
        raise ValueError('No bend of this sheet is flat')
    return best[1]


# ---------------------------------------------------------------- moving cuts between layouts
def zone_cuts_moved(sheet, removed, from_kept, to_kept):
    """Material cut out of a flat laid out with from_kept bends left bent, carried to the layout with to_kept left bent: the part lying in each
    bend zone flat in both goes with its zone (panels and the base are cut from the folded part, so they need nothing)."""
    a, b = _matrices(sheet, from_kept), _matrices(sheet, to_kept)
    pieces = []
    for item in flat_layout(sheet, from_kept):
        if item.get('kept') or item['index'] in to_kept:
            continue
        parent = item['bend']['parent']
        pieces.append({'region': list(item['zone']), 'matrix': compose(b[parent], inverse(a[parent]))})
    return [{'op': 'p15_moved_pieces', 'shape': cut, 'pieces': pieces} for cut in removed]


def make_moved_pieces(s):
    """A compound of the parts of a shape inside each region, each moved by its matrix."""
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound
    from mtstudio.kernel.geometry_kernel import build_shape
    from mtstudio.kernel.ops.sheet_convert import _common, _frame, _strip, _volume
    shape = build_shape(s['shape'])
    compound, builder = TopoDS_Compound(), BRep_Builder()
    builder.MakeCompound(compound)
    for piece in s['pieces']:
        part = _common(shape, _strip(*piece['region']))
        if part is not None and _volume(part) > 1e-15:
            builder.Add(compound, _frame(part, piece['matrix']))
    return compound


def make_kept_refold_tools(s):
    """Refold of a partly unfolded sheet: what was cut out of a bend left bent (moved with its panel) carried back onto the folded part."""
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound
    from mtstudio.kernel.geometry_kernel import build_shape
    from mtstudio.kernel.ops.sheet_convert import _common, _frame, _volume
    removed = build_shape(s['removed'])
    compound, builder = TopoDS_Compound(), BRep_Builder()
    builder.MakeCompound(compound)
    for piece in s['pieces']:
        region = build_shape(piece['region'])
        part = _common(removed, _frame(region, piece['matrix']))
        if part is not None and _volume(part) > 1e-15:
            builder.Add(compound, _frame(part, inverse(piece['matrix'])))
    return compound


# ---------------------------------------------------------------- unfold in place with picked bends and a fixed panel
def lay_flat(solid, kept=frozenset(), fixed_point=None, fixed_panel=None):
    """Unfold in place: all bends but `kept` laid flat; the panel at fixed_point (or fixed_panel; unset: the base) stays where it is."""
    from mtstudio.kernel.geometry_kernel import _transformed, spec_of
    from mtstudio.kernel.geometry_sheet import _panel_of, unfold
    sheet = sheet_of(solid)
    kept = frozenset(kept)
    if fixed_panel is None:
        fixed_panel = _panel_of(sheet, fixed_point) if fixed_point is not None else -1
    flat = unfold({'sheet': solid}, kept)
    placement = None
    matrix = _matrices(sheet, kept)[fixed_panel]
    if matrix != IDENTITY:
        placement = inverse(matrix)
        flat = _transformed(flat, kind='frame', matrix=placement)
    memory = {'folded': spec_of(solid), 'flat': spec_of(flat), 'cuts': len(sheet.get('cuts') or [])}
    if kept or placement:
        memory.update(kept=sorted(kept), placement=placement, panel=fixed_panel, record=sheet)
    flat['sheet'] = {**flat['sheet'], 'refold': memory, **({'kept': sorted(kept)} if kept else {})}
    return flat


def _turn_about(normal, centre, angle):
    """The 3 x 4 matrix of a turn by `angle` about the line through `centre` along the unit `normal` (Rodrigues)."""
    n, c, s = normal, math.cos(angle), math.sin(angle)
    cross = [[0.0, -n[2], n[1]], [n[2], 0.0, -n[0]], [-n[1], n[0], 0.0]]
    rotation = [[(c if r == k else 0.0) + (1 - c) * n[r] * n[k] + s * cross[r][k] for k in range(3)] for r in range(3)]
    shift = [centre[r] - sum(rotation[r][k] * centre[k] for k in range(3)) for r in range(3)]
    return [rotation[r] + [shift[r]] for r in range(3)]


def _turned(matrix, vector):
    return [sum(matrix[r][k] * vector[k] for k in range(3)) for r in range(3)]


def flat_pattern(raw, impl):
    """Flat pattern with a fixed face and a grain direction (design tools audit SM-005, round 3, 2026-12-09), as SolidWorks' Flat-Pattern has.
    fixed: a point on the panel that stays put; the flat is laid in that panel's plane, the panel where it is on the folded part (as Unfold's fixed).
    grain: a click on a straight edge of the part (on any flat panel); the flat is turned in its plane so that edge runs along the flat's X (the DXF's
    x axis, sketch.plane_basis of its normal), and the cut list gives the blank's size along and across the grain. Without either, as before."""
    from mtstudio.kernel.geometry_axis_pick import axis_at
    from mtstudio.kernel.geometry_kernel import _transformed
    from mtstudio.kernel.geometry_sheet import _panel_of
    from mtstudio.kernel.sketch import plane_basis
    fixed, grain = _points(raw, 'fixed'), _points(raw, 'grain')
    if not fixed and not grain:
        return impl(raw)
    solid = raw['sheet']
    sheet = sheet_of(solid)
    if sheet.get('curved') or sheet.get('swept'):
        raise ValueError('Flat pattern: fixed and grain work on sheets with straight bends; leave them empty for a rolled, lofted or swept sheet')
    result = impl(raw)
    flat_already = bool(sheet.get('flat'))
    matrices = {-1: IDENTITY} if flat_already else _matrices(sheet, frozenset())
    placement = IDENTITY
    if fixed:
        panel = -1 if flat_already else _panel_of(sheet, fixed[0])
        if panel != -1:
            placement = inverse(matrices[panel])
            result = _transformed(result, kind='frame', matrix=placement)
    if grain:
        edge = axis_at(solid, grain[0])
        if edge['kind'] != 'line':
            raise ValueError('Flat pattern grain: click a straight edge of the part; the grain runs along it')
        panel = -1 if flat_already else _panel_of(sheet, grain[0])
        direction = _turned(compose(placement, matrices[panel]), _unit(_sub(edge['end'], edge['start'])))
        record = result['sheet']
        normal = _unit(record['normal'])
        direction = _sub(direction, _mul(_dot(direction, normal), normal))      # in the flat's plane
        if math.sqrt(_dot(direction, direction)) < 1e-9:
            raise ValueError('Flat pattern grain: that edge runs through the thickness; click an edge that lies along the sheet')
        u, v, _ = plane_basis(normal)
        angle = math.atan2(_dot(direction, v), _dot(direction, u))
        if abs(angle) > math.pi / 2:      # a grain has no sense: the smaller turn lays it along X
            angle -= math.copysign(math.pi, angle)
        if abs(angle) > 1e-12:
            centre = fixed[0] if fixed else record['origin']
            result = _transformed(result, kind='frame', matrix=_turn_about(normal, centre, -angle))
        result['sheet'] = {**result['sheet'], 'grain': list(u)}
        try:      # the blank along and across the grain, as the cut list gives it (the smallest rectangle beside it may lie at a slant)
            from mtstudio.kernel.geometry_kernel import shape_of
            from mtstudio.kernel.geometry_sheet_extras import cut_outline
            points = [p for loop in cut_outline(shape_of(result), result['sheet']) for e in loop for p in e['points']]
            along = [_dot(p, u) for p in points]
            across = [_dot(p, v) for p in points]
            result['properties'] = {**(result.get('properties') or {}),
                                    'Blank along grain': f'{(max(along) - min(along)) * 1000:.2f} x {(max(across) - min(across)) * 1000:.2f} mm'}
        except (ValueError, RuntimeError):
            pass
    return result


def unfold_in_place(raw, impl):
    bends, fixed = _points(raw, 'bends'), _points(raw, 'fixed')
    if not bends and not fixed:
        return impl(raw)
    solid = raw['sheet']
    sheet = sheet_of(solid)
    if sheet.get('flat'):
        raise ValueError('This sheet is already flat: Refold it first, or unfold the folded part')
    kept = frozenset()
    if bends:
        if not sheet['bends']:
            raise ValueError('This sheet has no bends to unfold')
        chosen = {bend_nearest_folded(sheet, p) for p in bends}
        kept = frozenset(range(len(sheet['bends']))) - chosen
    return lay_flat(solid, kept, fixed[0] if fixed else None)


# ---------------------------------------------------------------- refold with picked bends, and refold of a partial or placed flat
def refold(raw, impl):
    """Refold, knowing about partial unfolds and placements (geometry from sheet_convert.op_refold otherwise), then leave flat the bends not picked."""
    from mtstudio.kernel.geometry_kernel import _carry, native_solid, spec_of
    solid = raw['sheet']
    sheet = sheet_of(solid)
    memory = sheet.get('refold') or {}
    picks = _points(raw, 'bends')
    if not sheet.get('flat') or not memory:
        return impl(raw)      # the error that says what Refold takes
    if 'record' not in memory:
        folded = impl(raw)
    else:
        kept, placement = frozenset(memory['kept']), memory['placement']
        record = memory['record']
        result_sheet = {**record, 'cuts': list((record.get('cuts') or [])[:memory['cuts']])}
        current = spec_of(solid)
        if current == memory['flat']:
            folded = _carry(native_solid(memory['folded']), solid)
            folded['sheet'] = result_sheet
        else:
            removed = {'op': 'p6_removed', 'flat': memory['flat'], 'current': current}
            if placement:
                removed = {'op': 'transform', 'kind': 'frame', 'matrix': inverse(placement), 'base': removed}
            spec = {'op': 'p6_refold', 'folded': memory['folded'], 'removed': removed, 'sheet': result_sheet, 'kept': sorted(kept)}
            if kept:
                matrices = _matrices(record, kept)
                pieces = []
                for item in flat_layout(record, kept):
                    if item.get('kept'):
                        from mtstudio.kernel.geometry_sheet import _kept_piece
                        region = _kept_piece(item['bend'], memory['folded'])['b']      # the bend and flange region (closed corners trimmed)
                        pieces.append({'region': region, 'matrix': matrices[item['bend']['parent']]})
                spec = {'op': 'boolean', 'kind': 'difference', 'a': spec, 'b': {'op': 'p15_kept_tools', 'removed': removed, 'pieces': pieces}}
            folded = _carry(native_solid(spec), solid)
            carried = zone_cuts_moved(record, [removed], kept, frozenset()) if kept else [removed]
            folded['sheet'] = {**result_sheet, 'flat_cuts': [*(result_sheet.get('flat_cuts') or []), *carried]}
    if not picks:
        return folded
    flat_now = frozenset(range(len(sheet['bends']))) - frozenset(memory.get('kept') or [])
    chosen = {bend_nearest_flat(memory.get('record') or {**sheet, 'flat': False}, frozenset(memory.get('kept') or []), p, memory.get('placement')) for p in picks}
    stay_flat = flat_now - chosen
    if not stay_flat:
        return folded
    return lay_flat(folded, frozenset(range(len(sheet['bends']))) - stay_flat, fixed_panel=memory.get('panel', -1))


# ---------------------------------------------------------------- path and contour flanges off a sheet edge
def _turn(before, after):
    across = [before[1] * after[2] - before[2] * after[1], before[2] * after[0] - before[0] * after[2], before[0] * after[1] - before[1] * after[0]]
    return math.atan2(math.sqrt(_dot(across, across)), _dot(before, after))


def flange_along(raw, corners, what):
    """Chained edge flanges off the sheet edge nearest `at`, whose centre line runs through the corner points: corners[0] is the virtual sharp
    of the first bend (on the sheet's mid-plane, past the edge), each later corner the virtual sharp of the next bend, the last the end of the
    last flange. The path must lie in the plane square to the edge; every corner turns by 1 to 175 degrees. Each segment's flat is its length
    less the set-backs (r + t/2) tan(angle/2) of the bends at its ends."""
    from mtstudio.kernel.geometry_kernel import _facing_of, _num, _point, shape_of
    from mtstudio.kernel.geometry_sheet import edge_frame, flanges
    solid = raw['sheet']
    sheet = sheet_of(solid)
    if sheet.get('flat'):
        raise ValueError(f'A {what} needs the folded sheet, not its flat pattern')
    t = sheet['thickness']
    r = _num(raw.get('bendRadius') or 0.0, 'bendRadius', nonnegative=True) or sheet['radius']
    picks = raw.get('at') or []
    picks = [picks] if isinstance(picks, dict) else picks
    if not picks:
        raise ValueError(f'A {what} needs a point on the sheet edge it starts from (at)')
    at = list(_point(picks[0], 'at'))
    facing = (_facing_of(picks[:1]) or [None])[0]
    _, _, d, o, n = edge_frame(shape_of(solid), at, t, facing)
    if len(corners) < 2:
        raise ValueError(f'A {what} needs a path of at least two points: the corner at the edge and the end of the flange')
    legs = []
    for a, b in zip(corners, corners[1:]):
        length = math.dist(a, b)
        if length <= TOLERANCE:
            raise ValueError('Two points of the path coincide')
        leg = _unit(_sub(b, a))
        if abs(_dot(leg, d)) > 1e-3:
            raise ValueError(f'The {what} path must lie in the plane square to the edge it starts from')
        legs.append((leg, length))
    angles = [_turn(o, legs[0][0])] + [_turn(a, b) for (a, _), (b, _) in zip(legs, legs[1:])]
    for angle in angles:
        if angle < math.radians(1):
            raise ValueError(f'The {what} path must turn at every corner (by at least 1 degree), the edge included: leave out straight-on points')
        if angle > math.radians(175):
            raise ValueError(f'A corner of the {what} path folds back on itself: turn by less than 175 degrees (use a Hem to fold flat)')
    setback = [(r + t / 2) * math.tan(angle / 2) for angle in angles]
    flats = []
    for index, (_, length) in enumerate(legs):
        flat = length - setback[index] - (setback[index + 1] if index + 1 < len(setback) else 0.0)
        if flat <= TOLERANCE:
            raise ValueError(f'Segment {index + 1} of the {what} path ({length * 1000:g} mm) is too short for its bends (they need {(length - flat) * 1000:g} mm)')
        flats.append(flat)
    flip = _dot(legs[0][0], n) < 0      # the first bend turns toward the other broad face
    result = flanges({'sheet': solid, 'at': picks[:1], 'length': flats[0], 'angle': angles[0], 'bendRadius': r, 'flip': flip}, what=what.capitalize())
    for index in range(1, len(legs)):
        before, after = legs[index - 1][0], legs[index][0]
        towards = _unit(_sub(after, _mul(math.cos(angles[index]), before)))      # the face the next panel bends toward
        last = sheet_of(result)['bends'][-1]
        _, f, inner, outer = _bend_points(last)
        a = last['angle']
        picked_normal = _add(_mul(-math.sin(a), last['o']), _mul(math.cos(a), last['n']))
        edge = inner if _dot(picked_normal, towards) > 0 else outer
        pick = _add(_add(edge, _mul(last['length'], f)), _mul(last['width'] / 2, last['d']))
        result = flanges({'sheet': result, 'at': [{'coordinates': pick}], 'length': flats[index], 'angle': angles[index], 'bendRadius': r}, what=what.capitalize())
    return result


def path_flange(raw, impl):
    """Path flange: from an edge of an existing sheet when sheet and at are given (the points are the centre line's corners), else a new sheet.
    `path` (audit SM-011, 2026-12-08): an open sketch or polyline of straight lines whose corners are the points, in place of typing them, as
    SolidWorks' base flange from an open sketch."""
    if raw.get('path'):
        if raw.get('points'):
            raise ValueError('Give the path flange a path (a sketch) or its points, not both')
        # a Sketch's path is its samples ('sketch path'), not a polyline: its corners are read the same way as Bent tube's (tool guide TG-191, 2026-12-09)
        from mtstudio.kernel.ops.construction_inputs import curve_corners
        try:
            corners, closed = curve_corners(raw['path'], 'path')
        except ValueError:
            raise ValueError('A path flange follows straight lines (a polyline or sketch lines): each corner becomes a bend') from None
        if closed:
            raise ValueError('A path flange path is open: draw the lines from one end of the sheet to the other (a closed outline is a Base flange)')
        raw = {**raw, 'points': [{'coordinates': list(p)} for p in corners]}
    if not raw.get('sheet'):
        return impl(raw)
    return flange_along(raw, _points(raw, 'points'), 'path flange')


def op_contour_flange(raw):
    """Contour flange: a sketch polyline (the flange's centre line, drawn in the plane square to the edge) run off a sheet edge, a bend at each corner;
    with several edges in at (joined end to end), along the chain, mitred at its corners, and startOffset/endOffset short of its ends."""
    from mtstudio.kernel.geometry_surface_recipes import curve_recipe
    recipe = curve_recipe(raw.get('profile'), 'profile')
    if recipe.get('mode') != 'polyline':
        raise ValueError('A contour flange takes a profile of straight lines (a polyline or sketch lines): each corner becomes a bend of the bend radius')
    if recipe.get('closed'):
        raise ValueError('A contour flange profile is open: it starts at the edge and ends at the flange tip')
    corners = [list(p) for p in recipe['points']]
    if raw.get('reverse'):
        corners.reverse()
    picks = raw.get('at') or []
    picks = [picks] if isinstance(picks, dict) else picks
    if len(picks) > 1 or raw.get('startOffset') or raw.get('endOffset'):
        # audit SM-010 round 3 (2026-12-09): along a chain of edges, mitred where they meet, as SolidWorks' Miter flange. The swept flange runs a
        # profile drawn the same way (first point on the mid-plane at the edge) along joined edges, straight or curved; on one edge it gives
        # the same solid and flat pattern as the chained flanges below
        from mtstudio.kernel.geometry_sheet_swept import swept_flange
        return swept_flange({**raw, 'profile': {'kind': 'polyline', 'points': [{'coordinates': c} for c in corners]}})
    return flange_along(raw, corners, 'contour flange')


# ---------------------------------------------------------------- flat pattern DXF options
DXF_FORMATS = {'dxfnotes': {'notes': True}, 'dxfsingle': {'layers': 'single'}, 'dxfarcs': {'splines': 'arcs'}, 'dxfparts': {'split': True}}
DXF_SPLINES = ('lines', 'arcs')
DXF_LAYERS = ('named', 'single')
DXF_LABELS = ('label', 'etch', 'none')


def dxf_options(fmt='dxf', query=None):
    """The options of a flat-pattern DXF from its format name (dxf, dxfnotes, dxfsingle, dxfarcs, dxfparts) and export query values (dxfsplines,
    dxfnotes, dxfnoteheight, dxflayers, dxflabels, dxftolerance, dxfsplit, dxfforms; all optional). Defaults give the plain DXF."""
    query = query or {}
    out = {'splines': 'lines', 'notes': False, 'note_height': 2.5, 'layers': 'named', 'labels': 'label', 'tolerance': 0.01, 'split': False, 'forms': False}
    out.update(DXF_FORMATS.get(fmt, {}))
    flag = lambda text: str(text).strip().lower() in ('1', 'true', 'yes', 'on')
    for key, name, kind in (('splines', 'dxfsplines', DXF_SPLINES), ('layers', 'dxflayers', DXF_LAYERS), ('labels', 'dxflabels', DXF_LABELS)):
        if query.get(name):
            value = str(query[name]).strip().lower()
            if value not in kind:
                raise ValueError(f"{name} must be one of: {', '.join(kind)}")
            out[key] = value
    if query.get('dxfnotes'):
        out['notes'] = flag(query['dxfnotes'])
    if query.get('dxfsplit'):
        out['split'] = flag(query['dxfsplit'])
    if query.get('dxfforms'):      # audit SM-014 (2026-12-08): where each form (dimple, louver, stamp...) is pressed, on a FORM layer
        out['forms'] = flag(query['dxfforms'])
    for key, name in (('note_height', 'dxfnoteheight'), ('tolerance', 'dxftolerance')):
        if query.get(name):
            value = float(query[name])
            if value <= 0:
                raise ValueError(f'{name} must be above 0 (mm)')
            out[key] = value
    return out


def _circle_through(a, b, c):
    ax, ay = a
    bx, by = b
    cx, cy = c
    d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    if abs(d) < 1e-12:
        return None
    ux = ((ax * ax + ay * ay) * (by - cy) + (bx * bx + by * by) * (cy - ay) + (cx * cx + cy * cy) * (ay - by)) / d
    uy = ((ax * ax + ay * ay) * (cx - bx) + (bx * bx + by * by) * (ax - cx) + (cx * cx + cy * cy) * (bx - ax)) / d
    return (ux, uy), math.dist((ux, uy), a)


def _line_gap(p, a, b):
    ab = (b[0] - a[0], b[1] - a[1])
    size = math.hypot(*ab)
    if size < 1e-12:
        return math.dist(p, a)
    return abs((p[0] - a[0]) * ab[1] - (p[1] - a[1]) * ab[0]) / size


def arcs_through(points, tolerance):
    """A run of sampled points (mm) as arcs and lines, each within `tolerance` of every sample it covers: greedy, as long a run per arc as fits.
    [('arc', centre, radius, from_deg, to_deg) | ('line', a, b)]."""
    out, start = [], 0
    while start < len(points) - 1:
        for end in range(len(points) - 1, start, -1):
            run = points[start:end + 1]
            straight = all(_line_gap(p, run[0], run[-1]) <= tolerance for p in run)
            if end - start == 1 or straight:
                out.append(('line', run[0], run[-1]))
                break
            middle = run[len(run) // 2]
            circle = _circle_through(run[0], middle, run[-1])
            if circle is None:
                continue
            centre, radius = circle
            if radius > 1e5 or any(abs(math.dist(p, centre) - radius) > tolerance for p in run):
                continue
            angle = lambda p: math.degrees(math.atan2(p[1] - centre[1], p[0] - centre[0]))
            s, e, m = angle(run[0]), angle(run[-1]), angle(middle)
            counter = (m - s) % 360 < (e - s) % 360
            out.append(('arc', centre, radius, s, e) if counter else ('arc', centre, radius, e, s))
            break
        start = end
    return out


def form_marks(mesh):
    """Where each form of a sheet-metal part (dimple, bead, louver, stamp, forming tool...) is pressed, as the (low, high) corners in mm of its box on the
    flat pattern's base plane (the axes of geometry_sheet._flat_drawing): what it restores on the blank, which is where the press goes."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from mtstudio.kernel.geometry_kernel import build_shape
    from mtstudio.kernel.geometry_sheet import _dot, _sub
    from mtstudio.kernel.sketch import plane_basis
    sheet = mesh['sheet']
    u, v, _ = plane_basis(sheet['normal'])
    out = []
    for form in sheet.get('forms') or []:
        box = Bnd_Box()
        for fill in form.get('fill') or []:
            BRepBndLib.Add_s(build_shape(fill), box)
        if box.IsVoid():
            continue
        low, high = box.CornerMin(), box.CornerMax()
        x0, y0, z0, x1, y1, z1 = low.X(), low.Y(), low.Z(), high.X(), high.Y(), high.Z()
        flat = [(_dot(_sub(p, sheet['origin']), u) * 1000, _dot(_sub(p, sheet['origin']), v) * 1000)
                for p in ([x, y, z] for x in (x0, x1) for y in (y0, y1) for z in (z0, z1))]
        out.append(((min(p[0] for p in flat), min(p[1] for p in flat)), (max(p[0] for p in flat), max(p[1] for p in flat))))
    return out


def _part_dxf(dxf, label, mesh, options, cursor):
    """One part's flat pattern written into dxf at x = cursor; returns the width it takes."""
    from mtstudio.kernel.geometry_sheet import _extent, _flat_drawing
    drawn = _flat_drawing(mesh, keep_samples=options['splines'] == 'arcs')
    if options['splines'] == 'arcs':      # a free curve (a spline, an ellipse) as arcs within the tolerance, not short lines
        replaced = []
        for item in drawn:
            replaced += arcs_through(item[1], options['tolerance']) if item[0] == 'samples' else [item]
        drawn = replaced
    left, bottom, right, top = _extent(drawn)
    move = lambda p: (p[0] - left + cursor, p[1] - bottom)
    layer = (lambda name: '0') if options['layers'] == 'single' else (lambda name: name)
    for item in drawn:
        if item[0] == 'line':
            dxf.line(layer('CUT'), move(item[1]), move(item[2]))
        elif item[0] == 'circle':
            dxf.circle(layer('CUT'), move(item[1]), item[2])
        elif item[0] == 'arc':
            dxf.arc(layer('CUT'), move(item[1]), item[2], item[3], item[4])
        else:
            dxf.line(layer('BEND_UP' if item[3] == 'up' else 'BEND_DOWN'), move(item[1]), move(item[2]))
            if options['notes']:      # a bend note beside the middle of the bend line: direction, angle and inside radius
                middle = move(((item[1][0] + item[2][0]) / 2, (item[1][1] + item[2][1]) / 2))
                included = mesh['sheet'].get('ruleOptions', {}).get('angleDisplay') == 'included'
                angle = abs(180 - item[4]) if included else item[4]
                words = f"{item[3].upper()} {angle:g} DEG{' INCLUDED' if included else ''} R{item[5]:g}"
                dxf.text(layer('BEND_NOTES'), (middle[0] + options['note_height'] / 2, middle[1]), options['note_height'], words)
    if options['forms']:
        for number, (low, high) in enumerate(form_marks(mesh), 1):      # the form's outline on the blank and a cross at its centre, and its number
            a, b = move(low), move(high)
            for p, q in (((a[0], a[1]), (b[0], a[1])), ((b[0], a[1]), (b[0], b[1])), ((b[0], b[1]), (a[0], b[1])), ((a[0], b[1]), (a[0], a[1])),
                         ((a[0], a[1]), (b[0], b[1])), ((a[0], b[1]), (b[0], a[1]))):
                dxf.line(layer('FORM'), p, q)
            dxf.text(layer('FORM'), (b[0] + 1.0, b[1]), 2.5, f'FORM {number}')
    if options['labels'] == 'label':
        dxf.text(layer('LABEL'), (cursor, -8.0), 4.0, label)
    elif options['labels'] == 'etch':      # the part's name to be marked on the part itself, inside its outline
        dxf.text(layer('ETCH'), (cursor + (right - left) * 0.1, (top - bottom) * 0.45), min(4.0, (top - bottom) * 0.1), label)
    return right - left


def _dxf_writer(options):
    from mtstudio.kernel.geometry_sheet import _Dxf

    class FlatDxf(_Dxf):
        LAYERS = {'0': 7} if options['layers'] == 'single' else {**_Dxf.LAYERS, **({'BEND_NOTES': 4} if options['notes'] else {}),
                                                                   **({'ETCH': 6} if options['labels'] == 'etch' else {}), **({'FORM': 5} if options.get('forms') else {})}
    return FlatDxf()


def flat_dxf_export(meshes, name, fmt='dxf', query=None):
    """(bytes, file name, content type) of the flat-pattern DXF with its options; split gives a zip of one DXF per part."""
    import io
    import re
    import zipfile
    from mtstudio.kernel.geometry_sheet import _no_parts, _parts
    options = dxf_options(fmt, query)
    parts = _parts(meshes)
    if not parts:
        raise _no_parts()
    if options['split']:
        buffer, used = io.BytesIO(), set()
        with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as archive:
            for label, mesh in parts:
                dxf = _dxf_writer(options)
                _part_dxf(dxf, label, mesh, options, 0.0)
                stem = re.sub(r'[^A-Za-z0-9_.-]+', '_', label).strip('_') or 'part'
                file_name, number = f'{stem}.dxf', 2
                while file_name in used:
                    file_name, number = f'{stem}_{number}.dxf', number + 1
                used.add(file_name)
                archive.writestr(file_name, dxf.bytes())
        return buffer.getvalue(), name + '_flat.zip', 'application/zip'
    dxf, cursor = _dxf_writer(options), 0.0
    for label, mesh in parts:
        cursor += _part_dxf(dxf, label, mesh, options, cursor) + 20.0
    return dxf.bytes(), name + '_flat.dxf', 'image/vnd.dxf'
