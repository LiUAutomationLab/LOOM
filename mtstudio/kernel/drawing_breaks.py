"""Broken views (MT_DRAWINGS.md section 6): a long part whose middle is the same all the way along is drawn with that
stretch left out, so it can be shown at a larger scale; its sizes still read the true values.

A stretch may be left out only where nothing changes along it: every line that crosses it runs along the axis, no
coordinate that needs dimensioning lies in it, and no feature does. The break is chosen on one model axis and is the
same in every view that shows that axis, so projected views stay aligned. Break lines (thin zigzags, ISO 128-30)
mark the two ends."""
import math

from mtstudio.kernel.drawing_features import axis_of

MIN_SLENDER = 3.5       # long extent / the larger of the other two extents
MIN_FREE = 0.45         # the free stretch, as a fraction of the long extent
REMOVE = 0.6            # the part of the free stretch that is left out
JOIN = 0.12             # the gap between the two halves, as a fraction of the larger cross extent
MIN_PATTERN = 6         # holes in a row (equal size, equal pitch) before the middle of the row may be left out
MIN_PATTERN_FREE = 0.3  # and the stretch left out, as a fraction of the long extent
TOL = 1e-7              # metres


def _unit(v):
    n = math.sqrt(sum(c * c for c in v)) or 1.0
    return tuple(c / n for c in v)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _in_plane(direction, axis, directions):
    """('h' | 'v', sign) when the model axis lies along the paper's x or y in the principal view `direction`."""
    normal, xdir = directions[direction]
    n, x = _unit(normal), _unit(xdir)
    y = _cross(n, x)
    e = {'x': (1, 0, 0), 'y': (0, 1, 0), 'z': (0, 0, 1)}[axis]
    for name, vector in (('h', x), ('v', y)):
        d = sum(a * b for a, b in zip(e, vector))
        if abs(abs(d) - 1) < 1e-6:
            return name, (1 if d > 0 else -1)
    return None


def _lines(view):
    return [line for key in ('visible', 'tangent', 'hidden') for line in view[key]]


def pattern_rows(extraction, axis):
    """Rows of equal features at an equal pitch along `axis`: [{'centres': [c...], 'radius' (half the size along the axis), 'pitch',
    'what'}], each at least MIN_PATTERN long. The features are round holes and equal blocks or pockets (slots, ribs, teeth) of the
    same size and the same place across the axis."""
    i = 'xyz'.index(axis)
    by_size = {}
    for feature in extraction['features']:
        if feature['kind'] == 'hole' and feature.get('axis_name') and feature['axis_name'] != axis:
            by_size.setdefault((feature['axis_name'], round(feature.get('radius') or 0, 9)), []).append(feature)
    rows = []
    for (_, radius), holes in by_size.items():
        # holes in one line: the same position across the break axis in the other direction
        lines = {}
        for hole in holes:
            others = tuple(round(hole['start'][k], 7) for k in range(3) if k not in (i, 'xyz'.index(hole['axis_name'])))
            lines.setdefault(others, []).append(hole['start'][i])
        for centres in lines.values():
            centres.sort()
            if len(centres) < MIN_PATTERN:
                continue
            steps = [b - a for a, b in zip(centres, centres[1:])]
            if max(steps) - min(steps) < 1e-6:
                rows.append({'centres': centres, 'radius': radius, 'pitch': steps[0], 'what': 'holes'})
    shapes = {}
    for feature in extraction['features']:           # blocks and pockets: equal size, equal place across the axis
        if feature['kind'] not in ('block', 'pocket'):
            continue
        spans = {}
        for item in feature['coords']:
            spans.setdefault(item['axis'], []).append(item['value'])
        if len(spans) != 3:
            continue
        lows = tuple(min(spans[a]) for a in 'xyz')
        sizes = tuple(round(max(spans[a]) - min(spans[a]), 7) for a in 'xyz')
        if sizes[i] <= 0:
            continue
        across = tuple(round(lows[k], 7) for k in range(3) if k != i)
        shapes.setdefault((feature['kind'], sizes, across), []).append(lows[i] + sizes[i] / 2)
    for (kind, sizes, _), centres in shapes.items():
        centres.sort()
        if len(centres) < MIN_PATTERN:
            continue
        steps = [b - a for a, b in zip(centres, centres[1:])]
        if max(steps) - min(steps) < 1e-6 and steps[0] > sizes[i] + 1e-6:
            rows.append({'centres': centres, 'radius': sizes[i] / 2, 'pitch': steps[0], 'what': 'slots' if kind == 'pocket' else 'ribs'})
    return rows


def _pattern_stretch(row, busy, long):
    """The stretch of a hole row that can be left out: from half a pitch after the second hole to half a pitch before the
    second from last, whole pitches only, when nothing but those holes lies in it. (lo, hi) or None."""
    c, p, r = row['centres'], row['pitch'], row['radius']
    lo, hi = c[1] + p / 2, c[-2] - p / 2
    if hi - lo < MIN_PATTERN_FREE * long:
        return None
    inner = [(x - r - 1e-6, x + r + 1e-6) for x in c[2:-2]]
    for c0, c1 in busy:
        if c1 > lo and c0 < hi and not any(a <= c0 and c1 <= b for a, b in inner):
            return None
    return lo, hi


def plan_breaks(extraction, projected, specs, directions, hand=()):
    """The stretch to leave out: [{'axis', 'lo', 'hi', 'join'}] in model metres (at most one), or [].
    `hand` lists stretches written in the drawing source ({'axis', 'lo', 'hi'}), which are used as given."""
    lo_all, hi_all = extraction['datum'], extraction['extent']
    spans = [hi_all[i] - lo_all[i] for i in range(3)]
    plans = []
    for stretch in hand:
        i = 'xyz'.index(stretch['axis'])
        cross = max(s for k, s in enumerate(spans) if k != i)
        plans.append({'axis': stretch['axis'], 'lo': stretch['lo'], 'hi': stretch['hi'], 'join': JOIN * cross})
    if hand:
        return plans
    from mtstudio.kernel.drawing_dimensions import collect_coordinates
    coordinates = collect_coordinates(extraction)
    best = None
    for axis in 'xyz':
        i = 'xyz'.index(axis)
        long = spans[i]
        cross = max(s for k, s in enumerate(spans) if k != i)
        if long <= 0 or cross <= 0 or long / cross < MIN_SLENDER:
            continue
        busy, shown = [], 0
        for spec in specs:
            if spec['direction'] == 'iso':
                continue
            where = _in_plane(spec['direction'], axis, directions)
            if where is None:
                continue
            shown += 1
            idx, sign = (0, 1) if where[0] == 'h' else (1, 1)
            idx = 0 if where[0] == 'h' else 1
            other = 1 - idx
            for line in _lines(projected[spec['id']]):
                for a, b in zip(line, line[1:]):
                    if abs(a[other] - b[other]) > TOL:           # a line that is not along the axis: something changes here
                        c0, c1 = sorted((where[1] * a[idx], where[1] * b[idx]))
                        busy.append((c0, c1))
        if not shown:
            continue
        for row in pattern_rows(extraction, axis):          # a row of equal holes: its middle can go, whole pitches at a time
            stretch = _pattern_stretch(row, busy, long)
            if stretch and (best is None or stretch[1] - stretch[0] > best[1]):
                best = (axis, stretch[1] - stretch[0], stretch[0], stretch[1], JOIN * cross,
                        {'count': len(row['centres']), 'pitch': row['pitch'], 'what': row['what']})
        for item in coordinates:
            if item['axis'] == axis:
                busy.append((item['value'], item['value']))
        margin = 0.02 * long
        busy.sort()
        edge, gaps = lo_all[i], []
        for c0, c1 in busy:
            if c0 - margin > edge:
                gaps.append((edge, c0 - margin))
            edge = max(edge, c1 + margin)
        if hi_all[i] > edge:
            gaps.append((edge, hi_all[i]))
        gaps = [(a, b) for a, b in gaps if b - a >= MIN_FREE * long]
        if not gaps:
            continue
        a, b = max(gaps, key=lambda g: g[1] - g[0])
        if best is None or b - a > best[1]:
            free = b - a
            best = (axis, free, a + free * (1 - REMOVE) / 2, b - free * (1 - REMOVE) / 2, JOIN * cross)
    if best is None:
        return []
    plan = {'axis': best[0], 'lo': best[2], 'hi': best[3], 'join': best[4]}
    if len(best) > 5:
        plan['pattern'] = best[5]
    return [plan]


def local_break(plan, direction, directions):
    """The break in a view's own coordinates: (index 0|1 along the paper, lo, hi, shift), or None when the view does
    not show the axis. `shift` is how far everything beyond the break moves back."""
    where = _in_plane(direction, plan['axis'], directions)
    if where is None:
        return None
    idx = 0 if where[0] == 'h' else 1
    lo, hi = sorted((where[1] * plan['lo'], where[1] * plan['hi']))
    return idx, lo, hi, (hi - lo) - plan['join']


def squeeze(point, breaks):
    """A view point with the broken stretch closed up."""
    q = list(point)
    for idx, lo, hi, shift in breaks:
        c = q[idx]
        if c >= hi:
            q[idx] = c - shift
        elif c > lo:
            q[idx] = lo
    return tuple(q)


def squeeze_lines(lines, breaks):
    """Polylines with the stretch cut out and the two halves brought together; pieces in the stretch are dropped."""
    for idx, lo, hi, shift in breaks:
        out = []
        for line in lines:
            current = []
            for a, b in zip(line, line[1:]):
                ca, cb = a[idx], b[idx]
                cuts = sorted({t for t in ((lo - ca) / (cb - ca) if cb != ca else None, (hi - ca) / (cb - ca) if cb != ca else None)
                               if t is not None and 1e-9 < t < 1 - 1e-9})
                ts = [0.0, *cuts, 1.0]
                for t0, t1 in zip(ts, ts[1:]):
                    mid = ca + (t0 + t1) / 2 * (cb - ca)
                    if lo < mid < hi:
                        current = current if not current else (out.append(current) or [])
                        continue
                    p = tuple(a[k] + t0 * (b[k] - a[k]) for k in range(2))
                    q = tuple(a[k] + t1 * (b[k] - a[k]) for k in range(2))
                    if mid >= hi:
                        p, q = list(p), list(q)
                        p[idx] -= shift
                        q[idx] -= shift
                        p, q = tuple(p), tuple(q)
                    if current and math.dist(current[-1], p) < 1e-12:
                        current.append(q)
                    else:
                        if current:
                            out.append(current)
                        current = [p, q]
            if current:
                out.append(current)
        lines = out
    return lines


def squeeze_view(view, breaks):
    return {key: squeeze_lines(view[key], breaks) for key in ('visible', 'tangent', 'hidden')}


def break_lines(frame_rect, breaks, scale, extent):
    """Thin zigzag lines (paper mm) across a broken view at the two ends of the gap: [[points]].
    `frame_rect` is the view's paper rectangle, `extent` its (squeezed) view extent, `scale` paper mm per metre."""
    out = []
    for idx, lo, hi, shift in breaks:
        for position in (lo, lo + (hi - lo - shift)):                  # the left end and the right end of the gap
            if idx == 0:
                t = frame_rect[0] + (position - extent[0]) * scale
                a, b = frame_rect[1] - 1.5, frame_rect[3] + 1.5
                mid, amp = (a + b) / 2, 1.2
                out.append([(t, a), (t, mid - 4), (t + amp, mid - 2), (t - amp, mid + 2), (t, mid + 4), (t, b)])
            else:
                t = frame_rect[1] + (position - extent[1]) * scale
                a, b = frame_rect[0] - 1.5, frame_rect[2] + 1.5
                mid, amp = (a + b) / 2, 1.2
                out.append([(a, t), (mid - 4, t), (mid - 2, t + amp), (mid + 2, t - amp), (mid + 4, t), (b, t)])
    return out
