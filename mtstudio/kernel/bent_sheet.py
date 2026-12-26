"""A plate of one thickness with bends in it, drawn as a plain solid: is it a bent sheet, and where are its bends and holes? (2026-12-24)

    found = bent_sheet(shape, volume)
    found.sheet    the record Sheet Metal writes on its own parts (thickness, bends, cuts), as far as geometry_sheet.sheet_findings reads it, or None
    found.why      one line: what was found, or why the shape is not clear

Read from the exact shape, never from names. A flat is two parallel faces one thickness apart. Two flats make a bend when faces that turn from one to the
other join them on both sides, and the two corners measure as arcs round one centre, one thickness apart; so a bend drawn with straight facets counts as
well as a round one. The flats and bends must add up to the volume: a rib, a boss or a step is not a bent sheet, and the answer says it is not clear.
"""
from __future__ import annotations

import math
from typing import NamedTuple

NEAR = 2e-7             # metres: two faces this close to one thickness apart are
SAME = 0.03             # share of the thickness a bend's two arcs may differ from it
VOLUME = 0.03           # share of the volume the flats and bends may miss
LEAST_WIDTH = 1.0       # a flat is at least this many thicknesses wide: narrower is a facet or an edge
MOST_FACES = 600        # more than this is no simple bent part, and pairing the faces would be slow


class Found(NamedTuple):
    sheet: dict | None
    why: str = ''
    near: bool = False      # not a sheet, but it looks enough like one to say why


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _add(a, b, k=1.0):
    return tuple(x + k * y for x, y in zip(a, b))


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(a):
    size = math.sqrt(_dot(a, a))
    return tuple(x / size for x in a) if size > 1e-12 else None


def _read(shape):
    """[face]: {'n': outward normal of a plane | None, 'axis': of a cylinder | None, 'area', 'points' (its corners), 'rounds': [(centre, radius)] of its holes}
    and {face: faces it shares an edge with}."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
    from OCP.BRepGProp import BRepGProp
    from OCP.BRepTools import BRepTools
    from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Cylinder, GeomAbs_Plane
    from OCP.GProp import GProp_GProps
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_REVERSED, TopAbs_VERTEX, TopAbs_WIRE
    from OCP.TopExp import TopExp, TopExp_Explorer
    from mtstudio.kernel.occ_compat import indexed_map_of_shape, occ_edge, occ_face, occ_vertex
    index, edges = indexed_map_of_shape(), indexed_map_of_shape()
    TopExp.MapShapes_s(shape, TopAbs_FACE, index)
    TopExp.MapShapes_s(shape, TopAbs_EDGE, edges)
    if index.Extent() > MOST_FACES:
        return None, None
    faces, on = [], {}

    def each(of, kind):
        explorer = TopExp_Explorer(of, kind)
        while explorer.More():
            yield explorer.Current()
            explorer.Next()

    for number in range(index.Extent()):
        face, props = occ_face(index.FindKey(number + 1)), GProp_GProps()
        BRepGProp.SurfaceProperties_s(face, props)
        surface, row = BRepAdaptor_Surface(face), {'n': None, 'axis': None, 'area': abs(props.Mass()), 'rounds': [], 'cuts': 0}
        if surface.GetType() == GeomAbs_Plane:
            way = surface.Plane().Axis().Direction()
            sign = (-1.0 if face.Orientation() == TopAbs_REVERSED else 1.0) * (1.0 if surface.Plane().Direct() else -1.0)
            row['n'] = (sign * way.X(), sign * way.Y(), sign * way.Z())
        elif surface.GetType() == GeomAbs_Cylinder:
            way = surface.Cylinder().Axis().Direction()
            row['axis'] = (way.X(), way.Y(), way.Z())
        point = lambda vertex: (lambda p: (p.X(), p.Y(), p.Z()))(BRep_Tool.Pnt_s(occ_vertex(vertex)))
        outer = BRepTools.OuterWire_s(face)
        row['points'] = [point(vertex) for vertex in each(outer, TopAbs_VERTEX)]
        for wire in each(face, TopAbs_WIRE):
            circles, whole = {}, True
            for edge in each(wire, TopAbs_EDGE):
                on.setdefault(edges.FindIndex(edge), set()).add(number)
                if row['n'] is None or wire.IsSame(outer):
                    continue
                curve = BRepAdaptor_Curve(occ_edge(edge))
                if curve.GetType() != GeomAbs_Circle:
                    whole = False
                    continue
                middle, radius = curve.Circle().Location(), curve.Circle().Radius()
                key = tuple(round(value, 7) for value in (middle.X(), middle.Y(), middle.Z(), radius))
                circles[key] = circles.get(key, 0.0) + abs(curve.LastParameter() - curve.FirstParameter())
            if row['n'] is not None and not wire.IsSame(outer):
                if whole and len(circles) == 1 and abs(next(iter(circles.values())) - 2 * math.pi) < 1e-3:
                    *centre, radius = next(iter(circles))
                    row['rounds'].append((tuple(centre), radius))
                else:
                    row['cuts'] += 1
        faces.append(row)
    beside = {number: set() for number in range(len(faces))}
    for joined in on.values():
        for number in joined:
            beside[number] |= joined - {number}
    return faces, beside


def _extent(points, way):
    along = [_dot(point, way) for point in points]
    return min(along), max(along)


def _width(face):
    """The smaller of a flat face's two sizes, along its longest side and across it."""
    points = face['points']
    sides = sorted((_add(b, a, -1) for a, b in zip(points, points[1:] + points[:1])), key=lambda side: -_dot(side, side))
    along = _unit(sides[0]) if sides else None
    if along is None:
        return 0.0
    across = _cross(face['n'], along)
    return min((lambda ends: ends[1] - ends[0])(_extent(points, way)) for way in (along, across))


def _behind(face, others):
    """[(distance, other)] of the faces that look the other way behind this one and lie over it, the nearest first."""
    n, found = face['n'], []
    along = _unit(_cross(n, (1.0, 0.0, 0.0) if abs(n[0]) < 0.9 else (0.0, 1.0, 0.0)))
    ways = (along, _cross(n, along))
    boxes = [_extent(face['points'], way) for way in ways]
    for other in others:
        if _dot(n, other['n']) > -0.999999:
            continue
        distance = _dot(n, _add(face['points'][0], other['points'][0], -1))
        if distance < 1e-6:
            continue
        if all(min(box[1], mine[1]) - max(box[0], mine[0]) > 1e-6 for box, mine in zip((_extent(other['points'], way) for way in ways), boxes)):
            found.append((distance, other))
    return sorted(found, key=lambda row: row[0])


def _turns(faces, beside, start, end, line):
    """Whether faces that turn about `line`, from the one flat face to the other, join the two."""
    a, b = faces[start]['n'], faces[end]['n']
    whole = math.acos(max(-1.0, min(1.0, _dot(a, b))))
    seen, left = {start}, [start]
    while left:
        for number in beside[left.pop()]:
            if number == end:
                return True
            face = faces[number]
            if number in seen:
                continue
            if face['axis'] is not None:
                between = abs(_dot(face['axis'], line)) > 0.9999
            elif face['n'] is not None:
                parts = [math.acos(max(-1.0, min(1.0, _dot(face['n'], n)))) for n in (a, b)]
                between = abs(_dot(face['n'], line)) < 1e-4 and min(parts) > 1e-3 and abs(sum(parts) - whole) < 1e-3
            else:
                between = False
            if between:
                seen.add(number)
                left.append(number)
    return False


def _corner(first, second, line):
    """(the point where the two faces' planes cross, how far each face stays from it): the arc between them has radius = that distance / tan(angle / 2)."""
    a, b = first['n'], second['n']
    da, db, c = _dot(a, first['points'][0]), _dot(b, second['points'][0]), _dot(a, b)
    k = 1 - c * c
    at = _add(tuple((da - db * c) / k * x for x in a), b, (db - da * c) / k)      # on both planes, nearest the origin
    out = []
    for face in (first, second):
        inward = _cross(line, face['n'])
        middle = _add(tuple(sum(p[i] for p in face['points']) / len(face['points']) for i in range(3)), at, -1)
        if _dot(middle, inward) < 0:
            inward = tuple(-x for x in inward)
        out.append((min(_dot(_add(point, at, -1), inward) for point in face['points']), inward))
    return at, out


def bent_sheet(shape, volume=None) -> Found:
    faces, beside = _read(shape)
    if faces is None:
        return Found(None, 'It has too many faces to read as one bent sheet.')
    planes = sorted((face for face in faces if face['n'] is not None and len(face['points']) >= 3), key=lambda face: -face['area'])
    if len(planes) < 4:
        return Found(None, 'It has no flat sides one thickness apart.')
    pairs = _behind(planes[0], planes[1:])
    if not pairs:
        return Found(None, 'It has no flat sides one thickness apart.')
    t, number = pairs[0][0], {id(face): index for index, face in enumerate(faces)}
    flats, used = [], set()
    for face in planes:
        if id(face) in used or _width(face) < LEAST_WIDTH * t:
            continue
        for distance, other in _behind(face, [row for row in planes if id(row) not in used and row is not face]):
            if abs(distance - t) > max(NEAR, 1e-5 * t):
                break
            if _width(other) >= LEAST_WIDTH * t:
                used |= {id(face), id(other)}
                flats.append((face, other))
                break
    if len(flats) < 2:
        return Found(None, 'It has no bends: one flat plate, or no plate at all.')
    bends, joined, odd = [], [], ''
    for i, one in enumerate(flats):
        for j in range(i + 1, len(flats)):
            two = flats[j]
            for a, b in ((one, two), (one, two[::-1])):      # the faces on the outside of the bend, then those on its inside
                line = _unit(_cross(a[0]['n'], b[0]['n']))
                if line is None or abs(_dot(a[0]['n'], b[0]['n'])) > 0.99999:
                    continue
                if not (_turns(faces, beside, number[id(a[0])], number[id(b[0])], line) and _turns(faces, beside, number[id(a[1])], number[id(b[1])], line)):
                    continue
                angle = math.acos(max(-1.0, min(1.0, _dot(a[0]['n'], b[0]['n']))))
                (_, first), (at, second) = _corner(a[0], b[0], line), _corner(a[1], b[1], line)
                sizes = [distance / math.tan(angle / 2) for distance, _ in (*first, *second)]
                outside = min(_dot(a[0]['n'], _add(point, a[0]['points'][0], -1)) for point in b[0]['points']) < -1e-6      # the other flat lies behind this face: the bend's outside
                radii = (sum(sizes[2:]) / 2, sum(sizes[:2]) / 2) if outside else (sum(sizes[:2]) / 2, sum(sizes[2:]) / 2)      # inside, outside
                if radii[0] < -SAME * t or abs(sizes[0] - sizes[1]) > SAME * t or abs(sizes[2] - sizes[3]) > SAME * t or abs(radii[1] - radii[0] - t) > SAME * t:
                    odd = f'a corner is not an even bend: {max(radii[0], 0) * 1000:.3g} mm inside and {radii[1] * 1000:.3g} mm outside, where {t * 1000:.3g} mm plate needs them {t * 1000:.3g} mm apart'
                    continue
                inside = (a, b, second, at) if outside else (a[::-1], b[::-1], first, _corner(a[0], b[0], line)[0])
                bends.append({'i': i, 'j': j, 'radius': max(radii[0], 0.0), 'angle': angle, 'line': line, 'at': inside[3], 'ways': [way for _, way in inside[2]], 'back': [d for d, _ in inside[2]], 'faces': (inside[0][1], inside[1][1])})
                joined.append((i, j))
                break
    if not bends:
        return Found(None, f'It has {t * 1000:.3g} mm flat sides, but {odd or "nothing bends from one to the other"}.', bool(odd))
    reached, more = {joined[0][0]}, True
    while more:
        more = [j if i in reached else i for i, j in joined if (i in reached) != (j in reached)]
        reached |= set(more)
    if len(bends) >= len(reached):
        return Found(None, 'It closes on itself like a tube: not one bent sheet.')
    record, solid = [], 0.0
    for index in reached:
        solid += t * sum(face['area'] for face in flats[index]) / 2
    for bend in bends:
        if bend['i'] not in reached:
            continue
        line, ends = bend['line'], [_extent(face['points'], bend['line']) for face in bend['faces']]
        low, high = max(end[0] for end in ends), min(end[1] for end in ends)
        lengths = [(lambda ends: ends[1] - ends[0])(_extent(face['points'], way)) for face, way in zip(bend['faces'], bend['ways'])]
        start = _add(_add(bend['at'], line, low - _dot(bend['at'], line)), bend['ways'][0], bend['back'][0])
        solid += bend['angle'] / 2 * ((bend['radius'] + t) ** 2 - bend['radius'] ** 2) * (high - low)
        record.append({'radius': bend['radius'], 'angle': bend['angle'], 'thickness': t, 'start': list(start), 'd': list(line), 'width': high - low, 'length': min(lengths), 'parent': -1})
    if volume is None:
        from OCP.BRepGProp import BRepGProp
        from OCP.GProp import GProp_GProps
        props = GProp_GProps()
        BRepGProp.VolumeProperties_s(shape, props)
        volume = abs(props.Mass())
    if abs(solid - volume) > VOLUME * volume or len(reached) < len(flats):
        return Found(None, f'It has {_bends(len(record))} in {t * 1000:.3g} mm plate, but other material too, so it is not clearly one bent sheet.', True)
    cuts, other = [], 0
    for index in reached:
        front, back = flats[index]
        other += max(front['cuts'], back['cuts'])
        for centre, radius in front['rounds']:
            through = [size for middle, size in back['rounds'] if math.dist(_add(middle, front['n'], t), centre) < 1e-5]
            if not through:
                continue
            gaps = []
            for place, bend in enumerate(row for row in bends if row['i'] in reached):
                side = 0 if bend['i'] == index else 1 if bend['j'] == index else None
                if side is None:
                    continue
                along = _dot(_add(centre, record[place]['start'], -1), bend['line'])
                if -radius <= along <= record[place]['width'] + radius:
                    gaps.append((place, _dot(_add(centre, bend['at'], -1), bend['ways'][side]) - bend['back'][side]))
            cuts.append({'start': list(centre), 'radius': min(radius, *through), 'widest': max(radius, *through), 'after': len(record), 'gaps': gaps})
    said = f'{t * 1000:.4g} mm plate with {_bends(len(record))}' + (f' and {len(cuts)} round hole{"" if len(cuts) == 1 else "s"}' if cuts else '')
    return Found({'thickness': t, 'bends': record, 'cuts': cuts, 'recognised': True, 'other_cuts': other}, said)


def _bends(count):
    return f'{count} bend{"" if count == 1 else "s"}'
