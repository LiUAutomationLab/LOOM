"""Surface Fillet (work package P16): a rolling-ball fillet between a face of one body and a face of another, separate body that meets or
crosses it.

How it is built (Open CASCADE, measured on planes at 90 and 60 degrees, a plane through a cylinder, and a box through a box):

Surfaces (SurfaceFillet). The two bodies are split against each other with the general fuse (BOPAlgo_Builder), so both carry the
intersection curve as shared edges. The point on A picks the piece of A's face on the side the ball rolls on, and likewise for B. Each body
is then trimmed back: only the pieces of it still joined to the picked piece across edges that are not on the intersection are kept (the
far side of the crossing is dropped). The kept pieces are sewn into one shell and BRepFilletAPI_MakeFillet rolls the ball along the edges
the two picked pieces share (it follows tangent chains on its own). The ball always sits in the wedge between the two picked pieces.

    trim both   A and B trimmed back to the fillet and sewn to it: one shell
    trim first  A trimmed back and sewn to the fillet; B is left as it is (it is not part of the result)
    trim none   the fillet strip alone; A and B are left as they are

A solid given to SurfaceFillet takes part by its skin, like a sheet.

Solids (SurfaceFilletSolids). The solids are fused; the fillet rolls along the edges the face of A and the face of B share in the fused
solid (always a concave corner, so it adds material). trim both: the fused solid with the fillet; first: A with the fillet's material
added; none: the fillet's material on its own. The fillet faces are a Surface output in either class.
"""
from __future__ import annotations

import json
import math
from functools import lru_cache

from mtstudio.kernel.geometry_surface_recipes import faces, kind, make, nearest, recipe_of, sewn, shape

TRIMS = ('both', 'first', 'none')
TOUCH = 1e-5          # a point closer than this to a face lies on it


# ---------------------------------------------------------------- small helpers
def _distance(shape_a, point):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.gp import gp_Pnt
    measure = BRepExtrema_DistShapeShape(shape_a, BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex())
    return measure.Value() if measure.IsDone() else math.inf


def _gap(shape_a, shape_b):
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    measure = BRepExtrema_DistShapeShape(shape_a, shape_b)
    return measure.Value() if measure.IsDone() else math.inf


def _unique(found):
    out = []
    for item in found:
        if not any(item.IsSame(o) for o in out):
            out.append(item)
    return out


def _images(history, face):
    """The pieces a face became in a Boolean or general fuse (itself when it was not changed)."""
    from mtstudio.kernel.occ_compat import occ_face
    modified = [occ_face(x) for x in history.Modified(face)]
    if modified:
        return modified
    return [] if history.IsDeleted(face) else [face]


def _edge_faces(shape_):
    """Each edge of a shape with the faces that hold it."""
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
    from OCP.TopExp import TopExp
    from mtstudio.kernel.occ_compat import occ_edge, occ_face, shape_ancestor_map
    found = shape_ancestor_map()
    TopExp.MapShapesAndAncestors_s(shape_, TopAbs_EDGE, TopAbs_FACE, found)
    return [(occ_edge(found.FindKey(i)), _unique([occ_face(f) for f in found.FindFromIndex(i)])) for i in range(1, found.Extent() + 1)]


def _shared_edges(shape_, face_a, face_b):
    return [edge for edge, owners in _edge_faces(shape_) if any(f.IsSame(face_a) for f in owners) and any(f.IsSame(face_b) for f in owners)]


def _edges(shape_):
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_edge
    found, explorer = [], TopExp_Explorer(shape_, TopAbs_EDGE)
    while explorer.More():
        found.append(occ_edge(explorer.Current()))
        explorer.Next()
    return found


def _compound(shapes):
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound
    builder, compound = BRep_Builder(), TopoDS_Compound()
    builder.MakeCompound(compound)
    for item in shapes:
        builder.Add(compound, item)
    return compound


def _joined(found):
    if not found:
        raise ValueError('Surface fillet: nothing is left of the result')
    return found[0] if len(found) == 1 else sewn(found, 1e-6)


def _valid(shape_):
    from OCP.BRepCheck import BRepCheck_Analyzer
    return BRepCheck_Analyzer(shape_).IsValid()


def _fillet(shape_, edges, radius):
    """BRepFilletAPI_MakeFillet along the edges, or a refusal that says the ball does not fit."""
    from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
    maker = BRepFilletAPI_MakeFillet(shape_)
    for edge in edges:
        maker.Add(radius, edge)
    try:
        maker.Build()
        done = maker.IsDone()
    except Exception:       # Standard_Failure / StdFail_NotDone
        done = False
    if not done:
        raise ValueError(f'Surface fillet: a ball of radius {radius * 1000:g} mm does not roll between the two faces: the faces do not reach '
                         'far enough from where they meet (each must run on at least the radius past the meeting line), or the radius is '
                         'too big for their curvature. Try a smaller radius.')
    made = maker.Shape()
    if made.IsNull() or not _valid(made):
        raise ValueError(f'Surface fillet: the fillet of radius {radius * 1000:g} mm came out broken; try a smaller radius')
    strip = []
    for edge in edges:
        for item in maker.Generated(edge):
            from mtstudio.kernel.occ_compat import occ_face
            strip.append(occ_face(item))
    strip = _unique(strip)
    if not strip:
        raise ValueError('Surface fillet: Open CASCADE made no fillet faces')
    return maker, made, strip


def _refuse_apart(face_a, face_b, radius):
    gap = _gap(face_a, face_b)
    if gap > TOUCH:
        raise ValueError(f'Surface fillet: the faces do not meet (they are {gap:.4g} apart); a surface fillet rolls between faces that '
                         'meet or cross. Extend one of them first (ExtendSurface) or use BlendSurface to bridge the gap.')
    raise ValueError('Surface fillet: the picked parts of the two faces do not meet: pick the points on the parts that meet (the side the '
                     'ball rolls on), not beyond where the other body crosses')


# ---------------------------------------------------------------- surfaces
def _source(part):
    from mtstudio.kernel.geometry_kernel import build_shape
    return build_shape(part['solid']) if 'solid' in part else shape(part['surface'])


def _kept(pieces, all_pieces, cut_edges, start):
    """The pieces joined to `start` across edges that are not on the intersection: the body trimmed back to the side picked."""
    kept, todo = [start], [start]
    while todo:
        face = todo.pop()
        edges = [e for e in _edges(face) if not any(e.IsSame(c) for c in cut_edges)]
        for other in all_pieces:
            if any(other.IsSame(k) for k in kept):
                continue
            if any(e.IsSame(o) for e in edges for o in _edges(other)):
                kept.append(other)
                todo.append(other)
    return kept


@lru_cache(maxsize=64)
def _surface_fillet(key):
    """(result, strip) of a surface fillet recipe (shared, never changed)."""
    from OCP.BOPAlgo import BOPAlgo_Builder
    r = json.loads(key)
    a, b = _source(r['a']), _source(r['b'])
    at_a, at_b, radius, trim = r['atA'], r['atB'], r['radius'], r['trim']
    face_a, face_b = nearest(faces(a), at_a), nearest(faces(b), at_b)
    builder = BOPAlgo_Builder()
    builder.AddArgument(a)
    builder.AddArgument(b)
    builder.Perform()
    if builder.HasErrors():
        raise ValueError('Surface fillet: Open CASCADE could not split the two bodies against each other')
    pieces_a = _unique([p for f in faces(a) for p in _images(builder, f)])
    pieces_b = _unique([p for f in faces(b) for p in _images(builder, f)])
    picked_a = nearest(_images(builder, face_a), at_a)
    picked_b = nearest(_images(builder, face_b), at_b)
    edges_b = [e for p in pieces_b for e in _edges(p)]
    cut = [e for p in pieces_a for e in _edges(p) if any(e.IsSame(o) for o in edges_b)]
    if not any(e.IsSame(c) for e in _edges(picked_a) for c in cut) or not _shared_edges(_compound([picked_a, picked_b]), picked_a, picked_b):
        _refuse_apart(face_a, face_b, radius)
    kept_a = _kept(pieces_a, pieces_a, cut, picked_a)
    kept_b = _kept(pieces_b, pieces_b, cut, picked_b)
    shell = sewn(kept_a + kept_b, 1e-6)
    shell_faces = faces(shell)
    sewn_a, sewn_b = nearest(shell_faces, at_a), nearest(shell_faces, at_b)
    along = _shared_edges(shell, sewn_a, sewn_b)
    if not along:
        _refuse_apart(face_a, face_b, radius)
    maker, made, strip = _fillet(shell, along, radius)
    if trim == 'none':
        return _joined(strip), _joined(strip)
    if trim == 'both':
        return made, _joined(strip)
    # first: drop what came of B's pieces (they are found by where they lie: on B's kept pieces, and not a fillet face)
    b_side = _compound(kept_b)
    keep = []
    for face in faces(made):
        if any(face.IsSame(s) for s in strip):
            keep.append(face)
            continue
        if _distance(b_side, _inside_point(face)) > TOUCH:
            keep.append(face)
    return _joined(keep), _joined(strip)


def _inside_point(face):
    """A point inside a face (not on its boundary)."""
    from OCP.BRepTools import BRepTools
    from OCP.BRep import BRep_Tool
    from OCP.BRepClass import BRepClass_FaceClassifier
    from OCP.TopAbs import TopAbs_IN
    from OCP.gp import gp_Pnt2d
    u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
    surface = BRep_Tool.Surface_s(face)
    for fu, fv in ((0.5, 0.5), (0.3, 0.5), (0.7, 0.5), (0.5, 0.3), (0.5, 0.7), (0.25, 0.25), (0.75, 0.75), (0.25, 0.75), (0.75, 0.25)):
        u, v = u0 + (u1 - u0) * fu, v0 + (v1 - v0) * fv
        if BRepClass_FaceClassifier(face, gp_Pnt2d(u, v), 1e-7).State() == TopAbs_IN:
            p = surface.Value(u, v)
            return (p.X(), p.Y(), p.Z())
    p = surface.Value((u0 + u1) / 2, (v0 + v1) / 2)
    return (p.X(), p.Y(), p.Z())


@kind('surface_fillet')
def _surface_fillet_kind(r):
    key = json.dumps({k: v for k, v in r.items() if k not in ('kind', 'part')}, sort_keys=True, separators=(',', ':'))
    result, strip = _surface_fillet(key)
    return strip if r.get('part') == 'fillet' else result


# ---------------------------------------------------------------- solids
@lru_cache(maxsize=64)
def _solid_fillet(key):
    """(solid, strip) of a fillet between two solids (shared, never changed)."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
    from mtstudio.kernel.geometry_kernel import build_shape
    r = json.loads(key)
    a, b = build_shape(r['a']), build_shape(r['b'])
    at_a, at_b, radius, trim = r['atA'], r['atB'], r['radius'], r['trim']
    face_a, face_b = nearest(faces(a), at_a), nearest(faces(b), at_b)
    fuse = BRepAlgoAPI_Fuse(a, b)
    fuse.Build()
    if not fuse.IsDone():
        raise ValueError('Surface fillet: Open CASCADE could not join the two solids')
    fused = fuse.Shape()
    images_a, images_b = _images(fuse, face_a), _images(fuse, face_b)
    if not images_a or not images_b:
        raise ValueError('Surface fillet: a picked face lies wholly inside the other solid; pick faces that stay on the outside')
    picked_a, picked_b = nearest(images_a, at_a), nearest(images_b, at_b)
    along = _shared_edges(fused, picked_a, picked_b)
    if not along:
        _refuse_apart(face_a, face_b, radius)
    _maker, made, strip = _fillet(fused, along, radius)
    if trim == 'both':
        solid = made
    else:
        wedge = BRepAlgoAPI_Cut(made, fused)
        wedge.Build()
        if not wedge.IsDone():
            raise ValueError('Surface fillet: Open CASCADE could not separate the fillet material')
        solid = wedge.Shape()
        if trim == 'first':
            joined = BRepAlgoAPI_Fuse(a, solid)
            joined.Build()
            if not joined.IsDone():
                raise ValueError('Surface fillet: Open CASCADE could not add the fillet to the first solid')
            solid = joined.Shape()
    if _solid_count(solid) == 0:
        raise ValueError('Surface fillet: the result has no solid')
    if _solid_count(solid) == 1:
        from mtstudio.kernel.geometry_kernel import _single_solid
        solid = _single_solid(solid, 'Surface fillet')
    return solid, _joined(strip)


def _solid_count(shape_):
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    count, explorer = 0, TopExp_Explorer(shape_, TopAbs_SOLID)
    while explorer.More():
        count += 1
        explorer.Next()
    return count


def _solid_key(s):
    return json.dumps({k: s[k] for k in ('a', 'b', 'atA', 'atB', 'radius', 'trim')}, sort_keys=True, separators=(',', ':'))


def make_solid_fillet(spec):
    """Build-spec op p16_surface_fillet: the solid."""
    return _solid_fillet(_solid_key(spec))[0]


@kind('solid_fillet')
def _solid_fillet_kind(r):
    return _solid_fillet(_solid_key(r))[1]


# ---------------------------------------------------------------- operations
def _inputs(raw):
    from mtstudio.kernel.geometry_kernel import _num, _point
    radius = _num(raw.get('radius'), 'radius', positive=True)
    trim = str(raw.get('trim') or 'both').strip().lower()
    if trim not in TRIMS:
        raise ValueError('trim must be both, first or none')
    if raw.get('atA') is None or raw.get('atB') is None:
        raise ValueError('Surface fillet needs a point on the face of A (atA) and on the face of B (atB)')
    return list(_point(raw['atA'], 'atA')), list(_point(raw['atB'], 'atB')), radius, trim


def _part(raw, name):
    from mtstudio.kernel.geometry_kernel import spec_of
    surface, solid = raw.get('surface' + name), raw.get('solid' + name)
    if surface:
        return {'surface': recipe_of(surface, 'Surface fillet')}
    if solid:
        return {'solid': spec_of(solid)}
    raise ValueError(f'Surface fillet needs body {name}: give surface{name} or solid{name}')


def op_surface_fillet(raw):
    at_a, at_b, radius, trim = _inputs(raw)
    recipe = {'kind': 'surface_fillet', 'a': _part(raw, 'A'), 'b': _part(raw, 'B'), 'atA': at_a, 'atB': at_b, 'radius': radius, 'trim': trim}
    return {'surface': make(recipe, 'surface fillet'), 'fillet': make({**recipe, 'part': 'fillet'}, 'fillet strip')}


def op_surface_fillet_solids(raw):
    from mtstudio.kernel.geometry_kernel import native_solid, spec_of
    at_a, at_b, radius, trim = _inputs(raw)
    if not raw.get('solidA') or not raw.get('solidB'):
        raise ValueError('Surface fillet of solids needs solidA and solidB')
    spec = {'op': 'p16_surface_fillet', 'a': spec_of(raw['solidA']), 'b': spec_of(raw['solidB']), 'atA': at_a, 'atB': at_b, 'radius': radius, 'trim': trim}
    _solid_fillet(_solid_key(spec))      # refusals come here, with their own words, before the solid is meshed
    strip = make({'kind': 'solid_fillet', **{k: spec[k] for k in ('a', 'b', 'atA', 'atB', 'radius', 'trim')}}, 'fillet strip')
    return {'solid': native_solid(spec), 'fillet': strip}
