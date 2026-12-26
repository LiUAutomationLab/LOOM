"""Lossless, unsaved source edits for generic collection component calls.

A new map is a `Collections.Maps.Map<T, R>` in the file's steps section (the user's decision of 2026-12-21: Map replaces LegacyMap for new code). Its
method is any class with its inputs named, `bind(Geometry.Points.PointXYZ, {x: item * 1 m, y: 0 m}, point)`, or a typed item class (inputs `item`,
and `context` for what every item shares, one output), through bind() when it has a context. LegacyMap, the old
compiler-built map of geometry-section files, was retired the same day: no file used it any more."""
import re

from mtstudio.language.mt_descriptor import Parser, parse_descriptor
from mtstudio.language.mt_source_document import sections, mask, closing
from mtstudio.studio.studio_source_editing import authored_workspace


def expression(text):
    if not isinstance(text, str) or len(text) > 16000: raise ValueError('Invalid collection binding')
    parser = Parser(text)
    result = parser.expression()
    if parser.peek(): raise ValueError('Expected one MT expression')
    return result


def item_method(root, method):
    """(item type, context type or '', result type) of a typed item class: inputs item (and context), one output; or an error that says so."""
    from mtstudio.harness import class_schema
    if not isinstance(method, str) or not re.fullmatch(r'[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+', method): raise ValueError('Invalid MT method reference')
    try:
        contract = class_schema.contract(method, root)
    except (KeyError, ValueError, OSError) as exc:
        raise ValueError(f'No class {method} in the library') from exc
    inputs = {entry['name']: entry['type'] for entry in contract['inputs']}
    if 'item' not in inputs or set(inputs) - {'item', 'context'} or len(contract['outputs']) != 1:
        raise ValueError(f'{method} is not an item method: a Map calls a class whose inputs are item (and context) and that has one output, '
                         'such as Collections.Math.ScaleLengthItem')
    return inputs['item'], inputs.get('context', ''), contract['outputs'][0]['type']


def named_method(root, payload):
    """(item type, result type, the bind) for any class with its inputs named: {'x': 'item * 1 m', ...}; the output when it has several."""
    from mtstudio.harness import class_schema
    method, item, fields = payload.get('method'), payload.get('item_type'), payload.get('bindings')
    if not isinstance(method, str) or not re.fullmatch(r'[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+', method): raise ValueError('Invalid MT method reference')
    if not isinstance(item, str) or not re.fullmatch(r'[A-Za-z_]\w*(?:<[\w<>, ]+>)?', item): raise ValueError('Invalid item type')
    try:
        contract = class_schema.contract(method, root)
    except (KeyError, ValueError, OSError) as exc:
        raise ValueError(f'No class {method} in the library') from exc
    inputs = {entry['name'] for entry in contract['inputs']}
    outputs = {entry['name']: entry['type'] for entry in contract['outputs']}
    if not isinstance(fields, dict) or not fields: raise ValueError('Name the inputs the Map gives the class, using item for each item')
    for name, value in fields.items():
        if name not in inputs: raise ValueError(f"{method} has no input {name} (its inputs: {', '.join(sorted(inputs))})")
        expression(value)
    output = payload.get('output') or (next(iter(outputs)) if len(outputs) == 1 else '')
    if output not in outputs: raise ValueError(f"Choose the output of {method} the Map collects: {', '.join(outputs)}")
    record = '{' + ', '.join(f'{name}: {str(value).strip()}' for name, value in fields.items() if str(value).strip()) + '}'
    return item, outputs[output], f'bind({method}, {record}' + (f', {output})' if len(outputs) > 1 else ')')


def add_map(root, payload):
    """`module Collections.Maps.Map<T, R> name;` with its items and method, added at the end of the steps section."""
    source, relative, symbol = payload['source'], payload['source_path'], payload['symbol']
    if payload.get('replace'): raise ValueError('A Map is edited on the canvas: select it and change its items or method there')
    step = next((row for row in sections(source) if row['name'] == 'algorithm'), None)
    if step is None:
        raise ValueError('A Map<T, R> goes in the steps section, and this file has none')
    if payload.get('bindings'):      # any class, its inputs by name
        item, result, method = named_method(root, payload)
        context = ''
    else:
        item, context, result = item_method(root, payload.get('method'))
        method = payload['method']
    items = payload.get('items')
    expression(items)
    if context:
        given = payload.get('context')
        if not isinstance(given, str) or not given.strip(): raise ValueError(f'{method} takes a context ({context}) that every item shares: give it')
        expression(given)
        method = f'bind({method}, {given.strip()})'
    clean = mask(source)
    if re.search(r'\b(?:module\s+[\w.<>, ]+\s+|let\s+[\w<>, ]+\s+|parameter\s+[\w<>, ]+\s+)' + re.escape(symbol) + r'\b', clean):
        raise ValueError('That MT instance name is already in use')
    lines = [f'module Collections.Maps.Map<{item}, {result}> {symbol};', f'{symbol}.items = {items.strip()};', f'{symbol}.method = {method};']
    at = step['end'] - 1
    while at > 0 and source[at - 1] in ' \t': at -= 1
    before = source[:at].rstrip(' \t')
    source = before + ('' if before.endswith('\n') else '\n') + ''.join(f'    {line}\n' for line in lines) + '  ' + source[step['end'] - 1:]
    result = authored_workspace(root, relative, source)
    if result.get('compilation_error'): raise ValueError(result['compilation_error'])
    if result['definition_only']: raise ValueError('Collection edit did not produce an editable MT model')
    wrong = [row for row in result.get('warnings') or [] if f' in {symbol} (' in row or ('bind:' in row and row.startswith('Build error'))]
    if wrong: raise ValueError(wrong[0])      # the new Map does not build: said here, and nothing is changed
    return result


def edit_collection_call(root, payload):
    source, relative = payload['source'], payload['source_path']
    symbol = payload['symbol']
    if not re.fullmatch(r'[A-Za-z_]\w*', symbol): raise ValueError('Collection instance needs a valid MT name')
    operation = payload.get('component', 'Map')
    if operation == 'Map':
        return add_map(root, payload)
    if operation != 'Count': raise ValueError('Unsupported generic collection component')
    item_type, items = payload['item_type'], payload['items']
    if not re.fullmatch(r'[A-Za-z_]\w*', item_type): raise ValueError('Invalid item type')
    expression(items)
    lines = [f'module Collections.Lists.Count {symbol} {{', f'      itemType = {item_type};', f'      items = {items};']
    lines += ['    };']
    replacement = '\n'.join(lines)
    geometry = next(row for row in sections(source) if row['name'] == 'geometry')
    clean = mask(source)
    pattern = r'\bmodule\s+[\w.]+\s+' + re.escape(symbol) + r'\s*\{'
    matches = list(re.finditer(pattern, clean[geometry['open'] + 1:geometry['end'] - 1]))
    if payload.get('replace'):
        if len(matches) != 1: raise ValueError('Collection instance is missing or ambiguous')
        start = geometry['open'] + 1 + matches[0].start()
        opened = clean.index('{', start)
        end = closing(clean, opened) + 1
        while end < len(clean) and clean[end].isspace(): end += 1
        if clean[end:end + 1] == ';': end += 1
        old = source[start:end]
        from mtstudio.studio.studio_source_editing import _has_comment
        if _has_comment(old): raise ValueError('This component contains comments; edit its MT source to preserve them')
        source = source[:start] + replacement + source[end:]
    else:
        descriptor = parse_descriptor(source)
        names = {row['id'] for row in [*descriptor['objects'], *descriptor['parameters'], *descriptor['frames']]}
        if symbol in names or matches: raise ValueError('That MT instance name is already in use')
        source = source[:geometry['end'] - 1] + '    ' + replacement + '\n  ' + source[geometry['end'] - 1:]
    result = authored_workspace(root, relative, source)
    if result.get('compilation_error'): raise ValueError(result['compilation_error'])
    if result['definition_only']: raise ValueError('Collection edit did not produce an editable MT model')
    return result
