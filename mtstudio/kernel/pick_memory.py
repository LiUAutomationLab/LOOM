"""Picks that survive model changes: a remembered signature of what each pick named.

A pick in MT is a point (and the way the face or edge pointed there): Pick(x, y, z, dx, dy, dz). _nearest_shapes resolves it to the
nearest face or edge that points that way. When a parameter change moves that face farther than the search reaches, the pick used to
fail with "pick it again". Here every pick that resolves remembers a signature of what it named (kind of surface or curve, centre,
size, direction); when the same pick later finds nothing close enough, the candidates are compared with that signature and the one
that is clearly the same face or edge (same kind, same direction, nearest centre relative to the part, similar size, and clearly
better than the runner-up) is taken. The re-anchored picks of a build are listed in `REANCHORED` so the caller can say so.

A face is first looked for by its history name (history_naming: booleans and fillets name the faces they make from Open CASCADE's
Modified / Generated history, the same way on every rebuild): the one face that carries the remembered name is taken, and when a cut split
it into several the signature chooses among those. The signature alone is the fallback, for a face without a name (made by an operation
that does not report its history) or a name that no face carries any more. Edges are found by signature only.

Each pick also remembers its maker (kernel.face_provenance.maker_of): the MT step, and sketch entity, that made the face, or the steps of
the two faces either side of an edge. Makers survive any edit that keeps the step, so they settle what the geometry cannot: when an edit
changes the topology and the face nearest the pick now comes from another step (two holes swapped places, a new feature put a face
closer), `prefer` takes the face the remembered step made instead (and says so in REANCHORED); a pick out of reach is looked for among
that step's faces first. A pick whose step is gone, or a model not built from MT, behaves as before.

Round 4 PF-036 (2026-12-09): what the picks of a file remember is held with its project (`held`, held_results' `picks` store), so a restart
of the server does not forget it: the first build after a restart finds a pick that an edit made meanwhile moved out of reach by its
history name and maker, as the build before the restart would have. The history names themselves are worked out again by every build.
"""
from __future__ import annotations

import contextvars
import math
import threading
from contextlib import contextmanager

_lock = threading.Lock()
_memory: dict = {}
MAX_ENTRIES = 5000
REANCHORED = contextvars.ContextVar('mt_reanchored_picks', default=None)


def _key(what, point, facing):
    return (what, tuple(round(c, 7) for c in point), tuple(round(c, 3) for c in facing) if facing else None)


def signature(shape, what):
    """(kind, centre, size, normal) of a face (area; the outward normal of a flat face, else None) or edge (length, normal None)."""
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    props = GProp_GProps()
    if what == 'face':
        from OCP.BRepAdaptor import BRepAdaptor_Surface
        from mtstudio.kernel.geometry_kernel import _face_normal
        BRepGProp.SurfaceProperties_s(shape, props)
        kind, normal = int(BRepAdaptor_Surface(shape).GetType()), _face_normal(shape)
    else:
        from OCP.BRepAdaptor import BRepAdaptor_Curve
        BRepGProp.LinearProperties_s(shape, props)
        kind, normal = int(BRepAdaptor_Curve(shape).GetType()), None
    centre = props.CentreOfMass()
    return kind, (centre.X(), centre.Y(), centre.Z()), props.Mass(), normal


def _maker(shape, chosen, what):
    if shape is None:
        return None
    from mtstudio.kernel.face_provenance import maker_of
    return maker_of(shape, chosen, what)


def remember(what, point, facing, chosen, shape=None):
    """`shape` is the solid the pick was resolved on: with it the maker of the chosen face or edge is remembered too."""
    if len(chosen) != 1:
        return
    try:
        row = signature(chosen[0], what)
    except Exception:
        return
    from mtstudio.kernel import history_naming
    row = (*row, history_naming.name_of(chosen[0]) if what == 'face' else None, _maker(shape, chosen[0], what))
    with _lock:
        if len(_memory) >= MAX_ENTRIES:
            _memory.pop(next(iter(_memory)))
        _memory[_key(what, point, facing)] = row


def face_maker(text):
    """A face name written in the MT pick (Pick(..., "lid.pad#l2"), audit AS-010) as a maker: (path, entity)."""
    name = str(text or '').strip()
    if not name:
        return None
    path, _, entity = name.partition('#')
    return (path if path.startswith('make_output') else 'make_output.' + path, entity)


def maker_text(maker):
    """A maker (path, entity) as the face name written in the MT: the path below the model, and the sketch entity after #."""
    if not maker or not isinstance(maker, tuple) or not maker[0]:
        return ''
    path = maker[0][len('make_output.'):] if maker[0].startswith('make_output.') else maker[0]
    return path + (f'#{maker[1]}' if len(maker) > 1 and maker[1] else '')


def prefer(what, point, facing, picked, rows, shape, maker=None):
    """The pick resolved to `picked` (the nearest that points the right way). When the step that made what it named before is known and
    `picked` was made by another step, the candidate that step made (of `rows`: (distance, shape, way, aligned), however far, or a function
    giving them, asked only then) is taken
    instead: the topology changed under the pick. Otherwise `picked`."""
    if len(picked) != 1 or shape is None:
        return picked
    with _lock:
        known = _memory.get(_key(what, point, facing))
    maker = (known[5] if known and len(known) > 5 else None) or maker     # the memory, else the face name written in the pick (AS-010)
    if not maker or _maker(shape, picked[0], what) == maker:
        return picked
    same = _made_by(maker, rows() if callable(rows) else rows, shape, what, facing)
    if not same:
        return picked             # the step no longer makes such a face here: the nearest stands
    if len(same) > 1:             # the step made several (a counterbore, a pattern): the one most like what was picked
        chosen = _by_signature(what, known, same, None) or same[0][1]
    else:
        chosen = same[0][1]
    return [_found(what, point, chosen, 'maker')]


def _made_by(maker, rows, shape, what, facing):
    """The candidates the step made, nearest first; those pointing the remembered way when there are any (the way a far curved face
    points at its nearest spot says little, so a face the step made is not refused for it, but a flat face facing back is not taken)."""
    made = sorted((row for row in rows if _maker(shape, row[1], what) == maker), key=lambda row: row[0])
    aligned = [row for row in made if row[3]]
    return aligned if facing and aligned else made


def recall(what, point, facing, rows, diagonal):
    """The one candidate that is clearly what this pick named before, or None. `rows`: (distance, shape, way, aligned) of the candidates,
    and (when the pick's maker is known) `shape`, the solid they are on."""
    return recall_on(what, point, facing, rows, diagonal, None)


def recall_on(what, point, facing, rows, diagonal, shape):
    with _lock:
        known = _memory.get(_key(what, point, facing))
    if not known or not rows:
        return None
    name = known[4] if len(known) > 4 else None
    maker = known[5] if len(known) > 5 else None
    how = 'signature'
    if maker and shape is not None:   # the step that made it first: the face that step made, however far it moved
        made = _made_by(maker, rows, shape, what, facing)
        if len(made) == 1:
            return _found(what, point, made[0][1], 'maker')
        if made:
            rows, how, facing = made, 'maker and signature', None    # already narrowed to the step's faces, the right way round where it can be told
    if name:     # the history name first: the face that came from the one picked, however far it moved
        from mtstudio.kernel import history_naming
        named = [row for row in rows if (not facing or row[3]) and history_naming.name_of(row[1]) == name]
        if len(named) == 1:
            return _found(what, point, named[0][1], 'history')
        if named:          # a cut split it: the signature chooses among its pieces
            rows, how = named, 'history and signature'
    found = _by_signature(what, known, rows, facing, diagonal)
    return _found(what, point, found, how) if found is not None else None


def _by_signature(what, known, rows, facing, diagonal=None):
    """The candidate clearly most like the remembered one, or None when several are alike."""
    kind, centre, size, normal = known[:4]
    if diagonal is None:
        diagonal = max((math.dist(centre, signature(row[1], what)[1]) for row in rows), default=1.0) or 1.0
    scored = []
    for _, shape, _, aligned in rows:
        if facing and not aligned:
            continue
        try:
            other_kind, other_centre, other_size, other_normal = signature(shape, what)
        except Exception:
            continue
        if other_kind != kind or (normal and (not other_normal or sum(a * b for a, b in zip(normal, other_normal)) < 0.999)):
            continue   # another kind of face, or a flat face facing another way (the opposite side of the part)
        ratio = max(other_size, size) / max(min(other_size, size), 1e-15)
        gap = [b - a for a, b in zip(centre, other_centre)]
        along = abs(sum(g * n for g, n in zip(gap, normal))) if normal else 0.0
        sideways = math.sqrt(max(sum(g * g for g in gap) - along * along, 0.0))
        # a face pushed along its normal (a longer part) has moved, but not sideways: sideways drift counts ten times more
        score = (sideways + 0.1 * along) / max(diagonal, 1e-12) + 0.5 * math.log(ratio)
        scored.append((score, shape))
    if not scored:
        return None
    scored.sort(key=lambda row: row[0])
    best = scored[0]
    if len(scored) > 1 and (best[0] > 1.0 or scored[1][0] - best[0] < 0.05):   # several alike: only one clearly closer to what was picked is taken
        return None
    return best[1]


def _found(what, point, shape, how):
    found = REANCHORED.get()
    if found is not None:
        found.append({'what': what, 'point': list(point), 'by': how})
    return shape


def clear():
    with _lock:
        _memory.clear()
        _held_rows.clear()


def snapshot():
    with _lock:
        return dict(_memory)


def restore(entries):
    with _lock:
        _memory.clear()
        _memory.update(entries)


def changes(previous):
    with _lock:
        return {key: value for key, value in _memory.items() if previous.get(key) != value}


MAX_HELD = 2000      # remembered picks held per file
_held_rows: dict = {}   # (project store folder, file) -> the rows held for it, as last read or written by this process


@contextmanager
def held(relative):
    """Inside, a build of the library file `relative` (studio_library_workspace): what its picks remembered before (held in its project,
    read once per process) is known again, and what they remember now is held after. Nothing is held outside a project or with MT_HELD=0."""
    from mtstudio.language import held_results
    store = held_results.picks_store()
    if store is None:
        yield
        return
    key = f'picks|{relative}'
    place = (str(store.folder), key)
    with _lock:
        kept = _held_rows.get(place)
    if kept is None:          # read from the project once per process
        try:
            kept = store.get(key) or {}
        except Exception:
            kept = {}
        if not isinstance(kept, dict):
            kept = {}
        with _lock:
            _held_rows[place] = kept
    with _lock:
        for entry, row in kept.items():
            if entry not in _memory:
                _memory[entry] = row
        while len(_memory) > MAX_ENTRIES:
            _memory.pop(next(iter(_memory)))
    before = snapshot()
    try:
        yield
    finally:
        new = changes(before)
        if new:
            rows = {entry: row for entry, row in kept.items() if entry not in new}
            rows.update(new)
            while len(rows) > MAX_HELD:
                rows.pop(next(iter(rows)))
            with _lock:
                _held_rows[place] = rows
            try:
                store.put_later(key, rows)
            except Exception:
                pass


def merge(entries):
    with _lock:
        _memory.update(entries)
        while len(_memory) > MAX_ENTRIES:
            _memory.pop(next(iter(_memory)))
