"""The evaluator contract: one way for every analysis, from a mass sum to a finite-element run, to answer a question about a model.

An evaluator declares what it measures (quantities with units), what it needs, how trustworthy it is (its fidelity) and what it
costs to run. Running it returns one result per quantity: a value in a stated unit, an uncertainty when one is known, a status, and
the provenance that says which evaluator, which version, which model revision and which arguments produced it. An agent chooses the
cheapest evaluator that can answer; a requirement names the one that decides it; the evidence ledger keeps the results.

Evaluators never edit a model. A failing or unavailable evaluator returns a result that says so, never a guessed number.
"""
from __future__ import annotations

import hashlib
import json
import math
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from mtstudio.harness import units

FIDELITY = {0: 'rule', 1: 'estimate', 2: 'analytic', 3: 'simulation'}   # how far to trust the number, cheapest first
STATUSES = ('ok', 'failed', 'unavailable', 'not_applicable')
KINDS = ('number', 'bool', 'text')
ARGUMENT_TYPES = {'number': (int, float), 'bool': (bool,), 'text': (str,)}


@dataclass(frozen=True)
class Output:
    """A quantity an evaluator reports: `mass` in kg, `upright` as a bool."""
    quantity: str
    unit: str = ''
    kind: str = 'number'
    description: str = ''


@dataclass(frozen=True)
class Evaluator:
    id: str
    label: str
    description: str
    outputs: tuple
    run: Callable
    requires: tuple = ()          # what the evaluator needs: 'model' (a built model), 'solids' (a CAD kernel), 'network'
    fidelity: int = 0
    cost: dict = field(default_factory=lambda: {'seconds': 1.0, 'money': 0.0})   # a typical run; a planner may use it to choose
    version: str = '1'
    args: dict = field(default_factory=dict)   # name -> {'type': number|bool|text, 'default': ..., 'description': ...}

    def quantities(self) -> list[str]:
        return [output.quantity for output in self.outputs]


class Unavailable(Exception):
    """Raised by an evaluator that cannot run here (a missing library, no network); the result says why."""


class NotApplicable(Exception):
    """Raised by an evaluator when the model has nothing to measure (no fasteners to check); not a failure."""


FINDING_LIMIT = 30   # a result names at most this many places; the count says how many there are


def solid_at(label, ident=None) -> dict:
    """A place in the model: a solid, found by its label (and id when the mesh has one). The Studio selects it in the 3D view."""
    return {'kind': 'solid', 'label': str(label), **({'id': str(ident)} if ident else {})}


def symbol_at(symbol: str) -> dict:
    """A place in the model's text: an object, module or parameter by its MT symbol. The Studio shows it in the node modeller and the code."""
    return {'kind': 'symbol', 'symbol': str(symbol)}


def finding(item: str, detail: str = '', *places: dict) -> dict:
    """One thing a result points at: what it is, what is wrong with it, and where to find it (`places`: solid_at / symbol_at, one or two)."""
    return {'item': str(item)[:120], 'detail': str(detail)[:300], 'places': [dict(place) for place in places if place][:3]}


def measurement(quantity: str, value, unit: str = '', *, low=None, high=None, note: str = '', findings: list | None = None) -> dict:
    """What a run function returns for one quantity. low and high bound the value when its uncertainty is known.
    `findings` name the places behind a count (which two solids overlap, which module is consumed): a number without a place is only a report."""
    return {'quantity': quantity, 'value': value, 'unit': unit, 'low': low, 'high': high, 'note': note, 'findings': list(findings or [])[:FINDING_LIMIT]}


class Context:
    """One model at one revision, shared by every evaluator in a run so the model is built once.

    `loader(context)` returns (meshes, warnings); the default builds the model with the CAD kernel. Tests and other tools can pass
    their own. `revision` is a hash of the source file, so a result says exactly which text it measured.
    """

    def __init__(self, root, source_path: str, *, loader: Callable | None = None, revision: str | None = None, source: str | None = None):
        self.root = Path(root)
        self.source_path = source_path
        self.source = source   # the text being measured when it is a draft and not the file on disk
        self._loader = loader
        self._memo: dict = {}
        self.port_results = None
        self.program_trace = None   # the build's step rows, when the loader keeps them (Motion reads the joints from them)
        self.revision = revision or self._hash_source()

    def _hash_source(self) -> str:
        if self.source is not None:   # a draft: the text measured, not the file on disk
            return hashlib.sha1(self.source.encode('utf-8')).hexdigest()[:12]
        path = self.root / self.source_path
        try:
            return hashlib.sha1(path.read_bytes()).hexdigest()[:12]
        except OSError:
            return 'unknown'

    def memo(self, key, factory):
        if key not in self._memo:
            self._memo[key] = factory()
        return self._memo[key]

    def built(self) -> tuple[list, list]:
        """(meshes, warnings) of the model."""
        def build():
            if self._loader:
                return self._loader(self)
            try:
                from mtstudio.studio.studio_library_workspace import evaluate_library_workspace
            except ImportError as error:
                raise Unavailable(f'The geometry kernel is not available: {error}') from error
            result = evaluate_library_workspace(self.root, {'source_path': self.source_path, **({'source': self.source} if self.source is not None else {})})
            wireframe = result.get('wireframe', {})
            self.port_results = wireframe.get('port_results')   # what the model publishes as outputs, for evaluators that read them (the flight model's wingArea)
            self.program_trace = wireframe.get('program_trace')
            return wireframe.get('meshes', []), result.get('warnings', [])
        return self.memo('built', build)

    def parts(self) -> tuple[list, list]:
        """([(mesh, solid)], names of solids that could not be rebuilt)."""
        def build():
            meshes, _ = self.built()
            try:
                from mtstudio.kernel.geometry_export import _shapes
                return _shapes(meshes)
            except ImportError as error:
                raise Unavailable(f'Open CASCADE is not available in this Python: {error}') from error
        return self.memo('parts', build)


REGISTRY: dict[str, Evaluator] = {}


def register(evaluator: Evaluator) -> Evaluator:
    """Add an evaluator to the registry; the id and every quantity must be well formed and a re-registration must be deliberate."""
    if not evaluator.id or evaluator.id != evaluator.id.strip() or ' ' in evaluator.id:
        raise ValueError(f'Evaluator id {evaluator.id!r} is not valid.')
    if evaluator.fidelity not in FIDELITY:
        raise ValueError(f'{evaluator.id}: fidelity is one of {sorted(FIDELITY)}.')
    if not evaluator.outputs:
        raise ValueError(f'{evaluator.id} reports nothing.')
    seen = set()
    for output in evaluator.outputs:
        if output.quantity in seen:
            raise ValueError(f'{evaluator.id} reports {output.quantity} twice.')
        seen.add(output.quantity)
        if output.kind not in KINDS:
            raise ValueError(f'{evaluator.id}.{output.quantity}: kind is one of {", ".join(KINDS)}.')
        if output.kind == 'number' and output.unit and not units.known(output.unit):
            raise ValueError(f'{evaluator.id}.{output.quantity}: unknown unit {output.unit!r}.')
    REGISTRY[evaluator.id] = evaluator
    return evaluator


def get(evaluator_id: str) -> Evaluator:
    if evaluator_id not in REGISTRY:
        raise ValueError(f'There is no evaluator {evaluator_id!r}. Known: {", ".join(sorted(REGISTRY)) or "none"}.')
    return REGISTRY[evaluator_id]


def describe(evaluator: Evaluator) -> dict:
    """The evaluator as plain data, for the workspace and for an agent choosing a tool."""
    return {'id': evaluator.id, 'label': evaluator.label, 'description': evaluator.description, 'version': evaluator.version,
            'fidelity': evaluator.fidelity, 'fidelity_name': FIDELITY[evaluator.fidelity], 'requires': list(evaluator.requires), 'cost': dict(evaluator.cost),
            'args': {name: dict(spec) for name, spec in evaluator.args.items()},
            'outputs': [{'quantity': o.quantity, 'unit': units.label(o.unit) if o.unit else '', 'kind': o.kind, 'description': o.description} for o in evaluator.outputs]}


def catalog() -> list[dict]:
    return [describe(REGISTRY[key]) for key in sorted(REGISTRY)]


def _arguments(evaluator: Evaluator, given: dict | None) -> dict:
    given = dict(given or {})
    unknown = sorted(set(given) - set(evaluator.args))
    if unknown:
        raise ValueError(f'{evaluator.id} does not take {", ".join(unknown)}. It takes: {", ".join(evaluator.args) or "no arguments"}.')
    result = {}
    for name, spec in evaluator.args.items():
        value = given.get(name, spec.get('default'))
        wanted = spec.get('type', 'number')
        if value is None:
            if 'default' not in spec:
                raise ValueError(f'{evaluator.id} needs {name}.')
            result[name] = None
            continue
        if wanted == 'number' and isinstance(value, str):   # a model often writes {"target": "90"}
            try:
                number = float(value)
                value = number if math.isfinite(number) else value
            except ValueError:
                pass
        if wanted not in ARGUMENT_TYPES or not isinstance(value, ARGUMENT_TYPES[wanted]) or (wanted == 'number' and isinstance(value, bool)):
            raise ValueError(f'{evaluator.id}: {name} must be a {wanted}.')
        result[name] = value
    return result


def _result(evaluator: Evaluator, context: Context, arguments: dict, row: dict, started: str, seconds: float, status: str, note: str = '') -> dict:
    output = next((o for o in evaluator.outputs if o.quantity == row['quantity']), None)
    unit = row.get('unit') or (output.unit if output else '')
    return {'evaluator': evaluator.id, 'quantity': row['quantity'], 'value': row.get('value'), 'unit': units.label(unit) if unit else '',
            'low': row.get('low'), 'high': row.get('high'), 'status': status, 'note': row.get('note') or note, 'findings': list(row.get('findings') or []), 'fidelity': evaluator.fidelity,
            'provenance': {'evaluator': evaluator.id, 'version': evaluator.version, 'revision': context.revision, 'source_path': context.source_path,
                           'args': arguments, 'started': started, 'seconds': round(seconds, 3), 'kind': 'computed'}}


# Which solver a check uses when nobody named one (2026-12-27: Solid stress went from Quick to Fitted).
#   a check asked for now                          the evaluator's own default, Fitted
#   a kept one that names none, from before that   Quick, as it always was, so its verdict does not change by itself
#   a loop over many designs (Optimise, sweeps)    Quick, for the time; its labels say so
KEPT_BEFORE = {'structure.solid': {'solver': 'quick'}}
KEPT_NOW = {'structure.solid': {'solver': 'fitted'}}
IN_A_LOOP = {'structure.solid': ({'solver': 'quick'}, ' (Quick)', 8.0)}      # its arguments, what its label adds, its seconds


def named(row: dict | None, kept: dict) -> dict | None:
    """A kept check ({'evaluator' or 'check': id, 'args'}) with what it leaves out written down."""
    missing = kept.get(str((row or {}).get('evaluator') or (row or {}).get('check') or ''))
    return row if not missing else {**row, 'args': {**missing, **{key: value for key, value in (row.get('args') or {}).items() if value not in (None, '')}}}


def loop_args(evaluator_id: str) -> dict:
    return dict(IN_A_LOOP.get(evaluator_id, ({}, ''))[0])


def loop_label(row: dict) -> str:
    """The label of a catalogue row in a loop: it names the solver when that is not the usual one."""
    return row['label'] + IN_A_LOOP.get(row['id'], ({}, ''))[1]


def loop_seconds(row: dict) -> float:
    return float(IN_A_LOOP[row['id']][2] if row['id'] in IN_A_LOOP else row['cost'].get('seconds', 1.0))


def run(evaluator_id: str, context: Context, args: dict | None = None) -> list[dict]:
    """Run one evaluator. Returns one result per quantity it reports; never raises for an analysis that failed.

    A request that is wrong (an unknown evaluator, a bad argument) does raise: that is a mistake in the caller, not a finding.
    """
    evaluator = get(evaluator_id)
    arguments = _arguments(evaluator, args)
    key = ('run', evaluator_id, json.dumps(arguments, sort_keys=True, default=str))
    if key in context._memo:
        return context._memo[key]
    from datetime import datetime, timezone
    started = datetime.now(timezone.utc).isoformat(timespec='seconds')
    clock = time.monotonic()
    status, note, rows = 'ok', '', []
    try:
        rows = list(evaluator.run(context, **arguments) or [])
    except Unavailable as error:
        status, note = 'unavailable', str(error)
    except NotApplicable as error:
        status, note = 'not_applicable', str(error)
    except Exception as error:   # an analysis that fails is reported as a result, with its message, and never as a guessed number
        status, note = 'failed', f'{type(error).__name__}: {error}'
    seconds = time.monotonic() - clock
    if status != 'ok':
        rows = [measurement(output.quantity, None, output.unit) for output in evaluator.outputs]
    else:
        reported = {row['quantity'] for row in rows}
        wrong = sorted(reported - set(evaluator.quantities()))
        if wrong:
            raise ValueError(f'{evaluator.id} reported {", ".join(wrong)}, which it does not declare.')
    results = [_result(evaluator, context, arguments, row, started, seconds, status, note) for row in rows]
    context._memo[key] = results
    return results
