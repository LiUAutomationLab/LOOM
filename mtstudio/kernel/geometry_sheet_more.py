"""More sheet-metal features, as SolidWorks and CATIA have them.

Pressed forms in the base plane (like dimple, bead and louver: the sheet is pressed toward the side the base flange's normal points to, the
form keeps the sheet's own wall, and what puts the sheet back for the flat pattern is recorded): cross-break, bridge, flanged hole, stiffening
rib, stamp (a punch solid of your own) and forming tool (a ready-made punch: round, square or slot).
Normal cut: a profile cut all the way through the sheet, bends and flanges included.
New sheets: rolled wall (a cylinder of sheet), conical bend, hopper (a rectangle to a rectangle) and lofted bend (one closed polygon to another).
These four have curved or slanted bends, which the flat pattern does not unfold yet (unfold says so).

The wall of a pressed form is one sheet thickness measured straight up (the hollow under a form is the form moved down by the thickness), so
a slope's wall is a little thinner square to its face: the same simplification the dimple makes.
"""
from __future__ import annotations

import math

from mtstudio.kernel.geometry_extrusion import TOLERANCE
from mtstudio.kernel.geometry_sheet import _add, _box, _dot, _mul, _sub, _unit
from mtstudio.kernel.geometry_sheet_features import MARGIN, _cross, _on_base, _plane_axes
from mtstudio.kernel.geometry_sheet_forms import _apply, _base


def _lift(spec, vector):
    return {'op': 'transform', 'kind': 'translate', 'vector': list(vector), 'base': spec}


def _rect(centre, u, v, length, width):
    return [_add(centre, _mul(a * length / 2, u), _mul(b * width / 2, v)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def _tent(centre, u, v, n, base, top, height):
    """A solid standing on a rectangle `base` (length, width) centred on `centre`, with a smaller rectangle `top` at `height`."""
    return {'op': 'loft_outlines', 'loops': [_rect(centre, u, v, *base), _rect(_add(centre, _mul(height, n)), u, v, *top)]}


def _slab(centre, u, v, n, length, width, t):
    return _box(_sub(centre, _add(_mul(length / 2, u), _mul(width / 2, v))), _mul(width, v), _mul(length, u), _mul(t, n))


def _positive(_num, raw, key):
    return _num(raw[key], key, positive=True)


def _turned(raw, sheet, _num):
    u, v, _ = _plane_axes(sheet, _num(raw.get('rotation', 0.0), 'rotation'))
    return u, v


# ---------------------------------------------------------------- pressed forms
def cross_break(raw):
    """A cross-break: a rectangle of a flat panel pushed up to a very flat pyramid, so its diagonals are creases that stiffen it."""
    from mtstudio.kernel.geometry_kernel import _point
    solid, sheet, _num = _base(raw, 'A cross break')
    t, n = sheet['thickness'], sheet['normal']
    length, width, height = (_positive(_num, raw, key) for key in ('length', 'width', 'height'))
    if height > min(length, width) / 4:
        raise ValueError('A cross break is a shallow pyramid: its height is at most a quarter of its shorter side')
    centre = _on_base(sheet, list(_point(raw['at'], 'at')), 'A cross break')
    u, v = _turned(raw, sheet, _num)
    top = _add(centre, _mul(t, n))
    outer = _tent(top, u, v, n, (length, width), (length * 0.02, width * 0.02), height)
    return _apply(solid, sheet, [outer], [_lift(outer, _mul(-t, n))], [_slab(centre, u, v, n, length, width, t)])


def bridge(raw):
    """A bridge: a strip of the panel `length` long and `width` wide, slit along both long sides and raised `height` in the middle, its two ends
    sloping (each `run` long) back down to the sheet. The blank has the two slits."""
    from mtstudio.kernel.geometry_kernel import _point
    solid, sheet, _num = _base(raw, 'A bridge')
    t, n = sheet['thickness'], sheet['normal']
    length, width, height = (_positive(_num, raw, key) for key in ('length', 'width', 'height'))
    run = _num(raw.get('run', 0.0), 'run', nonnegative=True) or height
    gap = _num(raw.get('slit', 0.0), 'slit', nonnegative=True) or max(0.3 * t, 0.0003)
    if length <= 2 * run + TOLERANCE:
        raise ValueError(f'The bridge is too short for its slopes: it needs more than {2 * run * 1000:g} mm (twice the run)')
    centre = _on_base(sheet, list(_point(raw['at'], 'at')), 'A bridge')
    u, v = _turned(raw, sheet, _num)
    top = _add(centre, _mul(t, n))
    outer = _tent(top, u, v, n, (length, width), (length - 2 * run, width), height)
    wide = _tent(top, u, v, n, (length, width + 2 * MARGIN * t), (length - 2 * run, width + 2 * MARGIN * t), height)    # a hair wider, so the cut leaves no coplanar sides
    low = _sub(centre, _mul(MARGIN * t, n))
    slits = [_box(_sub(_add(low, _mul(side * (width / 2 + gap / 2), v)), _add(_mul(length / 2, u), _mul(gap / 2, v))), _mul(gap, v), _mul(length, u), _mul(t * (1 + 2 * MARGIN), n))
             for side in (-1.0, 1.0)]
    return _apply(solid, sheet, [outer], [_lift(wide, _mul(-t, n)), *slits], [_slab(centre, u, v, n, length, width, t)])


def lance(raw):
    """A lance: a tab of the panel `length` long and `width` wide, slit along both long sides and across its free end, and raised `height` at that end: it
    stays attached at the other end and slopes up to the free end over `run` (the length less the run is flat at the top). The blank has the three slits."""
    from mtstudio.kernel.geometry_kernel import _point
    solid, sheet, _num = _base(raw, 'A lance')
    t, n = sheet['thickness'], sheet['normal']
    length, width, height = (_positive(_num, raw, key) for key in ('length', 'width', 'height'))
    run = _num(raw.get('run', 0.0), 'run', nonnegative=True) or height
    gap = _num(raw.get('slit', 0.0), 'slit', nonnegative=True) or max(0.3 * t, 0.0003)
    if length <= run + TOLERANCE:
        raise ValueError(f'The lance is too short for its slope: it needs more than {run * 1000:g} mm (the run)')
    centre = _on_base(sheet, list(_point(raw['at'], 'at')), 'A lance')
    u, v = _turned(raw, sheet, _num)
    top = _add(centre, _mul(t, n))
    flat = length - run
    shifted = _add(top, _mul(run / 2, u))      # the top is the length less the run, kept to the free end (+u) so that end rises straight
    raised = lambda extra: {'op': 'loft_outlines', 'loops': [_rect(top, u, v, length, width + extra), _rect(_add(shifted, _mul(height, n)), u, v, flat, width + extra)]}
    low = _sub(centre, _mul(MARGIN * t, n))
    rise = _mul(t * (1 + 2 * MARGIN), n)
    slits = [_box(_sub(_add(low, _mul(side * (width / 2 + gap / 2), v)), _add(_mul(length / 2, u), _mul(gap / 2, v))), _mul(gap, v), _mul(length, u), rise) for side in (-1.0, 1.0)]
    slits.append(_box(_sub(_add(low, _mul(length / 2 + gap / 2, u)), _add(_mul(gap / 2, u), _mul((width + 2 * gap) / 2, v))), _mul(width + 2 * gap, v), _mul(gap, u), rise))
    return _apply(solid, sheet, [raised(0.0)], [_lift(raised(2 * MARGIN * t), _mul(-t, n)), *slits], [_slab(centre, u, v, n, length, width, t)])


NAMED_DIES = {      # name: (feature, its sizes in mm): the standard dies, sized by `scale`
    'louvre': ('bridge', {'length': 24, 'width': 8, 'height': 3, 'run': 3}),
    'lance': ('lance', {'length': 18, 'width': 7, 'height': 3, 'run': 6}),
    'dimple': ('forming', {'shape': 'dome', 'size': 8, 'height': 2}),
    'bead': ('forming', {'shape': 'bead', 'size': 5, 'width': 30, 'height': 2}),
    'round emboss': ('forming', {'shape': 'round', 'size': 10, 'height': 2}),
    'square emboss': ('forming', {'shape': 'square', 'size': 10, 'height': 2}),
    'slot emboss': ('forming', {'shape': 'slot', 'size': 24, 'width': 8, 'height': 2}),
}


def named_die(raw):
    """A standard die by name (louvre, lance, dimple, bead, round emboss, square emboss, slot emboss), at a point, its sizes times `scale` (1 = the standard die)."""
    from mtstudio.kernel.geometry_kernel import _num
    name = str(raw.get('die') or 'louvre').strip().lower()
    if name not in NAMED_DIES:
        raise ValueError(f"die must be one of: {', '.join(NAMED_DIES)}")
    feature, sizes = NAMED_DIES[name]
    scale = _num(raw.get('scale', 1.0), 'scale', positive=True)
    from mtstudio.kernel.geometry_sheet import sheet_of
    thin = sheet_of(raw['sheet'])['thickness']
    made = {key: (value * scale / 1000 if isinstance(value, (int, float)) else value) for key, value in sizes.items()}
    if 'height' in made:      # a die has to stand higher than the sheet is thick: a thick sheet gets a die one and a half thicknesses high at least
        made['height'] = max(made['height'], 1.5 * thin)
    base = {'sheet': raw['sheet'], 'at': raw['at'], 'rotation': raw.get('rotation', 0.0)}
    return {'bridge': bridge, 'lance': lance, 'forming': forming_tool}[feature]({**base, **made})


def flanged_hole(raw):
    """A flanged (extruded) hole: a hole of `diameter` with a collar `height` high standing up round it, with the sheet's own wall. The blank has a
    smaller pilot hole (half the diameter)."""
    from mtstudio.kernel.geometry_kernel import _point
    solid, sheet, _num = _base(raw, 'A flanged hole')
    t, n = sheet['thickness'], sheet['normal']
    diameter, height = _positive(_num, raw, 'diameter'), _positive(_num, raw, 'height')
    foot = _on_base(sheet, list(_point(raw['at'], 'at')), 'A flanged hole')
    top = _add(foot, _mul(t, n))
    collar = {'op': 'cylinder', 'start': top, 'end': _add(top, _mul(height, n)), 'radius': diameter / 2 + t}
    bore = {'op': 'cylinder', 'start': _sub(foot, _mul(MARGIN * t, n)), 'end': _add(top, _mul(height + MARGIN * t, n)), 'radius': diameter / 2}
    disc = {'op': 'cylinder', 'start': foot, 'end': top, 'radius': diameter / 2 + t}
    pilot = {'op': 'cylinder', 'start': _sub(foot, _mul(MARGIN * t, n)), 'end': _add(top, _mul(MARGIN * t, n)), 'radius': diameter / 4}
    return _apply(solid, sheet, [collar], [bore], [{'op': 'boolean', 'kind': 'difference', 'a': disc, 'b': pilot}])


def stiffening_rib(raw):
    """A stiffening rib along a line: a raised strip `width` wide on top and `height` high, its sides and ends sloping `run` long (the height unless
    given). The blank is flat."""
    from mtstudio.kernel.geometry_kernel import _line
    solid, sheet, _num = _base(raw, 'A stiffening rib')
    t, n = sheet['thickness'], sheet['normal']
    start, end = _line(raw['path'], 'path')
    height, width = _positive(_num, raw, 'height'), _positive(_num, raw, 'width')
    run = _num(raw.get('run', 0.0), 'run', nonnegative=True) or height
    a, b = _on_base(sheet, list(start), 'A stiffening rib'), _on_base(sheet, list(end), 'A stiffening rib')
    along = _sub(b, a)
    length = math.sqrt(_dot(along, along))
    if length <= TOLERANCE:
        raise ValueError('A stiffening rib needs a line with two different ends')
    u = [c / length for c in along]
    v = _unit(_cross(n, u))
    centre = _mul(0.5, _add(a, b))
    top = _add(centre, _mul(t, n))
    outer = _tent(top, u, v, n, (length + 2 * run, width + 2 * run), (length, width), height)
    return _apply(solid, sheet, [outer], [_lift(outer, _mul(-t, n))], [_slab(centre, u, v, n, length + 2 * run, width + 2 * run, t)])


def _stamp(solid, sheet, punch, opening=None, blank_hole=None, down=False):
    """Press the `punch` spec (a solid standing up from the bottom face of the sheet) into the base flange: the punch is cut out and a wall of one
    sheet thickness round it (the punch grown by the thickness) joined. The blank is the sheet as it was within that wall. `opening` (a spec) is a hole
    through the wall, as a dished lightening hole has; `blank_hole` (a radius) the round hole the blank has for it, about the punch's axis. down: the punch
    hangs from the top face instead, the form pressed out of the bottom (a flipped Stamp, audit SM-022)."""
    t, n = sheet['thickness'], sheet['normal']
    origin = sheet['origin']
    u, v, _ = _plane_axes(sheet, 0.0)
    grown = {'op': 'offset', 'solid': punch, 'distance': t, 'corners': 'sharp'}
    above = _box(_sub(origin, _add(_mul(5.0, u), _mul(5.0, v))), _mul(10.0, v), _mul(10.0, u), _mul(10.0, n))      # from the bottom face up: the wall does not go below the sheet
    if down:      # from the top face down: the wall does not go above the sheet
        above = _box(_sub(_add(origin, _mul(t - 10.0, n)), _add(_mul(5.0, u), _mul(5.0, v))), _mul(10.0, v), _mul(10.0, u), _mul(10.0, n))
    wall = {'op': 'boolean', 'kind': 'intersection', 'a': {'op': 'boolean', 'kind': 'difference', 'a': grown, 'b': punch}, 'b': above}
    if opening is not None:
        wall = {'op': 'boolean', 'kind': 'difference', 'a': wall, 'b': opening}
    blank = {'op': 'boolean', 'kind': 'intersection', 'a': grown, 'b': _box(_sub(origin, _add(_mul(5.0, u), _mul(5.0, v))), _mul(10.0, v), _mul(10.0, u), _mul(t, n))}
    if blank_hole:
        centre, radius = blank_hole
        blank = {'op': 'boolean', 'kind': 'difference', 'a': blank, 'b': {'op': 'cylinder', 'start': _sub(centre, _mul(MARGIN * t, n)),
                                                                          'end': _add(centre, _mul((1 + MARGIN) * t, n)), 'radius': radius}}
    return _apply(solid, sheet, [wall], [punch], [blank])


def stamp(raw):
    """A stamp: a punch solid of your own (a dome, a rib, an emblem; standing up from the bottom face of the sheet) pressed into the base flange."""
    from mtstudio.kernel.geometry_kernel import spec_of
    from mtstudio.kernel.geometry_kernel import _point
    solid, sheet, _num = _base(raw, 'A stamp')
    if not raw.get('tool'):
        raise ValueError('A stamp needs a punch solid (tool): the shape to press into the sheet')
    punch = spec_of(raw['tool'])
    n = sheet['normal']
    # Round 3 (audit SM-022, 2026-12-09), SolidWorks' forming tool: a stopping face and faces to remove, both picked on the tool as drawn.
    shift = _stop_shift(raw, sheet, punch)          # the stopping face put on the sheet's bottom face: the tool moved along the normal
    opening = _removed_faces(raw, sheet, punch)     # the wall left open over each face to remove (a louver's mouth, an open-topped boss)
    if shift:
        punch = {'op': 'transform', 'kind': 'translate', 'vector': _mul(shift, n), 'base': punch}
        opening = opening and {'op': 'transform', 'kind': 'translate', 'vector': _mul(shift, n), 'base': opening}
    flip = bool(raw.get('flip'))
    if flip:      # SolidWorks' Tab while placing: the tool turned over about a line in the sheet's mid-plane, so it presses from the top face down
        centre = list(_point(raw['insertionPoint'], 'insertionPoint')) if raw.get('insertionPoint') else _box_centre(punch)
        centre = _sub(centre, _mul(_dot(_sub(centre, sheet['origin']), n) - sheet['thickness'] / 2, n))
        u = _plane_axes(sheet, 0.0)[0]
        over = lambda spec: spec and {'op': 'transform', 'kind': 'rotate', 'axis_start': centre, 'axis_end': _add(centre, u), 'angle': math.pi, 'base': spec}
        punch, opening = over(punch), over(opening)
    places = raw.get('at') or []
    places = [places] if isinstance(places, dict) else places
    if not places:      # the punch where it was drawn, as before
        return _stamp(solid, sheet, punch, opening=opening, down=flip)
    # Placed (audit SM-022, 2026-12-08: the punch only pressed where it was drawn): the tool's insertion point (its box centre when left empty) is put on each
    # point in `at`, moved in the sheet's plane only, after turning the tool `rotation` about the sheet's normal there: one form per point.
    insertion = list(_point(raw['insertionPoint'], 'insertionPoint')) if raw.get('insertionPoint') else _box_centre(punch)
    if raw.get('insertionPoint') and shift:
        insertion = _add(insertion, _mul(shift, n))
    turn = _num(raw.get('rotation') or 0.0, 'rotation')
    placed = lambda spec, offset: spec and {'op': 'transform', 'kind': 'translate', 'vector': offset, 'base': spec}
    if turn:
        turned = lambda spec: spec and {'op': 'transform', 'kind': 'rotate', 'axis_start': insertion, 'axis_end': _add(insertion, n), 'angle': turn, 'base': spec}
        punch, opening = turned(punch), turned(opening)
    for place in places:
        offset = _sub(list(_point(place, 'at')), insertion)
        offset = _sub(offset, _mul(_dot(offset, n), n))
        solid = _stamp(solid, solid['sheet'] if solid is not raw['sheet'] else sheet, placed(punch, offset), opening=placed(opening, offset), down=flip)
    return solid


def _tool_face(pick, key, punch, what):
    """(point, outward normal) of the flat face of the tool under a point picked on it (the tool as drawn)."""
    from mtstudio.kernel.geometry_construct import picked_face
    from mtstudio.kernel.geometry_kernel import _face_normal, _point, build_shape
    point = list(_point(pick, key))
    face = picked_face(build_shape(punch), point)
    normal = _face_normal(face)
    if normal is None:
        raise ValueError(f'{what}: pick a flat face of the tool')
    return point, list(normal)


def _stop_shift(raw, sheet, punch):
    """How far along the sheet's normal the tool moves so its stopping face (stopAt: a point on a flat face of the tool, square to the sheet's normal)
    lies on the bottom face of the sheet, where the punch stands up from. 0 without one."""
    if not raw.get('stopAt'):
        return 0.0
    point, normal = _tool_face(raw['stopAt'], 'stopAt', punch, 'The stopping face')
    n = sheet['normal']
    if abs(_dot(normal, n)) < 0.999:
        raise ValueError("The stopping face must lie flat on the sheet: pick a face of the tool square to the sheet's normal")
    return _dot(_sub(sheet['origin'], point), n)


def _removed_faces(raw, sheet, punch):
    """The part of the wall to leave open over each face to remove (remove: points on flat faces of the tool): the wall beyond that face's plane, as a
    spec in the tool's own place, or None. The walls of the faces beside it stop at the plane, as SolidWorks leaves them."""
    picks = raw.get('remove') or []
    picks = [picks] if isinstance(picks, dict) else picks
    if not picks:
        return None
    grown = {'op': 'offset', 'solid': punch, 'distance': sheet['thickness'], 'corners': 'sharp'}
    opening = None
    for pick in picks:
        point, normal = _tool_face(pick, 'remove', punch, 'A face to remove')
        if _dot(normal, sheet['normal']) < -0.999:
            raise ValueError('The face the tool stands on cannot be removed: pick a top or side face')
        piece = {'op': 'trim', 'solid': grown, 'origin': point, 'normal': normal, 'keep': 'above'}
        opening = piece if opening is None else {'op': 'boolean', 'kind': 'union', 'a': opening, 'b': piece}
    return opening


def _box_centre(spec):
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from mtstudio.kernel.geometry_kernel import build_shape
    box = Bnd_Box()
    BRepBndLib.Add_s(build_shape(spec), box)
    low, high = box.CornerMin(), box.CornerMax()
    return [(low.X() + high.X()) / 2, (low.Y() + high.Y()) / 2, (low.Z() + high.Z()) / 2]


def dished_hole(raw):
    """A dished lightening hole: a conical dish `diameter` across at the sheet's lower face, `depth` high, narrowing to `openingDiameter`, and a hole through its
    top whose edge is cut square to the dish's wall. The dish is pressed from the bottom face up (the way a forming tool is). The blank has a
    hole of the opening's diameter, cut before the dish is pressed."""
    from mtstudio.kernel.geometry_kernel import _point
    solid, sheet, _num = _base(raw, 'A dished hole')
    t, n = sheet['thickness'], sheet['normal']
    diameter, opening, depth = _positive(_num, raw, 'diameter'), _positive(_num, raw, 'openingDiameter'), _positive(_num, raw, 'depth')
    if opening >= diameter:
        raise ValueError(f'The opening ({opening * 1000:g} mm) must be narrower than the dish ({diameter * 1000:g} mm)')
    if depth <= t:
        raise ValueError(f'A dished hole must stand higher than the sheet is thick ({t * 1000:g} mm): depth {depth * 1000:g} mm')
    foot = _on_base(sheet, list(_point(raw['at'], 'at')), 'A dished hole')
    top = _add(foot, _mul(depth, n))
    punch = {'op': 'cone', 'start': foot, 'end': top, 'r1': diameter / 2, 'r2': opening / 2}
    # the dish's wall is cut off square to itself (a pressed lip is trimmed normal to the sheet): the opening is a cone, not a cylinder, its surface running
    # from the end of the dish's outer face at right angles to the wall, so it widens by the wall's slope (depth over the dish's run) as it rises
    slope = depth / ((diameter - opening) / 2)
    low, high = -1.5 * t, (1 + MARGIN) * t + t
    bore = {'op': 'cone', 'start': _add(top, _mul(low, n)), 'end': _add(top, _mul(high, n)),
            'r1': max(opening / 2 + slope * low, 1e-6), 'r2': opening / 2 + slope * high}
    # the blank: the opening is cut in the flat sheet (its diameter, as the drawing gives it) and the dish pressed round it after
    return _stamp(solid, sheet, punch, bore, (foot, opening / 2))


SHAPES = ('round', 'square', 'slot', 'dome', 'bead')


def _round_punch(foot, u, n, shape, size, length, height):
    """A punch with a rounded top standing `height` high on a foot `size` wide: a dome (a cap of a sphere), or a bead (the same cap run `length` along u, with
    round ends): the sphere or cylinder that makes the cap, with the part below the bottom face cut off."""
    from mtstudio.kernel.geometry_sheet_features import MARGIN  # noqa: F401
    half = size / 2
    radius = (half * half + height * height) / (2 * height)
    centre = _add(foot, _mul(height - radius, n))
    if shape == 'dome':
        body = {'op': 'sphere', 'center': centre, 'radius': radius}
    else:
        a, b = _sub(centre, _mul(length / 2, u)), _add(centre, _mul(length / 2, u))
        capsule = {'op': 'boolean', 'kind': 'union', 'a': {'op': 'cylinder', 'start': a, 'end': b, 'radius': radius}, 'b': {'op': 'sphere', 'center': a, 'radius': radius}}
        body = {'op': 'boolean', 'kind': 'union', 'a': capsule, 'b': {'op': 'sphere', 'center': b, 'radius': radius}}
    v = _unit(_cross(n, u))
    reach = 2 * (length + size + radius)
    above = _box(_sub(foot, _add(_mul(reach, u), _mul(reach, v))), _mul(2 * reach, v), _mul(2 * reach, u), _mul(height, n))
    return {'op': 'boolean', 'kind': 'intersection', 'a': body, 'b': above}


def forming_tool(raw):
    """A forming tool from the library of punches: round (a flat-topped cone), square (a flat-topped pyramid), slot (a long pyramid, `size` long and
    `width` wide at the foot), dome (a cap of a sphere `size` across) or bead (a rounded rib `size` wide and `width` long), `height` high, pressed into the base flange at a point."""
    from mtstudio.kernel.geometry_kernel import _point
    solid, sheet, _num = _base(raw, 'A forming tool')
    t, n = sheet['thickness'], sheet['normal']
    shape = str(raw.get('shape') or 'round').strip().lower()
    if shape not in SHAPES:
        raise ValueError(f"shape must be one of: {', '.join(SHAPES)}")
    size, height = _positive(_num, raw, 'size'), _positive(_num, raw, 'height')
    width = _num(raw.get('width', 0.0), 'width', nonnegative=True) or size / 3
    if height <= t:
        raise ValueError(f'A forming tool must stand higher than the sheet is thick ({t * 1000:g} mm): height {height * 1000:g} mm')
    foot = _on_base(sheet, list(_point(raw['at'], 'at')), 'A forming tool')
    u, v = _turned(raw, sheet, _num)
    if shape == 'round':
        punch = {'op': 'cone', 'start': foot, 'end': _add(foot, _mul(height, n)), 'r1': size / 2, 'r2': size / 2 * 0.6}
    elif shape == 'square':
        punch = _tent(foot, u, v, n, (size, size), (size * 0.6, size * 0.6), height)
    elif shape == 'slot':
        punch = _tent(foot, u, v, n, (size, width), (size * 0.8, width * 0.6), height)
    else:
        punch = _round_punch(foot, u, n, shape, size, _num(raw.get('width', 0.0), 'width', nonnegative=True) or 3 * size, height)
    return _stamp(solid, sheet, punch)


def normal_cut(raw):
    """A normal cut: a profile cut all the way through the sheet along its plane's normal, both ways, so it goes through bends and flanges too and
    the cut is square to the plane it was drawn on. Nothing taken away is an error."""
    from mtstudio.kernel.geometry_extrude_options import op_extrude_cut_through_all
    from mtstudio.kernel.geometry_sheet import sheet_of
    solid = raw['sheet']
    sheet = sheet_of(solid)
    if sheet.get('flat'):
        raise ValueError('A normal cut is made in the folded sheet, not its flat pattern')
    made = op_extrude_cut_through_all({'solid': solid, 'profile': raw['profile'], 'plane': raw['plane'], 'direction': 'both'})
    if not made['volume'] < solid['volume'] * (1 - 1e-9):
        raise ValueError('The profile does not cut the sheet: draw it over the sheet')
    made['sheet'] = sheet
    return made


# ---------------------------------------------------------------- new sheets with curved or slanted bends
def _record(thickness, radius, k, origin, normal, what):
    return {'thickness': thickness, 'radius': radius, 'k': k, 'origin': origin, 'normal': normal, 'bends': [], 'allow90': None, 'rule': '',
            'curved': [what]}


def _new(spec, record):
    from mtstudio.kernel.geometry_kernel import native_solid
    result = native_solid(spec)
    result['sheet'] = record
    return result


def _split(shell_spec, base, radius_out, gap, height):
    """The shell with a slit `gap` wide down its +x side, so the rolled sheet has two edges (it could be unrolled)."""
    slit = _box([base[0], base[1] - gap / 2, base[2] - MARGIN * height], [0.0, gap, 0.0], [radius_out + MARGIN * height, 0.0, 0.0], [0.0, 0.0, height * (1 + 2 * MARGIN)])
    return {'op': 'boolean', 'kind': 'difference', 'a': shell_spec, 'b': slit}


def conical_bend(raw):
    """A rolled sheet in the shape of a cone (or a cylinder when the two radii match): inner radius `radius` at the bottom and `topRadius` at the
    top, `height` high, with a slit `gap` wide down one side so it has two edges. Stands on the point, along +z."""
    from mtstudio.kernel.geometry_kernel import _num, _point
    t = _positive(_num, raw, 'thickness')
    r1, r2, height = _positive(_num, raw, 'radius'), _num(raw.get('topRadius', 0.0), 'topRadius', nonnegative=True), _positive(_num, raw, 'height')
    r2 = r2 or r1
    gap = _num(raw.get('gap', 0.0), 'gap', nonnegative=True) or max(t / 2, 0.0005)
    k = _num(raw.get('kFactor', 0.44), 'kFactor', nonnegative=True)
    if min(r1, r2) <= 0:
        raise ValueError('The radii of a rolled wall must be above zero')
    base = list(_point(raw['at'], 'at'))
    slope = math.atan2(r2 - r1, height)
    grow = t / math.cos(slope)
    top = _add(base, [0.0, 0.0, height])
    outer = {'op': 'cone', 'start': base, 'end': top, 'r1': r1 + grow, 'r2': r2 + grow}
    inner = {'op': 'cone', 'start': _sub(base, [0.0, 0.0, MARGIN * height]), 'end': _add(top, [0.0, 0.0, MARGIN * height]),
             'r1': r1 - (r2 - r1) / height * MARGIN * height, 'r2': r2 + (r2 - r1) / height * MARGIN * height}
    shell = {'op': 'boolean', 'kind': 'difference', 'a': outer, 'b': inner}
    spec = _split(shell, base, max(r1, r2) + grow, gap, height)
    record = _record(t, min(r1, r2), k, base, [0.0, 0.0, 1.0], 'conical bend' if abs(r2 - r1) > TOLERANCE else 'rolled wall')
    record['flat_spec'] = _flat_cone(base, t, r1, r2, height, k, gap, slope)      # the blank it was rolled from, for the flat pattern
    return _new(spec, record)


def _flat_cone(base, t, r1, r2, height, k, gap, slope):
    """The flat pattern of a rolled wall or cone: a rectangle (the neutral circumference less the slit, by the slant height) for a cylinder, and for a cone the
    sector of an annulus about the cone's apex, its slant radii from the neutral surface, less the slit. Lies on the plane z of the base point, `t` thick."""
    rho1, rho2 = r1 + k * t / math.cos(slope), r2 + k * t / math.cos(slope)      # radii of the neutral surface at the bottom and the top
    slant = math.sqrt(height ** 2 + (rho2 - rho1) ** 2)
    up = [0.0, 0.0, t]
    if abs(rho2 - rho1) < TOLERANCE:
        length = 2 * math.pi * rho1 - gap
        return {'op': 'sheet_strip', 'corner': _sub(base, [length / 2, slant / 2, 0.0]), 'width': [0.0, slant, 0.0], 'length': [length, 0.0, 0.0], 'thickness': up}
    big, small = max(rho1, rho2), min(rho1, rho2)
    far = slant * big / (big - small)      # distance from the apex to the bigger circle, and to the smaller
    near = far - slant
    total = 2 * math.pi * (big - small) / slant      # the angle of the whole sector the cone is rolled from
    cut = gap / far      # the slit, at the bigger circle
    alpha = total - cut      # the angle left
    disk = lambda radius: {'op': 'cylinder', 'start': base, 'end': _add(base, up), 'radius': radius}
    ring = {'op': 'boolean', 'kind': 'difference', 'a': disk(far), 'b': {'op': 'cylinder', 'start': _sub(base, [0.0, 0.0, MARGIN * t]), 'end': _add(base, [0.0, 0.0, (1 + MARGIN) * t]), 'radius': near}}
    wedge = lambda angle, half: {'op': 'rib', 'vector': up, 'polygon': [base, *[[base[0] + 3 * far * math.cos(angle + a), base[1] + 3 * far * math.sin(angle + a), base[2]]
                                                                         for a in (-half, -half / 2, 0.0, half / 2, half)]]}
    if alpha >= math.pi:      # the part taken away (the slit and what the cone does not use) is a convex wedge about -x
        return {'op': 'boolean', 'kind': 'difference', 'a': ring, 'b': wedge(math.pi, (2 * math.pi - alpha) / 2)}
    return {'op': 'boolean', 'kind': 'intersection', 'a': ring, 'b': wedge(0.0, alpha / 2)}      # the part kept is a convex wedge about +x


def rolled_wall(raw):
    """A rolled wall: a cylinder of sheet of inner radius `radius`, `height` high, with a slit `gap` wide down one side. Stands on the point, along +z."""
    return conical_bend({**raw, 'topRadius': 0.0})


def _rect_points(centre, length, width, z):
    return [[centre[0] + a * length / 2, centre[1] + b * width / 2, z] for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def hopper(raw):
    """A hopper: a sheet-metal transition from a `bottomLength` x `bottomWidth` rectangle at the point to a `topLength` x `topWidth` rectangle `height`
    above it, open at both ends, with mitred corners. Rectangles are measured outside."""
    from mtstudio.kernel.geometry_kernel import _num, _point
    t, height = _positive(_num, raw, 'thickness'), _positive(_num, raw, 'height')
    bottom = (_positive(_num, raw, 'bottomLength'), _positive(_num, raw, 'bottomWidth'))
    top = (_positive(_num, raw, 'topLength'), _positive(_num, raw, 'topWidth'))
    k = _num(raw.get('kFactor', 0.44), 'kFactor', nonnegative=True)
    if min(bottom + top) <= 2 * t:
        raise ValueError(f'The hopper is too small for its sheet: every side must be more than {2 * t * 1000:g} mm')
    base = list(_point(raw['at'], 'at'))
    outer = {'op': 'loft_outlines', 'loops': [_rect_points(base, *bottom, base[2]), _rect_points(base, *top, base[2] + height)]}
    spec = {'op': 'sheet_hollow', 'base': outer, 'thickness': t, 'ends': [[base, [0.0, 0.0, 1.0]], [[base[0], base[1], base[2] + height], [0.0, 0.0, 1.0]]]}
    record = _record(t, t, k, base, [0.0, 0.0, 1.0], 'hopper')
    record['loft_rings'] = {'a': _rect_points(base, *bottom, base[2]), 'b': _rect_points(base, *top, base[2] + height), 'thickness': t, 'k': k}
    return _new(spec, record)


def _solve3(rows, rhs):
    """The point on three planes (a x = d each), by Cramer's rule."""
    def det(m):
        return (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0]) + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))
    d = det(rows)
    if abs(d) < 1e-12:
        raise ValueError('Two sides of the hopper are parallel where they should meet: no flat pattern')
    return [det([[rhs[r] if c == col else rows[r][c] for c in range(3)] for r in range(3)]) / d for col in range(3)]


def flat_loft(rings, base_origin):
    """The flat pattern of a hopper or a lofted bend whose sides are flat quadrilaterals: the neutral surface (every side's plane taken in by k t, the corners where
    neighbouring planes meet the end planes), the sides laid out one after another along their shared corner edges (the ring opened at its last corner), each a
    polygon one thickness thick on the plane of the first end. A side that is not flat (a loft between rings that are not alike) has no flat pattern."""
    a, b, t, k = rings['a'], rings['b'], rings['thickness'], rings['k']
    n = len(a)
    centre = [sum(p[i] for p in a + b) / (2 * n) for i in range(3)]

    def plane_of(points):
        mid = [sum(p[i] for p in points) / len(points) for i in range(3)]
        normal = [0.0, 0.0, 0.0]
        for p, q in zip(points, points[1:] + points[:1]):
            normal = _add(normal, _cross(_sub(p, mid), _sub(q, mid)))
        return mid, _unit(normal)
    end_a, end_b = plane_of(a), plane_of(b)
    sides = []
    for i in range(n):
        j = (i + 1) % n
        normal = _unit(_cross(_sub(a[j], a[i]), _sub(b[i], a[i])))
        if _dot(normal, _sub([(a[i][c] + a[j][c] + b[i][c] + b[j][c]) / 4 for c in range(3)], centre)) < 0:
            normal = _mul(-1.0, normal)
        if abs(_dot(_sub(b[j], a[i]), normal)) > 1e-6 * max(math.dist(a[i], b[i]), 1e-3):
            raise ValueError('A side of this loft is twisted, not flat: only a loft whose sides are flat quadrilaterals (a hopper between like rectangles) has a flat pattern')
        sides.append((_sub(a[i], _mul(k * t, normal)), normal))
    corners = []      # the neutral corner edge between side i-1 and side i: its end on plane A and on plane B
    for i in range(n):
        (p, np_), (q, nq) = sides[i - 1], sides[i]
        corners.append([_solve3([np_, nq, end[1]], [_dot(np_, p), _dot(nq, q), _dot(end[1], end[0])]) for end in (end_a, end_b)])
    e1 = _unit(_sub(a[1], a[0]))
    e2 = _cross(end_a[1], e1)
    # lay the sides out: side i has corner edges i (on its start) and i+1 (on its end); a vertex of the net is (x, y) in the plane of the first end
    placed = []
    for i in range(n):
        j = (i + 1) % n
        pa, pb, qa, qb = corners[i][0], corners[i][1], corners[j][0], corners[j][1]      # the side's four neutral corners: start edge pa-pb, end edge qa-qb
        along = _unit(_sub(pb, pa))
        up = _unit(_sub(qa, pa))
        up = _unit(_sub(up, _mul(_dot(up, along), along)))
        local = lambda point: (_dot(_sub(point, pa), along), _dot(_sub(point, pa), up))
        if i == 0:
            origin2, axis2 = (0.0, 0.0), (1.0, 0.0)
            across = (0.0, 1.0)
        else:
            origin2, axis2 = placed[i - 1][3], None      # the start edge is the previous side's end edge: pa is its qa, pb its qb
            previous = placed[i - 1]
            origin2 = previous[2]
            far = previous[3]
            length = math.hypot(far[0] - origin2[0], far[1] - origin2[1])
            axis2 = ((far[0] - origin2[0]) / length, (far[1] - origin2[1]) / length)
            across = (-axis2[1], axis2[0])
            behind = previous[0]      # the previous side's start corner pa, to keep this side on the other side of the shared edge
            if (behind[0] - origin2[0]) * across[0] + (behind[1] - origin2[1]) * across[1] > 0:
                across = (-across[0], -across[1])
        to2 = lambda point: (origin2[0] + local(point)[0] * axis2[0] + local(point)[1] * across[0], origin2[1] + local(point)[0] * axis2[1] + local(point)[1] * across[1])
        placed.append((to2(pa), to2(pb), to2(qa), to2(qb)))
    # placed[i] = (start edge a-end, start edge b-end, end edge a-end, end edge b-end) in 2D; the next side starts on the end edge (qa, qb)
    flat = None
    for q in placed:
        polygon = [_add(base_origin, _mul(x, e1), _mul(y, e2)) for x, y in (q[0], q[1], q[3], q[2])]
        piece = {'op': 'rib', 'polygon': polygon, 'vector': _mul(t, end_a[1])}
        flat = piece if flat is None else {'op': 'boolean', 'kind': 'union', 'a': flat, 'b': piece}
    return flat


def _polygon_points(profile, what):
    from mtstudio.kernel.geometry_kernel import _closed_profile, _point
    _closed_profile(profile, what)
    if profile.get('loops') and profile.get('representation') != 'rounded polygon':      # that one has its straight pieces in `points`
        raise ValueError(f'A {what} takes closed polygon profiles (straight sides): draw it with a polygon, not with arcs or splines')
    points = [list(_point(p, 'profile')) for p in profile.get('points') or []]
    if len(points) > 1 and math.dist(points[0], points[-1]) <= TOLERANCE:
        points.pop()
    if len(points) < 3:
        raise ValueError(f'A {what} profile needs at least three points')
    return points


def lofted_bend(raw):
    """A lofted bend: sheet metal lofted from one closed polygon profile to another (the same number of points, in the same order): a transition
    from a rectangle to a rounded outline, a square to a diamond. Open at both ends, `thickness` thick inward from the outside surfaces."""
    from mtstudio.kernel.geometry_kernel import _num
    t = _positive(_num, raw, 'thickness')
    k = _num(raw.get('kFactor', 0.44), 'kFactor', nonnegative=True)
    a, b = _polygon_points(raw['profileA'], 'lofted bend'), _polygon_points(raw['profileB'], 'lofted bend')
    if len(a) != len(b):
        raise ValueError(f'A lofted bend needs the same number of points in both profiles: {len(a)} and {len(b)}')

    def plane(points):      # centre and normal (Newell) of a polygon
        centre = [sum(p[i] for p in points) / len(points) for i in range(3)]
        normal = [0.0, 0.0, 0.0]
        for p, q in zip(points, points[1:] + points[:1]):
            normal = _add(normal, _cross(_sub(p, centre), _sub(q, centre)))
        size = math.sqrt(_dot(normal, normal))
        if size <= TOLERANCE:
            raise ValueError('A lofted bend profile must be a flat polygon with some area')
        return centre, [c / size for c in normal]
    ends = [list(plane(a)), list(plane(b))]
    spec = {'op': 'sheet_hollow', 'base': {'op': 'loft_outlines', 'loops': [a, b]}, 'thickness': t, 'ends': ends}
    record = _record(t, t, k, ends[0][0], ends[0][1], 'lofted bend')
    record['loft_rings'] = {'a': a, 'b': b, 'thickness': t, 'k': k}
    return _new(spec, record)


def make_hollow(s):
    """Open CASCADE solid of a loft with its two end faces taken off and its walls thickened inward (a thick solid): the sheet of a hopper or lofted bend."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeThickSolid
    from OCP.GeomAbs import GeomAbs_Plane
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp
    from mtstudio.kernel.geometry_kernel import _single_solid, build_shape
    from mtstudio.kernel.occ_compat import indexed_map_of_shape, list_of_shape, occ_face
    base = build_shape(s['base'])
    faces = indexed_map_of_shape()
    TopExp.MapShapes_s(base, TopAbs_FACE, faces)
    removed = list_of_shape()
    for i in range(1, faces.Extent() + 1):
        face = occ_face(faces.FindKey(i))
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() != GeomAbs_Plane:
            continue
        plane = surface.Plane()
        location, axis = plane.Location(), plane.Axis().Direction()
        for point, normal in s['ends']:
            along = (location.X() - point[0]) * normal[0] + (location.Y() - point[1]) * normal[1] + (location.Z() - point[2]) * normal[2]
            parallel = abs(axis.X() * normal[0] + axis.Y() * normal[1] + axis.Z() * normal[2])
            if abs(along) < 1e-6 and parallel > 1 - 1e-6:
                removed.Append(face)
    if removed.Size() != 2:
        raise ValueError('The loft has no flat end faces to open: the two profiles must be flat polygons')
    maker = BRepOffsetAPI_MakeThickSolid()
    maker.MakeThickSolidByJoin(base, removed, -s['thickness'], 1e-6)
    maker.Build()
    if not maker.IsDone():
        raise ValueError('The sheet is too thick for this shape: the walls meet inside it')
    return _single_solid(maker.Shape(), 'Hollow loft')
