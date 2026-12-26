"""What is wrong with a sketch's outline, in one place for the sketch editor and the solid made from it (sketcher audit, 2026-12-24):
a curve that crosses itself, two outlines (or two curves) on top of each other, a line of no length."""
from __future__ import annotations

import math

SAME = 1e-7      # metres: two curves nearer than this everywhere are the same curve


def crossing_spot(run, closed):
    """Where a polyline crosses itself ([u, v]), or None. Neighbouring pieces only meet; the first and last of a closed one do too."""
    import numpy as np
    if len(run) < 4:
        return None
    p = np.asarray(run, float)
    start, way = p[:-1], np.diff(p, axis=0)
    count = len(start)
    i, j = np.triu_indices(count, 2)
    if closed:
        keep = ~((i == 0) & (j == count - 1))
        i, j = i[keep], j[keep]
    low, high = np.minimum(p[:-1], p[1:]), np.maximum(p[:-1], p[1:])
    near = np.all((low[i] <= high[j]) & (low[j] <= high[i]), axis=1)
    i, j = i[near], j[near]
    d = way[i, 0] * way[j, 1] - way[i, 1] * way[j, 0]
    gap = start[j] - start[i]
    with np.errstate(divide='ignore', invalid='ignore'):
        t = (gap[:, 0] * way[j, 1] - gap[:, 1] * way[j, 0]) / d
        w = (gap[:, 0] * way[i, 1] - gap[:, 1] * way[i, 0]) / d
    hits = np.flatnonzero((np.abs(d) > 1e-24) & (t >= 0) & (t < 1) & (w >= 0) & (w < 1))
    if not len(hits):
        return None
    k = hits[0]
    return [float(value) for value in start[i[k]] + t[k] * way[i[k]]]


def self_crossing(edge, axes=(0, 1)):
    """Where one Open CASCADE edge crosses itself, in the two coordinates `axes`, or None. Looked at twice, the second time four times as fine: a narrow
    loop whose straight pieces cross while the curve does not is not one."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_BSplineCurve
    curve = BRepAdaptor_Curve(edge)
    if curve.GetType() != GeomAbs_BSplineCurve or curve.NbPoles() < 4:
        return None
    first, last = curve.FirstParameter(), curve.LastParameter()

    def run(count):
        out = []
        for step in range(count + 1):
            spot = curve.Value(first + (last - first) * step / count).Coord()
            out.append([spot[axes[0]], spot[axes[1]]])
        return out
    count = min(400, 12 * curve.NbPoles())
    rough = run(count)
    closed = math.dist(rough[0], rough[-1]) < SAME
    return crossing_spot(run(count * 4), closed) if crossing_spot(rough, closed) else None


def plane_axes(normal):
    """The two coordinates that show a shape on a plane with this normal best."""
    most = max(range(3), key=lambda axis: abs(normal[axis]))
    return tuple(axis for axis in range(3) if axis != most)


def same_run(one, two):
    """Whether two curves lie on each other all along, drawn either way round."""
    if len(one) != len(two):
        return False
    return any(all(math.dist(a, b) < SAME for a, b in zip(one, other)) for other in (two, two[::-1]))


def same_ring(one, two):
    """Whether two closed outlines (their polygons) are one and the same, wherever each starts and whichever way it runs."""
    if len(one) != len(two):
        return False
    count = len(one)
    for other in (two, two[::-1]):
        for shift in range(count):
            if math.dist(one[0], other[shift]) < SAME and all(math.dist(one[k], other[(k + shift) % count]) < SAME for k in range(count)):
                return True
    return False


def outline_findings(drawn, points, samples, rings, closed):
    """(the curves of the closed outlines that cross themselves [{edges, at}], the pairs of curves on top of each other [{edges, at}]) for the editor.
    Two outlines that touch along a whole side are no such pair: they are joined into one."""
    from mtstudio.kernel.geometry_kernel import _sketch_edge
    from mtstudio.kernel.sketch import _exact_edge
    plain = {name: edge for name, edge in drawn['edges'].items() if edge['kind'] not in ('axis', 'outline') and name in samples
             and not any(edge.get(word) for word in ('builtin', 'construction', 'stroke', 'infinite')) and edge.get('text') is None}
    ring_of = {edge['name']: index for index, ring in enumerate(rings) for edge, _ in ring}
    crosses = []
    for name, edge in plain.items():
        if edge['kind'] in ('spline', 'bspline', 'conic') and name in ring_of and len(samples[name]) > 3:
            try:
                made = _exact_edge(edge, False, points, {}, lambda p: [p[0], p[1], 0.0])
                at = next(filter(None, (self_crossing(_sketch_edge(part, [0, 0, 1])) for part in (made if isinstance(made, list) else [made]))), None)
            except (ValueError, RuntimeError, KeyError):
                continue
            if at:
                crosses.append({'edges': [name], 'at': at})
    doubles = []
    for (one,), (two,) in twice([([name], samples[name]) for name in plain], same_run):
        if closed and one in ring_of and two in ring_of and ring_of[one] != ring_of[two]:
            continue
        run = samples[two]
        a, b = run[(len(run) - 1) // 2], run[len(run) // 2]
        doubles.append({'edges': [one, two], 'at': [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]})
    return crosses, doubles


def _box(run):
    us, vs = [p[0] for p in run], [p[1] for p in run]
    return min(us), min(vs), max(us), max(vs)


def twice(rows, same):
    """The pairs of `rows` [(names, run)] that lie on each other. Only those with one and the same box are compared."""
    seen, out = {}, []
    for names, run in rows:
        box = _box(run)
        key = tuple(round(value / (SAME * 10)) for value in box)
        near = [row for step in _around(key) for row in seen.get(step, [])]
        double = next((other for other, line in near if same(run, line)), None)
        if double is not None:
            out.append((double, names))
        seen.setdefault(key, []).append((names, run))
    return out


def _around(key):
    from itertools import product
    return (tuple(value + step for value, step in zip(key, steps)) for steps in product((-1, 0, 1), repeat=4))


def names_words(names):
    names = list(names)
    return names[0] if len(names) == 1 else f'the outline with {names[0]}'


def doubled_message(one, two):
    first, second = names_words(one), names_words(two)      # a name keeps its own capitals
    return f'{first if len(one) == 1 else first[0].upper() + first[1:]} and {second} lie on top of each other: delete one of them'


def crosses_message(name):
    return f'{name} crosses itself: no solid can be made of it. Move a point so that it goes round without crossing'
