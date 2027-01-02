"""Spur gears with true involute teeth, a pair of them that meshes, and a rack (gap audit 2026-12-13, TR-090, TR-093, TR-091).

The tooth is ISO 53 profile A: pressure angle 20 degrees, addendum 1 module, dedendum 1.25 modules; `shift` moves the profile out by that many modules.
Below the base circle the flank runs straight to the root (no root fillet is drawn). Angles in radians, lengths in metres; every gear is drawn with the
middle of a tooth along its X direction at angle 0 and turns about its axis.
"""
from __future__ import annotations

import math

ISO_54 = (0.5, 0.6, 0.8, 1, 1.25, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10, 12, 16, 20, 1.125, 1.375, 1.75, 2.25, 2.75, 3.5, 4.5, 5.5, 7, 9, 11, 14, 18)      # modules, series 1 then 2


def module_words(module) -> list[str]:
    """What to say of a module that is in no series. Under 0.5 nothing: ISO 54 is for general and heavy engineering, and a watch's 0.2 was told to become 0.5 (2027-01-02)."""
    mm = 1000 * module
    if mm < min(ISO_54) - 1e-9 or any(abs(mm - item) < 1e-9 for item in ISO_54):
        return []
    return [f'Module {mm:g} is not in ISO 54: the nearest standard one is {min(ISO_54, key=lambda item: abs(item - mm)):g}']


def involute(angle):
    return math.tan(angle) - angle


def sizes(module, teeth, pressure, shift=0.0, play=0.0):
    """The circles of a gear (radii in metres) and half the angle one tooth takes on the pitch circle."""
    if not 6 <= teeth <= 400:
        raise ValueError('A gear has 6 to 400 teeth')
    if module <= 0:
        raise ValueError('The module is above 0')
    pitch = module * teeth / 2
    half = (math.pi * module / 2 + 2 * shift * module * math.tan(pressure) - play / 2) / 2 / pitch
    return {'pitch': pitch, 'base': pitch * math.cos(pressure), 'tip': pitch + (1 + shift) * module, 'root': pitch - (1.25 - shift) * module, 'half': half}


def half_angle(circles, pressure, radius):
    """Half the angle a tooth takes at a radius on its flank."""
    return circles['half'] + involute(pressure) - involute(math.acos(min(1.0, circles['base'] / radius)))


def least_shift(teeth, pressure):
    """The least profile shift that keeps the cutter from cutting the tooth's foot away."""
    return 1 - teeth * math.sin(pressure) ** 2 / 2


def gear_outline(module, z, pressure, shift, play, turn=0.0):
    """(the wire of a gear's outline in the XY plane with the middle of a tooth at the angle `turn`, its root radius)."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire
    from OCP.GC import GC_MakeArcOfCircle
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_surfaces_curves import interpolation_geometry
    circles = sizes(module, z, pressure, shift, play)
    foot, tip, root = max(circles['base'], circles['root']), circles['tip'], circles['root']
    if foot - root < 0.12 * module:      # about 40 teeth: the straight piece under the base circle would be too short to build on, the flank takes it in
        foot = root
    if half_angle(circles, pressure, tip) <= 0:
        raise ValueError('The teeth come to a point before their tip: take a smaller profile shift or more teeth')
    flank = [(radius, half_angle(circles, pressure, radius)) for radius in (foot + (tip - foot) * (i / 8) ** 1.5 for i in range(9))]
    at = lambda radius, angle: (radius * math.cos(angle), radius * math.sin(angle), 0.0)
    edge = lambda points: BRepBuilderAPI_MakeEdge(interpolation_geometry(tuple(points))).Edge()
    arc = lambda radius, a, b: BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(gp_Pnt(*at(radius, a)), gp_Pnt(*at(radius, (a + b) / 2)), gp_Pnt(*at(radius, b))).Value()).Edge()
    line = lambda p, q: BRepBuilderAPI_MakeEdge(gp_Pnt(*p), gp_Pnt(*q)).Edge()
    wire, step = BRepBuilderAPI_MakeWire(), 2 * math.pi / z
    below = foot - root > 1e-9
    low = flank[0][1]
    for tooth in range(z):
        middle = turn + tooth * step
        pieces = [line(at(root, middle - low), at(foot, middle - low))] if below else []
        pieces.append(edge(at(radius, middle - angle) for radius, angle in flank))
        pieces.append(arc(tip, middle - flank[-1][1], middle + flank[-1][1]))
        pieces.append(edge(at(radius, middle + angle) for radius, angle in reversed(flank)))
        pieces += [line(at(foot, middle + low), at(root, middle + low))] if below else []
        pieces.append(arc(root, middle + low, middle + step - low))
        for piece in pieces:
            wire.Add(piece)
    if not wire.IsDone():
        raise ValueError('The outline of the gear does not close')
    return wire.Wire(), root


def make_gear(s):
    """Build op spur_gear, along +Z of its own frame, then placed on its axis and X direction."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_Transform
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakePrism
    from OCP.gp import gp_Ax2, gp_Ax3, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _single_solid
    wire, root = gear_outline(s['module'], s['teeth'], s['pressure'], s['shift'], s['play'])
    shape = BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(wire, True).Face(), gp_Vec(0, 0, s['width'])).Shape()
    if s['bore']:
        if s['bore'] >= 2 * root:
            raise ValueError('The bore is wider than the root circle of the gear')
        shape = _boolean_shape('difference', shape, BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0, 0, -0.001), gp_Dir(0, 0, 1)), s['bore'] / 2, s['width'] + 0.002).Shape())
    place = gp_Trsf()
    place.SetTransformation(gp_Ax3(gp_Pnt(*s['origin']), gp_Dir(*s['axis']), gp_Dir(*s['along'])), gp_Ax3())
    return _single_solid(BRepBuilderAPI_Transform(shape, place, True).Shape(), 'Gear')


def _values(raw):
    from mtstudio.kernel.geometry_kernel import _num
    module = _num(raw.get('gearModule'), 'gearModule', positive=True)
    pressure = _num(raw.get('pressureAngle') or math.radians(20), 'pressureAngle')
    if not math.radians(10) <= pressure <= math.radians(35):
        raise ValueError('The pressure angle is 10 to 35 degrees; ISO 53 gears have 20')
    return module, pressure, _num(raw.get('width') or 0.01, 'width', positive=True)


def _frame(raw):
    """(origin, unit axis, unit X direction) of a gear's axis line: the X direction is the world's X, or Y when the axis lies along X."""
    from mtstudio.kernel.geometry_kernel import _line
    start, end = _line(raw['axis'], 'axis')
    way = [b - a for a, b in zip(start, end)]
    size = math.hypot(*way)
    way = [c / size for c in way]
    helper = [1.0, 0.0, 0.0] if abs(way[0]) < 0.9 else [0.0, 1.0, 0.0]
    lean = sum(a * b for a, b in zip(helper, way))
    along = [a - lean * b for a, b in zip(helper, way)]
    size = math.hypot(*along)
    return list(start), way, [c / size for c in along]


def _turned(along, way, angle):
    """A direction square to `way` turned about it."""
    side = [way[1] * along[2] - way[2] * along[1], way[2] * along[0] - way[0] * along[2], way[0] * along[1] - way[1] * along[0]]
    return [math.cos(angle) * a + math.sin(angle) * b for a, b in zip(along, side)]


def tip_width(circles, pressure) -> float:
    """How wide a tooth is at its tip, in metres; 0 or less when it comes to a point."""
    return 2 * circles['tip'] * half_angle(circles, pressure, circles['tip'])


def _gear(module, teeth, pressure, shift, play, width, bore, origin, way, along, material):
    from mtstudio.kernel.geometry_kernel import native_solid, op_assign_material
    circles = sizes(module, teeth, pressure, shift, play)
    if circles['root'] <= 0:
        raise ValueError('The gear has no body: take more teeth')
    solid = native_solid({'op': 'spur_gear', 'module': module, 'teeth': teeth, 'pressure': pressure, 'shift': shift, 'play': play, 'width': width, 'bore': bore, 'origin': origin,
                          'axis': way, 'along': along})
    mm = 1000 * module
    solid['properties'] = {'Description': f'Spur gear, module {mm:g}, {teeth} teeth', 'Module': f'{mm:g} mm', 'Teeth': str(teeth), 'Pressure angle': f'{math.degrees(pressure):g} deg',
                           'Pitch diameter': f'{2000 * circles["pitch"]:g} mm', 'Tip diameter': f'{2000 * circles["tip"]:g} mm',
                           **({'Profile shift': f'{shift:g}'} if shift else {})}
    said = []
    if shift < least_shift(teeth, pressure) - 1e-9:
        said.append(f'A gear with {teeth} teeth is cut away at the foot of its teeth: give a profile shift of {least_shift(teeth, pressure):.2f} or more, or take more teeth. '
                    f'A shifted gear stands further from its partner, up to {mm * least_shift(teeth, pressure):.3g} mm here: move one of the two as well, or they jam (GearPair gives the distance)')
    said += module_words(module)
    tip = tip_width(circles, pressure)
    if tip < 0.2 * module:
        said.append(f'The teeth end {1000 * tip:.3g} mm wide at the tip, under a fifth of the module: they wear or break there. Take less profile shift, or more teeth')
    solid = op_assign_material({'solid': solid, 'material': str(material or 'Steel')})
    return {**solid, 'warnings': said} if said else solid


def op_spur_gear(raw):
    """One spur gear on an axis line: its first face on the start, the width along it."""
    module, pressure, width = _values(raw)
    origin, way, along = _frame(raw)
    teeth, shift = int(raw.get('teeth') or 20), float(raw.get('shift') or 0.0)
    return _gear(module, teeth, pressure, shift, float(raw.get('backlash') or 0.0), width, float(raw.get('bore') or 0.0), origin, way, _turned(along, way, float(raw.get('angle') or 0.0)),
                 raw.get('material'))


def working_distance(module, teeth, shifts, pressure):
    """The centre distance at which two gears mesh without play: half the sum of the teeth times the module, longer when the profiles are shifted."""
    total, shift = sum(teeth), sum(shifts)
    plain = module * total / 2
    if abs(shift) < 1e-12:
        return plain
    target = involute(pressure) + 2 * shift * math.tan(pressure) / total
    angle = pressure
    for _ in range(50):      # Newton on inv(a) = target; its slope is tan(a)^2
        angle -= (involute(angle) - target) / math.tan(angle) ** 2
    return plain * math.cos(pressure) / math.cos(angle)


def op_gear_pair(raw):
    """Two spur gears that mesh: the first on the axis line, the second beside it `toward` degrees round from the first one's X direction, at the distance
    that closes the play. `angle` turns the first; the second turns the other way by the ratio of the teeth."""
    module, pressure, width = _values(raw)
    origin, way, along = _frame(raw)
    teeth = (int(raw.get('teeth1') or 20), int(raw.get('teeth2') or 40))
    shifts = (float(raw.get('shift1') or 0.0), float(raw.get('shift2') or 0.0))
    play, angle = float(raw.get('backlash') or 0.0), float(raw.get('angle') or 0.0)
    distance = working_distance(module, teeth, shifts, pressure)
    side = _turned(along, way, float(raw.get('toward') or 0.0))
    centre = [p + distance * c for p, c in zip(origin, side)]
    ratio = teeth[0] / teeth[1]
    # the second looks back at the first with the middle of a gap where the first has the middle of a tooth; from there both turn together
    back = _turned(side, way, math.pi + math.pi / teeth[1] - ratio * (angle - float(raw.get('toward') or 0.0)))
    first = _gear(module, teeth[0], pressure, shifts[0], play, width, float(raw.get('bore1') or 0.0), origin, way, _turned(along, way, angle), raw.get('material'))
    second = _gear(module, teeth[1], pressure, shifts[1], play, width, float(raw.get('bore2') or 0.0), centre, way, back, raw.get('material'))
    if sum(shifts) > 1e-12:
        short = module * (2 + sum(shifts)) + module * sum(teeth) / 2 - distance      # how far the two whole depths reach into each other
        left = 0.25 * module - (short - 2 * module)
        if left < 0.1 * module:
            first = {**first, 'warnings': [*(first.get('warnings') or []), f'The tips have only {1000 * left:.2f} mm left to the other gear\'s foot: cut the tips down or use less profile shift']}
    return {'gears': [first, second], 'distance': distance, 'ratio': -ratio, 'driven': -ratio * angle}


def make_rack(s):
    """Build op gear_rack: teeth up along `out`, running along `along`, the middle of the first tooth on the origin, the pitch line through it."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon, BRepBuilderAPI_Transform
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.gp import gp_Ax3, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
    from mtstudio.kernel.geometry_kernel import _single_solid
    m, lean, pitch = s['module'], math.tan(s['pressure']), math.pi * s['module']
    thick = pitch / 2 - s['play'] / 2
    wide = lambda height: thick / 2 - height * lean
    points = []
    for tooth in range(s['teeth']):
        middle = tooth * pitch
        points += [(middle - wide(-1.25 * m), -1.25 * m), (middle - wide(m), m), (middle + wide(m), m), (middle + wide(-1.25 * m), -1.25 * m)]
    ends = (-pitch / 2, (s['teeth'] - 0.5) * pitch)
    outline = [(ends[0], -1.25 * m), *points, (ends[1], -1.25 * m), (ends[1], -1.25 * m - s['back']), (ends[0], -1.25 * m - s['back'])]
    wire = BRepBuilderAPI_MakePolygon()
    for x, y in outline:
        wire.Add(gp_Pnt(x, y, 0))
    wire.Close()
    shape = BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(wire.Wire(), True).Face(), gp_Vec(0, 0, s['width'])).Shape()
    place = gp_Trsf()
    place.SetTransformation(gp_Ax3(gp_Pnt(*s['origin']), gp_Dir(*s['axis']), gp_Dir(*s['along'])), gp_Ax3())
    return _single_solid(BRepBuilderAPI_Transform(shape, place, True).Shape(), 'Rack')


def op_gear_rack(raw):
    """A rack that a spur gear of the same module runs on: the axis line is the gear's width direction (its start on the pitch line at the first tooth)."""
    from mtstudio.kernel.geometry_kernel import native_solid, op_assign_material
    module, pressure, width = _values(raw)
    origin, way, along = _frame(raw)
    teeth, back = int(raw.get('teeth') or 10), float(raw.get('back') or 0.0) or 2 * module
    if not 2 <= teeth <= 500:
        raise ValueError('A rack has 2 to 500 teeth')
    solid = native_solid({'op': 'gear_rack', 'module': module, 'teeth': teeth, 'pressure': pressure, 'play': float(raw.get('backlash') or 0.0), 'back': back, 'width': width,
                          'origin': origin, 'axis': way, 'along': _turned(along, way, float(raw.get('angle') or 0.0))})
    solid['properties'] = {'Description': f'Rack, module {1000 * module:g}, {teeth} teeth', 'Module': f'{1000 * module:g} mm', 'Teeth': str(teeth), 'Pressure angle': f'{math.degrees(pressure):g} deg'}
    return op_assign_material({'solid': solid, 'material': str(raw.get('material') or 'Steel')})
