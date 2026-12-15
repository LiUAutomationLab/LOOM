"""A size between two faces of a part that moves the second face (audit DM-115): for an imported body, or one whose own size is out of reach."""


def op_face_distance(raw):
    from mtstudio.kernel.geometry_construct import picked_face, picks, shape_of_input, surface_point
    from mtstudio.kernel.geometry_kernel import KERNEL
    from mtstudio.kernel.geometry_measure import describe
    shape, sides = shape_of_input(raw.get('solid')), []
    for key, what in (('fromAt', 'the face to measure from'), ('at', 'the face to move')):
        points, ways = picks(raw, key)
        if len(points) != 1:
            raise ValueError(f'Click {what} ({key}): one face')
        face = picked_face(shape, points[0], ways[0] if ways else None)
        if describe('face', face).get('type') != 'plane':
            raise ValueError(f'{what.capitalize()} must be flat. For a hole, change its own size or use Move face')
        sides.append(surface_point(face, points[0]))
    (start, way0), (point, way) = sides
    if abs(abs(sum(a * b for a, b in zip(way0, way))) - 1) > 1e-6:
        raise ValueError('The two faces are not parallel, so there is no distance between them')
    wanted = float(raw.get('distance') or 0)
    if wanted <= 0:
        raise ValueError('The distance must be more than 0')
    now = sum((a - b) * n for a, b, n in zip(point, start, way))
    if abs(now) < 1e-9:
        raise ValueError('The two faces are in one plane. Pick two faces with a distance between them')
    move = (wanted if now > 0 else -wanted) - now
    if abs(move) < 1e-9:
        return dict(raw['solid'])
    made = KERNEL['pressPull'][3]({'solid': raw['solid'], 'selector': '', 'at': raw['at'], 'distance': move, 'edgeAt': [], 'edgeShape': 'fillet'})
    return made


_INPUTS = {'solid': 'Solid', 'fromAt': 'List<Point>', 'at': 'List<Point>', 'distance': 'Length'}
KERNEL_OPS = {'faceDistance': (_INPUTS, {'solid': 'Solid'}, {key: 'inputs.' + key for key in _INPUTS}, op_face_distance, 'A face of a part moved until it is the typed distance from another face')}
