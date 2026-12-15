"""The run of a harness bundle between its nodes (gap audit 2026-12-13, TR-123 and TR-124): straight from node to node, or smooth, as the routing programs do.

Smooth: at every node the bundle has one line it runs along. A clip or a connector gives that line (its port's direction); at any other node it is the line that
takes the wires straight on as well as it can. Each segment then leaves both its nodes along those lines on two bends that meet in the middle, each as wide as
the place allows, so its length and its tightest radius are exact numbers and not samples.

The turn a wire still makes at a node (a straight run, or a branch whose wires go both ways) is checked for every pair of segments that share a wire, at a branch
as well as on the way."""
from __future__ import annotations

import math

SHAPES = ('auto', 'smooth', 'straight')
STRAIGHT = math.radians(0.5)      # a bend smaller than this is drawn straight


def _add(a, b, k=1.0):
    return [x + k * y for x, y in zip(a, b)]


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _unit(v):
    n = math.sqrt(_dot(v, v))
    return [c / n for c in v] if n > 1e-9 else None


def _between(a, b):
    """The angle between two unit vectors."""
    cross = [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
    return math.atan2(math.sqrt(_dot(cross, cross)), _dot(a, b))


def shape_of_run(text, placed):
    """'smooth' or 'straight': auto is smooth as soon as a connector or a clip gives a node."""
    shape = str(text or 'auto').strip().lower()
    if shape not in SHAPES:
        raise ValueError(f"path must be one of: {', '.join(SHAPES)}")
    return shape if shape != 'auto' else 'smooth' if placed else 'straight'


def two_bends(p0, t0, p1, t1):
    """The polyline and its bend radii of a curve from p0 along t0 to p1 along t1 (both the way the curve runs): two bends of equal reach that meet in the
    middle. No radii: the run is straight."""
    v = _add(p1, p0, -1.0)
    t = _add(t0, t1)
    spread, along, size = 2.0 * (1.0 - _dot(t0, t1)), _dot(v, t), _dot(v, v)
    if spread < 1e-9:
        reach = size / (2.0 * along) if along > 1e-12 else None
    else:
        reach = (-along + math.sqrt(along * along + spread * size)) / spread
    if not reach or reach <= 1e-9:
        raise ValueError('no smooth run')
    a, b = _add(p0, t0, reach), _add(p1, t1, -reach)
    middle = _unit(_add(b, a, -1.0))
    if middle is None:
        raise ValueError('no smooth run')
    points, radii = [p0], []
    for corner, before, after in ((a, t0, middle), (b, middle, t1)):
        turn = _between(before, after)
        if turn > math.pi - 0.02:
            raise ValueError('no smooth run')
        if turn > STRAIGHT:
            points.append(corner)
            radii.append(reach / math.tan(turn / 2))
    points.append(p1)
    if len(radii) == 1:      # the other corner is left out: the bend that is left is measured on the legs it now has
        before, after = _unit(_add(points[1], points[0], -1.0)), _unit(_add(points[2], points[1], -1.0))
        reach = min(math.dist(points[0], points[1]), math.dist(points[1], points[2]))
        turn = _between(before, after)
        radii = [reach / math.tan(turn / 2)] if turn > STRAIGHT else []
        points = points if radii else [p0, p1]
    return points, radii


def _leaving(nodes, segments, adjacency, wires, placed):
    """{(segment, node): the way the segment leaves the node}: along the node's line, or None where nothing says (a free end)."""
    given = {row['name']: row for row in placed if row['direction']}
    shared = {}
    for w in wires:
        for i in w['path']:
            for k in w['path']:
                if i != k:
                    shared[(i, k)] = shared.get((i, k), 0) + 1
    chord = lambda i, n: _unit(_add(nodes[segments[i]['b'] if segments[i]['a'] == n else segments[i]['a']], nodes[n], -1.0))
    out = {}
    for n, items in adjacency.items():
        around = [i for _, i in items]
        chords = {i: chord(i, n) for i in around}
        if n in given and given[n]['connector']:      # a connector: the bundle leaves it one way
            out.update({(i, n): given[n]['direction'] for i in around})
            continue
        if n not in given and len(around) < 2:
            out.update({(i, n): None for i in around})
            continue
        joined = lambda i, k: shared.get((i, k), 0)
        root = max(around, key=lambda i: (sum(joined(i, k) for k in around if k != i), -around.index(i)))
        rest = [k for k in around if k != root]
        side = {}      # -1: goes with the root, 1: goes on from it, 0: its wires go both ways
        for k in rest:
            from_root, from_rest = joined(root, k), sum(joined(k, other) for other in rest if other != k)
            side[k] = 1 if from_root and not from_rest else -1 if from_rest and not from_root else 1 if len(around) == 2 else 0
        if n in given:
            line = given[n]['direction']
            if _dot(line, chords[root]) > 0:
                line = [-c for c in line]
            if not _dot(line, chords[root]) and rest and _dot(line, chords[rest[0]]) < 0:
                line = [-c for c in line]
        else:
            line = [-c for c in chords[root]]
            ahead = [k for k in rest if side[k] == 1]
            for k in ahead:
                line = _add(line, chords[k], (joined(root, k) or 1) / (sum(joined(root, other) or 1 for other in ahead)))
            line = _unit(line)
        for i in around:
            way = -1 if i == root else side[i]
            out[(i, n)] = None if line is None or not way and n not in given else [c * (way or (1 if _dot(line, chords[i]) >= 0 else -1)) for c in line]
    return out


def lay(shape, nodes, segments, adjacency, wires, placed, least=0.0):
    """Give every segment its run and length (smooth), and its `turns`: [(status, words)] for the nodes where wires turn. Returns the warnings."""
    leave = {}
    if shape == 'smooth':
        ways = _leaving(nodes, segments, adjacency, wires, placed)
        for s in segments:
            p0, p1 = nodes[s['a']], nodes[s['b']]
            chord = _unit(_add(p1, p0, -1.0))
            out0, out1 = ways[(s['index'], s['a'])], ways[(s['index'], s['b'])]
            free0, free1 = out0 is None, out1 is None
            t0, t1 = out0, None if free1 else [-c for c in out1]      # both the way the segment runs
            if free0 and free1:
                t0 = t1 = chord
            elif free0:
                t0 = _add([-c for c in t1], chord, 2.0 * _dot(t1, chord))      # a free end takes one even bend
            elif free1:
                t1 = _add([-c for c in t0], chord, 2.0 * _dot(t0, chord))
            if free0 and not free1 and len(adjacency[s['a']]) > 1 or free1 and not free0 and len(adjacency[s['b']]) > 1:
                t0, t1 = (chord, t1) if free0 else (t0, chord)      # a branch whose wires go both ways leaves square to nothing: along its own line
            try:
                points, radii = two_bends(p0, t0, p1, t1)
            except ValueError:
                raise ValueError(f"Segment {s['name']} cannot run smoothly: it would have to turn right back on itself. Turn the clip or connector round, or set path to straight")
            if radii and min(radii) <= s['diameter'] / 2 * 1.001:
                raise ValueError(f"Segment {s['name']} would bend to a {min(radii) * 1000:.1f} mm radius, tighter than its own bundle ({s['diameter'] * 1000:.1f} mm thick). "
                                 'Move its nodes apart, turn the clip or connector, or set path to straight')
            if radii:
                from mtstudio.kernel.geometry_tube import layout
                pieces, bends, _ = layout(points, radii)
                s['length'] = sum(math.dist(p[1], p[2]) for p in pieces if p[0] == 'line') + sum(b['radius'] * b['angle'] for b in bends)
                s['run'] = {'points': points, 'radii': radii, 'start': _unit(_add(points[1], points[0], -1.0)), 'end': _unit(_add(points[-2], points[-1], -1.0))}
            leave[(s['index'], s['a'])], leave[(s['index'], s['b'])] = (s['run']['start'], s['run']['end']) if radii else (chord, [-c for c in chord])
    else:
        for s in segments:
            chord = _unit(_add(nodes[s['b']], nodes[s['a']], -1.0))
            leave[(s['index'], s['a'])], leave[(s['index'], s['b'])] = chord, [-c for c in chord]
    return _turns(segments, adjacency, wires, leave, least)


def _turns(segments, adjacency, wires, leave, least=0.0):
    """The turn the wires make from one segment to the next at each node, against the room they have for their bend."""
    warnings = []
    for n, items in adjacency.items():
        around = [i for _, i in items]
        worst = None
        for at, i in enumerate(around):
            for k in around[at + 1:]:
                both = [w for w in wires if i in w['path'] and k in w['path']]
                if not both:
                    continue
                turn = math.pi - _between(leave[(i, n)], leave[(k, n)])
                if turn <= STRAIGHT:
                    continue
                radius = max([w['ratio'] * w['od'] for w in both] + [least])
                reach = radius * math.tan(min(turn, math.pi - 0.02) / 2)
                short = reach > min(segments[i]['length'], segments[k]['length']) / 2 + 1e-9
                row = (short, turn, radius, reach)
                if worst is None or row[:2] > worst[:2]:
                    worst = row
        if worst is None:
            continue
        short, turn, radius, reach = worst
        owner = segments[min(around)]
        words = f'node {n}: the bundle turns {math.degrees(turn):.0f} degrees'
        if short:
            warnings.append(f'{words} but a segment is shorter than the bend needs ({reach * 1000:.0f} mm tangent for a {radius * 1000:.0f} mm radius)')
            owner.setdefault('turns', []).append(('warn', warnings[-1]))
        elif radius:
            owner.setdefault('turns', []).append(('ok', f'{words}: room for its {radius * 1000:.0f} mm radius'))
        else:
            owner.setdefault('turns', []).append(('warn', f'{words}: no least bend radius is known for its wires'))
    return warnings
