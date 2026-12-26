"""Static contracts for MT-authored ordered method instantiation.

Only language typing lives here: no station generation, method selection or
output-port synthesis. Repeated methods retain their actual MT signatures.
"""
from mtstudio.language.mt_descriptor import DescriptorError
from mtstudio.language.mt_port_types import compatible, dimension
from mtstudio.language.mt_math import NAMES as MATH_NAMES, result_dimension, result_type as math_type, explain as explain_call


def list_of(element):
    return 'List<' + element + '>' if isinstance(element, str) else ('List', element)


def element_of(kind):
    if isinstance(kind, str) and kind.startswith('List<'): return kind[5:-1]
    if isinstance(kind, tuple) and kind[0] == 'List': return kind[1]
    raise DescriptorError('Ordered MT map requires a typed ordered list')


def field_of(kind, name):
    from mtstudio.language.mt_compute import SCHEMAS
    fields = kind if isinstance(kind, dict) else SCHEMAS.get(kind, {}) if isinstance(kind, str) else {}
    if name not in fields:
        import difflib
        near = difflib.get_close_matches(name, sorted(fields), 1)
        what = f"{kind} has no declared field or output '{name}'" if isinstance(kind, str) else f"There is no declared field or input named '{name}'"   # a record type is named; a plain dict is a set of inputs or a module's outputs
        if name == 'parts' and isinstance(kind, dict) and any(value in ('Solid', 'List<Solid>') for value in fields.values()):      # not an assembly: no parts list
            what += '. Only an assembly (role Assembly) gives a parts list; solidsOf(<module>) takes every solid this one gives, solidsOf(<module>, "", "Fastener") all but some'
            near = []
        raise DescriptorError(what + (f". Did you mean '{near[0]}'?" if near else '') + (f" It has: {', '.join(sorted(fields))}" if fields else ''))
    return fields[name]


def accepts(actual, expected):
    from mtstudio.language.mt_compute import SCHEMAS
    actual, expected = ('String' if value == 'Text' else value for value in (actual, expected))      # Text is another name for String
    if actual == 'String' and expected == 'PlaneSelection':      # "XY", "XZ" or "YZ"; the operation checks the name
        return True
    if actual == 'List<Length>' and expected == 'Point':          # [30, 1, 2] mm: three coordinates (counted when it runs)
        return True
    if isinstance(expected, str) and expected.startswith('List<'):
        try: element = element_of(actual)
        except DescriptorError: return False
        return element == 'Unknown' or accepts(element, expected[5:-1])
    if isinstance(actual, dict):
        schema = SCHEMAS.get(expected, {})
        return bool(schema) and all(key in actual and accepts(actual[key], kind) for key, kind in schema.items())
    return isinstance(actual, str) and (compatible(actual, expected) or
        expected != 'Integer' and dimension(actual) is not None and dimension(actual) == dimension(expected))


def _unit_hint(actual, expected):
    """A bare number where a length or an angle is wanted: say what to write."""
    if not isinstance(actual, str): return ''   # a whole module result (a dict) is not a bare number, and cannot be looked up in a set
    if actual in {'Integer', 'Real'} and expected == 'Length': return '; a length needs a unit, for example 0.1 m or 25 mm'
    if actual in {'Integer', 'Real'} and expected == 'Angle': return '; an angle needs a unit, for example 45 deg'
    return ''


def _list_hint(expression, actual, expected):
    """One value where a list is taken: how to write it (a model got this wrong five times running with the types alone, 2026-12-14)."""
    if not isinstance(actual, str) or expected != f'List<{actual}>': return ''
    path = expression.get('path') if isinstance(expression, dict) and expression.get('kind') == 'ref' else None
    written = '.'.join(path[1:] if path[0] == 'algorithm' else path) if path else '...'
    return f'; it takes a list, so write [{written}]'


def _whole_hint(actual, expected):
    return '; make a whole number of it with floor(...), ceil(...) or round(...)' if actual == 'Real' and expected == 'Integer' else ''


def _field_hint(expression, actual, expected):
    """A module's result is a record. When one of its fields fits, say which, instead of leaving the user to guess."""
    if not isinstance(actual, dict) or expression.get('kind') != 'ref':
        return ''
    fields = [key for key, kind in actual.items() if accepts(kind, expected)]
    path = expression['path'][1:] if expression['path'][0] == 'algorithm' else expression['path']   # the user never writes the section name
    name = '.'.join(path)
    return f"; {name} is a whole module result, use {' or '.join(f'{name}.{key}' for key in fields)}" if fields else ''


def said(kind):
    """A type in a message: a module's result or a record is a table of its fields, which no reader needs to see."""
    return 'A whole module result' if isinstance(kind, dict) else f'{kind[0]}<...>' if isinstance(kind, tuple) else kind


FUNCTIONS = {'range': 'whole numbers (Integer): for a number worked out from sizes write range(floor(a / b)), or ceil or round', 'count': 'one list', 'contains': 'a list and a value', 'distinct': 'one list', 'zipStrict': 'two or more lists',
             'enumerate': 'one list', 'concat': 'lists (or single values) of one type, to join in order', 'flatten': 'one list of lists', 'solidsOf': 'a module, then optionally the start of the output names to take and of those to leave out, in quotes', 'sortBy': 'a list and a field name in quotes', 'greaterOrEqual': 'two values with the same unit', 'bind': 'a method and its context, or a class and its inputs by name ({x: item, y: 0 m}) with the output to collect',
             'invoke': 'a method and its item', 'specNames': 'the name of a spec pack in quotes', 'Pick': 'three lengths, then optionally three direction numbers and the name of a face or edge in quotes',
             'Face': 'the name of a face of the part in quotes, then optionally three lengths: a point near it'}
OTHER_WORDS = {'len': 'count', 'length': 'count', 'size': 'count', 'int': 'trunc', 'ceiling': 'ceil', 'power': 'pow', 'sum': None}


def _module_name(item):
    path = [part for part in item.get('path') or [] if part not in ('algorithm', 'steps', 'geometry')]
    return '.'.join(path) or 'this module'


def list_kind(node, args):
    """concat(a, b, ...): lists, or single values, of one type joined in order; flatten(xs): a list of lists made one list;
    solidsOf(m[, "Prefix"[, "Not"]]): every Solid and List<Solid> output of the module m, in the order it declares them (only those whose name
    starts with Prefix, and not with Not). The runtime is mt_compute.list_function."""
    name = node['name']
    if name == 'concat':
        if not args:
            raise DescriptorError('concat takes one or more lists, such as concat(a.parts, [b.solid])')
        kinds = []
        for item, actual in zip(node['arguments'], args):
            if isinstance(actual, dict):
                raise DescriptorError(f"concat takes lists or single values; {_module_name(item)} is a whole module result. "
                                      'Name the output (m.parts), or take every solid with solidsOf(m)')
            try: kinds.append(element_of(actual))
            except DescriptorError: kinds.append(actual)
        known = [kind for kind in kinds if kind != 'Unknown']
        common = next((kind for kind in known if isinstance(kind, str) and all(isinstance(other, str) and compatible(other, kind) for other in known)), None)
        if known and common is None:
            raise DescriptorError('concat joins lists of one type; it was given ' + ', '.join(str(said(kind)) for kind in kinds))
        return list_of(common or 'Unknown')
    if name == 'flatten':
        if len(args) != 1:
            raise DescriptorError('flatten takes one list of lists, such as flatten([a.parts, b.parts])')
        return list_of(element_of(element_of(args[0])))
    if not args or not isinstance(args[0], dict) or len(args) > 3 or any(arg != 'String' for arg in args[1:]):
        raise DescriptorError('solidsOf takes a module (its name, such as wingbeam), then optionally the start of the output names to take '
                              'and the start of those to leave out: solidsOf(wingbeam), solidsOf(wingbeam, "Fastener"), solidsOf(wingbeam, "", "Fastener")')
    solid = sorted(key for key, kind in args[0].items() if kind in ('Solid', 'List<Solid>') and not (key == 'parts' and len(args) > 1))   # a name filter chooses among the outputs, not the assembly's whole list
    if not solid:
        raise DescriptorError('solidsOf found no Solid output on ' + _module_name(node['arguments'][0]))
    words = [item.get('value') if item.get('kind') == 'string' else None for item in node['arguments'][1:]]
    if words and all(word is not None for word in words):
        take, leave = (words + [''])[:2]
        if not any(key.startswith(take) and not (leave and key.startswith(leave)) for key in solid):
            raise DescriptorError(f'solidsOf takes no output with these names; its solid outputs are: {", ".join(solid[:40])}')
    return 'List<Solid>'


def _call_problem(name, args):
    if name in FUNCTIONS:
        return f"{name} takes {FUNCTIONS[name]}; it was given {', '.join(str(said(arg)) for arg in args) or 'nothing'}"
    import difflib
    known = sorted(set(FUNCTIONS) | set(MATH_NAMES))
    near = OTHER_WORDS.get(name) or next(iter(difflib.get_close_matches(name, known, 1, 0.75)), None)
    return f"There is no function called {name}." + (f" Did you mean {near}?" if near else f" The functions are {', '.join(known)}")


def _is_folder(name, catalog):
    """Whether a class name can begin with this word: a folder of the library, or of a file that could not be read."""
    return any((method.get('qualified_class') or '').startswith(name + '.') for method in catalog.get('methods', [])) or any(
        f'/{name}/' in str(problem).split(':')[0] for problem in catalog.get('problems') or [])


def _unknown_name(path, env):
    """`b.solid` where nothing is called b. It was read as a class name: "Unavailable or ambiguous method class b.solid" (MT review E2)."""
    import difflib
    names = {name for scope in ('algorithm', 'geometry') for name in env.get(scope) or {}} | {name for name in env if not name.startswith('@')} - {
        'algorithm', 'geometry', 'geometryObjects', 'collections', 'components', 'expressions', 'configuration'}
    near = difflib.get_close_matches(path[0], sorted(names), 1)
    if path[0] in (env.get('inputs') or {}): near = ['inputs.' + path[0]]
    return 'Unknown MT symbol ' + '.'.join(path) + (f': there is no module or value called {path[0]}' if len(path) > 1 else '') + (f". Did you mean {'.'.join([near[0], *path[1:]])}?" if near else '')


def is_named_bind(node):
    return node.get('kind') == 'call' and node.get('name') == 'bind' and len(node['arguments']) in (2, 3) and node['arguments'][1].get('kind') == 'record'


def named_bind_type(node, env, expected):
    """bind(Geometry.Points.PointXYZ, {x: item, y: 0 m}, point) given to a Method<T, R> input: each named input is checked with `item` a T,
    and the output collected must be an R. Returns `expected` when it fits (mt_compute.named_bind runs it)."""
    from mtstudio.language.mt_composites import method_class
    from mtstudio.language.mt_types import split_type
    _, wanted = split_type(expected) if expected.startswith('Method<') else (None, [])
    if len(wanted) != 2:
        raise DescriptorError(f'bind with named inputs gives a method of one item: it cannot bind to {expected}')
    head = node['arguments'][0]
    if head.get('kind') != 'ref' or head['path'][0] in env or '@catalog' not in env:
        raise DescriptorError('bind with named inputs takes a class name first, as bind(Geometry.Points.PointXYZ, {x: item})')
    name = '.'.join(head['path'])
    try:
        definition = method_class(env['@catalog'], name)
    except ValueError as exc:
        raise DescriptorError(f'bind: no class {name}') from exc
    signature = definition['method_signature']
    inputs = {p['name']: p['type'] for p in [*signature['value_inputs'], *signature['geometry_inputs']]}
    outputs = {p['name']: p['type'] for p in signature['outputs']}
    if len(node['arguments']) == 3:
        pick = node['arguments'][2]
        output = pick['value'] if pick.get('kind') == 'string' else '.'.join(pick['path']) if pick.get('kind') == 'ref' else None
    else:
        output = next(iter(outputs)) if len(outputs) == 1 else None
    if output not in outputs:
        raise DescriptorError(f"bind: name the output of {name} to collect, one of {', '.join(outputs)}" if len(node['arguments']) == 2
                              else f"bind: {name} has no output {output} (its outputs: {', '.join(outputs)})")
    scope = {**env, 'item': wanted[0]}
    for key, field in node['arguments'][1]['fields'].items():
        if key not in inputs:
            raise DescriptorError(f"bind: {name} has no input {key} (its inputs: {', '.join(inputs)})")
        actual = infer(field, scope)
        if not accepts(actual, inputs[key]):
            raise DescriptorError(f'bind: {said(actual)} cannot bind to {inputs[key]} input {key} of {name}')
    if not accepts(outputs[output], wanted[1]):
        raise DescriptorError(f'bind: the output {output} of {name} is {outputs[output]}, not the {wanted[1]} this method must give')
    return expected


def infer(node, env):
    kind = node['kind']
    if kind == 'ref':
        path = node['path']
        if path[0] not in env:
            if len(path)>1 and '@catalog' in env:
                from mtstudio.language.mt_composites import method_class
                from mtstudio.language.mt_types import callable_type
                if not _is_folder(path[0],env['@catalog']):raise DescriptorError(_unknown_name(path,env))
                try: return callable_type(method_class(env['@catalog'],'.'.join(path)))
                except ValueError as exc: raise DescriptorError(str(exc)) from exc
            from mtstudio.language.mt_math import CONSTANTS
            if len(path) == 1 and path[0] in CONSTANTS: return 'Real'   # pi, tau, e (mt_math): a name the model defines wins
            raise DescriptorError(_unknown_name(path, env))
        result = env[path[0]]
        for field in path[1:]: result = field_of(result, field)
        return result
    if kind == 'number':
        from mtstudio.language.mt_descriptor import UNITS
        unit = node.get('unit')
        return ('Angle' if unit in {'deg', 'rad'} else 'Length') if unit in UNITS else 'Integer' if int(node['value']) == node['value'] else 'Real'
    if kind == 'string': return 'String'
    if kind == 'boolean':return 'Boolean'
    if kind == 'conditional':
        if infer(node['condition'],env)!='Boolean':raise DescriptorError('Conditional requires Boolean')
        left,right=infer(node['then'],env),infer(node['else'],env)
        if left==right:return left
        if {left,right}<={'Integer','Real','Ratio'}:return 'Real'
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
        if len(types) > 1 and any(isinstance(item, dict) for item in types):      # [a.solid, b]: b is the module, not its solid
            for item, actual in zip(node['items'], types):
                simple = next((other for other in types if isinstance(other, str)), None)
                if isinstance(actual, dict) and simple and item.get('kind') == 'ref':
                    raise DescriptorError(f"List elements require the same declared type{_field_hint(item, actual, simple) or ': ' + '.'.join(item['path']) + ' is a whole module result'}")
        if types and any(item != types[0] for item in types):
            common = next((t for t in types if isinstance(t, str) and all(isinstance(item, str) and compatible(item, t) for item in types)), None)   # a Port among Points: the list is of Points
            if common is None: raise DescriptorError('List elements require the same declared type')
            return list_of(common)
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
        if op=='+' and left==right=='String': return 'String'     # text joined: "Weld " + name
        if op == '+' and any(isinstance(side, (str, tuple)) and str(side).startswith(('List<', "('List'")) for side in (left, right)):
            raise DescriptorError('+ does not join lists: write concat(a, b), or flatten([a, b]) for a list of lists')
        if not dl or not dr: raise DescriptorError('Arithmetic requires scalar numeric operands')
        op = node['operator']
        if op in {'+', '-'} and dl == dr: return left if dl != 'scalar' or left == right == 'Integer' else 'Real'
        if op == '*' and 'scalar' in {dl, dr}:
            if dl == dr == 'scalar': return 'Integer' if left == right == 'Integer' else 'Real'      # a Real factor makes a Real product, on either side
            return right if dl == 'scalar' else left
        if op == '/' and dr == 'scalar': return left if dl != 'scalar' else 'Real'
        from mtstudio.language.mt_port_types import TYPE_OF, product_dimension
        result = product_dimension(op, dl, dr) if op in {'*', '/'} else None   # length x length is an Area, Area / Length a Length
        if result: return TYPE_OF[result]
        raise DescriptorError('Incompatible units in MT arithmetic')
    if kind == 'call':
        if is_named_bind(node):
            raise DescriptorError('bind with named inputs goes straight to a method input, such as a Map\'s method: m.method = bind(Class, {x: item})')
        args = [infer(arg, env) for arg in node['arguments']]
        if node['name'] == 'fromSketch':      # layout.points.pivot: mt_sketch_names
            from mtstudio.language.mt_sketch_names import kind_of as sketch_kind
            return sketch_kind(node)
        if node['name'] == 'namedSize':      # [width = 80 mm]: mt_named_sizes
            from mtstudio.language.mt_named_sizes import kind_of
            try: return kind_of(args[1], node['arguments'][0]['value'])
            except ValueError as exc: raise DescriptorError(str(exc)) from exc
        if node['name']=='bind' and len(args)==2 and isinstance(args[0],str) and args[0].startswith('Method<'):
            from mtstudio.language.mt_types import split_type
            _,contract=split_type(args[0])
            if len(contract)!=3:raise DescriptorError('bind requires a method with item and context inputs')
            if not accepts(args[1],contract[1]):raise DescriptorError(f'{args[1]} cannot bind to {contract[1]} method context')
            return 'Method<'+contract[0]+','+contract[2]+'>'
        if node['name']=='invoke' and len(args)==2 and isinstance(args[0],str) and args[0].startswith('Method<'):
            from mtstudio.language.mt_types import split_type
            _, contract = split_type(args[0])
            if len(contract)!=2:raise DescriptorError('Bind method context before invocation')
            if not accepts(args[1],contract[0]): raise DescriptorError(f'{args[1]} cannot bind to {contract[0]} method item')
            return contract[1]
        if node['name'] == 'range' and 1 <= len(args) <= 3 and all(arg == 'Integer' for arg in args): return 'List<Integer>'
        if node['name'] in {'concat', 'flatten', 'solidsOf'}:      # lists joined, a list of lists made one, every solid of a module (feedback 2026-12-21)
            return list_kind(node, args)
        if node['name'] == 'count' and len(args) == 1:
            element_of(args[0]); return 'Integer'
        if node['name'] == 'contains' and len(args) == 2:
            element_of(args[0]); return 'Boolean'
        if node['name'] == 'specNames' and len(args) in (1, 2) and all(a == 'String' for a in args): return 'List<String>'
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
        if node['name'] in MATH_NAMES:
            kinds = [dimension(arg) if isinstance(arg, str) else None for arg in args]
            result = result_dimension(node['name'], kinds)
            if result is None: raise DescriptorError(explain_call(node['name'], kinds))
            return math_type(node['name'], result)
        if node['name'] == 'Face' and args and args[0] == 'String':      # a face of a part by its name; the last word is a mate line's own (mt_mate_lines)
            near = args[1:-1] if len(args) in (2, 5) and args[-1] == 'String' else args[1:]
            if len(near) in (0, 3) and all(arg in {'Length', 'Real', 'Integer'} for arg in near): return 'Point'
        if node['name'] == 'Pick' and len(args) in (3, 6) and all(arg in {'Length', 'Real', 'Integer'} for arg in args[:3]) and all(arg in {'Real', 'Integer'} for arg in args[3:]): return 'Point'   # a point clicked in the 3D view, written in place
        if node['name'] == 'Pick' and len(args) == 7 and all(arg in {'Length', 'Real', 'Integer'} for arg in args[:3]) and all(arg in {'Real', 'Integer'} for arg in args[3:6]) and args[6] == 'String': return 'Point'   # with the face's name (AS-010)
        if node['name'] == 'Pick' and len(args) == 4 and all(arg in {'Length', 'Real', 'Integer'} for arg in args[:3]) and args[3] == 'String': return 'Point'   # an edge with its name (its two faces)
        raise DescriptorError(_call_problem(node['name'], args))
    raise DescriptorError('Unsupported expression in typed ordered-map contract: ' + kind)


def validate_iterations(definition, catalog):
    """Validate the body containing a repetition, even when its input is empty/unbound."""
    from mtstudio.language.mt_composites import method_class
    from mtstudio.language.mt_collection_components import collection_callable
    signature = definition['method_signature']
    from mtstudio.language.mt_component_sections import BODY_SCOPES, RESERVED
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
            line = statement['line']
            try:
                if statement['kind'] == 'let':
                    if statement['id'] in RESERVED:raise DescriptorError('Reserved MT namespace')
                    actual = infer(statement['expression'], env)
                    if not accepts(actual, statement['type']): raise DescriptorError(f"{said(actual)} cannot produce {statement['type']}{_field_hint(statement['expression'], actual, statement['type'])}{_unit_hint(actual, statement['type'])}{_whole_hint(actual, statement['type'])}")
                    bindings[statement['id']] = statement['type']
                    if statement['type'].startswith('List<'):owned.add(statement['id'])
                elif statement['kind']=='append':
                    target=statement['target']['path']
                    if len(target)!=1 or target[0] not in owned:raise DescriptorError('Append requires a locally declared list; inputs and configuration are read-only')
                    expected=element_of(infer(statement['target'],env))
                    actual=infer(statement['expression'],env)
                    if not accepts(actual,expected):raise DescriptorError(f"{said(actual)} cannot append to List<{expected}>{_field_hint(statement['expression'], actual, expected)}")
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
                    called = method_class(catalog, statement['class'],definition.get('type_parameters',[]))
                    if called['id'] == definition['id']: raise DescriptorError(f"{statement['class']} is this class itself: a class cannot have a module of its own class")
                    if called.get('generic') or not collection_callable(called, catalog):
                        from mtstudio.language.mt_collection_components import unavailable_because
                        raise DescriptorError('Unavailable typed MT callable: ' + statement['class'] + unavailable_because(called, catalog))
                    contract = called['method_signature']
                    geometric = {'Point','Plane','Profile','ClosedProfile','Surface','Line','Curve','Solid','Geometry','GeometricAssembly'}
                    if scope=='collections' and called.get('definition_domain') in {'geometry','primitive'} and any(p['type'].removeprefix('List<').removesuffix('>') in geometric for p in contract['outputs']):
                        raise DescriptorError('Geometric module instances belong in geometry; invoke a typed geometry adapter from the collection algorithm')
                    specs = {p['name']: p['type'] for p in [*contract['value_inputs'], *contract['geometry_inputs']]}
                    from mtstudio.language import mt_place   # placeDx ... placeAngle on a module that makes a solid (audit AS-014)
                    mt_place.check(statement['id'], statement['class'], contract, statement['bindings'])
                    specs.update({port: kind for port, kind in mt_place.PORTS.items() if port in statement['bindings'] and port not in specs})
                    # an input is configured (needs no binding) when it is not required, or is `required unless X` and X is bound
                    configured = {p['source'].split('.',1)[1] for p in contract['value_inputs'] if (p.get('source') or '').startswith('configuration.')
                                  and any(c['id']==p['source'].split('.',1)[1] and (not c.get('required') or c.get('unless') in statement['bindings'])
                                          for c in called.get('configuration',[]))}
                    required = {p['name'] for p in [*contract['value_inputs'],*contract['geometry_inputs']]
                                if not (p.get('source') or '').startswith('configuration.') or p['source'].split('.',1)[1] not in configured}
                    unknown, missing = sorted(set(statement['bindings'])-set(specs)), sorted(required-set(statement['bindings']))
                    if unknown or missing:   # name them: "Bindings must match every required method input" alone left a model (and a person) guessing
                        raise DescriptorError(f"Bindings must match every required method input of {statement['id']} ({statement['class'].rsplit('.', 1)[-1]}):"
                                              + (f" missing required {', '.join(f'{name}: {specs[name]}' for name in missing)};" if missing else '')
                                              + (f" no input called {', '.join(unknown)};" if unknown else '')
                                              + f" it has {', '.join(sorted(specs))}")
                    if statement['kind'] == 'map':
                        sequence_type = infer(statement['sequence'], env)
                        item_type = element_of(sequence_type)
                        env = {**env, statement['variable']: item_type}
                        iterations[scope, statement['id']] = {'sequence_type': sequence_type, 'item_type': item_type}
                    for port, expression in statement['bindings'].items():
                        line = (statement.get('binding_lines') or {}).get(port) or statement['line']      # the line of the wrong input, not of its module (MT review E5)
                        actual = named_bind_type(expression, env, specs[port]) if is_named_bind(expression) else infer(expression, env)
                        if not accepts(actual, specs[port]): raise DescriptorError(f"{said(actual)} cannot bind to {specs[port]} input {port}{_field_hint(expression, actual, specs[port])}{_unit_hint(actual, specs[port])}{_whole_hint(actual, specs[port])}{_list_hint(expression, actual, specs[port])}")
                    from mtstudio.language.mt_assembly_parts import call_outputs   # with a sub-assembly's `parts` port (HA-07)
                    outputs = {p['name']: p['type'] for p in call_outputs(contract)}
                    bindings[statement['id']] = list_of(outputs) if statement['kind'] == 'map' else outputs
            except (ValueError, TypeError) as exc:
                raise DescriptorError(f"{definition['source_path']}:{line}: {exc}") from exc
    from mtstudio.language.mt_dataflow import ordered_body
    walk(ordered_body(definition))
    for port in signature['outputs']:
        result = infer({'kind': 'ref', 'path': [port.get('source_namespace', 'geometry'), *port['source'].split('.')]}, base)
        if not accepts(result, port['type']): raise DescriptorError(f"{definition['source_path']}: output {port['name']} has incompatible type")
    return iterations
