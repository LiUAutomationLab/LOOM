"""Swept flange: a sheet-metal flange run along a CURVED edge of a sheet (the straight-edge flanges are in geometry_sheet).

The profile is drawn the way a contour flange's is: a polyline of the flange's centre line in the plane square to the edge where the edge starts
(first corner on the sheet's mid-plane at the edge, each later corner the virtual sharp of the next bend, the last the tip of the flange). Every
corner becomes a bend of the bend radius; the section (two arcs and the straight parts between them, one sheet thickness thick) is swept along
the edge with the sheet's face normal held fixed, so the offset from the edge stays the same all the way along a curve that lies flat in the sheet.

The flat pattern lays each swept flange out as the blank a curved flange is formed from: the edge moved out by the flange's developed length
(geometry_sheet.unfold). The ordinary Edge flange and Hem use the same sweep on a curved edge (geometry_sheet_curved).
"""
import math

TOLERANCE = 1e-9
FLUSH_SQUARE = 0.5      # |cos| of the angle between the web's end edge and the path above which the end is cut square to the path (60 degrees)
FLUSH_OVERHANG = 5e-6      # metres: a flange cut flush with the web's end edge runs this far past it, so their faces are never exactly one (Open CASCADE refuses some such unions)
PIPE_TOLERANCE = 1e-6      # metres: how closely the pipe shell fits its faces (Open CASCADE's default is 1e-4)
SAMPLES = 120         # points the edge is carried as (it is rebuilt as a spline through them)
OVERLAP = 1.0          # the section starts this many sheet thicknesses inside the sheet, so the union is made across material, not across touching faces


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _add(*vectors):
    return [sum(v[i] for v in vectors) for i in range(3)]


def _mul(k, v):
    return [k * x for x in v]


def _sub(a, b):
    return [x - y for x, y in zip(a, b)]


def _unit(v):
    length = math.sqrt(_dot(v, v))
    if length < TOLERANCE:
        raise ValueError('Zero length direction')
    return [x / length for x in v]


# ---------------------------------------------------------------- the edge
def _ends(edge):
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    curve = BRepAdaptor_Curve(edge)
    a, b = curve.Value(curve.FirstParameter()), curve.Value(curve.LastParameter())
    return [a.X(), a.Y(), a.Z()], [b.X(), b.Y(), b.Z()]


def _samples(edge, count):
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    curve = BRepAdaptor_Curve(edge)
    first, last = curve.FirstParameter(), curve.LastParameter()
    out = []
    for index in range(count + 1):
        p = curve.Value(first + (last - first) * index / count)
        out.append([p.X(), p.Y(), p.Z()])
    return out


def _straight(points, tolerance=1e-6):
    """Do the points lie on the line through the first and last (within `tolerance`)?"""
    a, b = points[0], points[-1]
    along = _sub(b, a)
    size = _dot(along, along)
    if size < TOLERANCE:
        return False
    for p in points[1:-1]:
        u = _dot(_sub(p, a), along) / size
        off = _sub(_sub(p, a), _mul(u, along))
        if math.sqrt(_dot(off, off)) > tolerance:
            return False
    return True


def edge_chain(shape, points, thickness, facings=None, station_point=None, closed=False, normal=None):
    """(segments, o at the start, n, station) of the sheet edges nearest `points`, joined end to end into one path. segments is a list of
    {'points': [...], 'line': is it straight}, in the direction the path runs. o is the outward direction of the sheet at the start of the path,
    n the outward normal of the broad face the edges are on (the flange is drawn from that face's edge; its mid-plane is half a thickness below).
    station = (tangent, o, mid-plane point) where the profile is drawn: the plane square to the path there. At least one edge must be curved
    (the straight-edge flanges do a straight run); the others may be straight, as where a curved edge runs on into a straight one.
    closed: the picked edges may form a closed loop (the rim of a cut-out), which then starts at the first pick's edge.
    normal: the sheet's normal; given, the edges may all be straight (a square cut-out's rim), their broad face the one square to it."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.GeomAbs import GeomAbs_Line
    from OCP.TopAbs import TopAbs_IN
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_kernel import _face_normal, _nearest_edges, _unique_edges
    from mtstudio.kernel.geometry_sheet import _faces_of_edge
    edges = _unique_edges(shape)
    if normal is None and all(BRepAdaptor_Curve(edge).GetType() == GeomAbs_Line for edge in edges):
        raise ValueError('This sheet has no curved edge: use an Edge flange for a straight one')

    def runs_through(edge):      # a seam or corner edge across the thickness: never an edge a flange runs along
        a, b = _ends(edge)
        return BRepAdaptor_Curve(edge).GetType() == GeomAbs_Line and abs(math.dist(a, b) - thickness) <= 0.01 * thickness
    edges = [edge for edge in edges if not runs_through(edge)]
    facings = facings or [None] * len(points)
    picked = []
    for point, way in zip(points, facings):
        found = _nearest_edges(shape, edges, [point], [way] if way else None)
        if len(found) != 1:
            where = ', '.join(f'{c * 1000:g}' for c in point)
            raise ValueError(f'The point ({where}) mm is at a corner where {len(found)} edges meet: put it along the edge, away from its ends')
        if not any(found[0].IsSame(other) for other in picked):
            picked.append(found[0])
    n = None
    for edge in picked:
        if BRepAdaptor_Curve(edge).GetType() == GeomAbs_Line:
            continue
        normals = [normal for normal in (_face_normal(face) for face in _faces_of_edge(shape, edge)) if normal is not None]
        if len(normals) != 1:
            raise ValueError('A swept flange needs a curved edge between one flat broad face and the sheet end: that edge does not have exactly one flat face beside it')
        here_n = _unit(list(normals[0]))
        if n is not None and _dot(n, here_n) < 0.999:
            raise ValueError('The edges of a swept flange must all be on the same broad face of the sheet')
        n = here_n
    if n is None and normal is not None:      # straight edges only: the broad face is the one beside the first edge that is square to the sheet's normal
        normals = [list(v) for v in (_face_normal(face) for face in _faces_of_edge(shape, picked[0])) if v is not None]
        best = max(normals, key=lambda v: abs(_dot(_unit(v), normal)), default=None)
        if best is not None and abs(_dot(_unit(best), normal)) > 0.999:
            n = _unit(best)
    if n is None:
        raise ValueError('This sheet has no curved edge among the picks: use an Edge flange for straight edges')
    for edge in picked:      # a straight edge is on the broad face when one of its flat faces has that normal
        if BRepAdaptor_Curve(edge).GetType() == GeomAbs_Line and not any(
                normal is not None and _dot(n, _unit(list(normal))) > 0.999 for normal in (_face_normal(face) for face in _faces_of_edge(shape, edge))):
            raise ValueError('A straight edge of the swept flange is not on the same broad face as the curved one')
    # join the edges end to end: start from an end that no other picked edge touches
    gap = 1e-6 + 1e-3 * thickness
    ends = [_ends(edge) for edge in picked]

    def touching(point, skip):
        return [i for i in range(len(picked)) if i != skip and (math.dist(ends[i][0], point) < gap or math.dist(ends[i][1], point) < gap)]
    if len(picked) == 1:
        order = [(0, False)]
    else:
        free = [(i, side) for i in range(len(picked)) for side in (0, 1) if not touching(ends[i][side], i)]
        if not free and not closed:
            raise ValueError('The edges of a swept flange form a closed loop: leave one out so the flange has a start and an end')
        start, side = free[0] if free else (0, 0)
        order, used = [], set()
        current, reverse = start, side == 1
        while True:
            order.append((current, reverse))
            used.add(current)
            tail = ends[current][0] if reverse else ends[current][1]
            following = [i for i in touching(tail, current) if i not in used]
            if not following:
                break
            current = following[0]
            reverse = math.dist(ends[current][1], tail) < gap
        if len(used) != len(picked):
            raise ValueError('The edges of a swept flange must join end to end into one path: the picked edges do not')
    segments = []
    for index, reverse in order:
        line = BRepAdaptor_Curve(picked[index]).GetType() == GeomAbs_Line
        along = _samples(picked[index], 1 if line else SAMPLES)
        if not line and _straight(along):      # a spline that is a straight line (CATIA and the sketch writer both draw some so): swept as a line
            line, along = True, [along[0], along[-1]]
        segments.append({'points': along[::-1] if reverse else along, 'line': line})
    path = [p for segment in segments for p in segment['points']]
    if max(abs(_dot(_sub(p, path[0]), n)) for p in path) > 1e-6 + 1e-3 * thickness:
        raise ValueError('A swept flange needs edges that lie flat in the face of the sheet (curves in one plane)')
    tangent = _unit(_sub(segments[0]['points'][1], segments[0]['points'][0]))
    where = station_point if station_point is not None else points[0]
    best = None      # the point of the path nearest `where`: projected onto the segments between the samples
    chords = [(a, b, segment['line']) for segment in segments for a, b in zip(segment['points'], segment['points'][1:]) if math.dist(a, b) > 1e-12]
    for index, (a, b, _) in enumerate(chords):
        along = _sub(b, a)
        size = _dot(along, along)
        u = max(0.0, min(1.0, _dot(_sub(where, a), along) / size))
        foot = _add(a, _mul(u, along))
        distance = math.dist(foot, where)
        if best is None or distance < best[0] - 1e-15:
            best = (distance, foot, _unit(along), index, u)
    _, foot, here, index, u = best
    if not chords[index][2]:      # on a curved edge a chord's direction is the tangent half way along it: turned to the tangent at the foot
        following = index + 1 < len(chords) and not chords[index + 1][2]
        nearby = chords[index + 1] if following else chords[index - 1] if index > 0 and not chords[index - 1][2] else None
        if nearby is not None:      # the turn from one chord to the next, signed about n; from the one before, the other way
            other = _unit(_sub(nearby[1], nearby[0]))
            step = math.atan2(_dot(_cross(here, other), n), _dot(here, other)) * (1.0 if following else -1.0)
            turn = (u - 0.5) * step
            here = _unit(_add(_mul(math.cos(turn), here), _mul(math.sin(turn), _cross(n, here))))
    side = _unit(_cross(n, here))
    mid = _sub(foot, _mul(thickness / 2, n))        # on the mid-plane, under the edge where the profile is drawn

    def inside(offset):
        probe = _add(mid, _mul(offset, side))
        return BRepClass3d_SolidClassifier(shape, gp_Pnt(*probe), 1e-9).State() == TopAbs_IN
    step = 0.3 * thickness
    if inside(-step) and not inside(step):
        flow = 1.0
    elif inside(step) and not inside(-step):
        flow = -1.0
    else:
        raise ValueError('Could not tell which way the sheet runs from that edge: pick a point on the edge of the sheet itself')
    o = _mul(flow, _unit(_cross(n, tangent)))      # the path runs round the sheet with the sheet on the same side of its direction all the way along
    return segments, o, n, (here, _mul(flow, side), mid)


def flush_ends(shape, segments, n, thickness):
    """For each end of the path, (point, normal) of the plane the flange is cut off by when the path stops at another edge of the sheet that turns
    away (the web's end edge): the plane through that edge square to the face, with its normal pointing back along the path. None for an end that
    just stops (it is cut square to the path)."""
    from mtstudio.kernel.geometry_kernel import _unique_edges
    path = [p for segment in segments for p in segment['points']]
    gap = 1e-6 + 1e-3 * thickness

    def on_path(point):
        return any(math.dist(point, q) < 0.05 * thickness for q in path)
    out = []
    for vertex, inward in ((path[0], path[1]), (path[-1], path[-2])):
        found = None
        for edge in _unique_edges(shape):
            a, b = _ends(edge)
            for here, reverse in ((a, False), (b, True)):
                if math.dist(here, vertex) > gap:
                    continue
                along = _samples(edge, 8)
                along = along[::-1] if reverse else along
                if on_path(along[4]) or abs(_dot(_sub(along[4], vertex), n)) > gap:      # one of the path's own edges, or not on this face
                    continue
                direction = _unit(_sub(along[1], along[0]))
                normal = _unit(_cross(n, direction))
                back = _sub(inward, vertex)
                if abs(_dot(_unit(back), direction)) > FLUSH_SQUARE:      # the edge does not turn square away from the path: the end is cut square to the path
                    continue
                if _dot(normal, back) < 0:
                    normal = _mul(-1, normal)
                found = (vertex, normal, _round_end(edge, n, inward), inward)
        out.append(found)
    return out


def _round_end(edge, n, inward):
    """When the web's end edge is an arc of a circle about the face normal, {'centre', 'radius', 'inside'}: the flange is cut by that cylinder (kept inside it when the
    path runs back inside the circle), as the web's end is cut, rather than by a plane touching the arc. None for a straight edge."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_Circle
    curve = BRepAdaptor_Curve(edge)
    if curve.GetType() != GeomAbs_Circle:
        return None
    circle = curve.Circle()
    axis = circle.Axis().Direction()
    if abs(_dot([axis.X(), axis.Y(), axis.Z()], n)) < 0.999:
        return None
    centre = [circle.Location().X(), circle.Location().Y(), circle.Location().Z()]
    off = _sub(inward, centre)
    off = _sub(off, _mul(_dot(off, n), n))
    return {'centre': centre, 'radius': circle.Radius(), 'inside': math.sqrt(_dot(off, off)) < circle.Radius()}


def curved_edge(shape, point, thickness, facing=None, station_point=None):
    """One curved edge: (its sample points, o, n, station), as edge_chain with a single pick."""
    segments, o, n, station = edge_chain(shape, [point], thickness, [facing] if facing else None, station_point)
    return segments[0]['points'], o, n, station


# ---------------------------------------------------------------- the section
def _left(direction):
    return (-direction[1], direction[0])


def _angle(before, after):
    return math.atan2(before[0] * after[1] - before[1] * after[0], before[0] * after[0] + before[1] * after[1])


def section_outline(corners, centre_radius, thickness, overlap):
    """The closed outline of the flange section in 2D (a along the sheet's outward direction, b along its face normal) as a list of
    ('line', p, q) and ('arc', p, mid, q): the centre line of `corners` (first corner at the edge, in the sheet's mid-plane) with a bend of
    `centre_radius` at every corner but the last, thickened by `thickness`; it starts `overlap` back inside the sheet."""
    pieces = centre_line(corners, centre_radius, overlap)
    half = thickness / 2

    def boundary(side):
        edges = []
        for piece in pieces:
            if piece[0] == 'line':
                _, p, q, direction = piece
                left = _left(direction)
                edges.append(('line', (p[0] + side * half * left[0], p[1] + side * half * left[1]), (q[0] + side * half * left[0], q[1] + side * half * left[1])))
            else:
                _, centre, sign, t_in, t_out, d_in, d_out = piece
                radius = centre_radius - side * sign * half
                r_in = (t_in[0] - centre[0], t_in[1] - centre[1])
                r_out = (t_out[0] - centre[0], t_out[1] - centre[1])
                bisector = (r_in[0] / centre_radius + r_out[0] / centre_radius, r_in[1] / centre_radius + r_out[1] / centre_radius)
                size = math.hypot(*bisector)
                p = (centre[0] + radius * r_in[0] / centre_radius, centre[1] + radius * r_in[1] / centre_radius)
                q = (centre[0] + radius * r_out[0] / centre_radius, centre[1] + radius * r_out[1] / centre_radius)
                m = (centre[0] + radius * bisector[0] / size, centre[1] + radius * bisector[1] / size)
                edges.append(('arc', p, m, q))
        return edges
    left_side, right_side = boundary(+1.0), boundary(-1.0)
    back = [('line', e[2], e[1]) if e[0] == 'line' else ('arc', e[3], e[2], e[1]) for e in reversed(right_side)]
    outline = list(left_side)
    outline.append(('line', left_side[-1][-1], right_side[-1][-1]))            # the tip
    outline += back
    outline.append(('line', right_side[0][1], left_side[0][1]))                # the start cap
    return outline


def centre_line(corners, centre_radius, overlap):
    """The centre line of a swept flange section (see section_outline), from `overlap` back inside the sheet to the profile's tip, as
    ('line', p, q, direction) and ('arc', centre, sign, p_in, p_out, direction_in, direction_out) pieces in 2D (a out from the edge, b along the face
    normal, from the sheet's mid-plane at the edge). Raises on a profile no flange can follow."""
    k = len(corners) - 1
    if k < 1:
        raise ValueError('A swept flange needs a profile of at least two points: the corner at the edge and the tip of the flange')
    legs = []
    for a, b in zip(corners, corners[1:]):
        length = math.dist(a, b)
        if length <= TOLERANCE:
            raise ValueError('Two points of the swept flange profile coincide')
        legs.append(((b[0] - a[0]) / length, (b[1] - a[1]) / length, length))
    directions = [(1.0, 0.0)] + [(x, y) for x, y, _ in legs]
    turns = [_angle(directions[i], directions[i + 1]) for i in range(k)]
    for turn in turns:
        if abs(turn) < math.radians(1):
            raise ValueError('A corner of the swept flange profile turns by less than 1 degree: leave it out')
        if abs(turn) > math.radians(175):
            raise ValueError('A corner of the swept flange profile folds back on itself: turn by less than 175 degrees (use a Hem to fold flat)')
    setbacks = [centre_radius * math.tan(abs(turn) / 2) for turn in turns]
    # the first bend starts where the first point of the profile is along the sheet (at the edge when it is 0, behind it when negative, but no further
    # back than the section reaches into the sheet): its virtual sharp is one set-back on from there
    start_at = corners[0][0]
    if start_at < -overlap - TOLERANCE:
        raise ValueError(f'The first point of the swept flange profile is {-start_at * 1000:g} mm behind the edge: at most {overlap * 1000:g} mm (the sheet thickness)')
    sharps = [(corners[i][0] + setbacks[0], corners[i][1] - corners[0][1]) for i in range(k + 1)]
    for index, (x, y, length) in enumerate(legs):
        flat = length - setbacks[index] - (setbacks[index + 1] if index + 1 < k else 0.0)
        if flat <= TOLERANCE:
            raise ValueError(f'Segment {index + 1} of the swept flange profile ({length * 1000:g} mm) is too short for its bends (they need {(length - flat) * 1000:g} mm)')

    def along(p, direction, distance):
        return (p[0] + direction[0] * distance, p[1] + direction[1] * distance)

    start = (-overlap, 0.0)
    pieces = []        # centre line: ('line', p, q) or ('arc', centre, sign, p_in, p_out, dir_in, dir_out)
    cursor = start
    for i in range(k):
        t_in = along(sharps[i], directions[i], -setbacks[i])
        t_out = along(sharps[i], directions[i + 1], setbacks[i])
        if math.dist(cursor, t_in) > TOLERANCE:
            pieces.append(('line', cursor, t_in, directions[i]))
        sign = 1.0 if turns[i] > 0 else -1.0
        left = _left(directions[i])
        centre = (t_in[0] + sign * centre_radius * left[0], t_in[1] + sign * centre_radius * left[1])
        pieces.append(('arc', centre, sign, t_in, t_out, directions[i], directions[i + 1]))
        cursor = t_out
    pieces.append(('line', cursor, sharps[k], directions[k]))
    return pieces


# ---------------------------------------------------------------- the solid
def developed_length(corners, radius, thickness, k):
    """How far the flange reaches when flat: its flat parts plus the allowance of each bend, a turn of `angle` taking angle x (r + k t)."""
    legs = [(b[0] - a[0], b[1] - a[1]) for a, b in zip(corners, corners[1:])]
    directions = [(1.0, 0.0)] + [(x / math.hypot(x, y), y / math.hypot(x, y)) for x, y in legs]
    turns = [abs(_angle(directions[i], directions[i + 1])) for i in range(len(legs))]
    centre = radius + thickness / 2
    setbacks = [centre * math.tan(turn / 2) for turn in turns]
    flats = sum(math.hypot(*leg) - setbacks[i] - (setbacks[i + 1] if i + 1 < len(legs) else 0.0) for i, leg in enumerate(legs))
    return corners[0][0] + flats + sum(turn * (radius + k * thickness) for turn in turns)


def flat_strip(segments, o0, n, reach, overlap):
    """The polygon the flange lies in when flat: the path of its edges and that path moved `reach` out from the sheet (square to the path, mitred
    where two edges meet at an angle), and `overlap` back in over the sheet so the strip joins it across material. Points on the path's face."""
    path = []
    joints = set()
    for number, segment in enumerate(segments):
        for p in segment['points']:
            if not path or math.dist(path[-1][0], p) > 1e-9:
                path.append([p, None])
        if number < len(segments) - 1:
            joints.add(len(path) - 1)
    flow = 1.0 if _dot(o0, _cross(n, _unit(_sub(path[1][0], path[0][0])))) > 0 else -1.0
    closed = len(path) > 2 and math.dist(path[0][0], path[-1][0]) < 1e-9 + 1e-6 * max(math.dist(path[0][0], p[0]) for p in path)
    if closed:      # a closed loop: its first point is a corner like any other (a joint unless the loop is one smooth edge), the last the same point
        if len(segments) > 1:
            joints.add(0)
            joints.add(len(path) - 1)

    def side(a, b):
        return _mul(flow, _unit(_cross(n, _unit(_sub(b, a)))))
    for i, item in enumerate(path):
        before = side(path[i - 1][0], item[0]) if i > 0 else (side(path[-2][0], item[0]) if closed else None)
        after = side(item[0], path[i + 1][0]) if i + 1 < len(path) else (side(item[0], path[1][0]) if closed else None)
        if before is None or after is None:
            item[1] = after or before
        elif i in joints:       # two edges meet at an angle: the mitre
            mean = _unit(_add(before, after))
            item[1] = _mul(1.0 / max(_dot(mean, before), 0.2), mean)
        else:
            item[1] = _unit(_add(before, after))
    inner = [_add(p, _mul(-overlap, d)) for p, d in path]
    outer = [_add(p, _mul(reach, d)) for p, d in path]
    line = [p for p, _ in path]
    for moved, distance in ((outer, reach), (inner, overlap)):      # a loop moved further than the edge's radius on its hollow side crosses over itself
        if any(_distance_to(line, q) < distance * (1 - 1e-3) - 1e-9 for q in moved):
            raise ValueError(f'Laid flat, this flange would run over itself: the edge curves (or its sides come) tighter than the developed length of the flange '
                             f'({reach * 1000:g} mm) on the side it is laid out to, so no flat blank can be cut for it')
    return inner + outer[::-1]


def _distance_to(line, q):
    best = math.inf
    for a, b in zip(line, line[1:]):
        along = _sub(b, a)
        size = _dot(along, along)
        u = 0.0 if size < 1e-24 else max(0.0, min(1.0, _dot(_sub(q, a), along) / size))
        best = min(best, math.dist(q, _add(a, _mul(u, along))))
    return best


def make_swept(s):
    """Open CASCADE solid of a swept flange from its spec: the section placed at the start of the path and swept along it, the face normal fixed.
    The path is its segments end to end (a spline through each curved edge's points, a line for each straight one); where they meet at an angle
    the sections are mitred (a right corner), as the walls of a folded sheet are."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire, BRepBuilderAPI_RightCorner, BRepBuilderAPI_RoundCorner, BRepBuilderAPI_Transformed
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipeShell
    from OCP.GC import GC_MakeArcOfCircle
    from OCP.GeomAPI import GeomAPI_Interpolate
    from mtstudio.kernel.occ_compat import harray1_pnt
    from OCP.gp import gp_Dir, gp_Pnt
    origin, o, n = s['origin'], s['o'], s['n']

    def at(p):
        return gp_Pnt(*_add(origin, _mul(p[0], o), _mul(p[1], n)))
    wire = BRepBuilderAPI_MakeWire()
    if s.get('section'):      # an edge flange or hem on a curved edge, or the strip a set-back cuts away (geometry_sheet_curved)
        from mtstudio.kernel.geometry_sheet_curved import section
        outline = section(s['section'], s['thickness'], s['overlap'])
    else:
        outline = section_outline([tuple(c) for c in s['corners']], s['radius'] + s['thickness'] / 2, s['thickness'], s['overlap'])
    for item in outline:
        if item[0] == 'line':
            wire.Add(BRepBuilderAPI_MakeEdge(at(item[1]), at(item[2])).Edge())
        else:
            wire.Add(BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(at(item[1]), at(item[2]), at(item[3])).Value()).Edge())
    if not wire.IsDone():
        raise ValueError('The swept flange section could not be closed')
    if s.get('axis'):      # a whole circle about the face normal: the section revolved round its centre (exact, and a sound solid where a closed pipe is not)
        from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
        from OCP.BRepPrimAPI import BRepPrimAPI_MakeRevol
        from OCP.gp import gp_Ax1
        centre, axis = s['axis']
        face = BRepBuilderAPI_MakeFace(wire.Wire(), True).Face()
        return BRepPrimAPI_MakeRevol(face, gp_Ax1(gp_Pnt(*centre), gp_Dir(*axis)), 2 * math.pi, True).Shape()
    path = BRepBuilderAPI_MakeWire()
    segments = [dict(segment) for segment in s['segments']]
    reach = s['extent'] * 2 + 4 * s['thickness'] if s.get('extent') else max(max(abs(a), abs(b)) for a, b in s['corners']) * 2 + 4 * s['thickness']
    for end, key in ((0, 'flushStart'), (-1, 'flushEnd')):      # carried straight on past an end that is cut flush, so the cut takes the whole section
        if s.get(key):
            points = segments[end]['points']
            tip, before = (points[0], points[1]) if end == 0 else (points[-1], points[-2])
            along = _unit(_sub(tip, before))
            extra = {'points': [tip, _add(tip, _mul(reach, along))] if end == -1 else [_add(tip, _mul(reach, along)), tip], 'line': True}
            segments.insert(0, extra) if end == 0 else segments.append(extra)
    for segment in segments:
        points = segment['points']
        if segment['line']:
            edge = BRepBuilderAPI_MakeEdge(gp_Pnt(*points[0]), gp_Pnt(*points[-1])).Edge()
        else:
            array = harray1_pnt(1, len(points))
            for index, p in enumerate(points):
                array.SetValue(index + 1, gp_Pnt(*p))
            interpolate = GeomAPI_Interpolate(array, False, 1e-7)
            interpolate.Perform()
            if not interpolate.IsDone():
                raise ValueError('The swept flange path could not be built from the edge')
            edge = BRepBuilderAPI_MakeEdge(interpolate.Curve()).Edge()
        path.Add(edge)
    if not path.IsDone():
        raise ValueError('The swept flange path could not be joined end to end')
    last = None
    for transition in (BRepBuilderAPI_RightCorner, BRepBuilderAPI_RoundCorner, BRepBuilderAPI_Transformed):      # a mitre, a round, or the section carried on: whichever Open CASCADE can do
        try:
            shell = BRepOffsetAPI_MakePipeShell(path.Wire())
            shell.SetMode(gp_Dir(*n))      # edges flat in the sheet: the face normal is the same all along
            if s.get('tolerance'):      # the default (0.1 mm in metres) left the swept faces up to 0.2 mm off the edges they meet: tighter, unless that cannot close the shape
                shell.SetTolerance(s['tolerance'], s['tolerance'], 1e-4)
            shell.SetTransitionMode(transition)
            shell.Add(wire.Wire(), False, False)
            shell.Build()
            if shell.IsDone() and shell.MakeSolid():
                return shell.Shape()
        except Exception as failure:      # Open CASCADE's own range errors at a corner it cannot do this way
            last = failure
    raise ValueError('The swept flange could not be built along those edges' + (f' ({last})' if last else ''))


def _offset_ends(segments, start, end):
    """The path with `start` cut off its beginning and `end` off its finish (audit SM-010, 2026-12-08: the flange ran the whole chain). Only a straight
    end segment is shortened: its line stays the same, so the profile's plane and the outward direction do not change."""
    if not start and not end:
        return segments
    segments = [dict(segment, points=[list(p) for p in segment['points']]) for segment in segments]
    for amount, index, name in ((start, 0, 'startOffset'), (end, -1, 'endOffset')):
        if not amount:
            continue
        segment = segments[index]
        if not segment['line']:
            raise ValueError(f'{name}: the flange ends on a curved edge there; an offset shortens a straight end edge only')
        a, b = (segment['points'][0], segment['points'][-1]) if index == 0 else (segment['points'][-1], segment['points'][0])
        length = math.dist(a, b)
        if amount >= length - 1e-6:
            raise ValueError(f'{name} ({amount * 1000:g} mm) is not shorter than the edge it shortens ({length * 1000:g} mm)')
        moved = _add(a, _mul(amount / length, _sub(b, a)))
        segment['points'] = [moved, list(b)] if index == 0 else [list(b), moved]
    return segments


def swept_flange(raw):
    """Swept flange: the profile run along the sheet edges nearest the points in `at` (at least one of them curved, joined end to end), joined to the sheet."""
    from mtstudio.kernel.geometry_kernel import _carry, _facing_of, _num, _point, native_solid, shape_of, spec_of
    from mtstudio.kernel.geometry_sheet import sheet_of
    from mtstudio.kernel.geometry_surface_recipes import curve_recipe
    solid = raw['sheet']
    sheet = sheet_of(solid)
    if sheet.get('flat'):
        raise ValueError('A swept flange needs the folded sheet, not its flat pattern')
    t = sheet['thickness']
    r = _num(raw.get('bendRadius') or 0.0, 'bendRadius', nonnegative=True) or sheet['radius']
    picks = raw.get('at') or []
    picks = [picks] if isinstance(picks, dict) else picks
    if not picks:
        raise ValueError('A swept flange needs a point on each edge it runs along (at): one on a curved edge, and one on each edge that runs on from it')
    recipe = curve_recipe(raw.get('profile'), 'profile')
    if recipe.get('mode') != 'polyline' or recipe.get('closed'):
        raise ValueError('A swept flange takes a profile of straight lines, open: a polyline of the flange centre line (a bend of the bend radius at every corner)')
    drawn = [list(p) for p in recipe['points']]
    points = [list(_point(p, 'at')) for p in picks]
    facings = _facing_of(picks) or [None] * len(points)
    # the sheet's normal lets the edges all be straight (audit SM-010, 2026-12-08: one curved edge was required), as along the sides of a plate
    segments, o, n, (here, station_o, station) = edge_chain(shape_of(solid), points, t, facings, station_point=drawn[0], normal=sheet.get('normal'))
    segments = _offset_ends(segments, _num(raw.get('startOffset') or 0.0, 'startOffset', nonnegative=True),
                            _num(raw.get('endOffset') or 0.0, 'endOffset', nonnegative=True))
    origin = _sub(segments[0]['points'][0], _mul(t / 2, n))
    corners = [(_dot(_sub(p, station), station_o), _dot(_sub(p, station), n)) for p in drawn]
    if max(abs(_dot(_sub(p, station), here)) for p in drawn) > 0.05 * t + 1e-5:
        raise ValueError('The swept flange profile must be drawn in the plane square to the edge: its first point is on the sheet mid-plane at the edge')
    section_outline(corners, r + t / 2, t, OVERLAP * t)       # raises the profile's own errors before anything is built
    piece = {'op': 'sheet_swept', 'segments': segments, 'origin': origin, 'o': o, 'n': n, 'corners': [list(c) for c in corners], 'radius': r,
             'thickness': t, 'overlap': OVERLAP * t}
    height = max(abs(a) + abs(b) for a, b in corners) + 3 * t
    reach = developed_length(corners, r, t, sheet['k'])
    return attach(solid, sheet, segments, o, n, piece, height, reach, {'corners': [list(c) for c in corners], 'radius': r})


def attach(solid, sheet, segments, o, n, piece, height, reach, record, cut=None):
    """Join a swept piece (op sheet_swept) to the sheet and record it for the flat pattern: tried tightly and loosely fitted, cut flush with the sheet's end
    edges or not, and the first union that keeps all the material is taken. height: how far the section reaches from the edge (the cylinder that cuts a
    round end is that tall). reach: how far the flange reaches from the edge when flat. cut: pieces cut out of the sheet first (a set-back, reliefs)."""
    from mtstudio.kernel.geometry_kernel import _carry, native_solid, shape_of, spec_of
    t = sheet['thickness']
    flush = flush_ends(shape_of(solid), segments, n, t)
    def candidate_pieces():
        """The piece as it is tried, one at a time (each takes a pipe-shell build, so the next is only made when the one before did not do): the pipe fitted
        tightly, then loosely (a closed ring of path does not close tightly); each cut flush with the web's end edge, then cut a hair past it (some unions
        refuse faces that are exactly one), and the cut ones of either fit before any uncut one."""
        fits = [{**piece, 'tolerance': tolerance} if tolerance else piece for tolerance in (PIPE_TOLERANCE, None)]
        if any(flush):      # the flange stops flush with the sheet's end edge: cut by the plane (or the arc's cylinder) through it
            for fitted in fits:
                for overhang in (0.0, FLUSH_OVERHANG):
                    flushed = {**fitted, **{key: True for key, closure in zip(('flushStart', 'flushEnd'), flush) if closure}}
                    for closure in flush:
                        if closure and closure[2]:      # an arc end: cut by the cylinder it is part of
                            arc = closure[2]
                            grown = arc['radius'] + (overhang if arc['inside'] else -overhang)
                            cylinder = {'op': 'cylinder', 'start': [c - height * m for c, m in zip(arc['centre'], n)], 'end': [c + height * m for c, m in zip(arc['centre'], n)], 'radius': grown}
                            if arc['inside']:
                                flushed = {'op': 'boolean', 'kind': 'intersection', 'a': flushed, 'b': cylinder}
                            else:      # the extension past the end may leave crumbs on the far side of the circle: the biggest piece is the flange
                                flushed = {'op': 'solid_at', 'point': list(closure[3]), 'solid': {'op': 'boolean', 'kind': 'difference', 'a': flushed, 'b': cylinder, 'bodies': True}}
                        elif closure:
                            flushed = {'op': 'trim', 'solid': flushed, 'origin': [c - overhang * m for c, m in zip(closure[0], closure[1])], 'normal': list(closure[1]), 'keep': 'above'}
                    yield flushed
        yield from fits      # not cut at all: the last resort
    before = spec_of(solid)
    base, base_volume = before, solid['volume']
    if cut:      # pieces cut out of the sheet first: a strip along the same path (run on past the ends the flange is cut flush at) and reliefs
        for tool in cut:
            if tool.get('op') == 'sheet_swept':
                tool = {**tool, **{key: True for key, closure in zip(('flushStart', 'flushEnd'), flush) if closure}}
            base = {'op': 'boolean', 'kind': 'difference', 'a': base, 'b': tool}
        base_volume = native_solid(base)['volume']
    failure, tried = None, []
    for candidate in candidate_pieces():
        try:
            piece_volume = native_solid(candidate)['volume']      # refused when the cut leaves nothing, or more than one piece
            joined = _carry(native_solid({'op': 'boolean', 'kind': 'union', 'a': base, 'b': candidate}), solid)
        except ValueError as error:
            failure = error
            continue
        # a union that is valid can still have lost material (Open CASCADE sometimes drops a face at a corner): volume of the union is the two volumes less
        # the volume they share, whichever way it was got
        try:
            common = native_solid({'op': 'boolean', 'kind': 'intersection', 'a': base, 'b': candidate})['volume']
            error_ = abs(joined['volume'] - (base_volume + piece_volume - common)) / max(piece_volume, 1e-12)
        except ValueError:
            error_ = 0.0
        tried.append((error_, joined))
        if error_ <= 2e-3:
            break
    if not tried:
        raise failure
    result = min(tried, key=lambda item: item[0])[1] if tried[-1][0] > 2e-3 else tried[-1][1]
    try:
        outline = flat_strip(segments, o, n, reach, 0.5 * t)
        level = lambda p: _dot(_sub(p, sheet['origin']), sheet['normal'])
        flat = {'polygon': [_sub(p, _mul(level(p), sheet['normal'])) for p in outline], 'vector': _mul(t, sheet['normal'])}      # on the base's lower face, one thickness thick
        path = [p for segment in segments for p in segment['points']]
        if math.dist(path[0], path[-1]) < 1e-6 + 1e-3 * t:      # a closed edge: the strip is a ring
            flat = ring(flat, n)
    except ValueError as error:      # the folded part is sound; only its flat pattern cannot be made, and unfold says why
        flat = {'error': str(error)}
    record = {**record, 'reach': reach, 'flat': flat, 'path': path_record(segments), 'n': list(n), 'o': list(o),
              'flow': 1.0 if _dot(o, _cross(n, _unit(_sub(segments[0]['points'][1], segments[0]['points'][0])))) > 0 else -1.0}
    swept = sheet.get('swept', [])
    if not swept:
        record['before'] = before      # the sheet as it was before the first swept flange: the flat pattern starts from it
    result['sheet'] = {**sheet, 'bends': [dict(b) for b in sheet['bends']], 'swept': [*swept, record]}
    return result


def path_record(segments):
    """The edge path a swept flange runs along, as its record keeps it for point mapping: each segment's samples, and the centre of its circle when the
    samples lie on one (an arc or a whole circle), so points are found on the true arc, not its chords."""
    out = []
    for segment in segments:
        points = [list(p) for p in segment['points']]
        out.append({'points': points, 'centre': None if segment.get('line') else _arc_centre(points)})
    return out


def _arc_centre(points):
    if len(points) < 4:
        return None
    a, b, c = points[0], points[len(points) // 3], points[2 * len(points) // 3]
    ab, ac = _sub(b, a), _sub(c, a)
    w = _cross(ab, ac)
    size = _dot(w, w)
    if size < 1e-24:
        return None
    centre = _add(a, _mul(1 / (2 * size), _add(_mul(_dot(ac, ac), _cross(w, ab)), _mul(_dot(ab, ab), _cross(ac, w)))))
    radius = math.dist(centre, a)
    if any(abs(math.dist(centre, p) - radius) > 1e-9 + 1e-7 * radius for p in points):
        return None
    return centre


def _area(loop, n):
    total = [0.0, 0.0, 0.0]
    for a, b in zip(loop, loop[1:] + loop[:1]):
        total = _add(total, _cross(a, b))
    return abs(_dot(total, n)) / 2


def ring(flat, n):
    """A strip outline round a closed path (flat_strip's inner loop, then its outer loop backwards) as a ring: the larger loop less the smaller (the
    edge of a disc is moved out, the rim of a cut-out in)."""
    half = len(flat['polygon']) // 2
    inner, outer = flat['polygon'][:half][:-1], flat['polygon'][half:][::-1][:-1]      # each loop without its repeated last point
    big, small = (inner, outer) if _area(inner, n) > _area(outer, n) else (outer, inner)
    if _area(small, n) < 1e-12 or _area(big, n) - _area(small, n) < 1e-12:
        raise ValueError('The flange is too long for the cut-out it stands round: laid flat it would close the hole (make it shorter, or the cut-out bigger)')
    return {**flat, 'polygon': big, 'hole': small}


def strip_spec(flat):
    """The solid a swept flange lies in when flat (its record's `flat`): the strip, or for a closed round edge the ring."""
    if flat.get('error'):
        raise ValueError(flat['error'])
    strip = {'op': 'rib', 'polygon': flat['polygon'], 'vector': flat['vector']}
    if flat.get('hole'):
        lower = [_sub(p, _mul(0.5, flat['vector'])) for p in flat['hole']]
        strip = {'op': 'boolean', 'kind': 'difference', 'a': strip, 'b': {'op': 'rib', 'polygon': lower, 'vector': _mul(2, flat['vector'])}}
    return strip


def op_swept_flange(raw):
    return swept_flange(raw)
