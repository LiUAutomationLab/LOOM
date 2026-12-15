"""Joints of shafts and bores (gap audit 2026-12-13, TR-082, TR-083, TR-084): a parallel key with the slots in shaft and hub, a retaining ring with its
groove, and an O-ring with its groove. The sizes are read from the round face that is clicked and looked up in the tables of geometry_standard_families.
"""
from __future__ import annotations

import math

MM = 1000.0


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _away(point, vector, t):
    return [p + t * v for p, v in zip(point, vector)]


def round_face(solid, pick, what):
    """The round face under a click: {'axis' (unit), 'foot' (the click carried onto the axis), 'out' (the way from the axis to the click), 'radius',
    'low', 'high' (its ends along the axis from the foot), 'bore' (the material lies outside it)}."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from mtstudio.kernel.true_distance import distance as true_distance
    from OCP.GeomAbs import GeomAbs_Cylinder
    from OCP.TopAbs import TopAbs_REVERSED
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_kernel import _point, shape_of
    from mtstudio.kernel.geometry_surface_quality import faces
    at = [float(c) for c in _point(pick, 'at')]
    vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*at)).Vertex()
    rows = []
    for face in faces(shape_of(solid)):
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() == GeomAbs_Cylinder:
            rows.append((true_distance(vertex, face).Value(), len(rows), face, surface))
    if not rows or min(rows)[0] > 1e-3:
        raise ValueError(f'{what}: click the round face of the shaft or the bore')
    _, _, face, surface = min(rows)
    cylinder = surface.Cylinder()
    place, direction = cylinder.Axis().Location(), cylinder.Axis().Direction()
    origin, axis = [place.X(), place.Y(), place.Z()], [direction.X(), direction.Y(), direction.Z()]
    along = _dot([a - b for a, b in zip(at, origin)], axis)
    foot = _away(origin, axis, along)
    out = [a - b for a, b in zip(at, foot)]
    size = math.hypot(*out)
    if size < 1e-9:
        raise ValueError(f'{what}: click the round face itself, not its axis')
    ends = sorted((surface.FirstVParameter() - along, surface.LastVParameter() - along))
    return {'axis': axis, 'foot': foot, 'out': [c / size for c in out], 'radius': cylinder.Radius(), 'low': ends[0], 'high': ends[1],
            'bore': (face.Orientation() == TopAbs_REVERSED) == cylinder.Position().Direct()}


def _pick(raw, what):
    picks = raw.get('at') or []
    if not picks:
        raise ValueError(f'{what}: click the round face (at)')
    return picks[0]


def _axis(start, way):
    return {'startPoint': {'coordinates': list(start)}, 'endPoint': {'coordinates': _away(start, way, 1.0)}}


def _cut(target, spec):
    """`target` less a tool given as a build spec."""
    from mtstudio.kernel.geometry_kernel import KERNEL, native_solid
    made = KERNEL['booleanDifference'][3]({'target': target, 'tool': native_solid(spec)})
    return made.get('solid', made)


def _warned(solid, *texts):
    said = [text for text in texts if text]
    return {**solid, 'warnings': [*(solid.get('warnings') or []), *said]} if said else solid


def _noted(solid, key, text):
    properties = dict(solid.get('properties') or {})
    properties[key] = '; '.join(filter(None, [properties.get(key), text]))
    return {**solid, 'properties': properties}


# ---------------------------------------------------------------- the key
def make_key_slot(s):
    """Build op key_slot: a box b wide from radius `low` to `high` round `axis`, `length` long about `centre`, with round ends when `ends` is set."""
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _single_solid
    axis, out, width, length = s['axis'], s['out'], s['width'], s['length']
    side = [out[1] * axis[2] - out[2] * axis[1], out[2] * axis[0] - out[0] * axis[2], out[0] * axis[1] - out[1] * axis[0]]      # the way the box's width runs
    middle = _away(s['centre'], out, s['low'])
    straight = length - (width if s['ends'] else 0.0)
    corner = _away(_away(middle, axis, -straight / 2), side, -width / 2)
    shape = BRepPrimAPI_MakeBox(gp_Ax2(gp_Pnt(*corner), gp_Dir(*out), gp_Dir(*axis)), straight, width, s['high'] - s['low']).Shape()
    if s['ends']:
        for sign in (-1, 1):
            end = _away(middle, axis, sign * straight / 2)
            shape = _boolean_shape('union', shape, BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*end), gp_Dir(*out)), width / 2, s['high'] - s['low']).Shape())
    return _single_solid(shape, 'Key')


def key_for(diameter):
    """(width b, height h, shaft depth t1, hub depth t2) in mm of DIN 6885-1 for a shaft diameter in mm."""
    from mtstudio.kernel.geometry_standard_families import KEYS
    for over, to, *row in KEYS:
        if over < diameter <= to + 1e-9:
            return row
    raise ValueError(f'DIN 6885-1 here has keys for shafts over {KEYS[0][0]} up to {KEYS[-1][1]} mm, and this one is {diameter:g} mm')


def op_key_joint(raw):
    """Shaft and hub with the slots for a parallel key, and the key. The click on the shaft says which side the key is on; it stands in the middle of the hub
    along the axis. length 0 takes the longest standard key shorter than the hub."""
    from mtstudio.kernel.geometry_hole_alignment import holes_of
    from mtstudio.kernel.geometry_kernel import native_solid, op_assign_material, shape_of
    from mtstudio.kernel.geometry_standard_families import KEY_LENGTHS
    shaft, hub = raw['shaft'], raw['hub']
    face = round_face(shaft, _pick(raw, 'Key joint'), 'Key joint')
    if face['bore']:
        raise ValueError('Key joint: click the outside of the shaft, not a bore')
    diameter = round(2 * MM * face['radius'], 4)
    b, h, t1, t2 = key_for(diameter)
    bores = []
    for hole in holes_of(shape_of(hub)):
        away = [a - c for a, c in zip(hole['at'], face['foot'])]
        along = _dot(away, face['axis'])
        if abs(_dot(hole['axis'], face['axis'])) > 1 - 1e-6 and math.dist(away, [along * c for c in face['axis']]) < 1e-4:
            same = _dot(hole['axis'], face['axis']) > 0
            bores.append((hole['radius'], *((along + hole['from'], along + hole['to']) if same else (along - hole['to'], along - hole['from']))))
    if not bores:
        raise ValueError('Key joint: the hub has no bore round the shaft: put the hub on the shaft first')
    bore, low, high = min(bores)
    if not -1e-5 <= bore - face['radius'] < 1e-3:
        raise ValueError(f'Key joint: the bore is {2 * MM * bore:g} mm and the shaft {diameter:g} mm: they do not fit')
    width, given = MM * (high - low), float(raw.get('length') or 0.0) * MM
    fitting = [item for item in KEY_LENGTHS if b < item < width + 1e-9]
    length = given or (fitting[-1] if fitting else 0)
    if not any(abs(length - item) < 1e-6 for item in KEY_LENGTHS) or length <= b:
        raise ValueError(f'Key joint: a DIN 6885 {b}x{h} key is made {", ".join(str(item) for item in KEY_LENGTHS if item > b)} mm long' + (
            f' (got {given:g} mm)' if given else f', and the hub is only {width:g} mm wide: give a length'))
    centre, middle = _away(face['foot'], face['axis'], (low + high) / 2), (low + high) / 2
    if middle - length / 2 / MM < face['low'] - 1e-6 or middle + length / 2 / MM > face['high'] + 1e-6:
        raise ValueError(f'Key joint: a {length:g} mm key runs past the end of the {diameter:g} mm part of the shaft: give a shorter length')
    common = {'op': 'key_slot', 'centre': centre, 'axis': face['axis'], 'out': face['out'], 'width': b / MM}
    foot, r = face['radius'] - t1 / MM, face['radius']
    grooved = _cut(shaft, {**common, 'length': length / MM, 'low': foot, 'high': r * 1.2 + h / MM, 'ends': True})
    slotted = _cut(hub, {**common, 'length': (high - low) + 0.002, 'low': 0.5 * r, 'high': r + t2 / MM, 'ends': False})
    key = native_solid({**common, 'length': length / MM, 'low': foot, 'high': foot + h / MM, 'ends': True})
    key['properties'] = {'Part number': f'DIN 6885 A {b}x{h}x{length:g}', 'Description': f'Parallel key {b} x {h} x {length:g} mm', 'Standard': 'DIN 6885'}
    return {'shaft': _noted(grooved, 'Keyway', f'DIN 6885 {b} wide, {t1:g} deep'), 'hub': _noted(slotted, 'Keyway', f'DIN 6885 {b} wide, {t2:g} deep'),
            'key': op_assign_material({'solid': key, 'material': str(raw.get('material') or 'Steel')})}


# ---------------------------------------------------------------- grooves turned in a shaft or a bore
def make_groove_ring(s):
    """Build op groove_ring: the ring a groove takes away, between two radii from `low` to `high` along the axis."""
    from mtstudio.kernel.geometry_family_shapes import _placed, _tube
    return _placed(_tube(MM * s['inner'], MM * s['outer'], MM * s['low'], MM * s['high']), s['origin'], s['axis'])


def _groove_place(raw, face, width, what):
    """Where the groove begins and ends along the axis from the click's foot, and which way its nearer end lies (+1 or -1). `position`, when not 0, is the
    distance from the nearer end of the face to the groove; else the groove is centred on the click."""
    toward = 1 if face['high'] < -face['low'] else -1      # the nearer end of the face
    position = float(raw.get('position') or 0.0)
    if position < 0:
        raise ValueError(f'{what}: position is a distance from the end, not below 0')
    if position:
        edge = (face['high'] if toward > 0 else face['low']) - toward * position
        low, high = sorted((edge, edge - toward * width))
    else:
        low, high = -width / 2, width / 2
    if low < face['low'] - 1e-9 or high > face['high'] + 1e-9:
        raise ValueError(f'{what}: the groove runs past the end of the round face clicked')
    return low, high, toward


def _grooved(solid, face, low, high, groove):
    reach = max(face['radius'], groove) + 1e-3
    inner, outer = (0.5 * face['radius'], groove) if face['bore'] else (groove, reach)
    return _cut(solid, {'op': 'groove_ring', 'origin': face['foot'], 'axis': face['axis'], 'inner': inner, 'outer': outer, 'low': low, 'high': high})


def op_ring_groove(raw):
    """The groove for a retaining ring (DIN 471 on a shaft, DIN 472 in a bore) and the ring in it, against the side nearer the end."""
    from mtstudio.kernel import geometry_standard_families as families
    solid = raw['solid']
    face = round_face(solid, _pick(raw, 'Retaining ring'), 'Retaining ring')
    table, family, standard = ((families.BORE_RINGS, 'bore retaining ring', 'DIN 472') if face['bore'] else (families.SHAFT_RINGS, 'shaft retaining ring', 'DIN 471'))
    diameter = 2 * MM * face['radius']
    size = next((key for key in table if abs(key - diameter) < 0.06), None)
    if size is None:
        near = sorted(sorted(table, key=lambda key: abs(key - diameter))[:2])
        raise ValueError(f'{standard} has no ring for {diameter:g} mm: the nearest are {near[0]} and {near[1]} mm')
    thickness, _, groove, width, *_ = table[size]
    low, high, toward = _groove_place(raw, face, width / MM, 'Retaining ring')
    grooved = _noted(_grooved(solid, face, low, high, groove / 2 / MM), 'Ring groove', f'{standard} {size}: {groove:g} mm, {width:g} wide')
    left = MM * ((face['high'] - high) if toward > 0 else (low - face['low']))
    least = 1.5 * abs(groove - size)      # both standards' n: three times the depth of the groove
    grooved = _warned(grooved, f'The groove is {left:.2g} mm from the end of the {"bore" if face["bore"] else "shaft"}; {standard} asks for {least:.2g} mm or more' if left < least - 1e-6 else '')
    seat = _away(face['foot'], face['axis'], high - thickness / MM if toward > 0 else low)
    ring = families.family_part({'size': str(size), 'axis': _axis(seat, face['axis']), 'material': raw.get('material')}, family)
    return {'solid': grooved, 'ring': ring}


def op_oring_groove(raw):
    """A groove for an O-ring in a round face or a flat one, and the ring in it. The depth is what is left of the section after `squeeze`; the width is what
    makes the ring fill `fill` of the groove."""
    from mtstudio.kernel import geometry_standard_families as families
    solid, what = raw['solid'], 'O-ring groove'
    squeeze, fill = (float(raw.get(key) if raw.get(key) is not None else default) for key, default in (('squeeze', 0.2), ('fill', 0.75)))
    if not 0.03 <= squeeze <= 0.4 or not 0.4 <= fill <= 0.95:
        raise ValueError(f'{what}: squeeze is 0.03 to 0.4 of the section and fill 0.4 to 0.95 of the groove')
    size = str(raw.get('size') or '').strip()
    pick = _pick(raw, what)
    flat = _flat_face(solid, pick)
    face = flat or round_face(solid, pick, what)
    if size not in families.O_RINGS:
        fits = '' if flat else _fitting(face, squeeze, families.O_RINGS)
        raise ValueError(f'{what}: size is an ISO 3601 number, such as 016 or 114' + (f'; on this {2 * MM * face["radius"]:g} mm face {fits} fit' if fits else ''))
    inside, section = families.O_RINGS[size]
    depth, width = section * (1 - squeeze), math.pi * section / 4 / (fill * (1 - squeeze))
    values = f'squeeze {100 * squeeze:.0f} %, fill {100 * fill:.0f} %'
    if flat:
        middle = (inside + section) / 2
        low, high = middle - width / 2, middle + width / 2
        spec = {'op': 'groove_ring', 'origin': flat['foot'], 'axis': flat['axis'], 'inner': low / MM, 'outer': high / MM, 'low': -depth / MM, 'high': 1e-3}
        start, warning = _away(flat['foot'], flat['axis'], -depth / MM), ''
        cut = _cut(solid, spec)
        note = f'O-ring {size}: {2 * low:.2f} to {2 * high:.2f} mm, {depth:.2f} deep, {values}'
        row, way = (inside, section), flat['axis']
    else:
        groove = MM * face['radius'] + (depth if face['bore'] else -depth)
        stretch = _stretch(face, depth, inside, section)
        low, high, _ = _groove_place(raw, face, width / MM, what)
        cut = _grooved(solid, face, low, high, groove / MM)
        limit = (-0.03, 0.0) if face['bore'] else (0.0, 0.06)
        warning = '' if limit[0] - 1e-9 <= stretch <= limit[1] + 1e-9 else (
            f'Ring {size} is {"stretched" if stretch > 0 else "pressed together"} {abs(100 * stretch):.0f} % here; seal handbooks keep it '
            + ('within 3 % of its outside size in a bore' if face['bore'] else 'between 0 and 6 % stretched on a shaft') + f'. Sizes that fit: {_fitting(face, squeeze, families.O_RINGS) or "none in the app"}')
        note = f'O-ring {size}: {2 * groove:.2f} mm, {width:.2f} wide, {values}, stretch {100 * stretch:.1f} %'
        middle = groove + (-section / 2 if face['bore'] else section / 2)
        row, way = (2 * middle - section, section), face['axis']
        start = _away(face['foot'], way, (low + high) / 2 - section / 2 / MM)
    ring = _ring_at(size, families.O_RINGS[size], row, start, way, raw, values)
    return {'solid': _warned(_noted(cut, 'O-ring groove', note), warning), 'ring': ring}


def _ring_at(size, table, row, start, way, raw, values):
    """The ring as it lies on the groove's floor, its section drawn round: it stands out of the groove by the squeeze until the other part presses it."""
    from mtstudio.kernel.geometry_kernel import native_solid, op_assign_material
    ring = native_solid({'op': 'standard_family', 'family': 'o-ring', 'size': size, 'row': [float(c) for c in row], 'length': 0.0, 'origin': list(start), 'axis': list(way)})
    ring['properties'] = {'Part number': f'ISO 3601-1 {table[0]:g} x {table[1]:g}', 'Description': f'O-ring {table[0]:g} x {table[1]:g} mm (size {size}), {values}', 'Standard': 'ISO 3601-1'}
    return op_assign_material({'solid': ring, 'material': str(raw.get('material') or 'Rubber')})


def _stretch(face, depth, inside, section):
    """On a shaft how far the ring's inside is stretched by the groove floor; in a bore how far its outside is pressed together (below 0)."""
    radius = MM * face['radius']
    return (2 * (radius + depth) / (inside + 2 * section) if face['bore'] else 2 * (radius - depth) / inside) - 1


def _fitting(face, squeeze, table):
    limit = (-0.03, 0.0) if face['bore'] else (0.0, 0.06)
    return ', '.join(size for size, (inside, section) in table.items()
                     if section * (1 - squeeze) < 0.4 * MM * face['radius'] and limit[0] <= _stretch(face, section * (1 - squeeze), inside, section) <= limit[1])


def _flat_face(solid, pick):
    """A flat face under the click: {'axis': its outward normal, 'foot': the click}, or None."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from mtstudio.kernel.true_distance import distance as true_distance
    from OCP.GeomAbs import GeomAbs_Plane
    from OCP.TopAbs import TopAbs_REVERSED
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_kernel import _point, shape_of
    from mtstudio.kernel.geometry_surface_quality import faces
    at = [float(c) for c in _point(pick, 'at')]
    vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*at)).Vertex()
    best = min(((true_distance(vertex, face).Value(), i, face) for i, face in enumerate(faces(shape_of(solid)))), key=lambda row: row[:2])[2]
    surface = BRepAdaptor_Surface(best)
    if surface.GetType() != GeomAbs_Plane:
        return None
    way = surface.Plane().Axis().Direction()
    sign = -1.0 if (best.Orientation() == TopAbs_REVERSED) == surface.Plane().Position().Direct() else 1.0
    return {'axis': [sign * way.X(), sign * way.Y(), sign * way.Z()], 'foot': at}
