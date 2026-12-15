"""The points, lines and driven sizes of a sketch read by their names in another step (gap audit SK-127, SK-128):

    pin.corner = layout.points.pivot;        rod.line = layout.lines.top;        pin.height = layout.sizes.reach;

A number in a list (layout.points[2]) moves on to another point when one is drawn before it; a name does not. Each is read as a call of FROM_SKETCH
with the sketch's plane, which carries what was drawn (kernel/sketch_datums.drawn), so everything that walks an expression sees the sketch it needs.

A 3D sketch gives its driven sizes the same way (route.sizes.gap), with its path.

A part can give out a sketch of its own the same way: `output Plane layout source steps.sk.plane;` in its file, and `frame.layout.points.pivot` in the
assembly that holds it (a skeleton, gap audit SK-138).
"""
from __future__ import annotations

import re

FROM_SKETCH = 'fromSketch'
KINDS = {'points': 'Point', 'lines': 'Line', 'sizes': 'Length', 'angles': 'Angle'}
ANGLES = ('angle', 'corner', 'anglepts', 'arcangle', 'doubleangle')
DRIVEN = re.compile(r'^\s*ref\s+(\w+)\b.*\sname:([A-Za-z_]\w*)(?=\s|$)')


def driven_names(entities):
    """{name: 'sizes' | 'angles'} of the driven sizes with a name, from the written statements."""
    out = {}
    for item in (entities or {}).get('items') or [] if isinstance(entities, dict) and entities.get('kind') == 'list' else []:
        found = DRIVEN.match(str(item.get('value'))) if item.get('kind') == 'string' else None
        if found:
            out[found[2]] = 'angles' if found[1] in ANGLES else 'sizes'
    return out


def settle(result):
    """`layout.points.pivot` in a step becomes the call that reads it. `layout.sizes.width` stays when it is one of the sizes that drive the sketch."""
    entities = {row['id']: (row.get('bindings') or {}).get('entities') for row in result['body'] if row.get('kind') == 'module' and row.get('class', '').split('.')[-1] in ('Sketch', 'Sketch3D')}
    space = {row['id'] for row in result['body'] if row.get('kind') == 'module' and row.get('class', '').split('.')[-1] == 'Sketch3D'}
    parts = {row['id'] for row in result['body'] if row.get('kind') == 'module' and not row.get('class', '').startswith('Geometry.')} - entities.keys()
    if not entities and not parts:
        return
    for row in result['body']:
        if row.get('kind') == 'binding' and len(row['target']) == 2 and row['target'][0] in entities and row['target'][1] == 'entities':
            entities[row['target'][0]] = row['expression']
    driven = {name: driven_names(value) for name, value in entities.items()}

    def walk(node):
        if isinstance(node, list):
            return [walk(item) for item in node]
        if not isinstance(node, dict):
            return node
        if node.get('kind') == 'ref':
            at = 1 if node['path'][0] in ('algorithm', 'geometry') and len(node['path']) > 1 else 0
            path, plane = node['path'][at:], 'plane'
            if len(path) >= 4 and path[0] in parts and path[2] in ('points', 'lines'):
                plane, own, path = path[1], f'{path[0]}.{path[1]}', path[1:]
            elif len(path) < 3 or path[0] not in entities or path[1] not in (('sizes',) if path[0] in space else ('points', 'lines', 'sizes')):
                return node
            else:
                own, plane = path[0], 'path' if path[0] in space else 'plane'
            which = path[1] if path[1] != 'sizes' else driven[path[0]].get(path[2], 'sizes' if path[0] in space else None)      # an unknown one of a 3D sketch is said by read()
            if which is None:
                return node
            rest = {key: value for key, value in node.items() if key not in ('kind', 'path')}
            made = {**rest, 'kind': 'call', 'name': FROM_SKETCH, 'arguments': [{**rest, 'kind': 'ref', 'path': [*node['path'][:at + 1], plane]},
                                                                              *({'kind': 'string', 'value': text} for text in (which, path[2], own))]}
            for field in path[3:]:
                made = {**rest, 'kind': 'field', 'object': made, 'field': field}
            return made
        return {key: walk(value) for key, value in node.items()}
    for number, row in enumerate(result['body']):
        result['body'][number] = walk(row)


def source_of(node):
    which, name, sketch = (item['value'] for item in node['arguments'][1:4])
    return f'{sketch}.{"sizes" if which == "angles" else which}.{name}'


def kind_of(node):
    return KINDS[node['arguments'][1]['value']]


def read(plane, which, name, sketch):
    """(the type, the plain value) a sketch gives under a name; ValueError with the names there are."""
    plane = plane if isinstance(plane, dict) else {}
    if which in ('sizes', 'angles'):
        row = (plane.get('sizes') or {}).get(name)
        if row is None:
            raise ValueError(f'{sketch} has no driven size called {name}. {_there_are("driven sizes", plane.get("sizes") or {})}')
        return KINDS[which], row['angle' if which == 'angles' else 'length']
    drawn = plane.get('drawn') or {}
    if drawn.get('many'):
        raise ValueError(f'{sketch} has {drawn["many"]} edges: too many to read by name. Read {which} by number, or use a smaller sketch')
    points, edges = {key: at for key, at in (drawn.get("points") or {}).items() if not key.startswith("_")}, drawn.get("edges") or {}
    if which == 'points':
        if name not in points:
            raise ValueError(f'{sketch} has no point called {name}. {_there_are("points", points)}')
        return 'Point', {'coordinates': points[name]}
    lines = {key: row for key, row in edges.items() if row['kind'] == 'line'}
    if name not in lines:
        kind = edges[name]['kind'] if name in edges else None
        raise ValueError(f'{name} of {sketch} is {"an" if kind == "arc" else "a"} {kind}, not a line' if kind else f'{sketch} has no line called {name}. {_there_are("lines", lines)}')
    a, b = (points[key] for key in lines[name]['ends'])
    return 'Line', {'startPoint': {'coordinates': a}, 'endPoint': {'coordinates': b}}


def _there_are(what, names):
    names = list(names)
    return f'Its {what} are {", ".join(names[:12])}{" and more" if len(names) > 12 else ""}' if names else f'It has no {what}'
