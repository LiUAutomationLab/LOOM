"""The chain of dimensions between the two faces of a gap, read from the model (dimensioning audit DM-139): through each part from the face that touches one neighbour to the
face that touches the next. Only faces that lie on each other join two parts; where nothing touches, that is said."""
from __future__ import annotations

import heapq

TOUCH = 2e-6      # metres


def _flat_faces(shape, way):
    """[(place along `way`, face, sense)] of the flat faces square to a direction."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Plane
    from mtstudio.kernel.geometry_construct import planar
    from mtstudio.kernel.geometry_surface_recipes import faces
    out = []
    for face in faces(shape):
        if BRepAdaptor_Surface(face).GetType() != GeomAbs_Plane:
            continue
        point, normal = planar(face)
        sense = sum(a * b for a, b in zip(normal, way))
        if abs(abs(sense) - 1) < 1e-6:
            out.append((sum(a * b for a, b in zip(point, way)), face, 1 if sense > 0 else -1))
    return out


def chain(bodies, picks) -> dict:
    """`bodies`: [(id, label, mesh, shape)]; `picks`: the two faces of the gap, [{'body', 'point'}]. Returns {'rows': [{'name', 'size_m', 'adds', 'tolerance'}], 'gap_m', 'parts'}."""
    from mtstudio.kernel.geometry_construct import planar, picked_face
    from mtstudio.kernel.geometry_measure import _gap
    if len(picks) != 2:
        raise ValueError('Click the two faces of the gap.')
    known = {key: number for number, row in enumerate(bodies) for key in (row[1], row[0])}
    ends = []
    for pick in picks:
        number = known.get(str(pick.get('body')))
        if number is None or not pick.get('point'):
            raise ValueError('Click the two faces on parts of this model.')
        face = picked_face(bodies[number][3], [float(c) for c in pick['point']], pick.get('facing') or None)
        try:
            point, normal = planar(face)
        except ValueError:
            raise ValueError('A gap is between two flat faces. Click flat ones.') from None
        ends.append((number, point, normal))
    (first, start, way), (last, end, other) = ends
    if abs(abs(sum(a * b for a, b in zip(way, other))) - 1) > 1e-6:
        raise ValueError('The two faces are not parallel, so there is no gap to add up.')
    gap = sum((b - a) * n for a, b, n in zip(start, end, way))
    if gap < 0:
        way, gap = [-c for c in way], -gap
    if gap < TOUCH:
        raise ValueError('The two faces touch: there is no gap between them.')
    place = lambda point: sum(a * b for a, b in zip(point, way))
    sides = [_flat_faces(row[3], way) for row in bodies]
    joins = [[] for _ in bodies]      # part -> [(place, the other part)] where a face of each lies on the other
    for a in range(len(bodies)):
        for b in range(a + 1, len(bodies)):
            for spot, face, sense in sides[a]:
                if any(abs(spot - spot2) <= TOUCH and sense == -sense2 and _gap(face, face2) <= TOUCH for spot2, face2, sense2 in sides[b]):
                    joins[a].append((spot, b))
                    joins[b].append((spot, a))
    # the fewest dimensions from the first face to the second: a node is a part and the place on it one stands at
    queue, seen = [(0, 0, first, place(start), ())], set()
    count, found = 0, None
    while queue:
        cost, _, part, spot, steps = heapq.heappop(queue)
        if (part, round(spot, 7)) in seen:
            continue
        seen.add((part, round(spot, 7)))
        if part == last and first != last:
            rest = place(end) - spot
            found = steps + (((part, rest),) if abs(rest) > TOUCH else ())
            break
        for there, neighbour in joins[part]:
            size = there - spot
            count += 1
            heapq.heappush(queue, (cost + (abs(size) > TOUCH), count, neighbour, there, steps + (((part, size),) if abs(size) > TOUCH else ())))
    if first == last:
        found = ((first, gap),)
    if found is None:
        raise ValueError(f'{bodies[first][1]} and {bodies[last][1]} are not joined by parts that touch in this direction. Type the rows, or bring the parts together first.')
    rows = [{'name': bodies[part][1], 'size_m': abs(size), 'adds': size > 0, 'tolerance': ''} for part, size in found]
    return {'rows': rows, 'gap_m': gap, 'parts': [bodies[part][1] for part, _ in found]}
