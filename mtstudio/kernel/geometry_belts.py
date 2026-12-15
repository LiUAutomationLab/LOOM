"""Belts and chains round wheels (gap audit 2026-12-13, TR-094, TR-095): a belt or a chain round the wheels that are clicked, with its length, the nearest
standard length and the shaft distance for it. The wheels themselves are in geometry_pulleys.py.

Tables (mm). Narrow V belts SPZ, SPA, SPB, SPC: section ISO 4184, groove ISO 4183 (datum width, top width, height, datum line to the rim, groove depth, middle of
the groove to the rim's side). Toothed belts T2.5, T5, T10: DIN 7721 (pitch, thickness over the teeth, height of a tooth, pitch line to the pulley's outside).
Chains: ISO 606, simplex B series (pitch, roller diameter, inner width, inner plates over all, plate height, outer width).
"""
from __future__ import annotations

import math

MM = 1000.0
V_BELTS = {'SPZ': (8.5, 9.7, 8, 2, 11, 8), 'SPA': (11, 12.7, 10, 2.75, 13.8, 10), 'SPB': (14, 16.3, 13, 3.5, 17.5, 12.5), 'SPC': (19, 22, 18, 4.8, 23.8, 17)}
V_LEAST = {'SPZ': 63, 'SPA': 90, 'SPB': 140, 'SPC': 224}                  # the least datum diameter
V_STEEP = {'SPZ': 80, 'SPA': 118, 'SPB': 190, 'SPC': 315}                # a groove of 34 degrees up to this datum diameter, 38 above
V_LENGTHS = {'SPZ': (630, 3550), 'SPA': (800, 4500), 'SPB': (1250, 8000), 'SPC': (2000, 12500)}
R20 = (630, 710, 800, 900, 1000, 1120, 1250, 1400, 1600, 1800, 2000, 2240, 2500, 2800, 3150, 3550, 4000, 4500, 5000, 5600, 6300, 7100, 8000, 9000, 10000, 11200, 12500)
# the last number gives the outside diameters makers list for their pulleys (T5 with 10 teeth 15.05 mm, T10 with 10 teeth 29.98 mm, T2.5 with 10 teeth 7.45 mm)
TOOTHED = {'T2.5': (2.5, 1.3, 0.7, 0.25), 'T5': (5, 2.2, 1.2, 0.43), 'T10': (10, 4.5, 2.5, 0.925)}
CHAINS = {'05B': (8, 5, 3, 4.77, 7.11, 8.6), '06B': (9.525, 6.35, 5.72, 8.53, 8.26, 13.5), '08B': (12.7, 8.51, 7.75, 11.3, 11.81, 17.0),
          '10B': (15.875, 10.16, 9.65, 13.28, 14.73, 19.6), '12B': (19.05, 12.07, 11.68, 15.62, 16.13, 22.7), '16B': (25.4, 15.88, 17.02, 25.45, 21.08, 36.1)}
KINDS = ('flat', *V_BELTS, *TOOTHED, *(f'chain {name}' for name in CHAINS))
STRAIGHT = 1e-4      # wheels this far out of line (m) are told


def _unit(v):
    size = math.hypot(*v)
    return [c / size for c in v]


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


# ---------------------------------------------------------------- the path
def path(circles):
    """A belt's middle line round circles [(x, y, radius)] in this order, counter-clockwise: [{'turn': arc on this circle, 'from', 'to': the unit normals where
    the belt lands and leaves, 'run': the straight length to the next}]."""
    count = len(circles)
    leave = []
    for i, (x, y, r) in enumerate(circles):
        u, v, s = circles[(i + 1) % count]
        dx, dy = u - x, v - y
        apart = math.hypot(dx, dy)
        if apart <= abs(r - s) + 1e-9:
            raise ValueError('Belt: one wheel lies inside another')
        dx, dy, lean = dx / apart, dy / apart, (r - s) / apart
        square = math.sqrt(1 - lean * lean)
        leave.append(((dx * lean + dy * square, dy * lean - dx * square), apart * square))
    rows = []
    for i in range(count):
        land, (off, run) = leave[i - 1][0], leave[i]
        turn = math.atan2(land[0] * off[1] - land[1] * off[0], land[0] * off[0] + land[1] * off[1]) % (2 * math.pi)
        rows.append({'turn': 0.0 if turn > 2 * math.pi - 1e-9 else turn, 'from': land, 'to': off, 'run': run})
    return rows


def ordered(circles):
    """(the order of the wheels round the belt, its path). The clicks may come in any order: the wheels are taken round their common middle. Refused when a
    wheel does not touch the belt from inside."""
    x, y = (sum(c[k] for c in circles) / len(circles) for k in (0, 1))
    order = sorted(range(len(circles)), key=lambda i: math.atan2(circles[i][1] - y, circles[i][0] - x)) if len(circles) > 2 else [0, 1]
    rows = path([circles[i] for i in order])
    if abs(sum(row['turn'] for row in rows) - 2 * math.pi) > 1e-6:
        raise ValueError('Belt: one of the wheels does not touch the belt from inside. A belt here runs round the outside of every wheel: leave out a tensioner that presses on its back')
    return order, rows


def length_of(rows, radii):
    return sum(row['turn'] * r + row['run'] for row, r in zip(rows, radii))


def links_of(rows, teeth, pitch):
    """Chain links: each tooth takes one, and the straight runs take their length over the pitch."""
    return sum(row['turn'] * z / (2 * math.pi) + row['run'] / pitch for row, z in zip(rows, teeth))


def _distance_for(target, measure, low, high):
    """The shaft distance at which measure(distance) is `target` (it grows with the distance)."""
    for _ in range(80):
        middle = (low + high) / 2
        low, high = (middle, high) if measure(middle) < target else (low, middle)
    return (low + high) / 2


def chain_radius(pitch, teeth):
    return pitch / (2 * math.sin(math.pi / teeth))


# ---------------------------------------------------------------- the wheels that are clicked
def _coaxial(solid):
    """The round faces of a solid by their axes, the axis with the most faces first (a wheel's own): [{'count', 'axis', 'at', 'ends', 'radii'}]."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Cylinder
    from mtstudio.kernel.geometry_kernel import shape_of
    from mtstudio.kernel.geometry_surface_quality import faces
    groups = []
    for face in faces(shape_of(solid)):
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() != GeomAbs_Cylinder:
            continue
        place, way = surface.Cylinder().Axis().Location(), surface.Cylinder().Axis().Direction()
        at, axis = [place.X(), place.Y(), place.Z()], [way.X(), way.Y(), way.Z()]
        ends = [_dot(at, axis) + v for v in (surface.FirstVParameter(), surface.LastVParameter())]
        radius = surface.Cylinder().Radius()
        for group in groups:
            gap = [a - b for a, b in zip(at, group['at'])]
            if abs(abs(_dot(axis, group['axis'])) - 1) < 1e-9 and math.hypot(*_cross(gap, group['axis'])) < 1e-7:
                sign = 1 if _dot(axis, group['axis']) > 0 else -1
                group['count'] += 1
                group['radii'].append((radius, sorted(sign * end for end in ends)))
                break
        else:
            groups.append({'count': 1, 'at': at, 'axis': axis, 'radii': [(radius, sorted(ends))]})
    return sorted(groups, key=lambda group: -group['count'])


def _middle(group, radius):
    """Midway along the axis between the round faces of one radius: the two rims of a grooved pulley, the tips of a sprocket."""
    ends = [end for size, pair in group['radii'] if abs(size - radius) < 1e-8 for end in pair]
    along = (min(ends) + max(ends)) / 2 - _dot(group['at'], group['axis'])
    return [p + along * c for p, c in zip(group['at'], group['axis'])]


def _wheel(solids, pick, chain):
    """The wheel under a click: {'at' (on its axis, in the belt's plane), 'axis', 'radius', 'teeth'}."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from mtstudio.kernel.true_distance import distance as true_distance
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_kernel import _point, shape_of
    from mtstudio.kernel.geometry_shaft_fits import round_face
    vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*[float(c) for c in _point(pick, 'at')])).Vertex()
    solid = min(solids, key=lambda body: true_distance(vertex, shape_of(body)).Value())
    if chain:
        notes = solid.get('properties') or {}
        if notes.get('Chain') != chain or not notes.get('Teeth'):
            raise ValueError(f'Chain: click sprockets made for chain {chain} with the Chain sprocket tool; ' + (f'this one is for {notes["Chain"]}' if notes.get('Chain') else 'this part is not one'))
        group, teeth = _coaxial(solid)[0], int(notes['Teeth'])
        return {'axis': group['axis'], 'at': _middle(group, max(radius for radius, _ in group['radii'])), 'teeth': teeth, 'radius': chain_radius(CHAINS[chain][0] / MM, teeth)}
    face = round_face(solid, pick, 'Belt')
    if face['bore']:
        raise ValueError('Belt: click the outside of the pulley, not its bore')
    for group in _coaxial(solid):
        gap = [a - b for a, b in zip(group['at'], face['foot'])]
        if abs(abs(_dot(group['axis'], face['axis'])) - 1) < 1e-9 and math.hypot(*_cross(gap, face['axis'])) < 1e-7:
            return {'axis': face['axis'], 'at': _middle(group, face['radius']), 'radius': face['radius'], 'teeth': 0}
    raise ValueError('Belt: click the round outside of a pulley')


def op_belt_drive(raw):
    """A belt or a chain round the clicked wheels."""
    from mtstudio.kernel.geometry_kernel import native_solid, op_assign_material
    kind = str(raw.get('kind') or 'SPZ')
    if kind not in KINDS:
        raise ValueError(f'kind is one of {", ".join(KINDS)}')
    chain = kind[6:] if kind.startswith('chain ') else ''
    word = 'Chain' if chain else 'Belt'
    picks, solids = raw.get('at') or [], raw.get('pulleys') or []
    if len(picks) < 2 or not solids:
        raise ValueError(f'{word}: click the round face of each {"sprocket" if chain else "pulley"}, two or more')
    wheels = [_wheel(solids, pick, chain) for pick in picks]
    axis, origin, said = wheels[0]['axis'], wheels[0]['at'], []
    across = _unit(_cross([0.0, 1.0, 0.0] if abs(axis[1]) < 0.9 else [1.0, 0.0, 0.0], axis))
    up = _cross(axis, across)
    flat = []
    for k, wheel in enumerate(wheels, 1):
        if abs(_dot(wheel['axis'], axis)) < 1 - 1e-8:
            raise ValueError(f'{word}: wheel {k} does not stand parallel to the first')
        away = [a - b for a, b in zip(wheel['at'], origin)]
        if abs(_dot(away, axis)) > STRAIGHT:
            said.append(f'Wheel {k} stands {abs(MM * _dot(away, axis)):.3g} mm out of line with the first')
        flat.append((_dot(away, across), _dot(away, up)))
    thickness, width = float(raw.get('thickness') or 0.0) or 0.003, float(raw.get('width') or 0.0) or (0.02 if kind == 'flat' else 0.01)
    rise = thickness / 2 if kind == 'flat' else -V_BELTS[kind][3] / MM if kind in V_BELTS else TOOTHED[kind][3] / MM if kind in TOOTHED else 0.0
    radii = [wheel['radius'] + rise for wheel in wheels]      # of the pitch line, whose length does not change
    if min(radii) <= 0:
        raise ValueError(f'{word}: a wheel is too small for a {kind} belt')
    if kind in V_BELTS and 2 * MM * min(radii) < V_LEAST[kind] - 1e-6:
        said.append(f'The small pulley has a datum diameter of {2 * MM * min(radii):.4g} mm; {kind} belts need {V_LEAST[kind]} mm or more (ISO 4183)')
    for wheel, radius in zip(wheels, radii) if kind in TOOTHED else ():
        whole = 2 * MM * math.pi * radius / TOOTHED[kind][0]
        if abs(whole - round(whole)) > 0.02:
            said.append(f'A pulley of {2 * MM * wheel["radius"]:.4g} mm does not take a whole number of {kind} teeth')
    order, rows = ordered([(*place, radius) for place, radius in zip(flat, radii)])
    places, radii, teeth = [flat[i] for i in order], [radii[i] for i in order], [wheels[i]['teeth'] for i in order]
    found = _length(kind, chain, rows, places, radii, teeth)
    said += found['said']
    spec = {'op': 'belt_loop', 'kind': kind, 'origin': origin, 'axis': axis, 'along': across, 'wheels': [[*place, radius] for place, radius in zip(places, radii)], 'width': width,
            'thickness': thickness}
    solid = native_solid(spec)
    solid['properties'] = _words(kind, chain, found, width, thickness)
    solid = op_assign_material({'solid': solid, 'material': str(raw.get('material') or ('Steel' if chain else 'Rubber'))})
    return {'belt': {**solid, 'warnings': said} if said else solid, **{key: found[key] for key in ('length', 'standardLength', 'distance', 'count')}}


def _length(kind, chain, rows, places, radii, teeth):
    """The length, the nearest one that is made, and the shaft distance for that one when there are two wheels."""
    length, said = length_of(rows, radii), []
    two = math.dist(*places) if len(places) == 2 else 0.0
    at = lambda distance: path([(0.0, 0.0, radii[0]), (distance, 0.0, radii[1])])
    standard, count, measure, target, shown, wanted, off = 0.0, 0, None, 0.0, f'{MM * length:.1f} mm', '', 0.0
    if chain:
        pitch = CHAINS[chain][0] / MM
        links = links_of(rows, teeth, pitch)
        count = 2 * max(1, math.ceil(links / 2 - 1e-3))      # an even number: an odd one needs a cranked link
        standard, shown, wanted, target = count * pitch, f'{links:.2f} links', f'{count} links', count
        measure, off = (lambda distance: links_of(at(distance), teeth, pitch)), abs(links - count) * pitch
    elif kind != 'flat':
        if kind in V_BELTS:
            low, high = V_LENGTHS[kind]
            standard = min((item for item in R20 if low <= item <= high), key=lambda item: abs(item - MM * length)) / MM
            if not low - 50 <= MM * length <= high + 50:
                said.append(f'{kind} belts are made {low} to {high} mm long (ISO 4184)')
        else:
            count = max(1, round(MM * length / TOOTHED[kind][0]))
            standard = count * TOOTHED[kind][0] / MM
        wanted, target, off = f'the {MM * standard:g} mm {kind} belt', standard, abs(length - standard)
        measure = lambda distance: length_of(at(distance), radii)
    distance = 0.0
    if measure and two:
        least = abs(radii[0] - radii[1]) + 1e-6
        distance = _distance_for(target, measure, least, 10 * max(length, standard)) if measure(least) < target else 0.0
    if off > 0.0005 * length:
        said.append(f'The {"chain" if chain else "belt"} is {shown} long here. For {wanted} '
                    + (f'the shafts stand {MM * distance:.2f} mm apart, now {MM * two:.2f}' if distance else 'move one of the wheels'))
    return {'length': length, 'standardLength': standard, 'distance': distance, 'count': count, 'shown': shown, 'said': said}


def _words(kind, chain, found, width, thickness):
    length = MM * (found['standardLength'] or found['length'])
    if chain:
        number, text, standard, drawn = f'{chain}-1 x {found["count"]}', f'Roller chain {chain}, {found["count"]} links', 'ISO 606', 'side plates, with one roller in each straight run'
    elif kind == 'flat':
        number, text, standard, drawn = f'Flat belt {MM * width:g} x {MM * thickness:g} x {length:.0f}', f'Flat belt {MM * width:g} x {MM * thickness:g} mm, {length:.0f} mm long', '', ''
    elif kind in V_BELTS:
        number, text, standard, drawn = f'{kind} {length:g}', f'V belt {kind} {length:g} mm', 'ISO 4184', ''
    else:
        number, text, standard, drawn = f'{kind}/{length:g}', f'Toothed belt {kind}, {found["count"]} teeth, {MM * width:g} mm wide', 'DIN 7721', 'without its teeth'
    return {key: value for key, value in {'Part number': number, 'Description': text, 'Length': found['shown'], 'Standard': standard, 'Drawn': drawn}.items() if value}


def _section(kind, width, thickness):
    """The closed sections of a belt, across (along the shafts) and out from the pitch line, in metres."""
    box = lambda a, b, c, d: [(a, c), (b, c), (b, d), (a, d)]
    if kind == 'flat':
        return [box(-width / 2, width / 2, -thickness / 2, thickness / 2)]
    if kind in V_BELTS:
        datum, top, height, rim, _, _ = (c / MM for c in V_BELTS[kind])
        top = min(top, datum + 2 * rim * math.tan(math.radians(17)))      # so that it goes into the 34 degree groove up to the rim
        foot = top - 2 * height * math.tan(math.radians(20))
        return [[(-foot / 2, rim - height), (foot / 2, rim - height), (top / 2, rim), (-top / 2, rim)]]
    if kind in TOOTHED:
        _, whole, tooth, line = (c / MM for c in TOOTHED[kind])
        return [box(-width / 2, width / 2, -line, whole - tooth - line)]
    _, _, inner, outer, high, _ = (c / MM for c in CHAINS[kind[6:]])
    return [box(inner / 2, outer / 2, -high / 2, high / 2), box(-outer / 2, -inner / 2, -high / 2, high / 2)]


def make_belt(s):
    """Build op belt_loop: the section carried round the path in pieces, a turned and a straight one for each wheel."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon, BRepBuilderAPI_Transform
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakePrism, BRepPrimAPI_MakeRevol
    from OCP.gp import gp_Ax1, gp_Ax2, gp_Ax3, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
    from mtstudio.kernel.geometry_family_shapes import _joined
    from mtstudio.kernel.geometry_kernel import _single_solid
    circles = [tuple(row) for row in s['wheels']]
    rows, kind = path(circles), s['kind']
    pieces = []
    for outline in _section(kind, s['width'], s['thickness']):
        for (x, y, r), row in zip(circles, rows):
            def face(normal):
                wire = BRepBuilderAPI_MakePolygon()
                for across, out in outline:
                    wire.Add(gp_Pnt(x + (r + out) * normal[0], y + (r + out) * normal[1], across))
                wire.Close()
                return BRepBuilderAPI_MakeFace(wire.Wire(), True).Face()
            if row['turn'] > 1e-7:
                pieces.append(BRepPrimAPI_MakeRevol(face(row['from']), gp_Ax1(gp_Pnt(x, y, 0), gp_Dir(0, 0, 1)), row['turn']).Shape())
            pieces.append(BRepPrimAPI_MakePrism(face(row['to']), gp_Vec(-row['to'][1] * row['run'], row['to'][0] * row['run'], 0)).Shape())
    if kind.startswith('chain '):      # a roller in the middle of each straight run holds the two rows of plates together
        _, roller, _, _, _, wide = (c / MM for c in CHAINS[kind[6:]])
        for (x, y, r), row in zip(circles, rows):
            at = (x + r * row['to'][0] - row['to'][1] * row['run'] / 2, y + r * row['to'][1] + row['to'][0] * row['run'] / 2)
            pieces.append(BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*at, -wide / 2), gp_Dir(0, 0, 1)), roller / 2, wide).Shape())
    shape = _joined(*pieces)
    place = gp_Trsf()
    place.SetTransformation(gp_Ax3(gp_Pnt(*s['origin']), gp_Dir(*s['axis']), gp_Dir(*s['along'])), gp_Ax3())
    return _single_solid(BRepBuilderAPI_Transform(shape, place, True).Shape(), 'Belt')
