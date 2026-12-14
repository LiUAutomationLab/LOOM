"""Response surfaces: cheap models fitted to a run's designs so the space can be explored without rebuilding geometry.

Two fits, chosen per response by leave-one-out error: a quadratic polynomial (smooth, few designs needed)
and a Gaussian RBF interpolant (follows curvature the quadratic cannot). Inputs are scaled to the unit cube.
"""
import itertools
import math

import numpy as np

METHODS = {'auto', 'quadratic', 'rbf'}


def _scale(study):
    low = np.array([v['low'] for v in study['variables']], dtype=float)
    high = np.array([v['high'] for v in study['variables']], dtype=float)
    return low, high


def _unit(study, rows):
    low, high = _scale(study)
    return (np.asarray(rows, dtype=float) - low) / (high - low)


def _features(x):
    n, d = x.shape
    cols = [np.ones(n)] + [x[:, i] for i in range(d)] + [x[:, i] * x[:, j] for i, j in itertools.combinations_with_replacement(range(d), 2)]
    return np.stack(cols, axis=1)


def _rbf_kernel(a, b, width):
    d2 = ((a[:, None, :] - b[None, :, :]) ** 2).sum(axis=2)
    return np.exp(-d2 / (2 * width ** 2))


class _Quadratic:
    name = 'quadratic'

    def __init__(self, x, y, ridge=1e-8):
        f = _features(x)
        if f.shape[0] <= f.shape[1]:   # not enough designs for the full quadratic: fall back to a plane
            self.linear = True
            f = f[:, :x.shape[1] + 1]
        else:
            self.linear = False
        self.n_features = f.shape[1]
        a = f.T @ f + ridge * np.eye(f.shape[1])
        self.coef = np.linalg.solve(a, f.T @ y)
        hat = f @ np.linalg.solve(a, f.T)
        resid = y - f @ self.coef
        denom = np.clip(1 - np.diag(hat), 1e-9, None)
        self.loo = resid / denom                      # exact leave-one-out residuals for a linear smoother

    def predict(self, x):
        f = _features(x)[:, :self.n_features]
        return f @ self.coef


class _Rbf:
    name = 'rbf'

    def __init__(self, x, y, nugget=1e-8):
        best = None
        for width in (0.15, 0.25, 0.4, 0.6, 1.0):
            k = _rbf_kernel(x, x, width) + nugget * np.eye(len(x))
            try:
                inv = np.linalg.inv(k)
            except np.linalg.LinAlgError:
                continue
            mean = y.mean()
            alpha = inv @ (y - mean)
            loo = alpha / np.clip(np.diag(inv), 1e-12, None)   # closed-form leave-one-out residuals
            score = float(np.sqrt(np.mean(loo ** 2)))
            if best is None or score < best[0]:
                best = (score, width, alpha, mean, loo)
        if best is None:
            raise ValueError('RBF fit failed: the designs are too close together')
        _, self.width, self.alpha, self.mean, self.loo = best
        self.x = x

    def predict(self, x):
        return self.mean + _rbf_kernel(x, self.x, self.width) @ self.alpha


class Surrogate:
    """One fitted model per response. Build with ``fit``; ``predict`` takes rows of variable values."""

    def __init__(self, study, models, metrics, designs_used):
        self.study, self.models, self.metrics, self.designs_used = study, models, metrics, designs_used

    def predict(self, rows):
        x = _unit(self.study, rows)
        return {name: model.predict(x).tolist() for name, model in self.models.items()}


def fit(study, designs, method='auto'):
    if method not in METHODS:
        raise ValueError('Surrogate method must be one of ' + ', '.join(sorted(METHODS)))
    names = [v['name'] for v in study['variables']]
    usable = [d for d in designs if d.get('status') == 'ok']
    if len(usable) < len(names) + 2:
        raise ValueError(f'Need at least {len(names) + 2} successful designs to fit a response surface; this run has {len(usable)}.')
    x_all = _unit(study, [[d['inputs'][n] for n in names] for d in usable])
    models, metrics = {}, {}
    for response in study['responses']:
        rows = [(i, d['outputs'].get(response)) for i, d in enumerate(usable)]
        rows = [(i, v) for i, v in rows if v is not None and math.isfinite(v)]
        if len(rows) < len(names) + 2:
            continue
        x, y = x_all[[i for i, _ in rows]], np.array([v for _, v in rows], dtype=float)
        span = float(y.max() - y.min())
        if span <= 0:
            continue   # a constant response has nothing to model
        candidates = []
        if method in ('auto', 'quadratic'):
            candidates.append(_Quadratic(x, y))
        if method in ('auto', 'rbf'):
            try:
                candidates.append(_Rbf(x, y))
            except ValueError:
                if method == 'rbf':
                    raise
        best = min(candidates, key=lambda m: float(np.sqrt(np.mean(m.loo ** 2))))
        fitted = best.predict(x)
        ss_res, ss_tot = float(((y - fitted) ** 2).sum()), float(((y - y.mean()) ** 2).sum())
        loo_rmse = float(np.sqrt(np.mean(best.loo ** 2)))
        models[response] = best
        metrics[response] = {'method': best.name, 'n': len(y), 'r2': 1 - ss_res / ss_tot,
                             'loo_rmse': loo_rmse, 'loo_error_pct': 100 * loo_rmse / span,   # error as a share of the response's range
                             'q2': 1 - float((best.loo ** 2).sum()) / ss_tot}
    if not models:
        raise ValueError('No response varies enough to model.')
    return Surrogate(study, models, metrics, len(usable))


def grid(study, x_name, y_name, fixed, size=25):
    """Rows for a size x size slice over two variables with the others held at ``fixed``; returns (rows, xs, ys)."""
    by_name = {v['name']: v for v in study['variables']}
    xs = np.linspace(by_name[x_name]['low'], by_name[x_name]['high'], size)
    ys = np.linspace(by_name[y_name]['low'], by_name[y_name]['high'], size)
    rows = []
    for yv in ys:
        for xv in xs:
            point = {**fixed, x_name: float(xv), y_name: float(yv)}
            rows.append([point[v['name']] for v in study['variables']])
    return rows, xs.tolist(), ys.tolist()
