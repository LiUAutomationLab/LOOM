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

from mtstudio.studio.joint_frames import PICK_METRES, READS, _number, solid_build

SIDES = (('fromPoint', 'solid', 'fromEntity'), ('toPoint', 'parent', 'toEntity'))


def face_name(root: Path, path: str, source: str, solid: str, point: list) -> str:
    """The name of the step that made the face of `solid` (module.port) nearest `point` (metres), as written in a pick: '' when it cannot be told."""
    from mtstudio.kernel import face_provenance
    from mtstudio.kernel.geometry_kernel import _unique_faces, build_shape
    from mtstudio.kernel.geometry_mechanism import _nearest
    from mtstudio.kernel.pick_memory import maker_text
    from mtstudio.studio.studio_face_makers import _registered
    built, wireframe = solid_build(root, path, source, solid)
    if built is None:
        return ''
    _registered(wireframe.get('program_trace'))
    shape = build_shape(built['build'])
    face, _ = _nearest(shape, _unique_faces(shape), point)
    if face is None:
        return ''
    return maker_text(face_provenance.maker_of(shape, face, 'face'))


def named_picks(root: Path, path: str, source: str, known: set, current: dict, bindings: dict) -> dict:
    """`bindings` with each fresh face pick (a Pick of six numbers in metres, as the window sends it) given its face's name; a pick already
    named, a point read from a module, an edge pick or a pick whose face cannot be told is left as it is."""
    out = dict(bindings)
    for point_port, solid_port, entity_port in SIDES:
        text = bindings.get(point_port)
        if point_port not in known or not isinstance(text, str):
            continue
        pick = PICK_METRES.match(text)
        if not pick or pick.group(7) or pick.group(4) is None:
            continue
        if str(bindings.get(entity_port, current.get(entity_port, '"face"')) or '').strip().strip('"') == 'edge':
            continue
        solid = bindings.get(solid_port, current.get(solid_port))
        values = [_number(group) for group in pick.groups()[:6]]
        if not solid or not READS.match(str(solid)) or None in values:
            continue
        try:
            name = face_name(root, path, source, str(solid), values[:3])
        except Exception:       # noqa: BLE001 - the name is a help: the pick stands without it
            name = ''
        if name and '"' not in name:
            out[point_port] = text.rstrip()[:-1].rstrip() + f', "{name}")'
    return out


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
    if text('toFrame').strip('"') == 'parent' and side == 'to':
        raise ValueError(f'{name} gives its target on the parent already (toFrame "parent"): the frame would be placed twice')
    from mtstudio.studio.joint_frames import parent_pose
    if side == 'to' and params.get('source_path') and parent_pose(root, str(params['source_path']), source, solid)[1]:
        raise ValueError(f'{solid.split(".")[0]} is moved by joints or mates: a frame at this point would stay behind when it moves. '
                         'Give the target on the parent instead (toFrame "parent", which the panel writes for a pick on a moving part)')
    snap = 'edge' if text(entity_port).strip('"') == 'edge' else 'face'
    frame = _free_name(source, f'{solid.split(".")[0]}_frame')
    changed, _, made = insert_module(root, source, {'class': 'Geometry.Joints.JointOrigin', 'name': frame, 'after': solid.split('.')[0],
                                                    'bindings': {'solid': solid, 'at': pick, 'name': f'"{frame}"', 'snap': f'"{snap}"'}})
    frame = made['name']
    changed, _, _ = edit_module(root, changed, {'name': name, 'bindings': {point_port: f'{frame}.point'}})
    return changed, f'Saved the {"target" if side == "to" else "part"} pick of {name} as the frame {frame} on {solid.split(".")[0]}', {'name': frame}

