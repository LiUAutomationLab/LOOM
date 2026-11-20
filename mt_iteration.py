"""Static contracts for MT-authored ordered method instantiation.

Only language typing lives here: no station generation, method selection or
output-port synthesis. Repeated methods retain their actual MT signatures.
"""
from mt_descriptor import DescriptorError
from mt_port_types import compatible, dimension


def list_of(element):
    return 'List<' + element + '>' if isinstance(element, str) else ('List', element)


def element_of(kind):
    if isinstance(kind, str) and kind.startswith('List<'): return kind[5:-1]
    if isinstance(kind, tuple) and kind[0] == 'List': return kind[1]
    raise DescriptorError('Ordered MT map requires a typed ordered list')


def field_of(kind, name):
    from mt_compute import SCHEMAS
    fields = kind if isinstance(kind, dict) else SCHEMAS.get(kind, {}) if isinstance(kind, str) else {}
    if name not in fields: raise DescriptorError(f'{kind} has no declared field/output {name}')
    return fields[name]


def accepts(actual, expected):
    from mt_compute import SCHEMAS, OPTIONAL_FIELDS
    if isinstance(expected, str) and expected.startswith('List<'):
        try: element = element_of(actual)
        except DescriptorError: return False
        return element == 'Unknown' or accepts(element, expected[5:-1])
    if isinstance(actual, dict):
        schema = SCHEMAS.get(expected, {})
        optional = OPTIONAL_FIELDS.get(expected, set())
        return bool(schema) and all((key in optional and key not in actual) or
                                    key in actual and accepts(actual[key], kind) for key, kind in schema.items())
    return isinstance(actual, str) and (compatible(actual, expected) or
        expected != 'Integer' and dimension(actual) is not None and dimension(actual) == dimension(expected))


def infer(node, env):
    from mt_component_sections import BODY_SCOPES
    kind = node['kind']
    if kind == 'ref':
        path = node['path']
        if path[0] not in env:
            if len(path)>1 and '@catalog' in env:
                from mt_composites import method_class
                from mt_types import callable_type
                try: return callable_type(method_class(env['@catalog'],'.'.join(path)))
                except ValueError as exc:
                    # A dotted value can refer to a module that has just been
                    # deleted from an editable draft, rather than a class name.
                    raise DescriptorError('Unknown MT symbol ' + '.'.join(path)) from exc
            raise DescriptorError('Unknown MT symbol ' + '.'.join(path))
        result = env[path[0]]
        for index, field in enumerate(path[1:]):
            if index == 0 and path[0] in {*BODY_SCOPES, 'geometryObjects'} and isinstance(result, dict) and field not in result:
                raise DescriptorError('Unknown MT symbol ' + '.'.join(path))
            result = field_of(result, field)
        return result
    if kind == 'number':
        from mt_descriptor import UNITS
        unit = node.get('unit')
        return ('Angle' if unit in {'deg', 'rad'} else 'Length') if unit in UNITS else 'Integer' if int(node['value']) == node['value'] else 'Real'
    if kind == 'string': return 'String'
    if kind == 'boolean':return 'Boolean'
    if kind == 'conditional':
        if infer(node['condition'],env)!='Boolean':raise DescriptorError('Conditional requires Boolean')
        left,right=infer(node['then'],env),infer(node['else'],env)
        if left==right:return left
        if isinstance(left, dict) and isinstance(right, str) and accepts(left, right): return right
        if isinstance(right, dict) and isinstance(left, str) and accepts(right, left): return left
        if isinstance(left, str) and isinstance(right, str) and {left,right}<={'Integer','Real','Ratio'}:return 'Real'
        raise DescriptorError('Conditional branches require the same type and units')
    if kind == 'record': return {key: infer(value, env) for key, value in node['fields'].items()}
    if kind == 'field': return field_of(infer(node['object'], env), node['field'])
    if kind == 'index':
        if infer(node['index'], env) != 'Integer': raise DescriptorError('List index requires Integer')
        source=infer(node['object'],env)
        if isinstance(source,tuple) and source[0]=='Tuple':
            index=node['index']
            if index['kind']!='number' or not 0<=index['value']<len(source[1]):
                raise DescriptorError('Tuple indexing requires a bounded literal Integer')
            return source[1][int(index['value'])]
        return element_of(source)
    if kind == 'list':
        types = [infer(item, env) for item in node['items']]
        if types and any(item != types[0] for item in types): raise DescriptorError('List elements require the same declared type')
        return list_of(types[0] if types else 'Unknown')
    if kind == 'comprehension':
        item = element_of(infer(node['sequence'], env))
        return list_of(infer(node['body'], {**env, node['variable']: item}))
    if kind == 'unary':
        value = infer(node['operand'], env)
        if node['operator']=='not':
            if value!='Boolean':raise DescriptorError('not requires Boolean')
            return 'Boolean'
        if not isinstance(value, str) or not dimension(value): raise DescriptorError('Numeric operand required')
        return value
    if kind == 'binary':
        left, right = infer(node['left'], env), infer(node['right'], env)
        op=node['operator']
        if op == '+' and left == right == 'String': return 'String'
        if op in {'and','or'}:
            if left!= 'Boolean' or right!='Boolean':raise DescriptorError('Boolean operators require Boolean operands')
            return 'Boolean'
        dl = dimension(left) if isinstance(left, str) else None
        dr = dimension(right) if isinstance(right, str) else None
        if op in {'==','!=','<','<=','>','>='}:
            if not (dl and dl==dr) and not (left==right and left in {'Boolean','String'} and op in {'==','!='}):
                raise DescriptorError('Comparison requires compatible units or matching Boolean/String types')
            return 'Boolean'
        if op=='%':
            if left!='Integer' or right!='Integer':raise DescriptorError('Remainder requires Integer operands')
            return 'Integer'
        if not dl or not dr: raise DescriptorError('Arithmetic requires scalar numeric operands')
        op = node['operator']
        if op in {'+', '-'} and dl == dr: return left if dl != 'scalar' or left == right == 'Integer' else 'Real'
        if op == '*' and 'scalar' in {dl, dr}: return right if dl == 'scalar' else left
        if op == '/' and dr == 'scalar': return left if dl != 'scalar' else 'Real'
        if op == '/' and dl == dr: return 'Real'
        raise DescriptorError('Incompatible units in MT arithmetic')
    if kind == 'call':
        args = [infer(arg, env) for arg in node['arguments']]
        if node['name'] == 'indexedName' and args == ['String', 'Integer']: return 'String'
        if node['name'] == 'indexOf' and len(args) == 2 and accepts(args[0], 'List<String>') and args[1] == 'String':
            return 'Integer'
        if node['name'] == 'labelGeometry' and len(args) == 2 and isinstance(args[0], str) and args[1] == 'String':
            from mt_visibility import GEOMETRY_TYPES
            if args[0] in GEOMETRY_TYPES: return args[0]
        if node['name']=='bind' and len(args)==2 and isinstance(args[0],str) and args[0].startswith('Method<'):
            from mt_types import split_type
            _,contract=split_type(args[0])
            if len(contract)!=3:raise DescriptorError('bind requires a method with item and context inputs')
            if not accepts(args[1],contract[1]):raise DescriptorError(f'{args[1]} cannot bind to {contract[1]} method context')
            return 'Method<'+contract[0]+','+contract[2]+'>'
        if node['name']=='invoke' and len(args)==2 and isinstance(args[0],str) and args[0].startswith('Method<'):
            from mt_types import split_type
            _, contract = split_type(args[0])
            if len(contract)!=2:raise DescriptorError('Bind method context before invocation')
            if not accepts(args[1],contract[0]): raise DescriptorError(f'{args[1]} cannot bind to {contract[0]} method item')
            return contract[1]
        if node['name'] == 'range' and 1 <= len(args) <= 3 and all(arg == 'Integer' for arg in args): return 'List<Integer>'
        if node['name'] == 'count' and len(args) == 1:
            element_of(args[0]); return 'Integer'
        if node['name']=='distinct' and len(args)==1:
            element_of(args[0]);return 'Boolean'
        if node['name']=='zipStrict' and len(args)>=2:
            return list_of(('Tuple',tuple(element_of(arg) for arg in args)))
        if node['name']=='enumerate' and len(args)==1:
            return list_of(('Tuple',('Integer',element_of(args[0]))))
        if node['name']=='sortBy' and len(args)==2 and args[1]=='String':
            key=node['arguments'][1]
            if key['kind']!='string':raise DescriptorError('sortBy requires a literal declared field name')
            field=field_of(element_of(args[0]),key['value'])
            if not isinstance(field,str) or not dimension(field):raise DescriptorError('sortBy requires a numeric field')
            return args[0]
        if node['name'] == 'greaterOrEqual' and len(args) == 2 and accepts(args[0], args[1]): return 'Boolean'
        if node['name'] in {'sin', 'cos'} and args == ['Angle']: return 'Real'
    raise DescriptorError('Unsupported expression in typed ordered-map contract: ' + kind)


def validate_iterations(definition, catalog, *, allow_incomplete=False, diagnostics=None, require_bound_outputs=False):
    """Validate the body containing a repetition, even when its input is empty/unbound."""
    from mt_composites import method_class
    from mt_collection_components import collection_callable
    signature = definition['method_signature']
    from mt_component_sections import BODY_SCOPES, RESERVED
    scopes = {name:{} for name in BODY_SCOPES}
    base = {'inputs': {p['name']: p['type'] for p in [*signature['value_inputs'], *signature['geometry_inputs']]},
            '@catalog':catalog,
            'configuration': {**{p['id']:p['type'] for p in definition.get('configuration',[])},
                              **{p['source'].split('.', 1)[1]: p['type'] for p in signature['value_inputs']
                              if (p.get('source') or '').startswith('configuration.')}},
            **scopes, 'geometryObjects': scopes['geometry']}
    iterations = {}
    def walk(statements,local=None,current_scope=None,owned=None):
        owned=set() if owned is None else owned
        for statement in statements:
            scope = statement.get('scope', current_scope or 'geometry')
            bindings=scopes[scope] if local is None else local
            env = {**base, **scopes[scope], **bindings}
            try:
                if statement['kind'] == 'let':
                    if statement['id'] in RESERVED:raise DescriptorError('Reserved MT namespace')
                    actual = infer(statement['expression'], env)
                    if not accepts(actual, statement['type']): raise DescriptorError(f"{actual} cannot produce {statement['type']}")
                    bindings[statement['id']] = statement['type']
                    if statement['type'].startswith('List<'):owned.add(statement['id'])
                elif statement['kind']=='append':
                    target=statement['target']['path']
                    if len(target)!=1 or target[0] not in owned:raise DescriptorError('Append requires a locally declared list; inputs and configuration are read-only')
                    expected=element_of(infer(statement['target'],env))
                    actual=infer(statement['expression'],env)
                    if not accepts(actual,expected):raise DescriptorError(f'{actual} cannot append to List<{expected}>')
                elif statement['kind']=='forEach':
                    if statement['variable'] in RESERVED:raise DescriptorError('Reserved MT loop variable')
                    sequence_type=infer(statement['sequence'],env);item_type=element_of(sequence_type)
                    iterations[scope,statement['id']]={'sequence_type':sequence_type,'item_type':item_type}
                    walk(statement['body'],{**bindings,statement['variable']:item_type},scope,set(owned))
                elif statement['kind']=='if':
                    if infer(statement['condition'],env)!='Boolean':raise DescriptorError('if requires Boolean')
                    walk(statement['then'],dict(bindings),scope,set(owned))
                    walk(statement['else'],dict(bindings),scope,set(owned))
                elif statement['kind'] == 'check':
                    if infer(statement['expression'], env) != 'Boolean': raise DescriptorError('Check requires Boolean')
                else:
                    if statement['id'] in RESERVED:raise DescriptorError('Reserved MT namespace')
                    called = method_class(catalog, statement['class'],definition.get('type_parameters',[]), allow_unbound=allow_incomplete)
                    if allow_incomplete and called.get('type_parameters') and '<' not in statement['class']:
                        if diagnostics is not None: diagnostics.append(statement['id'] + ': choose explicit type arguments')
                        bindings[statement['id']]={p['name']:p['type'] for p in called['method_signature']['outputs']}
                        continue
                    if called.get('generic') or not collection_callable(called, catalog):
                        raise DescriptorError('Unavailable typed MT callable: ' + statement['class'])
                    contract = called['method_signature']
                    geometric = {'Point','Plane','Profile','ClosedProfile','Surface','Line','Curve','Solid','Geometry','GeometricAssembly'}
                    if scope=='collections' and called.get('definition_domain') in {'geometry','primitive'} and any(p['type'].removeprefix('List<').removesuffix('>') in geometric for p in contract['outputs']):
                        raise DescriptorError('Geometric module instances belong in geometry; invoke a typed geometry adapter from the collection algorithm')
                    specs = {p['name']: p['type'] for p in [*contract['value_inputs'], *contract['geometry_inputs']]}
                    configured = {p['source'].split('.',1)[1] for p in contract['value_inputs'] if (p.get('source') or '').startswith('configuration.')
                                  and any(c['id']==p['source'].split('.',1)[1] and not c.get('required') for c in called.get('configuration',[]))}
                    required = {p['name'] for p in [*contract['value_inputs'],*contract['geometry_inputs']]
                                if not p.get('optional') and p.get('minimum') != 0
                                and (not (p.get('source') or '').startswith('configuration.') or p['source'].split('.',1)[1] not in configured)}
                    if set(statement['bindings'])-set(specs) or (required-set(statement['bindings']) and not allow_incomplete):
                        raise DescriptorError('Bindings must match every required method input')
                    if allow_incomplete and diagnostics is not None:
                        diagnostics.extend(statement['id'] + '.' + name + ': connect required input' for name in sorted(required-set(statement['bindings'])))
                    if statement['kind'] == 'map':
                        sequence_type = infer(statement['sequence'], env)
                        item_type = element_of(sequence_type)
                        env = {**env, statement['variable']: item_type}
                        iterations[scope, statement['id']] = {'sequence_type': sequence_type, 'item_type': item_type}
                    for port, expression in statement['bindings'].items():
                        actual = infer(expression, env)
                        if not accepts(actual, specs[port]): raise DescriptorError(f"{actual} cannot bind to {specs[port]} input {port}")
                    outputs = {p['name']: p['type'] for p in contract['outputs']}
                    bindings[statement['id']] = list_of(outputs) if statement['kind'] == 'map' else outputs
                if statement.get('visibility'):
                    from mt_visibility import validate_settings
                    validate_settings(bindings[statement['id']],statement['visibility'],env)
            except (ValueError, TypeError) as exc:
                if allow_incomplete and str(exc).startswith('Unknown MT symbol '):
                    if diagnostics is not None: diagnostics.append(str(exc))
                    if statement['kind']=='let':bindings[statement['id']]=statement['type']
                    elif statement['kind'] in {'module','map'}:
                        bindings[statement['id']]={p['name']:p['type'] for p in called['method_signature']['outputs']}
                    continue
                location = statement.get('authored_at') or {'source_path': definition['source_path'], 'line': statement['line']}
                raise DescriptorError(f"{location['source_path']}:{location['line']}: {exc}") from exc
    from mt_dataflow import ordered_body
    walk(ordered_body(definition))
    from mt_visibility import validate_settings
    output_types={p['name']:p['type'] for p in signature['outputs']}
    for row in definition.get('output_visibility',[]):
        if row['port'] not in output_types:raise DescriptorError('Unknown geometry output '+row['port'])
        validate_settings(output_types[row['port']],[row],base)
    for port in signature['outputs']:
        try:
            result = infer({'kind': 'ref', 'path': [port.get('source_namespace', 'geometry'), *port['source'].split('.')]}, base)
        except DescriptorError as exc:
            if require_bound_outputs or not allow_incomplete or not str(exc).startswith('Unknown MT symbol '):raise
            if diagnostics is not None:diagnostics.append(port['name'] + ': connect class output')
            continue
        if not accepts(result, port['type']): raise DescriptorError(f"{definition['source_path']}: output {port['name']} has incompatible type")
    return iterations
