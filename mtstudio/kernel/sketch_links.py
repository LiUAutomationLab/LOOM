"""The names of linked edges kept on the edges they were given to (audit SK-078).

`face r 0` brings in the edges of a solid's face as r.e1, r.e2 ... and their ends as r.p1, r.p2 ..., numbered in the order the solid lists
them. A chamfer on a corner of the solid, or its outline started at another line, changes that order: r.e2 was then another edge and what was
measured from it moved without a word (a boss went from 90 to 85.86 mm, or from y 10 to y 50).

The statement can say what its names stood for when it was written:

    face r 0 was e1:line:p1:p2:0,0:50,0:100,0 e2:line:p2:p3:100,0:100,30:100,60 ...

one word for each edge: its name, its kind, the names of its ends and the places (mm, in the sketch's u, v) of its start, middle and end; for a
circle `e5:circle:p9:50,30:5`, its centre and its radius. `keep_names` finds each of them among the edges the solid has now and gives it its
old name back; an edge that was not there gets a number after the last. An outline is compared as a loop, edge after edge in order, each by
the way it runs and then by where it lies, so a size that changes does not confuse two parallel sides. A corner the solid no longer has
(chamfered or rounded off) keeps its point where its two lines meet, written `p3:corner:e2:e3` from then on. Where the answer is not certain a note says so, by name.

A statement can take some of the edges only (`include r 0 only e3 p7`, SK-073). Then only those are in the memory, with the box round all the edges
there were (`box:0,0:100,60`), so a place is still read as a part of the whole.

Nothing here reads a solid: it works on the statements written for one (ops/sketch.sketch_statements)."""
from __future__ import annotations

import math

SMALL = 1e-6             # metres: two places this close are one (the places in the statement are written to a nanometre)
FAR_TURN = 60.0          # degrees: an edge turned further than this is another edge
GAP = 0.3                # what leaving one edge out of the comparison costs
MOST_STEPS = 400_000     # loops longer than this are compared edge by edge


def _mm(value):
    return f'{round(value * 1000, 6) + 0.0:.12g}'


def _place(p):
    return f'{_mm(p[0])},{_mm(p[1])}'


def shapes_of(rows, name):
    """The edges of a statement's rows: [{label, kind, ends: [label, label], start, mid, end, centre, radius, inner}], labels without NAME."""
    short = lambda label: label[len(name) + 1:]
    points, out = {}, []
    for row in rows:
        t = row.split()
        if t[0] == 'point':
            points[t[1]] = (float(t[2]), float(t[3]))
        elif t[0] == 'line':
            a, b = points[t[2]], points[t[3]]
            out.append({'label': short(t[1]), 'kind': 'line', 'ends': [short(t[2]), short(t[3])], 'start': a, 'mid': ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), 'end': b, 'others': []})
        elif t[0] == 'arc':
            c, a, b = (points[x] for x in t[2:5])
            r, first, last = math.dist(c, a), math.atan2(a[1] - c[1], a[0] - c[0]), math.atan2(b[1] - c[1], b[0] - c[0])
            turn = (first - last) % (2 * math.pi) if t[-1] == 'cw' else (last - first) % (2 * math.pi)
            at = first + (-turn if t[-1] == 'cw' else turn) / 2
            out.append({'label': short(t[1]), 'kind': 'arc', 'ends': [short(t[3]), short(t[4])], 'start': a, 'mid': (c[0] + r * math.cos(at), c[1] + r * math.sin(at)), 'end': b,
                        'others': [(short(t[2]), c)]})
        elif t[0] == 'circle':
            c = points[t[2]]
            out.append({'label': short(t[1]), 'kind': 'circle', 'ends': [], 'start': c, 'mid': c, 'end': c, 'radius': float(t[3]), 'others': [(short(t[2]), c)]})
        elif t[0] == 'spline':
            names = t[2:]
            out.append({'label': short(t[1]), 'kind': 'curve', 'ends': [short(names[0]), short(names[-1])], 'start': points[names[0]], 'mid': points[names[len(names) // 2]],
                        'end': points[names[-1]], 'others': [(short(x), points[x]) for x in names[1:-1]]})
    return out


def memory(rows, name, only=()):
    """The words after `was` for a statement's rows as they are numbered now. `only`: the names taken, when the statement names some."""
    words, shapes, only = [], shapes_of(rows, name), set(only)
    if only and shapes:
        frame = _Frame(shapes)
        words.append(f'box:{_place(frame.low)}:{_place((frame.low[0] + frame.size[0], frame.low[1] + frame.size[1]))}')
        shapes = [s for s in shapes if s['label'] in only or only & {*s['ends'], *(label for label, _ in s['others'])}]
    for s in shapes:
        if s['kind'] == 'circle':
            words.append(f"{s['label']}:circle:{s['others'][0][0]}:{_place(s['mid'])}:{_mm(s['radius'])}")
        else:
            others = ''.join(f':{label}' for label, _ in s['others'])
            words.append(f"{s['label']}:{s['kind']}:{s['ends'][0]}:{s['ends'][1]}:{_place(s['start'])}:{_place(s['mid'])}:{_place(s['end'])}{others}")
    return words


def read_memory(words):
    """The edges the words after `was` describe, as shapes_of gives them. ValueError with the word that cannot be read."""
    out = []
    for word in words:
        parts = word.split(':')
        if len(parts) == 3 and parts[1] == 'point':      # a corner the solid has lost, and where it was
            try:
                spot = tuple(float(x) / 1000 for x in parts[2].split(','))
                out.append({'label': parts[0], 'kind': 'point', 'spot': (spot[0], spot[1])})
            except (ValueError, IndexError):
                raise ValueError(word) from None
            continue
        if parts[0] == 'box' and len(parts) == 3:
            try:
                low, high = (tuple(float(x) / 1000 for x in part.split(',')) for part in parts[1:])
                out.append({'label': 'box', 'kind': 'box', 'low': (low[0], low[1]), 'high': (high[0], high[1])})
            except (ValueError, IndexError):
                raise ValueError(word) from None
            continue
        if len(parts) == 4 and parts[1] == 'corner' and all(parts):
            out.append({'label': parts[0], 'kind': 'corner', 'of': (parts[2], parts[3])})
            continue
        try:
            place = lambda text: tuple(float(x) / 1000 for x in text.split(','))
            if parts[1] == 'circle':
                label, _, centre, spot, radius = parts
                c = place(spot)
                row = {'label': label, 'kind': 'circle', 'ends': [], 'start': c, 'mid': c, 'end': c, 'radius': float(radius) / 1000, 'others': [(centre, None)]}
            else:
                label, kind, a, b, start, mid, end, *others = parts
                if kind not in ('line', 'arc', 'curve'):
                    raise ValueError
                row = {'label': label, 'kind': kind, 'ends': [a, b], 'start': place(start), 'mid': place(mid), 'end': place(end), 'others': [(x, None) for x in others]}
            if not label or any(len(row[key]) != 2 for key in ('start', 'mid', 'end')):
                raise ValueError
        except (ValueError, IndexError):
            raise ValueError(word) from None
        out.append(row)
    return out


class _Frame:
    """The box round a set of edges: places are compared as they are, and as parts of the box (a size that changes moves the far side)."""

    def __init__(self, shapes, box=None):
        spots = [box['low'], box['high']] if box else [s[key] for s in shapes for key in ('start', 'mid', 'end')]
        for s in shapes if not box else ():
            if s['kind'] == 'circle':
                spots += [(s['mid'][0] - s['radius'], s['mid'][1] - s['radius']), (s['mid'][0] + s['radius'], s['mid'][1] + s['radius'])]
        self.low = (min(p[0] for p in spots), min(p[1] for p in spots))
        self.size = (max(max(p[0] for p in spots) - self.low[0], SMALL), max(max(p[1] for p in spots) - self.low[1], SMALL))
        self.reach = math.hypot(*self.size)

    def part(self, p):
        return ((p[0] - self.low[0]) / self.size[0], (p[1] - self.low[1]) / self.size[1])


def _turn(a, b, either):
    """The angle between the ways two edges run, degrees; `either`: the way round does not matter."""
    u, v = (a['end'][0] - a['start'][0], a['end'][1] - a['start'][1]), (b['end'][0] - b['start'][0], b['end'][1] - b['start'][1])
    if math.hypot(*u) < SMALL or math.hypot(*v) < SMALL:
        return 0.0
    angle = abs(math.degrees(math.atan2(u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1])))
    return min(angle, 180 - angle) if either else angle


def _apart(p, q, old, new, way=None):
    """How far apart two places are, as a part of the whole: as they are, or as places in the box, whichever is the nearer. `way`, the way a
    straight edge runs: what counts is how far it moved sideways; its middle slides along it when a corner is cut off."""
    def far(a, b, size, along):
        d = (b[0] - a[0], b[1] - a[1])
        if along is None:
            return math.hypot(*d) / size
        n = math.hypot(*along)
        return (abs(d[0] * along[1] - d[1] * along[0]) + 0.1 * abs(d[0] * along[0] + d[1] * along[1])) / n / size
    boxed = way and (way[0] / old.size[0], way[1] / old.size[1])
    return min(far(p, q, max(old.reach, new.reach), way), far(old.part(p), new.part(q), math.sqrt(2), boxed))


def _cost(a, b, old, new, either):
    """How unlike edge b is to what edge a was; None when it cannot be the same edge."""
    if a['kind'] != b['kind']:
        return None
    if a['kind'] == 'circle':
        return _apart(a['mid'], b['mid'], old, new) + 0.2 * abs(a['radius'] - b['radius']) / max(a['radius'], b['radius'])
    turn = _turn(a, b, either)
    if turn > FAR_TURN:
        return None
    way = (a['end'][0] - a['start'][0], a['end'][1] - a['start'][1]) if a['kind'] == 'line' else None
    return 0.5 * turn / 90 + 0.5 * _apart(a['mid'], b['mid'], old, new, way)


def _flipped(s):
    return {**s, 'ends': s['ends'][::-1], 'start': s['end'], 'end': s['start'], 'flip': not s.get('flip')}


def _loops(shapes):
    """The closed loops, each walked counter-clockwise from any of its edges, and the edges that are on none."""
    at = {}
    for s in shapes:
        for label in s['ends']:
            at.setdefault(label, []).append(s)
    left, loops, loose = {s['label']: s for s in shapes}, [], []
    for s in shapes:
        if s['label'] not in left:
            continue
        del left[s['label']]
        walk, closed = [s], False
        while s['ends']:
            tip = walk[-1]['ends'][1]
            if tip == walk[0]['ends'][0]:
                closed = True
                break
            following = [o for o in at[tip] if o['label'] in left]
            if len(at[tip]) != 2 or len(following) != 1:
                break
            del left[following[0]['label']]
            walk.append(following[0] if following[0]['ends'][0] == tip else _flipped(following[0]))
        if not closed or any(len(at[label]) != 2 for o in walk for label in o['ends']):
            loose += walk
            continue
        ring = [p for o in walk for p in (o['start'], o['mid'])]
        area = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(ring, ring[1:] + ring[:1]))
        loops.append(walk if area > 0 else [_flipped(o) for o in reversed(walk)])
    return loops, loose


def _aligned(loop, other, old, new):
    """The ways the edges of `loop` can be the edges of `other`, in order round it: [(cost, {i: j})], the best first, one for each edge of
    `other` the comparison starts at."""
    n, m = len(loop), len(other)
    costs = [[_cost(a, b, old, new, False) for b in other] for a in loop]
    ways = []
    for start in range(m):
        table = [[GAP * (i + j) for j in range(m + 1)] for i in range(n + 1)]
        for i in range(1, n + 1):
            row = costs[i - 1]
            for j in range(1, m + 1):
                best = min(table[i - 1][j], table[i][j - 1]) + GAP
                cost = row[(start + j - 1) % m]
                if cost is not None and table[i - 1][j - 1] + cost < best:
                    best = table[i - 1][j - 1] + cost
                table[i][j] = best
        pairs, i, j = {}, n, m
        while i and j:
            cost = costs[i - 1][(start + j - 1) % m]
            if cost is not None and abs(table[i][j] - table[i - 1][j - 1] - cost) < 1e-12:
                i, j = i - 1, j - 1
                pairs[i] = (start + j) % m
            elif abs(table[i][j] - table[i - 1][j] - GAP) < 1e-12:
                i -= 1
            else:
                j -= 1
        ways.append((table[n][m], pairs))
    return sorted(ways, key=lambda way: way[0])


def _one_line(a, b):
    """Both lie on one straight line: two pieces of an edge cut in two, as good one as the other."""
    if a['kind'] != 'line' or b['kind'] != 'line':
        return a['kind'] == b['kind'] and math.dist(a['mid'], b['mid']) < SMALL and a.get('radius') == b.get('radius')      # the far one behind the near one
    u = (a['end'][0] - a['start'][0], a['end'][1] - a['start'][1])
    return all(abs(u[0] * (p[1] - a['start'][1]) - u[1] * (p[0] - a['start'][0])) <= SMALL * math.hypot(*u) for p in (b['start'], b['end']))


def _match(was, now, box=None):
    """{old label: the edge now}, each with the way round of its old one, and the old labels whose edge is not certain."""
    ends = _open_run(was), _open_run(now)
    if all(ends) and not box:      # one open run on each side (a spun outline): closed by a line, it is compared in order as an outline is
        was, now = [*was, ends[0]], [*now, ends[1]]
    old, new = _Frame(was, box), _Frame(now)
    (old_loops, old_loose), (new_loops, new_loose) = _loops(was), _loops(now)
    found, unsure, tried = {}, set(), []
    if max(map(len, old_loops), default=0) * max(map(len, new_loops), default=0) ** 2 > MOST_STEPS:
        old_loose, old_loops = [*old_loose, *(o for loop in old_loops for o in loop)], []
    for i, loop in enumerate(old_loops):
        for j, other in enumerate(new_loops):
            ways = _aligned(loop, other, old, new)
            if ways[0][1]:
                centre = lambda ring: (sum(o['mid'][0] for o in ring) / len(ring), sum(o['mid'][1] for o in ring) / len(ring))
                tried.append((ways[0][0] / max(len(loop), len(other)) + 0.5 * _apart(centre(loop), centre(other), old, new), i, j, ways))
    used_old, used_new = set(), set()
    for _, i, j, ways in sorted(tried, key=lambda row: row[:3]):
        if i in used_old or j in used_new:
            continue
        used_old.add(i)
        used_new.add(j)
        loop, other, (cost, pairs) = old_loops[i], new_loops[j], ways[0]
        for a, b in pairs.items():
            found[loop[a]['label']] = (loop[a], other[b])
            rivals = [way[1].get(a) for way in ways[1:] if way[0] - cost < 0.1 and cost > 1e-5]
            if any(r is not None and r != b and not _one_line(other[r], other[b]) for r in rivals):
                unsure.add(loop[a]['label'])
    # what is on no loop (or on a loop nothing was like): edge by edge, the most alike first
    taken = {b['label'] for _, b in found.values()}
    left = [o for k, loop in enumerate(old_loops) if k not in used_old for o in loop] + [o for o in old_loose if o['label'] not in found]
    free = [o for k, loop in enumerate(new_loops) if k not in used_new for o in loop] + new_loose
    rows = sorted(((cost, a['label'], b['label'], a, b) for a in left for b in free for cost in [_cost(a, b, old, new, True)] if cost is not None and cost <= GAP), key=lambda r: r[:3])
    for cost, a_label, b_label, a, b in rows:
        if a_label in found or b_label in taken:
            continue
        if cost > 1e-5 and any(r[1] == a_label and r[2] != b_label and r[2] not in taken and r[0] - cost < 0.05 and not _one_line(r[4], b) for r in rows):
            unsure.add(a_label)
        along = (a['end'][0] - a['start'][0]) * (b['end'][0] - b['start'][0]) + (a['end'][1] - a['start'][1]) * (b['end'][1] - b['start'][1])
        found[a_label] = (a, b if along >= 0 else _flipped(b))
        taken.add(b_label)
    return {label: pair for label, pair in found.items() if label and pair[1]['label']}, unsure - {''}


def _open_run(shapes):
    """The line that closes the shapes when they are one run from end to end with nothing branching off; None when they are not."""
    at = {}
    for s in shapes:
        for label, spot in zip(s['ends'], (s['start'], s['end'])):
            at.setdefault(label, []).append(spot)
    tips = [label for label, spots in at.items() if len(spots) == 1]
    if len(tips) != 2 or len(at) != len(shapes) + 1 or len(shapes) < 2 or any(len(spots) > 2 for spots in at.values()) or math.dist(at[tips[0]][0], at[tips[1]][0]) < SMALL:
        return None
    a, b = at[tips[1]][0], at[tips[0]][0]
    return {'label': '', 'kind': 'line', 'ends': [tips[1], tips[0]], 'start': a, 'mid': ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), 'end': b, 'others': []}


def _meeting(a, b):
    """Where two straight edges, run on, meet; None when they are not both straight or do not."""
    if a['kind'] != 'line' or b['kind'] != 'line':
        return None
    u, v = (a['end'][0] - a['start'][0], a['end'][1] - a['start'][1]), (b['end'][0] - b['start'][0], b['end'][1] - b['start'][1])
    across = u[0] * v[1] - u[1] * v[0]
    if abs(across) < 1e-6 * math.hypot(*u) * math.hypot(*v):
        return None
    t = ((b['start'][0] - a['start'][0]) * v[1] - (b['start'][1] - a['start'][1]) * v[0]) / across
    return (a['start'][0] + t * u[0], a['start'][1] + t * u[1])


def _number(label):
    return int(label[1:]) if label[1:].isdigit() else 0


def keep_names(rows, name, words, used):
    """The rows with the names the words after `was` gave: (rows, notes, the old names in `used` nothing stands for now, the points written
    for corners the solid no longer has as [(word to keep, place)]). `used`: the names (e2, p3) the rest of the sketch speaks of."""
    was, now = read_memory(words), shapes_of(rows, name)
    box, was = next((s for s in was if s['kind'] == 'box'), None), [s for s in was if s['kind'] != 'box']
    kept_points, was = {s['label'] for s in was if s['kind'] == 'point'}, [s for s in was if s['kind'] != 'point']
    kept_corners, was = [s for s in was if s['kind'] == 'corner'], [s for s in was if s['kind'] != 'corner']
    if not was or not now:
        return rows, [], set(used), []
    found, unsure = _match(was, now, box)
    edge_names = {b['label']: label for label, (_, b) in found.items()}
    # the points: where each old name's edges say it is now
    said, notes, corners = {}, [], []
    for label, (a, b) in found.items():
        spots = [(a['ends'][0], b['ends'][0], b['start'])] + [(a['ends'][1], b['ends'][1], b['end'])] if a['ends'] else []
        if len(a['others']) == len(b['others']):
            spots += [(old, new, None) for (old, _), (new, _) in zip(a['others'], b['others'])]
        for old, new, _ in spots:
            said.setdefault(old, []).append((new, label, b))
    at = {}
    for row in rows:
        t = row.split()
        if t[0] == 'point':
            at[t[1][len(name) + 1:]] = (float(t[2]), float(t[3]))
    both = {}
    for s in was:
        for label in s['ends']:
            both.setdefault(label, []).append(s['label'])
    for s in kept_corners:
        both[s['label']] = list(s['of'])
        if s['label'] in used and all(label in found for label in s['of']):
            said[s['label']] = [(f'corner {label}', label, found[label][1]) for label in s['of']]
    point_names, extra = {}, {}
    for old in sorted(said, key=_number):
        ways = said[old]
        spots = {new for new, _, _ in ways}
        new = ways[0][0]
        sharp = _meeting(ways[0][2], ways[1][2]) if len(spots) == 2 and len(ways) == 2 else None
        if sharp is not None:
            new = next((label for label, p in at.items() if math.dist(p, sharp) < SMALL), None)
        if new is not None and new not in point_names:
            point_names[new] = old
        elif old in used:
            spot = sharp if sharp is not None else at.get(new)
            if spot is None:         # a corner kept from before, whose lines no longer meet
                continue
            extra[old] = spot
            corners.append((f'{old}:corner:{ways[0][1]}:{ways[1][1]}' if sharp is not None else '', spot))
        if old in used and sharp is None and at.get(ways[0][0]) and (len(spots) > 1 or (len(ways) == 1 and len(both.get(old, [])) > 1 and not _same_place(old, was, at[ways[0][0]]))):
            lost = [f'{name}.{label}' for label in both.get(old, [])]
            notes.append(f'{name}.{old} was where {" and ".join(lost)} met, and they no longer do: it is now an end of {name}.{ways[0][1]}. Check what uses it')
    for label in sorted(unsure & ({u for u in used} | {s['label'] for s in was if set(s['ends']) & used}), key=_number):
        notes.append(f'{name}.{label} may now be another edge of the solid: more than one is like the edge it was. Check what uses it')
    # what was not there before gets the numbers after the last
    last = {kind: max([0, *(_number(x) for s in was for x in [s['label'], *s['ends'], *(o for o, _ in s['others'])] if x[:1] == kind), *(_number(s['label']) for s in kept_corners if kind == 'p')]) for kind in 'ep'}
    def numbered(labels, names, kind):
        for label in labels:
            if label not in names:
                last[kind] += 1
                names[label] = f'{kind}{last[kind]}'
    numbered([s['label'] for s in now], edge_names, 'e')
    numbered(at, point_names, 'p')
    new_names = {f'{name}.{a}': f'{name}.{b}' for a, b in [*edge_names.items(), *point_names.items()]}
    out = [' '.join(t if i == 0 else new_names.get(t, t) for i, t in enumerate(row.split())) for row in rows]
    out += [f'point {name}.{old} {p[0]!r} {p[1]!r} fixed' for old, p in extra.items()]
    have = set(edge_names.values()) | set(point_names.values()) | set(extra)
    known = kept_points | {s['label'] for s in kept_corners} | {x for s in was for x in [s['label'], *s['ends'], *(o for o, _ in s['others'])]}
    return out, notes, {u for u in used if u in known and u not in have}, corners


def last_known(words, name, gone, rows, construction=True):
    """The lost names as they were when the statement was written (SK-079): (rows that draw them, the words of `was` to keep for the corners among them). `rows`: what the
    statement gives now, whose names are not given twice."""
    have, out, edges, drawn = {row.split()[1] for row in rows}, [], [], set()

    def point(label, spot):
        full = f'{name}.{label}'
        if spot is not None and full not in have:
            have.add(full)
            out.append(f'point {full} {spot[0]!r} {spot[1]!r} fixed')
        return full
    for s in sorted(read_memory(words), key=lambda s: s['label'] not in gone):      # the lost edges first: they bring their own ends
        if s['kind'] == 'point' and s['label'] in gone:
            point(s['label'], s['spot'])
        if s['kind'] in ('box', 'corner', 'point') or not ({s['label'], *s['ends'], *(label for label, _ in s['others'])} & gone):
            continue
        if s['label'] not in gone:
            for label, spot in zip(s['ends'], (s['start'], s['end'])):
                if label in gone:
                    point(label, spot)
            continue
        full, kind = f'{name}.{s["label"]}', s['kind']
        if kind == 'circle':
            out_row = f'circle {full} {point(s["others"][0][0], s["mid"])} {s["radius"]!r}'
        else:
            # ends the solid still has elsewhere keep their places: the old edge is then drawn between points of its own
            a, b = (point(label if f'{name}.{label}' not in have else f'{label}_was', spot) for label, spot in zip(s['ends'], (s['start'], s['end'])))
            if kind == 'line':
                out_row = f'line {full} {a} {b}'
            else:
                middle = s['others'][len(s['others']) // 2][0] if s['others'] else f'{s["label"]}_mid'
                out_row = f'spline {full} {a} {point(middle if f"{name}.{middle}" not in have and kind != "arc" else f"{middle}_was", s["mid"])} {b}'
                if kind == 'arc' and (centre := _centre(s['start'], s['mid'], s['end'])):
                    turn = (s['mid'][0] - s['start'][0]) * (s['end'][1] - s['mid'][1]) - (s['mid'][1] - s['start'][1]) * (s['end'][0] - s['mid'][0])
                    out[:] = [row for row in out if not row.startswith(f'point {name}.{middle}_was ')]
                    out_row = f'arc {full} {point(middle if f"{name}.{middle}" not in have else f"{middle}_at", centre)} {a} {b}' + ('' if turn > 0 else ' cw')
        out.append(out_row)
        if kind == 'circle':
            out.append(f'dim radius {full} {s["radius"]!r}')
        edges.append(full)
        drawn |= set(out_row.split()[2:])
    if edges and construction:
        out.append('construction ' + ' '.join(edges))
    return out, [f'{words[1][len(name) + 1:]}:point:{_place((float(words[2]), float(words[3])))}' for words in map(str.split, out) if words[0] == 'point' and words[1] not in drawn]


def _centre(a, b, c):
    d = 2 * (a[0] * (b[1] - c[1]) + b[0] * (c[1] - a[1]) + c[0] * (a[1] - b[1]))
    if abs(d) < 1e-18:
        return None
    s = [p[0] * p[0] + p[1] * p[1] for p in (a, b, c)]
    return ((s[0] * (b[1] - c[1]) + s[1] * (c[1] - a[1]) + s[2] * (a[1] - b[1])) / d, (s[0] * (c[0] - b[0]) + s[1] * (a[0] - c[0]) + s[2] * (b[0] - a[0])) / d)


def relabel(rows, name, words, new, lost, gone):
    """The rows with edge `new` (a label) under the name of the lost edge, its ends under that edge's lost ends (the nearer of the two each)."""
    was = next((s for s in read_memory(words) if s['label'] == lost), None)
    now = next(s for s in shapes_of(rows, name) if s['label'] == new)
    if was is None or (was['kind'] == 'circle') != (now['kind'] == 'circle'):
        raise ValueError('kind')
    names = {new: lost}
    if was['ends']:
        turned = math.dist(was['start'], now['start']) + math.dist(was['end'], now['end']) > math.dist(was['start'], now['end']) + math.dist(was['end'], now['start'])
        names.update({b: a for a, b in zip(was['ends'], now['ends'][::-1] if turned else now['ends']) if a in gone})
    elif was['others'][0][0] in gone:
        names[now['others'][0][0]] = was['others'][0][0]
    full = {f'{name}.{a}': f'{name}.{b}' for a, b in names.items()}
    return [' '.join(full.get(word, word) for word in row.split()) for row in rows]


def _same_place(old, was, spot):
    return any(math.dist(s[key], spot) < SMALL for s in was for i, key in enumerate(('start', 'end')) if s['ends'] and s['ends'][i] == old)
