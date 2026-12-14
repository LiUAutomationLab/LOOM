"""Part tools other CAD programs have that the library lacked (docs/feature-gaps/CAD_TOOL_SWEEP.md, checked by hand):

    chamferVertex     a corner chamfer: the corner where three or more edges meet cut off by the plane through points `distance` along each
    patternAtPoints   copies of a body moved from a base point to each of a list of points, each turned by its own angle (sketch- and
                      table-driven patterns)
    fillPattern       copies of a body filling a region (a closed profile) on a square or staggered grid, `margin` in from its edge
"""
from __future__ import annotations

import math


# ---------------------------------------------------------------- corner chamfer
def op_chamfer_vertex(raw):
    from mtstudio.kernel.geometry_kernel import _carry, _num, _point, native_solid, spec_of
    picks = raw.get('at') or []
    if not picks:
        raise ValueError('Corner chamfer needs a point at the corner (at)')
    distance = _num(raw['distance'], 'distance', positive=True)
    spec = {'op': 'p33_vertex_chamfer', 'solid': spec_of(raw['solid']), 'at': [list(_point(p, 'at')) for p in picks], 'distance': distance}
    return _carry(native_solid(spec), raw['solid'])


def _edges_by_axis(edges, corner):
    """The edges at a corner ordered by the axis each leaves the corner most along (X, then Y, then Z); each edge once."""
    from OCP.BRep import BRep_Tool
    from OCP.TopExp import TopExp
    unique = []
    for edge in edges:
        if not any(edge.IsSame(other) for other in unique):
            unique.append(edge)

    def axis(edge):
        ends = [BRep_Tool.Pnt_s(TopExp.FirstVertex_s(edge)), BRep_Tool.Pnt_s(TopExp.LastVertex_s(edge))]
        far = max(ends, key=lambda p: p.Distance(corner))
        away = [abs(far.X() - corner.X()), abs(far.Y() - corner.Y()), abs(far.Z() - corner.Z())]
        return away.index(max(away))
    return sorted(unique, key=axis)


def make_vertex_chamfer(s):
    import numpy as np
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeHalfSpace
    from OCP.GCPnts import GCPnts_AbscissaPoint
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_VERTEX
    from OCP.TopExp import TopExp, TopExp_Explorer
    from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
    from mtstudio.kernel.geometry_kernel import _single_solid, build_shape
    from mtstudio.kernel.kernel_options import tune
    from mtstudio.kernel.occ_compat import occ_edge, occ_vertex, shape_ancestor_map
    shape = build_shape(s['solid'])
    ancestors = shape_ancestor_map()
    TopExp.MapShapesAndAncestors_s(shape, TopAbs_VERTEX, TopAbs_EDGE, ancestors)
    for pick in s['at']:
        best, best_d = None, math.inf
        explorer = TopExp_Explorer(shape, TopAbs_VERTEX)
        while explorer.More():
            vertex = occ_vertex(explorer.Current())
            p = BRep_Tool.Pnt_s(vertex)
            d = math.dist((p.X(), p.Y(), p.Z()), pick)
            if d < best_d:
                best, best_d = vertex, d
            explorer.Next()
        corner = BRep_Tool.Pnt_s(best)
        if not ancestors.Contains(best):
            raise ValueError('Corner chamfer: no edges meet at the picked corner')
        points = []
        edges = [occ_edge(edge) for edge in ancestors.FindFromKey(best)]
        if s.get('distances'):     # a distance per edge (Audit PF-047): the edges in the order of the axis each runs most along, X, Y, Z
            edges = _edges_by_axis(edges, corner)
        for index, edge in enumerate(edges):
            distance = s['distances'][index] if s.get('distances') and index < len(s['distances']) else s['distance']
            curve = BRepAdaptor_Curve(edge)
            first, last = curve.FirstParameter(), curve.LastParameter()
            start = TopExp.FirstVertex_s(edge)
            at_start = BRep_Tool.Pnt_s(start).Distance(corner) < 1e-7
            length = GCPnts_AbscissaPoint.Length_s(curve)
            if distance >= length:
                raise ValueError(f"Corner chamfer: the distance is longer than an edge at the corner ({length * 1000:.3g} mm)")
            reach = GCPnts_AbscissaPoint(curve, distance if at_start else -distance, first if at_start else last)
            q = curve.Value(reach.Parameter())
            points.append(np.array([q.X(), q.Y(), q.Z()]))
        if len(points) < 3:
            raise ValueError('Corner chamfer needs a corner where at least three edges meet')
        pts = np.asarray(points)
        centre = pts.mean(axis=0)
        normal = np.linalg.svd(pts - centre)[2][-1]
        c = np.array([corner.X(), corner.Y(), corner.Z()])
        if np.dot(c - centre, normal) < 0:
            normal = -normal
        plane = gp_Pln(gp_Pnt(*centre), gp_Dir(*normal))
        half = BRepPrimAPI_MakeHalfSpace(BRepBuilderAPI_MakeFace(plane).Face(), gp_Pnt(*(centre + normal))).Solid()   # the corner's side
        cut = tune(BRepAlgoAPI_Cut(shape, half))
        cut.Build()
        if not cut.IsDone():
            raise ValueError('Corner chamfer: the corner could not be cut')
        shape = cut.Shape()
    return _single_solid(shape, 'Corner chamfer')


# ---------------------------------------------------------------- patterns
def _placed(solid, base, point, angle, axis):
    from mtstudio.kernel.geometry_kernel import KERNEL
    moved = KERNEL['translateSolid'][3]({'solid': solid, 'dx': point[0] - base[0], 'dy': point[1] - base[1], 'dz': point[2] - base[2]})
    if abs(angle) > 1e-12:
        moved = KERNEL['rotateSolid'][3]({'solid': moved, 'angle': angle, 'axis': {'startPoint': {'coordinates': list(point)},
                                                                                     'endPoint': {'coordinates': [point[i] + axis[i] for i in range(3)]}}})
    return moved


def op_pattern_at_points(raw):
    from mtstudio.kernel.geometry_kernel import _num, _point
    points = [list(_point(p, 'points')) for p in raw.get('points') or []]
    if not points:
        raise ValueError('Pattern at points needs points to place the copies at')
    base = list(_point(raw['base'], 'base')) if isinstance(raw.get('base'), dict) else [0.0, 0.0, 0.0]
    angles = [_num(a, 'angles') for a in raw.get('angles') or []]
    if angles and len(angles) not in (1, len(points)):
        raise ValueError('Give one angle for every point, or one angle for all, or none')
    axis = [_num(raw.get(k, d), k) for k, d in (('nx', 0.0), ('ny', 0.0), ('nz', 1.0))]
    copies = [_placed(raw['solid'], base, point, (angles[i] if len(angles) > 1 else (angles[0] if angles else 0.0)), axis) for i, point in enumerate(points)]
    return {'solids': copies}


def op_fill_pattern(raw):
    from mtstudio.kernel.geometry_kernel import _point
    points = fill_points(raw)
    base = list(_point(raw['base'], 'base')) if isinstance(raw.get('base'), dict) else [0.0, 0.0, 0.0]
    return {'solids': [_placed(raw['solid'], base, p, 0.0, [0, 0, 1]) for p in points]}


def fill_points(raw):
    """The places a fill pattern puts its copies: a square or staggered grid at spacing, kept where it lies inside the region (margin in from its edge)."""
    import numpy as np
    from OCP.BRepClass import BRepClass_FaceClassifier
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.TopAbs import TopAbs_IN
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_features import profile_face, profile_spec
    from mtstudio.kernel.geometry_kernel import _num, _point
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepBndLib import BRepBndLib
    from OCP.Bnd import Bnd_Box
    face = profile_face(profile_spec(raw['region']))
    spacing = _num(raw['spacing'], 'spacing', positive=True)
    margin = _num(raw.get('margin') or 0.0, 'margin', nonnegative=True)
    layout = str(raw.get('layout') or 'square').strip().lower()
    if layout not in ('square', 'staggered'):
        raise ValueError('layout is square or staggered')
    plane = BRepAdaptor_Surface(face).Plane()
    origin, xdir, ydir = plane.Location(), plane.XAxis().Direction(), plane.YAxis().Direction()
    o, x, y = (np.array([v.X(), v.Y(), v.Z()]) for v in (origin, xdir, ydir))
    box = Bnd_Box()
    BRepBndLib.Add_s(face, box)
    corners = [np.array(c) for c in ((box.CornerMin().X(), box.CornerMin().Y(), box.CornerMin().Z()), (box.CornerMax().X(), box.CornerMax().Y(), box.CornerMax().Z()))]
    u = [np.dot(c - o, x) for c in corners]
    v = [np.dot(c - o, y) for c in corners]
    span = max(abs(u[1] - u[0]), abs(v[1] - v[0]), spacing)
    points = []
    row_step = spacing * (math.sqrt(3) / 2 if layout == 'staggered' else 1.0)
    rows = int(math.ceil(2 * span / row_step)) + 2
    cols = int(math.ceil(2 * span / spacing)) + 2
    if rows * cols > 400000:
        raise ValueError('Fill pattern: the spacing is too small for this region (over 400 000 places to try)')
    u0, v0 = min(u) - span / 2, min(v) - span / 2
    for r in range(rows):
        shift = spacing / 2 if layout == 'staggered' and r % 2 else 0.0
        for c in range(cols):
            p = o + x * (u0 + shift + c * spacing) + y * (v0 + r * row_step)
            classifier = BRepClass_FaceClassifier(face, gp_Pnt(*p), 1e-7)
            if classifier.State() != TopAbs_IN:
                continue
            if margin > 0:
                from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeWire
                from OCP.BRepTools import BRepTools
                gap = BRepExtrema_DistShapeShape(BRepBuilderAPI_MakeVertex(gp_Pnt(*p)).Vertex(), BRepTools.OuterWire_s(face))
                if gap.IsDone() and gap.Value() < margin:
                    continue
            points.append([float(t) for t in p])
    if not points:
        raise ValueError('Fill pattern: no place fits inside the region at this spacing and margin')
    if len(points) > 2000:
        raise ValueError(f'Fill pattern: {len(points)} copies is too many (at most 2000); make the spacing larger')
    return points


S, L, A, R, STR = 'Solid', 'Length', 'Angle', 'Real', 'String'
KERNEL_OPS = {
    'chamferVertex': ({'solid': S, 'at': 'List<Point>', 'distance': L}, {'solid': S}, {k: 'inputs.' + k for k in ('solid', 'at', 'distance')},
                      op_chamfer_vertex, 'A corner chamfer: the corner cut off by the plane through points the distance along each edge that meets there'),
    'patternAtPoints': ({'solid': S, 'points': 'List<Point>', 'base': 'Point', 'angles': 'List<Angle>', 'nx': R, 'ny': R, 'nz': R}, {'solids': 'List<Solid>'},
                        {k: 'inputs.' + k for k in ('solid', 'points', 'base', 'angles', 'nx', 'ny', 'nz')}, op_pattern_at_points,
                        'Copies of a body moved from a base point to each point of a list, each turned by its own angle'),
    'fillPattern': ({'solid': S, 'region': 'ClosedProfile', 'spacing': L, 'layout': STR, 'margin': L, 'base': 'Point'}, {'solids': 'List<Solid>'},
                    {k: 'inputs.' + k for k in ('solid', 'region', 'spacing', 'layout', 'margin', 'base')}, op_fill_pattern,
                    'Copies of a body filling a region on a square or staggered grid, a margin in from its edge'),
}

BUILDERS = {'p33_vertex_chamfer': make_vertex_chamfer}
