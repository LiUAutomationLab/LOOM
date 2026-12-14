"""Optimisers. Each takes a ``Evaluator`` (see runner) and spends its evaluation budget.

``nsga2`` handles one or many objectives with constraint-dominance, seeded from the DOE
designs the way a modeFRONTIER scheduler is fed by its DOE node. ``simplex`` (Nelder-Mead) is the
quick local search for one objective. ``surrogate`` fits response surfaces to the designs so far,
searches them with NSGA-II and spends real evaluations only on the most promising points.
``random_search`` is the baseline to beat; ``none`` stops after the DOE.
"""
import math

import numpy as np

from mtstudio.optimization import doe
from mtstudio.optimization.pareto import crowding_distance, non_dominated_sort


def _bounds(study):
    v = study['variables']
    return np.array([r['low'] for r in v]), np.array([r['high'] for r in v])


def _point(study, vector):
    point = {}
    for value, v in zip(vector, study['variables']):
        value = min(max(float(value), v['low']), v['high'])
        point[v['name']] = float(round(value)) if v['kind'] == 'int' else value
    return point


def _vector(study, point):
    return np.array([point[v['name']] for v in study['variables']], dtype=float)


def _sbx(rng, a, b, low, high, eta=15.0, probability=0.9):
    c1, c2 = a.copy(), b.copy()
    if rng.random() > probability:
        return c1, c2
    for i in range(len(a)):
        if rng.random() > 0.5 or abs(a[i] - b[i]) < 1e-14:
            continue
        x1, x2 = min(a[i], b[i]), max(a[i], b[i])
        u = rng.random()
        beta = 1.0 + 2.0 * (x1 - low[i]) / (x2 - x1)
        alpha = 2.0 - beta ** -(eta + 1.0)
        bq = (u * alpha) ** (1.0 / (eta + 1.0)) if u <= 1.0 / alpha else (1.0 / (2.0 - u * alpha)) ** (1.0 / (eta + 1.0))
        c1[i] = 0.5 * ((x1 + x2) - bq * (x2 - x1))
        beta = 1.0 + 2.0 * (high[i] - x2) / (x2 - x1)
        alpha = 2.0 - beta ** -(eta + 1.0)
        bq = (u * alpha) ** (1.0 / (eta + 1.0)) if u <= 1.0 / alpha else (1.0 / (2.0 - u * alpha)) ** (1.0 / (eta + 1.0))
        c2[i] = 0.5 * ((x1 + x2) + bq * (x2 - x1))
    return np.clip(c1, low, high), np.clip(c2, low, high)


def _mutate(rng, x, low, high, eta=20.0):
    x = x.copy()
    pm = 1.0 / len(x)
    for i in range(len(x)):
        if rng.random() > pm:
            continue
        span = high[i] - low[i]
        delta1, delta2 = (x[i] - low[i]) / span, (high[i] - x[i]) / span
        u = rng.random()
        power = 1.0 / (eta + 1.0)
        if u < 0.5:
            dq = (2 * u + (1 - 2 * u) * (1 - delta1) ** (eta + 1)) ** power - 1
        else:
            dq = 1 - (2 * (1 - u) + 2 * (u - 0.5) * (1 - delta2) ** (eta + 1)) ** power
        x[i] = x[i] + dq * span
    return np.clip(x, low, high)


def _key(design):
    return (design['objectives'], design['violation'])


def _usable(design):
    return design['status'] == 'ok' and all(math.isfinite(x) for x in design['objectives'])


def _rank_and_crowd(designs):
    """Return (rank, crowding) per design; unusable designs sort last."""
    rank = [math.inf] * len(designs)
    crowd = [0.0] * len(designs)
    usable = [i for i, d in enumerate(designs) if _usable(d)]
    if usable:
        fronts = non_dominated_sort([_key(designs[i]) for i in usable])
        for r, front in enumerate(fronts):
            members = [usable[k] for k in front]
            cd = crowding_distance([designs[i]['objectives'] for i in members])
            for i, c in zip(members, cd):
                rank[i], crowd[i] = r, float(c)
    return rank, crowd


def _select(designs, count):
    """Environmental selection: fill by front, break the last front by crowding distance."""
    rank, crowd = _rank_and_crowd(designs)
    order = sorted(range(len(designs)), key=lambda i: (rank[i], -crowd[i]))
    return [designs[i] for i in order[:count]]


def nsga2(study, evaluator, seeds):
    config = study['algorithm']
    rng = np.random.default_rng(config['seed'])
    low, high = _bounds(study)
    size = config['population']
    population = [d for d in seeds if _usable(d)]
    if len(population) < size:   # top up with space-filling points so the first generation is full
        extra = doe.scale(doe.unit_samples('latin_hypercube', size - len(population), len(low), config['seed'] + 7), study['variables'])
        population += [d for d in evaluator.evaluate_many(extra, 'optimiser', generation=0) if _usable(d)]
    population = _select(population, size)
    generation = 0
    while evaluator.remaining() > 0 and not evaluator.cancelled() and len(population) >= 2:
        generation += 1
        rank, crowd = _rank_and_crowd(population)

        def tournament():
            i, j = rng.integers(len(population), size=2)
            return population[i] if (rank[i], -crowd[i]) <= (rank[j], -crowd[j]) else population[j]

        children = []
        while len(children) < min(size, evaluator.remaining()):
            a, b = _vector(study, tournament()['inputs']), _vector(study, tournament()['inputs'])
            for child in _sbx(rng, a, b, low, high):
                children.append(_point(study, _mutate(rng, child, low, high)))
        children = children[:evaluator.remaining()]
        offspring = evaluator.evaluate_many(children, 'optimiser', generation=generation)
        population = _select(population + [d for d in offspring if _usable(d)], size)


def random_search(study, evaluator, seeds):
    rng = np.random.default_rng(study['algorithm']['seed'])
    generation = 0
    while evaluator.remaining() > 0 and not evaluator.cancelled():
        generation += 1
        count = min(study['algorithm']['population'], evaluator.remaining())
        points = doe.scale(rng.random((count, len(study['variables']))), study['variables'])
        evaluator.evaluate_many(points, 'optimiser', generation=generation)


def _score(design):
    """One-objective order: feasible first, then the objective; failed designs last."""
    return (design['violation'], design['objectives'][0]) if _usable(design) else (math.inf, math.inf)


def simplex(study, evaluator, seeds):
    """Nelder-Mead from the best DOE design. Bounds are kept by clipping; constraints by ranking feasible designs first."""
    low, high = _bounds(study)
    span, size = high - low, len(low)

    def ask(vector, generation):
        if evaluator.remaining() <= 0 or evaluator.cancelled():
            return None
        done = evaluator.evaluate_many([_point(study, vector)], 'optimiser', generation=generation)
        return (_score(done[0]), _vector(study, done[0]['inputs'])) if done else None

    usable = sorted((d for d in seeds if _usable(d)), key=_score)
    start = _vector(study, usable[0]['inputs']) if usable else (low + high) / 2
    points = [(_score(usable[0]), start)] if usable else [ask(start, 0)]
    for i in range(size):   # the first simplex: a tenth of the range along each variable, turned inwards at a bound
        step = np.zeros(size)
        step[i] = 0.1 * span[i] if start[i] + 0.1 * span[i] <= high[i] else -0.1 * span[i]
        points.append(ask(start + step, 0))
    if any(p is None for p in points):
        return
    generation = 0
    while evaluator.remaining() > 0 and not evaluator.cancelled():
        generation += 1
        points.sort(key=lambda p: p[0])
        if max(np.max(np.abs(p[1] - points[0][1]) / span) for p in points[1:]) < 1e-6:
            return   # converged: the simplex has collapsed onto one design
        centre = np.mean([p[1] for p in points[:-1]], axis=0)
        worst = points[-1]
        reflected = ask(centre + (centre - worst[1]), generation)
        if reflected is None:
            return
        if reflected[0] < points[0][0]:
            expanded = ask(centre + 2.0 * (centre - worst[1]), generation)
            points[-1] = expanded if expanded is not None and expanded[0] < reflected[0] else reflected
        elif reflected[0] < points[-2][0]:
            points[-1] = reflected
        else:
            inner = worst if worst[0] <= reflected[0] else reflected
            contracted = ask(centre + 0.5 * (inner[1] - centre), generation)
            if contracted is None:
                return
            if contracted[0] < inner[0]:
                points[-1] = contracted
            else:   # shrink everything towards the best design
                shrunk = [ask(points[0][1] + 0.5 * (p[1] - points[0][1]), generation) for p in points[1:]]
                if any(p is None for p in shrunk):
                    return
                points = [points[0]] + shrunk


def surrogate_assisted(study, evaluator, seeds):
    """Search fitted response surfaces, then verify the most promising designs on the real model, and repeat."""
    from mtstudio.optimization import surrogate as sg
    from mtstudio.optimization.pareto import rank_designs
    from mtstudio.optimization.runner import Evaluator
    config = study['algorithm']
    low, high = _bounds(study)
    names = [v['name'] for v in study['variables']]
    batch = max(2, config['population'] // 4)
    generation = 0
    while evaluator.remaining() > 0 and not evaluator.cancelled():
        generation += 1
        count = min(batch, evaluator.remaining())
        known = [d for d in evaluator.designs if d['status'] == 'ok']
        explore = doe.scale(doe.unit_samples('latin_hypercube', count, len(low), config['seed'] + 101 * generation), study['variables'])
        try:
            model = sg.fit(study, known)
        except ValueError:   # too few good designs to fit anything yet: sample some more
            evaluator.evaluate_many(explore, 'optimiser', generation=generation)
            continue
        constant = {r: known[0]['outputs'].get(r) for r in study['responses'] if r not in model.models}

        def predicted(inputs):
            out = {r: v[0] for r, v in model.predict([[inputs[n] for n in names]]).items()}
            return {**constant, **out}

        inner_study = {**study, 'derived': [], 'algorithm': {'method': 'nsga2', 'budget': 1200, 'population': 40, 'seed': config['seed'] + generation}}
        inner = Evaluator(inner_study, predicted, 1240)
        start = doe.scale(doe.unit_samples('latin_hypercube', 40, len(low), config['seed'] + generation), study['variables'])
        nsga2(inner_study, inner, inner.evaluate_many(start, 'doe'))
        rank_designs(inner.designs)
        ranked = sorted((d for d in inner.designs if _usable(d)), key=lambda d: (d['pareto_rank'], d['violation'], d['objectives'][0]))
        front = [d for d in ranked if d['pareto_rank'] == 0] or ranked
        if len(study['objectives']) > 1 and len(front) > count:   # spread the picks along the predicted front
            front = [front[round(k * (len(front) - 1) / max(count - 1, 1))] for k in range(count)]
        tried = [(_vector(study, d['inputs']) - low) / (high - low) for d in evaluator.designs]
        picks = []
        for d in front + ranked:
            unit = (_vector(study, d['inputs']) - low) / (high - low)
            if len(picks) < count and all(np.max(np.abs(unit - t)) > 1e-3 for t in tried):   # never rebuild a design already tried
                picks.append(d['inputs'])
                tried.append(unit)
        picks += explore[:count - len(picks)]   # the surface has nothing new to offer: explore instead
        evaluator.evaluate_many(picks, 'optimiser', generation=generation)


def doe_only(study, evaluator, seeds):
    """A DOE study: the sampling is the whole run."""


ALGORITHMS = {'nsga2': nsga2, 'random_search': random_search, 'simplex': simplex, 'surrogate': surrogate_assisted, 'none': doe_only}
