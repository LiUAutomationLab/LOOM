"""Names for faces that follow Open CASCADE's operation history (G1, persistent naming).

Every boolean (geometry_kernel._boolean_shape, kernel_options.tuned_boolean), its face merge (ShapeUpgrade_UnifySameDomain) and every edge
fillet or chamfer (geometry_kernel._try_edge_treatment) reports what it did to the faces it was given: Modified (a face cut or trimmed,
possibly into several), Generated (a fillet face made from an edge), IsDeleted. A face of an operation's input that has no name yet is
named by where it sits in that input (its operation, how deep in the build the operation is, argument or tool, and its index among the
input's faces: the faces of a box or a cylinder always come in the same order). A result face takes the name of the input face it came
from, or `g(...)` of the faces of the edge it was generated from. The same model rebuilt with other dimensions gives the same names, so a
pick that a rebuild moved out of reach is found again by its name first (pick_memory.recall), and by its geometric signature only when the
name is missing or names nothing.

Names are kept per face (the TShape, so a moved copy keeps the name) in a bounded table that also holds the face, so a TShape cannot be
freed and its address reused while its name is known. The cost is a Modified query per input face (and a Generated query per edge for
fillets): on the ToolBox of the User Library 224 operations name 3528 faces in 0.17 s of a 25 s build, on the Table 6 ms of 2.2 s.
MT_HISTORY_NAMING=0 turns it off (kernel_options.HISTORY_NAMING).

Round 3 PF-036 (2026-12-09): the extrude, the delete-face and the shell report their history too. An extrude (BRepPrimAPI_MakePrism of a
sketch's profile, record_prism) names its start face `extrude@1.start`, its end face `extrude@1.end` and each side face `extrude@1.side<i>`
by the profile edge it was swept from (the edges of a profile come in the order the sketch draws them, whatever their sizes). A delete-face
(BRepAlgoAPI_Defeaturing) passes the names of the faces it keeps on, the neighbours that grew to close the gap among them. A shell
(BRepOffset_MakeOffset) passes on the names of the faces it keeps and names each wall face it offset from a face `o(<that face's name>)`.
An operation that still reports nothing gives its new faces no names, and faces it keeps unchanged keep theirs: the signature finds those.

Round 4 PF-036 (2026-12-09): the draft (BRepOffsetAPI_DraftAngle, all three: Draft, draft per face, rib draft) passes the names on to the
faces it tilts; the thin extrude and thin revolve name their walls from the profile edges (`thin@1.side<i>` outside, `thinIn@1.side<i>`
inside, start and end the same way) before the cut between them; the revolve names its faces as the extrude does (`revolve@1.side<i>`), and
an extrude-cut's tool is a `cutExtrude`. A boolean no longer lets a tool face carry a name an earlier operand already has (two extrudes
both had `extrude@1.side0`, and an extrude-cut's walls had the block's names): the tool's face is named `<name>/<op>@<level>.<role>`, the
same on every rebuild. The names are worked out again by every build, so they need no storage; what a pick remembers of them
(pick_memory) is held with the project (pick_memory.held) so a restart does not forget it.
"""
from __future__ import annotations

import re
import threading

from mtstudio.kernel import kernel_options

_lock = threading.Lock()
_names: dict = {}           # hash of the face's TShape -> (face, name)
MAX_ENTRIES = 50000          # faces whose names are kept (each holds its face, so its TShape stays alive); the oldest tenth goes when full


_NO_PLACE = None


def _key(shape):
    """The shape's TShape as a number: the hash of the shape without its placement (OCP hashes a shape by TShape and location, not by
    orientation; the Python wrapper of TShape() itself is new each time, so its own hash says nothing)."""
    global _NO_PLACE
    if _NO_PLACE is None:
        from OCP.TopLoc import TopLoc_Location
        _NO_PLACE = TopLoc_Location()
    return hash(shape.Located(_NO_PLACE))


def _put(table, shape, value):
    if len(table) >= MAX_ENTRIES:
        for old in list(table)[:MAX_ENTRIES // 10]:     # the oldest tenth goes
            table.pop(old, None)
    table[_key(shape)] = (shape, value)


def name_of(face):
    """The history name of a face, or None."""
    if face is None or face.IsNull():
        return None
    with _lock:
        row = _names.get(_key(face))
    return row[1] if row else None


def _faces(shape):
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp
    from mtstudio.kernel.occ_compat import indexed_map_of_shape, occ_face
    found = indexed_map_of_shape()
    TopExp.MapShapes_s(shape, TopAbs_FACE, found)
    return [occ_face(found.FindKey(i)) for i in range(1, found.Extent() + 1)]


def _generated_faces(maker, shape):
    """[(face made from an edge of `shape`, the faces either side of that edge)]: asked edge by edge, and the faces of an edge looked up only
    for the few edges that made something (the edge-to-face map of a big shape costs far more than the questions)."""
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
    from OCP.TopExp import TopExp
    from mtstudio.kernel.occ_compat import indexed_map_of_shape, occ_face, shape_ancestor_map
    edges = indexed_map_of_shape()
    TopExp.MapShapes_s(shape, TopAbs_EDGE, edges)
    out, owners = [], None
    for index in range(1, edges.Extent() + 1):
        edge = edges.FindKey(index)
        made = [piece for piece in _shapes_of(maker.Generated(edge)) if piece.ShapeType() == TopAbs_FACE]
        if not made:
            continue
        if owners is None:
            owners = shape_ancestor_map()
            TopExp.MapShapesAndAncestors_s(shape, TopAbs_EDGE, TopAbs_FACE, owners)
        around = [occ_face(f) for f in _shapes_of(owners.FindFromKey(edge))] if owners.Contains(edge) else []
        out += [(piece, around) for piece in made]
    return out


_DEPTH = re.compile(r'@(\d+)\.')


def _level(faces):
    """How deep in the build the faces were last named: the largest @n in their names (0 for faces no operation has named)."""
    depth = 0
    for face in faces:
        for found in _DEPTH.findall(name_of(face) or ''):
            depth = max(depth, int(found))
    return depth


def _shapes_of(listed):
    """The shapes of a TopTools list. Iterating an OCP 8 list from Python costs about 0.4 ms even when it is empty (a boolean asks once per
    face of both operands: 0.36 s on a plate cut by 324 pins), so the usual sizes, none, one or two, are read directly."""
    size = listed.Size()
    if size == 0:
        return []
    if size == 1:
        return [listed.First()]
    if size == 2:
        return [listed.First(), listed.Last()]
    return list(listed)


def record(op, maker, inputs, result=None, generated=False, offsets=False):
    """After `maker` (any Open CASCADE builder with Modified / Generated / IsDeleted: BRepAlgoAPI_*, BRepFilletAPI_*, BRepTools_History) made
    `result` from `inputs` ([(role, shape)]), name the result's faces from the inputs' names; with `generated` (fillets and chamfers) also the
    faces made from edges; with `offsets` (a shell) the faces made from faces. Never raises: naming is a help, not a step."""
    if not kernel_options.HISTORY_NAMING:
        return
    try:
        _record(op, maker, inputs, result if result is not None else maker.Shape(), generated, offsets)
    except Exception:
        pass


def record_prism(op, maker, profile):
    """After a prism `maker` (BRepPrimAPI_MakePrism) swept the face `profile`: its start and end faces and a side face per profile edge named
    (Round 3 PF-036). Faces named before keep their names. Never raises."""
    if not kernel_options.HISTORY_NAMING:
        return
    try:
        from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
        from OCP.TopExp import TopExp
        from mtstudio.kernel.occ_compat import indexed_map_of_shape
        level = 1 + _level(_faces(profile))
        named = []
        for end, which in (('start', 'FirstShape'), ('end', 'LastShape')):
            try:          # a full revolve has no start or end face
                named += [(face, f'{op}@{level}.{end}') for face in _faces(getattr(maker, which)())]
            except Exception:
                pass
        edges = indexed_map_of_shape()
        TopExp.MapShapes_s(profile, TopAbs_EDGE, edges)
        for index in range(1, edges.Extent() + 1):
            named += [(piece, f'{op}@{level}.side{index - 1}') for piece in _shapes_of(maker.Generated(edges.FindKey(index))) if piece.ShapeType() == TopAbs_FACE]
        with _lock:
            for face, name in named:
                if _key(face) not in _names:
                    _put(_names, face, name)
    except Exception:
        pass


def _record(op, maker, inputs, result, generated, offsets=False):      # `result` is not read: every face it has comes through Modified or is an input face
    faces_of = [(role, _faces(shape), shape) for role, shape in inputs]
    level = 1 + max((_level(faces) for _, faces, _ in faces_of), default=0)
    def give(face, name):     # a face two input faces merged into keeps the first name; a face named before keeps its name
        with _lock:
            if _key(face) not in _names:
                _put(_names, face, name)
    taken = set()             # names the operands before this one carry (Round 4 PF-036)
    for role, faces, shape in faces_of:
        names = []
        for index, face in enumerate(faces):
            name = name_of(face)
            if name is None:
                name = f'{op}@{level}.{role}{index}'
                with _lock:
                    _put(_names, face, name)
            names.append(name)
        clashing = [name in taken for name in names]
        taken.update(names)
        for face, name, clash in zip(faces, names, clashing):
            if maker.IsDeleted(face):
                continue
            changed = [piece for piece in _shapes_of(maker.Modified(face)) if piece.ShapeType() == face.ShapeType()]
            if clash:         # an earlier operand has a face of that name: this one is told apart by where it came in, as on every rebuild
                name = f'{name}/{op}@{level}.{role}'
                if not changed:      # kept as it was: the result holds this very face, so it is the one renamed
                    with _lock:
                        _put(_names, face, name)
            for piece in changed:
                give(piece, name)
        if generated:     # a fillet or chamfer face is made from an edge: named by the faces either side of it
            for piece, around in _generated_faces(maker, shape):
                give(piece, f"g({'|'.join(sorted(filter(None, (name_of(f) for f in around))))})")
        if offsets:       # a shell's wall face is made from the face it was offset from (Round 3 PF-036)
            for face, name in zip(faces, names):
                for piece in _shapes_of(maker.Generated(face)):
                    if piece.ShapeType() == face.ShapeType():
                        give(piece, f'o({name})')


class History:
    """A BRepTools_History (what ShapeUpgrade_UnifySameDomain.History() hands back) answering like a builder: IsDeleted is its IsRemoved."""
    def __init__(self, history):
        self._history = history

    def Modified(self, shape):
        return self._history.Modified(shape)

    def Generated(self, shape):
        return self._history.Generated(shape)

    def IsDeleted(self, shape):
        return self._history.IsRemoved(shape)


class Drafted:
    """A BRepOffsetAPI_DraftAngle answering as booleans do: it reports a face it tilted as Generated from it, not Modified (the faces it only
    trims are Modified), so Modified here is either (Round 4 PF-036)."""
    def __init__(self, draft):
        self._draft = draft

    def Modified(self, shape):
        changed = self._draft.Modified(shape)
        return changed if changed.Size() else self._draft.Generated(shape)

    def Generated(self, shape):
        return self._draft.Generated(shape)

    def IsDeleted(self, shape):
        return self._draft.IsDeleted(shape)


def named_copy(shape, group=()):
    """(a copy of a shape whose faces carry the names of the original's, the copies of the faces in `group`): for an operation that changes what it is given."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
    copy = BRepBuilderAPI_Copy(shape, True, False).Shape()
    pairs = list(zip(_faces(shape), _faces(copy)))
    for face, twin in pairs:
        name = name_of(face)
        if name:
            with _lock:
                _put(_names, twin, name)
    return copy, [twin for wanted in group for face, twin in pairs if face.IsSame(wanted)]


def candidates(name, faces):
    """The faces among `faces` that carry `name`."""
    if not name:
        return []
    return [face for face in faces if name_of(face) == name]


def clear():
    with _lock:
        _names.clear()
