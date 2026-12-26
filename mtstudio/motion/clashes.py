"""Simulation > Kinematics > Clashes: do the moving parts run into anything as their joints move?

For each joint Motion finds (`discover`), the saved model is rebuilt at poses across the joint's range: its parameter set, everything else
at its default. Rebuilding, not moving the picture, is the point: cables re-route as the bars turn, and a pose the model cannot be built in
(a cable that doubles back) is reported as such. At each pose the bodies that move with the joint, and every cable, are checked against all
the others (mtstudio.kernel.interference); expected overlaps (threads, chain on teeth, bodies of one part) are left out, and so is any
clash the model already has at rest, which is listed once. A turn of a full circle or more is sampled in sevenths, so the poses never fall
on a wheel's spoke spacing or a sprocket's pitch.

One check runs at a time, in a thread of the Studio (it uses the Studio's warm build caches). `start` returns at once; `status` is polled.
RoadBike, built from the RoadBike interference review (findings F46): 5 joints, 30 poses, about 5 minutes.
"""
from __future__ import annotations

import math
import threading
import time
from pathlib import Path

POSES = 6               # poses across a joint's range, its ends included
TURN_POSES = 7          # a joint that turns a full circle: sevenths of the turn
REFINE = 2              # rounds of halving between two poses that disagree (a clash starts or ends between them): audit AS-021

_lock = threading.Lock()
_job = {'state': 'idle'}
_cancel = threading.Event()


def poses(joint, count=POSES):
    """The parameter values (model units) to check a joint at, its default left out. A hinge's range is relative, in radians."""
    low, high = joint.get('range') or (None, None)
    default = float(joint.get('default') or 0.0)
    if low is None or high is None:
        return []
    hinge = joint.get('unit') == 'deg'
    scale = math.degrees if hinge else float
    if hinge and high - low >= 2 * math.pi - 1e-6:
        values = [default + 360.0 * k / TURN_POSES for k in range(1, TURN_POSES)]
    else:
        values = [default + scale(low + (high - low) * k / (count - 1)) for k in range(count)]
    return [round(v, 6) for v in values if abs(v - default) > 1e-9]


def _shapes_for(meshes, ids, cache):
    from mtstudio.kernel.geometry_analysis import without_helices
    from mtstudio.kernel.geometry_kernel import shape_of
    for i in ids:
        if i not in cache:
            cache[i] = without_helices([(meshes[i], shape_of(meshes[i]))])[0][1]
    return cache


def check_pose(meshes, movers, minimum=None):
    """The clashes at one built pose between a body in `movers` (ids) and any other body: [{a, b, names, volume, at}], expected ones left out."""
    from mtstudio.kernel import interference as fit
    info = {i: fit.body_info(m) for i, m in meshes.items() if not m.get('reference_only')}      # a neighbour shown for reference is not a part that clashes (AS-016)
    movers = {i for i in movers if i in info} | {i for i, b in info.items() if b['cable']}
    pairs = fit.overlapping_pairs(info, lambda a, b: a in movers or b in movers)
    shapes, found = {}, []
    for a, b in pairs:
        _shapes_for(meshes, (a, b), shapes)
        hit = fit.clash(info, shapes, a, b, fit.MIN_MM3 if minimum is None else minimum)
        if hit and not hit['expected']:
            found.append({'a': a, 'b': b, 'names': [info[a]['name'], info[b]['name']], 'parts': [info[a]['part'], info[b]['part']],
                          'volume': round(hit['volume'], 1), 'at': hit['at']})
    return sorted(found, key=lambda c: -c['volume'])


def run(root, source_path, only=None, progress=None, cancelled=None):
    """{ source_path, joints: [{parameter, unit, default, poses: [{value, clashes | error}]}], at_rest: [clashes], builds, seconds }."""
    from mtstudio.motion import discover
    started = time.time()
    found = discover.discover_cached(Path(root), source_path)
    joints = [j for j in found['joints'] if not only or j['parameter'] in only]
    if not joints:
        raise ValueError('This model has no joints to move: Motion finds none' if not only else f'No joint named {", ".join(only)}')
    plan = [(j, v) for j in joints for v in poses(j)]
    total = len(plan) + 1
    if progress:
        progress(0, total, 'the model at rest')
    rest = discover.build(Path(root), source_path)
    moving = {i for j in joints for i in _moving(j)}
    at_rest = check_pose(rest, moving)
    known = {_key(c) for c in at_rest}
    report = {j['parameter']: {'parameter': j['parameter'], 'unit': j['unit'], 'default': j['default'], 'type': j['type'], 'step': j.get('step'), 'poses': []} for j in joints}
    def check(joint, value):
        try:
            meshes = discover.build(Path(root), source_path, {joint['id']: value})
        except Exception as problem:   # the model cannot be built in this pose: that is a finding too
            return {'value': value, 'error': str(problem)[:300]}
        return {'value': value, 'clashes': [c for c in check_pose(meshes, _moving(joint)) if _key(c) not in known]}
    builds = 1
    for done, (joint, value) in enumerate(plan, 1):
        if cancelled is not None and cancelled.is_set():
            raise InterruptedError('Cancelled')
        if progress:
            progress(done, total, f"{joint['parameter']} at {_shown(value, joint['unit'])}")
        report[joint['parameter']]['poses'].append(check(joint, value))
        builds += 1
    # where a clash starts or ends between two poses, the poses between are checked too (halved REFINE times), so a short clash between two
    # coarse poses is found and its start is told closer (audit AS-021: six poses across a range missed clashes and placed them coarsely)
    for joint in joints:
        rows = report[joint['parameter']]['poses']
        for _ in range(REFINE):
            middles = between_changes(rows, float(joint.get('default') or 0.0))
            for value in middles:
                if cancelled is not None and cancelled.is_set():
                    raise InterruptedError('Cancelled')
                if progress:
                    progress(total, total, f"{joint['parameter']} at {_shown(value, joint['unit'])} (closer look)")
                rows.append({**check(joint, value), 'refined': True})
                builds += 1
            if not middles:
                break
        rows.sort(key=lambda row: row['value'])
    rows = list(report.values())
    return {'source_path': source_path, 'joints': rows, 'at_rest': at_rest, 'builds': builds, 'seconds': round(time.time() - started, 1),
            'clashes': sum(len(p.get('clashes', [])) for r in rows for p in r['poses']), 'failed': sum(1 for r in rows for p in r['poses'] if 'error' in p)}


def _state(row):
    return 'error' if 'error' in row else tuple(sorted(_key(c) for c in row.get('clashes') or []))


def between_changes(rows, default):
    """The values half way between neighbouring poses (the joint's default, clash-free by definition, among them) whose clashes differ."""
    ordered = sorted([*rows, {'value': default, 'clashes': []}], key=lambda row: row['value'])
    found = []
    for a, b in zip(ordered, ordered[1:]):
        middle = round((a['value'] + b['value']) / 2, 6)
        if _state(a) != _state(b) and abs(b['value'] - a['value']) > 1e-6 and all(abs(middle - row['value']) > 1e-9 for row in ordered):
            found.append(middle)
    return found


def _moving(joint):
    return set(joint.get('parts') or []) | {i for r in joint.get('riders') or [] for i in r.get('parts', [])}


def _key(c):
    return tuple(sorted((c['a'], c['b'])))


def _shown(value, unit):
    return f'{value:g}°' if unit == 'deg' else f'{value * 1000:g} mm'


# ------------------------------------------------------------------ the job behind /api/motion/clashes/*

def start(root, payload):
    """Start a check of the saved model `source_path` (optionally `joints`: names); only one runs at a time."""
    global _job
    source_path = payload.get('source_path') or payload.get('path')
    if not source_path:
        raise ValueError('Open a model first')
    only = [str(j) for j in payload.get('joints') or [] if j]
    with _lock:
        if _job.get('state') == 'running':
            raise ValueError(f"A clash check is already running ({_job.get('source_path')}). Wait for it or cancel it.")
        _cancel.clear()
        _job = {'state': 'running', 'source_path': source_path, 'done': 0, 'total': 1, 'stage': 'finding the joints', 'started': time.time()}

    def report(done, total, stage):
        with _lock:
            _job.update(done=done, total=total, stage=stage)

    def work():
        global _job
        try:
            result = run(root, source_path, only or None, report, _cancel)
            outcome = {'state': 'done', 'source_path': source_path, 'result': result}
        except InterruptedError:
            outcome = {'state': 'idle', 'source_path': source_path, 'cancelled': True}
        except Exception as problem:
            outcome = {'state': 'error', 'source_path': source_path, 'message': str(problem)[:500]}
        with _lock:
            _job = outcome
    threading.Thread(target=work, name='motion-clashes', daemon=True).start()
    return status()


def status():
    with _lock:
        return dict(_job)


def cancel():
    _cancel.set()
    return status()
