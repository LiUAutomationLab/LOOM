"""Studies and runs on disk plus the one run that may be executing. Called by the Studio server."""
import hashlib
import json
import re
import threading
import time
from pathlib import Path

from mtstudio.optimization.runner import Run
from mtstudio.optimization.study import normalise_study
from mtstudio.paths import REPO_ROOT

STORE = REPO_ROOT / 'output' / 'optimization'
_runs, _lock = {}, threading.Lock()


def _slug(source_path):
    stem = re.sub(r'[^A-Za-z0-9_-]+', '_', Path(str(source_path)).stem) or 'model'
    return f'{stem}-{hashlib.sha1(str(source_path).encode()).hexdigest()[:8]}'


def _dir(source_path, store=None):
    return Path(store or STORE) / _slug(source_path)


def load_study(source_path, store=None):
    path = _dir(source_path, store) / 'study.json'
    return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else None


def save_study(source_path, study, store=None):
    clean = normalise_study({**study, 'model': source_path})
    folder = _dir(source_path, store)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'study.json').write_text(json.dumps(clean, indent=1), encoding='utf-8')
    return clean


def start(library_root, study, function=None, store=None):
    """Start a run in the background. Only one run executes at a time."""
    from mtstudio.optimization.mt_adapter import make_evaluator
    clean = normalise_study(study)
    with _lock:
        busy = _active()
        if busy:
            raise ValueError(f"A run is already in progress on {busy['model']} ({busy['count']} of {busy['budget']} designs). Cancel it or wait for it to finish.")
        function = function or make_evaluator(library_root, clean)
        run = Run(clean, function, store=_dir(clean['model'], store) / 'runs' if clean.get('model') else None)
        run.state = 'pending'
        _runs[run.id] = run
        run.start()
    return {'id': run.id, 'state': run.state}


def _active():
    run = next((r for r in _runs.values() if r.state in {'pending', 'running'}), None)
    if run is None:
        return None
    return {'id': run.id, 'model': Path(str(run.study.get('model') or 'a model')).name, 'path': run.study.get('model'),
            'state': run.state, 'count': len(run.evaluator.designs), 'budget': run.evaluator.budget}


def active_run():
    """The run that is executing right now, or None."""
    return _active()


def snapshot(run_id, source_path=None, store=None):
    if run_id in _runs:
        return _runs[run_id].snapshot()
    if not re.fullmatch(r'[0-9-]+', run_id or ''):
        raise ValueError('Unknown run')
    path = _dir(source_path, store) / 'runs' / f'{run_id}.json'
    if not path.is_file():
        raise ValueError('Unknown run')
    return json.loads(path.read_text(encoding='utf-8'))


def cancel(run_id):
    run = _runs.get(run_id)
    if not run:
        raise ValueError('Unknown run')
    run.cancel()
    return {'id': run_id, 'state': 'cancelling'}


def list_runs(source_path, store=None):
    rows = {}
    folder = _dir(source_path, store) / 'runs'
    for path in sorted(folder.glob('*.json')) if folder.is_dir() else []:
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
            rows[data['id']] = {'id': data['id'], 'state': data['state'], 'count': data['count'], 'budget': data['budget'], 'started': data['started']}
        except (OSError, ValueError, KeyError):
            continue
    for run in _runs.values():
        if run.study.get('model') == source_path:
            rows[run.id] = {'id': run.id, 'state': run.state, 'count': len(run.evaluator.designs), 'budget': run.evaluator.budget, 'started': run.started}
    return sorted(rows.values(), key=lambda r: r['id'], reverse=True)


EXAMPLES = Path(__file__).with_name('examples.json')


def list_studies(store=None):
    """Every saved study, newest first: which model, how many designs its latest run made, and when (for "Continue a study")."""
    rows = []
    for folder in Path(store or STORE).glob('*/study.json'):
        try:
            study = json.loads(folder.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        model = study.get('model')
        if not model:
            continue
        runs = list_runs(model, store)
        latest = runs[0] if runs else None
        rows.append({'model': model, 'name': study.get('name') or 'Study', 'variables': len(study.get('variables') or []),
                     'runs': len(runs), 'designs': latest['count'] if latest else 0, 'state': latest['state'] if latest else 'set up',
                     'when': latest['started'] if latest else folder.stat().st_mtime})
    return sorted(rows, key=lambda row: row['when'] or 0, reverse=True)



PARAMETER = re.compile(r'^\s*parameter\s+[\w.]+(?:<[^>]*>)?\s+([A-Za-z_]\w*)', re.M)


def optimisable_models(library_root):
    """The User Library models a study can vary: those with at least one parameter. Parts inside a project's library folder are marked,
    so the start page can keep them folded under their project. Read from the files' own `parameter` lines, without building anything."""
    base = Path(library_root) / 'User Library'
    rows = []
    for path in sorted(base.rglob('*.mt')) if base.is_dir() else []:
        relative = path.relative_to(base)
        if any(part.startswith(('_', '.')) for part in relative.parts):
            continue
        try:
            text = path.read_text(encoding='utf-8', errors='replace')
        except OSError:
            continue
        if re.search(r'descriptor\s*\{[^}]*\brole\s+(Document|Declaration|Interface)\b', text):
            continue
        names = PARAMETER.findall(text)
        if not names:
            continue
        rows.append({'path': f'User Library/{relative.as_posix()}', 'name': path.stem, 'project': relative.parts[0] if len(relative.parts) > 1 else '',
                     'part': 'library' in [part.lower() for part in relative.parts[1:-1]], 'parameters': names})
    return rows

def examples():
    """The ready-made studies on small models ("Try an example"), each checked to build (tests/test_optimise_examples.py)."""
    return json.loads(EXAMPLES.read_text(encoding='utf-8'))


def try_example(example_id, store=None):
    """Save an example's study for its model, unless that model already has a study of its own (yours is never overwritten)."""
    example = next((row for row in examples() if row['id'] == example_id), None)
    if example is None:
        raise ValueError('Unknown example')
    existing = load_study(example['model'], store)
    if existing is not None:
        return {'model': example['model'], 'study': existing, 'kept': True}
    return {'model': example['model'], 'study': save_study(example['model'], example['study'], store), 'kept': False}


PREVIEWS_KEPT = 8
COMPARE_SECONDS = 20
COMPARE_BODIES = 40   # an assembly moves every part when one size changes (each leg follows the top): more than the live edit preview allows
_previews = {}   # (path, values, compare) -> reply, the newest last: clicking back to a design does not build it again


def _with_values(library_root, path, values):
    """The model's text with the design's values written in as its parameter defaults (in each parameter's own unit), as an edit would."""
    from mtstudio.optimization.mt_adapter import model_parameters
    source = (Path(library_root) / path).read_text(encoding='utf-8')
    known = {row['id']: row for row in model_parameters(Path(library_root), path)['parameters']}
    for identifier, value in values.items():
        row = known.get(identifier)
        if row is None:
            raise ValueError(f'{identifier} is not a parameter of {Path(path).name}')
        text = f"{value:.6g} {row['unit']}".strip() if row.get('unit') else f'{value:.6g}'
        pattern = re.compile(r'(parameter\s+[\w.]+(?:<[^>]*>)?\s+' + re.escape(row['label']) + r'(?![\w])[^;]*?(?<![\w])default\s+)([^;]+)(;)')
        source, count = pattern.subn(lambda m: m.group(1) + text + m.group(3), source, count=1)
        if not count:
            raise ValueError(f"{row['label']} has no default to change in {Path(path).name}")
    return source


def _shown_rows(library_root, path, values):
    """The design's solids, built from the model's text as an edit is (so each body keeps the build the exact difference needs)."""
    from mtstudio.studio.studio_source_editing import authored_workspace
    source = _with_values(library_root, path, values) if values else None
    rows = (authored_workspace(Path(library_root), path, source).get('wireframe') or {}).get('meshes') or []
    if not rows:
        raise ValueError('This design does not build: it has no solids to show')
    return rows


def _slim(row):
    return {key: row[key] for key in ('id', 'label', 'color', 'vertices', 'triangles', 'face_ends') if key in row}


def preview_design(library_root, payload):
    """One design of a study built to be looked at, not applied: its solids, and with `compare` the starting design's solids and the exact material
    removed and added between them. Built only when asked (a click on a design), never while a run explores; the last few are kept."""
    path = str(payload.get('path') or '')
    values = {str(key): float(value) for key, value in (payload.get('values') or {}).items()}
    compare = bool(payload.get('compare'))
    if not path:
        raise ValueError('A preview needs the model path')
    key = json.dumps([path, values, compare], sort_keys=True)
    if key in _previews:
        _previews[key] = _previews.pop(key)
        return _previews[key]
    rows = _shown_rows(library_root, path, values)
    reply = {'path': path, 'meshes': [_slim(row) for row in rows]}
    if compare:
        from mtstudio.kernel.preview_difference import difference
        start = _shown_rows(library_root, path, {})
        reply['baseline'] = [_slim(row) for row in start]
        # the exact difference rebuilds bodies from their recorded builds; a body made another way (a pattern, a list from a library class) has none,
        # so the bodies that have one are compared and the others are counted, rather than giving up on the whole model
        built = lambda items: [row for row in items if row.get('build')]
        found = {}
        worker = threading.Thread(target=lambda: found.update(difference(path, built(start), built(rows), max_bodies=COMPARE_BODIES, budget=COMPARE_SECONDS - 2)), daemon=True)
        worker.start()
        worker.join(COMPARE_SECONDS)   # the colours are a bonus: a slow Boolean never holds the preview up (the design and the start are shown without them)
        reply['difference'] = {**(found if not worker.is_alive() and found else {'exact': False, 'why': f'the comparison took longer than {COMPARE_SECONDS} s'}),
                               'not_compared': max(len(start) - len(built(start)), len(rows) - len(built(rows)))}
    _previews[key] = reply
    while len(_previews) > PREVIEWS_KEPT:
        _previews.pop(next(iter(_previews)))
    return reply

_fits = {}


def surrogate(payload, store=None):
    """Fit (or reuse) response surfaces for a run and evaluate them.

    payload: path, id (run), method, optional points [{variable: value}], optional slice
    {x, y, fixed, size} giving a 2-D map of every modelled response.
    """
    from mtstudio.optimization import surrogate as sg
    snap = snapshot(payload['id'], payload.get('path'), store)
    method = payload.get('method', 'auto')
    key = (payload['id'], method, snap['count'])
    if key not in _fits:
        _fits.clear()   # keep only the latest fit; runs are small and refits are cheap
        _fits[key] = sg.fit(snap['study'], snap['designs'], method)
    model = _fits[key]
    names = [v['name'] for v in snap['study']['variables']]
    out = {'metrics': model.metrics, 'designs_used': model.designs_used, 'responses': list(model.metrics)}
    if payload.get('points'):
        rows = [[float(p[n]) for n in names] for p in payload['points']]
        out['predictions'] = model.predict(rows)
    if payload.get('slice'):
        s = payload['slice']
        size = min(max(int(s.get('size', 25)), 5), 60)
        fixed = {n: float(s['fixed'][n]) for n in names if n not in (s['x'], s['y'])}
        rows, xs, ys = sg.grid(snap['study'], s['x'], s['y'], fixed, size)
        flat = model.predict(rows)
        out['slice'] = {'xs': xs, 'ys': ys, 'values': {r: [v[i * size:(i + 1) * size] for i in range(size)] for r, v in flat.items()}}
    return out


def _restored(design):
    """A design read back from JSON, where NaN and infinity were stored as null."""
    design = dict(design)
    design['objectives'] = [float('nan') if v is None else v for v in design.get('objectives') or []]
    if design.get('violation') is None:
        design['violation'] = float('inf')
    return design


def verify(library_root, payload, function=None, store=None):
    """Build one what-if point on the real model and add it to a finished run as a ``verify`` design.

    payload: id (run), path, inputs {variable: value}. Returns the new design's id and the run.
    """
    from mtstudio.optimization.algorithms import _point
    from mtstudio.optimization.mt_adapter import make_evaluator
    with _lock:
        if _active():
            raise ValueError('A run is in progress. Wait for it to finish, then check the point.')
        run = _runs.get(payload['id'])
        if run is None:
            snap = snapshot(payload['id'], payload.get('path'), store)
            run = Run(snap['study'], function or make_evaluator(library_root, normalise_study(snap['study'])),
                      store=_dir(snap['study']['model'], store) / 'runs' if snap['study'].get('model') else None, run_id=snap['id'])
            run.evaluator.designs = [_restored(d) for d in snap['designs']]
            run.evaluator.budget = max(snap['budget'], len(snap['designs']))
            run.state, run.message, run.started, run.finished = snap['state'], snap.get('message', ''), snap.get('started'), snap.get('finished')
            _runs[run.id] = run
        elif function:
            run.evaluator.function = function
        names = [v['name'] for v in run.study['variables']]
        missing = [n for n in names if n not in (payload.get('inputs') or {})]
        if missing:
            raise ValueError('The point needs a value for: ' + ', '.join(missing))
        point = _point(run.study, [float(payload['inputs'][n]) for n in names])   # inside the bounds, whole numbers where needed
        run.evaluator.budget = max(run.evaluator.budget, len(run.evaluator.designs)) + 1
        design = run.evaluator.evaluate_many([point], 'verify', generation=0)[0]
    return {'design': design['id'], 'run': run.snapshot()}


def apply_design(library_root, payload):
    """Write a design's values into the model's configuration defaults, as an unsaved draft.

    payload: source_path, source (the current draft), values {parameter name: expression text}.
    Returns the final draft workspace, the same shape as a single configuration edit.
    """
    from mtstudio.studio.studio_configuration import edit_configuration
    values = payload.get('values') or {}
    if not values:
        raise ValueError('No values to apply')
    source, result = payload['source'], None
    for name, text in values.items():
        result = edit_configuration(library_root, {'source': source, 'source_path': payload['source_path'],
                                                   'parameter': name, 'expression': str(text)})
        source = result['source']
    return result


def wait_idle(timeout=60):
    """Test helper: block until no run is executing."""
    end = time.time() + timeout
    while time.time() < end and any(r.state in {'pending', 'running'} for r in _runs.values()):
        time.sleep(0.05)
