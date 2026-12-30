"""Rigid-body motion of an assembly with MuJoCo (pip install mujoco; CPU, Apache 2.0).

The joints come from `discover`; the parts are the model's own meshes. Each joint's parts are one MuJoCo body, nested as the
joints nest; a coupled motion riding on a joint (a pedal that stays level) is a child body tied to it by an equality
constraint. Mass, centre of mass and inertia are integrated from the closed meshes and the part's density (parts without a
material get DEFAULT_DENSITY, and the answer says how many). Every body frame sits at the model origin, so a joint's axis
and position are written exactly as `discover` measured them.

Two runs:

- drop: the base is free. The model is let go just above a floor under its lowest point and moves under gravity, the joints
  free with a little damping. Says whether it comes to rest standing, and how far it tips.
- sweep: the base is held. One joint is driven smoothly across its range while the others hold their pose; the torque (or
  force, for a slide) each joint needs at each moment comes from inverse dynamics. Says what a motor or a hand must provide.

- motors (audit AS-027 round 3): the base is held, motors drive joints at a set speed (a velocity servo with a torque or force limit) and
  the parts collide with each other, each by its convex hull: a part a motor runs into another stops there, the motor stalls, and the
  answer says which parts touched from when, how far each joint got and the most each motor gave.

In drop and motors the parts also collide with each other (a joint's own parent and child are not checked against each other, as MuJoCo
does). In drop, two parts whose convex hulls already overlap at the start (a pin in its hole, a part nested in another) are not checked
against each other, as their hulls would push them apart; the answer names them (audit SIM-018). Joints have no friction beyond the damping. These are rigid bodies: nothing bends.
"""
from __future__ import annotations

import math

import numpy as np

GRAVITY = 9.80665   # standard gravity, the same in every simulation (audit SIM-025)
DEFAULT_DENSITY = 1000.0      # kg/m3 for a part without a material
DAMPING = 0.02                # N m s / rad on every free joint in a drop
STEP = 0.001                  # s
FPS = 30
DROP = {'duration': 3.0, 'height': 0.02, 'damping': DAMPING, 'tilt_x': 0.0, 'tilt_y': 0.0}
SWEEP = {'duration': 3.0}
MOTORS = {'duration': 2.0, 'contact': True}
MOTOR_GAIN = 1.0              # velocity servo gain before it is set from what the joint carries (MOTOR_RESPONSE)
MOTOR_RESPONSE = 0.02         # s: each motor's servo gain is the inertia (or mass) its joint carries over this, so it reaches its speed in about
                              # this time without overshoot, whatever the part weighs; force = gain (speed wanted - speed), within the motor's limit
LIMITS = {'duration': (0.1, 30.0, 'a time in s'), 'height': (0.0, 10.0, 'a height in m'), 'tilt_x': (-180.0, 180.0, 'an angle in degrees'), 'tilt_y': (-180.0, 180.0, 'an angle in degrees'), 'damping': (0.0, 1e4, 'a damping in N m s/rad')}   # audit SIM-014: what a run may ask for
MOTOR_LIMIT = 10.0            # N m (or N) when a motor gives no limit
STALL_SHARE = 0.1             # a motor turning slower than this share of its speed over the last STALL_TIME is stalled
STALL_TIME = 0.2              # s
UPRIGHT_DEG = 30.0            # tipped further than this is "falls over"


# ---------------------------------------------------------------- mass properties of closed triangle meshes
def mesh_mass(mesh, density):
    """(mass, centre, inertia about the centre as a 3x3) of a closed mesh, by signed tetrahedra from the origin."""
    v = np.asarray(mesh['vertices'], float).reshape(-1, 3)
    f = np.asarray(mesh['triangles'], int).reshape(-1, 3)
    a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    vol6 = np.einsum('ij,ij->i', a, np.cross(b, c))
    volume = vol6.sum() / 6.0
    if abs(volume) < 1e-15:
        return 0.0, v.mean(axis=0), np.zeros((3, 3))
    centre = ((a + b + c) * vol6[:, None]).sum(axis=0) / (24.0 * volume)
    # second moments of each tetrahedron (origin, a, b, c): integral of x_i x_j over it
    s = a + b + c
    second = np.zeros((3, 3))
    for i in range(3):
        for j in range(3):
            second[i, j] = (vol6 * (a[:, i] * a[:, j] + b[:, i] * b[:, j] + c[:, i] * c[:, j] + s[:, i] * s[:, j])).sum() / 120.0
    mass = density * volume
    second *= density
    if mass < 0:   # inward-facing triangles: the same solid turned inside out
        mass, second = -mass, -second
    about_origin = np.trace(second) * np.eye(3) - second
    inertia = about_origin - mass * (np.dot(centre, centre) * np.eye(3) - np.outer(centre, centre))
    return float(mass), centre, inertia


def part_mass(mesh):
    """The mass a part states with the property Mass ("13.051 kg", "250 g" or a bare number of kilograms), or None."""
    text = str(((mesh.get('properties') or {}).get('Mass')) or '').strip().lower().replace(',', '.')
    if not text:
        return None
    for unit, factor in (('kg', 1.0), ('g', 0.001)):
        if text.endswith(unit):
            text, scale = text[:-len(unit)].strip(), factor
            break
    else:
        scale = 1.0
    try:
        value = float(text) * scale
    except ValueError:
        return None
    return value if value >= 0 else None


def body_mass(meshes, keys):
    total, moment, parts, defaulted = 0.0, np.zeros(3), [], 0
    for key in keys:
        mesh = meshes[key]
        density = mesh.get('density')
        if not density:
            density = DEFAULT_DENSITY
            defaulted += part_mass(mesh) is None   # a part that states its mass needs no material
        m, c, i = mesh_mass(mesh, float(density))
        exact = mesh.get('volume')   # Open CASCADE's volume of the true shape: a faceted cone or tube is a little smaller than it
        if m > 0 and isinstance(exact, (int, float)) and exact > 0:
            scale = exact * float(density) / m
            if 0.5 < scale < 2.0:
                m, i = m * scale, i * scale
        stated = part_mass(mesh)
        if stated is not None and m > 0:   # a part that states its mass (a hollow link, a motor inside): the shape spreads it, the number sets it
            m, i = stated, i * (stated / m)
        if m > 0:
            parts.append((m, c, i)); total += m; moment += m * c
    if total <= 0:
        return 0.0, np.zeros(3), np.zeros((3, 3)), defaulted
    centre = moment / total
    inertia = np.zeros((3, 3))
    for m, c, i in parts:
        d = c - centre
        inertia += i + m * (np.dot(d, d) * np.eye(3) - np.outer(d, d))
    return total, centre, inertia, defaulted


# ---------------------------------------------------------------- building the MuJoCo model
def _set_inertial(body, mass, centre, inertia):
    body.explicitinertial = True
    body.mass = max(mass, 1e-6)
    body.ipos = centre.tolist()
    full = inertia if mass > 0 else np.eye(3) * 1e-9
    floor = max(1e-10, 1e-6 * float(np.trace(full)))
    body.fullinertia = [max(full[0, 0], floor), max(full[1, 1], floor), max(full[2, 2], floor), full[0, 1], full[0, 2], full[1, 2]]


def _add_geoms(spec, body, meshes, keys, collide, mode='drop'):
    import mujoco
    for key in keys:
        mesh = meshes[key]
        bounds = mesh.get('bounds') or []
        extent = [bounds[i + 3] - bounds[i] for i in range(3)] if len(bounds) == 6 else [1, 1, 1]
        name = f'm{len(spec.meshes)}'
        geom = body.add_geom()
        if min(extent) < 1e-4:   # a flat or line-like part has no hull: a thin box stands in for its collision shape
            geom.type = mujoco.mjtGeom.mjGEOM_BOX
            geom.size = [max(e / 2, 5e-5) for e in extent]
            geom.pos = [(bounds[i] + bounds[i + 3]) / 2 for i in range(3)]
        else:
            m = spec.add_mesh()
            m.name = name
            m.uservert = np.asarray(mesh['vertices'], float).reshape(-1).tolist()
            m.userface = np.asarray(mesh['triangles'], int).reshape(-1).tolist()
            m.maxhullvert = 64
            geom.type = mujoco.mjtGeom.mjGEOM_MESH
            geom.meshname = name
        geom.contype, geom.conaffinity = (1, 1) if collide else (0, 0)   # part on part, and on the floor in drop (audit SIM-018)
        geom.mass = 0.0


def build(meshes, found, mode='drop', floor_z=None, damping=DAMPING, contact=True, drives=(), exclude=(), loops=()):
    """A compiled MuJoCo model of the assembly and how its bodies map back: (model, info). loops: the joints that close a ring, [{name, bodies: [joint or None, joint], pos, axis}]."""
    import mujoco
    spec = mujoco.MjSpec()
    spec.compiler.inertiafromgeom = mujoco.mjtInertiaFromGeom.mjINERTIAFROMGEOM_FALSE
    spec.compiler.autolimits = True
    spec.compiler.degree = False   # ranges and angles here are radians (the compiler assumes degrees otherwise)
    spec.option.timestep = STEP
    spec.option.gravity = [0, 0, -GRAVITY]
    if mode == 'motors':      # a velocity servo on a light part is stiff: its damping is taken implicitly, as MuJoCo advises for velocity actuators
        spec.option.integrator = mujoco.mjtIntegrator.mjINT_IMPLICITFAST
    collide = mode == 'drop' or (mode == 'motors' and contact)
    if mode == 'drop':
        floor = spec.worldbody.add_geom()
        floor.type = mujoco.mjtGeom.mjGEOM_PLANE
        floor.size = [0, 0, 1]
        floor.pos = [0, 0, floor_z or 0.0]
        floor.contype, floor.conaffinity = 0, 1
        floor.friction = [0.8, 0.005, 0.0001]
    joints = found['joints']
    bodies, info = {}, {'bodies': [], 'joints': [], 'riders': [], 'defaulted': 0, 'mass_kg': 0.0}

    def new_body(parent, name, keys):
        body = parent.add_body()
        body.name = name
        mass, centre, inertia, defaulted = body_mass(meshes, keys)
        _set_inertial(body, mass, centre, inertia)
        _add_geoms(spec, body, meshes, keys, collide, mode)
        info['bodies'].append({'name': name, 'parts': list(keys), 'mass_kg': mass})
        info['defaulted'] += defaulted; info['mass_kg'] += mass
        return body

    top = [j for j in joints if j['parent'] is None]
    base_keys = list(found['base'])
    free_joint = None
    if base_keys or len(top) != 1 or mode != 'drop':
        if mode == 'drop':
            root = new_body(spec.worldbody, 'base', base_keys)
            free_joint = root.add_freejoint(); free_joint.name = 'free'
        else:   # held: the base is part of the world
            root = spec.worldbody
            if base_keys:
                _add_geoms(spec, root, meshes, base_keys, collide, mode)
                info['bodies'].append({'name': 'base', 'parts': base_keys, 'mass_kg': body_mass(meshes, base_keys)[0], 'fixed': True})
        bodies[None] = root
    driven, absorbed = [], set()
    for j in joints:
        parent = bodies.get(j['parent'])
        if parent is None and j['parent'] is None:   # no base: the top joint's parts are the free base, its own motion is lost in the free joint
            body = new_body(spec.worldbody, j['parameter'], j['own'])
            free_joint = body.add_freejoint(); free_joint.name = 'free'
            bodies[j['parameter']] = body
            absorbed.add(j['parameter'])
            info['joints'].append({**_joint_summary(j), 'absorbed': True})
            continue
        if j.get('shares'):   # one of several joints moving the same parts (a ball joint): another joint of the lead's body, in order
            if j['shares'] in absorbed:   # the lead became the free base: a free joint already allows this motion
                absorbed.add(j['parameter']); bodies[j['parameter']] = bodies[j['shares']]
                info['joints'].append({**_joint_summary(j), 'absorbed': True})
                continue
            body = bodies[j['shares']]
        else:
            body = new_body(parent, j['parameter'], j['own'])
        joint = body.add_joint()
        joint.name = j['parameter']
        joint.type = mujoco.mjtJoint.mjJNT_HINGE if j['type'] == 'hinge' else mujoco.mjtJoint.mjJNT_SLIDE
        joint.axis, joint.pos = j['axis'], j['pos']
        low, high = j['range']
        if low is not None and high is not None and (j['type'] != 'hinge' or (high - low) * j['ratio'] < 2 * math.pi * 1.99):
            joint.range = [low * j['ratio'], high * j['ratio']]
            joint.limited = mujoco.mjtLimited.mjLIMITED_TRUE
        joint.damping = [damping, 0.0, 0.0]   # MuJoCo 4: linear, then higher terms
        bodies[j['parameter']] = body
        driven.append(j)
        info['joints'].append(_joint_summary(j))
        for n, rider in enumerate(j['riders']):
            rbody = new_body(body, f"{j['parameter']}~{n}", rider['parts'])
            rjoint = rbody.add_joint()
            rjoint.name = f"{j['parameter']}~{n}"
            rjoint.type = mujoco.mjtJoint.mjJNT_HINGE if rider['type'] == 'hinge' else mujoco.mjtJoint.mjJNT_SLIDE
            rjoint.axis, rjoint.pos = rider['axis'], rider['pos']
            eq = spec.add_equality()
            eq.type = mujoco.mjtEq.mjEQ_JOINT
            eq.name1, eq.name2 = rjoint.name, j['parameter']
            coefficients = list(eq.data)
            coefficients[:5] = [0.0, rider['ratio'] / j['ratio'], 0.0, 0.0, 0.0]   # rider = coupling * joint
            eq.data = coefficients
            info['riders'].append({'joint': rjoint.name, 'of': j['parameter'], 'coupling': rider['ratio'] / j['ratio']})
    for drive in drives:      # motors: one velocity servo per driven joint, within its torque (or force) limit
        act = spec.add_actuator()
        act.name = f"motor_{drive['joint']}"
        act.target = drive['joint']
        act.trntype = mujoco.mjtTrn.mjTRN_JOINT
        act.set_to_velocity(kv=MOTOR_GAIN)
        limit = float(drive.get('limit') or MOTOR_LIMIT)
        act.forcerange = [-limit, limit]
        act.forcelimited = mujoco.mjtLimited.mjLIMITED_TRUE
    for a, b in exclude:   # pairs of bodies not checked against each other (their hulls overlap at the start)
        pair = spec.add_exclude()
        pair.bodyname1, pair.bodyname2 = a, b
    for loop in loops:      # the last hinge of a ring (loops.py): its two parts meet at one point; the other joints of the ring keep the direction
        eq = spec.add_equality()
        eq.type, eq.objtype = mujoco.mjtEq.mjEQ_CONNECT, mujoco.mjtObj.mjOBJ_BODY
        eq.name = f"ring {loop['name']}"
        first, second = loop['bodies'] if loop['bodies'][0] is not None else reversed(loop['bodies'])      # every body frame is the model's own as drawn, so the point is the same in both
        eq.name1, eq.name2 = first, second or 'world'
        eq.data[:3] = list(loop['pos'])
    model = spec.compile()
    info['loops'] = [{**loop, 'eq': model.equality(f"ring {loop['name']}").id, 'turned': loop['bodies'][0] is None} for loop in loops]
    info['free'] = free_joint is not None
    return model, info


def _joint_summary(j):
    return {'parameter': j['parameter'], 'type': 'revolute' if j['type'] == 'hinge' else 'slider', 'axis': j['axis'], 'pos': j['pos'],
            'parent': j['parent'], 'shares': j.get('shares'), 'parts': len(j['parts']),
            'source': j.get('source', 'nudged'), 'step': j.get('step')}   # where the joint came from: its joint step, or nudging


# ---------------------------------------------------------------- runs
def _poses(model, data, names):
    out = []
    for name in names:
        bid = model.body(name).id
        q, p = data.xquat[bid], data.xpos[bid]
        out.append([round(float(x), 6) for x in (*q, *p)])
    return out


def _tilt_deg(quat):
    import mujoco
    r = np.zeros(9)
    mujoco.mju_quat2Mat(r, np.asarray(quat, float))
    up = r.reshape(3, 3) @ np.array([0, 0, 1.0])
    return math.degrees(math.acos(max(-1.0, min(1.0, up[2]))))


def checked(defaults: dict, options) -> dict:
    """The run options with the defaults filled in, each a finite number inside LIMITS (audit SIM-014). A wrong one is refused with what it may be."""
    if options is not None and not isinstance(options, dict):
        raise ValueError('options is an object such as {"duration": 3}')
    out = dict(defaults)
    for key, value in (options or {}).items():
        if key not in defaults:
            raise ValueError(f'A run has no option {key!r}; its options are: {", ".join(defaults)}.')
        if key in LIMITS:
            low, high, unit = LIMITS[key]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
                raise ValueError(f'{key} is {unit} from {low:g} to {high:g} (got {value!r}).')
            value = float(value)
        out[key] = value
    return out


def check_drive(drive: dict) -> dict:
    """A motor's speed and torque limit, as finite numbers (audit SIM-014, SIM-016)."""
    out = dict(drive)
    for key, low, high in (('speed', -100.0, 100.0), ('limit', 0.0, 1e6)):
        if key in out and out[key] is not None:
            value = out[key]
            number = not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value)
            inside = number and ((low < value <= high) if key == 'limit' else (low <= value <= high))
            if not inside:
                raise ValueError(f'A motor {key} is a number from {low:g} to {high:g} (got {value!r}).')
            out[key] = float(value)
    return out


def _weighed_as_water(count: int) -> list:
    """The note for parts with no material (audit SIM-019)."""
    if not count:
        return []
    return [f'{count} part{"s have" if count != 1 else " has"} no material and {"were" if count != 1 else "was"} weighed as water (1000 kg/m3): give them a material for true loads.']


def _stopped(stop, step):
    """Stop asked (the Stop button, audit SIM-015): checked every 200 steps."""
    if stop is not None and step % 200 == 0 and stop.is_set():
        raise InterruptedError('Stopped')


def drop(meshes, found, options=None, stop=None):
    import mujoco
    from mtstudio.motion import landing
    o = checked(DROP, options)
    turn = landing.turned(o)      # the start angle: the model turned about its own origin before it is let go
    tilted = bool(o['tilt_x'] or o['tilt_y'])
    corners = landing.points(meshes)
    lowest = float((corners @ turn.T)[:, 2].min()) if tilted else min(m['bounds'][2] for m in meshes.values() if m.get('bounds'))
    floor_z = lowest - o['height']
    model, info = build(meshes, found, 'drop', floor_z, o['damping'])
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)
    nested = _overlapping(model, data)
    if nested:   # parts that already overlap would be pushed apart by their hulls: leave those pairs out and say so
        model, info = build(meshes, found, 'drop', floor_z, o['damping'], exclude=nested)
        data = mujoco.MjData(model)
        mujoco.mj_forward(model, data)
    names = [b['name'] for b in info['bodies'] if not b.get('fixed')]
    root = model.body(names[0]).id
    if tilted:
        free = model.joint('free').qposadr[0]
        mujoco.mju_mat2Quat(data.qpos[free + 3:free + 7], turn.ravel())
        mujoco.mj_forward(model, data)
    centre = turn.T @ (np.array(data.subtree_com[root]) - data.xpos[root])
    at_rest, before, touched = float(data.subtree_com[root][2]), None, None
    samples, path, still_since, settled = [], [], None, None
    every = max(1, round(1 / (FPS * STEP)))
    steps = int(o['duration'] / STEP)
    peak_force, weight = 0.0, max(info['mass_kg'], 1e-9) * GRAVITY
    for step in range(steps + 1):
        _stopped(stop, step)
        if step % every == 0:
            t = step * STEP
            samples.append([round(t, 4), _poses(model, data, names)])
            path.append([round(float(x), 5) for x in data.subtree_com[root]])
        if step == steps:
            break
        if touched is None:      # how it lies and moves before this step, in case it is the last one in free fall
            before = (np.array(data.xmat[root]).reshape(3, 3), np.array(data.xpos[root]), np.array(data.subtree_linvel[root]) if step else np.zeros(3), np.array(data.cvel[root][:3]))
        mujoco.mj_step(model, data)
        if touched is None:
            mujoco.mj_subtreeVel(model, data)
            if any(model.geom_bodyid[g] == 0 for c in range(data.ncon) for g in data.contact[c].geom):
                touched = landing.just_before(*before, centre, at_rest, corners, floor_z) if len(names) == 1 else {}
        force = np.zeros(6)
        total = 0.0
        for c in range(data.ncon):
            mujoco.mj_contactForce(model, data, c, force)
            total += abs(force[0])
        peak_force = max(peak_force, total)
        speed = float(np.max(np.abs(data.qvel))) if model.nv else 0.0
        if speed < 0.01:
            still_since = still_since if still_since is not None else step * STEP
            if settled is None and step * STEP - still_since > 0.3:
                settled = still_since
        else:
            still_since = None
    tilt = _tilt_deg(data.xquat[root])
    fell = tilt > UPRIGHT_DEG
    drop_m = path[0][2] - path[-1][2]
    verdict = 'falls over' if fell else ('stands' if settled is not None else 'still moving')
    why = (f'The base ends {tilt:.0f}° from upright.' + (f' At rest after {settled:.1f} s.' if settled is not None else f' Still moving after {o["duration"]:.1f} s.'))
    return {'mode': 'drop', 'options': o, 'landing': touched or None, 'floor_z': floor_z, 'bodies': [{'name': b['name'], 'parts': b['parts'], 'mass_kg': round(b['mass_kg'], 4)} for b in info['bodies'] if not b.get('fixed')],
            'joints': info['joints'], 'riders': info['riders'], 'samples': samples, 'path': path,
            'summary': {'verdict': verdict, 'why': why, 'tilt_deg': round(tilt, 2), 'settled_s': settled, 'com_drop_m': round(drop_m, 4),
                        'peak_floor_force_n': round(peak_force, 2), 'peak_force_per_weight': round(peak_force / weight, 2),
                        'mass_kg': round(info['mass_kg'], 4), 'parts_without_material': info['defaulted'],
                        'notes': _weighed_as_water(info['defaulted']) + _nested_note(nested)}}


def _overlapping(model, data, depth=1e-4) -> list:
    """Pairs of bodies (by name) whose collision shapes overlap by more than `depth` at the start; the floor is not one of them."""
    import mujoco
    pairs = set()
    for c in range(data.ncon):
        contact = data.contact[c]
        if contact.dist >= -depth:
            continue
        a, b = (int(model.geom_bodyid[g]) for g in (contact.geom1, contact.geom2))
        if a == 0 or b == 0 or a == b:   # the floor (world) or one body
            continue
        pairs.add(tuple(sorted((mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_BODY, a), mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_BODY, b)))))
    return sorted(pairs)


def _nested_note(pairs) -> list:
    if not pairs:
        return []
    shown = '; '.join(f'{a} and {b}' for a, b in pairs[:6]) + (f' and {len(pairs) - 6} more' if len(pairs) > 6 else '')
    return [f'Parts collide with each other by their convex hulls. These pairs already overlap at the start and are not checked against each other: {shown}.']


def _profile(t, duration):
    """0 -> 1 -> 0 over the run, with its rate and acceleration: a minimum-jerk move out in the first half and back in the second
    (s = 10u^3 - 15u^4 + 6u^5), so speed and acceleration are zero at the start, the turn and the end (audit SIM-013: the cosine it replaces
    jumped in acceleration, which showed as made-up torque at rest)."""
    half = duration / 2
    sign, u = (1.0, t / half) if t <= half else (-1.0, (t - half) / half)
    u = min(max(u, 0.0), 1.0)
    s = 10 * u ** 3 - 15 * u ** 4 + 6 * u ** 5
    ds = (30 * u ** 2 - 60 * u ** 3 + 30 * u ** 4) / half
    dds = (60 * u - 180 * u ** 2 + 120 * u ** 3) / half ** 2
    return (s, ds, dds) if sign > 0 else (1 - s, -ds, -dds)


def sweep(meshes, found, joint_name, options=None, stop=None):
    import mujoco
    o = checked(SWEEP, options)
    model, info = build(meshes, found, 'sweep')
    names = [b['name'] for b in info['bodies'] if not b.get('fixed')]
    jmap = {j['parameter']: j for j in found['joints']}
    if joint_name not in jmap or not any(x['parameter'] == joint_name and not x.get('absorbed') for x in info['joints']):
        raise ValueError(f'No joint {joint_name!r} to drive. Joints: ' + ', '.join(x['parameter'] for x in info['joints'] if not x.get('absorbed')))
    j = jmap[joint_name]
    jid = model.joint(joint_name).id
    if model.jnt_limited[jid]:
        low, high = model.jnt_range[jid]
    else:
        low, high = -math.pi / 2, math.pi / 2
    span_low, span_high = max(low, -2 * math.pi), min(high, 2 * math.pi)
    start, end = (span_low, span_high) if span_low < 0 < span_high else (0.0, span_high if abs(span_high) > abs(span_low) else span_low)
    data = mujoco.MjData(model)
    data.eq_active[:] = 0   # the drive sets the coupled joints itself
    riders = [(model.joint(r['joint']).id, r['coupling']) for r in info['riders']]
    dof = {x['parameter']: model.jnt_dofadr[model.joint(x['parameter']).id] for x in info['joints'] if not x.get('absorbed')}
    every = max(1, round(1 / (FPS * STEP)))
    steps = int(o['duration'] / STEP)
    samples, torque_rows = [], []
    peaks, holds, inertia = {name: [0.0, 0.0] for name in dof}, {name: [0.0, 0.0] for name in dof}, {name: 0.0 for name in dof}
    # out to one end, then to the other, then back: q(t) = end * s for the first half, start * s for the second (s rises and falls)
    for step in range(0, steps + 1, every):
        _stopped(stop, 0)   # each sweep sample is two inverse solves: look every time
        t = step * STEP
        half = o['duration'] / 2
        target, phase = (end, t) if t <= half else (start, t - half)
        s, ds, dds = _profile(phase, half)
        q, dq, ddq = target * s, target * ds, target * dds
        data.qpos[:] = model.qpos0
        data.qvel[:] = 0
        data.qacc[:] = 0
        a = model.jnt_qposadr[jid]; data.qpos[a] = q; data.qvel[model.jnt_dofadr[jid]] = dq; data.qacc[model.jnt_dofadr[jid]] = ddq
        for rid, k in riders:
            if _rides_on(model, rid, jid):
                data.qpos[model.jnt_qposadr[rid]] = k * q; data.qvel[model.jnt_dofadr[rid]] = k * dq; data.qacc[model.jnt_dofadr[rid]] = k * ddq
        mujoco.mj_inverse(model, data)
        row = _loads(model, data, dof, riders)
        moving_vel, moving_acc = data.qvel.copy(), data.qacc.copy()
        data.qvel[:] = 0; data.qacc[:] = 0   # the same pose held still: what gravity alone asks of each joint
        mujoco.mj_inverse(model, data)
        still = _loads(model, data, dof, riders)
        data.qvel[:] = moving_vel; data.qacc[:] = moving_acc
        for name in dof:
            if abs(row[name]) > abs(peaks[name][0]):
                peaks[name] = [row[name], q]
            if abs(still[name]) > abs(holds[name][0]):
                holds[name] = [still[name], q]
            inertia[name] = max(inertia[name], abs(row[name] - still[name]))   # what the motion itself adds, apart from holding against gravity
        samples.append([round(t, 4), _poses(model, data, names)])
        torque_rows.append([round(t, 4), round(q, 6), row, still])
    unit = 'deg' if j['type'] == 'hinge' else 'm'
    show = (lambda v: j['default'] + math.degrees(v / j['ratio'])) if unit == 'deg' else (lambda v: j['default'] + v / j['ratio'])   # back to the parameter's value
    per_joint = []
    for name, (tau, at) in peaks.items():
        kind = next(x for x in info['joints'] if x['parameter'] == name)['type']
        hold, hold_at = holds[name]
        per_joint.append({'joint': name, 'unit': 'N m' if kind == 'revolute' else 'N', 'peak': round(abs(tau), 4), 'at': round(show(at), 3),
                          'hold': round(abs(hold), 4), 'hold_at': round(show(hold_at), 3), 'inertia': round(inertia[name], 4)})
    mine = next(r for r in per_joint if r['joint'] == joint_name)
    why = (f"Driving {joint_name} from {show(start):.1f} to {show(end):.1f} {unit} and back in {o['duration']:.1f} s. "
           f"It needs up to {mine['peak']:.2f} {mine['unit']} while moving: {mine['hold']:.2f} {mine['unit']} to hold it against gravity "
           f"and up to {mine['inertia']:.2f} {mine['unit']} more to speed it up and slow it down.")
    return {'mode': 'sweep', 'options': o, 'driven': joint_name, 'range': [round(show(start), 3), round(show(end), 3)], 'unit': unit,
            'bodies': [{'name': b['name'], 'parts': b['parts'], 'mass_kg': round(b['mass_kg'], 4)} for b in info['bodies'] if not b.get('fixed')],
            'joints': info['joints'], 'riders': info['riders'], 'samples': samples, 'torques': torque_rows,
            'summary': {'verdict': 'swept', 'why': why, 'peaks': per_joint, 'mass_kg': round(info['mass_kg'], 4), 'parts_without_material': info['defaulted'],
                        'notes': _weighed_as_water(info['defaulted'])}}


def drivable(found) -> list:
    """The joints a motor can go on: those carried by another joint, or by a base that is held."""
    return [j for j in found['joints'] if j['parent'] is not None or found['base']]


def motors(meshes, found, drives, options=None, stop=None):
    """Motors drive joints at set speeds with the base held, the parts colliding (see the module docstring). drives: [{joint, speed (rad/s or
    m/s), limit (N m or N)}]."""
    import mujoco
    o = checked(MOTORS, options)
    if not drives:
        raise ValueError('Give at least one motor: {joint, speed}')
    drives = [check_drive(drive) for drive in drives]
    free = {j['parameter'] for j in drivable(found)}
    for drive in drives:
        if drive.get('joint') not in free:
            raise ValueError(f"No joint {drive.get('joint')!r} to put a motor on. Joints: " + ', '.join(sorted(free)))
    model, info = build(meshes, found, 'motors', contact=bool(o['contact']), drives=drives)
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)
    full = np.zeros((model.nv, model.nv))
    mujoco.mj_fullM(model, data, full)
    for index, drive in enumerate(drives):      # the servo gain from what the joint carries, so a light part is not thrown about
        dof = model.jnt_dofadr[model.joint(drive['joint']).id]
        gain = max(float(full[dof, dof]), 1e-12) / MOTOR_RESPONSE + 50.0 * float(model.dof_damping[dof])   # and well over the joint's damping
        model.actuator_gainprm[index, 0], model.actuator_biasprm[index, 2] = gain, -gain
        data.ctrl[index] = float(drive.get('speed') or 0.0)
    mujoco.mj_forward(model, data)
    names = [b['name'] for b in info['bodies'] if not b.get('fixed')]
    jmap = {j['parameter']: j for j in found['joints']}
    every = max(1, round(1 / (FPS * STEP)))
    steps = int(o['duration'] / STEP)
    samples, touching, peaks, travel = [], {}, [0.0] * len(drives), []
    body_name = lambda bid: 'base' if bid == 0 else model.body(bid).name
    for step in range(steps + 1):
        _stopped(stop, step)
        t = step * STEP
        if step % every == 0:
            samples.append([round(t, 4), _poses(model, data, names)])
        travel.append([float(data.qpos[model.jnt_qposadr[model.joint(d['joint']).id]]) for d in drives])
        for c in range(data.ncon):
            contact_ = data.contact[c]
            if contact_.dist > 1e-4:
                continue
            pair = sorted({body_name(model.geom_bodyid[contact_.geom1]), body_name(model.geom_bodyid[contact_.geom2])}, key=lambda n: (n == 'base', n))
            if len(pair) == 2:
                touching.setdefault(tuple(pair), round(t, 3))
        for index in range(len(drives)):
            peaks[index] = max(peaks[index], abs(float(data.actuator_force[index])))
        if step == steps:
            break
        mujoco.mj_step(model, data)
    window = max(1, int(STALL_TIME / STEP))
    rows = []
    for index, drive in enumerate(drives):
        j = jmap[drive['joint']]
        hinge = j['type'] == 'hinge'
        start, end, before = travel[0][index], travel[-1][index], travel[max(0, len(travel) - 1 - window)][index]
        wanted = abs(float(drive.get('speed') or 0.0))
        speed = (end - before) * math.copysign(1.0, float(drive.get('speed') or 0.0)) / (window * STEP)   # on the way it is driven (a part held
        # against a stop springs back a little in the soft contact: that is no progress)
        rows.append({'joint': drive['joint'], 'unit': 'deg' if hinge else 'mm', 'speed': wanted,
                     'reached': round(math.degrees(end - start) if hinge else (end - start) * 1000, 3),
                     'peak': round(peaks[index], 4), 'peak_unit': 'N m' if hinge else 'N', 'stalled': wanted > 0 and speed < STALL_SHARE * wanted})
    contacts = [{'pair': list(pair), 'from_s': t} for pair, t in sorted(touching.items(), key=lambda row: row[1])]
    stalled = [row['joint'] for row in rows if row['stalled']]
    why = (f"{len(drives)} motor{'s' if len(drives) != 1 else ''} for {o['duration']:.1f} s. "
           + ('; '.join(f"{row['joint']} {row['reached']:.1f} {row['unit']}" + (' (stalled)' if row['stalled'] else '') for row in rows))
           + ('. ' + '; '.join(f"{a} touches {b} from {t:.2f} s" for (a, b), t in sorted(touching.items(), key=lambda row: row[1])) if touching else ''))
    return {'mode': 'motors', 'options': o, 'drives': drives, 'joints': info['joints'], 'samples': samples,
            'bodies': [{'name': b['name'], 'parts': b['parts'], 'mass_kg': round(b['mass_kg'], 4)} for b in info['bodies'] if not b.get('fixed')],
            'summary': {'verdict': 'stalled' if stalled else 'ran', 'why': why, 'motors': rows, 'contacts': contacts, 'mass_kg': round(info['mass_kg'], 4),
                        'parts_without_material': info['defaulted'], 'notes': _weighed_as_water(info['defaulted'])}}


def _loads(model, data, dof, riders):
    """The torque (or force) each joint must give, after mj_inverse; a coupled rider's load comes back through its coupling."""
    row = {}
    for name, d in dof.items():
        tau = float(data.qfrc_inverse[d])
        for rid, k in riders:
            if _rides_on(model, rid, model.joint(name).id):
                tau += k * float(data.qfrc_inverse[model.jnt_dofadr[rid]])
        row[name] = round(tau, 4)
    return row


def _rides_on(model, rider_joint, joint):
    """Is the rider's body a child of the body that `joint` moves?"""
    return model.body_parentid[model.jnt_bodyid[rider_joint]] == model.jnt_bodyid[joint]
