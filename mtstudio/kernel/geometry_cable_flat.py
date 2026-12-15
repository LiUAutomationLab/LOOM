"""Flat things along a cable route (gap audit 2026-12-13): a tray or duct the cables lie in, with how full it is (TR-130), and a ribbon cable (TR-129)."""
from __future__ import annotations

import math

from mtstudio.kernel.geometry_model_options import _add, _cross, _dot, _mul, _sub, _unit

MM = 1000.0


def _way_up(points, up, what):
    """The start frame of a section along a route: (out to the side, up), both square to the first leg."""
    for a, b in zip(points, points[1:]):
        if abs(_dot(_unit(_sub(b, a)), up)) > 0.99:
            raise ValueError(f'{what}: the route runs along the way that is up, so it has no sides there. Give another direction for up')
    first = _unit(_sub(points[1], points[0]))
    side = _unit(_cross(first, up))
    return side, _cross(side, first)


def make_flat_run(s):
    """Build op flat_run: a section (corners as sideways, up) swept along a route with its up side kept up; the corners of the route are mitred."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakePolygon, BRepBuilderAPI_RightCorner
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipeShell
    from OCP.gp import gp_Dir, gp_Pnt
    from mtstudio.kernel.geometry_construct import curve_wire
    from mtstudio.kernel.geometry_kernel import _single_solid
    polygon = BRepBuilderAPI_MakePolygon()
    for across, high in s['section']:
        polygon.Add(gp_Pnt(*_add(s['route']['points'][0]['coordinates'], _add(_mul(across, s['side']), _mul(high, s['top'])))))
    polygon.Close()
    sweep = BRepOffsetAPI_MakePipeShell(curve_wire(s['route']))
    sweep.SetMode(gp_Dir(*s['up']))
    sweep.SetTransitionMode(BRepBuilderAPI_RightCorner)
    sweep.Add(polygon.Wire())
    sweep.Build()
    if not sweep.IsDone() or not sweep.MakeSolid():
        raise ValueError(f"{s['what']}: it could not be made along this route. Use a larger bend radius")
    return _single_solid(sweep.Shape(), s['what'])


def _flat(route, section, up, what):
    from mtstudio.kernel.geometry_kernel import native_solid
    from mtstudio.kernel.geometry_pipes import _curve_points
    from mtstudio.kernel.geometry_tube import layout
    points = _curve_points(route)
    side, top = _way_up(points, up, what)
    kept = {'kind': 'polyline', 'points': [{'coordinates': list(p)} for p in points]}
    length, bends = sum(math.dist(a, b) for a, b in zip(points, points[1:])), []
    if str(route.get('kind')) == 'rounded polyline' and route.get('radius'):
        kept = {'kind': 'rounded polyline', 'points': kept['points'], 'radius': route['radius']}
        pieces, bends, _ = layout(points, route['radius'])
        length = sum(math.dist(p[1], p[2]) for p in pieces if p[0] == 'line') + sum(b['radius'] * b['angle'] for b in bends)
    try:
        solid = native_solid({'op': 'flat_run', 'route': kept, 'section': section, 'side': side, 'top': top, 'up': list(up), 'what': what})
    except ValueError as error:
        if 'valid solid' not in str(error):
            raise
        raise ValueError(f'{what}: it folds over itself on this route. Make the legs of the route longer, or make it narrower') from error
    area = abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(section, section[1:] + section[:1]))) / 2
    if not 0.5 < solid['volume'] / (area * length) < 1.5:
        raise ValueError(f'{what}: it folds over itself on this route. Use a larger bend radius or a narrower one')
    return solid, points, length


def _up(raw, what):
    from mtstudio.kernel.geometry_kernel import _num
    way = [_num(raw.get(key) or 0.0, key) for key in ('upX', 'upY', 'upZ')]
    if not any(way):
        raise ValueError(f'{what}: the direction that is up can not be 0, 0, 0')
    return _unit(way)


def op_cable_tray(raw):
    from mtstudio.kernel.geometry_kernel import _num, op_assign_material
    from mtstudio.kernel.geometry_specs import optional_pack
    width, height, wall = (_num(raw[key], key, positive=True) for key in ('width', 'height', 'wall'))
    most = _num(raw.get('maxFill') or 0.0, 'maxFill', nonnegative=True)
    half = width / 2
    if str(raw.get('kind') or 'tray').strip().lower() not in ('tray', 'duct'):
        raise ValueError('kind must be tray or duct')
    duct = str(raw.get('kind') or 'tray').strip().lower() == 'duct'
    up, route = _up(raw, 'Cable tray'), raw['route']
    # the route is the middle of the inside floor: the cables lie on it
    section = [(-half - wall, -wall), (half + wall, -wall), (half + wall, height), (half, height), (half, 0.0), (-half, 0.0), (-half, height), (-half - wall, height)]
    tray, points, length = _flat(route, section, up, 'Cable tray')
    if duct:      # its cover lies on the walls
        from mtstudio.kernel.geometry_kernel import KERNEL
        cover, _, _ = _flat(route, [(-half - wall, height), (half + wall, height), (half + wall, height + wall), (-half - wall, height + wall)], up, 'Cable tray')
        joined = KERNEL['booleanUnion'][3]({'target': tray, 'tool': cover})
        tray = joined.get('solid', joined)
    used, count, biggest, pack = 0.0, 0, 0.0, optional_pack('cable_types.json')
    for cable in raw.get('cables') or []:
        run = cable.get('run') if isinstance(cable, dict) else None
        size = (run or {}).get('outsideDiameter') or (run or {}).get('diameter')
        if not size:
            raise ValueError('Cable tray: one of the cables is not a cable run or a harness. Type it in the list of cables instead')
        used, count, biggest = used + math.pi * size ** 2 / 4, count + 1, max(biggest, size)
    for row in raw.get('cableTypes') or []:
        name, _, number = (part.strip() for part in str(row).partition('|'))
        if name not in pack:
            raise ValueError(f'Cable tray: there is no cable type {name!r}. Use one of: {", ".join(pack)}')
        if number and not number.isdigit():
            raise ValueError(f'Cable tray: write how many as a whole number, for example "{name}|4"')
        size, many = pack[name]['outsideDiameter'] / MM, int(number or 1)
        used, count, biggest = used + many * math.pi * size ** 2 / 4, count + many, max(biggest, size)
    fill = used / (width * height)
    tray = op_assign_material({'solid': tray, 'material': str(raw.get('material') or 'Steel')})
    name = 'Cable duct' if duct else 'Cable tray'
    tray['properties'] = {'Description': f'{name} {width * MM:g} x {height * MM:g} mm', 'Cut length': f'{length * MM:.1f} mm', 'Cables': str(count), 'Fill': f'{fill * 100:.1f} %'}
    said = []
    if biggest > min(width, height):
        said.append(f'{name}: the thickest cable ({biggest * MM:g} mm) does not fit in it')
    if most and fill > most:
        said.append(f'{name}: it is {fill * 100:.1f} % full, over the {most * 100:g} % you set')
    elif fill > 1:
        said.append(f'{name}: the cables take more room ({fill * 100:.0f} %) than it has')
    if said:
        tray['warnings'] = said
    return {'solid': tray, 'fill': fill}


def op_ribbon_cable(raw):
    from mtstudio.kernel.geometry_kernel import _num, op_assign_material
    ways = int(raw.get('ways') or 0)
    if not 2 <= ways <= 200:
        raise ValueError('Ribbon cable: ways is the number of wires, from 2 to 200')
    pitch, thick = _num(raw['pitch'], 'pitch', positive=True), _num(raw['thickness'], 'thickness', positive=True)
    up, route = _up(raw, 'Ribbon cable'), raw['route']
    wide = ways * pitch
    section = [(-wide / 2, -thick / 2), (wide / 2, -thick / 2), (wide / 2, thick / 2), (-wide / 2, thick / 2)]
    solid, points, length = _flat(route, section, up, 'Ribbon cable')
    solid = op_assign_material({'solid': solid, 'material': str(raw.get('material') or 'PVC Rigid')})
    solid['color'] = str(raw.get('color') or '#9aa0a6')
    solid['properties'] = {'Description': f'Ribbon cable, {ways} ways, {pitch * MM:g} mm pitch', 'Cable length': f'{length * MM:.1f} mm'}
    sideways = [k for k in range(1, len(points) - 1) if abs(_dot(_unit_or_zero(_cross(_sub(points[k], points[k - 1]), _sub(points[k + 1], points[k]))), up)) > 0.1]
    if sideways:
        solid['warnings'] = [f"Ribbon cable: it turns sideways at corner {', '.join(map(str, sideways))}. A flat cable bends over its flat side only: fold it there, or turn the route"]
    return solid


def _unit_or_zero(a):
    size = math.sqrt(_dot(a, a))
    return [c / size for c in a] if size > 1e-15 else [0.0, 0.0, 0.0]
