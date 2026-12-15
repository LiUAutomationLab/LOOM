"""The corners, edges and faces of a part that a 3D sketch holds its points to (audit SK-110), worked out on the part at each build.

`corner c1 0 2 faces 3 4 5`: on entry 0 of `references`, near entry 2 of `picks` (a click, Pick(...)), the corner where the faces picked by entries
3, 4 and 5 meet. A face is found again after the part changes by its pick (the way it faces, and the step that made it: kernel.pick_memory), so a
corner or an edge given by its faces is found however far it moves. Without `faces` it is the corner or the edge nearest the click, and refused
when the nearest is too far away to be the one. `picked` makes the picks for a click in the 3D sketch editor.

A name goes before a place: the step a pick names (Pick(..., "base.pad")) says which faces it can be, and the place only chooses among them. An
entry of picks can also be the name alone, as in a mate: Face("base.top"), Face("base.edge(top, front)") (kernel.named_faces).
A joint origin of the part has a name as well: Face("mount"). Then `corner` is its point, `edge` its axis and `face` the plane across it.

`plane`, `datum` and `spot` name an entry of planes, axes and marks: a work plane, an axis and a point of the model."""
from __future__ import annotations

import math

from mtstudio.kernel.sketch import SketchError

REACH = 0.05      # of the part's diagonal: how far a corner named by its place alone may have moved


def _xyz(p):
    return [p.X(), p.Y(), p.Z()]


def _kernel():
    from mtstudio.kernel import geometry_kernel
    return geometry_kernel


def _vertices(shape):
    from OCP.TopAbs import TopAbs_VERTEX
    from OCP.TopExp import TopExp
    from mtstudio.kernel.occ_compat import indexed_map_of_shape, occ_vertex
    found = indexed_map_of_shape()
    TopExp.MapShapes_s(shape, TopAbs_VERTEX, found)
    return [occ_vertex(found.FindKey(i)) for i in range(1, found.Extent() + 1)]


def _place(vertex):
    from OCP.BRep import BRep_Tool
    return _xyz(BRep_Tool.Pnt_s(vertex))


def _gap(shape, point):
    """(how far a point is from a shape, the nearest point of it)."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from mtstudio.kernel.true_distance import distance as true_distance
    from OCP.gp import gp_Pnt
    measure = true_distance(BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex(), shape)
    return (measure.Value(), _xyz(measure.PointOnShape2(1))) if measure.IsDone() and measure.NbSolution() else (math.inf, list(point))


def _size(shape):
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from mtstudio.kernel.occ_compat import bbox_limits
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    limits = bbox_limits(box)
    return math.dist(limits[:3], limits[3:])


def _edges(shape):
    from OCP.BRep import BRep_Tool
    return [edge for edge in _kernel()._unique_edges(shape) if not BRep_Tool.Degenerated_s(edge)]


def read_pick(value, number, where, solid=None):
    """{'at', 'way', 'face'} of an entry of picks; for one given by name on the part `solid`, {'at', 'named', 'found': the face, None for an edge}."""
    from mtstudio.kernel import named_faces
    gk = _kernel()
    if named_faces.is_named(value):
        return _by_name(solid, value['named'], value.get('near'), where)
    way = (gk._facing_of([value]) or [None])[0]
    try:
        at = list(gk._point(value, 'picks'))
    except (ValueError, TypeError, KeyError):
        raise SketchError(f'{where}: entry {number} of picks is not a point') from None
    return {'at': at, 'way': way, 'face': value.get('face') if isinstance(value, dict) else None}


def _by_name(solid, name, near, where):
    """Face("pad.top") or Face("pad.edge(top, left)") among the picks: the words of a mate's faces (kernel.named_faces), with the steps of this file."""
    from OCP.TopLoc import TopLoc_Location
    from mtstudio.kernel import named_faces as nf
    from mtstudio.kernel.geometry_mechanism import _origins, move_entity
    origins = _origins(solid) if isinstance(solid, dict) else []
    origin = next((row for row in origins if row['name'] == name), None)
    if origin is not None:
        size = math.hypot(*origin['direction']) or 1.0
        return {'at': list(origin['position']), 'way': None, 'face': None, 'named': name, 'found': None, 'origin': [c / size for c in origin['direction']]}
    spec, pose = nf.own_shape(solid)
    rows, words = nf.faces_of(spec, nf.level_of(solid) or 'make_output'), tuple(word for word in name.split('.') if word)
    if words and words[-1].startswith('edge('):
        first, _, second = words[-1][5:].rstrip(')').partition(',')
        try:
            found = nf._edge_entity(rows, words[:-1], first.strip(), second.strip(), name, near)
        except ValueError as failure:
            raise SketchError(f'{where}: {failure}') from None
        return {'at': list(move_entity(found, pose)['p']), 'way': None, 'face': None, 'named': name, 'found': None}
    fits = nf._matching(rows, words)
    if not fits:
        raise SketchError(f'{where}: the part has no face {name}. It has {nf._there(rows)}'
                          + (f'. Its joint origins are {", ".join(row["name"] for row in origins)}' if origins else ''))
    if near is not None:
        row = min(fits, key=lambda one: _gap(one['face'], near)[0])
    elif len(fits) > 1 and not nf._one_surface(fits):
        raise SketchError(f'{where}: {name} fits {len(fits)} faces. Put a point near the one that is meant after the name, Face("{name}", x mm, y mm, z mm)')
    else:
        row = max(fits, key=lambda one: one['area_mm2'])
    face = row['face'].Moved(TopLoc_Location(pose))
    return {'at': _gap(face, [c / 1000 for c in _moved(pose, row['middle'])])[1], 'way': None, 'face': None, 'named': name, 'found': face}


def _moved(pose, place):
    """A place in mm, moved."""
    from OCP.gp import gp_Pnt
    return [c * 1000 for c in _xyz(gp_Pnt(*(c / 1000 for c in place)).Transformed(pose))]


def _face_of(shape, pick, where):
    """The face of the part where it stands that a named face is: the same face, or the one that lies on it facing the same way."""
    from mtstudio.kernel.face_provenance import _inside_point
    if pick['found'] is None:
        raise SketchError(f'{where}: {pick["named"]} is {"a joint origin" if pick.get("origin") else "an edge"}, not a face')
    faces = _kernel()._unique_faces(shape)
    same = next((face for face in faces if face.IsSame(pick['found']) or face.IsPartner(pick['found'])), None)
    if same is not None:
        return same
    place = _inside_point(pick['found'])[0] or pick['at']
    way = _outward(pick['found'], place)
    return min(faces, key=lambda face: (round(_gap(face, place)[0], 9), -sum(a * b for a, b in zip(_outward(face, place), way))))


def find_face(shape, pick, where, notes=None):
    """The face a pick names: the one its step made that way, however far it moved, the nearest to the place when the step made several, or, for a pick
    without a step, the face near its place that faces its way. `notes`: gets a line when it is not certain."""
    if pick.get('named'):
        return _face_of(shape, pick, where)
    from mtstudio.kernel import pick_memory
    from mtstudio.kernel.face_provenance import maker_of, same_step
    from mtstudio.kernel.geometry_mechanism import _facing_planes
    gk = _kernel()
    faces, way, named = gk._unique_faces(shape), pick['way'], pick_memory.face_maker(pick['face'])
    made = [face for face in faces if same_step(maker_of(shape, face), named)] if named else []
    leans = lambda face: sum(a * b for a, b in zip(_outward(face, _gap(face, pick['at'])[1]), way)) > 0.5      # a flat face that turned a little, not the one behind it
    facing = made if not way else _facing_planes(shape, made, way) or [face for face in made if gk._face_normal(face) is None or leans(face)]
    if len(facing) == 1:
        return facing[0]
    if facing:      # several of that step: the one nearest to the place, and not a face of another step that came nearer
        rows = sorted(((_gap(face, pick['at'])[0], i) for i, face in enumerate(facing)), key=lambda row: row[0])
        if notes is not None and rows[0][0] > 1e-5:
            notes.append(f'{pick["face"]} has {len(facing)} faces that can be the picked one of {_said(where)}: the nearest is used. Check it')
        return facing[rows[0][1]]
    if named and notes is not None and any(maker_of(shape, face) for face in faces):
        notes.append(f'The step {pick["face"]} {"has no face that way any more" if made else "is gone"}: {_said(where)} takes the face at the picked place. Check it')
    try:
        near = gk._nearest_shapes(shape, faces, [pick['at']], 'face', [way] if way else None)
        if len(near) == 1:
            return near[0]
        problem = 'the place is on more than one face'
    except ValueError as failure:
        problem = str(failure)
        flat = _facing_planes(shape, faces, way) if way else []
        if len(flat) == 1:
            return flat[0]
    raise SketchError(f'{where}: the picked face is not found on the part any more ({problem}). Pick it again')


def _said(where):
    """The name of the statement a message is about (where: 3D sketch statement 4 ("corner c 0 0"))."""
    return where.split(chr(34))[1].split()[1]


def _among(shape, candidates, place, pick, what, where):
    """The candidate nearest the click, and how far it is."""
    rows = sorted(((place(one), i) for i, one in enumerate(candidates)), key=lambda row: row[0])
    if not rows:
        raise SketchError(f'{where}: the picked faces do not meet in a {what} any more. Pick the {what} again')
    return candidates[rows[0][1]], rows[0][0]


def _held_by(shape, faces, kind):
    """The corners or edges that lie on every one of the faces."""
    inside = [(_vertices(face) if kind == 'corner' else _edges(face)) for face in faces]
    return [one for one in inside[0] if all(any(one.IsSame(other) for other in rest) for rest in inside[1:])]


def _named(shape, kind, pick, faces, where):
    """The vertex or edge: where the faces meet, or the nearest to the click. With a note when it is not certain."""
    measure = (lambda one: math.dist(_place(one), pick['at'])) if kind == 'corner' else (lambda one: _gap(one, pick['at'])[0])
    everything = _held_by(shape, faces, kind) if faces else _vertices(shape) if kind == 'corner' else _edges(shape)
    found, gap = _among(shape, everything, measure, pick, kind, where)
    reach = REACH * _size(shape)
    if gap <= reach or faces and len(everything) == 1:
        return found, []
    if not faces:
        raise SketchError(f'{where}: there is no {kind} near the pick any more. The nearest is {gap * 1000:.3g} mm away. Pick the {kind} again')
    return found, [f'The picked faces meet in {len(everything)} {kind}s: {_said(where)} is the one nearest to where it was. Check it']


def _outward(face, foot):
    """The way a face points at a point on it."""
    from OCP.BRep import BRep_Tool
    from OCP.GeomAPI import GeomAPI_ProjectPointOnSurf
    from OCP.GeomLProp import GeomLProp_SLProps
    from OCP.TopAbs import TopAbs_REVERSED
    from OCP.gp import gp_Pnt
    surface = BRep_Tool.Surface_s(face)
    u, v = GeomAPI_ProjectPointOnSurf(gp_Pnt(*foot), surface).LowerDistanceParameters()
    props = GeomLProp_SLProps(surface, u, v, 1, 1e-9)
    if not props.IsNormalDefined():
        return (0.0, 0.0, 1.0)
    sign = -1.0 if face.Orientation() == TopAbs_REVERSED else 1.0
    return tuple(sign * c for c in _xyz(props.Normal()))


def _face_shape(face):
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAPI import GeomAPI_ProjectPointOnSurf
    from OCP.gp import gp_Pnt
    normal = _kernel()._face_normal(face)
    if normal is not None:
        return {'t': 'plane', 'origin': _xyz(BRepAdaptor_Surface(face).Plane().Location()), 'way': tuple(normal)}
    surface = BRep_Tool.Surface_s(face)

    def nearest(point):
        made = GeomAPI_ProjectPointOnSurf(gp_Pnt(*point), surface)
        foot = _xyz(made.NearestPoint()) if made.NbPoints() else _gap(face, point)[1]
        return foot, _outward(face, foot)
    return {'t': 'surface', 'origin': nearest([0.0, 0.0, 0.0])[0], 'way': (0.0, 0.0, 1.0), 'nearest': nearest}


def _edge_shape(edge):
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAPI import GeomAPI_ProjectPointOnCurve
    from OCP.GeomAbs import GeomAbs_Line
    from OCP.gp import gp_Pnt, gp_Vec
    curve = BRepAdaptor_Curve(edge)
    a, b = curve.FirstParameter(), curve.LastParameter()
    ends = _xyz(curve.Value(a)), _xyz(curve.Value(b))
    if curve.GetType() == GeomAbs_Line:
        return {'t': 'axis', 'origin': ends[0], 'way': _xyz(curve.Line().Direction()), 'ends': ends}
    made = BRep_Tool.Curve_s(edge, a, b)
    made = made[0] if isinstance(made, tuple) else made

    def nearest(point):
        tool = GeomAPI_ProjectPointOnCurve(gp_Pnt(*point), made)
        foot, way = gp_Pnt(*ends[0]), gp_Vec(1.0, 0.0, 0.0)
        made.D1(tool.LowerDistanceParameter() if tool.NbPoints() else a, foot, way)
        return _xyz(foot), tuple(_xyz(way))
    return {'t': 'curve', 'origin': ends[0], 'way': (1.0, 0.0, 0.0), 'nearest': nearest}


def _edge_run(edge, count=32):
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_Line
    curve = BRepAdaptor_Curve(edge)
    a, b, n = curve.FirstParameter(), curve.LastParameter(), 1 if curve.GetType() == GeomAbs_Line else count
    return [_xyz(curve.Value(a + (b - a) * i / n)) for i in range(n + 1)]


DATUMS = {'plane': 'planes', 'datum': 'axes', 'spot': 'marks'}      # the list each of these statements reads


def _datum(kind, value, where):
    """A work plane, an axis or a point of the model as the sketch holds points to it."""
    from mtstudio.kernel.ops.sketch import _plane_axes, _vec
    try:
        if kind == 'spot':
            return {'at': _vec(value), 'shape': {'t': 'point'}, 'away': lambda p: 0.0}
        if kind == 'plane':
            origin, _, _, way = _plane_axes(value)
            return {'shape': {'t': 'plane', 'origin': list(origin), 'way': tuple(way)}, 'away': lambda p: 0.0}
        ends = _vec(value['startPoint']), _vec(value['endPoint'])
        size = math.dist(*ends)
        if size < 1e-12:
            raise ValueError
    except (KeyError, TypeError, ValueError):
        raise SketchError(f'{where}: that entry of {DATUMS[kind]} is not {dict(plane="a plane", datum="an axis or a line", spot="a point")[kind]}') from None
    return {'shape': {'t': 'axis', 'origin': ends[0], 'way': tuple((b - a) / size for a, b in zip(*ends)), 'ends': ends}, 'run': [list(end) for end in ends], 'away': lambda p: 0.0}


def _at_origin(kind, pick):
    """A joint origin of the part: its point (corner), its axis (edge) or the plane across it (face)."""
    at, way = pick['at'], tuple(pick['origin'])
    shape = {'corner': {'t': 'point'}, 'edge': {'t': 'axis', 'origin': at, 'way': way}, 'face': {'t': 'plane', 'origin': at, 'way': way}}[kind]
    return {'at': at, 'shape': shape, 'away': lambda p: 0.0, 'run': [list(at), [c + 0.02 * w for c, w in zip(at, way)]] if kind == 'edge' else []}


def finder(references, picks, planes=(), axes=(), marks=()):
    """What sketch3d.parse asks for each statement that links to the model: on the parts of `references` with the clicks of `picks`, or an entry of one
    of the other lists."""
    references, picks, shapes = list(references or []), list(picks or []), {}
    listed = {'plane': list(planes or []), 'datum': list(axes or []), 'spot': list(marks or [])}

    def find(kind, name, reference, numbers, where):
        if kind in listed:
            if reference >= len(listed[kind]):
                raise SketchError(f'{where}: {reference} is not in the {DATUMS[kind]} list ({len(listed[kind])} entries)')
            return _datum(kind, listed[kind][reference], where)
        if reference >= len(references):
            raise SketchError(f'{where}: {reference} is not in the references list ({len(references)} entries)')
        wrong = next((n for n in numbers if n >= len(picks)), None)
        if wrong is not None:
            raise SketchError(f'{where}: {wrong} is not in the picks list ({len(picks)} entries)')
        if reference not in shapes:
            shapes[reference] = _kernel().shape_of(references[reference])
        notes = []
        shape, clicks = shapes[reference], [read_pick(picks[n], n, where, references[reference]) for n in numbers]
        if clicks[0].get('origin'):
            return _at_origin(kind, clicks[0])
        if kind == 'face':
            face = find_face(shape, clicks[0], where, notes)
            return {'shape': _face_shape(face), 'notes': notes, 'away': lambda p: _gap(face, p)[0]}
        faces = [find_face(shape, click, where, notes) for click in clicks[1:]]
        found, more = _named(shape, kind, clicks[0], faces, where)
        notes += more
        if kind == 'corner':
            return {'at': _place(found), 'shape': {'t': 'point'}, 'notes': notes, 'away': lambda p: 0.0}
        return {'shape': _edge_shape(found), 'run': _edge_run(found), 'notes': notes, 'away': lambda p: _gap(found, p)[0]}
    return find


# ---------------------------------------------------------------- a click in the editor
def picked(shape, kind, at, facing=None):
    """The picks a click stands for: {'at': the corner or the place on the edge or face, 'picks': [{'at', 'way', 'face'}]}: the click itself, then for a
    corner or an edge one inside each face it lies on, with the way that face points and the step that made it."""
    from mtstudio.kernel import pick_memory
    from mtstudio.kernel.face_provenance import _inside_point, maker_of
    gk = _kernel()
    faces = gk._unique_faces(shape)
    said = lambda face, place, way: {'at': list(place), 'way': list(way), 'face': pick_memory.maker_text(maker_of(shape, face))}
    if kind == 'face':
        rows = sorted(((_gap(face, at)[0], i) for i, face in enumerate(faces)), key=lambda row: row[0])
        close = [faces[i] for gap, i in rows if gap <= rows[0][0] + 1e-6]
        if facing and len(close) > 1:
            close.sort(key=lambda face: -sum(a * b for a, b in zip(_outward(face, at), facing)))
        foot = _gap(close[0], at)[1]
        return {'at': foot, 'picks': [said(close[0], foot, _outward(close[0], foot))]}
    candidates = _vertices(shape) if kind == 'corner' else _edges(shape)
    found, gap = _among(shape, candidates, (lambda one: math.dist(_place(one), at)) if kind == 'corner' else (lambda one: _gap(one, at)[0]), None, kind, 'This part')
    if gap > 0.02 * _size(shape):
        raise SketchError(f'There is no {kind} of that part there. Click closer to one')
    foot = _place(found) if kind == 'corner' else _gap(found, at)[1]
    rows = [{'at': foot, 'way': None, 'face': ''}]
    for face in faces:
        if any(found.IsSame(one) for one in (_vertices(face) if kind == 'corner' else _edges(face))):
            place = _inside_point(face)[0]
            if place is not None:
                rows.append(said(face, place, _outward(face, place)))
    out = {'at': foot, 'picks': rows if len(rows) > 2 else rows[:1]}
    ends = _edge_shape(found).get('ends') if kind == 'edge' else None
    if ends:      # a straight edge: the editor holds a click on its middle to the middle
        out['middle'] = [(a + b) / 2 for a, b in zip(*ends)]
    return out
