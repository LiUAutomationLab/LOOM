"""The best designs of a search, checked with Fitted before one is named (2026-12-27).

Optimise, a sweep and a comparison of variants solve Solid stress with Quick (cubes) for every design, for the time. Quick can be a few per
cent off, and several times off on thin walls, so its best design need not be the best one. This module solves a few designs again with
Fitted (Gmsh and CalculiX on the exact shape) and names the winner from those answers only, against the study's own limits.

    the start         solved first: what the search is compared with, and the first measure of how far Quick is off
    Quick's best      next
    the ones after    the designs that look best once Quick's numbers are corrected by what Fitted found near them (Fitted over Quick, the
                      nearest checked designs counting most). The correction only decides what to solve next; it never names a winner.
    how many          `count` designs beside the start. More, up to `most`, when none of them holds the limits, or when a design not yet
                      checked is expected to beat the winner.

At the edge of a support and at a sharp inside corner the stress has no true value, so designs are compared by the stress away from such places.
"""
from __future__ import annotations

import math
import time
from pathlib import Path

from mtstudio.optimization import expressions
from mtstudio.optimization.pareto import broken_by, objective_vector, rank_designs, violation

COUNT, MOST = 3, 8            # designs checked beside the start: at first, and at the most
MOST_ALLOWED = 20
SETTLED = 0.05
GAIN = 0.005                  # an unchecked design is worth solving when it is expected to be this much better than the winner
PREFIX = 'chk_structure_solid__'
CHECK = 'structure.solid'
MODES = ('best', 'every', 'off')
QUICK_ONLY = 'Quick only, not checked'


def quantity_of(name) -> str:
    """'max_von_mises' for a response of a study or a measure of a sweep that Solid stress gives, else ''."""
    name = str(name)
    return name[len(PREFIX):] if name.startswith(PREFIX) else name[len(CHECK) + 1:] if name.startswith(CHECK + ':') else ''


def solid_names(study) -> list:
    """The numbers of a study that Solid stress gives, those inside its calculations too."""
    names = {row['response'] for key in ('objectives', 'constraints') for row in study.get(key) or []} | {str(r) for r in study.get('responses') or []}
    for row in study.get('derived') or []:
        names |= set(expressions.names_used(row['expression']))
    return sorted(name for name in names if quantity_of(name))


def options(raw) -> dict:
    """{'mode', 'count', 'most'} from what a person or an agent gave."""
    raw = raw or {}
    mode = str(raw.get('mode') or 'best')
    if mode not in MODES:
        raise ValueError(f'The check with Fitted is one of {", ".join(MODES)}, not {mode}.')
    count = int(raw.get('count') or COUNT)
    if not 1 <= count <= MOST_ALLOWED:
        raise ValueError(f'Check 1 to {MOST_ALLOWED} designs with Fitted.')
    most = int(raw.get('most') or max(MOST, count))
    return {'mode': mode, 'count': count, 'most': min(max(most, count), MOST_ALLOWED)}


# ---- one design ----------------------------------------------------------------------------------------------------------

def _payload(root, source_path) -> dict:
    """What Solid stress is asked: the load case a check picks when none is named."""
    from mtstudio.harness.physics_evaluators import usual_case
    return {'path': str(source_path), 'case': usual_case(Path(root), str(source_path), 'default')[0], 'default_material': None}


def solve(root, source_path, meshes, names, long=False) -> tuple[dict, dict]:
    """({name: value}, about) of one design already built, with Fitted. `about` says how far the answer can be trusted."""
    from mtstudio.studio import studio_simulation
    began, wanted = time.perf_counter(), {name: quantity_of(name) for name in names}
    modes = 1 if 'first_frequency' in wanted.values() else 0
    m = studio_simulation.solid(Path(root), {**_payload(root, source_path), 'solver': 'fitted', 'modes': modes, 'long': long}, meshes)['summary']
    away = m['peak_kind'] in ('support', 'corner') and m.get('clear_mpa') is not None
    change = m['clear_change'] if away else m['peak_change']
    known = {'max_von_mises': m['clear_mpa'] if away else m['max_von_mises_mpa'], 'max_von_mises_away': m['clear_mpa'] if m.get('clear_mpa') is not None else m['max_von_mises_mpa'],
             'safety_factor': m.get('clear_safety_factor') if away else m['safety_factor'], 'max_displacement': m['max_displacement_m'],
             'first_frequency': (m['frequencies_hz'] or [None])[0], 'elements': m['cells'], 'cubes': m['cells'], 'mesh_change': m['peak_change']}
    values = {}
    for name, quantity in wanted.items():
        if known.get(quantity) is None:
            raise ValueError(f'Fitted gives no {quantity.replace("_", " ")} for this design.')
        values[name] = float(known[quantity])
    stress = any(q in ('max_von_mises', 'max_von_mises_away', 'safety_factor') for q in wanted.values())
    flags = []
    if stress and m['peak_kind'] in ('support', 'corner'):
        flags.append('away' if away else 'no_true_value')
    if stress and abs(change) > SETTLED:
        flags.append('stress')
    if 'max_displacement' in wanted.values() and abs(m['movement_change']) > SETTLED:
        flags.append('movement')
    return values, {'flags': flags, 'kind': m['peak_kind'], 'change': change, 'movement_change': m['movement_change'], 'peak_mpa': m['max_von_mises_mpa'],
                    'elements': m['cells'], 'seconds': round(time.perf_counter() - began, 1)}


# ---- which design is best -------------------------------------------------------------------------------------------------

def _derived(study, inputs, outputs) -> dict:
    out = dict(outputs)
    for row in study.get('derived') or []:
        out[row['name']] = expressions.evaluate(row['expression'], {**inputs, **out})
    return out


def judged(study, design, outputs) -> dict:
    """A design with these numbers in place of its own: its goals and limits judged again."""
    amount = violation(study, outputs)
    return {'id': design['id'], 'inputs': design['inputs'], 'status': 'ok', 'outputs': outputs, 'objectives': objective_vector(study, outputs),
            'violation': amount, 'feasible': amount == 0}


def in_order(study, designs) -> list:
    """Designs from best to worst: those that hold every limit first (one goal: its value; several: the trade-offs, nearest the ideal first), then
    those that break the limits least."""
    good = [d for d in designs if d['feasible'] and all(math.isfinite(x) for x in d['objectives'])]
    rest = sorted((d for d in designs if not d['feasible'] and math.isfinite(d['violation'])), key=lambda d: (d['violation'], d['id']))
    if len(study['objectives']) == 1:
        return sorted(good, key=lambda d: (d['objectives'][0], d['id'])) + rest
    if good:
        rank_designs(good)
        front = [d['objectives'] for d in good if d['pareto_rank'] == 0]
        lows, highs = [min(col) for col in zip(*front)], [max(col) for col in zip(*front)]
        weights = [float(o.get('weight', 1.0)) for o in study['objectives']]
        far = lambda d: math.sqrt(sum(w * ((x - lo) / (hi - lo) if hi > lo else 0.0) ** 2 for x, lo, hi, w in zip(d['objectives'], lows, highs, weights)))
        good.sort(key=lambda d: (d['pareto_rank'], far(d), d['id']))
    return good + rest


class Check:
    """Solves the best designs again and says which one won. `solve(inputs) -> ({name: value}, about)` is Fitted for one design."""

    def __init__(self, study, designs, solve, *, start=None, count=COUNT, most=MOST, rows=None, cancelled=lambda: False, update=lambda: None, names=None):
        self.study, self.solve, self.start = study, solve, start
        self.designs = [d for d in designs if d.get('status') == 'ok']
        self.lost = sum(1 for d in designs if d.get('status') != 'ok' and 'Solid stress (Quick)' in str(d.get('error') or ''))      # Quick gave no answer: often walls thinner than its cubes
        self.by_id = {d['id']: d for d in self.designs}
        self.count, self.most, self.cancelled, self.update = count, max(most, count), cancelled, update
        self.names = names or solid_names(study)
        self.rows = [row for row in rows or [] if row['design'] in self.by_id]
        self.state, self.now, self.more = 'checking', None, False

    # -- one check
    def _check(self, design):
        self.now = design['id']
        self.update()
        row = {'design': design['id'], 'start': design['id'] == self.start, 'inputs': design['inputs'], 'quick': dict(design['outputs']),
               'quick_feasible': bool(design.get('feasible')), 'status': 'ok', 'fitted': {}, 'feasible': False, 'broken': [], 'flags': []}
        try:
            values, about = self.solve(design['inputs'])
            outputs = _derived(self.study, design['inputs'], {**design['outputs'], **values})
            found = judged(self.study, design, outputs)
            row.update(fitted=outputs, feasible=found['feasible'], violation=found['violation'], objectives=found['objectives'], **about,
                       broken=[c['response'] for c in self.study.get('constraints') or [] if outputs.get(c['response']) is None or broken_by(c, float(outputs[c['response']])) > 0])
        except Exception as error:   # noqa: BLE001  a design Fitted cannot solve is said, never passed over
            if self.cancelled():
                self.now = None
                return
            row.update(status='error', error=str(error)[:400])
        self.rows.append(row)
        self.now = None
        self.update()

    # -- what to check next
    def _far(self, a, b) -> float:
        total = 0.0
        for v in self.study['variables']:
            x, y = float(a[v['name']]), float(b[v['name']])
            span = float(v['high']) - float(v['low'])
            total += float(x != y) if v.get('kind') == 'choice' else ((x - y) / span) ** 2 if span > 0 else 0.0
        return total

    def _corrected(self, design) -> dict:
        """The design's Quick numbers times what Fitted over Quick was at the designs checked, the nearest counting most."""
        outputs, seen = dict(design['outputs']), [row for row in self.rows if row['status'] == 'ok']
        for name in self.names:
            top = bottom = 0.0
            for row in seen:
                quick, fitted = row['quick'].get(name), row['fitted'].get(name)
                if quick and fitted and quick > 0 and fitted > 0:
                    weight = 1 / (self._far(design['inputs'], row['inputs']) + 1e-4)
                    top, bottom = top + weight * math.log(fitted / quick), bottom + weight
            if bottom and outputs.get(name) is not None:
                outputs[name] = outputs[name] * math.exp(top / bottom)
        try:
            return judged(self.study, design, _derived(self.study, design['inputs'], outputs))
        except (ValueError, ZeroDivisionError, OverflowError):
            return judged(self.study, design, design['outputs'])

    def quick_order(self) -> list:
        return in_order(self.study, [judged(self.study, d, d['outputs']) for d in self.designs])

    def _next(self):
        tried = {row['design'] for row in self.rows}
        left = [d for d in self.designs if d['id'] not in tried]
        if not left:
            return None
        if not any(not row['start'] for row in self.rows):
            first = next((d for d in self.quick_order() if d['id'] not in tried), None)
            return first
        order = in_order(self.study, [self._corrected(d) for d in left])
        return order[0] if order else None

    def checked(self) -> list:
        """The checked designs from best to worst, by Fitted."""
        return in_order(self.study, [{**judged(self.study, self.by_id[row['design']], row['fitted'])} for row in self.rows if row['status'] == 'ok'])

    def winner(self):
        order = self.checked()
        return order[0] if order and order[0]['feasible'] else None

    def _expected_better(self, found) -> bool:
        best = self.winner()
        if best is None:
            return True
        if len(self.study['objectives']) != 1 or not found['feasible']:
            return False
        a, b = found['objectives'][0], best['objectives'][0]
        return a < b - GAIN * abs(b)

    def run(self) -> dict:
        if self.start in self.by_id and all(row['design'] != self.start for row in self.rows) and not self.cancelled():
            self._check(self.by_id[self.start])
        while not self.cancelled():
            others = [row for row in self.rows if not row['start']]
            found = self._next()
            if found is None:
                break
            enough = sum(1 for row in others if row['status'] == 'ok') >= self.count
            if enough and not self._expected_better(found):
                break
            if len(others) >= self.most:
                self.more = True
                break
            self._check(self.by_id[found['id']])
        self.state = 'stopped' if self.cancelled() else 'done'
        self.update()
        return self.result()

    def result(self) -> dict:
        best, order, quick = self.winner(), self.checked(), self.quick_order()
        first = quick[0]['id'] if quick and quick[0]['feasible'] else None
        out = {'mode': 'best', 'state': self.state, 'count': self.count, 'most': self.most, 'now': self.now, 'rows': [dict(row) for row in self.rows],
               # stopped with only the start checked: nothing to choose among yet
               'winner': best['id'] if best and self.state != 'checking' and (self.state != 'stopped' or any(not row['start'] for row in self.rows)) else None, 'order': [d['id'] for d in order], 'quick_first': first,
               'left': len(self.designs) - len(self.rows), 'lost': self.lost}
        out['said'] = [] if self.state == 'checking' else _said(out, self.start, self.more)
        out['message'] = in_words(out['said'])
        return out


def every(study, designs, state='done', start=None) -> dict:
    """The same answer for a run that solved every design with Fitted."""
    ok = [d for d in designs if d.get('status') == 'ok' and d.get('fitted')]
    order = in_order(study, [judged(study, d, d['outputs']) for d in ok])
    by_id = {d['id']: d for d in ok}
    shown = order[:MOST] + [d for d in order[MOST:] if d['id'] == start]
    rows = [{'design': d['id'], 'start': d['id'] == start, 'inputs': d['inputs'], 'quick': None, 'quick_feasible': None, 'status': 'ok', 'fitted': d['outputs'], 'feasible': d['feasible'],
             'violation': d['violation'], 'objectives': d['objectives'], **by_id[d['id']]['fitted'],
             'broken': [c['response'] for c in study.get('constraints') or [] if broken_by(c, float(d['outputs'][c['response']])) > 0]} for d in shown]
    out = {'mode': 'every', 'state': state, 'count': len(ok), 'most': len(ok), 'now': None, 'rows': rows, 'winner': order[0]['id'] if order and order[0]['feasible'] else None,
           'order': [d['id'] for d in order], 'quick_first': None, 'left': 0}
    out['said'] = _said(out, start, False)
    out['message'] = in_words(out['said'])
    return out


# ---- what is said, the same words on the page, in both reports and to the agents ------------------------------------------

def _say(text, **values) -> dict:
    return {'text': text, 'values': values}


def in_words(said) -> str:
    out = []
    for row in said or []:
        text = row['text']
        for key, value in row['values'].items():
            text = text.replace('{' + key + '}', str(value))
        out.append(text)
    return ' '.join(out)


def _said(out, start, more) -> list:
    ok, failed = [row for row in out['rows'] if row['status'] == 'ok'], [row for row in out['rows'] if row['status'] != 'ok']
    winner, first, said = out['winner'], out['quick_first'], []
    n = out['count'] if out['mode'] == 'every' else len(ok)
    if out['state'] == 'stopped':
        said.append(_say('Stopped before the check with Fitted was done. Designs checked: {n}.', n=n))
    if winner is not None:
        said.append(_say('The start is the best of {n} designs checked with Fitted.', n=n) if winner == start else _say('Design {id} is the best of {n} checked with Fitted.', id=winner, n=n))
    elif ok and any(row['feasible'] for row in ok):
        said.append(_say('Only the start was checked, so no winner is named.'))
    elif ok:
        said.append(_say('None of the {n} designs checked with Fitted meets every limit, so no winner is named.', n=n))
    elif first is not None:
        said.append(_say('No design was checked with Fitted, so no winner is named. Design {id} is the best by Quick only.', id=first))
    else:
        said.append(_say('No design was checked with Fitted, so no winner is named.'))
    top = next((row for row in ok if row['design'] == first), None)
    if top and winner is not None and winner != first:
        said.append(_say('Quick put design {id} first. With Fitted it breaks the limit on {limits}.', id=first, limits=', '.join(top['broken'])) if top['broken'] else
                    _say('Quick put design {id} first. With Fitted another one is better.', id=first))
    if failed:
        said.append(_say('Designs Fitted could not solve: {n}. {why}', n=len(failed), why=failed[0]['error']))
    best = next((row for row in ok if row['design'] == winner), None)
    if best and 'stress' in best['flags']:
        said.append(_say('Warning: the stress of the winner has not settled. It changed by {n} % between the two meshes. Solve it on a finer mesh before you rely on it.', n=round(abs(best['change']) * 100)))
    if best and 'movement' in best['flags']:
        said.append(_say('Warning: the movement of the winner has not settled. It changed by {n} % between the two meshes.', n=round(abs(best['movement_change']) * 100)))
    if best and 'no_true_value' in best['flags']:
        said.append(_say('Warning: the peak stress of the winner is at a support or a sharp corner, where it has no true value.'))
    if any('away' in row['flags'] for row in ok):
        said.append(_say('Stress is compared away from supports and sharp inside corners. The support or corner itself is not checked.'))
    if more and out['left'] > 0:
        said.append(_say('A design that was not checked may be better: {n} are left. Raise the number to check.', n=out['left']) if winner is not None else
                    _say('{n} designs were not checked.', n=out['left']))
    if out.get('lost'):
        said.append(_say('Designs Quick could not solve: {n}. They are left out, even if they would hold the limits. Solve every design with Fitted to include them.', n=out['lost']))
    return said


def not_checked(why: str, first=None, mode='best') -> dict:
    """Fitted could not be used at all: said, and no winner named."""
    out = {'mode': mode, 'state': 'failed', 'count': 0, 'most': 0, 'now': None, 'rows': [], 'winner': None, 'order': [], 'quick_first': first, 'left': 0}
    out['said'] = [_say('The check with Fitted could not run: {why}', why=why), *_said(out, None, False)]
    out['message'] = in_words(out['said'])
    return out


# ---- before a run: how long, and whether Quick can be trusted ---------------------------------------------------------------

def outlook(root, source_path, builds) -> dict:
    """From one or more built designs ([(name, meshes)], the start first): {'missing'} or {'minutes', 'least'} for one Fitted solve of the start,
    and 'coarse': where the cubes of Quick are too large for the walls."""
    from mtstudio.harness.evaluators import NotApplicable
    from mtstudio.physics.fitted_fea import programs
    from mtstudio.studio import studio_simulation
    root, out = Path(root), {'coarse': []}
    try:
        payload = _payload(root, source_path)
    except (ValueError, NotApplicable) as error:
        return {**out, 'missing': str(error)}
    for name, meshes in builds:
        try:
            _name, _case, rated, model = studio_simulation._solid_model(root, payload, meshes)
            out['coarse'] += [{'design': name, **row} for row in studio_simulation._too_coarse(rated, model)]
        except ValueError:
            continue   # it does not solve with Quick either: the run says so for that design
    try:
        programs()
        found = studio_simulation.solid_time(root, payload, builds[0][1])
        out.update(minutes=found['minutes'], least=found['least'])
    except ValueError as error:
        out['missing'] = str(error)
    return out
