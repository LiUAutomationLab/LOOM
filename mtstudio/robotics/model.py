"""A robot read from an MT model, as a MuJoCo model: the base of kinematics, planning, control, sensing and export in the Robotics workspace.

Any model whose parts move on joints is a robot here. Its joints come from Motion's discovery (`mtstudio/motion/discover.py`: joint steps first,
nudged parameters as the fallback) and each body's mass, centre and inertia from Motion's own sums (`mtstudio/motion/sim.py: body_mass`), so a
robot weighs and turns here exactly as it does in Simulation > Motion. Nothing is found twice. What this module adds for a robot:

- collision shapes: each part as a few convex pieces (`shapes.py`), not one hull, so an arm does not "hit" what its real parts clear. Next to
  them the part's true mesh is kept (not colliding), for what a lidar or a depth camera sees;
- a self-collision table, as a robot set-up tool makes it: pairs of pieces that touch in the reference pose, and pieces of neighbouring links
  that overlap in nearly every pose (the two sides of a joint), are never reported. Every other pair is checked, neighbours included;
- robots: which arms belong together (robots_of): one per robot used by reference, one for what the model draws itself.
- arms: every chain of joints from the base to a tip (a UR arm has one, a YuMi two), with a tool frame on the tip. Short slides at the end of
  a chain are a gripper's fingers and are kept apart from the arm;
- a scene: a floor, boxes, cylinders and balls standing in the cell, and things held in the tool. The same robot with another scene is
  compiled in well under a second, as the parts are kept;
- joint values in the model's own terms ({parameter: value in degrees or metres}) and back to MuJoCo's;
- a cache: the parts are kept in memory, and on disk by the saved file's hash, as discovery is. Building the parts is the slow step.

Lengths are metres and angles radians inside; `values` (what a person reads and what the model's parameters hold) are degrees and metres.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import re
import tempfile
import threading
from pathlib import Path

import numpy as np

from mtstudio.robotics import shapes

CACHE_VERSION = 8
FINGER_TRAVEL = 0.25          # m: a slide at the end of a chain that travels less than this is a gripper finger
FREE_TURN = 2 * math.pi       # a revolute joint with no stops is searched over one turn each way
TOUCH = 2e-4                  # m: pieces nearer than this in the reference pose are taken as touching there (a joint's two sides)
PENETRATION = 1e-5            # m: pieces overlapping by less than this are touching, not colliding (a hull's own rounding)
ALWAYS = 0.95                 # neighbouring pieces overlapping in this share of random poses always overlap: the joint between them
TABLE_POSES = 160             # random poses the self-collision table is made from
STEP = 0.002                  # s: the time step of a controlled run
DAMPING = 0.05                # N m s/rad on every joint: a little, so a held arm settles
VISUAL_GROUP, PIECE_GROUP, SCENE_GROUP = 2, 0, 1
_MEMORY: dict[str, 'Robot'] = {}
_MEMORY_ORDER: list[str] = []
_MEMORY_LIMIT = 4
_SCENES = 6
_LOCK = threading.Lock()


def available() -> bool:
    try:
        import mujoco  # noqa: F401
        return True
    except ImportError:
        return False


NEEDS_MUJOCO = 'Robotics needs MuJoCo: run  pip install mujoco  in the Studio environment, then restart the Studio'


# ---------------------------------------------------------------- small maths
def rpy_matrix(rpy_deg) -> np.ndarray:
    """Rotation about x, then y, then z of the fixed frame (roll, pitch, yaw in degrees): R = Rz Ry Rx."""
    r, p, y = (math.radians(float(v)) for v in rpy_deg)
    cr, sr, cp, sp, cy, sy = math.cos(r), math.sin(r), math.cos(p), math.sin(p), math.cos(y), math.sin(y)
    return np.array([[cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr],
                     [sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr],
                     [-sp, cp * sr, cp * cr]])


def matrix_rpy(rotation) -> list[float]:
    """Roll, pitch, yaw in degrees of a rotation matrix (R = Rz Ry Rx); at pitch +-90 the roll is taken as 0."""
    r = np.asarray(rotation, float)
    pitch = math.asin(max(-1.0, min(1.0, -r[2, 0])))
    if abs(math.cos(pitch)) > 1e-9:
        roll, yaw = math.atan2(r[2, 1], r[2, 2]), math.atan2(r[1, 0], r[0, 0])
    else:
        roll, yaw = 0.0, math.atan2(-r[0, 1], r[1, 1])
    return [round(math.degrees(v), 6) + 0.0 for v in (roll, pitch, yaw)]


def matrix_quat(rotation) -> list[float]:
    """[w, x, y, z] of a rotation matrix."""
    import mujoco
    quat = np.zeros(4)
    mujoco.mju_mat2Quat(quat, np.ascontiguousarray(rotation, float).reshape(9))
    return [float(v) for v in quat]


def frame_from_axis(z, hint=None) -> np.ndarray:
    """A right-handed frame (rows x, y, z) whose z is the given direction; x is taken as near `hint` (or a model axis) as it can be."""
    z = np.asarray(z, float)
    z = z / np.linalg.norm(z)
    picks = ([np.asarray(hint, float)] if hint is not None else []) + [np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), np.array([0, 0, 1.0])]
    for pick in picks:
        x = pick - z * float(pick @ z)
        if np.linalg.norm(x) > 0.3:
            x = x / np.linalg.norm(x)
            return np.vstack([x, np.cross(z, x), z])
    raise ValueError('no frame for this axis')


def numbers(value, count, what) -> list:
    """`count` finite numbers, or a ValueError that says what was expected."""
    if not isinstance(value, (list, tuple)) or len(value) != count or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in value):
        raise ValueError(f'{what} is {count} number{"s" if count != 1 else ""} (got {value!r})')
    return [float(v) for v in value]


# ---------------------------------------------------------------- the scene around a robot
SCENE_KINDS = {'box': 3, 'cylinder': 2, 'sphere': 1}
SCENE_SIZES = {'box': 'size is [x, y, z] in metres (full lengths)', 'cylinder': 'size is [diameter, height] in metres (its axis along its own z)', 'sphere': 'size is [diameter] in metres'}


def checked_scene(scene) -> dict:
    """A scene as the compiler takes it: {floor: z or None, objects: [...], attached: [...]}; a ValueError names what is wrong."""
    if scene in (None, {}):
        return {'floor': None, 'objects': [], 'attached': []}
    if not isinstance(scene, dict):
        raise ValueError('scene is {"floor": z, "objects": [...], "attached": [...]}')
    floor = scene.get('floor')
    if isinstance(floor, dict):
        floor = floor.get('z', 0.0)
    if floor is not None and (isinstance(floor, bool) or not isinstance(floor, (int, float)) or not math.isfinite(floor)):
        raise ValueError(f'scene.floor is the height of the floor in metres, or null (got {floor!r})')
    out = {'floor': None if floor is None else float(floor), 'objects': [], 'attached': []}
    names = set()
    for field in ('objects', 'attached'):
        rows = scene.get(field) or []
        if not isinstance(rows, list):
            raise ValueError(f'scene.{field} is a list')
        for n, row in enumerate(rows):
            if not isinstance(row, dict):
                raise ValueError(f'scene.{field}[{n}] is {{"name", "kind", "size", "at", "rpy"}}')
            kind = str(row.get('kind') or 'box')
            if kind not in SCENE_KINDS:
                raise ValueError(f'scene.{field}[{n}].kind is one of {", ".join(SCENE_KINDS)} (got {kind!r})')
            size = numbers(row.get('size'), SCENE_KINDS[kind], f'scene.{field}[{n}]: {SCENE_SIZES[kind]}: size')
            if min(size) <= 0:
                raise ValueError(f'scene.{field}[{n}]: every size is above 0')
            name = str(row.get('name') or f'{kind} {n + 1}')[:60]
            if name in names:
                raise ValueError(f'Two things in the scene are called {name!r}: give each its own name')
            names.add(name)
            item = {'name': name, 'kind': kind, 'size': size, 'at': numbers(row.get('at') or [0, 0, 0], 3, f'scene.{field}[{n}].at (x, y, z in metres)'),
                    'rpy': numbers(row.get('rpy') or [0, 0, 0], 3, f'scene.{field}[{n}].rpy (degrees)')}
            if field == 'attached':
                item['arm'] = str(row.get('arm') or '')
            elif row.get('grip'):      # the hand of this arm may touch the thing: it is about to grip it, or has just let it go
                item['grip'] = str(row['grip'])
            out[field].append(item)
    return out


def things_at(scene: dict | None, point, tolerance: float = 0.005) -> list[str]:
    """The names of the scene's things that a point lies in or on (within `tolerance` metres): what a target there is for."""
    found = []
    point = np.asarray(point, float)
    for item in (scene or {}).get('objects') or []:
        local = rpy_matrix(item.get('rpy') or [0, 0, 0]).T @ (point - np.asarray(item['at'], float))
        size = item['size']
        if item['kind'] == 'box':
            inside = bool(np.all(np.abs(local) <= np.asarray(size, float) / 2 + tolerance))
        elif item['kind'] == 'cylinder':
            inside = math.hypot(local[0], local[1]) <= size[0] / 2 + tolerance and abs(local[2]) <= size[1] / 2 + tolerance
        else:
            inside = float(np.linalg.norm(local)) <= size[0] / 2 + tolerance
        if inside:
            found.append(item['name'])
    return found


def _scene_key(scene: dict) -> str:
    return hashlib.sha256(json.dumps(scene, sort_keys=True).encode()).hexdigest()[:16]


# ---------------------------------------------------------------- compiling
def _joint_meta(found) -> list[dict]:
    rows = []
    for j in found['joints']:
        low, high = j['range']
        row = {'name': j['parameter'], 'id': j.get('id'), 'kind': 'revolute' if j['type'] == 'hinge' else 'slider', 'unit': j['unit'],
               'default': float(j['default']), 'ratio': float(j['ratio']), 'q_lower': None if low is None else float(low) * j['ratio'],
               'q_upper': None if high is None else float(high) * j['ratio'], 'parent': j['parent'], 'axis': [float(v) for v in j['axis']],
               'pos': [float(v) for v in j['pos']], 'parts': j['parts'] if isinstance(j['parts'], int) else len(j['parts']), 'source': j.get('source', 'nudged'),
               'step': j.get('step'), 'shares': j.get('shares')}
        if row['q_lower'] is not None and row['q_upper'] is not None and row['q_lower'] > row['q_upper']:      # stops the wrong way round (ratio below zero)
            row['q_lower'], row['q_upper'] = row['q_upper'], row['q_lower']
        rows.append(row)
    return rows


def _add_part(spec, body, source, key, count):
    """One part on a body: its true mesh (seen by rays, never colliding) and its convex pieces (colliding)."""
    import mujoco
    part = source['parts'][key]
    if part.get('vertices') is not None and len(part['triangles']):
        mesh = spec.add_mesh()
        mesh.name = f'vm{count[0]}'
        mesh.uservert = np.asarray(part['vertices'], float).reshape(-1).tolist()
        mesh.userface = np.asarray(part['triangles'], int).reshape(-1).tolist()
        geom = body.add_geom()
        geom.name, geom.type, geom.meshname = f'v:{key}', mujoco.mjtGeom.mjGEOM_MESH, mesh.name
        geom.contype, geom.conaffinity, geom.group, geom.mass = 0, 0, VISUAL_GROUP, 0.0
        count[0] += 1
    for n, corners in enumerate(part['pieces']):
        mesh = spec.add_mesh()
        mesh.name = f'cm{count[0]}'
        mesh.uservert = np.asarray(corners, float).reshape(-1).tolist()
        geom = body.add_geom()
        geom.name, geom.type, geom.meshname = f'c:{key}:{n}', mujoco.mjtGeom.mjGEOM_MESH, mesh.name
        geom.contype, geom.conaffinity, geom.group, geom.mass = 1, 1, PIECE_GROUP, 0.0
        count[0] += 1
    if not part['pieces'] and part.get('box'):      # a flat or line-like part has no hull: a thin box stands in for it
        geom = body.add_geom()
        geom.name, geom.type = f'c:{key}:0', mujoco.mjtGeom.mjGEOM_BOX
        geom.pos, geom.size = part['box'][:3], part['box'][3:]
        geom.contype, geom.conaffinity, geom.group, geom.mass = 1, 1, PIECE_GROUP, 0.0


def _inertial(body, row):
    mass, centre, inertia = row['mass'], np.asarray(row['centre'], float), np.asarray(row['inertia'], float).reshape(3, 3)
    body.explicitinertial = True
    body.mass = max(mass, 1e-6)
    body.ipos = centre.tolist()
    full = inertia if mass > 0 else np.eye(3) * 1e-9
    floor = max(1e-10, 1e-6 * float(np.trace(full)))
    body.fullinertia = [max(full[0, 0], floor), max(full[1, 1], floor), max(full[2, 2], floor), full[0, 1], full[0, 2], full[1, 2]]


def _scene_geom(parent, item, prefix, at=None, rotation=None):
    import mujoco
    geom = parent.add_geom()
    geom.name = f'{prefix}:{item["name"]}'
    size = item['size']
    if item['kind'] == 'box':
        geom.type, geom.size = mujoco.mjtGeom.mjGEOM_BOX, [size[0] / 2, size[1] / 2, size[2] / 2]
    elif item['kind'] == 'cylinder':
        geom.type, geom.size = mujoco.mjtGeom.mjGEOM_CYLINDER, [size[0] / 2, size[1] / 2, 0]
    else:
        geom.type, geom.size = mujoco.mjtGeom.mjGEOM_SPHERE, [size[0] / 2, 0, 0]
    turn = rpy_matrix(item['rpy'])
    position = np.asarray(item['at'], float)
    if rotation is not None:      # given in a tool frame: placed from that frame
        position, turn = np.asarray(at, float) + rotation @ position, rotation @ turn
    geom.pos, geom.quat = position.tolist(), matrix_quat(turn)
    geom.contype, geom.conaffinity, geom.group, geom.mass = 1, 1, SCENE_GROUP, 0.0
    return geom


def compile_model(source: dict, scene: dict | None = None, actuators: bool = False):
    """The MuJoCo model of the robot's parts, with a scene around it. `actuators` adds one torque motor per joint (for a controlled run)."""
    return build_spec(source, scene, actuators).compile()


def build_spec(source: dict, scene: dict | None = None, actuators: bool = False, check_neighbours: bool = True, payloads: dict | None = None):
    """The MuJoCo description `compile_model` compiles. `check_neighbours` False leaves MuJoCo's own rule on (a link never collides with
    the link it hangs from): what a file written for other MuJoCo users should say."""
    import mujoco
    scene = scene or {'floor': None, 'objects': [], 'attached': []}
    spec = mujoco.MjSpec()
    spec.compiler.inertiafromgeom = mujoco.mjtInertiaFromGeom.mjINERTIAFROMGEOM_FALSE
    spec.compiler.autolimits = True
    spec.compiler.degree = False
    spec.option.timestep = STEP
    spec.option.gravity = [0, 0, -source.get('gravity', 9.80665)]
    spec.option.integrator = mujoco.mjtIntegrator.mjINT_IMPLICITFAST
    if check_neighbours:
        spec.option.disableflags |= int(mujoco.mjtDisableBit.mjDSBL_FILTERPARENT)      # neighbouring links are checked too: the table says which pairs never count
    count = [0]
    bodies = {None: spec.worldbody}
    for key in source['base']:
        _add_part(spec, spec.worldbody, source, key, count)
    for row in source['bodies']:
        if row.get('fixed'):
            continue
        if row.get('shares'):      # one of several joints moving the same parts (a ball joint): another joint of the lead's body
            body = bodies[row['shares']]
        else:
            body = bodies[row['parent']].add_body()
            body.name = row['name']
            _inertial(body, row)
            for key in row['parts']:
                _add_part(spec, body, source, key, count)
        joint = body.add_joint()
        joint.name = row['joint']
        joint.type = mujoco.mjtJoint.mjJNT_HINGE if row['type'] == 'hinge' else mujoco.mjtJoint.mjJNT_SLIDE
        joint.axis, joint.pos = row['axis'], row['pos']
        if row['range'][0] is not None and row['range'][1] is not None:
            joint.range = sorted(row['range'])
            joint.limited = mujoco.mjtLimited.mjLIMITED_TRUE
        joint.damping = [DAMPING, 0.0, 0.0]
        bodies[row['name']] = body
        if row.get('rider_of'):
            eq = spec.add_equality()
            eq.type = mujoco.mjtEq.mjEQ_JOINT
            eq.name1, eq.name2 = row['joint'], row['rider_of']
            coefficients = list(eq.data)
            coefficients[:5] = [0.0, row['coupling'], 0.0, 0.0, 0.0]
            eq.data = coefficients
        elif actuators:
            act = spec.add_actuator()
            act.name, act.target, act.trntype = f'motor:{row["joint"]}', row['joint'], mujoco.mjtTrn.mjTRN_JOINT
    for arm in source['arms']:
        site = bodies[arm['tip']].add_site()
        frame = np.asarray(arm['tool']['frame'], float).reshape(3, 3).T
        site.name, site.pos, site.quat = f'tool:{arm["name"]}', list(arm['tool']['point']), matrix_quat(frame)
        site.group = 4
    for arm in source['arms']:      # what each arm carries: a mass at its tool point
        carried = float((payloads or {}).get(arm['name']) or 0.0)
        if carried > 0:
            load = bodies[arm['tip']].add_body()
            load.name, load.pos = f'payload:{arm["name"]}', list(arm['tool']['point'])
            load.explicitinertial, load.mass, load.ipos = True, carried, [0, 0, 0]
            load.fullinertia = [carried * 1e-4] * 3 + [0, 0, 0]
    if scene['floor'] is not None:
        floor = spec.worldbody.add_geom()
        floor.name, floor.type = 'o:floor', mujoco.mjtGeom.mjGEOM_PLANE
        floor.size, floor.pos = [0, 0, 1], [0, 0, scene['floor']]
        floor.contype, floor.conaffinity, floor.group = 1, 1, SCENE_GROUP
    for item in scene['objects']:
        _scene_geom(spec.worldbody, item, 'o')
    arms = {arm['name']: arm for arm in source['arms']}
    for item in scene['attached']:
        arm = arms.get(item.get('arm')) or (source['arms'][0] if source['arms'] else None)
        if arm is None:
            raise ValueError('Nothing can be held: this model has no arm')
        frame = np.asarray(arm['tool']['frame'], float).reshape(3, 3).T
        _scene_geom(bodies[arm['tip']], item, 'a', at=arm['tool']['point'], rotation=frame)
    return spec


def dynamic_spec(source: dict, scene: dict | None = None, payloads: dict | None = None):
    """The description for a run with forces (a controller, an exported MJCF): every joint has a motor, a link does not push on the link
    it hangs from (MuJoCo's own rule), and links that touch in the drawn pose are excluded by name, so the joints are not jammed by their
    own housings. The kinematic checks use the finer table of pieces instead (`Robot.collisions`)."""
    spec = build_spec(source, scene, actuators=True, check_neighbours=False, payloads=payloads)
    body_of = {key: 'world' for key in source['base']}
    hangs_from = {}
    for row in source['bodies']:
        if row.get('shares'):
            continue
        hangs_from[row['name']] = row['parent'] or 'world'
        for key in row['parts']:
            body_of[key] = row['name']
    pairs = set()
    for a, b in source.get('allowed', []):
        first, second = (body_of.get(name.partition(':')[2].rsplit(':', 1)[0]) for name in (a, b))
        if not first or not second or first == second:
            continue
        if 'world' not in (first, second) and (hangs_from.get(first) == second or hangs_from.get(second) == first):
            continue      # MuJoCo leaves these out itself; a link standing on the fixed base it does not
        pairs.add(tuple(sorted((first, second))))
    for first, second in sorted(pairs):
        exclude = spec.add_exclude()
        exclude.bodyname1, exclude.bodyname2 = first, second
    return spec


def _pairs_touching(model, margin=TOUCH) -> set:
    """Names of the geom pairs in contact in the reference pose."""
    import mujoco
    padded = copy.copy(model)
    padded.geom_margin[:] = margin
    data = mujoco.MjData(padded)
    mujoco.mj_kinematics(padded, data)
    mujoco.mj_collision(padded, data)
    name = lambda gid: mujoco.mj_id2name(padded, mujoco.mjtObj.mjOBJ_GEOM, int(gid))
    return {tuple(sorted((name(c.geom1), name(c.geom2)))) for c in data.contact[:data.ncon]}


def _pairs_always(model, touching: set, poses=TABLE_POSES, seed=7) -> set:
    """Names of the pairs of pieces on neighbouring bodies that overlap in nearly every pose: the joint between two links, not a collision."""
    import mujoco
    if model.nq == 0:
        return set()
    data = mujoco.MjData(model)
    rng = np.random.default_rng(seed)
    low = np.where(model.jnt_limited.astype(bool), model.jnt_range[:, 0], -math.pi)
    high = np.where(model.jnt_limited.astype(bool), model.jnt_range[:, 1], math.pi)
    seen: dict[tuple, int] = {}
    name = lambda gid: mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_GEOM, int(gid))
    for _ in range(poses):
        data.qpos[:] = rng.uniform(low, high)
        mujoco.mj_kinematics(model, data)
        mujoco.mj_collision(model, data)
        for pair in {(min(c.geom1, c.geom2), max(c.geom1, c.geom2)) for c in data.contact[:data.ncon] if c.dist < -PENETRATION}:
            a, b = int(model.geom_bodyid[pair[0]]), int(model.geom_bodyid[pair[1]])
            if model.body_parentid[a] == b or model.body_parentid[b] == a:
                seen[pair] = seen.get(pair, 0) + 1
    return {tuple(sorted((name(a), name(b)))) for (a, b), hits in seen.items() if hits >= ALWAYS * poses} - touching


class Robot:
    """One model as a robot. `model` is the compiled MuJoCo model; `source` holds its parts, so the same robot can be compiled with a scene."""

    def __init__(self, source_path, source, scene=None, model=None):
        self.source_path = source_path
        self.source = source
        self.scene = checked_scene(scene)
        self.model = model if model is not None else compile_model(source, self.scene)
        self.key = source.get('key', '')
        self.joints = {row['name']: dict(row) for row in source['joints']}
        self.order = [row['name'] for row in source['joints']]
        self.arms = {row['name']: row for row in source['arms']}
        self.bodies = source['body_list']
        self.labels = source['labels']
        self.notes = list(source.get('notes') or [])
        self._variants: dict[str, 'Robot'] = {}
        self._padded: dict[float, object] = {}
        self._lock = threading.Lock()
        self._index()

    # ------------------------------------------------------------ set-up
    def _index(self):
        import mujoco
        m = self.model
        for row in self.joints.values():
            jid = m.joint(row['name']).id
            row['qadr'], row['dadr'], row['jid'], row['body_id'] = int(m.jnt_qposadr[jid]), int(m.jnt_dofadr[jid]), int(jid), int(m.jnt_bodyid[jid])
        self.riders = [(int(m.jnt_qposadr[m.joint(r['joint']).id]), int(m.jnt_qposadr[m.joint(r['of']).id]), float(r['coupling'])) for r in self.source.get('riders', [])]
        self.geom_name, self.geom_part, self.geom_body, self.geom_label = {}, {}, {}, {}
        for gid in range(m.ngeom):
            name = mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_GEOM, gid) or f'geom{gid}'
            bid = int(m.geom_bodyid[gid])
            self.geom_name[gid] = name
            self.geom_body[gid] = 'world' if bid == 0 else mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_BODY, bid)
            kind, _, rest = name.partition(':')
            if kind in ('c', 'v'):
                part = rest.rsplit(':', 1)[0] if kind == 'c' else rest
                self.geom_part[gid], self.geom_label[gid] = part, self.labels.get(part) or part
            else:
                self.geom_part[gid], self.geom_label[gid] = None, ('the floor' if rest == 'floor' else rest)
        ids = {name: gid for gid, name in self.geom_name.items()}
        allowed = {tuple(sorted((ids[a], ids[b]))) for a, b in self.source.get('allowed', []) if a in ids and b in ids}
        if self.scene['floor'] is not None or self.scene['objects'] or self.scene['attached']:
            for a, b in _pairs_touching(m):      # what stands on the floor or against a scene thing in the reference pose stays so
                if (a.startswith('o:') or b.startswith('o:')) and not (a.startswith('a:') or b.startswith('a:')):
                    allowed.add(tuple(sorted((ids[a], ids[b]))))
            gripped = {'o:' + item['name']: item['grip'] for item in self.scene['objects'] if item.get('grip') in self.arms}
            for gid, name in self.geom_name.items():      # a thing held in the tool does not collide with the hand that holds it, nor one it closes on
                if name in gripped:
                    holder = self.joints[self.arms[gripped[name]]['tip']]['body_id']
                elif name.startswith('a:'):
                    holder = int(m.geom_bodyid[gid])
                else:
                    continue
                for other in range(m.ngeom):
                    body = int(m.geom_bodyid[other])
                    while body not in (0, holder):
                        body = int(m.body_parentid[body])
                    if body == holder and other != gid:
                        allowed.add(tuple(sorted((gid, other))))
        self.allowed = allowed

    def with_scene(self, scene) -> 'Robot':
        """This robot in a scene (a floor, things in the cell, things held). The same scene asked for again is the same compiled model."""
        wanted = checked_scene(scene)
        if wanted == self.scene:
            return self
        key = _scene_key(wanted)
        with self._lock:
            held = self._variants.get(key)
        if held is None:
            held = Robot(self.source_path, self.source, wanted)
            with self._lock:
                if len(self._variants) >= _SCENES:
                    self._variants.pop(next(iter(self._variants)))
                self._variants[key] = held
        return held

    def controlled(self):
        """A MuJoCo model of this robot and scene with one torque motor per joint: what a controller is run on."""
        return self.loaded(None)

    def loaded(self, payloads: dict | None):
        """The controlled model with a mass at each arm's tool point: {arm: kg}."""
        return dynamic_spec(self.source, self.scene, payloads).compile()

    def data(self):
        import mujoco
        return mujoco.MjData(self.model)

    def label(self, part) -> str:
        return self.labels.get(part) or str(part)

    # ------------------------------------------------------------ joint values
    def arm(self, name=None) -> dict:
        """The arm called `name`, or the first (longest) one."""
        if not self.arms:
            raise ValueError('This model has no joints: no parameter turns or slides its parts. Bind a joint\'s angle or offset to a parameter.')
        if name in (None, ''):
            return next(iter(self.arms.values()))
        if name not in self.arms:
            raise ValueError(f'No arm {name!r}. Arms: ' + ', '.join(self.arms))
        return self.arms[name]

    def limits(self, names) -> tuple[np.ndarray, np.ndarray]:
        """Lower and upper joint values (radians or metres from the reference pose) of the named joints; a free revolute joint gets one turn each way."""
        low, high = [], []
        for name in names:
            row = self.joints[name]
            free = FREE_TURN if row['kind'] == 'revolute' else 1.0
            low.append(row['q_lower'] if row['q_lower'] is not None else -free)
            high.append(row['q_upper'] if row['q_upper'] is not None else free)
        return np.asarray(low, float), np.asarray(high, float)

    def to_q(self, values: dict) -> dict:
        """{joint: value as the model's parameter reads (deg or m)} -> {joint: MuJoCo value (rad or m from the reference pose)}."""
        out = {}
        if values is not None and not isinstance(values, dict):
            raise ValueError('Joint values are {joint: number}, in the units the model\'s parameters have (degrees, metres)')
        for name, value in (values or {}).items():
            if name not in self.joints:
                raise ValueError(f'No joint {name!r}. Joints: ' + ', '.join(self.order))
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError(f'The value of {name} is a number (got {value!r})')
            row = self.joints[name]
            delta = float(value) - row['default']
            out[name] = (math.radians(delta) if row['kind'] == 'revolute' else delta) * row['ratio']
        return out

    def to_values(self, q: dict) -> dict:
        out = {}
        for name, value in q.items():
            row = self.joints[name]
            delta = float(value) / row['ratio']
            out[name] = round(row['default'] + (math.degrees(delta) if row['kind'] == 'revolute' else delta), 6) + 0.0
        return out

    def vector(self, names, values: dict | None) -> np.ndarray:
        """The named joints' MuJoCo values as a vector: from `values` (deg, m) where given, else the reference pose."""
        q = self.to_q(values or {})
        return np.asarray([q.get(name, 0.0) for name in names], float)

    def values_of(self, names, vector) -> dict:
        return self.to_values({name: float(v) for name, v in zip(names, vector)})

    def pose(self, data, q: dict):
        """Put the joints at `q` ({joint: rad or m}); the others stay where `data` has them. Coupled riders follow."""
        import mujoco
        for name, value in q.items():
            data.qpos[self.joints[name]['qadr']] = value
        for rider, of, coupling in self.riders:
            data.qpos[rider] = coupling * data.qpos[of]
        mujoco.mj_kinematics(self.model, data)
        mujoco.mj_comPos(self.model, data)

    def set_vector(self, data, names, vector):
        """`pose` for a vector of the named joints' values: what a planner calls thousands of times."""
        import mujoco
        for name, value in zip(names, vector):
            data.qpos[self.joints[name]['qadr']] = value
        for rider, of, coupling in self.riders:
            data.qpos[rider] = coupling * data.qpos[of]
        mujoco.mj_kinematics(self.model, data)

    # ------------------------------------------------------------ tool frame
    def tool_frame(self, data, arm: dict, tcp=None) -> tuple[np.ndarray, np.ndarray]:
        """(position, 3 x 3 rotation) of the arm's tool frame in the model's frame, for the pose `data` holds. `tcp` moves it from the flange:
        {xyz: [m] in the flange frame, rpy: [deg] about its x, y, z}."""
        bid = self.joints[arm['tip']]['body_id']
        r = data.xmat[bid].reshape(3, 3)
        flange = np.asarray(arm['tool']['frame'], float).reshape(3, 3).T   # columns x, y, z in the reference pose
        position = data.xpos[bid] + r @ np.asarray(arm['tool']['point'], float)
        rotation = r @ flange
        offset = tcp or arm.get('tcp')
        if offset:
            position = position + rotation @ np.asarray(offset.get('xyz') or [0, 0, 0], float)
            rotation = rotation @ rpy_matrix(offset.get('rpy') or [0, 0, 0])
        return position, rotation

    def jacobian(self, data, arm: dict, point) -> tuple[np.ndarray, np.ndarray]:
        """The 3 x n position and rotation Jacobians of a point on the arm's tip body, for the arm's joints in order."""
        import mujoco
        jacp, jacr = np.zeros((3, self.model.nv)), np.zeros((3, self.model.nv))
        mujoco.mj_comPos(self.model, data)      # the Jacobian reads what this fills in; a caller may have run the kinematics only
        mujoco.mj_jac(self.model, data, jacp, jacr, np.asarray(point, float), self.joints[arm['tip']]['body_id'])
        columns = [self.joints[name]['dadr'] for name in arm['joints']]
        jp, jr = jacp[:, columns].copy(), jacr[:, columns].copy()
        for rider, of, coupling in self.riders:      # a coupled rider between the base and the tip moves with its joint
            for n, name in enumerate(arm['joints']):
                if self.joints[name]['qadr'] == of:
                    dof = int(np.where(self.model.jnt_qposadr == rider)[0][0])
                    jp[:, n] += coupling * jacp[:, self.model.jnt_dofadr[dof]]
                    jr[:, n] += coupling * jacr[:, self.model.jnt_dofadr[dof]]
        return jp, jr

    # ------------------------------------------------------------ collisions
    def _padded_model(self, clearance: float):
        """A copy of the model whose pieces report contact from `clearance` away (the shared model is never changed: other requests use it)."""
        key = round(clearance, 5)
        with self._lock:
            held = self._padded.get(key)
            if held is None:
                held = copy.copy(self.model)
                held.geom_margin[:] = key
                if len(self._padded) >= 4:
                    self._padded.pop(next(iter(self._padded)))
                self._padded[key] = held
        return held

    def grip_pairs(self, arm, things) -> set:
        """The contact pairs between the hand of `arm` (its last link and what rides on it) and the named scene things: contact the hand is
        there to make, so a check that is given them does not call it a collision."""
        wanted = {'o:' + str(name) for name in things or []}
        if not wanted:
            return set()
        m = self.model
        holder = self.joints[self.arm(arm)['tip']]['body_id']
        hand = []
        for gid in range(m.ngeom):
            body = int(m.geom_bodyid[gid])
            while body not in (0, holder):
                body = int(m.body_parentid[body])
            if body == holder:
                hand.append(gid)
        return {tuple(sorted((gid, other))) for gid, name in self.geom_name.items() if name in wanted for other in hand if other != gid}

    def collisions(self, data, clearance: float = 0.0, allowed=None) -> list[dict]:
        """The pairs of things that run into each other (or come nearer than `clearance`) in the pose `data` holds, deepest first.
        Pairs the self-collision table lists are left out, and those in `allowed` (`grip_pairs`). Parts are checked by their convex pieces."""
        import mujoco
        clearance = max(0.0, float(clearance or 0.0))
        limit = clearance if clearance > 0 else -PENETRATION
        model, where = self.model, data
        if clearance > 0:
            model = self._padded_model(clearance)
            where = mujoco.MjData(model)
            where.qpos[:] = data.qpos
            mujoco.mj_kinematics(model, where)
        mujoco.mj_collision(model, where)
        found = {}
        for c in range(where.ncon):
            contact = where.contact[c]
            pair = (min(contact.geom1, contact.geom2), max(contact.geom1, contact.geom2))
            if pair in self.allowed or contact.dist >= limit or (allowed and pair in allowed):
                continue
            if clearance > 0 and contact.dist >= -PENETRATION:      # only near, not touching: neighbouring links are always near each other
                one, two = int(model.geom_bodyid[pair[0]]), int(model.geom_bodyid[pair[1]])
                if one == two or model.body_parentid[one] == two or model.body_parentid[two] == one:
                    continue
            a, b = self.geom_label[pair[0]], self.geom_label[pair[1]]
            if a == b and self.geom_part[pair[0]] == self.geom_part[pair[1]]:
                continue      # two pieces of one part
            depth = float(-contact.dist)      # below zero: a gap smaller than the clearance asked for
            key = (self.geom_part[pair[0]] or a, self.geom_part[pair[1]] or b)
            if key not in found or depth > found[key]['depth']:
                found[key] = {'a': a, 'b': b, 'a_id': self.geom_part[pair[0]], 'b_id': self.geom_part[pair[1]],
                              'body_a': self.geom_body[pair[0]], 'body_b': self.geom_body[pair[1]],
                              'depth': round(depth, 6), 'point': [round(float(x), 5) for x in contact.pos]}
        return sorted(found.values(), key=lambda row: -row['depth'])

    def collides(self, data) -> bool:
        """Whether any two things run into each other in the pose `data` holds (the quick test a planner asks thousands of times)."""
        import mujoco
        mujoco.mj_collision(self.model, data)
        for c in range(data.ncon):
            contact = data.contact[c]
            if contact.dist < -PENETRATION and (min(contact.geom1, contact.geom2), max(contact.geom1, contact.geom2)) not in self.allowed:
                return True
        return False

    def collision_table(self) -> dict:
        """The self-collision table in words: how many pairs of pieces are checked, and which are never reported and why."""
        m = self.model
        pieces = [gid for gid in range(m.ngeom) if m.geom_contype[gid]]
        pairs = len(pieces) * (len(pieces) - 1) // 2
        same = sum(1 for i, a in enumerate(pieces) for b in pieces[i + 1:] if m.geom_bodyid[a] == m.geom_bodyid[b])
        rows = []
        for a, b in sorted(self.allowed):
            if m.geom_bodyid[a] == m.geom_bodyid[b]:
                continue
            rows.append({'a': self.geom_label[a], 'b': self.geom_label[b], 'body_a': self.geom_body[a], 'body_b': self.geom_body[b],
                         'why': 'touch in the reference pose' if tuple(sorted((self.geom_name[a], self.geom_name[b]))) in {tuple(p) for p in self.source.get('touching', [])}
                         else ('held in the tool' if self.geom_name[a].startswith('a:') or self.geom_name[b].startswith('a:') else
                               ('stands on it' if self.geom_name[a].startswith('o:') or self.geom_name[b].startswith('o:') else 'overlap in every pose: the joint between them'))})
        return {'pieces': len(pieces), 'pairs': pairs, 'same_body': same, 'never_reported': rows, 'checked': pairs - same - len(rows)}

    # ------------------------------------------------------------ meshes back out of the source
    def part_mesh(self, key) -> tuple[np.ndarray, np.ndarray] | None:
        """(vertices, triangles) of a part as the model draws it, in the reference pose."""
        part = self.source['parts'].get(key)
        if not part or part.get('vertices') is None:
            return None
        return np.asarray(part['vertices'], float).reshape(-1, 3), np.asarray(part['triangles'], int).reshape(-1, 3)

    def summary(self) -> dict:
        """What the panels and the agent tools show of the robot."""
        joints = []
        for name in self.order:
            row = self.joints[name]
            scale = (lambda v: None if v is None else round(row['default'] + math.degrees(v / row['ratio']), 4)) if row['kind'] == 'revolute' \
                else (lambda v: None if v is None else round(row['default'] + v / row['ratio'], 6))
            ends = sorted(v for v in (scale(row['q_lower']), scale(row['q_upper'])) if v is not None)
            joints.append({'name': name, 'kind': row['kind'], 'unit': row['unit'], 'value': row['default'], 'lower': ends[0] if len(ends) == 2 else None,
                           'upper': ends[1] if len(ends) == 2 else None, 'parent': row['parent'], 'parts': row['parts'], 'source': row['source'], 'step': row['step'],
                           'axis': row['axis'], 'pos': row['pos']})
        arms = [{'name': arm['name'], 'joints': arm['joints'], 'tip': arm['tip'], 'gripper': arm['gripper'], 'dof': len(arm['joints']),
                 'tool_point': [round(v, 6) for v in arm['tool']['point']], 'approach': [round(v, 6) for v in arm['tool']['frame'][6:9]],
                 'tool_from': arm['tool'].get('from', '')} for arm in self.arms.values()]
        robots = robots_of(self.source['arms'], self.source['joints'], self.source.get('text', ''), Path(self.source_path or '').stem)
        return {'source_path': self.source_path, 'joints': joints, 'arms': arms, 'robots': robots,
                'bodies': [{'name': b['name'], 'parts': [self.label(p) for p in b['parts']], 'part_ids': list(b['parts']), 'mass_kg': round(b['mass_kg'], 4), 'fixed': bool(b.get('fixed'))} for b in self.bodies],
                'mass_kg': round(self.source.get('mass_kg', 0.0), 4), 'moving_mass_kg': round(sum(b['mass_kg'] for b in self.bodies if not b.get('fixed')), 4), 'parts_without_material': self.source.get('defaulted', 0), 'held': self.source.get('held', []),
                'skipped': self.source.get('skipped', []), 'notes': self.notes, 'pieces': int(sum(1 for gid in range(self.model.ngeom) if self.geom_name[gid].startswith('c:')))}


# ---------------------------------------------------------------- building a robot from a model
def _tool(joint, meshes, before=()) -> dict:
    """The flange of a tip joint, read from its own parts: on the joint's axis at the far end of the link when the link runs along the axis (a
    wrist roll), else at the end of the link furthest from the joint (an elbow-like last joint). `frame` rows are x, y, z; z points out of the flange.
    `before`: the parts of the link before it. A joint found by nudging has no origin of its own, only a point level with the average of its parts
    (a gripper on the flange pulls that ahead of the wrist), so its far end is the one away from the link before it."""
    keys = joint.get('own') or []
    points = [np.asarray(meshes[k]['vertices'], float).reshape(-1, 3) for k in keys if k in meshes]
    axis, pos = np.asarray(joint['axis'], float), np.asarray(joint['pos'], float)
    if not points:
        return {'point': pos.tolist(), 'frame': frame_from_axis(axis).reshape(-1).tolist(), 'from': 'the joint itself: its link has no parts'}
    verts = np.vstack(points)
    along = (verts - pos) @ axis
    radial = np.linalg.norm((verts - pos) - np.outer(along, axis), axis=1)
    span = along.max() - along.min()
    if joint['type'] == 'slide' or radial.max() <= 1.5 * max(span, 1e-9):
        start = 0.0
        behind = [np.asarray(meshes[k]['vertices'], float).reshape(-1, 3) for k in before if k in meshes] if joint.get('source') == 'nudged' else []
        if behind:
            behind = np.vstack(behind)
            start = float(((behind.min(axis=0) + behind.max(axis=0)) / 2 - pos) @ axis)
        far = along.max() if abs(along.max() - start) >= abs(along.min() - start) else along.min()
        out = axis if far >= start else -axis
        return {'point': (pos + axis * far).tolist(), 'frame': frame_from_axis(out).reshape(-1).tolist(), 'from': 'on the last joint\'s axis, at the far face of its link'}
    reach = np.linalg.norm(verts - pos, axis=1)
    tip = verts[reach >= np.quantile(reach, 0.98)].mean(axis=0)
    out = tip - pos
    out = out - axis * float(out @ axis)
    return {'point': tip.tolist(), 'frame': frame_from_axis(out, hint=axis).reshape(-1).tolist(), 'from': 'at the end of the last link, furthest from its joint'}


def _arms(joints) -> list[dict]:
    """Every chain from the base to a tip, longest first. Short slides at the end of a chain are fingers: they are the arm's gripper, not its joints."""
    by_name = {j['parameter']: j for j in joints}
    parents = {j['parent'] for j in joints if j['parent']}

    def is_finger(j):
        low, high = j['range']
        travel = (high - low) * abs(j['ratio']) if low is not None and high is not None else None
        return j['type'] == 'slide' and j['parameter'] not in parents and travel is not None and travel <= FINGER_TRAVEL and j['parent'] is not None

    fingers = {j['parameter'] for j in joints if is_finger(j)}
    carrying = {by_name[name]['parent'] for name in fingers}
    tips = [j['parameter'] for j in joints if j['parameter'] not in fingers and (j['parameter'] not in parents or j['parameter'] in carrying)
            and not any(k['parent'] == j['parameter'] and k['parameter'] not in fingers for k in joints)]
    arms = []
    for tip in tips:
        chain, at = [], tip
        while at is not None:
            chain.append(at)
            at = by_name[at]['parent']
        chain.reverse()
        arms.append({'tip': tip, 'joints': chain, 'gripper': sorted(name for name in fingers if by_name[name]['parent'] == tip)})
    arms.sort(key=lambda arm: (-len(arm['joints']), arm['tip']))
    names = _arm_names([arm['joints'] for arm in arms])
    for arm, name in zip(arms, names):
        arm['name'] = name
    return arms


def _arm_names(chains) -> list[str]:
    if len(chains) == 1:
        return ['arm']
    names = []
    for chain in chains:
        prefix = chain[0]
        for name in chain[1:]:
            while prefix and not name.startswith(prefix):
                prefix = prefix[:-1]
        prefix = prefix.rstrip('_-. 0123456789')
        if prefix.lower().endswith('q') and len(prefix) > 1:
            prefix = prefix[:-1]
        names.append(prefix or chain[-1])
    if len(set(names)) != len(names):
        names = [chain[-1] for chain in chains]
    return names


def robots_of(arms, joints, text='', name='') -> list[dict]:
    """The robots of a model, each with the names of its arms and joints: [{name, kind, arms, joints}].
    A robot used by reference is one step of the model (`module Robotics.UR10e left; left.q1 = inputs.leftQ1; ...`), so the arms whose joints drive the
    same step are one robot, named after the step. Arms the model draws itself are one robot, named after the model (a YuMi: two arms, one robot).
    A cell that writes out two robots in its own steps says nothing about which arm is whose: it reads as one robot."""
    text = re.sub(r'//[^\n]*|/\*.*?\*/', ' ', text or '', flags=re.S)
    known = {j['name'] for j in joints}
    lets: dict[str, set] = {}

    def driven(expression) -> set:
        found = set(re.findall(r'\binputs\.(\w+)', expression)) & known
        for word in re.findall(r'(?<![\w.])(\w+)\b(?!\s*[.(])', expression):
            found |= lets.get(word, set())
        return found

    for let, expression in re.findall(r'\blet\s+[\w<>]+\s+(\w+)\s*=\s*([^;]+);', text):
        lets[let] = driven(expression)
    kinds = {step: kind for kind, step in re.findall(r'\bmodule\s+([\w.]+)\s+(\w+)\s*;', text) if not kind.startswith('Geometry.')}
    drives: dict[str, set] = {}
    for step, expression in re.findall(r'(?<![\w.])(\w+)\.\w+\s*=\s*([^;]+);', text):
        if step in kinds:
            drives.setdefault(step, set()).update(driven(expression))
    order = [j['name'] for j in joints]
    groups: dict[str, dict] = {}
    taken = set()
    for arm in arms:
        chain = set(arm['joints'])
        step, count = max(((step, len(moved & chain)) for step, moved in drives.items()), key=lambda row: row[1], default=('', 0))
        if count < 2 or 2 * count < len(chain):      # one joint of a chain is a gripper or a joint step, not a robot
            step = ''
        row = groups.setdefault(step, {'name': step or name or 'robot', 'kind': kinds[step].split('.')[-1] if step else '', 'arms': [], 'joints': set()})
        row['arms'].append(arm['name'])
        row['joints'] |= chain | set(arm['gripper'])
        taken |= row['joints']
    left = known - taken
    for step, moved in drives.items():      # a joint in no arm goes with the robot whose step it drives
        if step in groups:
            groups[step]['joints'] |= moved & left
            left -= moved
    if left:
        own = next(iter(groups.values())) if len(groups) == 1 else groups.setdefault('', {'name': name or 'robot', 'kind': '', 'arms': [], 'joints': set()})
        own['joints'] |= left
    return [{**row, 'joints': [j for j in order if j in row['joints']]} for row in groups.values()]


def _part(mesh) -> dict:
    vertices = np.asarray(mesh['vertices'], float).reshape(-1, 3)
    triangles = np.asarray(mesh['triangles'], int).reshape(-1, 3)
    bounds = mesh.get('bounds') or []
    extent = [bounds[i + 3] - bounds[i] for i in range(3)] if len(bounds) == 6 else list(vertices.max(axis=0) - vertices.min(axis=0)) if len(vertices) else [0, 0, 0]
    pieces = shapes.pieces(vertices, triangles) if len(vertices) >= 4 and min(extent) >= 1e-4 else []
    box = None
    if not pieces and len(vertices):
        low, high = vertices.min(axis=0), vertices.max(axis=0)
        box = [float(v) for v in (low + high) / 2] + [max(float(v) / 2, 5e-5) for v in (high - low)]
    return {'label': mesh.get('label') or '', 'vertices': vertices, 'triangles': triangles, 'pieces': pieces, 'box': box}


def source_of(meshes, found, key='') -> dict:
    """Everything a robot is compiled from, as plain data: the parts with their pieces, the bodies with their mass, the joints and the arms."""
    from mtstudio.motion import sim
    used = set(found['base'])
    for j in found['joints']:
        used.update(j.get('own') or [])
        for rider in j.get('riders') or []:
            used.update(rider['parts'])
    parts = {k: _part(meshes[k]) for k in used if k in meshes}
    labels = {k: (meshes[k].get('label') or k) for k in parts}
    bodies, body_list, riders, defaulted, total = [], [], [], 0, 0.0
    if found['base']:
        mass, centre, inertia, lacking = sim.body_mass(meshes, list(found['base']))
        defaulted += lacking
        total += float(mass)      # the robot's mass is all of it; what moves is the bodies that are not fixed
        body_list.append({'name': 'base', 'parts': list(found['base']), 'mass_kg': float(mass), 'fixed': True, 'centre': [float(v) for v in centre],
                          'inertia': [float(v) for v in np.asarray(inertia).reshape(-1)]})
    lead = {}
    for j in found['joints']:
        low, high = j['range']
        span = [None, None] if low is None or high is None else [float(low) * j['ratio'], float(high) * j['ratio']]
        row = {'name': j['parameter'], 'joint': j['parameter'], 'parent': j['parent'], 'type': j['type'], 'axis': [float(v) for v in j['axis']],
               'pos': [float(v) for v in j['pos']], 'range': span, 'parts': list(j.get('own') or [])}
        if j.get('shares'):
            row['shares'] = lead.get(j['shares'], j['shares'])
            row['parts'] = []
        else:
            mass, centre, inertia, lacking = sim.body_mass(meshes, row['parts'])
            row.update(mass=float(mass), centre=[float(v) for v in centre], inertia=[float(v) for v in np.asarray(inertia).reshape(-1)])
            defaulted += lacking
            total += float(mass)
            body_list.append({'name': j['parameter'], 'parts': row['parts'], 'mass_kg': float(mass)})
            lead[j['parameter']] = j['parameter']
        bodies.append(row)
        for n, rider in enumerate(j.get('riders') or []):
            name = f"{j['parameter']}~{n}"
            mass, centre, inertia, lacking = sim.body_mass(meshes, list(rider['parts']))
            bodies.append({'name': name, 'joint': name, 'parent': j['parameter'], 'type': rider['type'], 'axis': [float(v) for v in rider['axis']],
                           'pos': [float(v) for v in rider['pos']], 'range': [None, None], 'parts': list(rider['parts']), 'mass': float(mass),
                           'centre': [float(v) for v in centre], 'inertia': [float(v) for v in np.asarray(inertia).reshape(-1)],
                           'rider_of': j['parameter'], 'coupling': rider['ratio'] / j['ratio']})
            riders.append({'joint': name, 'of': j['parameter'], 'coupling': rider['ratio'] / j['ratio']})
            body_list.append({'name': name, 'parts': list(rider['parts']), 'mass_kg': float(mass)})
            defaulted += lacking
            total += float(mass)
    arms = _arms(found['joints'])
    by_name = {j['parameter']: j for j in found['joints']}
    for arm in arms:
        tip = by_name[arm['tip']]
        arm['tool'] = _tool(tip, meshes, (by_name.get(tip.get('parent')) or {}).get('own') or found['base'])
    notes = []
    if defaulted:
        notes.append(f"{defaulted} part{'s have' if defaulted != 1 else ' has'} no material and {'were' if defaulted != 1 else 'was'} "
                     'weighed as water (1000 kg/m3): give them a material for true loads.')
    cut = sum(1 for part in parts.values() if len(part['pieces']) > 1)
    notes.append('Parts collide by convex pieces' + (f' ({cut} part{"s" if cut != 1 else ""} cut into several)' if cut else '')
                 + ': a hole or a pocket smaller than a piece is checked as if it were filled in.')
    source = {'key': key, 'version': CACHE_VERSION, 'parts': parts, 'labels': labels, 'base': list(found['base']), 'bodies': bodies, 'body_list': body_list,
              'riders': riders, 'joints': _joint_meta(found), 'arms': arms, 'mass_kg': total, 'defaulted': defaulted,
              'held': found.get('held', []), 'skipped': found.get('skipped', []), 'notes': notes, 'allowed': [], 'touching': []}
    model = compile_model(source)
    touching = _pairs_touching(model)
    always = _pairs_always(model, touching)
    source['touching'] = sorted(list(pair) for pair in touching)
    source['allowed'] = sorted(list(pair) for pair in touching | always)
    return source


def from_parts(source_path, meshes, found, key='') -> Robot:
    """The robot of a built model: `meshes` as `discover.build` gives them and `found` as discovery gives the joints."""
    if not available():
        raise ValueError(NEEDS_MUJOCO)
    return Robot(source_path, source_of(meshes, found, key))


# ---------------------------------------------------------------- cache
def _key(root, source_path) -> str:
    text = (Path(root) / source_path).read_bytes()
    return hashlib.sha256(text + str(source_path).encode() + f'robot{CACHE_VERSION}'.encode()).hexdigest()[:24]


def _text(root, source_path) -> str:
    return (Path(root) / source_path).read_text(encoding='utf-8', errors='replace')


def _folder() -> Path:
    folder = Path(tempfile.gettempdir()) / 'mtstudio-robotics'
    folder.mkdir(exist_ok=True)
    return folder


def _save(source: dict, stem: Path):
    arrays, parts = {}, {}
    for n, (key, part) in enumerate(source['parts'].items()):
        arrays[f'v{n}'], arrays[f'f{n}'] = np.asarray(part['vertices'], np.float32), np.asarray(part['triangles'], np.int32)
        for k, piece in enumerate(part['pieces']):
            arrays[f'p{n}_{k}'] = np.asarray(piece, np.float64)
        parts[key] = {'n': n, 'label': part['label'], 'pieces': len(part['pieces']), 'box': part['box']}
    np.savez_compressed(str(stem) + '.npz', **arrays)
    Path(str(stem) + '.json').write_text(json.dumps({**{k: v for k, v in source.items() if k != 'parts'}, 'parts': parts}), encoding='utf-8')


def _read(stem: Path) -> dict:
    record = json.loads(Path(str(stem) + '.json').read_text(encoding='utf-8'))
    if record.get('version') != CACHE_VERSION:
        raise ValueError('an older cache')
    with np.load(str(stem) + '.npz') as arrays:
        parts = {}
        for key, row in record['parts'].items():
            n = row['n']
            parts[key] = {'label': row['label'], 'vertices': np.asarray(arrays[f'v{n}'], float), 'triangles': np.asarray(arrays[f'f{n}'], int),
                          'pieces': [np.asarray(arrays[f'p{n}_{k}'], float) for k in range(row['pieces'])], 'box': row['box']}
    record['parts'] = parts
    return record


def _remember(key, robot):
    with _LOCK:
        _MEMORY[key] = robot
        if key in _MEMORY_ORDER:
            _MEMORY_ORDER.remove(key)
        _MEMORY_ORDER.append(key)
        while len(_MEMORY_ORDER) > _MEMORY_LIMIT:
            _MEMORY.pop(_MEMORY_ORDER.pop(0), None)


def load(root, source_path, refresh=False, progress=None) -> Robot:
    """The robot of a saved model. The first load of a file builds its parts (as slow as opening it); later loads read the cache."""
    if not source_path:
        raise ValueError('Open a model first')
    if not available():
        raise ValueError(NEEDS_MUJOCO)
    root = Path(root)
    if not (root / source_path).is_file():
        raise ValueError(f'No model {source_path}: save it first (Robotics works on the saved file).')
    key = _key(root, source_path)
    with _LOCK:
        held = None if refresh else _MEMORY.get(key)
    if held is not None:
        return held
    stem = _folder() / key
    if not refresh and Path(str(stem) + '.json').exists() and Path(str(stem) + '.npz').exists():
        try:
            robot = Robot(source_path, {**_read(stem), 'text': _text(root, source_path)})
            _remember(key, robot)
            return robot
        except (OSError, ValueError, KeyError):
            pass
    from mtstudio.motion import discover
    if progress:
        progress('finding the joints')
    found = discover.discover_cached(root, source_path, refresh=refresh,
                                     **({'progress': lambda done, total: progress(f'finding the joints: {done} of {total} parameters')} if progress else {}))
    if progress:
        progress('building the parts')
    meshes = discover.build(root, source_path)
    if progress:
        progress('shaping the parts for collision checks')
    robot = from_parts(source_path, meshes, found, key)
    try:
        _save(robot.source, stem)
    except OSError:
        pass
    robot.source['text'] = _text(root, source_path)      # read from the file each time, so a robot kept from before has it too
    _remember(key, robot)
    return robot


def is_cached(root, source_path) -> bool:
    """Whether this saved file's robot is ready without building its parts (the panels say "a minute" or not from this)."""
    try:
        key = _key(Path(root), source_path)
    except OSError:
        return False
    with _LOCK:
        if key in _MEMORY:
            return True
    return Path(str(_folder() / key) + '.json').exists()
