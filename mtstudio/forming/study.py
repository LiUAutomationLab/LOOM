"""The surrogate study: sample cone speeds, run the simulator on each case, train a random forest on 80 percent of the cases, and
measure how well it reproduces the other 20 percent. Mirrors the paper's Phase 3 (time-dependent folding, five snapshots)."""
import pickle
import time

import numpy as np

from mtstudio.forming import standin
from mtstudio.forming.forest import Forest
from mtstudio.optimization.doe import unit_samples

FEATURES = ('X location', 'Y location', 'Time', 'Left cone speed', 'Right cone speed')
DIRECTIONS = ('X', 'Y', 'Z')
DEFAULTS = {'cases': 75, 'trees': 60, 'grid': 15, 'left': [-40.0, -30.0], 'right': [30.0, 40.0], 'seed': 0}


def _rows(xy, wl, wr, times):
    """Input rows for one case: every node at every time step."""
    n = len(xy)
    return np.concatenate([np.column_stack([xy, np.full(n, t), np.full(n, wl), np.full(n, wr)]) for t in times])


def _truth(xy, wl, wr, times):
    return np.concatenate([standin.simulate(wl, wr, t, xy) for t in times])


def _nrmse(actual, predicted, span):
    return float(np.sqrt(np.mean((actual - predicted) ** 2)) / span) if span > 0 else 0.0


def run(config, progress=lambda stage, done, total: None, model_path=None):
    cfg = {**DEFAULTS, **{k: v for k, v in config.items() if v is not None}}
    cases, trees, per_side, seed = int(cfg['cases']), int(cfg['trees']), int(cfg['grid']), int(cfg['seed'])
    if not 10 <= cases <= 400 or not 5 <= trees <= 300 or not 5 <= per_side <= 41:
        raise ValueError('Use 10 to 400 cases, 5 to 300 trees and a 5 to 41 node grid')
    times, xy = standin.TIMES, standin.grid(per_side)
    unit = unit_samples('latin_hypercube', cases, 2, seed)
    speeds = [(cfg['left'][0] + u * (cfg['left'][1] - cfg['left'][0]), cfg['right'][0] + v * (cfg['right'][1] - cfg['right'][0])) for u, v in unit]

    started = time.time()
    inputs, outputs = [], []
    for k, (wl, wr) in enumerate(speeds):
        inputs.append(_rows(xy, wl, wr, times)); outputs.append(_truth(xy, wl, wr, times))
        progress('Simulating', k + 1, cases)
    simulate_seconds = time.time() - started

    order = np.random.default_rng(seed + 1).permutation(cases)
    cut = int(round(cases * 0.8))
    train, valid = sorted(order[:cut].tolist()), sorted(order[cut:].tolist())
    x_train, y_train = np.concatenate([inputs[i] for i in train]), np.concatenate([outputs[i] for i in train])

    started = time.time()
    forest = Forest(trees=trees, seed=seed).fit(x_train, y_train, progress=lambda done, total: progress('Training', done, total))
    train_seconds = time.time() - started

    started = time.time()
    predicted = {i: forest.predict(inputs[i]) for i in valid}
    predict_ms = (time.time() - started) / len(valid) * 1000
    actual_all = np.concatenate([outputs[i] for i in valid])
    spans = actual_all.max(axis=0) - actual_all.min(axis=0)

    n = len(xy)
    by_case, by_time = {}, {t: [[], [], []] for t in times}
    for i in valid:
        a, p = outputs[i], predicted[i]
        by_case[i] = [_nrmse(a[:, d], p[:, d], spans[d]) for d in range(3)]
        for s, t in enumerate(times):
            for d in range(3):
                by_time[t][d].append(_nrmse(a[s * n:(s + 1) * n, d], p[s * n:(s + 1) * n, d], spans[d]))
    mean = lambda values: float(np.mean(values))
    nrmse = {'X': mean([c[0] for c in by_case.values()]), 'Y': mean([c[1] for c in by_case.values()]), 'Z': mean([c[2] for c in by_case.values()])}
    nrmse['overall'] = mean(list(nrmse.values()))
    nrmse_by_time = [{'time': t, **{DIRECTIONS[d]: mean(by_time[t][d]) for d in range(3)}} for t in times]

    x_valid = np.concatenate([inputs[i] for i in valid])
    importance = forest.importance(x_valid[::7], actual_all[::7], FEATURES, seed)

    rng = np.random.default_rng(seed + 2)
    pick = rng.choice(len(actual_all), min(500, len(actual_all)), replace=False)
    predicted_all = np.concatenate([predicted[i] for i in valid])
    scatter = {DIRECTIONS[d]: [[round(float(actual_all[j, d]) * 1000, 3), round(float(predicted_all[j, d]) * 1000, 3)] for j in pick] for d in range(3)}

    ranked = sorted(valid, key=lambda i: float(np.mean(by_case[i])))
    chosen = {'best': ranked[0], 'median': ranked[len(ranked) // 2], 'worst': ranked[-1]}
    section = np.where(np.isclose(xy[:, 1], xy[:, 1][np.argmin(np.abs(xy[:, 1]))]))[0]   # the row of nodes along y = 0
    showcase = {}
    for label, i in chosen.items():
        showcase[label] = {'case': i, 'left': speeds[i][0], 'right': speeds[i][1], 'nrmse': float(np.mean(by_case[i])), 'times': [
            {'time': t, 'x': (xy[section, 0] * 1000).round(2).tolist(),
             'actual': (outputs[i][s * n:(s + 1) * n][section] * 1000).round(3).tolist(),
             'predicted': (predicted[i][s * n:(s + 1) * n][section] * 1000).round(3).tolist()} for s, t in enumerate(times)]}

    if model_path:
        with open(model_path, 'wb') as handle:
            pickle.dump({'forest': forest, 'grid': per_side, 'section': section.tolist(), 'config': cfg}, handle)
    return {'config': cfg, 'features': list(FEATURES), 'times': list(times), 'nodes': n, 'rows': int(len(x_train)),
            'cases': [{'left': round(wl, 3), 'right': round(wr, 3), 'role': 'validation' if i in valid else 'training'} for i, (wl, wr) in enumerate(speeds)],
            'nrmse': nrmse, 'nrmseByTime': nrmse_by_time, 'importance': importance, 'scatter': scatter, 'showcase': showcase,
            'seconds': {'simulate': round(simulate_seconds, 2), 'train': round(train_seconds, 2), 'predictPerCaseMs': round(predict_ms, 1)}}


def predict(model_path, left, right):
    """Predict the sheet section (y = 0) at every time step for any cone speeds, beside what the stand-in simulator gives."""
    with open(model_path, 'rb') as handle:
        saved = pickle.load(handle)
    forest, xy, section = saved['forest'], standin.grid(saved['grid']), saved['section']
    times = standin.TIMES
    rows = _rows(xy, left, right, times)
    began = time.time()
    out = forest.predict(rows)
    n = len(xy)
    return {'left': left, 'right': right, 'predictMs': round((time.time() - began) * 1000, 1), 'times': [
        {'time': t, 'x': (xy[section, 0] * 1000).round(2).tolist(),
         'predicted': (out[s * n:(s + 1) * n][section] * 1000).round(3).tolist(),
         'actual': (standin.simulate(left, right, t, xy)[section] * 1000).round(3).tolist()} for s, t in enumerate(times)]}
