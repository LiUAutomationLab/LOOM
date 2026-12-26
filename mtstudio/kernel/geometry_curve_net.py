"""A skin through a net of curves: one spline surface through every curve of two crossing sets (a Gordon surface), each outer edge sharp, tangent, or with the
same curvature (or its change) as the surface it meets.

The surface is the sum of the skin across one set and the skin across the other, less the skin through the crossings. That is exact when a crossing lies at
the same share along every curve it belongs to, so the curves are first given a common measure. Everything is kept as the poles of one quintic spline, and
the smooth edges are made by adding to it: a push that is nothing on every curve and only turns the skin, at that edge, into its neighbour's plane.
"""
from __future__ import annotations

import json
from functools import lru_cache

import numpy as np

from mtstudio.kernel.geometry_surface_recipes import curve_recipe, curve_wire, faces, joints, kind, make, recipe_of, shape

DEGREE = 5
ORDERS = {'C0': 0, 'G0': 0, 'G1': 1, 'G2': 2, 'G3': 3}
MISS = 2e-4        # curves may pass each other by this much (0.2 mm) and still count as crossing: the skin goes between them
SIDES = ('first along curve', 'last along curve', 'first across curve', 'last across curve')


# ---------------------------------------------------------------- splines as numbers
def basis(knots, degree, t, order=0):
    """The values (or a derivative) of every basis spline at each t, one row per t."""
    k = np.asarray(knots, float)
    t = np.clip(np.atleast_1d(np.asarray(t, float)), k[0], k[-1])
    span = np.clip(np.searchsorted(k, t, 'right') - 1, degree, len(k) - degree - 2)
    rows = np.zeros((len(t), len(k) - 1))
    rows[np.arange(len(t)), span] = 1.0
    for d in range(1, degree + 1):
        left, right = k[d:-1] - k[:-d - 1], k[d + 1:] - k[1:-d]
        a = np.divide(1.0, left, out=np.zeros_like(left), where=left > 0)
        b = np.divide(1.0, right, out=np.zeros_like(right), where=right > 0)
        if d <= degree - order:
            rows = rows[:, :-1] * (t[:, None] - k[:-d - 1]) * a + rows[:, 1:] * (k[d + 1:] - t[:, None]) * b
        else:
            rows = d * (rows[:, :-1] * a - rows[:, 1:] * b)
    return rows


class Space:
    """Quintic splines over [0, 1] with a knot at every crossing."""
    def __init__(self, stops, spans):
        inner = [0.0]
        for a, b in zip(stops, stops[1:]):
            count = max(2, round(spans * (b - a)))
            inner += [a + (b - a) * (k + 1) / count for k in range(count)]
        self.breaks = np.array(inner)
        self.breaks[-1] = 1.0
        self.knots = np.r_[[0.0] * DEGREE, self.breaks, [1.0] * DEGREE]
        self.count = len(self.knots) - DEGREE - 1
        self.sites = np.array([self.knots[i + 1:i + 1 + DEGREE].mean() for i in range(self.count)])
        self.solve = np.linalg.inv(self.at(self.sites))

    def at(self, t, order=0):
        return basis(self.knots, DEGREE, t, order)

    def through(self, values):
        return np.tensordot(self.solve, values, (1, 0))

    def energy(self, order):
        points, weights = np.polynomial.legendre.leggauss(DEGREE + 1)
        a, b = self.breaks[:-1, None], self.breaks[1:, None]
        t, w = ((a + b) / 2 + (b - a) / 2 * points).ravel(), ((b - a) / 2 * weights).ravel()
        rows = self.at(t, order)
        return rows.T @ (rows * w[:, None])

    def fairest(self, conditions, values, order):
        """The smoothest splines that meet linear conditions: one column of poles per column of values."""
        n, m = self.count, len(conditions)
        energy = self.energy(order)
        energy = energy / np.abs(energy).max() + np.eye(n) * 1e-13
        system = np.block([[energy, conditions.T], [conditions, np.zeros((m, m))]])
        return np.linalg.lstsq(system, np.vstack((np.zeros((n, values.shape[1])), values)), rcond=1e-15)[0][:n]

    def seam(self, closed):
        """The conditions that let a closed direction run on over its start."""
        return np.vstack([self.at(0.0, k) - self.at(1.0, k) for k in range(1, 4)]) if closed else np.zeros((0, self.count))

    def shares(self, stops, closed):
        """For every stop the spline that is 1 there and 0 at the others."""
        seam = self.seam(closed)
        return self.fairest(np.vstack((self.at(stops), seam)), np.vstack((np.eye(len(stops)), np.zeros((len(seam), len(stops))))), 3 if len(stops) > 2 else 2)

    def push(self, stops, end, order):
        """The spline that is 0 at every stop, with one derivative (1 to 3) of 1 at one end and no other at either end."""
        conditions = [self.at(stops)] + [self.at(e, k) for e in (0.0, 1.0) for k in (1, 2, 3)]
        values = np.zeros((len(stops) + 6, 1))
        values[len(stops) + 3 * int(end) + order - 1] = 1.0
        return self.fairest(np.vstack(conditions), values, 3)[:, 0]


# ---------------------------------------------------------------- the curves and where they cross
class Run:
    """A curve measured by its length from 0 to 1."""
    def __init__(self, recipe, name):
        from OCP.BRepAdaptor import BRepAdaptor_CompCurve
        self.name, self.wire = name, curve_wire(recipe)
        self.curve = BRepAdaptor_CompCurve(self.wire)
        first, last = self.curve.FirstParameter(), self.curve.LastParameter()
        self.t = np.linspace(first, last, 4001)
        self.places = np.array([self.curve.Value(float(t)).Coord() for t in self.t])
        steps = np.linalg.norm(np.diff(self.places, axis=0), axis=1)
        self.length = float(steps.sum())
        self.share = np.r_[0.0, np.cumsum(steps)] / self.length
        self.closed = float(np.linalg.norm(self.places[0] - self.places[-1])) < max(1e-7, self.length * 1e-6)
        self.start, self.way = 0.0, 1

    def raw(self, share):
        """The place at a share of the length, smooth between the table's entries."""
        share = np.atleast_1d(share)
        share = np.mod(share, 1.0) if self.closed else np.clip(share, 0.0, 1.0)
        i = np.clip(np.searchsorted(self.share, share, 'right') - 1, 0, len(self.t) - 2)
        w = (share - self.share[i]) / np.maximum(self.share[i + 1] - self.share[i], 1e-30)
        lo, hi = np.maximum(i - 1, 0), np.minimum(i + 2, len(self.t) - 1)
        # share -> parameter by a cubic through the neighbours' slopes, so the measure has no small corners of its own
        h = self.share[i + 1] - self.share[i]
        m0 = (self.t[i + 1] - self.t[lo]) / np.maximum(self.share[i + 1] - self.share[lo], 1e-30) * h
        m1 = (self.t[hi] - self.t[i]) / np.maximum(self.share[hi] - self.share[i], 1e-30) * h
        a, b = self.t[i], self.t[i + 1]
        t = a * (1 + 2 * w) * (1 - w) ** 2 + m0 * w * (1 - w) ** 2 + b * w * w * (3 - 2 * w) + m1 * w * w * (w - 1)
        return np.array([self.curve.Value(float(v)).Coord() for v in t])

    def away(self, point):
        """How far a place is from the curve."""
        i = int(np.argmin(((self.places - point) ** 2).sum(1)))
        out = []
        for a, b in ((max(i - 1, 0), i), (i, min(i + 1, len(self.places) - 1))):
            line = self.places[b] - self.places[a]
            t = np.clip((point - self.places[a]) @ line / max(line @ line, 1e-30), 0, 1)
            out.append(float(np.linalg.norm(self.places[a] + t * line - point)))
        return min(out)

    def near(self, point):
        """The share of the place nearest a point."""
        point = np.array(point)
        i = int(np.argmin(((self.places - point) ** 2).sum(1)))
        lo, hi = self.share[max(i - 1, 0)], self.share[min(i + 1, len(self.share) - 1)]
        for _ in range(60):
            a, b = lo + (hi - lo) * .382, lo + (hi - lo) * .618
            pa, pb = self.raw([a, b])
            if ((pa - point) ** 2).sum() < ((pb - point) ** 2).sum():
                hi = b
            else:
                lo = a
        return (lo + hi) / 2


def _crossings(along, across):
    """(shares on the along curves, shares on the across curves, the crossing points, the widest gap at one), one row per along curve."""
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    here, there, points = (np.zeros((len(along), len(across), *more)) for more in ((), (), (3,)))
    widest = 0.0
    for i, a in enumerate(along):
        for j, b in enumerate(across):
            gap = BRepExtrema_DistShapeShape(a.wire, b.wire)
            if not gap.IsDone() or gap.Value() > MISS:
                miss = f'{gap.Value() * 1000:.3g} mm' if gap.IsDone() else 'an unknown distance'
                raise ValueError(f'{a.name} and {b.name} do not cross: they pass {miss} apart. Every along curve must cross every across curve; draw them through shared points')
            hits = [(np.array(gap.PointOnShape1(k).Coord()), np.array(gap.PointOnShape2(k).Coord())) for k in range(1, gap.NbSolution() + 1)]
            if any(np.linalg.norm(p - hits[0][0]) > max(a.length, b.length) * 1e-3 for p, _ in hits):
                raise ValueError(f'{a.name} and {b.name} cross more than once: cut one of them, so each pair meets in one place')
            widest = max(widest, gap.Value())
            here[i, j], there[i, j], points[i, j] = a.near(hits[0][0]), b.near(hits[0][1]), (hits[0][0] + hits[0][1]) / 2
    return here, there, points, widest


def _ordered(runs, shares, others):
    """Turn and start the curves so that they all meet the others in one order; returns (that order, the shares from 0 to 1 and on past it when closed)."""
    closed = runs[0].closed
    if any(run.closed != closed for run in runs):
        raise ValueError('The curves of one set must all be closed loops or all be open')
    order = list(np.argsort(shares[0]))
    if closed and len(order) < 3:
        raise ValueError('Closed curves need at least three curves across them')
    out = []
    for run, row in zip(runs, shares):
        row = row[order]
        for way in (1, -1):
            turned = row if way == 1 else 1.0 - row
            start = turned[0] if closed else 0.0
            turned = np.mod(turned - start, 1.0) if closed else turned
            if all(b > a for a, b in zip(turned, turned[1:])):
                run.start, run.way = start, way
                out.append(np.r_[turned, 1.0] if closed else turned)
                break
        else:
            raise ValueError(f'{run.name} meets the curves across it in another order than {runs[0].name}: the net may not twist or fold')
    if any(min(np.diff(row)) < 1e-4 for row in out):
        raise ValueError(f'Two of the {others} curves meet each other: the curves of one set may not touch')
    return order, np.array(out), closed


def _measured(run, row, stops, closed, space):
    """The poles of a curve given the common measure: at stops[k] it is at its crossing row[k]."""
    plain = np.interp(space.sites, stops, row)
    if len(stops) > 2:
        line = row[0] + (row[-1] - row[0]) * stops
        seam = space.seam(closed)
        fine = np.linspace(0, 1, 400)
        for order in (3, 2):      # the smoothest measure that never runs back
            poles = space.fairest(np.vstack((space.at(stops), seam)), np.r_[row - line, np.zeros(len(seam))][:, None], order)
            if ((space.at(fine, 1) @ poles)[:, 0] + (row[-1] - row[0])).min() > 0.1 * min(np.diff(row) / np.diff(stops)):
                plain = row[0] + (row[-1] - row[0]) * space.sites + (space.at(space.sites) @ poles)[:, 0]
                break
    share = run.start + plain
    return space.through(run.raw(share if run.way == 1 else 1.0 - share))


# ---------------------------------------------------------------- smooth edges
def _goal(surface, at, one, two, order):
    """What the skin's derivatives across an edge lack along the neighbour's normal, so that the skin runs on with its plane (1), curvature (2), change of curvature (3)."""
    from OCP.GeomAPI import GeomAPI_ProjectPointOnSurf
    from OCP.gp import gp_Pnt
    hit = GeomAPI_ProjectPointOnSurf(gp_Pnt(*at), surface)
    if not hit.NbPoints():
        raise ValueError('An outer curve does not lie on its neighbour')
    u, v = hit.LowerDistanceParameters()
    d = lambda i, j: np.array(surface.DN(u, v, i, j).Coord())      # noqa: E731
    plane = np.column_stack((d(1, 0), d(0, 1)))
    normal = np.cross(plane[:, 0], plane[:, 1])
    normal /= np.linalg.norm(normal)
    if order == 1:
        return normal, 0.0
    a = np.linalg.lstsq(plane, one, rcond=None)[0]
    bend = a[0] ** 2 * d(2, 0) + 2 * a[0] * a[1] * d(1, 1) + a[1] ** 2 * d(0, 2)
    if order == 2:
        return normal, float(bend @ normal)
    b = np.linalg.lstsq(plane, two - bend, rcond=None)[0]
    turn = (a[0] ** 3 * d(3, 0) + 3 * a[0] ** 2 * a[1] * d(2, 1) + 3 * a[0] * a[1] ** 2 * d(1, 2) + a[1] ** 3 * d(0, 3)
            + 3 * (a[0] * b[0] * d(2, 0) + (a[0] * b[1] + a[1] * b[0]) * d(1, 1) + a[1] * b[1] * d(0, 2)))
    return normal, float(turn @ normal)


def _smooth(poles, spaces, stops, sides):
    """Turn each outer edge that has a neighbour into it. sides: (direction across the edge, which end, the neighbour's surface, order). An edge undoes a little of the next one at their corner, so it goes round."""
    pushes = {(axis, end, k): spaces[axis].push(stops[axis], end, k) for axis, end, _, order in sides for k in range(1, order + 1)}
    for _ in range(12 if len(sides) > 1 else 2):
        most = 0.0
        for axis, end, surface, order in sides:
            for k in range(1, order + 1):
                net = np.moveaxis(poles, axis, 0)
                run = spaces[1 - axis]
                rows = [run.at(run.sites) @ np.tensordot(spaces[axis].at(float(end), n)[0], net, (0, 0)) for n in range(k + 1)]
                lack = []
                for place in range(len(run.sites)):
                    normal, goal = _goal(surface, rows[0][place], rows[1][place], rows[2][place] if k > 2 else None, k)
                    lack.append(normal * (goal - rows[k][place] @ normal))
                lack = np.array(lack)
                most = max(most, float(np.abs(lack).max()))
                net += pushes[axis, end, k][:, None, None] * run.through(lack)[None]
        if most < 1e-9:
            break
    return poles


def _neighbour(run_poles, space, supports):
    """The face all of an outer curve lies on, or None."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from mtstudio.kernel.geometry_surface_recipes import vertex
    probes = space.at([.04, .25, .5, .75, .96]) @ run_poles
    for face in supports:
        if all(BRepExtrema_DistShapeShape(face, vertex([float(c) for c in p])).Value() < 2e-5 for p in probes):
            return BRep_Tool.Surface_s(face)
    return None


# ---------------------------------------------------------------- the surface
def _solve(r):
    """(poles, spaces, farthest the skin lies from a curve and that curve's name, [(side, order)] of the smooth edges, the size of the net)."""
    return _solved(json.dumps(r, sort_keys=True))


@lru_cache(maxsize=24)
def _solved(key):
    r = json.loads(key)
    along = [Run(row, f'along curve {k}') for k, row in enumerate(r['along'], 1)]
    across = [Run(row, f'across curve {k}') for k, row in enumerate(r['across'], 1)]
    here, there, points, gap = _crossings(along, across)
    right, shares_u, closed_u = _ordered(along, here, 'across')
    up, shares_v, closed_v = _ordered(across, there.T, 'along')
    along, across = [along[i] for i in up], [across[j] for j in right]
    shares_u, shares_v, points = shares_u[up], shares_v[right], points[np.ix_(up, right)]
    if closed_u:
        across, shares_v, points = [*across, across[0]], np.vstack((shares_v, shares_v[:1])), np.concatenate((points, points[:, :1]), 1)
    if closed_v:
        along, shares_u, points = [*along, along[0]], np.vstack((shares_u, shares_u[:1])), np.concatenate((points, points[:1]), 0)

    def common(rows):
        part = ((rows - rows[:, :1]) / (rows[:, -1:] - rows[:, :1])).mean(0)
        part[0], part[-1] = 0.0, 1.0
        return part
    stops = common(shares_u), common(shares_v)
    supports = [face for recipe in r.get('adjacent') or [] for face in faces(shape(recipe))]
    size = float(np.ptp(points.reshape(-1, 3), axis=0).max())
    for spans in (12, 24, 48):
        spaces = tuple(Space(list(row), spans) for row in stops)
        f = np.array([_measured(run, row, stops[0], closed_u, spaces[0]) for run, row in zip(along, shares_u)])       # along, u, xyz
        g = np.array([_measured(run, row, stops[1], closed_v, spaces[1]) for run, row in zip(across, shares_v)])      # across, v, xyz
        to_u, to_v = spaces[0].shares(stops[0], closed_u), spaces[1].shares(stops[1], closed_v)
        f = f + np.einsum('uj,ijx->iux', to_u, points - np.einsum('ju,iux->ijx', spaces[0].at(stops[0]), f))
        g = g + np.einsum('vi,ijx->jvx', to_v, points - np.einsum('iv,jvx->ijx', spaces[1].at(stops[1]), g))
        poles = np.einsum('iux,vi->uvx', f, to_v) + np.einsum('jvx,uj->uvx', g, to_u) - np.einsum('ijx,uj,vi->uvx', points, to_u, to_v)
        asked = r.get('per') or [r.get('continuity') or 'G1'] * 4
        sides, smooth = [], []
        for number, (axis, end, edge, loop) in enumerate(((1, 0, f[0], closed_v), (1, 1, f[-1], closed_v), (0, 0, g[0], closed_u), (0, 1, g[-1], closed_u))):
            order = ORDERS[asked[number]]
            face = _neighbour(edge, spaces[1 - axis], supports) if order and supports and not loop else None
            if face is not None:
                sides.append((axis, end, face, order))
                smooth.append((number, order))
            elif order and r.get('per'):
                raise ValueError(f'The {SIDES[number]} asks for {asked[number]}, but none of the adjacent surfaces runs along it')
        if supports and not sides and any(ORDERS[c] for c in asked):
            raise ValueError('None of the adjacent surfaces runs along an outer curve of the net')
        bare = poles.copy()
        if sides:
            poles = _smooth(poles, spaces, stops, sides)
        fine = np.linspace(0, 1, 121)
        b = spaces[0].at(fine), spaces[1].at(fine)

        def miss(net):
            rows = [(np.einsum('tu,v,uvx->tx', b[0], spaces[1].at(stops[1][i])[0], net), along[i]) for i in range(len(along))]
            rows += [(np.einsum('u,tv,uvx->tx', spaces[0].at(stops[0][j])[0], b[1], net), across[j]) for j in range(len(across))]
            return max(((max(run.away(p) for p in row), run.name) for row, run in rows), key=lambda item: item[0])
        off = miss(bare)
        if off[0] < max(2e-6, size * 1e-6) + gap:
            break
    return poles, spaces, miss(poles), smooth, size


def _face(poles, spaces):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.Geom import Geom_BSplineSurface
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_surface_recipes import arrays
    Reals, Ints, _, Grid = arrays()
    grid = Grid(1, poles.shape[0], 1, poles.shape[1])
    for i, row in enumerate(poles, 1):
        for j, p in enumerate(row, 1):
            grid.SetValue(i, j, gp_Pnt(*(float(c) for c in p)))
    both = []
    for space in spaces:
        knots, mults = Reals(1, len(space.breaks)), Ints(1, len(space.breaks))
        for k, value in enumerate(space.breaks, 1):
            knots.SetValue(k, float(value))
            mults.SetValue(k, DEGREE + 1 if k in (1, len(space.breaks)) else 1)
        both.append((knots, mults))
    made = BRepBuilderAPI_MakeFace(Geom_BSplineSurface(grid, both[0][0], both[1][0], both[0][1], both[1][1], DEGREE, DEGREE, False, False), 1e-6)
    if not made.IsDone():
        raise ValueError('The skin through the net could not be bounded')
    return made.Face()


def _turns_over(poles, spaces):
    t = np.linspace(0.01, 0.99, 41)
    of = lambda a, b: np.einsum('su,tv,uvx->stx', spaces[0].at(t, a), spaces[1].at(t, b), poles)      # noqa: E731
    normal = np.cross(of(1, 0), of(0, 1))
    normal /= np.maximum(np.linalg.norm(normal, axis=2, keepdims=True), 1e-30)
    return min(float((normal[1:] * normal[:-1]).sum(2).min()), float((normal[:, 1:] * normal[:, :-1]).sum(2).min())) < 0


@kind('curve_net')
def _curve_net(r):
    poles, spaces, *_ = _solve(r)
    if _turns_over(poles, spaces):
        raise ValueError('The skin through this net folds over itself: look for a curve that doubles back, or curves of one set that come very close')
    return _face(poles, spaces)


@joints('curve_net', 'skin through the net')
def _curve_net_joints(r):
    from mtstudio.kernel.geometry_surface_create import _supporting_edge
    from mtstudio.kernel.geometry_surface_recipes import edges_of
    if not r.get('adjacent'):
        return []
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
    from OCP.BRep import BRep_Tool
    poles, spaces, _, smooth, _ = _solve(r)
    surface = BRep_Tool.Surface_s(shape(r))
    supports, out = [face for recipe in r['adjacent'] for face in faces(shape(recipe))], []
    for number, order in smooth:
        iso = surface.VIso(float(number == 1)) if number < 2 else surface.UIso(float(number == 3))
        net = poles[:, -1 if number == 1 else 0] if number < 2 else poles[-1 if number == 3 else 0]
        space = spaces[0] if number < 2 else spaces[1]
        for face in supports:
            if _neighbour(net, space, [face]) is not None:
                out.append((BRepBuilderAPI_MakeEdge(iso).Edge(), face, order))
                break
    return out


def op_curve_net_surface(raw):
    along = [curve_recipe(c, f'along[{i}]') for i, c in enumerate(raw.get('along') or [])]
    across = [curve_recipe(c, f'across[{i}]') for i, c in enumerate(raw.get('across') or [])]
    if len(along) < 2 or len(across) < 2:
        raise ValueError('A skin through a net needs at least two curves along and two across')
    recipe = {'kind': 'curve_net', 'along': along, 'across': across}
    adjacent = [recipe_of(s, 'Skin through a net') for s in raw.get('adjacent') or []]
    rule = str(raw.get('continuity') or 'G1').strip().upper()
    per = [str(c).strip().upper() for c in raw.get('continuities') or []]
    if any(c not in ORDERS for c in [rule, *per]):
        raise ValueError('An edge of the net is C0 (sharp), G1 (tangent), G2 (same curvature) or G3')
    if per and len(per) != 4:
        raise ValueError('continuities takes four: the first and the last along curve, then the first and the last across curve')
    if adjacent:
        recipe.update({'adjacent': adjacent, 'continuity': rule, **({'per': per} if per else {})})
    elif any(ORDERS[c] for c in per):
        raise ValueError('A smooth edge needs the surface it runs into: give it in adjacent')
    value = make(recipe, 'skin through a net of curves')
    _, _, (off, name), _, size = _solve(recipe)
    value['deviation'] = max(0.0, off)
    if off > max(2e-5, size * 2e-4):
        why = 'to run smoothly into its neighbour. Draw that curve so it leaves the neighbour tangent, or ask for less on that edge' if adjacent else 'because that curve has a corner. Split the net there into two skins'
        value.setdefault('warnings', []).append(f'The skin leaves {name} by up to {off * 1000:.2g} mm {why}')
    return {'surface': value, 'deviation': value['deviation']}
