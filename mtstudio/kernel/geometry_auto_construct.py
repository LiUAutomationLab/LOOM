"""P14 automatic construction: a plane, an axis or a point from whatever is picked (faces, edges, corners), the method chosen from the
picks, the way SolidCraft's Plane, Axis and Point commands work out the construction themselves."""
import math

from mtstudio.kernel.geometry_model_options import _add, _mul, _pts, pick_kind


def _kinds(raw, least, most, what):
    from mtstudio.kernel import geometry_construct as gc
    shape = gc.shape_of_input(raw.get('solid'))
    near = _pts(raw, 'at')
    if not least <= len(near) <= most:
        raise ValueError(f'{what} takes {least} to {most} picks (at): click faces, edges or corners in the 3D view')
    return shape, near, [pick_kind(shape, p) for p in near]


def _edge_kind(edge):
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Line
    kind = BRepAdaptor_Curve(edge).GetType()
    return 'line' if kind == GeomAbs_Line else 'circle' if kind == GeomAbs_Circle else 'curve'


def _face_kind(face):
    from mtstudio.kernel.geometry_kernel import _face_normal
    if _face_normal(face) is not None:
        return 'flat'
    from mtstudio.kernel.geometry_construct import _revolution_axis
    try:
        return _revolution_axis(face)[2]
    except ValueError:
        return 'curved'


def _sig(kinds):
    """What each pick is: vertex, 'line edge' / 'circle edge' / 'curve edge', 'flat face' / 'cylinder face' / ..."""
    out = []
    for kind, found in kinds:
        out.append(kind if kind == 'vertex' else f'{_edge_kind(found)} edge' if kind == 'edge' else f'{_face_kind(found)} face')
    return out


def _one(kinds, kind):
    return next(found for k, found in kinds if k == kind)


ROUND = ('cylinder face', 'cone face', 'torus face', 'sphere face', 'revolution face')


def _auto_plane(raw):
    """A plane from 1 to 3 picks: a flat face gives the plane on it at the pick; a round face the tangent plane at the pick; two flat faces
    the plane halfway between them (or halving their angle); two straight edges the plane through both; a straight edge and a corner the
    plane through the edge and the corner; a flat face and a corner the plane parallel to the face through the corner; three corners the
    plane through them. method says which was used."""
    from mtstudio.kernel import geometry_construct as gc
    _, near, kinds = _kinds(raw, 1, 3, 'Automatic plane')
    sig = _sig(kinds)
    at = [{'coordinates': p} for p in near]
    solid = raw['solid']
    if sig == ['flat face']:
        point, normal = gc.surface_point(kinds[0][1], near[0])
        return {'plane': gc.plane_value(point, normal)['plane'], 'method': 'on face'}
    if len(sig) == 1 and sig[0].endswith('face'):
        return {'plane': gc.op_tangent_plane({'solid': solid, 'at': at})['plane'], 'method': 'tangent to face'}
    if sig == ['flat face', 'flat face']:
        return {'plane': gc.op_mid_plane({'solid': solid, 'at': at})['plane'], 'method': 'mid plane'}
    if sig == ['line edge', 'line edge']:
        return {'plane': gc.op_plane_through_edges({'solid': solid, 'at': at})['plane'], 'method': 'through edges'}
    if sorted(sig) == ['line edge', 'vertex']:
        a, b = gc.straight(_one(kinds, 'edge'))
        plane = gc.op_plane_through_axis_point({'axis': gc.line_value(a, b), 'point': gc.point_value(_one(kinds, 'vertex'))})['plane']
        return {'plane': plane, 'method': 'edge and point'}
    if sorted(sig) == ['flat face', 'vertex']:
        _, normal = gc.planar(_one(kinds, 'face'))
        return {'plane': gc.plane_value(_one(kinds, 'vertex'), normal)['plane'], 'method': 'parallel through point'}
    if sig == ['vertex', 'vertex', 'vertex']:
        first, second, third = (gc.point_value(found) for _, found in kinds)
        return {'plane': gc.op_plane_through_three_points({'first': first, 'second': second, 'third': third})['plane'], 'method': 'three points'}
    raise ValueError(f"No plane is made from {', '.join(sig)}: pick a flat or round face; two flat faces; two straight edges; an edge and a "
                     "corner; a flat face and a corner; or three corners")


# ---------------------------------------------------------------- Round 3 PF-037: a constraint per reference and a plane count
# SolidWorks' Plane takes up to three references, each with a constraint (coincident, parallel, perpendicular, at an angle, offset, mid
# plane) and a number of planes. AutoPlane keeps working the construction out when no constraint is given (constraints [] or all "auto",
# count 1: the plane is exactly as before); with constraints the plane is solved from them, and count > 1 gives that many planes, each one
# more `distance` along the normal (an offset) or one more `angle` about the hinge edge (an angle).
CONSTRAINTS = ('auto', 'coincident', 'parallel', 'perpendicular', 'angle', 'offset', 'mid')


def _norm(v):
    return math.sqrt(sum(c * c for c in v))


def _turned(vector, axis, angle):
    """`vector` turned by `angle` (radians) about the unit `axis` (Rodrigues)."""
    k, c, s = axis, math.cos(angle), math.sin(angle)
    cross = [k[1] * vector[2] - k[2] * vector[1], k[2] * vector[0] - k[0] * vector[2], k[0] * vector[1] - k[1] * vector[0]]
    dot = sum(a * b for a, b in zip(k, vector))
    return [vector[i] * c + cross[i] * s + k[i] * dot * (1 - c) for i in range(3)]


def _words(raw, picks):
    words = [str(w).strip().lower() or 'auto' for w in (raw.get('constraints') or [])]
    if len(words) > picks:
        raise ValueError(f'There are {len(words)} constraints for {picks} picks: give one constraint per pick (or fewer: the rest are auto)')
    bad = [w for w in words if w not in CONSTRAINTS]
    if bad:
        raise ValueError(f"Unknown plane constraint {bad[0]!r}: use one of {', '.join(CONSTRAINTS)}")
    return words + ['auto'] * (picks - len(words))


def _constrained_plane(raw, words):
    """(origin, normal, hinge, how) of the plane the picks and their constraints fix; hinge is the straight edge an angle turns about."""
    from mtstudio.kernel import geometry_construct as gc
    _, near, kinds = _kinds(raw, 1, 3, 'Plane')
    sig = _sig(kinds)
    normal, points, along, hinge, tilt_from, mids, how = None, [], [], None, None, [], []
    for (kind, found), what, word, pick in zip(kinds, sig, words, near):
        how.append(f'{word} {what}')
        if kind == 'face':
            if what != 'flat face':
                if word not in ('auto', 'coincident'):
                    raise ValueError(f'A round face can only be touched (coincident): {word} needs a flat face')
                plane = gc.op_tangent_plane({'solid': raw['solid'], 'at': [{'coordinates': pick}]})['plane']
                normal, points = list(plane['normal']), points + [list(plane['origin'])]
                continue
            point, n = gc.surface_point(found, pick)
            if word in ('auto', 'coincident'):
                normal = n
                points.append(point)
            elif word == 'parallel':
                normal = n
            elif word == 'offset':
                normal = n
                points.append(point)
            elif word == 'perpendicular':
                along.append(n)
            elif word == 'angle':
                tilt_from = (point, n)
            elif word == 'mid':
                mids.append(('face', pick))
        elif kind == 'edge':
            a, b = gc.straight(found)
            d = [b[i] - a[i] for i in range(3)]
            if word in ('auto', 'coincident', 'angle'):
                points += [a, b]
                along.append(d)
                hinge = (a, d)
            elif word == 'parallel':
                along.append(d)
            elif word == 'perpendicular':
                normal = d
                t = sum((pick[i] - a[i]) * d[i] for i in range(3)) / sum(c * c for c in d)
                points.append([a[i] + t * d[i] for i in range(3)])      # through the picked spot of the edge
            else:
                raise ValueError(f'An edge cannot be {word}: use coincident, parallel, perpendicular or angle')
        else:      # a corner
            if word in ('auto', 'coincident'):
                points.append(list(found))
            elif word == 'mid':
                mids.append(('vertex', list(found)))
            else:
                raise ValueError(f'A corner cannot be {word}: use coincident (through it) or mid (halfway between two corners)')
    if mids:
        if len(mids) != 2 or mids[0][0] != mids[1][0]:
            raise ValueError('Mid plane takes two flat faces or two corners, both marked mid')
        if mids[0][0] == 'face':
            plane = gc.op_mid_plane({'solid': raw['solid'], 'at': [{'coordinates': mids[0][1]}, {'coordinates': mids[1][1]}]})['plane']
            return list(plane['origin']), list(plane['normal']), None, how
        a, b = mids[0][1], mids[1][1]
        return [(a[i] + b[i]) / 2 for i in range(3)], [b[i] - a[i] for i in range(3)], None, how
    if tilt_from is not None:
        if hinge is None:
            raise ValueError('An angle needs a straight edge to turn about: pick an edge (coincident) as well as the face')
        axis = gc._unit(hinge[1], 'The hinge edge')
        base = tilt_from[1]
        base = [base[i] - sum(base[j] * axis[j] for j in range(3)) * axis[i] for i in range(3)]   # the face's normal square to the hinge
        if _norm(base) < 1e-9:
            raise ValueError('The hinge edge runs along the face normal: the angle has nothing to turn')
        return list(hinge[0]), _turned(gc._unit(base), axis, float(raw.get('angle') or 0.0)), (hinge[0], axis), how
    if normal is None:
        vectors = list(along) + [[p[i] - points[0][i] for i in range(3)] for p in points[1:]]
        for i, u in enumerate(vectors):
            for v in vectors[i + 1:]:
                n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
                if _norm(n) > 1e-9 * max(1.0, _norm(u) * _norm(v)):
                    normal = n
                    break
            if normal is not None:
                break
        if normal is None:
            raise ValueError('These picks and constraints do not fix one plane: add a pick, or change a constraint')
    unit = gc._unit(normal)
    for d in along:      # a direction the plane must hold: square to its normal
        if abs(sum(unit[i] * d[i] for i in range(3))) > 1e-6 * _norm(d):
            raise ValueError('The constraints disagree: a direction the plane must hold is not square to its normal')
    if not points:
        raise ValueError('The plane has a direction but nothing it passes through: add a corner or an edge (coincident), or make the face an offset')
    for p in points[1:]:
        if abs(sum(unit[i] * (p[i] - points[0][i]) for i in range(3))) > 1e-7 * max(1.0, _norm(p)):
            raise ValueError('The constraints disagree: the plane cannot pass through every pick marked coincident')
    return points[0], unit, None, how


def op_auto_plane(raw):
    """AutoPlane: the construction worked out from the picks (_auto_plane), or, with a constraint per pick, the plane they fix; `count`
    planes (each one more `distance` along the normal, or one more `angle` about the hinge); `planes` lists them, `plane` is the first."""
    from mtstudio.kernel import geometry_construct as gc
    count = int(raw.get('count') or 1)
    if not 1 <= count <= 32:
        raise ValueError('Number of planes must be 1 to 32')
    distance = float(raw.get('distance') or 0.0)
    picks = len(_pts(raw, 'at'))
    words = _words(raw, picks)
    if all(w == 'auto' for w in words) and count == 1 and not distance:
        out = _auto_plane(raw)
        return {**out, 'planes': [out['plane']]}
    if all(w == 'auto' for w in words):
        first = _auto_plane(raw)
        origin, normal, hinge, how = list(first['plane']['origin']), list(first['plane']['normal']), None, [first['method']]
        offset = True
    else:
        origin, normal, hinge, how = _constrained_plane(raw, words)
        offset = 'offset' in words
    if count > 1 and not offset and hinge is None:
        raise ValueError('More than one plane needs an offset (a face marked offset, and a distance) or an angle about an edge')
    planes = []
    for index in range(count):
        if hinge is not None:
            n = _turned(normal, hinge[1], index * float(raw.get('angle') or 0.0))
            planes.append(gc.plane_value(origin, n)['plane'])
        else:
            shift = distance * (index + 1) if offset else 0.0
            planes.append(gc.plane_value([origin[i] + normal[i] * shift for i in range(3)], normal)['plane'])
    return {'plane': planes[0], 'planes': planes, 'method': ', '.join(how) + (f', {count} planes' if count > 1 else '')}


def op_auto_axis(raw):
    """An axis from 1 or 2 picks: a round face gives its axis; a straight or circular edge its axis; a flat face the axis square out of it
    at the pick (length long); two corners the line through them; two flat faces the line where they meet; a corner and a flat face the
    axis square to the face through the corner. method says which was used."""
    from mtstudio.kernel import geometry_construct as gc
    from mtstudio.kernel.geometry_kernel import _num
    _, near, kinds = _kinds(raw, 1, 2, 'Automatic axis')
    sig = _sig(kinds)
    at = [{'coordinates': p} for p in near]
    solid = raw['solid']
    length = _num(raw.get('length') or 0.05, 'length', positive=True)
    if len(sig) == 1 and sig[0] in ROUND:
        return {'axis': gc.op_axis_through_round({'solid': solid, 'at': at})['axis'], 'method': 'round face'}
    if len(sig) == 1 and sig[0] in ('line edge', 'circle edge'):
        return {'axis': gc.op_axis_through_edge({'solid': solid, 'at': at})['axis'], 'method': 'edge'}
    if sig == ['flat face']:
        return {'axis': gc.op_axis_normal_to_face({'solid': solid, 'at': at, 'length': length})['axis'], 'method': 'normal to face'}
    if sig == ['vertex', 'vertex']:
        return {'axis': gc.line_value(kinds[0][1], kinds[1][1]), 'method': 'two points'}
    if sig == ['flat face', 'flat face']:
        planes = [gc.plane_value(*gc.planar(found))['plane'] for _, found in kinds]
        return {'axis': gc.op_axis_through_planes({'planeA': planes[0], 'planeB': planes[1], 'length': length})['axis'], 'method': 'two planes'}
    if sorted(sig) == ['flat face', 'vertex']:
        corner = _one(kinds, 'vertex')
        _, normal = gc.planar(_one(kinds, 'face'))
        return {'axis': gc.line_value(corner, _add(corner, _mul(length, normal))), 'method': 'normal through point'}
    raise ValueError(f"No axis is made from {', '.join(sig)}: pick a round face, an edge or a flat face; two corners; two flat faces; or a "
                     "corner and a flat face")


def op_auto_point(raw):
    """A point from 1 to 3 picks: a corner gives itself; a circular edge, a sphere or a torus its centre; any other edge or face the point
    of it under the pick; two edges where they cross; an edge and a face where the edge pierces the face; two corners the point halfway;
    three flat faces the point they share. method says which was used."""
    from mtstudio.kernel import geometry_construct as gc
    _, near, kinds = _kinds(raw, 1, 3, 'Automatic point')
    sig = _sig(kinds)
    at = [{'coordinates': p} for p in near]
    solid = raw['solid']
    if sig == ['vertex']:
        return {'point': gc.point_value(kinds[0][1]), 'method': 'vertex'}
    if sig in (['circle edge'], ['sphere face'], ['torus face']):
        return {'point': gc.op_point_at_centre({'solid': solid, 'at': at})['point'], 'method': 'centre'}
    if len(sig) == 1 and sig[0].endswith('edge'):
        from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
        from OCP.BRepExtrema import BRepExtrema_DistShapeShape
        from OCP.gp import gp_Pnt
        measure = BRepExtrema_DistShapeShape(BRepBuilderAPI_MakeVertex(gp_Pnt(*near[0])).Vertex(), kinds[0][1])
        return {'point': gc.point_value(gc._xyz(measure.PointOnShape2(1))), 'method': 'on edge'}
    if len(sig) == 1:
        point, normal = gc.surface_point(kinds[0][1], near[0])
        return {'point': gc.point_value(point, normal), 'method': 'on face'}
    if len(sig) == 2 and all(s.endswith('edge') for s in sig):
        return {'point': gc.op_point_through_edges({'solid': solid, 'at': at})['point'], 'method': 'edges cross'}
    if len(sig) == 2 and sorted(k for k, _ in kinds) == ['edge', 'face']:
        edge_at = [a for a, (k, _) in zip(at, kinds) if k == 'edge']
        face_at = [a for a, (k, _) in zip(at, kinds) if k == 'face']
        found = gc.op_point_at_edge_face({'solid': solid, 'at': edge_at, 'target': solid, 'targetAt': face_at})
        return {'point': found['point'], 'method': 'edge through face'}
    if sig == ['vertex', 'vertex']:
        return {'point': gc.point_value(_mul(0.5, _add(kinds[0][1], kinds[1][1]))), 'method': 'midpoint'}
    if sig == ['flat face', 'flat face', 'flat face']:
        planes = [gc.plane_value(*gc.planar(found))['plane'] for _, found in kinds]
        return {'point': gc.op_point_through_planes({'planeA': planes[0], 'planeB': planes[1], 'planeC': planes[2]})['point'], 'method': 'three planes'}
    raise ValueError(f"No point is made from {', '.join(sig)}: pick a corner, an edge or a face; two edges; an edge and a face; two corners; "
                     "or three flat faces")
