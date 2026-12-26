"""Mates as one line of MT (gap audit AS-164, GAP-085, GAP-086; option 1A of docs/proposals/CHOICES_2026-12-13.md).

    fix   bracket.back on wall.front;
    hinge door.pin in frame.barrel turn 30 deg from 0 deg to 110 deg;
    slide drawer.side on rail.face along rail.rail.edge(top, front) by 120 mm;
    mate  shaft.collar.bottom on bush.top;      by 5 mm  in  flush with  tangent to  parallel to  square to  at 30 deg to

A face is <part>.<step>.<side>: the step of the part's own file that made it and the way it faces there (top, bottom, front, back, left, right,
round, wall); the step or the side may be left out when one face is meant all the same. A joint origin of the part is <part>.<origin>. `near
(x, y, z)` after a face picks the place on it, and the one of several, in the part's own coordinates. `flipped` turns the part over, `as name`
names the line.

The parser (mt_descriptor) makes a line the same row a `module` statement makes: the class of the long form, its inputs, and where each value is
written. `texts` gives those inputs as the long form writes them. After the lines, `<part>.solid` means the part where the lines put it: `wire`
joins them up for the build (kg2_methods), so the parsed rows still say what the file says."""
from __future__ import annotations

import re

WORDS = ('fix', 'hinge', 'slide', 'mate')
SIDES = ('top', 'bottom', 'front', 'back', 'left', 'right', 'round', 'wall', 'side', 'curved')
JOINTS = 'Geometry.Joints.'
CLASSES = {'fix': JOINTS + 'RigidJoint', 'hinge': JOINTS + 'RevoluteJoint', 'slide': JOINTS + 'SliderJoint', 'mate': JOINTS + 'Constrain'}
KINDS = {'on': 'coincident', 'in': 'concentric', 'flush with': 'flush', 'tangent to': 'tangent', 'parallel to': 'parallel', 'square to': 'perpendicular'}
LISTS = ('parts', 'solids')
AXES = {'x': (1, 0, 0), 'y': (0, 1, 0), 'z': (0, 0, 1)}
OUTPUT = re.compile(r'\boutput\s+(List\s*<\s*Solid\s*>|Solid)\s+\w+\s+source\s+(?:steps|algorithm)\s*\.\s*(\w+)\s*\.\s*(\w+)\s*;')
PLANE = re.compile(r'^Geometry\.Planes\.')
LINE = re.compile(r'^Geometry\.(?:Curves|Lines)\.\w*Line\w*$')


# ---------------------------------------------------------------- reading a line
def starts(parser, word) -> bool:
    """Whether the statement that begins with `word` is a mate line: `mate.solid = ...;` is a binding of a module called mate."""
    return word in WORDS and getattr(parser, 'in_algorithm', False) and parser.peek() not in {'.', '=', '(', ';', None}


def _end(parser):
    token = parser.tokens[parser.index - 1]
    return token[2] + len(token[1])


def _value(parser):
    begin = parser.next_offset()
    return parser.expression(), [begin, _end(parser)]


def _face(parser, what):
    """`shaft.collar.top`, with `near (1 mm, 2 mm, 3 mm)` when that follows."""
    begin = parser.next_offset()
    names, line = [parser.name()], None
    while parser.peek() == '.':
        parser.take('.')
        names.append(parser.name())
        if names[-1] == 'edge' and parser.peek() == '(':
            parser.take('(')
            first = parser.name()
            parser.take(',')
            line = (first, parser.name())
            parser.take(')')
    face = {'part': names[0], 'path': names[1:], 'span': [begin, _end(parser)], 'near': None, 'near_span': None}
    if line:
        face['path'][-1] = f'edge({line[0]}, {line[1]})'
    if parser.peek() == 'near':
        parser.take('near')
        start = parser.next_offset()
        parser.take('(')
        near = [_value(parser)]
        for _ in range(2):
            parser.take(',')
            near.append(_value(parser))
        parser.take(')')
        face.update(near=near, near_span=[start, _end(parser)])
    if len(names) == 1 and not (what == 'along' and names[0] in AXES) and what != 'target':
        parser.fail(f"{names[0]} is a whole part: name the face of it, for example {names[0]}.top, or the step that made the face", begin)
    return face


def read(parser, word, start, line) -> dict:
    """The row of the line that begins with `word` (already taken), up to its `;`."""
    if getattr(parser, 'loop_depth', 0):
        parser.fail('A mate line stands by itself in the algorithm, not inside a loop or an if: use the mate modules there', start)
    said = {'word': word, 'a': _face(parser, 'part'), 'values': {}, 'flipped': False, 'along': None}
    if word == 'mate':
        how = parser.peek()
        if how in ('on', 'in'):
            parser.take()
        elif how == 'flush':
            parser.take(); parser.take('with'); how = 'flush with'
        elif how in ('tangent', 'parallel', 'square'):
            parser.take(); parser.take('to'); how += ' to'
        elif how == 'at':
            parser.take()
            said['values']['at'] = _value(parser)
            parser.take('to'); how = 'at'
        else:
            parser.fail(f"After the face say how the two meet: on, in, flush with, tangent to, parallel to, square to, or at 30 deg to; found '{how}'")
    else:
        how = parser.peek()
        if how not in ('on', 'in'):
            parser.fail(f"After the face write on or in and the face of the other part; found '{how}'")
        parser.take()
    said['how'] = how
    said['b'] = _face(parser, 'target')
    allowed = {'fix': ('turn', 'by'), 'hinge': ('turn', 'from', 'to'), 'slide': ('along', 'by', 'from', 'to'), 'mate': ('by',) if how == 'on' else ()}[word]
    name = None
    while parser.peek() != ';':
        token = parser.take()
        part = token[1]
        if part == 'flipped':
            said['flipped'] = True
        elif part == 'as':
            name = parser.name()
        elif part in ('turn', 'by', 'from', 'to', 'along'):
            if part not in allowed:
                parser.fail(f"'{part}' does not go with {word}{' ... ' + how if word == 'mate' else ''}" + (f": it takes {', '.join(allowed)}" if allowed else ''), token[2])
            if part in said['values'] or part == 'along' and said['along']:
                parser.fail(f"'{part}' is written twice in this line", token[2])
            if part == 'along':
                said['along'] = _face(parser, 'along')
            else:
                said['values'][part] = _value(parser)
        else:
            parser.fail(f"'{part}' is not a word of a {word} line: " + ', '.join([*allowed, 'flipped', 'as']) + ' may follow the second face', token[2])
    parser.take(';')
    return {'kind': 'module', 'class': CLASSES[word], 'id': name or '', 'bindings': {}, 'binding_spans': {}, 'source_section': 'algorithm',
            'mate_line': said, 'line': line, 'span': [start, _end(parser)]}


# ---------------------------------------------------------------- what a line means
def _number(value):
    return {'kind': 'number', 'value': float(value)}


def _text(value):
    return {'kind': 'string', 'value': value}


def _ref(*path):
    return {'kind': 'ref', 'path': list(path)}


def _point(face, name, how='', free=False, line=''):
    """The expression of a face: Face("collar.top"), with where on it. The last text is for the kernel
    (named_faces._sent): the word on or in that the faces must fit, the part, whether a joint's value was left out, and the line's name."""
    items = [_text(name)]
    if face['near']:
        items += [value for value, _ in face['near']]
    items.append(_text(f"{how}:{face['part']}:{'free' if free else ''}:{line}"))
    return {'kind': 'call', 'name': 'Face', 'arguments': items}


def _point_text(source, face, name):
    near = ''.join(', ' + source[slice(*span)] for _, span in face['near'] or [])
    return f'Face("{name}"{near})'


def _port(face, ports):
    """(the part's output that is its body, whether that is a list, the face's name on it)."""
    known, path = ports.get(face['part'], {}), face['path']
    if path and (path[0] in known or path[0] in LISTS or path[0] == 'solid'):
        return path[0], known.get(path[0], path[0] in LISTS), '.'.join(path[1:])
    if 'solid' in known or not known:
        return 'solid', known.get('solid', False), '.'.join(path)
    port = next(iter(known))
    return port, known[port], '.'.join(path)


def ports_of(source, classes: dict) -> dict:
    """{part: {its output that is a body: whether it is a list}}, as the file's outputs read them; a Component no output reads gives `parts`."""
    ports: dict = {}
    for kind, part, port in OUTPUT.findall(source):
        ports.setdefault(part, {})[port] = kind != 'Solid'
    for part, cls in classes.items():
        if cls == 'Geometry.Assembly.Component':
            ports.setdefault(part, {'parts': True})
    read = set(ports)      # a part held by a joint step: the file's output reads the joint, so what the joint reads of the part is its body
    for part, port in HELD.findall(source):
        if part not in read and not str(classes.get(part, 'Geometry.')).startswith('Geometry.'):
            ports.setdefault(part, {})[port] = False
    return ports


HELD = re.compile(r'\b\w+\.(?:solid|parent|parentRest)\s*=\s*(\w+)\.(\w+)\s*;')
SUPPRESSED = re.compile(r'/\*@suppressed (\w+) ')      # a suppressed mate keeps its name, so the others of its part keep theirs


def settle(result, source, fail):
    """Give every mate line of a parsed file its name and its inputs. `ports`: what the file's outputs read of each part."""
    rows = [row for row in result['body'] if row.get('mate_line')]
    if not rows:
        return
    classes = {row['id']: row['class'] for row in result['body'] if row['kind'] == 'module' and not row.get('mate_line')}
    ports = ports_of(source, classes)
    taken = {row['id'] for row in result['body'] if row.get('id')} | set(SUPPRESSED.findall(source))
    for row in rows:
        said = row['mate_line']
        if not row['id']:
            base, number = f"{said['a']['part']}_{said['word']}", 1
            while (name := base + (str(number) if number > 1 else '')) in taken:
                number += 1
            row['id'] = name
            taken.add(name)
        else:
            said['named'] = True
        _inputs(row, said, classes, ports, source, lambda text, at=row['span'][0]: fail(text, at))


def _inputs(row, said, classes, ports, source, fail):
    word, how, a, b, values = said['word'], said['how'], said['a'], said['b'], said['values']
    bindings, texts, spans = row['bindings'], {}, row['binding_spans']

    def give(port, expression, text, span=None):
        bindings[port], texts[port] = expression, text
        if span:
            spans[port] = span

    def value(port, word_):
        if word_ in values:
            expression, span = values[word_]
            give(port, expression, source[slice(*span)], span)

    for face in (a, b):
        if face['part'] not in classes:
            import difflib
            near = difflib.get_close_matches(face['part'], sorted(classes), 1)
            fail(f"There is no part called {face['part']}" + (f". Did you mean {near[0]}?" if near else ''))
    port, many, name = _port(a, ports)
    said['part'] = [a['part'], port, many]
    if many:
        give('solids', _ref(a['part'], port), f"{a['part']}.{port}")
    if not many or word == 'mate':
        one = _ref(a['part'], port)
        give('solid', {'kind': 'index', 'object': one, 'index': _number(0)} if many else one, f"{a['part']}.{port}" + ('[0]' if many else ''))
    free = word == 'hinge' and 'turn' not in values or word == 'slide' and 'by' not in values
    give('fromPoint', _point(a, name, how if word != 'mate' else '', free, row['id']), _point_text(source, a, name))
    if word != 'mate':
        give('fromEntity', _text('face'), '"face"')
    target = classes[b['part']]
    onto = 'toPlane' if PLANE.match(target) else 'toLine' if LINE.match(target) else None
    if onto:
        if word != 'mate':
            fail(f"{b['part']} is {'a plane' if onto == 'toPlane' else 'a line'} of the assembly, not a part: write mate {a['part']}... on {b['part']}")
        port = b['path'][0] if b['path'] else ('plane' if onto == 'toPlane' else 'line')
        give(onto, _ref(b['part'], port), f"{b['part']}.{port}")
        said['parent'] = None
    else:
        if not b['path']:
            fail(f"{b['part']} is a whole part: name the face of it, for example {b['part']}.top, or the step that made the face")
        port, many, name = _port(b, ports)
        said['parent'] = [b['part'], port, many]
        parent = _ref(b['part'], port)
        give('parent', {'kind': 'index', 'object': parent, 'index': _number(0)} if many else parent, f"{b['part']}.{port}" + ('[0]' if many else ''))
        if many:      # a part of several bodies: the kernel takes the one the named face is on (named_faces.bodies_meant)
            give('parents', parent, f"{b['part']}.{port}")
        give('toPoint', _point(b, name), _point_text(source, b, name))
        if word != 'mate':
            give('toEntity', _text('face'), '"face"')
        if a['part'] == b['part']:
            fail(f"Both faces are on {a['part']}: a mate joins two parts")
    if word == 'mate':
        kind = 'angle' if how == 'at' else 'distance' if 'by' in values else KINDS[how]
        if kind != 'coincident':
            give('kind', _text(kind), f'"{kind}"')
        value('angle', 'at')
        value('distance', 'by')
    if word == 'fix':
        value('angle', 'turn'); value('offset', 'by')
    if word == 'hinge':
        value('angle', 'turn'); value('angleMin', 'from'); value('angleMax', 'to')
    if word == 'slide':
        value('offset', 'by'); value('offsetMin', 'from'); value('offsetMax', 'to')
        along = said['along']
        if along and not along['path']:
            way = AXES[along['part']]
            give('along', {'kind': 'call', 'name': 'Pick', 'arguments': [*map(_number, (0, 0, 0)), *map(_number, way)]}, f"Pick(0, 0, 0, {way[0]}, {way[1]}, {way[2]})")
        elif along:
            if onto or along['part'] != b['part']:
                fail(f"along names an edge, a face or an axis of {b['part']}, the part it slides on, or x, y or z")
            given = _port(along, ports)[2]
            give('along', _point(along, given), _point_text(source, along, given))
    # on puts two faces against each other: a joint lines up their ways, so the parent's is turned round; in lines up two axes as they are drawn
    if said['flipped'] != (word != 'mate' and how == 'on'):
        give('flip', {'kind': 'boolean', 'value': True}, 'true')
    row['binding_texts'] = texts


# ---------------------------------------------------------------- the part is where its lines put it (the build)
def _walk(node, change):
    if isinstance(node, list):
        for item in node:
            _walk(item, change)
    elif isinstance(node, dict):
        if node.get('kind') == 'ref':
            change(node)
            return
        for key, item in node.items():
            if key not in ('mate_line', 'weld_line', 'binding_texts'):
                _walk(item, change)


def wire(program, signature):
    """The rows of a file with mate lines, joined for the build: the lines of one part follow each other (the second moves what the first gives),
    and everything else that reads the part, the file's outputs too, reads what the last one gives. The parts of a ring are then closed
    together (_close). `program` and the signature's outputs are changed in place."""
    lines = [row for row in program if row.get('mate_line')]
    if not lines:
        return
    chain = {}
    for row in lines:
        chain.setdefault(row['mate_line']['part'][0], []).append(row)
    body = {part: rows[0]['mate_line']['part'][1] for part, rows in chain.items()}
    many = {part: rows[0]['mate_line']['part'][2] for part, rows in chain.items()}
    ahead = {id(row): (rows[at - 1]['id'] if at else None) for rows in chain.values() for at, row in enumerate(rows)}
    place = {id(row): at for at, row in enumerate(lines)}
    last = {part: rows[-1]['id'] for part, rows in chain.items()}
    rings = _rings(lines, chain)
    closed = {part: number for number, ring in enumerate(rings) for part in ring}
    taken = {row['id'] for row in program if row.get('id')}

    def free(name):
        number = 1
        while (made := name + (str(number) if number > 1 else '')) in taken:
            number += 1
        taken.add(made)
        return made
    final = {part: free(part + '_placed') if part in closed else name for part, name in last.items()}

    def reads(node, name, listed):
        scope = [node['path'][0]] if node['path'][0] == 'algorithm' else []
        node['path'] = [*scope, name, 'solids' if listed else 'solid', *node['path'][len(scope) + 2:]]

    def placed(node, names):
        at = 1 if node['path'][0] == 'algorithm' else 0
        part = node['path'][at] if len(node['path']) > at else None
        if part in names and len(node['path']) > at + 1 and node['path'][at + 1] == body[part] and names[part]:
            reads(node, names[part], many[part])

    def so_far(row):
        """Where the parts of this line's own ring are when it is done: their lines above it."""
        ring = rings[closed[row['mate_line']['part'][0]]]
        above = {part: [other['id'] for other in chain[part] if place[id(other)] < place[id(row)]] for part in ring}
        return {part: (above[part] or [None])[-1] for part in ring}

    for part, rows in chain.items():      # only where the part ends up is measured for an overlap: between two lines it is on its way
        for row in rows if part in closed else rows[:-1]:
            row['bindings']['fromPoint']['arguments'][-1]['value'] += ':more'
    for row in program:
        if row.get('mate_line'):
            part = row['mate_line']['part'][0]
            names = {**final, **so_far(row)} if part in closed else final
            for port, value in row['bindings'].items():
                if port in ('solid', 'solids'):
                    if ahead[id(row)]:
                        _walk(value, lambda node: reads(node, ahead[id(row)], many[part]))
                else:
                    _walk(value, lambda node: placed(node, names))
        else:
            _walk({key: item for key, item in row.items() if key != 'target'}, lambda node: placed(node, final))
    for port in (signature or {}).get('outputs') or []:
        part = port.get('source_namespace') == 'algorithm' and port.get('source')
        if part:
            names = port['source'].split('.')
            if names[0] in final and len(names) > 1 and names[1] == body[names[0]]:
                port['source'] = '.'.join([final[names[0]], 'solids' if many[names[0]] else 'solid', *names[2:]])
    for ring in rings:
        program.extend(_close(ring, chain, last, final, many, free))


def _rings(lines, chain):
    """The parts that hang on each other in a ring, so that no order of their lines can place them one by one: [[part, ...]], the part the first
    line of the ring is written onto first. Parts fixed to each other count as one; two parts joined by several lines are no ring, unless each
    is written onto the other."""
    joined = {}

    def whole(part):
        while joined.get(part, part) != part:
            part = joined[part]
        return part
    links = [(row, row['mate_line']['part'][0], row['mate_line']['parent'][0]) for row in lines if row['mate_line'].get('parent')]
    for row, part, parent in links:
        if row['mate_line']['word'] == 'fix':
            joined[whole(part)] = whole(parent)
    pairs = {frozenset((whole(a), whole(b))) for _, a, b in links if whole(a) != whole(b)}

    def reach(start, pairs_, way=None):
        seen, queue = {start}, [start]
        while queue:
            here = queue.pop()
            for pair in pairs_:
                if here in pair:
                    other = next(iter(pair - {here}))
                    if other not in seen:
                        seen.add(other); queue.append(other)
        return seen
    round_ = [pair for pair in pairs if max(pair) in reach(min(pair), [other for other in pairs if other != pair])]
    groups = []
    for pair in round_:
        if not any(pair <= group for group in groups):
            groups.append(reach(min(pair), round_))
    onto = {}
    for _, part, parent in links:
        onto.setdefault(part, set()).add(parent)

    def leads(start):
        seen, queue = set(), [start]
        while queue:
            for other in onto.get(queue.pop(), ()):
                if other not in seen:
                    seen.add(other); queue.append(other)
        return seen
    out = []
    for group in groups:
        out.append({part for part in chain if whole(part) in group})
    for part in chain:      # a written onto b and b onto a
        turn = {other for other in leads(part) if part in leads(other)}
        if turn:
            out.append(turn | {part})
    merged = []
    for ring in out:
        for other in [other for other in merged if other & ring]:
            merged.remove(other)
            ring = ring | other
        merged.append(ring)
    done = []
    for ring in merged:
        order = [name for _, part, parent in links if part in ring for name in (parent, part) if name in ring]
        done.append(list(dict.fromkeys(order)) or sorted(ring))
    return [ring for ring in done if len(ring) > 1]


def ring_lines(body):
    """The names of the mate lines that close a ring, in the rows of a parsed file."""
    lines, chain = [row for row in body if row.get('mate_line')], {}
    for row in lines:
        chain.setdefault(row['mate_line']['part'][0], []).append(row)
    rings = _rings(lines, chain) if lines else []
    return {row['id']: ring for ring in rings for row in lines if row['mate_line']['part'][0] in ring and (row['mate_line'].get('parent') or [None])[0] in ring}


def _close(ring, chain, last, final, many, free):
    """The steps that close a ring, after its lines: one solve of all its parts, then each part taken where the solve put it."""
    first = chain[ring[0]][0]
    name = free('ring_of_' + '_'.join(ring[:2]))

    def step(identifier, bindings):
        return {'kind': 'module', 'class': JOINTS + 'MateSet', 'id': identifier, 'bindings': {**bindings, 'fromPoints': {'kind': 'list', 'items': []}, 'toPoints': {'kind': 'list', 'items': []}},
                'binding_spans': {}, 'source_section': 'algorithm', 'scope': 'algorithm', 'line': first['line'], 'span': first['span'], 'made_for': 'mate lines',
                **{key: first[key] for key in ('binding_section_span', 'declarative_group') if key in first}}
    rows = [step(name, {'ground': _ref('algorithm', last[ring[0]], 'solid'), 'kinds': {'kind': 'list', 'items': [_text('lines'), *map(_text, ring)]},
                        'parts': {'kind': 'list', 'items': [_ref('algorithm', last[part], 'solid') for part in ring]}})]
    for index, part in enumerate(ring):
        one = _ref('algorithm', last[part], 'solid')
        rows.append(step(final[part], {'ground': {'kind': 'index', 'object': _ref('algorithm', name, 'solids'), 'index': _number(index)}, 'kinds': {'kind': 'list', 'items': [_text('follow')]},
                                       'parts': _ref('algorithm', last[part], 'solids') if many[part] else {'kind': 'list', 'items': [one]}}))
    return rows
