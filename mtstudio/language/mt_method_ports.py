"""Explicit public geometry/value ports; legacy assembly IDs are private adapters.

The port graph is derived from a compiled recipe, never independently saved.
"""
from __future__ import annotations

import copy


def public_outputs(signature):
    outputs = signature.get('outputs') if 'outputs' in signature else [signature['output']]
    return [*outputs, *signature.get('output_ports', [])]


def adapt_composite_outputs(descriptor, signature):
    """Validate public mappings and add a private carrier for old consumers."""
    from mtstudio.language.kg2_methods import MTParseError, OUTPUT_TYPE_COMPATIBILITY
    objects = {row['id']: row for row in descriptor['objects']}
    outputs = signature.get('outputs', [signature['output']])
    def source_object(port):
        source = port.get('source', port['name'])
        if source in objects: return source
        alias, _, name = source.rpartition('.')
        if objects.get(alias, {}).get('source_kind') == 'method_output':
            return alias
        return source
    from mtstudio.language.mt_port_types import is_value_type
    for port in outputs:
        if is_value_type(port['type']):
            if not port.get('source'):
                raise MTParseError(f"Typed composite output {port['name']} needs an explicit source")
            if port.get('source_namespace') == 'configuration':
                parameter = next((row for row in descriptor['parameters'] if row['id'] == port['source']), None)
                from mtstudio.language.mt_port_types import compatible
                if not parameter or not compatible(parameter['type'], port['type']):
                    raise MTParseError(f"Output {port['name']} has an incompatible configuration source")
            elif not any(port['source'].startswith(row['id'] + '.') for row in descriptor['objects']):
                raise MTParseError(f"Output {port['name']} must name a declared component result")
            continue
        source = source_object(port)
        obj = objects.get(source)
        accepted = OUTPUT_TYPE_COMPATIBILITY.get(port['type'], [port['type']])
        if obj is None or obj['type'] not in [*accepted, 'MethodOutput']:
            raise MTParseError(f"Output {port['name']} must name a compatible declared geometry object ({source})")
    if not signature['output'].get('internal'):
        # Existing composites continue to use their original root identity.
        if outputs[0].get('source', outputs[0]['name']) != outputs[0]['name']:
            raise MTParseError('A single primary output must retain its object name; use expose for an alias')
        return
    root = signature['output']['name']
    if root in objects:
        raise MTParseError('mtOutputs is reserved for the multi-output compatibility carrier')
    properties = {'origin': {'kind': 'ref', 'path': ['Derived']},
                  'state': {'kind': 'ref', 'path': ['Resolved']},
                  'members': {'kind': 'list', 'items': [
                      {'kind': 'ref', 'path': [source_object(row)]} for row in outputs if not is_value_type(row['type'])]}}
    for port in outputs:
        if is_value_type(port['type']):
            continue
        source = source_object(port)
        # Alias properties allow geometry.instance.publicName references.
        if source != port['name']:
            properties[port['name']] = {'kind': 'ref', 'path': [source]}
    descriptor['objects'].append({'type': 'GeometricAssembly', 'id': root, 'properties': properties})


def recipe_port_graph(recipe, catalog):
    """Resolve each public output and connection without mutating the recipe."""
    definitions = {row['id']: row for row in catalog.get('methods', [])}
    groups = {row['method_instance_id']: row for row in recipe.get('composites', [])}
    objects = {row['id']: row for row in recipe.get('objects', [])}
    methods = {row['id']: row for row in recipe.get('methods', [])}
    instances = []
    by_object = {}
    for method in methods.values():
        signature = definitions.get(method['method_id'], {}).get('method_signature')
        if not signature:
            continue
        group = groups.get(method['id'], {})
        outputs = []
        from mtstudio.language.mt_port_types import is_value_type, port_type
        for port in public_outputs(signature):
            typed = is_value_type(port['type'])
            object_id = group.get('exposed_ports', {}).get(port['name'])
            if object_id is None and not typed and not signature['output'].get('internal') and port['name'] == signature['output']['name']:
                object_id = method['output_object_id']
            row = {**copy.deepcopy(port), 'id': port['name'], 'object_id': object_id,
                   **port_type(port['type']), 'status': 'bound' if typed or object_id in objects else 'unresolved'}
            outputs.append(row)
            if object_id:
                by_object.setdefault(object_id, []).append((method['id'], port['name']))
        instances.append({'id': method['id'], 'object_id': method['output_object_id'],
                          'outputs': outputs, 'inputs': copy.deepcopy([*signature.get('geometry_inputs', []), *signature.get('value_inputs', [])]),
                          'composite_parent': method.get('composite_parent')})
    connections = []
    for target in methods.values():
        ancestors = set()
        parent = target.get('composite_parent')
        while parent and parent not in ancestors:
            ancestors.add(parent)
            parent = methods.get(parent, {}).get('composite_parent')
        for port, identifiers in target.get('inputs', {}).items():
            for index, object_id in enumerate(identifiers):
                choices = [row for row in by_object.get(object_id, []) if row[0] not in ancestors and row[0] != target['id']]
                # Prefer public component output over its internal implementation.
                choices.sort(key=lambda row: (bool(methods[row[0]].get('composite_parent')), row[0], row[1]))
                bindings = target.get('input_port_bindings', {})
                explicit = bindings.get(port, []) if isinstance(bindings, dict) else []
                explicit = explicit if isinstance(explicit, list) else []
                endpoint = explicit[index] if index < len(explicit) else None
                source = ((endpoint['instance_id'], endpoint['port_id']) if isinstance(endpoint, dict) and endpoint.get('instance_id') and endpoint.get('port_id') else
                          choices[0] if choices else None)
                connections.append({'source': {'instance_id': source[0], 'port_id': source[1]} if source else None,
                    'object_id': object_id, 'target': {'instance_id': target['id'], 'port_id': port},
                    'index': index, 'matching': 'explicit'})
    for target in methods.values():
        bindings = target.get('value_port_bindings', {})
        if not isinstance(bindings, dict):
            continue
        for port, endpoint in bindings.items():
            connections.append({'source': copy.deepcopy(endpoint), 'target': {'instance_id': target['id'], 'port_id': port},
                                'kind': 'value', 'matching': 'strict'})
    return {'version': 2, 'instances': instances, 'connections': connections}
