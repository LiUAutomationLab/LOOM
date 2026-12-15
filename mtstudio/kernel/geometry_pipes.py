"""Pipes, tubes and cables laid on routes between ports.

`pipe_size` reads a nominal size from a spec pack (`Standard Library/Specs/pipe_sizes.json`: outside diameter, wall and the bend rule by standard).
`pipe_route` makes the route between two ports (a point that carries a direction) through optional waypoints: it leaves the first port along its direction for
a stub, arrives at the second along the way the pipe leaves that port, and publishes its numbers (length, bends, minimum radius). `pipe_run` lays a tube or
pipe on a route (true circular bends, a hollow wall, bender data) and `cable_run` a cable (a solid round section with a minimum bend radius by type); each
leaves a `run` record on the solid for the route check, the cut list and the wire list.

A route always meets its ports: `endGap` is the distance from its last point to the end port, which is zero unless the run was built from hand-placed
points. The route check (geometry_routecheck.py) finds those: a run end that lies near a port but not on it is "not connected"."""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

STEEL_DENSITY = 7850.0


def _sub(a, b):
    return [x - y for x, y in zip(a, b)]


def _add(a, b):
    return [x + y for x, y in zip(a, b)]


def _mul(k, v):
    return [k * x for x in v]


def _unit(v):
    n = math.sqrt(sum(c * c for c in v))
    if n < 1e-12:
        raise ValueError('A zero-length direction')
    return [c / n for c in v]


from mtstudio.kernel.geometry_specs import SPECS, USER_SPECS, _pack, spec_names   # noqa: E402,F401  (kept here: other modules import them from this one)


def pipe_standards():
    return list(_pack('pipe_sizes.json'))


def cable_types():
    return list(_pack('cable_types.json'))


# ---------------------------------------------------------------- size
def pipe_size(raw):
    """outsideDiameter, wall, minBendRadius (metres) and massPerMetre (kg per metre, steel) of a nominal size in a standard."""
    pack = _pack('pipe_sizes.json')
    standard = str(raw.get('standard') or '').strip()
    if standard not in pack:
        raise ValueError(f"standard must be one of: {', '.join(pack)}")
    sizes = pack[standard]['sizes']
    size = str(raw.get('size') or '').strip()
    if size not in sizes:
        raise ValueError(f"{standard} has no size {size!r}. Sizes: {', '.join(sizes)}")
    od, wall = (v / 1000 for v in sizes[size])
    ratio = float(pack[standard]['minBendRatio'])
    mass = math.pi / 4 * (od * od - (od - 2 * wall) ** 2) * float(pack[standard].get('density', STEEL_DENSITY))
    return {'outsideDiameter': od, 'wall': wall, 'minBendRadius': ratio * od, 'massPerMetre': mass}


NOMINAL = {'NPS 1/2': 15, 'NPS 3/4': 20, 'NPS 1': 25, 'NPS 1-1/4': 32, 'NPS 1-1/2': 40, 'NPS 2': 50, 'NPS 2-1/2': 65, 'NPS 3': 80, 'NPS 4': 100,
           'NPS 5': 125, 'NPS 6': 150, 'NPS 8': 200, 'NPS 10': 250, 'NPS 12': 300}


def nominal_bore(outside, size=''):
    """The nominal size of a pipe in millimetres, as a number to write: 50 for DN50 and NPS 2. A pipe given by its outside diameter alone is looked up in the
    pipe tables; a tube, which is named by its outside diameter, keeps that."""
    def number(name):
        return NOMINAL.get(name) or (int(name[2:]) if name.startswith('DN') and name[2:].isdigit() else None)
    found = number(str(size or '').strip())
    for standard in _pack('pipe_sizes.json').values() if found is None else ():
        near = [name for name, row in standard['sizes'].items() if abs(row[0] - outside * 1000) < 0.35 and number(name)]
        if near:
            found = number(near[0])
            break
    return f'{found or outside * 1000:g}'


# ---------------------------------------------------------------- route
def _pt(point, name):
    from mtstudio.kernel.geometry_kernel import _point
    return list(_point(point, name))


def _dir(point, name):
    direction = point.get('direction') if isinstance(point, dict) else None
    if not direction:
        raise ValueError(f'{name} needs a direction: use a port (Port in) or a Directed point, not a plain point')
    return _unit([float(c) for c in direction])


def route_points(raw):
    """The polyline of a route: the start port, its stub, the waypoints, the end port's stub, the end port."""
    from mtstudio.kernel.geometry_kernel import _num
    if not float(raw.get('radius') or 0):
        raise ValueError('A route needs a bend radius: give radius, or a standard and size to take the minimum from')
    radius = _num(raw['radius'], 'radius', positive=True)
    start, end = _pt(raw['startPort'], 'startPort'), _pt(raw['endPort'], 'endPort')
    d0, d1 = _dir(raw['startPort'], 'startPort'), _dir(raw['endPort'], 'endPort')
    s0 = max(_num(raw.get('startStub', 0.0), 'startStub', nonnegative=True), radius)
    s1 = max(_num(raw.get('endStub', 0.0), 'endStub', nonnegative=True), radius)
    via = [_pt(p, 'via') for p in raw.get('via') or []]
    points = [start, _add(start, _mul(s0, d0)), *via, _add(end, _mul(s1, d1)), end]
    cleaned = [points[0]]
    for p in points[1:]:
        if math.dist(p, cleaned[-1]) > 1e-7:
            cleaned.append(p)
    return cleaned, radius


def _sized(raw):
    """The raw inputs with outsideDiameter, wall and radius filled from the named standard and size (a value that was given is kept)."""
    route = raw.get('route')
    if isinstance(route, dict) and route.get('spec'):      # a line class: what it names wins over the defaults of a piece (geometry_pipe_spec)
        from mtstudio.kernel.geometry_pipe_spec import with_class
        raw = with_class(raw, route['spec'])
    if isinstance(route, dict) and route.get('standard') is not None:   # a Route carries its pipe size and radius: a run on it need not say them again
        raw = {**raw, **{k: route[k] for k in ('standard', 'size') if route.get(k) and not str(raw.get(k) or '').strip()}}
        if route.get('radius') and not float(raw.get('radius') or 0):
            raw['radius'] = route['radius']
    standard, size = str(raw.get('standard') or '').strip(), str(raw.get('size') or '').strip()
    if not standard and not size:
        return raw, None
    row = pipe_size({'standard': standard, 'size': size})
    merged = dict(raw)
    if not float(raw.get('outsideDiameter') or 0):
        merged['outsideDiameter'] = row['outsideDiameter']
    if not float(raw.get('wall') or 0):
        merged['wall'] = row['wall']
    if not float(raw.get('radius') or 0):
        merged['radius'] = row['minBendRadius']
    if not float(raw.get('minBendRadius') or 0):
        merged['minBendRadius'] = row['minBendRadius']
    merged['_massPerMetre'] = row['massPerMetre']
    return merged, row


def pipe_route(raw):
    raw, _ = _sized(raw)
    points, radius = route_points(raw)
    return _route_result(raw, points, radius)


def _route_result(raw, points, radius):
    from mtstudio.kernel.geometry_tube import layout
    try:
        pieces, bends, last = layout(points, radius)
    except ValueError as error:
        raise ValueError(f'The route cannot be made with a bend radius of {radius * 1000:g} mm: {error}')
    length = sum(math.dist(p[1], p[2]) for p in pieces if p[0] == 'line') + sum(b['radius'] * b['angle'] for b in bends)
    end = _pt(raw['endPort'], 'endPort')
    from mtstudio.kernel.geometry_ports import port_record
    standard, size = str(raw.get('standard') or ''), str(raw.get('size') or '')
    ports = [port_record(raw[key], size=raw[key].get('size') or raw.get('outsideDiameter', 0.0), standard=raw[key].get('standard') or standard) for key in ('startPort', 'endPort')]
    curve = {'points': [{'coordinates': p} for p in points]}
    return {'curve': curve, 'route': {**curve, 'radius': radius, 'length': length, 'standard': standard, 'size': size, 'startPort': ports[0], 'endPort': ports[1]}, 'length': length, 'bendCount': len(bends),
            'minBendRadius': min([b['radius'] for b in bends], default=0.0), 'endGap': math.dist(points[-1], end), 'radius': radius}


def close_points(raw, radius):
    """The closing joggle between two ports: leave the first along its direction, take the common perpendicular of the two port lines across, and arrive along the
    second. The lines through the ports are in general skew, so the shortest closure is two corners (one when the lines meet, none when the ports are in line).
    Returns the polyline and the length of the cross leg, or raises with the leg that is too short."""
    from mtstudio.kernel.geometry_kernel import _num
    start, end = _pt(raw['startPort'], 'startPort'), _pt(raw['endPort'], 'endPort')
    d0, d1 = _dir(raw['startPort'], 'startPort'), _dir(raw['endPort'], 'endPort')
    s0 = max(_num(raw.get('startStub', 0.0), 'startStub', nonnegative=True), radius)
    s1 = max(_num(raw.get('endStub', 0.0), 'endStub', nonnegative=True), radius)
    gap = _sub(end, start)
    dot = lambda a, b: sum(x * y for x, y in zip(a, b))
    cross = [d0[1] * d1[2] - d0[2] * d1[1], d0[2] * d1[0] - d0[0] * d1[2], d0[0] * d1[1] - d0[1] * d1[0]]
    if math.sqrt(dot(cross, cross)) > 1e-6:   # skew or meeting lines: start + t d0 and end + u d1 are closest where the difference is perpendicular to both
        b = dot(d0, d1)
        denominator = 1 - b * b
        t = (dot(gap, d0) - b * dot(gap, d1)) / denominator
        u = (b * dot(gap, d0) - dot(gap, d1)) / denominator
    else:
        axial = dot(gap, d0)
        if dot(d0, d1) < 0:   # facing ports side by side: the cross leg is halfway, as near the middle as the two stubs allow
            low, high = s0, axial - s1
            if low > high + 1e-9:
                raise ValueError(f'The ports are too close along their axis to close with a joggle: {(low - high) * 1000:.1f} mm more is needed between them for the stubs of {s0 * 1000:g} and {s1 * 1000:g} mm')
            t = min(max(axial / 2, low), high)
            u = axial - t
        else:   # ports facing the same way: the pipe leaves, turns back and arrives, so the cross leg is beyond both
            t = max(s0, axial + s1)
            u = t - axial
    if t < s0 - 1e-9:
        raise ValueError(f'The pipe would have to turn after only {t * 1000:.1f} mm from the start port, but it keeps {s0 * 1000:g} mm straight: move the ports apart or lower the radius or stub')
    if u < s1 - 1e-9:
        raise ValueError(f'The pipe would have to turn after only {u * 1000:.1f} mm from the end port, but it keeps {s1 * 1000:g} mm straight: move the ports apart or lower the radius or stub')
    p1, p2 = _add(start, _mul(t, d0)), _add(end, _mul(u, d1))
    cleaned = [start]
    for point in (p1, p2, end):
        if math.dist(point, cleaned[-1]) > 1e-7:
            cleaned.append(point)
    jog = math.dist(p1, p2)
    if 1e-7 < jog < 2 * radius * 1.02:
        raise ValueError(f'The joggle is only {jog * 1000:.1f} mm across, but its two bends of {radius * 1000:g} mm need {2 * radius * 1020:.1f} mm: move the ports further apart across, or lower the radius')
    return cleaned, jog


def pipe_close(raw):
    """A route that closes onto a port: the joggle between the two port lines (see close_points), with the usual route numbers and the length of the cross leg."""
    from mtstudio.kernel.geometry_kernel import _num
    raw, _ = _sized(raw)
    if not float(raw.get('radius') or 0):
        raise ValueError('A route needs a bend radius: give radius, or a standard and size to take the minimum from')
    radius = _num(raw['radius'], 'radius', positive=True)
    points, jog = close_points(raw, radius)
    result = _route_result(raw, points, radius)
    result['jog'] = jog
    return result


# ---------------------------------------------------------------- runs
def _curve_points(route):
    points = [_pt(p, 'route') for p in (route.get('points') if isinstance(route, dict) else None) or []]
    if len(points) < 2:
        raise ValueError('A run needs a route of at least two points (Pipe route, or a polyline)')
    return points


def _record(kind, points, radii, od, wall, line, rule, pieces, bends, extra=None):
    d_start = _unit(_sub(points[1], points[0]))
    d_end = _unit(_sub(points[-2], points[-1]))
    record = {'kind': kind, 'line': line, 'points': points, 'start': points[0], 'end': points[-1], 'startDirection': d_start, 'endDirection': d_end,
              'outsideDiameter': od, 'wall': wall, 'radii': radii, 'minBendRadius': rule,
              'length': sum(math.dist(p[1], p[2]) for p in pieces if p[0] == 'line') + sum(b['radius'] * b['angle'] for b in bends), 'bends': len(bends)}
    record.update(extra or {})
    return record


def _of_route(route):
    """What the route says of the whole line: the name of its line class and the fall it was given."""
    if not isinstance(route, dict):
        return {}
    return {'lineClass': (route.get('spec') or {}).get('name', ''), 'fall': route.get('fall', 0.0)}


def pipe_run(raw):
    """A tube or pipe along a route: a hollow wall (wall 0 takes it from standard and size, and without them is a rod), true circular bends of `radius` (or `radii`, one per corner), bender data and the run record."""
    from mtstudio.kernel.geometry_kernel import _num, native_solid, op_assign_material
    from mtstudio.kernel.geometry_tube import bent_tube, corner_radii, layout
    raw, row = _sized(raw)
    points = _curve_points(raw['route'])
    if not float(raw.get('outsideDiameter') or 0):
        raise ValueError('A run needs an outside diameter: give outsideDiameter, or a standard and size')
    od = _num(raw['outsideDiameter'], 'outsideDiameter', positive=True)
    wall = _num(raw.get('wall', 0.0), 'wall', nonnegative=True)
    if not float(raw.get('radius') or 0):
        raise ValueError('A run needs a bend radius: give radius, or a standard and size')
    radius = _num(raw['radius'], 'radius', positive=True)
    radii_in = [_num(r, 'radii', positive=True) for r in raw.get('radii') or []]
    kind = str(raw.get('kind') or 'pipe').strip().lower()
    if kind not in ('pipe', 'tube', 'hose'):
        raise ValueError('kind must be one of: pipe, tube, hose')
    rule = _num(raw.get('minBendRadius', 0.0), 'minBendRadius', nonnegative=True) or od
    # the tube builder makes the solid and its bender data
    tube = bent_tube({'points': [{'coordinates': p} for p in points], 'diameter': od, 'wall': wall, 'radius': radius, 'radii': radii_in or None,
                      'material': raw.get('material') or ''})
    pieces, bends, last = layout(points, radii_in or radius)
    line = str(raw.get('line') or '').strip()
    props = dict(tube.get('properties') or {})
    if line:
        props['Line'] = line
    props['Run'] = kind
    props.setdefault('Stock length', '6000 mm')
    props.setdefault('Kerf', '3 mm')
    tube['properties'] = props
    tube['run'] = _record(kind, points, corner_radii(points, radii_in or radius), od, wall, line, rule, pieces, bends,
                          {'minStraightRatio': _num(raw.get('minStraightRatio', 0.0), 'minStraightRatio', nonnegative=True), 'massPerMetre': raw.get('_massPerMetre', 0.0), 'size': str(raw.get('size') or ''),
                           'clamp': _num(raw.get('clampLength', 0.0), 'clampLength', nonnegative=True), **_of_route(raw['route'])})
    return tube


def cable_travel(raw):
    """A cable across a joint: the same route at two poses (routeA, routeB). The cable is drawn at pose A and cut to the longer of the two lengths plus the
    movement allowance, so it is never short at either pose; the minimum bend radius is checked at both poses, and the run records the length at each."""
    from mtstudio.kernel.geometry_kernel import _num
    pack = _pack('cable_types.json')
    cable = str(raw.get('cableType') or '').strip()
    if cable not in pack:
        raise ValueError(f"cableType must be one of: {', '.join(pack)}")
    motion = str(raw.get('motion') or 'dynamic').strip().lower()
    spec = pack[cable]
    od = _num(raw.get('outsideDiameter', 0.0), 'outsideDiameter', nonnegative=True) or spec['outsideDiameter'] / 1000
    rule = od * float(spec['minRadiusDynamic' if motion == 'dynamic' else 'minRadiusStatic'])
    poses = []
    for key, label in (('routeA', 'pose A'), ('routeB', 'pose B')):
        route = raw.get(key)
        if not isinstance(route, dict) or not route.get('points'):
            raise ValueError(f'{key} needs a Route (Pipe route gives one): the cable route at {label}')
        radius = float(route.get('radius') or 0)
        if radius and radius < rule - 1e-9:
            raise ValueError(f'At {label} the route bends at {radius * 1000:.1f} mm, tighter than the {rule * 1000:.1f} mm this cable needs while it moves: give the route a larger radius')
        poses.append({'label': label, 'length': float(route.get('length') or 0)})
    movement = _num(raw.get('slack', 0.0), 'slack', nonnegative=True)
    longest, shortest = max(p['length'] for p in poses), min(p['length'] for p in poses)
    first = poses[0]['length']
    solid = cable_run({**raw, 'route': raw['routeA'], 'radius': raw['routeA'].get('radius') or 0, 'motion': motion, 'slack': movement + (longest - first)})
    solid['properties'] = {**solid.get('properties', {}), 'Length at pose A': f"{poses[0]['length'] * 1000:.1f} mm", 'Length at pose B': f"{poses[1]['length'] * 1000:.1f} mm",
                           'Take-up': f'{(longest - shortest) * 1000:.1f} mm'}
    solid['run']['poses'] = poses
    solid['run']['movement'] = movement
    return {'solid': solid, 'needed': longest + movement, 'lengthA': poses[0]['length'], 'lengthB': poses[1]['length'], 'takeUp': longest - shortest}


def cable_run(raw):
    """A cable along a route: a solid round section of the cable type's outside diameter, bends of at least the type's minimum radius (static, or dynamic for a
    cable over a moving joint), its colour and mass per metre; the run record carries the rule for the route check and the length with slack for the wire list."""
    from mtstudio.kernel.geometry_kernel import _num
    from mtstudio.kernel.geometry_tube import bent_tube, corner_radii, layout
    pack = _pack('cable_types.json')
    cable = str(raw.get('cableType') or '').strip()
    if cable not in pack:
        raise ValueError(f"cableType must be one of: {', '.join(pack)}")
    spec = pack[cable]
    motion = str(raw.get('motion') or 'static').strip().lower()
    if motion not in ('static', 'dynamic'):
        raise ValueError('motion must be static or dynamic')
    od = (_num(raw.get('outsideDiameter', 0.0), 'outsideDiameter', nonnegative=True)) or spec['outsideDiameter'] / 1000
    rule = od * float(spec['minRadiusDynamic' if motion == 'dynamic' else 'minRadiusStatic'])
    radius = _num(raw.get('radius', 0.0), 'radius', nonnegative=True) or rule
    points = _curve_points(raw['route'])
    if not radius:      # a single wire: its table gives no least bend radius
        if len(points) > 2:
            raise ValueError(f'No least bend radius is known for {cable}: type the bend radius')
        radius = od
    tube = bent_tube({'points': [{'coordinates': p} for p in points], 'diameter': od, 'wall': 0.0, 'radius': radius})
    pieces, bends, last = layout(points, radius)
    slack = _num(raw.get('slack', 0.0), 'slack', nonnegative=True)
    label = str(raw.get('label') or '').strip()
    props = dict(tube.get('properties') or {})
    props.update({'Run': 'cable', 'Stock': cable, 'Description': f'Cable {cable}'})
    if label:
        props['Wire'] = label
    props['Cable length'] = f"{(_record('cable', points, [], od, 0, label, rule, pieces, bends)['length'] + slack) * 1000:.1f} mm"
    tube['properties'] = props
    tube['color'] = str(raw.get('color') or spec.get('color') or '#222222')
    sheath = str(raw.get('material') or spec.get('material') or 'Rubber').strip()
    if sheath:
        from mtstudio.kernel.geometry_kernel import op_assign_material
        color = tube['color']
        tube = op_assign_material({'solid': tube, 'material': sheath})
        tube['color'] = color
    record = _record('cable', points, corner_radii(points, radius), od, 0.0, label, rule, pieces, bends,
                     {'cableType': cable, 'motion': motion, 'slack': slack, 'massPerMetre': spec.get('massPerMetre', 0.0), 'cable': cable})
    tube['run'] = record
    return tube
