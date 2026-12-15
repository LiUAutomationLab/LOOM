"""Configurations kept in the MT file (Manage > Configurations; SolidCraft's Configure and Display Configuration Table).

A configuration is a named row of what varies between versions of one design:
- values        parameter -> expression (the configuration's parameter values)
- features      module -> true (suppressed in this configuration) | false (built)
- materials     module -> material name, for a module whose class has a `material` input (Assign material)
- appearances   module -> colour, for a module whose class has a `colour` input (Face appearance, Body appearance)
A cell left out keeps what the model has ("not configured"). Rules (`rule` text, `enabled`) must hold for every configuration.

They live in the class's own ``descriptor { ... }`` block, beside the saved views, as one JSON text per row:

    configurations [ "{\"name\": \"Small\", \"values\": {\"width\": \"40 mm\"}, \"features\": {\"fillet1\": true}}", ... ];
    configuration_rules [ "{\"rule\": \"length >= 2 * width\", \"enabled\": true}" ];

so they travel with the file (before, they were kept in one browser's storage only). Applying a configuration is one source edit: the
parameter values, then suppression, then the material and appearance inputs, so Undo takes it back in one step.
"""
from __future__ import annotations

import json
import re

from mtstudio.studio.studio_document import STRING, _quote, _read_block, _unquote, _write_block

MAX_CONFIGURATIONS = 64
MAX_RULES = 40
MAX_NAME = 40
KEY, RULES_KEY = 'configurations', 'configuration_rules'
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
    return out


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
        return {KEY: [], RULES_KEY: []}
    rows, rules = [], []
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
    return {KEY: rows, RULES_KEY: rules}


def save_configurations(root, source: str, params: dict) -> tuple[str, str, dict]:
    """Write the whole configuration table (rows) and, when given, the rules into the file; an empty list removes them."""
    if 'rows' not in params and 'rules' not in params:
        raise ValueError('Give rows: [configuration, ...] and/or rules: [rule, ...]')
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
