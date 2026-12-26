"""Robot programs, written and run offline: moves between poses and targets, the gripper, things picked up and put down, waits and signals.

A program is a list of steps kept in the model's station (`station.py`):

    {"do": "move", "kind": "joint" | "linear" | "around", "to": "<pose or target name>" or a target, "speed": ..., "blend": ...}
    {"do": "gripper", "state": "open" | "close"}      {"do": "attach", "object": "crate"}      {"do": "detach", "object": "crate"}
    {"do": "wait", "seconds": 0.5}      {"do": "output", "name": "DO1", "value": true}      {"do": "comment", "text": "..."}

- a joint move turns every joint straight to the goal, all arriving together (the fastest way, the tool's path is a curve);
- a linear move takes the tool along a straight line;
- a move "around" searches for a collision-free way when the straight joint move would hit something (`plan.path`).

`run` plays the program in the station's scene without a controller: every move is checked for reach, joint stops, singularities and
collisions (the thing held included), timed inside the joints' speed and acceleration limits, and sampled for playing in 3D. It says how
long a cycle takes and stops at the first step that cannot be done, saying why. The answer is what the post-processors (`posts.py`) write
robot code from. Timing here is the joints' limits, not a vendor's controller: a real cycle differs by what its motion planner does in blends.
The hand may touch the thing it grips on the move just before an attach and on the move just after a detach; everything else it touches stops the run.
"""
from __future__ import annotations

import copy
import math

import numpy as np

from mtstudio.robotics import kinematics, plan, trajectory
from mtstudio.robotics.model import Robot, checked_scene, matrix_quat, matrix_rpy, rpy_matrix

MOVE_KINDS = ('joint', 'linear', 'around')
DO = ('move', 'wait', 'gripper', 'attach', 'detach', 'output', 'comment')
LINEAR_SPEED, LINEAR_ACCELERATION = 0.25, 1.2      # m/s, m/s2: what a linear move uses when it gives none
GRIPPER_SECONDS = 0.5
FPS = 25
STEPS_LIMIT = 400


def _stopped(stop):
    if stop is not None and stop.is_set():
        raise InterruptedError('Stopped')


def _number(value, what, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f'{what} is a number from {low} to {high} (got {value!r})')
    return float(value)


def check_program(program: dict, station: dict | None = None, robot: Robot | None = None) -> dict:
    """A program as it is saved and run; a ValueError names the step and what is wrong with it."""
    from mtstudio.robotics.reach import check_target
    if not isinstance(program, dict):
        raise ValueError('A program is {"name", "arm", "steps": [...]}')
    name = str(program.get('name') or '').strip()[:60]
    if not name:
        raise ValueError('A program needs a name')
    steps = program.get('steps') or []
    if not isinstance(steps, list):
        raise ValueError(f'{name}: steps is a list')
    if len(steps) > STEPS_LIMIT:
        raise ValueError(f'{name}: a program has at most {STEPS_LIMIT} steps')
    arm = str(program.get('arm') or '')
    if robot is not None:
        arm = robot.arm(arm or None)['name']
    known = {row['name'] for row in (station or {}).get('poses', [])} | {row['name'] for row in (station or {}).get('targets', [])}
    out = {'name': name, 'arm': arm, 'steps': []}
    if program.get('start'):
        out['start'] = str(program['start'])
        if station is not None and out['start'] not in {row['name'] for row in station.get('poses', [])}:
            raise ValueError(f"{name}: the start pose {out['start']!r} is not one of the saved poses")
    if program.get('speed') is not None:
        out['speed'] = _number(program['speed'], f'{name}: speed (a share of the joints\' top speed)', 0.01, 1.0)
    for n, step in enumerate(steps, start=1):
        where = f'{name}, step {n}'
        if not isinstance(step, dict) or step.get('do') not in DO:
            raise ValueError(f'{where}: "do" is one of {", ".join(DO)}')
        do = step['do']
        row = {'do': do}
        if do == 'move':
            kind = step.get('kind') or 'joint'
            if kind not in MOVE_KINDS:
                raise ValueError(f'{where}: a move\'s kind is one of {", ".join(MOVE_KINDS)}')
            row['kind'] = kind
            to = step.get('to')
            if isinstance(to, str):
                if station is not None and to not in known:
                    raise ValueError(f'{where}: no pose or target called {to!r}')
                row['to'] = to
            elif isinstance(to, dict):
                row['to'] = check_target(to, n - 1)
            else:
                raise ValueError(f'{where}: "to" is the name of a pose or target, or a target {{"position": [x, y, z], ...}}')
            if step.get('speed') is not None:
                row['speed'] = _number(step['speed'], f'{where}: speed (m/s)', 0.001, 5.0) if kind == 'linear' else _number(step['speed'], f'{where}: speed (a share of top speed)', 0.01, 1.0)
            if step.get('blend') is not None:
                row['blend'] = _number(step['blend'], f'{where}: blend (a radius in metres)', 0.0, 1.0)
            if step.get('clearance') is not None:
                row['clearance'] = _number(step['clearance'], f'{where}: clearance (metres)', 0.0, 0.5)
        elif do == 'wait':
            row['seconds'] = _number(step.get('seconds'), f'{where}: seconds', 0.0, 3600.0)
        elif do == 'gripper':
            if step.get('state') not in ('open', 'close'):
                raise ValueError(f'{where}: a gripper step\'s state is "open" or "close"')
            row['state'] = step['state']
            if step.get('seconds') is not None:
                row['seconds'] = _number(step['seconds'], f'{where}: seconds', 0.0, 60.0)
            if step.get('values') is not None:
                if not isinstance(step['values'], dict):
                    raise ValueError(f'{where}: values is {{finger joint: number}}')
                row['values'] = {str(k): float(v) for k, v in step['values'].items()}
        elif do in ('attach', 'detach'):
            row['object'] = str(step.get('object') or '').strip()
            if not row['object']:
                raise ValueError(f'{where}: name the thing in the scene to {do}')
        elif do == 'output':
            row['name'] = str(step.get('name') or '').strip()[:40]
            if not row['name']:
                raise ValueError(f'{where}: an output needs a name (the signal on the controller)')
            row['value'] = bool(step.get('value'))
        else:
            row['text'] = str(step.get('text') or '')[:200]
        out['steps'].append(row)
    return out


def tool_pose(robot: Robot, chosen, data, tcp=None) -> dict:
    position, rotation = robot.tool_frame(data, chosen, tcp)
    turn = kinematics._rotvec(rotation)
    return {'position': [round(float(v), 6) for v in position], 'rpy': matrix_rpy(rotation), 'quat': [round(v, 8) for v in matrix_quat(rotation)],
            'rotvec': [round(float(v), 8) for v in turn], 'rotation': [[round(float(v), 8) for v in row] for row in rotation]}


def _label(step) -> str:
    if step['do'] == 'move':
        to = step['to'] if isinstance(step['to'], str) else step['to'].get('name', 'a target')
        return {'joint': 'Joint move to ', 'linear': 'Straight move to ', 'around': 'Move around to '}[step['kind']] + to
    if step['do'] == 'gripper':
        return 'Open the gripper' if step['state'] == 'open' else 'Close the gripper'
    if step['do'] == 'wait':
        return f"Wait {step['seconds']:g} s"
    if step['do'] in ('attach', 'detach'):
        return ('Take hold of ' if step['do'] == 'attach' else 'Let go of ') + step['object']
    if step['do'] == 'output':
        return f"Set {step['name']} {'on' if step['value'] else 'off'}"
    return step.get('text') or 'Comment'


def _gripper_values(robot: Robot, chosen, step) -> dict:
    """The finger joints' values for open or close: given outright, else the largest value of each finger for open and the smallest for close."""
    if step.get('values'):
        robot.to_q(step['values'])
        return dict(step['values'])
    out = {}
    for name in chosen['gripper']:
        row = robot.joints[name]
        if row['q_lower'] is None or row['q_upper'] is None:
            continue
        ends = (robot.to_values({name: row['q_lower']})[name], robot.to_values({name: row['q_upper']})[name])
        out[name] = max(ends) if step['state'] == 'open' else min(ends)
    return out


def _move_object(scene: dict, name: str, to_attached: bool, robot: Robot, chosen, values: dict, tcp) -> dict:
    """The scene with a thing moved between standing in the cell and held in the tool, keeping where it is right now."""
    scene = copy.deepcopy(scene)
    source, target = ('objects', 'attached') if to_attached else ('attached', 'objects')
    row = next((item for item in scene[source] if item['name'] == name), None)
    if row is None:
        if any(item['name'] == name for item in scene[target]):
            raise ValueError(f"{name} is already {'held' if to_attached else 'put down'}")
        raise ValueError(f'Nothing called {name!r} in the scene. Things: ' + (', '.join(item['name'] for item in scene['objects'] + scene['attached']) or 'none'))
    data = robot.data()
    robot.pose(data, robot.to_q(values))
    # held things sit in the flange frame (the tool point's set-up does not move them)
    position, rotation = robot.tool_frame(data, chosen, {'xyz': [0, 0, 0], 'rpy': [0, 0, 0]})
    scene[source].remove(row)
    row = dict(row)
    turn = rpy_matrix(row['rpy'])
    at = np.asarray(row['at'], float)
    if to_attached:
        row['at'] = [float(v) for v in rotation.T @ (at - position)]
        row['rpy'] = matrix_rpy(rotation.T @ turn)
        row['arm'] = chosen['name']
    else:
        row['at'] = [float(v) for v in position + rotation @ at]
        row['rpy'] = matrix_rpy(rotation @ turn)
        row.pop('arm', None)
    scene[target].append(row)
    return scene


def _resolve(step, station) -> dict:
    """What a move goes to: {'values': {...}} for a pose, or a tool target."""
    from mtstudio.robotics import station as stations
    to = step['to']
    if isinstance(to, dict):
        return to
    found = stations.named(station, to)
    if found is None:
        raise ValueError(f'No pose or target called {to!r}')
    return {'values': found[1]['values'], 'name': to} if found[0] == 'pose' else found[1]


def run(robot: Robot, station: dict, program, start: dict | None = None, fps: int = FPS, stop=None, progress=None) -> dict:
    """Play a program (its name in the station, or the program itself) without a controller. See the module text for what comes back."""
    from mtstudio.robotics.reach import orientation_of
    if isinstance(program, str):
        found = next((row for row in station.get('programs') or [] if row['name'] == program), None)
        if found is None:
            raise ValueError(f'No program called {program!r}. Programs: ' + (', '.join(row['name'] for row in station.get('programs') or []) or 'none yet'))
        program = found
    program = check_program(program, station, robot)
    chosen = robot.arm(program['arm'] or None)
    names = chosen['joints']
    tcp = ((station.get('arms') or {}).get(chosen['name']) or {}).get('tcp')
    limits = station.get('limits') or {}
    scene = checked_scene(station.get('scene'))
    at = dict(start or {})
    if program.get('start') and not start:
        at = dict(next(row['values'] for row in station['poses'] if row['name'] == program['start']))
    at = robot.to_values(robot.to_q(at)) | {name: robot.joints[name]['default'] for name in robot.order if name not in at}
    share = program.get('speed', 1.0)
    clock, frames, rows, events, ok = 0.0, [[0.0, dict(at)]], [], [], True
    moved = {item['name'] for item in scene['attached']}
    let_go = set()      # things put down since the last move: the hand backs off them without that counting as a collision

    def gripping(index):
        """The scene for the move at `index`: the hand may touch what it grips right after this move, and what it has just let go."""
        touch = set(let_go)
        for later in program['steps'][index:]:
            if later['do'] == 'move':
                break
            if later['do'] == 'attach':
                touch.add(later['object'])
        if not touch:
            return scene
        return {**scene, 'objects': [{**item, 'grip': chosen['name']} if item['name'] in touch else item for item in scene['objects']]}

    def play(times, vectors, joints):
        nonlocal clock
        for t, q in zip(times[1:], vectors[1:]):
            frames.append([round(clock + float(t), 4), {**frames[-1][1], **robot.values_of(joints, q)}])
        clock += float(times[-1]) if len(times) else 0.0

    def hold(seconds):
        nonlocal clock
        if seconds > 0:
            clock += seconds
            frames.append([round(clock, 4), dict(frames[-1][1])])

    for n, step in enumerate(program['steps'], start=1):
        _stopped(stop)
        if progress:
            progress(f"step {n} of {len(program['steps'])}: {_label(step)}")
        row = {'n': n, 'do': step['do'], 'label': _label(step), 'at': round(clock, 4), 'ok': True, 'warnings': []}
        cell = robot.with_scene(gripping(n) if step['do'] == 'move' else scene)
        try:
            if step['do'] == 'move':
                goal = _resolve(step, station)
                row['kind'] = step['kind']
                q_from = robot.vector(names, at)
                if step['kind'] == 'linear':
                    if goal.get('values') is not None and goal.get('position') is None:      # a pose: the line goes to where that pose puts the tool
                        data = robot.data()
                        robot.pose(data, robot.to_q({**at, **goal['values']}))
                        position, rotation = robot.tool_frame(data, chosen, tcp)
                        goal = {'position': [float(v) for v in position], 'rpy': matrix_rpy(rotation)}
                    line = plan.linear(cell, at, goal, arm=chosen['name'], tcp=tcp, clearance=step.get('clearance', 0.0), stop=stop)
                    if not line['found']:
                        raise ValueError(line['why'])
                    points = np.asarray([robot.vector(names, pose) for pose in line['waypoints']])
                    speed = step.get('speed', LINEAR_SPEED)
                    span = max(line['length'], math.radians(line['turn_deg']) * 0.25)      # a turn on the spot is timed as a quarter metre per radian
                    total = trajectory._move_time(span, speed, LINEAR_ACCELERATION) if span > 0 else 0.0
                    count = max(2, int(math.ceil(total * fps)))
                    ramp = speed / LINEAR_ACCELERATION if span >= speed * speed / LINEAR_ACCELERATION else total / 2
                    shares = np.concatenate([[0.0], trajectory._profile(np.linspace(0, 1, count + 1)[1:], total, ramp)]) if total > 0 else np.asarray([0.0, 1.0])
                    index = shares * (len(points) - 1)
                    vectors = np.asarray([np.interp(index, np.arange(len(points)), points[:, k]) for k in range(points.shape[1])]).T
                    times = np.linspace(0.0, total, len(shares))
                    top_speed, top_acceleration = trajectory.joint_limits(robot, names, limits)
                    seen_speed, seen_acceleration = trajectory.peaks(times, vectors)
                    slower = max(1.0, float(np.max(seen_speed / top_speed)), math.sqrt(float(np.max(seen_acceleration / top_acceleration)))) if len(times) > 2 else 1.0
                    if slower > 1.02:
                        worst = names[int(np.argmax(seen_speed / top_speed))]
                        row['warnings'].append(f'Slowed to {speed / slower:.3f} m/s: at {speed:g} m/s {worst} would pass its limit (the line runs near a singularity or asks for a fast turn).')
                        times = times * slower
                    play(times, vectors, names)
                    top = speed if span >= speed * speed / LINEAR_ACCELERATION else math.sqrt(span * LINEAR_ACCELERATION)      # a short line never gets to its speed
                    row.update(length=line['length'], speed=round(top / slower, 4), asked_speed=speed, joint_path=[line['waypoints'][-1]])
                else:
                    if step['kind'] == 'around':
                        found = plan.path(cell, at, goal, arm=chosen['name'], tcp=tcp, clearance=step.get('clearance', 0.0), stop=stop)
                        if not found['found']:
                            raise ValueError(found['why'])
                        waypoints = found['waypoints']
                        row['direct'] = found['direct']
                    else:
                        if goal.get('values') is not None and goal.get('position') is None:
                            end = {**at, **goal['values']}
                        else:
                            solved = kinematics.solve(cell, goal['position'], arm=chosen['name'], orientation=orientation_of(goal), start=at, tcp=tcp, avoid_collisions=True)
                            if not solved['reached']:
                                raise ValueError(solved.get('why') or 'The target cannot be reached')
                            end = {**at, **solved['values']}
                        q_to = robot.vector(names, end)
                        low, high = robot.limits(names)
                        outside = [name for name, v, lo, hi in zip(names, q_to, low, high) if v < lo - 1e-9 or v > hi + 1e-9]
                        if outside:
                            raise ValueError(f"{', '.join(outside)} would be outside {'its' if len(outside) == 1 else 'their'} stops")
                        others = {name: value for name, value in robot.to_q(at).items() if name not in names}
                        checker = plan._Checker(cell, chosen, others, step.get('clearance', 0.0))
                        hit = checker.first_hit(q_from, q_to)
                        if hit:
                            raise ValueError(f"{hit[1][0]['a']} {'runs into' if hit[1][0]['depth'] > 0 else 'comes too near'} {hit[1][0]['b']} {hit[0] * 100:.0f} % of the way. "
                                             'Make this a move around, or add a pose in between.')
                        waypoints = [robot.values_of(names, q_from), robot.values_of(names, q_to)]
                    timed = trajectory.time_path(robot, waypoints, arm=chosen['name'], limits=limits, speed=step.get('speed', share), mode='stops', fps=fps)
                    vectors = np.asarray([robot.vector(names, pose) for _, pose in timed['frames']])
                    play([t for t, _ in timed['frames']], vectors, names)
                    row.update(joint_path=waypoints[1:], speed=step.get('speed', share))
                at = dict(frames[-1][1])
                data = robot.data()
                robot.pose(data, robot.to_q(at))
                row['tool'] = tool_pose(robot, chosen, data, tcp)
                row['values'] = {name: at[name] for name in names}
                if step.get('blend'):
                    row['blend'] = step['blend']
                dexterity = kinematics.dexterity(robot, chosen, data, tcp)
                if dexterity.get('singular'):
                    row['warnings'].append('Ends near a singularity: ' + dexterity.get('lost', 'the tool cannot move every way here') + '.')
                let_go.clear()
            elif step['do'] == 'wait':
                hold(step['seconds'])
            elif step['do'] == 'gripper':
                wanted = _gripper_values(robot, chosen, step)
                seconds = step.get('seconds', GRIPPER_SECONDS)
                if wanted:
                    fingers = list(wanted)
                    q_a, q_b = robot.vector(fingers, at), robot.vector(fingers, wanted)
                    count = max(2, int(math.ceil(seconds * fps)))
                    play(np.linspace(0.0, seconds, count + 1), np.asarray([q_a + (q_b - q_a) * k / count for k in range(count + 1)]), fingers)
                    at = dict(frames[-1][1])
                else:
                    hold(seconds)
                    row['warnings'].append('This arm has no finger joints in the model: the step only takes time here, and is written to the robot program.')
                row['state'] = step['state']
                events.append({'t': round(clock, 4), 'gripper': step['state']})
            elif step['do'] in ('attach', 'detach'):
                scene = _move_object(scene, step['object'], step['do'] == 'attach', robot, chosen, at, tcp)
                moved.add(step['object'])
                (let_go.discard if step['do'] == 'attach' else let_go.add)(step['object'])
                events.append({'t': round(clock, 4), step['do']: step['object']})
                row['object'] = step['object']
            elif step['do'] == 'output':
                events.append({'t': round(clock, 4), 'output': step['name'], 'value': step['value']})
                row.update(name=step['name'], value=step['value'])
            else:
                row['text'] = step.get('text', '')
        except ValueError as problem:
            row['ok'], row['why'], ok = False, str(problem), False
        row['seconds'] = round(clock - row['at'], 4)
        row['scene'] = {'attached': [item['name'] for item in scene['attached']]}
        rows.append(row)
        if not ok:
            break
    answer = _animate(robot, chosen, tcp, frames, rows, events, checked_scene(station.get('scene')), moved)
    answer.update(ok=ok, program=program['name'], arm=chosen['name'], joints=names, duration=round(clock, 4), steps=rows, events=events,
                  done=sum(1 for row in rows if row['ok']), of=len(program['steps']))
    if not ok:
        answer['why'] = f"Step {rows[-1]['n']} ({rows[-1]['label']}) cannot be done: {rows[-1]['why']}"
    return answer


def _animate(robot, chosen, tcp, frames, rows, events, scene, moved) -> dict:
    """Everything the 3D view plays: each frame's body poses and tool pose, the tool's path, and where the things that were carried are."""
    data = robot.data()
    flange = {'xyz': [0, 0, 0], 'rpy': [0, 0, 0]}
    out_frames, path, travel, last = [], [], 0.0, None
    held = {item['name']: dict(item) for item in (scene.get('attached') or [])}
    standing = {item['name']: dict(item) for item in (scene.get('objects') or [])}
    tracks = {name: [] for name in moved}
    pending = sorted((event for event in events if 'attach' in event or 'detach' in event), key=lambda event: event['t'])
    for t, values in frames:
        robot.pose(data, robot.to_q(values))
        position, rotation = robot.tool_frame(data, chosen, tcp)
        base, turn = robot.tool_frame(data, chosen, flange)
        while pending and pending[0]['t'] <= t + 1e-9:
            event = pending.pop(0)
            name = event.get('attach') or event.get('detach')
            if 'attach' in event and name in standing:
                item = standing.pop(name)
                item['at'] = [float(v) for v in turn.T @ (np.asarray(item['at'], float) - base)]
                item['rpy'] = matrix_rpy(turn.T @ rpy_matrix(item['rpy']))
                held[name] = item
            elif 'detach' in event and name in held:
                item = held.pop(name)
                item['at'] = [float(v) for v in base + turn @ np.asarray(item['at'], float)]
                item['rpy'] = matrix_rpy(turn @ rpy_matrix(item['rpy']))
                standing[name] = item
        for name in tracks:
            if name in held:
                where, facing = base + turn @ np.asarray(held[name]['at'], float), turn @ rpy_matrix(held[name]['rpy'])
            elif name in standing:
                where, facing = np.asarray(standing[name]['at'], float), rpy_matrix(standing[name]['rpy'])
            else:
                continue
            tracks[name].append([round(float(v), 5) for v in (*matrix_quat(facing), *where)])
        out_frames.append([t, values, kinematics.body_poses(robot, data), [round(float(v), 5) for v in position]])
        if last is not None:
            travel += float(np.linalg.norm(position - last))
        last = position.copy()
        path.append([round(float(v), 5) for v in position])
    if len(path) > 800:
        path = [path[i] for i in np.linspace(0, len(path) - 1, 800).astype(int)]
    return {'frames': out_frames, 'bodies': kinematics.moving_bodies(robot), 'tool_path': path, 'tool_travel': round(travel, 4), 'objects': tracks}


def pick_and_place(robot: Robot, station: dict, arm: str | None = None, pick: dict | None = None, place: dict | None = None, thing: str | None = None,
                   back_off: float = 0.1, name: str = 'pick and place', speed: float = 0.1) -> dict:
    """The targets and the program of one pick and one place: above, down in a straight line, grip, back up, across clear of everything, down,
    let go, back up. `pick` and `place` are tool targets; with `thing` (a box in the scene) and no `pick`, the pick is the middle of its top
    face from above. Returns {targets: [...], program: {...}} to save into the station."""
    from mtstudio.robotics.reach import check_target
    chosen = robot.arm(arm)
    if not 0.005 <= float(back_off) <= 1.0:
        raise ValueError('back_off is the distance to stay back before going in, from 0.005 to 1 m')
    scene = checked_scene(station.get('scene'))
    item = next((row for row in scene.get('objects') or [] if row['name'] == thing), None) if thing else None
    if thing and item is None:
        raise ValueError(f'Nothing called {thing!r} in the scene. Add it under Scene first.')
    if pick is None:
        if item is None:
            raise ValueError('Give the pick target, or name a thing in the scene to pick')
        height = item['size'][2] if item['kind'] == 'box' else (item['size'][1] if item['kind'] == 'cylinder' else item['size'][0])
        top = np.asarray(item['at'], float) + rpy_matrix(item['rpy']) @ np.array([0, 0, height / 2])
        pick = {'position': [float(v) for v in top - np.array([0, 0, min(height / 2, 0.02)])], 'approach': [0, 0, -1]}
    if place is None:
        raise ValueError('Give the place target: {"position": [x, y, z], "approach": [0, 0, -1]}')
    targets = []
    for label, raw in (('pick', pick), ('place', place)):
        target = check_target({**raw, 'name': f'{name}: {label}'})
        if 'position' not in target:
            raise ValueError(f'The {label} is a tool target with a position')
        if target.get('rpy') is not None:
            direction = rpy_matrix(target['rpy'])[:, 2]
        else:
            direction = np.asarray(target.get('approach') or [0, 0, -1], float)
            direction = direction / np.linalg.norm(direction)
            target['approach'] = [float(v) for v in direction]
        above = {**target, 'name': f'{name}: above {label}', 'position': [float(v) for v in np.asarray(target['position']) - direction * float(back_off)]}
        targets += [above, target]
    steps = [{'do': 'move', 'kind': 'around', 'to': targets[0]['name']}, {'do': 'gripper', 'state': 'open'},
             {'do': 'move', 'kind': 'linear', 'to': targets[1]['name'], 'speed': speed}, {'do': 'gripper', 'state': 'close'}]
    if thing:
        steps.append({'do': 'attach', 'object': thing})
    steps += [{'do': 'move', 'kind': 'linear', 'to': targets[0]['name'], 'speed': speed}, {'do': 'move', 'kind': 'around', 'to': targets[2]['name']},
              {'do': 'move', 'kind': 'linear', 'to': targets[3]['name'], 'speed': speed}, {'do': 'gripper', 'state': 'open'}]
    if thing:
        steps.append({'do': 'detach', 'object': thing})
    steps.append({'do': 'move', 'kind': 'linear', 'to': targets[2]['name'], 'speed': speed})
    return {'targets': targets, 'program': {'name': name, 'arm': chosen['name'], 'steps': steps}}
