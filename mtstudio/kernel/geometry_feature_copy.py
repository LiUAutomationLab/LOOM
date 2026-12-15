"""Features copied onto their own body: mirrored (one feature, several, or a feature that is itself a mirror) and patterned
(a row or a ring of copies of a cut, hole or boss).

A feature is described as the steps it made on a body, each one copied by a list of rigid moves (mirror, translate, rotate):
- cut: a tool solid taken away (an extruded or revolved cut, a boolean difference); the copy cuts the moved tool, so drawings
  still see a cut and a round tool stays a cylinder (a hole);
- hole: a Hole wizard hole; the copy is a real hole at the moved point (with its note and record), a slot runs the moved way;
- change: any other feature (a boss joined by a union, a fillet): the material it removed and added, moved, taken off or added.

A result made here remembers all the steps it stands for (featureSteps), so mirroring a mirrored feature copies the original
and its mirror, as a CAD system mirrors a mirrored feature."""
import math

STEPS = 'featureSteps'


# ---------------------------------------------------------------- moves of points and directions
def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def move_point(p, move):
    kind = move['kind']
    if kind == 'mirror':
        d = _dot([a - o for a, o in zip(p, move['point'])], move['normal'])
        return [a - 2 * d * n for a, n in zip(p, move['normal'])]
    if kind == 'translate':
        return [a + v for a, v in zip(p, move['vector'])]
    start = move['axis_start']
    return [s + c for s, c in zip(start, _turn([a - s for a, s in zip(p, start)], move))]


def move_vector(v, move):
    kind = move['kind']
    if kind == 'mirror':
        d = _dot(v, move['normal'])
        return [a - 2 * d * n for a, n in zip(v, move['normal'])]
    if kind == 'translate':
        return list(v)
    return _turn(v, move)


def _turn(v, move):
    """v turned by the move's angle about its axis direction (Rodrigues)."""
    axis = [b - a for a, b in zip(move['axis_start'], move['axis_end'])]
    length = math.sqrt(_dot(axis, axis))
    k = [c / length for c in axis]
    c, s = math.cos(move['angle']), math.sin(move['angle'])
    cross = [k[1] * v[2] - k[2] * v[1], k[2] * v[0] - k[0] * v[2], k[0] * v[1] - k[1] * v[0]]
    along = _dot(k, v)
    return [v[i] * c + cross[i] * s + k[i] * along * (1 - c) for i in range(3)]


def moved_tool(tool, moves):
    """A cut's tool spec after the moves: a cylinder stays a cylinder (so drawings and flat patterns read a hole), any other tool is wrapped in transforms."""
    for move in moves:
        if tool.get('op') == 'cylinder':
            tool = {**tool, 'start': move_point(tool['start'], move), 'end': move_point(tool['end'], move)}
        else:
            tool = {'op': 'transform', 'base': tool, **move}
    return tool


# ---------------------------------------------------------------- what a feature did
def _before(spec):
    """The body a feature was applied to. A union of several solids at once (BooleanUnion tools) counts from its first target, so all its tools are the feature."""
    from mtstudio.kernel.geometry_kernel import _feature_input
    if spec.get('op') == 'boolean' and spec.get('kind') == 'union':
        while isinstance(spec.get('a'), dict) and spec['a'].get('op') == 'boolean' and spec['a'].get('kind') == 'union' and spec['a'].get('partial'):
            spec = spec['a']
    return _feature_input(spec)


def steps_of(feature):
    """The steps a feature's result stands for, each with no moves yet (the feature as it was made)."""
    from mtstudio.kernel.geometry_kernel import build_shape, spec_of
    after = spec_of(feature)
    remembered = feature.get(STEPS)
    if isinstance(remembered, dict) and remembered.get('of') == _identity(after):
        return [{**remembered['features'][index], 'moves': list(moves)} for index, moves in remembered['copies']]
    if after.get('op') == 'hole_wizard' and feature.get('holes'):
        record = {key: value for key, value in feature['holes'][-1].items() if key not in ('position', 'direction', 'edge', 'thickness')}
        notes = str((feature.get('properties') or {}).get('Holes') or '').split('; ')
        step = {'kind': 'hole', 'spec': after, 'at': list(after['at']), 'record': record, 'note': notes[-1], 'moves': []}
        if after.get('slotLength'):
            from mtstudio.kernel.geometry_frame import _end_face
            from mtstudio.kernel.geometry_holes import slot_axis
            _, face_normal = _end_face(build_shape(after['solid']), after['at'], after.get('facing'))
            step['run'] = list(slot_axis(face_normal, after.get('slotAngle', 0.0)))
        return [step]
    if after.get('op') == 'boolean' and after.get('kind') == 'difference':
        return [{'kind': 'cut', 'tool': after['b'], 'moves': []}]
    if after.get('op') == 'mirror_feature' and 'point' in after and 'before' in after:   # a mirrored change that no longer carries its steps
        original = {'kind': 'change', 'before': after['before'], 'after': after['after'], 'moves': []}
        return [original, {**original, 'moves': [{'kind': 'mirror', 'point': list(after['point']), 'normal': list(after['normal'])}]}]
    return [{'kind': 'change', 'before': _before(after), 'after': after, 'moves': []}]


def _identity(spec):
    """A short name for a build spec: the steps a result remembers belong to that result only, not to a later feature on it."""
    import hashlib
    from mtstudio.kernel.geometry_kernel import _canonical
    return hashlib.sha256(_canonical(spec).encode()).hexdigest()[:24]


def _remembered(spec, steps):
    """The steps a result stands for, each feature kept once with the moves of each of its copies (a result travels to the browser, so it stays small)."""
    features, copies = [], []
    for step in steps:
        bare = {key: value for key, value in step.items() if key != 'moves'}
        if bare not in features:
            features.append(bare)
        copies.append([features.index(bare), step['moves']])
    return {'of': _identity(spec), 'features': features, 'copies': copies}


def with_move(step, move):
    return {**step, 'moves': [*step['moves'], move]}


# ---------------------------------------------------------------- making a step again on a body
def apply_step(body, step):
    """The body with one moved step made on it."""
    from mtstudio.kernel.geometry_kernel import _boolean, _carry, native_solid, spec_of
    moves = step['moves']
    if step['kind'] == 'cut':
        return _boolean('difference')({'target': body, 'tool': {'build': moved_tool(step['tool'], moves)}})   # as any cut: a sheet remembers it
    if step['kind'] == 'hole':
        return _hole_again(body, step)
    on = spec_of(body)
    if on == step['after'] and len(moves) == 1 and moves[0]['kind'] == 'mirror':   # one mirror on the feature's own result: the spec Mirror feature always made
        spec = {'op': 'mirror_feature', 'before': step['before'], 'after': step['after'], 'point': moves[0]['point'], 'normal': moves[0]['normal']}
    else:
        spec = {'op': 'mirror_feature', 'before': step['before'], 'after': step['after'], 'on': on, 'moves': moves}
    return _carry(native_solid(spec), body)


def _hole_again(body, step):
    """A Hole wizard hole made again at the moved point: the face of the body nearest that point takes it, along its normal. Its note joins
    the Holes property and its record the hole list, as a hole placed by hand would. A slot runs in the moved direction."""
    from mtstudio.kernel.geometry_frame import _end_face
    from mtstudio.kernel.geometry_hardware import _hole_finish
    from mtstudio.kernel.geometry_holes import slot_axis
    from mtstudio.kernel.geometry_kernel import _carry, build_shape, native_solid, spec_of
    at, run = list(step['at']), step.get('run')
    for move in step['moves']:
        at = move_point(at, move)
        run = move_vector(run, move) if run else None
    spec = {**step['spec'], 'solid': spec_of(body), 'at': at}
    spec.pop('facing', None)      # the copy's face points its own way (a mirrored or turned hole)
    record = dict(step['record'])
    if run:
        _, new_normal = _end_face(build_shape(spec_of(body)), at)
        x, y = slot_axis(new_normal, 0.0), slot_axis(new_normal, math.pi / 2)
        angle = math.atan2(_dot(run, y), _dot(run, x)) % math.pi
        spec['slotAngle'] = 0.0 if abs(angle - math.pi) < 1e-9 else angle
        record['slot'] = {'length': spec['slotLength'], 'angle': spec['slotAngle']}
    return _hole_finish(_carry(native_solid(spec), body), {'spec': spec, 'note': step['note'], 'record': record})


def copies_on(body, steps, moves_list, what):
    """The body with every step made again for each move in moves_list; the result remembers the original steps and every copy."""
    from mtstudio.kernel.geometry_kernel import spec_of
    made = list(steps)
    for move in moves_list:
        for step in steps:
            copy = with_move(step, move)
            try:
                body = apply_step(body, copy)
            except ValueError as error:
                raise ValueError(f'{what}: {error}') from error
            made.append(copy)
    body[STEPS] = _remembered(spec_of(body), made)
    return body


# ---------------------------------------------------------------- the operations
def _plane_move(plane):
    from mtstudio.kernel.geometry_kernel import _direction, _num
    return {'kind': 'mirror', 'point': [_num(c, 'plane origin') for c in plane['origin']], 'normal': list(_direction(plane['normal'], 'plane normal'))}


def mirror_feature(raw):
    """One feature (or a chain of mirrored features) mirrored across a plane onto its own result."""
    feature = raw['feature']
    return _changed(feature, copies_on(feature, steps_of(feature), [_plane_move(raw['plane'])], 'Mirror feature'), 'Mirror feature')


def _changed(before, after, what):
    """`after`, refused when it is the same solid as `before`: the mirrored copy landed where the feature already is (it is symmetric about
    the plane), so the part would be unchanged with no word (hand build item 40: a Union's tool, symmetric about YZ, mirrored to no effect)."""
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _shape_volume, build_shape, spec_of
    old, new = build_shape(spec_of(before)), build_shape(spec_of(after))
    least = 1e-12 + 1e-9 * _shape_volume(old)
    if all(_shape_volume(_boolean_shape('difference', a, b)) <= least for a, b in ((new, old), (old, new))):
        raise ValueError(f'{what}: the mirrored copy lands on the feature itself (it is symmetric about this plane), so the part is unchanged. '
                         'Mirror across another plane, or check which feature is mirrored: for a Union it is what the union added (its tool)')
    return after


def _along_one_body(features, what):
    """The features in the order they were made, the last being the result the others lead to; refused when they are not on one body."""
    from mtstudio.kernel.geometry_kernel import _canonical, spec_of
    features = [f for f in features if f is not None]
    if not features:
        raise ValueError(f'{what}: list at least one feature (the result of a cut, hole, boss or fillet)')
    texts = [_canonical(spec_of(f)) for f in features]
    order = sorted(range(len(features)), key=lambda i: len(texts[i]))
    last = texts[order[-1]]
    for i in order[:-1]:
        if texts[i] not in last:
            raise ValueError(f'{what}: the features are not all on one body (each must lead to the last one, as cut1, then boss1 on cut1.solid)')
    return [features[i] for i in order]


def mirror_features(raw):
    """Several features along one body mirrored across a plane at once, onto the latest of them."""
    features = _along_one_body(raw.get('features') or [], 'Mirror features')
    steps = []
    for feature in features:
        for step in steps_of(feature):
            if step not in steps:
                steps.append(step)
    return _changed(features[-1], copies_on(features[-1], steps, [_plane_move(raw['plane'])], 'Mirror features'), 'Mirror features')


def _count(raw):
    from mtstudio.kernel.geometry_kernel import _num
    count = _num(raw['count'], 'count')
    if count != int(count) or count < 1:
        raise ValueError('Pattern count must be a whole number of at least 1 (the feature itself counts as one)')
    return int(count)


def linear_feature_pattern(raw):
    """count copies of a feature (the feature itself the first) spacing apart along a direction, on the feature's own body."""
    from mtstudio.kernel.geometry_kernel import _direction, _num
    count, spacing = _count(raw), _num(raw['spacing'], 'spacing')
    direction = _direction([raw['nx'], raw['ny'], raw['nz']], 'direction')
    if abs(spacing) <= 1e-12 and count > 1:
        raise ValueError('Linear feature pattern: the spacing must not be zero')
    moves = [{'kind': 'translate', 'vector': [c * spacing * i for c in direction]} for i in range(1, count)]
    feature = raw['feature']
    return copies_on(feature, steps_of(feature), moves, 'Linear feature pattern')


def circular_feature_pattern(raw):
    """count copies of a feature about an axis, spread evenly over angle (a full turn puts the last copy one step before the first)."""
    from mtstudio.kernel.geometry_kernel import _line, _num
    count, angle = _count(raw), _num(raw['angle'], 'angle')
    start, end = _line(raw['axis'])
    if abs(angle) <= 1e-12 and count > 1:
        raise ValueError('Circular feature pattern: the angle must not be zero')
    full = abs(abs(angle) - 2 * math.pi) < 1e-9 or abs(angle) > 2 * math.pi
    step = angle / count if full else angle / max(count - 1, 1)
    moves = [{'kind': 'rotate', 'axis_start': list(start), 'axis_end': list(end), 'angle': step * i} for i in range(1, count)]
    feature = raw['feature']
    return copies_on(feature, steps_of(feature), moves, 'Circular feature pattern')
