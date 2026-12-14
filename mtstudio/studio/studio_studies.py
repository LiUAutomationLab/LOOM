"""Save what a workspace ran as a study: an instance of the library class that says what the run was (LIBRARY_ROOTS.md 3.6, step 4).

Each workspace keeps working as before. When a person presses Save as study, `save` builds a record for that workspace's
latest run and writes it to `User Library/<project>/Studies/<id>.instance.json`, checked against its class by
`mt_instances.check_instance`. Nothing is saved without that press, so a project does not fill up with every run.

    optimise   Optimization.Problem.OptimizationProblem   from the saved run (output/optimization/.../runs/<id>.json)
    motion     Analysis.Dynamics.MotionStudy              from the last drop or sweep of the model, kept here in memory
    flight     Analysis.Fluids.FlightPerformance          from the last glide of the model, kept here in memory
    beam       Analysis.Structural.StaticAnalysis         from the newest structure.frame measurements in the project's evidence
    forming    Optimization.Surrogates.Surrogate          from output/forming/result.json
    twin       Robotics.Twins.RobotTwin                   from the twin's current state
"""
from __future__ import annotations

import hashlib
import re
import json
from pathlib import Path
import threading

from mtstudio.language import mt_instances

WORKSPACES = ('optimise', 'motion', 'flight', 'beam', 'forming', 'twin')
_LAST: dict[tuple[str, str], dict] = {}
_LOCK = threading.Lock()
LIST_LIMIT = 2000      # longer lists in `data` keep their first rows and say how many there were
TEXT_LIMIT = 4000


def remember(workspace: str, source_path: str, payload: dict, result: dict) -> None:
    """Keep a workspace's latest answer for one model, so Save as study can save it. Called by the server after each run."""
    with _LOCK:
        _LAST[(workspace, str(source_path or ''))] = {'payload': dict(payload or {}), 'result': result}


def compact(value, depth: int = 0):
    """`data` as it is kept: long lists cut to their first LIST_LIMIT rows (with the full count), long text cut, meshes left out."""
    if isinstance(value, dict):
        return {key: compact(item, depth + 1) for key, item in value.items() if key not in {'meshes', 'mesh', 'vertices', 'triangles', 'faces'}}
    if isinstance(value, list):
        if len(value) > LIST_LIMIT:
            return {'first': [compact(item, depth + 1) for item in value[:LIST_LIMIT]], 'count': len(value)}
        return [compact(item, depth + 1) for item in value]
    if isinstance(value, str) and len(value) > TEXT_LIMIT:
        return value[:TEXT_LIMIT] + ' ...'
    return value


def project_of(source_path: str) -> str | None:
    parts = Path(str(source_path or '')).parts
    return parts[1] if len(parts) > 2 and parts[0] == 'User Library' else None


def _about(root: Path, source_path: str) -> dict | None:
    if not source_path:
        return None
    path = Path(root) / source_path
    revision = hashlib.sha1(path.read_bytes()).hexdigest()[:12] if path.is_file() else ''
    return {'model': source_path, 'revision': revision}


def _model_part(about: dict | None, idealisation: str) -> dict:
    values = {'idealisation': idealisation}
    if about:
        values.update(design=about['model'], revision=about['revision'])
    return mt_instances.make('Analysis.Interfaces.AnalysisModel', values)


def _quantities(pairs: dict) -> str:
    return '; '.join(f'{key} {value:g}' if isinstance(value, (int, float)) and not isinstance(value, bool) else f'{key} {value}'
                     for key, value in pairs.items() if value is not None)


def _result_part(run: str, status: str, quantities: dict) -> dict:
    return mt_instances.make('Analysis.Interfaces.AnalysisResult', {'run': run, 'status': status, 'quantities': _quantities(quantities)})


def _last(workspace: str, source_path: str) -> dict:
    with _LOCK:
        found = _LAST.get((workspace, str(source_path or '')))
    if not found:
        raise ValueError(f'Run {workspace} on this model first: there is nothing to save yet.')
    return found


def optimise_record(root: Path, source_path: str, run_id: str | None) -> dict:
    from mtstudio.optimization import manager
    runs = manager.list_runs(source_path)
    if not runs:
        raise ValueError('This model has no optimisation run to save yet.')
    run_id = run_id or max(runs, key=lambda row: str(row.get('started') or ''))['id']   # the newest run
    snapshot = manager.snapshot(run_id, source_path)
    study = snapshot.get('study') or {}
    designs = snapshot.get('designs') or []
    feasible = [d for d in designs if d.get('feasible') and d.get('status') == 'done']
    best = min(feasible, key=lambda d: d.get('rank', 0)) if feasible else None
    algorithm, doe = study.get('algorithm') or {}, study.get('doe') or {}
    parts = {
        'variables': [mt_instances.make('Optimization.Problem.DesignVariable',
                                        {'parameter': v['name'], 'kind': v.get('kind', 'real'), 'lower': v['low'], 'upper': v['high'],
                                         **({'baseline': v['baseline']} if isinstance(v.get('baseline'), (int, float)) else {})})
                      for v in study.get('variables', [])],
        'objectives': [mt_instances.make('Optimization.Problem.Objective', {'quantity': o['response'], 'goal': o['goal']}) for o in study.get('objectives', [])],
        'constraints': [mt_instances.make('Optimization.Problem.Constraint', {'quantity': c['response'], 'comparison': c['op'], 'limit': c['value']})
                        for c in study.get('constraints', [])],
        'sampling': mt_instances.make('Optimization.DOE.SamplingPlan', {key: doe[key] for key in ('method', 'samples', 'seed') if key in doe}),
        'optimizer': mt_instances.make('Optimization.Optimizers.Optimizer',
                                       {'method': algorithm.get('method', 'nsga2'), 'maximumEvaluations': algorithm.get('budget', snapshot.get('budget', 1)),
                                        **({'population': algorithm['population']} if 'population' in algorithm else {}),
                                        **({'seed': algorithm['seed']} if 'seed' in algorithm else {})}),
        'evaluator': mt_instances.make('Optimization.Interfaces.Evaluator',
                                       {'inputs': ', '.join(v['name'] for v in study.get('variables', [])),
                                        'outputs': ', '.join(study.get('responses', [])), 'source': source_path}),
        'result': mt_instances.make('Optimization.Interfaces.StudyResult',
                                    {'runs': f'{len(designs)} designs, {len(feasible)} feasible', 'status': snapshot.get('state', ''),
                                     'best': json.dumps(best.get('inputs', {})) if best else ''}),
    }
    return mt_instances.make('Optimization.Problem.OptimizationProblem', {'budget': max(1, int(snapshot.get('budget') or algorithm.get('budget') or 1))},
                             parts, title=study.get('name') or Path(source_path).stem, source='optimise', run=run_id, about=_about(root, source_path),
                             data={'run': snapshot, 'best': best})   # the whole run (about 100 kB): the study opens even after output/ loses it


def motion_record(root: Path, source_path: str) -> dict:
    found = _last('motion', source_path)
    payload, result = found['payload'], found['result']
    mode = payload.get('mode') or 'drop'
    if mode not in {'drop', 'sweep'}:
        raise ValueError('Run a drop or a joint sweep first: finding the joints is not a study.')
    about = _about(root, source_path)
    summary = {key: value for key, value in result.items() if isinstance(value, (int, float, str, bool)) and key not in {'source_path'}}
    values = {'kind': mode, **({'joint': str(payload.get('joint'))} if mode == 'sweep' and payload.get('joint') else {})}
    parts = {'model': _model_part(about, 'rigid bodies'), 'result': _result_part(mode, 'done', summary)}
    return mt_instances.make('Analysis.Dynamics.MotionStudy', values, parts, title=f'{Path(source_path).stem} {mode}', source='motion', about=about,
                             data=compact({'options': payload.get('options'), 'result': result}))


def flight_record(root: Path, source_path: str) -> dict:
    found = _last('flight', source_path)
    result = found['result']
    launch, summary = result.get('launch') or {}, result.get('summary') or {}
    about = _about(root, source_path)
    values = {'regime': 'glide', 'velocity': launch.get('speed'), 'angle': launch.get('angle'), 'height': launch.get('height'),
              'elevator': launch.get('elevator'), 'duration': launch.get('duration')}
    quantities = {key: summary.get(key) for key in ('distance_m', 'time_s', 'highest_m', 'distance_per_height', 'landing_speed_m_s', 'verdict')}
    parts = {'model': _model_part(about, 'glider'), 'result': _result_part('glide', 'landed' if summary.get('landed') else 'flying', quantities)}
    return mt_instances.make('Analysis.Fluids.FlightPerformance', {k: v for k, v in values.items() if v is not None}, parts,
                             title=f'{Path(source_path).stem} glide', source='flight', about=about,
                             data=compact({key: result.get(key) for key in ('launch', 'summary', 'trim', 'columns', 'samples')}))


def beam_record(root: Path, source_path: str) -> dict:
    from mtstudio.harness import ledger
    project = project_of(source_path)
    if not project:
        raise ValueError('The beam check keeps its results in a User Library project; open a model inside one.')
    rows = [r for r in ledger.read(root, project, kind='computed', source_path=source_path, limit=400)
            if (r.get('provenance') or {}).get('evaluator') == 'structure.frame']
    if not rows:
        raise ValueError('Run the structure.frame check on this model first (Agents > verify): there is no beam result to save.')
    newest = rows[0].get('run')
    rows = [r for r in rows if r.get('run') == newest]
    args = (rows[0].get('provenance') or {}).get('args') or {}
    about = rows[0].get('subject') and {'model': source_path, 'revision': rows[0]['subject'].get('revision', '')}
    quantities = {r['quantity']: r.get('value') for r in rows}
    parts = {'model': _model_part(about, 'frame of beams'), 'result': _result_part(newest or '', 'done', quantities)}
    return mt_instances.make('Analysis.Structural.StaticAnalysis', {'method': 'frame'}, parts, title=f'{Path(source_path).stem} {args.get("case", "frame")}',
                             source='beam', about=about, data=compact({'args': args, 'measurements': rows}))


def forming_record(root: Path) -> dict:
    from mtstudio.forming import manager
    path = Path(manager.FOLDER) / 'result.json'
    if not path.is_file():
        raise ValueError('Train the forming model first: there is no result to save yet.')
    result = json.loads(path.read_text(encoding='utf-8'))
    cases, nrmse = result.get('cases'), result.get('nrmse')
    count = len(cases) if isinstance(cases, list) else cases
    error = '; '.join(f'{key} {value:.3g}' for key, value in nrmse.items() if isinstance(value, (int, float))) if isinstance(nrmse, dict) else str(nrmse)
    runs = mt_instances.make('Optimization.Interfaces.StudyResult', {'runs': f'{count} cases', 'status': 'done', 'best': f'NRMSE {error}'})
    trees = (result.get('config') or {}).get('trees')
    return mt_instances.make('Optimization.Surrogates.Surrogate', {'kind': 'random forest'}, {'runs': runs},
                             title=f'Dieless folding surrogate, {count} cases' + (f', {trees} trees' if trees else ''),
                             source='forming', data={'result': result})   # the whole result (about 40 kB): the study shows itself even after a new training


def twin_record() -> dict:
    from mtstudio.robotics.twin import TWIN
    state = TWIN.state()
    controller = mt_instances.make('Robotics.Interfaces.ControllerInterface', {'jointValues': json.dumps(state.get('q')), 'state': str(state.get('robot_mode') or state.get('error') or '')})
    return mt_instances.make('Robotics.Twins.RobotTwin', {'source': state.get('source') or 'sim', 'arm': str(state.get('model') or '')},
                             {'controller': controller}, title=f'{state.get("model") or "Robot"} twin', source='twin',
                             data=compact({key: state.get(key) for key in ('model', 'arm', 'time', 'q', 'tcp', 'tcp_pose', 'speed', 'connected')}))


def build(root: Path, workspace: str, source_path: str = '', run: str | None = None) -> dict:
    if workspace == 'optimise':
        return optimise_record(root, source_path, run)
    if workspace == 'motion':
        return motion_record(root, source_path)
    if workspace == 'flight':
        return flight_record(root, source_path)
    if workspace == 'beam':
        return beam_record(root, source_path)
    if workspace == 'forming':
        return forming_record(root)
    if workspace == 'twin':
        return twin_record()
    raise ValueError(f'A study is saved from {", ".join(WORKSPACES)}, not {workspace!r}')


def save(root: Path, payload: dict) -> dict:
    """POST /api/studies/save {workspace, path, project?, title?, run?}: save the workspace's latest run as a study of the project."""
    from mtstudio.harness.brief import project_folder
    root = Path(root)
    workspace, source_path = str(payload.get('workspace') or ''), str(payload.get('path') or payload.get('source_path') or '')
    record = build(root, workspace, source_path, payload.get('run'))
    if payload.get('title'):
        record['title'] = str(payload['title'])[:120]
    project = payload.get('project') or project_of(source_path)
    if not project:
        raise ValueError('Choose the User Library project to keep the study in.')
    path = mt_instances.save_instance(root, project_folder(root, project), record)
    return {'saved': path.resolve().relative_to(root.resolve()).as_posix(), 'class': record['class'], 'title': record.get('title')}


OPENS_IN = {'optimise': 'Optimise', 'motion': 'Motion', 'flight': 'Flight', 'forming': 'Forming', 'twin': 'Robot twin'}   # beam has no screen of its own


def read(root: Path, project: str, name: str) -> dict:
    """GET /api/studies/read?project=&name=: one saved study, checked again against today's classes, and whether its model changed since."""
    from mtstudio.harness.brief import project_folder
    from mtstudio.language.kg2_methods import compile_catalog
    root = Path(root)
    folder = project_folder(root, project) / mt_instances.FOLDER
    if not re.fullmatch(r'[^/\\:*?"<>|]+\.instance\.json', str(name or '')):
        raise ValueError('Name a study file of the project, such as glide.instance.json')
    path = folder / name
    if not path.is_file():
        raise ValueError(f'The project {project} has no study {name}')
    record = json.loads(path.read_text(encoding='utf-8'))
    about = record.get('about') or {}
    model = about.get('model')
    now = _about(root, model) if model else None
    changed = None if not model else ('missing' if not (root / model).is_file() else now['revision'] != about.get('revision'))
    catalog = compile_catalog(root)
    view = mt_instances.class_index(catalog).get(record.get('class'), {})
    units = {key: mt_instances.unit_of(row) for key, row in view.get('parameters', {}).items() if mt_instances.unit_of(row)}
    return {'path': f'{project}/{mt_instances.FOLDER}/{name}', 'record': record, 'units': units,   # the unit a plain number in values is in
            'problems': mt_instances.check_instance(catalog, record),   # a class may have changed since it was saved
            'model_changed': changed, 'opens_in': OPENS_IN.get(record.get('source'))}


def listing(root: Path, project: str) -> dict:
    """GET /api/studies?project=: the project's saved studies, newest first, without their data."""
    from mtstudio.harness.brief import project_folder
    rows = mt_instances.load_instances(project_folder(Path(root), project))
    return {'studies': [{key: row.get(key) for key in ('path', 'id', 'title', 'class', 'source', 'created', 'about', 'problems')} for row in rows]}
