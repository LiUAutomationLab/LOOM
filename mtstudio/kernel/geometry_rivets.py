"""Solid and blind rivets through several sheets (gap audit 2026-12-13, TR-060).

The sizes are the spec pack rivets: diameter, head and hole of DIN 660 (round head), DIN 661 (countersunk) and ISO 15977 (blind, aluminium with a steel pin), each
row with its source. A click on a sheet drills the hole through every sheet under it; a click in a hole that is there uses it, and the holes like it. The stack is
measured at each hole, and the length follows from it: a blind rivet by the grip range of the standard, a solid one by the metal its formed head takes (the next
standard length up). The rivet is drawn as it sits after setting: it fills the hole and has its second head. The bulb of a blind rivet has no size in the
standard; it is drawn 1.5 diameters wide and as long as the metal left over gives.
"""
from __future__ import annotations

import math

MM = 1000.0
PACK = 'rivets.json'
LENGTHS = (2, 3, 4, 5, 6, 8, 10, 12, 14, 16, 18, 20, 22, 25, 28, 30, 32, 35, 38, 40)      # mm, DIN 660 and DIN 661
NAMES = {'round head': 'Round head rivet', 'countersunk': 'Countersunk rivet', 'blind': 'Blind rivet'}
BULB = 1.5
EDGE = 2.0       # least distance from the middle of a rivet to an edge, in diameters: the usual shop rule
LOOSE = 0.15     # mm a hole may be wider than its size


def _row(name):
    from mtstudio.kernel.geometry_specs import _pack
    table = _pack(PACK)
    if name not in table:
        raise ValueError(f'Choose the rivet from the list: {", ".join(table)}')
    row = table[name]
    missing = [key for key in ('kind', 'diameter', 'head', 'headHeight', 'hole', 'standard', *(('grips',) if row.get('kind') == 'blind' else ())) if not row.get(key)]
    if missing or row['kind'] not in NAMES:
        raise ValueError(f"'{name}' of the table of rivets has no {' and no '.join(missing) or 'kind round head, countersunk or blind'}")
    return {'name': name, **row}


def cap_volume(width, height):
    """mm3 of a round head: a slice of a ball."""
    return math.pi * height * (3 * (width / 2) ** 2 + height ** 2) / 6


def rivet_length(row, stack):
    """(length, grip text) in mm for a stack of sheets."""
    d = row['diameter']
    if row['kind'] == 'blind':
        fits = [length for length, low, high in row['grips'] if low - 1e-6 <= stack <= high + 1e-6]
        if not fits:
            least, most = min(g[1] for g in row['grips']), max(g[2] for g in row['grips'])
            raise ValueError(f"The sheets are {stack:.3g} mm together and {row['name']} holds {least:g} to {most:g} mm: choose another diameter")
        length = min(fits)
        low, high = next((g[1], g[2]) for g in row['grips'] if g[0] == length)
        return length, f'{low:g} to {high:g} mm'
    sunk = row['headHeight'] if row['kind'] == 'countersunk' else 0.0      # its own head lies inside the stack, and its length is measured over it
    metal = math.pi / 4 * row['hole'] ** 2 * max(0.0, stack - sunk) + cap_volume(row.get('formedHead') or row['head'], row.get('formedHeight') or row['headHeight'])
    needed = sunk + metal / (math.pi / 4 * d ** 2)
    length = next((value for value in LENGTHS if value >= needed - 1e-6), None)
    if length is None:
        raise ValueError(f"The sheets are {stack:.3g} mm together: {row['name']} would have to be {needed:.1f} mm long and the longest is {LENGTHS[-1]} mm")
    return length, ''


def make_rivet(spec):
    """One set rivet: `low` and `high` are where the stack begins and ends along the axis, from the side of its own head."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeRevol
    from OCP.GC import GC_MakeArcOfCircle
    from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt
    from mtstudio.kernel.geometry_kernel import _single_solid
    from mtstudio.kernel.sketch import plane_basis
    origin, way = spec['origin'], spec['axis']
    side = plane_basis(list(way))[0]
    at = lambda r, z: gp_Pnt(*[o + r * s + z * w for o, s, w in zip(origin, side, way)])
    low, high, bore, kind = spec['low'], spec['high'], spec['bore'] / 2, spec['kind']
    wire = BRepBuilderAPI_MakeWire()

    def line(a, b):
        if math.dist(a, b) > 1e-9:
            wire.Add(BRepBuilderAPI_MakeEdge(at(*a), at(*b)).Edge())

    def cap(a, b, width, height, base, sign):      # the arc of a ball between its top on the axis and its rim
        ball = (width * width + height * height) / (2 * height)
        turn = math.asin(width / ball) / 2 if height <= width else (math.pi - math.asin(width / ball)) / 2
        middle = (ball * math.sin(turn), base + sign * (height - ball + ball * math.cos(turn)))
        wire.Add(BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(at(*a), at(*middle), at(*b)).Value()).Edge())
    wide, tall = spec['head'] / 2, spec['headHeight']
    if kind == 'countersunk':
        start = (0.0, low)
        line(start, (wide, low))
        line((wide, low), (bore, low + tall))
        line((bore, low + tall), (bore, high))
    else:
        start = (0.0, low - tall)
        cap(start, (wide, low), wide, tall, low, -1)
        line((wide, low), (bore, low))
        line((bore, low), (bore, high))
    out, height = spec['farHead'] / 2, spec['farHeight']
    line((bore, high), (out, high))
    if kind == 'blind':
        line((out, high), (out, high + height))
        line((out, high + height), (0.0, high + height))
    else:
        cap((out, high), (0.0, high + height), out, height, high, 1)
    line((0.0, high + height), start)
    return _single_solid(BRepPrimAPI_MakeRevol(BRepBuilderAPI_MakeFace(wire.Wire(), True).Face(), gp_Ax1(gp_Pnt(*origin), gp_Dir(*way))).Shape(), 'Rivet')


def _rivet(row, origin, way, low, high, bore, material):
    from mtstudio.kernel.geometry_kernel import native_solid, op_assign_material
    stack, d = MM * (high - low), row['diameter']
    length, grip = rivet_length(row, stack)
    if row['kind'] == 'blind':
        left = max(0.5, length - stack)
        far = BULB * d, left * d * d / (BULB * d) ** 2 + 0.5
    else:
        far = row.get('formedHead') or row['head'], row.get('formedHeight') or row['headHeight']
    solid = native_solid({'op': 'rivet', 'kind': row['kind'], 'origin': list(origin), 'axis': list(way), 'low': low, 'high': high, 'bore': bore, 'head': row['head'] / MM,
                          'headHeight': row['headHeight'] / MM, 'farHead': far[0] / MM, 'farHeight': far[1] / MM})
    solid['properties'] = {'Part number': f"{row['standard']} - {d:g} x {length:g}", 'Description': f"{NAMES[row['kind']]} {d:g} x {length:g}", 'Standard': row['standard'],
                           'Grip': grip or f'{stack:.3g} mm'}
    return op_assign_material({'solid': solid, 'material': material}) if material else solid


def _fitting(bore, kind):
    """The rivet of the table for a hole (mm) that is there."""
    from mtstudio.kernel.geometry_specs import _pack
    fits = [(abs(row['hole'] - bore), name) for name, row in _pack(PACK).items() if row.get('kind') == kind and row['diameter'] < bore + 1e-6 and -1e-6 <= bore - row['hole'] + 1e-3 <= LOOSE + 1e-3]
    if not fits:
        holes = ', '.join(f"{row['hole']:g}" for row in _pack(PACK).values() if row.get('kind') == kind)
        raise ValueError(f'No {NAMES[kind].lower()} of the table goes in a {bore:g} mm hole: they need {holes} mm')
    return _row(min(fits)[1])


def _cut(solid, tools):
    """The sheet with the tools taken out, still the part it was (its name, material, flat pattern)."""
    from mtstudio.kernel.geometry_kernel import _carry, native_solid, spec_of
    for tool in tools:
        was = solid
        solid = _carry(native_solid({'op': 'boolean', 'kind': 'difference', 'a': spec_of(was), 'b': tool}), was)
        if isinstance(was.get('sheet'), dict):
            solid['sheet'] = {**was['sheet'], 'cuts': [*(was['sheet'].get('cuts') or []), {'tool': tool, 'after': len(was['sheet']['bends'])}]}
    return solid


def _nearest_way(sheets, point, reach=0.02):
    """The way into the nearest flat face within 20 mm, or None."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_kernel import _face_normal, _unique_faces, shape_of
    from mtstudio.kernel.true_distance import distance
    vertex, best = BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex(), (reach, None)
    for solid in sheets:
        for face in _unique_faces(shape_of(solid)):
            normal = _face_normal(face)
            away = distance(vertex, face).Value() if normal is not None else math.inf
            if away < best[0]:
                best = (away, [-float(c) for c in normal])
    return best[1]


def _outside(sheets, point):
    """(where the rivet starts, the way in from its head) of a click on a sheet. When the sheet was made thicker since, the click lies inside it: then the
    rivet starts on the outer side of that sheet, with its head where it was."""
    from mtstudio.kernel.geometry_assembly_machining import _drill_way, _through
    from mtstudio.kernel.geometry_kernel import shape_of
    try:
        way, back = _drill_way(sheets, point), 0.1
    except ValueError:      # no face at the click any more
        way, back = _nearest_way(sheets, point), 0.1
        if way is None:
            raise
    start = [p - back * w for p, w in zip(point, way)]
    spans = sorted((low - back, high - back, number) for number, solid in enumerate(sheets) for low, high in _through(shape_of(solid), start, way))
    here = next((k for k, (low, high, _) in enumerate(spans) if low < -1e-5 and high > 1e-5), None)
    if here is None:
        return list(point), way
    first = last = here
    while first and spans[first][0] - spans[first - 1][1] < 0.02:
        first -= 1
    while last < len(spans) - 1 and spans[last + 1][0] - spans[last][1] < 0.02:
        last += 1
    low, high = spans[first][0], spans[last][1]
    turned = not point.facing and (here == last if (here == first) != (here == last) else high < -low)      # the sheet clicked is the outer one, or else the nearer side
    at = high if turned else low
    return [p + at * w for p, w in zip(point, way)], [-w for w in way] if turned else way


def op_rivets(raw):
    from mtstudio.kernel.geometry_assembly_machining import _through
    from mtstudio.kernel.geometry_clinch_fasteners import _nearest_edge
    from mtstudio.kernel.geometry_component_copies import _off_wall
    from mtstudio.kernel.geometry_hole_alignment import holes_of
    from mtstudio.kernel.geometry_hole_fasteners import _at, _dot, _joint, _like, _members, _warn
    from mtstudio.kernel.geometry_kernel import picked_point, shape_of
    sheets = [solid for solid in raw.get('joined') or [] if solid is not None]
    if len(sheets) < 2:
        raise ValueError('Click every sheet the rivets hold together, two or more')
    kind, given = str(raw.get('kind') or 'blind').strip(), str(raw.get('rivet') or '').strip()
    if kind not in NAMES:
        raise ValueError(f'kind is one of {", ".join(NAMES)} (got {kind})')
    row = _row(given) if given else None
    if row:
        kind = row['kind']
    points = [picked_point(point) for point in raw.get('at') or []]
    if not points:
        raise ValueError('Click the sheet where a rivet goes, on the side of its head, or a hole that is there (at)')
    read = [(solid, holes_of(shape_of(solid))) for solid in sheets]
    wanted = []      # (a point on the axis, the way in from the head, fresh)
    for point in points:
        near = [(_off_wall(list(point), hole), k, hole) for k, (_, holes) in enumerate(read) for hole in holes]
        off, number, hole = min(near, key=lambda each: each[0], default=(math.inf, 0, None))
        if off > 2e-4:
            wanted.append((*_outside(sheets, point), None))
            continue
        joint = _joint(_members(read, hole['at'], hole['axis']), hole)
        along = _dot([a - b for a, b in zip(point, hole['at'])], hole['axis'])
        way = list(hole['axis']) if along - joint[0]['low'] < max(each['high'] for each in joint) - along else [-c for c in hole['axis']]
        for found in [hole, *(like for like in _like(read[number][1], hole) if like is not hole)] if raw.get('every') is not False else [hole]:
            if not any(math.dist(found['at'], at) < 1e-6 for at, _, _ in wanted):
                wanted.append((list(found['at']), way, found))
    cuts, made = [[] for _ in sheets], []
    for at, way, hole in wanted:
        mine, said = row, []
        if hole is None:
            mine = mine or _row(next(name for name in _names(kind) if _row(name)['diameter'] == 4))
            spans = sorted((span, number) for number, solid in enumerate(sheets) for span in _through(shape_of(solid), at, way)[:1])
            bore = mine['hole'] / MM
        else:
            spans = sorted(((each['low'], each['high']), each['part']) for each in _joint(_members(read, at, way), hole))
            bores = [2 * each['hole']['radius'] for each in _joint(_members(read, at, way), hole)]
            bore = min(bores)
            mine = mine or _fitting(round(MM * bore, 4), kind)
            if MM * bore < mine['diameter'] + 1e-6 or MM * max(bores) > mine['hole'] + LOOSE + 1e-6:
                raise ValueError(f"{mine['name']} needs a hole of {mine['hole']:g} mm and this one is {MM * (bore if MM * bore < mine['diameter'] + 1e-6 else max(bores)):g} mm: change the hole, or leave rivet empty")
        stack = [spans[0]] if spans else []
        for span in spans[1:]:      # the sheets that lie on each other, from the clicked one on
            gap = span[0][0] - stack[-1][0][1]
            if gap > 0.02:
                break
            if gap > 5e-5:
                said.append(f'There is a gap of {MM * gap:.2g} mm between two of the sheets: a rivet does not close it')
            stack.append(span)
        if len(stack) < 2:
            raise ValueError('The rivet goes through one sheet only: click every sheet it holds')
        low, high = stack[0][0][0], stack[-1][0][1]
        origin = list(at)
        if hole is None:
            tool = {'op': 'cylinder', 'start': _at(origin, way, low - 0.0005), 'end': _at(origin, way, high + 0.0005), 'radius': bore / 2}
            for _, number in stack:
                cuts[number].append(tool)
        if mine['kind'] == 'countersunk':
            first = MM * (stack[0][0][1] - low)
            if mine['headHeight'] > first - 0.2 + 1e-6:
                raise ValueError(f"The head of {mine['name']} is {mine['headHeight']:g} mm deep and the sheet it sits in is {first:.3g} mm: use a round head")
            cuts[stack[0][1]].append({'op': 'cone', 'start': _at(origin, way, low), 'end': _at(origin, way, low + mine['headHeight'] / MM), 'r1': mine['head'] / 2 / MM, 'r2': bore / 2})
        made.append((mine, origin, way, low, high, bore, stack, said))
    result = [_cut(solid, tools) for solid, tools in zip(sheets, cuts)]
    shapes, rivets = [shape_of(solid) for solid in result], []
    holes = [holes_of(shape) for shape in shapes]
    for mine, origin, way, low, high, bore, stack, said in made:
        part = _rivet(mine, origin, way, low, high, bore, str(raw.get('material') or '').strip() or 'Aluminium 6061')
        edge = min(MM * _nearest_edge(shapes[number], _at(origin, way, sum(span) / 2), way, holes[number]) for span, number in stack)
        if edge < EDGE * mine['diameter'] - 1e-6:
            said.append(f"The rivet is {edge:.3g} mm from an edge or bend, middle to edge: {EDGE:g} diameters ({EDGE * mine['diameter']:g} mm) is the usual least")
        for text in said:
            _warn(part, text)
        rivets.append(part)
    return {'sheets': result, 'parts': rivets, 'count': len(rivets)}


def _names(kind):
    from mtstudio.kernel.geometry_specs import _pack
    return [name for name, row in _pack(PACK).items() if row.get('kind') == kind]
