"""The live link: the open model moved by joint values that arrive from somewhere else, so the drawing is the robot's twin.

One link runs in the Studio at a time. Where its values come from:
- 'program': a program run played over and over (no robot needed: the way to try the page);
- 'rosbridge': the `/joint_states` topic of a ROS 2 robot, through its rosbridge server (`ros.py`);
- 'rtde': a Universal Robots controller's real-time data port (read only; the client is `twin.Rtde`).

The link only reads. It never sends a motion. It keeps the last values with the time they came, so the page can say how old they are, and
when the far side stops answering it says so and tries again by itself, waiting a little longer each time (1, 2, 4 ... 15 s).

A robot counts its axes its own way: `signs` and `offsets` (one per joint of the arm, in the model's units) turn its values into the model's.
"""
from __future__ import annotations

import math
import struct
import threading
import time

from mtstudio.robotics import kinematics, ros
from mtstudio.robotics.model import Robot

SOURCES = {'program': 'A program run, played in a loop', 'rosbridge': 'A ROS 2 robot (rosbridge, /joint_states)', 'rtde': 'A Universal Robots controller (RTDE, read only)'}
WAITS = (1.0, 2.0, 4.0, 8.0, 15.0)
STALE = 2.0      # s without new values before the link says the data is old


class Link:
    def __init__(self):
        self.lock = threading.Lock()
        self.stop = threading.Event()
        self.thread = None
        self.settings = {'source': None}
        self.robot: Robot | None = None
        self.values, self.updated, self.connected, self.error, self.tries, self.since = None, 0.0, False, '', 0, 0.0
        self.token = 0
        self.frames = None

    # ------------------------------------------------------------ starting and stopping
    def start(self, robot: Robot, source: str, address: str = '', topic: str = '/joint_states', arm: str | None = None, names: dict | None = None, signs=None,
              offsets=None, frames: list | None = None, tcp: dict | None = None) -> dict:
        if source not in SOURCES:
            raise ValueError('source is one of ' + ', '.join(SOURCES))
        chosen = robot.arm(arm) if robot.arms else None
        count = len(chosen['joints']) if chosen else 0
        for row, what in ((signs, 'signs'), (offsets, 'offsets')):
            if row is None:
                continue
            if not isinstance(row, (list, tuple)) or len(row) != count or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in row):
                raise ValueError(f'{what} is one number per joint of the arm ({count} here)')
        if signs is not None and any(abs(v) != 1 for v in signs):
            raise ValueError('signs are 1 or -1')
        if source == 'program':
            if not frames or len(frames) < 2:
                raise ValueError('Run a program first: the link plays its motion')
        elif source == 'rosbridge':
            address = ros.check_url(address)
        else:
            address = str(address or '').strip()
            if not address:
                raise ValueError('Give the controller\'s address, like 192.168.0.20')
            if count != 6:
                raise ValueError(f'A Universal Robots controller sends six joints: this arm has {count}')
        self.close()
        with self.lock:
            self.token += 1
            token = self.token
            self.robot = robot
            self.settings = {'source': source, 'address': address, 'topic': topic, 'arm': chosen['name'] if chosen else None, 'names': dict(names or {}),
                             'signs': list(signs) if signs else None, 'offsets': list(offsets) if offsets else None, 'tcp': tcp, 'model': robot.source_path}
            self.values, self.updated, self.connected, self.error, self.tries, self.since = None, 0.0, False, '', 0, time.monotonic()
            self.stop = threading.Event()
            self.frames = frames
            target = {'program': self._play, 'rosbridge': self._bridge, 'rtde': self._rtde}[source]
            self.thread = threading.Thread(target=target, args=(self.stop, token), daemon=True, name=f'robot-link-{source}')
            self.thread.start()
        return self.state()

    def close(self) -> dict:
        with self.lock:
            self.token += 1      # anything a running reader still writes is dropped
            self.stop.set()
            thread, self.thread = self.thread, None
            self.settings = {'source': None}
            self.values, self.connected, self.error = None, False, ''
        if thread is not None:
            thread.join(timeout=1.5)
        return self.state()

    # ------------------------------------------------------------ readers (each writes only while its token is the current one)
    def _write(self, token, **fields) -> bool:
        with self.lock:
            if token != self.token:
                return False
            for key, value in fields.items():
                setattr(self, key, value)
            return True

    def _mapped(self, values_by_arm_order) -> dict:
        """Arm joint values as the robot counts them -> the model's values."""
        settings, robot = self.settings, self.robot
        names = robot.arm(settings['arm'])['joints']
        out = {}
        for n, (name, value) in enumerate(zip(names, values_by_arm_order)):
            sign = settings['signs'][n] if settings['signs'] else 1.0
            offset = settings['offsets'][n] if settings['offsets'] else 0.0
            out[name] = sign * value + offset
        return out

    def _play(self, stop, token):
        frames = self.frames
        length = float(frames[-1][0]) or 1.0
        started = time.monotonic()
        self._write(token, connected=True)
        k = 0
        while not stop.wait(0.04):
            t = (time.monotonic() - started) % (length + 1.0)
            if k >= len(frames) or float(frames[k][0]) > t:
                k = 0
            while k + 1 < len(frames) and float(frames[k + 1][0]) <= t:
                k += 1
            if not self._write(token, values=dict(frames[k][1]), updated=time.monotonic()):
                return

    def _retry(self, stop, token, error) -> bool:
        """Note a lost link and wait before the next try. False when the link was closed meanwhile."""
        with self.lock:
            if token != self.token:
                return False
            self.connected, self.error = False, error
            wait = WAITS[min(self.tries, len(WAITS) - 1)]
            self.tries += 1
        return not stop.wait(wait)

    def _bridge(self, stop, token):
        import json
        settings = self.settings
        while not stop.is_set():
            try:
                with ros._connect(settings['address'], 4.0) as socket:
                    socket.send(json.dumps({'op': 'subscribe', 'topic': settings['topic'], 'type': ros.JOINT_STATE, 'throttle_rate': 40, 'queue_length': 1}))
                    if not self._write(token, connected=True, error='', tries=0):
                        return
                    quiet = time.monotonic()
                    while not stop.is_set():
                        try:
                            raw = socket.recv(timeout=0.5)
                        except TimeoutError:
                            if time.monotonic() - quiet > 5.0:
                                self._write(token, error=f"The bridge answers, but nothing arrives on {settings['topic']}.")
                            continue
                        state = ros.parse_joint_state(raw, settings['topic'])
                        if not state:
                            continue
                        quiet = time.monotonic()
                        values = ros.model_values(self.robot, state, settings['names'])
                        if values and not self._write(token, values=values, updated=time.monotonic(), error=''):
                            return
            except Exception as error:      # refused, closed, timed out: say so and try again
                from mtstudio.robotics.twin import why_no_link
                if not self._retry(stop, token, str(error) if isinstance(error, ValueError) else f'The link to {settings["address"]} was lost: {why_no_link(error)}.'):
                    return

    def _rtde(self, stop, token):
        from mtstudio.robotics.twin import Rtde
        settings = self.settings
        host = settings['address']
        name, _, port = host.rpartition(':') if host.count(':') == 1 else (host, '', '')
        while not stop.is_set():
            client = Rtde(name, int(port) if port.isdigit() else None)
            try:
                client.connect()
                if not self._write(token, connected=True, error='', tries=0):
                    return
                while not stop.is_set():
                    sample = client.read()
                    values = self._mapped([math.degrees(v) for v in sample['q']])
                    if not self._write(token, values=values, updated=time.monotonic()):
                        return
            except (OSError, ConnectionError, struct.error, ValueError) as error:
                from mtstudio.robotics.twin import why_no_link
                if not self._retry(stop, token, f'No data from the controller at {host}: {why_no_link(error)}.'):
                    return
            finally:
                client.close()

    # ------------------------------------------------------------ what the page reads
    def state(self, poses: bool = True) -> dict:
        with self.lock:
            settings, robot, values = dict(self.settings), self.robot, (dict(self.values) if self.values else None)
            connected, error, updated, tries = self.connected, self.error, self.updated, self.tries
        if not settings.get('source'):
            return {'running': False, 'sources': SOURCES}
        age = (time.monotonic() - updated) if values else None
        out = {'running': True, 'source': settings['source'], 'source_label': SOURCES[settings['source']], 'address': settings.get('address', ''), 'topic': settings.get('topic'),
               'arm': settings.get('arm'), 'model': settings.get('model'), 'connected': bool(connected), 'error': error, 'age': None if age is None else round(age, 3),
               'stale': bool(values) and age is not None and age > STALE, 'retries': tries, 'values': values, 'sources': SOURCES}
        if values and robot is not None and poses:
            known = {name: value for name, value in values.items() if name in robot.joints}
            data = robot.data()
            robot.pose(data, robot.to_q(known))
            out['poses'] = kinematics.body_poses(robot, data)
            out['bodies'] = kinematics.moving_bodies(robot)
            if settings.get('arm'):
                position, _ = robot.tool_frame(data, robot.arm(settings['arm']), settings.get('tcp'))
                out['tool'] = [round(float(v), 5) for v in position]
        return out


LINK = Link()
