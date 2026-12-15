"""An input of a part that follows a neighbour in the assembly (gap audit 2026-12-13: AS-011, SK-135, DM-134, AS-013); in_place.py finds what to follow.

  links.add         edit, assembly {name, input, neighbour, take, faces, near? | target}: the input follows the neighbour. Refused when the part's place
                    would then depend on the link: the place asks for the shape, the shape for the link, and the link for the place
  links.keep        edit, assembly {name?}: the places the links give now become the defaults in the parts' files, for when they are opened alone
  component.link    edit, assembly {name, neighbour, take, faces, near?, as?}: part.bring_in and links.add in one, for agents; the part's file is saved"""
from __future__ import annotations

import math
import re

from mtstudio.studio.assembly_levels import _sc, set_bindings
from mtstudio.kernel.ops.part_link import MOVES
from mtstudio.studio.in_place import bring_in, built, file_of, in_place_pick, other_uses, owned, points_text, pose_of

CLASS = 'Geometry.Assembly.PartLink'
SHIFT = (0.0013, 0.0009, 0.0007)      # metres: a link moved this much shows whether the part's place hangs on it
POINT = re.compile(r'\{\s*coordinates\s*:\s*\[([^\]]*)\]\s*\}')
ONE_VALUE = re.compile(r'^\s*(-?[\d.]+(?:e[-+]?\d+)?)\s*(mm|cm|m|in|ft)\s*$')


def kept_points(text) -> list[list[float]] | None:
    """The points a default says, in metres; None for anything not written as plain points."""
    from mtstudio.language.mt_lexicon import LENGTH_UNITS
    rows = []
    for row in POINT.findall(str(text or '')):
        values = [ONE_VALUE.match(item) for item in row.split(',')]
        if len(values) != 3 or not all(values):
            return None
        rows.append([float(value[1]) * LENGTH_UNITS[value[2]] for value in values])
    return rows or None


def face_names(params) -> list[str]:
    faces = params.get('faces') or []
    faces = [faces] if isinstance(faces, str) else [str(name) for name in faces]
    if not faces or not all(re.fullmatch(r'[\w.]+', name) for name in faces):
        raise ValueError('faces: the names of the faces of the neighbour, as in ["box.top", "box.right"]')
    return faces


def add_link(root, source: str, params: dict) -> tuple[str, str, dict]:
    sc, name, port, path = _sc(), str(params.get('name') or ''), str(params.get('input') or ''), str(params.get('source_path') or '')
    known = {row['name']: row for row in sc._all_inputs(sc._method(root, sc._row(source, name)['class']))}
    if known.get(port, {}).get('type') != 'List<Point>':
        raise ValueError(f'{name} has no input {port} that takes the points of a neighbour')
    part, kind = sc.standing_body(root, source, name)
    part += '[0]' if kind == 'List<Solid>' else ''
    if params.get('target'):
        target = _layout_target(root, path, source, str(params['target']))
        rows, said = [f'{target["kind"]} = {target["text"]}'], target['text']
    else:
        neighbour = str(params.get('neighbour') or '')
        if not re.fullmatch(r'\w+\.\w+(\[\d+\])?', neighbour):
            neighbour = _one_body(root, source, neighbour)
        said, take = neighbour.split('.')[0], str(params.get('take') or 'edge')
        if said == name:
            raise ValueError(f'{name} cannot follow itself')
        rows = [f'neighbour = {neighbour}', f'take = "{take}"', 'faces = [' + ', '.join(f'"{face}"' for face in face_names(params)) + ']']
        if params.get('near'):
            rows.append(f'near = {points_text([params["near"]])[1:-1]}')
        said = str(params.get('part') or said)
    old = link_step(source, name, port)
    changed = without_link(source, name, port) if old else source
    step = sc._unique(changed, f'{name}_{port}_link', CLASS)
    at, indent = sc._row(changed, name)['span'][0], sc._indent(changed, sc._rows(changed))
    text = f'module {CLASS} {step};' + ''.join(f'\n{indent}{step}.{line};' for line in [f'part = {part}', *rows]) + f'\n{indent}'
    changed = set_bindings(changed[:at] + text + changed[at:], name, {port: f'{step}.points'})
    _place_holds(root, path, changed, name, port, step)
    return changed, f'{name}.{port} follows {said}', {'link': step}


def _one_body(root, source, name) -> str:
    reference, kind = _sc().standing_body(root, source, name)
    if kind == 'List<Solid>':
        raise ValueError(f'{name} has several bodies: say which, as in {reference}[0]')
    return reference


def link_step(source, name, port) -> str | None:
    """The PartLink step an input reads."""
    rows = _sc()._rows(source)
    span = (rows.get(name) or {}).get('binding_spans', {}).get(port)
    step = span and re.fullmatch(r'\s*(\w+)\.points\s*', source[slice(*span)])
    return step[1] if step and (rows.get(step[1]) or {}).get('class') == CLASS else None


def without_link(source, name, port, value=None) -> str:
    """The file with `value` (or nothing) in the input, and without the PartLink step when only this input read it."""
    from mtstudio.studio.assembly_levels import words_read
    from mtstudio.studio.part_levels import _without
    step = link_step(source, name, port)
    source = set_bindings(source, name, {port: value})
    rows = _sc()._rows(source)
    return source if not step or any(step in words_read(source, row) for other, row in rows.items() if other != step) else _without(source, [step])


def _given_now(wire, step) -> list[list[float]]:
    for entry in wire.get('program_trace') or []:
        parts = str(entry.get('instance_path') or '').split('.')
        if len(parts) == 2 and parts[1] == step:
            return [list(point['coordinates']) for point in (entry.get('outputs') or {}).get('points') or []]
    return []


def _place_holds(root, path, source, name, port, step) -> None:
    """ValueError when the part would stand somewhere else with the linked thing somewhere else: then its place and the link ask for each other."""
    from mtstudio.kernel.geometry_mechanism import _matrix

    def stands(points):
        text = set_bindings(source, name, {port: points_text(points)})
        try:
            return [value for row in _matrix(pose_of(name, owned(root, text, built(root, path, text)))) for value in row]
        except ValueError:
            return None
    round_ = (f'{name} is held by a face that {port} shapes, so its place and the link would go round. Mate {name} by another face, or keep {port} as a fixed copy')
    try:
        now = _given_now(built(root, path, source), step)
    except ValueError as error:
        raise (ValueError(round_) if MOVES in str(error) else error) from None
    here = stands(now)
    for share in (1.0, -1.0, 0.1) if here else ():
        there = stands([[value + share * shift for value, shift in zip(point, SHIFT)] for point in now])
        if there is None:
            continue      # the part cannot be drawn with the edge there: try another way
        if max(abs(a - b) for a, b in zip(here, there)) > 1e-7:
            raise ValueError(round_)
        return


def _layout_target(root, path, source, target) -> dict:
    from mtstudio.studio.layout_parts import layout_outputs
    found = next((row for row in layout_outputs(root, source, built(root, path, source)) if row['text'] == target), None)
    if not found:
        raise ValueError(f'{target} is not a point, line or plane of a layout part that stands where its file puts it')
    return found


def links_now(root, source, name, wire) -> list[dict]:
    """The inputs of a part that follow a neighbour: what they get now, and whether the part's file keeps something else."""
    sc = _sc()
    row = sc._rows(source).get(name)
    known = {item['name']: item for item in sc._all_inputs(sc._method(root, row['class']))} if row and row.get('class') else {}
    out = []
    for port in (row or {}).get('binding_spans', {}):
        step = link_step(source, name, port)
        if step:
            now, kept = _given_now(wire, step), kept_points(known.get(port, {}).get('default'))
            spans = sc._rows(source)[step]['binding_spans']
            reads = next((source[slice(*spans[key])].strip().split('.')[0] for key in ('neighbour', 'point', 'line', 'plane') if key in spans), '')
            out.append({'input': port, 'link': step, 'reads': reads, 'points': now,
                        'stale': bool(now) and (kept is None or len(kept) != len(now) or max(math.dist(a, b) for a, b in zip(kept, now)) > 1e-7)})
    return out


def keep(root, source: str, params: dict) -> tuple[str, str, dict]:
    """The places the links give now, written as the defaults of the parts' files. Another place that uses the part without giving the input would change
    with it, so there the file is left as it is and the place is named, unless `everywhere` says that is meant."""
    from mtstudio.studio.part_levels import _read, _write
    sc, path = _sc(), str(params.get('source_path') or '')
    wire, done, files, held, seen = built(root, path, source), [], [], [], set()
    names = [str(params['name'])] if params.get('name') else [name for name, row in sc._rows(source).items() if row.get('class')]
    for name in names:
        stale = [row for row in links_now(root, source, name, wire) if row['stale']]
        if not stale:
            continue
        cls, file = file_of(root, source, name)
        if cls in seen:
            continue
        seen.add(cls)
        raw, text = _read(file)
        was = text
        for row in stale:
            here, elsewhere = other_uses(root, path, source, name, cls, row['input'])
            if (here or elsewhere) and params.get('everywhere') not in (True, 'true', 1):
                held.append(f'{name}.{row["input"]} ({", ".join(here + elsewhere)})')
                continue
            text = sc._declare(text, row['input'], 'List<Point>', points_text(row['points']))
            done.append(f'{name}.{row["input"]}')
        if text != was:
            _write(file, text, raw)
            files.append(file.relative_to(root).as_posix())
    said = [f'Saved in the part: {", ".join(done)}'] if done else []
    if held:
        said.append(f'Not saved in the part, because these use it too and would change: {", ".join(held)}')
    return source, '. '.join(said) or 'The parts keep the places their links give already', {'changed_files': files, 'kept': done, 'held': held}


def link_part(root, source: str, params: dict) -> tuple[str, str, dict]:
    """part.bring_in and links.add in one, for a caller that has no window; the part's file is put back when the link is refused."""
    from mtstudio.kernel.ops.part_link import _own, moved_points, picked_points
    from mtstudio.studio.part_levels import _read, _write
    from mtstudio.studio.part_snap import bodies_of
    name, path = str(params.get('name') or ''), str(params.get('source_path') or '')
    file = file_of(root, source, name)[1]
    if params.get('target') or params.get('mesh'):
        found = in_place_pick(root, {'source': source, 'source_path': path, 'params': params})
    else:
        neighbour = str(params.get('neighbour') or '')
        neighbour = neighbour if '.' in neighbour else _one_body(root, source, neighbour)
        rows, pose = _own(bodies_of(root, path, source, neighbour)[0][1])
        take, near, faces, part = str(params.get('take') or 'edge'), params.get('near'), face_names(params), neighbour.split('.')[0]
        to_part = pose_of(name, owned(root, source, built(root, path, source))).Inverted().Multiplied(pose)
        found = {'neighbour': neighbour, 'part': part, 'take': take, 'faces': faces, 'near': near, 'points': moved_points(picked_points(rows, take, faces, near, part), to_part),
                 'words': f'the {take} of {part} at {" and ".join(faces)}'}
    raw, text = _read(file)
    changed, _, made = bring_in(root, text, {**found, 'as': params.get('as')})
    _write(file, changed, raw)
    try:
        after, said, link = add_link(root, source, {**found, 'name': name, 'input': made['input'], 'source_path': path})
    except Exception:
        file.write_bytes(raw)
        raise
    return after, f'{said}. {file.name} is saved: {made["reference"]} in it is {found["words"]}', {**made, **link, 'changed_files': [file.relative_to(root).as_posix()]}


WHAT = ('neighbour: a part, or its body as in plate.solid; take: corner | edge | face | axis; faces: the names of the faces of the neighbour it lies between, one for a face '
        'or an axis; near?: [x, y, z] m in its own coordinates, when several fit; or target: layout.port')
READ_COMMANDS: dict = {}
EDIT_COMMANDS = {
    'links.add': ('An input of a part follows a corner, edge, face or axis of a neighbour, or a point, line or plane of a layout part', f'name; input; {WHAT}', add_link),
    'links.keep': ("The places the links give now become the values the parts' own files keep, for when they are opened alone", 'name?; everywhere?', keep),
    'component.link': ("Give a part a new input that follows a neighbour. The part's file is changed and saved", f'name; {WHAT}; as?: the name of the input', link_part),
}
