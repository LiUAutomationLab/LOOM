"""Bolted beam joints (gap audit 2026-12-13, TR-029): an end plate, a splice with flange and web plates, and two clip angles on the web.

Each makes its plates or angles, drills every part the bolts go through, and puts the bolts in with their washers and nuts (Fasteners in holes), in one step.
The beam is a frame member (splice and clip angles: an I beam or a channel); where a value is left at 0 it is worked out from the section and the bolt:
    hole d0         d + 1 mm up to M14, d + 2 mm from M16 (normal round holes of EN 1090-2)
    edge of a hole  1.5 d0 rounded up to 5 mm, never under 1.2 d0; between holes never under 2.2 d0 (EN 1993-1-8, table 3.3)
These are places to start from that can be drilled and bolted. The strength of the joint is not checked, and each result says so.
"""
from __future__ import annotations

import math

MM = 1000.0
SIZES = ('M8', 'M10', 'M12', 'M16', 'M20')
PLATES = (5, 6, 8, 10, 12, 15, 20, 25, 30, 40)
PLATE_KINDS = ('flush', 'extended', 'extended both ways')
SPLICES = ('flanges and web', 'flanges', 'web')
NOT_CHECKED = 'Strength not checked'


def _up(value, step=0.005):
    return math.ceil(value / step - 1e-6) * step


def _mm(value):
    return f'{MM * value:.4g}'


def _bolt(raw):
    from mtstudio.kernel.geometry_hardware import WASHERS
    size = str(raw.get('bolt') or 'M16').strip().upper()
    if size not in SIZES:
        raise ValueError(f'bolt is one of {", ".join(SIZES)} (got {size})')
    d = int(size[1:])
    hole = (d + (1 if d <= 14 else 2)) / MM
    return {'size': size, 'd0': hole, 'washer': WASHERS[size][1] / MM, 'edge': _up(1.5 * hole), 'least': 1.2 * hole}


def _beam(solid, name):
    """The middle line and the section of a frame member, with both its ends."""
    from mtstudio.kernel.geometry_frame import _add, _base_member, _dot, _face_corners, _mul, _sub, frame_axes
    from mtstudio.kernel.geometry_kernel import _face_normal, _unique_faces, shape_of, spec_of
    base = _base_member(spec_of(solid))
    if base is None:
        raise ValueError(f'{name} is not a frame member: make it with Structural member, so its section is known')
    axis, side, up = frame_axes(base['start'], base['end'], base['rotation'])
    du, dv = base.get('shift') or (0.0, 0.0)
    foot = _add(base['start'], _mul(du, side), _mul(dv, up))
    ends = []
    for way in (_mul(-1.0, axis), axis):
        best = None
        for face in _unique_faces(shape_of(solid)):
            normal = _face_normal(face)
            if normal is None or _dot(normal, way) < 0.1:
                continue
            reach = max(_dot(_sub(p, foot), way) for p in _face_corners(face))
            if best is None or reach > best[0] + 1e-9:
                best = (reach, _dot(normal, way))
        if best is None:
            raise ValueError(f'{name} has no flat end: cut it square first (Trim / extend)')
        ends.append({'at': _add(foot, _mul(best[0], way)), 'way': way, 'square': best[1] > 0.99999, 'lean': math.degrees(math.acos(min(1.0, best[1])))})
    flip = -1.0 if base.get('mirror') == 'horizontal' else 1.0      # a channel opens to this side, with its web at the back
    web_at = -flip * (base['width'] - base['wall']) / 2 if base['profile'] == 'channel' else 0.0
    return {'name': name, 'solid': solid, 'ends': ends, 'open': flip, 'webAt': web_at, 'side': side, 'up': up, 'profile': base['profile'], 'width': base['width'], 'height': base['height'] or base['width'],
            'web': base['wall'], 'flange': base['flange'] or base['wall'], 'stock': (solid.get('properties') or {}).get('Stock', '')}


def _needs_web(beam, what, closed):
    if beam['profile'] not in ('I', 'channel'):
        use = f': a nut inside a closed section cannot be reached. {closed}' if beam['profile'] in ('SHS', 'RHS', 'CHS') else \
            ': it has no web between two flanges. Weld it (Weld bead), or lap a flat bar over the joint, drill both and bolt them with Fasteners in holes'
        raise ValueError(f"{what} is made for I beams and channels (IPE, HEA, HEB, UPE, UPN) and {beam['name']} is {beam['stock'] or beam['profile']}{use}")


def _square(end):
    if not end['square']:
        raise ValueError(f"The beam is cut at {end['lean']:.3g} degrees at the joint: cut it square first (Trim / extend)")
    return end


def _end_at(beam, point):
    return _square(min(beam['ends'], key=lambda row: math.dist(row['at'], point)))


def _cut_back(solid, end, amount):
    """The member made shorter by `amount` at an end."""
    from mtstudio.kernel.geometry_frame import _add, _mul
    from mtstudio.kernel.geometry_kernel import _carry, native_solid, spec_of
    from mtstudio.kernel.geometry_plate_parts import _length_again
    made = _carry(native_solid({'op': 'trim', 'solid': spec_of(solid), 'origin': _add(end['at'], _mul(-amount, end['way'])), 'normal': _mul(-1.0, end['way']), 'keep': 'above'}), solid)
    made['properties'] = _length_again(solid, made)
    return made


def _plate(centre, normal, u, half_u, v, half_v, thick, what, material):
    """A flat plate round a middle point: half_u along u, half_v along v."""
    from mtstudio.kernel.geometry_frame import _add, _mul
    return _piece([_add(centre, _mul(a * half_u, u), _mul(b * half_v, v)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], normal, thick, what, material)


def _piece(outline, normal, thick, what, material, properties=None):
    from mtstudio.kernel.geometry_kernel import native_solid, op_assign_material, shape_of
    from mtstudio.kernel.geometry_plate_parts import plate_properties
    solid = native_solid({'op': 'gusset_round', 'outline': outline, 'normal': normal, 'thickness': thick, 'tubes': []})
    solid['properties'] = properties or plate_properties(shape_of(solid), thick, what, normal)
    return op_assign_material({'solid': solid, 'material': material}) if material else solid


def _drilled(solid, places, d0, name):
    """The part with a hole of d0 at each place (point, way), through the first wall the drill meets. The holes are named in its properties."""
    from mtstudio.kernel.geometry_assembly_machining import _through
    from mtstudio.kernel.geometry_frame import _add, _mul
    from mtstudio.kernel.geometry_kernel import _carry, native_solid, shape_of, spec_of
    shape, spec = shape_of(solid), spec_of(solid)
    for number, (point, way) in enumerate(places, 1):
        spans = _through(shape, point, way)
        if not spans:
            raise ValueError(f'Bolt {number} does not meet {name}: it is too narrow or too short there for this bolt pattern')
        low, high = spans[0]
        if low > 5e-4:
            raise ValueError(f'{name} is {_mm(low)} mm away where bolt {number} goes: move the parts together first')
        if high - low > 0.1:
            raise ValueError(f'Bolt {number} would run {_mm(high - low)} mm through {name}: it meets a wall on edge')
        spec = {'op': 'boolean', 'kind': 'difference', 'a': spec, 'b': {'op': 'cylinder', 'start': _add(point, _mul(low - 0.001, way)), 'end': _add(point, _mul(high + 0.001, way)), 'radius': d0 / 2}}
    made = _carry(native_solid(spec), solid)
    properties = dict(made.get('properties') or {})
    properties['Holes'] = '; '.join(filter(None, [properties.get('Holes'), f'{len(places)} x {_mm(d0)} mm']))
    return {**made, 'properties': properties}


def _bolted(raw, joined, heads, way):
    """Bolts with washers and nuts in the holes whose middles at the head end are given; they run along `way`."""
    from mtstudio.kernel.geometry_frame import _add, _mul
    from mtstudio.kernel.geometry_hole_fasteners import op_fasteners_in_holes
    from mtstudio.kernel.sketch import plane_basis
    bolt = _bolt(raw)
    rim = _mul(bolt['d0'] / 2, plane_basis(list(way))[0])
    return op_fasteners_in_holes({'joined': joined, 'holeAt': [{'coordinates': _add(p, rim)} for p in heads], 'every': False, 'size': bolt['size'], 'head': 'hex head',
                                  'grade': raw.get('grade') or '8.8'})['parts']


def _clashes(bolts, parts, said):
    """Said when a bolt, a washer or a nut runs into a part of the joint or into another bolt."""
    from mtstudio.kernel.geometry_assembly_machining import _meet
    from mtstudio.kernel.geometry_kernel import shape_of

    def hit(a, b):
        near = all(a['bounds'][k] < b['bounds'][k + 3] - 1e-6 and b['bounds'][k] < a['bounds'][k + 3] - 1e-6 for k in range(3))
        return near and _meet(shape_of(a), shape_of(b))
    for word, others in (('the parts', lambda i: parts), ('each other', lambda i: bolts[:i])):
        hits = sum(1 for i, bolt in enumerate(bolts) if any(hit(bolt, other) for other in others(i)))
        if hits:
            said.append(f'{hits} of the bolts, washers and nuts run into {word}: give another bolt size or other distances between the holes')


def _spread(half, count, bolt, what):
    """`count` places evenly between -half and half, checked for room."""
    if count == 1:
        return [0.0]
    pitch = 2 * half / (count - 1)
    if pitch < 2.2 * bolt['d0'] - 1e-9:
        raise ValueError(f"{count} rows of {bolt['size']} {what} stand {_mm(max(0.0, pitch))} mm apart and need at least {_mm(2.2 * bolt['d0'])}: take fewer rows or a smaller bolt")
    return [-half + pitch * k for k in range(count)]


def _gauge(given, beam, bolt, width, beside=0.002):
    """Across the web, between the two columns of bolts in a flange or an end plate. beside: what the washer keeps clear of next to the web."""
    least, most = beam['web'] + bolt['washer'] + 2 * beside, width - 2 * bolt['least']
    if least > most + 1e-9:
        raise ValueError(f"{bolt['size']} bolts do not fit beside the web: the plate is {_mm(width)} mm wide and needs at least {_mm(least + 2 * bolt['least'])}. Take a smaller bolt")
    if given and not least - 1e-9 <= given <= most + 1e-9:
        raise ValueError(f"The bolts can stand {_mm(least)} to {_mm(most)} mm apart across the web (got {_mm(given)})")
    return given or min(most, max(least, round((beam['web'] + (width - beam['web']) / 2) / 0.005) * 0.005))


def _one_row(given, beam, bolt):
    """From the back of a channel to the one row of bolts in its flange."""
    least, most = beam['web'] + _root(beam['solid']) + bolt['washer'] / 2, beam['width'] - bolt['least']
    if least > most + 1e-9:
        raise ValueError(f"{bolt['size']} bolts do not fit in the flange of {beam['stock'] or 'the channel'}: it is {_mm(beam['width'])} mm wide and needs at least {_mm(least + bolt['least'])}. Take a smaller bolt, or set plates to web")
    if given and not least - 1e-9 <= given <= most + 1e-9:
        raise ValueError(f"In a channel the bolts can stand {_mm(least)} to {_mm(most)} mm from the back of the web (got {_mm(given)})")
    return given or min(most, max(least, round((beam['web'] + beam['width']) / 2 / 0.005) * 0.005))


def _count(raw, key, default, most):
    value = int(raw.get(key) if raw.get(key) is not None else default)
    if not 1 <= value <= most:
        raise ValueError(f'{key} is 1 to {most} (got {value})')
    return value


def _length(raw, key):
    from mtstudio.kernel.geometry_kernel import _num
    return _num(raw.get(key) or 0.0, key, nonnegative=True)


def _pitch(raw, bolt):
    pitch = _length(raw, 'pitch') or _up(3 * bolt['d0'])
    if pitch < 2.2 * bolt['d0'] - 1e-9:
        raise ValueError(f"The bolts stand {_mm(pitch)} mm apart and {bolt['size']} needs at least {_mm(2.2 * bolt['d0'])}")
    return pitch


def _material(raw):
    return str(raw.get('material') or '').strip() or str(raw['member'].get('material') or '')


def _result(bolts, plates, said):
    for part in plates:
        part['properties'] = {**(part.get('properties') or {}), 'Joint': NOT_CHECKED}
    if said:
        plates[0]['warnings'] = [*(plates[0].get('warnings') or []), *said]
    return {'plates': plates, 'parts': [*plates, *bolts]}      # parts: all the joint adds, which is what is drawn


def _edges(solid, spots, way, bolt, said):
    from mtstudio.kernel.geometry_clinch_fasteners import _nearest_edge
    from mtstudio.kernel.geometry_frame import _add, _mul
    from mtstudio.kernel.geometry_hole_alignment import holes_of
    from mtstudio.kernel.geometry_kernel import shape_of
    shape = shape_of(solid)
    holes = holes_of(shape)
    near = min(_nearest_edge(shape, _add(p, _mul(1e-4, way)), way, holes) for p in spots)
    if near < bolt['least'] - 1e-6:
        said.append(f"A bolt stands {_mm(near)} mm from an edge of the part it is bolted to: {bolt['size']} needs {_mm(bolt['least'])}")


# ---------------------------------------------------------------- end plate
def _plate_pattern(raw, beam, bolt):
    """(plate width, its lowest and highest edge, across the web, heights of the rows) of an end plate, all from the middle of the beam."""
    kind = str(raw.get('kind') or PLATE_KINDS[0]).strip()
    if kind not in PLATE_KINDS:
        raise ValueError(f'kind is one of {", ".join(PLATE_KINDS)} (got {kind})')
    rows, half = _count(raw, 'rows', 2, 8), beam['height'] / 2
    room = _up(max(1.5 * bolt['d0'], bolt['washer'] / 2 + 0.005))      # from a flange or a wall to a bolt: the washer and the weld
    if beam['profile'] == 'I':
        width = _length(raw, 'width') or beam['width']
        gauge = _gauge(_length(raw, 'gauge'), beam, bolt, width)
        inner = half - beam['flange'] - room
        if inner < 0:
            raise ValueError(f"The beam is {_mm(beam['height'])} mm high: no {bolt['size']} bolt fits between its flanges")
        heights = _spread(inner, rows, bolt, 'between the flanges')
        low, high = -half - 0.01, half + 0.01
        if kind != PLATE_KINDS[0]:
            heights.append(half + room)
            high = half + room + bolt['edge']
        if kind == PLATE_KINDS[2]:
            heights.append(-half - room)
            low = -high
    elif beam['profile'] in ('SHS', 'RHS', 'CHS'):
        if kind != PLATE_KINDS[0]:
            raise ValueError('On a closed section the bolts stand outside it: set kind to flush')
        gauge = _length(raw, 'gauge') or beam['width'] + 2 * room
        if gauge < beam['width'] + bolt['washer'] - 1e-9:
            raise ValueError(f"The bolts of a closed section stand beside it: at least {_mm(beam['width'] + bolt['washer'])} mm apart (got {_mm(gauge)})")
        width = _length(raw, 'width') or gauge + 2 * bolt['edge']
        heights = _spread(half, rows, bolt, 'beside the section')
        high = half + bolt['edge']
        low = -high
    else:
        raise ValueError(f"End plates are made for I beams and for square, rectangular and round tubes, and the beam is {beam['stock'] or beam['profile']}")
    if width < gauge + 2 * bolt['least'] - 1e-9:
        raise ValueError(f"The plate is {_mm(width)} mm wide and these bolts need {_mm(gauge + 2 * bolt['least'])}")
    return width, low, high, gauge, heights


def op_end_plate_joint(raw):
    from mtstudio.kernel.geometry_frame import _add, _dot, _mul, _sub
    from mtstudio.kernel.geometry_kernel import _num, picked_point
    bolt, beam = _bolt(raw), _beam(raw['member'], 'The beam')
    end = _end_at(beam, picked_point(raw['endAt']))
    thick = _num(raw.get('thickness') or 0.012, 'thickness', positive=True)
    width, low, high, gauge, heights = _plate_pattern(raw, beam, bolt)
    out, side, up = end['way'], beam['side'], beam['up']
    spots = [_add(end['at'], _mul(x, side), _mul(y, up)) for y in heights for x in (-gauge / 2, gauge / 2)]

    def plate(sign):      # -1: on the beam's side of the joint, 1: beyond it
        middle = _add(end['at'], _mul(sign * thick / 2, out), _mul((low + high) / 2, up))
        made = _plate(middle, out, side, width / 2, up, (high - low) / 2, thick, 'end plate', _material(raw))
        return _drilled(made, [(_add(p, _mul((sign - 1) * thick / 2, out)), out) for p in spots], bolt['d0'], 'the plate')
    member, support = _cut_back(raw['member'], end, thick), raw['support']
    plates, said, heads = [plate(-1)], [], [_add(p, _mul(-thick, out)) for p in spots]
    try:
        other = _beam(support, 'The other beam')
    except ValueError:      # any part with a flat face there will do
        other = {'ends': []}
    facing = next((row for row in other['ends'] if _dot(row['way'], out) < -0.99999 and abs(_dot(_sub(row['at'], end['at']), out)) < 5e-4
                   and math.dist(row['at'], end['at']) < max(width, high - low)), None)
    if facing:      # two beams end to end: each gets its plate
        if math.dist(facing['at'], end['at']) > 5e-4 or abs(other['height'] - beam['height']) > 1e-6 or abs(other['width'] - beam['width']) > 1e-6:
            raise ValueError('The two beams do not meet end to end: they need the same section and one middle line')
        support = _cut_back(support, _square(facing), thick)
        plates.append(plate(1))
        bolts = _bolted(raw, plates, heads, out)
    else:
        support = _drilled(support, [(p, out) for p in spots], bolt['d0'], 'the part it is bolted to')
        bolts = _bolted(raw, [plates[0], support], heads, out)
        _edges(support, spots, out, bolt, said)
    _clashes(bolts, [member, support, *plates], said)
    return {'member': member, 'support': support, **_result(bolts, plates, said), 'count': len(spots)}


# ---------------------------------------------------------------- splice
def _in_line(raw):
    """(first beam, second beam, the end of the first, the gap between the two) of two beams that run on in one line."""
    from mtstudio.kernel.geometry_frame import _dot, _mul, _sub
    one, two = _beam(raw['member'], 'The first beam'), _beam(raw['other'], 'The second beam')
    for beam in (one, two):
        _needs_web(beam, 'A splice', 'Use End plate joint: click the end of the first beam and take the second one as the part it is bolted to')
    if one['profile'] != two['profile'] or any(abs(one[key] - two[key]) > 1e-6 for key in ('width', 'height', 'web', 'flange')):
        raise ValueError(f"The two beams are not the same section ({one['stock']} and {two['stock']}): a splice with straight plates needs equal sections")
    a, b = min(((p, q) for p in one['ends'] for q in two['ends']), key=lambda pair: math.dist(pair[0]['at'], pair[1]['at']))
    along = a['way']
    if _dot(along, b['way']) > -0.99999 or abs(_dot(one['up'], two['up'])) < 0.99999:
        raise ValueError('The two beams do not run on in one line with their flanges level')
    if one['profile'] == 'channel' and one['open'] * two['open'] * _dot(one['side'], two['side']) < 0.99999:
        raise ValueError('The two channels open to different sides: turn one of them round (mirror, or turn it by 180 degrees)')
    away = _sub(b['at'], a['at'])
    gap = _dot(away, along)
    off = math.dist(away, _mul(gap, along))
    if off > 5e-4:
        raise ValueError(f'The middle lines of the two beams are {_mm(off)} mm apart: line them up first')
    if gap < -1e-6:
        raise ValueError(f'The two beams run {_mm(-gap)} mm into each other')
    _square(a), _square(b)
    return one, two, a, max(gap, 0.0)


def op_splice_joint(raw):
    from mtstudio.kernel.geometry_frame import _add, _dot, _mul, _sub
    bolt = _bolt(raw)
    one, _, end, gap = _in_line(raw)
    which = str(raw.get('plates') or SPLICES[0]).strip()
    if which not in SPLICES:
        raise ValueError(f'plates is one of {", ".join(SPLICES)} (got {which})')
    said = [f'The gap between the two beams is {_mm(gap)} mm'] if gap > 0.02 else []
    stock = lambda least: next((t / MM for t in PLATES if t / MM >= least - 1e-9), least)
    along, side, up = end['way'], one['side'], one['up']
    middle, pitch = _add(end['at'], _mul(gap / 2, along)), _pitch(raw, bolt)
    places = lambda count: [gap / 2 + bolt['edge'] + pitch * k for k in range(count)]
    plates, jobs = [], []      # jobs: (the plates of one stack, where the heads go, the holes in the beams, the way of the bolts)
    if which != 'web':
        rows, thick = places(_count(raw, 'flangeBolts', 2, 10)), _length(raw, 'flangePlate') or stock(one['flange'])
        if one['profile'] == 'channel':
            across = [one['open'] * (_one_row(_length(raw, 'gauge'), one, bolt) - one['width'] / 2)]
            if one['stock'].startswith('UPN'):
                said.append('The flanges of a UPN slope on the inside: put sloped washers under the nuts there. They are drawn flat')
        else:
            half_gauge = _gauge(_length(raw, 'gauge'), one, bolt, one['width'], _root(one['solid'])) / 2
            across = [-half_gauge, half_gauge]
        for sign in (1.0, -1.0):
            out = _mul(sign, up)
            face = _add(middle, _mul(one['height'] / 2, out))
            spots = [_add(face, _mul(s * x, along), _mul(y, side)) for s in (-1, 1) for x in rows for y in across]
            heads, into = [_add(p, _mul(thick, out)) for p in spots], _mul(-1.0, out)
            made = _plate(_add(face, _mul(thick / 2, out)), out, along, rows[-1] + bolt['edge'], side, one['width'] / 2, thick, 'flange splice plate', _material(raw))
            plates.append(_drilled(made, [(p, into) for p in heads], bolt['d0'], 'the plate'))
            jobs.append(([len(plates) - 1], heads, [(p, into) for p in spots], up))
    if which != 'flanges':
        rows, across, thick = _count(raw, 'webRows', 2, 10), places(_count(raw, 'webBolts', 1, 10)), _length(raw, 'webPlate') or stock(max(0.005, one['web'] / 2))
        room = one['height'] / 2 - one['flange'] - _root(one['solid'])
        half = math.floor(room / 0.0025 + 1e-6) * 0.0025
        if half < bolt['edge']:
            raise ValueError(f"The web is {_mm(2 * room)} mm high between its roundings: no {bolt['size']} bolt fits in it")
        heights = _spread(half - bolt['edge'], rows, bolt, 'in the web')
        centre = _add(middle, _mul(one['webAt'], side))
        spots = [_add(centre, _mul(s * x, along), _mul(y, up)) for s in (-1, 1) for x in across for y in heights]
        for sign in (1.0, -1.0):
            out = _mul(sign, side)
            made = _plate(_add(centre, _mul(one['web'] / 2 + thick / 2, out)), out, along, across[-1] + bolt['edge'], up, half, thick, 'web splice plate', _material(raw))
            plates.append(_drilled(made, [(_add(p, _mul(one['web'] / 2 + thick, out)), _mul(-1.0, out)) for p in spots], bolt['d0'], 'the plate'))
        jobs.append(([len(plates) - 2, len(plates) - 1], [_add(p, _mul(one['web'] / 2 + thick, side)) for p in spots],
                     [(_add(p, _mul(one['web'] / 2, side)), _mul(-1.0, side)) for p in spots], side))
    holes = [hole for _, _, rows, _ in jobs for hole in rows]
    of_side = lambda sign: [hole for hole in holes if sign * _dot(_sub(hole[0], middle), along) > 0]
    member, other = _drilled(raw['member'], of_side(-1), bolt['d0'], 'the first beam'), _drilled(raw['other'], of_side(1), bolt['d0'], 'the second beam')
    bolts = [part for index, heads, _, way in jobs for part in _bolted(raw, [*(plates[k] for k in index), member, other], heads, way)]
    _clashes(bolts, [member, other, *plates], said)
    return {'member': member, 'other': other, **_result(bolts, plates, said), 'count': len(holes)}


def _root(solid):
    """The rounding between web and flange: of the standard size, also when the member is drawn with sharp corners, or else as it is drawn."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Cylinder
    from mtstudio.kernel.geometry_frame import _base_member
    from mtstudio.kernel.geometry_frame_sections import profile_row
    from mtstudio.kernel.geometry_kernel import _unique_faces, build_shape, spec_of
    stock = (solid.get('properties') or {}).get('Stock', '')
    try:
        row = profile_row(stock)[1]
        known = row.get('rootRadius') or (row['flange'] if stock.startswith('UPN') else 0.0)      # DIN 1026-1: the rounding of a UPN is as large as its flange is thick
    except ValueError:
        known = None
    if known:
        return known
    found = [BRepAdaptor_Surface(face) for face in _unique_faces(build_shape(_base_member(spec_of(solid))))]
    return max((surface.Cylinder().Radius() for surface in found if surface.GetType() == GeomAbs_Cylinder), default=0.0)


# ---------------------------------------------------------------- clip angles
def op_clip_angle_joint(raw):
    from mtstudio.kernel.geometry_frame import _add, _mul, library_profile
    from mtstudio.kernel.geometry_kernel import picked_point
    bolt, beam = _bolt(raw), _beam(raw['member'], 'The beam')
    _needs_web(beam, 'A clip angle joint', 'Use End plate joint')
    end = _end_at(beam, picked_point(raw['endAt']))
    name, (profile, width, height, thick, _) = library_profile(str(raw.get('angle') or 'L 80x80x8'))
    if profile != 'angle':
        raise ValueError(f'angle is an L size, such as L 80x80x8 (got {name})')
    gap, rows, pitch = _length(raw, 'gap'), _count(raw, 'rows', 2, 10), _pitch(raw, bolt)
    leg, foot = max(width, height), min(width, height)      # the long leg on the web, the short one on the support
    long = (rows - 1) * pitch + 2 * bolt['edge']
    room = beam['height'] - 2 * beam['flange'] - 2 * _root(raw['member'])
    if long > room + 1e-9:
        raise ValueError(f'{rows} rows make the angles {_mm(long)} mm long and the web is {_mm(room)} mm high between its roundings: take fewer rows or a smaller bolt')
    on_web, on_foot = leg - bolt['edge'], foot - bolt['edge']
    least = bolt['edge'] + thick + bolt['washer'] / 2 + 0.002
    if foot < least - 1e-9:
        raise ValueError(f"A {_mm(foot)} mm leg is too short for {bolt['size']}: it needs at least {_mm(least)} mm, or the washer stands on the rounding")
    if on_web - gap < bolt['least'] - 1e-9:
        raise ValueError(f"With a gap of {_mm(gap)} mm the bolts stand {_mm(on_web - gap)} mm from the end of the beam and need {_mm(bolt['least'])}")
    out, side, up, half = end['way'], beam['side'], beam['up'], beam['web'] / 2
    heights = [pitch * (k - (rows - 1) / 2) for k in range(rows)]
    web_end = _add(end['at'], _mul(beam['webAt'], side))      # the middle of the web at the joint
    web = [_add(web_end, _mul(-on_web, out), _mul(y, up)) for y in heights]
    plates, inner = [], []
    for sign in (1.0, -1.0):
        way = _mul(sign, side)
        at = lambda back, across: _add(web_end, _mul(-back, out), _mul(half + across, way))
        made = _piece([at(0, 0), at(leg, 0), at(leg, thick), at(thick, thick), at(thick, foot), at(0, foot)], up, long, '', _material(raw),
                      {'Stock': name, 'Cut length': f'{MM * long:.1f} mm', 'End cuts': '0 / 0'})
        spots = [_add(at(thick, on_foot), _mul(y, up)) for y in heights]
        made = _drilled(made, [*((_add(p, _mul(half + thick, way)), _mul(-1.0, way)) for p in web), *((p, out) for p in spots)], bolt['d0'], 'the angle')
        plates.append(made)
        inner += spots
    member = _cut_back(raw['member'], end, gap) if gap else raw['member']
    member = _drilled(member, [(_add(p, _mul(half, side)), _mul(-1.0, side)) for p in web], bolt['d0'], 'the beam')
    faces, said = [_add(p, _mul(thick, out)) for p in inner], []
    support = _drilled(raw['support'], [(p, out) for p in faces], bolt['d0'], 'the part it is bolted to')
    bolts = [*_bolted(raw, [plates[0], member, plates[1]], [_add(p, _mul(half + thick, side)) for p in web], side), *_bolted(raw, [*plates, support], inner, out)]
    _edges(support, faces, out, bolt, said)
    _clashes(bolts, [member, support, *plates], said)
    return {'member': member, 'support': support, **_result(bolts, plates, said), 'count': len(web) + len(faces)}
