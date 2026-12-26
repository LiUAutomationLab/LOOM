"""The sketch language's statements, written once: what each form takes, what it means and what it makes.

Everything that has to know the language reads it from here instead of keeping its own copy:
- the parser checks a statement's shape against its forms before it reads it (`check`), and says the usage when none fits;
- the harness offers models the forms marked `menu` as JSON items, with their fields, writer and name checks made from the form
  (mtstudio/harness/class_schema.py), so a new statement or form reaches models without a second list;
- the language reference is written from it (`reference`, tools/gen_sketch_reference.py).

A form is a pattern of words (docs/sketching/AUTOCAD_SKETCH_COMPARISON_2026-12-05.md, "One grammar, not a second menu"):

    arc name:new centre:point from:point to:point [cw]

- `word`              a literal word that must be there (`through`, `every`);
- `field:type`        a value; type is one of new (a name it makes), point, edge (a name made before), length, angle (degrees, or @i),
                      number, int, text (a "quoted" string) or a|b|c (one of the words);
- `field:type...`     one or more of them (`field:type{3}...` at least three);
- `[...]`             optional: a flag word (`[cw]`), a value (`[angle:angle]`) or a word with its value (`[degree degree:int]`);
- `...`               anything more (options the statement reads itself).

A form's `menu` names the item it is offered as; `group` ('rule' or 'dim') offers it inside the one rule or dim item. `parts` are
the names the statement makes besides its own (NAME.p1 ...), `ends` the two fields an outline joins at, `after` a statement the
menu item adds when a field is given (an arc's radius), `meaning` the one line said to people and models. A statement with no form
offered says why in `not_offered`.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

NAME = re.compile(r'^[A-Za-z_][A-Za-z0-9_.]*$')
VALUE = re.compile(r'^[-+]?(\d|\.\d|#|@)')        # a number with or without a unit, #i (a model dimension) or @i (a model angle)
WHOLE = re.compile(r'^\d+$')


@dataclass
class Slot:
    kind: str                    # 'word', 'value', 'flag', 'keyed' (an optional word and its value), 'group' (optional words), 'rest'
    name: str = ''
    type: str = ''
    word: str = ''
    optional: bool = False
    many: int = 0                # 0: one; n: a list of at least n
    inner: list = field(default_factory=list)    # an optional group's own slots (all of them or none)


@dataclass
class Form:
    head: str
    pattern: str
    meaning: str
    menu: str | None = None
    group: str | None = None
    parts: object = ()           # names it makes as NAME.part: a tuple, or a function of the item
    ends: tuple = ()             # the fields an outline joins at (a list field: its first and last)
    after: dict = field(default_factory=dict)      # {field: (type, 'statement with {name} and {field}')}
    slots: list = field(default_factory=list)


def _one(body: str, optional: bool) -> Slot:
    if body == '...':
        return Slot('rest', optional=True)
    if ':' in body:
        name, type_ = body.split(':', 1)
        many = 0
        if type_.endswith('...'):
            type_, many = type_[:-3], 1
            found = re.fullmatch(r'(.*)\{(\d+)\}', type_)
            if found:
                type_, many = found.group(1), int(found.group(2))
        return Slot('value', name, type_, optional=optional, many=many)
    if '|' in body:                                      # [inscribed|circumscribed|flats]: a choice of words, its field named by its first
        return Slot('value', body.split('|')[0] if not optional else 'mode', body, optional=optional)
    return Slot('flag' if optional else 'word', body, word=body, optional=optional)


def _slots(pattern: str) -> list[Slot]:
    out = []
    for token in re.findall(r'\[[^\]]+\]|\S+', pattern)[1:]:
        optional = token.startswith('[')
        words = (token[1:-1] if optional else token).split()
        if optional and len(words) > 1:                  # [degree degree:int], [near u:length v:length]: all of it or none
            inner = [_one(word, False) for word in words]
            keyed = len(inner) == 2 and inner[0].kind == 'word' and inner[1].kind == 'value'
            out.append(Slot('keyed' if keyed else 'group', inner[1].name if keyed else words[0], inner[1].type if keyed else '', words[0],
                            optional=True, many=0) if keyed else Slot('group', words[0], '', words[0], optional=True))
            out[-1].inner = inner
        else:
            out.append(_one(words[0], optional))
    return out


PLACE = '<missing>'      # a placeholder word (one_missing): it fits any slot


def _fits(slot: Slot, token: str) -> bool:
    if token == PLACE:
        return True
    if slot.kind in ('word', 'flag'):
        return token == slot.word
    t = slot.type
    if t in ('new', 'point', 'edge'):
        return bool(NAME.match(token))
    if t in ('length', 'angle', 'number'):
        return bool(VALUE.match(token)) or bool(re.fullmatch(r'[A-Za-z_]\w*\*[-+]?[\d.]+', token))
    if t == 'int':
        return bool(WHOLE.match(token)) or bool(re.fullmatch(r'%\d+', token))   # %i: an entry of the counts list (a count from an Integer parameter)
    if t == 'text':
        return token.startswith('"')
    if '|' in t:
        return token in t.split('|')
    return True                                          # 'any'


def _match(slots: list[Slot], tokens: list[str]) -> bool:
    if not slots:
        return not tokens
    slot, rest = slots[0], slots[1:]
    if slot.kind == 'rest':
        return True
    if slot.kind in ('keyed', 'group'):
        size = len(slot.inner)       # a group with a list in it ([knots k:number...]) takes as many words as fit, then fewer
        sizes = range(len(tokens), size - 1, -1) if any(inner.many for inner in slot.inner) else [size]
        if any(len(tokens) >= n and _match(slot.inner, tokens[:n]) and _match(rest, tokens[n:]) for n in sizes):
            return True
        return _match(rest, tokens)
    if slot.many:
        for count in range(len(tokens), slot.many - 1, -1):     # as many as fit, then fewer
            if all(_fits(slot, token) for token in tokens[:count]) and _match(rest, tokens[count:]):
                return True
        return slot.optional and _match(rest, tokens)
    if tokens and _fits(slot, tokens[0]) and _match(rest, tokens[1:]):
        return True
    return slot.optional and _match(rest, tokens)


def _assign(slots: list[Slot], tokens: list[str]) -> list | None:
    """As _match, and which slot each word filled: [(slot, word), ...], or None when the words fit no way."""
    if not slots:
        return [] if not tokens else None
    slot, rest = slots[0], slots[1:]
    if slot.kind == 'rest':
        return [(slot, token) for token in tokens]
    if slot.kind in ('keyed', 'group'):
        size = len(slot.inner)
        sizes = range(len(tokens), size - 1, -1) if any(inner.many for inner in slot.inner) else [size]
        for n in sizes:
            if len(tokens) >= n:
                inner, after = _assign(slot.inner, tokens[:n]), _assign(rest, tokens[n:])
                if inner is not None and after is not None:
                    return inner + after
        return _assign(rest, tokens)
    if slot.many:
        for count in range(len(tokens), slot.many - 1, -1):
            if all(_fits(slot, token) for token in tokens[:count]):
                after = _assign(rest, tokens[count:])
                if after is not None:
                    return [(slot, token) for token in tokens[:count]] + after
        return _assign(rest, tokens) if slot.optional else None
    if tokens and _fits(slot, tokens[0]):
        after = _assign(rest, tokens[1:])
        if after is not None:
            return [(slot, tokens[0])] + after
    return _assign(rest, tokens) if slot.optional else None


BARE = re.compile(r'^[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?$')


def bare_lengths(tokens: list[str]) -> list[str]:
    """The lengths of a statement written as bare numbers of 1 or more (metres in MT, so 4 is 4 m: millimetres written without their
    unit), by the slot each fills: a polygon's side count or a spline degree is not a length. A bare 0.035 stays (the skills' examples
    write metres so). Empty when the statement fits no form (the parser says that) or every length has a unit or is under 1 m."""
    for form in BY_HEAD.get(tokens[0] if tokens else '', []):
        filled = _assign(form.slots, tokens[1:])
        if filled is not None:
            return [token for slot, token in filled if slot.kind == 'value' and slot.type == 'length' and BARE.match(token) and abs(float(token)) >= 1]
    return []


def _form(head, pattern, meaning, **extra) -> Form:
    form = Form(head, f'{head} {pattern}'.strip(), meaning, **extra)
    form.slots = _slots(form.pattern)
    return form


def _offset_parts(item):
    count = len(item.get('edges') or [])
    return [*(f'e{i}' for i in range(1, count + 1)), *(f'q{i}' for i in range(count + 1))]


def _polygon_parts(item):
    sides = int(item.get('sides') or 0)
    return [*(f'p{i}' for i in range(1, sides + 1)), *(f's{i}' for i in range(1, sides + 1))]


F = _form
FORMS = [
    # ---- points and edges
    F('point', 'name:new u:length v:length [fixed]', 'a point at u, v on the plane; fixed: the solver does not move it', menu='point'),
    F('line', 'name:new from:point to:point', 'a straight edge between two points', menu='line', ends=('from', 'to')),
    F('line', 'name:new midpoint middle:point end:point', 'a line from its middle point M to one end E, as far the other way'),
    F('line', 'name:new u1:length v1:length u2:length v2:length', 'a straight edge between two places given as coordinates; its ends are '
      'NAME.a and NAME.b', parts=('a', 'b')),
    F('line', 'name:new from:point u2:length v2:length', 'a straight edge from a point to a place; the far end is NAME.b', parts=('b',)),
    F('line', 'name:new u1:length v1:length to:point', 'a straight edge from a place to a point; the near end is NAME.a', parts=('a',)),
    F('axis', 'name:new from:point to:point', 'a centre line, not part of the outline: the axis a Revolve turns about (the sketch gives it as its axis)', menu='axis'),
    F('arc', 'name:new centre:point from:point to:point [cw]', 'an arc about centre from one point to the other, counter-clockwise unless cw; '
      'radius holds its size while tangents move its ends', menu='arc', ends=('from', 'to'),
      after={'radius': ('length', 'dim radius {name} {radius}')}),
    F('arc', 'name:new through from:point through:point to:point', 'an arc from one point through a second to a third (its centre is worked out)',
      menu='arc3', ends=('from', 'to'), parts=('c',)),
    F('arc', 'name:new tangent edge:edge from:point to:point', 'an arc leaving the end P of line or arc E along it, to Q'),
    F('circle', 'name:new centre:point radius:length', 'a full circle', menu='circle'),
    F('circle', 'name:new centre:point dia diameter:length', 'a full circle given by its diameter, as a drawing gives it (Ø)'),
    F('circle', 'name:new through through:point{3}...', 'a full circle through three points', menu='circle3', parts=('c',)),
    F('circle', 'name:new diameter a:point b:point', 'a circle whose diameter runs from P to Q'),
    F('circle', 'name:new tangent a:edge b:edge third:edge [near u:length v:length]', 'a circle touching three lines or circles'),
    F('circle', 'name:new tangent a:edge b:edge radius:length [near u:length v:length]', 'a circle of radius R touching two lines or circles'),
    F('ellipse', 'name:new centre:point major:length minor:length [angle:angle]',
      'a full ellipse: half-axis major along angle (degrees from u, default 0), minor across it', menu='ellipse'),
    F('earc', 'name:new centre:point major:length minor:length angle:angle start:angle end:angle',
      'part of an ellipse from parameter angle start counter-clockwise to end (exact conic pieces NAME.k1 ..., ends NAME.p0 and NAME.pN)'),
    F('earc', 'name:new centre:point major:length minor:length angle:angle from:point to:point',
      'part of an ellipse counter-clockwise from one point to another: both stay on the ellipse NAME.e, so sizes and relations drive the arc'),
    F('spline', 'name:new through:point{2}... ...', 'one smooth curve through the named points in order; its first and last points are its ends, '
      'like the ends of a line (the curved run of a turned outline). After the points: handle P D [pull W], the direction D it leaves point P in and how long that handle is', menu='spline', ends=('through',)),
    F('bspline', 'name:new [degree degree:int] [knots knots:number...] control:point{2}...', 'a smooth curve pulled towards control points; it passes through the '
      'first and last only (they are its ends)', menu='bspline', ends=('control',)),
    F('weight', 'edge:edge control:point value:number', 'how hard bspline edge is pulled towards its control point (1 is plain, above 1 '
      'harder, below 1 less): a rational spline'),
    F('conic', 'name:new from:point apex:point to:point rho:number', 'a conic from one point to another whose end tangents meet at apex; '
      'rho 0.5 parabola, below it elliptical, above it hyperbolic', menu='conic', ends=('from', 'to')),
    F('text', 'name:new at:point height:length words:text ...', 'letters with capitals height tall on a baseline from a point; path E [reverse] [at V]: along a curve, '
      'align both spread over it; font "Single line": strokes for engraving; {size} in the words is a named size'),
    F('equation', 'name:new t0:number t1:number count:int x:text [y:text] ...', 'a curve x(t), y(t) for t from t0 to t1, through count points'),
    F('aerofoil', 'name:new at:point code:any chord:length ...', 'a NACA wing section of the given chord (options: angle, flip, pivot, tol)'),
    F('canvas', 'name:new image:text u:length v:length width:length height:length ...', 'a picture under the drawing to trace (the solver ignores it)'),
    # ---- shapes that write out several statements
    F('rectangle', 'name:new corner:point width:length height:length [round round:length] [chamfer chamfer:length]',
      'a rectangle from a corner point, width along u and height along v', menu='rectangle',
      parts=('p1', 'p2', 'p3', 'p4', 's1', 's2', 's3', 's4')),
    F('rectangle', 'name:new a:point b:point [round round:length] [chamfer chamfer:length]', 'a rectangle between two opposite corner points'),
    F('rectangle', 'name:new centre centre:point b:point [round round:length] [chamfer chamfer:length]', 'a rectangle about its centre, to corner Q'),
    F('rectangle', 'name:new centre centre:point width:length height:length [round round:length] [chamfer chamfer:length]', 'a rectangle about its centre'),
    F('rectangle', 'name:new centre u:length v:length width:length height:length [round round:length] [chamfer chamfer:length]',
      'a rectangle about the centre (u, v) given as coordinates'),
    F('rectangle', 'name:new rotated a:point b:point far:point', 'a turned rectangle: side P Q, and a point R on the far side'),
    F('rectangle', 'name:new rotated a:point b:point height:length', 'a turned rectangle: side P Q and its height'),
    F('slot', 'name:new centre1:point centre2:point width:length', 'a straight slot round two centres', menu='slot',
      parts=('l1', 'l2', 'k1', 'k2', 'c')),
    F('slot', 'name:new centre middle:point end:point width:length', 'a slot from its middle to one end centre'),
    F('slot', 'name:new overall a:point b:point width:length', 'a slot from tip to tip'),
    F('slot', 'name:new arc centre:point a:point b:point width:length [cw]', 'a curved slot along an arc'),
    F('slot', 'name:new threepoint a:point middle:point b:point width:length', 'a curved slot along an arc through three points'),
    F('eslot', 'name:new centre1:point centre2:point width:length reach:length', 'a slot with half-ellipse ends'),
    F('polygon', 'name:new centre:point sides:int radius:length [inscribed|circumscribed|flats] [turn:angle] [free]',
      'a regular polygon, radius to the corners', menu='polygon', parts=_polygon_parts),
    F('polygon', 'name:new edge a:point b:point sides:int', 'a regular polygon on side P Q'),
    F('regular', 'name:new lines:edge{3}...', 'the lines given made a regular polygon'),
    F('offset', 'name:new distance:length edges:edge... ...', 'copies of the edges distance to their left (negative: right; a closed outline: '
      'outward), named name.e1, name.e2 ... in order, corners name.q0, name.q1 ... (a wall of even thickness)', menu='offset', parts=_offset_parts),
    F('pattern', 'name:new linear du:length dv:length count:int by du2:length dv2:length count2:int items:edge... [skip copies:int...]', 'a grid: count copies each '
      'du, dv on, and count2 rows of them each du2, dv2 on; copy i of row j is number j x count + i'),
    F('pattern', 'name:new linear du:length dv:length count:int items:edge... [skip copies:int...]', 'count copies of the items in all (the items themselves first), '
      'each du, dv on from the last (Linear Sketch Pattern); copies are named name.1.item, name.2.item ...; skip leaves out the copies of those numbers; count may be %0, an entry of the '
      'counts list, to follow an Integer parameter', menu='pattern'),
    F('pattern', 'name:new circular centre:point count:int items:edge... [skip copies:int...]', 'count copies of the items in all turned evenly about point centre '
      'over a full turn (Circular Sketch Pattern); the centre stays one point'),
    F('pattern', 'name:new circular centre:point count:int angle:angle items:edge... [skip copies:int...]', 'count copies of the items in all, the last turned '
      'angle from the first about point centre'),
    F('divide', 'name:new edge:edge count:int', 'points dividing a line, arc, circle or curve into equal pieces'),
    F('divide', 'name:new edge:edge every spacing:length', 'points every spacing along an edge'),
    F('blend', 'name:new a:edge b:edge [level:any]', 'a curve that fills the gap between the ends of two curves smoothly (g2, g3 or g4 for smoother)'),
    F('cline', 'name:new ...', 'a construction line (through two points, level, upright, at an angle, parallel, square, offset, tangent, bisecting)'),
    F('xline', 'name:new ...', 'a construction line drawn without ends'),
    F('ray', 'name:new ...', 'a construction line from its first point on past its second, without a far end (the forms of cline)'),
    # ---- corners
    F('fillet', 'name:new a:edge b:edge radius:length', 'round the corner where edges a and b meet', menu='fillet', parts=('t1', 't2', 'c')),
    F('fillet', 'name:new corner:point radius:length', 'round the corner at a point'),
    F('chamfer', 'name:new a:edge b:edge size:length ...', 'cut the corner where edges a and b meet with a straight line'),
    F('chamfer', 'name:new corner:point size:length ...', 'cut the corner at a point'),
    F('construction', 'edges:edge...', 'the named edges guide the solver but are not part of the outline', menu='construction'),
    F('infinite', 'edges:edge...', 'construction lines drawn without ends'),
    F('oneway', 'edges:edge...', 'construction lines drawn from their first point on past their second, without a far end'),
    F('region', 'u:length v:length [left left:edge...] [right right:edge...]', 'the profile is the closed region of crossing curves around u, v; left '
      'and right name the edges round it, by the side of each it lies on as that edge runs (inside a circle is left): they say which '
      'region it is when sizes change, and u, v only choose between two that fit them alike; the editor writes them'),
    F('fixcurve', 'edge:edge', 'a curve held where it is'),
    # ---- blocks: a group of shapes used many times (kernel/sketch_blocks.py)
    F('block', 'name:new = ...', 'a group of shapes with a name: the statements after = are parted by ;, and O is its base point. It draws nothing until it is inserted, and a '
      'change to it changes every copy: block link = point b 40mm 0mm; line bar O b; circle pin O 3mm'),
    F('insert', 'name:new block:edge u:length v:length [turn turn:angle] [scale scale:number] [fixed]', 'one rigid copy of a block, its base point NAME.O at u, v; its shapes '
      'are NAME.bar, NAME.b. Rules and sizes move and turn it and never bend it; fixed: it stays where it is put', parts=('O',)),
    # ---- a sketch with references (written out as fixed geometry before the sketch is read: kernel/ops/sketch.reference_statements)
    # was: what each name stood for (kernel/sketch_links), written by the editor, so names stay on their edges when the solid changes
    F('project', 'name:new reference:int [profile] [only names:any...] [was edges:any...]', 'the outline of reference solid I seen square onto the sketch plane (visible edges '
      'and silhouettes); construction unless profile'),
    F('silhouette', 'name:new reference:int [outer] [profile] [only names:any...] [was edges:any...]', 'as project, with the hidden edges too; outer: only the outline and the '
      'through holes; construction unless profile'),
    F('intersect', 'name:new reference:int [profile] [only names:any...] [was edges:any...]', 'where the sketch plane cuts reference solid I; construction unless profile'),
    F('include', 'name:new reference:int [profile] [only names:any...] [was edges:any...]', 'every edge of reference solid I, flattened straight onto the sketch plane; '
      'construction unless profile'),
    F('face', 'name:new reference:int [profile] [only names:any...] [was edges:any...]', 'the edges of reference solid I that lie in the sketch plane: the outline of the face the '
      'sketch is on, exact lines and arcs that follow the solid (Convert Entities); construction unless profile'),
    F('sketch', 'name:new sketch:int [profile] [only names:any...]', 'the lines, arcs and points of another sketch (entry I of sketches, its plane output), under '
      'NAME and the names they have there; construction unless profile'),
    F('derived', 'name:new sketch:int u:length v:length [turn turn:angle] [scale scale:number] [fixed]', 'a linked copy of a whole sketch (entry I of sketches, its plane '
      'output) on this plane, in its own u and v, its origin at u, v: rigid, as a block, and it follows its source; its shapes are NAME.l1 ...'),
    F('curve', 'name:new curve:int [profile] [only names:any...] [was edges:any...]', 'curve I of curves seen square onto the sketch plane; construction unless profile'),
    F('pierce', 'name:new curve:int', 'the points NAME.p1 ... where curve I of curves goes through the sketch plane, in the order the curve runs'),
    F('datum', 'name:new axis:int [profile]', 'axis or line I of axes as the line NAME.e1 through NAME.p1 and NAME.p2 (NAME.p1 alone when it stands square on the plane)'),
    F('spot', 'name:new point:int', 'point I of marks dropped square onto the sketch plane, as NAME.p1'),
    F('spun', 'name:new reference:int axis:edge [profile] [was edges:any...]', 'the outline reference solid I sweeps spinning about line axis of this sketch '
      '(as fixed points joined by lines); construction unless profile'),
    # ---- rules: offered as the one `rule` item
    F('tangent', 'a:edge b:edge', 'a line and a curve, or two curves, touch without crossing (the solver moves free points)', menu='tangent', group='rule'),
    F('tangent', 'a:edge b:edge inside', 'two circles or arcs touch, one inside the other, however they are drawn', group='rule'),
    F('tangent', 'a:edge b:edge outside', 'two circles or arcs touch from outside each other, however they are drawn', group='rule'),
    F('tangent', 'a:edge b:edge at:point', 'edges a and b touch at point at', group='rule'),
    F('horizontal', 'a:edge', 'a line level with the first axis', group='rule'),
    F('horizontal', 'a:point b:point', 'two points level with the first axis', group='rule'),
    F('vertical', 'a:edge', 'a line upright along the second axis', group='rule'),
    F('vertical', 'a:point b:point', 'two points upright along the second axis', group='rule'),
    F('parallel', 'a:edge b:edge', 'two lines run the same way', group='rule'),
    F('perpendicular', 'a:edge b:edge', 'two lines meet at a right angle, or a line meets a curve square to it (a circle: through its centre)', group='rule'),
    F('equal', 'a:edge b:edge more:edge...', 'lines of one length, circles and arcs of one radius, or ellipses of one size', group='rule'),
    F('equal', 'a:edge b:edge', 'two lines of one length, two circles or arcs of one radius, or two ellipses of one size', group='rule'),
    F('collinear', 'a:edge b:edge', 'two lines on one straight line', group='rule'),
    F('equallength', 'a:edge b:edge more:edge...', 'lines, arcs, circles and other curves of one length along them (Equal curve length)', group='rule'),
    F('equallength', 'a:edge b:edge', 'a line or curve as long along it as another (Equal curve length)', group='rule'),
    F('concentric', 'a:edge b:edge', 'two circles, arcs or ellipses about one centre', group='rule'),
    F('coincident', 'a:point b:point', 'two points are one', group='rule'),
    F('midpoint', 'a:point b:edge', 'point a halfway along line b (or along arc or spline b)', group='rule'),
    F('midpoint', 'a:point b:point line:point', 'point a halfway between two points', group='rule'),
    F('online', 'a:point b:edge', 'point a lies on edge b (its line, circle or curve)', group='rule'),
    F('symmetric', 'a:edge b:edge line:edge', 'points or edges a and b mirror images in line', group='rule'),
    F('fix', 'a:point', 'point a does not move', group='rule'),
    F('bisect', 'a:edge b:edge line:edge', 'line a halves the angle between lines b and line'),
    F('along', 'a:point b:edge share:number', 'point a is share of the way along edge b (0 to 1)'),
    F('smooth', 'a:edge b:edge', 'two curves that share an end leave it the same way (G1)'),
    F('curvature', 'a:edge b:edge', 'two curves that share an end with the same tangent and curvature (G2)'),
    F('flow', 'a:edge b:edge', 'two curves that share an end with the same curvature, changing at the same rate (G3)'),
    # ---- dimensions: offered as the one `dim` item (the measure is the word after dim); ref is a dim without its value
    F('dim', 'distance a:point b:point value:length', 'the distance between two points', group='dim'),
    F('dim', 'dx a:point b:point value:length', 'b is value along u from a', group='dim'),
    F('dim', 'dy a:point b:point value:length', 'b is value along v from a', group='dim'),
    F('dim', 'gap a:point b:edge value:length', 'point a is value from the line through b, square to it', group='dim'),
    F('dim', 'gap a:point b:edge value:length condition ...', 'the same to the near (min) or far (max) side of the circle or arc centred on a: condition min K'),
    F('dim', 'radius a:edge value:length', 'the radius of a circle or arc', group='dim'),
    F('dim', 'diameter a:edge value:length', 'the diameter of a circle or arc', group='dim'),
    F('dim', 'angle a:edge value:angle', 'line a is value degrees from the first axis', group='dim'),
    F('dim', 'angle a:edge b:edge value:angle', 'line b is value degrees from line a', group='dim'),
    F('dim', 'angle a:edge value:angle ahead', 'the same, and the line runs that way and not the other, however the drawing stands'),
    F('dim', 'angle a:edge b:edge value:angle ahead', 'the same, and line b runs that way and not the other, however the drawing stands'),
    F('dim', 'angle a:edge value:angle back', 'as above, measured to the line\'s other way: from its second point to its first'),
    F('dim', 'angle a:edge b:edge value:angle back', 'as above, measured to the other way of line b: from its second point to its first'),
    F('dim', 'arclength a:edge value:length', 'the length round arc a', group='dim'),
    F('dim', 'corner a:edge b:edge value:angle', 'the angle inside the corner where two lines meet'),
    F('dim', 'anglepts a:point at:point b:point value:angle', 'the angle at a point from the ray to a round to the ray to b'),
    F('dim', 'between a:edge b:edge value:length', 'the distance between two lines'),
    F('dim', 'distance a:point b:point value:length condition ...', 'the distance to the near (min) or far (max) side of a circle or arc '
      'centred on a or b: condition min K [max L] (audit SK-010)'),
    F('dim', 'arcangle a:edge value:angle', 'the angle an arc sweeps'),
    F('dim', 'pathlength a:edge more:edge... value:length', 'the lengths along lines, arcs, circles and splines add up to value (a path; audit SK-057)'),
    F('dim', 'pathlength a:edge value:length', 'the length along one line, arc, circle or spline (audit SK-057)'),
    F('dim', 'doubleangle a:edge line:edge value:angle', 'line a and its mirror image in centre line line are value apart (twice the angle; audit SK-057)'),
    F('dim', 'offset a:edge b:edge value:length', 'the radii of two circles or arcs differ by value'),
    F('dim', 'major a:edge value:length', 'an ellipse\'s long half-axis'),
    F('dim', 'minor a:edge value:length', 'an ellipse\'s short half-axis'),
    F('ref', '...', 'a dim statement without its value: it measures, it does not shape'),
]

NOT_OFFERED = {
    'text': 'letters are a feature of their own (TextProfile)', 'canvas': 'a picture to trace, for people', 'region': 'outlines are drawn closed instead',
    'infinite': 'drawing only', 'ref': 'measures, does not shape', 'cline': 'axis and construction cover it', 'xline': 'as cline', 'ray': 'as cline', 'oneway': 'drawing only',
    'divide': 'points for people to snap to', 'equation': 'spline through points instead', 'aerofoil': 'a wing section: its own class',
    'regular': 'polygon covers it', 'blend': 'spline covers it', 'eslot': 'slot covers the common case', 'earc': 'ellipse and conic cover it',
    'chamfer': 'the solid Chamfer class is the usual route', 'bisect': 'rare', 'along': 'rare', 'smooth': 'tangent covers it',
    'curvature': 'G2: rare in parts', 'flow': 'G3: for styled surfaces', 'fixcurve': 'the editor writes it',
    'weight': 'a fine shaping control: bspline control points are enough for models',
    'face': 'needs a sketch with a references list (a solid to read)', 'project': 'as face', 'silhouette': 'as face',
    'intersect': 'as face', 'include': 'as face', 'spun': 'as face',
    'sketch': 'needs a sketches list (the planes of other sketches)', 'derived': 'as sketch',
    'block': 'its statements are text inside a statement: write it in MT', 'insert': 'as block', 'curve': 'needs a curves list', 'pierce': 'as curve', 'datum': 'needs an axes list', 'spot': 'needs a marks list',
}

BY_HEAD: dict[str, list[Form]] = {}
for _f in FORMS:
    BY_HEAD.setdefault(_f.head, []).append(_f)


def usage(head: str) -> str:
    return '; or '.join(form.pattern for form in BY_HEAD.get(head, []))


def fits(tokens: list[str]) -> Form | None:
    """The first form of the statement's word that the tokens fit, or None (also None for a word the grammar does not know)."""
    return next((form for form in BY_HEAD.get(tokens[0], []) if _match(form.slots, tokens[1:])), None) if tokens else None


SAMPLE = {'length': '20mm', 'angle': '30', 'number': '0.5', 'int': '3', 'text': '"A"', 'any': '1'}


def example(form: Form) -> str:
    """A line written in the form with made-up names and values (`line l1 a b`): what to write, not the pattern's slot labels, which
    models copy as words (`line l1 from a to b`). Only the slots it must have; options are left out."""
    words, points, edges = [form.head], iter('abcdefghjk'), iter(f'e{i}' for i in range(1, 10))
    for slot in form.slots:
        if slot.optional or slot.kind == 'rest':
            continue
        if slot.kind == 'word':
            words.append(slot.word)
            continue
        for _ in range(max(slot.many, 1)):
            t = slot.type
            words.append(f'{form.head[0]}1' if t == 'new' else next(points) if t == 'point' else next(edges) if t == 'edge'
                         else t.split('|')[0] if '|' in t else SAMPLE.get(t, '1'))
    return ' '.join(words)


def check(tokens: list[str], where: str) -> None:
    """Raise the parser's SketchError with the forms of the statement when its words fit none of them."""
    if not tokens or tokens[0] not in BY_HEAD:
        return
    if tokens[0] == 'circle' and (len(tokens) == 3 and tokens[2][:1] in '0123456789.-+#(' or len(tokens) == 4 and tokens[2] == 'dia'):      # "circle c 16mm": c was meant as the centre, ten times over (2026-12-17); "circle h c" misses its radius
        from mtstudio.kernel.sketch import SketchError
        own = 'k' if tokens[1] != 'k' else 'k1'
        raise SketchError(f'{where}: a circle has a name of its own and then the point at its centre, so one word is missing. '
                          f'If {tokens[1]} is the centre point, write: circle {own} {tokens[1]} {" ".join(tokens[2:])}')
    if fits(tokens):
        return
    forms = BY_HEAD[tokens[0]]
    if tokens[0] in ('dim', 'ref'):
        measures = {form.pattern.split()[1] for form in BY_HEAD['dim']}
        if tokens[0] == 'ref' or len(tokens) < 2 or tokens[1] not in measures:
            return                                   # an unknown measure, or a dim without its value: the parser reads and names them
        forms = [form for form in BY_HEAD['dim'] if form.pattern.split()[1] == tokens[1]]
    from mtstudio.kernel.sketch import SketchError
    near = one_missing(tokens, forms)
    if tokens[0] == 'arc' and any(re.match(r'[-+(]*[\d.]', word) for word in tokens[2:]):      # "arc a1 through 60mm 0mm 40mm 10mm to p": places written where the points' names go (2026-12-23)
        near = ''
        where += ': an arc takes points by name, so write each place first, such as "point q 60mm 10mm", and then the arc with q'
    raise SketchError(f'{where}: ' + (f'one word is missing; you may mean: {near}. ' if near else '') + 'write '
                      + '; or '.join(f'{form.pattern} ({form.meaning}), e.g. {example(form)}' for form in forms[:8])
                      + ' (a field:type slot takes only the value, without the field word)')


def one_missing(tokens: list[str], forms: list[Form]) -> str:
    """The statement with the one word it lacks written in as a capital placeholder, when adding one word makes it fit a form: practice
    3.2 (2026-12-10) sent "arc c2 d e" eight times; the answer "arc c2 CENTRE d e" says what to add."""
    for form in forms:
        for at in range(2, len(tokens) + 1):      # never the statement's own name (tokens[1]): that one is written
            trial = tokens[:at] + [PLACE] + tokens[at:]
            filled = _assign(form.slots, trial[1:])
            slot = next((s for s, w in filled or [] if w == PLACE), None)
            if slot is not None and not slot.optional and slot.kind in ('value', 'word') and not (slot.kind == 'value' and slot.type == 'new'):
                return ' '.join(slot.word if w == PLACE and slot.kind == 'word' else slot.name.upper() if w == PLACE else w for w in trial)
    return ''



# ---- 3D sketches (Geometry.Sketches.Sketch3D, kernel op sketch3D, kernel.sketch3d) -------------------------------------------------
# A path through space: points, then lines, arcs and splines between them, joined end to end. A list of its own: its point has three
# coordinates and its arc goes through its middle point, but sizes, relations and rounded corners have the words of the 2D sketch.
# X, Y and Z are the axes and XY, XZ and YZ the planes through the origin O wherever a rule takes a line or a plane, unless the sketch
# has something of that name.
FORMS_3D: list[Form] = [
    F('point', 'name:new x:length y:length z:length [fixed]', 'a point in space (metres, or with a unit: 20mm). A coordinate written #0 is that entry of '
      'dimensions and stays; the others are where the solver starts. fixed: it does not move'),
    F('point', 'name:new x:length y:length z:length along:X|Y|Z|XY|XZ|YZ from:point', 'a point that takes only the named coordinates '
      'from x y z and the rest from point from (O for the origin): point b 0 0 40mm Z a is 40 mm straight above a'),
    F('line', 'name:new from:point to:point', 'straight from one point to another'),
    F('arc', 'name:new from:point through:point to:point', 'the circular arc from a point, through a second, to a third'),
    F('spline', 'name:new points:point{2}...', 'a smooth curve through the points in order'),
    F('fillet', 'name:new all radius:length', 'round every corner between two lines that has no fillet of its own'),
    F('fillet', 'name:new corner:point radius:length', 'round the corner at a point where two lines meet'),
    F('fillet', 'name:new a:edge b:edge radius:length', 'round the corner where lines a and b meet'),
    # ---- places on the model: they are worked out on the part at each build, so what is held to them follows it
    F('corner', 'name:new reference:int pick:int [faces faces:int...]', 'a point on a corner of the part: entry reference of references, the corner nearest entry '
      'pick of picks, or (faces) the corner where the picked faces meet, however far it moves. A pick Face("mount") names a joint origin of the part: corner is its point, '
      'edge its axis, face the plane across it'),
    F('edge', 'name:new reference:int pick:int [faces faces:int...]', 'an edge of the part, found as corner is; hold points to it with online'),
    F('face', 'name:new reference:int pick:int', 'a face of the part, picked by entry pick of picks; hold points to it with online'),
    F('plane', 'name:new plane:int', 'work plane I of planes, infinite; hold points to it with online'),
    F('datum', 'name:new axis:int', 'axis or line I of axes, as a straight line through space'),
    F('spot', 'name:new point:int', 'point I of marks: a point of the sketch that stays with it'),
    # ---- relations: the words of the 2D sketch
    F('fix', 'a:point', 'point a stays where it is written'),
    F('coincident', 'a:point b:point', 'two points are one (b may be a corner of the part)'),
    F('online', 'a:point b:edge', 'point a lies on b: a line, an arc, a spline, an axis, a plane, or an edge or a face of the part'),
    F('parallel', 'a:edge b:edge', 'two lines run the same way; parallel l1 X runs l1 along X, parallel l1 XY along a plane'),
    F('perpendicular', 'a:edge b:edge', 'two lines run square to each other, or a line square to a plane or a face'),
    F('equal', 'a:edge b:edge more:edge...', 'lines of one length, or arcs of one radius'),
    F('equal', 'a:edge b:edge', 'two lines of one length, or two arcs of one radius'),
    F('midpoint', 'a:point b:edge', 'point a halfway along line b, or along a straight edge of the part'),
    F('midpoint', 'a:point b:point line:point', 'point a halfway between two points'),
    F('tangent', 'a:edge b:edge', 'an arc or a spline runs on smoothly from the line or arc it shares an end with, or a line, an arc or a spline from an edge of the part '
      '(its nearer end is then on that edge). b may also be a face: a line touches a curved face, an arc or a spline runs on from the face it ends on'),
    F('collinear', 'a:edge b:edge', 'two lines on one straight line; b may be an axis or a straight edge of the part'),
    F('symmetric', 'a:edge b:edge line:edge', 'points or edges a and b mirror images: in a plane or a flat face, or about a line or an axis'),
    # ---- sizes: the words of the 2D sketch, with dz beside dx and dy
    F('dim', 'distance a:point b:point value:length', 'the distance between two points; the length of a line is the distance between its ends'),
    F('dim', 'dx a:point b:point value:length', 'b is value along X from a'),
    F('dim', 'dy a:point b:point value:length', 'b is value along Y from a'),
    F('dim', 'dz a:point b:point value:length', 'b is value along Z from a'),
    F('dim', 'gap a:point b:edge value:length', 'point a is value from b: a line or an edge, or a plane or a face (then above 0 is the side it faces, +Z for XY)'),
    F('dim', 'radius a:edge value:length', 'the radius of an arc (a rounded corner has its radius in its fillet)'),
    F('dim', 'angle a:edge b:edge value:angle', 'the angle between the ways two lines run, from their first point to their second (0 to 180), or between a line and a plane (0 to 90)'),
    F('dim', 'corner a:edge b:edge value:angle', 'the angle inside the corner where two lines meet (0 to 180)'),
    F('dim', 'anglepts a:point at:point b:point value:angle', 'the angle at a point between the rays to a and to b'),
    F('dim', 'arclength a:edge value:length', 'the length along an arc'),
    F('dim', 'pathlength a:edge more:edge... value:length', 'the lengths of lines, arcs and splines together, with rounded corners as they are rounded: how much pipe or cable it takes'),
    F('dim', 'pathlength a:edge value:length', 'the length along one line, arc or spline'),
    F('ref', '...', 'a dim statement without its value: it measures, it does not shape. ref distance a b name:gap gives it a name, which a later step reads as route.sizes.gap'),
]
BY_HEAD_3D: dict[str, list[Form]] = {}
for _f in FORMS_3D:
    BY_HEAD_3D.setdefault(_f.head, []).append(_f)
PATH_3D = ('point', 'line', 'arc', 'spline')      # the statements a 3D sketch always had; the rest hold them in place or round them


def fits_3d(tokens: list[str]) -> Form | None:
    return next((form for form in BY_HEAD_3D.get(tokens[0], []) if _match(form.slots, tokens[1:])), None) if tokens else None


def usage_3d(tokens: list[str] = ()) -> str:
    """What the kernel says when a 3D sketch statement fits no form: the forms of its word, or (an unknown word) the path's own and the other words."""
    forms = BY_HEAD_3D.get(tokens[0], []) if tokens else []
    if len(tokens) > 1:
        forms = [form for form in forms if form.head != 'dim' or form.pattern.split()[1] == tokens[1]] or forms
    said = lambda rows: '; or '.join(f'{form.pattern} (e.g. {example(form)})' for form in rows)
    if forms:
        near = one_missing(list(tokens), forms)
        return (f'one word is missing; you may mean: {near}. ' if near else '') + 'write ' + said(forms)
    return 'write ' + said([form for form in FORMS_3D if form.head in PATH_3D]) + '. Other words: ' + ', '.join(head for head in BY_HEAD_3D if head not in PATH_3D)


# ---- the reference --------------------------------------------------------------------------------------------------------------
def reference() -> str:
    """The language as Markdown: every form with its meaning, and which are offered to models (docs/architecture/MT_SKETCH_GRAMMAR.md)."""
    lines = ['# The sketch language, form by form', '',
             'Written by tools/gen_sketch_reference.py from mtstudio/kernel/sketch_grammar.py; do not edit by hand. The pattern words are',
             'explained at the top of sketch_grammar.py. A length, an angle or a count can be a number, the name of a size of the sketch',
             '(`sizes = [width = 80 mm]`, then `width`), or an entry of a numbered list (`#0`, `@0`, `%0`). "Models" says how the harness offers the form to a model.', '',
             '| Form | Meaning | Models |', '|---|---|---|']
    for form in FORMS:
        offered = f'`{form.menu}` item' if form.menu and not form.group else f'`{form.group}` item' if form.group else NOT_OFFERED.get(form.head, '')
        lines.append(f'| `{form.pattern}` | {form.meaning} | {offered} |')
    lines += ['', '## 3D sketches (Sketch3D)', '', 'A path through space. Points have three coordinates; sizes, relations and rounded corners have the words of the 2D sketch.', '',
              'X, Y and Z are the axes, XY, XZ and YZ the planes through the origin O. #0 is entry 0 of dimensions (metres), @0 of angles.', '',
              '| Form | Meaning | Example |', '|---|---|---|']
    lines += [f'| `{form.pattern}` | {form.meaning} | `{example(form)}` |' for form in FORMS_3D]
    return '\n'.join(lines) + '\n'
