"""Open CASCADE form features (BRepFeat): features that are built on a base solid and know its faces, instead of a free solid joined or cut
with a Boolean afterwards.

- Feature extrude (BRepFeat_MakePrism / BRepFeat_MakeDPrism): a profile grown or cut up to a face (flat or curved, no long-prism trick),
  through everything, or a distance, optionally drafted.
- Feature revolve (BRepFeat_MakeRevol) and feature sweep (BRepFeat_MakePipe): the same along an axis and along a path.
- Web (BRepFeat_MakeLinearForm): a thin wall from an open line out to the walls it meets: a rib network, a gusset in an inside corner.
- Glue (BRepFeat_Gluer): a solid joined to another on the faces where they touch, without a general Boolean.
- Rest (plastic): a ledge round the inside of a hollow part that a lid or a board rests on: the cavity outline at a height, offset inward by
  a width and grown down by a depth, joined to the wall.

Profiles are rebuilt from a pure build spec: a sketch's exact loops, a circle, or a polygon."""
import math

TOLERANCE = 1e-9
EXTENTS = ('face', 'through', 'distance')
OPERATIONS = ('add', 'cut')


# ---------------------------------------------------------------- profiles
def profile_spec(profile):
    """The rebuildable part of a ClosedProfile value: a sketch's loops, a circle, or a polygon."""
    from mtstudio.kernel.geometry_extrusion import polygon_coordinates
    from mtstudio.kernel.geometry_kernel import _closed_profile
    _closed_profile(profile)
    if not isinstance(profile, dict):
        raise ValueError('profile is required')
    if profile.get('loops'):
        return {'loops': profile['loops'], 'normal': profile['normal']}
    if 'radius' in profile and 'center' in profile:
        return {'circle': [list(profile['center']), list(profile['normal']), float(profile['radius'])]}
    if profile.get('points'):
        return {'polygon': [list(p) for p in polygon_coordinates(profile['points'])]}
    raise ValueError('The profile has no outline to build a face from')


def profile_face(spec):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
    from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pnt
    from mtstudio.kernel.geometry_extrusion import polygon_face
    from mtstudio.kernel.geometry_kernel import _sketch_face
    from mtstudio.kernel.occ_compat import occ_face
    if 'loops' in spec:
        return occ_face(_sketch_face(spec['loops'], spec['normal']))
    if 'circle' in spec:
        centre, normal, radius = spec['circle']
        wire = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(gp_Pnt(*centre), gp_Dir(*normal)), radius)).Edge()).Wire()
        return BRepBuilderAPI_MakeFace(wire, True).Face()
    return occ_face(polygon_face(tuple(tuple(p) for p in spec['polygon'])))


def _face_normal(face):
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.TopAbs import TopAbs_REVERSED
    direction = BRepAdaptor_Surface(face).Plane().Axis().Direction()
    sign = -1.0 if face.Orientation() == TopAbs_REVERSED else 1.0
    return [sign * direction.X(), sign * direction.Y(), sign * direction.Z()]


def _centre(face):
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(face, props)
    c = props.CentreOfMass()
    return [c.X(), c.Y(), c.Z()]


def sketch_face_of(base, face):
    """The face of the base solid that the profile is drawn on (BRepFeat's sketch face), or a null face when it floats free."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepClass import BRepClass_FaceClassifier
    from OCP.GeomAbs import GeomAbs_Plane
    from OCP.TopAbs import TopAbs_IN, TopAbs_ON
    from OCP.TopoDS import TopoDS_Face
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_kernel import _unique_faces
    centre, normal = _centre(face), _face_normal(face)
    for candidate in _unique_faces(base):
        surface = BRepAdaptor_Surface(candidate)
        if surface.GetType() != GeomAbs_Plane:
            continue
        plane = surface.Plane()
        axis = plane.Axis().Direction()
        if abs(abs(axis.X() * normal[0] + axis.Y() * normal[1] + axis.Z() * normal[2]) - 1) > 1e-9:
            continue
        if abs(plane.Distance(gp_Pnt(*centre))) > 1e-7:
            continue
        if BRepClass_FaceClassifier(candidate, gp_Pnt(*centre), 1e-7).State() in (TopAbs_IN, TopAbs_ON):
            return candidate
    return TopoDS_Face()


def _until_face(s, origin=None, direction=None):
    from mtstudio.kernel.geometry_kernel import _select_faces, build_shape
    target = build_shape(s['until'])
    faces = _select_faces(target, '', s['until_near'], s.get('until_facing'))
    if len(faces) != 1:
        raise ValueError(f'The point names {len(faces)} faces to stop at; pick a point inside one face')
    return facing_part(faces[0], origin, direction) if origin is not None else faces[0]


def facing_part(face, origin, direction):
    """The part of a closed round face (a whole cylinder, a sphere) that a line from `origin` along `direction` meets first: half a turn of
    the surface round that hit. BRepFeat stops at the last crossing of a face the line passes twice, so a post grown up to a drum would
    otherwise run through to its far side. Faces met once are returned as they are."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.BRepTools import BRepTools
    from OCP.Geom import Geom_Line
    from OCP.GeomAPI import GeomAPI_IntCS
    from OCP.gp import gp_Dir, gp_Pnt
    surface = BRep_Tool.Surface_s(face)
    if not (surface.IsUPeriodic() or surface.IsVPeriodic()):
        return face
    meet = GeomAPI_IntCS(Geom_Line(gp_Pnt(*origin), gp_Dir(*direction)), surface)
    hits = sorted((meet.Parameters(i)[2], meet.Parameters(i)[0], meet.Parameters(i)[1]) for i in range(1, meet.NbPoints() + 1)) if meet.IsDone() else []
    ahead = [hit for hit in hits if hit[0] > 1e-9]
    if len(hits) < 2 or not ahead:
        return face
    _, u, v = ahead[0]
    u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
    if surface.IsUPeriodic():
        quarter = surface.UPeriod() / 4
        u0, u1 = u - quarter, u + quarter
    if surface.IsVPeriodic():
        quarter = surface.VPeriod() / 4
        v0, v1 = v - quarter, v + quarter
    return BRepBuilderAPI_MakeFace(surface, u0, u1, v0, v1, 1e-7).Face()


def _feature_result(maker, what):
    from OCP.BRepCheck import BRepCheck_Analyzer
    from mtstudio.kernel.geometry_kernel import _bodies
    if not maker.IsDone() or maker.Shape().IsNull():
        raise ValueError(f'Open CASCADE could not build the {what}')
    shape = maker.Shape()
    if not BRepCheck_Analyzer(shape).IsValid():
        raise ValueError(f'The {what} left an invalid solid')
    return _bodies(shape, what.capitalize())


def _common_spec(raw):
    from mtstudio.kernel.geometry_kernel import spec_of
    operation = str(raw.get('operation') or 'add').strip().lower()
    if operation not in OPERATIONS:
        raise ValueError('operation must be "add" or "cut"')
    return {'solid': spec_of(raw['solid']), 'profile': profile_spec(raw['profile']), 'fuse': operation == 'add'}


# ---------------------------------------------------------------- feature extrude
def op_feature_extrude(raw):
    """Feature extrude: the profile grown out of (operation add) or cut into (cut) the solid along the plane normal (reverse turns it), up to
    a face of a solid named by a point (extent face: flat or curved, the length is found by Open CASCADE), through everything (through), or a
    distance. A draft angle leans the sides inward (BRepFeat_MakeDPrism); draft works with face and distance."""
    from mtstudio.kernel.geometry_kernel import _carry, _facing_of, _num, _point, _unit, native_solid, spec_of
    from mtstudio.kernel.geometry_upto import flag
    spec = {'op': 'p1_feature_extrude', **_common_spec(raw)}
    extent = str(raw.get('extent') or 'face').strip().lower()
    if extent not in EXTENTS:
        raise ValueError('extent must be "face", "through" or "distance"')
    normal = _unit(raw['plane']['normal'], 'Feature extrude')
    spec.update({'extent': extent, 'direction': [-c for c in normal] if flag(raw.get('reverse')) else normal,
                 'draft': _num(raw.get('draft', 0.0), 'draft')})
    if abs(spec['draft']) >= math.pi / 2:
        raise ValueError('The draft angle must be less than 90 degrees')
    if extent == 'face':
        values = raw.get('at') or []
        near = [list(_point(p, 'at')) for p in values]
        if len(near) != 1:
            raise ValueError('Name the face to stop at with one point on it (at)')
        target = raw.get('target') if isinstance(raw.get('target'), dict) else raw['solid']
        spec.update({'until': spec_of(target), 'until_near': near})
        if _facing_of(values):
            spec['until_facing'] = _facing_of(values)
    elif extent == 'distance':
        spec['distance'] = _num(raw.get('distance', 0.0), 'distance', positive=True)
    elif spec['draft']:
        raise ValueError('A drafted feature extrude goes up to a face or a distance, not through everything')
    return _carry(native_solid(spec), raw['solid'])


def make_feature_extrude(s):
    from OCP.BRepFeat import BRepFeat_MakeDPrism, BRepFeat_MakePrism
    from OCP.gp import gp_Dir
    from mtstudio.kernel.geometry_kernel import build_shape
    base = build_shape(s['solid'])
    face = profile_face(s['profile'])
    if s['draft']:
        if sum(a * b for a, b in zip(_face_normal(face), s['direction'])) < 0:
            face = face.Reversed()
        from mtstudio.kernel.occ_compat import occ_face
        face = occ_face(face)
        maker = BRepFeat_MakeDPrism(base, face, sketch_face_of(base, face), s['draft'], 1 if s['fuse'] else 0, True)
    else:
        maker = BRepFeat_MakePrism(base, face, sketch_face_of(base, face), gp_Dir(*s['direction']), 1 if s['fuse'] else 0, True)
    if s['extent'] == 'face':
        maker.Perform(_until_face(s, _centre(face), s['direction']))
    elif s['extent'] == 'through':
        maker.PerformThruAll()
    else:
        maker.Perform(s['distance'])
    return _feature_result(maker, 'feature extrude')


# ---------------------------------------------------------------- feature revolve and sweep
def op_feature_revolve(raw):
    """Feature revolve: the profile turned about an axis by an angle and added to (or cut from) the solid (BRepFeat_MakeRevol): a groove
    or a collar that knows the faces of the part it is on."""
    from mtstudio.kernel.geometry_kernel import _carry, _line, _num, native_solid
    start, end = _line(raw['axis'])
    angle = _num(raw.get('angle', 2 * math.pi), 'angle')
    if abs(angle) <= 1e-9 or abs(angle) > 2 * math.pi + 1e-9:
        raise ValueError('The angle must be more than 0 and at most 360 degrees')
    return _carry(native_solid({'op': 'p1_feature_revolve', **_common_spec(raw), 'axis': [list(start), list(end)], 'angle': angle}), raw['solid'])


def make_feature_revolve(s):
    from OCP.BRepFeat import BRepFeat_MakeRevol
    from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt
    from mtstudio.kernel.geometry_kernel import build_shape
    base = build_shape(s['solid'])
    face = profile_face(s['profile'])
    start, end = s['axis']
    maker = BRepFeat_MakeRevol(base, face, sketch_face_of(base, face), gp_Ax1(gp_Pnt(*start), gp_Dir(*[b - a for a, b in zip(start, end)])),
                               1 if s['fuse'] else 0, True)
    if abs(abs(s['angle']) - 2 * math.pi) <= 1e-9:
        maker.PerformThruAll()
    else:
        maker.Perform(s['angle'])
    return _feature_result(maker, 'feature revolve')


def op_feature_sweep(raw):
    """Feature sweep: the profile swept along a path and added to (or cut from) the solid (BRepFeat_MakePipe). The profile is used where it
    is drawn: draw it at the start of the path, square to it."""
    from mtstudio.kernel.geometry_kernel import _carry, native_solid
    path = raw['path']
    if not isinstance(path, dict):
        raise ValueError('path is required')
    return _carry(native_solid({'op': 'p1_feature_sweep', **_common_spec(raw), 'path': path_spec(path)}), raw['solid'])


def path_spec(curve):
    """A Curve value cut down to what rebuilds its wire (geometry_construct.curve_wire)."""
    keep = {key: curve[key] for key in ('kind', 'points', 'radius', 'arc') if key in curve}
    if curve.get('samples') and len(curve.get('points') or []) <= 2 and 'interpolated' not in str(curve.get('kind')) and not curve.get('arc'):
        keep['samples'] = curve['samples']
        if isinstance(curve.get('curve_spec'), dict):
            keep['curve_spec'] = curve['curve_spec']
    return keep


def make_feature_sweep(s):
    from OCP.BRepFeat import BRepFeat_MakePipe
    from mtstudio.kernel.geometry_construct import curve_wire
    from mtstudio.kernel.geometry_kernel import build_shape
    base = build_shape(s['solid'])
    face = profile_face(s['profile'])
    spine = curve_wire(s['path'])
    if _edge_count(spine) > 1:
        return _bent_feature_sweep(base, face, spine, s['fuse'])
    maker = BRepFeat_MakePipe(base, face, sketch_face_of(base, face), spine, 1 if s['fuse'] else 0, True)
    maker.Perform()
    return _feature_result(maker, 'feature sweep')


def _edge_count(wire):
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    explorer, count = TopExp_Explorer(wire, TopAbs_EDGE), 0
    while explorer.More():
        count += 1
        explorer.Next()
    return count


def _bent_feature_sweep(base, face, spine, fuse):
    """BRepFeat_MakePipe follows only the first piece of a path of several (a hole along a bend cut its first leg: sketch pass 10). The profile
    is swept along the whole path as a solid, with rounded corners and a mitre where those cannot be built, and joined to the solid or cut from it."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
    from OCP.BRepBuilderAPI import BRepBuilderAPI_RightCorner, BRepBuilderAPI_RoundCorner
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipeShell
    from mtstudio.kernel.geometry_kernel import _bodies, _face_wires, _sound_solid
    from mtstudio.kernel.kernel_options import tuned_boolean
    outer, _ = _face_wires(face)
    pipe_solid = None
    for transition in (BRepBuilderAPI_RoundCorner, BRepBuilderAPI_RightCorner):
        pipe = BRepOffsetAPI_MakePipeShell(spine)
        pipe.SetTransitionMode(transition)
        pipe.Add(outer)
        pipe.Build()
        if pipe.IsDone() and pipe.MakeSolid() and _sound_solid(pipe.Shape()):
            pipe_solid = pipe.Shape()
            break
    if pipe_solid is None:
        raise ValueError('The feature sweep failed: check for tight bends, or a profile larger than the path bends allow')
    joined = tuned_boolean(BRepAlgoAPI_Fuse if fuse else BRepAlgoAPI_Cut, base, pipe_solid)
    joined.Build()
    if not joined.IsDone() or joined.Shape().IsNull():
        raise ValueError('The feature sweep could not be joined to the solid' if fuse else 'The feature sweep could not be cut from the solid')
    return _bodies(joined.Shape(), 'Feature sweep')


# ---------------------------------------------------------------- web
def op_web(raw):
    """Web: a thin wall `thickness` thick whose free edge is the open line through `points`, filled out from that line to the walls of the
    solid it meets (Open CASCADE BRepFeat_MakeLinearForm), and joined to them. The points must lie in the plane, which is the web's
    mid-plane. Draw the line across an inside corner for a gusset, or between walls for a rib of a rib network."""
    from mtstudio.kernel.geometry_kernel import _carry, _num, _point, _unit, native_solid, spec_of
    points = [list(_point(p, 'points')) for p in raw.get('points') or []]
    if len(points) < 2:
        raise ValueError('A web needs a line of at least two points (its free edge)')
    origin, normal = [float(c) for c in raw['plane']['origin']], _unit(raw['plane']['normal'], 'Web')
    for point in points:
        if abs(sum((point[i] - origin[i]) * normal[i] for i in range(3))) > 1e-7:
            raise ValueError('Every point of the web line must lie in the plane (the web mid-plane)')
    thickness = _num(raw['thickness'], 'thickness', positive=True)
    return _carry(native_solid({'op': 'p1_web', 'solid': spec_of(raw['solid']), 'points': points, 'origin': origin, 'normal': normal,
                                'thickness': thickness}), raw['solid'])


def make_web(s):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakePolygon
    from OCP.BRepFeat import BRepFeat_MakeLinearForm
    from OCP.Geom import Geom_Plane
    from OCP.gp import gp_Dir, gp_Pnt, gp_Vec
    from mtstudio.kernel.geometry_kernel import build_shape
    base = build_shape(s['solid'])
    line = BRepBuilderAPI_MakePolygon()
    for point in s['points']:
        line.Add(gp_Pnt(*point))
    half = s['thickness'] / 2
    n = s['normal']
    maker = BRepFeat_MakeLinearForm(base, line.Wire(), Geom_Plane(gp_Pnt(*s['origin']), gp_Dir(*n)), gp_Vec(*[c * half for c in n]),
                                    gp_Vec(*[-c * half for c in n]), 1, True)
    maker.Perform()
    return _feature_result(maker, 'web')


# ---------------------------------------------------------------- glue
def op_glue(raw):
    """Glue: the tool joined to the target on the flat faces where they touch (Open CASCADE BRepFeat_Gluer), as when a boss or a block is
    set on a face: quicker than a union and the faces keep their identity. The solids must touch face to face and not overlap."""
    from mtstudio.kernel.geometry_kernel import _carry, native_solid, spec_of
    return _carry(native_solid({'op': 'p1_glue', 'target': spec_of(raw['target']), 'tool': spec_of(raw['tool'])}), raw['target'])


def make_glue(s):
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepClass import BRepClass_FaceClassifier
    from OCP.BRepFeat import BRepFeat_Gluer
    from OCP.GeomAbs import GeomAbs_Plane
    from OCP.TopAbs import TopAbs_IN, TopAbs_ON
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_kernel import _unique_faces, build_shape
    target, tool = build_shape(s['target']), build_shape(s['tool'])
    gluer = BRepFeat_Gluer(tool, target)
    bound = 0
    for new in _unique_faces(tool):
        if BRepAdaptor_Surface(new).GetType() != GeomAbs_Plane:
            continue
        centre, normal = _centre(new), _face_normal(new)
        for old in _unique_faces(target):
            surface = BRepAdaptor_Surface(old)
            if surface.GetType() != GeomAbs_Plane:
                continue
            other = _face_normal(old)
            if sum(a * b for a, b in zip(normal, other)) > -1 + 1e-9 or abs(surface.Plane().Distance(gp_Pnt(*centre))) > 1e-7:
                continue
            if BRepClass_FaceClassifier(old, gp_Pnt(*centre), 1e-7).State() in (TopAbs_IN, TopAbs_ON):
                gluer.Bind(new, old)
                bound += 1
                break
    if not bound:
        raise ValueError('The tool does not sit face to face on the target: glue needs a flat face of one lying on a flat face of the other')
    gluer.Build()
    return _feature_result(gluer, 'glue')


# ---------------------------------------------------------------- rest (plastic)
def op_rest(raw):
    """Rest: a ledge round the inside of a hollow part (a shelled case) that a lid or a circuit board rests on. The plane is the top of the
    ledge (its normal points up, out of the ledge); the ledge runs all round the cavity outline the plane cuts, `width` in from the wall and
    `depth` down from the plane, joined to the wall. With several cavities at that height, `at` names the one (a point inside it)."""
    from mtstudio.kernel.geometry_kernel import _carry, _num, _point, _unit, native_solid, spec_of
    spec = {'op': 'p1_rest', 'solid': spec_of(raw['solid']), 'origin': [float(c) for c in raw['plane']['origin']],
            'normal': _unit(raw['plane']['normal'], 'Rest'), 'width': _num(raw['width'], 'width', positive=True),
            'depth': _num(raw['depth'], 'depth', positive=True)}
    near = [list(_point(p, 'at')) for p in raw.get('at') or []]
    if near:
        spec['near'] = near
    return _carry(native_solid(spec), raw['solid'])


def make_rest(s):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
    from mtstudio.kernel.kernel_options import tuned_boolean
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset
    from mtstudio.kernel.offset_safe import SafeOffset
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.GeomAbs import GeomAbs_Arc
    from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
    from OCP.TopAbs import TopAbs_FACE, TopAbs_WIRE
    from OCP.TopExp import TopExp_Explorer
    from OCP.gp import gp_Pnt, gp_Vec
    from mtstudio.kernel.geometry_bodies import _limits
    from mtstudio.kernel.geometry_face_edit import _big_plane_face
    from mtstudio.kernel.geometry_kernel import _face_wires, _single_solid, build_shape
    from mtstudio.kernel.occ_compat import occ_face, occ_wire
    base = build_shape(s['solid'])
    limits = _limits([base])
    common = tuned_boolean(BRepAlgoAPI_Common, base, _big_plane_face(s['origin'], s['normal'], 4 * math.dist(limits[:3], limits[3:]) + 1.0))
    common.Build()
    cavities = []
    explorer = TopExp_Explorer(common.Shape(), TopAbs_FACE)
    while explorer.More():
        cavities += _face_wires(occ_face(explorer.Current()))[1]
        explorer.Next()
    if not cavities:
        raise ValueError('The plane cuts no hollow: put it inside a shelled part, below the rim, where it crosses the walls round a cavity')
    faces = [BRepBuilderAPI_MakeFace(wire, True).Face() for wire in cavities]
    if s.get('near'):
        from OCP.BRepClass import BRepClass_FaceClassifier
        from OCP.TopAbs import TopAbs_IN
        chosen = []
        for point in s['near']:
            dropped = [point[i] - sum((point[k] - s['origin'][k]) * s['normal'][k] for k in range(3)) * s['normal'][i] for i in range(3)]
            chosen += [face for face in faces if BRepClass_FaceClassifier(face, gp_Pnt(*dropped), 1e-7).State() == TopAbs_IN and face not in chosen]
        if not chosen:
            raise ValueError('No cavity outline holds the at point at the height of the plane')
        faces = chosen
    shape = base
    for face in faces:
        offset = SafeOffset(face, GeomAbs_Arc)
        offset.Perform(-s['width'])
        wires = TopExp_Explorer(offset.Shape(), TopAbs_WIRE)
        if offset.Shape().IsNull() or not wires.More():
            raise ValueError('The rest is wider than the cavity allows')
        inner = BRepBuilderAPI_MakeFace(occ_wire(wires.Current()), True).Face()
        ring = tuned_boolean(BRepAlgoAPI_Cut, face, inner)
        ring.Build()
        ledge = BRepPrimAPI_MakePrism(ring.Shape(), gp_Vec(*[-c * s['depth'] for c in s['normal']])).Shape()
        fuse = tuned_boolean(BRepAlgoAPI_Fuse, shape, ledge)
        fuse.Build()
        if not fuse.IsDone():
            raise ValueError('The rest could not be joined to the walls')
        shape = fuse.Shape()
    merge = ShapeUpgrade_UnifySameDomain(shape, True, True, True)
    merge.Build()
    return _single_solid(merge.Shape(), 'Rest')
