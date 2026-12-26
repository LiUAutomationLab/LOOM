"""A scan made ready for a clean surface (surfacing audit gap 18): its holes filled, lined up with the axes, and a SubD body fitted over it, so the scan becomes a smooth
solid with few control points that can be edited by hand."""
from __future__ import annotations

import numpy as np

from mtstudio.kernel.geometry_mesh_tools import OPERATIONS, _recipe, _value, _welded, mesh_of


# ---------------------------------------------------------------- holes
def _loops(triangles):
    """The open rims of a mesh, each as its vertex numbers in order."""
    after = {}
    for a, b, c in triangles:
        for p, q in ((a, b), (b, c), (c, a)):
            after[(p, q)] = True
    nxt = {}
    for (p, q) in after:
        if (q, p) not in after:
            if p in nxt:
                raise ValueError('The mesh has a place where two rims touch at one point: smooth or remesh it first')
            nxt[p] = q
    loops, seen = [], set()
    for start in nxt:
        if start in seen:
            continue
        loop, here = [], start
        while here not in seen:
            seen.add(here)
            loop.append(here)
            here = nxt.get(here)
            if here is None:
                raise ValueError('A rim of the mesh does not close')
        loops.append(loop)
    return loops


def fill_holes(mesh, recipe):
    """Every open rim up to `most` long closed by a smooth patch: rings drawn in toward the middle, then eased so the patch curves like the mesh round it."""
    vertices, triangles = _welded(np.asarray(mesh[0], float), np.asarray(mesh[1], int))
    vertices, triangles = list(map(np.array, vertices)), [tuple(t) for t in triangles]
    most, filled = recipe.get('most') or 0, 0
    for loop in _loops(triangles):
        rim = np.array([vertices[k] for k in loop])
        length = float(np.linalg.norm(np.diff(np.vstack((rim, rim[:1])), axis=0), axis=1).sum())
        if most and length > most:
            continue
        filled += 1
        middle, step = rim.mean(axis=0), length / len(loop)
        rings, ring = [], list(loop)
        count = max(0, int(np.linalg.norm(rim - middle, axis=1).mean() / step) - 1)
        for k in range(1, count + 1):      # rings of points, fewer each time, nearer the middle
            share = k / (count + 1)
            size = max(3, round(len(loop) * (1 - share)))
            new = []
            for j in range(size):
                at = rim[int(j * len(loop) / size)]
                vertices.append(at + (middle - at) * share)
                new.append(len(vertices) - 1)
            rings.append(new)
        vertices.append(middle)
        rings.append([len(vertices) - 1])
        outer = list(loop)
        for inner in rings:
            triangles += _band(outer, inner, vertices)
            outer = inner
        moved = [k for r in rings for k in r]
        _ease(vertices, triangles, moved)
    if not filled:
        raise ValueError('The mesh has no hole to fill' + (f' up to {most * 1000:.3g} mm round' if most else ''))
    return np.array(vertices), np.array(triangles)


def _band(outer, inner, vertices):
    """Triangles between two rings (the outer in the rim's order, which keeps the sides the right way out)."""
    out, i, j = [], 0, 0
    a, b = len(outer), len(inner)
    if b == 1:
        return [(outer[(k + 1) % a], outer[k], inner[0]) for k in range(a)]
    while i < a or j < b:
        if j >= b or (i < a and (i + 1) / a <= (j + 1) / b):
            out.append((outer[(i + 1) % a], outer[i % a], inner[j % b]))
            i += 1
        else:
            out.append((inner[(j + 1) % b], outer[i % a], inner[j % b]))
            j += 1
    return out


def _ease(vertices, triangles, moved, rounds=60):
    """The new points moved toward the middle of their neighbours, again and again with the rim held: a patch with no bumps that meets the mesh round it."""
    near = {k: set() for k in moved}
    for t in triangles:
        for p in t:
            if p in near:
                near[p].update(q for q in t if q != p)
    for _ in range(rounds):
        for k in moved:
            vertices[k] = np.mean([vertices[q] for q in near[k]], axis=0)


# ---------------------------------------------------------------- lining up
def align(mesh, recipe):
    """The mesh turned and moved so its longest direction lies along X and its thinnest along Z, its middle at the origin (or resting on the XY plane)."""
    vertices, triangles = np.asarray(mesh[0], float), np.asarray(mesh[1], int)
    corners = vertices[triangles]
    areas = np.linalg.norm(np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0]), axis=1) / 2
    middle = (corners.mean(axis=1) * areas[:, None]).sum(0) / areas.sum()
    spread = np.einsum('t,ti,tj->ij', areas, corners.mean(axis=1) - middle, corners.mean(axis=1) - middle)
    _, ways = np.linalg.eigh(spread)
    ways = ways[:, ::-1].T      # longest first
    if np.linalg.det(ways) < 0:      # a turn, never a mirror image, or the mesh would come out inside out
        ways[2] *= -1
    placed = (vertices - middle) @ ways.T
    for k in range(2):      # each way chosen so the heavier end lies on the plus side: the same scan always lands the same way
        if (placed[:, k] ** 3).sum() < 0:
            placed[:, k] *= -1
            placed[:, 2] *= -1
    if recipe.get('rest'):
        placed[:, 2] -= placed[:, 2].min()
    return placed, triangles


# ---------------------------------------------------------------- a SubD body over a scan
def box_net(counts, low, high):
    """A closed cage of quads round a box: counts quads along x, y and z, facing out."""
    nx, ny, nz = counts
    index, points = {}, []

    def point(i, j, k):
        key = (i, j, k)
        if key not in index:
            index[key] = len(points)
            points.append([low[a] + (high[a] - low[a]) * c / n for a, c, n in zip(range(3), key, counts)])
        return index[key]
    quads = []
    for axis, n in ((0, nx), (1, ny), (2, nz)):
        u, v = [a for a in range(3) if a != axis]
        for side in (0, n):
            for a in range(counts[u]):
                for b in range(counts[v]):
                    corner = lambda da, db: point(*[side if c == axis else (a + da if c == u else b + db) for c in range(3)])      # noqa: E731
                    q = [corner(0, 0), corner(1, 0), corner(1, 1), corner(0, 1)]
                    outward = (side == n) == ((u, v) in ((0, 1), (1, 2), (2, 0)))
                    quads.append(q if outward else q[::-1])
    return np.array(points, float), quads


def _limit_map(count, quads, depth=2):
    """The matrix that takes the cage points to points on the smooth surface itself (Catmull-Clark limit points of the cage subdivided `depth` times), and the
    finer quads. The subdivided net lies outside the surface, so a fit of the net alone gives a body that is too small."""
    from mtstudio.kernel.geometry_subd import subdivide
    base = np.eye(count)
    faces = [tuple(q) for q in quads]
    for _ in range(depth):
        base, faces, _ = subdivide(base, faces)
    ring, diagonal = [set() for _ in range(len(base))], [[] for _ in range(len(base))]
    for q in faces:
        for k in range(4):
            ring[q[k]].update((q[(k + 1) % 4], q[(k + 3) % 4]))
            diagonal[q[k]].append(q[(k + 2) % 4])
    limit = np.zeros((len(base), len(base)))
    for v in range(len(base)):      # the limit point: (n^2 v + 4 (edge neighbours) + (face diagonals)) / (n (n + 5))
        n = len(ring[v])
        limit[v, v] += n * n
        for u in ring[v]:
            limit[v, u] += 4
        for u in diagonal[v]:
            limit[v, u] += 1
        limit[v] /= n * (n + 5)
    return limit @ base, faces


def _onto(cage, samples, middle):
    """Each cage point moved along its line from the middle to where the scan lies that way (the mean of the scan places nearest that line)."""
    ways = samples - middle
    reach = np.linalg.norm(ways, axis=1)
    out = []
    for point in cage:
        way = (point - middle) / max(np.linalg.norm(point - middle), 1e-12)
        closest = np.argsort(-(ways @ way) / np.maximum(reach, 1e-12))[:12]
        out.append(middle + way * float((ways[closest] @ way).mean()))
    return np.array(out)


def _nearest(points, targets, chunk=2048):
    """For each point the number of the nearest target."""
    out = np.empty(len(points), int)
    t2 = (targets ** 2).sum(1)
    for s in range(0, len(points), chunk):
        p = points[s:s + chunk]
        out[s:s + chunk] = np.argmin(t2[None] - 2 * p @ targets.T, axis=1)
    return out


def fit_subd(vertices, triangles, counts, rounds=14, smooth=0.05):
    """(cage points, quads, the scan samples, the scan's size) of a box cage pulled onto a closed scan: each round, every fine point
    of the body is pulled to the nearest place of the scan and every place of the scan to the nearest fine point, with the cage kept even."""
    vertices, triangles = np.asarray(vertices, float), np.asarray(triangles, int)
    low, high = vertices.min(0), vertices.max(0)
    pad = (high - low) * 0.02
    cage, quads = box_net(counts, low - pad, high + pad)
    to_fine, fine_quads = _limit_map(len(cage), quads)
    corners = vertices[triangles]
    rng = np.random.default_rng(7)
    weights = np.linalg.norm(np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0]), axis=1)
    pick = rng.choice(len(triangles), size=min(6000, 4 * len(triangles)), p=weights / weights.sum())
    w = rng.random((len(pick), 2))
    flip = w.sum(1) > 1
    w[flip] = 1 - w[flip]
    samples = corners[pick, 0] + w[:, :1] * (corners[pick, 1] - corners[pick, 0]) + w[:, 1:] * (corners[pick, 2] - corners[pick, 0])
    middle = samples.mean(0)
    cage = _onto(cage, samples, middle)      # the cage starts on the scan, each point moved out from the middle, so no point has to slide past another
    near = [set() for _ in cage]
    for q in quads:
        for k in range(4):
            near[q[k]].update((q[(k + 1) % 4], q[(k + 3) % 4]))
    layout = np.eye(len(cage))      # each cage point kept where it lies among its neighbours at the start: the cage cannot fold
    for v, ring in enumerate(near):
        layout[v, list(ring)] -= 1 / len(ring)
    held = layout @ cage
    size = float(np.linalg.norm(high - low))
    for r in range(rounds):
        fine = to_fine @ cage
        to_scan = samples[_nearest(fine, samples)]
        from_scan = _nearest(samples, fine)
        rows = np.vstack((to_fine, to_fine[from_scan]))
        goals = np.vstack((to_scan, samples))
        keep = (smooth * (1 - r / rounds) + 0.01) * np.sqrt(len(rows) / len(cage))
        cage = np.linalg.lstsq(np.vstack((rows, keep * layout)), np.vstack((goals, keep * held)), rcond=None)[0]
    return cage, quads, samples, size


def gaps_to(shape, samples):
    """How far each sample lies from the shape's surface: to the tangent plane at the nearest point of a fine tessellation of it."""
    from mtstudio.kernel.geometry_mesh import solid_mesh
    size = float(np.linalg.norm(samples.max(0) - samples.min(0)))
    made = solid_mesh(shape, deflection=size * 5e-4, angular=0.2)
    vertices, triangles = _welded(np.asarray(made['vertices'], float), np.asarray(made['triangles'], int))
    corners = vertices[triangles]
    normal = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    normals = np.zeros_like(vertices)
    for k in range(3):
        np.add.at(normals, triangles[:, k], normal)
    normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-30)
    near = _nearest(samples, vertices)
    return np.abs(((samples - vertices[near]) * normals[near]).sum(1))


OPERATIONS.update({'fillHoles': lambda inputs, recipe: fill_holes(inputs[0], recipe), 'align': lambda inputs, recipe: align(inputs[0], recipe)})


def op_mesh_fill_holes(raw):
    from mtstudio.kernel.geometry_kernel import _num
    most = _num(raw.get('most') or 0, 'most')
    return _value({'kind': 'mesh_op', 'op': 'fillHoles', 'most': most, 'inputs': [_recipe(raw['mesh'], 'Fill holes')]})


def op_mesh_align(raw):
    return _value({'kind': 'mesh_op', 'op': 'align', 'rest': bool(raw.get('rest')), 'inputs': [_recipe(raw['mesh'], 'Line up')]})


def op_subd_from_mesh(raw):
    from mtstudio.kernel.geometry_construct import point_value
    from mtstudio.kernel.geometry_kernel import _num, build_shape, native_solid
    from mtstudio.kernel.geometry_mesh_import import open_edges
    vertices, triangles = mesh_of(_recipe(raw['mesh'], 'SubD from mesh'))
    if open_edges(triangles):
        raise ValueError('The scan has holes: fill them first (Fill holes), so the body knows where the skin runs')
    counts = [int(round(_num(raw.get(key) or 4, key, positive=True))) for key in ('countX', 'countY', 'countZ')]
    if min(counts) < 1 or max(counts) > 12:
        raise ValueError('Each count is 1 to 12 faces of the cage')
    cage, quads, samples, size = fit_subd(vertices, triangles, counts)
    spec = {'op': 'p29_subd', 'points': cage.tolist(), 'quads': [list(map(int, q)) for q in quads], 'creases': [], 'levels': 2}
    gaps = gaps_to(build_shape(spec), samples)
    solid = native_solid(spec)
    mean, most = float(gaps.mean()), float(gaps.max())
    solid.setdefault('warnings', []).append(f'The body lies on average {mean * 1000:.2g} mm from the scan, at most {most * 1000:.2g} mm'
                                            + (': give the cage more faces along the direction where the scan has more detail' if mean > size * 0.003 else ''))
    return {'solid': solid, 'points': [point_value(p) for p in cage.tolist()], 'faces': [int(k) for q in quads for k in q], 'deviation': mean}
