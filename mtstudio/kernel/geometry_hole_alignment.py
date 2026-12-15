"""Hole alignment: holes of neighbouring parts that should line up and do not.

A hole is read from the exact shape, not from how it was made: the inside cylinders of a body that go (nearly) all the way round, pieces on one
axis taken together (a counterbore, a hole cut in two by a cross hole). So holes cut with any tool, and holes of an imported part, count too.

Two holes of two different bodies are compared when one carries on where the other ends: the axes nearly parallel, the ends within `gap` of
each other along the axis, and the axes no further apart than `reach`. A hole that has a partner in line in the other part is never also
compared with that partner's neighbours, so a dense pattern does not report every next hole. A bore nested inside another one (a bush in its
housing) is not a pair of holes: it does not carry the other on.

All lengths are metres, angles degrees.
"""
from __future__ import annotations

import math

ALIGNED = 1e-5          # 0.01 mm: closer axes than this count as in line
ALIGNED_ANGLE = 0.1     # degrees
PARALLEL = 10.0         # degrees: holes further out of line than this are not the same joint
GAP = 0.005             # how far apart the two ends may be along the axis
FULL_TURN = 0.7         # the share of the cylinder that must be there: a slot end (half) and a fillet (a quarter) are not holes
SIZE_RATIO = 2.0        # automatic reach: an access hole over a small screw is not a misaligned pair


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _sub(a, b):
    return [x - y for x, y in zip(a, b)]


def _along(point, axis, t):
    return [p + t * a for p, a in zip(point, axis)]


def _cylinders(shape):
    """The inside cylinder faces of a shape: {'at', 'axis', 'radius', 'from', 'to', 'area'}, the span measured along the axis from `at`."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from OCP.GeomAbs import GeomAbs_Cylinder
    from OCP.TopAbs import TopAbs_REVERSED
    from mtstudio.kernel.geometry_surface_quality import faces
    rows = []
    for face in faces(shape):
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() != GeomAbs_Cylinder:
            continue
        cylinder = surface.Cylinder()
        # the surface normal points away from the axis (toward it when the cylinder is mirrored); a reversed face turns it: material outside, a hole
        if (face.Orientation() == TopAbs_REVERSED) != cylinder.Position().Direct():
            continue
        place, way = cylinder.Axis().Location(), cylinder.Axis().Direction()
        props = GProp_GProps()
        BRepGProp.SurfaceProperties_s(face, props)
        first, last = surface.FirstVParameter(), surface.LastVParameter()
        rows.append({'at': [place.X(), place.Y(), place.Z()], 'axis': [way.X(), way.Y(), way.Z()], 'radius': cylinder.Radius(),
                     'from': min(first, last), 'to': max(first, last), 'area': props.Mass()})
    return rows


def holes_of(shape):
    """The round holes of one body: {'at': a point on the axis, 'axis', 'radius' (the smallest of its pieces), 'widest', 'from', 'to'}."""
    groups = []
    for piece in _cylinders(shape):
        for group in groups:
            if abs(_dot(group['axis'], piece['axis'])) < 1 - 1e-9:
                continue
            away = _sub(piece['at'], group['at'])
            shift = _dot(away, group['axis'])
            if math.dist(away, [shift * c for c in group['axis']]) > 1e-6:
                continue
            same = _dot(group['axis'], piece['axis']) > 0
            ends = sorted((shift + piece['from'], shift + piece['to']) if same else (shift - piece['to'], shift - piece['from']))
            group['pieces'].append({'radius': piece['radius'], 'from': ends[0], 'to': ends[1], 'area': piece['area']})
            break
        else:
            groups.append({'at': piece['at'], 'axis': piece['axis'], 'pieces': [{key: piece[key] for key in ('radius', 'from', 'to', 'area')}]})
    holes = []
    for group in groups:
        steps = {}
        for piece in group['pieces']:      # one diameter: its faces together (a hole split down its length is two half cylinders)
            step = next((row for row in steps.values() if abs(row['radius'] - piece['radius']) <= 1e-7), None)
            if step is None:
                steps[len(steps)] = {**piece, 'spans': [(piece['from'], piece['to'])]}
            else:
                step['area'] += piece['area']
                step['spans'].append((piece['from'], piece['to']))
        for step in steps.values():
            length, reached = 0.0, -math.inf
            for start, end in sorted(step['spans']):
                length += max(0.0, end - max(start, reached))
                reached = max(reached, end)
            if length > 1e-7 and step['area'] >= FULL_TURN * 2 * math.pi * step['radius'] * length:
                step['ok'] = True
                step['from'], step['to'] = min(s for s, _ in step['spans']), max(e for _, e in step['spans'])
        for run in _runs([step for step in steps.values() if step.get('ok')]):
            holes.append({'at': group['at'], 'axis': group['axis'], 'radius': min(s['radius'] for s in run), 'widest': max(s['radius'] for s in run),
                          'from': min(s['from'] for s in run), 'to': max(s['to'] for s in run)})
    return holes


def _runs(steps):
    """Steps on one axis that follow each other (a counterbore and its hole); two walls with air between them are two holes."""
    runs = []
    for step in sorted(steps, key=lambda row: row['from']):
        if runs and step['from'] <= max(row['to'] for row in runs[-1]) + 2 * max(step['radius'], runs[-1][-1]['radius']):
            runs[-1].append(step)
        else:
            runs.append([step])
    return runs


def _compare(a, b, gap):
    """How two holes meet, or None when one does not carry the other on: {'offset', 'angle', 'at' (between the two axes, where the parts meet), 'lines'}."""
    cos = _dot(a['axis'], b['axis'])
    angle = math.degrees(math.acos(min(1.0, abs(cos))))
    if angle > PARALLEL:
        return None
    ends_b = sorted(_dot(_sub(_along(b['at'], b['axis'], t), a['at']), a['axis']) for t in (b['from'], b['to']))
    between = max(a['from'], ends_b[0]) - min(a['to'], ends_b[1])      # the air between them along the axis; negative: they overlap
    shorter = min(a['to'] - a['from'], ends_b[1] - ends_b[0])
    if between > gap or -between > 0.2 * shorter + 1e-6:
        return None
    t = (max(a['from'], ends_b[0]) + min(a['to'], ends_b[1])) / 2
    here = _along(a['at'], a['axis'], t)
    there = _along(b['at'], b['axis'], _dot(_sub(here, b['at']), b['axis']))
    return {'offset': math.dist(here, there), 'angle': angle, 'at': [(p + q) / 2 for p, q in zip(here, there)], 'here': here, 'there': there}


def _line(hole):
    over = 0.25 * (hole['to'] - hole['from']) + hole['radius']
    return [_along(hole['at'], hole['axis'], hole['from'] - over), _along(hole['at'], hole['axis'], hole['to'] + over)]


def largest_pin(a, b, offset):
    """The diameter of the biggest straight pin that passes both holes where they meet (the widest circle in the two circles' overlap)."""
    return max(0.0, min(2 * a['radius'], 2 * b['radius'], a['radius'] + b['radius'] - offset))


def hole_alignment(named, *, reach=0.0, gap=GAP, tolerance=ALIGNED):
    """Holes of neighbouring bodies that are out of line.

    named: [(name, shape)]. `reach`: the furthest apart two axes may be and still be taken for one joint; 0 is automatic, the middle of one hole
    inside the other one and neither more than twice the other's size. Returns {'holes', 'bodies_with_holes', 'aligned', 'misaligned': [row]}."""
    from mtstudio.kernel.geometry_analysis import _box_of, _boxes_overlap
    read = [(name, holes_of(shape), _box_of(shape)) for name, shape in named]
    aligned, found = 0, []
    for i, (name_a, holes_a, box_a) in enumerate(read):
        for name_b, holes_b, box_b in read[i + 1:]:
            if not holes_a or not holes_b or not _boxes_overlap(box_a, box_b, gap):
                continue
            pairs = []
            for m, a in enumerate(holes_a):
                for n, b in enumerate(holes_b):
                    limit = reach or max(a['radius'], b['radius'])
                    if not reach and max(a['radius'], b['radius']) > SIZE_RATIO * min(a['radius'], b['radius']):
                        continue
                    met = _compare(a, b, gap)
                    if met and met['offset'] <= limit:
                        pairs.append((met['offset'], m, n, met))
            used_a, used_b = set(), set()
            for offset, m, n, met in sorted(pairs, key=lambda row: row[:3]):      # nearest first: each hole has one partner in the other part
                if m in used_a or n in used_b:
                    continue
                used_a.add(m)
                used_b.add(n)
                if offset <= tolerance and met['angle'] <= ALIGNED_ANGLE:
                    aligned += 1
                    continue
                a, b = holes_a[m], holes_b[n]
                found.append({'a': name_a, 'b': name_b, 'offset_m': offset, 'angle_deg': met['angle'], 'diameter_a_m': 2 * a['radius'], 'diameter_b_m': 2 * b['radius'],
                              'largest_pin_m': largest_pin(a, b, offset), 'at_m': met['at'], 'shift_m': _sub(met['there'], met['here']), 'lines_m': [_line(a), _line(b)]})
    found.sort(key=lambda row: (-row['offset_m'], -row['angle_deg']))
    return {'holes': sum(len(holes) for _, holes, _ in read), 'bodies_with_holes': sum(1 for _, holes, _ in read if holes), 'aligned': aligned, 'misaligned': found}
