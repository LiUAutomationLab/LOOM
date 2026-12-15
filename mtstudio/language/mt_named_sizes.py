"""Named entries of a list of sizes (choice 2A, 2026-12-13): `plate.sizes = [width = 80 mm, height = inputs.depth / 2, corner = 6 mm];`.

Each entry reads as a call of NAMED with its name and its value, so everything that walks an expression (what a step needs, renames, the
written text) walks into it as into any other. It is a Size: a length, an angle or a whole number with a name. A size can be a formula of the
sizes before it (`half = width / 2`), and a later step can read one as `plate.sizes.width`: both are put in as the value's own expression.
The sketch reads the names in its statements (kernel/sketch_sizes.py).
"""
from __future__ import annotations

from copy import deepcopy

NAMED = 'namedSize'
KINDS = ('Length', 'Angle', 'Integer', 'String', 'Text')      # words: only for a text of the sketch to show ({part})


def read_entry(parser, before):
    """One `name = value` entry, when that is what comes next; else None. `before`: the entries read so far."""
    at, tokens = parser.index, parser.tokens
    if not (at + 1 < len(tokens) and tokens[at][0] == 'name' and tokens[at + 1][1] == '='):
        if before and before[0].get('name') == NAMED and before[0]['kind'] == 'call':
            parser.fail('Every entry of this list has a name: write name = value here too')
        return None
    if before and not is_named(before[0]):
        parser.fail('Every entry of this list has a name, or none has')
    name = parser.name()
    known = {row['arguments'][0]['value']: row['arguments'][1] for row in before}
    if name in known:
        parser.fail(f'Two sizes are called {name}. Give each its own name')
    parser.take('=')
    return {'kind': 'call', 'name': NAMED, 'arguments': [{'kind': 'string', 'value': name}, put_in(parser.expression(), known)]}


def is_named(node):
    return isinstance(node, dict) and node.get('kind') == 'call' and node.get('name') == NAMED


def put_in(node, known):
    """The expression with each bare name of `known` replaced by its expression."""
    if isinstance(node, list):
        return [put_in(item, known) for item in node]
    if not isinstance(node, dict):
        return node
    if node.get('kind') == 'ref' and len(node['path']) == 1 and node['path'][0] in known:
        return deepcopy(known[node['path'][0]])
    return {key: put_in(value, known) for key, value in node.items()}


def settle(result, fail):
    """`plate.sizes.width` read by a step of the same file becomes the size's own expression."""
    held = {}

    def keep(name, listed):
        if isinstance(listed, dict) and listed.get('kind') == 'list' and listed['items'] and is_named(listed['items'][0]):
            held[name] = {item['arguments'][0]['value']: item['arguments'][1] for item in listed['items']}
    for row in result['body']:
        if row.get('kind') == 'module':
            keep(row['id'], (row.get('bindings') or {}).get('sizes'))
        elif row.get('kind') == 'binding' and len(row['target']) == 2 and row['target'][1] == 'sizes':      # plate.sizes = [...];
            keep(row['target'][0], row['expression'])
    if not held:
        return

    def walk(node, at):
        if isinstance(node, list):
            return [walk(item, at) for item in node]
        if not isinstance(node, dict):
            return node
        if node.get('kind') == 'ref':
            path = node['path'][1:] if node['path'][0] in ('algorithm', 'geometry') else node['path']
            if len(path) == 3 and path[1] == 'sizes' and path[0] in held:
                if path[2] not in held[path[0]]:
                    fail(f'{path[0]} has no size called {path[2]}. Its sizes are {", ".join(held[path[0]])}', at)
                return walk(deepcopy(held[path[0]][path[2]]), at)
            return node
        return {key: walk(value, node.get('span', [at])[0] if isinstance(node.get('span'), (list, tuple)) else at) for key, value in node.items()}
    for number, row in enumerate(result['body']):
        result['body'][number] = walk(row, (row.get('span') or [0])[0])


def source_of(node, write):
    return f'{node["arguments"][0]["value"]} = {write(node["arguments"][1])}'


def kind_of(kind, name):
    """Size, when a value of this type can be one."""
    if kind not in KINDS:
        raise ValueError(f'The size {name} is {"a plain number: give it a unit, as in 80 mm or 30 deg" if kind in ("Real", "Ratio") else "not a length, an angle, a whole number or words"}')
    return 'Size'
