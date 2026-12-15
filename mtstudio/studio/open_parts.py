"""Large assemblies in the window (gap audit 2026-12-13, AS-150 and AS-151), kept in the assembly's descriptor:

  not_open ["wheel"];            the window opens without those components: they are not built (missing_parts.without)
  simplified_box ["frame"];      shown as one plain box; simplified_outline: the hull around it; simplified_outer: only what can be seen from outside

Only the window's own builds (`window`, set by the routes that open, edit and preview a model) leave anything out. A check, an export, a parts
list and an agent always build the whole assembly with every face, so no number is ever taken from a stand-in. A stand-in is an open mesh
(`stand_in` on the record): it can be selected, hidden and moved, but its faces are not the model's, so nothing can be picked on it.

  component.open      names: [component, ...]; open? (true)   or   only: [component, ...]
  component.simplify  name or names; as: box | outline | outer | full"""
from __future__ import annotations

import hashlib
import math
from contextlib import contextmanager
from contextvars import ContextVar

from mtstudio.kernel.mesh_origin import last_name, top_link

NOT_OPEN = 'not_open'
KINDS = {'box': 'a box', 'outline': 'its outline', 'outer': 'its outer faces'}
KEYS = {kind: f'simplified_{kind}' for kind in KINDS}
NAME_KEYS = (NOT_OPEN, *KEYS.values())
WINDOW: ContextVar[bool] = ContextVar('mt_window_build', default=False)
WHOLE = ContextVar('open_parts_whole', default=False)      # building every part after all (built_open)
_made: dict[str, dict] = {}      # what a stand-in was made from: its drawing, for the next build of the same shapes


@contextmanager
def window(on: bool = True):
    token = WINDOW.set(bool(on))
    try:
        yield
    finally:
        WINDOW.reset(token)


def _names(source: str, key: str) -> list[str]:
    from mtstudio.studio.studio_document import STRING, _read_block, _unquote
    if key not in source:
        return []
    try:
        return list(dict.fromkeys(_unquote(text) for text in STRING.findall(_read_block(source, 'descriptor').get(key) or '')))
    except ValueError:
        return []


def not_open(source: str) -> list[str]:
    return _names(source, NOT_OPEN)


def simplified(source: str) -> dict[str, str]:
    """{component: box | outline | outer}"""
    return {name: kind for kind, key in KEYS.items() for name in _names(source, key)}


# ------------------------------------------------------------------ AS-151: only the chosen components are built
def built_open(source: str, build) -> dict | None:
    """The workspace with the components that are not open left out, for the window only; None when every one is open."""
    if not WINDOW.get() or WHOLE.get():
        return None
    from mtstudio.studio.missing_parts import without
    from mtstudio.studio.studio_commands import _rows
    closed = not_open(source)
    closed = [name for name in closed if name in _rows(source)] if closed else []
    if not closed:
        return None
    def whole():      # what is open does not stand without the rest: the whole assembly opens, and the window says so
        token = WHOLE.set(True)
        try:
            result = build(source)
        finally:
            WHOLE.reset(token)
        return {**result, 'warnings': ['The parts that are open cannot be built without the others, so every part is shown', *(result.get('warnings') or [])]}
    try:
        text, more, loose = without(source, closed)
        result = build(text)
    except (ValueError, KeyError, StopIteration):
        return whole()
    if result.get('definition_only') or result.get('compilation_error') or not (result.get('wireframe') or {}).get('meshes'):
        return whole()
    said = f'{len(closed)} {"part is" if len(closed) == 1 else "parts are"} not open: {", ".join(closed)}' + \
        (f'. Not built with {"it" if len(closed) == 1 else "them"}: {", ".join(more)}' if more else '') + '. Checks and exports use the whole assembly'
    return {**result, 'source': source, 'not_open': {'parts': closed, 'with_them': more, 'mates': loose}, 'warnings': [said, *(result.get('warnings') or [])]}


def set_open(root, source: str, params: dict) -> tuple[str, str, dict]:
    from mtstudio.studio.studio_document import _store
    known, closed = _components(root, source), not_open(source)
    only = params.get('only')
    names = [str(name) for name in (only if only is not None else params.get('names') or ([params['name']] if params.get('name') else []))]
    _known(names, known)
    if only is not None:
        closed = [name for name in known if name not in names]
    elif not names:
        raise ValueError('Give names: the components to open or close, or only: the ones to open')
    elif params.get('open', True) in (False, 'false', 0):
        closed = [name for name in known if name in closed or name in names]
    else:
        closed = [name for name in known if name in closed and name not in names]
    if known and len(closed) == len(known):
        raise ValueError('Keep at least one part open')
    said = f'{len(known) - len(closed)} of {len(known)} parts are open' if closed else 'Every part is open'
    return _store(source, NOT_OPEN, closed), said, {NOT_OPEN: closed}


def set_simplified(root, source: str, params: dict) -> tuple[str, str, dict]:
    from mtstudio.studio.studio_document import _store
    kind = str(params.get('as') or 'full')
    if kind not in (*KINDS, 'full'):
        raise ValueError('Show it as: box, outline, outer or full')
    names = [str(name) for name in (params.get('names') or ([params['name']] if params.get('name') else []))]
    if not names:
        raise ValueError('Give name: the component to simplify')
    _known(names, _components(root, source))
    for each, key in KEYS.items():
        rows = [name for name in _names(source, key) if name not in names] + (names if each == kind else [])
        source = _store(source, key, rows)
    shown = f'shown as {KINDS[kind]}; checks and exports use the real part' if kind in KINDS else 'shown in full'
    return source, f'{", ".join(names)} {shown}', {'simplified': simplified(source)}


def _components(root, source: str) -> list[str]:
    """The parts and sub-assemblies put in this assembly, in build order."""
    from mtstudio.studio.assembly_mates import FASTENERS
    from mtstudio.studio.studio_commands import _with_outputs, list_modules
    rows = _with_outputs(root, list_modules(source))
    return [row['name'] for row in rows if row.get('part') or row['class'] == 'Geometry.Assembly.Component' or FASTENERS.match(row['class'])]


def _known(names, known) -> None:
    for name in names:
        if name not in known:
            raise ValueError(f"No component called '{name}'")


def parts_of(root, relative: str, source: str | None = None) -> dict:
    """The parts of an assembly and which are open, for the list to choose from before it is opened."""
    from mtstudio.studio.studio_library import source_path
    from mtstudio.language.mt_source_document import read_source
    from mtstudio.studio.studio_commands import list_modules
    text = source if source is not None else read_source(source_path(root, relative))
    classes = {row['name']: row['class'] for row in list_modules(text)}
    closed = set(not_open(text))
    return {'source_path': relative, 'parts': [{'name': name, 'class': classes[name], 'open': name not in closed} for name in _components(root, text)]}


def open_only(root, relative: str, names: list, page: str = '') -> dict:
    """Keep in the saved file which parts are open, for a file that is not open in a tab (one that is has its Components list for it)."""
    from mtstudio.language.mt_source_document import read_source
    from mtstudio.studio.open_files import open_elsewhere
    from mtstudio.studio.studio_library import source_path
    from mtstudio.studio.studio_source_editing import content_hash, save_source
    if open_elsewhere(relative, page):
        raise ValueError('This file is open in another window. Choose its open parts there, in the Components list')
    text = read_source(source_path(root, relative))
    changed, said, _ = set_open(root, text, {'only': list(names or [])})
    if changed != text:
        with window():
            save_source(root, relative, changed, content_hash(text))
    return {'source_path': relative, 'done': said, NOT_OPEN: not_open(changed)}


# ------------------------------------------------------------------ AS-150: a simplified drawing in place of the real faces
DROPPED = ('face_ends', 'representation', 'axis_start', 'axis_end', 'axis_length', 'radius', 'center', 'points', 'build', 'faces', 'edge_ends')


def simplify(wireframe: dict, source: str) -> dict:
    """The wireframe for the window, with the simplified components drawn as their stand-ins. Other builds get it as it is."""
    kinds = simplified(source) if WINDOW.get() and isinstance(wireframe, dict) else {}
    if not kinds:
        return wireframe
    groups, out = {}, []
    for mesh in wireframe.get('meshes') or []:
        link = top_link(mesh)
        kind = kinds.get(last_name((link or {}).get('instance_path')))
        if kind is None or not mesh.get('vertices') or not mesh.get('triangles'):
            out.append(mesh)
            continue
        groups.setdefault((str(link.get('instance_path')), kind), []).append((mesh, link))
    for (_, kind), rows in groups.items():
        out += _stand_in([mesh for mesh, _ in rows], rows[0][1], kind)
    return {**wireframe, 'meshes': out}


def _stand_in(meshes: list[dict], link: dict, kind: str) -> list[dict]:
    import numpy as np
    solid = [(np.asarray(mesh['vertices'], dtype=float), np.asarray(mesh['triangles'], dtype=int)) for mesh in meshes]
    digest = hashlib.sha256(kind.encode())
    for vertices, triangles in solid:
        digest.update(vertices.tobytes())
        digest.update(triangles.tobytes())
    key = digest.hexdigest()
    drawn = _made.get(key)
    if drawn is None:
        points = np.vstack([vertices for vertices, _ in solid])
        if kind == 'outer':
            drawn = _outer(solid)
        else:
            drawn = [(0, *(_box(points) if kind == 'box' else _hull(points)))]
        while len(_made) >= 64:
            _made.pop(next(iter(_made)))
        _made[key] = drawn
    return [_record(meshes[index], link, kind, vertices, triangles) for index, vertices, triangles in drawn]


def _record(mesh: dict, link: dict, kind: str, vertices: list, triangles: list) -> dict:
    chain = list(mesh.get('mt_call_chain') or [])
    chain = chain[next((index for index, row in enumerate(chain) if row.get('instance_path') == link.get('instance_path')), 0):]      # the component, not a step inside it
    low, high = ([pick(point[axis] for point in vertices) for axis in range(3)] for pick in (min, max))
    row = {key: value for key, value in mesh.items() if key not in DROPPED}
    row.update(vertices=vertices, triangles=triangles, bounds=[*low, *high], face_count=0, closed=False, kind='simplified', stand_in=kind,
               color=mesh.get('color') or '#9aa4ab', mt_call_chain=chain)
    if isinstance(mesh.get('provenance'), dict) and 'mt_call_chain' in mesh['provenance']:
        row['provenance'] = {**mesh['provenance'], 'mt_call_chain': chain}
    return row


def _listed(array, digits: int = 7) -> list:
    return array.round(digits).tolist()


def _flat(points, triangles):
    """Each triangle with corners of its own, so a flat face is drawn flat."""
    return _listed(points[triangles].reshape(-1, 3)), [[3 * i, 3 * i + 1, 3 * i + 2] for i in range(len(triangles))]


def _box(points):
    """The smaller of the box along the model's axes and the box along the part's own directions."""
    import numpy as np
    middle = points.mean(axis=0)
    best = None
    for axes in (np.eye(3), np.linalg.eigh(np.cov((points - middle).T))[1].T):
        along = (points - middle) @ axes.T
        low, high = along.min(axis=0), along.max(axis=0)
        size = float(np.prod(np.maximum(high - low, 1e-9)))
        if best is None or size < best[0] * 0.999:
            best = (size, axes, low, high)
    _, axes, low, high = best
    corners = np.array([[(low, high)[i][0], (low, high)[j][1], (low, high)[k][2]] for i in (0, 1) for j in (0, 1) for k in (0, 1)]) @ axes + middle
    faces = np.array([(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)])
    if np.linalg.det(axes) < 0:
        faces = faces[:, ::-1]
    return _flat(corners, faces)


def _hull(points):
    import numpy as np
    from scipy.spatial import ConvexHull, QhullError
    try:
        hull = ConvexHull(points)
    except QhullError:      # a flat body has no hull
        return _box(points)
    faces = hull.simplices.copy()
    a, b, c = (points[faces[:, i]] for i in range(3))
    turned = np.einsum('ij,ij->i', np.cross(b - a, c - a), hull.equations[:, :3]) < 0
    faces[turned] = faces[turned][:, ::-1]
    return _flat(points, faces)


PIXELS = 400
SIDES = [(x, y, z) for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) if (x, y, z) != (0, 0, 0)]


def _outer(solid):
    """The triangles that can be seen from any of 26 sides: a depth picture from each, and what lies at its front stays."""
    import numpy as np
    corners = np.concatenate([vertices[triangles] for vertices, triangles in solid])
    size = float(np.linalg.norm(corners.reshape(-1, 3).max(axis=0) - corners.reshape(-1, 3).min(axis=0))) or 1.0
    pixel = size / PIXELS
    # points all over each triangle, closer together than a pixel: along its longest side, and from that side up to the third corner
    sides = np.sqrt(((np.roll(corners, -1, axis=1) - corners) ** 2).sum(axis=2))
    first = sides.argmax(axis=1)
    corners = corners[np.arange(len(corners))[:, None], (first[:, None] + np.arange(3)) % 3]
    longest = sides.max(axis=1)
    height = np.linalg.norm(np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0]), axis=1) / np.maximum(longest, 1e-12)
    steps = lambda length: 2 ** np.ceil(np.log2(np.clip(length / pixel, 1, 4 * PIXELS))).astype(int)      # few different counts, so few groups
    cuts = np.stack([steps(longest), steps(height)], axis=1)
    points, owner = [], []
    for along, across in np.unique(cuts, axis=0):
        rows = np.nonzero((cuts == (along, across)).all(axis=1))[0]
        u, v = (grid.ravel() for grid in np.meshgrid((np.arange(along) + 0.5) / along, (np.arange(across) + 0.5) / across, indexing='ij'))
        weights = np.stack([(1 - v) * (1 - u), (1 - v) * u, v], axis=1)
        for start in range(0, len(rows), max(1, 2_000_000 // len(weights))):
            part = rows[start:start + max(1, 2_000_000 // len(weights))]
            points.append(np.einsum('wk,tkd->twd', weights, corners[part]).reshape(-1, 3).astype(np.float32))
            owner.append(np.repeat(part, len(weights)))
    points, owner = np.concatenate(points), np.concatenate(owner)
    seen = np.zeros(len(corners), dtype=bool)
    for side in SIDES:
        away = np.array(side, dtype=float) / math.sqrt(sum(v * v for v in side))
        right = np.cross(away, (0, 0, 1) if abs(away[2]) < 0.9 else (1, 0, 0))
        right /= np.linalg.norm(right)
        up = np.cross(right, away)
        column, line, depth = (points @ axis.astype(np.float32) for axis in (right, up, away))
        column, line = ((column - column.min()) / pixel).astype(int), ((line - line.min()) / pixel).astype(int)
        cell = column * (PIXELS + 2) * 2 + line
        front = np.full(int(cell.max()) + 1, np.inf, dtype=np.float32)
        np.minimum.at(front, cell, depth)
        seen[owner[depth <= front[cell] + 1.5 * pixel]] = True
    out, start = [], 0
    for index, (vertices, triangles) in enumerate(solid):
        keep = triangles[seen[start:start + len(triangles)]]
        start += len(triangles)
        if len(keep):
            used, back = np.unique(keep, return_inverse=True)
            out.append((index, _listed(vertices[used]), back.reshape(keep.shape).tolist()))
    return out


READ_COMMANDS = {}
EDIT_COMMANDS = {
    'component.open': ('Open this assembly with only some of its parts built in the window; checks and exports use the whole', 'names: [component, ...], open? (true) | only: [component, ...]', set_open),
    'component.simplify': ('Show a part or sub-assembly as a box, its outline or its outer faces; checks and exports use the real one', 'name | names: [...]; as: box | outline | outer | full', set_simplified)}
