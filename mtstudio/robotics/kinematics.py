"""Forward and inverse kinematics of a robot (`mtstudio/robotics/model.py`), and how well a pose can move.

- forward: where the tool is for a set of joint values, with every body's pose for the 3D view;
- solve: joint values that put the tool at a target point, and (when asked) pointing a given way or at a full orientation. Damped least squares
  on MuJoCo's Jacobian, inside the joints' stops, started from the pose given and then from other poses spread over the joints' ranges, so one
  local dead end does not decide the answer. A redundant arm (seven joints) stays near the start pose where the target leaves it free;
- dexterity: the singular values of the Jacobian at a pose. Near a singularity the tool cannot move along some direction (or turn about one)
  however fast the joints turn; the answer names that direction.

Positions are metres in the model's frame. Joint values in and out are the model's own (degrees, metres).
"""
from __future__ import annotations

import json
import math

import numpy as np

from mtstudio.robotics.model import Robot, matrix_rpy, rpy_matrix

POSITION_TOLERANCE = 1e-4          # m
ANGLE_TOLERANCE = math.radians(0.1)
MAX_ITERATIONS = 200
MAX_TURN = 0.35                    # rad (or 0.05 m for a slide) a joint may change in one step
SINGULAR = 0.02                    # smallest over largest singular value below this: the pose is near a singularity
RESTARTS = 16


def touch_at(robot: Robot, arm, position):
    """What the hand may touch for a target at `position`: the scene things the point lies in or on. (things, contact pairs) for `solve`."""
    from mtstudio.robotics.model import things_at
    things = things_at(robot.scene, position)
    return things, (robot.grip_pairs(arm, things) if things else None)


def body_poses(robot: Robot, data) -> list:
    """[[qw, qx, qy, qz, x, y, z] per moving body], as Motion's samples are: the 3D view moves the drawn parts by these."""
    out = []
    for body in robot.bodies:
        if body.get('fixed'):
            continue
        bid = robot.model.body(body['name']).id
        out.append([round(float(v), 6) for v in (*data.xquat[bid], *data.xpos[bid])])
    return out


def moving_bodies(robot: Robot) -> list:
    return [{'name': body['name'], 'parts': list(body['parts'])} for body in robot.bodies if not body.get('fixed')]


def _outside(robot: Robot, names, q) -> list:
    low, high = robot.limits(names)
    out = []
    for name, value, lo, hi in zip(names, q, low, high):
        row = robot.joints[name]
        if (row['q_lower'] is not None and value < lo - 1e-9) or (row['q_upper'] is not None and value > hi + 1e-9):
            out.append(name)
    return out


def forward(robot: Robot, values: dict | None = None, arm: str | None = None, tcp: dict | None = None, check: bool = True) -> dict:
    """The tool of `arm` for these joint values (joints not named stay at the reference pose)."""
    chosen = robot.arm(arm)
    data = robot.data()
    q = robot.to_q(values or {})
    robot.pose(data, q)
    position, rotation = robot.tool_frame(data, chosen, tcp)
    names = robot.order
    full = np.asarray([q.get(name, 0.0) for name in names], float)
    answer = {'arm': chosen['name'], 'position': [round(float(v), 6) for v in position], 'rpy': matrix_rpy(rotation),
              'approach': [round(float(v), 6) for v in rotation[:, 2]], 'rotation': [[round(float(v), 8) for v in row] for row in rotation],
              'values': robot.to_values({name: q.get(name, 0.0) for name in names}), 'outside_limits': _outside(robot, names, full),
              'poses': body_poses(robot, data), 'bodies': moving_bodies(robot)}
    if check:
        answer['collisions'] = [{k: row[k] for k in ('a', 'b', 'depth')} for row in robot.collisions(data)[:12]]
        answer['dexterity'] = dexterity(robot, chosen, data, tcp)
    return answer


def _rotvec(error: np.ndarray) -> np.ndarray:
    """The turn (axis times angle, radians) of a rotation matrix; steady near half a turn."""
    import mujoco
    quat = np.zeros(4)
    mujoco.mju_mat2Quat(quat, np.ascontiguousarray(error, float).reshape(9))
    if quat[0] < 0:
        quat = -quat
    norm = float(np.linalg.norm(quat[1:]))
    if norm < 1e-12:
        return np.zeros(3)
    return quat[1:] / norm * (2.0 * math.atan2(norm, quat[0]))


def _wanted(orientation) -> tuple[str, np.ndarray] | None:
    """('full', 3 x 3) or ('approach', unit direction) from what a caller gives: {rpy: [deg]}, {matrix: 3 x 3}, {approach: [x, y, z]} or None."""
    if not orientation:
        return None
    if not isinstance(orientation, dict):
        raise ValueError('orientation is {"approach": [x, y, z]}, {"rpy": [roll, pitch, yaw in deg]} or {"matrix": 3 x 3}')
    if orientation.get('matrix') is not None:
        matrix = np.asarray(orientation['matrix'], float)
        if matrix.shape != (3, 3) or abs(float(np.linalg.det(matrix)) - 1.0) > 1e-3:
            raise ValueError('orientation.matrix is a 3 x 3 rotation matrix')
        return 'full', matrix
    if orientation.get('rpy') is not None:
        rpy = _numbers(orientation['rpy'], 3, 'orientation.rpy (roll, pitch, yaw in degrees)')
        return 'full', rpy_matrix(rpy)
    if orientation.get('approach') is not None:
        direction = np.asarray(_numbers(orientation['approach'], 3, 'orientation.approach (a direction x, y, z)'), float)
        length = float(np.linalg.norm(direction))
        if length < 1e-9:
            raise ValueError('orientation.approach is a direction: it cannot be 0, 0, 0')
        return 'approach', direction / length
    raise ValueError('orientation is {"approach": [x, y, z]}, {"rpy": [roll, pitch, yaw in deg]} or {"matrix": 3 x 3}')


def _numbers(value, count, what) -> list:
    if not isinstance(value, (list, tuple)) or len(value) != count or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in value):
        raise ValueError(f'{what} is {count} numbers (got {value!r})')
    return [float(v) for v in value]


def _error(robot, chosen, data, tcp, target, wanted):
    """(error vector, Jacobian, position miss in m, angle miss in rad) of the tool against the target."""
    position, rotation = robot.tool_frame(data, chosen, tcp)
    jp, jr = robot.jacobian(data, chosen, position)
    miss = target - position
    if wanted is None:
        return miss, jp, float(np.linalg.norm(miss)), 0.0
    kind, goal = wanted
    if kind == 'full':
        turn = _rotvec(goal @ rotation.T)
        return np.concatenate([miss, turn]), np.vstack([jp, jr]), float(np.linalg.norm(miss)), float(np.linalg.norm(turn))
    z = rotation[:, 2]
    cross = np.cross(z, goal)
    sine, cosine = float(np.linalg.norm(cross)), float(z @ goal)
    if sine < 1e-9:
        axis = np.zeros(3) if cosine > 0 else rotation[:, 0]      # pointing the wrong way round: turn about the tool's x
    else:
        axis = cross / sine
    turn = axis * math.atan2(sine, cosine)
    free = np.eye(3) - np.outer(z, z)      # turning about the tool's own axis is left free
    return np.concatenate([miss, turn]), np.vstack([jp, free @ jr]), float(np.linalg.norm(miss)), float(np.linalg.norm(turn))


def _descend(robot, chosen, data, start, target, wanted, tcp, low, high, steps, tolerance, angle_tolerance, weight, home):
    """Damped least squares from one start: every step taken brings the tool nearer, or the damping grows until none does.
    Returns (score, joint values, miss in m, angle off in rad, steps taken)."""
    names = chosen['joints']
    slide = np.asarray([robot.joints[name]['kind'] == 'slider' for name in names])
    cap = np.where(slide, 0.05, MAX_TURN)
    q = np.clip(np.asarray(start, float), low, high)
    robot.pose(data, dict(zip(names, q)))
    error, jac, miss, angle = _error(robot, chosen, data, tcp, target, wanted)
    score, damping, taken = miss + weight * angle, 1e-3, 0
    for taken in range(1, steps + 1):
        if miss <= tolerance and angle <= angle_tolerance:
            break
        scaled, jscaled = error.copy(), jac.copy()
        if len(error) > 3:
            scaled[3:] *= weight
            jscaled[3:] *= weight
        gram = jscaled @ jscaled.T
        step = jscaled.T @ np.linalg.solve(gram + (damping ** 2) * np.eye(len(scaled)), scaled)
        if len(names) > len(scaled):      # a redundant arm: use the freedom left over to stay near the start pose
            pinv = jscaled.T @ np.linalg.solve(gram + 1e-6 * np.eye(len(scaled)), np.eye(len(scaled)))
            step = step + (np.eye(len(names)) - pinv @ jscaled) @ (0.1 * (home - q))
        over = float(np.max(np.abs(step) / cap))
        if over > 1.0:
            step = step / over
        moved = np.clip(q + step, low, high)
        robot.pose(data, dict(zip(names, moved)))
        error_after, jac_after, miss_after, angle_after = _error(robot, chosen, data, tcp, target, wanted)
        after = miss_after + weight * angle_after
        if after < score:
            q, error, jac, miss, angle, score = moved, error_after, jac_after, miss_after, angle_after, after
            damping = max(damping * 0.5, 1e-5)
        else:
            damping *= 4.0
            if damping > 50.0:      # no step of any size helps from here
                break
    return score, q, miss, angle, taken


def solve(robot: Robot, target, arm: str | None = None, orientation: dict | None = None, start: dict | None = None, tcp: dict | None = None,
          tolerance: float = POSITION_TOLERANCE, angle_tolerance: float = ANGLE_TOLERANCE, restarts: int = RESTARTS, seed: int = 0,
          avoid_collisions: bool = False, touch=None) -> dict:
    """Joint values that put the tool of `arm` at `target` ([x, y, z] in metres, the model's frame).

    orientation: None (the point only), {approach: [x, y, z]} (the tool's axis points that way, free to turn about it), or {rpy} / {matrix} (all of it).
    start: the joint values to start from (and to stay near); the reference pose when left out. Joints outside the arm keep their start values.
    touch: contact pairs that are not collisions here (`Robot.grip_pairs`: the hand on the thing the target is on).
    Returns {reached, values, position_error, angle_error, ...}; when the target cannot be reached the nearest pose found is given, with why."""
    chosen = robot.arm(arm)
    target = np.asarray(_numbers(target, 3, 'target (x, y, z in metres)'), float)
    wanted = _wanted(orientation)
    if not 0 < tolerance <= 0.1:
        raise ValueError('tolerance is a length in metres, above 0 and at most 0.1')
    names = chosen['joints']
    low, high = robot.limits(names)
    started = robot.to_q(start or {})
    home = np.clip(np.asarray([started.get(name, 0.0) for name in names], float), low, high)
    others = {name: value for name, value in started.items() if name not in names}
    data = robot.data()
    robot.pose(data, others)
    reach = float(np.linalg.norm(high - low)) or 1.0
    weight = _length(robot, chosen)      # one radian of tool turn counts as this many metres of miss
    rng = np.random.default_rng(seed)
    tries, best, clash = 0, None, None
    for attempt in range(max(1, int(restarts))):
        guess = home if attempt == 0 else (home + rng.normal(0.0, 0.5, len(names)) if attempt < 4 else rng.uniform(low, high))
        found = _descend(robot, chosen, data, guess, target, wanted, tcp, low, high, MAX_ITERATIONS, tolerance, angle_tolerance, weight, home)
        tries += 1
        ok = found[2] <= tolerance and found[3] <= angle_tolerance
        if ok and avoid_collisions:
            robot.pose(data, dict(zip(names, found[1])))
            hits = robot.collisions(data, allowed=touch)
            if hits:
                clash = hits[0]
                continue
        rank = (0 if ok else 1, found[0] if not ok else float(np.linalg.norm(found[1] - home)) / reach)
        if best is None or rank < best[0]:
            best = (rank, found, ok)
        if ok:
            break
    if clash is not None and (best is None or not best[2]):      # the target is reached, but only by poses that run into something
        return {'reached': False, 'arm': chosen['name'], 'why': f"Every pose found that reaches the target runs {clash['a']} into {clash['b']}.", 'tries': tries,
                'blocked_by': [clash['a'], clash['b']]}
    _, (score, q, miss, angle, iterations), ok = best
    robot.pose(data, {**others, **dict(zip(names, q))})
    position, rotation = robot.tool_frame(data, chosen, tcp)
    answer = {'reached': bool(ok), 'arm': chosen['name'], 'values': robot.values_of(names, q), 'position': [round(float(v), 6) for v in position],
              'rpy': matrix_rpy(rotation), 'approach': [round(float(v), 6) for v in rotation[:, 2]], 'position_error': round(miss, 7),
              'angle_error_deg': round(math.degrees(angle), 5), 'tries': tries, 'iterations': int(iterations),
              'poses': body_poses(robot, data), 'bodies': moving_bodies(robot), 'dexterity': dexterity(robot, chosen, data, tcp),
              'collisions': [{k: row[k] for k in ('a', 'b', 'depth')} for row in robot.collisions(data, allowed=touch)[:12]]}
    if not ok:
        answer['why'] = _why_not(robot, chosen, data, q, low, high, target, miss, angle, tolerance, wanted, tcp)
    return answer


def _length(robot: Robot, chosen) -> float:
    """A length that stands for the arm's size (its joints' spread), to weigh a turn of the tool against a miss in position."""
    points = np.asarray([robot.joints[name]['pos'] for name in chosen['joints']] + [chosen['tool']['point']], float)
    size = float(np.linalg.norm(points.max(axis=0) - points.min(axis=0)))
    return min(max(size * 0.25, 0.02), 1.0)


def _why_not(robot, chosen, data, q, low, high, target, miss, angle, tolerance, wanted, tcp=None) -> str:
    names = chosen['joints']
    at_stop = [name for name, value, lo, hi in zip(names, q, low, high)
               if (robot.joints[name]['q_lower'] is not None and value <= lo + 1e-6) or (robot.joints[name]['q_upper'] is not None and value >= hi - 1e-6)]
    far = float(np.linalg.norm(target - arm_centre(robot, chosen)))
    span = max_reach(robot, chosen, tcp)
    if far > span * 1.001 and miss > tolerance:
        return f'The target is {far * 1000:.0f} mm from the arm\'s centre and the tool reaches {span * 1000:.0f} mm from it: out of reach by {(far - span) * 1000:.0f} mm.'
    if at_stop:
        return f"Nearest pose is {miss * 1000:.1f} mm away with {', '.join(at_stop)} at {'its stop' if len(at_stop) == 1 else 'their stops'}."
    if wanted is not None and miss <= tolerance:
        return f'The point is reached, but the tool is {math.degrees(angle):.1f} deg off the direction asked for: this arm cannot point that way there.'
    return f'Nearest pose found is {miss * 1000:.1f} mm away.'


def arm_centre(robot: Robot, chosen) -> np.ndarray:
    """A point that stays put while the arm moves, to measure reach from: on the first joint's axis, level with the second joint (the
    shoulder of a six-axis arm). A first joint that slides has no such point: its own position stands in."""
    first = robot.joints[chosen['joints'][0]]
    centre = np.asarray(first['pos'], float)
    if first['kind'] == 'revolute' and len(chosen['joints']) > 1:
        axis = np.asarray(first['axis'], float)
        centre = centre + axis * float((np.asarray(robot.joints[chosen['joints'][1]]['pos'], float) - centre) @ axis)
    return centre


def max_reach(robot: Robot, chosen, tcp=None) -> float:
    """How far the tool can be from the arm's centre: the furthest of many random poses, then walked uphill to the true maximum. Kept per arm."""
    key = (chosen['name'], json.dumps(tcp, sort_keys=True) if tcp else '')
    held = getattr(robot, '_reach', None)
    if held is None:
        held = robot._reach = {}
    if key in held:
        return held[key]
    names = chosen['joints']
    low, high = robot.limits(names)
    centre = arm_centre(robot, chosen)
    data = robot.data()
    rng = np.random.default_rng(11)

    def far(q):
        robot.set_vector(data, names, q)
        position, _ = robot.tool_frame(data, chosen, tcp)
        return float(np.linalg.norm(position - centre)), position

    best_q, best = np.zeros(len(names)), far(np.clip(np.zeros(len(names)), low, high))[0]
    for _ in range(600):
        q = rng.uniform(low, high)
        distance = far(q)[0]
        if distance > best:
            best, best_q = distance, q
    step = 0.2
    for _ in range(80):      # uphill: move the joints the way that takes the tool further out
        distance, position = far(best_q)
        jp, _ = robot.jacobian(data, chosen, position)
        gradient = jp.T @ ((position - centre) / max(distance, 1e-9))
        norm = float(np.linalg.norm(gradient))
        if norm < 1e-7:
            break
        trial = np.clip(best_q + step * gradient / norm, low, high)
        gained = far(trial)[0]
        if gained > best + 1e-7:
            best, best_q = gained, trial
        else:
            step *= 0.5
            if step < 1e-4:
                break
    held[key] = best
    return best


def dexterity(robot: Robot, chosen, data, tcp=None) -> dict:
    """How freely the tool moves from the pose `data` holds. `condition` is the smallest over the largest singular value of the Jacobian
    (0 is a singularity, 1 moves equally well every way); `manipulability` is Yoshikawa's measure for the tool point (m^3 per rad^3 for three
    turning joints). Near a singularity `lost` says what the tool cannot do there."""
    position, _ = robot.tool_frame(data, chosen, tcp)
    jp, jr = robot.jacobian(data, chosen, position)
    joints = len(chosen['joints'])
    length = _length(robot, chosen)
    task = np.vstack([jp, jr * length]) if joints >= 6 else jp      # with fewer than six joints only the point's motion is judged
    rows = min(task.shape)
    u, s, _ = np.linalg.svd(task)
    condition = float(s[rows - 1] / s[0]) if s[0] > 1e-12 else 0.0
    sp = np.linalg.svd(jp, compute_uv=False)
    manipulability = float(np.prod(sp[:min(jp.shape)])) if min(jp.shape) == 3 else 0.0
    out = {'condition': round(condition, 5), 'manipulability': round(manipulability, 8), 'singular': bool(condition < SINGULAR)}
    if joints < 3:
        out['note'] = f'With {joints} joint{"s" if joints != 1 else ""} the tool point cannot move every way in space; the measure is of the directions it has.'
        s_have = s[s > 1e-9]
        out['condition'] = round(float(s_have[-1] / s_have[0]), 5) if len(s_have) else 0.0
        out['singular'] = False
    elif out['singular']:
        worst = u[:, rows - 1]
        if joints >= 6 and float(np.linalg.norm(worst[3:])) > float(np.linalg.norm(worst[:3])):
            axis = worst[3:] / np.linalg.norm(worst[3:])
            out['lost'] = 'the tool cannot turn about ' + _direction(axis)
        else:
            axis = worst[:3] / np.linalg.norm(worst[:3])
            out['lost'] = 'the tool point cannot move along ' + _direction(axis)
    return out


def _direction(axis) -> str:
    names = ('X', 'Y', 'Z')
    index = int(np.argmax(np.abs(axis)))
    if abs(axis[index]) > 0.97:
        return names[index]
    return '(' + ', '.join(f'{v:.2f}' for v in axis) + ')'
