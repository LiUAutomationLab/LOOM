"""The Robotics workspace for agents: what a person does on its pages, as tools.

    robot.describe        the joints, arms, reach and mass of a model, and its station (tool point, poses, targets, scene, programs)
    robot.station_save    keep station fields: the tool point, joint limits, poses, targets, the scene, programs, sensors
    robot.forward         where the tool is for joint values, and what the arm runs into there
    robot.solve           joint values that put the tool at a point (and pointing a way), or why it cannot be reached
    robot.reach           the reach envelope, the reach at one height, or a check of the saved targets
    robot.plan            a way from one pose to a pose or target: around obstacles, or with the tool on a straight line
    robot.pick_place      make and keep the targets and program of one pick and one place
    robot.program_run     play a program offline: each step, what stops it, the cycle time
    robot.program_export  the program as robot code: URScript, RAPID, KRL, or a table
    robot.grasps          where a two-finger gripper can take hold of a thing
    robot.loads           what the joints must hold, and how well a controller follows a program
    robot.cell            where to stand the robot to reach its targets, or the safety distance of a guard
    robot.navigate        the floor map of the model, and a route across it for a mobile robot
    robot.sense           what a lidar, a depth camera or an inertial unit would read, or a camera-to-tool calibration
    robot.episodes        play a program many times with the work misplaced: how often it still works
    robot.export          write a robot description (URDF, MJCF, SDF, ROS 2 package), a dataset or a training environment to the project
    robot.ros_message     a program as a ROS 2 JointTrajectory message (built, never sent)
    robot.import          a URDF or MuJoCo file's text as a new MT model in a project

They call the same table the Studio window calls (`mtstudio/studio/studio_robotics.py`), so an agent and a person get the same answers.
An agent cannot move a real robot: sending a trajectory is a button in the Studio window with a confirmation, and has no tool here.
Lengths are metres, angles degrees, joint values as the model's parameters read.
"""
from __future__ import annotations

import base64
from pathlib import Path

from mtstudio.harness.tools import Param, Tool, ToolError, model_path, register, result, source

TOOLS = ['robot.describe', 'robot.station_save', 'robot.forward', 'robot.solve', 'robot.reach', 'robot.plan', 'robot.pick_place', 'robot.program_run',
         'robot.program_export', 'robot.grasps', 'robot.loads', 'robot.cell', 'robot.navigate', 'robot.sense', 'robot.episodes', 'robot.export', 'robot.ros_message', 'robot.import']
HEAVY = ('frames', 'points', 'play', 'poses', 'bodies', 'depth', 'cells', 'tool_path', 'ranges', 'accel', 'gyro', 'times', 'rotation', 'places', 'file', 'listing', 'waypoints')
MODEL = Param('source_path', 'string', 'The saved model, such as User Library/Robotics/UR10e.mt')
ARM = Param('arm', 'string', 'The arm, when the model has more than one (robot_describe lists them)', False)
VALUES = Param('values', 'object', 'Joint values to start from, {joint: number} in the model\'s units (default: as drawn)', False, default={})


def _call(context, tool, source_path, /, **payload):
    from mtstudio.studio import studio_robotics
    model_path(context, source_path)
    try:
        return studio_robotics.run_tool(context.root, tool, {'source_path': str(source_path).replace('\\', '/'), **{k: v for k, v in payload.items() if v not in (None, '', {}, [])}})
    except (ValueError, OSError) as error:
        raise ToolError(str(error), hint='robot_describe(source_path) lists the joints, arms, poses, targets, things and programs to name.') from None


def _brief(value, depth=0):
    """A tool answer without what only the 3D view needs (frames, clouds, pictures): counts stand in for them."""
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            if key in HEAVY and isinstance(item, (list, dict)) and not (isinstance(item, list) and all(isinstance(row, str) for row in item)):
                out[f'{key}_count'] = len(item)      # a list of names is kept: it is what the next call takes
            else:
                out[key] = _brief(item, depth + 1)
        return out
    if isinstance(value, list):
        if len(value) > 40 and depth > 0:
            return [_brief(item, depth + 1) for item in value[:40]] + [f'... {len(value) - 40} more']
        return [_brief(item, depth + 1) for item in value]
    return value


def _done(data, source_path, title='Robot'):
    return result(_brief(data), [source('model', str(source_path), title)])


def _describe(context, source_path: str):
    out = _call(context, 'robot', source_path)
    station = out.pop('station', {})
    out['station'] = {'saved': bool(station.get('saved')), 'arms': station.get('arms'), 'limits': station.get('limits'), 'poses': [row['name'] for row in station.get('poses', [])],
                      'targets': [{'name': row['name'], 'position': row.get('position')} for row in station.get('targets', [])],
                      'scene': station.get('scene'), 'programs': [{'name': row['name'], 'steps': len(row['steps'])} for row in station.get('programs', [])],
                      'sensors': [{'name': row['name'], 'kind': row['kind']} for row in station.get('sensors', [])]}
    out.pop('collision_table', None)
    return _done(out, source_path)


def _station_save(context, source_path: str, changes: dict):
    out = _call(context, 'station/save', source_path, changes=changes)
    return _done({'saved': True, 'path': out.get('path'), 'poses': [row['name'] for row in out['poses']], 'targets': [row['name'] for row in out['targets']],
                  'programs': [row['name'] for row in out['programs']], 'things': [row['name'] for row in out['scene']['objects']],
                  'sensors': [row['name'] for row in out['sensors']]}, source_path, 'Station')


def _forward(context, source_path: str, values: dict = None, arm: str = ''):
    return _done(_call(context, 'fk', source_path, values=values or {}, arm=arm), source_path)


def _solve(context, source_path: str, position: list = None, rpy: list = None, approach: list = None, target: str = '', values: dict = None, arm: str = ''):
    if not position and not target:
        raise ToolError('Give the point to reach (position: [x, y, z] in metres) or the name of a saved target.')
    return _done(_call(context, 'ik', source_path, position=position, rpy=rpy, approach=approach, target=target, values=values or {}, arm=arm), source_path)


def _reach(context, source_path: str, what: str = 'targets', height: float = 0.0, arm: str = ''):
    if what == 'envelope':
        out = _call(context, 'reach/envelope', source_path, arm=arm)
    elif what == 'plane':
        out = _call(context, 'reach/plane', source_path, arm=arm, height=float(height))
    else:
        out = _call(context, 'reach/targets', source_path, arm=arm)
    return _done(out, source_path)


def _plan(context, source_path: str, goal: str = '', to: dict = None, kind: str = 'around', values: dict = None, clearance: float = 0.0, arm: str = ''):
    if not goal and not to:
        raise ToolError('Give the goal: the name of a saved pose or target (goal), or `to`: {"values": {...}} or {"position": [x, y, z], "approach": [...]}.')
    out = _call(context, 'plan/linear' if kind == 'linear' else 'plan/path', source_path, goal=to or goal, values=values or {}, clearance=float(clearance or 0.0), arm=arm)
    out['waypoint_count'] = len(out.get('waypoints') or [])
    if out.get('waypoints'):
        out['last'] = out['waypoints'][-1]
    return _done(out, source_path)


def _pick_place(context, source_path: str, place: dict, thing: str = '', pick: dict = None, name: str = 'pick and place', back_off: float = 0.1, arm: str = ''):
    out = _call(context, 'program/pick_place', source_path, place=place, thing=thing, pick=pick or None, name=name, back_off=float(back_off or 0.1), arm=arm)
    return _done({'program': out['program'], 'targets': out['targets'], 'saved': 'station' in out, 'next': f'robot_program_run(source_path, program="{out["program"]["name"]}")'}, source_path, 'Program')


def _program_run(context, source_path: str, program: str = ''):
    out = _call(context, 'program/run', source_path, program=program)
    out['carried'] = sorted(out.pop('objects', None) or {})      # the things the run moves; where they go each frame is for the 3D view
    out['steps'] = [{key: step[key] for key in ('n', 'label', 'ok', 'seconds', 'why', 'warnings') if key in step and step[key] not in ([], None)} for step in out['steps']]
    return _done(out, source_path, 'Program run')


def _program_export(context, source_path: str, language: str = 'urscript', program: str = '', signs: list = None, offsets: list = None):
    out = _call(context, 'program/export', source_path, language=language, program=program, signs=signs or None, offsets=offsets or None)
    return result({'language': out['language'], 'label': out['label'], 'ran_offline': out['ok'], 'cycle_time': out['duration'], 'notes': out['notes'],
                   'files': [{'name': row['name'], 'text': row['text'] if len(row['text']) < 12000 else row['text'][:12000] + '\n... (cut: the Studio window saves the whole file)'} for row in out['files']]},
                  [source('model', str(source_path), 'Robot program')])


def _grasps(context, source_path: str, thing: str, max_opening: float = 0.08, finger_length: float = 0.04, friction: float = 0.5, arm: str = ''):
    return _done(_call(context, 'grasp/plan', source_path, thing=thing, max_opening=float(max_opening), finger_length=float(finger_length), friction=float(friction), arm=arm), source_path)


def _loads(context, source_path: str, what: str = 'holding', values: dict = None, program: str = '', payload: float = -1.0, bandwidth: float = 5.0):
    carried = None if payload is None or float(payload) < 0 else float(payload)
    if what == 'track':
        out = _call(context, 'control/track', source_path, program=program, bandwidth=float(bandwidth), **({'payload': carried} if carried is not None else {}))
    else:
        out = _call(context, 'control/holding', source_path, values=values or {}, worst=(what == 'worst'), **({'payload': carried} if carried is not None else {}))
    return _done(out, source_path)


def _cell(context, source_path: str, what: str = 'base', span: float = 0.6, cells: int = 7, guard: str = 'light curtain', stopping_time: float = 0.5, response_time: float = 0.03,
          resolution_mm: float = 14.0, field_height_mm: float = 300.0, arm: str = ''):
    if what == 'safety':
        out = _call(context, 'cell/separation', source_path, guard=guard, stopping_time=float(stopping_time), response_time=float(response_time), resolution_mm=float(resolution_mm),
                    field_height_mm=float(field_height_mm), arm=arm)
        out.pop('guards', None)
    else:
        out = _call(context, 'cell/place_base', source_path, span=float(span), cells=int(cells), arm=arm)
        out['good_places'] = [row for row in out['places'] if row['reached'] == out['targets']][:12]
    return _done(out, source_path)


def _navigate(context, source_path: str, start: list = None, goal: list = None, stops: list = None, radius: float = 0.25, cell: float = 0.05, speed: float = 0.8, back: bool = False):
    if not start:
        out = _call(context, 'nav/map', source_path, cell=float(cell))
        out['next'] = 'Give start and goal ([x, y] in metres, inside the map) for a route.'
        return _done(out, source_path, 'Map')
    out = _call(context, 'nav/route', source_path, start=start, goal=goal, stops=stops or None, radius=float(radius), cell=float(cell), speed=float(speed), back=bool(back))
    if isinstance(out.get('drive'), dict):
        out['drive'] = {key: value for key, value in out['drive'].items() if key != 'frames'}
    return _done(out, source_path, 'Route')


def _sense(context, source_path: str, what: str = 'lidar', sensor: str = '', sensor_def: dict = None, values: dict = None, program: str = '', samples: list = None, camera: str = 'on tool'):
    sensor = sensor_def or sensor
    if what == 'hand_eye':
        out = _call(context, 'sense/hand_eye', source_path, samples=samples or [], camera=camera)
    elif what == 'imu':
        out = _call(context, 'sense/imu', source_path, program=program, sensor=sensor or None)
    else:
        if not sensor:
            raise ToolError('Give the sensor: the name of a saved one, or {"at": [x, y, z], "rpy": [roll, pitch, yaw]}.')
        out = _call(context, 'sense/depth' if what == 'camera' else 'sense/lidar', source_path, sensor=sensor, values=values or {})
    return _done(out, source_path, 'Sensor')


def _episodes(context, source_path: str, program: str = '', count: int = 20, shift: float = 0.01, turn: float = 0.0):
    out = _call(context, 'learn/episodes', source_path, program=program, count=int(count), shift=float(shift), turn=float(turn))
    out['episodes'] = [row for row in out['episodes'] if not row['ok']][:10]
    return _done(out, source_path, 'Episodes')


EXPORTS = {'urdf': ('describe/export', {'format': 'urdf'}), 'mjcf': ('describe/export', {'format': 'mjcf'}), 'sdf': ('describe/export', {'format': 'sdf'}),
           'ros2': ('describe/export', {'format': 'ros2'}), 'dataset': ('learn/dataset', {}), 'gym': ('learn/gym', {}), 'map': ('nav/export', {})}


def _export(context, source_path: str, what: str = 'urdf'):
    if what not in EXPORTS:
        raise ToolError('what is one of ' + ', '.join(EXPORTS) + '.')
    name, extra = EXPORTS[what]
    out = _call(context, name, source_path, **extra)
    from mtstudio.robotics import station
    folder = station.path_of(context.root, str(source_path).replace('\\', '/')).parent / 'exports'
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / out['file']['name']
    target.write_bytes(base64.b64decode(out['file']['base64']))
    where = target.resolve().relative_to(Path(context.root).resolve()).as_posix()
    return result({'written': where, 'bytes': out['file']['bytes'], 'holds': out['listing'][:30], 'notes': out.get('notes', []),
                   **{key: out[key] for key in ('links', 'joints', 'tools', 'episodes', 'frames', 'format', 'env_id', 'rows', 'columns') if key in out}},
                  [source('doc', where, 'Export')])


def _ros_message(context, source_path: str, program: str = '', names: dict = None):
    out = _call(context, 'ros/trajectory', source_path, program=program, names=names or None)
    message = out['message']
    return result({'type': out['type'], 'joint_names': message['joint_names'], 'points': out['points'], 'duration': out['duration'], 'first': message['points'][0], 'last': message['points'][-1],
                   'note': 'Built, not sent. A person sends it from Program > Send to robot in the Studio window, after a confirmation.'}, [source('model', str(source_path), 'Trajectory message')])


def _import(context, text: str, name: str = '', project: str = ''):
    from mtstudio.harness.file_tools import _project, created
    from mtstudio.robotics import importer
    folder = f'User Library/{_project(context, project)}/Imported'      # the agent's own project only (file_tools._project refuses another)
    try:
        out = importer.save(context.root, text, str(name or '').strip() or None, folder=folder)
    except (ValueError, OSError) as error:
        raise ToolError(str(error), hint='Give the whole text of a .urdf file or a MuJoCo .xml file. Mesh files are not read; a xacro file is run through xacro first.') from None
    created(context)[out['path']] = (Path(context.root) / out['path']).read_text(encoding='utf-8')
    context.forget('library')
    return result({**out, 'next': f"robot_describe(source_path=\"{out['path']}\") reads it as a robot; open it with file_switch to change its solids."}, [source('model', out['path'], out['name'])])


def register_all():
    register(Tool('robot.describe', 'Describe the robot', 'The robot a model is: its joints with their stops, its arms with their reach, masses, and its station (tool point, limits, saved poses, '
                  'targets, things in the scene, programs, sensors). Start here: the other robot tools take the names this one lists. The first call on a file builds its parts (up to a minute).',
                  (MODEL,), _describe, returns='{joints, arms, reach, bodies, mass_kg, station: {poses, targets, scene, programs, sensors}, notes}',
                  example='robot_describe(source_path="User Library/Robotics/UR10e.mt")'))
    register(Tool('robot.station_save', 'Keep the station', 'Keep the robot\'s set-up beside its model. `changes` holds whole fields: arms {arm: {tcp: {xyz, rpy}, payload_kg}}, limits {joint: {speed, '
                  'acceleration, torque}}, poses [{name, values}], targets [{name, position, rpy | approach}], scene {floor, objects: [{name, kind: box|cylinder|sphere, size, at, rpy}]}, programs '
                  '[{name, arm, start, steps}], sensors. One row of a list: {"set": {"poses": {...}}}; take one out: {"remove": {"poses": "name"}}. A program step is {"do": "move", "kind": '
                  '"joint"|"linear"|"around", "to": name}, {"do": "gripper", "state": "open"|"close"}, {"do": "attach"|"detach", "object": thing}, {"do": "wait", "seconds": n}.',
                  (MODEL, Param('changes', 'object', 'The fields to keep, as described')), _station_save, access='act', returns='{saved, path, poses, targets, programs, things, sensors}',
                  example='robot_station_save(source_path="User Library/Robotics/UR10e.mt", changes={"set": {"poses": {"name": "ready", "values": {"q2": -90, "q3": 90}}}})'))
    register(Tool('robot.forward', 'Tool pose for joint values', 'Where the arm\'s tool point is for joint values, which way it points, joints outside their stops, what the arm runs into there, and '
                  'how near a singularity the pose is.', (MODEL, VALUES, ARM), _forward, returns='{position, rpy, approach, values, outside_limits, collisions, dexterity}', example='robot_forward(source_path="User Library/Robotics/UR10e.mt")'))
    register(Tool('robot.solve', 'Joint values for a tool point', 'Inverse kinematics: joint values that put the tool at a point, pointing along `approach` or turned to `rpy` when given, inside '
                  'the stops and clear of the arm itself and the scene. When it cannot, `why` says what is in the way (out of reach by how much, a stop, a collision).',
                  (MODEL, Param('position', 'array', 'The point [x, y, z] in metres', False, default=[], items='number'), Param('rpy', 'array', 'Tool turn [roll, pitch, yaw] in degrees', False, default=[], items='number'),
                   Param('approach', 'array', 'Or only the way the tool points, a direction [x, y, z]', False, default=[], items='number'), Param('target', 'string', 'Or the name of a saved target', False),
                   VALUES, ARM), _solve, returns='{reached, values, position_error, why, dexterity, collisions}',
                  example='robot_solve(source_path="User Library/Robotics/UR10e.mt", position=[-0.6, 0.2, 0.4], approach=[0, 0, -1])'))
    register(Tool('robot.reach', 'Reach', 'what="targets": every saved target solved, reached or why not. what="envelope": how far the tool reaches, the box it stays in, the share of poses that '
                  'collide or are near a singularity. what="plane": the area reached at one height with the tool pointing down.',
                  (MODEL, Param('what', 'string', 'targets, envelope or plane', False, ('targets', 'envelope', 'plane'), 'targets'), Param('height', 'number', 'The height for plane, metres', False, default=0.0), ARM),
                  _reach, returns='targets: {targets: [{name, reached, why}], reached, of}; envelope: {reach, box, volume_m3, colliding_share}; plane: {reached, of, area_m2}', example='robot_reach(source_path="User Library/Robotics/UR10e.mt", what="envelope")'))
    register(Tool('robot.plan', 'Plan a move', 'A way from the start pose to a goal. kind="around" (default) finds a path that runs into nothing (the arm, the scene, what it holds); '
                  'kind="linear" keeps the tool point on a straight line to a target.',
                  (MODEL, Param('goal', 'string', 'The name of a saved pose or target', False), Param('to', 'object', 'Or the goal itself: {"values": {joint: number}} or {"position": [x, y, z], "approach": [x, y, z]}', False, default={}),
                   Param('kind', 'string', 'around or linear', False, ('around', 'linear'), 'around'), VALUES,
                   Param('clearance', 'number', 'Distance to keep from everything, metres', False, default=0.0), ARM), _plan, returns='{found, why, waypoint_count, last, duration, direct | length}', example='robot_plan(source_path="User Library/Robotics/UR10e.mt", goal="home")'))
    register(Tool('robot.pick_place', 'Make a pick and place', 'Make the four targets and the program of one pick and one place (above, straight down, grip, back up, across, down, let go, back up) '
                  'and keep them in the station. `thing` is a thing in the scene to pick from above; or give `pick` as a target. `place` is {"position": [x, y, z], "approach": [0, 0, -1]}.',
                  (MODEL, Param('place', 'object', 'Where to put it down'), Param('thing', 'string', 'The thing in the scene to pick', False), Param('pick', 'object', 'Or the pick target', False, default={}),
                   Param('name', 'string', 'The program\'s name', False, default='pick and place'), Param('back_off', 'number', 'How far above to start, metres', False, default=0.1), ARM),
                  _pick_place, access='act', returns='{program, targets, saved, next}'))
    register(Tool('robot.program_run', 'Run a program offline', 'Play a saved program without a robot: every move checked for reach, stops and collisions and timed inside the joint limits. Says '
                  'which step stops it and why, warnings (a singularity, a slowed line), the cycle time and how far the tool travels.',
                  (MODEL, Param('program', 'string', 'The program (default: the only one)', False)), _program_run, returns='{ok, why, duration, steps: [{n, label, ok, seconds, why, warnings}], tool_travel}', example='robot_program_run(source_path="User Library/Robotics/UR10e.mt")'))
    register(Tool('robot.program_export', 'Robot code', 'A program that runs offline, written as robot code: urscript (Universal Robots), rapid (ABB), krl (KUKA), csv or json. The text says it '
                  'has not run on a controller. `signs` and `offsets` (one per axis) turn the model\'s joint values into the robot\'s when its axes count differently.',
                  (MODEL, Param('language', 'string', 'urscript, rapid, krl, csv or json', False, ('urscript', 'rapid', 'krl', 'csv', 'json'), 'urscript'), Param('program', 'string', 'The program', False),
                   Param('signs', 'array', '1 or -1 per axis', False, default=[], items='number'), Param('offsets', 'array', 'Added per axis, in the model\'s units', False, default=[], items='number')),
                  _program_export, returns='{language, ran_offline, cycle_time, notes, files: [{name, text}]}', example='robot_program_export(source_path="User Library/Robotics/UR10e.mt", language="urscript")'))
    register(Tool('robot.grasps', 'Grasp candidates', 'Where a two-finger gripper can hold a thing (a thing in the scene, or a part of the model): pairs of opposite faces within the friction '
                  'cone, no wider than the gripper opens, that the arm reaches. Best first, as tool targets.',
                  (MODEL, Param('thing', 'string', 'The thing to hold'), Param('max_opening', 'number', 'How wide the gripper opens, metres', False, default=0.08),
                   Param('finger_length', 'number', 'Finger length, metres', False, default=0.04), Param('friction', 'number', 'Friction between finger and thing', False, default=0.5), ARM),
                  _grasps, returns='{grasps: [{name, position, rpy, approach, closing, width, score, reached}], why}', example='robot_grasps(source_path="User Library/Robotics/UR10e.mt", thing="box")'))
    register(Tool('robot.loads', 'Joint loads and tracking', 'what="holding": the torque each joint holds against gravity at a pose. "worst": the largest over many poses (to size a drive). '
                  '"track": follow a program with a computed-torque controller in MuJoCo: each joint\'s largest error and peak torque, and how far the tool strays.',
                  (MODEL, Param('what', 'string', 'holding, worst or track', False, ('holding', 'worst', 'track'), 'holding'), VALUES, Param('program', 'string', 'The program, for track', False),
                   Param('payload', 'number', 'What the arm carries, kg (default: the station\'s)', False, default=-1.0), Param('bandwidth', 'number', 'Controller stiffness, Hz', False, default=5.0)),
                  _loads, returns='holding: {joints: [{joint, load, unit, limit, share}], over}; track: {joints: [{joint, max_error, peak_load, at_limit}], tool_error}', example='robot_loads(source_path="User Library/Robotics/UR10e.mt", what="holding")'))
    register(Tool('robot.cell', 'Cell layout', 'what="base": try the robot at a grid of places and count the saved targets it reaches from each; the best place is "move the robot by dx, dy". '
                  'what="safety": the least distance between a guard and the robot by ISO 13855 (S = K x T + C) and the radius to keep clear. A first figure, not a risk assessment.',
                  (MODEL, Param('what', 'string', 'base or safety', False, ('base', 'safety'), 'base'), Param('span', 'number', 'How far to try each way, metres', False, default=0.6),
                   Param('cells', 'integer', 'Places each way', False, default=7), Param('guard', 'string', 'light curtain, scanner or two-hand', False, ('light curtain', 'scanner', 'two-hand'), 'light curtain'),
                   Param('stopping_time', 'number', 'The robot\'s stopping time, s', False, default=0.5), Param('response_time', 'number', 'The guard\'s response time, s', False, default=0.03),
                   Param('resolution_mm', 'number', 'Light curtain resolution, mm', False, default=14.0), Param('field_height_mm', 'number', 'Scanner field height, mm', False, default=300.0), ARM),
                  _cell, returns='base: {best, here, good_places, all_reached_places, tried}; safety: {S_mm, steps, reach, keep_clear_radius, note}', example='robot_cell(source_path="User Library/Robotics/UR10e.mt", what="base")'))
    register(Tool('robot.navigate', 'Map and route', 'The floor map of a model (a hall, a cell: its parts and the scene between 0.05 and 1.5 m high, as a grid) and, with start and goal, the '
                  'shortest route for a round robot and a drive along it (time, how far it strays). `stops` [{name, at: [x, y]}] gives a tour in the best order.',
                  (MODEL, Param('start', 'array', '[x, y] in metres', False, default=[], items='number'), Param('goal', 'array', '[x, y] in metres', False, default=[], items='number'),
                   Param('stops', 'array', 'Stops of a tour, instead of goal', False, default=[], items='object'), Param('radius', 'number', 'The robot\'s radius, metres', False, default=0.25),
                   Param('cell', 'number', 'Map square size, metres', False, default=0.05), Param('speed', 'number', 'Drive speed, m/s', False, default=0.8),
                   Param('back', 'boolean', 'A tour ends where it started', False, default=False)),
                  _navigate, returns='map: {rows, columns, cell, origin, size, taken_share}; route: {found, why, path, length, nearest_wall, drive: {duration, strayed, arrived}}', example='robot_navigate(source_path="User Library/Robotics/UR10e.mt", start=[0, 0], goal=[2, 1])'))
    register(Tool('robot.sense', 'Sensor readings', 'What a sensor would read from the model: what="lidar" (ranges and what was hit), "camera" (the parts in view with their boxes in the '
                  'picture, and the pinhole numbers), "imu" (acceleration and turn rate along a program). what="hand_eye": the pose of a camera from samples [{tool: {position, rpy}, marker: {position, rpy}}].',
                  (MODEL, Param('what', 'string', 'lidar, camera, imu or hand_eye', False, ('lidar', 'camera', 'imu', 'hand_eye'), 'lidar'),
                   Param('sensor', 'string', 'A saved sensor\'s name', False), Param('sensor_def', 'object', 'Or the sensor itself: {"at": [x, y, z], "rpy": [r, p, y], ...}', False, default={}), VALUES,
                   Param('program', 'string', 'The program, for imu', False), Param('samples', 'array', 'Calibration samples, for hand_eye', False, default=[], items='object'),
                   Param('camera', 'string', 'on tool or fixed, for hand_eye', False, ('on tool', 'fixed'), 'on tool')), _sense,
                  returns='lidar: {hits, of, nearest, farthest, hit}; camera: {intrinsics, seen, covered}; imu: {peak_accel, peak_g, peak_rate}; hand_eye: {position, rpy, turn_error_deg}', example='robot_sense(source_path="User Library/Robotics/UR10e.mt", what="lidar")'))
    register(Tool('robot.episodes', 'Try a program many times', 'Play a program many times with the things in the scene misplaced a little each time: how often it still works, and what '
                  'stops it when it does not. The tries are kept, for a person to export as a dataset.',
                  (MODEL, Param('program', 'string', 'The program', False), Param('count', 'integer', 'Tries', False, default=20), Param('shift', 'number', 'Misplaced by up to, metres', False, default=0.01),
                   Param('turn', 'number', 'Turned by up to, degrees', False, default=0.0)), _episodes, returns='{succeeded, of, success_share, failures: [{why, count}]}', example='robot_episodes(source_path="User Library/Robotics/UR10e.mt", count=20)'))
    register(Tool('robot.export', 'Write robot files', 'Write a zip into the project (Stations/exports): urdf, mjcf, sdf or ros2 (a ROS 2 description package with MoveIt 2 settings) from the '
                  'model\'s joints and masses; dataset (the tries robot_episodes recorded, laid out like LeRobotDataset v3.0); gym (a Gymnasium reach environment); map (the floor map for Nav2).',
                  (MODEL, Param('what', 'string', 'urdf, mjcf, sdf, ros2, dataset, gym or map', False, tuple(EXPORTS), 'urdf')), _export, access='act', returns='{written, bytes, holds, notes}'))
    register(Tool('robot.ros_message', 'ROS 2 trajectory message', 'A program that runs offline as a trajectory_msgs/JointTrajectory message (radians from the drawn pose, as the exported URDF '
                  'counts them). Built only: an agent cannot send it to a robot.',
                  (MODEL, Param('program', 'string', 'The program', False), Param('names', 'object', '{model joint: the robot\'s joint name}, when they differ', False, default={})), _ros_message,
                  returns='{type, joint_names, points, duration, first, last, note}', example='robot_ros_message(source_path="User Library/Robotics/UR10e.mt")'))
    register(Tool('robot.import', 'Bring a robot in', 'Write a robot description as a new MT model: the text of a URDF, or of a MuJoCo (MJCF) file. Every moving joint becomes a parameter '
                  'with the file\'s stops, and every link its boxes, cylinders and spheres where the file draws them. Mesh files do not come with the text: such a link is drawn from its '
                  'collision shapes, or as a box with its mass and inertia. The model goes into the project\'s Imported folder and never over a file. `notes` says what was stood in for.',
                  (Param('text', 'string', 'The whole text of the .urdf or MuJoCo .xml file'), Param('name', 'string', 'The model\'s name (default: the robot\'s name in the file)', False),
                   Param('project', 'string', 'The project (a folder under User Library) it goes in (default: the project of the open file)', False)), _import, access='act',
                  returns='{path, name, links, joints, notes, joint_names, next}', example='robot_import(text="<robot name=\\"arm\\">...</robot>", project="Robotics")'))


register_all()
