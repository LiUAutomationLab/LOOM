"""Runs a study: DOE first, then the optimiser, recording every design in a table.

A run is kept on disk as it goes (OPT-002): `<id>.designs.jsonl` gets one line per design the moment it is made, and `<id>.json` (the summary
with the whole table) is written when the run starts, every few seconds and when it ends. A run the Studio lost (a restart, a crash) is read
back as "stopped" with every design it had made, and can be continued (OPT-001, OPT-035).
"""
import concurrent.futures
import json
import math
import threading
import time
from pathlib import Path

from mtstudio.optimization import doe, expressions
from mtstudio.optimization.algorithms import ALGORITHMS
from mtstudio.optimization.pareto import objective_vector, rank_designs, violation
from mtstudio.optimization.study import normalise_study

SAVE_EVERY = 3.0   # seconds between summary writes while a run goes (each design is on disk at once in the .jsonl)
EXHAUSTED_AFTER = 4   # optimiser rounds in a row that proposed only designs already built: the space is used up


class Stopped(Exception):
    """Raised inside an optimiser that cannot stop by itself (SLSQP) when the budget, the time or a Stop ends the run."""


class Evaluator:
    """Evaluates designs through ``function`` and keeps the design table.

    ``function(inputs) -> {response: value}``. Exceptions become failed designs, so one bad
    geometry never stops the run. A design already in the table is not built or counted again: it is handed back as it is (OPT-008).
    """

    def __init__(self, study, function, budget, on_update=None, on_design=None):
        self.study, self.function, self.budget = study, function, budget
        self.designs, self.on_update, self.on_design = [], on_update, on_design
        self._cache, self._cancel, self._lock = {}, threading.Event(), threading.Lock()
        self._by_key = {}
        self.started = time.monotonic()
        self.stop_reason = ''
        self.since_better = 0          # optimiser designs in a row that did not join the best front
        self.repeats = 0               # optimiser rounds in a row that were all repeats
        self.parallel = int(study.get('algorithm', {}).get('parallel') or 1)

    def cancel(self):
        self._cancel.set()

    def cancelled(self):
        return self._cancel.is_set()

    def _out_of_time(self):
        minutes = self.study.get('algorithm', {}).get('max_minutes')
        if minutes and time.monotonic() - self.started > minutes * 60:
            self.stop_reason = self.stop_reason or f'Stopped after the time limit of {minutes:g} min.'
            return True
        return False

    def _no_gain(self):
        patience = self.study.get('algorithm', {}).get('patience')
        if patience and self.since_better >= patience:
            self.stop_reason = self.stop_reason or f'Stopped: the last {patience} designs found nothing better.'
            return True
        if self.repeats >= EXHAUSTED_AFTER:
            self.stop_reason = self.stop_reason or 'Stopped: the optimiser kept proposing designs already built (every design of this space is made).'
            return True
        return False

    def remaining(self):
        if self._out_of_time() or self._no_gain():
            return 0
        return self.budget - len(self.designs)

    def seed(self, designs):
        """Designs already made (a run being continued, or an earlier run of the same model): kept as they are and never rebuilt."""
        for design in designs:
            self.designs.append(design)
            self._by_key[doe.key(self.study, design['inputs'])] = design
            if design.get('status') == 'ok':
                self._cache[doe.key(self.study, design['inputs'])] = design['outputs']

    def reuse(self, rows):
        """Outputs of the same model built in an earlier run ({key tuple: outputs}): those designs are not built again (OPT-059)."""
        self._cache.update(rows)

    def _call(self, inputs):
        from mtstudio.language.mt_cancel import stopping_when
        with stopping_when(self.cancelled):   # Stop ends the design being built, not only the next one (OPT-006)
            return {k: float(v) for k, v in self.function(dict(inputs)).items()}

    def _measure(self, inputs, key):
        started = time.perf_counter()
        error, outputs, reused = None, {}, key in self._cache
        if reused:
            outputs = self._cache[key]
        else:
            try:
                outputs = self._call(inputs)
                for row in self.study.get('derived', []):   # calculator nodes see inputs and earlier outputs
                    outputs[row['name']] = expressions.evaluate(row['expression'], {**inputs, **outputs})
                self._cache[key] = outputs
            except Exception as exc:   # a failed design is data, not a crash
                error = f'{type(exc).__name__}: {exc}'
                if self.cancelled():
                    error = 'Stopped while this design was being built'
        return outputs, error, round(time.perf_counter() - started, 4), reused

    def _measure_apart(self, batch):
        """_measure for a batch, the new designs built by the function's worker processes."""
        out, wanted = [None] * len(batch), []
        for i, (point, key) in enumerate(batch):
            if key in self._cache:
                out[i] = (self._cache[key], None, 0.0, True)
            else:
                wanted.append(i)
        built = self.function.many([batch[i][0] for i in wanted], self.cancelled) if wanted else []
        for i, (status, value, seconds) in zip(wanted, built):
            point, key = batch[i]
            if status != 'ok':
                out[i] = ({}, value, round(seconds, 4), False)
                continue
            try:
                for row in self.study.get('derived', []):
                    value[row['name']] = expressions.evaluate(row['expression'], {**point, **value})
                self._cache[key] = value
                out[i] = (value, None, round(seconds, 4), False)
            except Exception as exc:
                out[i] = ({}, f'{type(exc).__name__}: {exc}', round(seconds, 4), False)
        return out

    def _record(self, inputs, kind, generation, key, measured):
        outputs, error, seconds, reused = measured
        ok = error is None
        about = getattr(self.function, 'about', None) if ok and not reused else None
        with self._lock:
            design = {'id': len(self.designs) + 1, 'kind': kind, 'generation': generation, 'status': 'ok' if ok else 'error',
                      'inputs': dict(inputs), 'outputs': outputs, 'error': error, 'seconds': seconds}
            if reused:
                design['reused'] = True   # measured in an earlier run of the same model
            if about:
                design['fitted'] = about   # solved with Fitted, and how far that answer can be trusted
            choices = {v['name']: v['options'][int(round(inputs[v['name']]))] for v in self.study['variables'] if v.get('kind') == 'choice'}
            if choices:
                design['choices'] = choices
            design['objectives'] = objective_vector(self.study, outputs) if ok else [float('nan')] * len(self.study['objectives'])
            design['violation'] = violation(self.study, outputs) if ok else float('inf')
            design['feasible'] = ok and design['violation'] == 0
            self.designs.append(design)
            self._by_key[key] = design
        if self.on_design:
            self.on_design(design)
        return design

    def _better(self, design):
        if design.get('status') != 'ok' or not all(math.isfinite(x) for x in design['objectives']):
            return False
        for other in self.designs:
            if other is design or other['id'] > design['id'] or other.get('status') != 'ok':
                continue
            if other['violation'] <= design['violation'] and all(a <= b for a, b in zip(other['objectives'], design['objectives'])):
                return False
        return True

    def evaluate_one(self, inputs, kind, generation=0):
        key = doe.key(self.study, inputs)
        if key in self._by_key:
            return self._by_key[key]
        return self._record(inputs, kind, generation, key, self._measure(inputs, key))

    def evaluate_many(self, points, kind, generation=0):
        out, fresh, seen = [], [], set()
        for point in points:
            key = doe.key(self.study, point)
            if key in self._by_key:
                out.append(self._by_key[key])   # already built: handed back, not built or counted again
            elif key not in seen:
                seen.add(key)
                fresh.append((point, key))
        if kind == 'optimiser':
            self.repeats = self.repeats + 1 if points and not fresh else 0
        made = []
        while fresh and not self.cancelled() and self.remaining() > 0:
            batch, fresh = fresh[:min(self.parallel, self.remaining())], fresh[min(self.parallel, self.remaining()):]
            if len(batch) == 1:
                measured = [self._measure(batch[0][0], batch[0][1])]
            elif hasattr(self.function, 'many'):   # built side by side in worker processes; recorded in order (OPT-034)
                measured = self._measure_apart(batch)
            else:   # built side by side in threads (a plain function); recorded in order
                with concurrent.futures.ThreadPoolExecutor(len(batch), thread_name_prefix='optimise-design') as pool:
                    measured = list(pool.map(lambda pair: self._measure(*pair), batch))
            for (point, key), result in zip(batch, measured):
                made.append(self._record(point, kind, generation, key, result))
        out += made
        rank_designs(self.designs)
        if kind == 'optimiser' and made:
            for design in made:   # better: no earlier design is as good on every goal and as close to meeting the limits (a tie is not better)
                self.since_better = 0 if self._better(design) else self.since_better + 1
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


_ids, _ids_lock = set(), threading.Lock()


def new_id(store=None):
    """A run id no other run has: the time to the millisecond, and a count when two start in the same one (OPT-003)."""
    with _ids_lock:
        stamp = time.strftime('%Y%m%d-%H%M%S') + f'-{int(time.time() * 1000) % 1000:03d}'
        candidate, n = stamp, 1
        while candidate in _ids or (store and (Path(store) / f'{candidate}.json').exists()):
            n += 1
            candidate = f'{stamp}-{n}'
        _ids.add(candidate)
        return candidate


class Run:
    """One execution of a study. ``start`` runs it in a thread; ``snapshot`` is safe to poll."""

    def __init__(self, study, function, store=None, run_id=None):
        self.study = normalise_study(study)
        self.store = Path(store) if store else None
        self.id = run_id or new_id(self.store)
        budget = self.study['doe']['samples'] + self.study['algorithm']['budget']
        self.evaluator = Evaluator(self.study, function, budget, on_update=lambda _: self._save(throttle=True), on_design=self._append)
        self.state, self.message, self.started, self.finished = 'pending', '', None, None
        self.revision = getattr(function, 'revision', '') or ''
        self.chosen = ''   # what Automatic picked
        self.extra = 0     # designs a Continue adds
        self.loads = getattr(function, 'loads', '') or ''      # the load cases its stresses were measured under
        self.phase, self.fitted = 'search', None               # 'checking' while the best designs are solved again with Fitted; what that found
        self._thread, self._saved = None, 0.0
        self._file_lock = threading.Lock()

    @classmethod
    def restore(cls, snap, function, store=None):
        """A run read back from disk (finished, stopped or lost), ready to be continued or checked."""
        run = cls(snap['study'], function, store=store, run_id=snap['id'])
        run.evaluator.seed([_restored(d) for d in snap.get('designs') or []])
        run.evaluator.budget = max(int(snap.get('budget') or 0), len(run.evaluator.designs))
        run.state, run.message = snap.get('state', 'stopped'), snap.get('message', '')
        run.started, run.finished = snap.get('started'), snap.get('finished')
        run.revision, run.chosen = snap.get('revision') or run.revision, snap.get('chosen', '')
        run.loads, run.fitted = snap.get('loads') or '', snap.get('fitted')
        return run

    def execute(self):
        self.state, self.started = 'running', self.started or time.time()
        self.finished = None
        self._save()
        try:
            if self.extra:   # Continue: the designs made are the seeds; the optimiser (or more sampling) spends the new budget
                seeds = [d for d in self.evaluator.designs]
                method = self.study['algorithm']['method']
                if method == 'none':
                    more = dict(self.study, doe={**self.study['doe'], 'method': 'latin_hypercube', 'samples': self.extra,
                                                 'seed': self.study['doe']['seed'] + len(seeds)})
                    self.evaluator.evaluate_many(doe.generate(more), 'doe', generation=0)
                else:
                    self._optimise(seeds)
            else:
                seeds = self.evaluator.evaluate_many(doe.generate(self.study), 'doe', generation=0)
                self._optimise(seeds)
            ended = 'cancelled' if self.evaluator.cancelled() else 'done'
            self.message = self.evaluator.stop_reason if not self.evaluator.cancelled() else ''
        except Stopped:
            ended = 'cancelled' if self.evaluator.cancelled() else 'done'
            self.message = self.evaluator.stop_reason
        except Exception as exc:
            ended, self.message = 'failed', f'{type(exc).__name__}: {exc}'
        self.extra = 0
        rank_designs(self.evaluator.designs)
        if self.study.get('fitted') and ended != 'failed':
            try:
                self.check_fitted(self.study['fitted'])
            except Exception as error:   # noqa: BLE001  the designs of the search are kept whatever happens here
                from mtstudio.optimization import fitted_check
                self.fitted = fitted_check.not_checked(f'{type(error).__name__}: {error}')
        self.state = ended
        self.finished = time.time()
        if hasattr(self.evaluator.function, 'close'):   # the worker processes end with the run
            self.evaluator.function.close()
        rank_designs(self.evaluator.designs)
        self._save()

    def _optimise(self, seeds):
        method = self.study['algorithm']['method']
        if method == 'auto':
            from mtstudio.optimization.algorithms import choose
            method, why = choose(self.study, self.evaluator)
            self.chosen = f'{method}: {why}'
        ALGORITHMS[method](self.study, self.evaluator, seeds)

    def check_fitted(self, options, long=True):
        """Solve the start and the best designs again with Fitted, and name the winner from those (fitted_check.py). A run stopped during its
        search is not checked: the page offers it."""
        from mtstudio.optimization import fitted_check
        function, evaluator = self.evaluator.function, self.evaluator
        if options['mode'] == 'off':
            self.fitted = None
            return
        start = next((d['id'] for d in evaluator.designs if doe.key(self.study, d['inputs']) == self._start_key()), None)
        if options['mode'] == 'every':
            self.fitted = fitted_check.every(self.study, evaluator.designs, 'stopped' if evaluator.cancelled() else 'done', start)
            return
        solve = getattr(function, 'fitted', None)
        if evaluator.cancelled() or solve is None:
            return
        self.phase = 'checking'
        self._save()
        try:
            try:
                from mtstudio.physics.fitted_fea import programs
                if not getattr(solve, 'stands_in', False):      # a test's own solver needs no Gmsh
                    programs()
            except ValueError as error:      # said once, not for every design
                quick = fitted_check.Check(self.study, evaluator.designs, solve).quick_order()
                self.fitted = fitted_check.not_checked(str(error), quick[0]['id'] if quick and quick[0]['feasible'] else None)
                return
            if start is None:      # the search did not make the start itself
                evaluator.budget = max(evaluator.budget, len(evaluator.designs)) + 1
                made = evaluator.evaluate_one({v['name']: v['baseline'] for v in self.study['variables']}, 'start')
                rank_designs(evaluator.designs)
                start = made['id']

            def one(inputs):
                from mtstudio.language.mt_cancel import stopping_when
                with stopping_when(evaluator.cancelled):
                    return solve(inputs, long=long)

            def update():
                self.fitted = check.result()
                self._save()
            before = (self.fitted or {}).get('rows') if (self.fitted or {}).get('mode') == 'best' else None
            check = fitted_check.Check(self.study, evaluator.designs, one, start=start, count=options['count'], most=options['most'], rows=before, cancelled=evaluator.cancelled, update=update)
            self.fitted = check.run()
        finally:
            self.phase = 'search'

    def _start_key(self):
        return doe.key(self.study, {v['name']: v['baseline'] for v in self.study['variables']})

    def recheck(self, options):
        """Check the best designs of a run that ended, in the background."""
        was, self.state, self.phase = self.state, 'running', 'checking'
        self.evaluator._cancel.clear()

        def work():
            try:
                self.check_fitted(options)
            except Exception as error:   # noqa: BLE001
                from mtstudio.optimization import fitted_check
                self.fitted = fitted_check.not_checked(str(error))
            self.state = was
            self._save()
        self._thread = threading.Thread(target=work, daemon=True, name='optimisation-fitted-' + self.id)
        self._thread.start()

    def start(self):
        self._thread = threading.Thread(target=self.execute, daemon=True, name='optimisation-' + self.id)
        self._thread.start()

    def resume(self, extra):
        """Continue a run that ended (or was lost) with `extra` more designs (OPT-035)."""
        self.extra = int(extra)
        self.evaluator.budget = len(self.evaluator.designs) + self.extra
        self.evaluator._cancel.clear()
        self.evaluator.started = time.monotonic()
        self.evaluator.stop_reason, self.evaluator.since_better, self.evaluator.repeats = '', 0, 0
        self.state, self.message = 'pending', ''
        self.start()

    def cancel(self):
        self.evaluator.cancel()

    def join(self, timeout=None):
        if self._thread:
            self._thread.join(timeout)

    def snapshot(self, since=0):
        """The run as the page shows it. With `since`, only the designs from that count on are sent in full, with every design's Pareto rank
        (ranks change as the front moves), so polling a long run does not resend the whole table every time (OPT-022)."""
        with self.evaluator._lock:
            designs = [dict(d) for d in self.evaluator.designs]
        since = max(0, min(int(since or 0), len(designs)))
        reply = {'id': self.id, 'state': self.state, 'message': self.message, 'study': self.study,
                 'budget': self.evaluator.budget, 'count': len(designs), 'started': self.started,
                 'finished': self.finished, 'designs': designs[since:], 'since': since, 'revision': self.revision,
                 'chosen': self.chosen, 'loads': self.loads, 'phase': self.phase, 'fitted': self.fitted, 'stopping': self.evaluator.cancelled() and self.state in {'pending', 'running'}}
        if since:
            reply['ranks'] = [d.get('pareto_rank') for d in designs]
            reply['feasible'] = [bool(d.get('feasible')) for d in designs]
        return _json_safe(reply)

    def _append(self, design):
        if self.store:
            with self._file_lock:
                self.store.mkdir(parents=True, exist_ok=True)
                with open(self.store / f'{self.id}.designs.jsonl', 'a', encoding='utf-8') as handle:
                    handle.write(json.dumps(_json_safe(design)) + '\n')

    def _save(self, throttle=False):
        if not self.store or (throttle and time.monotonic() - self._saved < SAVE_EVERY):
            return
        with self._file_lock:
            self.store.mkdir(parents=True, exist_ok=True)
            target = self.store / f'{self.id}.json'
            temporary = target.with_suffix('.json.tmp')
            temporary.write_text(json.dumps(self.snapshot(), indent=1), encoding='utf-8')
            temporary.replace(target)   # never half a file on disk
            self._saved = time.monotonic()


def _restored(design):
    """A design read back from JSON, where NaN and infinity were stored as null."""
    design = dict(design)
    design['objectives'] = [float('nan') if v is None else v for v in design.get('objectives') or []]
    if design.get('violation') is None:
        design['violation'] = float('inf')
    return design


def read_run(path):
    """A run file with every design its .jsonl holds (a run lost before its last summary write still has them all), or None."""
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        data = None
    lines = path.with_name(path.stem + '.designs.jsonl')
    if lines.is_file():
        rows = []
        for line in lines.read_text(encoding='utf-8').splitlines():
            try:
                rows.append(json.loads(line))
            except ValueError:
                continue   # a line cut by the crash
        if data is not None and len(rows) > len(data.get('designs') or []):
            rows.sort(key=lambda d: d.get('id', 0))
            data['designs'] = rows
            data['count'] = len(rows)
            designs = [_restored(d) for d in rows]
            rank_designs(designs)
            data['designs'] = _json_safe(designs)
    return data
