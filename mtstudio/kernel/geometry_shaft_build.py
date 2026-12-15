"""A shaft from a list of steps, the splines of ISO 14, and disc springs of DIN 2093 (gap audit 2026-12-13, TR-088, TR-089, TR-097)."""
from __future__ import annotations

import math

MM = 1000.0
# ISO 14, medium series (mm): outer diameter D: (number of splines N, inner diameter d, width B)
SPLINES = {14: (6, 11, 3), 16: (6, 13, 3.5), 20: (6, 16, 4), 22: (6, 18, 5), 25: (6, 21, 5), 28: (6, 23, 6), 32: (6, 26, 6), 34: (6, 28, 7), 38: (8, 32, 6), 42: (8, 36, 7), 48: (8, 42, 8),
           54: (8, 46, 9), 60: (8, 52, 10), 65: (8, 56, 10), 72: (8, 62, 12), 82: (10, 72, 12)}
# DIN 2093 without flats, series A and B (mm): outer diameter: (inner diameter, thickness, free height)
DISC_SPRINGS = {'A': {8: (4.2, 0.4, 0.6), 10: (5.2, 0.5, 0.75), 12.5: (6.2, 0.7, 1), 14: (7.2, 0.8, 1.1), 16: (8.2, 0.9, 1.25), 18: (9.2, 1, 1.4), 20: (10.2, 1.1, 1.55), 22.5: (11.2, 1.25, 1.75),
                      25: (12.2, 1.5, 2.05), 28: (14.2, 1.5, 2.15), 31.5: (16.3, 1.75, 2.45), 35.5: (18.3, 2, 2.8), 40: (20.4, 2.25, 3.15), 45: (22.4, 2.5, 3.5), 50: (25.4, 3, 4.1),
                      56: (28.5, 3, 4.3), 63: (31, 3.5, 4.9), 71: (36, 4, 5.6), 80: (41, 5, 6.7)},
                'B': {8: (4.2, 0.3, 0.55), 10: (5.2, 0.4, 0.7), 12.5: (6.2, 0.5, 0.85), 14: (7.2, 0.5, 0.9), 16: (8.2, 0.6, 1.05), 18: (9.2, 0.7, 1.2), 20: (10.2, 0.8, 1.35), 22.5: (11.2, 0.8, 1.45),
                      25: (12.2, 0.9, 1.6), 28: (14.2, 1, 1.8), 31.5: (16.3, 1.25, 2.15), 35.5: (18.3, 1.25, 2.25), 40: (20.4, 1.5, 2.65), 45: (22.4, 1.75, 3.05), 50: (25.4, 2, 3.4)}}
E, NU = 206e9, 0.3


# ---------------------------------------------------------------- the shaft
def op_stepped_shaft(raw):
    """A shaft on an axis line from lists of diameters and lengths, with a bore, chamfered ends, round corners between the steps, and the greatest stress
    from a bending moment and a torque when they are given: `stress` on the plain steps, `peakStress` with the notch effect of the corners."""
    from mtstudio.kernel import geometry_shaft_notch as notch
    from mtstudio.kernel.geometry_pulleys import made
    diameters, lengths = [float(v) for v in raw.get('diameters') or []], [float(v) for v in raw.get('lengths') or []]
    if len(diameters) != len(lengths) or not diameters:
        raise ValueError('Shaft: give as many diameters as lengths')
    if min(diameters) <= 0 or min(lengths) <= 0:
        raise ValueError('Shaft: every diameter and length is above 0')
    bore, chamfer, corner = (float(raw.get(key) or 0.0) for key in ('bore', 'chamfer', 'cornerRadius'))
    if bore < 0 or bore >= min(diameters) - 1e-6:
        raise ValueError(f'The bore has to be smaller than the thinnest step, {MM * min(diameters):g} mm')
    if chamfer < 0 or corner < 0 or chamfer >= min(min(diameters[0], diameters[-1]) / 2 - bore / 2, lengths[0], lengths[-1]):
        raise ValueError('The end chamfer is too large for the end step')
    steps = [(a, b, lengths[k] if a < b else lengths[k + 1]) for k, (a, b) in enumerate(zip(diameters, diameters[1:]))]
    tight = [abs(a - b) / 2 for a, b, room in steps if abs(a - b) > 1e-9 and (corner > abs(a - b) / 2 + 1e-9 or corner > room)]
    if corner and tight:
        raise ValueError(f'The corner radius of {MM * corner:g} mm does not fit a step {MM * min(tight):g} mm high')
    form = str(raw.get('undercut') or '').strip().upper().removeprefix('NONE')
    if form not in ('', 'E', 'F'):
        raise ValueError('undercut is none, E or F (DIN 509)')
    if form and corner:
        raise ValueError('Give a corner radius or an undercut, not both')
    if form:
        notch.check_undercuts(diameters, lengths, bore, form)
    moment, torque = float(raw.get('bending') or 0.0), float(raw.get('torque') or 0.0)
    stress = max(notch.together(*notch.nominal(d, bore, moment, torque)) for d in diameters)
    top, where, left = notch.peak(diameters, bore, corner, form, moment, torque)
    top, said = max(top, stress), []
    words = ', '.join(f'{MM * d:g} x {MM * length:g}' for d, length in zip(diameters, lengths))
    loads = {}
    if moment or torque:
        loads = {'Loads': f'bending {moment:g} Nm, torque {torque:g} Nm', 'Greatest stress': f'{stress / 1e6:.3g} MPa (plain steps)'}
        if where and top > stress:
            loads['Greatest stress at a corner'] = f'{top / 1e6:.3g} MPa {where}'
        if left:
            said.append(f'The stress at the corner {left[0]} is not known' + (': a sharp corner has no limit, give a corner radius or an undercut' if not corner and not form else
                                                                       ': DIN 743-2 does not cover this step') + (f' ({len(left)} corners)' if len(left) > 1 else ''))
        elif bore and where:
            said.append('The notch factor is the one of a solid shaft: with a bore the stress at the corner is an estimate')
    solid = made(raw, {'op': 'stepped_shaft', 'diameters': diameters, 'lengths': lengths, 'bore': bore, 'chamfer': chamfer, 'corner': corner,
                       **({'undercut': form} if form else {})},
                 {'Description': f'Shaft {MM * max(diameters):g} x {MM * sum(lengths):g} mm', 'Steps': words, **({'Undercuts': f'DIN 509 {form}'} if form else {}), **loads}, said)
    return {'solid': solid, 'length': sum(lengths), 'stress': stress, 'peakStress': top}


def make_shaft(s):
    """Build op stepped_shaft."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeRevol
    from OCP.GC import GC_MakeArcOfCircle
    from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt
    from mtstudio.kernel.geometry_pulleys import placed
    wire, state = BRepBuilderAPI_MakeWire(), {}
    point = lambda p: gp_Pnt(p[0], 0, p[1])

    def to(*p):
        if 'at' in state and math.dist(state['at'], p) > 1e-9:
            wire.Add(BRepBuilderAPI_MakeEdge(point(state['at']), point(p)).Edge())
        if 'at' not in state or math.dist(state['at'], p) > 1e-9:
            state['at'] = p
    inner, chamfer, corner = s['bore'] / 2, s['chamfer'], s['corner']
    radii, z = [d / 2 for d in s['diameters']], 0.0
    to(inner, 0.0)
    to(radii[0] - chamfer, 0.0)
    to(radii[0], chamfer)
    for k, (radius, length) in enumerate(zip(radii, s['lengths'])):
        z += length
        if k == len(radii) - 1:
            to(radius, z - chamfer)
            to(radius - chamfer, z)
            break
        after = radii[k + 1]
        if s.get('undercut') and abs(after - radius) > 1e-9:
            from mtstudio.kernel.geometry_shaft_notch import undercut_outline
            up = after > radius
            way = undercut_outline(min(radius, after), z, 1 if up else -1, s['undercut'])
            spots = way if up else way[::-1]
            first = 2 if up else len(way) - 5      # where the round starts, in the order drawn
            if not up:
                to(radius, z)
            for spot in spots[:first + 1]:
                to(*spot)
            wire.Add(BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(point(spots[first]), point(spots[first + 1]), point(spots[first + 2])).Value()).Edge())
            state['at'] = spots[first + 2]
            for spot in spots[first + 3:]:
                to(*spot)
            if up:
                to(after, z)
        elif corner and abs(after - radius) > 1e-9:      # the round lies in the inner corner, on the thinner step
            thin, up = min(radius, after), after > radius
            first, last = ((thin, z - corner), (thin + corner, z)) if up else ((thin + corner, z), (thin, z + corner))
            heart = (thin + corner, z - corner if up else z + corner)
            mid = (heart[0] - corner / math.sqrt(2), heart[1] + (corner if up else -corner) / math.sqrt(2))
            if not up:
                to(radius, z)
            to(*first)
            wire.Add(BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(point(first), point(mid), point(last)).Value()).Edge())
            state['at'] = last
            if up:
                to(after, z)
        else:
            to(radius, z)
            to(after, z)
    to(inner, z)
    to(inner, 0.0)
    if not wire.IsDone():
        raise ValueError('The outline of the shaft does not close')
    return placed(BRepPrimAPI_MakeRevol(BRepBuilderAPI_MakeFace(wire.Wire(), True).Face(), gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1))).Shape(), s, 'Shaft')


# ---------------------------------------------------------------- the spline
def make_spline_cut(s):
    """Build op spline_cut, the metal a spline takes away along +Z: from the shaft the gaps between its teeth (held together by a ring outside the shaft),
    from the hub the slots for them (held together by the bore they open into)."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf
    from mtstudio.kernel.geometry_family_shapes import _box, _cut, _joined, _rod, _tube
    from mtstudio.kernel.geometry_kernel import _boolean_shape
    from mtstudio.kernel.geometry_pulleys import placed
    outer, inner, width, length = s['outer'] / 2, s['inner'] / 2, s['width'], s['length']
    bars = []
    for k in range(s['count']):
        turn = gp_Trsf()
        turn.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), 2 * math.pi * k / s['count'])
        bars.append(BRepBuilderAPI_Transform(_box(0, -width / 2, -0.001, 1.1 * outer, width / 2, length + 0.001), turn, True).Shape())
    if s['part'] == 'shaft':
        shape = _cut(_tube(inner, 1.2 * outer, 0, length), *bars)
    else:
        shape = _boolean_shape('intersection', _joined(_rod(inner, 0, length), *bars), _rod(outer, 0, length))
    return placed(shape, s, 'Spline')


def op_spline_joint(raw):
    """Parallel splines (ISO 14, medium series) on a shaft and in the hub that stands on it. The shaft is as thick as the outside of the spline, the hub is
    drilled to its inner diameter. `length` 0 runs over the whole step that is clicked, else from its nearer end."""
    from mtstudio.kernel.geometry_gears import _frame
    from mtstudio.kernel.geometry_hole_alignment import holes_of
    from mtstudio.kernel.geometry_kernel import shape_of
    from mtstudio.kernel.geometry_shaft_fits import _away, _axis, _cut, _dot, _noted, _pick, round_face
    shaft, hub = raw['shaft'], raw['hub']
    face = round_face(shaft, _pick(raw, 'Spline'), 'Spline')
    if face['bore']:
        raise ValueError('Spline: click the outside of the shaft, not a bore')
    size = round(2 * MM * face['radius'], 4)
    outer = next((key for key in SPLINES if abs(key - size) < 1e-3), None)
    if outer is None:
        near = sorted(sorted(SPLINES, key=lambda key: abs(key - size))[:2])
        raise ValueError(f'ISO 14 here has no spline {size:g} mm outside: the nearest are {near[0]} and {near[1]} mm')
    count, inner, width = SPLINES[outer]
    name, bores = f'ISO 14 {count} x {inner} x {outer}', []
    for hole in holes_of(shape_of(hub)):
        away = [a - c for a, c in zip(hole['at'], face['foot'])]
        place = _dot(away, face['axis'])
        if abs(_dot(hole['axis'], face['axis'])) > 1 - 1e-6 and math.dist(away, [place * c for c in face['axis']]) < 1e-4:
            same = _dot(hole['axis'], face['axis']) > 0
            bores.append((hole['radius'], *((place + hole['from'], place + hole['to']) if same else (place - hole['to'], place - hole['from']))))
    if not bores:
        raise ValueError('Spline: the hub has no bore round the shaft: put the hub on the shaft first')
    bore, start, end = min(bores)
    if abs(2 * MM * bore - inner) > 0.01:
        raise ValueError(f'Spline: drill the hub {inner} mm, the inner diameter of {name}; its bore is {2 * MM * bore:g} mm')
    low, high, given = face['low'], face['high'], float(raw.get('length') or 0.0)
    if given < 0 or given > high - low + 1e-9:
        raise ValueError(f'Spline: this step of the shaft is {MM * (high - low):g} mm long')
    if given:
        low, high = (high - given, high) if high < -low else (low, low + given)
    _, _, along = _frame({'axis': _axis(face['foot'], face['axis'])})
    spec = {'op': 'spline_cut', 'axis': face['axis'], 'along': along, 'outer': outer / MM, 'inner': inner / MM, 'width': width / MM, 'count': count}
    cut = _cut(shaft, {**spec, 'part': 'shaft', 'origin': _away(face['foot'], face['axis'], low), 'length': high - low})
    slotted = _cut(hub, {**spec, 'part': 'hub', 'origin': _away(face['foot'], face['axis'], start - 0.001), 'length': end - start + 0.002})
    covered = min(high, end) - max(low, start)
    from mtstudio.kernel.geometry_shaft_fits import _warned
    cut = _warned(cut, f'The spline covers {MM * max(0.0, covered):.3g} of the {MM * (end - start):.3g} mm of the hub' if covered < end - start - 1e-6 else '')
    return {'shaft': _noted(cut, 'Spline', f'{name}, teeth {width:g} wide, {MM * (high - low):g} long'), 'hub': _noted(slotted, 'Spline', f'{name}, slots {width:g} wide')}


# ---------------------------------------------------------------- disc springs
def disc_load(outer, inner, thick, free, bend):
    """The force (N) that presses one disc by `bend`, all in metres: Almen and Laszlo, as DIN 2092 takes it."""
    ratio = outer / inner
    k1 = ((ratio - 1) / ratio) ** 2 / ((ratio + 1) / (ratio - 1) - 2 / math.log(ratio)) / math.pi
    cone = free - thick
    return 4 * E / (1 - NU ** 2) * thick ** 4 / (k1 * outer ** 2) * bend / thick * ((cone - bend) / thick * (cone - bend / 2) / thick + 1)


def op_disc_spring(raw):
    """A stack of disc springs on an axis line: `parallel` discs lie in each other (the force adds up), `series` such packs stand against each other (the
    travel adds up). It is drawn at the height left after `travel`."""
    from mtstudio.kernel.geometry_pulleys import made
    series, size = str(raw.get('type') or 'A'), MM * float(raw.get('diameter') or 0.0)
    if series not in DISC_SPRINGS:
        raise ValueError('type is A (stiff) or B (softer), the series of DIN 2093')
    table = DISC_SPRINGS[series]
    outer = next((key for key in table if abs(key - size) < 1e-3), None)
    if outer is None:
        near = sorted(sorted(table, key=lambda key: abs(key - size))[:2])
        raise ValueError(f'DIN 2093 series {series} here has no disc of {size:g} mm: the nearest are {near[0]:g} and {near[1]:g} mm')
    inner, thick, free = table[outer]
    side, packs, travel = int(raw.get('parallel') or 1), int(raw.get('series') or 1), MM * float(raw.get('travel') or 0.0)
    if not 1 <= side <= 4 or not 1 <= packs <= 40:
        raise ValueError('A stack has 1 to 4 discs in parallel and 1 to 40 packs in series')
    cone, bend = free - thick, travel / packs
    if bend < 0 or bend > cone + 1e-9:
        raise ValueError(f'This stack is flat after {packs * cone:.4g} mm of travel')
    load = side * disc_load(outer / MM, inner / MM, thick / MM, free / MM, bend / MM)
    said = [f'DIN 2093 presses a disc by no more than 75 % of its cone, {0.75 * cone * packs:.3g} mm for this stack'] if bend > 0.75 * cone + 1e-9 else []
    if side > 2:
        said.append('More than 2 discs in parallel rub: the real force is a few percent off')
    pack = cone - bend + side * thick
    number = f'DIN 2093 {series} {outer:g}'
    discs = []
    for at in range(packs):
        for k in range(side):
            up = at % 2 == 0
            spec = {'op': 'disc_spring', 'outer': outer / MM, 'inner': inner / MM, 'thick': thick / MM, 'cone': (cone - bend) / MM, 'up': up, 'low': (at * pack + k * thick) / MM}
            discs.append(made(raw, spec, {'Part number': number, 'Description': f'Disc spring {outer:g} x {inner:g} x {thick:g} mm, {free:g} high', 'Standard': 'DIN 2093',
                                          'Force': f'{load:.4g} N for the stack'}, said if not discs else []))
    return {'discs': discs, 'load': load, 'length': pack * packs / MM, 'count': len(discs)}


def make_disc_spring(s):
    """Build op disc_spring: a cone `thick` thick, its rim down and its hole up, or the other way; `low` is how high its lowest edge stands."""
    from mtstudio.kernel.geometry_family_shapes import _turned
    from mtstudio.kernel.geometry_pulleys import placed
    inner, outer, thick, cone, z = s['inner'] / 2, s['outer'] / 2, s['thick'], s['cone'], s['low']
    at_hole, at_rim = (z + cone, z) if s['up'] else (z, z + cone)
    return placed(_turned([(inner, at_hole), (outer, at_rim), (outer, at_rim + thick), (inner, at_hole + thick)]), s, 'Disc spring')
