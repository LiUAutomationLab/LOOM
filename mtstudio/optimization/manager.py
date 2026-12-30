"""Studies and runs on disk plus the one run that may be executing. Called by the Studio server and by agents' tools.

Where a study lives (OPT-005): with its model, in the project it belongs to, `User Library/<project>/Studies/optimise/<model>/` (study.json and
runs/), so a project's versions and backups keep its studies, a test Studio on a scratch library has its own, and an agent finds them next to
the model. A model outside any project keeps its study in `User Library/_studies/optimise/<model>/`. Studies an older LOOM kept in the
code checkout (output/optimization) are copied over the first time their model is opened; the old folder is left as it was.
"""
import hashlib
import json
import os
import re
import shutil
import threading
import time
from pathlib import Path

from mtstudio.optimization.runner import Run, read_run
from mtstudio.optimization.study import normalise_study
from mtstudio.paths import REPO_ROOT
from mtstudio.language.path_scope import mt_files
from mtstudio.studio.project_places import in_parts

LEGACY_STORE = REPO_ROOT / 'output' / 'optimization'
STORE = None      # tests may point every study at one folder; None keeps each with its model
ALIVE_SECONDS = 30   # a run whose heartbeat is older than this is not being made by any Studio: it was lost
_runs, _lock = {}, threading.Lock()
_PROCESS = f'{os.getpid()}-{time.time():.0f}'   # this Studio process; a run another process makes says which, so a lost run is known at once


def _process_alive(pid, token):
    """Is the Studio process that wrote a heartbeat still running? (Its start time is in the token, so a reused pid does not count.)"""
    try:
        import psutil
        process = psutil.Process(int(pid))
        return abs(process.create_time() - float(str(token).split('-')[1])) < 5
    except Exception:   # noqa: BLE001  no such process, no psutil, or a token from an older Studio: trust the heartbeat's age
        return pid is not None and token is None


def _slug(source_path):
    stem = re.sub(r'[^A-Za-z0-9_-]+', '_', Path(str(source_path)).stem) or 'model'
    return f'{stem}-{hashlib.sha1(str(source_path).encode()).hexdigest()[:8]}'


def project_folder(root, source_path):
    """The folder a model's studies go in: its project's Studies/optimise, or User Library/_studies/optimise for a loose file."""
    parts = Path(str(source_path)).parts
    if len(parts) > 2 and parts[0] == 'User Library':
        return Path(root) / 'User Library' / parts[1] / 'Studies' / 'optimise'
    return Path(root) / 'User Library' / '_studies' / 'optimise'


def _dir(source_path, store=None, root=None):
    if store or STORE:
        return Path(store or STORE) / _slug(source_path)
    if root is None:
        return LEGACY_STORE / _slug(source_path)
    folder = project_folder(root, source_path) / _slug(source_path)
    if not folder.exists():
        _adopt_legacy(root, source_path, folder)
    return folder


def _adopt_legacy(root, source_path, folder):
    """Copy a study an older LOOM kept in output/optimization, once, when its model is in this library."""
    old = LEGACY_STORE / _slug(source_path)
    if (old / 'study.json').is_file() and (Path(root) / source_path).is_file():
        try:
            shutil.copytree(old, folder, dirs_exist_ok=True)
        except OSError:
            pass


def load_study(source_path, store=None, root=None):
    path = _dir(source_path, store, root) / 'study.json'
    return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else None


def save_study(source_path, study, store=None, root=None):
    clean = normalise_study({**study, 'model': source_path})
    folder = _dir(source_path, store, root)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'study.json').write_text(json.dumps(clean, indent=1), encoding='utf-8')
    return clean


def domain_problems(root, study):
    """Ranges that leave the model's own allowed values (OPT-010), and choices the model does not have: each a sentence to show."""
    from mtstudio.optimization.mt_adapter import model_parameters
    try:
        info = model_parameters(Path(root), study['model'])
    except Exception:   # noqa: BLE001  a model that cannot be read fails at its first design, with its own message
        return []
    by_id = {row['id']: row for row in info['parameters']}
    problems = []
    for v in study['variables']:
        if v['kind'] == 'choice':
            if v.get('target') == 'configuration':
                unknown = [o for o in v['options'] if o not in info['configurations']]
                if unknown:
                    problems.append(f"{v['name']}: the model has no configuration {', '.join(unknown)}")
            continue
        row = by_id.get(v.get('target'))
        if row is None:
            problems.append(f"{v['name']}: {Path(study['model']).name} has no parameter {v.get('target')}")
            continue
        if row.get('declared') and (v['low'] < row['minimum'] - 1e-12 or v['high'] > row['maximum'] + 1e-12):
            unit = f" {row['unit']}" if row.get('unit') else ''
            problems.append(f"{v['name']}: {v['low']:g}..{v['high']:g}{unit} leaves the model's allowed range "
                            f"{row['minimum']:g}..{row['maximum']:g}{unit}; every design outside it would fail")
    return problems


def _prune():
    """Keep only runs that are going in memory, and the newest finished one (the others are read from disk) (OPT-023)."""
    done = sorted((r for r in _runs.values() if r.state not in {'pending', 'running'}), key=lambda r: r.finished or 0)
    for run in done[:-1]:
        _runs.pop(run.id, None)


def _reused(root, study, folder, revision):
    """Outputs of designs earlier runs of the same model (same revision, same variables) already built, keyed as this study keys them (OPT-059)."""
    from mtstudio.optimization import doe
    from mtstudio.optimization.mt_adapter import loads_revision, responses_needed
    if not revision:
        return {}
    targets = {v['target']: v['name'] for v in study['variables'] if v.get('target')}
    if len(targets) != len(study['variables']):
        return {}
    needed = responses_needed(study)
    needs_loads, loads = any(str(name).startswith('chk_') for name in needed), loads_revision(root, study.get('model'))
    if (study.get('fitted') or {}).get('mode') == 'every':
        return {}
    rows = {}
    for path in sorted((folder / 'runs').glob('*.json')) if (folder / 'runs').is_dir() else []:
        data = read_run(path)
        if not data or data.get('revision') != revision:
            continue
        if needs_loads and data.get('loads', '') != loads or ((data.get('study') or {}).get('fitted') or {}).get('mode') == 'every':
            continue   # stresses under other load cases, or solved with Fitted: not what this run measures
        theirs = {v['name']: v.get('target') for v in (data.get('study') or {}).get('variables') or []}
        if sorted(theirs.values()) != sorted(targets):
            continue
        for design in data.get('designs') or []:
            outputs = design.get('outputs') or {}
            if design.get('status') != 'ok' or not needed <= set(outputs) or any(v is None for v in outputs.values()):
                continue
            inputs = {targets[theirs[name]]: value for name, value in (design.get('inputs') or {}).items() if theirs.get(name) in targets}
            if len(inputs) == len(targets):
                rows[doe.key(study, inputs)] = {k: float(v) for k, v in outputs.items()}
    return rows


LONG_RUN = 10.0      # minutes: a check with Fitted expected to take longer is asked about first
_outlooks = {}       # (path, revision, loads, study ranges) -> what outlook() found, so Run after Check does not build again


def fitted_outlook(library_root, study):
    """What the check with Fitted means for this study, before it runs: None when no goal or limit is a stress. Else {'mode', 'count', 'most',
    'minutes' and 'least' for the check, 'every_minutes', 'long', 'coarse' (where Quick's cubes are too large), 'missing' (why Fitted cannot
    run)}. Builds the start, the design with every variable at its low end and the one at its high end, and makes one mesh."""
    from mtstudio.optimization import fitted_check
    from mtstudio.optimization.mt_adapter import loads_revision, make_evaluator, model_revision
    if not fitted_check.solid_names(study) or study.get('purpose') == 'robust':
        return None
    chosen = fitted_check.options(study.get('fitted'))
    path = study['model']
    key = json.dumps([str(library_root), path, model_revision(library_root, path), loads_revision(library_root, path), study['variables'], study.get('fixed')], sort_keys=True)
    if key not in _outlooks:
        build = make_evaluator(library_root, study, pool=False).build
        builds = []
        for name in ('baseline', 'low', 'high'):
            point = {v['name']: (v[name] if v['kind'] != 'choice' or name == 'baseline' else 0.0 if name == 'low' else float(len(v['options']) - 1)) for v in study['variables']}
            try:
                builds.append(({'baseline': 'start'}.get(name, name), build(point)))
            except Exception as error:   # noqa: BLE001  a range end that does not build is the search's to report; the start must
                if name == 'baseline':
                    raise ValueError(f'The start design does not build: {error}') from error
        found = fitted_check.outlook(library_root, path, builds)
        while len(_outlooks) > 16:
            _outlooks.pop(next(iter(_outlooks)))
        _outlooks[key] = found
    found, designs = _outlooks[key], study['doe']['samples'] + study['algorithm']['budget']
    out = {**chosen, 'coarse': found['coarse'], 'missing': found.get('missing', ''), 'designs': designs}
    if found.get('minutes') is not None:
        times = {'best': chosen['count'] + 1, 'every': designs, 'off': 0}[chosen['mode']]
        out.update(minutes=found['minutes'] * times, least=found['least'] * times, every_minutes=found['minutes'] * designs, every_least=found['least'] * designs,
                   most_minutes=found['minutes'] * ({'best': chosen['most'] + 1}.get(chosen['mode'], times)))
        out['long'] = out['minutes'] > LONG_RUN
    return out


def _agreed(library_root, clean, payload):
    """Refuse a run whose Fitted part is expected to be long, unless the person said yes to it (`long`)."""
    if payload.get('long') or (clean.get('fitted') or {}).get('mode') in (None, 'off'):
        return
    found = fitted_outlook(library_root, clean)
    if found and found.get('long'):
        raise ValueError(f"Solving with Fitted is expected to take about {found['least']:.0f} to {found['minutes']:.0f} minutes in this run. Confirm it first, check fewer designs, or turn the check off.")


def check_fitted(library_root, payload, function=None, store=None):
    """Check the best designs of a run that ended with Fitted (a run that was stopped, or one from before runs did this). payload: id, path, count,
    most, long. The designs and their numbers stay as they were; the answer is added beside them."""
    from mtstudio.optimization import fitted_check
    from mtstudio.optimization.mt_adapter import make_evaluator
    run_id, path = str(payload.get('id') or ''), str(payload.get('path') or '')
    chosen = fitted_check.options({'count': payload.get('count'), 'most': payload.get('most')})
    with _lock:
        busy = _active()
        if busy:
            raise ValueError(f"A run is already in progress on {busy['model']}. Cancel it or wait for it to finish.")
        snap = snapshot(run_id, path, store, library_root)
        if not fitted_check.solid_names(snap['study']):
            raise ValueError('No goal or limit of this run is a stress or a movement from Solid stress, so there is nothing to check with Fitted.')
        function = function or make_evaluator(library_root, normalise_study(snap['study']))
        current = getattr(function, 'revision', '')
        if snap.get('revision') and current and current != snap['revision'] or snap.get('loads') and getattr(function, 'loads', '') != snap['loads']:
            raise ValueError('The model or its load cases changed since this run, so its designs no longer describe it. Start a new run.')
    if function is not None and not payload.get('long') and getattr(function, 'build', None):
        _agreed(library_root, normalise_study({**snap['study'], 'fitted': chosen}), payload)
    with _lock:
        run = _runs.get(run_id)
        if run is None:
            run = Run.restore(snap, function, store=_dir(path, store, library_root) / 'runs')
            _runs[run.id] = run
        else:
            run.evaluator.function = function
        run.recheck(chosen)
        _beat(run)
    return {'id': run.id, 'state': run.state}


def start(library_root, study, function=None, store=None, long=False):
    """Start a run in the background. Only one run executes at a time. A study with a stress among its goals or limits has its best designs
    checked with Fitted at the end; `long`: the person agreed to the time that is expected to take."""
    from mtstudio.optimization import fitted_check
    from mtstudio.optimization.mt_adapter import make_evaluator
    clean = normalise_study(study)
    if fitted_check.solid_names(clean) and not clean.get('fitted') and not clean.get('purpose'):
        clean = normalise_study({**clean, 'fitted': {'mode': 'best'}})
    if function is None and clean.get('model'):
        problems = domain_problems(library_root, clean)
        if problems:
            raise ValueError('Fix the study first: ' + '; '.join(problems))
        _agreed(library_root, clean, {'long': long})
    with _lock:
        busy = _active()
        if busy:
            raise ValueError(f"A run is already in progress on {busy['model']} ({busy['count']} of {busy['budget']} designs). Cancel it or wait for it to finish.")
        _prune()
        function = function or make_evaluator(library_root, clean)
        folder = _dir(clean['model'], store, library_root) if clean.get('model') else None
        run = Run(clean, function, store=folder / 'runs' if folder else None)
        if folder is not None:
            run.evaluator.reuse(_reused(library_root, clean, folder, run.revision))
        run.state = 'pending'
        _runs[run.id] = run
        _beat(run)
        run.start()
    return {'id': run.id, 'state': run.state}


def _beat(run):
    """While a run goes, touch <id>.alive every few seconds: another Studio reading the same project can tell a run being made from a lost one."""
    if not run.store:
        return

    def loop():
        alive = run.store / f'{run.id}.alive'
        while run.state in {'pending', 'running'}:
            try:
                run.store.mkdir(parents=True, exist_ok=True)
                alive.write_text(json.dumps({'pid': os.getpid(), 'process': _PROCESS, 'time': time.time()}), encoding='utf-8')
            except OSError:
                pass
            time.sleep(5)
        try:
            alive.unlink()
        except OSError:
            pass
    threading.Thread(target=loop, daemon=True, name='optimisation-alive-' + run.id).start()


def _active():
    run = next((r for r in _runs.values() if r.state in {'pending', 'running'}), None)
    if run is None:
        return None
    return {'id': run.id, 'model': Path(str(run.study.get('model') or 'a model')).name, 'path': run.study.get('model'),
            'state': run.state, 'count': len(run.evaluator.designs), 'budget': run.evaluator.budget}


def active_run():
    """The run that is executing right now, or None."""
    return _active()


def _lost(data, path):
    """A run the file says is going but no Studio is making (OPT-001): reported as stopped, with every design it made kept."""
    if data.get('state') not in {'pending', 'running'} or data.get('id') in _runs:
        return data
    alive = path.with_name(f"{data['id']}.alive")
    try:
        beat = json.loads(alive.read_text(encoding='utf-8'))
        fresh = time.time() - alive.stat().st_mtime < ALIVE_SECONDS
        if fresh and beat.get('process') != _PROCESS and _process_alive(beat.get('pid'), beat.get('process')):
            return data   # another Studio on the same library is making it
    except (OSError, ValueError, AttributeError):
        pass
    return {**data, 'state': 'stopped', 'lost': True,
            'message': f"The Studio stopped while this run was going (a restart or an update). The {data.get('count', 0)} designs it made are kept: "
                       'continue it, keep it as it is, or delete it.'}


def _run_file(run_id, source_path, store=None, root=None):
    if not re.fullmatch(r'[0-9-]+', run_id or ''):
        raise ValueError('Unknown run')
    path = _dir(source_path, store, root) / 'runs' / f'{run_id}.json'
    if not path.is_file():
        raise ValueError('Unknown run')
    return path


def snapshot(run_id, source_path=None, store=None, root=None, since=0):
    if run_id in _runs:
        return _runs[run_id].snapshot(since)
    path = _run_file(run_id, source_path, store, root)
    data = read_run(path)
    if data is None:
        raise ValueError('Unknown run')
    return _lost(data, path)


def run_status(library_root, run_id, source_path, since=0, store=None):
    """snapshot() for the page: also says whether the model changed since the run measured it (OPT-014)."""
    from mtstudio.optimization.mt_adapter import loads_revision, model_revision
    data = snapshot(run_id, source_path, store, library_root, since)
    if data.get('state') not in {'pending', 'running'} and data.get('revision'):
        data['stale'] = model_revision(library_root, source_path) != data['revision'] or bool(data.get('loads')) and loads_revision(library_root, source_path) != data['loads']
    return data


def cancel(run_id, source_path=None, store=None, root=None):
    run = _runs.get(run_id)
    if not run:
        if source_path:   # a run the Studio lost is already stopped: nothing to cancel, and that is not an error
            data = snapshot(run_id, source_path, store, root)
            return {'id': run_id, 'state': data['state']}
        raise ValueError('Unknown run')
    run.cancel()
    return {'id': run_id, 'state': 'cancelling'}


def resume(library_root, payload, function=None, store=None):
    """Continue a run that ended, was stopped or was lost, with `extra` more designs (OPT-035). The designs made stay; the optimiser starts
    from them. A model changed since the run is refused unless `force`: the old designs would no longer describe it."""
    from mtstudio.optimization.mt_adapter import make_evaluator
    run_id, path = str(payload.get('id') or ''), str(payload.get('path') or '')
    extra = int(payload.get('extra') or 0)
    if not 1 <= extra <= 5000:
        raise ValueError('Say how many more designs to make (1 to 5000)')
    with _lock:
        busy = _active()
        if busy:
            raise ValueError(f"A run is already in progress on {busy['model']}. Cancel it or wait for it to finish.")
        run = _runs.get(run_id)
        if run is None:
            data = snapshot(run_id, path, store, library_root)
            function = function or make_evaluator(library_root, normalise_study(data['study']))
            run = Run.restore(data, function, store=_dir(path, store, library_root) / 'runs')
            _runs[run.id] = run
        elif function:
            run.evaluator.function = function
        current = getattr(run.evaluator.function, 'revision', '')
        if run.revision and current and current != run.revision and not payload.get('force'):
            raise ValueError('The model changed since this run, so its designs no longer describe it. Start a new run (designs that are the same '
                             'are not built again), or continue anyway.')
        if len(run.evaluator.designs) + extra > 5000:
            raise ValueError('A run holds at most 5000 designs. Start a new run instead.')
        run.revision = current or run.revision
        _beat(run)
        run.resume(extra)
    return {'id': run.id, 'state': run.state}


def delete_run(library_root, payload, store=None):
    """Delete a run's files (a run that is going cannot be deleted: stop it first)."""
    run_id, path = str(payload.get('id') or ''), str(payload.get('path') or '')
    run = _runs.get(run_id)
    if run and run.state in {'pending', 'running'}:
        raise ValueError('This run is going: stop it first.')
    target = _run_file(run_id, path, store, library_root)
    for name in (f'{run_id}.json', f'{run_id}.designs.jsonl', f'{run_id}.alive'):
        try:
            (target.parent / name).unlink()
        except OSError:
            pass
    _runs.pop(run_id, None)
    return {'id': run_id, 'deleted': True}


def list_runs(source_path, store=None, root=None):
    rows = {}
    folder = _dir(source_path, store, root) / 'runs'
    for path in sorted(folder.glob('*.json')) if folder.is_dir() else []:
        data = read_run(path)
        if not data:
            continue
        try:
            data = _lost(data, path)
            rows[data['id']] = {'id': data['id'], 'state': data['state'], 'count': data['count'], 'budget': data['budget'], 'started': data['started'],
                                'purpose': (data.get('study') or {}).get('purpose', ''), 'name': (data.get('study') or {}).get('name', '')}
        except KeyError:
            continue
    for run in _runs.values():
        if run.study.get('model') == source_path:
            rows[run.id] = {'id': run.id, 'state': run.state, 'count': len(run.evaluator.designs), 'budget': run.evaluator.budget, 'started': run.started,
                            'purpose': run.study.get('purpose', ''), 'name': run.study.get('name', '')}
    return sorted(rows.values(), key=lambda r: r['id'], reverse=True)


EXAMPLES = Path(__file__).with_name('examples.json')


def _study_files(store=None, root=None):
    if store or STORE or root is None:
        return list(Path(store or STORE or LEGACY_STORE).glob('*/study.json'))
    base = Path(root) / 'User Library'
    found = list(base.glob('*/Studies/optimise/*/study.json')) + list(base.glob('_studies/optimise/*/study.json'))
    have = {path.parent.name for path in found}
    for old in LEGACY_STORE.glob('*/study.json'):   # an older Studio's studies, for models of this library, until they are copied
        if old.parent.name in have:
            continue
        try:
            model = json.loads(old.read_text(encoding='utf-8')).get('model')
        except (OSError, ValueError):
            continue
        if model and (Path(root) / model).is_file():
            found.append(_dir(model, None, root) / 'study.json')
    return [path for path in found if path.is_file()]


def list_studies(store=None, root=None):
    """Every saved study, newest first: which model, how many designs its latest run made, and when (for "Continue a study")."""
    rows = []
    for path in _study_files(store, root):
        try:
            study = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        model = study.get('model')
        if not model:
            continue
        runs = [r for r in list_runs(model, store, root) if not r.get('purpose')]
        latest = runs[0] if runs else None
        rows.append({'model': model, 'name': study.get('name') or 'Study', 'variables': len(study.get('variables') or []),
                     'runs': len(runs), 'designs': latest['count'] if latest else 0, 'state': latest['state'] if latest else 'set up',
                     'when': latest['started'] if latest else path.stat().st_mtime})
    return sorted(rows, key=lambda row: row['when'] or 0, reverse=True)


PARAMETER = re.compile(r'^\s*parameter\s+[\w.]+(?:<[^>]*>)?\s+([A-Za-z_]\w*)', re.M)


def optimisable_models(library_root):
    """The User Library models a study can vary: those with at least one parameter. Parts inside a project's folders are marked,
    so the start page can keep them folded under their project. Read from the files' own `parameter` lines, without building anything."""
    base = Path(library_root) / 'User Library'
    rows = []
    for path in sorted(mt_files(base)) if base.is_dir() else []:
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
                     'part': in_parts(f'User Library/{relative.as_posix()}'), 'parameters': names})
    return rows


def examples():
    """The ready-made studies on small models ("Try an example"), each checked to build (tests/test_optimise_examples.py)."""
    return json.loads(EXAMPLES.read_text(encoding='utf-8'))


def try_example(example_id, store=None, root=None):
    """Save an example's study for its model, unless that model already has a study of its own (yours is never overwritten)."""
    example = next((row for row in examples() if row['id'] == example_id), None)
    if example is None:
        raise ValueError('Unknown example')
    existing = load_study(example['model'], store, root)
    if existing is not None:
        return {'model': example['model'], 'study': existing, 'kept': True}
    return {'model': example['model'], 'study': save_study(example['model'], example['study'], store, root), 'kept': False}


PREVIEWS_KEPT = 8
COMPARE_SECONDS = 20
COMPARE_BODIES = 40   # an assembly moves every part when one size changes (each leg follows the top): more than the live edit preview allows
_previews = {}   # (path, revision, values, compare) -> reply, the newest last: clicking back to a design does not build it again


def write_values(library_root, path, values, source=None):
    """The model's text with the design's values written in as its parameter defaults (in each parameter's own unit), as an edit would."""
    from mtstudio.optimization.mt_adapter import model_parameters
    source = source if source is not None else (Path(library_root) / path).read_text(encoding='utf-8')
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


_with_values = write_values


def _shown_rows(library_root, path, values, configuration=None):
    """The design's solids, built from the model's text as an edit is (so each body keeps the build the exact difference needs). A choice
    variable's configuration is made current first."""
    from mtstudio.studio.studio_source_editing import authored_workspace
    source = None
    if configuration:
        from mtstudio.studio.studio_configurations import apply_configuration
        source = apply_configuration(library_root, (Path(library_root) / path).read_text(encoding='utf-8'), {'name': str(configuration)})[0]
    source = write_values(library_root, path, values, source) if values else source
    rows = (authored_workspace(Path(library_root), path, source).get('wireframe') or {}).get('meshes') or []
    if not rows:
        raise ValueError('This design does not build: it has no solids to show')
    return rows


def _slim(row):
    return {key: row[key] for key in ('id', 'label', 'color', 'vertices', 'triangles', 'face_ends') if key in row}


def preview_design(library_root, payload):
    """One design of a study built to be looked at, not applied: its solids, and with `compare` the starting design's solids and the exact material
    removed and added between them. Built only when asked (a click on a design), never while a run explores; the last few are kept, for the
    model as it is now (an edit since builds it again, OPT-013). A design the run itself built is shown from the run's own build (OPT-052)."""
    from mtstudio.optimization import mt_adapter
    path = str(payload.get('path') or '')
    values = {str(key): float(value) for key, value in (payload.get('values') or {}).items()}
    compare = bool(payload.get('compare'))
    configuration = str(payload.get('configuration') or '') or None
    if not path:
        raise ValueError('A preview needs the model path')
    revision = mt_adapter.model_revision(library_root, path)
    key = json.dumps([path, revision, values, compare, configuration], sort_keys=True)
    if key in _previews:
        _previews[key] = _previews.pop(key)
        return _previews[key]
    kept = mt_adapter.RECENT.get(mt_adapter.values_key(path, revision, values)) if not compare and not configuration else None
    if kept:
        return {'path': path, 'meshes': kept, 'from_run': True}
    rows = _shown_rows(library_root, path, values, configuration)
    reply = {'path': path, 'meshes': [_slim(row) for row in rows]}
    if compare:
        from mtstudio.kernel.preview_difference import difference, own_frame
        start = _shown_rows(library_root, path, {})
        reply['baseline'] = [_slim(row) for row in start]
        # a part that only moved is drawn as moved (a ghost at its old place and an arrow), not as all removed and all added, and a part that moved
        # and changed is compared with its old shape put where it is now, so red and green are only material that changed (OPT-017)
        compared_start, compared_design, moved = own_frame(start, rows)
        reply['moved'] = moved
        # the exact difference rebuilds bodies from their recorded builds; a body made another way (a pattern, a list from a library class) has none,
        # so the bodies that have one are compared and the others are counted, rather than giving up on the whole model
        built = lambda items: [row for row in items if row.get('build')]
        found = {}
        worker = threading.Thread(target=lambda: found.update(difference(path, built(compared_start), built(compared_design), max_bodies=COMPARE_BODIES,
                                                                         budget=COMPARE_SECONDS - 2)), daemon=True)
        worker.start()
        worker.join(COMPARE_SECONDS)   # the colours are a bonus: a slow Boolean never holds the preview up (the design and the start are shown without them)
        reply['difference'] = {**(found if not worker.is_alive() and found else {'exact': False, 'why': f'the comparison took longer than {COMPARE_SECONDS} s'}),
                               'not_compared': max(len(start) - len(built(start)), len(rows) - len(built(rows)))}
    _previews[key] = reply
    while len(_previews) > PREVIEWS_KEPT:
        _previews.pop(next(iter(_previews)))
    return reply


_fits = {}


def surrogate(payload, store=None, root=None):
    """Fit (or reuse) response surfaces for a run and evaluate them.

    payload: path, id (run), method, optional points [{variable: value}], optional slice
    {x, y, fixed, size} giving a 2-D map of every modelled response (and how unsure a Gaussian-process fit is there), optional indices (Sobol).
    """
    from mtstudio.optimization import surrogate as sg
    snap = snapshot(payload['id'], payload.get('path'), store, root)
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
        unsure = model.uncertainty(rows)
        if unsure:
            out['uncertainty'] = unsure
    if payload.get('slice'):
        s = payload['slice']
        size = min(max(int(s.get('size', 25)), 5), 60)
        fixed = {n: float(s['fixed'][n]) for n in names if n not in (s['x'], s['y'])}
        rows, xs, ys = sg.grid(snap['study'], s['x'], s['y'], fixed, size)
        flat = model.predict(rows)
        out['slice'] = {'xs': xs, 'ys': ys, 'values': {r: [v[i * size:(i + 1) * size] for i in range(size)] for r, v in flat.items()}}
        unsure = model.uncertainty(rows)
        if unsure:
            out['slice']['uncertainty'] = {r: [v[i * size:(i + 1) * size] for i in range(size)] for r, v in unsure.items()}
    if payload.get('indices'):
        out['indices'] = sg.sobol_indices(model, snap['study'])
    return out


def _restored(design):
    from mtstudio.optimization.runner import _restored as restored
    return restored(design)


def verify(library_root, payload, function=None, store=None):
    """Build one what-if point on the real model and add it to a finished run as a ``verify`` design.

    payload: id (run), path, inputs {variable: value}. Returns the new design's id and the run. The build runs outside the lock, so a Run press
    or another request is answered meanwhile (OPT-007).
    """
    from mtstudio.optimization.algorithms import _point
    from mtstudio.optimization.mt_adapter import make_evaluator
    with _lock:
        if _active():
            raise ValueError('A run is in progress. Wait for it to finish, then check the point.')
        run = _runs.get(payload['id'])
        if run is None:
            snap = snapshot(payload['id'], payload.get('path'), store, library_root)
            run = Run.restore(snap, function or make_evaluator(library_root, normalise_study(snap['study'])),
                              store=_dir(snap['study']['model'], store, library_root) / 'runs' if snap['study'].get('model') else None)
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
    run._save()
    return {'design': design['id'], 'run': run.snapshot()}


def robust(library_root, payload, function=None, store=None):
    """"How sure?" (OPT-039): build `samples` designs scattered inside a tolerance around one design (each variable +/- its tolerance, in its own
    unit, or +/- `share` of its range) and report the share that still meets every limit. Runs as a run of its own (purpose robust), so it shows
    progress, can be stopped and is kept."""
    snap = snapshot(str(payload.get('id') or ''), payload.get('path'), store, library_root)
    study = snap['study']
    design = next((d for d in snap['designs'] if d['id'] == int(payload.get('design') or 0)), None)
    if design is None:
        raise ValueError('Pick a design of this run first')
    samples = int(payload.get('samples') or 20)
    if not 4 <= samples <= 200:
        raise ValueError('Use 4 to 200 samples')
    share = float(payload.get('share') or 0.02)
    tolerances = payload.get('tolerances') or {}
    variables, fixed = [], list(study.get('fixed') or [])
    for v in study['variables']:
        centre = float(design['inputs'][v['name']])
        width = float(tolerances.get(v['name'], share * (v['high'] - v['low']))) if v['kind'] in {'real', 'int'} else 0.0
        if v['kind'] == 'real' and width > 0:
            low, high = max(v['low'], centre - width), min(v['high'], centre + width)   # inside the study's range, so inside the model's
            if high > low:
                variables.append({**v, 'low': low, 'high': high, 'baseline': centre})
            else:
                fixed.append({'name': v['name'], 'target': v['target'], 'value': centre})
        elif v['kind'] == 'choice':   # a listed value is exact: the design's own is kept
            fixed.append({'name': v['name'], 'target': 'configuration', 'value': v['options'][int(round(centre))]})
        else:
            fixed.append({'name': v['name'], 'target': v['target'], 'value': int(round(centre)) if v['kind'] == 'int' else centre})
    if not variables:
        raise ValueError('No variable of this design can vary: give a tolerance to a variable with a range')
    robust_study = {**study, 'name': f"How sure: design {design['id']}", 'purpose': 'robust', 'about': {'run': snap['id'], 'design': design['id']},
                    'fitted': None, 'variables': variables, 'fixed': fixed, 'doe': {'method': 'random', 'samples': samples, 'seed': int(payload.get('seed') or 7)},
                    'algorithm': {'method': 'none', 'budget': 0, 'population': 4, 'seed': 1}}
    return start(library_root, normalise_study(robust_study), function=function, store=store)


def robust_summary(snap):
    """The share of the samples of a "How sure?" run that meet every limit, with the worst value of each limit."""
    designs = [d for d in snap.get('designs') or [] if d.get('status') == 'ok']
    if not designs:
        return {'samples': 0}
    worst = {}
    for c in snap['study'].get('constraints') or []:
        values = [d['outputs'].get(c['response']) for d in designs if d['outputs'].get(c['response']) is not None]
        if values:
            worst[c['response']] = max(values) if c['op'] == '<=' else min(values)
    return {'samples': len(designs), 'feasible': sum(1 for d in designs if d.get('feasible')), 'share': sum(1 for d in designs if d.get('feasible')) / len(designs),
            'worst': worst, 'failed': len(snap.get('designs') or []) - len(designs)}


_checks = {}


def check_study(library_root, payload):
    """"Check the study" before Run (OPT-057): ranges against the model's allowed values, then (in the background) one build of the start
    design for the time a design takes and an estimate for the whole run, and, with `ends`, each variable built at both ends of its range."""
    study = normalise_study({**(payload.get('study') or {}), 'model': payload.get('path') or (payload.get('study') or {}).get('model')})
    problems = domain_problems(library_root, study)
    check_id = f'{time.time():.3f}'
    state = {'id': check_id, 'state': 'running', 'problems': problems, 'designs': study['doe']['samples'] + study['algorithm']['budget'],
             'ends': [], 'seconds': None}
    _checks.clear()
    _checks[check_id] = state

    def work():
        from mtstudio.optimization.mt_adapter import make_evaluator
        try:
            function = make_evaluator(library_root, {**study, 'fitted': None})   # one design of the search; the time Fitted takes comes below
            base = {v['name']: v['baseline'] for v in study['variables']}
            began = time.perf_counter()
            function(base)
            state['seconds'] = round(time.perf_counter() - began, 2)
            parallel = study['algorithm'].get('parallel', 1)
            state['estimate_seconds'] = round(state['seconds'] * state['designs'] / parallel, 1)
            state['fitted'] = fitted_outlook(library_root, study)
            if payload.get('ends'):
                for v in study['variables'][:8]:
                    for end in ('low', 'high'):
                        value = v[end] if v['kind'] != 'choice' else (0.0 if end == 'low' else float(len(v['options']) - 1))
                        try:
                            function({**base, v['name']: value})
                            state['ends'].append({'variable': v['name'], 'end': end, 'value': value, 'ok': True})
                        except Exception as error:   # noqa: BLE001  a range end that does not build is what this check is for
                            state['ends'].append({'variable': v['name'], 'end': end, 'value': value, 'ok': False, 'error': str(error)[:240]})
            state['state'] = 'done'
        except Exception as error:   # noqa: BLE001
            state['state'], state['error'] = 'failed', f'The start design does not build: {error}'[:400]
    threading.Thread(target=work, daemon=True, name='optimisation-check').start()
    return state


def check_status(check_id):
    found = _checks.get(str(check_id))
    if not found:
        raise ValueError('Unknown check')
    return found


def apply_design(library_root, payload):
    """Write a design's values into the model's configuration defaults, as an unsaved draft.

    payload: source_path, source (the current draft), values {parameter name: expression text}, optional configuration (a choice variable's
    option: that configuration is made current first). Returns the final draft workspace, the same shape as a single configuration edit.
    """
    from mtstudio.studio.studio_configuration import edit_configuration
    values = payload.get('values') or {}
    if not values and not payload.get('configuration'):
        raise ValueError('No values to apply')
    source, result = payload['source'], None
    if payload.get('configuration'):
        from mtstudio.studio.studio_configurations import apply_configuration
        source = apply_configuration(library_root, source, {'name': payload['configuration']})[0]
        if not values:
            from mtstudio.studio.studio_library_workspace import library_workspace
            return {**library_workspace(library_root, payload['source_path'], source_override=source), 'source': source}
    for name, text in values.items():
        result = edit_configuration(library_root, {'source': source, 'source_path': payload['source_path'],
                                                   'parameter': name, 'expression': str(text)})
        source = result['source']
    return result


def stop_all():
    """Stop every run going (the agents' Stop)."""
    for run in list(_runs.values()):
        if run.state in {'pending', 'running'}:
            run.cancel()


def wait_idle(timeout=60):
    """Test helper: block until no run is executing."""
    end = time.time() + timeout
    while time.time() < end and any(r.state in {'pending', 'running'} for r in _runs.values()):
        time.sleep(0.05)


# --- the Studio server's routes (/api/optimization/<name>) --------------------------------------------------------------------------------

def handle_get(library_root, name, query):
    """GET /api/optimization/<name>: one place for every read, so a new one needs no change in the server."""
    from mtstudio.optimization.mt_adapter import model_parameters
    path = query.get('path', [''])[0]
    if name == 'parameters':
        return model_parameters(library_root, path)
    if name == 'study':
        return {'study': load_study(path, root=library_root)}
    if name == 'runs':
        return {'runs': list_runs(path, root=library_root)}
    if name == 'active':
        return {'run': active_run()}
    if name == 'studies':
        return {'studies': list_studies(root=library_root), 'examples': [{'id': row['id'], 'title': row['title'], 'model': row['model']} for row in examples()],
                'models': optimisable_models(library_root)}
    if name == 'run':
        data = run_status(library_root, query.get('id', [''])[0], path, int(query.get('since', ['0'])[0] or 0))
        if (data.get('study') or {}).get('purpose') == 'robust':
            data['robust'] = robust_summary(snapshot(data['id'], path, root=library_root)) if data.get('since') else robust_summary(data)
        return data
    if name == 'check':
        return check_status(query.get('id', [''])[0])
    raise LookupError('Unknown endpoint')


POST_ROUTES = ('study', 'start', 'example', 'preview', 'cancel', 'apply', 'surrogate', 'verify', 'resume', 'delete', 'check', 'robust', 'report', 'fitted', 'outlook')


def handle_post(library_root, name, payload):
    """POST /api/optimization/<name>."""
    if name == 'apply':
        return apply_design(library_root, payload)
    if name == 'surrogate':
        return surrogate(payload, root=library_root)
    if name == 'verify':
        return verify(library_root, payload)
    if name == 'study':
        return {'study': save_study(payload['path'], payload['study'], root=library_root)}
    if name == 'start':
        return start(library_root, payload['study'], long=bool(payload.get('long')))
    if name == 'outlook':   # before a run: how long the check with Fitted takes, and whether Quick can be trusted here
        return {'found': fitted_outlook(library_root, normalise_study(payload['study']))}
    if name == 'fitted':   # the best designs of a run that ended, checked with Fitted
        return check_fitted(library_root, payload)
    if name == 'preview':   # a design shown in 3D without being applied (and compared with the start)
        return preview_design(library_root, payload)
    if name == 'example':   # Try an example: its study, saved for its model unless that model has one
        return try_example(str(payload.get('id') or ''), root=library_root)
    if name == 'resume':
        return resume(library_root, payload)
    if name == 'delete':
        return delete_run(library_root, payload)
    if name == 'check':
        return check_study(library_root, payload)
    if name == 'robust':
        return robust(library_root, payload)
    if name == 'report':
        from mtstudio.optimization.report import write_report
        return write_report(library_root, payload)
    if name == 'cancel':
        return cancel(payload['id'], payload.get('path'), root=library_root)
    raise LookupError('Unknown endpoint')
