"""Variants: the same task tried from up to three different angles, compared, and one chosen.

A design question rarely has one answer: a heavier, stiffer part and a lighter, more flexible one both meet the brief. Asking for variants runs the agent
once per angle (one after the other, on the same model: they share one background job, so only one works on the model at a time), each as its own proposal
linked by a `group`. Each variant costs a full agent run, so three is the most.

`compare` lines the variants up on what the Brief measures: every numeric requirement with a direction (at most / at least) gives a quantity to push down or
up, and the number of edit steps is a quantity to keep small. The variants no other variant beats on all of them (the existing Pareto code, with a
variant that breaks a must counted as infeasible) are marked as the trade-offs worth choosing between. Marking is advice: a person applies one, and applying
one sets the others aside (they were measured on the same base; two cannot both be right).
"""
from __future__ import annotations

from mtstudio.harness import runs

MAX_VARIANTS = 3
ANGLES = ('the lightest design that still meets every requirement: take material out wherever the requirements allow it',
          'the largest margin on every requirement: leave room, even if it costs mass or size',
          'the smallest change to the model: touch as little as you can and keep the structure as it is')
DOWN, UP = {'<=', '<'}, {'>=', '>'}


def angle_for(number: int) -> str:
    return ANGLES[(number - 1) % len(ANGLES)]


def group_of(root, project: str, group: str) -> list[dict]:
    """The runs of one group, in variant order."""
    found = []
    for row in runs.listing(root, project):
        if row.get('group') == group:
            found.append(runs.read(root, project, row['id']))
    return sorted(found, key=lambda run: run.get('variant') or 0)


def compare(root, project: str, group: str) -> dict | None:
    """The variants side by side, with the non-dominated ones marked. None when the group has fewer than two runs."""
    members = group_of(root, project, group)
    if len(members) < 2:
        return None
    from mtstudio.harness import brief as briefs
    from mtstudio.optimization import pareto
    requirements = {row['id']: row for row in briefs.read(root, project)['brief']['requirements']}
    directions = {rid: ('down' if row['op'] in DOWN else 'up') for rid, row in requirements.items() if row['op'] in DOWN | UP and row['status'] != 'waived'}
    from mtstudio.optimization.fitted_check import QUICK_ONLY
    solvers = {rid: ((requirements[rid].get('check') or {}).get('args') or {}).get('solver') for rid in directions if (requirements[rid].get('check') or {}).get('evaluator') == 'structure.solid'}
    by = {rid: 'Checked with Fitted' if solver == 'fitted' else QUICK_ONLY for rid, solver in solvers.items()}      # a kept check names its solver (evaluators.KEPT_BEFORE)
    rows = []
    for run in members:
        verdicts = {row['id']: row for row in (run.get('after') or run.get('before') or {}).get('verdicts', [])}
        rows.append({'id': run['id'], 'variant': run.get('variant') or 0, 'angle': run.get('angle') or '', 'status': run['status'], 'model': run.get('model'), 'summary': run.get('summary') or '',
                     'steps': len(run.get('script') or []), 'message': run.get('message') or '',
                     'values': {rid: {'value': verdicts[rid].get('value'), 'unit': verdicts[rid].get('unit') or '', 'verdict': verdicts[rid]['verdict']} for rid in directions if rid in verdicts},
                     'musts_failing': sum(1 for row in verdicts.values() if row.get('priority') == 'must' and row['verdict'] == 'fail'), 'pareto': False})
    comparable = [row for row in rows if row['status'] in {'proposed', 'merged'} and all(isinstance(row['values'].get(rid, {}).get('value'), (int, float)) for rid in directions)]
    if comparable:
        vectors = []
        for row in comparable:
            vector = [row['values'][rid]['value'] * (1 if way == 'down' else -1) for rid, way in directions.items()]   # everything as something to minimise
            vectors.append((vector + [float(row['steps'])], float(row['musts_failing'])))
        for index in pareto.non_dominated_sort(vectors)[0]:
            comparable[index]['pareto'] = True
    return {'group': group, 'variants': rows, 'quantities': [{'id': rid, 'title': requirements[rid]['title'], 'way': way, 'quantity': requirements[rid]['quantity'],
                           **({'stress_from': by[rid]} if rid in by else {})} for rid, way in directions.items()],
            'note': 'A variant is marked when no other beats it on every quantity above and on the number of edit steps. It is advice, not a decision.'
                    + (' Some stresses here are by Quick only, not checked: solve the variant you choose with Fitted before you rely on it.' if QUICK_ONLY in by.values() else '')}


def supersede(root, project: str, applied: dict, by: str) -> list[str]:
    """After one variant is applied, the others that are still waiting for review are set aside, with the reason. Returns their ids."""
    group = applied.get('group')
    if not group:
        return []
    done = []
    for run in group_of(root, project, group):
        if run['id'] == applied['id'] or run['status'] != 'proposed':
            continue
        runs.reject(root, project, run['id'], by, f'Superseded: variant {applied.get("variant") or "?"} ({applied["id"]}) was applied instead.')
        done.append(run['id'])
    return done
