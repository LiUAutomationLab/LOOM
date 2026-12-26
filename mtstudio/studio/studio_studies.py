"""Save what a workspace ran as a study: an instance of the library class that says what the run was (LIBRARY_ROOTS.md 3.6, step 4).

Each workspace keeps working as before. When a person presses Save as study, `save` builds a record for that workspace's
latest run and writes it to `User Library/<project>/Studies/<id>.instance.json`, checked against its class by
`mt_instances.check_instance`. Nothing is saved without that press, so a project does not fill up with every run.

    optimise   Optimization.Problem.OptimizationProblem   from the saved run (<project>/Studies/optimise/<model>/runs/<id>.json)
    motion     Simulation.Dynamics.MotionStudy              from the last drop or sweep of the model, kept here in memory
    flight     Simulation.Fluids.FlightPerformance          from the last glide of the model, kept here in memory
    beam       Simulation.Structural.StaticAnalysis         from the newest structure.frame measurements in the project's evidence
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

WORKSPACES = ('optimise', 'motion', 'flight', 'beam', 'solid', 'large', 'buckling', 'thermal', 'thermal-stress', 'heat-over-time', 'forming', 'twin')
_LAST: dict[tuple[str, str], dict] = {}
_LOCK = threading.Lock()
LIST_LIMIT = 2000      # longer lists in `data` keep their first rows and say how many there were
TEXT_LIMIT = 4000


def remember(workspace: str, source_path: str, payload: dict, result: dict, root: Path | None = None) -> None:
    """Keep a workspace's latest answer for one model, so Save as study can save it. Called by the server after each run.
    The model's revision and parameter values are read now, when the run was made (audit SIM-030), not when Save is pressed."""
    about = _about(Path(root), source_path) if root is not None and source_path else None
    with _LOCK:
        _LAST[(workspace, str(source_path or ''))] = {'payload': dict(payload or {}), 'result': result, 'about': about}


def compact(value, depth: int = 0):
    """`data` as it is kept: long lists cut to their first LIST_LIMIT rows (with the full count), long text cut, meshes left out."""
    if isinstance(value, dict):
        return {key: compact(item, depth + 1) for key, item in value.items()
                if key not in {'meshes', 'mesh', 'vertices', 'triangles', 'faces'} or (key == 'mesh' and isinstance(item, str))}      # a part's name is kept: a picked point or load needs it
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


PARAMETER = re.compile(r'^\s*parameter\s+\w+\s+(\w+)\b[^;]*?\bdefault\s+([^;]+);', re.M)


def _about(root: Path, source_path: str) -> dict | None:
    """The model, its revision (a hash of the file) and its parameter values as written (audit SIM-054)."""
    if not source_path:
        return None
    path = Path(root) / source_path
    data = path.read_bytes() if path.is_file() else b''
    revision = hashlib.sha1(data).hexdigest()[:12] if data else ''
    values = '; '.join(f'{name} = {" ".join(value.split())}' for name, value in PARAMETER.findall(data.decode('utf-8', 'replace')))[:TEXT_LIMIT]
    return {'model': source_path, 'revision': revision, 'parameters': values}


def _run_about(root: Path, source_path: str, found: dict) -> dict | None:
    """The about of the run itself; if the model was saved again since, the record says so."""
    about = dict(found.get('about') or _about(root, source_path) or {}) or None
    if about:
        now = _about(root, source_path)
        if now and now['revision'] != about.get('revision'):
            about['changed_since_run'] = True
    return about


def _model_part(about: dict | None, idealisation: str) -> dict:
    values = {'idealisation': idealisation}
    if about:
        values.update(design=about['model'], revision=about['revision'])
        if about.get('parameters'):
            values['parameters'] = about['parameters']
    return mt_instances.make('Simulation.Interfaces.AnalysisModel', values)


def _quantity_parts(rows: list) -> list:
    """Each answer as a ResultQuantity with its unit (audit SIM-037): rows of (name, value, unit, location)."""
    out = []
    for name, value, unit, location in rows:
        if value is None or isinstance(value, bool):
            continue
        record = {'name': str(name), 'value': float(value), 'unit': str(unit or '')}
        if location:
            record['location'] = str(location)
        out.append(mt_instances.make('Simulation.Interfaces.ResultQuantity', record))
    return out


def _motion_answers(mode: str, result: dict, joint: str | None) -> tuple[dict, list]:
    """(short quantities for the result text, ResultQuantity rows) from a motion run's summary (audit SIM-028)."""
    summary = result.get('summary') or {}
    rows = [('mass', summary.get('mass_kg'), 'kg', ''), ('parts_without_material', summary.get('parts_without_material'), 'count', '')]
    short = {'verdict': summary.get('verdict')}
    if mode == 'drop':
        rows += [('tilt', summary.get('tilt_deg'), 'deg', 'base'), ('settled_time', summary.get('settled_s'), 's', ''), ('com_drop', summary.get('com_drop_m'), 'm', ''),
                 ('peak_floor_force', summary.get('peak_floor_force_n'), 'N', 'floor'), ('peak_force_per_weight', summary.get('peak_force_per_weight'), 'ratio', 'floor')]
        short.update(tilt_deg=summary.get('tilt_deg'), settled_s=summary.get('settled_s'))
    elif mode == 'sweep':
        for row in summary.get('peaks') or []:
            unit = row.get('unit') or ''
            rows += [('peak_load', row.get('peak'), unit, row.get('joint')), ('hold_load', row.get('hold'), unit, row.get('joint'))]
            if row.get('joint') == joint:
                short.update(peak=row.get('peak'), hold=row.get('hold'), unit=unit)
    elif mode == 'motors':
        for row in summary.get('motors') or []:
            rows += [('reached', row.get('reached'), row.get('unit'), row.get('joint')), ('peak_motor_load', row.get('peak'), row.get('peak_unit'), row.get('joint'))]
        short.update(contacts=len(summary.get('contacts') or []))
    elif mode == 'graphs':
        for one in result.get('followed') or []:
            top = lambda key: max((abs(v) for v in one[key] if v is not None), default=None)
            rows += [('peak_speed', top('speed'), f"{one['unit']}/s", one['label']), ('peak_acceleration', top('acceleration'), f"{one['unit']}/s2", one['label']), ('path_length', one.get('travel'), 'm', one['label'])]
            short.setdefault('peak_speed', top('speed'))
        rows.append(('change_with_half_the_frames', result.get('change'), 'ratio', 'settled' if result.get('settled') else 'NOT settled: above 0.02'))
    elif mode == 'forces':
        for one in result.get('rows') or []:
            rows += [('peak_joint_force', one.get('peak_force'), 'N', one['joint']), ('peak_joint_torque', one.get('peak_torque'), 'N m', one['joint'])]
        for one in result.get('motors') or []:
            unit = 'N m' if one['type'] == 'revolute' else 'N'
            rows += [('peak_motor_load', one.get('peak'), unit, one['joint']), ('peak_motor_power', one.get('peak_power'), 'W', one['joint'])]
        rows += [('change_with_half_the_time_step', summary.get('step_change'), 'ratio', 'settled' if summary.get('settled') else 'NOT settled: above 0.02'), ('rings', summary.get('rings'), 'count', '')]
        short.update(peak_joint_force=max((one['peak_force'] for one in result.get('rows') or []), default=None))
    elif mode == 'swept':
        rows += [('swept_volume', result.get('volume_m3'), 'm3', result.get('part')), ('part_volume', result.get('part_volume_m3'), 'm3', result.get('part')), ('parts_hit', len(result.get('hits') or []), 'count', ''),
                 ('change_with_larger_cells', result.get('change'), 'ratio', 'settled' if result.get('settled') else 'NOT settled: above 0.03')]
        short.update(volume_m3=result.get('volume_m3'), hits=len(result.get('hits') or []))
    elif mode == 'clashes':
        rows += [('clashes', len(summary.get('clashes') or result.get('clashes') or []), 'count', ''), ('poses', summary.get('poses') or result.get('poses'), 'count', '')]
    return short, rows


def _quantities(pairs: dict) -> str:
    return '; '.join(f'{key} {value:g}' if isinstance(value, (int, float)) and not isinstance(value, bool) else f'{key} {value}'
                     for key, value in pairs.items() if value is not None)


def _result_part(run: str, status: str, quantities: dict) -> dict:
    return mt_instances.make('Simulation.Interfaces.AnalysisResult', {'run': run, 'status': status, 'quantities': _quantities(quantities)})


def _last(workspace: str, source_path: str) -> dict:
    with _LOCK:
        found = _LAST.get((workspace, str(source_path or '')))
    if not found:
        raise ValueError(f'Run {workspace} on this model first: there is nothing to save yet.')
    return found


def optimise_record(root: Path, source_path: str, run_id: str | None) -> dict:
    from mtstudio.optimization import manager
    from mtstudio.optimization.report import _best
    runs = [row for row in manager.list_runs(source_path, root=root) if not row.get('purpose')]
    if not runs:
        raise ValueError('This model has no optimisation run to save yet.')
    run_id = run_id or max(runs, key=lambda row: str(row.get('started') or ''))['id']   # the newest run
    snapshot = manager.snapshot(run_id, source_path, root=root)
    study = snapshot.get('study') or {}
    designs = snapshot.get('designs') or []
    # a design that built has status 'ok' (OPT-004: this once looked for 'done', so every study said 0 feasible); the best is the one the page's
    # Select best picks: feasible, on the first Pareto front, nearest the ideal
    feasible = [d for d in designs if d.get('feasible') and d.get('status') == 'ok']
    ranked = _best(designs, study) if study.get('objectives') else []
    best = next((d for d in ranked if d.get('feasible')), None)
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
    mode = payload.get('mode') or result.get('mode') or 'drop'
    if mode not in {'drop', 'sweep', 'motors', 'clashes', 'graphs', 'swept', 'forces'}:
        raise ValueError('Run a drop, a joint sweep, motors, joint forces, clashes, graphs or a swept space first: finding the joints alone is not a study.')
    about = _run_about(root, source_path, found)
    kinematic = mode in {'graphs', 'swept'}
    joint = (payload.get('params') or {}).get('parameter') if kinematic else payload.get('joint') or result.get('driven')
    short, rows = _motion_answers(mode, result, joint)
    values = {'kind': mode, **({'joint': str(joint)} if mode in {'sweep', 'graphs', 'swept'} and joint else {})}
    duration = (payload.get('params') or {}).get('duration') if kinematic else (result.get('options') or {}).get('duration')
    if isinstance(duration, (int, float)) and not isinstance(duration, bool) and 0.1 <= duration <= 30:
        values['duration'] = float(duration)
    parts = {'model': _model_part(about, 'rebuilt at each frame' if kinematic else 'rigid bodies'), 'result': _result_part(mode, 'done', short), 'quantity': _quantity_parts(rows)}
    return mt_instances.make('Simulation.Dynamics.MotionStudy', values, parts, title=f'{Path(source_path).stem} {mode}', source='motion', about=about,
                             data=compact({'params': payload.get('params'), 'result': {key: value for key, value in result.items() if key not in {'play', 'surface', 'csv', 'samples'}}} if kinematic or mode == 'forces'
                                          else {'options': payload.get('options'), 'result': result}))


def flight_record(root: Path, source_path: str) -> dict:
    found = _last('flight', source_path)
    result = found['result']
    launch, summary = result.get('launch') or {}, result.get('summary') or {}
    about = _run_about(root, source_path, found)
    trim = result.get('trim') or {}
    values = {'regime': 'external', 'velocity': launch.get('speed'), 'angle': launch.get('angle'), 'height': launch.get('height'),
              'elevator': launch.get('elevator'), 'duration': launch.get('duration')}
    quantities = {key: summary.get(key) for key in ('distance_m', 'time_s', 'highest_m', 'distance_per_height', 'landing_speed_m_s', 'verdict')}
    rows = [('distance', summary.get('distance_m'), 'm', ''), ('flight_time', summary.get('time_s'), 's', ''), ('highest', summary.get('highest_m'), 'm', ''),
            ('distance_per_height', summary.get('distance_per_height'), 'ratio', ''), ('landing_speed', summary.get('landing_speed_m_s'), 'm/s', ''),
            ('trim_glide_ratio', trim.get('glide_ratio'), 'ratio', ''), ('trim_speed', trim.get('speed_m_s'), 'm/s', ''), ('static_margin', trim.get('static_margin_percent'), '%', 'of the mean chord')]
    parts = {'model': _model_part(about, 'glider'), 'result': _result_part('glide', 'landed' if summary.get('landed') else 'flying', quantities), 'quantity': _quantity_parts(rows)}
    return mt_instances.make('Simulation.Fluids.FlightPerformance', {k: v for k, v in values.items() if v is not None}, parts,
                             title=f'{Path(source_path).stem} glide', source='flight', about=about,
                             data=compact({key: result.get(key) for key in ('launch', 'summary', 'trim', 'columns', 'samples')}))


def beam_record(root: Path, source_path: str) -> dict:
    from mtstudio.harness import ledger
    project = project_of(source_path)
    if not project:
        raise ValueError('The beam check keeps its results in a User Library project; open a model inside one.')
    with _LOCK:
        page = _LAST.get(('beam', str(source_path or '')))
    if page:   # a run of Analysis > Strength > Frame check (audit SIM-002): newer than the evidence of agents
        return _frame_page_record(root, source_path, page)
    rows = [r for r in ledger.read(root, project, kind='computed', source_path=source_path, limit=400)
            if (r.get('provenance') or {}).get('evaluator') == 'structure.frame']
    if not rows:
        raise ValueError('Run the structure.frame check on this model first (Agents > verify): there is no beam result to save.')
    newest = rows[0].get('run')
    rows = [r for r in rows if r.get('run') == newest]
    args = (rows[0].get('provenance') or {}).get('args') or {}
    about = rows[0].get('subject') and {'model': source_path, 'revision': rows[0]['subject'].get('revision', '')}
    quantities = {r['quantity']: r.get('value') for r in rows}
    if about:
        now = _about(root, source_path)
        about = {**about, **({'parameters': now['parameters']} if now and now['revision'] == about.get('revision') else {})}
    quantity_rows = [(r['quantity'], r.get('value'), r.get('unit') or '', '') for r in rows if isinstance(r.get('value'), (int, float)) and not isinstance(r.get('value'), bool)]
    parts = {'model': _model_part(about, 'frame of beams'), 'result': _result_part(newest or '', 'done', quantities), 'quantity': _quantity_parts(quantity_rows)}
    return mt_instances.make('Simulation.Structural.StaticAnalysis', {'method': 'frame'}, parts, title=f'{Path(source_path).stem} {args.get("case", "frame")}',
                             source='beam', about=about, data=compact({'args': args, 'measurements': rows}))


def _setup_parts(case: dict | None, mesh: dict, solid: bool = False) -> dict:
    """The set-up of a static or thermal run as library classes (audit SIM-048, SIM-050, SIM-051): its Mesh, MaterialModel and, for a
    structural case, the LoadCase with each Support and Load."""
    parts = {'mesh': mt_instances.make('Simulation.Idealisation.Mesh', mesh), 'materialModel': mt_instances.make('Simulation.Materials.MaterialModel', {'behaviour': 'linear elastic'})}
    if not case or 'supports' not in case:
        return parts
    gravity = case.get('gravity', True)
    parts['loadCase'] = mt_instances.make('Simulation.Loads.LoadCase', {'name': str(case.get('name') or ''), 'factor': float(case.get('factor', 1.0)),
                                                                      'gravity': float(gravity if not isinstance(gravity, bool) else (1.0 if gravity else 0.0))})
    supports = []
    for row in case.get('supports') or []:
        dofs = [int(v) for v in (row.get('dofs') or [1, 1, 1, 1, 1, 1])]
        kind = 'fixed' if solid or all(dofs) else 'pinned' if dofs[:3] == [1, 1, 1] else 'roller'
        values = {'kind': kind, 'at': list(row['at']), 'dofs': dofs}
        if row.get('normal'):
            values['normal'] = list(row['normal'])
        if row.get('radius'):
            values['reach'] = float(row['radius'])
        supports.append(mt_instances.make('Simulation.Supports.Support', values))
    loads = []
    for row in case.get('loads') or []:
        values = {'kind': 'face' if row.get('normal') else 'point', 'at': list(row['at']), 'force': list(row.get('force') or [0, 0, 0]),
                  'moment': list(row.get('moment') or [0, 0, 0])}
        if row.get('normal'):
            values['normal'] = list(row['normal'])
        if row.get('radius'):
            values['reach'] = float(row['radius'])
        loads.append(mt_instances.make('Simulation.Loads.Load', values))
    for row in case.get('line_loads') or []:
        loads.append(mt_instances.make('Simulation.Loads.Load', {'kind': 'line', 'along': [v for point in row['along'] for v in point], 'force': list(row['per_metre'])}))
    if supports:
        parts['support'] = supports
    if loads:
        parts['load'] = loads
    return parts


def _frame_page_record(root: Path, source_path: str, found: dict) -> dict:
    summary = found['result']['summary']
    about = _run_about(root, source_path, found)
    rows = [('safety_factor', summary.get('safety_factor'), 'ratio', summary.get('governs') or ''), ('yield_safety_factor', summary.get('yield_safety_factor'), 'ratio', ''),
            ('buckling_factor', summary.get('buckling_factor'), 'ratio', summary.get('buckling_member') or ''),
            ('max_von_mises', summary.get('max_von_mises_mpa'), 'mpa', summary.get('max_von_mises_member') or ''),
            ('max_deflection', summary.get('max_deflection_m'), 'm', ''), ('mass', summary.get('mass_kg'), 'kg', ''),
            ('equilibrium_error', summary.get('equilibrium_error_n'), 'n', ''), ('equilibrium_moment_error', summary.get('equilibrium_moment_error_nm'), 'nm', '')]
    short = {key: summary.get(key) for key in ('case', 'safety_factor', 'governs', 'buckling_factor')}
    case = {'name': summary.get('case'), 'supports': found['result'].get('supports') or [], 'loads': found['result'].get('loads') or [],
            'line_loads': found['result'].get('line_loads') or []}
    parts = {'model': _model_part(about, 'frame of beams'), 'result': _result_part(f"frame check {summary.get('case')}", 'done', short), 'quantity': _quantity_parts(rows),
             **_setup_parts(case, {'elementType': 'beam'})}
    return mt_instances.make('Simulation.Structural.StaticAnalysis', {'method': 'frame'}, parts, title=f'{Path(source_path).stem} {summary.get("case") or "frame"}',
                             source='beam', about=about, data=compact({'summary': summary, 'hand_checks': found['result'].get('hand_checks')}))


def solid_record(root: Path, source_path: str) -> dict:
    """Analysis > Strength > Solid stress (audit SIM-042): a finite element study of the solids, on cubes (Quick) or a fitted mesh (Gmsh and CalculiX)."""
    found = _last('solid', source_path)
    summary = found['result']['summary']
    fitted, solver = summary.get('solver') == 'fitted', summary.get('solver_name') or 'Quick (cubes)'
    about = _run_about(root, source_path, found)
    rows = [('max_von_mises', summary.get('max_von_mises_mpa'), 'mpa', ''), ('safety_factor', summary.get('safety_factor'), 'ratio', ''),
            ('max_displacement', summary.get('max_displacement_m'), 'm', ''), ('element_size' if fitted else 'cube_size', summary.get('size_m'), 'm', ''),
            ('elements' if fitted else 'cubes', summary.get('cells'), 'count', solver)]
    if fitted:
        rows.append(('peak_change_between_meshes', summary.get('peak_change'), 'ratio', 'settled' if summary.get('settled') else 'NOT settled: ' + ('the peak is at a support' if summary.get('peak_at_support') else 'above 0.05')))
    rows += [('frequency', value, 'hz', f'mode {number + 1}') for number, value in enumerate(summary.get('frequencies_hz') or [])]
    short = {key: summary.get(key) for key in ('case', 'safety_factor', 'max_von_mises_mpa')}
    short['solver'] = solver
    case = {'name': summary.get('case'), 'supports': found['result'].get('supports') or [], 'loads': found['result'].get('loads') or []}
    parts = {'model': _model_part(about, f"{solver}, {summary.get('cells')} ten-node tetrahedra" if fitted else f"voxel mesh, {summary.get('cells')} cubes, solver {solver}"), 'result': _result_part(f"solid stress {summary.get('case')}", 'done', short),
             'quantity': _quantity_parts(rows), **_setup_parts(case, {'elementType': 'solid', 'targetSize': float(summary.get('size_m') or 0.02), 'order': 2 if fitted else 1}, solid=True)}
    return mt_instances.make('Simulation.Structural.StaticAnalysis', {'method': 'finite element'}, parts, title=f'{Path(source_path).stem} {summary.get("case") or "solid"} stress',
                             source='solid', about=about, data=compact({'summary': summary, 'hand_checks': found['result'].get('hand_checks')}))


def thermal_record(root: Path, source_path: str) -> dict:
    """Analysis > Thermal (audit SIM-043): steady conduction on the voxel mesh."""
    found = _last('thermal', source_path)
    summary = found['result']['summary']
    about = _run_about(root, source_path, found)
    rows = [('max_temperature', summary.get('max_temperature_c'), 'degC', _at(summary.get('max_temperature_at'))),
            ('min_temperature', summary.get('min_temperature_c'), 'degC', _at(summary.get('min_temperature_at'))),
            ('heat_in', summary.get('heat_in_w'), 'W', ''), ('through_held_faces', summary.get('through_held_w'), 'W', ''),
            ('to_air', summary.get('to_air_w'), 'W', ''), ('max_gradient', summary.get('max_gradient_k_m'), 'K/m', ''),
            ('cube_size', summary.get('size_m'), 'm', ''), ('cubes', summary.get('cells'), 'count', '')]
    air = [row['ambient'] for row in (found['result'].get('case') or {}).get('convection') or []]
    values = {'ambientTemperature': float(air[0])} if air else {}
    short = {key: summary.get(key) for key in ('max_temperature_c', 'min_temperature_c', 'heat_in_w')}
    parts = {'model': _model_part(about, f"voxel mesh, {summary.get('cells')} cubes"), 'result': _result_part('steady thermal', 'done', short),
             'quantity': _quantity_parts(rows), **_setup_parts(None, {'elementType': 'solid', 'targetSize': float(summary.get('size_m') or 0.02), 'order': 1})}
    return mt_instances.make('Simulation.Thermal.SteadyThermal', values, parts, title=f'{Path(source_path).stem} temperatures',
                             source='thermal', about=about, data=compact({'summary': summary, 'hand_checks': found['result'].get('hand_checks'),
                                                                          'case': found['result'].get('case')}))


def _at(point) -> str:
    return '' if not point else '(' + ', '.join(f'{v * 1000:.0f}' for v in point) + ') mm'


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


def large_record(root: Path, source_path: str) -> dict:
    """Analysis > Strength > Bending and yielding: one part on a fitted mesh, the load put on in steps and taken off again. The curve is kept."""
    found = _last('large', source_path)
    result = found['result']
    summary = result['summary']
    about = _run_about(root, source_path, found)
    rows = [('load_reached', summary['reached'], 'ratio', 'whole load' if summary['complete'] else 'STOPPED: did not converge past this share of the load'),
            ('first_yield', summary['first_yield'], 'ratio', 'share of the load'), ('max_displacement', summary['max_displacement_m'], 'm', ''),
            ('permanent_displacement', summary['permanent_m'], 'm', 'with the load off'), ('max_von_mises', summary['max_von_mises_mpa'], 'mpa', ''),
            ('max_plastic_strain', summary['max_plastic_strain'], 'ratio', ''), ('element_size', summary['size_m'], 'm', ''), ('elements', summary['cells'], 'count', summary['solver_name'])]
    short = {key: summary[key] for key in ('case', 'complete', 'reached', 'first_yield', 'permanent_m')}
    case = {'name': summary['case'], 'supports': result['supports'], 'loads': result['loads']}
    parts = {'model': _model_part(about, f"{summary['solver_name']}, {summary['cells']} ten-node tetrahedra. {summary['material_note']}"), 'result': _result_part(f"large bending {summary['case']}", 'done', short),
             'quantity': _quantity_parts(rows), **_setup_parts(case, {'elementType': 'solid', 'targetSize': float(summary['size_m']), 'order': 2}, solid=True)}
    if summary['yields']:
        parts['materialModel'] = mt_instances.make('Simulation.Materials.MaterialModel', {'behaviour': 'elastoplastic'})
    return mt_instances.make('Simulation.Structural.StaticAnalysis', {'method': 'finite element'}, parts, title=f"{Path(source_path).stem} {summary['case']} large bending",
                             source='large', about=about, data=compact({'summary': summary, 'curve': result['curve'], 'hand_checks': result['hand_checks']}))


def buckling_record(root: Path, source_path: str) -> dict:
    """Analysis > Strength > Buckling: the factors on the load at which one part folds, for a perfect part."""
    found = _last('buckling', source_path)
    result = found['result']
    summary = result['summary']
    about = _run_about(root, source_path, found)
    rows = [('buckling_factor', value, 'ratio', f'shape {number + 1}, a perfect part') for number, value in enumerate(summary['factors'])]
    rows += [('buckling_factor_load_reversed', summary['reversed_factor'], 'ratio', 'only if the load is turned round'), ('yield_factor', summary['yield_factor'], 'ratio', f"first: {summary['first'] or 'not known'}"),
             ('factor_change_between_meshes', summary['change'], 'ratio', 'settled' if summary['settled'] else 'NOT settled: above 0.05'), ('max_von_mises', summary['max_von_mises_mpa'], 'mpa', ''),
             ('element_size', summary['size_m'], 'm', ''), ('elements', summary['cells'], 'count', summary['solver_name'])]
    short = {key: summary[key] for key in ('case', 'factor', 'first', 'yield_factor')}
    case = {'name': summary['case'], 'supports': result['supports'], 'loads': result['loads']}
    parts = {'model': _model_part(about, f"{summary['solver_name']}, {summary['cells']} ten-node tetrahedra"), 'result': _result_part(f"buckling {summary['case']}", 'done', short),
             'quantity': _quantity_parts(rows), **_setup_parts(case, {'elementType': 'solid', 'targetSize': float(summary['size_m']), 'order': 2}, solid=True)}
    return mt_instances.make('Simulation.Structural.StaticAnalysis', {'method': 'finite element'}, parts, title=f"{Path(source_path).stem} {summary['case']} buckling",
                             source='buckling', about=about, data=compact({'summary': summary, 'hand_checks': result['hand_checks']}))


def thermal_stress_record(root: Path, source_path: str) -> dict:
    """Analysis > Thermal > Thermal stress: the temperatures of one part, and the movement and stress from its expansion and its loads."""
    found = _last('thermal-stress', source_path)
    result = found['result']
    summary = result['summary']
    about = _run_about(root, source_path, found)
    rows = [('stress_free_temperature', summary['reference_c'], 'degC', ''), ('max_temperature', summary['max_temperature_c'], 'degC', _at(summary['max_temperature_at'])),
            ('min_temperature', summary['min_temperature_c'], 'degC', _at(summary['min_temperature_at'])), ('heat_in', summary['heat_in_w'], 'W', ''), ('to_air', summary['to_air_w'], 'W', ''),
            ('max_von_mises', summary['max_von_mises_mpa'], 'mpa', 'at a support, where it has no true value' if summary['peak_at_support'] else _at(summary['max_von_mises_at'])),
            ('stress_there_from_heat', summary['heat_at_peak_mpa'], 'mpa', 'heat alone'), ('stress_there_from_loads', summary['loads_at_peak_mpa'], 'mpa', 'loads alone'),
            ('max_von_mises_away_from_supports', summary['away_mpa'], 'mpa', ''), ('safety_factor', summary['safety_factor'], 'ratio', ''), ('max_displacement', summary['max_displacement_m'], 'm', ''),
            ('stress_change_between_meshes', summary['changes']['stress'], 'ratio', 'settled' if summary['settled'] else 'NOT settled: above 0.05'),
            ('element_size', summary['size_m'], 'm', ''), ('elements', summary['cells'], 'count', summary['solver_name'])]
    short = {key: summary[key] for key in ('case', 'max_temperature_c', 'max_von_mises_mpa', 'max_displacement_m')}
    case = {'name': summary['case'], 'supports': result['supports'], 'loads': result['loads']}
    parts = {'model': _model_part(about, f"{summary['solver_name']}, {summary['cells']} ten-node tetrahedra"), 'result': _result_part(f"thermal stress {summary['case']}", 'done', short),
             'quantity': _quantity_parts(rows), **_setup_parts(case, {'elementType': 'solid', 'targetSize': float(summary['size_m']), 'order': 2}, solid=True)}
    return mt_instances.make('Simulation.Structural.StaticAnalysis', {'method': 'finite element'}, parts, title=f"{Path(source_path).stem} {summary['case']} thermal stress",
                             source='thermal-stress', about=about, data=compact({'summary': summary, 'hand_checks': result['hand_checks'], 'case': result['case']}))


def heat_over_time_record(root: Path, source_path: str) -> dict:
    """Analysis > Thermal > Heat over time: the temperature curves of one part, not the coloured moments. The library has no class of its own for a run over
    time, so the record is a SteadyThermal whose title, result and quantities say what it is."""
    found = _last('heat-over-time', source_path)
    result = found['result']
    summary, history = result['summary'], result['history']
    about = _run_about(root, source_path, found)
    rows = [('start_temperature', summary['start_c'], 'degC', ''), ('time', summary['duration_s'], 's', ''), ('hottest_at_the_end', summary['hottest_c'], 'degC', _at(summary['hottest_at'])),
            ('coldest_at_the_end', summary['coldest_c'], 'degC', _at(summary['coldest_at']))]
    rows += [(f'point_{number + 1}_at_the_end', row['values'][-1], 'degC', _at(row['at'])) for number, row in enumerate(history['follow'])]
    rows += [('hottest_after_a_long_time', history['steady']['hottest'], 'degC', 'steady')] if history['steady'] else []
    rows += [('heat_stored', summary['stored_j'], 'J', ''), ('change_with_half_steps', summary['step_change'], 'ratio', 'settled' if summary['steps_settled'] else 'NOT settled: above 0.02'),
             ('change_between_meshes', summary['mesh_change'], 'ratio', 'settled' if summary['mesh_settled'] else 'NOT settled: above 0.05'), ('outside_what_is_possible', summary['outside_c'], 'K', ''),
             ('element_size', summary['size_m'], 'm', ''), ('elements', summary['cells'], 'count', summary['solver_name'])]
    air = [row['ambient'] for row in result['case'].get('convection') or []]
    parts = {'model': _model_part(about, f"{summary['solver_name']}, {summary['cells']} ten-node tetrahedra"), 'result': _result_part('heat over time (not steady)', 'done', {key: summary[key] for key in ('duration_s', 'hottest_c', 'coldest_c')}),
             'quantity': _quantity_parts(rows), **_setup_parts(None, {'elementType': 'solid', 'targetSize': float(summary['size_m']), 'order': 2})}
    return mt_instances.make('Simulation.Thermal.SteadyThermal', {'ambientTemperature': float(air[0])} if air else {}, parts, title=f'{Path(source_path).stem} heat over time',
                             source='heat-over-time', about=about, data=compact({'summary': summary, 'history': history, 'hand_checks': result['hand_checks'], 'case': result['case']}))


def build(root: Path, workspace: str, source_path: str = '', run: str | None = None) -> dict:
    if workspace == 'optimise':
        return optimise_record(root, source_path, run)
    if workspace == 'motion':
        return motion_record(root, source_path)
    if workspace == 'flight':
        return flight_record(root, source_path)
    if workspace == 'beam':
        return beam_record(root, source_path)
    if workspace == 'solid':
        return solid_record(root, source_path)
    if workspace == 'large':
        return large_record(root, source_path)
    if workspace == 'buckling':
        return buckling_record(root, source_path)
    if workspace == 'heat-over-time':
        return heat_over_time_record(root, source_path)
    if workspace == 'thermal-stress':
        return thermal_stress_record(root, source_path)
    if workspace == 'thermal':
        return thermal_record(root, source_path)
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
    answer = {'saved': path.resolve().relative_to(root.resolve()).as_posix(), 'class': record['class'], 'title': record.get('title')}
    margin = margin_record(record)
    if margin:   # the frame check's governing check, as a MarginOfSafety beside the study (audit SIM-049)
        answer['margin'] = mt_instances.save_instance(root, project_folder(root, project), margin).resolve().relative_to(root.resolve()).as_posix()
    if (record.get('about') or {}).get('changed_since_run'):
        answer['note'] = 'The model was saved again after this run: the study keeps the revision the run used.'
    return answer


def margin_record(record: dict) -> dict | None:
    """A MarginOfSafety for a static study that has a safety factor: margin = factor / required - 1 (the safety factor is allowable over actual)."""
    if record.get('class') != 'Simulation.Structural.StaticAnalysis':
        return None
    found = {row['values'].get('name'): row['values'] for row in (record.get('parts') or {}).get('quantity') or []}
    factor = (found.get('safety_factor') or {}).get('value')
    if not isinstance(factor, (int, float)) or factor <= 0:
        return None
    required = 1.5
    buckling = (found.get('buckling_factor') or {}).get('value')
    governs = 'buckling' if isinstance(buckling, (int, float)) and abs(buckling - factor) < 1e-9 * max(factor, 1.0) else 'yield'
    actual = (found.get('max_von_mises') or {}).get('value') if governs == 'yield' else 1.0
    allowable = factor * actual if isinstance(actual, (int, float)) else factor
    values = {'factorOfSafety': required, 'quantity': 'von Mises stress (MPa)' if governs == 'yield' else 'load factor to buckling',
              'actual': float(actual if isinstance(actual, (int, float)) else 1.0), 'allowable': float(allowable), 'margin': round(factor / required - 1.0, 6)}
    criterion = mt_instances.make('Simulation.Interfaces.Criterion', {'quantity': 'safety_factor', 'comparison': '>=', 'limit': required, 'unit': 'ratio'})   # the rule the margin is against
    return mt_instances.make('Simulation.Checks.MarginOfSafety', values, {'criterion': criterion}, title=f"{record.get('title') or 'study'} margin", source=record.get('source'),
                             about=record.get('about'))


OPENS_IN = {'optimise': 'Optimise', 'motion': 'Motion', 'flight': 'Flight', 'forming': 'Forming', 'twin': 'Robot twin'}   # beam has no screen of its own


def _run_changed(root: Path, record: dict, project: str) -> str:
    """A stress study sent from a Joint forces run: '' while that run still stands, else what changed ('model' or 'run')."""
    source = (((record.get('data') or {}).get('summary') or {}).get('from_run')) or {}
    if not source.get('run_id'):
        return ''
    from mtstudio.motion.part_loads import stamp
    try:
        if stamp(root, source['model']) != source.get('stamp'):
            return 'model'
    except OSError:
        return 'model'
    try:      # the last Joint forces run of this model: made in this Studio, else one saved after this study
        newest = (_last('motion', source['model'])['result'] or {}).get('run_id')
    except ValueError:
        newest = None
    if not newest:
        from mtstudio.harness.brief import project_folder
        rows = [((row.get('data') or {}).get('result') or {}) for row in mt_instances.load_instances(project_folder(Path(root), project))
                if row.get('source') == 'motion' and str(row.get('created') or '') > str(record.get('created') or '') and (row.get('about') or {}).get('model') == source['model']]
        newest = next((row['run_id'] for row in rows if row.get('run_id')), None)
    return 'run' if newest and newest != source['run_id'] else ''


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
    record = mt_instances.read_instance(path)
    about = record.get('about') or {}
    model = about.get('model')
    now = _about(root, model) if model else None
    changed = None if not model else ('missing' if not (root / model).is_file() else now['revision'] != about.get('revision'))
    catalog = compile_catalog(root)
    view = mt_instances.class_index(catalog).get(record.get('class'), {})
    units = {key: mt_instances.unit_of(row) for key, row in view.get('parameters', {}).items() if mt_instances.unit_of(row)}
    return {'path': f'{project}/{mt_instances.FOLDER}/{name}', 'record': record, 'units': units,   # the unit a plain number in values is in
            'problems': mt_instances.check_instance(catalog, record),   # a class may have changed since it was saved
            'run_changed': _run_changed(root, record, project),
            'model_changed': changed, 'opens_in': OPENS_IN.get(record.get('source'))}


def listing(root: Path, project: str) -> dict:
    """GET /api/studies?project=: the project's saved studies, newest first, without their data."""
    from mtstudio.harness.brief import project_folder
    rows = mt_instances.load_instances(project_folder(Path(root), project))
    return {'studies': [{key: row.get(key) for key in ('path', 'id', 'title', 'class', 'source', 'created', 'about', 'problems')} for row in rows]}
