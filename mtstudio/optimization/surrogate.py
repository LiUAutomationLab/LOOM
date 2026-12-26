"""Response surfaces: cheap models fitted to a run's designs so the space can be explored without rebuilding geometry.

Three fits, chosen per response by leave-one-out error: a quadratic polynomial (smooth, few designs needed),
a Gaussian RBF interpolant (follows curvature the quadratic cannot) and a Gaussian process (Kriging), which also
says how sure it is at each point, so a search can build where the surface is unsure and a map can shade where
it is guessing (OPT-037). Inputs are scaled to the unit cube.
"""
import itertools
import math

import numpy as np

METHODS = {'auto', 'quadratic', 'rbf', 'gp'}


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


class _Gp:
    """Gaussian process with a squared-exponential kernel: the width and the noise chosen by the likelihood of the designs."""
    name = 'gp'

    def __init__(self, x, y):
        self.mean, self.scale = float(y.mean()), float(y.std()) or 1.0
        z = (y - self.mean) / self.scale
        best = None
        for width in (0.1, 0.18, 0.3, 0.5, 0.8, 1.3):
            for noise in (1e-6, 1e-4, 1e-2):
                k = _rbf_kernel(x, x, width) + noise * np.eye(len(x))
                try:
                    chol = np.linalg.cholesky(k)
                except np.linalg.LinAlgError:
                    continue
                alpha = np.linalg.solve(chol.T, np.linalg.solve(chol, z))
                likelihood = -0.5 * z @ alpha - np.log(np.diag(chol)).sum()
                if best is None or likelihood > best[0]:
                    best = (likelihood, width, noise, chol, alpha)
        if best is None:
            raise ValueError('Gaussian process fit failed: the designs are too close together')
        _, self.width, self.noise, self.chol, self.alpha = best
        self.x = x
        inverse = np.linalg.inv(self.chol @ self.chol.T)
        self.loo = self.scale * (inverse @ z) / np.clip(np.diag(inverse), 1e-12, None)   # closed-form leave-one-out residuals

    def predict(self, x):
        return self.mean + self.scale * (_rbf_kernel(x, self.x, self.width) @ self.alpha)

    def std(self, x):
        k = _rbf_kernel(x, self.x, self.width)
        v = np.linalg.solve(self.chol, k.T)
        return self.scale * np.sqrt(np.maximum(1.0 + self.noise - (v ** 2).sum(axis=0), 0.0))


class Surrogate:
    """One fitted model per response. Build with ``fit``; ``predict`` takes rows of variable values."""

    def __init__(self, study, models, metrics, designs_used):
        self.study, self.models, self.metrics, self.designs_used = study, models, metrics, designs_used

    def predict(self, rows):
        x = _unit(self.study, rows)
        return {name: model.predict(x).tolist() for name, model in self.models.items()}

    def uncertainty(self, rows):
        """One standard deviation per row for each response fitted by a Gaussian process (the others say nothing about it)."""
        x = _unit(self.study, rows)
        return {name: model.std(x).tolist() for name, model in self.models.items() if hasattr(model, 'std')}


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
        if method in ('auto', 'gp'):
            try:
                candidates.append(_Gp(x, y))
            except ValueError:
                if method == 'gp':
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


def sobol_indices(model, study, samples=512, seed=0):
    """How much of each response's spread each variable causes, from the fitted surface (OPT-041): the first-order index (that variable
    alone) and the total index (with its interactions), by Saltelli sampling with the Jansen estimators. {response: {variable: {first, total}}}."""
    names = [v['name'] for v in study['variables']]
    d = len(names)
    rng = np.random.default_rng(seed)
    low, high = _scale(study)
    a, b = rng.random((samples, d)), rng.random((samples, d))
    rows = [low + a * (high - low), low + b * (high - low)]
    for i in range(d):
        mixed = a.copy()
        mixed[:, i] = b[:, i]
        rows.append(low + mixed * (high - low))
    flat = np.vstack(rows)
    predicted = model.predict(flat.tolist())
    out = {}
    for response, values in predicted.items():
        values = np.array(values).reshape(d + 2, samples)
        fa, fb = values[0], values[1]
        variance = float(np.var(np.concatenate([fa, fb])))
        if variance <= 0:
            continue
        out[response] = {}
        for i, name in enumerate(names):
            fab = values[2 + i]
            first = float(np.mean(fb * (fab - fa)) / variance)
            total = float(0.5 * np.mean((fa - fab) ** 2) / variance)
            out[response][name] = {'first': max(0.0, min(1.0, first)), 'total': max(0.0, min(1.0, total))}
    return out
