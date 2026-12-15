"""Sketch patterns: `pattern NAME linear DU DV COUNT [by DU2 DV2 COUNT2] ITEM... [skip K...]` and `pattern NAME circular CENTRE COUNT [ANGLE] ITEM... [skip K...]`.

SOLIDWORKS' Linear and Circular Sketch Pattern, which every Level 3 practice sheet suggests (practice level 3, 2026-12-10: 3.1 searched
the grammar 28 times for one and stopped; 24 teeth written out are about 100 statements). The items (lines, arcs, circles, points, and
shorthands by their name: a rectangle r, a slot, a polygon) are copied COUNT - 1 times, the original being the first:

  * linear: copy i is moved i x (DU, DV); with `by`, row j of them is moved j x (DU2, DV2) more, and the copy is number j x COUNT + i;
  * circular: copy i is turned about point CENTRE by i x 360/COUNT (a full turn), or spread so the last copy is ANGLE from the first.

`skip` leaves copies out by their number (the original is 0, the first copy 1), and the others keep their names.

The sketch without its patterns is solved first (with the sizes and rules written after the pattern too: a radius given to the original later on
reaches its copies), and each copy is drawn at the moved or turned solved points, as fixed
points with the item's edges between them. The copies are exact, and they follow the original whenever the sketch is rebuilt (a changed
dimension moves the original; the pattern is worked out again from it). The centre of a circular pattern stays one point, shared by the
copies. The sketch origin is copied like any other point an item uses (a circle drawn on O moves with its copy), unless the pattern turns
about it. Copies are named NAME.i.ITEM (teeth.1.t, teeth.1.t.p1 ...).
"""
from __future__ import annotations

import math

MOST = 5000      # copies in one pattern
SHAPES = ('rectangle', 'slot', 'polygon', 'pattern', 'regular', 'eslot', 'earc', 'aerofoil', 'equation', 'offset', 'blend', 'divide', 'text', 'project', 'silhouette', 'intersect', 'include', 'face', 'spun', 'cline', 'xline', 'ray', 'insert', 'derived')
GEOMETRY = ('point', 'line', 'axis', 'arc', 'circle', 'ellipse', 'spline', 'bspline', 'conic', 'fillet', 'chamfer', 'text')
USAGE = ('write pattern NAME linear DU DV COUNT ITEM... (copies DU, DV apart) or pattern NAME circular CENTRE COUNT [ANGLE] ITEM... '
         '(copies turned about point CENTRE, over a full turn unless ANGLE), COUNT counting the original: '
         'pattern teeth linear 6.833mm 0 24 tooth, pattern holes circular O 6 h')


def _apart(rows, number, items):
    """The statements a pattern's original is solved with: all of them but this pattern, the other patterns (unless an item is a copy of theirs) and
    what names something that comes from one of those. `rows`: the sketch's statements as text, `number`: the pattern's place in them."""
    out, left = [], set()
    for at, text in enumerate(rows):
        words = str(text).split()
        if not words:
            out.append('')
            continue
        roots = {word.split('.')[0] for word in words[1:]}
        own = words[0] == 'pattern' and len(words) > 1 and not (at < number and any(item.split('.')[0] == words[1] for item in items))
        if at == number or own or roots & left:
            if len(words) > 1 and (own or at == number or words[0] in GEOMETRY + SHAPES):
                left.add(words[1])
            continue
        out.append(text)
    return out


_SOLVED = {}


def _solved(before, dimensions, angles):
    """(parse, solve) of the statements, the last few remembered: every pattern of a sketch asks for the same original, at each step of a drag."""
    from mtstudio.kernel.sketch import parse, solve
    key = repr((before, dimensions, angles))
    if key not in _SOLVED:
        sketch = parse(before, dimensions, angles)
        made = (sketch.get('aliases', {}), solve(sketch, dimensions, angles=angles))
        while len(_SOLVED) >= 8:
            _SOLVED.pop(next(iter(_SOLVED)), None)
        _SOLVED[key] = made
    return _SOLVED[key]


def rule(tokens, where, dimensions, angles):
    """What a pattern statement says: {name, kind, step, second, count, count2, centre, spread, items, skip}. Lengths in metres, angles in radians."""
    from mtstudio.kernel.sketch import SketchError, _angle_value, _value
    if len(tokens) < 6 or tokens[2] not in ('linear', 'circular'):
        raise SketchError(f'{where}: {USAGE}')
    name, kind, skip, second, count2, centre, spread, du, dv = tokens[1], tokens[2], [], (0.0, 0.0), 1, None, 2 * math.pi, 0.0, 0.0
    try:
        if 'skip' in tokens[6:]:
            at = tokens.index('skip', 6)
            tokens, skip = tokens[:at], [int(word) for word in tokens[at + 1:]]
        if kind == 'linear':
            if len(tokens) < 7:
                raise SketchError(f'{where}: {USAGE}')
            du, dv = _value(tokens[3], dimensions, where), _value(tokens[4], dimensions, where)
            count, items = int(tokens[5]), tokens[6:]
            if items[0] == 'by' and len(items) > 4:
                second, count2, items = (_value(items[1], dimensions, where), _value(items[2], dimensions, where)), int(items[3]), items[4:]
        else:
            centre, count = tokens[3], int(tokens[4])
            items = tokens[5:]
            first = items[0] if items else ''
            if first.startswith('@') or first[:1].isdigit() or first[:1] in '-+.':      # an angle before the items
                spread, items = _angle_value(first, angles, where), items[1:]
    except ValueError:
        raise SketchError(f'{where}: COUNT is a whole number. {USAGE}') from None
    if not (1 <= count and 1 <= count2 and count * count2 <= MOST):
        raise SketchError(f'{where}: a pattern has 1 to {MOST} copies, the original included')
    if not items:
        raise SketchError(f'{where}: name the items to repeat after the count. {USAGE}')
    if count > 1 and kind == 'linear' and abs(du) < 1e-12 and abs(dv) < 1e-12:
        raise SketchError(f'{where}: the step DU, DV is zero, so every copy would lie on the original')
    if count2 > 1 and math.hypot(*second) < 1e-12:
        raise SketchError(f'{where}: the second step is zero, so every row would lie on the first')
    if any(k < 1 for k in skip):      # a number past the last copy is let be: the count may follow a size and come back
        raise SketchError(f'{where}: skip takes the numbers of copies, and 0 is the original. Delete the original to have none')
    return {'name': name, 'kind': kind, 'step': (du, dv), 'second': second, 'count': count, 'count2': count2, 'centre': centre, 'spread': spread, 'items': items, 'skip': frozenset(skip)}


def places(pattern, centre=None):
    """[(copy's number, where it puts a point)], the skipped ones left out. `centre`: where the circular one turns about."""
    out = []
    if pattern['kind'] == 'linear':
        (du, dv), (eu, ev), n = pattern['step'], pattern['second'], pattern['count']
        for k in range(1, n * pattern['count2']):
            if k not in pattern['skip']:
                j, i = divmod(k, n)
                out.append((k, lambda u, v, x=i * du + j * eu, y=i * dv + j * ev: (u + x, v + y)))
        return out
    cu, cv = centre
    spread, count = pattern['spread'], pattern['count']
    step = spread / count if abs(abs(spread) - 2 * math.pi) < 1e-9 else spread / max(count - 1, 1)
    for k in range(1, count):
        if k not in pattern['skip']:
            cos, sin = math.cos(k * step), math.sin(k * step)
            out.append((k, lambda u, v, cos=cos, sin=sin: (cu + (u - cu) * cos - (v - cv) * sin, cv + (u - cu) * sin + (v - cv) * cos)))
    return out


def notes(entities, dimensions, angles, spots, aliases):
    """A word for each pattern whose copies no longer sit where its original is: a rule that ties the original to its own copy moved it."""
    out = []
    for text in entities:
        tokens = str(text).split()
        if not tokens or tokens[0] != 'pattern':
            continue
        pattern = rule(tokens, '', list(dimensions or []), list(angles or []))
        at = lambda name: spots.get(aliases.get(name, name))
        centre = at(pattern['centre']) if pattern['centre'] else None
        for k, move in places(pattern, centre)[:1]:
            head = f'{pattern["name"]}.{k}.'
            if any(name.startswith(head) and (old := at(name[len(head):])) and math.dist(move(*old[:2]), spot[:2]) > 1e-6 for name, spot in spots.items()):
                out.append(f'The copies of pattern {pattern["name"]} do not follow: a rule between the original and one of its copies moved the original. Take that rule out, or put its size in the step')
    return out


def expand(tokens, where, entities, number, dimensions, angles, written):
    """The plain statements a pattern stands for. `entities`: the sketch's statements as written, this one at index `number`; `written`: the
    statements ahead of it written out (shorthands as their plain statements)."""
    from mtstudio.kernel.sketch import ORIGIN, SketchError, no_point
    dimensions, angles = list(dimensions or []), list(angles or [])
    pattern = rule(tokens, where, dimensions, angles)
    name, kind, count, items, centre = (pattern[key] for key in ('name', 'kind', 'count', 'items', 'centre'))
    try:
        aliases, solved = _solved(_apart(entities, number, items), dimensions, angles)
    except SketchError:      # something written later is wrong: it is said where it stands, not here
        aliases, solved = _solved(list(entities[:number]), dimensions, angles)
    spots, radii = solved['points'], solved.get('radii', {})

    def spot(point):
        found = spots.get(aliases.get(point, point))
        if found is None:
            raise no_point(point, where, spots, before=' before the pattern')
        return found

    def owned(statement_name):
        return any(statement_name == item or statement_name.startswith(item + '.') for item in items)

    mine = [row for row in written if row[0] in GEOMETRY and len(row) > 1 and owned(row[1])]
    for item in items:
        if not any(row[1] == item or row[1].startswith(item + '.') for row in mine):
            raise SketchError(f'{where}: there is no line, arc, circle, point or shape {item} before the pattern (items are named by their own name)')
    made_by_corner = {row[1] for row in mine if row[0] in ('fillet', 'chamfer')}
    known = set(spots) | set(aliases)
    copied = [row[1] for row in mine if row[0] == 'point']
    shared = {centre}
    if kind == 'circular' and math.hypot(*spot(centre)) < 1e-12:      # turned about the origin, under whatever name: it stays where it is
        shared.add(ORIGIN)
    for row in mine:      # points an item's edges use: copied with it, except a point the pattern turns about
        for token in row[2:3] if row[0] == 'text' else row[2:]:      # a text uses its place; its options are words
            if token in known and token not in copied and token not in shared and not any(token.startswith(f + '.') for f in made_by_corner):
                copied.append(token)
    renamed = {**{row[1]: row[1] for row in mine}, **{point: point for point in copied}}

    if count * pattern['count2'] == 1:      # a count that follows a size may come down to the original alone (MT review Q12)
        return []
    out = []
    later = [row for text in entities[number + 1:] if (row := str(text).split()) and row[0] == 'construction']
    helpers = [edge for row in [*written, *later] if row[0] == 'construction' for edge in row[1:] if edge in renamed]
    for i, move in places(pattern, spot(centre) if centre else None):
        new = {old: f'{name}.{i}.{old}' for old in renamed}
        for point in copied:
            u, v = move(*spot(point))
            out.append(f'point {new[point]} {u!r} {v!r} fixed')
        for row in mine:
            if row[0] == 'point':
                continue
            if row[0] == 'text':
                out.append(_text_copy(row, new, move, dimensions, angles, where))
                continue
            words = [new.get(token, token) if index > 0 else token for index, token in enumerate(row)]
            if row[0] == 'circle' and len(row) == 4 and row[1] in radii:      # circle NAME C R: the solved radius, so a dimensioned one copies exactly
                words[3] = repr(radii[row[1]])
            if row[0] == 'conic' and row[1] in solved.get('rhos', {}):      # a piece of an elliptical arc, as it is after the solve
                words[5] = repr(solved['rhos'][row[1]])
            out.append(' '.join(words))
            if row[0] == 'circle' and len(row) == 4:      # its size is the original's: not one more thing left free (audit SK-047)
                out.append(f'fixcurve {words[1]}')
        if helpers:
            out.append('construction ' + ' '.join(new[edge] for edge in helpers))
    return out


def _text_copy(row, new, move, dimensions, angles, where):
    """A text moved or turned with its copy (audit SK-133): its place, and how far it is turned. One that runs along a curve needs that curve copied too."""
    from mtstudio.kernel.sketch import SketchError, _angle_value
    words = [row[0], new[row[1]], new.get(row[2], row[2]), *row[3:]]
    options = words[5:]
    if 'path' in options:
        at = 6 + options.index('path')
        if words[at] not in new:
            raise SketchError(f'{where}: text {row[1]} runs along {words[at]}: name {words[at]} in the pattern too, so each copy has its own')
        words[at] = new[words[at]]
        return ' '.join(words)
    (au, av), (bu, bv) = move(0.0, 0.0), move(1.0, 0.0)
    turn = math.degrees(math.atan2(bv - av, bu - au))
    if abs(turn) > 1e-12:
        if 'angle' in options:
            at = 6 + options.index('angle')
            words[at] = repr(math.degrees(_angle_value(words[at], angles, where)) + turn)
        else:
            words += ['angle', repr(turn)]
    return ' '.join(words)
