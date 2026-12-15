"""Pick words: can clicks on faces be written as a selector rule (`top`, `normal:+z`) instead of as points?

The kernel's selector words narrow the faces first, and `at` then picks the nearest of what is left, so a word cannot sit beside a pick in
one field: the whole field is either picks or words. This module answers, for a list of directed picks on an operand solid, whether every
pick is named by exactly one word that matches that face and no other face of the operand now. It never changes the model: the dialog
offers the result as a choice, because a rule matches every face that fits it later too (`normal:+z` names two faces once a boss is added).

The operand is evaluated by swapping the model's outputs for it (`output Solid probe source steps.<module>.<port>;`), so it is exactly
the solid the operation will receive. Faces come from the mesh (`face_ends` says which triangles belong to which face), with the same rules
as the kernel's `_select_faces`.
"""
from __future__ import annotations

import math
import re
from pathlib import Path

from mtstudio.language.mt_source_document import mask, sections

OPERAND = re.compile(r'^[A-Za-z_]\w*\.[A-Za-z_]\w*$')
FACING = math.cos(math.radians(25))   # the same tolerance the kernel uses for a pick's direction
WORDS = ('top', 'bottom', 'normal:+z', 'normal:-z', 'normal:+x', 'normal:-x', 'normal:+y', 'normal:-y')   # the order they are offered in
MEANING = {'top': 'the highest face', 'bottom': 'the lowest face', 'normal:+z': 'every face that points up (+z)', 'normal:-z': 'every face that points down (-z)',
           'normal:+x': 'every face that points +x', 'normal:-x': 'every face that points -x', 'normal:+y': 'every face that points +y', 'normal:-y': 'every face that points -y'}
MAX_TRIANGLES = 60000


def probe_source(source: str, operand: str) -> str | None:
    """The model with its outputs replaced by one output, the operand; None when the model has no outputs section to replace."""
    section = next((row for row in sections(source) if row['name'] == 'methodSignature'), None)
    if not section:
        return None
    masked = mask(source)
    found = [m for m in re.finditer(r'\boutput\b[^;]*;', masked[:section['end']]) if m.start() > section['open']]
    if not found:
        return None
    out = source
    for match in reversed(found[1:]):
        out = out[:match.start()] + out[match.end():]
    first = found[0]
    return out[:first.start()] + f'output Solid probe source steps.{operand};' + out[first.end():]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _unit(v):
    size = math.sqrt(_dot(v, v))
    return None if size < 1e-18 else (v[0] / size, v[1] / size, v[2] / size)


def _distance_to_triangle(p, a, b, c) -> float:
    """Distance from a point to a triangle (the closest point, Ericson, Real-Time Collision Detection)."""
    ab, ac, ap = _sub(b, a), _sub(c, a), _sub(p, a)
    d1, d2 = _dot(ab, ap), _dot(ac, ap)
    if d1 <= 0 and d2 <= 0:
        closest = a
    else:
        bp = _sub(p, b)
        d3, d4 = _dot(ab, bp), _dot(ac, bp)
        if d3 >= 0 and d4 <= d3:
            closest = b
        else:
            vc = d1 * d4 - d3 * d2
            if vc <= 0 and d1 >= 0 and d3 <= 0:
                t = d1 / (d1 - d3)
                closest = tuple(a[i] + t * ab[i] for i in range(3))
            else:
                cp = _sub(p, c)
                d5, d6 = _dot(ab, cp), _dot(ac, cp)
                if d6 >= 0 and d5 <= d6:
                    closest = c
                else:
                    vb = d5 * d2 - d1 * d6
                    if vb <= 0 and d2 >= 0 and d6 <= 0:
                        t = d2 / (d2 - d6)
                        closest = tuple(a[i] + t * ac[i] for i in range(3))
                    else:
                        va = d3 * d6 - d5 * d4
                        if va <= 0 and (d4 - d3) >= 0 and (d5 - d6) >= 0:
                            t = (d4 - d3) / ((d4 - d3) + (d5 - d6))
                            closest = tuple(b[i] + t * (c[i] - b[i]) for i in range(3))
                        else:
                            total = 1.0 / (va + vb + vc)
                            v, w = vb * total, vc * total
                            closest = tuple(a[i] + ab[i] * v + ac[i] * w for i in range(3))
    return math.dist(p, closest)


def faces_of(mesh: dict) -> tuple[list[dict], float, float]:
    """One row per face of the mesh: its triangles, its planar normal (None when curved) and the height range of its points; and the
    height range of the whole solid."""
    vertices, triangles, ends = mesh['vertices'], mesh['triangles'], mesh['face_ends']
    faces, start = [], 0
    for end in ends:
        corners = [[tuple(vertices[i]) for i in triangles[t]] for t in range(start, end)]
        normals = [_unit(_cross(_sub(b, a), _sub(c, a))) for a, b, c in corners]
        first = next((n for n in normals if n), None)
        planar = first is not None and all(n is None or abs(_dot(n, first)) > 1 - 1e-5 and _dot(n, first) > 0 for n in normals)
        zs = [p[2] for tri in corners for p in tri]
        faces.append({'triangles': corners, 'normal': first if planar else None, 'low': min(zs), 'high': max(zs)})
        start = end
    zmin, zmax = min(f['low'] for f in faces), max(f['high'] for f in faces)
    return faces, zmin, zmax


def word_matches(word: str, face: dict, zmin: float, zmax: float) -> bool:
    tolerance = 1e-6 * max(1.0, abs(zmax - zmin))
    if word == 'top':
        return face['low'] >= zmax - tolerance
    if word == 'bottom':
        return face['high'] <= zmin + tolerance
    axis, sign = 'xyz'.index(word[-1]), 1 if word[-2] == '+' else -1
    return face['normal'] is not None and sign * face['normal'][axis] > 1 - 1e-6


def _operand_mesh(root: Path, source: str, source_path: str, operand: str) -> tuple[dict | None, str]:
    """The mesh of the solid `operand` (a `module.port`) evaluates to, or (None, why not)."""
    from mtstudio.studio.studio_source_editing import authored_workspace
    probe = probe_source(source, operand)
    if probe is None:
        return None, 'the model has no output to read the solid from'
    try:
        workspace = authored_workspace(root, source_path, probe)
    except Exception as error:   # a name the model does not have, or a solid that cannot be built
        return None, f'the solid could not be evaluated ({str(error)[:120]})'
    meshes = (workspace.get('wireframe') or {}).get('meshes') or []
    if workspace.get('compilation_error') or workspace.get('evaluation_error') or len(meshes) != 1 or not meshes[0].get('face_ends'):
        return None, 'the solid could not be evaluated'
    if len(meshes[0]['triangles']) > MAX_TRIANGLES:
        return None, 'the solid is too large to check'
    return meshes[0], ''


def pick_words(root: Path, source: str, source_path: str, params: dict) -> dict:
    """`params`: solid (a `module.port` expression of the operand) and picks [{point: [x, y, z], direction: [dx, dy, dz]}] in metres.
    Returns {words: [..], meanings: {word: text}} when every pick is named by one word, else {words: None, reason}."""
    operand = str(params.get('solid') or '').strip()
    picks = params.get('picks') or []
    if not OPERAND.match(operand) or operand.split('.')[0] in ('inputs', 'parameters', 'configuration', 'steps', 'algorithm'):
        return {'words': None, 'reason': 'the solid is not a plain module output'}
    if not picks:
        return {'words': None, 'reason': 'no picks'}
    mesh, reason = _operand_mesh(root, source, source_path, operand)
    if mesh is None:
        return {'words': None, 'reason': reason}
    faces, zmin, zmax = faces_of(mesh)
    low, high = [min(v[i] for v in mesh['vertices']) for i in range(3)], [max(v[i] for v in mesh['vertices']) for i in range(3)]
    reach = 0.05 * math.dist(low, high)
    chosen: list[str] = []
    for pick in picks:
        point, direction = tuple(pick['point']), _unit(tuple(pick['direction']))
        if direction is None:
            return {'words': None, 'reason': 'a pick has no direction'}
        best, nearest = math.inf, None
        for index, face in enumerate(faces):
            if face['normal'] is None or abs(_dot(face['normal'], direction)) < FACING:
                continue
            distance = min(_distance_to_triangle(point, *tri) for tri in face['triangles'])
            if distance < best:
                best, nearest = distance, index
        if nearest is None or best > reach:
            return {'words': None, 'reason': 'a pick is not on a flat face of this solid'}
        named = next((word for word in WORDS if [i for i, face in enumerate(faces) if word_matches(word, face, zmin, zmax)] == [nearest]), None)
        if named is None:
            return {'words': None, 'reason': 'no selector word names that face and no other'}
        if named not in chosen:
            chosen.append(named)
    return {'words': chosen, 'meanings': {word: MEANING[word] for word in chosen}}


# ----- edges: an edge is named by the two faces it joins -----
# The kernel has no words for edges (it finds an edge from a point), and a point moves when a dimension changes. The faces' own words do not, so an
# edge is written as the faces it lies between, `plate.solid[edge:top/normal:-y]`: the edge where the top face meets the faces that point -y. The
# name is accepted when the edges shared by those two sets of faces are that one straight edge and nothing else, now; like a face rule it names
# every such edge later too.
EDGE = 'edge:'
CORNER = 'corner:'
EDGE_WORDS = WORDS + ('vertical', 'horizontal', 'curved')   # the words that can name a face for an edge or a corner: 'curved' is a hole's wall or a fillet
_QUANTUM = 1e7   # mesh points are the same point when they agree to 0.1 micrometre (metres)
SMOOTH = math.cos(math.radians(35))   # two segments continue each other (one edge) when the line turns by less than this


def edge_word(word: str) -> tuple[str, str] | None:
    """`edge:top/normal:-y` as ('top', 'normal:-y'); None when it is not written that way."""
    found = re.fullmatch(r'edge:([a-z:+\-]+)/([a-z:+\-]+)', word or '')
    return (found.group(1), found.group(2)) if found else None


def corner_word(word: str) -> tuple[str, str, str] | None:
    """`corner:top/normal:-x/normal:-y` as ('top', 'normal:-x', 'normal:-y'); None when it is not written that way."""
    found = re.fullmatch(r'corner:([a-z:+\-]+)/([a-z:+\-]+)/([a-z:+\-]+)', word or '')
    return found.groups() if found else None


def face_matches(word: str, face: dict, zmin: float, zmax: float) -> bool:
    """Does a face selector word match a face of the mesh: the kernel's rules, as the knowledge index reads them."""
    if word == 'all':
        return True
    if word == 'planar':
        return face['normal'] is not None
    if word == 'curved':
        return face['normal'] is None
    if word == 'vertical':
        return face['normal'] is not None and abs(face['normal'][2]) < 1e-6
    if word == 'horizontal':
        return face['normal'] is not None and abs(face['normal'][2]) > 1 - 1e-6
    return word_matches(word, face, zmin, zmax)


def _key(point) -> tuple:
    return tuple(round(c * _QUANTUM) for c in point)


def _point(key) -> tuple:
    return tuple(c / _QUANTUM for c in key)


def boundary_edges(faces: list[dict]) -> dict:
    """{(key, key): {face indexes}} for every segment on the boundary of a face (one used by a single triangle of that face)."""
    found: dict = {}
    for index, face in enumerate(faces):
        uses: dict = {}
        for triangle in face['triangles']:
            keys = [_key(p) for p in triangle]
            for a, b in ((0, 1), (1, 2), (2, 0)):
                if keys[a] != keys[b]:
                    edge = tuple(sorted((keys[a], keys[b])))
                    uses[edge] = uses.get(edge, 0) + 1
        for edge, count in uses.items():
            if count == 1:
                found.setdefault(edge, set()).add(index)
    return found


def shared_edges(edges: dict, one: set, other: set) -> set:
    """The segments that lie between a face of `one` and a different face of `other`."""
    out = set()
    for edge, who in edges.items():
        if len(who) == 2:
            i, j = sorted(who)
            if (i in one and j in other) or (j in one and i in other):
                out.add(edge)
    return out


def runs(segments: set) -> list[set]:
    """Group segments into edges: segments that share an end and continue each other (the line turns by under 35 degrees) are one edge, so a straight
    edge the mesh cut into pieces is one, a hole's rim (many short segments) is one loop, and the four edges round a box top stay four."""
    items = list(segments)
    direction = []
    for first, second in items:
        direction.append(_unit(_sub(_point(second), _point(first))))
    parent = list(range(len(items)))

    def root(k):
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k
    at_end: dict = {}
    for k, edge in enumerate(items):
        for key in edge:
            at_end.setdefault(key, []).append(k)
    for ks in at_end.values():
        for x in range(len(ks)):
            for y in range(x + 1, len(ks)):
                a, b = direction[ks[x]], direction[ks[y]]
                if a is not None and b is not None and abs(_dot(a, b)) >= SMOOTH:
                    parent[root(ks[x])] = root(ks[y])
    groups: dict = {}
    for k, edge in enumerate(items):
        groups.setdefault(root(k), set()).add(edge)
    return list(groups.values())


def _distance_to_segment(p, a, b) -> float:
    ab = _sub(b, a)
    size = _dot(ab, ab)
    t = 0.0 if size == 0 else max(0.0, min(1.0, _dot(_sub(p, a), ab) / size))
    return math.dist(p, tuple(a[i] + t * ab[i] for i in range(3)))


def pick_edge_words(root: Path, source: str, source_path: str, params: dict) -> dict:
    """`params`: solid (`module.port`) and picks [{point: [x, y, z]}] in metres, each on an edge of that solid.
    Returns {words: ['edge:top/normal:-y', ...], meanings} when every pick is an edge (straight, or round like a hole's rim) between faces that a pair of
    face words names alone, else {words: None, reason}."""
    operand = str(params.get('solid') or '').strip()
    picks = params.get('picks') or []
    if not OPERAND.match(operand) or operand.split('.')[0] in ('inputs', 'parameters', 'configuration', 'steps', 'algorithm'):
        return {'words': None, 'reason': 'the solid is not a plain module output'}
    if not picks:
        return {'words': None, 'reason': 'no picks'}
    mesh, reason = _operand_mesh(root, source, source_path, operand)
    if mesh is None:
        return {'words': None, 'reason': reason}
    faces, zmin, zmax = faces_of(mesh)
    low, high = [min(v[i] for v in mesh['vertices']) for i in range(3)], [max(v[i] for v in mesh['vertices']) for i in range(3)]
    reach = 0.02 * math.dist(low, high)
    edges = boundary_edges(faces)
    between = {edge for edge, who in edges.items() if len(who) == 2}
    groups = runs(between)
    matching = {word: {k for k, face in enumerate(faces) if face_matches(word, face, zmin, zmax)} for word in EDGE_WORDS}
    chosen: list[str] = []
    for pick in picks:
        point = tuple(pick['point'])
        nearest, best = None, math.inf
        for edge in between:
            distance = _distance_to_segment(point, _point(edge[0]), _point(edge[1]))
            if distance < best:
                best, nearest = distance, edge
        if nearest is None or best > reach:
            return {'words': None, 'reason': 'a pick is not on an edge between two faces of this solid'}
        run = next(group for group in groups if nearest in group)
        pairs = {tuple(sorted(edges[edge])) for edge in run}
        named = None
        for position, first in enumerate(EDGE_WORDS):
            for second in EDGE_WORDS[position + 1:]:
                one, other = matching[first], matching[second]
                # the faces the edge runs between (more than one pair when a round face is cut in two by its seam) must all be covered
                if not all((i in one and j in other) or (j in one and i in other) for i, j in pairs):
                    continue
                if shared_edges(edges, one, other) == run:
                    named = f'{EDGE}{first}/{second}'
                    break
            if named:
                break
        if named is None:
            return {'words': None, 'reason': 'no pair of face words names that edge and no other'}
        if named not in chosen:
            chosen.append(named)
    return {'words': chosen, 'meanings': {word: f'the edge where {edge_word(word)[0]} meets {edge_word(word)[1]}' for word in chosen}}


# ----- corners: a corner is named by the three faces that meet there -----
# `plate.solid[corner:top/normal:-x/normal:-y]`: the corner where the top face and a -x face and a -y face meet. Accepted when exactly that one corner
# is where faces of those three words meet, now.

def corners_of(faces: list[dict]) -> dict:
    """{point key: {face indexes whose boundary passes through it}}."""
    found: dict = {}
    for edge, who in boundary_edges(faces).items():
        for key in edge:
            found.setdefault(key, set()).update(who)
    return found


def corners_named(incident: dict, one: set, two: set, three: set) -> set:
    """The corners where a face of each of the three sets (three different faces) meet."""
    out = set()
    for key, there in incident.items():
        if len(there) < 3:
            continue
        a, b, c = [x for x in there if x in one], [x for x in there if x in two], [x for x in there if x in three]
        if any(len({x, y, z}) == 3 for x in a for y in b for z in c):
            out.add(key)
    return out


def pick_corner_words(root: Path, source: str, source_path: str, params: dict) -> dict:
    """`params`: solid (`module.port`) and picks [{point: [x, y, z]}] in metres, each on a corner of that solid.
    Returns {words: ['corner:top/normal:-x/normal:-y', ...], meanings} when every pick is a corner where three faces meet that a triple of face words
    names alone, else {words: None, reason}."""
    import itertools
    operand = str(params.get('solid') or '').strip()
    picks = params.get('picks') or []
    if not OPERAND.match(operand) or operand.split('.')[0] in ('inputs', 'parameters', 'configuration', 'steps', 'algorithm'):
        return {'words': None, 'reason': 'the solid is not a plain module output'}
    if not picks:
        return {'words': None, 'reason': 'no picks'}
    mesh, reason = _operand_mesh(root, source, source_path, operand)
    if mesh is None:
        return {'words': None, 'reason': reason}
    faces, zmin, zmax = faces_of(mesh)
    low, high = [min(v[i] for v in mesh['vertices']) for i in range(3)], [max(v[i] for v in mesh['vertices']) for i in range(3)]
    reach = 0.02 * math.dist(low, high)
    incident = corners_of(faces)
    real = {key: there for key, there in incident.items() if len(there) >= 3}
    matching = {word: {k for k, face in enumerate(faces) if face_matches(word, face, zmin, zmax)} for word in EDGE_WORDS}
    chosen: list[str] = []
    for pick in picks:
        point = tuple(pick['point'])
        nearest = min(real, key=lambda key: math.dist(point, _point(key)), default=None)
        if nearest is None or math.dist(point, _point(nearest)) > reach:
            return {'words': None, 'reason': 'a pick is not on a corner where three faces of this solid meet'}
        named = None
        for first, second, third in itertools.combinations(EDGE_WORDS, 3):
            if corners_named(real, matching[first], matching[second], matching[third]) == {nearest}:
                named = f'{CORNER}{first}/{second}/{third}'
                break
        if named is None:
            return {'words': None, 'reason': 'no three face words name that corner and no other'}
        if named not in chosen:
            chosen.append(named)
    return {'words': chosen, 'meanings': {word: 'the corner where ' + ', '.join(corner_word(word)) + ' meet' for word in chosen}}
