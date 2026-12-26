"""Faces found by name: Face("collar.top"), the form a mate line writes (language/mt_mate_lines; gap audit AS-164, GAP-085, GAP-086).

A name is <step>.<side>: the step of the part's own file that made the face (face_provenance) and the way it faces as that file draws the part
(harness/part_names: top, bottom, front, back, left, right, round, wall). The step alone, or the side alone, is enough when it means one face. A
joint origin of the part is named by its name, and an edge is rail.edge(top, front). The name is looked up each time the part is built, so it
holds when the part changes size or is put somewhere else. A name that fits several faces, or none, is an error that says which there are.

`resolve(raw)` turns the Face values of a joint's or a mate's inputs into what was picked, where the part stands now."""
from __future__ import annotations

import math
from collections import OrderedDict

SIDES = ('top', 'bottom', 'front', 'back', 'left', 'right', 'round', 'wall', 'side', 'curved')
SAME = 1e-6
_rows: OrderedDict = OrderedDict()


class Found(str):
    """The name of a face that is already found: geometry_mechanism.entity takes `.found` as it is."""
    found = None


def is_named(point) -> bool:
    return isinstance(point, dict) and isinstance(point.get('named'), str)


def _head(path):
    return '.'.join(str(path or '').split('.')[:2])


def level_of(solid) -> str:
    """The step whose file holds this part now: make_output in the open file, make_output.arm inside the sub-assembly arm."""
    chain = (solid.get('mt_call_chain') or (solid.get('provenance') or {}).get('mt_call_chain') or []) if isinstance(solid, dict) else []
    paths = [str((link or {}).get('instance_path') or '') for link in chain]
    last = paths[-1] if paths else ''
    if last.endswith('.place_solid') and last.rpartition('.')[0] in paths:      # bar.placeDx = 50 mm: the move is noted inside the part, after the part
        last = last.rpartition('.')[0]
    return last.rpartition('.')[0]


def of_this_file(solid, key) -> list:
    """What the mates of this file noted on the part (`holds`, `lines`): a mate inside a sub-assembly holds nothing once the whole of it is moved."""
    level = level_of(solid)
    return [row for row in solid.get(key) or [] if row.get('level', level) == level]


def own_step(solid) -> str:
    """The path of the part's own step as its call chain says it (see _part_of), or '' for a solid that no step is known of."""
    chain = (solid.get('mt_call_chain') or (solid.get('provenance') or {}).get('mt_call_chain')) if isinstance(solid, dict) else None
    return _part_of(solid, None) if any('.' in str((link or {}).get('instance_path') or '') for link in chain or []) else ''


def _part_of(solid, spec):
    """The path of the part's own step in the file that mates it. The solid's call chain says it: its outermost call is a step of that file, and the
    innermost one beside it is the part. The record of the shape may be of an alike part somewhere else (the same block before it was put in a
    sub-assembly)."""
    from mtstudio.kernel.face_provenance import _record_of
    chain = (solid.get('mt_call_chain') or (solid.get('provenance') or {}).get('mt_call_chain') or []) if isinstance(solid, dict) else []
    paths = [str((link or {}).get('instance_path') or '') for link in chain]      # the innermost call first
    paths = [path for path in paths if '.' in path]      # a body of the finished file: its last call is the file itself
    if paths:
        level = min(paths, key=lambda path: path.count('.')).rpartition('.')[0]      # a sub-assembly's placed part ends on the step inside it that placed it
        return next(path for path in paths if path.rpartition('.')[0] == level)
    return _head((_record_of(spec) or {}).get('path'))


def own_shape(solid, like=None):
    """(the spec of the part as its own file draws it, the move that put it where it stands): the moves this assembly gave it are taken off, the
    ones its file makes are not. `like`: the same part before a move, for one so fresh that no call has named it."""
    from OCP.gp import gp_Trsf
    from mtstudio.kernel.face_provenance import paths_of
    from mtstudio.kernel.geometry_kernel import _trsf_of, spec_of
    spec, layers = spec_of(solid), []
    while isinstance(spec, dict) and spec.get('op') == 'transform':
        step = _trsf_of(spec)
        if abs(step.ScaleFactor() - 1.0) > 1e-12 or step.IsNegative():
            break
        layers.append((spec, step))
        spec = spec['base']
    part = _part_of(like if like is not None else solid, spec)
    origin = like if like is not None else solid
    chain = [str((link or {}).get('instance_path') or '') for link in origin.get('mt_call_chain') or (origin.get('provenance') or {}).get('mt_call_chain') or []]
    placed = set(chain[chain.index(part) + 1:]) if part in chain else set()      # its place in this file (placeDx) is a step named below the part
    for index, (layer, _) in enumerate(layers):      # from the outside in: below a move made inside the part's own file, all is how it is drawn
        if part and any(path.startswith(part + '.') and path not in placed for path in paths_of(layer)):
            spec, layers = layer, layers[:index]
            break
    total = gp_Trsf()
    for _, step in layers:
        total = total.Multiplied(step)
    return spec, total


def faces_of(spec, part='', links=()):
    """Every face of a shape: {owner paths below the part, role, face, middle, normal, ...}, kept for the last parts asked for."""
    from mtstudio.harness.part_names import name_faces
    from mtstudio.kernel.face_provenance import face_sources, spec_hash
    key = spec_hash(spec)
    if key in _rows:
        _rows.move_to_end(key)
        return _with_steps(_rows[key], part, links)
    sources = face_sources({'build': spec})
    rows = name_faces({'build': spec}, sources=sources)
    _rows[key] = rows
    while len(_rows) > 64:
        _rows.popitem(last=False)
    return _with_steps(rows, part, links)


def _links(solid, part):
    """The steps inside the part that this very body came through, from its call chain: [('top', 'box'), ('top',)] for a plate in a sub-assembly."""
    chain = (solid.get('mt_call_chain') or (solid.get('provenance') or {}).get('mt_call_chain') or []) if isinstance(solid, dict) else []
    paths = [str((link or {}).get('instance_path') or '') for link in chain]
    return [tuple(path[len(part) + 1:].split('.')) for path in paths[:paths.index(part)] if path.startswith(part + '.')] if part in paths else []


def _with_steps(rows, part, links=()):
    """Each face with the steps that made it, as they are known now: a part met again in another assembly has a path there too. Alike parts share one
    shape, so a path of another one can be all there is: the body's own chain (`links`) then says which part of the part it is in, and a step by that name
    somewhere else (a part called `top`) is not taken for a step here."""
    from mtstudio.kernel.face_provenance import alike_paths
    inner, below = next((link[0] for link in links if len(link) > 1), None), {}
    for row in rows:
        path = row.get('path') or ''
        if path not in below:
            paths = alike_paths(path) if path else []
            own = [tuple(one[len(part) + 1:].split('.')) for one in paths if part and one.startswith(part + '.')]
            found = own or [tuple(one.split('.')[2:]) for one in paths]
            if inner:
                found = [steps for steps in found if steps[:1] == (inner,)] or [(inner, *steps) for steps in found if (inner, *steps) in links] or found
            below[path] = list(dict.fromkeys(found))
        row['steps'] = below[path]
    return rows


def _made_by(row, words):
    """Whether a step of this name made the face: `hole` or `hole.drill`, and a step deeper in a part of the part by its own name."""
    size = len(words)
    return any(steps[at:at + size] == words for steps in row['steps'] for at in range(len(steps) - size + 1))


def said(row):
    steps = row['steps'][0] if row['steps'] else ()
    return '.'.join([*steps[:1], row['role']])


def _there(rows):
    return ', '.join(dict.fromkeys(sorted(said(row) for row in rows))) or 'none'


def _place(row):
    return '(' + ', '.join(f'{value:.4g}' for value in row['middle']) + ') mm'


def _matching(rows, words):
    """The faces a name fits: the whole of it a step, else its last word the side."""
    whole = [row for row in rows if _made_by(row, words)]
    if whole:
        return whole
    side, steps = words[-1], words[:-1]
    if side not in SIDES:
        return []
    return [row for row in rows if row['role'] == side and (not steps or _made_by(row, steps))]


def _one_surface(rows):
    """Whether the faces lie on one plane facing one way, or on one cylinder (a face cut in two by a slot): one place to mate to."""
    first = rows[0]
    for row in rows[1:]:
        if row['kind'] != first['kind']:
            return False
        if row['kind'] == 'flat':
            if math.dist(row['normal'], first['normal']) > 1e-5 or abs(sum((a - b) * n for a, b, n in zip(row['point'], first['point'], first['normal']))) > 1e-3:
                return False
        elif row['kind'] in ('round', 'wall'):
            off = [a - b for a, b in zip(row['axis_point'], first['axis_point'])]
            along = sum(a * b for a, b in zip(off, first['axis_dir']))
            if abs(row['radius'] - first['radius']) > 1e-3 or math.dist(row['axis_dir'], first['axis_dir']) > 1e-5 or math.dist(off, [along * c for c in first['axis_dir']]) > 1e-3:
                return False
        else:
            return False
    return True


def _face_entity(face, row, at):
    """What geometry_mechanism.entity says of the face, in the part's own frame; a round face's axis points up, right or back."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Plane, GeomAbs_Sphere
    from OCP.GeomAPI import GeomAPI_ProjectPointOnSurf
    from OCP.TopAbs import TopAbs_REVERSED
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_mechanism import _add, _dot, _face_centre, _mul, _sub
    surface = BRepAdaptor_Surface(face)
    kind, outside = surface.GetType(), face.Orientation() != TopAbs_REVERSED
    if kind == GeomAbs_Plane:
        normal, centre = list(row['normal']), _face_centre(face)
        place = centre if at is None else _add(at, _mul(normal, _dot(_sub(centre, at), normal)))
        return {'kind': 'plane', 'p': place, 'd': normal, 'r': 0.0, 'surface': 'flat face', 'c': centre}
    if kind in (GeomAbs_Cylinder, GeomAbs_Cone):
        axis = (surface.Cylinder() if kind == GeomAbs_Cylinder else surface.Cone()).Axis()
        loc, d = axis.Location(), axis.Direction()
        base, way = [loc.X(), loc.Y(), loc.Z()], [d.X(), d.Y(), d.Z()]
        if sum(way) < -1e-9 or (abs(sum(way)) < 1e-9 and max(way, key=abs) < 0):
            way = [-c for c in way]
        point = [value / 1000 for value in row['middle']] if at is None else at
        return {'kind': 'axis', 'p': _add(base, _mul(way, _dot(_sub(point, base), way))), 'd': way, 'r': surface.Cylinder().Radius() if kind == GeomAbs_Cylinder else 0.0,
                'surface': 'cylinder' if kind == GeomAbs_Cylinder else 'cone', 'outside': outside}
    if kind == GeomAbs_Sphere:
        loc = surface.Sphere().Location()
        return {'kind': 'point', 'p': [loc.X(), loc.Y(), loc.Z()], 'd': None, 'r': surface.Sphere().Radius(), 'surface': 'sphere'}
    point = [value / 1000 for value in row['point']] if at is None else at
    near = GeomAPI_ProjectPointOnSurf(gp_Pnt(*point), BRep_Tool.Surface_s(face)).NearestPoint()
    return {'kind': 'plane', 'p': [near.X(), near.Y(), near.Z()], 'd': list(row['normal']), 'r': 0.0, 'surface': 'tangent plane'}


def _edge_entity(rows, words, first, second, name, near):
    """The edge where two faces of one step meet."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_Line
    from mtstudio.kernel.geometry_joint_options import _edges_of
    from mtstudio.kernel.geometry_mechanism import _unit
    mine = [row for row in rows if not words or _made_by(row, words)]
    sides = [[edge for row in mine if row['role'] == side for edge in _edges_of(row['face'])] for side in (first, second)]
    edges = []
    for edge in sides[0]:
        if any(edge.IsSame(other) for other in sides[1]) and not any(edge.IsSame(kept) for kept in edges):
            edges.append(edge)
    lines = [curve for curve in map(BRepAdaptor_Curve, edges) if curve.GetType() == GeomAbs_Line]
    if not lines:
        raise ValueError(f'{name}: no straight edge lies between a {first} and a {second} face there. The faces are: {_there(mine or rows)}')
    out = []
    for curve in lines:
        start, end = (curve.Value(value) for value in (curve.FirstParameter(), curve.LastParameter()))
        start, end = [start.X(), start.Y(), start.Z()], [end.X(), end.Y(), end.Z()]
        way = _unit([b - a for a, b in zip(start, end)])
        if sum(way) < -1e-9 or (abs(sum(way)) < 1e-9 and max(way, key=abs) < 0):
            way = [-c for c in way]
        out.append({'kind': 'axis', 'p': [(a + b) / 2 for a, b in zip(start, end)], 'd': way, 'r': 0.0, 'surface': 'straight edge'})
    one_way = all(math.dist(row['d'], out[0]['d']) < 1e-6 for row in out)
    if len(out) > 1 and near is None and not one_way:
        raise ValueError(f'{name} fits {len(out)} edges: write near (x mm, y mm, z mm) after it to say which')
    return min(out, key=lambda row: math.dist(row['p'], near)) if near is not None else out[0]


def find(solid, name, near=None, part=''):
    """What `name` means on the part, where the part stands: geometry_mechanism.entity's record, with `maker` the step's path. `near`: a point in
    the part's own coordinates (metres). None when nothing on this body has the name."""
    from mtstudio.kernel.geometry_mechanism import _nearest, _origins, move_entity
    words = tuple(word for word in name.split('.') if word)
    origin = next((row for row in _origins(solid) if row['name'] == name), None)
    if origin is not None:
        place = list(origin['position'])
        return {'kind': 'plane', 'p': place, 'd': list(origin['direction']), 'r': 0.0, 'surface': 'joint origin', 'c': place}
    spec, pose = own_shape(solid)
    rows = rows_of(solid)
    last = words[-1] if words else ''
    if last.startswith('edge('):
        first, second = (side.strip() for side in last[5:-1].split(','))
        return move_entity(_edge_entity(rows, words[:-1], first, second, '.'.join(filter(None, (part, name))), near), pose)
    fits = _matching(rows, words) if words else rows
    name = '.'.join(filter(None, (part, name)))
    if not fits:
        return None
    if near is not None:
        gaps = [(_nearest(None, [row['face']], near)[1], index) for index, row in enumerate(fits)]
        row = fits[min(gaps)[1]]
    elif len(fits) > 1 and not _one_surface(fits):
        sides = {said(row) for row in fits}
        if len(sides) == len(fits) or len({row['role'] for row in fits}) > 1 and last not in SIDES:
            raise ValueError(f'{name or "The part"} has {len(fits)} faces: say which, {_there(fits)}')
        if len({said(row).rsplit(".", 1)[0] for row in fits}) == len(fits):
            raise ValueError(f'{name} fits {len(fits)} faces: say which step made it, {_there(fits)}')
        raise ValueError(f'{name} fits {len(fits)} faces, with their middles at {" and ".join(_place(row) for row in fits[:4])}: write near (x mm, y mm, z mm) after it to say which')
    else:
        row = max(fits, key=lambda item: item['area_mm2'])
    return {**move_entity(_face_entity(row['face'], row, near), pose), 'maker': row.get('path') or ''}


def rows_of(solid):
    """The faces of the part a solid is, as its own file draws it."""
    spec = own_shape(solid)[0]
    part = _part_of(solid, spec)
    return faces_of(spec, part, _links(solid, part))


def there(solid):
    from mtstudio.kernel.geometry_mechanism import _origins
    origins = [row['name'] for row in _origins(solid)]
    return _there(rows_of(solid)) + (f'. Joint origins: {", ".join(origins)}' if origins else '')


def _label(point):
    """The name as the line writes it, with the part: a mate line sends it along (_sent)."""
    return '.'.join(filter(None, (_sent(point)['part'], point['named'])))


def _on(bodies, point, what):
    """(which of the bodies has the named face, what it is)."""
    name, near, wrong = point['named'], point.get('near'), None
    part, fits = _sent(point)['part'], []
    for index, body in enumerate(bodies):
        try:
            found = find(body, name, near, part)
        except ValueError as error:
            wrong = wrong or error
            continue
        if found is not None:
            fits.append((index, found))
    if fits and near is not None:      # the body whose face is at the point, not the first that has one of the name
        from mtstudio.kernel.geometry_mechanism import move_entity
        return min(fits, key=lambda fit: _gap(move_entity(fit[1], own_shape(bodies[fit[0]])[1].Inverted()), near, bodies[fit[0]], name))
    if wrong:
        raise wrong
    if len(fits) > 1 and not all(_same_place(fits[0][1], found) for _, found in fits[1:]):
        names = list(dict.fromkeys(said for index, _ in fits for said in _called(bodies[index], name)))
        raise ValueError(f'{part or what} has {name} on {len(fits)} of its bodies: ' + (f'say which, {", ".join(names)}' if len(names) > 1 else 'write near (x mm, y mm, z mm) after it to say which'))
    if fits:
        return fits[0]
    known = '; '.join(dict.fromkeys(there(body) for body in bodies[:6]))
    raise ValueError(f'{part or what} has no face called {name}. It has: {known}')


def _called(body, name):
    """The longer names of the faces a name fits on a body, the part inside the part first: block.box.bottom."""
    rows = _matching(rows_of(body), tuple(name.split('.')))
    return ['.'.join([*(row['steps'][0][:1] if row['steps'] else ()), row['role']]) for row in rows]


def _gap(entity, near, body, name):
    """How far `near` (the part's own coordinates) is from the face of this name on a body."""
    from mtstudio.kernel.geometry_mechanism import _nearest
    rows = _matching(rows_of(body), tuple(name.split('.')))
    return _nearest(None, [row['face'] for row in rows], near)[1] if rows else math.dist(entity['p'], near)


def _same_place(one, other):
    """Whether two faces are one place to mate to: one plane facing one way, or one axis."""
    if one['kind'] != other['kind'] or one.get('d') is None or other.get('d') is None:
        return False
    off, along = [a - b for a, b in zip(one['p'], other['p'])], sum(a * b for a, b in zip(one['d'], other['d']))
    if one['kind'] == 'plane':
        return along > 1 - 1e-9 and abs(sum(a * b for a, b in zip(off, one['d']))) < SAME
    run = sum(a * b for a, b in zip(off, one['d']))
    return abs(along) > 1 - 1e-9 and math.dist(off, [run * value for value in one['d']]) < SAME


def _point(found, name):
    label = Found(name)
    label.found = {key: value for key, value in found.items() if key != 'maker'}
    return {'coordinates': list(found['p']), **({'direction': list(found['d'])} if found.get('d') is not None else {}), 'face': label}


FLAT = ('flat face', 'joint origin', 'tangent plane')
ROUND = ('cylinder', 'cone', 'sphere', 'joint origin', 'straight edge')
LOOKS = {'cylinder': 'round', 'cone': 'round', 'sphere': 'a ball', 'straight edge': 'an edge', 'flat face': 'flat', 'tangent plane': 'curved'}


def _fit(want, found, names):
    """The word on / in / flush with / tangent to against the faces it was given."""
    surfaces = [row['surface'] for row in found]
    told = ' and '.join(f'{name} is {LOOKS[surface]}' for name, surface in zip(names, surfaces) if surface in LOOKS)
    if want == 'flat':
        if all(surface in FLAT for surface in surfaces):
            return
        both = all(surface in ROUND for surface in surfaces)
        raise ValueError(f'on puts two flat faces against each other, and {told}: ' + ('write in, which lines up the two axes' if both else 'write tangent to, or name a flat face'))
    if want == 'round':
        if all(surface in ROUND for surface in surfaces):
            return
        raise ValueError(f'in lines up two round faces, and {told}: ' + ('write on' if all(surface in FLAT for surface in surfaces) else 'name the round face of each part'))
    if want == 'tangent' and all(surface in FLAT for surface in surfaces):
        raise ValueError(f'tangent to needs a round face on one side, and {told}: write on')


WANTS = {'coincident': 'flat', 'distance': 'flat', 'flush': 'flat', 'concentric': 'round', 'tangent': 'tangent'}


def resolve(raw):
    """A joint's or a mate's inputs with its Face values found. Inputs without one come back as they are."""
    start, end = is_named(raw.get('fromPoint')), is_named(raw.get('toPoint'))
    if not start and not end and not is_named(raw.get('along')):
        return raw
    out, found, names = dict(raw), [], []
    if start:
        bodies = list(raw.get('solids') or []) or [raw.get('fromSolid') or raw.get('solid')]
        if bodies[0] is None:
            raise ValueError('A named face needs the part it is on')
        index, entity = _on(bodies, raw['fromPoint'], 'The part')
        found.append(entity); names.append(_label(raw['fromPoint']))
        out['fromPoint'], out['fromFrame'] = _point(entity, raw['fromPoint']['named']), 'world'
        if raw.get('solids') and raw.get('solid') is not None and not _sent(raw['fromPoint'])['name']:      # the lines of one part all write on its first body
            out['solid'] = bodies[index]
    parent = None
    if end or is_named(raw.get('along')):
        bodies = list(raw.get('parents') or []) or [raw.get('parent')]
        if bodies[0] is None:
            raise ValueError('A named face needs the part it is on: give the parent')
        if end:
            index, entity = _on(bodies, raw['toPoint'], 'The part it goes onto')
            found.append(entity); names.append(_label(raw['toPoint']))
            out['toPoint'], out['toFrame'], parent = _point(entity, raw['toPoint']['named']), 'world', bodies[index]
            out['parent'] = parent
        if is_named(raw.get('along')):
            _, entity = _on(bodies, raw['along'], 'The part it goes onto')
            if entity.get('d') is None:
                raise ValueError(f"{raw['along']['named']} is a ball and has no direction to slide along")
            out['along'] = {'coordinates': list(entity['p']), 'direction': list(entity['d'])}
    if len(found) == 2:
        _fit({'on': 'flat', 'in': 'round'}.get(_sent(raw['fromPoint'])['how']) or WANTS.get(str(raw.get('kind') or '')), found, names)
    return out


# ---------------------------------------------------------------- a joint written as a line
# The word a line sends with each face: "in:pin:free:pin_hinge" is how the two meet, the part, whether the joint's value was left out, the line's name.
def _sent(point):
    how, part, free, name, more = (str(point.get('word') or '').split(':') + ['', '', '', '', ''])[:5]      # more: another line of the part follows this one
    return {'how': how, 'part': part, 'free': free == 'free', 'name': name, 'more': more == 'more'}


def line_of(raw):
    """What the line that wrote these inputs said, or None when it was not a line (one side of it is a click)."""
    if not (is_named(raw.get('fromPoint')) and (is_named(raw.get('toPoint')) or raw.get('toPlane') is not None or raw.get('toLine') is not None)):
        return None
    start, end = _sent(raw['fromPoint']), _sent(raw['toPoint']) if is_named(raw.get('toPoint')) else {'part': ''}
    return {**start, 'parent': end['part']}


def _about(way, start, end):
    """The turn about `way` that takes direction start to end."""
    from mtstudio.kernel.geometry_mechanism import _cross, _dot
    return math.atan2(_dot(_cross(start, end), way), _dot(start, end))


def placed_on(frame, part, parent, along=None):
    """The joint's frame with the turn (`baseTurn`) that makes the part follow its parent: the two faces are put together as the parts' own files
    draw them, and the parent's own move carries the result. A frame holds only an axis, so a part fixed on a turned table kept its way round.
    `along`: two flat faces, and the way the part slides over them: that way is made the joint's axis, so its stops and its motion are as any slide's."""
    from mtstudio.kernel.geometry_kernel import _direction
    from mtstudio.kernel.geometry_mechanism import _apply_point, _apply_vector, _dot, _frames, _mate_trsf, _perpendicular
    start, from_axis, end, to_axis = _frames(frame)
    own, theirs = own_shape(part)[1].Inverted(), own_shape(parent)[1]
    back = theirs.Inverted()
    drawn = _mate_trsf(_apply_point(own, start), _apply_vector(own, from_axis), _apply_point(back, end), _apply_vector(back, to_axis))
    move = theirs.Multiplied(drawn).Multiplied(own)
    way = to_axis
    if along is not None:
        if along.get('direction') is None:
            raise ValueError('along needs a direction: an edge, a face or an axis of the part it slides on, or x, y or z')
        way = list(_direction(along['direction'], 'along'))
        if abs(_dot(way, to_axis)) > 1e-3:
            raise ValueError('along points out of the face the part slides on: name an edge of that face, or a direction that lies in it')
        from_axis = _apply_vector(move.Inverted(), way)
    side = _perpendicular(way)
    plain = _mate_trsf(start, from_axis, end, way)
    turn = _about(way, _apply_vector(plain, _apply_vector(move.Inverted(), side)), side)
    return {**frame, 'fromNx': from_axis[0], 'fromNy': from_axis[1], 'fromNz': from_axis[2], 'toNx': way[0], 'toNy': way[1], 'toNz': way[2], 'baseTurn': turn}


def _row(kind, a, b, distance=0.0, angle=0.0, flip=False):
    return {'kind': kind, 'a': a, 'b': b, 'distance': distance, 'angle': angle, 'flip': flip}


def joint_asks(solid, before, parent, frame, kind, line, raw):
    """The placed part with what its joint asks, twice: `holds`, for a mate line of the same part after it (mates_together), and `lines`, for parts
    that hang on each other in a ring (ring), each side in its own part's coordinates. A hinge asks its axis and its place along it, a slide its
    axis and its turn, a fix all three; a hinge or a slide whose value is written asks that too."""
    from mtstudio.kernel.geometry_kernel import _num
    from mtstudio.kernel.geometry_mechanism import _add, _frames, _mul, _perpendicular, move_entity
    _, _, end, way = _frames(frame)
    offset = _num(raw.get('offset', 0.0), 'offset')
    place = _add(end, _mul(way, offset))
    axis = {'kind': 'axis', 'p': place, 'd': way, 'r': 0.0, 'surface': 'straight edge'}
    plane = {'kind': 'plane', 'p': place, 'd': way, 'r': 0.0, 'surface': 'flat face'}
    side = {'kind': 'plane', 'p': place, 'd': _perpendicular(way), 'r': 0.0, 'surface': 'flat face'}
    asks = [('concentric', axis)]
    if kind != 'slider' or not line['free']:
        asks.append(('coincident', plane))
    if kind != 'revolute' or not line['free']:
        asks.append(('angle', side))
    loose = [ask for ask in asks if not (kind == 'revolute' and ask[0] == 'angle' or kind == 'slider' and ask[1] is plane)]
    holds = [_row('parallel' if word == 'angle' else word, dict(item), dict(item), flip=word == 'coincident') for word, item in loose]
    mine, theirs = own_shape(solid, before)[1].Inverted(), own_shape(parent)[1].Inverted()
    rows = [_row(word, move_entity(item, mine), move_entity(item, theirs), flip=word != 'concentric') for word, item in asks]
    stop = {}
    if line['free'] and kind != 'rigid':
        low, high = ('angleMin', 'angleMax') if kind == 'revolute' else ('offsetMin', 'offsetMax')
        item = side if kind == 'revolute' else plane
        stop = {'stop': kind, 'low': raw.get(low), 'high': raw.get(high), 'axis': move_entity(axis, theirs), 'at': (move_entity(item, mine), move_entity(item, theirs))}
    level = level_of(before)
    earlier = [row for row in solid.get('holds') or [] if row.get('level', level) == level]
    return {**solid, 'holds': [*earlier, *({**row, 'level': level} for row in holds)], 'lines': [*of_this_file(before, 'lines'), {'name': line['name'], 'parent': line['parent'], 'level': level, 'rows': rows, **stop,
            'world': [item for _, item in asks], 'drawn': _drawn(before)}]}


def mate_asks(solid, before, parent, landed, target, line, kind, distance, angle, flip):
    """The same for a mate line (Constrain)."""
    from mtstudio.kernel.geometry_mechanism import move_entity
    mine = own_shape(solid, before)[1].Inverted()
    theirs = move_entity(target, own_shape(parent)[1].Inverted()) if parent is not None else target
    return {**solid, 'lines': [*of_this_file(before, 'lines'), {'name': line['name'], 'parent': line['parent'], 'level': level_of(before), 'world': [target], 'drawn': _drawn(before),
            'rows': [_row(kind, move_entity(landed, mine), theirs, distance, angle, flip)]}]}


# ---------------------------------------------------------------- parts that hang on each other in a ring
def _drawn(solid):
    """Where a part stood before its first line, as 12 numbers: its place in the file."""
    move = own_shape(solid)[1]
    return [move.Value(i, j) for i in range(1, 4) for j in range(1, 5)]


def _from(matrix, start, pose):
    """A move of a part from `start`, as the move that takes it to the same place from `pose`."""
    from OCP.gp import gp_Trsf
    from mtstudio.kernel.geometry_mechanism import _matrix
    move = gp_Trsf()
    move.SetValues(*(value for row in matrix for value in row))
    return _matrix(move.Multiplied(start).Multiplied(pose.Inverted()))


def _ring_starts(parts, poses, pick_rows):
    """Where the parts of a ring are solved from: where their lines left them one after another, or where the file places them when they meet their
    lines better there. A ring can be closed two ways, so this is also how a pose the user dragged it to is kept (2026-12-14)."""
    from OCP.gp import gp_Trsf
    from mtstudio.kernel import geometry_mateset as solver
    drawn = []
    for part, pose in zip(parts, poses):
        line = next(iter(of_this_file(part, 'lines')), None)
        there = pose
        if line and line.get('drawn'):
            there = gp_Trsf()
            there.SetValues(*line['drawn'])
        drawn.append(there)

    def miss(starts):
        picks, mates, _ = pick_rows(starts)
        return sum(solver.solve(picks, mates, len(parts), iterations=0)['errors'])
    return drawn if miss(drawn) < miss(poses) - 1e-9 else poses


def ring(raw):
    """The parts of a ring (a crank, a rod, a rocker, the frame) moved together until every line of each holds: kinds is ["lines", part, part ...], one
    name per solid of `parts`. They come as their lines left them one after another, and are solved from there."""
    from mtstudio.kernel import geometry_mateset as solver
    from mtstudio.kernel.geometry_kernel import _transformed
    from mtstudio.kernel.geometry_mechanism import _add, _apply_vector, _dot, _sub, move_entity
    from mtstudio.kernel.mate_notes import note
    parts, names = list(raw['parts']), [str(word) for word in raw['kinds'][1:]]
    poses = [own_shape(part)[1] for part in parts]
    number = {name: index for index, name in enumerate(names, 1)}

    def pick_rows(poses):
        picks, mates, whose = [], [], []
        for index, part in enumerate(parts, 1):
            for line in of_this_file(part, 'lines'):
                other = number.get(line['parent'], 0)
                for row, there in zip(line['rows'], line['world']):
                    target = move_entity(row['b'], poses[other - 1]) if other else there
                    picks.append((move_entity(row['a'], poses[index - 1]), target))
                    mates.append({'kind': row['kind'], 'from': index, 'to': other, 'distance': row['distance'], 'angle': row['angle'], 'flip': row['flip']})
                    whose.append(line['name'])
        return picks, mates, whose
    starts = _ring_starts(parts, poses, pick_rows)
    picks, mates, whose = pick_rows(starts)
    fixed = {i for i, part in enumerate(parts, 1) if str((part.get('properties') or {}).get('Grounded', '')).lower() in ('yes', 'true')}
    if not fixed and all(mate['to'] for mate in mates):
        fixed = {1}      # nothing outside the ring holds it: the part the first line is written onto stays
    result = solver.solve(picks, mates, len(parts), fixed=fixed)
    off = list(dict.fromkeys(whose[k] for k, error in enumerate(result['errors']) if error > solver.MET * 10))
    if off:
        raise ValueError(f"{', '.join(names)} hang on each other in a ring, and it cannot be closed: no place of the parts meets {' and '.join(off)}. Change a size, or take one of those lines out")
    moved = []
    for solid, (R, t, c), start, pose in zip(parts, result['poses'], starts, poses):
        shift = c + t - R @ c
        matrix = [[float(R[i][0]), float(R[i][1]), float(R[i][2]), float(shift[i])] for i in range(3)]
        if start is not pose:
            matrix = _from(matrix, start, pose)
        still = all(abs(matrix[i][j] - (1.0 if i == j else 0.0)) < 1e-9 for i in range(3) for j in range(4))
        moved.append(solid if still else _transformed(solid, kind='frame', matrix=matrix))
    for index, part in enumerate(moved, 1):
        for line in part.get('lines') or []:
            if not line.get('stop') or line.get('low') is None:
                continue
            other = number.get(line['parent'], 0)
            here, there = own_shape(part, parts[index - 1])[1], own_shape(moved[other - 1], parts[other - 1])[1] if other else None
            if there is None:
                continue
            a, b, axis = move_entity(line['at'][0], here), move_entity(line['at'][1], there), move_entity(line['axis'], there)
            turns = line['stop'] == 'revolute'
            value = _about(axis['d'], b['d'], a['d']) if turns else _dot(_sub(a['p'], b['p']), axis['d'])
            low, high = float(line['low']), float(line['high'])
            if value < low - 1e-6 or value > high + 1e-6:
                say = (lambda v: f'{math.degrees(v):.4g} deg') if turns else (lambda v: f'{v * 1000:.4g} mm')
                note(f"{line['name']} stands at {say(value)} in the ring, outside its {say(low)} to {say(high)}")
    return {'solid': moved[0], 'solids': moved, 'freedom': result['freedom'], 'redundant': result['redundant'], 'status': solver.status(result)}


def follow(raw):
    """Every body of a part taken where the ring put the one its lines are on: kinds is ["follow"], ground the body as the ring gives it."""
    from mtstudio.kernel.geometry_mechanism import _matrix
    from mtstudio.kernel.geometry_kernel import _transformed
    done, parts = raw['ground'], list(raw['parts'])
    lead = next((index for index, part in enumerate(parts) if of_this_file(part, 'lines')), 0)
    move = own_shape(done)[1].Multiplied(own_shape(parts[lead])[1].Inverted())
    rows = _matrix(move)
    still = all(abs(rows[i][j] - (1.0 if i == j else 0.0)) < 1e-9 for i in range(3) for j in range(4))
    moved = [done if index == lead else part if still else _transformed(part, kind='frame', matrix=rows) for index, part in enumerate(parts)]
    return {'solid': moved[lead], 'solids': moved, 'freedom': 0, 'redundant': 0, 'status': ''}
