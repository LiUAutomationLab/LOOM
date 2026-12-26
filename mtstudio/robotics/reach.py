"""Where a robot's tool can go: the reach envelope, reach at a working height, and a reach check of named targets.

- envelope: many random poses inside the joints' stops, the tool point of each, with how freely the tool moves there. Says how far the tool
  reaches from the arm's centre, the box it stays in, about the volume it covers, and how much of the joint space runs the arm into itself or the
  scene. The points are for the 3D view (coloured by dexterity);
- plane: a grid of points at one height, each solved with the tool pointing a given way (down by default): the map a cell layout needs,
  where a part can be put and still be picked;
- targets: each named target solved in turn: reached or not, why not, how near a singularity, and what the arm hits there.

Random poses spread evenly over the joints, not over space: an arm has many more poses near its centre than at full stretch, so the cloud is
dense inside and thin at the edge. The reach radius is found on its own (`kinematics.max_reach`), not read off the cloud.
"""
from __future__ import annotations

import math

import numpy as np

from mtstudio.robotics import kinematics
from mtstudio.robotics.model import Robot, numbers

SAMPLES = 4000
SHOWN = 2500


def _stopped(stop):
    if stop is not None and stop.is_set():
        raise InterruptedError('Stopped')


def envelope(robot: Robot, arm: str | None = None, tcp: dict | None = None, samples: int = SAMPLES, seed: int = 0, check_collisions: bool = True,
             stop=None, progress=None) -> dict:
    """The reach envelope of `arm`: {points: [[x, y, z, condition] ...], reach, box, volume_m3, colliding_share, ...}."""
    chosen = robot.arm(arm)
    samples = int(samples)
    if not 100 <= samples <= 40000:
        raise ValueError('samples is a count of poses from 100 to 40000')
    names = chosen['joints']
    low, high = robot.limits(names)
    rng = np.random.default_rng(seed)
    data = robot.data()
    points, values, clear = np.zeros((samples, 3)), np.zeros(samples), np.ones(samples, bool)
    length = kinematics._length(robot, chosen)
    for n in range(samples):
        if n % 200 == 0:
            _stopped(stop)
            if progress:
                progress(f'trying poses: {n} of {samples}')
        q = rng.uniform(low, high)
        robot.set_vector(data, names, q)
        position, _ = robot.tool_frame(data, chosen, tcp)
        points[n] = position
        jp, jr = robot.jacobian(data, chosen, position)
        task = np.vstack([jp, jr * length]) if len(names) >= 6 else jp
        s = np.linalg.svd(task, compute_uv=False)
        values[n] = float(s[min(task.shape) - 1] / s[0]) if s[0] > 1e-12 else 0.0
        if check_collisions and robot.collides(data):
            clear[n] = False
    centre = kinematics.arm_centre(robot, chosen)
    free = points[clear] if clear.any() else points
    reach = kinematics.max_reach(robot, chosen, tcp)
    low_box, high_box = free.min(axis=0), free.max(axis=0)
    volume = 0.0
    if len(free) >= 4:
        try:      # the smallest convex shape around the points reached
            from scipy.spatial import ConvexHull
            volume = float(ConvexHull(free).volume)
        except Exception:      # all in one plane or on one line: no volume
            volume = 0.0
    keep = np.flatnonzero(clear) if clear.any() else np.arange(samples)
    if len(keep) > SHOWN:
        keep = keep[np.linspace(0, len(keep) - 1, SHOWN).astype(int)]
    inner = float(np.min(np.linalg.norm(free - centre, axis=1)))
    return {'arm': chosen['name'], 'samples': samples, 'reach': round(reach, 5), 'nearest': round(inner, 5), 'centre': [round(float(v), 5) for v in centre],
            'box': [round(float(v), 4) for v in (*low_box, *high_box)], 'volume_m3': round(volume, 3),
            'colliding_share': round(float(1.0 - clear.mean()), 4), 'singular_share': round(float((values[clear] < kinematics.SINGULAR).mean()) if clear.any() else 0.0, 4),
            'points': [[round(float(points[n, 0]), 4), round(float(points[n, 1]), 4), round(float(points[n, 2]), 4), round(float(values[n]), 3)] for n in keep],
            'note': 'Poses are spread evenly over the joints, so the cloud is dense near the centre and thin at full stretch. The volume is that of the '
                    'smallest convex shape around the points reached (a hollow in the middle is counted in); it grows a little with more poses.'}


def plane(robot: Robot, height: float, arm: str | None = None, tcp: dict | None = None, approach=(0, 0, -1), cells: int = 21, span: float | None = None,
          centre=None, avoid_collisions: bool = True, stop=None, progress=None) -> dict:
    """Which points at one height the tool reaches pointing along `approach` (None: any way). {cells: [[x, y, state, condition]], reached, of}.
    state: 'reached', 'collides' (reached only by running into something) or 'out'."""
    chosen = robot.arm(arm)
    if isinstance(height, bool) or not isinstance(height, (int, float)) or not math.isfinite(height):
        raise ValueError('height is the height of the plane in metres')
    cells = int(cells)
    if not 3 <= cells <= 61:
        raise ValueError('cells is the number of grid points along a side, from 3 to 61')
    reach = kinematics.max_reach(robot, chosen, tcp)
    middle = kinematics.arm_centre(robot, chosen) if centre is None else np.asarray(numbers(centre, 3, 'centre (x, y, z in metres)'), float)
    half = float(span) / 2 if span else reach * 1.05
    if not 0 < half <= 50:
        raise ValueError('span is the side of the square in metres')
    orientation = None if approach is None else {'approach': numbers(list(approach), 3, 'approach (a direction x, y, z)')}
    xs, ys = np.linspace(middle[0] - half, middle[0] + half, cells), np.linspace(middle[1] - half, middle[1] + half, cells)
    rows, reached, start = [], 0, None
    for i, y in enumerate(ys):
        _stopped(stop)
        if progress:
            progress(f'solving row {i + 1} of {cells}')
        for x in (xs if i % 2 == 0 else xs[::-1]):      # back and forth, each point started from the last answer
            target = [float(x), float(y), float(height)]
            if np.linalg.norm(np.asarray(target) - kinematics.arm_centre(robot, chosen)) > reach * 1.001:
                rows.append([round(target[0], 4), round(target[1], 4), 'out', 0.0])
                continue
            found = kinematics.solve(robot, target, arm=chosen['name'], orientation=orientation, start=start, tcp=tcp, tolerance=1e-3,
                                     angle_tolerance=math.radians(1.0), restarts=6, avoid_collisions=avoid_collisions)
            if found['reached']:
                start = found['values']
                reached += 1
                rows.append([round(target[0], 4), round(target[1], 4), 'reached', found['dexterity']['condition']])
            elif 'runs' in (found.get('why') or ''):
                rows.append([round(target[0], 4), round(target[1], 4), 'collides', 0.0])
            else:
                rows.append([round(target[0], 4), round(target[1], 4), 'out', 0.0])
    step = float(xs[1] - xs[0])
    return {'arm': chosen['name'], 'height': float(height), 'approach': None if approach is None else [float(v) for v in approach], 'cells': rows,
            'step': round(step, 5), 'reached': reached, 'of': len(rows), 'area_m2': round(reached * step * step, 4)}


def check_target(target: dict, n: int = 0) -> dict:
    """A target as the tools take it: {name, position: [x, y, z] m, rpy: [deg] | approach: [x, y, z] | (neither: the point only), values: {...}}."""
    if not isinstance(target, dict):
        raise ValueError(f'target {n + 1} is {{"name", "position": [x, y, z], "rpy": [roll, pitch, yaw]}}')
    name = str(target.get('name') or f'target {n + 1}')[:60]
    out = {'name': name}
    if target.get('values') is not None and target.get('position') is None:
        if not isinstance(target['values'], dict) or not target['values']:
            raise ValueError(f'{name}: values is {{joint: number}}')
        out['values'] = dict(target['values'])
        return out
    out['position'] = numbers(target.get('position'), 3, f'{name}: position (x, y, z in metres)')
    if target.get('rpy') is not None:
        out['rpy'] = numbers(target['rpy'], 3, f'{name}: rpy (roll, pitch, yaw in degrees)')
    elif target.get('approach') is not None:
        out['approach'] = numbers(target['approach'], 3, f'{name}: approach (a direction x, y, z)')
        if not any(out['approach']):
            raise ValueError(f'{name}: approach is a direction: it cannot be 0, 0, 0')
    return out


def orientation_of(target: dict) -> dict | None:
    if target.get('rpy') is not None:
        return {'rpy': target['rpy']}
    if target.get('approach') is not None:
        return {'approach': target['approach']}
    return None


def targets(robot: Robot, wanted: list, arm: str | None = None, tcp: dict | None = None, start: dict | None = None, avoid_collisions: bool = True) -> dict:
    """Solve each target in turn: [{name, reached, values, why, dexterity, collisions}], with how many are reached."""
    if not isinstance(wanted, list) or not wanted:
        raise ValueError('targets is a list of {"name", "position": [x, y, z], "rpy" or "approach"}')
    chosen = robot.arm(arm)
    rows, at = [], start
    for n, raw in enumerate(wanted):
        target = check_target(raw, n)
        if 'values' in target:
            found = kinematics.forward(robot, {**(at or {}), **target['values']}, arm=chosen['name'], tcp=tcp)
            hits = found['collisions']
            rows.append({'name': target['name'], 'reached': not hits and not found['outside_limits'], 'values': found['values'], 'position': found['position'],
                         'rpy': found['rpy'], 'dexterity': found['dexterity'], 'collisions': hits,
                         **({'why': f"{', '.join(found['outside_limits'])} outside {'its' if len(found['outside_limits']) == 1 else 'their'} stops"} if found['outside_limits'] else
                            ({'why': f"{hits[0]['a']} runs into {hits[0]['b']}"} if hits else {})) })
            at = found['values']
            continue
        on, touch = kinematics.touch_at(robot, chosen['name'], target['position'])      # a target on a thing is there to touch it
        found = kinematics.solve(robot, target['position'], arm=chosen['name'], orientation=orientation_of(target), start=at, tcp=tcp,
                                 avoid_collisions=avoid_collisions, touch=touch)
        row = {'name': target['name'], 'reached': bool(found['reached']), 'position': target['position'], **({'on': on} if on else {})}
        for field in ('values', 'why', 'dexterity', 'collisions', 'position_error', 'angle_error_deg', 'rpy'):
            if field in found:
                row[field] = found[field]
        if found['reached']:
            at = {**(at or {}), **found['values']}
            if found['dexterity'].get('singular'):
                row['warning'] = 'Near a singularity: ' + found['dexterity'].get('lost', 'the tool cannot move every way here') + '.'
        rows.append(row)
    return {'arm': chosen['name'], 'targets': rows, 'reached': sum(1 for row in rows if row['reached']), 'of': len(rows)}
