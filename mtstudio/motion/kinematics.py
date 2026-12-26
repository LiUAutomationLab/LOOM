"""Kinematics of an assembly with joints: how its parts move over time, with no mass and no force.

The model is rebuilt at each frame, as in the motion study (assembly_study.py), so every joint, mate, stop and closed loop counts as it does in the model.
Three things are read from one run:

- graphs   position, speed and acceleration over time of a driven joint, of a point (an output of the model or one picked on a part) or of the turn of a part;
- path     where a followed point goes;
- swept    the space one part covers: its surface, its volume, and the parts it runs into.

The motion is either `smooth` (one joint out and back, the time law of Simulation's Sweep, sim._profile) or a timeline (assembly_study._timeline: straight
between keys, so a joint goes at a steady speed from key to key). A timeline is cut into legs at its keys, because the speed jumps there. In each leg a
curve of the fifth degree through the seven nearest frames gives the speed and the acceleration; for a smooth motion they are taken along the joint and
turned into time with the exact law. The same is done with every second frame, and the change is reported.

Lengths in metres, angles in degrees, time in seconds.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import math
from pathlib import Path

import numpy as np

from mtstudio.motion import assembly_study as study
from mtstudio.motion.viewport import motion_of, rigid_fit

FRAMES, MOST_FRAMES, LEAST_IN_LEG = 49, 121, 7
WINDOW, DEGREE = 7, 5
TIMES = 121                   # moments in a graph
SETTLED = 0.02                # the graphs have settled when half as many frames change them by no more than this share of their largest value
GRAIN = {'m': 2e-6, 'deg': 2e-3}      # how exactly a place or a turn is known: the shapes are drawn to a micrometre
CELLS_ACROSS, MOST_CELLS = 110, 3_000_000
VOLUME = 0.03                 # the same for the swept volume, on cells half as large again
_KEPT = {}


# ---------------------------------------------------------------- the motion
def _legs(source: str, params: dict) -> tuple[list, list, float]:
    """(rows of the driven parameters, legs, duration). A leg: {'s': where along it the frames are, 'values': [{name: value}], 'law': t -> (s, ds, dds), 't': (from, to)}."""
    duration = float(params.get('duration', 2.0))
    if not 0.01 <= duration <= 3600:
        raise ValueError('The time is a number of seconds from 0.01 to 3600')
    count = int(params.get('frames', FRAMES))
    if not LEAST_IN_LEG <= count <= MOST_FRAMES:
        raise ValueError(f'frames must be between {LEAST_IN_LEG} and {MOST_FRAMES}')
    if params.get('motion', 'smooth' if not params.get('tracks') else 'timeline') == 'smooth':
        from mtstudio.motion.sim import _profile
        row, ends = study._frames(source, {**params, 'keys': None, 'tracks': None, 'steps': 2})
        low, high = ends
        if low == high:
            raise ValueError(f'{row["name"]} does not move: give two different values, from and to')
        span = high - low

        def law(t):
            share, rate, change = _profile(t, duration)
            return low + span * share, span * rate, span * change
        s = np.linspace(low, high, count)
        return [row], [{'s': s, 'values': [{row['name']: float(v)} for v in s], 'law': law, 't': (0.0, duration)}], duration
    tracks = params.get('tracks') or [{'parameter': params.get('parameter'), 'keys': [{'step': 1, 'value': params['from']}, {'step': 2, 'value': params['to']}]}]
    steps = int(params.get('steps', 13)) if params.get('tracks') else 2
    rows, settings = study._timeline(source, {'tracks': tracks, 'steps': steps})
    cuts = sorted({1, steps, *(key['step'] for track in tracks for key in track['keys'])})
    legs = []
    for a, b in zip(cuts, cuts[1:]):
        first, last = settings[a - 1], settings[b - 1]
        still = first == last
        much = 2 if still else max(LEAST_IN_LEG, round((count - 1) * (b - a) / (steps - 1)) + 1)
        begin, end = duration * (a - 1) / (steps - 1), duration * (b - 1) / (steps - 1)
        s = np.linspace(begin, end, much)
        legs.append({'s': s, 'values': [{n: first[n] + (last[n] - first[n]) * i / (much - 1) for n in first} for i in range(much)], 'law': lambda t: (t, 1.0, 0.0), 't': (begin, end)})
    if sum(len(leg['s']) for leg in legs) > 2 * MOST_FRAMES:
        raise ValueError('Too many keys for one run: take fewer keys, or run it in pieces')
    return rows, legs, duration


def drive(root, payload: dict, progress=None) -> dict:
    """The model rebuilt at every frame of the motion: {rows, legs, drawn, duration}; each leg gets 'frames': [{ok, error, stop, poses: {mesh id: 3 x 4 move from the
    model as drawn, None when the part changed shape}, points}]. The last run is kept, so the swept space of the same motion needs no new rebuilds."""
    from mtstudio.motion.linkage import files_stamp
    params, source, source_path = payload.get('params') or {}, payload['source'], payload['source_path']
    motion = {key: params.get(key) for key in ('motion', 'parameter', 'from', 'to', 'duration', 'frames', 'tracks', 'steps')}
    key = hashlib.sha1(json.dumps([str(root), source_path, source, files_stamp(root, source), motion], sort_keys=True).encode('utf-8')).hexdigest()
    if key in _KEPT:
        return _KEPT[key]
    rows, legs, duration = _legs(source, params)
    drawn = study._build(Path(root), source_path, source)
    if not drawn['ok']:
        raise ValueError(f"The model does not build as it is: {drawn['error']}")
    units = {row['name']: row['unit'] for row in rows}
    built, total, done = {}, sum(len(leg['s']) for leg in legs), 0
    for leg in legs:
        leg['frames'] = []
        for setting in leg['values']:
            text = {name: study._value_text(value, units[name]) for name, value in setting.items()}
            at = json.dumps(text, sort_keys=True)
            if at not in built:
                now = study._build(Path(root), source_path, source, text)
                meshes = {str(mesh.get('id')): mesh for mesh in now['meshes']}
                built[at] = {'ok': now['ok'], 'text': ', '.join(f'{name} {value}' for name, value in text.items()), 'points': now['points'], 'poses': {
                    str(mesh['id']): rigid_fit(mesh.get('vertices') or [], (meshes.get(str(mesh['id'])) or {}).get('vertices') or []) for mesh in drawn['meshes']} if now['ok'] else {}}
                if not now['ok']:
                    built[at].update(error=now['error'], stop=study.stop_reason(now['error']))
            leg['frames'].append(built[at])
            done += 1
            if progress:
                progress(f'rebuilding the model: {done} of {total}')
    run = {'rows': rows, 'legs': legs, 'drawn': drawn, 'duration': duration}
    _KEPT.clear()
    _KEPT[key] = run
    return run


# ---------------------------------------------------------------- what is followed
def _label(run, mesh_id) -> str:
    mesh = next((m for m in run['drawn']['meshes'] if str(m.get('id')) == str(mesh_id)), None)
    if mesh is None:
        raise ValueError(f'No part {mesh_id!r} in the model as it builds now: pick it again')
    return str(mesh.get('label') or mesh.get('id'))


def _turns(run, part, against) -> tuple[list, str]:
    """How far a part has turned at each frame (deg) from how it is drawn, counted on past a full turn, against another part or the ground. One axis only."""
    angles, axis, before, total = [], None, None, 0.0
    for leg in run['legs']:
        row = []
        for frame in leg['frames']:
            mine, other = frame['poses'].get(part), frame['poses'].get(against) if against else True
            if not frame['ok'] or mine is None or other is None:
                row.append(None)
                continue
            R = np.array(mine)[:, :3]
            if against:
                R = np.array(other)[:, :3].T @ R
            step = motion_of(np.column_stack([R if before is None else R @ before.T, np.zeros(3)]))
            before = R
            if step['angle'] > 1e-5:
                way = np.array(step['axis'])
                if axis is None:
                    k = int(np.argmax(np.abs(way)))      # counted positive about the axis that points up its largest coordinate
                    axis = way * np.sign(way[k])
                if abs(float(way @ axis)) < math.cos(math.radians(2)) and step['angle'] > 1e-3:
                    raise ValueError(f'{_label(run, part)} turns about more than one axis in this motion, so it has no single angle: follow a point on it instead')
                total += step['angle'] * float(np.sign(way @ axis))
            row.append([math.degrees(total)])
        angles.append(row)
    return angles, 'does not turn' if axis is None else f"about ({', '.join(f'{v:.3g}' for v in axis + 0.0)})"


def _followed(run, spec: dict) -> dict:
    """{label, unit, kind, legs: [[value or None at each frame]]} of one thing to follow: {joint}, {point: name | {mesh, at}} or {part, against?}."""
    if spec.get('joint'):
        row = next((r for r in run['rows'] if r['name'] == spec['joint']), None)
        if row is None:
            raise ValueError(f"{spec['joint']} is not driven in this motion. Driven: {', '.join(r['name'] for r in run['rows'])}. To see how another joint turns, follow its part")
        scale, unit = (study.LENGTH_IN_M[row['unit']], 'm') if row['unit'] in study.LENGTH_IN_M else (math.degrees(study.ANGLE_IN_RAD[row['unit']]), 'deg') if row['unit'] in study.ANGLE_IN_RAD else (1.0, row['unit'])
        return {'label': row['name'], 'unit': unit, 'kind': 'joint', 'legs': [[[setting[row['name']] * scale] if frame['ok'] else None for setting, frame in zip(leg['values'], leg['frames'])] for leg in run['legs']]}
    if spec.get('part'):
        part, against = str(spec['part']), str(spec['against']) if spec.get('against') else None
        name, other = _label(run, part), _label(run, against) if against else ''
        legs, about = _turns(run, part, against)
        return {'label': f'turn of {name}' + (f' against {other}' if other else ''), 'unit': 'deg', 'kind': 'turn', 'about': about, 'legs': legs}
    point = spec.get('point')
    if isinstance(point, dict):
        name, at = _label(run, point.get('mesh')), np.array([*(float(c) for c in point.get('at') or []), 1.0])
        if len(at) != 4 or not np.all(np.isfinite(at)):
            raise ValueError('A picked point needs the part it is on (mesh) and where (at: [x, y, z] in metres)')
        read = lambda frame: None if frame['poses'].get(str(point['mesh'])) is None else [float(v) for v in np.array(frame['poses'][str(point['mesh'])]) @ at]
        label = f'the point on {name}'
    elif point:
        known = run['drawn']['points']
        if point not in known:
            raise ValueError(f"The model has no point output called {point!r}. Point outputs: {', '.join(known) or 'none'} (or pick a point on a part)")
        read, label = (lambda frame: frame['points'].get(point)), str(point)
    else:
        raise ValueError('Say what to follow: a driven joint, a point, or a part whose turn to follow')
    return {'label': label, 'unit': 'm', 'kind': 'point', 'legs': [[read(frame) if frame['ok'] else None for frame in leg['frames']] for leg in run['legs']]}


# ---------------------------------------------------------------- speed and acceleration
def _stretches(s, values) -> list:
    """The unbroken stretches of a leg: [(s, values)] where every frame was built."""
    out, a = [], 0
    for i in range(len(values) + 1):
        if i == len(values) or values[i] is None:
            if i - a >= 2:
                out.append((np.asarray(s[a:i], float), np.asarray(values[a:i], float)))
            a = i + 1
    return out


def _curve(s, values, at: float):
    """Value, slope and change of slope at `at`, from the curve through the nearest frames."""
    step = float(np.mean(np.abs(np.diff(s)))) or 1.0
    near = np.sort(np.argsort(np.abs(s - at), kind='stable')[:WINDOW])
    x = (s[near] - at) / step
    c = np.linalg.lstsq(np.vander(x, min(DEGREE, len(near) - 1) + 1, increasing=True), values[near], rcond=None)[0]
    none = np.zeros(values.shape[1])
    return c[0], c[1] / step, 2 * c[2] / step ** 2 if len(c) > 2 else none


def _graph(run, legs, every: int = 1) -> list:
    """[(t, value, speed, acceleration)] over the motion, None where the model did not build. At a key both sides are given: the speed jumps there."""
    rows = []
    for leg, values in zip(run['legs'], legs):
        begin, end = leg['t']
        s, taken = leg['s'], values
        if every > 1 and len(values) > 2 * every:
            keep = sorted({*range(0, len(values), every), len(values) - 1})
            s, taken = s[keep], [values[i] for i in keep]
        parts = _stretches(s, taken)
        for t in np.linspace(begin, end, max(3, round(TIMES * (end - begin) / run['duration']))):
            at, rate, change = leg['law'](float(t))
            part = next((p for p in parts if min(p[0][0], p[0][-1]) - 1e-9 * max(1, abs(at)) <= at <= max(p[0][0], p[0][-1]) + 1e-9 * max(1, abs(at))), None)
            if part is None:
                rows.append((float(t), None, None, None))
                continue
            x, first, second = _curve(*part, at)
            rows.append((float(t), x, first * rate, second * rate ** 2 + first * change))
    return rows


def graphs(root, payload: dict, progress=None) -> dict:
    """Position, speed and acceleration over time of everything in `follow`, with the path of each point, and the whole as CSV."""
    params = payload.get('params') or {}
    run = drive(root, payload, progress)
    wanted = params.get('follow') or [{'joint': row['name']} for row in run['rows']]
    followed, notes, worst = [], [], 0.0
    for spec in wanted[:8]:
        one = _followed(run, spec)
        rows = _graph(run, one['legs'])
        size = (lambda v: float(np.linalg.norm(v))) if one['kind'] == 'point' else (lambda v: float(v[0]))
        series = {'label': one['label'], 'kind': one['kind'], 'unit': one['unit'], 'time': [row[0] for row in rows],
                  'position': [None if row[1] is None else [float(v) for v in row[1]] if one['kind'] == 'point' else float(row[1][0]) for row in rows],
                  'speed': [None if row[2] is None else size(row[2]) for row in rows], 'acceleration': [None if row[3] is None else size(row[3]) for row in rows]}
        if one['kind'] == 'point':
            series['velocity'], series['acceleration_xyz'] = ([None if row[k] is None else [float(v) for v in row[k]] for row in rows] for k in (2, 3))
            path = [value for leg in one['legs'] for value in leg if value is not None]
            series['path'] = path
            series['travel'] = float(sum(math.dist(a, b) for part in one['legs'] for a, b in zip(part, part[1:]) if a and b)) * (2 if params.get('motion', 'smooth' if not params.get('tracks') else 'timeline') == 'smooth' else 1)
        if one.get('about'):
            series['about'] = one['about']
        coarse, change = _graph(run, one['legs'], 2), 0.0
        gap = run['duration'] / max(sum(len(leg['frames']) - 1 for leg in run['legs']), 1)
        grain = GRAIN[one['unit']] if one['unit'] in GRAIN else 1e-6
        noise = {2: 5 * grain / gap, 3: 20 * grain / gap ** 2}      # a speed or acceleration smaller than this may be nothing but the rounding of the shapes
        for k in (2, 3):
            both = [(a[k], b[k]) for a, b in zip(rows, coarse) if a[k] is not None and b[k] is not None]
            top = max((float(np.linalg.norm(a)) for a, _ in both), default=0.0)
            if top > noise[k]:
                change = max(change, max(float(np.linalg.norm(a - b)) for a, b in both) / top)
        series['change'] = change
        series['noise'] = {'speed': noise[2], 'acceleration': noise[3]}
        worst = max(worst, change)
        if change > SETTLED:
            notes.append(f"Not settled: with half as many frames the speed or acceleration of {one['label']} changes by {change * 100:.0f} % of its largest value (more than {SETTLED * 100:.0f} %). Take more frames.")
        if any(value is None for leg, frames in zip(one['legs'], run['legs']) for value, frame in zip(leg, frames['frames']) if frame['ok']):
            notes.append(f"{one['label']} cannot be followed all the way: its part changes shape in some frames.")
        followed.append(series)
    bad = [frame for leg in run['legs'] for frame in leg['frames'] if not frame['ok']]
    if bad:
        why = {'limit': 'a joint stop', 'contact': 'a contact set'}.get(bad[0]['stop'], 'the model does not build')
        notes.insert(0, f"The motion stops at {bad[0]['text']}: {why}. {bad[0]['error']}")
    if len(run['legs']) > 1:
        notes.append('Between keys each joint goes at a steady speed, so the speed jumps at a key. The acceleration of the jump itself is not in the graph: it has no size.')
    return {'duration': run['duration'], 'driven': [{'parameter': row['name'], 'unit': row['unit']} for row in run['rows']], 'frames': sum(len(leg['frames']) for leg in run['legs']),
            'failed': len(bad), 'followed': followed, 'change': worst, 'settled': worst <= SETTLED, 'notes': notes, 'csv': as_csv(followed)}


def as_csv(followed: list) -> str:
    """One row for each moment, the unit in every heading. An empty cell: the model does not build there."""
    out = io.StringIO()
    write = csv.writer(out, lineterminator='\n')
    head, columns = ['time (s)'], [followed[0]['time'] if followed else []]
    for one in followed:
        name, unit = one['label'], one['unit']
        if one['kind'] == 'point':
            for what, key, per in (('', 'position', unit), (' speed', 'velocity', f'{unit}/s'), (' acceleration', 'acceleration_xyz', f'{unit}/s2')):
                for i, axis in enumerate('xyz'):
                    head.append(f'{name}{what} {axis} ({per})')
                    columns.append([None if v is None else v[i] for v in one[key]])
        else:
            head.append(f'{name} ({unit})')
            columns.append(one['position'])
        head += [f'{name} speed ({unit}/s)', f'{name} acceleration ({unit}/s2)']
        columns += [one['speed'], one['acceleration']]
    write.writerow(head)
    for row in zip(*columns):
        write.writerow(['' if v is None else f'{v:.9g}' for v in row])
    return out.getvalue()


# ---------------------------------------------------------------- swept space
class _Filled:
    """A part as small blocks, a third of a cell each, so its sharp corners stay sharp: full or empty, and the value at any place read between them."""

    def __init__(self, mesh: dict, cell: float):
        from mtstudio.physics.solid_fea import _inside
        vertices, triangles = np.asarray(mesh['vertices'], float), np.asarray(mesh['triangles'], int)
        low, high = vertices.min(axis=0), vertices.max(axis=0)
        self.cell = max(cell / 3, float(np.prod(high - low + 2 * cell) / MOST_CELLS) ** (1 / 3) / 2)
        counts = np.ceil((high - low) / self.cell).astype(int) + 4
        self.origin = (low + high) / 2 - counts * self.cell / 2
        off = (1.37e-4, 2.71e-4, 0.0)                                       # off the exact grid, as the voxels of Solid stress
        self.full = _inside(vertices, triangles, *(self.origin[k] + (np.arange(counts[k]) + 0.5 + off[k]) * self.cell for k in range(3))).astype(np.float32)
        self.volume = float(self.full.sum()) * self.cell ** 3
        self.near = np.zeros(self.full.shape, bool)                         # where any of the eight blocks read for a point is full: elsewhere the answer is 0
        some, last = self.full > 0, [slice(0, n - 1) for n in counts]
        for corner in np.ndindex(2, 2, 2):
            self.near[tuple(last)] |= some[tuple(slice(c, n - 1 + c) for c, n in zip(corner, counts))]

    def at(self, points: np.ndarray) -> np.ndarray:
        g = (points - self.origin) / self.cell - 0.5
        base = np.floor(g).astype(np.int32)
        out = np.zeros(len(points), np.float32)
        ok = np.all((base >= 0) & (base < np.array(self.full.shape) - 1), axis=1)
        ok[ok] = self.near[tuple(base[ok].T)]
        if not ok.any():
            return out
        b, f = base[ok], (g[ok] - base[ok]).astype(np.float32)
        flat, (_, ny, nz) = self.full.ravel(), self.full.shape
        first, value = (b[:, 0] * ny + b[:, 1]) * nz + b[:, 2], np.zeros(len(b), np.float32)
        for i in (0, 1):
            for j in (0, 1):
                for k in (0, 1):
                    value += flat[first + (i * ny + j) * nz + k] * (f[:, 0] if i else 1 - f[:, 0]) * (f[:, 1] if j else 1 - f[:, 1]) * (f[:, 2] if k else 1 - f[:, 2])
        out[ok] = value
        return out


def _between(a, b, vertices, step: float) -> list:
    """The moves from pose a to pose b, both ends in, turning and sliding evenly, close enough that no point of the part goes further than `step` at a time."""
    A, B = np.vstack([a, [0, 0, 0, 1]]), np.vstack([b, [0, 0, 0, 1]])
    go = motion_of((B @ np.linalg.inv(A))[:3])
    slide = np.array(go['slide'])
    if go['axis'] is None:
        far = float(np.linalg.norm(slide))
    else:
        axis, on = np.array(go['axis']), np.array(go['point'])
        arm = np.cross(vertices @ A[:3, :3].T + A[:3, 3] - on, axis)
        far = go['angle'] * float(np.linalg.norm(arm, axis=1).max()) + float(np.linalg.norm(slide))
    count, moves = max(1, math.ceil(far / step)), []
    for i in range(count + 1):
        share, M = i / count, np.eye(4)
        if go['axis'] is not None:
            x, y, z = axis
            K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
            turn = go['angle'] * share
            M[:3, :3] = np.eye(3) + math.sin(turn) * K + (1 - math.cos(turn)) * K @ K
            M[:3, 3] = on - M[:3, :3] @ on
        M[:3, 3] += share * slide
        moves.append((M @ A)[:3])
    return moves


def _sweep(mesh, stretches, cell, progress=None):
    """(how full each cell gets, the grid's corner, the part as cells): the fullest each cell ever is while the part passes."""
    vertices = np.asarray(mesh['vertices'], float)
    part, moves = _Filled(mesh, cell), []
    for poses in stretches:
        for a, b in zip(poses, poses[1:] if len(poses) > 1 else poses):
            moves += _between(np.asarray(a), np.asarray(b), vertices, cell / 2)
    low = np.min([(vertices @ M[:, :3].T + M[:, 3]).min(axis=0) for M in moves], axis=0) - 2 * cell
    high = np.max([(vertices @ M[:, :3].T + M[:, 3]).max(axis=0) for M in moves], axis=0) + 2 * cell
    counts = np.ceil((high - low) / cell).astype(int)
    full = np.zeros(tuple(counts), np.float32)
    for number, M in enumerate(moves):
        if progress and number % 20 == 0:
            progress(f'filling the swept space, cells of {cell * 1000:.2g} mm: {100 * number // len(moves)} %')
        now = vertices @ M[:, :3].T + M[:, 3]
        a = np.maximum(np.floor((now.min(axis=0) - low) / cell).astype(int) - 1, 0)
        b = np.minimum(np.ceil((now.max(axis=0) - low) / cell).astype(int) + 1, counts)
        grid = np.stack(np.meshgrid(*[low[k] + (np.arange(a[k], b[k]) + 0.5) * cell for k in range(3)], indexing='ij'), axis=-1)
        value = part.at((grid.reshape(-1, 3) - M[:, 3]) @ M[:, :3]).reshape(grid.shape[:3])
        box = full[a[0]:b[0], a[1]:b[1], a[2]:b[2]]
        np.maximum(box, value, out=box)
    return full, low, part


def _skin(full, low, cell) -> tuple[list, list]:
    """The surface where cells, evened out with their neighbours, are half full: a corner in each block of eight cells the surface passes through, a square across every pair of neighbours it parts."""
    f = np.pad(full, 2)
    for axis in range(3):
        f = (np.roll(f, 1, axis) + 2 * f + np.roll(f, -1, axis)) / 4
    f = f[1:-1, 1:-1, 1:-1] - 0.5
    blocks = tuple(n - 1 for n in f.shape)
    inside, count, place = f > 0, np.zeros(blocks), np.zeros((*blocks, 3))
    ways = np.eye(3, dtype=int)
    cut = lambda array, at: array[tuple(slice(o, n - 1 + o) for o, n in zip(at, array.shape))]
    for k in range(3):
        for i in (0, 1):
            for j in (0, 1):
                a = i * ways[(k + 1) % 3] + j * ways[(k + 2) % 3]
                b = a + ways[k]
                u, v = cut(f, a), cut(f, b)
                crossed = (u > 0) != (v > 0)
                share = np.where(crossed, u / np.where(crossed, u - v, 1), 0)
                count += crossed
                for axis in range(3):
                    place[..., axis] += np.where(crossed, a[axis] + (share if axis == k else 0), 0)
    used = count > 0
    number = np.full(count.shape, -1)
    number[used] = np.arange(int(used.sum()))
    corners = low + (np.argwhere(used) + place[used] / count[used][:, None] - 0.5) * cell      # sample 1 of the padded grid is the middle of cell 0
    faces = []
    for k in range(3):
        p, q = ways[(k + 1) % 3], ways[(k + 2) % 3]
        inner = tuple(slice(1, -1) if axis != k else slice(0, -1) for axis in range(3))
        outer = tuple(slice(1, -1) if axis != k else slice(1, None) for axis in range(3))
        u, v = inside[inner], inside[outer]
        at = np.argwhere(u != v) + (1 - ways[k])
        ring = np.stack([number[tuple((at - d).T)] for d in (p + q, q, 0 * p, p)], axis=1)
        out = u[u != v]
        ring[~out] = ring[~out][:, ::-1]
        faces.append(ring)
    ring = np.concatenate(faces)
    return corners, np.concatenate([ring[:, [0, 1, 2]], ring[:, [0, 2, 3]]])


def _mesh_volume(mesh) -> float:
    v, t = np.asarray(mesh['vertices'], float), np.asarray(mesh['triangles'], int)
    v = v - v.mean(axis=0)
    return abs(float(np.einsum('ij,ij->i', v[t[:, 0]], np.cross(v[t[:, 1]], v[t[:, 2]])).sum())) / 6


def _hits(run, mesh, full, low, cell, progress=None) -> tuple[list, list]:
    """The parts the swept part runs into. At each frame by the exact shapes (geometry_contact), and for parts that stay still also between the frames, by
    the cells that are completely full in both."""
    from OCP.gp import gp_Trsf
    from OCP.TopLoc import TopLoc_Location
    from mtstudio.kernel.geometry_contact import contacts
    from mtstudio.kernel.geometry_kernel import build_shape
    frames, mine = [frame for leg in run['legs'] for frame in leg['frames'] if frame['ok']], str(mesh['id'])
    shapes, rows, notes = {}, [], []
    GAP = 1e-4                    # the drawn shapes are this close to the exact ones: boxes further apart cannot touch

    def box(one, move):
        v, m = np.asarray(one['vertices'], float), np.array(move, float)
        at = v @ m[:, :3].T + m[:, 3]
        return at.min(axis=0) - GAP, at.max(axis=0) + GAP
    boxes = [box(mesh, frame['poses'][mine]) for frame in frames]
    whole = low - GAP, low + np.array(full.shape) * cell + GAP      # all of the swept space, also between the frames

    def placed(one, move):
        key = str(one['id'])
        if key not in shapes:
            shapes[key] = build_shape(one['build'])
        turn = gp_Trsf()
        turn.SetValues(*(float(v) for line in move for v in line))
        return shapes[key].Moved(TopLoc_Location(turn))
    total = len(run['drawn']['meshes'])
    for number, other in enumerate(run['drawn']['meshes']):
        if progress:
            progress(f'looking for parts it hits: {number} of {total}')
        key, label = str(other['id']), str(other.get('label') or other['id'])
        if key == mine or not other.get('build') or not mesh.get('build'):
            if key != mine:
                notes.append(f'{label} has no exact shape: it is not checked.')
            continue
        moves = [frame['poses'].get(key) for frame in frames]
        if any(move is None for move in moves):
            notes.append(f'{label} changes shape in this motion: it is not checked.')
            continue
        hit, most, at, memo, still = [], 0.0, None, {}, all(np.abs(np.array(move) - np.eye(4)[:3]).max() < 1e-6 for move in moves)
        at_rest = box(other, moves[0]) if still else None
        if still and not (np.all(at_rest[0] <= whole[1]) and np.all(whole[0] <= at_rest[1])):
            continue
        for frame, move, (near, far) in zip(frames, moves, boxes):
            its = at_rest or box(other, move)
            if not (np.all(its[0] <= far) and np.all(near <= its[1])):
                continue
            found, _ = contacts([('a', placed(mesh, frame['poses'][mine])), ('b', placed(other, move))], 0.0, [frame['poses'][mine], move], memo, gaps=False)
            for one in found:
                if one['state'] == 'overlap':
                    hit.append(frame['text'])
                    if (one.get('volume') or 0.0) >= most:
                        most, at = one.get('volume') or 0.0, one['at']
        between = False
        if still and not hit:
            v = np.asarray(other['vertices'], float)
            a = np.maximum(np.floor((v.min(axis=0) - low) / cell).astype(int), 0)
            b = np.minimum(np.ceil((v.max(axis=0) - low) / cell).astype(int), full.shape)
            if np.all(b > a):
                spots = np.argwhere(full[a[0]:b[0], a[1]:b[1], a[2]:b[2]] > 0.999) + a
                if len(spots):
                    where = low + (spots + 0.5) * cell
                    inner = _Filled(other, cell).at(where) > 0.999
                    if inner.any():
                        between, at = True, [float(c) for c in where[inner].mean(axis=0)]
        if hit or between:
            rows.append({'part': label, 'mesh': key, 'first': hit[0] if hit else None, 'frames': len(hit), 'most_overlap_m3': most if hit else None, 'at': at, 'between_frames': between})
    moving = [str(m.get('label') or m['id']) for m in run['drawn']['meshes'] if str(m['id']) != mine and any((f['poses'].get(str(m['id'])) is not None) and np.abs(np.array(f['poses'][str(m['id'])]) - np.eye(4)[:3]).max() > 1e-6 for f in frames)]
    if moving:
        notes.append(f"Parts that move too are checked at the {len(frames)} frames, not between them: {', '.join(moving[:6])}{' and more' if len(moving) > 6 else ''}.")
    return rows, notes


def swept(root, payload: dict, progress=None) -> dict:
    """The space part `part` (a mesh id) covers over the motion: {volume_m3, part_volume_m3, surface: {positions, indices}, hits, box, notes}."""
    params = payload.get('params') or {}
    run = drive(root, payload, progress)
    mine = str(params.get('part') or '')
    _label(run, mine)
    mesh = next(m for m in run['drawn']['meshes'] if str(m.get('id')) == mine)
    stretches, notes = [], []
    for leg in run['legs']:
        now = []
        for frame in [*leg['frames'], {'ok': False}]:
            if frame['ok'] and frame['poses'].get(mine) is not None:
                now.append(frame['poses'][mine])
            else:
                if now:
                    stretches.append(now)
                now = []
                if frame['ok']:
                    raise ValueError(f'{_label(run, mine)} changes shape in this motion: its swept space cannot be made')
    if not stretches:
        raise ValueError('The model builds at no frame of this motion')
    if not all(frame['ok'] for leg in run['legs'] for frame in leg['frames']):
        notes.append('Some frames do not build (a stop, a contact set or an error): only the frames that build are swept.')
    vertices = np.asarray(mesh['vertices'], float)
    spots = np.concatenate([vertices @ np.array(p)[:, :3].T + np.array(p)[:, 3] for poses in stretches for p in poses])
    span = spots.max(axis=0) - spots.min(axis=0)
    thin = _mesh_volume(mesh) / max(_area(mesh) / 2, 1e-30)      # about the wall of a thin part
    cell = float(params.get('cell') or min(span.max() / CELLS_ACROSS, max(thin / 3, span.max() / 250)))
    cell = max(cell, float(np.prod(span + 4 * cell) / MOST_CELLS) ** (1 / 3))
    exact, least = _mesh_volume(mesh), float(np.prod(span + 4 * cell) / MOST_CELLS) ** (1 / 3)
    for again in range(3):      # smaller cells while the volume still depends on them, unless a cell was asked for
        full, low, part = _sweep(mesh, stretches, cell, progress)
        volume = float(full.sum()) * cell ** 3
        rough = _sweep(mesh, stretches, cell * 1.5, progress)[0]
        change = abs(float(rough.sum()) * (cell * 1.5) ** 3 / volume - 1)
        off = part.volume / exact - 1
        if params.get('cell') or again == 2 or cell / 1.5 < least or (change <= VOLUME and abs(off) <= VOLUME):
            break
        cell /= 1.5
    if change > VOLUME:
        notes.insert(0, f'Not settled: on larger cells the volume changes by {change * 100:.0f} % (more than {VOLUME * 100:.0f} %). Give a smaller cell.')
    if abs(off) > VOLUME:
        notes.insert(0, f'The cells ({cell * 1000:.2g} mm) are too large for this part: they give its own volume {off * 100:+.0f} % wrong. Give a smaller cell.')
    corners, faces = _skin(full, low, cell)
    hits, more = _hits(run, mesh, full, low, cell, progress)
    return {'part': _label(run, mine), 'mesh': mine, 'volume_m3': volume, 'part_volume_m3': exact, 'cell_m': cell, 'change': change, 'settled': change <= VOLUME and abs(off) <= VOLUME,
            'box': [float(v) for v in (*corners.min(axis=0), *corners.max(axis=0))], 'surface': {'positions': np.round(corners, 6).ravel().tolist(), 'indices': faces.ravel().tolist()},
            'hits': hits, 'notes': [*notes, *more]}


def _area(mesh) -> float:
    v, t = np.asarray(mesh['vertices'], float), np.asarray(mesh['triangles'], int)
    return float(np.linalg.norm(np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]), axis=1).sum()) / 2


# ---------------------------------------------------------------- the panel (Simulation > Kinematics)
def drivers(source: str) -> list[dict]:
    """The joint values a motion can drive, with the stops of their joints and the parameter's domain: [{name, value, unit, low, high}] (None: no stop)."""
    out, domains = [], {row['name']: row.get('domain') for row in study._sc().list_parameters(source)}
    for row in study.joint_parameters(source):
        if row['value'] is not None:
            low, high = study._limits(source, row['name'], row['unit'])
            table = next((units for units in (study.ANGLE_IN_RAD, study.LENGTH_IN_M) if row['unit'] in units), {})
            ends = [study.NUMBER.match(text) for text in domains.get(row['name']) or []]      # the parameter's own domain: outside it the model does not build
            if len(ends) == 2 and all(ends) and all((end[2] or '') == row['unit'] or end[2] in table for end in ends):
                first, last = (float(end[1]) * (1 if (end[2] or '') == row['unit'] else table[end[2]] / table[row['unit']]) for end in ends)
                low, high = max(low, first), min(high, last)
            low, high = (round(v, 9) if math.isfinite(v) else None for v in (low, high))
            out.append({'name': row['name'], 'value': row['value'], 'unit': row['unit'], 'low': low, 'high': high})
    return out


def play(run) -> dict:
    """What the 3D view needs to show the motion: the different frames, each with its moves (parts that move alike share one), and which frame shows at each of TIMES even moments."""
    frames, number = [], {}
    for leg in run['legs']:
        for frame in leg['frames']:
            if id(frame) in number:
                continue
            number[id(frame)] = len(frames)
            alike = {}
            for part, move in frame['poses'].items():
                if move is not None:
                    alike.setdefault(tuple(round(float(v), 7) + 0.0 for row in move for v in row), []).append(part)
            still = (1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0)
            frames.append({'text': frame['text'], 'ok': frame['ok'], 'moves': [{'parts': parts, 'matrix': [list(key[i:i + 4]) for i in (0, 4, 8)]} for key, parts in alike.items() if key != still]})
    at, times = [], [run['duration'] * i / (TIMES - 1) for i in range(TIMES)]
    for t in times:
        leg = next((leg for leg in run['legs'] if t <= leg['t'][1] + 1e-12), run['legs'][-1])
        s = leg['law'](min(max(t, leg['t'][0]), leg['t'][1]))[0]
        near = int(np.argmin(np.abs(np.asarray(leg['s'], float) - s)))
        at.append(number[id(leg['frames'][near])])
    return {'time': times, 'at': at, 'frames': frames}


def panel(root, source_path: str, mode: str, params: dict, progress=None) -> dict:
    """One run of the Kinematics panel on the saved file: mode 'driven' (what can be driven), 'graphs' or 'swept'."""
    file = (Path(root) / source_path).resolve()
    if not file.is_relative_to(Path(root).resolve()) or file.suffix != '.mt':
        raise ValueError('Open a model of the library first')
    source = file.read_text(encoding='utf-8-sig')
    if mode == 'driven':
        return {'mode': mode, 'source_path': source_path, 'joints': drivers(source)}
    payload = {'source': source, 'source_path': source_path, 'params': params}
    result = (graphs if mode == 'graphs' else swept)(root, payload, progress)
    return {**result, 'mode': mode, 'source_path': source_path, 'play': play(drive(root, payload))}


MOTION = 'motion?: smooth | timeline; parameter; from; to; duration?: s; frames?; tracks? and steps? (a timeline, as in motion.study)'
READ_COMMANDS = {
    'motion.graphs': ('Position, speed and acceleration over time of a driven joint, a point or the turn of a part, with the path of each point and CSV',
                      f'follow: [{{joint}} | {{point: name | {{mesh, at}}}} | {{part, against?}}]; {MOTION}', graphs),
    'motion.swept': ('The space a part covers over a motion: its surface, its volume and the parts it hits', f'part (mesh id); {MOTION}; cell?: m', swept),
}
