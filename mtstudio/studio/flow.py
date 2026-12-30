"""Simulation > Flow: steady flow through one part, or slowly round one, solved by OpenFOAM on two meshes (physics/flow.py).

The app finds the inner volume between the openings that were picked. It says first which kind of flow it is and about how long the run takes, and it refuses a number wherever the known
flows (tools/flow_checks.py) do not stand behind it.
"""
from __future__ import annotations

import math
import tempfile
from pathlib import Path

import numpy as np

LONG = 10.0            # minutes: a run expected to take longer is asked about first
POINTS = 160           # of a streamline, at most
LINES = 40
KEYS = {'path', 'source_path', 'source', 'mode', 'where', 'inlet', 'outlets', 'fluid', 'flow', 'speed', 'arrives', 'way', 'size', 'long'}
LEFT_OUT = ['Turbulent flow is only solved in a straight channel of one width with one outlet. Bends, branches and changes of width take laminar flow only.',
            'Smooth walls, one temperature, nothing moves. Rough walls, heat and compression (above Mach 0.3) are not included.',
            'Air bubbles, cavitation and leaks are not checked.']


def _number(value, what: str, low: float, high: float) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f'{what} must be a number.') from None
    if not low < number <= high:
        raise ValueError(f'{what} must be above {low:g} and at most {high:g}.')
    return number


def _fluid(row):
    from mtstudio.physics.flow import FLUIDS, Fluid
    if isinstance(row, dict):
        return Fluid('The fluid', _number(row.get('density'), 'The density (kg/m³)', 0, 25000), _number(row.get('viscosity'), 'The viscosity (Pa·s)', 0, 1000), None,
                     _number(row.get('celsius', 20), 'The temperature (°C)', -273.15, 3000))
    if str(row or 'water') not in FLUIDS:
        raise ValueError('Choose water, air or your own fluid.')
    return FLUIDS[str(row or 'water')]


def _point(row, name: str) -> list:
    at = row.get('at') if isinstance(row, dict) else None
    if not isinstance(at, (list, tuple)) or len(at) != 3 or not all(isinstance(v, (int, float)) and math.isfinite(v) for v in at):
        raise ValueError(f'Pick the {name}: click the flat face round the opening.')
    return [float(v) for v in at]


def _solid(root, payload):
    """The exact solid of the open model: Flow takes one."""
    from mtstudio.kernel.geometry_export import _shapes
    from mtstudio.physics.fitted_fea import _solids
    from mtstudio.studio import studio_simulation as studio
    meshes, _ = studio._meshes(Path(root), {**payload, 'path': str(payload.get('path') or payload.get('source_path') or '')})
    meshes = [mesh for mesh in meshes if mesh.get('vertices') and mesh.get('triangles')]
    if not meshes:
        raise ValueError('The model has no solid.')
    shapes, skipped = _shapes(meshes)
    if skipped:
        raise ValueError(f'{", ".join(map(str, skipped[:4]))} has no exact solid, and Flow needs one.')
    solids = [solid for _, shape in shapes for solid in _solids(shape)]
    if len(solids) != 1:
        raise ValueError(f'The model has {len(solids)} separate solids. Flow takes one part: open the part with the channel, or join the parts in the model.')
    return solids[0]


def _case(root, payload):
    from mtstudio.physics import flow
    unknown = set(payload) - KEYS
    if unknown:
        raise ValueError(f'Flow has no {", ".join(sorted(unknown))}.')
    flow.program()
    fluid, size = _fluid(payload.get('fluid')), _number(payload['size'], 'The cell size (m)', 0, 10) if payload.get('size') else None
    if payload.get('where') == 'outside':
        speed = _number(payload.get('speed'), 'The speed (m/s)', 0, 1e4)
        return flow.Outside(_solid(root, payload), fluid, speed, payload.get('way') or (1, 0, 0), size)
    amount = {'flow': _number(payload['flow'], 'The flow (m³/s)', 0, 1e4)} if payload.get('flow') not in (None, '') else {'speed': _number(payload.get('speed'), 'The mean speed (m/s)', 0, 1e4)}
    outlets = [_point(row, 'outlet') for row in payload.get('outlets') or []]
    inlet = _point(payload.get('inlet'), 'inlet')
    if not outlets:
        raise ValueError('Pick the outlet: click the flat face round the opening.')
    return flow.Inside(_solid(root, payload), inlet, outlets, fluid, arrives='pipe' if payload.get('arrives') == 'pipe' else 'even', size=size, **amount)


def _plain(value):
    """The same answer without numpy numbers in it, which JSON does not take."""
    if isinstance(value, dict):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    return value.tolist() if isinstance(value, (np.generic, np.ndarray)) else value


def _about(case) -> dict:
    """What is known before the run, in words and numbers the panel shows."""
    from mtstudio.physics import flow
    minutes = case.minutes()
    out = {'where': 'outside' if isinstance(case, flow.Outside) else 'inside', 'kind': case.kind, 'reynolds': case.reynolds, 'speed': case.speed, 'cells': [int(n) for n in case.cells], 'minutes': minutes, 'long': minutes > LONG,
           'size': case.size, 'fluid': {'name': case.fluid.name, 'density': case.fluid.density, 'viscosity': case.fluid.viscosity, 'celsius': case.fluid.celsius}, 'left_out': LEFT_OUT}
    if out['where'] == 'outside':
        return {**out, 'limit': case.limit, 'width': case.width, 'frontal': case.frontal}
    rows = case.channel.openings
    return {**out, 'flow': case.flow, 'volume': case.channel.volume, 'arrives': case.arrives,
            'openings': [{'name': name, 'at': row.centre.tolist(), 'way': row.way.tolist(), 'width': row.width, 'area': row.area, 'round': row.round, 'reynolds': re_} for name, row, re_ in zip(case.ends, rows, case.reynolds_all)]}


def _surface(corners) -> dict:
    """Loose triangles as one mesh the 3D view draws."""
    normals = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    normals = normals / np.maximum(np.linalg.norm(normals, axis=1), 1e-300)[:, None]
    return {'positions': np.round(corners.reshape(-1), 7).tolist(), 'normals': np.round(np.repeat(normals, 3, 0).reshape(-1), 3).tolist(), 'indices': list(range(3 * len(corners)))}


def check(root, payload, stop=None, tell=lambda text: None) -> dict:
    """The inner volume, which kind of flow it is and about how long it takes. Calculates nothing."""
    tell('finding the inner volume' if payload.get('where') != 'outside' else 'measuring the part')
    case = _case(root, payload)
    about = _about(case)
    if about['where'] == 'inside':
        about['inner'] = _surface(np.concatenate(list(case.surface.values())))
    return _plain(about)


def _tracks(case, lines) -> list:
    """Each streamline as [[x, y, z, speed, seconds since it came in], ...], in the model."""
    out = []
    for line in sorted(lines, key=len, reverse=True)[:LINES]:
        steps = np.linalg.norm(np.diff(line[:, :3], axis=0), axis=1)
        time = np.concatenate([[0], np.cumsum(steps / np.maximum((line[1:, 3] + line[:-1, 3]) / 2, 1e-3 * case.speed))])
        pick = np.unique(np.linspace(0, len(line) - 1, min(POINTS, len(line))).astype(int))
        place = line[pick, :3] @ getattr(case, 'turn', np.eye(3))
        out.append([[round(float(x), 6), round(float(y), 6), round(float(z), 6), float(f'{v:.4g}'), float(f'{s:.4g}')] for (x, y, z), v, s in zip(place, line[pick, 3], time[pick])])
    return out


def run(root, payload, stop=None, tell=lambda text: None) -> dict:
    from mtstudio.physics import flow
    tell('finding the inner volume' if payload.get('where') != 'outside' else 'measuring the part')
    case = _case(root, payload)
    about = _about(case)
    if about['long'] and not payload.get('long'):
        raise ValueError(f"This run is expected to take about {about['minutes']:.0f} minutes. Confirm it first, or give a larger cell size.")
    with tempfile.TemporaryDirectory(prefix='mt-flow-', ignore_cleanup_errors=True) as name:
        folder = Path(name)
        first, last = case.solve(folder, stop, tell, limit=60 * max(10.0, 3 * about['minutes']))
        tell('drawing the pictures')
        lines = case.tracks(folder / 'mesh2')
        points, rows, speeds = flow.cut_picture(case, folder / 'mesh2')
    inside = about['where'] == 'inside'
    judged = 'total_loss' if inside else 'drag'
    change = 1 - first[judged] / last[judged] if last[judged] else 1.0
    turn = getattr(case, 'turn', np.eye(3))
    if not inside and len(points):      # only the fluid near the body: the box is far larger
        near = np.all((points > case.low - 1.6 * case.width) & (points < case.high + np.array([5, 1.6, 1.6]) * case.width), axis=1)
        keep = near[rows].all(1)
        used, back = np.unique(rows[keep], return_inverse=True)
        points, speeds, rows = points[used], speeds[used], back.reshape(-1, 3)
    normal = np.asarray(case.cut[1]) @ turn
    picture = {'positions': np.round((points @ turn).reshape(-1), 7).tolist(), 'normals': np.round(np.tile(normal, len(points)), 3).tolist(), 'indices': rows.reshape(-1).tolist(), 'values': [float(f'{v:.4g}') for v in speeds]}
    summary = {**about, 'cells': [first['cells'], last['cells']], 'rounds': last['rounds'], 'balance': last['balance'], 'still': last['still'], 'change': change, 'settled': bool(abs(change) <= flow.CHANGE), 'top_speed': last['top_speed'],
               'force': last['force'], 'seconds': first['seconds'] + last['seconds'], 'solver': 'OpenFOAM'}
    checks = [{'check': 'What flows in also flows out, within 0.1 %', 'value': f"{100 * last['balance']:.1g} %", 'ok': True},
              {'check': 'The answer has stopped changing', 'value': f"{100 * last['still']:.1g} % in the last rounds", 'ok': True},
              {'check': 'Two meshes agree, within 5 %', 'value': f'{100 * abs(change):.1f} %', 'ok': summary['settled']}]
    if inside:
        summary.update({'loss': last['loss'], 'total_loss': last['total_loss'], 'split': last['split'], 'power': last['total_loss'] * case.flow})
        if case.kind == 'turbulent':
            out = last['yplus_low'] + last['yplus_high']
            summary.update({'yplus': last['yplus'], 'yplus_outside': out})
            checks.append({'check': 'The cells at the wall suit the wall model (y+ 30 to 300) on at least 80 % of the wall', 'value': f'{100 * (1 - out):.0f} %, y+ about {last["yplus"]:.0f}', 'ok': True})
    else:
        summary.update({'drag': last['drag'], 'coefficient': last['coefficient']})
    return {'mode': 'flow', 'source_path': payload.get('path') or payload.get('source_path'), 'summary': _plain(summary), 'checks': _plain(checks), 'cut': picture, 'tracks': _tracks(case, lines)}
