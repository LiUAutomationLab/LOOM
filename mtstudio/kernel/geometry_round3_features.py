"""Design-tools audit round 3 (2026-12-09): the pieces that close the part-feature rows left partly done.

- Extrude thin wall with a draft (Audit PF-001): the outside and the inside of the wall each grown with Open CASCADE's draft prism
  (LocOpe_DPrism, as Extrude drafted), by the same angle, and the inside cut out of the outside. Both walls lean alike, so the wall keeps its
  thickness measured across the extrusion, as SolidWorks' drafted thin feature does.
"""
import math

TOLERANCE = 1e-9


def _drafted(face, height, angle, direction, origin):
    """A face grown `height` along `direction` with its side walls leaning by `angle` (positive narrows it): the draft prism of Extrude drafted."""
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt, gp_Trsf
    from OCP.LocOpe import LocOpe_DPrism
    from mtstudio.kernel.geometry_extrude_options import _face_normal
    from mtstudio.kernel.kernel_options import moved_shape
    shape = LocOpe_DPrism(face, height / math.cos(angle), angle).Shape()
    if shape.IsNull():
        raise ValueError('The drafted thin wall could not be built: the angle may close the outline before the distance is reached. Use a '
                         'smaller angle or distance.')
    here = _face_normal(face)
    if sum(a * b for a, b in zip(here, direction)) < 0:      # grown the other way: mirrored in the face's own plane
        mirror = gp_Trsf()
        mirror.SetMirror(gp_Ax2(gp_Pnt(*origin), gp_Dir(*here)))
        shape = moved_shape(shape, mirror)
    return shape


def make_thin_draft(s):
    """Build spec r3_thin_draft: loops/normal (the outline; only its first loop makes the wall), direction (unit), height, angle, origin, inner and
    outer (how far the wall reaches inside and outside the outline)."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from mtstudio.kernel.geometry_feature_options import _offset_wire
    from mtstudio.kernel.geometry_kernel import _single_solid, _sketch_face
    from mtstudio.kernel.kernel_options import tuned_boolean
    outline = _sketch_face(s['loops'][:1], s['normal'])
    outside = BRepBuilderAPI_MakeFace(_offset_wire(outline, s['outer']), True).Face() if s['outer'] > 1e-12 else outline
    inside = BRepBuilderAPI_MakeFace(_offset_wire(outline, -s['inner']), True).Face() if s['inner'] > 1e-12 else outline
    body = _drafted(outside, s['height'], s['angle'], s['direction'], s['origin'])
    hollow = _drafted(inside, s['height'], s['angle'], s['direction'], s['origin'])
    cut = tuned_boolean(BRepAlgoAPI_Cut, body, hollow)
    if not cut.IsDone() or cut.Shape().IsNull():
        raise ValueError('The drafted thin wall could not be built')
    return _single_solid(cut.Shape(), 'Drafted thin wall')


def thin_draft(profile, plane, signed, angle, wall, side, wall2):
    """The thin wall of Extrude grown `signed` along the plane normal (negative: the other way), both its faces drafted by `angle`."""
    from mtstudio.kernel.geometry_extrude_options import _loops_of
    from mtstudio.kernel.geometry_kernel import _unit, native_solid
    if abs(angle) >= math.pi / 2 - 1e-6:
        raise ValueError('The draft angle must be smaller than 90 degrees')
    inner, outer = {'inside': (wall, 0.0), 'centre': (wall / 2, wall / 2), 'outside': (0.0, wall), 'both': (wall, wall2)}[side]
    loops, normal = _loops_of(profile, plane)
    way = list(_unit(plane['normal'], 'Extrusion'))
    direction = [c * (1 if signed > 0 else -1) for c in way]
    origin = [float(c) for c in plane.get('origin') or [0.0, 0.0, 0.0]]      # on the sketch plane: a wall grown the other way is mirrored in it
    return native_solid({'op': 'r3_thin_draft', 'loops': loops, 'normal': normal, 'direction': direction, 'height': abs(signed), 'origin': origin,
                         'angle': angle, 'inner': inner, 'outer': outer})


# ---------------------------------------------------------------- Hole Wizard pipe threads (Audit PF-006)
def pipe_thread_wrap(impl):
    """Hole Wizard and Hole series with a pipe thread (pipeThread: a name of the pipe_threads spec pack, NPT, R (BSPT) or G (BSPP)): a tapped
    hole of that thread's tap drill, reamed to the 1:16 taper over the thread length for NPT and R, its thread named in the part's Holes
    property and hole record. Empty (the default): the hole is the size's, as before."""
    def run(raw):
        name = str(raw.get('pipeThread') or '').strip()
        if not name:
            return impl(raw)
        from mtstudio.kernel.geometry_specs import optional_pack
        pack = optional_pack('pipe_threads.json')
        if name not in pack:
            raise ValueError(f"pipeThread must be one of: {', '.join(pack)}")
        kind = str(raw.get('kind') or 'simple').strip().lower()
        if kind not in ('simple', 'tapped'):
            raise ValueError('A pipe thread is a tapped hole: choose kind tapped (or simple) with a pipe thread')
        entry = pack[name]
        return impl({**raw, 'kind': 'tapped', 'diameter': 0.0, 'pipe': {key: entry[key] for key in ('major', 'tpi', 'drill', 'length', 'taper', 'thread')}})
    return run


# ---------------------------------------------------------------- Solid sweep of any tool body (Audit PF-024)
def make_body_sweep(solid_spec, moves):
    """The space a tool body of any shape passes through as it moves (without turning) through the offsets `moves` in turn: for each straight
    move v, the tool at both ends and the prism of every face of it swept along v (a flat face looking back or along the move is left out: it
    adds nothing; a closed face is cut in open pieces first). That union is exactly the Minkowski sum of the tool and the move: a point the
    moving tool passes, traced back along -v, first leaves the tool through a face looking forward (or lies in the tool at the start), and
    every prism lies inside the sum. So the volume is exact for a polyline path; a smooth path comes as 64 even chords."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
    from OCP.BRepGProp import BRepGProp
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.GProp import GProp_GProps
    from OCP.GeomAbs import GeomAbs_Plane
    from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
    from OCP.gp import gp_Trsf, gp_Vec
    from mtstudio.kernel.geometry_kernel import _face_normal, _single_solid, _unique_faces, build_shape
    from mtstudio.kernel.kernel_options import moved_shape
    from mtstudio.kernel.occ_compat import list_of_shape
    tool = build_shape(solid_spec)
    from OCP.ShapeUpgrade import ShapeUpgrade_ShapeDivideClosed
    divide = ShapeUpgrade_ShapeDivideClosed(tool)      # a closed face (a cylinder's side, a sphere) in open pieces: each piece's prism is a solid
    divide.SetNbSplitPoints(3)
    divide.Perform()
    faces = list(_unique_faces(divide.Result()))

    def placed(shape, offset):
        move = gp_Trsf()
        move.SetTranslation(gp_Vec(*offset))
        return moved_shape(shape, move)

    pieces = [placed(tool, m) for m in moves]
    for a, b in zip(moves, moves[1:]):
        v = [b[i] - a[i] for i in range(3)]
        length = math.sqrt(sum(c * c for c in v))
        if length <= 1e-12:
            continue
        for face in faces:
            if BRepAdaptor_Surface(face).GetType() == GeomAbs_Plane:
                normal = _face_normal(face)
                if normal is not None and sum(normal[i] * v[i] for i in range(3)) <= 1e-9 * length:
                    continue      # a face looking back or along the move: its prism adds nothing
            prism = BRepPrimAPI_MakePrism(placed(face, a), gp_Vec(*v), True).Shape()
            props = GProp_GProps()
            BRepGProp.VolumeProperties_s(prism, props)
            if abs(props.Mass()) > 1e-15:
                pieces.append(prism)
    if len(pieces) == 1:
        return _single_solid(pieces[0], 'Solid sweep')
    arguments, tools = list_of_shape(), list_of_shape()
    arguments.Append(pieces[0])
    for piece in pieces[1:]:
        tools.Append(piece)
    fuse = BRepAlgoAPI_Fuse()
    fuse.SetArguments(arguments)
    fuse.SetTools(tools)
    fuse.Build()
    if not fuse.IsDone():
        raise ValueError('Solid sweep: the pieces of the swept volume could not be joined')
    unify = ShapeUpgrade_UnifySameDomain(fuse.Shape(), True, True, True)
    unify.Build()
    return _single_solid(unify.Shape(), 'Solid sweep')


# ---------------------------------------------------------------- Sweep: start and end tangency, follow path and guide (Audit PF-024)
TANGENCIES = ('path tangent', 'none')


def _unit3(v):
    n = math.sqrt(sum(c * c for c in v))
    if n <= 1e-12:
        raise ValueError('The sweep path has two points in the same place at its end')
    return [c / n for c in v]


def _profile_size(profile):
    """The width of a sweep profile (its bounding box's diagonal), from its sketch loops or its points."""
    from mtstudio.kernel.geometry_kernel import _point
    corners = []
    for loop in profile.get('loops') or []:
        for piece in loop:
            for key in ('a', 'b', 'center'):
                if isinstance(piece.get(key), (list, tuple)):
                    r = float(piece.get('radius') or 0.0) if key == 'center' else 0.0
                    corners += [[c + r for c in piece[key]], [c - r for c in piece[key]]]
    corners += [list(_point(p, 'profile')) for p in profile.get('points') or []]
    if not corners:
        return 0.1
    return math.dist([min(c[i] for c in corners) for i in range(3)], [max(c[i] for c in corners) for i in range(3)])


def sweep_tangency_wrap(impl):
    """Sweep with SolidWorks' start and end tangency and the Follow path and 1st guide orientation.
    startTangency path tangent (the default, as before): the profile is turned square to the path at its start. none: it keeps the plane it is
    drawn in (moved to the path start only), so a profile drawn at a slant sweeps a slanted section all along. endTangency path tangent (the
    default): the end of the sweep is square to the path, so a slanted sweep is cut square there (the path is carried on straight past its end
    and the sweep cut off by the plane square to it); none leaves the end in the section's own plane.
    orientation "follow path and guide": the section follows the path and turns to keep the guide curve on the same side (the guide is then
    required; orientation follow with a guide does the same, as before)."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _point
        words = {}
        for key in ('startTangency', 'endTangency'):
            words[key] = str(raw.get(key) or 'path tangent').strip().lower()
            if words[key] not in TANGENCIES:
                raise ValueError(f"{key} must be one of: {', '.join(TANGENCIES)}")
        orientation = str(raw.get('orientation') or 'follow').strip().lower()
        if orientation == 'follow path and guide':
            if not raw.get('guide'):
                raise ValueError('Follow path and guide needs a guide curve: pick it (guide)')
            raw = {**raw, 'orientation': 'follow'}
        if not (words['startTangency'] == 'none' and words['endTangency'] == 'path tangent') or not isinstance(raw.get('path'), dict) or raw.get('rails'):
            return impl(raw)
        from mtstudio.kernel.geometry_feature_options import apply_operation
        from mtstudio.kernel.geometry_kernel import native_solid, spec_of
        points = [list(_point(p, 'path')) for p in raw['path'].get('points') or []]
        if len(points) < 2:
            return impl(raw)
        from mtstudio.kernel.geometry_kernel import _only_ends
        if _only_ends(raw['path']):
            raise ValueError('endTangency path tangent is made for a path given by its points. This path is a curve of another kind: set endTangency to none')
        end, before = points[-1], points[-2]
        along = _unit3([end[i] - before[i] for i in range(3)])
        reach = 2 * _profile_size(raw['profile']) + 1e-4      # carried on far enough for the slant: twice as far as the profile is wide
        longer = [*raw['path']['points'], {'coordinates': [end[i] + reach * along[i] for i in range(3)]}]
        made = impl({**raw, 'operation': 'new', 'targets': [], 'path': {**raw['path'], 'points': longer}})
        trimmed = native_solid({'op': 'p1_half_space', 'solid': spec_of(made), 'origin': end, 'normal': along, 'keep': before})
        return apply_operation(trimmed, raw, 'Sweep')
    return run


# ---------------------------------------------------------------- Fillet by chord width, exact along the edge (Audit PF-046)
CHORD_STATIONS = 17


def add_chord_fillet(builder, base, edge, chord):
    """Add `edge` to a fillet builder with the radius that makes the blend `chord` wide straight across (r = chord / (2 cos(a / 2)) at faces a
    apart). Where the angle between the faces is the same all along (a straight edge between flat faces) one radius; where it changes (an
    edge between a slanted plane and a cylinder) a radius law through 17 (relative parameter, radius) pairs, so the chord holds along the
    edge, not only at its middle. The law is OCC's interpolated radius (BRepFilletAPI_MakeFillet.Add(Array1OfPnt2d, edge)); it is given only
    when the edge is a contour of its own, as its parameters are the edge's (a tangent chain of several edges keeps the middle radius)."""
    try:
        from OCP.collections import Array1_gp_Pnt2d as TColgp_Array1OfPnt2d      # OCP 8.0 (as geometry_laws)
    except ImportError:
        from OCP.TColgp import TColgp_Array1OfPnt2d
    from OCP.gp import gp_Pnt2d
    from mtstudio.kernel.geometry_part_feature_options import blend_size, face_angle_at
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GCPnts import GCPnts_AbscissaPoint
    fractions = [i / (CHORD_STATIONS - 1) for i in range(CHORD_STATIONS)]
    curve = BRepAdaptor_Curve(edge)
    first, last = curve.FirstParameter(), curve.LastParameter()
    length = GCPnts_AbscissaPoint.Length_s(curve)

    def along(f):       # the spine's relative parameter is a share of its length; the edge's own parameter need not be
        if f <= 0 or f >= 1:
            return f
        return (GCPnts_AbscissaPoint(curve, f * length, first).Parameter() - first) / (last - first)
    try:
        radii = [blend_size('chord', chord, face_angle_at(base, edge, along(f))) for f in fractions]
    except ValueError:      # tangent at an end (a blend running out): the middle sizes it, as before
        radii = None
    middle = blend_size('chord', chord, face_angle_at(base, edge))
    if radii is None or max(radii) - min(radii) <= 1e-9 * max(1.0, middle):
        builder.Add(middle, edge)
        return
    builder.Add(edge)
    contour = builder.NbContours()
    if builder.NbEdges(contour) != 1:
        builder.SetRadius(middle, contour, 1)
        return
    pairs = TColgp_Array1OfPnt2d(1, CHORD_STATIONS)
    for i, (f, r) in enumerate(zip(fractions, radii), start=1):
        pairs.SetValue(i, gp_Pnt2d(f, r))
    builder.SetRadius(pairs, contour, 1)
