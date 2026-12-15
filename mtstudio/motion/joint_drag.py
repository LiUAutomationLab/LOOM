"""Dragging a part that a joint places: the drag turns and slides the joint itself (gap audit 2026-12-13, AS-089). part_drag.py asks here.

The free values of the joint that made the part (a hinge's angle, a slider's offset, both of a cylinder) are each moved a small step to see how the part goes;
from that the values that bring the part closest to where it is dragged are worked out, and the model is built with them, so what is shown is what is written.
A value that is a plain number in the joint is written there; one that reads a parameter with a plain number is written in the parameter. A value that is a
formula (a follower of another joint) is left alone.
"""
from __future__ import annotations

import math
from pathlib import Path

LIMITS = {'angle': ('angleMin', 'angleMax'), 'offset': ('offsetMin', 'offsetMax'), 'offsetX': ('offsetXMin', 'offsetXMax'), 'offsetY': ('offsetYMin', 'offsetYMax')}
FREE = {'RevoluteJoint': ('angle',), 'RotateJoint': ('angle',), 'SliderJoint': ('offset',), 'CylindricalJoint': ('angle', 'offset'), 'PinSlotJoint': ('angle', 'offset'),
        'PlanarJoint': ('offsetX', 'offsetY', 'angle'), 'ScrewJoint': ('angle',), 'UniversalJoint': ('angle1', 'angle2'), 'MateSolid': ('angle', 'offset'),
        'MateSolids': ('angle', 'offset'), 'MateFaces': ('angle',)}
BY_KIND = {'revolute': ('angle',), 'slider': ('offset',), 'cylindrical': ('angle', 'offset'), 'pinSlot': ('angle', 'offset')}
KINDS = {'AsBuiltJoint': (BY_KIND, 'revolute'), 'OriginJoint': (BY_KIND, 'rigid')}
_MEASURED: dict = {}      # (source hash, mesh) -> how each value moves the part


def free_values(source: str, module: dict, listed: list | None = None) -> tuple[list[dict], list[str]]:
    """([{port, where: the module's port or the parameter, value, unit, low, high}], [the ports that are formulas]). `listed`: the parameters, for one who asks for many joints."""
    from mtstudio.motion import assembly_study as study
    from mtstudio.studio import studio_commands as sc
    short = str(module.get('class') or '').split('.')[-1]
    bindings = module.get('bindings') or {}
    if short in KINDS:
        table, first = KINDS[short]
        ports = table.get(str(bindings.get('kind') or first).strip().strip('"'), ())
    elif short == 'GeneralJoint':      # the ways that are ticked
        on = lambda key, first: str(bindings.get(key) or first).strip() == 'true'
        ports = [f'offset{k}' for k in 'XYZ' if on(f'free{k}', 'false')] + [f'angle{k}' for k in 'XYZ' if on(f'turn{k}', 'true' if k == 'Z' else 'false')]
    else:
        ports = FREE.get(short, ())
    parameters = {row['name']: row for row in (sc.list_parameters(source) if listed is None else listed)}
    found, formulas = [], []
    for port in ports:
        unit = 'mm' if port.startswith('offset') else 'deg'
        text = str(bindings.get(port) or f'0 {unit}').strip()
        name = text[len('inputs.'):] if text.startswith('inputs.') else None
        if name is not None and name in parameters:
            literal, where = str(parameters[name].get('default') or ''), {'parameter': name}
        else:
            literal, where = text, {'port': port}
        number = study.NUMBER.match(literal)
        table = study.LENGTH_IN_M if unit == 'mm' else study.ANGLE_IN_RAD
        if not number or (number[2] or unit) not in table:
            formulas.append(port)
            continue
        ends = []
        for key, none in zip(LIMITS.get(port, ()), (-math.inf, math.inf)):
            stop = study.NUMBER.match(str(bindings.get(key) or ''))
            ends.append(float(stop[1]) * table[stop[2] or unit] if stop and (stop[2] or unit) in table else none)
        low, high = ends or (-math.inf, math.inf)
        if port == 'angle' and short != 'ScrewJoint':      # what the input itself takes
            low, high = max(low, -2 * math.pi), min(high, 2 * math.pi)
        found.append({'port': port, **where, 'value': float(number[1]) * table[number[2] or unit], 'unit': unit, 'low': low, 'high': high})
    return found, formulas


def _text(row, value):
    """A value as it is written: whole hundredths of a degree, thousandths of a millimetre."""
    shown = round(math.degrees(value), 2) if row['unit'] == 'deg' else round(1000 * value, 3)
    return f'{shown + 0.0:.10g} {row["unit"]}'


def with_values(root: Path, source: str, module: str, rows: list[dict], values: list[float]) -> str:
    """The source with the joint's values set."""
    from mtstudio.studio import studio_commands as sc
    direct = {row['port']: _text(row, value) for row, value in zip(rows, values) if 'port' in row and 'parameter' not in row}
    for row, value in zip(rows, values):
        if 'parameter' in row:
            source = sc._declare(source, row['parameter'], '', _text(row, value))
    return sc.edit_module(root, source, {'name': module, 'bindings': direct})[0] if direct else source


def _screw(motion, share):
    """`share` times a small move (viewport.motion_of), as a 3 x 4 move."""
    import numpy as np
    angle, slide = motion['angle'] * share, np.array(motion['slide'], float) * share
    if motion['axis'] is None or abs(angle) < 1e-15:
        return np.hstack([np.eye(3), slide.reshape(3, 1)])
    a = np.array(motion['axis'], float)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    R = np.eye(3) + math.sin(angle) * K + (1 - math.cos(angle)) * K @ K
    p = np.array(motion['point'], float)
    return np.hstack([R, (p - R @ p + slide).reshape(3, 1)])


def _joined(motions, shares):
    import numpy as np
    move = np.eye(4)
    for motion, share in zip(motions, shares):
        move = move @ np.vstack([_screw(motion, share), [0, 0, 0, 1]])
    return move[:3]


def _measure(root, source_path, source, here, mesh_id, module, rows):
    """How every part goes for one unit (radian or metre) of each value: [{mesh: motion}]; a part that stays is left out."""
    from mtstudio.motion import assembly_study as study, part_drag
    from mtstudio.motion.viewport import frame_poses, motion_of
    key = (part_drag._key(source), str(mesh_id))
    if key in _MEASURED:
        return _MEASURED[key]
    found = []
    for k, row in enumerate(rows):
        step = math.radians(10) if row['unit'] == 'deg' else 0.01
        if row['value'] + step > row['high']:
            step = -step if row['value'] - step >= row['low'] else (row['high'] - row['value'] or row['low'] - row['value'])
        values = [other['value'] + (step if i == k else 0.0) for i, other in enumerate(rows)]
        built = study._build(root, source_path, with_values(root, source, module, rows, values)) if step else {'meshes': []}
        went = {part: motion_of(move) for part, move in frame_poses(here['meshes'], built['meshes']).items()}
        found.append({part: {**motion, 'angle': motion['angle'] / step, 'slide': [value / step for value in motion['slide']]} for part, motion in went.items()})
    if len(_MEASURED) > 16:
        _MEASURED.clear()
    _MEASURED[key] = found
    return found


def solve(motions, rows, drag, centre, size):
    """The change of each value that brings the part closest to the drag. A drag that only shifts asks for the place of the part's middle, one that only
    turns it for its direction, one that does both for both."""
    import numpy as np
    D, c = np.array(drag, float), np.array(centre, float)
    goal = D[:, :3] @ c + D[:, 3]
    turns, shifts = float(np.max(np.abs(D[:, :3] - np.eye(3)))) > 1e-9, float(np.linalg.norm(goal - c)) > 1e-9

    def miss(shares):
        M = _joined(motions, shares)
        rows_ = [M[:, :3] @ c + M[:, 3] - goal] if shifts or not turns else []
        if turns:
            rows_.append(size * (M[:, :3] - D[:, :3]).ravel() / 2)
        return np.concatenate(rows_)
    low = np.array([row['low'] - row['value'] for row in rows])
    high = np.array([row['high'] - row['value'] for row in rows])
    best = None
    spins = [0.0] if not turns and all(abs(motion['angle']) < 1e-12 for motion in motions) else [0.0, 1.6, -1.6, 3.1]      # a long drag round a hinge has more than one way
    for spin in spins:
        x = np.clip(np.array([spin if row['unit'] == 'deg' else 0.0 for row in rows]), low, high)
        damp = 1e-6
        now = miss(x)
        for _ in range(60):
            J = np.column_stack([(miss(x + step) - now) / 1e-6 for step in 1e-6 * np.eye(len(rows))])
            A = J.T @ J
            change = np.linalg.solve(A + damp * (np.diag(np.diag(A)) + 1e-12 * np.eye(len(rows))), -J.T @ now)
            trial = np.clip(x + change, low, high)
            after = miss(trial)
            if after @ after < now @ now - 1e-18:
                x, now, damp = trial, after, max(damp / 5, 1e-9)
            else:
                damp *= 10
                if damp > 1e6:
                    break
        score = float(now @ now)
        if best is None or score < best[0] - 1e-9 * size * size:      # the nearest way first
            best = (score, x)
    return [float(value) for value in best[1]]


def drag(root: Path, source_path: str, source: str, here: dict, mesh: dict, module: dict, wanted) -> dict | None:
    """What the joint does for this drag: {at(share), quick(share), text}; a string when it cannot be dragged, with the reason."""
    from mtstudio.motion import assembly_study as study, part_drag
    from mtstudio.motion.viewport import frame_poses
    rows, formulas = free_values(source, module)
    name = module['name']
    if not rows:
        return f'{name} follows {" and ".join(f"a formula in {port}" for port in formulas)}: drag the part that drives it' if formulas else None
    measured = _measure(root, source_path, source, here, mesh['id'], name, rows)
    still = {'angle': 0.0, 'axis': None, 'point': None, 'slide': [0.0, 0.0, 0.0]}
    of = lambda part: [row.get(part) or still for row in measured]
    motions = of(str(mesh['id']))
    box = mesh.get('bounds') or [0, 0, 0, 0, 0, 0]
    size = math.dist(box[:3], box[3:]) / 2 or 0.01
    changes = solve(motions, rows, wanted, part_drag._centre(mesh), size)

    def at(share):
        """(the source, {mesh: move}, what was wrong) that share of the way."""
        trial = with_values(root, source, name, rows, [row['value'] + share * change for row, change in zip(rows, changes)])
        built = study._build(root, source_path, trial)
        return trial, frame_poses(here['meshes'], built['meshes']), '' if built['meshes'] else built['error'] or 'The model does not build there'

    def quick(share):
        """Where the parts are that share of the way, from how they were seen to go, without a build: for the look for contact along the way."""
        return {part: [[float(value) for value in line] for line in _joined(of(part), [share * change for change in changes])] for part in {part for row in measured for part in row}}
    words = ', '.join(f'{row.get("parameter") or name + "." + row["port"]} = {_text(row, row["value"] + change)}' for row, change in zip(rows, changes))
    return {'at': at, 'quick': quick, 'text': words, 'small': all(abs(change) < (1e-5 if row['unit'] == 'deg' else 1e-7) for row, change in zip(rows, changes))}
