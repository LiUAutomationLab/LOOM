"""Pulleys and sprockets (gap audit 2026-12-13, TR-094, TR-095): V grooves of ISO 4183, pulleys for toothed belts by their number of teeth, flat pulleys, and
sprockets with the tooth gap of ISO 606. The tables are with the belts, in geometry_belts.py."""
from __future__ import annotations

import math

from mtstudio.kernel.geometry_belts import CHAINS, MM, TOOTHED, V_BELTS, V_LEAST, V_STEEP, chain_radius


def made(raw, spec, properties, said):
    """The build spec placed on the axis line and turned by `angle`, with its properties, material and warnings."""
    from mtstudio.kernel.geometry_gears import _frame, _turned
    from mtstudio.kernel.geometry_kernel import native_solid, op_assign_material
    origin, way, along = _frame(raw)
    solid = native_solid({**spec, 'origin': origin, 'axis': way, 'along': _turned(along, way, float(raw.get('angle') or 0.0))})
    solid['properties'] = properties
    solid = op_assign_material({'solid': solid, 'material': str(raw.get('material') or 'Steel')})
    return {**solid, 'warnings': said} if said else solid


def placed(shape, s, name):
    """A shape built along +Z, put where the spec says."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.gp import gp_Ax3, gp_Dir, gp_Pnt, gp_Trsf
    from mtstudio.kernel.geometry_kernel import _single_solid
    place = gp_Trsf()
    place.SetTransformation(gp_Ax3(gp_Pnt(*s['origin']), gp_Dir(*s['axis']), gp_Dir(*s['along'])), gp_Ax3())
    return _single_solid(BRepBuilderAPI_Transform(shape, place, True).Shape(), name)


def bored(raw, root):
    """The bore in metres, refused when it is not smaller than `root` (a radius in mm)."""
    bore = float(raw.get('bore') or 0.0)
    if bore < 0 or MM * bore >= 2 * root - 1e-3:
        raise ValueError(f'The bore has to be smaller than {2 * root:.4g} mm here')
    return bore


def op_pulley(raw):
    """A pulley on an axis line, its first side on the start: V groove by datum diameter, toothed belt by number of teeth, flat by diameter."""
    from mtstudio.kernel.geometry_kernel import _num
    kind, width, said = str(raw.get('kind') or 'SPZ'), MM * float(raw.get('width') or 0.0), []
    if kind in V_BELTS:
        datum, _, _, rim, deep, side = V_BELTS[kind]
        diameter = MM * _num(raw.get('diameter') or 0.1, 'diameter', positive=True)
        if diameter < V_LEAST[kind] - 1e-9:
            said.append(f'{kind} belts need a datum diameter of {V_LEAST[kind]} mm or more (ISO 4183), and this pulley has {diameter:g}')
        lean = math.tan(math.radians(17 if diameter <= V_STEEP[kind] else 19))
        outside, wide = diameter / 2 + rim, width or 2 * side
        mouth, foot = datum / 2 + rim * lean, datum / 2 - (deep - rim) * lean
        if wide < 2 * mouth + 1:
            raise ValueError(f'A {kind} groove is {2 * mouth:.1f} mm wide: give a width of {2 * side:g} mm (ISO 4183)')
        outline = [(0, outside), (wide / 2 - mouth, outside), (wide / 2 - foot, outside - deep), (wide / 2 + foot, outside - deep), (wide / 2 + mouth, outside), (wide, outside)]
        root, words = outside - deep, {'Description': f'V pulley {kind}, datum diameter {diameter:g} mm', 'Datum diameter': f'{diameter:g} mm', 'Standard': 'ISO 4183'}
    elif kind in TOOTHED:
        teeth, (pitch, _, tooth, line) = int(raw.get('teeth') or 20), TOOTHED[kind]
        if not 10 <= teeth <= 300:
            raise ValueError('A toothed pulley has 10 to 300 teeth')
        outside, wide = teeth * pitch / math.pi / 2 - line, width or 16
        outline, root = [(0, outside), (wide, outside)], outside - tooth
        words = {'Description': f'Toothed pulley {kind}, {teeth} teeth', 'Teeth': str(teeth), 'Pitch diameter': f'{teeth * pitch / math.pi:.2f} mm', 'Drawn': 'without its teeth', 'Standard': 'DIN 7721'}
    elif kind == 'flat':
        outside, wide = MM * _num(raw.get('diameter') or 0.1, 'diameter', positive=True) / 2, width or 25
        outline, root, words = [(0, outside), (wide, outside)], outside, {'Description': f'Flat pulley {2 * outside:g} mm'}
    else:
        raise ValueError(f'kind is flat, {", ".join((*V_BELTS, *TOOTHED))}; a chain runs on a sprocket')
    return made(raw, {'op': 'turned_part', 'outline': [[a / MM, r / MM] for a, r in outline], 'bore': bored(raw, root), 'name': 'Pulley'}, {**words, 'Belt': kind}, said)


def make_turned(s):
    """Build op turned_part: an outline [(along, radius)] turned round the axis, with a bore."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeRevol
    from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt
    inner = s['bore'] / 2
    wire = BRepBuilderAPI_MakePolygon()
    for along, radius in [(s['outline'][0][0], inner), *map(tuple, s['outline']), (s['outline'][-1][0], inner)]:
        wire.Add(gp_Pnt(radius, 0, along))
    wire.Close()
    shape = BRepPrimAPI_MakeRevol(BRepBuilderAPI_MakeFace(wire.Wire(), True).Face(), gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1))).Shape()
    return placed(shape, s, s.get('name') or 'Part')


def sprocket_sizes(chain, teeth):
    """The circles of an ISO 606 sprocket in mm: pitch, tip (the middle of the range), root diameter, and the tooth's width."""
    pitch, roller, inner, *_ = CHAINS[chain]
    d = 2 * chain_radius(pitch, teeth)
    tip = (d + pitch * (1 - 1.6 / teeth) - roller + d + 1.25 * pitch - roller) / 2
    return {'pitch': d, 'tip': tip, 'root': d - 2 * 0.505 * roller, 'width': (0.93 if pitch <= 12.7 else 0.95) * inner}


def op_sprocket(raw):
    """A sprocket for a roller chain by its number: the tooth gap of ISO 606, the middle of a gap along the X direction at angle 0."""
    chain, teeth = str(raw.get('chain') or '08B'), int(raw.get('teeth') or 17)
    if chain not in CHAINS:
        raise ValueError(f'chain is one of {", ".join(CHAINS)} (ISO 606)')
    if not 9 <= teeth <= 150:
        raise ValueError('A sprocket has 9 to 150 teeth (ISO 606)')
    row = sprocket_sizes(chain, teeth)
    said = [f'{teeth} teeth run roughly: 17 or more run smoothly'] if teeth < 17 else []
    return made(raw, {'op': 'chain_sprocket', 'chain': chain, 'teeth': teeth, 'bore': bored(raw, row['root'] / 2)},
                {'Description': f'Sprocket {chain}-1, {teeth} teeth', 'Chain': chain, 'Teeth': str(teeth), 'Pitch diameter': f'{row["pitch"]:.2f} mm',
                 'Tip diameter': f'{row["tip"]:.2f} mm', 'Standard': 'ISO 606'}, said)


def make_sprocket(s):
    """Build op chain_sprocket. A gap is the roller's seat (0.505 d1), then on both sides a flank that bends away (0.12 d1 (z + 2)), up to the tip circle."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.GC import GC_MakeArcOfCircle
    from OCP.gp import gp_Pnt, gp_Vec
    from mtstudio.kernel.geometry_family_shapes import _cut, _rod
    z, roller = s['teeth'], CHAINS[s['chain']][1]
    sizes = sprocket_sizes(s['chain'], z)
    pitch, tip, seat, flank = sizes['pitch'] / 2, sizes['tip'] / 2, 0.505 * roller, 0.12 * roller * (z + 2)
    half = math.radians(140 - 90 / z) / 2
    # one side of the gap whose roller sits at (pitch, 0): the seat ends at `end`, the middle of the flank's arc lies straight on from it
    ray = (-math.cos(half), math.sin(half))
    end = (pitch + seat * ray[0], seat * ray[1])
    centre = (pitch + (seat + flank) * ray[0], (seat + flank) * ray[1])
    reach = math.hypot(*centre)
    bend = (reach ** 2 + tip ** 2 - flank ** 2) / (2 * reach * tip)
    top = math.atan2(centre[1], centre[0]) - math.acos(bend) if abs(bend) <= 1 else 0.0      # where the flank meets the tip circle
    if not 0 < top < math.pi / z:
        raise ValueError(f'A {s["chain"]} sprocket with {z} teeth has no tooth left at its tip')
    corner = (tip * math.cos(top), tip * math.sin(top))
    middle = [a + b - 2 * c for a, b, c in zip(end, corner, centre)]
    size = math.hypot(*middle)
    middle = [c + flank * m / size for c, m in zip(centre, middle)]
    step, crest = 2 * math.pi / z, lambda a: (tip * math.cos(a), tip * math.sin(a))
    wire = BRepBuilderAPI_MakeWire()
    for gap in range(z):
        cos, sin = math.cos(gap * step) / MM, math.sin(gap * step) / MM

        def arc(*points):
            return BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(*[gp_Pnt(x * cos - y * sin, x * sin + y * cos, 0) for x, y in points]).Value()).Edge()
        other = lambda p: (p[0], -p[1])
        for piece in (arc(other(corner), other(middle), other(end)), arc(other(end), (pitch - seat, 0), end), arc(end, middle, corner), arc(corner, crest(step / 2), crest(step - top))):
            wire.Add(piece)
    if not wire.IsDone():
        raise ValueError('The outline of the sprocket does not close')
    shape = BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(wire.Wire(), True).Face(), gp_Vec(0, 0, sizes['width'] / MM)).Shape()
    if s['bore']:
        shape = _cut(shape, _rod(s['bore'] / 2, -0.001, sizes['width'] / MM + 0.001))
    return placed(shape, s, 'Sprocket')
