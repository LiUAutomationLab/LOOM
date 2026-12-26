"""The same fillet or bevel, made again edge by edge when Open CASCADE leaves the blends apart at a shallow corner (loose_corners.py).

Open CASCADE follows an outline through every corner under 0.1 rad as if it were smooth and does not trim the blends there. Nothing about the
shape asked for is unclear, though: between flat faces the round along an edge is a cylinder, two of them meet on the plane halfway between their
edges, and three meet in a ball. So the sliver outside each cylinder is taken off as a solid of its own, all in one cut. The outline stays as it
was drawn: no corner is smoothed away.

Only for straight edges that stick out, between flat faces, with one size, where every end of an edge is one of
- a corner of a rim: two treated edges that share a face (they meet on the halfway plane), or
- a corner of a body rounded all over: three treated edges (a ball, as Open CASCADE makes it), or
- the end of the blend, where it runs out over the faces that end the edge.
An edge between two sides that turn less than 0.1 rad is left as it is in a body rounded all over: rounding it would move the surface by less
than 0.13 % of the radius (0.005 mm for 4 mm). Anything else is refused with None, and the caller keeps what it had.
"""
import math

import numpy as np

SMOOTH = 0.1       # radians: corners shallower than this are the ones Open CASCADE runs through
MOST_EDGES = 400


class _Unfit(Exception):
    """This fillet is not one this module makes."""


def _unit(vector):
    size = float(np.linalg.norm(vector))
    if size < 1e-12:
        raise _Unfit
    return vector / size


def _polyhedron(quads):
    """The solid inside flat faces given as lists of points."""
    from OCP.BRep import BRep_Builder
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon, BRepBuilderAPI_Sewing
    from OCP.gp import gp_Pnt
    sewing = BRepBuilderAPI_Sewing(1e-7)
    for quad in quads:
        wire = BRepBuilderAPI_MakePolygon()
        for point in quad:
            wire.Add(gp_Pnt(*map(float, point)))
        wire.Close()
        face = BRepBuilderAPI_MakeFace(wire.Wire(), True)
        if not face.IsDone():
            raise _Unfit
        sewing.Add(face.Face())
    sewing.Perform()
    return _closed(sewing.SewedShape())


def _closed(shell):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeSolid
    from OCP.BRepLib import BRepLib
    from OCP.TopAbs import TopAbs_SHELL
    from mtstudio.kernel.occ_compat import occ_shell
    if shell.IsNull() or shell.ShapeType() != TopAbs_SHELL:
        raise _Unfit
    made = BRepBuilderAPI_MakeSolid(occ_shell(shell))
    solid = made.Solid()
    BRepLib.OrientClosedSolid_s(solid)
    return solid


class _Edge:
    """A straight convex edge between two flat faces: its ends, the normals of the faces, and the two lines where the blend touches them."""

    def __init__(self, edge, faces, size):
        from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
        from OCP.GeomAbs import GeomAbs_Line, GeomAbs_Plane
        from OCP.TopAbs import TopAbs_REVERSED
        from mtstudio.kernel.occ_compat import occ_face
        curve = BRepAdaptor_Curve(edge)
        if curve.GetType() != GeomAbs_Line or len(faces) != 2 or faces[0].IsSame(faces[1]):
            raise _Unfit
        self.edge, self.faces = edge, faces
        self.ends = [np.array(curve.Value(t).Coord()) for t in (curve.FirstParameter(), curve.LastParameter())]
        self.along, self.normals = _unit(self.ends[1] - self.ends[0]), []
        for face in faces:
            surface = BRepAdaptor_Surface(occ_face(face))
            if surface.GetType() != GeomAbs_Plane:
                raise _Unfit
            normal = np.array(surface.Plane().Axis().Direction().Coord())
            if not surface.Plane().Direct():
                normal = -normal      # a left-handed plane: its own normal is the other way
            self.normals.append(-normal if occ_face(face).Orientation() == TopAbs_REVERSED else normal)
        self.turn = math.acos(float(np.clip(self.normals[0] @ self.normals[1], -1, 1)))
        self.size = size

    def contacts(self, kind):
        """From a point of the edge to where the blend leaves each face, and to the middle of the ball that rolls there."""
        n, m = self.normals
        into = [_unit(m_ - (m_ @ n_) * n_) * -1 for n_, m_ in ((n, m), (m, n))]      # along each face, away from the edge
        back = self.size * math.tan(self.turn / 2) if kind == 'fillet' else self.size
        return into[0] * back, into[1] * back, into[0] * back - n * self.size


def _section(edge, at, kind):
    """The three-sided section of the sliver at a point of the edge: corner, contact, contact."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
    from OCP.GC import GC_MakeArcOfCircle
    from OCP.gp import gp_Pnt, gp_Vec
    first, last, _ = edge.contacts(kind)
    corner, a, b = gp_Pnt(*at), gp_Pnt(*(at + first)), gp_Pnt(*(at + last))
    across = BRepBuilderAPI_MakeEdge(a, b) if kind != 'fillet' else BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(a, gp_Vec(a, corner), b).Value())
    wire = BRepBuilderAPI_MakeWire()
    for side in (BRepBuilderAPI_MakeEdge(corner, a), across, BRepBuilderAPI_MakeEdge(b, corner)):
        wire.Add(side.Edge())
    face = BRepBuilderAPI_MakeFace(wire.Wire(), True)
    if not face.IsDone():
        raise _Unfit
    return face.Face()


def _ball_corner(vertex, edges, size):
    """(sliver outside the ball where three rounds meet, {edge: where its own round starts})."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeSphere
    from OCP.gp import gp_Pnt
    normals = []
    for edge in edges:
        for face, normal in zip(edge.faces, edge.normals):
            if not any(face.IsSame(other) for other, _ in normals):
                normals.append((face, normal))
    if len(normals) != 3:
        raise _Unfit
    matrix = np.array([normal for _, normal in normals])
    if abs(np.linalg.det(matrix)) < 1e-3:
        raise _Unfit
    centre = vertex + np.linalg.solve(matrix, -size * np.ones(3))
    foot = {}
    for edge in edges:
        foot[id(edge)] = vertex + ((centre - vertex) @ edge.along) * edge.along
    on_face = [centre + size * normal for _, normal in normals]
    touching = lambda i: [edge for edge in edges if any(face.IsSame(normals[i][0]) for face in edge.faces)]
    quads = []
    for i in range(3):
        pair = touching(i)
        if len(pair) != 2:
            raise _Unfit
        quads.append([vertex, foot[id(pair[0])], on_face[i], foot[id(pair[1])]])
    for edge in edges:
        i, j = [i for i in range(3) if any(face.IsSame(normals[i][0]) for face in edge.faces)]
        quads.append([foot[id(edge)], on_face[i], centre, on_face[j]])
    cut = BRepAlgoAPI_Cut(_polyhedron(quads), BRepPrimAPI_MakeSphere(gp_Pnt(*centre), size).Shape())
    if not cut.IsDone():
        raise _Unfit
    return cut.Shape(), foot


def _tool(edge, ends, kind):
    """The sliver along an edge. Each of `ends` is (point, None) for a square end or (point, normal) for one on a halfway plane, which the
    sliver has to reach past its own end (a corner that turns inward)."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeHalfSpace, BRepPrimAPI_MakePrism
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.gp import gp_Dir, gp_Pln, gp_Pnt, gp_Vec
    (start, first), (end, last) = ends
    if (end - start) @ edge.along <= 1e-9:
        raise _Unfit      # the rounds at the two ends of this edge run into each other
    reach = 2 * edge.size * max(1.0, math.tan(edge.turn / 2))
    a = start - edge.along * (reach if first is not None else 0)
    b = end + edge.along * (reach if last is not None else 0)
    solid = BRepPrimAPI_MakePrism(_section(edge, a, kind), gp_Vec(*(b - a))).Shape()
    for point, normal, inner in ((start, first, 1), (end, last, -1)):
        if normal is None:
            continue
        plane = BRepBuilderAPI_MakeFace(gp_Pln(gp_Pnt(*point), gp_Dir(*normal))).Face()
        side = point + edge.along * inner * reach
        cut = BRepAlgoAPI_Common(solid, BRepPrimAPI_MakeHalfSpace(plane, gp_Pnt(*side)).Solid())
        if not cut.IsDone():
            raise _Unfit
        solid = cut.Shape()
    return solid


def _run_out(base, edge, point, side):
    """How far past the end of an edge its sliver goes to leave through the faces that end it: nothing when they are square to the edge."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Plane
    from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED, TopAbs_VERTEX
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_face, occ_vertex
    out, past = edge.along * (1 if side else -1), 0.0
    faces = TopExp_Explorer(base, TopAbs_FACE)
    while faces.More():
        face = occ_face(faces.Current())
        faces.Next()
        if any(face.IsSame(own) for own in edge.faces):
            continue
        corners = TopExp_Explorer(face, TopAbs_VERTEX)
        while corners.More() and np.linalg.norm(np.array(BRep_Tool.Pnt_s(occ_vertex(corners.Current())).Coord()) - point) > 1e-7:
            corners.Next()
        if not corners.More():
            continue
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() != GeomAbs_Plane:
            raise _Unfit
        normal = np.array(surface.Plane().Axis().Direction().Coord()) * (1 if surface.Plane().Direct() else -1)
        square = float(normal @ out) * (-1 if face.Orientation() == TopAbs_REVERSED else 1)
        if square < 0.5:      # a wall the blend runs into, or a face it leaves at a flat slant
            raise _Unfit
        past = max(past, 1.5 * edge.size * max(1.0, math.tan(edge.turn / 2)) * math.sqrt(max(0.0, 1 - square * square)) / square)
    return out * past


def _slivers(base, selected, size, kind):
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
    from OCP.TopExp import TopExp
    from mtstudio.kernel.geometry_kernel import _edge_concavity
    from mtstudio.kernel.occ_compat import shape_ancestor_map
    owners = shape_ancestor_map()
    TopExp.MapShapesAndAncestors_s(base, TopAbs_EDGE, TopAbs_FACE, owners)
    concavity = _edge_concavity(base)
    edges = []
    for edge in selected:
        edges.append(_Edge(edge, list(owners.FindFromKey(edge)), size))
        if 'concave' in concavity(edge) and edges[-1].turn >= SMOOTH:
            raise _Unfit
    places = []      # [point, [(edge, 0 or 1)]]
    for edge in edges:
        for side, point in enumerate(edge.ends):
            place = next((row for row in places if np.linalg.norm(row[0] - point) < 1e-7), None)
            if place is None:
                places.append(place := [point, []])
            place[1].append((edge, side))
    shallow = {id(edge) for edge in edges if edge.turn < SMOOTH}
    ends, tools = {}, []
    for point, meeting in places:
        meeting = [row for row in meeting if id(row[0]) not in shallow]
        if len(meeting) == 3 and kind == 'fillet':
            sliver, foot = _ball_corner(point, [edge for edge, _ in meeting], size)
            tools.append(sliver)
            for edge, side in meeting:
                ends[id(edge), side] = (foot[id(edge)], None)
        elif len(meeting) == 2:
            (one, one_side), (two, two_side) = meeting
            shared = [n for face, n in zip(one.faces, one.normals) if any(face.IsSame(other) for other in two.faces)]
            if len(shared) != 1:
                raise _Unfit
            arrive, leave = one.along * (1 if one_side else -1), two.along * (-1 if two_side else 1)
            other = next(n for face, n in zip(one.faces, one.normals) if not any(face.IsSame(f) for f in two.faces))
            opens = leave @ other > 1e-9      # the outline turns towards the outside of the side it came along: an inward corner
            across = _unit(arrive + leave) if opens else None
            ends[id(one), one_side] = ends[id(two), two_side] = (point, across)
        elif len(meeting) == 1:
            edge, side = meeting[0]
            ends[id(edge), side] = (point + _run_out(base, edge, point, side), None)
        elif meeting:
            raise _Unfit
    kept = [edge for edge in edges if id(edge) not in shallow]
    if any((id(edge), side) not in ends for edge in kept for side in (0, 1)):
        raise _Unfit
    return [_tool(edge, (ends[id(edge), 0], ends[id(edge), 1]), kind) for edge in kept] + tools


def meeting_blend(base, edges, size, kind='fillet'):
    """`base` with `edges` rounded (or bevelled) by `size`, the blends trimmed against each other at every corner; None when this module does
    not make that shape or the result is not sound."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from OCP.BRepCheck import BRepCheck_Analyzer
    from mtstudio.kernel.occ_compat import list_of_shape
    from mtstudio.kernel.loose_corners import loose_corners
    from OCP.BRepFilletAPI import BRepFilletAPI_MakeChamfer, BRepFilletAPI_MakeFillet
    edges, contours = list(edges), (BRepFilletAPI_MakeFillet if kind == 'fillet' else BRepFilletAPI_MakeChamfer)(base)
    for edge in tuple(edges):
        contours.Add(edge)
    for contour in range(1, contours.NbContours() + 1):      # the blend goes on along the edges Open CASCADE follows, picked or not
        for i in range(1, contours.NbEdges(contour) + 1):
            if not any(contours.Edge(contour, i).IsSame(edge) for edge in edges):
                edges.append(contours.Edge(contour, i))
    if not 0 < len(edges) <= MOST_EDGES:
        return None
    try:
        tools, target = list_of_shape(), list_of_shape()
        target.Append(base)
        for tool in _slivers(base, edges, size, kind):
            tools.Append(tool)
    except _Unfit:
        return None
    cut = BRepAlgoAPI_Cut()
    cut.SetArguments(target)
    cut.SetTools(tools)
    cut.SetRunParallel(True)
    cut.Build()
    if not cut.IsDone():
        return None
    shape = cut.Shape()
    if not BRepCheck_Analyzer(shape).IsValid() or loose_corners(shape, size):
        return None
    return cut, shape
