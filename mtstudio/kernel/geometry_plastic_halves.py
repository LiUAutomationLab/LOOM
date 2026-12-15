"""Two plastic halves that fit each other (gap audit 2026-12-13): a lip on one and its groove in the other from one set of sizes (TR-132), and a pair of
screw bosses, one in each half, with the screw (TR-136). The two parts are given as they stand when closed; where they touch is read from them."""
from __future__ import annotations

import math

from mtstudio.kernel.geometry_model_options import _add, _dot, _mul, _sub

MM = 1000.0


def area_of(shape):
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(shape, props)
    return props.Mass()


def volume_of(shape):
    from OCP.GProp import GProp_GProps
    from mtstudio.kernel.occ_compat import volume_properties
    props = GProp_GProps()
    volume_properties(shape, props)
    return props.Mass()


def common(a, b):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    return BRepAlgoAPI_Common(a, b).Shape()


def flat_faces(shape):
    """[(face, a point on it, its outward normal)] of the flat faces."""
    from mtstudio.kernel import geometry_construct as gc
    from mtstudio.kernel.geometry_surface_quality import faces
    rows = []
    for face in faces(shape):
        try:
            rows.append((face, *gc.planar(face)))
        except ValueError:
            continue
    return rows


def contact(a, b, what):
    """(point, normal) of the plane where two parts touch: the pair of flat faces, back to back, that share the most area. The normal points out of `a`."""
    best, theirs = None, flat_faces(b)
    for face, origin, normal in flat_faces(a):
        for other, spot, way in theirs:
            if _dot(normal, way) < -1 + 1e-9 and abs(_dot(_sub(spot, origin), normal)) < 1e-6:
                shared = area_of(common(face, other))
                if shared > 1e-10 and (best is None or shared > best[0]):
                    best = (shared, origin, normal)
    if best is None:
        raise ValueError(f'{what}: the two halves do not touch on a flat face. Put them together as they are when closed')
    return best[1], best[2]


def rim_on(shape, origin, normal):
    """The largest face of a part on that plane, facing that way."""
    found = [face for face, spot, way in flat_faces(shape) if _dot(way, normal) > 1 - 1e-9 and abs(_dot(_sub(spot, origin), normal)) < 1e-6]
    if not found:
        raise ValueError('The face where the halves meet is gone from the part')
    return max(found, key=area_of)


# ---------------------------------------------------------------- lip and groove
def _ring(rim, side, near, far):
    """The strip of the rim from `near` to `far` (metres into the wall), along its inside or its outside edge."""
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _face_wires
    from mtstudio.kernel.geometry_plastic_options import _offset_face
    outer, holes = _face_wires(rim)
    if side == 'outside':
        return _boolean_shape('difference', _offset_face(outer, -near, 'lip'), _offset_face(outer, -far, 'lip'))
    if not holes:
        raise ValueError('Lip and groove: the half with the lip has no opening, so it has no inside edge. Choose side outside, or swap the two halves')
    ring = None
    for hole in holes:
        piece = _boolean_shape('difference', _offset_face(hole, far, 'lip'), _offset_face(hole, near, 'lip'))
        ring = piece if ring is None else _boolean_shape('union', ring, piece)
    return ring


def make_lip_groove(s):
    """Build op lip_groove: the half with the lip, or the half with the groove."""
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.gp import gp_Vec
    from mtstudio.kernel.geometry_arrange import _translation
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _single_solid, build_shape
    from mtstudio.kernel.kernel_options import moved_shape
    owner, normal, wide, high, room = build_shape(s['rim']), s['normal'], s['wall'], s['height'], s['clearance']
    rim = rim_on(owner, s['origin'], normal)
    within = _ring(rim, s['side'], 0.0, wide + room)      # what the lip and its room take of the wall must be wall
    if area_of(common(within, rim)) < area_of(within) * (1 - 1e-6) or area_of(within) > area_of(rim) * (1 - 1e-6):
        raise ValueError(f'Lip and groove: the wall where the halves meet is too thin for a lip of {wide * MM:g} mm with {room * MM:g} mm of room. Make the lip thinner')
    if s['part'] == 'lip':
        tool = BRepPrimAPI_MakePrism(_ring(rim, s['side'], 0.0, wide), gp_Vec(*_mul(1.01 * high, normal))).Shape()      # 1% of it inside the wall: no faces on each other
        return _single_solid(_boolean_shape('union', owner, moved_shape(tool, _translation(_mul(-0.01 * high, normal)))), 'Lip')
    deep = high + s['gap']
    tool = BRepPrimAPI_MakePrism(_ring(rim, s['side'], -room, wide + room), gp_Vec(*_mul(1.01 * deep, normal))).Shape()
    return _single_solid(_boolean_shape('difference', build_shape(s['solid']), moved_shape(tool, _translation(_mul(-0.01 * deep, normal)))), 'Groove')


def op_lip_groove_pair(raw):
    from mtstudio.kernel.geometry_kernel import _carry, _num, native_solid, shape_of, spec_of
    side = str(raw.get('side') or 'inside').strip().lower()
    if side not in ('inside', 'outside'):
        raise ValueError('side must be inside or outside')
    wall, height = _num(raw['wall'], 'wall', positive=True), _num(raw['height'], 'height', positive=True)
    room, gap = _num(raw['clearance'], 'clearance', nonnegative=True), _num(raw['gap'], 'gap', nonnegative=True)
    under, over = raw['lipPart'], raw['groovePart']
    origin, normal = contact(shape_of(under), shape_of(over), 'Lip and groove')
    spec = {'op': 'lip_groove', 'rim': spec_of(under), 'origin': origin, 'normal': normal, 'wall': wall, 'height': height, 'clearance': room, 'gap': gap, 'side': side}
    lip = _carry(native_solid({**spec, 'part': 'lip'}), under)
    groove = _carry(native_solid({**spec, 'part': 'groove', 'solid': spec_of(over)}), over)
    if volume_of(common(shape_of(lip), shape_of(groove))) > 1e-13:
        raise ValueError('Lip and groove: the lip runs into the other half outside its groove. Look for something in that half that stands in the way of the lip')
    return {'lip': lip, 'groove': groove}


# ---------------------------------------------------------------- a screw boss in each half
def _along(shape, origin, way):
    """Where a line goes in and out of a part: the distances along `way`, in order."""
    from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
    from OCP.gp import gp_Dir, gp_Lin, gp_Pnt
    walk = IntCurvesFace_ShapeIntersector()
    walk.Load(shape, 1e-7)
    walk.Perform(gp_Lin(gp_Pnt(*origin), gp_Dir(*way)), -1e-6, 1e3)
    found = sorted(walk.WParameter(k + 1) for k in range(walk.NbPnt())) if walk.IsDone() else []
    return [t for k, t in enumerate(found) if not k or t - found[k - 1] > 1e-7]


def make_wall_post(s):
    """Build op wall_post: a post from its foot to the wall of a half, ended by the wall itself, flat, sloped or curved."""
    from mtstudio.kernel.geometry_bodies import solids_of
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _single_solid, build_shape
    column = build_shape({'op': 'cylinder', 'start': s['foot'], 'end': s['end'], 'radius': s['radius']})
    open_side = [piece for piece in solids_of(_boolean_shape('difference', column, build_shape(s['solid']))) if volume_of(common(piece, build_shape(
        {'op': 'cylinder', 'start': s['foot'], 'end': _add(s['foot'], _mul(1e-4, s['way'])), 'radius': s['radius'] / 2}))) > 0]
    if len(open_side) != 1:
        raise ValueError('Boss pair: the post does not end on the wall in one piece. Move the point')
    return _single_solid(open_side[0], 'Boss pair')


def _wall_over(shape, foot, way, radius, what):
    """(the depth a post of that radius must reach to stand in the wall all round, the nearest outer side of the wall, the middle of the wall where it is nearest)."""
    from mtstudio.kernel.sketch import plane_basis
    u, v, _ = plane_basis(list(way))
    reach, outer, middle = 0.0, math.inf, math.inf
    for k in range(13):
        turn = math.pi * k / 6
        start = foot if k == 12 else _add(foot, _add(_mul(radius * math.cos(turn), u), _mul(radius * math.sin(turn), v)))
        hits = _along(shape, start, way)
        if len(hits) < 2:
            raise ValueError(f'Boss pair: the post in the {what} half does not meet a wall all round. Move the point further in')
        if hits[0] < 1e-6:
            raise ValueError(f'Boss pair: the place is on the edge of the {what} half, not in the open space inside. Move the point further in, or make the bosses thinner')
        reach, outer, middle = max(reach, hits[0]), min(outer, hits[1]), min(middle, (hits[0] + hits[1]) / 2)
    return reach, outer, middle


def op_boss_pair(raw):
    from mtstudio.kernel import geometry_hardware as hw
    from mtstudio.kernel.geometry_kernel import KERNEL, _carry, _num, _point, native_solid, shape_of, spec_of
    from mtstudio.kernel.geometry_specs import optional_pack
    sizes = {name: row for name, row in optional_pack('hole_sizes.json').items() if isinstance(row, dict) and row.get('system') == 'metric'}
    size = str(raw.get('size') or 'M3').strip()
    if size not in sizes or size not in hw.HOLES:
        raise ValueError(f"size must be one of: {', '.join(name for name in sizes if name in hw.HOLES)}")
    row = sizes[size]
    wall, seat = _num(raw['wall'], 'wall', positive=True), _num(raw['seat'], 'seat', positive=True)
    hold = _num(raw.get('engagement') or 0.0, 'engagement', nonnegative=True) or 2 * row['nominal'] / MM
    bore = _num(raw.get('threadHole') or 0.0, 'threadHole', nonnegative=True) or row['tap drill'] / MM
    if bore >= row['clearance normal'] / MM:
        raise ValueError(f"Boss pair: the hole for the thread ({bore * MM:g} mm) is as wide as the hole the {size} screw goes through ({row['clearance normal']:g} mm), so the screw holds nothing")
    under, over = raw['threadPart'], raw['headPart']
    origin, up = contact(shape_of(under), shape_of(over), 'Boss pair')
    at = list(_point(raw['at'], 'at'))
    foot = _add(at, _mul(-_dot(_sub(at, origin), up), up))      # on the plane where the halves meet
    down = _mul(-1, up)
    head_radius = row['counterbore diameter'] / 2 / MM
    thick, slim = head_radius + wall, bore / 2 + wall
    low, _, floor = _wall_over(shape_of(under), foot, down, slim, 'thread')
    high, skin, _ = _wall_over(shape_of(over), foot, up, thick, 'head')
    head = row['counterbore depth'] / MM
    if skin < seat + head:
        raise ValueError(f'Boss pair: the head half is {skin * MM:.1f} mm deep here, and the screw head with {seat * MM:g} mm under it takes {(seat + head) * MM:.1f} mm. Use less under the head (seat)')
    length = hw.standard_length((seat + hold) * MM, size) / MM
    deep = length - seat + 1.0 / MM      # 1 mm under the end of the screw
    if deep > floor + 1e-9:      # keep half the wall under the hole
        raise ValueError(f'Boss pair: a {size} x {length * MM:g} screw needs a hole {deep * MM:.1f} mm deep, and the thread half has {low * MM:.1f} mm to its wall here. '
                         'Use less thread (engagement) or a thinner screw')

    def post(start, end, radius):
        return native_solid({'op': 'cylinder', 'start': _add(foot, _mul(start, up)), 'end': _add(foot, _mul(end, up)), 'radius': radius})

    def joined(kind, a, b):
        made = KERNEL[kind][3]({'target': a, 'tool': b})
        return made.get('solid', made)

    def to_wall(half, reach, way, radius):      # ended by the wall, so it stands in a sloped or curved wall too
        return native_solid({'op': 'wall_post', 'solid': spec_of(half), 'foot': foot, 'way': list(way), 'end': _add(foot, _mul(reach + 1e-4, way)), 'radius': radius})
    thread = joined('booleanDifference', joined('booleanUnion', under, to_wall(under, low, down, slim)), post(-deep, seat, bore / 2))
    cap = joined('booleanUnion', over, to_wall(over, high, up, thick))
    cap = joined('booleanDifference', cap, post(-seat, seat + 1e-6, row['clearance normal'] / 2 / MM))
    cap = joined('booleanDifference', cap, post(seat, skin + 0.1, head_radius))
    start, end = _add(foot, _mul(seat, up)), _add(foot, _mul(seat - 0.01, up))
    screw = hw.fastener_part({'part': 'screw', 'size': size, 'length': length, 'axis': {'startPoint': {'coordinates': start}, 'endPoint': {'coordinates': end}},
                              'material': str(raw.get('material') or 'Steel')})
    return {'thread': _carry(thread, under), 'head': _carry(cap, over), 'screw': screw}
