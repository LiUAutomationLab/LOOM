"""The distance between two shapes, checked (2026-12-14).

BRepExtrema_DistShapeShape looks for the nearest point of a free-form face from a fixed grid of starting points. On a face with many spans (the side of a cam
drawn as one closed spline, a loft) it can miss it, and then gives the distance to a rim without a word: a roller on a cam got a lift of 5 mm for 10.

So with a free-form face or edge in play the answer is held against a mesh of the two shapes, which cannot miss by more than its own chord error. When the mesh
comes nearer than that, the search is made again: on the faces cut into pieces, then on the patch of the face that the mesh points at.

`distance(a, b)` gives the BRepExtrema object itself (Value, PointOnShape1 and so on). Plain shapes (planes, cylinders, cones, spheres, rings, lines, circles)
cost nothing more than before. Its supports may be a piece of a face: a caller that reads them uses BRepExtrema itself.
"""
from __future__ import annotations

import math
from threading import Lock

import numpy as np

CHORD = 0.001        # the mesh's chord error, as a share of the shape's size
KEPT = 48            # meshes kept (they are made in the shape's own place, so a part that moves uses the same one)
PAIRS = 4_000_000    # node and triangle pairs looked at in one go
_meshes: list = []
_lock = Lock()


def _raw(a, b):
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    return BRepExtrema_DistShapeShape(a, b)


def _explored(shape, kind):
    from OCP.TopExp import TopExp_Explorer
    walk, found = TopExp_Explorer(shape, kind), []
    while walk.More():
        found.append(walk.Current())
        walk.Next()
    return found


def _faces(shape):
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopoDS import TopoDS
    return [TopoDS.Face(item) for item in _explored(shape, TopAbs_FACE)]


def _edges(shape):
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopoDS import TopoDS
    return [TopoDS.Edge(item) for item in _explored(shape, TopAbs_EDGE)]


def _free_face(face):
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Plane, GeomAbs_Sphere, GeomAbs_Torus
    return BRepAdaptor_Surface(face, False).GetType() not in (GeomAbs_Plane, GeomAbs_Cylinder, GeomAbs_Cone, GeomAbs_Sphere, GeomAbs_Torus)


def _free_edge(edge):
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Ellipse, GeomAbs_Line
    return not BRep_Tool.Degenerated_s(edge) and BRepAdaptor_Curve(edge).GetType() not in (GeomAbs_Line, GeomAbs_Circle, GeomAbs_Ellipse)


class _Mesh:
    """Nodes and triangles of a shape in its own place. A loose edge is a row of flat triangles."""

    def __init__(self, shape):
        from OCP.BRep import BRep_Tool
        self.shape = shape
        self.faces, self.edges = _faces(shape), []
        if not self.faces:
            self.edges = [edge for edge in _edges(shape) if not BRep_Tool.Degenerated_s(edge)]
        self.free = any(map(_free_face, self.faces)) or any(map(_free_edge, self.edges))
        self.ready = False

    def make(self):
        """Filled only when a free-form shape takes part."""
        if self.ready:
            return self
        from OCP.BRep import BRep_Tool
        from OCP.BRepAdaptor import BRepAdaptor_Curve
        from OCP.BRepBndLib import BRepBndLib
        from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
        from OCP.BRepMesh import BRepMesh_IncrementalMesh
        from OCP.Bnd import Bnd_Box
        from OCP.TopLoc import TopLoc_Location
        box = Bnd_Box()
        BRepBndLib.Add_s(self.shape, box, False)
        size = 1e-6 if box.IsVoid() else math.sqrt(box.SquareExtent())
        self.chord = CHORD * size
        nodes, triangles, owner, uv, start = [], [], [], [], 0
        if self.faces:
            copy = BRepBuilderAPI_Copy(self.shape, True, False).Shape()      # the shape's own mesh (what is drawn) stays as it is
            BRepMesh_IncrementalMesh(copy, self.chord, False, 0.35, False)
            for index, face in enumerate(_faces(copy)):
                place = TopLoc_Location()
                mesh = BRep_Tool.Triangulation_s(face, place)
                if mesh is None:
                    continue
                move = place.Transformation()
                points = [mesh.Node(i).Transformed(move) for i in range(1, mesh.NbNodes() + 1)]
                nodes += [(p.X(), p.Y(), p.Z()) for p in points]
                uv += [(mesh.UVNode(i).X(), mesh.UVNode(i).Y()) if mesh.HasUVNodes() else (math.nan, math.nan) for i in range(1, mesh.NbNodes() + 1)]
                for i in range(1, mesh.NbTriangles() + 1):
                    triangles.append([start + corner - 1 for corner in mesh.Triangle(i).Get()])
                owner += [index] * len(points)
                start += len(points)
        for index, edge in enumerate(self.edges):
            curve = BRepAdaptor_Curve(edge)
            count = 400 if _free_edge(edge) else 60
            low, high = curve.FirstParameter(), curve.LastParameter()
            for k in range(count + 1):
                at = low + (high - low) * k / count
                p = curve.Value(at)
                nodes.append((p.X(), p.Y(), p.Z()))
                uv.append((at, 0.0))
                owner.append(index)
                if k:
                    triangles.append([start + k - 1, start + k, start + k])
            start += count + 1
        if not self.faces and not self.edges:
            from OCP.TopAbs import TopAbs_VERTEX
            from OCP.TopoDS import TopoDS
            for item in _explored(self.shape, TopAbs_VERTEX):
                p = BRep_Tool.Pnt_s(TopoDS.Vertex(item))
                nodes.append((p.X(), p.Y(), p.Z()))
        self.nodes, self.triangles = np.array(nodes, float).reshape(-1, 3), np.array(triangles, int).reshape(-1, 3)
        self.owner, self.uv, self.ready = owner, uv, True
        return self


def _mesh(shape):
    """(the mesh in the shape's own place, its location as a 3 x 4 matrix)."""
    from OCP.TopAbs import TopAbs_VERTEX
    from OCP.TopLoc import TopLoc_Location
    if shape.ShapeType() == TopAbs_VERTEX:
        return _Mesh(shape), np.eye(4)[:3]
    home = shape.Located(TopLoc_Location())
    with _lock:
        found = next((mesh for mesh in _meshes if mesh.shape.IsPartner(home)), None)
        if found is None:
            found = _Mesh(home)
        else:
            _meshes.remove(found)
        _meshes.append(found)      # the last used stand at the end
        del _meshes[:-KEPT]
    move = shape.Location().Transformation()
    return found, np.array([[move.Value(r, c) for c in range(1, 5)] for r in range(1, 4)])


def _near_triangles(points, corners, best):
    """(distance, index of the point, index of the triangle) of the nearest pair under `best`, else (best, -1, -1)."""
    if not len(points) or not len(corners):
        return best, -1, -1
    step, where = max(1, PAIRS // len(corners)), (-1, -1)
    a, b, c = corners[:, 0], corners[:, 1], corners[:, 2]
    ab, ac = b - a, c - a
    normal = np.cross(ab, ac)
    area = np.einsum('ij,ij->i', normal, normal)
    flat = area > 1e-30
    sides = ((a, ab), (b, c - b), (c, -ac))
    lengths = [np.maximum(np.einsum('ij,ij->i', way, way), 1e-300) for _, way in sides]
    for low in range(0, len(points), step):
        p = points[low:low + step, None, :]
        far = np.full((p.shape[0], len(corners)), np.inf)
        inside = np.broadcast_to(flat, far.shape).copy()
        for (start, way), length in zip(sides, lengths):
            away = p - start
            t = np.clip(np.einsum('ijk,jk->ij', away, way) / length, 0, 1)
            gap = away - t[:, :, None] * way
            far = np.minimum(far, np.einsum('ijk,ijk->ij', gap, gap))
            inside &= np.einsum('ijk,jk->ij', np.cross(np.broadcast_to(way, away.shape), away), normal) >= 0
        height = np.einsum('ijk,jk->ij', p - a, normal) ** 2 / np.where(flat, area, 1)
        far = np.where(inside, np.minimum(far, height), far)
        at = int(far.argmin())
        value = math.sqrt(far.flat[at])
        if value < best:
            best, where = value, (low + at // len(corners), at % len(corners))
    return best, *where


def _bracket(a, b, limit):
    """The distance between the two meshes when it is under `limit`, the sum of their chord errors, and the node of each side it was found at."""
    (one, place), (two, other) = _mesh(a), _mesh(b)
    if not (one.free or two.free):
        return None
    one.make(), two.make()
    sides = [(mesh.nodes @ move[:, :3].T + move[:, 3], mesh) for mesh, move in ((one, place), (two, other))]
    if any(not len(points) for points, _ in sides):
        return None
    best, found = limit + one.chord * _scale(place) + two.chord * _scale(other), None
    for flip in (False, True):
        (points, mesh), (others, target) = sides[::-1] if flip else sides
        low, high = others.min(0), others.max(0)
        near = np.flatnonzero(np.linalg.norm(np.maximum(np.maximum(low - points, points - high), 0), axis=1) < best)      # the others cannot come nearer
        corners = others[target.triangles] if len(target.triangles) else np.empty((0, 3, 3))
        if len(near) and len(corners):
            low, high = points[near].min(0), points[near].max(0)
            keep = np.flatnonzero(np.linalg.norm(np.maximum(np.maximum(low - corners.max(1), corners.min(1) - high), 0), axis=1) < best)
            value, at, triangle = _near_triangles(points[near], corners[keep], best)
            if at >= 0:
                best = value
                corner = min(target.triangles[keep[triangle]], key=lambda k: np.linalg.norm(others[k] - points[near[at]]))
                found = (int(corner), int(near[at])) if flip else (int(near[at]), int(corner))
    return best, one.chord * _scale(place) + two.chord * _scale(other), found, (one, two)


def _scale(move):
    return float(np.linalg.norm(move[:, 0])) or 1.0


def _pieces(shape, count):
    """The shape with its closed faces and edges cut into `count` + 1 pieces."""
    from OCP.ShapeUpgrade import ShapeUpgrade_ShapeDivideClosed
    try:
        cut = ShapeUpgrade_ShapeDivideClosed(shape)
        cut.SetNbSplitPoints(count)
        cut.Perform()
        result = cut.Result()
        return shape if result is None or result.IsNull() else result
    except Exception:      # noqa: BLE001  (a face that cannot be cut: the patch is tried next)
        return shape


def _patch(shape, mesh, node, share):
    """(the piece of the face or edge round a node of the mesh, a test that a point of it lies on the shape)."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace
    from OCP.BRep import BRep_Tool
    from OCP.BRepTools import BRepTools
    index, (u, v) = mesh.owner[node], mesh.uv[node]
    if not mesh.faces:
        edge = [item for item in _edges(shape) if not BRep_Tool.Degenerated_s(item)][index]
        curve = BRepAdaptor_Curve(edge)
        low, high = curve.FirstParameter(), curve.LastParameter()
        reach = (high - low) * share
        return BRepBuilderAPI_MakeEdge(curve.Curve().Curve(), max(low, u - reach), min(high, u + reach)).Edge().Moved(shape.Location()), lambda point: True
    face = _faces(shape)[index]
    if not _free_face(face) or math.isnan(u):
        return face, lambda point: True
    surface = BRep_Tool.Surface_s(face)
    low_u, high_u, low_v, high_v = BRepTools.UVBounds_s(face)
    wide, tall = (high_u - low_u) * share, (high_v - low_v) * share
    piece = BRepBuilderAPI_MakeFace(surface, max(low_u, u - wide), min(high_u, u + wide), max(low_v, v - tall), min(high_v, v + tall), 1e-7).Face()

    def on_face(point):      # the patch may reach past the outline of the face: such a point does not count
        from OCP.BRepClass import BRepClass_FaceClassifier
        from OCP.TopAbs import TopAbs_IN, TopAbs_ON
        return BRepClass_FaceClassifier(face, point, 1e-6).State() in (TopAbs_IN, TopAbs_ON)
    return piece, on_face


def distance(a, b):
    """The distance between two shapes as a BRepExtrema object, searched again where the first search missed a free-form face."""
    best = _raw(a, b)
    if not best.IsDone() or best.Value() <= 1e-9:
        return best
    if _plain(a) and _plain(b):
        return best
    seen = _bracket(a, b, best.Value())
    if seen is None or seen[2] is None:
        return best
    if seen[0] >= best.Value() - seen[1] - 1e-9:      # a small miss hides under the chord error: one look round the nearest node finds it
        return _smaller(best, _round(a, b, seen, (0.06,)))
    goal = seen[0] + seen[1]
    for count in (3, 7, 1):
        again = _raw(_pieces(a, count), _pieces(b, count))
        best = _smaller(best, again)
        if best.Value() <= goal:
            break
    return _smaller(best, _round(a, b, seen, (0.06, 0.15)))


def _plain(shape):
    from OCP.TopAbs import TopAbs_VERTEX
    return shape.ShapeType() == TopAbs_VERTEX or not _mesh(shape)[0].free


def _smaller(best, other):
    return other if other is not None and other.IsDone() and other.NbSolution() and other.Value() < best.Value() - 1e-12 else best


def _round(a, b, seen, shares):
    """The distance between the patches round the nearest nodes, when its points lie on the shapes."""
    from OCP.TopAbs import TopAbs_VERTEX
    found = None
    for share in shares:
        try:
            pieces = [(shape, lambda point: True) if shape.ShapeType() == TopAbs_VERTEX else _patch(shape, mesh, node, share) for shape, mesh, node in zip((a, b), seen[3], seen[2])]
            again = _raw(pieces[0][0], pieces[1][0])
            if again.IsDone() and again.NbSolution() and pieces[0][1](again.PointOnShape1(1)) and pieces[1][1](again.PointOnShape2(1)):
                found = again if found is None or again.Value() < found.Value() else found
        except Exception:      # noqa: BLE001  (a patch that cannot be made: the answers so far stand)
            continue
    return found
