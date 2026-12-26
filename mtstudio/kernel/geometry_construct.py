"""Construction geometry from a model's own faces, edges and vertices (Model > Construct): reference planes, axes and points worked out
by Open CASCADE from what was picked, so they follow the part when it changes.

Faces and edges are named the way every MT feature names them: by a point near them (`at`, a Pick from the 3D view, plain or carrying the
direction of the face or edge that was clicked). Planes come back in the reference-plane shape ({'plane': {'origin', 'normal', 'datum'}}),
axes as Lines ({'startPoint', 'endPoint'}) and points as Points ({'coordinates'}); a point that has a natural direction (the axis of a
circle, the normal of a face) carries it as `direction`, so it can feed a DirectedPoint input as well."""
import math

TOLERANCE = 1e-9
PARALLEL = 1e-9            # sin of the angle below which two directions count as parallel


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
    if size <= TOLERANCE:
        raise ValueError(f'{what} is zero')
    return [c / size for c in a]


def _xyz(p):
    return [p.X(), p.Y(), p.Z()]


def _clean(values):
    return [0.0 if abs(c) < 1e-15 else float(c) for c in values]


def plane_value(origin, normal):
    from mtstudio.kernel.geometry_kernel import _datum
    return _datum(_clean(origin), _clean(_unit(normal, 'The plane normal')))


def line_value(start, end):
    if math.dist(start, end) <= TOLERANCE:
        raise ValueError('The axis has no length')
    return {'startPoint': {'coordinates': _clean(start)}, 'endPoint': {'coordinates': _clean(end)}}


def point_value(point, direction=None):
    value = {'coordinates': _clean(point)}
    if direction is not None:
        value['direction'] = _clean(_unit(direction))
    return value


# ---------------------------------------------------------------- reading inputs
def picks(raw, key='at', count=None):
    """The points of an `at` list (metres) and the direction each carries (or None)."""
    from mtstudio.kernel.geometry_kernel import _facing_of, _point
    values = raw.get(key) or []
    if isinstance(values, dict):
        values = [values]
    near = [list(_point(point, key)) for point in values]
    if count is not None and len(near) != count:
        raise ValueError(f'Pick {count} point{"s" if count > 1 else ""} in {key} ({len(near)} given): click on the model in the 3D view')
    return near, _facing_of(values)


def shape_of_input(solid, what='solid'):
    from mtstudio.kernel.geometry_kernel import shape_of
    if not isinstance(solid, dict):
        raise ValueError(f'{what} is required')
    return shape_of(solid)


def plane_of(plane, what='plane'):
    from mtstudio.kernel.geometry_kernel import _num
    if not isinstance(plane, dict) or 'normal' not in plane:
        raise ValueError(f'{what} is required')
    return [_num(c, what) for c in plane['origin']], _unit([_num(c, what) for c in plane['normal']], f'{what} normal')


def line_of(line, what='axis'):
    from mtstudio.kernel.geometry_kernel import _line
    if not isinstance(line, dict) or 'startPoint' not in line:
        raise ValueError(f'{what} is required')
    start, end = _line(line, what)
    return list(start), list(end)


def picked_face(shape, point, facing=None):
    from mtstudio.kernel.geometry_kernel import _select_faces
    if not facing and getattr(point, 'facing', None):      # a click that kept its direction (PickedPoint): the face is found again after it moved
        try:
            return picked_face(shape, list(point), point.facing)
        except ValueError:
            pass
    faces = _select_faces(shape, '', [point], [facing] if facing else None)
    if len(faces) != 1:
        raise ValueError(f'The point names {len(faces)} faces; pick a point inside one face')
    return faces[0]


def picked_edge(shape, point, facing=None):
    from mtstudio.kernel.geometry_kernel import _select_edges
    if not facing and getattr(point, 'facing', None):
        try:
            return picked_edge(shape, list(point), point.facing)
        except ValueError:
            pass
    edges = _select_edges(shape, 'all', [point], [facing] if facing else None)
    if len(edges) != 1:
        raise ValueError(f'{len(edges)} edges meet near the point; pick a point along one edge, away from its ends')
    return edges[0]


def picked_faces(raw, count, key='at', solid_key='solid'):
    shape = shape_of_input(raw.get(solid_key), solid_key)
    near, facing = picks(raw, key, count)
    return [picked_face(shape, p, facing[i] if facing else None) for i, p in enumerate(near)], near


def picked_edges(raw, count, key='at', solid_key='solid'):
    shape = shape_of_input(raw.get(solid_key), solid_key)
    near, facing = picks(raw, key, count)
    return [picked_edge(shape, p, facing[i] if facing else None) for i, p in enumerate(near)], near


def planar(face):
    """(point on the plane, outward unit normal) of a flat face, or an error."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from mtstudio.kernel.geometry_kernel import _face_normal
    normal = _face_normal(face)
    if normal is None:
        raise ValueError('That face is curved; pick a flat face')
    return _xyz(BRepAdaptor_Surface(face).Plane().Location()), list(normal)


def surface_point(face, near):
    """The point of a face's surface nearest to `near` and the outward unit normal there."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepGProp import BRepGProp_Face
    from OCP.ShapeAnalysis import ShapeAnalysis_Surface
    from OCP.gp import gp_Pnt, gp_Vec
    uv = ShapeAnalysis_Surface(BRep_Tool.Surface_s(face)).ValueOfUV(gp_Pnt(*near), 1e-9)
    here, vector = gp_Pnt(), gp_Vec()
    BRepGProp_Face(face).Normal(uv.X(), uv.Y(), here, vector)
    if vector.Magnitude() <= 1e-12:
        raise ValueError('The face has no normal at that point (a cone tip or a pole): pick another point')
    return _xyz(here), _unit(_xyz(vector))


def straight(edge):
    """(start, end) of a straight edge, or an error."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_Line
    curve = BRepAdaptor_Curve(edge)
    if curve.GetType() != GeomAbs_Line:
        raise ValueError('That edge is curved; pick a straight edge')
    return _xyz(curve.Value(curve.FirstParameter())), _xyz(curve.Value(curve.LastParameter()))


def _diagonal(shape):
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from mtstudio.kernel.occ_compat import bbox_limits
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    limits = bbox_limits(box)
    return math.dist(limits[:3], limits[3:])


def curve_wire(curve):
    """An Open CASCADE wire along a Curve value: a polyline, a rounded polyline (true arcs), an interpolated spline, an arc, or the sampled
    points of a section curve."""
    from mtstudio.kernel.geometry_kernel import _point, _spine_of
    from mtstudio.kernel.geometry_kernel import exact_path
    kind = str(curve.get('kind', ''))
    if not curve.get('arc') and exact_path(curve):      # a spiral, a fitted or joined curve, an edge: its exact edges
        from mtstudio.kernel.geometry_kernel import _exact_spine
        return _exact_spine(exact_path(curve))[0]
    if curve.get('arc'):      # a 3D arc (Arc3D): the exact circle through its three points
        from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire
        from OCP.GC import GC_MakeArcOfCircle
        from OCP.gp import gp_Pnt
        a, m, b = curve['arc']
        return BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(gp_Pnt(*a), gp_Pnt(*m), gp_Pnt(*b)).Value()).Edge()).Wire()
    if kind == 'rounded polyline':
        return _spine_of([tuple(_point(p)) for p in curve['points']], False, curve['radius'])[0]
    if 'interpolated' in kind:
        return _spine_of([tuple(_point(p)) for p in curve['points']], True)[0]
    if curve.get('samples') and len(curve.get('points') or []) <= 2 and kind not in ('polyline',):
        points = [tuple(p) for p in curve['samples']]
    else:
        points = [tuple(_point(p)) for p in curve['points']]
    clean = [points[0]] + [p for a, p in zip(points, points[1:]) if math.dist(a, p) > TOLERANCE]
    if len(clean) < 2:
        raise ValueError('The curve needs at least two distinct points')
    return _spine_of(clean, False)[0]


# ---------------------------------------------------------------- planes
def op_mid_plane(raw):
    """The plane halfway between two flat faces: between two parallel faces (a slab's mid-plane, for symmetric parts) it is parallel to
    them; between two faces that meet at an angle it is the plane that halves the angle, through the line where they meet."""
    faces, near = picked_faces(raw, 2)
    (p1, n1), (p2, n2) = planar(faces[0]), planar(faces[1])
    # the picks dropped onto their faces' planes: a point on each face plane
    q1 = _sub(near[0], _mul(_dot(_sub(near[0], p1), n1), n1))
    q2 = _sub(near[1], _mul(_dot(_sub(near[1], p2), n2), n2))
    middle = _mul(0.5, _add(q1, q2))
    across = _cross(n1, n2)
    if _norm(across) <= PARALLEL:      # parallel faces: the plane halfway between them
        if _dot(n1, n2) > 0 and abs(_dot(_sub(q2, q1), n1)) <= TOLERANCE:
            raise ValueError('The two faces lie in the same plane: pick two different planes')
        return plane_value(middle, n1)
    normal = _unit(_sub(n1, n2))          # halves the angle the material sits in
    # a point on the line where the two face planes meet, nearest to the middle of the picks
    from OCP.IntAna import IntAna_Int3Pln
    from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
    meet = IntAna_Int3Pln(gp_Pln(gp_Pnt(*p1), gp_Dir(*n1)), gp_Pln(gp_Pnt(*p2), gp_Dir(*n2)), gp_Pln(gp_Pnt(*middle), gp_Dir(*_unit(across))))
    line_point = _xyz(meet.Value())
    origin = _sub(middle, _mul(_dot(_sub(middle, line_point), normal), normal))
    return plane_value(origin, normal)


def op_plane_through_edges(raw):
    """The plane through two straight edges that lie in one plane (two parallel edges, or two that meet)."""
    edges, near = picked_edges(raw, 2)
    (a1, b1), (a2, b2) = straight(edges[0]), straight(edges[1])
    d1, d2 = _unit(_sub(b1, a1)), _unit(_sub(b2, a2))
    normal = _cross(d1, d2)
    if _norm(normal) <= PARALLEL:
        normal = _cross(d1, _sub(a2, a1))
        if _norm(normal) <= TOLERANCE * 10:
            raise ValueError('The two edges lie on one line: a plane through them is not fixed; pick a second edge off that line')
    normal = _unit(normal)
    if abs(_dot(_sub(a2, a1), normal)) > 1e-7:
        raise ValueError(f'The two edges are skew (they pass {abs(_dot(_sub(a2, a1), normal)) * 1000:.3g} mm apart): no plane holds both')
    return plane_value(_mul(0.5, _add(a1, b1)), normal)


def op_plane_through_axis_point(raw):
    """The plane that holds an axis and a point off it."""
    from mtstudio.kernel.geometry_kernel import _point
    source = raw.get('axisSource', 'line')
    if source == 'edge':
        axis = op_axis_through_edge(raw)['axis']
    elif source == 'round face':
        axis = op_axis_through_round(raw)['axis']
    else:
        axis = raw.get('axis')
    start, end = line_of(axis)
    point = list(_point(raw['point'], 'point'))
    normal = _cross(_sub(end, start), _sub(point, start))
    if _norm(normal) <= TOLERANCE * _norm(_sub(end, start)):
        raise ValueError('The point lies on the axis: a plane through them is not fixed')
    return plane_value(start, normal)


def op_plane_through_three_points(raw):
    """The plane through three points (Open CASCADE GC_MakePlane); the normal follows the right-hand rule from the first to the second to
    the third, and the origin is the first."""
    from OCP.GC import GC_MakePlane
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_kernel import _point
    points = [list(_point(raw[key], key)) for key in ('first', 'second', 'third')]
    maker = GC_MakePlane(*(gp_Pnt(*p) for p in points))
    if not maker.IsDone() or _norm(_cross(_sub(points[1], points[0]), _sub(points[2], points[0]))) <= 1e-12:
        raise ValueError('The three points lie on one line (or two are the same): they do not fix a plane')
    axis = maker.Value().Pln().Axis().Direction()
    normal = [axis.X(), axis.Y(), axis.Z()]
    if _dot(normal, _cross(_sub(points[1], points[0]), _sub(points[2], points[0]))) < 0:
        normal = _mul(-1, normal)
    return plane_value(points[0], normal)


def op_tangent_plane(raw):
    """The plane touching a face at the picked point (curved or flat): a sketch on a cylinder or sphere. The normal is the face's outward
    normal there (flip turns it in)."""
    from mtstudio.kernel.geometry_upto import flag
    faces, near = picked_faces(raw, 1)
    point, normal = surface_point(faces[0], near[0])
    return plane_value(point, _mul(-1, normal) if flag(raw.get('flip')) else normal)


def station(curve, distance=None, fraction=None):
    """(point, unit tangent, length) a distance along a curve (GCPnts_AbscissaPoint), or a fraction of its length."""
    from OCP.BRepAdaptor import BRepAdaptor_CompCurve
    from OCP.GCPnts import GCPnts_AbscissaPoint
    from OCP.gp import gp_Pnt, gp_Vec
    adaptor = BRepAdaptor_CompCurve(curve_wire(curve))
    length = GCPnts_AbscissaPoint.Length_s(adaptor)
    along = length * fraction if fraction is not None else distance
    if along < -1e-12 or along > length + 1e-9:
        raise ValueError(f'The curve is {length * 1000:.6g} mm long: there is no point {along * 1000:.6g} mm along it')
    along = min(max(along, 0.0), length)
    if along <= 1e-12:
        parameter = adaptor.FirstParameter()
    elif along >= length - 1e-12:
        parameter = adaptor.LastParameter()
    else:
        finder = GCPnts_AbscissaPoint(adaptor, along, adaptor.FirstParameter())
        if not finder.IsDone():
            raise ValueError('Open CASCADE could not find the point that far along the curve')
        parameter = finder.Parameter()
    here, tangent = gp_Pnt(), gp_Vec()
    adaptor.D1(parameter, here, tangent)
    return _xyz(here), _unit(_xyz(tangent), 'The curve tangent'), length


def op_plane_along_path(raw):
    """The plane square to a curve a distance along it (or a fraction of its length): sweep sections and cuts along a path. Its normal is the
    curve's direction there; point is where it crosses the curve."""
    from mtstudio.kernel.geometry_kernel import _num
    if not isinstance(raw.get('path'), dict):
        raise ValueError('path is required')
    mode = str(raw.get('measure') or 'distance').strip().lower()
    if mode not in ('distance', 'fraction'):
        raise ValueError('measure must be "distance" or "fraction"')
    if mode == 'fraction':
        fraction = _num(raw.get('fraction', 0.0), 'fraction')
        if not -1e-12 <= fraction <= 1 + 1e-12:
            raise ValueError('fraction must be between 0 and 1')
        point, tangent, _ = station(raw['path'], fraction=fraction)
    else:
        point, tangent, _ = station(raw['path'], distance=_num(raw.get('distance', 0.0), 'distance'))
    return {**plane_value(point, tangent), 'point': point_value(point, tangent)}


def op_perpendicular_plane(raw):
    """A plane square to something. With a plane: the plane that holds the axis and stands square to that plane (a wall on a floor line).
    Without one: the plane square to the axis through the point (its start when no point is given)."""
    from mtstudio.kernel.geometry_kernel import _point
    start, end = line_of(raw.get('axis'))
    direction = _unit(_sub(end, start))
    if isinstance(raw.get('plane'), dict):
        _, normal = plane_of(raw['plane'])
        across = _cross(direction, normal)
        if _norm(across) <= PARALLEL:
            raise ValueError('The axis is square to the plane: every plane through it is square to the plane; give a point instead')
        return plane_value(start, across)
    point = list(_point(raw['point'], 'point')) if isinstance(raw.get('point'), dict) else start
    return plane_value(point, direction)


# ---------------------------------------------------------------- axes
def _revolution_axis(face):
    """(gp_Ax1, radius, kind) of a cylinder, cone, torus, sphere or surface of revolution."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Sphere, GeomAbs_SurfaceOfRevolution, GeomAbs_Torus
    surface = BRepAdaptor_Surface(face)
    kind = surface.GetType()
    if kind == GeomAbs_Cylinder:
        return surface.Cylinder().Axis(), surface.Cylinder().Radius(), 'cylinder'
    if kind == GeomAbs_Cone:
        return surface.Cone().Axis(), surface.Cone().RefRadius(), 'cone'
    if kind == GeomAbs_Torus:
        return surface.Torus().Axis(), surface.Torus().MajorRadius(), 'torus'
    if kind == GeomAbs_Sphere:
        return surface.Sphere().Position().Axis(), surface.Sphere().Radius(), 'sphere'
    if kind == GeomAbs_SurfaceOfRevolution:
        return surface.AxeOfRevolution(), 0.0, 'revolution'
    raise ValueError('That face is not round: pick a cylinder, cone, torus or sphere face')


def _extent_along(shape, origin, direction, samples=24):
    """The lowest and highest reach of a shape's edges along a direction from an origin."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_edge
    from OCP.BRep import BRep_Tool
    low, high = math.inf, -math.inf
    explorer = TopExp_Explorer(shape, TopAbs_EDGE)
    while explorer.More():
        edge = occ_edge(explorer.Current())
        explorer.Next()
        if BRep_Tool.Degenerated_s(edge):
            continue
        curve = BRepAdaptor_Curve(edge)
        first, last = curve.FirstParameter(), curve.LastParameter()
        for k in range(samples + 1):
            reach = _dot(_sub(_xyz(curve.Value(first + (last - first) * k / samples)), origin), direction)
            low, high = min(low, reach), max(high, reach)
    return low, high


def _wall_at_rim(raw):
    """The round face whose rim the one pick lies on, or None: a hole is also clicked at its rim (hand-built assembly HA-004)."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_Circle
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopAbs import TopAbs_EDGE
    from mtstudio.kernel.geometry_kernel import _unique_faces
    from mtstudio.kernel.geometry_model_options import _pts, pick_kind
    picks = _pts(raw, 'at')
    shape = shape_of_input(raw.get('solid')) if len(picks) == 1 else None
    kind, rim = pick_kind(shape, [float(c) for c in picks[0]]) if shape is not None else (None, None)
    if kind != 'edge' or BRepAdaptor_Curve(rim).GetType() != GeomAbs_Circle:
        return None
    for face in _unique_faces(shape):
        explorer = TopExp_Explorer(face, TopAbs_EDGE)
        while explorer.More():
            if explorer.Current().IsSame(rim):
                try:
                    _revolution_axis(face)
                    return face
                except ValueError:
                    break
            explorer.Next()
    return None


def op_axis_through_round(raw):
    """The axis of a round face (cylinder, cone, torus, sphere, or any turned surface), as long as the face: for joints, patterns and
    Revolve. A torus axis or a sphere axis is as long as the ring or ball is wide. Radius is the face's radius (the cone's at its reference
    circle, the torus's centre radius)."""
    try:
        faces, _ = picked_faces(raw, 1)
        axis, radius, kind = _revolution_axis(faces[0])
    except ValueError:
        faces = [_wall_at_rim(raw)]
        if faces[0] is None:
            raise
        axis, radius, kind = _revolution_axis(faces[0])
    origin, direction = _xyz(axis.Location()), _xyz(axis.Direction())
    low, high = _extent_along(faces[0], origin, direction)
    if kind in ('torus', 'sphere') or high - low <= 1e-9:
        reach = radius if radius > 0 else 0.05
        low, high = min(low, -reach), max(high, reach)
    start, end = _add(origin, _mul(low, direction)), _add(origin, _mul(high, direction))
    if isinstance(raw.get('startNear'), dict):      # the end nearest this point starts the line (a hole's opening: a fastener's head goes there)
        if _starts_at_end(raw, start, end):
            start, end = end, start
    if raw.get('flip'):
        start, end = end, start
    stand = float(raw.get('standOff') or 0.0)    # the line starts this far out of the face's end: a screw's head on the parts it clamps
    if stand:
        if stand < 0:
            raise ValueError('standOff must not be negative')
        back = _unit(_sub(start, end))
        start = _add(start, _mul(stand, back))
    return {'axis': line_value(start, end), 'radius': radius}


def _starts_at_end(raw, start, end):
    """Whether startNear names the `end` of a round face's axis. A point on one of the two ends names it. When the part has changed since and the point lies on
    neither (a plate made thicker moved the counterbore's floor away from the click), the nearest end may be the wrong one, and a screw stood upside
    down in the part below (audit TR-068, 2026-12-13): then the way the click pointed decides (out of the hole at that end: hole_side.py writes it for a click
    on the hole's wall), or, for a plain point well inside the hole, the side the hole was made from."""
    from mtstudio.kernel.geometry_kernel import picked_point
    near = picked_point(raw['startNear'], 'startNear')
    out = _unit(_sub(end, start))      # the way out of the hole at its `end`
    place = _dot(_sub(list(near), start), out)
    length = math.dist(start, end)
    if 1e-5 < place < length - 1e-5:
        if near.facing and abs(_dot(near.facing, out)) > 0.7:
            return _dot(near.facing, out) > 0
        for hole in (raw['solid'].get('holes') or []) if not near.facing and 0.25 < place / length < 0.75 else ():
            away = _sub(hole['position'], start)
            across = _sub(away, _mul(_dot(away, out), out))
            if abs(_dot(hole['direction'], out)) > 0.999 and math.sqrt(_dot(across, across)) < 1e-5:
                return _dot(hole['direction'], out) < 0      # the hole goes in against the way out at its opening
    return math.dist(near, end) < math.dist(near, start)


def op_axis_normal_to_face(raw):
    """An axis standing square out of a face at the picked point (the face normal there), `length` long: a hole axis, a pin, a post."""
    from mtstudio.kernel.geometry_kernel import _num
    faces, near = picked_faces(raw, 1)
    point, normal = surface_point(faces[0], near[0])
    length = _num(raw.get('length', 0.05), 'length', positive=True)
    return {'axis': line_value(point, _add(point, _mul(length, normal)))}


def op_axis_through_planes(raw):
    """The line where two planes meet, `length` long and centred on the point of it nearest to the first plane's origin."""
    from mtstudio.kernel.geometry_kernel import _num
    from OCP.IntAna import IntAna_Int3Pln
    from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
    (o1, n1), (o2, n2) = plane_of(raw.get('planeA'), 'planeA'), plane_of(raw.get('planeB'), 'planeB')
    direction = _cross(n1, n2)
    if _norm(direction) <= PARALLEL:
        raise ValueError('The two planes are parallel: they never meet')
    direction = _unit(direction)
    meet = IntAna_Int3Pln(gp_Pln(gp_Pnt(*o1), gp_Dir(*n1)), gp_Pln(gp_Pnt(*o2), gp_Dir(*n2)), gp_Pln(gp_Pnt(*o1), gp_Dir(*direction)))
    if not meet.IsDone() or meet.IsEmpty():
        raise ValueError('Open CASCADE could not intersect the planes')
    centre = _xyz(meet.Value())
    half = _num(raw.get('length', 0.1), 'length', positive=True) / 2
    return {'axis': line_value(_sub(centre, _mul(half, direction)), _add(centre, _mul(half, direction)))}


def op_axis_through_edge(raw):
    """The axis an edge gives: a straight edge itself, end to end; a circular edge (a hole rim, a round end) the circle's axis through its
    centre, as long as the circle is wide."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Line
    edges, _ = picked_edges(raw, 1)
    curve = BRepAdaptor_Curve(edges[0])
    if curve.GetType() == GeomAbs_Line:
        return {'axis': line_value(*straight(edges[0]))}
    if curve.GetType() == GeomAbs_Circle:
        circle = curve.Circle()
        centre, direction = _xyz(circle.Location()), _xyz(circle.Axis().Direction())
        r = circle.Radius()
        return {'axis': line_value(_sub(centre, _mul(r, direction)), _add(centre, _mul(r, direction)))}
    raise ValueError('That edge is neither straight nor a circle: it gives no axis')


# ---------------------------------------------------------------- points
def op_point_at_vertex(raw):
    """The corner (vertex) of a solid nearest to the pick: a named vertex that follows the part, where picking only snaps to edges and faces."""
    from OCP.BRep import BRep_Tool
    from OCP.TopAbs import TopAbs_VERTEX
    from OCP.TopExp import TopExp
    from mtstudio.kernel.occ_compat import indexed_map_of_shape, occ_vertex
    shape = shape_of_input(raw.get('solid'))
    near, facing = picks(raw, 'at', 1)
    vertices = indexed_map_of_shape()
    TopExp.MapShapes_s(shape, TopAbs_VERTEX, vertices)
    corners = [occ_vertex(vertices.FindKey(index)) for index in range(1, vertices.Extent() + 1)]
    from mtstudio.kernel import pick_memory
    called, name = pick_memory.named('vertex', near[0], (facing or [None])[0], shape, corners)      # by the faces that meet there, however far it moved (audit SK-004)
    best, distance = None, math.inf
    for corner in called or corners:
        point = _xyz(BRep_Tool.Pnt_s(corner))
        gap = math.dist(point, near[0])
        if gap < distance:
            best, distance = point, gap
    if len(called) == 1:
        return {'point': point_value(best)}
    if name and pick_memory.REANCHORED.get() is not None:
        pick_memory.REANCHORED.get().append({'what': 'corner', 'point': list(near[0]), 'by': 'gone', 'name': name})
    reach = 0.05 * _diagonal(shape)
    if best is None or distance > reach:
        raise ValueError(f'No corner near the pick: the nearest is {distance * 1000:.3g} mm away (within {reach * 1000:.3g} mm is needed)')
    return {'point': point_value(best)}


def op_point_through_edges(raw):
    """Where two edges cross (Open CASCADE BRepExtrema_DistShapeShape). Edges that pass each other give the point halfway across the gap;
    distance is the gap (0 when they cross)."""
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    edges, _ = picked_edges(raw, 2)
    if edges[0].IsSame(edges[1]):
        raise ValueError('Both points name the same edge: pick two edges')
    measure = BRepExtrema_DistShapeShape(edges[0], edges[1])
    if not measure.IsDone() or measure.NbSolution() < 1:
        raise ValueError('Open CASCADE could not measure between the edges')
    a, b = _xyz(measure.PointOnShape1(1)), _xyz(measure.PointOnShape2(1))
    return {'point': point_value(_mul(0.5, _add(a, b))), 'distance': measure.Value()}


def op_point_through_planes(raw):
    """The one point three planes share (a corner of three faces, a datum point)."""
    from OCP.IntAna import IntAna_Int3Pln
    from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
    planes = [plane_of(raw.get(key), key) for key in ('planeA', 'planeB', 'planeC')]
    if abs(_dot(planes[0][1], _cross(planes[1][1], planes[2][1]))) <= 1e-9:
        raise ValueError('The three planes do not meet in one point (two are parallel, or all three share a line)')
    meet = IntAna_Int3Pln(*(gp_Pln(gp_Pnt(*o), gp_Dir(*n)) for o, n in planes))
    if not meet.IsDone() or meet.IsEmpty():
        raise ValueError('Open CASCADE could not intersect the planes')
    return {'point': point_value(_xyz(meet.Value()))}


def op_point_at_centre(raw):
    """The centre of the round thing nearest to the pick: a circular edge (a hole rim, a bolt circle, a fillet end), or a sphere or torus
    face. The point carries the circle's axis as its direction; radius is the circle's (the sphere's, the torus's centre radius)."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Ellipse, GeomAbs_Sphere, GeomAbs_Torus
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_kernel import _unique_edges, _unique_faces
    shape = shape_of_input(raw.get('solid'))
    near, facing = picks(raw, 'at', 1)
    vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*near[0])).Vertex()
    found, edges = [], _unique_edges(shape)
    from mtstudio.kernel import pick_memory
    called, _ = pick_memory.named('edge', near[0], (facing or [None])[0], shape, edges)      # the rim the file names, however far it moved (SK-125)
    for edge in called or edges:
        curve = BRepAdaptor_Curve(edge)
        if curve.GetType() in (GeomAbs_Circle, GeomAbs_Ellipse):
            measure = BRepExtrema_DistShapeShape(vertex, edge)
            if measure.IsDone():
                conic = curve.Circle() if curve.GetType() == GeomAbs_Circle else curve.Ellipse()
                radius = conic.Radius() if curve.GetType() == GeomAbs_Circle else conic.MajorRadius()
                found.append((measure.Value(), _xyz(conic.Location()), _xyz(conic.Axis().Direction()), radius))
    if called and found:
        _, centre, axis, radius = min(found, key=lambda row: row[0])
        return {'point': point_value(centre, axis), 'radius': radius}
    for face in _unique_faces(shape):
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() in (GeomAbs_Sphere, GeomAbs_Torus):
            measure = BRepExtrema_DistShapeShape(vertex, face)
            if measure.IsDone():
                if surface.GetType() == GeomAbs_Sphere:
                    sphere = surface.Sphere()
                    found.append((measure.Value() + 1e-9, _xyz(sphere.Location()), _xyz(sphere.Position().Direction()), sphere.Radius()))
                else:
                    torus = surface.Torus()
                    found.append((measure.Value() + 1e-9, _xyz(torus.Location()), _xyz(torus.Axis().Direction()), torus.MajorRadius()))
    if not found:
        raise ValueError('The solid has no circular edge, sphere or torus to take a centre from')
    distance, centre, axis, radius = min(found, key=lambda row: row[0])
    reach = 0.05 * _diagonal(shape)
    if distance > reach:
        raise ValueError(f'No circle, sphere or torus near the pick: the nearest is {distance * 1000:.3g} mm away')
    return {'point': point_value(centre, axis), 'radius': radius}


def _edge_curve(edge):
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    adaptor = BRepAdaptor_Curve(edge)
    first, last = adaptor.FirstParameter(), adaptor.LastParameter()
    curve = BRep_Tool.Curve_s(edge, first, last)      # the edge's curve with its placement applied
    if curve is None:
        raise ValueError('That edge has no 3D curve')
    return curve, first, last


def _closest(points, near):
    return min(points, key=lambda p: math.dist(p, near))


def op_point_at_edge_plane(raw):
    """Where an edge pierces a plane (Open CASCADE GeomAPI_IntCS). Extend lets a straight or curved edge run on past its ends to reach the
    plane. When it crosses more than once, the crossing nearest to the pick is taken; count says how many there are."""
    from OCP.Geom import Geom_Plane
    from OCP.GeomAPI import GeomAPI_IntCS
    from OCP.gp import gp_Dir, gp_Pnt
    from mtstudio.kernel.geometry_upto import flag
    edges, near = picked_edges(raw, 1)
    origin, normal = plane_of(raw.get('plane'))
    curve, first, last = _edge_curve(edges[0])
    meet = GeomAPI_IntCS(curve, Geom_Plane(gp_Pnt(*origin), gp_Dir(*normal)))
    if not meet.IsDone():
        raise ValueError('Open CASCADE could not intersect the edge with the plane')
    extend = flag(raw.get('extend'))
    span = abs(last - first)
    found = []
    for index in range(1, meet.NbPoints() + 1):
        u = meet.Parameters(index)[2]
        if extend or first - 1e-9 * max(1.0, span) <= u <= last + 1e-9 * max(1.0, span):
            found.append(_xyz(meet.Point(index)))
    if not found:
        raise ValueError('The edge does not reach the plane' + ('' if extend else ' (turn on extend to run it on past its ends)'))
    return {'point': point_value(_closest(found, near[0]), normal), 'count': len(found)}


def op_point_at_edge_face(raw):
    """Where an edge of one solid pierces a face of another (or the same) solid, exactly (GeomAPI_IntCS on the face's own surface, kept only
    inside the face). The crossing nearest to the edge pick is taken; count says how many there are."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepClass import BRepClass_FaceClassifier
    from OCP.GeomAPI import GeomAPI_IntCS
    from OCP.TopAbs import TopAbs_IN, TopAbs_ON
    from OCP.gp import gp_Pnt
    edges, near = picked_edges(raw, 1)
    target = raw.get('target') if isinstance(raw.get('target'), dict) else raw.get('solid')
    faces, _ = picked_faces({'solid': target, 'at': raw.get('targetAt')}, 1)
    face = faces[0]
    curve, first, last = _edge_curve(edges[0])
    meet = GeomAPI_IntCS(curve, BRep_Tool.Surface_s(face))
    if not meet.IsDone():
        raise ValueError('Open CASCADE could not intersect the edge with the face')
    found = []
    span = abs(last - first)
    for index in range(1, meet.NbPoints() + 1):
        u = meet.Parameters(index)[2]
        if not first - 1e-9 * max(1.0, span) <= u <= last + 1e-9 * max(1.0, span):
            continue
        point = meet.Point(index)
        state = BRepClass_FaceClassifier(face, point, 1e-7).State()
        if state in (TopAbs_IN, TopAbs_ON):
            found.append(_xyz(point))
    if not found:
        raise ValueError('The edge does not pierce that face')
    point = _closest(found, near[0])
    _, normal = surface_point(face, point)
    return {'point': point_value(point, normal), 'count': len(found)}


# ---------------------------------------------------------------- surface-surface intersection (B10)
def _line_span(origin, direction, limits):
    """The parameter range over which a line runs inside a box (slab method), or None."""
    low, high = -math.inf, math.inf
    for axis in range(3):
        if abs(direction[axis]) < 1e-15:
            if not limits[axis] - 1e-12 <= origin[axis] <= limits[axis + 3] + 1e-12:
                return None
            continue
        a = (limits[axis] - origin[axis]) / direction[axis]
        b = (limits[axis + 3] - origin[axis]) / direction[axis]
        low, high = max(low, min(a, b)), min(high, max(a, b))
    return (low, high) if high - low > 1e-12 else None


def op_surface_intersection(raw):
    """The exact line where a face of one solid meets a face of another. trim "faces" keeps the part inside both faces (the visible seam);
    "surfaces" intersects the whole underlying surfaces (Open CASCADE GeomAPI_IntSS), cut to the box round both solids: where a face
    would meet the other if it ran on."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRep import BRep_Builder, BRep_Tool
    from OCP.BRepBndLib import BRepBndLib
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
    from OCP.GeomAPI import GeomAPI_IntSS
    from OCP.Geom import Geom_Line
    from OCP.TopoDS import TopoDS_Compound
    from mtstudio.kernel.geometry_section_curves import _section, curve_result
    from mtstudio.kernel.occ_compat import bbox_limits
    mode = str(raw.get('trim') or 'faces').strip().lower()
    if mode not in ('faces', 'surfaces'):
        raise ValueError('trim must be "faces" or "surfaces"')
    face_a = picked_faces({'solid': raw.get('solidA'), 'at': raw.get('atA')}, 1)[0][0]
    face_b = picked_faces({'solid': raw.get('solidB'), 'at': raw.get('atB')}, 1)[0][0]
    if mode == 'faces':
        return curve_result(_section(face_a, face_b), 'The two faces do not meet; use trim "surfaces" to meet them where they would if they ran on')
    meet = GeomAPI_IntSS(BRep_Tool.Surface_s(face_a), BRep_Tool.Surface_s(face_b), 1e-7)
    if not meet.IsDone():
        raise ValueError('Open CASCADE could not intersect the two surfaces')
    box = Bnd_Box()
    for solid in (raw.get('solidA'), raw.get('solidB')):
        BRepBndLib.AddOptimal_s(shape_of_input(solid), box, False, False)
    limits = list(bbox_limits(box))
    grow = 1e-12     # the box round the solids as it is: a line that runs on is cut where the solids end
    limits = [c - grow for c in limits[:3]] + [c + grow for c in limits[3:]]
    compound, builder = TopoDS_Compound(), BRep_Builder()
    builder.MakeCompound(compound)
    made = 0
    for index in range(1, meet.NbLines() + 1):
        curve = meet.Line(index)
        first, last = curve.FirstParameter(), curve.LastParameter()
        if isinstance(curve, Geom_Line) or not (math.isfinite(first) and math.isfinite(last) and abs(first) < 1e50 and abs(last) < 1e50):
            line = curve.Lin() if isinstance(curve, Geom_Line) else None
            if line is None:
                continue
            span = _line_span(_xyz(line.Location()), _xyz(line.Direction()), limits)
            if span is None:
                continue
            first, last = span
        builder.Add(compound, BRepBuilderAPI_MakeEdge(curve, first, last).Edge())
        made += 1
    if not made:
        raise ValueError('The two surfaces do not meet anywhere near the solids')
    return curve_result(compound, 'The two surfaces do not meet')
