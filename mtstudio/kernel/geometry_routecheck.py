"""The route check: do the pipes and cables of a model connect, and are their bends sound?

It reads the `run` records that Pipe run and Cable run leave on their solids and the `ports` that parts publish, and **reports** (ok, warn, fail, with the place and
the number) rather than refusing: a `check` line in MT aborts the whole evaluation, so this is a separate tool, an export and a design-harness evaluator.

Per run:
- ends: each end is looked up against the nearest port of any part. On a port (within 0.1 mm, along its direction within 1 degree): ok. Near a port but not on it
  (within 25 mm or two diameters): fail, "not connected", with the gap in millimetres. Near nothing: warn, a free end.
- bends: every bend at or above the run's minimum bend radius (the standard's, or the cable type's static or dynamic radius).
- straights: the straight between two bends at least the shortest the run asks for (minStraightRatio x diameter), and the first and last at least the clamp length.
- dies: a tube with more than one bend radius needs more than one die: warn.
- elbows: a fitted elbow that is not 45 or 90 degrees is cut from a 90 degree one, or a special: warn (audit TR-107).
- slope: a route that was given a fall (Slope) falls at least that much on every leg but the upright ones (audit TR-105).
- supports: where a line has supports, the longest way between two against the distance ASME B31.1 suggests for a steel pipe full of water (audit TR-117).
- clearance: the run keeps a clearance (2 mm) from every part but the ones it is joined to; a run that passes through a part fails. Every piece of a fitted line is
  checked, also against other pipes; a piece of the same line that is not joined to it counts like any other part (audit TR-116)."""
from __future__ import annotations

import csv
import io
import math

TOLERANCE = 0.0001            # metres: an end on a port
ANGLE = 1.0                   # degrees: along the port's direction
SEARCH = 0.025                # metres: how far a "near miss" is looked for
CLEARANCE = 0.002             # metres


def _angle(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(x * x for x in b))
    return math.degrees(math.acos(max(-1.0, min(1.0, dot / (na * nb))))) if na and nb else 0.0


def _label(mesh, index):
    run = mesh.get('run') or {}
    return str(run.get('line') or (mesh.get('properties') or {}).get('Wire') or mesh.get('label') or mesh.get('output_port') or f'run {index + 1}')


def _ports(meshes):
    found = []
    for index, mesh in enumerate(meshes):
        for port in mesh.get('ports') or []:
            found.append({**port, 'owner': index, 'ownerLabel': str(mesh.get('label') or mesh.get('output_port') or f'part {index + 1}')})
    return found


def runs_of(meshes):
    return [(index, mesh) for index, mesh in enumerate(meshes) if isinstance(mesh.get('run'), dict)]


def check_rows(meshes, shapes=None, clearance=CLEARANCE):
    """[[run, check, status, detail], ...] for every run of the model, in order."""
    from mtstudio.kernel.geometry_pipe_check import closing, line_group, stray_supports
    from mtstudio.kernel.geometry_tube import layout
    ports = _ports(meshes)
    rows = []
    for index, mesh in runs_of(meshes):
        run, name = mesh['run'], _label(mesh, index)
        od = run['outsideDiameter']
        own_ends = []
        group = line_group(index, mesh, meshes) if run.get('partial') else {index}      # the flanges and valves of the line itself are no near miss
        # ends
        for end, direction_key, word in (('start', 'startDirection', 'start'), ('end', 'endDirection', 'end')):
            position = run[end]
            if end in run.get('interiorEnds', []):   # a harness segment end inside the harness: a node, not a free end
                own_ends += [p['owner'] for p in ports if p['owner'] != index and math.dist(position, p['position']) <= TOLERANCE]      # the clip it runs through
                continue
            near = sorted(((math.dist(position, p['position']), p) for p in ports if p['owner'] != index), key=lambda item: item[0])
            reach = max(SEARCH, 2 * od)
            if near and near[0][0] <= TOLERANCE:
                gap, port = near[0]
                turn = _angle(run[direction_key], port['direction'])
                own_ends.append(port['owner'])
                if turn > ANGLE:
                    rows.append([name, 'ends', 'fail', f"the {word} is on {port['ownerLabel']}'s port {port['name']} but leaves {turn:.1f} degrees off its direction"])
                elif port['size'] and abs(port['size'] - od) > max(0.0005, 0.1 * od):
                    rows.append([name, 'ends', 'warn', f"connected to {port['ownerLabel']}'s port {port['name']} but the port takes {port['size'] * 1000:g} mm and the run is {od * 1000:g} mm"])
                else:
                    rows.append([name, 'ends', 'ok', f"the {word} is on {port['ownerLabel']}'s port {port['name']}"])
            elif shut := closing(position, group, meshes):
                rows.append([name, 'ends', *{'blind': ('ok', f'the {word} is closed by a blind flange'), 'cap': ('ok', f'the {word} is closed by a cap')}.get(shut, ('warn', f'the {word} has a flange and a gasket, and no port of a part to bolt to'))])
            elif near := [item for item in near if item[0] <= reach and item[1]['owner'] not in group]:
                gap, port = near[0]
                own_ends.append(port['owner'])
                rows.append([name, 'ends', 'fail', f"not connected: the {word} is {gap * 1000:.1f} mm from {port['ownerLabel']}'s port {port['name']}"])
            else:
                rows.append([name, 'ends', 'warn', f'the {word} is a free end: no port within {reach * 1000:g} mm'])
        for status, words in run.get('turns') or []:      # a harness: the turn its wires make at a node (TR-124)
            rows.append([name, 'bends', status, words])
        for warning in run.get('warnings', []):
            if not any(warning == words for _, _, _, words in rows):
                rows.append([name, 'bends', 'warn', warning])
        if run.get('noRule') and run['radii']:
            rows.append([name, 'bends', 'warn', f"no least bend radius is known for {', '.join(run['noRule'])}: type one in Min bend radius"])
        # bends and straights
        if run.get('spline'):   # a cable on a spline: its tightest bend was measured along the whole curve
            rule, tightest = run.get('minBendRadius') or 0.0, run['minCurveRadius']
            if rule and tightest < rule - 1e-9:
                rows.append([name, 'bends', 'fail', f'the cable curve bends to {tightest * 1000:.1f} mm radius, below the minimum {rule * 1000:.1f} mm'])
            else:
                rows.append([name, 'bends', 'ok', f'smooth curve, tightest radius {tightest * 1000:.1f} mm (minimum {rule * 1000:.1f} mm)'])
            if shapes:
                rows += _clearance(name, index, mesh, meshes, shapes, set(own_ends), clearance)
            continue
        try:
            pieces, bends, _ = layout(run['points'], run['radii'] or run['minBendRadius'] or od)
        except ValueError as error:
            rows.append([name, 'bends', 'fail', str(error)])
            pieces, bends = [], []
        rule = run.get('minBendRadius') or 0.0
        if bends:
            low = min(bends, key=lambda b: b['radius'])
            if rule and low['radius'] < rule - 1e-9:
                rows.append([name, 'bends', 'fail', f"bend radius {low['radius'] * 1000:.1f} mm is below the minimum {rule * 1000:.1f} mm"])
            else:
                rows.append([name, 'bends', 'ok', f"{len(bends)} bends, smallest radius {low['radius'] * 1000:.1f} mm (minimum {rule * 1000:.1f} mm)"])
            lines = [(k, math.dist(p[1], p[2])) for k, p in enumerate(pieces) if p[0] == 'line']
            inner = [length for k, length in lines if 0 < k < len(pieces) - 1]
            floor = run.get('minStraightRatio', 0.0) * od
            if floor and inner and min(inner) < floor - 1e-9:
                rows.append([name, 'straights', 'warn', f'a straight of {min(inner) * 1000:.1f} mm between bends is under the {floor * 1000:.1f} mm the run asks for'])
            clamp = run.get('clamp', 0.0)
            ends = [length for k, length in lines if k in (0, len(pieces) - 1)]
            if clamp and ends and min(ends) < clamp - 1e-9:
                rows.append([name, 'straights', 'warn', f'an end straight of {min(ends) * 1000:.1f} mm is under the {clamp * 1000:.1f} mm clamp length'])
            if run['kind'] in ('pipe', 'tube') and len({round(b['radius'] * 10000) for b in bends}) > 1:
                rows.append([name, 'dies', 'warn', f"{len({round(b['radius'] * 10000) for b in bends})} different bend radii: the bender needs more than one die"])
        else:
            if not run.get('turns'):
                rows.append([name, 'bends', 'ok', 'a straight run'])
        if run['kind'] in ('pipe', 'tube'):
            from mtstudio.kernel.geometry_pipe_check import line_rows
            rows += line_rows(name, index, mesh, meshes)
        poses = run.get('poses')
        if poses:
            lengths = [p['length'] for p in poses]
            rows.append([name, 'travel', 'ok', f"{poses[0]['label']} {lengths[0] * 1000:.1f} mm, {poses[1]['label']} {lengths[1] * 1000:.1f} mm: cut to {(max(lengths) + run.get('movement', 0.0)) * 1000:.1f} mm, never short at either pose"])
        # clearance
        if shapes:
            rows += _clearance(name, index, mesh, meshes, shapes, set(own_ends), clearance)
    if rows:
        rows += stray_supports(meshes)
    if not rows:
        raise ValueError('The model has no pipe or cable runs: add Pipes > Pipe run or Cables > Cable run')
    return rows


def _on_leg(a, b, point):
    """Whether a point lies on the straight from a to b."""
    return abs(math.dist(a, point) + math.dist(point, b) - math.dist(a, b)) < 1e-6


def _clearance(name, index, mesh, meshes, shapes, own, clearance):
    from mtstudio.kernel.true_distance import distance as true_distance
    from mtstudio.kernel.geometry_pipe_check import apart, pieces_of
    mine = pieces_of(index, mesh, meshes)
    rows = []
    if not any(piece in shapes for piece in mine):
        return []
    for piece in mine:
        if piece not in shapes:
            continue
        box = meshes[piece].get('bounds') or [0] * 6
        for other, other_mesh in enumerate(meshes):
            if other in mine or other in own or other not in shapes or apart(index, meshes[piece], other, other_mesh):
                continue
            if 'Harness wire end' in (other_mesh.get('properties') or {}):      # the harness's own wires, fanned out to a connector
                continue
            o = other_mesh.get('bounds') or [0] * 6
            if not all(box[i] - clearance <= o[i + 3] and o[i] - clearance <= box[i + 3] for i in range(3)):
                continue
            measure = true_distance(shapes[piece], shapes[other])
            if not measure.IsDone():
                continue
            gap = measure.Value()
            other_name = str(other_mesh.get('label') or other_mesh.get('output_port') or f'part {other + 1}')
            words = f"{other_name} ({part['description']})" if (part := other_mesh.get('pipe_part')) and part.get('description') else other_name
            if gap <= 1e-6:
                rows.append([name, 'clearance', 'fail', f'touches or passes through {words}'])
            elif gap < clearance and not apart(index, meshes[piece], other, other_mesh, near=True):
                rows.append([name, 'clearance', 'warn', f'{gap * 1000:.1f} mm from {words}, under the {clearance * 1000:g} mm clearance'])
    rows = [row for k, row in enumerate(rows) if row not in rows[:k]]
    return rows or [[name, 'clearance', 'ok', f'clear of the other parts by at least {clearance * 1000:g} mm']]


def route_check(meshes, with_clearance=True):
    """CSV: run, check, status, detail. With clearance, shapes are built to measure the gaps between a run and the parts around it."""
    shapes = None
    if with_clearance:
        from mtstudio.kernel.geometry_export import _shapes
        pairs, _ = _shapes(meshes)
        by_id = {id(mesh): shape for mesh, shape in pairs}
        shapes = {index: by_id[id(mesh)] for index, mesh in enumerate(meshes) if id(mesh) in by_id}
    out = io.StringIO()
    writer = csv.writer(out, lineterminator=chr(10))
    writer.writerow(['run', 'check', 'status', 'detail'])
    writer.writerows(check_rows(meshes, shapes))
    return out.getvalue().encode('utf-8')
