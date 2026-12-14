"""Turned fasteners: a fastener (rivet, collar, nut, bush, washer) that is a solid of revolution, from its stepped outline, placed at a point along a
direction. The outline is a list of stations along the axis (levels) and the outer radius at each (radii), straight between neighbouring stations (a
step is two stations at the same level); an optional bore runs the whole length. Threads and drive slots are not drawn: the volume is what the part is
(the bore is chosen to give the measured volume when the outline is the outside of the fastener)."""
from __future__ import annotations

import math


def _unit(v):
    size = math.sqrt(sum(c * c for c in v))
    if size < 1e-12:
        raise ValueError('The fastener needs a direction: dx, dy and dz are all zero')
    return [c / size for c in v]


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def turned_fastener(raw):
    from mtstudio.kernel.geometry_kernel import _num, _point, native_solid
    at = list(_point(raw['at'], 'at'))
    axis = _unit([_num(raw.get(k, 0.0), k) for k in ('dx', 'dy', 'dz')])
    levels = [_num(v, 'levels', nonnegative=True) for v in raw.get('levels') or []]
    radii = [_num(v, 'radii', nonnegative=True) for v in raw.get('radii') or []]
    if len(levels) < 2 or len(levels) != len(radii):
        raise ValueError('A turned fastener needs as many radii as levels, at least two')
    if any(b < a - 1e-12 for a, b in zip(levels, levels[1:])):
        raise ValueError('The levels of a turned fastener must not go back along the axis')
    if max(radii) <= 0 or levels[-1] - levels[0] <= 0:
        raise ValueError('A turned fastener needs some length and some radius')
    bore = _num(raw.get('bore', 0.0), 'bore', nonnegative=True) / 2
    if bore and bore >= min(radii) * (1 - 1e-6):
        raise ValueError(f'The bore ({2 * bore * 1000:g} mm across) must be narrower than the thinnest part of the outline ({2 * min(radii) * 1000:g} mm)')
    inner_levels = [_num(v, 'innerLevels', nonnegative=True) for v in raw.get('innerLevels') or []]
    inner_radii = [_num(v, 'innerRadii', nonnegative=True) for v in raw.get('innerRadii') or []]
    if inner_levels or inner_radii:      # a hollow of its own outline (a bore that steps and widens), from the first level to the last
        if len(inner_levels) < 2 or len(inner_levels) != len(inner_radii):
            raise ValueError('The hollow of a turned fastener needs as many innerRadii as innerLevels, at least two')
        if abs(inner_levels[0] - levels[0]) > 1e-9 or abs(inner_levels[-1] - levels[-1]) > 1e-9:
            raise ValueError('The hollow must run from the first level to the last of the outline')
    helper = [1.0, 0.0, 0.0] if abs(axis[0]) < 0.9 else [0.0, 1.0, 0.0]
    side = _unit(_cross(axis, helper))
    place = lambda z, r: [at[i] + z * axis[i] + r * side[i] for i in range(3)]
    axis_end = [at[i] + axis[i] for i in range(3)]

    def turned(points):
        unique = [p for i, p in enumerate(points) if i == 0 or math.dist(p, points[i - 1]) > 1e-9]
        if len(unique) > 2 and math.dist(unique[0], unique[-1]) <= 1e-9:
            unique.pop()
        return {'op': 'revolve', 'profile': unique, 'axis_start': at, 'axis_end': axis_end, 'angle': 2 * math.pi}
    outer = [place(z, r) for z, r in zip(levels, radii)]
    if not (inner_levels and max(inner_radii) > 1e-9):
        outer += [place(levels[-1], bore), place(levels[0], bore)]
        return native_solid(turned(outer))
    # the hollow is turned on its own and taken out: one polygon with both outlines pinches against the axis where the hollow stops
    outer += [place(levels[-1], 0.0), place(levels[0], 0.0)]

    def reach(z):      # the least the outline reaches at z (both sides of a step)
        found = [ra + (rb - ra) * ((z - a) / (b - a) if b - a > 1e-12 else 0.0) for a, b, ra, rb in zip(levels, levels[1:], radii, radii[1:]) if a - 1e-12 <= z <= b + 1e-12]
        return min(found) if found else radii[-1]

    walk = []      # the hollow's own points (a step is two at one level), and the outline's levels in between, so the two never cross between stations
    for (za, ra), (zb, rb) in zip(zip(inner_levels, inner_radii), zip(inner_levels[1:], inner_radii[1:])):
        walk.append((za, ra))
        if zb - za > 1e-12:
            walk += [(z, ra + (rb - ra) * (z - za) / (zb - za)) for z in levels if za + 1e-12 < z < zb - 1e-12 and (not walk or abs(walk[-1][0] - z) > 1e-12)]
    walk.append((inner_levels[-1], inner_radii[-1]))
    walk = [(z, min(r, 0.97 * reach(z))) for z, r in walk]
    pad = 1e-6      # a hollow open at an end runs a micrometre past it, so the cut has no face exactly on the end's
    result, i = turned(outer), 0
    while i < len(walk):
        if walk[i][1] <= 1e-9:
            i += 1
            continue
        j = i
        while j + 1 < len(walk) and walk[j + 1][1] > 1e-9:
            j += 1
        # one cavity: the stations i..j, closed on the axis a station before and after (or a micrometre past the end it opens to)
        before = walk[i - 1][0] if i > 0 else walk[i][0] - pad
        after = walk[j + 1][0] if j + 1 < len(walk) else walk[j][0] + pad
        points = [place(before, 0.0)]
        points += [place(walk[i][0] - pad, walk[i][1])] if i == 0 else []
        points += [place(z, r) for z, r in walk[i:j + 1]]
        points += [place(walk[j][0] + pad, walk[j][1])] if j + 1 == len(walk) else []
        points += [place(after, 0.0)]
        result = {'op': 'boolean', 'kind': 'difference', 'a': result, 'b': turned(points)}
        i = j + 1
    return native_solid(result)


def op_turned_fastener(raw):
    return turned_fastener(raw)
