"""Collision shapes for a robot's parts: a few convex pieces per part, not one convex hull.

A physics engine checks convex shapes against each other. One hull per part fills every hollow in: the upper arm of a six-axis robot (a tube
between two joint housings) becomes a solid block, and the arm then "hits" its own base in poses where the real parts pass with room to spare.
Here a part is cut by planes into up to MOST pieces, each cut the one that takes the most empty space out of the hulls, and it stops when a
further cut would win back less than GAIN of the part's first hull. A box, a cylinder or a ball stays one piece.

Only numpy and scipy are used. Points are sampled on the part's faces, so a cut lands within SPACING of the true cut face; the pieces overlap
by that much, so no gap opens between them.
"""
from __future__ import annotations

import numpy as np

MOST = 6            # pieces per part at most
GAIN = 0.04         # a cut must take this share of the part's first hull volume out, or the part is left as it is
SAMPLES = 900       # points sampled on the faces, with up to as many corners again: what a cut is judged on
CONVEX = 0.88       # a part that fills this share of its own hull is taken as convex: one piece, no cuts tried
HULL_POINTS = 48    # corners kept per piece (MuJoCo's own hull of a mesh is capped the same way)
CUTS = (0.3, 0.5, 0.7)


def _hull(points):
    """(volume, corner indices) of the convex hull of points, or None when they are flat or too few."""
    from scipy.spatial import ConvexHull, QhullError
    if len(points) < 4:
        return None
    try:
        hull = ConvexHull(points)
    except (QhullError, ValueError):
        return None
    return float(hull.volume), hull.vertices


def surface_points(vertices, triangles, count=SAMPLES, seed=0) -> np.ndarray:
    """The part's corners and points spread evenly over its faces (by area), so a long flat face is not empty between its corners."""
    v = np.asarray(vertices, float).reshape(-1, 3)
    f = np.asarray(triangles, int).reshape(-1, 3)
    if not len(f):
        return v
    a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    total = float(area.sum())
    used = np.unique(f)
    corners = v[used]
    if len(corners) > count:
        corners = _furthest(corners, count)
    if total <= 0:
        return corners
    rng = np.random.default_rng(seed)
    pick = rng.choice(len(f), size=count, p=area / total)
    r1, r2 = np.sqrt(rng.random(count)), rng.random(count)
    inside = (1 - r1)[:, None] * a[pick] + (r1 * (1 - r2))[:, None] * b[pick] + (r1 * r2)[:, None] * c[pick]
    return np.vstack([corners, inside])


def _axes(points) -> np.ndarray:
    """The directions a part is cut across: its three principal axes."""
    centred = points - points.mean(axis=0)
    _, _, vt = np.linalg.svd(centred, full_matrices=False)
    return vt


def _best_cut(points, volume, overlap):
    """The plane cut of this point set that leaves the least hull volume: (volume saved, low points, high points, their volumes) or None."""
    best = None
    for axis in _axes(points):
        along = points @ axis
        low, high = float(along.min()), float(along.max())
        if high - low < 8 * overlap:
            continue
        for share in CUTS:
            cut = low + share * (high - low)
            one, two = points[along <= cut + overlap], points[along >= cut - overlap]
            h1, h2 = _hull(one), _hull(two)
            if h1 is None or h2 is None:
                continue
            saved = volume - h1[0] - h2[0]
            if best is None or saved > best[0]:
                best = (saved, one, two, h1[0], h2[0])
    return best


def solid_volume(vertices, triangles) -> float:
    """The volume a closed mesh encloses (signed tetrahedra from the origin); 0 for an open or empty one."""
    v = np.asarray(vertices, float).reshape(-1, 3)
    f = np.asarray(triangles, int).reshape(-1, 3)
    if not len(f):
        return 0.0
    return abs(float(np.einsum('ij,ij->i', v[f[:, 0]], np.cross(v[f[:, 1]], v[f[:, 2]])).sum()) / 6.0)


def pieces(vertices, triangles, most=MOST, gain=GAIN) -> list[np.ndarray]:
    """The part as convex pieces: a list of corner arrays (n x 3), one per piece. Empty when the part is flat or a line (the caller uses a thin box)."""
    points = surface_points(vertices, triangles)
    first = _hull(points)
    if first is None:
        return []
    if solid_volume(vertices, triangles) >= CONVEX * first[0]:
        most = 1
    size = float(np.linalg.norm(points.max(axis=0) - points.min(axis=0)))
    overlap = size / 60.0
    whole = first[0]
    parts = [(points, first[0])]
    while len(parts) < most:
        tried = [(_best_cut(pts, vol, overlap), n) for n, (pts, vol) in enumerate(parts)]
        tried = [(cut, n) for cut, n in tried if cut is not None]
        if not tried:
            break
        cut, n = max(tried, key=lambda row: row[0][0])
        if cut[0] < gain * whole:
            break
        parts[n:n + 1] = [(cut[1], cut[3]), (cut[2], cut[4])]
    out = []
    for pts, _ in parts:
        hull = _hull(pts)
        if hull is None:
            continue
        corners = pts[hull[1]]
        if len(corners) > HULL_POINTS:      # keep the corners that matter most: the furthest out along evenly spread directions
            corners = _furthest(corners, HULL_POINTS)
        out.append(np.ascontiguousarray(corners, float))
    return out


def _furthest(corners, count) -> np.ndarray:
    """`count` corners of a hull that keep its outline: the furthest corner along each of many directions spread over the sphere."""
    n = count
    k = np.arange(n) + 0.5
    phi, theta = np.arccos(1 - 2 * k / n), np.pi * (1 + 5 ** 0.5) * k
    directions = np.column_stack([np.cos(theta) * np.sin(phi), np.sin(theta) * np.sin(phi), np.cos(phi)])
    centred = corners - corners.mean(axis=0)
    chosen = list(dict.fromkeys(np.argmax(centred @ directions.T, axis=0).tolist()))
    return corners[chosen] if len(chosen) >= 4 else corners[:count]


def hull_volume(vertices) -> float:
    found = _hull(np.asarray(vertices, float).reshape(-1, 3))
    return found[0] if found else 0.0
