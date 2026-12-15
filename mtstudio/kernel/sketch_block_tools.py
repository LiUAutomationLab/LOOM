"""What is done with a sketch block besides placing it (sketch_blocks): a copy written out as plain statements again (explode), and another sketch
read as a block (`derived NAME I U V ...`, audit SK-115)."""
from __future__ import annotations

import math
import re

from mtstudio.kernel.sketch_blocks import RECORD, _renamed, geometry, placing, plain, pole_start, spline_rows

LEVEL = ('horizontal', 'vertical')
SIZED = ('dx', 'dy', 'distance', 'gap', 'between', 'radius', 'diameter', 'arclength', 'pathlength', 'offset', 'major', 'minor')
_INSERTED = re.compile(r'\("(insert [^"]*)"\)$')


def explode(words, where, blocks, dimensions, angles, place):
    """(the plain statements in the place of one copy, how many of the block's rules were left out). They keep the copy's names, so what is sized or
    related by them still is. `place`: where the copy stands in the solved sketch (sketch_blocks.placed). A turned copy loses the rules that say
    level, upright, across and up: they held for the block's own directions."""
    from mtstudio.kernel.sketch import OFFSET_RECORD, _angle_value, _number, length_text
    from mtstudio.kernel.sketch_sizes import SCALED
    name, scale = words[1], place['scale']
    fixed, turn = ['fixed'] if 'fixed' in words[5:] else [], math.radians(place['turn'])
    made = geometry(words[2], blocks, dimensions, angles, where)
    cos, sin = scale * math.cos(turn), scale * math.sin(turn)
    known = {*made['points'], *(row[1] for row, _ in made['statements'] if len(row) > 1 and row[0] not in ('dim', 'ref', RECORD, OFFSET_RECORD))}
    turned, out, lost, seen = abs(place['turn']) > 1e-9, [], 0, set()
    mine = lambda word: f'{name}.{word}' if word in known else word

    def spot(x, y):
        return [length_text(place['u'] + x * cos - y * sin, 9), length_text(place['v'] + x * sin + y * cos, 9)]

    def size(word):
        if abs(scale - 1) < 1e-12:
            return word
        if word[:1] == '#' or SCALED.fullmatch(word):
            base, _, factor = word.partition('*')
            return f'{base}*{float(factor or 1) * scale:.12g}'
        base, _, factor = word.partition('*')      # 6mm*0.5: half a slot's width
        return length_text(_number(base, where) * float(factor or 1) * scale, 9)

    def angle(word):
        return f'{math.degrees(_angle_value(word, angles, where)) + place["turn"]:.12g}' if turned else word

    out.append(' '.join(['point', f'{name}.O', *spot(*made['points']['O']), *fixed]))
    for row, said in made['statements']:
        head, nested = row[0], _INSERTED.search(said)
        if nested:
            if head == RECORD:
                x, y, t, s, _ = placing(nested[1].split(), where, angles)
                out.append(' '.join(['insert', f'{name}.{row[1]}', row[2], *spot(x, y), 'turn', f'{math.degrees(t) + place["turn"]:.12g}', 'scale', f'{s * scale:.12g}', *fixed]))
            continue
        if head in (OFFSET_RECORD, 'fix', 'fixcurve', 'ref'):
            continue
        if head == 'point':
            out.append(' '.join(['point', f'{name}.{row[1]}', *spot(*made['points'][row[1]]), *fixed]))
            continue
        if head == 'dim' and row[1] == 'angle':
            own = not (len(row) > 4 and row[3] in known)
        else:
            own = head in LEVEL or head == 'dim' and row[1] in ('dx', 'dy')
        if turned and own or any(word in ('H', 'V') and word not in known for word in row[1:]):
            lost += 1
            continue
        text = [head, *map(mine, row[1:])]
        if head == 'dim':
            text[1] = row[1]
            if row[1] in SIZED:
                last = row.index('condition') - 1 if 'condition' in row else len(row) - 1
                text[last] = size(row[last])
        elif head == 'circle':
            text[3] = length_text(made['radii'].get(row[1], _number(row[3], where)) * scale, 9)
        elif head == 'ellipse':
            text = [*text[:3], size(row[3]), size(row[4]), angle(row[5] if len(row) > 5 else '0')]
        elif head == 'fillet':
            text[-1] = size(row[-1])
        elif head == 'chamfer':
            for i in range(4 if row[3] in known else 3, len(row)):
                if row[i] != 'angle' and row[i - 1] != 'angle':
                    text[i] = size(row[i])
        elif head == 'spline' and turned and 'handle' in row:      # the kernel fits a spline with handles a little differently once it is turned: its exact curve instead
            exact = [one for one in made['rows'] if one[0] in ('bspline', 'weight') and one[1] == row[1]]
            poles = [label for label in exact[0][pole_start(exact[0]):] if label.startswith(f'{row[1]}.q')]
            out += [' '.join(['point', f'{name}.{label}', *spot(*made['points'][label]), *fixed]) for label in poles]
            out += [' '.join(_renamed(one, name, scale)) for one in exact]
            continue
        elif head == 'text':
            text[3] = size(row[3])
            if 'angle' in row:
                text[row.index('angle') + 1] = angle(row[row.index('angle') + 1])
            elif turned:
                text += ['angle', f'{place["turn"]:.12g}']
        text = ' '.join(text)
        if text not in seen:
            seen.add(text)
            out.append(text)
    return out, lost


# ---------------------------------------------------------------- another sketch, as a block
def from_drawing(name, value):
    """Another sketch as the statement of a block, from what its plane output carries (sketch_datums.drawn), in its own u and v."""
    from mtstudio.kernel.ops.sketch import _world_to_local
    from mtstudio.kernel.sketch_datums import MOST
    drawing = value.get('drawn') if isinstance(value, dict) else None
    if not drawing:
        raise ValueError('that is not the plane of a sketch. Give the sketch\'s own plane output, as in sketch_1.plane')
    if drawing.get('many'):
        raise ValueError(f'that sketch has {drawing["many"]} edges, too many to link ({MOST} at most)')
    if not drawing['edges'] and not drawing['points']:
        raise ValueError('that sketch draws nothing')
    local = _world_to_local(value)
    spots, rows, helps = {label: tuple(local(p))[:2] for label, p in drawing['points'].items()}, [], []

    def add(label, at):
        spots[label] = (at[0], at[1])
        return label
    for label, edge in drawing['edges'].items():
        kind, made = edge['kind'], [label]
        if kind == 'line':
            rows.append(['line', label, *edge['ends']])
        elif kind == 'circle':
            rows += [['circle', label, edge['center'], repr(edge['radius'])], ['dim', 'radius', label, repr(edge['radius'])]]
        elif kind == 'arc':
            a, m, b = spots[edge['ends'][0]], local(edge['middle']), spots[edge['ends'][1]]
            left = (m[0] - a[0]) * (b[1] - m[1]) - (m[1] - a[1]) * (b[0] - m[0]) > 0
            rows.append(['arc', label, edge['center'], *edge['ends'], *([] if left else ['cw'])])
        else:
            pieces, first, before = edge.get('exact') or [], None, None
            if not pieces:
                raise ValueError(f'the curve {label} of that sketch cannot be linked')
            made = [label] if len(pieces) == 1 else [f'{label}.{i}' for i in range(1, len(pieces) + 1)]
            near = lambda at, names: next((n for n in names if n in spots and math.dist(spots[n], at[:2]) < 1e-9), None)
            for i, (one, piece) in enumerate(zip(made, pieces)):
                a, b = piece['poles'][0], piece['poles'][-1]
                start = before or near(a, edge.get('ends', ())) or add(f'{one}.a', a)
                first = first or start
                stop = near(b, [*([first] if i == len(pieces) - 1 else []), *edge.get('ends', ())]) or add(f'{one}.b', b)
                before = stop
                rows += spline_rows(one, piece, start, stop, add)
        if edge.get('construction'):
            helps += made
    if helps:
        rows.append(['construction', *helps])
    points = [f'point {label} {x!r} {y!r} fixed' for label, (x, y) in spots.items() if label != 'O']
    return f'block {name} = ' + ' ; '.join([*points, *(' '.join(row) for row in rows)])


def derived_rows(name, value, rest):
    """What `derived NAME I U V [turn D] [scale S] [fixed]` stands for: the other sketch as a block, and one copy of it."""
    if len(rest) < 2:
        raise ValueError('write derived NAME I U V [turn D] [scale S] [fixed], U V being where the sketch\'s origin lands, as in derived d 0 0mm 0mm fixed')
    return [from_drawing(f'{name}.sketch', value), ' '.join(['insert', name, f'{name}.sketch', *rest])]


def exact_pieces(edge, points, radii):
    """A free curve of a solved sketch as exact pieces in its own u and v, for `derived` to read: [{'poles', 'weights', 'knots', 'mults', 'degree'}]."""
    from mtstudio.kernel.sketch_more import clamped_knots, conic_weight, given_knots
    made = plain({'edges': {edge['name']: edge}}, points, radii)
    spots, out = made['points'], []
    weights = {(row[1], row[2]): float(row[3]) for row in made['rows'] if row[0] == 'weight'}
    for row in made['rows']:
        if row[0] == 'conic':
            out.append({'poles': [spots[n] for n in row[2:5]], 'weights': [1.0, conic_weight(float(row[5])), 1.0], 'knots': [0.0, 1.0], 'mults': [3, 3], 'degree': 2})
        elif row[0] == 'line':
            out.append({'poles': [spots[n] for n in row[2:4]], 'weights': [1.0, 1.0], 'knots': [0.0, 1.0], 'mults': [2, 2], 'degree': 1})
        elif row[0] == 'arc':
            out += _arc_pieces(*(spots[n] for n in row[2:5]), row[5:] == ['cw'])
        elif row[0] == 'bspline':
            degree, at = int(row[3]), pole_start(row)
            inner, names = [float(word) for word in row[5:at]], row[at:]
            knots, mults = given_knots(inner, len(names), degree) if inner else clamped_knots(len(names), degree)
            out.append({'poles': [spots[n] for n in names], 'weights': [weights.get((row[1], n), 1.0) for n in names], 'knots': list(knots), 'mults': list(mults), 'degree': degree})
    return [{**piece, 'poles': [list(p) for p in piece['poles']]} for piece in out]


def _arc_pieces(centre, a, b, cw):
    """An arc as exact curves of at most a quarter turn each."""
    from mtstudio.kernel.sketch import _arc_angles
    start, sweep = _arc_angles(centre, a, b, cw)
    radius, many = math.dist(centre, a), max(1, math.ceil(abs(sweep) / (math.pi / 2) - 1e-9))
    step, out = sweep / many, []
    at = lambda angle, reach: (centre[0] + reach * math.cos(angle), centre[1] + reach * math.sin(angle))
    for i in range(many):
        w = math.cos(step / 2)
        out.append({'poles': [a if i == 0 else at(start + i * step, radius), at(start + (i + 0.5) * step, radius / w), b if i == many - 1 else at(start + (i + 1) * step, radius)],
                    'weights': [1.0, w, 1.0], 'knots': [0.0, 1.0], 'mults': [3, 3], 'degree': 2})
    return out


def exploded_copies(entities, typed, dimensions, angles, places):
    """{the insert statement as typed: the plain statements for it} of every copy in the sketch, for the editor."""
    from mtstudio.kernel.sketch_blocks import definitions
    blocks, out = definitions(entities), {}
    for text, shown in zip(entities, typed):
        words = str(text).split()
        if words[:1] == ['insert'] and words[1] in places:
            out[shown] = explode(words, f'Sketch statement ("{text}")', blocks, list(dimensions or []), list(angles or []), places[words[1]])[0]
    return out
