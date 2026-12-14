"""The request behind POST /api/motion/simulate: { source_path, mode: 'drop' | 'sweep' | 'motors' | 'joints', joint?, motors?, options?, refresh? }.
motors: [{joint, speed (rad/s or m/s), limit (N m or N)}], the parts colliding with each other (audit AS-027 round 3).

`joints` only finds the joints (the slow part, cached per saved file); `drop` and `sweep` find them too, then run MuJoCo.
"""
from __future__ import annotations

from pathlib import Path

MODES = ('joints', 'drop', 'sweep', 'motors')


def available():
    try:
        import mujoco  # noqa: F401
        return True
    except ImportError:
        return False


def simulate(root, payload):
    source_path = payload.get('source_path') or payload.get('path')
    if not source_path:
        raise ValueError('Open a model first')
    mode = payload.get('mode') or 'drop'
    if mode not in MODES:
        raise ValueError(f"mode must be one of: {', '.join(MODES)}")
    from mtstudio.motion import discover
    found = discover.discover_cached(root, source_path, refresh=bool(payload.get('refresh')))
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
    meshes = discover.build(Path(root), source_path)
    options = payload.get('options') if isinstance(payload.get('options'), dict) else None
    if mode == 'drop':
        result = sim.drop(meshes, found, options)
    elif mode == 'motors':
        drives = payload.get('motors') if isinstance(payload.get('motors'), list) else []
        if not drives and found['joints']:      # no motor said: one on the first joint at a slow turn (or slide)
            first = found['joints'][0]
            drives = [{'joint': first['parameter'], 'speed': 0.5 if first['type'] == 'hinge' else 0.02}]
        result = sim.motors(meshes, found, drives, options)
    else:
        joint = payload.get('joint') or (found['joints'][0]['parameter'] if found['joints'] else None)
        if not joint:
            raise ValueError('This model has no joints to drive: no parameter moves its parts rigidly')
        result = sim.sweep(meshes, found, joint, options)
    return {**answer, **result}
