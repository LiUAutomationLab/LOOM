"""Relations to a curve that is not a line or a circle: an ellipse, a spline through points, a control-point spline, a conic
(sketching gaps 2026-12-13: SK-058 tangent, SK-059 smooth and curvature with a spline through points, SK-060 flow, SK-061 a point on an
ellipse, SK-062 lengths and middles of curves, SK-063 perpendicular, SK-064 an ellipse's axes).

Two ways a curve meets another edge:

    at a shared end     a spline through points follows the other edge there: its direction at that point is the other edge's, worked out with
                        every step of the solve, and its points stay where they are (as Fusion does). Nothing is added to the solve. Where
                        the spline has a handle of its own at that point, or two splines would each wait for the other, the directions are
                        held equal by an equation instead, and the solve moves points.
    somewhere between   the place where the two run the same way (the contact) is found anew with every step, starting from the place it had in
                        the drawing; the gap there, square to both, is nothing.

Every function here works on plain (u, v) places in metres."""
from __future__ import annotations

import math

CURVED = ('spline', 'bspline', 'conic')
BENT = (*CURVED, 'ellipse')
QUADRANTS = {'right': (1, 0), 'top': (0, 1), 'left': (-1, 0), 'bottom': (0, -1)}      # in the ellipse's own frame: along A, then along B
AXES = {'major': ('left', 'right'), 'minor': ('bottom', 'top')}
CONTACT_SAMPLES = 48
_KEPT: dict = {}      # curves made lately: one residual asks for the same one several times


def _unit(d):
    n = math.hypot(*d) or 1e-15
    return d[0] / n, d[1] / n


def _cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1]


# ------------------------------------------------------------------ the curves
class Curve:
    """A curve read at t from 0 to 1: `at(t)` is [place, first, second, third derivative]. An ellipse goes once round; a circle or an arc is
    its whole circle (an arc is touched on the circle it lies on, as two arcs are)."""

    def __init__(self, edge, points, radius=None):
        kind = edge['kind']
        self.closed = kind in ('ellipse', 'circle', 'arc') or bool(edge.get('closed'))
        self.round = None
        if kind == 'ellipse':
            c, (a, b, turn) = points[edge['center']], edge['shape']
            self.round = (c, a, b, math.cos(turn), math.sin(turn))
        elif kind in ('circle', 'arc'):
            self.round = (points[edge['center']], radius, radius, 1.0, 0.0)
        else:
            handles, bends = handles_of(edge, points), bends_of(edge, points)
            key = (kind, tuple(tuple(points[n]) for n in edge['points']), tuple(sorted(handles.items())), tuple(sorted(bends.items())), tuple(sorted((edge.get('pulls') or {}).items())), self.closed,
                   edge.get('degree'), tuple(edge.get('knots') or ()), tuple(sorted((edge.get('weights') or {}).items())), edge.get('rho_value'))
            self.curve = _KEPT.get(key)
            if self.curve is None:
                if len(_KEPT) > 64:
                    _KEPT.clear()
                self.curve = _KEPT[key] = _occ_curve(edge, points, handles, bends)
            self.first, self.span = self.curve.FirstParameter(), self.curve.LastParameter() - self.curve.FirstParameter()

    def at(self, t):
        if self.round:
            c, a, b, cos, sin = self.round
            turn, w = 2 * math.pi * t, 2 * math.pi
            x, y = math.cos(turn), math.sin(turn)
            put = lambda p, q: (a * p * cos - b * q * sin, a * p * sin + b * q * cos)
            spot = put(x, y)
            return [(c[0] + spot[0], c[1] + spot[1]), tuple(v * w for v in put(-y, x)), tuple(v * w * w for v in put(-x, -y)), tuple(v * w ** 3 for v in put(y, -x))]
        from OCP.gp import gp_Pnt, gp_Vec
        t = t % 1.0 if self.closed and not 0 <= t <= 1 else min(1.0, max(0.0, t))
        p, d1, d2, d3 = gp_Pnt(), gp_Vec(), gp_Vec(), gp_Vec()
        self.curve.D3(self.first + self.span * t, p, d1, d2, d3)
        s = self.span
        return [(p.X(), p.Y()), (d1.X() * s, d1.Y() * s), (d2.X() * s * s, d2.Y() * s * s), (d3.X() * s ** 3, d3.Y() * s ** 3)]

    def kept(self, t):
        return t % 1.0 if self.closed else min(1.0, max(0.0, t))

    def length(self, until=1.0):
        """The length from the start to t = `until`, by Gauss' rule on 32 pieces (exact to a nanometre on anything a sketch holds)."""
        total, pieces = 0.0, 32
        for i in range(pieces):
            for x, w in ((-0.7745966692414834, 5 / 9), (0.0, 8 / 9), (0.7745966692414834, 5 / 9)):
                total += w * math.hypot(*self.at(until * (i + (1 + x) / 2) / pieces)[1])
        return total * until / pieces / 2

    def halfway(self):
        """The place half the length along."""
        half, t = self.length() / 2, 0.5
        for _ in range(30):
            spot = self.at(t)
            step = (self.length(t) - half) / (math.hypot(*spot[1]) or 1e-15)
            t = min(1.0, max(0.0, t - step))
            if abs(step) < 1e-14:
                break
        return self.at(t)[0]


def _occ_curve(edge, points, handles, bends):
    if edge['kind'] == 'spline':
        from mtstudio.kernel.sketch import _spline_curve
        return _spline_curve([(*points[n], 0.0) for n in edge['points']], edge['closed'], handles, edge.get('pulls'), bends)
    from mtstudio.kernel.sketch_more import bspline_segment, curve_data, occ_bspline
    poles, weights, knots, mults, degree = curve_data(edge, points)
    return occ_bspline(bspline_segment([(*p, 0.0) for p in poles], weights, knots, mults, degree))


# ------------------------------------------------------------------ a spline that follows the edge it runs on from
def handles_of(edge, points):
    """A spline's directions at its points, {index: angle}: the handles written, and those it takes from the edges it follows."""
    if not edge.get('follows') and not edge.get('mirror_of'):
        return dict(edge.get('handles') or {})
    out = dict(edge.get('own_handles') or {})
    if edge.get('mirror_of'):      # the mirror image of another spline: its directions, turned over the line
        other, line, reverse = edge['mirror_of']
        a, b = (points[n] for n in line)
        turn, last = 2 * math.atan2(b[1] - a[1], b[0] - a[0]), len(edge['points']) - 1 - (1 if edge['closed'] else 0)
        for index, angle in handles_of(other, points).items():
            out.setdefault(last - index if reverse else index, turn - angle + (math.pi if reverse else 0.0))
    for index, row in (edge.get('follows') or {}).items():
        if row['sign']:
            d = direction_at(row['other'], row['at'], points)
            out[index] = math.atan2(d[1] * row['sign'], d[0] * row['sign'])
    return out


def bends_of(edge, points):
    """The curvature a spline takes at its ends from the edges it follows, {0 (its start) or 1 (its end): (curvature, the rate it changes at or
    None)}, both as read leaving that end."""
    if not edge.get('follows') and not edge.get('mirror_of'):
        return dict(edge.get('bends') or {})
    out = {}
    if edge.get('mirror_of'):
        other, _, reverse = edge['mirror_of']
        out = {1 - end if reverse else end: (-bend, None if rate is None else -rate) for end, (bend, rate) in bends_of(other, points).items()}
    for index, row in (edge.get('follows') or {}).items():
        if row['level'] > 1:
            _, bend, rate = end_frame(row['other'], row['at'], points)
            out[0 if index == 0 else 1] = (-bend, rate if row['level'] > 2 else None)
    return out


def handle_length(length, where):
    """A handle's length as a spline's `pulls` holds it (DM-020): ('length', metres, read on the run after the point: True, or before it). A spline's
    last point has only the run before it."""
    if not (length > 0 and math.isfinite(length)):
        from mtstudio.kernel.sketch import SketchError
        raise SketchError(f'{where}: the length of a handle is above 0')
    return ('length', length, True)


def bent_end(curve, start, bend, rate):
    """The spline (an OCC curve) with its curvature at one end set, and the rate that changes at when `rate` is a number. Its first span is cut
    in three (four), so only that span changes: every point it goes through, its direction there and all the rest stay."""
    from OCP.gp import gp_Pnt
    curve = curve.Copy()
    if curve.Degree() < 3:
        curve.IncreaseDegree(3)
    if not start:
        curve.Reverse()
    first, span = curve.Knot(1), curve.Knot(2) - curve.Knot(1)
    cuts = 2 if rate is None else 3
    for i in range(1, cuts + 1):
        curve.InsertKnot(first + span * i / (cuts + 1), 1, 1e-15, False)
    u = [curve.Knot(i) - first for i in (2, 3, 4)]
    pole = lambda i: (curve.Pole(i).X(), curve.Pole(i).Y())
    p0, p1, p2, p3 = (pole(i) for i in (1, 2, 3, 4)) if curve.NbPoles() > 3 else (*(pole(i) for i in (1, 2, 3)), None)
    v = tuple(3 * (b - a) / u[0] for a, b in zip(p0, p1))
    plain = tuple(2 * (3 * (c - b) / u[1] - d) / u[0] for b, c, d in zip(p1, p2, v))
    speed2 = _dot(v, v) or 1e-30
    along, across = _dot(v, plain) / speed2, bend * math.sqrt(speed2)      # the part along the curve is kept; square to it, the curvature wanted
    a = (along * v[0] - across * v[1], along * v[1] + across * v[0])
    q1 = tuple(v[i] + a[i] * u[0] / 2 for i in (0, 1))
    new = tuple(p1[i] + u[1] / 3 * q1[i] for i in (0, 1))
    curve.SetPole(3, gp_Pnt(*new, 0.0))
    if rate is not None:
        q_old, r_old = tuple(3 * (c - b) / u[1] for b, c in zip(p1, p2)), plain
        q2 = tuple(3 * (d - c) / u[2] for c, d in zip(p2, p3))
        jerk = tuple((2 * (q2[i] - q_old[i]) / u[1] - r_old[i]) / u[0] for i in (0, 1))
        wanted = speed2 * speed2 * (rate + 3 * _cross(v, a) * _dot(v, a) / speed2 ** 3)
        keep, turn = _dot(v, jerk) / speed2, wanted / speed2
        j = (keep * v[0] - turn * v[1], keep * v[1] + turn * v[0])
        q2 = tuple(q1[i] + u[1] / 2 * (a[i] + j[i] * u[0]) for i in (0, 1))
        curve.SetPole(4, gp_Pnt(*(new[i] + u[2] / 3 * q2[i] for i in (0, 1)), 0.0))
    if not start:
        curve.Reverse()
    return curve


def direction_at(edge, at, points, radius=None):
    """The unit direction an edge has at point `at`: the way it leaves there when that is one of its ends, else the way it runs at the place
    nearest the point."""
    from mtstudio.kernel.sketch_more import leaving_frame
    kind = edge['kind']
    if at in (edge.get('points') or [])[:1] + (edge.get('points') or [])[-1:] and kind != 'spline':
        return leaving_frame(edge, at, points)[0]
    if kind in ('line', 'axis'):
        a, b = (points[n] for n in edge['points'])
        return _unit((b[0] - a[0], b[1] - a[1]))
    p = points[at]
    if kind in ('circle', 'arc'):
        c = points[edge['center']]
        return _unit((c[1] - p[1], p[0] - c[0]))
    if kind == 'ellipse':
        c, (a, b, turn) = points[edge['center']], edge['shape']
        cos, sin = math.cos(turn), math.sin(turn)
        x, y = (p[0] - c[0]) * cos + (p[1] - c[1]) * sin, -(p[0] - c[0]) * sin + (p[1] - c[1]) * cos
        dx, dy = -y / (b * b), x / (a * a)
        return _unit((dx * cos - dy * sin, dx * sin + dy * cos))
    if kind == 'spline' and at in edge['points']:
        index = edge['points'].index(at)
        curve = Curve(edge, points)
        spots = [points[n] for n in edge['points']]
        runs = [math.dist(a, b) for a, b in zip(spots, spots[1:])]
        t = sum(runs[:index]) / (sum(runs) or 1e-15)      # the kernel spaces a spline's points by the distance between them
        d = _unit(curve.at(t)[1])
        return (-d[0], -d[1]) if index == len(spots) - 1 and not edge['closed'] else d
    from mtstudio.kernel.sketch import _curve_foot
    return _unit(_curve_foot(edge, points, p)[1])


def _waits_on(edge, other, seen=None):
    """`other` takes a direction from `edge`, at once or by way of others: it cannot also give one."""
    seen = seen or set()
    if other is edge:
        return True
    if other['name'] in seen:
        return False
    gives = [row['other'] for row in (other.get('follows') or {}).values()] + ([other['mirror_of'][0]] if other.get('mirror_of') else [])
    return any(_waits_on(edge, one, seen | {other['name']}) for one in gives)


def mirror(edge, other, line, reverse):
    """Let spline `edge` be the mirror image of spline `other` in its directions too (its points are held by `symmetric`). '' or why it cannot."""
    if edge['kind'] != 'spline':
        return ''
    if edge.get('handles') or edge.get('follows'):
        return f'{edge["name"]} has a direction of its own at one of its points. Remove its handle, or name {edge["name"]} first'
    if _waits_on(edge, other):
        return f'{other["name"]} takes its direction from {edge["name"]}. Name {edge["name"]} first'
    last = len(edge['points']) - 1 - (1 if edge['closed'] else 0)
    edge['mirror_of'], edge['own_handles'] = (other, list(line), reverse), {}
    if other.get('pulls'):
        edge['pulls'] = {last - index if reverse else index: (*pull[:2], not pull[2]) if reverse and isinstance(pull, tuple) else pull for index, pull in other['pulls'].items()}
    return ''


def follow(edge, other, at, points, level=1):
    """Let spline `edge` take from `other`, at its point `at`, its direction (level 1), its curvature too (2) and the rate that changes at (3).
    'all' when it does; 'bend' when its direction is its own there (a handle) and only the rest is taken; '' when it cannot."""
    if edge['kind'] != 'spline' or at not in edge['points'] or _waits_on(edge, other):
        return ''
    index, last = edge['points'].index(at), len(edge['points']) - 1
    before = (edge.get('follows') or {}).get(index)
    if before:
        if before['other'] is not other:
            return ''
        before['level'] = max(before['level'], level)
        return 'all' if before['sign'] else 'bend'
    if level > 1 and (edge['closed'] or index not in (0, last)):
        return ''
    ends = (other.get('points') or [])[:1] + (other.get('points') or [])[-1:]
    if index in (edge.get('handles') or {}):
        if level == 1:
            return ''
        sign = 0.0
    elif at in ends and not edge['closed'] and index in (0, last) and other['kind'] not in ('circle', 'ellipse') and not other.get('closed'):
        sign = -1.0 if index == 0 else 1.0      # on past the joint, the way the other edge came
    else:
        try:
            drawn, wanted = direction_at(edge, at, points), direction_at(other, at, points)
        except (KeyError, ValueError):
            return ''
        sign = 1.0 if _dot(drawn, wanted) >= 0 else -1.0
        if index == last and not edge['closed']:
            sign = -sign                        # drawn from the end backwards; a handle points forwards
    edge.setdefault('own_handles', dict(edge.get('handles') or {}))
    edge.setdefault('follows', {})[index] = {'other': other, 'at': at, 'sign': sign, 'level': level}
    return 'all' if sign else 'bend'


def settle_handles(edges, points):
    """Write the directions the splines took into their handles, once the points are solved: what is drawn and built reads those."""
    for edge in edges.values():
        if edge.get('follows') or edge.get('mirror_of'):
            edge['handles'], edge['bends'] = handles_of(edge, points), bends_of(edge, points)


def points_behind(edge, seen=()):
    """The names of every point an edge's shape depends on: its own, and those of the edges it follows."""
    out = [*(edge.get('points') or []), *([edge['center']] if 'center' in edge else [])]
    for row in (edge.get('follows') or {}).values():
        if row['other']['name'] not in seen:
            out += points_behind(row['other'], (*seen, edge['name'])) + [row['at']]
    if edge.get('mirror_of') and edge['mirror_of'][0]['name'] not in seen:
        out += points_behind(edge['mirror_of'][0], (*seen, edge['name'])) + edge['mirror_of'][1]
    return list(dict.fromkeys(out))


# ------------------------------------------------------------------ frames at a shared end: direction, curvature, how fast it changes
def end_frame(edge, at, points):
    """(the unit direction an edge leaves its end `at` in, its signed curvature there, the rate that changes per metre), for travel away from there."""
    from mtstudio.kernel.sketch_more import leaving_frame
    if edge['kind'] in ('line', 'axis', 'arc'):
        return (*leaving_frame(edge, at, points), 0.0)
    curve = Curve(edge, points)
    first = at == edge['points'][0]
    _, v, a, j = curve.at(0.0 if first else 1.0)
    if not first:
        v, j = (-v[0], -v[1]), (-j[0], -j[1])
    speed = math.hypot(*v) or 1e-15
    bend = _cross(v, a) / speed ** 3
    rate = (_cross(v, j) / speed ** 3 - 3 * _cross(v, a) * _dot(v, a) / speed ** 5) / speed
    return _unit(v), bend, rate


# ------------------------------------------------------------------ contact
def _roots(value, closed, count):
    """Where `value(t)` changes sign for t from 0 to 1, refined."""
    spots = [value(i / count) for i in range(count + 1)]
    out = []
    for i in range(count):
        if spots[i] == 0:
            out.append(i / count)
        elif spots[i] * spots[i + 1] < 0:
            low, high, at_low = i / count, (i + 1) / count, spots[i]
            for _ in range(50):
                middle = (low + high) / 2
                now = value(middle)
                if now * at_low > 0:
                    low = middle
                else:
                    high = middle
            out.append((low + high) / 2)
    if spots[-1] == 0 and not closed:
        out.append(1.0)
    return out


def _settled(curve, t, value):
    """Newton from t on value(t) -> (f, f'): the root near t, or None when there is none on the curve."""
    for _ in range(40):
        f, slope = value(t)
        if abs(slope) < 1e-300:
            return None
        step = max(-0.05, min(0.05, f / slope))
        t -= step
        if not curve.closed and not -1e-9 <= t <= 1 + 1e-9:
            return None
        if abs(step) < 1e-15:
            break
    return t


class Contact:
    """Two edges that touch between their ends. `gap(points, radii)` is nothing when they do: the distance between them, square to both, at the
    place where they run the same way; `other` is a line, a circle or arc, or another curve."""

    def __init__(self, edge, other, points, radii):
        self.edge, self.other = edge, other
        self.guess = self._first(points, radii)

    def _make(self, points, radii):
        curve = Curve(self.edge, points, radii.get(self.edge['name']))
        kind = self.other['kind']
        if kind in ('line', 'axis'):
            a, b = (points[n] for n in self.other['points'])
            return curve, 'line', (a, _unit((b[0] - a[0], b[1] - a[1])))
        if kind in ('circle', 'arc'):
            return curve, 'round', (points[self.other['center']], radii[self.other['name']])
        return curve, 'curve', Curve(self.other, points)

    @staticmethod
    def _turning(kind, what, spot):
        """(f, f') of what is nothing where the curve runs as the line does, or square to the circle's radius."""
        p, d, dd, _ = spot
        if kind == 'line':
            return _cross(what[1], d), _cross(what[1], dd)
        r = (p[0] - what[0][0], p[1] - what[0][1])
        return _dot(r, d), _dot(d, d) + _dot(r, dd)

    @staticmethod
    def _apart(kind, what, p):
        if kind == 'line':
            return _cross(what[1], (p[0] - what[0][0], p[1] - what[0][1]))
        return math.dist(p, what[0]) - what[1]

    def _first(self, points, radii):
        curve, kind, what = self._make(points, radii)
        count = CONTACT_SAMPLES if curve.round else max(CONTACT_SAMPLES, 12 * len(self.edge['points']))
        if kind != 'curve':
            found = _roots(lambda t: self._turning(kind, what, curve.at(t))[0], curve.closed, count)
            reach = lambda t: 0.0
            if kind == 'line' and self.other['kind'] == 'line':      # of two places as near, the one beside the line as drawn
                a, b = (points[n] for n in self.other['points'])
                size = math.dist(a, b) or 1e-15
                def reach(t):
                    along = _dot((curve.at(t)[0][0] - a[0], curve.at(t)[0][1] - a[1]), what[1])
                    return max(0.0, -along, along - size)
            return min(found, key=lambda t: abs(self._apart(kind, what, curve.at(t)[0])) + reach(t), default=None)
        mine, its = [curve.at(i / count) for i in range(count)], [what.at(i / count) for i in range(count)]
        size = max(math.dist(p[0], q[0]) for p in mine[::4] for q in its[::4]) or 1.0
        rows = sorted((math.dist(p[0], q[0]) + size * abs(_cross(_unit(p[1]), _unit(q[1]))), i, j) for i, p in enumerate(mine) for j, q in enumerate(its))
        best = None
        for _, i, j in rows[:12]:
            found = self._pair(curve, what, i / count, j / count)
            if found and (best is None or abs(found[2]) < abs(best[2]) - 1e-12):
                best = found
        return best and best[:2]

    @staticmethod
    def _pair(curve, what, t, s):
        """Newton on both: the two run the same way, and the line between them is square to that. (t, s, the gap) or None."""
        for _ in range(60):
            p, d, dd, _ = curve.at(t)
            q, e, ee, _ = what.at(s)
            r = (p[0] - q[0], p[1] - q[1])
            f, g = _cross(d, e), _dot(r, d)
            ft, fs, gt, gs = _cross(dd, e), _cross(d, ee), _dot(d, d) + _dot(r, dd), -_dot(e, d)
            det = ft * gs - fs * gt
            if abs(det) < 1e-300:
                return None
            dt, ds = (f * gs - fs * g) / det, (ft * g - f * gt) / det
            scale = max(1.0, abs(dt) / 0.05, abs(ds) / 0.05)
            t, s = t - dt / scale, s - ds / scale
            if any(not c.closed and not -1e-9 <= at <= 1 + 1e-9 for c, at in ((curve, t), (what, s))):
                return None
            if abs(dt) + abs(ds) < 1e-14:
                break
        else:
            return None
        p, d = curve.at(t)[:2]
        q = what.at(s)[0]
        return t, s, _cross(_unit(d), (q[0] - p[0], q[1] - p[1]))

    def gap(self, points, radii, keep=False):
        curve, kind, what = self._make(points, radii)
        if self.guess is None and keep:
            self.guess = self._first(points, radii)
        if kind == 'curve':
            found = self.guess and self._pair(curve, what, *self.guess)
            if found:
                if keep:
                    self.guess = (curve.kept(found[0]), what.kept(found[1]))
                return found[2]
            count = 24      # nowhere the same way: the nearest the two come to it, so the solve has somewhere to go
            return min(math.dist(p[0], q[0]) + 0.01 * abs(_cross(_unit(p[1]), _unit(q[1]))) for p in (curve.at(i / count) for i in range(count + 1)) for q in (what.at(i / count) for i in range(count + 1)))
        t = None if self.guess is None else _settled(curve, self.guess, lambda at: self._turning(kind, what, curve.at(at)))
        if t is not None:
            if keep:
                self.guess = curve.kept(t)
            return self._apart(kind, what, curve.at(t)[0])
        def short(at):
            p, d = curve.at(at)[:2]
            way = what[1] if kind == 'line' else _unit((p[1] - what[0][1], what[0][0] - p[0]))
            return math.hypot(self._apart(kind, what, p), 0.01 * _cross(way, _unit(d)))
        return min(short(i / 24) for i in range(25))


class Crossing:
    """Where a line, run on, crosses a curve: the place nearest the line's ends as drawn."""

    def __init__(self, edge, line, points, radii):
        self.edge, self.line = edge, line
        a, way = self._way(points)
        curve = Curve(edge, points, radii.get(edge['name']))
        ends = [points[n] for n in line]
        found = _roots(lambda t: _cross(way, (curve.at(t)[0][0] - a[0], curve.at(t)[0][1] - a[1])), curve.closed, 96)
        self.guess = min(found, key=lambda t: min(math.dist(curve.at(t)[0], end) for end in ends), default=None)

    def _way(self, points):
        a, b = (points[n] for n in self.line)
        return a, _unit((b[0] - a[0], b[1] - a[1]))

    def lean(self, points, radii, keep=False):
        """How far from square the line meets the curve there (the cosine between them); 1 when they do not cross."""
        a, way = self._way(points)
        curve = Curve(self.edge, points, radii.get(self.edge['name']))
        def offset(t):
            p, d = curve.at(t)[:2]
            return _cross(way, (p[0] - a[0], p[1] - a[1])), _cross(way, d)
        t = None if self.guess is None else _settled(curve, self.guess, offset)
        if t is None:
            return 1.0
        if keep:
            self.guess = curve.kept(t)
        return _dot(way, _unit(curve.at(t)[1]))


# ------------------------------------------------------------------ an ellipse
def rim_gap(edge, points, p):
    """How far a place is from the rim of an ellipse, near the rim: exactly nothing on it, plus outside."""
    c, (a, b, turn) = points[edge['center']], edge['shape']
    cos, sin = math.cos(turn), math.sin(turn)
    x, y = (p[0] - c[0]) * cos + (p[1] - c[1]) * sin, -(p[0] - c[0]) * sin + (p[1] - c[1]) * cos
    return (math.hypot(x / a, y / b) - 1) * min(a, b)


def quadrant(edge, name, centre):
    """The place of an ellipse's `right`, `top`, `left` or `bottom`."""
    a, b, turn = edge['shape']
    x, y = QUADRANTS[name][0] * a, QUADRANTS[name][1] * b
    return centre[0] + x * math.cos(turn) - y * math.sin(turn), centre[1] + x * math.sin(turn) + y * math.cos(turn)


def asked_of(name, statements):
    """The quadrant points and axes of ellipse `name` that the sketch speaks of: (points to make, axes to make)."""
    words = {word for text in statements for word in str(text).split()[1:]}
    axes = [axis for axis in AXES if f'{name}.{axis}' in words]
    return [q for q in QUADRANTS if f'{name}.{q}' in words or any(q in AXES[axis] for axis in axes)], axes


# ------------------------------------------------------------------ the rows the solver asks for
RULES = ('touch', 'normal', 'quadrant', 'curvemid')


def rows(system, row):
    """[(residual function of x, the names of the points and circles it depends on)] for these rules."""
    edges = system.sketch['edges']
    kind = row['kind']
    if kind == 'quadrant':
        edge = edges[row['edge']]
        return [(lambda x, axis=axis: system.coords(row['a'], x)[axis] - quadrant(edge, row['quadrant'], system.coords(edge['center'], x)[:2])[axis], [row['a'], edge['center']])
                for axis in (0, 1)]
    if kind == 'curvemid':
        edge = edges[row['edge']]
        behind = points_behind(edge)
        return [(lambda x, axis=axis: system.coords(row['a'], x)[axis] - Curve(edge, system.places(behind, x)).halfway()[axis], [row['a'], *behind]) for axis in (0, 1)]
    both = [edges[name] for name in row['edges']]
    behind = list(dict.fromkeys(name for edge in both for name in points_behind(edge)))
    circles = [edge['name'] for edge in both if edge['kind'] in ('circle', 'arc')]
    names = behind + [('radius', name) for name in circles if edges[name]['kind'] == 'circle'] + ([row['at']] if row.get('at') else [])
    places = lambda x: system.places([n for n in names if isinstance(n, str)], x)
    sizes = lambda x: {name: system._radius_of(name, x) for name in circles}
    if row.get('at'):
        def lean(x):
            spots = places(x)
            first, second = (direction_at(edge, row['at'], spots) for edge in both)
            return _cross(first, second) if kind == 'touch' else _dot(first, second)
        return [(lean, names)]
    held = row.get('held')
    if held is None:
        both = sorted(both, key=lambda edge: edge['kind'] not in BENT)      # a curve first; the other may be a line, a circle or a curve
        held = row['held'] = (Contact if kind == 'touch' else Crossing)(both[0], both[1] if kind == 'touch' else both[1]['points'], places(system.x), sizes(system.x))
    measure = held.gap if kind == 'touch' else held.lean
    return [(lambda x, keep=False: measure(places(x), sizes(x), keep), names)]


def names_for(edge):
    """What an edge's length or shape depends on, as the solver lists it."""
    return points_behind(edge) + ([('radius', edge['name'])] if edge['kind'] == 'circle' else [])
