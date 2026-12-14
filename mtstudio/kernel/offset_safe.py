"""Offsetting a face or wire without the Open CASCADE crash on a circle.

BRepOffsetAPI_MakeOffset in the OCP build used here (8.0.1) ends the whole process (a segmentation fault; in the app, "the native geometry
worker stopped") when it shrinks a face or wire made of one full circle: a hollow sweep, a thin extrusion or a ledge round a round profile
(sketch pass 8: a swept pipe with a 3 mm wall). A lone circle is offset exactly here instead, as a concentric circle; anything else goes to
Open CASCADE as before. SafeOffset has the calls the kernel uses: SafeOffset(shape, join), Perform(distance), IsDone(), Shape().
Distance is signed: positive grows the outline, negative shrinks it.
"""
from __future__ import annotations


def lone_circle(shape):
    """(gp_Circ, wire) when the shape is a face with one wire, or a wire, that is a single closed circle edge; else None."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_Circle
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_WIRE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_edge
    if shape is None or shape.IsNull():
        return None
    if shape.ShapeType() == TopAbs_FACE:
        wires = TopExp_Explorer(shape, TopAbs_WIRE)
        found = []
        while wires.More():
            found.append(wires.Current())
            wires.Next()
        if len(found) != 1:
            return None
        wire = found[0]
    elif shape.ShapeType() == TopAbs_WIRE:
        wire = shape
    else:
        return None
    edges = TopExp_Explorer(wire, TopAbs_EDGE)
    edge = []
    while edges.More():
        edge.append(edges.Current())
        edges.Next()
    if len(edge) != 1:
        return None
    curve = BRepAdaptor_Curve(occ_edge(edge[0]))
    if curve.GetType() != GeomAbs_Circle:
        return None
    first, last = curve.FirstParameter(), curve.LastParameter()
    if abs((last - first) - 2 * 3.141592653589793) > 1e-9:
        return None
    return curve.Circle(), wire


class SafeOffset:
    def __init__(self, shape, join=None, *rest):
        self._shape, self._join, self._rest = shape, join, rest
        self._circle = lone_circle(shape)
        self._result, self._done = None, False
        self._occ = None

    def Perform(self, distance, *more):
        if self._circle is None:
            from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset
            self._occ = BRepOffsetAPI_MakeOffset(self._shape, self._join, *self._rest)
            self._occ.Perform(distance, *more)
            return
        from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire
        from OCP.gp import gp_Circ
        circle = self._circle[0]
        radius = circle.Radius() + distance
        self._done = radius > 1e-9
        if self._done:
            moved = gp_Circ(circle.Position(), radius)
            self._result = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(moved).Edge()).Wire()

    def IsDone(self):
        return self._occ.IsDone() if self._occ is not None else self._done

    def Shape(self):
        if self._occ is not None:
            return self._occ.Shape()
        if self._result is None:
            from OCP.TopoDS import TopoDS_Shape
            return TopoDS_Shape()      # null, as Open CASCADE answers a collapse: callers say "too thick"
        return self._result
