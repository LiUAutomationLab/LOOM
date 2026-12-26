"""Surface > Edit: trim, untrim, extend, stitch (to a shell or a closed solid), unstitch, reverse normal, fair, filler (a plate across a hole),
match (one surface's edge pulled onto another's, tangent to it) and conversion to B-splines.

Every result keeps a recipe that names the surface it came from, so the chain rebuilds exactly (geometry_surface_recipes)."""
from __future__ import annotations
from mtstudio.kernel import kernel_options

import math

from mtstudio.kernel.geometry_surface_recipes import (area, distance, edges_of, face_normal, faces, joints, kind, make, nearest, recipe_of, sewn, shape,
                                                      vertex)


def _compound(shapes):
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound
    builder, compound = BRep_Builder(), TopoDS_Compound()
    builder.MakeCompound(compound)
    for item in shapes:
        builder.Add(compound, item)
    return compound


def _joined(found):
    """One face as it is; several sewn back into a shell."""
    if not found:
        raise ValueError('Nothing is left of the surface')
    return found[0] if len(found) == 1 else sewn(found)


# ---------------------------------------------------------------- trim
def _split(target, tool, what):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Splitter
    from mtstudio.kernel.occ_compat import list_of_shape
    splitter = BRepAlgoAPI_Splitter()
    arguments, tools = list_of_shape(), list_of_shape()
    arguments.Append(target)
    tools.Append(tool)
    splitter.SetArguments(arguments)
    splitter.SetTools(tools)
    splitter.Build()
    if not splitter.IsDone():
        raise ValueError(f'The {what} could not be split by the tool')
    return faces(splitter.Shape())


def _kept(pieces, tool, points):
    """The pieces nearest each point, and every piece joined to them by an edge the tool did not make."""
    kept = []
    for point in points:
        near = nearest(pieces, point)
        if not any(near.IsSame(k) for k in kept):
            kept.append(near)
    grew = True
    while grew:
        grew = False
        for piece in pieces:
            if any(piece.IsSame(k) for k in kept):
                continue
            for edge in edges_of(piece):
                if any(edge.IsSame(e) for k in kept for e in edges_of(k)) and distance(edge, tool) > 1e-6:
                    kept.append(piece)
                    grew = True
                    break
    return kept


@kind('trim')
def _trim(r):
    target, tool = shape(r['surface']), shape(r['tool'])
    pieces = _split(target, tool, 'surface')
    if len(pieces) <= len(faces(target)):
        raise ValueError('The tool does not cut the surface: nothing to trim')
    kept = _kept(pieces, tool, [r['keep'], *r.get('more', [])])
    if r.get('mutual'):     # the tool is cut by the surface too, and the two kept sides are sewn into one shell
        cuts = _split(tool, target, 'tool')
        keep = r['mutual'].get('keep')
        if keep is None:      # the tool's biggest piece
            chosen = [max(cuts, key=area)]
        else:
            chosen = _kept(cuts, target, [keep])
        return sewn(kept + chosen)
    return _joined(kept)


@kind('wall')
def _wall(r):
    """Curves pushed both ways along a direction: a cutting wall (sketch curves used as a trim tool, as if projected along it)."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.gp import gp_Trsf, gp_Vec
    from mtstudio.kernel.geometry_surface_recipes import curve_edges
    d, length = r['direction'], r['length']
    made = []
    for curve in r['curves']:
        for edge in curve_edges(curve):
            move = gp_Trsf()
            move.SetTranslation(gp_Vec(*[-c * length for c in d]))
            start = BRepBuilderAPI_Transform(edge, move, True).Shape()
            prism = BRepPrimAPI_MakePrism(start, gp_Vec(*[2 * c * length for c in d]))
            prism.Build()
            made += faces(prism.Shape())
    if not made:
        raise ValueError('The curves made no cutting wall')
    return _joined(made) if len(made) > 1 else made[0]


def _plane_square(plane, centre, size):
    """A square of the plane, `size` across, about the point of the plane nearest `centre`."""
    from mtstudio.kernel.sketch import plane_basis
    origin = [float(c) for c in plane.get('origin') or [0.0, 0.0, 0.0]]
    u, v, n = plane_basis(plane['normal'])
    lift = sum((centre[i] - origin[i]) * n[i] for i in range(3))
    middle = [centre[i] - lift * n[i] for i in range(3)]
    corner = lambda a, b: [middle[i] + a * size * u[i] + b * size * v[i] for i in range(3)]
    return {'kind': 'polygon', 'points': [corner(-1, -1), corner(1, -1), corner(1, 1), corner(-1, 1)]}


def _box(recipe):
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from mtstudio.kernel.occ_compat import bbox_limits
    box = Bnd_Box()
    BRepBndLib.Add_s(shape(recipe), box)
    x0, y0, z0, x1, y1, z1 = bbox_limits(box)
    return [(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2], math.dist((x0, y0, z0), (x1, y1, z1))


def op_trim_surface(raw):
    """The tool is a surface, a plane (a square of it bigger than the surface) or curves pushed along a direction (the plane's normal,
    else the surface's normal at keep): sketch curves trim as if projected. extendTool grows the tool's edges first; more keeps the
    pieces near more points; mutual also trims the tool by the surface (keeping the piece at toolKeep, else its biggest) and sews both."""
    from mtstudio.kernel.geometry_kernel import _num, _point
    from mtstudio.kernel.geometry_surface_recipes import curve_recipe
    target = recipe_of(raw['surface'], 'Trim')
    keep = list(_point(raw['keep'], 'keep'))
    plane = raw.get('plane') if isinstance(raw.get('plane'), dict) else None
    curves = [c for c in (raw.get('curves') or []) if c]
    if isinstance(raw.get('tool'), dict):
        tool = recipe_of(raw['tool'], 'Trim (tool)')
    elif curves:
        centre, size = _box(target)
        if plane:
            from mtstudio.kernel.sketch import plane_basis
            direction = list(plane_basis(plane['normal'])[2])
        else:
            direction = face_normal(nearest(faces(shape(target)), keep), keep)
        tool = {'kind': 'wall', 'curves': [curve_recipe(c, 'curves') for c in curves], 'direction': direction, 'length': 2 * size + 1e-3}
    elif plane:
        centre, size = _box(target)
        tool = _plane_square(plane, centre, size + 1e-3)
    else:
        raise ValueError('Trim needs a tool: a surface, a plane, or curves with a plane to push them along')
    grow = _num(raw.get('extendTool') or 0.0, 'extendTool')
    if grow > 0:
        tool = {'kind': 'extend', 'surface': tool, 'length': grow}
    recipe = {'kind': 'trim', 'surface': target, 'tool': tool, 'keep': keep}
    more = [list(_point(p, 'more')) for p in (raw.get('more') or [])]
    if more:
        recipe['more'] = more
    if raw.get('mutual'):
        recipe['mutual'] = {'keep': list(_point(raw['toolKeep'], 'toolKeep')) if isinstance(raw.get('toolKeep'), dict) else None}
    return {'surface': make(recipe, 'trimmed surface')}


# ---------------------------------------------------------------- untrim
def _natural_face(face, margin=0.0):
    """The face of a face's whole underlying surface: its own bounds for a bounded surface (a B-spline, a Bezier), the box of the trimmed
    face's parameters for an unbounded one (a plane, a cylinder), so holes and trimmed corners are gone."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.BRepTools import BRepTools
    surface = BRep_Tool.Surface_s(face)
    u0, u1, v0, v1 = surface.Bounds()
    if any(math.isinf(x) or abs(x) > 1e50 for x in (u0, u1, v0, v1)) or margin:
        a0, a1, b0, b1 = BRepTools.UVBounds_s(face)
        u0, u1 = (a0, a1) if math.isinf(u0) or abs(u0) > 1e50 or abs(u1) > 1e50 else (u0, u1)
        v0, v1 = (b0, b1) if math.isinf(v0) or abs(v0) > 1e50 or abs(v1) > 1e50 else (v0, v1)
    maker = BRepBuilderAPI_MakeFace(surface, u0, u1, v0, v1, 1e-7)
    if not maker.IsDone():
        raise ValueError('The underlying surface could not be made into a face')
    made = maker.Face()
    from OCP.TopAbs import TopAbs_REVERSED
    return made.Reversed() if face.Orientation() == TopAbs_REVERSED else made


def _wires(face):
    from OCP.BRepTools import BRepTools
    from OCP.TopAbs import TopAbs_WIRE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_wire
    outer = BRepTools.OuterWire_s(face)
    inner, explorer = [], TopExp_Explorer(face, TopAbs_WIRE)
    while explorer.More():
        wire = occ_wire(explorer.Current())
        if not wire.IsSame(outer):
            inner.append(wire)
        explorer.Next()
    return outer, inner


def _refilled(face, fill, near):
    """A face with some of its boundary given back: 'holes' keeps the outer boundary and fills the holes (only those nearest `near` when
    points are given); 'outer' takes the outer boundary away (the whole underlying surface) and keeps the holes."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.TopAbs import TopAbs_REVERSED
    outer, inner = _wires(face)
    if near:
        filled = {id(nearest(inner, p)) for p in near} if inner else set()
        kept = [w for w in inner if id(w) not in filled]
    else:
        kept = []
    if fill == 'outer':
        base = _natural_face(face)
        maker = BRepBuilderAPI_MakeFace(BRep_Tool.Surface_s(base), _wires(base)[0])
        kept = inner
    else:
        maker = BRepBuilderAPI_MakeFace(BRep_Tool.Surface_s(face), outer)
    for wire in kept:
        maker.Add(wire)
    if not maker.IsDone():
        raise ValueError('The face could not be rebuilt with those boundaries')
    made = maker.Face()
    from OCP.ShapeFix import ShapeFix_Face
    fix = ShapeFix_Face(made)
    fix.Perform()
    made = fix.Face()
    return made.Reversed() if face.Orientation() == TopAbs_REVERSED else made


UNTRIM_FILLS = ('everything', 'holes', 'outer')


@kind('untrim')
def _untrim(r):
    fill = r.get('fill', 'everything')
    if fill == 'everything':
        return _joined([_natural_face(f) for f in faces(shape(r['surface']))])
    return _joined([_refilled(f, fill, r.get('near') or []) for f in faces(shape(r['surface']))])


def op_untrim_surface(raw):
    """fill everything: the whole underlying surface (as before); holes: the holes filled, the outer boundary kept (only the holes nearest
    the points at, when given); outer: the outer boundary taken away, the holes kept."""
    from mtstudio.kernel.geometry_kernel import _point
    recipe = {'kind': 'untrim', 'surface': recipe_of(raw['surface'], 'Untrim')}
    fill = str(raw.get('fill') or 'everything').strip().lower()
    if fill not in UNTRIM_FILLS:
        raise ValueError('fill is everything, holes or outer')
    if fill != 'everything':
        recipe['fill'] = fill
        near = [list(_point(p, 'at')) for p in raw.get('at') or []]
        if near:
            recipe['near'] = near
    return {'surface': make(recipe, 'untrimmed surface')}


# ---------------------------------------------------------------- extend
SIDES = ('u0', 'u1', 'v0', 'v1')


def _bspline_surface(face):
    """The B-spline of a face's surface, cut to the face's parameter box."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepTools import BRepTools
    from OCP.Geom import Geom_RectangularTrimmedSurface
    from OCP.GeomConvert import GeomConvert
    u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
    surface = BRep_Tool.Surface_s(face)
    return GeomConvert.SurfaceToBSplineSurface_s(Geom_RectangularTrimmedSurface(surface, u0, u1, v0, v1))


def nearest_side(bspline, point):
    """Which boundary of a surface's parameter box (u0, u1, v0, v1) lies nearest a point."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
    u0, u1, v0, v1 = bspline.Bounds()
    isos = {'u0': bspline.UIso(u0), 'u1': bspline.UIso(u1), 'v0': bspline.VIso(v0), 'v1': bspline.VIso(v1)}
    target = vertex(point)
    return min(isos, key=lambda side: distance(BRepBuilderAPI_MakeEdge(isos[side]).Edge(), target))


@kind('extend')
def _extend(r):
    """The face grown past the chosen boundary (or all four) by `length` along the surface (BRepLib.ExtendFace: GeomLib.ExtendSurfByLength for a
    B-spline, a longer parameter range for a plane or a cylinder). A trimmed face is taken out to its parameter box first."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.BRepLib import BRepLib
    from OCP.TopAbs import TopAbs_REVERSED
    from OCP.TopoDS import TopoDS_Face
    found = faces(shape(r['surface']))
    if r.get('near') is not None:
        face = nearest(found, r['near'])
    elif len(found) == 1:
        face = found[0]
    else:
        raise ValueError('Extend works on one face at a time: give a point near the edge to extend')
    bspline = _bspline_surface(face)
    sides = [nearest_side(bspline, p) for p in [r['near'], *r.get('more', [])]] if r.get('near') is not None else list(SIDES)
    base = BRepBuilderAPI_MakeFace(bspline, 1e-7).Face()
    made = TopoDS_Face()
    BRepLib.ExtendFace_s(base, r['length'], 'u0' in sides, 'u1' in sides, 'v0' in sides, 'v1' in sides, made)
    if made.IsNull():
        raise ValueError('The surface could not be extended')
    made = made.Reversed() if face.Orientation() == TopAbs_REVERSED else made
    rest = [f for f in found if not f.IsSame(face)]
    return _joined([made, *rest]) if rest else made


def op_extend_surface(raw):
    from mtstudio.kernel.geometry_kernel import _num, _point
    recipe = {'kind': 'extend', 'surface': recipe_of(raw['surface'], 'Extend'), 'length': _num(raw['length'], 'length', positive=True)}
    near = raw.get('near')
    if near:   # an empty list, or no point, extends every side
        recipe['near'] = list(_point(near[0] if isinstance(near, list) else near, 'near'))
        if isinstance(near, list) and len(near) > 1:      # more points: the edges nearest each of them, all of the face the first is on
            recipe['more'] = [list(_point(p, 'near')) for p in near[1:]]
    return {'surface': make(recipe, 'extended surface')}


# ---------------------------------------------------------------- stitch / sew / unstitch
@kind('sew')
def _sew(r):
    sewed = sewn([shape(s) for s in r['surfaces']], r.get('tolerance'))
    if not faces(sewed):
        raise ValueError('Nothing to sew')
    return sewed


def op_sew_surfaces(raw):
    from mtstudio.kernel.geometry_kernel import _num
    surfaces = raw.get('surfaces') or []
    if len(surfaces) < 2:
        raise ValueError('Sew needs at least two surfaces')
    tolerance = _num(raw.get('tolerance') or kernel_options.SEWING, 'tolerance', positive=True)
    recipe = {'kind': 'sew', 'surfaces': [recipe_of(s, 'Sew') for s in surfaces], 'tolerance': tolerance}
    made = make(recipe, 'sewn surface')
    said = _left_apart(shape(recipe), tolerance)
    if said:
        made = {**made, 'warnings': [*(made.get('warnings') or []), said]}
    return {'surface': made}


def _left_apart(sewed, tolerance):
    """What to say when the surfaces came out of Sew as loose pieces ('' when they are one): the skin looks joined and nothing that needs one skin works on it."""
    from OCP.BRep import BRep_Builder
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.TopAbs import TopAbs_COMPOUND
    from OCP.TopoDS import TopoDS_Compound, TopoDS_Iterator
    from mtstudio.kernel.geometry_surface_quality import unique_edges
    from mtstudio.kernel.geometry_wall import _away
    pieces, walk = [], TopoDS_Iterator(sewed) if sewed.ShapeType() == TopAbs_COMPOUND else None
    while walk is not None and walk.More():
        pieces.append(walk.Value())
        walk.Next()
    if len(pieces) < 2:
        return ''
    near = None
    for index, piece in enumerate(pieces[:12]):      # the edge that lies closest to the other pieces along all of its length
        others, builder = TopoDS_Compound(), BRep_Builder()
        builder.MakeCompound(others)
        for other in (p for k, p in enumerate(pieces) if k != index):
            for face in faces(other):
                builder.Add(others, face)
        for edge in unique_edges(piece)[:60]:
            curve = BRepAdaptor_Curve(edge)
            a, b = curve.FirstParameter(), curve.LastParameter()
            gap = max(_away(curve.Value(a + (b - a) * k / 8).Coord(), others) for k in range(9))
            near = gap if near is None else min(near, gap)
    said = f'The surfaces did not join: they are {len(pieces)} loose pieces that only look like one skin.'
    if near is not None and near < 1e-3:
        return said + f' Two of their edges are up to {near * 1000:.3g} mm apart (tolerance {tolerance * 1000:.3g} mm): build both surfaces from the same curve, or widen the tolerance to {near * 1200:.2g} mm.'
    return said + ' No edge of one runs along another: check that they meet edge to edge.'


def _sewn_shells(shapes, tolerance):
    from OCP.TopAbs import TopAbs_SHELL
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import _cast
    sewed = sewn(shapes, tolerance)
    explorer = TopExp_Explorer(sewed, TopAbs_SHELL)
    shells = []
    while explorer.More():
        shells.append(_cast('Shell', explorer.Current()))
        explorer.Next()
    if not shells:
        raise ValueError(f'The surfaces leave {_free_edges(sewed)} open edge(s): they do not close a volume (widen the tolerance if the gaps are tiny)')
    return shells


def _shell_solid(shell):
    from OCP.BRep import BRep_Tool
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeSolid
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.ShapeFix import ShapeFix_Solid
    if not BRep_Tool.IsClosed_s(shell):
        free = _free_edges(shell)
        raise ValueError(f'The surfaces leave {free} open edge(s): they do not close a volume (widen the tolerance if the gaps are tiny)')
    maker = BRepBuilderAPI_MakeSolid(shell)
    fixer = ShapeFix_Solid(maker.Solid())
    fixer.Perform()
    solid = fixer.Solid()
    if not BRepCheck_Analyzer(solid).IsValid():
        from mtstudio.kernel.geometry_heal import heal_shape
        solid = heal_shape(solid)[0]
    return solid


def stitched_solids(shapes, tolerance):
    """Surfaces that close several volumes (an assembly written as IGES faces), each closed piece made a solid; one open piece refuses them all."""
    return [_shell_solid(shell) for shell in _sewn_shells(shapes, tolerance)]


def stitched_solid(shapes, tolerance):
    """Surfaces that close a volume, sewn into a shell and made a solid that faces outwards (BRepBuilderAPI_Sewing + MakeSolid)."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeSolid
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.ShapeFix import ShapeFix_Solid
    from OCP.BRep import BRep_Tool
    from mtstudio.kernel.geometry_kernel import _single_solid
    shells = _sewn_shells(shapes, tolerance)
    if len(shells) != 1:
        raise ValueError(f'The surfaces sew into {len(shells)} separate pieces: they must meet edge to edge around one closed volume')
    shell = shells[0]
    if not BRep_Tool.IsClosed_s(shell):
        free = _free_edges(shell)
        raise ValueError(f'The surfaces leave {free} open edge(s): they do not close a volume (widen the tolerance if the gaps are tiny)')
    maker = BRepBuilderAPI_MakeSolid(shell)
    fixer = ShapeFix_Solid(maker.Solid())
    fixer.Perform()
    solid = fixer.Solid()
    if not BRepCheck_Analyzer(solid).IsValid():
        from mtstudio.kernel.geometry_heal import heal_shape
        solid = heal_shape(solid)[0]
    return _single_solid(solid, 'Stitch')


def _free_edges(shell):
    from OCP.ShapeAnalysis import ShapeAnalysis_FreeBounds
    bounds = ShapeAnalysis_FreeBounds(shell, 1e-6, False, False)
    return len(edges_of(bounds.GetClosedWires())) + len(edges_of(bounds.GetOpenWires()))


def make_stitch(s):
    return stitched_solid([shape(r) for r in s['surfaces']], s.get('tolerance', kernel_options.SEWING))


def op_stitch_surfaces(raw):
    from mtstudio.kernel.geometry_kernel import _num, native_solid
    surfaces = raw.get('surfaces') or []
    if not surfaces:
        raise ValueError('Stitch needs the surfaces that close the volume')
    tolerance = _num(raw.get('tolerance') or kernel_options.SEWING, 'tolerance', positive=True)
    return native_solid({'op': 'p2_stitch', 'surfaces': [recipe_of(s, 'Stitch') for s in surfaces], 'tolerance': tolerance})


@kind('face')
def _face(r):
    """One face of a solid (by its build spec) or of a surface (by its recipe), counted as TopExp_Explorer meets them."""
    from mtstudio.kernel.geometry_kernel import build_shape
    source = build_shape(r['solid']) if 'solid' in r else shape(r['surface'])
    found = _unique_faces(source)
    if not 0 <= r['index'] < len(found):
        raise ValueError(f"There is no face {r['index']}: the shape has {len(found)}")
    return found[r['index']]


def _unique_faces(source):
    unique = []
    for face in faces(source):
        if not any(face.IsSame(f) for f in unique):
            unique.append(face)
    return unique


UNSTITCH_LIMIT = 200


def op_unstitch(raw):
    """Every face of a solid or a surface as its own surface (the skin of a solid taken apart), and how many there are."""
    from mtstudio.kernel.geometry_kernel import build_shape, spec_of
    source = raw.get('solid')
    if isinstance(source, dict) and (source.get('build') or source.get('representation') in ('sphere', 'flat-capped cylinder')):
        origin = {'solid': spec_of(source)}
        count = len(_unique_faces(build_shape(origin['solid'])))
    else:
        origin = {'surface': recipe_of(raw.get('surface') or source, 'Unstitch')}
        count = len(_unique_faces(shape(origin['surface'])))
    if count > UNSTITCH_LIMIT:
        raise ValueError(f'The shape has {count} faces: Unstitch makes at most {UNSTITCH_LIMIT}')
    picks = [p for p in raw.get('at') or []]
    if picks:      # only the faces nearest the points come apart; the rest stays sewn together, as the last surface
        from mtstudio.kernel.geometry_kernel import _point
        everything = _unique_faces(build_shape(origin['solid']) if 'solid' in origin else shape(origin['surface']))
        chosen = []
        for p in picks:
            face = nearest(everything, list(_point(p, 'at')))
            index = next(i for i, f in enumerate(everything) if f.IsSame(face))
            if index not in chosen:
                chosen.append(index)
        surfaces = [make({'kind': 'face', **origin, 'index': i}, 'face of a shape') for i in chosen]
        if len(chosen) < count:
            surfaces.append(make({'kind': 'faces_except', **origin, 'indices': chosen}, 'faces of a shape'))
        return {'first': surfaces[0], 'surfaces': surfaces, 'count': len(surfaces)}
    surfaces = [make({'kind': 'face', **origin, 'index': i}, 'face of a shape') for i in range(count)]
    return {'first': surfaces[0], 'surfaces': surfaces, 'count': count}


@kind('faces_except')
def _faces_except(r):
    """The faces of a solid or surface other than the listed ones, sewn together."""
    from mtstudio.kernel.geometry_kernel import build_shape
    source = build_shape(r['solid']) if 'solid' in r else shape(r['surface'])
    rest = [f for i, f in enumerate(_unique_faces(source)) if i not in r['indices']]
    return _joined(rest)


# ---------------------------------------------------------------- reverse
@kind('reverse')
def _reverse(r):
    if not r.get('near'):
        return shape(r['surface']).Reversed()
    found = _unique_faces(shape(r['surface']))
    turned = [nearest(found, p) for p in r['near']]
    out = [f.Reversed() if any(f.IsSame(t) for t in turned) else f for f in found]
    return _compound(out) if len(out) > 1 else out[0]


def op_reverse_normal(raw):
    """The surface facing the other way; with points at, only the faces nearest them are turned."""
    from mtstudio.kernel.geometry_kernel import _point
    recipe = {'kind': 'reverse', 'surface': recipe_of(raw['surface'], 'Reverse normal')}
    near = [list(_point(p, 'at')) for p in raw.get('at') or []]
    if near:
        recipe['near'] = near
    return {'surface': make(recipe, 'reversed surface')}


# ---------------------------------------------------------------- convert to B-spline
@kind('nurbs')
def _nurbs(r):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_NurbsConvert
    converter = BRepBuilderAPI_NurbsConvert(shape(r['surface']), True)
    return converter.Shape()


def op_convert_to_nurbs(raw):
    return {'surface': make({'kind': 'nurbs', 'surface': recipe_of(raw['surface'], 'Convert to B-spline')}, 'B-spline surface')}


# ---------------------------------------------------------------- fair
def _inside_points(face, count):
    """Points of a face on a count x count grid of its parameter box, only those inside its boundary."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepClass import BRepClass_FaceClassifier
    from OCP.BRepTools import BRepTools
    from OCP.TopAbs import TopAbs_IN
    from OCP.gp import gp_Pnt2d
    surface = BRep_Tool.Surface_s(face)
    u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
    picks = []
    for i in range(1, count + 1):
        for j in range(1, count + 1):
            u, v = u0 + (u1 - u0) * i / (count + 1), v0 + (v1 - v0) * j / (count + 1)
            if BRepClass_FaceClassifier(face, gp_Pnt2d(u, v), 1e-7).State() == TopAbs_IN:
                p = surface.Value(u, v)
                picks.append([p.X(), p.Y(), p.Z()])
    return picks


@kind('fair')
def _fair(r):
    """The surface rebuilt as the smoothest plate that keeps its boundary and passes through a few of its own points: the fewer points (the
    higher the smoothness), the less it can ripple. Smoothness 1 keeps only the boundary (the minimal-bending surface across it); smaller
    values hold more of the original shape (up to a 9 x 9 grid of its points)."""
    found = faces(shape(r['surface']))
    if r.get('near'):      # only the faces nearest the points are faired; the others stay as they are, and all are sewn again
        chosen = [nearest(found, p) for p in r['near']]
        out = [_faired(f, r) if any(f.IsSame(c) for c in chosen) else f for f in found]
        return _joined(out)
    if len(found) != 1:
        raise ValueError('Fair works on a surface of one face (or give points at to fair some faces of it)')
    return _faired(found[0], r)


def _faired(face, r):
    from OCP.BRepFill import BRepFill_Filling
    from OCP.GeomAbs import GeomAbs_C0
    from OCP.TopAbs import TopAbs_REVERSED
    from OCP.gp import gp_Pnt
    count = int(round((1.0 - r['smoothness']) * 9))
    filling = BRepFill_Filling()
    if r.get('iterations') or r.get('tolerance'):      # how many solver passes, and how close the plate must keep to its boundary
        filling.SetResolParam(3, 15, int(r.get('iterations') or 2), False)
        filling.SetConstrParam(1e-5, float(r.get('tolerance') or 1e-4), 0.01, 0.1)
    for edge in edges_of(face):
        filling.Add(edge, GeomAbs_C0, True)
    for point in _inside_points(face, count) if count else []:
        filling.Add(gp_Pnt(*point))
    filling.Build()
    if not filling.IsDone():
        raise ValueError('The surface could not be faired')
    made = filling.Face()
    return made.Reversed() if face.Orientation() == TopAbs_REVERSED else made


def op_fair_surface(raw):
    from mtstudio.kernel.geometry_kernel import _num
    smoothness = _num(raw.get('smoothness', 0.5), 'smoothness', positive=True)
    if smoothness > 1:
        raise ValueError('smoothness runs from just above 0 (stay close) to 1 (as smooth as possible)')
    recipe = {'kind': 'fair', 'surface': recipe_of(raw['surface'], 'Fair'), 'smoothness': smoothness}
    from mtstudio.kernel.geometry_kernel import _point
    near = [list(_point(p, 'at')) for p in raw.get('at') or []]
    if near:
        recipe['near'] = near
    iterations = raw.get('iterations') or 0
    if iterations:
        if type(iterations) is not int or not 1 <= iterations <= 20:
            raise ValueError('iterations is a whole number from 1 to 20')
        recipe['iterations'] = iterations
    tolerance = _num(raw.get('tolerance') or 0.0, 'tolerance', nonnegative=True)
    if tolerance:
        recipe['tolerance'] = tolerance
    return {'surface': make(recipe, 'faired surface')}


# ---------------------------------------------------------------- filler (GeomPlate)
def free_loops(source):
    """The closed free boundaries of a surface (its outline and the rims of its holes), as wires."""
    from OCP.ShapeAnalysis import ShapeAnalysis_FreeBounds
    from OCP.TopAbs import TopAbs_WIRE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_wire
    bounds = ShapeAnalysis_FreeBounds(source, 1e-6, False, False)
    found, explorer = [], TopExp_Explorer(bounds.GetClosedWires(), TopAbs_WIRE)
    while explorer.More():
        found.append(occ_wire(explorer.Current()))
        explorer.Next()
    return found


def _owner(edge, source):
    """The face of `source` that an edge bounds."""
    for face in faces(source):
        if any(edge.IsSame(e) for e in edges_of(face)):
            return face
    return None


def plate_face(constraints, points=(), degree=3, samples=15, iterations=2, tolerance=1e-5):
    """A plate surface (GeomPlate_BuildPlateSurface) through curve constraints [(edge, face or None, order)] and point constraints, approximated
    as a B-spline (GeomPlate_MakeApprox) and bounded by the constraint edges."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.BRepFill import BRepFill_CurveConstraint
    from OCP.Adaptor3d import Adaptor3d_CurveOnSurface
    from OCP.Geom2dAdaptor import Geom2dAdaptor_Curve
    from OCP.BRep import BRep_Tool
    from OCP.GeomAbs import GeomAbs_C1
    from OCP.GeomPlate import GeomPlate_BuildPlateSurface, GeomPlate_MakeApprox, GeomPlate_PointConstraint
    from OCP.ShapeFix import ShapeFix_Face
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_surface_recipes import wire_of
    plate = GeomPlate_BuildPlateSurface(degree, samples, iterations)
    for edge, face, order in constraints:
        if face is not None and order > 0:
            curve2d = BRep_Tool.CurveOnSurface_s(edge, face, 0.0, 0.0)
            first, last = BRep_Tool.Range_s(edge, face)
            on_surface = Adaptor3d_CurveOnSurface(Geom2dAdaptor_Curve(curve2d, first, last), BRepAdaptor_Surface(face))
            constraint = BRepFill_CurveConstraint(on_surface, order, 10, 1e-4, 1e-2, 0.1)
        else:
            constraint = BRepFill_CurveConstraint(BRepAdaptor_Curve(edge), 0, 10, 1e-4)
        plate.Add(constraint)
    for p in points:
        plate.Add(GeomPlate_PointConstraint(gp_Pnt(*p), 0))
    plate.Perform()
    if not plate.IsDone():
        raise ValueError('The plate surface could not be computed through those constraints')
    approx = GeomPlate_MakeApprox(plate.Surface(), tolerance, 16, 8, tolerance * 10, 0, GeomAbs_C1)
    maker = BRepBuilderAPI_MakeFace(approx.Surface(), wire_of([edge for edge, _, _ in constraints]), True)
    if not maker.IsDone():
        raise ValueError('The plate could not be bounded by the constraint edges')
    fixer = ShapeFix_Face(maker.Face())
    fixer.Perform()
    return fixer.Face()


@kind('filler')
def _filler(r):
    constraints = _filler_joints(r)
    plate = lambda: plate_face(constraints, r.get('through') or [])
    if not constraints[0][2]:
        return plate()
    from mtstudio.kernel.geometry_surface_hermite import fair_patch
    from mtstudio.kernel.geometry_surface_joints import best
    seed = lambda: plate_face([(edge, None, 0) for edge, _, _ in constraints], r.get('through') or [])
    return best([plate, *(lambda corner=corner: fair_patch(seed(), constraints, r.get('through') or [], corner) for corner in (0.0, 0.04))], constraints)


@joints('filler', 'filler surface')
def _filler_joints(r):
    source = shape(r['surface'])
    loops = free_loops(source)
    if not loops:
        raise ValueError('The surface has no open boundary to fill')
    loop = nearest(loops, r['near'])
    order = {'C0': 0, 'G1': 1, 'G2': 2}[r.get('continuity', 'G1')]
    from mtstudio.kernel.geometry_surface_create import as_support
    return [(*as_support(edge, _owner(edge, source)), order) if order else (edge, None, 0) for edge in _ordered_edges(loop)]


def _ordered_edges(wire):
    from OCP.BRepTools import BRepTools_WireExplorer
    from mtstudio.kernel.occ_compat import occ_edge
    found, explorer = [], BRepTools_WireExplorer(wire)
    while explorer.More():
        found.append(occ_edge(explorer.Current()))
        explorer.Next()
    return found


def op_surface_filler(raw):
    from mtstudio.kernel.geometry_kernel import _point
    continuity = str(raw.get('continuity') or 'G1').strip().upper()
    if continuity not in ('C0', 'G1', 'G2'):
        raise ValueError('continuity must be C0, G1 or G2')
    recipe = {'kind': 'filler', 'surface': recipe_of(raw['surface'], 'Surface filler'), 'near': list(_point(raw['near'], 'near')), 'continuity': continuity}
    through = [list(_point(p, 'through')) for p in raw.get('through') or []]
    if through:
        recipe['through'] = through
    return {'surface': make(recipe, 'filler surface')}


# ---------------------------------------------------------------- match
@kind('match')
def _match(r):
    from mtstudio.kernel.geometry_surface_create import as_support, picked_edge
    from mtstudio.kernel.geometry_surface_joints import best
    own, own_face = picked_edge(shape(r['surface']), r['near'])
    order, targets = int(r.get('continuity', 'G1')[1]), [as_support(*picked_edge(shape(r['target']), r['near']))]
    return best(match_ways(own_face, own, targets, order, lambda: _filled_match(r)), [(edge, face, order) for edge, face in targets])


def match_ways(own_face, own, targets, order, filled):
    """The exact strip, then one fitted patch, then (for G1) Open CASCADE's filling, which was 3 to 5 degrees off near the ends and refuses G2 (2026-12-17)."""
    from mtstudio.kernel.geometry_surface_hermite import match_patch, match_quad
    return [lambda: match_quad(own_face, own, targets, order), lambda: match_patch(filled(), targets, order)] + ([filled] if order == 1 else [])


@joints('match', 'matched surface')
def _match_joints(r):
    from mtstudio.kernel.geometry_surface_create import as_support, picked_edge
    edge, face = as_support(*picked_edge(shape(r['target']), r['near']))
    return [(edge, face, int(r.get('continuity', 'G1')[1]))]


def _filled_match(r):
    """The surface rebuilt so its edge nearest `near` lies on the target's edge nearest it, tangent (G1) or curvature-continuous (G2) to the
    target there. The opposite edges keep their place; the two side edges are bent to reach the new ends; points of the old surface hold its
    shape inside."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
    from OCP.BRepFill import BRepFill_Filling
    from OCP.GeomAbs import GeomAbs_C0, GeomAbs_G1
    from OCP.gp import gp_Pnt, gp_Vec
    from mtstudio.kernel.geometry_surface_create import _edge_ends, picked_edge
    from mtstudio.kernel.geometry_surface_recipes import face_normal
    source, target = shape(r['surface']), shape(r['target'])
    from mtstudio.kernel.geometry_surface_create import as_support
    own, own_face = picked_edge(source, r['near'])
    theirs, their_face = as_support(*picked_edge(target, r['near']))
    a0, a1 = _edge_ends(own)
    b0, b1 = _edge_ends(theirs)
    if math.dist(a0, b1) + math.dist(a1, b0) < math.dist(a0, b0) + math.dist(a1, b1):
        b0, b1 = b1, b0
    shift = {tuple(a0): [q - p for p, q in zip(a0, b0)], tuple(a1): [q - p for p, q in zip(a1, b1)]}
    filling = BRepFill_Filling()
    filling.Add(theirs, their_face, GeomAbs_G1, True)
    for edge in edges_of(own_face):
        if edge.IsSame(own):
            continue
        start, end = _edge_ends(edge)
        moves = [shift.get(tuple(p)) for p in (start, end)]
        if not any(moves):                # an edge away from the matched one keeps its place
            filling.Add(edge, GeomAbs_C0, True)
            continue
        curve = BRepAdaptor_Curve(edge)   # a side edge: bent so its end reaches the target, the more the nearer that end
        rows = []
        for i in range(17):
            t = i / 16
            p = curve.Value(curve.FirstParameter() + (curve.LastParameter() - curve.FirstParameter()) * t)
            weight_start, weight_end = (1 - t) ** 2, t ** 2
            move = [(moves[0][k] if moves[0] else 0.0) * weight_start + (moves[1][k] if moves[1] else 0.0) * weight_end for k in range(3)]
            rows.append([p.X() + move[0], p.Y() + move[1], p.Z() + move[2]])
        ends = []                         # its tangent at the matched end turned into the target's tangent plane, so the corner can be tangent too
        for index, (param, moved) in enumerate(((curve.FirstParameter(), moves[0]), (curve.LastParameter(), moves[1]))):
            p, d = gp_Pnt(), gp_Vec()
            curve.D1(param, p, d)
            if moved:
                n = face_normal(their_face, rows[0 if index == 0 else -1])
                along = d.X() * n[0] + d.Y() * n[1] + d.Z() * n[2]
                d = gp_Vec(d.X() - along * n[0], d.Y() - along * n[1], d.Z() - along * n[2])
            ends.append(d)
        filling.Add(_tangent_spline(rows, *ends), GeomAbs_C0, True)
    for point in _interior_points(own_face, own):
        filling.Add(gp_Pnt(*point))
    filling.Build()
    if not filling.IsDone():
        raise ValueError('The surface could not be matched to that edge: the edges may be too far apart or cross')
    return filling.Face()


def _tangent_spline(rows, start, end):
    """An edge through points that leaves and arrives along the given tangents."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
    from OCP.GeomAPI import GeomAPI_Interpolate
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.occ_compat import harray1_pnt
    array = harray1_pnt(1, len(rows))
    for number, row in enumerate(rows, start=1):
        array.SetValue(number, gp_Pnt(*row))
    interpolation = GeomAPI_Interpolate(array, False, 1e-9)
    interpolation.Load(start, end, True)
    interpolation.Perform()
    if not interpolation.IsDone():
        raise ValueError('A side edge could not be bent to meet the target')
    return BRepBuilderAPI_MakeEdge(interpolation.Curve()).Edge()


def _interior_points(face, edge, count=5):
    """Points of a face away from one of its edges (the half of the face furthest from it), to hold its shape while the edge moves."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepTools import BRepTools
    surface = BRep_Tool.Surface_s(face)
    u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
    picks = []
    for i in range(1, count):
        for j in range(1, count):
            p = surface.Value(u0 + (u1 - u0) * i / count, v0 + (v1 - v0) * j / count)
            picks.append([p.X(), p.Y(), p.Z()])
    span = max(distance(vertex(p), edge) for p in picks)
    return [p for p in picks if distance(vertex(p), edge) > 0.5 * span]


def op_match_surface(raw):
    from mtstudio.kernel.geometry_kernel import _point
    continuity = str(raw.get('continuity') or 'G1').strip().upper()
    if continuity not in ('G1', 'G2', 'G3'):
        raise ValueError('Choose G1, G2 or G3 for the matched edge.')
    recipe = {'kind': 'match', 'surface': recipe_of(raw['surface'], 'Match'), 'target': recipe_of(raw['target'], 'Match (target)'),
              'near': list(_point(raw['near'], 'near')), 'continuity': continuity}
    return {'surface': make(recipe, 'matched surface')}
