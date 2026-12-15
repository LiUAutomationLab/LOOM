"""Part-modelling options of the design-tools audit, batch 7 (2026-12-08): new optional inputs on existing operations, each left at its
default giving the operation exactly as it was. The operations are extended in ops/part_feature_options.py; the geometry is here.

* Bodies (PF-021, PF-051, PF-052): a cut that acts on chosen bodies of a multi-body part only (feature scope), a split that keeps only the
  pieces you name, Remove body turned round into Keep body (geometry_bodies.op_remove_bodies reads its mode).
* Offset from surface (PF-041): offsetMode "offset" makes a true offset of the face (along its own normals, so a curved face keeps its gap
  everywhere) where "translate" (the default, as before) slides it along the extrusion; flipOffset turns the offset the other way.
* Rib (PF-044): the thickness on one side of the path, and a draft on its two long walls.
* Fillet by chord width (PF-046) and Chamfer measured as an offset face (PF-047): each edge's radius or setback worked out from the angle
  between its faces (face_angle_at); Chamfer keeps features as Fillet does; Corner chamfer takes three distances.
* Up to next / up to body (PF-020): an offset past the faces met (or short of them), and Extrude up to next with an operation of its own.
* Selected contours (PF-022): Extrude only the sketch regions a point falls in. Thin revolve and an angle past an up-to end (PF-023).
* Solid sweep (PF-024): a ball or end-mill tool body moved along a path, cut from the targets; Sweep merge tangent faces.
* Thin loft with open ends and a loft along a centreline (PF-025).

What Open CASCADE's fillet cannot do (Audit PF-046, assessed 2026-12-08 on OCP 7.x, BRepFilletAPI_MakeFillet / ChFi3d):

* Conic (rho) profile. ChFi3d_FilletShape has three values, ChFi3d_Rational, ChFi3d_QuasiAngular and ChFi3d_Polynomial, and all three
  approximate a circular cross-section: they change how the circle is represented (exact rational, or polynomial), not its shape. There is
  no rho / conic parameter and no curvature-continuous (G2) section in the blend engine (BlendFunc has only circular sections: ConstRad,
  EvolRad, CSCircular, and chamfers). Built in MT since round 4 (2026-12-09, fillet_profile_wrap): profile "conic" with rho makes the
  section a rational quadratic Bezier, swept along the edge by geometry_fillet_sections.trimmed_fillet as the G2 option's sections are, so
  it works for straight edges and circular rims between flat faces (or a coaxial cylinder or cone). A conic on a curved edge or between
  freeform faces would need a new blend surface (a rolling conic, with its own corner patches), which OCC does not provide: those edges
  say so and are left to the circular fillet.
* Chord width. Not an OCC option, but it follows from the radius: at faces an angle a apart the chord is 2 r cos(a / 2). fillet_chord_wrap
  turns it into a radius per edge. Re-checked 2026-12-09 (round 3): where the angle changes along an edge, the radius is given as a law
  through 17 (parameter, radius) pairs (BRepFilletAPI_MakeFillet.Add(Array1 of gp_Pnt2d, edge)), so the chord holds along the edge to the
  law's interpolation, not only at the middle (geometry_round3_features.add_chord_fillet; checked in tests/test_audit_r3_features.py).
* Overflow type (keep edge / keep surface) and hold line. ChFi3d decides by itself how a blend that runs past a face boundary is
  resolved, and there is no input for it; a hold line (the blend's edge following a given curve) would need a radius law driven by the
  distance to that curve, which BRepFilletAPI_MakeFillet's SetRadius(law) can take only as a function of the edge parameter, not of a curve.
  So overflow and hold line stay out of reach; the variable-radius and law fillets (FilletEdgesVariable, FilletLaw) are the nearest.
  Re-checked 2026-12-09 (round 3) on the OCP in the venv: BRepFilletAPI_MakeFillet offers Add / SetRadius (constant, linear, Law_Function or
  (parameter, radius) pairs, all functions of the contour parameter), SetParams (tolerances), SetContinuity, SetFilletShape (Rational /
  QuasiAngular / Polynomial) and Simulate / Sect for inspection, and nothing that names an overflow rule or a curve for the blend to keep to.
  A hold line could be imitated by sampling: for each station along the edge, the radius whose contact line meets the hold curve, set as
  (parameter, radius) pairs; that is not built, as the contact line of a given radius is found only by building the fillet (Simulate).
"""
from __future__ import annotations

import math


def _pts(raw, key):
    from mtstudio.kernel.geometry_kernel import _point
    return [list(_point(point, key)) for point in raw.get(key) or []]


def word(raw, key, allowed, default):
    text = str(raw.get(key) if raw.get(key) is not None else default).strip().strip('"').lower()
    if text not in allowed:
        raise ValueError(f"{key} must be one of: {', '.join(allowed)}")
    return text


# ---------------------------------------------------------------- bodies: feature scope, keep after a split
def body_count(solid):
    from mtstudio.kernel.geometry_bodies import solids_of
    from mtstudio.kernel.geometry_kernel import shape_of
    return len(solids_of(shape_of(solid)))


def chosen_bodies(solid, near, keep):
    """The bodies of `solid` the points name (keep) or the others (not keep), as a solid of their own (Remove body's build, so it is cached
    and named the same way)."""
    from mtstudio.kernel.geometry_kernel import _carry, native_solid, spec_of
    spec = {'op': 'p1_remove_bodies', 'solid': spec_of(solid), 'near': near}
    if keep:
        spec['keep'] = True
    return _carry(native_solid(spec), solid)


def make_compound(s):
    """Every body of every part, side by side as one multi-body result (no Boolean: bodies that touch stay separate bodies)."""
    from mtstudio.kernel.geometry_bodies import compound, solids_of
    from mtstudio.kernel.geometry_kernel import _bodies, build_shape
    bodies = [body for part in s['parts'] for body in solids_of(build_shape(part))]
    return _bodies(compound(bodies) if len(bodies) > 1 else bodies[0], 'Bodies')


def scope_wrap(impl):
    """Feature scope (Audit PF-021): `scopeAt` names the bodies of a multi-body solid the cut acts on (a click on each); the other bodies are
    left as they are and stay in the result. Empty (the default) cuts every body, as before."""
    def run(raw):
        near = _pts(raw, 'scopeAt')
        if not near:
            return impl(raw)
        from mtstudio.kernel.geometry_bodies import picked_bodies, solids_of
        from mtstudio.kernel.geometry_kernel import _carry, native_solid, shape_of, spec_of
        solid = raw['solid']
        bodies = solids_of(shape_of(solid))
        if len(picked_bodies(bodies, near)) >= len(bodies):     # every body is in scope: the cut as it always was
            return impl({**raw, 'scopeAt': []})
        inside, outside = chosen_bodies(solid, near, True), chosen_bodies(solid, near, False)
        narrowed = {**raw, 'solid': inside, 'scopeAt': []}
        if raw.get('axisAt') and not isinstance(raw.get('axisSolid'), dict):    # a click for the axis (Revolve cut) may be on any body
            narrowed['axisSolid'] = solid
        made = impl(narrowed)
        return _carry(native_solid({'op': 'b7_compound', 'parts': [spec_of(made), spec_of(outside)]}), solid)
    return run


def split_keep_wrap(impl):
    """Split by surface keeps only the pieces `keepAt` names (Audit PF-051: SolidWorks' Split keeps the bodies you tick); empty keeps them
    all, as before. solid, parts and count all give the kept pieces."""
    def run(raw):
        near = _pts(raw, 'keepAt')
        made = impl(raw)
        if not near:
            return made
        from mtstudio.kernel.geometry_bodies import picked_bodies
        from mtstudio.kernel.geometry_kernel import shape_of
        whole = made['solid']
        named = picked_bodies([shape_of(part) for part in made['parts']], near, 'piece')
        parts = [part for index, part in enumerate(made['parts']) if index in named]
        return {'solid': chosen_bodies(whole, near, True), 'parts': parts, 'count': len(parts)}
    return run


# ---------------------------------------------------------------- up to next: operation and offset
UP_TO_NEXT_OPERATIONS = ('join', 'new', 'cut', 'intersect')


def up_to_next_wrap(impl):
    """Extrude up to next with an operation and an offset (Audit PF-020). join (the default) fuses the run with the solid, as it always did;
    new keeps the run as a body of its own; cut and intersect act on the targets. offset ends the run that far past the face it meets
    (negative: short of it). Left at join and 0 the operation runs as before."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _num
        operation = word(raw, 'operation', UP_TO_NEXT_OPERATIONS, 'join')
        offset = _num(raw.get('offset', 0.0) or 0.0, 'offset')
        if operation == 'join' and abs(offset) <= 1e-12:
            return impl(raw)
        from mtstudio.kernel.geometry_feature_options import apply_operation
        from mtstudio.kernel.geometry_upto import op_up_to_body
        made = op_up_to_body(raw)
        if operation == 'new':
            return made
        targets = [solid for solid in (raw.get('targets') or []) if isinstance(solid, dict)]
        if operation == 'join':
            targets = [raw['solid'], *targets]
        return apply_operation(made, {**raw, 'operation': operation, 'targets': targets}, 'Extrude up to next')
    return run


# ---------------------------------------------------------------- offset from surface: translate or a true offset
OFFSET_MODES = ('translate', 'offset')


def offset_options(raw, spec, offset_key='offset'):
    """Reads offsetMode and flipOffset (Audit PF-041) into the build spec of an up-to-face end: flip turns spec[offset_key] round, and
    offsetMode "offset" is written only when it is not the default, so old builds keep their spec (and their cache key)."""
    from mtstudio.kernel.geometry_upto import flag
    mode = word(raw, 'offsetMode', OFFSET_MODES, 'translate')
    if flag(raw.get('flipOffset')) and spec.get(offset_key):
        spec[offset_key] = -spec[offset_key]
    if mode == 'offset' and spec.get(offset_key):
        spec['offsetMode'] = 'offset'
    return spec


def offset_face_along(face, distance, travel):
    """The face offset `distance` along its own normals (Open CASCADE BRepOffset_MakeSimpleOffset), the side chosen so that a positive
    distance moves it further along `travel` (past the face) and a negative one back toward the profile."""
    from OCP.BRepGProp import BRepGProp
    from OCP.BRepOffset import BRepOffset_MakeSimpleOffset
    from OCP.GProp import GProp_GProps
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_face

    def along(shape):
        props = GProp_GProps()
        BRepGProp.SurfaceProperties_s(shape, props)
        c = props.CentreOfMass()
        return c.X() * travel[0] + c.Y() * travel[1] + c.Z() * travel[2]

    def made(signed):
        maker = BRepOffset_MakeSimpleOffset(face, signed)
        maker.Perform()
        if not maker.IsDone():
            raise ValueError(f'Open CASCADE could not offset the face ({maker.GetError()}): use offsetMode translate')
        explorer = TopExp_Explorer(maker.GetResultShape(), TopAbs_FACE)
        if not explorer.More():
            raise ValueError('The offset of the face gave no surface: use offsetMode translate')
        return occ_face(explorer.Current())

    first = made(distance)
    if (along(first) - along(face)) * distance >= 0:
        return first
    return made(-distance)


# ---------------------------------------------------------------- Extrude from a surface
def make_from_face(s):
    """Extrude from a surface (Audit PF-042): the tool, grown back past the face, is split by the face; the piece that holds the back end is
    dropped and the rest kept, so the extrusion starts on the face, flat or curved."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse, BRepAlgoAPI_Splitter
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from mtstudio.kernel.geometry_kernel import _bodies, _select_faces, build_shape
    from mtstudio.kernel.geometry_upto import _pieces, _run
    from mtstudio.kernel.occ_compat import list_of_shape
    tool, holder = build_shape(s['solid']), build_shape(s['holder'])
    faces = _select_faces(holder, '', s['near'], s.get('facing'))
    if len(faces) != 1:
        raise ValueError(f'From surface: the point names {len(faces)} faces; pick a point on one face')
    splitter = BRepAlgoAPI_Splitter()
    arguments, tools = list_of_shape(), list_of_shape()
    arguments.Append(tool)
    tools.Append(faces[0])
    splitter.SetArguments(arguments)
    splitter.SetTools(tools)
    splitter.Build()
    pieces = _pieces(splitter.Shape())
    if len(pieces) < 2:
        raise ValueError('From surface: the face does not cross the whole profile, so the extrusion cannot start on it: pick a face that covers '
                         'the profile, or start from a plane')
    direction = s['direction']

    def along(shape):
        props = GProp_GProps()
        from mtstudio.kernel.occ_compat import volume_properties
        volume_properties(shape, props)
        c = props.CentreOfMass()
        return c.X() * direction[0] + c.Y() * direction[1] + c.Z() * direction[2]

    pieces.sort(key=along)
    kept = pieces[1:]
    made = kept[0]
    for piece in kept[1:]:
        made = _run(BRepAlgoAPI_Fuse, made, piece, 'Extrude from surface')
    return _bodies(made, 'Extrude from surface')


# ---------------------------------------------------------------- rib: one-sided thickness and draft
RIB_SIDES = ('both', 'first', 'second')


def _unit3(v):
    size = math.sqrt(sum(c * c for c in v))
    if size <= 1e-15:
        raise ValueError('The rib path has two points in the same place')
    return [c / size for c in v]


def _cross3(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _rib_offsets(points, normal, half):
    """The mitred in-plane offset of each path point, as op_rib makes the rib's two sides (half a thickness from the path, square to it)."""
    sides = [_unit3(_cross3(normal, [b - a for a, b in zip(p, q)])) for p, q in zip(points, points[1:])]
    offsets = []
    for index in range(len(points)):
        if index == 0:
            offsets.append([half * c for c in sides[0]])
        elif index == len(points) - 1:
            offsets.append([half * c for c in sides[-1]])
        else:
            bisector = _unit3([a + b for a, b in zip(sides[index - 1], sides[index])])
            cosine = sum(a * b for a, b in zip(bisector, sides[index]))
            if cosine < 0.2:
                raise ValueError('The rib path bends too sharply to give a clean corner at this thickness')
            offsets.append([half / cosine * c for c in bisector])
    return offsets, sides


def rib_wrap(impl):
    """Rib with the thickness on one side of the path and a draft (Audit PF-044, SolidWorks' Rib: first side / both sides / second side, and a
    draft angle). side "both" (the default) centres the wall on the path as before; first and second put the whole thickness on one side (the
    first is the side `flip` of the in-plane normal would not choose: the left of the path looking from the plane normal). draft leans the two
    long walls so the rib narrows away from the sketch plane (Open CASCADE BRepOffsetAPI_DraftAngle, neutral plane the sketch plane); for a
    rib grown along the plane normal only, and not with extend yet."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import KERNEL, _num, _path_points
        from mtstudio.kernel.geometry_curves_solids import native_polyline
        from mtstudio.kernel.geometry_upto import flag
        side = word(raw, 'side', RIB_SIDES, 'both')
        draft = _num(raw.get('draft', 0.0) or 0.0, 'draft')
        if side == 'both' and abs(draft) <= 1e-12:
            return impl(raw)
        thickness = _num(raw['thickness'], 'thickness', positive=True)
        normal = _unit3([float(c) for c in raw['plane']['normal']])
        direction = str(raw.get('direction') or 'normal').strip().strip('"').lower()
        points = [list(p) for p in _path_points(raw['path'])]
        shifted = dict(raw)
        if side != 'both':
            sign = 1.0 if side == 'first' else -1.0
            if direction == 'normal':      # the path moved half a thickness to one side, mitred at the corners
                offsets, _ = _rib_offsets(points, normal, thickness / 2)
                shifted['path'] = native_polyline([{'coordinates': [p + sign * o for p, o in zip(point, offset)]} for point, offset in zip(points, offsets)])
            else:                          # in the plane: the thickness is along the normal, so the path and plane move along it
                move = [sign * thickness / 2 * c for c in normal]
                shifted['path'] = native_polyline([{'coordinates': [p + m for p, m in zip(point, move)]} for point in points])
                shifted['plane'] = {**raw['plane'], 'origin': [float(o) + m for o, m in zip(raw['plane']['origin'], move)]}
        if abs(draft) <= 1e-12:
            return impl(shifted)
        if direction != 'normal':
            raise ValueError('A draft on a rib laid in the plane is not made: set direction to normal, or the draft to 0')
        if flag(raw.get('extend')):
            raise ValueError('A drafted rib with extend is not made yet: clear extend, or the draft')
        from mtstudio.kernel.geometry_feature_options import apply_operation
        alone = impl({**shifted, 'operation': 'new', 'targets': []})
        depth = _num(raw['depth'], 'depth')
        if flag(raw.get('flip')):
            depth = -depth
        up = [c if depth > 0 else -c for c in normal]
        path = [list(p) for p in _path_points(shifted['path'])]
        offsets, sides = _rib_offsets(path, normal, thickness / 2)
        at = []
        for (p, q), across in zip(zip(path, path[1:]), sides):     # a point on each long wall, half way up
            middle = [(a + b) / 2 + abs(depth) / 2 * u for a, b, u in zip(p, q, up)]
            at += [{'coordinates': [m + thickness / 2 * c for m, c in zip(middle, across)]}, {'coordinates': [m - thickness / 2 * c for m, c in zip(middle, across)]}]
        neutral = {'origin': [float(c) for c in raw['plane']['origin']], 'normal': up}
        drafted = KERNEL['draftFaces'][3]({'solid': alone, 'selector': '', 'at': at, 'angle': draft, 'neutral': neutral})
        return apply_operation(drafted, raw, 'Rib')
    return run


# ---------------------------------------------------------------- blends sized by the angle at each edge: fillet chord width, offset-face chamfer
def face_angle_at(base, edge, fraction=0.5):
    """The angle between the two faces at an edge, on the side the blend fills (90 degrees at a box edge, inside or outside corner), measured
    at the middle of the edge from the faces' normals there."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepLProp import BRepLProp_SLProps
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAPI import GeomAPI_ProjectPointOnSurf
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_REVERSED
    from OCP.TopExp import TopExp
    from mtstudio.kernel.occ_compat import occ_face, shape_ancestor_map
    ancestors = shape_ancestor_map()
    TopExp.MapShapesAndAncestors_s(base, TopAbs_EDGE, TopAbs_FACE, ancestors)
    faces = []
    for face in ancestors.FindFromKey(edge):
        face = occ_face(face)
        if not any(face.IsSame(other) for other in faces):
            faces.append(face)
    if len(faces) != 2:
        raise ValueError('An edge picked does not lie between two faces, so it has no angle to size the blend by')
    curve = BRepAdaptor_Curve(edge)
    # at `fraction` of the way along the edge's parameter (the middle by default; chord width samples it along the edge, round 3)
    middle = curve.Value(curve.FirstParameter() + fraction * (curve.LastParameter() - curve.FirstParameter()))
    normals = []
    for face in faces:
        projection = GeomAPI_ProjectPointOnSurf(middle, BRep_Tool.Surface_s(face))
        u, v = projection.LowerDistanceParameters()
        props = BRepLProp_SLProps(BRepAdaptor_Surface(face), u, v, 1, 1e-9)
        if not props.IsNormalDefined():
            raise ValueError('A face at an edge picked has no normal at the edge, so the blend cannot be sized by the angle there')
        n = props.Normal()
        sign = -1.0 if face.Orientation() == TopAbs_REVERSED else 1.0
        normals.append([sign * n.X(), sign * n.Y(), sign * n.Z()])
    cosine = max(-1.0, min(1.0, sum(a * b for a, b in zip(*normals))))
    angle = math.pi - math.acos(cosine)
    if angle < 1e-3 or angle > math.pi - 1e-3:
        raise ValueError('The faces at an edge picked are tangent (or folded flat), so there is no corner to size the blend by')
    return angle


def blend_size(measure, size, angle):
    """The fillet radius for a chord width, or the chamfer setback along each face for an offset-face distance, at faces `angle` apart."""
    if measure == 'chord':        # the chord between the two tangent lines: 2 r cos(angle / 2)
        return size / (2 * math.cos(angle / 2))
    return size / math.tan(angle / 2)      # offset face: the faces moved in by size meet over a line `size / tan(angle / 2)` in from the edge


def make_angle_blend(s):
    """Fillet by chord width / chamfer by offset face (Audit PF-046, PF-047): the edges chosen as Fillet and Chamfer choose them, each given
    its own radius or setback from the angle between its faces, in one Open CASCADE fillet or chamfer."""
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.BRepFilletAPI import BRepFilletAPI_MakeChamfer, BRepFilletAPI_MakeFillet
    from mtstudio.kernel.geometry_kernel import _bodies, _nearest_edges, _select_edges, _unique_edges, build_shape
    base = build_shape(s['solid'])
    edges = _select_edges(base, s.get('selector', 'all'), s.get('near') or (), s.get('facing'))
    if s.get('except_near'):
        left_out = _nearest_edges(base, _unique_edges(base), s['except_near'], None)
        edges = [edge for edge in edges if not any(edge.IsSame(other) for other in left_out)]
    if not edges:
        raise ValueError('No edges are left to treat')
    kind = s['kind']
    builder = (BRepFilletAPI_MakeFillet if kind == 'fillet' else BRepFilletAPI_MakeChamfer)(base)
    for edge in edges:
        if kind == 'fillet' and s['measure'] == 'chord':
            from mtstudio.kernel.geometry_round3_features import add_chord_fillet
            add_chord_fillet(builder, base, edge, s['size'])     # exact along the edge where the angle changes (Audit PF-046, round 3)
            continue
        builder.Add(blend_size(s['measure'], s['size'], face_angle_at(base, edge)), edge)
    what = 'Fillet by chord width' if kind == 'fillet' else 'Offset-face chamfer'
    try:
        builder.Build()
    except Exception as error:
        raise ValueError(f'{what} failed in Open CASCADE ({error}): try a smaller size') from error
    if not builder.IsDone() or builder.Shape().IsNull() or not BRepCheck_Analyzer(builder.Shape()).IsValid():
        raise ValueError(f'{what} failed: the size is too large for an edge, or the faces there cannot be blended. Try a smaller size')
    from mtstudio.kernel import history_naming
    history_naming.record(kind, builder, [('A', base)], builder.Shape(), generated=True)
    return _bodies(builder.Shape(), what)


def _angle_blend(made, raw, kind, measure, size, what):
    from mtstudio.kernel.geometry_kernel import _carry, native_solid
    spec = dict(made.get('build') or {})
    if spec.get('op') != 'edges' or any(key in spec for key in ('continuity', 'corner', 'tangentChain', 'size2', 'angle')):
        raise ValueError(f'{what} works on its own: clear keep features, G2, the corner type and tangent chain')
    spec.update({'op': 'b7_angle_blend', 'kind': kind, 'measure': measure, 'size': size})
    return _carry(native_solid(spec), raw['solid'])


def fillet_chord_wrap(impl):
    """Fillet by chord width (Audit PF-046): chordWidth > 0 sizes each edge's radius so that the blend is that wide straight across, from
    one tangent line to the other, whatever the angle between the faces; 0 (the default) keeps the radius."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _num
        chord = _num(raw.get('chordWidth', 0.0) or 0.0, 'chordWidth')
        if chord <= 1e-12:
            return impl(raw)
        made = impl(raw)
        return _angle_blend(made, raw, 'fillet', 'chord', chord, 'Fillet by chord width')
    return run


FILLET_PROFILES = ('circular', 'conic')


def fillet_profile_wrap(impl):
    """Fillet by chord width (fillet_chord_wrap), and a conic profile (Audit PF-046 round 4, 2026-12-09): profile "conic" makes each
    edge's cross-section a conic of fullness rho (0.5 a parabola, the default; less flatter, more fuller) between the lines where a round of
    `radius` would touch the faces, built as a swept section (geometry_fillet_sections.trimmed_fillet) for straight edges and circular rims
    between flat faces (or a coaxial cylinder or cone). "circular" (the default) is the fillet as before."""
    chord = fillet_chord_wrap(impl)
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _carry, _num, native_solid
        from mtstudio.kernel.geometry_fillet_sections import conic_weight
        if word(raw, 'profile', FILLET_PROFILES, 'circular') == 'circular':
            return chord(raw)
        rho = _num(raw.get('rho') if raw.get('rho') is not None else 0.5, 'rho')
        conic_weight(rho)           # 0 < rho < 1, said before anything is built
        if _num(raw.get('chordWidth', 0.0) or 0.0, 'chordWidth') > 1e-12:
            raise ValueError('A conic fillet is sized by radius: set chordWidth to 0')
        alone = 'A conic fillet works on its own: clear keep features, keep cuts, G2 and the rolling-ball corner'
        if raw.get('continuity', 'G1') == 'G2' or raw.get('corner') == 'rolling ball' or raw.get('keepFeatures') or raw.get('keepCuts'):
            raise ValueError(alone)       # said before the circular fillet is built
        made = impl(raw)
        spec = dict(made.get('build') or {})
        if spec.get('op') != 'edges' or spec.get('continuity') or spec.get('corner') == 'rolling ball':
            raise ValueError(alone)
        spec['rho'] = rho
        return _carry(native_solid(spec), raw['solid'])
    return run


CHAMFER_MEASURES = ('edge', 'offset face')


def chamfer_offset_wrap(impl):
    """Chamfer measured as an offset face (Audit PF-047, SolidWorks' Offset face chamfer): measure "offset face" moves the two faces in by
    distance and puts the bevel where the moved faces meet, so the bevel stands distance off each face's line at any angle; "edge" (the default)
    measures distance along the faces as before. keepFeatures (bodies of bosses or cuts on the part) keeps them whole: the part is chamfered
    with them taken off and they are put back after, as Fillet's keep features does."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _carry, _num, native_solid, spec_of
        measure = word(raw, 'measure', CHAMFER_MEASURES, 'edge')
        kept = [solid for solid in (raw.get('keepFeatures') or []) if isinstance(solid, dict)]
        inner = dict(raw)
        if kept:
            spec = spec_of(raw['solid'])
            for solid in kept:
                spec = {'op': 'boolean', 'kind': 'difference', 'a': spec, 'b': spec_of(solid)}
            inner['solid'] = _carry(native_solid(spec), raw['solid'])
        if measure == 'edge':
            made = impl(inner) if kept else impl(raw)
        else:
            distance = _num(raw['distance'], 'distance', positive=True)
            made = _angle_blend(impl(inner), inner, 'chamfer', 'offset', distance, 'Offset-face chamfer')
        if not kept:
            return made
        spec = spec_of(made)
        for solid in kept:
            spec = {'op': 'boolean', 'kind': 'union', 'a': spec, 'b': spec_of(solid)}
        return _carry(native_solid(spec), raw['solid'])
    return run


# ---------------------------------------------------------------- corner chamfer with three distances
def chamfer_vertex_wrap(impl):
    """Corner chamfer with a distance per edge (Audit PF-047, SolidWorks' Vertex chamfer with three distances): distance2 and distance3,
    when not 0, are taken along the second and third edges at the corner, the edges ordered by the axis each runs most along (X, then Y, then
    Z). 0 (the default) uses distance, as before."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _num
        more = [_num(raw.get(key, 0.0) or 0.0, key) for key in ('distance2', 'distance3')]
        if all(abs(d) <= 1e-12 for d in more):
            return impl(raw)
        if any(d < 0 for d in more):
            raise ValueError('distance2 and distance3 are lengths along the edges: 0 or more')
        made = impl(raw)
        from mtstudio.kernel.geometry_kernel import _carry, native_solid
        spec = dict(made['build'])
        first = spec['distance']
        spec['distances'] = [first, more[0] or first, more[1] or first]
        return _carry(native_solid(spec), raw['solid'])
    return run


# ---------------------------------------------------------------- draft: an angle per face, a parting line
def draft_faces_wrap(impl):
    """Draft with an angle per face and a parting line (Audit PF-048). angles (one per point of at) gives each picked face its own angle;
    partingAt (one point per face, on an edge of that face) drafts each face about that edge instead of about the neutral plane, as a parting-
    line draft does: the edge stays where it is and the face turns about it, so faces whose parting edges lie at different heights each keep
    theirs. Both empty (the default): one angle about the neutral plane, as before."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _carry, _facing_of, _num, native_solid
        angles = [_num(a, 'angles') for a in raw.get('angles') or []]
        parting = _pts(raw, 'partingAt')
        if not angles and not parting:
            return impl(raw)
        near = _pts(raw, 'at')
        if not near:
            raise ValueError('An angle per face or a parting line needs each face picked (at), in the same order')
        if angles and len(angles) not in (1, len(near)):
            raise ValueError(f'{len(near)} faces but {len(angles)} angles: give one angle per face (or one for all)')
        if parting and len(parting) != len(near):
            raise ValueError(f'{len(near)} faces but {len(parting)} parting-edge points: give one edge point per face')
        made = impl(raw)
        spec = dict(made['build'])
        one = spec['angle']
        angles = (angles * len(near) if len(angles) == 1 else angles) or [one] * len(near)
        for angle in angles:
            if abs(angle) <= 1e-9 or abs(angle) >= math.pi / 2 - 1e-6:
                raise ValueError('Each draft angle must be larger than 0 and smaller than 90 degrees')
        built = {'op': 'b7_draft', 'solid': spec['solid'], 'pull': spec['pull'], 'origin': spec['origin'],
                 'neutralNormal': spec.get('neutralNormal', spec['pull']), 'near': near, 'angles': angles}
        facing = _facing_of(raw.get('at'))
        if facing:
            built['facing'] = facing
        if parting:
            built['parting'] = parting
            # step draft (Audit PF-048, round 3): each face turns about the plane square to the pull through its parting point, not about the
            # parting edge itself, so a face whose parting edge slopes keeps a true draft to the pull and the steps between stay square to it
            mode = str(raw.get('partingMode') or 'edge').strip().lower()
            if mode not in ('edge', 'step'):
                raise ValueError('partingMode must be edge or step')
            if mode == 'step':
                built['step'] = True
        elif str(raw.get('partingMode') or 'edge').strip().lower() == 'step':
            raise ValueError('A step draft needs the parting line: give a parting point on each face (partingAt)')
        return _carry(native_solid(built), raw['solid'])
    return run


def make_draft_faces(s):
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepOffsetAPI import BRepOffsetAPI_DraftAngle
    from OCP.GeomAbs import GeomAbs_Line
    from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
    from mtstudio.kernel.geometry_kernel import _face_normal, _nearest_edges, _select_faces, _single_solid, _unique_edges, build_shape
    base = build_shape(s['solid'])
    pull = gp_Dir(*s['pull'])
    neutral = gp_Pln(gp_Pnt(*s['origin']), gp_Dir(*s['neutralNormal']))
    facing = s.get('facing') or []
    draft = BRepOffsetAPI_DraftAngle(base)
    edges = _unique_edges(base) if s.get('parting') else None
    for index, (point, angle) in enumerate(zip(s['near'], s['angles'])):
        faces = _select_faces(base, '', [point], [facing[index]] if index < len(facing) and facing[index] else None)
        if len(faces) != 1:
            raise ValueError(f'Draft: point {index + 1} names {len(faces)} faces; pick a point inside one face')
        plane = neutral
        if s.get('step'):          # step draft: about the plane square to the pull through the parting point
            plane = gp_Pln(gp_Pnt(*s['parting'][index]), pull)
        elif s.get('parting'):     # the face turns about its parting edge: a neutral plane through the edge, across the face
            found = _nearest_edges(base, edges, [s['parting'][index]], None)
            curve = BRepAdaptor_Curve(found[0]) if len(found) == 1 else None
            if curve is None or curve.GetType() != GeomAbs_Line:
                raise ValueError(f'Draft: parting point {index + 1} must be on a straight edge of the face it drafts')
            line = curve.Line()
            along, across = line.Direction(), _face_normal(faces[0])
            if across is None:
                raise ValueError(f'Draft: face {index + 1} is not flat, so a parting edge cannot hinge it (use the neutral plane)')
            normal = along.Crossed(gp_Dir(*across))
            plane = gp_Pln(line.Location(), normal)
        draft.Add(faces[0], pull, angle, plane)
        if not draft.AddDone():
            raise ValueError(f'Draft cannot be applied to face {index + 1} (it must be flat or a cone, and not lie in its neutral plane)')
    draft.Build()
    if not draft.IsDone():
        raise ValueError('The draft failed: an angle is too large for the faces it moves')
    from mtstudio.kernel import history_naming
    history_naming.record('draft', history_naming.Drafted(draft), [('A', base)], draft.Shape())     # Round 4 PF-036
    return _single_solid(draft.Shape(), 'Draft')


# ---------------------------------------------------------------- feature patterns: several features, up to a reference, varied spacing,
# circular spacing and a second direction, patterns of features at points and in a fill
def _copies(body, steps, move_lists, what):
    """The body with every step made again for each list of moves (a copy may need a shift and then a turn); remembered as copies_on does."""
    from mtstudio.kernel.geometry_feature_copy import STEPS, _remembered, apply_step
    from mtstudio.kernel.geometry_kernel import spec_of
    made = list(steps)
    for moves in move_lists:
        for step in steps:
            copy = {**step, 'moves': [*step['moves'], *moves]}
            try:
                body = apply_step(body, copy)
            except ValueError as error:
                raise ValueError(f'{what}: {error}') from error
            made.append(copy)
    body[STEPS] = _remembered(spec_of(body), made)
    return body


def _feature_steps(features, what):
    """The features in the order made (all on one body, the last the result) and their steps, each once."""
    from mtstudio.kernel.geometry_feature_copy import _along_one_body, steps_of
    ordered = _along_one_body(features, what)
    steps = []
    for feature in ordered:
        for step in steps_of(feature):
            if step not in steps:
                steps.append(step)
    return ordered, steps


def _reference(step, what):
    """Where a feature is, for spacing up to a reference: a hole's point, else the middle of a cut's tool."""
    from mtstudio.kernel.geometry_feature_copy import move_point, moved_tool
    if step['kind'] == 'hole':
        at = list(step['at'])
        for move in step['moves']:
            at = move_point(at, move)
        return at
    if step['kind'] == 'cut':
        from mtstudio.kernel.geometry_bodies import _limits
        from mtstudio.kernel.geometry_kernel import build_shape
        limits = _limits([build_shape(moved_tool(step['tool'], step['moves']))])
        return [(limits[i] + limits[i + 3]) / 2 for i in range(3)]
    raise ValueError(f'{what}: up to a reference works for a cut or a hole (a boss or fillet has no point to measure from)')


def linear_more_wrap(impl):
    """Linear feature pattern with more features, up to a reference and a varied spacing (Audit PF-028). features: more features of the same
    body, copied with `feature` in every instance (SolidWorks' Features and Faces box). upToAt: one point; the spacing is worked out so that
    the last instance of the first direction reaches it (the feature's own place, a hole's point or the middle of a cut, measured along the
    direction). spacingIncrement: each next gap is that much longer than the one before (Vary instance), so instance i lies at
    i * spacing + increment * i * (i - 1) / 2. Left empty and 0, the pattern is as before."""
    def run(raw):
        from mtstudio.kernel.geometry_direction_from import resolve_direction
        from mtstudio.kernel.geometry_kernel import _direction, _num
        from mtstudio.kernel.geometry_pattern_options import _flag, _skipped
        more = [solid for solid in raw.get('features') or [] if isinstance(solid, dict)]
        bound = _pts(raw, 'upToAt')
        increment = _num(raw.get('spacingIncrement', 0.0) or 0.0, 'spacingIncrement')
        if not more and not bound and abs(increment) <= 1e-12:
            return impl(raw)
        what = 'Linear feature pattern'
        raw = resolve_direction(raw)
        count = int(_num(raw.get('count', 1), 'count'))
        count2 = max(int(_num(raw.get('count2', 1) or 1, 'count2')), 1)
        if not 1 <= count <= 256 or count2 > 256 or count * count2 > 1024:
            raise ValueError(f'{what}: each count must be 1 to 256, and at most 1024 copies in all')
        skip = _skipped(raw, count * count2, what) if raw.get('skip') else set()
        seed_only = _flag(raw.get('seedOnly'))
        d1 = _direction([raw['nx'], raw['ny'], raw['nz']], 'direction')
        d2 = _direction([raw.get('nx2', 0.0) or 0.0, raw.get('ny2', 0.0) or 0.0, raw.get('nz2', 0.0) or 0.0], 'second direction') if count2 > 1 else [0.0] * 3
        spacing2 = _num(raw.get('spacing2', 0.0) or 0.0, 'spacing2')
        features, steps = _feature_steps([raw['feature'], *more], what)
        spacing = _num(raw['spacing'], 'spacing')
        if bound:
            if count < 2:
                raise ValueError(f'{what}: up to a reference needs a count of 2 or more')
            start = _reference(steps[0], what)
            reach = sum((bound[0][k] - start[k]) * d1[k] for k in range(3))
            spacing = (reach - increment * (count - 1) * (count - 2) / 2) / (count - 1)
        if count > 1 and abs(spacing) <= 1e-12:
            raise ValueError(f'{what}: the spacing must not be zero')
        moves = []
        for j in range(count2):
            for i in range(count):
                if not (i or j) or (j * count + i) in skip or (seed_only and i and j):
                    continue
                along = i * spacing + increment * i * (i - 1) / 2
                moves.append([{'kind': 'translate', 'vector': [d1[k] * along + d2[k] * spacing2 * j for k in range(3)]}])
        if not moves:
            return features[-1]
        return _copies(features[-1], steps, moves, what)
    return run


CIRCULAR_SPACINGS = ('equal', 'instance')


def circular_more_wrap(impl):
    """Circular feature pattern with the spacing given per instance and a second direction (Audit PF-050). spacing "instance" makes angle the
    angle between neighbouring instances; "equal" (the default) spreads them over angle as before. count2 (more than 1) adds instances the
    other way round the axis, the feature counted as the first, spaced by angle2 the same way (angle2 0: the same step as direction 1, a
    symmetric pattern)."""
    def run(raw):
        from mtstudio.kernel.geometry_axis_pick import axis_line
        from mtstudio.kernel.geometry_feature_copy import _count, steps_of
        from mtstudio.kernel.geometry_kernel import _line, _num
        from mtstudio.kernel.geometry_pattern_options import _skipped
        mode = word(raw, 'spacing', CIRCULAR_SPACINGS, 'equal')
        count2 = int(_num(raw.get('count2', 1) or 1, 'count2'))
        if mode == 'equal' and count2 <= 1:
            return impl(raw)
        what = 'Circular feature pattern'
        count, angle = _count(raw), _num(raw['angle'], 'angle')
        if count2 < 1 or count + count2 > 1024:
            raise ValueError(f'{what}: count2 is 1 (no second direction) or more, and at most 1024 instances in all')
        skip = _skipped(raw, count, what) if raw.get('skip') else set()
        start, end = _line(axis_line(raw, 'feature'))

        def step_of(n, total):
            if mode == 'instance':
                return total
            full = abs(abs(total) - 2 * math.pi) < 1e-9 or abs(total) > 2 * math.pi
            return total / n if full else total / max(n - 1, 1)
        step = step_of(count, angle)
        if count > 1 and abs(step) <= 1e-12:
            raise ValueError(f'{what}: the angle must not be zero')
        angle2 = _num(raw.get('angle2', 0.0) or 0.0, 'angle2')
        step2 = step_of(count2, angle2) if abs(angle2) > 1e-12 else step
        turns = [step * i for i in range(1, count) if i not in skip] + [-step2 * j for j in range(1, count2)]
        moves = [[{'kind': 'rotate', 'axis_start': list(start), 'axis_end': list(end), 'angle': turn}] for turn in turns]
        feature = raw['feature']
        if not moves:
            return feature
        return _copies(feature, steps_of(feature), moves, what)
    return run


def _placed_moves(base, points, angles, axis):
    moves = []
    for index, point in enumerate(points):
        angle = angles[index] if len(angles) > 1 else (angles[0] if angles else 0.0)
        shift = [point[k] - base[k] for k in range(3)]
        if all(abs(c) <= 1e-12 for c in shift) and abs(angle) <= 1e-12:
            continue      # the feature itself
        move = [{'kind': 'translate', 'vector': shift}]
        if abs(angle) > 1e-12:
            move.append({'kind': 'rotate', 'axis_start': list(point), 'axis_end': [point[k] + axis[k] for k in range(3)], 'angle': angle})
        moves.append(move)
    return moves


def points_feature_wrap(which):
    """Pattern at points and Fill pattern of a feature (Audit PF-029, sketch- and fill-driven feature patterns): with feature given (the
    result of a cut, hole or boss) the feature is made again at every point, moved from base to it (and turned by its angle, for Pattern at
    points), on the feature's own body, which is the output solid (solids holds it alone). Without feature the copies of solid are made as
    before, and solid is the first of them."""
    def wrap(impl):
        def run(raw):
            feature = raw.get('feature')
            if not isinstance(feature, dict):
                made = impl(raw)
                return {**made, 'solid': (made.get('solids') or [None])[0]}
            from mtstudio.kernel.geometry_feature_copy import steps_of
            from mtstudio.kernel.geometry_kernel import _num, _point
            base = list(_point(raw['base'], 'base')) if isinstance(raw.get('base'), dict) else [0.0, 0.0, 0.0]
            if which == 'points':
                points = [list(_point(p, 'points')) for p in raw.get('points') or []]
                if not points:
                    raise ValueError('Pattern at points needs points to place the copies at')
                angles = [_num(a, 'angles') for a in raw.get('angles') or []]
                if angles and len(angles) not in (1, len(points)):
                    raise ValueError('Give one angle for every point, or one angle for all, or none')
                axis = [_num(raw.get(k, d), k) for k, d in (('nx', 0.0), ('ny', 0.0), ('nz', 1.0))]
                what = 'Pattern at points'
            else:
                from mtstudio.kernel.ops.part_tools import fill_points
                points, angles, axis, what = fill_points(raw), [], [0.0, 0.0, 1.0], 'Fill pattern'
            moves = _placed_moves(base, points, angles, axis)
            body = _copies(feature, steps_of(feature), moves, what) if moves else feature
            return {'solids': [body], 'solid': body}
        return run
    return wrap


# ---------------------------------------------------------------- holes placed from two edges
def hole_edges_wrap(impl):
    """Hole series (Hole, Hole at points) placed from two edges (Audit PF-026: SolidWorks dimensions a hole's sketch point to edges, not
    clicks): edgeAt names two straight edges of the face (clicks on them), edgeDistances gives each hole's distances in from them, two per
    hole in the order of at (or two for the first hole only). Each hole then lies exactly that far in from both edges, on the face under its
    click, wherever the click was. Empty: the holes go where they were clicked, as before."""
    def run(raw):
        edges = _pts(raw, 'edgeAt')
        if not edges:
            return impl(raw)
        from mtstudio.kernel.geometry_kernel import _num, picked_point, shape_of
        from mtstudio.kernel.geometry_placed_features import point_from_edges
        distances = [_num(d, 'edgeDistances') for d in raw.get('edgeDistances') or []]
        at = list(raw.get('at') or [])
        if len(edges) != 2:
            raise ValueError('Place holes from edges: click two straight edges of the face (edgeAt)')
        if len(distances) % 2 or not distances or len(distances) // 2 > len(at):
            raise ValueError(f'Place holes from edges: give two distances per hole (edgeDistances), for at most the {len(at)} holes clicked')
        shape = shape_of(raw['solid'])
        for index in range(len(distances) // 2):
            placed, _ = point_from_edges(shape, picked_point(at[index]), edges, distances[2 * index:2 * index + 2])
            at[index] = {'coordinates': placed}
        return impl({**{key: value for key, value in raw.items() if key not in ('edgeAt', 'edgeDistances')}, 'at': at})
    return run


# ---------------------------------------------------------------- shell: say which faces stop it
def _smallest_radius(face):
    """The smallest radius of curvature on a face (inf for a flat one): exact for cylinders, spheres and tori, sampled on a 5 x 5 grid for
    other surfaces."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepLProp import BRepLProp_SLProps
    from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane, GeomAbs_Sphere, GeomAbs_Torus
    surface = BRepAdaptor_Surface(face)
    kind = surface.GetType()
    if kind == GeomAbs_Plane:
        return math.inf
    if kind == GeomAbs_Cylinder:
        return surface.Cylinder().Radius()
    if kind == GeomAbs_Sphere:
        return surface.Sphere().Radius()
    if kind == GeomAbs_Torus:
        return surface.Torus().MinorRadius()
    u0, u1, v0, v1 = surface.FirstUParameter(), surface.LastUParameter(), surface.FirstVParameter(), surface.LastVParameter()
    if not all(map(math.isfinite, (u0, u1, v0, v1))):
        return math.inf
    least = math.inf
    for i in range(1, 6):
        for j in range(1, 6):
            props = BRepLProp_SLProps(surface, u0 + (u1 - u0) * i / 6, v0 + (v1 - v0) * j / 6, 2, 1e-9)
            if props.IsCurvatureDefined():
                bend = max(abs(props.MaxCurvature()), abs(props.MinCurvature()))
                if bend > 1e-12:
                    least = min(least, 1.0 / bend)
    return least


def _point_on_face(face):
    """A point on the face itself (the middle of its parameter range), not its centre of mass, which for a round face lies off it: the 3D
    view finds the face from it to light it (Audit PF-027, round 3)."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepTools import BRepTools
    u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
    p = BRepAdaptor_Surface(face).Value((u0 + u1) / 2, (v0 + v1) / 2)
    return (p.X(), p.Y(), p.Z())


def shell_diagnosis(solid, thickness):
    """Why a shell may fail (Audit PF-027): the faces curved more tightly than the wall is thick, with a point on each, and a thickness
    that would fit. '' when no face is curved that tightly."""
    from mtstudio.kernel.geometry_kernel import _unique_faces, shape_of
    tight = []
    for index, face in enumerate(_unique_faces(shape_of(solid))):
        radius = _smallest_radius(face)
        if radius < thickness * (1 + 1e-9):
            tight.append((radius, index + 1, _point_on_face(face)))
    if not tight:
        return ''
    tight.sort()
    shown = '; '.join(f'face {number} at ({", ".join(f"{(round(v * 1000, 3) or 0.0):g}" for v in point)}) mm, radius {radius * 1000:.4g} mm'
                      for radius, number, point in tight[:5])
    more = f' and {len(tight) - 5} more' if len(tight) > 5 else ''
    return (f' These faces are curved more tightly than the wall is thick, so their offset folds over: {shown}{more}. '
            f'Make the wall thinner than {tight[0][0] * 1000:.4g} mm (the smallest radius), open those faces (at), or give them their own '
            'thickness (thicknessAt).')


def shell_wrap(impl):
    """A shell that fails says which faces stop it and what thickness would fit (Audit PF-027)."""
    def run(raw):
        try:
            return impl(raw)
        except ValueError as error:
            from mtstudio.kernel.geometry_kernel import _num
            try:
                hint = shell_diagnosis(raw['solid'], _num(raw.get('thickness', 0.002), 'thickness', positive=True))
            except Exception:      # the diagnosis is a help only: never hide the shell's own error behind another one
                hint = ''
            if not hint:
                raise
            raise ValueError(str(error).rstrip('.') + '.' + hint) from error
    return run


# ---------------------------------------------------------------- move face: translate or rotate
MOVE_MODES = ('translate', 'rotate')


def op_move_face(raw):
    """Move face (Audit PF-049, SolidWorks' Move Face, translate and rotate): the faces picked (at) moved by dx, dy, dz, or turned by angle
    about the axis line, the solid following. Faces that form a feature (a hole, a pocket, a boss, a slot) move as that feature: the feature is
    taken off (Open CASCADE BRepAlgoAPI_Defeaturing) and put back moved. One flat face of the body itself (a top, a side) moves as its plane:
    the solid is extended or cut back to the moved plane (Replace face), so a top face lifted, or tilted about an edge, takes the solid with it."""
    from mtstudio.kernel.geometry_face_edit import picked_spec
    from mtstudio.kernel.geometry_kernel import _carry, _line, _num, native_solid
    mode = word(raw, 'mode', MOVE_MODES, 'translate')
    spec = {'op': 'b7_move_face', **picked_spec(raw)}
    if mode == 'translate':
        vector = [_num(raw.get(key, 0.0) or 0.0, key) for key in ('dx', 'dy', 'dz')]
        if all(abs(c) <= 1e-12 for c in vector):
            raise ValueError('Move face: give how far to move the faces (dx, dy, dz)')
        spec['move'] = {'kind': 'translate', 'vector': vector}
    else:
        if not isinstance(raw.get('axis'), dict):
            raise ValueError('Move face: give the axis line to turn the faces about (axis)')
        start, end = _line(raw['axis'])
        angle = _num(raw.get('angle', 0.0) or 0.0, 'angle')
        if abs(angle) <= 1e-12:
            raise ValueError('Move face: give the angle to turn the faces by')
        spec['move'] = {'kind': 'rotate', 'axis_start': list(start), 'axis_end': list(end), 'angle': angle}
    return _carry(native_solid(spec), raw['solid'])


def _trsf(move):
    from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
    trsf = gp_Trsf()
    if move['kind'] == 'translate':
        trsf.SetTranslation(gp_Vec(*move['vector']))
    else:
        a, b = move['axis_start'], move['axis_end']
        trsf.SetRotation(gp_Ax1(gp_Pnt(*a), gp_Dir(*[q - p for p, q in zip(a, b)])), move['angle'])
    return trsf


def make_move_face(s):
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut, BRepAlgoAPI_Defeaturing, BRepAlgoAPI_Fuse
    from OCP.GeomAbs import GeomAbs_Plane
    from mtstudio.kernel.geometry_bodies import _volume
    from mtstudio.kernel.geometry_face_edit import faces_named
    from mtstudio.kernel.geometry_kernel import _bodies, _face_normal, build_shape
    from mtstudio.kernel.geometry_upto import _run
    from mtstudio.kernel.kernel_options import moved_shape
    base = build_shape(s['solid'])
    faces = faces_named(base, s)
    if not faces:
        raise ValueError('Move face: no face found at the points picked')
    trsf = _trsf(s['move'])
    removal = BRepAlgoAPI_Defeaturing()
    removal.SetShape(base)
    for face in faces:
        removal.AddFaceToRemove(face)
    removal.SetRunParallel(False)
    removal.Build()
    whole = _volume(base)
    if removal.IsDone() and not removal.Shape().IsNull() and abs(_volume(removal.Shape()) - whole) > 1e-9 * max(whole, 1e-12):
        plain = removal.Shape()                       # the part without the feature the faces make
        filled = _run(BRepAlgoAPI_Cut, plain, base, 'Move face')       # what the feature took away (a hole, a pocket)
        added = _run(BRepAlgoAPI_Cut, base, plain, 'Move face')        # what it added (a boss)
        made = plain
        if _volume(filled) > 1e-15:
            made = _run(BRepAlgoAPI_Cut, made, moved_shape(filled, trsf), 'Move face')
        if _volume(added) > 1e-15:
            made = _run(BRepAlgoAPI_Fuse, made, moved_shape(added, trsf), 'Move face')
        return _bodies(made, 'Move face')
    planar = [face for face in faces if BRepAdaptor_Surface(face).GetType() == GeomAbs_Plane]
    if len(faces) != 1 or len(planar) != 1:
        raise ValueError('Move face: these faces do not make a feature that can be taken off and put back, and only one flat face of the body '
                         'itself can be moved as its plane. Pick the faces of one hole, pocket or boss, or one flat face')
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from OCP.gp import gp_Dir, gp_Pnt
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(faces[0], props)
    centre = props.CentreOfMass().Transformed(trsf)
    normal = gp_Dir(*_face_normal(faces[0])).Transformed(trsf)
    plane = [[centre.X(), centre.Y(), centre.Z()], [normal.X(), normal.Y(), normal.Z()]]
    return build_shape({'op': 'p1_replace_face', 'solid': s['solid'], 'near': s['near'], **({'facing': s['facing']} if s.get('facing') else {}),
                        'plane': plane})


# ---------------------------------------------------------------- thin revolve
def _thin_tree(spec, wall):
    """The revolve's build tree with its revolve node made thin (the transforms that turn it for angle2 or symmetric kept around it)."""
    if not isinstance(spec, dict):
        return spec, False
    if spec.get('op') == 'revolve':
        return {**spec, 'op': 'b7_thin_revolve', 'inner': wall[0], 'outer': wall[1]}, True
    if spec.get('op') == 'transform':
        base, found = _thin_tree(spec.get('base'), wall)
        return {**spec, 'base': base}, found
    return spec, False


def revolve_thin_wrap(impl):
    """Thin revolve (Audit PF-023, SolidWorks' Thin Feature on Revolve): thin makes the profile's outline a wall `wall` thick, inside the
    outline (wallSide inside, the default), centred on it, outside it, or wall inside and wall2 outside (both), and turns that wall: a cup,
    a ring, a tube bend. The operation (join, cut, intersect with the targets) acts on the thin solid."""
    def run(raw):
        from mtstudio.kernel.geometry_upto import flag
        if not flag(raw.get('thin')):
            return impl(raw)
        from mtstudio.kernel.geometry_feature_options import THIN_SIDES, apply_operation
        from mtstudio.kernel.geometry_kernel import _carry, _num, native_solid, spec_of
        wall = _num(raw.get('wall', 0.002), 'wall', positive=True)
        side = word(raw, 'wallSide', THIN_SIDES, 'inside')
        sides = {'inside': (wall, 0.0), 'centre': (wall / 2, wall / 2), 'outside': (0.0, wall),
                 'both': (wall, _num(raw.get('wall2', 0.0) or 0.0, 'wall2', nonnegative=True))}[side]
        alone = impl({**raw, 'operation': 'new', 'targets': []})
        tree, found = _thin_tree(spec_of(alone), sides)
        if not found:
            raise ValueError('Thin revolve: this revolve cannot be made thin')
        return apply_operation(_carry(native_solid(tree), alone), raw, 'Revolve')
    return run


def make_thin_revolve(s):
    """The wall between the profile's outline offset out by `outer` and in by `inner`, turned about the axis (as make_thin_extrude does for a
    straight extrusion)."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeRevol
    from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt
    from mtstudio.kernel.geometry_feature_options import _offset_wire
    from mtstudio.kernel.geometry_kernel import _single_solid, _sketch_face, polygon_face
    from mtstudio.kernel.geometry_upto import _run
    start, end = s['axis_start'], s['axis_end']
    axis = gp_Ax1(gp_Pnt(*start), gp_Dir(*(b - a for a, b in zip(start, end))))
    outline = _sketch_face(s['loops'][:1], s['normal']) if 'loops' in s else polygon_face(tuple(tuple(p) for p in s['profile']))
    outside = BRepBuilderAPI_MakeFace(_offset_wire(outline, s['outer']), True).Face() if s['outer'] > 1e-12 else outline
    inside = BRepBuilderAPI_MakeFace(_offset_wire(outline, -s['inner']), True).Face() if s['inner'] > 1e-12 else outline
    from mtstudio.kernel import history_naming
    body = BRepPrimAPI_MakeRevol(outside, axis, s['angle'], True)
    history_naming.record_prism('thin', body, outside)      # Round 4 PF-036: as the thin extrude
    hollow = BRepPrimAPI_MakeRevol(inside, axis, s['angle'], True)
    history_naming.record_prism('thinIn', hollow, inside)
    body, hollow = body.Shape(), hollow.Shape()
    return _single_solid(_run(BRepAlgoAPI_Cut, body, hollow, 'Thin revolve'), 'Thin revolve')


# ---------------------------------------------------------------- PF-022: selected contours of a sketch
def _loop_area(wire):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(BRepBuilderAPI_MakeFace(wire, True).Face(), props)
    return abs(props.Mass())


def selected_loops(loops, normal, points):
    """The loops of a sketch that bound the regions holding `points`: for each point the smallest loop around it (its outline) and the
    loops directly inside that outline (its holes). A point inside a hole picks the hole as an outline of its own, so the inner disc of
    a ring can be extruded alone. The points are dropped square onto the sketch plane first, so a click on a face over it works too."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeWire
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_kernel import _sketch_edge, _wire_inside, _wire_point
    wires = []
    for loop in loops:
        builder = BRepBuilderAPI_MakeWire()
        for segment in loop:
            builder.Add(_sketch_edge(segment, normal))
        if not builder.IsDone():
            raise ValueError('The sketch profile could not be joined into a closed wire')
        wires.append(builder.Wire())
    areas = [_loop_area(wire) for wire in wires]
    plain = {}
    spot = _wire_point(wires[0])
    base = [spot.X(), spot.Y(), spot.Z()]
    n = _unit3(normal)

    def flat(point):
        lift = sum((point[i] - base[i]) * n[i] for i in range(3))
        return gp_Pnt(*[point[i] - lift * n[i] for i in range(3)])

    def smallest_around(point, leave=None):
        around = [k for k in range(len(wires)) if k != leave and _wire_inside(wires[k], point, plain)]
        return min(around, key=lambda k: areas[k]) if around else None

    marks = [_wire_point(wire) for wire in wires]
    kept = []
    for number, point in enumerate(points, 1):
        outline = smallest_around(flat(point))
        if outline is None:
            raise ValueError(f'Contours: point {number} lies outside every closed outline of the sketch. Click inside the region to use')
        holes = [k for k in range(len(wires)) if k != outline and areas[k] < areas[outline]
                 and smallest_around(marks[k], leave=k) == outline]
        for k in [outline] + holes:
            kept.append(loops[k])
    return kept


def contours_wrap(impl):
    """PF-022: extrude only the regions of the sketch that `contours` points fall in (none given: the whole profile, as before)."""
    def run(raw):
        points = _pts(raw, 'contours')
        if not points:
            return impl(raw)
        from mtstudio.kernel.geometry_extrude_options import _loops_of
        loops, normal = _loops_of(raw['profile'], raw['plane'])
        profile = {key: value for key, value in raw['profile'].items() if key not in ('points', 'samples', 'loops', 'normal')}
        kept = selected_loops(loops, normal, points)
        profile.update({'loops': kept, 'normal': list(normal)})
        runs = raw['profile'].get('samples') or []
        if len(runs) == len(loops):      # the places along each outline stay with it: a revolve reads them to tell which side of the axis it is on
            profile['samples'] = [run for loop in kept for own, run in zip(loops, runs) if own is loop]
        return impl({**raw, 'profile': profile})
    return run


# ---------------------------------------------------------------- PF-025: thin loft and a loft along a centreline
THIN_LOFT_SIDES = ('inside', 'outside', 'both')


def _profile_centre(profile):
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from mtstudio.kernel.geometry_features import profile_face, profile_spec
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(profile_face(profile_spec(profile)), props)
    centre = props.CentreOfMass()
    return [centre.X(), centre.Y(), centre.Z()]


def loft_more_wrap(impl):
    """Loft with a thin wall and along a centreline (Audit PF-025, SolidWorks' Loft: Thin Feature and Centerline Parameters).
    thin makes the loft a wall `wall` thick with its first and last sections left open (a duct, a funnel, a nozzle): the solid loft
    shelled with its end faces removed (Open CASCADE BRepOffsetAPI_MakeThickSolid), the wall inside the skin (the default), outside it
    or centred on it (both). centreline: the sections are carried along that curve, kept square to it, as the multi-section sweep does
    (BRepOffsetAPI_MakePipeShell with every profile added), so the loft follows a bent path between its sections; draw each profile
    square to the centreline where it sits, the first at its start and the last at its end. Neither set: the loft as before."""
    def run(raw):
        from mtstudio.kernel.geometry_feature_options import apply_operation
        from mtstudio.kernel.geometry_kernel import KERNEL, _num
        from mtstudio.kernel.geometry_upto import flag
        thin = flag(raw.get('thin'))
        centreline = raw.get('centreline') if isinstance(raw.get('centreline'), dict) else None
        if not thin and centreline is None:
            return impl(raw)
        if centreline is not None:
            for key in ('startPoint', 'endPoint'):
                if isinstance(raw.get(key), dict):
                    raise ValueError(f'A loft along a centreline cannot close to a point ({key}): clear it, or the centreline')
            for key in ('startTangent', 'endTangent'):
                if abs(_num(raw.get(key, 0.0) or 0.0, key)) > 1e-12:
                    raise ValueError(f'A loft along a centreline leaves its sections square to the centreline: set {key} to 0, or clear the centreline')
            if len(raw.get('profiles') or []) < 2:
                raise ValueError('A loft along a centreline needs at least two profiles')
            alone = KERNEL['sweepSections'][3]({'path': centreline, 'profiles': raw['profiles'], 'orientation': 'follow'})
        else:
            alone = impl({**raw, 'operation': 'new', 'targets': []})
        if thin:
            wall = _num(raw.get('wall', 0.002), 'wall', positive=True)
            side = word(raw, 'wallSide', THIN_LOFT_SIDES, 'inside')
            ends = [raw['profiles'][0], raw['profiles'][-1]] if len(raw.get('profiles') or []) > 1 else list(raw.get('profiles') or [])
            closed = [isinstance(raw.get(key), dict) for key in ('startPoint', 'endPoint')]
            if closed[0] and closed[1]:
                raise ValueError('A thin loft closed to a point at both ends has no open end: clear startPoint or endPoint, or thin')
            if len(raw.get('profiles') or []) == 1:      # one section and a point: only that section is open
                ends = ends[:1]
            elif closed[0]:
                ends = ends[1:]
            elif closed[1]:
                ends = ends[:1]
            at = [{'coordinates': _profile_centre(profile)} for profile in ends]
            try:
                alone = KERNEL['shellSolid'][3]({'solid': alone, 'thickness': wall, 'at': at, 'side': side})
            except ValueError as error:
                raise ValueError(f'The thin loft could not be made with a {wall * 1000:g} mm wall: {error}') from error
        return apply_operation(alone, raw, 'Loft')
    return run


# ---------------------------------------------------------------- PF-024: solid sweep (a tool body moved along a path), merge tangent faces
def tool_of(shape):
    """What a tool body is, for a solid sweep: a ball ({'kind': 'ball', centre, radius}) or a flat-ended cylinder ({'kind': 'flat', base
    centre, axis, radius, height}). Anything else is refused: its swept volume is not a union of simple pieces."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane, GeomAbs_Sphere
    from mtstudio.kernel.geometry_bodies import _limits
    from mtstudio.kernel.geometry_kernel import _unique_faces
    faces = list(_unique_faces(shape))
    kinds = [BRepAdaptor_Surface(face).GetType() for face in faces]
    if kinds and all(kind == GeomAbs_Sphere for kind in kinds):
        sphere = BRepAdaptor_Surface(faces[0]).Sphere()
        centre = sphere.Location()
        return {'kind': 'ball', 'centre': [centre.X(), centre.Y(), centre.Z()], 'radius': sphere.Radius()}
    if len(kinds) == 3 and kinds.count(GeomAbs_Cylinder) == 1 and kinds.count(GeomAbs_Plane) == 2:
        cylinder = BRepAdaptor_Surface(faces[kinds.index(GeomAbs_Cylinder)]).Cylinder()
        axis = cylinder.Axis()
        direction = [axis.Direction().X(), axis.Direction().Y(), axis.Direction().Z()]
        origin = [axis.Location().X(), axis.Location().Y(), axis.Location().Z()]
        heights = []
        for face, kind in zip(faces, kinds):
            if kind == GeomAbs_Plane:
                box = _limits([face])
                middle = [(box[i] + box[i + 3]) / 2 for i in range(3)]
                heights.append(sum((middle[i] - origin[i]) * direction[i] for i in range(3)))
        low, high = min(heights), max(heights)
        return {'kind': 'flat', 'base': [origin[i] + low * direction[i] for i in range(3)], 'axis': direction, 'radius': cylinder.Radius(),
                'height': high - low}
    raise ValueError('Solid sweep: the tool body must be a ball (a sphere) or a flat-ended cylinder (an end mill); other tool shapes are not '
                     'swept yet')


def _sampled_path(path, pieces=64):
    """The path as points: a polyline's own corners, or a smooth (interpolated) path cut into `pieces` even chords."""
    from mtstudio.kernel.geometry_kernel import _path_points, _spine_of
    points = [list(p) for p in _path_points(path)]
    if 'interpolated' not in str(path.get('kind', '')):
        return points
    from OCP.BRepAdaptor import BRepAdaptor_CompCurve
    from OCP.GCPnts import GCPnts_UniformAbscissa
    spine = _spine_of([tuple(p) for p in points], True)
    wire = spine[0] if isinstance(spine, tuple) else spine
    curve = BRepAdaptor_CompCurve(wire)
    spread = GCPnts_UniformAbscissa(curve, pieces + 1)
    out = []
    for index in range(1, spread.NbPoints() + 1):
        p = curve.Value(spread.Parameter(index))
        out.append([p.X(), p.Y(), p.Z()])
    return out


def op_sweep_tool(raw):
    """Solid sweep (Audit PF-024, SolidWorks' Sweep with a solid profile, the tool body): the space a tool body passes through as it moves
    along the path without turning (its axis kept, as a cutter on a machine), taken out of the targets (operation cut, the default) or made
    a body (new), joined or intersected. The tool sits where it is drawn at the start of the path and is carried along it: a ball (ball-end
    cutter, a groove of round section) or a flat-ended cylinder whose axis is square to the path (an end mill cutting a slot in a face). The
    swept volume is exact for a polyline path (a capsule per straight piece, the ball or the cylinder again at each corner); a smooth path is
    followed through 64 even chords."""
    from mtstudio.kernel.geometry_feature_options import apply_operation
    from mtstudio.kernel.geometry_kernel import native_solid, shape_of
    if not isinstance(raw.get('tool'), dict):
        raise ValueError('Solid sweep: pick the tool body to move along the path (tool)')
    if not isinstance(raw.get('path'), dict):
        raise ValueError('Solid sweep: pick the path the tool follows (path)')
    from mtstudio.kernel.geometry_kernel import spec_of
    try:
        tool = tool_of(shape_of(raw['tool']))
    except ValueError:      # any other tool shape (Audit PF-024, round 3): swept as a body, face by face (geometry_round3_features)
        tool = {'kind': 'body', 'solid': spec_of(raw['tool'])}
    points = _sampled_path(raw['path'])
    points = [p for k, p in enumerate(points) if k == 0 or math.dist(p, points[k - 1]) > 1e-9]
    if len(points) < 2:
        raise ValueError('Solid sweep: the path needs at least two distinct points')
    start = points[0]
    moved = [[p[i] - start[i] for i in range(3)] for p in points]
    if tool['kind'] == 'flat':
        axis = tool['axis']
        for a, b in zip(moved, moved[1:]):
            step = [b[i] - a[i] for i in range(3)]
            along = abs(sum(step[i] * axis[i] for i in range(3)))
            if along > 1e-6 * max(1.0, math.sqrt(sum(c * c for c in step))) and along > 1e-9:
                tool = {'kind': 'body', 'solid': spec_of(raw['tool'])}    # climbing along its axis: swept as a body (round 3), no longer refused
                break
    made = native_solid({'op': 'b7_sweep_tool', 'tool': tool, 'moves': moved})
    return apply_operation(made, {**raw, 'operation': raw.get('operation') or 'cut'}, 'Solid sweep')


def make_sweep_tool(s):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakeSphere
    from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    from mtstudio.kernel.geometry_kernel import _single_solid
    from mtstudio.kernel.occ_compat import list_of_shape
    tool, moves = s['tool'], s['moves']
    if tool['kind'] == 'body':
        from mtstudio.kernel.geometry_round3_features import make_body_sweep
        return make_body_sweep(tool['solid'], moves)
    pieces = []
    if tool['kind'] == 'ball':
        r, c = tool['radius'], tool['centre']
        at = [[c[i] + m[i] for i in range(3)] for m in moves]
        for p in at:
            pieces.append(BRepPrimAPI_MakeSphere(gp_Pnt(*p), r).Shape())
        for a, b in zip(at, at[1:]):
            length = math.dist(a, b)
            if length > 1e-12:
                pieces.append(BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*a), gp_Dir(*[(b[i] - a[i]) / length for i in range(3)])), r, length).Shape())
    else:
        r, h, axis, base = tool['radius'], tool['height'], tool['axis'], tool['base']
        at = [[base[i] + m[i] for i in range(3)] for m in moves]
        for p in at:
            pieces.append(BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*p), gp_Dir(*axis)), r, h).Shape())
        for a, b in zip(at, at[1:]):
            length = math.dist(a, b)
            if length <= 1e-12:
                continue
            x = [(b[i] - a[i]) / length for i in range(3)]
            y = _cross3(axis, x)
            corner = [a[i] - r * y[i] for i in range(3)]
            frame = gp_Ax2(gp_Pnt(*corner), gp_Dir(*axis), gp_Dir(*x))     # x along the move, y across it, z up the cutter axis
            pieces.append(BRepPrimAPI_MakeBox(frame, length, 2 * r, h).Shape())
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


def merge_tangent_wrap(impl):
    """Sweep with Merge tangent faces (Audit PF-024): the swept faces that meet smoothly on one surface merged into one (Open CASCADE
    ShapeUpgrade_UnifySameDomain), on the sweep itself before it is joined or cut. Off (the default): the sweep as before."""
    def run(raw):
        from mtstudio.kernel.geometry_feature_options import apply_operation
        from mtstudio.kernel.geometry_kernel import _carry, native_solid, spec_of
        from mtstudio.kernel.geometry_upto import flag
        if not flag(raw.get('mergeTangent')):
            return impl(raw)
        alone = impl({**raw, 'operation': 'new', 'targets': []})
        merged = _carry(native_solid({'op': 'b7_unify', 'solid': spec_of(alone)}), alone)
        return apply_operation(merged, raw, 'Sweep')
    return run


def make_unify(s):
    from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
    from mtstudio.kernel.geometry_kernel import _single_solid, build_shape
    unify = ShapeUpgrade_UnifySameDomain(build_shape(s['solid']), True, True, True)
    unify.Build()
    return _single_solid(unify.Shape(), 'Merge tangent faces')
