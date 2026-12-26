"""Data and environments for robot learning, made from the model: recorded episodes, a dataset folder, and a training environment.

- `episodes`: plays a station's program many times, each time with the things in the scene put down a little differently (domain
  randomisation of where the work lies), and keeps what a learner needs from each try: the joint values over time (the state), where
  the joints go next (the action), the tool's path, and whether the try worked. It also answers a plain engineering question: how far
  may the work be misplaced before the program fails?
- `write_dataset`: the episodes as a dataset folder laid out like LeRobotDataset v3.0 (meta/info.json, meta/stats.json, meta/tasks,
  meta/episodes, data/chunk-000/file-000): Parquet files when `pyarrow` is installed, JSON Lines with the same columns when it is not.
  The layout follows the published description of the format; it has not been loaded with the lerobot library here.
- `gym_environment`: a Python file and the robot's MuJoCo file that together are a Gymnasium environment (reach a point with the tool).
  It needs only `mujoco`, `gymnasium` and `numpy` where it runs, not LOOM. Masses, joint damping and the goal are randomised each reset.

No policy is trained here: training wants a GPU and a learning library, and belongs on the machine that has them.
"""
from __future__ import annotations

import copy
import io
import json
import math
import zipfile

import numpy as np

from mtstudio.robotics import program as programs
from mtstudio.robotics.model import Robot, checked_scene, matrix_rpy, rpy_matrix

EPISODES_MOST = 500


def _stopped(stop):
    if stop is not None and stop.is_set():
        raise InterruptedError('Stopped')


def _jittered(scene: dict, targets: list, things: list, shift: float, turn: float, rng) -> tuple[dict, list, dict]:
    """The scene with each named thing moved on the floor plane by up to `shift` and turned by up to `turn` degrees, and the targets that
    lie on a thing moved with it (a pick on a crate follows the crate)."""
    scene = copy.deepcopy(scene)
    targets = copy.deepcopy(targets)
    moved = {}
    for item in scene['objects']:
        if things and item['name'] not in things:
            continue
        dx, dy = rng.uniform(-shift, shift, 2) if shift > 0 else (0.0, 0.0)
        yaw = float(rng.uniform(-turn, turn)) if turn > 0 else 0.0
        centre = np.asarray(item['at'], float)
        half = max(float(v) for v in item['size']) * 0.75
        spin = rpy_matrix([0, 0, yaw])
        for target in targets:
            if 'position' not in target:
                continue
            at = np.asarray(target['position'], float)
            if np.all(np.abs(at - centre) <= half + 0.11):      # a target on or just above this thing goes with it
                target['position'] = [float(v) for v in centre + spin @ (at - centre) + np.array([dx, dy, 0.0])]
                if target.get('rpy') is not None:
                    target['rpy'] = matrix_rpy(spin @ rpy_matrix(target['rpy']))
        item['at'] = [float(centre[0] + dx), float(centre[1] + dy), float(centre[2])]
        item['rpy'] = matrix_rpy(spin @ rpy_matrix(item['rpy']))
        moved[item['name']] = {'dx': round(float(dx), 5), 'dy': round(float(dy), 5), 'turn': round(yaw, 3)}
    return scene, targets, moved


def episodes(robot: Robot, station: dict, program, count: int = 20, shift: float = 0.01, turn: float = 0.0, things: list | None = None, seed: int = 0,
             fps: int = 25, stop=None, progress=None) -> dict:
    """Play `program` `count` times with the scene's things misplaced by up to `shift` metres and `turn` degrees (the first try is as drawn).
    {episodes: [{ok, why, moved, duration, frames, states, actions, tool}], succeeded, of, success_share, fps, joints, task}."""
    count = int(count)
    if not 1 <= count <= EPISODES_MOST:
        raise ValueError(f'count is how many tries to play, from 1 to {EPISODES_MOST}')
    if not 0 <= float(shift) <= 1:
        raise ValueError('shift is how far a thing may be misplaced, from 0 to 1 m')
    if not 0 <= float(turn) <= 180:
        raise ValueError('turn is how far a thing may be turned, from 0 to 180 degrees')
    if isinstance(program, str):
        chosen = next((row for row in station.get('programs') or [] if row['name'] == program), None)
        if chosen is None:
            raise ValueError(f'No program called {program!r}')
        program = chosen
    scene = checked_scene(station.get('scene'))
    names = [item['name'] for item in scene['objects']]
    for thing in things or []:
        if thing not in names:
            raise ValueError(f'Nothing called {thing!r} in the scene. Things: ' + (', '.join(names) or 'none'))
    rng = np.random.default_rng(seed)
    out, joints = [], None
    for n in range(count):
        _stopped(stop)
        if progress:
            progress(f'try {n + 1} of {count}')
        varied_scene, varied_targets, moved = (scene, station.get('targets') or [], {}) if n == 0 else _jittered(scene, station.get('targets') or [], things or [], float(shift), float(turn), rng)
        varied = {**station, 'scene': varied_scene, 'targets': varied_targets}
        run = programs.run(robot, varied, program, fps=fps, stop=stop)
        joints = joints or list(run['frames'][0][1])
        states = [[float(frame[1][name]) for name in joints] for frame in run['frames']]
        actions = states[1:] + states[-1:]      # the action at a moment is where the joints are asked to be next
        out.append({'ok': bool(run['ok']), 'why': run.get('why'), 'moved': moved, 'duration': run['duration'], 'times': [float(frame[0]) for frame in run['frames']],
                    'states': states, 'actions': actions, 'tool': [frame[3] for frame in run['frames']], 'steps_done': run['done'], 'steps': run['of']})
    good = sum(1 for row in out if row['ok'])
    failures = {}
    for row in out:
        if not row['ok']:
            failures[row['why']] = failures.get(row['why'], 0) + 1
    return {'episodes': out, 'succeeded': good, 'of': count, 'success_share': round(good / count, 4), 'fps': int(fps), 'joints': joints or [],
            'task': program['name'], 'shift': float(shift), 'turn': float(turn), 'failures': [{'why': why, 'count': n} for why, n in sorted(failures.items(), key=lambda kv: -kv[1])]}


def _stats(rows) -> dict:
    data = np.asarray(rows, float)
    if data.ndim == 1:
        data = data[:, None]
    return {'min': data.min(axis=0).tolist(), 'max': data.max(axis=0).tolist(), 'mean': data.mean(axis=0).tolist(), 'std': data.std(axis=0).tolist(), 'count': [int(len(data))]}


def have_parquet() -> bool:
    try:
        import pyarrow  # noqa: F401
        import pyarrow.parquet  # noqa: F401
        return True
    except Exception:
        return False


def write_dataset(recorded: dict, robot_type: str = 'mt_studio_robot', only_successes: bool = True, parquet: bool | None = None) -> dict:
    """The files of a dataset of recorded episodes: {files: {path: bytes or text}, zip, episodes, frames, format, notes}."""
    rows = [row for row in recorded['episodes'] if row['ok'] or not only_successes]
    if not rows:
        raise ValueError('No try worked, so there is nothing to learn from: lower the misplacement, or keep the failed tries too')
    use_parquet = have_parquet() if parquet is None else bool(parquet)
    if use_parquet and not have_parquet():
        raise ValueError('Parquet files need pyarrow: run  pip install pyarrow  in the Studio environment')
    joints, fps = recorded['joints'], int(recorded['fps'])
    width = len(joints)
    frames, episode_rows, index = [], [], 0
    for e, row in enumerate(rows):
        start = index
        for k, (state, action) in enumerate(zip(row['states'], row['actions'])):
            frames.append({'observation.state': [float(v) for v in state], 'action': [float(v) for v in action], 'timestamp': round(k / fps, 6), 'frame_index': k,
                           'episode_index': e, 'index': index, 'task_index': 0, 'next.done': k == len(row['states']) - 1, 'next.success': bool(row['ok']) and k == len(row['states']) - 1})
            index += 1
        episode_rows.append({'episode_index': e, 'tasks': [recorded['task']], 'length': index - start, 'dataset_from_index': start, 'dataset_to_index': index,
                             'data/chunk_index': 0, 'data/file_index': 0, 'meta/episodes/chunk_index': 0, 'meta/episodes/file_index': 0, 'success': bool(row['ok'])})
    features = {
        'observation.state': {'dtype': 'float32', 'shape': [width], 'names': list(joints)},
        'action': {'dtype': 'float32', 'shape': [width], 'names': list(joints)},
        'timestamp': {'dtype': 'float32', 'shape': [1], 'names': None}, 'frame_index': {'dtype': 'int64', 'shape': [1], 'names': None},
        'episode_index': {'dtype': 'int64', 'shape': [1], 'names': None}, 'index': {'dtype': 'int64', 'shape': [1], 'names': None},
        'task_index': {'dtype': 'int64', 'shape': [1], 'names': None}, 'next.done': {'dtype': 'bool', 'shape': [1], 'names': None},
        'next.success': {'dtype': 'bool', 'shape': [1], 'names': None},
    }
    extension = 'parquet' if use_parquet else 'jsonl'
    info = {'codebase_version': 'v3.0', 'robot_type': robot_type, 'total_episodes': len(rows), 'total_frames': len(frames), 'total_tasks': 1, 'chunks_size': 1000,
            'data_files_size_in_mb': 100, 'video_files_size_in_mb': 500, 'fps': fps, 'splits': {'train': f'0:{len(rows)}'},
            'data_path': 'data/chunk-{chunk_index:03d}/file-{file_index:03d}.' + extension, 'video_path': None, 'features': features,
            'units': 'joint values as the model\'s parameters read: degrees for turning joints, metres for sliding ones',
            'written_by': 'LOOM (Robotics > Train). Simulated episodes: the program played offline, no camera pictures.'}
    stats = {'observation.state': _stats([f['observation.state'] for f in frames]), 'action': _stats([f['action'] for f in frames]),
             'timestamp': _stats([f['timestamp'] for f in frames])}
    files = {'meta/info.json': json.dumps(info, indent=2), 'meta/stats.json': json.dumps(stats, indent=2)}
    if use_parquet:
        import pyarrow as pa
        import pyarrow.parquet as pq

        def table(records, schema=None):
            sink = io.BytesIO()
            pq.write_table(pa.Table.from_pylist(records, schema=schema), sink)
            return sink.getvalue()

        schema = pa.schema([('observation.state', pa.list_(pa.float32(), width)), ('action', pa.list_(pa.float32(), width)), ('timestamp', pa.float32()),
                            ('frame_index', pa.int64()), ('episode_index', pa.int64()), ('index', pa.int64()), ('task_index', pa.int64()),
                            ('next.done', pa.bool_()), ('next.success', pa.bool_())])
        files['data/chunk-000/file-000.parquet'] = table(frames, schema)
        files['meta/episodes/chunk-000/file-000.parquet'] = table(episode_rows)
        files['meta/tasks.parquet'] = table([{'task': recorded['task'], 'task_index': 0}])
    else:
        lines = lambda records: ''.join(json.dumps(record) + '\n' for record in records)
        files['data/chunk-000/file-000.jsonl'] = lines(frames)
        files['meta/episodes/chunk-000/file-000.jsonl'] = lines(episode_rows)
        files['meta/tasks.jsonl'] = lines([{'task': recorded['task'], 'task_index': 0}])
    notes = ['Laid out like LeRobotDataset v3.0. It has not been loaded with the lerobot library here: try it there before training on it.',
             'States and actions are joint values (degrees, metres). The episodes are simulated: there are no camera pictures.']
    if not use_parquet:
        notes.insert(0, 'Written as JSON Lines because pyarrow is not installed: LeRobot reads Parquet. Run  pip install pyarrow  in the Studio environment and export again.')
    files['README.md'] = (f"# {recorded['task']}: recorded episodes\n\n{len(rows)} episodes, {len(frames)} frames at {fps} frames a second, written by LOOM.\n\n"
                          + '\n'.join(f'- {note}' for note in notes) + f"\n- Joints, in order: {', '.join(joints)}.\n"
                          f"- {recorded['succeeded']} of {recorded['of']} tries worked with the work misplaced by up to {recorded['shift'] * 1000:g} mm"
                          + (f" and turned by up to {recorded['turn']:g} degrees" if recorded['turn'] else '') + '.\n')
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as archive:
        for path, body in sorted(files.items()):
            archive.writestr(path, body if isinstance(body, bytes) else body.encode('utf-8'))
    return {'files': files, 'zip': buffer.getvalue(), 'episodes': len(rows), 'frames': len(frames), 'format': extension, 'notes': notes}


ENVIRONMENT = '''"""A Gymnasium environment made by LOOM from {source}: move the tool of the arm to a goal point.

Needs:  pip install mujoco gymnasium numpy   (LOOM is not needed to run it).
Use:    env = {cls}()   or   gymnasium.make("{env_id}") after importing this file.

Observation: joint positions (rad or m from the drawn pose), joint speeds, the tool point, the goal point.
Action: one number per joint from -1 to 1, a share of that joint's top torque.
Reward: minus the distance from the tool to the goal, minus a little for torque used. The episode ends when the tool is within
{tolerance_mm:g} mm of the goal, and is cut off after {steps} steps.
Each reset draws a new goal the arm can reach, and (with randomise=True) scales the link masses and joint damping a little, so a
policy trained here does not lean on exact values.
"""
import os

import gymnasium as gym
import mujoco
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL_FILE = os.path.join(HERE, "{xml}")
JOINTS = {joints}
TOOL_SITE = "{site}"
TORQUE = np.array({torque}, dtype=np.float64)      # top torque (N m) or force (N) per joint
GOALS = np.array({goals}, dtype=np.float64)        # joint poses whose tool points are used as goals: all free of collisions
TOLERANCE = {tolerance}
MAX_STEPS = {steps}
FRAME_SKIP = {skip}
MASS_SPREAD = {mass_spread}
DAMPING_SPREAD = {damping_spread}


class {cls}(gym.Env):
    metadata = {{"render_modes": []}}

    def __init__(self, randomise=True):
        self.model = mujoco.MjModel.from_xml_path(MODEL_FILE)
        self.data = mujoco.MjData(self.model)
        self.randomise = randomise
        self._qadr = np.array([self.model.jnt_qposadr[self.model.joint(name).id] for name in JOINTS])
        self._dadr = np.array([self.model.jnt_dofadr[self.model.joint(name).id] for name in JOINTS])
        self._motors = np.array([self.model.actuator("motor:" + name).id for name in JOINTS])
        self._site = self.model.site(TOOL_SITE).id
        self._mass = self.model.body_mass.copy()
        self._inertia = self.model.body_inertia.copy()
        self._damping = self.model.dof_damping.copy()
        self._goal = np.zeros(3)
        self._steps = 0
        count = len(JOINTS)
        high = np.full(2 * count + 6, np.inf, dtype=np.float32)
        self.observation_space = gym.spaces.Box(-high, high, dtype=np.float32)
        self.action_space = gym.spaces.Box(-1.0, 1.0, shape=(count,), dtype=np.float32)

    def _observation(self):
        return np.concatenate([self.data.qpos[self._qadr], self.data.qvel[self._dadr], self.data.site_xpos[self._site], self._goal]).astype(np.float32)

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        if self.randomise:
            scale = self.np_random.uniform(1.0 - MASS_SPREAD, 1.0 + MASS_SPREAD, size=self.model.nbody)
            self.model.body_mass[:] = self._mass * scale
            self.model.body_inertia[:] = self._inertia * scale[:, None]
            self.model.dof_damping[:] = self._damping * self.np_random.uniform(1.0 - DAMPING_SPREAD, 1.0 + DAMPING_SPREAD, size=self.model.nv)
        mujoco.mj_resetData(self.model, self.data)
        start, goal = self.np_random.choice(len(GOALS), size=2, replace=False)
        self.data.qpos[self._qadr] = GOALS[goal]
        mujoco.mj_forward(self.model, self.data)
        self._goal = self.data.site_xpos[self._site].copy()
        self.data.qpos[self._qadr] = GOALS[start]
        self.data.qvel[:] = 0.0
        mujoco.mj_forward(self.model, self.data)
        self._steps = 0
        return self._observation(), {{}}

    def step(self, action):
        action = np.clip(np.asarray(action, dtype=np.float64), -1.0, 1.0)
        self.data.ctrl[self._motors] = action * TORQUE
        for _ in range(FRAME_SKIP):
            mujoco.mj_step(self.model, self.data)
        self._steps += 1
        distance = float(np.linalg.norm(self.data.site_xpos[self._site] - self._goal))
        reward = -distance - 0.001 * float(np.square(action).sum())
        terminated = distance < TOLERANCE
        truncated = self._steps >= MAX_STEPS
        return self._observation(), reward, terminated, truncated, {{"distance": distance, "is_success": terminated}}


gym.register(id="{env_id}", entry_point=__name__ + ":{cls}", max_episode_steps=MAX_STEPS)
'''


def gym_environment(robot: Robot, station: dict | None = None, arm: str | None = None, goals: int = 64, tolerance: float = 0.02, steps: int = 400,
                    mass_spread: float = 0.1, damping_spread: float = 0.3, seed: int = 0, name: str | None = None) -> dict:
    """The files of a Gymnasium reach environment for an arm: {files: {'<name>_env.py', '<name>.xml', 'README.md'}, zip, env_id, notes}."""
    from mtstudio.robotics import describe
    chosen = robot.arm(arm)
    for value, what, low, high in ((goals, 'goals', 2, 2000), (tolerance, 'tolerance (m)', 0.001, 1), (steps, 'steps', 10, 100000), (mass_spread, 'mass_spread', 0, 0.9),
                                   (damping_spread, 'damping_spread', 0, 0.9)):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
            raise ValueError(f'{what} is a number from {low:g} to {high:g}')
    described = describe.Description(robot, station, name)
    xml = described.mjcf()
    rng = np.random.default_rng(seed)
    low, high = robot.limits(chosen['joints'])
    data = robot.data()
    poses, tries = [], 0
    while len(poses) < int(goals) and tries < int(goals) * 200:      # poses that are free of collisions: their tool points are goals a policy can reach
        tries += 1
        q = rng.uniform(low, high)
        robot.set_vector(data, chosen['joints'], q)
        if not robot.collides(data):
            poses.append([round(float(v), 5) for v in q])
    if len(poses) < 2:
        raise ValueError('Fewer than two poses of this arm are free of collisions, so there are no goals to reach: check the model\'s joint stops')
    efforts = {j['model_name']: j['effort'] for j in described.joints}
    stem = described.name
    cls = ''.join(part.capitalize() for part in stem.split('_')) + 'Reach'
    env_id = f'{cls}-v0'
    text = ENVIRONMENT.format(source=robot.source_path, cls=cls, env_id=env_id, xml=f'{stem}.xml', joints=json.dumps(chosen['joints']), site=f"tool:{chosen['name']}",
                              torque=json.dumps([round(float(efforts[name]), 3) for name in chosen['joints']]), goals=json.dumps(poses), tolerance=float(tolerance),
                              tolerance_mm=float(tolerance) * 1000, steps=int(steps), skip=10, mass_spread=float(mass_spread), damping_spread=float(damping_spread))
    notes = ['The top torques are the description\'s limits: estimates unless Robot > Limits gives real ones.',
             'Reaching a point is a first task to check a training set-up with. Change the reward and the goal in the file for your own task.']
    readme = (f'# {env_id}\n\nA Gymnasium environment written by LOOM from `{robot.source_path}`.\n\n    pip install mujoco gymnasium numpy\n'
              f'    python -c "import {stem}_env, gymnasium as gym; env = gym.make(\'{env_id}\'); print(env.reset(seed=0)[0])"\n\n' + '\n'.join(f'- {note}' for note in notes) + '\n')
    files = {f'{stem}_env.py': text, f'{stem}.xml': xml, 'README.md': readme}
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as archive:
        for path, body in sorted(files.items()):
            archive.writestr(path, body.encode('utf-8'))
    return {'files': files, 'zip': buffer.getvalue(), 'env_id': env_id, 'class': cls, 'goals': len(poses), 'notes': notes, 'name': stem}
