"""Curves shaped by hand (surfacing audit gap 11): drawn by control points, rebuilt with fewer of them, and moved sideways over a skin."""
from __future__ import annotations

import math

import numpy as np

from mtstudio.kernel.geometry_curve_net import Run, basis
from mtstudio.kernel.geometry_surface_recipes import curve_edges, curve_recipe


# ---------------------------------------------------------------- splines from poles
def _knots(count, degree):
    """Even knots for a spline of so many control points that starts and ends at its first and last."""
    return np.r_[[0.0] * degree, np.linspace(0, 1, count - degree + 1), [1.0] * degree]


def _recipe(poles, degree, knots=None, periodic=False, weights=None):
    count = len(poles)
    if periodic:
        line, mults = np.linspace(0, 1, count + 1), [1] * (count + 1)
    else:
        line, mults = np.unique(knots if knots is not None else _knots(count, degree), return_counts=True)
    out = {'mode': 'bspline', 'degree': int(degree), 'periodic': bool(periodic), 'closed': bool(periodic), 'poles': [[float(c) for c in p] for p in poles],
           'knots': [float(k) for k in line], 'mults': [int(m) for m in mults]}
    if weights is not None:
        out['weights'] = [float(w) for w in weights]
    return out


def _value(recipe, name):
    """The Curve value of a spline recipe."""
    from mtstudio.kernel.geometry_design_curves import _result
    return _result(curve_edges(recipe), name, 'The curve could not be made')['curve']


def op_control_curve(raw):
    from mtstudio.kernel.geometry_kernel import _num, _point
    points = [list(_point(p, 'points')) for p in raw.get('points') or []]
    degree, closed = int(_num(raw.get('degree') or 3, 'degree', positive=True)), bool(raw.get('closed'))
    if closed and len(points) > 1 and math.dist(points[0], points[-1]) < 1e-9:
        points = points[:-1]
    if len(points) < (3 if closed else 2):
        raise ValueError(f'A curve by control points needs at least {"three" if closed else "two"} points')
    weights = [_num(w, 'weights', positive=True) for w in raw.get('weights') or []]
    if weights and len(weights) != len(points):
        raise ValueError(f'weights gives one number per control point: {len(points)} points, {len(weights)} weights')
    degree = min(degree, len(points) if closed else len(points) - 1)
    return {'curve': _value(_recipe(points, degree, periodic=closed, weights=weights or None), 'control point curve')}


# ---------------------------------------------------------------- fitting
def fitted(points, count, degree, closed, start=None, end=None, rounds=8):
    """(poles, farthest a point lies from the curve) of the spline with so many control points nearest to points in order. The ends stay, and so do the ways it leaves
    them (start, end); a closed one runs on smoothly over its start."""
    points = np.asarray(points, float)
    share = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
    t = share / share[-1]
    knots = _knots(count, degree)
    at = lambda s, k=0: basis(knots, degree, s, k)      # noqa: E731
    hold, aims = [at(0.0)[0], at(1.0)[0]], [points[0], points[-1]]
    if closed:
        hold += [at(0.0, k)[0] - at(1.0, k)[0] for k in range(1, degree)]
        aims += [np.zeros(3)] * (degree - 1)
    sides = [(0.0, start), (1.0, end)] if not closed else []
    size, best = share[-1], None
    for _ in range(rounds):
        rows = at(t)
        blocks = np.kron(np.eye(3), rows.T @ rows + np.eye(count) * 1e-12)
        left = [np.kron(np.eye(3), np.array(hold))]
        right = [np.array(aims).T.ravel()]
        for where, way in sides:      # the two directions across the way it leaves stay nothing
            if way is not None:
                across = np.linalg.svd(np.asarray(way, float)[None])[2][1:]
                left.append(np.vstack([np.kron(a, at(where, 1)[0]) for a in across]))
                right.append(np.zeros(2))
        left, right = np.vstack(left), np.concatenate(right)
        m = len(left)
        system = np.block([[blocks, left.T], [left, np.zeros((m, m))]])
        poles = np.linalg.lstsq(system, np.r_[(rows.T @ points).T.ravel(), right], rcond=1e-14)[0][:3 * count].reshape(3, count).T
        fine = np.linspace(0, 1, max(400, 8 * count))
        line = at(fine) @ poles
        off = _off(points, line)
        if best is None or off < best[1]:
            best = (poles, off)
        # each point measured again at the nearest place on the curve
        near = np.array([int(np.argmin(((line - p) ** 2).sum(1))) for p in points])
        s = fine[near]
        for _ in range(3):
            here, first, second = at(s) @ poles, at(s, 1) @ poles, at(s, 2) @ poles
            slope = ((here - points) * first).sum(1)
            s = np.clip(s - slope / np.maximum((first * first).sum(1) + ((here - points) * second).sum(1), size ** 2 * 1e-6), 0, 1)
        s[0], s[-1] = 0.0, 1.0
        if np.any(np.diff(s) < 0) or np.abs(s - t).max() < 1e-9:
            break
        t = s
    return best


def _off(points, line):
    """The farthest a point lies from a fine line."""
    a, d = line[:-1], np.diff(line, axis=0)
    length = np.maximum((d * d).sum(1), 1e-30)
    worst = 0.0
    for p in points:
        s = np.clip(((p - a) * d).sum(1) / length, 0, 1)
        worst = max(worst, float(np.min(((a + s[:, None] * d - p) ** 2).sum(1))))
    return math.sqrt(worst)


def _fewest(points, degree, closed, tolerance, start=None, end=None, most=80):
    """The fit with the fewest control points that stays within a tolerance, else the closest."""
    least, best = degree + (4 if closed else 1), None
    count = max(least, 4)
    while count <= most:
        poles, off = fitted(points, count, degree, closed, start, end)
        if best is None or off < best[1]:
            best = (poles, off)
        if off <= tolerance:
            break
        count += max(1, count // 6)
    return best


def op_rebuild_curve(raw):
    from mtstudio.kernel.geometry_kernel import _num
    run = Run(curve_recipe(raw['curve'], 'curve'), 'the curve')
    degree = int(_num(raw.get('degree') or 3, 'degree', positive=True))
    count = int(raw.get('count') or 0)
    tolerance = _num(raw.get('tolerance') or 5e-5, 'tolerance', positive=True)
    points = run.raw(np.linspace(0, 1, 241))
    ways = [None, None]
    if raw.get('keepEnds', True) and not run.closed:
        ways = [run.raw([1e-4])[0] - points[0], points[-1] - run.raw([1 - 1e-4])[0]]
        ways = [way / np.linalg.norm(way) for way in ways]
    least = degree + (4 if run.closed else 1)
    if count and count < least:
        raise ValueError(f'A {"closed " if run.closed else ""}curve of degree {degree} needs at least {least} control points')
    if count:
        poles, off = fitted(points, count, degree, run.closed, *ways)
    else:
        poles, off = _fewest(points, degree, run.closed, tolerance, *ways)
    curve = _value(_recipe(poles, degree), 'rebuilt curve')
    if off > tolerance:
        curve['warnings'] = [f'The rebuilt curve strays {off * 1000:.3g} mm from the old one: '
                             + ('take more control points' if count else 'it has a corner or a tight bend. Split it there and rebuild the pieces')]
    return {'curve': curve, 'deviation': off, 'count': len(poles)}


# ---------------------------------------------------------------- sideways over a skin
class _Walker:
    """Walks over the faces of a shape: from a place on it, a step along it, the nearest place again."""
    def __init__(self, shape):
        from OCP.BRep import BRep_Tool
        from OCP.ShapeAnalysis import ShapeAnalysis_Surface
        from mtstudio.kernel.geometry_surface_recipes import faces
        self.shape = shape
        self.faces = [(face, ShapeAnalysis_Surface(BRep_Tool.Surface_s(face))) for face in faces(shape)]

    def nearest(self, point):
        return self.places(point)[0]

    def places(self, point):
        """The nearest place on the skin; on an edge, one for each face that meets there."""
        from OCP.BRepExtrema import BRepExtrema_DistShapeShape
        from OCP.gp import gp_Pnt
        from mtstudio.kernel.geometry_surface_recipes import vertex
        probe, hits = vertex([float(c) for c in point]), []
        for item in self.faces:
            gap = BRepExtrema_DistShapeShape(probe, item[0])
            if gap.IsDone():
                hits.append((gap.Value(), item, gap.PointOnShape2(1)))
        hits.sort(key=lambda hit: hit[0])
        least = hits[0][0]
        return [self._place(item, item[1].ValueOfUV(gp_Pnt(hit.X(), hit.Y(), hit.Z()), 1e-7)) for gap, item, hit in hits if gap < least + 1e-5]

    def inside(self, place, way):
        """Whether a step stays on the face it starts from."""
        from OCP.BRepClass import BRepClass_FaceClassifier
        from OCP.gp import gp_Pnt
        from OCP.TopAbs import TopAbs_OUT
        uv = place[2][1].NextValueOfUV(place[3], gp_Pnt(*(float(c) for c in place[0] + way)), 1e-9)
        return BRepClass_FaceClassifier(place[2][0], uv, 1e-7).State() != TopAbs_OUT

    def _place(self, item, uv):
        from mtstudio.kernel.geometry_wall import _props
        p, normal, _ = _props(item[0], uv.X(), uv.Y())
        if normal is None:
            raise ValueError('The skin has a place without a direction (a pole): keep the curve clear of it')
        return np.array(p), np.array(normal), item, uv

    def step(self, place, way):
        """The place after one step; None where the skin ends."""
        from OCP.BRepClass import BRepClass_FaceClassifier
        from OCP.gp import gp_Pnt
        from OCP.TopAbs import TopAbs_OUT
        here, normal, item, uv = place
        aim = here + way
        close = item[1].NextValueOfUV(uv, gp_Pnt(*(float(c) for c in aim)), 1e-9)
        if BRepClass_FaceClassifier(item[0], close, 1e-7).State() != TopAbs_OUT:
            new = self._place(item, close)
        else:
            new = self.nearest(aim)
        left = aim - new[0]
        if np.linalg.norm(left - (left @ new[1]) * new[1]) > 0.05 * np.linalg.norm(way):
            return None      # the nearest place is a rim, not a place under the step
        if new[1] @ normal < 0.94:
            raise ValueError('The curve would be moved over a sharp edge: it can only follow a smooth skin. Round that edge first, or use a shorter distance')
        return new


def op_offset_on_surface(raw):
    from mtstudio.kernel.geometry_kernel import _num, shape_of
    distance = _num(raw.get('distance'), 'distance')
    if abs(distance) < 1e-9:
        raise ValueError('distance must not be zero')
    if raw.get('flip'):
        distance = -distance
    run, walker = Run(curve_recipe(raw['curve'], 'curve'), 'the curve'), _Walker(shape_of(raw['solid']))
    shares = np.linspace(0, 1, 161)
    starts, steps = run.raw(shares), max(6, min(60, math.ceil(abs(distance) / 5e-4)))
    line, ended = [], 0
    for share, point in zip(shares, starts):
        places = walker.places(point)
        place = places[0]
        if np.linalg.norm(place[0] - point) > 1e-4:
            raise ValueError(f'The curve lies {np.linalg.norm(place[0] - point) * 1000:.2g} mm off the skin: project it onto the skin first (Project to surface)')
        a, b = ((share - 5e-4, share + 5e-4) if run.closed else (max(0.0, share - 5e-4), min(1.0, share + 5e-4)))
        along = np.subtract(*run.raw([b, a]))
        ways = [np.cross(p[1], along) for p in places]
        ways = [way * (distance / steps / np.linalg.norm(way)) for way in ways]
        place, way = next((pair for pair in zip(places, ways) if len(places) > 1 and walker.inside(*pair)), (place, ways[0]))      # a curve along an edge: the face on this side of it
        for _ in range(steps):
            new = walker.step(place, way)
            if new is None:
                ended += 1
                place = None
                break
            way = way - (way @ new[1]) * new[1]      # straight on over the skin, without turning left or right
            way *= abs(distance) / steps / np.linalg.norm(way)
            place = new
        if place is not None:
            line.append((share, place[0], along))
    if len(line) < 12 or (ended and run.closed):
        raise ValueError(f'The skin ends less than {abs(distance) * 1000:.4g} mm from the curve on that side: flip it, or use a shorter distance')
    kept = [share for share, _, _ in line]
    if any(b - a > 1.5 / 160 for a, b in zip(kept, kept[1:])):
        raise ValueError('The moved curve would leave the skin and come back: use a shorter distance')
    points = np.array([p for _, p, _ in line])
    if any(step @ along <= 0 for step, (_, _, along) in zip(np.diff(points, axis=0), line)):
        raise ValueError('The curve bends tighter than the distance on that side, so the moved one would cross itself: use a shorter distance')
    jumps = np.linalg.norm(np.diff(points, axis=0), axis=1)
    if jumps.max() > 6 * np.median(jumps):
        raise ValueError('The curve has a corner: move its pieces one by one')
    poles, _ = _fewest(points, 3, run.closed, 2e-6)
    recipe = _recipe(poles, 3)
    curve = _value(recipe, 'offset on a skin')
    middle = basis(_knots(len(poles), 3), 3, (np.arange(60) + .5) / 60) @ poles
    off = max(float(np.linalg.norm(walker.nearest(p)[0] - p)) for p in middle)
    said = []
    if ended:
        said.append('The skin ends beside part of the curve: the moved curve is shorter there')
    if off > 2e-5:
        said.append(f'The moved curve lies up to {off * 1000:.2g} mm off the skin')
    if said:
        curve['warnings'] = said
    return {'curve': curve, 'length': curve['length'], 'deviation': off}
