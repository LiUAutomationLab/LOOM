"""Dynamics of an assembly with joints: what its joints carry while mass, loads, springs and motors act on it (Simulation > Dynamics > Joint forces).

The model of sim.py (rigid bodies on joints, MuJoCo, the base held) with four things added:

- loads    a force or a torque on a part, at a point of it, for the whole run or a span of time, in the directions of the world or of the part;
- springs  and dampers between two points of parts (or the held base), and on a joint, with friction in a joint. Nothing is assumed: what is not given is zero;
- motors   that hold a joint at a speed from the first moment. The torque is found at each step from the moving system itself, so the speed is the one
           asked for as long as the motor's limit allows it;
- loops    a linkage whose parts close a ring (loops.py finds its joints) is a tree of joints with the last joint of each ring held by a constraint.

At every step the full force and torque from the part a joint hangs on to the part it carries is read (mj_rnePostConstraint), at the joint's own point.
The run is done again with half the time step, and the change of the largest joint force is reported.

SI units: metres, newtons, seconds, radians.
"""
from __future__ import annotations

import csv
import io
import math

import numpy as np

from mtstudio.motion import sim

STEP = 0.0005                 # s
MOST_STEPS = 60_000
TIMES = 400                   # moments kept for the graphs, and the peaks besides
SETTLED = 0.02                # half the time step may change the largest joint force by no more than this share
OPEN = 1e-4                   # m: a ring that opens further than this is said
DYNAMICS = {'duration': 2.0, 'contact': False, 'gravity': True}


# ---------------------------------------------------------------- what is asked
def _number(value, what, low=-math.inf, high=math.inf):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f'{what} must be a number' + (f' from {low:g}' if low > -math.inf else '') + (f' to {high:g}' if high < math.inf else '') + f' (got {value!r})')
    return float(value)


def _vector(value, what):
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        raise ValueError(f'{what} needs three numbers')
    return np.array([_number(v, what) for v in value])


def _place(end, where, what):
    """(body name or None for what is held, the point as drawn) of {mesh, at}; no mesh: a point that stands still."""
    at, mesh = _vector((end or {}).get('at'), f'{what}: the point'), (end or {}).get('mesh')
    if mesh is None:
        return None, at
    if mesh not in where:
        raise ValueError(f'{what}: no part {mesh!r} in the model as it builds now: pick it again')
    return where[mesh], at


def checked(found, info, given: dict) -> dict:
    """The loads, springs, joint springs and motors, checked, with the body each acts on."""
    where = {key: (None if body.get('fixed') else body['name']) for body in info['bodies'] for key in body['parts']}
    names = {j['parameter']: j for j in found['joints']}

    def joint(name, what):
        if name not in names:
            raise ValueError(f"{what}: no joint {name!r}. Joints: {', '.join(names) or 'none'}")
        return names[name]
    out = {'loads': [], 'springs': [], 'joints': [], 'motors': []}
    for n, row in enumerate(given.get('loads') or [], 1):
        body, at = _place({'mesh': row.get('mesh'), 'at': row.get('at') or [0, 0, 0]}, where, f'Load {n}')
        if body is None:
            raise ValueError(f'Load {n} is on a part that is held: it moves nothing. Pick a part that moves')
        kind, frame = row.get('kind', 'force'), row.get('frame', 'world')
        if kind not in ('force', 'torque') or frame not in ('world', 'part'):
            raise ValueError(f'Load {n} is a force or a torque, in the directions of the world or of the part')
        start, end = _number(row.get('from', 0.0) or 0.0, f'Load {n}: from', 0), row.get('to')
        end = math.inf if end is None else _number(end, f'Load {n}: to', 0)
        if end <= start:
            raise ValueError(f'Load {n} ends before it starts')
        out['loads'].append({'body': body, 'at': at, 'vector': _vector(row.get('vector'), f'Load {n}'), 'kind': kind, 'frame': frame, 'from': start, 'to': end})
    for n, row in enumerate(given.get('springs') or [], 1):
        (a, pa), (b, pb) = (_place(row.get(end), where, f'Spring {n}') for end in ('a', 'b'))
        if a == b:
            raise ValueError(f'Spring {n} has both ends on parts that do not move against each other')
        drawn = float(np.linalg.norm(pb - pa))
        stiffness, damping = (_number(row.get(key) or 0.0, f'Spring {n}: {key}', 0) for key in ('stiffness', 'damping'))
        if not stiffness and not damping:
            raise ValueError(f'Spring {n} has no stiffness and no damping: give one of them')
        rest = drawn if row.get('length') is None else _number(row['length'], f'Spring {n}: length', 0)
        if drawn < 1e-9:
            raise ValueError(f'Spring {n} has both ends in one place, so it has no direction')
        out['springs'].append({'a': a, 'b': b, 'pa': pa, 'pb': pb, 'stiffness': stiffness, 'damping': damping, 'length': rest, 'name': f'spring {n}'})
    for row in given.get('joints') or []:
        j = joint(row.get('joint'), 'Spring in a joint')
        out['joints'].append({'joint': j['parameter'], 'rest': _number(row.get('rest') or 0.0, f"{j['parameter']}: rest"),
                              **{key: _number(row.get(key) or 0.0, f"{j['parameter']}: {key}", 0) for key in ('stiffness', 'damping', 'friction')}})
    for row in given.get('motors') or []:
        j = joint(row.get('joint'), 'Motor')
        if any(m['joint'] == j['parameter'] for m in out['motors']):
            raise ValueError(f"{j['parameter']} has two motors")
        limit = row.get('limit')
        out['motors'].append({'joint': j['parameter'], 'speed': _number(row.get('speed'), f"{j['parameter']}: the motor's speed"),
                              'limit': math.inf if limit is None else _number(limit, f"{j['parameter']}: the motor's limit", 1e-12)})
    return out


# ---------------------------------------------------------------- one run
class _Run:
    def __init__(self, meshes, found, given, options, step):
        import mujoco
        self.mj, self.step, self.options = mujoco, step, options
        loops = found.get('loops') or []
        exclude = ()
        for _ in range(2):      # parts drawn into each other are not checked against each other, as in a drop
            self.model, self.info = sim.build(meshes, found, 'motors', damping=0.0, contact=options['contact'], exclude=exclude, loops=loops)
            self.data = mujoco.MjData(self.model)
            mujoco.mj_forward(self.model, self.data)
            exclude = sim._overlapping(self.model, self.data) if options['contact'] else ()
            if not exclude:
                break
        self.nested = exclude
        m, d = self.model, self.data
        self.given = checked(found, self.info, given)
        m.opt.timestep = step
        m.opt.integrator = mujoco.mjtIntegrator.mjINT_EULER
        m.opt.tolerance, m.opt.iterations = 1e-14, 200
        if not options['gravity']:
            m.opt.gravity[:] = 0
        if m.neq:      # rings and couplings as stiff as the time step allows: MuJoCo has no perfectly rigid ones
            m.eq_solref[:] = [2 * step, 1.0]
            m.eq_solimp[:, :3] = [0.9999, 0.9999, 0.001]
        if m.njnt:
            m.jnt_solref[:] = [2 * step, 1.0]
            for j in range(m.njnt):      # a hinge whose parameter goes all the way round (-180 to 180 degrees) has no stop
                if m.jnt_type[j] == mujoco.mjtJoint.mjJNT_HINGE and m.jnt_range[j][1] - m.jnt_range[j][0] >= 2 * math.pi - 1e-6:
                    m.jnt_limited[j] = 0
        self.joints = [row for row in self.info['joints'] if not row.get('absorbed')]
        self.jid = {row['parameter']: m.joint(row['parameter']).id for row in self.joints}
        self.dof = {name: int(m.jnt_dofadr[j]) for name, j in self.jid.items()}
        self.bid = {None: 0, **{b['name']: m.body(b['name']).id for b in self.info['bodies'] if not b.get('fixed')}}
        for row in self.given['joints']:
            j, dof = self.jid[row['joint']], self.dof[row['joint']]
            m.jnt_stiffness[j], m.dof_damping[dof], m.dof_frictionloss[dof] = row['stiffness'], row['damping'], row['friction']
            m.qpos_spring[m.jnt_qposadr[j]] = row['rest']
            m.dof_solref[dof], m.dof_solimp[dof][:3] = [2 * step, 1.0], [0.9999, 0.9999, 0.001]
        self.motor_dofs = [self.dof[row['joint']] for row in self.given['motors']]
        if self.given['motors']:
            self._start_at_speed()
        if loops:
            self._start_closed()
        mujoco.mj_forward(m, d)

    def _start_at_speed(self):
        """The speeds of all joints when the motors turn at theirs: the smallest that keep every ring closed."""
        m, d = self.model, self.data
        self.mj.mj_forward(m, d)
        rows, wanted = [], []
        for i in self._ring_rows():
            rows.append(self._jacobian()[i]); wanted.append(0.0)
        for row, dof in zip(self.given['motors'], self.motor_dofs):
            line = np.zeros(m.nv); line[dof] = 1.0
            rows.append(line); wanted.append(row['speed'])
        speeds = np.linalg.lstsq(np.array(rows), np.array(wanted), rcond=1e-9)[0]
        off = np.array(rows) @ speeds - wanted
        if np.abs(off).max() > 1e-6 * max(1.0, np.abs(wanted).max()):
            raise ValueError('These motors cannot all turn at these speeds together: the parts are linked. Take one of them away')
        d.qvel[:] = speeds

    def _ring_rows(self):
        return [i for i in range(self.data.nefc) if self.data.efc_type[i] == self.mj.mjtConstraint.mjCNSTR_EQUALITY]

    def _start_closed(self):
        """The rings start in the balance they keep while they turn. A time step moves the parts straight on, c dt^2 / 2 off a ring that curves (c: how fast the ring's own
        directions change, times the speeds). In balance the ring moves at c dt / 2 against that, and its opening's pull undoes the damping of that speed, so neither shows in the
        force. Started from no opening, the first twenty steps would show the force of this building up."""
        m, d, h = self.model, self.data, 1e-6
        speeds, start = np.array(d.qvel), np.array(d.qpos)

        def rate(way):      # J v at a moment just before or after
            self.mj.mj_integratePos(m, d.qpos, speeds, way * h)
            self.mj.mj_forward(m, d)
            out = (self._jacobian() @ speeds)[self._ring_rows()]
            d.qpos[:] = start
            return out
        slip = (rate(1) - rate(-1)) / (2 * h) * self.step / 2
        still = np.eye(m.nv)[self.motor_dofs]      # a driven joint starts where it is drawn
        for _ in range(4):
            self.mj.mj_forward(m, d)
            rows = self._ring_rows()
            stiff, damp, share = np.array(d.efc_KBIP)[rows, :3].T
            held = np.vstack([self._jacobian()[rows], still])
            solve = lambda wanted: np.linalg.lstsq(held, np.concatenate([wanted, np.zeros(len(still))]), rcond=1e-9)[0]
            d.qvel[:] += solve(slip - self._jacobian()[rows] @ d.qvel)
            self.mj.mj_integratePos(m, d.qpos, solve(-slip * damp / np.maximum(stiff * share, 1e-12) - np.array(d.efc_pos)[rows]), 1.0)

    def _jacobian(self):
        m, d = self.model, self.data
        if self.mj.mj_isSparse(m):
            out = np.zeros((d.nefc, m.nv))
            self.mj.mju_sparse2dense(out, d.efc_J, d.efc_J_rownnz, d.efc_J_rowadr, d.efc_J_colind)
            return out
        return np.array(d.efc_J).reshape(-1, m.nv)[:d.nefc]

    # -------------------------------------------------------- forces of a moment
    def point(self, body, at):
        """(where a point of a body is now, its speed)."""
        if body is None:
            return at, np.zeros(3)
        b, d = self.bid[body], self.data
        where = d.xpos[b] + d.xmat[b].reshape(3, 3) @ at
        speed = np.zeros(6)
        self.mj.mj_objectVelocity(self.model, d, self.mj.mjtObj.mjOBJ_XBODY, b, speed, 0)      # turning, then moving, at the body's own origin, world directions
        return where, speed[3:] + np.cross(speed[:3], where - d.xpos[b])

    def push(self, body, where, force):
        if body is not None:
            b, d = self.bid[body], self.data
            d.xfrc_applied[b, :3] += force
            d.xfrc_applied[b, 3:] += np.cross(where - d.xipos[b], force)

    def load(self, t):
        """Loads and springs of this moment, as forces on the bodies; the force of each spring (pull is positive)."""
        d, pulls = self.data, []
        d.xfrc_applied[:] = 0
        for row in self.given['loads']:
            if row['from'] - 1e-12 <= t < row['to'] - 1e-12:
                turn = d.xmat[self.bid[row['body']]].reshape(3, 3) if row['frame'] == 'part' else np.eye(3)
                if row['kind'] == 'force':
                    self.push(row['body'], self.point(row['body'], row['at'])[0], turn @ row['vector'])
                else:
                    d.xfrc_applied[self.bid[row['body']], 3:] += turn @ row['vector']
        for row in self.given['springs']:
            (a, va), (b, vb) = self.point(row['a'], row['pa']), self.point(row['b'], row['pb'])
            length = float(np.linalg.norm(b - a))
            way = (b - a) / max(length, 1e-12)
            pull = row['stiffness'] * (length - row['length']) + row['damping'] * float((vb - va) @ way)
            self.push(row['a'], a, pull * way)
            self.push(row['b'], b, -pull * way)
            pulls.append(pull)
        return pulls

    def turn(self):
        """The motors' torques for this step: what gives each driven joint the acceleration that keeps its speed, within its limit."""
        motors, dofs, d = self.given['motors'], self.motor_dofs, self.data
        if not motors:
            return []
        wish = np.array([(row['speed'] - d.qvel[dof]) / (5 * self.step) for row, dof in zip(motors, dofs)])
        limits = np.array([row['limit'] for row in motors])
        torque = np.array(d.qfrc_applied[dofs])      # from the last step: close already

        def answer(given):
            d.qfrc_applied[dofs] = given
            self.mj.mj_forward(self.model, d)
            return np.array(d.qacc[dofs])
        now, free = answer(torque), np.ones(len(dofs), bool)
        for _ in range(3 + len(dofs)):      # once is exact, except where friction, a stop, a contact or a motor's limit answers unevenly
            if not free.any() or np.abs(now - wish)[free].max() <= 1e-6 * max(1.0, np.abs(wish).max()):
                break
            size = np.maximum(1.0, np.abs(torque))
            slope = np.array([(answer(torque + np.eye(len(dofs))[k] * size[k]) - now) / size[k] for k in np.flatnonzero(free)]).T
            more = np.zeros(len(dofs))
            more[free] = np.linalg.lstsq(slope[free], (wish - now)[free], rcond=1e-12)[0]
            free &= np.abs(torque + more) < limits      # a motor at its limit gives that, and the others are worked out again
            torque = np.clip(torque + more, -limits, limits)
            now = answer(torque)
        return torque.tolist()

    def carried(self):
        """{joint: (force, torque about the joint's point)} from the part each joint hangs on to the part it carries, world directions; then the rings' closing joints."""
        m, d, out = self.model, self.data, {}
        self.mj.mj_rnePostConstraint(m, d)
        for row in self.joints:
            j = self.jid[row['parameter']]
            b = m.jnt_bodyid[j]
            force = np.array(d.cfrc_int[b][3:])
            out[row['parameter']] = (force, np.array(d.cfrc_int[b][:3]) + np.cross(d.subtree_com[m.body_rootid[b]] - self.pin(row), force))
        for loop in self.info.get('loops') or []:
            rows = [i for i in range(d.nefc) if d.efc_type[i] == self.mj.mjtConstraint.mjCNSTR_EQUALITY and d.efc_id[i] == loop['eq']]
            sign = 1.0 if loop['turned'] else -1.0      # MuJoCo's force is on the first body of the constraint; the second carries the reaction
            out[loop['name']] = (sign * np.array(d.efc_force[rows[:3]]) if len(rows) >= 3 else np.zeros(3), None)
        return out

    def state(self):
        """Every body now, for the stress of one part (part_loads.py): where it is, its acceleration less gravity at its own origin, how it turns, and the force and torque
        about the origin of the world that it gets from the part it hangs on. After carried()."""
        m, d = self.model, self.data
        out, six = np.zeros((m.nbody, 27)), np.zeros(6)
        for b in range(1, m.nbody):
            self.mj.mj_objectAcceleration(m, d, self.mj.mjtObj.mjOBJ_XBODY, b, six, 0)
            force = np.array(d.cfrc_int[b][3:])
            out[b] = np.concatenate([d.xmat[b], d.xpos[b], six[3:], d.cvel[b][:3], six[:3], force, np.array(d.cfrc_int[b][:3]) + np.cross(d.subtree_com[m.body_rootid[b]], force)])
        return out

    def pin(self, row):
        return np.array(self.data.xanchor[self.jid[row['parameter']]])

    def gaps(self):
        """How far each ring is open now (m)."""
        out = []
        for loop in self.info.get('loops') or []:
            a, b = (self.point(None if name is None else name, np.array(loop['pos']))[0] for name in loop['bodies'])
            out.append(float(np.linalg.norm(a - b)))
        return out

    def energy(self):
        m, d = self.model, self.data
        self.mj.mj_energyPos(m, d); self.mj.mj_energyVel(m, d)
        return float(d.energy[0] + d.energy[1])


def _frame(axis):
    """Three directions of a joint: along its axis, and two across it."""
    along = np.asarray(axis, float) / np.linalg.norm(axis)
    other = np.eye(3)[int(np.argmin(np.abs(along)))]
    across = np.cross(along, other); across /= np.linalg.norm(across)
    return np.array([along, across, np.cross(along, across)])


def _go(meshes, found, given, options, step, stop=None, progress=None):
    """One run at one time step: every step's joint forces, and the picture's poses."""
    run = _Run(meshes, found, given, options, step)
    count = int(round(options['duration'] / step))
    if count > MOST_STEPS * 2:
        raise ValueError('This run is too long: take a shorter time')
    names = [b['name'] for b in run.info['bodies'] if not b.get('fixed')]
    joints = [*run.jid, *(loop['name'] for loop in run.info.get('loops') or [])]
    force, torque = np.zeros((count + 1, len(joints), 3)), np.zeros((count + 1, len(joints), 3))
    place, speed = np.zeros((count + 1, len(run.jid))), np.zeros((count + 1, len(run.jid)))
    states, meeting = np.zeros((count + 1, run.model.nbody, 27)), {}
    motor, pull, energy = np.zeros((count + 1, len(run.given['motors']))), np.zeros((count + 1, len(run.given['springs']))), np.zeros(count + 1)
    turns = np.zeros((count + 1, len(joints), 3, 3))      # each joint's own directions, turning with the part it carries
    own = [_frame(row['axis']) for row in run.joints] + [_frame(loop['axis']) for loop in run.info.get('loops') or []]
    carrier = [run.model.jnt_bodyid[run.jid[row['parameter']]] for row in run.joints] + [run.bid[loop['bodies'][1]] for loop in run.info.get('loops') or []]
    qadr = [int(run.model.jnt_qposadr[j]) for j in run.jid.values()]
    dofs, samples, every, open_, touching = list(run.dof.values()), [], max(1, round(1 / (sim.FPS * step))), 0.0, {}
    for n in range(count + 1):
        if n % 200 == 0:
            sim._stopped(stop, 0)
            if progress:
                progress(f'{100 * n // count} %')
        t = n * step
        run.mj.mj_forward(run.model, run.data)
        if run.given['springs'] or run.given['loads']:
            pull[n] = run.load(t)
            run.mj.mj_forward(run.model, run.data)
        for row in run.given['motors']:
            j = run.jid[row['joint']]
            low, high = run.model.jnt_range[j]
            where = run.data.qpos[run.model.jnt_qposadr[j]]
            if math.isinf(row['limit']) and run.model.jnt_limited[j] and not low - 1e-6 <= where <= high + 1e-6:
                raise ValueError(f"The motor drives {row['joint']} into its stop at {t:.3f} s. Take a shorter time or another speed, or give the motor a limit")
        motor[n] = run.turn()
        for i, (f, m) in enumerate(run.carried().values()):
            force[n, i], torque[n, i] = f, (0.0 if m is None else m)
            turns[n, i] = own[i] @ run.data.xmat[carrier[i]].reshape(3, 3).T
        states[n] = run.state()
        place[n], speed[n], energy[n] = run.data.qpos[qadr], run.data.qvel[dofs], run.energy()
        if not np.all(np.isfinite(run.data.qacc)) or np.abs(run.data.qvel).max(initial=0) > 1e7:
            raise ValueError(f'The run breaks up at {t:.3f} s: a spring or a damper is too stiff for the parts it holds. Check its value and unit')
        if run.info.get('loops'):
            open_ = max(open_, max(run.gaps()))
        for c in range(run.data.ncon):
            hit = run.data.contact[c]
            a, b = (int(run.model.geom_bodyid[g]) for g in (hit.geom1, hit.geom2))
            if a != b and hit.dist <= 1e-4:
                meeting.setdefault(n, set()).update((a, b))
                touching.setdefault(tuple(sorted(('base' if x == 0 else run.model.body(x).name) for x in (a, b))), round(t, 4))
        if n % every == 0:
            samples.append([round(t, 4), sim._poses(run.model, run.data, names)])
        if n < count:
            run.mj.mj_Euler(run.model, run.data)
    return {'run': run, 'joints': joints, 'time': np.arange(count + 1) * step, 'force': force, 'torque': torque, 'turns': turns, 'place': place, 'speed': speed, 'motor': motor,
            'pull': pull, 'energy': energy, 'states': states, 'meeting': meeting, 'samples': samples, 'open': open_, 'touching': touching}


def joint_forces(meshes, found, given=None, options=None, stop=None, progress=None):
    """The force and torque in every joint over time, with the motors' torque and power, the springs' pull, and how sure the numbers are."""
    o = dict(DYNAMICS)
    for key, value in (options or {}).items():
        if key not in o:
            raise ValueError(f'A run has no option {key!r}; its options are: {", ".join(o)}.')
        o[key] = _number(value, 'The time', 0.01, 30) if key == 'duration' else bool(value)
    given = given or {}
    if not found['joints']:
        raise ValueError('This model has no joints: no parameter moves its parts rigidly')
    step = o['duration'] / math.ceil(o['duration'] / STEP)
    say = (lambda part: (lambda text: progress(f'{part}: {text}'))) if progress else (lambda part: None)
    rough = _go(meshes, found, given, o, step, stop, say('running'))
    one = _go(meshes, found, given, o, step / 2, stop, say('again with half the time step'))
    run, joints, size = one['run'], one['joints'], np.linalg.norm(one['force'], axis=2)
    peaks, before = size.max(axis=0), np.linalg.norm(rough['force'], axis=2).max(axis=0)
    twist, twist_before = np.linalg.norm(one['torque'], axis=2).max(axis=0), np.linalg.norm(rough['torque'], axis=2).max(axis=0)
    top, reach = float(peaks.max(initial=0)), float(twist.max(initial=0))
    share = lambda a, b, most: float(abs(a - b) / a) if a > 1e-3 * most and a > 1e-9 else 0.0      # a joint that carries next to nothing says nothing
    drive = [share(a, b, 0.0) for a, b in zip(np.abs(one['motor']).max(axis=0), np.abs(rough['motor']).max(axis=0))] if one['motor'].size else []
    changes = [max(share(peaks[i], before[i], top), share(twist[i], twist_before[i], reach)) for i in range(len(joints))]
    for row, moved in zip(run.given['motors'], drive):      # and what its motor gives
        changes[joints.index(row['joint'])] = max(changes[joints.index(row['joint'])], moved)
    keep = np.unique(np.concatenate([np.linspace(0, len(one['time']) - 1, min(TIMES, len(one['time']))).round().astype(int), size.argmax(axis=0),
                                     np.abs(one['motor']).argmax(axis=0).astype(int) if one['motor'].size else np.zeros(0, int)]))
    info, rows = run.info, []
    summary_of = {row['parameter']: row for row in run.joints}
    for i, name in enumerate(joints):
        loop = next((row for row in info.get('loops') or [] if row['name'] == name), None)
        kind = (summary_of[name]['type'] if loop is None else 'revolute')
        in_joint = np.einsum('nij,nj->ni', one['turns'][:, i], one['force'][:, i])
        in_joint_t = np.einsum('nij,nj->ni', one['turns'][:, i], one['torque'][:, i])
        at = int(size[:, i].argmax())
        lists = lambda values: np.round(values[keep], 9).tolist()
        rows.append({'joint': name, 'type': kind, 'closes_ring': loop is not None, 'force': lists(one['force'][:, i]), 'torque': None if loop else lists(one['torque'][:, i]),
                     'force_joint': lists(in_joint), 'torque_joint': None if loop else lists(in_joint_t), 'peak_force': float(size[at, i]), 'peak_time': float(one['time'][at]),
                     'peak_vector': one['force'][at, i].tolist(), 'peak_torque': None if loop else float(twist[i]),
                     'peak_torque_time': None if loop else float(one['time'][int(np.linalg.norm(one['torque'][:, i], axis=1).argmax())]), 'change': changes[i],
                     **({} if loop else {'position': lists(one['place'][:, i]), 'speed': lists(one['speed'][:, i])})})
    motors = []
    for k, row in enumerate(run.given['motors']):
        i = joints.index(row['joint'])
        power = one['motor'][:, k] * one['speed'][:, i]
        at = int(np.abs(one['motor'][:, k]).argmax())
        slow = float(np.abs(one['speed'][:, i] - row['speed']).max())
        motors.append({'joint': row['joint'], 'type': rows[i]['type'], 'speed': row['speed'], 'limit': None if math.isinf(row['limit']) else row['limit'], 'torque': np.round(one['motor'][keep, k], 9).tolist(),
                       'power': np.round(power[keep], 9).tolist(), 'peak': float(abs(one['motor'][at, k])), 'peak_time': float(one['time'][at]),
                       'peak_power': float(np.abs(power).max()), 'mean_power': float(power.mean()), 'kept_speed': slow <= 0.01 * max(abs(row['speed']), 1e-9)})
    springs = [{'name': row['name'], 'pull': np.round(one['pull'][keep, k], 9).tolist(), 'peak': float(np.abs(one['pull'][:, k]).max()), 'length': row['length']}
               for k, row in enumerate(run.given['springs'])]
    change, notes = max(changes, default=0.0), sim._weighed_as_water(info['defaulted'])
    if change > SETTLED:
        worst = rows[int(np.argmax(changes))]['joint']
        notes.insert(0, f'Not settled: with half the time step the largest force or torque in {worst} changes by {change * 100:.0f} % (more than {SETTLED * 100:.0f} %).')
    if info.get('loops'):
        notes.append(f"The parts close {'a ring' if len(info['loops']) == 1 else str(len(info['loops'])) + ' rings'}. MuJoCo holds the last joint of a ring with a very stiff constraint, not a rigid "
                     f"one: it opened by at most {one['open'] * 1e6:.2g} micrometres. That joint ({', '.join(loop['name'] for loop in info['loops'])}) shows its force only, and forces along the axes "
                     'of a flat linkage cannot be told apart between its joints.')
        if one['open'] > OPEN:
            notes.insert(0, f"The ring opens by {one['open'] * 1000:.2g} mm: do not trust these forces.")
    if info['riders']:
        notes.append(f"{len(info['riders'])} coupled motion{'s' if len(info['riders']) != 1 else ''} (gears, belts, parts posed together): the coupling itself has no part in the model, so its force is not shown.")
    if o['contact']:
        notes.append('Contacts are soft and use the convex hull of each part: forces while parts touch are estimates.')
    for i, row in enumerate(run.joints):
        j = run.jid[row['parameter']]
        low, high = run.model.jnt_range[j]
        if run.model.jnt_limited[j] and (one['place'][:, i].min() < low - 1e-6 or one['place'][:, i].max() > high + 1e-6):
            notes.append(f"{row['parameter']} runs against its stop. The stop is a stiff spring, so the force of that blow is an estimate.")
    for row in motors:
        if not row['kept_speed']:
            notes.insert(0, f"The motor on {row['joint']} does not keep its speed within its limit.")
    contacts = [{'pair': list(pair), 'from_s': t} for pair, t in sorted(one['touching'].items(), key=lambda row: row[1])]
    result = {'mode': 'forces', 'options': o, 'time': np.round(one['time'][keep], 7).tolist(), 'rows': rows, 'motors': motors, 'springs': springs, 'joints': info['joints'], 'samples': one['samples'],
              'bodies': [{'name': b['name'], 'parts': b['parts'], 'mass_kg': round(b['mass_kg'], 6)} for b in info['bodies'] if not b.get('fixed')],
              'summary': {'mass_kg': round(info['mass_kg'], 6), 'parts_without_material': info['defaulted'], 'step_s': step / 2, 'step_change': change, 'settled': change <= SETTLED,
                          'rings': len(info.get('loops') or []), 'ring_open_m': one['open'], 'contacts': contacts, 'contact_estimate': bool(o['contact']), 'notes': notes}}
    result['csv'] = as_csv(result)
    return result, one


_read = {}      # the joints of the last models, by discover's own key: reading a linkage rebuilds it a few times


def of_model(root, source_path, found, progress=None):
    """(the model's meshes, its joints with the rings of a linkage), from the saved file."""
    from pathlib import Path

    from mtstudio.motion import discover, loops
    meshes, key = discover.build(Path(root), source_path), discover._cache_file(root, source_path).name
    if key not in _read:
        while len(_read) >= 8:
            _read.pop(next(iter(_read)))
        _read[key] = loops.with_rings(Path(root), source_path, meshes, found, progress)
    return meshes, _read[key]


def panel(root, source_path, mode, params, found, stop=None, progress=None) -> dict:
    """What the Joint forces panel asks for: `movable` the joints it can put springs and motors on, `forces` a run with the settings in `params`."""
    if progress:
        progress('reading how the parts are joined')
    if not found['joints']:
        return {'source_path': source_path, 'mode': mode, 'joints': [], 'rings': 0} if mode == 'movable' else joint_forces({}, found)[0]
    meshes, joined = of_model(root, source_path, found, progress)
    if mode == 'movable':
        return {'source_path': source_path, 'mode': mode, 'rings': len(joined.get('loops') or []), 'held': found.get('held') or [],
                'joints': [{'name': j['parameter'], 'type': 'revolute' if j['type'] == 'hinge' else 'slider'} for j in joined['joints']]}
    known = ('loads', 'springs', 'joints', 'motors')
    given = {key: params.get(key) or [] for key in known}
    if any(not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows) for rows in given.values()):
        raise ValueError('Loads, springs, joints and motors are lists of rows')
    result, one = joint_forces(meshes, joined, given, {key: value for key, value in params.items() if key not in known}, stop, progress)
    from mtstudio.motion import part_loads
    result['run_id'] = part_loads.keep(root, source_path, params, meshes, joined, one)      # for Send to Solid stress
    if found.get('held'):
        result['summary']['notes'].append('Held where they are, so no force is found in them: ' + ', '.join(sorted({str(row.get('step')) for row in found['held']})) + '.')
    return {'source_path': source_path, **result}


def as_csv(result: dict) -> str:
    out = io.StringIO()
    write = csv.writer(out, lineterminator='\n')
    head, columns = ['time (s)'], [result['time']]
    for row in result['rows']:
        for what, key, unit in (('force', 'force', 'N'), ('torque', 'torque', 'N m')):
            for where, suffix, names in (('world', '', 'xyz'), ('joint', '_joint', ('axis', 'across 1', 'across 2'))):
                values = row[key + suffix]
                if values is not None:
                    for k in range(3):
                        head.append(f"{row['joint']} {what} {where} {names[k]} ({unit})")
                        columns.append([v[k] for v in values])
        if 'position' in row:
            unit = 'rad' if row['type'] == 'revolute' else 'm'
            head += [f"{row['joint']} position ({unit})", f"{row['joint']} speed ({unit}/s)"]
            columns += [row['position'], row['speed']]
    for row in result['motors']:
        head += [f"{row['joint']} motor ({'N m' if row['type'] == 'revolute' else 'N'})", f"{row['joint']} motor power (W)"]
        columns += [row['torque'], row['power']]
    for row in result['springs']:
        head.append(f"{row['name']} pull (N)")
        columns.append(row['pull'])
    write.writerow(head)
    for line in zip(*columns):
        write.writerow([f'{v:.9g}' for v in line])
    return out.getvalue()
