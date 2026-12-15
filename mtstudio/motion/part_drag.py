"""Dragging a part in the 3D view through its mates, stopping at contact (audit AS-017, 2026-12-08). ui/src/partTriad.js is the view's side.

The Move (drag) triad moves or turns a part by a rigid move D (world, metres, from where the part is drawn now). What the part may do depends on what
places it, found from the mesh's call chain (the module that made it last):

  free     nothing mates it: it goes where it is dragged
  mates    a MateSet or Constrain made it: those solve the part's pose by the smallest move from where it starts, which is where it is drawn
           unless their `start` (Constrain) or `starts` (MateSet, 12 numbers per part) says otherwise. So the drag is written there: the start
           becomes the drag D times the part's move now T (the outermost rigid move of its build). The mate solves from there and the part
           lands at the nearest pose its mates allow: a part mated face to face slides and turns on the face, one on a shared axis turns about
           it and slides along it, a fully mated part does not move. Picks stay on the part as drawn (the kernel moves them with the start)
  explode  an Explode (ExplodeSolid) moved it last (audit AS-022 round 3): the triad edits that exploded step. The part slides and turns
           (the turn since 2026-12-09) and passes through others, as an exploded part does; letting go writes the step as a vector move (direction
           "vector", dx dy dz the way, distance how far), from where its mates put it, and a turn as the step's turn about the part's middle
  drive    a frame joint (RevoluteJoint, SliderJoint, Mate ...) made it: the drag turns and slides the joint, and the values are written in it, or in
           the parameters they read (joint_drag.py, gap audit AS-089)
  joint    it cannot be dragged (it is fixed, or the joint has no value of its own); why says so

Stop at contact: the moved parts are checked against every other shown part; pairs that already overlap as drawn (a cola inside its glass)
are left out. When the dragged pose runs into a part, the move is cut back (bisection on how far along the drag it goes, the parts' shapes
moved rigidly, no rebuild) to the last pose that is clear, and the answer says what it ran into.

  motion.drag_part   read: {kind, module, poses: {mesh id: 3 x 4}, matrix (the drag as allowed), fraction, stopped, contact}
  motion.drag_write  edit: write the drag into the MT (mates: their start; free: a MoveCopy after the part)
"""
from __future__ import annotations

import hashlib
import math
import re
from pathlib import Path

SOLVED = ('Geometry.Joints.MateSet', 'Geometry.Joints.Constrain')
EXPLODE = 'Geometry.Assembly.ExplodeSolid'
BISECTIONS = 10              # the stop is found to 1/1024 of the step it falls in
MAX_SAMPLES = 64             # poses checked along one drag before the bisection
_BASELINE: dict = {}         # source hash -> overlapping pairs as drawn (kept for the last few sources: a drag asks many times on one source)


def _np():
    import numpy as np
    return np


def _matrix(rows) -> list[list[float]]:
    """A 3 x 4 rigid move from [[...], [...], [...]] or 12 numbers; refused when it is not a rigid move."""
    values = [float(v) for row in rows for v in (row if isinstance(row, (list, tuple)) else [row])]
    if len(values) != 12 or not all(math.isfinite(v) for v in values):
        raise ValueError('matrix is a rigid move: 3 rows of 4 numbers (the turn, then the shift in metres)')
    m = [values[0:4], values[4:8], values[8:12]]
    np = _np()
    R = np.array([row[:3] for row in m])
    if float(np.max(np.abs(R @ R.T - np.eye(3)))) > 1e-6 or float(np.linalg.det(R)) < 0:
        raise ValueError('matrix must turn and shift only (no scale, no mirror)')
    return m


def compose(a, b) -> list[list[float]]:
    """a after b: x -> a(b(x)), both 3 x 4."""
    np = _np()
    A, B = np.vstack([np.array(a, float), [0, 0, 0, 1]]), np.vstack([np.array(b, float), [0, 0, 0, 1]])
    return [[float(v) for v in row] for row in (A @ B)[:3]]


IDENTITY = [[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0], [0.0, 0.0, 1.0, 0.0]]


def partway(m, s: float, centre) -> list[list[float]]:
    """The move `s` (0..1) of the way along m: the turn s times as far about the same axis, through `centre` (the part's middle), and the centre
    moved s of the way to where m takes it. partway(m, 1) is m, partway(m, 0) no move."""
    np = _np()
    R, t, c = np.array([row[:3] for row in m], float), np.array([row[3] for row in m], float), np.array(centre, float)
    skew = np.array([R[2][1] - R[1][2], R[0][2] - R[2][0], R[1][0] - R[0][1]])
    angle = math.atan2(float(np.linalg.norm(skew)) / 2, (float(np.trace(R)) - 1) / 2)
    if angle < 1e-12:
        Rs = np.eye(3)
    else:
        if float(np.linalg.norm(skew)) < 1e-9:     # half a turn: the axis is a column of R + I
            k = int(np.argmax(np.diag(R)))
            axis = (R + np.eye(3))[:, k]
        else:
            axis = skew
        axis = axis / np.linalg.norm(axis)
        a = angle * s
        K = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
        Rs = np.eye(3) + math.sin(a) * K + (1 - math.cos(a)) * K @ K
    moved = c + s * (R @ c + t - c)
    ts = moved - Rs @ c
    return [[float(Rs[i][0]), float(Rs[i][1]), float(Rs[i][2]), float(ts[i])] for i in range(3)]


def _modules(source):
    from mtstudio.studio.studio_commands import list_modules
    return {row['name']: row for row in list_modules(source) if not row.get('suppressed')}


def _maker(mesh: dict, modules: dict) -> tuple[str | None, str, int]:
    """(the module of this file that placed the mesh, its output port, the item index of a list output). The call chain lists the modules the
    output came through, not always in dataflow order (a joint that is a composite lists the part it moves first), so a mate in it wins, the
    one written last; else the first module of this file in it."""
    from mtstudio.studio.assembly_mates import is_mate
    steps = []
    for step in mesh.get('mt_call_chain') or []:
        parts = str(step.get('instance_path') or '').split('.')
        if len(parts) == 2 and parts[1] in modules:
            steps.append((parts[1], str(step.get('output_port') or '')))
    if not steps:
        return None, '', 0
    mates = [step for step in steps if is_mate(modules[step[0]])]
    name, port = max(mates, key=lambda step: modules[step[0]].get('line') or 0) if mates else steps[0]
    if port == 'solid' and any(other == (name, 'solids') for other in steps) and int(mesh.get('generated_index') or 0):
        port = 'solids'
    return name, port, int(mesh.get('generated_index') or 0)


def _fixed_in(source: str, mesh: dict, modules: dict) -> str | None:
    """The fixed part (the file's `fixed` list, or a Component grounded) the mesh comes from, or None."""
    from mtstudio.studio.studio_document import fixed_parts
    listed = set(fixed_parts(source))
    for step in mesh.get('mt_call_chain') or []:
        parts = str(step.get('instance_path') or '').split('.')
        name = parts[1] if len(parts) == 2 else ''
        row = modules.get(name)
        if row and (name in listed or (row.get('class') == 'Geometry.Assembly.Component' and str((row.get('bindings') or {}).get('grounded', '')).strip() == 'true')):
            return name
    return None


def _explode_in(mesh: dict, modules: dict) -> str | None:
    """The ExplodeSolid of this file in the mesh's call chain (the last written), or None."""
    found = []
    for step in mesh.get('mt_call_chain') or []:
        parts = str(step.get('instance_path') or '').split('.')
        row = modules.get(parts[1]) if len(parts) == 2 else None
        if row and row.get('class') == EXPLODE:
            found.append(parts[1])
    return max(found, key=lambda name: modules[name].get('line') or 0) if found else None


def placement(source: str, mesh: dict) -> dict:
    """What places the part a mesh shows: {kind: free | mates | joint, module, class, port (solid: Constrain, parts: MateSet), index (MateSet part)}."""
    from mtstudio.studio.assembly_mates import is_mate
    modules = _modules(source)
    name, port, index = _maker(mesh, modules)
    module = modules.get(name or '')
    if not module:
        return {'kind': 'free', 'module': None}
    cls = module.get('class') or ''
    exploded = _explode_in(mesh, modules)
    if exploded:        # an exploded step: the triad edits it (AS-022 round 3)
        return {'kind': 'explode', 'module': exploded, 'class': EXPLODE}
    fixed = _fixed_in(source, mesh, modules)
    if fixed:       # Fix on its row (audit AS-005): it stays where it is; Float frees it
        return {'kind': 'joint', 'module': fixed, 'class': modules[fixed].get('class') or '', 'why': f'{fixed} is fixed in place: Float it (its row menu) to move it'}
    if cls in SOLVED:
        bindings = module.get('bindings') or {}
        if cls == 'Geometry.Joints.Constrain':
            return {'kind': 'mates', 'module': name, 'class': cls, 'port': 'solid', 'index': None}
        from mtstudio.studio.studio_commands import _list_items
        items = _list_items(bindings.get('parts'))
        at = 0 if port == 'solid' else index
        if items is None or not 0 <= at < len(items):
            return {'kind': 'joint', 'module': name, 'class': cls, 'why': f'{name} lists its parts in a way a drag cannot edit ({bindings.get("parts")})'}
        return {'kind': 'mates', 'module': name, 'class': cls, 'port': 'parts', 'index': at}
    if is_mate(module):
        return {'kind': 'joint', 'module': name, 'class': cls}
    return {'kind': 'free', 'module': name, 'class': cls}


def _mesh(meshes, mesh_id):
    return next((mesh for mesh in meshes if str(mesh.get('id')) == str(mesh_id)), None)


def _own_move(mesh: dict) -> list[list[float]]:
    """The mate's own move S: the outermost rigid transform of the mesh's build (MateSet and Constrain end in one)."""
    build = mesh.get('build') or {}
    if isinstance(build, dict) and build.get('op') == 'transform' and isinstance(build.get('matrix'), list):
        return [[float(v) for v in row] for row in build['matrix']]
    return IDENTITY


def _number(v) -> str:
    """A number of a move in full: at 10 digits a 45 deg turn was no longer a rigid move to the kernel (2026-12-14). Noise below 1e-15 is 0."""
    v = float(v)
    return '0' if abs(v) < 1e-15 else str(int(v)) if v == int(v) and abs(v) < 1e15 else f'{v:.17g}' if float(f'{v:.15g}') != v else f'{v:.15g}'


def _list_text(m) -> str:
    return '[' + ', '.join(_number(v) for row in m for v in row) + ']'


def _with_start(root: Path, source: str, where: dict, move) -> str:
    """The mate with the part's start set to `move` (Constrain start; MateSet starts, the other parts' starts kept, or no move when there were none)."""
    from mtstudio.studio import studio_commands as sc
    if where['port'] == 'solid':
        return sc.edit_module(root, source, {'name': where['module'], 'bindings': {'start': _list_text(move)}})[0]
    row = sc._row(source, where['module'])
    count = len(sc._list_items(sc._binding_text(source, row, 'parts')) or [])
    before = sc._list_items(sc._binding_text(source, row, 'starts') or '[]') or []
    try:
        numbers = [float(v) for v in before]
    except ValueError:
        raise ValueError(f'{where["module"]}.starts is not a list of plain numbers: a drag cannot change it') from None
    if len(numbers) != 12 * count:
        numbers = [v for _ in range(count) for row_ in IDENTITY for v in row_]
    numbers[12 * where['index']:12 * where['index'] + 12] = [v for row_ in move for v in row_]
    return sc.edit_module(root, source, {'name': where['module'], 'bindings': {'starts': '[' + ', '.join(_number(v) for v in numbers) + ']'}})[0]


def _key(source: str) -> str:
    return hashlib.sha1(source.encode('utf-8')).hexdigest()


def _shapes(meshes) -> dict:
    from mtstudio.kernel.geometry_kernel import build_shape
    out = {}
    for mesh in meshes:
        if mesh.get('build'):
            try:
                out[str(mesh['id'])] = build_shape(mesh['build'])
            except Exception:
                continue
    return out


def _moved_shape(shape, m):
    from OCP.gp import gp_Trsf
    from OCP.TopLoc import TopLoc_Location
    trsf = gp_Trsf()
    trsf.SetValues(*[v for row in m for v in row])
    return shape.Moved(TopLoc_Location(trsf))


def _overlaps(moving: dict, still: dict, clearance: float = 0.0) -> list[dict]:
    """Rows of the pairs (a moving part, a part that stays) that run into each other."""
    from mtstudio.kernel.geometry_contact import contacts
    found = []
    for a, shape_a in moving.items():
        for b, shape_b in still.items():
            rows, _ = contacts([(a, shape_a), (b, shape_b)], clearance)
            found += [row for row in rows if row['state'] == 'overlap']
    return found


def _baseline(source: str, shapes: dict) -> set:
    key = _key(source)
    if key not in _BASELINE:
        from mtstudio.kernel.geometry_contact import contacts
        rows, _ = contacts(list(shapes.items()), 0.0)
        if len(_BASELINE) > 8:
            _BASELINE.clear()
        _BASELINE[key] = {frozenset((row['a'], row['b'])) for row in rows if row['state'] == 'overlap'}
    return _BASELINE[key]


def _thinnest(mesh) -> float:
    b = mesh.get('bounds') or [0, 0, 0, 0, 0, 0]
    return max(min(b[i + 3] - b[i] for i in range(3)), 0.0) or 0.01


def _travel(m, mesh) -> float:
    """How far the move m carries the furthest corner of the mesh's box."""
    b = mesh.get('bounds') or [0, 0, 0, 0, 0, 0]
    corners = [[b[0 + 3 * i], b[1 + 3 * j], b[2 + 3 * k]] for i in (0, 1) for j in (0, 1) for k in (0, 1)]
    return max(math.dist(p, [sum(m[r][c] * p[c] for c in range(3)) + m[r][3] for r in range(3)]) for p in corners)


def _centre(mesh) -> list[float]:
    b = mesh.get('bounds') or [0, 0, 0, 0, 0, 0]
    return [(b[i] + b[i + 3]) / 2 for i in range(3)]


def _followed(root, source, source_path, here, mesh, where, drag):
    """at(s): ({mesh: 3 x 4}, '') with the free part moved `s` of the way by its place and the model built, so that a part inside a sub-assembly that a mate of
    this file holds onto it (component.reach) comes along; (None, why) where that mate cannot be met. None when the file has no such mate."""
    from mtstudio.motion import assembly_study as study
    from mtstudio.motion.viewport import moved, rigid_fit
    from mtstudio.studio import studio_commands as sc
    if not any(row.get('class') == 'Geometry.Assembly.MateInside' for row in _modules(source).values()):
        return None

    def at(s):
        placed = place_after(root, source, where, partway(drag, s, _centre(mesh)))
        if not placed:
            return {}, ''
        built = study._build(root, source_path, sc.edit_module(root, source, {'name': placed[0], 'bindings': placed[1]})[0])
        poses = {}
        for first in here['meshes']:
            after = _mesh(built['meshes'], first.get('id'))
            fit = rigid_fit(first.get('vertices') or [], after.get('vertices') or []) if after else None
            if fit is None:
                return None, built['error'] or 'the mates cannot be met further on'
            if moved(fit):
                poses[str(first['id'])] = fit
        return poses, ''
    return at


def drag_part(root: Path, payload: dict) -> dict:
    """motion.drag_part: where the part goes when dragged by `matrix` (see the module docstring)."""
    from mtstudio.motion import assembly_study as study
    from mtstudio.motion.viewport import moved, rigid_fit
    params = payload.get('params') or {}
    source, source_path = payload['source'], payload['source_path']
    drag = _matrix(params.get('matrix') or [])
    from mtstudio.motion import linkage_drag      # a part its mates hold: the whole linkage goes with it, worked out from the mates (2026-12-14)
    from mtstudio.motion import inner_drag      # a part inside a sub-assembly that its own mates leave free: it moves in there, in this one place (AS-008)
    together = inner_drag.drag(root, source_path, source, params, drag) or linkage_drag.drag(root, source_path, source, params, drag)
    if together is not None:
        return together
    here = study._build(root, source_path, source)
    if not here['meshes']:
        return {'ok': False, 'error': here['error'] or 'The model does not build', 'poses': {}}
    mesh = _mesh(here['meshes'], params.get('mesh'))
    if mesh is None:
        return {'ok': False, 'error': f'No part {params.get("mesh")!r} in the 3D view', 'poses': {}}
    where = placement(source, mesh)
    joint, missing, led = None, '', None
    if where['kind'] == 'joint' and not where.get('why'):
        from mtstudio.motion import joint_drag
        joint = joint_drag.drag(root, source_path, source, here, mesh, _modules(source)[where['module']], drag)
        if isinstance(joint, str):
            joint, missing = None, joint
    if where['kind'] == 'joint' and not joint:
        why = where.get('why') or missing or (f'{where["module"]} ({where["class"].rsplit(".", 1)[-1]}) places it by its joint: turn or slide the joint in '
                                   'Assemble > Check > Drag parts instead')
        return {'ok': True, 'kind': 'joint', 'module': where['module'], 'poses': {}, 'matrix': IDENTITY, 'fraction': 0.0, 'stopped': True, 'contact': '', 'why': why}
    if where['kind'] == 'explode':      # the exploded part moves and turns as dragged, through the others (AS-022 round 3; the turn 2026-12-09)
        return {'ok': True, 'kind': 'explode', 'module': where['module'], 'poses': {str(mesh['id']): drag} if moved(drag) else {}, 'matrix': drag,
                'fraction': 1.0, 'stopped': False, 'contact': ''}
    if joint:
        _, poses, problem = joint['at'](1.0)
        if problem:
            return {'ok': False, 'error': problem, 'poses': {}}
        where = {**where, 'kind': 'drive'}
    elif where['kind'] == 'mates':
        trial = _with_start(root, source, where, compose(drag, _own_move(mesh)))
        built = study._build(root, source_path, trial)
        if not built['meshes']:
            return {'ok': False, 'error': built['error'] or 'The mates do not solve there', 'poses': {}}
        poses = {}
        for after in built['meshes']:
            first = _mesh(here['meshes'], after.get('id'))
            fit = rigid_fit(first.get('vertices') or [], after.get('vertices') or []) if first else None
            if fit and moved(fit):
                poses[str(after['id'])] = fit
    else:
        # a part drawn as several bodies, or a whole sub-assembly, goes as one: its place in the file moves them all
        whole = place_after(root, source, where, drag) is not None
        poses = {str(row['id']): drag for row in here['meshes'] if row is mesh or whole and _maker(row, _modules(source))[0] == where['module']} if moved(drag) else {}
        led = _followed(root, source, source_path, here, mesh, where, drag) if whole and poses else None
    shapes = _shapes(here['meshes'])
    meshes_by_id = {str(m['id']): m for m in here['meshes']}
    allowed, reach, middle_of, unmet = _baseline(source, shapes), 1.0, lambda key: _centre(mesh if where['kind'] == 'free' and poses.get(key) == drag else meshes_by_id[key]), ''
    if led:
        found, unmet = led(1.0)
        low, high = 0.0, 1.0
        while found is None and high - low > 1 / 64:
            middle = (low + high) / 2
            if led(middle)[0] is None:
                high = middle
            else:
                low = reach = middle
        if unmet:
            reach = low
            drag = partway(drag, reach, _centre(mesh))
            led = _followed(root, source, source_path, here, mesh, where, drag)
            found = led(1.0)[0] if reach else {}
        poses = {key: drag if _maker(meshes_by_id[key], _modules(source))[0] == where['module'] and key in poses else m for key, m in (found or {}).items()}
    still = {key: shape for key, shape in shapes.items() if key not in poses}

    def runs_into(s):
        there = joint['quick'](s) if joint else {key: partway(m, s, middle_of(key)) for key, m in poses.items()}
        moving = {key: _moved_shape(shapes[key], m) for key, m in there.items() if key in shapes}
        return [row for row in _overlaps(moving, still) if frozenset((row['a'], row['b'])) not in allowed]

    # along the way, not only at the end: a long drag would carry the part through a thin wall. Steps of at most half the thinnest part
    hits, fraction, low = [], 1.0, 0.0
    if poses:
        step = max(min((_thinnest(meshes_by_id[key]) for key in shapes), default=0.01) / 2, 1e-4)
        travel = max(_travel(m, meshes_by_id[key]) for key, m in poses.items())
        count = min(MAX_SAMPLES, max(1, math.ceil(travel / step)))
        for k in range(1, count + 1):
            hits = runs_into(k / count)
            if hits:
                high = k / count
                break
            low = k / count
    if hits:
        for _ in range(BISECTIONS):
            middle = (low + high) / 2
            if runs_into(middle):
                high = middle
            else:
                low = middle
        fraction = low
        poses = joint['at'](fraction)[1] if joint else led(fraction)[0] or {} if led else {key: partway(m, fraction, middle_of(key)) for key, m in poses.items()}
    label = lambda key: str((meshes_by_id.get(key) or {}).get('label') or key)
    contact = f'{label(hits[0]["a"])} runs into {label(hits[0]["b"])}' if hits else unmet.split(': ', 1)[-1].split('. ')[0] if unmet else ''
    allowed_move = drag if joint else partway(drag, fraction, _centre(mesh))      # a joint is written the same share of its values (fraction)
    # a free part whose drop goes into its own place bindings (AS-014): the view writes it with motion.drag_write, not a Move/Copy
    place = where['kind'] == 'free' and place_after(root, source, where, allowed_move) is not None
    return {'ok': True, 'kind': where['kind'], 'module': where.get('module'), 'poses': poses,
            'matrix': allowed_move, 'fraction': fraction, 'stopped': bool(hits or unmet), 'contact': contact, 'place': place,
            **({'values': joint['text']} if joint else {})}


def write_drag(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    """motion.drag_write: the drag as MT. A part its mates solve gets the move on its input (the mates solve from there); a free part a MoveCopy
    after it; a part on a frame joint is refused (Drag parts moves the joint)."""
    from mtstudio.motion import assembly_study as study
    drag = _matrix(params.get('matrix') or [])
    from mtstudio.motion import linkage_drag
    from mtstudio.motion import inner_drag
    together = inner_drag.write(root, params['source_path'], source, params, drag) or linkage_drag.write(root, params['source_path'], source, params, drag)
    if together is not None:
        return together
    from mtstudio.studio.mates_both_ways import closed, opened      # the rest rewrites one mate in the long form; a line is a line again after it
    changed, summary, extra = _write_one(root, opened(source), params, drag)
    return closed(root, params['source_path'], source, changed), summary, extra


def _write_one(root: Path, source: str, params: dict, drag) -> tuple[str, str, dict]:
    from mtstudio.motion import assembly_study as study
    here = study._build(root, params['source_path'], source)
    mesh = _mesh(here['meshes'], params.get('mesh'))
    if mesh is None:
        raise ValueError(f'No part {params.get("mesh")!r} in the 3D view')
    where = placement(source, mesh)
    if where['kind'] == 'joint' and not where.get('why'):
        from mtstudio.motion import joint_drag
        joint = joint_drag.drag(root, params['source_path'], source, here, mesh, _modules(source)[where['module']], drag)
        if isinstance(joint, dict):
            share = min(1.0, max(0.0, float(params.get('fraction') if params.get('fraction') is not None else 1.0)))
            changed, _, problem = joint['at'](share)
            if problem:
                raise ValueError(problem)
            return changed, f'Dragged {where["module"]}' + (f': {joint["text"]}' if share == 1.0 else ' to where it stops'), {'name': where['module']}
        if joint:
            raise ValueError(joint)
    if where['kind'] == 'joint':
        raise ValueError(where.get('why') or f'{where["module"]} places this part by its joint: drag the joint in Assemble > Check > Drag parts')
    if where['kind'] == 'explode':
        return _write_explode(root, source, params['source_path'], mesh, where['module'], drag)
    if where['kind'] == 'mates':
        changed = _with_start(root, source, where, compose(drag, _own_move(mesh)))
        word = 'start' if where['port'] == 'solid' else 'starts'
        return changed, f'Dragged the part through {where["module"]}: its mates solve from where it was dropped ({where["module"]}.{word})', {'name': where['module']}
    if not params.get('solid'):
        placed = _drag_into_place(root, source, where, drag)
        if placed:
            return placed
    from mtstudio.studio import studio_commands as sc
    solid = str(params.get('solid') or '').strip() or (f'{where["module"]}.solid' if where.get('module') else '')
    if not solid:
        raise ValueError('Which solid moves: give solid (module.port)')
    changed, summary, extra = sc.insert_module(root, source, {'class': 'Geometry.Operations.MoveCopy', 'bindings': {'solid': solid, 'matrix': _list_text(drag)}})
    return changed, summary, extra


_PLAIN = re.compile(r'^\s*([-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)\s*(mm|deg)?\s*$')


def _drag_into_place(root: Path, source: str, where: dict, drag) -> tuple[str, str, dict] | None:
    """A free component placed by its own bindings, or not placed yet, dragged by a turn about the vertical axis and a shift: the drag is written
    into its place bindings (placeDx ..., mtstudio/language/mt_place.py, audit AS-014), one statement per component, not a MoveCopy after it.
    None (the caller writes a MoveCopy) for a part placed by a PlaceSolid, a drag that tilts it, or a place written as an expression."""
    found = place_after(root, source, where, drag)
    if found is None:
        return None
    from mtstudio.studio import studio_commands as sc
    name, bindings = found
    changed = sc.edit_module(root, source, {'name': name, 'bindings': bindings})[0]
    return changed, f'Moved {name}: its place on the part ({", ".join(f"{k} = {v}" for k, v in bindings.items() if v is not None) or "back at the origin"})', {'name': name}


def place_after(root: Path, source: str, where: dict, drag) -> tuple[str, dict] | None:
    """(the component, its place bindings after the drag: {port: text, or None to take a zero one out}) when the drag of a free part can be
    written into its place bindings (see _drag_into_place), else None."""
    from mtstudio.language import mt_place
    from mtstudio.studio import studio_commands as sc
    from mtstudio.studio.assembly_mates import is_component
    from mtstudio.studio.component_node import placement_of
    name = where.get('module')
    module = _modules(source).get(name or '')
    if not module or not is_component(module):
        return None
    if not mt_place.placeable(sc._method(root, module['class'])):
        return None
    placer, texts = placement_of(source, name)
    if placer and placer != name:
        return None
    r = [row[:3] for row in drag]
    if abs(r[2][2] - 1) > 1e-9 or any(abs(v) > 1e-9 for v in (r[0][2], r[1][2], r[2][0], r[2][1])):
        return None
    now = {}
    for key in ('dx', 'dy', 'dz', 'angle'):
        found = _PLAIN.match(texts.get(key, '0'))
        if not found:
            return None
        now[key] = float(found[1])
    turn = math.degrees(math.atan2(r[1][0], r[0][0]))
    shift = [now['dx'] / 1000, now['dy'] / 1000, now['dz'] / 1000]
    moved = [sum(r[i][j] * shift[j] for j in range(3)) + drag[i][3] for i in range(3)]
    angle = (now['angle'] + turn + 180.0) % 360.0 - 180.0
    values = {'dx': moved[0] * 1000, 'dy': moved[1] * 1000, 'dz': moved[2] * 1000, 'angle': angle}
    bindings = {}
    for key, value in values.items():
        port = mt_place.FROM_PLACE_SOLID[key]
        value = round(value, 4) + 0.0      # a ten-thousandth of a mm or a degree
        if abs(value) < 1e-9:
            if port in (module.get('bindings') or {}):
                bindings[port] = None      # absent is 0
            continue
        bindings[port] = ('%.4f' % value).rstrip('0').rstrip('.') + (' deg' if key == 'angle' else ' mm')
    if not bindings:
        return None
    return name, bindings


def _rotation_of(turn: float, axis) -> list[list[float]]:
    """The 3 x 3 rotation by `turn` (rad) about the unit direction `axis` (Rodrigues)."""
    size = math.sqrt(sum(v * v for v in axis)) or 1.0
    x, y, z = (v / size for v in axis)
    c, s, t = math.cos(turn), math.sin(turn), 1.0 - math.cos(turn)
    return [[t * x * x + c, t * x * y - s * z, t * x * z + s * y], [t * x * y + s * z, t * y * y + c, t * y * z - s * x],
            [t * x * z - s * y, t * y * z + s * x, t * z * z + c]]


def axis_angle(r) -> tuple[float, list[float]]:
    """(angle in rad, 0 .. pi, unit axis) of a 3 x 3 rotation; (0, [0, 0, 1]) for none."""
    angle = math.acos(max(-1.0, min(1.0, (r[0][0] + r[1][1] + r[2][2] - 1.0) / 2.0)))
    if angle < 1e-9:
        return 0.0, [0.0, 0.0, 1.0]
    if math.pi - angle > 1e-6:
        axis = [r[2][1] - r[1][2], r[0][2] - r[2][0], r[1][0] - r[0][1]]
    else:                   # half a turn: the axis is the column of (R + I) / 2 with the largest diagonal
        k = max(range(3), key=lambda i: r[i][i])
        axis = [(r[i][k] + (1.0 if i == k else 0.0)) / 2.0 for i in range(3)]
    size = math.sqrt(sum(v * v for v in axis))
    return angle, [v / size for v in axis]


def _turn_now(bindings: dict) -> list[list[float]]:
    """The turn an exploded step has now (turn, turnNx, turnNy, turnNz as plain numbers), as a 3 x 3 rotation."""
    text = str(bindings.get('turn') or '0 deg').strip()
    found = re.fullmatch(r'([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)\s*(deg|rad)?', text)
    if not found:
        raise ValueError(f'The step turns by {text!r}, not a plain angle: set it in the panel to drag-turn it')
    turn = float(found[1]) * (1.0 if found[2] == 'rad' else math.pi / 180.0)
    axis = []
    for key, default in (('turnNx', 0.0), ('turnNy', 0.0), ('turnNz', 1.0)):
        try:
            axis.append(float(str(bindings.get(key, default)).strip()))
        except ValueError as error:
            raise ValueError(f'The step turn axis {key} is not a plain number: set it in the panel to drag-turn it') from error
    return _rotation_of(turn, axis)


def _write_explode(root: Path, source: str, source_path: str, mesh: dict, name: str, drag) -> tuple[str, str, dict]:
    """The exploded step `name` moved on by the drag (a 3 x 4 rigid move, m): written as direction "vector" with the way and distance of the
    whole explode move, which is where the part is now less where it is with no explode (one build of the model with this step's distance 0 and no
    turn) plus how far the drag carried its middle; a turn in the drag is added to the step's own turn (turn, turnNx, turnNy, turnNz: about the
    part's middle), so the ring of the triad writes a rotation in the step (audit AS-022, 2026-12-09)."""
    from mtstudio.motion import assembly_study as study
    from mtstudio.studio import studio_commands as sc
    middle = _centre(mesh)
    shift = [sum(drag[i][j] * middle[j] for j in range(3)) + drag[i][3] - middle[i] for i in range(3)]
    spin = [row[:3] for row in drag]
    turning = any(abs(spin[i][j] - (1.0 if i == j else 0.0)) > 1e-6 for i in range(3) for j in range(3))
    bindings_now = (_modules(source).get(name) or {}).get('bindings') or {}
    turned = {}
    if turning or 'turn' in bindings_now:
        before = _turn_now(bindings_now)
        total = [[sum(spin[i][k] * before[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
        angle, axis = axis_angle(total)
        turned = {'turn': f'{math.degrees(angle):.6g} deg', 'turnNx': f'{axis[0]:.6g}', 'turnNy': f'{axis[1]:.6g}', 'turnNz': f'{axis[2]:.6g}'}
    rest = sc.edit_module(root, source, {'name': name, 'bindings': {'direction': '"vector"', 'distance': '0 mm', **({'turn': '0 deg'} if turned else {})}})[0]
    home = _mesh(study._build(root, source_path, rest)['meshes'], mesh.get('id'))
    if home is None:
        raise ValueError(f'{name}: the part could not be found unexploded')
    total = [a - b + c for a, b, c in zip(_centre(mesh), _centre(home), shift)]
    length = math.sqrt(sum(v * v for v in total))
    if length < 1e-9:
        bindings = {'direction': '"vector"', 'distance': '0 mm'}
    else:
        bindings = {'direction': '"vector"', 'dx': f'{total[0] / length:.6g}', 'dy': f'{total[1] / length:.6g}', 'dz': f'{total[2] / length:.6g}',
                    'distance': f'{length * 1000:.6g} mm'}
    changed = sc.edit_module(root, source, {'name': name, 'bindings': {**bindings, **turned}})[0]
    said = f', turned {turned["turn"]}' if turned and turned['turn'] != '0 deg' else ''
    return changed, f'Exploded step {name}: {length * 1000:.4g} mm{said}', {'name': name}


def _freedoms(root: Path, payload: dict) -> dict:
    from mtstudio.motion.linkage import read_freedoms
    return read_freedoms(root, payload)


READ_COMMANDS = {
    'motion.drag_part': ('Where a part goes when dragged in the 3D view: through its mates (MateSet, Constrain), stopping where it runs into another part',
                         'mesh: id; matrix: 3 x 4 rigid move (m) from where it is drawn; from?: {mesh: 3 x 4}, where the parts were shown last; '
                         'contact?: false to let the parts pass through each other', drag_part),
    'motion.freedoms': ('What each part of the assembly can still do, counted from its mates: {part: {dof, held, slides, turns, text, by}}', '', _freedoms),
}
EDIT_COMMANDS = {
    'motion.drag_write': ('Write a drag of a part: a move of its input before its mates (they solve from there), or a MoveCopy after a free part',
                          'mesh: id; matrix: 3 x 4 rigid move (m); poses?: {mesh: 3 x 4} of all the parts as motion.drag_part showed them; '
                          'solid?: module.port (a free part)', write_drag),
}
