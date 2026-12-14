"""Planar sketches: a small text description, a constraint solver and the closed profile they produce.

A sketch is written in MT as one module with a plane, an ordered list of short statements and a list of dimensions:

    module Geometry.Sketches.Sketch section;
    section.plane = front.plane;
    section.entities = ["point a 0 0", "point b 0.03 0", "line base a b", "horizontal base", "dim dx a b #0", ...];
    section.dimensions = [inputs.baseRadius];

Statements (u along the sketch's first axis, v along its second; lengths are metres, or a number with a unit and no space:
47.5mm, 2.5cm, 0.1m, 1.5in, 2ft). The full reference, with examples, is docs/architecture/MT_SKETCH_LANGUAGE.md.

    (Every form below is also in sketch_grammar.py, the one grammar the parser checks a statement against and the harness offers models.)
    point NAME U V [fixed]     a point; O is the sketch origin and always exists
    line NAME P Q              straight edge
    arc NAME C P Q [cw]        arc about centre C from P to Q, counter-clockwise (seen with u to the right and v up) unless `cw`
    circle NAME C R            full circle of radius R about C
    ellipse NAME C A B [D]     full ellipse about C: half-axis A along the direction D degrees (or @i) from the first axis, B across it
    spline NAME P1 P2 ... Pn   smooth curve through the points; repeat P1 at the end for a closed curve
         [handle P D ...]      (P15) tangent handles: the curve leaves fit point P in the direction D degrees (or @i) from the first axis
         [handle P D pull W]   (audit SK-069) and how hard: W times the natural pull (1 plain, above 1 a fuller curve there, below 1 a tighter one)
    axis NAME P Q              centre line: construction only, used as the sketch's `axis` output
    construction E [F ...]     the edges help the solver but are not part of the profile (drawn dashed)
    H, V                       built-in construction lines through O along the first and second axis (unless the sketch names its own H or V)
    rectangle NAME P Q | rectangle NAME P W H | rectangle NAME centre C Q | rectangle NAME centre C W H
                               four lines NAME.s1..s4 (from the first corner, counter-clockwise when W, H > 0) between corners NAME.p1..p4
    slot NAME C1 C2 W          straight slot round centres C1 and C2, W wide: lines NAME.l1, NAME.l2, end arcs NAME.k1 (at C1), NAME.k2, construction centre line NAME.c
    polygon NAME C N R [inscribed|circumscribed|flats] [D|free]
                               regular N-gon about C: R to the corners (inscribed, the default), to the middle of the sides (circumscribed),
                               or the width across flats (flats); first corner NAME.p1 at D degrees (default 0); sides NAME.s1..sN
    fillet NAME E F R | fillet NAME P R
                               round the corner where lines/arcs E and F meet (or the two edges at point P) with a tangent arc NAME of radius R;
                               both edges are trimmed back to the arc and its direction is worked out; it is solved with the rest,
                               so its points NAME.t1, NAME.t2 (where it touches E and F) and NAME.c (centre) can be dimensioned
    horizontal L | horizontal P Q      a line, or a pair of points, level with the first axis
    vertical L | vertical P Q          the same along the second axis
    coincident P Q             P and Q are one point
    parallel L M               two lines run the same way
    perpendicular L M          two lines meet at a right angle
    tangent E F                a line and a circle/arc, or two circles/arcs, touch without crossing (the side they touch on is the one drawn)
    equal E F [G ...]          two lines of the same length, or two circles/arcs of the same radius
    equallength E F [G ...]    (SK-064) lines, arcs and circles of the same length along them (an arc as long as a line; a circle's circumference)
    midpoint P L | midpoint P A B | midpoint P K
                               P sits halfway along line L, halfway between points A and B, or halfway round arc K
    symmetric P Q L            P and Q are mirror images in line L: L passes through the middle of PQ and PQ is square to L
    symmetric E F L            two lines, arcs or circles are mirror images in line L (their matching ends and centres; circles the same size)
    online P E                 P lies on the (infinite) line through line E, on the circle of circle or arc E, or on spline, bspline or conic E:
                               where a trimmed or extended shape meets another
    fix P                      P does not move
    dim dx P Q V               Q.u - P.u = V
    dim dy P Q V               Q.v - P.v = V
    dim distance P Q V         the distance from P to Q is V
    dim distance P Q V condition min|max K [min|max L]
                               (audit SK-010) the distance to the rim of circle or arc K, whose centre is P or Q: min to its near side (the centre
                               distance less the radius: a ligament), max to its far side (plus the radius); one condition for each end, so
                               two circles min min is the gap between them. Without it a distance runs centre to centre, as before
    dim radius E V             radius of a circle or arc E is V
    dim diameter E V           diameter of a circle or arc E is V
    dim angle L M D            the angle from line L to line M, counter-clockwise (a line has no direction: D and D+180 are the same), is D: degrees as a plain number, or @i, the i-th entry of the
                               sketch's angles list (radians), so an angle can follow a model parameter
    dim angle L D              the angle from the first axis to line L is D
    dim corner L M D           lines L and M meet at a point: the angle between them there, inside the corner (0 < D < 180), whichever order they are named in;
    dim anglepts P V Q D       the angle at point V from the ray to P round to the ray to Q, counter-clockwise (0 < D < 360): above 180 it is the reflex
                               side, and naming P and Q the other way round measures the other way
    dim gap P L V              the distance from point P to the (infinite) line through line L, measured square to it, is V
    dim between L M V          the distance between two lines: from the middle of M to the line through L, square to L (the gap of two parallel lines)
    dim arclength E V          the length along arc E is V
    dim arcangle E D           the angle arc E sweeps (0 < D < 360), degrees as a plain number or @i from the angles list
    dim pathlength E F ... V   (audit SK-057) the lengths along lines, arcs and circles E, F ... add up to V: a path's length
    dim doubleangle L C D      (audit SK-057) line L and its mirror image in centre line C are D apart: twice the angle from C to L,
                               on whichever side L is drawn (0 < D < 180), degrees or @i; the included angle of a cone or a countersink
    dim major E V | dim minor E V   (P15) ellipse E's half-axis A (major) or B (minor) is V; ref major E / ref minor E measure them
    ... at DU DV               after a dim or ref: where the editor draws its value, from the middle of what it measures; left out here (not geometry)
    ... at DU DV hidden flip   then how it is drawn, any of: ordinate (a leader to the value), flip (arrowheads the other way), hidden (not drawn)

ref KIND ...               a driven (reference) dimension: any dim statement without its value (ref distance P Q, ref radius E, ref angle L M, ref corner L M,
                           ref anglepts P V Q, ref gap P L, ref between L M, ref arclength E, ref arcangle E ...). It measures; it does not constrain.
                           The measured values come back, in the order the ref statements are written, as `measured`: [{kind, value}], metres or radians.

Added by work package P3 (all backward compatible: new words, or new forms told apart by their second word and length):

    bspline NAME [degree D] [knots K1 ... Km] P1 ... Pn   control-point spline (clamped; uniform knots unless its inner knots are given;
                               degree 3 unless given)
    weight E P W               bspline E is pulled towards its control point P by W (1 is plain; a rational spline, as AutoCAD's weight)
    conic NAME A T B RHO       a conic from A to B whose end tangents meet at T; RHO 0.5 parabola, < 0.5 ellipse, > 0.5 hyperbola
    text NAME P H "words" [font "F"] [angle D] [bold] [italic] [align left|centre|right] [valign baseline|bottom|middle|top]
         [spacing F] [linespacing F] [path E [reverse]]   (align ... set out the letters one by one: "\\n" breaks a line; spacing scales the
         advance, linespacing the line pitch; path E stands the letters on line, arc or curve E from its start, or its end with reverse,
         and align centre|right places them about its middle or end; P is then only the text's handle)
                               letters with capitals H tall on a baseline from P; each outline is an
                               edge NAME.g1, NAME.g2 ... (holes in letters are holes); Extrude, Emboss and Engrave take the profile
    chamfer NAME E F D [D2 | angle A] | chamfer NAME P D [D2 | angle A]   cut a corner with line NAME (ends NAME.t1, NAME.t2)
    tangent E F P              E and F touch at point P (P need not be an end of both)
    concentric E F, collinear L M, bisect B L M (B halves the angle L-M), along P E T (P is T of the way along E),
    smooth E F (G1 at their shared end), curvature E F (G2: same tangent and curvature; lines, arcs, bsplines, conics)
    dim offset E F V           the radii of two circles/arcs differ by V
    infinite L ...             construction lines drawn without ends
    oneway L ...               construction lines drawn from their first point on past their second, without a far end (a ray)
    region U V                 the profile is the closed region of the (crossing) curves around U V; several regions join
    canvas NAME "image" U V W H [opacity O] [angle D]   a picture under the drawing to trace (the solver ignores it)
    shorthands, written out by sketch_variants.py: line NAME midpoint M E; rectangle NAME rotated P Q R|H; rectangle ... round V;
    circle NAME through P Q R | diameter P Q | tangent E F R|G [near U V]; arc NAME through P M Q | tangent E P Q;
    slot NAME centre M E W | overall P Q W | arc C P Q W [cw] | threepoint P M Q W; polygon NAME edge P Q N;
    cline / xline NAME (P Q | horizontal P | vertical P | angle P D | parallel E P | perpendicular E P | tangent K P | tangentat K P |
    common K1 K2 | bisector L M); offset NAME D E1 ...; divide NAME E N; equation NAME T0 T1 N "x(t)" "y(t)"; aerofoil NAME P CODE C [D];
    regular NAME L1 ... Ln; blend NAME E F [g2]; rectangle ... chamfer V (four 45-degree corners); divide NAME E every L (points every L);
    earc NAME C A B D T0 T1 (elliptical arc from parameter angle T0 to T1, exact conic pieces NAME.k1 ..., ends NAME.p0 and NAME.pN)

V is a length or #i, the i-th entry of the sketch's dimensions list, so a dimension can follow a model parameter; #i*k (or V*k) scales it.

The stored coordinates are the starting guess. The solver moves them as little as it can to satisfy the constraints, so an
under-constrained sketch stays where it was drawn and a changed dimension only moves what it has to. A constraint that repeats what the
others already fix is reported as over-defined; when the constraints cannot all be met, the one whose removal lets the rest be met is named first.
"""
import math
import re
import time

ORIGIN = 'O'
BUILTIN_AXES = {'H': (1.0, 0.0), 'V': (0.0, 1.0)}       # construction lines through the origin, along the first and the second axis
from mtstudio.language.mt_lexicon import ANGLE_UNITS as _RADIANS, LENGTH_UNITS  # noqa: F401  (MT's one unit table)
ANGLE_UNITS = {unit: factor * 180.0 / math.pi for unit, factor in _RADIANS.items()}   # a sketch keeps angles in degrees


def length_text(metres: float, digits: int = 6) -> str:
    """A length as a sketch statement writes it: millimetres with the unit (`47.5mm`), as the sketch editor writes it. Every writer of
    sketch statements into a file uses this, so a sketch never mixes bare metres and millimetres."""
    shown = f'{float(metres) * 1000:.{digits}f}'.rstrip('0').rstrip('.')
    return (shown if shown not in {'', '-0'} else '0') + 'mm'
_SUFFIX = re.compile(r'^(.*?\d\.?)([A-Za-z]+)$')
STRAIGHT, ROUND = ('line', 'axis'), ('arc', 'circle')
TOLERANCE = 1e-8
MAX_STATEMENTS = 4096
ARC_SAMPLES, CIRCLE_SAMPLES, SPLINE_SAMPLES = 24, 72, 16


class SketchError(ValueError):
    pass


# ---------------------------------------------------------------- the plane's axes
def plane_basis(normal):
    """Two in-plane axes for a plane normal, so that u x v = normal. XY gives (+X, +Y), XZ (normal -Y) gives (+X, +Z), YZ (+Y, +Z)."""
    length = math.sqrt(sum(c * c for c in normal))
    if length <= 1e-12:
        raise SketchError('Sketch plane needs a nonzero normal')
    n = tuple(c / length for c in normal)
    if abs(n[2]) > 1 - 1e-9:
        u = (1.0, 0.0, 0.0)
    else:
        r = math.hypot(n[0], n[1])
        u = (-n[1] / r, n[0] / r, 0.0)      # the world Z axis crossed with the normal
    v = (n[1] * u[2] - n[2] * u[1], n[2] * u[0] - n[0] * u[2], n[0] * u[1] - n[1] * u[0])
    return u, v, n


def _to3d(origin, u, v, point):
    return [origin[i] + point[0] * u[i] + point[1] * v[i] for i in range(3)]


# ---------------------------------------------------------------- parsing
def _number(token, where, units=LENGTH_UNITS):
    """A plain number, or (when `units` is given) a number with a unit written straight after it: 47.5mm, 2in, 30deg."""
    try:
        value = float(token)
    except ValueError:
        match = _SUFFIX.match(token)
        if not match or not units or match.group(2) not in units:
            hint = ' (a length may carry mm, cm, m, in or ft, with no space: 47.5mm)' if units is LENGTH_UNITS else ''
            raise SketchError(f'{where}: {token!r} is not a number{hint}') from None
        try:
            value = float(match.group(1)) * units[match.group(2)]
        except ValueError:
            raise SketchError(f'{where}: {token!r} is not a number') from None
    if not math.isfinite(value):
        raise SketchError(f'{where}: {token!r} is not a finite number')
    return value


# ---------------------------------------------------------------- shorthands: rectangle, slot and polygon are written out as plain statements
class _Shapes:
    """What a shorthand needs while it is written out: where the points it names were drawn, and what its values come to (a guess)."""

    def __init__(self, rows, dimensions, angles):
        self.known, self.dimensions, self.angles = {ORIGIN: (0.0, 0.0)}, dimensions or [], angles or []
        self.fixed = {ORIGIN}      # points drawn fixed (or held by a fix rule): shorthands can write what they make from them as fixed too
        self.edges = {'H': ('line', ORIGIN, '__H'), 'V': ('line', ORIGIN, '__V')}
        self.known.update({'__H': (1.0, 0.0), '__V': (0.0, 1.0)})
        for tokens, where in rows:
            if tokens[0] == 'point' and len(tokens) in (4, 5):
                try:
                    self.known.setdefault(tokens[1], (_number(tokens[2], where), _number(tokens[3], where)))
                except SketchError:
                    pass
                if len(tokens) == 5 and tokens[4] == 'fixed':
                    self.fixed.add(tokens[1])
            elif tokens[0] == 'fix' and len(tokens) == 2:
                self.fixed.add(tokens[1])
            self.register(tokens)

    def register(self, tokens):
        """What a plain statement draws, for shorthands that work from other edges (tangent circles, offsets ...)."""
        kind, n = tokens[0], len(tokens)
        if kind in ('line', 'axis') and n == 4:
            self.edges[tokens[1]] = ('line', tokens[2], tokens[3])
        elif kind == 'arc' and (n == 5 or (n == 6 and tokens[5] == 'cw')):
            self.edges[tokens[1]] = ('arc', tokens[2], tokens[3], tokens[4], n == 6)
        elif kind == 'circle' and n == 4:
            self.edges[tokens[1]] = ('circle', tokens[2], tokens[3])
        elif kind in ('spline', 'bspline') and n >= 4:
            names = (spline_handles(tokens)[0] if kind == 'spline' else tokens)[2:]
            degree = '3'
            if kind == 'bspline':        # a guess of where it runs: its own knots (if any) are left out, its poles are what matters here
                from mtstudio.kernel.sketch_more import bspline_words
                degree, _, names = bspline_words(names)
            self.edges[tokens[1]] = ('curve', kind, names, degree)
        elif kind == 'conic' and n == 6:
            self.edges[tokens[1]] = ('curve', 'conic', tokens[2:5], tokens[5])
        elif kind == 'ellipse' and n in (5, 6):
            self.edges[tokens[1]] = ('ellipse', tokens[2], tokens[3], tokens[4], tokens[5] if n == 6 else '0')

    def ends(self, name, where, optional=False):
        if name not in self.edges:
            if optional:
                return []
            raise SketchError(f'{where}: there is no line or arc {name}')
        row = self.edges[name]
        if row[0] == 'line':
            return [row[1], row[2]]
        if row[0] == 'arc':
            return [row[2], row[3]]
        if row[0] == 'curve':
            return [row[2][0], row[2][-1]]
        if optional:
            return []
        raise SketchError(f'{where}: {name} is a circle: it has no ends')

    def radius(self, name, where):
        row = self.edges[name]
        if row[0] == 'circle':
            return abs(self.length(row[2], where, 0.01))
        return math.dist(self.at(row[1], where), self.at(row[2], where))

    def carrier(self, name, where):
        """('line', point, unit direction) or ('circle', centre, radius) of a line, circle or arc, as drawn."""
        if name not in self.edges or self.edges[name][0] in ('curve', 'ellipse'):
            raise SketchError(f'{where}: {name} is not a line, circle or arc')
        row = self.edges[name]
        if row[0] == 'line':
            a, b = self.at(row[1], where), self.at(row[2], where)
            return ('line', a, _unit(b[0] - a[0], b[1] - a[1]))
        return ('circle', self.at(row[1], where), self.radius(name, where))

    def hint(self, names):
        """Where the named edges are, on average (a line's middle, a circle's centre): the default for picking one of several solutions."""
        spots = []
        for name in names:
            row = self.edges.get(name)
            if row and row[0] == 'line':
                a, b = self.known.get(row[1], (0, 0)), self.known.get(row[2], (0, 0))
                spots.append(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))
            elif row and row[0] in ('arc', 'circle'):
                spots.append(self.known.get(row[1], (0, 0)))
        return (sum(s[0] for s in spots) / len(spots), sum(s[1] for s in spots) / len(spots)) if spots else (0.0, 0.0)

    def leaving(self, name, end, where):
        """The unit direction edge `name` leaves its end `end` in."""
        from mtstudio.kernel.sketch_more import leaving_frame
        row = self.edges.get(name)
        if row is None:
            raise SketchError(f'{where}: there is no edge {name}')
        if end not in self.ends(name, where):
            raise SketchError(f'{where}: {end} is not an end of {name}')
        points = {key: list(value) for key, value in self.known.items()}
        if row[0] == 'line':
            edge = {'kind': 'line', 'name': name, 'points': [row[1], row[2]]}
        elif row[0] == 'arc':
            edge = {'kind': 'arc', 'name': name, 'center': row[1], 'points': [row[2], row[3]], 'cw': row[4]}
        elif row[1] == 'bspline':
            edge = {'kind': 'bspline', 'name': name, 'points': row[2], 'degree': int(row[3])}
        elif row[1] == 'conic':
            edge = {'kind': 'conic', 'name': name, 'points': row[2], 'rho_value': _number(row[3], where, None)}
        else:
            a, b = (self.at(n, where) for n in ((row[2][0], row[2][1]) if end == row[2][0] else (row[2][-1], row[2][-2])))
            return _unit(b[0] - a[0], b[1] - a[1])
        return leaving_frame(edge, end, points)[0]

    def along(self, name, fractions, where):
        """Points at fractions of the way along a line (from its first end), an arc (by angle) or a circle (from the first axis)."""
        row = self.edges[name]
        if row[0] == 'line':
            a, b = self.at(row[1], where), self.at(row[2], where)
            return [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t) for t in fractions]
        c = self.at(row[1], where)
        r = self.radius(name, where)
        if row[0] == 'circle':
            return [(c[0] + r * math.cos(2 * math.pi * t), c[1] + r * math.sin(2 * math.pi * t)) for t in fractions]
        start, sweep = _arc_angles(c, self.at(row[2], where), self.at(row[3], where), row[4])
        return [(c[0] + r * math.cos(start + sweep * t), c[1] + r * math.sin(start + sweep * t)) for t in fractions]

    def curve_points(self, name, where):
        """Points along a spline, bspline or conic as drawn."""
        row = self.edges[name]
        spots = [list(self.at(n, where)) for n in row[2]]
        if row[1] == 'spline':
            return _spline_samples(spots, len(spots) > 3 and row[2][0] == row[2][-1])
        from mtstudio.kernel.sketch_more import curve_samples
        points = {n: list(self.at(n, where)) for n in row[2]}
        edge = {'kind': row[1], 'points': row[2], 'degree': int(row[3]) if row[1] == 'bspline' else 2, 'rho_value': _number(row[3], where, None) if row[1] == 'conic' else None}
        return curve_samples(edge, points, 400)

    def at(self, name, where):
        if name not in self.known:
            raise SketchError(f'{where}: there is no point {name}')
        return self.known[name]

    def length(self, token, where, fallback):
        try:
            return _value(token, self.dimensions, where)
        except SketchError:
            return fallback

    def angle(self, token, where):
        try:
            return _angle_value(token, self.angles, where)
        except SketchError:
            return 0.0


def _point_text(name, u, v):
    return f'point {name} {float(u)!r} {float(v)!r}'


def _rectangle(tokens, where, shapes):
    usage = (f'{where}: write rectangle NAME P Q (two corners), rectangle NAME P W H (a corner, the width and the height), rectangle NAME centre C Q, '
             f'rectangle NAME centre C W H, or rectangle NAME centre U V W H (the centre as coordinates: rectangle r centre 0 0 60mm 40mm)')
    if len(tokens) < 4:
        raise SketchError(usage)
    name, rest = tokens[1], tokens[2:]
    centred = rest[0] in ('centre', 'center')
    rest = rest[1:] if centred else rest
    placed = []
    if centred and len(rest) == 4:   # the centre as coordinates (what small models write, 2026-12-07): a fixed point NAME.c there
        centre = f'{name}.c'
        cu, cv = _value(rest[0], shapes.dimensions, where), _value(rest[1], shapes.dimensions, where)
        shapes.known[centre] = (cu, cv)
        placed = [_point_text(centre, cu, cv), f'fix {centre}']
        rest = [centre, rest[2], rest[3]]
    if len(rest) not in (2, 3):
        raise SketchError(usage)
    au, av = shapes.at(rest[0], where)
    if len(rest) == 2:
        qu, qv = shapes.at(rest[1], where)
        low, high = ((2 * au - qu, 2 * av - qv), (qu, qv)) if centred else ((au, av), (qu, qv))
    else:
        w, h = shapes.length(rest[1], where, 0.02), shapes.length(rest[2], where, 0.01)
        low, high = ((au - w / 2, av - h / 2), (au + w / 2, av + h / 2)) if centred else ((au, av), (au + w, av + h))
    corners = [f'{name}.p{i}' for i in range(1, 5)]
    sides = [f'{name}.s{i}' for i in range(1, 5)]
    spots = [low, (high[0], low[1]), high, (low[0], high[1])]
    out = placed + [_point_text(corner, *spot) for corner, spot in zip(corners, spots)]
    out += [f'line {sides[i]} {corners[i]} {corners[(i + 1) % 4]}' for i in range(4)]
    out += [f'horizontal {sides[0]}', f'vertical {sides[1]}', f'horizontal {sides[2]}', f'vertical {sides[3]}']
    out.append(f'midpoint {rest[0]} {corners[0]} {corners[2]}' if centred else f'coincident {rest[0]} {corners[0]}')
    if len(rest) == 2:
        out.append(f'coincident {rest[1]} {corners[2]}')
    else:
        out += [f'dim dx {corners[0]} {corners[2]} {rest[1]}', f'dim dy {corners[0]} {corners[2]} {rest[2]}']
    return out


def _slot(tokens, where, shapes):
    if len(tokens) != 5:
        raise SketchError(f'{where}: write slot NAME C1 C2 W: the centres of the two round ends and the width')
    name, first, second, width = tokens[1:]
    (au, av), (bu, bv) = shapes.at(first, where), shapes.at(second, where)
    if first == second:
        raise SketchError(f'{where}: a slot needs two different centres')
    r = abs(shapes.length(width, where, 0.01)) / 2 or 0.005
    length = math.hypot(bu - au, bv - av)
    du, dv = ((bu - au) / length, (bv - av) / length) if length > 1e-12 else (1.0, 0.0)
    nu, nv = -dv, du
    n = lambda suffix: f'{name}.{suffix}'
    out = [_point_text(n('a1'), au + nu * r, av + nv * r), _point_text(n('b1'), au - nu * r, av - nv * r),
           _point_text(n('a2'), bu + nu * r, bv + nv * r), _point_text(n('b2'), bu - nu * r, bv - nv * r),
           f"line {n('l1')} {n('a1')} {n('a2')}", f"arc {n('k2')} {second} {n('b2')} {n('a2')}",
           f"line {n('l2')} {n('b1')} {n('b2')}", f"arc {n('k1')} {first} {n('a1')} {n('b1')}"]
    out += [f"tangent {n(line)} {n(arc)}" for line in ('l1', 'l2') for arc in ('k1', 'k2')]
    out += [f"dim radius {n('k1')} {width}*0.5", f"equal {n('k1')} {n('k2')}"]
    out += [f"line {n('c')} {first} {second}", f"construction {n('c')}"]      # the centre line between the end centres, to dimension or place the slot by
    return out


def _polygon(tokens, where, shapes):
    usage = f'{where}: write polygon NAME C N R [inscribed|circumscribed|flats] [ANGLE|free]'
    if not 5 <= len(tokens) <= 7:
        raise SketchError(usage)
    name, centre, count, size = tokens[1:5]
    try:
        sides = int(count)
    except ValueError:
        raise SketchError(f'{where}: the number of sides, {count!r}, is not a whole number') from None
    if not 3 <= sides <= 64:
        raise SketchError(f'{where}: a polygon has 3 to 64 sides')
    mode, angle = 'inscribed', '0'
    for extra in tokens[5:]:
        if extra in ('inscribed', 'circumscribed', 'flats'):
            mode = extra
        else:
            angle = extra
    factor = {'inscribed': 1.0, 'circumscribed': 1 / math.cos(math.pi / sides), 'flats': 0.5 / math.cos(math.pi / sides)}[mode]
    cu, cv = shapes.at(centre, where)
    radius = abs(shapes.length(size, where, 0.01)) * factor or 0.01
    start = 0.0 if angle == 'free' else shapes.angle(angle, where)
    corners, edges = [f'{name}.p{i}' for i in range(1, sides + 1)], [f'{name}.s{i}' for i in range(1, sides + 1)]
    out = [_point_text(corner, cu + radius * math.cos(start + 2 * math.pi * i / sides), cv + radius * math.sin(start + 2 * math.pi * i / sides)) for i, corner in enumerate(corners)]
    out += [f'line {edges[i]} {corners[i]} {corners[(i + 1) % sides]}' for i in range(sides)]
    out += [f'circle {name}.c {centre} {radius!r}', f'construction {name}.c', f'dim radius {name}.c {size}' + (f'*{factor!r}' if factor != 1.0 else '')]
    out += [f'online {corner} {name}.c' for corner in corners]
    out += [f'equal {edges[0]} {edge}' for edge in edges[1:]]
    if angle != 'free':
        out += [f'line {name}.r {centre} {corners[0]}', f'construction {name}.r', f'dim angle {name}.r {angle}']
    return out


SHORTHANDS = {'rectangle': _rectangle, 'slot': _slot, 'polygon': _polygon}
# P3 shorthands (sketch_variants): whole new words, and new forms of line, circle, arc, rectangle, slot and polygon told apart by their
# second word and their length, so every statement that was valid before reads exactly as it did.
NEW_SHORTHANDS = ('cline', 'xline', 'ray', 'offset', 'divide', 'equation', 'aerofoil', 'regular', 'blend', 'eslot', 'earc')


def _maker(tokens):
    """The function that writes out a shorthand statement, or None for a plain statement."""
    head, n = tokens[0], len(tokens)
    mode = tokens[2] if n > 2 else None
    if head not in SHORTHANDS and head not in NEW_SHORTHANDS and head not in ('line', 'circle', 'arc'):
        return None
    from mtstudio.kernel import sketch_variants as variants
    if head == 'rectangle':
        base = (lambda t, w, s: variants.rectangle_rotated(t, w, s) if len(t) > 2 and t[2] == 'rotated' else _rectangle(t, w, s))
        if n >= 6 and tokens[-2] == 'round':
            return lambda t, w, s: variants.rounded(t, w, s, base)
        if n >= 6 and tokens[-2] == 'chamfer':
            return lambda t, w, s: variants.chamfered(t, w, s, base)
        return base
    if head == 'slot':
        return (lambda t, w, s: variants.slot_variant(t, w, s, _slot)) if n >= 6 and mode in ('centre', 'center', 'overall', 'arc', 'threepoint') else _slot
    if head == 'polygon':
        return variants.polygon_edge if n == 6 and mode == 'edge' and not tokens[3].lstrip('-').isdigit() else _polygon
    if head == 'line':
        return variants.line_midpoint if n == 5 and mode == 'midpoint' else None
    if head == 'circle':
        return variants.circle_variant if n >= 5 and mode in ('through', 'diameter', 'tangent') else None
    if head == 'arc':
        return variants.arc_variant if n == 6 and mode in ('through', 'tangent') and tokens[5] != 'cw' else None
    if head in ('cline', 'xline', 'ray'):
        return lambda t, w, s: variants.construction_line(t, w, s, infinite={'xline': 'infinite', 'ray': 'oneway'}.get(t[0]))
    return getattr(variants, head)


_PLACE = re.compile(r'[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?(mm|cm|m|in)?')


def _split(text):
    from mtstudio.kernel.sketch_more import split
    return split(text)


_SHOWN_AS = ('ordinate', 'flip', 'hidden')      # after `at DU DV`: how the editor draws a dimension, not geometry


def _statements(entities, dimensions, angles):
    """The statements as (tokens, where), with each shorthand written out as the plain statements it stands for (they keep its `where`)."""
    rows = []
    for number, text in enumerate(entities, 1):
        tokens = _split(text)
        if tokens and tokens[0] in ('dim', 'ref'):
            # `... at DU DV ordinate|flip|hidden`: how the editor draws the value (an ordinate leader, arrowheads flipped, the value hidden;
            # audit SK-058 / SK-060, 2026-12-08). Words of the drawing only, each once, after the place; the place is checked below.
            words = 0
            while len(tokens) - words >= 7 and tokens[-1 - words] in _SHOWN_AS and tokens[-1 - words] not in tokens[len(tokens) - words:]:
                words += 1
            if words and tokens[-3 - words] == 'at':
                tokens = tokens[:-words]
        if tokens and tokens[0] in ('dim', 'ref') and len(tokens) >= 6 and tokens[-3] == 'at':
            # `dim ... V at DU DV`: where the editor draws the value, from the middle of what it measures. Not geometry: left out here.
            if not all(_PLACE.fullmatch(token) for token in tokens[-2:]):
                raise SketchError(f'Sketch statement {number} ("{text}"): write at DU DV with two lengths, for example at 0mm 12mm')
            tokens = tokens[:-3]
        if tokens:
            from mtstudio.kernel import sketch_grammar
            sketch_grammar.check(tokens, f'Sketch statement {number} ("{text}")')      # the statement's shape, from the one grammar
            rows.append((tokens, f'Sketch statement {number} ("{text}")'))
    if not any(_maker(tokens) is not None for tokens, _ in rows):
        return rows
    shapes, out = _Shapes(rows, dimensions, angles), []
    for tokens, where in rows:
        maker = _maker(tokens)
        if maker is None:
            out.append((tokens, where))
            continue
        for text in maker(tokens, where, shapes):
            made = _split(text)
            out.append((made, where))
            if made[0] == 'point':
                shapes.known[made[1]] = (float(made[2]), float(made[3]))
            shapes.register(made)
    return out


def parse(entities, dimensions=None, angles=None):
    """The statements as {points, fixed, edges, constraints, fillets}. Point references are resolved through `coincident`. The
    dimensions and angles, when given, only place the points a shorthand (rectangle, slot, polygon) adds near where they will end up."""
    if not isinstance(entities, list) or len(entities) > MAX_STATEMENTS:
        raise SketchError(f'A sketch needs an ordered list of at most {MAX_STATEMENTS} statements')
    points, fixed, edges, constraints, merged = {ORIGIN: [0.0, 0.0]}, {ORIGIN}, {}, [], {}
    rows, pairs, fillets, construction, fixed_curves = [], [], [], [], []
    statements = _statements(entities, dimensions, angles)
    if len(statements) > 4 * MAX_STATEMENTS:
        raise SketchError(f'A sketch needs an ordered list of at most {MAX_STATEMENTS} statements')
    named = {tokens[1] for tokens, _ in statements if len(tokens) > 1 and tokens[0] in ('point', 'line', 'axis', 'arc', 'circle', 'ellipse', 'spline', 'fillet',
                                                                                           'bspline', 'conic', 'chamfer')}
    regions, canvases, infinite, arc_where = [], [], [], {}
    for axis, (du, dv) in BUILTIN_AXES.items():      # H and V, unless the sketch has its own
        if axis not in named and f'__{axis}' not in named:
            points[f'__{axis}'] = [du, dv]
            fixed.add(f'__{axis}')
            edges[axis] = {'kind': 'line', 'name': axis, 'points': [ORIGIN, f'__{axis}'], 'construction': True, 'builtin': True}
    for tokens, where in statements:
        rows.append((tokens, where))
        if tokens[0] == 'point':
            if len(tokens) not in (4, 5) or (len(tokens) == 5 and tokens[4] != 'fixed'):
                raise SketchError(f'{where}: write point NAME U V [fixed]')
            if tokens[1] in points:
                raise SketchError(f'{where}: point {tokens[1]} already exists')
            points[tokens[1]] = [_number(tokens[2], where), _number(tokens[3], where)]
            if len(tokens) == 5:
                fixed.add(tokens[1])
        elif tokens[0] == 'coincident':
            if len(tokens) != 3:
                raise SketchError(f'{where}: write coincident P Q')
            pairs.append((tokens[1], tokens[2], where))
        elif tokens[0] in ('fillet', 'chamfer') and len(tokens) > 1:      # its points exist from the start, so any statement can name them
            for suffix in (('t1', 't2', 'c') if tokens[0] == 'fillet' else ('t1', 't2')):
                if f'{tokens[1]}.{suffix}' in points:
                    raise SketchError(f'{where}: point {tokens[1]}.{suffix} already exists')
                points[f'{tokens[1]}.{suffix}'] = [0.0, 0.0]

    # `coincident P Q` makes P and Q one point. The first name of a group stands for it; a pair that is already one point, or a point
    # joined to itself, changes nothing, so a cycle can never loop.
    def root(name):
        while name in merged:
            name = merged[name]
        return name

    for first, second, where in pairs:
        for name in (first, second):
            if name not in points:
                raise SketchError(f'{where}: there is no point {name}')
        a, b = root(first), root(second)
        if a != b:
            merged[b] = a
    for edge in edges.values():       # the built-in axes start at the origin, whatever point it has been joined to
        edge['points'][0] = root(ORIGIN)

    def point(name, where):
        found = root(name)
        if found not in points:
            raise SketchError(f'{where}: there is no point {name}')
        return found

    def edge_name(name, where):
        if name in edges and not edges[name].get('builtin'):
            raise SketchError(f'{where}: {name} already exists')
        return name

    def straight(name):
        return name in edges and edges[name]['kind'] in STRAIGHT

    for tokens, where in rows:
        kind = tokens[0]
        if kind in ('point', 'coincident'):
            continue
        if kind == 'fix':
            if len(tokens) != 2:
                raise SketchError(f'{where}: write fix P')
            fixed.add(point(tokens[1], where))
        elif kind in ('line', 'axis'):
            if len(tokens) != 4:
                raise SketchError(f'{where}: write {kind} NAME P Q')
            a, b = point(tokens[2], where), point(tokens[3], where)
            if a == b:
                raise SketchError(f'{where}: the two ends are the same point')
            edges[edge_name(tokens[1], where)] = {'kind': kind, 'name': tokens[1], 'points': [a, b]}
        elif kind == 'arc':
            if len(tokens) not in (5, 6) or (len(tokens) == 6 and tokens[5] != 'cw'):
                raise SketchError(f'{where}: write arc NAME C P Q [cw]')
            c, a, b = (point(name, where) for name in tokens[2:5])
            if a == b:
                raise SketchError(f'{where}: start and end are the same point; use a circle')
            if c in (a, b):
                # docs/harness/21: the pawn's and king's head arcs, centred on their own end; the solver only said "cannot all be met"
                raise SketchError(f'{where}: arc {tokens[1]} is centred on its own end {tokens[2]}: an arc turns about a point of its own; name '
                                  'a point at the middle of the round (for a ball on the axis, a point on the axis) and use it as the centre')
            edges[edge_name(tokens[1], where)] = {'kind': 'arc', 'name': tokens[1], 'center': c, 'points': [a, b], 'cw': len(tokens) == 6}
            arc_where[tokens[1]] = where
        elif kind == 'circle':
            if len(tokens) != 4:
                raise SketchError(f'{where}: write circle NAME C R')
            radius = _number(tokens[3], where)
            if radius <= 0:
                raise SketchError(f'{where}: the radius must be positive')
            edges[edge_name(tokens[1], where)] = {'kind': 'circle', 'name': tokens[1], 'center': point(tokens[2], where), 'radius': radius}
        elif kind == 'ellipse':
            if len(tokens) not in (5, 6):
                raise SketchError(f'{where}: write ellipse NAME C A B [D]: half-axis A along D degrees from the first axis, half-axis B across it')
            edges[edge_name(tokens[1], where)] = {'kind': 'ellipse', 'name': tokens[1], 'center': point(tokens[2], where), 'major': tokens[3], 'minor': tokens[4],
                                                 'angle': tokens[5] if len(tokens) == 6 else '0', 'where': where}
        elif kind == 'fixcurve' and len(tokens) == 2:
            fixed_curves.append((tokens[1], where))
        elif kind == 'construction':
            if len(tokens) < 2:
                raise SketchError(f'{where}: write construction E [F ...]: the edges that only help the solver')
            construction += [(name, where) for name in tokens[1:]]
        elif kind == 'fillet':
            if len(tokens) not in (4, 5):
                raise SketchError(f'{where}: write fillet NAME E F R (two edges that meet) or fillet NAME P R (the corner point)')
            name = edge_name(tokens[1], where)
            fillets.append({'name': name, 'refs': tokens[2:-1], 'value': tokens[-1], 'where': where, 'made': [point(f'{name}.{s}', where) for s in ('t1', 't2', 'c')]})
            # the arc exists from here on (later statements may name it); where it runs is settled once every edge is known (_place_fillets)
            edges[name] = {'kind': 'arc', 'name': name, 'center': fillets[-1]['made'][2], 'points': fillets[-1]['made'][:2], 'cw': False, 'fillet': True}
        elif kind == 'tangent':
            names = tokens[1:3] if len(tokens) == 4 else tokens[1:]
            if len(names) != 2 or any(name not in edges or edges[name]['kind'] not in STRAIGHT + ROUND for name in names) or names[0] == names[1]:
                raise SketchError(f'{where}: write tangent E F (or tangent E F P, touching at point P) with a line and a circle or arc, or two circles/arcs')
            if all(straight(name) for name in names):
                raise SketchError(f'{where}: two lines cannot be tangent; use parallel, or coincident ends')
            shared = [point(tokens[3], where)] if len(tokens) == 4 else \
                [name for name in edges[names[0]].get('points', []) if name in edges[names[1]].get('points', [])]
            # edges that share an end touch there: held as "the radius there is square to the line" (or the centres and the end in a row),
            # which, unlike the distance from the centre, is not flat where it is met
            constraints.append({'kind': 'tangent', 'edges': names, 'at': shared[0] if shared else None, 'text': ' '.join(tokens)})
        elif kind in P3_STATEMENTS:
            made = _p3_statement(tokens, where, point, edges, edge_name, constraints, fillets, construction, regions, canvases, infinite)
            if made is not None:
                edges.update(made)
        elif kind == 'spline':
            pulls = {}
            body, handle_rows = spline_handles(tokens, pulls)
            if len(body) < 4:
                raise SketchError(f'{where}: write spline NAME P1 P2 ... with at least two points')
            names = [point(name, where) for name in body[2:]]
            if any(a == b for a, b in zip(names, names[1:])):
                raise SketchError(f'{where}: the same point is listed twice in a row')
            closed = len(names) > 3 and names[0] == names[-1]
            edge = {'kind': 'spline', 'name': tokens[1], 'points': names, 'closed': closed}
            if handle_rows:      # P15: tangent handles: the curve leaves these fit points in a set direction
                vertices = names[:-1] if closed else names
                handles = {}
                for at, turn in handle_rows:
                    if at not in vertices:
                        raise SketchError(f'{where}: handle {at}: {at} is not a point of the spline')
                    handles[vertices.index(at)] = _angle_value(turn, angles or [], where)
                edge['handles'] = handles
                if pulls:      # audit SK-069: how hard each handle pulls; a plain handle keeps the natural pull
                    edge['pulls'] = {vertices.index(at): weight for at, weight in pulls.items()}
            edges[edge_name(tokens[1], where)] = edge
        elif kind in ('horizontal', 'vertical'):
            if len(tokens) == 2 and tokens[1] in edges and edges[tokens[1]]['kind'] in ('line', 'axis'):
                a, b = edges[tokens[1]]['points']
            elif len(tokens) == 3:
                a, b = point(tokens[1], where), point(tokens[2], where)
            else:
                raise SketchError(f'{where}: write {kind} LINE or {kind} P Q')
            constraints.append({'kind': kind, 'a': a, 'b': b, 'text': ' '.join(tokens)})
        elif kind in ('parallel', 'perpendicular'):
            if len(tokens) != 3 or any(name not in edges or edges[name]['kind'] not in ('line', 'axis') for name in tokens[1:]):
                raise SketchError(f'{where}: write {kind} L M, where both are lines')
            if tokens[1] == tokens[2]:
                raise SketchError(f'{where}: name two different lines')
            constraints.append({'kind': kind, 'lines': [list(edges[name]['points']) for name in tokens[1:]], 'text': ' '.join(tokens)})
        elif kind == 'equal':
            if len(tokens) < 3 or any(name not in edges for name in tokens[1:]) or len(set(tokens[1:])) != len(tokens) - 1:
                raise SketchError(f'{where}: write equal E F [G ...] with two or more different edges')
            # not `straight`: that name is the helper above, and rebinding it here broke every `tangent` after an `equal` ("'set' object is not callable")
            straight_kinds, round_ = {'line', 'axis'}, {'arc', 'circle'}
            if not ({edges[name]['kind'] for name in tokens[1:]} <= straight_kinds or {edges[name]['kind'] for name in tokens[1:]} <= round_):
                raise SketchError(f'{where}: equal takes lines only, or circles/arcs only')
            # equal E F G ...: each one equal to the one before (a chain, not a star on the first: the same lengths, but each equation shares
            # unknowns with its two neighbours only, so the solve's system stays banded; 40 equal lines, audit SK-052)
            for before, other in zip(tokens[1:], tokens[2:]):
                pair = [before, other]
                # a line's length is the length it has now: a fillet cut back later keeps measuring to the corner
                constraints.append({'kind': 'equal', 'edges': pair, 'spans': [list(edges[name]['points']) for name in pair] if edges[tokens[1]]['kind'] in straight_kinds else None,
                                    'text': ' '.join(tokens)})
        elif kind == 'online' and len(tokens) == 3 and tokens[2] in edges and edges[tokens[2]]['kind'] in CURVE_KINDS:
            # a point on a spline, bspline or conic: where a line trimmed or extended to the curve ends (the curve cuts it there)
            constraints.append({'kind': 'oncurve', 'a': point(tokens[1], where), 'edge': tokens[2], 'text': ' '.join(tokens)})
        elif kind == 'online' and len(tokens) == 3 and tokens[2] in edges and edges[tokens[2]]['kind'] in ('arc', 'circle'):
            constraints.append({'kind': 'oncurve', 'a': point(tokens[1], where), 'edge': tokens[2], 'text': ' '.join(tokens)})
        elif kind == 'midpoint' and len(tokens) == 4:
            a, b = point(tokens[2], where), point(tokens[3], where)
            if a == b:
                raise SketchError(f'{where}: name two different points')
            constraints.append({'kind': 'midpoint', 'a': point(tokens[1], where), 'line': [a, b], 'text': ' '.join(tokens)})
        elif kind == 'midpoint' and len(tokens) == 3 and tokens[2] in edges and edges[tokens[2]]['kind'] == 'arc':
            constraints.append({'kind': 'arcmid', 'a': point(tokens[1], where), 'edge': tokens[2], 'text': ' '.join(tokens)})
        elif kind in ('midpoint', 'online'):
            if len(tokens) != 3 or tokens[2] not in edges or edges[tokens[2]]['kind'] not in ('line', 'axis'):
                if kind == 'midpoint':
                    raise SketchError(f'{where}: write midpoint P L (a line), midpoint P A B (two points) or midpoint P K (an arc)')
                raise SketchError(f'{where}: write {kind} P L, where L is a line' + (' (or a circle or arc)' if kind == 'online' else ''))
            constraints.append({'kind': kind, 'a': point(tokens[1], where), 'line': list(edges[tokens[2]]['points']), 'text': ' '.join(tokens)})
        elif kind == 'symmetric' and len(tokens) == 4 and tokens[1] in edges and tokens[2] in edges and root(tokens[1]) not in points:
            constraints += _symmetric_edges(tokens, where, edges, points)
        elif kind == 'symmetric':
            if len(tokens) != 4 or tokens[3] not in edges or edges[tokens[3]]['kind'] not in ('line', 'axis'):
                raise SketchError(f'{where}: write symmetric P Q L, where L is a line (or symmetric E F L for two lines, arcs or circles)')
            first, second = point(tokens[1], where), point(tokens[2], where)
            if first == second:
                raise SketchError(f'{where}: name two different points')
            constraints.append({'kind': 'symmetric', 'a': first, 'b': second, 'line': list(edges[tokens[3]]['points']), 'text': ' '.join(tokens)})
        elif kind in ('dim', 'ref'):
            driven = kind == 'ref'
            # `... condition min K [max L]` (audit SK-010): a distance to the near or far side of a circle or arc instead of its centre
            arcs = []
            if 'condition' in tokens:
                cut = tokens.index('condition')
                arcs, tokens = tokens[cut + 1:], tokens[:cut]
                if len(tokens) < 2 or tokens[1] != 'distance':
                    raise SketchError(f'{where}: only dim distance takes a condition (min or max to the side of a circle or arc)')
            if driven:
                if len(tokens) < 3:
                    raise SketchError(f'{where}: write ref KIND ..., a dim statement without its value, for example ref distance P Q')
                tokens = ['dim', *tokens[1:], '0']      # parsed as the same dimension with a value of nothing: it is only measured
            if len(tokens) < 4:
                raise SketchError(f'{where}: write dim dx|dy|distance P Q V or dim radius E V')
            if tokens[1] in ('dx', 'dy', 'distance'):
                if len(tokens) != 5:
                    raise SketchError(f'{where}: write dim {tokens[1]} P Q V')
                a, b = point(tokens[2], where), point(tokens[3], where)
                constraints.append({'kind': tokens[1], 'a': a, 'b': b, 'value': tokens[4], 'where': where, 'text': ' '.join(tokens)})
                if arcs:
                    constraints[-1]['arcs'] = _arc_conditions(arcs, a, b, edges, point, where)
                    constraints[-1]['text'] += ' condition ' + ' '.join(arcs)
            elif tokens[1] == 'angle':
                if len(tokens) not in (4, 5):
                    raise SketchError(f'{where}: write dim angle L M D or dim angle L D')
                names = tokens[2:-1]
                if any(name not in edges or edges[name]['kind'] not in ('line', 'axis') for name in names) or len(set(names)) != len(names):
                    raise SketchError(f'{where}: an angle is between two different lines, or one line and the first axis')
                if tokens[-1].startswith('#'):
                    raise SketchError(f'{where}: an angle is degrees as a plain number, or @i from the angles list; #i is for lengths')
                constraints.append({'kind': 'angle', 'lines': [list(edges[name]['points']) for name in names], 'value': tokens[-1], 'where': where, 'text': ' '.join(tokens)})
            elif tokens[1] == 'corner':
                if len(tokens) != 5 or not all(straight(name) for name in tokens[2:4]) or tokens[2] == tokens[3]:
                    raise SketchError(f'{where}: write dim corner L M D, where L and M are two lines that meet at a point')
                first, second = (edges[name]['points'] for name in tokens[2:4])
                shared = [name for name in first if name in second]
                if len(shared) != 1:
                    raise SketchError(f'{where}: lines {tokens[2]} and {tokens[3]} do not meet at a point; use dim angle')
                if tokens[-1].startswith('#'):
                    raise SketchError(f'{where}: an angle is degrees as a plain number, or @i from the angles list; #i is for lengths')
                ends = [next(name for name in first if name != shared[0]), next(name for name in second if name != shared[0])]
                constraints.append({'kind': 'corner', 'at': shared[0], 'ends': ends, 'value': tokens[-1], 'where': where, 'text': ' '.join(tokens)})
            elif tokens[1] == 'anglepts':
                if len(tokens) != 6:
                    raise SketchError(f'{where}: write dim anglepts P V Q D')
                first, corner, second = (point(name, where) for name in tokens[2:5])
                if len({first, corner, second}) != 3:
                    raise SketchError(f'{where}: an angle at a point needs three different points')
                if tokens[-1].startswith('#'):
                    raise SketchError(f'{where}: an angle is degrees as a plain number, or @i from the angles list; #i is for lengths')
                constraints.append({'kind': 'corner', 'directed': True, 'at': corner, 'ends': [first, second], 'value': tokens[-1], 'where': where, 'text': ' '.join(tokens)})
            elif tokens[1] in ('gap', 'between'):
                if len(tokens) != 5 or not straight(tokens[3]):
                    raise SketchError(f'{where}: write dim {tokens[1]} ' + ('P L V, where L is a line' if tokens[1] == 'gap' else 'L M V, where L and M are lines'))
                if tokens[1] == 'gap':
                    measured, along = [point(tokens[2], where)], tokens[3]
                else:
                    if not straight(tokens[2]) or tokens[2] == tokens[3]:
                        raise SketchError(f'{where}: write dim between L M V, where L and M are two different lines')
                    measured, along = list(edges[tokens[3]]['points']), tokens[2]
                constraints.append({'kind': 'linegap', 'a': measured[0], 'measured': measured, 'line': list(edges[along]['points']), 'value': tokens[4], 'where': where, 'text': ' '.join(tokens)})
            elif tokens[1] in ('arclength', 'arcangle'):
                if len(tokens) != 4 or tokens[2] not in edges or edges[tokens[2]]['kind'] != 'arc':
                    raise SketchError(f'{where}: write dim {tokens[1]} E V, where E is an arc')
                if tokens[1] == 'arcangle' and tokens[3].startswith('#'):
                    raise SketchError(f'{where}: an angle is degrees as a plain number, or @i from the angles list; #i is for lengths')
                constraints.append({'kind': tokens[1], 'edge': tokens[2], 'value': tokens[3], 'where': where, 'text': ' '.join(tokens)})
            elif tokens[1] == 'pathlength':      # audit SK-057 (round 3): the length of a path of edges
                names = tokens[2:-1]
                if len(names) < 1 or any(name not in edges or edges[name]['kind'] not in (*STRAIGHT, *ROUND) for name in names) or len(set(names)) != len(names):
                    raise SketchError(f'{where}: write dim pathlength E F ... V, where E, F ... are different lines, arcs or circles')
                constraints.append({'kind': 'pathlength', 'edges': names, 'value': tokens[-1], 'where': where, 'text': ' '.join(tokens)})
            elif tokens[1] == 'doubleangle':      # audit SK-057 (round 3): an angle doubled about a centre line
                if len(tokens) != 5 or not all(straight(name) for name in tokens[2:4]) or tokens[2] == tokens[3]:
                    raise SketchError(f'{where}: write dim doubleangle L C D, where L is a line and C the centre line it is mirrored in')
                if tokens[-1].startswith('#'):
                    raise SketchError(f'{where}: an angle is degrees as a plain number, or @i from the angles list; #i is for lengths')
                constraints.append({'kind': 'doubleangle', 'lines': [list(edges[tokens[3]]['points']), list(edges[tokens[2]]['points'])], 'value': tokens[-1], 'where': where, 'text': ' '.join(tokens)})
            elif tokens[1] == 'offset':
                if len(tokens) != 5 or any(n not in edges or edges[n]['kind'] not in ROUND for n in tokens[2:4]) or tokens[2] == tokens[3]:
                    raise SketchError(f'{where}: write dim offset E F V: the radii of circles/arcs E and F differ by V')
                constraints.append({'kind': 'radiusgap', 'edges': tokens[2:4], 'value': tokens[4], 'where': where, 'text': ' '.join(tokens)})
            elif tokens[1] in ('major', 'minor'):      # P15: an ellipse's half-axes as dimensions (they set the ellipse's A or B)
                if len(tokens) != 4 or tokens[2] not in edges or edges[tokens[2]]['kind'] != 'ellipse':
                    raise SketchError(f'{where}: write dim {tokens[1]} E V, where E is an ellipse (V is its half-axis {"A" if tokens[1] == "major" else "B"})')
                if driven:
                    constraints.append({'kind': 'ellipseaxis', 'edge': tokens[2], 'axis': tokens[1], 'where': where, 'text': ' '.join(tokens)})
                else:
                    edges[tokens[2]]['major' if tokens[1] == 'major' else 'minor'] = tokens[3]
                    continue
            elif tokens[1] in ('radius', 'diameter'):
                if len(tokens) != 4 or tokens[2] not in edges or edges[tokens[2]]['kind'] not in ('arc', 'circle'):
                    raise SketchError(f'{where}: write dim {tokens[1]} E V, where E is a circle or arc')
                value = tokens[3] if tokens[1] == 'radius' else f'{tokens[3]}*0.5'
                constraints.append({'kind': 'radius', 'edge': tokens[2], 'value': value, 'where': where, 'text': ' '.join(tokens)})
            else:
                raise SketchError(f'{where}: unknown dimension {tokens[1]!r}; use dx, dy, distance, radius, diameter, angle, corner, anglepts, gap, between, arclength, arcangle, pathlength, doubleangle, offset, major or minor')
            if driven:
                constraints[-1]['driven'] = True
                constraints[-1]['scale'] = 2.0 if tokens[1] in ('diameter', 'doubleangle') else 1.0      # a doubled angle measures its half
                constraints[-1]['text'] = ' '.join(['ref', *tokens[1:-1], *(['condition', *arcs] if arcs else [])])
        else:
            raise SketchError(f'{where}: unknown statement {kind!r}')
    for name, where in fixed_curves:
        edge = edges.get(name)
        if not edge or edge.get('builtin'):
            raise SketchError(f'{where}: choose a sketch curve to fix')
        fixed.update(edge.get('points', []))
        if 'center' in edge:
            fixed.add(edge['center'])
        if edge['kind'] == 'circle':
            constraints.append({'kind': 'radius', 'edge': name, 'value': str(edge['radius']), 'where': where, 'text': f'fixcurve {name}'})
    for name, where, *_ in construction + infinite:
        glyphs = [key for key in edges if key.startswith(f'{name}.g') and edges[key]['kind'] == 'outline'] if name not in edges else []
        if (name not in edges or edges[name].get('builtin')) and not glyphs:
            raise SketchError(f'{where}: there is no edge {name}')
        for key in glyphs or [name]:
            edges[key]['construction'] = True
    for name, where, *oneway in infinite:
        if edges[name]['kind'] not in STRAIGHT:
            raise SketchError(f'{where}: only a line can be drawn without ends ({name} is a {edges[name]["kind"]})')
        edges[name]['infinite'] = True
        if oneway:
            edges[name]['ray'] = True       # drawn on past its second point only: its first point is where it starts
    _fixed_arcs(points, {root(name) for name in fixed}, edges, constraints, arc_where)
    fillets = [_fillet_row(row, edges, point, fillets) for row in fillets]
    _place_fillets(points, edges, constraints, fillets, dimensions)
    return {'points': {name: list(value) for name, value in points.items() if name not in merged}, 'fixed': {root(name) for name in fixed}, 'edges': edges,
            'constraints': constraints, 'fillets': fillets, 'regions': regions, 'canvases': canvases}


def _arc_conditions(words, a, b, edges, point, where):
    """The words after `condition` of a distance (audit SK-010): pairs of min|max and a circle or arc whose centre is P or Q, at most one for
    each end. [(sign, edge)]: -1 min (the near side, the centre distance less the radius), +1 max (the far side). `centre` is the plain
    distance and adds nothing."""
    usage = f'{where}: write condition min|max K [min|max L], where K and L are circles or arcs centred on the two points measured'
    if not words or len(words) % 2:
        raise SketchError(usage)
    out, ends = [], set()
    for condition, name in zip(words[::2], words[1::2]):
        if condition not in ('centre', 'min', 'max') or name not in edges or edges[name]['kind'] not in ROUND:
            raise SketchError(usage)
        centre = point(edges[name]['center'], where)
        if centre not in (a, b) or centre in ends:
            raise SketchError(f'{where}: {name} is not centred on {"one of the points measured" if centre not in (a, b) else "an end of its own"}: '
                              'each end takes the condition of one circle or arc centred on it')
        ends.add(centre)
        if condition != 'centre':
            out.append((-1.0 if condition == 'min' else 1.0, name))
    return out


def _fixed_arcs(points, fixed, edges, constraints, arc_where):
    """An arc whose centre and ends are all fixed must already be one: its ends the same distance from its centre, and any radius it is
    given that distance. Said with the sizes, before the solver can only say that the constraints cannot all be met (docs/harness/21:
    the queen's dome arc, ends 7 and 9.5 mm from a fixed centre)."""
    radii = {row['edge']: row for row in constraints if row.get('kind') == 'radius' and not str(row.get('text', '')).startswith('fixcurve')}
    for name, edge in edges.items():
        if edge.get('kind') != 'arc' or not {edge['center'], *edge['points']} <= fixed:
            continue
        reach = [math.dist(points[edge['center']], points[end]) for end in edge['points']]
        where = arc_where.get(name, f'arc {name}')
        if abs(reach[0] - reach[1]) > 1e-5:
            raise SketchError(f'{where}: arc {name}: its ends are {reach[0] * 1000:.3g} and {reach[1] * 1000:.3g} mm from its centre {edge["center"]}, and all three '
                              "are fixed: an arc's ends are the same distance from its centre; move one, or leave a point free")
        row = radii.get(name)
        token = str(row.get('value', '')) if row else ''
        if row and not token.startswith('#') and '*' not in token:
            try:
                radius = _number(token, where)
            except SketchError:
                continue
            if abs(radius - reach[0]) > 1e-5:
                raise SketchError(f'{where}: arc {name}: radius {radius * 1000:g} mm, but its fixed ends are {reach[0] * 1000:.3g} mm from its '
                                  'fixed centre: leave the radius out (the points say it), or move the centre')


def _symmetric_edges(tokens, where, edges, points):
    """symmetric E F L for two curves: their matching ends (and centres) are mirror images in line L, and circles and arcs stay the same size.
    Ends are matched by where they are drawn: each end of E with the end of F nearest its mirror image."""
    first, second, mirror = (edges[name] for name in tokens[1:])
    if mirror['kind'] not in ('line', 'axis'):
        raise SketchError(f'{where}: write symmetric E F L, where L is a line')
    kinds = {first['kind'], second['kind']}
    if not (kinds <= {'line', 'axis'} or kinds <= {'arc'} or kinds <= {'circle'}):
        raise SketchError(f'{where}: symmetric E F L takes two lines, two arcs or two circles')
    a, b = (points[name] for name in mirror['points'])
    du, dv = b[0] - a[0], b[1] - a[1]
    size = du * du + dv * dv
    if size <= 1e-24:
        raise SketchError(f'{where}: the mirror line {tokens[3]} has no length')

    def image(p):
        t = ((p[0] - a[0]) * du + (p[1] - a[1]) * dv) / size
        foot = (a[0] + t * du, a[1] + t * dv)
        return (2 * foot[0] - p[0], 2 * foot[1] - p[1])
    text, line, rows = ' '.join(tokens), list(mirror['points']), []
    pairs = []
    if first['kind'] in ('arc', 'circle'):
        pairs.append((first['center'], second['center']))
    if first['kind'] != 'circle':
        ends_f, ends_s = list(first['points']), list(second['points'])
        straight_pair = math.dist(image(points[ends_f[0]]), points[ends_s[0]]) + math.dist(image(points[ends_f[1]]), points[ends_s[1]])
        crossed_pair = math.dist(image(points[ends_f[0]]), points[ends_s[1]]) + math.dist(image(points[ends_f[1]]), points[ends_s[0]])
        pairs += list(zip(ends_f, ends_s if straight_pair <= crossed_pair else ends_s[::-1]))
    for p, q in pairs:
        if p == q:      # an end on the mirror line, shared by both
            rows.append({'kind': 'online', 'a': p, 'line': line, 'text': text})
        else:
            rows.append({'kind': 'symmetric', 'a': p, 'b': q, 'line': line, 'text': text})
    if first['kind'] == 'circle':
        rows.append({'kind': 'equal', 'edges': [tokens[1], tokens[2]], 'spans': None, 'text': text})
    return rows


P3_RULES = ('concentric', 'collinear', 'bisect', 'radiusgap', 'along', 'smooth', 'curvature', 'equallength')
P3_STATEMENTS = ('bspline', 'conic', 'text', 'infinite', 'oneway', 'weight', 'region', 'canvas', 'concentric', 'collinear', 'bisect', 'along', 'smooth', 'curvature', 'chamfer', 'equallength')


def _p3_statement(tokens, where, point, edges, edge_name, constraints, fillets, construction, regions, canvases, infinite):
    """The statements added by P3 that parse() reads in place: new curves, new rules, chamfers, regions, text and canvases. New edges
    come back as {name: edge}; everything else is appended to the lists it belongs in."""
    from mtstudio.kernel import sketch_more as more
    kind, text = tokens[0], ' '.join(tokens)
    round_kinds = ('arc', 'circle', 'ellipse')
    if kind == 'bspline':
        degree_text, knot_texts, rest = more.bspline_words(tokens[2:])
        try:
            degree = int(degree_text)
        except ValueError:
            raise SketchError(f'{where}: write bspline NAME [degree D] [knots K1 ...] P1 P2 ... (control points)') from None
        if not 1 <= degree <= 9:
            raise SketchError(f'{where}: a bspline has degree 1 to 9')
        if len(rest) < 2:
            raise SketchError(f'{where}: write bspline NAME [degree D] [knots K1 ...] P1 P2 ... with at least two control points')
        names = [point(name, where) for name in rest]
        if any(a == b for a, b in zip(names, names[1:])):
            raise SketchError(f'{where}: the same point is listed twice in a row')
        edge = {'kind': 'bspline', 'name': tokens[1], 'points': names, 'degree': more.bspline_degree(len(names), degree),
                'closed': len(names) > 3 and names[0] == names[-1]}
        if knot_texts is not None:       # its own inner knots: an exact degree elevation (the editor's Elevate degree) writes them
            try:
                edge['knots'] = [float(value) for value in knot_texts]
                more.given_knots(edge['knots'], len(names), edge['degree'])
            except ValueError as error:
                raise SketchError(f'{where}: {error}') from None
        return {edge_name(tokens[1], where): edge}
    if kind == 'weight':          # AutoCAD's SPLINEDIT weight: a control point of a bspline pulls the curve harder (W > 1) or less (W < 1)
        if len(tokens) != 4:
            raise SketchError(f'{where}: write weight E P W: bspline E is pulled towards its control point P by W (1 is plain, above 1 harder)')
        edge = edges.get(tokens[1])
        if edge is None or edge['kind'] != 'bspline':
            raise SketchError(f'{where}: {tokens[1]} is not a bspline written before this (weights are for control-point splines)')
        name = point(tokens[2], where)
        if name not in edge['points']:
            raise SketchError(f'{where}: {tokens[2]} is not a control point of {tokens[1]} (they are {", ".join(edge["points"])})')
        value = _number(tokens[3], where, None)
        if not value > 0:
            raise SketchError(f'{where}: a weight is above zero (1 is plain)')
        edge.setdefault('weights', {})[name] = value
        return None
    if kind == 'conic':
        if len(tokens) != 6:
            raise SketchError(f'{where}: write conic NAME A T B RHO: from A to B, its tangents meeting at T; RHO 0.5 is a parabola')
        names = [point(name, where) for name in tokens[2:5]]
        if len(set(names)) != 3:
            raise SketchError(f'{where}: a conic needs three different points')
        rho = _number(tokens[5], where, None)
        more.conic_weight(rho)
        return {edge_name(tokens[1], where): {'kind': 'conic', 'name': tokens[1], 'points': names, 'rho_value': rho}}
    if kind == 'text':
        usage = (f'{where}: write text NAME P H "words" [font "Name"] [angle D] [bold] [italic] [align left|centre|right] '
                 '[valign baseline|bottom|middle|top] [spacing F] [linespacing F] [path E [reverse]]')
        if len(tokens) < 5 or not tokens[4].startswith('"'):
            raise SketchError(usage)
        options, i, font, turn, bold, italic = tokens[5:], 0, None, '0', False, False
        layout = {}
        while i < len(options):
            word = options[i]
            if word == 'font' and i + 1 < len(options):
                font, i = more.unquote(options[i + 1]), i + 2
            elif word == 'angle' and i + 1 < len(options):
                turn, i = options[i + 1], i + 2
            elif word in ('bold', 'italic'):
                bold, italic, i = bold or word == 'bold', italic or word == 'italic', i + 1
            elif word == 'align' and i + 1 < len(options) and options[i + 1] in more.TEXT_ALIGN:
                layout['align'], i = options[i + 1], i + 2
            elif word == 'valign' and i + 1 < len(options) and options[i + 1] in more.TEXT_VALIGN:
                layout['valign'], i = options[i + 1], i + 2
            elif word in ('spacing', 'linespacing') and i + 1 < len(options):
                value = _number(options[i + 1], where, None)
                if not 0 < value <= 20:
                    raise SketchError(f'{where}: {word} is a factor above 0 (1 is the font\'s own)')
                layout['spacing' if word == 'spacing' else 'line_spacing'], i = value, i + 2
            elif word == 'path' and i + 1 < len(options):
                layout['path'], i = options[i + 1], i + 2
            elif word == 'reverse' and 'path' in layout:
                layout['reverse'], i = True, i + 1
            else:
                raise SketchError(usage)
        anchor, words = point(tokens[2], where), more.unquote(tokens[4])
        made = {}
        if not layout:      # as before: the whole string in one go
            for index, contour in enumerate(more.text_contours(words, 1.0, font, bold, italic), 1):
                name = edge_name(f'{tokens[1]}.g{index}', where)
                made[name] = {'kind': 'outline', 'name': name, 'points': [anchor], 'closed': True, 'contour': contour, 'height': tokens[3], 'turn': turn,
                              'where': where, 'text': tokens[1]}
            return made
        path = layout.pop('path', None)
        reverse = layout.pop('reverse', False)
        if path and layout.get('align', 'left') in ('centre', 'center', 'right'):
            along_align = layout['align']
        else:
            along_align = 'left'
        if path:
            layout['align'] = 'left'
        for index, glyph in enumerate(more.text_glyphs(words, font, bold, italic, **layout), 1):
            name = edge_name(f'{tokens[1]}.g{index}', where)
            made[name] = {'kind': 'outline', 'name': name, 'points': [anchor], 'closed': True, 'contour': glyph['contour'], 'height': tokens[3], 'turn': turn,
                          'where': where, 'text': tokens[1], 'shift': list(glyph['shift'])}
            if path:      # each letter stands on the path at its middle, turned with it: placed after the solve
                made[name].update(path=path, reverse=reverse, along=glyph['shift'][0] + glyph['width'] / 2, along_align=along_align)
                made[name]['shift'] = [-glyph['width'] / 2, glyph['shift'][1]]
        return made
    if kind in ('infinite', 'oneway', 'region', 'canvas'):
        if kind == 'infinite':
            if len(tokens) < 2:
                raise SketchError(f'{where}: write infinite L [M ...]: construction lines drawn without ends')
            infinite += [(name, where) for name in tokens[1:]]
        elif kind == 'oneway':
            if len(tokens) < 2:
                raise SketchError(f'{where}: write oneway L [M ...]: construction lines drawn from their first point on, without a far end')
            infinite += [(name, where, 'oneway') for name in tokens[1:]]
        elif kind == 'region':
            if len(tokens) != 3:
                raise SketchError(f'{where}: write region U V: the closed region of crossing curves around that point is the profile')
            regions.append((_number(tokens[1], where), _number(tokens[2], where)))
        else:
            if len(tokens) < 7 or not tokens[2].startswith('"'):
                raise SketchError(f'{where}: write canvas NAME "image" U V W H [opacity O] [angle D]')
            row = {'name': tokens[1], 'image': more.unquote(tokens[2]), 'at': [_number(tokens[3], where), _number(tokens[4], where)],
                   'size': [_number(tokens[5], where), _number(tokens[6], where)], 'opacity': 0.5, 'angle': 0.0}
            rest = tokens[7:]
            for key, value in zip(rest[::2], rest[1::2]):
                if key not in ('opacity', 'angle'):
                    raise SketchError(f'{where}: a canvas takes opacity O and angle D after its size')
                row[key] = _number(value, where, None)
            canvases.append(row)
        return None
    if kind == 'chamfer':
        if len(tokens) < 4:
            raise SketchError(f'{where}: write chamfer NAME E F D [D2 | angle A] or chamfer NAME P D [D2 | angle A]')
        name = edge_name(tokens[1], where)
        two = len(tokens) >= 5 and tokens[2] in edges and tokens[3] in edges
        refs, values = (tokens[2:4], tokens[4:]) if two else (tokens[2:3], tokens[3:])
        if not 1 <= len(values) <= 3 or (len(values) == 3 and values[1] != 'angle') or (len(values) == 2 and values[0] == 'angle'):
            raise SketchError(f'{where}: write chamfer NAME E F D [D2 | angle A] or chamfer NAME P D [D2 | angle A]')
        made = [point(f'{name}.{s}', where) for s in ('t1', 't2')]
        fillets.append({'name': name, 'refs': refs, 'value': values[0], 'second': values[-1] if len(values) == 3 else (values[1] if len(values) == 2 else values[0]),
                        'angle': len(values) == 3, 'where': where, 'made': made, 'chamfer': True})
        return {name: {'kind': 'line', 'name': name, 'points': list(made), 'chamfer': True}}
    # rules
    if kind == 'concentric':
        if len(tokens) != 3 or any(n not in edges or edges[n]['kind'] not in round_kinds for n in tokens[1:]) or tokens[1] == tokens[2]:
            raise SketchError(f'{where}: write concentric E F with two circles, arcs or ellipses')
        if edges[tokens[1]]['center'] == edges[tokens[2]]['center']:
            raise SketchError(f'{where}: {tokens[1]} and {tokens[2]} already share their centre')
        constraints.append({'kind': 'concentric', 'edges': tokens[1:3], 'a': edges[tokens[1]]['center'], 'b': edges[tokens[2]]['center'], 'text': text})
    elif kind == 'collinear':
        if len(tokens) != 3 or any(n not in edges or edges[n]['kind'] not in STRAIGHT for n in tokens[1:]) or tokens[1] == tokens[2]:
            raise SketchError(f'{where}: write collinear L M with two lines')
        constraints.append({'kind': 'collinear', 'lines': [list(edges[n]['points']) for n in tokens[1:3]], 'text': text})
    elif kind == 'equallength':
        # audit SK-064 (2026-12-08): SolidWorks' Equal curve length. `equal` holds lines to one length or circles and arcs to one radius;
        # this holds the length along lines, arcs and circles (circumference) to one, across unlike kinds: a line as long as an arc
        if len(tokens) < 3 or any(n not in edges or edges[n]['kind'] not in STRAIGHT + ROUND for n in tokens[1:]) or len(set(tokens[1:])) != len(tokens) - 1:
            raise SketchError(f'{where}: write equallength E F [G ...] with two or more different lines, arcs or circles')
        for other in tokens[2:]:      # each one as long as the first
            constraints.append({'kind': 'equallength', 'edges': [tokens[1], other], 'text': text})
    elif kind == 'bisect':
        if len(tokens) != 4 or any(n not in edges or edges[n]['kind'] not in STRAIGHT for n in tokens[1:]) or len(set(tokens[1:])) != 3:
            raise SketchError(f'{where}: write bisect B L M: line B halves the angle between lines L and M')
        constraints.append({'kind': 'bisect', 'lines': [list(edges[n]['points']) for n in tokens[1:4]], 'text': text})
    elif kind == 'along':
        if len(tokens) != 4 or tokens[2] not in edges or edges[tokens[2]]['kind'] not in STRAIGHT + ROUND:
            raise SketchError(f'{where}: write along P E T: P is T of the way along line, arc or circle E (0 to 1)')
        constraints.append({'kind': 'along', 'a': point(tokens[1], where), 'edge': tokens[2], 'fraction': _number(tokens[3], where, None), 'text': text})
    elif kind in ('smooth', 'curvature'):
        names = tokens[1:]
        if len(names) != 2 or any(n not in edges for n in names) or names[0] == names[1]:
            raise SketchError(f'{where}: write {kind} E F: two curves that share an end')
        ends = lambda e: [e['points'][0], e['points'][-1]] if 'points' in e else []
        shared = [n for n in ends(edges[names[0]]) if n in ends(edges[names[1]])]
        if len(shared) != 1:
            raise SketchError(f'{where}: {names[0]} and {names[1]} must share exactly one end')
        for n in names:
            if edges[n]['kind'] not in ('line', 'arc', 'bspline', 'conic'):
                raise SketchError(f'{where}: {kind} joins lines, arcs, bsplines and conics ({n} is a {edges[n]["kind"]})')
        constraints.append({'kind': kind, 'edges': list(names), 'at': shared[0], 'text': text})
    return None


def _fillet_row(row, edges, point, everything):
    """A fillet statement checked against the edges: the two edges and the corner point they share."""
    where, refs = row['where'], row['refs']
    usable = lambda edge: edge['kind'] in ('line', 'arc') and not edge.get('construction') and not edge.get('fillet') and not edge.get('chamfer')
    if len(refs) == 1:
        corner = point(refs[0], where)
        found = [edge['name'] for edge in edges.values() if usable(edge) and corner in edge['points']]
        if len(found) != 2:
            raise SketchError(f'{where}: {len(found)} lines or arcs end at {refs[0]}; a fillet rounds a corner of exactly two')
    else:
        found = refs
        for name in found:
            if name not in edges or not usable(edges[name]):
                raise SketchError(f'{where}: {name} is not a line or an arc (a fillet rounds the corner between two)')
        if found[0] == found[1]:
            raise SketchError(f'{where}: name two different edges')
        shared = [name for name in edges[found[0]]['points'] if name in edges[found[1]]['points']]
        if len(shared) == 2:
            raise SketchError(f'{where}: {found[0]} and {found[1]} meet at both ends; name the corner to round instead: fillet {row["name"]} P {row["value"]}')
        if not shared:
            raise SketchError(f'{where}: {found[0]} and {found[1]} do not share an end point, so there is no corner to round')
        corner = shared[0]
    if any(other is not row and other.get('corner') == corner for other in everything):
        raise SketchError(f'{where}: the corner at {corner} is rounded twice')
    row.update(edges=list(found), corner=corner)
    return row


def _place_fillets(points, edges, constraints, fillets, dimensions):
    """Each fillet becomes ordinary geometry the solver works on with the rest: the two edges end at NAME.t1 and NAME.t2, the arc NAME
    about NAME.c joins them, held tangent to both with its radius, and the corner point stays on both edges' carriers (a "virtual sharp"),
    so every dimension to the corner still holds and the fillet's own points can be dimensioned. The starting places are the fillet worked
    out on the sketch as drawn."""
    for fillet in fillets:
        where, corner, name = fillet['where'], fillet['corner'], fillet['name']
        made = fillet['made']
        pair = [edges[edge] for edge in fillet['edges']]
        if fillet.get('chamfer'):
            _place_chamfer(fillet, pair, points, edges, constraints, dimensions)
            continue
        try:
            radius = _value(fillet['value'], dimensions or [], where)
        except SketchError:
            radius = None
        guess = None
        for scale in (1, 0.5, 0.25, 0.125, 0.0625):
            if radius and radius > 0:
                try:
                    guess = _fillet_geometry(pair, corner, points, radius * scale, where)
                    break
                except SketchError:
                    pass
        if guess is None:       # the drawing is far from the solved shape: start near the corner and let the solver place it
            p = points[corner]
            leave = [_leaving(edge, corner, points) for edge in pair]
            reach = min(0.25 * math.dist(p, points[next(n for n in edge['points'] if n != corner)]) for edge in pair) or 1e-3
            touches = [[p[0] + d[0] * reach, p[1] + d[1] * reach] for d in leave]
            middle = _unit(leave[0][0] + leave[1][0], leave[0][1] + leave[1][1])
            guess = (touches, [p[0] + middle[0] * reach, p[1] + middle[1] * reach], False)
        touches, centre, cw = guess
        for label, spot in zip(made, [*touches, centre]):
            points[label] = list(spot)
        for edge, label in zip(pair, made):
            edge['points'] = [label if end == corner else end for end in edge['points']]
        edges[name].update(points=made[:2], center=made[2], cw=cw)
        text = f'fillet {name}'
        for edge, label in zip(pair, made):
            constraints.append({'kind': 'tangent', 'edges': [edge['name'], name], 'at': label, 'text': f'{text} (tangent to {edge["name"]})'})
            if edge['kind'] == 'line':
                far = next(n for n in edge['points'] if n != label)
                constraints.append({'kind': 'online', 'a': corner, 'line': [label, far], 'text': f'{text} (corner {corner} on {edge["name"]})'})
            else:
                constraints.append({'kind': 'oncurve', 'a': corner, 'edge': edge['name'], 'text': f'{text} (corner {corner} on {edge["name"]})'})
        constraints.append({'kind': 'radius', 'edge': name, 'value': fillet['value'], 'where': where, 'text': f'{text} (radius {fillet["value"]})'})


def _place_chamfer(chamfer, pair, points, edges, constraints, dimensions):
    """A chamfer: the two edges end at NAME.t1 and NAME.t2, a line NAME joins them, the corner stays on both edges' carriers, and the
    cut is held by its distance back along each edge (D, and D2 or the angle A between the first edge and the chamfer)."""
    where, corner, name = chamfer['where'], chamfer['corner'], chamfer['name']
    made, p = chamfer['made'], points[corner]
    try:
        reach = [abs(_value(chamfer['value'], dimensions or [], where)), abs(_value(chamfer['second'], dimensions or [], where)) if not chamfer['angle'] else None]
    except SketchError:
        reach = [None, None]
    for i, (edge, label) in enumerate(zip(pair, made)):
        far = points[next(n for n in edge['points'] if n != corner)]
        span = math.dist(p, far)
        along = reach[i] if reach[i] else (reach[0] or span * 0.25)
        d = _leaving(edge, corner, points)
        points[label] = [p[0] + d[0] * min(along, span * 0.9), p[1] + d[1] * min(along, span * 0.9)]
        if edge['kind'] == 'arc':       # back onto the arc
            c = points[edge['center']]
            r = math.dist(c, p)
            u = _unit(points[label][0] - c[0], points[label][1] - c[1])
            points[label] = [c[0] + u[0] * r, c[1] + u[1] * r]
    for edge, label in zip(pair, made):
        edge['points'] = [label if end == corner else end for end in edge['points']]
    edges[name].update(points=list(made))
    text = f'chamfer {name}'
    for edge, label in zip(pair, made):
        if edge['kind'] == 'line':
            far = next(n for n in edge['points'] if n != label)
            constraints.append({'kind': 'online', 'a': corner, 'line': [label, far], 'text': f'{text} (corner {corner} on {edge["name"]})'})
        else:
            constraints.append({'kind': 'oncurve', 'a': corner, 'edge': edge['name'], 'text': f'{text} (corner {corner} on {edge["name"]})'})
    constraints.append({'kind': 'distance', 'a': corner, 'b': made[0], 'value': chamfer['value'], 'where': where, 'text': f'{text} (distance {chamfer["value"]})'})
    if chamfer['angle']:
        constraints.append({'kind': 'corner', 'at': made[0], 'ends': [corner, made[1]], 'value': chamfer['second'], 'where': where,
                            'text': f'{text} (angle {chamfer["second"]})'})
    else:
        constraints.append({'kind': 'distance', 'a': corner, 'b': made[1], 'value': chamfer['second'], 'where': where, 'text': f'{text} (distance {chamfer["second"]})'})


def _value(token, dimensions, where):
    if '*' in token:      # #0*0.5: a scaled entry (a diameter is half of it as a radius)
        head, factor = token.rsplit('*', 1)
        return _value(head, dimensions, where) * _number(factor, where, None)
    if token.startswith('#'):
        try:
            index = int(token[1:])
            if index < 0:
                raise IndexError
            return float(dimensions[index])
        except (ValueError, IndexError):
            raise SketchError(f'{where}: {token} is not in the dimensions list ({len(dimensions)} entries)') from None
    return _number(token, where)


def _angle_value(token, angles, where):
    """Radians: @i is the i-th entry of the angles list (already radians), anything else a plain number of degrees."""
    if token.startswith('@'):
        try:
            index = int(token[1:])
            if index < 0:
                raise IndexError
            return float(angles[index])
        except (ValueError, IndexError):
            raise SketchError(f'{where}: {token} is not in the angles list ({len(angles)} entries)') from None
    return math.radians(_number(token, where, ANGLE_UNITS))


# ---------------------------------------------------------------- the equations
class _System:
    """The unknowns (free point coordinates, circle radii) and one residual row per equation."""

    def __init__(self, sketch, dimensions, angles=()):
        self.sketch, self.names = sketch, []
        self.index, self.x = {}, []
        for name, (u, v) in sketch['points'].items():
            if name not in sketch['fixed']:
                self.index[name] = len(self.x)
                self.x += [u, v]
                self.names += [name, name]
        self.radius = {}
        for name, edge in sketch['edges'].items():
            if edge['kind'] == 'circle':
                self.radius[name] = len(self.x)
                self.x.append(edge['radius'])
                self.names.append(name)
        self.values = [((_angle_value(row['value'], angles, row['where']) if row['kind'] in ('angle', 'corner', 'arcangle', 'doubleangle') else _value(row['value'], dimensions, row['where'])) if 'value' in row else None)
                       for row in sketch['constraints']]
        # A tangent touches on the side it was drawn on: a line keeps the centre on its side, two circles touch outside or inside each other.
        self.sides = {index: self._tangent_side(row, self.x) for index, row in enumerate(sketch['constraints']) if row['kind'] == 'tangent' and not row['at']}

    def _joint_gap(self, row, x):
        """Two edges that touch at their shared end: the line along the radius there is zero (line and arc), or the two centres and the
        end are in a row (two arcs). Metres."""
        first, second = (self.sketch['edges'][name] for name in row['edges'])
        if first['kind'] in ROUND and second['kind'] in STRAIGHT:
            first, second = second, first
        pu, pv, _ = self.coords(row['at'], x)
        if first['kind'] in STRAIGHT:
            (au, av, _), (bu, bv, _) = self.coords(first['points'][0], x), self.coords(first['points'][1], x)
            cu, cv, _ = self.coords(second['center'], x)
            length = math.hypot(bu - au, bv - av) or 1e-12
            return ((pu - cu) * (bu - au) + (pv - cv) * (bv - av)) / length
        (au, av, _), (bu, bv, _) = self.coords(first['center'], x), self.coords(second['center'], x)
        length = math.hypot(pu - bu, pv - bv) or 1e-12
        return ((pu - au) * (pv - bv) - (pv - av) * (pu - bu)) / length

    def _tangent_parts(self, row, x):
        first, second = (self.sketch['edges'][name] for name in row['edges'])
        if first['kind'] in ROUND and second['kind'] in STRAIGHT:
            first, second = second, first
        if first['kind'] in STRAIGHT:
            (au, av, _), (bu, bv, _) = self.coords(first['points'][0], x), self.coords(first['points'][1], x)
            cu, cv, _ = self.coords(second['center'], x)
            length = math.hypot(bu - au, bv - av) or 1e-12
            return 'line', ((bu - au) * (cv - av) - (bv - av) * (cu - au)) / length, self._radius_of(second['name'], x)
        (au, av, _), (bu, bv, _) = self.coords(first['center'], x), self.coords(second['center'], x)
        return 'round', math.hypot(bu - au, bv - av), (self._radius_of(first['name'], x), self._radius_of(second['name'], x))

    def _tangent_side(self, row, x):
        kind, measure, radius = self._tangent_parts(row, x)
        if kind == 'line':
            return 1.0 if measure >= 0 else -1.0
        r1, r2 = radius
        outside, inside = abs(measure - (r1 + r2)), abs(measure - abs(r1 - r2))
        return 0.0 if outside <= inside else (1.0 if r1 >= r2 else -1.0)

    def _tangent_gap(self, index, row, x):
        kind, measure, radius = self._tangent_parts(row, x)
        side = self.sides[index]
        if kind == 'line':
            return measure - side * radius
        return measure - (radius[0] + radius[1]) if side == 0 else measure - side * (radius[0] - radius[1])

    def _corner_gap(self, row, target, x):
        su, sv, _ = self.coords(row['at'], x)
        (au, av, _), (bu, bv, _) = (self.coords(name, x) for name in row['ends'])
        first, second = (au - su, av - sv), (bu - su, bv - sv)
        if row.get('directed'):      # from the first ray round to the second, counter-clockwise: past a half turn is the reflex side
            gap = math.atan2(first[0] * second[1] - first[1] * second[0], first[0] * second[0] + first[1] * second[1]) - target
            return math.atan2(math.sin(gap), math.cos(gap))
        return math.atan2(abs(first[0] * second[1] - first[1] * second[0]), first[0] * second[0] + first[1] * second[1]) - target

    def _arc_middle_gap(self, row, part, x):
        """0: P is as far from one end of the arc as from the other. 1: P is on the arc's circle."""
        edge = self.sketch['edges'][row['edge']]
        pu, pv, _ = self.coords(row['a'], x)
        if part == 0:
            (au, av, _), (bu, bv, _) = (self.coords(name, x) for name in edge['points'])
            return math.hypot(pu - au, pv - av) - math.hypot(pu - bu, pv - bv)
        cu, cv, _ = self.coords(edge['center'], x)
        return math.hypot(pu - cu, pv - cv) - self._radius_of(row['edge'], x)

    def coords(self, name, x):
        if name in self.index:
            i = self.index[name]
            return x[i], x[i + 1], i
        u, v = self.sketch['points'][name]
        return u, v, None

    def _difference(self, row, x, axis):
        pu, pv, pi = self.coords(row['a'], x)
        qu, qv, qi = self.coords(row['b'], x)
        terms = []
        if qi is not None:
            terms.append((qi + axis, 1.0))
        if pi is not None:
            terms.append((pi + axis, -1.0))
        return ((qu - pu) if axis == 0 else (qv - pv)), terms

    def _length(self, a, b, x):
        """Distance a-b and its derivative terms."""
        pu, pv, pi = self.coords(a, x)
        qu, qv, qi = self.coords(b, x)
        du, dv = qu - pu, qv - pv
        length = math.hypot(du, dv)
        if length < 1e-12:
            du, dv, length = 1e-12, 0.0, 1e-12
        terms = []
        if qi is not None:
            terms += [(qi, du / length), (qi + 1, dv / length)]
        if pi is not None:
            terms += [(pi, -du / length), (pi + 1, -dv / length)]
        return length, terms

    # The relations below are small and smooth, so their derivatives are taken numerically over the unknowns they involve.
    def _line_relation(self, kind, lines, x):
        """The second line's offset across the first's direction (parallel) or along it (perpendicular), in metres."""
        (a, b), (c, d) = lines
        au, av, _ = self.coords(a, x); bu, bv, _ = self.coords(b, x)
        cu, cv, _ = self.coords(c, x); du, dv, _ = self.coords(d, x)
        first_u, first_v, second_u, second_v = bu - au, bv - av, du - cu, dv - cv
        length = math.hypot(first_u, first_v) or 1e-12
        return (first_u * second_v - first_v * second_u) / length if kind == 'parallel' else (first_u * second_u + first_v * second_v) / length

    def _radius_of(self, name, x):
        edge = self.sketch['edges'][name]
        return x[self.radius[name]] if edge['kind'] == 'circle' else self._length(edge['center'], edge['points'][0], x)[0]

    def _curve_length(self, name, x):
        """The length along a line, an arc (radius times sweep) or a circle (its circumference). Metres."""
        edge = self.sketch['edges'][name]
        if edge['kind'] in STRAIGHT:
            return self._length(*edge['points'], x)[0]
        if edge['kind'] == 'circle':
            return 2 * math.pi * self._radius_of(name, x)
        return self._radius_of(name, x) * self._arc_sweep({'edge': name}, x)

    def _size_gap(self, names, x, spans=None):
        first, second = (self.sketch['edges'][name] for name in names)
        if first['kind'] in ('line', 'axis'):
            a, b = spans or (first['points'], second['points'])
            return self._length(*a, x)[0] - self._length(*b, x)[0]
        return self._radius_of(names[0], x) - self._radius_of(names[1], x)

    def _edge_unknowns(self, names):
        """Point names and circle names whose unknowns an `equal` constraint can move."""
        out = []
        for name in names:
            edge = self.sketch['edges'][name]
            out += list(edge.get('points', [])) + ([edge['center']] if 'center' in edge else [])
            if edge['kind'] == 'circle':
                out.append(('radius', name))
        return out

    def _angle_gap(self, lines, target, x):
        """The angle from the first line (or the first axis) to the last, less the wanted one, wrapped into (-pi/2, pi/2]: lines have no direction."""
        def direction(line):
            (a, b) = line
            au, av, _ = self.coords(a, x); bu, bv, _ = self.coords(b, x)
            return bu - au, bv - av
        first, last = (direction(lines[0]), direction(lines[1])) if len(lines) == 2 else ((1.0, 0.0), direction(lines[0]))
        measured = math.atan2(first[0] * last[1] - first[1] * last[0], first[0] * last[0] + first[1] * last[1])
        difference = measured - target
        return math.atan2(math.sin(2 * difference), math.cos(2 * difference)) / 2     # a line has no direction: 40 and 220 degrees are the same line (30 and 150 still differ)

    def _symmetry_gap(self, row, part, x):
        """0: the middle of the pair is on the line (metres). 1: the pair is square to the line (metres of the pair's offset along it)."""
        pu, pv, _ = self.coords(row['a'], x); qu, qv, _ = self.coords(row['b'], x)
        au, av, _ = self.coords(row['line'][0], x); bu, bv, _ = self.coords(row['line'][1], x)
        length = math.hypot(bu - au, bv - av) or 1e-12
        du, dv = (bu - au) / length, (bv - av) / length
        if part == 0:
            mu, mv = (pu + qu) / 2, (pv + qv) / 2
            return du * (mv - av) - dv * (mu - au)
        return (qu - pu) * du + (qv - pv) * dv

    def _on_curve(self, row, x):
        """How far the point is from the circle (or the arc's circle), in metres."""
        edge = self.sketch['edges'][row['edge']]
        pu, pv, _ = self.coords(row['a'], x); cu, cv, _ = self.coords(edge['center'], x)
        return math.hypot(pu - cu, pv - cv) - self._radius_of(row['edge'], x)

    def _off_curve(self, row, x):
        """How far the point is from the spline, bspline or conic, signed (to the left of the way the curve runs is plus), in metres."""
        edge = self.sketch['edges'][row['edge']]
        pu, pv, _ = self.coords(row['a'], x)
        spots = {name: self.coords(name, x)[:2] for name in edge['points']}
        foot, tangent = _curve_foot(edge, spots, (pu, pv))
        length = math.hypot(*tangent) or 1e-15
        return (tangent[0] * (pv - foot[1]) - tangent[1] * (pu - foot[0])) / length

    def _offline(self, row, x):
        """How far the point is from the line through the line's two ends, in metres."""
        pu, pv, _ = self.coords(row['a'], x)
        au, av, _ = self.coords(row['line'][0], x); bu, bv, _ = self.coords(row['line'][1], x)
        length = math.hypot(bu - au, bv - av) or 1e-12
        return ((bu - au) * (pv - av) - (bv - av) * (pu - au)) / length

    def _line_gap(self, row, target, x):
        """The distance from the point (or the middle of the two points) to the line, square to it, less the dimension. Metres."""
        spots = [self.coords(name, x) for name in row['measured']]
        pu, pv = sum(spot[0] for spot in spots) / len(spots), sum(spot[1] for spot in spots) / len(spots)
        au, av, _ = self.coords(row['line'][0], x); bu, bv, _ = self.coords(row['line'][1], x)
        length = math.hypot(bu - au, bv - av) or 1e-12
        return abs((bu - au) * (pv - av) - (bv - av) * (pu - au)) / length - target

    def _arc_sweep(self, row, x):
        edge = self.sketch['edges'][row['edge']]
        centre, start, end = (self.coords(name, x)[:2] for name in (edge['center'], *edge['points']))
        return abs(_arc_angles(centre, start, end, edge.get('cw'))[1])

    def _arc_gap(self, row, target, x):
        """The arc's length (radius times sweep) or its sweep, less the dimension."""
        sweep = self._arc_sweep(row, x)
        return (self._radius_of(row['edge'], x) * sweep if row['kind'] == 'arclength' else sweep) - target

    def _midpoint_gap(self, row, x, axis):
        pu, pv, _ = self.coords(row['a'], x)
        au, av, _ = self.coords(row['line'][0], x); bu, bv, _ = self.coords(row['line'][1], x)
        return (pu - (au + bu) / 2) if axis == 0 else (pv - (av + bv) / 2)

    def _p3_rows(self, row, value):
        """[(residual function of x, the unknowns it involves)] for the rules P3 added."""
        kind, edges = row['kind'], self.sketch['edges']
        xy = lambda name, y: self.coords(name, y)[:2]
        if kind == 'concentric':
            return [(lambda y, axis=axis: xy(row['b'], y)[axis] - xy(row['a'], y)[axis], [row['a'], row['b']]) for axis in (0, 1)]
        if kind == 'collinear':
            (a, b), (c, d) = row['lines']
            line = {'line': [a, b]}
            return [(lambda y, p=p: self._offline({**line, 'a': p}, y), [a, b, p]) for p in (c, d)]
        if kind == 'bisect':
            (b0, b1), first, second = row['lines']
            def turn(line, y):
                (p, q) = line
                pu, pv = xy(p, y); qu, qv = xy(q, y)
                return math.atan2(qv - pv, qu - pu)
            def gap(y):
                wrap = lambda angle: math.atan2(math.sin(2 * angle), math.cos(2 * angle)) / 2      # lines have no direction
                bisector = turn((b0, b1), y)
                return wrap(bisector - turn(first, y)) - wrap(turn(second, y) - bisector)
            return [(gap, [b0, b1, *first, *second])]
        if kind == 'equallength':
            return [(lambda y: self._curve_length(row['edges'][0], y) - self._curve_length(row['edges'][1], y), self._edge_unknowns(row['edges']))]
        if kind == 'radiusgap':
            def gap(y):
                return abs(self._radius_of(row['edges'][1], y) - self._radius_of(row['edges'][0], y)) - value
            return [(gap, self._edge_unknowns(row['edges']))]
        if kind == 'along':
            edge, t = edges[row['edge']], row['fraction']
            if edge['kind'] in STRAIGHT:
                a, b = edge['points']
                return [(lambda y, axis=axis: xy(row['a'], y)[axis] - (xy(a, y)[axis] + t * (xy(b, y)[axis] - xy(a, y)[axis])), [row['a'], a, b]) for axis in (0, 1)]
            names = [row['a'], edge['center']] + (list(edge['points']) if edge['kind'] == 'arc' else [('radius', row['edge'])])
            def turn_gap(y):
                c, p = xy(edge['center'], y), xy(row['a'], y)
                if edge['kind'] == 'circle':
                    wanted, start, sign = 2 * math.pi * t, 0.0, 1.0
                else:
                    start, sweep = _arc_angles(c, xy(edge['points'][0], y), xy(edge['points'][1], y), edge.get('cw'))
                    wanted, sign = abs(sweep) * t, (-1.0 if sweep < 0 else 1.0)
                gone = (sign * (math.atan2(p[1] - c[1], p[0] - c[0]) - start)) % (2 * math.pi)
                miss = gone - wanted
                return math.atan2(math.sin(miss), math.cos(miss)) * self._radius_of(row['edge'], y)
            return [(lambda y: self._on_curve({'a': row['a'], 'edge': row['edge']}, y), names), (turn_gap, names)]
        if kind in ('smooth', 'curvature'):
            from mtstudio.kernel.sketch_more import leaving_frame
            first, second = (edges[n] for n in row['edges'])
            names = self._edge_unknowns(row['edges'])
            def frames(y):
                spots = {n: list(xy(n, y)) for n in set(names) if isinstance(n, str)}
                return leaving_frame(first, row['at'], spots), leaving_frame(second, row['at'], spots)
            def bend(y):
                (t1, _), (t2, _) = frames(y)
                return t1[0] * t2[1] - t1[1] * t2[0]
            rows = [(bend, names)]
            if kind == 'curvature':
                def matched(y):      # leaving one way, then the other: the curvatures read for travel away from the joint add to nothing
                    (_, k1), (_, k2) = frames(y)
                    return (k1 + k2) * 1e-3
                rows.append((matched, names))
            return rows
        raise SketchError(f'unknown rule {kind}')

    def _numeric(self, function, names, x, step=1e-9):
        """[(unknown, derivative)] of `function` over the named points' coordinates and circle radii, by central differences."""
        indexes = []
        for name in dict.fromkeys(map(lambda n: n if isinstance(n, str) else n, names)):
            if isinstance(name, tuple):
                indexes.append(self.radius[name[1]])
            elif name in self.index:
                indexes += [self.index[name], self.index[name] + 1]
        terms, y = [], x[:]      # one copy, each unknown nudged and put back (a copy per nudge cost the size of the sketch; SK-052)
        for i in dict.fromkeys(indexes):
            held = y[i]
            y[i] = held + step; plus = function(y)
            y[i] = held - step; minus = function(y)
            y[i] = held
            terms.append((i, (plus - minus) / (2 * step)))
        return terms

    def rows(self, x, measure=False):
        """[(residual, [(unknown, derivative), ...], constraint index or None)]. A driven (reference) dimension adds none, unless `measure`:
        then only those are given, each worked out against a wanted value of nothing, so its residual is what it measures."""
        out = []
        for name, edge in ([] if measure else self.sketch['edges'].items()):       # an arc's two ends are always the same distance from its centre
            if edge['kind'] == 'arc':
                first, t1 = self._length(edge['center'], edge['points'][0], x)
                second, t2 = self._length(edge['center'], edge['points'][1], x)
                out.append((first - second, t1 + [(i, -d) for i, d in t2], None))
        for index, row in enumerate(self.sketch['constraints']):
            if bool(row.get('driven')) != measure or row['kind'] == 'ellipseaxis':      # an ellipse's size is read off it, not solved
                continue
            kind, value = row['kind'], self.values[index]
            if kind == 'radius' and not row.get('driven') and (value is None or not value > 0):
                raise SketchError(f"{row['where']}: the radius must be positive")
            if kind == 'horizontal':
                residual, terms = self._difference(row, x, 1)
            elif kind == 'vertical':
                residual, terms = self._difference(row, x, 0)
            elif kind in ('dx', 'dy'):
                residual, terms = self._difference(row, x, 0 if kind == 'dx' else 1)
                residual -= value
            elif kind == 'distance' and row.get('arcs'):      # to the near (min) or far (max) side of circles or arcs: +- their radii (SK-010)
                gap = lambda y, r=row, v=value: self._length(r['a'], r['b'], y)[0] + sum(sign * self._radius_of(name, y) for sign, name in r['arcs']) - v
                out.append((gap(x), self._numeric(gap, [row['a'], row['b'], *self._edge_unknowns([name for _, name in row['arcs']])], x), index))
                continue
            elif kind == 'distance':
                length, terms = self._length(row['a'], row['b'], x)
                residual = length - value
            elif kind in ('parallel', 'perpendicular'):
                names = [n for line in row['lines'] for n in line]
                out.append((self._line_relation(kind, row['lines'], x), self._numeric(lambda y, r=row: self._line_relation(r['kind'], r['lines'], y), names, x), index))
                continue
            elif kind == 'equal' and self.sketch['edges'][row['edges'][0]]['kind'] in STRAIGHT:      # two lines: lengths, derivatives exact (SK-052)
                a, b = row.get('spans') or [self.sketch['edges'][name]['points'] for name in row['edges']]
                first, t1 = self._length(*a, x)
                second, t2 = self._length(*b, x)
                residual, terms = first - second, t1 + [(i, -d) for i, d in t2]
            elif kind == 'equal':
                spans = row.get('spans')
                out.append((self._size_gap(row['edges'], x, spans), self._numeric(lambda y, r=row: self._size_gap(r['edges'], y, r.get('spans')),
                                                                                  self._edge_unknowns(row['edges']) + [n for span in spans or [] for n in span], x), index))
                continue
            elif kind == 'symmetric':
                names = [row['a'], row['b'], *row['line']]
                for part in (0, 1):
                    gap = lambda y, r=row, w=part: self._symmetry_gap(r, w, y)
                    out.append((gap(x), self._numeric(gap, names, x), index))
                continue
            elif kind == 'angle':
                names = [n for line in row['lines'] for n in line]
                gap = lambda y, r=row, v=value: self._angle_gap(r['lines'], v, y)
                out.append((gap(x), self._numeric(gap, names, x), index))
                continue
            elif kind == 'doubleangle':      # SK-057: half the wanted angle from the centre line to L, on the side L is drawn
                names = [n for line in row['lines'] for n in line]
                gap = lambda y, r=row, v=value: abs(self._angle_gap(r['lines'], 0.0, y)) - v / 2
                out.append((gap(x), self._numeric(gap, names, x), index))
                continue
            elif kind == 'pathlength':      # SK-057: the lengths along the edges add up to the value
                gap = lambda y, r=row, v=value: sum(self._curve_length(name, y) for name in r['edges']) - v
                out.append((gap(x), self._numeric(gap, self._edge_unknowns(row['edges']), x), index))
                continue
            elif kind == 'oncurve' and self.sketch['edges'][row['edge']]['kind'] in CURVE_KINDS:
                names = [row['a'], *self.sketch['edges'][row['edge']]['points']]
                gap = lambda y, r=row: self._off_curve(r, y)
                out.append((gap(x), self._numeric(gap, names, x), index))
                continue
            elif kind == 'oncurve':
                edge = self.sketch['edges'][row['edge']]
                names = [row['a'], edge['center']] + (list(edge['points'][:1]) if edge['kind'] == 'arc' else [('radius', row['edge'])])
                gap = lambda y, r=row: self._on_curve(r, y)
                out.append((gap(x), self._numeric(gap, names, x), index))
                continue
            elif kind == 'online':
                names = [row['a'], *row['line']]
                gap = lambda y, r=row: self._offline(r, y)
                out.append((gap(x), self._numeric(gap, names, x), index))
                continue
            elif kind == 'tangent':
                gap = (lambda y, r=row: self._joint_gap(r, y)) if row['at'] else (lambda y, r=row, i=index: self._tangent_gap(i, r, y))
                out.append((gap(x), self._numeric(gap, self._edge_unknowns(row['edges']), x), index))
                continue
            elif kind == 'corner':
                gap = lambda y, r=row, v=value: self._corner_gap(r, v, y)
                out.append((gap(x), self._numeric(gap, [row['at'], *row['ends']], x), index))
                continue
            elif kind == 'linegap':
                names = [*row['measured'], *row['line']]
                gap = lambda y, r=row, v=value: self._line_gap(r, v, y)
                out.append((gap(x), self._numeric(gap, names, x), index))
                continue
            elif kind in ('arclength', 'arcangle'):
                edge = self.sketch['edges'][row['edge']]
                gap = lambda y, r=row, v=value: self._arc_gap(r, v, y)
                out.append((gap(x), self._numeric(gap, [edge['center'], *edge['points']], x), index))
                continue
            elif kind == 'arcmid':
                edge = self.sketch['edges'][row['edge']]
                for part in (0, 1):
                    gap = lambda y, r=row, w=part: self._arc_middle_gap(r, w, y)
                    out.append((gap(x), self._numeric(gap, [row['a'], edge['center'], *edge['points']], x), index))
                continue
            elif kind == 'midpoint':
                for axis in (0, 1):
                    names = [row['a'], *row['line']]
                    gap = lambda y, r=row, ax=axis: self._midpoint_gap(r, y, ax)
                    out.append((gap(x), self._numeric(gap, names, x), index))
                continue
            elif kind in P3_RULES:
                for gap, names in self._p3_rows(row, value):
                    out.append((gap(x), self._numeric(gap, names, x), index))
                continue
            else:
                edge = self.sketch['edges'][row['edge']]
                if edge['kind'] == 'circle':
                    residual, terms = x[self.radius[row['edge']]] - value, [(self.radius[row['edge']], 1.0)]
                else:
                    length, terms = self._length(edge['center'], edge['points'][0], x)
                    residual = length - value
            out.append((residual, terms, index))
        return out


def _gaussian(matrix, right):
    """Solve matrix . out = right by elimination with partial pivoting. `matrix` is rows of {column: value} (sparse; audit SK-052): only
    the entries that are there are touched, so a banded system (a chain of equal lines) costs about its band, not the whole square.
    A column with no usable pivot is left at 0."""
    n = len(right)
    rows = [{c: v for c, v in (row.items() if isinstance(row, dict) else enumerate(row)) if v} for row in matrix]
    rhs = list(right)
    having = {}                                   # column -> the rows not yet used as a pivot that have an entry there
    for r, row in enumerate(rows):
        for c in row:
            having.setdefault(c, set()).add(r)
    used, pivot_of = set(), {}
    for col in range(n):
        candidates = having.get(col, ())
        if not candidates:
            continue
        p = max(candidates, key=lambda r: (abs(rows[r][col]), -r))
        top = rows[p]
        if abs(top[col]) < 1e-30:
            continue
        used.add(p)
        pivot_of[col] = p
        for c in top:
            having[c].discard(p)
        for r in list(candidates):
            row = rows[r]
            factor = row.pop(col) / top[col]
            having[col].discard(r)
            if not factor:
                continue
            for c, value in top.items():
                if c == col:
                    continue
                if c in row:
                    row[c] -= factor * value
                else:
                    row[c] = -factor * value
                    having[c].add(r)
            rhs[r] -= factor * rhs[p]
    out = [0.0] * n
    for col in sorted(pivot_of, reverse=True):
        p = pivot_of[col]
        row = rows[p]
        out[col] = (rhs[p] - sum(value * out[c] for c, value in row.items() if c != col)) / row[col]
    return out


def _step(rows, weights, size):
    """The smallest (weighted) change of the unknowns that zeroes the linearised residuals."""
    m = len(rows)
    by_unknown = {}
    for r, (_, terms, _) in enumerate(rows):
        for unknown, derivative in terms:
            by_unknown.setdefault(unknown, []).append((r, derivative))
    matrix = [{} for _ in range(m)]      # J W J^T, sparse: rows that share no unknown have no entry (audit SK-052)
    for unknown, entries in by_unknown.items():
        w = weights.get(unknown, 1.0)
        for r, a in entries:
            line = matrix[r]
            for s, b in entries:
                line[s] = line.get(s, 0.0) + w * a * b
    trace = sum(matrix[i].get(i, 0.0) for i in range(m)) / max(m, 1)
    for i in range(m):
        matrix[i][i] = matrix[i].get(i, 0.0) + 1e-11 * (trace or 1.0)     # redundant constraints leave the matrix singular
    y = _gaussian(matrix, [row[0] for row in rows])
    step = [0.0] * size
    for unknown, entries in by_unknown.items():
        step[unknown] = -weights.get(unknown, 1.0) * sum(y[r] * d for r, d in entries)
    return step


def _norm(rows):
    return math.sqrt(sum(row[0] * row[0] for row in rows))


def _freedom(rows, size):
    """Row-reduce the Jacobian: which unknowns the constraints do not pin down, and how many degrees of freedom are left. Sparse rows
    {unknown: derivative} (audit SK-052): the reduced form is the same as the dense one's, at the cost of the entries that are there."""
    table = []
    for _, terms, _ in rows:
        row = {}
        for unknown, derivative in terms:
            row[unknown] = row.get(unknown, 0.0) + derivative
        table.append(row)
    having = {}
    for r, row in enumerate(table):
        for c in row:
            having.setdefault(c, set()).add(r)
    pivots, used = {}, set()
    for col in range(size):
        candidates = [r for r in having.get(col, ()) if r not in used]
        best = max(candidates, key=lambda r: (abs(table[r][col]), -r), default=None)
        if best is None or abs(table[best][col]) < 1e-9:
            continue
        scale = table[best][col]
        top = table[best] = {c: value / scale for c, value in table[best].items()}
        for r in list(having[col]):
            if r == best:
                continue
            row = table[r]
            factor = row.get(col, 0.0)
            if not factor:
                continue
            for c, value in top.items():
                if c in row:
                    row[c] -= factor * value
                else:
                    row[c] = -factor * value
                    having.setdefault(c, set()).add(r)
            row[col] = 0.0
        pivots[col] = best
        used.add(best)
    free = [col for col in range(size) if col not in pivots]
    loose = set(free)
    for col, row in pivots.items():
        if any(abs(value) > 1e-9 for c, value in table[row].items() if c in loose and c not in pivots):
            loose.add(col)
    return len(free), loose


def _newton(system, x, weights):
    """Gauss-Newton with a halving line search from `x`: the smallest weighted change at each step."""
    rows = system.rows(x)
    for _ in range(60 if rows else 0):
        norm = _norm(rows)
        if norm < 1e-11:
            break
        step = _step(rows, weights, len(x))
        alpha = 1.0
        while alpha > 1e-4:
            trial = [a + alpha * b for a, b in zip(x, step)]
            trial_rows = system.rows(trial)
            if _norm(trial_rows) < norm:
                x, rows = trial, trial_rows
                break
            alpha /= 2
        else:
            break
    return x, rows


def _flipped_arcs(sketch, system, before, x):
    """Arcs that shrank to nothing, or whose sweep changed by more than a quarter turn, between `before` (point table) and `x`."""
    out = []
    for name, edge in sketch['edges'].items():
        if edge['kind'] != 'arc':
            continue
        c, (a, b) = edge['center'], edge['points']
        old = _arc_angles(before[c], before[a], before[b], edge['cw'])[1]
        now_points = [system.coords(n, x)[:2] for n in (c, a, b)]
        if math.dist(now_points[1], now_points[2]) < 1e-9 and math.dist(before[a], before[b]) > 1e-9:
            out.append(name)
            continue
        new = _arc_angles(*now_points, edge['cw'])[1]
        if abs(new - old) > math.pi / 2:
            out.append(name)
    return out


def _carry_arc_ends(sketch, system, before, start, x):
    """`start` with each free arc end moved by its centre's move from `before` (the sketch as it was, ahead of any drag) to `x` (each end
    once), or None when no arc's centre moved."""
    carried, moved = start[:], set()
    for edge in sketch['edges'].values():
        if edge['kind'] != 'arc':
            continue
        c0, c1 = system.coords(edge['center'], before), system.coords(edge['center'], x)
        du, dv = c1[0] - c0[0], c1[1] - c0[1]
        if math.hypot(du, dv) < 1e-12:
            continue
        for end in edge['points']:
            if end in system.index and end not in moved:
                i = system.index[end]
                carried[i] += du; carried[i + 1] += dv
                moved.add(end)
    return carried if moved else None


def _redundant(rows):
    """The constraints (indexes) whose equations follow from the ones before them: row reduction in order, sparse."""
    pivots, found = [], []
    for _, terms, index in rows:
        row = {}
        for unknown, derivative in terms:
            row[unknown] = row.get(unknown, 0.0) + derivative
        scale = max((abs(value) for value in row.values()), default=0.0)
        for column, pivot in pivots:
            factor = row.get(column)
            if factor:
                for key, value in pivot.items():
                    row[key] = row.get(key, 0.0) - factor * value
        column, biggest = max(row.items(), key=lambda item: abs(item[1]), default=(None, 0.0))
        if scale == 0.0 or abs(biggest) <= 1e-6 * scale:
            if index is not None and index not in found:
                found.append(index)
            continue
        pivots.append((column, {key: value / biggest for key, value in row.items() if abs(value) > 1e-13 * scale}))
    return found


def _ellipse_shapes(sketch, dimensions, angles):
    """Each ellipse's half-axes and turn, worked out from its values (they can follow the dimensions and angles lists)."""
    for edge in sketch['edges'].values():
        if edge['kind'] == 'outline':      # a letter of sketch text: its size and turn can follow the lists too
            edge['scale'] = _value(edge['height'], dimensions, edge['where'])
            if not edge['scale'] > 0:
                raise SketchError(f"{edge['where']}: the text height must be positive")
            edge['rotation'] = _angle_value(edge['turn'], angles, edge['where'])
        if edge['kind'] == 'ellipse':
            major, minor = _value(edge['major'], dimensions, edge['where']), _value(edge['minor'], dimensions, edge['where'])
            if not (major > 0 and minor > 0):
                raise SketchError(f"{edge['where']}: both half-axes of an ellipse must be positive")
            edge['shape'] = (major, minor, _angle_value(edge['angle'], angles, edge['where']))


def solve(sketch, dimensions, drag=None, analyse=False, angles=(), check=False):
    """Move the points as little as possible to satisfy the constraints. `drag` {point: [u, v]} starts those points at the cursor
    and keeps the correction on the others where it can. Returns the solved point table and, when `analyse`, what is left free;
    with `analyse` or `check`, also the constraints that repeat what the others fix (`redundant`)."""
    _ellipse_shapes(sketch, dimensions, angles)
    system = _System(sketch, dimensions, angles)
    x, weights = system.x[:], {}
    if not drag:      # a changed dimension moves its far end: the point it is measured from stays put when it can
        for row in sketch['constraints']:
            if row.get('a') in system.index and row['kind'] in ('dx', 'dy', 'distance', 'linegap') and not row.get('driven'):
                i = system.index[row['a']]
                weights[i] = weights[i + 1] = 1e-4
    for fillet in sketch.get('fillets', []):      # a fillet's own points give way first, so the rest solves as it would with sharp corners
        for name in fillet['made']:
            if name in system.index and name not in (drag or {}):
                i = system.index[name]
                weights[i] = weights[i + 1] = 1e2
    for name, target in (drag or {}).items():
        if name in system.index:
            i = system.index[name]
            x[i], x[i + 1] = float(target[0]), float(target[1])
            weights[i] = weights[i + 1] = 1e-8
    start = x[:]
    x, rows = _newton(system, x, weights)
    # The least change is not always the right one: when an arc's centre moves a long way (a drag past its ends), the ends stay near their
    # old places and land on the near crossing, so an arc can turn inside out or shrink to nothing (B29: both arcs of a wrench head
    # collapsed and Extrude failed). Then try again with every arc's ends first carried along by their centre's move, and keep that answer
    # when it is as good and turns fewer arcs over.
    flipped = _flipped_arcs(sketch, system, sketch['points'], x)
    if flipped:
        carried = _carry_arc_ends(sketch, system, system.x, start, x)
        if carried is not None:
            x2, rows2 = _newton(system, carried, weights)
            if _norm(rows2) <= max(_norm(rows), 1e-11) * 10 and len(_flipped_arcs(sketch, system, sketch['points'], x2)) < len(flipped):
                x, rows = x2, rows2
    failed = [row[2] for row in rows if abs(row[0]) > TOLERANCE and row[2] is not None]
    worst = max((abs(row[0]) for row in rows), default=0.0)
    points = {name: [system.coords(name, x)[0], system.coords(name, x)[1]] for name in sketch['points']}
    radii = {name: x[index] for name, index in system.radius.items()}
    # Rules that contradict (vertical and horizontal on one free line) are "met" by squeezing the line to a point. That is no solution.
    collapsed = [name for name, edge in sketch['edges'].items() if edge['kind'] == 'line'
                 and math.dist(sketch['points'][edge['points'][0]], sketch['points'][edge['points'][1]]) > 1e-6 and math.dist(points[edge['points'][0]], points[edge['points'][1]]) < 1e-9]
    shown = {name: spot for name, spot in points.items() if not (name.startswith('__') and name[2:] in BUILTIN_AXES)}     # the built-in axes' far ends stay inside
    # each ellipse's half-axes as its values give them (a `dim major` / `dim minor` sets them): the editor keeps its own copy of the
    # sizes for snaps, the properties panel and the statement it writes, and that copy follows these, as a circle's follows `radii`
    ellipses = {edge['name']: [edge['shape'][0], edge['shape'][1]] for edge in sketch['edges'].values() if edge['kind'] == 'ellipse' and 'shape' in edge}
    result = {'points': shown, 'radii': radii, 'ellipses': ellipses, 'solved': worst <= TOLERANCE and not collapsed,
              'failed': [sketch['constraints'][i]['text'] for i in failed] + [f'line {name} collapsed to a point: its rules contradict' for name in collapsed]}
    if analyse:
        dof, loose = _freedom(rows, len(x))
        result.update(dof=dof, loose_points=sorted({system.names[i] for i in loose if system.names[i] in sketch['points']}),
                      loose_edges=sorted({system.names[i] for i in loose if system.names[i] in radii}))
    if analyse or check:
        result['redundant'] = [sketch['constraints'][i]['text'] for i in _redundant(rows)] if result['solved'] else []
    if any(row.get('driven') for row in sketch['constraints']):
        result['measured'] = _measured(sketch, system, x)
    return result


def _measured(sketch, system, x):
    """What each driven (reference) dimension reads in the solved sketch, in statement order: [{'kind', 'value'}], metres or radians
    (a line's angle is taken from 0 up to a half turn, a corner's and an arc's sweep as they are)."""
    found = {row[2]: row[0] for row in system.rows(x, measure=True)}
    out = []
    for index, row in enumerate(sketch['constraints']):
        if not row.get('driven'):
            continue
        value = found.get(index, 0.0) * row.get('scale', 1.0)
        if row['kind'] == 'ellipseaxis':
            value = sketch['edges'][row['edge']]['shape'][0 if row['axis'] == 'major' else 1]
        if row['kind'] == 'angle':
            value %= math.pi
        elif row.get('directed'):
            value %= 2 * math.pi
        elif row['kind'] in ('dx', 'dy'):
            value = abs(value)
        out.append({'kind': row['kind'], 'value': value})
    return out


def _culprits(sketch, dimensions, angles=(), budget=2.0):
    """When the constraints cannot all be met: the ones whose removal lets the rest be met, the one that moves the drawing least first
    (the drawing is what was meant; the constraint fighting it is the likely mistake). Stops after `budget` seconds."""
    rows = sketch['constraints']
    if not rows:
        return []
    try:
        failing = solve(sketch, dimensions, angles=angles)
    except SketchError:
        return []
    named = set(failing['failed'])
    order = sorted(range(len(rows)), key=lambda i: (rows[i]['text'] not in named, -i))[:80]     # the failing ones and the latest first
    found, started = [], time.monotonic()
    for i in order:
        if time.monotonic() - started > budget:
            break
        trial = {**sketch, 'constraints': rows[:i] + rows[i + 1:]}
        try:
            out = solve(trial, dimensions, angles=angles)
        except SketchError:
            continue
        if out['solved']:
            moved = sum(math.dist(out['points'][name], sketch['points'][name]) for name in sketch['points'] if name in out['points'])
            found.append((moved, rows[i]['text']))
    return [text for _, text in sorted(found)]


# ---------------------------------------------------------------- curves
def _arc_angles(center, a, b, clockwise):
    start = math.atan2(a[1] - center[1], a[0] - center[0])
    end = math.atan2(b[1] - center[1], b[0] - center[0])
    sweep = (start - end) % (2 * math.pi) if clockwise else (end - start) % (2 * math.pi)
    return start, -sweep if clockwise else sweep


def spline_handles(tokens, pulls=None):
    """A spline statement's tokens without its tangent handles, and the handles: (tokens, [(point, angle token), ...]).
    `spline NAME P1 ... Pn handle Pi D ...`: the curve leaves fit point Pi in the direction D degrees (or @i) from the first axis (P15).
    `handle Pi D pull W` also says how hard (audit SK-069): W goes into `pulls` {point: W} when a dict is given."""
    if 'handle' not in tokens[2:]:
        return tokens, []
    first = tokens.index('handle', 2)
    body, rest, rows = tokens[:first], tokens[first:], []
    while rest:
        if rest[0] != 'handle' or len(rest) < 3:
            raise SketchError(f'spline {tokens[1]}: write handle P D after the points (P one of its points, D the direction in degrees)')
        rows.append((rest[1], rest[2]))
        rest = rest[3:]
        if rest and rest[0] == 'pull':
            try:
                weight = float(rest[1]) if len(rest) > 1 else float('nan')
            except ValueError:
                weight = float('nan')
            if not (weight > 0 and math.isfinite(weight)):
                raise SketchError(f'spline {tokens[1]}: write pull W after a handle, W a number above 0 (1 is the natural pull)')
            if pulls is not None:
                pulls[rows[-1][0]] = weight
            rest = rest[2:]
    return body, rows


def _spline_curve(points, closed, handles=None, pulls=None):
    """The fit-point spline through `points`; handles {vertex index: angle (radians) in the u, v plane} fix its direction there.
    pulls {vertex index: W} (audit SK-069) scales a handle's tangent: W times the speed the curve has there with the plain handle, so
    pull 1 gives the same curve as no pull and a bigger W carries the direction further before the curve bends away. The other fit points
    keep the plain curve's tangents, so a pull changes the curve only between the handle and its neighbours."""
    from OCP.GeomAPI import GeomAPI_Interpolate
    from OCP.gp import gp_Pnt, gp_Vec
    from mtstudio.kernel.geometry_surfaces_curves import harray1_pnt
    vertices = points[:-1] if closed else points
    table = harray1_pnt(1, len(vertices))
    for i, p in enumerate(vertices, 1):
        table.SetValue(i, gp_Pnt(*p))
    try:
        builder = GeomAPI_Interpolate(table, closed, 1e-9)    # two points in one place make the kernel raise a bare Standard_ConstructionError
        if handles:
            try:
                from OCP.collections import Array1_gp_Vec as vectors, HArray1_bool as booleans
            except ImportError:      # older OCP builds name the arrays after their Open CASCADE classes
                from OCP.TColgp import TColgp_Array1OfVec as vectors
                from OCP.TColStd import TColStd_HArray1OfBoolean as booleans
            tangents, flags = vectors(1, len(vertices)), booleans(1, len(vertices))
            for i in range(len(vertices)):
                turn = handles.get(i)
                flags.SetValue(i + 1, turn is not None)
                tangents.SetValue(i + 1, gp_Vec(math.cos(turn), math.sin(turn), 0.0) if turn is not None else gp_Vec(1.0, 0.0, 0.0))
            if pulls:      # the natural speed at each handle first (the scaled build), then the same build with the tangents stretched
                builder.Load(tangents, flags, True)
                builder.Perform()
                plain = builder.Curve() if builder.IsDone() else None
                if plain is not None:
                    stations, run = [0.0], 0.0
                    for a, b in zip(vertices, list(vertices[1:]) + ([vertices[0]] if closed else [])):
                        run += math.dist(a, b)
                        stations.append(run)
                    for i in range(len(vertices)):      # every fit point keeps the plain curve's tangent, so pull 1 is that same curve
                        flags.SetValue(i + 1, True)
                        tangents.SetValue(i + 1, plain.DN(stations[i], 1).Multiplied(pulls.get(i, 1.0) if handles.get(i) is not None else 1.0))
                    builder = GeomAPI_Interpolate(table, closed, 1e-9)
                    builder.Load(tangents, flags, False)
            else:
                builder.Load(tangents, flags, True)
        builder.Perform()
        done = builder.IsDone()
    except Exception as failure:
        raise SketchError('A spline in this sketch could not be built; two of its points may coincide') from failure
    if not done:
        raise SketchError('A spline in this sketch could not be built; two of its points may coincide')
    return builder.Curve()


def _spline_samples(uv, closed, handles=None, pulls=None):
    curve = _spline_curve([(p[0], p[1], 0.0) for p in uv], closed, handles, pulls)
    first, last = curve.FirstParameter(), curve.LastParameter()
    count = SPLINE_SAMPLES * (len(uv) - 1)
    out = []
    for i in range(count + 1):
        p = curve.Value(first + (last - first) * i / count)
        out.append([p.X(), p.Y()])
    return out


CURVE_KINDS = ('spline', 'bspline', 'conic')


def _curve_foot(edge, points, spot):
    """The nearest place on a spline, bspline or conic to `spot` (u, v), and the curve's direction there: ((u, v), (du, dv))."""
    if edge['kind'] == 'spline':
        from OCP.GeomAPI import GeomAPI_ProjectPointOnCurve
        from OCP.gp import gp_Pnt, gp_Vec
        curve = _spline_curve([(*points[name], 0.0) for name in edge['points']], edge['closed'], edge.get('handles'), edge.get('pulls'))
        project = GeomAPI_ProjectPointOnCurve(gp_Pnt(spot[0], spot[1], 0.0), curve)
        t = project.LowerDistanceParameter() if project.NbPoints() else min((curve.FirstParameter(), curve.LastParameter()),
                                                                              key=lambda end: curve.Value(end).Distance(gp_Pnt(spot[0], spot[1], 0.0)))
        foot, direction = gp_Pnt(), gp_Vec()
        curve.D1(t, foot, direction)
        return (foot.X(), foot.Y()), (direction.X(), direction.Y())
    from mtstudio.kernel.sketch_more import _de_boor, curve_data, flat_knots
    poles, weights, knots, mults, degree = curve_data(edge, points)
    flat = flat_knots(knots, mults)
    at = lambda t: _de_boor(poles, weights, flat, degree, min(1.0, max(0.0, t)))
    far = lambda t: math.dist(at(t), spot)
    count = max(32, 16 * len(poles))
    best = min(range(count + 1), key=lambda i: far(i / count))
    low, high = max(0.0, (best - 1) / count), min(1.0, (best + 1) / count)
    for _ in range(80):      # golden section on the span round the nearest sample
        a, b = high - (high - low) * 0.618034, low + (high - low) * 0.618034
        if far(a) < far(b):
            high = b
        else:
            low = a
    t, h = (low + high) / 2, 1e-7
    p, q = at(t - h), at(t + h)
    return at(t), (q[0] - p[0], q[1] - p[1])


def edge_samples(edge, points, radii):
    """A polyline for one edge in sketch coordinates, in the edge's own direction."""
    if edge['kind'] in ('line', 'axis'):
        return [points[edge['points'][0]], points[edge['points'][1]]]
    if edge['kind'] == 'circle':
        c, r = points[edge['center']], radii[edge['name']]
        return [[c[0] + r * math.cos(2 * math.pi * i / CIRCLE_SAMPLES), c[1] + r * math.sin(2 * math.pi * i / CIRCLE_SAMPLES)] for i in range(CIRCLE_SAMPLES + 1)]
    if edge['kind'] == 'ellipse':
        c, (a, b, turn) = points[edge['center']], edge['shape']
        cos, sin = math.cos(turn), math.sin(turn)
        out = []
        for i in range(CIRCLE_SAMPLES + 1):
            x, y = a * math.cos(2 * math.pi * i / CIRCLE_SAMPLES), b * math.sin(2 * math.pi * i / CIRCLE_SAMPLES)
            out.append([c[0] + x * cos - y * sin, c[1] + x * sin + y * cos])
        return out
    if edge['kind'] == 'arc':
        c, a, b = points[edge['center']], points[edge['points'][0]], points[edge['points'][1]]
        r, (start, sweep) = math.dist(c, a), _arc_angles(c, a, b, edge['cw'])
        if r <= 1e-12:
            return [a, b]
        return [[c[0] + r * math.cos(start + sweep * i / ARC_SAMPLES), c[1] + r * math.sin(start + sweep * i / ARC_SAMPLES)] for i in range(ARC_SAMPLES + 1)]
    if edge['kind'] in ('bspline', 'conic'):
        from mtstudio.kernel.sketch_more import curve_samples
        return curve_samples(edge, points)
    if edge['kind'] == 'outline':
        from mtstudio.kernel.sketch_more import place
        anchor, scale, turn = edge.get('at') or points[edge['points'][0]], edge.get('scale', 1.0), edge.get('rotation', 0.0)
        du, dv = edge.get('shift', (0.0, 0.0))
        polygon = [place([(u + du) * scale, (v + dv) * scale], anchor, turn) for u, v in edge['contour']['polygon']]
        return polygon + polygon[:1]
    return _spline_samples([points[name] for name in edge['points']], edge['closed'], edge.get('handles'), edge.get('pulls'))


def _signed_area(polygon):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(polygon, polygon[1:] + polygon[:1])) / 2


def _inside(point, polygon):
    hit = False
    for a, b in zip(polygon, polygon[1:] + polygon[:1]):
        if (a[1] > point[1]) != (b[1] > point[1]) and point[0] < a[0] + (point[1] - a[1]) / (b[1] - a[1]) * (b[0] - a[0]):
            hit = not hit
    return hit


# ---------------------------------------------------------------- loops
def _flat_arc(sketch, points):
    """The name of an arc whose two ends have ended up on the same point (the solver can jump an end to the other crossing of two circles
    and leave an arc of no length, which no solid can be made from), or None."""
    for edge in sketch['edges'].values():
        if edge['kind'] == 'arc' and not edge.get('closed') and edge['points'][0] != edge['points'][1]:
            a, b = points[edge['points'][0]], points[edge['points'][1]]
            if math.dist(a, b) < 1e-9:
                return edge['name']
    return None


def _walk(edge, here, ends, used):
    """The edges from `edge`, leaving point `here`, on to the next edge at each end until none is left unused: [(edge, reversed)]."""
    run, current = [], edge
    while True:
        used.add(current['name'])
        reverse = current['points'][0] != here
        run.append((current, reverse))
        here = current['points'][0] if reverse else current['points'][-1]
        following = [e for e in ends[here] if e['name'] not in used]
        if not following:
            return run
        current = following[0]


def _pieces(sketch, points):
    """The drawn edges of a sketch (not construction edges, not the axes) split into closed loops and open chains: (loops, chains, loose).
    Each loop and chain is [(edge, reversed)] in order, a chain from one loose end to the other; `loose` names the loose ends in drawing order.
    A point where more than two edges meet, or an arc of no length, is an error: no loop or chain can be read through it."""
    flat = _flat_arc(sketch, points)
    if flat:
        raise SketchError(f'Arc {flat} has no length: its two ends are on the same point. Drag one end back to where it belongs, or delete the arc')
    loops = []
    open_edges = []
    for edge in sketch['edges'].values():
        if edge['kind'] == 'axis' or edge.get('construction'):
            continue
        if edge['kind'] in ('circle', 'ellipse') or edge.get('closed'):
            loops.append([(edge, False)])
        else:
            open_edges.append(edge)
    ends = {}
    for edge in open_edges:
        ends.setdefault(edge['points'][0], []).append(edge)
        ends.setdefault(edge['points'][-1], []).append(edge)
    for name, touching in ends.items():
        if len(touching) > 2:
            raise SketchError(f'The sketch is not a closed profile: point {name} has {len(touching)} edges meeting at it')
    loose = [name for name, touching in ends.items() if len(touching) == 1]
    used, chains = set(), []
    for name in loose:       # each chain from the first of its two loose ends
        if ends[name][0]['name'] not in used:
            chains.append(_walk(ends[name][0], name, ends, used))
    for edge in open_edges:
        if edge['name'] not in used:
            loops.append(_walk(edge, edge['points'][0], ends, used))
    return loops, chains, loose


def open_message(paths, loose, what='use'):
    """What a sketch of open chains says to whatever wants a closed profile of it (the server and the sketch editor say the same)."""
    lead = 'This sketch is an open path' if paths == 1 else f'This sketch is {paths} open paths'
    named = ', '.join(loose[:6]) + (f' and {len(loose) - 6} more' if len(loose) > 6 else '')
    ends = f' (loose ends {named})' if loose else ''
    return (f'{lead}, not a closed profile{ends}: close its outline to {what} it '
            f'(use its path{"" if paths == 1 else "s"} for a sweep or a pattern along a path)')


def open_lines_note(loose):
    """The warning on a profile whose sketch also has open lines: they are left out of it."""
    named = ', '.join(loose[:6]) + (f' and {len(loose) - 6} more' if len(loose) > 6 else '')
    return f'The open lines of the sketch (loose ends {named}) are not part of its profile: they are its paths'


def _shaped(loops, points, radii):
    """The closed loops of `_pieces` ([(edge, reversed)] each) with their boundary polygons and areas, each outer loop followed by its
    holes (see below)."""
    if not loops:
        raise SketchError('The sketch has no closed profile yet: draw edges that form a loop')
    shaped = []
    for loop in loops:
        polygon = []
        for edge, reverse in loop:
            samples = edge_samples(edge, points, radii)
            polygon += (samples[::-1] if reverse else samples)[:-1]
        shaped.append({'edges': loop, 'polygon': polygon, 'area': _signed_area(polygon)})
    shaped.sort(key=lambda row: -abs(row['area']))
    if abs(shaped[0]['area']) < 1e-14:
        raise SketchError('The sketch profile encloses no area')
    # Each loop inside an odd number of others is a hole in the smallest of them; the rest are outer loops, each a region of its own (an island
    # in a hole is a region too). Outer loops that cross each other (a bar over two round ends) are one region, their union: they are marked
    # with the same `group`, and the solid is built by fusing their faces (geometry_kernel._sketch_face). Regions come largest first, each
    # followed by its holes.
    for loop in shaped:
        us, vs = [p[0] for p in loop['polygon']], [p[1] for p in loop['polygon']]
        loop['box'] = (min(us), min(vs), max(us), max(vs))
        loop['dense'] = _densified(loop['polygon'])
    overlap = lambda a, b: a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]
    group = list(range(len(shaped)))
    def root(i):
        while group[i] != i:
            group[i] = group[group[i]]
            i = group[i]
        return i
    for index, loop in enumerate(shaped):
        around, crossed = [], []
        for other in range(index):
            if not overlap(loop['box'], shaped[other]['box']):
                continue
            # how much of this loop lies inside the other: all of it (give or take one sample on a shared or touching boundary) is inside,
            # none of it (give or take one) is apart, anything between crosses
            inside = sum(_inside(p, shaped[other]['polygon']) for p in loop['dense'])
            if inside >= len(loop['dense']) - 1:
                around.append(other)
            elif inside > 1:
                crossed.append(other)
        # crossing only loops of a group it lies inside of (a hole in one round end that runs under the bar) is inside that region
        crossed = [other for other in crossed if not any(root(other) == root(ring) for ring in around)]
        if crossed and around:
            raise SketchError('Two closed profiles of the sketch cross each other inside another outline: trim them into one outline, or move one clear')
        for other in crossed:
            if shaped[other]['hole'] or shaped[other]['parent'] is not None:
                raise SketchError('A closed profile of the sketch crosses a hole or an inner outline: trim them into one outline, or move one clear of the other')
            group[root(index)] = root(other)      # crossing outer loops: one region, their union
        # a loop inside several loops of one crossing group is inside that region once
        rings = []
        for other in around:
            if not any(root(other) == root(seen) for seen in rings):
                rings.append(other)
        loop['hole'], loop['parent'] = len(rings) % 2 == 1, (around[-1] if around else None)
    for index, loop in enumerate(shaped):
        loop['group'] = root(index)
    ordered = []
    for index, loop in enumerate(shaped):
        if not loop['hole']:
            ordered.append(loop)
            ordered += [hole for hole in shaped if hole['hole'] and hole['parent'] == index]
    return ordered


def _densified(polygon, steps=8):
    """The polygon with each side cut into `steps` pieces: a rectangle's four corners alone can all lie outside a circle that crosses it."""
    out = []
    for a, b in zip(polygon, polygon[1:] + polygon[:1]):
        out += [[a[0] + (b[0] - a[0]) * i / steps, a[1] + (b[1] - a[1]) * i / steps] for i in range(steps)]
    return out


def _exact_edge(edge, reverse, points, radii, to3d):
    if edge['kind'] == 'circle':
        return {'kind': 'circle', 'center': to3d(points[edge['center']]), 'radius': radii[edge['name']]}
    if edge['kind'] == 'ellipse':
        c, (major, minor, turn) = points[edge['center']], edge['shape']
        if minor > major:       # the kernel wants the longer half-axis first
            major, minor, turn = minor, major, turn + math.pi / 2
        middle, tip = to3d(c), to3d([c[0] + math.cos(turn), c[1] + math.sin(turn)])
        return {'kind': 'ellipse', 'center': middle, 'major': major, 'minor': minor, 'xdir': [b - a for a, b in zip(middle, tip)]}
    if edge['kind'] == 'line':
        a, b = (points[name] for name in edge['points'])
        a, b = (b, a) if reverse else (a, b)
        return {'kind': 'line', 'a': to3d(a), 'b': to3d(b)}
    if edge['kind'] == 'arc':
        c, a, b = points[edge['center']], points[edge['points'][0]], points[edge['points'][1]]
        start, sweep = _arc_angles(c, a, b, edge['cw'])
        r = math.dist(c, a)
        middle = [c[0] + r * math.cos(start + sweep / 2), c[1] + r * math.sin(start + sweep / 2)]
        a, b = (b, a) if reverse else (a, b)
        return {'kind': 'arc', 'a': to3d(a), 'm': to3d(middle), 'b': to3d(b)}
    if edge['kind'] in ('bspline', 'conic', 'outline'):
        from mtstudio.kernel import sketch_more as more
        if edge['kind'] == 'outline':       # a letter's outline: several exact pieces, moved to the anchor, scaled and turned
            anchor, scale, turn = edge.get('at') or points[edge['points'][0]], edge.get('scale', 1.0), edge.get('rotation', 0.0)
            du, dv = edge.get('shift', (0.0, 0.0))
            pieces = [more.placed_segment(more.scaled_segment(more.shifted_segment(segment, du, dv), scale), to3d, anchor, turn)
                      for segment in edge['contour']['segments']]
        else:
            poles, weights, knots, mults, degree = more.curve_data(edge, points)
            pieces = [more.bspline_segment([to3d(p) for p in poles], weights, knots, mults, degree)]
        return [more.reversed_segment(piece) for piece in pieces[::-1]] if reverse else pieces
    if edge.get('handles'):      # a spline with tangent handles goes to the kernel as the exact bspline it interpolates to (P15)
        from mtstudio.kernel import sketch_more as more
        curve = _spline_curve([(*points[name], 0.0) for name in edge['points']], edge['closed'], edge['handles'], edge.get('pulls'))
        if curve.IsPeriodic():
            curve.SetNotPeriodic()
        poles = [to3d([curve.Pole(i).X(), curve.Pole(i).Y()]) for i in range(1, curve.NbPoles() + 1)]
        knots = [curve.Knot(i) for i in range(1, curve.NbKnots() + 1)]
        mults = [curve.Multiplicity(i) for i in range(1, curve.NbKnots() + 1)]
        piece = more.bspline_segment(poles, [1.0] * len(poles), knots, mults, curve.Degree())
        return [more.reversed_segment(piece)] if reverse else [piece]
    names = edge['points'][::-1] if reverse else edge['points']
    return {'kind': 'spline', 'points': [to3d(points[name]) for name in names], 'closed': edge['closed']}


# ---------------------------------------------------------------- after the solve: tangent arcs turn the right way, fillets round corners
def _unit(u, v):
    length = math.hypot(u, v)
    return (u / length, v / length) if length > 1e-15 else (0.0, 0.0)


def _leaving(edge, end, points):
    """The direction an edge leaves its end point `end` in (a unit vector along the edge, away from that end)."""
    p = points[end]
    if edge['kind'] in STRAIGHT:
        far = points[edge['points'][1] if edge['points'][0] == end else edge['points'][0]]
        return _unit(far[0] - p[0], far[1] - p[1])
    c = points[edge['center']]
    ru, rv = _unit(p[0] - c[0], p[1] - c[1])
    forward = (rv, -ru) if edge['cw'] else (-rv, ru)       # the way the arc runs at that point
    return forward if end == edge['points'][0] else (-forward[0], -forward[1])


def _smooth_arcs(sketch, points):
    """An arc held tangent to an edge it shares an end with turns the way that makes the joint smooth (written `cw` or not): two edges that
    touch leave their common point in opposite directions; leaving it the same way is a cusp."""
    for row in sketch['constraints']:
        if row['kind'] != 'tangent':
            continue
        for name in row['edges']:
            arc = sketch['edges'][name]
            if arc['kind'] != 'arc':
                continue
            joints = []
            for other_row in sketch['constraints']:
                if other_row['kind'] == 'tangent' and name in other_row['edges']:
                    other = sketch['edges'][next(n for n in other_row['edges'] if n != name)]
                    joints += [(other, end) for end in arc['points'] if other['kind'] in STRAIGHT + ('arc',) and end in other['points']]
            if not joints:
                continue

            def cusps():
                count = 0
                for other, end in joints:
                    a, b = _leaving(arc, end, points), _leaving(other, end, points)
                    count += a[0] * b[0] + a[1] * b[1] > 0.5
                return count
            before = cusps()
            arc['cw'] = not arc['cw']
            if cusps() >= before:
                arc['cw'] = not arc['cw']


def _carrier_cross(first, second):
    """Crossings of two carriers, each ('line', point, unit direction) or ('circle', centre, radius)."""
    if first[0] == 'circle' and second[0] == 'line':
        first, second = second, first
    if first[0] == 'line' and second[0] == 'line':
        (_, p, d), (_, q, e) = first, second
        det = d[0] * -e[1] + e[0] * d[1]
        if abs(det) < 1e-12:
            return []
        s = ((q[0] - p[0]) * -e[1] + e[0] * (q[1] - p[1])) / det
        return [(p[0] + s * d[0], p[1] + s * d[1])]
    if first[0] == 'line':
        (_, p, d), (_, c, r) = first, second
        along = (c[0] - p[0]) * d[0] + (c[1] - p[1]) * d[1]
        foot = (p[0] + along * d[0], p[1] + along * d[1])
        h2 = r * r - ((c[0] - foot[0]) ** 2 + (c[1] - foot[1]) ** 2)
        if h2 < -1e-18:
            return []
        h = math.sqrt(max(h2, 0.0))
        return [(foot[0] + h * d[0], foot[1] + h * d[1]), (foot[0] - h * d[0], foot[1] - h * d[1])]
    (_, c1, r1), (_, c2, r2) = first, second
    d = math.dist(c1, c2)
    if d < 1e-15 or d > r1 + r2 + 1e-12 or d < abs(r1 - r2) - 1e-12:
        return []
    a = (r1 * r1 - r2 * r2 + d * d) / (2 * d)
    h = math.sqrt(max(r1 * r1 - a * a, 0.0))
    ex, ey = (c2[0] - c1[0]) / d, (c2[1] - c1[1]) / d
    base = (c1[0] + a * ex, c1[1] + a * ey)
    return [(base[0] - h * ey, base[1] + h * ex), (base[0] + h * ey, base[1] - h * ex)]


def _fillet_geometry(edges, corner, points, radius, where):
    """The fillet of `radius` at `corner` between two edges (a line or an arc each) as they are in `points`: the points where it touches
    them, its centre (a radius from both, on the inside of the corner) and whether it runs clockwise from the first touch to the second.
    Used for the fillet's starting place; raises SketchError when that radius does not fit."""
    p = points[corner]
    leave = [_leaving(edge, corner, points) for edge in edges]
    if abs(leave[0][0] * leave[1][1] - leave[0][1] * leave[1][0]) < 1e-9:
        raise SketchError(f'{where}: {edges[0]["name"]} and {edges[1]["name"]} already meet smoothly (or run back along each other) at {corner}: there is no corner to round')
    carriers = []
    for i, edge in enumerate(edges):
        toward = leave[1 - i]
        if edge['kind'] == 'line':
            d = leave[i]
            n = (-d[1], d[0])
            if n[0] * toward[0] + n[1] * toward[1] < 0:
                n = (-n[0], -n[1])
            carriers.append(('line', (p[0] + n[0] * radius, p[1] + n[1] * radius), d))
        else:
            c = points[edge['center']]
            r = math.dist(c, p)
            inward = _unit(c[0] - p[0], c[1] - p[1])
            inside = inward[0] * toward[0] + inward[1] * toward[1] > 0
            if inside and radius >= r - 1e-12:
                raise SketchError(f'{where}: a fillet of that radius does not fit inside arc {edge["name"]} (radius {r * 1000:.6g} mm)')
            carriers.append(('circle', c, r - radius if inside else r + radius))
    found = sorted(_carrier_cross(*carriers), key=lambda q: math.dist(q, p))
    if not found:
        raise SketchError(f'{where}: no arc of that radius touches both {edges[0]["name"]} and {edges[1]["name"]}')
    centre = list(found[0])
    touches = []
    for edge in edges:
        far_name = next(name for name in edge['points'] if name != corner)
        if edge['kind'] == 'line':
            far = points[far_name]
            d = _unit(far[0] - p[0], far[1] - p[1])
            along = (centre[0] - p[0]) * d[0] + (centre[1] - p[1]) * d[1]
            if not 0 < along < math.dist(p, far) - 1e-12:
                raise SketchError(f'{where}: a fillet of that radius does not fit: line {edge["name"]} is too short for it')
            touches.append([p[0] + along * d[0], p[1] + along * d[1]])
        else:
            c = points[edge['center']]
            r = math.dist(c, p)
            ru, rv = _unit(centre[0] - c[0], centre[1] - c[1])
            touch = [c[0] + r * ru, c[1] + r * rv]
            ends = [touch if name == corner else points[name] for name in edge['points']]
            old = abs(_arc_angles(c, points[edge['points'][0]], points[edge['points'][1]], edge['cw'])[1])
            new = abs(_arc_angles(c, ends[0], ends[1], edge['cw'])[1])
            if not 1e-9 < new < old:
                raise SketchError(f'{where}: a fillet of that radius does not fit: arc {edge["name"]} is too short for it')
            touches.append(touch)
    (au, av), (bu, bv) = touches
    turn = (au - centre[0]) * (bv - centre[1]) - (av - centre[1]) * (bu - centre[0])
    return touches, centre, turn < 0


def _check_fillets(sketch, points):
    """After the solve: each fillet must touch its edges on what is left of them (a radius too large for an edge runs past its far end)."""
    for fillet in sketch.get('fillets', []):
        where, corner = fillet['where'], fillet['corner']
        p = points[corner]
        for name, touch_name in zip(fillet['edges'], fillet['made']):
            edge, touch = sketch['edges'][name], points[touch_name]
            far_name = next(n for n in edge['points'] if n != touch_name)
            far = points[far_name]
            if edge['kind'] == 'line':
                d = (far[0] - p[0], far[1] - p[1])
                along = (touch[0] - p[0]) * d[0] + (touch[1] - p[1]) * d[1]
                if not -1e-12 < along < d[0] * d[0] + d[1] * d[1] - 1e-15:
                    raise SketchError(f'{where}: a fillet of that radius does not fit: line {name} is too short for it')
            else:
                c = points[edge['center']]
                with_corner = [p if n == touch_name else points[n] for n in edge['points']]
                old = abs(_arc_angles(c, *with_corner, edge['cw'])[1])
                new = abs(_arc_angles(c, points[edge['points'][0]], points[edge['points'][1]], edge['cw'])[1])
                if not 1e-9 < new <= old + 1e-9:
                    raise SketchError(f'{where}: a fillet of that radius does not fit: arc {name} is too short for it')


def _finish(sketch, solved, dimensions):
    """The sketch as it is drawn after the solve: a copy whose tangent arcs (fillets too) turn the right way, its fillets checked."""
    edges = {name: {**edge, **({'points': list(edge['points'])} if 'points' in edge else {})} for name, edge in sketch['edges'].items()}
    drawn = {**sketch, 'edges': edges}
    points = {**{name: spot for name, spot in sketch['points'].items() if name.startswith('__')}, **solved['points']}
    _smooth_arcs(drawn, points)
    _check_fillets(drawn, points)
    _text_on_paths(drawn, points, solved.get('radii', {}))
    return drawn, points


def _text_on_paths(sketch, points, radii):
    """Letters of `text ... path E` stand on the solved path: each at its distance along it, turned with it (and by the text's angle)."""
    from mtstudio.kernel.sketch_more import path_frame
    runs, ends = {}, {}
    letters = [edge for edge in sketch['edges'].values() if edge['kind'] == 'outline' and edge.get('path')]
    for edge in letters:
        path = edge['path']
        if path not in runs:
            if path not in sketch['edges'] or sketch['edges'][path]['kind'] == 'outline':
                raise SketchError(f"{edge['where']}: there is no line, arc or curve {path} to run the text along")
            samples = [list(p) for p in edge_samples(sketch['edges'][path], points, radii)]
            runs[path] = samples[::-1] if edge.get('reverse') else samples
            ends[path] = sum(math.dist(a, b) for a, b in zip(runs[path], runs[path][1:]))
    for text in {edge['text'] for edge in letters}:
        mine = [edge for edge in letters if edge['text'] == text]
        scale = mine[0].get('scale', 1.0)
        width = max(edge['along'] + abs(edge['shift'][0]) for edge in mine) * scale
        length = ends[mine[0]['path']]
        start = {'left': 0.0, 'centre': (length - width) / 2, 'center': (length - width) / 2, 'right': length - width}[mine[0]['along_align']]
        for edge in mine:
            at, angle = path_frame(runs[edge['path']], start + edge['along'] * scale)
            edge['at'], edge['rotation'] = at, angle + edge.get('rotation', 0.0)


def _thin(polygon, limit):
    if len(polygon) <= limit:
        return polygon
    return [polygon[i * len(polygon) // limit] for i in range(limit)]


def _free_points(sketch, points):
    """The names of the points no line, arc, circle or curve uses (points drawn on their own), in the order they were drawn."""
    used = set()

    def collect(value):
        if isinstance(value, str):
            used.add(value)
        elif isinstance(value, (list, tuple)):
            for item in value:
                collect(item)
        elif isinstance(value, dict):
            for item in value.values():
                collect(item)
    for edge in sketch['edges'].values():
        collect({key: item for key, item in edge.items() if key not in ('kind', 'name', 'where')})
    return [name for name in sketch['points'] if name != ORIGIN and not name.startswith('__') and name not in used and name in points]


def build(plane, entities, dimensions, angles=(), *, allow_construction=False):
    """The Sketch module's outputs: profile, path, paths, axis, plane and lines (every drawn line, in the order drawn)."""
    origin, normal = plane['origin'], plane['normal']
    sketch = parse(entities, dimensions, angles)
    solved = solve(sketch, dimensions, angles=angles or (), analyse=True)
    if not solved['solved']:
        raise SketchError('The sketch constraints cannot all be met' + _unmet(sketch, solved, dimensions, angles))
    sketch, points = _finish(sketch, solved, dimensions)
    radii = solved['radii']
    u, v, n = plane_basis(normal)
    to3d = lambda p: _to3d(origin, u, v, p)
    axis_edge = next((edge for edge in sketch['edges'].values() if edge['kind'] == 'axis'), None)
    if axis_edge:
        start, end = to3d(points[axis_edge['points'][0]]), to3d(points[axis_edge['points'][1]])
    else:
        start, end = to3d([0.0, 0.0]), to3d([0.0, 1.0])     # no centre line drawn: the sketch's own second axis
    axis = {'startPoint': {'coordinates': start}, 'endPoint': {'coordinates': end}, 'construction': True}
    plane_out = {'origin': list(origin), 'normal': list(n), 'datum': False}
    lines = [{'startPoint': {'coordinates': to3d(points[edge['points'][0]])}, 'endPoint': {'coordinates': to3d(points[edge['points'][1]])}}
             for edge in sketch['edges'].values() if edge['kind'] == 'line' and not edge.get('construction')]      # every drawn line: a weldment skeleton's members
    # how far the rules pin the drawing, as the feature tree marks it (SolidWorks: (-) under-defined, (+) over-defined, nothing fully defined)
    plane_out['defined'] = 'over' if solved.get('redundant') else 'under' if solved.get('dof') else 'fully'
    free = _free_points(sketch, points)
    if free:      # points drawn on their own (hole centres): Sketch points reads them from the plane
        plane_out['sketchPoints'] = [to3d(points[name]) for name in free]
    if sketch.get('regions'):       # picked regions of crossing curves (F1): the profile is those faces of the drawing
        profile, outline = _region_profile(sketch, points, radii, to3d, origin, u, v, n)
        if solved.get('redundant'):
            profile['warnings'] = [f'The sketch is over-defined: {text} repeats what the other constraints already fix' for text in solved['redundant'][:4]]
        path = {'backend': 'Open CASCADE', 'status': 'valid', 'valid': True, 'kind': 'sketch path', 'closed': True, 'segment_count': len(profile['loops'][0]),
                'length': sum(math.dist(a, b) for a, b in zip(outline, outline[1:] + outline[:1])), 'points': [{'coordinates': p} for p in outline + outline[:1]]}
        return {'profile': profile, 'path': path, 'paths': [], 'axis': axis, 'plane': plane_out, 'lines': lines}
    empty = {'backend': 'Open CASCADE', 'status': 'valid', 'valid': True, 'kind': 'sketch path', 'length': 0.0, 'segment_count': 0, 'points': []}
    if (sketch.get('canvases') or allow_construction) and _reference_only(sketch):
        nothing = {'points': [], 'closed': False, 'representation': 'reference sketch', 'loops': [], 'normal': list(n), 'samples': []}
        return {'profile': nothing, 'path': empty, 'paths': [], 'axis': axis, 'plane': plane_out, 'lines': lines}
    rings, chains, loose = _pieces(sketch, points)       # a branch point or an arc of no length is an error here
    if not rings and not chains:
        if free and _reference_only(sketch):     # points drawn on their own (hole centres), nothing else
            nothing = {'points': [], 'closed': False, 'representation': 'point sketch', 'loops': [], 'normal': list(n), 'samples': []}
            return {'profile': nothing, 'path': empty, 'paths': [], 'axis': axis, 'plane': plane_out, 'lines': lines}
        raise SketchError('The sketch has no closed profile yet: draw edges that form a loop')
    # each open chain of lines, arcs and splines is a path (to sweep a profile along, place copies on, or run a weldment member along), not a profile
    paths = [_chain_curve(chain, points, radii, to3d) for chain in chains]
    if not rings:
        nothing = {'points': [], 'closed': False, 'representation': 'open sketch', 'loops': [], 'normal': list(n), 'samples': [],
                   'open_paths': len(paths), 'loose_ends': loose}      # what an extrude or a loft is told: no profile here, and why
        return {'profile': nothing, 'path': paths[0], 'paths': paths, 'axis': axis, 'plane': plane_out, 'lines': lines}
    loops = _shaped(rings, points, radii)
    exact, entities = [], []
    for loop in loops:       # outer loops run counter-clockwise seen from the normal, holes clockwise; each outer loop is followed by its holes
        want_ccw = not loop['hole']
        flip = (loop['area'] > 0) != want_ccw
        ordered = loop['edges'][::-1] if flip else loop['edges']
        segments, names = [], []
        for edge, reverse in ordered:
            made = _exact_edge(edge, reverse != flip, points, radii, to3d)
            made = made if isinstance(made, list) else [made]
            segments += made
            names += [edge.get('name')] * len(made)
        exact.append(segments)
        entities.append(names)
    polygon = loops[0]['polygon']
    profile = {'points': [{'coordinates': to3d(p)} for p in _thin(polygon, 128)], 'closed': True, 'representation': 'sketch',
               'loops': exact, 'normal': list(n), 'samples': [[to3d(p) for p in loop['polygon'] + loop['polygon'][:1]] for loop in loops],
               'loop_entities': entities}       # the sketch entity of each segment: which entity a swept face came from (kernel.face_provenance)
    regions = len({loop['group'] for loop in loops if not loop['hole']})      # crossing outer loops make one region between them
    if regions > 1:
        profile['regions'] = regions       # several separate outer loops: an extrude makes one solid per region (a compound)
    if solved.get('redundant'):
        profile['warnings'] = [f'The sketch is over-defined: {text} repeats what the other constraints already fix' for text in solved['redundant'][:4]]
    outline = [to3d(p) for p in _thin(polygon, 512)]
    path = {'backend': 'Open CASCADE', 'status': 'valid', 'valid': True, 'kind': 'sketch path', 'closed': True, 'segment_count': len(loops[0]['edges']),
            'length': sum(math.dist(a, b) for a, b in zip(outline, outline[1:] + outline[:1])), 'points': [{'coordinates': p} for p in outline + outline[:1]]}      # the outer outline, closed
    if paths:       # closed loops and open lines: the loops are the profile, the lines its paths
        profile['warnings'] = profile.get('warnings', []) + [open_lines_note(loose)]
        profile['open_paths'] = len(paths)
    return {'profile': profile, 'path': path, 'paths': paths, 'axis': axis, 'plane': plane_out, 'lines': lines}


def _chain_curve(chain, points, radii, to3d):
    """An open chain [(edge, reversed)] as a Curve: its samples end to end, its length and how many edges it has."""
    samples = []
    for edge, reverse in chain:
        run = edge_samples(edge, points, radii)
        run = run[::-1] if reverse else run
        samples += run if not samples else run[1:]
    path = [to3d(p) for p in samples]
    return {'backend': 'Open CASCADE', 'status': 'valid', 'valid': True, 'kind': 'sketch path', 'closed': False, 'segment_count': len(chain),
            'length': sum(math.dist(a, b) for a, b in zip(path, path[1:])), 'points': [{'coordinates': p} for p in path]}


def _region_faces(sketch, points, radii, to3d):
    """The picked regions of the drawing: the faces its curves (crossing or not, loose ends allowed) cut the plane into that hold a
    `region` point, fused when they touch. [(face)]"""
    from mtstudio.kernel.geometry_kernel import _sketch_edge
    from mtstudio.kernel.sketch_more import region_faces
    edges = []
    origin, du, dv = to3d([0.0, 0.0]), to3d([1.0, 0.0]), to3d([0.0, 1.0])
    u = [b - a for a, b in zip(origin, du)]
    v = [b - a for a, b in zip(origin, dv)]
    normal = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
    for edge in sketch['edges'].values():
        if edge['kind'] == 'axis' or edge.get('construction'):
            continue
        made = _exact_edge(edge, False, points, radii, to3d)
        for segment in made if isinstance(made, list) else [made]:
            edges.append(_sketch_edge(segment, normal))
    if not edges:
        raise SketchError('The sketch has no curves to make regions from')
    chosen = region_faces(edges, sketch['regions'], to3d)
    faces = []
    for face, _ in chosen:
        if not any(face.IsSame(seen) for seen in faces):
            faces.append(face)
    if len(faces) > 1:
        from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
        from mtstudio.kernel.kernel_options import tuned_boolean
        from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
        from OCP.TopAbs import TopAbs_FACE
        from OCP.TopExp import TopExp_Explorer
        from mtstudio.kernel.occ_compat import occ_face
        union = faces[0]
        for face in faces[1:]:
            union = tuned_boolean(BRepAlgoAPI_Fuse, union, face).Shape()
        unify = ShapeUpgrade_UnifySameDomain(union, True, True, True)
        unify.Build()
        faces, explorer = [], TopExp_Explorer(unify.Shape(), TopAbs_FACE)
        while explorer.More():
            faces.append(occ_face(explorer.Current()))
            explorer.Next()
    return faces


def _region_profile(sketch, points, radii, to3d, origin, u, v, n):
    """The profile of a sketch with `region` picks: each picked face's outer boundary (counter-clockwise) and its holes (clockwise)."""
    from mtstudio.kernel.sketch_more import face_loops, reversed_segment
    from3d = lambda p: [sum((p[i] - origin[i]) * u[i] for i in range(3)), sum((p[i] - origin[i]) * v[i] for i in range(3))]
    exact, polygons = [], []
    for face in _region_faces(sketch, points, radii, to3d):
        for index, (segments, polygon) in enumerate(face_loops(face, from3d)):
            if (_signed_area(polygon) > 0) != (index == 0):
                segments, polygon = [reversed_segment(s) for s in segments[::-1]], polygon[::-1]
            exact.append(segments)
            polygons.append(polygon)
    first = polygons[0]
    profile = {'points': [{'coordinates': to3d(p)} for p in _thin(first, 128)], 'closed': True, 'representation': 'sketch', 'loops': exact,
               'normal': list(n), 'samples': [[to3d(p) for p in polygon + polygon[:1]] for polygon in polygons]}
    outer = sum(1 for polygon in polygons if _signed_area(polygon) > 0)
    if outer > 1:
        profile['regions'] = outer
    return profile, [to3d(p) for p in _thin(first, 512)]


def region_polygons(entities, dimensions, angles=()):
    """The picked regions as polygons in the sketch's u, v (for the editor to shade)."""
    sketch = parse(entities, dimensions, angles)
    solved = solve(sketch, dimensions, angles=angles or ())
    drawn, points = _finish(sketch, solved, dimensions)
    return _editor_regions(drawn, points, solved['radii'])


def _editor_regions(drawn, points, radii):
    to3d = lambda p: [p[0], p[1], 0.0]
    from mtstudio.kernel.sketch_more import face_loops
    out = []
    for face in _region_faces(drawn, points, radii, to3d):
        out.append([polygon for _, polygon in face_loops(face, lambda p: [p[0], p[1]])])
    return out


def editor_state(entities, dimensions, drag=None, angles=(), auto=None, quick=False):
    """What the sketch editor draws: solved points, a polyline per edge, what is still free, and whether the profile closes.
    auto: AutoConstrain's options (angle and length tolerances, add dimensions too: sketch_more.suggestions).
    quick (audit SK-052, only with a drag): the answer for one step of a drag. It leaves out what only matters once the pointer is let go
    (the check that the closed loops make a good profile, the Inspect findings, the edge parts) and rounds the drawn outlines to a nanometre,
    which on a 500-edge sketch takes the solve from about 36 to about 17 ms and the reply from 384 to about 200 KB. The answer says
    `partial`: the editor keeps the last full answer's other fields and asks for a full one when the drag ends."""
    quick = bool(quick and drag)
    sketch = parse(entities, dimensions, angles)
    solved = solve(sketch, dimensions, drag=drag, analyse=True, angles=angles or ())
    message = ''
    if not solved['solved'] and not drag:       # name the constraint to take out first (not while dragging: that answer is wanted at once)
        culprits = _culprits(sketch, dimensions, angles or (), budget=1.0)
        solved['culprits'] = culprits
        solved['failed'] = [f'{text} (without it the rest can be met)' for text in culprits[:2]] + [text for text in solved['failed'] if text not in culprits[:2]]
    try:
        drawn, points = _finish(sketch, solved, dimensions)
    except SketchError as error:
        drawn, points, message = sketch, solved['points'], str(error)
    samples = {name: edge_samples(edge, points, solved['radii']) for name, edge in drawn['edges'].items() if not edge.get('builtin')}
    infinite = sorted(name for name, edge in drawn['edges'].items() if edge.get('infinite'))
    for name in infinite:       # drawn far past both ends: a line without ends (the editor leaves it out of Fit); a ray past its second only
        (au, av), (bu, bv) = samples[name]
        length = math.hypot(bu - au, bv - av) or 1.0
        reach = 1.0 / length
        start = [au, av] if drawn['edges'][name].get('ray') else [au - (bu - au) * reach, av - (bv - av) * reach]
        samples[name] = [start, [bu + (bu - au) * reach, bv + (bv - av) * reach]]
    path_ok, regions, open_paths = False, [], 0
    if quick and not sketch.get('regions'):
        return {**solved, 'samples': {name: [[round(u, 9), round(v, 9)] for u, v in run] for name, run in samples.items()},
                'infinite': infinite, 'partial': True}
    if sketch.get('regions') and not message:
        try:
            regions = _editor_regions(drawn, points, solved['radii'])
            closed = True
        except SketchError as error:
            closed, message = False, str(error)
    else:
        try:
            rings, chains, loose = _pieces(drawn, points)
            open_paths = len(chains)
            if rings or not chains:
                _shaped(rings, points, solved['radii'])
                closed = not message
            else:       # open chains only: it finishes as paths, and says what an extrude of it would say
                path_ok = not message
                closed, message = False, message or open_message(len(chains), loose, 'extrude')
        except SketchError as error:
            closed, message = False, message or str(error)
    construction = sorted(name for name, edge in drawn['edges'].items() if edge.get('construction') and not edge.get('builtin'))
    from mtstudio.kernel.sketch_more import inspect, suggestions
    if sketch.get('canvases') and _reference_only(drawn) and solved['solved']:      # a canvas alone can be finished: a picture on a plane
        path_ok, message = True, ''
    extra = {'infinite': infinite, 'regions': regions, 'canvases': sketch.get('canvases', []), 'inspect': inspect(drawn, points, samples),
             'suggest': [], 'parts': _parts(drawn)}
    if solved['solved'] and not drag:      # rules the drawing nearly keeps already (AutoConstrain), less any that the rest makes redundant
        offered = suggestions(drawn, points, solved['radii'], auto=auto)
        if offered:
            try:
                trial = parse(list(entities) + offered, dimensions, angles)
                checked = solve(trial, dimensions, angles=angles or (), check=True)
                if checked['solved']:
                    extra['suggest'] = [text for text in offered if text not in checked.get('redundant', [])]
            except SketchError:
                pass
    return {**solved, 'samples': samples, 'closed': closed, 'path_ok': path_ok, 'open_paths': open_paths, 'profile_message': message,
            'construction': construction, **extra}


def _reference_only(sketch):
    """Whether the sketch draws nothing of a profile: only construction geometry (and canvases)."""
    return not any(edge['kind'] != 'axis' and not edge.get('construction') for edge in sketch['edges'].values())


def _parts(sketch):
    """Each edge's kind and points, for the editor to pick and snap to edges and points a shorthand wrote out."""
    out = {}
    for name, edge in sketch['edges'].items():
        if edge.get('builtin'):
            continue
        row = {'kind': edge['kind']}
        if 'points' in edge:
            row['points'] = list(edge['points'])
        if 'center' in edge:
            row['center'] = edge['center']
        out[name] = row
    return out


def _unmet(sketch, solved, dimensions, angles):
    """The text after 'cannot all be met': the constraint to take out first (when one is found), then the ones left unmet."""
    culprits = _culprits(sketch, dimensions, angles or ())
    lead = f'; remove or change "{culprits[0]}": without it the rest can be met' if culprits else ''
    if len(culprits) > 1:
        lead += ' (so could ' + ', '.join(f'"{text}"' for text in culprits[1:3]) + ')'
    failed = [text for text in solved['failed'] if not culprits or text != culprits[0]]
    return lead + ('; unmet: ' + '; '.join(failed[:4]) if failed else '') if lead else (': ' + '; '.join(failed[:4]) if failed else '')
