from __future__ import annotations
import copy
from typing import Any
INPUT_MIGRATIONS = {'profile1': 'startProfile', 'profile2': 'endProfile', 'guideCurve1': 'guideA', 'guideCurve2': 'guideB'}

def default_coordinate_frame(owner_id: str, scope: str) -> dict[str, Any]:
    return {'id': f'{owner_id}_frame', 'parent_frame_id': None if scope == 'Product' else 'product_global', 'handedness': 'RightHanded', 'axes': {'x': 'ForeAft', 'y': 'PortStarboard', 'z': 'Vertical'}, 'provenance': 'Defaulted'}

def normalize_recipe(recipe: dict[str, Any], geometry: dict[str, Any] | None=None, *, catalog_revision_id: int | None=None) -> dict[str, Any]:
    """Lift goal parameters and add new recipe fields without losing old work."""
    result = copy.deepcopy(recipe)
    result.setdefault('objects', [])
    result.setdefault('methods', [])
    if catalog_revision_id is not None:
        result['catalog_revision_id'] = int(catalog_revision_id)
    frame = (geometry or {}).get('coordinate_frame')
    result.setdefault('coordinate_frame', copy.deepcopy(frame) if isinstance(frame, dict) else default_coordinate_frame(result.get('owner_id', 'component'), result.get('scope', 'Component')))
    result.setdefault('binding_policy', {'start_section_fixed': True, 'ordered_point_anchor': 'First', 'underconstrained': 'LeaveUnbound'})
    result.setdefault('semantic_roles', [])
    result.setdefault('value_bindings', [])
    result.setdefault('unresolved_parameters', [])
    existing = {item.get('id'): item for item in result.get('parameters', []) if isinstance(item, dict) and item.get('id')}
    lifted: list[dict[str, Any]] = []
    source_parameters = (geometry or {}).get('parameters')
    if not isinstance(source_parameters, list):
        source_parameters = list(existing.values())
    for source in source_parameters:
        if not isinstance(source, dict) or not source.get('id'):
            continue
        previous = existing.get(source['id'], {})
        lifted.append({**copy.deepcopy(source), 'status': previous.get('status', 'Unbound')})
    result['parameters'] = lifted
    for method in result['methods']:
        inputs = method.get('inputs')
        if not isinstance(inputs, dict):
            continue
        migrated: dict[str, Any] = {}
        for name, values in inputs.items():
            migrated[INPUT_MIGRATIONS.get(name, name)] = values
        method['inputs'] = migrated
    _refresh_parameter_statuses(result)
    return result

def _refresh_parameter_statuses(recipe: dict[str, Any]) -> None:
    bound = {identifier for item in recipe.get('value_bindings', []) if item.get('status') == 'Bound' for identifier in item.get('parameter_ids', [item.get('parameter_id')])}
    unresolved = set(recipe.get('unresolved_parameters', []))
    for parameter in recipe.get('parameters', []):
        identifier = parameter.get('id')
        parameter['status'] = 'Bound' if identifier in bound else 'Unbound'
        if identifier in bound:
            unresolved.discard(identifier)
        elif identifier:
            unresolved.add(identifier)
    recipe['unresolved_parameters'] = sorted(unresolved)
