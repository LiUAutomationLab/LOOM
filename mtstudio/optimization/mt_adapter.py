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
        if low is None or high is None or low >= high:   # no declared domain: offer +/-50% around the default
            low, high = (value * 0.5, value * 1.5) if value > 0 else ((value * 1.5, value * 0.5) if value < 0 else (-1.0, 1.0))
        rows.append({'id': row['id'], 'label': row['label'], 'type': row['type'], 'unit': row.get('unit', ''),
                     'default': float(value), 'minimum': float(low), 'maximum': float(high),
                     'kind': 'int' if row['type'] == 'Integer' else 'real'})
    return {'source_path': source_path, 'parameters': rows,
            'responses': [{'name': n, 'description': d} for n, d in BASE_RESPONSES]}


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


def make_evaluator(root, study):
    """Return function(inputs) -> responses for the study's model. Variables map to parameter ids by ``target``."""
    source_path = study.get('model')
    if not source_path:
        raise ValueError('The study does not name a model')
    targets = {v['name']: v.get('target') for v in study['variables']}
    missing = [name for name, target in targets.items() if not target]
    if missing:
        raise ValueError('Variables not bound to a model parameter: ' + ', '.join(missing))

    wanted = responses_needed(study)
    from mtstudio.kernel.mesh_origin import mark_parts

    def evaluate(inputs):
        values = {targets[name]: (int(round(v)) if next(x for x in study['variables'] if x['name'] == name)['kind'] == 'int' else v)
                  for name, v in inputs.items()}
        result = evaluate_library_workspace(root, {'source_path': source_path, 'parameter_values': values})
        meshes = result.get('wireframe', {}).get('meshes', [])
        if not meshes:
            raise ValueError('; '.join(result.get('warnings') or ['model produced no geometry']))
        return {**model_outputs(result['wireframe']), **responses_from_meshes(mark_parts(meshes, root), wanted)}
    return evaluate
