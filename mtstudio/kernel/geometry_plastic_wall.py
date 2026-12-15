"""A vent in any wall (gap audit 2026-12-13, TR-137) and a living hinge between two plastic parts, flat or folded (TR-138)."""
from __future__ import annotations

import math

from mtstudio.kernel.geometry_model_options import _add, _cross, _dot, _mul, _sub, _unit
from mtstudio.kernel.geometry_plastic_halves import _along, common, flat_faces, volume_of

MM = 1000.0


def _outline(s, grow=0.0):
    """The area of the vent as a prism tool: round, or a rectangle."""
    from mtstudio.kernel.geometry_kernel import build_shape
    start, way, deep = s['foot'], s['way'], s['deep']
    if s['shape'] == 'round':
        return build_shape({'op': 'cylinder', 'start': start, 'end': _add(start, _mul(deep, way)), 'radius': s['length'] / 2 + grow})
    return _bar(s, 0.0, s['length'] + 2 * grow, s['width'] + 2 * grow)


def _bar(s, turn, long, wide, shift=0.0):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    from mtstudio.kernel.geometry_model_options import _turned
    x = _turned(list(s['along']), list(s['way']), turn)
    y = _cross(s['way'], x)
    corner = _add(s['foot'], _add(_mul(-long / 2, x), _mul(shift - wide / 2, y)))
    return BRepPrimAPI_MakeBox(gp_Ax2(gp_Pnt(*corner), gp_Dir(*s['way']), gp_Dir(*x)), long, wide, s['deep']).Shape()


def make_vent_tool(s):
    """What is cut away: the area less its ribs (bars across it) and its rings (bars round its middle)."""
    from mtstudio.kernel.geometry_kernel import _boolean_shape, build_shape
    tool, longest = _outline(s), math.hypot(s['length'], s['width']) * 1.1
    for k in range(s['ribs']):
        if s['shape'] == 'round':
            rib = _bar(s, math.pi * k / s['ribs'], longest, s['ribWidth'])
        else:      # side by side across the width
            rib = _bar(s, 0.0, longest, s['ribWidth'], s['width'] * ((k + 1) / (s['ribs'] + 1) - 0.5))
        tool = _boolean_shape('difference', tool, rib)
    for k in range(s['rings']):
        part = (k + 1) / (s['rings'] + 1)
        if s['shape'] == 'round':
            middle, end = s['length'] / 2 * part, _add(s['foot'], _mul(s['deep'], s['way']))
            ring = _boolean_shape('difference', build_shape({'op': 'cylinder', 'start': s['foot'], 'end': end, 'radius': middle + s['ringWidth'] / 2}),
                                  build_shape({'op': 'cylinder', 'start': s['foot'], 'end': end, 'radius': middle - s['ringWidth'] / 2}))
        else:
            turned = {**s, 'along': _cross(s['way'], s['along'])}
            ring = _bar(turned, 0.0, longest, s['ringWidth'], s['length'] * (part - 0.5))
        tool = _boolean_shape('difference', tool, ring)
    return tool


def make_vent(s):
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _single_solid, build_shape
    from mtstudio.kernel.geometry_bodies import solids_of
    part = build_shape(s['solid'])
    made = _boolean_shape('difference', part, make_vent_tool(s))
    if len(solids_of(made)) > len(solids_of(part)):
        raise ValueError('Vent: nothing holds the ring or the bar, so it falls out. Add ribs that reach the edge of the vent')
    return _single_solid(made, 'Vent')


def op_vent(raw):
    """A vent through the wall clicked: an area (round or a rectangle) cut away, with ribs across it and rings or cross bars left standing."""
    from mtstudio.kernel import geometry_construct as gc
    from mtstudio.kernel.geometry_kernel import _carry, _num, native_solid, shape_of, spec_of
    from mtstudio.kernel.geometry_model_options import _turned
    from mtstudio.kernel.sketch import plane_basis
    part = shape_of(raw['solid'])
    near = gc.picks(raw, 'at', 1)[0][0]
    spot, normal = gc.surface_point(gc.picked_face(part, near), near)
    shape = str(raw.get('shape') or 'round').strip().lower()
    if shape not in ('round', 'rectangle'):
        raise ValueError('shape must be round or rectangle')
    length, width = _num(raw['length'], 'length', positive=True), _num(raw.get('width') or 0.0, 'width', nonnegative=True)
    if shape == 'rectangle' and not width:
        raise ValueError('Vent: a rectangle needs its width')
    ribs, rings = int(raw.get('ribs') or 0), int(raw.get('rings') or 0)
    if not 0 <= ribs <= 60 or not 0 <= rings <= 60:
        raise ValueError('Vent: ribs and rings are counts from 0 to 60')
    rib, ring = _num(raw['ribWidth'], 'ribWidth', positive=True), _num(raw['ringWidth'], 'ringWidth', positive=True)
    u, v, normal = (list(c) for c in plane_basis(list(normal)))
    u = _turned(u, normal, float(raw.get('angle') or 0.0))
    v, inward = _cross(normal, u), _mul(-1, normal)
    half = (length / 2, (width if shape == 'rectangle' else length) / 2)
    enters, leaves, next_wall = [], [], []      # the wall under the whole area: where it starts and ends, seen square to the click
    for k in range(25):
        turn = math.pi * k / 12
        a, b = (0.0, 0.0) if k == 24 else (math.cos(turn), math.sin(turn))
        if shape == 'rectangle' and k < 24:
            big = max(abs(a), abs(b))
            a, b = a / big, b / big
        start = _add(spot, _add(_mul(a * half[0] * 0.9999, u), _mul(b * half[1] * 0.9999, v)))
        hits = _along(part, _add(start, _mul(length, normal)), inward)
        hits = [t - length for t in hits]
        if len(hits) < 2:
            raise ValueError('Vent: the wall does not reach under the whole vent. Make the vent smaller or move it')
        enters.append(hits[0])
        leaves.append(hits[1])
        next_wall.append(hits[2] if len(hits) > 2 else math.inf)
    top, bottom = min(enters), max(leaves)
    if bottom + 1e-5 > min(next_wall) or max(enters) > min(next_wall):
        raise ValueError('Vent: the vent would also cut the wall behind this one. Make it smaller, or put it where there is more room behind the wall')
    room = min(1e-3, (min(next_wall) - bottom) / 2)
    spec = {'op': 'wall_vent', 'solid': spec_of(raw['solid']), 'shape': shape, 'length': length, 'width': width, 'ribs': ribs, 'rings': rings, 'ribWidth': rib, 'ringWidth': ring,
            'foot': _add(spot, _mul(1e-3 - top, normal)), 'way': inward, 'along': u, 'deep': bottom + room - top + 1e-3}
    whole = math.pi * length ** 2 / 4 if shape == 'round' else length * width
    tool = make_vent_tool(spec)
    open_area = volume_of(tool) / spec['deep']
    if open_area < 1e-9:
        raise ValueError('Vent: the ribs and rings fill the whole vent. Use fewer or thinner ones')
    made = _carry(native_solid(spec), raw['solid'])
    made['properties'] = {**(made.get('properties') or {}), 'Vent open area': f'{open_area * 1e6:.1f} mm2 ({open_area / whole * 100:.0f} %)'}
    return {'solid': made, 'openArea': open_area}


# ---------------------------------------------------------------- living hinge
def make_hinge_strip(s):
    """The strip of a living hinge: flat, or bent to an arc whose middle keeps the length."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakePrism
    from OCP.GC import GC_MakeArcOfCircle
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt, gp_Vec
    from mtstudio.kernel.geometry_kernel import _single_solid
    thick, gap, angle, up, over, along = s['thickness'], s['gap'], s['angle'], s['up'], s['over'], s['along']
    if angle < 1e-9:
        corner = _add(s['start'], _mul(-thick / 2, up))
        return _single_solid(BRepPrimAPI_MakeBox(gp_Ax2(gp_Pnt(*corner), gp_Dir(*over), gp_Dir(*along)), s['long'], thick, gap).Shape(), 'Living hinge')
    radius = gap / angle
    middle = _add(s['start'], _mul(radius, up))
    spot = lambda r, turn: gp_Pnt(*_add(middle, _add(_mul(-r * math.cos(turn), up), _mul(r * math.sin(turn), over))))
    outer, inner = radius + thick / 2, radius - thick / 2
    arc = lambda r, a, b: BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(spot(r, a), spot(r, (a + b) / 2), spot(r, b)).Value()).Edge()
    wire = BRepBuilderAPI_MakeWire()
    for edge in (arc(outer, 0.0, angle), BRepBuilderAPI_MakeEdge(spot(outer, angle), spot(inner, angle)).Edge(), arc(inner, angle, 0.0),
                 BRepBuilderAPI_MakeEdge(spot(inner, 0.0), spot(outer, 0.0)).Edge()):
        wire.Add(edge)
    return _single_solid(BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(wire.Wire(), True).Face(), gp_Vec(*_mul(s['long'], along))).Shape(), 'Living hinge')


def op_living_hinge(raw):
    """Two parts drawn flat, joined by a thin strip under the face clicked, and folded toward that face by `angle`. One solid."""
    from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
    from mtstudio.kernel import geometry_construct as gc
    from mtstudio.kernel.geometry_arrange import _frame_move
    from mtstudio.kernel.geometry_frame import _span
    from mtstudio.kernel.geometry_kernel import KERNEL, _carry, _num, native_solid, shape_of
    fixed, moving = raw['fixed'], raw['moving']
    base, flap = shape_of(fixed), shape_of(moving)
    thick, drop = _num(raw['thickness'], 'thickness', positive=True), _num(raw.get('drop') or 0.0, 'drop', nonnegative=True)
    angle = float(raw.get('angle') or 0.0)
    if not 0 <= angle <= math.pi + 1e-9:
        raise ValueError('Living hinge: the angle is from 0 (flat) to 180 degrees (folded shut)')
    near = gc.picks(raw, 'at', 1)[0][0]
    face = gc.picked_face(base, near)
    top, up = gc.planar(face)
    best, theirs = None, flat_faces(flap)
    for _, spot, normal in flat_faces(base):      # the two sides that look at each other across the gap
        if abs(_dot(normal, up)) > 1e-6:
            continue
        for _, other, way in theirs:
            gap = _dot(_sub(other, spot), normal)
            if _dot(normal, way) < -1 + 1e-9 and gap > 1e-6 and (best is None or gap < best[0]):
                best = (gap, spot, normal)
    if best is None:
        raise ValueError('Living hinge: the two parts have no sides that face each other across a gap. Draw them flat, side by side, with the length of the hinge between them')
    gap, side, over = best
    along = _cross(up, over)
    spans = [_span(shape, along) for shape in (base, flap)]
    low, high = max(s[0] for s in spans), min(s[1] for s in spans)
    inset = _num(raw.get('inset') or 0.0, 'inset', nonnegative=True)
    low, high = low + inset, high - inset
    if high - low < thick:
        raise ValueError('Living hinge: the two parts do not lie side by side along the hinge')
    radius = gap / angle if angle > 1e-9 else math.inf
    if radius <= thick / 2 * (1 + 1e-9):
        raise ValueError(f'Living hinge: a strip {gap * MM:g} mm long and {thick * MM:g} mm thick can not bend {math.degrees(angle):g} degrees. Move the parts further apart, or make the strip thinner')
    deep = drop + thick / 2
    start = _add(_add(_mul(_dot(side, over), over), _mul(_dot(top, up) - deep, up)), _mul(low, along))
    strip = native_solid({'op': 'hinge_strip', 'start': start, 'up': list(up), 'over': list(over), 'along': along, 'long': high - low, 'gap': gap, 'thickness': thick, 'angle': angle})
    if angle > 1e-9:      # the flap goes with the end of the strip: shifted to its start, turned, and out along the arc
        turn, move = gp_Trsf(), gp_Trsf()
        turn.SetRotation(gp_Ax1(gp_Pnt(*start), gp_Dir(*_cross(over, up))), angle)
        shift = _add(_mul(radius * (1 - math.cos(angle)), up), _mul(radius * math.sin(angle), over))
        move.SetTranslation(gp_Vec(*shift))
        back = gp_Trsf()
        back.SetTranslation(gp_Vec(*_mul(-gap, over)))
        moving = _frame_move(moving, move.Multiplied(turn).Multiplied(back))
        if volume_of(common(base, shape_of(moving))) > 1e-12:
            raise ValueError(f'Living hinge: folded {math.degrees(angle):g} degrees the two parts run into each other. Fold less, move them further apart, or put the hinge lower (drop)')
    made = fixed
    for piece in (strip, moving):
        joined = KERNEL['booleanUnion'][3]({'target': made, 'tool': piece})
        made = joined.get('solid', joined)
    shut = 2 * gap / math.pi - 2 * deep      # between the two faces when the hinge is folded all the way
    made = _carry(made, fixed)
    made['properties'] = {**(made.get('properties') or {}), 'Hinge strip': f'{thick * MM:g} mm thick, {gap * MM:g} mm long', 'Gap when shut': f'{shut * MM:.2f} mm'}
    if angle > 1e-9:
        made['properties']['Hinge stretch'] = f'{thick / (2 * radius) * 100:.1f} % at the outside'
    if shut < -1e-6:
        made['warnings'] = [f'Folded shut, the two faces would go {-shut * MM:.2f} mm into each other: put the hinge less deep (drop) or the parts further apart']
    return {'solid': made, 'shutGap': shut}
