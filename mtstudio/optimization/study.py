"""A study is the declarative definition of an optimisation problem (plain JSON)."""
import math

from mtstudio.optimization import doe as doe_methods, expressions

DOE_METHODS = {'random', 'latin_hypercube', 'halton', 'sobol', 'full_factorial', 'central_composite'}
ALGORITHMS = {'nsga2', 'random_search', 'simplex', 'surrogate', 'none'}   # 'none' is a DOE-only study
MAX_DESIGNS = 20000
GOALS = {'min', 'max'}
OPERATORS = {'<=', '>='}


def _name(value, what):
    text = str(value or '').strip()
    if not text or not text.replace('_', '').isalnum() or text[0].isdigit():
        raise ValueError(f'{what} must be a plain identifier, got {value!r}')
    return text


def normalise_study(raw):
    """Validate a study dict and return a clean copy with defaults filled in."""
    raw = raw or {}
    variables, seen = [], set()
    for row in raw.get('variables') or []:
        name = _name(row.get('name'), 'Variable name')
        if name in seen:
            raise ValueError(f'Duplicate name {name}')
        seen.add(name)
        low, high = float(row['low']), float(row['high'])
        if not (math.isfinite(low) and math.isfinite(high)) or low >= high:
            raise ValueError(f'Variable {name} needs finite bounds with low < high')
        kind = row.get('kind', 'real')
        if kind not in {'real', 'int'}:
            raise ValueError(f'Variable {name} kind must be real or int')
        base = row.get('baseline')
        base = (low + high) / 2 if base is None else min(max(float(base), low), high)
        variables.append({'name': name, 'low': low, 'high': high, 'kind': kind, 'baseline': base,
                          **({'target': row['target']} if row.get('target') else {})})
    if not variables:
        raise ValueError('A study needs at least one design variable')
    responses = [_name(r if isinstance(r, str) else r.get('name'), 'Response name') for r in raw.get('responses') or []]
    derived = []
    for row in raw.get('derived') or []:
        name = _name(row.get('name'), 'Derived response name')
        if name in seen or any(d['name'] == name for d in derived):
            raise ValueError(f'Duplicate name {name}')
        expressions.parse(row.get('expression'))
        derived.append({'name': name, 'expression': str(row['expression'])})
        responses.append(name)
    objectives = []
    for row in raw.get('objectives') or []:
        if row.get('goal', 'min') not in GOALS:
            raise ValueError('Objective goal must be min or max')
        objectives.append({'response': _name(row.get('response'), 'Objective response'), 'goal': row.get('goal', 'min')})
    if not objectives:
        raise ValueError('A study needs at least one objective')
    constraints = []
    for row in raw.get('constraints') or []:
        if row.get('op') not in OPERATORS:
            raise ValueError('Constraint operator must be <= or >=')
        constraints.append({'response': _name(row.get('response'), 'Constraint response'), 'op': row['op'], 'value': float(row['value'])})
    for use in objectives + constraints:
        if use['response'] not in responses:
            responses.append(use['response'])
    doe = {'method': 'latin_hypercube', 'samples': 20, 'seed': 1, **(raw.get('doe') or {})}
    if doe['method'] not in DOE_METHODS:
        raise ValueError(f'DOE method must be one of {sorted(DOE_METHODS)}')
    doe['samples'] = int(doe['samples'])
    doe['seed'] = int(doe['seed'])
    if doe['samples'] < 1:
        raise ValueError('DOE needs at least one sample')
    if doe['method'] == 'sobol' and len(variables) > doe_methods.SOBOL_MAX_DIMENSIONS:
        raise ValueError(f'The Sobol sequence supports up to {doe_methods.SOBOL_MAX_DIMENSIONS} variables; use Halton or Latin hypercube')
    doe['samples'] = doe_methods.count(doe['method'], doe['samples'], len(variables))   # grid methods decide their own size
    if doe['samples'] > MAX_DESIGNS:
        raise ValueError(f"This DOE would build {doe['samples']} designs; use fewer variables or a sampling method")
    algorithm = {'method': 'nsga2', 'budget': 200, 'population': 20, 'seed': 1, **(raw.get('algorithm') or {})}
    if algorithm['method'] not in ALGORITHMS:
        raise ValueError(f'Algorithm must be one of {sorted(ALGORITHMS)}')
    for key in ('budget', 'population', 'seed'):
        algorithm[key] = int(algorithm[key])
    if algorithm['method'] == 'none':
        algorithm['budget'] = 0
    elif algorithm['population'] < 4 or algorithm['budget'] < 1:
        raise ValueError('Algorithm needs population >= 4 and budget >= 1')
    if algorithm['method'] == 'simplex' and len(objectives) != 1:
        raise ValueError('The simplex optimiser handles one objective; use NSGA-II for several')
    return {'name': str(raw.get('name') or 'Study'), 'model': raw.get('model'), 'variables': variables,
            'responses': responses, 'derived': derived, 'objectives': objectives, 'constraints': constraints,
            'doe': doe, 'algorithm': algorithm}
