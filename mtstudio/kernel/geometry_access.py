"""Ladders, handrails and straight stairs (gap audit 2026-12-13, TR-030), built from frame members and plates so the cut list has every piece.

The limits that are warned about, each with its source, stand in Specs/access_limits.json: EN ISO 14122, the European rule for machines. Its text is not free, so
the numbers are those of its free sample pages and of what German and Swiss accident insurers and handbooks print of it. Check them against the rule that applies. Rungs, side rails, treads, stringers,
posts and the top rail are checked for strength by hand formulas (geometry_strength); fixings, welds, landings, brackets and cages are not.
The cage of a ladder and the landing of a stair are made in geometry_access_parts.
"""
from __future__ import annotations

import math

MM = 1000.0
UP = [0.0, 0.0, 1.0]


def _mm(value):
    return f'{MM * value:.4g}'


def _point3(value):
    return {'coordinates': [float(c) for c in value]}


def _members(lines, size, raw, rotation=0.0, corner='none'):
    """One frame member along each line (start, end)."""
    from mtstudio.kernel.geometry_kernel import KERNEL
    if not lines:
        return []
    return KERNEL['frameMember'][3]({'paths': [{'startPoint': _point3(a), 'endPoint': _point3(b)} for a, b in lines], 'size': size, 'width': 0.04, 'height': 0.04, 'wall': 0.003,
                                     'rotation': rotation, 'corner': corner, 'material': _material(raw)})['members']


def _coped(member, tubes, planes=()):
    """The member cut to the round of tubes it ends on (start, end, radius), after it is cut off at planes (point, way that stays)."""
    from mtstudio.kernel.geometry_frame import _add, _mul, _sub, _unit
    from mtstudio.kernel.geometry_kernel import _carry, native_solid, spec_of
    from mtstudio.kernel.geometry_plate_parts import _length_again
    spec = spec_of(member)
    for origin, normal in planes:
        spec = {'op': 'trim', 'solid': spec, 'origin': origin, 'normal': normal, 'keep': 'above'}
    for start, end, radius in tubes:
        way = _mul(0.1, _unit(_sub(end, start)))
        spec = {'op': 'boolean', 'kind': 'difference', 'a': spec, 'b': {'op': 'cylinder', 'start': _sub(start, way), 'end': _add(end, way), 'radius': radius}}
    made = _carry(native_solid(spec), member)
    made['properties'] = {**_length_again(member, made), 'End cuts': 'cut to the tube'}
    return made


def _round_tube(row, what):
    if row[1]['profile'] != 'CHS':
        raise ValueError(f'{what} is a round tube, such as CHS 42.4x3.2 (got {row[0]})')
    return row


def _material(raw):
    return str(raw.get('material') or 'Steel').strip()


def _place(raw):
    """(the point clicked, the way it faces, the way to its left), level."""
    from mtstudio.kernel.geometry_kernel import _num, _point
    at, angle = list(_point(raw['at'], 'at')) if raw.get('at') else [0.0, 0.0, 0.0], _num(raw.get('direction') or 0.0, 'direction')
    c, s = math.cos(angle), math.sin(angle)
    return at, [c, s, 0.0], [-s, c, 0.0]


def _size(raw, key, default):
    from mtstudio.kernel.geometry_frame_sections import profile_row
    return profile_row(str(raw.get(key) or default))


def _done(parts, said, **more):
    if said:
        parts[0]['warnings'] = [*(parts[0].get('warnings') or []), *said]
    return {'members': parts, **more}


def _length(raw, key, default, least, most):
    from mtstudio.kernel.geometry_kernel import _num
    value = _num(raw.get(key) if raw.get(key) is not None else default, key, nonnegative=True)
    if not least - 1e-9 <= value <= most + 1e-9:
        raise ValueError(f'{key} is {_mm(least)} to {_mm(most)} mm (got {_mm(value)})')
    return value


# ---------------------------------------------------------------- ladder
def op_ladder(raw):
    """A fixed ladder: `at` is the middle of its foot, `direction` the way a climber looks (toward the wall). The last rung is level with the landing."""
    from mtstudio.kernel.geometry_frame import _add, _mul
    at, ahead, left = _place(raw)
    height = _length(raw, 'height', 3.0, 0.5, 30.0)
    width, pitch = _length(raw, 'width', 0.45, 0.2, 1.0), _length(raw, 'rungPitch', 0.28, 0.15, 0.5)
    above, wall = _length(raw, 'above', 1.1, 0.0, 2.0), _length(raw, 'wallGap', 0.2, 0.0, 1.0)
    stile, side = _size(raw, 'stileSize', 'RHS 50x30x3')
    rung, bar = _size(raw, 'rungSize', 'CHS 26.9x2.6')
    if side['profile'] not in ('RHS', 'SHS', 'flat', 'CHS'):
        raise ValueError(f'The side rails are flat bar or tube (got {stile})')
    if bar['height'] > side['height'] + 1e-9:
        raise ValueError(f'The rung {rung} is wider than the side rail {stile}')
    count = max(1, math.ceil(height / pitch - 1e-6))      # never further apart than asked, and the last one level with the landing
    step, half = height / count, width / 2 + side['width'] / 2
    foot = lambda sign: _add(at, _mul(sign * half, left))
    # a member that stands up has its height along world X turned by rotation: the side rail's deep side runs with the way one climbs
    rotation = math.atan2(ahead[1], ahead[0])
    stiles = _members([(foot(sign), _add(foot(sign), _mul(height + above, UP))) for sign in (-1, 1)], stile, raw, rotation=rotation)
    round_ = side['profile'] == 'CHS'
    reach = half if round_ else width / 2      # a rung ends square on a flat side rail, and cut to the round of a tube
    rungs = _members([(_add(at, _mul(-reach, left), _mul(step * k, UP)), _add(at, _mul(reach, left), _mul(step * k, UP))) for k in range(1, count + 1)], rung, raw)
    if round_:
        rungs = [_coped(part, [(foot(sign), _add(foot(sign), _mul(height + above, UP)), side['width'] / 2) for sign in (-1, 1)]) for part in rungs]
    parts, said = [*stiles, *rungs], []
    caged, start = raw.get('cage') is True, _length(raw, 'cageStart', 2.2, 1.0, 10.0)
    if caged:
        from mtstudio.kernel.geometry_access_parts import cage
        if height + above - start < 0.3:
            raise ValueError(f'The side rails end {_mm(height + above)} mm above the floor and the cage starts at {_mm(start)}: a ladder this low needs no cage')
        tubes = [(_add(foot(sign), _mul(-0.1, UP)), _add(foot(sign), _mul(height + above + 0.1, UP)), side['width'] / 2) for sign in (-1, 1)] if round_ else []
        parts += cage(at, ahead, left, half if round_ else half + side['width'] / 2, tubes, start, height + above, _material(raw),
                      lambda lines, size, rotation: _members(lines, size, raw, rotation=rotation))
    if wall:
        reach = side['height'] / 2
        if wall <= reach + 0.005:
            raise ValueError(f'The wall is {_mm(wall)} mm from the rungs: the side rails alone take {_mm(reach)}')
        levels = max(2, math.ceil(height / 2.0) + 1)      # a pair of brackets at most 2 m apart
        heights = [0.25 + (height - 0.5) * k / (levels - 1) for k in range(levels)] if height > 0.75 else [height / 2]
        parts += _members([(_add(foot(sign), _mul(z, UP), _mul(reach, ahead)), _add(foot(sign), _mul(z, UP), _mul(wall, ahead))) for z in heights for sign in (-1, 1)], 'FL 50x8', raw, rotation=math.pi / 2)
    from mtstudio.kernel.geometry_access_parts import breaks, fall_protection
    if breaks('ladder rung pitch', step):
        said.append(f'The rungs stand {_mm(step)} mm apart: 225 to 300 mm is allowed (EN ISO 14122-4)')
    if breaks('ladder width', width):
        said.append(f'The ladder is {_mm(width)} mm wide inside: 400 to 600 mm is asked (EN ISO 14122-4)')
    if wall and breaks('ladder wall gap', wall):
        said.append(f'The wall is {_mm(wall)} mm from the rungs: at least 200 mm is asked (EN ISO 14122-4)')
    if breaks('ladder above landing', above):
        said.append(f'The side rails end {_mm(above)} mm above the landing: 1100 mm is asked, as a hold when stepping off (DGUV 208-032)')
    said += fall_protection(height, caged, start, above)
    from mtstudio.kernel.geometry_strength import check_ladder
    free = (heights[1] - heights[0] if len(heights) > 1 else height) if wall else height      # between two brackets, or from the floor to the landing
    return check_ladder(raw, _done(parts, said, rungs=count, spacing=step), width, bar, side, free)


# ---------------------------------------------------------------- handrail
def _mitres(bays, foot, far):
    """Where two bays meet at a corner post, the planes that part their middle rails: each stays on its own side."""
    from mtstudio.kernel.geometry_frame import _dot, _sub, _unit
    level = lambda p: _unit([p[0] - foot[0], p[1] - foot[1], 0.0])
    ways = [level(q if math.dist(p, foot) < 1e-6 else p) for p, q in bays if math.dist(p, foot) < 1e-6 or math.dist(q, foot) < 1e-6]
    mine = level(far)
    return [(foot, _unit(_sub(mine, way))) for way in ways if abs(_dot(mine, way)) < 0.9999]


def _on(p, a, b):
    return abs(math.dist(a, p) + math.dist(p, b) - math.dist(a, b)) < 1e-6


def op_handrail(raw):
    """Posts, a top rail, a middle rail and a toe board along points on the floor (or on the noses of a stair)."""
    from mtstudio.kernel.geometry_frame import _add, _cross, _mul, _sub, _unit
    from mtstudio.kernel.geometry_kernel import _point
    points = [list(_point(p, 'points')) for p in raw.get('points') or []]
    if len(points) < 2:
        raise ValueError('Click at least two points on the floor where the rail goes')
    closed = raw.get('closed') is True
    if closed and len(points) < 3:
        raise ValueError('A closed rail needs at least three points')
    height, most = _length(raw, 'height', 1.1, 0.5, 2.0), _length(raw, 'postPitch', 1.5, 0.3, 3.0)
    middle, toe = int(raw.get('middleRails') if raw.get('middleRails') is not None else 1), _length(raw, 'toeBoard', 0.0, 0.0, 0.3)
    if not 0 <= middle <= 5:
        raise ValueError(f'middleRails is 0 to 5 (got {middle})')
    post, tube = _round_tube(_size(raw, 'railSize', 'CHS 42.4x3.2'), 'railSize')
    thin = _round_tube(_size(raw, 'middleSize', 'CHS 33.7x3.2'), 'middleSize')
    if thin[1]['width'] > tube['width'] - 1e-3:
        raise ValueError(f'The middle rail {thin[0]} must be thinner than the posts {post}')
    runs = list(zip(points, points[1:] + points[:1])) if closed else list(zip(points, points[1:]))
    posts, bays, said = [], [], []
    from mtstudio.kernel.geometry_access_parts import breaks
    for a, b in runs:
        level = math.dist(a[:2], b[:2])
        if level < 2 * tube['width']:
            raise ValueError('Two of the points stand on or above each other: a rail needs them at least two posts apart')
        count = max(1, math.ceil(level / most - 1e-6))
        marks = [[p + (q - p) * k / count for p, q in zip(a, b)] for k in range(count + 1)]
        bays += zip(marks, marks[1:])
        posts += [mark for mark in marks if not any(math.dist(mark, other) < 1e-6 for other in posts)]
    lift = lambda p, z: _add(p, _mul(z, UP))
    top, radius = height - tube['width'] / 2, tube['width'] / 2
    rails = _members([(lift(a, top), lift(b, top)) for a, b in runs], post, raw, corner='miter')
    uprights = []
    for part, foot in zip(_members([(p, lift(p, top + 2 * radius)) for p in posts], post, raw), posts):
        mine = [(lift(a, top), lift(b, top)) for a, b in runs if _on(foot, a, b)]
        under = [_unit(_cross(_sub(b, a), _cross(UP, _sub(b, a)))) for a, b in mine]      # the post ends in the middle of the rail, then is cut to its round
        uprights.append(_coped(part, [(a, b, radius) for a, b in mine], [(lift(foot, top), _mul(-1.0, way)) for way in under]))
    lines = [(lift(a, top * k / (middle + 1)), lift(b, top * k / (middle + 1)), a, b) for a, b in bays for k in range(1, middle + 1)]
    bars = [_coped(part, [(foot, lift(foot, height), radius) for foot in (a, b)], [*_mitres(bays, a, b), *_mitres(bays, b, a)])
            for part, (_, _, a, b) in zip(_members([row[:2] for row in lines], thin[0], raw), lines)]
    boards = []
    if toe:
        from mtstudio.kernel.geometry_beam_joints import _piece
        for a, b in bays:
            if abs(a[2] - b[2]) > 1e-6:
                continue      # on a slope the stringer of the stair stops what rolls
            along = _unit(_sub(b, a))
            out, end = _unit(_cross(along, UP)), _mul(tube['width'] / 2, along)
            first, last = _add(a, end), _sub(b, end)
            boards.append(_piece([first, last, lift(last, toe), lift(first, toe)], out, 0.005, 'toe board', _material(raw)))
        if breaks('toe board', toe):
            said.append(f'The toe board is {_mm(toe)} mm high: at least 100 mm is asked (EN ISO 14122-3)')
    if any(abs(a[2] - b[2]) < 1e-6 for a, b in runs) and breaks('rail height', height):
        said.append(f'The rail is {_mm(height)} mm high: at least 1100 mm is asked along a floor (EN ISO 14122-3)')
    if middle == 0:
        said.append('There is no middle rail: one half way is asked, with at most 500 mm open above and below it (EN ISO 14122-3)')
    from mtstudio.kernel.geometry_strength import check_rail
    return check_rail(raw, _done([*rails, *uprights, *bars, *boards], said, posts=len(posts)), max(math.dist(a[:2], b[:2]) for a, b in bays), height, tube)


# ---------------------------------------------------------------- stair
def op_stair(raw):
    """A straight flight, or two with a landing between them: two plate stringers and flat treads. `at` is the middle of its foot on the floor below the first
    nose, `direction` the way up."""
    from mtstudio.kernel.geometry_access_parts import TURNS, breaks, landing, limits
    from mtstudio.kernel.geometry_frame import _add, _mul
    at, ahead, left = _place(raw)
    rise, width = _length(raw, 'height', 2.0, 0.3, 12.0), _length(raw, 'width', 0.8, 0.3, 3.0)
    thick, tread = _length(raw, 'stringerThickness', 0.01, 0.003, 0.05), _length(raw, 'treadThickness', 0.008, 0.003, 0.1)
    riser = _length(raw, 'riser', 0.19, 0.1, 0.3)
    count = max(2, math.ceil(rise / riser - 1e-6))      # risers, all alike and never higher than asked
    step = rise / count
    going = _length(raw, 'going', 0.0, 0.0, 0.5) or round((0.63 - 2 * step) / 0.005) * 0.005      # 630 mm: one step of a walker is two risers and a going
    if going < 0.1:
        raise ValueError(f'Risers of {_mm(step)} mm leave a going of {_mm(going)} mm: make the risers lower')
    depth, slope = going + 0.02, math.atan2(step, going)
    over = 0.02
    least = (depth * math.tan(slope) + tread) * math.cos(slope) + 2 * over
    deep = _length(raw, 'stringerDepth', 0.0, 0.0, 1.0) or math.ceil(least / 0.005 - 1e-6) * 0.005
    if deep < least - 1e-9:
        raise ValueError(f'The stringers are {_mm(deep)} mm deep and the treads need {_mm(least)}')
    flights, turn = int(raw.get('flights') or 1), str(raw.get('turn') or TURNS[0]).strip()
    if flights not in (1, 2):
        raise ValueError(f'flights is 1 or 2 (got {flights}): put one stair on the landing of another for more')
    if turn not in TURNS:
        raise ValueError(f'turn is one of {", ".join(TURNS)} (got {turn})')
    material, wide = _material(raw), width + 2 * thick
    size = {'step': step, 'going': going, 'width': width, 'thick': thick, 'tread': tread, 'deep': deep, 'over': over, 'depth': depth, 'slope': slope}
    first, long = count if flights == 1 else (count + 1) // 2, 0.0
    parts, foot = _flight(at, ahead, left, first, size, material, False)
    if flights == 2:
        level = first * step
        if count - first < 2:
            raise ValueError(f'{count} risers are too few for two flights: each needs at least two')
        long = _length(raw, 'landing', 0.0, 0.0, 5.0) or max(wide, limits('stair landing')[0])
        _, foot = _flight(at, ahead, left, count - first, size, material, True, only_foot=True)
        more, up_at, way, side = landing(_add(at, _mul((first - 1) * going, ahead), _mul(level, UP)), ahead, left, level, long, wide, foot, turn, tread, thick,
                                         min(0.12, step - 2 * tread - 0.01), material,
                                         lambda lines, stock, rotation: _members(lines, stock, raw, rotation=rotation))
        parts += [*more, *_flight(up_at, way, side, count - first, size, material, True)[0]]
    said, degrees = [], math.degrees(slope)
    if breaks('stair slope', degrees):
        said.append(f'The stair climbs at {degrees:.3g} degrees: on a machine 30 to 38 is asked (EN ISO 14122-3)')
    if breaks('stair width', width):
        said.append(f'The stair is {_mm(width)} mm wide: on a machine at least 800 mm is asked (EN ISO 14122-3)')
    if breaks('stair step', going + 2 * step):
        said.append(f'Two risers and a going make {_mm(going + 2 * step)} mm: 600 to 660 mm is asked (EN ISO 14122-3)')
    if breaks('stair of one flight' if flights == 1 else 'stair flight', first * step):
        said.append(f'A flight climbs {first * step:.3g} m: at most 3 m is asked, or 4 m for a single one (EN ISO 14122-3)' + '. Set Flights to 2' * (flights == 1))
    if flights == 2 and long < max(limits('stair landing')[0], width) - 1e-9:
        said.append(f'The landing is {_mm(long)} mm long: at least {_mm(max(limits("stair landing")[0], width))} mm is asked, and never less than the stair is wide (EN ISO 14122-3)')
    from mtstudio.kernel.geometry_strength import check_stair
    return check_stair(raw, _done(parts, said, risers=count, riserHeight=step, goingUsed=going), width, depth, tread, (max(first, count - first) - 1) * going, deep, thick)


def _flight(at, ahead, left, count, size, material, cut, only_foot=False):
    """(the stringers and treads of one flight, how far its stringers stand on the floor past the first nose). cut: the stringers start upright at the first
    nose, so that on a landing nothing stands in the way; on the floor they run out in a tip."""
    from mtstudio.kernel.geometry_beam_joints import _piece
    from mtstudio.kernel.geometry_frame import _add, _mul
    step, going, width, thick, tread, deep, over, depth, slope = (size[key] for key in ('step', 'going', 'width', 'thick', 'tread', 'deep', 'over', 'depth', 'slope'))
    rise, end = count * step, (count - 1) * going
    nose = lambda x: step + x * step / going      # the line through the noses
    upper, lower = over / math.cos(slope), (deep - over) / math.cos(slope)
    at_height = lambda offset, z: (z - offset - step) * going / step
    flat = [(at_height(upper, 0.0), 0.0), (at_height(-lower, 0.0), 0.0), (end, nose(end) - lower), (end, rise), (at_height(upper, rise), rise)]
    foot = flat[1][0]
    if cut:
        front = min(0.0, foot - 0.05)
        flat = [(front, 0.0), *flat[1:], (front, nose(front) + upper)]
    if only_foot:
        return [], max(foot, 0.0)
    if flat[2][1] < 1e-6:
        raise ValueError('The flight is too short for stringers of this depth')
    spot = lambda x, y, z: _add(at, _mul(x, ahead), _mul(y, left), _mul(z, UP))
    parts = [_piece([spot(x, sign * (width + thick) / 2, z) for x, z in flat], left, thick, 'stringer', material) for sign in (-1, 1)]
    for k in range(1, count):
        front = (k - 1) * going
        parts.append(_piece([spot(x, y, k * step - tread / 2) for x, y in ((front, -width / 2), (front + depth, -width / 2), (front + depth, width / 2), (front, width / 2))], UP, tread, 'tread', material))
    return parts, max(foot, 0.0)
