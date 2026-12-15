"""The shapes that come with LOOM for a sketch (audit SK-030): each one a sketch block (kernel sketch_blocks) with named sizes, drawn about
its base point O. Every shape is fully defined by its sizes, so changing a size in the sketch changes every copy (tests/test_sketch_blocks.py).
"""
from __future__ import annotations


def _lines(*corners, start=1):
    """One closed run of lines through the corners, in order."""
    return [f'line l{i} {a} {b}' for i, (a, b) in enumerate(zip(corners, (*corners[1:], corners[0])), start)]


def _points(**at):
    return [f'point {name} {u}mm {v}mm' for name, (u, v) in at.items()]


def _half(right, left, rules, axis='V'):
    """An outline the same on both sides of an axis: the right-hand corners {name: (u, v)}, their mirror images' names, and what holds the right side."""
    mirrored = {twin: ((-u, v) if axis == 'V' else (u, -v)) for twin, (u, v) in zip(left, right.values())}
    return [*_points(**right, **mirrored), *(f'symmetric {name} {twin} {axis}' for name, twin in zip(right, left)), *rules]


def _quarter(a, b, c, rules):
    """An outline the same on all four sides, from its three upper right corners: rows of points a1..a4, b1..b4, c1..c4 and their rules."""
    signs = ((1, 1), (-1, 1), (-1, -1), (1, -1))
    rows = _points(**{f'{name}{i}': (su * u, sv * v) for name, (u, v) in (('a', a), ('b', b), ('c', c)) for i, (su, sv) in enumerate(signs, 1)})
    for name in 'abc':
        rows += [f'symmetric {name}1 {name}2 V', f'symmetric {name}1 {name}4 H', f'symmetric {name}2 {name}3 H']
    corners = ('a1', 'b1', 'c1', 'c4', 'b4', 'a4', 'a3', 'b3', 'c3', 'c2', 'b2', 'a2')
    return [*rows, *_lines(*corners), *rules]


def _star():
    rows = ['polygon tips O 5 tip_radius 90', 'polygon dips O 5 dip_radius 126', 'construction ' + ' '.join(f'{name}.s{i}' for name in ('tips', 'dips') for i in range(1, 6))]
    return [*rows, *_lines(*(f'{name}.p{i}' for i in range(1, 6) for name in ('tips', 'dips')))]


# name: (title, sizes, statements). A size is in mm.
SHAPES = {
    'star': ('Star', {'tip_radius': 20, 'dip_radius': 8}, _star()),
    'cross': ('Cross', {'width': 40, 'height': 40, 'thick': 10}, _quarter((5, 20), (5, 5), (20, 5), [
        'vertical a1 b1', 'horizontal b1 c1', 'dim dx a2 a1 thick', 'dim dy c4 c1 thick', 'dim dx c2 c1 width', 'dim dy a4 a1 height'])),
    'arrow': ('Arrow', {'length': 50, 'shaft': 8, 'head': 20, 'tip': 18}, [
        *_half({'a': (0, 4), 'b': (32, 4), 'c': (32, 10)}, ('f', 'e', 'd'), ['vertical O a', 'horizontal a b', 'vertical b c'], 'H'), 'point p 50mm 0mm', 'horizontal O p',
        'dim dx O p length', 'dim dy f a shaft', 'dim dy d c head', 'dim dx c p tip', *_lines('a', 'f', 'e', 'd', 'p', 'c', 'b')]),
    'angle_bar': ('L profile', {'width': 40, 'height': 40, 'thick': 4}, [
        *_points(b=(40, 0), c=(40, 4), d=(4, 4), e=(4, 40), f=(0, 40)), *_lines('O', 'b', 'c', 'd', 'e', 'f'), 'horizontal l1', 'vertical l2', 'horizontal l3', 'vertical l4',
        'horizontal l5', 'vertical l6', 'dim dx O b width', 'dim dy O f height', 'dim dy b c thick', 'dim dx f e thick']),
    'tee_bar': ('T profile', {'width': 40, 'height': 40, 'thick': 5}, [
        *_half({'a': (20, 0), 'b': (20, -5), 'c': (2.5, -5), 'd': (2.5, -40)}, ('h', 'g', 'f', 'e'), ['horizontal O a', 'vertical a b', 'horizontal b c', 'vertical c d']),
        *_lines('a', 'h', 'g', 'f', 'e', 'd', 'c', 'b'), 'dim dx h a width', 'dim dy d O height', 'dim dy b a thick', 'dim dx f c thick']),
    'i_beam': ('I profile', {'width': 40, 'height': 60, 'flange': 6, 'web': 4}, [
        *_points(**{f'{name}{i}': (su * u, sv * v) for name, (u, v) in (('a', (20, 30)), ('b', (20, 24)), ('c', (2, 24))) for i, (su, sv) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1)), 1)}),
        *(row for name in 'abc' for row in (f'symmetric {name}1 {name}2 V', f'symmetric {name}1 {name}4 H', f'symmetric {name}2 {name}3 H')),
        *_lines('a1', 'a2', 'b2', 'c2', 'c3', 'b3', 'a3', 'a4', 'b4', 'c4', 'c1', 'b1'), 'vertical a1 b1', 'horizontal b1 c1',
        'dim dx a2 a1 width', 'dim dy a4 a1 height', 'dim dy b1 a1 flange', 'dim dx c2 c1 web']),
    'channel': ('U profile', {'width': 40, 'height': 20, 'thick': 4}, [
        *_half({'a': (20, 0), 'b': (20, 20), 'c': (16, 20), 'd': (16, 4)}, ('h', 'g', 'f', 'e'), ['horizontal O a', 'vertical a b', 'horizontal b c', 'vertical c d']),
        *_lines('a', 'b', 'c', 'd', 'e', 'f', 'g', 'h'), 'dim dx h a width', 'dim dy a b height', 'dim dx c b thick', 'dim dy a d thick']),
    'rounded_rectangle': ('Rounded rectangle', {'width': 40, 'height': 25, 'corner': 5}, [
        'rectangle r centre O width height', *(f'fillet f{i} r.p{i} corner' for i in range(1, 5))]),
    'd_hole': ('D hole', {'bore': 10, 'flat': 3.5}, [
        *_points(p=(-3.57, 3.5), q=(3.57, 3.5)), 'arc round O p q', 'line level q p', 'horizontal level', 'dim diameter round bore', 'dim dy O p flat']),
    'double_d': ('Double D hole', {'bore': 10, 'across': 7}, [
        *_points(a=(3.57, 3.5), b=(-3.57, 3.5), c=(-3.57, -3.5), d=(3.57, -3.5)), 'arc right O d a', 'arc left O b c', 'line top a b', 'line base c d', 'vertical d a',
        'horizontal top', 'horizontal base', 'equal right left', 'dim diameter right bore', 'dim dy d a across']),
    'keyhole': ('Keyhole', {'head': 10, 'neck': 5, 'drop': 12}, [
        *_points(a=(-2.5, 12), b=(2.5, 12), c=(-2.5, 4.33), d=(2.5, 4.33), m=(0, 12)), 'line left c a', 'line right b d', 'arc top m b a', 'arc round O c d', 'vertical left',
        'vertical right', 'horizontal c d', 'horizontal m b', 'dim dy O m drop', 'dim diameter top neck', 'dim diameter round head', 'horizontal m a']),
    'keyway_bore': ('Bore with keyway', {'bore': 20, 'key': 6, 'roof': 12.8}, [
        *_points(a=(3, 9.54), b=(-3, 9.54), c=(3, 12.8), d=(-3, 12.8)), 'arc round O b a', 'line right a c', 'line top c d', 'line left d b', 'horizontal a b', 'vertical right',
        'vertical left', 'horizontal top', 'dim diameter round bore', 'dim dx b a key', 'dim dy O c roof']),
    'tee_slot': ('T slot', {'neck': 10, 'lip': 6, 'head': 18, 'depth': 14}, [
        *_half({'a': (5, 0), 'b': (5, -6), 'c': (9, -6), 'd': (9, -14)}, ('h', 'g', 'f', 'e'), ['horizontal O a', 'vertical a b', 'horizontal b c', 'vertical c d']),
        *_lines('a', 'h', 'g', 'f', 'e', 'd', 'c', 'b'), 'dim dx h a neck', 'dim dy b a lip', 'dim dx f c head', 'dim dy d O depth']),
    'dovetail': ('Dovetail', {'neck': 12, 'base': 20, 'depth': 8}, [
        *_half({'a': (6, 0), 'b': (10, -8)}, ('d', 'c'), ['horizontal O a']), *_lines('a', 'd', 'c', 'b'), 'dim dx d a neck', 'dim dx c b base', 'dim dy b O depth']),
    'teardrop': ('Teardrop hole', {'bore': 10}, [
        *_points(p=(-3.54, 3.54), q=(3.54, 3.54), t=(0, 7.07)), 'arc round O p q', 'line right q t', 'line left t p', 'horizontal p q', 'vertical O t', 'perpendicular right left',
        'tangent round right', 'dim diameter round bore']),
}


def shape(name):
    """{name, title, group, statements: [the block], sizes: [{name, value}]} of one ready shape."""
    title, sizes, rows = SHAPES[name]
    return {'name': name, 'title': title, 'group': 'Ready shapes', 'statements': [f'block {name} = ' + '; '.join(rows)], 'sizes': [{'name': size, 'value': f'{value:g} mm'} for size, value in sizes.items()]}
