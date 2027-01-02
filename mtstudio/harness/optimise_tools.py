"""Optimise for the agents (audit OPT-027, 2026-12-18): set up a study, check it, run it, follow it and read its best designs, as a person
does in the Optimise workspace. Nothing here changes the model: a run builds copies of it and keeps its designs with the model's project
(Studies/optimise). To use a design, an agent writes its values into the draft (draft_set_parameter) and hands the draft in (studio_submit).

    optimise.describe     what a model's study can vary and measure: parameters with their allowed ranges, configurations, responses with
                          their unit and cost per design (geometry, the model's outputs, the Studio's checks), the saved study and its runs
    optimise.setup        save a study for a model (checked; ranges outside the model's allowed values are refused)
    optimise.check        build the start design (and each range end) before a run: the time a design takes and the whole run's estimate
    optimise.start        start the saved study (one run at a time in a Studio); optimise.stop stops it, keeping what it made
    optimise.status       how a run is going (waits a little for progress when asked)
    optimise.results      the best designs, nearest the ideal first (weights allowed), with each limit's margin and the variables at a range end
    optimise.sensitivity  how much of each response's spread each variable causes (Sobol indices from a response surface)
"""
from __future__ import annotations

import math
import time

from mtstudio.harness.tools import Param, Tool, ToolContext, ToolError, model_path, register, result, source

TOOLS = ['optimise.describe', 'optimise.setup', 'optimise.check', 'optimise.start', 'optimise.status', 'optimise.results', 'optimise.stop',
         'optimise.sensitivity']
WAIT_MOST = 60


def _path(context: ToolContext, source_path) -> str:
    file = model_path(context, source_path)
    return file.relative_to(context.root.resolve()).as_posix()


def _manager():
    from mtstudio.optimization import manager
    return manager


def _describe(context: ToolContext, source_path):
    from mtstudio.optimization.mt_adapter import model_parameters
    path = _path(context, source_path)
    info = model_parameters(context.root, path)
    manager = _manager()
    study = manager.load_study(path, root=context.root)
    return result({'source_path': path,
                   'parameters': [{'id': p['id'], 'name': p['label'], 'unit': p['unit'], 'default': p['default'], 'kind': p['kind'],
                                   'allowed': [p['minimum'], p['maximum']] if p.get('declared') else None} for p in info['parameters']],
                   'configurations': info['configurations'],
                   'responses': [{'name': r['name'], 'unit': r['unit'], 'about': r['description'], 'seconds': r['seconds']} for r in info['responses']],
                   'outputs': 'Numbers the model hands out on an output port are responses too, named out_<port>.',
                   'checks': [{'name': r['name'], 'unit': r['unit'], 'about': r['label'], 'seconds': r['seconds']} for r in info['checks']],
                   'study': study, 'runs': manager.list_runs(path, root=context.root)[:5],
                   'next': 'optimise_setup(source_path=..., study={variables, objectives, constraints, doe, algorithm}); a variable is '
                           '{name, target: parameter id, low, high} in the parameter\'s own unit; limits may carry a unit ("unit": "mm").'},
                  [source('model', path)])


def _setup(context: ToolContext, source_path, study):
    if not isinstance(study, dict):
        raise ToolError('study is an object: {variables, objectives, constraints, doe, algorithm}.')
    path = _path(context, source_path)
    manager = _manager()
    try:
        clean = manager.save_study(path, {**study, 'model': path}, root=context.root)
    except (ValueError, KeyError, TypeError) as error:
        raise ToolError(f'The study is not right: {error}', hint='optimise_describe lists the parameters, their allowed ranges and the responses.') from None
    problems = manager.domain_problems(context.root, clean)
    return result({'study': clean, 'problems': problems, 'designs': clean['doe']['samples'] + clean['algorithm']['budget'],
                   'next': 'Fix the problems first.' if problems else 'optimise_check to see how long it takes, then optimise_start.'},
                  [source('model', path)])


def _check(context: ToolContext, source_path, ends=False):
    path = _path(context, source_path)
    manager = _manager()
    study = manager.load_study(path, root=context.root)
    if not study:
        raise ToolError(f'{path} has no study yet.', hint='optimise_setup first.')
    state = manager.check_study(context.root, {'path': path, 'study': study, 'ends': bool(ends)})
    end = time.monotonic() + (240 if ends else 120)
    while state['state'] == 'running' and time.monotonic() < end:
        if context.stop and context.stop():
            break
        time.sleep(0.5)
    reply = {key: state.get(key) for key in ('state', 'problems', 'seconds', 'designs', 'estimate_seconds', 'ends', 'error', 'fitted')}
    if reply.get('fitted') and any(row['kind'] == 'wall' for row in reply['fitted']['coarse']):
        reply['warning'] = 'The walls are too thin for the cubes of Quick: its numbers cannot be trusted. Tell the person, and offer study.fitted = {"mode": "every"} (every design with Fitted) with its expected time.'
    return result(reply, [source('model', path)])


def _start(context: ToolContext, source_path, long=False):
    path = _path(context, source_path)
    manager = _manager()
    study = manager.load_study(path, root=context.root)
    if not study:
        raise ToolError(f'{path} has no study yet.', hint='optimise_setup first.')
    try:
        started = manager.start(context.root, study, long=bool(long))
    except ValueError as error:
        raise ToolError(str(error), hint='Ask the person before a long run, then call again with long=true.' if 'Confirm it first' in str(error) else 'optimise_status shows the run that is going; optimise_stop stops it.') from None
    return result({**started, 'next': 'optimise_status(source_path=..., run=..., wait=30) to follow it.'}, [source('model', path)])


def _snapshot(context, path, run):
    manager = _manager()
    runs = manager.list_runs(path, root=context.root)
    if not runs:
        raise ToolError(f'{path} has no run yet.', hint='optimise_start first.')
    run = str(run or runs[0]['id'])
    try:
        return manager.run_status(context.root, run, path)
    except ValueError:
        raise ToolError(f'No run {run} for {path}.', hint='Runs: ' + ', '.join(r['id'] for r in runs[:5])) from None


def _status(context: ToolContext, source_path, run='', wait=0):
    path = _path(context, source_path)
    data = _snapshot(context, path, run)
    end = time.monotonic() + max(0, min(int(wait or 0), WAIT_MOST))
    count = data['count']
    while data['state'] in {'pending', 'running'} and time.monotonic() < end and not (context.stop and context.stop()):
        time.sleep(1.0)
        data = _snapshot(context, path, data['id'])
        if data['count'] > count + 4:
            break
    designs = data.get('designs') or []
    seconds = [d['seconds'] for d in designs if d.get('status') == 'ok' and not d.get('reused')]
    each = sorted(seconds)[len(seconds) // 2] if seconds else None
    left = (data['budget'] - data['count']) * each if each and data['state'] in {'pending', 'running'} else 0
    return result({'run': data['id'], 'state': data['state'], 'message': data.get('message', ''), 'made': data['count'], 'budget': data['budget'],
                   'built': sum(1 for d in designs if d.get('status') == 'ok'), 'feasible': sum(1 for d in designs if d.get('feasible')),
                   'seconds_per_design': each, 'seconds_left': round(left, 1), 'chosen': data.get('chosen', ''), 'phase': data.get('phase', 'search'), 'fitted': (data.get('fitted') or {}).get('message', ''), 'stale': data.get('stale', False),
                   'failed_examples': [d.get('error') for d in designs if d.get('status') != 'ok'][:3]},
                  [source('model', path)])


def _edge(study, design):
    flags = []
    for v in study['variables']:
        if v.get('kind') in {'choice'}:
            continue
        span = v['high'] - v['low']
        x = design['inputs'].get(v['name'])
        if x is not None and span > 0 and (x - v['low'] < 0.02 * span or v['high'] - x < 0.02 * span):
            flags.append(f"{v['name']} at its {'lower' if x - v['low'] < 0.02 * span else 'upper'} end: a wider range may do better")
    return flags


def _margins(study, design):
    from mtstudio.optimization.pareto import broken_by
    out = []
    for c in study.get('constraints') or []:
        got = design['outputs'].get(c['response'])
        if got is None:
            continue
        out.append({'limit': f"{c['response']} {c['op']} {c['value']:g}", 'value': got, 'broken_by': broken_by(c, got),
                    'margin': c['value'] - got if c['op'] == '<=' else got - c['value'] if c['op'] == '>=' else c.get('tolerance', 0) - abs(got - c['value'])})
    return out


def _results(context: ToolContext, source_path, run='', count=5, weights=None):
    from mtstudio.optimization.report import _best
    path = _path(context, source_path)
    data = _snapshot(context, path, run)
    study = dict(data['study'])
    if weights:
        if not isinstance(weights, dict):
            raise ToolError('weights is an object {response: weight}.')
        study['objectives'] = [{**o, 'weight': float(weights.get(o['response'], o.get('weight', 1.0)))} for o in study['objectives']]
    best = _best(data.get('designs') or [], study)
    from mtstudio.optimization import fitted_check
    found, stress = data.get('fitted') or {}, bool(fitted_check.solid_names(study))
    checked = {row['design']: row for row in found.get('rows') or []}
    if checked:      # what Fitted said of a design is what counts, in Fitted's order; those not checked come after, with their label
        by_id = {d['id']: d for d in data.get('designs') or []}
        first = [by_id[i] for i in found['order'] if i in by_id]
        best = first + [d for d in best if d['id'] not in {row['id'] for row in first}]
    rows = []
    for d in best[:max(1, min(int(count or 5), 20))]:
        own = checked.get(d['id'])
        solved = {**d, 'outputs': own['fitted'], 'feasible': own['feasible']} if own and own['status'] == 'ok' else d
        label = {} if not stress else {'stress_from': 'Checked with Fitted' if solved is not d or found.get('mode') == 'every' else fitted_check.QUICK_ONLY, 'winner': d['id'] == found.get('winner'),
                                       **({'quick': {n: own['quick'].get(n) for n in fitted_check.solid_names(study)}} if own and own.get('quick') else {}), **({'trust': own['flags']} if own and own.get('flags') else {})}
        d = solved
        rows.append({'design': d['id'], **label, 'values': {v['name']: (d.get('choices') or {}).get(v['name'], d['inputs'].get(v['name'])) for v in study['variables']},
                     'parameters': {v.get('target'): d['inputs'].get(v['name']) for v in study['variables'] if v.get('kind') != 'choice'},
                     'goals': {o['response']: d['outputs'].get(o['response']) for o in study['objectives']},
                     'feasible': bool(d.get('feasible')), 'limits': _margins(study, d), 'notes': _edge(study, d)})
    reply = {'run': data['id'], 'state': data['state'], 'best': rows, 'stale': data.get('stale', False),
             'units': 'Values are in each parameter\'s own unit; responses in SI (m, kg, m3) unless named otherwise.',
             'next': 'To use one: draft_set_parameter for each value of "parameters", then studio_submit. Check it builds first (draft_verify).'}
    if stress:
        reply['fitted'] = found.get('message') or 'No design of this run is checked with Fitted: do not name a winner. The best is by Quick only.'
        reply['winner'] = found.get('winner')
    if not rows:
        reply['note'] = 'No design built yet' if not data.get('designs') else 'No design meets every limit yet: loosen a limit or widen a range.'
    if data.get('stale'):
        reply['warning'] = 'The model changed since this run: rebuild a design before trusting its numbers (or run again).'
    return result(reply, [source('model', path)])


def _stop(context: ToolContext, source_path, run=''):
    path = _path(context, source_path)
    data = _snapshot(context, path, run)
    return result(_manager().cancel(data['id'], path, root=context.root), [source('model', path)])


def _sensitivity(context: ToolContext, source_path, run=''):
    path = _path(context, source_path)
    data = _snapshot(context, path, run)
    try:
        found = _manager().surrogate({'id': data['id'], 'path': path, 'indices': True}, root=context.root)
    except ValueError as error:
        raise ToolError(str(error), hint='A run needs a few more built designs than it has variables.') from None
    return result({'run': data['id'], 'indices': found['indices'], 'fit': {r: round(m['r2'], 3) for r, m in found['metrics'].items()},
                   'read': 'total near 0: the variable does not matter; total much larger than first: it matters through others.'},
                  [source('model', path)])


def register_all() -> None:
    model = Param('source_path', 'string', 'The model, relative to the library, such as User Library/Table/TableAssembly.mt')
    run = Param('run', 'string', 'The run id (default: the newest run of the model)', False, default='')
    register(Tool('optimise.describe', 'What a study can vary and measure', 'For a model: the parameters a study can vary (with their unit and the range the '
                  'model allows), its saved configurations (a choice variable picks one), the responses it can measure per design with their unit and cost '
                  '(geometry, the model\'s own outputs, and the Studio\'s checks such as flight distance, frame stress, tip margin), the saved study and its runs.',
                  (model,), _describe, returns='{parameters, configurations, responses, checks, study, runs}',
                  example='optimise_describe(source_path="User Library/Table/TableAssembly.mt")'))
    register(Tool('optimise.setup', 'Set up a study', 'Save the study of a model: design variables ({name, target: parameter id, low, high}, kind real or int; '
                  'kind set with values; kind choice with options, target configuration), objectives ({response, goal: min | max | target, value}), limits '
                  '({response, op: <= | >= | =, value, unit}), sampling {method, samples} and optimiser {method: auto | nsga2 | simplex | cmaes | slsqp | '
                  'surrogate | none, budget}. With a stress from Solid stress, fitted {mode: best | every | off, count, most} says which designs are checked with Fitted (usual: the best 3, at most 8). Ranges are in the parameter\'s own unit and must stay inside what the model allows.',
                  (model, Param('study', 'object', 'The study: {name, variables, objectives, constraints, doe, algorithm}')), _setup, access='propose',
                  returns='{study, problems, designs}',
                  example='optimise_setup(source_path="User Library/Table/TableAssembly.mt", study={"variables": [{"name": "top", "target": "geometry_top_thickness", '
                          '"low": 0.02, "high": 0.05}], "objectives": [{"response": "volume_m3", "goal": "min"}], "doe": {"method": "latin_hypercube", "samples": 12}, '
                          '"algorithm": {"method": "auto", "budget": 30}})'))
    register(Tool('optimise.check', 'Check a study before running it', 'Build the start design of the saved study (and, with ends, each variable at both ends of '
                  'its range): says whether it builds, how long a design takes and how long the whole run would take. Call it before optimise_start.',
                  (model, Param('ends', 'boolean', 'Also build each range end (slower)', False, default=False)), _check,
                  returns='{state, problems, seconds, designs, estimate_seconds, ends}', example='optimise_check(source_path="User Library/Table/TableAssembly.mt")'))
    register(Tool('optimise.start', 'Run the study', 'Start the saved study of a model in the background. One run at a time in a Studio. It builds copies of '
                  'the model: the model itself is not changed. With a stress among the goals or limits, the start and the best designs are solved with Fitted at the end and the winner is named from those. '
                  'Follow it with optimise_status.', (model, Param('long', 'boolean', 'The person agreed to a run expected to take more than about 10 minutes', False, default=False)), _start, access='propose', returns='{id, state}', example='optimise_start(source_path="User Library/Table/TableAssembly.mt")'))
    register(Tool('optimise.status', 'How a run is going', 'State, designs made of the budget, how many built and met every limit, time per design and time left. '
                  'With wait (seconds, up to 60) it waits for progress first.', (model, run, Param('wait', 'integer', 'Seconds to wait for progress', False, default=0)),
                  _status, returns='{run, state, made, budget, built, feasible, seconds_per_design, seconds_left}', example='optimise_status(source_path="User Library/Table/TableAssembly.mt", wait=30)'))
    register(Tool('optimise.results', 'The best designs of a run', 'The best designs nearest the ideal first: their values, goals, each limit with its margin, '
                  'and notes such as a variable at the end of its range (a wider range may do better). weights {response: number} make a goal count more.',
                  (model, run, Param('count', 'integer', 'How many designs (default 5)', False, default=5),
                   Param('weights', 'object', 'How much each goal counts, {response: weight}', False, default={})), _results,
                  returns='{run, best: [{design, values, parameters, goals, feasible, limits, notes}], next}', example='optimise_results(source_path="User Library/Table/TableAssembly.mt", count=5)'))
    register(Tool('optimise.stop', 'Stop a run', 'Stop the run (the design being built stops too). Every design it made is kept.', (model, run), _stop,
                  access='propose', returns='{id, state}', example='optimise_stop(source_path="User Library/Table/TableAssembly.mt")'))
    register(Tool('optimise.sensitivity', 'Which variables matter', 'From a response surface fitted to a run: for each response, how much of its spread each '
                  'variable causes alone (first) and with its interactions (total).', (model, run), _sensitivity, returns='{indices: {response: {variable: {first, total}}}, fit}', example='optimise_sensitivity(source_path="User Library/Table/TableAssembly.mt")'))


register_all()
