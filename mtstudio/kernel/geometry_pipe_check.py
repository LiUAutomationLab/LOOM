"""What the route check says of a whole pipe line: its elbows, its fall, its supports, and which parts its clearance leaves out (audit TR-105, 107, 116, 117)."""
from __future__ import annotations

import math

from mtstudio.kernel.geometry_pipes import _sub, _unit

JOINED = 1e-4      # metres
PIPING = ('pipe', 'tube', 'hose')
ON_PIPE = ('olet', 'support', 'coupling')      # made to sit on the pipe


def _line_off(point, a, b):
    """How far a point is from the straight line through a and b."""
    d, v = _unit(_sub(b, a)), _sub(point, a)
    t = sum(x * y for x, y in zip(v, d))
    return math.dist(v, [t * c for c in d])


def _on_route(points, place):
    from mtstudio.kernel.geometry_routecheck import _on_leg
    return any(_on_leg(a, b, place) for a, b in zip(points, points[1:]))


def pieces_of(index, mesh, meshes):
    """The meshes a run is made of: itself, or every straight and elbow on the route of a fitted line."""
    run = mesh['run']
    if not run.get('partial'):
        return {index}
    out = {index}
    for other, row in enumerate(meshes):
        part = row.get('pipe_part')
        if isinstance(part, dict) and part['kind'] in ('straight', 'bend') and not isinstance(row.get('run'), dict) and _on_route(run['points'], part['start']) and _on_route(run['points'], part['end']):
            out.add(other)
    return out


def _ends(mesh):
    run, part = mesh.get('run'), mesh.get('pipe_part')
    out = [port['position'] for port in mesh.get('ports') or []]
    if isinstance(part, dict):
        out += [part[key] for key in ('start', 'end', 'branch') if part.get(key)]
    elif isinstance(run, dict):
        out += [run['start'], run['end']]
    return out


def line_group(index, mesh, meshes):
    """The meshes joined end to end with a run: its pieces, and the flanges, gaskets, valves and caps that meet them."""
    group = pieces_of(index, mesh, meshes)
    ends = [place for k in group for place in _ends(meshes[k])]
    parts = {k: _ends(row) for k, row in enumerate(meshes) if k not in group and isinstance(row.get('pipe_part'), dict) and row['pipe_part']['kind'] != 'bolt'}
    while found := [k for k, places in parts.items() if any(math.dist(a, b) <= JOINED for a in places for b in ends)]:
        for k in found:
            group.add(k)
            ends += parts.pop(k)
    return group


def closing(position, group, meshes):
    """What of the line itself stands at the end of a run: 'blind' for a blind flange, 'cap', 'gasket' for a flange joint that waits for its other flange, or ''."""
    return next((part['kind'] for k in sorted(group) if isinstance(part := meshes[k].get('pipe_part'), dict) and part['kind'] in ('blind', 'cap', 'gasket') and part.get('end')
                 and math.dist(part['end'], position) <= JOINED), '')


def _straights(mesh):
    part, run = mesh.get('pipe_part'), mesh.get('run')
    if isinstance(part, dict):
        return [(part['start'], part['end'])] if part['kind'] == 'straight' else []
    return list(zip(run['points'], run['points'][1:])) if isinstance(run, dict) else []


def apart(index, piece, other, other_mesh, near=False):
    """Whether clearance between a piece of a run and another part says nothing: they are joined end to end, the part is made to sit on this pipe, or it is a
    cable or pipe that is checked under its own name. near: for a small gap only, the bolts and gasket round this pipe's own line."""
    from mtstudio.kernel.geometry_routecheck import _on_leg
    run, part = other_mesh.get('run'), other_mesh.get('pipe_part')
    mine_pipe = isinstance(piece.get('pipe_part'), dict) or (piece.get('run') or {}).get('kind') in PIPING
    other_pipe = isinstance(part, dict) and part['kind'] in ('straight', 'bend') or isinstance(run, dict) and run.get('kind') in PIPING
    if isinstance(run, dict) and not (mine_pipe and other_pipe):
        return True      # cables lie against each other and along pipes
    if mine_pipe and other_pipe and other < index:
        return True      # two pipes: said once, under the first
    here, there = _ends(piece), _ends(other_mesh)
    if any(math.dist(a, b) <= JOINED for a in here for b in there):
        return True
    if isinstance(part, dict) and part.get('position'):
        if part['kind'] in ON_PIPE and any(_on_leg(a, b, part['position']) for a, b in _straights(piece)):
            return True
        if near and part['kind'] in ('bolt', 'gasket') and any(_line_off(part['position'], a, b) < JOINED for a, b in _straights(piece)):
            return True
    return bool(near and isinstance(part, dict) and part['kind'] == 'gasket' and any(_line_off(part['start'], a, b) < JOINED for a, b in _straights(piece)))


def stray_supports(meshes):
    """A row for every support that does not stand on a straight of pipe: a flange or a valve was put there after it, or the pipe is not in the model."""
    straights, rows = [leg for mesh in meshes if not (mesh.get('run') or {}).get('partial') or mesh.get('pipe_part') for leg in _straights(mesh)], []
    from mtstudio.kernel.geometry_routecheck import _on_leg
    for mesh in meshes:
        part = mesh.get('pipe_part')
        if isinstance(part, dict) and part['kind'] == 'support' and not any(_on_leg(a, b, part['position']) for a, b in straights):
            rows.append([part.get('line') or 'supports', 'supports', 'fail', f"support {part['number']} at {part['station'] * 1000:.0f} mm along the route does not stand on pipe: move it off the flange or valve there"])
    return rows


def line_rows(name, index, mesh, meshes):
    """The rows for the elbows, the fall and the supports of one run."""
    from mtstudio.kernel.geometry_pipe_supports import suggested_span
    from mtstudio.kernel.geometry_pipefit import cut_elbow
    run, rows = mesh['run'], []
    if run.get('partial'):
        odd = [meshes[k]['pipe_part'] for k in sorted(pieces_of(index, mesh, meshes)) if isinstance(meshes[k].get('pipe_part'), dict) and meshes[k]['pipe_part']['kind'] == 'bend']
        for part in odd:
            words = cut_elbow(part['angle'])
            if words:
                place = ', '.join(f'{c * 1000:.0f}' for c in part['position'])
                rows.append([name, 'elbows', 'warn', f"elbow of {math.degrees(part['angle']):.1f} degrees at {place}{words}"])
    fall = run.get('fall') or 0.0
    if fall:
        grades = [((a[2] - b[2]) / flat, k) for k, (a, b) in enumerate(zip(run['points'], run['points'][1:])) if (flat := math.hypot(b[0] - a[0], b[1] - a[1])) > 1e-6]
        low = min(grades, default=None)
        if low and low[0] < fall - 1e-6:
            rows.append([name, 'slope', 'fail', f'leg {low[1] + 1} falls {low[0] * 1000:.1f} mm per metre, the line asks for {fall * 1000:g}'])
        elif low:
            rows.append([name, 'slope', 'ok', f'every leg falls at least {fall * 1000:g} mm per metre (least {low[0] * 1000:.1f})'])
    stations, walked = [], 0.0
    for a, b in zip(run['points'], run['points'][1:]):
        for other in meshes:
            part = other.get('pipe_part')
            if isinstance(part, dict) and part['kind'] == 'support' and _on_route([a, b], part['position']):
                stations.append(walked + math.dist(a, part['position']))
        walked += math.dist(a, b)
    stations = sorted(set(round(s, 6) for s in stations))
    span = suggested_span(run['outsideDiameter'], run.get('size') or '')
    if len(stations) > 1 and span and 'steel' in str(mesh.get('material') or '').lower():
        longest = max(b - a for a, b in zip(stations, stations[1:]))
        status, words = ('warn', 'more than') if longest > span + 1e-6 else ('ok', 'within')
        rows.append([name, 'supports', status, f'{len(stations)} supports, at most {longest * 1000:.0f} mm apart: {words} the {span * 1000:.0f} mm ASME B31.1 suggests for steel pipe full of water'])
    return rows
