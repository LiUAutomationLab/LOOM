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
         [handle P D pull W]   (audit SK-069) and how hard: W times the natural pull (1 plain, above 1 a fuller curve there, below 1 a tighter one);
                               a length (pull #i, pull 12mm) is the length of the handle itself
    axis NAME P Q              centre line: construction only, used as the sketch's `axis` output
    construction E [F ...]     the edges help the solver but are not part of the profile (drawn dashed)
    H, V                       built-in construction lines through O along the first and second axis (unless the sketch names its own H or V)
    rectangle NAME P Q | rectangle NAME P W H | rectangle NAME centre C Q | rectangle NAME centre C W H
                               four lines NAME.s1..s4 (from the first corner, counter-clockwise when W, H > 0) between corners NAME.p1..p4
    slot NAME C1 C2 W          straight slot round centres C1 and C2, W wide: lines NAME.l1, NAME.l2, end arcs NAME.k1 (at C1), NAME.k2, construction centre line NAME.c
    block NAME = STATEMENT; STATEMENT ...
                               (audit SK-114) a group of shapes with a name, O its base point; alone it draws nothing (sketch_blocks.py)
    insert NAME BLOCK U V [turn D] [scale S] [fixed]
                               one rigid copy of it, its base point NAME.O at U, V; its shapes are NAME.bar ...; copies joined at points move
                               as a flat mechanism (SK-139)
    derived NAME I U V [turn D] [scale S] [fixed]
                               (SK-115) the same for a whole sketch, entry I of the sketches list: it follows its source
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
    ... D back                 (audit DM-006) after either: to the line's other way, from its second point to its first. The line keeps the
                               way it has when D changes; `back`, or `ahead` for the way the line runs, says which it is where the drawing alone would not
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
    ... tol:H7 pre:2X suf:THRU dec:2   last of all, any of: its tolerance (H7, +/-0.1, +0.2_-0.1), the text before and after the value (_ for a space), its decimals;
                               dwg:yes puts this size on the drawing as it stands here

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
    region U V [left E ...] [right F ...]   the profile is the closed region of the (crossing) curves around U V; several regions join. left and
                               right name the edges round it by the side the region is on as each edge runs (inside a circle is left): they
                               say which region it is when sizes change, U V only chooses between two alike. The editor writes them (SK-101)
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
from mtstudio.kernel import sketch_dense  # noqa: E402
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
EARC_RECORD = 'earcof'      # what an elliptical arc between two points writes (sketch_variants.settle_earcs)
EARC_RULES, _EARC_PIECE = ('tangent', 'online', 'oncurve', 'perpendicular', 'normal', 'smooth', 'curvature', 'concentric', 'equal', 'dim', 'ref'), re.compile(r'(\w+)(?:\.k[1-4])?')
OFFSET_RECORD = 'offsetof'      # what an `offset` writes for check_offsets besides its edges (not a statement of the language)
ARC_SAMPLES, CIRCLE_SAMPLES, SPLINE_SAMPLES = 24, 72, 16


class SketchError(ValueError):
    pass


# ---------------------------------------------------------------- the plane's axes
def framed(plane, origin=None, horizontal=None, offset=0.0):
    """The sketch plane with its origin dropped square onto it from a given point, and its horizontal (xDirection) along a given line (audit SK-004);
    then moved `offset` (metres) along its normal, so a loft's sections need no offset plane each (NewModel9 review, 2026-12-22)."""
    origin, horizontal = next(iter(origin or []), None), next(iter(horizontal or []), None)
    offset = float(offset or 0.0)
    if origin is None and horizontal is None and not offset:
        return plane
    n = plane_basis(plane['normal'])[2]
    made = dict(plane)
    if offset:
        made['origin'] = [float(c) + offset * n[i] for i, c in enumerate(plane.get('origin') or (0.0, 0.0, 0.0))]
        plane = made
    if origin is not None:
        p, o = [float(c) for c in origin['coordinates']], [float(c) for c in plane.get('origin') or (0.0, 0.0, 0.0)]
        off = sum((p[i] - o[i]) * n[i] for i in range(3))
        made['origin'] = [p[i] - off * n[i] for i in range(3)]
    if horizontal is not None:
        a, b = horizontal['startPoint']['coordinates'], horizontal['endPoint']['coordinates']
        way = [float(b[i]) - float(a[i]) for i in range(3)]
        out, length = sum(way[i] * n[i] for i in range(3)), math.sqrt(sum(c * c for c in way))
        way = [way[i] - out * n[i] for i in range(3)]
        flat = math.sqrt(sum(c * c for c in way))
        if flat <= 1e-6 * max(length, 1e-12):
            raise SketchError('Horizontal along: that line stands square on the sketch plane, so it gives no direction in it. Pick one that runs along the plane')
        u, v, _ = plane_basis(plane['normal'])      # the line lies that way; which end is the right hand is the plane's own choice, not the edge's, so it never turns over
        right, up = (sum(way[i] * axis[i] for i in range(3)) / flat for axis in (u, v))
        turn = -1.0 if right < -1e-6 or abs(right) <= 1e-6 and up < 0 else 1.0
        made['xDirection'] = [turn * c / flat for c in way]
    return made


def plane_basis(normal, along=None):
    """Two in-plane axes for a plane normal, so that u x v = normal. XY gives (+X, +Y), XZ (normal -Y) gives (+X, +Z), YZ (+Y, +Z).
    `along`: the plane's own horizontal (framed), when it has one."""
    length = math.sqrt(sum(c * c for c in normal))
    if length <= 1e-12:
        raise SketchError('Sketch plane needs a nonzero normal')
    n = tuple(c / length for c in normal)
    if abs(n[2]) > 1 - 1e-9:
        u = (1.0, 0.0, 0.0)
    else:
        r = math.hypot(n[0], n[1])
        u = (-n[1] / r, n[0] / r, 0.0)      # the world Z axis crossed with the normal
    if along:
        out = sum(a * b for a, b in zip(along, n))
        u = tuple(a - out * b for a, b in zip(along, n))
        size = math.sqrt(sum(c * c for c in u)) or 1.0
        u = tuple(c / size for c in u)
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
        if re.match(r'[-+]?[#@%]\d', str(token)):
            raise SketchError(f'{where}: {token} is a size, and this place takes a written number. Draw it roughly here and hold it with a dimension, '
                              'such as "dim dx O p #0" for a point or "dim radius c #0" for a circle') from None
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


def no_point(name, where, known=(), space=False, before='') -> SketchError:
    """The error for a point that is not there, saying what to write instead: models wrote `origin` for the sketch
    origin and tried the same word again and again (the human test, 2026-12-11)."""
    said = f'{where}: there is no point {name}{before}'
    if not space and re.fullmatch(r'(?i)o|origin(\.point)?', str(name)):
        return SketchError(f'{said}. The sketch origin is the point {ORIGIN} (a capital letter O): write {ORIGIN}')
    own = [point for point in known if point != ORIGIN and not str(point).startswith('__')][:12]
    return SketchError(f'{said}. Draw it first: point {name if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", str(name)) else "NAME"} ' + ('X Y Z' if space else f'U V, or use {ORIGIN} for the sketch origin')
                       + (f'. Points so far: {", ".join(own)}' if own else ''))


# ---------------------------------------------------------------- shorthands: rectangle, slot and polygon are written out as plain statements
class _Shapes:
    """What a shorthand needs while it is written out: where the points it names were drawn, and what its values come to (a guess)."""

    def __init__(self, rows, dimensions, angles):
        self.known, self.dimensions, self.angles = {ORIGIN: (0.0, 0.0)}, dimensions or [], angles or []
        self.refused = {}   # point name -> why its place could not be read
        self.fixed = {ORIGIN}      # points drawn fixed (or held by a fix rule): shorthands can write what they make from them as fixed too
        self.edges = {'H': ('line', ORIGIN, '__H'), 'V': ('line', ORIGIN, '__V')}
        self.known.update({'__H': (1.0, 0.0), '__V': (0.0, 1.0)})
        self.joined, self.corners, self.tangents = {}, {}, set()      # `coincident` points; fillets and chamfers: {name: statement} (worked out when an offset names one)
        for tokens, where in rows:
            if tokens[0] == 'point' and len(tokens) in (4, 5):
                try:
                    self.known.setdefault(tokens[1], (_number(tokens[2], where), _number(tokens[3], where)))
                except SketchError as error:   # said when a shape asks for the point: "there is no point p1" hid that its place was a size
                    self.refused.setdefault(tokens[1], error)
                if len(tokens) == 5 and tokens[4] == 'fixed':
                    self.fixed.add(tokens[1])
            elif tokens[0] == 'fix' and len(tokens) == 2:
                self.fixed.add(tokens[1])
            self.register(tokens)

    def register(self, tokens):
        """What a plain statement draws, for shorthands that work from other edges (tangent circles, offsets ...)."""
        kind, n = tokens[0], len(tokens)
        if kind == 'coincident' and n == 3:
            first, second = self.same(tokens[1]), self.same(tokens[2])
            if first != second:
                self.joined[second] = first
        elif kind in ('fillet', 'chamfer') and n >= 4:
            self.corners[tokens[1]] = tokens
        elif kind == 'tangent' and n in (3, 4):
            self.tangents.add(frozenset(tokens[1:3]))
        elif kind in ('line', 'axis') and n == 4:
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

    def same(self, name):
        """The one name that stands for a point and every point joined to it with `coincident`."""
        while name in self.joined:
            name = self.joined[name]
        return name

    def corner(self, name, where):
        """A fillet or chamfer as the edge it draws, and what it cuts: (row, corner point, {edge: its new end}). The row is
        ('arc', NAME.c, NAME.t1, NAME.t2, clockwise) or ('line', NAME.t1, NAME.t2); its points are put where the drawing has them."""
        tokens = self.corners[name]
        kind = tokens[0]
        two = tokens[2] in self.edges and len(tokens) >= 5 and tokens[3] in self.edges
        usable = {key: row for key, row in self.edges.items() if row[0] in ('line', 'arc') and key not in ('H', 'V')}
        ends = lambda key: [self.same(end) for end in self.ends(key, where)]
        if two:
            pair = tokens[2:4]
            shared = [end for end in ends(pair[0]) if end in ends(pair[1])]
            corner = shared[0] if shared else None
        else:
            corner = self.same(tokens[2])
            pair = [key for key in usable if corner in ends(key)]
        if len(pair) != 2 or corner is None or any(key not in usable for key in pair):
            raise SketchError(f'{where}: {name} does not round a corner of two lines or arcs, so it cannot be offset')
        points = {self.same(key): list(value) for key, value in self.known.items()}
        edges = [{'kind': 'line', 'name': key, 'points': ends(key)} if usable[key][0] == 'line' else
                 {'kind': 'arc', 'name': key, 'center': self.same(usable[key][1]), 'points': ends(key), 'cw': usable[key][4]} for key in pair]
        made = [f'{name}.{suffix}' for suffix in (('t1', 't2', 'c') if kind == 'fillet' else ('t1', 't2'))]
        p, leave = points[corner], [_leaving(edge, corner, points) for edge in edges]
        size = abs(self.length(tokens[4 if two else 3], where, 0.002)) or 0.002
        if kind == 'fillet':
            for scale in (1, 0.5, 0.25, 0.125, 0.0625, 0):
                try:
                    touches, centre, cw = _fillet_geometry(edges, corner, points, size * scale, where)
                    break
                except (SketchError, ZeroDivisionError):
                    if not scale:
                        raise SketchError(f'{where}: the corner {name} rounds is not drawn yet, so it cannot be offset') from None
            spots, row = [*touches, centre], ('arc', made[2], made[0], made[1], cw)
        else:
            values, back = tokens[4 if two else 3:], size
            if len(values) == 2:
                back = abs(self.length(values[1], where, size)) or size
            elif len(values) == 3:      # D angle A: the triangle cut off has D, the angle A at its end and the corner's own angle
                turn, inside = abs(self.angle(values[2], where)), math.acos(max(-1.0, min(1.0, sum(a * b for a, b in zip(*leave)))))
                back = size * math.sin(turn) / math.sin(turn + inside) if math.sin(turn + inside) > 1e-6 else size
            spots = [[p[0] + d[0] * reach, p[1] + d[1] * reach] for d, reach in zip(leave, (size, back))]
            row = ('line', made[0], made[1])
        for label, at in zip(made, spots):
            self.known[label] = tuple(at)
        return row, corner, {pair[0]: made[0], pair[1]: made[1]}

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
            raise self.refused.get(name) or no_point(name, where, self.known)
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
        if n == 6:      # line NAME U1 V1 U2 V2: the ends as coordinates (practice 3.4, 2026-12-10: "line l1 p1 4 0" was refused)
            return _coordinate_line
        if n == 5 and mode != 'midpoint' and (_PLACE.fullmatch(tokens[2]) is None) != (_PLACE.fullmatch(tokens[4]) is None):
            return _coordinate_line     # line NAME P U V or line NAME U V P: one end a point, the other a place (3.4 rerun: "line l1 a 4mm -3mm")
        return variants.line_midpoint if n == 5 and mode == 'midpoint' else None
    if head == 'circle':
        if n == 5 and tokens[3] in ('dia', 'Ø'):      # circle NAME C dia D: a drawing's Ø (practice 3.6 gave a Ø125 as the radius)
            return lambda t, w, s: [f'circle {t[1]} {t[2]} {abs(s.length(t[4], w, 0.02)) / 2 or 0.01!r}', f'dim diameter {t[1]} {t[4]}']
        return variants.circle_variant if n >= 5 and mode in ('through', 'diameter', 'tangent') else None
    if head == 'arc':
        return variants.arc_variant if n == 6 and mode in ('through', 'tangent') and tokens[5] != 'cw' else None
    if head in ('cline', 'xline', 'ray'):
        return lambda t, w, s: variants.construction_line(t, w, s, infinite={'xline': 'infinite', 'ray': 'oneway'}.get(t[0]))
    return getattr(variants, head)


def _coordinate_line(tokens, where, shapes):
    """line NAME U1 V1 U2 V2 (or one end a point: line NAME P U V, line NAME U V P): an end that lands on a point already drawn (the
    last line's end) is that point, so lines written end to end by coordinates join into one outline; any other end is a new point
    NAME.a or NAME.b."""
    name, out, ends, rest = tokens[1], [], [], list(tokens[2:])
    for suffix in ('a', 'b'):
        if _PLACE.fullmatch(rest[0]) is None and not rest[0].startswith('#'):   # a point already drawn: line NAME P U V
            ends.append(rest.pop(0))
            continue
        u, v = rest.pop(0), rest.pop(0)
        spot = (_value(u, shapes.dimensions, where), _value(v, shapes.dimensions, where))
        found = next((known for known, at in shapes.known.items() if math.dist(at, spot) < 1e-9), None)
        if found is None:
            found = f'{name}.{suffix}'
            out.append(_point_text(found, *spot))
            shapes.known[found] = spot
        ends.append(found)
    return out + [f'line {name} {ends[0]} {ends[1]}']


_PLACE = re.compile(r'[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?(mm|cm|m|in)?')


def _split(text):
    from mtstudio.kernel import sketch_blocks
    from mtstudio.kernel.sketch_more import split
    return sketch_blocks.tokens(text) if sketch_blocks.is_block(text) else split(text)


_SHOWN_AS = ('ordinate', 'flip', 'hidden')      # after `at DU DV`: how the editor draws a dimension, not geometry
_NOTES = re.compile(r'(tol|pre|suf|dec|name|dwg):(\S+)')       # last of all: tolerance, text before and after the value, decimals (audit DM-089, 093, 095), name (DM-041), dwg:yes = put this size on the drawing (DM-155)


def dimension_note(tokens, where=''):
    """(the tokens without their note words, {'tol', 'pre', 'suf', 'dec'}) of a dim or ref statement: `dim dx a b #0 tol:H7 pre:2X suf:THRU_ALL dec:2`, an underscore for a
    space. A tolerance that cannot be read is refused here, so nobody draws one the checks and the drawing cannot use."""
    note = {}
    while len(tokens) > 3 and (found := _NOTES.fullmatch(tokens[-1])) and found[1] not in note:
        note[found[1]], tokens = found[2].replace('_', ' '), tokens[:-1]
    if 'tol' in note:
        from mtstudio.kernel import tolerances
        try:
            tolerances.read(note['tol'], angle=tokens[1] in _ANGLE_KINDS)
        except ValueError as exc:
            raise SketchError(f'{where}: {exc}') from exc
    if 'name' in note:      # a driven size later steps can read: `ref distance P Q name:gap`, then sketch.gap
        if tokens[0] != 'ref':
            raise SketchError(f'{where}: only a driven size (ref) takes a name. A size that drives the sketch can read a parameter instead')
        note['name'] = note['name'].replace(' ', '_')
        if not re.fullmatch(r'[A-Za-z]\w*', note['name']):
            raise SketchError(f"{where}: a name is a letter followed by letters, digits or underscores, not {note['name']}")
    if note.get('dwg', 'yes') != 'yes' or 'dwg' in note and (tokens[0] != 'dim' or tokens[1] in _ANGLE_KINDS):
        raise SketchError(f'{where}: dwg:yes goes on a length that drives the sketch')
    if 'dec' in note and not re.fullmatch(r'[0-6]', note['dec']):
        raise SketchError(f'{where}: dec takes a whole number of decimals from 0 to 6')
    return tokens, note


_ANGLE_KINDS = ('angle', 'corner', 'anglepts', 'arcangle', 'doubleangle')


def _statements(entities, dimensions, angles):
    """The statements as (tokens, where), with each shorthand written out as the plain statements it stands for (they keep its `where`)."""
    from mtstudio.kernel import sketch_blocks
    rows, numbers, blocks = [], [], sketch_blocks.definitions(entities)
    for number, text in enumerate(entities, 1):
        tokens = _split(text)
        if tokens[:1] == ['block']:      # a definition draws nothing: its copies do
            continue
        if tokens and tokens[0] in ('dim', 'ref'):
            tokens = dimension_note(tokens, f'Sketch statement {number} ("{text}")')[0]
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
            numbers.append(number)
    if not any(_maker(tokens) is not None or tokens[0] in ('pattern', 'insert') for tokens, _ in rows):
        return rows
    shapes, out = _Shapes(rows, dimensions, angles), []
    _refuse_shared_names([*((['block', name], '') for name in blocks), *rows])
    for (tokens, where), number in zip(rows, numbers):
        maker = _maker(tokens)
        if tokens[0] == 'pattern':      # copies of items drawn before it, at their solved places moved or turned (sketch_pattern)
            from mtstudio.kernel import sketch_pattern
            maker = lambda t, w, s, number=number: sketch_pattern.expand(t, w, entities, number - 1, dimensions, angles, [row for row, _ in out])
        if tokens[0] == 'insert':      # a copy of a block: rigid (sketch_blocks)
            maker = lambda t, w, s: sketch_blocks.expand(t, w, blocks, dimensions, angles)
        if maker is None:
            out.append((tokens, where))
            continue
        for text in maker(tokens, where, shapes):
            made = text if isinstance(text, list) else _split(text)
            out.append((made, where))
            if made[0] == 'point':
                shapes.known[made[1]] = (float(made[2]), float(made[3]))
            shapes.register(made)
    return out


_SHAPES = {'block', 'insert', 'rectangle', 'slot', 'polygon', 'pattern', 'regular', 'eslot', 'aerofoil', 'equation'}
_EDGES = {'line', 'axis', 'arc', 'circle', 'ellipse', 'spline', 'bspline', 'conic', 'fillet', 'chamfer'}


def _refuse_shared_names(rows):
    """`rectangle r ...` and then `circle r ...`: r meant both, and nothing said so (MT review B8, 2026-12-13). Two plain edges or points of one
    name are refused where they are read (parse); a shape is written out as edges of other names, so it is looked at here."""
    names = {}
    for tokens, where in rows:
        if len(tokens) < 2 or tokens[0] not in _SHAPES | _EDGES:
            continue
        before = names.get(tokens[1])
        names.setdefault(tokens[1], tokens[0])
        if before and (before in _SHAPES or tokens[0] in _SHAPES):
            raise SketchError(f'{where}: {tokens[1]} already exists (a {before}): give this one another name')


def unused_dimensions(entities, dimensions):
    """A note for the values of `dimensions` no statement uses (#0 is the first): usually a number that was meant to drive something."""
    used = {int(found) for text in entities if isinstance(text, str) for found in re.findall(r'#(\d+)', text)}
    spare = [f'#{index} ({_shown_size(value)})' for index, value in enumerate(dimensions or []) if index not in used]
    return f"No sketch statement uses {', '.join(spare[:4])}{' and more' if len(spare) > 4 else ''} of the dimensions list" if spare else ''


def _shown_size(value):
    value = value.get('value', value) if isinstance(value, dict) else value
    return f'{value * 1000:g} mm' if isinstance(value, (int, float)) else str(value)


def parse(entities, dimensions=None, angles=None):
    """The statements as {points, fixed, edges, constraints, fillets}. Point references are resolved through `coincident`. The
    dimensions and angles, when given, only place the points a shorthand (rectangle, slot, polygon) adds near where they will end up."""
    if not isinstance(entities, list) or len(entities) > MAX_STATEMENTS:
        raise SketchError(f'A sketch needs an ordered list of at most {MAX_STATEMENTS} statements')
    points, fixed, edges, constraints, merged = {ORIGIN: [0.0, 0.0]}, {ORIGIN}, {}, [], {}
    rows, pairs, fillets, construction, fixed_curves, equal_ellipses, unplaced = [], [], [], [], [], [], set()
    statements = _statements(entities, dimensions, angles)
    if len(statements) > 4 * MAX_STATEMENTS:
        raise SketchError(f'A sketch needs an ordered list of at most {MAX_STATEMENTS} statements')
    named = {tokens[1] for tokens, _ in statements if len(tokens) > 1 and tokens[0] in ('point', 'line', 'axis', 'arc', 'circle', 'ellipse', 'spline', 'fillet',
                                                                                           'bspline', 'conic', 'chamfer')}
    from mtstudio.kernel import sketch_blocks
    regions, canvases, infinite, arc_where, rigid = [], [], [], {}, []
    earcs = []
    offsets, offset_statements = [], {where for tokens, where in statements if tokens[0] == OFFSET_RECORD}
    if any(_split(text)[:1] == [OFFSET_RECORD] for text in entities):      # written by `offset` for itself, not a statement of the language
        raise SketchError(f'unknown statement {OFFSET_RECORD!r}: write offset NAME D E1 [E2 ...]')
    if any(str(text).split(None, 1)[:1] == [sketch_blocks.RECORD] for text in entities):      # as above, by `insert`
        raise SketchError(f'unknown statement {sketch_blocks.RECORD!r}: write insert NAME BLOCK U V')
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
        elif tokens[0] == 'ellipse' and len(tokens) > 1:      # the ends of its axes that the sketch speaks of (_ellipse_marks puts them in place)
            from mtstudio.kernel.sketch_touch import asked_of
            for end in asked_of(tokens[1], [' '.join(row) for row, _ in statements])[0]:
                if f'{tokens[1]}.{end}' not in points:
                    points[f'{tokens[1]}.{end}'] = [0.0, 0.0]
                    unplaced.add(f'{tokens[1]}.{end}')

    # `coincident P Q` makes P and Q one point. The first name of a group stands for it; a pair that is already one point, or a point
    # joined to itself, changes nothing, so a cycle can never loop.
    def root(name):
        while name in merged:
            name = merged[name]
        return name

    held = fixed | {row[1] for row, _ in statements if row[0] == 'fix' and len(row) == 2}
    for first, second, where in pairs:
        for name in (first, second):
            if name not in points:
                raise no_point(name, where, points)
        a, b = root(first), root(second)
        if a in unplaced:      # the point that has a place of its own gives it
            a, b = b, a
        if a != b:
            if b in held:      # a point that is held keeps its place, whichever is named first: the circle stayed where it was drawn, 1 mm off the origin
                if a in held and math.dist(points[a], points[b]) > 1e-6:
                    raise SketchError(f'{where}: {first} and {second} are both fixed, and they are not at one place. Let one of them go')
                points[a] = list(points[b])
                held.add(a)
            merged[b] = a
    for edge in edges.values():       # the built-in axes start at the origin, whatever point it has been joined to
        edge['points'][0] = root(ORIGIN)

    def point(name, where):
        found = root(name)
        if found not in points:
            raise no_point(name, where, points)
        return found

    def edge_name(name, where):
        if name in edges and not edges[name].get('builtin'):
            raise SketchError(f'{where}: {name} already exists')
        return name

    def straight(name):
        return name in edges and edges[name]['kind'] in STRAIGHT

    def read_in_turn():
        """The statements one by one; the rules each one added are marked with the offset that wrote them, if one did."""
        for tokens, where in rows:
            first = len(constraints)
            yield tokens, where
            if where in offset_statements:
                for row in constraints[first:]:
                    row['offset'] = where

    for tokens, where in read_in_turn():
        kind = tokens[0]
        if kind in ('point', 'coincident'):
            continue
        if kind == OFFSET_RECORD:
            offsets.append({'name': tokens[1], 'value': tokens[2], 'side': float(tokens[3]), 'closed': tokens[4] == 'closed', 'where': where,
                            'edges': [(tokens[i], tokens[i + 1], tokens[i + 2] == '+') for i in range(5, len(tokens), 3)]})
            continue
        if kind == sketch_blocks.RECORD:
            rigid.append(sketch_blocks.group(tokens, point, edges, constraints, where))
            continue
        if kind == EARC_RECORD:
            earcs.append(tokens[1])
            continue
        if earcs and kind in EARC_RULES:      # a rule on one piece of an elliptical arc, or on the arc by its name, is one on its ellipse
            tokens = [tokens[0], *(f'{found[1]}.e' if (found := _EARC_PIECE.fullmatch(word)) and found[1] in earcs else word for word in tokens[1:])]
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
            _ellipse_marks(edges[tokens[1]], [' '.join(row) for row, _ in statements], points, edges, constraints, dimensions, angles, root, merged)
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
            touch = ''      # tangent E F inside | outside: which way two circles or arcs touch, when the drawing does not say it (SK-071)
            if len(tokens) == 4 and tokens[3] in ('inside', 'outside') and tokens[3] not in points and all(name in edges and edges[name]['kind'] in ROUND for name in tokens[1:3]):
                touch, tokens = tokens[3], tokens[:3]
            names = tokens[1:3] if len(tokens) == 4 else tokens[1:]
            if len(names) != 2 or any(name not in edges or edges[name]['kind'] not in STRAIGHT + ROUND + BENT for name in names) or names[0] == names[1]:
                raise SketchError(f'{where}: write tangent E F (or tangent E F P, touching at point P) with a line and a curve, or two curves')
            if all(straight(name) for name in names):
                raise SketchError(f'{where}: two lines cannot be tangent; use parallel, or coincident ends')
            shared = [point(tokens[3], where)] if len(tokens) == 4 else \
                [name for name in edges[names[0]].get('points', []) if name in edges[names[1]].get('points', [])]
            # edges that share an end touch there: held as "the radius there is square to the line" (or the centres and the end in a row),
            # which, unlike the distance from the centre, is not flat where it is met
            if any(edges[name]['kind'] in BENT for name in names):
                constraints += _curve_rule('touch', names, tokens[3:], where, point, edges, points, ' '.join(tokens))
                continue
            constraints.append({'kind': 'tangent', 'edges': names, 'at': shared[0] if shared else None, 'text': ' '.join([*tokens, touch] if touch else tokens), **({'touch': touch} if touch else {})})
        elif kind in P3_STATEMENTS:
            made = _p3_statement(tokens, where, point, edges, edge_name, constraints, fillets, construction, regions, canvases, infinite, points)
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
                    from mtstudio.kernel.sketch_touch import handle_length
                    edge['pulls'] = {vertices.index(at): handle_length(_value(weight, dimensions, where), where) if isinstance(weight, str) else weight for at, weight in pulls.items()}
            edges[edge_name(tokens[1], where)] = edge
        elif kind in ('horizontal', 'vertical'):
            if len(tokens) == 2 and tokens[1] in edges and edges[tokens[1]]['kind'] in ('line', 'axis'):
                a, b = edges[tokens[1]]['points']
            elif len(tokens) == 3:
                a, b = point(tokens[1], where), point(tokens[2], where)
            else:
                raise SketchError(f'{where}: write {kind} LINE or {kind} P Q')
            constraints.append({'kind': kind, 'a': a, 'b': b, 'text': ' '.join(tokens)})
        elif kind == 'perpendicular' and len(tokens) in (3, 4) and sum(straight(name) for name in tokens[1:3]) == 1 and any(name in edges and edges[name]['kind'] in ROUND + BENT for name in tokens[1:3]):
            # square to a curve (SK-063): through the centre of a circle or an arc; to the way another curve runs where the line meets it
            names = sorted(tokens[1:3], key=straight)
            if edges[names[0]]['kind'] in ROUND:
                constraints.append({'kind': 'online', 'a': edges[names[0]]['center'], 'line': list(edges[names[1]]['points']), 'text': ' '.join(tokens)})
            else:
                constraints += _curve_rule('normal', names, tokens[3:], where, point, edges, points, ' '.join(tokens))
        elif kind in ('parallel', 'perpendicular'):
            if len(tokens) != 3 or any(name not in edges or edges[name]['kind'] not in ('line', 'axis') for name in tokens[1:]):
                oval = next((name for name in tokens[1:3] if name in edges and edges[name]['kind'] == 'ellipse'), None)
                raise SketchError(f'{where}: write {kind} L M, where both are lines' + (f'. The axes of ellipse {oval} are the lines {oval}.major and {oval}.minor' if oval else ''))
            if tokens[1] == tokens[2]:
                raise SketchError(f'{where}: name two different lines')
            constraints.append({'kind': kind, 'lines': [list(edges[name]['points']) for name in tokens[1:]], 'text': ' '.join(tokens)})
        elif kind == 'equal':
            if len(tokens) < 3 or any(name not in edges for name in tokens[1:]) or len(set(tokens[1:])) != len(tokens) - 1:
                raise SketchError(f'{where}: write equal E F [G ...] with two or more different edges')
            if all(edges[name]['kind'] == 'ellipse' for name in tokens[1:]):      # the same two half-axes (SK-062); they are values, so settled once all are read
                equal_ellipses.append((tokens[1:], where))
                continue
            # not `straight`: that name is the helper above, and rebinding it here broke every `tangent` after an `equal` ("'set' object is not callable")
            straight_kinds, round_ = {'line', 'axis'}, {'arc', 'circle'}
            if not ({edges[name]['kind'] for name in tokens[1:]} <= straight_kinds or {edges[name]['kind'] for name in tokens[1:]} <= round_):
                raise SketchError(f'{where}: equal takes lines only, circles/arcs only, or ellipses only')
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
        elif kind == 'online' and len(tokens) == 3 and tokens[2] in edges and edges[tokens[2]]['kind'] in ('arc', 'circle', 'ellipse'):
            constraints.append({'kind': 'oncurve', 'a': point(tokens[1], where), 'edge': tokens[2], 'text': ' '.join(tokens)})
        elif kind == 'midpoint' and len(tokens) == 4:
            a, b = point(tokens[2], where), point(tokens[3], where)
            if a == b:
                raise SketchError(f'{where}: name two different points')
            constraints.append({'kind': 'midpoint', 'a': point(tokens[1], where), 'line': [a, b], 'text': ' '.join(tokens)})
        elif kind == 'midpoint' and len(tokens) == 3 and tokens[2] in edges and edges[tokens[2]]['kind'] == 'arc':
            constraints.append({'kind': 'arcmid', 'a': point(tokens[1], where), 'edge': tokens[2], 'text': ' '.join(tokens)})
        elif kind == 'midpoint' and len(tokens) == 3 and tokens[2] in edges and edges[tokens[2]]['kind'] in CURVE_KINDS:      # half the length along it (SK-062)
            constraints.append({'kind': 'curvemid', 'a': point(tokens[1], where), 'edge': tokens[2], 'text': ' '.join(tokens)})
        elif kind in ('midpoint', 'online'):
            if len(tokens) != 3 or tokens[2] not in edges or edges[tokens[2]]['kind'] not in ('line', 'axis'):
                if kind == 'midpoint':
                    raise SketchError(f'{where}: write midpoint P L (a line), midpoint P A B (two points) or midpoint P K (an arc or a spline)')
                raise SketchError(f'{where}: write {kind} P L, where L is a line' + (' (or a curve)' if kind == 'online' else ''))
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
                if len(tokens) < 2 or tokens[1] not in ('distance', 'gap'):
                    raise SketchError(f'{where}: only dim distance and dim gap take a condition (min or max to the side of a circle or arc)')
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
                # `back`: the angle is to the line's other way, from its second point to its first; `ahead`: it is to the way the line runs
                said = tokens[-1] if len(tokens) > 4 and tokens[-1] in ('back', 'ahead') and not driven else ''
                tokens = tokens[:-1] if said else tokens
                if len(tokens) not in (4, 5):
                    raise SketchError(f'{where}: write dim angle L M D or dim angle L D')
                names = tokens[2:-1]
                if any(name not in edges or edges[name]['kind'] not in ('line', 'axis') for name in names) or len(set(names)) != len(names):
                    raise SketchError(f'{where}: an angle is between two different lines, or one line and the first axis')
                if tokens[-1].startswith('#'):
                    raise SketchError(f'{where}: an angle is degrees as a plain number, or @i from the angles list; #i is for lengths')
                constraints.append({'kind': 'angle', 'lines': [list(edges[name]['points']) for name in names], 'value': tokens[-1], 'where': where, 'text': ' '.join(tokens) + (f' {said}' if said else '')})
                if said:
                    constraints[-1]['way'] = said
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
                if tokens[1] == 'between':
                    constraints[-1]['lines'] = tokens[2:4]
                if arcs:      # DM-011: to the near or far side of the circle centred on P
                    constraints[-1]['arcs'] = _arc_conditions(arcs, measured[0], None, edges, point, where)
                    constraints[-1]['text'] += ' condition ' + ' '.join(arcs)
            elif tokens[1] in ('arclength', 'arcangle'):
                if len(tokens) != 4 or tokens[2] not in edges or edges[tokens[2]]['kind'] != 'arc':
                    raise SketchError(f'{where}: write dim {tokens[1]} E V, where E is an arc')
                if tokens[1] == 'arcangle' and tokens[3].startswith('#'):
                    raise SketchError(f'{where}: an angle is degrees as a plain number, or @i from the angles list; #i is for lengths')
                constraints.append({'kind': tokens[1], 'edge': tokens[2], 'value': tokens[3], 'where': where, 'text': ' '.join(tokens)})
            elif tokens[1] == 'pathlength':      # audit SK-057 (round 3): the length of a path of edges
                names = tokens[2:-1]
                if len(names) < 1 or any(name not in edges or edges[name]['kind'] not in (*STRAIGHT, *ROUND, *BENT) for name in names) or len(set(names)) != len(names):
                    raise SketchError(f'{where}: write dim pathlength E F ... V, where E, F ... are different lines, arcs, circles or splines')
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
                    edges[tokens[2]][tokens[1]] = tokens[3]
                    edges[tokens[2]].setdefault('sized', {})[tokens[1]] = tokens[3]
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
            from mtstudio.kernel.ops.sketch import REFERENCE_WORDS
            if kind in REFERENCE_WORDS and len(tokens) > 1:      # a linking statement and no list to read it from
                from mtstudio.kernel.sketch_datums import LISTS
                listed = LISTS.get(kind, 'references')
                raise SketchError(f'{where}: {tokens[1]} follows an entry of {listed}, and the sketch has no {listed}: write {listed} = [...];')
            raise SketchError(f'{where}: unknown statement {kind!r}')
    for name, where in fixed_curves:
        edge = edges.get(name)
        if not edge or edge.get('builtin'):
            raise SketchError(f'{where}: choose a sketch curve to fix')
        fixed.update(edge.get('points', []))
        if 'center' in edge:
            fixed.add(edge['center'])
        # a pattern's copy of a circle keeps the original's size, unless a rule of the sketch gives the copy a size of its own
        own_size = '("pattern ' in where and any(row['kind'] in ('radius', 'equal', 'equallength', 'radiusgap', 'pathlength', 'tangent', 'distance') and 'offset' not in row
                                                 and name in [row.get('edge'), *(row.get('edges') or []), *(arc for _, arc in row.get('arcs') or [])] for row in constraints)
        if edge['kind'] == 'circle' and not own_size:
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
    _same_ellipses(equal_ellipses, edges, dimensions)
    _ends_on_curves(constraints, edges)
    _same_images(edges)
    _hold_offset_sides(points, edges, constraints, offsets)
    _fixed_arcs(points, {root(name) for name in fixed}, edges, constraints, arc_where)
    fillets = [_fillet_row(row, edges, point, fillets) for row in fillets]
    _place_fillets(points, edges, constraints, fillets, dimensions)
    return {'points': {name: list(value) for name, value in points.items() if name not in merged}, 'fixed': {root(name) for name in fixed}, 'edges': edges,
            'constraints': constraints, 'fillets': fillets, 'offsets': offsets, 'earcs': earcs, 'statements': statements, 'regions': regions, 'canvases': canvases, 'aliases': {name: root(name) for name in merged},
            **({'rigid': rigid} if rigid else {})}


def _hold_offset_sides(points, edges, constraints, offsets):
    """An offset copy stays on the side of its original it was asked for. Its rules measured how far apart the two are and not which way, so a
    copy could settle on the other side (audit SK-037). `side` is the sign of the copy's radius less the original's, or of the original's
    distance to the left of the line it is measured from."""
    for offset in offsets:
        sides = {}
        for source, copy, ahead in offset['edges']:
            edge = edges[source]
            if edge['kind'] in STRAIGHT:
                sides[source, copy] = offset['side'] if ahead else -offset['side']
            elif edge['kind'] == 'circle':
                sides[source, copy] = offset['side']
            else:      # run counter-clockwise round its centre, its left is inward (the copy turns the way the original is taken to turn)
                ccw_run = not edges[copy]['cw']
                sides[source, copy] = -offset['side'] if ccw_run else offset['side']
        for row in constraints:
            if row.get('offset') != offset['where']:
                continue
            if row['kind'] == 'radiusgap' and tuple(row['edges']) in sides:
                row['side'] = sides[tuple(row['edges'])]
            elif row['kind'] == 'linegap' and row.get('lines') and tuple(row['lines']) in sides:
                row['side'] = sides[tuple(row['lines'])]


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
    if not (kinds <= {'line', 'axis'} or kinds <= {'arc'} or kinds <= {'circle'} or len(kinds) == 1 and kinds <= set(CURVE_KINDS)):
        raise SketchError(f'{where}: symmetric E F L takes two lines, two arcs, two circles or two splines')
    if kinds <= set(CURVE_KINDS) and len(first['points']) != len(second['points']):
        raise SketchError(f'{where}: {tokens[1]} has {len(first["points"])} points and {tokens[2]} has {len(second["points"])}: mirror images have the same number')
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
    if first['kind'] in CURVE_KINDS:      # point by point, in the order that lies nearest as drawn (SK-042)
        ring = bool(first.get('closed'))
        mine, its = [list(edge['points'][:-1] if edge.get('closed') else edge['points']) for edge in (first, second)]
        if ring != bool(second.get('closed')):
            raise SketchError(f'{where}: {tokens[1]} and {tokens[2]}: one is closed and the other is not')
        away = lambda row: sum(math.dist(image(points[p]), points[q]) for p, q in zip(mine, row))
        its_way = min((its, its[::-1]), key=away)
        pairs += list(zip(mine, its_way))
        from mtstudio.kernel.sketch_touch import mirror as mirrored
        why = mirrored(second, first, mirror['points'], its_way is not its)
        if why:
            raise SketchError(f'{where}: {why}')
        second.setdefault('images', []).append((first, dict(zip(mine, its_way)), its_way is not its, where))
    elif first['kind'] != 'circle':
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


BENT = ('spline', 'bspline', 'conic', 'ellipse')      # the curves a circle's rules do not fit: sketch_touch.py holds theirs


def _curve_rule(rule, names, at, where, point, edges, points, text):
    """The rows of `tangent` or `perpendicular` with a curve among the two (sketch_touch.py). At a shared end a spline through points follows the
    other edge and nothing is left to solve."""
    from mtstudio.kernel import sketch_touch
    if edges[names[0]].get('builtin') or edges[names[1]].get('builtin'):
        at = at[:1]
    on = lambda edge: list(edge.get('points') or []) if edge['kind'] in (*STRAIGHT, 'arc', 'spline') else [edge['points'][0], edge['points'][-1]] if edge.get('points') else []
    shared = [point(at[0], where)] if at else [name for name in on(edges[names[0]]) if name in on(edges[names[1]])]
    if rule == 'touch' and shared:
        for mine, other in ((names[1], names[0]), (names[0], names[1])):
            if sketch_touch.follow(edges[mine], edges[other], shared[0], points):
                return []
    return [{'kind': rule, 'edges': list(names), 'at': shared[0] if shared else None, 'text': text, 'where': where}]


def _ends_on_curves(constraints, edges):
    """A line or a curve tangent or square to another whose end is held on it (`online`) meets it there: the direction is taken at that end."""
    on = {(row['a'], row['edge']) for row in constraints if row['kind'] == 'oncurve'}
    for row in constraints:
        if row['kind'] in ('touch', 'normal') and not row['at']:
            first, second = row['edges']
            row['at'] = next((end for mine, other in ((first, second), (second, first)) for end in (edges[mine].get('points') or []) if (end, other) in on), None)


def _same_images(edges):
    """Two control-point splines or conics held symmetric by their points are mirror images only when their other numbers agree too."""
    for edge in edges.values():
        for other, pairs, reverse, where in edge.get('images', []):
            weights = {pairs[p]: w for p, w in (other.get('weights') or {}).items() if p in pairs and w != 1}
            knots = [round(k, 9) for k in other.get('knots') or []]
            knots = sorted(round(1 - k, 9) for k in knots) if reverse else knots
            for what, mine, its in (('degree', edge.get('degree'), other.get('degree')), ('rho', edge.get('rho_value'), other.get('rho_value')),
                                    ('weights', {p: w for p, w in (edge.get('weights') or {}).items() if w != 1}, weights), ('knots', [round(k, 9) for k in edge.get('knots') or []], knots)):
                if mine != its:
                    raise SketchError(f'{where}: {edge["name"]} and {other["name"]} differ in their {what}, so they cannot be mirror images. Make those the same first')


def _ellipse_marks(edge, entities, points, edges, constraints, dimensions, angles, root, merged):
    """The four ends of an ellipse's axes, E.right, E.top, E.left, E.bottom, and the axes themselves, E.major and E.minor, as points and
    construction lines of the sketch: those that a statement speaks of (SK-061, SK-064)."""
    from mtstudio.kernel import sketch_touch
    name = edge['name']
    ends, axes = sketch_touch.asked_of(name, entities)
    if not ends:
        return
    shape = (_value(edge['major'], dimensions, edge['where']), _value(edge['minor'], dimensions, edge['where']), _angle_value(edge['angle'], angles or [], edge['where']))
    for end in ends:
        at = root(f'{name}.{end}')
        if at == f"{name}.{end}" and not any(root(other) == at for other in merged):      # made one with a point of the sketch (coincident), that point starts where it is drawn
            points[at] = list(sketch_touch.quadrant({'shape': shape}, end, points[edge['center']]))
        constraints.append({'kind': 'quadrant', 'a': at, 'edge': name, 'quadrant': end, 'text': f'ellipse {name} ({end})'})
    for axis in axes:
        edges[f'{name}.{axis}'] = {'kind': 'line', 'name': f'{name}.{axis}', 'points': [root(f'{name}.{end}') for end in sketch_touch.AXES[axis]], 'construction': True}


def _same_ellipses(groups, edges, dimensions):
    """`equal` on ellipses: each takes the half-axes of the first that has a dimension of its own, else of the first named."""
    for names, where in groups:
        for axis in ('major', 'minor'):
            sized = [name for name in names if axis in edges[name].get('sized', {})]
            lead = (sized or names)[0]
            for name in sized[1:]:
                if abs(_value(edges[name][axis], dimensions or [], where) - _value(edges[lead][axis], dimensions or [], where)) > TOLERANCE:
                    raise SketchError(f'{where}: {lead} and {name} each have a dimension of their own for the {axis} half-axis, and the two differ. Remove one')
            for name in names:
                edges[name][axis] = edges[lead][axis]


P3_RULES = ('concentric', 'collinear', 'bisect', 'radiusgap', 'along', 'smooth', 'curvature', 'flow', 'equallength', 'touch', 'normal', 'quadrant', 'curvemid')
P3_STATEMENTS = ('bspline', 'conic', 'text', 'infinite', 'oneway', 'weight', 'region', 'canvas', 'concentric', 'collinear', 'bisect', 'along', 'smooth', 'curvature', 'flow', 'chamfer', 'equallength')


def _p3_statement(tokens, where, point, edges, edge_name, constraints, fillets, construction, regions, canvases, infinite, points):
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
        usage = (f'{where}: write text NAME P H "words" [font "Name"] [angle D] [bold] [italic] [align left|centre|right|both] '
                 '[valign baseline|bottom|middle|top] [spacing F] [linespacing F] [path E [reverse] [at V]]')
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
            elif word == 'at' and 'path' in layout and i + 1 < len(options):      # how far along the path it starts
                layout['start'], i = options[i + 1], i + 2
            else:
                raise SketchError(usage)
        anchor, words = point(tokens[2], where), more.unquote(tokens[4])
        made = {}
        from mtstudio.kernel.sketch_strokes import is_strokes
        if not layout and not is_strokes(font):      # as before: the whole string in one go
            for index, contour in enumerate(more.text_contours(words, 1.0, font, bold, italic), 1):
                name = edge_name(f'{tokens[1]}.g{index}', where)
                made[name] = {'kind': 'outline', 'name': name, 'points': [anchor], 'closed': True, 'contour': contour, 'height': tokens[3], 'turn': turn,
                              'where': where, 'text': tokens[1]}
            return made
        path, reverse, start = layout.pop('path', None), layout.pop('reverse', False), layout.pop('start', '0')
        along_align = layout.get('align', 'left')
        if path:
            layout['align'] = 'left'
        elif along_align == 'both':
            raise SketchError(f'{where}: align both spreads the letters over a curve: write path E too')
        for index, glyph in enumerate(more.text_glyphs(words, font, bold, italic, **layout), 1):
            name = edge_name(f'{tokens[1]}.g{index}', where)
            made[name] = {'kind': 'outline', 'name': name, 'points': [anchor], 'closed': True, 'contour': glyph['contour'], 'height': tokens[3], 'turn': turn,
                          'where': where, 'text': tokens[1], 'shift': list(glyph['shift'])}
            if glyph['contour'].get('open'):      # a stroke of the single-line font: an open line, never a side of the profile
                made[name].update(closed=False, stroke=True)
            if path:      # each letter stands on the path at its middle, turned with it: placed after the solve
                made[name].update(path=path, reverse=reverse, along=glyph['shift'][0] + glyph['width'] / 2, along_align=along_align, start=start,
                                  letter=glyph['letter'], letters=glyph['letters'], width=glyph['line'], round=glyph['round'])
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
            if len(tokens) < 3:
                raise SketchError(f'{where}: write region U V [left E ...] [right F ...]: the closed region of crossing curves around that point is the profile')
            side, around = '', set()
            for word in tokens[3:]:
                if word in ('left', 'right'):
                    side = word
                else:
                    around.add((word, side))
            regions.append({'at': (_number(tokens[1], where), _number(tokens[2], where)), 'around': frozenset(around), 'where': where})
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
        if len(tokens) < 3 or any(n not in edges or edges[n]['kind'] not in STRAIGHT + ROUND + BENT for n in tokens[1:]) or len(set(tokens[1:])) != len(tokens) - 1:
            raise SketchError(f'{where}: write equallength E F [G ...] with two or more different lines or curves')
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
    elif kind in ('smooth', 'curvature', 'flow'):
        names = tokens[1:]
        if len(names) != 2 or any(n not in edges for n in names) or names[0] == names[1]:
            raise SketchError(f'{where}: write {kind} E F: two curves that share an end')
        ends = lambda e: [e['points'][0], e['points'][-1]] if 'points' in e else []
        shared = [n for n in ends(edges[names[0]]) if n in ends(edges[names[1]])]
        if len(shared) != 1:
            raise SketchError(f'{where}: {names[0]} and {names[1]} must share exactly one end')
        for n in names:
            if edges[n]['kind'] not in ('line', 'arc', 'spline', 'bspline', 'conic'):
                raise SketchError(f'{where}: {kind} joins lines, arcs, splines and conics ({n} is a {edges[n]["kind"]})')
        from mtstudio.kernel.sketch_touch import follow
        # a spline through points takes the direction of the other at the joint, its curvature, and how fast that changes
        # (a direction the spline has a handle for is held by an equation, and so is everything where no spline can follow)
        taken = next(filter(None, (follow(edges[a], edges[b], shared[0], points, {'smooth': 1, 'curvature': 2, 'flow': 3}[kind]) for a, b in (names[::-1], names))), '')
        if taken != 'all':
            constraints.append({'kind': 'smooth' if taken else kind, 'edges': list(names), 'at': shared[0], 'text': text})
    return None


def _fillet_row(row, edges, point, everything):
    """A fillet statement checked against the edges: the two edges and the corner point they share."""
    where, refs = row['where'], row['refs']
    usable = lambda edge: edge['kind'] in ('line', 'arc') and not edge.get('fillet') and not edge.get('chamfer') and not edge.get('builtin')
    if len(refs) == 1:
        corner = point(refs[0], where)
        found = [edge['name'] for edge in edges.values() if usable(edge) and corner in edge['points']]
        drawn = [name for name in found if not edges[name].get('construction')]
        found = drawn or found      # construction lines at the corner are passed over, unless the corner is made of nothing else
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
    if all(edges[name].get('construction') for name in found):      # the corner of a construction outline is construction too (audit SK-036)
        edges[row['name']]['construction'] = True
    return row


def _place_fillets(points, edges, constraints, fillets, dimensions):
    """Each fillet becomes ordinary geometry the solver works on with the rest: the two edges end at NAME.t1 and NAME.t2, the arc NAME
    about NAME.c joins them, held tangent to both with its radius, and the corner point stays on both edges' carriers (a "virtual sharp"),
    so every dimension to the corner still holds and the fillet's own points can be dimensioned. The starting places are the fillet worked
    out on the sketch as drawn."""
    whole = {name: list(edge['points']) for name, edge in edges.items() if edge['kind'] == 'line'}      # each line from corner to corner, before it is cut back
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
                far = _other_end(edge, label, where)
                constraints.append({'kind': 'online', 'a': corner, 'line': [label, far], 'text': f'{text} (corner {corner} on {edge["name"]})'})
            else:
                constraints.append({'kind': 'oncurve', 'a': corner, 'edge': edge['name'], 'text': f'{text} (corner {corner} on {edge["name"]})'})
        constraints.append({'kind': 'radius', 'edge': name, 'value': fillet['value'], 'where': where, 'text': f'{text} (radius {fillet["value"]})'})
    _hold_to_corners(edges, constraints, fillets, whole)


def _other_end(edge, label, where):
    far = next((name for name in edge['points'] if name != label), None)
    if far is None:      # its two new ends were made one point
        raise SketchError(f'{where}: the two ends of {edge["name"]} are the same point')
    return far


def _hold_to_corners(edges, constraints, fillets, whole):
    """A line cut back at both ends is held by its two corners, not by what is left of it: where two fillets use it all up nothing is left
    (two R10 on a 20 mm side, audit DM-050), and a line of no length has no direction to be tangent to or to keep a corner on."""
    made = {name for fillet in fillets for name in fillet['made']}
    both = {name for name, ends in whole.items() if name in edges and all(end in made for end in edges[name]['points'])}
    texts = {f"{'chamfer' if fillet.get('chamfer') else 'fillet'} {fillet['name']} (" for fillet in fillets}
    for row in constraints:
        if not any(row.get('text', '').startswith(text) for text in texts):
            continue
        if row['kind'] == 'tangent':
            line = next((name for name in row['edges'] if name in both), None)
            if line:
                row['line'] = whole[line]
        elif row['kind'] == 'online':
            line = next((name for name in both if set(edges[name]['points']) == set(row['line'])), None)
            if line:
                row.update(a=row['line'][0], line=whole[line])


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
            far = _other_end(edge, label, where)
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


def _wrapped(angle):
    return math.atan2(math.sin(angle), math.cos(angle))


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
        # An angle between lines is held over the full turn, to the way the line runs or to its other way; which one is read off the drawing
        self.any_way = False      # True: either way will do (the last resort of solve)
        self.way_notes = []      # dimensions whose way had to be guessed, in words (the build and the editor say them)
        self.ways = {index: self._angle_way(row, self.values[index]) for index, row in enumerate(sketch['constraints']) if row['kind'] == 'angle' and not row.get('driven')}
        # A tangent touches on the side it was drawn on: a line keeps the centre on its side, two circles touch outside or inside each other.
        self.sides = {index: self._tangent_side(row, self.x) for index, row in enumerate(sketch['constraints']) if row['kind'] == 'tangent' and not row['at']}
        self.skip = frozenset()      # constraints left out of the solve (solve: one that repeats the others to a hair)
        self.sizes = []              # (arc, the unknown that stands for its radius): keep_sizes

    def keep_sizes(self, weights):
        """Where the sketch leaves a choice, its arcs and circles keep their size and points move instead (SK-072: a slot drawn without `equal`
        grew one end from R12 to R91 when its length went from 50 to 400 mm). Each free arc's radius becomes an unknown that is slow to change."""
        for name, edge in self.sketch['edges'].items():
            if edge['kind'] == 'circle':
                weights[self.radius[name]] = SIZE_WEIGHT
            elif edge['kind'] == 'arc' and not edge.get('fillet') and not edge.get('rigid') and any(n in self.index for n in (edge['center'], edge['points'][0])):
                self.sizes.append((name, len(self.x)))
                weights[len(self.x)] = SIZE_WEIGHT
                self.x.append(self._length(edge['center'], edge['points'][0], self.x)[0])
                self.names.append(None)

    def _joint_gap(self, row, x):
        """Two edges that touch at their shared end: the line along the radius there is zero (line and arc), or the two centres and the
        end are in a row (two arcs). Metres."""
        first, second = (self.sketch['edges'][name] for name in row['edges'])
        if first['kind'] in ROUND and second['kind'] in STRAIGHT:
            first, second = second, first
        pu, pv, _ = self.coords(row['at'], x)
        if first['kind'] in STRAIGHT:
            along = row.get('line') or first['points']
            (au, av, _), (bu, bv, _) = self.coords(along[0], x), self.coords(along[1], x)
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
        if row.get('touch') == 'outside':
            return 0.0
        if row.get('touch') == 'inside':
            return 1.0 if r1 >= r2 else -1.0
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
        # the corner opens to the side it was drawn on, over the full turn (audit DM-007: near 180 degrees it flipped to its mirror image, and past it was refused)
        return _wrapped(row.setdefault('opens', 1.0 if first[0] * second[1] >= first[1] * second[0] else -1.0) * math.atan2(first[0] * second[1] - first[1] * second[0], first[0] * second[0] + first[1] * second[1]) - target)

    def _arc_middle_gap(self, row, part, x):
        """0: P is as far from one end of the arc as from the other. 1: P is on the arc's circle."""
        edge = self.sketch['edges'][row['edge']]
        pu, pv, _ = self.coords(row['a'], x)
        if part == 0:
            (au, av, _), (bu, bv, _) = (self.coords(name, x) for name in edge['points'])
            return math.hypot(pu - au, pv - av) - math.hypot(pu - bu, pv - bv)
        cu, cv, _ = self.coords(edge['center'], x)
        return math.hypot(pu - cu, pv - cv) - self._radius_of(row['edge'], x)

    def places(self, names, x):
        return {name: self.coords(name, x)[:2] for name in names}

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
        if edge['kind'] in BENT:
            from mtstudio.kernel.sketch_touch import Curve, points_behind
            return Curve(edge, self.places(points_behind(edge), x)).length()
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
        from mtstudio.kernel.sketch_touch import points_behind
        for name in names:
            edge = self.sketch['edges'][name]
            out += points_behind(edge)
            if edge['kind'] == 'circle':
                out.append(('radius', name))
        return out

    def _line_turn(self, lines, x):
        """The angle from the way the first line (or the first axis) runs to the way the last one runs, in (-pi, pi]."""
        def direction(line):
            (a, b) = line
            au, av, _ = self.coords(a, x); bu, bv, _ = self.coords(b, x)
            return bu - au, bv - av
        first, last = (direction(lines[0]), direction(lines[1])) if len(lines) == 2 else ((1.0, 0.0), direction(lines[0]))
        return math.atan2(first[0] * last[1] - first[1] * last[0], first[0] * last[0] + first[1] * last[1])

    def _angle_way(self, row, target):
        """0 when a `dim angle` is measured to the way its last line runs, pi when to its other way. D and D + 180 name the same line, so which of
        the two holds is read off the drawing, once, and then kept however far the value changes (audit DM-006: the nearer of the two was
        taken at every solve, so a change of more than 90 degrees turned the line the opposite way). `back` or `ahead` in the statement says it outright.
        Without it: the way the line runs, unless the drawing already stands at the other one."""
        if row.get('way'):
            return math.pi if row['way'] == 'back' else 0.0
        off = abs(_wrapped(self._line_turn(row['lines'], self.x) - target))
        if off <= math.pi / 2:
            return 0.0
        ends = [set(line) for line in row['lines']]
        if len(ends) == 2 and len(ends[0] & ends[1]) == 1 and math.pi - off > math.radians(2):
            # the lines meet: the angle that is seen there, between the two as they leave the corner they share
            corner = next(iter(ends[0] & ends[1]))
            return 0.0 if (row['lines'][0][0] == corner) == (row['lines'][1][0] == corner) else math.pi
        if math.pi - off > math.radians(30):
            return 0.0
        if math.pi - off > math.radians(0.5):      # a drawing that stands at it already is read as it stands; here something moves, and not the way the number says
            self.way_notes.append(f'{row["text"]} is {math.degrees(self._line_turn(row["lines"], self.x)) % 360:.4g} degrees as drawn, so it was measured to the other way of its last line. '
                                  'Write back after the number to keep it so, or ahead to measure it to the way the line is drawn')
        return math.pi

    def _way_gap(self, index, row, x):
        """How far a `dim angle` is from its value, over the full turn (either way round when `any_way`)."""
        if self.any_way or index not in self.ways:
            return self._angle_gap(row['lines'], self.values[index], x)
        return _wrapped(self._line_turn(row['lines'], x) - self.values[index] - self.ways[index])

    def _angle_gap(self, lines, target, x):
        """The angle from the first line (or the first axis) to the last, less the wanted one, wrapped into (-pi/2, pi/2]: lines have no direction."""
        difference = self._line_turn(lines, x) - target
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
        from mtstudio.kernel.sketch_touch import points_behind, rim_gap
        spots = self.places(points_behind(edge), x)
        if edge['kind'] == 'ellipse':
            return rim_gap(edge, spots, (pu, pv))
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
        across = ((bu - au) * (pv - av) - (bv - av) * (pu - au)) / length
        return (across * row['side'] if row.get('side') else abs(across)) + sum(sign * self._radius_of(name, x) for sign, name in row.get('arcs') or []) - target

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
        if kind in ('touch', 'normal', 'quadrant', 'curvemid'):
            from mtstudio.kernel.sketch_touch import rows as curve_rows
            return curve_rows(self, row)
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
                more = self._radius_of(row['edges'][1], y) - self._radius_of(row['edges'][0], y)
                return (more * row['side'] if row.get('side') else abs(more)) - value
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
        if kind in ('smooth', 'curvature', 'flow'):
            from mtstudio.kernel.sketch_touch import end_frame
            first, second = (edges[n] for n in row['edges'])
            names = self._edge_unknowns(row['edges'])
            def frames(y):
                spots = {n: list(xy(n, y)) for n in set(names) if isinstance(n, str)}
                return end_frame(first, row['at'], spots), end_frame(second, row['at'], spots)
            def bend(y):
                t1, t2 = (frame[0] for frame in frames(y))
                return t1[0] * t2[1] - t1[1] * t2[0]
            rows = [(bend, names)]
            if kind != 'smooth':
                def matched(y):      # leaving one way, then the other: the curvatures read for travel away from the joint add to nothing
                    k1, k2 = (frame[1] for frame in frames(y))
                    return (k1 + k2) * 1e-3
                rows.append((matched, names))
            if kind == 'flow':      # G3: the curvature goes on changing at the same rate (read away from the joint, the rates are the same)
                def flowing(y):
                    r1, r2 = (frame[2] for frame in frames(y))
                    return (r1 - r2) * 1e-5
                rows.append((flowing, names))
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
            if edge['kind'] == 'arc' and not edge.get('rigid'):
                first, t1 = self._length(edge['center'], edge['points'][0], x)
                second, t2 = self._length(edge['center'], edge['points'][1], x)
                out.append((first - second, t1 + [(i, -d) for i, d in t2], None))
        for name, held in ([] if measure else self.sizes):
            edge = self.sketch['edges'][name]
            length, terms = self._length(edge['center'], edge['points'][0], x)
            out.append((length - x[held], terms + [(held, -1.0)], None))
        if not measure and self.sketch.get('rigid'):      # the copies of a block keep their shape
            from mtstudio.kernel.sketch_blocks import rigid_rows
            out += rigid_rows(self, x)
        for index, row in enumerate(self.sketch['constraints']):
            if index in self.skip or bool(row.get('driven')) != measure or row['kind'] == 'ellipseaxis':      # an ellipse's size is read off it, not solved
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
                gap = lambda y, r=row, i=index: self._way_gap(i, r, y)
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
            elif kind == 'oncurve' and self.sketch['edges'][row['edge']]['kind'] in BENT:
                names = [row['a'], *self._edge_unknowns([row['edge']])]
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
                out.append((gap(x), self._numeric(gap, self._edge_unknowns(row['edges']) + list(row.get('line') or []), x), index))
                continue
            elif kind == 'corner':
                gap = lambda y, r=row, v=value: self._corner_gap(r, v, y)
                out.append((gap(x), self._numeric(gap, [row['at'], *row['ends']], x), index))
                continue
            elif kind == 'linegap':
                names = [*row['measured'], *row['line'], *self._edge_unknowns([name for _, name in row.get('arcs') or []])]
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
                    out.append((gap(x, True) if 'held' in row else gap(x), self._numeric(gap, names, x), index))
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
    used, pivot_of, work = set(), {}, 0
    for col in range(n):
        candidates = having.get(col, ())
        if not candidates:
            continue
        work += len(candidates) * len(rows[next(iter(candidates))])
        if work > sketch_dense.LIMIT and all(isinstance(row, dict) for row in matrix):      # it fills up (SK-132)
            return sketch_dense.solved(matrix, right)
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
    if sum(len(entries) ** 2 for entries in by_unknown.values()) > sketch_dense.LIMIT:      # many lines related to one (SK-132)
        return sketch_dense.step(rows, by_unknown, weights, size)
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


def _freedom(rows, size, moves=None):
    """Row-reduce the Jacobian: which unknowns the constraints do not pin down, and how many degrees of freedom are left. Sparse rows
    {unknown: derivative} (audit SK-052): the reduced form is the same as the dense one's, at the cost of the entries that are there. `moves` (a dict) is filled with how
    each unknown moves when a free one does: {unknown: {free unknown: rate}}."""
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
    pivots, used, work = {}, set(), 0
    for col in range(size):
        candidates = [r for r in having.get(col, ()) if r not in used]
        work += len(having.get(col, ())) * max((len(table[r]) for r in candidates[:1]), default=0)
        if work > sketch_dense.LIMIT:      # it fills up (SK-132)
            return sketch_dense.freedom(rows, size, moves)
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
    if moves is not None:
        moves.update({col: {col: 1.0} for col in free})
        moves.update({col: {c: -value for c, value in table[row].items() if c not in pivots and abs(value) > 1e-9} for col, row in pivots.items() if col in loose})
    return len(free), loose


def _free_ways(system, points, moves):
    """Which way each free point can still go (gap audit SK-091): {name: [u, v] along one direction, or [] any way}."""
    out = {}
    for name in points:
        at = system.index.get(name)
        if at is None:
            continue
        one, two = moves.get(at, {}), moves.get(at + 1, {})
        uu, vv, uv = (sum(a.get(key, 0.0) * b.get(key, 0.0) for key in a) for a, b in ((one, one), (two, two), (one, two)))
        if uu + vv < 1e-16:
            continue
        turn = math.atan2(2 * uv, uu - vv) / 2
        spread = math.hypot(uu - vv, 2 * uv)
        out[name] = [round(math.cos(turn), 9), round(math.sin(turn), 9)] if uu + vv - spread < 1e-9 * (uu + vv + spread) else []
    return out


SIZE_WEIGHT = 1e-4      # how readily an arc or a circle changes size beside a point moving (1)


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


ANGLE_STEP = math.radians(10)


def _solve_angles(system, x, weights):
    """_newton, with the angles between lines taken there in steps when one has far to turn (audit DM-006): solved in one go a line was sent off
    along the tangent of its turn, and from 100 to 10 degrees it stuck. When the way an angle is measured to (_angle_way) cannot be met with the
    other rules, the other way is tried, as it is the same rule."""
    wanted, start = system.values[:], x[:]
    far = {index: system._way_gap(index, system.sketch['constraints'][index], x) for index in system.ways}
    steps = int(max((abs(gap) for gap in far.values()), default=0.0) / ANGLE_STEP)
    if steps > 4:
        for k in range(1, steps + 1):
            system.values = [value + far[index] * (1 - k / (steps + 1)) if index in far else value for index, value in enumerate(wanted)]
            x, _ = _newton(system, x, weights)
        system.values = wanted
    x, rows = _newton(system, x, weights)
    if system.ways and any(abs(row[0]) > TOLERANCE for row in rows):
        system.any_way = True
        x2, rows2 = _newton(system, start, weights)
        if _norm(rows2) < _norm(rows) and all(abs(row[0]) <= TOLERANCE for row in rows2):
            return x2, rows2
        system.any_way = False
    return x, rows


NEAR = 1e-6      # metres: rules that miss by no more than this agree, for any part that is made


def _second_look(system, start, x, rows, weights):
    """When the rules are not all met: (x, rows, offers).
    Sizes that agree to a hair (SK-070): 1.969 inches beside 50.013 mm. The one that repeats the others is left out of the solve, so the rest are met
    exactly, and said to be one too many.
    A circle that outgrows the one it touches from inside (SK-071) now holds that one inside itself: the same touch, the other way about. Where two
    would meet if they touched on the other side, that is offered, not done: {'text': the rule, 'instead': the rule to write}."""
    met = lambda some, limit=TOLERANCE: all(abs(row[0]) <= limit for row in some)
    if met(rows, NEAR):
        spare = frozenset(index for index in _redundant(rows) if index is not None)
        if spare:
            system.skip = spare
            near, short = _newton(system, x, weights)
            system.skip = frozenset()
            full = system.rows(near)
            if met(short) and met(full, NEAR):
                system.way_notes += [f'{system.sketch["constraints"][row[2]]["text"]} is {abs(row[0]) * 1000:.2g} mm off what the other sizes give, and was left out'
                                     for row in full if abs(row[0]) > TOLERANCE and row[2] is not None]
                return near, [(0.0, *row[1:]) if abs(row[0]) > TOLERANCE else row for row in full], []
    constraints, round_ = system.sketch['constraints'], []
    for index in system.sides:
        if constraints[index]['kind'] == 'tangent' and system._tangent_parts(constraints[index], x)[0] == 'round':
            round_.append(index)
    offers = []
    for index in round_[:6]:
        side = system.sides[index]
        for other in ((-side,) if side else ()) + ((0.0,) if side else (1.0, -1.0)):
            system.sides[index] = other
            x2, rows2 = _newton(system, start, weights)
            if met(rows2):
                if side and other:
                    return x2, rows2, []
                names = ' '.join(constraints[index]['edges'])
                offers.append({'text': constraints[index]['text'], 'instead': f'tangent {names} {"inside" if other else "outside"}'})
                break
        system.sides[index] = side
    return x, rows, offers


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
            start = edge.get('start', '0')      # how far along: a length, or round a circle or an arc an angle
            edge['turned'] = start.startswith('@') or start.endswith(('deg', 'rad'))
            edge['from'] = _angle_value(start, angles, edge['where']) if edge['turned'] else _value(start, dimensions, edge['where'])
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
    weights = {}
    if any(abs(row[0]) > TOLERANCE for row in system.rows(system.x)) or drag:
        system.keep_sizes(weights)
    x = system.x[:]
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
    x, rows = _solve_angles(system, x, weights)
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
    offers = []
    if not drag and any(abs(row[0]) > TOLERANCE for row in rows):
        x, rows, offers = _second_look(system, start, x, rows, weights)
    if not drag and any(abs(row[0]) > TOLERANCE for row in rows):
        stepped = _in_steps(system, start, weights)
        if stepped is not None:
            x, rows, offers = *stepped, []
    if not drag and not sketch.get('ways_held') and not any(abs(row[0]) > TOLERANCE for row in rows):
        x, rows = _lines_kept(sketch, system, dimensions, angles, start, x, rows, weights)
    failed = [row[2] for row in rows if abs(row[0]) > TOLERANCE and row[2] is not None]
    worst = max((abs(row[0]) for row in rows), default=0.0)
    points = {name: [system.coords(name, x)[0], system.coords(name, x)[1]] for name in sketch['points']}
    radii = {name: x[index] for name, index in system.radius.items()}
    from mtstudio.kernel.sketch_touch import settle_handles
    settle_handles(sketch['edges'], points)
    if sketch.get('earcs'):
        from mtstudio.kernel.sketch_variants import settle_earcs
        settle_earcs(sketch['earcs'], sketch['edges'], points)
    # Rules that contradict (vertical and horizontal on one free line) are "met" by squeezing the line to a point. That is no solution.
    # (A line that two fillets use up between them is gone on purpose, and so is its offset copy: _finish joins what is on either side.)
    may_vanish = _may_vanish(sketch)
    collapsed = [name for name, edge in sketch['edges'].items() if edge['kind'] == 'line' and name not in may_vanish
                 and math.dist(sketch['points'][edge['points'][0]], sketch['points'][edge['points'][1]]) > 1e-6 and math.dist(points[edge['points'][0]], points[edge['points'][1]]) < 1e-9]
    shown = {name: spot for name, spot in points.items() if not (name.startswith('__') and name[2:] in BUILTIN_AXES)}     # the built-in axes' far ends stay inside
    # each ellipse's half-axes as its values give them (a `dim major` / `dim minor` sets them): the editor keeps its own copy of the
    # sizes for snaps, the properties panel and the statement it writes, and that copy follows these, as a circle's follows `radii`
    ellipses = {edge['name']: [edge['shape'][0], edge['shape'][1]] for edge in sketch['edges'].values() if edge['kind'] == 'ellipse' and 'shape' in edge}
    result = {'points': shown, 'radii': radii, 'ellipses': ellipses, **({'rhos': {f'{name}.k{i}': sketch['edges'][f'{name}.k{i}']['rho_value'] for name in sketch['earcs'] for i in range(1, 5)}} if sketch.get('earcs') else {}), 'solved': worst <= TOLERANCE and not collapsed,
              'failed': [sketch['constraints'][i]['text'] for i in failed] + [f'line {name} collapsed to a point: its rules contradict' for name in collapsed]}
    if sketch.get('rigid'):
        from mtstudio.kernel import sketch_blocks
        result['blocks'] = sketch_blocks.placed(sketch, points)
        if worst > TOLERANCE:
            result['failed'] += sketch_blocks.bent(sketch, points, TOLERANCE)
    if offers and not result['solved']:
        result['offers'] = offers
    if system.way_notes and not drag:
        result['notes'] = list(system.way_notes)
    if analyse:
        moves = {}
        dof, loose = _freedom(rows, len(x), moves)
        result.update(dof=dof, free_ways=_free_ways(system, [name for name in sketch['points'] if not name.startswith('__')], moves) if result['solved'] else {}, loose_points=sorted({system.names[i] for i in loose if system.names[i] in sketch['points']}),
                      loose_edges=sorted({system.names[i] for i in loose if system.names[i] in radii}))
    if analyse or check:
        # the rules an offset wrote for itself are not the user's to remove: a ring of tangent arcs (a curved slot) repeats one of them
        result['redundant'] = [sketch['constraints'][i]['text'] for i in _redundant(rows) if 'offset' not in sketch['constraints'][i]] if result['solved'] else []
    if any(row.get('driven') for row in sketch['constraints']):
        result['measured'] = _measured(sketch, system, x)
    return result


def _turned(sketch, system, start, x, least):
    """{line: degrees} of the sketch's lines whose direction changed by more than `least` degrees."""
    out, made = {}, {name for fillet in sketch.get('fillets', []) for name in fillet['made']}
    for name, edge in sketch['edges'].items():
        if edge['kind'] != 'line' or any(end not in sketch['points'] or end in made for end in edge['points']):      # a line between two fillets has no way of its own
            continue
        (au, av, _), (bu, bv, _) = (system.coords(end, start) for end in edge['points'])
        (cu, cv, _), (du, dv, _) = (system.coords(end, x) for end in edge['points'])
        if min(math.hypot(bu - au, bv - av), math.hypot(du - cu, dv - cv)) < 1e-9:
            continue
        turn = abs(math.degrees(_wrapped(math.atan2(dv - cv, du - cu) - math.atan2(bv - av, bu - au))))
        if turn > least:
            out[name] = turn
    return out


def _lines_kept(sketch, system, dimensions, angles, start, x, rows, weights):
    """A changed size that turns a line nothing holds (audit DM-045: the level top of an obround stood up when R went from 10 to 100 mm): the same sketch with
    those lines held in the way they were drawn, when that meets everything too. When it does not, the turn is told. (x, rows)."""
    short = {row[2] for row in system.rows(start) if row[2] is not None and abs(row[0]) > TOLERANCE}
    if not any(system.values[i] is not None for i in short) or any(sketch['constraints'][i]['kind'] in ('angle', 'corner', 'arcangle', 'doubleangle') for i in short):
        return x, rows      # nothing was changed in size, or an angle was: then lines are meant to turn
    turned = _turned(sketch, system, start, x, 1e-4)
    if not turned:
        return x, rows
    if max(turned.values()) > 10:
        stepped = _in_steps(system, start, weights)      # small steps keep each tangent on the side it was drawn on
        if stepped is not None and max(_turned(sketch, system, start, stepped[0], 0.0).values(), default=0.0) < max(turned.values()):
            x, rows = stepped
            turned = _turned(sketch, system, start, x, 1e-4)

    def held(names):
        """The sketch solved with these lines held in the way they were drawn: (x, rows), or None."""
        ways = []
        for name in names:
            (au, av, _), (bu, bv, _) = (system.coords(end, start) for end in sketch['edges'][name]['points'])
            ways.append({'kind': 'angle', 'lines': [list(sketch['edges'][name]['points'])], 'value': repr(math.degrees(math.atan2(bv - av, bu - au))), 'where': name, 'text': f'way of {name}'})
        try:
            made = solve({**sketch, 'constraints': [*sketch['constraints'], *ways], 'ways_held': True}, dimensions, angles=angles)
        except SketchError:
            return None
        if not made['solved']:
            return None
        there = x[:]
        for point, i in system.index.items():
            if point in made['points']:
                there[i], there[i + 1] = made['points'][point]
        for circle, i in system.radius.items():
            there[i] = made['radii'][circle]
        for arc, i in system.sizes:
            there[i] = system._length(sketch['edges'][arc]['center'], sketch['edges'][arc]['points'][0], there)[0]
        found = _newton(system, there, weights)
        return None if any(abs(row[0]) > TOLERANCE for row in found[1]) else found

    found = held(turned) if turned else None
    if found is not None:
        x, rows = found
    else:
        kept = []
        for name in [name for name in sorted(turned, key=turned.get, reverse=True) if turned[name] > 10][:6]:
            found = held([*kept, name])
            if found is not None and len(_turned(sketch, system, start, found[0], 10.0)) < len(_turned(sketch, system, start, x, 10.0)):
                kept, (x, rows) = [*kept, name], found
    if all(sketch['constraints'][i]['kind'] in ('dx', 'dy', 'radius', 'diameter') for i in short if system.values[i] is not None):
        return x, rows      # the sizes say with their sign where the points go, so the lines go where they were told (RoadBike's mudguard tabs, 2026-12-14)
    for name, turn in _turned(sketch, system, start, x, 45.0).items():
        system.way_notes.append(f'Line {name} turned {turn:.0f} degrees to fit the new size. Add a relation, such as Horizontal, to hold it')
    return x, rows


def _in_steps(system, start, weights, steps=12):
    """A large change of sizes that cannot be met in one go, taken in small ones from the sizes as drawn (audit DM-007 and DM-045: 90 degrees to 270 is
    exactly half a turn, so neither way round was nearer). (x, rows), or None when that does not meet them either."""
    wanted, short = system.values, {row[2]: row[0] for row in system.rows(start) if row[2] is not None}
    sized = [i for i, value in enumerate(wanted) if value is not None and abs(short.get(i, 0.0)) > TOLERANCE]
    if not sized:
        return None
    x = start[:]
    try:
        for step in range(1, steps + 1):
            system.values = [value + short[i] * (1 - step / steps) if i in sized else value for i, value in enumerate(wanted)]
            x, rows = _newton(system, x, weights)
            if any(abs(row[0]) > TOLERANCE for row in rows):
                return None
    except (SketchError, ValueError, ZeroDivisionError, OverflowError):
        return None
    finally:
        system.values = wanted
    return x, rows


def _may_vanish(sketch):
    """The lines that may come down to nothing: cut back at both ends by a fillet or a chamfer, and the offset copies of such lines."""
    made = {name for fillet in sketch.get('fillets', []) for name in fillet['made']}
    names = {name for name, edge in sketch['edges'].items() if edge['kind'] == 'line' and all(end in made for end in edge['points'])}
    return names | {copy for offset in sketch.get('offsets', []) for source, copy, _ in offset['edges'] if source in names}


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
        elif row.get('directed') or (row['kind'] == 'corner' and value < -1e-9):      # past the half turn is the reflex side (DM-007)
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
    `handle Pi D pull W` also says how hard (audit SK-069): W goes into `pulls` {point: W} when a dict is given; a length stays its text (DM-020)."""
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
                weight = rest[1]
            if not isinstance(weight, str) and not (weight > 0 and math.isfinite(weight)):
                raise SketchError(f'spline {tokens[1]}: write pull W after a handle, W a number above 0 (1 is the natural pull) or the length of the handle')
            if pulls is not None:
                pulls[rows[-1][0]] = weight
            rest = rest[2:]
    return body, rows


def _spline_curve(points, closed, handles=None, pulls=None, bends=None):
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
                        pull, speed = pulls.get(i, 1.0) if handles.get(i) is not None else 1.0, plain.DN(stations[i], 1)
                        if isinstance(pull, tuple):      # DM-020: the handle's own length, a third of the way over the run beside it
                            run = (stations[i + 1] - stations[i]) if (pull[2] and i + 1 < len(stations)) or not (i or closed) else (stations[i] - stations[i - 1]) if i else stations[-1] - stations[-2]
                            pull = 3 * pull[1] / (run * (speed.Magnitude() or 1e-15))
                        tangents.SetValue(i + 1, speed.Multiplied(pull))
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
    curve = builder.Curve()
    for end, (bend, rate) in (bends or {}).items():      # its curvature where it runs on from another edge (sketch_touch.bends_of)
        from mtstudio.kernel.sketch_touch import bent_end
        curve = bent_end(curve, end == 0, bend, rate)
    return curve


def _spline_samples(uv, closed, handles=None, pulls=None, bends=None):
    curve = _spline_curve([(p[0], p[1], 0.0) for p in uv], closed, handles, pulls, bends)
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
        from mtstudio.kernel.sketch_touch import bends_of, handles_of
        curve = _spline_curve([(*points[name], 0.0) for name in edge['points']], edge['closed'], handles_of(edge, points), edge.get('pulls'), bends_of(edge, points))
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
        return polygon if edge.get('stroke') else polygon + polygon[:1]
    return _spline_samples([points[name] for name in edge['points']], edge['closed'], edge.get('handles'), edge.get('pulls'), edge.get('bends'))


def _signed_area(polygon):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(polygon, polygon[1:] + polygon[:1])) / 2


def _inside(point, polygon):
    hit = False
    for a, b in zip(polygon, polygon[1:] + polygon[:1]):
        if (a[1] > point[1]) != (b[1] > point[1]) and point[0] < a[0] + (point[1] - a[1]) / (b[1] - a[1]) * (b[0] - a[0]):
            hit = not hit
    return hit


def _count_inside(spots, polygon):
    """How many of the points lie inside: `_inside` for all at once (a text of 60 letters asked it 30,000 times, audit SK-133)."""
    if len(spots) * len(polygon) < 400:
        return sum(_inside(p, polygon) for p in spots)
    import numpy as np
    p, a = np.asarray(spots, float), np.asarray(polygon, float)
    b = np.roll(a, -1, axis=0)
    across = (a[:, 1] > p[:, 1, None]) != (b[:, 1] > p[:, 1, None])
    with np.errstate(divide='ignore', invalid='ignore'):
        left = p[:, 0, None] < a[:, 0] + (p[:, 1, None] - a[:, 1]) / (b[:, 1] - a[:, 1]) * (b[:, 0] - a[:, 0])
    return int(((across & left).sum(axis=1) % 2).sum())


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


def _short_line(sketch, points):
    """The name of a drawn line whose two ends are at the same place, or None."""
    return next((edge['name'] for edge in sketch['edges'].values() if edge['kind'] == 'line' and not edge.get('construction') and not edge.get('stroke')
                 and math.dist(points[edge['points'][0]], points[edge['points'][1]]) < 1e-9), None)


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
    short = _short_line(sketch, points)
    if short:      # it failed in the solid as "command not done" (sketcher audit, 2026-12-24)
        raise SketchError(f'Line {short} has no length: its two ends are at the same place. Delete it, or drag one end away')
    loops = []
    open_edges = []
    strokes = []
    for edge in sketch['edges'].values():
        if edge['kind'] == 'axis' or edge.get('construction'):
            continue
        if edge.get('stroke'):      # single-line text: each stroke is a path of its own
            strokes.append([(edge, False)])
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
            from mtstudio.kernel.sketch_outline import doubled_message, twice
            on_top = _curves_twice([edge for edge in touching if edge['kind'] == 'line'], points, twice)
            if on_top:
                raise SketchError(doubled_message(*on_top[0]))
            raise SketchError(f'The sketch is not a closed profile: point {name} has {len(touching)} edges meeting at it')
    loose = [name for name, touching in ends.items() if len(touching) == 1]
    used, chains = set(), []
    for name in loose:       # each chain from the first of its two loose ends
        if ends[name][0]['name'] not in used:
            chains.append(_walk(ends[name][0], name, ends, used))
    for edge in open_edges:
        if edge['name'] not in used:
            loops.append(_walk(edge, edge['points'][0], ends, used))
    return loops, chains + strokes, loose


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


def _curves_twice(edges, points, twice):
    from mtstudio.kernel.sketch_outline import same_run
    return twice([([edge['name']], edge_samples(edge, points, {})) for edge in edges], same_run)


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
    from mtstudio.kernel.sketch_outline import doubled_message, same_ring, twice
    double = twice([([edge['name'] for edge, _ in row['edges']], row['polygon']) for row in shaped], same_ring) if len(shaped) > 1 else []
    if double:      # neither inside nor beside each other: the solid failed with "probably crosses itself"
        raise SketchError(doubled_message(*double[0]))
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
            inside = _count_inside(loop['dense'], shaped[other]['polygon'])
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
        curve = _spline_curve([(*points[name], 0.0) for name in edge['points']], edge['closed'], edge['handles'], edge.get('pulls'), edge.get('bends'))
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
            if arc['kind'] != 'arc' or arc.get('rigid'):      # a block's arc runs the way it runs in the block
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
    made = {name for fillet in sketch.get('fillets', []) for name in fillet['made']}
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
                length = math.hypot(*d)      # all of the line may go, where another fillet or chamfer takes the rest (its end is then that one's)
                room = 1e-9 if far_name in made else -1e-12
                if not -1e-12 < along <= length * (length + room):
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
    _check_offsets(drawn, points, solved.get('radii', {}), dimensions)
    _drop_used_up(drawn, points)
    _text_on_paths(drawn, points, solved.get('radii', {}))
    return drawn, points


def _drop_used_up(sketch, points):
    """A line two fillets have used up between them is left out, and the edges on either side of it meet at one point (a full round)."""
    for name in _may_vanish(sketch):
        edge = sketch['edges'][name]
        first, last = edge['points']
        if math.dist(points[first], points[last]) > 1e-9:
            continue
        del sketch['edges'][name]
        for other in sketch['edges'].values():
            if 'points' in other:
                other['points'] = [first if end == last else end for end in other['points']]


def _check_offsets(sketch, points, radii, dimensions):
    if sketch.get('offsets'):
        from mtstudio.kernel.sketch_variants import check_offsets
        check_offsets(sketch, points, radii, dimensions)


def _offset_too_far(sketch, dimensions, angles):
    """Why a sketch with offsets could not be solved, when it is an offset that does not fit: the originals are solved without their copies, and
    the distance is checked against them. Raises SketchError, or returns None when every offset fits."""
    if not sketch.get('offsets'):
        return
    copies = {copy for offset in sketch['offsets'] for _, copy, _ in offset['edges']}
    own = {**sketch, 'constraints': [row for row in sketch['constraints'] if 'offset' not in row], 'edges': {name: edge for name, edge in sketch['edges'].items() if name not in copies}}
    needed = {name for row in own['constraints'] for name in [row.get('edge'), *(row.get('edges') or [])] if name}
    if needed & copies or any(source in copies for offset in sketch['offsets'] for source, _, _ in offset['edges']):
        return      # something else is built on the copies: the solver's own words say what is unmet
    solved = solve(own, dimensions, angles=angles or ())
    if solved['solved']:
        _check_offsets(own, {**{name: spot for name, spot in sketch['points'].items() if name.startswith('__')}, **solved['points']}, solved['radii'], dimensions)


def _text_on_paths(sketch, points, radii):
    """Letters of `text ... path E` stand on the solved path: each at its distance along it, turned with it (and by the text's angle)."""
    from mtstudio.kernel.sketch_more import path_frame
    runs, ends, rings = {}, {}, {}
    letters = [edge for edge in sketch['edges'].values() if edge['kind'] == 'outline' and edge.get('path')]
    for edge in letters:
        path = edge['path']
        if path not in runs:
            if path not in sketch['edges'] or sketch['edges'][path]['kind'] == 'outline':
                raise SketchError(f"{edge['where']}: there is no line, arc or curve {path} to run the text along")
            samples = [list(p) for p in edge_samples(sketch['edges'][path], points, radii)]
            runs[path] = samples[::-1] if edge.get('reverse') else samples
            rings[path] = math.dist(samples[0], samples[-1]) < 1e-9
            ends[path] = sum(math.dist(a, b) for a, b in zip(runs[path], runs[path][1:]))
    for text in {edge['text'] for edge in letters}:
        mine = [edge for edge in letters if edge['text'] == text]
        scale = mine[0].get('scale', 1.0)
        width = max(edge['along'] + abs(edge['shift'][0]) for edge in mine) * scale
        exact = _round_path(sketch['edges'][mine[0]['path']], points, radii, mine[0].get('reverse'))
        length = exact[1] if exact else ends[mine[0]['path']]
        path, begin, align, apart = mine[0]['path'], mine[0].get('from', 0.0), mine[0]['along_align'], 0.0
        if mine[0].get('turned'):
            if not exact:
                raise SketchError(f"{mine[0]['where']}: an angle says where along a circle or an arc. Give a length along {path}")
            begin *= exact[2]
        start = begin + {'centre': (length - width) / 2, 'center': (length - width) / 2, 'right': length - width}.get(align, 0.0)
        if align == 'both':      # spread evenly: from its start to the end of the curve, or all the way round
            width, letters = mine[0]['width'] * scale, mine[0]['letters']
            room = length - (0.0 if rings[path] else begin) - width
            if room < -1e-9:
                raise SketchError(f"{mine[0]['where']}: the text is {width * 1000:.4g} mm long and the curve has {(room + width) * 1000:.4g} mm for it: make the letters smaller")
            apart = (length - mine[0]['round'] * scale) / letters if rings[path] else room / max(letters - 1, 1)
        for edge in mine:
            on = start + edge['along'] * scale + edge['letter'] * apart
            on = on % length if rings[path] and length else on
            at, angle = exact[0](on) if exact else path_frame(runs[path], on)
            edge['at'], edge['rotation'] = at, angle + edge.get('rotation', 0.0)


def _round_path(edge, points, radii, reverse):
    """(the place and the way there at a distance along a circle or an arc, exactly; how long it is), or None for any other curve."""
    if edge['kind'] not in ('circle', 'arc'):
        return None
    c = points[edge['center']]
    if edge['kind'] == 'circle':
        r, first, sweep = radii[edge['name']], 0.0, 2 * math.pi
    else:
        a, b = points[edge['points'][0]], points[edge['points'][1]]
        r, (first, sweep) = math.dist(c, a), _arc_angles(c, a, b, edge['cw'])
    if r <= 1e-12:
        return None
    if reverse:
        first, sweep = first + sweep, -sweep
    way = math.copysign(1.0, sweep)

    def frame(distance):
        angle = first + way * distance / r
        return [c[0] + r * math.cos(angle), c[1] + r * math.sin(angle)], angle + way * math.pi / 2
    return frame, abs(sweep) * r, r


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
        if edge['kind'] == 'ellipse':      # the ends of its axes, there because a rule names them (_ellipse_marks)
            used.update(f'{edge["name"]}.{end}' for end in ('right', 'top', 'left', 'bottom'))
    return [name for name in sketch['points'] if name != ORIGIN and not name.startswith('__') and name not in used and name in points]


_COUNT = re.compile(r'(?<!\S)%(\d+)(?![^\s;])')      # `;` ends a statement in a block


def with_counts(entities, counts):
    """The statements with each %i written as the i-th entry of the counts list: a pattern's count that follows an Integer parameter
    (user 2026-12-10), as #i follows a length and @i an angle."""
    counts = list(counts or [])
    if not counts and not any('%' in str(text) for text in entities or []):
        return entities

    def one(match):
        index = int(match.group(1))
        if index >= len(counts):
            raise SketchError(f'%{index} is not in the counts list ({len(counts)} entries)')
        value = float(counts[index])
        if value != int(value) or value < 1:
            raise SketchError(f'%{index} is {counts[index]}: a count is a whole number of at least 1')
        return str(int(value))
    return [_COUNT.sub(one, text) if isinstance(text, str) else text for text in entities]


def _nearly_closed(sketch, points):
    """An equation curve whose two ends almost meet (6.2831 typed for a full turn): how far apart they are (audit SK-023)."""
    out = []
    for tokens, where in sketch['statements']:
        if tokens[0] != 'spline' or '("equation ' not in where or tokens[2] == tokens[-1] or tokens[2] not in points or tokens[-1] not in points:
            continue
        spots = [points[name] for name in tokens[2:] if name in points]
        apart, size = math.dist(spots[0], spots[-1]), max(math.dist(spots[0], spot) for spot in spots)
        if 0 < apart < size * 0.01:
            out.append(f'The ends of {tokens[1]} are {apart * 1000:.3g} mm apart, so it is open. For a full turn end it at {2 * math.pi!r}, or write 0 360 and unit deg')
    return out


def _pattern_notes(entities, dimensions, angles, sketch, solved):
    from mtstudio.kernel import sketch_pattern
    found = sketch_pattern.notes(entities, dimensions, angles, solved['points'], sketch.get('aliases', {}))
    found = [*found, *_nearly_closed(sketch, solved['points'])]
    if found:
        solved['notes'] = [*solved.get('notes', []), *found]


def build(plane, entities, dimensions, angles=(), *, counts=(), allow_construction=False):
    """The Sketch module's outputs (_build), with a note on the profile about dimensions nothing uses."""
    made = _build(plane, entities, dimensions, angles, counts=counts, allow_construction=allow_construction)
    notes = [*made.pop('notes', []), *filter(None, [unused_dimensions(entities, dimensions)])]
    if notes:
        made['profile']['warnings'] = [*made['profile'].get('warnings', []), *notes]
    return made


def named_sizes(entities, measured):
    """{name: {'length' | 'angle': value}} of the driven sizes that have a name (audit DM-041), from what solve() measured in statement order."""
    names = [dimension_note(tokens)[1].get('name') for tokens in map(_split, entities) if tokens and tokens[0] == 'ref']
    out = {}
    for name, row in zip(names, measured):
        if not name:
            continue
        if name in out:
            raise SketchError(f'Two driven sizes are called {name}. Give each its own name')
        out[name] = {'angle' if row['kind'] == 'angle' else 'length': row['value']}
    return out


def _build(plane, entities, dimensions, angles=(), *, counts=(), allow_construction=False):
    """The Sketch module's outputs: profile, path, paths, axis, plane and lines (every drawn line, in the order drawn)."""
    origin, normal = plane['origin'], plane['normal']
    entities = with_counts(entities, counts)
    sketch = parse(entities, dimensions, angles)
    solved = solve(sketch, dimensions, angles=angles or (), analyse=True)
    if not solved['solved']:
        _offset_too_far(sketch, dimensions, angles)
        raise SketchError('The sketch constraints cannot all be met' + _unmet(sketch, solved, dimensions, angles))
    sketch, points = _finish(sketch, solved, dimensions)
    radii = solved['radii']
    _pattern_notes(entities, dimensions, angles, sketch, solved)
    said = {'notes': solved['notes']} if solved.get('notes') else {}
    u, v, n = plane_basis(normal, plane.get('xDirection'))
    to3d = lambda p: _to3d(origin, u, v, p)
    axis_edge = next((edge for edge in sketch['edges'].values() if edge['kind'] == 'axis'), None)
    if axis_edge:
        start, end = to3d(points[axis_edge['points'][0]]), to3d(points[axis_edge['points'][1]])
    else:
        start, end = to3d([0.0, 0.0]), to3d([0.0, 1.0])     # no centre line drawn: the sketch's own second axis
    axis = {'startPoint': {'coordinates': start}, 'endPoint': {'coordinates': end}, 'construction': True}
    plane_out = {'origin': list(origin), 'normal': list(n), 'datum': False, **({'xDirection': list(u)} if plane.get('xDirection') else {})}
    lines = [{'startPoint': {'coordinates': to3d(points[edge['points'][0]])}, 'endPoint': {'coordinates': to3d(points[edge['points'][1]])}}
             for edge in sketch['edges'].values() if edge['kind'] == 'line' and not edge.get('construction')]      # every drawn line: a weldment skeleton's members
    # how far the rules pin the drawing, as the feature tree marks it (SolidWorks: (-) under-defined, (+) over-defined, nothing fully defined)
    plane_out['defined'] = 'over' if solved.get('redundant') else 'under' if solved.get('dof') else 'fully'
    free = _free_points(sketch, points)
    sizes = named_sizes(entities, solved.get('measured') or [])
    if sizes:
        plane_out['sizes'] = sizes
    if free:      # points drawn on their own (hole centres): Sketch points reads them from the plane
        plane_out['sketchPoints'] = [to3d(points[name]) for name in free]
    from mtstudio.kernel.sketch_datums import drawn
    plane_out['drawn'] = drawn(sketch, points, radii, to3d)      # its lines and points by name, for another sketch to link to (SK-080)
    if solved.get('blocks'):      # where each copy of a block stands, for a part put on it (SK-137, kernel/geometry_on_layout.py)
        plane_out['drawn']['copies'] = {name: {'block': row['block'], 'scale': row['scale'], 'origin': to3d([row['u'], row['v']]),
                                               'along': to3d([row['u'] + math.cos(math.radians(row['turn'])), row['v'] + math.sin(math.radians(row['turn']))])} for name, row in solved['blocks'].items()}
    if sketch.get('regions'):       # picked regions of crossing curves (F1): the profile is those faces of the drawing
        profile, outline = _region_profile(sketch, points, radii, to3d, origin, u, v, n)
        if solved.get('redundant'):
            profile['warnings'] = profile.get('warnings', []) + [f'The sketch is over-defined: {text} repeats what the other constraints already fix' for text in solved['redundant'][:4]]
        path = {'backend': 'Open CASCADE', 'status': 'valid', 'valid': True, 'kind': 'sketch path', 'closed': True, 'segment_count': len(profile['loops'][0]),
                'length': sum(math.dist(a, b) for a, b in zip(outline, outline[1:] + outline[:1])), 'points': [{'coordinates': p} for p in outline + outline[:1]]}
        return {'profile': profile, 'path': path, 'paths': [], 'axis': axis, 'plane': plane_out, 'lines': lines, **said}
    empty = {'backend': 'Open CASCADE', 'status': 'valid', 'valid': True, 'kind': 'sketch path', 'length': 0.0, 'segment_count': 0, 'points': []}
    if (sketch.get('canvases') or allow_construction) and _reference_only(sketch):
        nothing = {'points': [], 'closed': False, 'representation': 'reference sketch', 'loops': [], 'normal': list(n), 'samples': []}
        return {'profile': nothing, 'path': empty, 'paths': [], 'axis': axis, 'plane': plane_out, 'lines': lines, **said}
    rings, chains, loose = _pieces(sketch, points)       # a branch point or an arc of no length is an error here
    if not rings and not chains:
        if free and _reference_only(sketch):     # points drawn on their own (hole centres), nothing else
            nothing = {'points': [], 'closed': False, 'representation': 'point sketch', 'loops': [], 'normal': list(n), 'samples': []}
            return {'profile': nothing, 'path': empty, 'paths': [], 'axis': axis, 'plane': plane_out, 'lines': lines, **said}
        raise SketchError('The sketch has no closed profile yet: draw edges that form a loop')
    # each open chain of lines, arcs and splines is a path (to sweep a profile along, place copies on, or run a weldment member along), not a profile
    paths = [_chain_curve(chain, points, radii, to3d) for chain in chains]
    if not rings:
        nothing = {'points': [], 'closed': False, 'representation': 'open sketch', 'loops': [], 'normal': list(n), 'samples': [],
                   'open_paths': len(paths), 'loose_ends': loose}      # what an extrude or a loft is told: no profile here, and why
        return {'profile': nothing, 'path': paths[0], 'paths': paths, 'axis': axis, 'plane': plane_out, 'lines': lines, **said}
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
            'length': sum(math.dist(a, b) for a, b in zip(outline, outline[1:] + outline[:1])), 'points': [{'coordinates': p} for p in outline + outline[:1]],
            **({'segments': exact[0]} if any(segment['kind'] != 'line' for segment in exact[0]) else {})}      # the outer outline, closed
    if paths:       # closed loops and open lines: the loops are the profile, the lines its paths
        profile['warnings'] = profile.get('warnings', []) + ([open_lines_note(loose)] if loose else [])      # single-line text is open on purpose
        profile['open_paths'] = len(paths)
    return {'profile': profile, 'path': path, 'paths': paths, 'axis': axis, 'plane': plane_out, 'lines': lines, **said}


def _chain_curve(chain, points, radii, to3d):
    """An open chain [(edge, reversed)] as a Curve: its samples end to end, its length and how many edges it has."""
    samples = []
    for edge, reverse in chain:
        run = edge_samples(edge, points, radii)
        run = run[::-1] if reverse else run
        samples += run if not samples else run[1:]
    path = [to3d(p) for p in samples]
    exact = []
    if any(edge['kind'] != 'line' for edge, _ in chain):
        for edge, reverse in chain:
            made = _exact_edge(edge, reverse, points, radii, to3d)
            exact += made if isinstance(made, list) else [made]
    return {'backend': 'Open CASCADE', 'status': 'valid', 'valid': True, 'kind': 'sketch path', 'closed': False, 'segment_count': len(chain),
            'length': sum(math.dist(a, b) for a, b in zip(path, path[1:])), 'points': [{'coordinates': p} for p in path],
            **({'segments': exact} if exact else {})}      # the edges themselves: a sweep follows these, not the samples (kernel: path_segments)


def _cut_plane(sketch, points, radii, to3d):
    """The sketch's curves as Open CASCADE edges ([(name, edge)]), the closed faces they cut its plane into, and the plane's normal."""
    from mtstudio.kernel.geometry_kernel import _sketch_edge
    from mtstudio.kernel.sketch_more import closed_faces
    named = []
    origin, du, dv = to3d([0.0, 0.0]), to3d([1.0, 0.0]), to3d([0.0, 1.0])
    u = [b - a for a, b in zip(origin, du)]
    v = [b - a for a, b in zip(origin, dv)]
    normal = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
    for edge in sketch['edges'].values():
        if edge['kind'] == 'axis' or edge.get('construction') or edge.get('stroke'):
            continue
        made = _exact_edge(edge, False, points, radii, to3d)
        for segment in made if isinstance(made, list) else [made]:
            named.append((edge['name'], _sketch_edge(segment, normal)))
    if not named:
        raise SketchError('The sketch has no curves to make regions from')
    return named, closed_faces([edge for _, edge in named], to3d), normal


def _drawn_regions(sketch, points):
    """What lies round each picked region in the sketch as it was drawn, before its sizes were worked out: a file that names no edges still says
    which region was meant, as its points and its picks were saved together. [frozenset of (edge, side)], empty where it cannot be told."""
    from mtstudio.kernel.sketch_more import face_sides, in_face
    nothing = [frozenset() for _ in sketch['regions']]
    if all(region['around'] for region in sketch['regions']) or all(math.dist(sketch['points'][name], points.get(name, sketch['points'][name])) < 1e-7 for name in sketch['points']):
        return nothing
    to3d = lambda p: [p[0], p[1], 0.0]
    try:
        before = {**sketch, 'edges': {name: dict(edge) for name, edge in sketch['edges'].items()}}
        _smooth_arcs(before, sketch['points'])
        radii = {name: edge['radius'] for name, edge in before['edges'].items() if edge['kind'] == 'circle'}
        named, faces, normal = _cut_plane(before, sketch['points'], radii, to3d)
    except Exception:      # noqa: BLE001 - a rough drawing may not hold together before it is solved: then the place alone decides, as it did
        return nothing
    found = (next((face for face in faces if in_face(face, to3d(region['at']))), None) for region in sketch['regions'])
    return [face_sides(face, named, normal) if face is not None else frozenset() for face in found]


def _region_choice(region, around, faces, sides, to3d):
    """The face a `region` picks: the one with the same edges round it on the same sides (audit SK-101: the place alone fell outside, on a line or
    in another region once a size changed); the place chooses between two alike. (index, a note when the match is not certain)."""
    from mtstudio.kernel.sketch_more import in_face
    at = region['at']
    place = f'region {at[0] * 1000:.6g}mm {at[1] * 1000:.6g}mm'
    if not faces:
        raise SketchError(f'{place}: the sketch has no closed region')
    holding = next((i for i, face in enumerate(faces) if in_face(face, to3d(at))), None)

    def nearest(options):
        from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
        from OCP.BRepExtrema import BRepExtrema_DistShapeShape
        from OCP.gp import gp_Pnt
        if holding in options:
            return holding
        spot = BRepBuilderAPI_MakeVertex(gp_Pnt(*to3d(at))).Vertex()
        return min(options, key=lambda i: BRepExtrema_DistShapeShape(spot, faces[i]).Value())
    wanted = region['around'] or around
    if wanted:
        with_sides = all(side for _, side in wanted)
        have = [row if with_sides else frozenset((name, '') for name, _ in row) for row in sides]
        same = [i for i, row in enumerate(have) if row == wanted]
        if len(same) == 1:
            return same[0], ''
        if same:
            index = nearest(same)
            return index, '' if index == holding else f'{place}: {len(same)} regions have the same edges round them, so the one nearest that place was taken. Check the profile'
        if region['around'] or holding is None:      # the region has gained or lost an edge: the one most like it, when one clearly is
            like = [len(row & wanted) / len(row | wanted) for row in have]
            order = sorted(range(len(faces)), key=lambda i: -like[i])
            if like[order[0]] >= 0.5 and (len(order) == 1 or like[order[0]] > like[order[1]] + 1e-9):
                names = ', '.join(sorted({name for name, _ in have[order[0]]}))
                return order[0], f'{place}: the edges round the picked region have changed (now {names}). Check the profile'
            if holding is None:
                raise SketchError(f"{place}: no region has {', '.join(sorted({name for name, _ in wanted}))} round it any more. Pick the region again")
            return holding, f'{place}: the edges round the picked region have changed, so the region at that place was taken. Check the profile'
    if holding is not None:
        return holding, ''
    if len(faces) == 1:      # nothing else can be meant
        return 0, ''
    on_curve = any(in_face(face, to3d((at[0] + du, at[1] + dv))) for face in faces for du, dv in ((1e-6, 0), (-1e-6, 0), (0, 1e-6), (0, -1e-6)))
    raise SketchError(f'{place}: the point is on a curve, not inside a region. Pick the region again' if on_curve else
                      f'{place}: the point is outside every closed region of the sketch. Pick the region again')


def _chosen_regions(sketch, points, radii, to3d):
    """The picked regions: [(face, what lies round it, note)], in the order of the `region` statements."""
    from mtstudio.kernel.sketch_more import face_sides
    named, faces, normal = _cut_plane(sketch, points, radii, to3d)
    around = _drawn_regions(sketch, points)
    need = any(around) or any(region['around'] for region in sketch['regions'])
    sides = [face_sides(face, named, normal) for face in faces] if need else [frozenset()] * len(faces)
    out = []
    for region, drawn in zip(sketch['regions'], around):
        index, note = _region_choice(region, drawn, faces, sides, to3d)
        out.append((faces[index], sides[index] if need else face_sides(faces[index], named, normal), note))
    return out


def _region_statements(sketch, chosen):
    """Each `region` statement as it should be kept: a place inside the region as it is now, and the edges round it."""
    from mtstudio.kernel.sketch_more import face_loops, inner_spot
    out = []
    for region, (face, sides, _) in zip(sketch['regions'], chosen):
        at = inner_spot([polygon for _, polygon in face_loops(face, lambda p: [p[0], p[1]])], region['at'])
        named = [word for side in ('left', 'right') for names in [sorted(name for name, where in sides if where == side)] if names for word in (side, *names)]
        out.append(' '.join(['region', length_text(at[0]), length_text(at[1]), *named]))
    return out


def _region_faces(sketch, points, radii, to3d, chosen=None):
    """The picked regions of the drawing as faces, fused when they touch."""
    faces = []
    for face, _, _ in chosen or _chosen_regions(sketch, points, radii, to3d):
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
    chosen = _chosen_regions(sketch, points, radii, to3d)
    for face in _region_faces(sketch, points, radii, to3d, chosen):
        for index, (segments, polygon) in enumerate(face_loops(face, from3d)):
            if (_signed_area(polygon) > 0) != (index == 0):
                segments, polygon = [reversed_segment(s) for s in segments[::-1]], polygon[::-1]
            exact.append(segments)
            polygons.append(polygon)
    first = polygons[0]
    profile = {'points': [{'coordinates': to3d(p)} for p in _thin(first, 128)], 'closed': True, 'representation': 'sketch', 'loops': exact,
               'normal': list(n), 'samples': [[to3d(p) for p in polygon + polygon[:1]] for polygon in polygons]}
    notes = [note for _, _, note in chosen if note]
    if notes:
        profile['warnings'] = notes
    outer = sum(1 for polygon in polygons if _signed_area(polygon) > 0)
    if outer > 1:
        profile['regions'] = outer
    return profile, [to3d(p) for p in _thin(first, 512)]


def region_polygons(entities, dimensions, angles=()):
    """The picked regions as polygons in the sketch's u, v (for the editor to shade)."""
    sketch = parse(entities, dimensions, angles)
    solved = solve(sketch, dimensions, angles=angles or ())
    drawn, points = _finish(sketch, solved, dimensions)
    return _editor_regions(drawn, points, solved['radii'])[0]


def _editor_regions(drawn, points, radii):
    """(the picked regions as polygons, their statements as they should be kept, what to check)."""
    to3d = lambda p: [p[0], p[1], 0.0]
    from mtstudio.kernel.sketch_more import face_loops
    out, chosen = [], _chosen_regions(drawn, points, radii, to3d)
    for face in _region_faces(drawn, points, radii, to3d, chosen):
        out.append([polygon for _, polygon in face_loops(face, lambda p: [p[0], p[1]])])
    return out, _region_statements(drawn, chosen), [note for _, _, note in chosen if note]


def editor_state(entities, dimensions, drag=None, angles=(), auto=None, quick=False, counts=()):
    """What the sketch editor draws: solved points, a polyline per edge, what is still free, and whether the profile closes.
    auto: AutoConstrain's options (angle and length tolerances, add dimensions too: sketch_more.suggestions).
    quick (audit SK-052, only with a drag): the answer for one step of a drag. It leaves out what only matters once the pointer is let go
    (the check that the closed loops make a good profile, the Inspect findings, the edge parts) and rounds the drawn outlines to a nanometre,
    which on a 500-edge sketch takes the solve from about 36 to about 17 ms and the reply from 384 to about 200 KB. The answer says
    `partial`: the editor keeps the last full answer's other fields and asks for a full one when the drag ends."""
    quick = bool(quick and drag)
    typed, entities = list(entities), with_counts(entities, counts)
    sketch = parse(entities, dimensions, angles)
    if sketch.get('rigid') and drag:      # two copies joined at a point: either name of it can be pulled
        drag = {sketch['aliases'].get(name, name): spot for name, spot in drag.items()}
    solved = solve(sketch, dimensions, drag=drag, analyse=not quick, angles=angles or ())      # what is left free does not change during a drag (SK-132)
    if sketch.get('rigid'):
        solved['points'].update({name: solved['points'][root] for name, root in sketch['aliases'].items() if root in solved['points']})
    message = ''
    if solved['solved'] and not drag:
        _pattern_notes(entities, dimensions, angles, sketch, solved)
    if not solved['solved'] and not drag:       # name the constraint to take out first (not while dragging: that answer is wanted at once)
        culprits = _culprits(sketch, dimensions, angles or (), budget=1.0)
        solved['culprits'] = culprits
        solved['failed'] = [f'{text} (without it the rest can be met)' for text in culprits[:2]] + [text for text in solved['failed'] if text not in culprits[:2]]
    try:
        if not solved['solved'] and not quick:
            _offset_too_far(sketch, dimensions, angles)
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
    path_ok, regions, open_paths, region_rows, rings, outside, shaped = False, [], 0, [], [], [], []
    if quick and not sketch.get('regions'):
        return {**solved, 'samples': {name: [[round(u, 9), round(v, 9)] for u, v in run] for name, run in samples.items()},
                'infinite': infinite, 'partial': True}
    if sketch.get('regions') and not message:
        try:
            regions, region_rows, notes = _editor_regions(drawn, points, solved['radii'])
            closed, message = True, '. '.join(notes)
        except SketchError as error:
            closed, message = False, str(error)
    else:
        try:
            rings, chains, loose = _pieces(drawn, points)
            open_paths = len(chains)
            if rings or not chains:
                shaped = _shaped(rings, points, solved['radii'])
                closed = not message
                if closed and solved['solved'] and not drag:
                    outside = _left_the_outline(sketch, rings, points, shaped)
            else:       # open chains only: it finishes as paths, and says what an extrude of it would say
                path_ok = not message
                closed, message = False, message or open_message(len(chains), loose, 'extrude')
        except SketchError as error:
            closed, message = False, message or str(error)
    construction = sorted(name for name, edge in drawn['edges'].items() if edge.get('construction') and not edge.get('builtin'))
    from mtstudio.kernel.sketch_more import inspect, suggestions
    if sketch.get('canvases') and _reference_only(drawn) and solved['solved']:      # a canvas alone can be finished: a picture on a plane
        path_ok, message = True, ''
    extra = {'infinite': infinite, 'regions': regions, 'region_statements': region_rows if solved['solved'] else [], 'canvases': sketch.get('canvases', []), 'inspect': inspect(drawn, points, samples),
             'suggest': [], 'parts': _parts(drawn), 'written': _written(entities, sketch, typed)}
    if outside:
        extra['outside'] = outside
    if solved.get('blocks'):      # each copy as plain statements, for Explode
        from mtstudio.kernel.sketch_block_tools import exploded_copies
        extra['written'].update(exploded_copies(entities, typed, dimensions, angles, solved['blocks']))
    if solved['solved'] and not drag:
        extra['crosses'] = [row for row in extra['inspect']['crossings'] if _same_outline(row['edges'], rings)] if closed else []
        from mtstudio.kernel.sketch_outline import outline_findings
        alone, extra['twice'] = outline_findings(drawn, points, samples, rings, closed)
        extra['crosses'] += alone if closed else []
        extra['loops'] = [{'edges': [edge['name'] for edge, _ in loop['edges']], 'hole': loop['hole']} for loop in shaped] if closed and not sketch.get('regions') else None if closed else []      # what Finish compares
        if sketch.get('regions') or extra['inspect']['crossings'] or not closed and extra['inspect']['branches']:      # crossing outlines are joined, which may not be what was meant (SK-103)
            extra['areas'] = _areas(drawn, points, solved['radii'])
    if solved['solved'] and not drag:      # rules the drawing nearly keeps already (AutoConstrain), less any that the rest makes redundant
        offered = suggestions(drawn, points, solved['radii'], auto=auto)
        made = {name for fillet in sketch['fillets'] for name in fillet['made']}      # where two fillets meet in a full round, their ends already do
        offered = [text for text in offered if not (text.startswith('coincident ') and set(text.split()[1:]) <= made)]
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


def _left_the_outline(sketch, rings, points, shaped):
    """The edges of each closed shape that was inside another as drawn and is not after this change (audit DM-049): a hole moved off the part by a size."""
    if all(math.dist(spot, points[name]) < 1e-9 for name, spot in sketch['points'].items() if name in points):
        return []
    radii = {name: edge['radius'] for name, edge in sketch['edges'].items() if edge['kind'] == 'circle'}
    try:
        before = _shaped(rings, {**points, **sketch['points']}, radii)
    except (SketchError, KeyError, ValueError, ZeroDivisionError):
        return []      # the drawing before the change was no good outline: nothing to compare with
    names = lambda loop: tuple(sorted(edge['name'] for edge, _ in loop['edges']))
    were = {names(loop) for loop in before if loop['hole']}
    return [list(names(loop)) for loop in shaped if not loop['hole'] and names(loop) in were]


def _same_outline(names, rings):
    """Whether two edges that cross are of one closed outline: it crosses itself, and no solid can be made of it (gap audit SK-096). Two outlines that
    cross are read together."""
    return any(set(names) <= {edge['name'] for edge, _ in ring} for ring in rings)


def _areas(drawn, points, radii):
    """Every closed area the lines cut the plane into (gap audit SK-102): [{'at': a place inside, 'rings': its outlines, 'statement': the number of the
    region statement that uses it, else -1}], the largest first. Empty when there are too many to choose from by eye."""
    from mtstudio.kernel.sketch_more import face_loops, in_face, inner_spot
    if sum(1 for edge in drawn['edges'].values() if edge['kind'] != 'axis' and not edge.get('construction')) > 150:
        return []
    to3d = lambda p: [p[0], p[1], 0.0]
    try:
        _, faces, _ = _cut_plane(drawn, points, radii, to3d)
        spots = [_region_spot(text) for text in _region_statements(drawn, _chosen_regions(drawn, points, radii, to3d))] if drawn.get('regions') else []
        out = []
        for face in faces:
            rings = [polygon for _, polygon in face_loops(face, lambda p: [p[0], p[1]])]
            middle = [sum(p[i] for p in rings[0]) / len(rings[0]) for i in (0, 1)]
            out.append({'at': inner_spot(rings, middle), 'rings': rings, 'statement': next((index for index, spot in enumerate(spots) if in_face(face, to3d(spot))), -1)})
    except (SketchError, ValueError, RuntimeError):      # a help only: the message about the lines stands
        return []
    return sorted(out, key=lambda area: -abs(_ring_area(area['rings'][0])))[:60]


def _region_spot(statement):
    return [_number(token, 'region') for token in statement.split()[1:3]]


def _ring_area(ring):
    return sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(ring, ring[1:] + ring[:1])) / 2


def _reference_only(sketch):
    """Whether the sketch draws nothing of a profile: only construction geometry (and canvases)."""
    return not any(edge['kind'] != 'axis' and not edge.get('construction') for edge in sketch['edges'].values())


def _parts(sketch):
    """Each edge's kind and points, for the editor to pick and snap to edges and points a shorthand wrote out."""
    out, corners = {}, {fillet['name'] for fillet in sketch['fillets']}
    for name, edge in sketch['edges'].items():
        if edge.get('builtin'):
            continue
        row = {'kind': edge['kind'], **({'corner': True} if name in corners else {})}
        if 'points' in edge:
            row['points'] = list(edge['points'])
        if 'center' in edge:
            row['center'] = edge['center']
        if edge.get('cw'):
            row['cw'] = True
        out[name] = row
    return out


def _written(entities, sketch, typed=None):
    """The plain statements each shape written as one statement stands for, by its text: what the editor puts in its place when one of its sides is
    trimmed or deleted on its own (audit SK-031). The sides keep their names (r.s1), so what was sized or related by them still is. `typed`: the
    statements before the counts list was put in them, which is how the editor knows them."""
    rows = {}
    for tokens, where in sketch['statements']:
        rows.setdefault(where, []).append(tokens)
    out = {}
    for number, text in enumerate(entities, 1):
        made = rows.get(f'Sketch statement {number} ("{text}")') or []
        if len(made) > 1 or (made and made[0][:2] != _split(text)[:2]):
            out[typed[number - 1] if typed else text] = [' '.join(tokens) for tokens in made if tokens[0] != OFFSET_RECORD]
        if any(tokens[0] == EARC_RECORD for tokens in made):      # its pieces belong together: written out they would stay where they are
            del out[typed[number - 1] if typed else text]
    return out


def _unmet(sketch, solved, dimensions, angles):
    """The text after 'cannot all be met': the constraint to take out first (when one is found), then the ones left unmet."""
    culprits = _culprits(sketch, dimensions, angles or ())
    if solved.get('offers'):      # the circles can touch, on the other side
        row = solved['offers'][0]
        return f': "{row["text"]}" cannot be met the way it is drawn. The two can touch {row["instead"].split()[-1]} each other: write "{row["instead"]}"'
    lead = f'; remove or change "{culprits[0]}": without it the rest can be met' if culprits else ''
    if len(culprits) > 1:
        lead += ' (so could ' + ', '.join(f'"{text}"' for text in culprits[1:3]) + ')'
    failed = [text for text in solved['failed'] if not culprits or text != culprits[0]]
    return lead + ('; unmet: ' + '; '.join(failed[:4]) if failed else '') if lead else (': ' + '; '.join(failed[:4]) if failed else '')
