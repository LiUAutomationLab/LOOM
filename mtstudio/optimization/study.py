"""A study is the declarative definition of an optimisation problem (plain JSON)."""
import math

from mtstudio.optimization import doe as doe_methods, expressions

DOE_METHODS = {'random', 'latin_hypercube', 'halton', 'sobol', 'full_factorial', 'central_composite'}
ALGORITHMS = {'auto', 'nsga2', 'random_search', 'simplex', 'cmaes', 'slsqp', 'surrogate', 'none'}   # 'none' is a DOE-only study
MAX_DESIGNS = 5000   # DOE and optimiser together: Pareto ranking compares every pair of designs, so 20,000 would need about 1 GB (OPT-024)
MAX_PARALLEL = 4
KINDS = {'real', 'int', 'set', 'choice'}   # set: some numbers only (3, 4, 6 mm sheet); choice: named options (configurations) (OPT-031)
GOALS = {'min', 'max', 'target'}   # target: as close as possible to a value (OPT-032)
OPERATORS = {'<=', '>=', '='}      # '=': within a tolerance of the value
# A limit may be written in another unit than the response's SI unit (65 mm for a size in m) (OPT-029): unit -> (kind, factor to SI)
UNITS = {'m': ('length', 1.0), 'mm': ('length', 1e-3), 'cm': ('length', 1e-2), 'km': ('length', 1e3), 'in': ('length', 0.0254),
         'kg': ('mass', 1.0), 'g': ('mass', 1e-3), 't': ('mass', 1e3), 'lb': ('mass', 0.45359237),
         'm3': ('volume', 1.0), 'cm3': ('volume', 1e-6), 'mm3': ('volume', 1e-9), 'l': ('volume', 1e-3),
         'm2': ('area', 1.0), 'cm2': ('area', 1e-4), 'mm2': ('area', 1e-6),
         'kg m2': ('inertia', 1.0), 'g mm2': ('inertia', 1e-9),
         's': ('time', 1.0), 'min': ('time', 60.0), 'm/s': ('speed', 1.0), 'km/h': ('speed', 1 / 3.6),
         'N': ('force', 1.0), 'kN': ('force', 1e3), 'Pa': ('pressure', 1.0), 'kPa': ('pressure', 1e3), 'MPa': ('pressure', 1e6), 'GPa': ('pressure', 1e9),
         'deg': ('angle', 1.0), '°': ('angle', 1.0), '': ('number', 1.0)}


def in_si(value, unit):
    """A limit written in `unit`, in the response's SI unit."""
    unit = str(unit or '').strip()
    if unit not in UNITS:
        raise ValueError(f'Unknown unit {unit!r}; use one of ' + ', '.join(u for u in UNITS if u))
    return float(value) * UNITS[unit][1]


def unit_kind(unit):
    return UNITS.get(str(unit or '').strip(), (None, 1.0))[0]


def _limit(row, what):
    """(value in SI, extra keys to keep): a limit with a unit keeps what was written ('entered', 'unit') and works in SI."""
    if row.get('unit') not in (None, ''):
        entered = float(row['entered'] if row.get('entered') is not None else row['value'])
        return in_si(entered, row['unit']), {'entered': entered, 'unit': str(row['unit']).strip()}
    value = float(row['value'])
    if not math.isfinite(value):
        raise ValueError(f'{what} needs a finite number')
    return value, {}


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
        kind = row.get('kind', 'real')
        if kind not in KINDS:
            raise ValueError(f'Variable {name} kind must be one of ' + ', '.join(sorted(KINDS)))
        extra = {}
        if kind == 'set':
            values = sorted({float(v) for v in row.get('values') or []})
            if len(values) < 2 or not all(math.isfinite(v) for v in values):
                raise ValueError(f'Variable {name} needs at least two numbers to choose from')
            low, high, extra = values[0], values[-1], {'values': values}
        elif kind == 'choice':
            if row.get('target') not in (None, '', 'configuration'):
                raise ValueError(f'Variable {name}: a choice picks one of the configurations saved in the model (target "configuration")')
            options = [str(o).strip() for o in row.get('options') or [] if str(o).strip()]
            if len(options) < 2 or len(set(options)) != len(options):
                raise ValueError(f'Variable {name} needs at least two different options')
            low, high, extra = 0.0, float(len(options) - 1), {'options': options}
        else:
            low, high = float(row['low']), float(row['high'])
            if not (math.isfinite(low) and math.isfinite(high)) or low >= high:
                raise ValueError(f'Variable {name} needs finite bounds with low < high')
            if kind == 'int' and math.floor(high) - math.ceil(low) < 1:
                raise ValueError(f'Variable {name} has fewer than two whole numbers between {low:g} and {high:g}')
        base = row.get('baseline')
        if kind == 'choice' and isinstance(base, str):
            base = extra['options'].index(base) if base in extra['options'] else 0
        base = (low + high) / 2 if base is None else min(max(float(base), low), high)
        if kind == 'set':
            base = min(extra['values'], key=lambda v: abs(v - base))
        elif kind in {'int', 'choice'}:
            base = float(round(base))
        variables.append({'name': name, 'low': low, 'high': high, 'kind': kind, 'baseline': base, **extra,
                          **({'target': row['target']} if row.get('target') else {}),
                          **({'unit': str(row['unit'])} if row.get('unit') else {})})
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
        goal = row.get('goal', 'min')
        if goal not in GOALS:
            raise ValueError('Objective goal must be min, max or target')
        objective = {'response': _name(row.get('response'), 'Objective response'), 'goal': goal}
        if goal == 'target':
            value, extra = _limit(row, f"The target of {objective['response']}")
            objective.update(value=value, **extra)
        if row.get('weight') is not None:   # how much it counts when the Decision panel ranks the best designs (OPT-033)
            objective['weight'] = max(0.0, float(row['weight']))
        objectives.append(objective)
    if not objectives:
        raise ValueError('A study needs at least one objective')
    constraints = []
    for row in raw.get('constraints') or []:
        if row.get('op') not in OPERATORS:
            raise ValueError('Constraint operator must be <=, >= or =')
        response = _name(row.get('response'), 'Constraint response')
        value, extra = _limit(row, f'The limit on {response}')
        constraint = {'response': response, 'op': row['op'], 'value': value, **extra}
        if row['op'] == '=':
            tolerance = float(row.get('tolerance') or 0.0)
            if tolerance < 0 or not math.isfinite(tolerance):
                raise ValueError(f'The tolerance on {response} must be 0 or more')
            constraint['tolerance'] = tolerance * (UNITS[extra['unit']][1] if extra.get('unit') else 1.0)
        constraints.append(constraint)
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
    # Grid methods decide their own size. A study is made regular more than once on its way to a run, so the number asked for is kept: counting the
    # count again made a grid of 4 x 3 listed values into 3 x 3, and left some out unsaid (2026-12-27).
    if doe.get('asked') and doe['samples'] == doe_methods.count(doe['method'], int(doe['asked']), len(variables), variables):
        doe['samples'] = int(doe['asked'])
    asked, doe['samples'] = doe['samples'], doe_methods.count(doe['method'], doe['samples'], len(variables), variables)
    doe.pop('asked', None)
    if asked != doe['samples']:
        doe['asked'] = asked
    if doe['samples'] > MAX_DESIGNS:
        raise ValueError(f"This DOE would build {doe['samples']} designs; the most a run can make is {MAX_DESIGNS}. Use fewer variables or a sampling method")
    algorithm = {'method': 'nsga2', 'budget': 200, 'population': 20, 'seed': 1, **(raw.get('algorithm') or {})}
    if algorithm['method'] not in ALGORITHMS:
        raise ValueError(f'Algorithm must be one of {sorted(ALGORITHMS)}')
    for key in ('budget', 'population', 'seed'):
        algorithm[key] = int(algorithm[key])
    if algorithm['method'] == 'none':
        algorithm['budget'] = 0
    elif algorithm['population'] < 4 or algorithm['budget'] < 1:
        raise ValueError('Algorithm needs population >= 4 and budget >= 1')
    if doe['samples'] + algorithm['budget'] > MAX_DESIGNS:
        raise ValueError(f"The DOE and the optimiser would build {doe['samples'] + algorithm['budget']} designs; the most a run can make is {MAX_DESIGNS} "
                         '(the Pareto ranking compares every pair). Continue a run to go further')
    if algorithm['method'] in {'simplex', 'cmaes', 'slsqp'} and len(objectives) != 1:
        names = {'simplex': 'simplex', 'cmaes': 'CMA-ES', 'slsqp': 'gradient (SLSQP)'}
        raise ValueError(f"The {names[algorithm['method']]} optimiser handles one objective; use NSGA-II or Automatic for several")
    # when to stop besides the budget (OPT-042): after so many minutes, or after so many rounds that found nothing better
    for key, smallest in (('max_minutes', 0.005), ('patience', 1)):
        if algorithm.get(key) in (None, '', 0):
            algorithm.pop(key, None)
        else:
            algorithm[key] = float(algorithm[key]) if key == 'max_minutes' else int(algorithm[key])
            if algorithm[key] < smallest:
                raise ValueError(f'{key} must be at least {smallest}')
    algorithm['parallel'] = max(1, min(MAX_PARALLEL, int(algorithm.get('parallel') or 1)))   # designs built side by side (OPT-034)
    fixed = []   # parameters held at one value for every design ("How sure?" keeps the design's listed values): {name, target, value}
    for row in raw.get('fixed') or []:
        if not row.get('target'):
            raise ValueError('A fixed value needs the parameter it sets')
        value = row['value'] if row['target'] == 'configuration' else (row['value'] if isinstance(row['value'], int) else float(row['value']))
        fixed.append({'name': str(row.get('name') or row['target']), 'target': str(row['target']), 'value': value})
    out = {'name': str(raw.get('name') or 'Study'), 'model': raw.get('model'), 'variables': variables,
           'responses': responses, 'derived': derived, 'objectives': objectives, 'constraints': constraints,
           'doe': doe, 'algorithm': algorithm}
    if fixed:
        out['fixed'] = fixed
    if raw.get('fitted'):   # how the best designs are checked with Fitted before one is named (fitted_check.py); a run kept from before has none
        from mtstudio.optimization.fitted_check import options, solid_names
        if solid_names(out):
            out['fitted'] = options(raw['fitted'])
            if out['fitted']['mode'] == 'every':
                algorithm['parallel'] = 1      # one Fitted solve at a time: two at once make each other slow
    if raw.get('purpose'):
        out['purpose'] = str(raw['purpose'])
    if isinstance(raw.get('about'), dict):
        out['about'] = raw['about']
    return out
