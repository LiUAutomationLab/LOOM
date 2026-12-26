"""Options of the Model-tab features that SolidCraft has and MT lacked (tools/feature_gaps/options_gaps.py), added to the existing
operations through ops/model_options.py (EXTENDS), so every saved model keeps its operation names and, with the new inputs left at their
defaults, its build specs and its results.

- Operation (new | join | cut | intersect, with target bodies) on the main solid-making features: the new solid is fused with, cut out
  of or intersected with the targets in the same step, through the same booleans as Boolean union / difference / intersection.
- Shell: faces to remove picked by points (any faces, not only the horizontal top or bottom), the wall inside, outside or on both sides
  of the skin, a thickness of its own for some faces, and the removed faces grown along tangent neighbours.

Faces are named by points near them (`at`), as Fillet and Press pull name theirs; the points live in the build spec, so the faces are
found again when the part is rebuilt."""
import math

OPERATIONS = ('new', 'join', 'cut', 'intersect')
OPERATION_INPUTS = {'operation': 'String', 'targets': 'List<Solid>'}


# ---------------------------------------------------------------- operation (new | join | cut | intersect)
def operation_of(raw):
    text = str(raw.get('operation') or 'new').strip().lower()
    if text not in OPERATIONS:
        raise ValueError(f"operation must be one of: {', '.join(OPERATIONS)}")
    return text


def apply_operation(result, raw, what='The feature'):
    """`result` (the feature's own new solid) joined to, cut out of or intersected with the target bodies; unchanged for operation new.
    Several targets: join fuses them all with the feature (pieces that do not touch stay bodies of one part); cut and intersect act on
    every target, kept as the bodies of one part."""
    operation = operation_of(raw)
    if operation == 'new':
        return result
    from mtstudio.kernel.geometry_kernel import _carry, native_solid, spec_of
    targets = [solid for solid in (raw.get('targets') or []) if isinstance(solid, dict)]
    if not targets:
        raise ValueError(f'{what}: operation {operation} needs the bodies to {operation} (targets): pick them in the 3D view')
    if not isinstance(result, dict):
        raise ValueError(f'{what}: operation {operation} works on a solid result only')
    tool = spec_of(result)
    if operation == 'join':
        spec = spec_of(targets[0])
        for solid in [*targets[1:], result]:
            spec = {'op': 'boolean', 'kind': 'union', 'a': spec, 'b': spec_of(solid), 'bodies': True}
        made = native_solid(spec)
    else:
        base = spec_of(targets[0])
        for solid in targets[1:]:
            base = {'op': 'boolean', 'kind': 'union', 'a': base, 'b': spec_of(solid), 'bodies': True}
        kind = 'difference' if operation == 'cut' else 'intersection'
        made = native_solid({'op': 'boolean', 'kind': kind, 'a': base, 'b': tool, **({'bodies': True} if kind == 'difference' else {})})
    return _carry(made, targets[0])


def with_operation(what):
    """EXTENDS wrapper: the operation's own implementation, then apply_operation."""
    def wrap(impl):
        def run(raw):
            operation_of(raw)     # a wrong word is refused before any geometry is made
            produced = impl(raw)
            inner = produced.get('solid') if isinstance(produced, dict) else None
            if isinstance(inner, dict) and ('build' in inner or 'representation' in inner):   # an operation with several outputs
                return {**produced, 'solid': apply_operation(produced['solid'], raw, what)}
            return apply_operation(produced, raw, what)
        return run
    return wrap


# ---------------------------------------------------------------- shell
SHELL_SIDES = ('inside', 'outside', 'both')


def _points(raw, key):
    from mtstudio.kernel.geometry_kernel import _point
    return [list(_point(point, key)) for point in (raw.get(key) or [])]


def shell_wrap(impl):
    """Shell with the SolidCraft options; with every new input at its default the original shellSolid runs unchanged."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _carry, _facing_of, _num, native_solid, spec_of
        from mtstudio.kernel.geometry_upto import flag
        side = str(raw.get('side') or 'inside').strip().lower()
        if side not in SHELL_SIDES:
            raise ValueError(f"Shell side must be one of: {', '.join(SHELL_SIDES)}")
        near = _points(raw, 'at')
        thick_at = _points(raw, 'thicknessAt')
        thicknesses = [_num(value, 'thicknesses', positive=True) for value in (raw.get('thicknesses') or [])]
        tangent = flag(raw.get('tangent'))
        if not near and not thick_at and side == 'inside' and not tangent:
            return impl(raw)
        thickness = _num(raw['thickness'], 'thickness', positive=True)
        opening = str(raw.get('open', 'top')).strip().lower()
        if opening not in ('top', 'bottom', 'both'):
            raise ValueError('Shell open must be one of: top, bottom, both')
        if thick_at and len(thicknesses) not in (1, len(thick_at)):
            raise ValueError('Give one thickness for every thicknessAt point (or one for them all)')
        if thick_at and side == 'both':
            raise ValueError('A thickness per face works with side inside or outside')
        spec = {'op': 'p11_shell', 'solid': spec_of(raw['solid']), 'thickness': thickness, 'side': side}
        if near:
            spec['near'] = near
            facing = _facing_of(raw.get('at'))
            if facing:
                spec['facing'] = facing
        else:
            spec['open'] = opening
        if thick_at:
            spec['thickAt'] = thick_at
            if _facing_of(raw.get('thicknessAt')):
                spec['thickFacing'] = _facing_of(raw.get('thicknessAt'))
            spec['thicknesses'] = thicknesses * len(thick_at) if len(thicknesses) == 1 else thicknesses
        if tangent:
            spec['tangent'] = True
        return _carry(native_solid(spec), raw['solid'])
    return run


def _horizontal_faces(base, opening):
    """The flat level faces at the top and/or bottom of a solid."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Plane
    from mtstudio.kernel.geometry_kernel import _unique_faces
    from mtstudio.kernel.geometry_mesh import _tight_box
    flat, free = [], False
    for face in _unique_faces(base):
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() != GeomAbs_Plane:
            free = True
            height = _level_height(face)      # the flat bottom of a loft or a SubD body is a spline that happens to be flat
            if height is not None:
                flat.append((height, face))
        elif abs(surface.Plane().Axis().Direction().Z()) >= 1 - 1e-6:
            flat.append((surface.Plane().Location().Z(), face))      # a level face is at one height
    box = _tight_box(base)      # not the quick box: that of a trimmed skin still reaches as far as the whole skin did, and the flat top was "not at the top"
    zmin, zmax = box.CornerMin().Z(), box.CornerMax().Z()
    tolerance = 1e-5 if free else 1e-6 * max(1.0, zmax - zmin)
    return [face for z, face in flat if opening in ('top', 'both') and z >= zmax - tolerance or opening in ('bottom', 'both') and z <= zmin + tolerance]


def _level_height(face):
    """The height of a spline face that is flat and level, else None."""
    from OCP.BRep import BRep_Tool
    from OCP.Geom import Geom_BSplineSurface
    surface = BRep_Tool.Surface_s(face)
    if not isinstance(surface, Geom_BSplineSurface) or surface.NbUPoles() * surface.NbVPoles() > 4000:
        return None
    heights = [surface.Pole(i, j).Z() for i in range(1, surface.NbUPoles() + 1) for j in range(1, surface.NbVPoles() + 1)]
    return sum(heights) / len(heights) if max(heights) - min(heights) < 1e-8 else None


def tangent_chain(base, faces):
    """The faces and every face joined to them across a smooth (tangent) edge, and so on: a fillet beside a removed face goes with it."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepLib import BRepLib
    from OCP.GeomAbs import GeomAbs_C0
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
    from OCP.TopExp import TopExp, TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_edge, occ_face, shape_ancestor_map
    BRepLib.EncodeRegularity_s(base, 1e-4)
    ancestors = shape_ancestor_map()
    TopExp.MapShapesAndAncestors_s(base, TopAbs_EDGE, TopAbs_FACE, ancestors)
    chosen = list(faces)
    queue = list(faces)
    while queue:
        face = queue.pop()
        explorer = TopExp_Explorer(face, TopAbs_EDGE)
        while explorer.More():
            edge = occ_edge(explorer.Current())
            explorer.Next()
            if not ancestors.Contains(edge):
                continue
            for other in ancestors.FindFromKey(edge):
                other = occ_face(other)
                if any(other.IsSame(known) for known in chosen):
                    continue
                if BRep_Tool.Continuity_s(edge, face, other) != GeomAbs_C0:
                    chosen.append(other)
                    queue.append(other)
    return chosen


def _thick(base, removed, offset, per_face=()):
    """The thick solid (BRepOffset) of `base` with `removed` open, wall `offset` (negative inward). Tried with arc joins first (what
    BRepOffsetAPI_MakeThickSolid does, the original Shell) then intersection joins for an inward wall, the other way round for an outward
    one (its outside corners stay sharp); a result that is not a sound solid, or that
    is not smaller than the solid for an inward wall, counts as failed."""
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.BRepOffset import BRepOffset_MakeOffset, BRepOffset_Skin
    from OCP.GeomAbs import GeomAbs_Arc, GeomAbs_Intersection
    from mtstudio.kernel.geometry_wall import _roughly, smaller
    last = None
    for join in ((GeomAbs_Arc, GeomAbs_Intersection) if offset < 0 else (GeomAbs_Intersection, GeomAbs_Arc)):   # outside: sharp corners
        maker = BRepOffset_MakeOffset()
        maker.Initialize(base, offset, 1e-4, BRepOffset_Skin, False, False, join, False, False)
        for face in removed:
            maker.AddFace(face)
        for face, value in per_face:
            maker.SetOffsetOnFace(face, value)
        try:
            maker.MakeThickSolid()
        except Exception as error:    # StdFail_NotDone
            last = error
            continue
        if not maker.IsDone() or maker.Shape().IsNull():
            last = maker.Error()
            continue
        shape = maker.Shape()
        if BRepCheck_Analyzer(shape).IsValid() and (_roughly(shape) > 0 if offset > 0 else smaller(shape, base)):
            from mtstudio.kernel import history_naming
            history_naming.record('shell', maker, [('A', base)], shape, offsets=True)   # Round 3 PF-036: kept faces keep names, walls o(name)
            return shape
        last = 'not a sound wall'
    raise ValueError(f'Shell failed ({last}): the wall may be too thick for this solid, or the faces to remove do not leave a sound wall')


def _void_shell(base, removed, t):
    """Shell an inward wall the long way, when BRepOffset cannot make it in one step (an extruded outline filleted all round, opened at its
    flat base: "not a sound wall" with either join; APP_GAPS_FROM_BIKE_WORK_2026-11-29.md, gap 3). The whole solid offset inward by the wall
    is cut out, leaving a closed shell, and each flat face to remove is opened by cutting the wall under it (a prism of the face through
    the wall). Where the face meets a fillet the opening stops, so the wall keeps a lip there, as a moulded part has. Flat faces only."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.BRepOffset import BRepOffset_Skin
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffsetShape
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.GeomAbs import GeomAbs_Arc, GeomAbs_Plane
    from OCP.ShapeFix import ShapeFix_Solid
    from OCP.TopAbs import TopAbs_REVERSED, TopAbs_SHELL, TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    from OCP.gp import gp_Trsf, gp_Vec
    from mtstudio.kernel.geometry_wall import smaller
    from mtstudio.kernel.kernel_options import tune
    offset = BRepOffsetAPI_MakeOffsetShape()
    offset.PerformByJoin(base, -t, 1e-4, BRepOffset_Skin, False, False, GeomAbs_Arc)
    if not offset.IsDone() or offset.Shape().IsNull() or not smaller(offset.Shape(), base):
        raise ValueError('Shell failed (the solid cannot be offset inward by the wall): the wall may be too thick for this solid')
    inner = offset.Shape()
    if inner.ShapeType() != TopAbs_SOLID:          # the offset of a compound comes back as a closed shell: the solid inside it
        shells = TopExp_Explorer(inner, TopAbs_SHELL)
        if not shells.More():
            raise ValueError('Shell failed (the solid cannot be offset inward by the wall): the wall may be too thick for this solid')
        inner = ShapeFix_Solid().SolidFromShell(TopoDS.Shell(shells.Current()))
    cut = tune(BRepAlgoAPI_Cut(base, inner))
    cut.Build()
    if not cut.IsDone() or cut.Shape().IsNull():
        raise ValueError('Shell failed (cutting out the inward offset did not work): the wall may be too thick for this solid')
    shape = cut.Shape()
    for face in removed:
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() != GeomAbs_Plane:
            raise ValueError('Shell failed: this solid can only be shelled with flat faces open (the faces to remove here are curved)')
        normal = surface.Plane().Axis().Direction()
        if face.Orientation() == TopAbs_REVERSED:
            normal.Reverse()
        lift = gp_Trsf()
        lift.SetTranslation(gp_Vec(normal).Multiplied(t * 0.5))
        start = BRepBuilderAPI_Transform(face, lift, True).Shape()
        prism = BRepPrimAPI_MakePrism(start, gp_Vec(normal).Multiplied(-t * 2.0)).Shape()
        opening = tune(BRepAlgoAPI_Cut(shape, prism))
        opening.Build()
        if not opening.IsDone() or opening.Shape().IsNull():
            raise ValueError('Shell failed (opening a face through the wall did not work)')
        shape = opening.Shape()
    if not BRepCheck_Analyzer(shape).IsValid() or not smaller(shape, base):
        raise ValueError('Shell failed (not a sound wall): the wall may be too thick for this solid, or the faces to remove do not leave a sound wall')
    return shape


def is_free_form(shape):
    """Whether any face of a shape is a spline (or the offset of something)."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_BezierSurface, GeomAbs_BSplineSurface, GeomAbs_OffsetSurface
    from mtstudio.kernel.geometry_kernel import _unique_faces
    return any(BRepAdaptor_Surface(face).GetType() in (GeomAbs_BezierSurface, GeomAbs_BSplineSurface, GeomAbs_OffsetSurface) for face in _unique_faces(shape))


def _inside_wall(base, removed, t, per_face):
    """The wall inside the skin, the ways there are in turn: Open CASCADE's own shell; on a free-form body the wall parted by offset sheets (geometry_wall); the solid
    cut out by its inward offset. On a free-form body the first is checked against the skin: it has called a wall sound whose rim stood 3.3 mm too high."""
    from mtstudio.kernel import geometry_wall
    from mtstudio.kernel.geometry_kernel import _unique_faces
    from mtstudio.kernel.history_naming import named_copy
    free = is_free_form(base)
    if free and not removed:      # closed all round: the inward offset is quickest, 0.2 s against 17 s by offset sheets on a lofted grip
        try:
            closed = _void_shell(*named_copy(base, removed), t)
            if geometry_wall.looseness(closed) < 3e-5:      # it once came back with edges 0.1 mm loose, and no cut near them worked
                return geometry_wall.checked(base, removed, closed, t)
        except ValueError:
            pass
    try:
        if not removed:      # closed all round: there is no face for that tool to open
            raise ValueError('nothing to open')
        if free and not per_face:      # on a copy: it alters the solid it is given, also when it fails, and the next way then fails on that
            shape = _thick(*named_copy(base, removed), -t)
        else:
            shape = _thick(base, removed, -t, per_face)
        return geometry_wall.checked(base, removed, shape, t) if free and not per_face else shape
    except ValueError as error:
        if per_face:
            raise
        first = error
    told = None
    if free and len(_unique_faces(base)) <= 600:
        try:
            return geometry_wall.wall(base, removed, t)
        except (ValueError, RuntimeError) as error:
            told = error
    try:
        shape = _void_shell(*(named_copy(base, removed) if free else (base, removed)), t)     # a filleted body Open CASCADE cannot shell in one step (a saddle)
        return geometry_wall.checked(base, removed, shape, t) if free else shape
    except ValueError as error:
        if told is not None:
            raise ValueError(f'Shell failed: {told}') from first
        raise error


def make_shell(s):
    """Shell: the faces named (or the open top/bottom), grown along tangent neighbours if asked, removed; the wall of `thickness` laid
    inside the skin, outside it, or half each way; faces named by thickAt get their own thickness."""
    from mtstudio.kernel.geometry_face_edit import faces_named
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _single_solid, _select_faces, build_shape
    base = build_shape(s['solid'])
    removed = faces_named(base, s) if s.get('near') else _horizontal_faces(base, s.get('open', 'top'))
    if not removed:
        raise ValueError(f"Shell found no horizontal {s.get('open', 'top')} face to open on this solid: pick the faces to remove (at)")
    if s.get('tangent'):
        removed = tangent_chain(base, removed)
    per_face = []
    for index, (point, value) in enumerate(zip(s.get('thickAt') or [], s.get('thicknesses') or [])):
        way = (s.get('thickFacing') or [])[index:index + 1]
        sign = 1.0 if s['side'] == 'outside' else -1.0
        per_face += [(face, sign * value) for face in _select_faces(base, '', [point], way if way and way[0] else None)]
    t = s['thickness']
    if s['side'] == 'inside':
        shape = _inside_wall(base, removed, t, per_face)
    elif s['side'] == 'outside':
        shape = _thick(base, removed, t, per_face)
    else:
        shape = _boolean_shape('union', _thick(base, removed, -t / 2), _thick(base, removed, t / 2))
    return _single_solid(shape, 'Shell')


# ---------------------------------------------------------------- extrude options
THIN_SIDES = ('inside', 'centre', 'outside', 'both')


def thin_wrap(impl):
    """Extrude thin with the wall side: inside the outline (the default), centred on it, outside it, or `wall` inside and `wall2` outside."""
    def run(raw):
        from mtstudio.kernel.geometry_extrude_options import _loops_of
        from mtstudio.kernel.geometry_kernel import _num, _unit, native_solid
        side = str(raw.get('side') or 'inside').strip().lower()
        if side not in THIN_SIDES:
            raise ValueError(f"side must be one of: {', '.join(THIN_SIDES)}")
        if side == 'inside':
            return impl(raw)
        distance, wall = _num(raw['distance'], 'distance'), _num(raw['wall'], 'wall', positive=True)
        if abs(distance) <= 1e-9:
            raise ValueError('Extrusion requires a nonzero distance')
        inner, outer = {'centre': (wall / 2, wall / 2), 'outside': (0.0, wall), 'both': (wall, _num(raw.get('wall2', 0.0), 'wall2', nonnegative=True))}[side]
        loops, normal = _loops_of(raw['profile'], raw['plane'])
        plane_normal = _unit(raw['plane']['normal'], 'Extrusion')
        return native_solid({'op': 'p11_thin_extrude', 'loops': loops, 'normal': normal, 'vector': [c * distance for c in plane_normal],
                             'inner': inner, 'outer': outer})
    return run


def _offset_wire(face, distance):
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset
    from mtstudio.kernel.offset_safe import SafeOffset
    from OCP.GeomAbs import GeomAbs_Intersection
    from OCP.TopAbs import TopAbs_WIRE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_wire
    offset = SafeOffset(face, GeomAbs_Intersection)
    offset.Perform(distance)
    if not offset.IsDone() or offset.Shape().IsNull():
        raise ValueError('The wall is too thick for this profile. Use a thinner wall.')
    explorer = TopExp_Explorer(offset.Shape(), TopAbs_WIRE)
    if not explorer.More():
        raise ValueError('The wall is too thick for this profile: the inside disappears. Use a thinner wall.')
    return occ_wire(explorer.Current())


def make_thin_extrude(s):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.gp import gp_Vec
    from mtstudio.kernel.geometry_kernel import _single_solid, _sketch_face
    from mtstudio.kernel.kernel_options import tuned_boolean
    outline = _sketch_face(s['loops'][:1], s['normal'])
    vector = gp_Vec(*s['vector'])
    from mtstudio.kernel import history_naming
    outside = BRepBuilderAPI_MakeFace(_offset_wire(outline, s['outer']), True).Face() if s['outer'] > 1e-12 else outline
    body = BRepPrimAPI_MakePrism(outside, vector, True)
    history_naming.record_prism('thin', body, outside)      # Round 4 PF-036: the walls named by the profile edges, outside and inside
    inside = outline if s['inner'] <= 1e-12 else BRepBuilderAPI_MakeFace(_offset_wire(outline, -s['inner']), True).Face()
    hollow = BRepPrimAPI_MakePrism(inside, vector, True)
    history_naming.record_prism('thinIn', hollow, inside)
    body, hollow = body.Shape(), hollow.Shape()
    cut = tuned_boolean(BRepAlgoAPI_Cut, body, hollow)
    if not cut.IsDone() or cut.Shape().IsNull():
        raise ValueError('The thin-wall extrusion could not be built')
    return _single_solid(cut.Shape(), 'Thin-wall extrusion')


def drafted_wrap(impl):
    """Extrude drafted with a second side: distance2 > 0 also grows the profile that far the other way, drafted by the same angle (angle2
    when it is not zero)."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _num, native_solid, spec_of
        distance2 = _num(raw.get('distance2', 0.0), 'distance2', nonnegative=True)
        first = impl(raw)
        if distance2 <= 1e-12:
            return first
        angle2 = _num(raw.get('angle2', 0.0), 'angle2')
        distance = _num(raw['distance'], 'distance')
        second = impl({**raw, 'distance': -distance2 if distance > 0 else distance2, 'angle': angle2 if abs(angle2) > 1e-12 else raw['angle']})
        return native_solid({'op': 'boolean', 'kind': 'union', 'a': spec_of(first), 'b': spec_of(second)})
    return run


def start_offset(solid, raw, normal):
    """The solid moved `startOffset` along the profile plane normal (the extrusion starts that far off its sketch)."""
    from mtstudio.kernel.geometry_kernel import _num, _transformed, _unit
    offset = _num(raw.get('startOffset', 0.0) or 0.0, 'startOffset')
    if abs(offset) <= 1e-12:
        return solid
    n = _unit(normal, 'Extrusion')
    return _transformed(solid, kind='translate', vector=[c * offset for c in n])


def offset_wrap(impl):
    """An operation that reads startOffset: the solid it makes moved that far along the profile plane's normal."""
    def run(raw):
        return start_offset(impl(raw), raw, raw['plane']['normal'])
    return run


# ---------------------------------------------------------------- revolve options
def revolve_wrap(impl):
    """Revolve with a second angle on the other side of the profile (angle2) or turned half each way (symmetric)."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _line, _num, _transformed
        from mtstudio.kernel.geometry_upto import flag
        angle2 = _num(raw.get('angle2', 0.0) or 0.0, 'angle2', nonnegative=True)
        symmetric = flag(raw.get('symmetric'))
        if angle2 <= 1e-12 and not symmetric:
            return impl(raw)
        angle = _num(raw['angle'], 'angle', positive=True)
        if symmetric:
            total, back = angle, angle / 2
        else:
            total, back = angle + angle2, angle2
        if total > 2 * math.pi + 1e-9:
            raise ValueError('The two revolve angles together must not exceed 360 degrees')
        solid = impl({**raw, 'angle': min(total, 2 * math.pi)})
        start, end = _line(raw['axis'])
        if total >= 2 * math.pi - 1e-9:
            return solid
        return _transformed(solid, kind='rotate', axis_start=list(start), axis_end=list(end), angle=-back)
    return run


# ---------------------------------------------------------------- primitives: centre placement, diameters, pipe wall, coil inputs
def box_wrap(impl):
    """Box placed by its centre (anchor centre: the corner point is the middle of the box, so it stays centred when resized)."""
    def run(raw):
        anchor = str(raw.get('anchor') or 'corner').strip().lower()
        if anchor not in ('corner', 'centre'):
            raise ValueError('anchor must be corner or centre')
        if anchor == 'corner':
            return impl(raw)
        x, y, z = raw['corner']['coordinates']
        corner = {**raw['corner'], 'coordinates': [x - raw['sizeX'] / 2, y - raw['sizeY'] / 2, z - raw['sizeZ'] / 2]}
        return impl({**raw, 'corner': corner})
    return run


def cone_wrap(impl):
    """Cone sized by diameters (entry diameter: diameterStart and diameterEnd, 0 = a point) instead of radii."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _num
        entry = str(raw.get('entry') or 'radius').strip().lower()
        if entry not in ('radius', 'diameter'):
            raise ValueError('entry must be radius or diameter')
        if entry == 'radius':
            return impl(raw)
        return impl({**raw, 'radiusStart': _num(raw.get('diameterStart', 0.0), 'diameterStart', nonnegative=True) / 2,
                     'radiusEnd': _num(raw.get('diameterEnd', 0.0), 'diameterEnd', nonnegative=True) / 2})
    return run


def diameter_of(raw, key='radius'):
    """The radius, or half the diameter when one is given (diameter > 0)."""
    from mtstudio.kernel.geometry_kernel import _num
    diameter = _num(raw.get('diameter', 0.0) or 0.0, 'diameter', nonnegative=True)
    return diameter / 2 if diameter > 1e-12 else raw[key]


def pipe_wrap(impl):
    """Pipe along a curve with a diameter entry and a wall: wall > 0 makes it hollow (the bore is the pipe less twice the wall)."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _num, native_solid, spec_of
        radius = diameter_of(raw)
        wall = _num(raw.get('wall', 0.0) or 0.0, 'wall', nonnegative=True)
        solid = impl({**raw, 'radius': radius})
        if wall <= 1e-12:
            return solid
        if wall >= radius:
            raise ValueError('The wall must be thinner than the pipe radius')
        bore = impl({**raw, 'radius': radius - wall})
        return native_solid({'op': 'boolean', 'kind': 'difference', 'a': spec_of(solid), 'b': spec_of(bore)})
    return run


COIL_DRIVES = ('pitch and turns', 'height and turns', 'height and pitch')
COIL_PLACES = ('centre', 'inside', 'outside')


def coil_wrap(impl):
    """Coil by any two of turns, height and pitch (drive), its radius to the wire centre, the inside or the outside of the coil (place),
    or a diameter instead of the radius."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _num
        drive = str(raw.get('drive') or 'pitch and turns').strip().lower()
        place = str(raw.get('place') or 'centre').strip().lower()
        if drive not in COIL_DRIVES:
            raise ValueError(f"drive must be one of: {', '.join(COIL_DRIVES)}")
        if place not in COIL_PLACES:
            raise ValueError(f"place must be one of: {', '.join(COIL_PLACES)}")
        values = dict(raw)
        values['radius'] = diameter_of(raw)
        if drive != 'pitch and turns':
            height = _num(raw.get('height', 0.0), 'height', positive=True)
            if drive == 'height and turns':
                values['pitch'] = height / _num(raw['turns'], 'turns', positive=True)
            else:
                values['turns'] = height / _num(raw['pitch'], 'pitch', positive=True)
        if place != 'centre':
            wire = _num(raw['wire'], 'wire', positive=True)
            values['radius'] = values['radius'] + (wire / 2 if place == 'inside' else -wire / 2)
        return impl(values)
    return run


# ---------------------------------------------------------------- chamfer flip
def chamfer_flip_wrap(impl):
    """Chamfer with flip: the first distance (and the angle) measured along the other face of each edge. Two distances: the same as
    swapping them; distance and angle: built on the second face (make_chamfer_flip)."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _carry, native_solid
        from mtstudio.kernel.geometry_upto import flag
        if not flag(raw.get('flip')):
            return impl(raw)
        if 'distance2' in raw and 'angle' not in raw:
            return impl({**raw, 'distance': raw['distance2'], 'distance2': raw['distance']})
        made = impl(raw)
        return _carry(native_solid({**made['build'], 'op': 'p11_chamfer_flip'}), raw['solid'])
    return run


def _faces_of_edge(shape, edge):
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_face
    found = []
    faces = TopExp_Explorer(shape, TopAbs_FACE)
    while faces.More():
        face = occ_face(faces.Current())
        faces.Next()
        edges = TopExp_Explorer(face, TopAbs_EDGE)
        while edges.More():
            if edges.Current().IsSame(edge) and not any(face.IsSame(other) for other in found):
                found.append(face)
                break
            edges.Next()
    return found


def make_chamfer_flip(s):
    """The distance-and-angle chamfer of geometry_kernel's edge treatment, measured from the second face of each edge instead of the first."""
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.BRepFilletAPI import BRepFilletAPI_MakeChamfer
    from mtstudio.kernel.geometry_kernel import _bodies, _nearest_edges, _select_edges, _unique_edges, build_shape
    base = build_shape(s['solid'])
    edges = _select_edges(base, s.get('selector', 'all'), s.get('near') or (), s.get('facing'))
    if s.get('except_near'):
        left_out = _nearest_edges(base, _unique_edges(base), s['except_near'], None)
        edges = [edge for edge in edges if not any(edge.IsSame(other) for other in left_out)]
    builder = BRepFilletAPI_MakeChamfer(base)
    for edge in edges:
        faces = _faces_of_edge(base, edge)
        if len(faces) < 2:
            raise ValueError('That edge has only one face, so there is no other face to measure the chamfer from')
        builder.AddDA(s['size'], s['angle'], edge, faces[1])
    builder.Build()
    if not builder.IsDone() or not BRepCheck_Analyzer(builder.Shape()).IsValid():
        raise ValueError('The chamfer failed: the distance may be too large for the edge')
    return _bodies(builder.Shape(), 'Chamfer')


# ---------------------------------------------------------------- split face by a body or a sketch
def split_face_wrap(impl):
    """Split face by the skins of other solids (tools: the line where each meets the face) or by sketch outlines projected onto the face
    along the sketch normal (profiles), instead of a plane; with neither, the plane splits it as before."""
    def run(raw):
        from mtstudio.kernel.geometry_extrude_options import _loops_of
        from mtstudio.kernel.geometry_face_edit import picked_spec
        from mtstudio.kernel.geometry_kernel import _carry, native_solid, spec_of
        tools = [solid for solid in raw.get('tools') or [] if isinstance(solid, dict)]
        profiles = [profile for profile in raw.get('profiles') or [] if isinstance(profile, dict)]
        if not tools and not profiles:
            return impl(raw)
        spec = {'op': 'p11_split_face', **picked_spec(raw), 'tools': [spec_of(solid) for solid in tools], 'sketches': []}
        for profile in profiles:
            loops, normal = _loops_of(profile, {'normal': profile.get('normal') or _polygon_normal(profile)})
            spec['sketches'].append({'loops': loops, 'normal': list(normal)})
        return _carry(native_solid(spec), raw['solid'])
    return run


def _polygon_normal(profile):
    """The normal of a polygon profile's plane (Newell's method over its corners)."""
    from mtstudio.kernel.geometry_extrusion import polygon_coordinates
    points = [list(p) for p in polygon_coordinates(profile['points'])]
    n = [0.0, 0.0, 0.0]
    for a, b in zip(points, points[1:] + points[:1]):
        n[0] += (a[1] - b[1]) * (a[2] + b[2])
        n[1] += (a[2] - b[2]) * (a[0] + b[0])
        n[2] += (a[0] - b[0]) * (a[1] + b[1])
    size = math.sqrt(sum(c * c for c in n))
    if size <= 1e-15:
        raise ValueError('The profile has no plane (its points lie on a line)')
    return [c / size for c in n]


def make_split_face(s):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Section
    from OCP.BRepFeat import BRepFeat_SplitShape
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_WIRE
    from OCP.TopExp import TopExp_Explorer
    from OCP.gp import gp_Trsf, gp_Vec
    from mtstudio.kernel.geometry_bodies import _limits
    from mtstudio.kernel.geometry_face_edit import faces_named
    from mtstudio.kernel.geometry_kernel import _bodies, _sketch_face, build_shape
    from mtstudio.kernel.kernel_options import moved_shape
    from mtstudio.kernel.occ_compat import occ_edge
    base = build_shape(s['solid'])
    limits = _limits([base])
    reach = 4 * math.dist(limits[:3], limits[3:]) + 1.0
    cutters = [build_shape(tool) for tool in s.get('tools') or []]
    for sketch in s.get('sketches') or []:    # each outline swept both ways along the sketch normal: a wall that meets the face along the projection
        face = _sketch_face(sketch['loops'], sketch['normal'])
        shift = gp_Trsf()
        shift.SetTranslation(gp_Vec(*[-reach * c for c in sketch['normal']]))
        wires = TopExp_Explorer(moved_shape(face, shift), TopAbs_WIRE)
        while wires.More():
            cutters.append(BRepPrimAPI_MakePrism(wires.Current(), gp_Vec(*[2 * reach * c for c in sketch['normal']])).Shape())
            wires.Next()
    split = BRepFeat_SplitShape(base)
    added = 0
    for face in faces_named(base, s):
        for cutter in cutters:
            section = BRepAlgoAPI_Section(face, cutter)
            section.Build()
            explorer = TopExp_Explorer(section.Shape(), TopAbs_EDGE)
            while explorer.More():
                split.Add(occ_edge(explorer.Current()), face)
                added += 1
                explorer.Next()
    if not added:
        raise ValueError('The tools or sketches do not cross the face')
    split.Build()
    if not split.IsDone():
        raise ValueError('Open CASCADE could not split the face')
    return _bodies(split.Shape(), 'Split face')


# ---------------------------------------------------------------- split a solid by surfaces or sketch lines
def op_split_by_surfaces(raw):
    """A solid cut into pieces by surfaces (a filled, lofted or offset surface, a patch) and by open lines (paths) swept along the normal of
    a plane right through the part, as a sketch line splits a body. Gives every piece as one multi-body solid and as a list (parts), the
    pieces in the order Open CASCADE's splitter gives them."""
    from mtstudio.kernel.geometry_features import path_spec
    from mtstudio.kernel.geometry_kernel import _carry, _unit, build_shape, native_solid, spec_of
    from mtstudio.kernel.geometry_surface_recipes import recipe_of
    surfaces = [recipe_of(surface, 'Split by surface') for surface in raw.get('surfaces') or [] if isinstance(surface, dict)]
    paths = [path_spec(path) for path in raw.get('paths') or [] if isinstance(path, dict)]
    if not surfaces and not paths:
        raise ValueError('Give the surfaces or the lines (paths) to split the solid with')
    spec = {'op': 'p11_split_surfaces', 'solid': spec_of(raw['solid']), 'surfaces': surfaces, 'paths': paths}
    if paths:
        plane = raw.get('plane')
        if not isinstance(plane, dict):
            raise ValueError('Lines split along the normal of a plane: give the sketch plane (plane)')
        spec['direction'] = list(_unit(plane['normal'], 'Split'))
    whole = _carry(native_solid(spec), raw['solid'])
    from mtstudio.kernel.geometry_kernel import _solid_count
    count = _solid_count(build_shape(spec))
    parts = [_carry(native_solid({'op': 'p11_split_piece', 'whole': spec, 'index': index}), raw['solid']) for index in range(count)]
    return {'solid': whole, 'parts': parts, 'count': count}


def _split_pieces(s):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Splitter
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    from OCP.gp import gp_Trsf, gp_Vec
    from mtstudio.kernel.geometry_bodies import _limits
    from mtstudio.kernel.geometry_construct import curve_wire
    from mtstudio.kernel.geometry_kernel import build_shape
    from mtstudio.kernel.geometry_surface_recipes import shape as recipe_shape
    from mtstudio.kernel.kernel_options import moved_shape
    from mtstudio.kernel.occ_compat import list_of_shape, occ_solid
    base = build_shape(s['solid'])
    limits = _limits([base])
    reach = 4 * math.dist(limits[:3], limits[3:]) + 1.0
    tools = list_of_shape()
    for recipe in s.get('surfaces') or []:
        tools.Append(recipe_shape(recipe))
    for path in s.get('paths') or []:
        shift = gp_Trsf()
        shift.SetTranslation(gp_Vec(*[-reach * c for c in s['direction']]))
        tools.Append(BRepPrimAPI_MakePrism(moved_shape(curve_wire(path), shift), gp_Vec(*[2 * reach * c for c in s['direction']])).Shape())
    arguments = list_of_shape()
    arguments.Append(base)
    splitter = BRepAlgoAPI_Splitter()
    splitter.SetArguments(arguments)
    splitter.SetTools(tools)
    splitter.Build()
    if not splitter.IsDone():
        raise ValueError('Open CASCADE could not split the solid')
    pieces = []
    explorer = TopExp_Explorer(splitter.Shape(), TopAbs_SOLID)
    while explorer.More():
        pieces.append(occ_solid(explorer.Current()))
        explorer.Next()
    if len(pieces) < 2:
        raise ValueError('The surfaces or lines do not cut the solid in two: they must reach right across it')
    return pieces


def make_split_surfaces(s):
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound
    from mtstudio.kernel.geometry_kernel import _bodies
    compound, builder = TopoDS_Compound(), BRep_Builder()
    builder.MakeCompound(compound)
    for piece in _split_pieces(s):
        builder.Add(compound, piece)
    return _bodies(compound, 'Split by surface')


def make_split_piece(s):
    from mtstudio.kernel.geometry_kernel import _single_solid
    pieces = _split_pieces(s['whole'])
    if s['index'] >= len(pieces):
        raise ValueError('That piece of the split is gone: the split makes fewer pieces now')
    return _single_solid(pieces[s['index']], 'Split piece')


# ---------------------------------------------------------------- angle plane about a hinge line or through a pivot
def _turned(vector, axis, angle):
    """vector turned by angle about the unit axis (Rodrigues)."""
    c, s = math.cos(angle), math.sin(angle)
    dot = sum(a * b for a, b in zip(vector, axis))
    cross = [axis[1] * vector[2] - axis[2] * vector[1], axis[2] * vector[0] - axis[0] * vector[2], axis[0] * vector[1] - axis[1] * vector[0]]
    return [vector[i] * c + cross[i] * s + axis[i] * dot * (1 - c) for i in range(3)]


def angle_plane_wrap(impl):
    """Angle plane about any line (axis hinge: an edge's line, a round face's axis, a sketch line, given as hinge) or about its own U or V axis
    through a pivot point instead of its origin."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _datum, _line, _num, _point, _unit
        about = str(raw.get('axis') or 'U').strip()
        pivot = [list(_point(point, 'pivot')) for point in raw.get('pivot') or []]
        if about.lower() != 'hinge':
            return impl({**raw, 'plane': {**raw['plane'], 'origin': pivot[0]}}) if pivot else impl(raw)   # the U or V axis through the pivot
        hinges = [line for line in raw.get('hinge') or [] if isinstance(line, dict)]
        if not hinges:
            raise ValueError('axis hinge turns the plane about a line: give it (hinge), such as an edge axis or a sketch line')
        start, end = _line(hinges[0], 'hinge')
        direction = _unit([b - a for a, b in zip(start, end)], 'hinge')
        angle = _num(raw['angle'], 'angle')
        plane = raw['plane']
        origin = plane.get('origin') or [0.0, 0.0, 0.0]
        moved = [start[i] + c for i, c in enumerate(_turned([origin[k] - start[k] for k in range(3)], direction, angle))]
        return _datum(moved, _unit(_turned(list(plane['normal']), direction, angle), 'Angle plane'))
    return run


# ---------------------------------------------------------------- rib grown in its plane, flip
RIB_DIRECTIONS = ('normal', 'in plane')


def rib_wrap(impl):
    """Rib grown along the plane normal (the default: the path thickened in the plane and lifted by depth) or in the plane (the path
    widened by depth to one side within the plane, thickness centred on the plane), with flip for the other way."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _direction, _num, _path_points, native_solid
        from mtstudio.kernel.geometry_upto import flag
        direction = str(raw.get('direction') or 'normal').strip().lower()
        if direction not in RIB_DIRECTIONS:
            raise ValueError(f"direction must be one of: {', '.join(RIB_DIRECTIONS)}")
        flip = flag(raw.get('flip'))
        if direction == 'normal':
            return impl({**raw, 'depth': -raw['depth']}) if flip else impl(raw)
        depth = abs(_num(raw['depth'], 'depth'))
        thickness = _num(raw['thickness'], 'thickness', positive=True)
        wide = impl({**raw, 'thickness': 2 * depth, 'depth': thickness})   # the path widened by depth on each side, mitred at its corners
        polygon = wide['build']['polygon']
        count = len(_path_points(raw['path']))
        left, right = polygon[:count], polygon[count:][::-1]
        side = right if (flip != (_num(raw['depth'], 'depth') < 0)) else left
        points = [[(a + b) / 2 for a, b in zip(l, r)] for l, r in zip(left, right)]       # back on the path
        normal = _direction(raw['plane']['normal'], 'plane normal')
        outline = [[c - thickness / 2 * n for c, n in zip(p, normal)] for p in points + side[::-1]]
        return native_solid({'op': 'rib', 'polygon': outline, 'vector': [c * thickness for c in normal]})
    return run


# ---------------------------------------------------------------- reference geometry: offset on a face plane, mid plane of planes, plane through lines
def plane_from_face_wrap(impl):
    """Plane on face moved `offset` along its normal: the face's plane and an offset plane in one step (a sketch offset from a face)."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _num
        offset = _num(raw.get('offset', 0.0) or 0.0, 'offset')
        made = impl(raw)
        if abs(offset) <= 1e-15:
            return made
        plane = made['plane']
        return {**made, 'plane': {**plane, 'origin': [o + offset * n for o, n in zip(plane['origin'], plane['normal'])]}}
    return run


def mid_plane_wrap(impl):
    """Mid plane between two reference planes (planes), as well as between two faces of a solid (solid and at)."""
    def run(raw):
        from mtstudio.kernel.geometry_construct import _add, _cross, _dot, _mul, _norm, _sub, _unit, _xyz, plane_value, PARALLEL
        planes = [plane for plane in raw.get('planes') or [] if isinstance(plane, dict)]
        if not planes:
            if not isinstance(raw.get('solid'), dict):
                raise ValueError('Mid plane: pick two faces of a solid (solid and at), or give two planes (planes)')
            return impl(raw)
        if len(planes) != 2:
            raise ValueError('Mid plane takes two planes')
        (p1, n1), (p2, n2) = [(list(plane.get('origin') or [0.0, 0.0, 0.0]), _unit(list(plane['normal']))) for plane in planes]
        across = _cross(n1, n2)
        if _norm(across) <= PARALLEL:
            gap = _dot(_sub(p2, p1), n1)
            if abs(gap) <= 1e-12:
                raise ValueError('The two planes are the same plane: give two different planes')
            return plane_value(_add(p1, _mul(gap / 2, n1)), n1)
        normal = _unit(_sub(n1, n2))          # the bisector through the line where they meet
        from OCP.IntAna import IntAna_Int3Pln
        from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
        middle = _mul(0.5, _add(p1, p2))
        meet = IntAna_Int3Pln(gp_Pln(gp_Pnt(*p1), gp_Dir(*n1)), gp_Pln(gp_Pnt(*p2), gp_Dir(*n2)), gp_Pln(gp_Pnt(*middle), gp_Dir(*_unit(across))))
        line_point = _xyz(meet.Value())
        return plane_value(line_point, normal)
    return run


def through_edges_wrap(impl):
    """Plane through two lines (Line modules, sketch lines) as well as through two straight edges of a solid."""
    def run(raw):
        from mtstudio.kernel.geometry_construct import _add, _cross, _dot, _mul, _norm, _sub, _unit, line_of, plane_value, PARALLEL, TOLERANCE
        lines = [line for line in raw.get('lines') or [] if isinstance(line, dict)]
        if not lines:
            if not isinstance(raw.get('solid'), dict):
                raise ValueError('Plane through edges: pick two edges of a solid (solid and at), or give two lines (lines)')
            return impl(raw)
        if len(lines) != 2:
            raise ValueError('Plane through edges takes two lines')
        (a1, b1), (a2, b2) = [tuple(list(p) for p in line_of(line)) for line in lines]
        d1, d2 = _unit(_sub(b1, a1)), _unit(_sub(b2, a2))
        normal = _cross(d1, d2)
        if _norm(normal) <= PARALLEL:
            normal = _cross(d1, _sub(a2, a1))
            if _norm(normal) <= TOLERANCE * 10:
                raise ValueError('The two lines lie on one line: a plane through them is not fixed')
        normal = _unit(normal)
        if abs(_dot(_sub(a2, a1), normal)) > 1e-7:
            raise ValueError(f'The two lines are skew (they pass {abs(_dot(_sub(a2, a1), normal)) * 1000:.3g} mm apart): no plane holds both')
        return plane_value(_mul(0.5, _add(a1, b1)), normal)
    return run


# ---------------------------------------------------------------- Boolean cut / intersect with several tools
def boolean_tools_wrap(impl):
    """Boolean difference or intersection with more tools (tools): each cut from (or kept in common with) the result in turn."""
    def run(raw):
        result = impl(raw)
        for tool in [solid for solid in raw.get('tools') or [] if isinstance(solid, dict)]:
            result = impl({**raw, 'target': result, 'tool': tool})
        return result
    return run


def difference_tools_wrap(impl):
    """Boolean difference with more tools (tools): the target and every tool are one operation (boolean_chain), not a cut per tool. A target that
    is a sheet remembers each hole it was cut with, and that is kept by the step-by-step cuts below."""
    step_by_step = boolean_tools_wrap(impl)
    def run(raw):
        tools = [solid for solid in raw.get('tools') or [] if isinstance(solid, dict)]
        if not tools or raw['target'].get('sheet'):
            return step_by_step(raw)
        from mtstudio.kernel import geometry_kernel as kernel
        spec = {'op': 'boolean', 'kind': 'difference', 'a': kernel.spec_of(raw['target']), 'b': kernel.spec_of(raw['tool'])}
        for tool in tools:
            spec = {'op': 'boolean', 'kind': 'difference', 'a': {**spec, 'partial': True}, 'b': kernel.spec_of(tool)}
        try:
            made = kernel.native_solid(spec)
        except ValueError as error:
            if not (kernel._keeps_bodies(raw.get('bodies')) and 'separate solids' in str(error)):
                raise
            made = kernel.native_solid({**spec, 'bodies': True})
        return kernel._carry(made, raw['target'])
    return run


# ---------------------------------------------------------------- points on curves and faces
def op_point_on_curve(raw):
    """The point at `fraction` of the way along any curve (0 = its start, 1 = its end), measured along its length, and the direction of
    the curve there."""
    from OCP.BRepAdaptor import BRepAdaptor_CompCurve
    from OCP.GCPnts import GCPnts_AbscissaPoint
    from OCP.gp import gp_Pnt, gp_Vec
    from mtstudio.kernel.geometry_construct import curve_wire
    from mtstudio.kernel.geometry_kernel import _num
    fraction = _num(raw.get('fraction', 0.5), 'fraction')
    if fraction < -1e-12 or fraction > 1 + 1e-12:
        raise ValueError('fraction runs from 0 (the start of the curve) to 1 (its end)')
    curve = BRepAdaptor_CompCurve(curve_wire(raw['curve']))
    length = GCPnts_AbscissaPoint.Length_s(curve)
    first = curve.FirstParameter()
    parameter = GCPnts_AbscissaPoint(curve, fraction * length, first).Parameter() if fraction > 0 else first
    point, tangent = gp_Pnt(), gp_Vec()
    curve.D1(parameter, point, tangent)
    size = tangent.Magnitude() or 1.0
    return {'point': {'coordinates': [point.X(), point.Y(), point.Z()]}, 'direction': [tangent.X() / size, tangent.Y() / size, tangent.Z() / size],
            'distance': fraction * length}


def op_point_on_face(raw):
    """A point lying on a face of a solid (the face named by at), placed by u and v from 0 to 1 across the face's own parameters, and the
    face normal there: a point that slides over the face as u and v change."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepLProp import BRepLProp_SLProps
    from OCP.BRepTools import BRepTools
    from OCP.TopAbs import TopAbs_REVERSED
    from mtstudio.kernel.geometry_kernel import _facing_of, _num, _point, _select_faces, build_shape, spec_of
    near = [list(_point(point, 'at')) for point in raw.get('at') or []]
    if len(near) != 1:
        raise ValueError('Name the face with one point on it (at)')
    faces = _select_faces(build_shape(spec_of(raw['solid'])), '', near, _facing_of(raw.get('at')))
    if len(faces) != 1:
        raise ValueError('Pick a point on one face')
    u, v = _num(raw.get('u', 0.5), 'u'), _num(raw.get('v', 0.5), 'v')
    if not (0 <= u <= 1 and 0 <= v <= 1):
        raise ValueError('u and v run from 0 to 1 across the face')
    face = faces[0]
    u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
    surface = BRepAdaptor_Surface(face)
    props = BRepLProp_SLProps(surface, u0 + u * (u1 - u0), v0 + v * (v1 - v0), 1, 1e-7)
    point = props.Value()
    normal = props.Normal() if props.IsNormalDefined() else None
    n = [normal.X(), normal.Y(), normal.Z()] if normal is not None else [0.0, 0.0, 1.0]
    if face.Orientation() == TopAbs_REVERSED:
        n = [-c for c in n]
    return {'point': {'coordinates': [point.X(), point.Y(), point.Z()]}, 'normal': n}


# ---------------------------------------------------------------- web from curves, flipped
def web_wrap(impl):
    """Web whose free edge is given as curves (paths: a sketch path, a polyline) as well as points."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _path_points
        paths = [path for path in raw.get('paths') or [] if isinstance(path, dict)]
        if not paths:
            return impl(raw)
        points = []
        for path in paths:
            for point in _path_points(path):
                if not points or math.dist(points[-1], point) > 1e-9:
                    points.append(list(point))
        return impl({**raw, 'points': [{'coordinates': p} for p in points]})
    return run


# ---------------------------------------------------------------- draft with its own pull direction and a face as the neutral element
def draft_wrap(impl):
    """Draft with a pull direction of its own (pull: [x, y, z]; the neutral plane stays where it is) and a face of the solid as the
    neutral element (neutralAt: a point on a flat face)."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _carry, _direction, _face_normal, _facing_of, _point, _select_faces, build_shape, native_solid, spec_of
        pull = [float(c) for c in raw.get('pull') or []]
        at = [list(_point(point, 'neutralAt')) for point in raw.get('neutralAt') or []]
        if not pull and not at:
            return impl(raw)
        made = impl(raw)
        spec = dict(made['build'])
        neutral_normal = list(spec['pull'])
        if at:
            faces = _select_faces(build_shape(spec_of(raw['solid'])), '', at[:1], (_facing_of(raw.get('neutralAt')) or [None])[:1])
            normal = _face_normal(faces[0]) if len(faces) == 1 else None
            if normal is None:
                raise ValueError('neutralAt must name one flat face of the solid')
            neutral_normal, spec['origin'] = list(normal), at[0]
        if pull:
            if len(pull) != 3:
                raise ValueError('pull is a direction: three numbers [x, y, z]')
            spec['pull'] = list(_direction(pull, 'pull'))
        elif at:
            spec['pull'] = neutral_normal
        return _carry(native_solid({**spec, 'op': 'p11_draft', 'neutralNormal': neutral_normal}), raw['solid'])
    return run


def make_draft(s):
    from OCP.BRepOffsetAPI import BRepOffsetAPI_DraftAngle
    from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
    from mtstudio.kernel.geometry_kernel import _select_faces, _single_solid, build_shape
    base = build_shape(s['solid'])
    pull = gp_Dir(*s['pull'])
    neutral = gp_Pln(gp_Pnt(*s['origin']), gp_Dir(*s['neutralNormal']))
    draft = BRepOffsetAPI_DraftAngle(base)
    for face in _select_faces(base, s['selector'], s.get('near') or (), s.get('facing')):
        draft.Add(face, pull, s['angle'], neutral)
        if not draft.AddDone():
            raise ValueError('Draft cannot be applied to one of the selected faces (it must be flat or a cone, and not lie in the neutral plane)')
    draft.Build()
    if not draft.IsDone():
        raise ValueError('The draft failed: the angle is too large for the faces it moves')
    from mtstudio.kernel import history_naming
    history_naming.record('draft', history_naming.Drafted(draft), [('A', base)], draft.Shape())     # Round 4 PF-036
    return _single_solid(draft.Shape(), 'Draft')


# ---------------------------------------------------------------- bounding solid round several bodies, a margin per side
def bounding_wrap(impl):
    """Bounding solid round more bodies (solids, with solid) and with a margin of its own on each side (margins: six lengths, -x +x -y +y
    -z +z along the box's own axes, added to margin)."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _num, native_solid, spec_of
        others = [solid for solid in raw.get('solids') or [] if isinstance(solid, dict)]
        margins = [_num(m, 'margins', nonnegative=True) for m in raw.get('margins') or []]
        if not others and not margins:
            return impl(raw)
        if margins and len(margins) != 6:
            raise ValueError('margins takes six lengths: -x, +x, -y, +y, -z, +z (the box\'s own axes)')
        values = dict(raw)
        if others:
            spec = spec_of(raw['solid'])
            for solid in others:
                spec = {'op': 'boolean', 'kind': 'union', 'a': spec, 'b': spec_of(solid), 'bodies': True}
            values['solid'] = {**native_solid(spec)}
        made = impl(values)
        if not margins:
            return made
        build = made['solid']['build']
        x, z = build['x'], build['z']
        y = [z[1] * x[2] - z[2] * x[1], z[2] * x[0] - z[0] * x[2], z[0] * x[1] - z[1] * x[0]]
        axes = (x, y, z)
        corner = [build['corner'][i] - sum(margins[2 * k] * axes[k][i] for k in range(3)) for i in range(3)]
        sizes = [build['sizes'][k] + margins[2 * k] + margins[2 * k + 1] for k in range(3)]
        solid = native_solid({**build, 'corner': [round(c, 12) for c in corner], 'sizes': [round(s, 12) for s in sizes]})
        ordered = sorted(sizes, reverse=True)
        solid['properties'] = {**(made['solid'].get('properties') or {}), 'Stock size': ' x '.join(f'{s * 1000:.6g}' for s in ordered) + ' mm'}
        return {**made, 'solid': solid, 'length': ordered[0], 'width': ordered[1], 'thickness': ordered[2]}
    return run


# ---------------------------------------------------------------- tangent plane turned round a round face
def tangent_plane_wrap(impl):
    """Tangent plane at an angle round a round face (cylinder, cone, sphere, torus): the picked point turned that far about the face's axis
    first, so a sketch plane can be set at, say, 90 degrees round a shaft from where it was clicked."""
    def run(raw):
        from mtstudio.kernel.geometry_construct import _revolution_axis, _xyz, picked_faces
        from mtstudio.kernel.geometry_kernel import _num
        angle = _num(raw.get('angle', 0.0) or 0.0, 'angle')
        if abs(angle) <= 1e-15:
            return impl(raw)
        faces, near = picked_faces(raw, 1)
        axis, _, _ = _revolution_axis(faces[0])
        origin, direction = _xyz(axis.Location()), _xyz(axis.Direction())
        turned = [origin[i] + c for i, c in enumerate(_turned([near[0][k] - origin[k] for k in range(3)], direction, angle))]
        return impl({**raw, 'at': [{'coordinates': turned}]})
    return run
