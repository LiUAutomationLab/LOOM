"""Sub-assemblies made and dissolved from the assembly that holds them (gap audit 2026-12-13, AS-005, AS-006; moves between levels: part_levels.py).

  component.make_subassembly  {class_name, names}: the parts chosen, with the mates between them, go into an assembly file of their own; one instance
                              stands in their place. A mate onto a part left behind stays here and moves the whole sub-assembly.
  component.dissolve          {name}: the parts and mates of a sub-assembly are written into this file and the instance goes. Its own file stays.

Both are checked by a build: each body must be where it was, or nothing is written."""
from __future__ import annotations

import re
import textwrap
from pathlib import Path

from mtstudio.language.mt_source_document import mask, sections
from mtstudio.studio import project_places

WORD = r'(?<![\w.])'
NEAR = 2e-6      # metres: how far a body's box may differ
SHELL = ('MT x {\n  steps {\n', '\n  }\n}\n')      # a text of steps alone, so the readers of a file can read it


def _sc():
    from mtstudio.studio import studio_commands
    return studio_commands


def boxes(root, path, source) -> list[tuple]:
    """The box and the size of every body the file shows; ValueError when it does not build."""
    from mtstudio.studio.studio_source_editing import authored_workspace
    result = authored_workspace(root, path, source)
    why = result.get('compilation_error') or result.get('evaluation_error')
    if why:
        raise ValueError(str(why))
    wire = (result.get('geometry') or {}).get('wireframe') or result.get('wireframe') or {}
    return [(*mesh['bounds'], max(mesh.get('volume') or 0, 0) ** (1 / 3)) for mesh in wire.get('meshes') or [] if mesh.get('bounds')]


def moved_body(before, after) -> str:
    """'' when the same bodies stand in the same places, else what differs."""
    left = list(after)
    if len(before) != len(after):
        return f'it would show {len(after)} bodies, not {len(before)}'
    for box in before:
        found = next((other for other in left if all(abs(a - b) <= NEAR for a, b in zip(box, other))), None)
        if found is None:
            return 'a part would move'
        left.remove(found)
    return ''


def outputs_in(source) -> list[re.Match]:
    section = next(row for row in sections(source) if row['name'] == 'methodSignature')
    return list(_sc().OUTPUT_LINE.finditer(mask(source), section['open'], section['end']))


def swap(source: str, pattern: str, text) -> str:
    """`pattern` replaced by `text` (a string or a function of the match) outside comments and strings."""
    return _sc()._apply(source, [(match.start(), match.end(), text(match) if callable(text) else text) for match in re.finditer(pattern, mask(source))])


def set_bindings(source, name, bindings) -> str:
    """Bindings of a step written as they are: changed where they stand, added after its last line, or taken out (None)."""
    sc = _sc()
    row = sc._row(source, name)
    edits, added, indent = [], [], sc._indent(source, sc._rows(source))
    for port, text in bindings.items():
        if port in row['binding_spans']:
            edits.append((*sc._line_cut(source, *row['binding_statement_spans'][port]), '') if text is None else (*row['binding_spans'][port], text))
        elif text is not None:
            added.append(f'\n{indent}{name}.{port} = {text};')
    if added:
        at = sc.past_comment(source, max([row['span'][1], *(end for _, end in row.get('binding_statement_spans', {}).values())]))
        edits.append((at, at, ''.join(added)))
    return sc._apply(source, edits)


def words_read(source, row) -> list[str]:
    """The steps a step reads."""
    return [word for a, b in row['binding_spans'].values() for word in re.findall(WORD + r'([A-Za-z_]\w*)(?=\.)', mask(source[a:b]))]


def is_subassembly(root, source, name) -> dict:
    """The class record of sub-assembly `name`; ValueError when it is not one."""
    sc = _sc()
    method = sc._method(root, sc._row(source, name)['class'])
    if not (method.get('method_signature') or {}).get('assembly') or not str(method.get('source_path') or '').startswith('User Library/'):
        raise ValueError(f'{name} is a part, not a sub-assembly')
    return method


def members_of(method) -> list[dict]:
    """The outputs a sub-assembly's `parts` holds, in order."""
    generated = (method.get('method_signature') or {}).get('generated_outputs') or []
    names = generated[0]['members'] if generated else []
    return [row for name in names for row in method.get('outputs', []) if row['name'] == name]


def body_counts(root, path, source, name, members) -> list[int]:
    """How many bodies each member of a sub-assembly gives: one for a Solid, as built for a list (a Component's `parts`)."""
    from mtstudio.studio.part_snap import bodies_of
    return [1 if row['type'] == 'Solid' else len(bodies_of(root, path, source, f'{name}.{row["name"]}', row['type'])) for row in members]


def standing_list(source, name) -> tuple[str, list[str]]:
    """(the list a sub-assembly stands as, `m2.solids`; the mates that move it, in order)."""
    from mtstudio.studio.assembly_mates import is_mate
    sc = _sc()
    reference, mates, rows = f'{name}.parts', [], sc._rows(source)
    while True:
        after = next((key for key, row in rows.items() if key not in mates and is_mate({'class': row['class']}) and sc.source_binding(source, row, 'solids') == reference), None)
        if not after:
            return reference, mates
        mates.append(after)
        reference = f'{after}.solids'


# ---------------------------------------------------------------- make (AS-005)
def make_subassembly(root, source: str, params: dict) -> tuple[str, str, dict]:
    from mtstudio.studio.assembly_mates import is_component, is_mate
    from mtstudio.studio.fixed_base import part_behind
    from mtstudio.studio.mated_copies import chain_of
    from mtstudio.studio.mates_both_ways import closed
    from mtstudio.studio.studio_extraction import extract_modules
    sc, path, class_name = _sc(), str(params.get('source_path') or ''), str(params.get('class_name') or '')
    modules = {row['name']: row for row in sc.list_modules(source) if not row['suppressed']}
    parts = [str(name) for name in params.get('names') or [] if str(name) in modules and is_component(modules[str(name)])]
    if not parts:
        raise ValueError('Choose the parts to put in the sub-assembly')
    if not any(is_component(row) and key not in parts for key, row in modules.items()):
        raise ValueError('Those are all the parts of this assembly. Leave one out, or insert this assembly into another one')
    before = boxes(root, path, source)
    labels = {}      # the body drawn of a part is shown under the part's name, not its last mate's
    rows, inside, outside = sc._rows(source), list(parts), []      # inside: the steps that go along; outside: the mates onto a part left behind
    for part in parts:
        for step in chain_of(root, source, part)[1:]:
            if rows[step]['class'] == 'Geometry.Joints.MateSet':
                raise ValueError(f'{step} places several parts together: mate {part} by itself first')
            parent = sc.source_binding(source, rows[step], 'parent')
            goes = not is_mate({'class': rows[step]['class']}) or not parent or part_behind(source, parent) in parts
            (inside if goes else outside).append(step)
            if goes:
                labels[step] = part
    while True:      # what only they read (a picked point, a spacing) goes along too
        more = [key for key in rows if key not in inside and key not in outside and not is_component(modules[key]) and not is_mate({'class': rows[key]['class']})
                and (readers := {other for other in rows if key in words_read(source, rows[other])}) and readers <= set(inside)]
        if not more:
            break
        inside += more
    work, order = source, [key for key in rows if key in outside]
    for step in order:      # a part mated onto one that an outside mate moves: inside, it is mated onto that part as it stands there
        base, whole = sc.source_binding(source, rows[step], 'solid'), sc.source_binding(source, rows[step], 'solids')
        while whole.split('.')[0] in outside and whole.endswith('.solids'):      # a Component is moved as its list of bodies (`lid.parts`)
            whole = sc.source_binding(source, rows[whole.split('.')[0]], 'solids')
        base = base or (f'{whole}[0]' if whole and not whole.startswith('[') else '')
        while base.split('.')[0] in outside:
            base = sc.source_binding(source, rows[base.split('.')[0]], 'solid')
        for key in inside:
            for port in sc._rows(work)[key]['binding_spans']:
                a, b = sc._rows(work)[key]['binding_spans'][port]
                text = re.sub(WORD + re.escape(step) + r'\.solids\b', whole, work[a:b]) if whole else work[a:b]
                work = work[:a] + (re.sub(WORD + re.escape(step) + r'\.solid\b', base, text) if base else text) + work[b:]
    existed = Path(root, project_places.part_file(root, path.split('/')[1], class_name, 'assembly')).is_file()
    changed, _, made = extract_modules(root, work, {'class_name': class_name, 'names': inside, 'source_path': path, 'role': 'Assembly', 'labels': labels,
                                                        **({'finish': lambda file, text: closed(root, file, '', text, always=True, how=params['lines'])} if params.get('lines') else {})})
    try:
        changed = _as_one(root, changed, made['instance'], order, path)
        why = moved_body(before, boxes(root, path, changed))
        if why:
            raise ValueError(f'{", ".join(parts)} cannot go into a sub-assembly: {why}. Nothing was made')
    except Exception:
        if not existed:
            Path(root, made['class_path']).unlink(missing_ok=True)
        raise
    note = f'. {", ".join(order)} still hold{"s" if len(order) == 1 else ""} it here' if order else ''
    return changed, f'Put {", ".join(parts)} in the sub-assembly {class_name}{note}', {'name': made['instance'], 'class': made['class'], 'class_path': made['class_path']}


def _as_one(root, source, instance, outside, path='') -> str:
    """The mates left here move all of the new sub-assembly, the rest of the file reads its parts where they leave them, and it is one output."""
    sc = _sc()
    members = members_of(sc._method(root, sc._row(source, instance)['class']))
    if not members:
        raise ValueError('The sub-assembly shows no part')
    sizes = body_counts(root, path, source, instance, members) if outside else [1] * len(members)
    place = {row['name']: sum(sizes[:index]) for index, row in enumerate(members)}      # where its first body is in `parts`
    many = {row['name']: size for row, size in zip(members, sizes) if row['type'] != 'Solid'}      # a Component is a list of its bodies
    whole, last, held = f'{instance}.parts', instance, {}
    for step in outside:
        row = sc._rows(source)[step]
        head, _, port = (sc.source_binding(source, row, 'solid') or sc.source_binding(source, row, 'solids')).partition('.')
        port = port.split('[')[0]
        index = place.get(port) if head == instance else held.get(head)
        if index is None:
            raise ValueError(f'{step} cannot be read as a mate of the sub-assembly')
        if 'solids' not in {known['name'] for known in sc._all_inputs(sc._method(root, row['class']))}:
            raise ValueError(f'{step} ({row["class"].rsplit(".", 1)[-1]}) moves one part only: use a Mate or a Constrain in its place')
        source = set_bindings(source, step, {'solid': f'{instance}.{port}' + ('[0]' if port in many else '') if last == instance else f'{whole}[{index}]', 'solids': whole})
        at = re.fullmatch(r'Face\(\s*"([^"]*)"(.*)\)', sc.source_binding(source, sc._rows(source)[step], 'fromPoint'))
        if at:      # a face named on the part itself: of a whole sub-assembly it is said with the part
            source = set_bindings(source, step, {'fromPoint': f'Face("{members[[*place.values()].index(index)]["name"]}.{at[1]}"{at[2]})'})
        held[step], whole, last = index, f'{step}.solids', step
    mine = [match for match in outputs_in(source) if match[4] == instance or match[4] in outside]
    if mine:
        taken = {match[3] for match in outputs_in(source)} - {match[3] for match in mine}
        label = next(name for name in (instance, mine[0][3], f'{instance}_parts') if name not in taken)
        edits = [(match.start(), match.end(), '') if at else (match.start(), match.end(), f'output List<Solid> {label} source steps.{whole};') for at, match in enumerate(mine)]
        source = sc._apply(source, [(*sc._line_cut(source, a, b), text) if not text else (a, b, text) for a, b, text in edits])
    if outside:
        quiet, edits = mask(source), []
        for key, row in sc._rows(source).items():
            if key == instance or key in outside:
                continue
            for a, b in row['binding_spans'].values():
                for match in re.finditer(WORD + re.escape(instance) + r'\.(\w+)\b(?:\[(\d+)\])?', quiet[a:b]):
                    if match[1] == 'parts':
                        now = whole + match[0].partition('parts')[2]
                    elif match[1] in many and match[2] is None:
                        now = '[' + ', '.join(f'{whole}[{place[match[1]] + at}]' for at in range(many[match[1]])) + ']'
                    else:
                        now = f'{whole}[{place[match[1]] + int(match[2] or 0)}]' if match[1] in place else None
                    if now:
                        edits.append((a + match.start(), a + match.end(), now))
        source = sc._apply(source, edits)
    first = next((key for key, row in sc._rows(source).items() if instance in words_read(source, row)), None)
    if first:      # its step stands before the first one that reads it
        try:
            source = sc.move_module(root, source, {'name': instance, 'before': first})[0]
        except ValueError:      # it is there already, or it reads something in between
            pass
    return source


# ---------------------------------------------------------------- dissolve (AS-006)
def declared(steps: str) -> list[str]:
    """Every name a text of steps declares: its modules, lets and loop variables."""
    bare = mask(steps)
    return list(dict.fromkeys([*re.findall(r'\bmodule\s+[\w.]+(?:\s*<[^;(){}]*>)?\s+(\w+)\s*;', bare), *re.findall(r'\blet\s+[^=;]*?(\w+)\s*=', bare),
                               *re.findall(r'\bfor\s+each\s+(\w+)\s+in\b', bare)]))


def rename_all(steps: str, names: dict) -> str:
    """Steps with some of their names changed, in the names beside picks too."""
    if not names:
        return steps
    any_name = '|'.join(sorted(map(re.escape, names), key=len, reverse=True))
    steps = swap(steps, WORD + f'({any_name})' + r'\b(?!\s*:(?!:))', lambda match: names[match[1]])
    beside = re.compile(rf'(^|\+)({any_name})(?=[.#\[]|\+|$)')
    return re.sub(r'(Pick\([^()"]*,\s*")([^"]*)(")', lambda match: match[1] + beside.sub(lambda word: word[1] + names[word[2]], match[2]) + match[3], steps)


def own_text(root, source, name, method) -> str:
    """The text of the sub-assembly's file, in the configuration this instance has."""
    from mtstudio.studio.replace_part import split_class
    text = (Path(root) / method['source_path']).read_text(encoding='utf-8-sig').replace('\r\n', '\n')
    configuration = split_class(_sc()._row(source, name)['class'])[1]
    if configuration:
        from mtstudio.studio.studio_configurations import apply_configuration
        text = apply_configuration(root, text, {'name': configuration})[0]
    from mtstudio.studio.mates_both_ways import opened
    return opened(text)


def values_given(source, name, inner):
    """A function of a match of `inputs.x` in the sub-assembly's text: what this instance gives x, or its default."""
    sc = _sc()
    row = sc._row(source, name)
    given = {port: source[a:b].strip() for port, (a, b) in row['binding_spans'].items()}
    defaults = {item['name']: str(item.get('default') or '').strip() for item in sc._config_rows(inner)}

    def value(match, depth=0):
        port = match[1]
        if port not in given and not defaults.get(port):
            raise ValueError(f'{name} has no value for {port}')
        if depth > 20:
            raise ValueError(f'{port} is worked out from itself')
        text = given[port] if port in given else re.sub(WORD + r'inputs\.(\w+)', lambda inside: value(inside, depth + 1), defaults[port])
        return text if re.fullmatch(r'[\w.]+|[-\d.]+\s*\w*|"[^"]*"|\[[^\[\]]*\]|\w+\([^()]*\)', text) else f'({text})'
    return value


def _inner_steps(root, source, name, method):
    """(the sub-assembly's steps as they read in this file, {its output: the reference here}, [their names here], [its suppressed steps, left out])."""
    sc = _sc()
    inner = own_text(root, source, name, method)
    left_out = sorted(sc._suppressed(inner))
    inner = sc.SUPPRESSED.sub('', inner)
    section = sc._algorithm(inner)
    text = inner[section['open'] + 1:section['end'] - 1].strip('\n')
    value = values_given(source, name, inner)
    own, taken, fresh = declared(text), set(declared(source)) - {name}, {}
    for word in own:
        fresh[word], count = word, 2
        while fresh[word] in taken or (fresh[word] != word and fresh[word] in own):
            fresh[word], count = (f'{name}_{word}' if count == 2 else f'{name}_{word}{count - 1}'), count + 1
        taken.add(fresh[word])
    text = swap(text, WORD + r'inputs\.(\w+)', lambda match: '\x00' + match[1] + '\x01')      # what the instance gives is in this file's names: put in after the renaming
    text = rename_all(text, {word: new for word, new in fresh.items() if word != new})
    text = re.sub('\x00(\\w+)\x01', value, text)
    gives = {match[3]: f'{fresh.get(match[4], match[4])}.{match[5]}' for match in outputs_in(inner)}
    signature = next(item for item in sections(inner) if item['name'] == 'methodSignature')
    for match in re.finditer(r'\boutput\s+[\w<>, ]+?\s+(\w+)\s+source\s+(?:steps|algorithm)\.([\w.\[\]]+)\s*;', mask(inner)[signature['open']:signature['end']]):
        head, dot, rest = match[2].partition('.')
        gives.setdefault(match[1], fresh.get(head, head) + dot + rest)
    return text, gives, [fresh[word] for word in own], left_out


def dissolve(root, source: str, params: dict) -> tuple[str, str, dict]:
    sc, path, name = _sc(), str(params.get('source_path') or ''), str(params.get('name') or '')
    method = is_subassembly(root, source, name)
    before = boxes(root, path, source)
    text, gives, names, left_out = _inner_steps(root, source, name, method)
    members = [(row['name'], row['type'], gives.get(row['name'])) for row in members_of(method)]
    if not members or any(not where for _, _, where in members):
        raise ValueError(f'The parts of {name} cannot be told from its outputs')
    mates, why = standing_list(source, name)[1], 'it cannot be read'
    sizes = body_counts(root, path, source, name, members_of(method))
    for tree in (True, False) if mates else (False,):
        try:
            changed = _dissolved(source, name, text, gives, members, mates, tree, sizes)
            why = moved_body(before, boxes(root, path, changed))
        except ValueError as failure:
            why = str(failure)
        if not why:
            break
    if why:
        raise ValueError(f'{name} cannot be dissolved: {why}. Nothing was changed')
    from mtstudio.studio.assembly_mates import is_component
    parts = [row['name'] for row in sc.list_modules(changed) if row['name'] in names and row.get('class') and is_component(row)]
    note = '' if tree or not mates else f'. They still move together: {", ".join(mates)} hold{"s" if len(mates) == 1 else ""} them all'
    if left_out:
        note += f'. Suppressed in its file, so left out: {", ".join(left_out)}'
    return changed, f'Dissolved {name}: {", ".join(parts)} {"is" if len(parts) == 1 else "are"} now in this assembly{note}. Its file is kept', {'names': parts}


def _dissolved(source, name, text, gives, members, mates, tree, sizes) -> str:
    """The file with the steps in the place of the instance. tree: the mates of the sub-assembly hold its lead part, and what is mated to that part
    reads it where they leave it; else they go on moving all its parts as one list."""
    from mtstudio.language.mt_place import ORDER
    sc = _sc()
    rows, quiet = sc._rows(source), mask(source)
    row, indent = rows[name], sc._indent(source, rows)
    place = {port: source[slice(*row['binding_spans'][port])].strip() for port in ORDER if port in row['binding_spans']}
    single = [where if kind == 'Solid' else f'{where}[{at}]' for (_, kind, where), size in zip(members, sizes) for at in range(size)]      # every body, as `parts` lists them
    many = {where for _, kind, where in members if kind != 'Solid'}
    listed = members[0][2] if len(members) == 1 and many else '[' + ', '.join(single) + ']'
    if place:
        text = _placed_inside(text, members, place)
    lead, last, names_back = None, mates[-1] if mates else None, {}
    if tree:
        held = sc.source_binding(source, rows[mates[0]], 'solid')
        if not held and (said := re.match(r'Face\(\s*"(\w+)\.', sc.source_binding(source, rows[mates[0]], 'fromPoint'))):      # a line names the part with its face: `cover.lid.bottom`
            held = f'{name}.{said[1]}'
        found = re.fullmatch(re.escape(name) + r'\.(\w+)(?:\[(\d+)\])?', held)
        lead = found and (gives.get(found[1]) if found[1] != 'parts' else single[int(found[2] or 0)].split('[')[0])
        for mate in mates:      # a face said with its part (`lid.bottom`) is a face of that part again
            said = re.fullmatch(r'Face\(\s*"' + re.escape(found[1] if found else '') + r'\.([^"]+)"(.*)\)', sc.source_binding(source, rows[mate], 'fromPoint'))
            if said:
                names_back[mate] = f'Face("{said[1]}"{said[2]})'
        if not lead:
            raise ValueError('its mates do not hold one of its parts')
    ranges, edits = sc._ranges(source, row), []
    inside = lambda at: any(a <= at < b for a, b in ranges)
    for match in re.finditer(WORD + re.escape(name) + r'\.(\w+)(\[(\d+)\])?', quiet):      # what this file reads of it
        if inside(match.start()):
            continue
        if match[1] == 'parts' and 'parts' not in gives:
            now = (single[int(match[3])] if int(match[3]) < len(single) else None) if match[2] else listed
        else:
            now = gives.get(match[1]) and gives[match[1]] + (match[2] or '')
        if not now:
            raise ValueError(f'{match[0]} cannot be told from its file')
        edits.append((match.start(), match.end(), now))
    signature = next(item for item in sections(source) if item['name'] == 'methodSignature')
    shown = [match for match in outputs_in(source) if match[4] == name or match[4] in mates]
    if shown and (tree or not mates):      # each part is an output of its own
        taken, lines = {match[3] for match in outputs_in(source)} - {match[3] for match in shown}, []
        for output, kind, where in members:
            label, count = output, 2
            while label in taken:
                label, count = f'{name}_{output}' if count == 2 else f'{name}_{output}{count - 1}', count + 1
            taken.add(label)
            lines.append(f'output {kind} {label} source steps.{f"{last}.{'solids' if lead in many else 'solid'}" if where == lead else where};')
        begin = sc._line_cut(source, shown[0].start(), shown[0].end())[0]
        pad = re.match(r'[ \t]*', source[source.rfind('\n', 0, shown[0].start()) + 1:shown[0].start()])[0]
        edits += [(*sc._line_cut(source, match.start(), match.end()), '') for match in shown]
        edits.append((begin, begin, '\n'.join(pad + line for line in lines) + '\n'))
    for match in re.finditer(r'(?<![\w.])(?:steps|algorithm)\.' + re.escape(name) + r'\.(\w+)', quiet[:signature['end']]):      # outputs that are not drawn bodies
        if not any(row.start() <= match.start() < row.end() for row in shown) and gives.get(match[1]):
            edits.append((match.start(), match.end(), f'steps.{gives[match[1]]}'))
    block = '\n'.join(indent + line if line.strip() else '' for line in textwrap.dedent(text).split('\n')).rstrip()
    first = sc._line_cut(source, *ranges[0])[0]
    edits += [(*sc._line_cut(source, a, b), '') for a, b in ranges]
    if not tree:
        edits.append((first, first, block + '\n'))
    edits.sort(key=lambda edit: (edit[0], edit[1]))
    changed = sc._apply(source, edits)
    for mate, face in names_back.items():
        changed = set_bindings(changed, mate, {'fromPoint': face})
    return _along_tree(changed, block, lead, mates, lead in many) if tree else changed


def _along_tree(changed, block, lead, mates, many=False):
    """The steps written so that the lead part comes before the mates that hold it, and the rest after them, reading it where they leave it. many: the lead
    part is a list of bodies (a Component's `parts`), so the mates move that list."""
    sc = _sc()
    owner, last = lead.split('.')[0], mates[-1]
    for index, mate in enumerate(mates):
        read = lead if index == 0 else f'{mates[index - 1]}.{"solids" if many else "solid"}'
        changed = set_bindings(changed, mate, {'solids': read, 'solid': f'{read}[0]'} if many else {'solids': None, 'solid': read})
    alone = SHELL[0] + block + SHELL[1]
    rows = sc._rows(alone)
    if owner not in rows or re.search(r'\b(?:for\s+each|if|let|append)\b', mask(block)):
        raise ValueError('its steps are in loops or lists')
    first, todo = [], [owner]
    while todo:      # the lead part and what it reads
        key = todo.pop()
        if key in rows and key not in first:
            first.append(key)
            todo += words_read(alone, rows[key])

    def text(keys):
        lines = []
        for key in keys:
            for a, b in sc._ranges(alone, rows[key]):
                lines.append(alone[alone.rfind('\n', 0, a) + 1:b] if not alone[alone.rfind('\n', 0, a) + 1:a].strip() else alone[a:b])
        return '\n'.join(lines)
    rest = swap(text([key for key in rows if key not in first]), WORD + re.escape(lead) + r'\b', f'{last}.{"solids" if many else "solid"}')
    live = sc._rows(changed)
    start = sc._line_cut(changed, *sc._ranges(changed, live[mates[0]])[0])[0]
    end = sc.past_comment(changed, sc._ranges(changed, live[last])[-1][1])
    return changed[:start] + text([key for key in rows if key in first]) + '\n' + changed[start:end] + ('\n' + rest if rest.strip() else '') + changed[end:]


def _placed_inside(text, members, place):
    """The place of the instance written on those of its parts that no mate holds inside; a mated one follows the part it is on."""
    from mtstudio.studio.assembly_mates import is_mate
    sc = _sc()
    alone, done = SHELL[0] + text + SHELL[1], set()
    for owner in dict.fromkeys(where.split('.')[0] for _, _, where in members):
        rows, follows = sc._rows(alone), False
        while owner in rows and is_mate({'class': rows[owner]['class']}):
            follows = follows or bool(sc.source_binding(alone, rows[owner], 'parent'))
            owner = sc.source_binding(alone, rows[owner], 'solid').split('.')[0]
        if owner not in rows:
            raise ValueError('it is placed by typed coordinates and its parts are made in loops or lists: take its place off first')
        if follows or owner in done:
            continue
        done.add(owner)
        own = {port: text for port in place if (text := sc.source_binding(alone, rows[owner], port))}
        if own and not re.fullmatch(r'0(\.0*)?\s*(deg|rad)?', place.get('placeAngle') or '0'):
            raise ValueError(f'it is turned by its place, and {owner} has a place of its own inside')
        alone = set_bindings(alone, owner, {port: f'{own[port]} + {value}' if port in own else value for port, value in place.items()})
    return alone[len(SHELL[0]):-len(SHELL[1])]


READ_COMMANDS = {}
EDIT_COMMANDS = {
    'component.make_subassembly': ('Put parts of the assembly, with the mates between them, in a sub-assembly file of their own, with one instance in their place',
                                   'class_name; names: [part, ...]', make_subassembly),
    'component.dissolve': ('Write the parts and mates of a sub-assembly into this assembly in the place of its instance; its own file is kept', 'name', dissolve)}
