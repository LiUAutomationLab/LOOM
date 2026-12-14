"""An objective for a run: improve one measurement without letting others get worse.

The Drawing workspace asked for the general form of a guard it already uses with a vision critic: "apply only if evaluator X improves and
Y does not regress", usable by every workspace and not tied to the brief's requirements. A run may carry one:

    {"improve": {"evaluator": "drawing.layout", "quantity": "score", "goal": "lower"},
     "hold":    [{"evaluator": "drawing.redraw", "quantity": "missing", "keep": "at_most", "tolerance": 0}]}

`goal` is `lower` or `higher`; `keep` is `at_most` (must not rise above where it was) or `at_least` (must not fall below). Both sides are
measured on the draft by the harness before and after, never taken from the agent. A measurement that cannot be made on either side is
reported as unknown and fails the run: an objective that cannot be checked is not met.
"""
from __future__ import annotations

from mtstudio.harness import evaluators

GOALS, KEEPS = ('lower', 'higher'), ('at_most', 'at_least')


def clean(objective) -> dict | None:
    if objective in (None, {}):
        return None
    if not isinstance(objective, dict) or not isinstance(objective.get('improve'), dict):
        raise ValueError('An objective names what to improve: {"improve": {"evaluator", "quantity", "goal"}}.')

    def target(row, label):
        if not isinstance(row, dict) or not isinstance(row.get('evaluator'), str) or not isinstance(row.get('quantity'), str):
            raise ValueError(f'{label} needs an evaluator and a quantity.')
        item = evaluators.get(row['evaluator'])   # an unknown evaluator is refused now, not discovered at the end of a run
        if row['quantity'] not in item.quantities():
            raise ValueError(f'{row["evaluator"]} does not report {row["quantity"]}.')
        args = row.get('args') if isinstance(row.get('args'), dict) else {}
        return {'evaluator': row['evaluator'], 'quantity': row['quantity'], 'args': args}
    improve = {**target(objective['improve'], 'The measurement to improve'), 'goal': objective['improve'].get('goal')}
    if improve['goal'] not in GOALS:
        raise ValueError('The goal is lower or higher.')
    hold = []
    for row in (objective.get('hold') or [])[:8]:
        item = {**target(row, 'A measurement to hold'), 'keep': row.get('keep')}
        if item['keep'] not in KEEPS:
            raise ValueError('keep is at_most or at_least.')
        tolerance = row.get('tolerance', 0)
        if isinstance(tolerance, bool) or not isinstance(tolerance, (int, float)) or tolerance < 0:
            raise ValueError('tolerance is a number of zero or more.')
        hold.append({**item, 'tolerance': float(tolerance)})
    return {'improve': improve, 'hold': hold}


def measure(row: dict, context) -> float | None:
    for result in evaluators.run(row['evaluator'], context, row.get('args') or {}):
        if result['quantity'] == row['quantity']:
            value = result.get('value')
            return float(value) if result.get('status') == 'ok' and isinstance(value, (int, float)) and not isinstance(value, bool) else None
    return None


def snapshot(objective: dict, context) -> dict:
    return {'improve': measure(objective['improve'], context), 'hold': [measure(row, context) for row in objective['hold']]}


def check(objective: dict, before: dict, after: dict) -> list[dict]:
    """Guard rows for a run: did the improve target move the right way, and did every held measurement stay put."""
    rows, target = [], objective['improve']
    name = f'{target["evaluator"]}.{target["quantity"]}'
    if before['improve'] is None or after['improve'] is None:
        rows.append({'level': 'fail', 'code': 'objective-unknown', 'message': f'{name} could not be measured, so the objective cannot be checked.'})
    elif (after['improve'] < before['improve']) if target['goal'] == 'lower' else (after['improve'] > before['improve']):
        rows.append({'level': 'info', 'code': 'objective-improved', 'message': f'{name} went from {before["improve"]:.6g} to {after["improve"]:.6g}.'})
    else:
        rows.append({'level': 'fail', 'code': 'objective-not-met', 'message': f'{name} was {before["improve"]:.6g} and is {after["improve"]:.6g}: it did not get {target["goal"]}.'})
    for row, was, now in zip(objective['hold'], before['hold'], after['hold']):
        label = f'{row["evaluator"]}.{row["quantity"]}'
        if was is None or now is None:
            rows.append({'level': 'fail', 'code': 'hold-unknown', 'message': f'{label} could not be measured on both sides, so it cannot be shown to hold.'})
        elif (now > was + row['tolerance']) if row['keep'] == 'at_most' else (now < was - row['tolerance']):
            rows.append({'level': 'fail', 'code': 'hold-regressed', 'message': f'{label} was {was:.6g} and is {now:.6g}: it must stay {row["keep"].replace("_", " ")} where it was.'})
    return rows
