"""P14: the rest of the SolidCraft options the Model-tab features lacked after P11 (tools/feature_gaps/options_gaps.py, results in
options_results_p14.py). Added to existing operations through ops/model_options_more.py (EXTENDS: names and saved models stay, the new inputs
default to today's result) and a few new operations.

Faces and edges are named by points near them (`at`-style picks), as everywhere in MT."""
import math

TOLERANCE = 1e-9


# ---------------------------------------------------------------- small vector helpers
def _sub(a, b):
    return [a[i] - b[i] for i in range(3)]


def _add(a, b):
    return [a[i] + b[i] for i in range(3)]


def _mul(k, a):
    return [k * c for c in a]


def _dot(a, b):
    return sum(a[i] * b[i] for i in range(3))


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _norm(a):
    return math.sqrt(_dot(a, a))


def _unit(a, what='direction'):
    size = _norm(a)
    if size <= 1e-15:
        raise ValueError(f'The {what} has no length')
    return [c / size for c in a]


def _turned(vector, axis, angle):
    """Rodrigues: `vector` turned by `angle` about the unit `axis`."""
    c, s = math.cos(angle), math.sin(angle)
    k = _dot(axis, vector)
    x = _cross(axis, vector)
    return [vector[i] * c + x[i] * s + axis[i] * k * (1 - c) for i in range(3)]


def _flag(value):
    from mtstudio.kernel.geometry_upto import flag
    return flag(value)


def _pts(raw, key):
    from mtstudio.kernel.geometry_kernel import picked_point
    values = raw.get(key) or []
    if isinstance(values, dict):
        values = [values]
    return [picked_point(point, key) for point in values]      # each keeps the way its face or edge pointed


def _first(values):
    values = [value for value in (values or []) if isinstance(value, dict)]
    return values[0] if values else None


def _profile_centre(profile):
    """The average of a profile's outline points (a polygon's corners or a sketch's sampled outer loop)."""
    from mtstudio.kernel.geometry_kernel import _point
    if profile.get('samples'):
        points = [list(p) for p in profile['samples'][0]]
    else:
        points = [list(_point(p)) for p in profile.get('points') or []]
    if not points:
        raise ValueError('The profile has no outline')
    return [sum(p[i] for p in points) / len(points) for i in range(3)]


def _with_op(made, raw, what):
    from mtstudio.kernel.geometry_feature_options import apply_operation
    return apply_operation(made, raw, what)


# ---------------------------------------------------------------- extrude: to a point, from an object, draft corner rule
def op_extrude_to_point(raw):
    """Extrude up to a vertex or a point: the solid ends on the plane through the point square to the extrusion (parallel to the profile's
    plane), plus offset past it (negative stops short). fromPlane starts it on another plane or face instead of the profile's plane."""
    from mtstudio.kernel.geometry_kernel import KERNEL, _point
    point = list(_point(raw['point'], 'point'))
    to_plane = {'origin': point, 'normal': list(raw['plane']['normal'])}
    return KERNEL['extrudeToPlane'][3]({**raw, 'toPlane': to_plane})


def from_plane_wrap(impl):
    """Extrude to plane started from another plane (a face's plane, an offset plane) instead of the profile's plane: the profile is
    extruded through, then trimmed by that plane, so the start face lies on it (tilted when the plane is)."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _extrude_by, _num, _transformed, native_solid, spec_of
        start = _first(raw.get('fromPlane'))
        if start is None:
            return impl(raw)
        n = _unit(list(raw['plane']['normal']), 'Extrusion')
        target, m = list(raw['toPlane']['origin']), _unit(list(raw['toPlane']['normal']), 'Target plane')
        origin = list(raw['plane'].get('origin') or [0.0, 0.0, 0.0])
        centre = _profile_centre(raw['profile'])
        centre = _sub(centre, _mul(_dot(_sub(centre, origin), n), n))       # on the profile plane
        along = _dot(n, m)
        if abs(along) < 1e-6:
            raise ValueError('The target plane is parallel to the extrusion direction')
        reach = _dot(_sub(target, origin), m) / along
        offset = _num(raw.get('offset', 0) or 0, 'offset')
        end = reach + (offset if reach >= 0 else -offset)
        direction = 1.0 if end >= 0 else -1.0
        s, sn = list(start['origin']), _unit(list(start['normal']), 'fromPlane')
        if abs(_dot(sn, n)) < 1e-6:
            raise ValueError('fromPlane is parallel to the extrusion direction: the extrusion never crosses it')
        begin = _dot(_sub(s, centre), sn) / _dot(n, sn)        # where the profile's axis crosses the start plane
        if (end - begin) * direction <= TOLERANCE:
            raise ValueError('fromPlane lies beyond the end of the extrusion')
        size = abs(end - begin) + abs(begin) + abs(end) + 1.0
        long = _transformed(_extrude_by(raw['profile'], raw['plane'], end + direction * size), kind='translate', vector=_mul(-direction * size, n))
        keep = _add(centre, _mul((begin + end) / 2, n))
        trimmed = native_solid({'op': 'p1_half_space', 'solid': spec_of(long), 'origin': s, 'normal': sn, 'keep': keep})
        return _with_op(trimmed, raw, 'Extrude to plane')
    return run


def extrude_from_plane(profile, plane, start, distance):
    """Project the profile along the extrusion direction, cap it at the start plane and its translated copy."""
    from itertools import product
    from mtstudio.kernel.geometry_kernel import _extrude_by, _transformed, native_solid, spec_of
    direction = _unit(list(plane['normal']), 'Extrusion')
    normal = _unit(list(start['normal']), 'Start plane')
    across = _dot(normal, direction)
    if abs(across) < 1e-8:
        raise ValueError('The extrusion direction is parallel to the start plane')
    stock = _extrude_by(profile, plane, distance)
    origin = start['origin']
    if abs(abs(across) - 1) < 1e-10:
        shift = _dot(_sub(origin, plane['origin']), normal) / across
        return _transformed(stock, kind='translate', vector=_mul(shift, direction))
    box = stock['bounds']
    levels = [_dot(_sub(origin, p), normal) / across for p in product(*zip(box[:3], box[3:]))]
    lo = min(levels) - 2 * abs(distance)
    hi = max(levels) + 2 * abs(distance)
    blank = _transformed(_extrude_by(profile, plane, hi-lo), kind='translate', vector=_mul(lo, direction))
    mid = _add(origin, _mul(distance/2, direction))
    for limit in (origin, _add(origin, _mul(distance, direction))):
        blank = native_solid({'op': 'p1_half_space', 'solid': spec_of(blank), 'origin': limit, 'normal': normal, 'keep': mid})
    return blank


DRAFT_CORNERS = ('round', 'natural', 'tangent')


def drafted_corners_wrap(impl):
    """Extrude drafted with the corner rule: round (the default, as before: Open CASCADE LocOpe_DPrism, where corners that grow apart are
    rounded, the outline offset with arcs) or natural (the side faces run on until they meet in sharp corners: Open CASCADE
    BRepOffsetAPI_MakeDraft with BRepBuilderAPI_RightCorner)."""
    def run(raw):
        from mtstudio.kernel.geometry_extrude_options import _loops_of
        from mtstudio.kernel.geometry_kernel import _num, native_solid, spec_of
        corners = str(raw.get('corners') or 'round').strip().lower()
        if corners not in DRAFT_CORNERS:
            raise ValueError(f"corners must be one of: {', '.join(DRAFT_CORNERS)}")
        if corners == 'round':
            return impl(raw)
        distance, angle = _num(raw['distance'], 'distance'), _num(raw['angle'], 'angle')
        if abs(distance) <= TOLERANCE:
            raise ValueError('Extrusion requires a nonzero distance')
        if abs(angle) >= math.pi / 2 - 1e-6:
            raise ValueError('The draft angle must be smaller than 90 degrees')
        loops, normal = _loops_of(raw['profile'], raw['plane'])
        plane_normal = _unit(list(raw['plane']['normal']), 'Extrusion')

        def side(height, tilt):
            direction = [c * (1 if height > 0 else -1) for c in plane_normal]
            return native_solid({'op': 'p14_sharp_draft', 'loops': loops, 'normal': normal, 'direction': direction, 'height': abs(height), 'angle': tilt, 'corners': corners})
        made = side(distance, angle)
        distance2 = _num(raw.get('distance2', 0.0) or 0.0, 'distance2', nonnegative=True)
        if distance2 > 1e-12:
            angle2 = _num(raw.get('angle2', 0.0) or 0.0, 'angle2')
            other = side(-distance2 if distance > 0 else distance2, angle2 if abs(angle2) > 1e-12 else angle)
            made = native_solid({'op': 'boolean', 'kind': 'union', 'a': spec_of(made), 'b': spec_of(other)})
        return _with_op(made, raw, 'Extrude drafted')
    return run


def make_sharp_draft(s):
    """The drafted walls of every loop (BRepOffsetAPI_MakeDraft, sharp corners), capped by the profile and the top outline and sewn."""
    if s.get('corners') == 'tangent':
        return make_tangent_draft(s)
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_RightCorner
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeDraft
    from OCP.ShapeAnalysis import ShapeAnalysis_FreeBounds
    from OCP.TopAbs import TopAbs_FACE, TopAbs_WIRE
    from OCP.TopExp import TopExp_Explorer
    from OCP.gp import gp_Dir
    from mtstudio.kernel.geometry_face_edit import as_solid
    from mtstudio.kernel.geometry_kernel import _face_wires, _sketch_face
    from mtstudio.kernel.kernel_options import sewing as new_sewing
    from mtstudio.kernel.occ_compat import occ_wire
    face = _sketch_face(s['loops'], s['normal'])
    outer, holes = _face_wires(face)
    direction, height, angle = s['direction'], s['height'], s['angle']
    up = gp_Dir(*direction)
    sewing = new_sewing()
    sewing.Add(face)
    tops = []
    for wire, grows in [(outer, -angle)] + [(hole, angle) for hole in holes]:
        # MakeDraft leans the walls away from the material for a positive angle: the outer wall leans out when the solid widens (MT's
        # negative angle), a hole's wall leans in
        draft = BRepOffsetAPI_MakeDraft(wire, up, abs(grows))
        draft.SetOptions(BRepBuilderAPI_RightCorner)
        draft.SetDraft(grows < 0)
        draft.Perform(height / math.cos(angle))
        if not draft.IsDone():
            raise ValueError('The drafted extrusion with sharp corners could not be built: try a smaller angle or distance')
        shell = draft.Shell()
        explorer = TopExp_Explorer(shell, TopAbs_FACE)
        while explorer.More():
            sewing.Add(explorer.Current())
            explorer.Next()
        bounds = ShapeAnalysis_FreeBounds(shell, 1e-6).GetClosedWires()
        explorer, best = TopExp_Explorer(bounds, TopAbs_WIRE), None
        while explorer.More():
            free = occ_wire(explorer.Current())
            explorer.Next()
            level = _wire_level(free, direction)
            if best is None or level > best[0]:
                best = (level, free)
        if best is None:
            raise ValueError('The drafted extrusion with sharp corners left no top outline')
        tops.append(best[1])
    top = BRepBuilderAPI_MakeFace(tops[0], True)
    for hole in tops[1:]:
        top.Add(occ_wire(hole.Reversed()))
    if not top.IsDone():
        raise ValueError('The top of the drafted extrusion could not be closed')
    sewing.Add(top.Face())
    sewing.Perform()
    return as_solid(sewing.SewedShape(), 'Extrude drafted')


def make_tangent_draft(spec):
    """Extend neighbouring walls along their terminal tangents until they meet."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeWire
    from OCP.ShapeBuild import ShapeBuild_ReShape
    from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Cone
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_face_edit import as_solid
    from mtstudio.kernel.kernel_options import sewing as new_sewing
    from mtstudio.kernel.geometry_extrude_options import _make_drafted_extrude
    from mtstudio.kernel.geometry_surface_recipes import faces, edges_of
    shape = _make_drafted_extrude(spec)
    reshape, sewing = ShapeBuild_ReShape(), new_sewing()
    replaced = []
    base = spec['loops'][0][0]
    origin = base['center'] if base['kind'] == 'circle' else base['a']
    for face in faces(shape):
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() != GeomAbs_Cone:
            continue
        apex = surface.Cone().Apex()
        # A conical wall drafted from an existing circular edge has an apex
        # outside the sketch plane. Only a cone born at a corner needs a join.
        if abs(_dot(_sub(list(apex.Coord()), origin), spec['direction'])) > 1e-7:
            continue
        for edge in edges_of(face):
            curve = BRepAdaptor_Curve(edge)
            if curve.GetType() != GeomAbs_Circle:
                continue
            start, end = curve.FirstParameter(), curve.LastParameter()
            arc = curve.Circle()
            if arc.Radius() < 1e-8:
                continue
            half_angle = (end - start) / 2
            if half_angle < 1e-6:
                continue
            if math.cos(half_angle) <= 1e-6:
                raise ValueError('The tangent walls at this corner do not meet at a finite distance')
            a, b, middle = curve.Value(start), curve.Value(end), curve.Value((start + end) / 2)
            centre = list(arc.Location().Coord())
            intersection = _add(centre, _mul(1 / math.cos(half_angle), _sub(list(middle.Coord()), centre)))
            tip = gp_Pnt(*intersection)
            wire = BRepBuilderAPI_MakeWire()
            wire.Add(BRepBuilderAPI_MakeEdge(a, tip).Edge())
            wire.Add(BRepBuilderAPI_MakeEdge(tip, b).Edge())
            from OCP.TopAbs import TopAbs_FORWARD
            reshape.Replace(edge.Oriented(TopAbs_FORWARD), wire.Wire())
            for first, last in ((a, tip), (tip, b)):
                triangle = BRepBuilderAPI_MakePolygon(apex, first, last, True)
                sewing.Add(BRepBuilderAPI_MakeFace(triangle.Wire()).Face())
            replaced.append(face)
    if not replaced:
        return shape
    for face in faces(shape):
        if not any(face.IsSame(old) for old in replaced):
            sewing.Add(reshape.Apply(face))
    sewing.Perform()
    return as_solid(sewing.SewedShape(), 'Tangent drafted extrusion')


def _wire_level(wire, direction):
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    props = GProp_GProps()
    BRepGProp.LinearProperties_s(wire, props)
    centre = props.CentreOfMass()
    return _dot([centre.X(), centre.Y(), centre.Z()], direction)


# ---------------------------------------------------------------- axis straight from an edge or a round face
def axis_from_pick(solid, at, what='axis'):
    """(start, end) of the axis a pick names on a solid: a round face's axis, a straight edge or a circular edge's axis. The pick is
    tried as an edge first when it lies on one, then as a face."""
    from mtstudio.kernel import geometry_construct as gc
    raw = {'solid': solid, 'at': [{'coordinates': list(at)}]}
    errors = []
    if _on_edge(gc.shape_of_input(solid), at):
        try:
            line = gc.op_axis_through_edge(raw)['axis']
            return line['startPoint']['coordinates'], line['endPoint']['coordinates']
        except ValueError as error:
            errors.append(str(error))
    try:
        line = gc.op_axis_through_round(raw)['axis']
        return line['startPoint']['coordinates'], line['endPoint']['coordinates']
    except ValueError as error:
        errors.append(str(error))
    raise ValueError(f'The {what} pick names no straight edge, circular edge or round face: ' + '; '.join(errors))


def _seam(edge, shape):
    """True for the seam of a closed face (a cylinder's join line): it is no edge a person picks."""
    from OCP.BRep import BRep_Tool
    from mtstudio.kernel.geometry_kernel import _unique_faces
    for face in _unique_faces(shape):
        if BRep_Tool.IsClosed_s(edge, face):
            return True
    return False


def pick_kind(shape, at):
    """What a pick lies on: ('vertex', vertex point), ('edge', edge), or ('face', face). A pick within a thousandth of the part's size of a
    corner or a (non-seam) edge names that; otherwise the face under it."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.TopAbs import TopAbs_VERTEX
    from OCP.TopExp import TopExp
    from OCP.gp import gp_Pnt
    from mtstudio.kernel import geometry_construct as gc
    from mtstudio.kernel.geometry_kernel import _unique_edges
    from mtstudio.kernel.occ_compat import occ_vertex
    from OCP.TopAbs import TopAbs_EDGE
    from mtstudio.kernel.occ_compat import occ_edge, shape_ancestor_map
    reach = 1e-3 * gc._diagonal(shape) + 1e-7
    ancestors = shape_ancestor_map()
    TopExp.MapShapesAndAncestors_s(shape, TopAbs_VERTEX, TopAbs_EDGE, ancestors)
    corners = []
    for i in range(1, ancestors.Extent() + 1):      # a corner is where an open edge ends: the lone vertex of a circle or a seam is none
        edges = [occ_edge(edge) for edge in ancestors.FindFromIndex(i)]
        if any(not BRep_Tool.IsClosed_s(edge) and not _seam(edge, shape) for edge in edges):
            corners.append(gc._xyz(BRep_Tool.Pnt_s(occ_vertex(ancestors.FindKey(i)))))
    if corners:
        best = min(corners, key=lambda p: math.dist(p, at))
        if math.dist(best, at) <= reach:
            return 'vertex', best
    probe = BRepBuilderAPI_MakeVertex(gp_Pnt(*at)).Vertex()
    found = []
    for edge in _unique_edges(shape):
        measure = BRepExtrema_DistShapeShape(probe, edge)
        if measure.IsDone() and measure.Value() <= reach and not _seam(edge, shape):
            found.append((measure.Value(), edge))
    if found:
        return 'edge', min(found, key=lambda row: row[0])[1]
    return 'face', gc.picked_face(shape, at)


def _on_edge(shape, at):
    return pick_kind(shape, at)[0] == 'edge'


def axis_input(raw, key='axis', solid_key='axisSolid', at_key='axisAt'):
    """The axis line of an operation: the line given, or, when the axis picks are given, the edge or round face they name."""
    near = _pts(raw, at_key)
    if near:
        if not isinstance(raw.get(solid_key), dict):
            raise ValueError(f'{at_key} picks an edge or round face of {solid_key}: give that solid')
        start, end = axis_from_pick(raw[solid_key], near[0])
        return {'startPoint': {'coordinates': start}, 'endPoint': {'coordinates': end}}
    if not isinstance(raw.get(key), dict):
        raise ValueError(f'Give the {key} (a line), or pick an edge or a round face for it ({at_key})')
    return raw[key]


def _signed_angle(a, b, axis):
    """The angle turning a onto b about the unit axis (right-hand rule), in [0, 2 pi)."""
    angle = math.atan2(_dot(_cross(a, b), axis), _dot(a, b))
    return angle if angle >= 0 else angle + 2 * math.pi


def revolve_more_wrap(impl):
    """Revolve with the axis taken straight from an edge or round face (axisSolid + axisAt), and turned up to a vertex or point (upTo) or up
    to a plane through the axis (upToPlane: a face's plane): the angle is worked out from where the profile is."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _line
        near, planes = _pts(raw, 'upTo'), [p for p in (raw.get('upToPlane') or []) if isinstance(p, dict)]
        to_face = _pts(raw, 'upToFaceAt')
        if not _pts(raw, 'axisAt') and not near and not planes and not to_face:
            return impl(raw)
        axis = axis_input(raw)
        raw = {**raw, 'axis': axis}
        from mtstudio.kernel.geometry_kernel import _num
        past = _num(raw.get('upToOffset', 0.0) or 0.0, 'upToOffset')     # Audit PF-023: turned that much past the end (negative: short of it)

        def beyond(angle):
            if abs(past) > 1e-12 and not 1e-9 < angle + past <= 2 * math.pi + 1e-9:
                raise ValueError('upToOffset takes the angle below zero or past a full turn: make it smaller')
            return min(angle + past, 2 * math.pi)
        if to_face:
            return impl({**raw, 'angle': beyond(_angle_to_face(impl, raw, to_face[0])), 'symmetric': False, 'angle2': 0.0})
        if near or planes:
            start, end = (list(c) for c in _line(axis))
            direction = _unit(_sub(end, start), 'axis')
            centre = _profile_centre(raw['profile'])

            def radial(point):
                rel = _sub(point, start)
                return _sub(rel, _mul(_dot(rel, direction), direction))
            here = radial(centre)
            if _norm(here) <= TOLERANCE:
                raise ValueError('The profile sits on the axis: there is no angle to turn it through')
            if near:
                there = radial(near[0])
                if _norm(there) <= TOLERANCE:
                    raise ValueError('The upTo point lies on the axis: pick a point off it')
                angle = _signed_angle(here, there, direction)
            else:
                normal = _unit(list(planes[0]['normal']), 'upToPlane')
                if abs(_dot(normal, direction)) > 1e-6:
                    raise ValueError('upToPlane must hold the axis (a plane through it): the profile turns until it lies in that plane')
                inside = _cross(normal, direction)          # a direction in the plane, square to the axis
                angle = min(a for a in (_signed_angle(here, inside, direction), _signed_angle(here, _mul(-1, inside), direction)) if a > 1e-9)
            if angle <= 1e-9:
                raise ValueError('The profile is already there: nothing to turn')
            raw = {**raw, 'angle': beyond(angle), 'symmetric': False, 'angle2': 0.0}
        return impl(raw)
    return run


def _angle_to_face(impl, raw, near):
    """The angle at which a revolved profile first meets a face of any shape (curved or skew): the profile is turned in steps of 3 degrees
    until the solid it sweeps touches the face, then the last step is halved down to 1e-7 rad. The face is the one of `upToSolid` under `near`."""
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from mtstudio.kernel import geometry_construct as gc
    from mtstudio.kernel.geometry_kernel import shape_of
    target = raw.get('upToSolid')
    if not isinstance(target, dict):
        raise ValueError('upToFaceAt needs upToSolid: the solid whose face the profile turns up to')
    face = gc.picked_face(shape_of(target), near)
    flat = {**raw, 'operation': 'new', 'targets': [], 'symmetric': False, 'angle2': 0.0}

    def touches(angle):
        swept = shape_of(impl({**flat, 'angle': angle}))
        measure = BRepExtrema_DistShapeShape(swept, face)
        measure.Perform()
        return measure.IsDone() and measure.Value() <= 1e-7

    step = math.radians(3.0)
    if touches(1e-4):
        raise ValueError('The profile already touches that face: nothing to turn')
    low, high = 1e-4, None
    angle = step
    while angle <= 2 * math.pi + 1e-9:
        if touches(angle):
            high = angle
            break
        low, angle = angle, angle + step
    if high is None:
        raise ValueError('The profile turns a full circle without meeting that face')
    while high - low > 1e-7:
        mid = (low + high) / 2
        low, high = (low, mid) if touches(mid) else (mid, high)
    return high


# ---------------------------------------------------------------- construct: a point on a plane, a tangent plane to a reference
def op_point_on_plane(raw):
    """A point lying on a plane (the 3D sketch On Plane rule): the given point (or the plane's origin) dropped square onto the plane, then
    slid u and v along the plane's own sketch axes."""
    from mtstudio.kernel.geometry_kernel import _num, _point
    from mtstudio.kernel.sketch import plane_basis
    origin, normal = list(raw['plane']['origin']), _unit(list(raw['plane']['normal']), 'plane')
    base = list(_point(raw['point'], 'point')) if isinstance(raw.get('point'), dict) else origin
    dropped = _sub(base, _mul(_dot(_sub(base, origin), normal), normal))
    u, v, _ = plane_basis(normal)
    du, dv = _num(raw.get('u', 0.0) or 0.0, 'u'), _num(raw.get('v', 0.0) or 0.0, 'v')
    return {'point': {'coordinates': [dropped[i] + du * u[i] + dv * v[i] for i in range(3)], 'direction': normal},
            'distance': _dot(_sub(base, origin), normal)}


def tangent_reference_wrap(impl):
    """Tangent plane tangent to a reference: parallel to a reference plane (reference), or through a line (referenceLine, an edge axis or a
    sketch line parallel to the round face's axis). Of the two tangent planes the one nearer the pick is taken."""
    def run(raw):
        from mtstudio.kernel.geometry_construct import _revolution_axis, _xyz, picked_faces, plane_value
        from mtstudio.kernel.geometry_kernel import _line
        plane, line = _first(raw.get('reference')), _first(raw.get('referenceLine'))
        if plane is None and line is None:
            return impl(raw)
        faces, near = picked_faces(raw, 1)
        axis, radius, kind = _revolution_axis(faces[0])
        if kind not in ('cylinder', 'sphere'):
            raise ValueError('A plane tangent to a reference works on a cylinder or a sphere face')
        o, d = _xyz(axis.Location()), _xyz(axis.Direction())
        pick = near[0]
        if plane is not None:
            n = _unit(list(plane['normal']), 'reference')
            if kind == 'cylinder':
                n = _sub(n, _mul(_dot(n, d), d))
                if _norm(n) <= 1e-9:
                    raise ValueError('The reference plane is square to the cylinder axis: no tangent plane is parallel to it')
                n = _unit(n)
            sign = 1.0 if _dot(_sub(pick, o), n) >= 0 else -1.0
            n = _mul(sign, n)
            foot = o if kind == 'sphere' else _add(o, _mul(_dot(_sub(pick, o), d), d))
            point = _add(foot, _mul(radius, n))
        else:
            if kind != 'cylinder':
                raise ValueError('A plane through a line tangent to a round face works on a cylinder')
            a, b = (list(c) for c in _line(line, 'referenceLine'))
            e = _unit(_sub(b, a), 'referenceLine')
            if _norm(_cross(e, d)) > 1e-6:
                raise ValueError('The reference line must be parallel to the cylinder axis')
            rel = _sub(a, o)
            w = _sub(rel, _mul(_dot(rel, d), d))           # from the axis out to the line, square to it
            dist = _norm(w)
            if dist < radius - 1e-9:
                raise ValueError('The reference line lies inside the cylinder: no tangent plane goes through it')
            w = _unit(w)
            side = _cross(d, w)
            beta = math.acos(max(-1.0, min(1.0, radius / dist)))
            options = [_add(_mul(math.cos(beta), w), _mul(s * math.sin(beta), side)) for s in (1.0, -1.0)]
            foot = _add(o, _mul(_dot(_sub(pick, o), d), d))
            n = min(options, key=lambda m: math.dist(_add(foot, _mul(radius, m)), pick))
            point = _add(foot, _mul(radius, n))
        if _flag(raw.get('flip')):
            n = _mul(-1, n)
        return plane_value(point, n)
    return run
