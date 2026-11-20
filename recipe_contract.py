from __future__ import annotations
from typing import Any
from kg1_contract import GEOMETRY_TYPES
from recipe_parameter_binding import normalize_recipe
MT_INPUT_TYPES = {'Geometry': {'GeometricAssembly'}, 'GeometryCollection': {'GeometricAssembly'}, 'SolidCollection': {'GeometricAssembly', 'GeometricRegion'}, 'Solid': {'GeometricRegion'}, 'Surface': {'Surface'}, 'ClosedProfile': {'CrossSection', 'Profile'}, 'Profile': {'CrossSection', 'Profile'}, 'SplineCurve': {'Spline', 'Curve'}, 'Curve': {'Curve', 'Line', 'Circle', 'Arc', 'Spline'}, 'Line3D': {'Line'}, 'Line2D': {'Line'}, 'Line': {'Line'}, 'Circle': {'Circle'}, 'Arc': {'Arc'}, 'Plane': {'Plane'}, 'Axis': {'Axis'}, 'Point3D': {'Point'}, 'Point': {'Point'}, 'Direction3D': {'Direction'}, 'Direction': {'Direction'}}

MT_INPUT_TYPES['GeometryMember'] = GEOMETRY_TYPES

def seed_recipe(scope: str, owner_id: str, goal_revision_id: int, catalog_revision_id: int, geometry: dict[str, Any]) -> dict[str, Any]:
    """Create an unsaved manual recipe containing only approved goal objects."""
    required_object_ids: set[str] | None = None
    if geometry.get('geometry_mode') == 'SourceTopology':
        object_ids = {item['id'] for item in geometry.get('geometry_objects', []) if isinstance(item, dict) and isinstance(item.get('id'), str)}
        decomposition_targets = {item['object_id'] for item in geometry.get('geometry_relations', []) if isinstance(item, dict) and item.get('predicate') in {'DefinedBy', 'BoundedBy', 'OrderedMember', 'StartPoint', 'EndPoint'} and (item.get('object_id') in object_ids)}
        required_object_ids = object_ids - decomposition_targets
        if not required_object_ids:
            required_object_ids = object_ids
    recipe = {'scope': scope, 'owner_id': owner_id, 'goal_revision_id': goal_revision_id, 'catalog_revision_id': catalog_revision_id, 'objects': [{'id': item['id'], 'type': item['type'], 'label': item.get('label') or item['id'], 'origin': 'Goal' if required_object_ids is None or item['id'] in required_object_ids else 'Existing', 'required': required_object_ids is None or item['id'] in required_object_ids, 'producer_method_instance_id': None} for item in geometry.get('geometry_objects', [])], 'methods': []}
    return normalize_recipe(recipe, geometry)

def validate_recipe(recipe: dict[str, Any], catalog: dict[str, Any], *, complete: bool=False) -> list[str]:
    """Validate explicit user selections; never infer, rank, or choose methods."""
    normalized = normalize_recipe(recipe)
    recipe.clear()
    recipe.update(normalized)
    problems: list[str] = []
    if recipe.get('scope') not in {'Product', 'Component'}:
        problems.append('scope must be Product or Component')
    if not isinstance(recipe.get('owner_id'), str) or not recipe.get('owner_id'):
        problems.append('owner_id is required')
    objects = recipe.get('objects')
    methods = recipe.get('methods')
    if not isinstance(objects, list) or not isinstance(methods, list):
        return problems + ['objects and methods must be arrays']
    frame = recipe.get('coordinate_frame')
    if not isinstance(frame, dict):
        problems.append('coordinate_frame must be an object')
    else:
        if frame.get('handedness') != 'RightHanded':
            problems.append('coordinate_frame must be RightHanded')
        axes = frame.get('axes')
        if not isinstance(axes, dict) or set(axes) != {'x', 'y', 'z'}:
            problems.append('coordinate_frame axes must define x, y, and z')
    parameters = recipe.get('parameters')
    semantic_roles = recipe.get('semantic_roles')
    value_bindings = recipe.get('value_bindings')
    if not isinstance(parameters, list):
        problems.append('parameters must be an array')
        parameters = []
    if not isinstance(semantic_roles, list):
        problems.append('semantic_roles must be an array')
        semantic_roles = []
    if not isinstance(value_bindings, list):
        problems.append('value_bindings must be an array')
        value_bindings = []
    parameter_by_id: dict[str, dict[str, Any]] = {}
    for parameter in parameters:
        identifier = parameter.get('id') if isinstance(parameter, dict) else None
        if not isinstance(identifier, str) or not identifier:
            problems.append('every recipe parameter needs an id')
        elif identifier in parameter_by_id:
            problems.append(f'duplicate recipe parameter id: {identifier}')
        else:
            parameter_by_id[identifier] = parameter
    object_by_id: dict[str, dict[str, Any]] = {}
    for item in objects:
        identifier = item.get('id')
        if not isinstance(identifier, str) or not identifier:
            problems.append('every recipe object needs an id')
        elif identifier in object_by_id:
            problems.append(f'duplicate recipe object id: {identifier}')
        else:
            object_by_id[identifier] = item
    from mt_catalog_identity import method_index
    catalog_methods = method_index(catalog)
    for instance in methods:
        definition = catalog_methods.get(instance.get('method_id'))
        if definition:
            instance['method_id'] = definition['id']
    from mt_method_ports import recipe_port_graph
    port_graph = recipe_port_graph(recipe, catalog)
    public_ports = {}
    public_types = {}
    for row in port_graph['instances']:
        for port in row['outputs']:
            public_ports[row['id'], port['id']] = port['object_id']
            public_types[row['id'], port['id']] = port['type']
            actual = object_by_id.get(port['object_id'])
            if actual and actual['type'] not in MT_INPUT_TYPES.get(port['type'], {port['type']}):
                problems.append(f"{row['id']}.{port['id']}: public output type does not match {actual['type']}")
    method_by_id: dict[str, dict[str, Any]] = {}
    output_owner: dict[str, str] = {}
    dependency_graph: dict[str, set[str]] = {}
    for instance in methods:
        instance_id = instance.get('id')
        method_id = instance.get('method_id')
        output_id = instance.get('output_object_id')
        if not isinstance(instance_id, str) or not instance_id:
            problems.append('every method instance needs an id')
            continue
        if instance_id in method_by_id:
            problems.append(f'duplicate method instance id: {instance_id}')
            continue
        method_by_id[instance_id] = instance
        method = catalog_methods.get(method_id)
        if method is None or not method.get('selectable'):
            if method_id in catalog_methods.ambiguous:
                problems.append(f'{instance_id}: ambiguous legacy method ID {method_id}; reconnect using its qualified MT class')
            else:
                problems.append(f'{instance_id}: unknown or unavailable method {method_id}')
            continue
        signature = method.get('method_signature')
        if not signature:
            problems.append(f'{instance_id}: method {method_id} has no methodSignature')
            continue
        output = object_by_id.get(output_id)
        if output is None:
            problems.append(f'{instance_id}: output object {output_id} does not exist')
            continue
        if output['type'] not in method.get('kg1_types', []):
            problems.append(f"{instance_id}: {method['mt_name']} cannot produce {output['type']}")
        if output_id in output_owner:
            problems.append(f'{output_id}: more than one producing method')
        output_owner[output_id] = instance_id
        if output.get('producer_method_instance_id') != instance_id:
            problems.append(f'{output_id}: producer reference does not match {instance_id}')
        declared_inputs = {item['name']: item for item in signature.get('geometry_inputs', [])}
        bound_inputs = instance.get('inputs', {})
        if not isinstance(bound_inputs, dict):
            problems.append(f'{instance_id}: inputs must be an object')
            continue
        for unknown in sorted(set(bound_inputs) - set(declared_inputs)):
            problems.append(f'{instance_id}: unknown input slot {unknown}')
        dependencies: set[str] = set()
        for slot_name, slot in declared_inputs.items():
            bound_ids = bound_inputs.get(slot_name, [])
            if not isinstance(bound_ids, list):
                problems.append(f'{instance_id}.{slot_name}: binding must be an array')
                continue
            if len(bound_ids) != len(set(bound_ids)):
                problems.append(f'{instance_id}.{slot_name}: the same object cannot be connected more than once')
            if complete and len(bound_ids) < slot['minimum']:
                problems.append(f"{instance_id}.{slot_name}: needs at least {slot['minimum']} object(s)")
            maximum = slot.get('maximum')
            if maximum is not None and len(bound_ids) > maximum:
                problems.append(f'{instance_id}.{slot_name}: accepts at most {maximum} object(s)')
            accepted = MT_INPUT_TYPES.get(slot['type'], {slot['type']})
            for bound_id in bound_ids:
                bound = object_by_id.get(bound_id)
                if bound is None:
                    problems.append(f'{instance_id}.{slot_name}: object {bound_id} does not exist')
                elif bound['type'] not in accepted:
                    problems.append(f"{instance_id}.{slot_name}: {bound['type']} is not compatible with {slot['type']}")
                else:
                    producer = bound.get('producer_method_instance_id')
                    if producer:
                        dependencies.add(producer)
        dependency_graph[instance_id] = dependencies
        port_bindings = instance.get('input_port_bindings', {})
        if not isinstance(port_bindings, dict):
            problems.append(f'{instance_id}: named port bindings must be an object')
            continue
        for slot, endpoints in port_bindings.items():
            if slot not in declared_inputs:
                problems.append(f'{instance_id}: unknown named input port {slot}')
                continue
            identifiers = bound_inputs.get(slot, [])
            if not isinstance(endpoints, list) or len(endpoints) != len(identifiers):
                problems.append(f'{instance_id}.{slot}: named port bindings must match input count')
                continue
            for index, endpoint in enumerate(endpoints):
                if endpoint is None:
                    continue
                if not isinstance(endpoint, dict):
                    problems.append(f'{instance_id}.{slot}: invalid named port binding')
                    continue
                address = (endpoint.get('instance_id'), endpoint.get('port_id'))
                if (address not in public_ports or public_ports[address] != identifiers[index]
                        or endpoint.get('object_id') != identifiers[index]):
                    problems.append(f'{instance_id}.{slot}: output port does not match connected object')
                else:
                    dependencies.add(address[0])
    import re
    from mt_port_types import compatible
    for instance in methods:
        instance_id = instance.get('id')
        signature = catalog_methods.get(instance.get('method_id'), {}).get('method_signature') or {}
        slots = {row['name']: row for row in signature.get('value_inputs', [])}
        values = instance.get('values', {})
        if not isinstance(values, dict):
            problems.append(f'{instance_id}: values must be an object')
            continue
        endpoints = instance.get('value_port_bindings', {})
        if not isinstance(endpoints, dict):
            problems.append(f'{instance_id}: value port bindings must be an object')
            continue
        for port, endpoint in endpoints.items():
            if port not in slots or not isinstance(endpoint, dict):
                problems.append(f'{instance_id}.{port}: invalid value port binding')
                continue
            address = (endpoint.get('instance_id'), endpoint.get('port_id'))
            if not all(isinstance(item, str) and item for item in address):
                problems.append(f'{instance_id}.{port}: invalid typed output address')
                continue
            source_type = public_types.get(address)
            if not source_type or not compatible(source_type, slots[port]['type']):
                problems.append(f'{instance_id}.{port}: incompatible or unknown typed output (strict matching)')
            expected = f"result({address[0]}.{address[1]})"
            if instance.get('values', {}).get(port) != expected:
                problems.append(f'{instance_id}.{port}: value expression does not match output port binding')
            dependency_graph.setdefault(instance_id, set()).add(address[0])
        for port, expression in values.items():
            if port not in slots:
                problems.append(f'{instance_id}: unknown value port {port}')
            if isinstance(expression, str):
                for producer, source_port in re.findall(r'result\((\w+)\.(\w+)\)', expression):
                    source_type = public_types.get((producer, source_port))
                    if not source_type:
                        problems.append(f'{instance_id}.{port}: expression references an unknown output port')
                    dependency_graph.setdefault(instance_id, set()).add(producer)
            if isinstance(expression, str) and expression.startswith('result(') and port not in endpoints:
                problems.append(f'{instance_id}.{port}: result reference requires an explicit value port binding')
    for group in recipe.get('composites', []):
        for expression in group.get('output_values', {}).values():
            if isinstance(expression, str):
                for dependency in re.findall(r'result\((\w+)\.\w+\)', expression):
                    dependency_graph.setdefault(group['method_instance_id'], set()).add(dependency)
    for role in semantic_roles:
        if not isinstance(role, dict):
            problems.append('semantic role entries must be objects')
            continue
        if role.get('object_id') not in object_by_id:
            problems.append(f"semantic role references unknown object {role.get('object_id')}")
        if not isinstance(role.get('role'), str) or not role['role'].strip():
            problems.append('semantic role needs a non-empty role')
    binding_ids: set[str] = set()
    bound_parameters: set[str] = set()
    bound_ports: set[tuple[str, str]] = set()
    for binding in value_bindings:
        if not isinstance(binding, dict):
            problems.append('value binding entries must be objects')
            continue
        identifier = binding.get('id')
        if not isinstance(identifier, str) or not identifier:
            problems.append('every value binding needs an id')
        elif identifier in binding_ids:
            problems.append(f'duplicate value binding id: {identifier}')
        else:
            binding_ids.add(identifier)
        parameter_id = binding.get('parameter_id')
        parameter_ids = binding.get('parameter_ids', [parameter_id])
        if not isinstance(parameter_ids, list) or not parameter_ids or any((not isinstance(item, str) for item in parameter_ids)):
            problems.append(f'value binding {identifier} parameter_ids must be a non-empty list')
            parameter_ids = [parameter_id]
        elif len(parameter_ids) != len(set(parameter_ids)) or parameter_id not in parameter_ids:
            problems.append(f'value binding {identifier} has invalid parameter dependencies')
        for dependency in parameter_ids:
            if dependency not in parameter_by_id:
                problems.append(f'value binding {identifier} references unknown parameter {dependency}')
        method_id = binding.get('method_instance_id')
        value_port = binding.get('value_port')
        if parameter_id not in parameter_by_id:
            problems.append(f'value binding {identifier} references unknown parameter {parameter_id}')
        if method_id not in method_by_id:
            problems.append(f'value binding {identifier} references unknown method {method_id}')
            continue
        catalog_method = catalog_methods.get(method_by_id[method_id].get('method_id'), {})
        value_inputs = {item.get('name'): item for item in (catalog_method.get('method_signature') or {}).get('value_inputs', [])}
        if value_port not in value_inputs:
            problems.append(f'value binding {identifier} references unknown value port {method_id}.{value_port}')
        port_key = (method_id, value_port)
        if port_key in bound_ports:
            problems.append(f'method value port {method_id}.{value_port} has more than one binding')
        else:
            bound_ports.add(port_key)
        if not isinstance(binding.get('expression'), str) or not binding['expression'].strip():
            problems.append(f'value binding {identifier} needs an expression')
        if binding.get('status') != 'Bound':
            problems.append(f'value binding {identifier} must have status Bound')
        bound_parameters.update((item for item in parameter_ids if item in parameter_by_id))
    for identifier, parameter in parameter_by_id.items():
        expected_status = 'Bound' if identifier in bound_parameters else 'Unbound'
        if parameter.get('status') != expected_status:
            problems.append(f'parameter {identifier} status must be {expected_status}')
    for item in objects:
        producer = item.get('producer_method_instance_id')
        if producer and producer not in method_by_id:
            problems.append(f"{item['id']}: producer method {producer} does not exist")
        if complete and item.get('required') and (not producer):
            problems.append(f"{item['id']}: required goal has no selected method")
        if complete and item.get('origin') == 'Generated' and (not producer):
            problems.append(f"{item['id']}: generated input has no selected method")
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(identifier: str) -> bool:
        if identifier in visiting:
            return True
        if identifier in visited:
            return False
        visiting.add(identifier)
        if any((visit(dependency) for dependency in dependency_graph.get(identifier, set()))):
            return True
        visiting.remove(identifier)
        visited.add(identifier)
        return False
    if any((visit(identifier) for identifier in dependency_graph)):
        problems.append('recipe contains a cyclic method dependency')
    return problems
