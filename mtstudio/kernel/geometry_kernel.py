"""Native solid-modelling operations beyond the first primitives.

Every solid produced here (and, through ``spec_of``, every older sphere,
cylinder and extrusion) can be described by a small JSON-able *build spec*.
Booleans, fillets and exports rebuild exact Open CASCADE shapes from specs, so
no live shape object has to travel through the MT evaluator. MT supplies all
placement; nothing here constructs a model.
"""
from mtstudio.kernel.kernel_options import moved_shape
from mtstudio.kernel.occ_compat import occ_face, occ_edge, occ_solid, occ_wire, bbox_limits, indexed_map_of_shape, list_of_shape
from mtstudio.kernel.solid_copy import copy_solid
from functools import lru_cache
import copy
import json
import time
import math

from mtstudio.kernel.geometry_extrusion import backend, polygon_coordinates, polygon_face, TOLERANCE

LIMITS = {'spec_depth': 64}
# Display quality of curved surfaces (a Graphics preference). It only changes how finely a solid is meshed for the
# preview; exact shapes, volumes and exports never depend on it. The server sets it per request from X-Mesh-Quality.
MESH_QUALITY = __import__('contextvars').ContextVar('mesh_quality', default='normal')
MESH_DETAIL = __import__('contextvars').ContextVar('mesh_detail', default=None)   # {output port or label: quality}: Browser > body > Mesh detail
SHEET_FLAT = __import__('contextvars').ContextVar('sheet_flat', default=False)    # Sheet > Flatten: sheet-metal parts shown flat, no module added (audit SM-005)
SMALL_BODY = 0.03       # metres of bounding-box diagonal under which a body is meshed without the surface check (see _mesh_made)
# quality: (deflection scale, how far an edge turns between two points, the same inside a face), in radians. The eye follows the edges: a circle of 25
# lines (0.25) looked like a polygon, one of 42 (0.15) does not, while the inside of a face is shaded smoothly and may stay coarse. A body of few
# faces (a bar, a ring) is cheap, so its edges are cut finer still. Bicycle: 0.46 to 0.98 million triangles and 2.5 s more meshing, once (2026-12-13).
QUALITY_FACTORS = {'coarse': (3.0, 0.5, 1.0), 'normal': (1.0, 0.15, 0.5), 'fine': (0.5, 0.1, 0.3), 'ultra': (0.25, 0.07, 0.2)}
SIMPLE_FACES, SIMPLE_ANGLE = 60, 2 / 3      # normal: 0.1, 63 lines a circle
# STEP files are read only from inside this folder (the model library), by a path relative to it.
STEP_ROOT = __import__('pathlib').Path(__file__).resolve().parents[2] / 'model_library'


# ---------------------------------------------------------------- validation
def _num(value, name, *, positive=False, nonnegative=False):
    if type(value) not in {int, float} or not math.isfinite(value):
        raise ValueError(f'{name} must be a finite number')
    if positive and value <= TOLERANCE:
        raise ValueError(f'{name} must be positive')
    if nonnegative and value < 0:
        raise ValueError(f'{name} must not be negative')
    return float(value)


def _point(point, name='point'):
    if isinstance(point, dict) and 'named' in point:
        raise ValueError(f'{name} is the face {point["named"]}: Face("...") is for the two faces of a mate or a joint. Write Pick(x, y, z) here')
    coords = tuple(point['coordinates'])
    if len(coords) != 3:
        raise ValueError(f'{name} requires a three-dimensional point')
    return tuple(_num(c, name) for c in coords)


def _direction(vector, name='direction'):
    vec = tuple(_num(c, name) for c in vector)
    length = math.sqrt(sum(c * c for c in vec))
    if len(vec) != 3 or length <= TOLERANCE:
        raise ValueError(f'{name} requires a nonzero three-dimensional vector')
    return tuple(c / length for c in vec)


def op_directed_point(raw):
    """A point that also carries a direction: where a face or edge was picked and which way it pointed there (see _facing_of)."""
    coordinates = [_num(raw[axis], axis) for axis in 'xyz']
    direction = _direction([_num(raw[axis], axis) for axis in ('dx', 'dy', 'dz')], 'direction')
    return {'point': {'coordinates': coordinates, 'direction': list(direction)}}


def _facing_of(points):
    """The direction each `at` point carries (a DirectedPoint: where a pick was made and which way the face or edge there points), or None
    for a plain point. None overall when no point carries one."""
    result = []
    for point in points or []:
        direction = point.get('direction') if isinstance(point, dict) else None
        result.append(list(_direction(direction, 'pick direction')) if direction else None)
        if isinstance(point, dict) and point.get('face') and 'coordinates' in point:      # the name the file gives the face or edge (audit SK-125)
            from mtstudio.kernel import pick_memory
            pick_memory.note_name(_point(point), result[-1], point['face'])
    return result if any(item is not None for item in result) else None


class PickedPoint(list):
    """Coordinates of a click that remember which way the face or edge there pointed (`facing`, or None). Used while an operation works out
    its inputs; a build spec keeps the direction under its own key, since this is a plain list once it is written down."""
    facing = None


def picked_point(point, name='at'):
    """The coordinates of a pick with its direction kept on them. `_point` alone drops it, and a face that then moved is not found again."""
    result = PickedPoint(_point(point, name))
    result.facing = (_facing_of([point]) or [None])[0]
    return result


def facing_key(point):
    """{'facing': direction} for a build spec when the pick carries one, else nothing (the spec of a plain point stays as it was)."""
    way = getattr(point, 'facing', None)
    return {'facing': list(way)} if way else {}


def _line(axis, name='axis'):
    start, end = _point(axis['startPoint'], name), _point(axis['endPoint'], name)
    if math.dist(start, end) <= TOLERANCE:
        raise ValueError(f'{name} requires distinct endpoints')
    return start, end


# ---------------------------------------------------------------- shapes
def _make_box(s):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.gp import gp_Pnt
    return BRepPrimAPI_MakeBox(gp_Pnt(*s['corner']), s['dx'], s['dy'], s['dz']).Shape()


def _axis2(origin, direction):
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    return gp_Ax2(gp_Pnt(*origin), gp_Dir(*direction))


def _make_cone(s):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCone
    start, end = s['start'], s['end']
    direction = tuple(b - a for a, b in zip(start, end))
    if abs(s['r1'] - s['r2']) <= TOLERANCE:  # equal radii is a cylinder, which Open CASCADE's cone builder rejects
        from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
        return BRepPrimAPI_MakeCylinder(_axis2(start, direction), s['r1'], math.dist(start, end)).Shape()
    return BRepPrimAPI_MakeCone(_axis2(start, direction), s['r1'], s['r2'], math.dist(start, end)).Shape()


def _make_torus(s):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeTorus
    return BRepPrimAPI_MakeTorus(_axis2(s['center'], s['normal']), s['major'], s['minor']).Shape()


def _make_revolve(s):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeRevol
    from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt
    start, end = s['axis_start'], s['axis_end']
    axis = gp_Ax1(gp_Pnt(*start), gp_Dir(*(b - a for a, b in zip(start, end))))
    face = _sketch_face(s['loops'], s['normal']) if 'loops' in s else polygon_face(tuple(tuple(p) for p in s['profile']))
    maker = BRepPrimAPI_MakeRevol(face, axis, s['angle'], True)
    from mtstudio.kernel import history_naming
    history_naming.record_prism('revolve', maker, face)       # Round 4 PF-036: a side per profile edge, as the extrude
    return maker.Shape()


def _sketch_edge(segment, normal):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
    from OCP.GC import GC_MakeArcOfCircle
    from OCP.gp import gp_Circ, gp_Pnt
    kind = segment['kind']
    if kind == 'line':
        return BRepBuilderAPI_MakeEdge(gp_Pnt(*segment['a']), gp_Pnt(*segment['b'])).Edge()
    if kind == 'arc':
        return BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(gp_Pnt(*segment['a']), gp_Pnt(*segment['m']), gp_Pnt(*segment['b'])).Value()).Edge()
    if kind == 'circle':
        return BRepBuilderAPI_MakeEdge(gp_Circ(_axis2(segment['center'], normal), segment['radius'])).Edge()
    if kind == 'ellipse':      # a sketch ellipse: the longer half-axis along xdir
        from OCP.gp import gp_Ax2, gp_Dir, gp_Elips
        return BRepBuilderAPI_MakeEdge(gp_Elips(gp_Ax2(gp_Pnt(*segment['center']), gp_Dir(*normal), gp_Dir(*segment['xdir'])), segment['major'], segment['minor'])).Edge()
    if kind == 'bspline':      # control-point splines, conics, text outlines and region edges (P3): poles, weights, knots, mults, degree
        from mtstudio.kernel.sketch_more import occ_bspline
        return BRepBuilderAPI_MakeEdge(occ_bspline(segment)).Edge()
    from mtstudio.kernel.sketch import _spline_curve
    return BRepBuilderAPI_MakeEdge(_spline_curve([tuple(p) for p in segment['points']], segment['closed'])).Edge()


def _wire_inside(wire, point, faces):
    """Whether `point` is inside (or on) the plain face bounded by `wire`; the faces are kept in `faces` so each is made once."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.BRepClass import BRepClass_FaceClassifier
    from OCP.TopAbs import TopAbs_IN, TopAbs_ON
    key = id(wire)
    if key not in faces:
        faces[key] = BRepBuilderAPI_MakeFace(wire, True).Face()
    return BRepClass_FaceClassifier(faces[key], point, 1e-7).State() in (TopAbs_IN, TopAbs_ON)


def _wire_point(wire):
    """A point on the wire: the middle of its first edge."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_edge
    curve = BRepAdaptor_Curve(occ_edge(TopExp_Explorer(wire, TopAbs_EDGE).Current()))
    return curve.Value((curve.FirstParameter() + curve.LastParameter()) / 2)


def _wire_points(wire, per_edge=8):
    """Points spread along every edge of a wire (ends left out), to tell a wire inside another from one that crosses it."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_edge
    out, explorer = [], TopExp_Explorer(wire, TopAbs_EDGE)
    while explorer.More():
        curve = BRepAdaptor_Curve(occ_edge(explorer.Current()))
        first, last = curve.FirstParameter(), curve.LastParameter()
        out += [curve.Value(first + (last - first) * (i + 0.5) / per_edge) for i in range(per_edge)]
        explorer.Next()
    return out


def _fused_face(regions):
    """The face of a sketch whose outlines cross: the union of the outer outlines' faces (fused, the seams between them merged away), less
    the holes. The holes are cut after the fuse, so a hole in one round end stays a hole where the bar runs over it."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
    from mtstudio.kernel.kernel_options import tuned_boolean
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    def face(wire):
        maker = BRepBuilderAPI_MakeFace(wire, True)
        if not maker.IsDone():
            raise ValueError('The sketch profile is not a valid planar face')
        return maker.Face()
    union = face(regions[0][0])
    for outer, *_ in regions[1:]:
        fuse = tuned_boolean(BRepAlgoAPI_Fuse, union, face(outer))
        if not fuse.IsDone():
            raise ValueError('The crossing outlines of the sketch could not be joined into one profile')
        union = fuse.Shape()
    for _, *holes in regions:
        for wire in holes:
            cut = tuned_boolean(BRepAlgoAPI_Cut, union, face(wire))
            if not cut.IsDone():
                raise ValueError('A hole of the sketch could not be cut from its crossing outlines')
            union = cut.Shape()
    unify = ShapeUpgrade_UnifySameDomain(union, True, True, True)
    unify.Build()
    union = unify.Shape()
    faces, explorer = [], TopExp_Explorer(union, TopAbs_FACE)
    while explorer.More():
        faces.append(explorer.Current())
        explorer.Next()
    if len(faces) == 1:
        from mtstudio.kernel.occ_compat import occ_face
        return occ_face(faces[0])
    return union


def _sketch_face(loops, normal):
    """The planar face bounded by a sketch's exact loops (lines, arcs, circles, ellipses, splines): the first is the outer boundary, the
    rest are holes. A loop that lies outside every outer loop so far (or inside one of its holes) starts a region of its own: a sketch with
    several separate outlines gives a compound of faces, one per region, so an extrude of it is one solid per region."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
    from OCP.ShapeFix import ShapeFix_Face
    from mtstudio.kernel.sketch_outline import crosses_message, plane_axes, self_crossing
    wires = []
    for loop in loops:
        builder = BRepBuilderAPI_MakeWire()
        for segment in loop:
            edge = _sketch_edge(segment, normal)
            loop_in_it = segment['kind'] in ('spline', 'bspline') and self_crossing(edge, plane_axes(normal))
            if loop_in_it:      # Open CASCADE makes a "valid" solid of the wrong size from it
                raise ValueError(crosses_message('A curve of the sketch outline'))
            builder.Add(edge)
        if not builder.IsDone():
            raise ValueError('The sketch profile could not be joined into a closed wire')
        wires.append(builder.Wire())
    regions, plain, crossing = [[wires[0]]], {}, False
    for wire in wires[1:]:
        spot, spots = _wire_point(wire), _wire_points(wire)
        home = None
        for region in regions:
            inside = sum(_wire_inside(region[0], point, plain) for point in spots)
            if inside >= len(spots) - 1 and not any(_wire_inside(hole, spot, plain) for hole in region[1:]):
                home = region
                break
            if 1 < inside < len(spots) - 1:
                crossing = True      # an outline that crosses another (a bar over two round ends): the region is their union, below
        if home is None:
            regions.append([wire])
        else:
            home.append(wire)
    if crossing:
        return _fused_face(regions)
    faces = []
    for outer, *holes in regions:
        maker = BRepBuilderAPI_MakeFace(outer, True)
        if not maker.IsDone():
            raise ValueError('The sketch profile is not a valid planar face')
        for wire in holes:
            maker.Add(occ_wire(wire.Reversed()))
        fix = ShapeFix_Face(maker.Face())
        fix.FixOrientation()
        fix.Perform()
        faces.append(fix.Face())
    if len(faces) == 1:
        return faces[0]
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound
    compound, builder = TopoDS_Compound(), BRep_Builder()
    builder.MakeCompound(compound)
    for face in faces:
        builder.Add(compound, face)
    return compound


def _make_sketch_extrude(s):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.gp import gp_Vec
    from mtstudio.kernel import history_naming
    profile = _sketch_face(s['loops'], s['normal'])
    maker = BRepPrimAPI_MakePrism(profile, gp_Vec(*s['vector']), True)
    # Round 3 PF-036: its faces named by the profile edges they were swept from (round 4: an extrude-cut's tool says so, `naming`)
    history_naming.record_prism(s.get('naming') or 'extrude', maker, profile)
    return maker.Shape()


def _make_pipe(s):
    from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakePolygon,
                                    BRepBuilderAPI_MakeWire, BRepBuilderAPI_RoundCorner)
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipeShell
    from OCP.gp import gp_Circ, gp_Pnt, gp_Vec
    points = [tuple(p) for p in s['points']]
    if s.get('round') or s.get('segments') or s.get('curve'):   # a rounded polyline: lines and tangent arcs, so no corner transition is needed; a sketch path or an exact curve: its own edges
        wire, start_at, tangent = _exact_spine(s['curve']) if s.get('curve') else _segments_spine(s['segments']) if s.get('segments') else _spine_of(points, False, s['round'])
        points[0] = tuple(start_at)

        class _Spine:   # answers .Wire() like the makers below
            def Wire(self):
                return wire
        spine = _Spine()
    elif s.get('smooth'):
        from mtstudio.kernel.geometry_surfaces_curves import interpolation_geometry
        curve = interpolation_geometry(tuple(points))
        spine = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(curve).Edge())
        start, tangent_vector = gp_Pnt(), gp_Vec()
        curve.D1(curve.FirstParameter(), start, tangent_vector)
        tangent = (tangent_vector.X(), tangent_vector.Y(), tangent_vector.Z())
    else:
        spine = BRepBuilderAPI_MakePolygon()
        for p in points:
            spine.Add(gp_Pnt(*p))
        tangent = tuple(b - a for a, b in zip(points[0], points[1]))
    circle = BRepBuilderAPI_MakeEdge(gp_Circ(_axis2(points[0], tangent), s['radius'])).Edge()
    profile = BRepBuilderAPI_MakeWire(circle).Wire()
    def sweep(transition, frenet=False):
        pipe = BRepOffsetAPI_MakePipeShell(spine.Wire())
        if transition is not None:
            pipe.SetTransitionMode(transition)
        if frenet:
            pipe.SetMode(True)
        pipe.Add(profile)
        pipe.Build()
        return pipe.Shape() if pipe.IsDone() and pipe.MakeSolid() else None

    def sound(shape):
        from OCP.BRepCheck import BRepCheck_Analyzer
        from OCP.BRepGProp import BRepGProp
        from OCP.GProp import GProp_GProps
        if shape is None or shape.IsNull() or not BRepCheck_Analyzer(shape).IsValid():
            return False
        properties = GProp_GProps()
        from mtstudio.kernel.occ_compat import volume_properties
        volume_properties(shape, properties)
        return properties.Mass() > 0

    tangent_path = bool(s.get('smooth') or s.get('round') or (s.get('curve') and _one_edge(spine.Wire())))
    shape = sweep(None if tangent_path else BRepBuilderAPI_RoundCorner)
    if not tangent_path and not sound(shape):
        # Open CASCADE's rounded corner fails on some very shallow bends (a stringer over a fuselage taper, for
        # one). A mitred corner there differs from the rounded one by less than the mesh shows, and it builds.
        from OCP.BRepBuilderAPI import BRepBuilderAPI_RightCorner
        mitred = sweep(BRepBuilderAPI_RightCorner)
        if sound(mitred):
            return mitred
    if tangent_path and not sound(shape) and spine.Wire().Closed():
        # round a loop that is not flat, the swept circle comes back turned about the path and its seam misses its start. Turned by the path's own
        # bend it comes back as it left (2026-12-17: a groove beside the widest line of a grip)
        turned = sweep(None, True)
        if sound(turned):
            return turned
    if shape is None:
        raise ValueError('Native pipe sweep failed; check for tight bends or radius larger than segment length')
    return shape


def _rounded_pieces(points, radius):
    """A polyline with every corner rounded by a tangent arc of `radius`, as ('line', a, b) and ('arc', a, middle, b) pieces. A corner that is
    already straight is left alone; a corner with no room for the arc (the arcs of two corners would overlap, or one would run past an end)
    is an error, not a silently smaller radius."""
    pts = [tuple(p) for p in points]

    def unit(v):
        size = math.sqrt(sum(c * c for c in v))
        return tuple(c / size for c in v)
    corners = {}
    for i in range(1, len(pts) - 1):
        a = unit(tuple(x - y for x, y in zip(pts[i - 1], pts[i])))
        b = unit(tuple(x - y for x, y in zip(pts[i + 1], pts[i])))
        cosine = max(-1.0, min(1.0, sum(x * y for x, y in zip(a, b))))
        phi = math.acos(cosine)
        if phi > math.pi - 1e-6:
            continue   # straight on
        if phi < 1e-6:
            raise ValueError('The path turns back on itself at a corner: it cannot be rounded')
        corners[i] = (a, b, phi, radius / math.tan(phi / 2))
    for i in range(len(pts) - 1):   # each segment must hold the arcs at both of its ends
        need = corners.get(i, (0, 0, 0, 0))[3] + corners.get(i + 1, (0, 0, 0, 0))[3]
        if need > math.dist(pts[i], pts[i + 1]) + 1e-9:
            raise ValueError(f'The corner radius {_mm_text(radius)} does not fit the path: the arcs at its corners need {_mm_text(need)} of a segment {_mm_text(math.dist(pts[i], pts[i + 1]))} long')
    pieces, cursor = [], pts[0]
    for i in sorted(corners):
        a, b, phi, d = corners[i]
        t1 = tuple(v + c * d for v, c in zip(pts[i], a))
        t2 = tuple(v + c * d for v, c in zip(pts[i], b))
        bisector = unit(tuple(x + y for x, y in zip(a, b)))
        centre = tuple(v + c * radius / math.sin(phi / 2) for v, c in zip(pts[i], bisector))
        middle = tuple(c - m * radius for c, m in zip(centre, bisector))
        if math.dist(cursor, t1) > 1e-9:
            pieces.append(('line', cursor, t1))
        pieces.append(('arc', t1, middle, t2, centre))
        cursor = t2
    if math.dist(cursor, pts[-1]) > 1e-9:
        pieces.append(('line', cursor, pts[-1]))
    return pieces


def _rounded_samples(pieces, per_arc=12):
    """Points along the rounded path for drawing: the ends of the lines and several points on each arc."""
    samples = [list(pieces[0][1])]
    for piece in pieces:
        if piece[0] == 'arc':
            _, start, _, end, centre = piece
            va, vb = [x - c for x, c in zip(start, centre)], [x - c for x, c in zip(end, centre)]
            radius = math.sqrt(sum(c * c for c in va))
            for k in range(1, per_arc):
                t = k / per_arc
                v = [(1 - t) * x + t * y for x, y in zip(va, vb)]
                size = math.sqrt(sum(c * c for c in v)) or 1.0
                samples.append([c + radius * x / size for c, x in zip(centre, v)])
        samples.append(list(piece[-1] if piece[0] == 'line' else piece[3]))
    return samples


def op_rounded_polyline(raw):
    points = [_point(p, 'path') for p in raw['points']]
    if len(points) < 2 or any(math.dist(a, b) <= TOLERANCE for a, b in zip(points, points[1:])):
        raise ValueError('A rounded polyline needs at least two distinct consecutive points')
    radius = _num(raw['radius'], 'radius', positive=True)
    pieces = _rounded_pieces(points, radius)
    samples = _rounded_samples(pieces)
    length = sum(math.dist(a, b) for a, b in zip(samples, samples[1:]))
    return {'curve': {'backend': 'Open CASCADE', 'status': 'valid', 'valid': True, 'kind': 'rounded polyline', 'radius': radius, 'length': length,
                      'segment_count': len(pieces), 'points': [dict(p) for p in raw['points']], 'samples': samples}}


def _path_points(path):
    """The points a path is followed through: the samples of a rounded polyline (its arcs drawn as many short segments) or of a curve that
    names only its two ends (a spiral, a fitted or joined curve, an edge), else its points."""
    if path.get('samples') and (str(path.get('kind', '')) == 'rounded polyline' or _only_ends(path)):
        return [tuple(p) for p in path['samples']]
    return [_point(p, 'path') for p in path['points']]


def _only_ends(path):
    """A curve whose `points` are just its two ends while its samples run between them another way than straight. Read as a path by its points,
    a spiral, a joined or a fitted curve came out as a straight rod (2026-12-17)."""
    points, samples = path.get('points') or [], path.get('samples') or []
    if len(points) > 2 or len(samples) < 3 or 'interpolated' in str(path.get('kind', '')):
        return False
    if len(points) == 2:
        ends = [_point(p, 'path') for p in points]
        if math.dist(ends[0], samples[0]) > 1e-6 or math.dist(ends[1], samples[-1]) > 1e-6:      # moved or cut since: the samples are of the curve before that
            return False
    return True


def exact_path(path):
    """The recipe of a curve's exact edges (geometry_surface_recipes.curve_wire), when it carries one and is read by its ends alone; else None."""
    return path['curve_spec'] if isinstance(path.get('curve_spec'), dict) and _only_ends(path) else None


def path_start(wire):
    """Where a path wire starts and which way it leaves."""
    from OCP.BRepAdaptor import BRepAdaptor_CompCurve
    from OCP.gp import gp_Pnt, gp_Vec
    curve, start, vector = BRepAdaptor_CompCurve(wire), gp_Pnt(), gp_Vec()
    curve.D1(curve.FirstParameter(), start, vector)
    return (start.X(), start.Y(), start.Z()), (vector.X(), vector.Y(), vector.Z())


def path_wire(path):
    """The wire of a Curve value as a path, with the point and direction it starts at."""
    recipe = exact_path(path)
    if recipe:
        return _exact_spine(recipe)
    if str(path.get('kind', '')) == 'rounded polyline':
        return _spine_of([_point(p, 'path') for p in path['points']], False, _num(path['radius'], 'corner radius', positive=True))
    return _spine_of(_path_points(path), 'interpolated' in str(path.get('kind', '')))


def path_segments(path):
    """A sketch path's own lines, arcs and splines, when the samples beside them still lie on them; else None. A sweep along the samples failed
    where a long line meets the short pieces of an arc (a U handle, reported 2026-12-07). A step that moved or cut the curve may have kept
    the old segments beside its new points, so each end (and the middle of each arc) must be one of the points, in the same order."""
    segments = path.get('segments')
    if not segments or len(segments) < 2:
        return None
    points = [_point(p, 'path') for p in path['points']]

    def after(place, start):
        return next((i for i in range(start, len(points)) if math.dist(points[i], place) <= 1e-6), None)
    at = 0
    for number, segment in enumerate(segments):
        if segment['kind'] in ('line', 'arc'):
            places = [segment['a'], *([segment['m']] if segment['kind'] == 'arc' else []), segment['b']]
        elif segment['kind'] == 'spline' and not segment.get('closed'):
            places = [segment['points'][0], segment['points'][-1]]
        elif segment['kind'] == 'bspline':
            places = [segment['poles'][0], segment['poles'][-1]]
        else:
            return None
        for place in places:
            found = after(place, at)
            if found is None or (number == 0 and place is places[0] and found != 0):
                return None
            at = found
    return segments if at == len(points) - 1 else None


def _exact_spine(recipe):
    from mtstudio.kernel.geometry_surface_recipes import curve_edges, wire_of
    wire = wire_of([piece for edge in curve_edges(recipe) for piece in _at_corners(edge)])
    return (wire, *path_start(wire))


def _at_corners(edge, degrees=0.5):
    """An edge cut where its curve turns sharply: two curves joined at an angle are one spline with a corner inside it, and a sweep needs to see the corner."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
    from OCP.Geom import Geom_BSplineCurve
    curve = BRep_Tool.Curve_s(edge, 0.0, 0.0)
    first, last = BRep_Tool.Range_s(edge)
    if not isinstance(curve, Geom_BSplineCurve):
        return [edge]
    cuts, step = [], (last - first) * 1e-7
    for number in range(2, curve.NbKnots()):
        knot = curve.Knot(number)
        if curve.Multiplicity(number) >= curve.Degree() and first + step < knot < last - step \
                and math.degrees(curve.DN(knot - step, 1).Angle(curve.DN(knot + step, 1))) > degrees:
            cuts.append(knot)
    ends = [first, *cuts, last]
    return [BRepBuilderAPI_MakeEdge(curve, a, b).Edge() for a, b in zip(ends, ends[1:])] if cuts else [edge]


def _one_edge(wire):
    from mtstudio.kernel.geometry_surface_recipes import edges_of
    return len(edges_of(wire)) == 1


def _segments_spine(segments):
    """(wire, start, direction at the start) of a path given as exact edges."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeWire
    from OCP.gp import gp_Pnt, gp_Vec
    maker, first = BRepBuilderAPI_MakeWire(), None
    for segment in segments:
        edge = _sketch_edge(segment, (0.0, 0.0, 1.0))      # the normal is for circles and ellipses, which are not path segments
        first = first or edge
        maker.Add(edge)
    if not maker.IsDone():
        raise ValueError('The pieces of the path do not meet end to end')
    curve, start, vector = BRepAdaptor_Curve(first), gp_Pnt(), gp_Vec()
    curve.D1(curve.FirstParameter(), start, vector)
    return maker.Wire(), (start.X(), start.Y(), start.Z()), (vector.X(), vector.Y(), vector.Z())


def _spine_of(points, smooth, rounded=None):
    """The sweep path as a wire, with the point and direction it starts at: a polyline (its corners rounded when `rounded` is a radius), or
    (smooth) a curve interpolated through the points."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeWire
    from OCP.gp import gp_Pnt, gp_Vec
    if rounded:
        from OCP.GC import GC_MakeArcOfCircle
        maker = BRepBuilderAPI_MakeWire()
        for piece in _rounded_pieces(points, rounded):
            if piece[0] == 'line':
                maker.Add(BRepBuilderAPI_MakeEdge(gp_Pnt(*piece[1]), gp_Pnt(*piece[2])).Edge())
            else:
                maker.Add(BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(gp_Pnt(*piece[1]), gp_Pnt(*piece[2]), gp_Pnt(*piece[3])).Value()).Edge())
        return maker.Wire(), tuple(points[0]), tuple(b - a for a, b in zip(points[0], points[1]))
    if smooth:
        from mtstudio.kernel.geometry_surfaces_curves import interpolation_geometry
        curve = interpolation_geometry(tuple(points))
        start, vector = gp_Pnt(), gp_Vec()
        curve.D1(curve.FirstParameter(), start, vector)
        return BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(curve).Edge()).Wire(), (start.X(), start.Y(), start.Z()), (vector.X(), vector.Y(), vector.Z())
    polygon = BRepBuilderAPI_MakePolygon()
    for point in points:
        polygon.Add(gp_Pnt(*point))
    return polygon.Wire(), tuple(points[0]), tuple(b - a for a, b in zip(points[0], points[1]))


def _profile_face(profile):
    """The planar face of a sweep profile: a sketch's exact loops (the first is the outer boundary, the rest holes) or a polygon."""
    if profile.get('loops'):
        return _sketch_face(profile['loops'], profile['normal'])
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
    from OCP.gp import gp_Pnt
    polygon = BRepBuilderAPI_MakePolygon()
    for point in profile['polygon']:
        polygon.Add(gp_Pnt(*point))
    polygon.Close()
    maker = BRepBuilderAPI_MakeFace(polygon.Wire(), True)
    if not maker.IsDone():
        raise ValueError('The sweep profile is not a valid planar face')
    return maker.Face()


def _place_face(face, start, tangent, twist, turn_square=True):
    """Move the profile to the start of the path and turn it square to the path (the shortest turn from its own normal), then spin it
    by `twist` about the path. Where the profile was drawn does not matter."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Quaternion, gp_Trsf, gp_Vec
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(face, props)
    centre = props.CentreOfMass()
    normal = BRepAdaptor_Surface(face).Plane().Axis().Direction()
    path = gp_Dir(*tangent)
    moves = []
    to_origin = gp_Trsf()
    to_origin.SetTranslation(gp_Vec(centre, gp_Pnt(0, 0, 0)))
    moves.append(to_origin)
    if turn_square:      # not for a sweep whose start tangency is none (Audit PF-024, round 3): the profile keeps the plane it is drawn in
        turn = gp_Trsf()
        turn.SetRotation(gp_Quaternion(gp_Vec(normal), gp_Vec(path)))
        moves.append(turn)
    if twist:
        spin = gp_Trsf()
        spin.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), path), twist)
        moves.append(spin)
    to_start = gp_Trsf()
    to_start.SetTranslation(gp_Vec(gp_Pnt(0, 0, 0), gp_Pnt(*start)))
    moves.append(to_start)
    shape = face
    for move in moves:
        shape = moved_shape(shape, move)
    return shape


def _face_wires(face):
    """The outer wire of a face and its inner (hole) wires."""
    from OCP.BRepTools import BRepTools
    from OCP.TopAbs import TopAbs_WIRE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    outer = BRepTools.OuterWire_s(occ_face(face))
    holes, explorer = [], TopExp_Explorer(face, TopAbs_WIRE)
    while explorer.More():
        wire = occ_wire(explorer.Current())
        if not wire.IsSame(outer):
            holes.append(wire)
        explorer.Next()
    return outer, holes


def _sound_solid(shape):
    """Valid, and with positive volume."""
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    if shape is None or shape.IsNull() or not BRepCheck_Analyzer(shape).IsValid():
        return False
    properties = GProp_GProps()
    from mtstudio.kernel.occ_compat import volume_properties
    volume_properties(shape, properties)
    return properties.Mass() > 0


def _station_sections(wire, spine, centre, scale, twist, count):
    """The section `wire` (placed at the start of the path, square to it, about `centre`) carried along the path as `count` copies, each at a
    distance along the path (arc length), square to it there, turned by its share of `twist` (radians, about the path) and scaled by its share
    of the way to `scale`. Open CASCADE blends between them. This is how End scale and End twist are built: a law along the path, or a helical
    guide, ran on the spine's own parameter (3% out on a curve), failed by how a sketched arc was sampled, and failed at the second corner of any path."""
    from OCP.BRepAdaptor import BRepAdaptor_CompCurve
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.GCPnts import GCPnts_AbscissaPoint
    from OCP.gp import gp_Pnt, gp_Quaternion, gp_Trsf, gp_Vec
    reach = BRepAdaptor_CompCurve(spine)
    total = GCPnts_AbscissaPoint.Length_s(reach)

    def station(k):
        parameter = reach.FirstParameter() if k == 0 else GCPnts_AbscissaPoint(reach, total * k / count, reach.FirstParameter()).Parameter()
        where, direction = gp_Pnt(), gp_Vec()
        reach.D1(parameter, where, direction)
        size = direction.Magnitude() or 1.0
        return where, gp_Vec(direction.X() / size, direction.Y() / size, direction.Z() / size)
    origin = gp_Pnt(*centre)
    transport = gp_Quaternion()      # the turn that carries the start frame along the path (each step: the shortest turn from the last tangent to this)
    _, before = station(0)
    out = []
    for k in range(1, count + 1):
        where, tangent = station(k)
        if before.Crossed(tangent).Magnitude() > 1e-12:
            transport = gp_Quaternion(before, tangent).Multiplied(transport)
        elif before.Dot(tangent) < 0:
            transport = gp_Quaternion(gp_Vec(0, 0, 1) if abs(before.Z()) < 0.9 else gp_Vec(1, 0, 0), math.pi).Multiplied(transport)
        before = tangent
        fraction = k / count
        shape = wire
        for move in _station_moves(origin, where, transport, tangent, 1.0 + (scale - 1.0) * fraction, twist * fraction):
            shape = occ_wire(BRepBuilderAPI_Transform(shape, move, True).Shape())
        out.append(shape)
    return out


def _station_moves(origin, where, transport, tangent, scale, twist):
    """The moves of one station, in order: centre to the origin, scale, carry (and twist about the tangent), and out to the station."""
    from OCP.gp import gp_Pnt, gp_Quaternion, gp_Trsf, gp_Vec
    to_origin = gp_Trsf()
    to_origin.SetTranslation(gp_Vec(origin, gp_Pnt(0, 0, 0)))
    size = gp_Trsf()
    size.SetScale(gp_Pnt(0, 0, 0), scale)
    turn = gp_Trsf()
    turn.SetRotation(gp_Quaternion(tangent, twist).Multiplied(transport) if abs(twist) > 1e-12 else transport)
    out = gp_Trsf()
    out.SetTranslation(gp_Vec(gp_Pnt(0, 0, 0), where))
    return [to_origin, size, turn, out]


def _make_sweep(s):
    """A planar profile swept along a path (Open CASCADE pipe shell). The profile is placed at the start of the path square to it;
    `orientation` is "follow" (it turns with the path) or "parallel" (it keeps its direction); holes in the profile, or a `wall`
    (a hollow section: the profile's outline offset inward), are swept too and cut out."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from mtstudio.kernel.kernel_options import tuned_boolean
    from mtstudio.kernel.offset_safe import lone_circle
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_RightCorner, BRepBuilderAPI_RoundCorner
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset, BRepOffsetAPI_MakePipeShell
    from mtstudio.kernel.offset_safe import SafeOffset
    from OCP.GeomAbs import GeomAbs_Arc
    from OCP.TopAbs import TopAbs_WIRE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    points, smooth = [tuple(p) for p in s['points']], bool(s.get('smooth'))
    spine, start, tangent = _exact_spine(s['curve']) if s.get('curve') else _segments_spine(s['segments']) if s.get('segments') else _spine_of(points, smooth, s.get('round'))
    smooth = smooth or bool(s.get('curve') and _one_edge(spine))
    end_scale = float(s.get('endScale', 1.0))
    auxiliary = None
    if s.get('guide'):   # a guide curve beside the path: the section turns so that the direction from the path to the guide stays the same relative to it
        guide = _exact_spine(s['guide']['curve'])[0] if s['guide'].get('curve') else _spine_of([tuple(p) for p in s['guide']['points']], bool(s['guide'].get('smooth')))[0]
        auxiliary = (guide, False)   # for each point of the path, the guide is met in the plane square to the path there
    face = _place_face(_profile_face(s['profile']), start, tangent, s.get('twist', 0.0), not s.get('asDrawn'))
    outer, holes = _face_wires(face)
    if s.get('wall'):
        offset = SafeOffset(occ_face(BRepBuilderAPI_MakeFace(outer, True).Face()), GeomAbs_Arc)
        offset.Perform(-s['wall'])
        explorer = TopExp_Explorer(offset.Shape(), TopAbs_WIRE)
        if offset.Shape().IsNull() or not explorer.More():
            raise ValueError('The sweep wall is too thick for the profile')
        holes.append(occ_wire(explorer.Current()))

    end_twist_total = float(s.get('endTwist') or 0.0) if not s.get('guide') else 0.0

    def sweep(wire):
        transitions = [None] if smooth else [BRepBuilderAPI_RoundCorner, BRepBuilderAPI_RightCorner]   # a mitre where a rounded corner cannot be built
        # a round section looks the same however it is turned, and its seam point swinging round the path made the sections "incompatible":
        # End twist does nothing to a lone circle
        end_twist = 0.0 if lone_circle(wire) is not None else end_twist_total
        stations = end_twist != 0.0 or end_scale != 1.0
        # taper and twist as sections along the path (see _station_sections); a taper keeps the law as a second way
        ways = (['sections'] + (['law'] if end_scale != 1.0 and end_twist == 0.0 else [])) if stations else ['plain']
        last = None
        for way in ways:
            for transition in transitions:
                pipe = BRepOffsetAPI_MakePipeShell(spine)
                if transition is not None:
                    pipe.SetTransitionMode(transition)
                if s.get('orientation') == 'parallel':
                    pipe.SetMode(gp_Ax2(gp_Pnt(*start), gp_Dir(*tangent)))
                elif auxiliary is not None:
                    pipe.SetMode(auxiliary[0], auxiliary[1])
                if way == 'law':
                    from OCP.BRepAdaptor import BRepAdaptor_CompCurve
                    from OCP.Law import Law_Linear
                    law = Law_Linear()
                    reach = BRepAdaptor_CompCurve(spine)
                    law.Set(reach.FirstParameter(), 1.0, reach.LastParameter(), end_scale)
                    pipe.SetLaw(wire, law, False, False)
                elif way == 'sections':
                    pipe.Add(wire)
                    count = max(12, int(math.ceil(math.degrees(abs(end_twist)) / 8.0)))
                    for section in _station_sections(wire, spine, start, end_scale, end_twist, count):
                        pipe.Add(section)
                else:
                    pipe.Add(wire)
                try:
                    pipe.Build()
                    if pipe.IsDone() and pipe.MakeSolid():
                        if _sound_solid(pipe.Shape()):
                            return pipe.Shape()
                        # a taper of a flat-sided section round a corner leaves a seam Open CASCADE calls invalid though the solid is right
                        from mtstudio.kernel.geometry_heal import heal_shape
                        healed, _ = heal_shape(pipe.Shape())
                        if _sound_solid(healed):
                            return healed
                except Exception as failure:      # Open CASCADE's own range errors (a corner it cannot round): the next way or corner mode is tried
                    last = failure
        raise ValueError('The sweep failed: check for tight bends, or a profile larger than the path bends allow' + (f' ({last})' if last else ''))

    solid = sweep(outer)
    for hole in holes:
        cut = tuned_boolean(BRepAlgoAPI_Cut, solid, sweep(hole))
        cut.Build()
        if not cut.IsDone():
            raise ValueError('The sweep could not cut the hole or hollow out of the solid')
        solid = cut.Shape()
    return _single_solid(solid, 'Sweep')


def _coil_frame(axis):
    """Two unit vectors square to the coil axis and to each other, chosen the same way every time."""
    z = axis
    pick = min(range(3), key=lambda i: abs(z[i]))
    helper = [0.0, 0.0, 0.0]
    helper[pick] = 1.0
    x = [z[1] * helper[2] - z[2] * helper[1], z[2] * helper[0] - z[0] * helper[2], z[0] * helper[1] - z[1] * helper[0]]
    length = math.sqrt(sum(c * c for c in x))
    x = [c / length for c in x]
    y = [z[1] * x[2] - z[2] * x[1], z[2] * x[0] - z[0] * x[2], z[0] * x[1] - z[1] * x[0]]
    return x, y


def _make_coil(s):
    """A wire wound as a helix about an axis: the helix is a straight line on a cylinder (so it is exact), and a round or square
    section is swept along it with its binormal held on the axis, which keeps the section from twisting."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeWire
    from OCP.BRepLib import BRepLib
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipeShell
    from OCP.Geom import Geom_CylindricalSurface
    from OCP.Geom2d import Geom2d_Line
    from OCP.gp import gp_Ax2, gp_Ax3, gp_Circ, gp_Dir, gp_Dir2d, gp_Pnt, gp_Pnt2d
    origin, axis, radius, pitch, turns, wire = s['origin'], s['axis'], s['radius'], s['pitch'], s['turns'], s['wire']
    x, y = _coil_frame(axis)
    sign = -1.0 if s.get('hand') == 'left' else 1.0
    surface = Geom_CylindricalSurface(gp_Ax3(gp_Pnt(*origin), gp_Dir(*axis), gp_Dir(*x)), radius)
    # on the cylinder's (angle, height) plane the helix is the line that gains `pitch` in height for every full turn
    line = Geom2d_Line(gp_Pnt2d(0.0, 0.0), gp_Dir2d(sign * 2 * math.pi, pitch))
    edge = BRepBuilderAPI_MakeEdge(line, surface, 0.0, turns * math.hypot(2 * math.pi, pitch)).Edge()
    BRepLib.BuildCurves3d_s(edge)
    spine = BRepBuilderAPI_MakeWire(edge).Wire()
    start = [origin[i] + radius * x[i] for i in range(3)]
    rise = pitch / (2 * math.pi)
    tangent = [sign * radius * y[i] + rise * axis[i] for i in range(3)]
    size = math.sqrt(sum(c * c for c in tangent))
    tangent = [c / size for c in tangent]
    if s.get('section') == 'square':
        across = [tangent[1] * x[2] - tangent[2] * x[1], tangent[2] * x[0] - tangent[0] * x[2], tangent[0] * x[1] - tangent[1] * x[0]]
        half = wire / 2
        corners = BRepBuilderAPI_MakePolygon()
        for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            corners.Add(gp_Pnt(*[start[i] + half * a * x[i] + half * b * across[i] for i in range(3)]))
        corners.Close()
        section = corners.Wire()
    else:
        section = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(gp_Pnt(*start), gp_Dir(*tangent)), wire / 2)).Edge()).Wire()
    pipe = BRepOffsetAPI_MakePipeShell(spine)
    pipe.SetMode(gp_Dir(*axis))
    pipe.Add(section)
    pipe.Build()
    if not (pipe.IsDone() and pipe.MakeSolid() and _sound_solid(pipe.Shape())):
        raise ValueError('The coil could not be built: check that the pitch is larger than the wire and the radius larger than half of it')
    return _single_solid(pipe.Shape(), 'Coil')


from mtstudio.kernel import selector_grammar as _selectors   # the words and their meanings, written once
FACE_SELECTORS = _selectors.words('face')
NAME_THE_FACES = ('Name the faces: a selector (' + ', '.join(FACE_SELECTORS) + ', comma separated) or points on them in at')


def _unique_faces(shape):
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp
    faces = indexed_map_of_shape()
    TopExp.MapShapes_s(shape, TopAbs_FACE, faces)
    return [occ_face(faces.FindKey(i)) for i in range(1, faces.Extent() + 1)]


def _face_normal(face):
    """The outward unit normal of a planar face, or None for a curved one."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Plane
    from OCP.TopAbs import TopAbs_REVERSED
    surface = BRepAdaptor_Surface(face)
    if surface.GetType() != GeomAbs_Plane:
        return None
    direction = surface.Plane().Axis().Direction()
    sign = -1.0 if face.Orientation() == TopAbs_REVERSED else 1.0
    return (sign * direction.X(), sign * direction.Y(), sign * direction.Z())


def _select_faces(shape, selector, near=(), facing=None):
    """Faces matching a comma-separated union of selectors (see FACE_SELECTORS); `near` (points, in metres) narrows them to the face nearest
    each point. With no selector, only the points count."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepBndLib import BRepBndLib
    from OCP.GeomAbs import GeomAbs_Cylinder
    names = [part.strip().lower() for part in str(selector or '').split(',') if part.strip()]
    unknown = [name for name in names if name not in FACE_SELECTORS]
    if unknown:
        raise ValueError(_selectors.refusal(unknown[0], 'face'))
    if not names and not near:
        raise ValueError(NAME_THE_FACES)
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    zmin, zmax = bbox_limits(box)[2], bbox_limits(box)[5]
    tolerance = 1e-6 * max(1.0, abs(zmax - zmin))
    chosen = []
    for face in _unique_faces(shape):
        normal = _face_normal(face)
        face_box = Bnd_Box()
        BRepBndLib.AddOptimal_s(face, face_box, False, False)
        low, high = bbox_limits(face_box)[2], bbox_limits(face_box)[5]

        def faces_toward(axis, sign, normal=normal):
            return normal is not None and sign * normal[axis] > 1 - 1e-6
        tests = {'all': True, 'planar': normal is not None, 'curved': normal is None,
                 'cylindrical': BRepAdaptor_Surface(face).GetType() == GeomAbs_Cylinder,
                 'top': low >= zmax - tolerance, 'bottom': high <= zmin + tolerance,
                 'vertical': normal is not None and abs(normal[2]) < 1e-6, 'horizontal': normal is not None and abs(normal[2]) > 1 - 1e-6,
                 'normal:+x': faces_toward(0, 1), 'normal:-x': faces_toward(0, -1), 'normal:+y': faces_toward(1, 1),
                 'normal:-y': faces_toward(1, -1), 'normal:+z': faces_toward(2, 1), 'normal:-z': faces_toward(2, -1)}
        if not names or any(tests[name] for name in names):
            chosen.append(face)
    if not chosen:
        raise ValueError(f'Face selector {selector!r} matched no faces of this solid')
    return _nearest_shapes(shape, chosen, near, 'face', facing) if near else chosen


def _face_spec(raw, **extra):
    selector = str(raw.get('selector') or '').strip()
    near = [list(_point(point, 'at')) for point in raw.get('at') or []]
    if not selector and not near:
        raise ValueError(NAME_THE_FACES)
    spec = {'solid': spec_of(raw['solid']), 'selector': selector, **extra}
    if near:
        spec['near'] = near
        facing = _facing_of(raw.get('at'))
        if facing:
            spec['facing'] = facing
    return spec


def _make_delete_faces(s):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Defeaturing
    from mtstudio.kernel.kernel_options import tuned_boolean
    base = build_shape(s['solid'])
    removal = BRepAlgoAPI_Defeaturing()
    removal.SetShape(base)
    for face in _select_faces(base, s['selector'], s.get('near') or (), s.get('facing')):
        removal.AddFaceToRemove(face)
    removal.SetRunParallel(False)
    removal.Build()
    if not removal.IsDone():
        raise ValueError('The faces could not be deleted: the neighbouring faces cannot close the gap')
    from mtstudio.kernel import history_naming
    history_naming.record('deleteFace', removal, [('A', base)], removal.Shape())   # Round 3 PF-036: the kept faces keep their names
    return _single_solid(removal.Shape(), 'Delete face')


def _make_press_pull(s):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
    from mtstudio.kernel.kernel_options import tuned_boolean
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
    from OCP.gp import gp_Vec
    base = build_shape(s['solid'])
    pulls = []
    for face in _select_faces(base, s['selector'], s.get('near') or (), s.get('facing')):
        normal = _face_normal(face)
        if normal is None:
            raise ValueError('Press pull moves flat faces; a curved face was selected')
        pulls.append(BRepPrimAPI_MakePrism(face, gp_Vec(*[c * s['distance'] for c in normal])).Shape())
    shape = base
    for prism in pulls:
        combine = (BRepAlgoAPI_Fuse if s['distance'] > 0 else BRepAlgoAPI_Cut)(shape, prism)
        combine.Build()
        if not combine.IsDone():
            raise ValueError('Press pull could not combine the moved face with the solid')
        shape = combine.Shape()
    merge = ShapeUpgrade_UnifySameDomain(shape, True, True, True)
    merge.Build()
    return _single_solid(merge.Shape(), 'Press pull')


def _make_draft(s):
    from OCP.BRepOffsetAPI import BRepOffsetAPI_DraftAngle
    from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
    base = build_shape(s['solid'])
    pull = gp_Dir(*s['pull'])
    neutral = gp_Pln(gp_Pnt(*s['origin']), pull)
    draft = BRepOffsetAPI_DraftAngle(base)
    for face in _select_faces(base, s['selector'], s.get('near') or (), s.get('facing')):
        draft.Add(face, pull, s['angle'], neutral)
        if not draft.AddDone():
            raise ValueError('Draft cannot be applied to one of the selected faces (it must be flat or a cone, and not lie in the neutral plane)')
    draft.Build()
    if not draft.IsDone():
        raise ValueError('The draft failed: the angle is too large for the faces it moves')
    from mtstudio.kernel import history_naming
    history_naming.record('draft', history_naming.Drafted(draft), [('A', base)], draft.Shape())     # Round 4 PF-036: the tilted faces keep their names
    return _single_solid(draft.Shape(), 'Draft')


def _make_rib(s):
    """A thin wall: the outline polygon (a path thickened in its plane) lifted along `vector`."""
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.gp import gp_Vec
    face = _profile_face({'polygon': s['polygon']})
    shape = BRepPrimAPI_MakePrism(face, gp_Vec(*s['vector']), True).Shape()
    if not _sound_solid(shape):
        raise ValueError('The rib outline crosses itself: the path bends back on itself more sharply than its thickness allows')
    return _single_solid(shape, 'Rib')


def _make_trim(s):
    """The part of a solid on one side of a plane: the solid in common with a block as wide as the solid on that side of the plane."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from mtstudio.kernel.kernel_options import tuned_boolean
    from OCP.BRepBndLib import BRepBndLib
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    base = build_shape(s['solid'])
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(base, box, False, False)
    limits = bbox_limits(box)
    big = 4 * math.dist(limits[:3], limits[3:]) + 1.0
    normal = [c if s['keep'] == 'above' else -c for c in s['normal']]
    frame = gp_Ax2(gp_Pnt(*s['origin']), gp_Dir(*normal))
    corner = gp_Pnt(*[s['origin'][i] - big / 2 * frame.XDirection().Coord(i + 1) - big / 2 * frame.YDirection().Coord(i + 1) for i in range(3)])
    block = BRepPrimAPI_MakeBox(gp_Ax2(corner, gp_Dir(*normal), frame.XDirection()), big, big, big).Shape()
    common = tuned_boolean(BRepAlgoAPI_Common, base, block)
    common.Build()
    if not common.IsDone():
        raise ValueError('The plane could not trim the solid')
    try:
        return _single_solid(common.Shape(), 'Trim')
    except ValueError as error:
        if 'empty' in str(error):
            raise ValueError(f"Nothing of the solid is {s['keep']} the plane") from error
        raise ValueError(str(error).replace('Trim produced', 'The plane cuts the solid into')) from error


def _single_solid(shape, what):
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    if shape.IsNull():
        raise ValueError(f'{what} produced no shape')
    solids = []
    explorer = TopExp_Explorer(shape, TopAbs_SOLID)
    while explorer.More():
        solids.append(occ_solid(explorer.Current()))
        explorer.Next()
    if not solids:
        raise ValueError(f'{what} produced no solid (the result is empty)')
    if len(solids) > 1:
        raise ValueError(f'{what} produced {len(solids)} separate solids where one solid is needed; join them with a Boolean union whose tool '
                         'bridges them, or group them')
    from mtstudio.kernel.geometry_mesh import valid_as
    return valid_as(solids[0], shape)


def _kept_together(a, b):
    """Two solids (or multi-body parts) kept side by side as one multi-body part, without a Boolean."""
    from OCP.BRep import BRep_Builder
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS_Compound
    builder, compound = BRep_Builder(), TopoDS_Compound()
    builder.MakeCompound(compound)
    for shape in (a, b):
        explorer = TopExp_Explorer(shape, TopAbs_SOLID)
        while explorer.More():
            builder.Add(compound, explorer.Current())
            explorer.Next()
    return compound


def _bodies(shape, what):
    """The solids of a result kept together: the one solid, or, when an operation splits a part (a channel cut through a profile leaves two
    rails), a compound of all of them, a multi-body part. Its volume is the sum of the bodies; a later Boolean union whose tool bridges them
    joins them into one solid, and fillets, cuts, moves and measurements take it as it is."""
    from OCP.BRep import BRep_Builder
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS_Compound
    if shape.IsNull():
        raise ValueError(f'{what} produced no shape')
    solids = []
    explorer = TopExp_Explorer(shape, TopAbs_SOLID)
    while explorer.More():
        solids.append(occ_solid(explorer.Current()))
        explorer.Next()
    if not solids:
        raise ValueError(f'{what} produced no solid (the result is empty)')
    from mtstudio.kernel.geometry_mesh import valid_as
    if len(solids) == 1:
        return valid_as(solids[0], shape)
    compound, builder = TopoDS_Compound(), BRep_Builder()
    builder.MakeCompound(compound)
    for solid in solids:
        builder.Add(compound, solid)
    return valid_as(compound, shape)


def _make_loft(s):
    from mtstudio.kernel.geometry_backend import loft_shape
    profiles = [{'center': row[:3], 'normal': row[3:6], 'radius': row[6]} for row in s['sections']]
    solid = _single_solid(loft_shape(profiles, ruled=True, solid=True), 'Loft')
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    properties = GProp_GProps()
    from mtstudio.kernel.occ_compat import volume_properties
    volume_properties(solid, properties)
    return occ_solid(solid.Reversed()) if properties.Mass() < 0 else solid   # sections listed tail first give an inside-out shell


def _make_loft_edges(s):
    """A ruled loft whose sections keep their own straight lines and arcs: one face between each pair of matching edges (a plane, a cone or
    a ruled face), instead of a flat strip per sampled point."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeWire
    from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections
    from mtstudio.kernel.geometry_mesh import is_valid
    builder = BRepOffsetAPI_ThruSections(True, True, 1e-7)
    builder.CheckCompatibility(False)
    for loop in s['loops']:
        wire = BRepBuilderAPI_MakeWire()
        for segment in loop:
            wire.Add(_sketch_edge(segment, None))
        if not wire.IsDone():
            raise ValueError('A loft section could not be joined into a closed outline')
        builder.AddWire(wire.Wire())
    builder.Build()
    if not builder.IsDone() or builder.Shape().IsNull() or not is_valid(builder.Shape()):
        raise ValueError('Open CASCADE could not loft the edges of the drawn sections')
    return _outward(_single_solid(builder.Shape(), 'Loft'))


def _outward(solid):
    """The solid the right way out: sections listed tail first give an inside-out one."""
    from OCP.GProp import GProp_GProps
    from mtstudio.kernel.occ_compat import volume_properties
    properties = GProp_GProps()
    volume_properties(solid, properties)
    return occ_solid(solid.Reversed()) if properties.Mass() < 0 else solid


def _make_loft_outlines(s):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakePolygon
    from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.gp import gp_Pnt
    builder = BRepOffsetAPI_ThruSections(True, True, 1e-7)
    builder.CheckCompatibility(False)
    for loop in s['loops']:
        polygon = BRepBuilderAPI_MakePolygon()
        for point in loop:
            polygon.Add(gp_Pnt(*point))
        polygon.Close()
        builder.AddWire(polygon.Wire())
    builder.Build()
    if not builder.IsDone() or builder.Shape().IsNull():
        raise ValueError('Open CASCADE loft through the drawn sections failed')
    from mtstudio.kernel.geometry_mesh import is_valid
    if not is_valid(builder.Shape()):
        raise ValueError('Open CASCADE produced an invalid loft through the drawn sections')
    solid = _single_solid(builder.Shape(), 'Loft')
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    properties = GProp_GProps()
    from mtstudio.kernel.occ_compat import volume_properties
    volume_properties(solid, properties)
    return occ_solid(solid.Reversed()) if properties.Mass() < 0 else solid


from mtstudio.kernel.kernel_options import FUZZY_GAP   # a union of two solids this close is treated as touching (kernel_options)


def _solid_count(shape):
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    explorer, count = TopExp_Explorer(shape, TopAbs_SOLID), 0
    while explorer.More():
        count += 1; explorer.Next()
    return count


from mtstudio.kernel.kernel_options import tune


def _boolean_shape(kind, a, b, fuzzy=None):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
    from mtstudio.kernel.kernel_options import tuned_boolean
    from mtstudio.kernel.occ_compat import list_of_shape
    # Built empty and run once: the constructor that takes both shapes already runs the operation, and the Build() after it ran it a second time.
    builder = {'union': BRepAlgoAPI_Fuse, 'difference': BRepAlgoAPI_Cut, 'intersection': BRepAlgoAPI_Common}[kind]()
    arguments, tools = list_of_shape(), list_of_shape()
    arguments.Append(a)
    tools.Append(b)
    builder.SetArguments(arguments)
    builder.SetTools(tools)
    tune(builder, fuzzy=fuzzy)
    builder.Build()
    if not builder.IsDone():
        raise ValueError(f"Boolean {kind} failed in Open CASCADE")
    shape = builder.Shape()
    from mtstudio.kernel import history_naming
    history_naming.record(kind, builder, [('A', a), ('T', b)], shape)      # the result's faces named from the operands' (persistent naming)
    if kind == 'union':
        from mtstudio.kernel.geometry_mesh import is_valid
        from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
        unify = ShapeUpgrade_UnifySameDomain(shape, True, True, True)
        unify.Build()
        merged = unify.Shape()
        history_naming.record('merge', history_naming.History(unify.History()), [('M', shape)], merged)
        # merging coplanar/same-surface faces is cosmetic only (fewer faces to show and mesh); on some unions it corrupts an otherwise
        # valid result (a sphere whose centre sits just inside a box face: the raw fuse is a fine solid, the merge is not). Never let a
        # cosmetic step turn a good union into one that looks "invalid" downstream.
        if is_valid(merged) or not is_valid(shape):
            shape = merged
    if not fuzzy and kind in ('union', 'difference'):
        shape = _not_lost(kind, a, b, shape)
    return shape


LOST_TOOL = 1e-6     # share of the volume: a union whose volume is one operand's, or a cut that left the target as it was, is looked at again. (It was
                     # 1e-9: a slot whose corner lay 0.3 micrometres off a sloped edge was not cut, and the uncut solid had changed by 7e-8.)
TINY_TOOL = 1e-9     # a tool smaller than this share of the result could be in it without showing in the volume
LOST_FUZZY = 1e-6    # metres: the fuzzy value of that second look


def _volume(shape):
    """For the lost-tool check below: it asks whether a Boolean's result has the same volume as an operand to a millionth; the default
    integration gives a result made of that operand's own faces the same value, and is many times quicker once a face is a spline."""
    from mtstudio.kernel.occ_compat import shape_volume
    return shape_volume(shape, fast=True)


def _sliver(shape):
    """When a union came out as one solid and loose chips each under a millionth of it, the largest chip: (volume m3, centre); else None.
    Open CASCADE leaves such a chip where a hollow tube's end overlaps a plate at some sizes (APP_GAPS_FROM_BIKE_WORK_2026-11-29.md,
    gap 2: a 1 mm3 chip on a 2.2 litre frame), and no fuzzy value, nudge or repair fixes it; the message then says so instead of
    "meet only along an edge"."""
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    from OCP.GProp import GProp_GProps
    from mtstudio.kernel.occ_compat import volume_properties
    pieces, explorer = [], TopExp_Explorer(shape, TopAbs_SOLID)
    while explorer.More():
        properties = GProp_GProps()
        volume_properties(explorer.Current(), properties)
        centre = properties.CentreOfMass()
        pieces.append((properties.Mass(), (centre.X(), centre.Y(), centre.Z())))
        explorer.Next()
    if len(pieces) < 2:
        return None
    pieces.sort(key=lambda row: row[0], reverse=True)
    if pieces[0][0] <= 0 or any(volume > 1e-6 * pieces[0][0] for volume, _ in pieces[1:]):
        return None
    return pieces[1]


def _not_lost(kind, a, b, shape):
    """The result of a Boolean, made again with a small fuzzy value when Open CASCADE silently dropped the tool. Where two solids meet on a
    face whose vertices agree only to about 1e-7 m (a loft of flat facets against an extruded flange), the fuse returned the target alone,
    valid, with the flange gone. A union equal to its bigger operand, or a cut that changed nothing, is therefore made again on copies with a
    1 micrometre fuzzy value; the second result is taken when it is valid and differs (a tool that really lies inside, or clear of the
    target, gives the same volume again, and the first result stands)."""
    va, vb, vr = _volume(a), _volume(b), _volume(shape)
    if va <= 0 or vb <= 0:
        return shape
    if kind == 'union':
        suspect = vr <= 0 or min(va, vb) > TINY_TOOL * vr and abs(vr - max(va, vb)) <= LOST_TOOL * vr
    else:
        suspect = vr <= 0 or abs(vr - va) <= LOST_TOOL * va      # nothing left: the tool covers the whole part, or the cut went wrong
    if not suspect:
        return shape
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
    from mtstudio.kernel.geometry_mesh import is_valid
    try:   # copies: a fuzzy Boolean raises the tolerances of the shapes it is given, and a and b are cached operands of other operations
        again = _boolean_shape(kind, BRepBuilderAPI_Copy(a).Shape(), BRepBuilderAPI_Copy(b).Shape(), LOST_FUZZY)
    except ValueError:
        return shape
    if abs(_volume(again) - vr) > 1e-6 * max(va, vb) and is_valid(again):
        return again
    return shape


def _gap_between(a, b):
    from mtstudio.kernel.true_distance import distance as true_distance
    distance = true_distance(a, b)
    if not distance.IsDone():
        return None, ''
    if not distance.NbSolution():
        return distance.Value(), ''
    spots = [f'({p.X() * 1000:.4g}, {p.Y() * 1000:.4g}, {p.Z() * 1000:.4g})' for p in (distance.PointOnShape1(1), distance.PointOnShape2(1))]
    return distance.Value(), f' (nearest at {spots[0]} mm on the first and {spots[1]} mm on the second)'


def _make_boolean(s):
    from mtstudio.kernel.boolean_chain import one_shot
    done = one_shot(s)     # a run of unions (or of cuts) made in one operation; None when it should be done step by step
    if done is not None:
        return done
    a, b = build_shape(s['a']), build_shape(s['b'])
    try:
        shape = _boolean_shape(s['kind'], a, b)
    except ValueError:
        if not (s['kind'] == 'union' and s.get('bodies')):
            raise
        return _kept_together(a, b)        # Open CASCADE cannot fuse them: keep both as bodies of one part
    if s['kind'] == 'union' and s.get('bodies'):
        from mtstudio.kernel.geometry_mesh import is_valid
        if not is_valid(shape):
            return _kept_together(a, b)    # a fuse that comes out broken: the two bodies as they were
    if s.get('partial'):   # one step of a union of several solids (BooleanUnion tools): the pieces may still be apart until a later solid joins them
        return shape
    if s['kind'] == 'union' and _solid_count(shape) > 1:
        fused = _boolean_shape('union', a, b, FUZZY_GAP)   # nearly touching solids: let Open CASCADE treat the sliver gap as contact
        if _solid_count(fused) == 1:
            return _single_solid(fused, 'Boolean union')
        if s.get('bodies'):        # asked to keep the pieces: a multi-body part (see _bodies)
            return _bodies(shape, 'Boolean union')
        if s['a'].get('partial'):   # the last step of a union of several solids: say which pieces stay apart, not "the two solids"
            raise ValueError(f'Boolean union: the solids do not all touch, so the result is {_solid_count(shape)} separate solids; overlap them, close the gaps, or group them')
        chip = _sliver(shape)
        if chip is not None:
            volume, (x, y, z) = chip
            raise ValueError(f'Boolean union: Open CASCADE left a loose chip of {volume * 1e9:.3g} mm3 near ({x * 1000:.1f}, {y * 1000:.1f}, {z * 1000:.1f}) mm; '
                             'the solids overlap, but a tube end or edge meets the other solid awkwardly there. Change a size there slightly '
                             '(a tube diameter, an end point) or close the hollow tube end')
        gap, where = _gap_between(a, b)      # where, not only how far: a model moved two screw posts five times by guess (2026-12-17)
        if gap and gap > 1e-9:     # metres: below a micrometre's thousandth it is rounding (2e-17 mm was reported as a gap), so they touch along an edge
            raise ValueError(f'Boolean union: the two solids are {gap * 1000:.4g} mm apart and do not touch{where}, so the result is {_solid_count(shape)} separate solids; overlap them, close the gap, or group them')
        raise ValueError(f'Boolean union: the two solids meet only along an edge or at a point, so the result is {_solid_count(shape)} separate solids; overlap them or group them')
    if s['kind'] == 'difference':
        if s.get('bodies'):   # a cut that splits the part keeps every piece: a multi-body result (see _bodies)
            return _bodies(shape, 'Boolean difference')
        count = _solid_count(shape)
        if count > 1:
            raise ValueError(f'Boolean difference produced {count} separate solids where one solid is needed: set bodies = "keep all" to keep them '
                             'as a multi-body part (a later Boolean union whose tool bridges them makes one solid again), or change the cut so it leaves one piece')
    return _single_solid(shape, f"Boolean {s['kind']}")


def _unique_edges(shape):
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp
    from OCP.TopoDS import TopoDS
    edges = indexed_map_of_shape()
    TopExp.MapShapes_s(shape, TopAbs_EDGE, edges)
    return [occ_edge(edges.FindKey(i)) for i in range(1, edges.Extent() + 1)]


SELECTORS = _selectors.words('edge')


def _hole_edges(shape):
    """The circular edges that bound a hole: a concave cylindrical face (its material outside, as in a bore, a drilled hole or the round end of a slot)
    that wraps at least half way round its axis, so the arcs of an inside fillet (a quarter round) are not taken for holes."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
    from OCP.BRepGProp import BRepGProp_Face
    from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Cylinder
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from OCP.gp import gp_Pnt, gp_Vec
    from mtstudio.kernel.occ_compat import occ_face
    found = []
    faces = TopExp_Explorer(shape, TopAbs_FACE)
    while faces.More():
        face = occ_face(faces.Current())
        faces.Next()
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() != GeomAbs_Cylinder or surface.LastUParameter() - surface.FirstUParameter() < math.pi - 1e-6:
            continue
        u = 0.5 * (surface.FirstUParameter() + surface.LastUParameter())
        v = 0.5 * (surface.FirstVParameter() + surface.LastVParameter())
        here, normal = gp_Pnt(), gp_Vec()
        BRepGProp_Face(face).Normal(u, v, here, normal)   # the outward normal (the face's orientation counted)
        axis = surface.Cylinder().Axis()
        origin, direction = axis.Location(), axis.Direction()
        to_point = gp_Vec(origin, here)
        radial = to_point - gp_Vec(direction) * to_point.Dot(gp_Vec(direction))
        if normal.Dot(radial) >= 0:   # the normal points away from the axis: a boss or a rounded outside edge, not a hole
            continue
        edges = TopExp_Explorer(face, TopAbs_EDGE)
        while edges.More():
            edge = occ_edge(edges.Current())
            edges.Next()
            if BRepAdaptor_Curve(edge).GetType() == GeomAbs_Circle and not any(edge.IsSame(other) for other in found):
                found.append(edge)
    return found


def _edge_concavity(shape):
    """Each edge's kind where its two faces meet, as Open CASCADE's offset analysis reads it: a function edge -> set of 'convex', 'concave'."""
    from OCP.BRepOffset import BRepOffset_Analyse
    from OCP.ChFiDS import ChFiDS_Concave, ChFiDS_Convex
    analysis = BRepOffset_Analyse(shape, math.radians(1))

    def kinds(edge):
        try:
            types = [interval.Type() for interval in analysis.Type(edge)]
        except Exception:
            return set()
        return {'convex' for kind in types if kind == ChFiDS_Convex} | {'concave' for kind in types if kind == ChFiDS_Concave}
    return kinds


FACING_TOLERANCE = math.cos(math.radians(25))   # a pick's direction may be this far (either way along the line) from the shape's before it is refused


def _direction_at(measure, candidate, what):
    """Which way a candidate points where the measured point is nearest to it: a face's normal or an edge's tangent (unit), or None."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepGProp import BRepGProp_Face
    from OCP.ShapeAnalysis import ShapeAnalysis_Surface
    from OCP.gp import gp_Pnt, gp_Vec
    nearest = measure.PointOnShape2(1)   # the nearest point on the candidate, wherever it lies (inside a face, on its boundary, at an edge's end)
    here, vector = gp_Pnt(), gp_Vec()
    if what == 'face':
        uv = ShapeAnalysis_Surface(BRep_Tool.Surface_s(candidate)).ValueOfUV(nearest, 1e-7)
        BRepGProp_Face(candidate).Normal(uv.X(), uv.Y(), here, vector)
    else:
        adaptor = BRepAdaptor_Curve(candidate)
        try:
            parameter = measure.ParOnEdgeS2(1)[0]
        except Exception:   # the nearest point is an end of the edge (a vertex): the edge's tangent there
            first, last = adaptor.FirstParameter(), adaptor.LastParameter()
            parameter = first if adaptor.Value(first).Distance(nearest) <= adaptor.Value(last).Distance(nearest) else last
        adaptor.D1(parameter, here, vector)
    size = vector.Magnitude()
    return (vector.X() / size, vector.Y() / size, vector.Z() / size) if size > 1e-12 else None


def _moved_along(measures, point, want):
    """The one flat face that faces the way the pick did and has the pick straight above or below it: the clicked face after a thickness or a
    height changed, however far it moved. None when there is no such face, or more than one (a stepped part)."""
    found = []
    for distance, face, measure in measures:
        normal = _face_normal(face)
        if normal is None or sum(a * b for a, b in zip(normal, want)) < 0.999 or not (measure.IsDone() and measure.NbSolution()):
            continue
        q = measure.PointOnShape2(1)
        gap = [q.X() - point[0], q.Y() - point[1], q.Z() - point[2]]
        along = sum(a * b for a, b in zip(gap, normal))
        if math.sqrt(max(sum(c * c for c in gap) - along * along, 0.0)) <= 1e-6:
            found.append(face)
    return found[0] if len(found) == 1 else None


GROWTH = (1.0, 2.5, 5.0)   # how far a directed pick searches, in multiples of 2% of the diagonal: 2%, 5%, 10%


def _nearest_shapes(shape, candidates, points, what='edge', facing=None):
    """For each point, the candidate edge or face nearest to it (every one tied with the nearest, so a corner takes the edges that meet there),
    refused when even the nearest is farther than 2% of the solid's diagonal. A point that carries a direction (`facing`: the way the face or
    edge pointed where it was picked) takes only a candidate that points the same way, the nearest of those within 2%: so a pick near the
    corner of two faces names the face that was clicked. When none points that way that close (the model has changed since the pick: a
    dimension grew and the face moved) the search widens to 5% and then 10%; a widened search takes the one face or edge that points that
    way, and an error that lists the candidates when there are several or none, never another face by chance."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.gp import gp_Pnt
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    limits = bbox_limits(box)
    reach = 0.02 * math.dist(limits[:3], limits[3:])
    chosen = []

    def way_text(way):
        return 'no clear direction' if way is None else ', '.join(f'{c:.2f}' for c in way)
    for index, point in enumerate(points):
        want = facing[index] if facing and index < len(facing) else None
        vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex()
        measures = []
        for edge in candidates:
            measure = BRepExtrema_DistShapeShape(vertex, edge)
            measures.append((measure.Value() if measure.IsDone() else math.inf, edge, measure))
        from mtstudio.kernel import pick_memory
        called, name = pick_memory.named(what, point, want, shape, candidates)      # the name in the file goes before the place (audit SK-125)
        if len(called) > 1:      # the step made several like it, or a cut split it: the one at the place, and never a guess
            near = [row for row in measures if any(row[1].IsSame(one) for one in called)]
            least = min(row[0] for row in near)
            if least > reach:
                again = pick_memory.recall_on(what, point, want, [(row[0], row[1], None, True) for row in near], reach / 0.02, shape)
                if again is None:
                    raise ValueError(f'{len(called)} {what}s are {name} now and none is at the pick ({", ".join(f"{c * 1000:g}" for c in point)}) mm. Pick it again')
                called = [again]
            else:
                called = [row[1] for row in near if row[0] <= least + 1e-9]
        if called:
            chosen += [one for one in called if one not in chosen]
            pick_memory.remember(what, point, want, called, shape)
            continue
        if name and pick_memory.REANCHORED.get() is not None:
            pick_memory.REANCHORED.get().append({'what': what, 'point': list(point), 'by': 'gone', 'name': name})
        best = min((row[0] for row in measures), default=math.inf)
        where = ', '.join(f'{c:g}' for c in point)
        if want is None:
            if best > reach:
                # the nearest ones, each with the point on it closest to the pick: a retry can give one of these (docs/harness/21, class
                # gap 9: the knight's fillet pick 5.7 mm off its edge was guessed again, as the error said how far but not where)
                near = sorted((row for row in measures if row[2].IsDone() and row[2].NbSolution()), key=lambda row: row[0])[:3]
                said = '; '.join('(' + ', '.join(f'{c * 1000:.4g}' for c in (lambda q: (q.X(), q.Y(), q.Z()))(row[2].PointOnShape2(1))) + ') mm'
                                 for row in near)
                raise ValueError(f'No {what} near the point ({where}) m: the nearest is {best:g} m away, farther than {reach:g} m'
                                 + (f'. The nearest {what}s pass through: {said}' if said else ''))
            chosen += [edge for distance, edge, _ in measures if distance <= best + 1e-9 and edge not in chosen]
            continue
        rows = []   # every candidate within the widest search, with the way it points there
        for distance, edge, measure in measures:
            if distance <= reach * GROWTH[-1]:
                way = _direction_at(measure, edge, what)
                rows.append((distance, edge, way, way is not None and abs(sum(a * b for a, b in zip(way, want))) >= FACING_TOLERANCE))
        matching, step = [], GROWTH[0]
        for step in GROWTH:
            near = [(distance, edge, way) for distance, edge, way, aligned in rows if aligned and distance <= reach * step]
            if what == 'face' and len(near) > 1:      # a thin plate's other side points along the same line, but the other way: the side that was clicked wins
                near = [row for row in near if sum(a * b for a, b in zip(row[2], want)) > 0] or near
            matching = [(distance, edge) for distance, edge, _ in near]
            if matching:
                break
        def every_row():   # all candidates, however far: a face can move a long way when a dimension changes
            for distance, edge, measure in measures:
                way = _direction_at(measure, edge, what)
                yield distance, edge, way, way is not None and abs(sum(a * b for a, b in zip(way, want))) >= FACING_TOLERANCE
        if matching and step == GROWTH[0]:
            closest = min(distance for distance, _ in matching)
            picked = [edge for distance, edge in matching if distance <= closest + 1e-9]
            from mtstudio.kernel import pick_memory
            # the nearest may be another step's face after an edit changed the topology: the remembered step's face is then taken
            picked = pick_memory.prefer(what, point, want, picked, lambda: list(every_row()), shape)
            chosen += [edge for edge in picked if edge not in chosen]
            pick_memory.remember(what, point, want, picked, shape)   # what this pick names, so it can be found again after the model changes
            continue
        from mtstudio.kernel import pick_memory
        # only when it is sure: not when the pick lies on a face that points another way (that one was clicked, or the pick is wrong), nor when
        # several faces near it point the right way (they are listed below, not guessed)
        moved = _moved_along(measures, point, want) if what == 'face' and best > 1e-6 and len(matching) <= 1 else None
        again = pick_memory.recall_on(what, point, want, list(every_row()), reach / 0.02, shape, moved)
        if again is not None:   # out of reach now, but clearly the same face or edge as before (pick_memory)
            if again not in chosen:
                chosen.append(again)
            continue
        if moved is not None:
            if moved not in chosen:
                chosen.append(moved)
            pick_memory.remember(what, point, want, [moved], shape)
            continue
        listing = '; '.join(f'a {what} {distance * 1000:.1f} mm away points {way_text(way)}' for distance, _, way, _ in sorted(rows, key=lambda row: row[0])[:4]) or f'no {what} within {reach * GROWTH[-1] * 1000:.0f} mm'
        wanted = ', '.join(f'{c:.2f}' for c in want)
        if matching and len(matching) == 1:
            if matching[0][1] not in chosen:
                chosen.append(matching[0][1])
            continue
        if matching:
            raise ValueError(f"{len(matching)} {what}s near the pick ({where}) m point the way it did when picked ({wanted}) and none is close enough to be the one: {listing}. "
                             f'The model has changed since the pick, so pick it again')
        raise ValueError(f"The {what} nearest to the pick ({where}) m does not point the way it did when picked ({wanted}): {listing}. "
                         f'The model has changed since the pick, so pick it again')
    return chosen


def _nearest_edges(shape, candidates, points, facing=None):
    return _nearest_shapes(shape, candidates, points, 'edge', facing)


def _select_edges(shape, selector, near=(), facing=None):
    """Edges matching a comma-separated union of selectors (see SELECTORS). `near` (points, in metres) narrows them to the edge nearest each point."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepBndLib import BRepBndLib
    from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Line
    names = [part.strip() for part in str(selector).split(',') if part.strip()] or ['all']
    unknown = [name for name in names if name not in SELECTORS]
    if unknown:
        raise ValueError(_selectors.refusal(unknown[0], 'edge'))
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    zmin, zmax = bbox_limits(box)[2], bbox_limits(box)[5]
    tolerance = 1e-6 * max(1.0, abs(zmax - zmin))
    holes = _hole_edges(shape) if 'holes' in names else []
    concavity = _edge_concavity(shape) if {'convex', 'concave'} & set(names) else None
    chosen = []
    for edge in _unique_edges(shape):
        curve = BRepAdaptor_Curve(edge)
        edge_box = Bnd_Box()
        BRepBndLib.AddOptimal_s(edge, edge_box, False, False)
        low, high = bbox_limits(edge_box)[2], bbox_limits(edge_box)[5]

        def parallel(axis, curve=curve):
            if curve.GetType() != GeomAbs_Line:
                return False
            d = curve.Line().Direction()
            return abs(abs((d.X(), d.Y(), d.Z())[axis]) - 1) < 1e-6
        tests = {'all': True, 'straight': curve.GetType() == GeomAbs_Line, 'circular': curve.GetType() == GeomAbs_Circle,
                 'parallel-x': parallel(0), 'parallel-y': parallel(1), 'parallel-z': parallel(2),
                 'top': low >= zmax - tolerance, 'bottom': high <= zmin + tolerance,
                 'holes': any(edge.IsSame(hole) for hole in holes)}
        if concavity is not None:   # convex and concave name straight edges only: a curved one is the rim of a hole or a fillet, which have their own words
            kinds = concavity(edge) if curve.GetType() == GeomAbs_Line else set()
            tests['convex'], tests['concave'] = 'convex' in kinds, 'concave' in kinds
        if any(tests[name] for name in names):
            chosen.append(edge)
    if not chosen:
        raise ValueError(f'Edge selector {selector!r} matched no edges of this solid')
    return _nearest_edges(shape, chosen, near, facing) if near else chosen


def _try_edge_treatment(kind, base, edges, size, second=None, angle=None, rescale=True):
    """(ok, shape): ok is False both when Open CASCADE could not build the blend and when it built one BRepCheck calls invalid (a silent bad
    result otherwise, the same way a wrong boolean volume was silent until it was measured: R3 of the ToolBox build)."""
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.BRepFilletAPI import BRepFilletAPI_MakeChamfer, BRepFilletAPI_MakeFillet
    builder = (BRepFilletAPI_MakeFillet if kind == 'fillet' else BRepFilletAPI_MakeChamfer)(base)
    for edge in edges:
        if kind == 'fillet' and second is not None:
            builder.Add(size, second, edge)   # a radius that changes steadily from one end of the edge to the other
        elif kind == 'chamfer' and (second is not None or angle is not None):
            face = _first_face_of(base, edge)
            if angle is not None:
                builder.AddDA(size, angle, edge, face)   # distance along the face, then the angle the bevel makes with it
            else:
                builder.Add(size, second, edge, face)    # two distances: the first along the face, the second along the other face
        else:
            builder.Add(size, edge)
    try:
        builder.Build()
        done = builder.IsDone()
    except Exception:       # "TopoDS_Builder::Add" on an outline of two splines that touch smoothly: the larger copy builds
        done = False
    if not done:
        return _try_edge_treatment_scaled(kind, base, edges, size, second, angle) if rescale else (False, None)
    shape = builder.Shape()
    from mtstudio.kernel import history_naming
    history_naming.record(kind, builder, [('A', base)], shape, generated=True)      # the faces it keeps, trims and makes from edges, named
    return BRepCheck_Analyzer(shape).IsValid(), shape


def _try_edge_treatment_scaled(kind, base, edges, size, second=None, angle=None, factor=1000.0):
    """The same blend built on a copy scaled up by `factor` and scaled back. Open CASCADE's fillet is sensitive to the size of the part in its
    own units: a radius that changes along one edge of a 60 x 40 x 20 mm box (0.06 m) failed at metre scale and built in millimetres (pass 22).
    Only tried when the plain attempt fails, so a blend that already works is untouched."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.BRepFilletAPI import BRepFilletAPI_MakeChamfer, BRepFilletAPI_MakeFillet
    from OCP.gp import gp_Pnt, gp_Trsf
    up, down = gp_Trsf(), gp_Trsf()
    up.SetScale(gp_Pnt(0, 0, 0), factor)
    down.SetScale(gp_Pnt(0, 0, 0), 1.0 / factor)
    grown = BRepBuilderAPI_Transform(base, up, True)
    big = grown.Shape()
    builder = (BRepFilletAPI_MakeFillet if kind == 'fillet' else BRepFilletAPI_MakeChamfer)(big)
    for edge in edges:
        moved = grown.ModifiedShape(edge)
        if moved.IsNull():
            return False, None
        from mtstudio.kernel.occ_compat import occ_edge
        moved = occ_edge(moved)
        if kind == 'fillet' and second is not None:
            builder.Add(size * factor, second * factor, moved)
        elif kind == 'chamfer' and (second is not None or angle is not None):
            face = _first_face_of(big, moved)
            if angle is not None:
                builder.AddDA(size * factor, angle, moved, face)
            else:
                builder.Add(size * factor, second * factor, moved, face)
        else:
            builder.Add(size * factor, moved)
    builder.Build()
    if not builder.IsDone():
        return False, None
    shape = BRepBuilderAPI_Transform(builder.Shape(), down, True).Shape()
    return BRepCheck_Analyzer(shape).IsValid(), shape


def _first_face_of(shape, edge):
    """A face of the solid that has this edge on its boundary (the first found): the face a chamfer's first distance is measured along."""
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_face
    faces = TopExp_Explorer(shape, TopAbs_FACE)
    while faces.More():
        face = occ_face(faces.Current())
        edges = TopExp_Explorer(face, TopAbs_EDGE)
        while edges.More():
            if edges.Current().IsSame(edge):
                return face
            edges.Next()
        faces.Next()
    raise ValueError('That edge belongs to no face, so a chamfer cannot be measured from it')


def _make_edge_treatment(s):
    base = build_shape(s['solid'])
    edges = _select_edges(base, s.get('selector', 'all'), s.get('near') or (), s.get('facing'))
    left_out = []
    if s.get('except_near'):   # edges named only to be left alone (SolidWorks and CATIA call it keeping edges): all but these
        left_out = _nearest_edges(base, _unique_edges(base), s['except_near'], None)
        edges = [edge for edge in edges if not any(edge.IsSame(other) for other in left_out)]
        if not edges:
            raise ValueError('Every selected edge is also in the list of edges to leave out, so nothing is left to treat')
    if s.get('continuity') == 'G2' or s.get('corner') == 'miter' or s.get('tangentChain') is False or s.get('rho') is not None:
        from mtstudio.kernel.geometry_fillet_sections import trimmed_fillet
        from mtstudio.kernel.geometry_fillet_smooth import plain_edges, smooth_round
        rolling = s.get('corner') == 'rolling ball'
        if rolling and s.get('continuity') == 'G2':
            raise ValueError('A rolling-ball fillet has G1 contact. Choose automatic or miter for G2 contact.')
        if s.get('rho') is not None and (rolling or s.get('continuity') == 'G2'):     # a conic section (PF-046 round 4) is built as a section
            raise ValueError('A conic fillet is built edge by edge as a section: choose the automatic or miter corner and G1.')
        if rolling:
            from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
            contours = BRepFilletAPI_MakeFillet(base)
            for edge in edges:
                contours.Add(edge)
            for contour in range(1, contours.NbContours() + 1):
                for i in range(1, contours.NbEdges(contour) + 1):
                    if not any(contours.Edge(contour, i).IsSame(edge) for edge in edges):
                        raise ValueError('The rolling-ball corner continues onto an unselected tangent edge. Choose miter to stop there.')
        else:
            g2 = s.get('continuity') == 'G2'
            if g2 and s.get('corner') != 'miter' and s.get('tangentChain', True) and not left_out and not plain_edges(base, edges):      # a curved rim, or free-form sides
                shape = smooth_round(base, edges, s['size'])
            else:
                shape = trimmed_fillet(base, edges, s['size'], g2, s.get('tangentChain', True), left_out, s.get('rho'))
            return _bodies(shape, 'Fillet')
    extra = {'second': s.get('size2'), 'angle': s.get('angle')}
    ok, shape = _try_edge_treatment(s['kind'], base, edges, s['size'], **extra)
    if ok:
        if not any(value is not None for value in extra.values()):
            shape = _blends_that_meet(base, edges, s, shape)
        return _bodies(shape, s['kind'].capitalize())   # a multi-body part keeps its bodies; the edges named by `at` pick the body
    probe = s['size'] / 50          # smaller than any size a person would ask for: if this also fails, no size will
    if probe < s['size'] and not _try_edge_treatment(s['kind'], base, edges, probe, rescale=False, **{k: (v / 50 if k == 'second' and v else v) for k, v in extra.items()})[0]:
        which = 'The edge' if len(edges) == 1 else f'One of the {len(edges)} edges'
        other = ' Fillet may still work on the same edges (a rounded blend, rather than a straight bevel, can succeed where Chamfer cannot).' if s['kind'] == 'chamfer' else ''
        raise ValueError(f"{s['kind'].capitalize()} failed: {which} cannot be {s['kind']}ed at any size there (the faces meeting it may already be "
                         'a smooth, tangent blend, or several surfaces meet in a way Open CASCADE\'s fillet engine cannot solve for that edge).'
                         f'{other} Draw the blend into the sketch instead, or narrow the selector or `at` to avoid that edge.')
    raise ValueError(f"{s['kind'].capitalize()} failed: size {_mm_text(s['size'])} is too large for an edge, "
                     'or an edge (for example a cylinder seam) cannot be treated')


def _blends_that_meet(base, edges, s, shape):
    """`shape`, or the same fillet or chamfer made so that its blends meet, when Open CASCADE left them apart (loose_corners.py):
    - on a curved outline it is built a hundred times larger and scaled back. In metres the engine takes the two sides of a 7 mm fillet on a
      spline for one point (both ends of the line across it became one corner, 5 mm off, and the volume was 1 % out);
    - on an outline of straight pieces it is made edge by edge (fillet_that_meets.py)."""
    from mtstudio.kernel.loose_corners import loose_corners
    loose = loose_corners(shape, s['size'])
    if not loose:
        return shape
    for factor in (100.0, 1000.0):        # an adjustable wrench rounded by 1 mm is sound at a hundred times, not at a thousand
        try:
            ok, grown = _try_edge_treatment_scaled(s['kind'], base, edges, s['size'], factor=factor)
        except Exception:      # Open CASCADE's own refusal: the shape at hand stays, and is told about
            continue
        if not ok:
            continue
        left = loose_corners(grown, s['size'])
        if not left:
            return grown
        if left[0][3] < loose[0][3]:      # the splines meet now and a shallow corner beside them does not: the better of the two
            shape = grown
        break
    from mtstudio.kernel.fillet_that_meets import meeting_blend
    made = meeting_blend(base, edges, s['size'], s['kind'])
    if made is None:
        return shape
    from mtstudio.kernel import history_naming
    history_naming.record(s['kind'], made[0], [('A', base)], made[1], generated=True)
    return made[1]


def _mm_text(metres):
    """A length for an error message, in millimetres as the panels show it (the kernel works in metres)."""
    shown = f'{float(metres) * 1000:.4f}'.rstrip('0').rstrip('.')
    return (shown if shown not in ('', '-0') else '0') + ' mm'


def _make_legacy(s):
    """Rebuild solids from the original sphere/cylinder/extrusion primitives."""
    if s['op'] == 'sphere':
        from mtstudio.kernel.geometry_curves_solids import sphere_shape
        return sphere_shape({'coordinates': list(s['center'])}, s['radius'])
    if s['op'] == 'cylinder':
        from mtstudio.kernel.geometry_curves_solids import cylinder_shape
        axis = {'startPoint': {'coordinates': list(s['start'])}, 'endPoint': {'coordinates': list(s['end'])}}
        return cylinder_shape(axis, s['radius'])
    from mtstudio.kernel.geometry_extrusion import extrusion_shape
    distance = math.sqrt(sum(x * x for x in s['vector']))
    return extrusion_shape({'points': [{'coordinates': list(p)} for p in s['coordinates']]},
                           {'origin': list(s['coordinates'][0]), 'normal': list(s['vector'])}, distance)


def _make_transform(s):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.TopLoc import TopLoc_Location
    base, trsf = build_shape(s['base']), _trsf_of(s)
    if abs(trsf.ScaleFactor() - 1.0) < 1e-12 and not trsf.IsNegative():
        # A rigid move (turn and shift) keeps the geometry as it is and only changes where it sits: O(1) and the surfaces are shared with the original,
        # where Transform(copy=True) copies every curve and surface. Meshing and measuring read the location, so nothing downstream sees a difference.
        return _bodies(base.Moved(TopLoc_Location(trsf)), 'Transform')
    mover = BRepBuilderAPI_Transform(base, trsf, True)
    return _bodies(mover.Shape(), 'Transform')


def _trsf_of(s):
    """The Open CASCADE transformation a transform spec describes."""
    from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Quaternion, gp_Trsf, gp_Vec
    trsf = gp_Trsf()
    if s['kind'] == 'mate':  # frame on the part -> frame on its parent: axis onto axis, origin onto origin
        sx, sy, sz = s['from_origin']
        tx, ty, tz = s['to_origin']
        ux, uy, uz = s['to_axis']
        shift, align, spin, land = gp_Trsf(), gp_Trsf(), gp_Trsf(), gp_Trsf()
        shift.SetTranslation(gp_Vec(-sx, -sy, -sz))
        align.SetRotation(gp_Quaternion(gp_Vec(*s['from_axis']), gp_Vec(ux, uy, uz)))
        spin.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(ux, uy, uz)), s['angle'])
        d = s['offset']
        land.SetTranslation(gp_Vec(tx + d * ux, ty + d * uy, tz + d * uz))
        trsf = land.Multiplied(spin.Multiplied(align.Multiplied(shift)))
    elif s['kind'] == 'frame':   # a rigid 3 x 4 matrix (rotation and shift), as the sheet-metal flat pattern lays a flange flat
        trsf.SetValues(*[value for row in s['matrix'] for value in row])
    elif s['kind'] == 'translate':
        trsf.SetTranslation(gp_Vec(*s['vector']))
    elif s['kind'] == 'rotate':
        start, end = s['axis_start'], s['axis_end']
        trsf.SetRotation(gp_Ax1(gp_Pnt(*start), gp_Dir(*(b - a for a, b in zip(start, end)))), s['angle'])
    elif s['kind'] == 'place':  # turn about the vertical axis through the origin, then move
        turn, move = gp_Trsf(), gp_Trsf()
        turn.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), s['angle'])
        move.SetTranslation(gp_Vec(*s['vector']))
        trsf = move.Multiplied(turn)
    else:
        trsf.SetMirror(_axis2(s['point'], s['normal']))
    return trsf



def _make_shell(s):
    """Hollow a solid inward to a wall thickness, leaving the faces named by `open` (top, bottom, both) open."""
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeThickSolid
    from mtstudio.kernel.geometry_feature_options import _horizontal_faces, _inside_wall, is_free_form
    from mtstudio.kernel.geometry_wall import smaller
    base = build_shape(s['solid'])
    opened = _horizontal_faces(base, s['open'])
    if not opened:
        raise ValueError(f"Shell found no horizontal {s['open']} face to open on this solid: pick the faces to remove (at)")
    if is_free_form(base):      # checked against its skin: Open CASCADE handed a SubD body back whole and called it shelled
        return _single_solid(_inside_wall(base, opened, s['thickness'], ()), 'Shell')
    removed = list_of_shape()
    for face in opened:
        removed.Append(face)
    maker = BRepOffsetAPI_MakeThickSolid()
    maker.MakeThickSolidByJoin(base, removed, -s['thickness'], 1e-4)
    maker.Build()
    if not maker.IsDone():
        raise ValueError('Shell failed: the wall thickness is too large for this solid')
    if not smaller(maker.Shape(), base):
        return _single_solid(_inside_wall(base, opened, s['thickness'], ()), 'Shell')
    from mtstudio.kernel import history_naming
    history_naming.record('shell', maker, [('A', base)], maker.Shape(), offsets=True)   # Round 3 PF-036
    return _single_solid(maker.Shape(), 'Shell')


def _make_flange(s):
    """Bent sheet-metal part: a base leg and an upright leg joined by a true cylindrical bend, extruded along +Y.
    Lengths are outside dimensions of the legs."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.GC import GC_MakeArcOfCircle
    from OCP.gp import gp_Pnt, gp_Vec
    t, r, a, h, w = s['thickness'], s['radius'], s['base'], s['height'], s['width']
    x0, y0, z0 = s['origin']
    ro = r + t

    def P(x, z):
        return gp_Pnt(x0 + x, y0, z0 + z)

    def seg(p, q):
        return BRepBuilderAPI_MakeEdge(p, q).Edge()

    def arc(p, mid, q):
        return BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(p, mid, q).Value()).Edge()
    c = math.sqrt(0.5)
    cx, cz = a - ro, ro  # bend centre; the outside corner is the arc of radius ro, the inside arc has radius r
    wire = BRepBuilderAPI_MakeWire()
    for edge in (seg(P(0, 0), P(cx, 0)),
                 arc(P(cx, 0), P(cx + ro * c, cz - ro * c), P(a, cz)),
                 seg(P(a, cz), P(a, h)),
                 seg(P(a, h), P(a - t, h)),
                 seg(P(a - t, h), P(a - t, cz)),
                 arc(P(a - t, cz), P(cx + r * c, cz - r * c), P(cx, t)),
                 seg(P(cx, t), P(0, t)),
                 seg(P(0, t), P(0, 0))):
        wire.Add(edge)
    face = BRepBuilderAPI_MakeFace(wire.Wire()).Face()
    return BRepPrimAPI_MakePrism(face, gp_Vec(0, w, 0)).Shape()


def _make_beam(s):
    """Rectangular (optionally hollow) beam of a fixed section along a line, for frames and weldments.
    The section's height side points along world Z, or along X when the beam itself is vertical."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.gp import gp_Dir, gp_Pln, gp_Pnt, gp_Vec
    start, end = s['start'], s['end']
    d = tuple(b - a for a, b in zip(start, end))
    axis = gp_Dir(*d)
    up = gp_Dir(1, 0, 0) if abs(axis.Z()) > 0.999 else gp_Dir(0, 0, 1)
    side = up.Crossed(axis)  # section width direction
    height_dir = axis.Crossed(side)  # section height direction, in the plane of `up` and the axis
    plane = gp_Pln(gp_Pnt(*start), axis)

    def rect(wide, high):
        poly = BRepBuilderAPI_MakePolygon()
        for u, v in ((-wide / 2, -high / 2), (wide / 2, -high / 2), (wide / 2, high / 2), (-wide / 2, high / 2)):
            poly.Add(gp_Pnt(start[0] + u * side.X() + v * height_dir.X(), start[1] + u * side.Y() + v * height_dir.Y(),
                            start[2] + u * side.Z() + v * height_dir.Z()))
        poly.Close()
        return poly.Wire()
    maker = BRepBuilderAPI_MakeFace(plane, rect(s['width'], s['height']))
    if s['wall'] > 0:
        from OCP.TopoDS import TopoDS
        maker.Add(occ_wire(rect(s['width'] - 2 * s['wall'], s['height'] - 2 * s['wall']).Reversed()))
    return BRepPrimAPI_MakePrism(maker.Face(), gp_Vec(*d)).Shape()


def step_file(relative):
    """Resolve a library-relative STEP path; absolute paths and paths that climb out of the library are refused."""
    from pathlib import Path
    text = str(relative).strip().replace('\\', '/')
    if not text or text.startswith('/') or ':' in text or '..' in Path(text).parts:
        raise ValueError('STEP path must be relative to the model library, for example "User Library/Parts/bracket.step"')
    path = (STEP_ROOT / text).resolve()
    if STEP_ROOT.resolve() not in path.parents:
        raise ValueError('STEP path must stay inside the model library')
    if path.suffix.lower() not in ('.step', '.stp'):
        raise ValueError('Only .step and .stp files can be imported')
    if not path.is_file():
        raise ValueError(f'STEP file not found in the model library: {text}')
    return path


def _sound_solids(shape):
    """The solids of a shape that pass the validity check: each one that fails is repaired on its own, and one that cannot be repaired is left out
    (a whole file of hundreds of small bodies should not be refused for the few that are bad)."""
    from OCP.BRep import BRep_Builder
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS_Compound
    from mtstudio.kernel.geometry_heal import heal_shape
    builder, compound = BRep_Builder(), TopoDS_Compound()
    builder.MakeCompound(compound)
    explorer = TopExp_Explorer(shape, TopAbs_SOLID)
    while explorer.More():
        solid = explorer.Current()
        if not BRepCheck_Analyzer(solid).IsValid():
            try:
                solid = heal_shape(solid)[0]
            except Exception:
                solid = None
        if solid is not None and not solid.IsNull() and BRepCheck_Analyzer(solid).IsValid():
            builder.Add(compound, solid)
        explorer.Next()
    return compound


_COPIES_CACHE = {}
_COPIES_KEPT = 8                     # files kept: each holds every solid of a STEP file (speed audit SPD-031: it was never emptied)
_COPIES_LOCK = __import__('threading').Lock()


def _step_copy_prototypes(s):
    """The distinct solids of a copies file, in metres and repaired, read once per file (a class per fastener type asks for the file again and again).
    One thread reads a file at a time, so two builds asking at once do not both read it."""
    key = (s['path'], s.get('sha'))
    with _COPIES_LOCK:
        if key in _COPIES_CACHE:
            _COPIES_CACHE[key] = _COPIES_CACHE.pop(key)      # most recently used last
            return _COPIES_CACHE[key]
        found = _read_step_copy_prototypes(s)
        _COPIES_CACHE[key] = found
        while len(_COPIES_CACHE) > _COPIES_KEPT:
            _COPIES_CACHE.pop(next(iter(_COPIES_CACHE)))
        return found


def _read_step_copy_prototypes(s):
    import json
    from OCP.BRep import BRep_Builder
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.gp import gp_Pnt, gp_Trsf
    from OCP.IFSelect import IFSelect_RetDone
    from OCP.STEPControl import STEPControl_Reader
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopLoc import TopLoc_Location
    from OCP.TopoDS import TopoDS_Compound
    index = json.loads(step_file(s['path']).with_suffix('.json').read_text(encoding='utf-8'))
    reader = STEPControl_Reader()
    if reader.ReadFile(str(step_file(s['path']))) != IFSelect_RetDone:
        raise ValueError('The STEP file could not be read')
    reader.TransferRoots()
    shrink = gp_Trsf()
    shrink.SetScale(gp_Pnt(0, 0, 0), 0.001)
    prototypes, volumes = [], []
    explorer = TopExp_Explorer(reader.OneShape(), TopAbs_SOLID)
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    while explorer.More():
        props = GProp_GProps()
        from mtstudio.kernel.occ_compat import volume_properties
        volume_properties(explorer.Current(), props)
        if abs(props.Mass()) > 1.0:      # a STEP reader leaves empty solids between the real ones
            prototypes.append(moved_shape(explorer.Current(), shrink))
            volumes.append(abs(props.Mass()))
        explorer.Next()
    if len(prototypes) != len(index['types']) or any(abs(v - row['volume_mm3']) > 0.01 * row['volume_mm3'] for v, row in zip(volumes, index['types'])):
        raise ValueError(f"The STEP file holds {len(prototypes)} solids that do not match the {len(index['types'])} its index lists")
    from OCP.BRepCheck import BRepCheck_Analyzer
    from mtstudio.kernel.geometry_heal import heal_shape
    for number, shape in enumerate(prototypes):      # repair each distinct solid once; one that cannot be repaired is left out with its copies
        if not BRepCheck_Analyzer(shape).IsValid():
            fixed = None
            from mtstudio.kernel.kernel_options import HEAL_STEPS
            for tolerance in HEAL_STEPS:      # a loose repair only when a tight one is not enough
                try:
                    candidate = heal_shape(shape, tolerance)[0]
                except Exception:
                    continue
                if BRepCheck_Analyzer(candidate).IsValid():
                    fixed = candidate
                    break
            prototypes[number] = fixed
    return index, prototypes


def _make_step_copies(s):
    """Many placed copies of a few shared solids: the STEP file holds each distinct solid once, the index file says which solid each copy is and
    where it goes (a 3x4 matrix, in mm). The copies share their geometry, so they are read, repaired and meshed once per distinct solid.
    With `type` set, just that distinct solid, where the file keeps it."""
    from OCP.BRep import BRep_Builder
    from OCP.gp import gp_Trsf
    from OCP.TopLoc import TopLoc_Location
    from OCP.TopoDS import TopoDS_Compound
    index, prototypes = _step_copy_prototypes(s)
    if s.get('type') is not None:
        if s['type'] >= len(prototypes) or prototypes[s['type']] is None:
            raise ValueError('That solid of the STEP file does not exist or could not be repaired')
        return _bodies(prototypes[s['type']], 'STEP import')
    builder, compound = BRep_Builder(), TopoDS_Compound()
    builder.MakeCompound(compound)
    for row in index['instances']:
        if prototypes[row['type']] is None:
            continue
        m = row['matrix']
        place = gp_Trsf()
        place.SetValues(m[0][0], m[0][1], m[0][2], m[0][3] * 0.001, m[1][0], m[1][1], m[1][2], m[1][3] * 0.001, m[2][0], m[2][1], m[2][2], m[2][3] * 0.001)
        builder.Add(compound, prototypes[row['type']].Moved(TopLoc_Location(place)))
    return compound


def _drop_empty_shells(shape):
    """The shape with every solid rebuilt from its shells that have area. Some exporters (SolidWorks, McMaster-Carr parts) put empty shells of
    zero area into a solid; in mm they pass the checks, but scaled to metres their tiny edges fall under Open CASCADE's precision and the solid
    no longer checks valid. Shapes without empty shells come back unchanged."""
    from OCP.BRep import BRep_Builder
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from OCP.TopAbs import TopAbs_SHELL, TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS_Compound, TopoDS_Solid
    builder, solids, changed = BRep_Builder(), [], False
    explorer = TopExp_Explorer(shape, TopAbs_SOLID)
    while explorer.More():
        solid, kept, dropped = explorer.Current(), [], 0
        shells = TopExp_Explorer(solid, TopAbs_SHELL)
        while shells.More():
            area = GProp_GProps()
            BRepGProp.SurfaceProperties_s(shells.Current(), area)
            if area.Mass() > 1e-6 * 1e-6 * 1e6:   # more than 1e-6 mm2 (the file is still in its own units here, mm for most programs)
                kept.append(shells.Current())
            else:
                dropped += 1
            shells.Next()
        if dropped and kept:
            rebuilt = TopoDS_Solid()
            builder.MakeSolid(rebuilt)
            for shell in kept:
                builder.Add(rebuilt, shell)
            solids.append(rebuilt)
            changed = True
        else:
            solids.append(solid)
        explorer.Next()
    if not changed:
        return shape
    if len(solids) == 1:
        return solids[0]
    compound = TopoDS_Compound()
    builder.MakeCompound(compound)
    for solid in solids:
        builder.Add(compound, solid)
    return compound


def _make_step(s):
    from OCP.IFSelect import IFSelect_RetDone
    from OCP.STEPControl import STEPControl_Reader
    reader = STEPControl_Reader()
    if s.get('unit') == 'file':   # the file says its own unit (mm, inch, metre ...): Open CASCADE converts it to metres on the way in
        from mtstudio.kernel.geometry_export import step_units
        with step_units():
            if reader.ReadFile(str(step_file(s['path']))) != IFSelect_RetDone:
                raise ValueError('The STEP file could not be read')
            reader.TransferRoots()
    else:
        if reader.ReadFile(str(step_file(s['path']))) != IFSelect_RetDone:
            raise ValueError('The STEP file could not be read')
        reader.TransferRoots()
    shape = _drop_empty_shells(reader.OneShape())
    from mtstudio.kernel.geometry_heal import heal_shape, is_valid
    if not is_valid(shape):       # a file from another program often has gaps or loose tolerances: repair it on the way in, as most CAD programs do
        shape = heal_shape(shape)[0]
    if s.get('unit') == 'mm':     # the numbers in the file are millimetres: the model is in metres
        from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
        from OCP.gp import gp_Pnt, gp_Trsf
        move = gp_Trsf()
        move.SetScale(gp_Pnt(0, 0, 0), 0.001)
        shape = moved_shape(shape, move)
        if not is_valid(shape):
            shape = heal_shape(shape)[0]
    if s.get('bodies') == 'all':   # a file of many solids (the fasteners of an assembly): kept together as one multi-body part
        return _bodies(_sound_solids(shape), 'STEP import')
    return _single_solid(shape, 'STEP import')


_BUILDERS = {'step_copies': _make_step_copies, 'transform': _make_transform, 'box': _make_box, 'cone': _make_cone, 'torus': _make_torus, 'revolve': _make_revolve, 'sketch_extrude': _make_sketch_extrude,
             'pipe': _make_pipe, 'sweep': _make_sweep, 'coil': _make_coil, 'trim': _make_trim, 'rib': _make_rib, 'deleteFaces': _make_delete_faces, 'pressPull': _make_press_pull, 'draft': _make_draft, 'boolean': _make_boolean, 'mirror_feature': lambda s: _make_mirror_feature(s), 'edges': _make_edge_treatment,
             'shell': _make_shell, 'upto': lambda s: __import__('mtstudio.kernel.geometry_upto', fromlist=['x']).make_up_to_face(s), 'upto_next': lambda s: __import__('mtstudio.kernel.geometry_upto', fromlist=['x']).make_up_to_next(s), 'repair': lambda s: __import__('mtstudio.kernel.geometry_heal', fromlist=['x']).make_repair(s), 'scale': lambda s: __import__('mtstudio.kernel.geometry_scale_offset', fromlist=['x']).make_scale(s), 'offset': lambda s: __import__('mtstudio.kernel.geometry_scale_offset', fromlist=['x']).make_offset(s), 'thicken': lambda s: __import__('mtstudio.kernel.geometry_thicken', fromlist=['x']).make_thicken(s), 'flange': _make_flange, 'sheet_bend': lambda s: _make_sheet_bend(s), 'sheet_strip': lambda s: _make_sheet_strip(s), 'member': lambda s: _make_member(s), 'end_cap': lambda s: _frame_builder('_make_end_cap', s), 'gusset': lambda s: _frame_builder('_make_gusset', s), 'weld': lambda s: _frame_builder('_make_weld', s), 'contact_weld': lambda s: __import__('mtstudio.kernel.geometry_contact_weld', fromlist=['x']).make_contact_weld(s), 'tapped_series': lambda s: __import__('mtstudio.kernel.geometry_thread', fromlist=['x'])._make_tapped_series(s), 'hole_series': lambda s: __import__('mtstudio.kernel.geometry_hardware', fromlist=['x'])._make_hole_series(s), 'slot_prism': lambda s: __import__('mtstudio.kernel.geometry_hardware', fromlist=['x'])._make_slot_prism(s), 'hole_wizard': lambda s: __import__('mtstudio.kernel.geometry_hardware', fromlist=['x'])._make_hole(s), 'fastener': lambda s: __import__('mtstudio.kernel.geometry_hardware', fromlist=['x'])._make_fastener(s), 'base_plate': lambda s: _frame_builder('_make_base_plate', s), 'bent_tube': lambda s: __import__('mtstudio.kernel.geometry_tube', fromlist=['x'])._make_bent_tube(s), 'threaded_rod': lambda s: __import__('mtstudio.kernel.geometry_thread', fromlist=['x'])._make_threaded_rod(s), 'tapped_hole': lambda s: __import__('mtstudio.kernel.geometry_thread', fromlist=['x'])._make_tapped_hole(s), 'pipe_piece': lambda s: __import__('mtstudio.kernel.geometry_pipefit', fromlist=['x']).make_piece(s), 'pipe_tee': lambda s: __import__('mtstudio.kernel.geometry_pipefit', fromlist=['x']).make_tee(s), 'pipe_olet': lambda s: __import__('mtstudio.kernel.geometry_pipefit', fromlist=['x']).make_olet(s), 'spline_cable': lambda s: __import__('mtstudio.kernel.geometry_splines', fromlist=['x']).make_spline_cable(s), 'pipe_flange': lambda s: __import__('mtstudio.kernel.geometry_splines', fromlist=['x']).make_flange(s), 'pipe_cap': lambda s: __import__('mtstudio.kernel.geometry_splines', fromlist=['x']).make_cap(s), 'pipe_reducer': lambda s: __import__('mtstudio.kernel.geometry_splines', fromlist=['x']).make_reducer(s), 'beam': _make_beam, 'step': _make_step, 'loft': _make_loft, 'loft_outlines': _make_loft_outlines, 'loft_edges': _make_loft_edges,
             'drafted_extrude': lambda s: __import__('mtstudio.kernel.geometry_extrude_options', fromlist=['x'])._make_drafted_extrude(s), 'thin_extrude': lambda s: __import__('mtstudio.kernel.geometry_extrude_options', fromlist=['x'])._make_thin_extrude(s)}


def build_shape(spec):
    """The exact Open CASCADE shape of a build spec. Booleans, fillets and exports rebuild their operands from specs, so the same spec
    is asked for again and again within one model; shapes are never changed after they are made, so they are shared."""
    backend()
    key = _canonical(spec)
    shape = _shape_cached(key)
    from mtstudio.kernel.face_provenance import note_shape
    note_shape(shape, key)     # which spec made it: a pick on one of its faces can then say which MT step made that face (pick_memory)
    return shape


# Solids built and meshed in the server's own process even while workers are on (native_workers): a primitive takes 0.6 ms (a cylinder) to 2 ms (a
# sphere) to mesh and cannot hang the process, but its round trip to a worker is about 3 ms: a Bicycle edit asks for fifteen of them.
IN_PROCESS_OPS = frozenset({'box', 'cylinder', 'sphere', 'cone', 'torus'})
SHAPE_PERSIST_SECONDS = 0.05    # an exact shape that took less than this to build is rebuilt after a restart: reading one back costs about 10 ms
CHEAP_OPS = frozenset({'box', 'cone', 'torus', 'sphere', 'cylinder', 'transform'})


def _shape_to_bytes(shape):
    """The exact shape in OCC's binary format, without its triangulation: every reader meshes a shape itself (the preview mesh cleans it
    first, see _solid_cached; exports and analyses triangulate at their own detail), and a shape shared with meshed operands carried
    their triangles, three times the size of the B-rep. Written to memory, not a temporary file."""
    import io
    from OCP.BinTools import BinTools, BinTools_FormatVersion_CURRENT
    stream = io.BytesIO()
    BinTools.Write_s(shape, stream, False, False, BinTools_FormatVersion_CURRENT)
    return stream.getvalue()


def _shape_from_bytes(data):
    import io
    from OCP.BinTools import BinTools
    from OCP.TopoDS import TopoDS_Shape
    shape = TopoDS_Shape()
    BinTools.Read_s(shape, io.BytesIO(data))
    return None if shape.IsNull() else shape


def _heavy_shape(key):
    """Is the solid of this build spec a heavy one: many faces where its facts are known, else a long spec."""
    from mtstudio.kernel.native_workers import HEAVY_FACES, HEAVY_SPEC
    facts = _solid_store().get(f'facts|{key}')
    return facts.get('face_count', 0) >= HEAVY_FACES if facts else len(key) >= HEAVY_SPEC


@lru_cache(maxsize=4096)
def _shape_cached(key):
    spec = json.loads(key)
    # Exact shapes that were slow to build are kept on disk (OCC's binary format), so after a restart the first edit of a model does not rebuild every
    # operand from scratch. Cheap ones are not: reading a shape back costs more than building a box.
    persist = spec.get('op') not in CHEAP_OPS
    if persist:
        try:
            stored = _solid_store().get(f'shape|{key}')
            shape = _shape_from_bytes(stored) if stored else None
            if shape is not None:
                return shape
        except Exception:     # a file that cannot be read back is only a cache miss
            pass
        from mtstudio.kernel import native_workers
        if native_workers.serving() and _heavy_shape(key):      # built here it would hold the whole server (native_workers)
            return _shape_from_bytes(native_workers.run('shape', 'Building ' + str(spec.get('op')), key))
    started = time.perf_counter()
    shape = _build_shape(spec)
    if persist and time.perf_counter() - started >= SHAPE_PERSIST_SECONDS:
        try:
            from mtstudio.kernel.geometry_mesh import is_valid
            if is_valid(shape):      # a shape that does not check is never kept: the check that refused it the first time would not be made when it is read back
                _solid_store().put_later(f'shape|{key}', _shape_to_bytes(shape))
        except Exception:
            pass
    return shape


def _build_shape(spec):
    from mtstudio.kernel import pick_memory
    builder, names = _BUILDERS.get(spec['op'], _make_legacy), pick_memory.NAMES.set(list(spec.get('pick_names') or []))
    try:
        shape = builder(spec)
    except ValueError:
        raise
    except Exception as exc:  # Open CASCADE raises Standard_Failure subclasses with terse messages
        raise ValueError(f"Open CASCADE rejected the {spec['op']} operation: {exc}") from exc
    finally:
        pick_memory.NAMES.reset(names)
    if shape.IsNull():
        raise ValueError(f"Native {spec['op']} construction failed")
    return shape


def spec_of(solid):
    """Build spec of any native solid, including the pre-kernel primitives."""
    if not isinstance(solid, dict):
        raise ValueError('Operand is not a solid')
    if 'build' in solid:
        return solid['build']
    representation = solid.get('representation')
    if representation == 'sphere':
        return {'op': 'sphere', 'center': solid['center'], 'radius': solid['radius']}
    if representation == 'flat-capped cylinder':
        return {'op': 'cylinder', 'start': solid['axis_start'], 'end': solid['axis_end'], 'radius': solid['radius']}
    raise ValueError('Solid has no reconstructible native definition (re-evaluate it from its MT source)')


# ---------------------------------------------------------------- meshing and cache
def _canonical(spec):
    return json.dumps(spec, sort_keys=True, separators=(',', ':'))


_CANONICAL_BUILDS = {}       # id(a solid's build spec) -> (that spec, its _canonical text); the spec is held so its id is not reused
CANONICAL_BUILDS = 8192      # a large model shows about a thousand solids


def canonical_build(spec):
    """_canonical of a solid's own build spec, written once per spec object. A solid's spec is never changed once made and its copies
    share it (kernel.solid_copy), so the same spec comes back edit after edit: writing it out again for every shown solid (and for the
    reply's mesh counts) cost more than looking the mesh up. Only for a spec held as a solid's 'build', never one being put together."""
    kept = _CANONICAL_BUILDS.get(id(spec))
    if kept is not None and kept[0] is spec:
        return kept[1]
    text = _canonical(spec)
    if len(_CANONICAL_BUILDS) >= CANONICAL_BUILDS:
        for stale in list(_CANONICAL_BUILDS)[:CANONICAL_BUILDS // 4]:
            _CANONICAL_BUILDS.pop(stale, None)
    _CANONICAL_BUILDS[id(spec)] = (spec, text)
    return text


def _solid_store():
    """The built solids kept on disk (see mtstudio/disk_cache.py), filed under the version of the kernel code that made them."""
    from mtstudio.kernel.solid_store import store
    return store()


def _moved_solid(spec, quality):
    """A solid moved rigidly (mate, translate, rotate, place, frame) is its base solid's mesh moved: the same triangles, the vertices put through
    the transformation. Meshing the moved shape again from scratch gave the same picture (a moved part is as valid, as big and as heavy as
    before) and was a quarter of the time of changing one bicycle parameter, since every part mated to a frame that moved is a new solid. The
    bounds are those of the moved mesh, a hair inside the exact ones for a part turned off the axes (by less than the mesh deflection).
    None when the base is not a plain mesh, or the move is not rigid: the shape is then built and meshed as before."""
    try:
        import numpy
        base_key = _canonical(spec['base'])
        base = _solid_cached(base_key, quality)
        if 'vertices' not in base or 'triangles' not in base:
            return None
        trsf = _trsf_of(spec)
        if abs(trsf.ScaleFactor() - 1.0) > 1e-12 or trsf.IsNegative():
            return None
        matrix = numpy.array([[trsf.Value(row, column) for column in (1, 2, 3)] for row in (1, 2, 3)])
        shift = numpy.array([trsf.Value(row, 4) for row in (1, 2, 3)])
        vertices = _vertex_array(base['vertices']) @ matrix.T + shift
        low, high = vertices.min(axis=0), vertices.max(axis=0)
        moved = {key: value for key, value in base.items() if key not in ('vertices', 'bounds', 'build', 'representation', PLACEMENT)}
        moved.update(vertices=vertices.tolist(), bounds=[*low.tolist(), *high.tolist()], representation='transform', build=spec)
        placement = _placement_of(base, base_key, quality, matrix, shift)
        if placement is not None:
            moved[PLACEMENT] = placement
        return moved
    except BuildCancelled:
        raise
    except (ImportError, KeyError, ValueError, TypeError):
        return None


# ---- instances: a moved solid also says which distinct mesh it is a copy of and where it is placed, so the viewer can be sent each distinct
# mesh once and a matrix per copy (studio_transport.place_instances; the 110 links of a chain are two meshes). The solid's own `vertices` stay
# as they are (world coordinates): every reader on the server is unchanged. `placement` = {'mesh': name of the unmoved mesh, 'm': the 12
# numbers of the rows of the 3 x 4 matrix taking that mesh's vertices to these}. A move of a moved solid points at the first unmoved one.
PLACEMENT = 'placement'
_LOCAL_MESHES = {}    # mesh name -> the unmoved mesh's vertex list (held: it is the very list the base solid shares)
LOCAL_MESHES_KEPT = 4096


def _placement_of(base, base_key, quality, matrix, shift):
    import hashlib
    import numpy
    held = base.get(PLACEMENT)
    if held is not None:
        local = _LOCAL_MESHES.get(held.get('mesh'))
        if local is None:
            return None
        m = numpy.array(held['m'], dtype=float).reshape(3, 4)
        rotation, offset = matrix @ m[:, :3], matrix @ m[:, 3] + shift
        name = held['mesh']
    else:
        name = hashlib.blake2b(f'{quality}|{base_key}'.encode(), digest_size=10).hexdigest()
        if name not in _LOCAL_MESHES:
            if len(_LOCAL_MESHES) >= LOCAL_MESHES_KEPT:
                _LOCAL_MESHES.pop(next(iter(_LOCAL_MESHES)))
            _LOCAL_MESHES[name] = base['vertices']
        rotation, offset = matrix, shift
    return {'mesh': name, 'm': numpy.hstack([rotation, offset.reshape(3, 1)]).reshape(-1).tolist()}


def local_mesh(name):
    """The vertex list of the unmoved mesh a placement names, or None when this process does not hold it."""
    return _LOCAL_MESHES.get(name)


_ARRAYS = {}          # id of a base mesh's vertex list -> (the list, its numpy array): see _vertex_array
ARRAYS_KEPT = 2048


def _vertex_array(vertices):
    """A mesh's vertex list as a numpy array, made once per list. A base mesh's lists are never written into (they are shared by every
    copy of the solid: solid_copy), and a bicycle edit moves 360 parts whose bases are the same few hundred meshes: turning each list into
    an array again was most of _moved_solid. The list is held with its array, so its id is not reused while the entry lives."""
    import numpy
    kept = _ARRAYS.get(id(vertices))
    if kept is not None and kept[0] is vertices:
        return kept[1]
    array = numpy.asarray(vertices, dtype=float)
    if len(_ARRAYS) >= ARRAYS_KEPT:
        for stale in list(_ARRAYS)[:ARRAYS_KEPT // 4]:
            _ARRAYS.pop(stale, None)
    _ARRAYS[id(vertices)] = (vertices, array)
    return array


from mtstudio.language.mt_cancel import BuildCancelled


@lru_cache(maxsize=4096)   # a large model (a bicycle) has about a thousand distinct solids: a smaller cache is flushed by one request
def _solid_cached(key, quality='normal'):
    # A solid is decided by its build spec and the mesh quality alone, so one made by an earlier run of the server (or by the warm-up
    # helper) is read back instead of built: the 383 meshes of a large model took about 10 s after every restart. A hit needs no
    # Open CASCADE work at all, not even for the operands of a boolean.
    # A moved solid is its base's mesh moved (_moved_solid), made here: no Open CASCADE work, a fraction of a millisecond. Reading it back
    # from disk cost as much as making it, writing it cost a pickle per moved part, and in the Studio (native_workers) each one was a round
    # trip to a worker process: a bicycle edit moves about 300 parts, 1.2 s of waiting. The same code makes it either way (the mesh of a
    # transform key is decided by the key), so it is the same mesh; a move that is not rigid, or a base without a plain mesh, goes on below.
    spec = None
    if '"op":"transform"' in key:
        spec = json.loads(key)
        if spec['op'] == 'transform':
            moved = _moved_solid(spec, quality)
            if moved is not None:
                return moved
    stored = _solid_store().get(f'{quality}|{key}')
    if stored is not None:
        return stored
    from mtstudio.kernel import native_workers
    if spec is None:
        spec = json.loads(key)
    if (native_workers.interactive() or native_workers.serving()) and spec['op'] not in IN_PROCESS_OPS:
        return native_workers.run('mesh', 'Preparing solid mesh', key, quality)
    made = _mesh_made(spec, key, quality)
    _solid_store().put_later(f'{quality}|{key}', made)   # written by a thread of the cache: the request does not wait for the disk (the solid is never changed afterwards)
    return made


def _failure_hint(spec):
    """What usually makes this operation's result unusable, for the message when it cannot be meshed or checked."""
    if spec['op'] == 'edges':
        return ' The size is probably too large for the shortest edge.'
    if str(spec['op']).startswith('sketch'):
        return (' The sketch outline probably crosses itself, runs back over one of its own edges, or has a part with no width: go round each'
                ' outline point by point; it must close without crossing (a step down needs its own corner points, in order).')
    if spec['op'] == 'boolean' and spec.get('kind') == 'difference':
        # APP_GAPS_FROM_BIKE_WORK_2026-11-29.md, gap 4: a saddle's inner body that crossed the base fillet gave only "no triangulation"
        return (' The tool probably grazes the surface of the solid it cuts (meets a curved face or a fillet almost tangentially, or breaks'
                ' through a wall where it should stay inside): size or move it so it stays clearly inside the solid or goes clearly through it.')
    return ''


def _face_count(shape):
    from mtstudio.kernel.geometry_surface_quality import faces
    return len(faces(shape))


def _mesh_made(spec, key, quality):
    """The mesh of a build spec made in this process, as _solid_cached makes it on a miss, without writing it to the store."""
    from mtstudio.kernel.geometry_mesh import solid_mesh
    shape = build_shape(spec)
    # shapes are shared (see build_shape): start from no triangulation, as a freshly built shape has, so a mesh never depends on what was meshed before
    from OCP.BRepTools import BRepTools
    BRepTools.Clean_s(shape)
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    xmin, ymin, zmin, xmax, ymax, zmax = bbox_limits(box)
    diagonal = math.dist((xmin, ymin, zmin), (xmax, ymax, zmax))
    try:
        scale, angular, interior = QUALITY_FACTORS.get(quality, QUALITY_FACTORS['normal'])
        if quality != 'coarse' and diagonal >= SMALL_BODY and _face_count(shape) <= SIMPLE_FACES:
            angular *= SIMPLE_ANGLE
        # size-aware: a body smaller than SMALL_BODY (a weld bead, a boss, a link) is drawn at a few pixels whenever the assembly around it is in
        # view, so its faces are not refined inside their edges (kernel_options.triangulate surface_check); larger parts are meshed as before
        result = solid_mesh(shape, deflection=max(1e-5, diagonal * 0.002 * scale), angular=angular, interior=interior, surface_check=diagonal >= SMALL_BODY)
    except ValueError as exc:
        label = {'edges': spec.get('kind', 'edge treatment'), 'boolean': 'boolean ' + str(spec.get('kind'))}.get(spec['op'], spec['op'])
        hint = _failure_hint(spec)
        raise ValueError(f'The {label} did not produce a valid solid ({exc}).{hint}') from exc
    return {**result, 'representation': spec['op'] if spec['op'] != 'boolean' else 'boolean ' + spec['kind'],
            'build': spec, **_loose_fact(spec, shape)}


def _loose_fact(spec, shape):
    """{'loose_corners': ...} of a fillet or chamfer whose blends do not meet at a corner of the outline (loose_corners.py); {} otherwise."""
    if spec['op'] == 'p37_topology':      # what a topology shape left out or added is said beside it
        from mtstudio.kernel.ops.topology import note_of
        note = note_of(spec)
        return {'topology_note': note} if note else {}
    if spec['op'] != 'edges':
        return {}
    from mtstudio.kernel.loose_corners import loose_corners
    corners = loose_corners(shape, spec['size'])
    return {'loose_corners': corners} if corners else {}


def _mesh_quiet(key, quality='normal'):
    """_solid_cached for a mesh made ahead of need (_prefetch_mesh), run by a worker: the same mesh, but not written to the store. A solid in the
    store is what _solid_facts reads back whole (with its mesh, so a call trace names its triangle counts): the store must say what it would say
    if the mesh were made when asked for, whatever the timing, so realize_mesh files it at that moment."""
    stored = _solid_store().get(f'{quality}|{key}')
    if stored is not None:
        return stored
    return _mesh_made(json.loads(key), key, quality)


from mtstudio.kernel.solid_copy import DEFER_MESH, DEFERRED_MESH
EAGER_OPS = frozenset({'transform'})  # a moved solid is its base's mesh moved, and its bounds are those of that mesh: made at once, as before


@lru_cache(maxsize=4096)
def _solid_facts(key, quality='normal'):
    """A solid as _solid_cached makes it, without the mesh arrays (geometry_mesh.solid_facts) and marked DEFERRED_MESH. A solid made by an
    earlier run is read back whole, as before; the facts of one that was never shown are kept on disk too, so a restart needs no Open
    CASCADE work for it either."""
    store = _solid_store()
    whole = store.get(f'{quality}|{key}')
    if whole is not None:
        return whole
    facts = store.get(f'facts|{key}')
    if facts is None:
        from mtstudio.kernel import native_workers
        from mtstudio.kernel.geometry_mesh import solid_facts
        spec = json.loads(key)
        if (native_workers.interactive() or native_workers.serving()) and spec['op'] not in IN_PROCESS_OPS:
            return native_workers.run('facts', 'Building ' + spec['op'], key, quality)
        shape = build_shape(spec)          # outside the try, as in _solid_cached: a failed build says so in its own words
        try:
            facts = solid_facts(shape)
        except ValueError as exc:
            label = {'edges': spec.get('kind', 'edge treatment'), 'boolean': 'boolean ' + str(spec.get('kind'))}.get(spec['op'], spec['op'])
            hint = _failure_hint(spec)
            raise ValueError(f'The {label} did not produce a valid solid ({exc}).{hint}') from exc
        facts = {**facts, 'representation': spec['op'] if spec['op'] != 'boolean' else 'boolean ' + spec['kind'], 'build': spec, **_loose_fact(spec, shape)}
        store.put_later(f'facts|{key}', facts)
    return {**facts, DEFERRED_MESH: quality}


def native_solid(spec):
    backend()
    from mtstudio.kernel import pick_memory
    key = _canonical(pick_memory.signed(spec))
    if DEFER_MESH.get() and spec.get('op') not in EAGER_OPS:      # while a model is evaluated: mesh only what is shown (realize_mesh)
        if spec.get('op') in PREFETCH_OPS:
            _prefetch_mesh(key, MESH_QUALITY.get())      # before the facts: the worker meshes while the other checks the solid
        return copy_solid(_solid_facts(key, MESH_QUALITY.get()))
    return copy_solid(_solid_cached(key, MESH_QUALITY.get()))   # the mesh arrays are shared with the cache; nothing writes to them


PREFETCH_OPS = frozenset({'pipe'})   # solids whose mesh takes long enough (a bicycle chain: 0.2 s of Open CASCADE) to be started before it is asked for
_PREFETCHED = {}                    # (key, quality) -> _Prefetch; taken by realize_mesh
PREFETCHED_KEPT = 64


class _Prefetch:
    __slots__ = ('done', 'made')

    def __init__(self):
        self.done, self.made = __import__('threading').Event(), None


def _prefetch_mesh(key, quality):
    """Start the mesh of a solid just built (a long one, PREFETCH_OPS) in an idle worker process while the model goes on being evaluated;
    realize_mesh then finds it made instead of waiting for it. The worker makes the mesh _solid_cached would make (_mesh_quiet), and only the
    moment changes: nothing is written to the store or the caches until realize_mesh asks for the solid, as when it is made then, so what
    the build reads back from them (a solid's whole mesh, from _solid_facts) does not depend on how fast the worker is. Nothing is started
    unless two workers are idle (native_workers.spare_ready), nor while some bodies have their own mesh detail (they may be meshed at another
    quality). A mesh that is never asked for (the solid was only an operand) is made for nothing in a process the build does not wait for."""
    from mtstudio.kernel import native_workers
    if not native_workers.interactive() or MESH_DETAIL.get() or not native_workers.spare_ready():
        return
    under_way = _PREFETCHED.get((key, quality))
    if under_way is not None and not under_way.done.is_set():
        return
    import contextvars
    import threading
    prefetch = _Prefetch()
    context = contextvars.copy_context()      # the build's cancel token, mesh quality and picks, as the build's own calls have them
    def work():
        try:
            prefetch.made = context.run(native_workers.run, 'mesh_quiet', 'Preparing solid mesh', key, quality)
        except BaseException:                 # a failure (or a cancel) is found again, in its own words, by the call that needs the mesh
            prefetch.made = None
        finally:
            prefetch.done.set()
    if len(_PREFETCHED) >= PREFETCHED_KEPT:
        _PREFETCHED.pop(next(iter(_PREFETCHED)), None)
    _PREFETCHED[(key, quality)] = prefetch
    threading.Thread(target=work, daemon=True, name='mesh-prefetch').start()


def realize_mesh(solid):
    """A solid with its preview mesh: a deferred one (DEFERRED_MESH) gets the mesh _solid_cached makes for its build spec, the same mesh it
    would have had if made at once (a mesh never depends on what was meshed before), with its own fields kept. Others are returned as they are."""
    if not isinstance(solid, dict) or DEFERRED_MESH not in solid:
        return solid
    text = canonical_build(solid['build'])
    prefetch = _PREFETCHED.pop((text, solid[DEFERRED_MESH]), None)
    if prefetch is not None:
        prefetch.done.wait()            # being made in a worker
        name = f'{solid[DEFERRED_MESH]}|{text}'
        if prefetch.made is not None and _solid_store().get(name) is None:
            _solid_store().put_later(name, prefetch.made)    # filed now, as _solid_cached files a mesh it makes: the call below reads it back
    whole = _solid_cached(text, solid[DEFERRED_MESH])
    return {**whole, **{key: value for key, value in solid.items() if key != DEFERRED_MESH}}


def shape_of(solid):
    """Exact Open CASCADE shape of an evaluated solid (for export)."""
    return build_shape(spec_of(solid))


# ---------------------------------------------------------------- operation front doors
def op_box(raw):
    """A box from a corner and three sizes. A negative size runs the box the other way from the corner (sizeZ = -100 mm hangs 100 mm below it), so the corner stays a corner."""
    corner = list(_point(raw['corner'], 'corner'))
    sizes = []
    for axis, key in enumerate(('sizeX', 'sizeY', 'sizeZ')):
        size = _num(raw[key], key)
        if abs(size) <= TOLERANCE:
            raise ValueError(f'{key} must not be zero (a negative size runs the other way from the corner)')
        if size < 0:
            corner[axis] += size
        sizes.append(abs(size))
    return native_solid({'op': 'box', 'corner': tuple(corner), 'dx': sizes[0], 'dy': sizes[1], 'dz': sizes[2]})


def op_cone(raw):
    start, end = _line(raw['axis'])
    r1, r2 = _num(raw['radiusStart'], 'radiusStart', nonnegative=True), _num(raw['radiusEnd'], 'radiusEnd', nonnegative=True)
    if r1 <= TOLERANCE and r2 <= TOLERANCE:
        raise ValueError('Cone requires at least one positive radius')
    return native_solid({'op': 'cone', 'start': start, 'end': end, 'r1': r1, 'r2': r2})


LOFT_POINTS = 64   # points a drawn section is resampled to, so that every section of a loft has the same count


def _basis_about(normal, reference):
    """Two in-plane unit vectors for a section: the first is `reference` flattened into the plane, the second completes a right-handed pair."""
    length = math.sqrt(sum(c * c for c in normal))
    n = [c / length for c in normal]
    along = sum(a * b for a, b in zip(reference, n))
    u = [a - along * b for a, b in zip(reference, n)]
    size = math.sqrt(sum(c * c for c in u))
    u = [c / size for c in u]
    return u, [n[1] * u[2] - n[2] * u[1], n[2] * u[0] - n[0] * u[2], n[0] * u[1] - n[1] * u[0]], n


def _resampled_loop(points, normal, reference, count=LOFT_POINTS):
    """`count` points spread evenly by length round a closed loop, running counter-clockwise about `normal`, the first one where the loop
    crosses the direction `reference` (so that sections of one loft start at the same side)."""
    ring = [list(p) for p in points]
    if len(ring) > 1 and sum((a - b) ** 2 for a, b in zip(ring[0], ring[-1])) < 1e-18:
        ring = ring[:-1]
    if len(ring) < 3:
        raise ValueError('A loft section needs a closed outline of at least three points')
    u, v, n = _basis_about(normal, reference)
    centre = [sum(p[i] for p in ring) / len(ring) for i in range(3)]
    flat = [(sum((p[i] - centre[i]) * u[i] for i in range(3)), sum((p[i] - centre[i]) * v[i] for i in range(3))) for p in ring]
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(flat, flat[1:] + flat[:1]))
    if area < 0:                                   # make every section run the same way round
        ring.reverse(); flat.reverse()
    closed = ring + ring[:1]
    lengths = [math.dist(a, b) for a, b in zip(closed, closed[1:])]
    total = sum(lengths)
    if total <= 1e-12:
        raise ValueError('A loft section has no size')
    out, at, walked = [], 0, 0.0
    for k in range(count):
        target = total * k / count
        while walked + lengths[at] < target - 1e-15 and at < len(lengths) - 1:
            walked += lengths[at]; at += 1
        t = (target - walked) / lengths[at] if lengths[at] else 0.0
        out.append([closed[at][i] + t * (closed[at + 1][i] - closed[at][i]) for i in range(3)])
    # start where the outline crosses the reference side: the point whose direction from the centre is closest to `u`
    def swing(p):
        x, y = sum((p[i] - centre[i]) * u[i] for i in range(3)), sum((p[i] - centre[i]) * v[i] for i in range(3))
        return abs(math.atan2(y, x))
    first = min(range(count), key=lambda k: swing(out[k]))
    return out[first:] + out[:first]


def _circle_loop(section, reference, count=LOFT_POINTS):
    center, normal, radius = section[:3], section[3:6], section[6]
    u, v, _ = _basis_about(normal, reference)
    return [[center[i] + radius * (math.cos(2 * math.pi * k / count) * u[i] + math.sin(2 * math.pi * k / count) * v[i]) for i in range(3)] for k in range(count)]


def _aligned_to(loop, previous):
    """`loop` turned round (its points shifted along it) so that each point sits nearest the matching point of the previous
    section. The start chosen from the reference side can land on opposite sides of a long thin outline in two neighbouring
    sections, which twists the ruled sides between them; a section already lined up is left as it is."""
    count = len(loop)
    if len(previous) != count:
        return loop
    # compared about their centres, so that the distance between the section planes does not drown the difference
    c1 = [sum(p[i] for p in loop) / count for i in range(3)]
    c0 = [sum(p[i] for p in previous) / count for i in range(3)]
    here = [[p[i] - c1[i] for i in range(3)] for p in loop]
    there = [[p[i] - c0[i] for i in range(3)] for p in previous]
    def cost(shift):
        return sum(math.dist(here[(i + shift) % count], there[i]) for i in range(0, count, max(1, count // 256)))
    coarse = max(1, count // 64)
    best = min(range(0, count, coarse), key=cost)
    best = min(((best + j) % count for j in range(-coarse, coarse + 1)), key=cost)
    if best == 0 or cost(best) > 0.99 * cost(0):
        return loop
    return loop[best:] + loop[:best]


def _matching_edges(profiles, reference):
    """The outer outlines of sketch profiles as edge loops that match edge by edge (the same lines and arcs in the same order, running the
    same way round and starting at matching corners), or None when they do not: a circle, a spline, or a different number of edges."""
    loops = []
    for p in profiles:
        loop = (p.get('loops') or [None])[0]
        if not loop or len(loop) < 2 or any(e.get('kind') not in ('line', 'arc') for e in loop):
            return None
        if any(math.dist(e['b'], f['a']) > 1e-7 for e, f in zip(loop, loop[1:] + loop[:1])):
            return None
        u, v, _ = _basis_about(p['normal'], reference)
        ring = [(sum(a * b for a, b in zip(q, u)), sum(a * b for a, b in zip(q, v))) for e in loop for q in ([e['a'], e['m']] if e['kind'] == 'arc' else [e['a']])]
        if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:] + ring[:1])) < 0:
            loop = [{**e, 'a': e['b'], 'b': e['a']} for e in reversed(loop)]
        if loops:
            before = loops[-1]
            if len(before) != len(loop):
                return None
            def about(rows):
                centre = [sum(e['a'][i] for e in rows) / len(rows) for i in range(3)]
                return [[e['a'][i] - centre[i] for i in range(3)] for e in rows]
            there, here, best = about(before), about(loop), None
            for shift in range(len(loop)):
                turned = loop[shift:] + loop[:shift]
                if all(a['kind'] == b['kind'] for a, b in zip(before, turned)):
                    cost = sum(math.dist(a, b) for a, b in zip(there, here[shift:] + here[:shift]))
                    if best is None or cost < best[0] - 1e-12:
                        best = cost, turned
            if best is None:
                return None
            loop = best[1]
        loops.append(loop)
    return loops


def _loft_edges(profiles, reference):
    """The loft with true faces: one per edge when the outlines match edge by edge, cones when every section is a circle. None when the
    sections have to be sampled instead (_loft_through_outlines)."""
    circles = []
    for p in profiles:
        loop = (p.get('loops') or [None])[0] if 'samples' in p else None
        if 'samples' not in p:
            circles.append((*p['center'], *p['normal'], p['radius']))
        elif loop and len(loop) == 1 and loop[0].get('kind') == 'circle':
            circles.append((*loop[0]['center'], *p['normal'], loop[0]['radius']))
    if len(circles) == len(profiles):
        from mtstudio.kernel.geometry_backend import _sections
        spec = {'op': 'loft', 'sections': [list(row) for row in _sections([{'center': r[:3], 'normal': r[3:6], 'radius': r[6]} for r in circles])]}
    else:
        loops = None if circles else _matching_edges(profiles, reference)
        if loops is None:
            return None
        spec = {'op': 'loft_edges', 'loops': [[{key: [round(c, 9) for c in e[key]] if key != 'kind' else e[key] for key in ('kind', 'a', 'm', 'b') if key in e}
                                               for e in loop] for loop in loops]}
    try:
        return native_solid(spec)
    except BuildCancelled:
        raise
    except ValueError:       # edges Open CASCADE cannot rule between: the sampled sections are tried instead
        return None


def _loft_through_outlines(profiles, count=LOFT_POINTS):
    """A loft whose sections are drawn outlines (sketch profiles), alone or mixed with circles. Outlines that match edge by edge keep their
    edges (_loft_edges: one true face each, quick to cut and to fillet). Others are resampled to the same number of points, all running the
    same way round and starting on the same side, and the points are joined by flat strips."""
    if len(profiles) < 2 or len(profiles) > 64:
        raise ValueError('LoftSketches requires 2..64 ordered profiles')
    first = next(p for p in profiles if 'samples' in p)
    for p in profiles:
        if 'samples' not in p and not ('center' in p and 'radius' in p):
            raise ValueError('LoftSketches needs sketch profiles or circle profiles')
    normal = first['normal']
    n = [c / math.sqrt(sum(x * x for x in normal)) for c in normal]
    reference = min(([1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]), key=lambda axis: abs(sum(a * b for a, b in zip(axis, n))))
    loops = []
    for p in profiles:
        if 'samples' in p:
            if not p['samples'] or not p['samples'][0]:
                raise ValueError('LoftSketches: a sketch profile has no closed outline')
            loops.append(_resampled_loop(p['samples'][0], p['normal'], reference, count))
        else:
            row = (*p['center'], *p['normal'], p['radius'])
            loops.append(_circle_loop(row, reference, count))
    for k in range(1, len(loops)):
        loops[k] = _aligned_to(loops[k], loops[k - 1])
    for a, b in zip(loops, loops[1:]):
        if max(math.dist(x, y) for x, y in zip(a, b)) <= 1e-9:
            raise ValueError('LoftSketches needs distinct consecutive sections')
    exact = _loft_edges(profiles, reference)
    if exact is not None:
        return exact
    return native_solid({'op': 'loft_outlines', 'loops': [[[round(c, 9) for c in p] for p in loop] for loop in loops]})


def _closed_profile(profile, what='use'):
    """A sketch of open chains only has no profile (it gives paths), nor has one of points or construction lines only: say so, in words,
    naming the loose ends, to whatever tried to use it."""
    kind = profile.get('representation') if isinstance(profile, dict) else None
    if kind == 'open sketch':
        from mtstudio.kernel.sketch import open_message
        raise ValueError(open_message(profile.get('open_paths', 1), profile.get('loose_ends') or [], what))
    if kind == 'point sketch':
        raise ValueError(f'This sketch has only points, no closed profile: draw a closed outline to {what} it')
    if kind == 'reference sketch':
        raise ValueError(f'This sketch has only construction lines, no closed profile: draw a closed outline to {what} it')
    return profile


def _profile_verb(operation):
    """The word an error about a sketch that has no closed profile uses for what `operation` does with it."""
    low = operation.lower()
    for word, verb in (('cut', 'cut with'), ('revolve', 'revolve'), ('loft', 'loft'), ('sweep', 'sweep'), ('extrude', 'extrude'), ('sheet', 'make sheet metal from'),
                       ('wrap', 'wrap'), ('fillet', 'round'), ('chamfer', 'chamfer')):
        if word in low:
            return verb
    return 'use'


def _check_profiles(operation, raw):
    """Every profile input of `operation` (a ClosedProfile, a Profile or a list of them) must be one: an open sketch is refused with the
    same words whatever operation reads it (an extrude, a cut, a revolve, a loft, a weldment section ...)."""
    for port, kind in KERNEL[operation][0].items():
        if kind in ('ClosedProfile', 'Profile', 'List<ClosedProfile>', 'List<Profile>') and port in raw:
            value = raw[port]
            for each in value if isinstance(value, list) else [value]:
                _closed_profile(each, _profile_verb(operation))


def op_loft_sketches(raw):
    """A solid through the outlines of sketch profiles (see `_loft_through_outlines`)."""
    profiles = raw['profiles']
    for each in profiles if isinstance(profiles, list) else []:
        _closed_profile(each, 'loft')
    if not isinstance(profiles, list) or any(not isinstance(p, dict) or 'samples' not in p for p in profiles):
        raise ValueError('LoftSketches needs a list of sketch profiles')
    count = int(raw.get('points') or LOFT_POINTS)
    if not 16 <= count <= 2048:
        raise ValueError('LoftSketches: points must be 16..2048')
    return _loft_through_outlines(profiles, count)


def op_loft_solid(raw):
    """A solid through ordered sections (circles, or outlines drawn in sketches), with straight (ruled) sides and a flat cap at each end."""
    from mtstudio.kernel.geometry_backend import _sections
    profiles = raw['profiles']
    if isinstance(profiles, list) and any(isinstance(p, dict) and 'samples' in p for p in profiles):
        return _loft_through_outlines(profiles)
    if not isinstance(profiles, list) or any(not isinstance(p, dict) or 'radius' not in p or 'center' not in p for p in profiles):
        raise ValueError('LoftSolid needs a list of circle profiles')
    try:
        sections = _sections(profiles)
    except ValueError as error:   # the section checks are shared with LoftSurface and name it
        raise ValueError(str(error).replace('LoftSurface', 'LoftSolid')) from error
    return native_solid({'op': 'loft', 'sections': [list(row) for row in sections]})


def op_torus(raw):
    major, minor = _num(raw['majorRadius'], 'majorRadius', positive=True), _num(raw['minorRadius'], 'minorRadius', positive=True)
    if minor >= major:
        raise ValueError('Torus requires minorRadius smaller than majorRadius')
    return native_solid({'op': 'torus', 'center': _point(raw['center'], 'center'),
                         'normal': _direction([raw['nx'], raw['ny'], raw['nz']], 'normal'), 'major': major, 'minor': minor})


def op_revolve(raw):
    _closed_profile(raw['profile'], 'revolve')
    start, end = _line(raw['axis'])
    angle = _num(raw['angle'], 'angle', positive=True)
    if angle > 2 * math.pi + 1e-9:
        raise ValueError('Revolve angle must not exceed 360 degrees')
    if 'loops' in raw['profile']:
        direction = [b - a for a, b in zip(start, end)]
        normal = raw['profile']['normal']
        side = [normal[1] * direction[2] - normal[2] * direction[1], normal[2] * direction[0] - normal[0] * direction[2], normal[0] * direction[1] - normal[1] * direction[0]]
        offsets = [sum((p[i] - start[i]) * side[i] for i in range(3)) for loop in raw['profile']['samples'] for p in loop]
        if min(offsets) < -1e-7 * max(1.0, max(abs(o) for o in offsets)) and max(offsets) > 1e-7 * max(1.0, max(abs(o) for o in offsets)):
            raise ValueError('The profile crosses the revolve axis. Keep the whole sketch on one side of its centre line. A sketch with no centre line turns about its vertical axis: draw one (Axis tool, key X) along the edge to turn about.')
        return native_solid({'op': 'revolve', 'loops': raw['profile']['loops'], 'normal': raw['profile']['normal'], 'axis_start': start,
                             'axis_end': end, 'angle': min(angle, 2 * math.pi)})
    coordinates = polygon_coordinates(raw['profile']['points'])
    return native_solid({'op': 'revolve', 'profile': [list(p) for p in coordinates], 'axis_start': start,
                         'axis_end': end, 'angle': min(angle, 2 * math.pi)})


def op_pipe(raw):
    points = _path_points(raw['path']) if _only_ends(raw['path']) else [_point(p, 'path') for p in raw['path']['points']]
    if len(points) < 2 or any(math.dist(a, b) <= TOLERANCE for a, b in zip(points, points[1:])):
        raise ValueError('Pipe path requires at least two distinct consecutive points')
    spec = {'op': 'pipe', 'points': [list(p) for p in points], 'radius': _num(raw['radius'], 'radius', positive=True)}
    if 'interpolated' in str(raw['path'].get('kind', '')):
        spec['smooth'] = True
    if str(raw['path'].get('kind', '')) == 'rounded polyline':
        spec['round'] = _num(raw['path']['radius'], 'corner radius', positive=True)
        if spec['radius'] >= spec['round']:
            raise ValueError(f"The pipe radius {_mm_text(spec['radius'])} must be smaller than the bend radius {_mm_text(spec['round'])} of its path")
    segments = path_segments(raw['path'])
    if segments:
        spec['segments'] = segments
    elif exact_path(raw['path']):
        spec['curve'] = exact_path(raw['path'])
    return native_solid(spec)


ORIENTATIONS = ('follow', 'parallel')


def _thinned(points, turn_degrees=7.0):
    """The points of a gently curving path with the ones in between dropped: a vertex stays when it ends a long piece (a straight leg) or when the
    path has turned `turn_degrees` since the last one kept."""
    lengths = [math.dist(a, b) for a, b in zip(points, points[1:])]
    typical = sorted(lengths)[len(lengths) // 2]
    kept, turned, previous = [points[0]], 0.0, None
    for i in range(1, len(points) - 1):
        a, b, c = points[i - 1], points[i], points[i + 1]
        u, v = [b[k] - a[k] for k in range(3)], [c[k] - b[k] for k in range(3)]
        turned += math.degrees(math.acos(max(-1.0, min(1.0, sum(u[k] * v[k] for k in range(3)) / (math.dist(a, b) * math.dist(b, c))))))
        if lengths[i - 1] > 4 * typical or lengths[i] > 4 * typical or turned >= turn_degrees:
            kept.append(b)
            turned = 0.0
    kept.append(points[-1])
    return kept


def _gentle_curve(points, limit_degrees=15.0, least=6):
    """True when the path is many short pieces turning only a little at each joint (a sampled curve, not a polyline with corners)."""
    if len(points) < least:
        return False
    for a, b, c in zip(points, points[1:], points[2:]):
        u, v = [b[i] - a[i] for i in range(3)], [c[i] - b[i] for i in range(3)]
        lu, lv = math.sqrt(sum(x * x for x in u)), math.sqrt(sum(x * x for x in v))
        if lu <= 0 or lv <= 0:
            return False
        if math.degrees(math.acos(max(-1.0, min(1.0, sum(u[i] * v[i] for i in range(3)) / (lu * lv))))) > limit_degrees:
            return False
    return True


def op_sweep(raw):
    _closed_profile(raw['profile'], 'sweep')
    if not raw.get('path'):      # path is optional (the edges of a solid can stand in), so a missing one is said, not a bare KeyError 'path' (sketch pass 8)
        raise ValueError('The sweep needs a path: pick the sketch or curve it follows, or choose the edges of a solid (Path solid).')
    points = _path_points(raw['path']) if _only_ends(raw['path']) else [_point(p, 'path') for p in raw['path']['points']]
    if len(points) < 2 or any(math.dist(a, b) <= TOLERANCE for a, b in zip(points, points[1:])):
        raise ValueError('Sweep path requires at least two distinct consecutive points')
    profile = raw['profile']
    if profile.get('loops'):
        shape = {'loops': profile['loops'], 'normal': profile['normal']}
    else:
        polygon = [list(_point(p, 'profile')) for p in profile.get('points') or []]
        if len(polygon) > 1 and math.dist(polygon[0], polygon[-1]) <= TOLERANCE:
            polygon.pop()   # a closing point repeating the first
        if len(polygon) < 3:
            raise ValueError('Sweep profile needs at least three points')
        shape = {'polygon': polygon}
    orientation = str(raw.get('orientation') or 'follow').strip().lower()
    if orientation not in ORIENTATIONS:
        raise ValueError(f"Sweep orientation must be one of: {', '.join(ORIENTATIONS)}")
    spec = {'op': 'sweep', 'points': [list(p) for p in points], 'profile': shape, 'orientation': orientation,
            'twist': _num(raw.get('twist') or 0.0, 'twist'), 'wall': _num(raw.get('wall') or 0.0, 'wall', nonnegative=True)}
    guide = raw.get('guide')
    if guide:   # a list holding one curve (an optional input)
        curve = guide[0] if isinstance(guide, list) else guide
        spec['guide'] = {'points': [list(p) for p in (_path_points(curve) if _only_ends(curve) else [_point(p, 'guide') for p in curve['points']])],
                         **({'curve': exact_path(curve)} if exact_path(curve) else {}), 'smooth': 'interpolated' in str(curve.get('kind', ''))}
        if len(spec['guide']['points']) < 2:
            raise ValueError('A guide curve needs at least two points')
    elif raw.get('endTwist') is not None and abs(_num(raw['endTwist'], 'endTwist')) > 1e-9:
        spec['endTwist'] = float(raw['endTwist'])   # total twist along the path, in radians
    if raw.get('endScale') is not None and abs(_num(raw['endScale'], 'endScale', positive=True) - 1.0) > 1e-9:
        spec['endScale'] = float(raw['endScale'])   # only when it changes something, so a plain sweep keeps the cache key it always had
    segments = path_segments(raw['path'])
    if segments:
        spec['segments'] = segments
    elif exact_path(raw['path']):
        spec['curve'] = exact_path(raw['path'])
    elif 'interpolated' in str(raw['path'].get('kind', '')):
        spec['smooth'] = True
    elif ('endScale' in spec or 'endTwist' in spec) and _gentle_curve(points):
        # a sketched arc arrives as 25 short pieces; a sweep that blends sections along a path takes time by its pieces (7 s for 27, 2 s for 13).
        # Every other piece of a gently curving path is dropped (the ends of straight legs kept): the path moves by well under a tenth of a percent
        spec['points'] = [list(p) for p in _thinned(points, 7.5)]
    if str(raw['path'].get('kind', '')) == 'rounded polyline':
        spec['round'] = _num(raw['path']['radius'], 'corner radius', positive=True)
    if str(raw.get('startTangency') or '').strip().lower() == 'none':     # Audit PF-024 (round 3): the profile as drawn, not turned square
        spec['asDrawn'] = True
    return native_solid(spec)


COIL_SECTIONS = ('round', 'square')
COIL_HANDS = ('right', 'left')


def op_coil(raw):
    start, end = _line(raw['axis'])
    direction = [b - a for a, b in zip(start, end)]
    size = math.sqrt(sum(c * c for c in direction))
    radius = _num(raw['radius'], 'radius', positive=True)
    pitch = _num(raw['pitch'], 'pitch', positive=True)
    turns = _num(raw['turns'], 'turns', positive=True)
    wire = _num(raw['wire'], 'wire', positive=True)
    section = str(raw.get('section') or 'round').strip().lower()
    hand = str(raw.get('hand') or 'right').strip().lower()
    if section not in COIL_SECTIONS:
        raise ValueError(f"Coil section must be one of: {', '.join(COIL_SECTIONS)}")
    if hand not in COIL_HANDS:
        raise ValueError(f"Coil hand must be one of: {', '.join(COIL_HANDS)}")
    if turns > 1000:
        raise ValueError('A coil has at most 1000 turns')
    if wire >= 2 * radius:
        raise ValueError('The wire must be thinner than the coil is wide (wire < 2 x radius)')
    if wire > pitch:
        raise ValueError('The pitch must be at least the wire size, or the turns would overlap')
    return native_solid({'op': 'coil', 'origin': list(start), 'axis': [c / size for c in direction], 'radius': radius, 'pitch': pitch,
                         'turns': turns, 'wire': wire, 'section': section, 'hand': hand})


def op_delete_faces(raw):
    return _carry(native_solid({'op': 'deleteFaces', **_face_spec(raw)}), raw['solid'])


def op_press_pull(raw):
    distance = _num(raw['distance'], 'distance')
    if abs(distance) <= TOLERANCE:
        raise ValueError('Press pull needs a distance that is not zero (positive adds material, negative removes it)')
    return _carry(native_solid({'op': 'pressPull', **_face_spec(raw, distance=distance)}), raw['solid'])


def op_draft(raw):
    plane = raw['neutral']
    pull = _direction(plane['normal'], 'neutral plane normal')
    angle = _num(raw['angle'], 'angle')
    if abs(angle) <= 1e-9 or abs(angle) >= math.pi / 2 - 1e-6:
        raise ValueError('Draft angle must be larger than 0 and smaller than 90 degrees')
    origin = [_num(c, 'neutral plane origin') for c in plane['origin']]
    return _carry(native_solid({'op': 'draft', **_face_spec(raw, angle=angle, pull=list(pull), origin=origin)}), raw['solid'])


def op_rib(raw):
    points = _path_points(raw['path'])   # the arcs of a rounded polyline are many short segments
    if len(points) < 2 or any(math.dist(a, b) <= TOLERANCE for a, b in zip(points, points[1:])):
        raise ValueError('Rib path requires at least two distinct consecutive points')
    plane = raw['plane']
    normal = _direction(plane['normal'], 'plane normal')
    origin = [_num(c, 'plane origin') for c in plane['origin']]
    if any(abs(sum((p[i] - origin[i]) * normal[i] for i in range(3))) > 1e-6 for p in points):
        raise ValueError('The rib path must lie in its plane')
    thickness = _num(raw['thickness'], 'thickness', positive=True)
    depth = _num(raw['depth'], 'depth')
    if abs(depth) <= TOLERANCE:
        raise ValueError('Rib depth must not be zero')

    def cross(a, b):
        return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])

    def unit(v):
        size = math.sqrt(sum(c * c for c in v))
        return tuple(c / size for c in v)
    sides = [unit(cross(normal, tuple(b - a for a, b in zip(p, q)))) for p, q in zip(points, points[1:])]   # the in-plane normal of each segment
    half, offsets = thickness / 2, []
    for index in range(len(points)):
        if index == 0:
            offsets.append(tuple(half * c for c in sides[0]))
        elif index == len(points) - 1:
            offsets.append(tuple(half * c for c in sides[-1]))
        else:   # a mitre: the bisector, long enough that both sides stay half a thickness from the path
            bisector = unit(tuple(a + b for a, b in zip(sides[index - 1], sides[index])))
            cosine = sum(a * b for a, b in zip(bisector, sides[index]))
            if cosine < 0.2:
                raise ValueError('The rib path bends too sharply to give a clean corner at this thickness')
            offsets.append(tuple(half / cosine * c for c in bisector))
    left = [tuple(p + o for p, o in zip(point, offset)) for point, offset in zip(points, offsets)]
    right = [tuple(p - o for p, o in zip(point, offset)) for point, offset in zip(points, offsets)]
    polygon = [list(p) for p in left + right[::-1]]
    return native_solid({'op': 'rib', 'polygon': polygon, 'vector': [c * depth for c in normal]})


PATH_ORIENTATIONS = ('follow', 'identical')


def op_place_on_path(raw):
    """Copy number `index` of `count` along a path. The solid is taken to sit at the start of the path; copies are spread over the whole path
    (spacing 0) or `spacing` apart. `identical` only slides the copy; `follow` also turns it by the shortest turn from the path's direction at
    the start to its direction where the copy lands."""
    from OCP.BRepAdaptor import BRepAdaptor_CompCurve
    from OCP.GCPnts import GCPnts_AbscissaPoint
    from OCP.gp import gp_Pnt, gp_Vec
    points = _path_points(raw['path']) if _only_ends(raw['path']) else [_point(p, 'path') for p in raw['path']['points']]
    if len(points) < 2 or any(math.dist(a, b) <= TOLERANCE for a, b in zip(points, points[1:])):
        raise ValueError('Pattern path requires at least two distinct consecutive points')
    count, index = int(round(_num(raw['count'], 'count'))), int(round(_num(raw['index'], 'index')))
    spacing = _num(raw.get('spacing') or 0.0, 'spacing', nonnegative=True)
    if count < 1 or not 0 <= index < count:
        raise ValueError('Pattern count must be at least 1 and the copy number between 0 and count - 1')
    orientation = str(raw.get('orientation') or 'follow').strip().lower()
    if orientation not in PATH_ORIENTATIONS:
        raise ValueError(f"Pattern orientation must be one of: {', '.join(PATH_ORIENTATIONS)}")
    wire, _, _ = path_wire(raw['path'])
    curve = BRepAdaptor_CompCurve(wire)
    length = GCPnts_AbscissaPoint.Length_s(curve)
    position = index * spacing if spacing > 0 else (index * length / (count - 1) if count > 1 else 0.0)
    if position > length + 1e-9:
        raise ValueError(f'The copies run off the end of the path: copy {index} would be {position:g} m along a path {length:g} m long')

    def frame(distance):
        parameter = GCPnts_AbscissaPoint(curve, min(distance, length), curve.FirstParameter()).Parameter()
        point, vector = gp_Pnt(), gp_Vec()
        curve.D1(parameter, point, vector)
        return (point.X(), point.Y(), point.Z()), _direction((vector.X(), vector.Y(), vector.Z()))
    start, first = frame(0.0)
    here, tangent = frame(position)
    solid = raw['solid']
    if orientation == 'follow':
        axis = (first[1] * tangent[2] - first[2] * tangent[1], first[2] * tangent[0] - first[0] * tangent[2], first[0] * tangent[1] - first[1] * tangent[0])
        sine, cosine = math.sqrt(sum(c * c for c in axis)), sum(a * b for a, b in zip(first, tangent))
        if sine > 1e-9 or cosine < 0:
            if sine <= 1e-9:   # turned right round: any axis square to the path will do
                pick = min(range(3), key=lambda i: abs(first[i]))
                helper = [0.0, 0.0, 0.0]
                helper[pick] = 1.0
                axis = (first[1] * helper[2] - first[2] * helper[1], first[2] * helper[0] - first[0] * helper[2], first[0] * helper[1] - first[1] * helper[0])
                sine = math.sqrt(sum(c * c for c in axis))
            direction = [c / sine for c in axis]
            solid = _transformed(solid, kind='rotate', axis_start=list(start), axis_end=[a + b for a, b in zip(start, direction)], angle=math.atan2(sine, cosine))
    return _transformed(solid, kind='translate', vector=[b - a for a, b in zip(start, here)])


TRIM_SIDES = ('above', 'below')


def op_trim_by_plane(raw):
    plane = raw['plane']
    normal = list(_direction(plane['normal'], 'plane normal'))
    origin = [_num(c, 'plane origin') for c in plane['origin']]
    keep = str(raw.get('keep') or 'above').strip().lower()
    if keep not in TRIM_SIDES:
        raise ValueError(f"Trim keep must be one of: {', '.join(TRIM_SIDES)} (above is the side the plane's normal points to)")
    return _carry(native_solid({'op': 'trim', 'solid': spec_of(raw['solid']), 'origin': origin, 'normal': normal, 'keep': keep}), raw['solid'])


def _carry(result, source):
    """Material, sheet-metal and property metadata is not geometry: results inherit it from their primary operand."""
    for key in ('material', 'color', 'density', 'opacity', 'sheet', 'properties', 'decals', 'ports', 'run', 'pipe_part', 'holes', 'members', 'welds', 'face_colours', 'appearance_maps',
                'mated', 'holds', 'holds_inside', 'lines', 'face_marks', 'strength', 'weld_seam', 'weld_plain'):
        if key in source:
            result[key] = source[key]
    return result


def _member_of(solid):
    p = solid.get('properties') or {}
    return {'Stock': p['Stock'], 'Cut length': p['Cut length'], 'End cuts': p.get('End cuts', ''), 'material': solid.get('material', '')}         if 'Stock' in p and 'Cut length' in p else None


def _weld_of(solid):
    p = solid.get('properties') or {}
    if 'Weld size' not in p:
        return None
    b = solid.get('bounds')
    return {'Process': p.get('Process', ''), 'Weld size': p['Weld size'], 'Weld length': p.get('Weld length', ''),
            **{key: p[key] for key in ('Weld type', 'Weld side', 'All around', 'Field weld', 'Weld contour', 'Weld finish') if key in p},
            **({'at': [(b[0] + b[3]) / 2, (b[1] + b[4]) / 2, (b[2] + b[5]) / 2]} if b else {})}


def _records(solid, key, own):
    """The member or weld records a solid stands for: the list it carries, else the one its own properties make."""
    if solid.get(key):
        return list(solid[key])
    record = own(solid)
    return [record] if record else []


def _union_spec(solids, feature=None):
    """The build spec of a union of two or more solids: fused one after the other, each step but the last allowed to leave pieces apart
    (a later solid may bridge them), so the order the solids are listed in does not matter; only the whole must be one solid.
    `feature` ('union' or 'difference'): each solid may be the result of such a feature (a boss that was joined, a cut that was made), and its tool alone is used."""
    def spec_for(solid):
        spec = spec_of(solid)
        return spec['b'] if feature and spec.get('op') == 'boolean' and spec.get('kind') == feature and isinstance(spec.get('b'), dict) else spec
    spec = spec_for(solids[0])
    for index, solid in enumerate(solids[1:], start=2):
        spec = {'op': 'boolean', 'kind': 'union', 'a': spec, 'b': spec_for(solid), **({'partial': True} if index < len(solids) else {})}
    return spec


def _keeps_bodies(value):
    """Whether a cut keeps every piece when it splits the part: "keep all" (the default for cut features) or "one solid" (the default for Boolean difference)."""
    if value is None or value is True or value is False:
        return bool(value)
    text = str(value).strip().lower()
    if text not in ('keep all', 'one solid'):
        raise ValueError('bodies must be "keep all" or "one solid"')
    return text == 'keep all'


def _boolean(kind):
    def run(raw):
        extra = [solid for solid in (raw.get('tools') or []) if solid is not None] if kind == 'union' else []
        operands = [raw['target'], raw['tool'], *extra]
        spec = _union_spec(operands) if extra else {'op': 'boolean', 'kind': kind, 'a': spec_of(raw['target']), 'b': spec_of(raw['tool'])}
        keep_all = kind == 'difference' and _keeps_bodies(raw.get('bodies'))
        if kind == 'union' and _keeps_bodies(raw.get('bodies')) and not extra:
            spec = {**spec, 'bodies': True}       # a union asked to keep its pieces never refuses: see _make_boolean
        try:
            made = native_solid(spec)
        except ValueError as error:
            # several pieces asked for: the spec says so only when the cut really splits the part, so every cut that already built keeps its spec
            # (and its cached shape) unchanged
            if not (keep_all and 'separate solids' in str(error)):
                raise
            made = native_solid({**spec, 'bodies': True})
        result = _carry(made, raw['target'])
        if kind == 'union':                  # a frame fused into one solid still knows its members and welds (the cut list and weld table read them)
            for key, own in (('members', _member_of), ('welds', _weld_of)):
                merged = [record for operand in operands for record in _records(operand, key, own)]
                if merged:
                    result[key] = merged
            if isinstance(raw['target'].get('sheet'), dict):
                from mtstudio.kernel.geometry_sheet_joined import with_joined
                result['sheet'] = with_joined(raw['target']['sheet'], operands[1:])
        sheet = raw['target'].get('sheet')
        if kind == 'difference' and isinstance(sheet, dict):   # a round hole cut out of a sheet is remembered: the flat pattern carries it through a bend
            tool = spec_of(raw['tool'])
            if tool.get('op') == 'cylinder':
                cut = {'start': list(tool['start']), 'end': list(tool['end']), 'radius': tool['radius'], 'after': len(sheet['bends'])}
                result['sheet'] = {**sheet, 'cuts': [*(sheet.get('cuts') or []), cut]}
            else:   # any other tool (a slot, a pocket, a notch): remembered as its shape, unrolled where it crosses a bend
                result['sheet'] = {**sheet, 'cuts': [*(sheet.get('cuts') or []), {'tool': tool, 'after': len(sheet['bends'])}]}
        return result
    return run


def _edges(kind, key, second=None, angle=None):
    def run(raw):
        selector = raw.get('selector', 'all')
        spec = {'op': 'edges', 'kind': kind, 'solid': spec_of(raw['solid']), 'selector': selector, 'size': _num(raw[key], key, positive=True)}
        kept = [solid for solid in (raw.get('keepFeatures') or []) if solid is not None] if kind == 'fillet' and not second else []
        if kept:    # Keep features: round the part with the features taken off, then put them back whole, so the fillet does not swallow them
            spec['solid'] = {'op': 'boolean', 'kind': 'difference', 'a': spec['solid'], 'b': _union_spec(kept, 'union')}
        cuts = [solid for solid in (raw.get('keepCuts') or []) if solid is not None] if kind == 'fillet' and not second else []
        if cuts:    # Keep cuts (holes, pockets, slots): fill them in (the cut tool inside the part's own box), round the filled part, then cut the tool out again
            from mtstudio.kernel.geometry_analysis import _box_of
            low = _box_of(shape_of(raw['solid']))
            box = {'op': 'box', 'corner': tuple(low[:3]), 'dx': low[3] - low[0], 'dy': low[4] - low[1], 'dz': low[5] - low[2]}
            tool = _union_spec(cuts, 'difference')
            filling = {'op': 'boolean', 'kind': 'intersection', 'a': tool, 'b': box}
            spec['solid'] = {'op': 'boolean', 'kind': 'union', 'a': spec['solid'], 'b': filling}
        if kind == 'fillet' and not second:
            if raw.get('continuity', 'G1') == 'G2':
                spec['continuity'] = 'G2'
            if raw.get('corner', 'automatic') in ('rolling ball', 'miter'):
                spec['corner'] = raw['corner']
            if str(raw.get('tangentChain', True)).lower() == 'false':
                spec['tangentChain'] = False
        if second:
            spec['size2'] = _num(raw[second], second, positive=True)
        if angle:
            radians = _num(raw[angle], angle, positive=True)
            if radians >= math.pi / 2:
                raise ValueError('The chamfer angle must be less than 90 degrees')
            spec['angle'] = radians
        skip = [list(_point(point, 'except')) for point in raw.get('except') or []]   # optional points: the edge nearest each one is left out ("keep edges")
        if skip:
            spec['except_near'] = skip
        near = [list(_point(point, 'at')) for point in raw.get('at') or []]   # optional points: the edge nearest each one
        if near:
            spec['near'] = near
            facing = _facing_of(raw.get('at'))
            if facing:
                spec['facing'] = facing
        if cuts:
            spec = {'op': 'boolean', 'kind': 'difference', 'a': spec, 'b': tool}
        if kept:
            spec = {'op': 'boolean', 'kind': 'union', 'a': spec, 'b': _union_spec(kept, 'union')}
        result = _carry(native_solid(spec), raw['solid'])
        if result.get('loose_corners'):
            from mtstudio.kernel.loose_corners import message
            result['warnings'] = [*(result.get('warnings') or []), message(kind, result['loose_corners'])]
        return result
    return run


def _transformed(solid, **fields):
    result = _carry(native_solid({'op': 'transform', 'base': spec_of(solid), **fields}), solid)
    if result.get('sheet'):   # the sheet's base and bends move with it
        from mtstudio.kernel.geometry_sheet import moved
        result['sheet'] = moved(result['sheet'], _trsf_of(fields), fields)
    if result.get('ports') or result.get('run') or result.get('pipe_part'):   # ports and the run's record move with the part
        from mtstudio.kernel.geometry_ports import moved as moved_records, moved_run
        if result.get('ports'):
            result['ports'] = moved_records(result['ports'], _trsf_of(fields))
        if result.get('run'):
            result['run'] = moved_run(result['run'], _trsf_of(fields))
        if result.get('pipe_part'):
            result['pipe_part'] = moved_run(result['pipe_part'], _trsf_of(fields))
    if result.get('holes'):   # and the holes it has had drilled
        from mtstudio.kernel.geometry_ports import moved as moved_records
        result['holes'] = moved_records(result['holes'], _trsf_of(fields))
    if result.get('weld_seam'):   # and the line a weld bead runs along
        from OCP.gp import gp_Pnt
        trsf = _trsf_of(fields)
        placed = lambda p: (lambda q: [q.X(), q.Y(), q.Z()])(gp_Pnt(*p).Transformed(trsf))
        result['weld_seam'] = [[placed(p) for p in run] for run in result['weld_seam']]
    if result.get('face_marks'):   # and what its faces must be like (finish, datums, geometric tolerances)
        from mtstudio.kernel.geometry_face_marks import moved as moved_marks
        result['face_marks'] = moved_marks(result['face_marks'], _trsf_of(fields))
    if result.get('face_colours'):   # and the faces that have a colour or finish of their own: their points find them
        from mtstudio.kernel.ops.make import moved_face_colours
        result['face_colours'] = moved_face_colours(result['face_colours'], _trsf_of(fields))
    if result.get('decals'):   # so do the decals printed on it
        from mtstudio.kernel.geometry_decal import moved as moved_decals
        result['decals'] = moved_decals(result['decals'], _trsf_of(fields))
    if result.get('mated'):   # and the part's side of each mate that placed it (audit AS-002), moved by a later mate. Any other move (a pattern's copy,
        # a mirror, a placement) makes a body no mate placed, so its records are dropped: a mate is only reported when certainly broken
        if fields.get('kind') in ('mate', 'frame'):      # a Mate, or a frame joint or Constrain (geometry_mechanism.moved): round 3, so a Constrain after a Mate is checked too
            from mtstudio.kernel.geometry_mate_check import moved as moved_mates
            result['mated'] = moved_mates(result['mated'], _trsf_of(fields))
        else:
            del result['mated']
    if result.get('holds_inside'):      # a part in a sub-assembly that was put somewhere as a whole: its own mates still hold it there (AS-008)
        from mtstudio.kernel.mates_together import moved as moved_holds
        result['holds_inside'] = moved_holds(result['holds_inside'], _trsf_of(fields))
    if result.get('holds'):   # what its mates asked of it, for the ones after them (mates_together.py, AS-076)
        if fields.get('kind') in ('mate', 'frame'):
            from mtstudio.kernel.mates_together import moved as moved_holds
            result['holds'] = moved_holds(result['holds'], _trsf_of(fields))
        else:
            from mtstudio.kernel.mates_together import moved as moved_holds
            result['holds_inside'] = [*(result.get('holds_inside') or []), *moved_holds(result['holds'], _trsf_of(fields))]
            del result['holds']
            result.pop('lines', None)
    return result


def op_translate(raw):
    vector = [_num(raw[k], k) for k in ('dx', 'dy', 'dz')]
    return _transformed(raw['solid'], kind='translate', vector=vector)


def op_rotate(raw):
    start, end = _line(raw['axis'])
    return _transformed(raw['solid'], kind='rotate', axis_start=start, axis_end=end, angle=_num(raw['angle'], 'angle'))


def op_place(raw):
    """Turn a part about the vertical axis through the origin, then move it: puts a whole assembly built at the
    origin into a larger layout (a bicycle into a rack slot) with one operation per solid."""
    vector = [_num(raw[k], k) for k in ('dx', 'dy', 'dz')]
    return _transformed(raw['solid'], kind='place', angle=_num(raw['angle'], 'angle'), vector=vector)


def op_mate(raw):
    """Mate a part to its parent. The part's frame (a point and an axis, in the part's own coordinates) is put
    onto the parent's frame (a point and an axis in the assembly): the axes coincide, the origins coincide, then
    the part is spun by `angle` about the shared axis and slid `offset` along it. Angle and offset are the mate's
    free degrees of freedom (a wheel's rotation, a fork's steering angle)."""
    to_origin, to_axis, offset = _point(raw['toPoint'], 'toPoint'), _direction([raw['toNx'], raw['toNy'], raw['toNz']], 'to axis'), _num(raw['offset'], 'offset')
    result = _transformed(raw['solid'], kind='mate',
                          from_origin=_point(raw['fromPoint'], 'fromPoint'),
                          from_axis=_direction([raw['fromNx'], raw['fromNy'], raw['fromNz']], 'from axis'),
                          to_origin=to_origin, to_axis=to_axis, angle=_num(raw['angle'], 'angle'), offset=offset)
    # audit AS-002: the mate leaves a record on the part, checked again after the build (geometry_mate_check), so a later mate that undoes it is told
    from mtstudio.kernel.geometry_mate_check import stamp
    return stamp(result, raw, list(to_origin), list(to_axis), offset)



def _sheet_form(name):
    def run(raw):
        from mtstudio.kernel import geometry_sheet_forms
        return getattr(geometry_sheet_forms, name)(raw)
    return run


def _hardware(name):
    def run(raw):
        from mtstudio.kernel import geometry_hardware
        return getattr(geometry_hardware, name)(raw)
    return run


def _assembly_fn(name):
    def run(raw):
        from mtstudio.kernel import geometry_assembly
        return getattr(geometry_assembly, name)(raw)
    return run


def _sheet_feature(name):
    def run(raw):
        from mtstudio.kernel import geometry_sheet_features
        return getattr(geometry_sheet_features, name)(raw)
    return run


def _assembly(name, kind=None):
    def run(raw):
        from mtstudio.kernel import geometry_assembly
        return geometry_assembly.joint(kind)(raw) if kind else geometry_assembly.explode(raw)
    return run


def op_shell(raw):
    opening = str(raw.get('open', 'top')).strip().lower()
    if opening not in ('top', 'bottom', 'both'):
        raise ValueError('Shell open must be one of: top, bottom, both')
    thickness = _num(raw['thickness'], 'thickness', positive=True)
    bounds = raw['solid'].get('bounds')
    if bounds:
        dx, dy, dz = bounds[3] - bounds[0], bounds[4] - bounds[1], bounds[5] - bounds[2]
        if 2 * thickness >= min(dx, dy) or thickness >= dz:
            raise ValueError(f'Shell wall {thickness:g} is too thick for a solid measuring {dx:g} x {dy:g} x {dz:g}')
    return _carry(native_solid({'op': 'shell', 'solid': spec_of(raw['solid']), 'open': opening,
                                'thickness': thickness}), raw['solid'])


def op_flange(raw):
    t, r = _num(raw['thickness'], 'thickness', positive=True), _num(raw['bendRadius'], 'bendRadius', positive=True)
    base, h = _num(raw['baseLength'], 'baseLength', positive=True), _num(raw['flangeHeight'], 'flangeHeight', positive=True)
    if base <= r + t or h <= r + t:
        raise ValueError('Each leg must be longer than the outside bend radius (bend radius + thickness)')
    origin, width = _point(raw['origin'], 'origin'), _num(raw['width'], 'width', positive=True)
    result = native_solid({'op': 'flange', 'origin': origin, 'thickness': t, 'radius': r, 'base': base, 'height': h, 'width': width})
    # The part is sheet metal: its record says so, as a base flange with an edge flange would, so the flat pattern, the bend table
    # and the drawing's flat view work on it, and holes cut through it later are carried through the bend. The bend starts where the
    # base leg's straight part ends (the outside length less the outside radius), on the top face, and rises along +z.
    x0, y0, z0 = origin
    bend = {'start': [x0 + base - (r + t), y0, z0 + t], 'o': [1.0, 0.0, 0.0], 'd': [0.0, 1.0, 0.0], 'n': [0.0, 0.0, 1.0], 'width': width,
            'thickness': t, 'radius': r, 'angle': math.pi / 2, 'length': h - (r + t), 'k': 0.44, 'allow90': None, 'parent': -1, 'corners': []}
    result['sheet'] = {'thickness': t, 'radius': r, 'k': 0.44, 'origin': [x0, y0, z0], 'normal': [0.0, 0.0, 1.0], 'bends': [bend], 'allow90': None,
                       'rule': ''}
    return result


def op_beam(raw):
    start, end = _line(raw['axis'])
    if math.dist(start, end) <= TOLERANCE:
        raise ValueError('Beam axis requires two distinct points')
    width, height = _num(raw['width'], 'width', positive=True), _num(raw['height'], 'height', positive=True)
    wall = _num(raw['wall'], 'wall', nonnegative=True)
    if wall > 0 and wall * 2 >= min(width, height):
        raise ValueError('Beam wall must be smaller than half of the section width and height (use 0 for a solid beam)')
    return native_solid({'op': 'beam', 'start': start, 'end': end, 'width': width, 'height': height, 'wall': wall})



def op_import_step(raw):
    import hashlib
    path = str(raw['path'])
    digest = hashlib.sha256(step_file(path).read_bytes()).hexdigest()[:16]   # an edited file must not reuse a cached solid
    unit = str(raw.get('unit') or 'file').strip().lower()
    if unit not in ('m', 'mm', 'file'):
        raise ValueError('unit must be file (the file says its own unit: any CAD program, and LOOM), mm or m (the file numbers are millimetres or metres whatever it says, for a file that says it wrongly)')
    bodies = str(raw.get('bodies') or 'one').strip().lower()
    if bodies not in ('one', 'all'):
        raise ValueError('bodies must be one (the file holds one solid) or all (keep every solid in the file, as a multi-body part)')
    spec = {'op': 'step', 'path': path, 'sha': digest}
    if unit in ('mm', 'file'):
        spec['unit'] = unit
    if bodies == 'all':
        spec['bodies'] = 'all'
    from mtstudio.kernel.step_face_marks import onto      # the datums, tolerances and toleranced sizes the file holds (audit DM-153)
    return onto(native_solid(spec), step_file(path), digest)


def op_import_step_copies(raw):
    """A multi-body part of copies of a few shared solids (the fasteners of an assembly): `path` is the STEP file of the distinct solids; the JSON
    file with the same name next to it says which solid each copy is and where it goes (see tools/step_fasteners.py)."""
    import hashlib
    path = str(raw['path'])
    file = step_file(path)
    index = file.with_suffix('.json')
    if not index.is_file():
        raise ValueError(f'The index of the copies is missing: {index.name} must sit next to the STEP file')
    digest = hashlib.sha256(file.read_bytes()[:1 << 20] + index.read_bytes()).hexdigest()[:16]
    spec = {'op': 'step_copies', 'path': path, 'sha': digest}
    kind = int(raw.get('type', -1))
    if kind >= 0:
        spec['type'] = kind
    return native_solid(spec)


def op_place_by_matrix(raw):
    """A solid carried by a rigid motion given as a rotation matrix (m11..m33, row by row) and a shift (dx, dy, dz): the placement an assembly
    file gives each instance of a part."""
    names = ('m11', 'm12', 'm13', 'm21', 'm22', 'm23', 'm31', 'm32', 'm33')
    m = [_num(raw[k], k) for k in names]
    shift = [_num(raw[k], k) for k in ('dx', 'dy', 'dz')]
    determinant = m[0] * (m[4] * m[8] - m[5] * m[7]) - m[1] * (m[3] * m[8] - m[5] * m[6]) + m[2] * (m[3] * m[7] - m[4] * m[6])
    if abs(determinant - 1) > 1e-3 or any(abs(sum(m[3 * i + k] * m[3 * j + k] for k in range(3)) - (1 if i == j else 0)) > 1e-3 for i in range(3) for j in range(3)):
        raise ValueError('The matrix must be a rotation (orthonormal, determinant 1)')
    return _transformed(raw['solid'], kind='frame', matrix=[[m[0], m[1], m[2], shift[0]], [m[3], m[4], m[5], shift[1]], [m[6], m[7], m[8], shift[2]]])


def op_mirror(raw):
    """The mirror image of a solid across a plane: the plane given (plane), else the plane through point with normal (nx, ny, nz).
    keepOriginal true returns the solid and its image joined in one solid (they must touch); otherwise only the image."""
    plane = raw.get('plane')
    if plane:
        point, normal = _point({'coordinates': plane['origin']}, 'plane origin'), _direction(plane['normal'], 'plane normal')
    elif raw.get('point'):
        point, normal = _point(raw['point'], 'point'), _direction([raw['nx'], raw['ny'], raw['nz']], 'normal')
    else:
        raise ValueError('Mirror needs a plane, or a point and a normal (nx, ny, nz)')
    image = _transformed(raw['solid'], kind='mirror', point=point, normal=normal)
    if not raw.get('keepOriginal'):
        return image
    try:
        return _boolean('union')({'target': raw['solid'], 'tool': image})
    except ValueError as error:
        raise ValueError(f'Mirror with keep original joins the solid and its mirror image into one solid, but they do not make one solid ({error}); '
                         'leave keep original off and group the two, or move the solid to touch the plane') from error


def _feature_copy(name):
    def run(raw):
        from mtstudio.kernel import geometry_feature_copy
        return getattr(geometry_feature_copy, name)(raw)
    return run


def _feature_input(spec):
    """The build spec of the body a feature was applied to: a boolean's target, else the operand most operations name `solid`."""
    if spec.get('op') == 'boolean':
        return spec['a']
    if spec.get('op') == 'transform':
        raise ValueError('Mirror feature: the solid is a moved copy, not a feature; pick the result of a cut, hole, boss or fillet (or use Mirror for the whole body)')
    if isinstance(spec.get('solid'), dict):
        return spec['solid']
    raise ValueError(f"Mirror feature: {spec.get('op', 'this solid')} is not a feature on another body; pick the result of a cut, hole, boss or fillet")


def op_mirror_feature(raw):
    """A feature (the change one operation made to a body: a hole, a cut, a boss, a fillet) mirrored across a plane and applied to the
    feature's own result, so the part gets the same feature on the other side. A cut by a tool solid mirrors the tool and cuts it too; a
    Hole wizard hole is made again at the mirrored point; any other feature mirrors the material it removed and the material it added
    (body before vs. after). The result of a Mirror feature (or a feature pattern) is itself a feature: mirroring it mirrors every
    feature it stands for (the original and its mirror), so two mirrors put a notch on all four corners."""
    from mtstudio.kernel.geometry_feature_copy import mirror_feature
    return mirror_feature(raw)


def _shape_volume(shape):
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    properties = GProp_GProps()
    from mtstudio.kernel.occ_compat import volume_properties
    volume_properties(shape, properties)
    return abs(properties.Mass())


def _make_mirror_feature(s):
    """after, less the mirror of what the feature removed from before, plus the mirror of what it added. With `on` and `moves` (a feature
    copied by Mirror features or a feature pattern) the change is moved by each move in turn and made on the body `on` instead."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from mtstudio.kernel.kernel_options import tuned_boolean
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    before, after = build_shape(s['before']), build_shape(s['after'])
    moves = s['moves'] if 'moves' in s else [{'kind': 'mirror', 'point': s['point'], 'normal': s['normal']}]
    trsf = _trsf_of(moves[0])
    for move in moves[1:]:
        trsf = _trsf_of(move).Multiplied(trsf)
    least = 1e-12 + 1e-9 * _shape_volume(after)   # a sliver of rounding is no feature
    shape, changed = (build_shape(s['on']) if 'on' in s else after), False
    for removed, step in ((True, tuned_boolean(BRepAlgoAPI_Cut, before, after)), (False, tuned_boolean(BRepAlgoAPI_Cut, after, before))):
        step.Build()
        if not step.IsDone():
            raise ValueError('Mirror feature: Open CASCADE could not find what the feature changed')
        if _shape_volume(step.Shape()) <= least:
            continue
        mirrored = moved_shape(step.Shape(), trsf)
        shape = _boolean_shape('difference' if removed else 'union', shape, mirrored)
        changed = True
    if not changed:
        raise ValueError('Mirror feature: the feature changes no material, so there is nothing to mirror')
    return _single_solid(shape, 'Mirror feature')


def op_sheet_base(raw):
    from mtstudio.kernel.geometry_sheet import base
    _closed_profile(raw['profile'], 'fold')
    return base(raw)


def op_edge_flange(raw):
    from mtstudio.kernel.geometry_sheet import edge_flange
    return edge_flange(raw)


def op_sheet_hem(raw):
    from mtstudio.kernel.geometry_sheet import hem
    return hem(raw)


def op_sheet_unfold(raw):
    from mtstudio.kernel.geometry_sheet import unfold
    from mtstudio.kernel.geometry_sheet_extras import sheet_properties
    result = unfold(raw)
    try:      # the cut-list properties of the blank (size, cut length, pierces, bends, area); a flat pattern that cannot be sectioned simply has none
        result['properties'] = {**(result.get('properties') or {}), **sheet_properties(result, result['sheet'])}
    except (ValueError, RuntimeError):
        pass
    return result


def _make_sheet_bend(s):
    from mtstudio.kernel.geometry_sheet import make_bend
    return make_bend(s)


def _make_sheet_strip(s):
    from mtstudio.kernel.geometry_sheet import make_strip
    return make_strip(s)


def op_structural_members(raw):
    from mtstudio.kernel.geometry_frame import structural_members
    return structural_members(raw)


def op_trim_extend_member(raw):
    from mtstudio.kernel.geometry_frame import trim_extend
    return trim_extend(raw)


def op_bent_tube(raw):
    from mtstudio.kernel.geometry_tube import bent_tube
    return bent_tube(raw)


def op_sheet_from_dxf(raw):
    from mtstudio.kernel.geometry_dxf import sheet_from_dxf
    return sheet_from_dxf(raw)


def op_threaded_rod(raw):
    from mtstudio.kernel.geometry_thread import threaded_rod
    return threaded_rod(raw)


def op_tapped_hole(raw):
    from mtstudio.kernel.geometry_thread import tapped_hole
    return tapped_hole(raw)


def op_decal(raw):
    from mtstudio.kernel.geometry_decal import decal
    return decal(raw)


def op_port_at(raw):
    from mtstudio.kernel.geometry_ports import port_at
    return port_at(raw)


def op_port_value(raw):
    from mtstudio.kernel.geometry_ports import port_value
    return port_value(raw)


def op_port_in(raw):
    from mtstudio.kernel.geometry_ports import port_in
    return port_in(raw)


def _frame_builder(name, spec):
    from mtstudio.kernel import geometry_frame
    return getattr(geometry_frame, name)(spec)


def op_end_cap(raw):
    from mtstudio.kernel.geometry_frame import end_cap
    return end_cap(raw)


def op_base_plate(raw):
    from mtstudio.kernel.geometry_frame import base_plate
    return base_plate(raw)


def op_gusset(raw):
    from mtstudio.kernel.geometry_frame import gusset
    return gusset(raw)


def op_gusset_at_faces(raw):
    from mtstudio.kernel.geometry_frame import gusset_at_faces
    return gusset_at_faces(raw)


def op_weld_at_contact(raw):
    from mtstudio.kernel.geometry_contact_weld import weld_at_contact
    return weld_at_contact(raw)


def op_weld_bead(raw):
    from mtstudio.kernel.geometry_frame import weld_bead
    return weld_bead(raw)


def op_weld_bead_at_faces(raw):
    from mtstudio.kernel.geometry_frame import weld_bead_at_faces
    return weld_bead_at_faces(raw)


def op_intermittent_weld_at_faces(raw):
    from mtstudio.kernel.geometry_frame import intermittent_weld_at_faces
    return intermittent_weld_at_faces(raw)


def _make_member(s):
    from mtstudio.kernel.geometry_frame import make_member
    return make_member(s)


PROPERTY_NAME = __import__('re').compile(r'^[A-Za-z][A-Za-z0-9 _.-]{0,39}$')


def op_set_property(raw):
    """A named property on a solid (part number, stock, weld size, finish): not geometry, carried like a material and
    listed in the bill of materials and cut lists."""
    name, value = str(raw['name']).strip(), str(raw['value'])
    if not PROPERTY_NAME.match(name):
        raise ValueError('A property name starts with a letter and has at most 40 letters, digits, spaces, dots, dashes or underscores')
    solid = copy_solid(raw['solid'])
    solid['properties'] = {**(solid.get('properties') or {}), name: value}
    return solid


def op_assign_material(raw):
    from mtstudio.kernel import materials
    if not str(raw['material']).strip():      # no material named (Component with only a colour): the solid keeps its own
        return copy_solid(raw['solid'])
    row = materials.get(str(raw['material']))
    solid = {**copy_solid(raw['solid']), 'material': row['name'], 'color': row['color'], 'density': row['density']}
    solid.pop('opacity', None)
    if (solid.get('properties') or {}).get('Weld size'):      # a weld nobody painted: the 3D view gives it the weld colour (ui weldView.js)
        solid['weld_plain'] = row['color']
    return {**solid, 'opacity': row['opacity']} if row.get('opacity', 1) < 1 else solid


# ---------------------------------------------------------------- reference planes and sketches
PLANE_DISPLAY_SIZE = 0.1      # half the side of the square drawn for a reference plane, in metres


def _unit(vector, what):
    length = math.sqrt(sum(c * c for c in vector))
    if length <= TOLERANCE:
        raise ValueError(f'{what} needs a nonzero normal')
    return [c / length for c in vector]


def _datum(origin, normal):
    return {'plane': {'origin': [float(c) for c in origin], 'normal': [float(c) for c in normal], 'datum': True}}


def op_standard_plane(raw):
    normals = {'XY': [0.0, 0.0, 1.0], 'XZ': [0.0, -1.0, 0.0], 'YZ': [1.0, 0.0, 0.0]}
    name = str(raw['orientation']).strip().upper()
    if name not in normals:
        raise ValueError('Standard plane orientation must be XY, XZ or YZ')
    return _datum([0.0, 0.0, 0.0], normals[name])


def op_offset_plane(raw):
    plane, distance = raw['plane'], _num(raw['distance'], 'distance')
    normal = _unit(plane['normal'], 'Offset plane')
    return _datum([plane['origin'][i] + distance * normal[i] for i in range(3)], normal)


def op_angle_plane(raw):
    """Tilt a plane about one of its own axes (U, the first sketch axis, or V, the second) through its origin. The new plane's sketch axes come
    from its normal (plane_basis: u = Z x normal, v = normal x u), so a level hinge stays u (its sign follows Z x normal) and a vertical hinge
    stays v; AnglePlane.mt lists the cases for the standard planes and tests/test_solid_ops_gaps.py checks them."""
    from mtstudio.kernel.sketch import plane_basis
    plane, angle = raw['plane'], _num(raw['angle'], 'angle')
    about = str(raw['axis']).strip().upper()
    if about not in ('U', 'V'):
        raise ValueError('Angle plane axis must be U or V')
    u, v, n = plane_basis(plane['normal'])
    other = v if about == 'U' else u
    sign = -1.0 if about == 'U' else 1.0        # the right-hand rule about the axis: positive tips the normal toward -V about U, toward +U about V
    c, s = math.cos(angle), math.sin(angle)
    return _datum(plane['origin'], _unit([c * n[i] + sign * s * other[i] for i in range(3)], 'Angle plane'))


def op_plane_through_point(raw):
    return _datum(_point(raw['point']), _unit(raw['referencePlane']['normal'], 'Plane through point'))


def op_plane_on_face(raw):
    """A reference plane on a picked face: the point clicked and the face's normal there."""
    return _datum([_num(raw[k], k) for k in ('x', 'y', 'z')], _unit([_num(raw[k], k) for k in ('nx', 'ny', 'nz')], 'Plane on face'))


def op_plane_from_face(raw):
    """A reference plane on a flat face of a solid, the face named by a point on it (a Pick from the 3D view, as Press pull and Extrude to face
    name faces). The normal is the face's outward normal (flip = true turns it into the solid). The origin is the model origin projected onto
    the face's plane (origin "projected origin"), so sketch coordinates on a level face read like the world's, or the picked point itself
    (origin "picked point"). The sketch axes follow the rule every plane uses (sketch.plane_basis): u is level, the world Z axis crossed with the
    normal, and v = normal x u; on a face whose normal is straight up or down, u is +X."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    near = [list(_point(point, 'at')) for point in raw.get('at') or []]
    if len(near) != 1:
        raise ValueError('Name the face with one point on it (at): pick the face in the 3D view')
    faces = _select_faces(build_shape(spec_of(raw['solid'])), '', near, _facing_of(raw.get('at')))
    if len(faces) != 1:
        raise ValueError(f'The point names {len(faces)} faces; pick a point on one face')
    normal = _face_normal(faces[0])
    if normal is None:
        raise ValueError('That face is curved; a plane can sit only on a flat face. Pick a flat face, or use Plane through point with a normal')
    if str(raw.get('flip')).strip().lower() in ('true', 'yes', '1'):
        normal = tuple(-c for c in normal)
    location = BRepAdaptor_Surface(faces[0]).Plane().Location()
    on_face = (location.X(), location.Y(), location.Z())
    mode = str(raw.get('origin') or 'projected origin').strip().lower()
    if mode not in ('projected origin', 'picked point'):
        raise ValueError('origin must be "projected origin" or "picked point"')
    anchor = near[0] if mode == 'picked point' else [0.0, 0.0, 0.0]
    offset = sum((anchor[i] - on_face[i]) * normal[i] for i in range(3))
    return _datum([anchor[i] - offset * normal[i] for i in range(3)], normal)


def op_sketch(raw):
    from mtstudio.kernel.sketch import build
    from mtstudio.kernel import sketch_sizes
    raw, names = sketch_sizes.spread(raw)
    with sketch_sizes.named(names):
        return sketch_sizes.told(_op_sketch(raw, build), names)


def _op_sketch(raw, build):
    if raw.get('held'):
        from mtstudio.kernel.ops.sketch import held_still
        raw = held_still(raw)
    if raw.get('origin') or raw.get('horizontal') or raw.get('offset'):
        from mtstudio.kernel.sketch import framed
        raw = {**raw, 'plane': framed(raw['plane'], raw.get('origin'), raw.get('horizontal'), raw.get('offset'))}
    if any(raw.get(key) for key in ('references', 'sketches', 'curves', 'axes', 'marks')):
        from mtstudio.kernel.ops.sketch import op_reference_sketch
        made = op_reference_sketch(raw)
        made.pop('entities')
        return _with_points(made)
    return _with_points({**build(raw['plane'], raw['entities'], raw['dimensions'], raw.get('angles') or [], counts=raw.get('counts') or []), 'included': []})


def _with_points(made):
    """points: the points drawn on their own in the sketch (hole centres, pattern seats), in 3D in the order drawn, as Sketch points
    gives them; bound straight from the sketch (`HoleAtPoints at = grid.points`), as models wrote it (practice 3.7, 2026-12-10)."""
    plane = made.get('plane') or {}
    made['points'] = [{'coordinates': list(p), 'direction': list(plane.get('normal') or [0.0, 0.0, 1.0])} for p in plane.get('sketchPoints') or []]
    return made


def sketch_extrude(profile, plane, distance, naming=None):
    """Extrude a sketch's exact profile (true arcs and splines) along the plane normal. `naming`: the history name of its faces when it is
    not an extrude of its own (an extrude-cut's tool: cutExtrude, Round 4 PF-036)."""
    _closed_profile(profile, 'extrude')
    distance = _num(distance, 'distance')
    if abs(distance) <= TOLERANCE:
        raise ValueError('Extrusion requires a nonzero distance')
    normal = _unit(plane['normal'], 'Extrusion')
    return native_solid({'op': 'sketch_extrude', 'loops': profile['loops'], 'normal': profile['normal'], 'vector': [c * distance for c in normal],
                         **({'naming': naming} if naming else {})})


def _extrude_by(profile, plane, distance):
    """One-way extrusion of a profile (a sketch's exact profile or a polygon) along the plane normal by a signed distance."""
    if abs(distance) <= TOLERANCE:
        raise ValueError('Extrusion requires a nonzero distance')
    if 'loops' in profile:
        return sketch_extrude(profile, plane, distance)
    from mtstudio.kernel.geometry_extrusion import extrude_polygon
    return extrude_polygon(profile, plane, distance)


def op_extrude_to_plane(raw):
    """Extrude from the profile's plane up to another plane (the distance is worked out), plus an optional offset past it (negative stops short)."""
    n, m = _unit(raw['plane']['normal'], 'Extrusion'), _unit(raw['toPlane']['normal'], 'Target plane')
    along = sum(a * b for a, b in zip(n, m))
    if abs(along) < 1e-6:
        raise ValueError('The target plane is parallel to the extrusion direction, so the extrusion never reaches it. Choose a plane that crosses the direction.')
    origin, target = raw['plane'].get('origin') or [0.0, 0.0, 0.0], raw['toPlane'].get('origin') or [0.0, 0.0, 0.0]
    reach = sum((target[i] - origin[i]) * m[i] for i in range(3)) / along
    offset = _num(raw.get('offset', 0), 'offset')
    return _extrude_by(raw['profile'], raw['plane'], reach + (offset if reach >= 0 else -offset))


def op_extrude_two_sides(raw):
    """Extrude `distance` along the plane normal and `distance2` the other way: a different depth on each side of the profile's plane."""
    d1, d2 = _num(raw['distance'], 'distance'), _num(raw['distance2'], 'distance2')
    if d1 < 0 or d2 < 0:
        raise ValueError('Both distances are depths on their own side: use positive values (the second goes the other way)')
    if d1 + d2 <= TOLERANCE:
        raise ValueError('Extrusion requires a nonzero distance')
    solid = _extrude_by(raw['profile'], raw['plane'], d1 + d2)
    normal = _unit(raw['plane']['normal'], 'Extrusion')
    return _transformed(solid, kind='translate', vector=[-c * d2 for c in normal])


def op_extrude_symmetric(raw):
    """Extrude both ways from the profile's plane: `distance` is the whole thickness, centred on the plane (a divider or web that sits on a mid-plane)."""
    distance = _num(raw['distance'], 'distance')
    if abs(distance) <= TOLERANCE:
        raise ValueError('Extrusion requires a nonzero distance')
    if 'loops' in raw['profile']:
        solid = sketch_extrude(raw['profile'], raw['plane'], distance)
    else:
        from mtstudio.kernel.geometry_extrusion import extrude_polygon
        solid = extrude_polygon(raw['profile'], raw['plane'], distance)
    normal = _unit(raw['plane']['normal'], 'Extrusion')
    return _transformed(solid, kind='translate', vector=[-c * distance / 2 for c in normal])


def _routing(*names):
    return {name: 'inputs.' + name for name in names}


# operation -> (input contract, output contract, MT argument routing, implementation)
KERNEL = {
    'box': ({'corner': 'Point', 'sizeX': 'Length', 'sizeY': 'Length', 'sizeZ': 'Length'}, {'solid': 'Solid'},
            _routing('corner', 'sizeX', 'sizeY', 'sizeZ'), op_box,
            'Open CASCADE axis-aligned box from a corner and three positive sizes'),
    'cone': ({'axis': 'Line', 'radiusStart': 'Length', 'radiusEnd': 'Length'}, {'solid': 'Solid'},
             _routing('axis', 'radiusStart', 'radiusEnd'), op_cone,
             'Open CASCADE flat-capped cone / frustum along an axis; one radius may be zero'),
    'loftSolid': ({'profiles': 'List<Profile>'}, {'solid': 'Solid'}, _routing('profiles'), op_loft_solid,
                  'Open CASCADE solid through ordered circular sections: ruled sides, flat end caps'),
    'loftSketches': ({'profiles': 'List<ClosedProfile>', 'points': 'Integer'}, {'solid': 'Solid'}, _routing('profiles', 'points'), op_loft_sketches,
                     'Open CASCADE solid through outlines drawn in sketches: resampled to equal point counts, ruled sides, flat end caps'),
    'torus': ({'center': 'Point', 'nx': 'Real', 'ny': 'Real', 'nz': 'Real', 'majorRadius': 'Length', 'minorRadius': 'Length'},
              {'solid': 'Solid'},
              {'center': 'inputs.center', 'normal': '[inputs.nx, inputs.ny, inputs.nz]',
               'majorRadius': 'inputs.majorRadius', 'minorRadius': 'inputs.minorRadius'}, op_torus,
              'Open CASCADE true torus about a centre and axis direction'),
    'revolveProfile': ({'profile': 'ClosedProfile', 'axis': 'Line', 'angle': 'Angle'}, {'solid': 'Solid'},
                       _routing('profile', 'axis', 'angle'), op_revolve,
                       'Open CASCADE revolution of a planar polygon about an axis, up to 360 degrees'),
    'pipeAlongCurve': ({'path': 'Curve', 'radius': 'Length'}, {'solid': 'Solid'},
                       _routing('path', 'radius'), op_pipe,
                       'Open CASCADE circular sweep along a polyline with rounded corners and flat caps'),
    'roundedPolyline': ({'points': 'List<Point>', 'radius': 'Length'}, {'curve': 'Curve'}, _routing('points', 'radius'), op_rounded_polyline,
                        'Open CASCADE path: straight runs joined by tangent arcs of one radius at every corner'),
    'directedPoint': ({'x': 'Length', 'y': 'Length', 'z': 'Length', 'dx': 'Real', 'dy': 'Real', 'dz': 'Real'}, {'point': 'Point'},
                      _routing('x', 'y', 'z', 'dx', 'dy', 'dz'), op_directed_point,
                      'A point with a direction: where a face or edge was picked and which way it pointed there'),
    'sweepProfile': ({'profile': 'ClosedProfile', 'path': 'Curve', 'orientation': 'String', 'twist': 'Angle', 'wall': 'Length', 'endScale': 'Real', 'endTwist': 'Angle', 'guide': 'List<Curve>'}, {'solid': 'Solid'},
                     _routing('profile', 'path', 'orientation', 'twist', 'wall', 'endScale', 'endTwist', 'guide'), op_sweep,
                     'Open CASCADE sweep of a planar profile along a polyline or interpolated path, optionally hollow'),
    'coilSolid': ({'axis': 'Line', 'radius': 'Length', 'pitch': 'Length', 'turns': 'Real', 'wire': 'Length', 'section': 'String', 'hand': 'String'},
                  {'solid': 'Solid'}, _routing('axis', 'radius', 'pitch', 'turns', 'wire', 'section', 'hand'), op_coil,
                  'Open CASCADE helical coil (spring) about an axis with a round or square wire, right or left handed'),
    'deleteFaces': ({'solid': 'Solid', 'selector': 'String', 'at': 'List<Point>'}, {'solid': 'Solid'},
                    _routing('solid', 'selector', 'at'), op_delete_faces,
                    'Open CASCADE defeaturing: removes the selected faces and lets the neighbouring faces close the gap'),
    'pressPull': ({'solid': 'Solid', 'selector': 'String', 'at': 'List<Point>', 'distance': 'Length'}, {'solid': 'Solid'},
                  _routing('solid', 'selector', 'at', 'distance'), op_press_pull,
                  'Moves flat faces along their normals: positive adds material, negative removes it'),
    'draftFaces': ({'solid': 'Solid', 'selector': 'String', 'at': 'List<Point>', 'angle': 'Angle', 'neutral': 'Plane'}, {'solid': 'Solid'},
                   _routing('solid', 'selector', 'at', 'angle', 'neutral'), op_draft,
                   'Open CASCADE draft: tilts the selected faces by an angle about their line of contact with the neutral plane'),
    'extrudeToPlane': ({'profile': 'ClosedProfile', 'plane': 'Plane', 'toPlane': 'Plane', 'offset': 'Length'}, {'solid': 'Solid'}, _routing('profile', 'plane', 'toPlane', 'offset'), op_extrude_to_plane,
                       'Extrudes a closed profile from its plane up to another plane, plus an optional offset past it'),
    'extrudeTwoSides': ({'profile': 'ClosedProfile', 'plane': 'Plane', 'distance': 'Length', 'distance2': 'Length'}, {'solid': 'Solid'}, _routing('profile', 'plane', 'distance', 'distance2'), op_extrude_two_sides,
                        'Extrudes a closed profile a different distance on each side of its plane'),
    'extrudeDrafted': ({'profile': 'ClosedProfile', 'plane': 'Plane', 'distance': 'Length', 'angle': 'Angle'}, {'solid': 'Solid'}, _routing('profile', 'plane', 'distance', 'angle'),
                       lambda raw: __import__('mtstudio.kernel.geometry_extrude_options', fromlist=['x']).op_extrude_drafted(raw),
                       'Open CASCADE draft prism: extrudes a closed profile with side walls leaning by an angle (a mould or casting draft)'),
    'extrudeThin': ({'profile': 'ClosedProfile', 'plane': 'Plane', 'distance': 'Length', 'wall': 'Length'}, {'solid': 'Solid'}, _routing('profile', 'plane', 'distance', 'wall'),
                    lambda raw: __import__('mtstudio.kernel.geometry_extrude_options', fromlist=['x']).op_extrude_thin(raw),
                    'Extrudes a closed profile into a thin wall measured inward from its outline (an open tube or channel)'),
    'extrudeCut': ({'solid': 'Solid', 'profile': 'ClosedProfile', 'plane': 'Plane', 'distance': 'Length', 'direction': 'String', 'reverse': 'Boolean'}, {'solid': 'Solid'}, _routing('solid', 'profile', 'plane', 'distance', 'direction', 'reverse'),
                   lambda raw: __import__('mtstudio.kernel.geometry_extrude_options', fromlist=['x']).op_extrude_cut(raw),
                   'Cuts a profile into a solid to a depth, one way or both ways from the profile plane'),
    'revolveCut': ({'solid': 'Solid', 'profile': 'ClosedProfile', 'axis': 'Line', 'angle': 'Angle'}, {'solid': 'Solid'}, _routing('solid', 'profile', 'axis', 'angle'),
                   lambda raw: __import__('mtstudio.kernel.geometry_extrude_options', fromlist=['x']).op_revolve_cut(raw),
                   'Cuts the solid a profile sweeps out when it turns about an axis'),
    'extrudeCutThroughAll': ({'solid': 'Solid', 'profile': 'ClosedProfile', 'plane': 'Plane', 'direction': 'String'}, {'solid': 'Solid'}, _routing('solid', 'profile', 'plane', 'direction'),
                             lambda raw: __import__('mtstudio.kernel.geometry_extrude_options', fromlist=['x']).op_extrude_cut_through_all(raw),
                             'Cuts a profile out of a solid all the way through it, forward, backward or both ways from the profile plane'),
    'extrudeSymmetric': ({'profile': 'ClosedProfile', 'plane': 'Plane', 'distance': 'Length'}, {'solid': 'Solid'}, _routing('profile', 'plane', 'distance'), op_extrude_symmetric,
                         'Extrudes a closed profile half the distance each way from its plane: the distance is the whole thickness, centred on the plane'),
    'ribWall': ({'path': 'Curve', 'plane': 'Plane', 'thickness': 'Length', 'depth': 'Length'}, {'solid': 'Solid'},
                _routing('path', 'plane', 'thickness', 'depth'), op_rib,
                'A thin wall: an open path in a plane thickened with mitred corners and lifted along the plane normal'),
    'placeOnPath': ({'solid': 'Solid', 'path': 'Curve', 'index': 'Integer', 'count': 'Integer', 'spacing': 'Length', 'orientation': 'String'},
                    {'solid': 'Solid'}, _routing('solid', 'path', 'index', 'count', 'spacing', 'orientation'), op_place_on_path,
                    'Open CASCADE placement of copy index of count along a path: slid, and turned to follow the path'),
    'trimByPlane': ({'solid': 'Solid', 'plane': 'Plane', 'keep': 'String'}, {'solid': 'Solid'}, _routing('solid', 'plane', 'keep'), op_trim_by_plane,
                    'Open CASCADE: the part of a solid on one side of a plane (the side the plane normal points to is above)'),
    'booleanUnion': ({'target': 'Solid', 'tool': 'Solid', 'tools': 'List<Solid>', 'bodies': 'String'}, {'solid': 'Solid'}, _routing('target', 'tool', 'tools', 'bodies'),
                     _boolean('union'), 'Open CASCADE fuse of two or more solids into one (target, tool and any further tools), merging coplanar faces'),
    'booleanDifference': ({'target': 'Solid', 'tool': 'Solid', 'bodies': 'String'}, {'solid': 'Solid'}, _routing('target', 'tool', 'bodies'),
                          _boolean('difference'), 'Open CASCADE cut of tool from target; a cut that splits the target is refused, or kept as a multi-body part with bodies "keep all"'),
    'booleanIntersection': ({'target': 'Solid', 'tool': 'Solid'}, {'solid': 'Solid'}, _routing('target', 'tool'),
                            _boolean('intersection'), 'Open CASCADE common volume of two solids'),
    'filletEdges': ({'solid': 'Solid', 'radius': 'Length', 'selector': 'String', 'at': 'List<Point>', 'except': 'List<Point>', 'continuity': 'String', 'corner': 'String', 'tangentChain': 'Boolean', 'keepFeatures': 'List<Solid>', 'keepCuts': 'List<Solid>'}, {'solid': 'Solid'},
                    _routing('solid', 'radius', 'selector', 'at', 'except', 'continuity', 'corner', 'tangentChain', 'keepFeatures', 'keepCuts'),
                    _edges('fillet', 'radius'), 'Open CASCADE constant-radius fillet on selected edges'),
    'chamferEdges': ({'solid': 'Solid', 'distance': 'Length', 'selector': 'String', 'at': 'List<Point>', 'except': 'List<Point>'}, {'solid': 'Solid'},
                     _routing('solid', 'distance', 'selector', 'at', 'except'),
                     _edges('chamfer', 'distance'), 'Open CASCADE symmetric chamfer on selected edges'),
    'filletEdgesVariable': ({'solid': 'Solid', 'radius': 'Length', 'endRadius': 'Length', 'selector': 'String', 'at': 'List<Point>', 'except': 'List<Point>'}, {'solid': 'Solid'},
                            _routing('solid', 'radius', 'endRadius', 'selector', 'at', 'except'),
                            _edges('fillet', 'radius', second='endRadius'), 'Open CASCADE fillet whose radius changes from one end of each edge to the other'),
    'chamferEdgesTwoDistances': ({'solid': 'Solid', 'distance': 'Length', 'distance2': 'Length', 'selector': 'String', 'at': 'List<Point>', 'except': 'List<Point>'}, {'solid': 'Solid'},
                                 _routing('solid', 'distance', 'distance2', 'selector', 'at', 'except'),
                                 _edges('chamfer', 'distance', second='distance2'), 'Open CASCADE chamfer with a different distance on each face'),
    'chamferEdgesAngle': ({'solid': 'Solid', 'distance': 'Length', 'angle': 'Angle', 'selector': 'String', 'at': 'List<Point>', 'except': 'List<Point>'}, {'solid': 'Solid'},
                          _routing('solid', 'distance', 'angle', 'selector', 'at', 'except'),
                          _edges('chamfer', 'distance', angle='angle'), 'Open CASCADE chamfer given by a distance along one face and an angle'),
    'scaleSolid': ({'solid': 'Solid', 'factor': 'Real', 'factorX': 'Real', 'factorY': 'Real', 'factorZ': 'Real', 'about': 'List<Point>'}, {'solid': 'Solid'},
                   _routing('solid', 'factor', 'factorX', 'factorY', 'factorZ', 'about'),
                   lambda raw: __import__('mtstudio.kernel.geometry_scale_offset', fromlist=['x']).op_scale(raw),
                   'Open CASCADE scale of a solid, the same in every direction or by a factor along each axis, about a point'),
    'scaleSolids': ({'solids': 'List<Solid>', 'factor': 'Real', 'factorX': 'Real', 'factorY': 'Real', 'factorZ': 'Real', 'about': 'List<Point>'}, {'solids': 'List<Solid>'},
                    _routing('solids', 'factor', 'factorX', 'factorY', 'factorZ', 'about'),
                    lambda raw: __import__('mtstudio.kernel.geometry_scale_offset', fromlist=['x']).op_scale_solids(raw),
                    'Scale separate bodies about one shared point'),
    'repairSolid': ({'solid': 'Solid', 'tolerance': 'Length'}, {'solid': 'Solid'},
                    _routing('solid', 'tolerance'),
                    lambda raw: __import__('mtstudio.kernel.geometry_heal', fromlist=['x']).op_repair(raw),
                    'Open CASCADE shape repair: closes small gaps, fixes orientation and tolerances, merges slivers; a valid solid is left as it is'),
    'offsetSolid': ({'solid': 'Solid', 'distance': 'Length', 'corners': 'String'}, {'solid': 'Solid'},
                    _routing('solid', 'distance', 'corners'),
                    lambda raw: __import__('mtstudio.kernel.geometry_scale_offset', fromlist=['x']).op_offset(raw),
                    'Open CASCADE offset of every face of a solid outward (or inward when negative)'),
    'extrudeToFace': ({'solid': 'Solid', 'profile': 'ClosedProfile', 'plane': 'Plane', 'at': 'List<Point>'}, {'solid': 'Solid'},
                      _routing('solid', 'profile', 'plane', 'at'), lambda raw: __import__('mtstudio.kernel.geometry_upto', fromlist=['x']).op_up_to_face(raw, 'add'),
                      'Extrudes a profile from its plane up to a picked face of a solid (flat or curved)'),
    'cutToFace': ({'solid': 'Solid', 'profile': 'ClosedProfile', 'plane': 'Plane', 'at': 'List<Point>'}, {'solid': 'Solid'},
                  _routing('solid', 'profile', 'plane', 'at'), lambda raw: __import__('mtstudio.kernel.geometry_upto', fromlist=['x']).op_up_to_face(raw, 'cut'),
                  'Cuts a profile into a solid from its plane up to a picked face'),
    'extrudeUpToNext': ({'solid': 'Solid', 'profile': 'ClosedProfile', 'plane': 'Plane', 'reverse': 'Boolean'}, {'solid': 'Solid'},
                        _routing('solid', 'profile', 'plane', 'reverse'), lambda raw: __import__('mtstudio.kernel.geometry_upto', fromlist=['x']).op_up_to_next(raw, 'add'),
                        'Extrudes a profile along its plane normal until it meets the next face of a solid, and joins it to that solid'),
    'cutUpToNext': ({'solid': 'Solid', 'profile': 'ClosedProfile', 'plane': 'Plane', 'reverse': 'Boolean'}, {'solid': 'Solid'},
                    _routing('solid', 'profile', 'plane', 'reverse'), lambda raw: __import__('mtstudio.kernel.geometry_upto', fromlist=['x']).op_up_to_next(raw, 'cut'),
                    'Cuts a profile into a solid along its plane normal through the next run of material it meets'),
    'fillSurface': ({'boundary': 'List<Point>', 'through': 'List<Point>'}, {'surface': 'Surface'}, _routing('boundary', 'through'),
                    lambda raw: __import__('mtstudio.kernel.geometry_fill_section', fromlist=['x']).op_fill_surface(raw), 'Open CASCADE filling: a smooth surface across a closed boundary, pulled through optional points'),
    'extrudeSurface': ({'points': 'List<Point>', 'dx': 'Real', 'dy': 'Real', 'dz': 'Real', 'length': 'Length', 'curve': 'Curve', 'extent': 'String', 'length2': 'Length',
                        'startOffset': 'Length', 'directionFrom': 'String', 'plane': 'Plane', 'axis': 'Line', 'axisSolid': 'Solid', 'axisAt': 'List<Point>',
                        'reverse': 'Boolean'}, {'surface': 'Surface'},
                       _routing('points', 'dx', 'dy', 'dz', 'length', 'curve', 'extent', 'length2', 'startOffset', 'directionFrom', 'plane', 'axis', 'axisSolid',
                                'axisAt', 'reverse'),
                       lambda raw: __import__('mtstudio.kernel.geometry_extrude_surface', fromlist=['x']).op_extrude_surface(raw), 'A surface: a spline through points swept along a direction'),
    'thickenSurface': ({'surface': 'Surface', 'thickness': 'Length', 'side': 'String', 'dx': 'Real', 'dy': 'Real', 'dz': 'Real', 'more': 'List<Surface>', 'at': 'List<Point>', 'thicknesses': 'List<Length>'}, {'solid': 'Solid'},
                       _routing('surface', 'thickness', 'side', 'dx', 'dy', 'dz', 'more', 'at', 'thicknesses'),
                       lambda raw: __import__('mtstudio.kernel.geometry_thicken', fromlist=['x']).op_thicken_surface(raw), 'A solid from a surface: it is moved along its normal, against it, or half each way by the thickness'),
    'sectionCurve': ({'solid': 'Solid', 'plane': 'Plane'}, {'curve': 'Curve', 'length': 'Length', 'loops': 'Integer'}, _routing('solid', 'plane'),
                     lambda raw: __import__('mtstudio.kernel.geometry_section_curves', fromlist=['x']).op_section_curve(raw), 'Open CASCADE section: the exact line a plane cuts on a solid, its length and how many loops'),
    'intersectionCurve': ({'solidA': 'Solid', 'solidB': 'Solid'}, {'curve': 'Curve', 'length': 'Length', 'loops': 'Integer'}, _routing('solidA', 'solidB'),
                          lambda raw: __import__('mtstudio.kernel.geometry_section_curves', fromlist=['x']).op_intersection_curve(raw), 'Open CASCADE section of two solids: the exact line where their skins meet or cross (a weld line)'),
    'tubeCentreLine': ({'solid': 'Solid'}, {'curve': 'Curve', 'length': 'Length', 'corners': 'List<Point>', 'bendRadius': 'Length', 'bends': 'Integer', 'diameter': 'Length', 'wall': 'Length'},
                       _routing('solid'), lambda raw: __import__('mtstudio.kernel.geometry_centreline', fromlist=['x']).op_tube_centre_line(raw),
                       'Open CASCADE middle path: the centre line of a tube or bar between its end faces, with its corner points, bend radius, diameter and wall'),
    'sectionSolid': ({'solid': 'Solid', 'plane': 'Plane'}, {'surface': 'Surface'}, _routing('solid', 'plane'),
                     lambda raw: __import__('mtstudio.kernel.geometry_fill_section', fromlist=['x']).op_section(raw), 'The face a plane cuts out of a solid'),
    'shellSolid': ({'solid': 'Solid', 'thickness': 'Length', 'open': 'String'}, {'solid': 'Solid'},
                   _routing('solid', 'thickness', 'open'), op_shell,
                   'Open CASCADE inward shell to a wall thickness, opening the top or bottom face'),
    'sheetMetalFlange': ({'origin': 'Point', 'thickness': 'Length', 'bendRadius': 'Length', 'baseLength': 'Length',
                          'flangeHeight': 'Length', 'width': 'Length'}, {'solid': 'Solid'},
                         _routing('origin', 'thickness', 'bendRadius', 'baseLength', 'flangeHeight', 'width'), op_flange,
                         'Bent sheet-metal part: base leg, cylindrical bend and upright flange'),
    'sheetBase': ({'profile': 'ClosedProfile', 'plane': 'Plane', 'thickness': 'Length', 'bendRadius': 'Length', 'kFactor': 'Real', 'rule': 'String',
                   'bendMethod': 'String', 'bendValue': 'Length', 'bendTable': 'String'},
                  {'solid': 'Solid'}, _routing('profile', 'plane', 'thickness', 'bendRadius', 'kFactor', 'rule', 'bendMethod', 'bendValue', 'bendTable'), op_sheet_base,
                  'Sheet-metal base flange: a closed profile thickened along its plane normal, carrying the sheet rules'),
    'edgeFlange': ({'sheet': 'Solid', 'at': 'List<Point>', 'length': 'Length', 'angle': 'Angle', 'bendRadius': 'Length',
                    'startInset': 'Length', 'endInset': 'Length', 'relief': 'String', 'reliefWidth': 'Length', 'reliefDepth': 'Length',
                    'corner': 'String', 'cornerGap': 'Length', 'lengthFrom': 'String', 'position': 'String', 'flip': 'Boolean', 'setBack': 'Length',
                    'startTaper': 'Angle', 'endTaper': 'Angle', 'outline': 'List<Point>', 'bendTable': 'String', 'kFactor': 'Real', 'reliefRatio': 'Real',
                    'lengths': 'List<Length>', 'upTo': 'Point'}, {'solid': 'Solid'},
                   _routing('sheet', 'at', 'length', 'angle', 'bendRadius', 'startInset', 'endInset', 'relief', 'reliefWidth', 'reliefDepth',
                            'corner', 'cornerGap', 'lengthFrom', 'position', 'flip', 'setBack', 'startTaper', 'endTaper', 'outline', 'bendTable', 'kFactor',
                            'reliefRatio', 'lengths', 'upTo'), op_edge_flange,
                   'Sheet-metal edge flange: a true bend and a flat flange on each sheet edge nearest a point'),
    'sheetHem': ({'sheet': 'Solid', 'at': 'List<Point>', 'length': 'Length', 'gap': 'Length', 'startInset': 'Length', 'endInset': 'Length',
                  'relief': 'String', 'reliefWidth': 'Length', 'reliefDepth': 'Length', 'style': 'String', 'radius': 'Length', 'rollAngle': 'Angle', 'bendTable': 'String',
                  'kFactor': 'Real', 'reliefRatio': 'Real', 'flip': 'Boolean', 'position': 'String', 'cornerGap': 'Length'},
                 {'solid': 'Solid'}, _routing('sheet', 'at', 'length', 'gap', 'startInset', 'endInset', 'relief', 'reliefWidth', 'reliefDepth', 'style',
                                              'radius', 'rollAngle', 'bendTable', 'kFactor', 'reliefRatio', 'flip', 'position', 'cornerGap'), op_sheet_hem,
                 'Sheet-metal hem: the edge folded right back over the sheet with a gap'),
    'sheetUnfold': ({'sheet': 'Solid'}, {'solid': 'Solid'}, _routing('sheet'), op_sheet_unfold,
                    'Sheet-metal flat pattern: the base with every flange laid flat, bends taking their K-factor allowance'),
    'frameMember': ({'paths': 'List<Line>', 'index': 'Integer', 'profile': 'String', 'size': 'String', 'width': 'Length', 'height': 'Length', 'wall': 'Length',
                     'flange': 'Length', 'rotation': 'Angle', 'corner': 'String', 'tee': 'String', 'gap': 'Length', 'stockLength': 'Length', 'kerf': 'Length',
                     'material': 'String', 'anchor': 'String', 'mirror': 'String', 'corners': 'List<String>'}, {'solid': 'Solid'},
                    _routing('paths', 'index', 'profile', 'size', 'width', 'height', 'wall', 'flange', 'rotation', 'corner', 'tee', 'gap', 'stockLength', 'kerf', 'material',
                             'anchor', 'mirror', 'corners'),
                    op_structural_members,
                    'Weldment member index of a frame: a standard or custom profile along that line, mitred or butted where ends meet, stopped at or coped to the member it tees into'),
    'endCap': ({'solid': 'Solid', 'at': 'Point', 'thickness': 'Length', 'direction': 'String', 'offset': 'Length', 'inset': 'Length', 'chamfer': 'Length',
                'offsetRatio': 'Real'}, {'solid': 'Solid'}, _routing('solid', 'at', 'thickness', 'direction', 'offset', 'inset', 'chamfer', 'offsetRatio'), op_end_cap,
               'Weldment end cap: a plate of the outline of the face nearest a point, closing the end of a member'),
    'gusset': ({'corner': 'Point', 'alongA': 'Point', 'alongB': 'Point', 'thickness': 'Length', 'clip': 'Length', 'material': 'String'}, {'solid': 'Solid'},
               _routing('corner', 'alongA', 'alongB', 'thickness', 'clip', 'material'), op_gusset,
               'Weldment gusset: a triangular plate through a corner point and a point out along each member'),
    'gussetAtFaces': ({'solid': 'Solid', 'faceA': 'Point', 'faceB': 'Point', 'other': 'Solid', 'legA': 'Length', 'legB': 'Length', 'thickness': 'Length', 'clip': 'Length', 'material': 'String'}, {'solid': 'Solid'},
                      _routing('solid', 'faceA', 'faceB', 'other', 'legA', 'legB', 'thickness', 'clip', 'material'), op_gusset_at_faces,
                      'Weldment gusset placed by a click on each of the two faces it joins and the length of each leg'),
    'basePlate': ({'solid': 'Solid', 'at': 'Point', 'thickness': 'Length', 'overhang': 'Length', 'holeDiameter': 'Length', 'holeInset': 'Length'}, {'solid': 'Solid'},
                  _routing('solid', 'at', 'thickness', 'overhang', 'holeDiameter', 'holeInset'), op_base_plate,
                  'Weldment base plate: a plate wider than a member end, with a bolt hole in each corner'),
    'weldBead': ({'path': 'Line', 'sideA': 'Point', 'sideB': 'Point', 'size': 'Length', 'segment': 'Length', 'offset': 'Length', 'process': 'String', 'material': 'String'},
                 {'solid': 'Solid'}, _routing('path', 'sideA', 'sideB', 'size', 'segment', 'offset', 'process', 'material'), op_weld_bead,
                 'Fillet weld bead: a triangular section run along a line in the corner between two surfaces'),
    'weldBeadAtFaces': ({'solid': 'Solid', 'faceA': 'Point', 'faceB': 'Point', 'other': 'Solid', 'seam': 'Point', 'avoid': 'List<Solid>', 'alwaysStop': 'Boolean', 'size': 'Length', 'process': 'String', 'material': 'String'}, {'solid': 'Solid'},
                        _routing('solid', 'faceA', 'faceB', 'other', 'seam', 'avoid', 'alwaysStop', 'size', 'process', 'material'), op_weld_bead_at_faces,
                        'Fillet weld bead placed by a click on each of the two faces it joins (along the seam the faces share) or on the seam edge (along that edge), stopping at bodies in avoid'),
    'intermittentWeldAtFaces': ({'solid': 'Solid', 'faceA': 'Point', 'faceB': 'Point', 'other': 'Solid', 'seam': 'Point', 'avoid': 'List<Solid>', 'alwaysStop': 'Boolean', 'size': 'Length', 'segment': 'Length',
                                 'pitch': 'Length', 'count': 'Integer', 'process': 'String', 'material': 'String'}, {'beads': 'List<Solid>'},
                                _routing('solid', 'faceA', 'faceB', 'other', 'seam', 'avoid', 'alwaysStop', 'size', 'segment', 'pitch', 'count', 'process', 'material'), op_intermittent_weld_at_faces,
                                'Intermittent fillet weld placed by a click on each of the two faces it joins (or on the seam edge): beads of one length at a pitch, centred on the seam, none inside bodies in avoid'),
    'weldAtContact': ({'solidA': 'Solid', 'solidB': 'Solid', 'size': 'Length', 'index': 'Integer', 'avoid': 'List<Solid>', 'process': 'String', 'material': 'String'},
                      {'solid': 'Solid', 'count': 'Integer'}, _routing('solidA', 'solidB', 'size', 'index', 'avoid', 'process', 'material'), op_weld_at_contact,
                      'Fillet weld laid where two solids touch face to face: the bead along one free edge of the contact, and how many free edges there are'),
    'sheetJog': ({'sheet': 'Solid', 'at': 'List<Point>', 'height': 'Length', 'length': 'Length', 'bendRadius': 'Length', 'startInset': 'Length', 'endInset': 'Length',
                  'bendTable': 'String', 'kFactor': 'Real', 'angle': 'Angle', 'position': 'String'}, {'solid': 'Solid'},
                 _routing('sheet', 'at', 'height', 'length', 'bendRadius', 'startInset', 'endInset', 'bendTable', 'kFactor', 'angle', 'position'), _sheet_feature('jog'),
                 'Sheet-metal jog: the sheet steps up by a flange and runs on flat, two chained bends turning opposite ways'),
    'sheetPath': ({'points': 'List<Point>', 'width': 'Length', 'thickness': 'Length', 'bendRadius': 'Length', 'kFactor': 'Real', 'rule': 'String'}, {'solid': 'Solid'},
                  _routing('points', 'width', 'thickness', 'bendRadius', 'kFactor', 'rule'), _sheet_feature('path_flange'),
                  'Sheet-metal path flange: a strip along a polyline with a bend at every corner, built as a base flange and chained edge flanges'),
    'sheetFold': ({'sheet': 'Solid', 'path': 'Line', 'hold': 'Point', 'angle': 'Angle', 'bendRadius': 'Length', 'direction': 'String', 'linePosition': 'String'},
                  {'solid': 'Solid'}, _routing('sheet', 'path', 'hold', 'angle', 'bendRadius', 'direction', 'linePosition'), _sheet_feature('fold'),
                  'Sheet-metal sketched bend: a rectangular base sheet folded along a line, the flat length kept'),
    'sheetConvert': ({'solid': 'Solid', 'bendRadius': 'Length', 'kFactor': 'Real'}, {'solid': 'Solid'}, _routing('solid', 'bendRadius', 'kFactor'), _sheet_feature('convert'),
                     'Convert a flat plate of one thickness into a sheet-metal part'),
    'sheetRip': ({'sheet': 'Solid', 'at': 'List<Point>', 'path': 'Line', 'width': 'Length'}, {'solid': 'Solid'}, _routing('sheet', 'at', 'path', 'width'), _sheet_feature('rip'),
                 'Sheet-metal rip: a slit through the base flange along a line or along each clicked edge, so the part can unfold'),
    'sheetVent': ({'sheet': 'Solid', 'at': 'Point', 'rows': 'Integer', 'columns': 'Integer', 'pitchU': 'Length', 'pitchV': 'Length', 'slotLength': 'Length',
                   'slotWidth': 'Length', 'shape': 'String', 'angle': 'Angle', 'outline': 'List<Point>', 'margin': 'Length', 'fill': 'Boolean'}, {'solid': 'Solid'},
                  _routing('sheet', 'at', 'rows', 'columns', 'pitchU', 'pitchV', 'slotLength', 'slotWidth', 'shape', 'angle', 'outline', 'margin', 'fill'),
                  _sheet_feature('vent'),
                  'Sheet-metal vent: a grid of slots, rectangles or round holes through the base flange'),
    'sheetCorner': ({'sheet': 'Solid', 'at': 'List<Point>', 'size': 'Length', 'kind': 'String'}, {'solid': 'Solid'}, _routing('sheet', 'at', 'size', 'kind'),
                    lambda raw: __import__('mtstudio.kernel.geometry_sheet_corners', fromlist=['x']).op_sheet_corner(raw),
                    'Sheet-metal corner break: base-flange corners rounded or chamfered in the sheet plane with the exact Open CASCADE 2D fillet (ChFi2d)'),
    'sheetSlot': ({'sheet': 'Solid', 'at': 'Point', 'slotLength': 'Length', 'slotWidth': 'Length', 'shape': 'String', 'angle': 'Angle'}, {'solid': 'Solid'},
                  _routing('sheet', 'at', 'slotLength', 'slotWidth', 'shape', 'angle'), _sheet_feature('slot'),
                  'Sheet-metal slot: one slot, rectangle or round hole through the base flange'),
    'sheetTab': ({'sheet': 'Solid', 'at': 'Point', 'width': 'Length', 'length': 'Length'}, {'solid': 'Solid'}, _routing('sheet', 'at', 'width', 'length'),
                 _sheet_feature('tab'), 'Sheet-metal tab: a rectangular tab standing out of the sheet edge nearest a point, in the sheet plane'),
    'sheetDimple': ({'sheet': 'Solid', 'at': 'Point', 'diameter': 'Length', 'height': 'Length', 'topDiameter': 'Length'}, {'solid': 'Solid'},
                    _routing('sheet', 'at', 'diameter', 'height', 'topDiameter'), _sheet_form('dimple'),
                    'Sheet-metal dimple: a conical cup pressed out of the base flange; the blank has no hole'),
    'sheetBead': ({'sheet': 'Solid', 'path': 'Line', 'height': 'Length', 'radius': 'Length'}, {'solid': 'Solid'},
                  _routing('sheet', 'path', 'height', 'radius'), _sheet_form('bead'),
                  'Sheet-metal bead: a half-round ridge pressed along a line in the base flange; the blank is flat'),
    'sheetLouver': ({'sheet': 'Solid', 'at': 'Point', 'length': 'Length', 'width': 'Length', 'angle': 'Angle', 'slit': 'Length', 'rotation': 'Angle'}, {'solid': 'Solid'},
                    _routing('sheet', 'at', 'length', 'width', 'angle', 'slit', 'rotation'), _sheet_form('louver'),
                    'Sheet-metal louver: an opening with a tab hinged along one side and lifted; the blank has a U-shaped slit'),
    'holeWizard': ({'solid': 'Solid', 'at': 'Point', 'size': 'String', 'kind': 'String', 'fit': 'String', 'depth': 'Length', 'diameter': 'Length', 'point': 'String', 'spot': 'String', 'plated': 'String', 'slotLength': 'Length', 'slotAngle': 'Angle'}, {'solid': 'Solid'},
                   _routing('solid', 'at', 'size', 'kind', 'fit', 'depth', 'diameter', 'point', 'spot', 'plated', 'slotLength', 'slotAngle'), _hardware('hole_wizard'),
                   'Hole wizard: a simple, counterbore, countersink or tapped metric hole into the face nearest a point, along its normal'),
    'fastenerPart': ({'part': 'String', 'size': 'String', 'length': 'Length', 'grip': 'Length', 'axis': 'Line', 'material': 'String', 'detail': 'String', 'pitch': 'String',
                      'clamped': 'List<Solid>'}, {'solid': 'Solid'},
                     _routing('part', 'size', 'length', 'grip', 'axis', 'material', 'detail', 'pitch', 'clamped'), _hardware('fastener_part'),
                     'ISO metric screw, bolt, nut or washer along an axis line, or the parts of a bolted stack of a given grip'),
    'customFrameMember': ({'paths': 'List<Line>', 'index': 'Integer', 'section': 'ClosedProfile', 'name': 'String', 'rotation': 'Angle', 'corner': 'String', 'tee': 'String',
                           'gap': 'Length', 'stockLength': 'Length', 'kerf': 'Length', 'material': 'String', 'anchor': 'String', 'mirror': 'String',
                           'corners': 'List<String>'}, {'solid': 'Solid'},
                          _routing('paths', 'index', 'section', 'name', 'rotation', 'corner', 'tee', 'gap', 'stockLength', 'kerf', 'material', 'anchor', 'mirror', 'corners'),
                          op_structural_members,
                          'Weldment member index of a frame whose section is a drawn closed profile, swept along each line and joined like the standard sections'),
    'mateFaces': ({'solid': 'Solid', 'fromPoint': 'Point', 'parent': 'Solid', 'toPoint': 'Point', 'kind': 'String', 'offset': 'Length', 'angle': 'Angle'}, {'solid': 'Solid'},
                  _routing('solid', 'fromPoint', 'parent', 'toPoint', 'kind', 'offset', 'angle'), _assembly_fn('mate_faces'),
                  'Mate two flat faces picked by a point on each: against each other or flush, with a gap and a spin'),
    'asBuiltJoint': ({'solid': 'Solid', 'axis': 'Line', 'kind': 'String', 'angle': 'Angle', 'angleMin': 'Angle', 'angleMax': 'Angle', 'offset': 'Length', 'offsetMin': 'Length',
                      'offsetMax': 'Length'}, {'solid': 'Solid'},
                     _routing('solid', 'axis', 'kind', 'angle', 'angleMin', 'angleMax', 'offset', 'offsetMin', 'offsetMax'), _assembly_fn('as_built'),
                     'As-built joint: a part where it is drawn, free to turn about or slide along an axis line within limits'),
    'trimExtendMember': ({'member': 'Solid', 'plane': 'Plane', 'end': 'String', 'body': 'Solid'}, {'solid': 'Solid'}, _routing('member', 'plane', 'end', 'body'), op_trim_extend_member,
                         'Weldment member whose chosen end is run on or cut back to meet a plane exactly'),
    'bentTube': ({'points': 'List<Point>', 'diameter': 'Length', 'wall': 'Length', 'radius': 'Length', 'material': 'String'}, {'solid': 'Solid'},
                 _routing('points', 'diameter', 'wall', 'radius', 'material'), op_bent_tube,
                 'Round tube along a polyline with a bend of one radius at each corner; carries the tube bender data (length, rotation, angle)'),
    'sheetFromDxf': ({'path': 'String', 'plane': 'Plane', 'scale': 'Real', 'thickness': 'Length', 'bendRadius': 'Length', 'kFactor': 'Real', 'rule': 'String'}, {'solid': 'Solid'},
                     _routing('path', 'plane', 'scale', 'thickness', 'bendRadius', 'kFactor', 'rule'), op_sheet_from_dxf,
                     'Sheet-metal base flange from a DXF drawing in the library: the largest loop is the outline, the others are holes'),
    'threadedRod': ({'axis': 'Line', 'size': 'String', 'pitch': 'String', 'length': 'Length', 'tolerance': 'String', 'hand': 'String', 'detail': 'String', 'material': 'String'}, {'solid': 'Solid'},
                    _routing('axis', 'size', 'pitch', 'length', 'tolerance', 'hand', 'detail', 'material'), op_threaded_rod,
                    'ISO metric threaded rod along an axis line: cosmetic (minor diameter) or a modeled helical thread'),
    'tappedHole': ({'solid': 'Solid', 'at': 'Point', 'size': 'String', 'pitch': 'String', 'depth': 'Length', 'tolerance': 'String', 'hand': 'String', 'detail': 'String', 'point': 'String', 'spot': 'String'}, {'solid': 'Solid'},
                   _routing('solid', 'at', 'size', 'pitch', 'depth', 'tolerance', 'hand', 'detail', 'point', 'spot'), op_tapped_hole,
                   'ISO metric threaded hole in the face nearest a point: tap-drill bore, plus a modeled helical groove when asked'),
    'holeSeries': ({'solid': 'Solid', 'at': 'List<Point>', 'size': 'String', 'kind': 'String', 'fit': 'String', 'depth': 'Length', 'diameter': 'Length', 'point': 'String', 'spot': 'String', 'plated': 'String', 'slotLength': 'Length', 'slotAngle': 'Angle'}, {'solid': 'Solid'},
                   _routing('solid', 'at', 'size', 'kind', 'fit', 'depth', 'diameter', 'point', 'spot', 'plated', 'slotLength', 'slotAngle'), _hardware('hole_series'),
                   'The same standard hole at every listed point of a solid, in one module'),
    'tappedHoleSeries': ({'solid': 'Solid', 'at': 'List<Point>', 'size': 'String', 'pitch': 'String', 'depth': 'Length', 'tolerance': 'String', 'hand': 'String', 'detail': 'String', 'point': 'String', 'spot': 'String'}, {'solid': 'Solid'},
                         _routing('solid', 'at', 'size', 'pitch', 'depth', 'tolerance', 'hand', 'detail', 'point', 'spot'), lambda raw: __import__('mtstudio.kernel.geometry_thread', fromlist=['x']).tapped_hole_series(raw),
                         'The same ISO threaded hole at every listed point of a solid, in one module'),
    'surfaceDecal': ({'solid': 'Solid', 'at': 'Point', 'artwork': 'String', 'width': 'Length', 'height': 'Length', 'rotation': 'Angle', 'opacity': 'Real', 'color': 'String'}, {'solid': 'Solid'},
                     _routing('solid', 'at', 'artwork', 'width', 'height', 'rotation', 'opacity', 'color'), op_decal,
                     'Printed artwork (text or a library image) on the face nearest a point: a record on the part, not geometry'),
    'portAt': ({'solid': 'Solid', 'at': 'Point', 'name': 'String', 'size': 'Length', 'kind': 'String', 'standard': 'String', 'stubLength': 'Length'}, {'solid': 'Solid'},
               _routing('solid', 'at', 'name', 'size', 'kind', 'standard', 'stubLength'), op_port_at,
               'A connection point on a part: where, which way a pipe or cable leaves, its size, kind and stub; moves with the part'),
    'portIn': ({'solid': 'Solid', 'name': 'String'}, {'port': 'Port', 'size': 'Length', 'stub': 'Length'}, _routing('solid', 'name'), op_port_in,
               'Read a named port of a part: a Port with its position, direction, size, kind and stub length'),
    'portValue': ({'at': 'Point', 'name': 'String', 'size': 'Length', 'kind': 'String', 'standard': 'String', 'stubLength': 'Length'}, {'port': 'Port'}, _routing('at', 'name', 'size', 'kind', 'standard', 'stubLength'), op_port_value,
                  'A port as a value: a point with the direction a pipe or cable leaves in, its size, kind and standard'),
    'pipeRoute': ({'startPort': 'Port', 'endPort': 'Port', 'via': 'List<Point>', 'radius': 'Length', 'startStub': 'Length', 'endStub': 'Length', 'standard': 'String', 'size': 'String'},
                  {'curve': 'Curve', 'route': 'Route', 'length': 'Length', 'bendCount': 'Integer', 'minBendRadius': 'Length', 'endGap': 'Length', 'radius': 'Length'},
                  _routing('startPort', 'endPort', 'via', 'radius', 'startStub', 'endStub', 'standard', 'size'), lambda raw: __import__('mtstudio.kernel.geometry_pipes', fromlist=['x']).pipe_route(raw),
                  'The route between two ports through waypoints: leaves along the first port, arrives along the second, with its length, bends and end gap'),
    'cableTravel': ({'routeA': 'Route', 'routeB': 'Route', 'cableType': 'String', 'motion': 'String', 'outsideDiameter': 'Length', 'slack': 'Length', 'label': 'String', 'color': 'String', 'material': 'String'},
                    {'solid': 'Solid', 'needed': 'Length', 'lengthA': 'Length', 'lengthB': 'Length', 'takeUp': 'Length'},
                    _routing('routeA', 'routeB', 'cableType', 'motion', 'outsideDiameter', 'slack', 'label', 'color', 'material'), lambda raw: __import__('mtstudio.kernel.geometry_pipes', fromlist=['x']).cable_travel(raw),
                    'A cable across a joint: the same route at two poses, cut to the longer length plus a movement allowance, with the bend radius checked at both'),
    'cursorAt': ({'port': 'Port'}, {'cursor': 'Cursor'}, _routing('port'), lambda raw: __import__('mtstudio.kernel.geometry_cursor', fromlist=['x']).cursor_at(raw),
                 'A cursor on a port, facing the way a run leaves it, to walk a route step by step'),
    'cursorGo': ({'cursor': 'Cursor', 'distance': 'Length'}, {'cursor': 'Cursor'}, _routing('cursor', 'distance'), lambda raw: __import__('mtstudio.kernel.geometry_cursor', fromlist=['x']).cursor_go(raw),
                 'The cursor moved forward along its direction: the new position is a corner of the route'),
    'cursorTurn': ({'cursor': 'Cursor', 'turn': 'String', 'angle': 'Angle'}, {'cursor': 'Cursor'}, _routing('cursor', 'turn', 'angle'), lambda raw: __import__('mtstudio.kernel.geometry_cursor', fromlist=['x']).cursor_turn(raw),
                   'The cursor turned left, right, up or down by an angle'),
    'cursorRoute': ({'cursor': 'Cursor', 'endPort': 'Port', 'radius': 'Length', 'startStub': 'Length', 'endStub': 'Length', 'standard': 'String', 'size': 'String'},
                    {'curve': 'Curve', 'route': 'Route', 'length': 'Length', 'bendCount': 'Integer', 'minBendRadius': 'Length', 'endGap': 'Length', 'radius': 'Length'},
                    _routing('cursor', 'endPort', 'radius', 'startStub', 'endStub', 'standard', 'size'), lambda raw: __import__('mtstudio.kernel.geometry_cursor', fromlist=['x']).cursor_route(raw),
                    'The route a cursor walked, ending on a port, with the length, bends and end gap'),
    'pipeClose': ({'startPort': 'Port', 'endPort': 'Port', 'radius': 'Length', 'startStub': 'Length', 'endStub': 'Length', 'standard': 'String', 'size': 'String'},
                  {'curve': 'Curve', 'route': 'Route', 'length': 'Length', 'bendCount': 'Integer', 'minBendRadius': 'Length', 'endGap': 'Length', 'radius': 'Length', 'jog': 'Length'},
                  _routing('startPort', 'endPort', 'radius', 'startStub', 'endStub', 'standard', 'size'), lambda raw: __import__('mtstudio.kernel.geometry_pipes', fromlist=['x']).pipe_close(raw),
                  'The route that closes onto a port: the joggle along the common perpendicular of the two port lines, with the length of the cross leg'),
    'pipeRun': ({'route': 'Curve', 'outsideDiameter': 'Length', 'wall': 'Length', 'radius': 'Length', 'radii': 'List<Length>', 'material': 'String', 'line': 'String', 'kind': 'String',
                 'minBendRadius': 'Length', 'minStraightRatio': 'Real', 'clampLength': 'Length', 'standard': 'String', 'size': 'String'}, {'solid': 'Solid'},
                _routing('route', 'outsideDiameter', 'wall', 'radius', 'radii', 'material', 'line', 'kind', 'minBendRadius', 'minStraightRatio', 'clampLength', 'standard', 'size'), lambda raw: __import__('mtstudio.kernel.geometry_pipes', fromlist=['x']).pipe_run(raw),
                'A tube or pipe along a route: hollow wall, true circular bends (a radius per corner), bender data and the run record for the route check'),
    'cableRun': ({'route': 'Curve', 'cableType': 'String', 'motion': 'String', 'outsideDiameter': 'Length', 'radius': 'Length', 'slack': 'Length', 'label': 'String', 'color': 'String', 'material': 'String'},
                 {'solid': 'Solid'}, _routing('route', 'cableType', 'motion', 'outsideDiameter', 'radius', 'slack', 'label', 'color', 'material'), lambda raw: __import__('mtstudio.kernel.geometry_pipes', fromlist=['x']).cable_run(raw),
                 'A cable along a route: its type sets the diameter and the minimum bend radius (static or dynamic), colour and mass per metre'),
    'pipePiece': ({'route': 'Curve', 'piece': 'String', 'index': 'Integer', 'outsideDiameter': 'Length', 'wall': 'Length', 'radius': 'Length', 'material': 'String', 'line': 'String',
                  'minBendRadius': 'Length', 'standard': 'String', 'size': 'String'}, {'solid': 'Solid'},
                 _routing('route', 'piece', 'index', 'outsideDiameter', 'wall', 'radius', 'material', 'line', 'minBendRadius', 'standard', 'size'), lambda raw: __import__('mtstudio.kernel.geometry_pipefit', fromlist=['x']).pipe_piece(raw),
                 'One straight or one bend (elbow) of a fitted route, cut node to node less the fittings take-out'),
    'pipeTee': ({'at': 'Point', 'headerDx': 'Real', 'headerDy': 'Real', 'headerDz': 'Real', 'branchDx': 'Real', 'branchDy': 'Real', 'branchDz': 'Real', 'outsideDiameter': 'Length',
                'wall': 'Length', 'branchDiameter': 'Length', 'branchWall': 'Length', 'headerLength': 'Length', 'branchLength': 'Length', 'material': 'String',
                'header': 'List<Solid>'}, {'solid': 'Solid', 'header': 'List<Solid>'},
               _routing('at', 'headerDx', 'headerDy', 'headerDz', 'branchDx', 'branchDy', 'branchDz', 'outsideDiameter', 'wall', 'branchDiameter', 'branchWall', 'headerLength', 'branchLength', 'material', 'header'), lambda raw: __import__('mtstudio.kernel.geometry_pipefit', fromlist=['x']).pipe_tee(raw),
               'A tee on a header with a branch of its own size, with a port at each of its three ends'),
    'harnessSegment': ({'nodes': 'List<Point>', 'nodeNames': 'List<String>', 'segments': 'List<String>', 'wires': 'List<String>', 'index': 'Integer', 'slack': 'Length', 'covering': 'String', 'name': 'String', 'boardAngles': 'List<String>', 'connectors': 'List<String>'},
                       {'solid': 'Solid'}, _routing('nodes', 'nodeNames', 'segments', 'wires', 'index', 'slack', 'covering', 'name', 'boardAngles', 'connectors'),
                       lambda raw: __import__('mtstudio.kernel.geometry_harness', fromlist=['x']).harness_segment(raw),
                       'One segment of a wiring harness written as nodes, segments and wires: a bundle of the packed diameter, with the whole harness as its record'),
    'splineCable': ({'startPort': 'Port', 'endPort': 'Port', 'via': 'List<Point>', 'cableType': 'String', 'motion': 'String', 'outsideDiameter': 'Length', 'startStub': 'Length', 'endStub': 'Length',
                    'slack': 'Length', 'label': 'String', 'color': 'String', 'material': 'String'}, {'solid': 'Solid', 'length': 'Length', 'tightestRadius': 'Length'},
                   _routing('startPort', 'endPort', 'via', 'cableType', 'motion', 'outsideDiameter', 'startStub', 'endStub', 'slack', 'label', 'color', 'material'),
                   lambda raw: (lambda r: {'solid': r[0], 'length': r[1], 'tightestRadius': r[2]})(__import__('mtstudio.kernel.geometry_splines', fromlist=['x']).spline_cable(raw)),
                   'A cable on a smooth spline between two ports through waypoints, with its tightest bend measured along its whole length'),
    'routeStation': ({'route': 'Curve', 'distance': 'Length', 'angle': 'Angle'}, {'point': 'Point', 'header': 'Point'}, _routing('route', 'distance', 'angle'), lambda raw: __import__('mtstudio.kernel.geometry_splines', fromlist=['x']).route_station(raw),
                     'The point a distance along a route, with the direction a branch leaves in and, as the header point, the route direction there'),
    'pipeBranch': ({'route': 'Curve', 'distance': 'Length', 'angle': 'Angle', 'standard': 'String', 'size': 'String', 'branchSize': 'String', 'material': 'String', 'header': 'List<Solid>'},
                   {'solid': 'Solid', 'header': 'List<Solid>'},
                   _routing('route', 'distance', 'angle', 'standard', 'size', 'branchSize', 'material', 'header'), lambda raw: __import__('mtstudio.kernel.geometry_splines', fromlist=['x']).pipe_branch(raw),
                   'A branch connection on a route at a station: a tee, reducing tee or olet by the branch table, with three ports'),
    'pipeFlange': ({'at': 'Point', 'standard': 'String', 'size': 'String', 'outsideDiameter': 'Length', 'wall': 'Length', 'flangeSize': 'String', 'material': 'String'}, {'solid': 'Solid'},
                   _routing('at', 'standard', 'size', 'outsideDiameter', 'wall', 'flangeSize', 'material'), lambda raw: __import__('mtstudio.kernel.geometry_splines', fromlist=['x']).pipe_flange(raw),
                   'A weld-neck flange on the end of a pipe, with its bolt holes and two ports'),
    'pipeCap': ({'at': 'Point', 'standard': 'String', 'size': 'String', 'outsideDiameter': 'Length', 'wall': 'Length', 'material': 'String'}, {'solid': 'Solid'},
                _routing('at', 'standard', 'size', 'outsideDiameter', 'wall', 'material'), lambda raw: __import__('mtstudio.kernel.geometry_splines', fromlist=['x']).pipe_cap(raw),
                'An end cap closing a pipe, with a port back to the pipe'),
    'pipeReducer': ({'at': 'Point', 'standard': 'String', 'size': 'String', 'outsideDiameter': 'Length', 'wall': 'Length', 'smallDiameter': 'Length', 'smallWall': 'Length', 'length': 'Length', 'material': 'String'},
                    {'solid': 'Solid'}, _routing('at', 'standard', 'size', 'outsideDiameter', 'wall', 'smallDiameter', 'smallWall', 'length', 'material'), lambda raw: __import__('mtstudio.kernel.geometry_splines', fromlist=['x']).pipe_reducer(raw),
                    'A concentric reducer between two pipe sizes, with a port at each end'),
    'setProperty': ({'solid': 'Solid', 'name': 'String', 'value': 'String'}, {'solid': 'Solid'}, _routing('solid', 'name', 'value'),
                    op_set_property, 'Attaches a named text property (part number, stock, finish) to a solid'),
    'rectBeam': ({'axis': 'Line', 'width': 'Length', 'height': 'Length', 'wall': 'Length'}, {'solid': 'Solid'},
                 _routing('axis', 'width', 'height', 'wall'), op_beam,
                 'Rectangular solid or hollow beam along a line, for frames and weldments'),
    'importStep': ({'path': 'String', 'unit': 'String', 'bodies': 'String'}, {'solid': 'Solid'}, _routing('path', 'unit', 'bodies'), op_import_step,
                   'Reads one solid from a STEP file inside the model library; the result is a plain body, not editable features'),
    'placeByMatrix': ({'solid': 'Solid', **{k: 'Real' for k in ('m11', 'm12', 'm13', 'm21', 'm22', 'm23', 'm31', 'm32', 'm33')}, 'dx': 'Length', 'dy': 'Length', 'dz': 'Length'}, {'solid': 'Solid'},
                     _routing('solid', 'm11', 'm12', 'm13', 'm21', 'm22', 'm23', 'm31', 'm32', 'm33', 'dx', 'dy', 'dz'), op_place_by_matrix,
                     'A solid carried by a rotation matrix and a shift'),
    'importStepCopies': ({'path': 'String', 'type': 'Integer'}, {'solid': 'Solid'}, _routing('path', 'type'), op_import_step_copies,
                         'Placed copies of a few shared solids from a STEP file and its JSON index (the fasteners of an assembly)'),
    'translateSolid': ({'solid': 'Solid', 'dx': 'Length', 'dy': 'Length', 'dz': 'Length'}, {'solid': 'Solid'},
                       _routing('solid', 'dx', 'dy', 'dz'), op_translate, 'Open CASCADE translation of a solid'),
    'placeSolid': ({'solid': 'Solid', 'angle': 'Angle', 'dx': 'Length', 'dy': 'Length', 'dz': 'Length'}, {'solid': 'Solid'},
                   _routing('solid', 'angle', 'dx', 'dy', 'dz'), op_place,
                   'Open CASCADE placement: turn about the vertical axis through the origin, then translate'),
    'mateSolid': ({'solid': 'Solid', 'fromPoint': 'Point', 'fromNx': 'Real', 'fromNy': 'Real', 'fromNz': 'Real',
                   'toPoint': 'Point', 'toNx': 'Real', 'toNy': 'Real', 'toNz': 'Real', 'angle': 'Angle', 'offset': 'Length'},
                  {'solid': 'Solid'},
                  _routing('solid', 'fromPoint', 'fromNx', 'fromNy', 'fromNz', 'toPoint', 'toNx', 'toNy', 'toNz', 'angle', 'offset'),
                  op_mate, 'Open CASCADE mate: part frame onto parent frame (axis onto axis, origin onto origin), then spin and slide'),
    'rigidJoint': ({'solid': 'Solid', 'fromPoint': 'Point', 'fromNx': 'Real', 'fromNy': 'Real', 'fromNz': 'Real', 'toPoint': 'Point', 'toNx': 'Real', 'toNy': 'Real', 'toNz': 'Real', 'angle': 'Angle', 'offset': 'Length'}, {'solid': 'Solid'},
                   _routing('solid', 'fromPoint', 'fromNx', 'fromNy', 'fromNz', 'toPoint', 'toNx', 'toNy', 'toNz', 'angle', 'offset'), _assembly('rigid', 'rigid'),
                   'Rigid joint: part frame onto parent frame with no motion left (a fixed roll and offset may be set)'),
    'revoluteJoint': ({'solid': 'Solid', 'fromPoint': 'Point', 'fromNx': 'Real', 'fromNy': 'Real', 'fromNz': 'Real', 'toPoint': 'Point', 'toNx': 'Real', 'toNy': 'Real', 'toNz': 'Real', 'angle': 'Angle', 'angleMin': 'Angle', 'angleMax': 'Angle'}, {'solid': 'Solid'},
                      _routing('solid', 'fromPoint', 'fromNx', 'fromNy', 'fromNz', 'toPoint', 'toNx', 'toNy', 'toNz', 'angle', 'angleMin', 'angleMax'), _assembly('revolute', 'revolute'),
                      'Revolute joint: part frame onto parent frame, free to spin about the shared axis within angle limits'),
    'sliderJoint': ({'solid': 'Solid', 'fromPoint': 'Point', 'fromNx': 'Real', 'fromNy': 'Real', 'fromNz': 'Real', 'toPoint': 'Point', 'toNx': 'Real', 'toNy': 'Real', 'toNz': 'Real', 'offset': 'Length', 'offsetMin': 'Length', 'offsetMax': 'Length'}, {'solid': 'Solid'},
                    _routing('solid', 'fromPoint', 'fromNx', 'fromNy', 'fromNz', 'toPoint', 'toNx', 'toNy', 'toNz', 'offset', 'offsetMin', 'offsetMax'), _assembly('slider', 'slider'),
                    'Slider joint: part frame onto parent frame, free to slide along the shared axis within offset limits'),
    'cylindricalJoint': ({'solid': 'Solid', 'fromPoint': 'Point', 'fromNx': 'Real', 'fromNy': 'Real', 'fromNz': 'Real', 'toPoint': 'Point', 'toNx': 'Real', 'toNy': 'Real', 'toNz': 'Real', 'angle': 'Angle', 'angleMin': 'Angle', 'angleMax': 'Angle', 'offset': 'Length', 'offsetMin': 'Length', 'offsetMax': 'Length'}, {'solid': 'Solid'},
                         _routing('solid', 'fromPoint', 'fromNx', 'fromNy', 'fromNz', 'toPoint', 'toNx', 'toNy', 'toNz', 'angle', 'angleMin', 'angleMax', 'offset', 'offsetMin', 'offsetMax'), _assembly('cylindrical', 'cylindrical'),
                         'Cylindrical joint: spin and slide along the shared axis, each within its limits'),
    'explodeSolid': ({'solid': 'Solid', 'centre': 'Point', 'factor': 'Real', 'direction': 'String'}, {'solid': 'Solid'},
                     _routing('solid', 'centre', 'factor', 'direction'), _assembly('explode'),
                     'Exploded view: move a part away from a centre, radially or along one axis, by a factor of its distance from it'),
    'rotateSolid': ({'solid': 'Solid', 'axis': 'Line', 'angle': 'Angle'}, {'solid': 'Solid'},
                    _routing('solid', 'axis', 'angle'), op_rotate, 'Open CASCADE rotation of a solid about an axis line'),
    'mirrorSolid': ({'solid': 'Solid', 'point': 'Point', 'nx': 'Real', 'ny': 'Real', 'nz': 'Real', 'plane': 'Plane', 'keepOriginal': 'Boolean'}, {'solid': 'Solid'},
                    {'solid': 'inputs.solid', 'point': 'inputs.point', 'normal': '[inputs.nx, inputs.ny, inputs.nz]', 'plane': 'inputs.plane', 'keepOriginal': 'inputs.keepOriginal'},
                    op_mirror, 'Open CASCADE mirror of a solid across a plane (or the plane through a point with a normal); optionally joined to the original'),
    'mirrorFeature': ({'feature': 'Solid', 'plane': 'Plane'}, {'solid': 'Solid'}, _routing('feature', 'plane'), op_mirror_feature,
                      'A feature (hole, cut, boss, fillet, or a mirrored feature) mirrored across a plane onto its own result: the same feature on the other side'),
    'mirrorFeatures': ({'features': 'List<Solid>', 'plane': 'Plane'}, {'solid': 'Solid'}, _routing('features', 'plane'), _feature_copy('mirror_features'),
                       'Several features along one body mirrored across a plane at once, onto the latest of them'),
    'linearFeaturePattern': ({'feature': 'Solid', 'nx': 'Real', 'ny': 'Real', 'nz': 'Real', 'spacing': 'Length', 'count': 'Integer'}, {'solid': 'Solid'},
                             _routing('feature', 'nx', 'ny', 'nz', 'spacing', 'count'), _feature_copy('linear_feature_pattern'),
                             'A row of copies of a feature (cut, hole, boss) on its own body: count in all, spacing apart along a direction'),
    'circularFeaturePattern': ({'feature': 'Solid', 'axis': 'Line', 'count': 'Integer', 'angle': 'Angle'}, {'solid': 'Solid'},
                               _routing('feature', 'axis', 'count', 'angle'), _feature_copy('circular_feature_pattern'),
                               'A ring of copies of a feature (cut, hole, boss) on its own body about an axis, spread evenly over an angle'),
    'assignMaterial': ({'solid': 'Solid', 'material': 'String'}, {'solid': 'Solid'}, _routing('solid', 'material'),
                       op_assign_material, 'Attaches a named engineering material (density, colour) to a solid'),
    'standardPlane': ({'orientation': 'PlaneSelection'}, {'plane': 'Plane'}, _routing('orientation'), op_standard_plane,
                      'One of the three origin planes: XY, XZ or YZ'),
    'offsetPlane': ({'plane': 'Plane', 'distance': 'Length'}, {'plane': 'Plane'}, _routing('plane', 'distance'), op_offset_plane,
                    'A reference plane parallel to another, a distance along its normal'),
    'anglePlane': ({'plane': 'Plane', 'axis': 'String', 'angle': 'Angle'}, {'plane': 'Plane'}, _routing('plane', 'axis', 'angle'), op_angle_plane,
                   'A reference plane tilted from another about one of its own axes'),
    'planeThroughPoint': ({'point': 'Point', 'referencePlane': 'Plane'}, {'plane': 'Plane'},
                          {'point': 'inputs.point', 'plane': 'inputs.referencePlane'}, op_plane_through_point,
                          'A reference plane through a point, parallel to another plane'),
    'planeOnFace': ({'x': 'Length', 'y': 'Length', 'z': 'Length', 'nx': 'Real', 'ny': 'Real', 'nz': 'Real'}, {'plane': 'Plane'},
                    _routing('x', 'y', 'z', 'nx', 'ny', 'nz'), op_plane_on_face, 'A reference plane through a picked point with the face normal there'),
    'planeFromFace': ({'solid': 'Solid', 'at': 'List<Point>', 'origin': 'String', 'flip': 'Boolean'}, {'plane': 'Plane'},
                      _routing('solid', 'at', 'origin', 'flip'), op_plane_from_face,
                      'A reference plane on a flat face of a solid named by a picked point: the face outward normal, the model origin projected onto it'),
    'createSketch': ({'plane': 'Plane', 'entities': 'List<String>', 'dimensions': 'List<Length>', 'angles': 'List<Angle>', 'counts': 'List<Integer>', 'sizes': 'List<Size>', 'references': 'List<Solid>',
                      'sketches': 'List<Plane>', 'curves': 'List<Curve>', 'axes': 'List<Line>', 'marks': 'List<Point>', 'origin': 'List<Point>', 'horizontal': 'List<Line>', 'held': 'List<String>', 'offset': 'Length'},
                     {'profile': 'ClosedProfile', 'path': 'Curve', 'paths': 'List<Curve>', 'axis': 'Line', 'plane': 'Plane', 'included': 'List<Curve>', 'lines': 'List<Line>', 'points': 'List<Point>'}, _routing('plane', 'entities', 'dimensions', 'angles', 'counts', 'sizes', 'references', 'sketches', 'curves', 'axes', 'marks', 'origin', 'horizontal', 'held', 'offset'), op_sketch,
                     'Solves a constrained sketch of lines, arcs, circles and splines on a plane and returns its exact closed profile (its closed loops) and each open chain as a path'),
}
def _load_operation_packages():
    """Add the operations of every module in mtstudio.kernel.ops (see its __init__) to KERNEL and _BUILDERS; a clash is an error."""
    import importlib
    import pkgutil
    import mtstudio.kernel.ops as package
    extends = []
    found = {info.name for info in pkgutil.iter_modules(package.__path__)}
    if found != set(package.ORDER) or len(package.ORDER) != len(set(package.ORDER)):   # the order is part of the result (EXTENDS wraps)
        raise RuntimeError(f'mtstudio.kernel.ops.ORDER must list every module once: missing {sorted(found - set(package.ORDER))}, '
                           f'not there {sorted(set(package.ORDER) - found)}')
    for module_name in package.ORDER:
        module = importlib.import_module(f'{package.__name__}.{module_name}')
        for table, extra, what in ((KERNEL, getattr(module, 'KERNEL_OPS', {}), 'operation'), (_BUILDERS, getattr(module, 'BUILDERS', {}), 'build op')):
            clash = sorted(set(table) & set(extra))
            if clash:
                raise RuntimeError(f'mtstudio.kernel.ops.{module_name} redefines the {what}(s) {clash}')
            table.update(extra)
        _PACKAGE_PLANE_OPS.update(getattr(module, 'PLANE_OPS', ()))   # operations whose plane output is drawn as a reference plane
        # a row is (inputs, wrap) or (inputs, wrap, outputs): outputs are added to the operation's results as well
        extends += [(module_name, name, row[0], row[1], row[2] if len(row) > 2 else {}) for name, row in getattr(module, 'EXTENDS', {}).items()]
    for package_name, name, inputs, wrap, outputs in extends:   # optional inputs added to an existing operation, once every package has added its own
        if name not in KERNEL:
            raise RuntimeError(f'mtstudio.kernel.ops.{package_name} extends the unknown operation {name!r}')
        row = KERNEL[name]
        clash = sorted(set(row[0]) & set(inputs))
        if clash:
            raise RuntimeError(f'mtstudio.kernel.ops.{package_name} adds the inputs {clash} that {name} already has')
        clash = sorted(set(row[1]) & set(outputs))
        if clash:
            raise RuntimeError(f'mtstudio.kernel.ops.{package_name} adds the outputs {clash} that {name} already has')
        KERNEL[name] = ({**row[0], **inputs}, {**row[1], **outputs}, {**row[2], **{key: 'inputs.' + key for key in inputs}}, wrap(row[3]), *row[4:])


_PACKAGE_PLANE_OPS = set()
_load_operation_packages()


def _name_inputs_as_the_library():
    """The library calls these two inputs `flip` and `colour` (2026-12-14); the operations read them as `reverse` and `color`, and still take those."""
    for old, new, kind in (('reverse', 'flip', 'Boolean'), ('color', 'colour', 'String')):
        for name, row in list(KERNEL.items()):
            if row[0].get(old) != kind:
                continue
            def run(raw, implementation=row[3], old=old, new=new):      # a cable had both: its one colour is that of the wire and of the drawn body
                if new == 'colour' and str(raw.get(new) or '').strip():
                    from mtstudio.kernel.geometry_appearance_options import _colour
                    return implementation({**raw, old: _colour(str(raw[new]).strip())})
                return implementation({**raw, old: raw[new]} if new in raw else raw)
            KERNEL[name] = ({new if key == old else key: value for key, value in row[0].items() if key != new}, row[1],
                            {new if key == old else key: 'inputs.' + new if key == old else value for key, value in row[2].items() if key != new}, run, *row[4:])


_name_inputs_as_the_library()

OPERATION_NAMES = frozenset(KERNEL)
PLANE_OPERATIONS = frozenset({'standardPlane', 'offsetPlane', 'anglePlane', 'planeThroughPoint', 'planeThroughPointNormal', 'planeOnFace', 'planeFromFace', *_PACKAGE_PLANE_OPS})
NATIVE_CONTRACTS = {name: (row[0], row[1]) for name, row in KERNEL.items()}
INTRINSIC_ARGUMENTS = {name: row[2] for name, row in KERNEL.items()}
RUNTIME_DETAIL = {name: row[4] for name, row in KERNEL.items()}


def run_kernel(operation, raw):
    from mtstudio.kernel import native_workers
    _check_profiles(operation, raw)
    if native_workers.interactive() and (operation in native_workers.BRANCH_OPERATIONS or 'Surface' in KERNEL[operation][1].values()):
        return native_workers.run('operation', operation, operation, raw)
    if native_workers.serving() and native_workers.heavy(operation, raw):
        return native_workers.run('operation', operation, operation, raw)
    from mtstudio.kernel import pick_memory
    names = pick_memory.NAMES.set([])
    try:
        result = KERNEL[operation][3](raw)
    finally:
        pick_memory.NAMES.reset(names)
    return {'solid': result} if set(KERNEL[operation][1]) == {'solid'} else result
