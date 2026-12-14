"""P14 plastic and wall features: the face frame that lets Boss and Snap hook stand on any face, plastic-rule defaults, a lip or groove
following the rim face of a shelled body, a rest with round corners or along one wall, a rib extended to the walls and a web grown
along the sketch normal."""
import math

from mtstudio.kernel.geometry_model_options import (TOLERANCE, _add, _cross, _dot, _first, _flag, _mul, _norm, _pts, _sub, _turned, _unit)


# ---------------------------------------------------------------- face frame
def _frame_trsf(origin, normal, spin, local):
    """The rigid move taking the local frame (origin `local`, axes X, Y, Z) onto the face frame (origin, normal as Z, the plane's u turned
    by spin about it as X)."""
    from OCP.gp import gp_Ax3, gp_Dir, gp_Pnt, gp_Trsf
    from mtstudio.kernel.sketch import plane_basis
    u, _, n = plane_basis(list(normal))
    u = _turned(list(u), list(n), spin)
    trsf = gp_Trsf()
    trsf.SetDisplacement(gp_Ax3(gp_Pnt(*local), gp_Dir(0, 0, 1), gp_Dir(1, 0, 0)), gp_Ax3(gp_Pnt(*origin), gp_Dir(*n), gp_Dir(*u)))
    return trsf


def op_face_frame(raw):
    """Face frame: with a pick on a face of `part` (at), the solid moved so the local frame at (x, y, z) with +Z up lands on the face at the
    pick with +Z along the face's outward normal (spin turns it about the normal); inverse moves the other way. A feature built at (x, y, z)
    on a +Z face is built on the part brought into that frame and carried back: it then stands on any face. Without a pick the solid is
    given back unchanged."""
    from mtstudio.kernel import geometry_construct as gc
    from mtstudio.kernel.geometry_arrange import _frame_move
    from mtstudio.kernel.geometry_kernel import _num
    near = _pts(raw, 'at')
    if not near:
        return raw['solid']
    part = raw.get('part') if isinstance(raw.get('part'), dict) else raw['solid']
    shape = gc.shape_of_input(part, 'part')
    point, normal = gc.surface_point(gc.picked_face(shape, near[0]), near[0])
    local = [_num(raw.get(k, 0.0) or 0.0, k) for k in ('x', 'y', 'z')]
    trsf = _frame_trsf(point, normal, _num(raw.get('spin', 0.0) or 0.0, 'spin'), local)
    if _flag(raw.get('inverse')):
        trsf = trsf.Inverted()
    return _frame_move(raw['solid'], trsf)


# ---------------------------------------------------------------- plastic rule defaults
def op_plastic_defaults(raw):
    """The plastic rule's numbers for a feature: with use on, the draft is at least the rule's least draft and ribs (and other thin
    features) are the rule's rib ratio times the wall (wall 0: the middle of the rule's wall range); with use off the values given pass
    through. The rule is the part's (Assign plastic rule), or `default`."""
    from mtstudio.kernel.geometry_kernel import _num
    from mtstudio.kernel.geometry_specs import optional_pack
    draft = _num(raw.get('draft', 0.0) or 0.0, 'draft')
    rib = _num(raw.get('ribThickness', 0.001) or 0.001, 'ribThickness')
    lengths = ('nominalRadius', 'clearance', 'knifeEdge', 'revealHeight')
    if not _flag(raw.get('use')):
        return {**dict.fromkeys(lengths, 0.0), 'solid': raw['solid'], 'draft': draft, 'ribThickness': rib, 'wall': _num(raw.get('wall', 0.0) or 0.0, 'wall')}
    pack = optional_pack('plastic_rules.json')
    name = ((raw.get('solid') or {}).get('properties') or {}).get('Plastic rule') or 'default'
    rule = pack.get(name) or pack.get('default') or {}
    wall = _num(raw.get('wall', 0.0) or 0.0, 'wall') or (float(rule.get('wall_min', 1.0)) + float(rule.get('wall_max', 4.0))) / 2000
    return {**{key: float(rule.get(key, 0)) / 1000 for key in lengths},
            'solid': raw['solid'], 'draft': max(draft, math.radians(float(rule.get('draft_min', 1.0)))),
            'ribThickness': float(rule.get('rib_ratio', 0.6)) * wall, 'wall': wall}


# ---------------------------------------------------------------- lip and groove on the rim face of a shelled body
LIP_KINDS = ('lip', 'groove')


def op_lip_on_rim(raw):
    """Lip or groove following the rim face of a shelled body (any outline, not only a rectangle): at is a point on the flat rim face. A
    lip stands `height` up from the rim, `width` wide, along its inside edge (side inside) or its outside edge (side outside); a groove is
    cut `height` down into the rim in the same place, `clearance` wider on the wall side so the mating lip goes in."""
    from mtstudio.kernel import geometry_construct as gc
    from mtstudio.kernel.geometry_kernel import _carry, _num, native_solid, spec_of
    kind = str(raw.get('kind') or 'lip').strip().lower()
    if kind not in LIP_KINDS:
        raise ValueError(f"kind must be one of: {', '.join(LIP_KINDS)}")
    side = str(raw.get('side') or 'inside').strip().lower()
    if side not in ('inside', 'outside'):
        raise ValueError('side must be inside or outside')
    near = _pts(raw, 'at')
    if len(near) != 1:
        raise ValueError('Pick a point on the rim face (at)')
    width = _num(raw['width'], 'width', positive=True)
    height = _num(raw['height'], 'height', positive=True)
    clearance = _num(raw.get('clearance', 0.0) or 0.0, 'clearance', nonnegative=True)
    gc.planar(gc.picked_face(gc.shape_of_input(raw.get('solid')), near[0]))      # a flat face, or an error now
    spec = {'op': 'p14_lip_on_rim', 'solid': spec_of(raw['solid']), 'near': near[0], 'kind': kind, 'side': side, 'width': width + (clearance if kind == 'groove' else 0.0),
            'height': height}
    return _carry(native_solid(spec), raw['solid'])


def _offset_face(wire, distance, what):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset
    from mtstudio.kernel.offset_safe import SafeOffset
    from OCP.GeomAbs import GeomAbs_Intersection
    from OCP.TopAbs import TopAbs_WIRE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_wire
    face = BRepBuilderAPI_MakeFace(wire, True).Face()
    if abs(distance) <= TOLERANCE:
        return face
    offset = SafeOffset(face, GeomAbs_Intersection)
    offset.Perform(distance)
    explorer = TopExp_Explorer(offset.Shape(), TopAbs_WIRE) if offset.IsDone() and not offset.Shape().IsNull() else None
    if explorer is None or not explorer.More():
        raise ValueError(f'The {what} is wider than the rim allows')
    return BRepBuilderAPI_MakeFace(occ_wire(explorer.Current()), True).Face()


def make_lip_on_rim(s):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.gp import gp_Vec
    from mtstudio.kernel import geometry_construct as gc
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _face_wires, _single_solid, build_shape
    from mtstudio.kernel.geometry_arrange import _translation
    from mtstudio.kernel.kernel_options import moved_shape
    base = build_shape(s['solid'])
    face = gc.picked_face(base, s['near'])
    _, normal = gc.planar(face)
    outer, holes = _face_wires(face)
    width = s['width']
    if s['side'] == 'inside':
        if not holes:
            raise ValueError('The rim face has no inside edge (no opening): pick the rim of a shelled body, or use side outside')
        ring = None
        for hole in holes:
            piece = _boolean_shape('difference', _offset_face(hole, width, 'lip'), _offset_face(hole, 0.0, 'lip'))
            ring = piece if ring is None else _boolean_shape('union', ring, piece)
    else:
        ring = _boolean_shape('difference', _offset_face(outer, 0.0, 'lip'), _offset_face(outer, -width, 'lip'))
    h = s['height']
    if s['kind'] == 'lip':
        tool = BRepPrimAPI_MakePrism(ring, gp_Vec(*_mul(1.01 * h, normal))).Shape()
        tool = moved_shape(tool, _translation(_mul(-0.01 * h, normal)))
        return _single_solid(_boolean_shape('union', base, tool), 'Lip')
    return _single_solid(_boolean_shape('difference', base, _grown(ring, normal, h)), 'Groove')


def _grown(ring, normal, h):
    """The groove tool: from 1% of the depth above the rim down `h` into it."""
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.gp import gp_Vec
    from mtstudio.kernel.geometry_arrange import _translation
    from mtstudio.kernel.kernel_options import moved_shape
    tool = BRepPrimAPI_MakePrism(ring, gp_Vec(*_mul(-1.01 * h, normal))).Shape()
    return moved_shape(tool, _translation(_mul(0.01 * h, normal)))


# ---------------------------------------------------------------- rest: round inner corners, along one wall only
def rest_more_wrap(impl):
    """Rest with radius (the inner corners of the ledge rounded) and along (the ledge only on the cavity walls nearest these points, not
    all round)."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _carry, _num, native_solid
        radius = _num(raw.get('radius', 0.0) or 0.0, 'radius', nonnegative=True)
        along = _pts(raw, 'along')
        if radius <= TOLERANCE and not along:
            return impl(raw)
        from mtstudio.kernel.geometry_kernel import _unit as unit, spec_of
        spec = {'op': 'p14_rest', 'solid': spec_of(raw['solid']), 'origin': [float(c) for c in raw['plane']['origin']],
                'normal': unit(raw['plane']['normal'], 'Rest'), 'width': _num(raw['width'], 'width', positive=True),
                'depth': _num(raw['depth'], 'depth', positive=True), 'radius': radius, 'along': along}
        near = _pts(raw, 'at')
        if near:
            spec['near'] = near
        return _carry(native_solid(spec), raw['solid'])
    return run


def make_rest(s):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
    from OCP.BRepClass import BRepClass_FaceClassifier
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset
    from mtstudio.kernel.offset_safe import SafeOffset
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.GeomAbs import GeomAbs_Arc, GeomAbs_Intersection
    from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
    from OCP.TopAbs import TopAbs_FACE, TopAbs_IN, TopAbs_WIRE
    from OCP.TopExp import TopExp_Explorer
    from OCP.gp import gp_Pnt, gp_Vec
    from mtstudio.kernel import geometry_construct as gc
    from mtstudio.kernel.geometry_bodies import _limits
    from mtstudio.kernel.geometry_face_edit import _big_plane_face
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _face_wires, _single_solid, _unique_edges, build_shape
    from mtstudio.kernel.kernel_options import tuned_boolean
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

    def dropped(point):
        return _sub(point, _mul(_dot(_sub(point, s['origin']), s['normal']), s['normal']))
    if s.get('near'):
        chosen = []
        for point in s['near']:
            chosen += [face for face in faces if BRepClass_FaceClassifier(face, gp_Pnt(*dropped(point)), 1e-7).State() == TopAbs_IN and face not in chosen]
        if not chosen:
            raise ValueError('No cavity outline holds the at point at the height of the plane')
        faces = chosen
    width, radius, depth = s['width'], s.get('radius') or 0.0, s['depth']
    shape = base
    for face in faces:
        if s.get('along'):
            rings = []
            for point in s['along']:
                spot = dropped(point)
                edge = min(_unique_edges(face), key=lambda e: _gap(e, spot))
                a, b = gc.straight(edge)
                along = _unit(_sub(b, a), 'wall')
                inward = _cross(s['normal'], along)
                middle = _mul(0.5, _add(a, b))
                if BRepClass_FaceClassifier(face, gp_Pnt(*_add(middle, _mul(1e-5, inward))), 1e-7).State() != TopAbs_IN:
                    inward = _mul(-1, inward)
                polygon = BRepBuilderAPI_MakePolygon()
                for corner in (a, b, _add(b, _mul(width, inward)), _add(a, _mul(width, inward))):
                    polygon.Add(gp_Pnt(*corner))
                polygon.Close()
                strip = BRepBuilderAPI_MakeFace(polygon.Wire(), True).Face()
                rings.append(tuned_boolean(BRepAlgoAPI_Common, strip, face).Shape())     # kept inside the cavity
        else:
            offset = SafeOffset(face, GeomAbs_Intersection if radius > TOLERANCE else GeomAbs_Arc)
            offset.Perform(-(width + radius))
            wires = TopExp_Explorer(offset.Shape(), TopAbs_WIRE)
            if offset.Shape().IsNull() or not wires.More():
                raise ValueError('The rest is wider than the cavity allows')
            inner = BRepBuilderAPI_MakeFace(occ_wire(wires.Current()), True).Face()
            if radius > TOLERANCE:      # grown back out by the radius with arcs: the inner corners are rounded
                back = SafeOffset(inner, GeomAbs_Arc)
                back.Perform(radius)
                wires = TopExp_Explorer(back.Shape(), TopAbs_WIRE)
                if back.Shape().IsNull() or not wires.More():
                    raise ValueError('The corner radius is too big for this rest')
                inner = BRepBuilderAPI_MakeFace(occ_wire(wires.Current()), True).Face()
            rings = [_boolean_shape('difference', face, inner)]
        for ring in rings:
            ledge = BRepPrimAPI_MakePrism(ring, gp_Vec(*[-c * depth for c in s['normal']])).Shape()
            shape = _boolean_shape('union', shape, ledge)
    merge = ShapeUpgrade_UnifySameDomain(shape, True, True, True)
    merge.Build()
    return _single_solid(merge.Shape(), 'Rest')


def _gap(edge, point):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.gp import gp_Pnt
    measure = BRepExtrema_DistShapeShape(BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex(), edge)
    return measure.Value() if measure.IsDone() else math.inf


# ---------------------------------------------------------------- grown out to the walls
def grown_to_walls(tool, walls, seed, what):
    """`tool` (a long solid running through the walls) cut back to the walls: of the pieces left outside the material, the ones holding
    the seed point are kept and joined to the walls."""
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.TopAbs import TopAbs_IN, TopAbs_ON
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_bodies import solids_of
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _single_solid
    pieces = solids_of(_boolean_shape('difference', tool, walls))
    kept = [piece for piece in pieces if BRepClass3d_SolidClassifier(piece, gp_Pnt(*seed), 1e-7).State() in (TopAbs_IN, TopAbs_ON)]
    if not kept:
        raise ValueError(f'The {what} does not reach the walls: put it between them')
    shape = walls
    for piece in kept:
        shape = _boolean_shape('union', shape, piece)
    return _single_solid(shape, what.capitalize())


def _centre(shape):
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    props = GProp_GProps()
    from mtstudio.kernel.occ_compat import volume_properties
    volume_properties(shape, props)
    c = props.CentreOfMass()
    return [c.X(), c.Y(), c.Z()]


def rib_extend_wrap(impl):
    """Rib with extend: the path runs on past both ends (along its end directions) and the rib is cut back to the walls of the targets and
    joined to them, so a rib drawn short of the walls reaches them (operation join with the targets is implied)."""
    def run(raw):
        from mtstudio.kernel.geometry_curves_solids import native_polyline
        from mtstudio.kernel.geometry_kernel import _carry, _path_points, native_solid, shape_of, spec_of
        if not _flag(raw.get('extend')):
            return impl(raw)
        targets = [solid for solid in raw.get('targets') or [] if isinstance(solid, dict)]
        if not targets:
            raise ValueError('extend grows the rib out to the walls of the targets: pick the part (targets)')
        from mtstudio.kernel import geometry_construct as gc
        reach = gc._diagonal(shape_of(targets[0])) + 0.01
        points = [list(p) for p in _path_points(raw['path'])]
        first, last = _unit(_sub(points[0], points[1]), 'rib path'), _unit(_sub(points[-1], points[-2]), 'rib path')
        longer = [_add(points[0], _mul(reach, first)), *points[1:-1], _add(points[-1], _mul(reach, last))]
        short = impl({**raw, 'extend': False, 'operation': 'new', 'targets': []})
        long = impl({**raw, 'path': native_polyline([{'coordinates': p} for p in longer]), 'extend': False, 'operation': 'new', 'targets': []})
        spec = {'op': 'p14_grown', 'tool': spec_of(long), 'walls': spec_of(targets[0]), 'seed': _centre(shape_of(short)), 'what': 'rib'}
        return _carry(native_solid(spec), targets[0])
    return run


def make_grown(s):
    from mtstudio.kernel.geometry_kernel import build_shape
    return grown_to_walls(build_shape(s['tool']), build_shape(s['walls']), s['seed'], s['what'])


WEB_DIRECTIONS = ('in plane', 'normal')


def web_more_wrap(impl):
    """Web with direction normal (the free edge thickened in its plane and grown along the plane normal until it meets the solid, the way
    a rib stands on a sketch) and flip (the other way along the normal; in the plane, the web filled toward the other side)."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import _carry, _num, _point, native_solid, shape_of, spec_of
        direction = str(raw.get('direction') or 'in plane').strip().lower()
        if direction not in WEB_DIRECTIONS:
            raise ValueError(f"direction must be one of: {', '.join(WEB_DIRECTIONS)}")
        flip = _flag(raw.get('flip'))
        if direction == 'in plane':
            if not flip:
                return impl(raw)
            plane = raw['plane']
            return impl({**raw, 'plane': {**plane, 'normal': [-c for c in plane['normal']]}})
        points = [list(_point(p, 'points')) for p in raw.get('points') or []]
        paths = [path for path in raw.get('paths') or [] if isinstance(path, dict)]
        if paths:
            from mtstudio.kernel.geometry_kernel import _path_points
            points = [list(p) for path in paths for p in _path_points(path)]
        if len(points) < 2:
            raise ValueError('A web needs a line of at least two points (its free edge)')
        normal = _unit(list(raw['plane']['normal']), 'Web')
        if flip:
            normal = _mul(-1, normal)
        thickness = _num(raw['thickness'], 'thickness', positive=True)
        from mtstudio.kernel import geometry_construct as gc
        reach = gc._diagonal(shape_of(raw['solid'])) + 0.01
        from mtstudio.kernel.geometry_curves_solids import native_polyline
        from mtstudio.kernel.geometry_kernel import KERNEL
        strip = KERNEL['ribWall'][3]({'path': native_polyline([{'coordinates': p} for p in points]), 'plane': {'origin': points[0], 'normal': normal},
                                      'thickness': thickness, 'depth': reach})
        middle = _mul(0.5, _add(points[0], points[1]))
        seed = _add(middle, _mul(min(1e-4, thickness / 4), normal))
        spec = {'op': 'p14_grown', 'tool': spec_of(strip), 'walls': spec_of(raw['solid']), 'seed': seed, 'what': 'web'}
        return _carry(native_solid(spec), raw['solid'])
    return run
