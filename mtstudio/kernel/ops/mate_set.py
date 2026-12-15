"""Assemble (work package P9): a mate set, several mates between several parts solved together (SC104). The solver is in
mtstudio.kernel.geometry_mateset; the faces and edges are picked as Constrain picks them (geometry_mechanism.entity)."""
from __future__ import annotations


def _face_name(point):
    """The face's name written in a pick (Pick(..., "lid.pad"), audit AS-010), or None."""
    return point.get('face') if isinstance(point, dict) else None


def _listed(raw, key, count, default, what):
    items = list(raw.get(key) or [])
    if not items:
        return [default] * count
    if len(items) != count:
        raise ValueError(f'{key} has {len(items)} item{"s" if len(items) != 1 else ""}: give one {what} per mate ({count}), or leave it empty')
    return items


def _whole(value, key, index):
    if type(value) is float and value.is_integer():
        value = int(value)
    if type(value) is not int:
        raise ValueError(f'{key} item {index + 1} must be a whole number (0 is the fixed part, 1 the first part that moves)')
    return value


def read_mates(raw):
    """(the two picked entities of every mate where the parts are drawn, the mates as the solver takes them, the solids: the ground first). Also read by
    motion/linkage.py, which tells what the parts can still do."""
    from mtstudio.kernel.geometry_kernel import _num, _point
    from mtstudio.kernel.geometry_mechanism import ENTITIES, entity, origin_as
    ground, parts = raw['ground'], list(raw.get('parts') or [])
    if not parts:
        raise ValueError('A mate set needs at least one part that moves (parts)')
    kinds = [str(k).strip().lower() for k in raw.get('kinds') or []]
    if not kinds:
        raise ValueError('A mate set needs at least one mate: kinds lists one kind per mate (coincident, distance, angle, ...)')
    count = len(kinds)
    from_points, to_points = list(raw.get('fromPoints') or []), list(raw.get('toPoints') or [])
    if len(from_points) != count or len(to_points) != count:
        raise ValueError(f'{count} mates need {count} fromPoints and {count} toPoints (there are {len(from_points)} and {len(to_points)})')
    from_parts = [_whole(v, 'fromParts', i) for i, v in enumerate(_listed(raw, 'fromParts', count, 1, 'part number'))]
    to_parts = [_whole(v, 'toParts', i) for i, v in enumerate(_listed(raw, 'toParts', count, 0, 'part number'))]
    from_entities = [str(v).strip().lower() for v in _listed(raw, 'fromEntities', count, 'face', 'entity (face or edge)')]
    to_entities = [str(v).strip().lower() for v in _listed(raw, 'toEntities', count, 'face', 'entity (face or edge)')]
    distances = [_num(v, 'distances') for v in _listed(raw, 'distances', count, 0.0, 'distance')]
    angles = [_num(v, 'angles') for v in _listed(raw, 'angles', count, 0.0, 'angle')]
    flips = [bool(v) for v in _listed(raw, 'flips', count, False, 'flip')]
    solids = [ground, *parts]
    frames = str(raw.get('frames') or 'world').strip().lower()
    if frames not in ('world', 'parts'):
        raise ValueError('frames is "world" (the picks are where the parts stand) or "parts" (each pick is in the coordinates of its own part)')
    if frames == 'parts':      # where a part was set down before the set means nothing to its picks (GAP-090)
        from mtstudio.kernel.geometry_joint_options import own_frame
        from_points = [own_frame(solids[part])[0](value, 'fromPoints') if 0 <= part < len(solids) else value for part, value in zip(from_parts, from_points)]
        to_points = [own_frame(solids[part])[0](value, 'toPoints') if 0 <= part < len(solids) else value for part, value in zip(to_parts, to_points)]
    mates, picks = [], []
    for k in range(count):
        for what in (from_entities[k], to_entities[k]):
            if what not in ENTITIES:
                raise ValueError(f'Mate {k + 1}: an entity is face or edge, not {what!r}')
        for part in (from_parts[k], to_parts[k]):
            if not 0 <= part < len(solids):
                raise ValueError(f'Mate {k + 1}: part {part} does not exist (0 is the fixed part, 1 to {len(parts)} the parts that move)')
        source_point = list(_point(from_points[k], 'fromPoints'))
        source_pick = ({'kind': 'point', 'p': source_point} if kinds[k] == 'point on axis' else
                       entity(solids[from_parts[k]], source_point, 'edge' if kinds[k] == 'insert' else from_entities[k], facing=_facing(from_points[k]), name=_face_name(from_points[k])))
        target_pick = entity(solids[to_parts[k]], list(_point(to_points[k], 'toPoints')), 'edge' if kinds[k] == 'insert' else to_entities[k], facing=_facing(to_points[k]),
                             name=_face_name(to_points[k]))
        picks.append((origin_as(source_pick, kinds[k]), origin_as(target_pick, kinds[k])))
        mates.append({'kind': kinds[k], 'from': from_parts[k], 'to': to_parts[k], 'distance': distances[k], 'angle': angles[k], 'flip': flips[k]})
    return picks, mates, solids


def mate_set(raw):
    """MateSet: every mate at once. Part 0 is `ground` (it stays), parts 1.. are `parts` in order; mate k joins the face or edge picked at fromPoints[k]
    on part fromParts[k] (default 1) to the one picked at toPoints[k] on part toParts[k] (default 0)."""
    from mtstudio.kernel import geometry_mateset as solver
    from mtstudio.kernel.geometry_kernel import _transformed
    from mtstudio.kernel.geometry_mechanism import move_entity, start_moves
    if list(raw.get('kinds') or [''])[0] in ('lines', 'follow'):      # what mate lines write for a ring of parts (language/mt_mate_lines)
        from mtstudio.kernel import named_faces
        return (named_faces.ring if raw['kinds'][0] == 'lines' else named_faces.follow)(raw)
    picks, mates, solids = read_mates(raw)
    parts, from_parts, to_parts = solids[1:], [mate['from'] for mate in mates], [mate['to'] for mate in mates]
    from_points, to_points = list(raw['fromPoints']), list(raw['toPoints'])
    starts = start_moves(raw, 'starts', len(parts))      # the drag's start poses (AS-017): picked as drawn, solved from there
    if starts:
        picks = [tuple(move_entity(pick, starts[part - 1]) if part else pick for pick, part in zip(pair, (from_parts[k], to_parts[k])))
                 for k, pair in enumerate(picks)]
    fixed = {i for i, part in enumerate(parts, 1) if str((part.get('properties') or {}).get('Grounded', '')).lower() in ('yes', 'true')}
    result = solver.solve(picks, mates, len(parts), fixed=fixed)
    off = [(k, e) for k, e in enumerate(result['errors']) if e > solver.MET]
    if off:
        def size(k, e):
            return f'{e * result["scale"] * 1000:.3g} mm' if mates[k]['kind'] not in ('angle', 'parallel', 'perpendicular') else f'{e:.3g}'
        from mtstudio.kernel.mate_notes import part_word
        def between(k):      # the parts by name, from the clicks' own names (AS-081)
            names = [part_word(_face_name(points[k])) for points in (from_points, to_points)]
            return f' between {names[0]} and {names[1]}' if all(names) else ''
        names = ', '.join(f'mate {k + 1} ({mates[k]["kind"]}{between(k)}, {size(k, e)} off)' for k, e in off)
        raise ValueError(f'The mate set is over-constrained: no pose of the parts meets every mate. Still unmet: {names}. '
                         'Remove or change one of the mates that fight each other')
    moved = []
    for index, (solid, (R, t, c)) in enumerate(zip(parts, result['poses'])):
        shift = c + t - R @ c
        matrix = [[float(R[i][0]), float(R[i][1]), float(R[i][2]), float(shift[i])] for i in range(3)]
        if starts:
            first = starts[index]
            before = [[first.Value(r, col) for col in range(1, 5)] for r in range(1, 4)]
            matrix = [[sum(matrix[i][k] * before[k][j] for k in range(3)) + (matrix[i][3] if j == 3 else 0.0) for j in range(4)] for i in range(3)]
        moved.append(_transformed(solid, kind='frame', matrix=matrix))
    return {'solid': moved[0], 'solids': moved, 'freedom': result['freedom'], 'redundant': result['redundant'], 'status': solver.status(result)}


def _told_mate_set(raw):
    from mtstudio.kernel.mate_notes import told
    return told(mate_set)(raw)


KERNEL_OPS = {
    'mateSet': ({'ground': 'Solid', 'parts': 'List<Solid>', 'kinds': 'List<String>', 'fromParts': 'List<Integer>', 'fromPoints': 'List<Point>',
                 'fromEntities': 'List<String>', 'toParts': 'List<Integer>', 'toPoints': 'List<Point>', 'toEntities': 'List<String>',
                 'distances': 'List<Length>', 'angles': 'List<Angle>', 'flips': 'List<Boolean>', 'starts': 'List<Real>', 'frames': 'String'},
                {'solid': 'Solid', 'solids': 'List<Solid>', 'freedom': 'Integer', 'redundant': 'Integer', 'status': 'String'},
                {name: 'inputs.' + name for name in ('ground', 'parts', 'kinds', 'fromParts', 'fromPoints', 'fromEntities', 'toParts', 'toPoints', 'toEntities',
                                                     'distances', 'angles', 'flips', 'starts', 'frames')},
                _told_mate_set, 'Mate set: several mates between several parts solved together (least squares over rigid moves), with the freedom left and any conflict'),
}


def _facing(value):
    """The outward normal a picked point carries (Pick(x, y, z, nx, ny, nz)), so its face is found again after the part changes."""
    return value.get('direction') if isinstance(value, dict) else None
