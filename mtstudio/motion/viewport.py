"""What the 3D view needs to show a motion study and to drag jointed parts (work package P4 follow-ups, ui/src/motionViewport.js).

- frame poses: each frame of a motion study rebuilds the model; a part that a joint moved has the same mesh moved rigidly, so the best-fit rigid move
  (Kabsch, numpy) from the mesh drawn now to the mesh at that frame is the part's pose in the frame. The view moves its own meshes by these poses
  (mt-body-pose), so scrubbing through a study needs no new meshes;
- joint handles (motion.handles): for each joint parameter, the parts a small change of it moves and how (a turn about an axis or a slide along a
  direction, per unit of the parameter), with the joint's stops, so a drag in the view can turn the pointer's travel into a joint value.
"""
from __future__ import annotations

import math
from pathlib import Path

RIGID = 3e-6        # m: a fit leaving vertices further off than this is not a rigid move (the part changed shape). The meshes' vertices are rounded to a
                    # micrometre before and after, so a perfectly rigid move leaves up to ~1.5 micrometres; a bent part leaves millimetres
STILL = 1e-9        # a move smaller than this (m, or rad x size) is no move


def rigid_fit(before, after):
    """The rigid move [[r11, r12, r13, tx], ...] (3 x 4, x -> R x + t) taking vertices `before` onto `after` (same count and order), or None when no rigid
    move does (different meshes, or a part that changed shape)."""
    import numpy as np
    if not before or len(before) != len(after):
        return None
    a, b = np.asarray(before, float), np.asarray(after, float)
    ca, cb = a.mean(axis=0), b.mean(axis=0)
    u, _, vt = np.linalg.svd((a - ca).T @ (b - cb))
    d = np.sign(np.linalg.det(vt.T @ u.T)) or 1.0
    R = vt.T @ np.diag([1.0, 1.0, d]) @ u.T
    t = cb - R @ ca
    if float(np.max(np.linalg.norm(a @ R.T + t - b, axis=1))) > RIGID:
        return None
    return [[float(R[i][0]), float(R[i][1]), float(R[i][2]), float(t[i])] for i in range(3)]


def moved(matrix, size=1.0):
    """Whether a rigid move moves a part of this size at all."""
    turn = max(abs(matrix[i][j] - (1.0 if i == j else 0.0)) for i in range(3) for j in range(3))
    return turn * size > STILL or max(abs(matrix[i][3]) for i in range(3)) > STILL


def _size(vertices):
    xs = list(zip(*vertices)) if vertices else []
    return max((max(c) - min(c) for c in xs), default=0.0)


def frame_poses(base_meshes, meshes):
    """{mesh id: 3 x 4 move} for every mesh that moved rigidly from base_meshes (the model as drawn now) to meshes (a frame); meshes that stayed put are left
    out, and so are meshes that changed shape (they cannot be shown by moving the drawn mesh)."""
    drawn = {str(mesh.get('id')): mesh for mesh in base_meshes}
    poses = {}
    for mesh in meshes:
        key = str(mesh.get('id'))
        first = drawn.get(key)
        if not first:
            continue
        fit = rigid_fit(first.get('vertices') or [], mesh.get('vertices') or [])
        if fit and moved(fit, _size(first.get('vertices') or [])):
            poses[key] = fit
    return poses


def motion_of(matrix):
    """A rigid move as a turn about an axis plus a slide along it: {'angle' (rad), 'axis' (unit), 'point' (on the axis), 'slide' (vector)}."""
    import numpy as np
    R = np.array([row[:3] for row in matrix], float)
    t = np.array([row[3] for row in matrix], float)
    skew = np.array([R[2][1] - R[1][2], R[0][2] - R[2][0], R[1][0] - R[0][1]])
    angle = math.atan2(float(np.linalg.norm(skew)) / 2, (float(np.trace(R)) - 1) / 2)   # atan2, not acos: exact for small turns too
    if angle < 1e-9:
        return {'angle': 0.0, 'axis': None, 'point': None, 'slide': [float(v) for v in t]}
    axis = skew / np.linalg.norm(skew)   # (a turn of 180 deg has no skew part; joints are measured over a small step, so it does not arise)
    along = float(np.dot(t, axis))
    point = np.linalg.lstsq(np.eye(3) - R, t - along * axis, rcond=None)[0]   # (I - R) p = t across the axis: p on the axis
    point = point - axis * float(np.dot(point, axis))
    return {'angle': angle, 'axis': [float(v) for v in axis], 'point': [float(v) for v in point], 'slide': [float(v) for v in along * axis]}


def joint_handles(root: Path, payload: dict) -> dict:
    """motion.handles: how each joint parameter (or `parameters`) moves the parts, measured by rebuilding at the value plus a small step: [{parameter, unit,
    value, min, max, kind: 'revolute' | 'slider', meshes, axis, point (revolute: on the axis), rate (rad or m per unit of the parameter)}]."""
    from mtstudio.motion import assembly_study as study
    params = payload.get('params') or {}
    source, source_path = payload['source'], payload['source_path']
    joints = [row for row in study.joint_parameters(source) if row['value'] is not None]
    if params.get('parameters'):
        joints = [row for row in joints if row['name'] in params['parameters']]
    here = study._build(root, source_path, source)
    if not here['ok']:
        return {'ok': False, 'error': here['error'], 'handles': []}
    handles = []
    for row in joints:
        unit = row['unit']
        low, high = study._limits(source, row['name'], unit)
        # a step big enough that the meshes' rounded vertices (micrometres) do not blur the measure, inside the stops
        step = 10.0 if unit == 'deg' else 10 * math.pi / 180 if unit == 'rad' else 0.01 / study.LENGTH_IN_M.get(unit, 1.0)
        room = max(high - row['value'], row['value'] - low)
        step = min(step, room / 2) if room > 0 else step
        if row['value'] + step > high:
            step = -step
        built = study._build(root, source_path, source, {row['name']: study._value_text(row['value'] + step, unit)})
        if not built['ok']:
            continue
        poses = frame_poses(here['meshes'], built['meshes'])
        if not poses:
            continue
        first = motion_of(next(iter(poses.values())))
        handle = {'parameter': row['name'], 'unit': unit, 'value': row['value'], 'min': None if math.isinf(low) else low, 'max': None if math.isinf(high) else high,
                  'meshes': sorted(poses)}
        if first['angle'] > 1e-9:
            handle.update(kind='revolute', axis=first['axis'], point=first['point'], rate=first['angle'] / step)
        else:
            size = math.sqrt(sum(v * v for v in first['slide']))
            handle.update(kind='slider', axis=[v / size for v in first['slide']], point=None, rate=size / step)
        if step < 0:
            handle['axis'] = [-v for v in handle['axis']]
            handle['rate'] = abs(handle['rate'])
        handles.append(handle)
    return {'ok': True, 'handles': handles}
