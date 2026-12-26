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
    """A vector as a design: inside the bounds, whole numbers rounded, a set snapped to its nearest value, a choice to its nearest option."""
    point = {}
    for value, v in zip(vector, study['variables']):
        value = min(max(float(value), v['low']), v['high'])
        if v['kind'] == 'set':
            value = min(v['values'], key=lambda allowed: abs(allowed - value))
        elif v['kind'] in {'int', 'choice'}:
            value = float(round(value))
        point[v['name']] = value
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


def _reference_points(objectives, count):
    """Das-Dennis points on the unit simplex, about `count` of them (NSGA-III)."""
    divisions = 1
    while math.comb(divisions + objectives, objectives - 1) <= count:
        divisions += 1
    divisions = max(1, divisions - 1)
    points = []
    for cut in __import__('itertools').combinations(range(divisions + objectives - 1), objectives - 1):
        edges = [-1, *cut, divisions + objectives - 1]
        points.append([(edges[i + 1] - edges[i] - 1) / divisions for i in range(objectives)])
    return np.array(points)


def _niche_pick(chosen, last, count, designs):
    """NSGA-III: fill the last places from the last front by the reference directions that have the fewest designs, so a front of three or
    more goals stays spread (crowding distance stops working there) (OPT-038)."""
    every = chosen + last
    f = np.array([designs[i]['objectives'] for i in every], dtype=float)
    ideal = f.min(axis=0)
    span = np.where(f.max(axis=0) - ideal > 1e-12, f.max(axis=0) - ideal, 1.0)
    unit = (f - ideal) / span
    refs = _reference_points(f.shape[1], max(count, 4))
    norms = np.linalg.norm(refs, axis=1)
    directions = refs / np.where(norms > 0, norms, 1.0)[:, None]
    along = unit @ directions.T
    distance = np.sqrt(np.maximum((unit ** 2).sum(axis=1)[:, None] - along ** 2, 0.0))
    niche, gap = distance.argmin(axis=1), distance.min(axis=1)
    counts = np.zeros(len(refs), dtype=int)
    for k in range(len(chosen)):
        counts[niche[k]] += 1
    open_rows = list(range(len(chosen), len(every)))
    picked = []
    while len(picked) < count - len(chosen) and open_rows:
        wanted = [r for r in range(len(refs)) if any(niche[k] == r for k in open_rows)]
        target = min(wanted, key=lambda r: counts[r])
        members = [k for k in open_rows if niche[k] == target]
        k = min(members, key=lambda k: gap[k]) if counts[target] == 0 else members[0]
        picked.append(every[k])
        open_rows.remove(k)
        counts[target] += 1
    return picked


def _select(designs, count):
    """Environmental selection: fill by front, break the last front by crowding distance (or, for three goals or more, by reference
    directions as NSGA-III does)."""
    rank, crowd = _rank_and_crowd(designs)
    order = sorted(range(len(designs)), key=lambda i: (rank[i], -crowd[i]))
    objectives = len(designs[0]['objectives']) if designs else 0
    if objectives >= 3 and len(designs) > count:
        cut = rank[order[count - 1]]
        chosen = [i for i in order if rank[i] < cut]
        last = [i for i in order if rank[i] == cut and math.isfinite(cut)]
        if last and len(chosen) < count:
            return [designs[i] for i in chosen + _niche_pick(chosen, last, count, designs)]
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

        if len(study['objectives']) == 1:   # one goal: build where the expected improvement is largest (the surface's doubt counts too)
            picks = _expected_improvement(study, evaluator, known, count, config['seed'] + generation)
            if picks:
                evaluator.evaluate_many(picks + explore[:count - len(picks)], 'optimiser', generation=generation)
                continue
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


def _expected_improvement(study, evaluator, known, count, seed):
    """Up to `count` new designs where a Gaussian process of the goal expects the most improvement on the best feasible design so far,
    times the chance that each limit holds. Empty when the goal cannot be fitted."""
    from scipy.stats import norm
    from mtstudio.optimization import surrogate as sg
    objective = study['objectives'][0]
    wanted = {objective['response'], *(c['response'] for c in study['constraints'])}
    try:
        model = sg.fit({**study, 'responses': [r for r in study['responses'] if r in wanted]}, known, 'gp')
    except ValueError:
        return []
    if objective['response'] not in model.models:
        return []
    low, high = _bounds(study)
    rng = np.random.default_rng(seed)
    rows = (low + rng.random((2000, len(low))) * (high - low)).tolist()
    mean, spread = np.array(model.predict(rows)[objective['response']]), np.array(model.uncertainty(rows)[objective['response']])
    sign = -1.0 if objective['goal'] == 'max' else 1.0
    if objective['goal'] == 'target':
        mean, sign = np.abs(mean - objective['value']), 1.0
    feasible = [d for d in known if d.get('feasible')] or known
    best = min(d['objectives'][0] for d in feasible)
    gain = best - sign * mean
    z = gain / np.maximum(spread, 1e-12)
    score = gain * norm.cdf(z) + spread * norm.pdf(z)
    for c in study['constraints']:
        if c['response'] in model.models and c['op'] != '=':
            m, sd = np.array(model.predict(rows)[c['response']]), np.maximum(np.array(model.uncertainty(rows)[c['response']]), 1e-12)
            score = score * (norm.cdf((c['value'] - m) / sd) if c['op'] == '<=' else norm.cdf((m - c['value']) / sd))
    tried = [(_vector(study, d['inputs']) - low) / (high - low) for d in evaluator.designs]
    picks = []
    for i in np.argsort(-score):
        point = _point(study, rows[i])
        unit = (_vector(study, point) - low) / (high - low)
        if all(np.max(np.abs(unit - t)) > 1e-3 for t in tried):
            picks.append(point)
            tried.append(unit)
        if len(picks) >= count:
            break
    return picks


def doe_only(study, evaluator, seeds):
    """A DOE study: the sampling is the whole run."""


def cmaes(study, evaluator, seeds):
    """CMA-ES for one objective: a cloud of designs that learns which directions pay and how far to step. Constraints rank feasible designs
    first, as the simplex does. Works in the unit cube so variables of any size are alike."""
    low, high = _bounds(study)
    n = len(low)
    span = high - low
    rng = np.random.default_rng(study['algorithm']['seed'])
    usable = sorted((d for d in seeds if _usable(d)), key=_score)
    mean = (_vector(study, usable[0]['inputs']) - low) / span if usable else np.full(n, 0.5)
    sigma = 0.3
    lam = max(4, min(study['algorithm']['population'], 4 + int(3 * math.log(n))))
    mu = lam // 2
    weights = np.log(mu + 0.5) - np.log(np.arange(1, mu + 1))
    weights /= weights.sum()
    mueff = 1.0 / (weights ** 2).sum()
    cc, cs = (4 + mueff / n) / (n + 4 + 2 * mueff / n), (mueff + 2) / (n + mueff + 5)
    c1 = 2 / ((n + 1.3) ** 2 + mueff)
    cmu = min(1 - c1, 2 * (mueff - 2 + 1 / mueff) / ((n + 2) ** 2 + mueff))
    damps = 1 + 2 * max(0.0, math.sqrt((mueff - 1) / (n + 1)) - 1) + cs
    pc, ps, cov = np.zeros(n), np.zeros(n), np.eye(n)
    chi = math.sqrt(n) * (1 - 1 / (4 * n) + 1 / (21 * n * n))
    generation = 0
    while evaluator.remaining() > 0 and not evaluator.cancelled():
        generation += 1
        values, vectors = np.linalg.eigh((cov + cov.T) / 2)
        root = vectors @ np.diag(np.sqrt(np.maximum(values, 1e-20)))
        steps = rng.standard_normal((lam, n)) @ root.T
        samples = np.clip(mean + sigma * steps, 0.0, 1.0)
        points = [_point(study, low + x * span) for x in samples]
        done = evaluator.evaluate_many(points[:max(1, evaluator.remaining())], 'optimiser', generation=generation)
        if len(done) < 2:
            return
        scored = sorted(((_score(d), (_vector(study, d['inputs']) - low) / span) for d in done), key=lambda p: p[0])
        best = np.array([x for _, x in scored[:mu]])
        w = weights[:len(best)] / weights[:len(best)].sum()
        old = mean
        mean = w @ best
        shift = (mean - old) / sigma
        inverse_root = vectors @ np.diag(1 / np.sqrt(np.maximum(values, 1e-20))) @ vectors.T
        ps = (1 - cs) * ps + math.sqrt(cs * (2 - cs) * mueff) * inverse_root @ shift
        hsig = np.linalg.norm(ps) / math.sqrt(1 - (1 - cs) ** (2 * generation)) / chi < 1.4 + 2 / (n + 1)
        pc = (1 - cc) * pc + hsig * math.sqrt(cc * (2 - cc) * mueff) * shift
        spread = (best - old) / sigma
        cov = (1 - c1 - cmu) * cov + c1 * np.outer(pc, pc) + cmu * (spread.T * w) @ spread
        sigma *= math.exp((cs / damps) * (np.linalg.norm(ps) / chi - 1))
        if sigma < 1e-6:
            return   # the cloud has shrunk onto one design


def slsqp(study, evaluator, seeds):
    """Gradient search (SLSQP) for one objective with the limits as constraints, from the best DOE design. Gradients come from finite
    differences of 1 % of each range, so each step costs one build per variable: best for smooth responses and few variables."""
    from scipy.optimize import minimize
    from mtstudio.optimization.pareto import broken_by
    from mtstudio.optimization.runner import Stopped
    low, high = _bounds(study)
    span = high - low
    usable = sorted((d for d in seeds if _usable(d)), key=_score)
    start = (_vector(study, usable[0]['inputs']) - low) / span if usable else np.full(len(low), 0.5)
    generation = [0]

    def design(x):
        if evaluator.remaining() <= 0 or evaluator.cancelled():
            raise Stopped()
        done = evaluator.evaluate_many([_point(study, low + np.clip(x, 0, 1) * span)], 'optimiser', generation=generation[0])
        if not done:
            raise Stopped()
        return done[0]

    def objective(x):
        d = design(x)
        return float(d['objectives'][0]) if _usable(d) else 1e30

    def limit(c):
        scale = abs(c['value']) or 1.0
        return lambda x: (-broken_by(c, float(design(x)['outputs'].get(c['response'], math.inf))) / scale) if _usable(design(x)) else -1.0
    constraints = [{'type': 'ineq', 'fun': limit(c)} for c in study['constraints']]

    def advanced(_):
        generation[0] += 1
    minimize(objective, start, method='SLSQP', bounds=[(0.0, 1.0)] * len(low), constraints=constraints, callback=advanced,
             options={'maxiter': 200, 'ftol': 1e-6, 'eps': 0.01})


def choose(study, evaluator):
    """Automatic (OPT-038): pick the optimiser from the number of goals and variables and the time a design took in the DOE, and say why."""
    seconds = [d['seconds'] for d in evaluator.designs if d.get('status') == 'ok' and not d.get('reused')]
    each = float(np.median(seconds)) if seconds else 1.0
    objectives, variables = len(study['objectives']), len(study['variables'])
    discrete = any(v['kind'] in {'set', 'choice'} for v in study['variables'])
    slow = each * study['algorithm']['budget'] > 600   # the budget would take more than ten minutes
    if slow and not discrete:
        return 'surrogate', f'designs take {each:.1f} s each, so a response surface chooses which ones to build'
    if objectives > 1 or discrete:
        return 'nsga2', ('several goals: NSGA-II finds the trade-off' if objectives > 1 else 'some variables take only listed values: NSGA-II handles those')
    if variables <= 3:
        return 'simplex', f'one goal and {variables} variable{"s" if variables > 1 else ""}: the simplex search is quickest'
    return 'cmaes', f'one goal and {variables} variables: CMA-ES learns the good directions'


ALGORITHMS = {'nsga2': nsga2, 'random_search': random_search, 'simplex': simplex, 'surrogate': surrogate_assisted, 'none': doe_only,
              'cmaes': cmaes, 'slsqp': slsqp}
