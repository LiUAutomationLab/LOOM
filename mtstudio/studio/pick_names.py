"""Face names written into the MT beside a mate's picked point, and a pick saved as a frame (audit AS-010, round 3, 2026-12-09).

A mate's face pick is a point and the way the face pointed there: Pick(x, y, z, nx, ny, nz). The kernel remembers which MT step made the face
(kernel.pick_memory, face_provenance), but only while the Studio runs. Here the window's fresh face picks get that step written beside the point,
Pick(x, y, z, nx, ny, nz, "lid.pad"), so the file itself says which face was meant: after an edit that changes the parent's faces (a new hole
nearer the click), and in a fresh Studio, the pick keeps to the face that step made (geometry_mechanism.entity, mate_set).

`joint.pick_frame` saves a mate's picked target as a frame of the parent: a JointOrigin on the parent at the pick (snapped to the face), and the
mate's target reads the frame's point, so the target is named on the part and moves with it (assembly.mates reads it as a `part` target)."""
from __future__ import annotations

import re
from pathlib import Path

from mtstudio.studio.joint_frames import BODY, PICK_METRES, READS, _number, solid_build

SIDES = (('fromPoint', 'solid', 'fromEntity'), ('toPoint', 'parent', 'toEntity'))


def face_name(root: Path, path: str, source: str, solid: str, point: list, what: str = 'face') -> str:
    """The name of the step that made the face of `solid` (module.port) nearest `point` (metres), as written in a pick: '' when it cannot be told.
    An edge is named by the steps of the two faces it lies between, "plate.box+plate.hole"."""
    from mtstudio.kernel import face_provenance
    from mtstudio.kernel.geometry_kernel import _unique_edges, _unique_faces, build_shape
    from mtstudio.kernel.geometry_mechanism import _nearest
    from mtstudio.kernel.pick_memory import maker_text
    from mtstudio.studio.studio_face_makers import _registered
    built, wireframe = solid_build(root, path, source, solid)
    if built is None:
        return ''
    place = _origin_at(built, point)
    if place:
        return place
    _registered(wireframe.get('program_trace'))
    shape = build_shape(built['build'])
    found, gap = _nearest(shape, _unique_edges(shape) if what == 'edge' else _unique_faces(shape), point)
    from mtstudio.kernel.mate_notes import FAR, _size
    if found is None or gap > FAR * _size(shape):      # a click far from the part is not on that face: without the name the build says how far
        return ''
    return maker_text(_here(face_provenance.maker_of(shape, found, what), built, wireframe))


def _here(maker, built, wireframe):
    """`maker` as a step of this file and of the part clicked: alike parts (two screws, the same part in another open file) are known by the name of the
    first one built."""
    from mtstudio.kernel.face_provenance import alike_paths
    if not maker:
        return maker
    if isinstance(maker[0], tuple):
        return tuple(_here(one, built, wireframe) for one in maker)
    chain = [str(step.get('instance_path') or '') for step in built.get('mt_call_chain') or [] if isinstance(step, dict)]
    parts = {'.'.join(path.split('.')[:2]) for path in chain if path.count('.')}
    steps = {str(row.get('instance_path')) for row in wireframe.get('program_trace') or [] if isinstance(row, dict)} | set(chain)
    ranked = [(path in chain, '.'.join(path.split('.')[:2]) in parts, path in steps, -number, path) for number, path in enumerate(alike_paths(maker[0]))]
    best = max(ranked)
    return (best[-1], *maker[1:]) if any(best[:3]) else maker


def _origin_at(built, point):
    """'@seat' when the click landed on the joint origin called seat of the part (the window snaps to it): the mate then goes on the origin wherever the
    part's own file puts it (gap audit AS-065)."""
    import math
    near = [port for port in built.get('ports') or [] if port.get('kind') == 'joint' and math.dist(port['position'], point) < 1e-6]
    return f"@{near[0]['name']}" if near and '"' not in near[0]['name'] else ''


def _with_name(root, path, source, text, solid, what):
    """A fresh pick with the name of the face or edge it lies on written last; anything else as it is."""
    pick = PICK_METRES.match(str(text))
    if not pick or pick.group(7) or (what == 'face' and pick.group(4) is None) or not solid or not BODY.match(str(solid)):
        return text
    values = [_number(group) for group in pick.groups()[:3]]
    if None in values:
        return text
    try:
        name = face_name(root, path, source, str(solid).strip(), values, what)
    except Exception:       # noqa: BLE001 - the name is a help: the pick stands without it
        name = ''
    return text.rstrip()[:-1].rstrip() + f', "{name}")' if name and '"' not in name else text


def _items(text) -> list | None:
    """The items of a written list `[a, f(b, c)]` as texts, or None when it is not one."""
    text = str(text or '').strip()
    if not (text.startswith('[') and text.endswith(']')):
        return None
    out, depth, start = [], 0, 1
    for at, char in enumerate(text[1:-1], 1):
        depth += char in '([{'
        depth -= char in ')]}'
        if char == ',' and depth == 0:
            out.append(text[start:at].strip())
            start = at + 1
    last = text[start:-1].strip()
    return [*out, last] if last else out


def _named_lists(root, path, source, known, current, out):
    """A mate set's picks (fromPoints, toPoints), each named on the part its mate gives (0 the ground, 1.. the parts)."""
    read = lambda port: out.get(port, current.get(port))
    parts = _items(read('parts')) or []
    kinds = _items(read('kinds')) or []
    for points, numbers, entities, first in (('fromPoints', 'fromParts', 'fromEntities', 1), ('toPoints', 'toParts', 'toEntities', 0)):
        picks = _items(out.get(points))
        if points not in known or not picks:
            continue
        owners, whats = _items(read(numbers)) or [], _items(read(entities)) or []
        for k, text in enumerate(picks):
            number = _number(owners[k]) if k < len(owners) else first
            what = 'edge' if (whats[k] if k < len(whats) else '').strip('"') == 'edge' or (kinds[k] if k < len(kinds) else '').strip('"') == 'insert' else 'face'
            if number is None or number != int(number) or number > len(parts) or (number == 0 and not read('ground')):
                continue
            picks[k] = _with_name(root, path, source, text, read('ground') if number == 0 else parts[int(number) - 1], what)
        out[points] = '[' + ', '.join(picks) + ']'


def body_clicked(root: Path, path: str, source: str, lists: set, bindings: dict) -> dict:
    """`bindings` with a whole list of bodies (a sub-assembly's `parts`) given as a mate's part or parent replaced by the body of it the click lies on.
    `lists`: the references that are lists. A mate used to refuse a sub-assembly with "List<Solid> cannot bind to Solid input" (gap audit AS-002)."""
    from mtstudio.kernel.geometry_kernel import _unique_faces, build_shape
    from mtstudio.kernel.geometry_mechanism import _nearest
    out = dict(bindings)
    for point_port, solid_port, _ in SIDES:
        solid, pick = str(bindings.get(solid_port) or '').strip(), PICK_METRES.match(str(bindings.get(point_port) or ''))
        values = [_number(group) for group in pick.groups()[:3]] if pick else [None]
        if solid not in lists or None in values:
            continue
        rows, _ = solid_build(root, path, source, solid, every=True)
        gaps = []
        for number, row in enumerate(rows or []):
            shape = build_shape(row['build'])
            gaps.append((_nearest(shape, _unique_faces(shape), values)[1], number))
        if gaps:
            out[solid_port] = f'{solid}[{min(gaps)[1]}]'
    return out


def named_picks(root: Path, path: str, source: str, known: set, current: dict, bindings: dict) -> dict:
    """`bindings` with each fresh face or edge pick (a Pick of plain numbers in metres, as the window sends it) given its face's or edge's name; a
    pick already named, a point read from a module, or a pick whose face cannot be told is left as it is."""
    out = dict(bindings)
    for point_port, solid_port, entity_port in SIDES:
        text = bindings.get(point_port)
        if point_port not in known or not isinstance(text, str):
            continue
        edge = str(bindings.get(entity_port, current.get(entity_port, '"face"')) or '').strip().strip('"') == 'edge'
        out[point_port] = _with_name(root, path, source, text, bindings.get(solid_port, current.get(solid_port)), 'edge' if edge else 'face')
    if 'fromPoints' in known and 'parts' in known:
        _named_lists(root, path, source, known, current, out)
    return out


def feature_picks(root: Path, path: str, source: str, types: dict, current: dict, bindings: dict, corner: bool = False) -> dict:
    """`bindings` with each fresh pick of a feature on its body (a fillet's edges, a shell's open faces) given the name of what was clicked: the step and the
    sketch line that made it, so it is found however far it moves (audit SK-125). `types`: {input: its type}. `corner`: the picks are corners, named by the faces that meet there (SK-004)."""
    out, solid = dict(bindings), str(bindings.get('solid', current.get('solid')) or '').strip()
    if types.get('solid') != 'Solid' or not BODY.match(solid):
        return out
    shape = built = wireframe = None
    for port, text in bindings.items():
        if types.get(port) not in ('Point', 'List<Point>') or port in ('fromPoint', 'toPoint') or not isinstance(text, str) or 'Pick(' not in text:
            continue
        rows = _items(text) if types[port] == 'List<Point>' else [text]
        for k, row in enumerate(rows or []):
            pick = _in_metres(row)
            if pick is None or pick[1]:
                continue
            values, way = pick[0][:3], pick[0][3:] or None
            try:
                if shape is None:
                    from mtstudio.kernel.geometry_kernel import build_shape
                    from mtstudio.studio.studio_face_makers import _registered
                    built, wireframe = solid_build(root, path, source, solid)
                    if built is None:
                        return out
                    _registered(wireframe.get('program_trace'))
                    shape = build_shape(built['build'])
                name = _clicked_name(shape, values, way, lambda maker: _here(maker, built, wireframe), corner)
            except Exception:       # noqa: BLE001 - the name is a help: the pick stands without it
                name = ''
            if name and '"' not in name:
                rows[k] = row.rstrip()[:-1].rstrip() + f', "{name}")'
        if rows:
            out[port] = '[' + ', '.join(rows) + ']' if types[port] == 'List<Point>' else rows[0]
    return out


ON_EDGE = 1e-3      # of the part's size: a click on a round edge is on its drawn chord, a little off the true curve


def _clicked_name(shape, at, way, here, corner=False):
    """'pad#l2+pad#l3' (an edge, by the faces either side) or 'pad#l2' (a face) of what lies at the click; with a side, box:top+box:right, when the step
    alone fits several. '' when the click is on nothing, or the steps are not known."""
    from mtstudio.kernel.face_provenance import fit_all, sides_of
    from mtstudio.kernel.geometry_kernel import _unique_edges, _unique_faces
    from mtstudio.kernel.geometry_mechanism import _nearest
    from mtstudio.kernel.mate_notes import FAR, _size
    from mtstudio.kernel.pick_memory import maker_text
    if corner:
        from mtstudio.kernel.sketch3d_links import _vertices
        edges, what = _vertices(shape), 'vertex'
    else:
        edges, what = _unique_edges(shape), 'edge'
    found, gap = _nearest(shape, edges, at)
    if what == 'vertex' and (found is None or gap > FAR * _size(shape)):
        return ''
    if what == 'edge' and (found is None or gap > ON_EDGE * _size(shape) or way and not _runs(found, at, way)):
        what, edges = 'face', _unique_faces(shape)
        found, gap = _nearest(shape, edges, at)
        if found is None or gap > FAR * _size(shape):
            return ''
        if way:      # on the edge between two faces: the one that looks the way the click says, not the first of them
            from mtstudio.kernel.geometry_mechanism import _facing_planes
            other, beside = _nearest(shape, _facing_planes(shape, edges, way), at)
            found = other if other is not None and beside <= gap + 1e-7 else found
    sides = sides_of(shape, found, what)
    if not sides or any(not maker_text(maker) for maker, _ in sides):
        return ''
    known = [sides_of(shape, one, what) for one in edges]

    def fits(wanted):
        return sum(len(one) == len(wanted) and fit_all(sorted(wanted, key=lambda part: not part[1]), one) for one in known)
    plain = [(maker, '') for maker, _ in sides]
    written = plain if fits(plain) == 1 else sides
    return '+'.join(maker_text(here(maker)) + (f':{side}' if side else '') for maker, side in written)


def _runs(edge, at, way):
    """Whether the edge runs along `way` at the click: an edge was picked, not the face beside it."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_kernel import FACING_TOLERANCE, _direction_at
    runs = _direction_at(BRepExtrema_DistShapeShape(BRepBuilderAPI_MakeVertex(gp_Pnt(*at)).Vertex(), edge), edge, 'edge')
    return runs is not None and abs(sum(a * b for a, b in zip(runs, way))) >= FACING_TOLERANCE


UNIT_METRES = {'': 1.0, 'm': 1.0, 'cm': 0.01, 'mm': 0.001, 'um': 1e-6, 'in': 0.0254, 'ft': 0.3048}


def _in_metres(text):
    """A written pick as ([x, y, z, nx, ny, nz] in metres, its name text), or None when a value is not a plain number."""
    found = re.fullmatch(r'\s*Pick\((.*?)(,\s*"[^"]*")?\s*\)\s*', text)
    rows = [re.fullmatch(r'\s*([-+]?[\d.]+(?:[eE][-+]?\d+)?)\s*([a-z]*)\s*', item) for item in found.group(1).split(',')] if found else [None]
    if not all(rows) or any(row.group(2) not in UNIT_METRES for row in rows) or len(rows) not in (3, 6):
        return None
    return [float(row.group(1)) * UNIT_METRES[row.group(2)] for row in rows], found.group(2) or ''


def pick_frame(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    """joint.pick_frame: the mate `name`'s target pick (side 'to', default) or its own pick (side 'from') saved as a JointOrigin on that part,
    snapped to the face, and the mate's point read from the frame."""
    from mtstudio.studio.studio_commands import _free_name, _row, edit_module, insert_module
    name = str(params.get('name') or '').strip()
    side = 'from' if str(params.get('side') or 'to').strip() == 'from' else 'to'
    row = _row(source, name)
    point_port, solid_port, entity_port = SIDES[0] if side == 'from' else SIDES[1]
    spans = row.get('binding_spans', {})
    text = lambda port: source[slice(*spans[port])].strip() if port in spans else ''
    pick, solid = text(point_port), text(solid_port)
    if not pick.startswith('Pick('):
        raise ValueError(f'{name}.{point_port} is not a pick in the 3D view ({pick or "not set"}): only a clicked point is saved as a frame')
    if not READS.match(solid):
        raise ValueError(f'{name} has no {solid_port} to put the frame on')
    from mtstudio.studio.joint_frames import _pick_text, parent_pose
    own_port, own_word = ('toFrame', 'parent') if side == 'to' else ('fromFrame', 'part')
    on_part = text(own_port).strip('"') == own_word      # the pick is in the part's own coordinates: the frame is made where the part stands
    pose, moves = parent_pose(root, str(params['source_path']), source, solid) if params.get('source_path') else (None, 0)
    if on_part and pose is None:
        raise ValueError(f'{name} gives this pick on the part ({own_port} "{own_word}"): say which file it is in (source_path) to save it as a frame')
    if on_part and moves:
        metres = _in_metres(pick)
        pick = _pick_text(metres[0], pose, metres[1]) if metres else pick
    if side == 'to' and moves:
        raise ValueError(f'{solid.split(".")[0]} is moved by joints or mates: a frame at this point would stay behind when it moves. '
                         'Give the target on the parent instead (toFrame "parent", which the panel writes for a pick on a moving part)')
    snap = 'edge' if text(entity_port).strip('"') == 'edge' else 'face'
    frame = _free_name(source, f'{solid.split(".")[0]}_frame')
    changed, _, made = insert_module(root, source, {'class': 'Geometry.Joints.JointOrigin', 'name': frame, 'after': solid.split('.')[0],
                                                    'bindings': {'solid': solid, 'at': pick, 'name': f'"{frame}"', 'snap': f'"{snap}"'}})
    frame = made['name']
    # the frame's point is where the part stands, so the mate reads it there
    changed, _, _ = edit_module(root, changed, {'name': name, 'bindings': {point_port: f'{frame}.point', **({own_port: None} if on_part else {})}})
    return changed, f'Saved the {"target" if side == "to" else "part"} pick of {name} as the frame {frame} on {solid.split(".")[0]}', {'name': frame}

