"""Close generic collection-library contracts at each ordinary MT module call.

Specializations are compiler products, never saved MT classes or canvas state.
Count is the one generic left (LegacyMap was retired 2026-12-21; a map is the typed Collections.Maps.Map<T, R>).
"""
import copy
import hashlib
import json

from mtstudio.language.mt_descriptor import DescriptorError, reference
from mtstudio.language.mt_port_types import port_type

GENERIC_OPERATIONS = {'collectionCount'}      # Map is the typed Collections.Maps.Map<T, R> (LegacyMap retired 2026-12-21)

def body_statements(rows):
    for row in rows:
        yield row
        if row['kind']=='forEach':yield from body_statements(row['body'])
        if row['kind']=='if':
            yield from body_statements(row['then'])
            yield from body_statements(row['else'])


def expression_source(node):
    kind = node['kind']
    if kind == 'ref': return '.'.join('geometry' if p == 'geometryObjects' else p for p in node['path'])
    if kind == 'number':
        value = node['value']
        return str(int(value) if int(value) == value else value) + (' ' + node['unit'] if node.get('unit') else '')
    if kind == 'string': return json.dumps(node['value'])
    if kind == 'boolean':return 'true' if node['value'] else 'false'
    if kind == 'conditional':return '(if '+expression_source(node['condition'])+' then '+expression_source(node['then'])+' else '+expression_source(node['else'])+')'
    if kind == 'list': return '[' + ', '.join(expression_source(v) for v in node['items']) + ']'
    if kind == 'record': return '{' + ', '.join(k + ': ' + expression_source(v) for k, v in node['fields'].items()) + '}'
    if kind == 'index': return expression_source(node['object']) + '[' + expression_source(node['index']) + ']'
    if kind == 'field': return expression_source(node['object']) + '.' + node['field']
    if kind == 'binary': return '(' + expression_source(node['left']) + ' ' + node['operator'] + ' ' + expression_source(node['right']) + ')'
    if kind == 'unary': return node['operator'] + '(' + expression_source(node['operand']) + ')'
    if kind == 'call' and node['name'] == 'fromSketch':
        from mtstudio.language.mt_sketch_names import source_of as from_sketch
        return from_sketch(node)
    if kind == 'call' and node['name'] == 'namedSize':
        from mtstudio.language.mt_named_sizes import source_of
        return source_of(node, expression_source)
    if kind == 'call': return node['name'] + '(' + ', '.join(expression_source(v) for v in node['arguments']) + ')'
    if kind == 'comprehension': return '[' + expression_source(node['body']) + ' for ' + node['variable'] + ' in ' + expression_source(node['sequence']) + ']'
    raise DescriptorError('Unsupported collection binding expression ' + kind)


def specialize(base, bindings, catalog):
    from mtstudio.language.mt_composites import method_class
    operation = base['operation']
    metadata = {'itemType'}      # Count; a Map is the typed Collections.Maps.Map<T, R> (LegacyMap retired 2026-12-21)
    if set(bindings) != metadata | {'items'}:
        raise DescriptorError(base['mt_name'] + ': expected ' + ', '.join(sorted(metadata | {'items'})))
    item_type = reference(bindings['itemType'])
    from mtstudio.language.mt_port_types import ELEMENTS
    if item_type not in ELEMENTS - {'Item', 'Result'}: raise DescriptorError('Unsupported collection item type ' + item_type)
    outputs = [{'name': 'count', 'type': 'Integer', **port_type('Integer')}]
    digest = hashlib.sha256(json.dumps([base['id'], item_type]).encode()).hexdigest()[:20]
    result = copy.deepcopy(base)
    result.update(id=base['id'] + '_' + digest, generic=False, compiler_generated=True,
                  specialized_class='__collections.C' + digest,
                  authoring_class=base.get('qualified_class', 'Collections.' + base['mt_name']),
                  collection={'item_type': item_type})
    values = [{'name': 'items', 'type': 'List<' + item_type + '>', **port_type('List<' + item_type + '>')}]
    carrier = {'type': 'GeometryCollection', 'name': 'mtOutputs', 'internal': True}
    result['method_signature'] = {'geometry_inputs': [], 'value_inputs': values, 'outputs': outputs, 'output': carrier}
    result['outputs'] = outputs
    result['runtime_output'] = {**carrier, 'kg1_types': ['GeometricAssembly']}
    result['kg1_types'] = ['GeometricAssembly']
    result.pop('arguments', None)
    existing = next((m for m in catalog['methods'] if m['id'] == result['id']), None)
    if existing is None: catalog['methods'].append(result)
    return existing or result, {'items': bindings['items']}


def specialize_calls(descriptor, catalog):
    from mtstudio.language.mt_composites import method_class
    for module in descriptor['methods']:
        base = method_class(catalog, module['class'])
        if not base.get('generic'): continue
        prefix = module['id'] + '.'
        bindings = {b['target'][len(prefix):]: b['expression'] for b in descriptor['method_bindings'] if b['target'].startswith(prefix)}
        closed, actual = specialize(base, bindings, catalog)
        module['class'] = closed['specialized_class']
        descriptor['method_bindings'] = [b for b in descriptor['method_bindings'] if not b['target'].startswith(prefix)]
        descriptor['method_bindings'] += [{'target': prefix + k, 'expression': v} for k, v in actual.items()]
    return descriptor


SCALAR_OPERATIONS = {'addReal', 'multiplyReal', 'subtractInteger', 'divideInteger', 'scaleAngle', 'sine', 'scaleLength'}


def collection_callable(definition, catalog, stack=(), memo=None, index=None):
    """A library name or legacy composite declaration is not execution support.
    `memo` (method id -> answer) and `index` (see `class_index`) let a pass over the whole catalog share work."""
    return _callable(definition, catalog, stack, memo, index)[0]


_EXECUTABLE = []


def _executable_operations():
    if not _EXECUTABLE:
        _EXECUTABLE.append(frozenset({'pointXYZ', 'pointOffset', 'planeThroughPointNormal', 'circleProfile','lineBetweenPoints',
                                      'closedPolygonProfile','extrudeClosedProfile','polyline','sphere','cylinder',
                                      'collectionCount', 'loftSurface', 'planarSurface','bilinearSurface',
                                      'surfacePointNormal','interpolatedCurve', *SCALAR_OPERATIONS, *__import__('mtstudio.kernel.geometry_kernel', fromlist=['_']).OPERATION_NAMES}))
    return _EXECUTABLE[0]


def _callable(definition, catalog, stack, memo, index):
    """(answer, depends on the call stack). An answer that stopped at a cycle or at the depth limit is not the method's own: never remembered."""
    if definition['id'] in stack or len(stack) >= 12: return False, True
    if definition.get('generic'): return True, False
    if memo is not None and definition['id'] in memo: return memo[definition['id']], False
    if definition.get('mt_body') is not None:
        from mtstudio.language.mt_composites import method_class
        try:
            answer, tainted = True, False
            for row in body_statements(definition['mt_body']):
                if row['kind'] not in {'module', 'map'}: continue
                called, stacked = _callable(method_class(catalog, row['class'], definition.get('type_parameters',[]), index=index), catalog, (*stack, definition['id']), memo, index)
                tainted = tainted or stacked
                if not called:
                    answer = False
                    break
        except ValueError: return False, False
    else:
        answer, tainted = definition['operation'] in _executable_operations(), False
    if memo is not None and not tainted: memo[definition['id']] = answer
    return answer, tainted


def unavailable_because(definition, catalog, depth=0) -> str:
    """What is wrong inside a class that cannot be used, as ' (it does not build itself: ...)'; '' when nothing is found. An assembly that used a
    part with one mistake in it only said that the part was unavailable (2026-12-13)."""
    from mtstudio.language.mt_composites import check_binding_ports, method_class
    for row in body_statements(definition.get('mt_body') or []):
        if row.get('kind') not in {'module', 'map'}:
            continue
        try:
            called = method_class(catalog, row['class'], definition.get('type_parameters', []))
            contract = called['method_signature']
            check_binding_ports(row, row['class'], {port['name'] for port in [*contract['geometry_inputs'], *contract['value_inputs']]}, contract)
        except (ValueError, KeyError, TypeError) as wrong:
            return f" ({definition.get('source_path')} does not build itself: {wrong})"
        inner = unavailable_because(called, catalog, depth + 1) if depth < 12 else ''
        if inner:
            return inner
    return ''


def declare_formal_inputs(descriptor, catalog):
    """Represent unbound template inputs in the editable recipe; never persist these nodes."""
    result = {}
    for port in descriptor.get('method_signature', {}).get('value_inputs', []):
        if port.get('source'): continue
        name = port['name']
        target = '__input_' + name
        key = hashlib.sha256(port['type'].encode()).hexdigest()[:16]
        method_id = 'method_formal_' + key
        class_name = '__formals.F' + key
        if not any(m['id'] == method_id for m in catalog['methods']):
            output = {'name': 'value', 'type': port['type'], **port_type(port['type'])}
            catalog['methods'].append({'id': method_id, 'mt_name': 'Class input', 'operation': 'formalInput',
                'formal_input': True, 'compiler_generated': True, 'specialized_class': class_name,
                'source_path': descriptor.get('source_path', descriptor['name'] + '.mt'), 'selectable': True,
                'kg1_types': ['GeometricAssembly'],
                'method_signature': {'geometry_inputs': [], 'value_inputs': [], 'outputs': [output],
                    'output': {'type': 'GeometryCollection', 'name': 'mtOutputs', 'internal': True}}})
        descriptor['objects'].append({'id': target, 'type': 'MethodOutput', 'source_kind': 'method_output', 'properties': {}})
        descriptor['methods'].append({'id': 'realize_' + target, 'class': class_name, 'target': target,
                                      'label': {'kind': 'string', 'value': 'Input · ' + name}})
        descriptor['realizations'].append({'target': 'geometryObjects.' + target, 'method': 'realize_' + target})
        result[name] = 'geometryObjects.' + target + '.value'
    return result
