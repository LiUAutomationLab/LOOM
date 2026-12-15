"""Sketch shorthands added by work package P3. Each is written out, while the sketch is read, as the plain statements it stands for, so
the solver, the dimensions and the editor treat the parts like anything drawn by hand. The parts are named after the shorthand:
NAME.c (a centre), NAME.p1 ... (corners), NAME.e1 ... (offset edges), NAME.q0 ... (points along a curve).

    line NAME midpoint M E              a line from E through M to its mirror NAME.a: M stays its middle (Midpoint Line)
    rectangle NAME rotated P Q R|H      a rectangle with one side P-Q, the far side through point R (or H from it): 3-point rectangle
    rectangle ... round V               any rectangle with its four corners filleted, radius V (Rounded Rectangle)
    circle NAME through P Q R           the circle through three points (centre NAME.c)
    circle NAME diameter P Q            the circle with P-Q a diameter
    circle NAME tangent E F V [near U V]   a circle of radius V touching lines/circles E and F
    circle NAME tangent E F G [near U V]   a circle touching three lines/circles (Geom2dGcc: the solution whose centre is nearest U V)
    arc NAME through P M Q              the arc from P through M to Q
    arc NAME tangent E P Q              an arc from P (an end of line or arc E), leaving it smoothly, to Q
    slot NAME centre M E W              a straight slot about its middle M, one end centre at E
    slot NAME overall P Q W             a straight slot whose round tips are P and Q
    slot NAME arc C P Q W [cw]          a curved slot: its centre line is the arc about C from P to Q
    slot NAME threepoint P M Q W        a curved slot whose centre line runs from P through M to Q
    eslot NAME C1 C2 W E                a straight slot whose two ends are half ellipses: W across, E long past each centre (E = W/2 is a plain slot)
    polygon NAME edge P Q N             a regular N-gon with the side P-Q (the polygon to its left)
    cline NAME P Q                      a construction line through two points
    cline NAME horizontal|vertical P [L]        through P, level or upright
    cline NAME angle P D [L]            through P at D degrees (or @i) to the first axis
    cline NAME parallel|perpendicular E P [L]   through P, parallel or square to line E
    cline NAME offset E D [L]           parallel to line E, D to its left (D < 0: its right), held there by dim between
    cline NAME tangent K P [near U V]   through P touching circle or arc K
    cline NAME tangentat K P [L]        touching circle or arc K at its point P
    cline NAME common K1 K2 [near U V]  touching two circles or arcs (a common tangent)
    cline NAME bisector L M [L]         halving the angle between lines L and M, from where they cross
    xline NAME ...                      as cline, drawn without ends (an infinite construction line)
    ray NAME ...                        as cline, drawn from its first point on past its second, without a far end
    offset NAME D E1 [E2 ...]           copies of lines, arcs and circles D apart (a chain keeps its corners joined); D > 0 is to the left of
                                        the chain's direction, or outward for a closed chain; held by parallel + dim between / dim offset
    offset ... [symmetric | both D2] [count N] [free]   also D (or D2) to the other side (NAME.b ...); N copies D apart (NAME.2 ...);
                                        free: fixed copies with no offset link. Splines, bsplines, conics and ellipses come out as fixed
                                        fit-point splines NAME.s1 ...
    divide NAME E N                     N - 1 points NAME.q1 ... spread evenly along E (N points round a circle), held there with `along`
    equation NAME T0 T1 N "x(t)" "y(t)" a curve through N + 1 points of x(t), y(t) (metres), t from T0 to T1
    equation NAME X0 X1 N "y(x)" [construction]   the explicit form: y as a formula of x, x from X0 to X1; construction: a helper curve
    aerofoil NAME P CODE CHORD [D]      a NACA 4- or 5-digit section, leading edge at P, chord CHORD along D degrees
    aerofoil ... [flip] [pivot F]       flip: upside down (camber below the chord); pivot F: P is the point F of the chord back from the
                                        leading edge (0.25: the quarter chord), and D turns the section about it
    aerofoil ... [tol T]                (P15) the fewest points (10, 20, 40 ... per surface) whose splines follow the true section within T
    equation ... [tol T] [unit U]       (P15) tol: N is the fewest steps, doubled until the spline follows the formula within T; unit: the
                                        formulas give mm | cm | m | in | ft, or deg | rad: T0 and T1 are angles (t reaches them in radians)
    regular NAME L1 L2 ... Ln           closed chain of lines held as a regular polygon (equal sides, corners on one circle NAME.c)
    blend NAME E F [g2]                 a bspline from the nearest ends of E and F, smooth (or with matching curvature, g2) at both
    blend NAME E F g3 | g4              (P15) also the rate of change of curvature (g3), and its rate of change (g4), matched at both ends: a
                                        single Bezier span of degree 7 (g3) or 9 (g4) whose poles follow the end derivatives of E and F
"""
import math

from mtstudio.kernel.sketch import SketchError, _point_text, _carrier_cross


def _unit(u, v):
    length = math.hypot(u, v)
    return (u / length, v / length) if length > 1e-15 else (1.0, 0.0)


def _circumcentre(a, b, c, where):
    d = 2 * (a[0] * (b[1] - c[1]) + b[0] * (c[1] - a[1]) + c[0] * (a[1] - b[1]))
    if abs(d) < 1e-18:
        raise SketchError(f'{where}: the three points are in one line, so no circle passes through them')
    s = lambda p: p[0] * p[0] + p[1] * p[1]
    return ((s(a) * (b[1] - c[1]) + s(b) * (c[1] - a[1]) + s(c) * (a[1] - b[1])) / d,
            (s(a) * (c[0] - b[0]) + s(b) * (a[0] - c[0]) + s(c) * (b[0] - a[0])) / d)


def _ccw_through(centre, a, m, b):
    """Whether the counter-clockwise arc about `centre` from a to b passes through m."""
    angle = lambda p: math.atan2(p[1] - centre[1], p[0] - centre[0])
    turn = lambda x: x % (2 * math.pi)
    return turn(angle(m) - angle(a)) < turn(angle(b) - angle(a))


def _near(tokens, where):
    """A trailing `near U V` (the hint that picks one of several solutions): (tokens without it, (u, v) or None)."""
    from mtstudio.kernel.sketch import _number
    if len(tokens) >= 3 and tokens[-3] == 'near':
        return tokens[:-3], (_number(tokens[-2], where), _number(tokens[-1], where))
    return tokens, None


# ---------------------------------------------------------------- line, rectangle, circle, arc
def line_midpoint(tokens, where, shapes):
    if len(tokens) != 5:
        raise SketchError(f'{where}: write line NAME midpoint M E')
    name, middle, end = tokens[1], tokens[3], tokens[4]
    m, e = shapes.at(middle, where), shapes.at(end, where)
    return [_point_text(f'{name}.a', 2 * m[0] - e[0], 2 * m[1] - e[1]), f'line {name} {name}.a {end}', f'midpoint {middle} {name}.a {end}']


def rectangle_rotated(tokens, where, shapes):
    if len(tokens) != 6:
        raise SketchError(f'{where}: write rectangle NAME rotated P Q R (R a point on the far side) or rectangle NAME rotated P Q H (the height)')
    name, first, second, far = tokens[1], tokens[3], tokens[4], tokens[5]
    p, q = shapes.at(first, where), shapes.at(second, where)
    if first == second or math.dist(p, q) < 1e-12:
        raise SketchError(f'{where}: the first side needs two different points')
    d = _unit(q[0] - p[0], q[1] - p[1])
    n = (-d[1], d[0])
    if far in shapes.known:
        r = shapes.at(far, where)
        h = (r[0] - p[0]) * n[0] + (r[1] - p[1]) * n[1]
    else:
        h = shapes.length(far, where, 0.01)
    h = h if abs(h) > 1e-9 else 0.01
    corners = [p, q, (q[0] + n[0] * h, q[1] + n[1] * h), (p[0] + n[0] * h, p[1] + n[1] * h)]
    c = [f'{name}.p{i}' for i in range(1, 5)]
    s = [f'{name}.s{i}' for i in range(1, 5)]
    out = [_point_text(label, *spot) for label, spot in zip(c, corners)]
    out += [f'line {s[i]} {c[i]} {c[(i + 1) % 4]}' for i in range(4)]
    out += [f'coincident {first} {c[0]}', f'coincident {second} {c[1]}', f'perpendicular {s[0]} {s[1]}', f'parallel {s[0]} {s[2]}', f'parallel {s[1]} {s[3]}']
    if far in shapes.known:
        out.append(f'online {far} {s[2]}')
    else:
        out.append(f'dim between {s[0]} {s[2]} {far.lstrip("-")}')
    return out


def rounded(tokens, where, shapes, maker):
    """Any rectangle with `round V` at the end: its four corners filleted."""
    name, radius = tokens[1], tokens[-1]
    out = maker(tokens[:-2], where, shapes)
    return out + [f'fillet {name}.f{i} {name}.p{i} {radius}' for i in range(1, 5)]


def chamfered(tokens, where, shapes, maker):
    """Any rectangle with `chamfer V` at the end: its four corners cut at 45 degrees, V along each side."""
    name, size = tokens[1], tokens[-1]
    out = maker(tokens[:-2], where, shapes)
    return out + [f'chamfer {name}.f{i} {name}.p{i} {size}' for i in range(1, 5)]


def earc(tokens, where, shapes):
    """earc NAME C A B D T0 T1: the part of the ellipse about C (half-axis A along D degrees from the first axis, B across it) from
    parameter angle T0 counter-clockwise to T1 (degrees; the point at T is C + A cos T along the axis + B sin T across it). Written as
    exact conic pieces of up to 90 degrees each: an ellipse is a circle stretched, and a conic through a circular arc's ends, with its
    tangents' meeting point and rho = cos(h) / (1 + cos(h)) for half-sweep h, is that arc; the stretch keeps it exact. Ends NAME.p0 (at
    T0) and NAME.pN (at T1), pieces NAME.k1 ... NAME.kN, all points fixed (the arc is placed, not solved).

    earc NAME C A B D P Q (audit SK-018): from point P counter-clockwise to point Q, both held on the ellipse NAME.e, so sizes and relations work on
    the arc as on any other shape. Its pieces NAME.k1 ... NAME.k4 are put in place once the rest is solved (settle_earcs)."""
    if len(tokens) == 8 and tokens[6] in shapes.known or len(tokens) == 8 and tokens[7] in shapes.known:
        name, centre, a, b, turn, first, last = tokens[1:]
        for end in (first, last):
            shapes.at(end, where)
        if shapes.same(first) == shapes.same(last):
            raise SketchError(f'{where}: the arc starts and ends on the same point: a full ellipse is `ellipse NAME C A B D`')
        inner = [f'{name}.p1', f'{name}.p2', f'{name}.p3']
        stops = [first, *inner, last]
        spot = shapes.at(tokens[2], where)
        out = [f'ellipse {name}.e {centre} {a} {b} {turn}', f'construction {name}.e', f'online {first} {name}.e', f'online {last} {name}.e']
        out += [_point_text(label, *spot) + ' fixed' for label in [*inner, *(f'{name}.t{i}' for i in range(1, 5))]]
        out += [f'conic {name}.k{i} {stops[i - 1]} {name}.t{i} {stops[i]} 0.5' for i in range(1, 5)]
        return [*out, f'{EARC_RECORD} {name}']
    if len(tokens) != 8:
        raise SketchError(f'{where}: write earc NAME C A B D T0 T1: centre, half-axes, axis direction and the start and end angles (degrees)')
    name, centre = tokens[1], shapes.at(tokens[2], where)
    a, b = abs(shapes.length(tokens[3], where, 0.01)), abs(shapes.length(tokens[4], where, 0.005))
    if a <= 0 or b <= 0:
        raise SketchError(f'{where}: an elliptical arc needs two half-axes above zero')
    turn = shapes.angle(tokens[5], where)
    try:
        t0, t1 = math.radians(float(tokens[6])), math.radians(float(tokens[7]))
    except ValueError:
        raise SketchError(f'{where}: the start and end angles are degrees, plain numbers') from None
    sweep = (t1 - t0) % (2 * math.pi)
    if sweep < 1e-9:
        raise SketchError(f'{where}: the start and end angles are the same: a full ellipse is `ellipse NAME C A B D`')
    pieces = max(1, math.ceil(sweep / (math.pi / 2) - 1e-9))
    h = sweep / pieces / 2
    cos, sin = math.cos(turn), math.sin(turn)

    def place(x, y):
        return centre[0] + x * cos - y * sin, centre[1] + x * sin + y * cos
    out, rho = [], math.cos(h) / (1 + math.cos(h))
    for i in range(pieces + 1):
        t = t0 + 2 * h * i
        out.append(_point_text(f'{name}.p{i}', *place(a * math.cos(t), b * math.sin(t))) + ' fixed')
    for i in range(1, pieces + 1):
        middle = t0 + 2 * h * i - h            # the tangents at the piece's ends meet on the ray through its middle, 1/cos(h) out
        out.append(_point_text(f'{name}.t{i}', *place(a * math.cos(middle) / math.cos(h), b * math.sin(middle) / math.cos(h))) + ' fixed')
        out.append(f'conic {name}.k{i} {name}.p{i - 1} {name}.t{i} {name}.p{i} {rho!r}')
    return out


EARC_RECORD = 'earcof'      # what `earc NAME ... P Q` writes for settle_earcs (not a statement of the language)


def settle_earcs(names, edges, points):
    """The inner points of each solved elliptical arc, for where its two ends and its ellipse are now."""
    for name in names:
        oval = edges[f'{name}.e']
        (a, b, turn), centre, pieces = oval['shape'], points[oval['center']], [edges[f'{name}.k{i}'] for i in range(1, 5)]
        cos, sin = math.cos(turn), math.sin(turn)

        def at(end):
            u, v = points[end][0] - centre[0], points[end][1] - centre[1]
            return math.atan2((-u * sin + v * cos) / b, (u * cos + v * sin) / a)

        def place(x, y):
            return [centre[0] + x * cos - y * sin, centre[1] + x * sin + y * cos]
        start = at(pieces[0]['points'][0])
        h = ((at(pieces[-1]['points'][2]) - start) % (2 * math.pi)) / 8
        for i, piece in enumerate(pieces):
            if i:
                points[piece['points'][0]] = place(a * math.cos(start + 2 * h * i), b * math.sin(start + 2 * h * i))
            middle = start + h * (2 * i + 1)
            points[piece['points'][1]] = place(a * math.cos(middle) / math.cos(h), b * math.sin(middle) / math.cos(h))
            piece['rho_value'] = math.cos(h) / (1 + math.cos(h))


def circle_variant(tokens, where, shapes):
    name, mode = tokens[1], tokens[2]
    if mode == 'through':
        if len(tokens) != 6:
            raise SketchError(f'{where}: write circle NAME through P Q R')
        spots = [shapes.at(t, where) for t in tokens[3:6]]
        c = _circumcentre(*spots, where)
        out = [_point_text(f'{name}.c', *c), f'circle {name} {name}.c {math.dist(c, spots[0])!r}']
        return out + [f'online {t} {name}' for t in tokens[3:6]]
    if mode == 'diameter':
        if len(tokens) != 5:
            raise SketchError(f'{where}: write circle NAME diameter P Q')
        a, b = shapes.at(tokens[3], where), shapes.at(tokens[4], where)
        if math.dist(a, b) < 1e-12:
            raise SketchError(f'{where}: the two ends of the diameter are the same point')
        c = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        return [_point_text(f'{name}.c', *c), f'circle {name} {name}.c {math.dist(a, b) / 2!r}', f'midpoint {name}.c {tokens[3]} {tokens[4]}',
                f'online {tokens[3]} {name}']
    if mode == 'tangent':
        rest, near = _near(tokens, where)
        if len(rest) != 6:
            raise SketchError(f'{where}: write circle NAME tangent E F R (a radius) or circle NAME tangent E F G (three lines/circles) [near U V]')
        first, second, third = rest[3:6]
        three = third in shapes.edges
        names = [first, second] + ([third] if three else [])
        carriers = [shapes.carrier(n, where) for n in names]
        radius = None if three else abs(shapes.length(third, where, 0.0))
        if not three and radius <= 0:
            raise SketchError(f'{where}: a tangent circle needs a positive radius, or a third line or circle to touch')
        hint = near or shapes.hint(names)
        from mtstudio.kernel.sketch_more import tangent_circles
        found = tangent_circles(carriers, radius, hint)
        if not found:
            raise SketchError(f'{where}: no circle touches {", ".join(names)}' + ('' if three else ' with that radius'))
        centre, r = found[0]
        out = [_point_text(f'{name}.c', *centre), f'circle {name} {name}.c {r!r}'] + [f'tangent {name} {n}' for n in names]
        return out if three else out + [f'dim radius {name} {third}']
    raise SketchError(f'{where}: write circle NAME C R, circle NAME through P Q R, circle NAME diameter P Q or circle NAME tangent E F R|G')


def arc_variant(tokens, where, shapes):
    name, mode = tokens[1], tokens[2]
    if mode == 'through':
        if len(tokens) != 6:
            raise SketchError(f'{where}: write arc NAME through P M Q')
        a, m, b = (shapes.at(t, where) for t in tokens[3:6])
        c = _circumcentre(a, m, b, where)
        cw = '' if _ccw_through(c, a, m, b) else ' cw'
        return [_point_text(f'{name}.c', *c), f'arc {name} {name}.c {tokens[3]} {tokens[5]}{cw}', f'online {tokens[4]} {name}']
    if mode == 'tangent':
        if len(tokens) != 6:
            raise SketchError(f'{where}: write arc NAME tangent E P Q: P is an end of line or arc E')
        edge, start, end = tokens[3:6]
        if edge not in shapes.edges:
            raise SketchError(f'{where}: there is no line or arc {edge}')
        p, q = shapes.at(start, where), shapes.at(end, where)
        t = shapes.leaving(edge, start, where)
        t = (-t[0], -t[1])       # the arc goes on where the edge stops
        n = (-t[1], t[0])
        chord = (q[0] - p[0], q[1] - p[1])
        across = chord[0] * n[0] + chord[1] * n[1]
        if abs(across) < 1e-12:
            raise SketchError(f'{where}: {end} is straight ahead of {start}: a line, not an arc, carries on there')
        k = (chord[0] ** 2 + chord[1] ** 2) / (2 * across)
        c = (p[0] + n[0] * k, p[1] + n[1] * k)
        return [_point_text(f'{name}.c', *c), f'arc {name} {name}.c {start} {end}' + ('' if k > 0 else ' cw'), f'tangent {edge} {name}']
    raise SketchError(f'{where}: write arc NAME C P Q [cw], arc NAME through P M Q or arc NAME tangent E P Q')


# ---------------------------------------------------------------- slots and polygons
def slot_variant(tokens, where, shapes, straight):
    name, mode = tokens[1], tokens[2]
    if mode == 'centre' or mode == 'center':
        if len(tokens) != 6:
            raise SketchError(f'{where}: write slot NAME centre M E W')
        middle, end, width = tokens[3:6]
        m, e = shapes.at(middle, where), shapes.at(end, where)
        shapes.known[f'{name}.e2'] = (2 * m[0] - e[0], 2 * m[1] - e[1])
        return [_point_text(f'{name}.e2', *shapes.known[f'{name}.e2'])] + straight(['slot', name, end, f'{name}.e2', width], where, shapes) + \
            [f'midpoint {middle} {end} {name}.e2']
    if mode == 'overall':
        if len(tokens) != 6:
            raise SketchError(f'{where}: write slot NAME overall P Q W')
        first, second, width = tokens[3:6]
        p, q = shapes.at(first, where), shapes.at(second, where)
        r = abs(shapes.length(width, where, 0.01)) / 2
        d = _unit(q[0] - p[0], q[1] - p[1])
        if math.dist(p, q) <= 2 * r:
            raise SketchError(f'{where}: the slot is shorter than it is wide')
        shapes.known[f'{name}.e1'] = (p[0] + d[0] * r, p[1] + d[1] * r)
        shapes.known[f'{name}.e2'] = (q[0] - d[0] * r, q[1] - d[1] * r)
        out = [_point_text(f'{name}.e1', *shapes.known[f'{name}.e1']), _point_text(f'{name}.e2', *shapes.known[f'{name}.e2'])]
        out += straight(['slot', name, f'{name}.e1', f'{name}.e2', width], where, shapes)
        return out + [f'line {name}.ax {first} {second}', f'construction {name}.ax', f'online {name}.e1 {name}.ax', f'online {name}.e2 {name}.ax',
                      f'online {first} {name}.k1', f'online {second} {name}.k2']
    if mode in ('arc', 'threepoint'):
        return _arc_slot(tokens, where, shapes)
    raise SketchError(f'{where}: write slot NAME C1 C2 W, slot NAME centre M E W, slot NAME overall P Q W, slot NAME arc C P Q W [cw] or slot NAME threepoint P M Q W')


def _arc_slot(tokens, where, shapes):
    name, mode = tokens[1], tokens[2]
    out = []
    if mode == 'arc':
        if len(tokens) not in (7, 8) or (len(tokens) == 8 and tokens[7] != 'cw'):
            raise SketchError(f'{where}: write slot NAME arc C P Q W [cw]')
        centre_name, start, end, width = tokens[3:7]
        cw = len(tokens) == 8
        c, p, q = (shapes.at(t, where) for t in (centre_name, start, end))
    else:
        if len(tokens) != 7:
            raise SketchError(f'{where}: write slot NAME threepoint P M Q W')
        start, middle, end, width = tokens[3], tokens[4], tokens[5], tokens[6]
        p, m, q = (shapes.at(t, where) for t in (start, middle, end))
        c = _circumcentre(p, m, q, where)
        cw = not _ccw_through(c, p, m, q)
        centre_name = f'{name}.c'
        out += [_point_text(centre_name, *c), f'circle {name}.m {centre_name} {math.dist(c, p)!r}', f'construction {name}.m',
                f'online {start} {name}.m', f'online {middle} {name}.m']
    half = abs(shapes.length(width, where, 0.01)) / 2
    radius = math.dist(c, p)
    if radius <= half:
        raise SketchError(f'{where}: the slot is wider than its centre line is round')
    flag = ' cw' if cw else ''

    def ends(spot):
        u = _unit(spot[0] - c[0], spot[1] - c[1])
        return (spot[0] + u[0] * half, spot[1] + u[1] * half), (spot[0] - u[0] * half, spot[1] - u[1] * half), u
    a1, b1, u1 = ends(p)
    qq = (c[0] + (q[0] - c[0]) * radius / (math.dist(c, q) or 1), c[1] + (q[1] - c[1]) * radius / (math.dist(c, q) or 1))
    a2, b2, u2 = ends(qq)
    travel = lambda u: (u[1], -u[0]) if cw else (-u[1], u[0])       # the way the centre line runs at a point
    n = lambda suffix: f'{name}.{suffix}'
    out += [_point_text(n('a1'), *a1), _point_text(n('b1'), *b1), _point_text(n('a2'), *a2), _point_text(n('b2'), *b2),
            f"arc {n('o')} {centre_name} {n('a1')} {n('a2')}{flag}", f"arc {n('i')} {centre_name} {n('b1')} {n('b2')}{flag}"]
    # each round end bulges away from the slot: at the start against the way the centre line runs, at the end with it
    for label, centre, outer, inner, u, sign in (('k1', start, 'a1', 'b1', u1, -1), ('k2', end, 'a2', 'b2', u2, 1)):
        t = travel(u)
        left = (-u[1], u[0])      # the middle of a counter-clockwise half turn from the outer end to the inner one
        ccw = (left[0] * t[0] + left[1] * t[1]) * sign > 0
        out.append(f"arc {n(label)} {centre} {n(outer)} {n(inner)}" + ('' if ccw else ' cw'))
    out += [f"tangent {n('k1')} {n('o')}", f"tangent {n('k1')} {n('i')}", f"tangent {n('k2')} {n('o')}", f"tangent {n('k2')} {n('i')}",
            f"dim radius {n('k1')} {width}*0.5"]
    return out


def polygon_edge(tokens, where, shapes):
    if len(tokens) != 6:
        raise SketchError(f'{where}: write polygon NAME edge P Q N')
    name, first, second = tokens[1], tokens[3], tokens[4]
    try:
        sides = int(tokens[5])
    except ValueError:
        raise SketchError(f'{where}: the number of sides, {tokens[5]!r}, is not a whole number') from None
    if not 3 <= sides <= 64:
        raise SketchError(f'{where}: a polygon has 3 to 64 sides')
    p, q = shapes.at(first, where), shapes.at(second, where)
    side = math.dist(p, q)
    if side < 1e-12:
        raise SketchError(f'{where}: the side needs two different points')
    d = _unit(q[0] - p[0], q[1] - p[1])
    left = (-d[1], d[0])
    inward = side / 2 / math.tan(math.pi / sides)
    centre = ((p[0] + q[0]) / 2 + left[0] * inward, (p[1] + q[1]) / 2 + left[1] * inward)
    radius = side / 2 / math.sin(math.pi / sides)
    start = math.atan2(p[1] - centre[1], p[0] - centre[0])
    corners = [f'{name}.p{i}' for i in range(1, sides + 1)]
    edges = [f'{name}.s{i}' for i in range(1, sides + 1)]
    out = [_point_text(f'{name}.o', *centre)]
    out += [_point_text(corner, centre[0] + radius * math.cos(start + 2 * math.pi * i / sides), centre[1] + radius * math.sin(start + 2 * math.pi * i / sides))
            for i, corner in enumerate(corners)]
    out += [f'line {edges[i]} {corners[i]} {corners[(i + 1) % sides]}' for i in range(sides)]
    out += [f'coincident {first} {corners[0]}', f'coincident {second} {corners[1]}', f'circle {name}.c {name}.o {radius!r}', f'construction {name}.c']
    out += [f'online {corner} {name}.c' for corner in corners]
    return out + [f'equal {edges[0]} {edge}' for edge in edges[1:]]


def eslot(tokens, where, shapes):
    """A slot with elliptical ends: the lines of a slot, and a spline through points of the half ellipse at each end (half axes W/2 across the slot and E along it)."""
    if len(tokens) != 6:
        raise SketchError(f'{where}: write eslot NAME C1 C2 W E: the centres of the two ends, the width, and how far each end runs past its centre')
    name, first, second, width, reach = tokens[1:]
    (au, av), (bu, bv) = shapes.at(first, where), shapes.at(second, where)
    if first == second:
        raise SketchError(f'{where}: a slot needs two different centres')
    half = abs(shapes.length(width, where, 0.01)) / 2 or 0.005
    along = abs(shapes.length(reach, where, 0.01)) or half
    length = math.hypot(bu - au, bv - av)
    du, dv = ((bu - au) / length, (bv - av) / length) if length > 1e-12 else (1.0, 0.0)
    nu, nv = -dv, du
    steps = 12
    out = []

    def cap(centre, sign, label):      # the half ellipse at one end, from the +normal side round the tip to the -normal side
        names = []
        for i in range(steps + 1):
            angle = math.pi / 2 - math.pi * i / steps
            u = centre[0] + sign * along * math.cos(angle) * du + half * math.sin(angle) * nu
            v = centre[1] + sign * along * math.cos(angle) * dv + half * math.sin(angle) * nv
            names.append(f'{name}.{label}{i}')
            out.append(_point_text(names[-1], u, v))
        return names
    one, two = cap((au, av), -1, 'p'), cap((bu, bv), 1, 'q')
    out += [f'spline {name}.k2 ' + ' '.join(two), f'spline {name}.k1 ' + ' '.join(reversed(one))]      # k1 runs from the -normal side round end 1 to the +normal side
    out += [f'line {name}.l1 {one[0]} {two[0]}', f'line {name}.l2 {one[-1]} {two[-1]}']
    out += [f'line {name}.c {first} {second}', f'construction {name}.c']
    return out


def regular(tokens, where, shapes):
    if len(tokens) < 5:
        raise SketchError(f'{where}: write regular NAME L1 L2 L3 ...: three or more lines that close a loop')
    name, lines = tokens[1], tokens[2:]
    corners = []
    for i, line in enumerate(lines):
        here, following = shapes.ends(line, where), shapes.ends(lines[(i + 1) % len(lines)], where)
        shared = [n for n in here if n in following]
        if len(shared) != 1:
            raise SketchError(f'{where}: {line} and {lines[(i + 1) % len(lines)]} do not share one end: list the lines in order round the loop')
        corners.append(shared[0])
    spots = [shapes.at(c, where) for c in corners]
    centre = (sum(s[0] for s in spots) / len(spots), sum(s[1] for s in spots) / len(spots))
    radius = sum(math.dist(centre, s) for s in spots) / len(spots)
    out = [_point_text(f'{name}.o', *centre), f'circle {name}.c {name}.o {radius!r}', f'construction {name}.c']
    return out + [f'online {c} {name}.c' for c in corners] + [f'equal {lines[0]} {line}' for line in lines[1:]]


# ---------------------------------------------------------------- construction lines
def construction_line(tokens, where, shapes, infinite=None):
    name, out = tokens[1], None
    rest, near = _near(tokens, where)
    mode = rest[2] if len(rest) > 2 else ''
    tail = lambda: [f'construction {name}'] + ([f'{infinite} {name}'] if infinite else [])      # infinite: 'infinite' (xline) or 'oneway' (ray)

    def reach(index, fallback=0.05):
        return abs(shapes.length(rest[index], where, fallback)) if len(rest) > index else fallback

    def toward(start, direction, length, extra):
        p = shapes.at(start, where)
        return [_point_text(f'{name}.q', p[0] + direction[0] * length, p[1] + direction[1] * length), f'line {name} {start} {name}.q'] + extra
    if len(rest) == 4 and rest[2] in shapes.known and rest[3] in shapes.known:
        return [f'line {name} {rest[2]} {rest[3]}'] + tail()
    if mode in ('horizontal', 'vertical'):
        out = toward(rest[3], (1.0, 0.0) if mode == 'horizontal' else (0.0, 1.0), reach(4), [f'{mode} {name}'])
    elif mode == 'angle':
        if len(rest) < 5:
            raise SketchError(f'{where}: write cline NAME angle P D [L]')
        turn = shapes.angle(rest[4], where)
        out = toward(rest[3], (math.cos(turn), math.sin(turn)), reach(5), [f'dim angle {name} {rest[4]}'])
    elif mode == 'offset':      # cline NAME offset E D [L]: parallel to line E, D to its left (D < 0: right), held there
        if len(rest) < 5:
            raise SketchError(f'{where}: write cline NAME offset E D [L]')
        a, b = (shapes.at(n, where) for n in shapes.ends(rest[3], where))
        d = _unit(b[0] - a[0], b[1] - a[1])
        size = rest[4].lstrip('-')
        gap = abs(shapes.length(size, where, 0.01)) * (-1.0 if rest[4].startswith('-') else 1.0)
        start = (a[0] - d[1] * gap, a[1] + d[0] * gap)
        length = reach(5, math.dist(a, b) or 0.05)
        out = [_point_text(f'{name}.p', *start), _point_text(f'{name}.q', start[0] + d[0] * length, start[1] + d[1] * length), f'line {name} {name}.p {name}.q',
               f'parallel {name} {rest[3]}', f'dim between {rest[3]} {name} {size}']
    elif mode in ('parallel', 'perpendicular'):
        if len(rest) < 5:
            raise SketchError(f'{where}: write cline NAME {mode} E P [L]')
        a, b = (shapes.at(n, where) for n in shapes.ends(rest[3], where))
        d = _unit(b[0] - a[0], b[1] - a[1])
        d = d if mode == 'parallel' else (-d[1], d[0])
        out = toward(rest[4], d, reach(5, math.dist(a, b) or 0.05), [f'{mode} {name} {rest[3]}'])
    elif mode == 'tangent':
        if len(rest) != 5:
            raise SketchError(f'{where}: write cline NAME tangent K P [near U V]')
        from mtstudio.kernel.sketch_more import tangent_lines
        circle, through = rest[3], rest[4]
        p = shapes.at(through, where)
        found = tangent_lines(shapes.carrier(circle, where), tuple(p), near or shapes.hint([circle]))
        if not found:
            raise SketchError(f'{where}: no line through {through} touches {circle}: the point is inside it')
        touch = found[0][0]
        out = [_point_text(f'{name}.t', *touch), f'line {name} {through} {name}.t', f'online {name}.t {circle}', f'tangent {name} {circle} {name}.t']
    elif mode == 'tangentat':
        if len(rest) not in (5, 6):
            raise SketchError(f'{where}: write cline NAME tangentat K P [L]')
        circle, at = rest[3], rest[4]
        kind, c, _ = shapes.carrier(circle, where)
        p = shapes.at(at, where)
        u = _unit(p[0] - c[0], p[1] - c[1])
        out = toward(at, (-u[1], u[0]), reach(5), [f'tangent {name} {circle} {at}'])
        if at not in shapes.ends(circle, where, optional=True):
            out.append(f'online {at} {circle}')
    elif mode == 'common':
        if len(rest) != 5:
            raise SketchError(f'{where}: write cline NAME common K1 K2 [near U V]')
        from mtstudio.kernel.sketch_more import tangent_lines
        first, second = rest[3], rest[4]
        found = tangent_lines(shapes.carrier(first, where), shapes.carrier(second, where), near or shapes.hint([first, second]))
        if not found:
            raise SketchError(f'{where}: {first} and {second} have no common tangent (one is inside the other)')
        a, b = found[0]
        out = [_point_text(f'{name}.a', *a), _point_text(f'{name}.b', *b), f'line {name} {name}.a {name}.b', f'online {name}.a {first}',
               f'online {name}.b {second}', f'tangent {name} {first} {name}.a', f'tangent {name} {second} {name}.b']
    elif mode == 'bisector':
        if len(rest) not in (5, 6):
            raise SketchError(f'{where}: write cline NAME bisector L M [L]')
        first, second = rest[3], rest[4]
        (pa, pb), (qa, qb) = ((shapes.at(n, where) for n in shapes.ends(e, where)) for e in (first, second))
        d1, d2 = _unit(pb[0] - pa[0], pb[1] - pa[1]), _unit(qb[0] - qa[0], qb[1] - qa[1])
        cross = _carrier_cross(('line', pa, d1), ('line', qa, d2))
        if not cross:
            raise SketchError(f'{where}: {first} and {second} are parallel: they have no angle to halve')
        if d1[0] * d2[0] + d1[1] * d2[1] < 0:
            d2 = (-d2[0], -d2[1])
        d = _unit(d1[0] + d2[0], d1[1] + d2[1])
        o = cross[0]
        length = reach(5)
        out = [_point_text(f'{name}.a', *o), _point_text(f'{name}.q', o[0] + d[0] * length, o[1] + d[1] * length), f'line {name} {name}.a {name}.q',
               f'online {name}.a {first}', f'online {name}.a {second}', f'bisect {name} {first} {second}']
    if out is None:
        raise SketchError(f'{where}: write cline NAME P Q, or cline NAME horizontal|vertical|angle|parallel|perpendicular|offset|tangent|tangentat|common|bisector ...')
    return out + tail()


# ---------------------------------------------------------------- offset, divide, equation, aerofoil, blend
OFFSET_WORDS = ('symmetric', 'both', 'count', 'free', 'capline', 'caparc', 'construction')


def offset(tokens, where, shapes):
    """offset NAME D E1 [E2 ...] [symmetric | both D2] [capline | caparc] [count N] [free]: copies of the edges D to the left (D < 0: right; a closed chain:
    outward). symmetric also copies them D to the other side (NAME.b ...), both D2 copies them D2 to the other side; count N makes N
    copies D, 2D ... apart (NAME, NAME.2 ...); capline / caparc (with symmetric or both, on an open chain of lines and arcs, or one open curve) close the two sides at
    each end of the chain with a straight line (NAME.cap1, NAME.cap2) or a half circle about the chain's end; free leaves the copies fixed where they land, with no offset link to the edges;
    construction (audit SK-071) makes the copies construction (SolidWorks' Offset geometry: construction).
    Splines, bsplines, conics and ellipses are offset as fixed fit-point splines NAME.s1 ..."""
    usage = f'{where}: write offset NAME D E1 [E2 ...] [symmetric | both D2] [capline | caparc] [count N] [free] [construction]'
    if len(tokens) < 4:
        raise SketchError(usage)
    name, distance, rest = tokens[1], tokens[2], tokens[3:]
    names, other, count, free, cap, i, guide = [], None, 1, False, None, 0, False
    while i < len(rest):
        word = rest[i]
        if word in OFFSET_WORDS and word not in shapes.edges:
            if word == 'symmetric':
                other, i = distance.lstrip('-'), i + 1
            elif word == 'both' and i + 1 < len(rest):
                other, i = rest[i + 1].lstrip('-'), i + 2
            elif word == 'count' and i + 1 < len(rest):
                try:
                    count = int(rest[i + 1])
                except ValueError:
                    raise SketchError(f'{where}: {rest[i + 1]!r} is not a whole number of copies') from None
                if not 1 <= count <= 50:
                    raise SketchError(f'{where}: make 1 to 50 offset copies')
                i += 2
            elif word == 'free':
                free, i = True, i + 1
            elif word in ('capline', 'caparc'):
                cap, i = word, i + 1
            elif word == 'construction':
                guide, i = True, i + 1
            else:
                raise SketchError(usage)
        else:
            names.append(word)
            i += 1
    if not names:
        raise SketchError(usage)
    if cap and other is None:
        raise SketchError(f'{where}: capped ends need both sides: add symmetric (or both D2)')
    out = []
    for k in range(1, count + 1):
        here, there = {}, {}
        out += _offset_once(name if k == 1 else f'{name}.{k}', distance, names, where, shapes, free, k, here)
        if other is not None:
            back = other if distance.startswith('-') else '-' + other
            out += _offset_once(f'{name}.b' if k == 1 else f'{name}.b{k}', back, names, where, shapes, free, k, there)
            if cap and here.get('ends') and there.get('ends'):
                out += _offset_caps(name if k == 1 else f'{name}.{k}', cap, here['ends'], there['ends'], distance.startswith('-'))
    if guide:      # every line, arc, circle and curve the offset made is construction
        made = [text.split()[1] for text in out if text.split()[0] in ('line', 'arc', 'circle', 'spline', 'bspline', 'ellipse')]
        if made:
            out.append('construction ' + ' '.join(made))
    return out


def _offset_caps(name, cap, one, other, flipped):
    """The two end caps of an open chain offset to both sides: `one` and `other` are (start, end, first joint, last joint) of each side. A line cap joins the
    two joints; an arc cap is the half circle about the chain's own end point, drawn on the outside (counter-clockwise from the left joint to the right at the
    chain's start, right to left at its end)."""
    start, end, a0, a1 = one
    _, _, b0, b1 = other
    left0, right0, left1, right1 = (b0, a0, b1, a1) if flipped else (a0, b0, a1, b1)
    if cap == 'capline':
        return [f'line {name}.cap1 {left0} {right0}', f'line {name}.cap2 {left1} {right1}']
    return [f'arc {name}.cap1 {start} {left0} {right0}', f'arc {name}.cap2 {end} {right1} {left1}']


def _offset_curve(label, edge, row, s, where, shapes):
    """A spline, bspline, conic or ellipse moved s to its left (a closed one: outward), as a spline through fixed points."""
    if row[0] == 'ellipse':
        c = shapes.at(row[1], where)
        a, b = abs(shapes.length(row[2], where, 0.01)), abs(shapes.length(row[3], where, 0.005))
        tightest = min(a, b) ** 2 / max(a, b)      # the radius of its sharpest bend, at the ends of the long axis
        if s <= -tightest:
            raise SketchError(f'{where}: {too_far(abs(s), tightest, f"the copy of ellipse {edge} would fold over itself at its ends")}')
        turn = shapes.angle(row[4], where)
        cos, sin = math.cos(turn), math.sin(turn)
        spots = []
        for j in range(48):
            t = 2 * math.pi * j / 48
            x, y = a * math.cos(t), b * math.sin(t)
            nx, ny = _unit(b * math.cos(t), a * math.sin(t))       # the outward normal
            x, y = x + nx * s, y + ny * s
            spots.append((c[0] + x * cos - y * sin, c[1] + x * sin + y * cos))
        closed = True
    else:
        samples = [tuple(p) for p in shapes.curve_points(edge, where)]
        closed = row[2][0] == row[2][-1] and len(row[2]) > 2
        if closed and math.dist(samples[0], samples[-1]) < 1e-12:
            samples = samples[:-1]
        if closed:       # positive is outward for a closed curve, as for a closed chain
            area = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(samples, samples[1:] + samples[:1]))
            if area > 0:
                s = -s
        ways = []
        for j, p in enumerate(samples):
            before = samples[j - 1] if (j > 0 or closed) else p
            after = samples[(j + 1) % len(samples)] if (j + 1 < len(samples) or closed) else p
            ways.append(_unit(after[0] - before[0], after[1] - before[1]))
        moved = [(p[0] - t[1] * s, p[1] + t[0] * s) for p, t in zip(samples, ways)]
        # the copy runs the same way as the curve until the distance passes the radius of a bend on that side: then it folds over itself
        limit = math.inf
        for j in range(len(samples) - (0 if closed else 1)):
            k = (j + 1) % len(samples)
            chord = math.dist(samples[j], samples[k])
            if chord < 1e-12:
                continue
            way = ((samples[k][0] - samples[j][0]) / chord, (samples[k][1] - samples[j][1]) / chord)
            shrink = (ways[k][1] - ways[j][1]) * way[0] - (ways[k][0] - ways[j][0]) * way[1]      # how much of the chord each metre to the left takes
            if shrink * s > 0:
                limit = min(limit, chord / abs(shrink))
        if abs(s) >= limit:
            raise SketchError(f'{where}: {too_far(abs(s), limit, f"the copy of {edge} would fold over itself where it bends most")}')
        steps = 32 if closed else 20
        spots = [moved[round(j * (len(moved) - (0 if closed else 1)) / steps) % len(moved)] for j in range(steps + (0 if closed else 1))]
        if closed:
            spots = [p for j, p in enumerate(spots) if j == 0 or math.dist(p, spots[j - 1]) > 1e-9][:steps]
    labels = [f'{label}.q{j}' for j in range(len(spots))]
    return [_point_text(n, *p) + ' fixed' for n, p in zip(labels, spots)] + [f'spline {label} ' + ' '.join(labels + ([labels[0]] if closed else []))]


def _offset_once(name, distance, names, where, shapes, free=False, scale=1, info=None):
    """One offset copy of the edges: `distance` is a signed size token, `scale` repeats it (the k-th instance of a repeated offset)."""
    sign = -1.0 if distance.startswith('-') else 1.0
    size = distance.lstrip('-')
    d = abs(shapes.length(size, where, 0.005)) * scale
    if scale != 1:
        size = f'{size}*{scale}'
    if d <= 0:
        raise SketchError(f'{where}: the offset distance must not be zero')
    geometry, trims = [], []      # trims: the corner each fillet or chamfer of the chain cuts, and where its two edges now end
    for n in names:
        if n in shapes.corners and n not in shapes.edges:
            row, corner, cut = shapes.corner(n, where)
            geometry.append(row)
            trims.append((corner, cut))
            continue
        kind = shapes.edges.get(n, (None,))[0]
        if kind not in ('line', 'arc', 'circle', 'curve', 'ellipse'):
            raise SketchError(f'{where}: {n} is not a line, arc, circle, spline, ellipse, fillet or chamfer (offset copies those)')
        geometry.append(shapes.edges[n])
    out = []
    for index, (n, g) in enumerate([(n, g) for n, g in zip(names, geometry) if g[0] in ('curve', 'ellipse')], 1):
        made = _offset_curve(f'{name}.s{index}', n, g, sign * d, where, shapes)
        out += made
        run = made[-1].split()[2:]      # the points of the copy
        if info is not None and len(names) == 1 and g[0] == 'curve' and run[0] != run[-1]:      # one open curve: its two sides can be capped too (SK-014)
            info['ends'] = (g[2][0], g[2][-1], run[0], run[-1])
    names, geometry = [n for n, g in zip(names, geometry) if g[0] not in ('curve', 'ellipse')], [g for g in geometry if g[0] not in ('curve', 'ellipse')]
    circles = [(n, g) for n, g in zip(names, geometry) if g[0] == 'circle']
    chain = [(n, g) for n, g in zip(names, geometry) if g[0] != 'circle']
    for index, (n, (_, centre, radius_token)) in enumerate(circles, 1):
        r = abs(shapes.length(radius_token, where, 0.01))
        new = r + sign * d
        if free and new <= 1e-9:
            raise SketchError(f'{where}: {too_far(d, r, f"circle {n} would shrink to nothing")}')
        new = new if new > 1e-9 else r / 2      # the circle may still be drawn at another size than its dimension gives it: judged once solved (check_offsets)
        if free:
            out += [_point_text(f'{name}.o{index}', *shapes.at(centre, where)) + ' fixed', f'circle {name}.c{index} {name}.o{index} {new!r}']
        else:
            out += [f'circle {name}.c{index} {centre} {new!r}', f'dim offset {n} {name}.c{index} {size}',
                    f'offsetof {name} {size} {sign:g} open {n} {name}.c{index} +']
    if not chain:
        return out
    # each edge of the chain with its ends named as the solver knows them: joined points by one name, and an end cut back by a fillet or a
    # chamfer of the chain at that corner's own point (f1.t1)
    cut = {(edge, corner): end for corner, ends in trims for edge, end in ends.items()}
    rows = []
    for n, g in chain:
        a, b = (shapes.same(end) for end in (g[1:3] if g[0] == 'line' else g[2:4]))
        rows.append([n, g[0], None if g[0] == 'line' else shapes.same(g[1]), cut.get((n, a), a), cut.get((n, b), b), bool(g[0] == 'arc' and g[4])])
    _turn_smoothly(rows, shapes, where)
    # the way each edge is run along the chain: (start, end) point names
    ends = [[row[3], row[4]] for row in rows]
    runs = []
    for i, (a, b) in enumerate(ends):
        if i + 1 < len(ends):
            nxt = ends[i + 1]
            runs.append((a, b) if b in nxt else (b, a) if a in nxt else (a, b))
        else:
            prev = runs[-1][1] if runs else None
            runs.append((a, b) if a == prev or prev is None else (b, a))
    for i in range(len(runs) - 1):
        if runs[i][1] != runs[i + 1][0]:
            between = next((key for key in shapes.corners if all(edge in _rounded_pair(shapes, key, where) for edge in (rows[i][0], rows[i + 1][0]))), '')
            raise SketchError(f'{where}: {rows[i][0]} and {rows[i + 1][0]} do not share an end: list a chain of edges in order'
                              + (f' ({rows[i][0]} {between} {rows[i + 1][0]})' if between else ''))
    closed = len(runs) > 1 and runs[-1][1] == runs[0][0]
    spot = lambda n: shapes.at(n, where)
    forward = [run == (row[3], row[4]) for run, row in zip(runs, rows)]
    spans = [('line', spot(a), spot(b)) if row[1] == 'line' else ('arc', spot(row[2]), spot(a), spot(b), (not row[5]) == ahead)
             for row, (a, b), ahead in zip(rows, runs, forward)]
    s = sign * d
    if closed:       # positive is outward: the left of a counter-clockwise loop is inside
        polygon = [spot(a) for a, _ in runs]
        area = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(polygon, polygon[1:] + polygon[:1]))
        if len(polygon) <= 2:      # two arcs: their middles say which way round
            area = sum((1 if span[4] else -1) for span in spans if span[0] == 'arc')
        if area > 0:
            s = -s
    count = len(rows)
    # A chain whose every point is fixed (a face's outline brought in, linked to the solid) gives a copy that is fixed too: it is written out
    # again from the chain and the distance at every solve, so it still follows both. Held by rules instead, a copy of a chain with tangent
    # joins (a rounded rectangle) could slide at every join, where the line copy only touches the arc copy (sketch pass 7: 8 degrees free and
    # its rules flagged as repeating each other)
    fixed = {shapes.same(p) for p in getattr(shapes, 'fixed', ())}
    rigid = not free and all(p in fixed for row in rows for p in row[2:5] if p)
    joints, bad, limit = chain_offset(spans, closed, s)
    if bad is not None and free:      # these copies stay where they land, so this is their real size; the others are judged once solved
        raise SketchError(f'{where}: {too_far(d, limit, f"the copy of {rows[bad][0]} would turn inside out")}')
    labels = [f'{name}.q{j}' for j in range(len(joints))]
    out += [_point_text(label, *p) + (' fixed' if free or rigid else '') for label, p in zip(labels, joints)]
    if info is not None and not closed:
        info['ends'] = (runs[0][0], runs[-1][1], labels[0], labels[-1])
    # Held by rules: where a line runs into an arc tangentially, the line copy only touches the arc copy, so their rules do not say where
    # along the touch the corner is (it slid; the rules repeated each other). The copy's corner is held on the arc's radius through the
    # original corner instead (a construction line NAME.nJ), and the line copy's rules that this now repeats are left out. Two arcs that
    # meet tangentially are the same: one of them takes its size through the corner they share (`sized`: one size for each run of such arcs).
    pinned, sized = {}, list(range(count))
    if not free and not rigid:
        for j in range(0 if closed else 1, count):
            before, after = (j - 1) % count, j % count
            kinds = (rows[before][1], rows[after][1])
            if 'arc' not in kinds or before == after:
                continue
            p = spot(runs[after][0])
            away = [_unit(p[0] - spot(rows[i][2])[0], p[1] - spot(rows[i][2])[1]) for i in (before, after) if rows[i][1] == 'arc']
            if 'line' in kinds:
                la, lb = (spot(q) for q in runs[before if kinds[0] == 'line' else after])
                t = _unit(lb[0] - la[0], lb[1] - la[1])
                touching = abs(t[0] * away[0][0] + t[1] * away[0][1]) < 1e-6      # the line is square to the radius there: they touch
            else:
                touching = abs(away[0][0] * away[1][1] - away[0][1] * away[1][0]) < 1e-6
                if touching:
                    old, new = sized[after], sized[before]
                    sized = [new if group == old else group for group in sized]
            if touching or any(rows[i][0] in shapes.corners and rows[i][1] == 'arc' for i in (before, after)):      # a fillet always touches its edges
                pinned[j] = (rows[before if kinds[0] == 'arc' else after][2], runs[after][0])
        for j, (centre, corner) in pinned.items():
            out += [f'line {name}.n{j} {centre} {corner}', f'online {labels[j]} {name}.n{j}']
        # an open chain's two ends sat anywhere along their copies: each is held square across from the original end (as in SolidWorks)
        ends = []
        if not closed:
            for j, i, base in ((0, 0, runs[0][0]), (count, count - 1, runs[-1][1])):
                if rows[i][1] == 'line':
                    out += [f'line {name}.n{j} {base} {labels[j]}', f'perpendicular {name}.n{j} {rows[i][0]}']
                else:
                    out += [f'line {name}.n{j} {rows[i][2]} {base}', f'online {labels[j]} {name}.n{j}']
                ends.append(j)
        if pinned or ends:
            out.append('construction ' + ' '.join(f'{name}.n{j}' for j in [*pinned, *ends]))
    told = set()
    for i, (n, kind, centre, _, _, clockwise) in enumerate(rows):
        a, b = labels[i], labels[(i + 1) % len(labels)] if closed else labels[i + 1]
        edge = f'{name}.e{i + 1}'
        if kind == 'line':
            ends_held = sum(1 for j in (i, (i + 1) % count if closed else i + 1) if j in pinned)
            held_by = [] if free or rigid else [f'parallel {n} {edge}', f'dim between {n} {edge} {size}'][:max(0, 2 - ends_held)]
            out += [f'line {edge} {a} {b}'] + held_by
        else:
            cw = clockwise if forward[i] else not clockwise
            if free:
                spot_of, centre = spot(centre), f'{name}.o{i + 1}'
                out.append(_point_text(centre, *spot_of) + ' fixed')
            own_size = not free and not rigid and sized[i] not in told
            told.add(sized[i])
            out += [f'arc {edge} {centre} {a} {b}' + (' cw' if cw else '')] + ([f'dim offset {n} {edge} {size}'] if own_size else [])
    if not free:      # what check_offsets compares once the sketch is solved; it also says which side the copy is held on
        out.append(f'offsetof {name} {size} {1 if s > 0 else -1} {"closed" if closed else "open"} '
                   + ' '.join(f'{row[0]} {name}.e{i + 1} {"+" if ahead else "-"}' for i, (row, ahead) in enumerate(zip(rows, forward))))
    return out


def _rounded_pair(shapes, name, where):
    """The two edges a fillet or chamfer cuts back (none when it rounds no corner of two lines or arcs)."""
    try:
        return list(shapes.corner(name, where)[2])
    except SketchError:
        return []


def _turn_smoothly(rows, shapes, where):
    """An arc held tangent to a neighbour of the chain turns the way that makes the joint smooth, however it was written (as _smooth_arcs does
    after the solve): its copy is larger or smaller by the way it turns."""
    from mtstudio.kernel.sketch import _leaving
    tangents = getattr(shapes, 'tangents', set())
    for i, row in enumerate(rows):
        if row[1] != 'arc':
            continue
        beside = [rows[k % len(rows)] for k in (i - 1, i + 1) if len(rows) > 1 and frozenset((row[0], rows[k % len(rows)][0])) in tangents]
        joints = [(other, end) for other in beside for end in row[3:5] if end in other[3:5]]
        if not joints:
            continue
        points = {end: shapes.at(end, where) for one in [row, *beside] for end in one[2:5] if end}
        as_edge = lambda one, cw: {'kind': one[1], 'points': one[3:5], 'center': one[2], 'cw': cw}

        def cusps(cw):
            pairs = [(_leaving(as_edge(row, cw), end, points), _leaving(as_edge(other, other[5]), end, points)) for other, end in joints]
            return sum(a[0] * b[0] + a[1] * b[1] > 0.5 for a, b in pairs)
        if cusps(not row[5]) < cusps(row[5]):
            row[5] = not row[5]


def too_far(distance, limit, what):
    """What is said when a copy does not fit: how far was asked, what would happen, and how far it can go."""
    size = lambda value: f'{value * 1000:.4g} mm'
    return f'an offset of {size(distance)} is too far: {what}. ' + (f'Use less than {size(limit)}' if limit > 1e-9 else 'It does not fit at any distance on that side')


def _moved_chain(spans, closed, s, last):
    """The chain moved s to the left of the way it is run: (joints, carriers, the joint that no longer meets or None). `last` are the joints of
    a slightly smaller move (None: worked out from the chain itself), so a corner follows its own crossing as the distance grows."""
    def carrier(span):
        if span[0] == 'line':
            _, a, b = span
            t = _unit(b[0] - a[0], b[1] - a[1])
            return ('line', (a[0] - t[1] * s, a[1] + t[0] * s), t)
        _, c, a, _, ccw_run = span       # run counter-clockwise round its centre: its left is inward
        r = math.dist(c, a)
        return ('circle', c, r - s if ccw_run else r + s)

    def landed(i, which):
        """Where an end of edge i lands once moved s to its left."""
        p, car = spans[i][1 + which if spans[i][0] == 'line' else 2 + which], carriers[i]
        if car[0] == 'line':
            return (p[0] - car[2][1] * s, p[1] + car[2][0] * s)
        u = _unit(p[0] - car[1][0], p[1] - car[1][1])
        return (car[1][0] + u[0] * car[2], car[1][1] + u[1] * car[2])
    carriers = [carrier(span) for span in spans]
    count, joints, apart = len(spans), [], None
    for j in range(count + (0 if closed else 1)):
        if not closed and j in (0, count):
            joints.append(landed(0, 0) if j == 0 else landed(count - 1, 1))
            continue
        before, after = (j - 1) % count, j % count
        guess = landed(before, 1)
        near = last[j] if last else guess
        found = [] if any(c[0] == 'circle' and c[2] <= 0 for c in (carriers[before], carriers[after])) else _carrier_cross(carriers[before], carriers[after])
        if not found and apart is None and math.dist(guess, landed(after, 0)) > 1e-7:
            apart = j % count
        joints.append(min(found, key=lambda q: math.dist(q, near)) if found else guess)
    return joints, carriers, apart


def _turns(spans, joints):
    """How far each arc copy runs from joint to joint, the way its original does (None for a line)."""
    out = []
    for i, span in enumerate(spans):
        if span[0] == 'line':
            out.append(None)
            continue
        c, a, b = span[1], joints[i], joints[(i + 1) % len(joints)]
        turn = math.atan2(b[1] - c[1], b[0] - c[0]) - math.atan2(a[1] - c[1], a[0] - c[0])
        out.append((turn if span[4] else -turn) % (2 * math.pi))
    return out


def _inside_out(spans, closed, s, last, turned):
    """(the first edge whose copy runs the other way round or has shrunk to nothing, or None; the joints; the arcs' turns)."""
    joints, carriers, apart = _moved_chain(spans, closed, s, last)
    turns = _turns(spans, joints)
    for i, (span, car) in enumerate(zip(spans, carriers)):
        if span[0] == 'line':
            a, b = joints[i], joints[(i + 1) % len(joints)]
            if (b[0] - a[0]) * car[2][0] + (b[1] - a[1]) * car[2][1] <= 1e-9:
                return i, joints, turns
        elif car[2] <= 1e-9 or (turned and abs(turns[i] - turned[i]) > math.pi):
            return i, joints, turns
    return apart, joints, turns


def _copy_crosses(spans, joints, closed):
    """The number of an edge of the copy that runs through another one it does not meet (a narrow neck offset past its middle), or None."""
    runs = []
    for i, span in enumerate(spans):
        a, b = joints[i], joints[(i + 1) % len(joints)]
        if span[0] == 'line':
            runs.append([a, b])
            continue
        c, r, turn = span[1], math.dist(span[1], a), _turns(spans, joints)[i]
        start, steps = math.atan2(a[1] - c[1], a[0] - c[0]), max(2, int(turn / 0.1))
        runs.append([a] + [(c[0] + r * math.cos(start + (turn if span[4] else -turn) * k / steps), c[1] + r * math.sin(start + (turn if span[4] else -turn) * k / steps))
                           for k in range(1, steps)] + [b])
    def apart(p, q, v, w):      # v and w both clear of the line p-q, on the same side of it (a touch counts as meeting)
        length = math.dist(p, q) or 1e-15
        first, second = (((q[0] - p[0]) * (z[1] - p[1]) - (q[1] - p[1]) * (z[0] - p[0])) / length for z in (v, w))
        return min(abs(first), abs(second)) > 1e-9 and first * second > 0
    pieces = [(i, p, q) for i, run in enumerate(runs) for p, q in zip(run, run[1:])]
    for k, (i, p, q) in enumerate(pieces):
        for m in range(k + 2, len(pieces)):
            _, v, w = pieces[m]
            if closed and k == 0 and m == len(pieces) - 1:      # the last piece ends where the first starts
                continue
            if max(p[0], q[0]) < min(v[0], w[0]) or max(v[0], w[0]) < min(p[0], q[0]) or max(p[1], q[1]) < min(v[1], w[1]) or max(v[1], w[1]) < min(p[1], q[1]):
                continue
            if not apart(p, q, v, w) and not apart(v, w, p, q):
                return i
    return None


def chain_offset(spans, closed, s, steps=24):
    """A chain of lines and arcs moved s to its left: (the copy's corners, the edge that does not fit or None, the largest distance that fits).
    `spans` are ('line', start, end) and ('arc', centre, start, end, runs counter-clockwise), each the way it is run. The move is followed from
    nothing to s, so an edge that shrinks to nothing on the way is found however far past it s goes."""
    if len(spans) == 1 and spans[0][0] == 'line':
        return _moved_chain(spans, closed, s, None)[0], None, abs(s)
    good, last, turned, bad = 0.0, None, None, None
    for k in range(1, steps + 1):
        bad, joints, turns = _inside_out(spans, closed, s * k / steps, last, turned)
        if bad is not None:
            break
        good, last, turned = k / steps, joints, turns
    if bad is not None:
        low, high = good, k / steps
        for _ in range(50):
            middle = (low + high) / 2
            if _inside_out(spans, closed, s * middle, last, turned)[0] is None:
                low = middle
            else:
                high = middle
        good = low
    top = _moved_chain(spans, closed, s * good, last)[0] if bad is not None else last
    crossing = None if not top or _copy_crosses(spans, _moved_chain(spans, closed, 0.0, None)[0], closed) is not None else _copy_crosses(spans, top, closed)
    if crossing is not None:      # narrower still: the copy runs through itself before any edge is used up
        bad, low, high = crossing, 0.0, good
        for _ in range(40):
            middle = (low + high) / 2
            if _copy_crosses(spans, _moved_chain(spans, closed, s * middle, None)[0], closed) is None:
                low = middle
            else:
                high = middle
        good = low
    if bad is None:
        return last, None, abs(s)
    return _moved_chain(spans, closed, s, None)[0], bad, abs(s) * good


def check_offsets(sketch, points, radii, dimensions):
    """After the solve: every offset copy must be its original moved, not turned inside out (audit SK-037: a wall wider than half the part gave
    a solid of the wrong size and said nothing). Uses the solved originals and the distance itself, so it also explains a sketch that could
    not be solved for that reason."""
    from mtstudio.kernel.sketch import _value
    names = sketch.get('aliases', {})
    at = lambda name: points[names.get(name, name)]
    for row in sketch.get('offsets', []):
        d, originals = abs(_value(row['value'], dimensions, row['where'])), [sketch['edges'][source] for source, _, _ in row['edges']]
        if originals[0]['kind'] == 'circle':
            r = radii.get(originals[0]['name'], originals[0]['radius'])
            if row['side'] < 0 and r - d <= 1e-9:
                raise SketchError(f"{row['where']}: {too_far(d, r, 'circle ' + originals[0]['name'] + ' would shrink to nothing')}")
            continue
        spans = []
        for edge, (_, _, ahead) in zip(originals, row['edges']):
            a, b = (at(name) for name in (edge['points'] if ahead else edge['points'][::-1]))
            spans.append(('line', a, b) if edge['kind'] in ('line', 'axis') else ('arc', at(edge['center']), a, b, (not edge['cw']) == ahead))
        kept = [i for i, span in enumerate(spans) if span[0] == 'arc' or math.dist(span[1], span[2]) > 1e-9]      # two fillets can use a line up
        spans, originals = [spans[i] for i in kept], [originals[i] for i in kept]
        _, bad, limit = chain_offset(spans, row['closed'], row['side'] * d)
        if bad is not None:
            raise SketchError(f"{row['where']}: {too_far(d, limit, 'the copy of ' + originals[bad]['name'] + ' would turn inside out')}")


def _measure(tokens, where, shapes):
    """divide NAME E every L (AutoCAD's MEASURE): points every L along E from its start, as many as fit (the last piece may be shorter)."""
    name, edge = tokens[1], tokens[2]
    if edge not in shapes.edges:
        raise SketchError(f'{where}: there is no edge {edge}')
    step = abs(shapes.length(tokens[4], where, 0.01))
    if step <= 0:
        raise SketchError(f'{where}: the spacing must not be zero')
    kind = shapes.edges[edge][0]
    spots = ([tuple(p) for p in shapes.along(edge, [k / 400 for k in range(401)], where)] if kind in ('line', 'arc', 'circle')
             else [tuple(p) for p in shapes.curve_points(edge, where)])
    lengths = [0.0]
    for a, b in zip(spots, spots[1:]):
        lengths.append(lengths[-1] + math.dist(a, b))
    count = int(lengths[-1] / step + 1e-9)
    if lengths[-1] - count * step < 1e-9 * max(1.0, lengths[-1]) and kind != 'circle':
        count -= 1                                  # a spacing that divides the length exactly ends on the edge's end: no point there
    if not 1 <= count <= 500:
        raise SketchError(f'{where}: {edge} is {lengths[-1] * 1000:.4g} mm long: a spacing of {step * 1000:g} mm gives {count} points '
                          '(1 to 500 are allowed)')
    out = []
    for i in range(1, count + 1):
        target, k = step * i, 1
        if kind in ('line', 'arc', 'circle'):
            out += [_point_text(f'{name}.q{i}', *shapes.along(edge, [target / lengths[-1]], where)[0]),
                    f'along {name}.q{i} {edge} {target / lengths[-1]!r}']
            continue
        while k < len(lengths) - 1 and lengths[k] < target:
            k += 1
        t = (target - lengths[k - 1]) / ((lengths[k] - lengths[k - 1]) or 1)
        out.append(_point_text(f'{name}.q{i}', *[spots[k - 1][j] + (spots[k][j] - spots[k - 1][j]) * t for j in range(2)]) + ' fixed')
    return out


def divide(tokens, where, shapes):
    if len(tokens) == 5 and tokens[3] == 'every':
        return _measure(tokens, where, shapes)
    if len(tokens) != 4:
        raise SketchError(f'{where}: write divide NAME E N, or divide NAME E every L')
    name, edge = tokens[1], tokens[2]
    try:
        count = int(tokens[3])
    except ValueError:
        raise SketchError(f'{where}: {tokens[3]!r} is not a whole number of pieces') from None
    if not 2 <= count <= 500:
        raise SketchError(f'{where}: divide a curve into 2 to 500 pieces')
    if edge not in shapes.edges:
        raise SketchError(f'{where}: there is no edge {edge}')
    kind = shapes.edges[edge][0]
    if kind in ('line', 'arc', 'circle'):
        spots = shapes.along(edge, [i / count for i in range(0 if kind == 'circle' else 1, count)], where)
        first = 0 if kind == 'circle' else 1
        out = []
        for i, p in enumerate(spots, first):
            out += [_point_text(f'{name}.q{i}', *p), f'along {name}.q{i} {edge} {i / count!r}']
        return out
    spots = shapes.curve_points(edge, where)
    lengths = [0.0]
    for a, b in zip(spots, spots[1:]):
        lengths.append(lengths[-1] + math.dist(a, b))
    out = []
    for i in range(1, count):
        target, k = lengths[-1] * i / count, 1
        while k < len(lengths) - 1 and lengths[k] < target:
            k += 1
        t = (target - lengths[k - 1]) / ((lengths[k] - lengths[k - 1]) or 1)
        p = [spots[k - 1][j] + (spots[k][j] - spots[k - 1][j]) * t for j in range(2)]
        out.append(_point_text(f'{name}.q{i}', *p) + ' fixed')
    return out


def _options(tokens, words, where):
    """Trailing `word VALUE` pairs (P15: tol T, unit U) taken off the end of a statement: (the tokens before them, {word: value})."""
    found = {}
    while len(tokens) > 2 and tokens[-2] in words and tokens[-2] not in found:
        found[tokens[-2]], tokens = tokens[-1], tokens[:-2]
    return tokens, found


def spline_gap(runs, spots):
    """How far the points `spots` lie, at most, from the fit-point splines through each run of points in `runs` (sketch u, v)."""
    from OCP.GeomAPI import GeomAPI_ProjectPointOnCurve
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.sketch import _spline_curve
    curves = [_spline_curve([(p[0], p[1], 0.0) for p in run], False) for run in runs if len(run) >= 2]
    worst = 0.0
    for p in spots:
        best = math.inf
        for curve in curves:
            projection = GeomAPI_ProjectPointOnCurve(gp_Pnt(p[0], p[1], 0.0), curve)
            if projection.NbPoints():
                best = min(best, projection.LowerDistance())
        worst = max(worst, best if math.isfinite(best) else 0.0)
    return worst


def fitted_count(start, tolerance, runs_of, cap, where):
    """The fewest steps (start, doubled) whose fit-point splines follow the curve within `tolerance`: the splines through `count` steps
    are checked against the points halfway between them (those of 2 * count). runs_of(count) -> (runs of points, all points)."""
    count = start
    while True:
        runs, _ = runs_of(count)
        _, finer = runs_of(2 * count)
        if spline_gap(runs, finer[1::2]) <= tolerance:
            return count
        if 2 * count > cap:
            raise SketchError(f'{where}: the curve cannot be followed within {tolerance:g} m with at most {cap} steps: give a larger tol')
        count *= 2


ANGLE_VARIABLE_UNITS = {'deg': math.pi / 180.0, 'rad': 1.0}


def equation(tokens, where, shapes):
    from mtstudio.kernel.sketch import LENGTH_UNITS, _number
    from mtstudio.kernel.sketch_more import expression
    construction = tokens[-1] == 'construction'
    if construction:
        tokens = tokens[:-1]
    tokens, options = _options(tokens, ('tol', 'unit'), where)     # P15: tol T (fit tolerance: N is then the fewest steps), unit U
    if len(tokens) == 6:      # the explicit form y(x): x runs from X0 to X1
        tokens = [*tokens[:5], '"t"', tokens[5]]
        fy_variable = 'x'
    else:
        fy_variable = 't'
    usage = f'{where}: write equation NAME T0 T1 N "x(t)" "y(t)", or equation NAME X0 X1 N "y(x)", then [tol T] [unit U] [construction]'
    if len(tokens) != 7:
        raise SketchError(usage)
    unit = options.get('unit', 'm')
    if unit not in LENGTH_UNITS and unit not in ANGLE_VARIABLE_UNITS:
        raise SketchError(f'{where}: unit is a length unit (mm, cm, m, in, ft: the formulas give that unit) or deg | rad (T0, T1 are angles)')
    name = tokens[1]
    t0, t1 = _number(tokens[2], where, None), _number(tokens[3], where, None)
    scale = LENGTH_UNITS.get(unit, 1.0)        # the formulas' results (and the explicit form's x) are in this unit
    if unit in ANGLE_VARIABLE_UNITS:           # T0, T1 in degrees: t reaches the formulas in radians
        t0, t1 = t0 * ANGLE_VARIABLE_UNITS[unit], t1 * ANGLE_VARIABLE_UNITS[unit]
    try:
        count = int(tokens[4])
    except ValueError:
        raise SketchError(f'{where}: {tokens[4]!r} is not a whole number of steps') from None
    if not 2 <= count <= 400 or t0 == t1:
        raise SketchError(f'{where}: use 2 to 400 steps over a range of t that is not empty')
    fx, fy = expression(tokens[5], where), expression(tokens[6], where, fy_variable)

    def spots_of(steps):
        return [(fx(t0 + (t1 - t0) * i / steps) * scale, fy(t0 + (t1 - t0) * i / steps) * scale) for i in range(steps + 1)]
    if 'tol' in options:
        tolerance = abs(_number(options['tol'], where))
        if tolerance <= 0:
            raise SketchError(f'{where}: tol is the largest gap allowed between the curve and its spline: more than 0')
        count = fitted_count(count, tolerance, lambda steps: ([spots_of(steps)], spots_of(steps)), 400, where)
    spots = spots_of(count)
    closed = math.dist(spots[0], spots[-1]) < 1e-9
    if closed:
        spots = spots[:-1]
    labels = [f'{name}.q{i}' for i in range(len(spots))]
    out = [_point_text(label, *p) + ' fixed' for label, p in zip(labels, spots)]
    return out + [f'spline {name} ' + ' '.join(labels + ([labels[0]] if closed else []))] + ([f'construction {name}'] if construction else [])


def aerofoil(tokens, where, shapes):
    from mtstudio.kernel.sketch_more import naca_points
    usage = f'{where}: write aerofoil NAME P CODE CHORD [D] [flip] [pivot F] [tol T] (a NACA 4- or 5-digit code, the leading edge at P)'
    if len(tokens) < 5:
        raise SketchError(usage)
    name, anchor, code, chord = tokens[1:5]
    rest, turn_token, flip, pivot, tolerance = tokens[5:], None, False, 0.0, None
    if rest and rest[0] not in ('flip', 'pivot', 'tol'):
        turn_token, rest = rest[0], rest[1:]
    while rest:      # flip: the section upside down (camber below the chord); pivot F: P is the point F of the chord back, the section turns about it
        if rest[0] == 'flip':
            flip, rest = True, rest[1:]
        elif rest[0] == 'tol' and len(rest) > 1:      # P15: the fewest points whose splines follow the true section within T
            from mtstudio.kernel.sketch import _number
            tolerance, rest = abs(_number(rest[1], where)), rest[2:]
            if tolerance <= 0:
                raise SketchError(f'{where}: tol is the largest gap allowed between the section and its splines: more than 0')
        elif rest[0] == 'pivot' and len(rest) > 1:
            from mtstudio.kernel.sketch import _number
            pivot, rest = _number(rest[1], where, None), rest[2:]
            if not 0 <= pivot <= 1:
                raise SketchError(f'{where}: the pivot is a fraction of the chord from the leading edge: 0 to 1 (0.25 is the quarter chord)')
        else:
            raise SketchError(usage)
    p = shapes.at(anchor, where)
    length = abs(shapes.length(chord, where, 0.1))
    turn = shapes.angle(turn_token, where) if turn_token is not None else 0.0
    cos, sin = math.cos(turn), math.sin(turn)
    digits, count = code.upper().replace('NACA', ''), 40
    if tolerance is not None:      # each surface is a spline from the trailing edge to the leading edge: points 0..n and n..2n
        def runs_of(steps):
            spots = naca_points(digits, length, steps)
            return [spots[:steps + 1], spots[steps:]], spots
        count = fitted_count(10, tolerance, runs_of, 640, where)
    section = [(u - pivot * length, -v if flip else v) for u, v in naca_points(digits, length, count)]
    if flip:      # mirrored, the outline runs the other way round: keep it upper (now lower) surface first as before
        section = section[::-1]
    spots = [(p[0] + u * cos - v * sin, p[1] + u * sin + v * cos) for u, v in section]
    spots = spots[:-1]       # the trailing edge is written once
    nose = (p[0] - pivot * length * cos, p[1] - pivot * length * sin)
    lead = min(range(len(spots)), key=lambda i: math.dist(spots[i], nose))
    labels = [f'{name}.q{i}' for i in range(len(spots))]
    out = [_point_text(label, *s) + ' fixed' for label, s in zip(labels, spots)]
    if not pivot:      # the leading edge is P itself
        labels[lead] = anchor
        out = [row for i, row in enumerate(out) if i != lead]
    return out + [f'spline {name}.u ' + ' '.join(labels[:lead + 1]), f'spline {name}.l ' + ' '.join(labels[lead:] + [labels[0]])]


def end_derivatives(shapes, name, end, where, order):
    """The derivatives (1 to `order`) of edge `name` by arc length at its end `end`, the arc length running from that end into the edge:
    exact for lines and arcs, fitted to dense samples for splines, bsplines and conics. [(du, dv), ...]."""
    inward = shapes.leaving(name, end, where)
    row = shapes.edges[name]
    p = shapes.at(end, where)
    if row[0] == 'line':
        return [inward] + [(0.0, 0.0)] * (order - 1)
    if row[0] == 'arc':      # C(s) - c = (p - c) e^(i sigma s / r): the k-th derivative is (p - c) (i sigma / r)^k
        c = shapes.at(row[1], where)
        x, y = p[0] - c[0], p[1] - c[1]
        r = math.hypot(x, y)
        sigma = 1.0 if x * inward[1] - y * inward[0] > 0 else -1.0
        factor = complex(0.0, sigma / r)
        return [((complex(x, y) * factor ** k).real, (complex(x, y) * factor ** k).imag) for k in range(1, order + 1)]
    import numpy as np
    if row[1] == 'spline':
        from mtstudio.kernel.sketch import _spline_curve
        curve = _spline_curve([(*shapes.at(n, where), 0.0) for n in row[2]], row[2][0] == row[2][-1] and len(row[2]) > 3)
        first, last = curve.FirstParameter(), curve.LastParameter()
        spots = [(q.X(), q.Y()) for q in (curve.Value(first + (last - first) * i / 4000) for i in range(4001))]
    else:
        spots = [tuple(q) for q in shapes.curve_points(name, where)]
    if math.dist(spots[-1], p) < math.dist(spots[0], p):
        spots = spots[::-1]
    lengths = [0.0]
    for a, b in zip(spots, spots[1:]):
        lengths.append(lengths[-1] + math.dist(a, b))
    reach = lengths[-1] * 0.25
    keep = [i for i, s in enumerate(lengths) if s <= reach]
    if len(keep) < 12:
        keep = list(range(min(len(spots), 12)))
    s = np.array([lengths[i] for i in keep]) / reach
    out = []
    for axis in range(2):
        poly = np.polynomial.Polynomial.fit(s, [spots[i][axis] for i in keep], min(7, len(keep) - 1), domain=[0, 1], window=[0, 1])
        out.append([float(poly.deriv(k)(0.0)) / reach ** k for k in range(1, order + 1)])
    return list(zip(out[0], out[1]))


def bezier_end(p, derivatives, degree, scale):
    """The first len(derivatives) + 1 poles of a Bezier span of `degree` leaving p with the given derivatives by arc length, run at
    speed `scale` (the span's parameter 0..1 covers about `scale` of length; negative: the other way along the arc length)."""
    poles = [tuple(p)]
    falling = 1.0
    for k, d in enumerate(derivatives, 1):
        falling *= degree - k + 1           # d! / (d - k)!
        diff = [scale ** k * c / falling for c in d]    # the k-th forward difference of the poles
        pole = [diff[j] - sum((-1) ** (k - i) * math.comb(k, i) * poles[i][j] for i in range(k)) for j in range(2)]
        poles.append(tuple(pole))
    return poles


def blend(tokens, where, shapes):
    if len(tokens) not in (4, 5) or (len(tokens) == 5 and tokens[4] not in ('g2', 'g3', 'g4')):
        raise SketchError(f'{where}: write blend NAME E F [g2 | g3 | g4]')
    name, first, second = tokens[1:4]
    level = tokens[4] if len(tokens) == 5 else 'g1'
    g2 = level == 'g2'
    options = [(a, b) for a in shapes.ends(first, where) for b in shapes.ends(second, where)]
    a, b = min(options, key=lambda pair: math.dist(shapes.at(pair[0], where), shapes.at(pair[1], where)))
    pa, pb = shapes.at(a, where), shapes.at(b, where)
    gap = math.dist(pa, pb)
    if gap < 1e-9:
        raise SketchError(f'{where}: {first} and {second} already meet: there is no gap to blend')
    if level in ('g3', 'g4'):      # P15: one Bezier span whose poles carry each end's derivatives on, up to the third (g3) or fourth (g4)
        order = 3 if level == 'g3' else 4
        degree = 2 * order + 1
        near = bezier_end(pa, end_derivatives(shapes, first, a, where, order), degree, -gap)       # the arc length runs into the edge: the span runs out of it
        far = bezier_end(pb, end_derivatives(shapes, second, b, where, order), degree, -gap)
        poles = near + far[::-1]
        inner = [f'{name}.b{i}' for i in range(1, len(poles) - 1)]
        out = [_point_text(label, *q) for label, q in zip(inner, poles[1:-1])]
        out.append(f'bspline {name} degree {degree} {a} ' + ' '.join(inner) + f' {b}')
        return out + [f'curvature {first} {name}', f'curvature {name} {second}']
    ta, tb = shapes.leaving(first, a, where), shapes.leaving(second, b, where)
    ta, tb = (-ta[0], -ta[1]), (-tb[0], -tb[1])       # on past each end, into the gap
    reach = gap / 3
    if g2:
        poles = [pa, (pa[0] + ta[0] * reach * 0.6, pa[1] + ta[1] * reach * 0.6), (pa[0] + ta[0] * reach * 1.2, pa[1] + ta[1] * reach * 1.2),
                 (pb[0] + tb[0] * reach * 1.2, pb[1] + tb[1] * reach * 1.2), (pb[0] + tb[0] * reach * 0.6, pb[1] + tb[1] * reach * 0.6), pb]
    else:
        poles = [pa, (pa[0] + ta[0] * reach, pa[1] + ta[1] * reach), (pb[0] + tb[0] * reach, pb[1] + tb[1] * reach), pb]
    inner = [f'{name}.b{i}' for i in range(1, len(poles) - 1)]
    out = [_point_text(label, *p) for label, p in zip(inner, poles[1:-1])]
    out.append(f'bspline {name} degree {5 if g2 else 3} {a} ' + ' '.join(inner) + f' {b}')
    rule = 'curvature' if g2 else 'smooth'
    return out + [f'{rule} {first} {name}', f'{rule} {name} {second}']
