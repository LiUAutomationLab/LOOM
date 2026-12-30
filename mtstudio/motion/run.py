"""The request behind POST /api/motion/simulate: { source_path, mode: 'drop' | 'sweep' | 'motors' | 'joints', joint?, motors?, options?, refresh? }.
motors: [{joint, speed (rad/s or m/s), limit (N m or N)}], the parts colliding with each other (audit AS-027 round 3).

`joints` only finds the joints (the slow part, cached per saved file); `try` gives them with their parts, for the 3D view to move by hand
(Simulation > Kinematics > By hand, ui/src/tryit): no MuJoCo; `drop` and `sweep` find them too, then run MuJoCo.
"""
from __future__ import annotations

from pathlib import Path

MODES = ('joints', 'try', 'drop', 'sweep', 'motors')
DYNAMICS = ('movable', 'forces')      # Simulation > Dynamics > Joint forces (dynamics.py); its settings are in `params`
KINEMATICS = ('driven', 'graphs', 'swept')      # Simulation > Kinematics: no mass, no forces, no MuJoCo (kinematics.py); their settings are in `params`


def available():
    try:
        import mujoco  # noqa: F401
        return True
    except ImportError:
        return False


def simulate(root, payload, stop=None, progress=None):
    source_path = payload.get('source_path') or payload.get('path')
    if not source_path:
        raise ValueError('Open a model first')
    mode = payload.get('mode') or 'drop'
    if mode in ('impact', 'impact-check'):      # Simulation > Dynamics > Impact: the landing of the last Drop run, by OpenCourant
        from mtstudio.studio import impact
        return (impact.run if mode == 'impact' else impact.check)(root, payload, stop, progress or (lambda text: None))
    if mode in ('flow', 'flow-check'):      # Simulation > Flow: OpenFOAM through or round one part; it only shares the job with its Stop and progress
        from mtstudio.studio import flow
        return (flow.run if mode == 'flow' else flow.check)(root, payload, stop, progress or (lambda text: None))
    if mode in KINEMATICS:
        from mtstudio.motion import kinematics

        def step(text):
            if stop is not None and stop.is_set():
                raise InterruptedError
            if progress:
                progress(text)
        return kinematics.panel(root, source_path, mode, payload.get('params') or {}, step)
    if mode not in MODES + DYNAMICS:
        raise ValueError(f"mode must be one of: {', '.join(MODES + DYNAMICS + KINEMATICS)}")
    from mtstudio.motion import discover
    if progress:
        progress('finding the joints')
    found = discover.discover_cached(root, source_path, refresh=bool(payload.get('refresh')),
                                     **({'progress': lambda done, total: progress(f'finding the joints: {done} of {total} parameters')} if progress else {}))
    if mode in DYNAMICS:
        if not available():
            raise ValueError('Motion needs MuJoCo: run  pip install mujoco  in the Studio environment, then restart the Studio')
        from mtstudio.motion import dynamics
        return dynamics.panel(root, source_path, mode, payload.get('params') or {}, found, stop, progress)
    if mode == 'try':
        labels = {key: row['label'] for key, row in found['meshes'].items()}
        playable = discover.playable(found)
        names = {j['parameter'] for j in playable}
        return {'source_path': source_path, 'cached': found.get('cached', False), 'skipped': [row for row in found['skipped'] if row['parameter'] not in names],
                'joints': [{key: j.get(key) for key in ('parameter', 'type', 'unit', 'default', 'axis', 'pos', 'ratio', 'range', 'parts', 'riders', 'parent')}
                           | {'flexes': [labels.get(key, key) for key in j.get('flexes', [])]} for j in playable]}
    joints = [{'parameter': j['parameter'], 'type': 'revolute' if j['type'] == 'hinge' else 'slider', 'unit': j['unit'], 'axis': j['axis'], 'pos': j['pos'],
               'parent': j['parent'], 'shares': j.get('shares'), 'parts': len(j['parts']), 'riders': len(j['riders']), 'crossing': j['crossing'],
               'source': j.get('source', 'nudged'), 'step': j.get('step')} for j in found['joints']]
    fixed = [{'step': f['step'], 'parts': len(f['parts']), 'parent': f.get('parent'), 'source': f.get('source', 'joint step')} for f in found.get('fixed', [])]
    answer = {'source_path': source_path, 'joints': joints, 'fixed': fixed, 'held': found.get('held', []), 'base_parts': len(found['base']),
              'skipped': found['skipped'], 'cached': found.get('cached', False)}
    if mode == 'joints':
        return answer
    if not available():
        raise ValueError('Motion needs MuJoCo: run  pip install mujoco  in the Studio environment, then restart the Studio')
    from mtstudio.motion import sim
    if progress:
        progress('building the parts')
    meshes = discover.build(Path(root), source_path)
    options = payload.get('options')   # checked by the run itself (audit SIM-014)
    if progress:
        progress(f'running {mode}')
    if mode == 'drop':
        from mtstudio.motion import landing
        result = sim.drop(meshes, found, options, stop)
        landing.keep(root, source_path, meshes, found, result)
    elif mode == 'motors':
        drives = payload.get('motors') if isinstance(payload.get('motors'), list) else []
        if not drives:      # no motor said: one on the first joint a motor can drive, at a slow turn (or slide)
            first = next(iter(sim.drivable(found)), None)
            if first is None:
                raise ValueError('This model has no joint a motor can drive: a part must move against another part that is held')
            drives = [{'joint': first['parameter'], 'speed': 0.5 if first['type'] == 'hinge' else 0.02}]
        result = sim.motors(meshes, found, drives, options, stop)
    else:
        joint = payload.get('joint') or (found['joints'][0]['parameter'] if found['joints'] else None)
        if not joint:
            raise ValueError('This model has no joints to drive: no parameter moves its parts rigidly')
        result = sim.sweep(meshes, found, joint, options, stop)
    return {**answer, **result}


# ------------------------------------------------------------------ the job behind /api/motion/simulate/* (audit SIM-015)
# Drop, Sweep and Motor runs in the background, as Clashes does: a progress line, and Stop. One run at a time; a new start stops the old one.
import threading as _threading
import time as _time

_lock = _threading.Lock()
_job = {'state': 'idle'}
_stop = _threading.Event()
_ticket = 0


def start(root, payload):
    global _job, _ticket, _stop
    if not (payload.get('source_path') or payload.get('path')):
        raise ValueError('Open a model first')
    with _lock:
        _stop.set()                       # a run still going for an older request is not wanted any more
        _stop = stop = _threading.Event()
        _ticket += 1
        ticket = _ticket
        _job = {'state': 'running', 'ticket': ticket, 'source_path': payload.get('source_path') or payload.get('path'), 'mode': payload.get('mode') or 'drop',
                'stage': 'starting', 'started': _time.time()}

    def report(stage):
        with _lock:
            if _job.get('ticket') == ticket:
                _job['stage'] = stage

    def work():
        global _job
        try:
            result = simulate(root, payload, stop, report)
            from mtstudio.studio import studio_studies   # Save as study reads the last run, as after /api/motion/simulate
            if payload.get('mode') not in ('try', 'driven', 'movable', 'impact', 'impact-check', 'flow', 'flow-check'):
                studio_studies.remember('motion', result.get('source_path') or '', payload, result, root)
            outcome = {'state': 'done', 'result': result}
        except InterruptedError:
            outcome = {'state': 'stopped'}
        except Exception as problem:
            outcome = {'state': 'error', 'message': str(problem)[:500]}
        with _lock:
            if _job.get('ticket') == ticket:
                _job = {**outcome, 'ticket': ticket, 'source_path': payload.get('source_path') or payload.get('path'), 'mode': payload.get('mode') or 'drop'}
    _threading.Thread(target=work, name='motion-run', daemon=True).start()
    return status()


def status():
    with _lock:
        out = dict(_job)
    if out.get('state') == 'running':
        out['seconds'] = round(_time.time() - out.get('started', _time.time()), 1)
    return out


def cancel():
    _stop.set()
    return status()
