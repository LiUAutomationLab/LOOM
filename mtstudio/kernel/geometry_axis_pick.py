"""An axis from what a CAD user clicks (tool guide audit 2026-11-21): a click on a round face (its axis), a circular edge (the line
through its centre, square to it) or a straight edge (along it) stands in for the axis Line the axis tools ask for, which a user seldom
has. Cylinder, Cone, Rotate, Circular pattern and Circular feature pattern take it as axisAt (a pick on axisSolid; Rotate and Circular
feature pattern fall back to the body they work on). With axisAt left empty each runs on its axis Line exactly as before.
Second round (2026-11-23): every other tool with an axis Line, through ops/axis_picks.py (line_wrap, coil_axis_wrap, part_axis_wrap).
Third round (2026-11-23): Perpendicular plane, Spun profile, Place (click_or_line_wrap) and Rotate joint (an MT class: it passes the click on to Rotate)."""
import math


def _sub(a, b): return [a[i] - b[i] for i in range(3)]
def _add(a, b): return [a[i] + b[i] for i in range(3)]
def _mul(k, a): return [k * c for c in a]
def _dot(a, b): return sum(a[i] * b[i] for i in range(3))


def _unit(a):
    length = math.sqrt(_dot(a, a))
    return [c / length for c in a]


def axis_at(solid, at):
    """What a click on `solid` at the point `at` gives as an axis: {'start', 'end', 'kind', 'radius', 'centre'}. kind is 'line' for a
    straight edge (start to end along it), 'circle' for a circular edge (through its centre square to it, as long as it is wide) and
    'face' for a round face (its axis, as long as the face). A click names an edge when it lies on one (geometry_model_options.pick_kind), else the
    face under it."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Line
    from mtstudio.kernel import geometry_construct as gc
    from mtstudio.kernel.geometry_model_options import axis_from_pick, pick_kind
    at = [float(c) for c in at]
    shape = gc.shape_of_input(solid, 'axisSolid')
    kind, found = pick_kind(shape, at)
    if kind == 'edge':
        curve = BRepAdaptor_Curve(found)
        if curve.GetType() == GeomAbs_Line:
            start, end = gc.straight(found)
            return {'start': start, 'end': end, 'kind': 'line', 'radius': 0.0, 'centre': None}
        if curve.GetType() == GeomAbs_Circle:
            circle = curve.Circle()
            centre, direction, r = gc._xyz(circle.Location()), gc._xyz(circle.Axis().Direction()), circle.Radius()
            return {'start': _sub(centre, _mul(r, direction)), 'end': _add(centre, _mul(r, direction)), 'kind': 'circle', 'radius': r, 'centre': centre}
    try:      # a round face: its axis, as long as the face, and its radius (a Cylinder of radius 0 takes it: a pin that fits the hole)
        line = gc.op_axis_through_round({'solid': solid, 'at': [{'coordinates': at}]})
        return {'start': list(line['axis']['startPoint']['coordinates']), 'end': list(line['axis']['endPoint']['coordinates']), 'kind': 'face',
                'radius': float(line.get('radius') or 0.0), 'centre': None}
    except ValueError:
        pass
    start, end = axis_from_pick(solid, at)      # an edge tried as one, or the error that says what the click missed
    return {'start': list(start), 'end': list(end), 'kind': 'face', 'radius': 0.0, 'centre': None}


NO_AXIS = 'Give the axis: click a round face, a circular edge or a straight edge (axisAt), or give an axis line'


def axis_line(raw, fallback=None, key='axis'):
    """The axis Line of an axis tool: from the axisAt pick when there is one (on axisSolid, or on raw[fallback] when no axisSolid is
    given), else the axis given (raw[key]: the tool's axis Line input). A pick wins over a line, so a stale line left in the axis field
    does not hide the face clicked."""
    from mtstudio.kernel.geometry_model_options import _pts
    near = _pts(raw, 'axisAt')
    if near:
        solid = raw.get('axisSolid') if isinstance(raw.get('axisSolid'), dict) else raw.get(fallback) if fallback else None
        if not isinstance(solid, dict):
            raise ValueError('axisAt is a click on a round face or an edge of axisSolid: give that body (clicking the face fills it)')
        found = axis_at(solid, near[0])
        return {'startPoint': {'coordinates': found['start']}, 'endPoint': {'coordinates': found['end']}}
    if isinstance(raw.get(key), dict):
        return raw[key]
    raise ValueError(NO_AXIS)


def _outward(shape, centre, direction, radius):
    """The way out of the material from a circular edge: of the two directions along the circle's axis, the one with less material just
    beside the rim (a hole rim on a plate's top: up; the top rim of a shaft: up)."""
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.TopAbs import TopAbs_IN
    from OCP.gp import gp_Pnt
    side = [1.0, 0.0, 0.0] if abs(direction[0]) < 0.9 else [0.0, 1.0, 0.0]
    side = _unit(_sub(side, _mul(_dot(side, direction), direction)))
    rim = _add(centre, _mul(radius, side))
    step = max(1e-5, 0.05 * radius)

    def inside(sign):
        count = 0
        for radial in (step, -step):
            probe = _add(_add(rim, _mul(radial, side)), _mul(sign * step, direction))
            classifier = BRepClass3d_SolidClassifier(shape, gp_Pnt(*probe), 1e-7)
            count += classifier.State() == TopAbs_IN
        return count
    return direction if inside(1.0) <= inside(-1.0) else _mul(-1.0, direction)


def placed_axis(raw, default_height=0.1):
    return placed_axis_and_radius(raw, default_height)[0]


def placed_axis_and_radius(raw, default_height=0.1, into=False):
    """The axis a Cylinder or Cone is built on: the axis line given, as before (with a height above zero it runs that long from the line's
    start along it); a click (axisAt on axisSolid): a round face gives a body along the face (a pin in a hole, a sleeve on a shaft), from
    the end of the face nearest the click, the face's length or height long; a straight edge the same along the edge; a circular edge one
    standing on the rim's centre, out of the material (out of a hole, off the end of a shaft), the rim's diameter or height long. A
    negative height runs the other way. With neither it stands on the origin along +Z, height long (default_height when height is 0).
    into=True turns a circular edge's axis into the material instead (a pin or a bolt put into the hole whose rim is clicked)."""
    from mtstudio.kernel.geometry_kernel import _num
    from mtstudio.kernel.geometry_model_options import _pts
    height = _num(raw.get('height', 0.0) or 0.0, 'height')
    near, radius = _pts(raw, 'axisAt'), 0.0     # radius: of the round face or rim clicked (0 for a straight edge or a line)
    if near:
        if not isinstance(raw.get('axisSolid'), dict):
            raise ValueError('axisAt is a click on a round face or an edge of axisSolid: give that body (clicking the face fills it)')
        found = axis_at(raw['axisSolid'], near[0])
        radius = found['radius']
        start, end = found['start'], found['end']
        if found['kind'] == 'circle':
            from mtstudio.kernel import geometry_construct as gc
            direction = _outward(gc.shape_of_input(raw['axisSolid']), found['centre'], _unit(_sub(end, start)), found['radius'])
            direction = _mul(-1.0, direction) if into else direction
            start, length = found['centre'], 2 * found['radius']
        else:
            if math.dist(near[0], end) < math.dist(near[0], start):
                start, end = end, start
            direction, length = _unit(_sub(end, start)), math.dist(start, end)
    elif isinstance(raw.get('axis'), dict):
        if abs(height) <= 1e-12:
            return raw['axis'], radius
        from mtstudio.kernel.geometry_kernel import _line
        start, end = _line(raw['axis'])
        start, direction, length = list(start), _unit(_sub(list(end), list(start))), 0.0
    else:
        start, direction, length = [0.0, 0.0, 0.0], [0.0, 0.0, 1.0], default_height
    if abs(height) > 1e-12:
        length = abs(height)
        direction = direction if height > 0 else _mul(-1.0, direction)
    if length <= 1e-9:
        raise ValueError('The axis has no length: give a height')
    return {'startPoint': {'coordinates': list(start)}, 'endPoint': {'coordinates': _add(start, _mul(length, direction))}}, radius


# ---------------------------------------------------------------- the operations, through ops/axis_picks.py (EXTENDS)
def rotate_wrap(impl):
    def run(raw):
        return impl({**raw, 'axis': axis_line(raw, 'solid')})
    return run


def feature_pattern_wrap(impl):
    def run(raw):
        return impl({**raw, 'axis': axis_line(raw, 'feature')})
    return run


def cone_wrap(impl):
    def run(raw):
        return impl({**raw, 'axis': placed_axis(raw)})
    return run


# ---------------------------------------------------------------- the tools converted second (2026-11-23): every tool with an axis Line
def line_wrap(fallback=None, key='axis'):
    """The axis Line (raw[key]) from the axisAt click (on axisSolid, else on raw[fallback]), or the line given: Beam, Revolve cut,
    Feature revolve, Revolved rib and the joints (As-built, Gear, Screw, Rack and pinion; Cam's camAxis)."""
    def wrap(impl):
        def run(raw):
            if raw.get('kind') == 'rigid':      # As-built joint held fast: it turns and slides about nothing, so it needs no axis
                return impl(raw)
            return impl({**raw, key: axis_line(raw, fallback, key)})
        return run
    return wrap


def follower_line(raw, cam_axis):
    """The follower line of a Cam from a click on the follower itself (followerAt, on raw['solid']): the follower's own axis (a rod's round face,
    or a straight edge along it), started where it comes nearest the cam axis (inside the cam, so it crosses the cam) and pointing away from the
    cam towards the follower: the line the cam's follower slides along, as `follower` is drawn by hand."""
    from mtstudio.kernel.geometry_model_options import _pts
    near = _pts(raw, 'followerAt')
    if not isinstance(raw.get('solid'), dict):
        raise ValueError('followerAt is a click on the follower (solid): give the follower body')
    found = axis_at(raw['solid'], near[0])
    p0, d = found['start'], _unit(_sub(found['end'], found['start']))
    a0 = [cam_axis['startPoint']['coordinates'][i] for i in range(3)]
    e = _unit(_sub([cam_axis['endPoint']['coordinates'][i] for i in range(3)], a0))
    w, b = _sub(p0, a0), _dot(d, e)
    denominator = 1.0 - b * b
    t = 0.0 if denominator < 1e-12 else (b * _dot(e, w) - _dot(d, w)) / denominator     # nearest approach of the two lines, along the follower's
    start = _add(p0, _mul(t, d))
    middle = _mul(0.5, _add(found['start'], found['end']))
    outward = _sub(middle, start)
    if _dot(outward, d) < -1e-9:
        d = _mul(-1.0, d)
    return {'startPoint': {'coordinates': start}, 'endPoint': {'coordinates': _add(start, _mul(0.1, d))}}      # only its direction matters


def cam_wrap(impl):
    """Cam: camAxis from a click on the cam (see line_wrap) and, when followerAt is given, the follower line from a click on the follower."""
    axis_run = line_wrap('cam', 'camAxis')

    def run(raw):
        from mtstudio.kernel.geometry_model_options import _pts
        if not _pts(raw, 'followerAt'):
            if not isinstance(raw.get('follower'), dict):
                raise ValueError('Give the follower line, or click the follower (followerAt) to take its own axis as the line it slides along')
            return axis_run(impl)(raw)

        def with_follower(inner):
            return impl({**inner, 'follower': follower_line(inner, inner['camAxis'])})
        return axis_run(with_follower)(raw)
    return run


def click_or_line_wrap(fallback=None, key='axis'):
    """Place: the axis line is optional (nothing given turns it about the vertical axis through the origin), so only a click sets it."""
    def wrap(impl):
        def run(raw):
            from mtstudio.kernel.geometry_model_options import _pts
            return impl({**raw, key: axis_line(raw, fallback, key)} if _pts(raw, 'axisAt') else raw)
        return run
    return wrap


def _pick_only(raw):
    """The axis inputs of a raw alone: a tool's own height or length is not the axis's (Coil's height, a part's length)."""
    return {'axis': raw.get('axis'), 'axisSolid': raw.get('axisSolid'), 'axisAt': raw.get('axisAt') or [], 'height': 0.0}


def coil_axis_wrap(impl):
    """Coil: placed like a Cylinder (a spring round the shaft clicked, from the end nearest the click; on a rim, standing out of it);
    with nothing given it stands on the origin along +Z."""
    def run(raw):
        return impl({**raw, 'axis': placed_axis(_pick_only(raw))})
    return run


def part_axis_wrap(impl):
    """Standard part and the ISO fasteners: the axis starts where the part begins and runs the way it goes, so a hole's rim clicked gives
    one into the hole (a pin, a bolt through the stack, a bearing into a bore or onto a shaft end); a round face or a straight edge, from
    the end nearest the click along it. With nothing given it stands on the origin along +Z."""
    def run(raw):
        return impl({**raw, 'axis': placed_axis_and_radius(_pick_only(raw), into=True)[0]})
    return run


def cylinder_radius(raw, picked):
    """A Cylinder's radius: half the diameter when one is given, else the radius; a radius of 0 takes the round face or rim clicked for
    the axis (a pin that fits the hole, a boss as wide as the shaft)."""
    from mtstudio.kernel.geometry_feature_options import diameter_of
    radius = float(diameter_of(raw) or 0.0)
    if radius > 1e-12:
        return radius
    if picked > 1e-12:
        return picked
    raise ValueError('radius 0 takes the radius of the round face or hole rim clicked for the axis: click one, or give a radius')
