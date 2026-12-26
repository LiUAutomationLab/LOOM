"""A surface thickened by a different amount in different places (surfacing audit gap 17): a hearing aid, a sole, a grip. Each face is offset by a smooth function of the place
and drawn anew over the same parameters, so its own trim lines serve for the offset face too and neighbours still meet along their shared edge."""
from __future__ import annotations

import math

SPANS = 24       # pieces each way of an offset face


def thickness_at(places, values):
    """Thickness as a function of a point in space: each value at its own place, smooth and never outside them between."""
    def value(p):
        total = weight = 0.0
        for place, t in zip(places, values):
            d = sum((a - b) ** 2 for a, b in zip(p, place))
            if d < 1e-16:
                return t
            total += t / d
            weight += 1 / d
        return total / weight
    return value


def _offset_geometry(face, way, reach):
    """The face's surface moved by way * reach(point) along its normal, as a cubic over the same parameters."""
    import numpy as np
    return _drawn_again(face, lambda p, normal: np.array(p) + way * reach(p) * np.array(normal))


def _drawn_again(face, move, spans=None):
    """The face's surface with every place moved by move(point, outward normal) -> new point, as a cubic over the same parameters."""
    import numpy as np
    from OCP.BRep import BRep_Tool
    from OCP.BRepTools import BRepTools
    from OCP.Geom import Geom_BSplineSurface
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_curve_net import basis
    from mtstudio.kernel.geometry_design_curves import _class
    from mtstudio.kernel.geometry_wall import _props
    from mtstudio.kernel.occ_compat import array2_pnt
    u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
    surface = BRep_Tool.Surface_s(face)
    sides = []
    for a, b, own in ((u0, u1, _knots(surface, True)), (v0, v1, _knots(surface, False))):
        inner = {a + (b - a) * k / (spans or SPANS) for k in range(1, spans or SPANS)} if not own else _refined([a, *[k for k in own if a + 1e-9 * (b - a) < k < b - 1e-9 * (b - a)], b], spans or SPANS)
        line = np.array([a, *sorted(inner - {a, b}), b])
        full = np.concatenate([[a] * 3, line, [b] * 3])
        at = np.array([full[k + 1:k + 4].mean() for k in range(len(full) - 4)])
        at[0], at[-1] = a, b
        sides.append((line, full, at, basis(full, 3, at)))
    (us, _, ug, um), (vs, _, vg, vm) = sides
    grid = np.empty((len(ug), len(vg), 3))
    for i, u in enumerate(ug):
        for j, v in enumerate(vg):
            p, normal, _ = _props(face, float(u), float(v))
            if normal is None:      # a pole: the normal just beside it
                normal = _props(face, float(u + (u1 - u0) * (1e-5 if i == 0 else -1e-5)), float(v + (v1 - v0) * (1e-5 if j == 0 else -1e-5)))[1]
            if normal is None:
                raise ValueError('the surface has a place without a direction')
            grid[i, j] = move(p, normal)
    poles = np.linalg.solve(um, grid.reshape(len(ug), -1)).reshape(grid.shape)
    poles = np.moveaxis(np.linalg.solve(vm, np.moveaxis(poles, 1, 0).reshape(len(vg), -1)).reshape(len(vg), len(ug), 3), 0, 1)
    points = array2_pnt(1, len(ug), 1, len(vg))
    for i in range(len(ug)):
        for j in range(len(vg)):
            points.SetValue(i + 1, j + 1, gp_Pnt(*(float(c) for c in poles[i, j])))
    Reals, Ints = _class('Array1_double', 'TColStd_Array1OfReal'), _class('Array1_int', 'TColStd_Array1OfInteger')
    rows = []
    for line in (us, vs):
        knots, counts = Reals(1, len(line)), Ints(1, len(line))
        for k, value in enumerate(line, start=1):
            knots.SetValue(k, float(value))
            counts.SetValue(k, 4 if k in (1, len(line)) else 1)
        rows.append((knots, counts))
    return Geom_BSplineSurface(points, rows[0][0], rows[1][0], rows[0][1], rows[1][1], 3, 3)


def _knots(surface, along_u):
    """Where a spline surface's own pieces meet; the offset is drawn with the same joints, so it bends where the skin does."""
    from OCP.Geom import Geom_BSplineSurface
    if not isinstance(surface, Geom_BSplineSurface):
        return []
    count = surface.NbUKnots() if along_u else surface.NbVKnots()
    return [(surface.UKnot if along_u else surface.VKnot)(k) for k in range(1, count + 1)]


def _refined(line, spans=SPANS):
    """The joints with the wide pieces divided, about SPANS pieces in all (and never more than 60)."""
    wide = (line[-1] - line[0]) / spans
    if len(line) > 60:
        line = line[::len(line) // 60 + 1] + [line[-1]]
    out = set(line)
    for a, b in zip(line, line[1:]):
        parts = int(math.ceil((b - a) / wide - 1e-9))
        out |= {a + (b - a) * k / parts for k in range(1, parts)}
    return out


def _twin(face, surface):
    """The face's trim lines on another surface with the same parameters: (the new face, [(old edge, new edge, oriented)])."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
    from OCP.BRepLib import BRepLib
    from OCP.BRepTools import BRepTools, BRepTools_WireExplorer
    from OCP.TopAbs import TopAbs_REVERSED, TopAbs_WIRE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_edge, occ_face, occ_wire
    plain = occ_face(face.Oriented(__import__('OCP.TopAbs', fromlist=['x']).TopAbs_FORWARD))
    outer, pairs, wires = BRepTools.OuterWire_s(plain), [], []
    walk = TopExp_Explorer(plain, TopAbs_WIRE)
    while walk.More():
        wire, maker, go = occ_wire(walk.Current()), BRepBuilderAPI_MakeWire(), None
        go = BRepTools_WireExplorer(wire, plain)
        while go.More():
            edge = occ_edge(go.Current())
            a, b = BRep_Tool.Range_s(edge)
            flat = BRep_Tool.CurveOnSurface_s(edge, plain, 0.0, 0.0)
            new = BRepBuilderAPI_MakeEdge(flat, surface, a, b).Edge()
            BRepLib.BuildCurves3d_s(new)
            if edge.Orientation() == TopAbs_REVERSED:
                new = occ_edge(new.Reversed())
            maker.Add(new)
            if not BRep_Tool.Degenerated_s(edge):
                pairs.append((edge, new))
            go.Next()
        if not maker.IsDone():
            raise ValueError('the rim of the thicker side does not close')
        wires.append((maker.Wire(), wire.IsSame(outer)))
        walk.Next()
    made = BRepBuilderAPI_MakeFace(surface, next(w for w, is_outer in wires if is_outer), True)
    for wire, is_outer in wires:
        if not is_outer:
            made.Add(wire)
    if not made.IsDone():
        raise ValueError('the offset side could not be drawn')
    return made.Face(), pairs


def thick_varying(skin, places, values, side, sheets=None):
    """A skin made solid, `values[k]` thick at `places[k]` and smooth between; sheets: where its two sides lie, in shares of the thickness along the normal."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeSolid, BRepBuilderAPI_Sewing
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.BRepFill import BRepFill
    from OCP.BRepLib import BRepLib
    from OCP.TopAbs import TopAbs_FORWARD, TopAbs_SHELL
    from mtstudio.kernel.geometry_surface_quality import faces
    from mtstudio.kernel.geometry_wall import has_sharp_edge
    from mtstudio.kernel.occ_compat import _cast, indexed_map_of_shape, occ_edge
    if has_sharp_edge(skin):
        raise ValueError('a thickness that changes needs a smooth skin: round the sharp edge first, or thicken each side of it on its own')
    reach = thickness_at(places, values)
    sheets = sheets or {'normal': (0.0, 1.0), 'reverse': (0.0, -1.0), 'both': (-0.5, 0.5)}[side]
    sewing, count, rims = BRepBuilderAPI_Sewing(2e-6), indexed_map_of_shape(), {}
    for face in faces(skin):
        twins = []
        for way in sheets:
            new, pairs = _twin(face, _offset_geometry(face, way, reach)) if way else (face, None)
            sewing.Add(new)
            twins.append(pairs)
        for k, (edge, far) in enumerate(twins[1]):
            at = count.Add(edge)
            rims.setdefault(at, []).append((edge if twins[0] is None else twins[0][k][1], far))
    for rows in rims.values():
        if len(rows) == 1:      # an edge of one face only: the rim, closed by straight lines across the wall
            near, far = (occ_edge(edge.Oriented(TopAbs_FORWARD)) for edge in rows[0])
            sewing.Add(BRepFill.Face_s(near, far))
    sewing.Perform()
    made = sewing.SewedShape()
    if made.ShapeType() != TopAbs_SHELL or sewing.NbFreeEdges():
        raise ValueError('its two sides do not close: the skin may bend tighter than the thickness somewhere')
    solid = BRepBuilderAPI_MakeSolid(_cast('Shell', made)).Solid()
    BRepLib.OrientClosedSolid_s(solid)
    if not BRepCheck_Analyzer(solid).IsValid():
        raise ValueError('its sides cross: the skin bends tighter than the thickness somewhere')
    return solid


def skin_band(body, within, normal, thickness, side):
    """The skin of `body` inside `within` that faces along `normal`, made a layer outside or inside the body; its sides stand square to the skin. It reaches a little through
    the skin, so that joining or cutting it never works on two faces that coincide."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from mtstudio.kernel.geometry_surface_quality import faces
    from mtstudio.kernel.geometry_wall import _compound, _props, _samples
    common = BRepAlgoAPI_Common(_compound(faces(body)), within)
    if not common.IsDone():
        raise ValueError('The outline could not be laid on the skin')
    under = []
    for face in faces(common.Shape()):
        leans = sorted(sum(a * b for a, b in zip(_props(face, u, v)[1] or (0, 0, 0), normal)) for u, v in _samples(face))
        if leans and leans[len(leans) // 2] > 0.05:
            under.append(face)
    if not under:
        raise ValueError('The outline does not reach the skin: put the plane on or above the face, and make reach larger')
    sheets = (-0.2, 1.0) if side == 'outside' else (-1.0, 0.2)
    made = []
    for patch in _pieces(under):
        try:
            made.append(thick_varying(patch, [(0.0, 0.0, 0.0)], [thickness], 'normal', sheets))
        except ValueError as error:
            raise ValueError(f'The label could not follow the skin: {error}') from None
    return made[0] if len(made) == 1 else _compound(made)


def _pieces(found):
    """Faces in groups that hang together by their edges, each a compound."""
    from mtstudio.kernel.geometry_surface_quality import unique_edges
    from mtstudio.kernel.geometry_wall import _compound
    from mtstudio.kernel.occ_compat import indexed_map_of_shape
    table, groups = indexed_map_of_shape(), []
    for face in found:
        mine, faces_ = {table.Add(edge) for edge in unique_edges(face)}, [face]
        for other in [group for group in groups if group[0] & mine]:
            mine |= other[0]
            faces_ = other[1] + faces_
            groups.remove(other)
        groups.append((mine, faces_))
    return [_compound(group[1]) for group in groups]
