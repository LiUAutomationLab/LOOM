"""Work package P8, kernel items of the feature-gap workbook.

extendCurveToSurface / extendCurveToFace (N6): a curve lengthened at one end until it meets a surface, or a face of a solid. A straight end
runs on along its line, a circular end along its circle, any other end (a spline) straight on along its end tangent, joined to it tangent
continuous into one B-spline (GeomConvert_CompCurveToBSplineCurve; GeomLib.ExtendCurveToPoint cannot be used from Python: it replaces the
curve handle it is given, and OCP does not hand the new one back); the meeting point is the first crossing ahead of the end that lies inside the face (GeomAPI_IntCS, then
BRepClass_FaceClassifier on the face's own boundary). The end nearest `near` is extended; with no point, the end that meets the target
sooner.

filletSetback (B3): the edges that meet at a corner filleted, with the corner blend set back along each edge. Open CASCADE has no setback
call, so it is made from pieces: BRepFilletAPI_MakeFillet rounds the edges, BRepAlgoAPI_Splitter cuts every face where a sphere of the
setback radius about the corner crosses it, the faces inside are taken out, and BRepFill_Filling closes the opening with one patch held
tangent (G1) to every face around it; the faces are sewn back into a solid. On a 50 mm box corner (4 mm fillets with a 5 to 16 mm setback,
10 mm fillets with 15 to 25 mm) the solid is valid and every face meets its neighbours within 0.5 degrees, in about 0.3 s.
"""
from __future__ import annotations

import math


def _end_edge(edges, end):
    return edges[0] if end == 'a' else edges[-1]


def _carrier(edge, end):
    """(curve, first, last, sign, base): a curve that runs past the edge's `end` ('a' start, 'b' finish), the edge's own range on it, and which
    way along its parameter the extension goes (+1 past last, -1 before first). For a spline the curve is the tangent line at the end (from 0
    outwards) and `base` the spline itself, which the extension is joined to."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.Geom import Geom_Circle, Geom_Line, Geom_TrimmedCurve
    from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Ellipse, GeomAbs_Line
    from OCP.GeomConvert import GeomConvert
    from OCP.gp import gp_Pnt, gp_Vec
    adaptor = BRepAdaptor_Curve(edge)
    first, last = adaptor.FirstParameter(), adaptor.LastParameter()
    reversed_edge = edge.Orientation() == 1     # TopAbs_REVERSED: the edge runs against its curve
    at_last = (end == 'b') != reversed_edge
    sign = 1 if at_last else -1
    kind = adaptor.GetType()
    if kind == GeomAbs_Line:
        return Geom_Line(adaptor.Line()), first, last, sign, None
    if kind in (GeomAbs_Circle, GeomAbs_Ellipse):
        curve = BRep_Tool.Curve_s(edge, 0.0, 0.0)
        basis = curve.BasisCurve() if hasattr(curve, 'BasisCurve') else curve
        return (Geom_Circle(adaptor.Circle()) if kind == GeomAbs_Circle else basis), first, last, sign, None
    spline = GeomConvert.CurveToBSplineCurve_s(Geom_TrimmedCurve(BRep_Tool.Curve_s(edge, 0.0, 0.0), first, last))
    point, tangent = gp_Pnt(), gp_Vec()
    spline.D1(last if at_last else first, point, tangent)
    if tangent.Magnitude() < 1e-12:
        raise ValueError('The end of the curve has no direction to extend along')
    from OCP.gp import gp_Dir
    outward = gp_Dir(tangent.Multiplied(sign))
    from OCP.gp import gp_Lin
    return Geom_Line(gp_Lin(point, outward)), 0.0, 0.0, 1, spline


def _hits(curve, faces):
    """(w, point) of every crossing of `curve` with the faces, inside each face's boundary."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepClass import BRepClass_FaceClassifier
    from OCP.GeomAPI import GeomAPI_IntCS
    from OCP.TopAbs import TopAbs_IN, TopAbs_ON
    from OCP.gp import gp_Pnt2d
    out = []
    for face in faces:
        surface = BRep_Tool.Surface_s(face)
        meet = GeomAPI_IntCS(curve, surface)
        if not meet.IsDone():
            continue
        for index in range(1, meet.NbPoints() + 1):
            u, v, w = meet.Parameters(index)
            state = BRepClass_FaceClassifier(face, gp_Pnt2d(u, v), 1e-7).State()
            if state in (TopAbs_IN, TopAbs_ON):
                p = meet.Point(index)
                out.append((w, (p.X(), p.Y(), p.Z())))
    return out


def end_is_start(edge, end):
    """Whether `end` of the edge is the start of its curve."""
    return (end == 'a') != (edge.Orientation() == 1)


def _extension(edge, end, faces):
    """(new edge, added length, its B-spline) for one end of an edge, or None when that end never meets the faces."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
    from OCP.GCPnts import GCPnts_AbscissaPoint
    from OCP.Geom import Geom_TrimmedCurve
    from OCP.GeomAdaptor import GeomAdaptor_Curve
    from OCP.GeomConvert import GeomConvert, GeomConvert_CompCurveToBSplineCurve
    curve, first, last, sign, base = _carrier(edge, end)
    periodic = curve.IsPeriodic()
    period = curve.Period() if periodic else 0.0
    tip = last if sign > 0 else first
    best = None
    for w, _ in _hits(curve, faces):
        if periodic:     # a circle: the crossing ahead of the end, once round at most
            w = tip + ((w - tip) % period if sign > 0 else -((tip - w) % period))
        ahead = (w - tip) * sign
        if ahead > 1e-9 and (best is None or ahead < best[0]):
            best = (ahead, w)
    if best is None:
        return None
    w = best[1]
    if base is not None:      # a spline and its tangent run-on, joined end to end into one B-spline (the run-on first when the start is extended)
        run_on = GeomConvert.CurveToBSplineCurve_s(Geom_TrimmedCurve(curve, 0.0, w))
        if end_is_start(edge, end):
            run_on.Reverse()
        joined = GeomConvert_CompCurveToBSplineCurve(base)
        if not joined.Add(run_on, 1e-7, not end_is_start(edge, end)):
            return None
        spline = joined.BSplineCurve()
        return BRepBuilderAPI_MakeEdge(spline).Edge(), w, spline
    start, stop = (first, w) if sign > 0 else (w, last)
    made = BRepBuilderAPI_MakeEdge(curve, start, stop).Edge()
    spline = GeomConvert.CurveToBSplineCurve_s(Geom_TrimmedCurve(curve, start, stop))     # the exact B-spline of the new end, for the recipe
    added = GCPnts_AbscissaPoint.Length_s(GeomAdaptor_Curve(curve, min(tip, w), max(tip, w)))
    return made, added, spline


def extend_curve(curve_value_in, faces, near=None):
    """The Curve value lengthened at one end to the faces, and the length added."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from mtstudio.kernel.geometry_surface_recipes import bspline_recipe, curve_edges, curve_recipe, curve_value, wire_of
    if isinstance(curve_value_in, dict) and curve_value_in.get('kind') == 'interpolated arc' and len(curve_value_in.get('arc') or []) == 3             and not curve_value_in.get('curve_spec'):     # an arc through three points (Arc3D): extended round its own circle, exactly
        from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
        from OCP.GC import GC_MakeArcOfCircle
        from OCP.gp import gp_Pnt
        recipe = {'mode': 'arc'}
        edges = [BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(*(gp_Pnt(*p) for p in curve_value_in['arc'])).Value()).Edge()]
    else:
        recipe = curve_recipe(curve_value_in, 'curve')
        if recipe.get('closed'):
            raise ValueError('A closed curve has no end to extend')
        edges = curve_edges(recipe)
    if not faces:
        raise ValueError('There is no face to extend the curve to')

    def end_point(edge, end):
        adaptor = BRepAdaptor_Curve(edge)
        reversed_edge = edge.Orientation() == 1
        at_last = (end == 'b') != reversed_edge
        p = adaptor.Value(adaptor.LastParameter() if at_last else adaptor.FirstParameter())
        return (p.X(), p.Y(), p.Z())
    ends = ('a', 'b')
    if near is not None:
        ends = (min(ends, key=lambda e: math.dist(end_point(_end_edge(edges, e), e), near)),)
    found = []
    for end in ends:
        made = _extension(_end_edge(edges, end), end, faces)
        if made is not None:
            found.append((made[1], end, made[0], made[2]))
    if not found:
        which = 'That end of the curve' if near is not None else 'Neither end of the curve'
        raise ValueError(f'{which} does not meet the target when extended: it runs past it or away from it')
    added, end, new_edge, new_spline = min(found, key=lambda row: row[0])
    rows = list(edges)
    rows[0 if end == 'a' else -1] = new_edge
    if recipe.get('mode') == 'polyline':      # a polyline keeps its corners: the end corner moves to the meeting point
        points = [list(p) for p in recipe['points']]
        points[0 if end == 'a' else -1] = list(end_point(new_edge, end))
        out = {'points': points, 'mode': 'polyline', 'closed': False}
    elif len(rows) == 1:
        out = bspline_recipe(new_spline)
    else:
        raise ValueError('Only a polyline or a single curve can be extended')
    return curve_value(rows[0] if len(rows) == 1 else wire_of(rows), out, 'extended curve'), added


def op_extend_curve_to_surface(raw):
    from mtstudio.kernel.geometry_kernel import _point
    from mtstudio.kernel.geometry_surface_recipes import faces, recipe_of, shape
    near = raw.get('near') or []
    point = list(_point(near[0] if isinstance(near, list) else near, 'near')) if near else None
    curve, added = extend_curve(raw['curve'], faces(shape(recipe_of(raw['surface'], 'Extend to a surface'))), point)
    return {'curve': curve, 'extension': added}


def op_extend_curve_to_face(raw):
    from mtstudio.kernel.geometry_kernel import _nearest_shapes, _point, _unique_faces, picked_point, shape_of
    picks = raw.get('at') or []
    if not picks:
        raise ValueError('Extend to a face needs a point on the face to run to (at)')
    solid = shape_of(raw['solid'])
    to = picked_point(picks[0])
    face = _nearest_shapes(solid, _unique_faces(solid), [to], 'face', [to.facing] if to.facing else None)[0]
    near = raw.get('near') or []
    point = list(_point(near[0] if isinstance(near, list) else near, 'near')) if near else None
    curve, added = extend_curve(raw['curve'], [face], point)
    return {'curve': curve, 'extension': added}


FILLING = (3, 60, 6, False, 1e-6, 1e-5, 0.0005, 0.1, 12, 20)   # degree, points on each edge, iterations, anisotropy, 3D / 2D / angular / curvature tolerances, max degree, max segments


def _corner(shape, point):
    """The vertex of the shape nearest the point, and the edges that meet there."""
    from OCP.BRep import BRep_Tool
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_VERTEX
    from OCP.TopExp import TopExp
    from mtstudio.kernel.occ_compat import occ_edge, occ_vertex, shape_ancestor_map
    owners = shape_ancestor_map()
    TopExp.MapShapesAndAncestors_s(shape, TopAbs_VERTEX, TopAbs_EDGE, owners)
    best = None
    for index in range(1, owners.Extent() + 1):
        vertex = occ_vertex(owners.FindKey(index))
        at = BRep_Tool.Pnt_s(vertex)
        gap = math.dist((at.X(), at.Y(), at.Z()), point)
        if best is None or gap < best[0]:
            edges = []
            for edge in owners.FindFromIndex(index):
                edge = occ_edge(edge)
                if not BRep_Tool.Degenerated_s(edge) and not any(edge.IsSame(e) for e in edges):
                    edges.append(edge)
            best = (gap, at, edges)
    if best is None:
        raise ValueError('The solid has no corners')
    return best[1], best[2]


def make_setback(s):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Splitter
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeSolid
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.BRepFill import BRepFill_Filling
    from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
    from OCP.BRepGProp import BRepGProp
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeSphere
    from OCP.GProp import GProp_GProps
    from OCP.GeomAbs import GeomAbs_G1
    from OCP.ShapeFix import ShapeFix_Solid
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_SHELL
    from OCP.TopExp import TopExp, TopExp_Explorer
    from OCP.TopoDS import TopoDS
    from mtstudio.kernel import kernel_options
    from mtstudio.kernel.geometry_kernel import _single_solid, build_shape
    from mtstudio.kernel.occ_compat import list_of_shape, occ_edge, occ_face, shape_ancestor_map
    base = build_shape(s['solid'])
    corner, edges = _corner(base, s['at'])
    if len(edges) < 3:
        raise ValueError(f'A setback needs a corner where three or more edges meet; the corner nearest the point has {len(edges)}')
    radius, setback = s['radius'], s['setback']
    fillet = BRepFilletAPI_MakeFillet(base)
    for edge in edges:
        fillet.Add(radius, edge)
    fillet.Build()
    if not fillet.IsDone():
        raise ValueError('Open CASCADE could not fillet the edges at that corner with that radius')
    split = BRepAlgoAPI_Splitter()
    arguments, tools = list_of_shape(), list_of_shape()
    arguments.Append(fillet.Shape())
    tools.Append(BRepPrimAPI_MakeSphere(corner, setback).Shape())
    split.SetArguments(arguments)
    split.SetTools(tools)
    kernel_options.tune(split)
    split.Build()
    if not split.IsDone():
        raise ValueError('The faces round the corner could not be cut at the setback')
    pieces = split.Shape()
    inside, kept = [], []
    explorer = TopExp_Explorer(pieces, TopAbs_FACE)
    while explorer.More():
        face = occ_face(explorer.Current())
        props = GProp_GProps()
        BRepGProp.SurfaceProperties_s(face, props)
        (inside if props.CentreOfMass().Distance(corner) < setback else kept).append(face)
        explorer.Next()
    owners = shape_ancestor_map()
    TopExp.MapShapesAndAncestors_s(pieces, TopAbs_EDGE, TopAbs_FACE, owners)
    filling = BRepFill_Filling(*FILLING)
    rim = 0
    for index in range(1, owners.Extent() + 1):
        faces = list(owners.FindFromIndex(index))
        out = [f for f in faces if any(f.IsSame(k) for k in kept)]
        if out and any(f.IsSame(i) for f in faces for i in inside):
            filling.Add(occ_edge(owners.FindKey(index)), occ_face(out[0]), GeomAbs_G1, True)
            rim += 1
    if not inside or rim < 3:
        raise ValueError('The setback is too small: the sphere of that radius round the corner does not reach past the corner blend '
                         f'(make it larger than the fillet radius, {radius * 1000:g} mm)')
    filling.Build()
    if not filling.IsDone():
        raise ValueError('Open CASCADE could not fill the corner at that setback')
    sewing = kernel_options.sewing(1e-5)
    for face in kept:
        sewing.Add(face)
    sewing.Add(filling.Face())
    sewing.Perform()
    shells = TopExp_Explorer(sewing.SewedShape(), TopAbs_SHELL)
    if not shells.More():
        raise ValueError('The corner patch did not close the solid')
    fix = ShapeFix_Solid(BRepBuilderAPI_MakeSolid(TopoDS.Shell(shells.Current())).Solid())
    fix.Perform()
    solid = _single_solid(fix.Solid(), 'Fillet setback')
    if not BRepCheck_Analyzer(solid).IsValid():
        raise ValueError('The setback corner is not a valid solid: try a setback between 1.5 and 3 times the fillet radius')
    return solid


def op_fillet_setback(raw):
    from mtstudio.kernel.geometry_kernel import _carry, _num, _point, native_solid, spec_of
    picks = raw.get('at') or []
    if not picks:
        raise ValueError('Fillet setback needs a point at the corner (at)')
    radius = _num(raw['radius'], 'radius', positive=True)
    setback = _num(raw['setback'], 'setback', positive=True)
    if setback <= radius:
        raise ValueError(f'The setback ({setback * 1000:g} mm) must be larger than the fillet radius ({radius * 1000:g} mm)')
    spec = {'op': 'p8_setback', 'solid': spec_of(raw['solid']), 'at': list(_point(picks[0], 'at')), 'radius': radius, 'setback': setback}
    return _carry(native_solid(spec), raw['solid'])


def _r(*names):
    return {name: 'inputs.' + name for name in names}


KERNEL_OPS = {
    'extendCurveToSurface': ({'curve': 'Curve', 'surface': 'Surface', 'near': 'List<Point>'}, {'curve': 'Curve', 'extension': 'Length'},
                             _r('curve', 'surface', 'near'), op_extend_curve_to_surface,
                             'Lengthens a curve at one end until it meets a surface (a line along itself, an arc round its circle, a spline smoothly)'),
    'extendCurveToFace': ({'curve': 'Curve', 'solid': 'Solid', 'at': 'List<Point>', 'near': 'List<Point>'}, {'curve': 'Curve', 'extension': 'Length'},
                          _r('curve', 'solid', 'at', 'near'), op_extend_curve_to_face,
                          'Lengthens a curve at one end until it meets the face of a solid picked by a point'),
    'filletSetback': ({'solid': 'Solid', 'at': 'List<Point>', 'radius': 'Length', 'setback': 'Length'}, {'solid': 'Solid'},
                      _r('solid', 'at', 'radius', 'setback'), op_fillet_setback,
                      'Fillets the edges that meet at a corner and sets the corner blend back along each edge (one smooth patch, tangent to its neighbours)'),
}

BUILDERS = {'p8_setback': make_setback}
