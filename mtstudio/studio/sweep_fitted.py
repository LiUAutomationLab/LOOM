"""The best variants of a sweep, a gallery or a comparison of configurations, checked with Fitted before one is named (2026-12-27).

A sweep measures Solid stress with Quick on every variant. This takes its rows as the designs of a small study (the goal picked, the Brief's limits)
and hands them to the check Optimise uses (optimization/fitted_check.py), so the words, the order and the labels are the same.
"""
from __future__ import annotations

import re
import threading
import time
from pathlib import Path

from mtstudio.optimization import fitted_check

OPERATORS = {'<=': '<=', '<': '<=', '>=': '>=', '>': '>=', '==': '='}
_jobs, _lock = {}, threading.Lock()


def _number(text):
    found = re.match(r'\s*(-?[\d.]+(?:[eE][-+]?\d+)?)', str(text))
    return float(found[1]) if found else None


def as_study(rows, limits, goal) -> tuple[dict, list]:
    """(study, designs) of the rows that built: [{variant, ok, mass, volume, measures: {id: {value}}}]. Row n is design n + 1."""
    names = sorted({name for row in rows for name in ((row.get('variant') or {}).get('values') or {})})
    plain = all(not (row.get('variant') or {}).get('configuration') and all(_number(((row.get('variant') or {}).get('values') or {}).get(name)) is not None for name in names) for row in rows if row.get('ok'))
    designs, constraints = [], []
    for limit in limits or []:
        given = {'response': limit['measure'], 'value': float(limit['limit'])}
        if limit['op'] == 'between':
            constraints += [{**given, 'op': '>='}, {'response': limit['measure'], 'op': '<=', 'value': float(limit['limit_high'])}]
        elif limit['op'] in OPERATORS:
            constraints.append({**given, 'op': OPERATORS[limit['op']], **({'tolerance': abs(float(limit.get('tolerance') or 0))} if limit['op'] == '==' else {})})
    goal = {'response': str((goal or {}).get('response') or 'mass'), 'goal': 'max' if (goal or {}).get('goal') == 'max' else 'min'}
    for n, row in enumerate(rows):
        if not row.get('ok'):
            continue
        outputs = {key: float(row[key]) for key in ('mass', 'volume') if isinstance(row.get(key), (int, float))}
        outputs.update({key: float(found['value']) for key, found in (row.get('measures') or {}).items() if isinstance(found.get('value'), (int, float))})
        if goal['response'] not in outputs:
            continue
        values = (row.get('variant') or {}).get('values') or {}
        inputs = {name: _number(values[name]) for name in names} if plain and names else {'variant': float(n)}
        designs.append(fitted_check.judged({'objectives': [goal], 'constraints': constraints}, {'id': n + 1, 'inputs': inputs}, outputs))
    variables = [{'name': name, 'kind': 'real', 'low': min(d['inputs'][name] for d in designs), 'high': max(d['inputs'][name] for d in designs)} for name in names] if plain and names and designs else \
        [{'name': 'variant', 'kind': 'choice', 'low': 0, 'high': len(rows)}]
    return {'variables': variables, 'objectives': [goal], 'constraints': constraints, 'derived': [], 'responses': []}, designs


def _builder(root, payload, rows):
    from mtstudio.studio import studio_commands as commands
    from mtstudio.studio.studio_library_workspace import evaluate_library_workspace

    def build(number):
        trial = commands.variant_source(root, payload['source'], rows[number - 1]['variant'])
        result = evaluate_library_workspace(root, {'source_path': payload['source_path'], 'source': trial, 'parameter_values': {}})
        meshes = result['wireframe'].get('meshes', [])
        if result.get('evaluation_error') or not meshes:
            raise ValueError('; '.join(result.get('warnings') or ['The variant does not build.'])[:300])
        return meshes
    return build


def prepare(root, payload) -> dict:
    """What a check needs and what it costs: {study, designs, names, start, build, count, most, minutes, least, long, coarse, missing}."""
    root, params = Path(root), payload.get('params') or {}
    rows = params.get('rows') or []
    if not 1 <= len(rows) <= 41:
        raise ValueError('Give between 1 and 41 variants.')
    chosen = fitted_check.options({'count': params.get('count'), 'most': params.get('most')})
    study, designs = as_study(rows, params.get('limits'), params.get('goal'))
    names = sorted({name for d in designs for name in d['outputs'] if fitted_check.quantity_of(name)} | {c['response'] for c in study['constraints'] if fitted_check.quantity_of(c['response'])})
    if not designs:
        raise ValueError('No variant built has the number the goal asks for.')
    if not names:
        raise ValueError('No variant has a number from Solid stress, so there is nothing to check with Fitted. Add a Solid stress measure to the sweep first.')
    now = next((n + 1 for n, row in enumerate(rows) if row.get('now') and any(d['id'] == n + 1 for d in designs)), None)
    build = _builder(root, payload, rows)
    first = now or designs[len(designs) // 2]['id']
    found = fitted_check.outlook(root, payload['source_path'], [('start', build(first))])
    out = {'study': study, 'designs': designs, 'names': names, 'start': now, 'build': build, **chosen, 'coarse': found['coarse'], 'missing': found.get('missing', '')}
    if found.get('minutes') is not None:
        times = min(chosen['count'] + bool(now), len(designs))
        out.update(minutes=found['minutes'] * times, least=found['least'] * times, long=found['minutes'] * times > 10)
    return out


def check(root, payload, ready=None, cancelled=lambda: False, update=None) -> dict:
    """Run the check to its end and give its answer; `update(found)` hears each step."""
    from mtstudio.language.mt_cancel import stopping_when
    ready = ready or prepare(root, payload)
    if ready['missing']:
        order = fitted_check.in_order(ready['study'], ready['designs'])
        return fitted_check.not_checked(ready['missing'], order[0]['id'] if order and order[0]['feasible'] else None)
    by_inputs = {repr(sorted(d['inputs'].items())): d['id'] for d in ready['designs']}

    def solve(inputs):
        with stopping_when(cancelled):
            return fitted_check.solve(root, payload['source_path'], ready['build'](by_inputs[repr(sorted(inputs.items()))]), ready['names'], long=True)
    work = fitted_check.Check(ready['study'], ready['designs'], solve, start=ready['start'], count=ready['count'], most=ready['most'], cancelled=cancelled, names=ready['names'],
                              update=lambda: update and update(work.result()))
    return work.run()


def command(root, payload) -> dict:
    """The page's side: {do: 'start' | 'status' | 'stop'}. `start` answers {ask} when the time is long or Quick cannot be trusted, until `long` says yes."""
    params = payload.get('params') or {}
    do = params.get('do')
    if do == 'start':
        ready = prepare(root, payload)
        about = {key: ready.get(key) for key in ('minutes', 'least', 'long', 'coarse', 'missing', 'count', 'most')}
        if ready.get('long') and not params.get('long'):
            return {'ask': about}
        with _lock:
            if any(job['state'] == 'running' for job in _jobs.values()):
                raise ValueError('A check with Fitted is already going. Stop it or wait for it to finish.')
            _jobs.clear()
            job = {'id': f'{time.time():.3f}', 'state': 'running', 'stop': threading.Event(), 'found': None, 'names': ready['names'], **{'about': about}}
            _jobs[job['id']] = job

        def work():
            try:
                job['found'] = check(root, payload, ready, job['stop'].is_set, lambda found: job.update(found=found))
            except Exception as error:   # noqa: BLE001
                job['found'] = fitted_check.not_checked(str(error))
            job['state'] = 'done'
        threading.Thread(target=work, daemon=True, name='sweep-fitted').start()
        return _shown(job)
    job = _jobs.get(str(params.get('id') or ''))
    if job is None:
        raise ValueError('That check with Fitted is no longer kept. Start it again.')
    if do == 'stop':
        job['stop'].set()
    return _shown(job)


def _shown(job) -> dict:
    from mtstudio.optimization.runner import _json_safe
    return _json_safe({'id': job['id'], 'state': job['state'], 'found': job['found'], 'names': job['names'], 'about': job['about']})
