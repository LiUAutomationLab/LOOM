"""A joint's target picked on a moving parent, written on the parent (audit AS-020, round 3, 2026-12-09).

A frame joint (RigidJoint, RevoluteJoint, Mate ...) has `toFrame`: world (the class default) takes toPoint and the to axis where the parent is now;
parent takes them in the parent's own coordinates and moves them with the moves the parent was given, so a part fixed to a hinged lid follows the
lid when the hinge turns (geometry_joint_options.on_parent). A face clicked in the 3D view is where the parent is now. So when the panel's parent
has been moved by joints, mates or placements, the panel's picks are taken back into the parent's own coordinates (the inverse of those moves) and
the joint says toFrame "parent". A parent that has not moved keeps the class default: world and parent are the same there.

The window asks for it with `framePicks: <its file path>` on module.insert and module.edit; nothing else changes picks it is given."""
from __future__ import annotations

import re
from pathlib import Path

PICK_METRES = re.compile(r'^\s*Pick\(\s*([^,()"]+?)\s*,\s*([^,()"]+?)\s*,\s*([^,()"]+?)\s*(?:,\s*([^,()"]+?)\s*,\s*([^,()"]+?)\s*,\s*([^,()"]+?)\s*)?(,\s*"[^"]*")?\s*\)\s*$')
READS = re.compile(r'^\s*([A-Za-z_]\w*)\.([A-Za-z_]\w*)\s*$')
BODY = re.compile(r'^\s*[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)?(?:\[\d+\])?\s*$')      # a module's body, or one of a list of them
FROM_AXIS = ('fromNx', 'fromNy', 'fromNz')
TO_AXIS = ('toNx', 'toNy', 'toNz')


def _number(text) -> float | None:
    try:
        return float(str(text).strip())
    except (TypeError, ValueError):
        return None


def solid_build(root: Path, path: str, source: str, solid: str, every: bool = False):
    """The build of the solid `solid` (`module.port`) as the file makes it: (its mesh row, the build's wireframe), from a build of the file with
    that solid as its only output; (None, None) when it does not build. every: `solid` is a list of bodies, and all their mesh rows are given."""
    from mtstudio.language.mt_source_document import sections
    from mtstudio.studio.studio_source_editing import authored_workspace
    signature = next((row for row in sections(source) if row['name'] == 'methodSignature'), None)
    if signature is None:
        return None, None
    body = re.sub(r'(?m)^[ \t]*output\s[^;]*;[ \t]*\r?\n?', '', signature['body'])
    body = re.sub(r'\boutput\s[^;]*;', '', body)
    body = body.rstrip() + f'\n    output {"List<Solid>" if every else "Solid"} frameParent source steps.{solid.strip() if READS.match(solid) else "frameBody"};\n  '
    variant = source[:signature['open'] + 1] + body + source[signature['end'] - 1:]
    if not READS.match(solid):      # one body of a list: an output names a whole result, so it is given a name of its own first
        algorithm = next(row for row in sections(variant) if row['name'] == 'algorithm')
        at = algorithm['end'] - 1
        variant = variant[:at].rstrip() + f'\n    let Solid frameBody = {solid.strip()};\n  ' + variant[at:]
    workspace = authored_workspace(root, path, variant)
    wireframe = (workspace.get('geometry') or {}).get('wireframe') or workspace.get('wireframe') or {}
    for mesh in wireframe.get('meshes') or []:      # a plain cylinder or ball carries no build of its own: its numbers say it
        if isinstance(mesh, dict) and not mesh.get('build') and mesh.get('representation') in ('sphere', 'flat-capped cylinder'):
            from mtstudio.kernel.geometry_kernel import spec_of
            mesh['build'] = spec_of(mesh)
    if every:
        rows = [mesh for mesh in wireframe.get('meshes') or [] if isinstance(mesh, dict) and mesh.get('build')]
        return rows, wireframe
    built = next((mesh for mesh in wireframe.get('meshes') or [] if isinstance(mesh, dict) and mesh.get('build')), None)
    return built, (wireframe if built is not None else None)


def parent_pose(root: Path, path: str, source: str, parent: str):
    """The moves the solid `parent` (`module.port`) was given (gp_Trsf, count)."""
    from mtstudio.kernel.geometry_mechanism import moves_of
    built, _ = solid_build(root, path, source, parent)
    if built is None:
        raise ValueError(f'{parent} does not build')
    return moves_of({'build': built['build']})


def in_own_frames(root: Path, path: str, source: str, known: set, current: dict, bindings: dict, name: str | None = None) -> dict:
    """Fresh clicks of a mate or joint written in the coordinates of the parts they lie on: fromFrame "part", toFrame "parent", and `frames` "parts" for
    a mate set. The place a part was set down beforehand is then nothing to the mate: typing another one, or dragging the fixed part later, made the
    mate look for its face at the old spot and turn the part over (gap audit GAP-066, GAP-090). `name`: the mate being edited, whose part is drawn
    where the mate put it, so a new click on it lies there."""
    if 'frames' in known:
        return _set_in_own_frames(root, path, source, known, current, bindings)
    out = on_parent(root, path, source, '', known, current, bindings)
    pick = PICK_METRES.match(bindings['fromPoint']) if 'fromFrame' in known and isinstance(bindings.get('fromPoint'), str) else None
    values = [_number(group) for group in pick.groups()[:6] if group is not None] if pick else [None]
    part = bindings.get('fromSolid') or bindings.get('solid') or current.get('fromSolid') or current.get('solid')
    written = str(bindings.get('fromFrame', current.get('fromFrame')) or '').strip().strip('"')
    more = str(bindings.get('more', current.get('more')) or '').strip()
    if None in values or not part or not BODY.match(str(part)) or written == 'world' or more not in ('', '[]'):
        return out
    try:
        back = _way_back(root, path, source, str(part), values[:3], name)
    except Exception:       # noqa: BLE001 - the part does not build on its own: the pick stays where it was clicked
        return out
    if back is None:
        return out
    out = {**out, 'fromPoint': _pick_text(values, back, pick.group(7) or ''), 'fromFrame': '"part"'}
    if 'fromNx' in known and written != 'part':      # a typed axis was in the world; one written with fromFrame part is on the part already
        axis = [_number(bindings.get(key, current.get(key))) for key in FROM_AXIS]
        if any(value is not None for value in axis):
            out.update({key: f'{value:.6g}' for key, value in zip(FROM_AXIS, _turned(back, [value or 0.0 for value in axis[:2]] + [1.0 if axis[2] is None else axis[2]]))})
    return out


def _turned(back, way):
    from OCP.gp import gp_Dir
    if not any(way):
        return way
    d = gp_Dir(*way).Transformed(back)
    return [d.X(), d.Y(), d.Z()]


def _pick_text(values, back, named):
    from OCP.gp import gp_Pnt
    q = gp_Pnt(*values[:3]).Transformed(back)
    parts = [f'{value:.9g}' for value in (q.X(), q.Y(), q.Z())]
    if len(values) == 6 and any(values[3:]):
        parts += [f'{value:.6g}' for value in _turned(back, values[3:])]
    return f"Pick({', '.join(parts)}{named})"


def _way_back(root, path, source, part, point, name=None):
    """The move that takes a clicked point back into the part's own coordinates. The part stands where it was before the mate, or, when the mate `name`
    is being edited, where that mate put it: the click lies on one of the two."""
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_joint_options import _distance
    from mtstudio.kernel.geometry_kernel import build_shape
    from mtstudio.kernel.geometry_mechanism import moves_of
    built, _ = solid_build(root, path, source, part)
    if built is None:
        return None
    before = moves_of({'build': built['build']})[0]
    poses, skin = [before], _skin(build_shape(built['build']))
    if name:
        try:
            after, _ = solid_build(root, path, source, f'{name}.solid')
        except Exception:       # noqa: BLE001 - the mate being mended fails: its part is shown, and clicked, where it stood before (AS-075)
            after = None
        if after is not None:
            poses.append(moves_of({'build': after['build']})[0])
    def off(pose):      # how far the click is from the part when it stands at `pose`, measured on the part where it stood before
        q = gp_Pnt(*point).Transformed(before.Multiplied(pose.Inverted()))
        return _distance(skin, [q.X(), q.Y(), q.Z()])
    best = min(poses, key=off) if len(poses) > 1 else before
    return best.Inverted()


def _skin(shape):
    """The faces of a part without the material between them: a point inside a solid is 0 from the solid, not from its skin."""
    from OCP.BRep import BRep_Builder
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS_Compound
    faces, builder, explorer = TopoDS_Compound(), BRep_Builder(), TopExp_Explorer(shape, TopAbs_FACE)
    builder.MakeCompound(faces)
    while explorer.More():
        builder.Add(faces, explorer.Current())
        explorer.Next()
    return faces


def _set_in_own_frames(root, path, source, known, current, bindings):
    """A mate set: every pick of both lists in its own part's coordinates, or none (`frames` is one word for all of them)."""
    from mtstudio.studio.pick_names import _items
    read = lambda port: bindings.get(port, current.get(port))
    if not (isinstance(bindings.get('fromPoints'), str) or isinstance(bindings.get('toPoints'), str)):
        return bindings
    written = str(read('frames') or '').strip().strip('"')
    parts, out = [read('ground'), *(_items(read('parts')) or [])], {}
    if written == 'world':
        return bindings
    for points, numbers, first in (('fromPoints', 'fromParts', 1), ('toPoints', 'toParts', 0)):
        picks, owners = _items(read(points)), _items(read(numbers)) or []
        before = _items(current.get(points)) or [] if written == 'parts' else []      # already in their own coordinates: only the new ones are clicks
        for k, text in enumerate(picks or []):
            pick = PICK_METRES.match(str(text))
            values = [_number(group) for group in pick.groups()[:6] if group is not None] if pick else [None]
            number = _number(owners[k]) if k < len(owners) else first
            if text in before:
                continue
            if None in values or number is None or not 0 <= int(number) < len(parts) or not BODY.match(str(parts[int(number)] or '')):
                return bindings
            try:
                back = _way_back(root, path, source, str(parts[int(number)]), values[:3])
            except Exception:       # noqa: BLE001 - as above
                back = None
            if back is None:
                return bindings
            picks[k] = _pick_text(values, back, pick.group(7) or '')
        if picks is None:
            return bindings
        out[points] = '[' + ', '.join(picks) + ']'
    return {**bindings, **out, 'frames': '"parts"'}


def on_parent(root: Path, path: str, source: str, class_name: str, known: set, current: dict, bindings: dict) -> dict:
    """`bindings` with a toPoint Pick (metres, as the window sends it) and the to axis taken into the parent's own coordinates, and toFrame
    "parent", when the joint has toFrame and its parent (from `bindings`, else `current`, the module's lines now) has been moved. Else as given."""
    if 'toFrame' not in known or not isinstance(bindings.get('toPoint'), str):
        return bindings
    pick = PICK_METRES.match(bindings['toPoint'])
    values = [_number(group) for group in pick.groups()[:6] if group is not None] if pick else []
    named = pick.group(7) or '' if pick else ''      # the face's name written beside the point (AS-010) stays with it
    if not pick or None in values:
        return bindings      # a point read from a module, or written with units: not a click, left as it is
    written = bindings.get('toFrame', current.get('toFrame'))
    frame = str(written).strip().strip('"') if written is not None else None      # None: the class default, world
    parent = bindings.get('parent', current.get('parent'))
    if not parent or not BODY.match(str(parent)) or frame not in (None, 'parent'):
        return bindings      # toFrame "world" written on purpose: the pick is where it was clicked, as it should be
    from OCP.gp import gp_Dir, gp_Pnt
    try:
        pose, count = parent_pose(root, path, source, str(parent))
    except Exception:       # noqa: BLE001 - the parent does not build on its own: the pick stays where it was clicked
        return bindings
    back = pose.Inverted()      # a parent that has not moved yet too: placed or dragged later, the part goes with it (GAP-090)
    q = gp_Pnt(*values[:3]).Transformed(back)
    parts = [f'{q.X():.9g}', f'{q.Y():.9g}', f'{q.Z():.9g}']
    if len(values) == 6 and any(values[3:]):
        d = gp_Dir(*values[3:]).Transformed(back)
        parts += [f'{d.X():.6g}', f'{d.Y():.6g}', f'{d.Z():.6g}']
    out = {**bindings, 'toPoint': f"Pick({', '.join(parts)}{named})", 'toFrame': '"parent"'}
    # the to axis: a new one from the panel, or (switching from the world default) the one written now, is in the world; one already on the parent stays
    given = bindings if frame == 'parent' else {**current, **bindings}
    axis = [_number(given.get(key)) for key in TO_AXIS]
    if frame is None and all(value is None for value in axis):
        axis = [0.0, 0.0, 1.0]       # the class default, which is in the world: it goes on the parent too
    if 'toNx' in known and None not in axis and any(axis):      # a Constrain has no typed axis
        d = gp_Dir(*axis).Transformed(back)
        out.update({key: f'{value:.6g}' for key, value in zip(TO_AXIS, (d.X(), d.Y(), d.Z()))})
    return out
