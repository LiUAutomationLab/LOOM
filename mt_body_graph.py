"""Static projection of the executable MT body AST, including unbound templates.

No model state is owned here. Expressions and map bodies are edited in MT;
ordinary geometry compositions continue through the editable recipe compiler.
"""
from mt_composites import method_class


def body_graph(definition, catalog):
    if definition.get('execution_mode')=='Dataflow' or 'algorithm' in definition.get('execution_sections',[]):
        from mt_control_graph import control_graph
        return control_graph(definition,catalog)
    if any(r['kind'] in {'forEach','if'} for r in definition['mt_body']) or (
        'collections' in definition.get('execution_sections',[]) and any(r['kind'] in {'let','append','check'} for r in definition['mt_body'])):
        from mt_control_graph import control_graph
        return control_graph(definition,catalog)
    if definition.get('source_component_graph') or 'collections' in definition.get('execution_sections', []) or any(r['kind']=='forEach' for r in definition['mt_body']):
        return collection_instances_graph(definition, catalog)
    signature, body = definition['method_signature'], definition['mt_body']
    nodes, edges, symbols = [], [], {}
    def add(identifier, label, kind, inputs, outputs, line=None):
        row = {'id': 'body:' + identifier, 'label': label, 'kind': kind,
               'inputs': inputs, 'outputs': outputs, 'line': line}
        nodes.append(row)
        return row
    formals = add('@inputs', 'Class inputs', 'Interface', [],
                  [{'name': p['name'], 'type': p['type']} for p in [*signature['geometry_inputs'], *signature['value_inputs']]])

    def references(node, locals=None):
        locals = locals or {}
        if isinstance(node, list):
            return [ref for child in node for ref in references(child, locals)]
        if not isinstance(node, dict): return []
        if node.get('kind') == 'ref':
            path = node['path']
            if path[0] in {'geometry', 'geometryObjects'}: path = path[1:]
            if path[0] in locals:
                return locals[path[0]]
            if path[0] == 'inputs': return [(formals, path[1])]
            if path[0] in symbols:
                source = symbols[path[0]]
                port = path[1] if len(path) > 1 and any(p['name'] == path[1] for p in source['outputs']) else source['outputs'][0]['name']
                return [(source, port)]
            return []
        if node.get('kind') == 'comprehension':
            sequence = references(node['sequence'], locals)
            return sequence + references(node['body'], {**locals, node['variable']: sequence})
        return [ref for child in node.values() for ref in references(child, locals)]

    def connect(refs, target, port):
        for source, source_port in refs:
            key = (source['id'], source_port, target['id'], port)
            if any(tuple(e[k] for k in ('source', 'source_port', 'target', 'target_port')) == key for e in edges): continue
            edges.append({'source': key[0], 'source_port': key[1], 'target': key[2], 'target_port': key[3]})

    def dependencies(refs):
        # The expression/check computes its result internally. Its incoming pins
        # carry the referenced values, not the result's type (e.g. Integer count
        # must not masquerade as a Boolean condition wire).
        unique = {}
        for source, port in refs:
            unique[source['id'], port] = (source, port)
        inputs = []
        for source, port in unique.values():
            spec = next(p for p in source['outputs'] if p['name'] == port)
            name = ('inputs' if source is formals else source['label']) + '.' + port
            inputs.append({'name': name, 'type': spec['type']})
        return list(unique.values()), inputs

    for index, statement in enumerate(body):
        kind, name = statement['kind'], statement.get('id', f'check{index}')
        if kind == 'let':
            refs, inputs = dependencies(references(statement['expression']))
            row = add(name, name, 'Expression', inputs,
                      [{'name': name, 'type': statement['type']}], statement['line'])
            for ref, port in zip(refs, inputs): connect([ref], row, port['name'])
        elif kind == 'check':
            refs, inputs = dependencies(references(statement['expression']))
            row = add(name, 'Check', 'Constraint', inputs, [], statement['line'])
            for ref, port in zip(refs, inputs): connect([ref], row, port['name'])
        else:
            called = method_class(catalog, statement['class'])
            contract = called['method_signature']
            inputs = [{'name': p['name'], 'type': p['type']} for p in [*contract['geometry_inputs'], *contract['value_inputs']]]
            outputs = [{'name': p['name'], 'type': f"List<{p['type']}>" if kind == 'map' else p['type']} for p in contract['outputs']]
            if kind == 'map': inputs = [{'name': 'items', 'type': 'Ordered list'}, *[{**p, 'scope': 'per item'} for p in inputs]]
            row = add(name, ('Map ' if kind == 'map' else '') + called['mt_name'], kind.title(), inputs, outputs, statement['line'])
            row['class_source_path'] = called['source_path']
            local = {}
            if kind == 'map':
                sequence = references(statement['sequence'])
                connect(sequence, row, 'items')
                # Per-item field bindings live inside the map; the external
                # list connects to items, never implicitly to scalar ports.
                local[statement['variable']] = []
            for port, expression in statement['bindings'].items(): connect(references(expression, local), row, port)
        if kind != 'check': symbols[name] = row
    exports = add('@outputs', 'Class outputs', 'Interface',
                  [{'name': p['name'], 'type': p['type']} for p in signature['outputs']], [])
    for port in signature['outputs']:
        connect(references({'kind': 'ref', 'path': port.get('source', port['name']).split('.')}), exports, port['name'])
    # Layout is a projection of dependency levels; disconnected definitions remain visible.
    levels = {}
    for row in nodes:
        incoming = [levels.get(e['source'], 0) for e in edges if e['target'] == row['id']]
        levels[row['id']] = max(incoming, default=-1) + 1
    counts = {}
    for row in nodes:
        level = levels[row['id']]
        row['position'] = {'x': level*290, 'y': counts.get(level, 0)*270}
        counts[level] = counts.get(level, 0) + 1
    return {'nodes': nodes, 'edges': edges, 'source_path': definition['source_path'],
            'editing': 'source', 'basis': 'Executable MT body AST'}


def authored_class_graph(graph, source, features, catalog):
    """Show local declarations and carry inherited references through the base class."""
    from mt_class_features import class_header
    from mt_signature_source import signature_locations
    from mt_source_document import mask

    relative = graph['source_path']
    if not features['base']:
        # Keep the lexical graph and runtime details of nested local instances.
        return {**graph, 'nodes': [*redeclaration_nodes(source, relative, catalog), *graph['nodes']]}
    original = {row['id']: row for row in graph['nodes']}
    signature = next((method['method_signature'] for method in catalog['methods']
                      if method['source_path'] == relative and method.get('method_signature')), None)
    authored_signature = signature_locations(source, signature) or {'inputs': {}, 'outputs': {}}
    contract = {side: [port for port in graph['contract'][side] if port['name'] in authored_signature[side]]
                for side in ('inputs', 'outputs')}
    nodes = {key: row for key, row in original.items() if row.get('source_file') == relative}
    for key, side, port_side in (('body:@inputs', 'inputs', 'outputs'), ('body:@outputs', 'outputs', 'inputs')):
        if contract[side]:
            span = authored_signature['section']
            ports = []
            for port in original[key][port_side]:
                if location := authored_signature[side].get(port['name']):
                    ports.append({**port, 'declaration': location['declaration'], 'declaration_line': location['line'],
                                  'declaration_source_id': key + '/port/' + port['name'], 'declaration_span': [location['start'], location['end']]})
            nodes[key] = {**original[key], port_side: ports, 'line': span['line'],
                          'source_file': relative, 'source_span': [span['start'], span['end']]}

    def directive(key, kind, label, target, start, end):
        return {'id': key, 'kind': kind, 'label': label, 'class_name': target,
                'class_source_path': method_class(catalog, target)['source_path'], 'source_file': relative,
                'scope': 'algorithm', 'line': source.count('\n', 0, start) + 1, 'source_span': [start, end],
                'source_text': source[start:end], 'inputs': [], 'outputs': [], 'position': {'x': -340, 'y': start}}

    base = None
    if features['base']:
        header = class_header(source)
        start = mask(source).rfind('extends', header.end('name'), header.start('base'))
        base = directive('body:@extends', 'Extends', features['base'], features['base'], start, header.end('base'))
        base['source_description'] = 'Open the base MT definition to inspect its declarations.'

    inherited = {}
    edges = []
    for edge in graph['edges']:
        target = nodes.get(edge['target'])
        if target is None or not any(port['name'] == edge['target_port'] for port in target['inputs']):
            continue
        origin = nodes.get(edge['source'])
        if origin and any(port['name'] == edge['source_port'] for port in origin['outputs']):
            edges.append(edge)
        elif base:
            origin = original[edge['source']]
            port = next(port for port in origin['outputs'] if port['name'] == edge['source_port'])
            name = port.get('expression') or f"{origin['label']}.{port['name']}"
            inherited[name] = {'name': name, 'type': port['type']}
            edges.append({**edge, 'source': base['id'], 'source_port': name})
    if base:
        base['outputs'] = list(inherited.values())

    directives = [base, *redeclaration_nodes(source, relative, catalog)]
    return {**graph, 'nodes': [*directives, *nodes.values()], 'edges': edges, 'contract': contract,
            'source_only': True}


def redeclaration_nodes(source, relative, catalog):
    from mt_class_features import algorithm_directives
    from mt_source_document import sections, statements

    directives = []
    for section in sections(source):
        if section['name'] != 'algorithm':
            continue
        offset = section['open'] + 1
        for statement in statements(section['body']):
            for row in algorithm_directives(statement):
                if row['kind'] == 'redeclare':
                    start, end = row['span']
                    name, selected = row['id'], row['class']
                    start, end = offset + start, offset + end
                    directives.append({'id': f'body:@redeclare.{name}', 'kind': 'Redeclare', 'label': name,
                        'class_name': selected, 'class_source_path': method_class(catalog, selected)['source_path'],
                        'source_file': relative, 'scope': 'algorithm', 'line': source.count('\n', 0, start) + 1,
                        'source_span': [start, end], 'source_text': source[start:end], 'inputs': [], 'outputs': [],
                        'position': {'x': -340, 'y': start}})
            offset += len(statement)
    return directives


def collection_instances_graph(definition, catalog):
    """Component nodes are exclusively actual module declarations, never lets.

    The class signature is separate metadata, not synthetic canvas nodes.
    Input/output components must be declared as real MT module instances.
    """
    from mt_collection_components import expression_source
    signature = definition['method_signature']
    iterations = {}
    if definition.get('source_component_graph') or any(row['kind'] == 'map' for row in definition['mt_body']):
        from mt_iteration import validate_iterations
        iterations = validate_iterations(definition, catalog)
    nodes = []
    symbols, edges, layout_levels = {}, [], {}

    def dependency_levels(expression, scope):
        if isinstance(expression, list):
            return [level for child in expression for level in dependency_levels(child, scope)]
        if not isinstance(expression, dict): return []
        if expression.get('kind') == 'ref':
            path = expression['path']
            if path[0] in {'collections', 'geometry', 'geometryObjects','components','expressions','algorithm'}:
                namespace, path = ('geometry' if path[0] == 'geometryObjects' else path[0]), path[1:]
            else: namespace = scope
            key = (namespace, path[0])
            return [layout_levels[key]] if key in layout_levels else []
        return [level for child in expression.values() for level in dependency_levels(child, scope)]

    def reference(node, scope):
        if node.get('kind') != 'ref': return None
        path = node['path']
        if path[0] in {'geometry', 'geometryObjects', 'collections','components','expressions','algorithm'}:
            namespace, path = ('geometry' if path[0] == 'geometryObjects' else path[0]), path[1:]
        else: namespace = scope
        if len(path) == 2 and (namespace, path[0]) in symbols:
            return (symbols[namespace, path[0]], path[1])
        return None

    def connect(expression, scope, row, port):
        source = reference(expression, scope)
        if source:
            edges.append({'source': source[0], 'source_port': source[1], 'target': row['id'], 'target_port': port})

    for statement in definition['mt_body']:
        scope = statement.get('scope', 'geometry')
        if statement['kind'] == 'let':
            layout_levels[scope, statement['id']] = max(dependency_levels(statement['expression'], scope), default=-1)
        if statement['kind'] not in {'module', 'map'}: continue
        scope, alias = statement.get('scope', 'geometry'), statement['id']
        called = method_class(catalog, statement['class'],definition.get('type_parameters',[]))
        contract = called['method_signature']
        repeated = statement['kind'] == 'map'
        row = {'id': f'body:{scope}.{alias}', 'label': alias, 'kind': 'RepeatedModule' if repeated else 'Module', 'scope': scope,
               'class_name': statement['class'], 'class_source_path': called['source_path'],
               'method_id': called['id'], 'instance_symbol': alias, 'line': statement['line'],
               'inputs': [{'name': p['name'], 'type': p['type'], **({'static':True} if p.get('static') else {})} for p in [*contract['geometry_inputs'], *contract['value_inputs']]],
               'outputs': [{'name': p['name'], 'type': p['type']} for p in contract['outputs']],
               'bindings': {key: expression_source(value) for key, value in statement['bindings'].items()}}
        nodes.append(row)
        dependencies = list(statement['bindings'].values())
        if repeated:
            row['iteration'] = {**iterations[scope, alias], 'sequence': expression_source(statement['sequence']),
                                'variable': statement['variable']}
            for port in row['inputs'] + row['outputs']: port['scope'] = 'per item'
            dependencies.append(statement['sequence'])
            source = reference(statement['sequence'], scope)
            if source:
                edges.append({'source': source[0], 'source_port': source[1], 'target': row['id'],
                              'target_port': '@sequence', 'target_role': 'iteration'})
        layout_levels[scope, alias] = max(dependency_levels(dependencies, scope), default=-1) + 1
        for port, expression in statement['bindings'].items():
            if not repeated or expression.get('kind') != 'ref' or expression['path'][0] != statement['variable']:
                connect(expression, scope, row, port)
        symbols[scope, alias] = row['id']
    levels, counts = {}, {}
    for row in nodes:
        level = layout_levels[row['scope'], row['instance_symbol']]
        levels[row['id']] = level
        row['position'] = {'x': level * 320, 'y': counts.get(level, 0) * 280}
        counts[level] = counts.get(level, 0) + 1
    return {'nodes': nodes, 'edges': edges, 'source_path': definition['source_path'],
            'editing': 'source', 'basis': 'MT module instances', 'sections': definition['execution_sections'],
            'implementations': [],
            'contract': {'inputs': signature['value_inputs'], 'outputs': signature['outputs']}}
