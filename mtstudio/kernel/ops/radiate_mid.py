"""Radiate surface and mid-surface (docs/feature-gaps/CAD_TOOL_SWEEP.md, checked by hand):

    radiateSurface   a surface that radiates out from an edge of a solid, `distance` wide, square to the edge within a reference plane
                     (normal nx, ny, nz) and away from the solid: a parting surface for a mould, a flange to thicken
    midSurface       the surface half way through a thin wall: the face picked by `at` offset inward by half the wall thickness measured
                     under the pick (to the opposite face); with chain, the faces joined smoothly to it too, as OffsetFaceSurface does
"""
from __future__ import annotations

import math


def _nearest_edge(shape, pick):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.occ_compat import occ_edge
    vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*pick)).Vertex()
    best, gap = None, math.inf
    explorer = TopExp_Explorer(shape, TopAbs_EDGE)
    while explorer.More():
        edge = occ_edge(explorer.Current())
        distance = BRepExtrema_DistShapeShape(vertex, edge)
        if distance.IsDone() and distance.Value() < gap:
            best, gap = edge, distance.Value()
        explorer.Next()
    if best is None:
        raise ValueError('The solid has no edges')
    return best


def op_radiate_surface(raw):
    import numpy as np
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.TopAbs import TopAbs_OUT
    from OCP.gp import gp_Pnt, gp_Vec
    from mtstudio.kernel.geometry_kernel import _num, _point, build_shape, spec_of
    from mtstudio.kernel.geometry_surface_recipes import make
    picks = raw.get('at') or []
    if not picks:
        raise ValueError('Radiate surface needs a point on the edge to radiate from (at)')
    distance = _num(raw['distance'], 'distance', positive=True)
    normal = np.array([_num(raw.get(k, d), k) for k, d in (('nx', 0.0), ('ny', 0.0), ('nz', 1.0))])
    if np.linalg.norm(normal) < 1e-12:
        raise ValueError('Radiate surface needs a reference plane normal (nx, ny, nz)')
    normal /= np.linalg.norm(normal)
    shape = build_shape(spec_of(raw['solid']))
    edge = _nearest_edge(shape, list(_point(picks[0], 'at')))
    curve = BRepAdaptor_Curve(edge)
    first, last = curve.FirstParameter(), curve.LastParameter()
    classifier = BRepClass3d_SolidClassifier(shape)
    rows = []
    count = 24
    for k in range(count + 1):
        u = first + (last - first) * k / count
        p, tangent = gp_Pnt(), gp_Vec()
        curve.D1(u, p, tangent)
        t = np.array([tangent.X(), tangent.Y(), tangent.Z()])
        along = np.cross(normal, t)
        if np.linalg.norm(along) < 1e-9:
            raise ValueError('Radiate surface: the edge runs along the plane normal; pick a plane the edge lies across')
        along /= np.linalg.norm(along)
        point = np.array([p.X(), p.Y(), p.Z()])
        probe = point + along * max(distance * 0.01, 1e-5)
        classifier.Perform(gp_Pnt(*probe), 1e-7)
        if classifier.State() != TopAbs_OUT:
            along = -along                                    # radiate away from the solid
        if raw.get('flip'):
            along = -along
        rows += [list(point), list(point + along * distance)]
    return {'surface': make({'kind': 'grid', 'points': rows, 'columns': 2}, 'radiate surface')}


def op_mid_surface(raw):
    import numpy as np
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.BRepLProp import BRepLProp_SLProps
    from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
    from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED
    from OCP.TopExp import TopExp_Explorer
    from OCP.gp import gp_Dir, gp_Lin, gp_Pnt
    from mtstudio.kernel.geometry_kernel import KERNEL, _point, build_shape, spec_of
    from mtstudio.kernel.occ_compat import occ_face
    picks = raw.get('at') or []
    if not picks:
        raise ValueError('Mid-surface needs a point on a face of the wall (at)')
    pick = list(_point(picks[0], 'at'))
    shape = build_shape(spec_of(raw['solid']))
    vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*pick)).Vertex()
    best, gap, foot = None, math.inf, None
    explorer = TopExp_Explorer(shape, TopAbs_FACE)
    while explorer.More():
        face = occ_face(explorer.Current())
        distance = BRepExtrema_DistShapeShape(vertex, face)
        if distance.IsDone() and distance.Value() < gap:
            best, gap = face, distance.Value()
            foot = distance.PointOnShape2(1)
        explorer.Next()
    from OCP.ShapeAnalysis import ShapeAnalysis_Surface
    from OCP.BRep import BRep_Tool
    uv = ShapeAnalysis_Surface(BRep_Tool.Surface_s(best)).ValueOfUV(foot, 1e-7)
    props = BRepLProp_SLProps(BRepAdaptor_Surface(best), uv.X(), uv.Y(), 1, 1e-7)
    n = props.Normal()
    outward = np.array([n.X(), n.Y(), n.Z()]) * (-1 if best.Orientation() == TopAbs_REVERSED else 1)
    start = np.array([foot.X(), foot.Y(), foot.Z()])
    ray = IntCurvesFace_ShapeIntersector()
    ray.Load(shape, 1e-7)
    ray.Perform(gp_Lin(gp_Pnt(*(start - outward * 1e-6)), gp_Dir(*(-outward))), 0.0, 1e6)
    depths = sorted(ray.WParameter(i) for i in range(1, ray.NbPnt() + 1) if ray.WParameter(i) > 1e-7)
    if not depths:
        raise ValueError('Mid-surface: no opposite face was found under the pick; pick a face of a wall')
    thickness = depths[0] + 1e-6
    result = KERNEL['offsetFaceSurface'][3]({'solid': raw['solid'], 'at': picks[:1], 'distance': -thickness / 2, 'chain': bool(raw.get('chain'))})
    surface = result['surface'] if isinstance(result, dict) and 'surface' in result else result
    surface = {**surface, 'thickness': thickness}
    return {'surface': surface}


KERNEL_OPS = {
    'radiateSurface': ({'solid': 'Solid', 'at': 'List<Point>', 'distance': 'Length', 'nx': 'Real', 'ny': 'Real', 'nz': 'Real', 'flip': 'Boolean'}, {'surface': 'Surface'},
                       {k: 'inputs.' + k for k in ('solid', 'at', 'distance', 'nx', 'ny', 'nz', 'flip')}, op_radiate_surface,
                       'A surface radiating out from an edge, square to it within a reference plane, away from the solid'),
    'midSurface': ({'solid': 'Solid', 'at': 'List<Point>', 'chain': 'Boolean'}, {'surface': 'Surface'}, {k: 'inputs.' + k for k in ('solid', 'at', 'chain')},
                   op_mid_surface, 'The surface half way through a thin wall, from a face of it'),
}
