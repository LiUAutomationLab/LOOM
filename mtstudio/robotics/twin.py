"""The digital twin of a Universal Robots arm: where the arm is right now, from a simulation or from a real controller.

Two sources answer the same question (the six joint angles, the tool pose and the robot's state):

* ``sim``  - a smooth made-up motion, so the twin can be tried and demonstrated with no hardware.
* ``rtde`` - a real controller or URSim, read over UR's RTDE protocol (TCP port 30004, read-only: nothing is ever sent to move the robot).

The arm's lengths are the DH tables of the UR10e and UR15 (the same numbers as the MT models in User Library/Robotics).
"""
from __future__ import annotations

import math
import socket
import struct
import threading
import time

# d1, a2, a3, d4, d5, d6 in metres (Universal Robots DH tables)
ARMS = {
    'UR10e': dict(d1=0.1807, a2=-0.6127, a3=-0.57155, d4=0.17415, d5=0.11985, d6=0.11655, reach=1.3, payload=12.5),
    'UR15': dict(d1=0.2186, a2=-0.6475, a3=-0.5164, d4=0.1824, d5=0.1361, d6=0.1434, reach=1.3, payload=15.0),
}
# the zero pose of the MT models and of UR's base frame is the arm stretched along -X; the "ready" pose is the usual upright start
READY = [0.0, -math.pi / 2, math.pi / 2, -math.pi / 2, -math.pi / 2, 0.0]

ROBOT_MODES = {-1: 'no controller', 0: 'disconnected', 1: 'confirm safety', 2: 'booting', 3: 'power off', 4: 'power on', 5: 'idle', 6: 'backdrive', 7: 'running', 8: 'updating firmware'}
SAFETY_MODES = {1: 'normal', 2: 'reduced', 3: 'protective stop', 4: 'recovery', 5: 'safeguard stop', 6: 'system emergency stop', 7: 'robot emergency stop', 8: 'violation', 9: 'fault', 10: 'validate joint id', 11: 'undefined', 12: 'safeguard stop (3PE)'}
RUNTIME_STATES = {0: 'stopping', 1: 'stopped', 2: 'playing', 3: 'pausing', 4: 'paused', 5: 'resuming'}


def _transform(theta, d, a, alpha):
    ct, st, ca, sa = math.cos(theta), math.sin(theta), math.cos(alpha), math.sin(alpha)
    return [[ct, -st * ca, st * sa, a * ct], [st, ct * ca, -ct * sa, a * st], [0.0, sa, ca, d], [0.0, 0.0, 0.0, 1.0]]


def _multiply(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def _arm(model):
    """The DH lengths for a preset name, or the lengths themselves when a dict (an arm read from an MT model) is given."""
    return model if isinstance(model, dict) else ARMS[model]


def joint_frames(model, q):
    """The base frame and the six joint frames of the arm (4x4 matrices, metres), for the joint angles q in radians."""
    arm = _arm(model)
    rows = [(arm['d1'], 0.0, math.pi / 2), (0.0, arm['a2'], 0.0), (0.0, arm['a3'], 0.0),
            (arm['d4'], 0.0, math.pi / 2), (arm['d5'], 0.0, -math.pi / 2), (arm['d6'], 0.0, 0.0)]
    frame = [[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0], [0.0, 0.0, 1.0, 0.0], [0.0, 0.0, 0.0, 1.0]]
    frames = [frame]
    for (d, a, alpha), angle in zip(rows, q):
        frame = _multiply(frame, _transform(angle, d, a, alpha))
        frames.append(frame)
    return frames


def tool_position(model, q):
    """The tool flange centre [x, y, z] in the base frame."""
    last = joint_frames(model, q)[-1]
    return [last[0][3], last[1][3], last[2][3]]


def simulated_joints(t):
    """A smooth, repeatable motion about the ready pose: every joint swings, none leaves its range."""
    amplitude = [0.9, 0.35, 0.45, 0.5, 0.6, 1.2]
    period = [14.0, 9.0, 11.0, 7.0, 10.0, 6.0]
    phase = [0.0, 1.0, 2.0, 0.5, 1.5, 0.0]
    return [READY[i] + amplitude[i] * math.sin(2 * math.pi * t / period[i] + phase[i]) for i in range(6)]


class Rtde:
    """A read-only RTDE client: handshake, subscribe to a few outputs, keep the newest values."""
    PORT = 30004
    VARIABLES = ['actual_q', 'actual_TCP_pose', 'actual_TCP_speed', 'robot_mode', 'safety_mode', 'runtime_state']
    SIZES = {'DOUBLE': 8, 'VECTOR6D': 48, 'VECTOR6INT32': 24, 'VECTOR6UINT32': 24, 'INT32': 4, 'UINT32': 4, 'UINT64': 8, 'UINT8': 1, 'BOOL': 1}

    def __init__(self, host, port=None, frequency=10.0, timeout=3.0):
        self.host, self.port, self.frequency, self.timeout = host, port or self.PORT, frequency, timeout
        self.sock = None
        self.types = []
        self.recipe = 1

    def _send(self, kind, payload=b''):
        self.sock.sendall(struct.pack('>HB', len(payload) + 3, kind) + payload)

    def _read(self, count):
        data = b''
        while len(data) < count:
            chunk = self.sock.recv(count - len(data))
            if not chunk:
                raise ConnectionError('The controller closed the connection')
            data += chunk
        return data

    def _packet(self):
        size, kind = struct.unpack('>HB', self._read(3))
        return kind, self._read(size - 3)

    def _answer(self, expected):
        while True:
            kind, payload = self._packet()
            if kind == expected:
                return payload
            if kind == ord('M'):
                continue   # a text message from the controller: not an answer

    def connect(self):
        self.sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
        self.sock.settimeout(self.timeout)
        self._send(ord('V'), struct.pack('>H', 2))
        if not self._answer(ord('V'))[0]:
            raise ConnectionError('The controller does not speak RTDE protocol version 2')
        self._send(ord('O'), struct.pack('>d', self.frequency) + ','.join(self.VARIABLES).encode())
        answer = self._answer(ord('O'))
        self.recipe = answer[0]
        self.types = answer[1:].decode().split(',')
        if 'NOT_FOUND' in self.types:
            raise ConnectionError('The controller does not offer ' + ', '.join(name for name, kind in zip(self.VARIABLES, self.types) if kind == 'NOT_FOUND'))
        self._send(ord('S'))
        if not self._answer(ord('S'))[0]:
            raise ConnectionError('The controller refused to start the RTDE stream')

    def read(self):
        """The next data package as a dict: q, tcp, speed, robot_mode, safety_mode, runtime_state."""
        while True:
            kind, payload = self._packet()
            if kind != ord('U') or payload[0] != self.recipe:
                continue
            offset, values = 1, []
            for name in self.types:
                size = self.SIZES[name]
                chunk = payload[offset:offset + size]
                offset += size
                if name == 'VECTOR6D':
                    values.append(list(struct.unpack('>6d', chunk)))
                elif name == 'INT32':
                    values.append(struct.unpack('>i', chunk)[0])
                elif name == 'UINT32':
                    values.append(struct.unpack('>I', chunk)[0])
                else:
                    values.append(None)
            named = dict(zip(self.VARIABLES, values))
            return dict(q=named['actual_q'], tcp=named['actual_TCP_pose'], speed=named['actual_TCP_speed'],
                        robot_mode=named['robot_mode'], safety_mode=named['safety_mode'], runtime_state=named['runtime_state'])

    def close(self):
        try:
            if self.sock:
                self.sock.close()
        finally:
            self.sock = None


class Twin:
    """The one running twin of the Studio: which arm, and where its data comes from."""

    def __init__(self):
        self.lock = threading.Lock()
        self.model, self.source, self.host = 'UR10e', 'sim', ''
        self.custom = None   # DH lengths of the arm of the open MT model, when the Studio sends them
        self.started = time.monotonic()
        self.latest, self.error, self.connected, self.updated = None, '', False, 0.0
        self.stop = threading.Event()
        self.thread = None

    def configure(self, model=None, source=None, host=None, arm=None):
        """Choose the arm (a preset name, or `arm`: the six DH lengths of an MT model, with `model` as its label) and the data source.

        Only a change of source or address restarts the controller link: a new arm just redraws."""
        with self.lock:
            before = (self.source, self.host)
            if isinstance(arm, dict):
                lengths = {key: float(arm[key]) for key in ('d1', 'a2', 'a3', 'd4', 'd5', 'd6')}
                self.custom = dict(lengths, reach=arm.get('reach'), payload=arm.get('payload'))
                self.model = str(model or 'MT model')
            elif model in ARMS:
                self.model, self.custom = model, None
            if source in ('sim', 'rtde'):
                self.source = source
            if host is not None:
                self.host = host.strip()
            changed = before != (self.source, self.host)
        if changed or (source and self.thread is None and self.source == 'rtde'):
            self._restart()
        return self.state()

    def _restart(self):
        self.stop.set()
        if self.thread:
            self.thread.join(timeout=1.0)
        self.stop = threading.Event()
        self.latest, self.error, self.connected, self.thread = None, '', False, None
        if self.source == 'rtde':
            if not self.host:
                self.error = 'Enter the controller address first.'
                return
            self.thread = threading.Thread(target=self._pump, args=(self.stop, self.host), daemon=True, name='rtde-twin')
            self.thread.start()

    def _pump(self, stop, host):
        name, _, port = host.rpartition(':') if host.count(':') == 1 else (host, '', '')   # "address" or "address:port"
        client = Rtde(name, int(port) if port.isdigit() else None)
        try:
            client.connect()
            self.connected = True
            while not stop.is_set():
                sample = client.read()
                self.latest, self.updated = sample, time.monotonic()
        except (OSError, ConnectionError, struct.error) as error:
            if not stop.is_set():
                self.error, self.connected = f'{type(error).__name__}: {error}', False
        finally:
            client.close()

    def state(self):
        with self.lock:
            model, source, arm = self.model, self.source, (self.custom or ARMS.get(self.model))
        if source == 'sim':
            q = simulated_joints(time.monotonic() - self.started)
            sample, connected, error, age = dict(q=q, robot_mode=7, safety_mode=1, runtime_state=2), True, '', 0.0
        else:
            sample, connected, error = self.latest, self.connected, self.error
            age = time.monotonic() - self.updated if sample else None
        reply = dict(model=model, source=source, host=self.host, connected=connected, error=error, age=age, arm=arm, time=time.time())
        if sample:
            q = sample['q']
            position = tool_position(arm, q)
            reply.update(q=q, tcp=position, tcp_pose=sample.get('tcp'), speed=sample.get('speed'),
                         robot_mode=ROBOT_MODES.get(sample['robot_mode'], str(sample['robot_mode'])),
                         safety_mode=SAFETY_MODES.get(sample['safety_mode'], str(sample['safety_mode'])),
                         runtime_state=RUNTIME_STATES.get(sample['runtime_state'], str(sample['runtime_state'])))
        return reply


TWIN = Twin()
