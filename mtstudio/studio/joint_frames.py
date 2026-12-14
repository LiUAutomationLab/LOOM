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
TO_AXIS = ('toNx', 'toNy', 'toNz')


def _number(text) -> float | None:
    try:
        return float(str(text).strip())
    except (TypeError, ValueError):
        return None


def solid_build(root: Path, path: str, source: str, solid: str):
    """The build of the solid `solid` (`module.port`) as the file makes it: (its mesh row, the build's wireframe), from a build of the file with
    that solid as its only output; (None, None) when it does not build."""
    from mtstudio.language.mt_source_document import sections
    from mtstudio.studio.studio_source_editing import authored_workspace
    signature = next((row for row in sections(source) if row['name'] == 'methodSignature'), None)
    if signature is None:
        return None, None
    body = re.sub(r'(?m)^[ \t]*output\s[^;]*;[ \t]*\r?\n?', '', signature['body'])
    body = re.sub(r'\boutput\s[^;]*;', '', body)
    body = body.rstrip() + f'\n    output Solid frameParent source algorithm.{solid.strip()};\n  '
    variant = source[:signature['open'] + 1] + body + source[signature['end'] - 1:]
    workspace = authored_workspace(root, path, variant)
    wireframe = (workspace.get('geometry') or {}).get('wireframe') or workspace.get('wireframe') or {}
    built = next((mesh for mesh in wireframe.get('meshes') or [] if isinstance(mesh, dict) and mesh.get('build')), None)
    return built, (wireframe if built is not None else None)


def parent_pose(root: Path, path: str, source: str, parent: str):
    """The moves the solid `parent` (`module.port`) was given (gp_Trsf, count)."""
    from mtstudio.kernel.geometry_mechanism import moves_of
    built, _ = solid_build(root, path, source, parent)
    if built is None:
        return None, 0
    return moves_of({'build': built['build']})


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
    if not parent or not READS.match(str(parent)) or frame not in (None, 'parent'):
        return bindings      # toFrame "world" written on purpose: the pick is where it was clicked, as it should be
    from OCP.gp import gp_Dir, gp_Pnt
    try:
        pose, count = parent_pose(root, path, source, str(parent))
    except Exception:       # noqa: BLE001 - the parent does not build on its own: the pick stays where it was clicked
        return bindings
    if not count:
        return bindings
    back = pose.Inverted()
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
    if None not in axis and any(axis):
        d = gp_Dir(*axis).Transformed(back)
        out.update({key: f'{value:.6g}' for key, value in zip(TO_AXIS, (d.X(), d.Y(), d.Z()))})
    return out
