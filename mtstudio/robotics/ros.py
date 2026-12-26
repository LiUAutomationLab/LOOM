"""Talking to ROS 2 without installing it: the rosbridge protocol (JSON over a WebSocket), which a robot's `rosbridge_server` node speaks.

- `joint_trajectory`: a program run as a `trajectory_msgs/msg/JointTrajectory` message, joint values in the units and from the zero of the
  description this workspace exports (radians and metres from the drawn pose), so a robot driven from that URDF goes where the run went;
- `read_joint_states`: one `sensor_msgs/msg/JointState` message from a topic: the test that the bridge is there, and what the live link reads;
- `publish`: send one message to a topic. Sending a trajectory moves a real robot: only the person at the Studio does that, from the
  Program page, after a confirmation. It is not an agent tool.

The robot side needs:  ros2 launch rosbridge_server rosbridge_websocket_launch.xml   (port 9090 by default).
"""
from __future__ import annotations

import json
import math
import time

from mtstudio.robotics.model import Robot

JOINT_STATE = 'sensor_msgs/msg/JointState'
JOINT_TRAJECTORY = 'trajectory_msgs/msg/JointTrajectory'
POINTS_MOST = 400


def check_url(url: str) -> str:
    url = str(url or '').strip()
    if not url:
        raise ValueError('Give the bridge address, like ws://192.168.0.10:9090')
    if '://' not in url:
        url = 'ws://' + url
    if not url.startswith(('ws://', 'wss://')):
        raise ValueError('The bridge address starts with ws:// (or wss://), like ws://192.168.0.10:9090')
    rest = url.split('://', 1)[1]
    if ':' not in rest.split('/', 1)[0]:
        head, slash, tail = rest.partition('/')
        url = url.split('://', 1)[0] + '://' + head + ':9090' + slash + tail
    return url


def _connect(url: str, timeout: float):
    from websockets.sync.client import connect
    try:
        return connect(check_url(url), open_timeout=timeout, close_timeout=1.0, max_size=8 * 1024 * 1024)
    except Exception as error:      # refused, timed out, not a WebSocket
        from mtstudio.robotics.twin import why_no_link
        raise ValueError(f'No rosbridge at {check_url(url)}: {why_no_link(error)}. On the robot run:  ros2 launch rosbridge_server rosbridge_websocket_launch.xml') from None


def joint_trajectory(run: dict, robot: Robot, names: dict | None = None, points: int = 200, frame_id: str = '') -> dict:
    """A program run (`program.run`) as a JointTrajectory message. `names` maps the model's joints to the robot's joint names when they differ."""
    frames = run.get('frames') or []
    if len(frames) < 2:
        raise ValueError('The run has no motion to send')
    joints = list(run.get('joints') or [])
    if not joints:
        raise ValueError('The run names no joints')
    points = max(2, min(int(points), POINTS_MOST))
    picked = sorted({int(round(k * (len(frames) - 1) / (points - 1))) for k in range(points)}) if len(frames) > points else list(range(len(frames)))
    rows, last = [], -1.0
    for index in picked:
        t, values = float(frames[index][0]), frames[index][1]
        if t <= last:
            continue
        last = t
        q = robot.to_q({name: values[name] for name in joints})
        rows.append({'positions': [round(q[name], 6) for name in joints], 'time_from_start': {'sec': int(t), 'nanosec': int(round((t - int(t)) * 1e9))}})
    return {'header': {'stamp': {'sec': 0, 'nanosec': 0}, 'frame_id': frame_id}, 'joint_names': [str((names or {}).get(name, name)) for name in joints], 'points': rows}


def publish(url: str, topic: str, message: dict, kind: str = JOINT_TRAJECTORY, timeout: float = 4.0) -> dict:
    """Advertise `topic`, publish one message, and leave. {sent, topic, type, bytes}."""
    topic = str(topic or '').strip()
    if not topic.startswith('/'):
        raise ValueError('A topic name starts with /, like /arm_controller/joint_trajectory')
    with _connect(url, timeout) as socket:
        socket.send(json.dumps({'op': 'advertise', 'topic': topic, 'type': kind}))
        time.sleep(0.3)      # the bridge needs a moment to create the publisher before the first message
        text = json.dumps({'op': 'publish', 'topic': topic, 'msg': message})
        socket.send(text)
        time.sleep(0.2)
        socket.send(json.dumps({'op': 'unadvertise', 'topic': topic}))
    return {'sent': True, 'topic': topic, 'type': kind, 'bytes': len(text)}


def read_joint_states(url: str, topic: str = '/joint_states', timeout: float = 4.0) -> dict:
    """One JointState from `topic`: {names, positions (rad or m), velocities}. A ValueError says what is missing (no bridge, or nothing published)."""
    deadline = time.monotonic() + float(timeout)
    with _connect(url, timeout) as socket:
        socket.send(json.dumps({'op': 'subscribe', 'topic': topic, 'type': JOINT_STATE, 'queue_length': 1}))
        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                raise ValueError(f'The bridge answers, but nothing is published on {topic} within {timeout:g} s: is the robot\'s joint_state_broadcaster running?')
            try:
                raw = socket.recv(timeout=left)
            except TimeoutError:
                continue
            state = parse_joint_state(raw, topic)
            if state:
                return state


def parse_joint_state(raw, topic: str = '/joint_states') -> dict | None:
    """The joint state in one bridge message, or None when the message is something else."""
    try:
        packet = json.loads(raw)
    except (TypeError, ValueError):
        return None
    if not isinstance(packet, dict) or packet.get('op') != 'publish' or packet.get('topic') != topic or not isinstance(packet.get('msg'), dict):
        return None
    message = packet['msg']
    names, positions = message.get('name') or [], message.get('position') or []
    if not isinstance(names, list) or not isinstance(positions, list) or len(names) != len(positions):
        return None
    clean = []
    for value in positions:
        clean.append(float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) else None)
    return {'names': [str(name) for name in names], 'positions': clean, 'velocities': message.get('velocity') or []}


def model_values(robot: Robot, state: dict, names: dict | None = None) -> dict:
    """A joint state as the model's own joint values (degrees, metres). `names` maps the model's joints to the robot's names when they differ.
    Joints the message does not carry are left out."""
    by_name = dict(zip(state['names'], state['positions']))
    q = {}
    for joint in robot.order:
        value = by_name.get(str((names or {}).get(joint, joint)))
        if value is not None:
            q[joint] = value
    return robot.to_values(q)
