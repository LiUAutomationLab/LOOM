"""A round with the same curvature as the faces beside it (G2) along any smooth rim, also between free-form faces (surfacing audit gap 8). Open CASCADE rolls the ball first,
which finds where the round touches each face; the circular skin between those two lines is then replaced by one that starts and ends with the faces' own curvature."""
from __future__ import annotations

import math

import numpy as np


def _shared(shape):
    """[(edge, [faces])] of a shape."""
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
    from OCP.TopExp import TopExp
    from mtstudio.kernel.occ_compat import occ_edge, occ_face, shape_ancestor_map
    owners = shape_ancestor_map()
    TopExp.MapShapesAndAncestors_s(shape, TopAbs_EDGE, TopAbs_FACE, owners)
    return [(occ_edge(owners.FindKey(k)), [occ_face(face) for face in owners.FindFromIndex(k)]) for k in range(1, owners.Extent() + 1)]


def _normal_at(face, point):
    from OCP.BRep import BRep_Tool
    from OCP.GeomAPI import GeomAPI_ProjectPointOnSurf
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_wall import _props
    u, v = GeomAPI_ProjectPointOnSurf(gp_Pnt(*point), BRep_Tool.Surface_s(face)).LowerDistanceParameters()
    return np.array(_props(face, u, v)[1])


def plain_edges(base, edges):
    """Whether every edge is one the section fillet takes: straight or a circle, between flat faces or round a cylinder or cone."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Line, GeomAbs_Plane
    for edge, pair in _shared(base):
        if any(edge.IsSame(other) for other in edges):
            if BRepAdaptor_Curve(edge).GetType() not in (GeomAbs_Line, GeomAbs_Circle) \
                    or any(BRepAdaptor_Surface(face).GetType() not in (GeomAbs_Plane, GeomAbs_Cylinder, GeomAbs_Cone) for face in pair):
                return False
    return True


def _skin(one, two):
    """The G2 skin between two contact lines, each (edge, face). Both run in step: they are drawn by the same rolling ball."""
    from mtstudio.kernel.geometry_surface_hermite import EdgeSupport, _end_poles, strip
    a, b = EdgeSupport(*one), EdgeSupport(*two)
    turned = np.linalg.norm(a.point(.3) - b.point(.3)) > np.linalg.norm(a.point(.3) - b.point(.7)) and not a.closed

    def section(s):
        t = 1 - s if turned else s
        p, q = a.point(s), b.point(t)
        turn = math.acos(max(-1.0, min(1.0, float(_normal_at(one[1], p) @ _normal_at(two[1], q)))))
        full = 0.75 / max(math.cos(turn / 2), 0.2)      # as full as the G2 section of a straight edge (geometry_fillet_sections)
        return _end_poles(a.jet(s, q, 2, full), 5) + _end_poles(b.jet(t, p, 2, full), 5)[::-1]
    return strip(section, 5, a.closed)


def smooth_round(base, edges, radius):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeSolid, BRepBuilderAPI_Sewing
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
    from OCP.BRepLib import BRepLib
    from OCP.TopAbs import TopAbs_SHELL
    from mtstudio.kernel.geometry_surface_quality import faces
    from mtstudio.kernel.geometry_wall import _on_face, _solids
    from mtstudio.kernel.occ_compat import _cast, occ_face
    maker = BRepFilletAPI_MakeFillet(base)
    for edge in edges:
        if not maker.Contour(edge):
            maker.Add(radius, edge)
    try:
        maker.Build()
        done = maker.IsDone()
    except Exception:      # Open CASCADE raises Standard_Failure with no message
        done = False
    if not done:
        raise ValueError('The round could not be rolled along that rim: reduce the radius, or round the sharp corners of the rim first')
    whole = maker.Shape()
    rounds = [occ_face(face) for contour in range(1, maker.NbContours() + 1) for k in range(1, maker.NbEdges(contour) + 1) for face in maker.Generated(maker.Edge(contour, k))]
    is_round = lambda face: any(face.IsSame(other) for other in rounds)      # noqa: E731
    owners, skins = _shared(whole), []
    for face in (face for face in faces(whole) if is_round(face)):
        contacts = []
        for edge, pair in owners:
            if not any(face.IsSame(other) for other in pair):
                continue
            beside = [other for other in pair if not other.IsSame(face)]
            if not beside or is_round(beside[0]):
                continue      # its own seam, or the next piece of the round
            if abs(sum(x * y for x, y in zip(_on_face(edge, face, 0.5)[1], _on_face(edge, beside[0], 0.5)[1]))) < 0.99:
                raise ValueError('A G2 round on a curved edge needs a rim that runs on all round: this one stops at a corner. Round that corner first, then the rim')
            contacts.append((edge, beside[0]))
        if len(contacts) != 2:
            raise ValueError('The round touches more than one face on a side there: use G1, or make those faces one first')
        skins.append(_skin(*contacts))
    sewing = BRepBuilderAPI_Sewing(2e-6)
    for part in [face for face in faces(whole) if not is_round(face)] + skins:
        sewing.Add(part)
    sewing.Perform()
    made = sewing.SewedShape()
    if made.ShapeType() != TopAbs_SHELL or sewing.NbFreeEdges() or len(_solids(whole)) != 1:
        raise ValueError('The smooth round does not close against its faces: reduce the radius')
    solid = BRepBuilderAPI_MakeSolid(_cast('Shell', made)).Solid()
    BRepLib.OrientClosedSolid_s(solid)
    if not BRepCheck_Analyzer(solid).IsValid():
        raise ValueError('The smooth round crosses a face: reduce the radius')
    return solid
