"""Timing a path: how fast each joint may turn along it, so no joint passes its speed or acceleration limit.

A path is a list of joint poses. Two ways to time it:

- 'stops': straight joint moves from pose to pose, each started and ended at rest, every joint in step (the slowest joint sets the time of a
  move, the others slow down to arrive together). This is what a robot controller does for point-to-point moves with fine positioning;
- 'smooth': one curve through all the poses (a cubic spline over the travel along the path), run as fast as the limits allow: the speed
  along the curve is held under each joint's speed limit and under what its acceleration limit allows in the curve's bends, then brought up
  from rest and down to rest by a forward and a backward pass (the numerical form of time-optimal path following). The curve leaves the
  straight moves a little at each pose, so a caller checks it for collisions again.

Limits come per joint as {speed, acceleration} in deg/s and deg/s2 (a slide: m/s and m/s2); joints without one get DEFAULT.
The answer is sampled at a steady rate for playing in 3D and for a controller.
"""
from __future__ import annotations

import math

import numpy as np

from mtstudio.robotics.model import Robot

DEFAULT = {'revolute': {'speed': 120.0, 'acceleration': 400.0}, 'slider': {'speed': 0.25, 'acceleration': 1.0}}      # deg/s, deg/s2; m/s, m/s2
GRID = 300
FPS = 50


def joint_limits(robot: Robot, names, limits: dict | None = None, speed_scale: float = 1.0) -> tuple[np.ndarray, np.ndarray]:
    """(speed, acceleration) per named joint in MuJoCo's terms (rad/s, rad/s2 or m/s, m/s2), from `limits` ({joint: {speed, acceleration}}) or DEFAULT."""
    if not 0.01 <= float(speed_scale) <= 1.0:
        raise ValueError('speed is a share of the joints\' top speed, from 0.01 to 1')
    speeds, accelerations = [], []
    for name in names:
        row = robot.joints[name]
        given = (limits or {}).get(name) or {}
        base = DEFAULT[row['kind']]
        speed, acceleration = given.get('speed', base['speed']), given.get('acceleration', base['acceleration'])
        for value, what in ((speed, 'speed'), (acceleration, 'acceleration')):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
                raise ValueError(f'The {what} limit of {name} is a number above 0 (got {value!r})')
        factor = abs(row['ratio']) * (math.pi / 180.0 if row['kind'] == 'revolute' else 1.0)
        speeds.append(float(speed) * factor * float(speed_scale))
        accelerations.append(float(acceleration) * factor)
    return np.asarray(speeds), np.asarray(accelerations)


def _move_time(delta, speed, acceleration) -> float:
    """The shortest time one joint needs for `delta` from rest to rest (a trapezoid of speed, or a triangle when the move is short)."""
    delta = abs(float(delta))
    if delta < 1e-12:
        return 0.0
    if delta >= speed * speed / acceleration:
        return delta / speed + speed / acceleration
    return 2.0 * math.sqrt(delta / acceleration)


def _profile(share_of_time: np.ndarray, total: float, ramp: float) -> np.ndarray:
    """The share of a move done at each time, for a trapezoid that ramps for `ramp` seconds at each end of `total`."""
    t = share_of_time * total
    if total <= 0:
        return np.ones_like(t)
    ramp = min(ramp, total / 2)
    cruise = 1.0 / (total - ramp)      # top speed in shares per second
    out = np.where(t < ramp, 0.5 * cruise / ramp * t * t,
                   np.where(t <= total - ramp, cruise * (t - ramp / 2), 1.0 - 0.5 * cruise / ramp * (total - t) ** 2))
    return np.clip(out, 0.0, 1.0)


def stops(points, speed, acceleration, fps=FPS) -> dict:
    """Point-to-point moves, each from rest to rest with the joints in step. Returns {times, positions, duration, moves}."""
    points = [np.asarray(p, float) for p in points]
    times, rows, moves, clock = [0.0], [points[0]], [], 0.0
    for a, b in zip(points, points[1:]):
        delta = b - a
        needs = [_move_time(d, v, acc) for d, v, acc in zip(delta, speed, acceleration)]
        total = max(needs) if needs else 0.0
        if total <= 1e-9:
            moves.append(0.0)
            continue
        slowest = int(np.argmax(needs))
        d, v, acc = abs(delta[slowest]), speed[slowest], acceleration[slowest]
        ramp = v / acc if d >= v * v / acc else total / 2
        count = max(2, int(math.ceil(total * fps)))
        shares = _profile(np.linspace(0, 1, count + 1)[1:], total, ramp)
        for k, share in enumerate(shares, start=1):
            times.append(clock + total * k / count)
            rows.append(a + delta * share)
        clock += total
        moves.append(total)
    return {'times': np.asarray(times), 'positions': np.asarray(rows), 'duration': clock, 'moves': moves}


def smooth(points, speed, acceleration, fps=FPS, grid=GRID) -> dict:
    """One curve through the poses, as fast as the limits allow. Returns {times, positions, duration}."""
    from scipy.interpolate import CubicSpline
    points = np.asarray([np.asarray(p, float) for p in points])
    keep = [0] + [n for n in range(1, len(points)) if np.linalg.norm(points[n] - points[n - 1]) > 1e-9]
    points = points[keep]
    if len(points) < 2:
        return {'times': np.asarray([0.0]), 'positions': points[:1], 'duration': 0.0}
    if len(points) == 2:
        return {key: value for key, value in stops(points, speed, acceleration, fps).items() if key != 'moves'}
    travel = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))])
    spline = CubicSpline(travel, points, bc_type='clamped')
    s = np.linspace(0.0, travel[-1], grid + 1)
    first, second = np.abs(spline(s, 1)), np.abs(spline(s, 2))
    with np.errstate(divide='ignore', invalid='ignore'):
        top = np.min(np.where(first > 1e-9, speed / first, np.inf), axis=1)                       # each joint under its speed
        bend = np.min(np.where(second > 1e-9, np.sqrt(acceleration / second), np.inf), axis=1)    # and its acceleration in the bends
        push = np.min(np.where(first > 1e-9, acceleration / first, np.inf), axis=1)               # how hard the speed along the path may change
    limit = np.minimum(top, bend)
    limit[~np.isfinite(limit)] = float(np.nanmax(limit[np.isfinite(limit)])) if np.isfinite(limit).any() else 1.0
    push[~np.isfinite(push)] = float(np.nanmax(push[np.isfinite(push)])) if np.isfinite(push).any() else 1.0
    step = s[1] - s[0]
    rate = limit.copy()
    rate[0] = rate[-1] = 0.0
    for k in range(grid):                                   # forward: no faster than speeding up from the last point allows
        rate[k + 1] = min(rate[k + 1], math.sqrt(rate[k] ** 2 + 2.0 * push[k] * 0.5 * step))
    for k in range(grid, 0, -1):                            # backward: no faster than can still be slowed down in time
        rate[k - 1] = min(rate[k - 1], math.sqrt(rate[k] ** 2 + 2.0 * push[k] * 0.5 * step))
    mean = np.maximum((rate[:-1] + rate[1:]) / 2.0, 1e-9)
    clock = np.concatenate([[0.0], np.cumsum(step / mean)])
    duration = float(clock[-1])
    count = max(2, int(math.ceil(duration * fps)))
    times = np.linspace(0.0, duration, count + 1)
    positions = spline(np.interp(times, clock, s))
    # The two passes leave out how a bend adds to a joint's acceleration while the speed changes. What is left over is taken out by running
    # the whole curve a little slower: k times the time is 1/k the speed and 1/k2 the acceleration, so the limits then hold everywhere.
    slower = 1.0
    for _ in range(4):
        seen_speed, seen_acceleration = peaks(times, positions)
        more = max(float(np.max(seen_speed / speed)), math.sqrt(float(np.max(seen_acceleration / acceleration))))
        if more <= 1.0:
            break
        slower *= more * 1.005
        count = max(2, int(math.ceil(duration * slower * fps)))
        times = np.linspace(0.0, duration * slower, count + 1)
        positions = spline(np.interp(times / slower, clock, s))
    return {'times': times, 'positions': positions, 'duration': duration * slower}


def peaks(times, positions) -> tuple[np.ndarray, np.ndarray]:
    """The largest speed and acceleration of each joint in a sampled trajectory."""
    if len(times) < 3:
        return np.zeros(positions.shape[1]), np.zeros(positions.shape[1])
    velocity = np.gradient(positions, times, axis=0)
    acceleration = np.gradient(velocity, times, axis=0)
    return np.max(np.abs(velocity), axis=0), np.max(np.abs(acceleration), axis=0)


def time_path(robot: Robot, waypoints: list, arm: str | None = None, limits: dict | None = None, speed: float = 1.0, mode: str = 'stops', fps: int = FPS) -> dict:
    """Time a path of joint poses ([{joint: value}, ...]). Returns {duration, frames: [[t, {joint: value}]...], peaks: [{joint, speed, acceleration, ...}], mode}."""
    chosen = robot.arm(arm)
    names = chosen['joints']
    if not isinstance(waypoints, list) or len(waypoints) < 2:
        raise ValueError('A path is a list of at least two poses, each {joint: value}')
    if mode not in ('stops', 'smooth'):
        raise ValueError("mode is 'stops' (rest at each pose) or 'smooth' (one curve through the poses)")
    if not 5 <= int(fps) <= 500:
        raise ValueError('fps is the number of samples a second, from 5 to 500')
    at, points = {}, []
    for pose in waypoints:
        at = {**at, **(pose or {})}
        points.append(robot.vector(names, at))
    top_speed, top_acceleration = joint_limits(robot, names, limits, speed)
    made = (smooth if mode == 'smooth' else stops)(points, top_speed, top_acceleration, int(fps))
    seen_speed, seen_acceleration = peaks(made['times'], made['positions'])
    rows = []
    for n, name in enumerate(names):
        row = robot.joints[name]
        back = (180.0 / math.pi if row['kind'] == 'revolute' else 1.0) / abs(row['ratio'])
        rows.append({'joint': name, 'unit': 'deg/s' if row['kind'] == 'revolute' else 'm/s', 'speed': round(float(seen_speed[n]) * back, 4), 'speed_limit': round(float(top_speed[n]) * back, 4),
                     'acceleration': round(float(seen_acceleration[n]) * back, 3), 'acceleration_limit': round(float(top_acceleration[n]) * back, 3)})
    frames = [[round(float(t), 4), robot.values_of(names, q)] for t, q in zip(made['times'], made['positions'])]
    return {'arm': chosen['name'], 'joints': names, 'mode': mode, 'duration': round(float(made['duration']), 4), 'frames': frames, 'peaks': rows,
            **({'moves': [round(float(v), 4) for v in made['moves']]} if 'moves' in made else {})}


def at_time(frames: list, time: float) -> dict:
    """The joint values of a sampled trajectory at a time (between samples: straight between the two around it)."""
    if not frames:
        return {}
    if time <= frames[0][0]:
        return dict(frames[0][1])
    if time >= frames[-1][0]:
        return dict(frames[-1][1])
    low, high = 0, len(frames) - 1
    while high - low > 1:
        mid = (low + high) // 2
        if frames[mid][0] <= time:
            low = mid
        else:
            high = mid
    (ta, a), (tb, b) = frames[low], frames[high]
    k = (time - ta) / (tb - ta or 1.0)
    return {name: a[name] + (b[name] - a[name]) * k for name in a}
