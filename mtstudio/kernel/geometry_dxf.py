"""DXF import for sheet metal: a flat outline drawn in any CAD system (DXF LINE, ARC, CIRCLE, LWPOLYLINE and POLYLINE entities) becomes a base flange.

The outline is the loop with the largest extent; every other closed loop (circles, slots, cut-outs) is a hole. Units are millimetres unless `scale`
(metres per drawing unit) says otherwise. The file must lie inside the model library."""
from __future__ import annotations

import math
from pathlib import Path


def dxf_file(relative):
    from mtstudio.kernel.geometry_kernel import STEP_ROOT
    text = str(relative).strip().replace(chr(92), '/')
    if not text or text.startswith('/') or ':' in text or '..' in Path(text).parts:
        raise ValueError('DXF path must be relative to the model library, for example "User Library/Parts/blank.dxf"')
    path = (STEP_ROOT / text).resolve()
    if STEP_ROOT.resolve() not in path.parents:
        raise ValueError('DXF path must stay inside the model library')
    if path.suffix.lower() != '.dxf':
        raise ValueError('Only .dxf files can be imported')
    if not path.is_file():
        raise ValueError(f'DXF file not found in the model library: {text}')
    return path


def _pairs(text):
    lines = text.splitlines()
    for code, value in zip(lines[0::2], lines[1::2]):
        try:
            yield int(code.strip()), value.strip()
        except ValueError:
            continue


def _bulge_arc(a, b, bulge):
    """Segment from a to b with a bulge (tan of a quarter of the sweep): a line when the bulge is 0, else ('arc', a, middle, b)."""
    if abs(bulge) < 1e-12:
        return ('line', a, b)
    chord = math.dist(a, b)
    sagitta = abs(bulge) * chord / 2
    mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    direction = ((b[0] - a[0]) / chord, (b[1] - a[1]) / chord)
    left = (-direction[1], direction[0])
    side = 1.0 if bulge > 0 else -1.0
    return ('arc', a, (mid[0] + side * -left[0] * sagitta, mid[1] + side * -left[1] * sagitta), b)


def parse_dxf(text):
    """The entities of a DXF's ENTITIES section as 2D segments: ('line', a, b), ('arc', a, middle, b) and ('circle', centre, radius), in drawing units."""
    segments = []
    entity, data, vertices, closed = None, {}, [], False

    def finish():
        nonlocal entity, data, vertices, closed
        if entity == 'LINE':
            segments.append(('line', (data[10], data[20]), (data[11], data[21])))
        elif entity == 'CIRCLE':
            segments.append(('circle', (data[10], data[20]), data[40]))
        elif entity == 'ARC':
            centre, radius = (data[10], data[20]), data[40]
            start, end = math.radians(data[50]), math.radians(data[51])
            sweep = (end - start) % (2 * math.pi)
            point = lambda t: (centre[0] + radius * math.cos(t), centre[1] + radius * math.sin(t))
            segments.append(('arc', point(start), point(start + sweep / 2), point(start + sweep)))
        elif entity in ('LWPOLYLINE', 'POLYLINE') and len(vertices) >= 2:
            ring = vertices + ([vertices[0]] if closed else [])
            for (x0, y0, bulge), (x1, y1, _) in zip(ring, ring[1:]):
                segments.append(_bulge_arc((x0, y0), (x1, y1), bulge))
        entity, data, vertices, closed = None, {}, [], False
    in_entities = False
    section = None
    for code, value in _pairs(text):
        if code == 0:
            if entity in ('LINE', 'CIRCLE', 'ARC', 'LWPOLYLINE') or (entity == 'POLYLINE' and value in ('SEQEND',)):
                finish()
            if value == 'SECTION':
                section = '?'
            elif value == 'ENDSEC':
                in_entities, section = False, None
            elif value == 'VERTEX' and entity == 'POLYLINE':
                vertices.append([0.0, 0.0, 0.0])
                entity = 'POLYLINE'
                data['vertex'] = True
            elif in_entities and value in ('LINE', 'CIRCLE', 'ARC', 'LWPOLYLINE', 'POLYLINE'):
                entity, data, vertices, closed = value, {}, [], False
            continue
        if code == 2 and section == '?':
            in_entities, section = value == 'ENTITIES', None
            continue
        if entity is None:
            continue
        if entity == 'LWPOLYLINE':
            if code == 70:
                closed = bool(int(float(value)) & 1)
            elif code == 10:
                vertices.append([float(value), 0.0, 0.0])
            elif code == 20 and vertices:
                vertices[-1][1] = float(value)
            elif code == 42 and vertices:
                vertices[-1][2] = float(value)
        elif entity == 'POLYLINE':
            if data.get('vertex') and vertices:
                if code == 10:
                    vertices[-1][0] = float(value)
                elif code == 20:
                    vertices[-1][1] = float(value)
                elif code == 42:
                    vertices[-1][2] = float(value)
            elif code == 70:
                closed = bool(int(float(value)) & 1)
        else:
            try:
                data[code] = float(value)
            except ValueError:
                pass
    if entity:
        finish()
    return segments


def chain_loops(segments, tolerance):
    """Join the segments end to end into closed loops (lists of segments, each in travel order); circles are loops of their own.

    Each step takes the first segment, in the order given, that has an end near the loop's tail (its start preferred to its end), as it
    always did; the ends are filed on a grid one tolerance wide so that the candidates are found without looking at every segment (a
    drawing of 10,000 pieces took 5 s)."""
    loops = [[s] for s in segments if s[0] == 'circle']
    pending = [s for s in segments if s[0] != 'circle']
    near = lambda p, q: math.dist(p, q) <= tolerance
    cell = tolerance if tolerance > 0 else 1.0
    cell_of = lambda point: (math.floor(point[0] / cell), math.floor(point[1] / cell))
    starts, ends = {}, {}
    for number, segment in enumerate(pending):
        starts.setdefault(cell_of(segment[1]), []).append(number)
        ends.setdefault(cell_of(segment[-1]), []).append(number)
    alive = [True] * len(pending)
    first = 0

    def first_match(tail):
        """The lowest number of a pending segment with an end near the tail, or None."""
        column, row = cell_of(tail)
        best = None
        for index in (starts, ends):
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for number in index.get((column + dx, row + dy), ()):
                        if alive[number] and (best is None or number < best):
                            segment = pending[number]
                            if near(segment[1], tail) or near(segment[-1], tail):
                                best = number
        return best

    while True:
        while first < len(pending) and not alive[first]:
            first += 1
        if first == len(pending):
            break
        alive[first] = False
        loop = [pending[first]]
        while not near(loop[0][1], loop[-1][-1]):
            tail = loop[-1][-1]
            number = first_match(tail)
            if number is None:
                raise ValueError(f'The drawing has an open outline: a path of {len(loop)} segments does not close near ({tail[0]:g}, {tail[1]:g})')
            segment = pending[number]
            alive[number] = False
            if near(segment[1], tail):
                loop.append(segment)
            else:
                loop.append((segment[0], segment[-1], *reversed(segment[1:-1]), segment[1]) if segment[0] == 'arc' else ('line', segment[2], segment[1]))
        loops.append(loop)
    return loops


def _extent(loop):
    points = []
    for s in loop:
        if s[0] == 'circle':
            (x, y), r = s[1], s[2]
            points += [(x - r, y - r), (x + r, y + r)]
        else:
            points += list(s[1:])
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return (max(xs) - min(xs)) * (max(ys) - min(ys))


def sheet_from_dxf(raw):
    from mtstudio.kernel.geometry_kernel import _num
    from mtstudio.kernel.geometry_sheet import base
    from mtstudio.kernel.sketch import plane_basis
    scale = _num(raw.get('scale', 0.001), 'scale', positive=True)
    segments = parse_dxf(dxf_file(raw['path']).read_text(encoding='utf-8', errors='replace'))
    if not segments:
        raise ValueError('The DXF has no lines, arcs, circles or polylines to make an outline from')
    loops = chain_loops(segments, 1e-4 / max(scale * 1000, 1e-9) + 1e-6)
    loops.sort(key=_extent, reverse=True)
    plane = raw['plane']
    origin = [float(c) for c in plane['origin']]
    u, v, n = plane_basis([float(c) for c in plane['normal']], plane.get('xDirection'))
    to3d = lambda p: [origin[i] + scale * (p[0] * u[i] + p[1] * v[i]) for i in range(3)]
    built = []
    for loop in loops:
        row = []
        for s in loop:
            if s[0] == 'circle':
                row.append({'kind': 'circle', 'center': to3d(s[1]), 'radius': s[2] * scale})
            elif s[0] == 'line':
                row.append({'kind': 'line', 'a': to3d(s[1]), 'b': to3d(s[2])})
            else:
                row.append({'kind': 'arc', 'a': to3d(s[1]), 'm': to3d(s[2]), 'b': to3d(s[3])})
        built.append(row)
    solid = base({**raw, 'profile': {'loops': built, 'normal': list(n)}})
    properties = dict(solid.get('properties') or {})
    properties['Source'] = f"DXF {raw['path']}"
    properties['Holes'] = f'{len(built) - 1} cut-outs from the drawing' if len(built) > 1 else ''
    solid['properties'] = {k: v for k, v in properties.items() if v}
    return solid
