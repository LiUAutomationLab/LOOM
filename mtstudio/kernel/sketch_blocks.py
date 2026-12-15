"""Sketch blocks (audit SK-114, SK-115, SK-139): a group of shapes with a name, used many times and changed in one place.

    block link = point b 40mm 0mm; line bar O b; circle pin O 3mm     the definition: ordinary statements, with O as its base point
    insert k1 link 10mm 20mm [turn 30] [scale 2] [fixed]              one copy: its O lands at 10, 20
    derived d 0 0mm 0mm [turn 30] [scale 2] [fixed]                   the same for a whole sketch: entry 0 of the sketches list (its plane output)

A copy's shapes are k1.bar, k1.pin and k1.b, and its base point k1.O: rules and sizes name them like any other. The block is solved on its
own first, so all its sizes and rules hold inside it, and each copy is then one rigid piece: the solver moves it and turns it, and never bends it.
Where a copy is typed is where the solver starts, as for a point; `fixed` holds it there. Copies joined at points are a flat mechanism.

How a copy stays rigid: two of its points far apart, A and B, carry it. |AB| keeps its length, and every other point sits at a fixed place in the
frame of A and B, which is two equations with constant factors. That leaves three freedoms, and no angle that could run over a full turn.
A copy written out as plain statements again (explode) and a sketch read as a block (derived) are in sketch_block_tools.
"""
from __future__ import annotations

import math
import re

RECORD = '=insert'       # what an `insert` writes for parse() besides its shapes (not a statement of the language)
_LINKS = ('project', 'silhouette', 'intersect', 'include', 'face', 'spun', 'sketch', 'curve', 'pierce', 'datum', 'spot', 'derived')
NOT_INSIDE = {'block': 'a block is written beside the others, not in one', 'region': 'choose the region in the sketch that uses the block',
              'canvas': 'a picture belongs to the sketch', **{word: 'it reads another part of the model, and a block cannot' for word in _LINKS}}
_PIECE = re.compile(r'"(?:[^"\\]|\\.)*"|;|[^;"]+|"')
NEAR = 1e-9


def is_block(text) -> bool:
    return str(text).split(None, 1)[:1] == ['block']


def tokens(text):
    """The words of a block statement: each `;` outside quotes is a word of its own."""
    from mtstudio.kernel.sketch_more import split
    return [word for piece in _PIECE.findall(str(text)) for word in ([';'] if piece == ';' else split(piece))]


def inside(words):
    """The statements of a block, as lists of words, from the block's own words."""
    out = [[]]
    for word in words[3:]:
        if word == ';':
            out.append([])
        else:
            out[-1].append(word)
    return [row for row in out if row]


def statements(text):
    """The statements inside a block's text."""
    return [' '.join(row) for row in inside(tokens(text))]


def _short(text, most=90):
    text = str(text)
    return text if len(text) <= most else text[:most] + ' ...'


def definitions(entities):
    """{name: [statement, ...]} of the sketch's blocks. A name used twice, or a block of nothing, is refused."""
    from mtstudio.kernel.sketch import SketchError
    out = {}
    for number, text in enumerate(entities, 1):
        if not is_block(text):
            continue
        words = tokens(text)
        if len(words) < 4 or words[2] != '=':
            raise SketchError(f'Sketch statement {number} ("{_short(text)}"): write block NAME = statement; statement; ... with O as its base point, e.g. '
                              'block link = point b 40mm 0mm; line bar O b')
        name = words[1]
        if name in out:
            raise SketchError(f'Two blocks are called {name}. Give each its own name')
        out[name] = [' '.join(row) for row in inside(words)]
        for row in out[name]:
            head = row.split()[0]
            if head in NOT_INSIDE:
                raise SketchError(f'Block {name}: "{_short(row)}" cannot stand in a block: {NOT_INSIDE[head]}')
    return out


def uses(rows):
    """The blocks the statements insert."""
    return [words[2] for row in rows if len(words := str(row).split()) > 2 and words[0] == 'insert']


def needed(name, blocks, where='', trail=()):
    """The names of the blocks `name` is made of, itself last. A block that is not there, or is inside itself, is refused by name."""
    from mtstudio.kernel.sketch import SketchError
    if name not in blocks:
        there = f'The blocks here are {", ".join(sorted(blocks))}' if blocks else 'This sketch has no blocks: write block NAME = statement; statement; ...'
        raise SketchError(f'{where or "Block " + (trail[-1] if trail else name)}: there is no block called {name}. {there}')
    if name in trail:
        raise SketchError(f'Block {name} is inside itself: {" > ".join([*trail[trail.index(name):], name])}. Take one of these copies out')
    out = []
    for other in uses(blocks[name]):
        out += [one for one in needed(other, blocks, '', (*trail, name)) if one not in out]
    return [*out, name]


_MADE = {}


def geometry(name, blocks, dimensions, angles, where=''):
    """The block solved on its own: {'points': {name: (u, v)}, 'rows': its plain shapes, 'radii', 'statements', 'aliases'}. The last ones are
    remembered: every copy, and every step of a drag, asks for the same."""
    from mtstudio.kernel import sketch as kernel
    parts = needed(name, blocks, where)
    entities = [f'block {one} = ' + ' ; '.join(blocks[one]) for one in parts[:-1]] + blocks[name]
    key = repr((name, entities, list(dimensions or []), list(angles or [])))
    if key not in _MADE:
        try:
            sketch = kernel.parse(entities, dimensions, angles)
            solved = kernel.solve(sketch, dimensions or [], angles=angles or ())
            if not solved['solved']:
                raise kernel.SketchError('its sizes and rules cannot all be met' + kernel._unmet(sketch, solved, dimensions or [], angles))
            drawn, points = kernel._finish(sketch, solved, dimensions)
        except kernel.SketchError as failure:
            said = re.sub(r'^Sketch statement \d+ \((".*?")\): ', r'\1: ', str(failure))
            raise kernel.SketchError(said if said.startswith('Block ') else f'Block {name}: {said}') from None
        made = plain(drawn, points, solved['radii'])
        if not made['rows'] and len(made['points']) < 2:
            raise kernel.SketchError(f'Block {name} draws nothing')
        made['statements'], made['aliases'] = sketch['statements'], sketch.get('aliases', {})
        while len(_MADE) >= 32:
            _MADE.pop(next(iter(_MADE)), None)
        _MADE[key] = made
    return _MADE[key]


def plain(drawn, points, radii):
    """What a solved sketch draws, as points and plain edges that keep their shape when they are turned: lines, arcs and circles as they are; an
    ellipse as its four quarters, splines and letters as the exact curves they stand for (a direction in degrees would not turn with the copy)."""
    spots = {name: (float(p[0]), float(p[1])) for name, p in points.items() if not name.startswith('__')}
    spots.update({name: spots[root] for name, root in drawn.get('aliases', {}).items() if root in spots})
    rows, helps, endless, rays = [], [], [], []

    def add(label, at):
        spots[label] = (float(at[0]), float(at[1]))
        return label
    for name, edge in drawn['edges'].items():
        if edge.get('builtin'):
            continue
        kind, made = edge['kind'], [name]
        if kind in ('line', 'axis'):
            rows.append([kind, name, *edge['points'][:2]])
        elif kind == 'arc':
            rows.append(['arc', name, edge['center'], *edge['points'][:2], *(['cw'] if edge.get('cw') else [])])
        elif kind == 'circle':
            rows.append(['circle', name, edge['center'], radii[name]])
        elif kind == 'conic':
            rows.append(['conic', name, *edge['points'], repr(edge['rho_value'])])
        elif kind == 'ellipse':
            (cu, cv), (a, b, turn) = points[edge['center']], edge['shape']
            at = lambda x, y: (cu + a * x * math.cos(turn) - b * y * math.sin(turn), cv + a * x * math.sin(turn) + b * y * math.cos(turn))
            ends = [add(f'{name}.{word}', at(x, y)) for word, x, y in (('right', 1, 0), ('top', 0, 1), ('left', -1, 0), ('bottom', 0, -1))]
            made = []
            for i, (x, y) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1)), 1):
                made.append(f'{name}.{i}')
                rows.append(['conic', made[-1], ends[i - 1], add(f'{name}.{i}.q', at(x, y)), ends[i % 4], repr(math.sqrt(2) - 1)])      # a quarter ellipse, exactly
        else:
            made, more = _curves(name, edge, points, radii, spots, add)
            rows += more
        for label in made:
            if edge.get('infinite'):
                (rays if edge.get('ray') else endless).append(label)
            elif edge.get('construction') and kind != 'axis':
                helps.append(label)
    rows += [[word, *names] for word, names in (('construction', helps), ('infinite', endless), ('oneway', rays)) if names]
    return {'points': spots, 'rows': rows, 'radii': dict(radii)}


def _curves(name, edge, points, radii, spots, add):
    """(names, rows) of a spline, a control-point curve or the outline of a letter, as exact pieces joined end to end."""
    from mtstudio.kernel.sketch import _exact_edge, _spline_curve
    from mtstudio.kernel.sketch_more import bspline_segment
    from mtstudio.kernel.sketch_variants import _circumcentre
    if edge['kind'] == 'spline':
        curve = _spline_curve([(*points[end], 0.0) for end in edge['points']], edge['closed'], edge.get('handles'), edge.get('pulls'), edge.get('bends'))
        if curve.IsPeriodic():
            curve.SetNotPeriodic()
            curve.Segment(curve.FirstParameter(), curve.LastParameter())      # its ends clamped, as the bspline statement has them
        poles = [[curve.Pole(i).X(), curve.Pole(i).Y()] for i in range(1, curve.NbPoles() + 1)]
        pieces = [bspline_segment(poles, [1.0] * len(poles), [curve.Knot(i) for i in range(1, curve.NbKnots() + 1)],
                                  [curve.Multiplicity(i) for i in range(1, curve.NbKnots() + 1)], curve.Degree())]
    else:
        pieces = _exact_edge(edge, False, points, radii, lambda p: [p[0], p[1]])
    made = [name] if len(pieces) == 1 else [f'{name}.{i}' for i in range(1, len(pieces) + 1)]
    ends, rows, first, before = edge['points'] if edge['kind'] != 'outline' else None, [], None, None
    for i, (label, piece) in enumerate(zip(made, pieces)):
        a, b = (piece['poles'][0], piece['poles'][-1]) if piece['kind'] == 'bspline' else (piece['a'], piece['b'])
        start = ends[0] if ends else before or add(f'{label}.a', a)
        first = first or start
        stop = ends[-1] if ends else first if i and i == len(pieces) - 1 and math.dist(b, spots[first]) < 1e-7 else add(f'{label}.b', b)
        before = stop
        if piece['kind'] == 'line':
            rows.append(['line', label, start, stop])
        elif piece['kind'] == 'arc':
            m = piece['m']
            left = (m[0] - a[0]) * (b[1] - m[1]) - (m[1] - a[1]) * (b[0] - m[0]) > 0
            rows.append(['arc', label, add(f'{label}.c', _circumcentre(a, m, b, name)), start, stop, *([] if left else ['cw'])])
        else:
            rows += spline_rows(label, piece, start, stop, add)
    return made, rows


def spline_rows(label, piece, start, stop, add):
    """An exact curve as the control-point spline statement that draws it."""
    low, high = piece['knots'][0], piece['knots'][-1]
    inner = [repr((knot - low) / (high - low)) for knot, many in list(zip(piece['knots'], piece['mults']))[1:-1] for _ in range(many)]
    names = [start, *(add(f'{label}.q{i}', pole) for i, pole in enumerate(piece['poles'][1:-1], 1)), stop]
    return [['bspline', label, 'degree', str(piece['degree']), *(['knots', *inner] if inner else []), *names],
            *(['weight', label, name, repr(w)] for name, w in zip(names, piece['weights']) if abs(w - 1) > 1e-12)]


# ---------------------------------------------------------------- one copy
def placing(words, where, angles=()):
    """What `insert NAME BLOCK U V [turn D] [scale S] [fixed]` says: (u, v, turn in radians, scale, fixed)."""
    from mtstudio.kernel.sketch import SketchError, _angle_value, _number
    rest, turn, scale, fixed = list(words[5:]), 0.0, 1.0, False
    if len(words) < 5:
        raise SketchError(f'{where}: write insert NAME BLOCK U V [turn D] [scale S] [fixed]')
    if any(word[:1] in ('#', '@', '%') for word in words[3:]):
        raise SketchError(f'{where}: the place, turn and scale of a copy are plain numbers. To hold its place with a size, write a dim on its points, such as '
                          f'dim dx O {words[1]}.O 20mm')
    while rest:
        word = rest.pop(0)
        if word == 'fixed':
            fixed = True
        elif word == 'turn' and rest:
            turn = _angle_value(rest.pop(0), angles, where)
        elif word == 'scale' and rest:
            scale = _number(rest.pop(0), where, None)
    if not scale > 0:
        raise SketchError(f'{where}: the scale of a copy is above 0 (1 is the block\'s own size)')
    return _number(words[3], where), _number(words[4], where), turn, scale, fixed


def expand(words, where, blocks, dimensions, angles):
    """The plain statements one copy stands for, as words, and the record of its shape that keeps it rigid."""
    name, block = words[1], words[2]
    u, v, turn, scale, fixed = placing(words, where, angles)
    made = geometry(block, blocks, dimensions, angles, where)
    cos, sin, known = scale * math.cos(turn), scale * math.sin(turn), made['points']
    out = [['point', f'{name}.{label}', repr(u + x * cos - y * sin), repr(v + x * sin + y * cos), *(['fixed'] if fixed else [])] for label, (x, y) in known.items()]
    out += [_renamed(row, name, scale) for row in made['rows']]
    shape = [word for label, (x, y) in known.items() for word in (f'{name}.{label}', repr(x * scale), repr(y * scale))]
    return [*out, [RECORD, name, block, repr(turn), repr(scale), *shape]]


def _renamed(row, name, scale):
    head, mine = row[0], lambda words: [f'{name}.{word}' for word in words]
    if head == 'circle':
        return [head, *mine(row[1:3]), repr(row[3] * scale)]
    if head == 'weight':
        return [head, *mine(row[1:3]), row[3]]
    if head == 'conic':
        return [head, *mine(row[1:5]), row[5]]
    if head == 'arc':
        return [head, *mine(row[1:5]), *row[5:]]
    if head == 'bspline':
        at = pole_start(row)
        return [head, *mine(row[1:2]), *row[2:at], *mine(row[at:])]
    return [head, *mine(row[1:])]


def pole_start(row):
    """Where the points of a `bspline NAME degree D [knots ...] P ...` row start."""
    at = 4
    if row[4] == 'knots':
        at = 5
        while re.match(r'[-+.\d]', row[at]):
            at += 1
    return at


def group(words, point, edges, constraints, where):
    """The record, as parse() keeps it: {'name', 'block', 'turn', 'scale', 'at': {point: (x, y)}, 'base', 'carriers': (A, B) or None}. Marks the
    copy's arcs and circles, and holds the size of its circles."""
    from mtstudio.kernel.sketch import SketchError
    name, at, said = words[1], {}, {}
    for i in range(5, len(words), 3):
        label, spot = point(words[i], where), (float(words[i + 1]), float(words[i + 2]))
        if label in at and math.dist(at[label], spot) > NEAR:
            raise SketchError(f'{where}: {said[label]} and {words[i]} are joined, and both are on the copy {name}, which keeps its shape. Take that rule out, '
                              f'or change the block {words[2]}')
        at.setdefault(label, spot)
        said.setdefault(label, words[i])
    for label, edge in edges.items():
        if label.startswith(f'{name}.') and edge['kind'] in ('arc', 'circle'):
            edge['rigid'] = name
            if edge['kind'] == 'circle':
                constraints.append({'kind': 'radius', 'edge': label, 'value': repr(edge['radius']), 'where': where, 'text': f'the size of {label} in its block', 'offset': where})
    middle = [sum(p[i] for p in at.values()) / len(at) for i in (0, 1)]
    first = max(at, key=lambda key: math.dist(at[key], middle))
    second = max(at, key=lambda key: math.dist(at[key], at[first]))
    return {'name': name, 'block': words[2], 'turn': float(words[3]), 'scale': float(words[4]), 'at': at, 'base': point(f'{name}.O', where),
            'carriers': (first, second) if math.dist(at[first], at[second]) > NEAR else None}


def rigid_rows(system, x):
    """The equations that keep each copy rigid, as _System.rows gives its others: [(residual, [(unknown, factor)], None)]."""
    out = []
    for row in system.sketch.get('rigid') or ():
        at, carriers = row['at'], row['carriers']
        if not carriers:
            continue
        a, b = carriers
        (ax, ay), (bx, by) = at[a], at[b]
        ex, ey = bx - ax, by - ay
        reach = math.hypot(ex, ey)
        length, terms = system._length(a, b, x)
        out.append((length - reach, terms, None))
        (au, av, ai), (bu, bv, bi) = system.coords(a, x), system.coords(b, x)
        du, dv = bu - au, bv - av
        for name, (px, py) in at.items():
            if name in carriers:
                continue
            f, g = ((px - ax) * ex + (py - ay) * ey) / reach ** 2, ((py - ay) * ex - (px - ax) * ey) / reach ** 2
            pu, pv, pi = system.coords(name, x)
            first, second = [], []
            if pi is not None:
                first.append((pi, 1.0))
                second.append((pi + 1, 1.0))
            if ai is not None:
                first += [(ai, f - 1.0), (ai + 1, -g)]
                second += [(ai + 1, f - 1.0), (ai, g)]
            if bi is not None:
                first += [(bi, -f), (bi + 1, g)]
                second += [(bi + 1, -f), (bi, -g)]
            out += [(pu - au - f * du + g * dv, first, None), (pv - av - f * dv - g * du, second, None)]
    return out


def placed(sketch, points):
    """{copy: {'u', 'v', 'turn' (degrees), 'scale', 'block'}} in the solved sketch."""
    out = {}
    for row in sketch.get('rigid') or ():
        turn = row['turn']
        if row['carriers']:
            a, b = row['carriers']
            (ax, ay), (bx, by) = row['at'][a], row['at'][b]
            turn = math.atan2(points[b][1] - points[a][1], points[b][0] - points[a][0]) - math.atan2(by - ay, bx - ax)
        u, v = points[row['base']][:2]
        out[row['name']] = {'u': u, 'v': v, 'turn': round(math.degrees(math.atan2(math.sin(turn), math.cos(turn))), 9) + 0.0, 'scale': row['scale'], 'block': row['block']}
    return out


def bent(sketch, points, tolerance):
    """A sentence for each copy the solver could only suit by bending it: what it is joined to is out of its reach."""
    out = []
    for row in sketch.get('rigid') or ():
        at = row['at']
        if row['carriers'] and any(abs(math.dist(points[name][:2], points[end][:2]) - math.dist(at[name], at[end])) > tolerance for end in row['carriers'] for name in at):
            out.append(f'copy {row["name"]} of block {row["block"]}: what it is joined to is out of its reach')
    return out
