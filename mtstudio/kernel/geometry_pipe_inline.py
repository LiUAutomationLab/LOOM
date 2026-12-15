"""Parts set in a line: a valve, a meter, a strainer (audit TR-109, 2026-12-14).

`place_in_line` takes any part with two ports that face opposite ways, turns it into the line at a distance along the route, cuts the pipe for it and joins it: to
flanged ports with a flange, a gasket and bolts on each side, to pipe ports with a butt weld. `pipe_valve` does the same with a valve of standard length: the
length between its faces is from the standard, its outline is a stand-in."""
from __future__ import annotations

import math

from mtstudio.kernel.geometry_pipe_flanges import MM, SPARE, TYPES, bolting, cross, cut_pipe, dressed, face_to_end, flange_at, flange_row, flange_standards, gasket_at, gasket_of, up_of
from mtstudio.kernel.geometry_pipes import _add, _mul, _pack, _sized, _sub, _unit

VALVES = {'gate': 'VTFL', 'globe': 'VGFL', 'ball': 'VBFL', 'check': 'VCFL', 'butterfly': 'VYFL'}
WHAT = {'valve': 'valve', 'instrument': 'instrument', 'other': 'inline'}


def _sides(raw, od, wall, length, middle, way, up, line, chosen, wafer=False):
    """The flange, gasket and bolts on each side of a flanged part `length` long round `middle`. A part held between the flanges (wafer) has one set of long bolts."""
    size, row, entry, standard, kind = chosen
    gasket, thickness = gasket_of(raw, entry)
    reach, thick = face_to_end(row, kind, wall), row['neck' if kind == 'weld neck' else 'slip']['thick'] / MM
    material, out = raw.get('material') or 'Steel', []
    for sign in (-1, 1):
        into = _mul(-sign, way)      # the way the pipe of this side runs into its flange
        seat = _add(middle, _mul(sign * (length / 2 + thickness), way))
        out.append(flange_at(standard, size, row, kind, _add(seat, _mul(sign * reach, way)), into, od, wall, up, material, line))
        out.append(gasket_at(entry, size, row, seat, into, thickness, gasket, od, up, line))
        if not wafer:
            out += bolting(entry, row, _add(seat, _mul(-thick, into)), into, up, 2 * thick + thickness, thickness - SPARE / MM, raw.get('grade'), line, od, _add(seat, _mul(thickness / 2, into)))[0]
    if wafer:
        stack = 2 * thick + 2 * thickness + length
        out += bolting(entry, row, _add(middle, _mul(-stack / 2, way)), way, up, stack, 2 * thickness + length - SPARE / MM, raw.get('grade'), line, od, middle)[0]
    return out


def _flanging(raw, od):
    standard, kind = str(raw.get('flangeStandard') or '').strip() or 'EN 1092-1 PN16', str(raw.get('flangeType') or 'weld neck').strip().lower()
    if kind not in TYPES:
        raise ValueError(f"The flange type must be one of: {', '.join(TYPES)}")
    size, row, entry = flange_row(standard, '', od, raw.get('size'))
    return size, row, entry, standard, kind


def _station_of(raw):
    from mtstudio.kernel.geometry_kernel import _num
    from mtstudio.kernel.geometry_splines import _station
    raw, _ = _sized({**raw, 'radius': raw.get('radius') or 1.0})
    if not float(raw.get('outsideDiameter') or 0):
        raise ValueError('The size of the pipe is needed: give standard and size, or take the route from a Line class')
    middle, way, _ = _station(raw['route'], _num(raw.get('distance', 0.0), 'distance', nonnegative=True), 0.0)
    return raw, float(raw['outsideDiameter']), float(raw.get('wall') or 0), middle, way, up_of(way, _num(raw.get('angle', 0.0), 'angle'))


# ---------------------------------------------------------------- any part with two ports
def _two_ports(part, names):
    ports = [port for port in part.get('ports') or [] if port.get('kind') != 'joint']
    known = ', '.join(port['name'] for port in ports) or 'none'
    chosen = []
    for name in names:
        found = next((port for port in ports if port['name'] == name), None)
        if name and found is None:
            raise ValueError(f'No port called {name!r} on this part. Ports: {known}')
        chosen += [found] if found else []
    if len(ports) < 2:
        raise ValueError(f'A part in a line needs two ports, one at each end (Port on part adds one). Ports here: {known}')
    if len(chosen) < 2:
        if len(ports) > 2:
            raise ValueError(f'This part has {len(ports)} ports: type which is the inlet and which the outlet. Ports: {known}')
        other = next(port for port in ports if port not in chosen) if chosen else None
        chosen = ports[:2] if not chosen else [*chosen, other] if names[0] else [other, *chosen]
    return chosen


def place_in_line(raw):
    from mtstudio.kernel.geometry_kernel import _transformed
    raw, od, wall, middle, way, up = _station_of(raw)
    part, what = raw['part'], str(raw.get('what') or 'valve').strip().lower()
    if what not in WHAT:
        raise ValueError(f"what must be one of: {', '.join(WHAT)}")
    first, last = _two_ports(part, [str(raw.get(key) or '').strip() for key in ('inlet', 'outlet')])
    if raw.get('reverse'):
        first, last = last, first
    gap = _sub(last['position'], first['position'])
    length = math.sqrt(sum(c * c for c in gap))
    if length < 1e-6:
        raise ValueError('The two ports are at the same place: a part in a line has one at each end')
    own = _unit(gap)
    for port, sign in ((first, -1), (last, 1)):
        if math.dist(_mul(sign, own), _unit(port['direction'])) > 0.02:
            raise ValueError(f"The ports {first['name']} and {last['name']} are not in line and facing opposite ways: only a straight part can be set in a run. End the run at the part's ports instead")
        if port.get('size') and abs(port['size'] - od) > 0.1 * od and port.get('kind') != 'flange':
            raise ValueError(f"The port {port['name']} takes {port['size'] * MM:g} mm and the pipe is {od * MM:g} mm: put a reducer on each side, or choose the part of the pipe's size")
    kinds = {port.get('kind') for port in (first, last)}
    if len(kinds) == 2 and 'flange' in kinds:
        raise ValueError('One port is a flange and the other is not: give both ends the same kind of port')
    flanged = kinds == {'flange'}
    # turn it: its own line onto the pipe's, and what is up on it up across the pipe
    a, b = [own, up_of(own)], [way, up]
    a.append(cross(*a)), b.append(cross(*b))
    turn = [[sum(b[k][i] * a[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
    centre = _mul(0.5, _add(first['position'], last['position']))
    placed = _transformed(part, kind='frame', matrix=[[*row, m - sum(r * c for r, c in zip(row, centre))] for row, m in zip(turn, middle)])
    half, chosen = length / 2, None
    if flanged:
        chosen = _flanging(raw, od)
        for port in (first, last):
            named = next((name for name in flange_standards() if str(port.get('standard') or '').startswith(name)), None)
            if named and named != chosen[3]:
                raise ValueError(f"The port {port['name']} is a flange {port['standard']} and the line has {chosen[3]}: choose the same flange standard")
        half += face_to_end(chosen[1], chosen[4], wall) + gasket_of(raw, chosen[2])[1]
    header, line = cut_pipe(raw, middle, half, 'The part')
    ends = 'FL' if flanged else 'SC' if 'thread' in kinds else 'BW'
    tag, props = str(raw.get('tag') or '').strip(), dict(placed.get('properties') or {})
    props.update({key: value for key, value in (('Tag', tag), ('Line', line)) if value})
    placed['properties'] = props
    placed['pipe_part'] = {'kind': WHAT[what], 'start': _add(middle, _mul(-length / 2, way)), 'end': _add(middle, _mul(length / 2, way)), 'position': middle, 'direction': way, 'ends': [ends, ends],
                           'outsideDiameter': od, 'wall': 0.0, 'size': str(raw.get('size') or ''), 'tag': tag, 'skey': {'valve': 'VV', 'instrument': 'II'}.get(what, 'NC') + ends, 'line': line,
                           'description': props.get('Description') or props.get('Part number') or tag or 'Part in the line'}
    return {'parts': [placed, *(_sides(raw, od, wall, length, middle, way, up, line, chosen) if flanged else [])], 'header': header, 'length': 2 * half}


# ---------------------------------------------------------------- valves of standard length
def make_valve(s):
    """The outline of a valve in place: end flanges with their holes, a body, a bonnet or neck, a hand wheel or lever, bored through."""
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeSphere
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_hardware import _cylinder
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _single_solid
    from mtstudio.kernel.geometry_pipe_flanges import make_turned
    at, way, up, length, bore, row, kind = (s[key] for key in ('at', 'way', 'up', 'length', 'bore', 'row', 'kind'))
    join = lambda a, b: _boolean_shape('union', a, b)
    start = _add(at, _mul(-length / 2, way))
    if kind == 'butterfly':
        outer = row['gasket'][1] / 2 / MM
        top, neck = outer + 0.5 * bore + 0.03, min(length * 0.4, bore * 0.2)
        shape = join(_cylinder(start, way, 0.0, length, outer), _cylinder(at, up, outer * 0.8, top, neck))
    else:
        outer, circle, hole, face, rise = (row[key] / MM for key in ('outside', 'circle', 'hole', 'face', 'raise'))
        thick = row['neck']['thick'] / MM
        shape = _cylinder(start, way, 0.0, length, bore / 2 + 0.006)
        profile = [(0, -thick), (outer / 2, -thick), (outer / 2, -rise), (face / 2, -rise), (face / 2, 0), (0, 0)]
        for sign in (-1, 1):
            shape = join(shape, make_turned({'at': _add(at, _mul(sign * length / 2, way)), 'dir': _mul(sign, way), 'up': up, 'profile': profile,
                                             'holes': {'circle': circle, 'count': row['holes'], 'hole': hole, 'from': -thick, 'to': 0.0}}))
        room = max(length / 2 - thick, 0.01)      # from the middle to the back of an end flange; the nuts stand there
        # inside the ring of the nuts the body may be as wide as it likes; it stays clear of the bolts
        body = min(bore * 0.8 + 0.004, circle / 2 - hole, max(room - 0.002, bore / 2 + 0.004))
        if body > bore / 2 + 0.006:      # a short valve of a wide pipe has no belly
            shape = join(shape, BRepPrimAPI_MakeSphere(gp_Pnt(*at), body).Shape())
        top, neck = outer / 2 + bore * 0.4 + 0.03, min(bore * 0.45 + 0.004, max(room - 0.028, 0.006))
        shape = join(shape, _cylinder(at, up, 0.0, top, neck))
    if kind in ('gate', 'globe'):
        stem = top + bore * 0.6 + 0.03
        shape = join(join(shape, _cylinder(at, up, top - 0.002, stem, max(0.005, bore * 0.08))), _cylinder(at, up, stem - 0.008, stem + 0.004, bore * 0.7 + 0.03))
    elif kind in ('ball', 'butterfly'):
        stem = top + 0.015
        shape = join(shape, _cylinder(at, up, top - 0.002, stem, max(0.006, bore * 0.08)))
        shape = join(shape, _cylinder(_add(at, _mul(stem - 0.006, up)), way, -0.006, 1.5 * bore + 0.08, 0.0055))
    return _single_solid(_boolean_shape('difference', shape, _cylinder(start, way, -0.001, length + 0.001, bore / 2)), 'valve')


def pipe_valve(raw):
    from mtstudio.kernel.geometry_kernel import _num, native_solid
    raw, od, wall, middle, way, up = _station_of(raw)
    kind = str(raw.get('valve') or 'gate').strip().lower()
    if kind not in VALVES:
        raise ValueError(f"valve must be one of: {', '.join(VALVES)}")
    chosen = _flanging(raw, od)
    size, row, entry, standard, flange = chosen
    table = next((item for name, item in _pack('valve_lengths.json').items() if name in standard), {'valves': {}})
    named, lengths = table['valves'].get(kind, ['', {}])
    typed = _num(raw.get('faceToFace', 0.0), 'faceToFace', nonnegative=True)
    length = typed or lengths.get(f"{row['bore']:g}", 0) / MM
    if not length:
        raise ValueError(f'The length of a {kind} valve {standard} {size} is not in the table (Specs/valve_lengths.json): type Face to face from the maker')
    if kind != 'butterfly' and length < 2 * row['neck']['thick'] / MM + 0.03:
        raise ValueError(f'A {kind} valve of {length * MM:g} mm is too short for its two flanges')
    half = length / 2 + gasket_of(raw, entry)[1] + face_to_end(row, flange, wall)
    header, line = cut_pipe(raw, middle, half, 'The valve')
    flow = _mul(-1, way) if raw.get('reverse') else way
    valve = native_solid({'op': 'pipe_valve', 'kind': kind, 'at': middle, 'way': flow, 'up': up, 'length': length, 'bore': od - 2 * wall, 'row': row})
    tag, source = str(raw.get('tag') or '').strip(), '' if typed else named
    props = {'Part number': f'{kind.upper()} VALVE {standard} {size} L{length * MM:g}', 'Description': f'{kind.capitalize()} valve {standard} {size}, {length * MM:g} mm face to face' + (f' ({source})' if source else ''),
             'Shape': 'stand-in outline: only the length and the flanges are to the standard', **({'Standard': source} if source else {}), **({'Tag': tag} if tag else {})}
    start, end = _add(middle, _mul(-length / 2, flow)), _add(middle, _mul(length / 2, flow))
    valve = dressed(valve, raw.get('material') or 'Steel', props,
                    {'kind': 'valve', 'type': kind, 'start': start, 'end': end, 'position': middle, 'direction': flow, 'ends': ['FL', 'FL'], 'outsideDiameter': od, 'wall': 0.0, 'size': size, 'tag': tag,
                     'skey': VALVES[kind], 'line': line},
                    [{'name': name, 'position': place, 'direction': out, 'size': od, 'kind': 'flange', 'standard': f'{standard} {size}'} for name, place, out in (('inlet', start, _mul(-1, flow)), ('outlet', end, flow))])
    return {'parts': [valve, *_sides(raw, od, wall, length, middle, way, up, line, chosen, kind == 'butterfly')], 'header': header, 'length': 2 * half}
