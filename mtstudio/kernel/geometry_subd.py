"""SubD (subdivision surface) solids: a coarse control cage of quads smoothed into a solid, as the Form workspace of Fusion (T-splines / SubD)
and the subdivision modellers of other CAD programs do: figures, faces, horses' heads, drapery, ergonomic handles, any organic shape.

The cage is a closed mesh of quads (four vertex numbers each, anticlockwise seen from outside). Catmull-Clark subdivision smooths it; edges
listed as creases stay sharp (crease rules: the edge point is the edge's midpoint, a vertex on two crease edges moves along them, a vertex
on more stays where it is). After `levels` subdivisions every face becomes one bicubic B-spline patch through the 5 x 5 grid of points two
levels finer on that face; neighbouring patches interpolate the same points along their shared edge with the same uniform parameters, so
they meet exactly and are sewn into one closed solid that the booleans, fillets and exports accept.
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
    edge_point = np.empty((len(edges), 3))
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


def subd_shape(points, quads, creases=(), levels=2):
    """The SubD solid as an Open CASCADE shape (see the module docstring)."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeSolid, BRepBuilderAPI_Sewing
    from OCP.GeomAPI import GeomAPI_PointsToBSplineSurface
    from OCP.Approx import Approx_ParametrizationType
    from OCP.GeomAbs import GeomAbs_C2
    from OCP.ShapeFix import ShapeFix_Solid
    from mtstudio.kernel.occ_compat import array2_pnt
    from OCP.TopAbs import TopAbs_SHELL
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    from OCP.gp import gp_Pnt
    if levels < 0 or levels > 4:
        raise ValueError('SubD levels must be 0 to 4')
    pts, qs = cage_mesh(points, quads, creases, levels)
    fine = pts[levels + 2]
    size = float(np.linalg.norm(fine.max(axis=0) - fine.min(axis=0)))
    sewing = BRepBuilderAPI_Sewing(max(1e-7, size * 1e-6))
    for face in range(len(qs[levels])):
        grid = _grid(qs, levels, face, 2)
        array = array2_pnt(1, 5, 1, 5)
        for i in range(5):
            for j in range(5):
                array.SetValue(i + 1, j + 1, gp_Pnt(*fine[grid[i, j]]))
        fit = GeomAPI_PointsToBSplineSurface()
        fit.Interpolate(array, Approx_ParametrizationType.Approx_IsoParametric, False)
        if not fit.IsDone():
            raise ValueError('SubD: a patch could not be made (the cage may fold over itself)')
        sewing.Add(BRepBuilderAPI_MakeFace(fit.Surface(), 1e-7).Face())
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
