"""Which MT step made each face of a solid (construction geometry part 3).

A built solid is a tree of build specs (geometry_kernel: a boolean holds the specs of its two operands, a fillet the spec of the solid
it rounds, and so on down to a sketch extrude or a box). Every MT call that hands back a solid or a surface names its spec here
(`register`, from mt_compute.ComputeRuntime.call): the spec object, the call's instance path (`make_output.hole_wizard1`) and its
operation. Specs are shared, never copied (kernel.solid_copy), so the operand specs inside a later spec are the very objects their own
calls registered.

`face_sources(solid)` then walks that tree once per face of the solid, in the order of its preview mesh (face_ends), from the top: a
face goes down into the operand whose own shape has the same face (the same TShape, or failing that a face of the same surface that holds
a point inside this face) and stops at the deepest spec that has it, the operation that made it. Nothing is asked of the operations
themselves, so every kernel operation is covered, whether or not Open CASCADE reports its history (extrude, shell, sheet metal, a STEP
import), and a face a boolean cut in two keeps its maker on both pieces. A face that sits in no operand was made by that operation (the
cut wall of a hole, a fillet, a shell's inner skin); a spec no call registered (one an operation put together inside itself) answers for
the nearest registered spec above it. A rebuild with other numbers makes a new tree of the same shape, so a face keeps its maker across
edits, including ones that change the topology elsewhere.

Where the making step drew from a sketch (an extrude or revolve of a sketch profile), the face also names the sketch and the sketch
entity whose curve it was swept from (`l2`): the profile's segments carry the entity names the sketch module gave them (loop_entities).

The registry is bounded (it holds each spec so its id cannot be reused while it is known). A spec read back from the held results of an
earlier run, or rebuilt from its text in a worker process, is a new object: it is found by its content hash instead (`spec_hash`, worked
out from the spec's own numbers and the hashes of its operands, so a deep tree costs one pass). Worker processes (native_workers) are
sent the records they have not seen with each task (`export` / `load`), so a pick resolved there knows which step made each face
(`maker_of`, used by pick_memory: a pick stays on the face of the step it was made on when an edit changes the topology).
"""
from __future__ import annotations

import hashlib
import json
import math
import threading

_lock = threading.Lock()
_registry: dict = {}        # id(spec) -> (spec, record)
_pending: list = []         # (spec, record) registered but not yet hashed
_by_hash: dict = {}         # spec_hash -> record
_log: list = []             # (hash, record) in the order they were hashed: what the worker processes are sent
_epoch = 0                  # a new epoch when the log starts again (workers then reload everything)
_hashes: dict = {}          # id(spec) -> (spec, hash)
MAX_ENTRIES = 40000
MAX_LOG = 120000
TOLERANCE = 2e-6            # metres: a point within this of a surface lies on it


# ---------------------------------------------------------------- the registry: build spec -> the MT call that made it
def register(spec, record):
    """Name the MT call that made a solid whose build spec is `spec`. A call that hands back a solid made by a call inside it (a module
    returning its fillet's solid) leaves the inner name: the deepest call of one chain is the one the user can point at."""
    if not isinstance(spec, dict) or 'op' not in spec:
        return
    with _lock:
        kept = _registry.get(id(spec))
        if kept is not None and kept[0] is spec:
            old = kept[1]['path']
            if old == record['path'] or old.startswith(record['path'] + '.') or old.startswith(record['path'] + '['):
                return
        if len(_registry) >= MAX_ENTRIES:
            for stale in list(_registry)[:MAX_ENTRIES // 10]:
                _registry.pop(stale, None)
        _registry[id(spec)] = entry = (spec, record)
        _pending.append(entry)
        if len(_pending) > MAX_ENTRIES:
            # nothing may ask (same_step, alike_paths) for many edits, and every row holds its spec and the solid data in it: a bicycle
            # added 1,500 a edit without end (speed audit SPD-002). Only rows the registry still holds as they are can matter.
            _pending[:] = [row for row in _pending if _registry.get(id(row[0])) is row]


def spec_hash(spec):
    """A content hash of a build spec: equal specs hash alike whatever objects hold them. Each spec's own fields are written once and its
    operands enter by their own hashes (kept per spec object), so hashing a deep boolean chain costs one pass, not one per level."""
    key = id(spec)
    kept = _hashes.get(key)
    if kept is not None and kept[0] is spec:
        return kept[1]
    text = json.dumps(_shallow(spec, True), sort_keys=True, separators=(',', ':'), default=str)
    digest = hashlib.blake2b(text.encode(), digest_size=16).hexdigest()
    if len(_hashes) >= 4 * MAX_ENTRIES:
        for stale in list(_hashes)[:MAX_ENTRIES]:
            _hashes.pop(stale, None)
    _hashes[key] = (spec, digest)
    return digest


def _shallow(value, top=False):
    if isinstance(value, dict):
        if not top and 'op' in value:
            return {'#': spec_hash(value)}
        return {key: _shallow(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_shallow(item) for item in value]
    return value


_digests: dict = {}         # instance path -> the content hashes of what that step made


def _alike(digest, path):
    """Note that the step at `path` made this shape too; True when that is new. Alike parts (a screw used twice, the same part in another file)
    share one build spec, and _by_hash keeps one name for it: the others are known by this."""
    made = _digests.get(path)
    if made is None:
        if len(_digests) >= MAX_ENTRIES:
            for stale in list(_digests)[:MAX_ENTRIES // 10]:
                _digests.pop(stale, None)
        made = _digests[path] = set()
    if digest in made:
        return False
    made.add(digest)
    return True


def same_step(one, other):
    """Whether two makers ((path, entity), or the makers either side of an edge) are one step, or the same step of alike parts."""
    if one == other:
        return True
    if not one or not other or len(one) != len(other):
        return False
    if isinstance(one[0], tuple) or isinstance(other[0], tuple):
        if not (isinstance(one[0], tuple) and isinstance(other[0], tuple)):
            return False
        return any(all(same_step(a, b) for a, b in zip(one, turned)) for turned in (other, other[::-1]))
    if one[1:] != other[1:]:
        return False
    if _pending:
        _flush()
    return not _digests.get(one[0], set()).isdisjoint(_digests.get(other[0], ()))


def alike_paths(path):
    """The instance paths of every step that made the same shape as the step at `path`, itself first."""
    if _pending:
        _flush()
    made = _digests.get(path) or set()
    return [path, *(other for other, theirs in list(_digests.items()) if other != path and not made.isdisjoint(theirs))]


def paths_of(spec):
    """The instance paths of every step that made exactly this shape (alike_paths goes by step: a step that was run with other numbers made others too)."""
    if _pending:
        _flush()
    digest = spec_hash(spec)
    return [path for path, made in list(_digests.items()) if digest in made]


def _flush():
    """Hash what was registered since the last look (registration itself stays cheap: most specs are found by identity)."""
    with _lock:
        rows, _pending[:] = list(_pending), []
    for spec, record in rows:
        try:
            digest = spec_hash(spec)
        except (TypeError, ValueError, RecursionError):
            continue
        with _lock:
            new = _alike(digest, record['path'])
            old = _by_hash.get(digest)
            if old is not None and not record['path'].startswith(old['path'] + '.') and not record['path'].startswith(old['path'] + '['):
                if new:
                    _log.append((digest, {'path': record['path'], 'alike': True}))
                continue        # kept: the same call, a deeper one of its chain, or an alike part of another module (the first one stays)
            _by_hash[digest] = record
            _log.append((digest, record))


def export(since):
    """The records a worker process has not been sent: (rows, mark). `since` is the mark it was last sent (None: everything)."""
    global _epoch
    _flush()
    with _lock:
        if len(_log) > MAX_LOG:
            del _log[:len(_log) - MAX_LOG // 2]
            _epoch += 1
        epoch, count = _epoch, len(_log)
        if since is None or since[0] != epoch:
            return list(_log), (epoch, count), True
        return _log[since[1]:], (epoch, count), False


def load(rows, fresh):
    """In a worker process: the records the Studio process sent (export)."""
    with _lock:
        if fresh:
            _by_hash.clear()
            _digests.clear()
        for digest, record in rows:
            _alike(digest, record['path'])
            if not record.get('alike'):
                _by_hash[digest] = record


def register_results(results, path, operation, inputs=None):
    """register every solid and surface among an MT call's results (Datums, possibly in lists and records)."""
    sketch = _sketch_of(inputs) if inputs else None
    def visit(value, depth=0):
        if depth > 6:
            return
        kind = getattr(value, 'type', None)
        item = getattr(value, 'value', value)
        if kind in ('Solid', 'Surface') and isinstance(item, dict):
            spec = item.get('build')
            if not isinstance(spec, dict) and item.get('representation') in ('sphere', 'flat-capped cylinder'):
                from mtstudio.kernel.geometry_kernel import spec_of       # the plain primitives with no spec of their own: found by text
                spec = spec_of(item)
            if not isinstance(spec, dict):
                return
            record = {'path': _innermost(item, path), 'op': operation}
            if sketch:
                record.update(sketch)
            register(spec, record)
        elif isinstance(item, list):
            for child in item:
                visit(child, depth + 1)
        elif isinstance(item, dict) and kind == 'Record':
            for child in item.values():
                visit(child, depth + 1)
    for value in (results or {}).values():
        visit(value)


def register_trace(entries):
    """register the solids in replayed call-trace rows: a call answered from the reuse cache or the project's held results runs none of
    the calls inside it in this process, but its trace still lists each of them with its outputs (their build specs as plain copies, found
    by content hash) and its inputs (the sketch profile)."""
    for entry in entries or ():
        outputs, path = entry.get('outputs') if isinstance(entry, dict) else None, entry.get('instance_path') if isinstance(entry, dict) else None
        if not outputs or not isinstance(path, str):
            continue
        sketch = _sketch_of(entry.get('inputs') or {})
        stack = [outputs]
        while stack:
            value = stack.pop()
            if isinstance(value, dict):
                spec = value.get('build')
                if isinstance(spec, dict) and 'op' in spec and 'bounds' in value:
                    record = {'path': _innermost(value, path), 'op': entry.get('operation')}
                    if sketch:
                        record.update(sketch)
                    register(spec, record)
                    continue
                stack.extend(item for item in value.values() if isinstance(item, (dict, list)))
            elif isinstance(value, list):
                stack.extend(item for item in value if isinstance(item, (dict, list)))


def _innermost(item, path):
    """The deepest call that made a solid, from its own call chain (innermost first): a module handing back its fillet's solid may hand a
    copy of the spec (read back from the held results, or rebuilt), which only the solid's chain still ties to the fillet. The chain runs on after
    that: of `box`, `one`, `one_mate` in a file it is the mate that made the shape handed back, not the box, so the last call inside `path` is
    taken, then the last one inside that, and so on."""
    links = [link.get('instance_path') for link in item.get('mt_call_chain') or [] if isinstance(link, dict)]
    links = [link for link in links if isinstance(link, str)]
    while True:
        at = next((at for at in range(len(links) - 1, -1, -1) if links[at] != path and links[at].startswith((path + '.', path + '['))), None)
        if at is None:
            return path
        path, links = links[at], links[:at]


def _sketch_of(inputs):
    """The sketch a call drew from: its owner path and the entity names of the profile's segments, when an input is a sketch profile."""
    for value in inputs.values():
        item = getattr(value, 'value', value)
        if isinstance(item, dict) and item.get('loop_entities') and item.get('loops'):
            return {'sketch': item.get('owner'), 'loop_entities': item['loop_entities']}
    return None


def _record_of(spec, by_content=True):
    kept = _registry.get(id(spec))
    if kept is not None and kept[0] is spec:
        return kept[1]
    if not by_content:
        return None
    if _pending:
        _flush()
    if not _by_hash:
        return None
    try:
        return _by_hash.get(spec_hash(spec))
    except (TypeError, ValueError, RecursionError):
        return None


def known():
    """Whether any step is known here (a model built from MT in this process, or records a worker was sent)."""
    return bool(_registry or _by_hash or _pending)


def clear():
    global _epoch
    with _lock:
        _registry.clear()
        _pending.clear()
        _by_hash.clear()
        _digests.clear()
        _log.clear()
        _epoch += 1


# ---------------------------------------------------------------- faces of a shape, indexed for the walk
def _tshape_key(shape):
    from mtstudio.kernel.history_naming import _key
    return _key(shape)


class _Faces:
    """The faces of one spec's shape: by TShape, and in a coarse grid of their bounding boxes for the point lookups."""
    __slots__ = ('faces', 'by_key', 'boxes', 'grid', 'cell', 'low', 'classifiers', 'surfaces')

    def __init__(self, shape):
        from OCP.Bnd import Bnd_Box
        from OCP.BRepBndLib import BRepBndLib
        from OCP.TopAbs import TopAbs_FACE
        from OCP.TopExp import TopExp_Explorer
        from mtstudio.kernel.occ_compat import bbox_limits, occ_face
        self.faces, self.by_key, self.boxes = [], {}, []
        explorer = TopExp_Explorer(shape, TopAbs_FACE)
        while explorer.More():
            face = occ_face(explorer.Current())
            self.by_key.setdefault(_tshape_key(face), face)
            box = Bnd_Box()
            BRepBndLib.Add_s(face, box, False)
            if not box.IsVoid():
                self.faces.append(face)
                self.boxes.append(bbox_limits(box))
            explorer.Next()
        self.classifiers, self.surfaces = {}, {}
        if not self.boxes:
            self.grid, self.cell, self.low = {}, 1.0, (0.0, 0.0, 0.0)
            return
        low = tuple(min(b[i] for b in self.boxes) for i in range(3))
        high = tuple(max(b[i + 3] for b in self.boxes) for i in range(3))
        self.low = low
        self.cell = max(max(h - l for h, l in zip(high, low)) / 24.0, 1e-4)
        self.grid = {}
        for index, box in enumerate(self.boxes):
            span = [range(self._at(box[i] - TOLERANCE, i), self._at(box[i + 3] + TOLERANCE, i) + 1) for i in range(3)]
            if len(span[0]) * len(span[1]) * len(span[2]) > 4096:      # a huge face (a long skin): checked from every lookup
                self.grid.setdefault('all', []).append(index)
                continue
            for x in span[0]:
                for y in span[1]:
                    for z in span[2]:
                        self.grid.setdefault((x, y, z), []).append(index)

    def _at(self, value, axis):
        return int(math.floor((value - self.low[axis]) / self.cell))

    def near(self, point):
        cell = tuple(self._at(point[i], i) for i in range(3))
        for index in [*self.grid.get(cell, ()), *self.grid.get('all', ())]:
            box = self.boxes[index]
            if all(box[i] - TOLERANCE <= point[i] <= box[i + 3] + TOLERANCE for i in range(3)):
                yield index

    def holds(self, index, point, normal):
        try:
            return self._holds(index, point, normal)
        except Exception:        # Open CASCADE cannot evaluate this surface there (a degenerate patch): not this face
            return False

    def _holds(self, index, point, normal):
        """Whether face `index` lies on the surface through `point` with the same normal line and has `point` inside it (or on its edge)."""
        from OCP.IntTools import IntTools_FClass2d
        from OCP.GeomAPI import GeomAPI_ProjectPointOnSurf
        from OCP.TopAbs import TopAbs_OUT
        from OCP.gp import gp_Pnt, gp_Pnt2d
        face = self.faces[index]
        surface = self.surfaces.get(index)
        if surface is None:
            from OCP.BRep import BRep_Tool
            surface = self.surfaces[index] = BRep_Tool.Surface_s(face)
        projector = GeomAPI_ProjectPointOnSurf(gp_Pnt(*point), surface)
        if projector.NbPoints() == 0 or projector.LowerDistance() > TOLERANCE:
            return False
        u, v = projector.LowerDistanceParameters()
        if normal is not None:
            other = _normal_at(surface, u, v)
            if other is not None and abs(sum(a * b for a, b in zip(normal, other))) < 0.999:
                return False
        classifier = self.classifiers.get(index)
        if classifier is None:
            classifier = self.classifiers[index] = IntTools_FClass2d(face, 1e-7)
        return classifier.Perform(gp_Pnt2d(u, v)) != TopAbs_OUT


def _normal_at(surface, u, v):
    from OCP.GeomLProp import GeomLProp_SLProps
    props = GeomLProp_SLProps(surface, u, v, 1, 1e-9)
    if not props.IsNormalDefined():
        return None
    n = props.Normal()
    return (n.X(), n.Y(), n.Z())


def _inside_point(face):
    """A point inside a face (not on its edge) and the surface normal there: the UV grid point nearest the middle that is inside."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepTools import BRepTools
    from OCP.IntTools import IntTools_FClass2d
    from OCP.TopAbs import TopAbs_IN
    from OCP.gp import gp_Pnt2d
    u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
    surface = BRep_Tool.Surface_s(face)
    classifier = IntTools_FClass2d(face, 1e-7)
    try:
        return _inside_point_of(u0, u1, v0, v1, surface, classifier)
    except Exception:
        return None, None


def _inside_point_of(u0, u1, v0, v1, surface, classifier):
    from OCP.TopAbs import TopAbs_IN
    from OCP.gp import gp_Pnt2d
    for count in (3, 7, 15, 31):
        grid = [((i + 0.5) / count, (j + 0.5) / count) for i in range(count) for j in range(count)]
        grid.sort(key=lambda p: (p[0] - 0.5) ** 2 + (p[1] - 0.5) ** 2)
        for a, b in grid:
            u, v = u0 + a * (u1 - u0), v0 + b * (v1 - v0)
            if classifier.Perform(gp_Pnt2d(u, v)) == TopAbs_IN:
                p = surface.Value(u, v)
                return (p.X(), p.Y(), p.Z()), _normal_at(surface, u, v)
    return None, None


# ---------------------------------------------------------------- the walk
def _operands(spec):
    """The specs directly inside a spec (its operands), in a fixed order."""
    out = []
    def visit(value, depth):
        if isinstance(value, dict):
            if 'op' in value and depth:
                out.append(value)
                return
            for key in sorted(value):
                visit(value[key], depth + 1)
        elif isinstance(value, (list, tuple)):
            for item in value:
                visit(item, depth + 1)
    visit(spec, 0)
    return out


class _Walk:
    def __init__(self):
        self.faces = {}          # id(spec) -> _Faces or None (not a shape)
        self.held = []           # the specs looked at, so their ids stay theirs during the walk
        self.records = {}        # id(spec) -> its record or None

    def faces_of(self, spec):
        key = id(spec)
        if key not in self.faces:
            self.held.append(spec)
            try:
                from mtstudio.kernel.geometry_kernel import build_shape
                found = _Faces(build_shape(spec))
                self.faces[key] = found if found.faces else None
            except Exception:
                self.faces[key] = None
        return self.faces[key]

    def maker(self, spec, face, point, normal, depth=0):
        """The deepest spec under `spec` whose shape has `face` (a face of `spec`'s shape) and the face there."""
        if depth > 400:
            return spec, face
        key = _tshape_key(face)
        for operand in _operands(spec):
            found = self.faces_of(operand)
            if found is None:
                continue
            same = found.by_key.get(key)
            if same is not None:           # the operation kept the face as it was (perhaps moved): look further down from there
                there, there_normal = _inside_point(same)
                if there is not None:
                    return self.maker(operand, same, there, there_normal, depth + 1)
                return self.maker(operand, same, point, normal, depth + 1)
            if point is None:
                continue
            for index in found.near(point):
                if found.holds(index, point, normal):   # the operation cut, trimmed or merged a face of the operand
                    return self.maker(operand, found.faces[index], point, normal, depth + 1)
        return spec, face

    def record(self, spec, chain):
        """The record of the spec that made a face (by identity, else by its content hash: an operation may hand on a copy of its
        operand's spec), or of the nearest registered spec above it on `chain`."""
        for candidate in (spec, *reversed(chain)):
            key = id(candidate)
            if key not in self.records:
                self.records[key] = _record_of(candidate)
            if self.records[key] is not None:
                return self.records[key]
        return None


def _mesh_faces(shape, face_count):
    """The faces of a shape in the order of its preview mesh (geometry_mesh.solid_mesh: TopExp order, slivers left out)."""
    from OCP.BRep import BRep_Tool
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopLoc import TopLoc_Location
    from mtstudio.kernel.occ_compat import occ_face
    from mtstudio.kernel.geometry_mesh import _sliver
    faces, explorer = [], TopExp_Explorer(shape, TopAbs_FACE)
    while explorer.More():
        faces.append(occ_face(explorer.Current()))
        explorer.Next()
    if face_count is None or len(faces) == face_count:
        return faces
    meshed = [face for face in faces if BRep_Tool.Triangulation_s(face, TopLoc_Location()) is not None]
    return meshed if len(meshed) == face_count else [face for face in faces if not _sliver(face)]


def _chain_to(walk, root, target):
    """The specs from `root` down to `target` (by identity), for the nearest registered spec above an unregistered one."""
    path = []
    def visit(spec, depth):
        if spec is target:
            return True
        if depth > 400:
            return False
        for operand in _operands(spec):
            path.append(spec)
            if visit(operand, depth + 1):
                return True
            path.pop()
        return False
    visit(root, 0)
    return path


def face_sources(solid, face_count=None):
    """[{'path', 'op', 'sketch'?, 'entity'?}] for each face of `solid` (a solid or surface value with a build spec) in its preview
    mesh's face order; None for a face no registered call made (should not happen for a model built from MT)."""
    from mtstudio.kernel.geometry_kernel import build_shape, spec_of
    if face_count is None and isinstance(solid, dict) and solid.get('face_ends') is not None:
        face_count = len(solid['face_ends'])
    try:
        spec = spec_of(solid)
    except ValueError:      # a surface made whole by one call, with no build spec (a lofted skin, a planar panel): that call made every face
        return _own_maker(solid, face_count)
    walk = _Walk()
    shape = build_shape(spec)
    out = []
    chains = {}
    for face in _mesh_faces(shape, face_count):
        point, normal = _inside_point(face)
        maker, made = walk.maker(spec, face, point, normal)
        if id(maker) not in chains:
            chains[id(maker)] = _chain_to(walk, spec, maker) if maker is not spec else []
        record = walk.record(maker, chains[id(maker)])
        if record is None:
            out.append(None)
            continue
        row = {'path': record['path'], 'op': maker.get('op') or record.get('op')}
        if record.get('sketch') and maker.get('loops'):
            entity = _entity_of(maker, made, record)
            row['sketch'] = record['sketch']
            if entity:
                row['entity'] = entity
        out.append(row)
    return out


def _own_maker(value, face_count):
    chain = value.get('mt_call_chain') or [] if isinstance(value, dict) else []
    path = chain[0].get('instance_path') if chain else None
    if not path and isinstance(value, dict) and value.get('geometry_id'):
        path = value['geometry_id'].rsplit('.', 1)[0]
    count = face_count if face_count is not None else 1
    row = {'path': path, 'op': value.get('representation') or value.get('kind')} if path else None
    return [row] * count


def _entity_of(spec, face, record):
    """The sketch entity a face was swept from: the one profile segment whose middle lies on the face (a cap holds every segment: none)."""
    from mtstudio.kernel.geometry_kernel import _sketch_edge
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    names = record.get('loop_entities') or []
    loops = spec.get('loops') or []
    normal = spec.get('normal') or (0.0, 0.0, 1.0)
    holder = _Faces(face)
    found = set()
    for i, loop in enumerate(loops):
        for j, segment in enumerate(loop):
            try:
                curve = BRepAdaptor_Curve(_sketch_edge(segment, normal))
                p = curve.Value((curve.FirstParameter() + curve.LastParameter()) / 2)
            except Exception:
                continue
            if holder.faces and holder.holds(0, (p.X(), p.Y(), p.Z()), None):
                name = names[i][j] if i < len(names) and j < len(names[i]) else None
                found.add(name)
    found.discard(None)
    total = sum(len(loop) for loop in loops)
    if len(found) == 1 and total > 1:
        return found.pop()
    return None


def unattributed(solid):
    """How many faces of a solid name no MT step."""
    return sum(1 for row in face_sources(solid) if row is None)


# ---------------------------------------------------------------- the maker of one face or edge of a built shape (pick_memory)
_shapes: dict = {}          # id(shape) -> (shape, canonical text of its build spec): build_shape notes what it made
_parsed: dict = {}          # canonical text -> spec (parsed once)
_walks: dict = {}           # id(spec) -> (spec, _Walk, {face key: maker}, edge-to-faces map or None)
MAX_SHAPES = 4096


def note_shape(shape, key):
    """geometry_kernel.build_shape made `shape` from the spec whose canonical text is `key`."""
    if len(_shapes) >= MAX_SHAPES:
        for stale in list(_shapes)[:MAX_SHAPES // 4]:
            _shapes.pop(stale, None)
    _shapes[id(shape)] = (shape, key)


def _spec_of_shape(shape):
    found = _shapes.get(id(shape))
    if found is None or found[0] is not shape:
        return None
    spec = _parsed.get(found[1])
    if spec is None:
        if len(_parsed) >= 256:
            _parsed.pop(next(iter(_parsed)))
        spec = _parsed[found[1]] = json.loads(found[1])
    return spec


def maker_of(shape, sub, what='face'):
    """The step that made a face of `shape` ((path, entity)), or the steps of the two faces either side of an edge (a sorted tuple of
    those); None when it cannot be said (a shape not made by build_shape, or no MT step known in this process). Never raises."""
    try:
        if not known():
            return None
        spec = _spec_of_shape(shape)
        if spec is None:
            return None
        kept = _walks.get(id(spec))
        if kept is None or kept[0] is not spec:
            if len(_walks) >= 8:
                _walks.pop(next(iter(_walks)))
            kept = _walks[id(spec)] = [spec, _Walk(), {}, None]
        if what == 'face':
            return _face_maker(kept, sub)
        if kept[3] is None:
            from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
            from OCP.TopExp import TopExp
            from mtstudio.kernel.occ_compat import shape_ancestor_map
            owners = shape_ancestor_map()
            TopExp.MapShapesAndAncestors_s(shape, TopAbs_EDGE, TopAbs_FACE, owners)
            kept[3] = owners
        owners = kept[3]
        if not owners.Contains(sub):
            return None
        from mtstudio.kernel.occ_compat import occ_face
        makers = {_face_maker(kept, occ_face(face)) for face in owners.FindFromKey(sub)}
        makers.discard(None)
        return tuple(sorted(makers)) or None
    except Exception:
        return None


def sides_of(shape, sub, what='face'):
    """[(maker, side)] of a face, or of the faces either side of an edge: side is the way a flat face looks (top, left ...), '' for any other face.
    [] when it cannot be said. Never raises."""
    from mtstudio.harness.part_names import _facing
    from mtstudio.kernel.geometry_kernel import _face_normal
    try:
        if what == 'face':
            faces = [sub]
        elif what == 'vertex':      # a corner: the faces that meet in it
            from mtstudio.kernel.geometry_kernel import _unique_faces
            faces = [face for face in _unique_faces(shape) if _has_corner(face, sub)]
        else:
            from mtstudio.kernel.occ_compat import occ_face
            maker_of(shape, sub, what)      # finds the faces of every edge, once
            owners = _walks[id(_spec_of_shape(shape))][3]
            faces = [occ_face(face) for face in owners.FindFromKey(sub)]
            faces = [face for number, face in enumerate(faces) if not any(face.IsSame(other) for other in faces[:number])]
        out = []
        for face in faces:
            maker, normal = maker_of(shape, face), _face_normal(face)
            if maker is None:
                return []
            way = _facing(normal) if normal is not None else ''
            out.append((maker, '' if way == 'side' else way))
        return out
    except Exception:
        return []


def _has_corner(face, vertex):
    from OCP.TopAbs import TopAbs_VERTEX
    from OCP.TopExp import TopExp
    from mtstudio.kernel.occ_compat import indexed_map_of_shape
    corners = indexed_map_of_shape()
    TopExp.MapShapes_s(face, TopAbs_VERTEX, corners)
    return corners.Contains(vertex)


def fit_all(wanted, sides):
    """Whether the written (maker, side) parts and the sides of a face, edge or corner go together one to one, in any order."""
    left = list(sides)
    for one in wanted:
        match = next((other for other in left if alike(one, other)), None)
        if match is None:
            return False
        left.remove(match)
    return not left


def alike(wanted, found):
    """Whether a written (maker, side) fits a face's: the same step, and the same side when one is written."""
    return same_step(found[0], wanted[0]) and (not wanted[1] or wanted[1] == found[1])


def _face_maker(kept, face):
    spec, walk, memo = kept[0], kept[1], kept[2]
    key = _tshape_key(face)
    if key in memo:
        return memo[key]
    point, normal = _inside_point(face)
    maker, made = walk.maker(spec, face, point, normal)
    record = walk.record(maker, _chain_to(walk, spec, maker) if maker is not spec else [])
    found = None
    if record is not None:
        entity = _entity_of(maker, made, record) if record.get('sketch') and maker.get('loops') else None
        found = (record['path'], entity or '')
    memo[key] = found
    return found
