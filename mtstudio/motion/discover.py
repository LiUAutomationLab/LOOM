"""Find the joints of a model by moving its parameters.

A model's moving parts are posed by its parameters (a steering angle, a wheel spin, a seat post height). Nothing in the
built geometry says which parameter is a joint, so each Angle and Length parameter is nudged a little and the model is
built again. For every part that moved, the rigid motion that carries its old vertices onto its new ones is fitted
(Kabsch). Then:

- nothing moved: the parameter does not pose anything here;
- some part changed shape, or parts appeared or vanished: it is a design parameter (a wheelbase, a head angle), not a joint;
- every part that moved moved rigidly: it is a joint. The largest group of parts that moved together gives its axis and
  type (a turn is revolute, a pure shift is a slider). Groups that moved differently ride on it with a coupled motion of
  their own: a pedal turns back about its spindle by the crank angle, so it stays level.

The joints nest by the parts they move: a joint whose parts are all moved by another joint is its child (the front wheel's
spin rides on the steering). Parts no joint moves are the base.

Nudging is the fallback. A model that places its parts with joint steps (RevoluteJoint, SliderJoint, RotateJoint, RigidJoint...) has its joints
read from those steps in the one build of the reference pose (`steps.py`); only parameters bound to some other move (`x.angle = inputs.q` on a
MateSolid) are still nudged, and a model with no joint step at all is nudged as before. Each joint says where it came from: `source` is
'joint step' (with the `step` name) or 'nudged'.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import tempfile
from pathlib import Path

import numpy as np

NUDGE = {'Angle': 3.0, 'Length': 0.005}   # degrees, metres: small enough to stay inside a joint's limits, large enough to measure
MOVED = 1e-7                              # m: a vertex that moved less than this has not moved
RIGID = 1e-5                              # m, the worst vertex misfit of a rigid motion
SAME = 1e-4                               # how close two parts' motions must be to count as one group (radians and metres)
CACHE_VERSION = 8
FLEX_SIZE, FLEX_SHARE = 0.2, 0.1            # a part that gives way (a spring): at most this big against the model, and at most this share of the parts that move
SI = {'Angle': 'deg', 'Length': 'm'}        # what every joint value, range and nudge is in, whatever unit the model writes


def build(root, source_path, values=None):
    """The model's meshes {id: mesh} built with these parameter values ({parameter id: value in metres or degrees})."""
    return build_with_trace(root, source_path, values)[0]


def build_with_trace(root, source_path, values=None):
    """The meshes and the program trace (a row for every step, with what it was given and what it made)."""
    from mtstudio.studio.studio_library_workspace import evaluate_library_workspace
    if values:      # back into the unit the model writes: 0.064 sent to a size written `0 mm` moved a slider 0.064 mm, and its clashes were missed (2026-12-13)
        from mtstudio.studio.studio_parameter_controls import in_unit
        own = {p['id']: p for p in parameters(root, source_path)}
        values = {key: in_unit(value, own[key]['unit'], own[key]['written_unit']) if key in own else value for key, value in values.items()}
    result = evaluate_library_workspace(Path(root), {'source_path': source_path, 'parameter_values': values or {}})
    wire = result.get('wireframe') or {}
    meshes = wire.get('meshes') or []
    if not meshes:
        raise ValueError('; '.join(result.get('warnings') or ['The model produced no geometry']))
    return {mesh['id']: mesh for mesh in meshes if mesh.get('vertices')}, wire.get('program_trace') or []


def parameters(root, source_path):
    from mtstudio.studio.studio_library_workspace import library_workspace
    workspace = library_workspace(Path(root), source_path)
    return in_si([p for p in workspace['geometry'].get('parameters', []) if p.get('type') in NUDGE])


def in_si(params):
    """The parameters with their value and limits in metres or degrees; `written_unit` keeps the unit the model writes."""
    from mtstudio.studio.studio_parameter_controls import in_unit
    out = []
    for p in params:
        unit = SI[p['type']]
        written = p.get('written_unit') or p.get('unit') or unit
        if 'written_unit' not in p:
            p = {**p, 'unit': unit, 'written_unit': written,
                 **{key: in_unit(float(p[key]), written, unit) for key in ('default_value', 'minimum', 'maximum') if p.get(key) is not None}}
        out.append(p)
    return out


JOINT_OPERATIONS = ('RotateJoint', 'RotateSolid', 'MateSolid', 'MateSolids', 'RevoluteJoint', 'SliderJoint', 'CylindricalJoint', 'RigidJoint', 'AsBuiltJoint')


def joint_bound(source):
    """Parameters the model binds straight to the angle or offset of a joint operation (`fold.angle = inputs.foldAngle;`). When a model
    has any, only they are tried as joints: a length that places a link (a robot's DH lengths) also moves parts rigidly, but it is not
    a joint. A model with none has every Angle and Length parameter tried."""
    import re
    names = set(re.findall(r'module\s+Geometry\.(?:Operations\.RotateSolid|Assembly\.MateSolids?|Joints\.RotateJoint)\s+(\w+)\s*;', source))
    return {parameter for module, parameter in re.findall(r'\b(\w+)\.(?:angle|offset)\s*=\s*inputs\.(\w+)\s*;', source) if module in names}


def _points(mesh):
    return np.asarray(mesh['vertices'], float).reshape(-1, 3)


def rigid_fit(before, after):
    """The rotation R and shift t with after ~ R before + t, and the worst misfit."""
    a, b = before.mean(axis=0), after.mean(axis=0)
    h = (before - a).T @ (after - b)
    u, _, vt = np.linalg.svd(h)
    d = np.sign(np.linalg.det(vt.T @ u.T)) or 1.0
    r = vt.T @ np.diag([1.0, 1.0, d]) @ u.T
    t = b - r @ a
    misfit = float(np.max(np.linalg.norm(before @ r.T + t - after, axis=1))) if len(before) else 0.0
    return r, t, misfit


def axis_angle(r):
    angle = math.acos(max(-1.0, min(1.0, (np.trace(r) - 1) / 2)))
    if angle < 1e-9:
        return np.array([0.0, 0.0, 1.0]), 0.0
    axis = np.array([r[2, 1] - r[1, 2], r[0, 2] - r[2, 0], r[1, 0] - r[0, 1]])
    return axis / np.linalg.norm(axis), angle


def motion_of(r, t, near):
    """A rigid motion as a joint: ('hinge', axis, point on the axis nearest `near`, angle) or ('slide', direction, near, distance)."""
    axis, angle = axis_angle(r)
    if angle < 1e-5:   # a fitted pure shift keeps a rotation of about 1e-6 rad of rounding; a joint nudge turns 0.05 rad
        distance = float(np.linalg.norm(t))
        return {'type': 'slide', 'axis': (t / distance).tolist() if distance else [0, 0, 1], 'pos': list(map(float, near)), 'amount': distance}
    # points p on the axis satisfy (I - R) p = t - (t . axis) axis; take the one nearest `near`
    along = float(t @ axis)
    p, *_ = np.linalg.lstsq(np.eye(3) - r, t - along * axis, rcond=None)
    p = p + axis * float((np.asarray(near) - p) @ axis)
    return {'type': 'hinge', 'axis': axis.tolist(), 'pos': p.tolist(), 'amount': angle, 'shift': along}


def _same(m1, m2):
    (r1, t1), (r2, t2) = m1, m2
    return np.max(np.abs(r1 - r2)) < SAME and np.max(np.abs(t1 - t2)) < SAME * 10


def compare(base, nudged):
    """How a nudge moved the model: None (nothing moved), a reason it is not a joint, or the groups of parts that moved rigidly together."""
    if set(base) != set(nudged):
        return 'parts appear or vanish'
    groups = []
    for key, mesh in base.items():
        before, after = _points(mesh), _points(nudged[key])
        if before.shape != after.shape:
            return f'{mesh.get("label") or key} changes shape'
        if np.max(np.abs(before - after)) < MOVED:
            continue
        r, t, misfit = rigid_fit(before, after)
        if misfit > RIGID:
            return f'{mesh.get("label") or key} changes shape'
        for group in groups:
            if _same(group['motion'], (r, t)):
                group['parts'].append(key); group['size'] += len(before)
                break
        else:
            groups.append({'motion': (r, t), 'parts': [key], 'size': len(before)})
    return groups or None


def flexing(base, nudged):
    """The one rigid group a nudge moved and the small parts that change shape with it: ({parts, motion}, [ids]), or None when the nudge is a design change.

    A chair leans back about its hinge while the tilt spring gives way: `compare` calls that a design parameter, as one part changes shape. Here it is a
    movement when everything else that moves goes as one rigid body and the parts that change are few and small. A longer wheelbase is still none: the frame
    that changes is most of the bicycle. Only for trying the product by hand (`playable`); the MuJoCo runs keep to `compare`."""
    if set(base) != set(nudged):
        return None
    soft, stiff = [], {}
    for key, mesh in base.items():
        before, after = _points(mesh), _points(nudged[key])
        if before.shape == after.shape:
            if np.max(np.abs(before - after)) < MOVED:
                continue
            if rigid_fit(before, after)[2] <= RIGID:
                stiff[key] = mesh
                continue
        soft.append(key)
    if not soft or len(stiff) < 2 or len(soft) > max(1, FLEX_SHARE * len(stiff)):
        return None
    size = lambda points: float(np.linalg.norm(np.ptp(points, axis=0)))      # noqa: E731
    whole = size(np.vstack([_points(mesh) for mesh in base.values()]))
    if any(size(_points(base[key])) > FLEX_SIZE * whole for key in soft):
        return None
    groups = compare(stiff, {key: nudged[key] for key in stiff})
    return (groups[0], soft) if isinstance(groups, list) and len(groups) == 1 else None


def playable(found):
    """The joints a person can move by hand: those of `discover` and the ones a small part gives way for (`flexing`), parents first."""
    keep = ('parent', 'shares', 'crossing', 'own')
    joints = [{k: v for k, v in j.items() if k not in keep} for j in found['joints'] + found.get('flexing', [])]
    order = {name: n for n, name in enumerate(found.get('parameters') or [])}
    return nest(sorted(joints, key=lambda j: order.get(j['parameter'], len(order))), None)


def _snap_ratio(value):
    """The Studio sends vertices to about a micron, so a measured 1:1 joint reads 0.9999 or 1.0001: within 1 % it is taken as exactly 1."""
    return 1.0 if abs(value - 1.0) < 0.01 else value


def _snap_axis(axis):
    """Axis components below 1e-4 are rounding, not tilt: a vertical axis stays exactly vertical."""
    a = np.where(np.abs(axis) < 1e-4, 0.0, np.asarray(axis, float))
    return (a / np.linalg.norm(a)).tolist()


def _nudged_value(p):
    step, value = NUDGE[p['type']], float(p.get('default_value') or 0.0)
    low, high = p.get('minimum'), p.get('maximum')
    if high is not None and value + step > float(high):
        step = -step
    if low is not None and value + step < float(low):
        return None, 0.0
    return value + step, step


def _nudge_job(args):
    root, source_path, pid, value = args
    try:
        return pid, build(root, source_path, {pid: value}), None
    except Exception as error:   # a pose outside the model's limits, a build that fails: the parameter is not usable as a joint
        return pid, None, str(error)


def _run_workers(args, workers, progress):
    """Build the nudged models in separate Python processes (`python -m mtstudio.motion.discover`), `workers` at a time. Separate
    processes rather than a process pool: a pool re-imports the caller's main module on Windows, which a server cannot allow."""
    import subprocess
    import sys
    package_root = str(Path(__file__).resolve().parents[2])
    pending, running, results, done = list(args), [], {}, 0
    while pending or running:
        while pending and len(running) < workers:
            job = pending.pop(0)
            out = tempfile.NamedTemporaryFile('w+', suffix='.json', delete=False, encoding='utf-8')
            proc = subprocess.Popen([sys.executable, '-m', 'mtstudio.motion.discover'], cwd=package_root, stdin=subprocess.PIPE,
                                    stdout=out, stderr=subprocess.DEVNULL, text=True)
            proc.stdin.write(json.dumps(list(job))); proc.stdin.close()
            running.append((job, proc, out))
        job, proc, out = running.pop(0)
        proc.wait()
        out.seek(0)
        try:
            pid, meshes, error = json.loads(out.read())
        except ValueError:
            pid, meshes, error = job[2], None, 'the build stopped without an answer'
        out.close()
        try:
            os.unlink(out.name)
        except OSError:
            pass
        results[pid] = (meshes, error)
        done += 1
        if progress:
            progress(done, len(args))
    return results


def _centroid(meshes, parts):
    return np.vstack([_points(meshes[k]) for k in parts]).mean(axis=0)


def discover(root, source_path, workers=None, progress=None):
    """{ parameters, joints, base, skipped } for the saved model. Joints are in the model's reference pose (all parameters at their defaults)."""
    from mtstudio.motion import steps as joint_steps
    root = Path(root)
    params = parameters(root, source_path)
    base, trace = build_with_trace(root, source_path)
    source = (root / source_path).read_text(encoding='utf-8-sig')
    read = joint_steps.read(base, trace, source, params)
    bound = joint_bound(source)
    jobs, skipped = [], []
    for p in params:
        name = p.get('source_symbol') or p.get('label') or p['id']
        if name in read['bound']:
            continue   # read from its joint step: no nudge needed
        if read['steps'] and name not in bound:
            skipped.append({'parameter': name, 'why': 'a design parameter: it drives no joint step'})
            continue
        if bound and name not in bound:
            skipped.append({'parameter': name, 'why': 'a design parameter: not the angle or offset of a joint'})
            continue
        value, step = _nudged_value(p)
        if value is not None and step:
            jobs.append((p, value, step))
    results = {}
    if jobs:
        args = [(str(root), source_path, p['id'], value) for p, value, _ in jobs]
        workers = workers or max(1, min(len(args), (os.cpu_count() or 2) // 2, 6))
        if workers == 1:
            for done, item in enumerate(map(_nudge_job, args), 1):
                results[item[0]] = item[1:]
                if progress: progress(done, len(args))
        else:
            results = _run_workers(args, workers, progress)
    joints, soft_joints = [], []
    for p, value, step in jobs:
        meshes, error = results[p['id']]
        name = p.get('source_symbol') or p.get('label') or p['id']
        if error:
            skipped.append({'parameter': name, 'why': error[:200]}); continue
        found = compare(base, meshes)
        if found is None:
            continue
        soft, into = [], joints
        if isinstance(found, str):
            skipped.append({'parameter': name, 'why': f'a design parameter: {found}'})
            gives = flexing(base, meshes)
            if gives is None:
                continue
            found, soft, into = [gives[0]], gives[1], soft_joints
        scale = math.radians(step) if p['type'] == 'Angle' else step
        main = max(found, key=lambda g: g['size'])
        r, t = main['motion']
        motion = motion_of(r, t, _centroid(base, main['parts']))
        if motion['type'] == 'hinge' and abs(motion.get('shift', 0.0)) > 1e-6:
            if not soft:
                skipped.append({'parameter': name, 'why': 'turns and slides at once (a screw motion is not supported yet)'})
            continue
        axis =(np.asarray(motion['axis']) * (1 if scale > 0 else -1)).tolist()   # so that a larger parameter turns or slides forwards
        ratio = _snap_ratio(motion['amount'] / abs(scale))
        axis = _snap_axis(axis)
        rider_moves = []
        for group in found:
            if group is main:
                continue
            # the group's own motion relative to the joint's: child = main o local, so local = main^-1 o child
            rg, tg = group['motion']
            local_r, local_t = r.T @ rg, r.T @ (tg - t)
            local = motion_of(local_r, local_t, _centroid(base, group['parts']))
            local_axis = _snap_axis(np.asarray(local['axis']) * (1 if scale > 0 else -1))
            rider_moves.append({'parts': group['parts'], 'type': local['type'], 'axis': local_axis, 'pos': local['pos'],
                                'ratio': _snap_ratio(local['amount'] / abs(scale))})
        unit = 'deg' if p['type'] == 'Angle' else 'm'
        to_si = math.radians if unit == 'deg' else float
        default = float(p.get('default_value') or 0.0)
        low = to_si(float(p['minimum']) - default) if p.get('minimum') is not None else None
        high = to_si(float(p['maximum']) - default) if p.get('maximum') is not None else None
        into.append({'parameter': name, 'id': p['id'], 'unit': unit, 'default': default,
                       'type': motion['type'], 'axis': axis, 'pos': motion['pos'], 'ratio': ratio,
                       'range': [low, high], 'parts': [k for g in found for k in g['parts']], 'riders': rider_moves, 'source': 'nudged', 'step': None, **({'flexes': soft} if soft else {})})
    joints = joint_steps.attach_fixed(read['joints'] + joints, read['fixed'])
    torn = joint_steps.attach_welds(joints, base)
    return {'source_path': source_path, 'parameters': [p.get('source_symbol') or p['id'] for p in params],
            'joints': nest(joints, base), 'base': sorted(set(base) - {k for j in joints for k in j['parts']}),
            'fixed': read['fixed'], 'held': read['held'] + joint_steps.torn_notes(torn, base), 'nudged_builds': len(jobs), 'flexing': soft_joints,
            'meshes': {k: {'label': m.get('label') or k} for k, m in base.items()}, 'skipped': skipped}


def from_build(meshes, trace, source, params):
    """The joints read from the joint steps of one build, with no nudging: { joints, base, fixed, held, steps }. For an evaluator measuring a draft
    (its text, built once) as well as for `discover`. `steps` is 0 for a model with no joint step; nudging is then the only way to find its joints."""
    from mtstudio.motion import steps as joint_steps
    read = joint_steps.read(meshes, trace, source, in_si(params))
    joints = joint_steps.attach_fixed(read['joints'], read['fixed'])
    torn = joint_steps.attach_welds(joints, meshes)
    return {'joints': nest(joints, meshes), 'base': sorted(set(meshes) - {k for j in joints for k in j['parts']}), 'fixed': read['fixed'],
            'held': read['held'] + joint_steps.torn_notes(torn, meshes), 'steps': read['steps'], 'bound': sorted(read['bound']), 'meshes': {k: {'label': m.get('label') or k} for k, m in meshes.items()}}


def nest(joints, base):
    """Order the joints parent first and give each its parent (the smallest joint moving all of its parts) and its own parts.

    Joints that move exactly the same parts (a shoulder's flexion, abduction and rotation) are one body with several joints, applied in
    the order the parameters are declared: declare them base first, as the model chains them. The first is the group's lead and holds
    the parts; each other names it in `shares` and has the one before it as its parent, so the group stays in order."""
    sets = {j['parameter']: set(j['parts']) for j in joints}
    groups = {}
    for j in joints:   # `joints` is in declaration order
        groups.setdefault(frozenset(j['parts']), []).append(j)
    last = {key: group[-1]['parameter'] for key, group in groups.items()}
    for key, group in groups.items():
        lead = group[0]
        parents = [other for other in groups if key < other]
        lead['parent'] = last[min(parents, key=len)] if parents else None
        lead['shares'] = None
        for before, j in zip(group, group[1:]):
            j['parent'], j['shares'] = before['parameter'], lead['parameter']
    for j in joints:
        mine = sets[j['parameter']]
        j['crossing'] = [k['parameter'] for k in joints if k is not j and mine & sets[k['parameter']] and not mine <= sets[k['parameter']] and not sets[k['parameter']] <= mine]
    for key, group in groups.items():
        names = {j['parameter'] for j in group}
        children = [k for k in joints if k.get('shares') is None and k['parent'] in names]
        own = set(key) - set().union(*(sets[k['parameter']] for k in children))
        own -= {p for j in group for rider in j['riders'] for p in rider['parts']}
        for n, j in enumerate(group):
            j['own'] = sorted(own) if n == 0 else []
    ordered, placed = [], set()
    while len(ordered) < len(joints):
        step = [j for j in joints if j['parameter'] not in placed and (j['parent'] is None or j['parent'] in placed)]
        if not step:
            break
        for j in sorted(step, key=lambda j: -len(j['parts'])):   # stable: a shared group keeps its declared order
            ordered.append(j); placed.add(j['parameter'])
    return ordered


# ---------------------------------------------------------------- cache: a discovery depends on the saved file and the other files of its project
def _cache_file(root, source_path):
    text = (Path(root) / source_path).read_bytes()
    parts = Path(source_path).parts
    if len(parts) > 2:      # an assembly is posed by its sub-assemblies' files too (2026-12-23: a change in one kept the old joints)
        for path in sorted((Path(root) / parts[0] / parts[1]).rglob('*.mt')):
            state = path.stat()
            text += f'{path.name}:{state.st_size}:{state.st_mtime_ns};'.encode()
    key = hashlib.sha256(text + source_path.encode() + str(CACHE_VERSION).encode()).hexdigest()[:24]
    folder = Path(tempfile.gettempdir()) / 'mtstudio-motion'
    folder.mkdir(exist_ok=True)
    return folder / f'{key}.json'


def discover_cached(root, source_path, refresh=False, **kwargs):
    path = _cache_file(root, source_path)
    if path.exists() and not refresh:
        try:
            return {**json.loads(path.read_text(encoding='utf-8')), 'cached': True}
        except (OSError, ValueError):
            pass
    found = discover(root, source_path, **kwargs)
    try:
        path.write_text(json.dumps(found), encoding='utf-8')
    except OSError:
        pass
    return {**found, 'cached': False}


if __name__ == '__main__':   # one nudged build for _run_workers: [root, source_path, parameter id, value] on stdin, [id, meshes, error] on stdout
    import sys
    job = json.loads(sys.stdin.read())
    pid, meshes, error = _nudge_job(job)
    slim = {k: {'id': k, 'label': m.get('label'), 'vertices': m['vertices']} for k, m in meshes.items()} if meshes else None
    sys.stdout.write(json.dumps([pid, slim, error]))
