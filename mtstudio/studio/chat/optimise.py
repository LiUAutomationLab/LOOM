"""The chat's `propose_optimisation` skill: turn what a person asked for into an optimisation study that is valid for this model.

The language model fills a small structured request (which parameters to vary and how far, what to minimise or maximise, what
to keep within limits). This module checks every name and bound against the real model, fills the rest with sensible defaults and
returns either a study the Optimise workspace can run, or a precise list of problems together with the names that ARE valid, so
the model can correct itself and call again. Nothing is saved here: saving is a separate click in the chat.
"""
import math
import re

from mtstudio.optimization.mt_adapter import BASE_RESPONSES, model_parameters
from mtstudio.optimization.study import UNITS, normalise_study
from mtstudio.language.mt_names import mt_name

DEFAULT_EVALUATIONS = 100
MAX_EVALUATIONS = 2000
# how a study searches (OPT-028): the Chat may pick one; 'doe' is a sampling study only (the skill: "run the DOE first")
METHODS = {'auto': 'auto', 'doe': 'none', 'nsga2': 'nsga2', 'simplex': 'simplex', 'cmaes': 'cmaes', 'gradient': 'slsqp', 'surface': 'surrogate'}


def _key(text):
    return re.sub(r'[^a-z0-9]', '', str(text).lower())


def _identifier(label, taken):
    return mt_name(label, style='keep', prefix='x', taken=taken)


def _split_budget(evaluations, method='auto'):
    total = max(12, min(int(evaluations or DEFAULT_EVALUATIONS), MAX_EVALUATIONS))
    if method == 'none':
        return total, 0
    samples = max(8, min(40, round(total * 0.2)))
    return samples, max(1, total - samples)


def _bounds(row, parameter, notes):
    """Low and high for one variable: given, or a percentage around the default, or the model's own range narrowed to something useful."""
    default, minimum, maximum = parameter['default'], parameter['minimum'], parameter['maximum']
    low, high = row.get('low'), row.get('high')
    if low is None and high is None:
        percent = row.get('percent')
        if percent is not None:
            spread = abs(default) * float(percent) / 100.0 or float(percent) / 100.0
            low, high = default - spread, default + spread
        else:
            ratio = maximum / max(abs(minimum), 1e-12) if minimum > 0 else 0
            if ratio > 20 or (maximum - minimum) > 20 * abs(default):   # a huge declared range is no use as a search range
                low, high = default * 0.5, default * 1.5
                notes.append(f"{parameter['label']}: no range given, so it varies from half to one and a half times its default.")
            else:
                low, high = minimum, maximum
                notes.append(f"{parameter['label']}: no range given, so it uses the model's own range.")
    elif low is None or high is None:
        raise ValueError(f"{parameter['label']}: give both low and high, or a percent")
    low, high = float(low), float(high)
    if not (math.isfinite(low) and math.isfinite(high)):
        raise ValueError(f"{parameter['label']}: the range must be numbers")
    clipped = False
    if low < minimum:
        low, clipped = minimum, True
    if high > maximum:
        high, clipped = maximum, True
    if clipped:
        notes.append(f"{parameter['label']}: the range was cut to the model's allowed {minimum:g} to {maximum:g} {parameter['unit']}".rstrip() + '.')
    if parameter['kind'] == 'int':
        low, high = math.ceil(low), math.floor(high)
    return low, high


def propose(root, source_path, arguments):
    """Return {ok, study, problems, notes, valid, summary}. `valid` always lists the names the model really has."""
    info = model_parameters(root, source_path)
    by_name = {}
    for parameter in info['parameters']:
        by_name[_key(parameter['label'])] = parameter
        by_name[_key(parameter['id'])] = parameter
    derived = [{'name': str(d.get('name', '')), 'expression': str(d.get('expression', ''))} for d in arguments.get('derived') or []]
    checks = [row['name'] for row in info.get('checks') or []]
    response_names = [name for name, _ in BASE_RESPONSES] + [d['name'] for d in derived if d['name']] + checks
    valid = {'parameters': [{'name': p['label'], 'unit': p['unit'], 'default': p['default'], 'minimum': p['minimum'], 'maximum': p['maximum'],
                             'whole_numbers': p['kind'] == 'int'} for p in info['parameters']],
             'responses': [{'name': r['name'], 'description': r['description'], 'unit': r['unit']} for r in info['responses']],
             'checks': [{'name': r['name'], 'description': r['label'], 'unit': r['unit'], 'seconds': r['seconds']} for r in info.get('checks') or []][:40],
             'outputs': 'out_<port> for a number the model hands out on an output port',
             'units': [u for u in UNITS if u]}

    def known(response):   # a built-in, a calculated one, a check, or a number on an output port (out_<port>, read when the model builds)
        return response in response_names or bool(re.fullmatch(r'out_[A-Za-z0-9_]+', str(response or '')))
    problems, notes, variables, names = [], [], [], set()

    rows = arguments.get('variables') or []
    if not rows:
        problems.append('Choose at least one parameter to vary.')
    for row in rows:
        requested = row.get('parameter')
        parameter = by_name.get(_key(requested))
        if parameter is None:
            problems.append(f"'{requested}' is not a parameter of this model. Parameters you can vary: {', '.join(p['name'] for p in valid['parameters'])}.")
            continue
        if any(v['target'] == parameter['id'] for v in variables):
            problems.append(f"{parameter['label']} is listed twice.")
            continue
        try:
            low, high = _bounds(row, parameter, notes)
        except (ValueError, TypeError) as error:
            problems.append(str(error))
            continue
        if low >= high:
            problems.append(f"{parameter['label']}: the lower bound ({low:g}) must be below the upper bound ({high:g}).")
            continue
        name = _identifier(parameter['label'], names)
        names.add(name)
        variables.append({'name': name, 'target': parameter['id'], 'low': low, 'high': high, 'kind': parameter['kind'], 'baseline': min(max(parameter['default'], low), high)})

    objectives = []
    for row in arguments.get('objectives') or []:
        response = row.get('response')
        if not known(response):
            problems.append(f"'{response}' is not a response. Responses you can use: {', '.join(response_names[:30])}, or out_<port>.")
            continue
        objective = {'response': response, 'goal': row.get('goal', 'min')}
        if objective['goal'] == 'target':
            objective.update({'value': row.get('value'), **({'unit': row['unit'], 'entered': row.get('value')} if row.get('unit') else {})})
        objectives.append(objective)
    if not arguments.get('objectives'):
        problems.append('Choose at least one objective to minimise or maximise.')
    constraints = []
    for row in arguments.get('constraints') or []:
        response = row.get('response')
        if not known(response):
            problems.append(f"Constraint on '{response}': not a response. Responses you can use: {', '.join(response_names[:30])}, or out_<port>.")
            continue
        unit = str(row.get('unit') or '').strip()
        if unit and unit not in UNITS:
            problems.append(f"Constraint on '{response}': unknown unit {unit!r}. Units: {', '.join(u for u in UNITS if u)}.")
            continue
        constraint = {'response': response, 'op': row.get('op'), 'value': row.get('value')}
        if unit:   # "at most 65 mm" stays 65 mm; the study works in the response's SI unit (OPT-028, OPT-029)
            constraint.update(unit=unit, entered=row.get('value'))
        if row.get('op') == '=':
            constraint['tolerance'] = row.get('tolerance') or 0
        constraints.append(constraint)

    method = METHODS.get(str(arguments.get('method') or 'auto'), None)
    if method is None:
        problems.append(f"Unknown method {arguments.get('method')!r}. Methods: {', '.join(METHODS)}.")
        method = 'auto'
    samples, budget = _split_budget(arguments.get('evaluations'), method)
    study = None
    if not problems:
        try:
            study = normalise_study({'name': str(arguments.get('name') or 'Chat study')[:60], 'model': source_path, 'variables': variables, 'derived': derived,
                                     'objectives': objectives, 'constraints': constraints,
                                     'doe': {'method': 'latin_hypercube', 'samples': samples, 'seed': 1},
                                     'algorithm': {'method': method, 'budget': budget, 'population': min(20, max(4, samples)), 'seed': 1}})
        except (ValueError, TypeError, KeyError) as error:
            problems.append(str(error))
    return {'ok': study is not None, 'study': study, 'problems': problems, 'notes': notes, 'valid': valid,
            'summary': {'variables': len(variables), 'evaluations': samples + budget, 'sampling': samples, 'search': budget}}
