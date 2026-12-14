"""Runs a study: DOE first, then the optimiser, recording every design in a table."""
import json
import threading
import time
from pathlib import Path

from mtstudio.optimization import doe, expressions
from mtstudio.optimization.algorithms import ALGORITHMS
from mtstudio.optimization.pareto import objective_vector, rank_designs, violation
from mtstudio.optimization.study import normalise_study


class Evaluator:
    """Evaluates designs through ``function`` and keeps the design table.

    ``function(inputs) -> {response: value}``. Exceptions become failed designs, so one bad
    geometry never stops the run. Identical inputs are evaluated once.
    """

    def __init__(self, study, function, budget, on_update=None):
        self.study, self.function, self.budget = study, function, budget
        self.designs, self.on_update = [], on_update
        self._cache, self._cancel, self._lock = {}, threading.Event(), threading.Lock()

    def cancel(self):
        self._cancel.set()

    def cancelled(self):
        return self._cancel.is_set()

    def remaining(self):
        return self.budget - len(self.designs)

    def evaluate_one(self, inputs, kind, generation=0):
        key = tuple(round(inputs[v['name']], 12) for v in self.study['variables'])
        started = time.perf_counter()
        error, outputs = None, {}
        if key in self._cache:
            outputs = self._cache[key]
        else:
            try:
                outputs = {k: float(v) for k, v in self.function(dict(inputs)).items()}
                for row in self.study.get('derived', []):   # calculator nodes see inputs and earlier outputs
                    outputs[row['name']] = expressions.evaluate(row['expression'], {**inputs, **outputs})
                self._cache[key] = outputs
            except Exception as exc:   # a failed design is data, not a crash
                error = f'{type(exc).__name__}: {exc}'
        ok = error is None
        design = {'id': len(self.designs) + 1, 'kind': kind, 'generation': generation, 'status': 'ok' if ok else 'error',
                  'inputs': dict(inputs), 'outputs': outputs, 'error': error,
                  'seconds': round(time.perf_counter() - started, 4)}
        design['objectives'] = objective_vector(self.study, outputs) if ok else [float('nan')] * len(self.study['objectives'])
        design['violation'] = violation(self.study, outputs) if ok else float('inf')
        design['feasible'] = ok and design['violation'] == 0
        with self._lock:
            self.designs.append(design)
        return design

    def evaluate_many(self, points, kind, generation=0):
        out = []
        for point in points:
            if self.cancelled() or self.remaining() <= 0:
                break
            out.append(self.evaluate_one(point, kind, generation))
        rank_designs(self.designs)
        if self.on_update:
            self.on_update(self)
        return out


def _json_safe(value):
    if isinstance(value, float) and (value != value or value in (float('inf'), float('-inf'))):
        return None
    if isinstance(value, dict):
        return {k: _json_safe(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_json_safe(v) for v in value]
    return value


class Run:
    """One execution of a study. ``start`` runs it in a thread; ``snapshot`` is safe to poll."""

    def __init__(self, study, function, store=None, run_id=None):
        self.study = normalise_study(study)
        self.id = run_id or time.strftime('%Y%m%d-%H%M%S')
        budget = self.study['doe']['samples'] + self.study['algorithm']['budget']
        self.evaluator = Evaluator(self.study, function, budget, on_update=lambda _: self._save())
        self.store = Path(store) if store else None
        self.state, self.message, self.started, self.finished = 'pending', '', None, None
        self._thread = None

    def execute(self):
        self.state, self.started = 'running', time.time()
        try:
            seeds = self.evaluator.evaluate_many(doe.generate(self.study), 'doe', generation=0)
            ALGORITHMS[self.study['algorithm']['method']](self.study, self.evaluator, seeds)
            self.state = 'cancelled' if self.evaluator.cancelled() else 'done'
        except Exception as exc:
            self.state, self.message = 'failed', f'{type(exc).__name__}: {exc}'
        self.finished = time.time()
        rank_designs(self.evaluator.designs)
        self._save()

    def start(self):
        self._thread = threading.Thread(target=self.execute, daemon=True, name='optimisation-' + self.id)
        self._thread.start()

    def cancel(self):
        self.evaluator.cancel()

    def join(self, timeout=None):
        if self._thread:
            self._thread.join(timeout)

    def snapshot(self, since=0):
        with self.evaluator._lock:
            designs = [dict(d) for d in self.evaluator.designs]
        return _json_safe({'id': self.id, 'state': self.state, 'message': self.message, 'study': self.study,
                           'budget': self.evaluator.budget, 'count': len(designs), 'started': self.started,
                           'finished': self.finished, 'designs': designs, 'since': since})

    def _save(self):
        if self.store:
            self.store.mkdir(parents=True, exist_ok=True)
            (self.store / f'{self.id}.json').write_text(json.dumps(self.snapshot(), indent=1), encoding='utf-8')
