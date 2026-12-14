from __future__ import annotations
import ast
from mtstudio.language.mt_descriptor import TOKEN
from mtstudio.language.mt_descriptor_compile import identifier
from mtstudio.language.mt_model_source import model_symbols

def source_map(source, geometry, recipe):
    tokens, offset = ([], 0)
    while offset < len(source):
        if source.startswith('//', offset):
            end = source.find('\n', offset)
            offset = len(source) if end < 0 else end
        elif source.startswith('/*', offset):
            end = source.find('*/', offset + 2)
            offset = len(source) if end < 0 else end + 2
        else:
            match = TOKEN.match(source, offset)
            if not match:
                offset += 1
                continue
            if match.lastgroup != 'space':
                tokens.append((match.group(), offset, match.end()))
            offset = match.end()
    declarations = {}
    for index, (word, start, _) in enumerate(tokens[:-2]):
        if word not in {'object', 'frame', 'parameter'}:
            continue
        name, _, end = tokens[index + 2]
        cursor = index + 3
        while cursor + 1 < len(tokens) and tokens[cursor][0] == '.':
            name += '.' + tokens[cursor + 1][0]
            end = tokens[cursor + 1][2]
            cursor += 2
        declarations[word, identifier(name)] = {'start': start, 'end': end, 'line': source.count('\n', 0, start) + 1}
    result = {}
    for category, names in model_symbols(geometry, recipe).items():
        word = {'objects': 'object', 'frames': 'frame', 'parameters': 'parameter'}[category]
        for key, name in names.items():
            location = declarations.get((word, identifier(name))) or declarations.get((word, identifier(name.split('.')[0])))
            if location:
                result[key] = {**location, 'symbol': name}
    return result

def _remap_expression(value, identities):
    if not isinstance(value, str):
        return value
    try:
        tree = ast.parse(value, mode='eval')
    except SyntaxError:
        return value
    if not any((isinstance(node, ast.Name) and node.id in identities and (identities[node.id] != node.id) for node in ast.walk(tree))):
        return value

    class Rename(ast.NodeTransformer):

        def visit_Name(self, node):
            return ast.copy_location(ast.Name(id=identities.get(node.id, node.id), ctx=node.ctx), node)
    return ast.unparse(ast.fix_missing_locations(Rename().visit(tree)))

def _remap(value, identities, key=''):
    # A source without explicit identity aliases needs no recursive traversal,
    # and especially no AST parsing of strings in evaluated geometry/traces.
    if not identities or all(old == new for old, new in identities.items()):
        return value
    if isinstance(value, dict):
        return {identities.get(name, name) if key == 'initial_methods' else name: _remap(item, identities, name) for name, item in value.items()}
    if isinstance(value, list):
        return [_remap(item, identities, key) for item in value]
    if isinstance(value, str):
        if key == 'id' or key.endswith('_id') or key.endswith('_ids') or (key in {'source', 'target', 'composite_parent'}):
            return identities.get(value, value)
        return _remap_expression(value, identities)
    return value
