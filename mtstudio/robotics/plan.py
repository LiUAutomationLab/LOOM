"""Collision-free motion of a robot arm between two poses, and straight-line moves of its tool.

- path: joint values that take the arm from a start to a goal without running into itself, the scene or what it holds. The straight move
  in joint space is tried first; when something is in the way, a bidirectional tree search (RRT-Connect, Kuffner and LaValle 2000) finds a
  way round and the path is then shortened by cutting corners that are clear. Sampling is random but seeded: the same question gives the
  same path;
- linear: the tool moved along a straight line to a target, its direction turning evenly, solved step by step from the last answer. It says
  where the line cannot be followed: out of reach, through a singularity (the joints would have to jump), or into something.

Every pose on a path is checked by the robot's convex pieces (`model.Robot.collides`), at steps of at most STEP of joint travel. A clearance
keeps the path that far from everything.
"""
from __future__ import annotations

import math
import time

import numpy as np

from mtstudio.robotics import kinematics
from mtstudio.robotics.model import Robot

STEP = math.radians(2.0)      # rad of joint travel (or 4 mm of slide) between collision checks along a move
SLIDE_STEP = 0.004
EXTEND = 0.35                 # rad a tree grows per step
ITERATIONS = 4000
SHORTCUTS = 150
TIME_LIMIT = 20.0             # s
JUMP = math.radians(25.0)     # a joint turning more than this between two steps of a straight tool move has flipped: a singularity


def _stopped(stop):
    if stop is not None and stop.is_set():
        raise InterruptedError('Stopped')


class _Checker:
    """Collision checks of one arm's poses, the other joints held where they start."""

    def __init__(self, robot: Robot, chosen, others: dict, clearance: float = 0.0):
        self.robot, self.names, self.clearance = robot, chosen['joints'], max(0.0, float(clearance or 0.0))
        self.data = robot.data()
        robot.pose(self.data, others)
        slide = np.asarray([robot.joints[name]['kind'] == 'slider' for name in self.names])
        self.scale = np.where(slide, STEP / SLIDE_STEP, 1.0)      # a slide's travel counted as turn, so one step size serves both
        self.checks = 0

    def free(self, q) -> bool:
        self.checks += 1
        self.robot.set_vector(self.data, self.names, q)
        if self.clearance > 0:
            return not self.robot.collisions(self.data, self.clearance)
        return not self.robot.collides(self.data)

    def hits(self, q) -> list:
        self.robot.set_vector(self.data, self.names, q)
        return self.robot.collisions(self.data, self.clearance)

    def distance(self, a, b) -> float:
        return float(np.linalg.norm((np.asarray(b) - np.asarray(a)) * self.scale))

    def edge(self, a, b) -> bool:
        """Whether the straight move from a to b is clear (b itself included, a taken as checked)."""
        steps = max(1, int(math.ceil(float(np.max(np.abs((b - a) * self.scale))) / STEP)))
        for k in range(1, steps + 1):      # the far end first would be quicker to fail; in order keeps the first hit the nearest
            if not self.free(a + (b - a) * (k / steps)):
                return False
        return True

    def first_hit(self, a, b):
        steps = max(1, int(math.ceil(float(np.max(np.abs((b - a) * self.scale))) / STEP)))
        for k in range(0, steps + 1):
            q = a + (b - a) * (k / steps)
            hits = self.hits(q)
            if hits:
                return k / steps, hits
        return None


def _grow(tree, parents, checker, toward, low, high):
    """Extend the tree one step toward a pose: (state, index), state 'reached' | 'advanced' | 'trapped'."""
    nodes = np.asarray(tree)
    near = int(np.argmin(np.linalg.norm((nodes - toward) * checker.scale, axis=1)))
    gap = checker.distance(nodes[near], toward)
    new = toward if gap <= EXTEND else nodes[near] + (toward - nodes[near]) * (EXTEND / gap)
    new = np.clip(new, low, high)
    if not checker.edge(nodes[near], new):
        return 'trapped', near
    tree.append(new)
    parents.append(near)
    return ('reached' if gap <= EXTEND else 'advanced'), len(tree) - 1


def _trace(tree, parents, index) -> list:
    out = []
    while index is not None:
        out.append(tree[index])
        index = parents[index]
    return out[::-1]


def _shorten(path, checker, rng, tries=SHORTCUTS) -> list:
    """Cut corners: join two points of the path by a straight move wherever that move is clear."""
    path = [np.asarray(p, float) for p in path]
    for _ in range(tries):
        if len(path) <= 2:
            break
        i, j = sorted(rng.choice(len(path), 2, replace=False).tolist())
        if j - i < 2:
            continue
        if checker.edge(path[i], path[j]):
            path[i + 1:j] = []
    return path


def _goal(robot, chosen, goal, start_values, tcp, clearance, seed) -> tuple[np.ndarray, dict]:
    """The goal as joint values: given outright, or solved from a tool target (clear of collisions)."""
    names = chosen['joints']
    if goal.get('values') is not None:
        if not isinstance(goal['values'], dict):
            raise ValueError('goal.values is {joint: number}')
        merged = {**start_values, **goal['values']}
        return robot.vector(names, merged), {}
    from mtstudio.robotics.reach import check_target, orientation_of
    target = check_target(goal)
    found = kinematics.solve(robot, target['position'], arm=chosen['name'], orientation=orientation_of(target), start=start_values, tcp=tcp,
                             avoid_collisions=True, seed=seed)
    if not found['reached']:
        raise ValueError('The goal cannot be reached: ' + (found.get('why') or 'no pose puts the tool there'))
    return robot.vector(names, found['values']), found


def path(robot: Robot, start: dict | None, goal: dict, arm: str | None = None, tcp: dict | None = None, clearance: float = 0.0, seed: int = 0,
         iterations: int = ITERATIONS, time_limit: float = TIME_LIMIT, stop=None, progress=None) -> dict:
    """A collision-free path for `arm` from `start` ({joint: value}; the reference pose when empty) to `goal` ({values: {...}} or a tool target
    {position, rpy | approach}). Returns {found, waypoints: [{joint: value}], length_deg, direct, checks, seconds, why?}."""
    chosen = robot.arm(arm)
    if not isinstance(goal, dict):
        raise ValueError('goal is {"values": {joint: number}} or {"position": [x, y, z], "rpy" or "approach"}')
    names = chosen['joints']
    low, high = robot.limits(names)
    start_values = dict(start or {})
    q_start = robot.vector(names, start_values)
    others = {name: value for name, value in robot.to_q(start_values).items() if name not in names}
    checker = _Checker(robot, chosen, others, clearance)
    began = time.time()
    outside = [name for name, v, lo, hi in zip(names, q_start, low, high) if v < lo - 1e-9 or v > hi + 1e-9]
    if outside:
        raise ValueError(f"The start has {', '.join(outside)} outside {'its' if len(outside) == 1 else 'their'} stops")
    hits = checker.hits(q_start)
    if hits:
        raise ValueError(f"The start pose is not clear: {hits[0]['a']} {'runs into' if hits[0]['depth'] > 0 else 'is too near'} {hits[0]['b']}")
    q_goal, solved = _goal(robot, chosen, goal, start_values, tcp, clearance, seed)
    outside = [name for name, v, lo, hi in zip(names, q_goal, low, high) if v < lo - 1e-9 or v > hi + 1e-9]
    if outside:
        raise ValueError(f"The goal has {', '.join(outside)} outside {'its' if len(outside) == 1 else 'their'} stops")
    hits = checker.hits(q_goal)
    if hits:
        raise ValueError(f"The goal pose is not clear: {hits[0]['a']} {'runs into' if hits[0]['depth'] > 0 else 'is too near'} {hits[0]['b']}")

    def answer(points, direct, why=None):
        degrees = sum(float(np.linalg.norm(np.degrees(b - a))) for a, b in zip(points, points[1:]))
        out = {'found': why is None, 'arm': chosen['name'], 'joints': names, 'waypoints': [robot.values_of(names, p) for p in points], 'direct': direct,
               'length_deg': round(degrees, 2), 'checks': checker.checks, 'seconds': round(time.time() - began, 2), 'clearance': checker.clearance}
        if why:
            out['why'] = why
        if solved:
            out['goal_values'] = solved['values']
        return out

    if checker.edge(q_start, q_goal):
        return answer([q_start, q_goal], True)
    blocked = checker.first_hit(q_start, q_goal)
    rng = np.random.default_rng(seed)
    trees = ([q_start], [None]), ([q_goal], [None])
    for n in range(int(iterations)):
        if n % 25 == 0:
            _stopped(stop)
            if time.time() - began > time_limit:
                break
            if progress and n % 100 == 0:
                progress(f'searching for a way round: {len(trees[0][0]) + len(trees[1][0])} poses tried')
        (tree_a, parents_a), (tree_b, parents_b) = trees if n % 2 == 0 else trees[::-1]
        sample = rng.uniform(low, high)
        state, index = _grow(tree_a, parents_a, checker, sample, low, high)
        if state == 'trapped':
            continue
        new = tree_a[index]
        while True:      # connect: the other tree grows toward the new pose until it gets there or is stopped
            state_b, index_b = _grow(tree_b, parents_b, checker, new, low, high)
            if state_b != 'advanced':
                break
        if state_b == 'reached':
            one, two = _trace(tree_a, parents_a, index), _trace(tree_b, parents_b, index_b)
            joined = one + two[::-1][1:]
            if n % 2 == 1:
                joined = joined[::-1]
            return answer(_shorten(joined, checker, rng), False)
    why = 'No way round was found'
    if blocked:
        why += f": the straight move runs {blocked[1][0]['a']} into {blocked[1][0]['b']} {blocked[0] * 100:.0f} % of the way, and the search gave up after {checker.checks} checks"
    return answer([q_start], False, why + '. The goal may be walled in; try a smaller clearance or another goal pose.')


def linear(robot: Robot, start: dict | None, target: dict, arm: str | None = None, tcp: dict | None = None, step: float = 0.01, clearance: float = 0.0,
           stop=None) -> dict:
    """Move the tool of `arm` in a straight line from where `start` puts it to `target` ({position, rpy | approach | neither: keep the
    direction it has}). Returns {found, waypoints, length, reached_share, why?}: the joint values every `step` metres of the line."""
    from mtstudio.robotics.reach import check_target
    chosen = robot.arm(arm)
    names = chosen['joints']
    wanted = check_target(target)
    if 'position' not in wanted:
        raise ValueError('A straight move needs a tool target: {"position": [x, y, z]}')
    if not 0.0005 <= float(step) <= 0.2:
        raise ValueError('step is a length in metres from 0.0005 to 0.2')
    start_values = dict(start or {})
    data = robot.data()
    robot.pose(data, robot.to_q(start_values))
    p0, r0 = robot.tool_frame(data, chosen, tcp)
    p1 = np.asarray(wanted['position'], float)
    if wanted.get('rpy') is not None:
        from mtstudio.robotics.model import rpy_matrix
        r1 = rpy_matrix(wanted['rpy'])
    elif wanted.get('approach') is not None:
        z = np.asarray(wanted['approach'], float)
        z = z / np.linalg.norm(z)
        turn = kinematics._rotvec(_between(r0[:, 2], z))
        r1 = _rotation(turn) @ r0
    else:
        r1 = r0
    turn = kinematics._rotvec(r1 @ r0.T)
    length = float(np.linalg.norm(p1 - p0))
    steps = max(1, int(math.ceil(max(length / float(step), float(np.linalg.norm(turn)) / math.radians(2.0)))))
    others = {name: value for name, value in robot.to_q(start_values).items() if name not in names}
    checker = _Checker(robot, chosen, others, clearance)
    at = start_values
    q_last = robot.vector(names, start_values)
    points, why = [q_last], None
    for k in range(1, steps + 1):
        if k % 20 == 0:
            _stopped(stop)
        share = k / steps
        position = p0 + (p1 - p0) * share
        rotation = _rotation(turn * share) @ r0
        found = kinematics.solve(robot, position.tolist(), arm=chosen['name'], orientation={'matrix': rotation.tolist()}, start=at, tcp=tcp, restarts=1)
        if not found['reached']:
            robot.pose(data, robot.to_q(at))
            stretched = kinematics.dexterity(robot, chosen, data, tcp)
            reason = found.get('why') or 'no pose keeps the tool on it'
            if 'out of reach' not in reason and stretched['condition'] < 0.05:
                reason = 'the arm is at full stretch or folded up there (near a singularity) and cannot keep the tool on the line and pointing this way'
            why = f"The line cannot be followed past {(k - 1) / steps * 100:.0f} % of the way: {(reason[0].lower() + reason[1:]).rstrip('.')}."
            break
        q = robot.vector(names, found['values'])
        jump = float(np.max(np.abs((q - q_last) * (checker.scale / checker.scale.max()))))
        if jump > JUMP:
            worst = names[int(np.argmax(np.abs(q - q_last)))]
            why = (f'The line passes a singularity {share * 100:.0f} % of the way: {worst} would have to turn {math.degrees(jump):.0f} deg in one step. '
                   'Move the line, turn the tool, or make this a joint move.')
            break
        hits = checker.hits(q)
        if hits:
            why = f"{hits[0]['a']} {'runs into' if hits[0]['depth'] > 0 else 'comes too near'} {hits[0]['b']} {share * 100:.0f} % of the way."
            break
        points.append(q)
        q_last, at = q, {**start_values, **found['values']}
    done = (len(points) - 1) / steps
    out = {'found': why is None, 'arm': chosen['name'], 'joints': names, 'waypoints': [robot.values_of(names, p) for p in points], 'length': round(length, 5),
           'turn_deg': round(math.degrees(float(np.linalg.norm(turn))), 3), 'steps': steps, 'reached_share': round(done, 4),
           'from': [round(float(v), 5) for v in p0], 'to': [round(float(v), 5) for v in p1]}
    if why:
        out['why'] = why
    return out


def _rotation(rotvec) -> np.ndarray:
    """The rotation matrix of a turn given as axis times angle (Rodrigues)."""
    angle = float(np.linalg.norm(rotvec))
    if angle < 1e-12:
        return np.eye(3)
    x, y, z = np.asarray(rotvec, float) / angle
    k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + math.sin(angle) * k + (1 - math.cos(angle)) * (k @ k)


def _between(a, b) -> np.ndarray:
    """The smallest rotation that turns direction a onto direction b."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    cross = np.cross(a, b)
    sine, cosine = float(np.linalg.norm(cross)), float(a @ b)
    if sine < 1e-12:
        if cosine > 0:
            return np.eye(3)
        side = np.cross(a, [1.0, 0, 0])
        if np.linalg.norm(side) < 0.1:
            side = np.cross(a, [0, 1.0, 0])
        return _rotation(side / np.linalg.norm(side) * math.pi)
    return _rotation(cross / sine * math.atan2(sine, cosine))
