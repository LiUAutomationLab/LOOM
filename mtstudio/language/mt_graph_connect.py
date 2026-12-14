"""The node graph's connection rules, owned in one place.

The browser draws wires and asks here whether a wire is allowed. It gets the
type rules with every workspace (``port_rules``) so it can light up compatible
sockets while dragging, and it sends the finished wire to ``check_connection``,
which answers with the MT source edit or a plain reason it was refused.
"""
from mtstudio.language import mt_port_types


def port_rules():
    """The type rules the node editor needs, as plain data for the browser."""
    from mtstudio.language.recipe_contract import MT_INPUT_TYPES
    widening = {}
    for source in ('Integer', 'Ratio'):
        widening[source] = ['Real']
    return {
        'scalars': sorted(mt_port_types.SCALARS),
        'value_types': sorted(set(mt_port_types.SCALARS) | {'Boolean', 'String'}),
        'aliases': {'Text': 'String'},
        'widening': widening,
        'subtypes': sorted([list(pair) for pair in mt_port_types.SUBTYPES]),
        # A recipe method's geometry input slot type -> the object types it accepts.
        'geometry_inputs': {slot: sorted(types) for slot, types in MT_INPUT_TYPES.items()},
        # The object type a new, empty input of that slot type is created as.
        'geometry_input_object': {slot: _object_type(slot, types) for slot, types in MT_INPUT_TYPES.items()},
    }


def _object_type(slot, types):
    preferred = {'GeometryMember': 'GeometricAssembly', 'ClosedProfile': 'Profile', 'Profile': 'Profile', 'SplineCurve': 'Spline',
                 'Curve': 'Curve', 'SolidCollection': 'GeometricRegion'}
    return preferred.get(slot) or sorted(types)[0]


def region_graph(graph, path):
    """The graph inside the loop or branch the user opened (``path`` is [{node, branch}, ...])."""
    for step in path or []:
        node = next((n for n in graph['nodes'] if n['id'] == step.get('node')), None)
        child = (node or {}).get('regions', {}).get(step.get('branch'))
        if child: graph = child
    return graph


def check_connection(graph, connection):
    """Whether a wire is allowed. Returns {'edit': {...}} for edit_module, or {'reason': '...'}."""
    nodes = {n['id']: n for n in graph['nodes']}
    source, target = nodes.get(connection.get('source')), nodes.get(connection.get('target'))
    if not source or not target:
        return {'reason': 'One end of the wire is not on this graph any more. Reload the model and try again.'}
    if source is target:
        return {'reason': 'A node cannot feed itself.'}
    source_handle, target_handle = connection.get('sourceHandle') or '', connection.get('targetHandle') or ''
    out = next((p for p in source.get('outputs', []) if 'out:' + p['name'] == source_handle), None)
    into = next((p for p in target.get('inputs', []) if 'in:' + p['name'] == target_handle), None)
    iteration = target.get('kind') == 'RepeatedModule' and target_handle == 'iteration:sequence'
    if not out:
        return {'reason': f'{_name(source)} has no output {source_handle.removeprefix("out:")}.'}
    if not into and not iteration:
        return {'reason': f'{_name(target)} has no input {target_handle.removeprefix("in:")}.'}
    if into and into.get('static'):
        return {'reason': f'{_name(target)}.{into["name"]} is fixed when the class is defined (static); it cannot take a wire.'}
    wanted = target['iteration']['sequence_type'] if iteration else into['type']
    if not mt_port_types.compatible(out['type'], wanted):
        return {'reason': f'{out["type"]} cannot go into {wanted}: {_name(source)}.{out["name"]} gives {out["type"]}, '
                          f'{_name(target)}.{(into or {}).get("name", "sequence")} needs {wanted}.'}
    if graph.get('basis') == 'MT source control flow':
        if target.get('kind') != 'Module':
            return {'reason': f'{_name(target)} is a formula, not a module: edit its expression to change what it reads.'}
        if not out.get('expression'):
            return {'reason': f'{_name(source)}.{out["name"]} has no name MT can refer to.'}
        dataflow = graph.get('execution_mode') in {'Dataflow', 'Unified'} or (
            source.get('declarative_group') is not None and source.get('declarative_group') == target.get('declarative_group'))
        if dataflow:
            if _reaches(graph, target['id'], source['id'], skip=(target['id'], into['name'])):
                return {'reason': f'That wire would make a loop: {_name(source)} already depends on {_name(target)}.'}
        elif (source.get('source_span') and target.get('source_span') and source['source_span'][0] >= target['source_span'][0]):
            return {'reason': f'{_name(source)} comes after {_name(target)} in the MT source, and this method runs in source order. '
                              f'Move {_name(target)} below {_name(source)} in the source first.'}
        return {'edit': {'scope': target['scope'], 'symbol': target.get('instance_symbol'), 'node_id': target.get('source_node_id'),
                         'bindings': {**target.get('bindings', {}), into['name']: out['expression']}}}
    if source.get('kind') != 'Module':
        return {'reason': f'{_name(source)} is not a module, so it has no output to wire from here.'}
    if target.get('kind') not in {'Module', 'RepeatedModule'}:
        return {'reason': f'{_name(target)} is not a module.'}
    order = list(nodes)
    if order.index(source['id']) >= order.index(target['id']):
        if _reaches(graph, target['id'], source['id']):
            return {'reason': f'That wire would make a loop: {_name(source)} already depends on {_name(target)}.'}
        return {'reason': f'{_name(source)} is declared after {_name(target)} in the MT source. '
                          f'Move {_name(target)} below {_name(source)} first.'}
    expression = f'{source["scope"]}.{source["instance_symbol"]}.{out["name"]}'
    edit = {'scope': target['scope'], 'symbol': target['instance_symbol'], 'bindings': dict(target.get('bindings', {}))}
    if iteration: edit['sequence'] = expression
    else: edit['bindings'][into['name']] = expression
    return {'edit': edit}


def _name(node):
    return node.get('label') or node.get('instance_symbol') or node['id']


def _reaches(graph, start, goal, skip=None):
    """Whether goal is downstream of start, ignoring the edge into ``skip`` = (node, port) that the new wire replaces."""
    following = {}
    for edge in graph.get('edges', []):
        if skip and (edge['target'], edge['target_port']) == skip: continue
        following.setdefault(edge['source'], []).append(edge['target'])
    seen, stack = set(), [start]
    while stack:
        node = stack.pop()
        if node == goal: return True
        if node in seen: continue
        seen.add(node)
        stack.extend(following.get(node, []))
    return False


def connect(root, payload):
    """POST /api/library/connect: check a wire against the current source and apply it."""
    from mtstudio.studio.studio_source_editing import authored_workspace
    from mtstudio.studio.studio_body_editing import edit_module
    workspace = authored_workspace(root, payload['source_path'], payload['source'])
    if not workspace.get('body_graph'):
        raise ValueError('This file has no MT body graph to wire.')
    result = check_connection(region_graph(workspace['body_graph'], payload.get('region_path')), payload['connection'])
    if 'reason' in result:
        raise ValueError(result['reason'])
    if payload.get('check_only'):
        return {'edit': result['edit']}
    return edit_module(root, {'source_path': payload['source_path'], 'source': payload['source'], **result['edit']})


def _camel(name):
    return name[:1].lower() + name[1:]


def _free_symbol(source, stem):
    import re
    symbol, index = stem, 2
    while re.search(r'\b' + re.escape(symbol) + r'\b', source):
        symbol, index = f'{stem}{index}', index + 1
    return symbol


def _defaults(method):
    """Literal defaults for the method's value inputs, so a new node compiles before anything is wired to it."""
    parameters = {p['name']: p for p in method.get('parameters', [])}
    values = {}
    for port in method['method_signature'].get('value_inputs', []):
        parameter = parameters.get(str(port.get('source', '')).removeprefix('configuration.'))
        if parameter and parameter.get('default') not in (None, ''):
            values[port['name']] = str(parameter['default'])
    return values


def _wire_target(method, out_type):
    signature = method['method_signature']
    for port in [*signature.get('geometry_inputs', []), *signature.get('value_inputs', [])]:
        if not port.get('static') and mt_port_types.compatible(out_type, port['type']):
            return port['name']
    return None


def add_node(root, payload):
    """POST /api/library/graph/add: put a new module into the source, optionally wired from an output.

    payload: source_path, source, class_name (qualified), region_path, and from = {node, port} when a wire was dropped
    on empty canvas. The module goes at the end of the open section (or loop body), so anything it reads comes first."""
    from mtstudio.studio.studio_source_editing import authored_workspace
    from mtstudio.studio.studio_body_editing import validate_body_workspace
    from mtstudio.language.mt_source_document import sections
    source, relative = payload['source'], payload['source_path']
    workspace = authored_workspace(root, relative, source)
    method = next((m for m in workspace['catalog']['methods'] if m.get('qualified_class') == payload['class_name']), None)
    if not method or not method.get('method_signature'):
        raise ValueError(f'{payload["class_name"]} is not a typed MT method in this library.')
    graph = region_graph(workspace.get('body_graph') or {'nodes': [], 'edges': []}, payload.get('region_path'))
    symbol = _free_symbol(source, _camel(payload['class_name'].rsplit('.', 1)[-1]))
    bindings = _defaults(method)
    wired = payload.get('from')
    if wired:
        node = next((n for n in graph['nodes'] if n['id'] == wired.get('node')), None)
        out = node and next((p for p in node.get('outputs', []) if p['name'] == wired.get('port')), None)
        if not out:
            raise ValueError('The output that wire came from is not on this graph any more.')
        port = _wire_target(method, out['type'])
        if not port:
            raise ValueError(f'{payload["class_name"]} has no input that takes {out["type"]}.')
        expression = out.get('expression') or (f'{node["scope"]}.{node["instance_symbol"]}.{out["name"]}' if node.get('instance_symbol') else None)
        if not expression:
            raise ValueError(f'{node.get("label", node["id"])}.{out["name"]} has no name MT can refer to.')
        bindings[port] = expression
    signature = method['method_signature']
    missing = [p['name'] for p in [*signature.get('geometry_inputs', []), *signature.get('value_inputs', [])]
               if not p.get('optional') and p['name'] not in bindings]
    if missing:
        raise ValueError(f'{payload["class_name"].rsplit(".", 1)[-1]} needs {", ".join(missing)} before it can be added: '
                         f'drag a wire from an output that fits one of them, or add it in the MT source.')
    names = [s['name'] for s in sections(source)]
    region = graph.get('region_info')
    scope = 'algorithm' if 'algorithm' in names else 'components' if 'components' in names else 'collections' if 'collections' in names else 'geometry'
    if region and not region.get('can_insert', True):
        raise ValueError('This loop or branch cannot take new statements here; add it in the MT source.')
    edits = []   # (position, text), applied from the end so earlier positions stay valid

    def section_end(name):
        section = next((s for s in sections(source) if s['name'] == name), None)
        if not section: raise ValueError(f'This file has no {name} section to add a module to.')
        return section['end'] - 1

    if region:
        from mtstudio.language.mt_control_graph import statement_paths
        from mtstudio.language.mt_descriptor import parse_descriptor
        owner = next((r for key, _, r in statement_paths(parse_descriptor(source)['body']) if key == region['owner']), None)
        span = owner and owner.get(region.get('branch', 'body') + '_span')
        if not span: raise ValueError('No MT body at this insertion point; add the branch in the MT source.')
        lines = [f'module {payload["class_name"]} {symbol};', *(f'{symbol}.{p} = {v};' for p, v in bindings.items())]
        edits.append((span[1], ''.join('\n      ' + line for line in lines) + '\n    '))
    elif scope == 'algorithm':
        lines = [f'module {payload["class_name"]} {symbol};', *(f'{symbol}.{p} = {v};' for p, v in bindings.items())]
        edits.append((section_end('algorithm'), ''.join('\n    ' + line for line in lines) + '\n  '))
    elif scope == 'components':
        edits.append((section_end('components'), f'\n    module {payload["class_name"]} {symbol};\n  '))
        if bindings:
            edits.append((section_end('expressions'), ''.join(f'\n    {symbol}.{p} = {v};' for p, v in bindings.items()) + '\n  '))
    else:
        body = ''.join(f'\n      {p} = {v};' for p, v in bindings.items())
        edits.append((section_end(scope), f'\n    module {payload["class_name"]} {symbol} {{{body}\n    }};\n  '))
    changed = source
    for position, text in sorted(edits, reverse=True):
        changed = changed[:position] + text + changed[position:]
    result = authored_workspace(root, relative, changed)
    validate_body_workspace(result)
    if result.get('compilation_error'): raise ValueError(result['compilation_error'])
    if result.get('evaluation_error') and 'unresolved value input' not in result['evaluation_error']:
        raise ValueError(result['evaluation_error'])
    result['added_symbol'] = symbol
    return result
