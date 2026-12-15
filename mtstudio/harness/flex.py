"""The flex check: does a model keep its shape when one of its sizes changes a little?

A sketch or a feature that holds its design intent survives a nearby value of the parameter that drives it: the model still builds, with
the same number of bodies, holes, faces and edges, and only the sizes move. One that does not (a hole placed at a typed number that the
new edge runs through, a slot that falls off the outline, a fillet too big for the face) changes its topology or stops building. This is
the check an engineer makes by dragging a dimension before handing a model on (the sketching skill's "flex it" principle).

    flex(draft, 'width')                    the parameter 10 % down and 10 % up, each built on a COPY of the draft and compared with it
    flex(draft, 'width', ['45 mm'])         the values given

Nothing is kept: each value is tried on a copy (draft.Draft on the same source), so the draft (and its edit script) is exactly as it
was; `restored` says so, checked by its revision. Used by the design agent (`draft.flex`, draft_tools.py), the Chat's edit route
(`flex_check`, chat/skills.py) and the skill-eval grader (`flex` in tools/skill_evals.py).
"""
from __future__ import annotations

import re

STEP = 0.10   # a nearby value: 10 % either way (an Integer parameter: 1 either way)
SAME = (('part.shape', 'bodies'), ('part.shape', 'holes'), ('part.topology', 'faces'), ('part.topology', 'edges'))   # must not change
SIZES = (('geometry.mass', 'volume'), ('geometry.mass', 'size_x'), ('geometry.mass', 'size_y'), ('geometry.mass', 'size_z'))   # reported
LIMIT = re.compile(r'domain|out of range|outside its (?:allowed )?range|must be (?:at least|at most|between)', re.I)   # the parameter's own range leaves the value out
NUMBER = re.compile(r'^\s*(-?\d+(?:\.\d+)?(?:[eE]-?\d+)?)\s*([A-Za-z]*)\s*$')


def nearby(value: str, type_name: str = '', step: float = STEP) -> list[str]:
    """The values either side of a parameter's value ('50 mm' -> ['45 mm', '55 mm']); [] when it is not a plain number with a unit."""
    found = NUMBER.match(str(value or ''))
    if not found:
        return []
    number, unit = float(found[1]), found[2]
    if type_name == 'Integer' or (not unit and number == int(number) and type_name not in ('Real', 'Length', 'Angle')):
        whole = int(number)
        return [str(v) for v in (whole - 1, whole + 1) if v >= 1 or whole < 1]
    if number == 0:
        return []
    show = lambda v: f'{float(f"{v:.6g}"):g}' + (f' {unit}' if unit else '')
    return [show(number * (1 - step)), show(number * (1 + step))]


def measure(context) -> dict:
    """What the flex compares: builds, warnings, the counts that must not change and the sizes that may (mm, mm3)."""
    from mtstudio.harness import builtin, evaluators   # noqa: F401  (builtin registers the evaluators)
    out = {'builds': False, 'warnings': None}
    try:
        rows = evaluators.run('model.builds', context)
        values = {row['quantity']: row['value'] for row in rows}
        out['builds'], out['warnings'] = bool(values.get('builds')) and bool(values.get('solids')), values.get('warnings')
    except Exception as error:   # noqa: BLE001  (a model that does not build is a result, not a crash)
        out['error'] = f'{type(error).__name__}: {error}'[:200]
        return out
    if not out['builds']:
        return out
    for evaluator in sorted({name for name, _ in SAME + SIZES}):
        try:
            rows = evaluators.run(evaluator, context)
        except Exception as error:   # noqa: BLE001
            out['error'] = f'{evaluator}: {type(error).__name__}: {error}'[:200]
            continue
        for row in rows:
            if (evaluator, row['quantity']) in SAME:
                out[row['quantity']] = row['value']
            elif (evaluator, row['quantity']) in SIZES and isinstance(row['value'], (int, float)):
                out[row['quantity']] = round(row['value'] * (1e9 if row['quantity'] == 'volume' else 1e3), 3)
    out['lean'] = _lean(context)
    return out


def _lean(context) -> list | None:
    """How far the centre of the volume stands from the middle of the box, as a share of the box, along x, y and z. 0 on a side the model is
    even about: a size that changes and leaves it uneven there has left something behind (build_quality.py)."""
    try:
        from OCP.BRepGProp import BRepGProp
        from OCP.GProp import GProp_GProps
        from mtstudio.kernel.geometry_analysis import _box_of
        rows, boxes = [], []
        for _, shape in context.parts()[0]:
            props = GProp_GProps()
            BRepGProp.VolumeProperties_s(shape, props)
            centre = props.CentreOfMass()
            rows.append((props.Mass(), (centre.X(), centre.Y(), centre.Z())))
            boxes.append(_box_of(shape))
        total = sum(mass for mass, _ in rows)
        low, high = [min(box[i] for box in boxes) for i in range(3)], [max(box[i + 3] for box in boxes) for i in range(3)]
        return [round((sum(mass * at[i] for mass, at in rows) / total - (low[i] + high[i]) / 2) / (high[i] - low[i]), 5) for i in range(3)]
    except Exception:   # noqa: BLE001  (a surface has no volume to weigh)
        return None


def flex(draft, name: str, values: list | None = None, step: float = STEP, base: dict | None = None) -> dict:
    """Each value of parameter `name` tried on a copy of the draft and compared with the draft as it is. Raises ValueError for a
    parameter the model does not have, or one with no number to move. `base`: measure() of the draft, when several parameters are tried."""
    from mtstudio.harness.draft import Draft
    row = next((item for item in draft.parameters if item['name'] == name), None)
    if row is None:
        have = ', '.join(item['name'] for item in draft.parameters) or 'none'
        raise ValueError(f'The model has no parameter {name!r} (it has: {have}). A size typed into a step cannot be flexed: make it a '
                         'parameter first (parameter.add, then bind the step to inputs.<name>).')
    tried = [str(value) for value in values] if values else nearby(row.get('default'), row.get('type', ''), step)
    if not tried:
        raise ValueError(f'{name} = {row.get("default")!r} is not a number with a unit to move: give the values to try.')
    revision, base = draft.revision, base or measure(draft.context())
    rows = []
    for value in tried:
        trial = Draft(draft.root, draft.source_path, draft.source)
        try:
            trial.apply('parameter.set', {'values': {name: value}})
        except ValueError as error:   # outside the domain, or the compiler refuses it
            rows.append({'value': value, 'holds': False, 'refused': str(error)[:300], **({'limit': True} if LIMIT.search(str(error)) else {})})
            continue
        now = measure(trial.context())
        changed = [key for _, key in SAME if base.get(key) is not None and now.get(key) != base.get(key)]
        warned = isinstance(now.get('warnings'), int) and isinstance(base.get('warnings'), int) and now['warnings'] > base['warnings']
        holds = bool(now.get('builds')) and not changed and not warned
        note = ('it no longer builds' if not now.get('builds') else
                'changed ' + ', '.join(f'{key} {base.get(key)} -> {now.get(key)}' for key in changed) if changed else
                f'new build warnings ({base.get("warnings")} -> {now.get("warnings")})' if warned else 'same topology, sizes moved')
        rows.append({'value': value, 'holds': holds, 'note': note, **{key: now.get(key) for key in ('builds', 'lean', 'volume', 'size_x', 'size_y', 'size_z', *(k for _, k in SAME)) if key in now}})
    holds = bool(base.get('builds')) and all(item['holds'] for item in rows)
    advice = ('It holds: the model keeps its shape at nearby values.' if holds else
              'The model does not build as it is: fix that first.' if not base.get('builds') else
              'It breaks at a nearby value: find the sketch point or feature that a typed number places, and tie it to the parameter or to '
              'an edge (a dimension from a datum, a rule), then flex again.')
    return {'parameter': name, 'was': row.get('default'), 'before': base, 'tries': rows, 'holds': holds, 'advice': advice,
            'restored': draft.revision == revision}


def flex_source(root, source_path: str, source: str, name: str, values: list | None = None, step: float = STEP) -> dict:
    """flex on a model text (the Chat's open draft, a graded file): a Draft of it, flexed; nothing is written."""
    from mtstudio.harness.draft import Draft
    return flex(Draft(root, source_path, source), name, values, step)
