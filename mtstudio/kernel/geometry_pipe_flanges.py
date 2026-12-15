"""Flanges by standard and class, and the flange joint: two flanges, a gasket and the bolts (audit TR-103, TR-104, 2026-12-14).

The sizes are in `Standard Library/Specs/flange_tables.json`: EN 1092-1 PN10, PN16, PN25 and PN40 (weld neck type 11, plate type 01, blind type 05) and ASME
B16.5 Class 150 and 300 (weld neck, slip-on, blind). A file of the same name in User Library/Specs adds standards. A flange is looked up by the nominal bore of
the pipe it goes on, so an EN pipe can carry an ASME flange. Bolt holes straddle the centre lines (EN 1092-1 and ASME B16.5): no hole is straight above the
pipe, so every flange on a line fits the next one.

`pipe_turned` is the one build op here: a profile turned round the pipe's axis, with a ring of holes. Every record (`pipe_part`) says what the piece is, where it
meets its neighbours and how, for the line list, the PCF file, the spools and the route check."""
from __future__ import annotations

import math

from mtstudio.kernel.geometry_pipes import _add, _mul, _pack, _sized, _sub, _unit, nominal_bore

MM = 1000.0
TYPES = ('weld neck', 'slip-on')
JOINTS = ('pipe to pipe', 'to a flange', 'blind end')
# bolting above the M20 the fastener tables stop at: size -> (pitch, head height k ISO 4017, across flats s, nut height m ISO 4032, washer bore, outside, thickness ISO 7089)
BIG = {'M24': (3.0, 15.0, 36.0, 21.5, 25.0, 44.0, 4.0), 'M27': (3.0, 17.0, 41.0, 23.8, 28.0, 50.0, 4.0), 'M30': (3.5, 18.7, 46.0, 25.6, 31.0, 56.0, 4.0)}
# heavy hex nuts of ASME B18.2.2: size -> (diameter, across flats, height), inches
HEAVY = {'1/2': (0.5, 7 / 8, 31 / 64), '5/8': (0.625, 17 / 16, 39 / 64), '3/4': (0.75, 1.25, 47 / 64), '7/8': (0.875, 23 / 16, 55 / 64), '1': (1.0, 1.625, 63 / 64),
         '1-1/8': (1.125, 29 / 16, 71 / 64)}
SPARE = 3.0      # millimetres of gasket the stud lengths of ASME B16.5 already allow for


def flange_standards():
    return list(_pack('flange_tables.json'))


def flange_row(standard, size='', outside=0.0, pipe_size=''):
    """(size name, the row, the standard's entry): by name, or by the nominal bore of the pipe."""
    pack = _pack('flange_tables.json')
    standard = str(standard or '').strip() or 'EN 1092-1 PN16'
    if standard not in pack:
        raise ValueError(f"The flange standard must be one of: {', '.join(pack)}")
    entry, size = pack[standard], str(size or '').strip()
    if not size:
        size = nominal_bore(outside, pipe_size)
        usual = _pack('pipe_sizes.json')['EN 10220 normal wall']['sizes'].get(f'DN{size}')
        if usual and abs(usual[0] - outside * MM) > 0.06 * usual[0]:      # a 25 mm tube is not a DN25 pipe
            size = ''
        found = next((name for name, row in entry['sizes'].items() if f"{row['bore']:g}" == size), None)
        if found is None:
            raise ValueError(f"{standard} has no flange here for a pipe of {outside * MM:g} mm. Sizes: {', '.join(entry['sizes'])}")
        return found, entry['sizes'][found], entry
    if size in entry['sizes']:
        return size, entry['sizes'][size], entry
    bore = nominal_bore(0.0, size)       # DN50 asked of a standard that says NPS 2
    found = next((name for name, row in entry['sizes'].items() if f"{row['bore']:g}" == bore), None)
    if found is None:
        raise ValueError(f"{standard} has no flange {size} here. Sizes: {', '.join(entry['sizes'])}")
    return found, entry['sizes'][found], entry


# ---------------------------------------------------------------- frames
def up_of(direction, angle=0.0):
    """The way up across a pipe that runs along `direction` (along x for one that runs vertically), turned by `angle` round it: as Route station measures it."""
    d = _unit(direction)
    world = [0.0, 0.0, 1.0] if abs(d[2]) < 0.99 else [1.0, 0.0, 0.0]
    up = _unit(_sub(world, _mul(sum(a * b for a, b in zip(world, d)), d)))
    side = cross(d, up)
    return _add(_mul(math.cos(angle), up), _mul(math.sin(angle), side))


def cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _bolt_places(centre, direction, up, count, circle):
    side = cross(direction, up)
    for k in range(count):
        turn = 2 * math.pi * (k + 0.5) / count
        yield _add(centre, _add(_mul(circle / 2 * math.cos(turn), up), _mul(circle / 2 * math.sin(turn), side)))


# ---------------------------------------------------------------- build ops
def make_turned(s):
    """`profile`, corners (radius, height), turned round the axis at `at` along `dir`; `holes` ({circle, count, hole, from, to}) are drilled through it."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakeRevol
    from OCP.gp import gp_Ax1, gp_Ax2, gp_Dir, gp_Pnt
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _single_solid
    at, d, up = s['at'], s['dir'], s['up']
    polygon = BRepBuilderAPI_MakePolygon()
    for radius, height in s['profile']:
        polygon.Add(gp_Pnt(*_add(at, _add(_mul(radius, up), _mul(height, d)))))
    polygon.Close()
    shape = BRepPrimAPI_MakeRevol(BRepBuilderAPI_MakeFace(polygon.Wire(), True).Face(), gp_Ax1(gp_Pnt(*at), gp_Dir(*d))).Shape()
    holes = s.get('holes')
    for place in _bolt_places(at, d, up, holes['count'], holes['circle']) if holes else ():
        drill = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*_add(place, _mul(holes['from'] - 1e-4, d))), gp_Dir(*d)), holes['hole'] / 2, holes['to'] - holes['from'] + 2e-4).Shape()
        shape = _boolean_shape('difference', shape, drill)
    return _single_solid(shape, 'turned part')


def make_bolting(s):
    """A hex bolt, stud, nut or washer of the sizes given: its seat at `at`, the shank along `dir`."""
    from mtstudio.kernel.geometry_hardware import _cylinder, _hex_prism
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _single_solid
    at, d, kind = s['at'], s['dir'], s['kind']
    if kind == 'stud':
        shape = _cylinder(at, d, 0.0, s['length'], s['d'] / 2)
    elif kind == 'bolt':
        shape = _boolean_shape('union', _hex_prism(at, d, -s['k'], 0.0, s['s']), _cylinder(at, d, 0.0, s['length'], s['d'] / 2))
    elif kind == 'nut':
        shape = _boolean_shape('difference', _hex_prism(at, d, 0.0, s['m'], s['s']), _cylinder(at, d, -0.0005, s['m'] + 0.0005, s['d'] / 2))
    else:
        shape = _boolean_shape('difference', _cylinder(at, d, 0.0, s['h'], s['outside'] / 2), _cylinder(at, d, -0.0005, s['h'] + 0.0005, s['bore'] / 2))
    return _single_solid(shape, 'bolting')


def turned(at, direction, profile, up=None, holes=None):
    from mtstudio.kernel.geometry_kernel import native_solid
    spec = {'op': 'pipe_turned', 'at': list(at), 'dir': list(direction), 'up': list(up or up_of(direction)), 'profile': [[float(r), float(z)] for r, z in profile]}
    return native_solid({**spec, 'holes': holes} if holes else spec)


def dressed(solid, material, properties, part, ports=()):
    """A finished piece: its material, its line of the parts list, its ports and its piping record."""
    from mtstudio.kernel.geometry_kernel import op_assign_material
    material = str(material or '').strip()
    solid = op_assign_material({'solid': solid, 'material': material}) if material else solid
    line = part.get('line') or ''
    solid['properties'] = {**properties, **({'Line': line} if line else {})}
    solid['pipe_part'] = {'line': line, 'description': properties.get('Description', ''), **part}
    if ports:
        solid['ports'] = [{'standard': '', 'stub': 0.0, 'kind': 'pipe', **port} for port in ports]
    return solid


# ---------------------------------------------------------------- flanges
def face_to_end(row, kind, wall=0.0):
    """How far the pipe's end is from the flange's raised face, in metres: the whole flange for a weld neck; a slip-on takes the pipe in, one wall short of its face."""
    return wall if kind == 'slip-on' else row['neck']['length'] / MM


def flange_at(standard, size, row, kind, end, direction, od, wall, up, material, line=''):
    """A flange on a pipe that ends at `end`, running along `direction` into it."""
    outer, circle, hole, face, rise = (row[key] / MM for key in ('outside', 'circle', 'hole', 'face', 'raise'))
    if kind not in TYPES:
        raise ValueError(f"The flange type must be one of: {', '.join(TYPES)}")
    if kind == 'weld neck':
        thick, length, hub = (row['neck'][key] / MM for key in ('thick', 'length', 'hub'))
        inside, back = od / 2 - wall, 0.0
        if od > face:
            raise ValueError(f'A pipe of {od * MM:g} mm does not fit a flange {standard} {size}: choose the flange of its own size')
        level = max((length - thick) * 0.25, 0.001)
        profile = [(inside, 0), (od / 2, 0), (od / 2, level), (max(hub, od) / 2, length - thick), (outer / 2, length - thick), (outer / 2, length - rise), (face / 2, length - rise), (face / 2, length), (inside, length)]
    else:
        slip = row.get('slip')
        thick, bore = slip['thick'] / MM, slip['bore'] / MM
        length, hub = slip.get('length', slip['thick']) / MM, slip.get('hub', 0) / MM
        if od > bore or bore - od > 0.006:
            raise ValueError(f'A pipe of {od * MM:g} mm does not fit the bore of {bore * MM:g} mm in a slip-on flange {standard} {size}')
        inside, back = bore / 2, length - face_to_end(row, kind, wall)
        start = [(inside, 0), (hub / 2, 0), (hub / 2, length - thick)] if hub else [(inside, 0)]
        profile = [*start, (outer / 2, length - thick), (outer / 2, length - rise), (face / 2, length - rise), (face / 2, length), (inside, length)]
    at = _add(end, _mul(-back, direction))
    solid = turned(at, direction, profile, up, {'circle': circle, 'count': row['holes'], 'hole': hole, 'from': length - thick, 'to': length})
    seat = _add(at, _mul(length, direction))
    name = f'FLANGE {standard} {size}' + (' slip-on' if kind == 'slip-on' else '')
    words = f"{'Weld-neck' if kind == 'weld neck' else 'Slip-on'} flange {standard} {size}, {row['holes']} x {hole * MM:g} mm holes on {circle * MM:g} mm"
    return dressed(solid, material, {'Part number': name, 'Description': words, 'Standard': standard},
                   {'kind': 'flange', 'type': kind, 'start': list(end), 'end': seat, 'direction': list(direction), 'ends': ['BW' if kind == 'weld neck' else 'SO', 'FL'], 'outsideDiameter': od, 'wall': wall,
                    'size': f"DN{row['bore']:g}", 'skey': 'FLWN' if kind == 'weld neck' else 'FLSO', 'line': line, 'flangeThickness': thick},
                   [{'name': 'pipe', 'position': list(end), 'direction': _mul(-1, direction), 'size': od},
                    {'name': 'face', 'position': seat, 'direction': list(direction), 'size': od, 'kind': 'flange', 'standard': f'{standard} {size}'}])


def blind_at(standard, size, row, face_at, direction, od, up, material, line=''):
    """A blind flange: its raised face at `face_at`, its back toward `direction`."""
    if not row.get('blind'):
        raise ValueError(f'The blind flange {standard} {size} is not in the table (Specs/flange_tables.json): its thickness is not confirmed. Choose another class or size')
    thick, outer, circle, hole, face, rise = row['blind']['thick'] / MM, *(row[key] / MM for key in ('outside', 'circle', 'hole', 'face', 'raise'))
    profile = [(0, 0), (face / 2, 0), (face / 2, rise), (outer / 2, rise), (outer / 2, thick), (0, thick)]
    solid = turned(face_at, direction, profile, up, {'circle': circle, 'count': row['holes'], 'hole': hole, 'from': 0.0, 'to': thick})
    return dressed(solid, material, {'Part number': f'BLIND FLANGE {standard} {size}', 'Description': f'Blind flange {standard} {size}', 'Standard': standard},
                   {'kind': 'blind', 'start': list(face_at), 'end': _add(face_at, _mul(thick, direction)), 'direction': list(direction), 'ends': ['FL', ''], 'outsideDiameter': od, 'wall': 0.0,
                    'size': f"DN{row['bore']:g}", 'skey': 'FLBL', 'line': line, 'flangeThickness': thick},
                   [{'name': 'face', 'position': list(face_at), 'direction': _mul(-1, direction), 'size': od, 'kind': 'flange', 'standard': f'{standard} {size}'}])


def gasket_at(entry, size, row, start, direction, thickness, material, od, up, line=''):
    inside, outside = (value / 2 / MM for value in row['gasket'])
    solid = turned(start, direction, [(inside, 0), (outside, 0), (outside, thickness), (inside, thickness)], up)
    name = entry['gasketStandard']
    return dressed(solid, material, {'Part number': f"GASKET {name} {size} {thickness * MM:g} mm {material}", 'Standard': name.replace(' IBC', ''),
                                     'Description': f"Flat gasket {name} {size}, {row['gasket'][0]:g} x {row['gasket'][1]:g} x {thickness * MM:g} mm, {material}"},
                   {'kind': 'gasket', 'start': list(start), 'end': _add(start, _mul(thickness, direction)), 'direction': list(direction), 'ends': ['FL', 'FL'], 'outsideDiameter': od, 'wall': 0.0,
                    'size': f"DN{row['bore']:g}", 'line': line})


def bolting(entry, row, first, direction, up, stack, extra, grade='', line='', od=0.0, gasket=None):
    """The bolts of one joint: from the back of the first flange at `first` along the pipe, through a `stack` of metal and gasket. `extra` is what the stack has
    above two flanges of this table and a gasket of 3 mm (it lengthens the tabulated studs). Returns the solids and what one bolt is."""
    from mtstudio.kernel import geometry_hardware as hw
    from mtstudio.kernel.geometry_fastener_grades import marked
    from mtstudio.kernel.geometry_kernel import native_solid
    size, count, out = row['bolt'], row['holes'], []
    stack_mm = stack * MM
    middle = list(gasket or _add(first, _mul(stack / 2, direction)))
    iso = entry.get('bolts') != 'ASME'
    if iso:
        if size in BIG:
            pitch, k, flats, m, bore, outside, h = BIG[size]
        else:
            (flats, k), (_, m), (bore, outside, h), pitch = hw.BOLTS[size], hw.NUTS[size], hw.WASHERS[size], hw.HOLES[size][1]
        d = float(size[1:])
        length = hw.standard_length(stack_mm + 2 * h + m + 2 * pitch, 'M20')
        words, number, grade = f'Hex bolt ISO 4017 {size} x {length:g}', f'ISO 4017 {size}x{length:g}', str(grade or '').strip() or '8.8'
    else:
        inch, flats, m = (value * 25.4 for value in HEAVY[size])
        d, length = inch, 5 * math.ceil((row['stud'] + max(0.0, extra * MM)) / 5 - 1e-9)
        if length < stack_mm + 2 * m:
            length = 5 * math.ceil((stack_mm + 2 * m + 4) / 5)
        grade = str(grade or '').strip() or 'A193 B7'
        words, number = f'Stud bolt {size} in x {length:g} mm, {grade}', f'STUD {size} x {length:g} {grade}'
    record = {'kind': 'bolt', 'position': middle, 'direction': list(direction), 'outsideDiameter': od, 'wall': 0.0, 'size': f"DN{row['bore']:g}", 'line': line}
    bolt = {'diameter': d, 'length': length, 'quantity': count, 'number': f'{number} {grade}' if iso else number, 'description': words + (f' {grade}, nut ISO 4032, 2 washers ISO 7089' if iso else ', 2 heavy hex nuts ASME B18.2.2')}

    def add(kind, spec, number, words, part, strength=''):
        solid = native_solid({'op': 'pipe_bolting', 'kind': kind, 'dir': list(direction), **spec})
        piece = dressed(solid, 'Steel', {'Part number': number, 'Description': words, 'Standard': ' '.join(number.split()[:2]) if iso else 'ASME B16.5' if kind == 'stud' else 'ASME B18.2.2'}, {**record, 'part': part})
        out.append(marked(piece, 'screw' if kind == 'bolt' else kind, strength) if iso and strength else piece)
    for k_, place in enumerate(_bolt_places(first, direction, up, count, row['circle'] / MM)):
        along = lambda mm: _add(place, _mul(mm / MM, direction))
        set_of = {'bolt': bolt} if k_ == 0 else {}      # the first bolt of a joint carries the record of the whole set, for the PCF file
        if iso:
            add('bolt', {'at': along(-h), 'length': length / MM, 'k': k / MM, 's': flats / MM, 'd': d / MM}, number, 'Hex head bolt', 'bolt', grade)
            add('washer', {'at': along(-h), 'h': h / MM, 'outside': outside / MM, 'bore': bore / MM}, f'ISO 7089 {size}', 'Plain washer', 'washer', grade)
            add('washer', {'at': along(stack_mm), 'h': h / MM, 'outside': outside / MM, 'bore': bore / MM}, f'ISO 7089 {size}', 'Plain washer', 'washer', grade)
            add('nut', {'at': along(stack_mm + h), 'm': m / MM, 's': flats / MM, 'd': d / MM}, f'ISO 4032 {size}', 'Hex nut', 'nut', grade)
            lead = out[-4]
        else:
            add('stud', {'at': along((stack_mm - length) / 2), 'length': length / MM, 'd': d / MM}, number, words, 'bolt')
            add('nut', {'at': along(-m), 'm': m / MM, 's': flats / MM, 'd': d / MM}, f'HEAVY HEX NUT {size} ASME B18.2.2', 'Heavy hex nut', 'nut')
            add('nut', {'at': along(stack_mm), 'm': m / MM, 's': flats / MM, 'd': d / MM}, f'HEAVY HEX NUT {size} ASME B18.2.2', 'Heavy hex nut', 'nut')
            lead = out[-3]
        lead['pipe_part'].update(set_of)
    return out, bolt


def gasket_of(raw, entry):
    from mtstudio.kernel.geometry_kernel import _num
    thickness = _num(raw.get('gasketThickness', 0.0), 'gasketThickness', nonnegative=True) or entry['gasketThickness'] / MM
    return str(raw.get('gasket') or 'EPDM').strip(), thickness


def pipe_flange(raw):
    """One flange on the end of a pipe."""
    from mtstudio.kernel.geometry_splines import _place
    raw, _ = _sized({**raw, 'radius': raw.get('radius') or 1.0})
    od, wall = float(raw['outsideDiameter']), float(raw.get('wall') or 0)
    standard = str(raw.get('flangeStandard') or '').strip() or 'EN 1092-1 PN16'
    size, row, _ = flange_row(standard, raw.get('flangeSize'), od, raw.get('size'))
    at, direction = _place(raw)
    return flange_at(standard, size, row, str(raw.get('flangeType') or 'weld neck').strip().lower(), at, direction, od, wall, up_of(direction), raw.get('material'))


# ---------------------------------------------------------------- the joint
def cut_pipe(raw, at, half, what):
    """The pipes of `header` cut for a piece `half` metres long each way from `at`: (pipes, line tag). With none given nothing is cut."""
    from mtstudio.kernel.geometry_pipe_header import cut_header
    header, line = list(raw.get('header') or []), str(raw.get('line') or '').strip()
    if not header:
        return header, line
    try:
        header, found = cut_header(header, at, half)
    except ValueError as error:
        raise ValueError(str(error).replace('The branch', what))
    return header, line or found


def at_end(route, distance, length):
    """The middle of a piece `length` long that ends where the route does, at the end nearer to `distance`: (middle, the way out of the pipe)."""
    from mtstudio.kernel.geometry_pipes import _curve_points
    points = _curve_points(route)
    total = sum(math.dist(a, b) for a, b in zip(points, points[1:]))
    end, before = (points[0], points[1]) if distance < total / 2 else (points[-1], points[-2])
    out = _unit(_sub(end, before))
    return _add(end, _mul(-length / 2, out)), out


def flange_joint(raw):
    """Two flanges, a gasket and the bolts in a pipe: the pipe is cut for them. `joint` 'to a flange' puts one flange, gasket and bolts where the route ends, on the
    flange that is there (a pump's, a tank's); 'blind end' closes the end with a blind flange."""
    from mtstudio.kernel.geometry_kernel import _num
    from mtstudio.kernel.geometry_splines import _station
    raw, _ = _sized({**raw, 'radius': raw.get('radius') or 1.0})
    if not float(raw.get('outsideDiameter') or 0):
        raise ValueError('A flange joint needs the size of the pipe: give standard and size')
    od, wall = float(raw['outsideDiameter']), float(raw.get('wall') or 0)
    kind = str(raw.get('flangeType') or 'weld neck').strip().lower()
    joint = str(raw.get('joint') or JOINTS[0]).strip().lower()
    if joint not in JOINTS:
        raise ValueError(f"joint must be one of: {', '.join(JOINTS)}")
    if kind not in TYPES:
        raise ValueError(f"The flange type must be one of: {', '.join(TYPES)}")
    standard = str(raw.get('flangeStandard') or '').strip() or 'EN 1092-1 PN16'
    size, row, entry = flange_row(standard, raw.get('flangeSize'), od, raw.get('size'))
    material, (gasket, thickness) = raw.get('material') or 'Steel', gasket_of(raw, entry)
    reach, thick = face_to_end(row, kind, wall), row['neck' if kind == 'weld neck' else 'slip']['thick'] / MM
    distance, turn = _num(raw.get('distance', 0.0), 'distance', nonnegative=True), _num(raw.get('angle', 0.0), 'angle')
    if joint == JOINTS[0]:
        middle, way, _ = _station(raw['route'], distance, 0.0)
        half, seat, other = reach + thickness / 2, _add(middle, _mul(-thickness / 2, way)), thick
    else:
        if joint == 'blind end' and not row.get('blind'):
            blind_at(standard, size, row, [0, 0, 0], [0, 0, 1], od, [1, 0, 0], '')      # says why not
        beyond = row['blind']['thick'] / MM if joint == 'blind end' else 0.0
        length = reach + thickness + beyond
        middle, way = at_end(raw['route'], distance, length)
        half, seat = length / 2, _add(middle, _mul(reach - length / 2, way))
        other = beyond or _num(raw.get('matingThickness', 0.0), 'matingThickness', nonnegative=True) or thick
    up = up_of(way, turn)
    header, line = cut_pipe(raw, middle, half, 'The flange joint')
    parts = [flange_at(standard, size, row, kind, _add(seat, _mul(-reach, way)), way, od, wall, up, material, line),
             gasket_at(entry, size, row, seat, way, thickness, gasket, od, up, line)]
    beyond_gasket = _add(seat, _mul(thickness, way))
    if joint == JOINTS[0]:
        parts.append(flange_at(standard, size, row, kind, _add(beyond_gasket, _mul(reach, way)), _mul(-1, way), od, wall, up, material, line))
    elif joint == 'blind end':
        parts.append(blind_at(standard, size, row, beyond_gasket, way, od, up, material, line))
    bolts, bolt = bolting(entry, row, _add(seat, _mul(-thick, way)), way, up, thick + thickness + other, thickness - SPARE / MM + other - thick, raw.get('grade'), line, od, _add(seat, _mul(thickness / 2, way)))
    return {'parts': parts + bolts, 'header': header, 'length': 2 * half, 'bolts': f"{bolt['quantity']} x {bolt['number']}"}
