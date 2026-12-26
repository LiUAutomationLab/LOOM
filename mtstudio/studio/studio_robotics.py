"""The Robotics workspace's server side: one table of tools over `mtstudio/robotics`, used by the Studio window and by the agent tools alike.

Every tool is `fn(root, payload, stop, progress) -> dict`. The window posts to `/api/robotics/<tool>` for the quick ones and starts the slow
ones as a job (`/api/robotics/job/start`, then polls `/api/robotics/job/status`; `job/cancel` stops it). One job runs at a time: starting
another stops the one before. Payloads name the model (`source_path`) and, where it matters, the arm and the joint values to start from.
A model's set-up (tool point, limits, poses, targets, scene, programs, sensors) is its station file, read here for every tool.
"""
from __future__ import annotations

import base64
import threading
from pathlib import Path

import numpy as np

from mtstudio.robotics import model as robots
from mtstudio.robotics import station as stations

_lock = threading.Lock()
_job = {'state': 'idle'}
_stop = threading.Event()
_ticket = 0
_KEPT: dict = {}      # the last map, run and recorded episodes of each model, so the next tool need not be sent them again
_KEPT_ORDER: list = []


def _keep(source_path, what, value):
    with _lock:
        _KEPT[(source_path, what)] = value
        key = (source_path, what)
        if key in _KEPT_ORDER:
            _KEPT_ORDER.remove(key)
        _KEPT_ORDER.append(key)
        while len(_KEPT_ORDER) > 12:
            _KEPT.pop(_KEPT_ORDER.pop(0), None)


def _kept(source_path, what):
    with _lock:
        return _KEPT.get((source_path, what))


def _source(payload) -> str:
    source_path = (payload or {}).get('source_path') or (payload or {}).get('path')
    if not source_path or not isinstance(source_path, str):
        raise ValueError('Open and save a model first: Robotics works on the saved file')
    return source_path.replace('\\', '/')


def _load(root, payload, progress=None, scene=True):
    """(robot placed in its station's scene, station, source path)."""
    source_path = _source(payload)
    robot = robots.load(root, source_path, refresh=bool(payload.get('refresh')), progress=progress)
    station = stations.read(root, source_path)
    if scene:
        robot = robot.with_scene(station['scene'])
    return robot, station, source_path


def _tcp(station, robot, payload):
    if not robot.arms:
        return None
    return stations.tcp_of(station, robot.arm(payload.get('arm') or None)['name'])


def _zip(result, name) -> dict:
    out = {key: value for key, value in result.items() if key not in ('zip', 'files')}
    out['file'] = {'name': name, 'base64': base64.b64encode(result['zip']).decode('ascii'), 'bytes': len(result['zip'])}
    out['listing'] = sorted(result['files'])
    return out


def _play(robot, frames, arm=None, tcp=None) -> dict:
    """Timed joint values as something the 3D view plays: each frame with every body's pose and the tool point."""
    from mtstudio.robotics import kinematics
    data = robot.data()
    chosen = robot.arm(arm) if robot.arms else None
    out, path = [], []
    for t, values in frames:
        robot.pose(data, robot.to_q(values))
        tool = [round(float(v), 5) for v in robot.tool_frame(data, chosen, tcp)[0]] if chosen else None
        out.append([t, values, kinematics.body_poses(robot, data), tool])
        if tool:
            path.append(tool)
    return {'frames': out, 'bodies': kinematics.moving_bodies(robot), 'tool_path': path, 'duration': frames[-1][0] if frames else 0.0}


# ---------------------------------------------------------------- the tools
def robot_overview(root, payload, stop=None, progress=None):
    robot, station, source_path = _load(root, payload, progress)
    table = robot.collision_table()
    arms = []
    for arm in robot.arms.values():
        from mtstudio.robotics import kinematics
        tcp = stations.tcp_of(station, arm['name'])
        arms.append({'name': arm['name'], 'reach': round(kinematics.max_reach(robot, arm, tcp), 4)})
    return {**robot.summary(), 'station': station, 'station_path': stations.path_of(root, source_path).as_posix() if station.get('saved') else None, 'collision_table': table,
            'reach': arms, 'defaults': _defaults()}


def _defaults():
    from mtstudio.robotics import trajectory
    return {'limits': trajectory.DEFAULT}


def station_get(root, payload, stop=None, progress=None):
    return stations.read(root, _source(payload))


def station_save(root, payload, stop=None, progress=None):
    source_path = _source(payload)
    robot = robots.load(root, source_path, progress=progress)
    changes = payload.get('changes')
    if not isinstance(changes, dict) or not changes:
        raise ValueError('changes is an object of station fields to save, like {"scene": {...}} or {"set": {"poses": {"name": "ready", "values": {...}}}}')
    return stations.update(root, source_path, changes, robot)


def fk(root, payload, stop=None, progress=None):
    from mtstudio.robotics import kinematics
    robot, station, _ = _load(root, payload, progress)
    out = kinematics.forward(robot, payload.get('values') or {}, arm=payload.get('arm') or None, tcp=_tcp(station, robot, payload))
    data = robot.data()
    robot.pose(data, robot.to_q(out['values']))
    out['poses'], out['bodies'] = kinematics.body_poses(robot, data), kinematics.moving_bodies(robot)
    return out


def ik(root, payload, stop=None, progress=None):
    from mtstudio.robotics import kinematics
    from mtstudio.robotics.reach import check_target, orientation_of
    robot, station, _ = _load(root, payload, progress)
    target = payload.get('target')
    if isinstance(target, str):
        found = stations.named(station, target)
        if found is None or found[0] != 'target':
            raise ValueError(f'No target called {target!r}')
        target = found[1]
    target = check_target(target if isinstance(target, dict) else {'position': payload.get('position'), 'rpy': payload.get('rpy'), 'approach': payload.get('approach')})
    if 'position' not in target:
        raise ValueError('Give the point the tool should reach: {"position": [x, y, z]} in metres')
    on, touch = kinematics.touch_at(robot, payload.get('arm') or None, target['position'])      # a target on a thing is there to touch it
    out = kinematics.solve(robot, target['position'], arm=payload.get('arm') or None, orientation=orientation_of(target), start=payload.get('values') or None,
                           tcp=_tcp(station, robot, payload), avoid_collisions=payload.get('avoid_collisions', True) is not False, touch=touch)
    if on:
        out['on'] = on
    if out.get('values'):
        data = robot.data()
        robot.pose(data, robot.to_q(out['values']))
        out['poses'], out['bodies'] = kinematics.body_poses(robot, data), kinematics.moving_bodies(robot)
    return out


def reach_envelope(root, payload, stop=None, progress=None):
    from mtstudio.robotics import reach
    robot, station, _ = _load(root, payload, progress)
    return reach.envelope(robot, arm=payload.get('arm') or None, tcp=_tcp(station, robot, payload), samples=int(payload.get('samples') or reach.SAMPLES),
                          check_collisions=payload.get('check_collisions', True) is not False, stop=stop, progress=progress)


def reach_plane(root, payload, stop=None, progress=None):
    from mtstudio.robotics import reach
    robot, station, _ = _load(root, payload, progress)
    if payload.get('height') is None:
        raise ValueError('Give the height of the plane to check, in metres')
    approach = payload.get('approach', [0, 0, -1])
    return reach.plane(robot, float(payload['height']), arm=payload.get('arm') or None, tcp=_tcp(station, robot, payload), approach=approach or None,
                       cells=int(payload.get('cells') or 21), span=payload.get('span') or None, stop=stop, progress=progress)


def reach_targets(root, payload, stop=None, progress=None):
    from mtstudio.robotics import reach
    robot, station, _ = _load(root, payload, progress)
    wanted = payload.get('targets') if payload.get('targets') is not None else station['targets']
    if not wanted:
        raise ValueError('No targets yet: add targets first (Manipulate > Targets)')
    return reach.targets(robot, wanted, arm=payload.get('arm') or None, tcp=_tcp(station, robot, payload), start=payload.get('values') or None)


def _goal(station, payload):
    goal = payload.get('goal')
    if isinstance(goal, str):
        found = stations.named(station, goal)
        if found is None:
            raise ValueError(f'No pose or target called {goal!r}')
        goal = {'values': found[1]['values']} if found[0] == 'pose' else found[1]
    if not isinstance(goal, dict):
        raise ValueError('goal is the name of a pose or target, {"values": {joint: number}}, or a target {"position": [x, y, z], ...}')
    return goal


def plan_path(root, payload, stop=None, progress=None):
    from mtstudio.robotics import plan, trajectory
    robot, station, _ = _load(root, payload, progress)
    tcp = _tcp(station, robot, payload)
    out = plan.path(robot, payload.get('values') or None, _goal(station, payload), arm=payload.get('arm') or None, tcp=tcp, clearance=float(payload.get('clearance') or 0.0),
                    seed=int(payload.get('seed') or 0), stop=stop, progress=progress)
    if out['found']:
        timed = trajectory.time_path(robot, out['waypoints'], arm=payload.get('arm') or None, limits=station['limits'], speed=float(payload.get('speed') or 1.0),
                                     mode='stops', fps=25)
        start = robot.to_values(robot.to_q(payload.get('values') or {}))
        out['play'] = _play(robot, [[t, {**start, **values}] for t, values in timed['frames']], payload.get('arm') or None, tcp)
        out['duration'] = timed['duration']
    return out


def plan_linear(root, payload, stop=None, progress=None):
    from mtstudio.robotics import plan
    from mtstudio.robotics.reach import check_target
    robot, station, _ = _load(root, payload, progress)
    tcp = _tcp(station, robot, payload)
    goal = _goal(station, payload)
    if goal.get('position') is None:
        raise ValueError('A straight move goes to a tool target (a point), not a joint pose')
    out = plan.linear(robot, payload.get('values') or None, check_target(goal), arm=payload.get('arm') or None, tcp=tcp, clearance=float(payload.get('clearance') or 0.0), stop=stop)
    if out['found']:
        speed = float(payload.get('speed') or 0.25)
        total = max(out['length'] / max(speed, 1e-6), 0.2)
        count = len(out['waypoints'])
        start = robot.to_values(robot.to_q(payload.get('values') or {}))
        out['play'] = _play(robot, [[round(total * k / max(count - 1, 1), 4), {**start, **values}] for k, values in enumerate(out['waypoints'])], payload.get('arm') or None, tcp)
        out['duration'] = round(total, 3)
    return out


def _program(station, payload):
    program = payload.get('program')
    if program in (None, ''):
        if len(station['programs']) == 1:
            return station['programs'][0]['name']
        raise ValueError('Name the program to run' + (': ' + ', '.join(row['name'] for row in station['programs']) if station['programs'] else ' (none is saved yet: Program > New program)'))
    return program


def program_run(root, payload, stop=None, progress=None):
    from mtstudio.robotics import program
    robot, station, source_path = _load(root, payload, progress, scene=False)
    out = program.run(robot, station, _program(station, payload), start=payload.get('values') or None, stop=stop, progress=progress)
    if not payload.get('values'):      # a run from the program's own start is the one the exports and the other pages reuse
        out['station'] = _mark(station)
        _keep(source_path, 'run', out)
    return out


def _run_of(root, payload, robot, station, source_path, stop=None, progress=None):
    """The last run of the named program, or a fresh one."""
    from mtstudio.robotics import program
    name = _program(station, payload)
    held = _kept(source_path, 'run')
    if held is not None and not payload.get('fresh') and held.get('program') == (name if isinstance(name, str) else name.get('name')) and held.get('station') == _mark(station):
        return held
    out = program.run(robot, station, name, stop=stop, progress=progress)
    out['station'] = _mark(station)
    _keep(source_path, 'run', out)
    return out


def _mark(station) -> str:
    import hashlib
    import json
    return hashlib.sha256(json.dumps({key: station.get(key) for key in stations.FIELDS}, sort_keys=True, default=str).encode()).hexdigest()[:16]


def program_export(root, payload, stop=None, progress=None):
    from mtstudio.robotics import posts
    robot, station, source_path = _load(root, payload, progress, scene=False)
    run = _run_of(root, payload, robot, station, source_path, stop, progress)
    out = posts.export(run, robot, station, str(payload.get('language') or 'urscript'), signs=payload.get('signs'), offsets=payload.get('offsets'))
    out['ok'], out['duration'] = run['ok'], run['duration']
    return out


def program_pick_place(root, payload, stop=None, progress=None):
    from mtstudio.robotics import program
    robot, station, source_path = _load(root, payload, progress, scene=False)
    made = program.pick_and_place(robot, station, arm=payload.get('arm') or None, pick=payload.get('pick'), place=payload.get('place'), thing=payload.get('thing') or None,
                                  back_off=float(payload.get('back_off') or 0.1), name=str(payload.get('name') or 'pick and place'), speed=float(payload.get('speed') or 0.1))
    if payload.get('save', True) is not False:
        names = {row['name'] for row in made['targets']}
        targets = [row for row in station['targets'] if row['name'] not in names] + made['targets']
        programs = [row for row in station['programs'] if row['name'] != made['program']['name']] + [made['program']]
        made['station'] = stations.update(root, source_path, {'targets': targets, 'programs': programs}, robot)
    return made


def describe_export(root, payload, stop=None, progress=None):
    from mtstudio.robotics import describe
    robot, station, _ = _load(root, payload, progress, scene=False)
    fmt = str(payload.get('format') or 'urdf')
    out = describe.export(robot, station, fmt, payload.get('name') or None)
    return _zip(out, f"{out['name']}_{fmt}.zip")


def robot_import(root, payload, stop=None, progress=None):
    """A URDF or MuJoCo file's text as a new MT model in the library. It works on no open model: `text` is the file, `file` its name (the
    model is named after it when neither `name` nor the file names the robot), `folder` where it goes inside the User Library."""
    from mtstudio.robotics import importer
    text = payload.get('text')
    if not isinstance(text, str) or not text.strip():
        raise ValueError('Give the text of a URDF or a MuJoCo file (text).')
    stem = Path(str(payload.get('file') or '').replace('\\', '/')).name
    for ending in ('.urdf', '.xml', '.mjcf'):
        if stem.lower().endswith(ending):
            stem = stem[:-len(ending)]
    return importer.save(root, text, str(payload.get('name') or '').strip() or None, payload.get('kind') or None, str(payload.get('folder') or importer.FOLDER), fallback=stem)


def control_holding(root, payload, stop=None, progress=None):
    from mtstudio.robotics import control
    robot, station, _ = _load(root, payload, progress)
    if payload.get('worst'):
        return control.worst_holding(robot, station, payload.get('payload'), poses=int(payload.get('poses') or 400))
    return control.holding(robot, payload.get('values') or {}, station, payload.get('payload'))


def control_track(root, payload, stop=None, progress=None):
    from mtstudio.robotics import control
    robot, station, source_path = _load(root, payload, progress)
    frames = payload.get('frames')
    if not frames:
        frames = _run_of(root, payload, robots.load(root, source_path), station, source_path, stop, progress)['frames']
    return control.track(robot, frames, station, payload=payload.get('payload'), bandwidth=float(payload.get('bandwidth') or control.BANDWIDTH),
                         model_payload=payload.get('model_payload'), stop=stop, progress=progress)


def cell_place_base(root, payload, stop=None, progress=None):
    from mtstudio.robotics import cell
    robot, station, _ = _load(root, payload, progress, scene=False)
    return cell.place_base(robot, station, targets=payload.get('targets'), arm=payload.get('arm') or None, span=float(payload.get('span') or 0.6), cells=int(payload.get('cells') or 7),
                           turns=payload.get('turns') or (0,), with_scene=payload.get('with_scene', True) is not False, stop=stop, progress=progress)


def cell_separation(root, payload, stop=None, progress=None):
    from mtstudio.robotics import cell
    robot = station = None
    if payload.get('source_path') or payload.get('path'):
        robot, station, _ = _load(root, payload, progress, scene=False)
        if not robot.arms:
            robot = None
    out = cell.separation(str(payload.get('guard') or 'light curtain'), float(payload.get('stopping_time', 0.5)), float(payload.get('response_time', 0.03)),
                          float(payload.get('resolution_mm', 14.0)), float(payload.get('field_height_mm', 300.0)), robot=robot, arm=payload.get('arm') or None,
                          tcp=_tcp(station, robot, payload) if robot is not None else None, tool_length=float(payload.get('tool_length') or 0.0))
    out['guards'] = cell.GUARDS
    return out


def grasp_plan(root, payload, stop=None, progress=None):
    from mtstudio.robotics import grasp
    robot, station, _ = _load(root, payload, progress, scene=False)
    thing = payload.get('thing')
    if not thing:
        raise ValueError('Name the thing to take hold of: something in the scene, or a part of the model')
    return grasp.plan(robot, station, str(thing), arm=payload.get('arm') or None, max_opening=float(payload.get('max_opening') or 0.08), min_opening=float(payload.get('min_opening') or 0.0),
                      finger_length=float(payload.get('finger_length') or 0.04), friction=float(payload.get('friction') or 0.5), samples=int(payload.get('samples') or grasp.SAMPLES),
                      keep=int(payload.get('keep') or grasp.KEEP), reachable_only=payload.get('reachable_only', True) is not False)


def _map(root, payload, stop=None, progress=None):
    from mtstudio.robotics import navigation
    robot, station, source_path = _load(root, payload, progress, scene=False)
    saved = station.get('navigation') or {}
    settings = {'cell': float(payload.get('cell') or saved.get('cell') or navigation.CELL), 'band': list(payload.get('band') or saved.get('band') or navigation.BAND),
                'margin': float(payload.get('margin') if payload.get('margin') is not None else saved.get('margin', 0.5)), 'without': list(payload.get('without') or saved.get('without') or [])}
    key = (_mark(station), repr(settings), robot.key)
    held = _kept(source_path, 'map')
    if held is not None and held[0] == key and not payload.get('fresh'):
        return held[1], station
    made = navigation.occupancy(robot, station, settings['cell'], settings['band'], settings['margin'], settings['without'], stop=stop, progress=progress)
    made['settings'] = settings
    _keep(source_path, 'map', (key, made))
    return made, station


def nav_map(root, payload, stop=None, progress=None):
    from mtstudio.robotics import navigation
    made, _ = _map(root, payload, stop, progress)
    return navigation.summary(made)


def _robot_size(payload, station):
    saved = station.get('navigation') or {}
    return float(payload.get('radius') if payload.get('radius') is not None else saved.get('radius', 0.25)), float(payload.get('keep_off') if payload.get('keep_off') is not None else saved.get('keep_off', 0.3))


def _xy(value, what):
    return robots.numbers(value, 2, f'{what} ([x, y] in metres)')


def nav_route(root, payload, stop=None, progress=None):
    from mtstudio.robotics import navigation
    made, station = _map(root, payload, stop, progress)
    radius, keep_off = _robot_size(payload, station)
    stops = payload.get('stops')
    if stops:
        if not isinstance(stops, list):
            raise ValueError('stops is a list of points [x, y] or of {"name", "at": [x, y]}')
        rows = [{'name': row.get('name'), 'at': _xy(row.get('at'), f'stop {n + 1}')} if isinstance(row, dict) else {'name': None, 'at': _xy(row, f'stop {n + 1}')}
                for n, row in enumerate(stops)]      # a plain point is a stop too: it failed with an error about a list (found on the hall example)
        out = navigation.tour(made, _xy(payload.get('start'), 'start'), rows, radius, keep_off, back=bool(payload.get('back')), stop=stop)
    else:
        out = navigation.route(made, _xy(payload.get('start'), 'start'), _xy(payload.get('goal'), 'goal'), radius, keep_off, stop=stop)
    if out.get('found') and payload.get('drive', True) is not False:
        out['drive'] = navigation.drive(out['path'], speed=float(payload.get('speed') or 0.8), turn_rate=float(payload.get('turn_rate') or 90.0),
                                        acceleration=float(payload.get('acceleration') or 0.6), look_ahead=float(payload.get('look_ahead') or 0.4), map_=made, radius=radius)
    out['radius'] = radius
    return out


def nav_export(root, payload, stop=None, progress=None):
    import io
    import zipfile
    from mtstudio.robotics import navigation
    made, _ = _map(root, payload, stop, progress)
    name = Path(_source(payload)).stem.lower().replace(' ', '_') + '_map'
    files = navigation.nav2_files(made, name, payload.get('route') or None)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as archive:
        for path, body in sorted(files.items()):
            archive.writestr(path, body if isinstance(body, bytes) else body.encode('utf-8'))
    return _zip({'zip': buffer.getvalue(), 'files': files, 'rows': made['rows'], 'columns': made['columns'], 'cell': made['cell']}, f'{name}.zip')


def _sensor(station, payload, kind):
    sensor = payload.get('sensor')
    if isinstance(sensor, str):
        found = next((row for row in station['sensors'] if row['name'] == sensor), None)
        if found is None:
            raise ValueError(f'No sensor called {sensor!r}. Sensors: ' + (', '.join(row['name'] for row in station['sensors']) or 'none yet'))
        sensor = found
    if not isinstance(sensor, dict):
        raise ValueError(f'sensor is the name of a saved sensor, or a {kind}: {{"at": [x, y, z], "rpy": [roll, pitch, yaw], ...}}')
    return {**sensor, 'kind': kind}


def sense_lidar(root, payload, stop=None, progress=None):
    from mtstudio.robotics import sensors
    robot, station, _ = _load(root, payload, progress)
    return sensors.lidar(robot, _sensor(station, payload, 'lidar'), payload.get('values') or {}, seed=int(payload.get('seed') or 0))


def sense_depth(root, payload, stop=None, progress=None):
    from mtstudio.robotics import sensors
    robot, station, _ = _load(root, payload, progress)
    return sensors.depth(robot, _sensor(station, payload, 'camera'), payload.get('values') or {})


def sense_imu(root, payload, stop=None, progress=None):
    from mtstudio.robotics import sensors
    robot, station, source_path = _load(root, payload, progress, scene=False)
    frames = payload.get('frames') or _run_of(root, payload, robot, station, source_path, stop, progress)['frames']
    sensor = _sensor(station, payload, 'imu') if payload.get('sensor') else {'kind': 'imu'}
    return sensors.imu(robot, frames, payload.get('body') or None, sensor, seed=int(payload.get('seed') or 0))


def sense_hand_eye(root, payload, stop=None, progress=None):
    from mtstudio.robotics import sensors
    return sensors.hand_eye(payload.get('samples'), str(payload.get('camera') or 'on tool'))


def sense_hand_eye_example(root, payload, stop=None, progress=None):
    """Samples that agree with each other, to try the calibration with."""
    from mtstudio.robotics import sensors
    return sensors.example_samples(str(payload.get('camera') or 'on tool'), int(payload.get('count') or 6))


def learn_episodes(root, payload, stop=None, progress=None):
    from mtstudio.robotics import learning
    robot, station, source_path = _load(root, payload, progress, scene=False)
    recorded = learning.episodes(robot, station, _program(station, payload), count=int(payload.get('count') or 20), shift=float(payload.get('shift', 0.01)),
                                 turn=float(payload.get('turn') or 0.0), things=payload.get('things') or None, seed=int(payload.get('seed') or 0), stop=stop, progress=progress)
    _keep(source_path, 'episodes', recorded)
    return {**{key: value for key, value in recorded.items() if key != 'episodes'}, 'parquet': learning.have_parquet(),
            'episodes': [{'ok': row['ok'], 'why': row['why'], 'moved': row['moved'], 'duration': row['duration'], 'frames': len(row['states'])} for row in recorded['episodes']]}


def learn_dataset(root, payload, stop=None, progress=None):
    from mtstudio.robotics import learning
    source_path = _source(payload)
    recorded = _kept(source_path, 'episodes')
    if recorded is None:
        raise ValueError('Record episodes first (Train > Record episodes): the dataset is written from them')
    out = learning.write_dataset(recorded, robot_type=Path(source_path).stem, only_successes=payload.get('only_successes', True) is not False)
    return _zip(out, f"{Path(source_path).stem.lower()}_{recorded['task'].replace(' ', '_')}_dataset.zip")


def learn_gym(root, payload, stop=None, progress=None):
    from mtstudio.robotics import learning
    robot, station, _ = _load(root, payload, progress, scene=False)
    out = learning.gym_environment(robot, station, arm=payload.get('arm') or None, goals=int(payload.get('goals') or 64), tolerance=float(payload.get('tolerance') or 0.02),
                                   steps=int(payload.get('steps') or 400), mass_spread=float(payload.get('mass_spread', 0.1)), damping_spread=float(payload.get('damping_spread', 0.3)))
    return _zip(out, f"{out['name']}_gym.zip")


def ros_test(root, payload, stop=None, progress=None):
    from mtstudio.robotics import ros
    state = ros.read_joint_states(payload.get('address'), str(payload.get('topic') or '/joint_states'), timeout=float(payload.get('timeout') or 4.0))
    out = {'connected': True, 'joints': state['names'], 'positions': state['positions']}
    if payload.get('source_path') or payload.get('path'):
        robot, _, _ = _load(root, payload, progress, scene=False)
        out['matched'] = [name for name in robot.order if str((payload.get('names') or {}).get(name, name)) in state['names']]
        out['unmatched'] = [name for name in robot.order if name not in out['matched']]
    return out


def ros_trajectory(root, payload, stop=None, progress=None):
    from mtstudio.robotics import ros
    robot, station, source_path = _load(root, payload, progress, scene=False)
    run = _run_of(root, payload, robot, station, source_path, stop, progress)
    if not run['ok']:
        raise ValueError('The program does not run offline, so it is not sent: ' + run.get('why', ''))
    message = ros.joint_trajectory(run, robot, payload.get('names') or None, points=int(payload.get('points') or 200))
    out = {'message': message, 'points': len(message['points']), 'duration': run['duration'], 'type': ros.JOINT_TRAJECTORY}
    if payload.get('send'):
        if payload.get('confirm') != 'move the robot':
            raise ValueError('Sending moves a real robot. Confirm in the Studio window first.')
        out.update(ros.publish(payload.get('address'), str(payload.get('topic') or ''), message))
    return out


def live_start(root, payload, stop=None, progress=None):
    from mtstudio.robotics import live
    robot, station, source_path = _load(root, payload, progress)
    source = str(payload.get('source') or 'program')
    frames = None
    if source == 'program':
        base = robots.load(root, source_path)
        frames = [[frame[0], frame[1]] for frame in _run_of(root, payload, base, station, source_path, stop, progress)['frames']]
    return live.LINK.start(robot, source, address=payload.get('address') or '', topic=str(payload.get('topic') or '/joint_states'), arm=payload.get('arm') or None,
                           names=payload.get('names') or None, signs=payload.get('signs'), offsets=payload.get('offsets'), frames=frames, tcp=_tcp(station, robot, payload))


def live_stop(root, payload, stop=None, progress=None):
    from mtstudio.robotics import live
    return live.LINK.close()


def live_state(root, payload, stop=None, progress=None):
    from mtstudio.robotics import live
    return live.LINK.state()


def time_path(root, payload, stop=None, progress=None):
    from mtstudio.robotics import trajectory
    robot, station, _ = _load(root, payload, progress)
    waypoints = payload.get('waypoints')
    if not waypoints and payload.get('poses'):
        waypoints = []
        for name in payload['poses']:
            found = stations.named(station, name)
            if found is None or found[0] != 'pose':
                raise ValueError(f'No pose called {name!r}')
            waypoints.append(found[1]['values'])
    if not isinstance(waypoints, list) or len(waypoints) < 2:
        raise ValueError('Timing needs at least two poses: waypoints ([{joint: value}]) or the names of saved poses')
    out = trajectory.time_path(robot, waypoints, arm=payload.get('arm') or None, limits=station['limits'], speed=float(payload.get('speed') or 1.0),
                               mode=str(payload.get('mode') or 'stops'), fps=25)
    start = robot.to_values(robot.to_q(waypoints[0]))
    out['play'] = _play(robot, [[t, {**start, **values}] for t, values in out['frames']], payload.get('arm') or None, _tcp(station, robot, payload))
    return out


TOOLS = {
    'robot': robot_overview, 'station': station_get, 'station/save': station_save, 'fk': fk, 'ik': ik,
    'reach/envelope': reach_envelope, 'reach/plane': reach_plane, 'reach/targets': reach_targets,
    'plan/path': plan_path, 'plan/linear': plan_linear, 'time': time_path,
    'program/run': program_run, 'program/export': program_export, 'program/pick_place': program_pick_place,
    'describe/export': describe_export, 'import': robot_import, 'control/holding': control_holding, 'control/track': control_track,
    'cell/place_base': cell_place_base, 'cell/separation': cell_separation, 'grasp/plan': grasp_plan,
    'nav/map': nav_map, 'nav/route': nav_route, 'nav/export': nav_export,
    'sense/lidar': sense_lidar, 'sense/depth': sense_depth, 'sense/imu': sense_imu, 'sense/hand_eye': sense_hand_eye, 'sense/hand_eye_example': sense_hand_eye_example,
    'learn/episodes': learn_episodes, 'learn/dataset': learn_dataset, 'learn/gym': learn_gym,
    'ros/test': ros_test, 'ros/trajectory': ros_trajectory, 'live/start': live_start, 'live/stop': live_stop, 'live/state': live_state,
}


def run_tool(root, name, payload, stop=None, progress=None) -> dict:
    if name not in TOOLS:
        raise KeyError(name)
    if not isinstance(payload, dict):
        raise ValueError('The request body is a JSON object')
    return _plain(TOOLS[name](root, payload, stop, progress))


def _plain(value):
    """Numpy values as plain JSON ones."""
    if isinstance(value, dict):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, float) and value != value:
        return None
    return value


# ---------------------------------------------------------------- one job at a time, with Stop
def start(root, payload) -> dict:
    global _job, _ticket, _stop
    name = str((payload or {}).get('tool') or '')
    if name not in TOOLS:
        raise ValueError('tool is one of ' + ', '.join(sorted(TOOLS)))
    with _lock:
        _stop.set()      # a job still going for an older request is not wanted any more
        _stop = stop = threading.Event()
        _ticket += 1
        ticket = _ticket
        _job = {'state': 'running', 'ticket': ticket, 'tool': name, 'source_path': payload.get('source_path'), 'stage': 'starting'}

    def progress(stage):
        with _lock:
            if _job.get('ticket') == ticket:
                _job['stage'] = str(stage)

    def work():
        global _job
        try:
            outcome = {'state': 'done', 'result': run_tool(root, name, payload, stop, progress)}
        except InterruptedError:
            outcome = {'state': 'stopped'}
        except (ValueError, OSError, KeyError) as error:
            outcome = {'state': 'failed', 'error': str(error)}
        except Exception as error:      # a tool must never take the job slot down with it
            outcome = {'state': 'failed', 'error': f'{type(error).__name__}: {error}'}
        with _lock:
            if _job.get('ticket') == ticket:
                _job = {**outcome, 'ticket': ticket, 'tool': name, 'source_path': payload.get('source_path')}

    threading.Thread(target=work, daemon=True, name=f'robotics-{name}').start()
    return {'state': 'running', 'ticket': ticket, 'tool': name}


def status() -> dict:
    with _lock:
        return dict(_job)


def cancel() -> dict:
    _stop.set()
    return status()


def handle_get(root, path, query):
    if path == '/api/robotics/job/status':
        return status()
    if path == '/api/robotics/live/state':
        return run_tool(root, 'live/state', {})
    if path == '/api/robotics/station':
        return run_tool(root, 'station', dict(query))
    if path == '/api/robotics/ready':      # whether a model's robot is ready without building its parts (the page says "about a minute" from this)
        return {'ready': robots.is_cached(root, _source(dict(query))), 'available': robots.available(), 'needs': None if robots.available() else robots.NEEDS_MUJOCO}
    raise KeyError(path)


def handle_post(root, path, payload):
    if path == '/api/robotics/job/start':
        return start(root, payload)
    if path == '/api/robotics/job/cancel':
        return cancel()
    name = path[len('/api/robotics/'):]
    return run_tool(root, name, payload)
