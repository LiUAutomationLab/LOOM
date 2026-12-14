"""Laws and options of the Open CASCADE sweep, loft and fillet builders that MT did not reach before:

- Fillet radius law (B3): a fillet whose radius follows a list of values spread evenly along each edge (BRepFilletAPI_MakeFillet with
  (parameter, radius) pairs, a Law_Interpol inside), and the cross-section shape of the blend (ChFi3d rational, quasi-angular, polynomial).
- Multi-section sweep and sweep laws (B4): several profiles along one path (BRepOffsetAPI_MakePipeShell.Add for each), or one profile scaled
  by a law along the path: linear (Law_Linear), S-curve (Law_S: flat at both ends) or smooth through a list of scales (Law_Interpol).
- Loft options (B5): ruled or smooth, smoothing, continuity, a loft to a point (an apex, AddVertex) and wire compatibility checks
  (BRepOffsetAPI_ThruSections, which runs BRepFill_CompatibleWires).
- Evolved sweep (B6): a profile carried round a closed planar outline with its corners worked out by offsetting
  (BRepOffsetAPI_MakeEvolved): mouldings, rails round a panel, a gutter round a roof.
- 3D arc (SC004): the exact circular arc through three points (GC_MakeArcOfCircle), as a Curve that sweeps and planes along a path follow
  exactly."""
from mtstudio.kernel.kernel_options import moved_shape
import math

TOLERANCE = 1e-9
FILLET_SHAPES = ('rational', 'quasi-angular', 'polynomial')
SCALE_LAWS = ('linear', 's-curve', 'smooth')
CONTINUITIES = ('C0', 'C1', 'C2')


def _xyz(p):
    return [p.X(), p.Y(), p.Z()]


# ---------------------------------------------------------------- 3D arc
def op_arc_3d(raw):
    """The circular arc from start through middle to end (Open CASCADE GC_MakeArcOfCircle): exact, in any plane. centre and radius are the
    circle's; the curve can be swept along, patterned along and cut along like any other path."""
    from OCP.GC import GC_MakeArcOfCircle
    from OCP.GCPnts import GCPnts_AbscissaPoint
    from OCP.GeomAdaptor import GeomAdaptor_Curve
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_kernel import _point
    a, m, b = (list(_point(raw[key], key)) for key in ('start', 'middle', 'end'))
    across = [(m[1] - a[1]) * (b[2] - a[2]) - (m[2] - a[2]) * (b[1] - a[1]), (m[2] - a[2]) * (b[0] - a[0]) - (m[0] - a[0]) * (b[2] - a[2]),
              (m[0] - a[0]) * (b[1] - a[1]) - (m[1] - a[1]) * (b[0] - a[0])]
    if math.sqrt(sum(c * c for c in across)) <= 1e-14 or min(math.dist(a, m), math.dist(m, b), math.dist(a, b)) <= TOLERANCE:
        raise ValueError('The three points lie on one line (or two are the same): no arc passes through them')
    maker = GC_MakeArcOfCircle(gp_Pnt(*a), gp_Pnt(*m), gp_Pnt(*b))
    if not maker.IsDone():
        raise ValueError('Open CASCADE could not make the arc')
    arc = maker.Value()
    circle = arc.BasisCurve().Circ()
    adaptor = GeomAdaptor_Curve(arc)
    length = GCPnts_AbscissaPoint.Length_s(adaptor)
    first, last = arc.FirstParameter(), arc.LastParameter()
    count = 33
    samples = [_xyz(arc.Value(first + (last - first) * i / (count - 1))) for i in range(count)]
    curve = {'backend': 'Open CASCADE', 'status': 'valid', 'valid': True, 'kind': 'interpolated arc', 'arc': [a, m, b], 'length': length,
             'closed': False, 'radius': circle.Radius(), 'segment_count': 1, 'points': [{'coordinates': p} for p in samples], 'samples': samples}
    return {'curve': curve, 'centre': {'coordinates': _xyz(circle.Location()), 'direction': _xyz(circle.Axis().Direction())},
            'radius': circle.Radius(), 'length': length}


# ---------------------------------------------------------------- fillet radius law
def op_fillet_law(raw):
    """Fillet with a radius law: the radius runs through `radii`, spread evenly from the start of each edge to its end (two values make a
    taper, three or more a smooth swell or waist), and `shape` sets the blend's cross-section (rational: a true circle; quasi-angular and
    polynomial: approximations Open CASCADE offers for hard cases). Edges are chosen by selector and narrowed by at, as in Fillet."""
    from mtstudio.kernel.geometry_kernel import _carry, _facing_of, _num, _point, native_solid, spec_of
    radii = [_num(r, 'radii', positive=True) for r in raw.get('radii') or []]
    if len(radii) < 2:
        raise ValueError('Give at least two radii (start and end of each edge); use Fillet for a constant radius')
    shape = str(raw.get('shape') or 'rational').strip().lower()
    if shape not in FILLET_SHAPES:
        raise ValueError(f"shape must be one of: {', '.join(FILLET_SHAPES)}")
    spec = {'op': 'p1_fillet_law', 'solid': spec_of(raw['solid']), 'selector': str(raw.get('selector') or 'all'), 'radii': radii, 'shape': shape}
    positions = [_num(t, 'positions') for t in raw.get('positions') or []]
    if positions:   # P11: where along each edge (0 = its start, 1 = its end) each radius holds, instead of spread evenly
        if len(positions) != len(radii):
            raise ValueError(f'Give one position for every radius ({len(radii)}), from 0 at the start of the edge to 1 at its end')
        if abs(positions[0]) > 1e-9 or abs(positions[-1] - 1) > 1e-9 or any(b <= a for a, b in zip(positions, positions[1:])):
            raise ValueError('positions must rise from 0 (the start of the edge) to 1 (its end)')
        spec['positions'] = positions
    values = raw.get('at') or []
    near = [list(_point(p, 'at')) for p in values]
    if near:
        spec['near'] = near
        if _facing_of(values):
            spec['facing'] = _facing_of(values)
    return _carry(native_solid(spec), raw['solid'])


def make_fillet_law(s):
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
    from OCP.ChFi3d import ChFi3d_Polynomial, ChFi3d_QuasiAngular, ChFi3d_Rational
    from OCP.gp import gp_Pnt2d
    from mtstudio.kernel.geometry_kernel import _bodies, _select_edges, build_shape
    try:
        from OCP.collections import Array1_gp_Pnt2d as Array      # 8.0
    except ImportError:
        from OCP.TColgp import TColgp_Array1OfPnt2d as Array
    base = build_shape(s['solid'])
    kind = {'rational': ChFi3d_Rational, 'quasi-angular': ChFi3d_QuasiAngular, 'polynomial': ChFi3d_Polynomial}[s['shape']]
    maker = BRepFilletAPI_MakeFillet(base, kind)
    radii = s['radii']
    for edge in _select_edges(base, s['selector'], s.get('near') or (), s.get('facing')):
        pairs = Array(1, len(radii))
        for index, radius in enumerate(radii):
            where = s['positions'][index] if s.get('positions') else index / (len(radii) - 1)
            pairs.SetValue(index + 1, gp_Pnt2d(where, radius))
        maker.Add(pairs, edge)
    try:
        maker.Build()
    except Exception as error:
        raise ValueError(f'The fillet law failed: a radius is too large for an edge ({error})') from error
    if not maker.IsDone() or not BRepCheck_Analyzer(maker.Shape()).IsValid():
        raise ValueError('The fillet law failed: a radius is too large for an edge, or the edges cannot be blended')
    return _bodies(maker.Shape(), 'Fillet law')


# ---------------------------------------------------------------- sweeps
def _outer_wire(profile):
    from OCP.BRepTools import BRepTools
    from mtstudio.kernel.geometry_features import profile_face
    return BRepTools.OuterWire_s(profile_face(profile))


def op_sweep_sections(raw):
    """Multi-section sweep: a path and the profiles it passes through, each used where it is drawn (draw them square to the path along it:
    the first at its start, the last at its end); the section changes smoothly from one to the next. With one profile, `scales` and `law`
    scale it along the path instead: linear from the first scale to the last, s-curve (flat at both ends, a smooth neck), or smooth through
    every value spread evenly along the path. Orientation follow turns the sections with the path; fixed keeps their direction."""
    from mtstudio.kernel.geometry_features import path_spec, profile_spec
    from mtstudio.kernel.geometry_kernel import _num, native_solid
    profiles = [profile_spec(p) for p in raw.get('profiles') or []]
    if not profiles:
        raise ValueError('Give at least one profile')
    if not isinstance(raw.get('path'), dict):
        raise ValueError('path is required')
    scales = [_num(v, 'scales', positive=True) for v in raw.get('scales') or []]
    law = str(raw.get('law') or 'linear').strip().lower()
    if law not in SCALE_LAWS:
        raise ValueError(f"law must be one of: {', '.join(SCALE_LAWS)}")
    if scales and len(profiles) > 1:
        raise ValueError('Scales shape one profile along the path; with several profiles the sections themselves set the size')
    if scales and len(scales) < 2:
        raise ValueError('Give at least two scales: at the start of the path and at its end')
    if law in ('linear', 's-curve') and len(scales) > 2:
        raise ValueError(f'The {law} law runs from one scale to another: give two scales, or use law smooth for more')
    orientation = str(raw.get('orientation') or 'follow').strip().lower()
    if orientation not in ('follow', 'fixed'):
        raise ValueError('orientation must be "follow" or "fixed"')
    spec = {'op': 'p1_sweep_sections', 'path': path_spec(raw['path']), 'profiles': profiles, 'orientation': orientation}
    if scales and any(abs(v - 1) > 1e-12 for v in scales):
        spec.update({'scales': scales, 'law': law})
    return native_solid(spec)


def _scale_law(scales, law, first, last):
    if law == 'linear':
        from OCP.Law import Law_Linear
        result = Law_Linear()
        result.Set(first, scales[0], last, scales[-1])
        return result
    if law == 's-curve':
        from OCP.Law import Law_S
        result = Law_S()
        result.Set(first, scales[0], last, scales[-1])
        return result
    from OCP.Law import Law_Interpol
    from mtstudio.kernel.occ_compat import _collections
    collections = _collections()
    from OCP.gp import gp_Pnt2d
    values = collections.Array1_gp_Pnt2d(1, len(scales)) if collections else __import__('OCP.TColgp', fromlist=['x']).TColgp_Array1OfPnt2d(1, len(scales))
    for index, value in enumerate(scales):
        values.SetValue(index + 1, gp_Pnt2d(first + (last - first) * index / (len(scales) - 1), value))
    result = Law_Interpol()
    result.Set(values, False)
    return result


def make_sweep_sections(s):
    from OCP.BRepAdaptor import BRepAdaptor_CompCurve
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipeShell
    from mtstudio.kernel.geometry_construct import curve_wire
    from mtstudio.kernel.geometry_kernel import _single_solid, _sound_solid
    from OCP.BRepBuilderAPI import BRepBuilderAPI_RightCorner, BRepBuilderAPI_RoundCorner
    spine = curve_wire(s['path'])
    wires = [_outer_wire(profile) for profile in s['profiles']]
    for transition in (BRepBuilderAPI_RoundCorner, BRepBuilderAPI_RightCorner):    # a mitre where a rounded corner of a polyline path cannot be built
        pipe = BRepOffsetAPI_MakePipeShell(spine)
        pipe.SetTransitionMode(transition)
        if s['orientation'] == 'fixed':
            pipe.SetMode(False)        # a fixed trihedron: the sections keep their direction
        else:
            pipe.SetMode(True)         # corrected Frenet: the sections turn with the path, without the Frenet flips
        if s.get('scales'):
            reach = BRepAdaptor_CompCurve(spine)
            pipe.SetLaw(wires[0], _scale_law(s['scales'], s['law'], reach.FirstParameter(), reach.LastParameter()), False, False)
        else:
            for wire in wires:
                pipe.Add(wire, False, False)
        try:
            pipe.Build()
        except Exception:
            continue
        if pipe.IsDone() and pipe.MakeSolid() and _sound_solid(pipe.Shape()):
            return _single_solid(pipe.Shape(), 'Sweep')
    raise ValueError('The sweep failed: check that each profile is square to the path where it sits, the first at the start and the last at the end, '
                     'and that the sections have the same number of sides or are all smooth')


# ---------------------------------------------------------------- loft options
def op_loft_options(raw):
    """Loft with options: a solid through the profiles in order (BRepOffsetAPI_ThruSections). ruled makes flat sides between sections
    (otherwise a smooth skin); smoothing and continuity (C0, C1, C2) tune the smooth skin; startPoint and endPoint close the loft to a
    point (a nose, a spire, a pyramid); compatible checks the sections and turns their start points so the skin does not twist."""
    from mtstudio.kernel.geometry_features import profile_spec
    from mtstudio.kernel.geometry_kernel import _point, native_solid
    from mtstudio.kernel.geometry_upto import flag
    profiles = [profile_spec(p) for p in raw.get('profiles') or []]
    start = list(_point(raw['startPoint'], 'startPoint')) if isinstance(raw.get('startPoint'), dict) else None
    end = list(_point(raw['endPoint'], 'endPoint')) if isinstance(raw.get('endPoint'), dict) else None
    if len(profiles) + (start is not None) + (end is not None) < 2 or not profiles:
        raise ValueError('A loft needs at least two sections, or one section and a point to close to')
    continuity = str(raw.get('continuity') or 'C2').strip().upper()
    if continuity not in CONTINUITIES:
        raise ValueError(f"continuity must be one of: {', '.join(CONTINUITIES)}")
    spec = {'op': 'p1_loft_options', 'profiles': profiles, 'ruled': flag(raw.get('ruled')), 'smoothing': flag(raw.get('smoothing')),
            'continuity': continuity, 'compatible': raw.get('compatible') is None or flag(raw.get('compatible'))}
    if start is not None:
        spec['start'] = start
    if end is not None:
        spec['end'] = end
    for key, point in (('start', start), ('end', end)):
        tangent = _end_tangent(raw, key)
        if tangent:
            if point is not None:
                raise ValueError(f'The {key} tangent cannot be set while the loft closes to a {key} point (a point has no section to leave along a direction)')
            spec[key + 'Tangent'] = tangent
    return native_solid(spec)


TANGENT_MODES = ('none', 'normal', 'vector')


def _end_tangent(raw, key):
    """The lead-in asked for at one end of a loft ('start' or 'end'), or None when there is none (magnitude 0 or direction none: the
    loft is then built exactly as before). {'length': metres, 'vector': [x, y, z] or None for the section's normal}."""
    from mtstudio.kernel.geometry_kernel import _num, _point
    mode = str(raw.get(key + 'Direction') or 'normal').strip().lower()
    if mode not in TANGENT_MODES:
        raise ValueError(f"{key}Direction must be one of: {', '.join(TANGENT_MODES)}")
    length = _num(raw.get(key + 'Tangent') or 0.0, key + 'Tangent')
    if length < 0:
        raise ValueError(f'{key}Tangent must not be negative')
    if mode == 'none' or length <= 0:
        return None
    vector = None
    if mode == 'vector':
        if not isinstance(raw.get(key + 'Vector'), dict):
            raise ValueError(f'{key}Direction vector needs {key}Vector (a point whose coordinates are read as the direction)')
        vector = list(_point(raw[key + 'Vector'], key + 'Vector'))
        if math.sqrt(sum(c * c for c in vector)) < 1e-12:
            raise ValueError(f'{key}Vector must not be zero')
    return {'length': length, 'vector': vector}


def _lead_in_wire(wire, face, tangent, other_face, key):
    """A copy of a loft's end section moved along its tangent direction by the tangent length: put in as an extra section, the skin has to
    leave the end along that direction and stay that long on it before it bends toward the next section."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from OCP.GeomAbs import GeomAbs_Plane
    from OCP.gp import gp_Trsf, gp_Vec
    here, there = GProp_GProps(), GProp_GProps()
    BRepGProp.SurfaceProperties_s(face, here)
    BRepGProp.SurfaceProperties_s(other_face, there)
    a, b = here.CentreOfMass(), there.CentreOfMass()
    toward = [b.X() - a.X(), b.Y() - a.Y(), b.Z() - a.Z()]
    if tangent['vector'] is not None:
        direction = list(tangent['vector'])
    else:
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() != GeomAbs_Plane:
            raise ValueError(f'The {key} tangent along the normal needs a flat section: use a direction vector instead')
        axis = surface.Plane().Axis().Direction()
        direction = [axis.X(), axis.Y(), axis.Z()]
    size = math.sqrt(sum(c * c for c in direction))
    direction = [c / size for c in direction]
    along = sum(c * t for c, t in zip(direction, toward))
    if tangent['vector'] is None and along < 0:      # the normal has two sides: take the one that heads into the loft
        direction, along = [-c for c in direction], -along
    if along <= 1e-9:
        raise ValueError(f'The {key} tangent points away from the loft: choose a direction that heads toward the next section')
    if tangent['length'] >= along - 1e-9:
        raise ValueError(f"The {key} tangent ({tangent['length'] * 1000:g} mm along its direction) reaches the next section ({along * 1000:g} mm): make it shorter")
    move = gp_Trsf()
    move.SetTranslation(gp_Vec(*[c * tangent['length'] for c in direction]))
    from OCP.TopLoc import TopLoc_Location
    from OCP.TopoDS import TopoDS
    return TopoDS.Wire(wire.Moved(TopLoc_Location(move)))


def make_loft_options(s):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections
    from OCP.GeomAbs import GeomAbs_C0, GeomAbs_C1, GeomAbs_C2
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_kernel import _single_solid, _sound_solid
    loft = BRepOffsetAPI_ThruSections(True, s['ruled'], 1e-6)
    loft.CheckCompatibility(s['compatible'])
    loft.SetSmoothing(s['smoothing'])
    loft.SetContinuity({'C0': GeomAbs_C0, 'C1': GeomAbs_C1, 'C2': GeomAbs_C2}[s['continuity']])
    if s.get('start'):
        loft.AddVertex(BRepBuilderAPI_MakeVertex(gp_Pnt(*s['start'])).Vertex())
    sections = [_outer_wire(profile) for profile in s['profiles']]
    if s.get('startTangent') or s.get('endTangent'):
        from mtstudio.kernel.geometry_features import profile_face
        if len(sections) < 2:
            raise ValueError('A loft tangent needs at least two sections')
        faces = [profile_face(profile) for profile in s['profiles']]
        first, last = sections[0], sections[-1]
        if s.get('startTangent'):     # an extra section just inside the first end: the skin leaves along the tangent
            sections.insert(1, _lead_in_wire(first, faces[0], s['startTangent'], faces[1], 'start'))
        if s.get('endTangent'):
            sections.insert(len(sections) - 1, _lead_in_wire(last, faces[-1], s['endTangent'], faces[-2], 'end'))
    for wire in sections:
        loft.AddWire(wire)
    if s.get('end'):
        loft.AddVertex(BRepBuilderAPI_MakeVertex(gp_Pnt(*s['end'])).Vertex())
    loft.Build()
    if not loft.IsDone() or not _sound_solid(loft.Shape()):
        raise ValueError('The loft failed: check that the sections do not cross and that they are in order along the loft')
    return _single_solid(loft.Shape(), 'Loft')


# ---------------------------------------------------------------- evolved sweep
def _newell(points):
    normal = [0.0, 0.0, 0.0]
    for a, b in zip(points, points[1:] + points[:1]):
        normal[0] += (a[1] - b[1]) * (a[2] + b[2])
        normal[1] += (a[2] - b[2]) * (a[0] + b[0])
        normal[2] += (a[0] - b[0]) * (a[1] + b[1])
    size = math.sqrt(sum(c * c for c in normal))
    return [c / size for c in normal] if size > 1e-15 else None


def op_evolved_sweep(raw):
    """Evolved sweep (Open CASCADE BRepOffsetAPI_MakeEvolved): a profile carried round a closed planar outline (points, going anticlockwise
    seen from the side the profile rises toward), with every corner worked out by offsetting the outline: inside corners stay sharp, outside
    corners are rounded. The profile is a closed outline written in the outline's own section: x is how far out from the outline (negative
    is inward), z how far up. A picture-frame moulding, a rail round a panel, a gutter or a kerb round a roof or a plot."""
    from mtstudio.kernel.geometry_kernel import _point, native_solid
    path = [list(_point(p, 'points')) for p in raw.get('points') or []]
    if len(path) > 2 and math.dist(path[0], path[-1]) <= TOLERANCE:
        path.pop()
    if len(path) < 3:
        raise ValueError('The outline needs at least three points (it is closed for you)')
    normal = _newell(path)
    if normal is None:
        raise ValueError('The outline points lie on one line')
    if max(abs(sum((p[i] - path[0][i]) * normal[i] for i in range(3))) for p in path) > 1e-7:
        raise ValueError('The outline points must lie in one plane')
    profile = [list(_point(p, 'profile')) for p in raw.get('profile') or []]
    if len(profile) > 2 and math.dist(profile[0], profile[-1]) <= TOLERANCE:
        profile.pop()
    if len(profile) < 3:
        raise ValueError('The profile needs at least three points (x out, z up; it is closed for you)')
    return native_solid({'op': 'p1_evolved', 'path': path, 'normal': normal, 'profile': [[p[0], p[2]] for p in profile]})


def make_evolved(s):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon, BRepBuilderAPI_Transform
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeEvolved
    from OCP.GeomAbs import GeomAbs_Arc
    from OCP.gp import gp_Ax3, gp_Dir, gp_Pnt, gp_Trsf
    from mtstudio.kernel.geometry_kernel import _single_solid, _sound_solid
    # built in a frame where the outline lies in XY and its normal is +Z, then carried back: Open CASCADE reads the profile in that frame
    origin, normal = s['path'][0], s['normal']
    local = gp_Trsf()
    local.SetTransformation(gp_Ax3(gp_Pnt(*origin), gp_Dir(*normal)))     # world -> outline frame
    outline = BRepBuilderAPI_MakePolygon()
    for point in s['path']:
        outline.Add(gp_Pnt(*point).Transformed(local))
    outline.Close()
    spine = BRepBuilderAPI_MakeFace(outline.Wire(), True).Face()
    section = BRepBuilderAPI_MakePolygon()
    for x, z in s['profile']:
        section.Add(gp_Pnt(-x, 0.0, z))      # Open CASCADE takes +x of the profile inward for an anticlockwise outline
    section.Close()
    try:
        maker = BRepOffsetAPI_MakeEvolved(spine, section.Wire(), GeomAbs_Arc, False, True, False, 1e-7)
        maker.Build()
    except Exception as error:
        raise ValueError(f'Open CASCADE could not build the evolved sweep ({type(error).__name__}{": " + str(error).strip() if str(error).strip() else ""}): check that the profile is no wider than the outline allows') from error
    if not maker.IsDone() or maker.Shape().IsNull():
        raise ValueError('The evolved sweep failed: the profile may be wider than the outline allows')
    # the faces Open CASCADE gives back can leave seams open where a profile corner sits on the outline: sewn into one closed skin
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Sewing
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.geometry_face_edit import as_solid
    from mtstudio.kernel.kernel_options import sewing as new_sewing
    sewing = new_sewing()
    explorer = TopExp_Explorer(maker.Shape(), TopAbs_FACE)
    while explorer.More():
        sewing.Add(explorer.Current())
        explorer.Next()
    sewing.Perform()
    if sewing.NbFreeEdges():
        raise ValueError('The evolved sweep left the skin open: the profile may be wider than the outline allows')
    solid = as_solid(sewing.SewedShape(), 'Evolved sweep')
    if not _sound_solid(solid):
        raise ValueError('The evolved sweep failed: the profile may be wider than the outline allows')
    back = moved_shape(solid, local.Inverted())
    return _single_solid(back, 'Evolved sweep')
