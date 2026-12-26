"""Source-backed inspection and draft preview for repeating an MT method instance."""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from mtstudio.language.mt_descriptor import qualified_name
from mtstudio.language.mt_index_extract import reference_paths
from mtstudio.language.mt_source_document import content_hash, mask, read_source, sections, statements
from mtstudio.language.point_line_evaluator import evaluate_point_line_recipe
from mtstudio.studio.studio_library_workspace import library_workspace


def _next_name(value, used):
    match = re.fullmatch(r'(.*?)(\d+)', value)
    base, number = (match.group(1), int(match.group(2)) + 1) if match else (value + '_', 1)
    while base + str(number) in used:
        number += 1
    return base + str(number)


def _advance_expression(previous, current):
    numbers = re.compile(r'(?<![\w.])-?\d+(?:\.\d+)?')
    left, right = list(numbers.finditer(previous)), list(numbers.finditer(current))
    if len(left) != len(right) or not left:
        return None
    skeleton = lambda value: numbers.sub('#', value)
    if skeleton(previous) != skeleton(current):
        return None
    changed = [(a, b) for a, b in zip(left, right) if a.group() != b.group()]
    if len(changed) != 1:
        return None
    old, new = changed[0]
    step = float(new.group()) - float(old.group())
    if not step:
        return None
    next_value = float(new.group()) + step
    precision = len(new.group().partition('.')[2]) if '.' in new.group() else 0
    replacement = f'{next_value:.{precision}f}' if precision else str(int(next_value))
    return current[:new.start()] + replacement + current[new.end():]


def inspect_instances(graph, method):
    name = method['qualified_name']
    ports = {port['name'] for port in method['signature']['value_inputs']}
    ports.update(port['name'] for port in method['signature']['geometry_inputs'])
    bindings = graph['bindings']
    instances = []
    for node in graph['nodes']:
        if node['construction_name'] != name or node['kind'] not in {'Module', 'GeometryObject'}:
            continue
        if not node['symbol_path'].startswith('geometry.') or '.' in node['symbol_path'].removeprefix('geometry.'):
            continue
        values = {row['target_slot']: row['expression_text'] for row in bindings
                  if row['target_element_id'] == node['element_id'] and row['target_slot'] in ports
                  and row['parent_binding_id'] is None}
        consumers = sorted({row['target_slot'] + ' of ' + next((target['symbol_path'] for target in graph['nodes']
                            if target['element_id'] == row['target_element_id']), '')
                            for row in bindings if any(ref == node['symbol_path'] or ref.startswith(node['symbol_path'] + '.')
                                                       for ref in reference_paths(row['expression_text'] or ''))
                            and row['target_element_id'] != node['element_id']})
        instances.append({'symbol': node['symbol_path'], 'label': node['display_name'],
                          'bindings': values, 'consumers': consumers})
    return instances


def suggest_duplicate(instances, target_symbol):
    target = next((item for item in instances if item['symbol'] == target_symbol), None)
    if target is None:
        return None
    names = {item['symbol'].removeprefix('geometry.') for item in instances}
    labels = {item['label'] for item in instances}
    alias = _next_name(target_symbol.removeprefix('geometry.'), names)
    label = _next_name(target['label'], labels)
    proposed = dict(target['bindings'])
    index = instances.index(target)
    if index > 0 and index == len(instances) - 1:
        previous = instances[index - 1]['bindings']
        for port, current in target['bindings'].items():
            if port in previous:
                proposed[port] = _advance_expression(previous[port], current) or current
    return {'source_symbol': target_symbol, 'alias': alias, 'label': label, 'bindings': proposed,
            'changed_bindings': [port for port, value in proposed.items() if value != target['bindings'][port]],
            'configuration_parameters': sorted({ref for value in target['bindings'].values()
                                                for ref in reference_paths(value) if ref.startswith(('parameters.', 'configuration.'))})}


def suggest_group_between(graph, method, first_symbol, second_symbol):
    signature = method['signature']
    ports = signature['geometry_inputs']
    outputs = signature.get('output_ports', [])
    if (signature['value_inputs'] or len(ports) != 8 or
            any(port['type'] != 'Point' or port['minimum'] != 1 or port['maximum'] != 1 for port in ports) or
            len(outputs) != 4 or any(output['type'] != 'Line' for output in outputs)):
        raise ValueError('This two-rib construction requires eight Point inputs and four exposed Line outputs')
    nodes = {node['symbol_path']: node for node in graph['nodes']}
    first, second = nodes.get(first_symbol), nodes.get(second_symbol)
    if not first or not second or first_symbol == second_symbol:
        raise ValueError('Choose two distinct rib instances in the current MT source')
    for seed in inspect_instances(graph, method):
        bindings = seed['bindings']
        if set(bindings) != {port['name'] for port in ports}:
            continue
        references = [re.fullmatch(r'geometry\.([A-Za-z_]\w*)\.([A-Za-z_]\w*)', bindings[port['name']])
                      for port in ports]
        if any(reference is None for reference in references):
            continue
        owners = list(dict.fromkeys(reference.group(1) for reference in references))
        if len(owners) != 2:
            continue
        providers = [nodes.get('geometry.' + owner) for owner in owners]
        if any(provider is None or provider['construction_name'] != target['construction_name']
               for provider, target in zip(providers, (first, second))):
            continue
        input_map = {port['name']: f'geometry.{(first_symbol, second_symbol)[owners.index(reference.group(1))].removeprefix("geometry.")}.{reference.group(2)}'
                     for port, reference in zip(ports, references)}
        if len(set(input_map.values())) != len(ports):
            continue
        existing = next((instance['symbol'] for instance in inspect_instances(graph, method)
                         if instance['bindings'] == input_map), None)
        occupied = {node['symbol_path'].removeprefix('geometry.') for node in graph['nodes']
                    if node['symbol_path'].startswith('geometry.')}
        stem = Path(method['source_path']).stem
        ordinal = 1
        while f'{stem}_reuse_{ordinal}' in occupied:
            ordinal += 1
        alias = f'{stem}_reuse_{ordinal}'
        return {'source_symbol': seed['symbol'], 'providers': [first_symbol, second_symbol],
                'alias': alias, 'label': alias, 'bindings': input_map,
                'outputs': [output['name'] for output in outputs], 'existing_instance': existing}
    raise ValueError('No existing instance establishes a complete two-rib Point input pattern for this class')


def _module_statement(source, method_name, alias):
    section = next((item for item in sections(source) if item['name'] == 'geometry'), None)
    if section is None:
        raise ValueError('The MT file has no geometry block')
    offset = section['open'] + 1
    matches = []
    for statement in statements(section['body']):
        declaration = re.match(r'\s*module\s+([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)\s+([A-Za-z_]\w*)\s*\{', mask(statement))
        if declaration and declaration.group(1) == method_name and declaration.group(2) == alias:
            matches.append((offset, offset + len(statement), statement))
        offset += len(statement)
    if len(matches) != 1:
        raise ValueError('The source instance is missing or ambiguous')
    return matches[0]


def _append_assembly_outputs(source, providers, new_outputs, old_outputs):
    engineering = next((item for item in sections(source) if item['name'] == 'engineering'), None)
    geometry = next((item for item in sections(source) if item['name'] == 'geometry'), None)
    if engineering is None or geometry is None:
        return source, '', []
    offset = geometry['open'] + 1
    candidates = []
    for statement in statements(geometry['body']):
        clean = mask(statement)
        declaration = re.search(r'\bmodule\s+Geometry\.Assembly\.GeometryGroup\s+([A-Za-z_]\w*)\s*\{', clean)
        if declaration and re.search(r'\bgeometry\s+' + re.escape(declaration.group(1)) + r'\s*;',
                                     mask(engineering['body'])):
            members = re.search(r'\bmembers\s*=\s*\[([^\]]*)\]\s*;', clean, re.S)
            if members and all(output in clean[members.start(1):members.end(1)] for output in old_outputs):
                candidates.append((offset, statement, members, declaration.group(1)))
        offset += len(statement)
    if not candidates:
        return source, '', []
    if len(candidates) != 1:
        raise ValueError('Multiple production assemblies contain the existing group outputs')
    offset, statement, members, alias = candidates[0]
    raw_members = statement[members.start(1):members.end(1)]
    clean_members = mask(raw_members)
    if any(raw_members[i:i + 2] in {'//', '/*'} and clean_members[i:i + 2] == '  '
           for i in range(len(raw_members) - 1)):
        raise ValueError('Production assembly members contain comments; edit this addition in MT source')
    if any(output in clean_members for output in new_outputs):
        raise ValueError('Production assembly already contains a proposed group output')
    missing_providers = [provider for provider in providers
                         if not re.search(r'(?<![\w.])' + re.escape(provider) + r'(?![\w.])', clean_members)]
    added_members = missing_providers + new_outputs
    addition = (', ' if raw_members.strip() else '') + ', '.join(added_members)
    insert = offset + members.end(1)
    return source[:insert] + addition + source[insert:], 'geometry.' + alias, added_members


def preview_duplicate(root, index, payload):
    root = Path(root).resolve()
    project, path = payload.get('project'), payload.get('source_path')
    if not isinstance(project, str) or not isinstance(path, str) or not index.has_path(project, path):
        raise ValueError('Choose an MT file in the active project')
    if not path.startswith(f'User Library/{project}/'):
        raise ValueError('Only project MT files can receive a duplicated instance')
    source = payload.get('source')
    source = read_source(root / path) if source is None else source
    if not isinstance(source, str) or len(source) > 1_000_000:
        raise ValueError('MT source must be text smaller than 1 MB')
    target_symbol = payload.get('target_symbol')
    if not isinstance(target_symbol, str) or not re.fullmatch(r'geometry\.[A-Za-z_]\w*', target_symbol):
        raise ValueError('Choose a top-level method instance')
    graph = index.graph(project, path, source_override=source)
    if graph['revision']['index_status'] != 'Complete':
        raise ValueError('The current MT source cannot be fully indexed')
    target = next((node for node in graph['nodes'] if node['symbol_path'] == target_symbol
                   and node['kind'] in {'Module', 'GeometryObject'}), None)
    if target is None or not target['construction_name']:
        raise ValueError('The selected object is not a method-produced geometry instance')
    workspace = library_workspace(root, path, source_override=source, allowed_paths=index.allowed_paths(project))
    if workspace.get('compilation_error'):
        raise ValueError('The current MT source cannot be compiled: ' + workspace['compilation_error'])
    method = next(({'qualified_name': target['construction_name'], 'signature': item['method_signature']}
                   for item in workspace['catalog']['templates'] if item.get('method_signature') and
                   target['construction_name'] == qualified_name(root, root / item['source_path'])), None)
    if method is None:
        raise ValueError('The source method has no available library contract')
    instances = inspect_instances(graph, method)
    suggestion = suggest_duplicate(instances, target_symbol)
    if suggestion is None:
        raise ValueError('The source instance is not available for duplication')
    alias = payload.get('alias', suggestion['alias'])
    label = payload.get('label', suggestion['label'])
    if not isinstance(alias, str) or not re.fullmatch(r'[A-Za-z_]\w*', alias):
        raise ValueError('New instance name must be an MT identifier')
    if not isinstance(label, str) or not label.strip() or len(label) > 100:
        raise ValueError('Provide a short label for the new instance')
    if any(node['symbol_path'] == 'geometry.' + alias for node in graph['nodes']):
        raise ValueError('An MT object already uses that instance name')
    overrides = payload.get('bindings', suggestion['bindings'])
    if not isinstance(overrides, dict) or set(overrides) != set(suggestion['bindings']):
        raise ValueError('Provide exactly the copied method bindings')
    for port, value in overrides.items():
        if not isinstance(value, str) or not value.strip() or len(value) > 500 or any(token in value for token in (';', '{', '}', '//', '/*')):
            raise ValueError(f'Invalid expression for {port}')
    start, end, raw = _module_statement(source, target['construction_name'], target_symbol.removeprefix('geometry.'))
    newline = '\r\n' if '\r\n' in source else '\n'
    indent = re.search(r'(?:^|\n)([ \t]*)module\s', raw).group(1)
    inner = indent + '  '
    lines = [f'{indent}module {target["construction_name"]} {alias} {{',
             f'{inner}label {json.dumps(label)};']
    lines.extend(f'{inner}{port} = {overrides[port]};' for port in suggestion['bindings'])
    lines.append(indent + '};')
    block = newline.join(lines)
    proposed = source[:end] + newline + block + source[end:]
    proposed_workspace = library_workspace(root, path, source_override=proposed,
                                           allowed_paths=index.allowed_paths(project))
    if proposed_workspace.get('compilation_error'):
        raise ValueError('The proposed instance does not compile: ' + proposed_workspace['compilation_error'])
    proposed_graph = index.graph(project, path, source_override=proposed)
    if proposed_graph['revision']['index_status'] != 'Complete' or not any(
        node['symbol_path'] == 'geometry.' + alias for node in proposed_graph['nodes']):
        raise ValueError('The proposed instance cannot be fully indexed')
    before = evaluate_point_line_recipe(workspace['geometry'], workspace['recipe'], workspace['catalog'])
    after = evaluate_point_line_recipe(proposed_workspace['geometry'], proposed_workspace['recipe'], proposed_workspace['catalog'])
    if before.get('warnings') or after.get('warnings'):
        raise ValueError('Cannot verify the wireframe for this construction')
    def wireframe(result):
        coordinates = {row['id']: tuple(round(float(v), 7) for v in row['coordinates'])
                       for row in result['wireframe']['points']}
        points = Counter(coordinates.values())
        edges = Counter(tuple(sorted((coordinates[row['source']], coordinates[row['target']])))
                        for row in result['wireframe']['edges'])
        return points, edges
    old_points, old_edges = wireframe(before)
    new_points, new_edges = wireframe(after)
    if any(new_points[point] < count for point, count in old_points.items()):
        raise ValueError('The new instance changes existing point geometry')
    if any(new_edges[edge] < count for edge, count in old_edges.items()):
        raise ValueError('The new instance changes existing line geometry')
    plan_id = hashlib.sha256(json.dumps([project, path, content_hash(source), target_symbol, alias, label,
                                          overrides, content_hash(proposed)], sort_keys=True).encode()).hexdigest()
    return {'plan_id': plan_id, 'source_hash': content_hash(source), 'source_path': path,
            'target_symbol': target_symbol, 'new_symbol': 'geometry.' + alias,
            'method': target['construction_name'], 'label': label, 'bindings': overrides,
            'block': block, 'proposed_source': proposed, 'proposed_hash': content_hash(proposed),
            'verification': {'compiled': True, 'indexed': True,
                             'existing_wireframe_preserved': True,
                             'added_points': sum(new_points.values()) - sum(old_points.values()),
                             'added_lines': sum(new_edges.values()) - sum(old_edges.values())},
            'connections_added': False, 'read_only': True}


def preview_group_between(root, index, payload):
    root = Path(root).resolve()
    project, path = payload.get('project'), payload.get('source_path')
    if not isinstance(project, str) or not isinstance(path, str) or not index.has_path(project, path):
        raise ValueError('Choose an MT file in the active project')
    if not path.startswith(f'User Library/{project}/'):
        raise ValueError('Only project MT files can receive a reusable group')
    source = payload.get('source')
    source = read_source(root / path) if source is None else source
    if not isinstance(source, str) or len(source) > 1_000_000:
        raise ValueError('MT source must be text smaller than 1 MB')
    graph = index.graph(project, path, source_override=source)
    if graph['revision']['index_status'] != 'Complete':
        raise ValueError('The current MT source cannot be fully indexed')
    from mtstudio.studio.project_places import in_parts
    template_path = payload.get('template_path')
    if not isinstance(template_path, str) or not index.has_path(project, template_path) or not (
            template_path.startswith(f'User Library/{project}/') and in_parts(template_path)):
        raise ValueError('Choose a reusable class in this project library')
    workspace = library_workspace(root, path, source_override=source, allowed_paths=index.allowed_paths(project))
    if workspace.get('compilation_error'):
        raise ValueError('The current MT source cannot be compiled: ' + workspace['compilation_error'])
    template = next((item for item in workspace['catalog']['templates'] if item['source_path'] == template_path
                     and item.get('method_signature')), None)
    if template is None:
        raise ValueError('The reusable class has no available method contract')
    method = {'qualified_name': qualified_name(root, root / template_path),
              'source_path': template_path, 'signature': template['method_signature']}
    providers = payload.get('providers')
    if not isinstance(providers, list) or len(providers) != 2 or any(
            not isinstance(symbol, str) or not re.fullmatch(r'geometry\.[A-Za-z_]\w*', symbol)
            for symbol in providers):
        raise ValueError('Choose two top-level rib providers')
    suggestion = suggest_group_between(graph, method, *providers)
    if suggestion['existing_instance']:
        raise ValueError(f'{suggestion["existing_instance"]} already connects these ribs')
    alias = payload.get('alias', suggestion['alias'])
    if not isinstance(alias, str) or not re.fullmatch(r'[A-Za-z_]\w*', alias):
        raise ValueError('New group name must be an MT identifier')
    if any(node['symbol_path'] == 'geometry.' + alias for node in graph['nodes']):
        raise ValueError('An MT object already uses that instance name')
    expected_hash = payload.get('source_hash')
    if expected_hash is not None and expected_hash != content_hash(source):
        raise ValueError('The MT draft changed; request a fresh construction plan')
    second = next(node for node in graph['nodes'] if node['symbol_path'] == providers[1])
    _, end, raw = _module_statement(source, second['construction_name'],
                                    providers[1].removeprefix('geometry.'))
    newline = '\r\n' if '\r\n' in source else '\n'
    indent = re.search(r'(?:^|\n)([ \t]*)module\s', raw).group(1)
    inner = indent + '  '
    label = payload.get('label', alias)
    if not isinstance(label, str) or not label.strip() or len(label) > 100:
        raise ValueError('Provide a short label for the new group')
    lines = [f'{indent}module {method["qualified_name"]} {alias} {{',
             f'{inner}label {json.dumps(label)};']
    lines.extend(f'{inner}{port} = {value};' for port, value in suggestion['bindings'].items())
    lines.append(indent + '};')
    block = newline.join(lines)
    proposed = source[:end] + newline + block + source[end:]
    old_outputs = [f'{suggestion["source_symbol"]}.{name}' for name in suggestion['outputs']]
    new_outputs = [f'geometry.{alias}.{name}' for name in suggestion['outputs']]
    proposed, assembly_symbol, assembly_members = _append_assembly_outputs(
        proposed, providers, new_outputs, old_outputs)
    proposed_workspace = library_workspace(root, path, source_override=proposed,
                                           allowed_paths=index.allowed_paths(project))
    if proposed_workspace.get('compilation_error'):
        raise ValueError('The proposed group does not compile: ' + proposed_workspace['compilation_error'])
    proposed_graph = index.graph(project, path, source_override=proposed)
    if proposed_graph['revision']['index_status'] != 'Complete' or not any(
            node['symbol_path'] == 'geometry.' + alias for node in proposed_graph['nodes']):
        raise ValueError('The proposed group cannot be fully indexed')
    new_node = next(node for node in proposed_graph['nodes'] if node['symbol_path'] == 'geometry.' + alias)
    for port, reference in suggestion['bindings'].items():
        if not any(binding['target_element_id'] == new_node['element_id']
                   and binding['target_slot'] == port
                   and binding['expression_text'].replace('geometryObjects.', 'geometry.', 1) == reference
                   and binding['resolution_status'] == 'Resolved'
                   for binding in proposed_graph['bindings']):
            raise ValueError(f'The new group input {port} is not bound to {reference}')
    if assembly_symbol:
        assembly = next(node for node in proposed_graph['nodes'] if node['symbol_path'] == assembly_symbol)
        for output in assembly_members:
            if not any(binding['target_element_id'] == assembly['element_id']
                       and binding['target_slot'] == 'members'
                       and binding['expression_text'].replace('geometryObjects.', 'geometry.', 1) == output
                       and binding['resolution_status'] == 'Resolved'
                       for binding in proposed_graph['bindings']):
                raise ValueError(f'{assembly_symbol} is not bound to {output}')
    def wireframe(result):
        if result.get('warnings'):
            raise ValueError('Cannot verify the wireframe for this construction')
        coordinates = {row['id']: tuple(round(float(v), 7) for v in row['coordinates'])
                       for row in result['wireframe']['points']}
        points = Counter(coordinates.values())
        edges = Counter(tuple(sorted((coordinates[row['source']], coordinates[row['target']])))
                        for row in result['wireframe']['edges'])
        return points, edges
    cases = [('defaults', {})]
    for parameter in workspace['geometry'].get('parameters', []):
        value = parameter.get('default_value')
        if not isinstance(value, (int, float)) or isinstance(value, bool) or parameter.get('editable') is False:
            continue
        delta = max(abs(value) * 0.1, 0.1 if parameter.get('type') == 'Ratio' else 0.001)
        high, low = parameter.get('maximum'), parameter.get('minimum')
        probe = value + delta
        if high is not None and probe > high:
            probe = value - delta
        if (low is not None and probe < low) or (high is not None and probe > high) or probe == value:
            continue
        cases.append((parameter.get('label') or parameter['id'], {parameter['id']: probe}))
    for case_name, values in cases:
        before = evaluate_point_line_recipe(workspace['geometry'], workspace['recipe'], workspace['catalog'], values)
        after = evaluate_point_line_recipe(proposed_workspace['geometry'], proposed_workspace['recipe'],
                                           proposed_workspace['catalog'], values)
        old_points, old_edges = wireframe(before)
        new_points, new_edges = wireframe(after)
        if any(new_points[point] < count for point, count in old_points.items()) or any(
                new_edges[edge] < count for edge, count in old_edges.items()):
            raise ValueError(f'The proposed group changes existing wireframe geometry for {case_name}')
        if sum(new_edges.values()) - sum(old_edges.values()) != 4:
            raise ValueError(f'The proposed group does not add four connecting lines for {case_name}')
    plan_id = hashlib.sha256(json.dumps([project, path, template_path, content_hash(source),
                                          index.source_set_hash(project, path, source), providers,
                                          alias, content_hash(proposed)], sort_keys=True).encode()).hexdigest()
    return {'plan_id': plan_id, 'source_hash': content_hash(source), 'source_path': path,
            'template_path': template_path, 'providers': providers, 'new_symbol': 'geometry.' + alias,
            'label': label,
            'input_map': suggestion['bindings'], 'outputs': new_outputs,
            'block': block, 'proposed_source': proposed, 'proposed_hash': content_hash(proposed),
            'verification': {'compiled': True, 'indexed': True, 'existing_wireframe_preserved': True,
                             'added_points': sum(new_points.values()) - sum(old_points.values()),
                             'added_lines': sum(new_edges.values()) - sum(old_edges.values()),
                             'parameter_cases': [name for name, _ in cases]},
            'assembly_membership_added': bool(assembly_symbol), 'assembly_symbol': assembly_symbol,
            'assembly_members_added': assembly_members,
            'read_only': True}
