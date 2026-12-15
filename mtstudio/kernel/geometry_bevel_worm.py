"""Straight bevel gears and a worm with its wheel, as pairs that mesh (gap audit 2026-12-13, TR-091).

Bevel: the cones follow from the two numbers of teeth and the shaft angle. The teeth are involute on the back cone (Tredgold) and run to the apex.
Worm: a cylindrical worm with straight flanks in its axial section; the wheel has helical teeth and no throat, so the two touch near the middle plane only.
Both are shapes to lay out, look at and turn with: tooth contact and load are not worked out.
"""
from __future__ import annotations

import math

from mtstudio.kernel.geometry_gears import ISO_54, _frame, _turned, _values, half_angle, least_shift


def _module_words(module):
    mm = 1000 * module
    return [] if any(abs(mm - item) < 1e-9 for item in ISO_54) else [f'Module {mm:g} is not in ISO 54: the nearest standard one is {min(ISO_54, key=lambda item: abs(item - mm)):g}']


def _made(spec, properties, material, said):
    from mtstudio.kernel.geometry_kernel import native_solid, op_assign_material
    solid = native_solid(spec)
    solid['properties'] = properties
    solid = op_assign_material({'solid': solid, 'material': str(material or 'Steel')})
    return {**solid, 'warnings': said} if said else solid


# ---------------------------------------------------------------- bevel gears
def cones(teeth, between):
    """The two pitch cone angles (radians) for the numbers of teeth and the angle between the shafts."""
    first = math.atan2(math.sin(between), teeth[1] / teeth[0] + math.cos(between))
    return first, between - first


def op_bevel_gears(raw):
    """Two straight bevel gears that mesh. The axis line is the first gear's: its start is the point where the two axes meet, and both gears stand out from
    there. `toward` is the side the second axis leans to; `angle` turns the first gear and the second follows."""
    module, pressure, width = _values(raw)
    origin, way, along = _frame(raw)
    teeth = (int(raw.get('teeth1') or 20), int(raw.get('teeth2') or 40))
    between = float(raw.get('shaftAngle') or math.pi / 2)
    if not all(6 <= z <= 400 for z in teeth):
        raise ValueError('A gear has 6 to 400 teeth')
    if not math.radians(10) <= between <= math.radians(170):
        raise ValueError('The angle between the shafts is 10 to 170 degrees; spur gears are for shafts side by side')
    lean = cones(teeth, between)
    if max(lean) > math.radians(88):
        raise ValueError('At this shaft angle the larger gear would be flat or hollow: take a smaller shaft angle or other numbers of teeth')
    cone = module * teeth[0] / 2 / math.sin(lean[0])
    if width >= 0.6 * cone:
        raise ValueError(f'The face is too wide: the teeth run to a point {1000 * cone:.4g} mm from their outside. Usual is a third of that, {1000 * cone / 3:.3g} mm')
    said = _module_words(module)
    if width > cone / 3 + 1e-9:
        said.append(f'The face is wider than a third of the cone distance ({1000 * cone / 3:.3g} mm): the inner ends of the teeth get thin')
    for z, d in zip(teeth, lean):
        if least_shift(z / math.cos(d), pressure) > 1e-9:
            said.append(f'The gear with {z} teeth is cut away at the foot of its teeth: take more teeth')
    play, angle, toward = float(raw.get('backlash') or 0.0), float(raw.get('angle') or 0.0), float(raw.get('toward') or 0.0)
    side = _turned(along, way, toward)
    second = [math.cos(between) * a + math.sin(between) * b for a, b in zip(way, side)]
    ratio = teeth[0] / teeth[1]
    # in the plane of both axes the first gear looks along `side` and the second along the other side; a tooth of one stands in a gap of the other
    facing = [math.sin(between) * a - math.cos(between) * b for a, b in zip(way, side)]
    back = _turned(facing, second, math.pi / teeth[1] - ratio * (angle - toward))
    gears = []
    for k, (z, d, axis, x) in enumerate(zip(teeth, lean, (way, second), (_turned(along, way, angle), back))):
        properties = {'Description': f'Bevel gear, module {1000 * module:g}, {z} teeth', 'Module': f'{1000 * module:g} mm', 'Teeth': str(z), 'Pressure angle': f'{math.degrees(pressure):g} deg',
                      'Pitch diameter': f'{1000 * module * z:g} mm', 'Pitch cone angle': f'{math.degrees(d):.4g} deg', 'Cone distance': f'{1000 * cone:.5g} mm', 'Teeth are': 'straight, drawn after Tredgold'}
        spec = {'op': 'bevel_gear', 'module': module, 'teeth': z, 'pressure': pressure, 'cone': cone, 'lean': d, 'play': play, 'width': width, 'bore': float(raw.get(f'bore{k + 1}') or 0.0),
                'origin': origin, 'axis': axis, 'along': x}
        gears.append(_made(spec, properties, raw.get('material'), said if not k else []))
    return {'gears': gears, 'ratio': -ratio, 'driven': -ratio * angle, 'coneDistance': cone}


def make_bevel(s):
    """Build op bevel_gear: the apex on the origin, the gear out along +Z, the middle of a tooth along X."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire, BRepBuilderAPI_Transform
    from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections
    from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf
    from mtstudio.kernel.occ_compat import list_of_shape
    from mtstudio.kernel.geometry_family_shapes import _turned as revolved
    from mtstudio.kernel.geometry_pulleys import placed
    from mtstudio.kernel.geometry_surfaces_curves import interpolation_geometry
    from mtstudio.kernel.kernel_options import tune
    m, z, d, cone, bore = s['module'], s['teeth'], s['lean'], s['cone'], s['bore'] / 2
    sin, cos = math.sin(d), math.cos(d)
    small = (cone - s['width']) / cone
    spot = lambda up, scale=1.0: (scale * (cone * sin + up * cos), scale * (cone * cos - up * sin))      # (radius, along) on the back cone, `up` over the pitch cone
    low = -1.25 * m
    if spot(low, small)[0] <= bore + 1e-6:
        raise ValueError(f'The bore is too wide for the gear with {z} teeth: {2000 * spot(low, small)[0]:.4g} mm is left at the inner end')
    rim = low - min(1.2 * m, 0.8 * (spot(low)[0] - bore) / cos)      # the metal behind the teeth
    outline = [spot(m, small), spot(m), spot(rim), (bore, spot(rim)[1]), (bore, spot(low, small)[1]), spot(low, small)]
    blank = revolved(outline)
    # one gap between two teeth, on the back cone laid flat (a spur gear of z / cos d teeth), then as the plane square to the pitch cone sees it from the apex
    radius = m * z / 2 / cos
    circles = {'pitch': radius, 'base': radius * math.cos(s['pressure']), 'tip': radius + m, 'root': radius + low,
               'half': (math.pi * m / 2 - s['play'] / 2) / 2 / radius}
    if half_angle(circles, s['pressure'], circles['tip']) <= 0:
        raise ValueError('The teeth come to a point before their tip: take more teeth')

    def seen(up, flat):
        """The point of the gap's plane for a height over the pitch cone and an angle on the back cone laid flat."""
        around = flat / cos
        r, along = spot(up)
        x, y = r * math.cos(around), r * math.sin(around)
        depth = (x * sin + along * cos) / cone
        return x / depth, y / depth, along / depth
    foot = max(circles['base'], circles['root'])
    step = math.pi * m / radius
    flank = [(foot + (circles['tip'] - foot) * i / 8) for i in range(9)]
    edge_at = [(r - radius, step / 2 - half_angle(circles, s['pressure'], r)) for r in flank]      # half the gap
    slope = (edge_at[-1][1] - edge_at[-2][1]) / (edge_at[-1][0] - edge_at[-2][0])
    over = (1.25 * m, edge_at[-1][1] + slope * 0.25 * m)
    if circles['root'] < foot - 1e-9:
        edge_at_low = [(low, edge_at[0][1])]
    else:
        edge_at_low = []

    def wire(scale):
        point = lambda p: gp_Pnt(*[scale * c for c in p])
        line = lambda p, q: BRepBuilderAPI_MakeEdge(point(p), point(q)).Edge()
        curve = lambda rows: BRepBuilderAPI_MakeEdge(interpolation_geometry(tuple(tuple(scale * c for c in seen(*row)) for row in rows))).Edge()
        maker = BRepBuilderAPI_MakeWire()
        right, left = [(u, a) for u, a in edge_at], [(u, -a) for u, a in edge_at]
        bottom = (edge_at_low or [edge_at[0]])[0]
        if edge_at_low:
            maker.Add(line(seen(*bottom), seen(*right[0])))
        maker.Add(curve(right))
        maker.Add(line(seen(*right[-1]), seen(*over)))
        maker.Add(line(seen(*over), seen(over[0], -over[1])))
        maker.Add(line(seen(over[0], -over[1]), seen(*left[-1])))
        maker.Add(curve(left[::-1]))
        if edge_at_low:
            maker.Add(line(seen(*left[0]), seen(bottom[0], -bottom[1])))
        maker.Add(line(seen(bottom[0], -bottom[1]), seen(*bottom)))
        return maker.Wire()
    loft = BRepOffsetAPI_ThruSections(True, True)
    loft.AddWire(wire(1.1))
    loft.AddWire(wire(0.9 * small))
    loft.Build()
    if not loft.IsDone():
        raise ValueError('The teeth of the bevel gear could not be made')
    tools, args = list_of_shape(), list_of_shape()
    args.Append(blank)
    for k in range(z):
        turn = gp_Trsf()
        turn.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), 2 * math.pi * (k + 0.5) / z)
        tools.Append(BRepBuilderAPI_Transform(loft.Shape(), turn, True).Shape())
    cut = BRepAlgoAPI_Cut()
    cut.SetArguments(args)
    cut.SetTools(tools)
    tune(cut)
    cut.Build()
    if not cut.IsDone():
        raise ValueError('The teeth of the bevel gear could not be cut')
    return placed(cut.Shape(), s, 'Bevel gear')


# ---------------------------------------------------------------- worm and wheel
def op_worm_gear(raw):
    """A worm on the axis line and the wheel it turns. The wheel stands `toward` degrees round the worm, over the middle of the worm, at the centre
    distance that follows; `angle` turns the worm and the wheel follows by starts over teeth."""
    from mtstudio.kernel.geometry_kernel import _num
    module, pressure, width = _values(raw)
    origin, way, along = _frame(raw)
    starts, teeth = int(raw.get('starts') or 1), int(raw.get('teeth') or 30)
    diameter = _num(raw.get('wormDiameter') or 10 * module, 'wormDiameter', positive=True)
    length = _num(raw.get('wormLength') or 0.0, 'wormLength', nonnegative=True) or math.ceil(1000 * (2 * module * math.sqrt(teeth + 1) + 2 * module) - 1e-9) / 1000
    if not 1 <= starts <= 6:
        raise ValueError('A worm has 1 to 6 starts')
    if not 17 <= teeth <= 400:
        raise ValueError('A worm wheel has 17 to 400 teeth')
    if diameter <= 4 * module:
        raise ValueError(f'The worm is too thin for module {1000 * module:g}: give a pitch diameter over {4000 * module:g} mm')
    lead = math.atan(module * starts / diameter)
    if lead > math.radians(45):
        raise ValueError('The worm is too steep: take a larger worm diameter or fewer starts')
    if width > 0.8 * diameter:
        raise ValueError(f'The wheel is too wide for this worm: give {800 * diameter:.3g} mm or less')
    said = _module_words(module)
    reach = 2 * module * math.sqrt(teeth + 1)      # the chord of the wheel's tip circle on the worm's pitch line
    if length < reach - 1e-9:
        said.append(f'The worm is shorter than the teeth it meets: {1000 * reach:.3g} mm or more')
    left, play = bool(raw.get('leftHand')), float(raw.get('backlash') or 0.0)
    angle, toward = float(raw.get('angle') or 0.0), float(raw.get('toward') or 0.0)
    side, hand, pitch = _turned(along, way, toward), -1 if left else 1, math.pi * module * starts
    distance = (diameter + module * teeth) / 2
    middle = [o + length / 2 * w for o, w in zip(origin, way)]
    centre = [c + distance * d for c, d in zip(middle, side)]
    across = [way[1] * side[2] - way[2] * side[1], way[2] * side[0] - way[0] * side[2], way[0] * side[1] - way[1] * side[0]]
    # a thread stands at this height along the worm on the wheel's side; the wheel has a gap there
    thread = hand * (toward - angle) * pitch / (2 * math.pi)
    tooth = _turned([-c for c in side], across, thread / (module * teeth / 2) + math.pi / teeth)
    ratio = starts / teeth
    mm = 1000 * module
    same = {'Module': f'{mm:g} mm', 'Pressure angle': f'{math.degrees(pressure):g} deg', 'Lead angle': f'{math.degrees(lead):.4g} deg', 'Hand': 'left' if left else 'right'}
    worm = _made({'op': 'worm', 'module': module, 'starts': starts, 'pressure': pressure, 'diameter': diameter, 'length': length, 'hand': hand, 'play': play, 'bore': float(raw.get('wormBore') or 0.0),
                  'origin': origin, 'axis': way, 'along': _turned(along, way, angle)},
                 {'Description': f'Worm, module {mm:g}, {starts} start{"s" if starts > 1 else ""}', 'Teeth': str(starts), 'Pitch diameter': f'{1000 * diameter:g} mm', **same}, raw.get('material'), said)
    wheel = _made({'op': 'worm_wheel', 'module': module, 'teeth': teeth, 'pressure': pressure, 'lead': hand * lead, 'width': width, 'bore': float(raw.get('bore') or 0.0),
                   'origin': [c - width / 2 * a for c, a in zip(centre, across)], 'axis': across, 'along': tooth},
                  {'Description': f'Worm wheel, module {mm:g}, {teeth} teeth', 'Teeth': str(teeth), 'Pitch diameter': f'{mm * teeth:g} mm', **same, 'Teeth are': 'helical, without a throat'},
                  raw.get('material'), [])
    return {'gears': [worm, wheel], 'distance': distance, 'ratio': -hand * ratio, 'driven': -hand * ratio * angle}


def _swept(face, length, turn):
    """A face square to Z run up by `length` while it turns by `turn` (radians): the screw surface itself, by a helix that leads the sweep."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire
    from OCP.BRepLib import BRepLib
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipeShell
    from OCP.Geom import Geom_CylindricalSurface
    from OCP.Geom2d import Geom2d_Line
    from OCP.gp import gp_Ax3, gp_Dir, gp_Dir2d, gp_Pnt, gp_Pnt2d
    spine = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Pnt(0, 0, 0), gp_Pnt(0, 0, length)).Edge()).Wire()
    size = math.hypot(turn, length)
    helix = BRepBuilderAPI_MakeEdge(Geom2d_Line(gp_Pnt2d(0, 0), gp_Dir2d(turn, length)), Geom_CylindricalSurface(gp_Ax3(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), 0.01), 0, size).Edge()
    BRepLib.BuildCurves3d_s(helix)
    pipe = BRepOffsetAPI_MakePipeShell(spine)
    pipe.SetMode(BRepBuilderAPI_MakeWire(helix).Wire(), True)
    pipe.Add(face)
    pipe.Build()
    if not pipe.IsDone() or not pipe.MakeSolid():
        raise ValueError('The teeth could not be run along their helix')
    return pipe.Shape()


def _drilled(shape, bore, length):
    from mtstudio.kernel.geometry_family_shapes import _cut, _rod
    return _cut(shape, _rod(bore / 2, -0.001, length + 0.001)) if bore else shape


def make_worm(s):
    """Build op worm: its section square to the axis, a spiral up each flank, run along the helix. A thread stands along X at half its length."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire
    from OCP.GC import GC_MakeArcOfCircle
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_pulleys import placed
    from mtstudio.kernel.geometry_surfaces_curves import interpolation_geometry
    m, starts, middle, length = s['module'], s['starts'], s['diameter'] / 2, s['length']
    tip, root, lead = middle + m, middle - 1.2 * m, math.pi * m * starts
    if s['bore'] >= 2 * root:
        raise ValueError(f'The bore is wider than the core of the worm, {2000 * root:.4g} mm')
    thick = math.pi * m / 2 - s['play']      # of a thread on the pitch line, along the axis
    half = lambda radius: (thick / 2 - (radius - middle) * math.tan(s['pressure'])) * 2 * math.pi / lead      # as an angle in the section square to the axis
    if half(tip) <= 0 or 2 * half(root) >= 2 * math.pi / starts:
        raise ValueError('The thread of the worm comes to a point: take a smaller pressure angle')
    begin = -s['hand'] * math.pi * length / lead      # the turn the section has at the start, so that half way up it stands along X
    at = lambda radius, angle: (radius * math.cos(angle + begin), radius * math.sin(angle + begin), 0.0)
    arc = lambda radius, a, b: BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(*[gp_Pnt(*at(radius, v)) for v in (a, (a + b) / 2, b)]).Value()).Edge()
    flank = lambda sign, turn: [at(r, turn + sign * half(r)) for r in (root + (tip - root) * i / 12 for i in range(13))]
    curve = lambda points: BRepBuilderAPI_MakeEdge(interpolation_geometry(tuple(points))).Edge()
    wire, step = BRepBuilderAPI_MakeWire(), 2 * math.pi / starts
    for k in range(starts):
        turn = k * step
        for piece in (curve(flank(-1, turn)), arc(tip, turn - half(tip), turn + half(tip)), curve(flank(1, turn)[::-1]), arc(root, turn + half(root), turn + step - half(root))):
            wire.Add(piece)
    if not wire.IsDone():
        raise ValueError('The outline of the worm does not close')
    return placed(_drilled(_swept(wire.Wire(), length, s['hand'] * 2 * math.pi * length / lead), s['bore'], length), s, 'Worm')


def make_wheel(s):
    """Build op worm_wheel: the outline of a spur gear run along its helix; half way through a tooth stands along X."""
    from mtstudio.kernel.geometry_gears import gear_outline
    from mtstudio.kernel.geometry_pulleys import placed
    turn = s['width'] * math.tan(s['lead']) / (s['module'] * s['teeth'] / 2)
    wire, root = gear_outline(s['module'], s['teeth'], s['pressure'], 0.0, 0.0, -turn / 2)
    if s['bore'] >= 2 * root:
        raise ValueError('The bore is wider than the root circle of the wheel')
    return placed(_drilled(_swept(wire, s['width'], turn), s['bore'], s['width']), s, 'Worm wheel')


# ---------------------------------------------------------------- the ratio from the parts
def teeth_of(solid, what):
    """The number of teeth a part carries (its property Teeth; a worm carries its starts)."""
    text = str((solid.get('properties') or {}).get('Teeth') or '').strip() if isinstance(solid, dict) else ''
    if not text.isdigit() or int(text) <= 0:
        raise ValueError(f'The {what} part does not say how many teeth it has. A gear, sprocket or toothed pulley made here does; else give the part a property Teeth, or type the ratio')
    return int(text)


def op_gear_ratio(raw):
    """The ratio of two gears read from the parts themselves: the follower turns by it for each turn of the driver, the other way round for `external`."""
    kind = str(raw.get('kind') or 'external')
    if kind not in ('external', 'internal', 'belt'):
        raise ValueError('kind is external, internal or belt')
    driver, follower = teeth_of(raw['driver'], 'driving'), teeth_of(raw['follower'], 'following')
    return {'ratio': (-1 if kind == 'external' else 1) * driver / follower}
