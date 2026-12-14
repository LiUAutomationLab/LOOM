"""The layout checker: is the sheet readable? (MT_DRAWINGS.md section 8, readability.)

Drafters call this dimension placement and view layout. The rules every guide agrees on, checked here by measuring the
display list of a composed sheet in paper millimetres:

- dimension text must not sit on the part's lines, nor on other dimensions, leaders or text;
- a dimension line must not cross another dimension line (and should not cross extension lines or the part);
- parallel dimension lines are kept apart (ISO practice: the first about 10 mm off the outline, the next 7 mm; under
  6 mm is an error), and short dimensions sit nearest the part;
- text is at least 2.5 mm high and clear of the frame and the title block, and no dimension line, extension line, leader or
  arrowhead runs over the border, comes within 4 mm of it, or runs into the title block;
- leaders are short, and a sheet is not so full that nothing can be read.

The check is deterministic and fast, so the sheet is tested on every render; a vision model may add remarks
(`drawing_critic`), but only this checker decides whether a change made the sheet better. Findings carry the roles of
the items involved so a page can highlight them.
"""
import math

from mtstudio.kernel.drawing_sheet import text_width

ERROR, WARNING, INFO = 'error', 'warning', 'info'
WEIGHT = {ERROR: 10, WARNING: 3, INFO: 1}
MIN_TEXT_MM = 2.5
MIN_PARALLEL_MM = 6.0                 # dimension lines closer than this are an error
EDGE_CLEARANCE_MM = 4.0               # ink closer than this to the frame
LONG_LEADER = 70.0
CROWDED_FILL = 0.5                    # share of the free sheet that holds ink before it is called crowded
CELL = 5.0
MAX_LISTED = 60                       # findings kept in the result, worst first (the counts and the score cover all)

GEOMETRY_LAYERS = ('visible', 'hidden', 'tangent')


def _text_box(item):
    """Bounding box (x0, y0, x1, y1) of a text item in paper mm."""
    x, y = item['position']
    w, h = text_width(item['text'], item['size']), item['size']
    anchor = item.get('anchor', 'start')
    if item.get('rotate'):                # turned 90 degrees counter-clockwise: runs up, glyphs on the left of the baseline
        top = y - w / 2 if anchor == 'middle' else y - w if anchor == 'end' else y
        return (x - h, top, x, top + w)
    left = x - w / 2 if anchor == 'middle' else x - w if anchor == 'end' else x
    return (left, y, left + w, y + h)


def _segments(points, closed=False):
    pairs = list(zip(points, points[1:]))
    if closed and len(points) > 2:
        pairs.append((points[-1], points[0]))
    return pairs


def _circle_segments(centre, radius, n=24):
    pts = [(centre[0] + radius * math.cos(2 * math.pi * k / n), centre[1] + radius * math.sin(2 * math.pi * k / n)) for k in range(n)]
    return _segments(pts, True)


def _seg_hits_rect(seg, rect, shrink=0.3):
    """Does the segment pass through the rectangle (shrunk a little, so grazing is not a hit)?"""
    (x0, y0), (x1, y1) = seg
    rx0, ry0, rx1, ry1 = rect[0] + shrink, rect[1] + shrink, rect[2] - shrink, rect[3] - shrink
    if rx0 >= rx1 or ry0 >= ry1:
        return False
    dx, dy = x1 - x0, y1 - y0
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, x0 - rx0), (dx, rx1 - x0), (-dy, y0 - ry0), (dy, ry1 - y0)):
        if abs(p) < 1e-12:
            if q < 0:
                return False
        else:
            t = q / p
            if p < 0:
                if t > t1:
                    return False
                t0 = max(t0, t)
            else:
                if t < t0:
                    return False
                t1 = min(t1, t)
    return t0 < t1


def _seg_cross(a, b, margin=0.05):
    """Do two segments cross properly (not just touch at an end)?"""
    (ax, ay), (bx, by) = a
    (cx, cy), (dx, dy) = b
    d = (bx - ax) * (dy - cy) - (by - ay) * (dx - cx)
    if abs(d) < 1e-12:
        return False
    t = ((cx - ax) * (dy - cy) - (cy - ay) * (dx - cx)) / d
    u = ((cx - ax) * (by - ay) - (cy - ay) * (bx - ax)) / d
    return margin < t < 1 - margin and margin < u < 1 - margin


class _Index:
    """Segments in a spatial hash, so a rectangle or a segment finds its neighbours without scanning them all."""

    def __init__(self):
        self.cells, self.items = {}, []

    def add(self, seg, tag):
        index = len(self.items)
        self.items.append((seg, tag))
        (x0, y0), (x1, y1) = seg
        for ix in range(int(min(x0, x1) // CELL), int(max(x0, x1) // CELL) + 1):
            for iy in range(int(min(y0, y1) // CELL), int(max(y0, y1) // CELL) + 1):
                self.cells.setdefault((ix, iy), []).append(index)

    def near(self, x0, y0, x1, y1):
        seen = set()
        for ix in range(int(x0 // CELL), int(x1 // CELL) + 1):
            for iy in range(int(y0 // CELL), int(y1 // CELL) + 1):
                for index in self.cells.get((ix, iy), ()):
                    if index not in seen:
                        seen.add(index)
                        yield self.items[index]


def _collect(items):
    """Index the display list: (geometry, dims, leaders, texts, dim_lines)."""
    geometry, dims, leaders, texts = _Index(), _Index(), _Index(), []
    dim_lines = []                                           # (role, a, b) of every dimension line
    for item in items:
        layer, role, kind = item['layer'], item.get('role', ''), item['kind']
        if layer in GEOMETRY_LAYERS:
            if kind == 'polyline':
                for seg in _segments(item['points'], item.get('closed')):
                    geometry.add(seg, role)
            elif kind == 'circle':
                for seg in _circle_segments(item['centre'], item['radius']):
                    geometry.add(seg, role)
        elif layer == 'dimension' and kind == 'polyline':
            part = item.get('part', '')
            for seg in _segments(item['points'], item.get('closed')):
                (dims if part not in ('leader', 'shelf') else leaders).add(seg, (role, part))
            if part == 'dim' and len(item['points']) == 2:
                dim_lines.append((role, item['points'][0], item['points'][1]))
        if kind == 'text' and layer in ('dimension', 'text', 'cutting', 'detail') and not role.startswith('titleblock'):
            texts.append((_text_box(item), item, role))
    return geometry, dims, leaders, texts, dim_lines


def _blocked(box, role, geometry, dims, leaders, texts, skip=None):
    """What a text box at this place would sit on: ('the part'|'another dimension'|'other text', role) or None."""
    for seg, tag in geometry.near(*box):
        if _seg_hits_rect(seg, box):
            return 'the part', tag
    for seg, (other, part) in list(dims.near(*box)) + list(leaders.near(*box)):
        if other != role and _seg_hits_rect(seg, box):
            return 'another dimension', other
    for box2, item2, role2 in texts:
        if item2 is skip or role2 == role:
            continue
        if not (box[0] + 0.3 >= box2[2] or box2[0] + 0.3 >= box[2] or box[1] + 0.3 >= box2[3] or box2[1] + 0.3 >= box[3]):
            return 'other text', role2
    return None


def relocate_texts(sheet):
    """Slide dimension text along its dimension line, or to the other side of it or beside an arrow, until it sits on
    nothing (the drafting remedy for text crossed by a neighbour's extension line). Moves items of the sheet in place;
    returns how many texts moved."""
    geometry, dims, leaders, texts, dim_lines = _collect(sheet['items'])
    line_of = {}
    for role, a, b in dim_lines:
        if role not in line_of or math.dist(a, b) > math.dist(*line_of[role]):
            line_of[role] = (a, b)
    moved = 0
    for box, item, role in texts:
        if item['layer'] != 'dimension' or role not in line_of or _blocked(box, role, geometry, dims, leaders, texts, item) is None:
            continue
        a, b = line_of[role]
        horizontal = abs(a[1] - b[1]) < 1e-6
        along = (0, 1) if horizontal else (1, 0)
        lo, hi = sorted((a[along[0]], b[along[0]])) if horizontal else sorted((a[1], b[1]))
        level = a[1] if horizontal else a[0]
        size = item['size']
        w = text_width(item['text'], size)
        mid = (lo + hi) / 2
        room = max(0.0, (hi - lo) / 2 - w / 2 - 3.0)
        shifts = [0.0]
        step = 2.0
        while step <= room + 1e-9:
            shifts += [step, -step]
            step += 2.0
        shifts += [lo - 3.5 - w / 2 - mid, hi + 3.5 + w / 2 - mid]      # beside the arrows, outside the line
        found = None
        for flip in (1, -1):
            for shift in shifts:
                trial = dict(item)
                if horizontal:
                    trial['position'] = (mid + shift, level + 1.0 if flip > 0 else level - 1.0 - size)
                else:
                    trial['position'] = (level - 1.0 if flip > 0 else level + 1.0 + size, mid + shift)
                box2 = _text_box(trial)
                if _blocked(box2, role, geometry, dims, leaders, texts, item) is None:
                    found = trial['position'], box2
                    break
            if found:
                break
        if found:
            item['position'] = found[0]
            for k, (b0, it, r) in enumerate(texts):
                if it is item:
                    texts[k] = (found[1], it, r)
            moved += 1
    return moved


def check_layout(sheet):
    """Findings for a composed sheet: [{'code', 'severity', 'message', 'roles', 'at'}], and a score (lower is better).

    Returns {'findings': [...], 'errors': n, 'warnings': n, 'score': n, 'clean': bool, 'summary': str, 'fill': 0..1}."""
    items = sheet['items']
    fx0, fy0, fx1, fy1 = sheet['frame']
    keep = sheet['title_block']
    geometry, dims, leaders, texts, dim_lines = _collect(items)
    findings = []

    def add(code, severity, message, roles, at):
        findings.append({'code': code, 'severity': severity, 'message': message, 'roles': sorted({r for r in roles if r}),
                         'at': (round(at[0], 1), round(at[1], 1))})

    # 1. dimension and callout text on the part's lines, on other dimensions, or on other text
    for box, item, role in texts:
        if item['layer'] != 'dimension':
            continue
        hit = None
        for seg, tag in geometry.near(*box):
            if _seg_hits_rect(seg, box):
                hit = ('the part', tag)
                break
        if hit is None:
            for seg, (other, part) in list(dims.near(*box)) + list(leaders.near(*box)):
                if other != role and _seg_hits_rect(seg, box):
                    hit = ('another dimension', other)
                    break
        if hit:
            add('text-on-line', ERROR, f'The text "{item["text"]}" sits on {hit[0]}', [role, hit[1]], (box[0], box[1]))
    for i, (box, item, role) in enumerate(texts):
        for box2, item2, role2 in texts[i + 1:]:
            if role == role2 or box[0] + 0.3 >= box2[2] or box2[0] + 0.3 >= box[2] or box[1] + 0.3 >= box2[3] or box2[1] + 0.3 >= box[3]:
                continue
            add('text-on-text', ERROR, f'The text "{item["text"]}" overlaps "{item2["text"]}"', [role, role2], (box[0], box[1]))
    # 2. dimension lines crossing each other, extension lines crossing dimension lines, the part crossed by dimension lines
    seen = set()
    for item in items:
        if item['layer'] != 'dimension' or item['kind'] != 'polyline' or item.get('part') not in ('dim', 'ext'):
            continue
        role, part = item.get('role', ''), item['part']
        for seg in _segments(item['points']):
            (x0, y0), (x1, y1) = seg
            for other, (orole, opart) in dims.near(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)):
                if orole == role or (part == 'ext' and opart == 'ext') or not _seg_cross(seg, other):
                    continue
                key = (frozenset((role, orole)), part, opart)
                if key in seen:
                    continue
                seen.add(key)
                if part == 'dim' and opart == 'dim':
                    add('dimension-crossing', ERROR, 'Two dimension lines cross', [role, orole], ((x0 + x1) / 2, (y0 + y1) / 2))
                else:
                    add('extension-crossing', WARNING, 'An extension line crosses a dimension line (ISO 129-1 avoids this)',
                        [role, orole], ((x0 + x1) / 2, (y0 + y1) / 2))
            if part == 'dim':
                for other, orole in geometry.near(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)):
                    if orole.split(':')[:2] != role.split(':')[:2] and _seg_cross(seg, other):
                        continue    # geometry of another view is not this dimension's business: only its own view is
                    if _seg_cross(seg, other, 0.02):
                        key = (role, 'part')
                        if key not in seen:
                            seen.add(key)
                            add('dimension-through-part', WARNING, 'A dimension line crosses the part', [role, orole], ((x0 + x1) / 2, (y0 + y1) / 2))
    # 3. parallel dimension lines too close
    horizontal = [(r, a, b) for r, a, b in dim_lines if abs(a[1] - b[1]) < 1e-6]
    vertical = [(r, a, b) for r, a, b in dim_lines if abs(a[0] - b[0]) < 1e-6]
    for group, along, across in ((horizontal, 0, 1), (vertical, 1, 0)):
        for i, (r1, a1, b1) in enumerate(group):
            for r2, a2, b2 in group[i + 1:]:
                if r1 == r2:
                    continue
                lo1, hi1 = sorted((a1[along], b1[along]))
                lo2, hi2 = sorted((a2[along], b2[along]))
                if min(hi1, hi2) - max(lo1, lo2) < 1.0:
                    continue
                gap = abs(a1[across] - a2[across])
                if gap < MIN_PARALLEL_MM - 1e-6:
                    add('rows-too-close', ERROR, f'Parallel dimension lines are only {gap:.1f} mm apart (at least {MIN_PARALLEL_MM:g} mm)',
                        [r1, r2], ((a1[0] + a2[0]) / 2, (a1[1] + a2[1]) / 2))
    # 4. text size, and ink too close to the frame or the title block
    for box, item, role in texts:
        if item['size'] < MIN_TEXT_MM - 1e-9:
            add('text-too-small', ERROR, f'The text "{item["text"]}" is {item["size"]:g} mm high (at least {MIN_TEXT_MM:g} mm)', [role], (box[0], box[1]))
        if box[0] < fx0 + EDGE_CLEARANCE_MM or box[1] < fy0 + EDGE_CLEARANCE_MM or box[2] > fx1 - EDGE_CLEARANCE_MM or box[3] > fy1 - EDGE_CLEARANCE_MM:
            add('too-near-the-frame', WARNING, f'The text "{item["text"]}" is within {EDGE_CLEARANCE_MM:g} mm of the frame', [role], (box[0], box[1]))
        elif item['layer'] == 'dimension' and box[0] < keep[2] and keep[0] < box[2] and box[1] < keep[3] and keep[1] < box[3]:
            add('on-the-title-block', ERROR, f'The text "{item["text"]}" overlaps the title block', [role], (box[0], box[1]))
    # 4b. dimension lines, extension lines, leaders and arrowheads against the border: over it or too near it, or across the title block
    flagged = set()
    for item in items:
        if item['layer'] != 'dimension' or item['kind'] not in ('polyline', 'polygon') or not item.get('points'):
            continue
        role, points = item.get('role', ''), item['points']
        what = {'dim': 'A dimension line', 'ext': 'An extension line', 'leader': 'A leader'}.get(item.get('part'), 'A dimension mark')
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        if min(xs) < fx0 or min(ys) < fy0 or max(xs) > fx1 or max(ys) > fy1:
            code, severity, message = 'dimension-over-the-border', ERROR, f'{what} runs over the border of the sheet'
        elif min(xs) < fx0 + EDGE_CLEARANCE_MM or min(ys) < fy0 + EDGE_CLEARANCE_MM or max(xs) > fx1 - EDGE_CLEARANCE_MM or max(ys) > fy1 - EDGE_CLEARANCE_MM:
            code, severity, message = 'dimension-near-the-border', WARNING, f'{what} comes within {EDGE_CLEARANCE_MM:g} mm of the border'
        elif any(_seg_hits_rect(seg, keep) for seg in _segments(points, item['kind'] == 'polygon')):
            code, severity, message = 'dimension-on-the-title-block', ERROR, f'{what} runs into the title block'
        else:
            continue
        if (code, role) in flagged:
            continue
        flagged.add((code, role))
        add(code, severity, message, [role], (xs[0], ys[0]))
    # 5. leaders: long ones
    for item in items:
        if item['layer'] == 'dimension' and item.get('part') == 'leader':
            length = math.dist(item['points'][0], item['points'][1])
            if length > LONG_LEADER:
                add('long-leader', WARNING, f'A leader is {length:.0f} mm long', [item.get('role', '')], item['points'][0])
    # 6. how full the sheet is
    cells = set()
    for item in items:
        if item['layer'] in ('frame', 'titleblock'):
            continue
        pts = item['points'] if item['kind'] in ('polyline', 'polygon') else None
        if pts is None:
            continue
        for p in pts:
            cells.add((int(p[0] // 10), int(p[1] // 10)))
    free = max(1, int((fx1 - fx0) // 10) * int((fy1 - fy0) // 10))
    fill = len(cells) / free
    if fill > CROWDED_FILL:
        add('crowded', WARNING, f'The sheet is crowded: ink in {fill:.0%} of it. A larger sheet or fewer views would read better', [], (fx0, fy0))
    errors = sum(1 for f in findings if f['severity'] == ERROR)
    warnings = sum(1 for f in findings if f['severity'] == WARNING)
    score = sum(WEIGHT[f['severity']] for f in findings)
    summary = ('Layout is clean: nothing overlaps and the spacing is even.' if not findings else
               f'Layout: {errors} to fix, {warnings} to look at.' if errors or warnings else 'Layout: only notes.')
    findings.sort(key=lambda f: -WEIGHT[f['severity']])
    return {'findings': findings[:MAX_LISTED], 'total': len(findings), 'errors': errors, 'warnings': warnings, 'score': score,
            'clean': errors == 0, 'summary': summary, 'fill': round(fill, 2)}
