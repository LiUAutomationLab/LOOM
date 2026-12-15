"""Work package P13: standard parts beyond the ISO fasteners (SolidCraft's Standard Parts library families): parallel dowel pins (ISO 2338) and deep
groove ball bearings (ISO 15, series 60 and 62, the simplified envelope a CAD library places: inner and outer ring as one annulus of bore d,
outside D and width B). Each part is built along an axis line from its start and carries Part number, Description and Standard properties, so it is
listed in the bill of materials like the fasteners.
"""
from __future__ import annotations

import math

# ISO 2338 parallel pins, m6 tolerance: nominal diameter -> (chamfer c mm, the standard lengths mm)
DOWEL_PINS = {
    '2': (0.35, (6, 8, 10, 12, 16, 20)), '3': (0.5, (8, 10, 12, 16, 20, 24, 30)), '4': (0.63, (8, 10, 12, 16, 20, 24, 30, 40)),
    '5': (0.8, (10, 12, 16, 20, 24, 30, 40, 50)), '6': (1.2, (12, 16, 20, 24, 30, 40, 50, 60)), '8': (1.6, (16, 20, 24, 30, 40, 50, 60, 80)),
    '10': (2.0, (20, 24, 30, 40, 50, 60, 80, 100)), '12': (2.5, (24, 30, 40, 50, 60, 80, 100)), '16': (3.0, (30, 40, 50, 60, 80, 100)),
}
# ISO 15 deep groove ball bearings: designation -> (bore d, outside D, width B) mm
BEARINGS = {
    '6000': (10, 26, 8), '6001': (12, 28, 8), '6002': (15, 32, 9), '6003': (17, 35, 10), '6004': (20, 42, 12), '6005': (25, 47, 12), '6006': (30, 55, 13),
    '6007': (35, 62, 14), '6008': (40, 68, 15), '6009': (45, 75, 16), '6010': (50, 80, 16),
    '6200': (10, 30, 9), '6201': (12, 32, 10), '6202': (15, 35, 11), '6203': (17, 40, 12), '6204': (20, 47, 14), '6205': (25, 52, 15), '6206': (30, 62, 16),
    '6207': (35, 72, 17), '6208': (40, 80, 18), '6209': (45, 85, 19), '6210': (50, 90, 20),
}
# Basic assembly dimensions in mm (not manufacturing tolerances): coarse pitch, width across flats, head height, nut height.
# GOST 7798-70 table 1 and GOST 5915-70 main table (amended editions, main series).
GOST_HEX = {'M6': (1, 10, 4, 5.2), 'M8': (1.25, 13, 5.3, 6.8), 'M10': (1.5, 16, 6.4, 8.4), 'M12': (1.75, 18, 7.5, 10.8)}
FAMILIES = ('dowel pin', 'ball bearing', 'gost 7798-70 hex bolt', 'gost 5915-70 hex nut')      # more in geometry_standard_families


def _rings(spec):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    frame = gp_Ax2(gp_Pnt(*spec['origin']), gp_Dir(*spec['axis']))
    outer = BRepPrimAPI_MakeCylinder(frame, spec['outer'], spec['length']).Shape()
    if not spec.get('inner'):
        return outer
    return BRepAlgoAPI_Cut(outer, BRepPrimAPI_MakeCylinder(frame, spec['inner'], spec['length']).Shape()).Shape()


def make_part(spec):
    """Build op p13_standard_part: a pin (outer only) or a bearing envelope (outer less inner), along the axis from origin."""
    if 'flats' in spec:
        from mtstudio.kernel.geometry_hardware import _cylinder, _hex_prism
        from mtstudio.kernel.geometry_kernel import _boolean_shape
        origin, axis, h = spec['origin'], spec['axis'], spec['height']
        if spec['bolt']:
            head = _hex_prism(origin, axis, -h, 0, spec['flats'])
            return _boolean_shape('union', head, _cylinder(origin, axis, 0, spec['length'], spec['radius']))
        nut = _hex_prism(origin, axis, 0, h, spec['flats'])
        return _boolean_shape('difference', nut, _cylinder(origin, axis, -0.001, h + 0.001, spec['radius']))
    shape = _rings(spec)
    chamfer = spec.get('chamfer') or 0.0
    if chamfer > 0:
        from OCP.BRepAdaptor import BRepAdaptor_Curve
        from OCP.BRepFilletAPI import BRepFilletAPI_MakeChamfer
        from OCP.GeomAbs import GeomAbs_Circle
        from mtstudio.kernel.geometry_kernel import _unique_edges
        maker = BRepFilletAPI_MakeChamfer(shape)
        for edge in _unique_edges(shape):
            if BRepAdaptor_Curve(edge).GetType() == GeomAbs_Circle:
                maker.Add(chamfer, edge)
        maker.Build()
        if maker.IsDone():
            shape = maker.Shape()
    return shape


def standard_part(raw):
    from mtstudio.kernel.geometry_kernel import _line, _num, native_solid, op_assign_material
    family = str(raw.get('family') or 'dowel pin').strip().lower()
    from mtstudio.kernel import geometry_standard_families as more
    if family in more.FAMILIES:
        return more.family_part(raw, family)
    if family not in FAMILIES:
        raise ValueError(f"family must be one of: {', '.join((*FAMILIES, *more.FAMILIES))}")
    size = str(raw.get('size') or '').strip().upper().lstrip('D')
    start, end = _line(raw['axis'], 'axis')
    along = [b - a for a, b in zip(start, end)]
    norm = math.sqrt(sum(c * c for c in along))
    axis = [c / norm for c in along]
    if family == 'dowel pin':
        if size not in DOWEL_PINS:
            raise ValueError(f"A dowel pin (ISO 2338) is one of the diameters {', '.join(DOWEL_PINS)} mm (got {raw.get('size')!r})")
        chamfer, lengths = DOWEL_PINS[size]
        length = _num(raw.get('length', 0.0), 'length', nonnegative=True) * 1000
        if not any(abs(length - item) < 1e-6 for item in lengths):
            raise ValueError(f"ISO 2338 makes a {size} mm pin {', '.join(str(item) for item in lengths)} mm long (got {length:g} mm)")
        spec = {'op': 'p13_standard_part', 'origin': list(start), 'axis': axis, 'outer': float(size) / 2000, 'inner': 0.0, 'length': length / 1000,
                'chamfer': chamfer / 1000}
        properties = {'Part number': f'ISO 2338 {size} m6 x {length:g}', 'Description': f'Parallel pin {size} x {length:g} mm', 'Standard': 'ISO 2338'}
    elif family == 'ball bearing':
        if size not in BEARINGS:
            raise ValueError(f"A deep groove ball bearing is one of {', '.join(BEARINGS)} (got {raw.get('size')!r})")
        from mtstudio.kernel.bearing_ratings import rating_properties
        d, outside, width = BEARINGS[size]
        spec = {'op': 'p13_standard_part', 'origin': list(start), 'axis': axis, 'outer': outside / 2000, 'inner': d / 2000, 'length': width / 1000, 'chamfer': 0.0}
        detail = str(raw.get('detail') or 'balls').strip().lower()
        if detail not in ('balls', 'envelope'):
            raise ValueError('detail is balls (two rings and the balls) or envelope (one solid ring)')
        if detail == 'balls':      # two rings and balls: the mass and the shoulders are right (audit TR-086)
            spec = {'op': 'ball_bearing', 'row': [d, outside, width], 'origin': list(start), 'axis': axis}
        properties = {'Part number': f'{size}', 'Description': f'Deep groove ball bearing {d} x {outside} x {width} mm', 'Standard': 'ISO 15', **rating_properties(size)}
    else:
        size = 'M' + size.removeprefix('M')
        if size not in GOST_HEX:
            raise ValueError(f"GOST hex fastener sizes: {', '.join(GOST_HEX)}")
        pitch, flats, head, nut = GOST_HEX[size]
        bolt = family.endswith('bolt')
        diameter = int(size[1:])
        length = _num(raw['length'], 'length', positive=True) if bolt else 0
        standard = 'GOST 7798-70' if bolt else 'GOST 5915-70'
        number = f'{standard} {size}' + (f' x {length * 1000:g}' if bolt else '')
        spec = {'op': 'p13_standard_part', 'origin': list(start), 'axis': axis, 'bolt': bolt, 'flats': flats / 1000,
                'height': (head if bolt else nut) / 1000, 'length': length, 'radius': (diameter if bolt else diameter - 1.082532 * pitch) / 2000}
        properties = {'Part number': number, 'Standard': standard, 'Thread': f'{size} x {pitch:g}', 'Description': 'Hex bolt (simplified)' if bolt else 'Hex nut (simplified)'}
    solid = native_solid(spec)
    solid['properties'] = properties
    material = str(raw.get('material') or 'Steel').strip()
    return op_assign_material({'solid': solid, 'material': material}) if material else solid
