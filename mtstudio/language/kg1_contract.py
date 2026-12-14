from __future__ import annotations
import re
from typing import Any
ID_PATTERN = re.compile('^[a-z][a-z0-9_]*$')
ATOMIC_TYPES = {'Point', 'Direction'}
RESOLUTION_STATES = {'Decomposed', 'Placeholder', 'Atomic'}
GEOMETRY_TYPES = {'GeometricAssembly', 'GeometricRegion', 'CrossSection', 'Profile', 'Surface', 'Curve', 'Line', 'Circle', 'Arc', 'Spline', 'Plane', 'Axis', 'Point', 'Direction'}
PARAMETER_TYPES = {'Length': 'LengthParameter', 'Angle': 'AngleParameter', 'Ratio': 'RatioParameter', 'Integer': 'IntegerParameter', 'Boolean': 'BooleanParameter', 'Real': 'GenericScalarParameter'}
PHYSICAL_RELATIONSHIPS = {'AttachedTo', 'ContainedIn', 'AdjacentTo', 'AlignedWith'}
GEOMETRY_RELATIONSHIPS = {'DefinedBy', 'BoundedBy', 'OrderedMember', 'SupportedBy', 'StartPoint', 'EndPoint', 'CenterPoint', 'LiesOn', 'References'}
DECOMPOSITION_RELATIONSHIPS = {'DefinedBy', 'BoundedBy', 'OrderedMember', 'StartPoint', 'EndPoint'}
PARAMETER_BINDING_ROLES = {'Start', 'End', 'Center', 'Direction', 'Boundary', 'Support', 'MeasuredObject', 'First', 'Second'}
MEASUREMENT_KINDS = {'Distance', 'ProjectedDistance', 'Radius', 'Diameter', 'Angle', 'Count', 'Ratio', 'Scalar'}
PROVENANCE_VALUES = {'User', 'Generated', 'Defaulted', 'Imported', 'Derived', 'Inferred'}
VALUE_STATES = {'Given', 'Derived', 'Placeholder', 'Resolved'}
GEOMETRY_MODES = {'FinalTargets', 'SourceTopology'}

def _collect_ids(items: Any, section: str, errors: list[str]) -> set[str]:
    if not isinstance(items, list):
        errors.append(f'{section} must be a list')
        return set()
    values: set[str] = set()
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            errors.append(f'{section}[{index}] must be an object')
            continue
        identifier = item.get('id')
        if not isinstance(identifier, str) or not ID_PATTERN.fullmatch(identifier):
            errors.append(f'{section}[{index}].id must match {ID_PATTERN.pattern}')
        elif identifier in values:
            errors.append(f'duplicate {section} id: {identifier}')
        else:
            values.add(identifier)
    return values

def _validate_source_refs(value: Any, owner: str, errors: list[str]) -> None:
    if value is None:
        return
    if not isinstance(value, list):
        errors.append(f'{owner}.source_refs must be a list')
        return
    for index, item in enumerate(value):
        if not isinstance(item, dict):
            errors.append(f'{owner}.source_refs[{index}] must be an object')
            continue
        for key in ('source_type', 'source_id', 'source_path'):
            if not isinstance(item.get(key), str) or not item[key].strip():
                errors.append(f'{owner}.source_refs[{index}].{key} must be non-empty')

def _validate_provenance(value: Any, owner: str, errors: list[str]) -> None:
    if value is not None and value not in PROVENANCE_VALUES:
        errors.append(f'{owner} has invalid provenance')

def _validate_value_state(value: Any, owner: str, errors: list[str]) -> None:
    if value is not None and value not in VALUE_STATES:
        errors.append(f'{owner} has invalid value_state')

def _validate_frame(frame: Any, owner: str, errors: list[str]) -> None:
    if not isinstance(frame, dict):
        errors.append(f'{owner} must be an object')
        return
    if frame.get('handedness') != 'RightHanded':
        errors.append(f'{owner} must be RightHanded')
    axes = frame.get('axes')
    if not isinstance(axes, dict) or set(axes) != {'x', 'y', 'z'}:
        errors.append(f'{owner} axes must define x, y, and z')
    elif not all((isinstance(value, str) and value.strip() for value in axes.values())):
        errors.append(f'{owner} axis meanings must be non-empty')
    transform = frame.get('transform_to_parent')
    if transform is not None:
        if not isinstance(transform, dict):
            errors.append(f'{owner}.transform_to_parent must be an object')
        else:
            for key in ('translation', 'rotation', 'scaling'):
                values = transform.get(key)
                if values is not None and (not isinstance(values, list) or len(values) != 3 or (not all((isinstance(item, (int, float)) and (not isinstance(item, bool)) for item in values)))):
                    errors.append(f'{owner}.transform_to_parent.{key} must be three numbers')
    _validate_provenance(frame.get('provenance'), owner, errors)
    _validate_source_refs(frame.get('source_refs'), owner, errors)

def normalize_architecture(architecture: dict[str, Any]) -> None:
    architecture.setdefault('physical_relationships', [])
    functions = architecture.get('functions')
    components = architecture.get('components')
    product = architecture.get('product')
    if not isinstance(functions, list) or not isinstance(components, list):
        return
    for component in components:
        if isinstance(component, dict):
            component.setdefault('quantity', 1)
    reserved = {item.get('id') for item in components if isinstance(item, dict) and isinstance(item.get('id'), str)}
    if isinstance(product, dict) and isinstance(product.get('id'), str):
        reserved.add(product['id'])
    mapping: dict[str, str] = {}
    assigned: set[str] = set()
    for function in functions:
        if not isinstance(function, dict) or not isinstance(function.get('id'), str):
            continue
        old_id = function['id']
        candidate = f'function_{old_id}' if old_id in reserved else old_id
        unique = candidate
        suffix = 2
        while unique in assigned or unique in reserved:
            unique = f'{candidate}_{suffix}'
            suffix += 1
        mapping.setdefault(old_id, unique)
        function['id'] = unique
        assigned.add(unique)
    for component in components:
        if isinstance(component, dict) and isinstance(component.get('function_ids'), list):
            component['function_ids'] = [mapping.get(identifier, identifier) for identifier in component['function_ids']]

def validate_architecture(architecture: dict[str, Any]) -> list[str]:
    normalize_architecture(architecture)
    errors: list[str] = []
    product = architecture.get('product')
    functions = architecture.get('functions')
    components = architecture.get('components')
    relationships = architecture.get('physical_relationships')
    if not isinstance(product, dict):
        return ['product must be an object']
    function_ids = _collect_ids(functions, 'functions', errors)
    component_ids = _collect_ids(components, 'components', errors)
    relationship_ids = _collect_ids(relationships, 'physical_relationships', errors)
    all_ids = function_ids | component_ids | relationship_ids
    if len(all_ids) != len(function_ids) + len(component_ids) + len(relationship_ids):
        errors.append('architecture IDs must be globally unique')
    for key in ('id', 'label', 'role'):
        if not isinstance(product.get(key), str) or not product[key].strip():
            errors.append(f'product.{key} must be a non-empty string')
    _validate_source_refs(product.get('source_refs'), 'product', errors)
    if isinstance(product.get('id'), str):
        if not ID_PATTERN.fullmatch(product['id']):
            errors.append(f'product.id must match {ID_PATTERN.pattern}')
        if product['id'] in all_ids:
            errors.append('product.id must be globally unique')
    parent_map: dict[str, str | None] = {}
    for item in components if isinstance(components, list) else []:
        if not isinstance(item, dict) or item.get('id') not in component_ids:
            continue
        identifier = item['id']
        for key in ('label', 'role'):
            if not isinstance(item.get(key), str) or not item[key].strip():
                errors.append(f'component {identifier} {key} must be non-empty')
        _validate_provenance(item.get('provenance'), f'component {identifier}', errors)
        _validate_source_refs(item.get('source_refs'), f'component {identifier}', errors)
        if item.get('reference_frame_id') is not None and (not isinstance(item.get('reference_frame_id'), str) or not item['reference_frame_id'].strip()):
            errors.append(f'component {identifier} reference_frame_id must be non-empty')
        symmetry = item.get('symmetry')
        if symmetry is not None:
            if not isinstance(symmetry, dict):
                errors.append(f'component {identifier} symmetry must be an object')
            else:
                if not isinstance(symmetry.get('type'), str) or not symmetry['type'].strip():
                    errors.append(f'component {identifier} symmetry.type must be non-empty')
                if not isinstance(symmetry.get('plane'), str) or not symmetry['plane'].strip():
                    errors.append(f'component {identifier} symmetry.plane must be non-empty')
                _validate_provenance(symmetry.get('provenance'), f'component {identifier} symmetry', errors)
                _validate_source_refs(symmetry.get('source_refs'), f'component {identifier} symmetry', errors)
        quantity = item.get('quantity')
        if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity < 1:
            errors.append(f'component {identifier} quantity must be a positive integer')
        parent = item.get('parent_id')
        parent_map[identifier] = parent
        if parent is not None and parent not in component_ids:
            errors.append(f'component {identifier} has unknown parent {parent}')
        refs = item.get('function_ids')
        if not isinstance(refs, list) or not refs:
            errors.append(f'component {identifier} needs at least one function')
        else:
            for ref in refs:
                if ref not in function_ids:
                    errors.append(f'component {identifier} references unknown function {ref}')
    for start in parent_map:
        seen: set[str] = set()
        current: str | None = start
        while current is not None:
            if current in seen:
                errors.append(f'component hierarchy contains a cycle at {current}')
                break
            seen.add(current)
            current = parent_map.get(current)
    for item in relationships if isinstance(relationships, list) else []:
        if not isinstance(item, dict):
            continue
        identifier = item.get('id')
        source = item.get('source_component_id')
        target = item.get('target_component_id')
        if source not in component_ids:
            errors.append(f'physical relationship {identifier} has unknown source {source}')
        if target not in component_ids:
            errors.append(f'physical relationship {identifier} has unknown target {target}')
        if source == target and source is not None:
            errors.append(f'physical relationship {identifier} cannot connect an object to itself')
        relationship_kind = item.get('relationship_kind')
        if relationship_kind not in PHYSICAL_RELATIONSHIPS:
            errors.append(f'physical relationship {identifier} has unsupported kind')
        _validate_provenance(item.get('provenance'), f'physical relationship {identifier}', errors)
        _validate_source_refs(item.get('source_refs'), f'physical relationship {identifier}', errors)
        if relationship_kind == 'ContainedIn' and target in parent_map and (parent_map.get(target) == source):
            errors.append(f'physical relationship {identifier} is reversed: ContainedIn must point from the contained component to its container')
        if not isinstance(item.get('role'), str) or not item['role'].strip():
            errors.append(f'physical relationship {identifier} needs a role')
    return list(dict.fromkeys(errors))

def _normalized_id(original: str, component_id: str, assigned: set[str], fallback: str) -> str:
    candidate = original
    if not candidate.startswith(f'{component_id}_'):
        candidate = f'{component_id}_{candidate}'
    candidate = re.sub('[^a-z0-9_]', '_', candidate.lower())
    if not candidate or not candidate[0].isalpha():
        candidate = f'{component_id}_{fallback}'
    unique = candidate
    suffix = 2
    while unique in assigned:
        unique = f'{candidate}_{suffix}'
        suffix += 1
    assigned.add(unique)
    return unique

def normalize_component_geometry(response: dict[str, Any], component: dict[str, Any]) -> None:
    component_id = component['id']
    response['component_id'] = component_id
    objects = response.get('geometry_objects')
    if not isinstance(objects, list):
        return
    response.setdefault('parameters', [])
    response.setdefault('geometry_relations', [])
    response.setdefault('parameter_bindings', [])
    response.setdefault('coordinate_frame', {'id': f'{component_id}_frame', 'parent_frame_id': 'product_global', 'handedness': 'RightHanded', 'axes': {'x': 'ForeAft', 'y': 'PortStarboard', 'z': 'Vertical'}, 'provenance': 'Defaulted'})
    assigned: set[str] = set()
    object_mapping: dict[str, str] = {}
    for index, item in enumerate(objects, start=1):
        if not isinstance(item, dict) or not isinstance(item.get('id'), str):
            continue
        old_id = item['id']
        object_mapping[old_id] = _normalized_id(old_id, component_id, assigned, f'geometry_{index}')
    for item in objects:
        if not isinstance(item, dict):
            continue
        old_id = item.get('id')
        if old_id in object_mapping:
            item['id'] = object_mapping[old_id]
        item.setdefault('roles', [])
        type_name = item.get('type')
        item.setdefault('concepts', [f'Geometry.{type_name}'] if isinstance(type_name, str) else [])
    relations = response['geometry_relations']
    if not relations:
        for item in objects:
            if not isinstance(item, dict):
                continue
            for index, target in enumerate(item.pop('defined_by', []), start=1):
                relations.append({'id': f"{item['id']}_defined_by_{index}", 'subject_id': item['id'], 'predicate': 'DefinedBy', 'object_id': object_mapping.get(target, target), 'sequence_index': None})
            for index, target in enumerate(item.pop('ordered_members', []), start=1):
                relations.append({'id': f"{item['id']}_member_{index}", 'subject_id': item['id'], 'predicate': 'OrderedMember', 'object_id': object_mapping.get(target, target), 'sequence_index': index})
            item.pop('coordinates', None)
            item.pop('unit', None)
    relation_mapping: dict[str, str] = {}
    for index, item in enumerate(relations, start=1):
        if not isinstance(item, dict) or not isinstance(item.get('id'), str):
            continue
        old_id = item['id']
        relation_mapping[old_id] = _normalized_id(old_id, component_id, assigned, f'relation_{index}')
    for item in relations:
        if not isinstance(item, dict):
            continue
        if item.get('id') in relation_mapping:
            item['id'] = relation_mapping[item['id']]
        item['subject_id'] = object_mapping.get(item.get('subject_id'), item.get('subject_id'))
        item['object_id'] = object_mapping.get(item.get('object_id'), item.get('object_id'))
        item.setdefault('sequence_index', None)
    decomposed_subjects = {item.get('subject_id') for item in relations if isinstance(item, dict) and item.get('predicate') in DECOMPOSITION_RELATIONSHIPS}
    for item in objects:
        if not isinstance(item, dict):
            continue
        if response.get('geometry_mode') == 'FinalTargets':
            item['resolution_state'] = 'Placeholder'
        elif item.get('type') in ATOMIC_TYPES:
            item['resolution_state'] = 'Atomic'
        elif item.get('id') in decomposed_subjects:
            item['resolution_state'] = 'Decomposed'
        else:
            item['resolution_state'] = 'Placeholder'
    parameter_mapping: dict[str, str] = {}
    parameters = response['parameters']
    for index, item in enumerate(parameters, start=1):
        if not isinstance(item, dict) or not isinstance(item.get('id'), str):
            continue
        old_id = item['id']
        parameter_mapping[old_id] = _normalized_id(old_id, component_id, assigned, f'parameter_{index}')
    for item in parameters:
        if not isinstance(item, dict):
            continue
        if item.get('id') in parameter_mapping:
            item['id'] = parameter_mapping[item['id']]
        item.setdefault('provenance', 'Defaulted')
        item.setdefault('unit', None)
    bindings = response['parameter_bindings']
    binding_mapping: dict[str, str] = {}
    for index, item in enumerate(bindings, start=1):
        if not isinstance(item, dict) or not isinstance(item.get('id'), str):
            continue
        old_id = item['id']
        binding_mapping[old_id] = _normalized_id(old_id, component_id, assigned, f'binding_{index}')
    for item in bindings:
        if not isinstance(item, dict):
            continue
        if item.get('id') in binding_mapping:
            item['id'] = binding_mapping[item['id']]
        item['parameter_id'] = parameter_mapping.get(item.get('parameter_id'), item.get('parameter_id'))
        item['geometry_object_id'] = object_mapping.get(item.get('geometry_object_id'), item.get('geometry_object_id'))
        item.setdefault('sequence_index', None)

def _validate_component_payload(response: dict[str, Any], expected_component_id: str, *, require_complete_bindings: bool=True) -> list[str]:
    errors: list[str] = []
    if response.get('component_id') != expected_component_id:
        errors.append(f"component_id must be exactly '{expected_component_id}'")
    objects = response.get('geometry_objects')
    relations = response.get('geometry_relations')
    parameters = response.get('parameters')
    bindings = response.get('parameter_bindings')
    frame = response.get('coordinate_frame')
    object_ids = _collect_ids(objects, 'geometry_objects', errors)
    relation_ids = _collect_ids(relations, 'geometry_relations', errors)
    parameter_ids = _collect_ids(parameters, 'parameters', errors)
    binding_ids = _collect_ids(bindings, 'parameter_bindings', errors)
    all_ids = object_ids | relation_ids | parameter_ids | binding_ids
    expected = sum(map(len, (object_ids, relation_ids, parameter_ids, binding_ids)))
    if len(all_ids) != expected:
        errors.append('component geometry IDs must be globally unique')
    if not object_ids:
        errors.append('geometry_objects must be non-empty')
    if not parameter_ids and response.get('geometry_mode') != 'SourceTopology':
        errors.append('parameters must be non-empty')
    _validate_source_refs(response.get('source_refs'), 'component geometry', errors)
    if frame is not None:
        _validate_frame(frame, 'coordinate_frame', errors)
    frames = response.get('coordinate_frames')
    if frames is not None:
        if not isinstance(frames, list):
            errors.append('coordinate_frames must be a list')
        else:
            frame_ids: set[str] = set()
            for index, item in enumerate(frames):
                _validate_frame(item, f'coordinate_frames[{index}]', errors)
                identifier = item.get('id') if isinstance(item, dict) else None
                if isinstance(identifier, str):
                    if identifier in frame_ids:
                        errors.append(f'duplicate coordinate frame id: {identifier}')
                    frame_ids.add(identifier)
    object_map = {item['id']: item for item in (objects if isinstance(objects, list) else []) if isinstance(item, dict) and item.get('id') in object_ids}
    for identifier, item in object_map.items():
        if not identifier.startswith(f'{expected_component_id}_'):
            errors.append(f"geometry id {identifier} must start with '{expected_component_id}_'")
        if item.get('type') not in GEOMETRY_TYPES:
            errors.append(f'geometry object {identifier} has unsupported type')
        if not isinstance(item.get('label'), str) or not item['label'].strip():
            errors.append(f'geometry object {identifier} needs a label')
        if not isinstance(item.get('roles'), list):
            errors.append(f'geometry object {identifier} roles must be a list')
        concepts = item.get('concepts')
        if not isinstance(concepts, list) or not concepts or (not all((isinstance(value, str) and '.' in value for value in concepts))):
            errors.append(f'geometry object {identifier} needs semantic concepts')
        if item.get('resolution_state') not in RESOLUTION_STATES:
            errors.append(f'geometry object {identifier} has invalid resolution_state')
        _validate_provenance(item.get('provenance'), f'geometry object {identifier}', errors)
        _validate_value_state(item.get('value_state'), f'geometry object {identifier}', errors)
        _validate_source_refs(item.get('source_refs'), f'geometry object {identifier}', errors)
        if item.get('frame_id') is not None and (not isinstance(item.get('frame_id'), str) or not item['frame_id'].strip()):
            errors.append(f'geometry object {identifier} frame_id must be non-empty')
    relation_map = {item['id']: item for item in (relations if isinstance(relations, list) else []) if isinstance(item, dict) and item.get('id') in relation_ids}
    decomposition_children: dict[str, list[str]] = {identifier: [] for identifier in object_ids}
    adjacency: dict[str, set[str]] = {identifier: set() for identifier in object_ids}
    referenced: set[str] = set()
    ordered_indices: dict[str, set[int]] = {}
    for identifier, item in relation_map.items():
        source = item.get('subject_id')
        target = item.get('object_id')
        predicate = item.get('predicate')
        if source not in object_ids:
            errors.append(f'geometry relation {identifier} has unknown subject {source}')
        if target not in object_ids:
            errors.append(f'geometry relation {identifier} has unknown object {target}')
        if source == target and source is not None:
            errors.append(f'geometry relation {identifier} cannot be self-referential')
        if predicate not in GEOMETRY_RELATIONSHIPS:
            errors.append(f'geometry relation {identifier} has unsupported predicate')
            continue
        _validate_provenance(item.get('provenance'), f'geometry relation {identifier}', errors)
        _validate_source_refs(item.get('source_refs'), f'geometry relation {identifier}', errors)
        if source in object_ids and target in object_ids and (source != target):
            adjacency[source].add(target)
            adjacency[target].add(source)
        target_type = object_map.get(target, {}).get('type')
        if predicate in {'StartPoint', 'EndPoint', 'CenterPoint'} and target_type != 'Point':
            errors.append(f'{predicate} relation {identifier} must target a Point')
        if predicate == 'SupportedBy' and target_type not in {'Plane', 'Surface'}:
            errors.append(f'SupportedBy relation {identifier} must target Plane or Surface')
        if predicate == 'OrderedMember':
            index = item.get('sequence_index')
            if not isinstance(index, int) or isinstance(index, bool) or index < 1:
                errors.append(f'OrderedMember relation {identifier} needs a positive sequence_index')
            elif index in ordered_indices.setdefault(str(source), set()):
                errors.append(f'geometry object {source} has duplicate sequence index {index}')
            else:
                ordered_indices[str(source)].add(index)
        elif item.get('sequence_index') is not None:
            errors.append(f'geometry relation {identifier} cannot define sequence_index')
        if predicate in DECOMPOSITION_RELATIONSHIPS and source in object_ids and (target in object_ids):
            decomposition_children[source].append(target)
            referenced.add(target)
    for identifier, item in object_map.items():
        children = decomposition_children[identifier]
        type_name = item.get('type')
        state = item.get('resolution_state')
        if type_name in ATOMIC_TYPES and state != 'Atomic':
            errors.append(f'atomic geometry object {identifier} must have state Atomic')
        if type_name not in ATOMIC_TYPES and state == 'Atomic':
            errors.append(f'non-atomic geometry object {identifier} cannot have state Atomic')
        if state == 'Atomic' and children:
            errors.append(f'atomic geometry object {identifier} cannot decompose')
        if state == 'Placeholder' and children:
            errors.append(f'placeholder geometry object {identifier} cannot decompose')
        if state == 'Decomposed' and (not children):
            errors.append(f'geometry object {identifier} needs a method-neutral decomposition relation')

    def reaches_atomic(identifier: str, path: set[str]) -> bool:
        if identifier in path:
            errors.append(f'geometry decomposition contains a cycle at {identifier}')
            return False
        if object_map.get(identifier, {}).get('resolution_state') in {'Atomic', 'Placeholder'}:
            return True
        children = decomposition_children.get(identifier, [])
        return bool(children) and all((reaches_atomic(child, path | {identifier}) for child in children))
    roots = object_ids - referenced
    if not roots:
        errors.append('component geometry has no acyclic root object')
    for root in roots:
        if not reaches_atomic(root, set()):
            errors.append(f'root geometry object {root} does not reach an Atomic or Placeholder object')
    if object_ids:
        components: list[set[str]] = []
        unseen = set(object_ids)
        while unseen:
            first = min(unseen)
            connected = {first}
            pending = [first]
            while pending:
                current = pending.pop()
                for neighbor in adjacency[current] - connected:
                    connected.add(neighbor)
                    pending.append(neighbor)
            components.append(connected)
            unseen -= connected
        components.sort(key=lambda group: (-len(group), sorted(group)))
        disconnected = sorted((identifier for group in components[1:] for identifier in group))
        if disconnected and response.get('geometry_mode') != 'SourceTopology':
            errors.append('component geometry contains disconnected object(s): ' + ', '.join(disconnected))
    parameter_map = {item['id']: item for item in (parameters if isinstance(parameters, list) else []) if isinstance(item, dict) and item.get('id') in parameter_ids}
    binding_roles: dict[str, set[str]] = {identifier: set() for identifier in parameter_ids}
    binding_targets: dict[str, dict[str, set[str]]] = {identifier: {} for identifier in parameter_ids}
    for identifier, item in parameter_map.items():
        if not identifier.startswith(f'{expected_component_id}_'):
            errors.append(f"parameter id {identifier} must start with '{expected_component_id}_'")
        type_name = item.get('type')
        value = item.get('default_value')
        if type_name not in PARAMETER_TYPES:
            errors.append(f'parameter {identifier} has unsupported type')
        elif type_name == 'Boolean':
            if not isinstance(value, bool):
                errors.append(f'Boolean parameter {identifier} needs a Boolean default')
        elif type_name == 'Integer':
            if not isinstance(value, int) or isinstance(value, bool):
                errors.append(f'Integer parameter {identifier} needs an integer default')
        elif not isinstance(value, (int, float)) or isinstance(value, bool):
            errors.append(f'numeric parameter {identifier} needs a numeric default')
        if type_name in {'Length', 'Angle'} and (not item.get('unit')):
            errors.append(f'parameter {identifier} requires a unit')
        if item.get('provenance') not in PROVENANCE_VALUES:
            errors.append(f'parameter {identifier} has invalid provenance')
        _validate_value_state(item.get('value_state'), f'parameter {identifier}', errors)
        _validate_source_refs(item.get('source_refs'), f'parameter {identifier}', errors)
        if item.get('measurement_kind') not in MEASUREMENT_KINDS:
            errors.append(f'parameter {identifier} has unsupported measurement_kind')
    for item in bindings if isinstance(bindings, list) else []:
        if not isinstance(item, dict):
            continue
        identifier = item.get('id')
        parameter_id = item.get('parameter_id')
        geometry_id = item.get('geometry_object_id')
        role = item.get('role')
        if parameter_id not in parameter_ids:
            errors.append(f'parameter binding {identifier} has unknown parameter {parameter_id}')
        if geometry_id not in object_ids:
            errors.append(f'parameter binding {identifier} has unknown geometry {geometry_id}')
        if role not in PARAMETER_BINDING_ROLES:
            errors.append(f'parameter binding {identifier} has unsupported role')
        elif parameter_id in binding_roles:
            binding_roles[parameter_id].add(role)
            if geometry_id in object_ids:
                binding_targets[parameter_id].setdefault(role, set()).add(geometry_id)
        _validate_provenance(item.get('provenance'), f'parameter binding {identifier}', errors)
        _validate_source_refs(item.get('source_refs'), f'parameter binding {identifier}', errors)
        index = item.get('sequence_index')
        if index is not None and (not isinstance(index, int) or isinstance(index, bool) or index < 1):
            errors.append(f'parameter binding {identifier} has invalid sequence_index')
    for identifier, item in parameter_map.items():
        roles = binding_roles[identifier]
        kind = item.get('measurement_kind')
        required: set[str] = set()
        if kind == 'Distance':
            required = {'Start', 'End'}
        elif kind == 'ProjectedDistance':
            required = {'Start', 'End', 'Direction'}
        elif kind in {'Radius', 'Diameter'}:
            required = {'Center', 'Boundary'}
        elif kind == 'Angle':
            required = {'First', 'Second'}
        elif kind in {'Count', 'Ratio', 'Scalar'}:
            required = {'MeasuredObject'}
        missing = required - roles
        if missing and require_complete_bindings:
            errors.append(f'parameter {identifier} is missing binding role(s): ' + ', '.join(sorted(missing)))
        if require_complete_bindings and (not missing):
            distinct_pair: tuple[str, str] | None = None
            if kind in {'Distance', 'ProjectedDistance'}:
                distinct_pair = ('Start', 'End')
            elif kind in {'Radius', 'Diameter'}:
                distinct_pair = ('Center', 'Boundary')
            elif kind == 'Angle':
                distinct_pair = ('First', 'Second')
            if distinct_pair is not None:
                first_role, second_role = distinct_pair
                first_targets = binding_targets[identifier].get(first_role, set())
                second_targets = binding_targets[identifier].get(second_role, set())
                if not any((first != second for first in first_targets for second in second_targets)):
                    errors.append(f'parameter {identifier} roles {first_role} and {second_role} must bind distinct geometry objects')
    return list(dict.fromkeys(errors))

def validate_component_geometry(response: dict[str, Any], component: dict[str, Any], architecture: dict[str, Any]) -> list[str]:
    mode = response.get('geometry_mode')
    if mode is not None and mode not in GEOMETRY_MODES:
        return [f"geometry_mode must be one of {', '.join(sorted(GEOMETRY_MODES))}"]
    if response.get('geometry_mode') == 'FinalTargets' or (mode != 'SourceTopology' and (not response.get('geometry_relations')) and (not response.get('parameter_bindings'))):
        return validate_component_geometry_targets(response, component, architecture)
    normalize_component_geometry(response, component)
    return _validate_component_payload(response, component['id'], require_complete_bindings=mode != 'SourceTopology')

def validate_component_geometry_targets(response: dict[str, Any], component: dict[str, Any], architecture: dict[str, Any]) -> list[str]:
    """Validate a method-neutral list of final outputs and unbound parameters."""
    normalize_component_geometry(response, component)
    errors: list[str] = []
    component_id = component['id']
    if response.get('component_id') != component_id:
        errors.append(f"component_id must be exactly '{component_id}'")
    objects = response.get('geometry_objects')
    parameters = response.get('parameters')
    relations = response.get('geometry_relations')
    bindings = response.get('parameter_bindings')
    frame = response.get('coordinate_frame')
    object_ids = _collect_ids(objects, 'geometry_objects', errors)
    parameter_ids = _collect_ids(parameters, 'parameters', errors)
    if not object_ids:
        errors.append('geometry_objects must contain at least one final target')
    if relations:
        errors.append('FinalTargets geometry cannot contain construction relations')
    if bindings:
        errors.append('FinalTargets parameters must remain unbound')
    if not isinstance(frame, dict):
        errors.append('coordinate_frame must be an object')
    else:
        _validate_frame(frame, 'coordinate_frame', errors)
    for item in objects if isinstance(objects, list) else []:
        if not isinstance(item, dict) or item.get('id') not in object_ids:
            continue
        identifier = item['id']
        if not identifier.startswith(f'{component_id}_'):
            errors.append(f"geometry id {identifier} must start with '{component_id}_'")
        if item.get('type') not in GEOMETRY_TYPES:
            errors.append(f'geometry object {identifier} has unsupported type')
        if not isinstance(item.get('label'), str) or not item['label'].strip():
            errors.append(f'geometry object {identifier} needs a label')
        if not isinstance(item.get('roles'), list) or not item.get('roles'):
            errors.append(f'geometry object {identifier} needs at least one role')
        concepts = item.get('concepts')
        if not isinstance(concepts, list) or not concepts or (not all((isinstance(value, str) and '.' in value for value in concepts))):
            errors.append(f'geometry object {identifier} needs semantic concepts')
        if item.get('resolution_state') != 'Placeholder':
            errors.append(f'final target {identifier} must have resolution_state Placeholder')
        _validate_provenance(item.get('provenance'), f'geometry object {identifier}', errors)
        _validate_value_state(item.get('value_state'), f'geometry object {identifier}', errors)
        _validate_source_refs(item.get('source_refs'), f'geometry object {identifier}', errors)
    for item in parameters if isinstance(parameters, list) else []:
        if not isinstance(item, dict) or item.get('id') not in parameter_ids:
            continue
        identifier = item['id']
        if not identifier.startswith(f'{component_id}_'):
            errors.append(f"parameter id {identifier} must start with '{component_id}_'")
        type_name = item.get('type')
        value = item.get('default_value')
        if type_name not in PARAMETER_TYPES:
            errors.append(f'parameter {identifier} has unsupported type')
        elif type_name == 'Boolean' and (not isinstance(value, bool)):
            errors.append(f'Boolean parameter {identifier} needs a Boolean default')
        elif type_name == 'Integer' and (not isinstance(value, int) or isinstance(value, bool)):
            errors.append(f'Integer parameter {identifier} needs an integer default')
        elif type_name not in {'Boolean', 'Integer'} and (not isinstance(value, (int, float)) or isinstance(value, bool)):
            errors.append(f'numeric parameter {identifier} needs a numeric default')
        if type_name in {'Length', 'Angle'} and (not item.get('unit')):
            errors.append(f'parameter {identifier} requires a unit')
        if item.get('provenance') not in PROVENANCE_VALUES:
            errors.append(f'parameter {identifier} has invalid provenance')
        _validate_value_state(item.get('value_state'), f'parameter {identifier}', errors)
        _validate_source_refs(item.get('source_refs'), f'parameter {identifier}', errors)
        if item.get('measurement_kind') not in MEASUREMENT_KINDS:
            errors.append(f'parameter {identifier} has unsupported measurement_kind')
    return list(dict.fromkeys(errors))
