"""Read-only completion suggestions from library topology and project geometry."""

from __future__ import annotations

from collections import defaultdict

from mtstudio.language.mt_index_extract import reference_paths
from mtstudio.studio.chat.construction import plan_construction


def _closed_loops(edges: dict[str, tuple[str, str]], length: int, seed_points: set[str]):
    """Find small simple edge loops; a library profile determines the length."""
    adjacent = defaultdict(list)
    for line, (start, end) in edges.items():
        if start != end:
            adjacent[start].append((end, line))
            adjacent[end].append((start, line))
    found = {}

    def walk(start, point, points, lines):
        if len(found) >= 500:
            return
        for neighbor, line in adjacent[point]:
            if line in lines:
                continue
            if neighbor == start:
                if len(lines) + 1 == length and len(points) == length:
                    key = tuple(sorted((*lines, line)))
                    found[key] = tuple(sorted(points))
            elif len(lines) + 1 < length and neighbor not in points:
                walk(start, neighbor, (*points, neighbor), (*lines, line))

    for point in sorted(seed_points & adjacent.keys()):
        walk(point, point, (point,), ())
        if len(found) >= 500:
            break
    return found


def trace_geometry_completion(index, context: dict, request: str):
    """Back-chain selected points/lines into existing loops matching a method output."""
    plan = plan_construction(index.root, context, request)
    methods = plan['methods']
    if len(methods) != 1:
        raise ValueError('Name one library method before tracing missing geometry')
    method = methods[0]
    library = index.graph(context['project'], method['source_path'])
    library_nodes = {node['element_id']: node for node in library['nodes']}
    output = method['signature']['output'] or {}
    # The profile is where the output says it comes from: `output Profile profile source declarations.profile` puts it in declarations,
    # and its members may be written bare (members [bottomEdge, ...]) and be modules of an algorithm rather than geometry objects.
    profile_symbol = (output.get('source_namespace') or 'geometry') + '.' + (output.get('source') or output.get('name') or '')
    sections = ('geometry', 'algorithm', 'declarations')
    by_name = {}
    for node in library['nodes']:
        section, _, name = node['symbol_path'].partition('.')
        if section in sections and '.' not in name:
            by_name.setdefault(name, []).append(node)

    def member_node(expression):
        name = expression.strip().rsplit('.', 1)[-1]
        found = [node for node in by_name.get(name, []) if node['kind'] in {'GeometryObject', 'Module'}]
        return found[0] if len(found) == 1 else None

    member_lines = {
        binding['expression_text'] for binding in library['bindings']
        if library_nodes[binding['target_element_id']]['symbol_path'] == profile_symbol
        and binding['kind'] == 'Membership'
    }
    members = [member_node(expression) for expression in member_lines]
    is_line = lambda node: node is not None and (node.get('mt_type') == 'Line' or node.get('construction_name') == 'Geometry.Curves.TwoPointLine')
    if (output.get('type') != 'Profile' or not 3 <= len(member_lines) <= 8 or not all(is_line(node) for node in members)):
        raise ValueError('This method has no indexed closed line profile to complete')

    graph = context['graph']
    nodes = {node['symbol_path']: node for node in graph['nodes']}
    objects = context['_geometry']['geometry_objects']
    symbols = {}
    for item in objects:
        name = item.get('definition', {}).get('mt_symbol')
        if name:
            symbols[item['id']] = name if name.startswith('geometry.') else 'geometry.' + name

    edges = {}
    for item in objects:
        if item.get('type') != 'Line' or item['id'] not in symbols:
            continue
        definition = item.get('definition') or {}
        start, end = (symbols.get(definition.get(key)) for key in ('start_point_id', 'end_point_id'))
        if start and end:
            edges[symbols[item['id']]] = (start, end)

    selected = context['selected_symbols'] or ([context['selected_symbol']] if context['selected_symbol'] else [])
    selected = list(dict.fromkeys(selected))
    selected_lines = {symbol for symbol in selected if nodes[symbol]['mt_type'] == 'Line'}
    selected_points = {symbol for symbol in selected if nodes[symbol]['mt_type'] == 'Point'}
    inferred_points = {point for line in selected_lines if line in edges for point in edges[line]}
    unsupported = [symbol for symbol in selected if symbol not in selected_lines | selected_points]
    disconnected = sorted(selected_lines - edges.keys())
    seeds = selected_points | {point for line in selected_lines if line in edges for point in edges[line]}
    loops = (_closed_loops(edges, len(member_lines), seeds)
             if selected_lines or selected_points else {})
    candidates = []
    for lines, points in loops.items():
        line_set, point_set = set(lines), set(points)
        matched_lines = selected_lines & line_set
        matched_points = selected_points & point_set
        if not matched_lines and not matched_points:
            continue
        explained = line_set | point_set
        inferred = {point for line in matched_lines for point in edges[line]}
        candidates.append({
            'lines': list(lines), 'points': list(points),
            'matched_lines': sorted(matched_lines),
            'matched_points': sorted(matched_points),
            'outside_selection': [symbol for symbol in selected if symbol not in explained],
            'inferred_points': sorted(inferred - selected_points),
            'missing_lines': sorted(line_set - matched_lines),
            'missing_points': sorted(point_set - matched_points - inferred),
            'support': len(matched_lines) * 2 + len(matched_points),
        })
    if candidates:
        strongest = max(row['support'] for row in candidates)
        candidates = [row for row in candidates if row['support'] == strongest]
    candidates.sort(key=lambda row: (len(row['outside_selection']),
                                      len(row['missing_lines']) + len(row['missing_points']), row['lines']))
    if not selected:
        selection_status = 'empty'
    elif not candidates:
        selection_status = 'unmatched'
    elif len(candidates) > 1:
        selection_status = 'ambiguous'
    elif candidates[0]['outside_selection']:
        selection_status = 'mixed'
    elif candidates[0]['missing_lines'] or candidates[0]['missing_points']:
        selection_status = 'incomplete'
    else:
        selection_status = 'complete'

    # Producer inputs and authored expressions explain why each suggested object exists.
    recipe_methods = {item['id']: item for item in context['_recipe']['methods']}
    nodes_by_id = {node['element_id']: node for node in graph['nodes']}
    assignments = defaultdict(list)
    for binding in graph['bindings']:
        if binding['kind'] != 'Assignment':
            continue
        target = nodes_by_id.get(binding['target_element_id'])
        if target:
            key = ''.join(character for character in target['symbol_path'].rsplit('.', 1)[-1].lower()
                          if character.isalnum())
            assignments[key].append(binding['expression_text'])
    dependency_map = {}
    for item in objects:
        symbol = symbols.get(item['id'])
        if not symbol:
            continue
        producer = recipe_methods.get((item.get('definition') or {}).get('evaluated_by_method'))
        if not producer:
            continue
        inputs = [symbols[reference] for values in producer.get('inputs', {}).values()
                  for reference in values if reference in symbols]
        module_name = ''.join(character for character in producer['id'].lower() if character.isalnum())
        expressions = assignments[module_name]
        references = sorted({ref for expr in expressions for ref in reference_paths(expr)
                             if ref.startswith(('configuration.', 'geometry.'))})
        dependency_map[symbol] = {'inputs': sorted(set(inputs)), 'references': references}

    visible = candidates[:5]
    related = {symbol for row in visible for symbol in (*row['missing_lines'], *row['missing_points'])}
    return {
        'method': method['qualified_name'],
        'output_type': output['type'],
        'required_line_count': len(member_lines),
        'selected_symbols': selected,
        'selection_status': selection_status,
        'inferred_points': sorted(inferred_points),
        'unsupported_symbols': unsupported,
        'disconnected_lines': disconnected,
        'candidates': visible,
        'candidate_count': len(candidates),
        'dependencies': {symbol: dependency_map.get(symbol, {'inputs': [], 'references': []})
                         for symbol in sorted(related)},
        'source_hash': context['source_hash'],
        'source_changed': False,
        'executable_plan': False,
    }
