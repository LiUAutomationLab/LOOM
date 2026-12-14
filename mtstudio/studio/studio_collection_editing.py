"""Lossless, unsaved source edits for generic collection component calls."""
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


def edit_collection_call(root, payload):
    source, relative = payload['source'], payload['source_path']
    symbol = payload['symbol']
    if not re.fullmatch(r'[A-Za-z_]\w*', symbol): raise ValueError('Collection instance needs a valid MT name')
    operation = payload.get('component', 'LegacyMap')
    if operation not in {'LegacyMap', 'Count'}: raise ValueError('Unsupported generic collection component')
    item_type, items = payload['item_type'], payload['items']
    if not re.fullmatch(r'[A-Za-z_]\w*', item_type): raise ValueError('Invalid item type')
    expression(items)
    qualified = {'LegacyMap': 'Collections.Maps.LegacyMap', 'Count': 'Collections.Lists.Count'}[operation]
    lines = [f'module {qualified} {symbol} {{', f'      itemType = {item_type};', f'      items = {items};']
    if operation == 'LegacyMap':
        method = payload['method']
        if not re.fullmatch(r'[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*', method): raise ValueError('Invalid MT method reference')
        fields = payload['bindings']
        if not isinstance(fields, dict) or not fields: raise ValueError('Map needs declared input bindings')
        for name, value in fields.items():
            if not re.fullmatch(r'[A-Za-z_]\w*', name): raise ValueError('Invalid input name')
            expression(value)
        lines += [f'      method = {method};', '      bindings = {' + ', '.join(k + ': ' + v for k, v in fields.items()) + '};']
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
