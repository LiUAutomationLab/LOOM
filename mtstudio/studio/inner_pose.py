"""A sub-assembly that stands in another position in each place it is used (gap audit 2026-12-13, AS-008).

  component.pose_parts  read {name}: the parts inside sub-assembly `name` that a mate holds, and whether this one was moved here
  component.pose        {name, part, turn?, dx?, dy?, dz?}: the part moved inside this instance only, as far as its mates allow
                        {name, part, reset: true}: back to where its own file puts it

The mate that holds a part solves from its `start` (the 3D view's drag writes it). Here the sub-assembly's file gets that start as a parameter,
`<mate>_start`, empty by default, so every other place it is used stays as it was, and this instance gives its own. The mates inside do the rest: a
hinge turns, a slide slides, and a part its mates hold still is refused. A mate of the assembly around it moves a part inside with component.reach
(mate_inside.py)."""
from __future__ import annotations

import math
import re
from pathlib import Path

from mtstudio.studio.assembly_levels import _sc, boxes, is_subassembly, members_of, own_text, set_bindings

SOLVED = 'Geometry.Joints.Constrain'
PICK = re.compile(r'\bPick\(([^)"]*)')


def _numbers(params, *keys):
    out = []
    for key in keys:
        text = str(params.get(key) or 0).strip()
        try:
            value = float(re.sub(r'\s*(mm|deg)$', '', text))
        except ValueError:
            raise ValueError(f'{key} is a number, not {text}') from None
        if not math.isfinite(value):
            raise ValueError(f'{key} is a number, not {text}')
        out.append(value)
    return out


def _holder(text: str, method: dict, part: str) -> str:
    """The mate of the sub-assembly's file that leaves `part` where it stands; ValueError when none does."""
    row = next((row for row in members_of(method) if row['name'] == part), None)
    if not row:
        raise ValueError(f'{part} is not a part of that sub-assembly: it has {", ".join(row["name"] for row in members_of(method))}')
    found = re.search(r'\boutput\s+Solid\s+' + re.escape(part) + r'\s+source\s+(?:steps|algorithm)\.(\w+)\.solid\s*;', text)
    step = _sc()._rows(text).get(found.group(1)) if found else None
    if not step or step['class'] != SOLVED:
        raise ValueError(f'No mate holds {part} inside, so there is nothing to move it along: mate it in its own file first')
    return found.group(1)


def pose_parts(root, payload: dict) -> dict:
    from mtstudio.studio.mate_inside import step_for
    source, name = payload['source'], str((payload.get('params') or {}).get('name') or '')
    method = is_subassembly(root, source, name)
    text, given, rows = own_text(root, source, name, method), _sc()._row(source, name)['binding_spans'], []
    for member in members_of(method):
        try:
            mate = _holder(text, method, member['name'])
        except ValueError:
            continue
        rows.append({'name': member['name'], 'mate': mate, 'moved': f'{mate}_start' in given, 'reaches': bool(step_for(source, name, f'{mate}_start'))})
    return {'name': name, 'parts': rows}


def _move(root, path, text, mate, part_reference):
    """The move the mate makes of its part, from where the part is drawn."""
    from mtstudio.kernel.geometry_mechanism import moves_of
    from mtstudio.studio.part_snap import bodies_of
    pose = lambda reference: moves_of({'build': bodies_of(root, path, text, reference)[0][1]['build']})[0]
    return pose(f'{mate}.solid').Multiplied(pose(part_reference).Inverted())


def _axis(root, path, text, mate):
    """(a point on the line the part turns about, its way), metres, in the sub-assembly: the click the mate has on the other part."""
    from OCP.gp import gp_Dir, gp_Pnt
    from mtstudio.kernel.geometry_mechanism import moves_of
    from mtstudio.studio.mates_both_ways import named_place
    from mtstudio.studio.part_snap import bodies_of
    sc = _sc()
    if named := named_place(root, path, text, mate):
        return gp_Pnt(*named[0]), gp_Dir(*named[1])
    row = sc._row(text, mate)
    found = PICK.search(sc.source_binding(text, row, 'toPoint') or '')
    values = [float(v) for v in re.findall(r'-?\d*\.?\d+(?:[eE][-+]?\d+)?', found.group(1))][:6] if found else []
    if len(values) < 6 or not any(values[3:]):
        raise ValueError(f'{mate} has no direction to turn about: give a distance instead')
    point, way = gp_Pnt(*values[:3]), gp_Dir(*values[3:])
    if 'parent' in (sc.source_binding(text, row, 'toFrame') or ''):
        standing = moves_of({'build': bodies_of(root, path, text, sc.source_binding(text, row, 'parent'))[0][1]['build']})[0]
        point, way = point.Transformed(standing), way.Transformed(standing)
    return point, way


def _with_start(text, mate, values: str) -> str:
    """The sub-assembly's text with this start as the default of the mate's start parameter."""
    return re.sub(r'(\bparameter\s+List<Real>\s+' + re.escape(mate) + r'_start\s+default\s+)\[[^\]]*\]', lambda m: m.group(1) + values, text)


def _opened(text, mate) -> str:
    """The sub-assembly's text with the mate's start as a parameter; the same text when it has one."""
    sc, key = _sc(), f'{mate}_start'
    if re.search(r'\bparameter\s+List<Real>\s+' + re.escape(key) + r'\b', text):
        return text
    now = (sc.source_binding(text, sc._row(text, mate), 'start') or '').strip() or '[]'
    if not re.fullmatch(r'\[[-+.\deE,\s]*\]', now):
        raise ValueError(f'{mate} reads its start from another step: move {mate} in its own file')
    return set_bindings(sc._declare(text, key, 'List<Real>', now), mate, {'start': f'inputs.{key}'})


def pose(root, source: str, params: dict) -> tuple[str, str, dict]:
    from OCP.gp import gp_Ax1, gp_Trsf, gp_Vec
    from mtstudio.studio.mates_both_ways import closed, opened as long_mates
    from mtstudio.studio.mate_inside import away, step_for
    from mtstudio.studio.part_levels import _read, _write
    sc, path = _sc(), str(params.get('source_path') or '')
    name, part = str(params.get('name') or ''), str(params.get('part') or '')
    method = is_subassembly(root, source, name)
    if '.Variant_' in sc._row(source, name)['class']:
        raise ValueError(f'{name} is in a configuration of its own: use the sub-assembly as drawn, or set the position in its file')
    target = Path(root) / method['source_path']
    raw, text = _read(target)
    text = long_mates(text)
    mate = _holder(text, method, part)
    key = f'{mate}_start'
    given = sc._row(source, name)['binding_spans'].get(key)
    if params.get('reset') in (True, 'true', 1):
        if not given:
            raise ValueError(f'{part} already stands where its own file puts it')
        return away(source, name, key), f'{part} is back where the file of {name} puts it', {'name': name}
    if given and step_for(source, name, key):
        raise ValueError(f'{part} is held by a mate of this assembly: {step_for(source, name, key)}. Take that away first')
    turn, dx, dy, dz = _numbers(params, 'turn', 'dx', 'dy', 'dz')
    if not any((turn, dx, dy, dz)):
        raise ValueError('Give an angle to turn or a distance to move')
    opened = _opened(text, mate)
    here = _with_start(opened, mate, source[slice(*given)].strip()) if given else opened
    own = sc.source_binding(here, sc._row(here, mate), 'solid')
    before = _move(root, method['source_path'], here, mate, own)
    drag = gp_Trsf()
    if turn:
        drag.SetRotation(gp_Ax1(*_axis(root, method['source_path'], here, mate)), math.radians(turn))
    shift = gp_Trsf()
    shift.SetTranslation(gp_Vec(dx / 1000, dy / 1000, dz / 1000))
    wanted = shift.Multiplied(drag).Multiplied(before)
    words = lambda move: '[' + ', '.join(f'{move.Value(r, c) + 0.0:.17g}' for r in (1, 2, 3) for c in (1, 2, 3, 4)) + ']'
    after = _move(root, method['source_path'], _with_start(opened, mate, words(wanted)), mate, own)
    made = after.Multiplied(before.Inverted())
    turned = math.degrees(made.GetRotation().GetRotationAngle())
    turned = min(turned, 360 - turned)
    was, now = before.TranslationPart(), after.TranslationPart()
    slid = math.dist((was.X(), was.Y(), was.Z()), (now.X(), now.Y(), now.Z())) * 1000
    if turned < 1e-4 and slid < 1e-4:
        raise ValueError(f'The mates inside {name} hold {part} there: it cannot move that way')
    if abs(turned - min(abs(turn) % 360, 360 - abs(turn) % 360)) > 0.01:
        raise ValueError(f'The mates inside {name} let {part} turn {turned:.3g} deg, not {turn:g}')
    changed = set_bindings(source, name, {key: words(after)})
    if opened != text:
        standing = boxes(root, path, source)
        try:
            _write(target, closed(root, method['source_path'], raw.decode('utf-8-sig').replace('\r\n', '\n'), opened), raw)
            if boxes(root, path, source) != standing:
                raise ValueError(f'{name} would change where it is used: nothing was changed')
            boxes(root, path, changed)
        except Exception:
            target.write_bytes(raw)
            raise
    else:
        boxes(root, path, changed)
    how = ' and '.join(([f'turned {turned:.4g} deg'] if turned >= 1e-4 else []) + ([f'moved {slid:.4g} mm'] if slid >= 1e-4 and not turn else []))
    return changed, f'{part} in {name} is {how}. Only this {name} changes', {'name': name, 'turned': turned}


EDIT_COMMANDS = {'component.pose': ('Move a part inside one instance of a sub-assembly, as far as its mates allow; other instances stay', 'name: sub-assembly; part; turn?: deg; dx?, dy?, dz?: mm | reset: true', pose)}
READ_COMMANDS = {'component.pose_parts': ('The parts inside a sub-assembly that can be moved in this instance alone', 'name', pose_parts)}
