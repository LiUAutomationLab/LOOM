"""A wall inside a free shape, the way surface modellers make one by hand (surfacing audit gap 2): every face is offset inward, carried on past its sharp edges, and the
solid is split by those sheets. What lies within the wall of the skin is kept, the rest is taken out. The skin itself is never rebuilt, so the open rim stays where it was.

`checked` proves a wall made by either way: Open CASCADE's own shell gave a body it called valid whose rim started 3.3 mm too high."""
from __future__ import annotations

import math

REACH = 3.0           # how far a sheet is carried past an edge, in walls
GRAZE = 1.5           # the same past an edge whose faces almost run on into each other
TANGENT = 0.35        # degrees: faces that meet flatter than this are offset as one sheet


def _faces(shape):
    from mtstudio.kernel.geometry_surface_quality import faces
    return faces(shape)


def _samples(face, grid=5):
    from mtstudio.kernel.geometry_part_colours import _face_samples
    return _face_samples(face, grid) or _face_samples(face, 4 * grid)


def _props(face, u, v):
    """(point, outward normal, curvatures: positive where the body is round, negative where it is hollow)."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepLProp import BRepLProp_SLProps
    from OCP.TopAbs import TopAbs_REVERSED
    props = BRepLProp_SLProps(BRepAdaptor_Surface(face), u, v, 2, 1e-9)
    p = props.Value()
    if not props.IsNormalDefined():
        return (p.X(), p.Y(), p.Z()), None, (0.0, 0.0)
    n, flip = props.Normal(), face.Orientation() == TopAbs_REVERSED
    sign = -1.0 if flip else 1.0
    bends = (0.0, 0.0)
    if props.IsCurvatureDefined():
        bends = (-sign * props.MaxCurvature(), -sign * props.MinCurvature())
    return (p.X(), p.Y(), p.Z()), (sign * n.X(), sign * n.Y(), sign * n.Z()), bends


def _compound(shapes):
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound
    out, builder = TopoDS_Compound(), BRep_Builder()
    builder.MakeCompound(out)
    for shape in shapes:
        builder.Add(out, shape)
    return out


def _away(point, shape):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.true_distance import distance
    found = distance(BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex(), shape)
    return found.Value() if found.IsDone() else math.inf


def _roughly(shape):
    """The volume without the exact integration, which takes a second a time on a lofted skin."""
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


def looseness(shape):
    """The widest room any edge of a shape is allowed, in metres: how far its faces may be from meeting there."""
    from OCP.BRep import BRep_Tool
    from mtstudio.kernel.geometry_surface_quality import unique_edges
    from mtstudio.kernel.occ_compat import occ_edge
    return max((BRep_Tool.Tolerance_s(occ_edge(edge)) for edge in unique_edges(shape)), default=0.0)


def smaller(shape, whole):
    """Whether a shape has some volume, and less than another. The quick integration says it when the two are well apart; the exact one took 30 s a time on a lofted grip
    (2026-12-17), so it is asked only when they are near."""
    from mtstudio.kernel.geometry_bodies import _volume
    part, all_ = _roughly(shape), _roughly(whole)
    if 0.02 * all_ < part < 0.97 * all_:
        return True
    return 0 < _volume(shape) < _volume(whole) * (1 - 1e-9)


def _in_any(face, group):
    return any(face.IsSame(other) for other in group)


def checked(base, removed, shape, t):
    """The wall when it is one: every point of the skin still on it, material just under the skin and none deeper than the wall. Else an error saying what is wrong."""
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.TopAbs import TopAbs_IN, TopAbs_OUT
    from OCP.gp import gp_Pnt
    kept = [face for face in _faces(base) if not _in_any(face, removed)]
    skin, result = _compound(kept), _compound(_faces(shape))
    inside, whole = BRepClass3d_SolidClassifier(shape), BRepClass3d_SolidClassifier(base)
    at = lambda p, n, d: gp_Pnt(*(a - d * b for a, b in zip(p, n)))      # noqa: E731
    for face in kept if len(kept) <= 60 else kept[::len(kept) // 40]:
        for u, v in _samples(face, 4):
            p, n, _ = _props(face, u, v)
            if n is None:
                continue
            if _away(p, result) > max(2e-5, t * 0.01):
                raise ValueError(f'the skin moved near ({p[0] * 1000:.1f}, {p[1] * 1000:.1f}, {p[2] * 1000:.1f}) mm')
            inside.Perform(at(p, n, t * 0.5), 1e-7)
            if inside.State() == TopAbs_OUT:
                raise ValueError(f'there is no wall near ({p[0] * 1000:.1f}, {p[1] * 1000:.1f}, {p[2] * 1000:.1f}) mm')
            deep = at(p, n, t * 1.6)
            inside.Perform(deep, 1e-7)
            if inside.State() == TopAbs_IN:
                whole.Perform(deep, 1e-7)
                if whole.State() == TopAbs_IN and _away((deep.X(), deep.Y(), deep.Z()), skin) > t * 1.5:
                    raise ValueError(f'the wall is too thick near ({p[0] * 1000:.1f}, {p[1] * 1000:.1f}, {p[2] * 1000:.1f}) mm')
    return shape


# ---------------------------------------------------------------- the sheets
def _edges_between(base):
    """[(edge, face, face, greatest angle between their normals in degrees)] of the edges with two faces."""
    from mtstudio.kernel.geometry_surface_quality import continuity
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
    from OCP.TopExp import TopExp
    from mtstudio.kernel.occ_compat import occ_edge, occ_face, shape_ancestor_map
    owners = shape_ancestor_map()
    TopExp.MapShapesAndAncestors_s(base, TopAbs_EDGE, TopAbs_FACE, owners)
    out = []
    for k in range(1, owners.Extent() + 1):
        edge, pair = occ_edge(owners.FindKey(k)), [occ_face(f) for f in owners.FindFromIndex(k)]
        if len(pair) == 2 and not pair[0].IsSame(pair[1]):
            out.append((edge, pair[0], pair[1], _bend(edge, *pair)))
    return out


def sharp_edges(base, angle=8.0):
    """The edges where a skin ends or bends by more than an angle (degrees)."""
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
    from OCP.TopExp import TopExp
    from mtstudio.kernel.occ_compat import occ_edge, shape_ancestor_map
    owners = shape_ancestor_map()
    TopExp.MapShapesAndAncestors_s(base, TopAbs_EDGE, TopAbs_FACE, owners)
    rims = [occ_edge(owners.FindKey(k)) for k in range(1, owners.Extent() + 1) if len(list(owners.FindFromIndex(k))) < 2]
    return rims + [edge for edge, _, _, bend in _edges_between(base) if bend > angle]


def _on_face(edge, face, share):
    """(point, outward normal, direction out of the face across the edge) at a share of the edge's length."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_REVERSED
    from OCP.TopExp import TopExp_Explorer
    from OCP.gp import gp_Pnt, gp_Vec
    from mtstudio.kernel.occ_compat import occ_edge
    own, walk = edge, TopExp_Explorer(face, TopAbs_EDGE)
    while walk.More():
        if walk.Current().IsSame(edge):
            own = occ_edge(walk.Current())
            break
        walk.Next()
    first, last = BRep_Tool.Range_s(own, face)
    flat = BRep_Tool.CurveOnSurface_s(own, face, first, last).Value(first + share * (last - first))
    point, normal, _ = _props(face, flat.X(), flat.Y())
    curve, p, d = BRepAdaptor_Curve(own), gp_Pnt(), gp_Vec()
    curve.D1(first + share * (last - first), p, d)
    along = (d.X(), d.Y(), d.Z())
    size = math.sqrt(sum(c * c for c in along)) or 1.0
    sign = (1.0 if own.Orientation() != TopAbs_REVERSED else -1.0) / size
    if normal is None:
        return point, None, None
    a, b = [sign * c for c in along], normal      # the face lies left of its edge seen from outside: out of it is to the right, edge x normal
    out = (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
    return point, normal, out


def _bend(edge, one, two):
    worst = 0.0
    for share in (0.02, 0.25, 0.5, 0.75, 0.98):
        a, b = _on_face(edge, one, share)[1], _on_face(edge, two, share)[1]
        if a and b:
            worst = max(worst, math.degrees(math.acos(max(-1.0, min(1.0, sum(x * y for x, y in zip(a, b)))))))
    return worst


def carried_on(surface, reach, along_u, after, order=2):
    """A spline surface with a piece of about `reach` added at one end, where it goes on with the same slope and (order 2) the same curvature. Open CASCADE has
    GeomLib::ExtendSurfByLength for it, whose result does not come back through the Python binding."""
    import numpy as np
    from OCP.Geom import Geom_BSplineSurface
    from mtstudio.kernel.geometry_surface_recipes import arrays
    real1, int1, _, pnt2 = arrays()
    nu, nv = surface.NbUPoles(), surface.NbVPoles()
    poles = np.array([[(*(c * surface.Weight(i, j) for c in surface.Pole(i, j).Coord()), surface.Weight(i, j)) for j in range(1, nv + 1)] for i in range(1, nu + 1)])
    if not along_u:
        poles = poles.transpose(1, 0, 2)
    degree = surface.UDegree() if along_u else surface.VDegree()
    count = surface.NbUKnots() if along_u else surface.NbVKnots()
    knot, many = (surface.UKnot, surface.UMultiplicity) if along_u else (surface.VKnot, surface.VMultiplicity)
    flat = np.array([knot(k) for k in range(1, count + 1) for _ in range(many(k))])
    if not after:
        poles, flat = poles[::-1], -flat[::-1]
    if degree < 3:      # a line or an arc has not the freedom to take up a curvature
        order = min(order, 1)
    size = len(poles)
    slope = lambda i: degree * (poles[i + 1] - poles[i]) / (flat[i + degree + 1] - flat[i + 1])      # noqa: E731
    first = slope(size - 2)
    second = (degree - 1) * (first - slope(size - 3)) / (flat[size + degree - 2] - flat[size - 1]) if order > 1 and size > 2 else np.zeros_like(first)
    w = poles[-1, :, 3:]
    speeds = np.linalg.norm((first[:, :3] - poles[-1, :, :3] / w * first[:, 3:]) / w, axis=1)
    step = reach / max(speeds.min(), speeds.max() * 0.2, 1e-12)
    added = [poles[-1] + step * k / degree * first + (step * step * k * (k - 1) / (2 * degree * (degree - 1)) * second if degree > 1 else 0) for k in range(1, degree + 1)]
    poles = np.concatenate([poles, np.array(added)])
    if poles[..., 3].min() <= 0:
        raise ValueError('a surface could not be carried on past its end')
    end = flat[-1] + step
    flat = np.concatenate([flat[:-1], np.full(degree + 1, end)])      # the old end stays as a knot of multiplicity `degree`; the join is smooth by the poles
    if not after:
        poles, flat = poles[::-1], -flat[::-1]
    if not along_u:
        poles = poles.transpose(1, 0, 2)
    values = sorted(set(flat.tolist()))
    times = [int((flat == v).sum()) for v in values]
    other = [((surface.VKnot if along_u else surface.UKnot)(k), (surface.VMultiplicity if along_u else surface.UMultiplicity)(k)) for k in range(1, (surface.NbVKnots() if along_u else surface.NbUKnots()) + 1)]
    grid, weights = _grids(pnt2, poles)
    mine, their = (_row(real1, values), _row(int1, times)), (_row(real1, [k for k, _ in other]), _row(int1, [m for _, m in other]))
    (ku, mu), (kv, mv) = (mine, their) if along_u else (their, mine)
    made = Geom_BSplineSurface(grid, weights, ku, kv, mu, mv, surface.UDegree(), surface.VDegree())
    for k in range(made.NbUKnots() - 1 if along_u else made.NbVKnots() - 1, 1, -1):      # drop what multiplicity the join does not need, or the kernel takes it for a corner
        (made.RemoveUKnot if along_u else made.RemoveVKnot)(k, max(1, degree - order), 1e-9)
    return made


def _row(cls, values):
    out = cls(1, len(values))
    for k, value in enumerate(values, start=1):
        out.SetValue(k, value)
    return out


def _grids(pnt2, poles):
    from OCP.collections import Array2_double
    from OCP.gp import gp_Pnt
    grid, weights = pnt2(1, poles.shape[0], 1, poles.shape[1]), Array2_double(1, poles.shape[0], 1, poles.shape[1])
    for i, line in enumerate(poles, start=1):
        for j, (x, y, z, w) in enumerate(line, start=1):
            grid.SetValue(i, j, gp_Pnt(x / w, y / w, z / w))
            weights.SetValue(i, j, float(w))
    return grid, weights


def _grown(face, reach, order=2):
    """The face's own surface, as far as `reach` past the face each way (one distance, or one for each of its four sides): the surface under a trimmed face goes on, and at its own end it is carried on smoothly."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepTools import BRepTools
    from OCP.Geom import Geom_BSplineSurface, Geom_RectangularTrimmedSurface
    from OCP.GeomAbs import GeomAbs_Plane
    from OCP.gp import gp_Pnt, gp_Vec
    reaches = list(reach) if isinstance(reach, (list, tuple)) else [reach] * 4
    surface = BRep_Tool.Surface_s(face)
    u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
    a0, a1, b0, b1 = surface.Bounds()
    if BRepAdaptor_Surface(face).GetType() == GeomAbs_Plane:
        most = max(reaches)
        return Geom_RectangularTrimmedSurface(surface, u0 - most, u1 + most, v0 - most, v1 + most, True, True)

    def speed(u, v, along_u):
        p, du, dv = gp_Pnt(), gp_Vec(), gp_Vec()
        surface.D1(u, v, p, du, dv)
        return (du if along_u else dv).Magnitude()

    def step(at, along_u, reach):      # how much parameter makes `reach` there
        rates = [speed(at, v0 + s * (v1 - v0), True) if along_u else speed(u0 + s * (u1 - u0), at, False) for s in (0.1, 0.5, 0.9)]
        return reach / max(min(rates), 1e-9 + max(rates) * 0.2)
    closed_u = surface.IsUClosed() and (u1 - u0) > 0.999 * (a1 - a0)
    closed_v = surface.IsVClosed() and (v1 - v0) > 0.999 * (b1 - b0)
    want = [u0 if closed_u else u0 - step(u0, True, reaches[0]), u1 if closed_u else u1 + step(u1, True, reaches[1]),
            v0 if closed_v else v0 - step(v0, False, reaches[2]), v1 if closed_v else v1 + step(v1, False, reaches[3])]
    if surface.IsUPeriodic() and want[1] - want[0] > surface.UPeriod():
        want[0], want[1] = (u0 + u1 - surface.UPeriod()) / 2, (u0 + u1 + surface.UPeriod()) / 2
    if surface.IsVPeriodic() and want[3] - want[2] > surface.VPeriod():
        want[2], want[3] = (v0 + v1 - surface.VPeriod()) / 2, (v0 + v1 + surface.VPeriod()) / 2
    short = [not surface.IsUPeriodic() and want[0] < a0 - 1e-12, not surface.IsUPeriodic() and want[1] > a1 + 1e-12,
             not surface.IsVPeriodic() and want[2] < b0 - 1e-12, not surface.IsVPeriodic() and want[3] > b1 + 1e-12]
    for k, (low, high) in enumerate(((a0, None), (None, a1), (b0, None), (None, b1))):
        if short[k]:
            want[k] = low if low is not None else high
    if want[0] <= a0 and want[1] >= a1 and want[2] <= b0 and want[3] >= b1 or not any(short):
        piece = surface if any(short) else Geom_RectangularTrimmedSurface(surface, *want, True, True)
    else:
        piece = Geom_RectangularTrimmedSurface(surface, *want, True, True)
    if any(short):
        from OCP.GeomConvert import GeomConvert
        piece = piece if isinstance(piece, Geom_BSplineSurface) else GeomConvert.SurfaceToBSplineSurface_s(piece)
        piece = piece.Copy()
        if piece.IsUPeriodic():      # a closed form: open at its seam, so its poles count as everyone else's
            piece.SetUNotPeriodic()
        if piece.IsVPeriodic():
            piece.SetVNotPeriodic()
        for k, missing in enumerate(short):
            if missing:
                piece = carried_on(piece, reaches[k], k < 2, k % 2 == 1, order)
    return piece


def _offset(surface, distance):
    """The surface moved along its normal by a signed distance, as a face."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.Geom import Geom_OffsetSurface
    from OCP.ShapeFix import ShapeFix_Shape
    moved = Geom_OffsetSurface(surface, distance, True)
    simple = moved.Surface()      # a moved plane or cylinder is one again
    made = BRepBuilderAPI_MakeFace(simple if simple is not None else moved, 1e-7).Face()
    fixed = ShapeFix_Shape(made)
    fixed.Perform()
    return fixed.Shape()


def _inward(face, t):
    from OCP.TopAbs import TopAbs_REVERSED
    return t if face.Orientation() == TopAbs_REVERSED else -t


def _through(points):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
    from OCP.GeomAPI import GeomAPI_Interpolate
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.occ_compat import harray1_pnt
    rows = harray1_pnt(1, len(points))
    for k, p in enumerate(points, start=1):
        rows.SetValue(k, gp_Pnt(*p))
    maker = GeomAPI_Interpolate(rows, False, 1e-9)
    maker.Perform()
    return BRepBuilderAPI_MakeEdge(maker.Curve()).Edge()


def _strip(edge, face, t, start, end, way):
    """A ruled strip beside an edge: from `start` to `end` along `way` ('out' of the face, or 'in' along its normal), off the skin by t for 'out'."""
    from OCP.BRepFill import BRepFill
    rows = [[], []]
    for k in range(17):
        p, n, out = _on_face(edge, face, k / 16)
        if n is None:
            raise ValueError('an edge has no direction across it')
        base = [a - (t * b if way == 'out' else 0.0) for a, b in zip(p, n)]
        go = out if way == 'out' else [-c for c in n]
        for row, d in zip(rows, (start, end)):
            row.append([a + d * b for a, b in zip(base, go)])
    return BRepFill.Face_s(_through(rows[0]), _through(rows[1]))


def _need(angle, round_, rim):
    """How far past an edge the sheet of a face is wanted, in walls: where two faces of the skin meet in a ridge the sheets cross before it, in a hollow they cross beyond it,
    and at an opening the sheet has to come out through the opened face."""
    if not rim and angle < 12.0:      # nearly smooth: the sheets cross at a hair's angle, so they are carried on until they have clearly parted
        return GRAZE
    if not rim:
        return 0.0 if round_ else math.tan(math.radians(min(angle, 140.0)) / 2)
    return min(REACH, math.tan(math.radians(90.0 - angle))) if round_ and 0 < angle < 90.0 else 0.0 if round_ else 1.5


def _reaches(face, rows, t):
    """The reach past each of the four sides of a face, from [(edge, need)]: an edge along a side counts for that side, a trimmed one for all."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepTools import BRepTools
    u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
    out = [0.3 * t] * 4
    for edge, need in rows:
        first, last = BRep_Tool.Range_s(edge, face)
        flat = BRep_Tool.CurveOnSurface_s(edge, face, first, last)
        places = [flat.Value(first + s * (last - first)) for s in (0.05, 0.5, 0.95)]
        gaps = [max(g) for g in zip(*(((p.X() - u0) / (u1 - u0), (u1 - p.X()) / (u1 - u0), (p.Y() - v0) / (v1 - v0), (v1 - p.Y()) / (v1 - v0)) for p in places))]
        for side in [gaps.index(min(gaps))] if min(gaps) < 0.02 else range(4):
            out[side] = max(out[side], (need + 0.3) * t)
    return out


def _is_round(edge, one, two):
    """Whether two faces meet in a ridge (the body is round there) and not in a hollow."""
    from OCP.BRepTools import BRepTools      # noqa: F401
    score = 0.0
    for share in (0.2, 0.5, 0.8):
        _, _, out = _on_face(edge, one, share)
        normal = _on_face(edge, two, share)[1]
        if out and normal:
            score += sum(a * b for a, b in zip(out, normal))
    return score >= 0


def _sheets(base, removed, t, order=2):
    """(the sheets that part the wall from the hollow, the removed faces that run smoothly on into the skin)."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_Sewing
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffsetShape
    every, joints = _faces(base), _edges_between(base)
    number = lambda face: next(k for k, other in enumerate(every) if other.IsSame(face))      # noqa: E731
    opened = {number(face) for face in removed}
    gone = set()
    for k, face in enumerate(every):      # a round tighter than the wall has no inside: its neighbours meet there
        spots = _samples(face, 6)      # none on a strip too thin to sample: that is no tight round (all() of nothing is true)
        if k not in opened and spots and all(max(_props(face, u, v)[2]) * t >= 0.98 for u, v in spots):
            gone.add(k)
    links = [(edge, number(a), number(b), angle) for edge, a, b, angle in joints]
    smooth = [(edge, a, b) for edge, a, b, angle in links if angle < TANGENT and not {a, b} & gone]
    group = list(range(len(every)))

    def root(k):
        while group[k] != k:
            k = group[k]
        return k
    for _, a, b in smooth:
        if not a in opened and not b in opened:      # noqa: E713
            group[root(a)] = root(b)
    running = {k for _, a, b in smooth for k in (a, b) if k in opened and not {a, b} <= opened}      # opened faces that go on smoothly into the skin
    sheets = []
    for leader in {root(k) for k in range(len(every)) if k not in opened and k not in gone}:
        members = [k for k in range(len(every)) if root(k) == leader and k not in opened and k not in gone]
        if len(members) == 1:
            face = every[members[0]]
            mine = members[0]
            rows = [(edge, _need(angle, _is_round(edge, every[a], every[b]), not {a, b}.isdisjoint(opened))) for edge, a, b, angle in links if mine in (a, b)]
            if any(mine in (a, b) and not {a, b}.isdisjoint(gone) for _, a, b, _ in links):
                rows += [(edge, 1.5) for edge, a, b, _ in links if mine in (a, b) and not {a, b}.isdisjoint(gone)]
            sheets.append(_offset(_grown(face, _reaches(face, rows, t), order), _inward(face, t)))
            continue
        sewing = BRepBuilderAPI_Sewing(max(1e-5, t * 5e-3))
        for k in members:
            alone = BRepOffsetAPI_MakeOffsetShape()
            alone.PerformBySimple(every[k], -t)
            if not alone.IsDone():
                raise ValueError('a face could not be offset')
            sewing.Add(alone.Shape())
        for edge, a, b, angle in links:
            mine = a if a in members else b if b in members else None
            other = b if mine == a else a
            if mine is not None and other not in members:
                need = max(_need(angle, _is_round(edge, every[a], every[b]), other in opened), 1.5 if other in gone else 0.0)
                if need:
                    sewing.Add(_strip(edge, every[mine], t, 0.0, (need + 0.3) * t, 'out'))
        sewing.Perform()
        sheets.append(sewing.SewedShape())
    if running:
        for k in running:
            sheets.append(_offset(_grown(every[k], 0.2 * t), _inward(every[k], t)))
        for edge, a, b in smooth:
            if (a in running) != (b in running):
                sheets.append(_strip(edge, every[a], t, -0.1 * t, 1.1 * t, 'in'))
    return sheets, [every[k] for k in running]


def wall(base, removed, t):
    """The solid `base` hollowed to a wall of t inside its skin, the `removed` faces open."""
    try:
        return _wall(base, removed, t, 2)
    except RuntimeError as error:
        first = ValueError(f'the kernel stopped ({error})')
    except ValueError as error:
        first = error
    try:
        return _wall(base, removed, t, 1)      # carried on straight: a tightly curved end curls up when its curvature goes on
    except (ValueError, RuntimeError):
        near = _tightest(base, removed, t) or _nearly_smooth(base, removed)
        raise ValueError(f'{first}{near}') from None


def _tightest(base, removed, t):
    """Where the skin bends tighter than the wall, so that its inside would fold over itself."""
    kept = [face for face in _faces(base) if not _in_any(face, removed)]
    bend, at = max(((max(row[2]), row[0]) for face in kept for row in (_props(face, u, v) for u, v in _samples(face, 30 if len(kept) < 12 else 8))), default=(0.0, None))      # no face left to sample: nothing bends too tightly
    if bend * t < 0.98:
        return ''
    r = 1000 / bend
    return (f'. The skin bends to a radius of {r:.3g} mm near ({at[0] * 1000:.1f}, {at[1] * 1000:.1f}, {at[2] * 1000:.1f}) mm, tighter than the {t * 1000:g} mm wall: '
            f'use a wall under {r:.2g} mm, or make the form rounder there')


def _nearly_smooth(base, removed):
    """What to do about faces that almost run on into each other: their sheets cross at a hair's angle, which is what most often stops a wall."""
    rows = [(angle, _on_face(edge, one, 0.5)[0]) for edge, one, two, angle in _edges_between(base) if TANGENT <= angle < 12.0 and not (_in_any(one, removed) or _in_any(two, removed))]
    if not rows:
        return ''
    angle, at = min(rows)
    return (f'. Two faces meet at only {angle:.1f} degrees near ({at[0] * 1000:.1f}, {at[1] * 1000:.1f}, {at[2] * 1000:.1f}) mm: make them run on smoothly or meet at a clear edge, '
            'or cut the form there before the shell')


def _wall(base, removed, t, order):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Splitter
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import list_of_shape
    from mtstudio.kernel.geometry_kernel import _boolean_shape
    sheets, running = _sheets(base, removed, t, order)
    skin = _compound([face for face in _faces(base) if not _in_any(face, removed)])
    opened = _compound(running) if running else None
    body, tools = list_of_shape(), list_of_shape()
    body.Append(base)
    for sheet in sheets:
        tools.Append(sheet)
    splitter = BRepAlgoAPI_Splitter()
    splitter.SetArguments(body)
    splitter.SetTools(tools)
    splitter.SetNonDestructive(True)
    splitter.Build()
    if not splitter.IsDone() or splitter.Shape().IsNull():
        raise ValueError('the solid could not be parted along the inside of the wall')
    cells, walk = [], TopExp_Explorer(splitter.Shape(), TopAbs_SOLID)
    while walk.More():
        cells.append(walk.Current())
        walk.Next()

    def hollow(cell):
        for face in _faces(cell):
            for u, v in _samples(face, 3)[:5]:
                p, n, _ = _props(face, u, v)
                if n is None:
                    continue
                p = [a - 0.02 * t * b for a, b in zip(p, n)]
                far = _away(p, skin)
                if far < 0.9 * t and not (opened is not None and _away(p, opened) < far - 1e-3 * t):
                    return False
        return True
    parts = [cell for cell in cells if not hollow(cell)]
    if len(parts) == len(cells):
        raise ValueError('nothing is left to take out: the wall may be too thick for this solid')
    shape = parts[0]
    for part in parts[1:]:
        shape = _boolean_shape('union', shape, part)
    shape = _closed(shape)
    if not BRepCheck_Analyzer(shape).IsValid() or not 0 < _roughly(shape) < _roughly(base):
        raise ValueError('the parts of the wall do not make a sound solid')
    from mtstudio.kernel import history_naming
    if len(parts) == 1:
        history_naming.record('shell', splitter, [('A', base)], shape)
    return checked(base, removed, shape, t)


def _closed(shape):
    """The wall without the bits of sheet the splitter left hanging in it where two sheets met at a hair's angle, and its shells marked closed when they are."""
    from OCP.BRep import BRep_Builder, BRep_Tool
    from OCP.BRepTools import BRepTools
    from OCP.TopAbs import TopAbs_SHELL
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS_Solid
    builder, out, count = BRep_Builder(), TopoDS_Solid(), 0
    builder.MakeSolid(out)
    walk = TopExp_Explorer(shape, TopAbs_SHELL)
    while walk.More():
        shell = walk.Current()
        BRepTools.RemoveInternals_s(shell, True)
        if BRep_Tool.IsClosed_s(shell):
            shell.Closed(True)
            builder.Add(out, shell)
            count += 1
        walk.Next()
    if not count:
        raise ValueError('the parts of the wall do not close')
    return out


# ---------------------------------------------------------------- a skin with sharp edges, made thick
def _parts(skin):
    """The smooth parts of a skin, each a shell of its own, and its sharp edges [(edge, face, face)]."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Sewing
    every, joints = _faces(skin), _edges_between(skin)
    number = lambda face: next(k for k, other in enumerate(every) if other.IsSame(face))      # noqa: E731
    group = list(range(len(every)))
    sharp = []
    for edge, one, two, angle in joints:
        if angle >= TANGENT:
            sharp.append((edge, one, two))
            continue
        a, b = group[number(one)], group[number(two)]
        group = [b if g == a else g for g in group]
    parts = []
    for leader in dict.fromkeys(group):
        members = [every[k] for k in range(len(every)) if group[k] == leader]
        if len(members) == 1:
            parts.append(members[0])
            continue
        sewing = BRepBuilderAPI_Sewing(1e-6)
        for face in members:
            sewing.Add(face)
        sewing.Perform()
        parts.append(sewing.SewedShape())
    return parts, sharp


def has_sharp_edge(skin):
    return len(_faces(skin)) > 1 and any(angle >= 3.0 for *_, angle in _edges_between(skin))


def _wedge(edge, one, two, t):
    """The round piece between two thick parts on the outside of a sharp edge."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire
    from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections
    from OCP.GC import GC_MakeArcOfCircle
    from OCP.gp import gp_Pnt
    loft = BRepOffsetAPI_ThruSections(True, False, 1e-7)
    loft.CheckCompatibility(False)
    for k in range(13):
        p, a, _ = _on_face(edge, one, k / 12)
        _, b, _ = _on_face(edge, two, k / 12)
        middle = [x + y for x, y in zip(a, b)]
        size = math.sqrt(sum(c * c for c in middle))
        if size < 1e-3:
            raise ValueError('the skin folds flat back on itself along an edge')
        at = lambda n: gp_Pnt(*(c + t * d for c, d in zip(p, n)))      # noqa: B023, E731
        start, first, last = gp_Pnt(*p), at(a), at(b)
        wire = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(start, first).Edge(), BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(first, at([c / size for c in middle]), last).Value()).Edge(),
                                       BRepBuilderAPI_MakeEdge(last, start).Edge())
        loft.AddWire(wire.Wire())
    loft.Build()
    if not loft.IsDone():
        raise ValueError('the outside of a sharp edge could not be rounded')
    return loft.Shape()


def thick_skin(skin, distance):
    """A sewn skin with sharp edges made a solid on one side of it (distance > 0: the side its normals point to). Open CASCADE thickens a smooth skin only: each smooth
    part is thickened alone, the gap that opens on the outside of an edge is filled with a round piece, and all are joined."""
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.BRepOffset import BRepOffset_MakeOffset, BRepOffset_Skin
    from OCP.GeomAbs import GeomAbs_Arc
    from OCP.TopAbs import TopAbs_SOLID
    from mtstudio.kernel.geometry_kernel import _boolean_shape
    from mtstudio.kernel.history_naming import named_copy
    parts, sharp = _parts(skin)
    if not sharp:
        raise ValueError('the skin has no sharp edge')
    pieces = []
    for part in parts:
        maker = BRepOffset_MakeOffset()
        maker.Initialize(named_copy(part)[0], distance, 1e-7, BRepOffset_Skin, True, False, GeomAbs_Arc, True)
        maker.MakeOffsetShape()
        if not maker.IsDone() or maker.Shape().ShapeType() != TopAbs_SOLID:
            raise ValueError('one of its parts bends tighter than the thickness')
        pieces.append(maker.Shape())
    for edge, one, two in sharp:
        if _is_round(edge, one, two) == (distance > 0):
            pieces.append(_wedge(edge, one, two, distance))
    made = pieces[0]
    for piece in pieces[1:]:
        made = _boolean_shape('union', made, piece)
    solids = _solids(made)
    if len(solids) != 1 or not BRepCheck_Analyzer(solids[0]).IsValid():
        raise ValueError('its parts could not be joined')
    return solids[0]


def _solids(shape):
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    out, walk = [], TopExp_Explorer(shape, TopAbs_SOLID)
    while walk.More():
        out.append(walk.Current())
        walk.Next()
    return out


def offset_skin(skin, distance):
    """A sewn skin with sharp edges moved along its normals: the far side of the same skin made thick."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Sewing
    solid, sewing, count = thick_skin(skin, distance), BRepBuilderAPI_Sewing(1e-5), 0
    for face in _faces(solid):
        gaps = [_away(_props(face, u, v)[0], skin) for u, v in _samples(face, 3)]
        if gaps and min(gaps) > 0.98 * abs(distance):      # a strip too thin to sample (a short distance's side wall) is not the far side
            sewing.Add(face.Reversed() if distance < 0 else face)
            count += 1
    if not count:
        raise ValueError('nothing is left of the far side')
    sewing.Perform()
    return sewing.SewedShape()
