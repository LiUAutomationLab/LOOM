"""Create MT class: turn some modules of an algorithm into a reusable class of their own.

The chosen ``module`` statements (with their bindings) move into a new file ``<Name>.mt`` in the project's folder for it (project_places.py). What
they read from outside becomes inputs of the class: parameters keep their name, another module's output becomes an
input called ``<module>_<port>``. What the rest of the model reads from them becomes outputs, and the caller then holds one
instance of the new class in their place. Nothing is kept unless the caller evaluates to the same model as before: the same
points, edges and curves, and the same solid volumes. Otherwise the new file is removed again and the problem is reported.

Scope: straight ``module`` statements and their ``x.port = expression;`` bindings. A value the chosen modules read from a
``let`` is not carried over, so the check above refuses it rather than writing a class that does not compile.
"""
from __future__ import annotations

import re
from pathlib import Path

from mtstudio.language.mt_source_document import mask

IDENT = re.compile(r'^[A-Za-z_]\w{0,79}$')
REFERENCE = re.compile(r'(?<![\w.])([A-Za-z_]\w*)\.([A-Za-z_]\w*)')


def _signature(workspace: dict) -> tuple:
    wire = workspace.get('wireframe') or {}
    return (len(wire.get('points') or []), len(wire.get('edges') or []), len(wire.get('curves') or []),
            sorted(round((mesh.get('volume') or 0) * 1e12) for mesh in wire.get('meshes') or []))


def _taken_name(taken: set[str], base: str) -> str:
    name, count = base, 2
    while name in taken:
        name, count = f'{base}_{count}', count + 1
    taken.add(name)
    return name


def extract_modules(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    from mtstudio.studio import studio_commands as sc
    from mtstudio.studio.studio_library_workspace import evaluate_library_workspace
    from mtstudio.studio.studio_server import create_file

    from mtstudio.studio import project_places, studio_commands as sc
    name = str(params.get('class_name') or '')
    if not IDENT.match(name):
        raise ValueError('Use a valid MT class name, such as BracketPair')
    asked = params.get('names')
    if not isinstance(asked, list) or not asked or not all(isinstance(item, str) for item in asked):
        raise ValueError('Choose the modules to put in the class')
    source_path = str(params.get('source_path') or '')
    parts = Path(source_path).parts
    if len(parts) < 3 or parts[0] != 'User Library':
        raise ValueError('A class is created in a project: open a model under User Library')
    relative = project_places.part_file(root, parts[1], name, 'assembly' if params.get('role') == 'Assembly' else 'made')
    qualified = project_places.class_of(relative)   # how the new class is named in a `module` statement
    # An extraction is replayed when an agent's proposal is applied (or a draft step undone): the class it made is then already there, with
    # the same text. That is the one case an existing class is not refused (checked once the text is known, below).
    existing = (Path(root) / relative)
    clash = any(path != existing for path in (Path(root) / 'User Library' / parts[1]).rglob(f'{name}.mt'))   # the model's own class counts: two classes of one name in a project confuse every reference
    if clash:
        raise ValueError('That MT class already exists in this project; choose a new name')
    if not existing.is_file():
        try:
            sc._method(root, qualified)
        except ValueError:
            pass
        else:
            raise ValueError('That MT class already exists; choose a new name')

    rows = sc._rows(source)
    for item in asked:
        sc._row(source, item)   # unknown or suppressed
    chosen = [item for item in rows if item in set(asked)]
    chosen_set = set(chosen)
    section = sc._algorithm(source)
    masked = mask(source)
    ranges = {item: sc._ranges(source, row) for item, row in rows.items()}
    inside = [span for item in chosen for span in ranges[item]]

    def in_chosen(position: int) -> bool:
        return any(start <= position < end for start, end in inside)

    # who reads whom, to refuse a selection that would make the new instance read something that reads it
    reads = {item: {match[1] for port, (s, e) in row['binding_spans'].items() for match in REFERENCE.finditer(masked, s, e) if match[1] in rows and match[1] != item}
             for item, row in rows.items()}
    outside = sorted({other for item in chosen for other in reads[item] if other not in chosen_set})

    def depends_on_chosen(start: str, seen: set[str]) -> str | None:
        for other in sorted(reads.get(start, ())):
            if other in chosen_set:
                return other
            if other not in seen:
                seen.add(other)
                found = depends_on_chosen(other, seen)
                if found:
                    return found
        return None
    for other in outside:
        found = depends_on_chosen(other, {other})
        if found:
            raise ValueError(f"'{other}' is read by the chosen modules and itself reads '{found}': choose it too, or leave '{found}' out")

    parameters = {row['name']: row for row in sc.list_parameters(source)}
    described: dict[str, dict] = {}

    def outputs_of(module: str) -> dict[str, str]:
        cls = rows[module]['class']
        if cls not in described:
            described[cls] = {row['name']: row['type'] for row in sc.describe_module(root, cls)['outputs']}
        return described[cls]

    # --- the class body, and what it needs from outside
    taken_inputs: set[str] = set()
    inputs: dict[str, dict] = {}          # class input name -> {type, default, required, caller}
    external: dict[tuple[str, str], str] = {}
    body: list[str] = []
    for item in chosen:
        row = rows[item]
        body.append(f"module {row['class']} {item};")
        for port, (start, end) in sorted(row['binding_spans'].items(), key=lambda pair: pair[1][0]):
            text = source[start:end]
            for match in reversed(list(REFERENCE.finditer(masked, start, end))):
                head, tail = match[1], match[2]
                if head == 'inputs':
                    if tail not in parameters:
                        raise ValueError(f"'inputs.{tail}' is not a parameter of this model")
                    if tail not in inputs:
                        taken_inputs.add(tail)
                        parameter = parameters[tail]
                        inputs[tail] = {'type': parameter['type'], 'default': parameter['default'], 'required': parameter['required'], 'caller': f'inputs.{tail}'}
                elif head in rows and head not in chosen_set:
                    key = (head, tail)
                    if key not in external:
                        kind = outputs_of(head).get(tail)
                        if kind is None:
                            raise ValueError(f"'{head}' has no output '{tail}'")
                        label = _taken_name(taken_inputs | set(inputs), f'{head}_{tail}')
                        external[key] = label
                        inputs[label] = {'type': kind, 'default': None, 'required': True, 'caller': f'{head}.{tail}'}
                    text = text[:match.start() - start] + f'inputs.{external[key]}' + text[match.end() - start:]
            body.append(f'{item}.{port} = {text.strip()};')

    # --- what the rest of the model reads from the chosen modules
    uses: dict[tuple[str, str], list[tuple[int, int, str]]] = {}
    for item in chosen:
        for match in re.finditer(r'(?<![\w.])' + re.escape(item) + r'\.(\w+)', masked[:section['end'] - 1]):
            if section['open'] < match.start() and not in_chosen(match.start()):
                uses.setdefault((item, match[1]), []).append((match.start(), match.end(), 'reference'))
        for match in re.finditer(r'(?<![\w.])(?:steps|algorithm)\.' + re.escape(item) + r'\.(\w+)', masked):   # `output Solid x source steps.<module>.<port>;`
            if not section['open'] < match.start() < section['end']:
                uses.setdefault((item, match[1]), []).append((match.start(), match.end(), 'output'))
    if not uses:   # nothing reads them yet: the class still needs an output, so offer the last module's first one
        last = chosen[-1]
        first = next(iter(outputs_of(last)), None)
        if first is None:
            raise ValueError(f"'{last}' has no output to make a class from")
        uses[(last, first)] = []
    taken_outputs = set(inputs)
    outputs: dict[tuple[str, str], str] = {}
    per_module = {item: [port for (module, port) in uses if module == item] for item in chosen}
    for (item, port) in uses:
        outputs[(item, port)] = _taken_name(taken_outputs, (params.get('labels') or {}).get(item, item) if len(per_module[item]) == 1 else f'{item}_{port}')

    # --- the new class file
    summary = f"Made from {', '.join(chosen)} of {Path(source_path).stem}."
    signature = [f"    value {spec['type']} {label} source parameters.{label};" for label, spec in inputs.items()]
    for (item, port), label in outputs.items():
        kind = outputs_of(item).get(port)
        if kind is None:
            raise ValueError(f"'{item}' has no output '{port}'")
        signature.append(f'    output {kind} {label} source steps.{item}.{port};')
    configuration = [f"    parameter {spec['type']} {label} " + (f"default {spec['default']};" if spec['default'] and not spec['required'] else 'required;') for label, spec in inputs.items()]
    role = f'role {params["role"]}; ' if params.get('role') in ('Assembly', 'Part') else ''      # Make sub-assembly (assembly_levels.py)
    text = ('MT ' + name + ' {\n  descriptor { ' + role + 'usage Template; }\n  about { summary "' + summary + '"; }\n  outputs {\n' + '\n'.join(signature)
            + '\n  }\n  parameters {\n' + '\n'.join(configuration) + ('\n' if configuration else '') + '  }\n  steps {\n' + '\n'.join('    ' + line for line in body) + '\n  }\n}\n')

    if params.get('finish'):      # the last word on the text of the new file (Make sub-assembly writes its mates as lines)
        text = params['finish'](relative, text)

    # --- the caller: the chosen modules out, one instance in, and every outside reader pointed at it
    instance = _taken_name(set(rows) | set(sc._suppressed(source)), name[0].lower() + name[1:])
    indent = sc._indent(source, rows)
    lines = [f'{indent}module {qualified} {instance};'] + [f"{indent}{instance}.{label} = {spec['caller']};" for label, spec in inputs.items()]
    cuts = [sc._line_cut(source, start, end) for start, end in inside]
    where = max([end for _, end in cuts] + [(source.find('\n', rows[other]['span'][1]) + 1) or len(source) for other in outside] + [0])
    insert = ('' if where == 0 or source[where - 1] == '\n' else '\n') + '\n'.join(lines) + '\n'
    edits = [(start, end, '') for start, end in cuts] + [(where, where, insert)]
    for key, spans in uses.items():
        for start, end, kind in spans:
            edits.append((start, end, ('steps.' if kind == 'output' else '') + f'{instance}.{outputs[key]}'))
    changed = sc._apply(source, edits)

    def evaluate(src: str) -> dict:
        return evaluate_library_workspace(root, {'source_path': source_path, 'source': src, 'parameter_values': {}})
    before = evaluate(source)
    replay = existing.is_file()
    if replay:
        if existing.read_text(encoding='utf-8').replace('\r\n', '\n') != text:
            raise ValueError('That MT class already exists in this project; choose a new name')
    else:
        create_file(root, relative, text)
    try:
        after = evaluate(changed)
        if after.get('compilation_error') or (after.get('evaluation_error') and not before.get('evaluation_error')):
            raise ValueError(str(after.get('compilation_error') or after.get('evaluation_error')))
        if _signature(before) != _signature(after):
            raise ValueError('the model would change (points, edges, curves or solid volumes differ)')
    except Exception as failure:
        if not replay:      # a class that was already there (a replay) is not this attempt's to remove
            (Path(root) / relative).unlink(missing_ok=True)
        raise ValueError(f'Class extraction was undone: {failure}. Nothing was created') from failure
    return changed, f"Created {relative} from {', '.join(chosen)}", {'class_path': relative, 'class': qualified, 'instance': instance}
