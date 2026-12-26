"""P14 (continued): holes, threads and cylinders placed by references, the automatic plane / axis / point, and the face frame the
plastic features use to stand on any face. See geometry_model_options for the rest."""
import math

from mtstudio.kernel.geometry_model_options import (TOLERANCE, _add, _cross, _dot, _first, _flag, _mul, _norm, _pts, _sub, _unit, pick_kind)


# ---------------------------------------------------------------- a point at distances from two edges of a face
def point_from_edges(shape, face_at, edge_at, distances):
    """The point on the flat face under `face_at` that lies distances[0] in from the first picked straight edge and distances[1] in from
    the second (measured square to each edge, within the face): a hole or a boss dimensioned from two sides of a plate."""
    from mtstudio.kernel import geometry_construct as gc
    if len(edge_at) != 2 or len(distances) != 2:
        raise ValueError('Position by edges takes two edge picks (edgeAt) and two distances (edgeDistances)')
    face = gc.picked_face(shape, face_at)
    origin, normal = gc.planar(face)
    rows, values = [], []
    for pick, distance in zip(edge_at, distances):
        start, end = gc.straight(gc.picked_edge(shape, pick))
        along = _unit(_sub(end, start), 'edge')
        if abs(_dot(along, normal)) > 1e-6:
            raise ValueError('Each reference edge must lie in the face (an edge of it, or one parallel to it)')
        inward = _cross(normal, along)
        if _dot(_sub(face_at, start), inward) < 0:
            inward = _mul(-1, inward)
        rows.append(inward)
        values.append(distance + _dot(start, inward))
    rows.append(normal)
    values.append(_dot(origin, normal))
    return solve3(rows, values, 'The two reference edges are parallel: pick two edges that cross (two sides of the face)'), normal


def solve3(rows, values, message):
    """x with rows[i] . x = values[i] (Cramer's rule)."""
    det = _dot(rows[0], _cross(rows[1], rows[2]))
    if abs(det) <= 1e-12:
        raise ValueError(message)
    columns = [_cross(rows[1], rows[2]), _cross(rows[2], rows[0]), _cross(rows[0], rows[1])]
    return [sum(values[k] * columns[k][i] for k in range(3)) / det for i in range(3)]


def op_point_from_edges(raw):
    """Point from edges: on the face picked by `at`, distances (two) in from the two straight edges picked by edgeAt."""
    from mtstudio.kernel import geometry_construct as gc
    from mtstudio.kernel.geometry_kernel import _num
    shape = gc.shape_of_input(raw.get('solid'))
    near = _pts(raw, 'at')
    if len(near) != 1:
        raise ValueError('Pick the face (at) the point lies on')
    distances = [_num(d, 'distances') for d in raw.get('distances') or []]
    point, normal = point_from_edges(shape, near[0], _pts(raw, 'edgeAt'), distances)
    return {'point': gc.point_value(point, normal)}


# ---------------------------------------------------------------- holes: up to a face, placed from two edges, tap ease-out
EASE_OUT = {'none': 0.0, 'standard': 2.5, 'short': 1.25}     # extra drilled depth past the full thread, in pitches (DIN 76-1 runout, normal / short)


def _face_plane_at(shape, point):
    from mtstudio.kernel import geometry_construct as gc
    return gc.planar(gc.picked_face(shape, point))


def _depth_to_face(shape, start, normal, target):
    """How far into the material (along -normal from start) a hole reaches the flat face under `target`."""
    origin, m = _face_plane_at(shape, target)
    across = _dot(normal, m)
    if abs(across) <= 1e-9:
        raise ValueError('The hole never reaches that face: it runs parallel to it')
    depth = _dot(_sub(start, origin), m) / across
    if depth <= TOLERANCE:
        raise ValueError('That face is not ahead of the hole: pick a face the hole runs into')
    return depth


def hole_more_wrap(impl):
    """Hole wizard with: edgeAt + edgeDistances (the hole placed on the picked face at distances from two edges), upToAt (drilled until it
    reaches a flat face: the depth is worked out) and easeOut (a tapped blind hole drilled past the thread by its runout)."""
    def run(raw):
        from mtstudio.kernel.geometry_frame import _end_face
        from mtstudio.kernel.geometry_hardware import HOLES, _hole_start
        from mtstudio.kernel.geometry_kernel import _num, picked_point, shape_of
        edges, to_face = _pts(raw, 'edgeAt'), _pts(raw, 'upToAt')
        ease = str(raw.get('easeOut') or 'none').strip().lower()
        if ease not in EASE_OUT:
            raise ValueError(f"easeOut must be one of: {', '.join(EASE_OUT)}")
        if not edges and not to_face and ease == 'none':
            return impl(raw)
        shape = shape_of(raw['solid'])
        at = picked_point(raw['at'])
        if edges:
            distances = [_num(d, 'edgeDistances') for d in raw.get('edgeDistances') or []]
            at, _ = point_from_edges(shape, at, edges, distances)
            raw = {**raw, 'at': {'coordinates': at}}      # on the face itself now; a plain click keeps its direction
        if to_face:
            face, normal = _end_face(shape, at)
            raw['depth'] = _depth_to_face(shape, _hole_start(face, normal, at), list(normal), to_face[0])
        if ease != 'none' and str(raw.get('kind') or '').strip().lower() == 'tapped':
            depth = _num(raw.get('depth', 0.0) or 0.0, 'depth', nonnegative=True)
            if depth > 0:
                size = str(raw['size']).strip().upper()
                raw['depth'] = depth + EASE_OUT[ease] * HOLES[size][1] / 1000
        return impl(raw)
    return run


def series_more_wrap(impl):
    """Hole series with upToAt (every hole drilled until it reaches that flat face) and easeOut (tapped blind holes drilled past the
    thread)."""
    def run(raw):
        from mtstudio.kernel.geometry_frame import _end_face
        from mtstudio.kernel.geometry_hardware import HOLES, _hole_start
        from mtstudio.kernel.geometry_kernel import _num, picked_point, shape_of
        to_face = _pts(raw, 'upToAt')
        ease = str(raw.get('easeOut') or 'none').strip().lower()
        if ease not in EASE_OUT:
            raise ValueError(f"easeOut must be one of: {', '.join(EASE_OUT)}")
        if not to_face and ease == 'none':
            return impl(raw)
        raw = dict(raw)
        if to_face:
            shape = shape_of(raw['solid'])
            depths = []
            for point in raw.get('at') or []:
                at = picked_point(point)
                face, normal = _end_face(shape, at)
                depths.append(_depth_to_face(shape, _hole_start(face, normal, at), list(normal), to_face[0]))
            if depths and max(depths) - min(depths) > 1e-7:
                raise ValueError('upToAt gives the holes different depths (the face is not square to them): drill them one at a time with Hole wizard')
            if depths:
                raw['depth'] = depths[0]
        if ease != 'none' and str(raw.get('kind') or '').strip().lower() == 'tapped':
            depth = _num(raw.get('depth', 0.0) or 0.0, 'depth', nonnegative=True)
            if depth > 0:
                raw['depth'] = depth + EASE_OUT[ease] * HOLES[str(raw['size']).strip().upper()][1] / 1000
        return impl(raw)
    return run


# ---------------------------------------------------------------- thread on a face: up to a face, both hands
def thread_more_wrap(impl):
    """Thread on face with upToAt (the thread runs from its start until it reaches the flat face picked: the length is worked out) and hand
    both (a right-hand and a left-hand thread crossing, cut as intersecting grooves when modeled)."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _num, _point, shape_of
        from mtstudio.kernel.geometry_thread_forms import _face_facts
        to_face = _pts(raw, 'upToAt')
        hand = str(raw.get('hand') or 'right').strip().lower()
        if not to_face and hand != 'both':
            return impl(raw)
        if to_face:
            shape = shape_of(raw['solid'])
            near = list(_point((raw.get('at') or [None])[0], 'at'))
            origin, direction, _, low, high, _ = _face_facts(shape, near)
            offset = _num(raw.get('offset', 0.0) or 0.0, 'offset', nonnegative=True)
            if _flag(raw.get('reverse')):
                start, way = _add(origin, _mul(high - offset, direction)), _mul(-1, direction)
            else:
                start, way = _add(origin, _mul(low + offset, direction)), list(direction)
            plane_origin, m = _face_plane_at(shape, to_face[0])
            across = _dot(way, m)
            if abs(across) <= 1e-9:
                raise ValueError('The thread never reaches that face: the face is parallel to the thread axis')
            length = _dot(_sub(plane_origin, start), m) / across
            if length <= TOLERANCE:
                raise ValueError('That face is behind the start of the thread: pick a face the thread runs toward (or set reverse)')
            raw = {**raw, 'length': length}
        return impl(raw)
    return run


# ---------------------------------------------------------------- cylinder along X, Y, Z or a vector, or standing on a face
CYLINDER_DIRECTIONS = ('Z', 'X', 'Y', 'vector', 'face')


def op_cylinder_at(raw):
    """A cylinder from a base centre along X, Y or Z (or a vector, or out of a picked face), `height` long, by radius or diameter. On a face
    (direction face, `at` the pick) it stands on the face along its outward normal; edgeAt + edgeDistances place its centre on that face at
    distances from two edges."""
    from mtstudio.kernel import geometry_construct as gc
    from mtstudio.kernel.geometry_curves_solids import native_cylinder
    from mtstudio.kernel.geometry_feature_options import apply_operation, diameter_of
    from mtstudio.kernel.geometry_kernel import _num, _point
    direction = str(raw.get('direction') or 'Z').strip()
    if direction.lower() in ('x', 'y', 'z'):
        direction = direction.upper()
    if direction not in CYLINDER_DIRECTIONS:
        raise ValueError(f"direction must be one of: {', '.join(CYLINDER_DIRECTIONS)}")
    height = _num(raw.get('height', 0.01), 'height')
    if abs(height) <= TOLERANCE:
        raise ValueError('The cylinder needs a height')
    edges, near = _pts(raw, 'edgeAt'), _pts(raw, 'at')
    base = list(_point(raw['base'], 'base')) if isinstance(raw.get('base'), dict) else [0.0, 0.0, 0.0]
    if direction == 'face' or edges:
        if not near:
            raise ValueError('Pick the face the cylinder stands on (at)')
        shape = gc.shape_of_input(raw.get('solid'))
        if edges:
            base, normal = point_from_edges(shape, near[0], edges, [_num(d, 'edgeDistances') for d in raw.get('edgeDistances') or []])
        else:
            base, normal = gc.surface_point(gc.picked_face(shape, near[0]), near[0])
        axis = list(normal) if direction == 'face' else None
    else:
        axis = None
    if axis is None:
        if direction == 'vector':
            axis = _unit([_num(raw.get(k, 0.0) or 0.0, k) for k in ('dx', 'dy', 'dz')], 'vector (dx, dy, dz)')
        elif direction == 'face':
            raise ValueError('direction face needs the face picked (at)')
        else:
            axis = {'X': [1.0, 0.0, 0.0], 'Y': [0.0, 1.0, 0.0], 'Z': [0.0, 0.0, 1.0]}[direction]
    end = _add(base, _mul(height, axis))
    line = {'startPoint': {'coordinates': base}, 'endPoint': {'coordinates': end}}
    return apply_operation(native_cylinder(line, diameter_of(raw)), raw, 'Cylinder')


# ---------------------------------------------------------------- the points of a sketch (hole centres)
def op_sketch_points(raw):
    """The points drawn on their own in a sketch (not the ends of its lines or the centres of its arcs), in 3D, in the order drawn: give
    them to Hole series (at) for a hole at every sketch point. The sketch's plane output carries them."""
    plane = raw.get('plane') or {}
    found = [{'coordinates': list(p), 'direction': list(plane.get('normal') or [0.0, 0.0, 1.0])} for p in plane.get('sketchPoints') or []]
    return {'plane': plane, 'points': found, 'count': len(found)}


# ---------------------------------------------------------------- a flat face's outline as a profile (bring the face outline in)
def _wire_points(wire, face, per_curve=24):
    """The points round a wire in order (BRepTools_WireExplorer), straight edges by their ends, curved ones sampled."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepTools import BRepTools_WireExplorer
    from OCP.GeomAbs import GeomAbs_Line
    from OCP.TopAbs import TopAbs_REVERSED
    from mtstudio.kernel.geometry_construct import _xyz
    points = []
    explorer = BRepTools_WireExplorer(wire, face)
    while explorer.More():
        edge = explorer.Current()
        curve = BRepAdaptor_Curve(edge)
        a, b = curve.FirstParameter(), curve.LastParameter()
        count = 1 if curve.GetType() == GeomAbs_Line else per_curve
        run = [_xyz(curve.Value(a + (b - a) * k / count)) for k in range(count + 1)]
        if edge.Orientation() == TopAbs_REVERSED:
            run.reverse()
        points += run[:-1]
        explorer.Next()
    return points


def _whole_circle(wire):
    """The circle segment of a wire that is one full circle, else None."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepTools import BRepTools_WireExplorer
    from OCP.GeomAbs import GeomAbs_Circle
    from mtstudio.kernel.geometry_construct import _xyz
    explorer = BRepTools_WireExplorer(wire)
    curve = BRepAdaptor_Curve(explorer.Current())
    explorer.Next()
    if explorer.More() or curve.GetType() != GeomAbs_Circle:
        return None
    circle = curve.Circle()
    return {'kind': 'circle', 'center': list(_xyz(circle.Location())), 'radius': circle.Radius()}


def op_annular_sector(raw):
    """A ring sector in the plane x = centre x: true arcs about the centre at the two radii, joined by two straight ends. Angles from +y toward
    +z. `points` are `segments` + 1 places along each arc, outer arc first."""
    cx, cy, cz = (float(raw.get(k) or 0.0) for k in ('centerX', 'centerY', 'centerZ'))
    inner, outer, start, end = (float(raw[k]) for k in ('innerRadius', 'outerRadius', 'startAngle', 'endAngle'))
    count = int(raw.get('segments') or 16)
    if not 0 < inner < outer:
        raise ValueError(f'The inner radius ({inner * 1000:.4g} mm) must be smaller than the outer radius ({outer * 1000:.4g} mm)')
    if not 0 < end - start < 2 * math.pi - 1e-9:
        raise ValueError('The end angle must be more than the start angle, by less than 360 degrees')
    at = lambda r, a: [cx, cy + r * math.cos(a), cz + r * math.sin(a)]
    turns = [start + (end - start) * k / count for k in range(count + 1)]
    points = [at(outer, a) for a in turns] + [at(inner, a) for a in reversed(turns)]
    middle = (start + end) / 2
    loop = [{'kind': 'arc', 'a': at(outer, start), 'm': at(outer, middle), 'b': at(outer, end)},
            {'kind': 'line', 'a': at(outer, end), 'b': at(inner, end)},
            {'kind': 'arc', 'a': at(inner, end), 'm': at(inner, middle), 'b': at(inner, start)},
            {'kind': 'line', 'a': at(inner, start), 'b': at(outer, start)}]
    rows = [{'coordinates': p} for p in points]
    return {'points': rows, 'profile': {'points': rows, 'closed': True, 'representation': 'ring sector', 'loops': [loop], 'normal': [1.0, 0.0, 0.0],
                                        'samples': [points + points[:1]]}}


def op_face_outline(raw):
    """The outline of a flat face picked on a solid (at) as a closed profile on the face's plane, holes and all: the face outline brought
    into a sketch's place on creation, to extrude, cut or offset straight away. Its curves are the face's own: an arc stays an arc, a circle a
    circle, any other curve an exact B-spline. The plane is the face's, its normal out of the solid."""
    from mtstudio.kernel import geometry_construct as gc
    from mtstudio.kernel.sketch_more import reversed_segment, segments_of_wire
    from mtstudio.kernel.geometry_kernel import _face_wires
    shape = gc.shape_of_input(raw.get('solid'))
    near = _pts(raw, 'at')
    if len(near) != 1:
        raise ValueError('Pick the flat face (at) whose outline to bring in')
    face = gc.picked_face(shape, near[0])
    origin, normal = gc.planar(face)
    outer, holes = _face_wires(face)
    loops, samples = [], []
    for index, wire in enumerate([outer, *holes]):
        ring = _wire_points(wire, face)
        u = [1.0, 0.0, 0.0] if abs(normal[0]) < 0.9 else [0.0, 1.0, 0.0]
        u = _cross(normal, _cross(u, normal))
        v = _cross(normal, u)
        flat = [(_dot(p, u), _dot(p, v)) for p in ring]
        area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(flat, flat[1:] + flat[:1]))
        whole = _whole_circle(wire)
        segments = [whole] if whole else segments_of_wire(wire)
        if (area > 0) != (index == 0):        # the outer loop counter-clockwise about the normal, holes clockwise
            ring.reverse()
            segments = [reversed_segment(s) for s in reversed(segments)]
        ring = [[round(c, 12) for c in p] for p in ring]
        loops.append(segments)
        samples.append(ring + ring[:1])
    first = samples[0][:-1]
    thin = first if len(first) <= 128 else [first[i * len(first) // 128] for i in range(128)]
    profile = {'points': [{'coordinates': p} for p in thin], 'closed': True, 'representation': 'face outline', 'loops': loops, 'normal': list(normal), 'samples': samples}
    return {'profile': profile, 'plane': gc.plane_value(gc.surface_point(face, near[0])[0], normal)['plane']}
