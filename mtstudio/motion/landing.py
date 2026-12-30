"""What a Drop run hands to Impact: how the model lies, how fast it moves and how it spins just before it first touches the floor.

Until then it falls freely, so its speed comes from the height it has fallen (v2 = 2 g h) and not from MuJoCo's steps of a millisecond, which see the floor up to 1 ms late.
Kept for the last run of each model, and out of date as soon as the model changes (part_loads.stamp).
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import numpy as np

from mtstudio.motion import part_loads, sim

KEPT = 3
_runs: dict = {}
FIRST = 'Run Drop on this model first: the speed and the position come from that run.'
CHANGED = 'The model was changed after this drop. Run Drop again.'


def turned(options) -> np.ndarray:
    """The start angle as a rotation matrix: first about x (tilt_x), then about y (tilt_y), degrees."""
    a, b = math.radians(options['tilt_x']), math.radians(options['tilt_y'])
    x = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    y = np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]])
    return y @ x


def points(meshes) -> np.ndarray:
    return np.concatenate([np.asarray(mesh['vertices'], float).reshape(-1, 3) for mesh in meshes.values() if mesh.get('vertices')])


def just_before(rotation, move, speed, spin, centre, at_rest, corners, floor_z) -> dict:
    """The free fall carried on from MuJoCo's last step without contact to the moment the lowest corner reaches the floor. at_rest: the height of the centre of mass when it was let go.
    speed: of the centre of mass; spin rad/s; both in the directions of the room."""
    lowest = float((corners @ rotation.T + move)[:, 2].min())
    left = max(0.0, lowest - floor_z)
    fallen = max(0.0, at_rest - (float((rotation @ centre + move)[2]) - left))
    down = math.sqrt(2 * sim.GRAVITY * fallen)
    move = np.array(move, float) - [0, 0, left]
    return {'rotation': np.asarray(rotation, float).tolist(), 'move': move.tolist(), 'velocity': [float(speed[0]), float(speed[1]), -down], 'spin': [float(x) for x in spin],
            'centre': (rotation @ centre + move).tolist(), 'fallen_m': fallen, 'stepped_speed': float(-speed[2]), 'floor_z': float(floor_z)}


def keep(root, source_path, meshes, found, result) -> None:
    where, model = (str(Path(root)), source_path), part_loads.stamp(root, source_path)
    _runs.pop(where, None)
    while len(_runs) >= KEPT:
        _runs.pop(next(iter(_runs)))
    name = hashlib.sha256((model + json.dumps(result['options'], sort_keys=True)).encode()).hexdigest()[:12]
    _runs[where] = {'id': name, 'stamp': model, 'meshes': meshes, 'landing': result.get('landing'), 'options': result['options'],
                    'moving': [joint['parameter'] for joint in found['joints']], 'held': [row['step'] for row in found.get('held', [])]}


def last(root, source_path) -> dict:
    kept = _runs.get((str(Path(root)), source_path))
    if not kept:
        raise ValueError(FIRST)
    if kept['stamp'] != part_loads.stamp(root, source_path):
        raise ValueError(CHANGED)
    return kept
