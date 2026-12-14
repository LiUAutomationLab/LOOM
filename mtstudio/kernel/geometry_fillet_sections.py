"""Constant fillets constructed from a normal section, trimmed to each selected edge.

The section is a circular arc (G1), a sextic Bezier with zero curvature at both contacts (G2), or a conic (PF-046 round 4, 2026-12-09:
`rho`): the rational quadratic Bezier with poles at the two contacts and the corner, middle weight rho / (1 - rho). Its ends are where a
round of the given radius would touch the faces; rho sets how full it is: 0.5 a parabola, less an ellipse (flatter, nearer the chord),
more a hyperbola (fuller, nearer the sharp corner); the circle itself is rho = 1 / (1 + 1 / sin(a / 2)) for faces at an angle a (0.414 at
90 degrees). Open CASCADE's own blend (ChFi3d, BRepFilletAPI_MakeFillet) only rolls a circle, so a conic is built here as all sections are:
for straight edges and circular rims between planar faces (or a coaxial cylinder or cone), not on curved edges or freeform faces.
"""
import math

import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepClass import BRepClass_FaceClassifier
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism, BRepPrimAPI_MakeRevol
from OCP.GC import GC_MakeArcOfCircle
from OCP.Geom import Geom_BezierCurve
from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Line, GeomAbs_Plane
from OCP.GeomAPI import GeomAPI_ProjectPointOnSurf
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_OUT, TopAbs_REVERSED
from OCP.TopExp import TopExp
from OCP.gp import gp_Pnt, gp_Trsf, gp_Vec

from mtstudio.kernel.geometry_surface_recipes import arrays
from mtstudio.kernel.occ_compat import occ_face, shape_ancestor_map


def _normal(face, point, curve):
    surface = BRepAdaptor_Surface(face)
    kind = surface.GetType()
    if kind != GeomAbs_Plane:
        if curve.GetType() != GeomAbs_Circle or kind not in (GeomAbs_Cylinder, GeomAbs_Cone):
            raise ValueError('A section fillet needs planar sides or a circular rim on a cylinder or cone.')
        axis = (surface.Cylinder() if kind == GeomAbs_Cylinder else surface.Cone()).Axis()
        rim = curve.Circle().Axis()
        if not rim.Direction().IsParallel(axis.Direction(), 1e-8) or not rim.IsCoaxial(axis, 1e-8, 1e-7):
            raise ValueError('A circular fillet must follow a coaxial rim.')
    u, v = GeomAPI_ProjectPointOnSurf(point, BRep_Tool.Surface_s(face)).LowerDistanceParameters()
    p, du, dv = gp_Pnt(), gp_Vec(), gp_Vec()
    surface.D1(u, v, p, du, dv)
    normal = np.array(du.Crossed(dv).Normalized().Coord())
    return -normal if face.Orientation() == TopAbs_REVERSED else normal


def conic_weight(rho):
    """The middle weight of the rational quadratic Bezier of a conic with this rho (0 < rho < 1)."""
    rho = float(rho)
    if not 0.0 < rho < 1.0:
        raise ValueError('rho must be between 0 and 1 (0.5 is a parabola; less is flatter, more is fuller)')
    return rho / (1.0 - rho)


def _section(origin, first, last, g2, rho=None):
    a, b = gp_Pnt(*first), gp_Pnt(*last)
    if rho is not None:      # a conic: poles at the contacts and the corner, so it is tangent to both faces (PF-046 round 4)
        poles, weights = arrays()[2](1, 3), arrays()[0](1, 3)
        for i, (point, weight) in enumerate(((first, 1.0), (origin, conic_weight(rho)), (last, 1.0)), 1):
            poles.SetValue(i, gp_Pnt(*point))
            weights.SetValue(i, weight)
        profile = Geom_BezierCurve(poles, weights)
    elif g2:
        # Collinear, equally spaced triples give zero second derivative at
        # both contacts. Sweeping preserves the longitudinal support curvature.
        poles = arrays()[2](1, 6)
        for i, point in enumerate((first, .7*first+.3*origin, .4*first+.6*origin,
                                   .4*last+.6*origin, .7*last+.3*origin, last), 1):
            poles.SetValue(i, gp_Pnt(*point))
        profile = Geom_BezierCurve(poles)
    else:
        profile = GC_MakeArcOfCircle(a, gp_Vec(a, gp_Pnt(*origin)), b).Value()
    edges = BRepBuilderAPI_MakeWire()
    for edge in (BRepBuilderAPI_MakeEdge(gp_Pnt(*origin), a), BRepBuilderAPI_MakeEdge(profile),
                 BRepBuilderAPI_MakeEdge(b, gp_Pnt(*origin))):
        edges.Add(edge.Edge())
    return BRepBuilderAPI_MakeFace(edges.Wire()).Face()


def trimmed_fillet(base, selected, radius, g2, chain, excluded, rho=None):
    from mtstudio.kernel import history_naming
    from mtstudio.kernel.geometry_kernel import _edge_concavity
    edges = list(selected)
    if chain:
        contours = BRepFilletAPI_MakeFillet(base)
        for edge in selected:
            contours.Add(edge)
        for contour in range(1, contours.NbContours()+1):
            for i in range(1, contours.NbEdges(contour)+1):
                edge = contours.Edge(contour, i)
                if not any(edge.IsSame(other) for other in [*edges, *excluded]):
                    edges.append(edge)
    owners = shape_ancestor_map()
    TopExp.MapShapesAndAncestors_s(base, TopAbs_EDGE, TopAbs_FACE, owners)
    concavity = _edge_concavity(base)
    result = base
    for edge in edges:
        curve = BRepAdaptor_Curve(edge)
        if curve.GetType() not in (GeomAbs_Line, GeomAbs_Circle):
            raise ValueError('A section fillet supports straight edges and circular rims.')
        start, end = curve.FirstParameter(), curve.LastParameter()
        p = curve.Value(start)
        origin = np.array(p.Coord())
        faces = list(owners.FindFromKey(edge))
        if len(faces) != 2 or faces[0].IsSame(faces[1]):
            raise ValueError('Select an edge between two distinct faces.')
        n, m = (_normal(occ_face(face), p, curve) for face in faces)
        cosine = np.clip(n @ m, -1., 1.)
        sine = math.sqrt(1.-cosine*cosine)
        if sine < 1e-8:
            raise ValueError('The selected faces already meet tangentially.')
        concave = 'concave' in concavity(edge)
        setback = radius * math.tan(math.acos(cosine)/2) * (1 if concave else -1)
        first, last = origin + setback*(m-cosine*n)/sine, origin + setback*(n-cosine*m)/sine
        midpoint = gp_Trsf()
        if curve.GetType() == GeomAbs_Line:
            midpoint.SetTranslation(gp_Vec(p, curve.Value((start + end)/2)))
        else:
            midpoint.SetRotation(curve.Circle().Axis(), (end - start)/2)
        for contact, face in zip((first, last), faces):
            station = gp_Pnt(*contact).Transformed(midpoint)
            if BRepClass_FaceClassifier(occ_face(face), station, 1e-7).State() == TopAbs_OUT:
                raise ValueError('The fillet contact falls outside its support face. Reduce the radius.')
        section = _section(origin, first, last, g2, rho)
        if curve.GetType() == GeomAbs_Line:
            tool = BRepPrimAPI_MakePrism(section, gp_Vec(p, curve.Value(end))).Shape()
        else:
            tool = BRepPrimAPI_MakeRevol(section, curve.Circle().Axis(), end-start).Shape()
        operation = (BRepAlgoAPI_Fuse if concave else BRepAlgoAPI_Cut)(result, tool)
        if not operation.IsDone() or not BRepCheck_Analyzer(operation.Shape()).IsValid():
            raise ValueError('The fillet intersects another face. Reduce the radius or narrow the edge selection.')
        updated = operation.Shape()
        history_naming.record('fillet', operation, [('A', result)], updated, generated=True)
        result = updated
    return result
