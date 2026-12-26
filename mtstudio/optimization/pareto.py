"""Objective handling, constraint violation, Pareto ranking and crowding distance."""
import math

import numpy as np


def objective_vector(study, responses):
    """Objectives as a minimisation vector (max goals are negated, a target goal is the distance to its value). NaN if a response is missing."""
    values = []
    for objective in study['objectives']:
        v = responses.get(objective['response'])
        v = math.nan if v is None else float(v)
        if objective['goal'] == 'target':
            values.append(abs(v - objective['value']))
        else:
            values.append(-v if objective['goal'] == 'max' else v)
    return values


def broken_by(constraint, value):
    """How far one limit is broken, in the response's own unit (0 when it holds)."""
    if constraint['op'] == '<=':
        return max(0.0, value - constraint['value'])
    if constraint['op'] == '>=':
        return max(0.0, constraint['value'] - value)
    return max(0.0, abs(value - constraint['value']) - constraint.get('tolerance', 0.0))


def violation(study, responses):
    """How badly the limits are broken, 0 when every one holds. Each amount is a share of its own limit before they are added, so a limit
    in kg and one in m3 count alike: 0.02 % over on mass is not worse than three times the volume limit (OPT-012)."""
    total = 0.0
    for c in study['constraints']:
        v = responses.get(c['response'])
        if v is None or not math.isfinite(float(v)):
            return math.inf
        amount = broken_by(c, float(v))
        if amount > 0:
            scale = abs(c['value']) or c.get('tolerance') or 1.0
            total += amount / scale
    return total


def dominates(a, b):
    """Constraint-dominance on (objectives, violation): feasible beats infeasible, then Pareto."""
    (fa, va), (fb, vb) = a, b
    if va != vb and (va > 0 or vb > 0):
        return va < vb
    fa, fb = np.asarray(fa), np.asarray(fb)
    return bool(np.all(fa <= fb) and np.any(fa < fb))


def dominance_matrix(items):
    """dom[i, j] is True when design i constraint-dominates design j (vectorised)."""
    f = np.array([i[0] for i in items], dtype=float)
    v = np.array([i[1] for i in items], dtype=float)
    leq = (f[:, None, :] <= f[None, :, :]).all(axis=2)
    lt = (f[:, None, :] < f[None, :, :]).any(axis=2)
    violated = (v[:, None] > 0) | (v[None, :] > 0)
    differ = v[:, None] != v[None, :]
    return np.where(violated & differ, v[:, None] < v[None, :], leq & lt)


def non_dominated_sort(items):
    """items: list of (objective vector, violation). Returns fronts as lists of indices."""
    n = len(items)
    if n == 0:
        return []
    dom = dominance_matrix(items)
    counts = dom.sum(axis=0)          # how many designs dominate each one
    fronts, current = [], [i for i in range(n) if counts[i] == 0]
    while current:
        fronts.append(current)
        nxt = []
        for i in current:
            for j in np.nonzero(dom[i])[0]:
                counts[j] -= 1
                if counts[j] == 0:
                    nxt.append(int(j))
        current = nxt
    return fronts


def crowding_distance(vectors):
    v = np.asarray(vectors, dtype=float)
    n = len(v)
    if n <= 2:
        return np.full(n, math.inf)
    distance = np.zeros(n)
    for m in range(v.shape[1]):
        order = np.argsort(v[:, m])
        distance[order[0]] = distance[order[-1]] = math.inf
        span = v[order[-1], m] - v[order[0], m]
        if span <= 0:
            continue
        for k in range(1, n - 1):
            distance[order[k]] += (v[order[k + 1], m] - v[order[k - 1], m]) / span
    return distance


def rank_designs(designs):
    """Set pareto_rank in place (0 = best front). Failed designs get None and never join a front."""
    scored = [d for d in designs if d.get('status') == 'ok' and all(math.isfinite(x) for x in d['objectives'])]
    for d in designs:
        d['pareto_rank'] = None
    if scored:
        for rank, front in enumerate(non_dominated_sort([(d['objectives'], d['violation']) for d in scored])):
            for k in front:
                scored[k]['pareto_rank'] = rank
    return designs
