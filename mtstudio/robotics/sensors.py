"""What a robot's sensors would read, worked out from the model: a lidar, a depth camera, an inertial unit, and the camera-to-tool calibration.

- lidar: rays cast from a point against the parts' true meshes (not the collision pieces) and the scene: ranges, the points hit and what
  was hit, for a flat scan (one ring) or several rings. Noise is the usual range noise: a standard deviation in metres, seeded;
- depth: a small depth picture through a pinhole camera, and the parts in view with their boxes in the picture: what an agent or a test
  can read without a browser. The intrinsics are those of square pixels: fx = fy from the vertical field of view;
- imu: the acceleration and turn rate a body feels along a timed motion (a program run), gravity included, with white noise and a bias as
  an inertial unit's data sheet gives them;
- hand_eye: the fixed pose of a camera on the tool (or of the tool in the camera), from a few robot poses and what the camera measured of a
  fixed marker at each. Park and Martin's closed form (1994): rotations first, then the offset by least squares.

A sensor kept in the station is {name, kind: 'lidar' | 'camera' | 'imu', at: [x, y, z], rpy: [deg], on: '' | '<arm>' (carried by its tool), ...}.
"""
from __future__ import annotations

import math

import numpy as np

from mtstudio.robotics import kinematics
from mtstudio.robotics.model import SCENE_GROUP, VISUAL_GROUP, Robot, matrix_rpy, numbers, rpy_matrix

GRAVITY = 9.80665
KINDS = ('lidar', 'camera', 'imu')
LIDAR = {'fov': 360.0, 'rays': 360, 'rings': 1, 'vertical_fov': 30.0, 'range': 12.0, 'near': 0.05, 'noise': 0.0}
CAMERA = {'vfov': 58.0, 'width': 64, 'height': 48, 'range': 6.0}


def _positive(value, what, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f'{what} is a number from {low:g} to {high:g} (got {value!r})')
    return float(value)


def check_sensor(row: dict) -> dict:
    if not isinstance(row, dict):
        raise ValueError('A sensor is {"name", "kind", "at": [x, y, z], "rpy": [roll, pitch, yaw]}')
    kind = row.get('kind')
    if kind not in KINDS:
        raise ValueError(f'A sensor\'s kind is one of {", ".join(KINDS)} (got {kind!r})')
    out = {'name': str(row.get('name') or kind)[:60], 'kind': kind, 'at': numbers(row.get('at') or [0, 0, 0], 3, 'A sensor\'s place (x, y, z in metres)'),
           'rpy': numbers(row.get('rpy') or [0, 0, 0], 3, 'A sensor\'s turn (roll, pitch, yaw in degrees)'), 'on': str(row.get('on') or '')}
    if kind == 'lidar':
        out['fov'] = _positive(row.get('fov', LIDAR['fov']), 'fov (degrees swept)', 1, 360)
        out['rays'] = int(_positive(row.get('rays', LIDAR['rays']), 'rays (in one ring)', 2, 3600))
        out['rings'] = int(_positive(row.get('rings', LIDAR['rings']), 'rings', 1, 128))
        out['vertical_fov'] = _positive(row.get('vertical_fov', LIDAR['vertical_fov']), 'vertical_fov (degrees)', 0, 180)
        out['range'] = _positive(row.get('range', LIDAR['range']), 'range (metres)', 0.1, 500)
        out['near'] = _positive(row.get('near', LIDAR['near']), 'near (metres)', 0, 10)
        out['noise'] = _positive(row.get('noise', LIDAR['noise']), 'noise (metres, one standard deviation)', 0, 1)
    elif kind == 'camera':
        out['vfov'] = _positive(row.get('vfov', CAMERA['vfov']), 'vfov (degrees, top to bottom)', 1, 170)
        out['width'] = int(_positive(row.get('width', CAMERA['width']), 'width (pixels)', 4, 640))
        out['height'] = int(_positive(row.get('height', CAMERA['height']), 'height (pixels)', 4, 480))
        out['range'] = _positive(row.get('range', CAMERA['range']), 'range (metres)', 0.1, 500)
    else:
        out['accel_noise'] = _positive(row.get('accel_noise', 0.02), 'accel_noise (m/s2)', 0, 10)
        out['gyro_noise'] = _positive(row.get('gyro_noise', 0.2), 'gyro_noise (deg/s)', 0, 100)
        out['accel_bias'] = _positive(row.get('accel_bias', 0.0), 'accel_bias (m/s2)', 0, 10)
        out['gyro_bias'] = _positive(row.get('gyro_bias', 0.0), 'gyro_bias (deg/s)', 0, 100)
    return out


def sensor_frame(robot: Robot, sensor: dict, data) -> tuple[np.ndarray, np.ndarray]:
    """(position, rotation) of a sensor in the model's frame: where it stands, or carried by an arm's flange."""
    position, rotation = np.asarray(sensor['at'], float), rpy_matrix(sensor['rpy'])
    if sensor.get('on'):
        base, turn = robot.tool_frame(data, robot.arm(sensor['on']), {'xyz': [0, 0, 0], 'rpy': [0, 0, 0]})
        return base + turn @ position, turn @ rotation
    return position, rotation


def _cast(robot: Robot, data, origin, directions, reach):
    """Distances and what was hit along many rays from one point: (distance or -1, geom id or -1) per ray."""
    import mujoco
    groups = np.zeros(6, np.uint8)
    groups[VISUAL_GROUP] = groups[SCENE_GROUP] = 1
    count = len(directions)
    geoms, distances = np.full(count, -1, np.int32), np.zeros(count)
    flat = np.ascontiguousarray(directions, float).reshape(-1)
    try:
        mujoco.mj_multiRay(robot.model, data, np.asarray(origin, float), flat, groups, 1, -1, geoms, distances, None, count, float(reach))
    except TypeError:      # an older signature without the surface normals
        mujoco.mj_multiRay(robot.model, data, np.asarray(origin, float), flat, groups, 1, -1, geoms, distances, count, float(reach))
    return distances, geoms


def lidar(robot: Robot, sensor: dict, values: dict | None = None, seed: int = 0) -> dict:
    """One sweep of a lidar. {ranges: [[...] per ring] (None where nothing was hit), points: [[x, y, z]], hit: {thing: count}, ...}."""
    sensor = check_sensor({**sensor, 'kind': 'lidar'})
    data = robot.data()
    robot.pose(data, robot.to_q(values or {}))
    origin, rotation = sensor_frame(robot, sensor, data)
    sweep = math.radians(sensor['fov'])
    full = sensor['fov'] >= 359.999
    yaw = np.linspace(-sweep / 2, sweep / 2, sensor['rays'], endpoint=not full)
    pitch = np.zeros(1) if sensor['rings'] == 1 else np.radians(np.linspace(-sensor['vertical_fov'] / 2, sensor['vertical_fov'] / 2, sensor['rings']))
    local = np.asarray([[math.cos(p) * math.cos(y), math.cos(p) * math.sin(y), math.sin(p)] for p in pitch for y in yaw])
    world = local @ rotation.T
    distances, geoms = _cast(robot, data, origin, world, sensor['range'])
    hit = (geoms >= 0) & (distances >= sensor['near']) & (distances <= sensor['range'])
    if sensor['noise'] > 0:
        distances = distances + np.random.default_rng(seed).normal(0.0, sensor['noise'], len(distances))
    points = origin + world * distances[:, None]
    seen: dict[str, int] = {}
    for gid in geoms[hit]:
        label = robot.geom_label[int(gid)]
        seen[label] = seen.get(label, 0) + 1
    ranges = [[round(float(d), 4) if ok else None for d, ok in zip(distances[r * sensor['rays']:(r + 1) * sensor['rays']], hit[r * sensor['rays']:(r + 1) * sensor['rays']])]
              for r in range(len(pitch))]
    good = distances[hit]
    return {'sensor': sensor['name'], 'origin': [round(float(v), 5) for v in origin], 'rays': sensor['rays'], 'rings': len(pitch),
            'angle_min_deg': round(math.degrees(yaw[0]), 4), 'angle_step_deg': round(math.degrees(yaw[1] - yaw[0]), 5) if len(yaw) > 1 else 0.0,
            'ranges': ranges, 'points': [[round(float(v), 4) for v in p] for p, ok in zip(points, hit) if ok], 'hits': int(hit.sum()), 'of': int(len(hit)),
            'nearest': round(float(good.min()), 4) if len(good) else None, 'farthest': round(float(good.max()), 4) if len(good) else None,
            'hit': dict(sorted(seen.items(), key=lambda kv: -kv[1]))}


def intrinsics(vfov_deg: float, width: int, height: int) -> dict:
    """The pinhole of a camera whose pixels are square: one focal length for both ways, from the top-to-bottom field of view."""
    f = (height / 2.0) / math.tan(math.radians(vfov_deg) / 2.0)
    return {'fx': round(f, 4), 'fy': round(f, 4), 'cx': round(width / 2.0, 3), 'cy': round(height / 2.0, 3), 'width': int(width), 'height': int(height),
            'hfov': round(math.degrees(2 * math.atan(width / (2 * f))), 3), 'vfov': float(vfov_deg)}


def depth(robot: Robot, sensor: dict, values: dict | None = None) -> dict:
    """A depth picture through a camera looking along its own x (z up, y to its left), and what is in view.
    {intrinsics, depth: rows of metres (None: nothing within range), seen: [{thing, pixels, box: [u0, v0, u1, v1], nearest}]}."""
    sensor = check_sensor({**sensor, 'kind': 'camera'})
    data = robot.data()
    robot.pose(data, robot.to_q(values or {}))
    origin, rotation = sensor_frame(robot, sensor, data)
    k = intrinsics(sensor['vfov'], sensor['width'], sensor['height'])
    us, vs = np.meshgrid(np.arange(sensor['width']) + 0.5, np.arange(sensor['height']) + 0.5)
    right, down = (us - k['cx']) / k['fx'], (vs - k['cy']) / k['fy']
    local = np.stack([np.ones_like(right), -right, -down], axis=-1).reshape(-1, 3)      # forward x, left y, up z
    norms = np.linalg.norm(local, axis=1)
    world = (local / norms[:, None]) @ rotation.T
    distances, geoms = _cast(robot, data, origin, world, sensor['range'] * 2)
    along = distances / norms      # depth along the camera's axis, as a depth camera reports it
    hit = (geoms >= 0) & (along <= sensor['range'])
    picture = np.where(hit, along, np.nan).reshape(sensor['height'], sensor['width'])
    labels = geoms.reshape(sensor['height'], sensor['width'])
    seen = []
    for gid in np.unique(geoms[hit]):
        mask = (labels == gid) & hit.reshape(labels.shape)
        rows, columns = np.where(mask)
        seen.append({'thing': robot.geom_label[int(gid)], 'pixels': int(mask.sum()), 'box': [int(columns.min()), int(rows.min()), int(columns.max()) + 1, int(rows.max()) + 1],
                     'nearest': round(float(np.nanmin(picture[mask])), 4)})
    merged: dict[str, dict] = {}
    for row in seen:      # a part's mesh is one thing; scene things too
        held = merged.get(row['thing'])
        if held is None:
            merged[row['thing']] = row
        else:
            held['pixels'] += row['pixels']
            held['box'] = [min(held['box'][0], row['box'][0]), min(held['box'][1], row['box'][1]), max(held['box'][2], row['box'][2]), max(held['box'][3], row['box'][3])]
            held['nearest'] = min(held['nearest'], row['nearest'])
    return {'sensor': sensor['name'], 'intrinsics': k, 'origin': [round(float(v), 5) for v in origin], 'rpy': matrix_rpy(rotation),
            'depth': [[None if math.isnan(v) else round(float(v), 4) for v in row] for row in picture],
            'seen': sorted(merged.values(), key=lambda row: -row['pixels']), 'covered': round(float(hit.mean()), 4)}


def imu(robot: Robot, frames: list, body: str | None = None, sensor: dict | None = None, seed: int = 0) -> dict:
    """What an inertial unit on a body reads along a timed motion (`frames`: [[t, {joint: value}, ...]] as a program run gives them).
    {times, accel: [[ax, ay, az]] in m/s2 in the unit's own frame (gravity included: at rest it reads +g upward), gyro: [[wx, wy, wz]] in deg/s}."""
    import mujoco
    settings = check_sensor({**(sensor or {}), 'kind': 'imu'})
    if not isinstance(frames, list) or len(frames) < 3:
        raise ValueError('An inertial unit needs a timed motion of at least three samples: run a program first')
    if body in (None, ''):
        body = robot.arm(settings.get('on') or None)['tip']
    if body not in robot.joints:
        raise ValueError(f'No moving body {body!r}. Bodies are named after their joints: ' + ', '.join(robot.order))
    bid = robot.joints[body]['body_id']
    offset, mount = np.asarray(settings['at'], float), rpy_matrix(settings['rpy'])
    data = robot.data()
    times = np.asarray([float(frame[0]) for frame in frames])
    if np.any(np.diff(times) <= 0):
        keep = np.concatenate([[True], np.diff(times) > 1e-9])
        frames, times = [frame for frame, ok in zip(frames, keep) if ok], times[keep]
    positions, rotations = [], []
    for frame in frames:
        robot.pose(data, robot.to_q(frame[1]))
        r = data.xmat[bid].reshape(3, 3).copy()
        positions.append(data.xpos[bid] + r @ offset)
        rotations.append(r @ mount)
    positions = np.asarray(positions)
    velocity = np.gradient(positions, times, axis=0)
    acceleration = np.gradient(velocity, times, axis=0)
    accel, gyro = [], []
    for n, r in enumerate(rotations):
        accel.append(r.T @ (acceleration[n] + np.array([0.0, 0.0, GRAVITY])))      # specific force: what the unit feels
        a, b = max(0, n - 1), min(len(rotations) - 1, n + 1)
        turn = kinematics._rotvec(rotations[b] @ rotations[a].T) / max(times[b] - times[a], 1e-9)
        gyro.append(np.degrees(r.T @ turn))
    accel, gyro = np.asarray(accel), np.asarray(gyro)
    rng = np.random.default_rng(seed)
    if settings['accel_noise'] or settings['accel_bias']:
        accel = accel + rng.normal(0.0, settings['accel_noise'], accel.shape) + settings['accel_bias']
    if settings['gyro_noise'] or settings['gyro_bias']:
        gyro = gyro + rng.normal(0.0, settings['gyro_noise'], gyro.shape) + settings['gyro_bias']
    moving = np.linalg.norm(acceleration, axis=1)
    return {'body': body, 'times': [round(float(t), 4) for t in times], 'accel': [[round(float(v), 4) for v in row] for row in accel],
            'gyro': [[round(float(v), 4) for v in row] for row in gyro], 'peak_accel': round(float(moving.max()), 4),
            'peak_g': round(float(np.linalg.norm(accel, axis=1).max() / GRAVITY), 4), 'peak_rate': round(float(np.linalg.norm(gyro, axis=1).max()), 3),
            'peak_speed': round(float(np.linalg.norm(velocity, axis=1).max()), 4)}


# ---------------------------------------------------------------- camera-to-tool calibration
def _pose_matrix(pose, what) -> np.ndarray:
    if not isinstance(pose, dict):
        raise ValueError(f'{what} is {{"position": [x, y, z], "rpy": [roll, pitch, yaw]}}')
    matrix = np.eye(4)
    matrix[:3, :3] = rpy_matrix(numbers(pose.get('rpy'), 3, f'{what}: rpy (degrees)'))
    matrix[:3, 3] = numbers(pose.get('position'), 3, f'{what}: position (metres)')
    return matrix


def _log(rotation) -> np.ndarray:
    return kinematics._rotvec(rotation)


def hand_eye(samples: list, camera: str = 'on tool') -> dict:
    """The pose of a camera from robot poses and marker sightings. Each sample: {"tool": tool pose in the base frame, "marker": marker pose in
    the camera frame}, both {position, rpy}. camera 'on tool': the answer is the camera in the tool frame (the marker stands still in the
    cell). camera 'fixed': the answer is the camera in the base frame (the marker is carried by the tool). At least three samples whose tool
    turns differ about two or more directions."""
    if camera not in ('on tool', 'fixed'):
        raise ValueError("camera is 'on tool' (carried by the robot) or 'fixed' (standing in the cell)")
    if not isinstance(samples, list) or len(samples) < 3:
        raise ValueError('Calibration needs at least three samples, each with the tool pose and the marker pose')
    tools = [_pose_matrix(row.get('tool') if isinstance(row, dict) else None, f'sample {n + 1} tool') for n, row in enumerate(samples)]
    markers = [_pose_matrix(row.get('marker') if isinstance(row, dict) else None, f'sample {n + 1} marker') for n, row in enumerate(samples)]
    if camera == 'fixed':      # the same equations with the robot's poses turned round
        tools = [np.linalg.inv(m) for m in tools]
    lefts, rights = [], []
    for i in range(len(tools)):
        for j in range(i + 1, len(tools)):
            lefts.append(np.linalg.inv(tools[j]) @ tools[i])           # A: the tool's move, seen from the tool
            rights.append(markers[j] @ np.linalg.inv(markers[i]))      # B: the same move, seen by the camera
    alphas = np.asarray([_log(a[:3, :3]) for a in lefts])
    betas = np.asarray([_log(b[:3, :3]) for b in rights])
    if np.linalg.matrix_rank(alphas, tol=math.radians(2.0)) < 2:
        raise ValueError('The tool turned about one direction only between the samples: turn it about a second direction too (tilt it another way) and add samples')
    m = betas.T @ alphas
    u, _, vt = np.linalg.svd(m)
    rotation = vt.T @ np.diag([1.0, 1.0, float(np.sign(np.linalg.det(vt.T @ u.T)))]) @ u.T      # the turn that takes each beta onto its alpha
    stack = np.vstack([a[:3, :3] - np.eye(3) for a in lefts])
    target = np.concatenate([rotation @ b[:3, 3] - a[:3, 3] for a, b in zip(lefts, rights)])
    offset, *_ = np.linalg.lstsq(stack, target, rcond=None)
    answer = np.eye(4)
    answer[:3, :3], answer[:3, 3] = rotation, offset
    turn_error = [math.degrees(float(np.linalg.norm(_log((a[:3, :3] @ rotation) @ (rotation @ b[:3, :3]).T)))) for a, b in zip(lefts, rights)]
    shift_error = [float(np.linalg.norm((a @ answer - answer @ b)[:3, 3])) for a, b in zip(lefts, rights)]
    return {'camera': camera, 'frame': 'the tool' if camera == 'on tool' else 'the base', 'position': [round(float(v), 6) for v in offset], 'rpy': matrix_rpy(rotation),
            'samples': len(samples), 'pairs': len(lefts), 'turn_error_deg': round(float(np.sqrt(np.mean(np.square(turn_error)))), 4),
            'position_error': round(float(np.sqrt(np.mean(np.square(shift_error)))), 6)}


def example_samples(camera: str = 'on tool', count: int = 6, seed: int = 4) -> dict:
    """Samples that agree with each other, to try the calibration with and to show the shape of the data: a camera at a known pose, a marker,
    and `count` tool poses turned about more than one direction. The answer the calibration should give comes back as `truth`."""
    if camera not in ('on tool', 'fixed'):
        raise ValueError("camera is 'on tool' (carried by the robot) or 'fixed' (standing in the cell)")
    count = max(3, min(int(count), 24))
    rng = np.random.default_rng(seed)

    def frame(position, rpy):
        matrix = np.eye(4)
        matrix[:3, :3], matrix[:3, 3] = rpy_matrix(rpy), position
        return matrix

    def pose(matrix):
        return {'position': [round(float(v), 5) for v in matrix[:3, 3]], 'rpy': [round(float(v), 4) for v in matrix_rpy(matrix[:3, :3])]}

    if camera == 'on tool':
        truth = frame([0.03, -0.05, 0.08], [0.0, -15.0, 90.0])          # the camera in the tool frame
        fixed = frame([0.55, 0.10, 0.02], [0.0, 0.0, 30.0])             # the marker, lying on the table
    else:
        truth = frame([1.20, -0.40, 0.90], [-120.0, 0.0, 60.0])         # the camera in the base frame
        fixed = frame([0.0, 0.02, 0.06], [0.0, 0.0, 45.0])              # the marker in the tool frame
    samples = []
    for n in range(count):
        tool = frame([0.45 + 0.12 * rng.random(), -0.10 + 0.25 * rng.random(), 0.35 + 0.15 * rng.random()],
                     [180.0 + rng.uniform(-28, 28), rng.uniform(-28, 28), rng.uniform(-60, 60)])
        seen = np.linalg.inv(tool @ truth) @ fixed if camera == 'on tool' else np.linalg.inv(truth) @ tool @ fixed
        samples.append({'tool': pose(tool), 'marker': pose(seen)})
    return {'camera': camera, 'samples': samples, 'truth': pose(truth),
            'note': 'Made-up samples that agree with each other. With your own: the tool pose from the controller, the marker pose from the camera, at poses tilted in more than one direction.'}
