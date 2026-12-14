"""P14 Arrange options: move/copy about a point or a face and by a matrix, several bodies at once; rectangular pattern alignment and
reverse; a two-way feature pattern; align by points (vertex, edge middle, circle centre, face centre), flipped, on some axes only and
turned; circular pattern about a round face with alignment and reverse; pattern on a path flipped, and of features."""
import math

from mtstudio.kernel.geometry_model_options import (TOLERANCE, _add, _cross, _dot, _first, _flag, _mul, _norm, _pts, _sub, _unit, axis_from_pick, pick_kind)

AXES = {'X': [1.0, 0.0, 0.0], 'Y': [0.0, 1.0, 0.0], 'Z': [0.0, 0.0, 1.0]}


def _axis_line(start, direction):
    return {'startPoint': {'coordinates': list(start)}, 'endPoint': {'coordinates': _add(start, direction)}}


# ---------------------------------------------------------------- move / copy
ABOUT = ('line', 'X', 'Y', 'Z')


def move_more_wrap(impl):
    """Move/copy with: about X, Y or Z through a pivot point (no axis line drawn); aboutAt (a pick on aboutSolid: a round face or edge
    turns it about that axis, a flat face about its normal through the pick); matrix (12 numbers, a 3 x 4 placement row by row, or 16 for
    a 4 x 4: the move given straight; it replaces the turn and shift); solids (more bodies moved the same way, kept as one multi-body
    result)."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _carry, _num, _point, native_solid, spec_of
        about = str(raw.get('about') or 'line').strip()
        about = about.upper() if about.lower() in ('x', 'y', 'z') else about.lower()
        if about not in ABOUT:
            raise ValueError(f"about must be one of: {', '.join(ABOUT)}")
        near, matrix = _pts(raw, 'aboutAt'), [float(v) for v in raw.get('matrix') or []]
        extra = [solid for solid in raw.get('solids') or [] if isinstance(solid, dict)]
        if about == 'line' and not near and not matrix and not extra:
            return impl(raw)
        if near:
            if not isinstance(raw.get('aboutSolid'), dict):
                raise ValueError('aboutAt picks a face or an edge of aboutSolid: give that solid')
            raw = {**raw, 'axis': _pick_axis(raw['aboutSolid'], near[0])}
        elif about != 'line':
            pivot = _pts(raw, 'pivot')
            raw = {**raw, 'axis': _axis_line(pivot[0] if pivot else [0.0, 0.0, 0.0], AXES[about])}
        move = (lambda solid: _matrix_move({**raw, 'solid': solid}, matrix)) if matrix else (lambda solid: impl({**raw, 'solid': solid}))
        made = move(raw['solid'])
        if not extra:
            return made
        parts = [spec_of(made), *(spec_of(move(solid)) for solid in extra)]
        return _carry(native_solid({'op': 'p1_bodies', 'parts': parts, 'join': False}), raw['solid'])
    return run


def _pick_axis(solid, at):
    """The axis a pick names: a round face's or an edge's axis, or the normal of a flat face through the pick."""
    from mtstudio.kernel import geometry_construct as gc
    shape = gc.shape_of_input(solid)
    kind, found = pick_kind(shape, at)
    if kind == 'face':
        from mtstudio.kernel.geometry_kernel import _face_normal
        if _face_normal(found) is not None:
            point, normal = gc.surface_point(found, at)
            return _axis_line(point, normal)
    start, end = axis_from_pick(solid, at)
    return {'startPoint': {'coordinates': start}, 'endPoint': {'coordinates': end}}


def _trsf_of_matrix(values):
    if len(values) not in (12, 16):
        raise ValueError('matrix takes 12 numbers (3 rows of 4: the turn and the shift in metres) or 16 (a 4 x 4 with the last row 0 0 0 1)')
    rows = [values[0:4], values[4:8], values[8:12]]
    rotation = [row[:3] for row in rows]
    for i in range(3):
        for j in range(3):
            dot = sum(rotation[i][k] * rotation[j][k] for k in range(3))
            if abs(dot - (1.0 if i == j else 0.0)) > 1e-6:
                raise ValueError('matrix: the 3 x 3 turn part must be a rotation (unit rows, square to each other): a placement cannot scale or shear')
    from mtstudio.kernel.geometry_arrange import _trsf
    return _trsf(rows)


def _matrix_move(raw, values):
    from mtstudio.kernel.geometry_arrange import _frame_move, _kept_together
    from mtstudio.kernel.geometry_kernel import _num, spec_of
    step = _trsf_of_matrix(values)
    if not _flag(raw.get('copy')):
        return _frame_move(raw['solid'], step)
    count = int(_num(raw.get('count', 1), 'count'))
    if not 1 <= count <= 512:
        raise ValueError('count must be between 1 and 512')
    parts, trsf = [spec_of(raw['solid'])], step
    for _ in range(count):
        parts.append(spec_of(_frame_move(raw['solid'], trsf)))
        trsf = step.Multiplied(trsf)
    return _kept_together(raw['solid'], parts)


# ---------------------------------------------------------------- rectangular pattern
ALIGNMENTS = ('left', 'centre', 'right')


def _alignment(raw):
    text = str(raw.get('alignment') or 'left').strip().lower().replace('center', 'centre')
    if text not in ALIGNMENTS:
        raise ValueError(f"alignment must be one of: {', '.join(ALIGNMENTS)}")
    return text


def rect_more_wrap(impl):
    """Rectangular pattern with alignment (left: the original is the first of each row, the default; centre: the rows are centred on it;
    right: it is the last) and reverse (both directions turned round)."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _carry, _num, _transformed
        alignment, reverse = _alignment(raw), _flag(raw.get('reverse'))
        if alignment == 'left' and not reverse:
            return impl(raw)
        sign = -1.0 if reverse else 1.0
        raw = {**raw, **{k + s: sign * _num(raw.get(k + s, 0.0) or 0.0, k + s) for k in ('dx', 'dy', 'dz') for s in ('A', 'B')}}
        made = impl(raw)
        if alignment == 'left':
            return made
        share = 0.5 if alignment == 'centre' else 1.0
        shift = [0.0, 0.0, 0.0]
        for s in ('A', 'B'):
            count = int(_num(raw.get('count' + s, 1), 'count' + s))
            for i, k in enumerate(('dx', 'dy', 'dz')):
                shift[i] -= share * (count - 1) * raw[k + s]
        if _norm(shift) <= TOLERANCE:
            return made
        return {**made, 'solid': _carry(_transformed(made['solid'], kind='translate', vector=shift), made['solid'])}
    return run


# ---------------------------------------------------------------- linear feature pattern in two directions
def feature_grid_wrap(impl):
    """Linear feature pattern with a second direction (nx2, ny2, nz2, spacing2, count2): a grid of copies of the feature on its body."""
    def run(raw):
        from mtstudio.kernel.geometry_feature_copy import copies_on, steps_of
        from mtstudio.kernel.geometry_kernel import _direction, _num
        count2 = int(_num(raw.get('count2', 1) or 1, 'count2'))
        if count2 <= 1:
            return impl(raw)
        count = int(_num(raw.get('count', 1), 'count'))
        if not 1 <= count <= 256 or not 1 <= count2 <= 256 or count * count2 > 1024:
            raise ValueError('Each count must be 1 to 256, and at most 1024 copies in all')
        spacing, spacing2 = _num(raw['spacing'], 'spacing'), _num(raw.get('spacing2', 0.0) or 0.0, 'spacing2')
        if abs(spacing2) <= 1e-12:
            raise ValueError('Linear feature pattern: the second spacing must not be zero')
        d1 = _direction([raw['nx'], raw['ny'], raw['nz']], 'direction')
        d2 = _direction([raw.get('nx2', 0.0) or 0.0, raw.get('ny2', 0.0) or 0.0, raw.get('nz2', 0.0) or 0.0], 'second direction')
        moves = [{'kind': 'translate', 'vector': [d1[k] * spacing * i + d2[k] * spacing2 * j for k in range(3)]}
                 for j in range(count2) for i in range(count) if i or j]
        feature = raw['feature']
        return copies_on(feature, steps_of(feature), moves, 'Linear feature pattern')
    return run


# ---------------------------------------------------------------- align by points, flipped, some axes, turned
POINT_KINDS = ('point',)


def reference_point(solid, at):
    """The point a pick names: a corner (vertex), the middle of a straight edge, the centre of a circular edge, or the centre of a face
    (its area centre)."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Line
    from mtstudio.kernel import geometry_construct as gc
    shape = gc.shape_of_input(solid)
    kind, found = pick_kind(shape, at)
    if kind == 'vertex':
        return found
    if kind == 'edge':
        curve = BRepAdaptor_Curve(found)
        if curve.GetType() == GeomAbs_Circle:
            return gc._xyz(curve.Circle().Location())
        if curve.GetType() == GeomAbs_Line:
            a, b = gc.straight(found)
            return _mul(0.5, _add(a, b))
        middle = 0.5 * (curve.FirstParameter() + curve.LastParameter())
        return gc._xyz(curve.Value(middle))
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(found, props)
    return gc._xyz(props.CentreOfMass())


def align_more_wrap(impl):
    """Align with kind point (a vertex, an edge's middle, a circle's centre or a face's centre moved onto the one picked on the target: a
    shift only), flip (face to face: the other way round; axis on axis: pointing the other way), axes (only these world axes of the shift
    are kept, as "xy") and angle (the body turned that much about the target face's normal or axis once it is lined up)."""
    def run(raw):
        from mtstudio.kernel import geometry_construct as gc
        from mtstudio.kernel.geometry_arrange import _feature, _frame_move, _rotation, _translation, _trsf
        from mtstudio.kernel.geometry_kernel import _num, spec_of
        kind = str(raw.get('kind') or 'face').strip().lower()
        flip, angle = _flag(raw.get('flip')), _num(raw.get('angle', 0.0) or 0.0, 'angle')
        axes = str(raw.get('axes') or 'xyz').strip().lower().replace(' ', '').replace(',', '')
        if not axes or any(c not in 'xyz' for c in axes):
            raise ValueError('axes lists the world axes the shift keeps: some of x, y and z (as "xy")')
        if kind != 'point' and not flip and abs(angle) <= 1e-15 and set(axes) == set('xyz'):
            return impl(raw)
        near, _ = gc.picks(raw, 'at', 1)
        target_near, _ = gc.picks(raw, 'targetAt', 1)
        if kind == 'point':
            shift = _sub(reference_point(raw['target'], target_near[0]), reference_point(raw['solid'], near[0]))
            matrix = [[1.0, 0.0, 0.0, shift[0]], [0.0, 1.0, 0.0, shift[1]], [0.0, 0.0, 1.0, shift[2]]]
            centre, about = reference_point(raw['target'], target_near[0]), None
        else:
            if flip:
                mode = str(raw.get('mode') or 'mate').strip().lower()
                raw = {**raw, 'mode': 'align' if mode == 'mate' else 'mate'} if kind == 'face' else raw
            made = impl(raw)
            matrix = [list(row) for row in spec_of(made)['matrix']]
            fixed = _feature(gc.shape_of_input(raw.get('target'), 'target'), target_near[0], None, kind)
            centre, about = (reference_point(raw['target'], target_near[0]) if fixed[0] == 'plane' else fixed[1]), fixed[2]
            if flip and fixed[0] == 'axis':      # axis on axis pointing the other way: half a turn about a line square to the axis
                helper = _cross(about, [1.0, 0.0, 0.0] if abs(about[0]) < 0.9 else [0.0, 1.0, 0.0])
                half = _rotation(centre, _add(centre, _unit(helper)), math.pi)
                matrix = _matrix_of(half.Multiplied(_trsf(matrix)))
        for i, name in enumerate('xyz'):
            if name not in axes:
                matrix[i][3] = 0.0
        trsf = _trsf(matrix)
        if abs(angle) > 1e-15:
            if about is None:
                about = [0.0, 0.0, 1.0]
            trsf = _rotation(centre, _add(centre, about), angle).Multiplied(trsf)
        return _frame_move(raw['solid'], trsf)
    return run


def _matrix_of(trsf):
    return [[trsf.Value(r, c) for c in range(1, 5)] for r in range(1, 4)]


# ---------------------------------------------------------------- circular layout: the axis (or a round face's) and the angles
def op_circular_layout(raw):
    """The axis and the angles of a circular pattern: the axis line given, or a round face's or edge's axis picked (at on solid); count
    angles spread over `angle` (spacing spread) or `angle` apart (step), placed so the original is the first (alignment left), the middle
    (centre) or the last (right) of the arc, all turned the other way with reverse."""
    from mtstudio.kernel.geometry_kernel import _num
    near = _pts(raw, 'at')
    if near:
        if not isinstance(raw.get('solid'), dict):
            raise ValueError('at picks a round face or an edge of solid: give that solid')
        start, end = axis_from_pick(raw['solid'], near[0])
        axis = {'startPoint': {'coordinates': start}, 'endPoint': {'coordinates': end}}
    elif isinstance(raw.get('axis'), dict):
        axis = raw['axis']
    else:
        from mtstudio.kernel.geometry_axis_pick import NO_AXIS      # what every axis tool says (Circular pattern comes here)
        raise ValueError(NO_AXIS)
    count = int(_num(raw.get('count', 6), 'count'))
    if not 1 <= count <= 512:
        raise ValueError('count must be 1 to 512')
    angle = _num(raw.get('angle', 2 * math.pi), 'angle')
    spacing = str(raw.get('spacing') or 'spread').strip().lower()
    if spacing not in ('spread', 'step'):
        raise ValueError('spacing must be spread or step')
    alignment = _alignment(raw)
    if spacing == 'step':
        step = angle
    elif angle > math.radians(359.999) or count < 2:
        step, alignment = 2 * math.pi / count, 'left'      # a full ring has no first or last
    else:
        step = angle / (count - 1)
    share = {'left': 0.0, 'centre': 0.5, 'right': 1.0}[alignment]
    sign = -1.0 if _flag(raw.get('reverse')) else 1.0
    angles = [sign * (i - share * (count - 1)) * step for i in range(count)]
    return {'axis': axis, 'angles': angles}


# ---------------------------------------------------------------- pattern on a path: flipped, and of features
def _reversed_path(path):
    if not isinstance(path, dict) or not path.get('points'):
        return path
    out = {**path, 'points': list(reversed(path['points']))}
    if out.get('samples'):
        out['samples'] = list(reversed(out['samples']))
    return out


def place_flip_wrap(impl):
    """Place on path with flip: the path taken from its other end, so the copies run the other way (the solid is taken to sit at that end)."""
    def run(raw):
        if not _flag(raw.get('flip')):
            return impl(raw)
        return impl({**raw, 'path': _reversed_path(raw['path'])})
    return run


def op_path_feature_pattern(raw):
    """Pattern of a feature (a cut, a hole, a boss) along a path, on the feature's own body: count copies spread over the whole path
    (spacing 0) or spacing apart, the feature itself the first. follow turns each copy with the path; identical only slides it; flip
    lays them from the path's other end."""
    from OCP.BRepAdaptor import BRepAdaptor_CompCurve
    from OCP.GCPnts import GCPnts_AbscissaPoint
    from OCP.gp import gp_Pnt, gp_Vec
    from mtstudio.kernel.geometry_feature_copy import STEPS, _remembered, apply_step, steps_of
    from mtstudio.kernel.geometry_kernel import _num, _point, _spine_of, spec_of
    path = _reversed_path(raw['path']) if _flag(raw.get('flip')) else raw['path']
    points = [_point(p, 'path') for p in path['points']]
    if len(points) < 2:
        raise ValueError('The path needs at least two points')
    count = int(_num(raw.get('count', 4), 'count'))
    if not 1 <= count <= 512:
        raise ValueError('count must be 1 to 512')
    spacing = _num(raw.get('spacing') or 0.0, 'spacing', nonnegative=True)
    orientation = str(raw.get('orientation') or 'follow').strip().lower()
    if orientation not in ('follow', 'identical'):
        raise ValueError('orientation must be follow or identical')
    rounded = _num(path['radius'], 'corner radius', positive=True) if str(path.get('kind', '')) == 'rounded polyline' else None
    wire, _, _ = _spine_of(points, 'interpolated' in str(path.get('kind', '')), rounded)
    curve = BRepAdaptor_CompCurve(wire)
    length = GCPnts_AbscissaPoint.Length_s(curve)

    def frame(distance):
        parameter = GCPnts_AbscissaPoint(curve, min(distance, length), curve.FirstParameter()).Parameter()
        point, vector = gp_Pnt(), gp_Vec()
        curve.D1(parameter, point, vector)
        return [point.X(), point.Y(), point.Z()], _unit([vector.X(), vector.Y(), vector.Z()], 'path direction')
    start, first = frame(0.0)
    feature = raw['feature']
    steps = steps_of(feature)
    body, made = feature, list(steps)
    for index in range(1, count):
        position = index * spacing if spacing > 0 else index * length / (count - 1)
        if position > length + 1e-9:
            raise ValueError(f'The copies run off the end of the path: copy {index} would be {position:g} m along a path {length:g} m long')
        here, tangent = frame(position)
        moves = []
        if orientation == 'follow':
            axis = _cross(first, tangent)
            sine, cosine = _norm(axis), _dot(first, tangent)
            if sine > 1e-9:
                moves.append({'kind': 'rotate', 'axis_start': list(start), 'axis_end': _add(start, _mul(1.0 / sine, axis)), 'angle': math.atan2(sine, cosine)})
        moves.append({'kind': 'translate', 'vector': _sub(here, start)})
        for step in steps:
            copy = {**step, 'moves': [*step['moves'], *moves]}
            try:
                body = apply_step(body, copy)
            except ValueError as error:
                raise ValueError(f'Pattern on path: {error}') from error
            made.append(copy)
    body[STEPS] = _remembered(spec_of(body), made)
    return body
