"""A spot, circle, line or arrow drawn on the 3D view, in words: the face under it, where it is, how big, and how far from the edges.

POST /api/library/mark {source_path, source, mesh_id, shape, points, part, face?} -> {found, face, about, centre_mm, across_mm, length_mm, way, edges, part, feature}

`points` are where the mark lies on the body, in metres and model axes, with the way the face points at the first: {centre, direction, rim: [...]} as the view
measured them. The face gets the name part_names gives it (armrestPadLeft.top: the step that made it, and the way it faces), which is the name a mate line keeps, not
its number in the mesh: it means the same face after a rebuild. `face` asks for that face again in a changed model: `found` is false when it is gone or no longer
under the mark, and the person marks it again.
"""
from __future__ import annotations

import math
import re
from pathlib import Path

from mtstudio.studio.studio_pick_words import _distance_to_segment, _distance_to_triangle, _dot, _point, _sub, _unit, boundary_edges, faces_of

SHAPES = ('spot', 'circle', 'line', 'arrow')
SIDE_WORDS = {'top', 'bottom', 'front', 'back', 'left', 'right'}
WAYS = (('right (+X)', 'left (-X)'), ('back (+Y)', 'front (-Y)'), ('up (+Z)', 'down (-Z)'))
MAX_TRIANGLES = 200_000
OFF_MM = 0.5          # how far a mark may lie off its face, along the face, before it counts as gone


def _triple(value):
    if not isinstance(value, (list, tuple)) or len(value) != 3 or not all(isinstance(v, (int, float)) and math.isfinite(v) for v in value):
        raise ValueError('A place on the model is three numbers')
    return tuple(float(v) for v in value)


def _mm(value) -> float:
    return round(value * 1000, 1)


def _names(mesh, wireframe) -> list[dict]:
    """part_names' rows of the body's faces ([] when it cannot be named: an imported body)."""
    from mtstudio.harness import part_names
    from mtstudio.studio.studio_face_makers import _registered
    try:
        _registered(wireframe.get('program_trace'))
        return part_names.name_faces(mesh, steps=part_names.steps_of({'wireframe': wireframe}))
    except Exception:   # noqa: BLE001  (a name is a help: the mark still says the body and the place)
        return []


def _off(point, face) -> float:
    return min(_distance_to_triangle(point, *triangle) for triangle in face['triangles'])


def _row_of(faces, rows) -> dict:
    """{index in the mesh: the named row}: each row has a point inside its face, so the nearest face of the mesh is that face."""
    out = {}
    for row in rows:
        point = tuple(v / 1000 for v in row['point'])
        best = min(range(len(faces)), key=lambda i: (_off(point, faces[i]), -abs(_dot(faces[i]['normal'], row['normal'])) if faces[i]['normal'] else 0))
        out.setdefault(best, row)
    return out


def _size(face) -> str:
    """'flat, 82 x 240 mm' or 'curved, 40 x 40 x 720 mm'."""
    points = [p for triangle in face['triangles'] for p in triangle]
    spans = sorted((_mm(max(p[k] for p in points) - min(p[k] for p in points)) for k in range(3)))
    flat = face['normal'] is not None
    return ('flat, ' if flat else 'curved, ') + ' x '.join(f'{v:g}' for v in spans if v > 0.05) + ' mm'


def _edges(faces, index, rows, centre) -> list[dict]:
    """The two nearest edges of the face, by the side they are on: 'front edge', 'left edge'."""
    near: dict = {}
    for edge, who in boundary_edges(faces).items():
        if index not in who:
            continue
        other = next((i for i in who if i != index), None)
        role = (rows.get(other) or {}).get('role') or ''
        name = f'{role} edge' if role in SIDE_WORDS else 'edge of the hole' if role == 'wall' else 'edge'
        distance = _distance_to_segment(centre, _point(edge[0]), _point(edge[1]))
        near[name] = min(distance, near.get(name, math.inf))
    return [{'name': name, 'mm': _mm(distance)} for name, distance in sorted(near.items(), key=lambda row: row[1])[:2]]


def _way(start, end) -> str:
    move = _sub(end, start)
    k = max(range(3), key=lambda i: abs(move[i]))
    return WAYS[k][move[k] < 0] if abs(move[k]) > 1e-6 else ''


def _onto(face, points, expected: bool):
    """The points on the face, moved along its normal when the face moved with a change of size; None when they are not over it any more."""
    if not expected or face['normal'] is None:
        return points if not expected or _off(points[0], face) * 1000 <= OFF_MM else None
    normal, corner = face['normal'], face['triangles'][0][0]
    moved = [tuple(p[i] - _dot(_sub(p, corner), normal) * normal[i] for i in range(3)) for p in points]
    return moved if _off(moved[0], face) * 1000 <= OFF_MM else None


def _limit(source: str, part: str, bodies: int, owner: str) -> tuple[str, bool]:
    """What "change only this" holds the job to: the part; or, in a file that draws one body, the step that made the marked face."""
    from mtstudio.studio.studio_commands import list_modules
    steps = {row['name'] for row in list_modules(source)}
    if bodies == 1 and owner in steps:
        return owner, True
    return (part, False) if part in steps else (owner, True) if owner in steps else ('', False)


def describe(root, payload: dict) -> dict:
    from mtstudio.studio.studio_source_editing import authored_workspace
    path, mesh_id, shape = str(payload.get('source_path') or ''), str(payload.get('mesh_id') or ''), payload.get('shape')
    if not path or not mesh_id or shape not in SHAPES:
        raise ValueError('Give source_path, mesh_id and the shape of the mark')
    places = payload.get('points') if isinstance(payload.get('points'), dict) else {}
    centre = _triple(places.get('centre'))
    direction = _unit(_triple(places['direction'])) if places.get('direction') else None
    rim = [_triple(p) for p in (places.get('rim') if isinstance(places.get('rim'), list) else [])[:64]]
    source = payload.get('source')
    workspace = authored_workspace(Path(root), path, None if source is None else str(source))
    if workspace.get('compilation_error'):
        raise ValueError(workspace['compilation_error'])
    wireframe = (workspace.get('geometry') or {}).get('wireframe') or workspace.get('wireframe') or {}
    meshes = [row for row in wireframe.get('meshes') or [] if isinstance(row, dict) and row.get('face_ends')]
    mesh = next((row for row in meshes if row.get('id') == mesh_id), None)
    asked = str(payload.get('face') or '')
    if mesh is None:
        if asked:
            return {'found': False, 'why': 'that body is not in the model any more'}
        raise ValueError(f'No body {mesh_id} in this build')
    if len(mesh['triangles']) > MAX_TRIANGLES:
        raise ValueError('That body has too many faces to measure a mark on')
    faces, _, _ = faces_of(mesh)
    rows = _row_of(faces, _names(mesh, wireframe))
    if asked:
        index = next((i for i, row in rows.items() if row['name'] == asked), None)
        if index is None:
            return {'found': False, 'why': f'{asked} is not in the model any more'}
    else:
        def misfit(i):     # on an edge two faces are as near: the one that points as the view saw it
            normal = faces[i]['normal']
            return round(_off(centre, faces[i]), 6), -_dot(normal, direction) if normal and direction else 0
        index = min(range(len(faces)), key=misfit)
    face, row = faces[index], rows.get(index) or {}
    points = _onto(face, [centre, *rim], bool(asked))
    if points is None:
        return {'found': False, 'why': f'the mark is not on {asked} any more'}
    centre, rim = points[0], points[1:]
    owner = row.get('owner') or ''
    part, feature = _limit(str(workspace.get('source') or source or ''), re.sub(r'\W', '', str(payload.get('part') or '')), len(meshes), owner)
    out = {'found': True, 'face': row.get('name') or '', 'about': _size(face), 'centre_mm': [_mm(v) for v in centre], 'direction': [round(v, 4) for v in face['normal']] if face['normal'] else None,
           'edges': _edges(faces, index, rows, centre), 'part': part, 'feature': feature, 'points': {'centre': list(centre), 'direction': list(direction) if direction else None, 'rim': [list(p) for p in rim]}}
    if shape == 'circle' and rim:
        out['across_mm'] = _mm(2 * sum(math.dist(p, centre) for p in rim) / len(rim))
    if shape in ('line', 'arrow') and len(rim) >= 2:
        out.update(length_mm=_mm(math.dist(rim[0], rim[-1])), way=_way(rim[0], rim[-1]), ends_mm=[[_mm(v) for v in rim[0]], [_mm(v) for v in rim[-1]]])
    return out
