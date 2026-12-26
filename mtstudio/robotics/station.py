"""A robot's set-up, kept beside its model: tool frames, joint limits, named poses, targets, the scene, programs, sensors and the safety figures.

The MT model says what the robot is (its parts and joints). The station says how it is used: where the tool point is, how fast the joints may
turn, the poses and targets a program moves between, what stands around it. It is one JSON file, `<project>/Stations/<Model>.station.json`,
written when something is saved in the Robotics workspace and read by every Robotics tool, so a path planned today avoids the table added
yesterday. A model without a station has the defaults: the tool at the flange, DEFAULT joint limits, an empty scene.
"""
from __future__ import annotations

import json
import math
import threading
from pathlib import Path

from mtstudio.robotics import model as robot_model

VERSION = 1
FOLDER = 'Stations'
FIELDS = ('arms', 'limits', 'poses', 'targets', 'scene', 'programs', 'sensors', 'safety', 'navigation', 'twin')
LISTS = ('poses', 'targets', 'programs', 'sensors')
NAME_LIMIT = 60
_LOCK = threading.Lock()


def path_of(root, source_path) -> Path:
    """Where a model's station is kept: `<project>/Stations/` for a User Library project, else a Stations folder beside the model."""
    source = Path(str(source_path))
    parts = source.parts
    folder = Path(root) / parts[0] / parts[1] if len(parts) > 2 and parts[0] == 'User Library' else Path(root) / source.parent
    return folder / FOLDER / f'{source.stem}.station.json'


def empty(source_path='') -> dict:
    return {'station': VERSION, 'model': str(source_path), 'arms': {}, 'limits': {}, 'poses': [], 'targets': [], 'scene': {'floor': None, 'objects': [], 'attached': []},
            'programs': [], 'sensors': [], 'safety': {}, 'navigation': {}, 'twin': {}}


def load(root, source_path) -> dict:
    """The station of a model (the defaults when none is saved). A file that does not read is reported, not hidden."""
    if not source_path:
        raise ValueError('Open a model first')
    target = path_of(root, source_path)
    station = empty(source_path)
    if not target.is_file():
        return station
    try:
        record = json.loads(target.read_text(encoding='utf-8'))
    except (OSError, ValueError) as error:
        raise ValueError(f'The station file {target.name} does not read ({error}). Fix or delete it: {target}') from None
    if not isinstance(record, dict):
        raise ValueError(f'The station file {target.name} is not a station. Fix or delete it: {target}')
    for field in FIELDS:
        if field in record and isinstance(record[field], type(station[field])):
            station[field] = record[field]
    station['saved'] = True
    return station


def read(root, source_path) -> dict:
    """The station of a model with every field checked, and `saved`: whether a station file stands beside the model (check drops that word)."""
    loaded = load(root, source_path)
    return {**check(loaded, None), **({'saved': True} if loaded.get('saved') else {})}


def _name(value, what) -> str:
    name = str(value or '').strip()
    if not name:
        raise ValueError(f'{what} needs a name')
    if len(name) > NAME_LIMIT:
        raise ValueError(f'{what} name is at most {NAME_LIMIT} characters')
    return name


def _unique(rows, what):
    seen = set()
    for row in rows:
        name = _name(row.get('name') if isinstance(row, dict) else None, what)
        if name in seen:
            raise ValueError(f'Two {what.lower()}s are called {name!r}: give each its own name')
        seen.add(name)


def check(station: dict, robot=None) -> dict:
    """The station as it is saved: every field checked, joints and arms checked against the robot when one is given. Raises ValueError with what to fix."""
    from mtstudio.robotics.reach import check_target
    if not isinstance(station, dict):
        raise ValueError('A station is an object with arms, limits, poses, targets, scene, programs')
    out = empty(station.get('model') or '')
    arms = station.get('arms') or {}
    if not isinstance(arms, dict):
        raise ValueError('arms is {arm name: {"tcp": {"xyz": [x, y, z], "rpy": [r, p, y]}, "tool": name, "payload_kg": number}}')
    for arm, row in arms.items():
        if robot is not None and arm not in robot.arms:
            raise ValueError(f'No arm {arm!r} in this model. Arms: ' + ', '.join(robot.arms))
        if not isinstance(row, dict):
            raise ValueError(f'arms.{arm} is {{"tcp", "tool", "payload_kg"}}')
        kept = {}
        if row.get('tcp'):
            tcp = row['tcp']
            if not isinstance(tcp, dict):
                raise ValueError(f'arms.{arm}.tcp is {{"xyz": [x, y, z] in metres from the flange, "rpy": [roll, pitch, yaw] in degrees}}')
            kept['tcp'] = {'xyz': robot_model.numbers(tcp.get('xyz') or [0, 0, 0], 3, f'The tool point of {arm} (x, y, z in metres from the flange)'),
                           'rpy': robot_model.numbers(tcp.get('rpy') or [0, 0, 0], 3, f'The tool turn of {arm} (roll, pitch, yaw in degrees)')}
            if max(abs(v) for v in kept['tcp']['xyz']) > 5:
                raise ValueError(f'The tool point of {arm} is more than 5 m from the flange: lengths here are metres')
        if row.get('tool'):
            kept['tool'] = str(row['tool'])[:NAME_LIMIT]
        if row.get('payload_kg') not in (None, ''):
            payload = row['payload_kg']
            if isinstance(payload, bool) or not isinstance(payload, (int, float)) or not math.isfinite(payload) or payload < 0:
                raise ValueError(f'The payload of {arm} is a mass in kg, 0 or more')
            kept['payload_kg'] = float(payload)
        out['arms'][arm] = kept
    limits = station.get('limits') or {}
    if not isinstance(limits, dict):
        raise ValueError('limits is {joint: {"speed": deg/s, "acceleration": deg/s2, "torque": N m}}')
    for joint, row in limits.items():
        if robot is not None and joint not in robot.joints:
            raise ValueError(f'No joint {joint!r} in this model. Joints: ' + ', '.join(robot.order))
        if not isinstance(row, dict):
            raise ValueError(f'limits.{joint} is {{"speed", "acceleration", "torque"}}')
        kept = {}
        for field in ('speed', 'acceleration', 'torque'):
            value = row.get(field)
            if value in (None, ''):
                continue
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
                raise ValueError(f'The {field} limit of {joint} is a number above 0 (got {value!r})')
            kept[field] = float(value)
        if kept:
            out['limits'][joint] = kept
    poses = station.get('poses') or []
    if not isinstance(poses, list):
        raise ValueError('poses is a list of {"name", "values": {joint: number}}')
    _unique(poses, 'Pose')
    for row in poses:
        if not isinstance(row.get('values'), dict) or not row['values']:
            raise ValueError(f"The pose {row['name']} has no joint values")
        if robot is not None:
            q = robot.to_q(row['values'])
            low, high = robot.limits(list(q))
            for (joint, value), lo, hi in zip(q.items(), low, high):
                if value < lo - 1e-9 or value > hi + 1e-9:
                    ends = robot.values_of([joint], [lo]), robot.values_of([joint], [hi])
                    raise ValueError(f"The pose {row['name']} puts {joint} at {row['values'][joint]:g}, outside its stops "
                                     f"({min(ends[0][joint], ends[1][joint]):g} to {max(ends[0][joint], ends[1][joint]):g})")
        out['poses'].append({'name': _name(row['name'], 'Pose'), 'values': {str(k): float(v) for k, v in row['values'].items()}})
    targets = station.get('targets') or []
    if not isinstance(targets, list):
        raise ValueError('targets is a list of {"name", "position": [x, y, z], "rpy" or "approach"}')
    _unique(targets, 'Target')
    out['targets'] = [check_target(row, n) for n, row in enumerate(targets)]
    names = {row['name'] for row in out['poses']} & {row['name'] for row in out['targets']}
    if names:
        raise ValueError(f'{sorted(names)[0]!r} is the name of a pose and of a target: a program could not tell them apart')
    out['scene'] = robot_model.checked_scene(station.get('scene'))
    programs = station.get('programs') or []
    if not isinstance(programs, list):
        raise ValueError('programs is a list of {"name", "arm", "steps": [...]}')
    _unique(programs, 'Program')
    from mtstudio.robotics.program import check_program
    out['programs'] = [check_program(row, out, robot) for row in programs]
    sensors = station.get('sensors') or []
    if not isinstance(sensors, list):
        raise ValueError('sensors is a list of {"name", "kind", ...}')
    _unique(sensors, 'Sensor')
    from mtstudio.robotics.sensors import check_sensor
    out['sensors'] = [check_sensor(row) for row in sensors]
    for field in ('safety', 'navigation', 'twin'):
        value = station.get(field) or {}
        if not isinstance(value, dict):
            raise ValueError(f'{field} is an object')
        json.dumps(value)
        out[field] = value
    return out


def save(root, source_path, station: dict, robot=None) -> dict:
    """Check and write a model's station. Returns the checked station with where it was saved."""
    if not source_path:
        raise ValueError('Open a model first')
    if not (Path(root) / source_path).is_file():
        raise ValueError(f'No model {source_path}: save the model first, the station is kept beside it')
    checked = check({**station, 'model': str(source_path)}, robot)
    target = path_of(root, source_path)
    with _LOCK:
        target.parent.mkdir(parents=True, exist_ok=True)
        scratch = target.with_suffix('.tmp')
        scratch.write_text(json.dumps(checked, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
        scratch.replace(target)
    return {**checked, 'saved': True, 'path': target.resolve().relative_to(Path(root).resolve()).as_posix()}


def update(root, source_path, changes: dict, robot=None) -> dict:
    """Change some fields of a station and save it: `changes` holds whole fields ({"scene": {...}}); a list field may also be changed one
    row at a time with {"set": {"poses": {...row}}} (added, or replacing the row of that name) and {"remove": {"poses": "name"}}."""
    if not isinstance(changes, dict):
        raise ValueError('changes is an object of station fields')
    station = load(root, source_path)
    for field, value in changes.items():
        if field in FIELDS:
            station[field] = value
        elif field not in ('set', 'remove'):
            raise ValueError(f'A station has no field {field!r}. Fields: ' + ', '.join(FIELDS))
    for field, row in (changes.get('set') or {}).items():
        if field not in LISTS or not isinstance(row, dict):
            raise ValueError(f'set takes one row of {", ".join(LISTS)}')
        name = _name(row.get('name'), field[:-1].capitalize())
        rows = [item for item in station[field] if item.get('name') != name]
        position = next((n for n, item in enumerate(station[field]) if item.get('name') == name), len(rows))
        rows.insert(position, row)
        station[field] = rows
    for field, name in (changes.get('remove') or {}).items():
        if field not in LISTS:
            raise ValueError(f'remove takes a name from {", ".join(LISTS)}')
        before = len(station[field])
        station[field] = [item for item in station[field] if item.get('name') != name]
        if len(station[field]) == before:
            raise ValueError(f'No {field[:-1]} called {name!r}')
    return save(root, source_path, station, robot)


def tcp_of(station: dict, arm: str) -> dict | None:
    return ((station.get('arms') or {}).get(arm) or {}).get('tcp')


def named(station: dict, name: str):
    """The pose or target called `name`: ('pose', row), ('target', row) or None."""
    for row in station.get('poses') or []:
        if row['name'] == name:
            return 'pose', row
    for row in station.get('targets') or []:
        if row['name'] == name:
            return 'target', row
    return None
