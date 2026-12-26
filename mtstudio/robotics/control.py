"""Joint control, tried on the model: the torque each joint needs to hold a pose, and how well a controller follows a timed motion.

- `holding`: the torque (a slide: the force) gravity asks of every joint at a pose, with what the arm carries, beside the joint's limit;
- `worst_holding`: the same over many poses inside the stops: the figure a drive is sized by;
- `track`: a run in MuJoCo where every joint has a torque motor and a controller follows a timed motion (a program run, a timed path):
  torque = what gravity and the motion's own inertia ask (worked out from the model, "computed torque") + a spring and damper on the
  error, scaled by each joint's inertia so one stiffness (a bandwidth in Hz) suits small and large joints alike. Torques stop at the
  joints' limits when the station gives them. The answer says how far each joint strayed, its peak torque and whether it ran into its limit.

The run is the model's rigid parts with the masses its materials give: no gear friction, no flexing, no motor lag. Tracking here is
the best the controller could do on a perfect drive; a real arm strays more.
"""
from __future__ import annotations

import math

import numpy as np

from mtstudio.robotics import kinematics
from mtstudio.robotics.model import Robot

BANDWIDTH = 5.0       # Hz: how stiff the controller is
HIT = 0.0005        # m: pieces pushed this far into each other in a run count as the arm running into something
DAMPING_RATIO = 1.0
LONGEST = 600.0       # s of motion one run follows


def _payloads(robot: Robot, station: dict | None, payload) -> dict:
    out = {name: float((row or {}).get('payload_kg') or 0.0) for name, row in ((station or {}).get('arms') or {}).items() if name in robot.arms}
    if payload is not None:
        if isinstance(payload, dict):
            for name, value in payload.items():
                robot.arm(name)
                out[name] = float(value)
        else:
            out[robot.arm(None)['name']] = float(payload)
    for name, value in out.items():
        if not math.isfinite(value) or value < 0 or value > 5000:
            raise ValueError(f'The payload of {name} is a mass in kg, from 0 to 5000')
    return {name: value for name, value in out.items() if value > 0}


def _limits(robot: Robot, station: dict | None) -> dict:
    return {name: float(row['torque']) for name, row in ((station or {}).get('limits') or {}).items() if name in robot.joints and isinstance(row, dict) and row.get('torque')}


def _unit(robot: Robot, name) -> str:
    return 'N m' if robot.joints[name]['kind'] == 'revolute' else 'N'


def _rows(robot: Robot, loads, limits) -> list[dict]:
    rows = []
    for name, load in zip(robot.order, loads):
        limit = limits.get(name)
        row = {'joint': name, 'load': round(float(load), 4), 'unit': _unit(robot, name), 'limit': limit}
        if limit:
            row['share'] = round(abs(float(load)) / limit, 4)
        rows.append(row)
    return rows


def holding(robot: Robot, values: dict | None = None, station: dict | None = None, payload=None) -> dict:
    """What every joint must hold against gravity at a pose. {joints: [{joint, load, unit, limit, share}], over: [joints past their limit], payload}."""
    import mujoco
    carried = _payloads(robot, station, payload)
    model = robot.loaded(carried)
    data = mujoco.MjData(model)
    for name, q in robot.to_q(values or {}).items():
        data.qpos[model.jnt_qposadr[model.joint(name).id]] = q
    for joint, lead, coupling in robot.riders:
        data.qpos[joint] = coupling * data.qpos[lead]
    mujoco.mj_forward(model, data)
    loads = [data.qfrc_bias[model.jnt_dofadr[model.joint(name).id]] for name in robot.order]
    limits = _limits(robot, station)
    rows = _rows(robot, loads, limits)
    return {'joints': rows, 'over': [row['joint'] for row in rows if row.get('share', 0) > 1.0], 'payload': carried,
            'note': 'Gravity only, the arm standing still: speeding up and slowing down ask for more.'}


def worst_holding(robot: Robot, station: dict | None = None, payload=None, poses: int = 400, seed: int = 5) -> dict:
    """The largest holding load on every joint over poses inside the stops, and the pose that gives it."""
    import mujoco
    carried = _payloads(robot, station, payload)
    model = robot.loaded(carried)
    data = mujoco.MjData(model)
    rng = np.random.default_rng(seed)
    low, high = robot.limits(robot.order)
    adr = [int(model.jnt_qposadr[model.joint(name).id]) for name in robot.order]
    dof = [int(model.jnt_dofadr[model.joint(name).id]) for name in robot.order]
    worst, where = np.zeros(len(adr)), [None] * len(adr)
    for n in range(max(1, int(poses))):
        q = np.zeros(len(adr)) if n == 0 else rng.uniform(low, high)
        data.qpos[:] = 0
        data.qpos[adr] = q
        for joint, lead, coupling in robot.riders:
            data.qpos[joint] = coupling * data.qpos[lead]
        data.qvel[:] = 0
        mujoco.mj_forward(model, data)
        loads = np.abs(data.qfrc_bias[dof])
        for k in np.where(loads > worst)[0]:
            worst[k], where[k] = loads[k], robot.to_values(dict(zip(robot.order, (float(v) for v in q))))
    limits = _limits(robot, station)
    rows = _rows(robot, worst, limits)
    for row, pose in zip(rows, where):
        row['pose'] = pose
    return {'joints': rows, 'over': [row['joint'] for row in rows if row.get('share', 0) > 1.0], 'payload': carried, 'poses': int(poses),
            'note': 'The largest of many random poses: a figure to size a drive by, not a proof of the very worst pose.'}


def track(robot: Robot, frames: list, station: dict | None = None, payload=None, bandwidth: float = BANDWIDTH, model_payload=None, fps: int = 25,
          stop=None, progress=None) -> dict:
    """Follow a timed motion (`frames`: [[t, {joint: value}, ...]]) with a computed-torque controller in MuJoCo.
    `payload` is what the arm really carries; `model_payload` is what the controller thinks it carries (None: the same) — a wrong one shows
    how far the arm sags. Returns the joints' largest and usual error, peak torque, and frames to play."""
    import mujoco
    if not isinstance(frames, list) or len(frames) < 2:
        raise ValueError('Tracking needs a timed motion of at least two samples: run a program or time a path first')
    if not 0.2 <= float(bandwidth) <= 50:
        raise ValueError('bandwidth is the controller\'s stiffness in Hz, from 0.2 to 50')
    times = np.asarray([float(frame[0]) for frame in frames])
    if np.any(np.diff(times) < 0):
        raise ValueError('The motion\'s times must rise')
    if times[-1] - times[0] > LONGEST:
        raise ValueError(f'A tracking run follows at most {LONGEST:g} s of motion')
    names = list(robot.order)
    wanted = np.asarray([[robot.to_q({name: frame[1].get(name, robot.joints[name]['default'])})[name] for name in names] for frame in frames])
    keep = np.concatenate([[True], np.diff(times) > 1e-9])
    times, wanted = times[keep] - times[0], wanted[keep]
    carried = _payloads(robot, station, payload)
    believed = carried if model_payload is None else _payloads(robot, None, model_payload)
    plant, internal = robot.loaded(carried), robot.loaded(believed)
    data, inner = mujoco.MjData(plant), mujoco.MjData(internal)
    adr = [int(plant.jnt_qposadr[plant.joint(name).id]) for name in names]
    dof = [int(plant.jnt_dofadr[plant.joint(name).id]) for name in names]
    motors = [int(plant.actuator(f'motor:{name}').id) for name in names]
    limits = _limits(robot, station)
    cap = np.asarray([limits.get(name, np.inf) for name in names])
    omega = 2 * math.pi * float(bandwidth)
    kp, kd = omega * omega, 2 * DAMPING_RATIO * omega
    step = plant.opt.timestep
    speed = np.gradient(wanted, times, axis=0) if len(times) > 2 else np.zeros_like(wanted)
    accel = np.gradient(speed, times, axis=0) if len(times) > 2 else np.zeros_like(wanted)
    data.qpos[adr] = wanted[0]
    for joint, lead, coupling in robot.riders:
        data.qpos[joint] = coupling * data.qpos[lead]
    mujoco.mj_forward(plant, data)
    total = float(times[-1]) + 0.3      # a little after the end, to see it settle
    steps = int(math.ceil(total / step))
    every = max(1, int(round(1.0 / (fps * step))))
    error_max, error_sq, torque_max, clipped = np.zeros(len(names)), np.zeros(len(names)), np.zeros(len(names)), np.zeros(len(names), bool)
    out_frames, energy, hits = [], 0.0, {}
    pushed = np.zeros(internal.nv)
    for n in range(steps + 1):
        if stop is not None and n % 200 == 0 and stop.is_set():
            raise InterruptedError('Stopped')
        t = min(n * step, float(times[-1]))
        q_des = np.asarray([np.interp(t, times, wanted[:, k]) for k in range(len(names))])
        v_des = np.asarray([np.interp(t, times, speed[:, k]) for k in range(len(names))]) if n * step <= times[-1] else np.zeros(len(names))
        a_des = np.asarray([np.interp(t, times, accel[:, k]) for k in range(len(names))]) if n * step <= times[-1] else np.zeros(len(names))
        q, v = data.qpos[adr].copy(), data.qvel[dof].copy()
        inner.qpos[:], inner.qvel[:] = data.qpos, data.qvel      # the controller's own model at the measured state
        mujoco.mj_forward(internal, inner)
        ask = np.zeros(internal.nv)
        ask[dof] = a_des + kp * (q_des - q) + kd * (v_des - v)
        mujoco.mj_mulM(internal, inner, pushed, ask)      # inertia x the acceleration asked for
        torque = (pushed + inner.qfrc_bias)[dof]
        over = np.abs(torque) > cap
        clipped |= over
        torque = np.clip(torque, -cap, cap)
        data.ctrl[motors] = torque
        error = np.abs(q_des - q)
        error_max = np.maximum(error_max, error)
        error_sq += error * error
        torque_max = np.maximum(torque_max, np.abs(torque))
        energy += float(np.abs(torque * v).sum()) * step
        if n % every == 0:
            mujoco.mj_kinematics(plant, data)
            values = robot.to_values(dict(zip(names, (float(x) for x in q))))
            out_frames.append([round(n * step, 4), values, _poses(robot, plant, data), [round(float(x), 6) for x in np.abs(q_des - q)]])
            if progress and n % (every * 25) == 0:
                progress(f'{n * step:.1f} of {total:.1f} s')
        mujoco.mj_step(plant, data)
        for c in range(data.ncon):      # what the arm runs into on the way: the errors after that are the contact's, not the controller's
            contact = data.contact[c]
            if contact.dist < -HIT:
                ends = sorted((int(contact.geom1), int(contact.geom2)), key=lambda gid: int(plant.geom_bodyid[gid]) == 0)      # what moves is named first
                pair = (_thing(robot, plant, ends[0]), _thing(robot, plant, ends[1]))
                if pair[0] != pair[1] and pair[::-1] not in hits:
                    hits.setdefault(pair, round(n * step, 3))
        if not np.all(np.isfinite(data.qpos)):
            raise ValueError('The run blew up: the controller is too stiff for this time step. Lower the bandwidth.')
    rows = []
    for k, name in enumerate(names):
        revolute = robot.joints[name]['kind'] == 'revolute'
        scale = (180.0 / math.pi if revolute else 1.0) / abs(robot.joints[name]['ratio'])
        row = {'joint': name, 'unit': 'deg' if revolute else 'm', 'max_error': round(float(error_max[k]) * scale, 5),
               'rms_error': round(float(math.sqrt(error_sq[k] / (steps + 1))) * scale, 5), 'peak_load': round(float(torque_max[k]), 3), 'load_unit': _unit(robot, name),
               'limit': limits.get(name), 'at_limit': bool(clipped[k])}
        rows.append(row)
    arm = next(iter(robot.arms.values()), None)
    tool_error = None
    if arm is not None:      # how far the tool point strayed, at the samples kept
        check, tool_error = robot.data(), 0.0
        for frame in out_frames:
            when = min(frame[0], float(times[-1]))
            ideal = {name: float(np.interp(when, times, wanted[:, k])) for k, name in enumerate(names)}
            robot.pose(check, ideal)
            should = robot.tool_frame(check, arm)[0].copy()
            robot.pose(check, robot.to_q(frame[1]))
            tool_error = max(tool_error, float(np.linalg.norm(robot.tool_frame(check, arm)[0] - should)))
    ran_into = [{'a': a, 'b': b, 'at': at} for (a, b), at in sorted(hits.items(), key=lambda item: item[1])]
    note = 'Rigid parts on perfect drives: no gear friction, flexing or motor lag. A real arm strays more than this.'
    if ran_into:
        first = ran_into[0]
        note = f"{first['a']} ran into {first['b']} at {first['at']:g} s: the errors after that come from the contact, not the controller. " + note
    return {'duration': round(float(times[-1]), 4), 'joints': rows, 'at_limit': [row['joint'] for row in rows if row['at_limit']], 'bandwidth': float(bandwidth),
            'payload': carried, 'model_payload': believed, 'tool_error': None if tool_error is None else round(tool_error, 6), 'energy_j': round(energy, 2),
            'frames': out_frames, 'bodies': kinematics.moving_bodies(robot), 'hits': ran_into[:12], 'note': note}


def _thing(robot: Robot, model, gid: int) -> str:
    """What a geom of a run's model is, as a person names it: the part's label, a scene thing, the floor."""
    import mujoco
    name = mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_GEOM, gid) or f'geom {gid}'
    kind, _, rest = name.partition(':')
    if kind == 'c':
        part = rest.rsplit(':', 1)[0]
        return robot.labels.get(part) or part
    return 'the floor' if rest == 'floor' else (rest or name)


def _poses(robot: Robot, model, data) -> list:
    """Body poses of a run's model in the order `kinematics.moving_bodies` names them."""
    out = []
    for body in kinematics.moving_bodies(robot):
        bid = model.body(body['name']).id
        out.append([round(float(v), 6) for v in (*data.xquat[bid], *data.xpos[bid])])
    return out
