"""A mate of the assembly that moves a part inside a flexible sub-assembly (gap audit 2026-12-13, AS-008): `component.reach`.

  component.reach   {name, part, face | mesh, at, onto: a part or its body, ontoFace | onto: {mesh, at}, kind?, flip?}: part `part` of sub-assembly `name` moves,
                    as far as its own mates in there allow, until the face meets the one of the other part, and follows it when that moves
                    {name, part, reset: true}: the mate goes away again

The pose is worked out at every build (kernel/ops/mate_inside.py, with the solver of kernel/mates_together.py) and given to the start of the mate that
holds the part, which the sub-assembly's file takes as an input (inner_pose.py): other places that use the sub-assembly stay as they were. Only the part
clicked moves: a part further along a chain of joints cannot pull the ones before it, and a hinge or slide line that is turned by its own value has no
start to give. Both are refused in words."""
from __future__ import annotations

import re
from pathlib import Path

from mtstudio.studio.assembly_levels import _sc, boxes, is_subassembly, set_bindings

CLASS = 'Geometry.Assembly.MateInside'


def _clicked(root, source, bodies, pick, what) -> tuple[str, str, list | None, bool]:
    """(the body as the file names it, the name of the face clicked, a point that tells it from others of the name, whether it is round)."""
    from mtstudio.kernel.ops.part_link import _nearest_to, _own, moved_points, picked_points
    from mtstudio.studio.assembly_commands import reference_of
    from mtstudio.studio.in_place import _said_name
    body = next((body for _, body in bodies if str(body.get('id')) == str(pick.get('mesh'))), None)
    if body is None or not pick.get('at'):
        raise ValueError(f'Click a face of {what}')
    rows, pose = _own(body)
    point = moved_points([[float(value) for value in pick['at']]], pose.Inverted())[0]
    row = min(rows, key=lambda one: _nearest_to(point, one['face']))
    if row['kind'] not in ('flat', 'round', 'wall'):
        raise ValueError(f'That face of {what} is neither flat nor round. Click another one')
    name, take = _said_name(row), 'face' if row['kind'] == 'flat' else 'axis'
    try:
        picked_points(rows, take, [name], None)
        near = None
    except ValueError:
        near = [round(value, 9) for value in point]
    return reference_of(source, body['id']), name, near, take == 'axis'


def _named(root, source, name, face) -> str:
    """The body a part given by name is, as the file names it."""
    if not re.fullmatch(r'[\w.]+', face or ''):
        raise ValueError('Say which face: its name, as in box.top, or a click on it')
    if '.' in name:
        return name
    reference, kind = _sc().standing_body(root, source, name)
    if kind == 'List<Solid>':
        raise ValueError(f'{name} has several bodies: say which, as in {reference}[0]')
    return reference


def _inside(root, source, name, part) -> str:
    """The body of a member of a sub-assembly, as the file shows it."""
    from mtstudio.studio.assembly_levels import members_of
    members = [row['name'] for row in members_of(is_subassembly(root, source, name))]
    if part not in members:
        raise ValueError(f'{part or "That"} is not a part of {name}: it has {", ".join(members)}')
    reference, kind = _sc().standing_body(root, source, name)
    return f'{reference}[{members.index(part)}]' if kind == 'List<Solid>' else f'{name}.{part}'


def step_for(source, name, key) -> str | None:
    """The MateInside step that gives this start of a sub-assembly."""
    rows = _sc()._rows(source)
    span = (rows.get(name) or {}).get('binding_spans', {}).get(key)
    step = span and re.fullmatch(r'\s*(\w+)\.start\s*', source[slice(*span)])
    return step[1] if step and (rows.get(step[1]) or {}).get('class') == CLASS else None


def away(source, name, key) -> str:
    from mtstudio.studio.part_levels import _without
    step = step_for(source, name, key)
    source = set_bindings(source, name, {key: None})
    return _without(source, [step]) if step else source


def reach(root, source: str, params: dict) -> tuple[str, str, dict]:
    from mtstudio.studio.in_place import built, owned, points_text
    from mtstudio.studio.inner_pose import _holder, _opened
    from mtstudio.studio.mates_both_ways import closed, opened as long_mates
    from mtstudio.studio.part_levels import _read, _write
    sc, path = _sc(), str(params.get('source_path') or '')
    name, part = str(params.get('name') or ''), str(params.get('part') or '')
    method = is_subassembly(root, source, name)
    if '.Variant_' in sc._row(source, name)['class']:
        raise ValueError(f'{name} is in a configuration of its own: use the sub-assembly as drawn')
    target = Path(root) / method['source_path']
    raw, text = _read(target)
    text = long_mates(text)
    holder = _holder(text, method, part)
    key = f'{holder}_start'
    if params.get('reset') in (True, 'true', 1):
        if not step_for(source, name, key):
            raise ValueError(f'No mate of this assembly moves {part} inside {name}')
        return away(source, name, key), f'{part} is back where the file of {name} puts it', {'name': name}
    bodies = owned(root, source, built(root, path, source))
    if params.get('mesh'):
        body, face, near, turned = _clicked(root, source, bodies, params, part)
    else:
        face, near, turned = str(params.get('face') or ''), None, False
        body = _named(root, source, _inside(root, source, name, part), face)
    onto = params.get('onto')
    if isinstance(onto, dict):
        other, other_face, other_near, other_turned = _clicked(root, source, bodies, onto, 'the other part')
    else:
        other_face, other_near, other_turned = str(params.get('ontoFace') or ''), None, turned
        other = _named(root, source, str(onto or ''), other_face)
    owner = next((own for own, one in bodies if params.get('mesh') and str(one['id']) == str(params['mesh'])), name)
    if owner != name:
        raise ValueError(f'That is not a part of {name}: click a face of {part}')
    if next((own for own, one in bodies if isinstance(onto, dict) and str(one['id']) == str(onto.get('mesh'))), other.split('.')[0]) == name:
        raise ValueError(f'Both faces are in {name}: mate them in its own file')
    if turned != other_turned and not params.get('kind'):
        raise ValueError('One face is flat and the other round: click two flat ones or two round ones')
    kind = str(params.get('kind') or ('concentric' if turned else 'coincident'))
    opened = _opened(text, holder)
    changed = away(source, name, key)
    step = sc._unique(changed, f'{name}_{part}_reach', CLASS)
    values = [f'part = {body}', f'face = "{face}"', *([f'near = {points_text([near])[1:-1]}'] if near else []), f'onto = {other}', f'ontoFace = "{other_face}"',
              *([f'ontoNear = {points_text([other_near])[1:-1]}'] if other_near else []), *([f'kind = "{kind}"'] if kind != 'coincident' else []),
              *(['flip = true'] if params.get('flip') in (True, 'true', 1) else [])]
    at, indent = sc._row(changed, name)['span'][0], sc._indent(changed, sc._rows(changed))
    changed = changed[:at] + f'module {CLASS} {step};' + ''.join(f'\n{indent}{step}.{line};' for line in values) + f'\n{indent}' + changed[at:]
    changed = set_bindings(changed, name, {key: f'{step}.start'})
    standing = boxes(root, path, source) if opened != text else None
    try:
        if standing is not None:
            _write(target, closed(root, method['source_path'], raw.decode('utf-8-sig').replace('\r\n', '\n'), opened), raw)
            if boxes(root, path, source) != standing:
                raise ValueError(f'{name} would change where it is used: nothing was changed')
        built(root, path, changed)
    except Exception:
        if standing is not None:
            target.write_bytes(raw)
        raise
    return changed, f'{part} in {name} reaches {other_face} of {other.split(".")[0]}. Only this {name} changes', {'name': name, 'step': step}


READ_COMMANDS: dict = {}
EDIT_COMMANDS = {'component.reach': ('A part inside a sub-assembly moves, as far as its own mates allow, until a face of it meets a part of this assembly',
                                     'name: the sub-assembly; part; face: its name, or mesh and at of a click; onto: a part with ontoFace, or {mesh, at}; kind?: coincident | concentric | parallel; flip? | reset: true', reach)}
