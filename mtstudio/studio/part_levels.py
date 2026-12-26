"""A part moved between an assembly and a sub-assembly in it (gap audit 2026-12-13, AS-007): `component.move_level`.

  {name, into}             part `name` of this file goes into sub-assembly `into`, with its mates onto the parts in there
  {name, part, out: true}  part `part` of sub-assembly `name` comes up into this file, with its mates

The sub-assembly's own file is changed and saved, so every instance of it changes. When this file holds it more than once, or another file uses it,
the move is refused until `everywhere: true` says that is meant. Mates onto parts that are not in the sub-assembly do not go along. The move is
checked by a build before anything is kept: a body that would not be where it was stops it, and the file is put back."""
from __future__ import annotations

import math
import re
from pathlib import Path

from mtstudio.language.mt_source_document import mask
from mtstudio.studio.assembly_levels import (WORD, _sc, boxes, declared, is_subassembly, members_of, moved_body, outputs_in, own_text, rename_all, set_bindings,
                                             standing_list, swap, values_given, words_read)
from mtstudio.language.path_scope import mt_files


def _read(path: Path) -> tuple[bytes, str]:
    raw = path.read_bytes()
    return raw, raw.decode('utf-8-sig').replace('\r\n', '\n')


def _long(text: str) -> str:
    from mtstudio.studio.mates_both_ways import opened
    return opened(text)


def _write(path: Path, text: str, like: bytes) -> None:
    from mtstudio.language.mt_descriptor import parse_descriptor
    parse_descriptor(text)
    path.write_bytes((b'\xef\xbb\xbf' if like.startswith(b'\xef\xbb\xbf') else b'') + (text.replace('\n', '\r\n') if b'\r\n' in like else text).encode('utf-8'))


def users_of(root, class_name: str, own: str) -> list[str]:
    """The other files of the library that put this class in."""
    used, found = re.compile(r'\bmodule\s+' + re.escape(class_name) + r'(?:\.Variant_\w+)?\s+\w'), []
    for file in sorted(mt_files((Path(root) / 'User Library'))):
        relative = file.relative_to(root).as_posix()
        try:
            if relative != own and class_name in (text := file.read_text(encoding='utf-8-sig')) and used.search(mask(text)):
                found.append(relative)
        except (OSError, UnicodeDecodeError):
            continue
    return found


def _shared(root, path, source, name, method, params) -> None:
    from mtstudio.studio.replace_part import split_class
    sc = _sc()
    row = sc._row(source, name)
    cls, configuration = split_class(row['class'])
    if configuration:
        raise ValueError(f'{name} is in the configuration {configuration}: change its file itself')
    if params.get('everywhere') in (True, 'true', 1):
        return
    here = [key for key, other in sc._rows(source).items() if split_class(other['class'])[0] == cls and key != name]
    elsewhere = users_of(root, cls, path)
    if here or elsewhere:
        raise ValueError(f'{Path(method["source_path"]).name} is used in other places too ({", ".join(here + elsewhere)}) and they would change with it')


def _place_of(root, path, source, name, reference) -> dict:
    """Where part `name` stands, as place bindings; ValueError when it is turned in a way they cannot say."""
    from mtstudio.kernel.geometry_mechanism import moves_of
    from mtstudio.studio.part_snap import _outputs_of, bodies_of
    sc = _sc()
    shown = _outputs_of(root, source, name)
    plain = set_bindings(source, name, {port: None for port in ('placeDx', 'placeDy', 'placeDz', 'placeAngle') if port in sc._row(source, name)['binding_spans']})
    own = bodies_of(root, path, plain, f'{name}.{shown["name"]}', shown['type'])[0][1]
    now = bodies_of(root, path, source, reference)[0][1]
    move = moves_of({'build': now['build']})[0].Multiplied(moves_of({'build': own['build']})[0].Inverted())
    if abs(move.Value(3, 3) - 1) > 1e-9:
        raise ValueError(f'{name} is tipped over where it stands, and nothing mates it to a part that goes with it: mate it to one first')
    angle = math.degrees(math.atan2(move.Value(2, 1), move.Value(1, 1)))
    values = {'placeDx': move.Value(1, 4) * 1000, 'placeDy': move.Value(2, 4) * 1000, 'placeDz': move.Value(3, 4) * 1000}
    out = {port: f'{round(value, 7) + 0.0:.10g} mm' for port, value in values.items() if abs(value) > 1e-7}
    return out | ({'placeAngle': f'{round(angle, 9):.12g} deg'} if abs(angle) > 1e-9 else {})


def _steps(source, keys) -> str:
    """Steps of a file as text, one statement to a line."""
    sc = _sc()
    rows, lines = sc._rows(source), []
    for key in [key for key in rows if key in keys]:
        lines.append(f'module {rows[key]["class"]} {key};')
        lines += [f'{key}.{port} = {source[a:b].strip()};' for port, (a, b) in rows[key]['binding_spans'].items()]
    return '\n'.join(lines)


def _without(source, keys) -> str:
    """The file without those steps and their outputs."""
    sc = _sc()
    rows = sc._rows(source)
    cuts = [(*sc._line_cut(source, a, b), '') for key in keys for a, b in sc._ranges(source, rows[key])]
    cuts += [(*sc._line_cut(source, match.start(), match.end()), '') for match in outputs_in(source) if match[4] in keys]
    return sc._apply(source, cuts)


def _with_steps(source, steps, label, reference) -> str:
    """The file with steps at the end of its algorithm, and an output for the part."""
    sc = _sc()
    section, indent = sc._algorithm(source), sc._indent(source, sc._rows(source))
    at = section['end'] - 1
    while at > section['open'] + 1 and source[at - 1].isspace():
        at -= 1
    source = source[:at] + '\n' + '\n'.join(indent + line for line in steps.split('\n')) + source[at:]
    found = outputs_in(source)
    if not found:
        raise ValueError('The file shows no part, so there is nothing to put this one beside')
    last = found[-1]
    pad = re.match(r'[ \t]*', source[source.rfind('\n', 0, last.start()) + 1:last.start()])[0]
    end = sc.past_comment(source, last.end())
    return source[:end] + f'\n{pad}output Solid {label} source steps.{reference};' + source[end:]


def _along(root, source, part) -> tuple[list[str], list[str]]:
    """(its step and those after it up to the body drawn, the steps only they read)."""
    from mtstudio.studio.assembly_mates import is_component, is_mate
    from mtstudio.studio.mated_copies import chain_of
    sc = _sc()
    rows, chain = sc._rows(source), chain_of(root, source, part)
    modules = {row['name']: row for row in sc.list_modules(source)}
    helpers = []
    while True:
        more = [key for key in rows if key not in chain and key not in helpers and not is_component(modules[key]) and not is_mate({'class': rows[key]['class']})
                and (readers := {other for other in rows if key in words_read(source, rows[other])}) and readers <= {*chain, *helpers}]
        if not more:
            return chain, helpers
        helpers += more


def _kept(root, path, target, text, raw, before, changed, what):
    """The sub-assembly's file written and the assembly built with it; the old file back when that fails."""
    from mtstudio.studio.mates_both_ways import closed
    try:
        was = raw.decode('utf-8-sig').replace('\r\n', '\n')
        _write(target, closed(root, target.relative_to(Path(root)).as_posix(), was, text, always=True), raw)
        why = moved_body(before, boxes(root, path, changed))
        if why:
            raise ValueError(f'{what}: {why}. Nothing was changed')
    except Exception:
        target.write_bytes(raw)
        raise


def _fresh(names, taken) -> dict:
    out = {}
    for name in names:
        from mtstudio.studio.mated_copies import next_name
        out[name] = name if name not in taken else next_name({*taken, *out.values(), *names}, name)
    return out


def move_into(root, source, params):
    from mtstudio.studio.fixed_base import part_behind
    sc, path = _sc(), str(params.get('source_path') or '')
    name, into = str(params.get('name') or ''), str(params.get('into') or '')
    method = is_subassembly(root, source, into)
    if name == into:
        raise ValueError(f'{into} cannot go into itself')
    _shared(root, path, source, into, method, params)
    rows, members = sc._rows(source), members_of(method)
    if any(row['type'] != 'Solid' for row in members):
        raise ValueError(f'{into} shows a list of parts: add the part in its own file')
    before, (chain, helpers) = boxes(root, path, source), _along(root, source, name)
    whole, held = standing_list(source, into)
    holder = next((step for step in held if part_behind(source, sc.source_binding(source, rows[step], 'parent')) == name), None)
    if holder:
        raise ValueError(f'{holder} holds {into} to {name}: mate {into} to another part first')
    target = Path(root) / method['source_path']
    raw, inner = _read(target)
    inner = _long(inner)
    sources = {match[3]: f'{match[4]}.{match[5]}' for match in outputs_in(inner)}
    goes, left, steps = [name], [], source
    last = f'{name}.{_outputs(root, source, name)}'
    for step in chain[1:]:
        parent = sc.source_binding(source, rows[step], 'parent')
        owner = part_behind(source, parent) if parent else None
        if owner and owner != into:
            left.append(step)      # a mate onto a part that does not go along
            continue
        if owner:
            found = re.fullmatch(r'(\w+)\.(\w+)(?:\[(\d+)\])?', parent)
            while found and not found[3] and found[1] in held:      # the body a mate of the sub-assembly leaves: which part it holds
                found = re.fullmatch(r'(\w+)\.(\w+)(?:\[(\d+)\])?', sc.source_binding(source, rows[found[1]], 'solid'))
            member = members[int(found[3])]['name'] if found and found[3] else found and found[2]
            if member not in sources:
                raise ValueError(f'{step} is not on one part of {into}')
            steps = set_bindings(steps, step, {'parent': sources[member]})
        if 'solid' in rows[step]['binding_spans']:
            steps = set_bindings(steps, step, {'solid': last})
        goes.append(step)
        last = f'{step}.solid'
    mated = [step for step in goes[1:] if sc.source_binding(source, rows[step], 'parent')]
    if left and not mated:
        raise ValueError(f'{name} is mated to {part_behind(source, sc.source_binding(source, rows[left[0]], "parent"))}, not to a part of {into}: mate it to one of those first')
    if not mated:
        steps = _placed_there(root, path, steps, source, name, into, whole, members, method, chain)
    text = _steps(steps, [*helpers, *goes])
    outside = sorted({word for word in re.findall(WORD + r'([A-Za-z_]\w*)(?=\.)', mask(text)) if (word in rows or word == 'inputs') and word not in goes and word not in helpers
                      and word not in {reference.split('.')[0] for reference in sources.values()}})
    if outside:
        raise ValueError(f'{name} reads {" and ".join("the parameters of this assembly" if word == "inputs" else word for word in outside)}, which {into} does not have: give it a value of its own first')
    fresh = _fresh([*helpers, *goes], set(declared(inner)))
    keep = {reference.split('.')[0] for reference in sources.values()}
    if keep & set(fresh):      # a parent in there has the name of a step that goes in: told apart before the renaming
        text = _apart(text, sources, fresh, [*helpers, *goes], steps)
    text = rename_all(text, {word: new for word, new in fresh.items() if word != new})
    text = text.replace('\x00', '')
    taken = set(sources)
    label = name if name not in taken else next(f'{name}_{count}' for count in range(2, 999) if f'{name}_{count}' not in taken)
    head, _, port = last.partition('.')
    added = _with_steps(inner, text, label, f'{fresh[head]}.{port}')
    at, stand = len(members), re.compile(WORD + '(' + '|'.join(map(re.escape, chain)) + r')\.\w+\b')
    now = f'{into}.{label}' if not held else f'{whole}[{at}]'
    changed = _without(source, [*chain, *helpers])
    changed = swap(changed, stand.pattern, now)
    _kept(root, path, target, added, raw, before, changed, f'{name} cannot go into {into}')
    note = f'. Its mate{"s" if len(left) != 1 else ""} {", ".join(left)} did not go along' if left else ''
    return changed, f'Moved {name} into {into}{note}. {target.name} is changed and saved, so Undo here does not bring it back: move it out again', {'name': label, 'file': method['source_path']}


def _apart(text, sources, fresh, names, steps):
    """Parents inside the sub-assembly marked so that the renaming of the steps that go in does not touch them."""
    for reference in set(sources.values()):
        if reference.split('.')[0] in names:
            text = re.sub(r'(\.parent = )' + re.escape(reference) + r';', lambda match: f'{match[1]}\x00{reference[0]}\x00{reference[1:]};', text)
    return text


def _outputs(root, source, name) -> str:
    from mtstudio.studio.part_snap import _outputs_of
    shown = _outputs_of(root, source, name)
    if shown['type'] != 'Solid':
        raise ValueError(f'{name} is a set of bodies or a sub-assembly: only a single part is moved between levels')
    return shown['name']


def _placed_there(root, path, steps, source, name, into, whole, members, method, chain):
    """A part nothing mates: its place said from the sub-assembly's own origin."""
    from mtstudio.kernel.geometry_mechanism import moves_of
    from mtstudio.studio.part_snap import bodies_of
    sc = _sc()
    if len(chain) > 1 and any('Place' in sc._rows(source)[step]['class'] for step in chain[1:]):
        raise ValueError(f'{name} is placed by a step of its own: use Place on the part, or mate it to a part of {into}')
    place = _place_of(root, path, source, name, f'{name}.{_outputs(root, source, name)}')
    first = members[0]['name']
    alone = f'MT {Path(path).stem} {{\n  descriptor {{ role Assembly; usage Template; }}\n  outputs {{\n    output Solid a source steps.s.{first};\n  }}\n  parameters {{\n  }}\n  steps {{\n    module {sc._row(source, into)["class"]} s;\n  }}\n}}\n'
    own = bodies_of(root, path, alone, f's.{first}')[0][1]
    now = bodies_of(root, path, source, f'{whole}[0]')[0][1]
    frame = moves_of({'build': now['build']})[0].Multiplied(moves_of({'build': own['build']})[0].Inverted())
    if abs(frame.Value(3, 3) - 1) > 1e-9:
        raise ValueError(f'{into} is tipped over, and {name} is not mated to a part of it: mate it to one first')
    number = lambda port: float((place.get(port) or '0').split()[0])
    from OCP.gp import gp_Pnt
    point = gp_Pnt(*(number(port) / 1000 for port in ('placeDx', 'placeDy', 'placeDz'))).Transformed(frame.Inverted())
    turn = number('placeAngle') - math.degrees(math.atan2(frame.Value(2, 1), frame.Value(1, 1)))
    wanted = {port: f'{round(value * 1000, 7) + 0.0:.10g} mm' for port, value in zip(('placeDx', 'placeDy', 'placeDz'), (point.X(), point.Y(), point.Z()))}
    return set_bindings(steps, name, {**wanted, 'placeAngle': f'{round(turn, 9) + 0.0:.12g} deg'})


def move_out(root, source, params):
    from mtstudio.studio.assembly_mates import is_component, is_mate
    from mtstudio.studio.fixed_base import part_behind
    sc, path = _sc(), str(params.get('source_path') or '')
    name, part = str(params.get('name') or ''), str(params.get('part') or '')
    method = is_subassembly(root, source, name)
    _shared(root, path, source, name, method, params)
    members, target = members_of(method), Path(root) / method['source_path']
    raw, inner = _read(target)
    inner = _long(inner)
    if any(row['type'] != 'Solid' for row in members):
        raise ValueError(f'{name} shows a list of parts: change it in its own file')
    sources = {match[3]: f'{match[4]}.{match[5]}' for match in outputs_in(inner)}
    owners = {row['name']: part_behind(inner, sources[row['name']]) for row in members}
    label = part if part in owners else next((key for key, owner in owners.items() if owner == part), None)
    if not label or not owners[label]:
        raise ValueError(f'{name} has no part called {part}. Its parts: {", ".join(owners)}')
    owner, index = owners[label], [row['name'] for row in members].index(label)
    if len(members) < 2:
        raise ValueError(f'{owner} is the only part of {name}: dissolve it instead')
    inner_rows, (chain, helpers) = sc._rows(inner), _along(root, inner, owner)
    on_it = [key for key, row in inner_rows.items() if key not in chain and is_mate({'class': row['class']}) and part_behind(inner, sc.source_binding(inner, row, 'parent')) == owner]
    if on_it:
        raise ValueError(f'{", ".join(dict.fromkeys(str(part_behind(inner, sc.source_binding(inner, inner_rows[key], "solid"))) for key in on_it))} is mated to {owner} in there: move that one out first')
    others = [key for key, row in inner_rows.items() if key not in chain and key not in helpers and set(words_read(inner, row)) & set(chain)]
    if others:
        raise ValueError(f'{", ".join(others)} in {target.name} read{"s" if len(others) == 1 else ""} {owner}: it cannot come out alone')
    before, (whole, held) = boxes(root, path, source), standing_list(source, name)
    lead = held and re.fullmatch(re.escape(name) + r'\.(\w+)(?:\[(\d+)\])?', sc.source_binding(source, sc._rows(source)[held[0]], 'solid'))
    if lead and (lead[1] == label or lead[2] == str(index)):
        raise ValueError(f'{held[0]} holds {name} by {owner}: mate {name} by another of its parts first')
    stands = lambda key: f'{whole}[{key if key < index else key - 1}]' if held else f'{name}.{members[key]["name"]}'
    value, steps, mated = values_given(source, name, own_text(root, source, name, method)), inner, False
    for step in chain[1:]:
        parent = sc.source_binding(inner, inner_rows[step], 'parent')
        behind = part_behind(inner, parent) if parent else None
        if parent:
            at = next((number for number, row in enumerate(members) if owners[row['name']] == behind), None)
            if at is None:
                raise ValueError(f'{step} is on {behind or parent}, which {name} does not show')
            steps, mated = set_bindings(steps, step, {'parent': f'__{at}__'}), True
    text = _steps(steps, [*helpers, *chain])
    loose = [word for word in dict.fromkeys(re.findall(WORD + r'([A-Za-z_]\w*)(?=\.)', mask(text))) if word in inner_rows and word not in chain and word not in helpers]
    if loose:
        raise ValueError(f'{owner} reads {", ".join(loose)} in there, which does not come along')
    fresh = _fresh([*helpers, *chain], set(declared(source)))
    text = re.sub(WORD + r'inputs\.(\w+)', '\x00\\1\x01', text)
    text = rename_all(text, {word: new for word, new in fresh.items() if word != new})
    text = re.sub('\x00(\\w+)\x01', value, text)
    text = re.sub(r'__(\d+)__', lambda match: stands(int(match[1])), text)
    changed = source
    if held or any(match[1] == 'parts' for match in re.finditer(WORD + re.escape(name) + r'\.(\w+)\[', mask(source))):
        lists = '|'.join([re.escape(f'{name}.parts'), *(re.escape(f'{mate}.solids') for mate in held)])
        last_ref = _last(root, inner, chain, fresh)
        changed = swap(changed, WORD + f'({lists})' + r'\[(\d+)\]', lambda match: match[0] if int(match[2]) < index else last_ref if int(match[2]) == index else f'{match[1]}[{int(match[2]) - 1}]')
    last = _last(root, inner, chain, fresh)
    changed = swap(changed, WORD + re.escape(f'{name}.{label}') + r'\b', last)
    if not mated:
        reference = f'{whole}[{index}]'
        turned = _turned_place(root, path, source, inner, owner, reference, text, fresh)
        text = _steps(set_bindings('MT x {\n  steps {\n' + text + '\n  }\n}\n', fresh[owner], turned), [fresh[key] for key in [*helpers, *chain]])
    taken = {match[3] for match in outputs_in(changed)}
    shown = fresh[owner] if fresh[owner] not in taken else f'{name}_{fresh[owner]}'
    changed = _with_steps(changed, text, shown, last)
    _kept(root, path, target, _without(inner, [*chain, *helpers]), raw, before, changed, f'{owner} cannot come out of {name}')
    return changed, f'Moved {owner} out of {name}. {target.name} is changed and saved, so Undo here does not put it back: move it in again', {'name': fresh[owner], 'file': method['source_path']}


def _last(root, inner, chain, fresh) -> str:
    sc = _sc()
    port = next((row['name'] for row in sc._method(root, sc._rows(inner)[chain[-1]]['class']).get('outputs', []) if row['type'] == 'Solid'), 'solid')
    return f'{fresh[chain[-1]]}.{port}'


def _turned_place(root, path, source, inner, owner, reference, text, fresh) -> dict:
    """The place in this assembly of a part that nothing mated in the sub-assembly: where it stands now."""
    from mtstudio.kernel.geometry_mechanism import moves_of
    from mtstudio.studio.part_snap import bodies_of
    shell = f'MT {Path(path).stem} {{\n  descriptor {{ role Assembly; usage Template; }}\n  outputs {{\n    output Solid a source steps.{fresh[owner]}.solid;\n  }}\n  parameters {{\n  }}\n  steps {{\n{text}\n  }}\n}}\n'
    sc = _sc()
    gone = {port: None for port in ('placeDx', 'placeDy', 'placeDz', 'placeAngle')}
    plain = set_bindings(shell, fresh[owner], {port: None for port in gone if port in sc._row(shell, fresh[owner])['binding_spans']})
    own = bodies_of(root, path, plain, f'{fresh[owner]}.{_outputs(root, plain, fresh[owner])}')[0][1]
    now = bodies_of(root, path, source, reference)[0][1]
    move = moves_of({'build': now['build']})[0].Multiplied(moves_of({'build': own['build']})[0].Inverted())
    if abs(move.Value(3, 3) - 1) > 1e-9:
        raise ValueError(f'{owner} is tipped over where it stands and is not mated to a part in there: mate it to one first')
    values = {port: f'{round(move.Value(row, 4) * 1000, 7) + 0.0:.10g} mm' for row, port in enumerate(('placeDx', 'placeDy', 'placeDz'), 1)}
    return {**values, 'placeAngle': f'{round(math.degrees(math.atan2(move.Value(2, 1), move.Value(1, 1))), 9) + 0.0:.12g} deg'}


def move_level(root, source: str, params: dict) -> tuple[str, str, dict]:
    if params.get('out') in (True, 'true', 1):
        return move_out(root, source, params)
    if not params.get('into'):
        raise ValueError('Say where the part goes: into a sub-assembly (into), or out of one (part, out: true)')
    return move_into(root, source, params)


READ_COMMANDS = {}
EDIT_COMMANDS = {'component.move_level': ('Move a part into a sub-assembly, or out of one into this assembly, with the mates that still hold; the sub-assembly\'s own file is changed and saved',
                                          'name; into: sub-assembly | name: sub-assembly; part; out: true; everywhere?: true when the sub-assembly is used in other places too', move_level)}
