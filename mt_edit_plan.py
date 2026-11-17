"""Structured MT edits proposed by a language model, rendered and verified by LOOM.

A model never writes MT text. It proposes an edit as data: instances to add or
remove, lets to set and outputs to expose, each binding written as one MT
expression. LOOM renders the edit into the current source, compiles it,
evaluates the geometry, indexes the draft and compares every result with the
current revision. Nothing is written to disk: a verified proposal becomes an MT
draft only when the user adds it, and a file only when the user saves.

The same verification serves the local supervisor (the ``propose_edit`` skill)
and answers pasted back from an external model (``preview_external_edit``).
"""
from __future__ import annotations

import difflib
import json
import re
from pathlib import Path

from mt_source_document import content_hash, mask, sections, statements

MAX_INSTANCES = 24
MAX_LETS = 12
MAX_OUTPUTS = 4
RESERVED = {'inputs', 'outputs', 'algorithm', 'configuration', 'module', 'let', 'check', 'for', 'if'}

EDIT_PARAMETERS = {
    'type': 'object',
    'properties': {
        'explanation': {'type': 'string', 'description': 'One or two sentences: what the edit does and why'},
        'remove_instances': {'type': 'array', 'items': {'type': 'string'},
                             'description': 'Names of top-level module instances to delete with all their bindings'},
        'add_instances': {'type': 'array', 'items': {
            'type': 'object',
            'properties': {
                'class': {'type': 'string', 'description': 'Qualified class name, e.g. WingTutorial.WingRib'},
                'name': {'type': 'string', 'description': 'New instance name'},
                'bindings': {'type': 'object', 'additionalProperties': {'type': 'string'},
                             'description': 'input name -> one MT expression'},
            },
            'required': ['class', 'name', 'bindings'],
        }},
        'set_lets': {'type': 'array', 'items': {
            'type': 'object',
            'properties': {'type': {'type': 'string'}, 'name': {'type': 'string'}, 'expression': {'type': 'string'}},
            'required': ['type', 'name', 'expression'],
        }, 'description': 'Create or replace a let; LOOM places it after everything it reads'},
        'add_outputs': {'type': 'array', 'items': {
            'type': 'object',
            'properties': {'type': {'type': 'string'}, 'name': {'type': 'string'},
                           'source': {'type': 'string', 'description': 'e.g. algorithm.spar.solid'}},
            'required': ['type', 'name', 'source'],
        }},
        'set_output_sources': {'type': 'array', 'description': 'Rebind an existing output without changing its name or type.',
                               'items': {
            'type': 'object',
            'properties': {'name': {'type': 'string'}, 'source': {'type': 'string'}},
            'required': ['name', 'source'],
        }},
    },
    'required': ['explanation'],
    'additionalProperties': False,
}

EDIT_RULES = """MT basics:
- `module <Class> <name>;` creates an instance; `<name>.<input> = <expression>;` binds an input; `<name>.<output>` reads an output.
- `let <Type> <name> = <expression>;` defines a value. Model inputs are read as `inputs.<parameter>`.
- Length literals carry a unit (`0.5 m`, `0.02 m`); Real values have none. A Length divided by `1 m` is a Real.
  Functions include sin and cos; sqrt and tan of lengths are not available.
- Lists are written `[a.solid, b.solid]`. There are no loops or list comprehensions in an edit: write every instance.
Rules for an edit:
- Use only classes whose contracts you have read. Classes marked NOT EXECUTABLE cannot be evaluated.
- Bind every required input of a new instance; inputs with a default may be omitted.
- Keep the model configurable: positions and sizes must follow the model inputs and lets
  (for example `-0.3 * halfSpan`, `0.25 * inputs.rootChord`), not numbers computed for the current values.
- set_lets creates or replaces a let. Output sources are written `algorithm.<instance>.<output>` or `algorithm.<let>`.
- To change an existing output, use set_output_sources with its existing name and the new source. Use add_outputs only for new names.
- Use bare top-level names in remove_instances and keep existing objects that new bindings still read.
- LOOM compiles, evaluates and indexes every proposal. If it reports an error, change the edit and propose again."""


# --- contracts ---------------------------------------------------------------

def class_support(index, project):
    """Qualified name -> execution support for every active class in scope."""
    index.sync(project)
    table = {}
    for scope in ['standard', index.project_scope(project)]:
        with index.db(scope != 'standard') as con:
            for row in con.execute('''SELECT c.qualified_name, root.execution_support, root.operation_name
                    FROM mt_class c JOIN mt_revision r ON r.project_id=c.project_id AND r.revision_id=c.current_revision_id
                    JOIN mt_element root ON root.project_id=r.project_id AND root.revision_id=r.revision_id
                    AND root.symbol_path='@class' WHERE c.project_id=? AND c.active=1''', (scope,)):
                table[row['qualified_name']] = row['execution_support']
    return table


def _support(index, context):
    if '_edit_support' not in context:
        context['_edit_support'] = class_support(index, context['project'])
    return context['_edit_support']


def _templates(root, context):
    if '_edit_templates' not in context:
        from mt_descriptor import qualified_name
        table = {}
        for template in context['catalog']['templates']:
            if not template.get('method_signature'):
                continue
            try:
                table[qualified_name(root, Path(root) / template['source_path'])] = template
            except Exception:
                continue
        context['_edit_templates'] = table
    return context['_edit_templates']


def class_contract(root, index, context, name):
    """Inputs (with defaults), outputs, checks and execution support of one class in scope."""
    if not isinstance(name, str) or not re.fullmatch(r'[A-Za-z_][\w.]{0,127}', name):
        raise ValueError('Give a qualified class name such as WingTutorial.WingRib')
    templates = _templates(root, context)
    template = templates.get(name)
    if template is None:
        short = [qualified for qualified in templates if qualified.rsplit('.', 1)[-1] == name]
        if len(short) == 1:
            name, template = short[0], templates[short[0]]
        else:
            raise ValueError(f'{name} is not a class in this project scope' +
                             (f'; did you mean {", ".join(sorted(short)[:5])}?' if short else ''))
    support = _support(index, context).get(name)
    parameters = {row['name']: row for row in template.get('parameters') or []}
    signature = template['method_signature']
    inputs = []
    for port in signature.get('geometry_inputs') or []:
        required = (port.get('minimum') or 0) >= 1
        inputs.append({'name': port['name'], 'type': port['type'] if (port.get('maximum') or 1) == 1 else f"List<{port['type']}>",
                       'required': required})
    for port in signature.get('value_inputs') or []:
        source = port.get('source') or ''
        parameter = parameters.get(source.removeprefix('configuration.')) if source.startswith('configuration.') else None
        default = parameter.get('default') if parameter else None
        required = bool(parameter.get('required')) if parameter else not port.get('optional')
        inputs.append({'name': port['name'], 'type': port['type'],
                       **({'default': default} if default is not None and not required else {}),
                       'required': required and default is None})
    outputs = [{'name': port['name'], 'type': port['type']} for port in signature.get('outputs') or []]
    checks = []
    try:
        text = (Path(root) / template['source_path']).read_text(encoding='utf-8')
        checks = [match.group(1).strip() for match in re.finditer(r'^\s*check\s+([^;]+);', mask(text), re.M)][:6]
    except OSError:
        pass
    return {'class': name, 'summary': template.get('summary') or '', 'executable': support != 'DefinitionOnly',
            'execution_support': support, 'inputs': inputs, 'outputs': outputs, 'checks': checks}


def class_contracts(root, index, context, name=None, names=None):
    """One contract, or several in one call so a model does not spend its tool budget on reading."""
    if names is None:
        return class_contract(root, index, context, name)
    if not isinstance(names, list) or not 1 <= len(names) <= 8:
        raise ValueError('Give between 1 and 8 class names')
    contracts, missing = [], []
    for item in dict.fromkeys(names if name is None else [name, *names]):
        try:
            contracts.append(class_contract(root, index, context, item))
        except ValueError as error:
            missing.append({'name': item, 'error': str(error)})
    return {'contracts': contracts, 'missing': missing}


def contract_text(contract):
    head = f"class {contract['class']}" + ('' if contract['executable'] else '  [NOT EXECUTABLE]')
    lines = [head, f"  summary: {contract['summary']}"]
    for port in contract['inputs']:
        note = ' (required)' if port['required'] else f" (default {port['default']})" if 'default' in port else ''
        lines.append(f"  input {port['type']} {port['name']}{note}")
    lines += [f"  output {port['type']} {port['name']}" for port in contract['outputs']]
    lines += [f"  check {check}" for check in contract['checks']]
    return '\n'.join(lines)


# --- rendering ---------------------------------------------------------------

def _identifier(value, what):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z_]\w{0,63}', value) or value in RESERVED:
        raise ValueError(f'{what} must be a non-reserved MT identifier: {value!r}')
    return value


def _expression(value, what):
    from mt_solid_composition import _expression as parse
    try:
        return parse(value if isinstance(value, str) else str(value))
    except Exception:
        raise ValueError(f'{what} is not one valid MT expression: {value!r}') from None


def _type(value):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z_][\w]*(?:<[A-Za-z_][\w<>, ]*>)?', value.strip()):
        raise ValueError(f'Not an MT type: {value!r}')
    return value.strip()


def _defines(statement):
    for pattern in (r'\s*let\s+.+?\s+([A-Za-z_]\w*)\s*=', r'\s*module\s+[\w.<>,\s]+\s+([A-Za-z_]\w*)\s*;',
                    r'\s*([A-Za-z_]\w*)\.\w+\s*='):
        match = re.match(pattern, statement, re.S)
        if match:
            return match.group(1)
    return None


def _output_source(output, name):
    source = str(output.get('source') or '').strip()
    if not re.fullmatch(r'(?:algorithm\.)?[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)?', source):
        raise ValueError(f'Output {name} needs a source such as algorithm.spar.solid')
    return source if source.startswith('algorithm.') else 'algorithm.' + source


def normalize_edit(edit):
    """Accept the edit itself, or a tool-call wrapper around it."""
    if isinstance(edit, dict):
        for key in ('arguments', 'args', 'parameters', 'edit'):
            if isinstance(edit.get(key), (dict, str)) and not edit.keys() & EDIT_PARAMETERS['properties'].keys():
                edit = edit[key]
                break
        if isinstance(edit, str):
            edit = json.loads(edit)
    if not isinstance(edit, dict):
        raise ValueError('An edit is a JSON object with add_instances, remove_instances, set_lets or add_outputs')
    unknown = set(edit) - set(EDIT_PARAMETERS['properties'])
    if unknown:
        raise ValueError('Unknown edit fields: ' + ', '.join(sorted(unknown)))
    return edit


def render_edit(root, index, context, edit):
    """Validate an edit against the class contracts and render it into the current source."""
    edit = normalize_edit(edit)
    source = context['source']
    remove_instances = edit.get('remove_instances') or []
    if not isinstance(remove_instances, list):
        raise ValueError('remove_instances must be a list of names')
    newline = '\r\n' if '\r\n' in source else '\n'
    blocks = {row['header']: row for row in sections(source)}
    algorithm = blocks.get('algorithm')
    if not algorithm:
        raise ValueError('The current MT has no algorithm block to edit')
    body = statements(algorithm['body'])
    tail = algorithm['body'][sum(map(len, body)):]
    existing = {_defines(mask(row)) for row in body if re.match(r'\s*module\b', mask(row))}
    removed = []
    for name in remove_instances:
        _identifier(name, 'An instance to remove')
        if name not in existing:
            raise ValueError(f'There is no top-level instance named {name} to remove')
        body = [row for row in body if _defines(mask(row)) != name]
        removed.append(name)
    taken = {name for name in (_defines(mask(row)) for row in body) if name}
    instances = edit.get('add_instances') or []
    lets = edit.get('set_lets') or []
    outputs = edit.get('add_outputs') or []
    output_sources = edit.get('set_output_sources') or []
    if any(not isinstance(items, list) for items in (instances, lets, outputs, output_sources)):
        raise ValueError('add_instances, set_lets, add_outputs and set_output_sources are lists')
    if len(instances) > MAX_INSTANCES or len(lets) > MAX_LETS or len(outputs) + len(output_sources) > MAX_OUTPUTS:
        raise ValueError(f'At most {MAX_INSTANCES} instances, {MAX_LETS} lets and {MAX_OUTPUTS} outputs per edit')
    if not (instances or lets or outputs or removed or output_sources):
        raise ValueError('The edit changes nothing')
    for item in instances:
        if not isinstance(item, dict):
            raise ValueError('Each new instance is an object with class, name and bindings')
        name = _identifier(item.get('name'), 'An instance name')
        if name in taken:
            raise ValueError(f'The name {name} is already used in this algorithm')
        contract = class_contract(root, index, context, item.get('class'))
        if not contract['executable']:
            raise ValueError(f"{contract['class']} is NOT EXECUTABLE in LOOM; choose another class")
        bindings = item.get('bindings') or {}
        if not isinstance(bindings, dict):
            raise ValueError(f'Bindings of {name} must map input names to expressions')
        ports = {port['name']: port for port in contract['inputs']}
        unknown = set(bindings) - set(ports)
        if unknown:
            raise ValueError(f"{contract['class']} has no input {', '.join(sorted(unknown))}; its inputs are {', '.join(ports)}")
        missing = [port for port, row in ports.items() if row['required'] and port not in bindings]
        if missing:
            raise ValueError(f"{name} needs a binding for {', '.join(missing)}")
        body.append(f"{newline}{newline}    module {contract['class']} {name};")
        for port, expression in bindings.items():
            body.append(f"{newline}    {name}.{port} = {_expression(expression, f'{name}.{port}')};")
        taken.add(name)
    pending = []
    for let in lets:
        if not isinstance(let, dict):
            raise ValueError('Each let is an object with type, name and expression')
        name = _identifier(let.get('name'), 'A let name')
        expression = _expression(let.get('expression'), f'let {name}')
        body = [row for row in body if not (re.match(r'\s*let\b', mask(row)) and _defines(mask(row)) == name)]
        pending.append((name, f"{newline}    let {_type(let.get('type'))} {name} = {expression};", expression))
    # A let goes after the last line defining anything it reads.
    for _ in range(len(pending) + 1):
        for entry in list(pending):
            name, line, expression = entry
            reads = set(re.findall(r'\b([A-Za-z_]\w*)\b', expression)) - {'inputs'}
            if any(other[0] in reads for other in pending if other is not entry):
                continue
            positions = [i for i, row in enumerate(body) if _defines(mask(row)) in reads]
            at = max(positions) + 1 if positions else 0
            body.insert(at, line)
            pending.remove(entry)
    if pending:
        raise ValueError('The new lets read each other in a cycle')
    changes = [(algorithm['open'] + 1, algorithm['end'] - 1, ''.join(body) + tail)]
    if not (outputs or output_sources):
        start, end, replacement = changes[0]
        return source[:start] + replacement + source[end:], edit
    signature = blocks.get('methodSignature')
    if not signature:
        raise ValueError('The current MT has no methodSignature block to edit')
    declarations = statements(signature['body'])
    signature_tail = signature['body'][sum(map(len, declarations)):]
    declared = {}
    for i, row in enumerate(declarations):
        match = re.match(r'\s*(?:redeclare\s+)?output\s+.+?\s+(\w+)\s+source\s+([^;\s]+)', mask(row), re.S)
        if match:
            declared[match[1]] = (i, match.span(2))
    for output in output_sources:
        if not isinstance(output, dict):
            raise ValueError('Each output source change is an object with name and source')
        name = _identifier(output.get('name'), 'An output name')
        if name not in declared:
            raise ValueError(f'There is no local output named {name} with a source to change')
        i, (start, end) = declared[name]
        row = declarations[i]
        source_ref = _output_source(output, name)
        declarations[i] = row[:start] + source_ref + row[end:]
        declared[name] = (i, (start, start + len(source_ref)))
    for output in outputs:
        if not isinstance(output, dict):
            raise ValueError('Each output is an object with type, name and source')
        name = _identifier(output.get('name'), 'An output name')
        if name in declared:
            raise ValueError(f'The output {name} already exists')
        source_ref = _output_source(output, name)
        declarations.append(f"{newline}    output {_type(output.get('type'))} {name} source {source_ref};")
        declared[name] = None
    changes.append((signature['open'] + 1, signature['end'] - 1, ''.join(declarations) + signature_tail))
    text = source
    for start, end, replacement in sorted(changes, reverse=True):
        text = text[:start] + replacement + text[end:]
    return text, edit


# --- verification ------------------------------------------------------------

def _meshes(workspace):
    rows = {}
    for mesh in (workspace.get('wireframe') or {}).get('meshes', []):
        bounds = mesh.get('bounds')
        rows[str(mesh['id']).replace('geometry_mt_outputs.', '')] = {
            'closed': bool(mesh.get('closed')), 'volume': mesh.get('volume'),
            'bounds': [round(value, 4) for value in bounds] if bounds else None}
    return rows


def verify_edit(root, index, context, edit, chat=None):
    """Render, compile, evaluate and index an edit; never raise for a model's mistake."""
    from studio_library_workspace import library_workspace
    try:
        proposed, edit = render_edit(root, index, context, edit)
    except (ValueError, KeyError, TypeError, json.JSONDecodeError) as error:
        return {'verified': False, 'stage': 'contract', 'error': str(error)}
    path, source = context['source_path'], context['source']
    allowed = index.allowed_paths(context['project'])
    if '_edit_before' not in context:
        context['_edit_before'] = _meshes(library_workspace(root, path, source_override=source, allowed_paths=allowed))
    before = context['_edit_before']
    try:
        after_workspace = library_workspace(root, path, source_override=proposed, allowed_paths=allowed)
    except Exception as error:  # A malformed draft must come back to the model as data.
        return {'verified': False, 'stage': 'compile', 'error': str(error)[:600]}
    problem = (after_workspace.get('compilation_error') or after_workspace.get('evaluation_error')
               or '; '.join(after_workspace.get('warnings') or []))
    if problem:
        return {'verified': False, 'stage': 'evaluate', 'error': problem[:600]}
    after = _meshes(after_workspace)
    unchanged, changed, removed, added = [], [], [], []
    for key, row in before.items():
        new = after.get(key)
        if new is None:
            removed.append(key)
        elif abs((new['volume'] or 0) - (row['volume'] or 0)) <= 1e-9 * max(1, abs(row['volume'] or 0)) and new['bounds'] == row['bounds']:
            unchanged.append(key)
        else:
            changed.append({'id': key, **new})
    added = [{'id': key, **row} for key, row in after.items() if key not in before]
    if any(row['closed'] and not (row['volume'] or 0) > 0 for row in added + changed):
        return {'verified': False, 'stage': 'evaluate', 'error': 'A solid in the draft has no positive volume'}
    graph = index.graph(context['project'], path, source_override=proposed)
    if graph['revision']['index_status'] != 'Complete':
        return {'verified': False, 'stage': 'index',
                'error': 'The draft has incomplete indexed facts: ' + (graph['revision']['diagnostic_text'] or '')}
    if chat is not None:
        chat._source_is_unchanged(context)
    names = [item['name'] for item in edit.get('add_instances') or []]
    return {
        'verified': True,
        'explanation': str(edit.get('explanation') or '')[:600],
        'edit': edit,
        'label': ', '.join(names) or ', '.join(item['name'] for item in edit.get('set_lets') or []) or 'edit',
        'source_path': path, 'source_hash': context['source_hash'], 'source_set_hash': context['source_set_hash'],
        'proposed_source': proposed, 'proposed_hash': content_hash(proposed),
        'diff': ''.join(difflib.unified_diff(source.splitlines(True), proposed.splitlines(True),
                                             fromfile=path, tofile=path + ' (draft)')),
        'verification': {'compiled': True, 'indexed': True, 'unchanged': unchanged, 'changed': changed,
                         'removed': removed, 'added': added,
                         'lines_added': max(0, proposed.count('\n') - source.count('\n')),
                         'lines_removed': max(0, source.count('\n') - proposed.count('\n'))},
        'source_changed': False,
    }


def model_view(result):
    """The part of a verification the model needs to judge and repair its edit."""
    if not result.get('verified'):
        return {key: result[key] for key in ('verified', 'stage', 'error') if key in result}
    check = result['verification']
    return {'verified': True, 'unchanged': check['unchanged'], 'changed': check['changed'],
            'removed': check['removed'], 'added': check['added'],
            'note': 'Compiled, evaluated and indexed. The user decides whether to add it to the MT draft.'}


# --- external models (copy and paste) -----------------------------------------

def external_context(root, index, context, request, *, extra_classes=()):
    """Everything an external model needs, as one text the user copies and pastes."""
    if not isinstance(request, str) or not request.strip() or len(request) > 4000:
        raise ValueError('Write the request first')
    templates = _templates(root, context)
    graph = context['graph']
    used = sorted({node['construction_name'] for node in graph['nodes']
                   if node['kind'] == 'Module' and node.get('construction_name') in templates})
    project = sorted(name for name in templates if name.startswith(context['project'] + '.'))
    names = list(dict.fromkeys(project + used + [name for name in extra_classes if name in templates]))
    contracts = [contract_text(class_contract(root, index, context, name)) for name in names]
    support = _support(index, context)
    catalogue = sorted(name for name in templates
                       if name.startswith('Geometry.') and support.get(name) not in (None, 'DefinitionOnly')
                       and name not in names)
    schema = json.dumps(EDIT_PARAMETERS, indent=1)
    # The project's own classes used by this file show how its geometry is placed.
    own = [name for name in used if name.startswith(context['project'] + '.')]
    sources = []
    for name in own[:4]:
        try:
            sources.append(f"{templates[name]['source_path']}:\n```\n" +
                           (Path(root) / templates[name]['source_path']).read_text(encoding='utf-8').rstrip() + '\n```')
        except OSError:
            continue
    return '\n'.join([
        'You are helping a student edit a LOOM MT model. You cannot run LOOM; LOOM will check your answer.',
        'Answer with ONE JSON object only (in a ```json block): a structured edit that follows the schema below.',
        'LOOM renders it into the file, compiles it, evaluates the geometry and shows the result to the student.',
        '', EDIT_RULES, '',
        'Edit schema (JSON Schema):', '```json', schema, '```', '',
        f"Current file {context['source_path']}:", '```', context['source'].rstrip(), '```', '',
        'Class contracts (from the LOOM knowledge graph):', '', '\n\n'.join(contracts), '',
        *(['Source of the project classes this file uses:', '', '\n\n'.join(sources), ''] if sources else []),
        'Other executable geometry classes in the Standard Library (inputs -> outputs; * = required):',
        '\n'.join(_one_line(class_contract(root, index, context, name)) for name in catalogue), '',
        f'Request: {request.strip()}',
    ])


def _one_line(contract):
    inputs = ', '.join(f"{port['name']}{'*' if port['required'] else ''}: {port['type']}" for port in contract['inputs'])
    outputs = ', '.join(f"{port['name']}: {port['type']}" for port in contract['outputs'])
    summary = re.split(r'(?<=\.)\s', contract['summary'] or '', maxsplit=1)[0][:110]
    return f"- {contract['class']}({inputs}) -> {outputs}. {summary}"


def parse_external_answer(text):
    """Find the JSON edit in a pasted answer (plain JSON, a ```json block or a tool call)."""
    if isinstance(text, dict):
        return normalize_edit(text)
    if not isinstance(text, str) or not text.strip() or len(text) > 200_000:
        raise ValueError('Paste the external model\'s answer first')
    blocks = re.findall(r'```(?:json)?\s*(\{.*?\})\s*```', text, re.S)
    candidates = blocks or ([text[text.find('{'):text.rfind('}') + 1]] if '{' in text else [])
    for candidate in candidates:
        try:
            return normalize_edit(json.loads(candidate))
        except (ValueError, json.JSONDecodeError):
            continue
    raise ValueError('No JSON edit found in the pasted answer. Ask the external model to answer with one JSON object.')


def external_feedback(result):
    """Text to paste back into the external model when a check fails."""
    return ('LOOM checked your edit and it did not pass.\n'
            f"Stage: {result.get('stage', 'check')}\nError: {result.get('error')}\n"
            'Fix the edit and answer again with one JSON object only.')


def _context_for(root, index, payload):
    from studio_chat import ChatService
    chat = ChatService(Path(root).resolve(), index=index, model_factory=lambda: None)
    return chat, chat.context(payload)


def preview_external_edit(root, index, payload):
    """Check an edit pasted back from an external model against the same snapshot."""
    chat, context = _context_for(root, index, payload)
    if (payload.get('source_hash') and payload['source_hash'] != context['source_hash']) or \
            (payload.get('source_set_hash') and payload['source_set_hash'] != context['source_set_hash']):
        raise ValueError('The source or library changed since you copied the context; copy it again')
    try:
        edit = parse_external_answer(payload.get('answer'))
    except ValueError as error:
        result = {'verified': False, 'stage': 'parse', 'error': str(error)}
    else:
        result = verify_edit(Path(root).resolve(), index, context, edit, chat)
    if not result['verified']:
        result['feedback'] = external_feedback(result)
    return result


def external_context_payload(root, index, payload):
    chat, context = _context_for(root, index, payload)
    text = external_context(Path(root).resolve(), index, context, payload.get('request'))
    return {'prompt': text, 'characters': len(text), 'source_hash': context['source_hash'],
            'source_set_hash': context['source_set_hash'], 'source_path': context['source_path']}
