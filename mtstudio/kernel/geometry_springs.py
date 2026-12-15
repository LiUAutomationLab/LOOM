"""Helical springs by their numbers (gap audit 2026-12-13, TR-096, TR-097, TR-098): compression springs with open, closed or ground ends, extension springs
with hooks, and torsion springs with legs.

The rate, load and stress are EN 13906-1 (compression), EN 13906-2 (extension) and EN 13906-3 (torsion).
Steel spring wire (EN 10270-1): shear modulus 81 500 MPa, elastic modulus 206 000 MPa. They are the spring's own numbers, not a check against its wire's
strength, which the app has no table for.
"""
from __future__ import annotations

import math

G, E = 81.5e9, 206e9
ENDS = ('closed and ground', 'closed', 'open')


def _frame(axis):
    start, end = axis
    way = [b - a for a, b in zip(start, end)]
    size = math.hypot(*way)
    return list(start), [c / size for c in way]


def _flat_at(solid, pick, what):
    from mtstudio.kernel.geometry_shaft_fits import _flat_face
    found = _flat_face(solid, pick)
    if not found:
        raise ValueError(f'Spring: click a flat face for its {what} end')
    return found


def _between_faces(raw, start, way):
    """(start, way, fitted length) when the two faces it stands between are clicked: the axis then starts on the first face and runs to the second."""
    first, second = raw.get('startAt') or [], raw.get('endAt') or []
    if not first and not second:
        return start, way, None
    if not first or not second or not raw.get('startSolid') or not raw.get('endSolid'):
        raise ValueError('Spring: click both faces it stands between, or neither and give its length')
    a, b = _flat_at(raw['startSolid'], first[0], 'first'), _flat_at(raw['endSolid'], second[0], 'second')
    if sum(x * y for x, y in zip(a['axis'], b['axis'])) > -0.9999:
        raise ValueError('Spring: the two faces do not face each other')
    gap = sum((q - p) * n for p, q, n in zip(a['foot'], b['foot'], a['axis']))
    if gap <= 1e-6:
        raise ValueError('Spring: there is no room between the two faces')
    return a['foot'], a['axis'], gap


def op_compression_spring(raw):
    """A round-wire compression spring of `wire`, mean `diameter`, `turns` active turns and free length `free`; drawn `length` long (0: free) or as long as
    the room between two clicked faces."""
    from mtstudio.kernel.geometry_kernel import _line, _num, native_solid, op_assign_material
    d, middle, free = (_num(raw.get(key), key, positive=True) for key in ('wire', 'diameter', 'free'))
    active = _num(raw.get('turns'), 'turns', positive=True)
    ends = str(raw.get('ends') or ENDS[0])
    if ends not in ENDS:
        raise ValueError(f'ends is one of {", ".join(ENDS)}')
    if not 3 <= middle / d <= 25:
        raise ValueError(f'A coiled spring has a mean diameter 4 to 20 times its wire; this one has {middle / d:.1f} times')
    if active < 2:
        raise ValueError('A compression spring has at least 2 active turns (EN 13906-1)')
    start, way = _frame(_line(raw['axis'], 'axis'))
    start, way, room = _between_faces(raw, start, way)
    length = room or float(raw.get('length') or 0.0) or free
    total = active + (0 if ends == 'open' else 2)
    solid_length = (total + (0 if ends == 'closed and ground' else 1)) * d      # EN 13906-1: wires on each other
    if solid_length >= free:
        raise ValueError(f'The spring is solid at {1000 * solid_length:.4g} mm, longer than its free length: give fewer turns, a thinner wire or a longer spring')
    if length > free + 1e-9:
        raise ValueError(f'The spring is {1000 * free:g} mm long when free and does not reach {1000 * length:.4g} mm')
    if length < solid_length - 1e-9:
        raise ValueError(f'The spring is solid at {1000 * solid_length:.4g} mm and does not go into {1000 * length:.4g} mm')
    rate = G * d ** 4 / (8 * middle ** 3 * active)
    load = rate * (free - length)
    solid = native_solid({'op': 'helix_spring', 'kind': 'compression', 'wire': d, 'diameter': middle, 'turns': active, 'ends': ends, 'length': length, 'left': raw.get('leftHand') is True,
                          'origin': start, 'axis': way})
    solid['properties'] = _words('Compression spring', d, middle, total, {'Free length': f'{1000 * free:g} mm', 'Solid length': f'{1000 * solid_length:.4g} mm', 'Ends': ends,
                                                                         'Spring rate': f'{rate / 1000:.4g} N/mm'})
    solid['properties'].update({'Fitted length': f'{1000 * length:.4g} mm', 'Load': f'{load:.4g} N', 'Shear stress': f'{_shear(load, d, middle) / 1e6:.4g} MPa'} if load > 1e-9 else {})
    slender = free / middle
    said = [f'The spring is {slender:.1f} times as long as it is wide: it can buckle without a rod or a tube round it'] if slender > 4 and ends != 'open' else []
    solid = op_assign_material({'solid': solid, 'material': str(raw.get('material') or 'Steel')})
    return {'solid': {**solid, 'warnings': said} if said else solid, 'rate': rate, 'load': load, 'length': length}


def _shear(load, d, middle):
    """The corrected shear stress: 8 F D / (pi d^3) times the factor k of EN 13906-1 for the curve of the wire."""
    w = middle / d
    return (w + 0.5) / (w - 0.75) * 8 * load * middle / (math.pi * d ** 3)


def _words(what, d, middle, total, more):
    return {'Part number': f'{what} {1000 * d:g} x {1000 * (middle + d):g} x {more.get("Free length", "").replace(" mm", "") or f"{total:g}"}'.strip(),
            'Description': f'{what}, wire {1000 * d:g} mm, outside {1000 * (middle + d):g} mm, {total:g} turns', 'Wire diameter': f'{1000 * d:g} mm', **more}


def op_extension_spring(raw):
    """A close-wound extension spring with a hook at each end; `free` is its length inside the hooks, `length` (0: free) the length it is pulled to."""
    from mtstudio.kernel.geometry_kernel import _line, _num, native_solid, op_assign_material
    d, middle = (_num(raw.get(key), key, positive=True) for key in ('wire', 'diameter'))
    turns = _num(raw.get('turns'), 'turns', positive=True)
    if not 3 <= middle / d <= 25:
        raise ValueError(f'A coiled spring has a mean diameter 4 to 20 times its wire; this one has {middle / d:.1f} times')
    start, way = _frame(_line(raw['axis'], 'axis'))
    free = turns * d * 1.02 + 2 * (middle - d) * 0.5 + middle - d      # the coil's body and, at each end, the hook's inside
    length = float(raw.get('length') or 0.0) or free
    if length < free - 1e-9:
        raise ValueError(f'The spring is {1000 * free:.4g} mm long inside its hooks and cannot be shorter')
    rate = G * d ** 4 / (8 * middle ** 3 * turns)
    load = rate * (length - free)
    solid = native_solid({'op': 'helix_spring', 'kind': 'extension', 'wire': d, 'diameter': middle, 'turns': turns, 'ends': 'hooks', 'length': length, 'free': free,
                          'left': raw.get('leftHand') is True, 'origin': start, 'axis': way})
    solid['properties'] = _words('Extension spring', d, middle, turns, {'Free length': f'{1000 * free:.4g} mm', 'Spring rate': f'{rate / 1000:.4g} N/mm'})
    solid['properties'].update({'Fitted length': f'{1000 * length:.4g} mm', 'Load': f'{load:.4g} N above the initial tension', 'Shear stress': f'{_shear(load, d, middle) / 1e6:.4g} MPa'}
                               if load > 1e-9 else {})
    return {'solid': op_assign_material({'solid': solid, 'material': str(raw.get('material') or 'Steel')}), 'rate': rate, 'load': load, 'length': length}


def op_torsion_spring(raw):
    """A torsion spring: close turns and two straight legs of length `leg`, standing off the coil. `turn` is how far it is wound up."""
    from mtstudio.kernel.geometry_kernel import _line, _num, native_solid, op_assign_material
    d, middle, leg = (_num(raw.get(key), key, positive=True) for key in ('wire', 'diameter', 'leg'))
    turns, turn = _num(raw.get('turns'), 'turns', positive=True), float(raw.get('turn') or 0.0)
    if not 3 <= middle / d <= 25:
        raise ValueError(f'A coiled spring has a mean diameter 4 to 20 times its wire; this one has {middle / d:.1f} times')
    start, way = _frame(_line(raw['axis'], 'axis'))
    wound = turns + turn / (2 * math.pi)      # winding up adds turns and takes width off
    now = middle * turns / wound
    rate = E * d ** 4 / (64 * middle * turns)      # N m per radian
    solid = native_solid({'op': 'helix_spring', 'kind': 'torsion', 'wire': d, 'diameter': now, 'turns': wound, 'ends': 'legs', 'leg': leg, 'left': raw.get('leftHand') is True,
                          'origin': start, 'axis': way, 'length': 0.0})
    solid['properties'] = _words('Torsion spring', d, middle, turns, {'Leg': f'{1000 * leg:g} mm', 'Spring rate': f'{1000 * rate * math.pi / 180:.4g} N mm/deg',
                                                                     'Inside diameter': f'{1000 * (now - d):.4g} mm'})
    if abs(turn) > 1e-9:
        solid['properties']['Moment'] = f'{1000 * rate * turn:.4g} N mm'
    return {'solid': op_assign_material({'solid': solid, 'material': str(raw.get('material') or 'Steel')}), 'rate': rate, 'moment': rate * turn}


# ---------------------------------------------------------------- shapes
def _through(points):
    """A smooth curve through the points (more of them than the curve tools take: a long spring has thousands)."""
    from OCP.GeomAPI import GeomAPI_Interpolate
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_surfaces_curves import harray1_pnt
    row = harray1_pnt(1, len(points))
    for i, point in enumerate(points, 1):
        row.SetValue(i, gp_Pnt(*point))
    made = GeomAPI_Interpolate(row, False, 1e-7)
    made.Perform()
    if not made.IsDone():
        raise ValueError('The spring could not be drawn')
    return made.Curve()


def make_spring(s):
    """Build op helix_spring: the wire swept along its centre line, drawn along +Z and placed."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pnt, gp_Vec
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipeShell
    from mtstudio.kernel.geometry_family_shapes import _placed
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _single_solid
    d = 1000 * s['wire']
    points = {'compression': _compression, 'extension': _extension, 'torsion': _torsion}[s['kind']](s)
    if s['left']:
        points = [(x, -y, z) for x, y, z in points]
    curve = _through(points)
    first, way = gp_Pnt(), gp_Vec()
    curve.D1(curve.FirstParameter(), first, way)
    spine = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(curve).Edge()).Wire()
    profile = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(first, gp_Dir(way)), d / 2)).Edge()).Wire()
    sweep = BRepOffsetAPI_MakePipeShell(spine)
    sweep.SetMode(True)      # the corrected Frenet frame: a round wire has no twist to keep
    sweep.Add(profile)
    sweep.Build()
    if not sweep.IsDone() or not sweep.MakeSolid():
        raise ValueError('The spring could not be drawn: the wire runs into itself')
    shape = sweep.Shape()
    if s['ends'] == 'closed and ground':      # both ends ground flat, down to where the spring stands
        length, wide = 1000 * s['length'], 1000 * s['diameter'] + 4 * d
        shape = _boolean_shape('intersection', shape, BRepPrimAPI_MakeBox(gp_Pnt(-wide, -wide, 0), gp_Pnt(wide, wide, length)).Shape())
    return _single_solid(_placed(shape, s['origin'], s['axis']), 'Spring')


def _compression(s):
    """The wire's centre line. Ground ends: the first and last wire lie half in the plane they are ground to; closed ones lie on it."""
    d, radius, length, active = 1000 * s['wire'], 500 * s['diameter'], 1000 * s['length'], s['turns']
    if s['ends'] == 'open':
        low, high, dead, close = d / 2, length - d / 2, 0.0, 0.0
    elif s['ends'] == 'closed':
        low, high, dead, close = d / 2, length - d / 2, 1.0, 1.005 * d
    else:
        low, high, dead, close = 0.0, length, 1.0, 1.005 * d
    total = active + 2 * dead
    rise = (high - low - 2 * dead * close) / active      # a turn of the active part
    if rise < d - 1e-9 and s['ends'] != 'open':
        rise = (high - low) / total
        close = rise
    count = max(24, int(math.ceil(total * 16)))
    heights = []
    for i in range(count + 1):
        turn = total * i / count
        z = low + (turn * close if turn <= dead else dead * close + (turn - dead) * rise if turn <= total - dead else dead * close + active * rise + (turn - total + dead) * close)
        heights.append((turn, z))
    return [(radius * math.cos(2 * math.pi * turn), radius * math.sin(2 * math.pi * turn), z) for turn, z in heights]


def _hook(radius, turn, z, sign):
    """A half loop that stands up from the end of the coil and comes back over the axis, as points going away from the coil."""
    c, s = math.cos(2 * math.pi * turn), math.sin(2 * math.pi * turn)
    rows = []
    for i in range(1, 17):      # up from the rim and over the middle, 270 degrees of a loop of the coil's own radius
        a = 1.5 * math.pi * i / 16
        rows.append((radius * math.cos(a) * c, radius * math.cos(a) * s, z + sign * radius * (0.25 + math.sin(a)) if a < math.pi / 2 else z + sign * radius * (0.25 + math.sin(a))))
    return rows


def _extension(s):
    d, radius, turns = 1000 * s['wire'], 500 * s['diameter'], s['turns']
    inside = 2 * radius - d
    body = 1000 * s['length'] - 2 * inside      # what is left for the coil between the two hooks
    rise = body / turns
    count = max(24, int(math.ceil(turns * 16)))
    base = inside - 0.5 * d
    coil = [(radius * math.cos(2 * math.pi * turns * i / count), radius * math.sin(2 * math.pi * turns * i / count), base + rise * turns * i / count) for i in range(count + 1)]
    return [*reversed(_hook(radius, 0.0, base, -1)), *coil, *_hook(radius, turns, base + rise * turns, 1)]


def _torsion(s):
    d, radius, turns, leg = 1000 * s['wire'], 500 * s['diameter'], s['turns'], 1000 * s['leg']
    rise = 1.02 * d
    count = max(24, int(math.ceil(turns * 16)))
    at = lambda turn: (radius * math.cos(2 * math.pi * turn), radius * math.sin(2 * math.pi * turn), d / 2 + rise * turn)
    coil = [at(turns * i / count) for i in range(count + 1)]

    def straight(turn, sign):      # straight on along the wire's own direction
        x, y, z = at(turn)
        a = 2 * math.pi * turn
        return [(x - sign * math.sin(a) * leg * i / 6, y + sign * math.cos(a) * leg * i / 6, z) for i in range(1, 7)]
    return [*reversed(straight(0.0, -1)), *coil, *straight(turns, 1)]
