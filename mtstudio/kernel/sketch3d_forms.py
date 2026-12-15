"""The equations of the 3D sketch's later forms (kernel.sketch3d, gap audit SK-108 to SK-110): collinear, symmetric, a point on a spline, tangent to an
edge or a face of a part, and the lengths along a path and along an arc.

Each gives rows of `Dual` numbers that are 0 when the rule is met, as System.equations does for the others. A spline has no formula of its points
here: the curve is made by Open CASCADE at every step, and how it moves with each of its points is measured by moving that point a little."""
from __future__ import annotations

import math

from mtstudio.kernel.sketch import SketchError
from mtstudio.kernel.sketch3d import Dual, _atan2, _cross, _dot, _dual, _length, _plain, _same_way, _scaled, _square_to, _sub

NUDGE = 1e-6      # metres: how far a point of a spline is moved to see what the curve does


# ---------------------------------------------------------------- splines
def _curve(system, name, x, spots=None):
    from mtstudio.kernel.sketch3d import _spline_ways, spline
    sketch = system.sketch
    points = {point: _plain(system.place(point, x)) for point in sketch['points']}
    return spline(spots or [points[p] for p in sketch['edges'][name]['points']], _spline_ways(sketch, name, points))


def _by_its_points(system, name, x, value):
    """`value(curve)` (a list of numbers) as Dual numbers: with what a small move of each free point of the spline does to it."""
    places = [system.place(p, x) for p in system.sketch['edges'][name]['points']]
    spots = [_plain(place) for place in places]
    now = value(_curve(system, name, x, spots))
    out = [Dual(v) for v in now]
    for unknown in {k for place in places for one in place for k in one.d}:
        moved = [[c.v + NUDGE * c.d.get(unknown, 0.0) for c in place] for place in places]
        for one, there in zip(out, value(_curve(system, name, x, moved))):
            one.d[unknown] = (there - one.v) / NUDGE
    return out


def spline_length(system, name, x):
    from OCP.GCPnts import GCPnts_AbscissaPoint
    from OCP.GeomAdaptor import GeomAdaptor_Curve
    return _by_its_points(system, name, x, lambda curve: [GCPnts_AbscissaPoint.Length_s(GeomAdaptor_Curve(curve), 1e-11)])[0]


def spline_foot(system, name, at, x):
    """(the place on the spline nearest `at`, its direction there or None at an end of the spline)."""
    from OCP.GeomAPI import GeomAPI_ProjectPointOnCurve
    from OCP.gp import gp_Pnt, gp_Vec
    curve, spot = _curve(system, name, x), gp_Pnt(*_plain(at))
    first, last = curve.FirstParameter(), curve.LastParameter()
    tool = GeomAPI_ProjectPointOnCurve(spot, curve, first, last)
    rows = [(spot.Distance(curve.Value(t)), t) for t in (first, last)]
    if tool.NbPoints():
        rows.append((tool.LowerDistance() - 1e-12, tool.LowerDistanceParameter()))
    t = min(rows)[1]
    share = (t - first) / (last - first)

    def there(made):
        p = made.Value(made.FirstParameter() + share * (made.LastParameter() - made.FirstParameter()))
        return [p.X(), p.Y(), p.Z()]
    foot = _by_its_points(system, name, x, there)
    if min(share, 1 - share) < 1e-9:
        return foot, None
    point, way = gp_Pnt(), gp_Vec()
    curve.D1(t, point, way)
    return foot, [way.X(), way.Y(), way.Z()]


def on_spline(system, name, at, x):
    foot, way = spline_foot(system, name, at, x)
    gap = _sub(at, foot)
    return gap if way is None else [_dot(gap, axis) for axis in _square_to(way)]


# ---------------------------------------------------------------- lengths along the path
def _roundings(system):
    """The corners the fillets round, as corner_arcs takes them: [((line, end), (line, end), radius)]."""
    sketch, joints = system.sketch, {}
    asked = {fillet['at']: fillet['radius'] for fillet in sketch['fillets'] if fillet['at'] is not None}
    every = next((fillet['radius'] for fillet in sketch['fillets'] if fillet['at'] is None), None)
    for name in sketch['order']:
        for end in (0, 1):
            joints.setdefault(sketch['same'][sketch['edges'][name]['ends'][end]], []).append((name, end))
    return [(*meet, asked.get(joint, every)) for joint, meet in joints.items() if asked.get(joint, every) and len(meet) == 2 and meet[0][0] != meet[1][0]
            and all(sketch['edges'][name]['kind'] == 'line' for name, _ in meet)]


def arc_length(system, thing, x):
    a, m, b = (system.place(name, x) for name in thing['points'])
    one, two = _sub(a, m), _sub(b, m)
    return system.radius(thing, x) * (math.pi - _atan2(_length(_cross(one, two)), _dot(one, two))) * 2.0      # the angle at the middle is half of what is left of the circle


def path_length(system, of, x):
    """The lengths of the named edges, with their rounded corners as they are rounded: the bend itself counts where both its lines are named."""
    names, total = {thing['name'] for thing in of}, Dual(0.0)
    for thing in of:
        total = total + (arc_length(system, thing, x) if thing['t'] == 'arc' else spline_length(system, thing['name'], x) if thing['t'] == 'spline' else _length(system.way(thing, x)))
    for (one, end), (two, other), radius in _roundings(system):
        if one not in names and two not in names:
            continue
        ways = []
        for name, at in ((one, end), (two, other)):
            ends = system.sketch['edges'][name]['ends']
            ways.append(_sub(system.place(ends[1 - at], x), system.place(ends[at], x)))
        over, along = _length(_cross(*ways)), _dot(*ways)
        if over.v < 1e-12 * _length(ways[0]).v * _length(ways[1]).v or not over.v:      # straight on: no corner
            continue
        back = (_length(ways[0]) * _length(ways[1]) + along) / over * radius
        total = total - back * ((one in names) + (two in names))
        if one in names and two in names:
            total = total + (math.pi - _atan2(over, along)) * radius
    return total


# ---------------------------------------------------------------- relations
def off(system, at, thing, x):
    """How far the place `at` is from a line, an axis or a plane, in parts that are 0 on it."""
    if thing['t'] == 'plane':
        return [_dot(_sub(at, thing['origin']), thing['way'])]
    way = _scaled(system.way(thing, x))
    gap = _sub(at, system.place(thing['points'][0], x) if thing['t'] == 'line' else thing['origin'])
    return [_dot(_cross(way, gap), axis) for axis in _square_to(_plain(way))]


def collinear(system, of, x):
    """Both ends of one line on the other; an end they share is on it already."""
    one, two = of if of[1]['t'] == 'line' else of[::-1]
    same = system.sketch['same']
    mine = {same[name] for name in one['points']} if one['t'] == 'line' else set()
    return [part for name in two['points'] if same[name] not in mine for part in off(system, system.place(name, x), one, x)]


def pairs_of(sketch, one, two, mirror):
    """Which points of two things are mirror images: as they are drawn, or the other way round when that is nearer."""
    if one['t'] == 'point':
        return [(one['name'], two['name'])]
    points = sketch['points']
    if mirror['t'] == 'line':
        origin, end = (points[name] for name in mirror['points'])
        way = [b - a for a, b in zip(origin, end)]
    else:
        origin, way = mirror['origin'], mirror['way']
    size = math.hypot(*way) or 1.0
    way = [c / size for c in way]

    def image(p):
        gap = [a - b for a, b in zip(p, origin)]
        along = sum(a * b for a, b in zip(gap, way))
        return [a - 2 * along * w for a, w in zip(p, way)] if mirror['t'] == 'plane' else [o + 2 * along * w - g for o, w, g in zip(origin, way, gap)]
    miss = lambda others: sum(math.dist(image(points[p]), points[q]) for p, q in zip(one['points'], others))
    return list(zip(one['points'], min((two['points'], two['points'][::-1]), key=miss)))


def symmetric(system, pairs, mirror, x):
    """Each pair: its middle on the mirror, and the way from one to the other square to it (a plane) or to the line."""
    rows, same = [], system.sketch['same']
    for p, q in dict.fromkeys(pairs):
        a, b = system.place(p, x), system.place(q, x)
        if same[p] == same[q]:      # one point: it lies on the mirror
            rows += off(system, a, mirror, x)
            continue
        rows += off(system, [(u + v) * 0.5 for u, v in zip(a, b)], mirror, x)
        gap, way = _sub(b, a), _scaled(system.way(mirror, x)) if mirror['t'] == 'line' else mirror['way']
        rows += [_dot(gap, axis) for axis in _square_to(way)] if mirror['t'] == 'plane' else [_dot(gap, way)]
    return rows


def way_at(system, thing, at):
    """The direction of an axis, or of a curved edge of a part where `at` is on it, with how it turns as `at` moves along."""
    if 'nearest' not in thing:
        return thing['way']
    foot, way = thing['nearest'](_plain(at))
    size = math.hypot(*way) or 1.0
    way, step = [c / size for c in way], 1e-5
    ahead = thing['nearest']([a + step * w for a, w in zip(foot, way)])[1]
    size = math.hypot(*ahead) or 1.0
    along = _dot(_sub(at, _plain(at)), way)      # 0 here: only how it changes counts
    return [_dual(w) + along * ((b / size - w) / step) for w, b in zip(way, ahead)]


def end_on(sketch, edge, link, where):
    """The end of an edge that touches an edge of the part: the one a relation or a corner puts there, else the nearer one. (its name, held already)."""
    same, ends = sketch['same'], sketch['edges'][edge['name']]['ends']
    for rule in sketch['rules']:
        if rule['kind'] in ('online', 'midpoint') and rule['of'][1:] == [link['name']]:
            held = next((name for name in ends if same[name] == same.get(rule['of'][0])), None)
            if held:
                return held, True

    def far(name):
        p = sketch['points'][name]
        if link['t'] == 'plane':
            return abs(sum((a - b) * c for a, b, c in zip(p, link['origin'], link['way'])))
        return math.dist(p, link['nearest'](p)[0]) if 'nearest' in link else math.hypot(*_plain(_cross(_sub(p, link['origin']), link['way'])))
    if ends[0] == ends[1]:
        raise SketchError(f'{where}: {edge["name"]} is closed, so it has no end to run on from {link["name"]}')
    return min(ends, key=far), False


def facing(thing, at):
    """The way a face points where `at` is on it, with how it turns as `at` moves."""
    if 'nearest' not in thing:
        return [_dual(c) for c in thing['way']]
    spot, step = _plain(at), 1e-5
    here = thing['nearest'](spot)[1]
    out = [_dual(c) for c in here]
    for i in range(3):
        if at[i].d:
            there = thing['nearest']([c + step * (k == i) for k, c in enumerate(spot)])[1]
            out = [one + (at[i] - spot[i]) * ((b - a) / step) for one, a, b in zip(out, here, there)]
    return out


def touch_place(link, a, b):
    """Where along the line through a and b (0 at a, 1 at b) it comes nearest to a curved face, or goes deepest in it: there it runs along the face."""
    way = [q - p for p, q in zip(a, b)]
    size = math.hypot(*way)
    if size < 1e-12:
        return 0.0

    def lean(s):
        foot, out = link['nearest']([p + s * w for p, w in zip(a, way)])
        gap = [p + s * w - f for p, w, f in zip(a, way, foot)]
        return sum(n * w for n, w in zip(out, way)) / size, abs(sum(g * n for g, n in zip(gap, out)))
    middle = sum((o - p) * w for o, p, w in zip(link['origin'], a, way)) / size ** 2
    reach = max(1.0, math.dist(link['origin'], [p + middle * w for p, w in zip(a, way)]) / size)
    spots = sorted({0.0, 0.5, 1.0, *(middle + k * reach * sign for k in (0.0, 0.03, 0.1, 0.3, 1.0, 3.0) for sign in (1, -1))})
    seen = [(s, *lean(s)) for s in spots]
    if max(abs(row[1]) for row in seen) < 1e-9:      # along the face all the way
        return 0.5
    turns = [(one, two) for one, two in zip(seen, seen[1:]) if one[1] == 0.0 or one[1] * two[1] < 0.0]
    if not turns:
        return min(seen, key=lambda row: abs(row[1]))[0]
    (low, at_low, _), (high, at_high, _) = min(turns, key=lambda pair: min(pair[0][2], pair[1][2]))
    for _ in range(40):
        if at_low == 0.0 or high - low < 1e-12:
            break
        s = (low + high) / 2
        lies = lean(s)[0]
        low, at_low, high, at_high = (low, at_low, s, lies) if lies * at_low < 0 else (s, lies, high, at_high)
    return low


def touch(system, line, link, x):
    """A line that touches a curved face: where it runs along the face, its distance from it is 0."""
    a, b = (system.place(name, x) for name in line['points'])
    s = touch_place(link, _plain(a), _plain(b))
    at = [p + (q - p) * s for p, q in zip(a, b)]
    foot, way = link['nearest'](_plain(at))
    return [_dot(_sub(at, foot), way)]


def touch_notes(sketch, points):
    """A line that touches its face past the border of the face, or past its own end: the rule holds it to the whole of both."""
    out = []
    for rule in sketch['rules']:
        if rule['kind'] != 'tangent' or not rule.get('link') or rule['things'][1]['t'] not in FACES:
            continue
        edge, link = rule['things']
        if not rule.get('touch'):
            at = points[rule['at']]
        else:
            a, b = (points[name] for name in edge['points'])
            s = touch_place(link, a, b)
            if not -1e-6 <= s <= 1 + 1e-6:
                out.append(f'{edge["name"]} would touch {link["name"]} only past its own end')
                continue
            at = [p + s * (q - p) for p, q in zip(a, b)]
        found = sketch['links'].get(link['name'])
        gap = found['away'](at) if found else 0.0
        if gap > 1e-5 and not rule['held']:
            out.append(f'{edge["name"]} touches {link["name"]} {gap * 1000:.3g} mm outside the face')
    return out


FACES = ('plane', 'surface')


def tangent(system, rule, x):
    """An edge of the sketch that runs on smoothly from an edge or a face of the part: its end lies on it and it leaves along it. A line can touch a
    curved face anywhere along itself."""
    edge, link = rule['things']
    if rule.get('touch'):
        return touch(system, edge, link, x)
    at = system.place(rule['at'], x)
    rows = [] if rule['held'] else system.parts(rule['at'], link, x)
    if edge['t'] == 'spline':      # a spline takes the direction when it is drawn
        return rows
    if link['t'] in FACES:
        return rows + [_dot(_scaled(system.leaving(edge, system.sketch['same'][rule['at']], x)), facing(link, at))]
    return rows + _same_way(system.leaving(edge, system.sketch['same'][rule['at']], x), way_at(system, link, at))


def spline_way(sketch, link, at, ahead):
    """The direction a spline leaves a face in: along the face, as near as can be to the way it runs (`ahead`)."""
    way = link['nearest'](at)[1] if 'nearest' in link else link['way']
    lift = sum(a * b for a, b in zip(ahead, way))
    along = [a - lift * b for a, b in zip(ahead, way)]
    return along if math.hypot(*along) > 1e-9 * math.hypot(*ahead) else list(_square_to(way)[0])


def _on_face(sketch, edge, link):
    """The end of a line that is held on the face: by a relation, or because it is a place of the part on it."""
    end, held = end_on(sketch, edge, link, '')
    if held:
        return end
    for name in sketch['edges'][edge['name']]['ends']:
        if name in sketch['links'] and math.dist(sketch['points'][name], link['nearest'](sketch['points'][name])[0]) < 1e-7:
            return name
    return None


def check(sketch, rule, word, things, kinds, where):
    """What the rules of this module cannot take, and what they work out once. True when the rule is one of them."""
    names = [thing['name'] for thing in things]
    if word == 'symmetric':
        if kinds[0] != kinds[1]:
            raise SketchError(f'{where}: symmetric takes two points, two lines, two arcs or two splines, then the plane or line between them')
        if kinds[0] == 'spline' and len(things[0]['points']) != len(things[1]['points']):
            raise SketchError(f'{where}: {names[0]} and {names[1]} go through different numbers of points')
        rule['pairs'] = pairs_of(sketch, *things)
        return True
    if word == 'tangent' and any(kind in ('axis', 'curve', *FACES) for kind in kinds):
        if kinds[0] in ('axis', 'curve', *FACES):
            things = rule['things'] = things[::-1]
        edge, link = things
        if edge['t'] not in ('line', 'arc', 'spline'):
            raise SketchError(f'{where}: name a line, an arc or a spline of this sketch and an edge or a face of the part')
        if edge['t'] == 'line' and link['t'] == 'plane':
            raise SketchError(f'{where}: {edge["name"]} is straight and {link["name"]} is flat. Put both ends of {edge["name"]} on {link["name"]} with online')
        if edge['t'] == 'line' and link['t'] == 'surface':
            end = _on_face(sketch, edge, link)
            rule.update(link=True, at=end, held=end is not None, touch=end is None)      # an end on the face is where it touches
            return True
        if edge['t'] == 'line' and link['t'] == 'axis':
            raise SketchError(f'{where}: {edge["name"]} and {link["name"]} are both straight. Use collinear')
        rule['at'], rule['held'] = end_on(sketch, edge, link, where)
        rule['link'] = True
        return True
    return word == 'collinear'
