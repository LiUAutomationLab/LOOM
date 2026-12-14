"""Model > Arrange: move or copy a body (turn and shift in one step, keeping the original when asked), a two-way rectangular pattern with
skipped places, and Align (a body moved so a face or an edge of it lines up with one of another body).

Moves are rigid transforms (gp_Trsf) kept in the build spec as a 3 x 4 matrix (the 'frame' transform every MT move uses), so a moved
copy is the base solid with a location: no geometry is copied. Copies kept together are a multi-body part (a compound), the way a cut
that splits a part keeps its pieces."""
import math

TOLERANCE = 1e-9


def _matrix(trsf):
    return [[trsf.Value(r, c) for c in range(1, 5)] for r in range(1, 4)]


def _trsf(matrix):
    from OCP.gp import gp_Trsf
    trsf = gp_Trsf()
    trsf.SetValues(*[value for row in matrix for value in row])
    return trsf


def _translation(vector):
    from OCP.gp import gp_Trsf, gp_Vec
    trsf = gp_Trsf()
    trsf.SetTranslation(gp_Vec(*vector))
    return trsf


def _rotation(start, end, angle):
    from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf
    trsf = gp_Trsf()
    trsf.SetRotation(gp_Ax1(gp_Pnt(*start), gp_Dir(*[b - a for a, b in zip(start, end)])), angle)
    return trsf


def _turn(source, target, about=None):
    """The shortest rotation (about the origin) taking one unit direction onto another; half a turn about `about` (or any square direction)
    when they are opposite."""
    from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Quaternion, gp_Trsf, gp_Vec
    trsf = gp_Trsf()
    dot = sum(a * b for a, b in zip(source, target))
    if dot < -1 + 1e-12:
        if about is None:
            pick = min(range(3), key=lambda i: abs(source[i]))
            helper = [0.0, 0.0, 0.0]
            helper[pick] = 1.0
            about = [source[1] * helper[2] - source[2] * helper[1], source[2] * helper[0] - source[0] * helper[2], source[0] * helper[1] - source[1] * helper[0]]
        trsf.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(*about)), math.pi)
        return trsf
    trsf.SetRotation(gp_Quaternion(gp_Vec(*source), gp_Vec(*target)))
    return trsf


def _frame_move(solid, trsf):
    from mtstudio.kernel.geometry_kernel import _transformed
    return _transformed(solid, kind='frame', matrix=_matrix(trsf))


def _kept_together(solid, parts, join=False):
    """Several placed copies of a solid as one multi-body part (or fused into one when join is set)."""
    from mtstudio.kernel.geometry_kernel import _carry, native_solid
    return _carry(native_solid({'op': 'p1_bodies', 'parts': parts, 'join': bool(join)}), solid)


def make_bodies(s):
    from mtstudio.kernel.geometry_bodies import _joined, compound, solids_of
    from mtstudio.kernel.geometry_kernel import _bodies, build_shape
    shapes = [build_shape(part) for part in s['parts']]
    if s.get('join'):
        return _bodies(_joined([solid for shape in shapes for solid in solids_of(shape)]), 'Pattern')
    return _bodies(compound(shapes), 'Copies')


# ---------------------------------------------------------------- move / copy
def op_move_copy(raw):
    """Move or copy a solid in one step: turned by `angle` about `axis` (when one is given), then shifted by (dx, dy, dz). With copy on, the
    original stays where it was and the result holds both bodies (a multi-body part); count copies makes that many, each moved again from
    the last (a row or a ring of copies)."""
    from mtstudio.kernel.geometry_kernel import _num, spec_of
    from mtstudio.kernel.geometry_upto import flag
    shift = [_num(raw.get(k, 0.0), k) for k in ('dx', 'dy', 'dz')]
    step = _translation(shift)
    angle = _num(raw.get('angle', 0.0), 'angle')
    if isinstance(raw.get('axis'), dict) and abs(angle) > 1e-12:
        from mtstudio.kernel.geometry_kernel import _line
        start, end = _line(raw['axis'])
        step = step.Multiplied(_rotation(start, end, angle))
    elif abs(angle) > 1e-12:
        raise ValueError('An angle needs an axis to turn about')
    if not flag(raw.get('copy')):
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
def _skips(values, rows, columns):
    """The places left empty, as (column, row) from 1. A whole number is an instance number the way LinearFeaturePattern counts them (row by row,
    the original is 0 and cannot be skipped); the older "column,row" text still works, and the two may be mixed in one list."""
    skipped = set()
    for value in values or []:
        if isinstance(value, bool):
            raise ValueError(f'Skip places are instance numbers or "column,row" text; {value!r} is neither')
        text = str(value).replace(';', ',').replace(' ', '')
        if isinstance(value, (int, float)) or text.lstrip('-').isdigit():
            number = int(float(text))
            if number == 0:
                raise ValueError('The original (instance 0) cannot be skipped')
            if not 1 <= number < rows * columns:
                raise ValueError(f'Skip instance {value!r} is outside the {columns} x {rows} pattern (1 to {rows * columns - 1}, row by row)')
            skipped.add((number % columns + 1, number // columns + 1))
            continue
        try:
            i, j = (int(part) for part in text.split(','))
        except ValueError:
            raise ValueError(f'Skip places are instance numbers (1, 2, ...) or "column,row" counting from 1, for example "2,3"; {value!r} is neither') from None
        if not (1 <= i <= columns and 1 <= j <= rows):
            raise ValueError(f'Skip place {value!r} is outside the {columns} x {rows} pattern')
        skipped.add((i, j))
    return skipped


def op_rectangular_pattern(raw):
    """A two-way grid of copies: countA along the first step (dxA, dyA, dzA) times countB along the second (dxB, dyB, dzB). skip lists places
    to leave empty as "column,row" counting from 1 (the original is "1,1"); skipInstances lists them as instance numbers, row by row, the way
    LinearFeaturePattern counts (the original is 0 and stays). The copies are one multi-body result, or one solid with join on
    (copies that touch or overlap fused); count is how many there are."""
    from mtstudio.kernel.geometry_kernel import _num, spec_of
    from mtstudio.kernel.geometry_upto import flag
    steps = [[_num(raw.get(k + suffix, 0.0), k + suffix) for k in ('dx', 'dy', 'dz')] for suffix in ('A', 'B')]
    counts = [int(_num(raw.get('count' + suffix, 1), 'count' + suffix)) for suffix in ('A', 'B')]
    if any(not 1 <= c <= 256 for c in counts) or counts[0] * counts[1] > 2048:
        raise ValueError('Each count must be 1 to 256, and at most 2048 copies in all')
    for count, step, name in zip(counts, steps, 'AB'):
        if count > 1 and math.sqrt(sum(c * c for c in step)) <= TOLERANCE:
            raise ValueError(f'The {name} step is zero: give dx{name}, dy{name} or dz{name}')
    skipped = _skips(list(raw.get('skip') or []) + list(raw.get('skipInstances') or []), counts[1], counts[0])
    parts = []
    for j in range(counts[1]):
        for i in range(counts[0]):
            if (i + 1, j + 1) in skipped:
                continue
            shift = [i * steps[0][k] + j * steps[1][k] for k in range(3)]
            parts.append(spec_of(raw['solid']) if i == 0 and j == 0 else spec_of(_frame_move(raw['solid'], _translation(shift))))
    if not parts:
        raise ValueError('Every place is skipped: nothing is left')
    solid = _kept_together(raw['solid'], parts, flag(raw.get('join'))) if len(parts) > 1 else raw['solid']
    return {'solid': solid, 'count': len(parts)}


# ---------------------------------------------------------------- align
def _feature(shape, point, facing, kind):
    """('plane', point, normal) for a flat face, ('axis', point, direction) for a round face or a straight edge."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Line
    from mtstudio.kernel import geometry_construct as gc
    if kind == 'edge':
        edge = gc.picked_edge(shape, point, facing)
        curve = BRepAdaptor_Curve(edge)
        if curve.GetType() == GeomAbs_Line:
            start, end = gc.straight(edge)
            return 'axis', start, gc._unit(gc._sub(end, start))
        if curve.GetType() == GeomAbs_Circle:
            circle = curve.Circle()
            return 'axis', gc._xyz(circle.Location()), gc._xyz(circle.Axis().Direction())
        raise ValueError('Align lines up straight edges and circular edges (by their axis); that edge is neither')
    face = gc.picked_face(shape, point, facing)
    from mtstudio.kernel.geometry_kernel import _face_normal
    normal = _face_normal(face)
    if normal is not None:
        origin, normal = gc.planar(face)
        return 'plane', origin, normal
    axis, _, _ = gc._revolution_axis(face)
    return 'axis', gc._xyz(axis.Location()), gc._xyz(axis.Direction())


ALIGN_MODES = ('mate', 'align')


def op_align(raw):
    """Align: move a solid so a face or edge of it (at) lines up with a face or edge of another solid (target, targetAt). Flat face to flat
    face: mode mate puts them face to face (normals opposite, as a part sits on another), align makes them face the same way in one plane;
    offset leaves a gap. Round face or edge to round face or edge: the axes are made one (concentric). Only the turn and shift needed are
    made: the body is not slid along the face or the axis."""
    from mtstudio.kernel import geometry_construct as gc
    from mtstudio.kernel.geometry_kernel import _num
    kind = str(raw.get('kind') or 'face').strip().lower()
    if kind not in ('face', 'edge'):
        raise ValueError('kind must be "face" or "edge"')
    mode = str(raw.get('mode') or 'mate').strip().lower()
    if mode not in ALIGN_MODES:
        raise ValueError('mode must be "mate" or "align"')
    offset = _num(raw.get('offset', 0.0), 'offset')
    near, facing = gc.picks(raw, 'at', 1)
    target_near, target_facing = gc.picks(raw, 'targetAt', 1)
    moving = _feature(gc.shape_of_input(raw.get('solid')), near[0], facing[0] if facing else None, kind)
    fixed = _feature(gc.shape_of_input(raw.get('target'), 'target'), target_near[0], target_facing[0] if target_facing else None, kind)
    if moving[0] != fixed[0]:
        raise ValueError(f'A {moving[0]} cannot be aligned with a {fixed[0]}: pick two flat faces, or two round faces or edges')
    _, p, d = moving
    _, q, e = fixed
    if moving[0] == 'plane':
        want = [-c for c in e] if mode == 'mate' else list(e)
        turn = _turn(d, want)
        moved = _apply(turn, p)
        shift = gc._mul(gc._dot(gc._sub(q, moved), e) + offset, e)
    else:
        want = list(e) if gc._dot(d, e) >= 0 else [-c for c in e]
        if mode == 'align' and gc._dot(d, e) < 0:
            want = list(e)
        turn = _turn(d, want)
        moved = _apply(turn, p)
        gap = gc._sub(q, moved)
        shift = gc._add(gc._sub(gap, gc._mul(gc._dot(gap, e), e)), gc._mul(offset, e))
    return _frame_move(raw['solid'], _translation(shift).Multiplied(turn))


def _apply(trsf, point):
    from OCP.gp import gp_Pnt
    moved = gp_Pnt(*point).Transformed(trsf)
    return [moved.X(), moved.Y(), moved.Z()]
