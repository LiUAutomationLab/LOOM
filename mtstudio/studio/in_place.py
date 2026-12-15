"""A part edited in its place in the assembly (gap audit 2026-12-13: AS-010, AS-011, SK-135, DM-134).

The part's own file is opened, so its tools, tree, sketches and undo are the usual ones; the rest of the assembly is drawn behind it, faded, in the
part's own coordinates. What is brought in from a neighbour becomes an input of the part: a few points (kernel/ops/part_link.py), with the place it has
now as the input's default, which is what the part uses when it is opened alone. In the assembly a PartLink step gives the input the neighbour's
place as it is (language/mt_part_links.py).

  in_place.open     read, assembly {name}: the part's file, its neighbours as bodies in its coordinates, its links, and where else it is used
  in_place.pick     read, assembly {name, mesh, kind, point} or {name, mesh, plane, at, reach} (a click in a sketch), or {name, target: layout.port}:
                    what was clicked, named by the faces of the neighbour, and its points in the part's coordinates
  part.bring_in     edit, the part's file {points, take, as?}: the input, and the step that makes a curve, plane or line of it

The link itself is in_place_links.py."""
from __future__ import annotations

import math
import re
from pathlib import Path

from mtstudio.studio.assembly_levels import _sc

MOST_TRIANGLES = 600_000
TAKES = {'corner': 'spot', 'edge': 'curve', 'axis': 'datum', 'face': 'plane'}      # what a sketch reads of it
TARGETS = {'point': 'corner', 'line': 'edge', 'plane': 'face'}


# ---------------------------------------------------------------- the assembly as it is built
def built(root, path, source) -> dict:
    from mtstudio.studio.studio_source_editing import authored_workspace
    result = authored_workspace(root, path, source)
    if result.get('compilation_error') or result.get('evaluation_error'):
        raise ValueError(str(result.get('compilation_error') or result.get('evaluation_error')))
    return (result.get('geometry') or {}).get('wireframe') or result.get('wireframe') or {}


def owned(root, source, wire) -> list[tuple[str, dict]]:
    """[(the part, its body)] of everything the assembly draws."""
    from mtstudio.studio.edit_in_context import _components, _modules, _owner, _top
    from mtstudio.studio.part_snap import _with_build
    modules = _modules(root, source)
    components = _components(modules, source)
    return [(owner, whole) for mesh in wire.get('meshes') or [] if (owner := _owner(_top(mesh, modules), components)) and (whole := _with_build(mesh))]


def pose_of(name, bodies):
    """The move that puts the part where it stands, from its own coordinates."""
    from mtstudio.kernel.geometry_mechanism import _matrix
    from mtstudio.kernel.named_faces import own_shape
    mine = [own_shape(body)[1] for owner, body in bodies if owner == name]
    if not mine:
        raise ValueError(f'{name} is not drawn in this assembly, so it cannot be edited in place')
    first = _matrix(mine[0])
    if any(abs(a - b) > 1e-9 for other in mine[1:] for row, like in zip(_matrix(other), first) for a, b in zip(row, like)):
        raise ValueError(f'The bodies of {name} were moved one by one in this assembly, so it has no one place. Open its file instead')
    return mine[0]


def file_of(root, source, name) -> tuple[str, Path]:
    from mtstudio.studio.part_inputs import _part
    return _part(root, source, name)


def other_uses(root, path, source, name, cls, port=None) -> tuple[list[str], list[str]]:
    """(the other parts here that are made from the same file, the other files that use it). `port`: only the parts here that do not give that input."""
    from mtstudio.studio.part_levels import users_of
    from mtstudio.studio.replace_part import split_class
    here = [other for other, row in _sc()._rows(source).items() if row.get('class') and split_class(row['class'])[0] == cls and other != name
            and (port is None or port not in row['binding_spans'])]
    return here, users_of(root, cls, path)


def in_place_open(root, payload: dict) -> dict:
    """What the window needs to edit a part in its place."""
    from mtstudio.studio.in_place_links import links_now
    source, path, name = payload['source'], payload['source_path'], str((payload.get('params') or {}).get('name') or '')
    cls, file = file_of(root, source, name)
    wire = built(root, path, source)
    bodies = owned(root, source, wire)
    back, drawn, left, triangles = pose_of(name, bodies).Inverted(), [], 0, 0
    for owner, body in bodies:
        if owner == name:
            continue
        triangles += len(body.get('triangles') or [])
        if triangles > MOST_TRIANGLES:
            left += 1
            continue
        drawn.append({**_seen(body, back), 'context': owner})
    here, elsewhere = other_uses(root, path, source, name, cls)
    links = links_now(root, source, name, wire)
    given = [port for port in _sc()._row(source, name).get('binding_spans', {}) if port not in {row['input'] for row in links} and not port.startswith('place')]
    return {'name': name, 'assembly': path, 'class': cls, 'source_path': file.relative_to(root).as_posix(), 'meshes': drawn, 'left_out': left, 'here': here,
            'elsewhere': elsewhere, 'links': links, 'given': given, 'targets': targets_of(root, source, name, wire, back)}


def _seen(body, move) -> dict:
    """A body as the 3D view draws it, moved: what it looks like, and nothing a build would need."""
    from mtstudio.kernel.geometry_mechanism import _matrix
    rows = [list(row)[:4] for row in _matrix(move)[:3]]
    vertices = [[r[0] * p[0] + r[1] * p[1] + r[2] * p[2] + r[3] for r in rows] for p in body.get('vertices') or []]
    bounds = [pick(axis) for pick in (min, max) for axis in zip(*vertices)] if vertices else body.get('bounds')
    keep = ('kind', 'area', 'volume', 'face_count', 'face_ends', 'triangles', 'label', 'valid', 'status', 'closed')
    return {**{key: body[key] for key in keep if key in body}, 'id': f'context:{body["id"]}', 'vertices': vertices, 'bounds': bounds}


def bodies_in(root, assembly: str, name: str, source: str | None = None) -> list[dict]:
    """The neighbours as exact bodies in the part's coordinates, for measuring between them and the part."""
    from mtstudio.kernel.geometry_mechanism import moved
    from mtstudio.studio.part_levels import _read
    text = source if source is not None else _read(Path(root) / assembly)[1]
    bodies = owned(root, text, built(root, assembly, text))
    back = pose_of(name, bodies).Inverted()
    return [{**moved(body, back), 'id': f'context:{body["id"]}', 'label': owner} for owner, body in bodies if owner != name]


# ---------------------------------------------------------------- what was clicked
def _said_name(row) -> str:
    steps = row['steps'][0] if row['steps'] else ()
    return '.'.join([*steps[:2 if len(steps) > 2 else 1], row['role']])      # in a sub-assembly the part comes before the step


def _things(rows, of) -> list[tuple]:
    """[(edge or corner, the faces it is on)]."""
    out = []
    for row in rows:
        for item in of(row['face']):
            seen = next((entry for entry in out if entry[0].IsSame(item)), None)
            if seen is None:
                out.append((item, [row]))
            elif not any(row is other for other in seen[1]):
                seen[1].append(row)
    return out


def _named(rows, take, item, faces, middle, whose) -> dict:
    """The names that find the clicked thing again, and the click kept beside them where more than one fits."""
    from mtstudio.kernel.ops.part_link import _nearest_to, picked_points
    names = list(dict.fromkeys(_said_name(row) for row in faces))
    if take == 'edge' and len(names) == 1:
        names = names * 2
    for near in (None, middle):
        try:
            points = picked_points(rows, take, names, near, whose)
        except ValueError:
            if near is not None:
                raise
            continue
        if take in ('edge', 'corner') and max(_nearest_to(point, item) for point in points) > 1e-6:
            continue
        return {'take': take, 'faces': names, 'near': near, 'own': points}
    raise ValueError(f'That {take} of {whose} has no name of its own, so it cannot be linked')


def _clicked_in_sketch(rows, to_part, plane, at, reach):
    """(take, item, faces, middle) of the edge or corner of the neighbour a click in a sketch meant: the nearest as seen square onto the sketch plane,
    and of two behind each other the one nearer the plane."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from mtstudio.kernel.geometry_joint_options import _edges_of
    from mtstudio.kernel.ops.part_link import _corner, _vertices, _xyz, moved_points
    from mtstudio.kernel.ops.sketch import _world_to_local
    origin, normal = [float(value) for value in plane.get('origin') or (0, 0, 0)], [float(value) for value in plane['normal']]
    size, flat = math.sqrt(sum(value * value for value in normal)) or 1.0, _world_to_local({**plane, 'origin': origin, 'normal': normal})
    depth = lambda point: abs(sum((a - b) * c for a, b, c in zip(point, origin, normal))) / size
    best = None
    for item, faces in _things(rows, _vertices):
        place = moved_points([_corner(item)], to_part)[0]
        gap = math.dist(flat(place)[:2], at)
        if len(faces) > 1 and gap <= reach * 0.7 and (best is None or (round(gap, 7), depth(place)) < best[0]):
            best = ((round(gap, 7), depth(place)), 'corner', item, faces, _corner(item))
    if best:
        return best[1:]
    for item, faces in _things(rows, _edges_of):
        if len(faces) < 2:
            continue
        curve = BRepAdaptor_Curve(item)
        first, last = curve.FirstParameter(), curve.LastParameter()
        own = [_xyz(curve.Value(first + (last - first) * index / 48)) for index in range(49)]
        placed = moved_points(own, to_part)
        seen = [flat(point)[:2] for point in placed]
        gap, deep = min(_off_line(at, a, b) for a, b in zip(seen, seen[1:])), min(map(depth, placed))
        if gap <= reach and math.dist(seen[0], seen[24]) > 1e-7 and (best is None or (round(gap, 7), deep) < best[0]):
            best = ((round(gap, 7), deep), 'edge', item, faces, own[24])
    if not best:
        raise ValueError('There is no edge of a neighbour there. Click closer to one')
    return best[1:]


def _off_line(point, a, b) -> float:
    along = [y - x for x, y in zip(a, b)]
    size = sum(value * value for value in along)
    share = max(0.0, min(1.0, sum((p - x) * d for p, x, d in zip(point, a, along)) / size)) if size > 1e-24 else 0.0
    return math.dist(point, [x + share * d for x, d in zip(a, along)])


def in_place_pick(root, payload: dict) -> dict:
    from mtstudio.kernel.geometry_joint_options import _edges_of
    from mtstudio.kernel.ops.part_link import _corner, _nearest_to, _own, _vertices, moved_points
    from mtstudio.studio.assembly_commands import reference_of
    source, path, params = payload['source'], payload['source_path'], payload.get('params') or {}
    name = str(params.get('name') or '')
    wire = built(root, path, source)
    bodies = owned(root, source, wire)
    place = pose_of(name, bodies)
    if params.get('target'):
        found = next((row for row in targets_of(root, source, name, wire, place.Inverted()) if row['target'] == params['target']), None)
        if not found:
            raise ValueError(f'{params["target"]} is not a point, line or plane of a layout part here')
        return found
    owner, body = next(((owner, body) for owner, body in bodies if str(body.get('id')) == str(params.get('mesh')).removeprefix('context:')), (None, None))
    if owner in (None, name):
        raise ValueError('Click one of the other parts' if owner is None else f'That is {name} itself: click one of the other parts')
    rows, pose = _own(body)
    if not rows:
        raise ValueError(f'The faces of {owner} cannot be read, so it cannot be linked')
    to_part = place.Inverted().Multiplied(pose)
    if params.get('plane'):
        take, item, faces, middle = _clicked_in_sketch(rows, to_part, params['plane'], [float(value) for value in params['at']], float(params.get('reach') or 0.001))
    else:
        point = moved_points([[float(value) for value in params['point']]], to_part.Inverted())[0]
        take = {'vertex': 'corner', 'corner': 'corner', 'edge': 'edge'}.get(str(params.get('kind') or 'face'), 'face')
        if take == 'face':
            row = min(rows, key=lambda one: _nearest_to(point, one['face']))
            if row['kind'] not in ('flat', 'round', 'wall'):
                raise ValueError('That face is neither flat nor round. Click a flat face, a round one, an edge or a corner')
            take, item, faces, middle = 'face' if row['kind'] == 'flat' else 'axis', row['face'], [row], point
        else:
            things = [entry for entry in _things(rows, _edges_of if take == 'edge' else _vertices) if len(entry[1]) > 1]
            if not things:
                raise ValueError(f'{owner} has no {take} there')
            item, faces = min(things, key=lambda entry: _nearest_to(point, entry[0]))
            middle = _corner(item) if take == 'corner' else point
    found = _named(rows, take, item, faces, [round(value, 9) for value in middle], owner)
    said = ' and '.join(dict.fromkeys(found['faces']))
    words = f'the {take} of {owner} ' + {'edge': f'between {said}', 'corner': f'where {said} meet'}.get(take, said)
    return {'neighbour': reference_of(source, body['id']), 'part': owner, **{key: found[key] for key in ('take', 'faces', 'near')},
            'points': moved_points(found['own'], to_part), 'words': words}


# ---------------------------------------------------------------- layout parts (AS-013)
def targets_of(root, source, name, wire, back) -> list[dict]:
    """The points, lines and planes the layout parts give, in the part's coordinates."""
    from mtstudio.kernel.ops.part_link import _given, moved_points
    from mtstudio.studio.layout_parts import layout_outputs
    out = []
    for row in layout_outputs(root, source, wire):
        if row['part'] != name:
            out.append({'target': row['text'], 'part': row['part'], 'kind': row['kind'], 'take': TARGETS[row['kind']],
                        'points': moved_points(_given({row['kind']: row['value']}), back), 'words': f'the {row["kind"]} {row["text"]}'})
    return out


# ---------------------------------------------------------------- into the part's file
def points_text(points) -> str:
    number = lambda value: f'{round(value * 1000, 9) + 0.0:.12g} mm'
    return '[' + ', '.join('{coordinates:[' + ', '.join(map(number, point)) + ']}' for point in points) + ']'


def _word(params, source) -> str:
    sc = _sc()
    given = str(params.get('as') or '').strip()
    base = given or re.sub(r'\W+', '_', f'{params.get("part") or "neighbour"}_{params.get("take")}')
    taken = {row['name'] for row in sc._config_rows(source)} | set(sc._rows(source)) | set(sc._suppressed(source))
    if given and given in taken:
        raise ValueError(f'There is already something called {given} in the file. Choose another name')
    name, count = base, 2
    while {name, f'{name}_curve', f'{name}_plane', f'{name}_line'} & taken:
        name, count = f'{base}{count}', count + 1
    return name


def bring_in(root, source: str, params: dict) -> tuple[str, str, dict]:
    sc, take, points = _sc(), str(params.get('take') or ''), params.get('points') or []
    if take not in TAKES or not points or not all(isinstance(point, (list, tuple)) and len(point) == 3 for point in points):
        raise ValueError('Give take (corner, edge, face or axis) and points, as in_place.pick answers them')
    points = [[float(value) for value in point] for point in points]
    name, what = _word(params, source), params.get('words') or f'the {take} of a neighbour'
    source = sc._declare(source, name, 'List<Point>', points_text(points))
    if take == 'corner':
        return source, f'Brought in {what} as {name}', {'input': name, 'reference': f'inputs.{name}[0]', 'reads': 'spot'}
    step, cls, inputs, port = {
        'edge': (f'{name}_curve', 'Geometry.Curves.EdgeThroughPoints', {'points': f'inputs.{name}'}, 'curve'),
        'axis': (f'{name}_line', 'Geometry.Curves.TwoPointLine', {'startPoint': f'inputs.{name}[0]', 'endPoint': f'inputs.{name}[1]'}, 'line'),
        'face': (f'{name}_plane', 'Geometry.Planes.PlaneThreePoints', {key: f'inputs.{name}[{i}]' for i, key in enumerate(('first', 'second', 'third'))}, 'plane')}[take]
    at, indent = sc._algorithm(source)['open'] + 1, sc._indent(source, sc._rows(source))
    lines = [f'module {cls} {step};', *(f'{step}.{key} = {text};' for key, text in inputs.items())]
    source = source[:at] + ''.join(f'\n{indent}{line}' for line in lines) + source[at:]      # first, so every sketch of the file can read it
    return source, f'Brought in {what} as {name}', {'input': name, 'step': step, 'reference': f'{step}.{port}', 'reads': TAKES[take]}


READ_COMMANDS = {
    'in_place.open': ('Edit a part in its place: its file, its neighbours in its own coordinates, its links and where else it is used', 'name', in_place_open),
    'in_place.pick': ("Edit a part in its place: what a click on a neighbour is, and its points in the part's coordinates",
                      'name; mesh; kind: face | edge | corner; point: [x, y, z] m, or plane, at: [u, v] and reach of a sketch; or target: layout.port', in_place_pick),
}
EDIT_COMMANDS = {'part.bring_in': ('A corner, edge, face or axis of a neighbour as an input of this part', 'points: [[x, y, z], ...] m; take: corner | edge | face | axis; as?', bring_in)}
