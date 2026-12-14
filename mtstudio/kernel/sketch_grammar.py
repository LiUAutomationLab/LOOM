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


def _fits(slot: Slot, token: str) -> bool:
    if slot.kind in ('word', 'flag'):
        return token == slot.word
    t = slot.type
    if t in ('new', 'point', 'edge'):
        return bool(NAME.match(token))
    if t in ('length', 'angle', 'number'):
        return bool(VALUE.match(token)) or bool(re.fullmatch(r'[A-Za-z_]\w*\*[-+]?[\d.]+', token))
    if t == 'int':
        return bool(WHOLE.match(token))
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
    F('axis', 'name:new from:point to:point', 'a centre line, not part of the outline: the axis a Revolve turns about (the sketch gives it as its axis)', menu='axis'),
    F('arc', 'name:new centre:point from:point to:point [cw]', 'an arc about centre from one point to the other, counter-clockwise unless cw; '
      'radius holds its size while tangents move its ends', menu='arc', ends=('from', 'to'),
      after={'radius': ('length', 'dim radius {name} {radius}')}),
    F('arc', 'name:new through from:point through:point to:point', 'an arc from one point through a second to a third (its centre is worked out)',
      menu='arc3', ends=('from', 'to'), parts=('c',)),
    F('arc', 'name:new tangent edge:edge from:point to:point', 'an arc leaving the end P of line or arc E along it, to Q'),
    F('circle', 'name:new centre:point radius:length', 'a full circle', menu='circle'),
    F('circle', 'name:new through through:point{3}...', 'a full circle through three points', menu='circle3', parts=('c',)),
    F('circle', 'name:new diameter a:point b:point', 'a circle whose diameter runs from P to Q'),
    F('circle', 'name:new tangent a:edge b:edge third:edge [near u:length v:length]', 'a circle touching three lines or circles'),
    F('circle', 'name:new tangent a:edge b:edge radius:length [near u:length v:length]', 'a circle of radius R touching two lines or circles'),
    F('ellipse', 'name:new centre:point major:length minor:length [angle:angle]',
      'a full ellipse: half-axis major along angle (degrees from u, default 0), minor across it', menu='ellipse'),
    F('earc', 'name:new centre:point major:length minor:length angle:angle start:angle end:angle',
      'part of an ellipse from parameter angle start counter-clockwise to end (exact conic pieces NAME.k1 ..., ends NAME.p0 and NAME.pN)'),
    F('spline', 'name:new through:point{2}... ...', 'one smooth curve through the named points in order; its first and last points are its ends, '
      'like the ends of a line (the curved run of a turned outline)', menu='spline', ends=('through',)),
    F('bspline', 'name:new [degree degree:int] [knots knots:number...] control:point{2}...', 'a smooth curve pulled towards control points; it passes through the '
      'first and last only (they are its ends)', menu='bspline', ends=('control',)),
    F('weight', 'edge:edge control:point value:number', 'how hard bspline edge is pulled towards its control point (1 is plain, above 1 '
      'harder, below 1 less): a rational spline'),
    F('conic', 'name:new from:point apex:point to:point rho:number', 'a conic from one point to another whose end tangents meet at apex; '
      'rho 0.5 parabola, below it elliptical, above it hyperbolic', menu='conic', ends=('from', 'to')),
    F('text', 'name:new at:point height:length words:text ...', 'letters with capitals height tall on a baseline from a point'),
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
    F('region', 'u:length v:length', 'the profile is the closed region of crossing curves around u, v'),
    F('fixcurve', 'edge:edge', 'a curve held where it is'),
    # ---- a sketch with references (written out as fixed geometry before the sketch is read: kernel/ops/sketch.reference_statements)
    F('project', 'name:new reference:int [profile]', 'the outline of reference solid I seen square onto the sketch plane (visible edges '
      'and silhouettes); construction unless profile'),
    F('silhouette', 'name:new reference:int [profile]', 'as project, with the hidden edges too; construction unless profile'),
    F('intersect', 'name:new reference:int [profile]', 'where the sketch plane cuts reference solid I; construction unless profile'),
    F('include', 'name:new reference:int [profile]', 'every edge of reference solid I, flattened straight onto the sketch plane; '
      'construction unless profile'),
    F('face', 'name:new reference:int [profile]', 'the edges of reference solid I that lie in the sketch plane: the outline of the face the '
      'sketch is on, exact lines and arcs that follow the solid (Convert Entities); construction unless profile'),
    F('spun', 'name:new reference:int axis:edge [profile]', 'the outline reference solid I sweeps spinning about line axis of this sketch '
      '(as fixed points joined by lines); construction unless profile'),
    # ---- rules: offered as the one `rule` item
    F('tangent', 'a:edge b:edge', 'edges a and b touch without crossing (the solver moves free points)', menu='tangent', group='rule'),
    F('tangent', 'a:edge b:edge at:point', 'edges a and b touch at point at', group='rule'),
    F('horizontal', 'a:edge', 'a line level with the first axis', group='rule'),
    F('horizontal', 'a:point b:point', 'two points level with the first axis', group='rule'),
    F('vertical', 'a:edge', 'a line upright along the second axis', group='rule'),
    F('vertical', 'a:point b:point', 'two points upright along the second axis', group='rule'),
    F('parallel', 'a:edge b:edge', 'two lines run the same way', group='rule'),
    F('perpendicular', 'a:edge b:edge', 'two lines meet at a right angle', group='rule'),
    F('equal', 'a:edge b:edge more:edge...', 'lines of one length, or circles and arcs of one radius', group='rule'),
    F('equal', 'a:edge b:edge', 'two lines of one length, or two circles or arcs of one radius', group='rule'),
    F('collinear', 'a:edge b:edge', 'two lines on one straight line', group='rule'),
    F('equallength', 'a:edge b:edge more:edge...', 'lines, arcs and circles of one length along them (Equal curve length)', group='rule'),
    F('equallength', 'a:edge b:edge', 'a line, arc or circle as long along it as another (Equal curve length)', group='rule'),
    F('concentric', 'a:edge b:edge', 'two circles, arcs or ellipses about one centre', group='rule'),
    F('coincident', 'a:point b:point', 'two points are one', group='rule'),
    F('midpoint', 'a:point b:edge', 'point a halfway along line b (or halfway round arc b)', group='rule'),
    F('midpoint', 'a:point b:point line:point', 'point a halfway between two points', group='rule'),
    F('online', 'a:point b:edge', 'point a lies on edge b (its line, circle or curve)', group='rule'),
    F('symmetric', 'a:edge b:edge line:edge', 'points or edges a and b mirror images in line', group='rule'),
    F('fix', 'a:point', 'point a does not move', group='rule'),
    F('bisect', 'a:edge b:edge line:edge', 'line a halves the angle between lines b and line'),
    F('along', 'a:point b:edge share:number', 'point a is share of the way along edge b (0 to 1)'),
    F('smooth', 'a:edge b:edge', 'two curves that share an end leave it the same way (G1)'),
    F('curvature', 'a:edge b:edge', 'two curves that share an end with the same tangent and curvature (G2)'),
    # ---- dimensions: offered as the one `dim` item (the measure is the word after dim); ref is a dim without its value
    F('dim', 'distance a:point b:point value:length', 'the distance between two points', group='dim'),
    F('dim', 'dx a:point b:point value:length', 'b is value along u from a', group='dim'),
    F('dim', 'dy a:point b:point value:length', 'b is value along v from a', group='dim'),
    F('dim', 'gap a:point b:edge value:length', 'point a is value from the line through b, square to it', group='dim'),
    F('dim', 'radius a:edge value:length', 'the radius of a circle or arc', group='dim'),
    F('dim', 'diameter a:edge value:length', 'the diameter of a circle or arc', group='dim'),
    F('dim', 'angle a:edge value:angle', 'line a is value degrees from the first axis', group='dim'),
    F('dim', 'angle a:edge b:edge value:angle', 'line b is value degrees from line a', group='dim'),
    F('dim', 'arclength a:edge value:length', 'the length round arc a', group='dim'),
    F('dim', 'corner a:edge b:edge value:angle', 'the angle inside the corner where two lines meet'),
    F('dim', 'anglepts a:point at:point b:point value:angle', 'the angle at a point from the ray to a round to the ray to b'),
    F('dim', 'between a:edge b:edge value:length', 'the distance between two lines'),
    F('dim', 'distance a:point b:point value:length condition ...', 'the distance to the near (min) or far (max) side of a circle or arc '
      'centred on a or b: condition min K [max L] (audit SK-010)'),
    F('dim', 'arcangle a:edge value:angle', 'the angle an arc sweeps'),
    F('dim', 'pathlength a:edge more:edge... value:length', 'the lengths along lines, arcs and circles add up to value (a path; audit SK-057)'),
    F('dim', 'pathlength a:edge value:length', 'the length along one line, arc or circle (audit SK-057)'),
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
    'curvature': 'G2: rare in parts', 'fixcurve': 'the editor writes it',
    'weight': 'a fine shaping control: bspline control points are enough for models',
    'face': 'needs a sketch with a references list (a solid to read)', 'project': 'as face', 'silhouette': 'as face',
    'intersect': 'as face', 'include': 'as face', 'spun': 'as face',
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
    if not tokens or tokens[0] not in BY_HEAD or fits(tokens):
        return
    forms = BY_HEAD[tokens[0]]
    if tokens[0] in ('dim', 'ref'):
        measures = {form.pattern.split()[1] for form in BY_HEAD['dim']}
        if tokens[0] == 'ref' or len(tokens) < 2 or tokens[1] not in measures:
            return                                   # an unknown measure, or a dim without its value: the parser reads and names them
        forms = [form for form in BY_HEAD['dim'] if form.pattern.split()[1] == tokens[1]]
    from mtstudio.kernel.sketch import SketchError
    raise SketchError(f'{where}: write ' + '; or '.join(f'{form.pattern} ({form.meaning}), e.g. {example(form)}' for form in forms[:8])
                      + ' (a field:type slot takes only the value, without the field word)')


# ---- the reference --------------------------------------------------------------------------------------------------------------
def reference() -> str:
    """The language as Markdown: every form with its meaning, and which are offered to models (docs/architecture/MT_SKETCH_GRAMMAR.md)."""
    lines = ['# The sketch language, form by form', '',
             'Written by tools/gen_sketch_reference.py from mtstudio/kernel/sketch_grammar.py; do not edit by hand. The pattern words are',
             'explained at the top of sketch_grammar.py. "Models" says how the harness offers the form to a model.', '',
             '| Form | Meaning | Models |', '|---|---|---|']
    for form in FORMS:
        offered = f'`{form.menu}` item' if form.menu and not form.group else f'`{form.group}` item' if form.group else NOT_OFFERED.get(form.head, '')
        lines.append(f'| `{form.pattern}` | {form.meaning} | {offered} |')
    return '\n'.join(lines) + '\n'
