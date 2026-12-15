"""A branch on a pipe: the pipe it stands on (its header) is cut for it (audit TR-102, 2026-12-13).

A tee or reducing tee is a piece of the line of its own, so the header ends at each side of it: one pipe becomes two, each with its own cut length, bends and
run record. An olet is welded on the outside: the header stays whole and gets the hole. Both work on a pipe bent in one piece (Pipe run) and on the straights
of a fitted pipeline (Pipe fittings), and on a header that was cut for another branch before.
"""
from __future__ import annotations

import math

from mtstudio.kernel.geometry_pipes import _add, _mul, _record, _sub, _unit

ON = 1e-5      # metres: a point on a centre line


def _along(start, end, point):
    """(how far along start-end the point lies, how far off the line), in metres."""
    d = _unit(_sub(end, start))
    v = _sub(point, start)
    t = sum(a * b for a, b in zip(v, d))
    return t, math.sqrt(max(0.0, sum(c * c for c in v) - t * t))


def _straight_under(pieces, points, at):
    """The straight the point lies on: ('line', a, b), None when the pipe does not pass there, or an error for a place on a bend."""
    for piece in pieces:
        if piece[0] == 'line' and math.dist(piece[1], piece[2]) > 1e-9:
            t, off = _along(piece[1], piece[2], at)
            if off < ON and -ON <= t <= math.dist(piece[1], piece[2]) + ON:
                return piece
    for a, b in zip(points, points[1:]):
        t, off = _along(a, b, at)
        if off < ON and -ON <= t <= math.dist(a, b) + ON:
            raise ValueError('The branch stands on a bend of the pipe: move it along the route to a straight')
    return None


def _ends(piece, at, half):
    """Where the pipe ends on each side of a fitting `half` metres long each way; None where nothing of the straight is left."""
    _, a, b = piece
    run, (t, _) = math.dist(a, b), _along(a, b, at)
    if t < half - ON or run - t < half - ON:
        raise ValueError(f'The branch is too close to the end of a straight: it takes {half * 1000:.1f} mm of the pipe on each side, and there is {min(t, run - t) * 1000:.1f} mm')
    d = _unit(_sub(b, a))
    return _add(at, _mul(-half, d)), _add(at, _mul(half, d))


def _cut_run(solid, run, at, half):
    """A pipe bent in one piece, as the one or two pipes left of it."""
    from mtstudio.kernel.geometry_kernel import _carry, native_solid, spec_of
    from mtstudio.kernel.geometry_tube import bent_tube, layout
    points, radii = [list(p) for p in run['points']], list(run['radii'] or [])
    pieces, _, _ = layout(points, radii or run['minBendRadius'] or run['outsideDiameter'])
    piece = _straight_under(pieces, points, at)
    if piece is None:
        return None
    before, after = _ends(piece, at, half)
    leg = next(k for k, (a, b) in enumerate(zip(points, points[1:])) if _along(a, b, at)[1] < ON and -ON <= _along(a, b, at)[0] <= math.dist(a, b) + ON)
    out = []
    for part, corners in ((points[:leg + 1] + [before], radii[:leg]), ([after] + points[leg + 1:], radii[leg:])):
        if math.dist(part[-1], part[-2]) < ON and len(part) == 2:
            continue      # the fitting sits on the very end of the pipe
        if len(part) > 2 and math.dist(part[-1], part[-2]) < ON:
            part, corners = part[:-1], corners[:-1]
        elif len(part) > 2 and math.dist(part[0], part[1]) < ON:
            part, corners = part[1:], corners[1:]
        od, wall = run['outsideDiameter'], run['wall']
        made = {'points': [{'coordinates': p} for p in part], 'diameter': od, 'wall': wall, 'radius': min(corners or [max(run['minBendRadius'], od)]), 'radii': corners or None}
        tube = bent_tube(made)
        if spec_of(solid)['op'] != 'bent_tube':      # moved, drilled or changed since it was made: what is left of that very pipe, not a new one
            rod = bent_tube({**made, 'diameter': od * 1.2, 'wall': 0.0, 'radius': max(made['radius'], od * 0.6)})
            shape = native_solid({'op': 'boolean', 'kind': 'intersection', 'a': spec_of(solid), 'b': spec_of(rod)})
            shape['properties'] = tube['properties']
            tube = shape
        result = _carry(dict(tube), solid)
        stay = {key: value for key, value in (solid.get('properties') or {}).items() if key not in ('Tube bends', 'Tube end', 'Bends')}
        result['properties'] = {**stay, **tube['properties']}
        new_pieces, bends, _ = layout(part, corners or max(run['minBendRadius'], od))
        fresh = _record(run['kind'], part, list(corners), od, wall, run['line'], run['minBendRadius'], new_pieces, bends)
        result['run'] = {**run, **fresh}
        out.append(result)
    return out


def _cut_straight(solid, record, at, half):
    """A straight of a fitted pipeline, as the one or two straights left of it."""
    from mtstudio.kernel.geometry_kernel import _carry, native_solid, spec_of
    piece = _straight_under([('line', record['start'], record['end'])], [record['start'], record['end']], at)
    if piece is None:
        return None
    out = []
    before, after = _ends(piece, at, half)
    for first, last in ((record['start'], before), (after, record['end'])):
        length = math.dist(first, last)
        if length < ON:
            continue
        d = _unit(_sub(last, first))
        spec = {'op': 'pipe_piece', 'piece': ['line', first, last], 'direction': d, 'od': record['outsideDiameter'], 'wall': record['wall']}
        if spec_of(solid)['op'] != 'pipe_piece':
            spec = {'op': 'boolean', 'kind': 'intersection', 'a': spec_of(solid), 'b': {**spec, 'od': record['outsideDiameter'] * 1.2, 'wall': 0.0}}
        result = _carry(native_solid(spec), solid)
        result['properties'] = {**(solid.get('properties') or {}), 'Cut length': f'{length * 1000:.1f} mm'}
        result['pipe_part'] = {**record, 'start': first, 'end': last}
        if out:
            result.pop('run', None)      # the whole route's record stays on one piece
        out.append(result)
    return out


def _drilled(solid, at, branch, radius, reach):
    from mtstudio.kernel.geometry_kernel import _carry, native_solid, spec_of
    tool = {'op': 'cylinder', 'start': list(at), 'end': _add(at, _mul(reach, branch)), 'radius': radius}
    return _carry(native_solid({'op': 'boolean', 'kind': 'difference', 'a': spec_of(solid), 'b': tool}), solid)


def cut_header(header, at, half, olet=None):
    """The pipes of `header` with the one that passes through `at` cut for a branch: ended `half` on each side of it, or drilled for an olet ({'branch':
    direction, 'radius': the hole's, 'reach': how far the drill goes from the centre line}). Returns (the pipes, the line tag of the one that was cut)."""
    out, line = [], None
    for solid in header:
        run, part = solid.get('run'), solid.get('pipe_part')
        cut = None
        if line is None:
            if isinstance(part, dict) and part['kind'] == 'straight':
                cut = _cut_straight(solid, part, at, half)
            elif isinstance(run, dict) and run.get('kind') in ('pipe', 'tube', 'hose') and not run.get('partial'):
                cut = _cut_run(solid, run, at, half)
        if cut is None:
            out.append(solid)
            continue
        line = str((part or run).get('line') or '')
        out += cut if olet is None else [_drilled(solid, at, **olet)]
    if line is None:
        raise ValueError('The branch is not on any of the pipes in header: choose the pipe that runs along this route, or leave header empty')
    return out, line
