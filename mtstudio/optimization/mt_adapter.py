"""Connect the optimisation engine to an MT model.

Design variables are the model's numeric configuration parameters. Each evaluation sets them
through the Studio workspace (``parameter_values``), rebuilds the solids and reads responses
from the geometry: volume, mass, size, centre of mass, surface area and inertia. The checks that
compare parts with each other (interference, clearance) cost far more, so they run only for a
study that uses them. Numbers the model itself hands out on an output port are responses too,
named ``out_<port>``.
"""
import math

from mtstudio.kernel.geometry_analysis import interference, mass_properties, min_clearance
from mtstudio.optimization import expressions
from mtstudio.kernel.geometry_export import _shapes
from mtstudio.studio.studio_library_workspace import evaluate_library_workspace, library_workspace, workspace_parameters
from mtstudio.language.path_scope import mt_files

BASE_RESPONSES = [
    ('volume_m3', 'Total solid volume'),
    ('mass_kg', 'Mass of parts with a material'),
    ('part_count', 'Number of solids'),
    ('size_x_m', 'Bounding box size along X'),
    ('size_y_m', 'Bounding box size along Y'),
    ('size_z_m', 'Bounding box size along Z'),
    ('com_x_m', 'Centre of mass X (needs materials)'),
    ('com_y_m', 'Centre of mass Y (needs materials)'),
    ('com_z_m', 'Centre of mass Z (needs materials)'),
    ('surface_area_m2', 'Total surface area of the solids'),
    ('inertia_xx_kg_m2', 'Moment of inertia about X through the origin (needs materials)'),
    ('inertia_yy_kg_m2', 'Moment of inertia about Y through the origin (needs materials)'),
    ('inertia_zz_kg_m2', 'Moment of inertia about Z through the origin (needs materials)'),
    ('interference_count', 'Pairs of parts that overlap (slower: compares parts)'),
    ('interference_volume_m3', 'Total overlapping volume (slower: compares parts)'),
    ('min_clearance_m', 'Smallest gap between two parts, 0 if they touch (slower: compares parts)'),
]
PAIR_RESPONSES = {'interference_count', 'interference_volume_m3', 'min_clearance_m'}
# the unit each response is measured in (SI); a study's limit may be written in another unit of the same kind (OPT-029)
RESPONSE_UNITS = {'volume_m3': 'm3', 'mass_kg': 'kg', 'part_count': '', 'surface_area_m2': 'm2', 'interference_count': '', 'interference_volume_m3': 'm3',
                  'min_clearance_m': 'm', **{f'size_{a}_m': 'm' for a in 'xyz'}, **{f'com_{a}_m': 'm' for a in 'xyz'},
                  **{f'inertia_{a}{a}_kg_m2': 'kg m2' for a in 'xyz'}}


def model_parameters(root, source_path, *, fast=True):
    """Numeric parameters a study can vary, with the model's own domain as default bounds.

    The list comes from the model's declarations, so opening a study does not build the model (a bicycle: 20 s). A file the
    declarations cannot describe (object-first descriptors) is built as before; ``fast=False`` always builds it."""
    declared = workspace_parameters(root, source_path) if fast else None
    if declared is None:
        declared = library_workspace(root, source_path)['geometry'].get('parameters', [])
    rows = []
    for row in declared:
        value = row.get('default_value')
        if row.get('editable', True) is False or not isinstance(value, (int, float)) or isinstance(value, bool):
            continue
        low, high = row.get('minimum'), row.get('maximum')
        declared = low is not None and high is not None and low < high   # the model's own domain: a range must stay inside it (OPT-010)
        if not declared:   # no declared domain: offer +/-50% around the default
            low, high = (value * 0.5, value * 1.5) if value > 0 else ((value * 1.5, value * 0.5) if value < 0 else (-1.0, 1.0))
        rows.append({'id': row['id'], 'label': row['label'], 'type': row['type'], 'unit': row.get('unit', ''),
                     'default': float(value), 'minimum': float(low), 'maximum': float(high), 'declared': declared,
                     'kind': 'int' if row['type'] == 'Integer' else 'real'})
    return {'source_path': source_path, 'parameters': rows, 'configurations': _configurations(root, source_path),
            'responses': [{'name': n, 'description': d, 'unit': RESPONSE_UNITS.get(n, ''), 'group': 'pairs' if n in PAIR_RESPONSES else 'geometry',
                           'seconds': 10.0 if n in PAIR_RESPONSES else 0.0} for n, d in BASE_RESPONSES],
            'checks': check_responses()}


def _configurations(root, source_path):
    """The names of the configurations saved in the file: a study can choose between them (a choice variable on 'configuration')."""
    try:
        from pathlib import Path
        from mtstudio.studio.studio_configurations import KEY, configurations_of
        return [row['name'] for row in configurations_of((Path(root) / source_path).read_text(encoding='utf-8'))[KEY]]
    except (OSError, ValueError, ImportError):
        return []


def responses_from_meshes(meshes, wanted=()):
    """Responses measured on the solids. ``wanted`` names the responses the study uses; the part-against-part checks run only if named."""
    parts, _skipped = _shapes(meshes)
    if not parts:
        raise ValueError('The model produced no solids to measure')
    report = mass_properties(parts)
    x0, y0, z0, x1, y1, z1 = report['bounds_m']
    nan = float('nan')
    com = report['centre_of_mass_m'] or [nan] * 3
    inertia = report['inertia_kg_m2']
    out = {'volume_m3': report['total_volume_m3'], 'mass_kg': report['total_mass_kg'], 'part_count': float(report['parts']),
           'size_x_m': x1 - x0, 'size_y_m': y1 - y0, 'size_z_m': z1 - z0,
           'com_x_m': com[0], 'com_y_m': com[1], 'com_z_m': com[2],
           'surface_area_m2': float(sum(mesh.get('area') or 0.0 for mesh, _ in parts)),
           **{f'inertia_{axis}{axis}_kg_m2': inertia[i][i] if inertia else nan for i, axis in enumerate('xyz')}}
    wanted = set(wanted)
    if wanted & {'interference_count', 'interference_volume_m3'}:
        check = interference(parts, time_budget=10.0)
        out['interference_count'] = float(len(check['interferences']))
        out['interference_volume_m3'] = float(sum(row['overlap_m3'] for row in check['interferences']))
    if 'min_clearance_m' in wanted:
        gap = min_clearance(parts, time_budget=10.0)
        out['min_clearance_m'] = nan if gap is None else float(gap)
    return out


def model_outputs(wireframe):
    """Plain numbers the model's top-level output ports carry, as ``out_<port>`` responses."""
    out = {}
    for ports in (wireframe.get('port_results') or {}).values():
        for name, value in (ports.items() if isinstance(ports, dict) else []):
            if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
                out['out_' + ''.join(c if c.isalnum() else '_' for c in str(name))] = float(value)
    return out


def responses_needed(study):
    """Every response name the study reads: its own list plus the names inside calculator expressions."""
    names = set(study.get('responses') or [])
    for row in study.get('derived') or []:
        names |= expressions.names_used(row['expression'])
    return names


CHECK_PREFIX = 'chk_'
CHECK_GROUPS = ('flight.', 'structure.', 'motion.', 'strength.', 'geometry.stability', 'geometry.wall', 'cost.', 'fabrication.', 'print.',
                'plastic.', 'section.', 'surface.draft', 'nesting.', 'assembly.holes', 'fasteners.')


def check_name(evaluator_id, quantity):
    """The response name of one number a Studio check gives: chk_<evaluator, dots as _>__<quantity>."""
    return CHECK_PREFIX + evaluator_id.replace('.', '_') + '__' + quantity


def check_responses():
    """Numbers the Studio's checks give (flight, structure, motion, strength, cost ...) that a study can use as goals or limits (OPT-026):
    checks that need no arguments of their own, as {name, evaluator, quantity, label, unit, seconds, group}. They cost a check per design."""
    try:
        from mtstudio.harness import builtin, evaluators  # noqa: F401  (builtin registers the evaluators)
    except ImportError:
        return []
    out = []
    for row in evaluators.catalog():
        if not row['id'].startswith(CHECK_GROUPS) or any('default' not in spec for spec in row['args'].values()) or 'drawing' in row['requires']:
            continue
        for item in row['outputs']:
            if item['kind'] == 'number':
                out.append({'name': check_name(row['id'], item['quantity']), 'evaluator': row['id'], 'quantity': item['quantity'],
                            'label': f"{evaluators.loop_label(row)}: {item['quantity'].replace('_', ' ')}", 'unit': item['unit'], 'description': item['description'],
                            'seconds': evaluators.loop_seconds(row), 'group': row['id'].split('.')[0]})
    return out


def _checks_wanted(wanted):
    known = {row['name']: row for row in check_responses()} if any(str(n).startswith(CHECK_PREFIX) for n in wanted) else {}
    missing = sorted(n for n in wanted if str(n).startswith(CHECK_PREFIX) and n not in known)
    if missing:
        raise ValueError('Unknown check responses: ' + ', '.join(missing))
    return [known[n] for n in sorted(wanted) if n in known]


def loads_revision(root, source_path):
    """A short hash of the project's load cases: a stress measured under other loads is another number, although the model is the same."""
    import hashlib
    from pathlib import Path
    parts = Path(str(source_path or '')).parts
    try:
        return hashlib.sha1((Path(root) / Path(*parts[:2]) / 'harness' / 'loadcases.json').read_bytes()).hexdigest()[:12] if len(parts) > 2 else ''
    except OSError:
        return ''


def responses_from_checks(root, source_path, result, rows, source=None):
    """The check responses of a design already built: one evaluator context over that build, so it is not built again."""
    from mtstudio.harness import evaluators
    wireframe = result.get('wireframe') or {}

    def load(context):
        context.port_results, context.program_trace = wireframe.get('port_results'), wireframe.get('program_trace')
        return wireframe.get('meshes', []), result.get('warnings', [])
    context = evaluators.Context(root, source_path, loader=load, source=source)
    out = {}
    for evaluator_id in dict.fromkeys(row['evaluator'] for row in rows):
        found = {r['quantity']: r for r in evaluators.run(evaluator_id, context, evaluators.loop_args(evaluator_id))}
        for row in (r for r in rows if r['evaluator'] == evaluator_id):
            got = found.get(row['quantity']) or {}
            if got.get('status') != 'ok' or not isinstance(got.get('value'), (int, float)):
                raise ValueError(f"{row['label']}: {got.get('note') or got.get('status') or 'no value'}")
            out[row['name']] = float(got['value'])
    return out


# project folders that hold no part of a model: documents (the optimisation report goes there), studies, presentations, agents' working files
NOT_THE_MODEL = {'Documents', 'Studies', 'Presentations', 'harness', '.mt-held', '_studies'}


def model_revision(root, source_path):
    """A short hash of the model as it is on disk: its own text and every MT file of its project (the parts an assembly places), so a run, a
    preview or Apply can tell that the model changed since (OPT-013, OPT-014). Read from sizes and times, so it is cheap."""
    import hashlib
    from pathlib import Path
    root, relative = Path(root), str(source_path or '')
    path = root / relative
    digest = hashlib.sha1(relative.encode())
    try:
        digest.update(path.read_bytes())
    except OSError:
        return ''
    parts = Path(relative).parts
    folder = root / Path(*parts[:2]) if len(parts) > 2 and parts[0] == 'User Library' else path.parent
    for other in sorted(mt_files(folder)) if folder.is_dir() else []:
        if NOT_THE_MODEL & set(other.relative_to(folder).parts[:-1]):
            continue   # a report document or a study written into the project is not a change to the model
        try:
            info = other.stat()
        except OSError:
            continue
        digest.update(f'{other.relative_to(folder).as_posix()}|{info.st_size}|{info.st_mtime_ns}'.encode())
    return digest.hexdigest()[:12]


RECENT_KEPT = 16
RECENT = {}   # (source_path, revision, values) -> slim meshes of a design a run built, newest last: a click on it shows these (OPT-052)


def values_key(source_path, revision, values):
    import json
    return json.dumps([str(source_path), revision, {k: round(float(v), 9) if isinstance(v, (int, float)) else v for k, v in sorted(values.items())}])


def _keep_meshes(key, meshes):
    RECENT[key] = [{k: row[k] for k in ('id', 'label', 'color', 'vertices', 'triangles', 'face_ends') if k in row} for row in meshes]
    while len(RECENT) > RECENT_KEPT:
        RECENT.pop(next(iter(RECENT)))


def design_values(study, inputs):
    """{parameter id: value} and the configuration name a design builds with: whole numbers rounded, a set snapped to its values, a choice
    turned into its configuration, and the study's fixed values (OPT-031, OPT-043)."""
    values, configuration = {}, None
    for row in study.get('fixed') or []:
        if row['target'] == 'configuration':
            configuration = row['value']
        else:
            values[row['target']] = row['value']
    for variable in study['variables']:
        value = inputs[variable['name']]
        kind = variable.get('kind', 'real')
        if kind == 'choice':
            configuration = variable['options'][int(round(value))]
            continue
        values[variable['target']] = int(round(value)) if kind == 'int' else float(value)
    return values, configuration


def make_evaluator(root, study, *, build_key=None, pool=True):
    """Return function(inputs) -> responses for the study's model. Variables map to parameter ids by ``target``; a choice variable whose
    target is ``configuration`` builds that configuration of the file (its values, suppressions and materials) first."""
    source_path = study.get('model')
    if not source_path:
        raise ValueError('The study does not name a model')
    targets = {v['name']: v.get('target') or ('configuration' if v.get('kind') == 'choice' else None) for v in study['variables']}
    missing = [name for name, target in targets.items() if not target]
    if missing:
        raise ValueError('Variables not bound to a model parameter: ' + ', '.join(missing))

    wanted = responses_needed(study)
    checks = _checks_wanted(wanted)
    from mtstudio.kernel.mesh_origin import mark_parts
    revision = model_revision(root, source_path)
    key = build_key or f'optimise:{source_path}'

    from mtstudio.optimization import fitted_check
    every = (study.get('fitted') or {}).get('mode') == 'every'
    solid = [row['name'] for row in checks if fitted_check.quantity_of(row['name'])]
    checks = [row for row in checks if not (every and row['name'] in solid)]

    def build(inputs):
        values, configuration = design_values(study, inputs)
        source = None
        if configuration is not None:
            from pathlib import Path
            from mtstudio.optimization.manager import write_values
            source = (Path(root) / source_path).read_text(encoding='utf-8')
            if configuration is not None:
                from mtstudio.studio.studio_configurations import apply_configuration
                source = apply_configuration(root, source, {'name': configuration})[0]
            source = write_values(root, source_path, values, source)
            result = evaluate_library_workspace(root, {'source_path': source_path, 'source': source, 'build_key': key})
        else:
            result = evaluate_library_workspace(root, {'source_path': source_path, 'parameter_values': values, 'build_key': key})
        meshes = result.get('wireframe', {}).get('meshes', [])
        if not meshes:
            raise ValueError('; '.join(result.get('warnings') or ['model produced no geometry']))
        if configuration is None and source is None:
            _keep_meshes(values_key(source_path, revision, values), meshes)
        return result, source, meshes

    def evaluate(inputs):
        result, source, meshes = build(inputs)
        out = {**model_outputs(result['wireframe']), **responses_from_meshes(mark_parts(meshes, root), wanted)}
        if checks:
            out.update(responses_from_checks(root, source_path, result, checks, source))
        if every and solid:
            found, evaluate.about = fitted_check.solve(root, source_path, meshes, solid, long=True)
            out.update(found)
        return out

    evaluate.revision, evaluate.loads = revision, loads_revision(root, source_path) if checks or every else ''
    evaluate.about = None      # what Fitted said of the design just solved, when every design is
    evaluate.build = lambda inputs: build(inputs)[2]
    evaluate.fitted = lambda inputs, long=False: fitted_check.solve(root, source_path, build(inputs)[2], solid, long=long)
    workers = int(study.get('algorithm', {}).get('parallel') or 1)
    if pool and workers > 1:   # designs side by side in worker processes, made the first time a batch comes (OPT-034)
        from mtstudio.optimization.workers import Builders
        held = {}

        def many(points, cancelled):
            if held.get('builders') is None or held['builders'].pool is None:
                held['builders'] = Builders(root, study, workers)
            return held['builders'].build(points, cancelled)

        def close():
            if held.get('builders') is not None:
                held['builders'].close()
                held['builders'] = None
        evaluate.many, evaluate.close = many, close
    return evaluate
