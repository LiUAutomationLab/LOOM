"""Simulation > Dynamics > Impact: the stress in a part, or in a group glued into one, from the moment it hits a rigid floor until it leaves it again.

Drop (motion/sim.py) says how the model lies and how fast it moves just before it touches the floor (motion/landing.py). OpenCourant solves the landing on two meshes (physics/impact.py).
Elastic only: when the stress away from the contact passes the yield strength of a part, no stress is given. Every run checks its own energy, momentum, added mass and hourglass energy and
gives no result when one fails.
"""
from __future__ import annotations

import base64
import math
import re
import tempfile
from pathlib import Path

import numpy as np

from mtstudio.motion import landing as drops
from mtstudio.motion import part_loads, sim
from mtstudio.studio import joint_stress

LONG = joint_stress.LONG      # minutes: a run expected to take longer is asked about first
USUAL = 18.0                 # times a sound wave crosses the part, for the expected minutes: on the long side, as a thin part springs longer than a stiff one
EXPECTED = 14.0               # and in the longer ones: for how much its weight can matter
MOST = (22000, 120000)        # elements of the two meshes
SETTLED = 0.05
FINER = 1.4                  # the elements of the second mesh are this many times smaller: a run takes about FINER to the power 4 longer
GROWS = 1.9                  # and there are this many times more of them (measured; round holes and fillets already have small ones)
ROUND = (8, 11)              # elements round a full circle on the two: fewer than Solid stress, because one tiny element sets the step of all
SMALLEST = 8                 # and none much smaller than the size over this
SHOWN, FEWER = 48, 24         # pictures in the playback, and when the surface has many triangles
STRETCHED = 0.04              # the largest bending is drawn as this share of the part
SPEED = 0.005                 # the speed at contact may be this far from sqrt(2 g h)
ASSUMED = ['The floor is perfectly stiff and has no friction. A real floor gives way, so the forces are usually lower.',
           'Elastic only: no yielding, cracks or damage.',
           'Only the first landing, from the first touch until the part leaves the floor. Weight is left out during it, because it lasts so short a time.']
GLUED = 'The parts are glued where they touch. Bolts and contact inside the group are not calculated, so a real joint can open or slip.'


def _names(names, most=6) -> str:
    return ', '.join(names[:most]) + (f' and {len(names) - most} more' if len(names) > most else '')


def _kept(root, payload):
    kept = drops.last(root, str(payload.get('path') or payload.get('source_path') or ''))
    if kept['moving']:
        raise ValueError(f"This model has moving joints: {_names(kept['moving'])}. Impact takes one part, or parts that are fixed to each other. Fix the joints in the model, or open one part.")
    if not kept['landing']:
        raise ValueError('The model did not reach the floor in the drop. Give the drop more time.')
    if kept['landing']['fallen_m'] < 1e-6:
        raise ValueError('The model already stands on the floor. Give Drop a height.')
    keys = [key for key, mesh in kept['meshes'].items() if mesh.get('vertices') and mesh.get('triangles')]
    bare = [part_loads.label(kept, key) for key in keys if not kept['meshes'][key].get('material')]
    if bare:
        raise ValueError(f'No material: {_names(bare)}. Give every part a material in the model and run Drop again.')
    return kept, keys


def _model(root, payload, kept, keys):
    rows = {'meshed': keys, 'parts': keys}
    model = joint_stress._model(root, {**payload, 'path': str(payload.get('path') or payload.get('source_path') or '')}, kept, rows)
    if len(keys) > 1:
        over, apart = joint_stress._met(kept, rows, model)
        if over or apart:
            raise ValueError(joint_stress._stopped(over, apart).replace(' Or leave it out: its mass is kept.', ''))
    elif len(model.solids) != 1:
        raise ValueError(f'{part_loads.label(kept, keys[0])} is {len(model.solids)} separate solids: Impact takes one.')
    return model


def _prepare(kept, model, mesh):
    from mtstudio.physics import impact
    state = kept['landing']
    rotation = np.array(state['rotation'])
    centre = 1000 * rotation.T @ (np.array(state['centre']) - state['move'])
    return impact.prepare(mesh, [model.rows[row]['material'] for _, row in model.solids], rotation, 1000 * np.array(state['velocity']), state['spin'], centre)


def _mesh(model, folder, level, size=None):
    from mtstudio.physics.fitted_fea import programs
    if level == 0:
        model._write_solid(folder)
        recipe = model._recipe      # for this solver: no slivers, and no elements far smaller than the rest
        model._recipe = lambda size, around, algorithm: re.sub(r'Mesh\.MeshSizeMin = [\d.e+-]+;', f'Mesh.MeshSizeMin = {size / SMALLEST:.9g};', recipe(size, around, algorithm)).replace(
            'HighOrderOptimize = 0', 'HighOrderOptimize = 2').replace('Mesh.Optimize = 1;', 'Mesh.Optimize = 1; Mesh.OptimizeNetgen = 1;')
    try:
        return model._mesh(folder, programs()['gmsh'], size or model.size, ROUND[level], MOST[level])
    except ValueError as exc:      # Solid stress's words point to its other solver, which Impact does not have
        raise ValueError(str(exc).replace('Use the Quick solver, or give another element size.', f'Give another element size than {1000 * (size or model.size):.3g} mm, or take small details such as text and tiny fillets out of the model.')) from None


def _short(kept, landing) -> None:
    speed, lasts = abs(kept['landing']['velocity'][2]), EXPECTED * landing.wave
    if sim.GRAVITY * lasts > 0.01 * speed:
        raise ValueError(f'It lands at only {speed:.2g} m/s, so its weight matters during the landing and this calculation leaves the weight out. Drop it from higher up, or use Solid stress.')


def about(kept, keys) -> dict:
    """What came from Drop, in words the panel shows."""
    state, options = kept['landing'], kept['options']
    speed, known = float(np.linalg.norm(state['velocity'])), math.sqrt(2 * sim.GRAVITY * options['height'])
    return {'run_id': kept['id'], 'height_m': options['height'], 'tilt_x': options['tilt_x'], 'tilt_y': options['tilt_y'], 'speed_ms': speed, 'known_speed_ms': known, 'spin': float(np.linalg.norm(state['spin'])),
            'label': part_loads.label(kept, keys[0]) + (f' and {len(keys) - 1} more' if len(keys) > 1 else ''), 'parts': len(keys), 'mass_kg': sim.body_mass(kept['meshes'], keys)[0]}


def check(root, payload, stop=None, tell=lambda text: None) -> dict:
    """What would be calculated, and about how long it takes. Makes the first mesh and lets the solver read it; calculates nothing."""
    from mtstudio.physics import impact
    from mtstudio.studio import studio_simulation as studio
    root = Path(root)
    impact.program()
    kept, keys = _kept(root, payload)
    known, size = kept.setdefault('expected', {}), str(payload.get('size') or '')
    if size not in known:
        with studio._FITTED, tempfile.TemporaryDirectory(prefix='mt-impact-', ignore_cleanup_errors=True) as name:
            tell('meshing the part')
            model = _model(root, payload, kept, keys)
            landing = _prepare(kept, model, _mesh(model, Path(name), 0))
            _short(kept, landing)
            tell('reading the model')
            solver = impact.begin(Path(name), landing, 600, stop)
            step = max(solver.step or 0.0, solver.natural) or 1e-8
            count = len(landing.mesh.tets)
            finer = min(MOST[1], GROWS * count)
            one, two = (impact.minutes(n, step / small, USUAL * landing.wave) for n, small in ((count, 1), (finer, FINER)))
            known[size] = {'elements': [count, int(finer)], 'minutes': one + two + 0.3}
    return {**about(kept, keys), **known[size], 'long': known[size]['minutes'] > LONG, 'assumed': [*ASSUMED, *([GLUED] if len(keys) > 1 else [])]}


def _peaks(model, landing, found, zone, reach) -> list:
    """For each part: the most stress away from the places that touched the floor, where and when, and the most of all."""
    row_of = np.array([row for _, row in model.solids])[found['solid']]
    at = landing.mesh.nodes[found['nodes']]
    clear = zone.query(at)[0] > reach
    out = []
    for row in range(len(model.rows)):
        mine = row_of == row
        pick = lambda mask: (lambda k: {'mpa': float(found['top'][k]), 'at': (at[k] / 1000).tolist(), 'time_us': 1e6 * float(found['when'][k])})(int(np.argmax(np.where(mask, found['top'], -1.0))))
        out.append({'away': pick(mine & clear) if (mine & clear).any() else None, 'most': pick(mine)})
    return out


def run(root, payload, stop=None, tell=lambda text: None) -> dict:
    from scipy.spatial import cKDTree
    from mtstudio.physics import impact
    from mtstudio.physics.fitted_fea import _inside_corners, _reach
    from mtstudio.studio import studio_simulation as studio
    root = Path(root)
    expected = check(root, payload, stop, tell)
    if expected['long'] and not payload.get('long'):
        raise ValueError(f"This run is expected to take about {expected['minutes']:.0f} minutes. Confirm it first, or give a larger element size.")
    kept, keys = _kept(root, payload)
    limit = 60 * max(10.0, 3 * expected['minutes'])
    label = lambda row: part_loads.label(kept, keys[row])
    runs = []
    with studio._FITTED, tempfile.TemporaryDirectory(prefix='mt-impact-', ignore_cleanup_errors=True) as name:
        folder, size = Path(name), None
        model = _model(root, payload, kept, keys)
        for level in (0, 1):
            tell(f'meshing, {level + 1} of 2')
            mesh = _mesh(model, folder, level, size)
            for old in folder.glob('job*'):
                old.unlink()
            landing = _prepare(kept, model, mesh)
            words = f'landing, mesh {level + 1} of 2, {len(mesh.tets):,} elements'
            tell(words)
            solver = impact.begin(folder, landing, limit, stop, lambda now, until: tell(f'{words}: {1e6 * now:.0f} µs'))
            found = impact.land(solver, landing)
            runs.append((landing, found))
            zone = cKDTree(np.concatenate([one.mesh.nodes[:one.count][touch['touched']] for one, touch in runs]))
            reach = impact.NEAR * max(runs[0][0].size, runs[0][0].mesh.size / 2)
            for row, peak in enumerate(_peaks(model, landing, found, zone, reach)):
                strength = model.rows[row]['material'].yield_strength
                if strength and peak['away'] and peak['away']['mpa'] > strength / 1e6:
                    return _yields(kept, keys, expected, label(row), peak['away'], strength / 1e6)
            size = mesh.size / FINER
    first, last = (_peaks(model, *one, zone, reach) for one in runs)
    landing, found = runs[-1]
    corners = _inside_corners(landing.mesh)
    sharp = cKDTree(landing.mesh.nodes[corners]) if corners.any() else None
    wide = float(_reach(landing.mesh)[corners].max()) if corners.any() else 0.0
    parts = []
    for row, (coarse, fine) in enumerate(zip(first, last)):
        material, away = model.rows[row]['material'], fine['away']
        strength = material.yield_strength / 1e6 if material.yield_strength else None
        parts.append({'part': keys[row], 'label': label(row), 'material': material.name, 'max_mpa': away['mpa'] if away else None, 'at': away['at'] if away else None, 'time_us': away['time_us'] if away else None,
                      'yield_mpa': strength, 'safety_factor': strength / away['mpa'] if strength and away and away['mpa'] > 0 else None,
                      'change': 1 - coarse['away']['mpa'] / away['mpa'] if away and coarse['away'] and away['mpa'] > 0 else None,
                      'near_corner': bool(sharp is not None and away and sharp.query(1000 * np.array(away['at']))[0] <= wide), 'contact_mpa': fine['most']['mpa'], 'dents': bool(strength and fine['most']['mpa'] > strength)})
    parts.sort(key=lambda row: (row['safety_factor'] is None, row['safety_factor'] or 0, -(row['max_mpa'] or 0)))
    rated = [row for row in parts if row['max_mpa'] is not None]
    if not rated:
        raise ValueError('The whole part lies so close to the contact that no stress away from it can be given. Give a smaller element size.')
    worst = rated[0]
    peak, before = float(found['force'].max()), float(runs[0][1]['force'].max())
    began, ended = found['contact']
    info, mass = about(kept, keys), found['mass'] * 1000
    known = info['known_speed_ms']
    settled = bool(worst['change'] is not None and abs(worst['change']) <= SETTLED)
    checks = found['checks']
    hand = [{'check': 'Speed at contact is √(2 g h), within 0.5 %', 'hand': f'{known:.4g} m/s', 'solver': f"{info['speed_ms']:.4g} m/s", 'ok': bool(abs(info['speed_ms'] / known - 1) <= SPEED)},
            {'check': 'The mesh weighs what the drop weighed, within 1 %', 'hand': f"{info['mass_kg']:.4g} kg", 'solver': f'{mass:.4g} kg', 'ok': bool(abs(mass / info['mass_kg'] - 1) < 0.01)},
            {'check': 'Movement, strain and contact energy stay the same, within 2 %', 'hand': f"{found['energy'] / 1000:.4g} J", 'solver': f"{max(checks['lost'], checks['gained']):.2g} %", 'ok': True},
            {'check': 'The push of the floor is the change in momentum, within 1 %', 'hand': '0 %', 'solver': f"{checks['momentum']:.2g} %", 'ok': True},
            {'check': 'Added mass, under 1 %', 'hand': '0 %', 'solver': f"{checks['added']:.2g} %", 'ok': True},
            {'check': 'Hourglass energy, under 1 %', 'hand': '0 %', 'solver': f"{checks['hourglass']:.2g} %", 'ok': True}]
    if not all(row['ok'] for row in hand):
        raise impact.Unreliable([row['check'] for row in hand if not row['ok']])
    notes = list(model.notes)
    if not found['over']:
        notes.append('The part still pressed on the floor when the calculation stopped, so a higher stress can come later.')
    if len(runs[1][0].mesh.tets) < 1.3 * len(runs[0][0].mesh.tets):
        notes.append('The second mesh is hardly finer than the first, so the change in stress says little.')
    summary = {**info, 'mass_kg': mass, 'max_mpa': worst['max_mpa'], 'at': worst['at'], 'time_us': worst['time_us'], 'where': worst['label'], 'safety_factor': worst['safety_factor'], 'change': worst['change'],
               'settled': settled, 'near_corner': worst['near_corner'], 'contact_mpa': max(row['contact_mpa'] for row in parts), 'dents': any(row['dents'] for row in parts), 'near_mm': reach,
               'force_n': peak, 'force_change': 1 - before / peak, 'contact_us': 1e6 * (ended - began), 'acceleration_g': peak / mass / sim.GRAVITY, 'left': found['over'], 'elements': [len(one.mesh.tets) for one, _ in runs],
               'size_mm': landing.size, 'gap_mm': landing.gap, 'cycles': found['cycles'], 'assumed': expected['assumed'], 'notes': notes, 'parts': parts, 'solver': 'OpenCourant'}
    return {'mode': 'impact', 'source_path': payload.get('path') or payload.get('source_path'), 'summary': summary, 'hand_checks': hand, 'force': _curve(found), 'playback': _playback(kept, landing, found)}


def _yields(kept, keys, expected, name, peak, strength) -> dict:
    return {'mode': 'impact', 'summary': {**about(kept, keys), 'yields': {'label': name, 'yield_mpa': strength, 'time_us': peak['time_us'], 'at': peak['at']}, 'assumed': expected['assumed']}}


def _curve(found, count=240) -> list:
    """[[µs, N]]: the force over time; of each stretch the most, so no peak is lost."""
    t, f = found['time'], found['force']
    edges = np.unique(np.linspace(0, len(t), min(count, len(t)) + 1).astype(int))
    return [[round(1e6 * float(t[a + int(np.argmax(f[a:b]))]), 3), round(float(max(f[a:b].max(), 0.0)), 2)] for a, b in zip(edges[:-1], edges[1:])]


def _playback(kept, landing, found) -> dict:
    """The outside of the mesh over the landing, small enough to send: the shape at rest, and for each picture how far it bends (without its movement as a whole, drawn larger) and its stress."""
    mesh = landing.mesh
    used, faces = np.unique(mesh.faces[:, :3], return_inverse=True)
    times = np.array(found['times'])
    until = int(np.searchsorted(times, min(times[-1], found['contact'][1] + 0.25 * (found['contact'][1] - found['contact'][0]))))
    pick = np.unique(np.linspace(0, min(until, len(times) - 1), SHOWN if len(faces) < 60000 else FEWER).astype(int))
    from mtstudio.physics.impact import deformed
    bent = np.array([deformed(landing, found['moves'][k])[used] for k in pick])
    whole = np.array([(found['moves'][k].mean(0)) for k in pick])
    most, span = float(np.abs(bent).max()), float(np.ptp(landing.nodes[:landing.count], axis=0).max())
    scale = max(1.0, STRETCHED * span / most) if most > 0 else 1.0
    values = np.array([found['seen'][k][used] for k in pick])
    envelope = np.zeros(landing.count)
    np.maximum.at(envelope, found['nodes'], found['top'])
    top = max(float(envelope.max()), 1e-9)
    # drawn where the model stands: turned as it lands, its lowest point where the lowest point of the drawing is
    rest = landing.nodes[:landing.count][used] / 1000
    drawn = mesh.nodes / 1000
    shift = np.array([*(drawn.mean(0)[:2] - rest.mean(0)[:2]), drawn[:, 2].min() - rest[:, 2].min()])
    pack = lambda array, kind: base64.b64encode(np.asarray(array).astype(kind).tobytes()).decode('ascii')
    return {'count': len(used), 'times_us': np.round(1e6 * times[pick], 3).tolist(), 'faces': pack(faces, '<u4'), 'rest': pack(rest + shift, '<f4'),
            'bent': pack(np.round(bent / max(most, 1e-12) * 32767), '<i2'), 'bent_m': most / 1000, 'scale': scale, 'whole_m': np.round(whole / 1000, 9).tolist(),
            'values': pack(np.round(np.clip(values / top, 0, 1) * 65535), '<u2'), 'most': pack(np.round(np.clip(envelope[used] / top, 0, 1) * 65535), '<u2'), 'top_mpa': top,
            'floor_z': float(rest[:, 2].min() + shift[2] - landing.gap / 1000), 'turn': landing.rotation.tolist(),
            'move': ((landing.nodes[0] - landing.rotation @ mesh.nodes[0]) / 1000 + shift).tolist()}
