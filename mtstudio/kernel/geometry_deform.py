"""Flex: bend, twist, taper or stretch a whole solid about an axis (as SolidWorks Flex, Fusion and CATIA do), for any part.

The solid is converted to B-splines (BRepBuilderAPI_NurbsConvert), its surfaces and edge curves refined so each span is short next to the
deformed length, and every control point is moved by the deformation; the faces keep their trimming curves in (u, v), so the topology is the
solid's own. Edge curves are rebuilt from those trims on the moved surfaces and the tolerances settled (BRepLib.SameParameter,
ShapeFix_Shape), so the result is a closed solid that the booleans, fillets and meshing accept.

The axis frame: `origin` and `axis` (the direction the part runs along), and for a bend the `toward` direction (square to the axis) the part
bends toward. The deformation acts between `start` and `end` (distances along the axis from the origin); before `start` the solid is left
as it is and past `end` it is carried on rigidly, as the end of the deformed zone left it.

    bend     the zone is wrapped round an arc of `angle` (its centre line keeps its length: radius = (end - start) / angle)
    twist    the zone is turned about the axis, from 0 at start to `angle` at end
    taper    the zone's cross-section is scaled about the axis, from 1 at start to `factor` at end
    stretch  the zone is scaled along the axis by `factor` (what lies past the end moves with it)

Two more fields move a solid on the same engine (`deform_shape`), both added from the surfacing audit (gap 19):

    push     the skin is pushed out or in round places, the move fading smoothly to nothing at `reach` (soft_push)
    along    what lay a distance along the axis line lies the same distance along a curve, turned with it (along_path)
"""
from __future__ import annotations

import math

import numpy as np

MODES = ('bend', 'twist', 'taper', 'stretch')      # the axis modes; push and along are fields of their own below


class Frame:
    def __init__(self, origin, axis, toward=None):
        self.o = np.asarray(origin, float)
        a = np.asarray(axis, float)
        if np.linalg.norm(a) < 1e-12:
            raise ValueError('Flex needs an axis direction')
        self.a = a / np.linalg.norm(a)
        d = np.asarray(toward if toward is not None else _any_square(self.a), float)
        d = d - self.a * d.dot(self.a)
        if np.linalg.norm(d) < 1e-9:
            raise ValueError('The bend direction (toward) must not run along the axis')
        self.d = d / np.linalg.norm(d)
        self.e = np.cross(self.a, self.d)

    def local(self, p):
        v = p - self.o
        return v @ self.a, v @ self.d, v @ self.e

    def world(self, t, r, s):
        return self.o + np.multiply.outer(t, self.a) + np.multiply.outer(r, self.d) + np.multiply.outer(s, self.e)


def _any_square(a):
    helper = np.array([1.0, 0, 0]) if abs(a[0]) < 0.9 else np.array([0, 1.0, 0])
    return np.cross(a, helper)


def deform_points(points, mode, frame, start, end, angle=0.0, factor=1.0):
    """The deformation itself, on an (n, 3) array of points: what Flex does to every control point."""
    if mode not in MODES:
        raise ValueError(f"mode must be one of: {', '.join(MODES)}")
    if end <= start:
        raise ValueError('Flex end must lie beyond start along the axis')
    p = np.atleast_2d(np.asarray(points, float))
    t, r, s = frame.local(p)
    length = end - start
    u = np.clip((t - start) / length, 0.0, 1.0)            # 0 before the zone, 1 past it
    past = np.maximum(t - end, 0.0)
    if mode == 'twist':
        phi = angle * u
        c, n = np.cos(phi), np.sin(phi)
        return frame.world(t, r * c - s * n, r * n + s * c)
    if mode == 'taper':
        k = 1.0 + (factor - 1.0) * u
        return frame.world(t, r * k, s * k)
    if mode == 'stretch':
        if factor <= 0:
            raise ValueError('Flex stretch factor must be above 0')
        inside = np.clip(t, start, end) - start
        return frame.world(np.where(t < start, t, start + inside * factor + past), r, s)
    # bend: the zone's centre line (r = 0) wraps an arc of radius R about a centre on the +d side; past the end it runs on straight
    if abs(angle) < 1e-12:
        return p.copy()
    radius = length / angle
    phi = angle * u
    rho = radius - r                                        # distance from the bend centre
    t_new = np.where(t < start, t, start + rho * np.sin(phi) + past * np.cos(angle))
    r_new = np.where(t < start, r, radius - rho * np.cos(phi) + past * np.sin(angle))
    return frame.world(t_new, r_new, s)


# ---------------------------------------------------------------- B-rep
def _refine_surface(surface, spans):
    """Raise the surface to degree 3 each way and insert knots so it has at least `spans` spans each way: its control points then follow a
    curved deformation closely (a plane comes in as degree 1, which can only follow it in straight pieces)."""
    surface.IncreaseDegree(max(3, surface.UDegree()), max(3, surface.VDegree()))
    for direction in ('U', 'V'):
        knots = [getattr(surface, f'{direction}Knot')(i) for i in range(1, getattr(surface, f'Nb{direction}Knots')() + 1)]
        have = len(knots) - 1
        if have >= spans:
            continue
        extra = []
        for a, b in zip(knots, knots[1:]):
            pieces = max(1, math.ceil(spans / have))
            extra += [a + (b - a) * k / pieces for k in range(1, pieces)]
        for value in extra:
            getattr(surface, f'Insert{direction}Knot')(value, 1, 1e-9, True)


def _refine_curve(curve, spans):
    curve.IncreaseDegree(max(3, curve.Degree()))
    knots = [curve.Knot(i) for i in range(1, curve.NbKnots() + 1)]
    have = len(knots) - 1
    if have >= spans:
        return
    pieces = max(1, math.ceil(spans / have))
    for a, b in zip(knots, knots[1:]):
        for k in range(1, pieces):
            curve.InsertKnot(a + (b - a) * k / pieces, 1, 1e-9, True)


def _deformed_surface(face, moved, spans):
    """The face's surface as a B-spline restricted to the face, raised to degree 3, refined and with every control point moved."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepTools import BRepTools
    from OCP.GeomConvert import GeomConvert
    from OCP.TopLoc import TopLoc_Location
    location = TopLoc_Location()
    surface = GeomConvert.SurfaceToBSplineSurface_s(BRep_Tool.Surface_s(face, location))
    if not location.IsIdentity():
        surface.Transform(location.Transformation())
    # only the part the face uses: a plane's B-spline can be far larger than the face, and its spans would then miss the face
    u1, u2, v1, v2 = BRepTools.UVBounds_s(face)
    su1, su2, sv1, sv2 = surface.Bounds()
    du, dv = (u2 - u1) * 0.01, (v2 - v1) * 0.01
    cut = (max(su1, u1 - du), min(su2, u2 + du), max(sv1, v1 - dv), min(sv2, v2 + dv))
    if not surface.IsUPeriodic() and not surface.IsVPeriodic() and cut[1] > cut[0] and cut[3] > cut[2]:
        surface.Segment(*cut)
    _refine_surface(surface, spans)
    for i in range(1, surface.NbUPoles() + 1):
        for j in range(1, surface.NbVPoles() + 1):
            pole = surface.Pole(i, j)
            surface.SetPole(i, j, moved(pole))
    return surface


def _rebuilt_face(face, surface, tolerance):
    """The same face on the moved surface: each edge is made again from its trimming curve in (u, v), which the deformation leaves as it is."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
    from OCP.BRepLib import BRepLib
    from OCP.BRepTools import BRepTools, BRepTools_WireExplorer
    from OCP.TopAbs import TopAbs_REVERSED, TopAbs_WIRE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    outer = BRepTools.OuterWire_s(face)
    wires = []
    explorer = TopExp_Explorer(face, TopAbs_WIRE)
    while explorer.More():
        wire = TopoDS.Wire(explorer.Current())
        maker = BRepBuilderAPI_MakeWire()
        edges = BRepTools_WireExplorer(wire, face)
        while edges.More():
            edge = edges.Current()
            first, last = BRep_Tool.Range_s(edge, face)
            pcurve = BRep_Tool.CurveOnSurface_s(edge, face, first, last)
            made = BRepBuilderAPI_MakeEdge(pcurve, surface, first, last)
            if made.IsDone():
                new = made.Edge()
                BRepLib.BuildCurves3d_s(new, tolerance)
                maker.Add(TopoDS.Edge(new.Reversed()) if edge.Orientation() == TopAbs_REVERSED else new)
            edges.Next()
        if maker.IsDone():
            wires.append((wire.IsSame(outer), maker.Wire()))
        explorer.Next()
    wires.sort(key=lambda row: not row[0])          # the outer wire first
    if not wires:
        raise ValueError('Flex could not rebuild a face of the solid')
    built = BRepBuilderAPI_MakeFace(surface, wires[0][1], True)
    for _, wire in wires[1:]:
        built.Add(wire)
    new_face = built.Face()
    from OCP.ShapeFix import ShapeFix_Face
    fix = ShapeFix_Face(new_face)
    fix.Perform()
    new_face = fix.Face()
    return TopoDS.Face(new_face.Reversed()) if face.Orientation() == TopAbs_REVERSED else new_face


def flex_shape(shape, mode, origin, axis, start, end, angle=0.0, factor=1.0, toward=None, spans=16):
    """The flexed copy of an Open CASCADE solid (see the module docstring)."""
    frame = Frame(origin, axis, toward)
    return deform_shape(shape, lambda q: deform_points([q], mode, frame, start, end, angle, factor)[0], spans)


def deform_shape(shape, field, spans=16):
    """The engine of every Flex mode: each face's surface made a refined B-spline whose control points are moved by field(point) -> point,
    each face rebuilt on its moved surface from its own trimming curves, and the faces sewn back into a closed solid."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeSolid, BRepBuilderAPI_NurbsConvert, BRepBuilderAPI_Sewing
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.ShapeFix import ShapeFix_Solid
    from OCP.TopAbs import TopAbs_FACE, TopAbs_SHELL
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    from OCP.gp import gp_Pnt
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib

    def moved(p):
        return gp_Pnt(*np.asarray(field(np.array([p.X(), p.Y(), p.Z()])), float))

    box = Bnd_Box()
    BRepBndLib.Add_s(shape, box)
    size = box.CornerMin().Distance(box.CornerMax())
    tolerance = max(1e-7, size * 1e-6)
    converted = BRepBuilderAPI_NurbsConvert(shape, True).Shape()
    sewing = BRepBuilderAPI_Sewing(max(1e-6, size * 1e-4))
    faces = TopExp_Explorer(converted, TopAbs_FACE)
    while faces.More():
        face = TopoDS.Face(faces.Current())
        sewing.Add(_rebuilt_face(face, _deformed_surface(face, moved, spans), tolerance))
        faces.Next()
    sewing.Perform()
    sewn = sewing.SewedShape()
    shells = TopExp_Explorer(sewn, TopAbs_SHELL)
    if not shells.More():
        raise ValueError('Flex could not close the deformed faces into a solid')
    solid = BRepBuilderAPI_MakeSolid(TopoDS.Shell(shells.Current())).Solid()
    fix = ShapeFix_Solid(solid)
    fix.Perform()
    result = fix.Solid()
    if not BRepCheck_Analyzer(result).IsValid():
        from OCP.ShapeFix import ShapeFix_Shape
        whole = ShapeFix_Shape(result)
        whole.Perform()
        result = whole.Shape()
    return result


# ---------------------------------------------------------------- push and along: fields for deform_shape
def soft_push(at, move, reach):
    """Each place moved by `move` at `at`, less with distance, and not at all from `reach` on; smooth all the way (no crease at the edge)."""
    at, move = np.asarray(at, float), np.asarray(move, float)

    def field(p):
        r = np.linalg.norm(np.asarray(p) - at) / reach
        return np.asarray(p, float) + (move * (1 - r * r) ** 3 if r < 1 else 0.0)
    return field


def _turn(a, b):
    """The turn that takes unit direction a to unit direction b (the one about their common square)."""
    axis, cos = np.cross(a, b), float(np.clip(a @ b, -1, 1))
    if np.linalg.norm(axis) < 1e-14:
        return np.eye(3)
    k = axis / np.linalg.norm(axis)
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + math.sin(math.acos(cos)) * K + (1 - cos) * K @ K


def along_path(curve, start, way):
    """Each place of a body drawn straight along `way` from `start` laid along a curve instead: what lay at distance s along the line lies at
    distance s along the curve, turned with it (the turn that does not twist). Past the curve's ends it runs on straight."""
    from mtstudio.kernel.geometry_curve_net import Run
    run = Run(curve, 'the path')
    start, way = np.asarray(start, float), np.asarray(way, float) / np.linalg.norm(way)
    count = 1201
    places = run.raw(np.linspace(0, 1, count))
    ahead = np.gradient(places, axis=0)
    ahead /= np.linalg.norm(ahead, axis=1, keepdims=True)
    turns = [np.eye(3)]
    for a, b in zip(ahead, ahead[1:]):
        turns.append(_turn(a, b) @ turns[-1])
    onto = _turn(way, ahead[0])
    length = run.length

    def field(p):
        q = np.asarray(p, float) - start
        s = float(q @ way)
        side = onto @ (q - s * way)
        share = s / length
        if share <= 0:
            return places[0] + s * ahead[0] + side
        if share >= 1:
            return places[-1] + (s - length) * ahead[-1] + turns[-1] @ side
        x = share * (count - 1)
        i = min(int(x), count - 2)
        w = x - i
        return run.raw([share])[0] + (turns[i] * (1 - w) + turns[i + 1] * w) @ side
    return field
