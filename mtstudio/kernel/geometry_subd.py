"""SubD (subdivision surface) solids: a coarse control cage of quads smoothed into a solid, as the Form workspace of Fusion (T-splines / SubD)
and the subdivision modellers of other CAD programs do: figures, faces, horses' heads, drapery, ergonomic handles, any organic shape.

The cage is a closed mesh of quads (four vertex numbers each, anticlockwise seen from outside). Catmull-Clark subdivision smooths it; edges
listed as creases stay sharp (crease rules: the edge point is the edge's midpoint, a vertex on two crease edges moves along them, a vertex
on more stays where it is). After `levels` subdivisions every face becomes one bicubic patch of the limit surface (bicubic_patches): exact, and so
curvature continuous with its neighbours, wherever four faces meet at every corner; beside a corner where three or five meet it is the
approximation of Loop and Schaefer (2008), whose patches share their edges and their tangent plane at the corners, then smoothed to share it all
along their edges (smooth_patches). They are sewn into one closed solid that the booleans, fillets and exports accept.
"""
from __future__ import annotations

import numpy as np


def _edge(a, b):
    return (a, b) if a < b else (b, a)


def subdivide(points, quads, creases=frozenset()):
    """One Catmull-Clark step. Returns (points, quads, creases): the four children of quad f are 4f .. 4f+3, child k starting at corner k
    of f as (V_k, E_k,k+1, F, E_k-1,k), so a face's grid can be followed down the levels (_grid)."""
    points = np.asarray(points, float)
    nv, nf = len(points), len(quads)
    face_point = np.array([points[list(q)].mean(axis=0) for q in quads])
    edge_faces, vertex_faces, vertex_edges = {}, [[] for _ in range(nv)], [set() for _ in range(nv)]
    for f, q in enumerate(quads):
        for k in range(4):
            a, b = q[k], q[(k + 1) % 4]
            edge_faces.setdefault(_edge(a, b), []).append(f)
            vertex_faces[a].append(f)
            vertex_edges[a].add(_edge(a, b))
            vertex_edges[b].add(_edge(a, b))
    for edge, faces in edge_faces.items():
        if len(faces) != 2:
            raise ValueError('The SubD cage must be closed: every edge shared by exactly two quads (an open edge or a fin was found)')
    edges = list(edge_faces)
    edge_index = {edge: nv + nf + i for i, edge in enumerate(edges)}
    edge_point = np.empty((len(edges), points.shape[1]))      # points may carry more than x, y, z: a scan fit subdivides the cage numbers themselves
    for i, edge in enumerate(edges):
        a, b = edge
        if edge in creases:
            edge_point[i] = (points[a] + points[b]) / 2
        else:
            f1, f2 = edge_faces[edge]
            edge_point[i] = (points[a] + points[b] + face_point[f1] + face_point[f2]) / 4
    vertex_point = np.empty_like(points)
    for v in range(nv):
        sharp = [e for e in vertex_edges[v] if e in creases]
        if len(sharp) > 2:
            vertex_point[v] = points[v]                                    # a corner: stays
        elif len(sharp) == 2:
            others = [e[0] if e[1] == v else e[1] for e in sharp]
            vertex_point[v] = (6 * points[v] + points[others[0]] + points[others[1]]) / 8
        else:
            n = len(vertex_faces[v])
            if n == 0:
                vertex_point[v] = points[v]
                continue
            f_avg = face_point[vertex_faces[v]].mean(axis=0)
            r_avg = np.mean([(points[a] + points[b]) / 2 for a, b in vertex_edges[v]], axis=0)
            vertex_point[v] = (f_avg + 2 * r_avg + (n - 3) * points[v]) / n
    new_points = np.vstack([vertex_point, face_point, edge_point])
    new_quads = []
    for f, q in enumerate(quads):
        fp = nv + f
        for k in range(4):
            a, nxt, prv = q[k], q[(k + 1) % 4], q[(k - 1) % 4]
            new_quads.append((a, edge_index[_edge(a, nxt)], fp, edge_index[_edge(prv, a)]))
    new_creases = set()
    for a, b in creases:
        if _edge(a, b) in edge_index:
            m = edge_index[_edge(a, b)]
            new_creases.add(_edge(a, m))
            new_creases.add(_edge(m, b))
    return new_points, new_quads, frozenset(new_creases)


def _grid(levels_quads, level, face, depth):
    """The (2^depth + 1)^2 vertex numbers of `face` of `level`, `depth` levels finer: g[i][j], i from its corner 0 toward corner 3, j toward
    corner 1."""
    q = levels_quads[level][face]
    if depth == 0:
        return np.array([[q[0], q[1]], [q[3], q[2]]])
    n = 2 ** depth
    h = n // 2
    grid = np.full((n + 1, n + 1), -1, dtype=np.int64)
    kids = [_grid(levels_quads, level + 1, 4 * face + k, depth - 1) for k in range(4)]
    for i in range(h + 1):
        for j in range(h + 1):
            grid[i, j] = kids[0][i, j]
            grid[j, n - i] = kids[1][i, j]
            grid[n - i, n - j] = kids[2][i, j]
            grid[n - j, i] = kids[3][i, j]
    return grid


def subdivide_soft(points, quads, creases=frozenset(), soft=None):
    """One step with soft creases too: `soft` maps an edge to how sharp it is, 0 (smooth) to 1 (a crease). Each new point is the smooth
    rule's and the crease rule's, blended by that weight (an edge point by its edge's, a vertex by its sharpest soft edge's); the two halves
    of a soft edge keep its weight. Returns (points, quads, creases, soft)."""
    soft = {_edge(a, b): float(w) for (a, b), w in (soft or {}).items() if float(w) > 0 and _edge(a, b) not in creases}
    smooth, new_quads, new_creases = subdivide(points, quads, creases)
    if not soft:
        return smooth, new_quads, new_creases, {}
    sharp, _, _ = subdivide(points, quads, frozenset(creases) | frozenset(soft))
    nv, nf = len(points), len(quads)
    order = []
    for q in quads:      # the edge numbering of subdivide: first seen, in quad order
        for k in range(4):
            edge = _edge(q[k], q[(k + 1) % 4])
            if edge not in order:
                order.append(edge)
    index = {edge: nv + nf + i for i, edge in enumerate(order)}
    weight = np.zeros(len(smooth))
    new_soft = {}
    for (a, b), w in soft.items():
        m = index[(a, b)]
        weight[m] = w
        weight[a], weight[b] = max(weight[a], w), max(weight[b], w)
        new_soft[_edge(a, m)] = w
        new_soft[_edge(m, b)] = w
    blended = smooth + weight[:, None] * (sharp - smooth)
    return blended, new_quads, new_creases, new_soft


MIRRORS = {'YZ': 0, 'XZ': 1, 'XY': 2}


def mirror_cage(points, quads, creases=(), weights=None, plane='', tolerance=1e-6):
    """A half cage made whole across the YZ, XZ or XY plane (x, y or z = 0): points on the plane are shared, the mirrored quads are turned
    round so they still face out, creases (and their weights) are mirrored too. The half is open along the plane; the whole is closed."""
    if not plane:
        return [list(p) for p in points], [tuple(q) for q in quads], [tuple(c) for c in creases], list(weights or [])
    if plane not in MIRRORS:
        raise ValueError('mirror is "", "YZ", "XZ" or "XY"')
    axis = MIRRORS[plane]
    points = [list(map(float, p)) for p in points]
    twin = {}
    whole = [list(p) for p in points]
    for i, p in enumerate(points):
        if abs(p[axis]) <= tolerance:
            whole[i][axis] = 0.0      # on the plane: shared by both halves
            twin[i] = i
        else:
            q = list(p)
            q[axis] = -q[axis]
            twin[i] = len(whole)
            whole.append(q)
    faces = [tuple(q) for q in quads] + [tuple(twin[v] for v in reversed(q)) for q in quads]
    pairs = [tuple(c) for c in creases]
    marks, kept = list(pairs), list(weights or [1.0] * len(pairs))
    for (a, b), w in zip(pairs, list(weights or [1.0] * len(pairs))):
        if (twin[a], twin[b]) != (a, b):
            marks.append((twin[a], twin[b]))
            kept.append(w)
    return whole, faces, marks, kept


def cage_mesh(points, quads, creases=(), levels=2):
    """The cage subdivided `levels` + 2 times: (points per level, quads per level)."""
    crease_set = frozenset(_edge(a, b) for a, b in creases)
    pts, qs = [np.asarray(points, float)], [list(map(tuple, quads))]
    cs = crease_set
    for _ in range(levels + 2):
        p, q, cs = subdivide(pts[-1], qs[-1], cs)
        pts.append(p)
        qs.append(q)
    return pts, qs


def bicubic_patches(points, quads, creases=frozenset()):
    """The limit surface of a cage (subdivided at least once, so that no face has two odd corners) as one 4 x 4 grid of Bezier points per quad: g[i][j], i from
    corner 0 toward corner 3, j toward corner 1. Until 2026-12-17 each patch was fitted alone through points of a finer level, and patches met at up to 6 degrees."""
    points = np.asarray(points, float)
    around = [[] for _ in range(len(points))]           # per vertex: (face, place in it)
    for f, q in enumerate(quads):
        for k in range(4):
            around[q[k]].append((f, k))
    sharp = [[] for _ in range(len(points))]
    for a, b in creases:
        sharp[a].append(b)
        sharp[b].append(a)
    inner = np.empty((len(quads), 4, 3))                # the Bezier point inside the face at each corner
    for f, q in enumerate(quads):
        for k in range(4):
            v, a, d, b = (points[q[(k + s) % 4]] for s in range(4))
            n = len(around[q[k]]) if not sharp[q[k]] else 4
            inner[f, k] = (n * v + 2 * a + 2 * b + d) / (n + 5)
    corner, along = np.empty_like(points), {}           # the point at each vertex, and the Bezier point next to it toward each neighbour
    for v, faces in enumerate(around):
        if not faces:
            continue
        n, here = len(faces), points[v]
        place = {quads[f][(k + 1) % 4]: (f, k) for f, k in faces}       # the face that starts at the edge to this neighbour, anticlockwise
        ring, at = [], next(iter(place))
        for _ in range(n):
            f, k = place[at]
            ring.append((at, f, k))
            at = quads[f][(k + 3) % 4]
        if len(sharp[v]) < 2 and n != 4 and not sharp[v]:
            middle = [(here + points[a]) / 2 for a, _, _ in ring]
            centre = [points[list(quads[f])].mean(axis=0) for _, f, _ in ring]
            corner[v] = (n * n * here + 4 * sum(points[a] for a, _, _ in ring) + sum(points[quads[f][(k + 2) % 4]] for _, f, k in ring)) / (n * (n + 5))
            turn = np.pi / n
            sigma = (4 + np.cos(turn) ** 2) ** -0.5
            size = (5 + np.cos(2 * turn) + np.cos(turn) * np.sqrt(18 + 2 * np.cos(2 * turn))) / 16
            for i, (a, _, _) in enumerate(ring):
                way = 2 / n * sum((1 - sigma * np.cos(turn)) * np.cos(2 * turn * j) * middle[(i + j) % n] + 2 * sigma * np.cos(2 * turn * j + turn) * centre[(i + j) % n] for j in range(n))
                along[v, a] = corner[v] + 2 / 3 * size * way
            continue
        for i, (a, f, k) in enumerate(ring):
            before = ring[i - 1]
            along[v, a] = (2 * here + points[a]) / 3 if a in sharp[v] else (inner[f, k] + inner[before[1], before[2]]) / 2
        if len(sharp[v]) == 2:
            corner[v] = (4 * here + points[sharp[v][0]] + points[sharp[v][1]]) / 6
        elif len(sharp[v]) > 2:
            corner[v] = here
        else:
            corner[v] = sum(along[v, a] for a, _, _ in ring) / n
    places = (((0, 0), (0, 1), (1, 1), (1, 0)), ((0, 3), (1, 3), (1, 2), (0, 2)), ((3, 3), (3, 2), (2, 2), (2, 3)), ((3, 0), (2, 0), (2, 1), (3, 1)))
    out = np.empty((len(quads), 4, 4, 3))
    for f, q in enumerate(quads):
        for k, (at, after, inside, before) in enumerate(places):
            out[f][at], out[f][after] = corner[q[k]], along[q[k], q[(k + 1) % 4]]
            out[f][inside], out[f][before] = inner[f, k], along[q[k], q[(k + 3) % 4]]
    return out


def _raised(grid):
    """A Bezier patch of degree n as the same patch of degree n + 1."""
    for axis in (0, 1):
        grid = np.moveaxis(grid, axis, 0)
        n = len(grid)
        share = (np.arange(n + 1) / n)[:, None, None]
        grid = np.moveaxis(share * np.concatenate([grid[:1], grid]) + (1 - share) * np.concatenate([grid, grid[-1:]]), 0, axis)
    return grid


def _rows(side, degree):
    """The poles along a side of a patch (from corner `side` to the next) and those one row in, as [(i, j)]."""
    corners = ((0, 0), (0, degree), (degree, degree), (degree, 0))
    a, b, c = corners[side], corners[(side + 1) % 4], corners[(side + 3) % 4]
    step, inward = [(q - p) // degree for p, q in zip(a, b)], [(q - p) // degree for p, q in zip(a, c)]
    edge = [(a[0] + k * step[0], a[1] + k * step[1]) for k in range(degree + 1)]
    return edge, [(i + inward[0], j + inward[1]) for i, j in edge]


def smooth_patches(patches, quads, creases=frozenset(), wanted_deg=0.02):
    """The patches with those that meet a neighbour at an angle (round an odd corner) made degree 5 and their inner poles moved, as little as it takes, until they meet
    it without one. Their edges and corners stay where they are. Solved together for all of them, since a pole beside a corner serves two edges."""
    from math import comb
    from mtstudio.kernel.blas_threads import one_thread
    sides = {}
    for f, q in enumerate(quads):
        for k in range(4):
            if _edge(q[k], q[(k + 1) % 4]) not in creases:
                sides.setdefault(_edge(q[k], q[(k + 1) % 4]), []).append((f, k))
    pairs = [pair for pair in sides.values() if len(pair) == 2]
    degree, at = 5, np.linspace(0, 1, 11)[1:-1]
    grids = {f: _raised(_raised(grid)) for f, grid in enumerate(patches)}
    row = np.array([[comb(degree, k) * u ** k * (1 - u) ** (degree - k) for k in range(degree + 1)] for u in at])
    slope = np.array([[degree * ((comb(degree - 1, k - 1) * u ** (k - 1) * (1 - u) ** (degree - k) if k else 0) - (comb(degree - 1, k) * u ** k * (1 - u) ** (degree - 1 - k) if k < degree else 0))
                       for k in range(degree + 1)] for u in at])

    def meeting(pair):
        """Per sample along the edge: the normal both patches should have there, and the two directions into them."""
        (f, k), (g, m) = pair
        one, two = _rows(k, degree), _rows(m, degree)
        edge = np.array([grids[f][p] for p in one[0]])
        left = row @ (np.array([grids[f][p] for p in one[1]]) - edge)
        right = row @ (np.array([grids[g][p] for p in two[1][::-1]]) - edge)
        normal = np.cross(slope @ edge, left - right)
        size = np.linalg.norm(normal, axis=1, keepdims=True)
        return normal / np.where(size > 1e-30, size, 1), left, right

    def angle(pair):
        normal, left, right = meeting(pair)
        (f, k), _ = pair
        along = slope @ np.array([grids[f][p] for p in _rows(k, degree)[0]])
        a, b = np.cross(along, left), np.cross(right, along)
        cosine = (a * b).sum(axis=1) / np.maximum(np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1), 1e-30)
        return np.degrees(np.arccos(np.clip(cosine, -1, 1))).max()
    rough = {f for pair in pairs if angle(pair) > wanted_deg for f, _ in pair}
    if not rough:
        return list(patches)
    touched = [pair for pair in pairs if {pair[0][0], pair[1][0]} & rough]
    group = {f: f for f in rough}      # patches that share an edge are solved together

    def root(f):
        while group[f] != f:
            f = group[f]
        return f
    for (f, _), (g, _) in touched:
        if f in rough and g in rough:
            group[root(f)] = root(g)
    for leader in {root(f) for f in rough}:
        mine = {f for f in rough if root(f) == leader}
        edges = [pair for pair in touched if {pair[0][0], pair[1][0]} & mine]
        unknown = {}
        for pair in edges:
            for f, k in pair:
                if f in mine:
                    for pole in _rows(k, degree)[1][1:-1]:
                        unknown.setdefault((f, pole), len(unknown))
        before, worst = {f: grids[f].copy() for f in mine}, [angle(pair) for pair in edges]
        reach = {f: np.ptp(grids[f].reshape(-1, 3), axis=0).max() for f in mine}
        for _ in range(6):      # the normal turns a little as the poles move
            matrix, wanted = np.zeros((len(edges) * len(at), 3 * len(unknown))), np.zeros(len(edges) * len(at))
            for e, pair in enumerate(edges):
                normal, left, right = meeting(pair)
                size = np.maximum(np.linalg.norm(left - right, axis=1), 1e-30)
                lines = slice(e * len(at), (e + 1) * len(at))
                wanted[lines] = -(normal * (left + right)).sum(axis=1) / size
                for which, (f, k) in enumerate(pair):
                    inside = _rows(k, degree)[1]
                    for place, pole in enumerate(inside if which == 0 else inside[::-1]):
                        column = unknown.get((f, pole))
                        if column is not None:
                            matrix[lines, 3 * column:3 * column + 3] += normal * (row[:, place] / size)[:, None]
            with one_thread():      # 20 OpenBLAS threads made this 20-30 times slower (blas_threads)
                u, s, v = np.linalg.svd(matrix, full_matrices=False)      # damped: a direction that hardly helps is hardly used
            moves = (v.T @ (s / (s * s + (3e-3 * s[0]) ** 2) * (u.T @ wanted))).reshape(-1, 3)
            for (f, pole), column in unknown.items():
                size = np.linalg.norm(moves[column])
                grids[f][pole] = grids[f][pole] + moves[column] * min(1.0, 0.1 * reach[f] / max(size, 1e-30))
        if max(angle(pair) for pair in edges) >= max(worst):      # no better: the patches as they were
            grids.update(before)
    return [grids[f] if f in rough else grid for f, grid in enumerate(patches)]


def subd_shape(points, quads, creases=(), levels=2, weights=None, mirror=''):
    """The SubD solid as an Open CASCADE shape (see the module docstring). `weights` gives each crease pair how sharp it is, 0 to 1 (none: all
    sharp); below 1 it is a soft crease, blended between smooth and sharp at every level. `mirror` YZ, XZ or XY makes a half cage whole."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeSolid, BRepBuilderAPI_Sewing
    from OCP.Geom import Geom_BezierSurface
    from OCP.GeomConvert import GeomConvert
    from OCP.ShapeFix import ShapeFix_Solid
    from mtstudio.kernel.occ_compat import array2_pnt
    from OCP.TopAbs import TopAbs_SHELL
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    from OCP.gp import gp_Pnt
    if levels < 0 or levels > 4:
        raise ValueError('SubD levels must be 0 to 4')
    points, quads, creases, weights = mirror_cage(points, quads, creases, weights, mirror)
    weights = list(weights) if weights else [1.0] * len(creases)
    if len(weights) != len(creases):
        raise ValueError(f'weights gives {len(weights)} values for {len(creases)} creases: one for each pair of crease points')
    if any(w < 0 or w > 1 for w in weights):
        raise ValueError('a crease weight is 0 (smooth) to 1 (sharp): 0 % to 100 %')
    hard = frozenset(_edge(a, b) for (a, b), w in zip(creases, weights) if w >= 1)
    soft = {_edge(a, b): w for (a, b), w in zip(creases, weights) if 0 < w < 1}
    mesh, faces, marks = np.asarray(points, float), [tuple(q) for q in quads], hard
    for _ in range(max(1, levels)):
        mesh, faces, marks, soft = subdivide_soft(mesh, faces, marks, soft)
    size = float(np.linalg.norm(mesh.max(axis=0) - mesh.min(axis=0)))
    sewing = BRepBuilderAPI_Sewing(max(1e-7, size * 1e-6))
    for patch in smooth_patches(bicubic_patches(mesh, faces, marks), faces, marks):
        array = array2_pnt(1, len(patch), 1, len(patch))
        for i in range(len(patch)):
            for j in range(len(patch)):
                array.SetValue(i + 1, j + 1, gp_Pnt(*patch[i, j]))
        sewing.Add(BRepBuilderAPI_MakeFace(GeomConvert.SurfaceToBSplineSurface_s(Geom_BezierSurface(array)), 1e-7).Face())
    sewing.Perform()
    shells = TopExp_Explorer(sewing.SewedShape(), TopAbs_SHELL)
    if not shells.More():
        raise ValueError('SubD: the patches did not close into a shell')
    solid = BRepBuilderAPI_MakeSolid(TopoDS.Shell(shells.Current())).Solid()
    fix = ShapeFix_Solid(solid)
    fix.Perform()
    return fix.Solid()


def box_cage(dx, dy, dz, centre=(0.0, 0.0, 0.0)):
    """A box cage (8 points, 6 quads, outward), a start for a SubD shape."""
    cx, cy, cz = centre
    x, y, z = dx / 2, dy / 2, dz / 2
    points = [(cx - x, cy - y, cz - z), (cx + x, cy - y, cz - z), (cx + x, cy + y, cz - z), (cx - x, cy + y, cz - z),
              (cx - x, cy - y, cz + z), (cx + x, cy - y, cz + z), (cx + x, cy + y, cz + z), (cx - x, cy + y, cz + z)]
    quads = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return points, quads


def _crosses(uv):
    """Whether two edges of the closed outline that do not share a corner cross each other."""
    return _crossing(uv) is not None


def _crossing(uv):
    """The first two edges of the closed outline that cross, as (i, j): edge i runs from point i to point i + 1; or None."""
    n = len(uv)

    def side(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    for i in range(n):
        a, b = uv[i], uv[(i + 1) % n]
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue                     # the closing edge shares corner 0 with the first
            c, d = uv[j], uv[(j + 1) % n]
            if side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0:
                return i, j
    return None


def _ear_triangles(uv):
    """Ear-clipping triangulation of a simple polygon (2D points in order, either winding): index triples, anticlockwise in uv."""
    n = len(uv)
    area = sum(uv[i][0] * uv[(i + 1) % n][1] - uv[(i + 1) % n][0] * uv[i][1] for i in range(n)) / 2
    order = list(range(n)) if area > 0 else list(range(n))[::-1]

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    def inside(p, a, b, c):
        return cross(a, b, p) >= -1e-15 and cross(b, c, p) >= -1e-15 and cross(c, a, p) >= -1e-15
    triangles, guard = [], 0
    while len(order) > 3:
        guard += 1
        if guard > 10 * n * n:
            raise ValueError('The outline could not be split into triangles: it must be a simple closed outline that does not cross itself')
        for k in range(len(order)):
            i, j, m = order[k - 1], order[k], order[(k + 1) % len(order)]
            a, b, c = uv[i], uv[j], uv[m]
            if cross(a, b, c) <= 1e-15:
                continue           # a reflex or straight corner is no ear
            if any(inside(uv[o], a, b, c) for o in order if o not in (i, j, m)):
                continue
            triangles.append((i, j, m))
            order.pop(k)
            break
    triangles.append(tuple(order))
    return triangles


def outline_cage(points, normal, thickness, layers=2):
    """A closed quad cage made from a flat outline (3D points on one plane, in order, not repeated) made `thickness` thick along `normal`,
    centred on the outline's plane. Each cap is the outline split into triangles (ear clipping: any simple outline, convex or not), each
    triangle into three quads (its centre and its edge midpoints); the side band has `layers` rows through the thickness and two columns
    per outline edge, so it shares the caps' edge midpoints. Returns (points, quads, rim): rim lists the outline's own edges on both caps
    as point-number pairs, for creases when the rims should stay sharp."""
    pts = np.asarray(points, float)
    n = len(pts)
    if n < 3:
        raise ValueError('An outline needs at least three points')
    normal = np.asarray(normal, float)
    normal = normal / np.linalg.norm(normal)
    u = pts[1] - pts[0]
    u = u - normal * np.dot(u, normal)
    u = u / np.linalg.norm(u)
    v = np.cross(normal, u)
    origin = pts.mean(axis=0)
    span = float(np.ptp(pts, axis=0).max())
    if any(abs(np.dot(p - origin, normal)) > 1e-6 * max(span, 1e-9) for p in pts):
        raise ValueError('The outline points must lie on one plane square to the normal')
    uv = [(float(np.dot(p - origin, u)), float(np.dot(p - origin, v))) for p in pts]
    crossing = _crossing(uv)
    if crossing:
        # page 21, class gap 10: qwen's knight outline crossed itself twice and the message did not say where
        i, j = crossing
        mm = lambda k: '(' + ', '.join(f'{float(x) * 1000:.4g}' for x in pts[k % n]) + ') mm'
        raise ValueError(f'The outline crosses itself: the edge from point {i + 1} {mm(i)} to point {i + 2} {mm(i + 1)} crosses the edge '
                         f'from point {j + 1} {mm(j)} to point {(j + 1) % n + 1} {mm(j + 1)}. The points must run in order round a simple closed '
                         f'outline that does not cross itself; points {i + 2} to {j + 1} are probably in the wrong order (reverse them) or one is misplaced')
    up = sum(uv[i][0] * uv[(i + 1) % n][1] - uv[(i + 1) % n][0] * uv[i][1] for i in range(n)) > 0   # the outline runs anticlockwise about the normal
    tris = _ear_triangles(uv)
    rows = layers + 1
    offsets = [(-0.5 + r / layers) * thickness for r in range(rows)]
    ring = []
    for k in range(n):               # ring point 2k is corner k, 2k + 1 the midpoint of edge k (k -> k + 1)
        ring.append(pts[k])
        ring.append((pts[k] + pts[(k + 1) % n]) / 2)
    m = 2 * n
    cage, index = [], {}
    for r, off in enumerate(offsets):
        for j, p in enumerate(ring):
            index[(r, j)] = len(cage)
            cage.append(p + normal * off)
    quads = []
    for r in range(rows - 1):        # the side band, facing out of the outline
        for j in range(m):
            a, b = index[(r, j)], index[(r, (j + 1) % m)]
            c, d = index[(r + 1, (j + 1) % m)], index[(r + 1, j)]
            quads.append((a, b, c, d) if up else (a, d, c, b))
    for cap_row, outward in ((0, -1), (rows - 1, 1)):
        off = offsets[cap_row]
        mids = {}

        def mid(i, j, cap_row=cap_row, off=off, mids=mids):
            if (i + 1) % n == j:
                return index[(cap_row, 2 * i + 1)]
            if (j + 1) % n == i:
                return index[(cap_row, 2 * j + 1)]
            key = (min(i, j), max(i, j))
            if key not in mids:
                mids[key] = len(cage)
                cage.append((pts[i] + pts[j]) / 2 + normal * off)
            return mids[key]
        for i, j, k in tris:          # anticlockwise in uv, so about +normal
            centre = len(cage)
            cage.append((pts[i] + pts[j] + pts[k]) / 3 + normal * off)
            corners = [index[(cap_row, 2 * i)], index[(cap_row, 2 * j)], index[(cap_row, 2 * k)]]
            edge_mid = [mid(i, j), mid(j, k), mid(k, i)]
            for t in range(3):
                q = (corners[t], edge_mid[t], centre, edge_mid[t - 1])    # anticlockwise about +normal
                quads.append(q if outward > 0 else q[::-1])
    rim = [(index[(cap_row, j)], index[(cap_row, (j + 1) % m)]) for cap_row in (0, rows - 1) for j in range(m)]
    return [tuple(p) for p in cage], quads, rim
