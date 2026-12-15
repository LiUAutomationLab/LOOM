"""Copy a mated part with its mates (gap audit 2026-12-13, AS-027) and into every like hole (AS-028).

  component.copy_mated   {name, targets?: {mate: {at: [x, y, z], way?, parent?, entity?}}, new_name?}: another of the same part, held by copies of its mates. A
                         mate given a target goes onto the face or edge clicked; the others keep theirs. (metres, the assembly's axes)
  component.every_hole   {name, linked?}: one mated copy in each other hole of that size on the same face of the part it stands in. Holes that have a part
                         already are left. linked: one Component pattern step instead, whose copies follow the first.
  component.mates_of     read: the mates that hold a part, in order, with what each is on

What is copied is the part's own step and the steps between it and the body drawn: its mates, joints, places, material and joint origins. Everything
else those steps read (the parent, a point, a parameter) is shared with the first."""
from __future__ import annotations

import math
import re

THROUGH = re.compile(r'^Geometry\.(?:Operations\.(?:AssignMaterial|SetProperty\w*|TranslateSolid|RotateSolid|PlaceSolids?|MoveSolid|TransformSolid)|Joints\.JointOrigin|Construction\.CoordinateSystem)$')
MANY = 'Geometry.Joints.MateSet'
BODY_PORTS = ('solid', 'solids', 'parts', 'fromSolid')
# picks on the part's own step (a fastener put in a hole): the pick inputs and the body they are on
OWN_PICKS = ((('at', 'opening'), 'solid'), (('axisAt',), 'axisSolid'), (('axisAt',), 'solid'))


def chain_of(root, source: str, name: str) -> list[str]:
    """The steps that take part `name` from its own step to the body drawn, its own first."""
    from mtstudio.studio import studio_commands as sc
    from mtstudio.studio.assembly_mates import is_mate
    rows = sc._rows(source)
    sc._row(source, name)
    chain = [name]
    while True:
        read = re.compile(r'(?<![\w.])' + re.escape(chain[-1]) + r'\.\w+')
        after = [key for key, row in rows.items() if key not in chain and (is_mate({'class': row['class']}) or THROUGH.match(row['class']))
                 and any(read.search(sc.source_binding(source, row, port)) for port in BODY_PORTS)]
        if not after:
            return chain
        if len(after) > 1:
            raise ValueError(f'{chain[-1]} is used by {" and ".join(after)}: it cannot be told which of them holds {name}')
        chain.append(after[0])


def _mates_in(source, chain):
    from mtstudio.studio import studio_commands as sc
    from mtstudio.studio.assembly_mates import is_mate
    rows = sc._rows(source)
    return [key for key in chain[1:] if is_mate({'class': rows[key]['class']}) and rows[key]['class'] != 'Geometry.Joints.JointOrigin']


def mates_of(root, payload: dict) -> dict:
    from mtstudio.studio import studio_commands as sc
    from mtstudio.studio.fixed_base import _record
    source, name = payload['source'], str((payload.get('params') or {}).get('name') or '')
    rows, record = sc._rows(source), {row['name']: row for row in _record(source)['mates']}
    text = lambda key, port: sc.source_binding(source, rows[key], port).strip('"')
    out = []
    for key in _mates_in(source, chain_of(root, source, name)):
        about = record.get(key) or {}
        out.append({'name': key, 'class': rows[key]['class'], 'kind': text(key, 'kind'), 'parent': about.get('parent'), 'face': _face_words(text(key, 'toPoint')),
                    'pick': 'toPoint' in rows[key]['binding_spans'], 'origin': text(key, 'parentOrigin')})
    return {'name': name, 'mates': out}


def _face_words(text: str) -> str:
    """The name beside a pick, "plate.box+plate.hole" -> "plate.box and plate.hole"."""
    found = re.search(r'"([^"]+)"\s*\)\s*$', text or '')
    return found.group(1).replace('+', ' and ') if found else ''


def next_name(taken: set[str], name: str) -> str:
    """bolt -> bolt_2, bolt_1 -> bolt_2, hole7 -> hole8: the next one free."""
    found = re.fullmatch(r'(.*?)(_?)(\d+)', name)
    stem, count = (found[1] + found[2], int(found[3]) + 1) if found and found[1] else (f'{name}_', 2)
    while f'{stem}{count}' in taken:
        count += 1
    return f'{stem}{count}'


def copy_chain(root, source: str, name: str, changes: dict, new_name: str | None = None) -> tuple[str, str, dict]:
    """(source, the new part's name, {old step: new step}): the steps of `name` written again at the end. `changes`: {step: {port: text}} for the copies."""
    from mtstudio.studio import studio_commands as sc
    rows, chain = sc._rows(source), chain_of(root, source, name)
    for key in chain:
        if rows[key]['class'] == MANY:
            raise ValueError(f'{name} is held by {key}, which places several parts together: put the copy in by itself and mate it')
        if key in sc._repeated(source):
            raise ValueError(f'{key} is written in several branches: copy it in the text')
    names, taken = {}, set(rows) | set(sc._suppressed(source))
    for key in chain:
        names[key] = sc._unique(source, new_name, rows[name]['class']) if key == name and new_name else next_name(taken, key)
        taken.add(names[key])
    own = re.compile(r'(?<![\w.])(' + '|'.join(re.escape(key) for key in sorted(names, key=len, reverse=True)) + r')(?=\.)')
    indent, lines = sc._indent(source, rows), []
    for key in chain:
        row = rows[key]
        texts = {port: source[a:b].strip() for port, (a, b) in row['binding_spans'].items()}
        texts = {port: own.sub(lambda match: names[match[1]], value) if port != 'toPoint' else value for port, value in texts.items()}
        texts.update({port: value for port, value in (changes.get(key) or {}).items() if value is not None})
        lines += [f"{indent}module {row['class']} {names[key]};", *(f'{indent}{names[key]}.{port} = {value};' for port, value in texts.items())]
    section = sc._algorithm(source)
    at = section['end'] - 1
    while at > section['open'] + 1 and source[at - 1].isspace():
        at -= 1
    changed = source[:at] + '\n' + '\n'.join(lines) + source[at:]
    last, exposed = chain[-1], sc._exposed_names(source)
    if last in exposed or not exposed:
        changed, _ = _show(root, source, changed, last, names)
    return changed, names[name], names


def _show(root, source, changed, last, names):
    """An output for the copy like the first's, under the copy's own name."""
    from mtstudio.language.mt_source_document import mask, sections
    from mtstudio.studio import studio_commands as sc
    section = next(row for row in sections(changed) if row['name'] == 'methodSignature')
    found = [match for match in sc.OUTPUT_LINE.finditer(mask(changed), section['open'], section['end']) if match.group(4) == last]
    if not found:
        return changed, False
    line = found[-1]
    taken = set(re.findall(r'\boutput\s+[\w<>, ]+?\s+(\w+)\s*(?:source\b|;)', mask(changed)[section['open']:section['end']]))
    label, count = next(iter(names.values())), 2
    while label in taken:
        label, count = f'{next(iter(names.values()))}{count}', count + 1
    begin = changed.rfind('\n', 0, line.start()) + 1
    indent = re.match(r'\s*', changed[begin:line.start()]).group(0)
    end = sc.past_comment(changed, line.end())
    return changed[:end] + f'\n{indent}output {line.group(2)} {label} source steps.{names[last]}.{line.group(5)};' + changed[end:], True


def copy_mated(root, source: str, params: dict) -> tuple[str, str, dict]:
    from mtstudio.studio import studio_commands as sc
    from mtstudio.studio.joint_frames import on_parent
    from mtstudio.studio.part_snap import _numbers, pick
    from mtstudio.studio.pick_names import named_picks
    name, path = str(params.get('name') or ''), str(params.get('source_path') or '')
    chain, targets = chain_of(root, source, name), params.get('targets') or {}
    mates, rows = _mates_in(source, chain), sc._rows(source)
    if not mates:
        raise ValueError(f'{name} has no mates: use Copy and Paste, or Insert another one')
    wrong = [key for key in targets if key not in mates]
    if wrong:
        raise ValueError(f'{wrong[0]} is not a mate of {name}. Its mates: {", ".join(mates)}')
    if not targets:
        raise ValueError('Click at least one new face: with the same faces the copy would stand inside the first')
    changes = {}
    for key, target in targets.items():
        row, at = rows[key], _numbers(target.get('at'), 'at')
        known = {port['name'] for port in sc._method(root, row['class']).get('parameters', [])} | {'solid', 'parent'}
        if target.get('origin') and 'parentOrigin' in known:
            changes[key] = {'parentOrigin': f'"{target["origin"]}"', **({'parent': sc._standing_reference(root, source, target['parent'])} if target.get('parent') else {})}
            continue
        if at is None:
            raise ValueError(f'Click the new face for {key}')
        if 'toPoint' not in known:
            raise ValueError(f'{key} joins two joint origins: name the origin the copy goes on (origin)')
        given = {'toPoint': pick(at, _numbers(target.get('way'), 'way'))}
        if target.get('parent'):
            given['parent'] = sc._standing_reference(root, source, target['parent'])
        if target.get('entity') in ('face', 'edge') and 'toEntity' in known:
            given['toEntity'] = f'"{target["entity"]}"'
        parent = given.get('parent') or sc.source_binding(source, row, 'parent')
        from mtstudio.studio.fixed_base import part_behind
        if part_behind(source, parent) == name:
            raise ValueError(f'{key}: that face is on {name} itself. Click the part the copy goes on')
        given = named_picks(root, path, source, known, {'parent': parent}, {'parent': parent, **given})
        given = on_parent(root, path, source, '', known, {'parent': parent}, given)      # a click is where the parent is now; the mate keeps it on the parent
        if 'toFrame' in known and 'toFrame' not in given:
            given['toFrame'] = '"world"'
        changes[key] = given
    changed, copy, names = copy_chain(root, source, name, changes, params.get('new_name') or None)
    kept = [key for key in mates if key not in targets]
    note = f' ({", ".join(kept)} kept {"its" if len(kept) == 1 else "their"} face)' if kept else ''
    return changed, f'Copied {name} with its mates: {copy}{note}', {'name': copy, 'steps': names}


def _own_frame(root, path, source, row, reference):
    """(the part a pick lies on, in the coordinates the pick is written in, the move from those to where the part stands or None)."""
    from mtstudio.kernel.geometry_kernel import build_shape
    from mtstudio.kernel.geometry_mechanism import moves_of
    from mtstudio.studio import studio_commands as sc
    from mtstudio.studio.part_snap import bodies_of
    mesh = bodies_of(root, path, source, reference)[0][1]
    shape = build_shape(mesh['build'])
    if sc.source_binding(source, row, 'toFrame').strip('"') != 'parent':
        return shape, None
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    pose = moves_of({'build': mesh['build']})[0]
    return BRepBuilderAPI_Transform(shape, pose.Inverted(), True).Shape(), pose


def _picks(text: str) -> list[tuple[list[float], str]]:
    """The picks of an input as ([x, y, z (, nx, ny, nz)] in metres, as written)."""
    from mtstudio.studio.pick_names import _in_metres
    return [(found[0], item) for item in re.findall(r'Pick\((?:[^()"]|"[^"]*")*\)', text or '') if (found := _in_metres(item))]


def _target_moved(root, path, source, row, reference, pose, shift) -> str:
    """A mate's target on the next hole, with the name of the edge or face there: the first's name would draw it back to the first hole."""
    from mtstudio.kernel.geometry_mechanism import _apply_point, _apply_vector
    from mtstudio.studio import studio_commands as sc
    from mtstudio.studio.joint_frames import on_parent
    from mtstudio.studio.part_snap import pick
    from mtstudio.studio.pick_names import named_picks
    text = sc.source_binding(source, row, 'toPoint')
    (numbers, _), = _picks(text)[:1]
    at, way = [value + step for value, step in zip(numbers[:3], shift)], numbers[3:]
    if pose is not None:
        at, way = _apply_point(pose, at), _apply_vector(pose, way) if way else way
    known = {'toPoint', 'toFrame'}
    entity = {'parent': reference, 'toEntity': sc.source_binding(source, row, 'toEntity') or '"face"'}
    given = named_picks(root, path, source, known, entity, {'parent': reference, 'toPoint': pick(at, way)})
    return on_parent(root, path, source, '', known, {}, given)['toPoint'] if pose is not None else given['toPoint']


def _moved(text: str, shift) -> str:
    for numbers, written in _picks(text):
        name = re.search(r',\s*"[^"]*"\s*\)$', written)
        values = [f'{(value + step) * 1000:.7g} mm' for value, step in zip(numbers[:3], shift)] + [f'{value:.6g}' for value in numbers[3:]]
        text = text.replace(written, 'Pick(' + ', '.join(values) + (name.group(0) if name else ')'))
    return text


def like_holes(shape, hole) -> list[dict]:
    """The other holes of that size that open on the same flat face: their rims, left to right."""
    from mtstudio.studio.part_snap import EVEN, _around, _flats, _rims
    flats = _flats(shape)
    same = [rim for rim in _rims(shape) if abs(rim['radius'] - hole['rim']['radius']) <= EVEN and math.dist(rim['centre'], hole['rim']['centre']) > EVEN]
    same = [rim for rim in same if (face := _around(rim, flats)) and face['face'].IsSame(hole['face']['face'])]
    from mtstudio.kernel.geometry_hole_alignment import holes_of
    holes = holes_of(shape)      # a round boss has such a rim too: only holes count
    on_axis = lambda rim, row: math.dist(rim['centre'], [a + d * sum((c - b) * e for c, b, e in zip(rim['centre'], row['at'], row['axis'])) for a, d in zip(row['at'], row['axis'])]) < 1e-6
    same = [rim for rim in same if any(abs(row['radius'] - hole['radius']) <= EVEN and on_axis(rim, row) for row in holes)]
    return sorted(same, key=lambda rim: [round(value, 6) for value in rim['centre']])


def every_hole(root, source: str, params: dict) -> tuple[str, str, dict]:
    from mtstudio.studio import studio_commands as sc
    from mtstudio.studio.part_snap import hole_at
    from mtstudio.studio.mates_both_ways import with_clicks
    name, path = str(params.get('name') or ''), str(params.get('source_path') or '')
    source = with_clicks(root, path, source)
    rows, chain = sc._rows(source), chain_of(root, source, name)
    found = None
    sides = [(key, ('toPoint',), 'parent') for key in _mates_in(source, chain)] + [(name, ports, body) for ports, body in OWN_PICKS]
    read = []      # (step, its pick inputs, the body, shape, hole, pose)
    for key, ports, body in sides:
        reference, picks = sc.source_binding(source, rows[key], body), _picks(sc.source_binding(source, rows[key], ports[0]))
        if not reference or not picks or not re.fullmatch(r'\w+\.\w+(?:\[\d+\])?', reference):
            continue
        shape, pose = _own_frame(root, path, source, rows[key], reference)
        hole = hole_at(shape, picks[0][0][:3], 'edge')
        if hole:
            read.append((key, ports, reference, shape, hole, pose))
            found = found or read[0]
    if not found:
        raise ValueError(f'No mate of {name} is in a hole: mate it to one hole first')
    key, ports, reference, shape, hole, pose = found
    if any(math.dist(row[4]['rim']['centre'], hole['rim']['centre']) > 1e-6 and row[2] == reference for row in read):
        raise ValueError(f'{name} stands in more than one hole of {reference.split(".")[0]}: copy it with its mates, one at a time')
    rims = like_holes(shape, hole)
    host = reference.split('.')[0]
    size = f'{2000 * hole["radius"]:.4g} mm'
    if not rims:
        raise ValueError(f'{host} has no other {size} hole on that face')
    filled = _filled(root, path, source, chain, reference, shape)
    open_rims = [rim for rim in rims if all(math.dist(rim['centre'], other) > 1e-5 for other in filled)]
    if not open_rims:
        raise ValueError(f'Every other {size} hole on that face of {host} has a part in it already')
    if params.get('linked') in (True, 'true', 1):
        return _linked(root, source, name, reference, hole, rims, open_rims, pose)
    if len(open_rims) > 200:
        raise ValueError(f'{len(open_rims)} holes: more than 200 copies are made by a linked pattern (linked: true)')
    changed, made = source, []
    for rim in open_rims:
        shift = [a - b for a, b in zip(rim['centre'], hole['rim']['centre'])]
        changes = {step: {'toPoint': _target_moved(root, path, source, rows[step], body, turn, shift)} if inputs == ('toPoint',) else
                   {port: _moved(sc.source_binding(source, rows[step], port), shift) for port in inputs if port in rows[step]['binding_spans']}
                   for step, inputs, body, _, _, turn in read if body == reference}
        changed, copy, _ = copy_chain(root, changed, name, changes)
        made.append(copy)
    skipped = len(rims) - len(open_rims)
    return changed, (f'Put {name} in {len(made)} more {size} hole{"s" if len(made) != 1 else ""} of {host}: {", ".join(made)}'
                     + (f'. {skipped} had a part already' if skipped else '')), {'names': made, 'holes': len(rims) + 1}


def _filled(root, path, source, chain, reference, shape) -> list[list[float]]:
    """The mouths of the holes of that body some other part is mated in."""
    from mtstudio.studio import studio_commands as sc
    from mtstudio.studio.part_snap import hole_at
    out = []
    for key, row in sc._rows(source).items():
        if key in chain:
            continue
        for ports, body in ((('toPoint',), 'parent'), *OWN_PICKS):
            picks = _picks(sc.source_binding(source, row, ports[0])) if sc.source_binding(source, row, body) == reference else []
            hole = hole_at(shape, picks[0][0][:3], 'edge') if picks else None
            if hole:
                out.append(hole['rim']['centre'])
                if hole['end']:
                    out.append(hole['end'][0]['centre'])
    return out


def _linked(root, source, name, reference, hole, rims, open_rims, pose):
    """One Component pattern step in the like holes of the body, whose copies follow the first."""
    from mtstudio.kernel.geometry_mechanism import _apply_point
    from mtstudio.studio import studio_commands as sc
    from mtstudio.studio.part_snap import pick
    if len(open_rims) != len(rims):
        raise ValueError('Some of the like holes have a part already: use mated copies, which leave those out')
    at = _apply_point(pose, hole['rim']['on']) if pose is not None else hole['rim']['on']
    return sc.pattern_component(root, source, {'name': name, 'kind': 'holes', 'holeBody': reference, 'holeAt': pick(at)})


READ_COMMANDS = {'component.mates_of': ('The mates that hold a part, in order, and what each is on', 'name', mates_of)}
EDIT_COMMANDS = {
    'component.copy_mated': ('Copy a part with its mates: each mate given a new face goes there, the others keep theirs',
                             'name; targets: {mate: {at: [x, y, z] (m), way?, parent?: the body clicked, entity?: face | edge} | {origin}}; new_name?', copy_mated),
    'component.every_hole': ('Put a mated part in every other hole of that size on the same face, one mated copy each; holes with a part in them are left',
                             'name; linked?: true for one pattern step whose copies follow the first', every_hole)}
