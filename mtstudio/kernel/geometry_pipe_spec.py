"""The line class: one choice of size, wall, material, elbow, flange and gasket for a whole line (audit TR-106, 2026-12-14).

`pipe_spec` puts the class on the route, so every piece made on that route reads it: pipe run, fittings, branch, flange joint, valve, clamps. Change DN50 to DN65
there and the whole line follows. Named classes are in `Standard Library/Specs/pipe_classes.json`; a file of the same name in User Library/Specs adds your own.
`pipe_lengths` cuts straights longer than the pipe you buy, with a butt weld or a coupling between."""
from __future__ import annotations

import math

from mtstudio.kernel.geometry_pipes import _add, _curve_points, _mul, _pack, _sub, _unit, nominal_bore, pipe_size

FIELDS = ('standard', 'size', 'wall', 'radius', 'material', 'line', 'flangeStandard', 'flangeType', 'gasket', 'gasketThickness', 'longest', 'join')
TYPED = ('wall', 'radius', 'line', 'gasketThickness', 'longest')      # a value typed on a piece itself stays
JOINS = ('butt weld', 'coupling')
COUPLING = 0.8      # a drawn coupling's length over the pipe's diameter: a stand-in shape, no standard


def with_class(raw, spec):
    """A piece's inputs with the line class of its route filled in. The class sets what has a default on every tool (standard, size, material, flange); a wall, bend
    radius, line tag or gasket thickness typed on the piece itself stays."""
    out = dict(raw)
    for key in FIELDS:
        if spec.get(key) and not (key in TYPED and raw.get(key)):
            out[key] = spec[key]
    if spec.get('size') and 'flangeSize' in out:
        out['flangeSize'] = ''      # the flange of the line's own size
    return out


def elbow_radius(elbow, standard, size):
    """(bend radius in metres, the elbow's standard) for a kind of elbow, or a number of diameters written as 3D or 5D."""
    pack, elbow = _pack('pipe_elbows.json'), str(elbow or '').strip()
    od = pipe_size({'standard': standard, 'size': size})['outsideDiameter']
    bore = nominal_bore(od, size)
    if elbow in pack:
        radius = pack[elbow]['radius'].get(bore)
        if not radius:
            raise ValueError(f"No {elbow} elbow is in the table for {size} (Specs/pipe_elbows.json). Choose another elbow, or bent pipe 3D or 5D")
        return radius / 1000, pack[elbow]['standard']
    if elbow in ('bent 3D', 'bent 5D'):
        return int(elbow[5]) * od, ''
    raise ValueError(f"The elbow must be one of: {', '.join(pack)}, bent 3D, bent 5D")


def route_value(points, radius, extra=None):
    """A Route through points, with its ports, as Pipe route gives one."""
    from mtstudio.kernel.geometry_ports import port_record
    from mtstudio.kernel.geometry_tube import layout
    try:
        pieces, bends, _ = layout(points, radius)
    except ValueError as error:
        raise ValueError(f'The route cannot be made with a bend radius of {radius * 1000:g} mm: {error}')
    length = sum(math.dist(p[1], p[2]) for p in pieces if p[0] == 'line') + sum(b['radius'] * b['angle'] for b in bends)
    ports = [port_record({'coordinates': points[a], 'direction': _unit(_sub(points[b], points[a]))}) for a, b in ((0, 1), (-1, -2))]
    return {'points': [{'coordinates': p} for p in points], 'radius': radius, 'length': length, 'standard': '', 'size': '', 'startPort': ports[0], 'endPort': ports[1], **(extra or {})}, len(bends)


def kept(route):
    """What a route carries beside its points that a changed copy of it must keep."""
    return {key: route[key] for key in ('standard', 'size', 'spec', 'fall') if isinstance(route, dict) and route.get(key)}


def pipe_spec(raw):
    from mtstudio.kernel import materials
    from mtstudio.kernel.geometry_kernel import _num
    from mtstudio.kernel.geometry_pipe_flanges import TYPES, flange_row
    name, pack = str(raw.get('lineClass') or '').strip(), _pack('pipe_classes.json')
    if name and name not in pack:
        raise ValueError(f"The line class must be one of: {', '.join(pack)}")
    given = pack.get(name, {})
    read = lambda key, default='': str(raw.get(key) or '').strip() or str(given.get(key) or default)
    standard, size = read('standard', 'EN 10220 normal wall'), str(raw.get('size') or '').strip()
    row = pipe_size({'standard': standard, 'size': size})
    elbow = read('elbow', 'long radius (1.5D)')
    radius, elbow_standard = elbow_radius(elbow, standard, size)
    flange, kind, join = read('flangeStandard', 'EN 1092-1 PN16'), read('flangeType', 'weld neck'), read('join', 'butt weld')
    if flange not in _pack('flange_tables.json'):
        flange_row(flange)      # says which there are
    if kind not in TYPES:
        raise ValueError(f"The flange type must be one of: {', '.join(TYPES)}")
    if join not in JOINS:
        raise ValueError(f"join must be one of: {', '.join(JOINS)}")
    material, gasket = read('material', 'Steel'), read('gasket', 'EPDM')
    for text in (material, gasket):
        materials.get(text)      # an unknown material is said here, once, and not by every piece
    longest = _num(raw.get('longest', 0.0), 'longest', nonnegative=True) or float(given.get('longest') or 0) / 1000
    spec = {'name': name, 'line': str(raw.get('line') or '').strip(), 'standard': standard, 'size': size, 'wall': _num(raw.get('wall', 0.0), 'wall', nonnegative=True) or row['wall'],
            'material': material, 'elbow': elbow, 'elbowStandard': elbow_standard, 'radius': radius, 'flangeStandard': flange, 'flangeType': kind, 'gasket': gasket, 'longest': longest, 'join': join}
    points = _curve_points(raw['route'])
    route, bends = route_value(points, radius, {**kept(raw['route']), 'standard': standard, 'size': size, 'spec': spec})
    return {'route': route, 'length': route['length'], 'bendCount': bends, 'radius': radius, 'outsideDiameter': row['outsideDiameter'], 'wall': spec['wall']}


def pipe_lengths(raw):
    """Straights longer than `longest` cut in pieces that can be bought: full lengths and the rest, the last two evened out when the rest would be shorter than
    the pipe is wide. `join` coupling puts a sleeve over each cut."""
    from mtstudio.kernel.geometry_kernel import _carry, _num, native_solid, spec_of
    from mtstudio.kernel.geometry_pipe_flanges import dressed, turned
    route = raw.get('route')
    spec = (route.get('spec') if isinstance(route, dict) else None) or {}
    longest = _num(raw.get('longest', 0.0), 'longest', nonnegative=True) or spec.get('longest') or 0.0
    join = str(raw.get('join') or '').strip() or spec.get('join') or 'butt weld'
    if join not in JOINS:
        raise ValueError(f"join must be one of: {', '.join(JOINS)}")
    pieces, out, cuts = list(raw.get('pieces') or []), [], 0
    if not longest:
        return {'pieces': pieces, 'cuts': 0}
    for solid in pieces:
        part = solid.get('pipe_part')
        length = math.dist(part['start'], part['end']) if isinstance(part, dict) and part['kind'] == 'straight' else 0.0
        if length <= longest + 1e-6:
            out.append(solid)
            continue
        if longest < 2 * part['outsideDiameter']:
            raise ValueError(f"The longest piece of {longest * 1000:g} mm is shorter than two pipe diameters: type the length of pipe you buy, for example 6000 mm")
        count = math.ceil(length / longest - 1e-9)
        lengths = [longest] * (count - 1) + [length - longest * (count - 1)]
        if lengths[-1] < part['outsideDiameter']:
            lengths[-2:] = [(lengths[-2] + lengths[-1]) / 2] * 2
        along, at = _unit(_sub(part['end'], part['start'])), list(part['start'])
        for k, size in enumerate(lengths):
            end = _add(at, _mul(size, along))
            build = {'op': 'pipe_piece', 'piece': ['line', at, end], 'direction': along, 'od': part['outsideDiameter'], 'wall': part['wall']}
            if spec_of(solid)['op'] != 'pipe_piece':      # moved or drilled since it was made: what is left of that very pipe
                build = {'op': 'boolean', 'kind': 'intersection', 'a': spec_of(solid), 'b': {**build, 'od': part['outsideDiameter'] * 1.2, 'wall': 0.0}}
            piece = _carry(native_solid(build), solid)
            piece['properties'] = {**(solid.get('properties') or {}), 'Cut length': f'{size * 1000:.1f} mm'}
            piece['pipe_part'] = {**part, 'start': at, 'end': end}
            if k:
                piece.pop('run', None)      # the whole route's record stays on one piece
                cuts += 1
                if join == 'coupling':
                    od, half = part['outsideDiameter'], COUPLING * part['outsideDiameter'] / 2
                    outer = od / 2 + max(part['wall'], 0.003)
                    sleeve = turned(_add(at, _mul(-half, along)), along, [(od / 2, 0), (outer, 0), (outer, 2 * half), (od / 2, 2 * half)])
                    out.append(dressed(sleeve, solid.get('material'), {'Part number': f'COUPLING {od * 1000:g}', 'Description': f'Coupling for pipe {od * 1000:g} mm', 'Shape': 'stand-in: its length and wall are not from a standard'},
                                       {'kind': 'coupling', 'start': _add(at, _mul(-half, along)), 'end': _add(at, _mul(half, along)), 'position': at, 'direction': along, 'ends': ['SC', 'SC'],
                                        'outsideDiameter': od, 'wall': part['wall'], 'size': part.get('size', ''), 'skey': 'COSC', 'line': part.get('line', '')}))
            out.append(piece)
            at = end
    return {'pieces': out, 'cuts': cuts}


def pipe_fittings(raw):
    """Every straight and every elbow of a route, the straights cut to the length of pipe you buy. The number of bends is the route's own: a typed bendCount that
    is not that number is refused, as it left pieces out without a word before (2026-12-14)."""
    from mtstudio.kernel.geometry_pipefit import _layout_of, pipe_piece
    typed, (_, _, _, _, _, _, pieces, bends) = int(raw.get('bendCount') or 0), _layout_of(raw)
    if typed and typed != len(bends):
        raise ValueError(f'The route has {len(bends)} bends and bendCount says {typed}: leave bendCount at 0, it is read from the route')
    made = [pipe_piece({**raw, 'piece': 'straight', 'index': k}) for k in range(sum(piece[0] == 'line' for piece in pieces))]
    made += [pipe_piece({**raw, 'piece': 'bend', 'index': k}) for k in range(len(bends))]
    return {'pieces': pipe_lengths({'pieces': made, **{key: raw.get(key) for key in ('route', 'longest', 'join')}})['pieces']}


# ---------------------------------------------------------------- slope
def sloped(points, fall, hold):
    """The points with every leg that runs across falling by `fall` (metres per metre) along the route; legs that run straight up or down stay so. `hold` 'both
    ends' keeps the last point too: the last leg that runs up or down takes up the difference. Returns (points, how far the end went down)."""
    flat = lambda a, b: math.hypot(b[0] - a[0], b[1] - a[1])
    out, drop = [list(points[0])], 0.0
    for a, b in zip(points, points[1:]):
        across = flat(a, b)
        if across > 1e-6:
            if abs(b[2] - a[2]) > 1e-6:
                grade = (a[2] - b[2]) / across
                if grade < fall - 1e-9 and grade > -0.2:      # already falls, but not enough, or rises a little: it gets the asked fall
                    drop += across * (fall - grade)
            else:
                drop += across * fall
        out.append([b[0], b[1], b[2] - drop])
    if hold == 'both ends' and drop:
        upright = [k for k, (a, b) in enumerate(zip(points, points[1:])) if flat(a, b) <= 1e-6]
        if not upright:
            raise ValueError(f'The line would end {drop * 1000:.1f} mm lower than its end point, and it has no upright leg to take that up: put the end that much lower, or keep only the start')
        leg = upright[-1]
        before = points[leg + 1][2] - points[leg][2]
        after = before + drop
        if before * after <= 0 or abs(after) < 1e-6:
            raise ValueError(f'The fall takes {drop * 1000:.1f} mm and the last upright leg is only {abs(before) * 1000:.1f} mm: lower the end, or take a smaller fall')
        for k in range(leg + 1, len(out)):
            out[k][2] += drop
    return out, drop


def slope_route(raw):
    from mtstudio.kernel.geometry_kernel import _num
    fall = _num(raw.get('fall', 0.0), 'fall', nonnegative=True) / 1000      # millimetres per metre
    if fall > 0.2:
        raise ValueError('The fall is given in millimetres per metre, for example 10 for 1 percent. More than 200 is a pipe that goes down: draw it so')
    hold = str(raw.get('hold') or 'start').strip()
    if hold not in ('start', 'both ends'):
        raise ValueError('hold must be one of: start, both ends')
    route = raw['route']
    points, drop = sloped(_curve_points(route), fall, hold)
    radius = float((route.get('radius') if isinstance(route, dict) else 0) or 0)
    if not radius:
        raise ValueError('A slope needs a route with a bend radius: take Pipe route or Line class first')
    value, bends = route_value(points, radius, {**kept(route), 'fall': fall})
    return {'route': value, 'length': value['length'], 'bendCount': bends, 'drop': drop if hold == 'start' else 0.0}
