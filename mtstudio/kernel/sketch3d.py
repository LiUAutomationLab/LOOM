"""Sketch3D: a path through space whose points are held by sizes and relations (gap audit SK-108 to SK-111).

The statements are those of sketch_grammar.FORMS_3D: points, lines, arcs and splines, then the words of the 2D sketch for sizes (`dim distance a b
#0`) and relations (`parallel l1 X`, `online p f1`), the places of the model a point can be held to (`corner`, `edge`, `face`) and rounded corners
(`fillet f1 b 10mm`). The points are unknowns and are moved as little as possible until every rule is met, with the steps of the 2D sketch's
solver (kernel.sketch _newton, _freedom, _redundant); only the equations are new here, with their derivatives worked out by `Dual`.

A list of points, lines, arcs and splines alone has no rule (`ruled`): nothing moves, and op_sketch_3d makes its path as it always did."""
from __future__ import annotations

import math
import time

from mtstudio.kernel import sketch_grammar
from mtstudio.kernel.sketch import TOLERANCE, SketchError, _angle_value, _freedom, _newton, _norm, _redundant, _value, dimension_note, no_point

AXES = {'X': (1.0, 0.0, 0.0), 'Y': (0.0, 1.0, 0.0), 'Z': (0.0, 0.0, 1.0)}
PLANES = {'XY': (0.0, 0.0, 1.0), 'XZ': (0.0, 1.0, 0.0), 'YZ': (1.0, 0.0, 0.0)}
ORIGINS = ('O', '@origin')
EDGES = ('line', 'arc', 'spline')
PARTS = ('corner', 'edge', 'face')      # places on a part, found by picks
LINKS = (*PARTS, 'plane', 'datum', 'spot')      # and a work plane, an axis and a point of the model
ANGLES = ('angle', 'corner', 'anglepts')
STRAIGHT_ON = math.radians(0.01)      # two lines that turn less than this have no corner between them


# ---------------------------------------------------------------- numbers with derivatives, and places made of them
class Dual:
    """A number with its derivatives by the unknowns ({unknown: derivative}): what a rule's equation is worked out with."""
    __slots__ = ('v', 'd')

    def __init__(self, v, d=None):
        self.v, self.d = float(v), d or {}

    def _with(self, other, value, mine, its):
        d = {k: mine * x for k, x in self.d.items()}
        for k, x in other.d.items():
            d[k] = d.get(k, 0.0) + its * x
        return Dual(value, d)

    def __add__(self, o):
        o = _dual(o)
        return self._with(o, self.v + o.v, 1.0, 1.0)

    def __sub__(self, o):
        o = _dual(o)
        return self._with(o, self.v - o.v, 1.0, -1.0)

    def __mul__(self, o):
        o = _dual(o)
        return self._with(o, self.v * o.v, o.v, self.v)

    def __truediv__(self, o):
        o = _dual(o)
        return self._with(o, self.v / o.v, 1.0 / o.v, -self.v / (o.v * o.v))

    def __rsub__(self, o):
        return _dual(o) - self

    __radd__, __rmul__ = __add__, __mul__

    def root(self):
        value = math.sqrt(max(self.v, 0.0))
        return Dual(value, {k: x / (2 * value) for k, x in self.d.items()} if value > 1e-15 else {})


def _dual(x):
    return x if isinstance(x, Dual) else Dual(x)


def _atan2(y, x):
    square = y.v * y.v + x.v * x.v
    return y._with(x, math.atan2(y.v, x.v), x.v / square, -y.v / square) if square > 1e-30 else Dual(0.0)


def _sub(a, b):
    return [_dual(p) - q for p, q in zip(a, b)]


def _dot(a, b):
    return _dual(a[0]) * b[0] + _dual(a[1]) * b[1] + _dual(a[2]) * b[2]


def _cross(a, b):
    a = [_dual(x) for x in a]
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _length(a):
    return _dot(a, a).root()


def _unit(a):
    size = _length(a)
    return [_dual(x) / size for x in a] if size.v > 1e-12 else [Dual(0.0)] * 3


def _plain(a):
    return [x.v if isinstance(x, Dual) else float(x) for x in a]


def _square_to(direction):
    """Two fixed unit vectors square to a direction and to each other: something along it has no part in either."""
    size = math.hypot(*direction)
    if size < 1e-12:
        return (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)
    d = [c / size for c in direction]
    k = min(range(3), key=lambda i: abs(d[i]))
    u = _plain(_unit(_cross(d, [1.0 if i == k else 0.0 for i in range(3)])))
    return tuple(u), tuple(_plain(_cross(d, u)))


def _scaled(a):
    """As _unit, with the length taken as it is now: an equation that is 0 at its answer then turns a line about its end and does not slide it along."""
    size = math.hypot(*_plain(a))
    return [_dual(x) * (1 / size) for x in a] if size > 1e-12 else [Dual(0.0)] * 3


def _same_way(a, b):
    """The two equations of `a and b run along one line` (either way round)."""
    a, b = _scaled(a), _scaled(b)
    turn = _cross(a, b)
    return [_dot(turn, axis) for axis in _square_to(_plain(a))]


def _centre(a, m, b):
    """The centre of the circle through three points."""
    am, ab = _sub(m, a), _sub(b, a)
    n = _cross(am, ab)
    square = _dot(n, n)
    if square.v < 1e-40:      # in line: a circle so big that it is a line
        return [_dual(p) + 1e6 for p in a]
    one, two = _cross(n, am), _cross(ab, n)
    c, d = _dot(ab, ab), _dot(am, am)
    return [_dual(p) + (u * c + v * d) / (square * 2.0) for p, u, v in zip(a, one, two)]


# ---------------------------------------------------------------- reading
def ruled(entities):
    """Whether the sketch has anything a plain path does not: a size, a relation, a link to the model, a fixed point or a rounded corner."""
    rows = [str(text).split() for text in entities or []]
    return any(row and (row[0] not in (*EDGES, 'point') or '#' in ' '.join(row) or row[0] == 'point' and row[-1] == 'fixed') for row in rows)


def parse(entities, dimensions=(), angles=(), links=None):
    """The sketch of the statements. `links(kind, name, reference, picks, where)` finds a corner, an edge or a face of the model."""
    sketch = {'points': {}, 'free': {}, 'edges': {}, 'order': [], 'rules': [], 'fillets': [], 'links': {}, 'notes': [], 'measures': [], 'values': (list(dimensions or []), list(angles or []))}
    taken = set()
    for number, text in enumerate(entities or [], 1):
        tokens = str(text).split()
        if not tokens:
            continue
        where = f'3D sketch statement {number} ("{text}")'
        if sketch_grammar.fits_3d(tokens) is None:
            raise SketchError(f'{where}: {sketch_grammar.usage_3d(tokens)}')
        if tokens[0] in (*EDGES, *LINKS, 'point', 'fillet'):
            if tokens[1] in taken:
                raise SketchError(f'{where}: {tokens[1]} already exists. Give this one another name')
            taken.add(tokens[1])
        _read_one(sketch, tokens, where, str(text), links)
    sketch['same'] = _joined(sketch)
    for rule in sketch['rules']:
        _check_rule(sketch, rule)
    for size in sketch['measures']:
        _check_rule(sketch, size)
    for fillet in sketch['fillets']:
        _check_fillet(sketch, fillet)
    return sketch


def _point_at(sketch, name, where):
    """The name, when it is a point drawn so far or the origin (O, or @origin as it was first written)."""
    if name not in sketch['points']:
        if name not in ORIGINS:
            raise no_point(name, where, sketch['points'], space=True)
        sketch['points'][name], sketch['free'][name] = [0.0, 0.0, 0.0], (False, False, False)
        sketch.get('same', {}).setdefault(name, name)
    return name


def _read_one(sketch, tokens, where, text, links):
    kind, points, (sizes, turns) = tokens[0], sketch['points'], sketch['values']
    if kind == 'point':
        name, fixed = tokens[1], tokens[-1] == 'fixed'
        place = [_value(word, sizes, where) for word in tokens[2:5]]
        if len(tokens) == 7:
            along, anchor = tokens[5], _point_at(sketch, tokens[6], where)
            place = [value if axis in along else points[anchor][i] for i, (axis, value) in enumerate(zip('XYZ', place))]
            sketch['rules'].append({'kind': 'level', 'a': anchor, 'b': name, 'axes': [i for i, axis in enumerate('XYZ') if axis not in along], 'text': text, 'where': where})
        points[name] = place
        sketch['free'][name] = tuple(not (fixed or '#' in word) for word in tokens[2:5])      # a coordinate written as #0 is that size: it does not move
    elif kind in EDGES:
        names = [_point_at(sketch, word, where) for word in tokens[2:]]
        sketch['edges'][tokens[1]] = {'kind': kind, 'points': names, 'name': tokens[1], 'where': where, 'ends': (names[0], names[-1])}
        sketch['order'].append(tokens[1])
    elif kind in LINKS:
        if links is None:
            from mtstudio.kernel.sketch3d_links import DATUMS
            raise SketchError(f'{where}: {kind} reads {"a part" if kind in PARTS else "the model"}, and this sketch has no {DATUMS.get(kind, "references")} list')
        found = links(kind, tokens[1], int(tokens[2]), [int(word) for word in tokens[3:] if word != 'faces'], where)
        sketch['notes'] += found.get('notes', [])
        if kind in ('corner', 'spot'):
            points[tokens[1]], sketch['free'][tokens[1]] = list(found['at']), (False, False, False)
        sketch['links'][tokens[1]] = {**found, 'kind': kind}
    elif kind == 'fillet':
        radius = _value(tokens[-1], sizes, where)
        if not radius > 0:
            raise SketchError(f'{where}: the corner radius must be above 0')
        sketch['fillets'].append({'name': tokens[1], 'of': tokens[2:-1], 'radius': radius, 'where': where})
    elif kind == 'ref':      # a size without its value: it is measured once the rest is solved
        tokens, note = dimension_note(tokens, where)
        if sketch_grammar.fits_3d(['dim', *tokens[1:], '1']) is None:
            raise SketchError(f'{where}: write ref KIND ..., a dim statement without its value, for example ref distance a b, or ref distance a b name:gap for a later step to read it')
        if set(note) - {'name'}:
            raise SketchError(f'{where}: a driven size of a 3D sketch takes a name (name:gap) and no other note')
        called = note.get('name')
        if called and any(size['called'] == called for size in sketch['measures']):
            raise SketchError(f'{where}: Two driven sizes are called {called}. Give each its own name')
        sketch['measures'].append({'kind': 'dim', 'called': called, 'measure': tokens[1], 'of': tokens[2:], 'text': text, 'where': where, 'value': 0.0, 'driven': True})
    elif kind == 'dim':
        value = _angle_value(tokens[-1], turns, where) if tokens[1] in ANGLES else _value(tokens[-1], sizes, where)
        sketch['rules'].append({'kind': 'dim', 'measure': tokens[1], 'of': tokens[2:-1], 'text': text, 'where': where, 'value': value})
    else:
        sketch['rules'].append({'kind': kind, 'of': tokens[1:], 'text': text, 'where': where})


def _joined(sketch):
    """Which points `coincident` makes one: {name: the first name of its group}."""
    first = {name: name for name in sketch['points']}

    def top(name):
        while first[name] != name:
            name = first[name]
        return name
    for rule in sketch['rules']:
        if rule['kind'] == 'coincident' and all(name in first for name in rule['of']):
            a, b = (top(name) for name in rule['of'])
            first[b] = a
    return {name: top(name) for name in first}


def _thing(sketch, name, where):
    """What a name in a rule stands for: {'t': 'point' | 'line' | 'arc' | 'spline' | 'axis' | 'plane' | 'curve' | 'surface', ...}."""
    if name in sketch['points'] or name in ORIGINS:
        return {'t': 'point', 'name': _point_at(sketch, name, where)}
    if name in sketch['edges']:
        return {'t': sketch['edges'][name]['kind'], 'name': name, 'points': sketch['edges'][name]['points']}
    if name in sketch['links']:
        return {**sketch['links'][name]['shape'], 'name': name}
    if name in AXES:
        return {'t': 'axis', 'name': name, 'origin': (0.0, 0.0, 0.0), 'way': AXES[name]}
    if name in PLANES:
        return {'t': 'plane', 'name': name, 'origin': (0.0, 0.0, 0.0), 'way': PLANES[name]}
    known = [*sketch['points'], *sketch['edges'], *sketch['links']][:14]
    raise SketchError(f'{where}: there is nothing named {name}. Names so far: {", ".join(known)}. X, Y and Z are the axes, XY, XZ and YZ the planes')


WORDS = {'point': 'a point', 'line': 'a line', 'arc': 'an arc', 'spline': 'a spline', 'axis': 'an axis or straight edge', 'plane': 'a plane or flat face',
         'curve': 'a curved edge', 'surface': 'a curved face'}
LINEAR, FLAT = ('line', 'axis'), ('plane',)
P, WAY = ('point',), (*LINEAR, *FLAT)
TAKES = {      # what each rule takes, in order: the kinds each name may be
    'fix': [P], 'coincident': [P, P], 'online': [P, ('line', 'arc', 'spline', 'axis', 'plane', 'curve', 'surface')], 'parallel': [WAY, WAY], 'perpendicular': [WAY, WAY],
    'midpoint': [P, ('line', 'axis', 'point'), P], 'tangent': [(*EDGES, 'axis', 'curve', 'plane', 'surface')] * 2, 'collinear': [LINEAR, LINEAR],
    'symmetric': [('point', *EDGES), ('point', *EDGES), (*FLAT, *LINEAR)], 'dim arclength': [('arc',)],
    'dim distance': [P, P], 'dim dx': [P, P], 'dim dy': [P, P], 'dim dz': [P, P], 'dim gap': [P, ('line', 'spline', 'axis', 'plane', 'curve', 'surface')], 'dim radius': [('arc',)],
    'dim angle': [WAY, WAY], 'dim corner': [('line',), ('line',)], 'dim anglepts': [P, P, P],
}


def _check_rule(sketch, rule):
    """The names of a rule looked up, and what the rule cannot take refused in words."""
    if rule['kind'] == 'level':
        return
    where, word = rule['where'], f'dim {rule["measure"]}' if rule['kind'] == 'dim' else rule['kind']
    things = rule['things'] = [_thing(sketch, name, where) for name in rule['of']]
    for thing, kinds in zip(things, TAKES.get(word) or [EDGES if word == 'dim pathlength' else ('line', 'arc')] * len(things)):
        if thing['t'] not in kinds:
            raise SketchError(f'{where}: {thing["name"]} is {WORDS[thing["t"]]}; {word} takes {" or ".join(WORDS[k] for k in kinds)} there')
    names, kinds = [thing['name'] for thing in things], [thing['t'] for thing in things]
    if len(set(names)) < len(names):
        raise SketchError(f'{where}: name different things')
    if word in ('parallel', 'perpendicular', 'dim angle', 'collinear') and 'line' not in kinds:
        raise SketchError(f'{where}: name at least one line of this sketch')
    if word == 'equal' and len(set(kinds)) > 1:
        raise SketchError(f'{where}: equal takes lines (one length) or arcs (one radius), not both')
    if word == 'midpoint':
        if (len(things) == 3) != (kinds[1] == 'point'):
            raise SketchError(f'{where}: write midpoint P L, or midpoint P A B with two points')
        if kinds[1] == 'axis' and not things[1].get('ends'):
            raise SketchError(f'{where}: {names[1]} has no ends, so it has no middle')
    from mtstudio.kernel import sketch3d_forms
    if sketch3d_forms.check(sketch, rule, word, things, kinds, where):
        return
    if word in ('tangent', 'dim corner'):
        rule['at'] = _shared_end(sketch, *names)
        if rule['at'] is None:
            raise SketchError(f'{where}: {names[0]} and {names[1]} share no end point' + ('' if word == 'tangent' else '. Use dim angle for lines that do not meet'))
        if word == 'tangent' and sorted(kinds) in (['line', 'line'], ['spline', 'spline']):
            raise SketchError(f'{where}: tangent takes an arc or a spline with a line or an arc' + ('. Use parallel for two lines' if kinds[0] == 'line' else ''))
    if rule.get('driven'):
        return
    if word in ('dim distance', 'dim radius', 'dim pathlength', 'dim arclength') and not rule['value'] > 0:
        raise SketchError(f'{where}: the size must be above 0' + ('. Use coincident for two points at one place' if word == 'dim distance' else ''))
    if word == 'dim gap' and kinds[1] in ('line', 'spline', 'axis', 'curve') and rule['value'] < 0:
        raise SketchError(f'{where}: the distance to a line cannot be below 0')
    if word.startswith('dim') and rule['measure'] in ANGLES:
        most = 90 if 'plane' in kinds else 180
        if not -1e-9 <= math.degrees(rule['value']) <= most + 1e-9:
            raise SketchError(f'{where}: this angle goes from 0 to {most} degrees')


def _shared_end(sketch, one, two):
    same = sketch['same']
    its = {same[name] for name in sketch['edges'][two]['ends']}
    return next((same[name] for name in sketch['edges'][one]['ends'] if same[name] in its), None)


def _check_fillet(sketch, fillet):
    where, of = fillet['where'], fillet['of']
    if of == ['all'] and 'all' not in sketch['points']:
        fillet['at'] = None
        return
    if len(of) == 2:
        for name in of:
            if name not in sketch['edges']:
                raise SketchError(f'{where}: there is no edge {name}')
        fillet['at'] = _shared_end(sketch, *of)
        if fillet['at'] is None:
            raise SketchError(f'{where}: {of[0]} and {of[1]} share no end point, so there is no corner to round')
    else:
        fillet['at'] = sketch['same'][_point_at(sketch, of[0], where)]
    meet = [name for name in sketch['order'] for end in sketch['edges'][name]['ends'] if sketch['same'][end] == fillet['at']]
    if len(meet) != 2 or meet[0] == meet[1]:
        raise SketchError(f'{where}: {" and ".join(of)} {"is" if len(of) == 1 else "are"} not a corner where two lines meet')
    other = next((name for name in meet if sketch['edges'][name]['kind'] != 'line'), None)
    if other:
        raise SketchError(f'{where}: {other} is {WORDS[sketch["edges"][other]["kind"]]}. Only a corner between two straight lines can be rounded. Hold it tangent instead')


# ---------------------------------------------------------------- the equations
class System:
    """The unknowns (the free coordinates of the points) and one residual row per equation, as kernel.sketch._newton reads them."""

    def __init__(self, sketch):
        self.sketch, self.x, self.names, self.index, self.share, self.sides = sketch, [], [], {}, {}, {}
        for name, place in sketch['points'].items():
            for axis in range(3):
                if sketch['free'][name][axis]:
                    self.index[name, axis] = len(self.x)
                    self.names.append(name)
                    self.x.append(place[axis])

    def place(self, name, x):
        drawn = self.sketch['points'][name]
        return [Dual(x[self.index[name, i]], {self.index[name, i]: 1.0}) if (name, i) in self.index else Dual(drawn[i]) for i in range(3)]

    def rows(self, x):
        out = []
        for number, rule in enumerate(self.sketch['rules']):
            its = [(one.v, [(k, d) for k, d in one.d.items() if d], number) for one in self.equations(rule, number, x)]
            said = [row for row in its if row[1] or abs(row[0]) > TOLERANCE]      # an end that stands still on the line already asks for nothing, and repeats nothing
            out += said or its
        return out

    def way(self, thing, x):
        """The direction of a line or an axis; the normal of a plane."""
        return _sub(self.place(thing['points'][1], x), self.place(thing['points'][0], x)) if thing['t'] == 'line' else thing['way']

    def leaving(self, thing, joint, x):
        """The direction a line or an arc leaves the joint in."""
        ends, same = thing['points'], self.sketch['same']
        near, far = (ends[0], ends[-1]) if same[ends[0]] == joint else (ends[-1], ends[0])
        at = self.place(near, x)
        to_far = _sub(self.place(far, x), at)
        if thing['t'] == 'line':
            return to_far
        to_middle = _sub(self.place(ends[1], x), at)
        a, b = _dot(to_middle, to_middle), _dot(to_far, to_far)
        if a.v < 1e-24 or b.v < 1e-24:
            return [Dual(0.0)] * 3
        return [p / a - q / b for p, q in zip(to_middle, to_far)]

    def radius(self, thing, x):
        a, m, b = (self.place(name, x) for name in thing['points'])
        am, ab = _sub(m, a), _sub(b, a)
        area = _length(_cross(am, ab))
        return _length(am) * _length(ab) * _length(_sub(b, m)) / (area * 2.0) if area.v > 1e-18 else Dual(1e6)

    def parts(self, point, thing, x):
        """How far a point is from a line, an arc, a plane or a place on the model, as one or two parts that are 0 when it lies on it."""
        at = self.place(point, x)
        if thing['t'] == 'spline':
            from mtstudio.kernel.sketch3d_forms import on_spline
            return on_spline(self, thing['name'], at, x)
        if thing['t'] == 'arc':
            a, m, b = (self.place(name, x) for name in thing['points'])
            normal = _unit(_cross(_sub(m, a), _sub(b, a)))
            return [_dot(_sub(at, a), normal), _length(_sub(at, _centre(a, m, b))) - self.radius(thing, x)]
        if thing['t'] == 'line':
            way = _unit(self.way(thing, x))
            off = _cross(way, _sub(at, self.place(thing['points'][0], x)))
            return [_dot(off, axis) for axis in _square_to(_plain(way))]
        foot, way = thing['nearest'](_plain(at)) if 'nearest' in thing else (thing['origin'], thing['way'])
        gap = _sub(at, foot)
        return [_dot(gap, way)] if thing['t'] in ('plane', 'surface') else [_dot(gap, axis) for axis in _square_to(way)]

    def rays(self, rule, x):
        """The two directions of an angle, and whether one of them is a plane's normal."""
        of = rule['things']
        if rule['measure'] == 'corner':
            return self.leaving(of[0], rule['at'], x), self.leaving(of[1], rule['at'], x), False
        if rule['measure'] == 'anglepts':
            a, at, b = (self.place(thing['name'], x) for thing in of)
            return _sub(a, at), _sub(b, at), False
        return self.way(of[0], x), self.way(of[1], x), of[0]['t'] in FLAT or of[1]['t'] in FLAT

    def equations(self, rule, number, x):
        kind, of = rule['kind'], rule.get('things') or []
        if kind == 'level':
            a, b = self.place(rule['a'], x), self.place(rule['b'], x)
            return [b[i] - a[i] for i in rule['axes']]
        if kind == 'fix':
            return _sub(self.place(of[0]['name'], x), self.sketch['points'][of[0]['name']])
        if kind == 'coincident':
            return _sub(self.place(of[0]['name'], x), self.place(of[1]['name'], x))
        if kind == 'online':
            return self.parts(of[0]['name'], of[1], x)
        if kind in ('parallel', 'perpendicular'):
            one, two = self.way(of[0], x), self.way(of[1], x)
            flat = of[0]['t'] in FLAT or of[1]['t'] in FLAT
            return [_dot(_scaled(one), _scaled(two))] if (kind == 'parallel') == flat else _same_way(one, two)      # along a plane is square to its normal
        if kind == 'equal':
            sizes = [self.radius(thing, x) if thing['t'] == 'arc' else _length(self.way(thing, x)) for thing in of]
            return [other - sizes[0] for other in sizes[1:]]
        if kind == 'midpoint':
            ends = [self.place(thing['name'], x) for thing in of[1:]] if len(of) == 3 else of[1]['ends'] if of[1]['t'] == 'axis' else [self.place(name, x) for name in of[1]['points']]
            return [p * 2.0 - a - b for p, a, b in zip(self.place(of[0]['name'], x), *ends)]
        if kind in ('collinear', 'symmetric') or rule.get('link'):
            from mtstudio.kernel import sketch3d_forms as forms
            return forms.tangent(self, rule, x) if kind == 'tangent' else forms.collinear(self, of, x) if kind == 'collinear' else forms.symmetric(self, rule['pairs'], of[2], x)
        if kind == 'tangent':
            if any(thing['t'] == 'spline' for thing in of):      # a spline takes the direction when it is drawn: no point has to move for it
                return []
            return _same_way(self.leaving(of[0], rule['at'], x), self.leaving(of[1], rule['at'], x))
        return self.size(rule, of, x, self.share.get(number, rule['value']), number)

    def size(self, rule, of, x, value, number):
        measure = rule['measure']
        if measure in ('pathlength', 'arclength'):
            from mtstudio.kernel import sketch3d_forms as forms
            return [(forms.path_length(self, of, x) if measure == 'pathlength' else forms.arc_length(self, of[0], x)) - value]
        if measure == 'radius':
            return [self.radius(of[0], x) - value]
        if measure == 'distance':
            return [_length(_sub(self.place(of[1]['name'], x), self.place(of[0]['name'], x))) - value]
        if measure in ('dx', 'dy', 'dz'):
            i = 'xyz'.index(measure[1])
            return [self.place(of[1]['name'], x)[i] - self.place(of[0]['name'], x)[i] - value]
        if measure == 'gap':
            parts = self.parts(of[0]['name'], of[1], x)
            if len(parts) == 1:
                return [parts[0] - value]
            return parts if value == 0 else [_length((*parts, 0.0)[:3]) - value]
        one, two, flat = self.rays(rule, x)
        if flat:      # a line leans to one side of a plane: the side it is drawn on
            side = self.sides.setdefault(number, -1.0 if _dot(one, two).v < 0 else 1.0)
            return [_atan2(_dot(one, two) * side, _length(_cross(one, two))) - value]
        if math.sin(value) < 1e-9:      # straight on, or folded back: the two run along one line
            return _same_way(one, two)
        return [_atan2(_length(_cross(one, two)), _dot(one, two)) - value]

    def measured(self, rule, x):
        """What a size has in the drawing; None for an angle to a plane, unless it is only measured."""
        if rule['measure'] in ANGLES:
            one, two, flat = self.rays(rule, x)
            if flat and rule.get('driven'):
                return abs(_atan2(_dot(one, two), _length(_cross(one, two))).v)
            return None if flat else _atan2(_length(_cross(one, two)), _dot(one, two)).v
        parts = self.size(rule, rule['things'], x, 0.0, None)
        return parts[0].v if len(parts) == 1 else math.hypot(*(part.v for part in parts))

    def wrong_way(self, x):
        """The rules met the wrong way round: an arc folded back at a tangent joint, two lines at 0 degrees where 180 is asked."""
        out = []
        for number, rule in enumerate(self.sketch['rules']):
            if rule['kind'] == 'tangent' and not rule.get('link') and not any(thing['t'] == 'spline' for thing in rule['things']):
                if _dot(self.leaving(rule['things'][0], rule['at'], x), self.leaving(rule['things'][1], rule['at'], x)).v > 0:
                    out.append(number)
            elif rule['kind'] == 'dim' and rule['measure'] in ANGLES and math.sin(rule['value']) < 1e-9:
                one, two, flat = self.rays(rule, x)
                if not flat and (_dot(one, two).v > 0) != (rule['value'] < 1.0):
                    out.append(number)
        return out

    def slides(self, x):
        """Rows for the freedom count alone: the middle point of an arc can slide along it without changing anything, which is no freedom
        a person can use. Not when something else of the sketch uses that point."""
        sketch, out = self.sketch, []
        for edge in sketch['edges'].values():
            middle = edge['points'][1]
            if edge['kind'] != 'arc' or sum(other['points'].count(middle) for other in sketch['edges'].values()) > 1 \
                    or any(middle in (rule.get('of') or (rule.get('a'), rule.get('b'))) for rule in sketch['rules']):
                continue
            a, m, b = (_plain(self.place(p, x)) for p in edge['points'])
            spoke = _sub(m, _centre(a, m, b))
            along = _plain(_unit(_cross(_cross(_sub(m, a), _sub(b, a)), spoke)))
            terms = [(self.index[middle, i], along[i]) for i in range(3) if (middle, i) in self.index and abs(along[i]) > 1e-12]
            if terms:
                out.append((0.0, terms, None))
        return out


# ---------------------------------------------------------------- solving
def _met(rows):
    return all(abs(row[0]) <= TOLERANCE for row in rows)


def _collapsed(sketch, system, x):
    """Lines squeezed to a point: rules that contradict are `met` that way, and it is no solution."""
    return [name for name, edge in sketch['edges'].items() if edge['kind'] == 'line'
            and math.dist(*(sketch['points'][p] for p in edge['points'])) > 1e-6 and math.dist(*(_plain(system.place(p, x)) for p in edge['points'])) < 1e-9]


def solve(sketch, drag=None, analyse=False):
    """Move the points as little as possible until every rule is met. The point a size is measured from stays put when it can, as in the 2D
    sketch. Returns {'points', 'solved', 'failed'} and, with `analyse`, 'dof', 'loose_points' and 'redundant'."""
    system, weights = System(sketch), {}
    x = system.x[:]
    if not drag:
        for rule in sketch['rules']:
            if rule['kind'] == 'dim' and rule['measure'] in ('distance', 'dx', 'dy', 'dz'):
                weights.update({system.index[rule['of'][0], i]: 1e-4 for i in range(3) if (rule['of'][0], i) in system.index})
    for name, spot in (drag or {}).items():
        for i in range(3):
            if (name, i) in system.index:
                x[system.index[name, i]] = float(spot[i])
                weights[system.index[name, i]] = 1e-8
    start = x[:]
    good = lambda some, at: _met(some) and not system.wrong_way(at) and not _collapsed(sketch, system, at)
    x, rows = _newton(system, x, weights)
    if system.x and not good(rows, x):
        for again in (_by_steps, _smooth_start, _nudged):
            x2, rows2 = again(system, start, weights)
            if good(rows2, x2):
                x, rows = x2, rows2
                break
    if not drag and good(rows, x):
        x, rows = _turned(system, start, weights, x, rows, good)
    failed = list(dict.fromkeys([row[2] for row in rows if abs(row[0]) > TOLERANCE] + system.wrong_way(x)))
    gone = _collapsed(sketch, system, x)
    out = {'points': {name: _plain(system.place(name, x)) for name in sketch['points']}, 'solved': not failed and not gone,
           'failed': [sketch['rules'][i]['text'] for i in failed] + [f'line {name} collapsed to a point: its rules contradict' for name in gone]}
    if sketch['measures']:
        out['measured'] = [{'text': size['text'], 'kind': size['measure'], 'value': system.measured(size, x)} for size in sketch['measures']]
    if analyse:
        dof, loose = _freedom(rows + system.slides(x), len(x))
        out.update(dof=dof, loose_points=sorted({system.names[i] for i in loose}),
                   redundant=[sketch['rules'][i]['text'] for i in _redundant(rows)] if out['solved'] else [])
    return out


def _kept(system, start, x):
    """{line: how much of its drawn length it has left}."""
    out = {}
    for name, edge in system.sketch['edges'].items():
        if edge['kind'] == 'line':
            had, has = (math.dist(*(_plain(system.place(p, at)) for p in edge['points'])) for at in (start, x))
            if had > 1e-6:
                out[name] = has / had
    return out


def _turned(system, start, weights, x, rows, good, least=0.3):
    """A flat line made to run along Z moves least when it shrinks to a stub. That is not what was meant: it turns and keeps its length, about
    the end that is held or joined to more of the sketch, else the first. Where a size asks for the short line the stub stays."""
    sketch, kept = system.sketch, _kept(system, start, x)
    short = [name for name, share in kept.items() if share < least]
    if not short:
        return x, rows
    again = start[:]
    for name in short:
        ends = sketch['edges'][name]['points']
        moves = [(point, i) in system.index for point in ends for i in range(3)]
        uses = [sum(sketch['same'][point] == sketch['same'][p] for edge in sketch['edges'].values() for p in edge['points']) for point in ends]
        stays = 1 if (all(moves[:3]), -uses[0]) > (all(moves[3:]), -uses[1]) else 0
        hold, swing = ends[stays], ends[1 - stays]
        p, q = _plain(system.place(hold, start)), _plain(system.place(swing, start))
        way = [b - a for a, b in zip(_plain(system.place(hold, x)), _plain(system.place(swing, x)))]
        size, length = math.hypot(*way), math.dist(p, q)
        if size < 1e-9:
            continue
        way, was = [c / size for c in way], [(b - a) / length for a, b in zip(p, q)]
        cos = sum(a * b for a, b in zip(way, was))
        if cos < -0.2 or abs(cos) <= 0.2 and max(way, key=abs) < 0:      # square to the way it ran: to the plus side
            way = [-c for c in way]
        for i in range(3):
            if (swing, i) in system.index:
                again[system.index[swing, i]] = p[i] + way[i] * length
    x2, rows2 = _newton(system, again, weights)
    return (x2, rows2) if good(rows2, x2) and min(_kept(system, start, x2).values()) > 2 * min(kept.values()) else (x, rows)


def _by_steps(system, start, weights):
    """The sizes taken from what the drawing has to what is asked in steps: a long way in one go can miss."""
    rules, x = system.sketch['rules'], start
    had = {n: system.measured(rule, x) for n, rule in enumerate(rules) if rule['kind'] == 'dim'}
    for k in range(1, 12):
        system.share = {n: value + (rules[n]['value'] - value) * k / 12 for n, value in had.items() if value is not None}
        x, _ = _newton(system, x, weights)
    system.share = {}
    return _newton(system, x, weights)


def _smooth_start(system, start, weights):
    return _newton(system, _placed_arcs(system, start), weights)


def _placed_arcs(system, x):
    """`x` with the middle point of each arc held tangent at one end put where the arc leaves that end smoothly: from there the solver does
    not fold the arc back."""
    sketch, x = system.sketch, x[:]
    for rule in sketch['rules']:
        if rule['kind'] != 'tangent' or rule.get('link') or any(thing['t'] == 'spline' for thing in rule['things']):
            continue
        for arc, other in (rule['things'], rule['things'][::-1]):
            if arc['t'] != 'arc' or not all((arc['points'][1], i) in system.index for i in range(3)):
                continue
            first, middle, last = arc['points']
            near, far = (first, last) if sketch['same'][first] == rule['at'] else (last, first)
            p, q = _plain(system.place(near, x)), _plain(system.place(far, x))
            way = [-c for c in _plain(_unit(system.leaving(other, rule['at'], x)))]
            chord = [b - a for a, b in zip(p, q)]
            size = math.hypot(*chord)
            if size < 1e-12:
                continue
            along = sum(a * b for a, b in zip(way, chord)) / size
            side = [w - along * c / size for w, c in zip(way, chord)]
            off = math.hypot(*side)
            if off > 1e-9:
                rise = size / 2 * math.tan(math.atan2(off, along) / 2)
                for i in range(3):
                    x[system.index[middle, i]] = p[i] + chord[i] / 2 + rise * side[i] / off
            break
    return x


def _nudged(system, start, weights):
    """From a drawing where a rule has no way to start (two points at one place, lines along one line): every point moved a little, the same
    way each time."""
    spots, best = list(system.sketch['points'].values()), None
    size = max((math.dist(a, spots[0]) for a in spots), default=0.0) or 0.01
    for share in (0.01, 0.1):
        x, rows = _newton(system, [value + size * share * math.sin(1.0 + 2.399963 * i) for i, value in enumerate(start)], weights)
        if best is None or _norm(rows) < _norm(best[1]):
            best = x, rows
        if _met(rows) and not system.wrong_way(x):
            return x, rows
    return best


def culprits(sketch, failing, budget=2.0):
    """When the rules cannot all be met: those whose removal lets the rest be met, the one that moves the drawing least first."""
    rules, found, began = sketch['rules'], [], time.monotonic()
    for i in sorted(range(len(rules)), key=lambda i: (rules[i]['text'] not in failing, -i))[:80]:
        if time.monotonic() - began > budget:
            break
        out = solve({**sketch, 'rules': rules[:i] + rules[i + 1:]})
        if out['solved']:
            found.append((sum(math.dist(out['points'][name], sketch['points'][name]) for name in sketch['points']), rules[i]['text']))
    return [text for _, text in sorted(found)]


def unmet(sketch, solved):
    """The words after `cannot all be met`, as the 2D sketch says them."""
    found = culprits(sketch, solved['failed'])
    lead = f'; remove or change "{found[0]}": without it the rest can be met' if found else ''
    if len(found) > 1:
        lead += ' (so could ' + ', '.join(f'"{text}"' for text in found[1:3]) + ')'
    failed = [text for text in solved['failed'] if not found or text != found[0]][:4]
    return lead + (('; unmet: ' if lead else ': ') + '; '.join(failed) if failed else '')


# ---------------------------------------------------------------- the path
def corner_arcs(sketch, points):
    """The rounded corners: ({(edge, 0 or 1): the place that end of its line is cut back to}, [{'name', 'between', 'a', 'm', 'b', 'radius', 'at'}])."""
    same, asked, every = sketch['same'], {}, None
    for fillet in sketch['fillets']:
        before = every if fillet['at'] is None else asked.get(fillet['at'])
        if before:
            raise SketchError(f'{fillet["where"]}: {before["name"]} rounds {"every corner" if fillet["at"] is None else "that corner"} already')
        if fillet['at'] is None:
            every = fillet
        else:
            asked[fillet['at']] = fillet
    if not asked and not every:
        return {}, []
    joints, cuts, arcs, need = {}, {}, [], {}
    for name in sketch['order']:
        for end in (0, 1):
            joints.setdefault(same[sketch['edges'][name]['ends'][end]], []).append((name, end))
    for joint, meet in joints.items():
        fillet = asked.get(joint) or every
        if fillet is None or len(meet) != 2 or meet[0][0] == meet[1][0] or any(sketch['edges'][name]['kind'] != 'line' for name, _ in meet):
            continue
        corner, ways = points[joint], []
        for name, end in meet:
            far = points[sketch['edges'][name]['ends'][1 - end]]
            size = math.dist(corner, far)
            if size < 1e-12:
                raise SketchError(f'{sketch["edges"][name]["where"]}: {name} has no length')
            ways.append([(b - a) / size for a, b in zip(corner, far)])
        inside = math.atan2(math.hypot(*_plain(_cross(*ways))), sum(a * b for a, b in zip(*ways)))
        if math.pi - inside < STRAIGHT_ON:      # straight on: no corner
            if fillet is every:
                continue
            raise SketchError(f'{fillet["where"]}: {meet[0][0]} and {meet[1][0]} run straight on there, so there is no corner to round')
        if inside < STRAIGHT_ON:
            raise SketchError(f'{fillet["where"]}: {meet[1][0]} runs straight back over {meet[0][0]}, so the corner cannot be rounded')
        back, middle = fillet['radius'] / math.tan(inside / 2), [a + b for a, b in zip(*ways)]
        size, reach = math.hypot(*middle), fillet['radius'] / math.sin(inside / 2) - fillet['radius']
        for (name, end), way in zip(meet, ways):
            cuts[name, end] = [c + w * back for c, w in zip(corner, way)]
            need.setdefault(name, []).append((back, fillet))
        arcs.append({'name': fillet['name'] if fillet is not every else f'{fillet["name"]}.{joint}', 'between': [name for name, _ in meet], 'a': cuts[meet[0]],
                     'm': [c + m / size * reach for c, m in zip(corner, middle)], 'b': cuts[meet[1]], 'radius': fillet['radius'], 'at': joint, 'of': fillet['name'],
                     'kind': 'arc', 'corner': True, 'where': fillet['where']})
    for name, parts in need.items():
        size, total = math.dist(*(points[p] for p in sketch['edges'][name]['ends'])), sum(back for back, _ in parts)
        if total > size + 1e-9:
            fillet = max(parts, key=lambda row: row[0])[1]
            raise SketchError(f'{fillet["where"]}: a corner radius of {fillet["radius"] * 1000:.4g} mm does not fit. {name} is {size * 1000:.4g} mm long and its '
                              f'rounded corner{"s need" if len(parts) > 1 else " needs"} {total * 1000:.4g} mm of it')
    return cuts, arcs


def _spline_ways(sketch, name, points):
    """The directions a spline is held to at its ends by `tangent`: {0: direction, -1: direction}, the way the curve runs."""
    out, system = {}, System({**sketch, 'points': points})
    for rule in sketch['rules']:
        if rule['kind'] == 'tangent' and name in rule['of']:
            other = next(thing for thing in rule['things'] if thing['name'] != name)
            if rule.get('link'):      # an edge of a part has no direction of its own: the way that runs on along the curve
                from mtstudio.kernel.sketch3d_forms import FACES, spline_way, way_at
                names = sketch['edges'][name]['points']
                first = names[0] == rule['at']
                ahead = _plain(_sub(points[names[1 if first else -1]], points[names[0 if first else -2]]))
                way = spline_way(sketch, other, _plain(points[rule['at']]), ahead) if other['t'] in FACES else _plain(way_at(system, other, points[rule['at']]))
                out[0 if first else -1] = way if sum(a * b for a, b in zip(way, ahead)) >= 0 else [-c for c in way]
                continue
            away = _plain(_unit(system.leaving(other, rule['at'], system.x)))      # the other edge leaves the joint this way, so the spline leaves it the other way
            first = sketch['same'][sketch['edges'][name]['ends'][0]] == rule['at']
            out[0 if first else -1] = [-c for c in away] if first else away
    return out


def spline(points, ways=None):
    """The smooth curve through the points (Geom_BSplineCurve), with the direction at its ends where `ways` gives one."""
    from mtstudio.kernel.sketch import _spline_curve
    if not ways:
        return _spline_curve([tuple(p) for p in points], False)
    from OCP.GeomAPI import GeomAPI_Interpolate
    from OCP.gp import gp_Pnt, gp_Vec
    try:
        from OCP.collections import Array1_gp_Vec as vectors, HArray1_bool as booleans
    except ImportError:      # older OCP builds name the arrays after their Open CASCADE classes
        from OCP.TColgp import TColgp_Array1OfVec as vectors
        from OCP.TColStd import TColStd_HArray1OfBoolean as booleans
    from mtstudio.kernel.geometry_surfaces_curves import harray1_pnt
    count = len(points)
    table, tangents, flags = harray1_pnt(1, count), vectors(1, count), booleans(1, count)
    for i, p in enumerate(points, 1):
        way = ways.get(0) if i == 1 else ways.get(-1) if i == count else None
        table.SetValue(i, gp_Pnt(*p))
        tangents.SetValue(i, gp_Vec(*(way or (1.0, 0.0, 0.0))))
        flags.SetValue(i, way is not None)
    try:
        maker = GeomAPI_Interpolate(table, False, 1e-9)
        maker.Load(tangents, flags, True)
        maker.Perform()
        done = maker.IsDone()
    except Exception as failure:      # noqa: BLE001 - OCCT throws when two of the points are at one place
        raise SketchError('A spline in this sketch could not be built; two of its points may coincide') from failure
    if not done:
        raise SketchError('A spline in this sketch could not be built; two of its points may coincide')
    return maker.Curve()


def pieces(sketch, points):
    """The path's pieces, each one after the corner that joins it to what is drawn before it: [{'name', 'kind', 'a', 'm', 'b', 'curve', 'where'}]."""
    cuts, arcs = corner_arcs(sketch, points)
    out, drawn, left = [], set(), list(arcs)
    for name in sketch['order']:
        edge = sketch['edges'][name]
        spots = [points[p] for p in edge['points']]
        row = {'name': name, 'kind': edge['kind'], 'a': spots[0], 'b': spots[-1], 'where': edge['where']}
        if edge['kind'] == 'line':
            row['a'], row['b'] = cuts.get((name, 0), row['a']), cuts.get((name, 1), row['b'])
        elif edge['kind'] == 'arc':
            row['m'] = spots[1]
        else:
            row['curve'] = spline(spots, _spline_ways(sketch, name, points))
        drawn.add(name)
        here = [arc for arc in left if name in arc['between'] and drawn.issuperset(arc['between'])]
        left = [arc for arc in left if arc not in here]
        out += here[:1]
        if edge['kind'] != 'line' or math.dist(row['a'], row['b']) > 1e-9:      # two corners can use up the whole line
            out.append(row)
        out += here[1:]
    return out


def _edge_of(piece):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
    from OCP.GC import GC_MakeArcOfCircle
    from OCP.gp import gp_Pnt
    if piece['kind'] == 'arc':
        made = GC_MakeArcOfCircle(gp_Pnt(*piece['a']), gp_Pnt(*piece['m']), gp_Pnt(*piece['b']))
        if not made.IsDone():
            raise SketchError(f'{piece["where"]}: the three points of {piece["name"]} lie on one line, so no arc goes through them')
        return BRepBuilderAPI_MakeEdge(made.Value()).Edge()
    if piece['kind'] == 'spline':
        return BRepBuilderAPI_MakeEdge(piece['curve']).Edge()
    if math.dist(piece['a'], piece['b']) < 1e-9:
        raise SketchError(f'{piece["where"]}: {piece["name"]} has no length')
    return BRepBuilderAPI_MakeEdge(gp_Pnt(*piece['a']), gp_Pnt(*piece['b'])).Edge()


def samples(piece, per_arc=32, per_spline=64):
    """Points along a piece, from its first end to its last: a line's two ends, an arc's with the point it goes through among them."""
    if piece['kind'] == 'line':
        return [list(piece['a']), list(piece['b'])]
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    curve, count = BRepAdaptor_Curve(_edge_of(piece)), per_arc if piece['kind'] == 'arc' else per_spline
    first, last = curve.FirstParameter(), curve.LastParameter()
    run = [curve.Value(first + (last - first) * i / count) for i in range(count + 1)]
    run = [[p.X(), p.Y(), p.Z()] for p in run]
    run[0], run[-1] = list(piece['a']), list(piece['b'])
    if piece['kind'] == 'arc':      # path_segments looks for that point: it takes the place of the sample nearest to it
        run[min(range(1, count), key=lambda i: math.dist(run[i], piece['m']))] = list(piece['m'])
    return run


def _segment(piece, turned):
    """The piece as an exact segment of a path (kernel.geometry_kernel.path_segments)."""
    if piece['kind'] == 'spline':
        from mtstudio.kernel import sketch_more as more
        curve = piece['curve']
        poles, knots = range(1, curve.NbPoles() + 1), range(1, curve.NbKnots() + 1)
        made = more.bspline_segment([[curve.Pole(i).X(), curve.Pole(i).Y(), curve.Pole(i).Z()] for i in poles], [1.0] * len(poles), [curve.Knot(i) for i in knots],
                                    [curve.Multiplicity(i) for i in knots], curve.Degree())
        return more.reversed_segment(made) if turned else made
    a, b = (piece['b'], piece['a']) if turned else (piece['a'], piece['b'])
    return {'kind': piece['kind'], 'a': list(a), **({'m': list(piece['m'])} if piece['kind'] == 'arc' else {}), 'b': list(b)}


def chain(rows):
    """The pieces one after the other, from the first one's start: [(piece, turned)]. A piece may be drawn either way round and join either end.
    A branch is refused: a path follows one way."""
    ends = []
    for piece in rows:
        for spot in (piece['a'], piece['b']):
            here = [name for place, name in ends if math.dist(place, spot) < 1e-7]
            if len(here) >= 2:
                raise SketchError(f'{piece["where"]}: {piece["name"]} branches off where {here[0]} and {here[1]} already meet. A 3D sketch is one path: '
                                  f'draw {piece["name"]} in a 3D sketch of its own')
            ends.append((spot, piece['name']))
    if not rows:
        return []
    out, head, tail = [(rows[0], False)], rows[0]['a'], rows[0]['b']
    for piece in rows[1:]:
        a, b = piece['a'], piece['b']
        if math.dist(tail, a) < 1e-7:
            out, tail = [*out, (piece, False)], b
        elif math.dist(tail, b) < 1e-7:
            out, tail = [*out, (piece, True)], a
        elif math.dist(head, b) < 1e-7:
            out, head = [(piece, False), *out], a
        elif math.dist(head, a) < 1e-7:
            out, head = [(piece, True), *out], b
        else:
            raise SketchError(f'{piece["where"]}: this edge does not join the end of the path so far')
    return out


def build(entities, dimensions=(), angles=(), links=None):
    """The path of a sketch with sizes, relations, links or rounded corners."""
    from mtstudio.kernel.sketch import unused_dimensions
    sketch = parse(entities, dimensions, angles, links)
    if not sketch['order']:
        raise SketchError('A 3D sketch needs at least one line, arc or spline')
    solved = solve(sketch, analyse=True)
    if not solved['solved']:
        raise SketchError('The 3D sketch rules cannot all be met' + unmet(sketch, solved))
    path = _path(chain(pieces(sketch, solved['points'])))
    notes = [*sketch['notes'], *_outside(sketch, solved['points']), *filter(None, [unused_dimensions(entities, list(dimensions or []))]),
             *(f'The 3D sketch is over-defined: {text} repeats what the other rules already fix' for text in solved['redundant'][:4])]
    path['defined'] = 'over' if solved['redundant'] else 'under' if solved['dof'] else 'fully'
    path['freedom'] = solved['dof']
    if solved.get('measured'):
        path['measured'] = solved['measured']
        sizes = {size['called']: {'angle' if row['kind'] in ANGLES else 'length': row['value']} for size, row in zip(sketch['measures'], solved['measured']) if size['called']}
        if sizes:      # read by a later step as route.sizes.gap (language.mt_sketch_names)
            path['sizes'] = sizes
    if notes:
        path['warnings'] = notes
    return path


def _path(row):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeWire
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GCPnts import GCPnts_AbscissaPoint
    maker, run, length = BRepBuilderAPI_MakeWire(), [], 0.0
    for piece, turned in row:
        edge = _edge_of(piece)
        maker.Add(edge)
        length += GCPnts_AbscissaPoint.Length_s(BRepAdaptor_Curve(edge), 1e-11)      # exact to what `dim pathlength` says, along a spline too
        if not maker.IsDone():
            raise SketchError(f'{piece["where"]}: this edge does not join the end of the path so far')
        here = samples(piece)[::-1] if turned else samples(piece)
        run += here[1:] if run else here
    segments = [_segment(piece, turned) for piece, turned in row]
    return {'backend': 'Open CASCADE', 'status': 'valid', 'valid': True, 'kind': '3d sketch', 'length': length, 'closed': math.dist(run[0], run[-1]) < 1e-7,
            'segment_count': len(row), 'points': [{'coordinates': [c + 0.0 for c in p]} for p in run],
            **({'segments': segments} if any(segment['kind'] != 'line' for segment in segments) else {})}      # exact pieces for a sweep, as a 2D path gives them


def _outside(sketch, points):
    """A note for each point held to a face or an edge of the model that lies past its border: the rule holds it to the plane or line it is on."""
    out = []
    for rule in sketch['rules']:
        link = sketch['links'].get(rule['of'][1]) if rule['kind'] == 'online' else None
        gap = link['away'](points[rule['of'][0]]) if link else 0.0
        if gap > 1e-5:
            out.append(f'{rule["of"][0]} lies {gap * 1000:.3g} mm outside {rule["of"][1]}, on the same {"plane" if link["kind"] == "face" else "line"}')
    from mtstudio.kernel.sketch3d_forms import touch_notes
    return out + touch_notes(sketch, points)


# ---------------------------------------------------------------- the editor
def editor_state(entities, dimensions=(), angles=(), links=None, drag=None):
    """What the 3D sketch editor draws: the solved points, a polyline per edge, the rounded corners, what is free, and what is wrong."""
    sketch = parse(entities, dimensions, angles, links)
    solved = solve(sketch, drag=drag, analyse=True)
    message, rows, corners = '', [], []
    if not solved['solved'] and not drag:
        solved['culprits'] = found = culprits(sketch, solved['failed'], budget=1.0)
        message = 'These rules cannot all be met. ' + (f'Take out or change "{found[0]}"' + (f' or "{found[1]}"' if len(found) > 1 else '') if found else '; '.join(solved['failed'][:3]))
    try:
        corners = [{'name': arc['of'], 'at': arc['at'], 'radius': arc['radius'], 'run': samples(arc, 16)} for arc in corner_arcs(sketch, solved['points'])[1]]
        rows = pieces(sketch, solved['points'])
        chain(rows)
    except SketchError as failure:
        message = message or str(failure).split('"): ', 1)[-1]
    runs = {piece['name']: samples(piece) for piece in rows if not piece.get('corner')}
    for name, edge in sketch['edges'].items():      # a corner that does not fit: the edges are still drawn, with sharp corners
        runs.setdefault(name, [solved['points'][p] for p in edge['points']] if not rows else [])
    return {**solved, 'samples': runs, 'corners': corners, 'message': message, 'notes': [*sketch['notes'], *_outside(sketch, solved['points'])],
            'links': {name: {'kind': link['kind'], **_seen(link), 'run': link.get('run') or []} for name, link in sketch['links'].items()}}


def _seen(link):
    shape = link.get('shape') or {}
    return {'is': shape.get('t', 'point'), 'origin': [float(c) for c in link.get('at') or shape.get('origin') or (0, 0, 0)], 'way': [float(c) for c in shape.get('way') or (0, 0, 0)],
            **({'endless': True} if shape.get('t') == 'axis' and not shape.get('ends') else {})}
