"""Configurations kept in the MT file (Manage > Configurations; SolidCraft's Configure and Display Configuration Table).

A configuration is a named row of what varies between versions of one design:
- values        parameter -> expression (the configuration's parameter values)
- features      module -> true (suppressed in this configuration) | false (built)
- materials     module -> material name, for a module whose class has a `material` input (Assign material)
- appearances   module -> colour, for a module whose class has a `colour` input (Face appearance, Body appearance)
A cell left out keeps what the model has ("not configured"). Rules (`rule` text, `enabled`) must hold for every configuration.

Configuration inputs (EXP-058, as Onshape's): several independent choices, a list ("Size": S/M/L) or a check ("Lid": off/on), each option
setting several cells. configuration.combine writes every combination into the table as a row ("M · Lid") that remembers its `choice`
({input: option}); rows made by hand are kept. The table stays the way to see, apply and compare every combination.

They live in the class's own ``descriptor { ... }`` block, beside the saved views, as one JSON text per row:

    configurations [ "{\"name\": \"Small\", \"values\": {\"width\": \"40 mm\"}, \"features\": {\"fillet1\": true}}", ... ];
    configuration_rules [ "{\"rule\": \"length >= 2 * width\", \"enabled\": true}" ];
    configuration_inputs [ "{\"name\": \"Size\", \"kind\": \"list\", \"options\": [{\"name\": \"S\", \"values\": {\"width\": \"40 mm\"}}, ...]}" ];

so they travel with the file (before, they were kept in one browser's storage only). Applying a configuration is one source edit: the
parameter values, then suppression, then the material and appearance inputs, so Undo takes it back in one step.
"""
from __future__ import annotations

import itertools
import json
import re

from mtstudio.studio.studio_document import STRING, _quote, _read_block, _unquote, _write_block

MAX_CONFIGURATIONS = 64
MAX_RULES = 40
MAX_NAME = 40
KEY, RULES_KEY, INPUTS_KEY = 'configurations', 'configuration_rules', 'configuration_inputs'
MAX_INPUTS, MAX_OPTIONS = 6, 12
CELLS = ('values', 'features', 'materials', 'appearances')
NAME = re.compile(r'[A-Za-z_]\w*')
COLOUR_INPUTS = ('colour', 'color')


def _texts(expression: str | None) -> list[dict]:
    rows = []
    for text in STRING.findall(expression or ''):
        try:
            row = json.loads(_unquote(text))
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def _expression(rows: list[dict]) -> str:
    texts = [_quote(json.dumps(row, separators=(', ', ': '), ensure_ascii=False)) for row in rows]
    return '[\n' + ',\n'.join(f'      {text}' for text in texts) + '\n    ]'


def _strings(value, what: str, name: str) -> dict:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ValueError(f'{what} of configuration {name!r} must be a table of name: text')
    out = {}
    for key, text in value.items():
        if not NAME.fullmatch(str(key)):
            raise ValueError(f'{what} of configuration {name!r}: {key!r} is not a parameter or module name')
        text = str(text).strip()
        if text:
            if len(text) > 200 or re.search(r'[\x00-\x1f]', text):
                raise ValueError(f'{what} of configuration {name!r}: the value for {key} is too long or has a control character')
            out[str(key)] = text
    return out


def clean_row(row) -> dict:
    if not isinstance(row, dict):
        raise ValueError('A configuration is a table with a name')
    name = ' '.join(str(row.get('name', '')).split())
    if not name or len(name) > MAX_NAME or re.search(r'[\x00-\x1f]', name):
        raise ValueError(f'A configuration needs a name of 1 to {MAX_NAME} characters')
    features = row.get('features') or {}
    if not isinstance(features, dict) or not all(NAME.fullmatch(str(k)) and isinstance(v, bool) for k, v in features.items()):
        raise ValueError(f'features of configuration {name!r} must be module: true (suppressed) | false (built)')
    out = {'name': name, 'values': _strings(row.get('values'), 'values', name)}
    for key, value in (('features', dict(features)), ('materials', _strings(row.get('materials'), 'materials', name)),
                       ('appearances', _strings(row.get('appearances'), 'appearances', name))):
        if value:
            out[key] = value
    choice = row.get('choice')
    if isinstance(choice, dict) and choice:     # made by configuration.combine: {input: option}
        out['choice'] = {' '.join(str(k).split())[:MAX_NAME]: ' '.join(str(v).split())[:MAX_NAME] for k, v in choice.items()}
    return out


def clean_input(row) -> dict:
    """One configuration input: {name, kind: 'list' | 'check', options: [{name, values?, features?, materials?, appearances?}]}. A check has two
    options, the first meaning off (it may set nothing)."""
    if not isinstance(row, dict):
        raise ValueError('A configuration input is a table with a name and its options')
    name = ' '.join(str(row.get('name', '')).split())
    if not name or len(name) > MAX_NAME or re.search(r'[\x00-\x1f·]', name):
        raise ValueError(f'A configuration input needs a name of 1 to {MAX_NAME} characters (no ·)')
    kind = row.get('kind') or 'list'
    if kind not in ('list', 'check'):
        raise ValueError(f'Input {name!r}: the kind is list or check')
    options = row.get('options') or []
    if kind == 'check' and len(options) == 0:
        options = [{'name': 'Off'}, {'name': 'On'}]
    if not isinstance(options, list) or not 2 <= len(options) <= MAX_OPTIONS or (kind == 'check' and len(options) != 2):
        raise ValueError(f'Input {name!r}: a list has 2 to {MAX_OPTIONS} options, a check has 2 (off, on)')
    out = []
    for option in options:
        if not isinstance(option, dict):
            raise ValueError(f'Input {name!r}: each option is a table with a name')
        if re.search('·', str(option.get('name', ''))):
            raise ValueError(f'Input {name!r}: an option name cannot hold ·')
        cleaned = clean_row(option)
        cleaned.pop('choice', None)
        out.append(cleaned)
    names = [option['name'] for option in out]
    if len(set(names)) != len(names):
        raise ValueError(f'Input {name!r}: two options have the same name')
    return {'name': name, 'kind': kind, 'options': out}


def combinations(inputs: list[dict], limit: int = MAX_CONFIGURATIONS) -> list[dict]:
    """Every combination of the inputs' options as configuration rows, named by the options joined with · (a check's off option is left out
    of the name; its on option is shown as the input's name when it is called On). Two options that set one cell to different values are an error."""
    inputs = [clean_input(row) for row in inputs]
    if not inputs:
        return []
    count = 1
    for row in inputs:
        count *= len(row['options'])
    if count > limit:
        raise ValueError(f'The inputs make {count} combinations; a model keeps at most {limit} configurations')
    rows = []
    for picks in itertools.product(*[row['options'] for row in inputs]):
        cells, owner, words = {key: {} for key in CELLS}, {}, []
        for row, option in zip(inputs, picks):
            for key in CELLS:
                for cell, value in (option.get(key) or {}).items():
                    if cell in cells[key] and cells[key][cell] != value:
                        raise ValueError(f"{owner[(key, cell)]} and {row['name']} = {option['name']} both set {cell} ({cells[key][cell]} and {value})")
                    cells[key][cell], owner[(key, cell)] = value, f"{row['name']} = {option['name']}"
            if row['kind'] == 'check':
                if option is row['options'][1]:
                    words.append(row['name'] if option['name'].lower() == 'on' else option['name'])
            else:
                words.append(option['name'])
        name = ' · '.join(words) or 'Base'
        rows.append(clean_row({'name': name[:MAX_NAME], 'choice': {row['name']: option['name'] for row, option in zip(inputs, picks)},
                               **{key: value for key, value in cells.items() if value}}))
    names = [row['name'] for row in rows]
    twice = sorted({name for name in names if names.count(name) > 1})
    if twice:
        raise ValueError(f'Two combinations are called {twice[0]!r}: give the options shorter or different names')
    return rows


def combine_configurations(root, source: str, params: dict) -> tuple[str, str, dict]:
    """Save the inputs (when given) and write every combination of them into the table, in place of the rows an earlier combine made;
    configurations made by hand stay."""
    inputs = params['inputs'] if 'inputs' in params else configurations_of(source)[INPUTS_KEY]
    made = combinations(inputs)
    kept = [row for row in configurations_of(source)[KEY] if not row.get('choice') and row['name'] not in {item['name'] for item in made}]
    if len(kept) + len(made) > MAX_CONFIGURATIONS:
        raise ValueError(f'{len(made)} combinations and {len(kept)} other configurations: a model keeps at most {MAX_CONFIGURATIONS}')
    source, _said, _ = save_configurations(root, source, {'rows': kept + made, 'inputs': inputs})
    return source, f"{len(made)} combination(s) of {len(inputs)} input(s) in the table" + (f', {len(kept)} other configuration(s) kept' if kept else ''), {}


def clean_rule(row) -> dict:
    if isinstance(row, str):
        row = {'rule': row}
    if not isinstance(row, dict):
        raise ValueError('A configuration rule is a text, or a table with rule and enabled')
    rule = ' '.join(str(row.get('rule', '')).split())
    if not rule or len(rule) > 400:
        raise ValueError('A configuration rule needs its text (up to 400 characters)')
    out = {'rule': rule, 'enabled': bool(row.get('enabled', True))}
    name = ' '.join(str(row.get('name', '')).split())[:MAX_NAME]
    return {**out, 'name': name} if name else out


def configurations_of(source: str) -> dict:
    """{'configurations': [...], 'configuration_rules': [...]} as the file keeps them."""
    try:
        descriptor = _read_block(source, 'descriptor')
    except ValueError:
        return {KEY: [], RULES_KEY: [], INPUTS_KEY: []}
    rows, rules, inputs = [], [], []
    for row in _texts(descriptor.get(KEY)):
        try:
            rows.append(clean_row(row))
        except ValueError:
            continue
    for row in _texts(descriptor.get(RULES_KEY)):
        try:
            rules.append(clean_rule(row))
        except ValueError:
            continue
    for row in _texts(descriptor.get(INPUTS_KEY)):
        try:
            inputs.append(clean_input(row))
        except ValueError:
            continue
    return {KEY: rows, RULES_KEY: rules, INPUTS_KEY: inputs}


def save_configurations(root, source: str, params: dict) -> tuple[str, str, dict]:
    """Write the whole configuration table (rows) and, when given, the rules into the file; an empty list removes them."""
    if 'rows' not in params and 'rules' not in params and 'inputs' not in params:
        raise ValueError('Give rows: [configuration, ...], rules: [rule, ...] and/or inputs: [input, ...]')
    descriptor = _read_block(source, 'descriptor')
    said = []
    if 'rows' in params:
        rows = [clean_row(row) for row in params.get('rows') or []]
        names = [row['name'] for row in rows]
        twice = sorted({name for name in names if names.count(name) > 1})
        if twice:
            raise ValueError(f'Two configurations are called {twice[0]!r}: each needs its own name')
        if len(rows) > MAX_CONFIGURATIONS:
            raise ValueError(f'A model keeps at most {MAX_CONFIGURATIONS} configurations')
        if rows:
            descriptor[KEY] = _expression(rows)
        else:
            descriptor.pop(KEY, None)
        said.append(f'{len(rows)} configuration(s)')
    if 'rules' in params:
        rules = [clean_rule(row) for row in params.get('rules') or []]
        if len(rules) > MAX_RULES:
            raise ValueError(f'A model keeps at most {MAX_RULES} configuration rules')
        if rules:
            descriptor[RULES_KEY] = _expression(rules)
        else:
            descriptor.pop(RULES_KEY, None)
        said.append(f'{len(rules)} rule(s)')
    if 'inputs' in params:
        inputs = [clean_input(row) for row in params.get('inputs') or []]
        if len(inputs) > MAX_INPUTS:
            raise ValueError(f'A model keeps at most {MAX_INPUTS} configuration inputs')
        names = [row['name'] for row in inputs]
        if len(set(names)) != len(names):
            raise ValueError('Two configuration inputs have the same name')
        if inputs:
            descriptor[INPUTS_KEY] = _expression(inputs)
        else:
            descriptor.pop(INPUTS_KEY, None)
        said.append(f'{len(inputs)} input(s)')
    return _write_block(source, 'descriptor', descriptor), 'Saved ' + ' and '.join(said), {}


def set_in_configurations(root, source: str, parameter: str, value: str, which) -> tuple[str, list[str]]:
    """`parameter` made `value` in configurations (DM-083): 'all' is every one that has a value of its own for it (the others read the model's),
    a list of names those, with a value of their own or not. Gives the source and the names changed."""
    rows = configurations_of(source)[KEY]
    names = [row['name'] for row in rows]
    missing = [name for name in ([] if which == 'all' else which) if name not in names]
    if missing:
        raise ValueError(f"No configuration named {missing[0]!r}. The file's configurations: {', '.join(names) or 'none yet'}")
    chosen = [row for row in rows if (parameter in row['values'] if which == 'all' else row['name'] in which)]
    for row in chosen:
        row['values'][parameter] = value
    return (save_configurations(root, source, {'rows': rows})[0] if chosen else source), [row['name'] for row in chosen]


def _inputs_of(root, class_name: str | None) -> set[str]:
    if not class_name:
        return set()
    from mtstudio.studio.studio_commands import describe_module
    try:
        return {row['name'] for row in describe_module(root, class_name)['parameters']}
    except (KeyError, ValueError):
        return set()


def apply_configuration(root, source: str, params: dict) -> tuple[str, str, dict]:
    """Make one configuration current: its parameter values, which features are suppressed, and the material and appearance inputs."""
    from mtstudio.studio.studio_commands import edit_module, list_modules, list_parameters, set_parameters, suppress_module, unsuppress_module
    name = ' '.join(str(params.get('name', '')).split())
    row = next((item for item in configurations_of(source)[KEY] if item['name'] == name), None)
    if row is None:
        known = ', '.join(item['name'] for item in configurations_of(source)[KEY]) or 'none yet'
        raise ValueError(f"No configuration named {name!r}. The file's configurations: {known}")
    changed = []
    current = {item['name']: str(item.get('default') or '').strip() for item in list_parameters(source)}
    values = {key: value for key, value in row['values'].items() if key in current and current[key] != value}
    missing = sorted(set(row['values']) - set(current))
    if missing:
        raise ValueError(f"Configuration {name!r} sets {', '.join(missing)}, which the model no longer has as parameters")
    if values:
        source = set_parameters(root, source, {'values': values})[0]
        changed.append(f'{len(values)} parameter(s)')
    for module, suppressed in (row.get('features') or {}).items():
        state = {item['name']: item for item in list_modules(source)}
        if module not in state:
            raise ValueError(f"Configuration {name!r} suppresses or builds {module}, which the model no longer has")
        if suppressed and not state[module]['suppressed']:
            source = suppress_module(root, source, {'name': module, 'bypass': True})[0]
            changed.append(f'suppressed {module}')
        elif not suppressed and state[module]['suppressed']:
            source = unsuppress_module(root, source, {'name': module})[0]
            changed.append(f'built {module}')
    for kind, inputs in (('materials', ('material',)), ('appearances', COLOUR_INPUTS)):
        for module, value in (row.get(kind) or {}).items():
            state = {item['name']: item for item in list_modules(source)}
            if module not in state or state[module]['suppressed']:
                raise ValueError(f"Configuration {name!r} sets the {kind[:-1]} of {module}, which the model does not build now")
            port = next((item for item in inputs if item in _inputs_of(root, state[module]['class'])), None)
            if port is None:
                raise ValueError(f"{module} ({str(state[module]['class']).split('.')[-1]}) has no {inputs[0]} input for configuration {name!r} to set")
            text = json.dumps(value)
            if state[module]['bindings'].get(port, '').strip() != text:
                source = edit_module(root, source, {'name': module, 'bindings': {port: text}})[0]
                changed.append(f'{module}.{port} {value}')
    return source, f"Configuration {name}: " + (', '.join(changed) if changed else 'already current'), {}
