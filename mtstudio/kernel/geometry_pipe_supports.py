"""Pipe supports along a route and flexible hoses with end fittings (audit TR-108, TR-117, 2026-12-14).

Supports: a clamp or a hanger at each station, for the pipe's own size, moved off a bend when one falls there. With no pitch given the distance between them is the
one ASME B31.1 suggests for steel pipe filled with water (`Specs/pipe_spans.json`). Hoses: `Specs/hose_sizes.json` gives diameter, least bend radius and pressure;
the hose is cut to a round length. The shapes of clamps, hangers and hose ends are stand-ins: no standard is named for them."""
from __future__ import annotations

import math

from mtstudio.kernel.geometry_pipe_flanges import MM, cross, dressed, turned, up_of
from mtstudio.kernel.geometry_pipes import _add, _curve_points, _mul, _pack, _sized, _sub, _unit, nominal_bore

KINDS = ('pipe clamp', 'hanger')
STAND_IN = 'stand-in outline, not from a standard'
MOST = 512


def suggested_span(od, size='', contents='water'):
    """The suggested distance between supports in metres, or None: that of the next smaller pipe in the table when this one is not in it."""
    bore = float(nominal_bore(od, size))
    fits = [value for name, value in _pack('pipe_spans.json')[f'steel pipe, {contents}']['spans'].items() if float(name) <= bore + 1e-6]
    return max(fits) if fits else None


def make_support(s):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    from mtstudio.kernel.geometry_hardware import _cylinder
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _single_solid
    at, way, up, od, t, w = (s[key] for key in ('at', 'way', 'up', 'od', 't', 'w'))
    side, r = cross(up, way), od / 2

    def block(x, y, z0, z1):      # x each way along the pipe, y each way across it, z0 to z1 up
        corner = _add(at, _add(_mul(-x, way), _add(_mul(-y, side), _mul(z0, up))))
        return BRepPrimAPI_MakeBox(gp_Ax2(gp_Pnt(*corner), gp_Dir(*up), gp_Dir(*way)), 2 * x, 2 * y, z1 - z0).Shape()
    join = lambda a, b: _boolean_shape('union', a, b)
    shape = _cylinder(at, way, -w / 2, w / 2, r + t)
    if s['kind'] == 'pipe clamp':      # ring, two ears with bolts, a post to a foot plate below
        bolt, foot = max(w * 0.2, 0.003), r + s['standoff']
        shape = join(shape, block(w / 2, r + t + 0.8 * w, -t, t))
        for sign in (-1, 1):
            shape = join(shape, _cylinder(_add(at, _mul(sign * (r + t + 0.4 * w), side)), up, -t - bolt, t + bolt, bolt))
        shape = join(join(shape, _cylinder(at, up, -foot, -r, max(w * 0.3, 0.004))), block(w, w, -foot - t, -foot))
    else:      # ring and a rod upward
        shape = join(shape, _cylinder(at, up, r, r + s['standoff'], max(w * 0.2, 0.004)))
    return _single_solid(_boolean_shape('difference', shape, _cylinder(at, way, -w, w, r)), 'support')


def _straights(points, radius):
    """[(from, to, the corner the leg starts at, its direction, where that corner is along the route)] of the straights between the bends."""
    from mtstudio.kernel.geometry_tube import layout
    _, bends, _ = layout(points, radius)
    reach, bends = [0.0], iter(bends)
    for a, b, c in zip(points, points[1:], points[2:]):
        turn = math.acos(max(-1.0, min(1.0, sum(x * y for x, y in zip(_unit(_sub(b, a)), _unit(_sub(c, b)))))))
        bend = next(bends) if turn > 1e-6 else None
        reach.append(bend['radius'] * math.tan(bend['angle'] / 2) if bend else 0.0)
    reach.append(0.0)
    out, walked = [], 0.0
    for k, (a, b) in enumerate(zip(points, points[1:])):
        long = math.dist(a, b)
        out.append((walked + reach[k], walked + long - reach[k + 1], a, _unit(_sub(b, a)), walked))
        walked += long
    return out, walked


def _places(points, radius, start, pitch, count, width):
    """[(distance along the route, the point, the way, how far it was moved)]: stations with the clamp off the bends and not beyond the pipe's end."""
    legs, total = _straights(points, radius)
    legs = [(a + width / 2, b - width / 2, *rest) for a, b, *rest in legs if b - a > width]
    if not legs:
        raise ValueError('The route has no straight long enough for a support')
    if not count and (total - start) / pitch > MOST:
        raise ValueError(f'That is more than {MOST} supports: take a longer pitch')
    out, k = [], 0
    while k < count if count else start + k * pitch <= total + 1e-9:
        wanted = start + k * pitch
        if wanted > total + 1e-9:
            raise ValueError(f'The route is only {total * MM:.0f} mm long: support {k + 1} would be at {wanted * MM:.0f} mm. Take fewer supports, or leave count at 0 to fill the route')
        low, high, corner, way, walked = min(legs, key=lambda leg: max(leg[0] - wanted, wanted - leg[1], 0.0))
        there = min(max(wanted, low), high)
        out.append((there, _add(corner, _mul(there - walked, way)), way, there - wanted))
        k += 1
    return out, total


def pipe_supports(raw):
    from mtstudio.kernel.geometry_kernel import _num, native_solid
    raw, _ = _sized(raw)
    od = float(raw.get('outsideDiameter') or 0)
    if not od:
        raise ValueError('Supports need the size of the pipe: give standard and size, or take the route from a Line class')
    kind = str(raw.get('kind') or KINDS[0]).strip().lower()
    if kind not in KINDS:
        raise ValueError(f"kind must be one of: {', '.join(KINDS)}")
    size, line = str(raw.get('size') or ''), str(raw.get('line') or '').strip()
    pitch = _num(raw.get('pitch', 0.0), 'pitch', nonnegative=True) or suggested_span(od, size)
    if not pitch:
        raise ValueError(f'No suggested distance between supports is known for a pipe of {od * MM:g} mm: type the pitch')
    standoff = _num(raw.get('standoff', 0.0), 'standoff', nonnegative=True) or max(od, 0.05)
    start, count = _num(raw.get('start', 0.0), 'start', nonnegative=True), int(raw.get('count') or 0)
    route, t, w = raw['route'], max(0.003, od * 0.05), max(0.02, min(0.06, od * 0.5))
    radius = float((route.get('radius') if isinstance(route, dict) else 0) or raw.get('radius') or od)
    places, total = _places(_curve_points(route), radius, start, pitch, count, w + 0.02)      # 10 mm clear of the weld at a bend
    turn, parts = _num(raw.get('angle', 0.0), 'angle'), []
    for k, (along, at, way, moved) in enumerate(places):
        solid = native_solid({'op': 'pipe_support', 'kind': kind, 'at': at, 'way': way, 'up': up_of(way, turn), 'od': od, 't': t, 'w': w, 'standoff': standoff})
        props = {'Part number': f'{kind.upper()} {od * MM:g}', 'Description': f'{kind.capitalize()} for pipe {od * MM:g} mm', 'Shape': STAND_IN, 'Support': f'{k + 1}', 'Along the route': f'{along * MM:.0f} mm'}
        if abs(moved) > 5e-4:
            props['Moved'] = f'{moved * MM:+.0f} mm along the route, to stand on a straight'
        parts.append(dressed(solid, raw.get('material') or 'Steel', props, {'kind': 'support', 'type': kind, 'position': at, 'direction': way, 'station': along, 'number': k + 1, 'outsideDiameter': od, 'wall': 0.0,
                                                                          'size': size, 'line': line, 'skey': '01HG' if kind == 'hanger' else 'GUID'}))
    edges = [along for along, *_ in places]
    return {'parts': parts, 'count': len(parts), 'pitch': pitch, 'longest': max((b - a for a, b in zip(edges, edges[1:])), default=0.0)}


# ---------------------------------------------------------------- hoses
def hose_assembly(raw):
    """A hose on a route with a fitting at each end: the hose is cut to a round length, at least as long as its way."""
    from mtstudio.kernel.geometry_kernel import _num
    from mtstudio.kernel.geometry_pipes import pipe_run
    pack, family, size = _pack('hose_sizes.json'), str(raw.get('hoseType') or 'EN 853 2SN').strip(), str(raw.get('size') or '').strip()
    if family not in pack:
        raise ValueError(f"hoseType must be one of: {', '.join(pack)}")
    if size not in pack[family]['sizes']:
        raise ValueError(f"{family} has no size {size!r}. Sizes: {', '.join(pack[family]['sizes'])}")
    inside, od, least, pressure, mass = pack[family]['sizes'][size]
    inside, od, least = inside / MM, od / MM, least / MM
    route, line = raw['route'], str(raw.get('line') or '').strip()
    points = _curve_points(route)
    radius = _num(raw.get('radius', 0.0), 'radius', nonnegative=True) or float((route.get('radius') if isinstance(route, dict) else 0) or 0) or least
    rounding, slack = (_num(raw.get(key, 0.0), key, nonnegative=True) for key in ('roundTo', 'slack'))
    fittings = [str(raw.get(key) or '').strip() for key in ('endA', 'endB')]
    nut, sleeve = 1.1 * od, 1.6 * od
    ways, path = (_unit(_sub(points[1], points[0])), _unit(_sub(points[-2], points[-1]))), [list(p) for p in points]
    for end, way, other, name in ((0, ways[0], 1, fittings[0]), (-1, ways[1], -2, fittings[1])):
        if math.dist(points[end], points[other]) < nut + sleeve:
            raise ValueError(f'The hose must run straight for its end fitting, {(nut + sleeve) * MM:.0f} mm from each port: give the route a longer stub')
        if name.lower() != 'none':
            path[end] = _add(points[end], _mul(nut, way))
    hose = pipe_run({'route': {'points': [{'coordinates': p} for p in path]}, 'outsideDiameter': od, 'wall': (od - inside) / 2, 'radius': radius, 'minBendRadius': least, 'material': raw.get('material') or 'Rubber',
                     'line': line, 'kind': 'hose'})
    run = hose['run']
    needed = run['length'] + slack
    cut = math.ceil(needed / rounding - 1e-6) * rounding if rounding else needed
    run.update({'points': points, 'start': points[0], 'end': points[-1], 'size': size, 'clamp': nut + sleeve + 1.5 * od, 'massPerMetre': mass, 'fitted': True})
    run['length'] = cut
    props = {'Run': 'hose', 'Part number': f'HOSE {family} {size} x {cut * MM:.4g}' if rounding else f'HOSE {family} {size} x {cut * MM:.1f}', 'Description': f'Hose {family} {size}', 'Cut length': f'{cut * MM:.1f} mm',
             'Stock': f'Hose {family} {size}', 'Way between the fittings': f"{(needed - slack) * MM:.1f} mm", 'Least bend radius': f'{least * MM:g} mm', 'Working pressure': f'{pressure:g} bar', 'Standard': family}
    if cut - needed + slack > 5e-5:
        props['Spare length'] = f'{(cut - needed + slack) * MM:.1f} mm, not drawn'
    if line:
        props['Line'] = line
    hose['properties'] = props
    parts = [hose]
    for name, place, way in zip(fittings, (points[0], points[-1]), ways):
        if name.lower() == 'none':
            continue
        bore, outer, hexed = inside * 0.4, od * 0.59, od * 0.675
        profile = [(bore, 0), (hexed, 0), (hexed, nut * 0.55), (inside * 0.62, nut * 0.55), (inside * 0.62, nut * 0.8), (outer, nut * 0.8), (outer, nut + sleeve), (od / 2, nut + sleeve), (od / 2, nut), (bore, nut)]
        parts.append(dressed(turned(place, way, profile), 'Steel', {'Part number': f'HOSE END {size} {name}'.strip(), 'Description': f'Hose end fitting {size}' + (f', {name}' if name else ''), 'Shape': STAND_IN},
                             {'kind': 'hose end', 'start': list(place), 'end': _add(place, _mul(nut, way)), 'direction': way, 'ends': ['SC', 'PL'], 'outsideDiameter': od, 'wall': 0.0, 'size': size, 'line': line}))
    return {'parts': parts, 'cutLength': cut, 'way': needed - slack, 'radius': min(run['radii'] or [radius])}
