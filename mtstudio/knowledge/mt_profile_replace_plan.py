"""Preview replacing a selected, axis-aligned four-line loop with RectangleProfile2."""
from __future__ import annotations

import re
import difflib
from collections import Counter
from pathlib import Path

from mtstudio.knowledge.mt_reuse_plan import _evaluate, _geometry_statements, _has_comment, _parameter_cases, _wireframe_signature
from mtstudio.language.mt_source_document import content_hash, mask, read_source, sections
from mtstudio.language.point_line_evaluator import PLANE_AXES
from mtstudio.studio.chat.service import ChatService
from mtstudio.studio.chat.completion import trace_geometry_completion
from mtstudio.studio.studio_library_workspace import library_workspace


METHOD = 'Geometry.Profiles.RectangleProfile2'


def _rectangle(points, edges):
    """Identify the template's base-left/right and top-right/left from point coordinates."""
    positions = {row['id']: row['coordinates'] for row in points}
    if len(positions) != 4:
        raise ValueError('Select one loop with four distinct corner points')
    tolerance = 1e-7
    for plane, (u, v, fixed) in PLANE_AXES.items():
        fixed_values = [xyz[fixed] for xyz in positions.values()]
        us = sorted({round(xyz[u], 7) for xyz in positions.values()})
        vs = sorted({round(xyz[v], 7) for xyz in positions.values()})
        if (max(fixed_values) - min(fixed_values) > tolerance or len(us) != 2 or len(vs) != 2
                or us[1] - us[0] <= tolerance or vs[1] - vs[0] <= tolerance):
            continue
        corners = {}
        for symbol, xyz in positions.items():
            key = (0 if abs(xyz[u] - us[0]) <= tolerance else 1,
                   0 if abs(xyz[v] - vs[0]) <= tolerance else 1)
            if abs(xyz[u] - us[key[0]]) > tolerance or abs(xyz[v] - vs[key[1]]) > tolerance:
                break
            corners[key] = symbol
        if len(corners) != 4:
            continue
        expected = [(corners[(0, 0)], corners[(1, 0)]),
                    (corners[(1, 0)], corners[(1, 1)]),
                    (corners[(1, 1)], corners[(0, 1)]),
                    (corners[(0, 1)], corners[(0, 0)])]
        by_ends = {frozenset(pair): line for line, pair in edges.items()}
        if all(frozenset(pair) in by_ends for pair in expected):
            return plane, corners, dict(zip(('bottomEdge', 'rightEdge', 'topEdge', 'leftEdge'),
                                            (by_ends[frozenset(pair)] for pair in expected)))
    raise ValueError('The selected loop is not an axis-aligned rectangle on XY, XZ, or YZ')


def _point_expressions(source, symbols):
    """Trace authored PointXYZ/PointOffset bindings without reading evaluated numbers."""
    module_for = {}
    assignments = {}
    for _, _, raw in _geometry_statements(source):
        clean = mask(raw)
        declaration = re.search(r'\bmodule\s+Geometry\.Points\.(PointXYZ|PointOffset)\s+([A-Za-z_]\w*)\s*=\s*geometry\.([A-Za-z_]\w*)\s*;', clean)
        if declaration:
            module_for['geometry.' + declaration.group(3)] = (declaration.group(1), declaration.group(2))
        assignment = re.search(r'\b([A-Za-z_]\w*)\.(x|y|z|dx|dy|dz|referencePoint)\s*=\s*([^;]+);', clean)
        if assignment:
            assignments[(assignment.group(1), assignment.group(2))] = raw[assignment.start(3):assignment.end(3)].strip()
    resolved = {}

    def resolve(symbol, visiting):
        if symbol in resolved:
            return resolved[symbol]
        if symbol in visiting or symbol not in module_for:
            raise ValueError(f'{symbol} has no supported, acyclic PointXYZ or PointOffset producer')
        kind, alias = module_for[symbol]
        if kind == 'PointXYZ':
            values = [assignments.get((alias, axis)) for axis in 'xyz']
        else:
            reference = assignments.get((alias, 'referencePoint'))
            if not reference or not re.fullmatch(r'geometry\.[A-Za-z_]\w*', reference):
                raise ValueError(f'{symbol} has no unambiguous PointOffset reference')
            base = resolve(reference, visiting | {symbol})
            offsets = [assignments.get((alias, 'd' + axis)) for axis in 'xyz']
            values = [f'({coordinate}) + ({delta})' if delta else None
                      for coordinate, delta in zip(base, offsets)]
        if any(not value for value in values):
            raise ValueError(f'{symbol} has incomplete point method bindings')
        resolved[symbol] = values
        return values

    return {symbol: resolve(symbol, set()) for symbol in symbols}


def _rewrite(source, old_to_new, bindings, alias):
    """Edit only understood MT statements; preserve every original point and comment."""
    old_names = {symbol.removeprefix('geometry.') for symbol in old_to_new}
    edits, line_modules = [], set()
    statements = _geometry_statements(source)
    for start, end, raw in statements:
        clean = mask(raw)
        line = re.search(r'\bobject\s+Line\s+([A-Za-z_]\w*)\s*\{', clean)
        module = re.search(r'\bmodule\s+Geometry\.Curves\.TwoPointLine\s+([A-Za-z_]\w*)\s*=\s*geometry\.([A-Za-z_]\w*)\s*;', clean)
        if line and line.group(1) in old_names:
            if _has_comment(raw):
                raise ValueError('A selected line contains comments; edit this replacement in MT source')
            edits.append((start, end, ''))
        elif module and module.group(2) in old_names:
            if _has_comment(raw):
                raise ValueError('A selected line method contains comments; edit this replacement in MT source')
            line_modules.add(module.group(1))
            edits.append((start, end, ''))
    if len([1 for _, _, replacement in edits if not replacement]) != len(old_names) * 2:
        raise ValueError('Each selected line must have one direct Line object and one TwoPointLine method')
    for start, end, raw in statements:
        clean = mask(raw)
        assignment = re.search(r'\b([A-Za-z_]\w*)\.(startPoint|endPoint)\s*=', clean)
        if assignment and assignment.group(1) in line_modules:
            if _has_comment(raw):
                raise ValueError('A selected line binding contains comments; edit this replacement in MT source')
            edits.append((start, end, ''))
    if len(line_modules) != 4:
        raise ValueError('The four selected lines do not have unique direct producer methods')

    # The currently supported consumer is assembly membership. Other references
    # are refused below rather than silently rewired by a text-wide substitution.
    replacement_counts = Counter()
    for start, end, raw in statements:
        if any(a == start for a, _, _ in edits):
            continue
        clean = mask(raw)
        declaration = re.search(r'\b(?:object\s+GeometricAssembly|module\s+Geometry\.Assembly\.GeometryGroup)\b', clean)
        members = re.search(r'\bmembers\s*=?\s*\[([^\]]*)\]', clean, re.S)
        if not declaration or not members:
            continue
        if _has_comment(raw[members.start(1):members.end(1)]):
            raise ValueError('Assembly members contain comments; edit this replacement in MT source')
        for old, new in old_to_new.items():
            short = old.removeprefix('geometry.')
            pattern = re.compile(r'(?<![\w.])(?:geometry\.)?' + re.escape(short) + r'(?![\w.])')
            for match in pattern.finditer(clean, members.start(1), members.end(1)):
                edits.append((start + match.start(), start + match.end(), new))
                replacement_counts[old] += 1
    if any(not replacement_counts[symbol] for symbol in old_to_new):
        raise ValueError('Each selected line must belong to a recognized assembly')

    geometry = next(row for row in sections(source) if row['name'] == 'geometry')
    newline = '\r\n' if '\r\n' in source else '\n'
    block = newline.join([f'    module {METHOD} {alias} {{',
                          f'      label "{alias}";',
                          *(f'      {port} = {value};' for port, value in bindings.items()),
                          '    };'])
    edits.append((geometry['end'] - 1, geometry['end'] - 1, newline + block + newline + '  '))
    proposed = source
    for start, end, value in sorted(edits, key=lambda item: item[0], reverse=True):
        proposed = proposed[:start] + value + proposed[end:]
    if any(re.search(r'(?<![\w.])(?:geometry\.)?' + re.escape(symbol.removeprefix('geometry.')) + r'(?![\w.])', mask(proposed))
           for symbol in old_to_new):
        raise ValueError('Other references to a selected line remain; this replacement needs a manual source edit')
    return proposed, block, dict(replacement_counts)


def preview_profile_replacement(root, index, payload):
    """Build a read-only draft only after topology, compilation, and wireframe checks."""
    project, path = payload.get('project'), payload.get('source_path')
    if not isinstance(project, str) or not isinstance(path, str) or path not in index.allowed_paths(project):
        raise ValueError('Choose a current project MT file')
    if not path.startswith(f'User Library/{project}/'):
        raise ValueError('Only project MT files can receive a profile replacement')
    source = payload.get('source')
    source = read_source(Path(root) / path) if source is None else source
    if not isinstance(source, str) or len(source) > 1_000_000:
        raise ValueError('MT source must be text smaller than 1 MB')
    if payload.get('source_hash') != content_hash(source):
        raise ValueError('The MT source changed; review the loop again')
    selected = payload.get('selected_symbols')
    if not isinstance(selected, list) or len(selected) != 8:
        raise ValueError('Select all four lines and four corner points before preview')
    context = ChatService(root, index=index).context({**payload, 'selected_symbols': selected})
    review = trace_geometry_completion(index, context, 'Use RectangleProfile2 instead of these lines')
    if review['selection_status'] != 'complete' or review['candidate_count'] != 1:
        raise ValueError('The selected geometry is not one unambiguous complete profile loop')
    candidate = review['candidates'][0]
    workspace = library_workspace(root, path, source_override=source, allowed_paths=index.allowed_paths(project))
    objects = workspace['geometry']['geometry_objects']
    symbols = {'geometry.' + item['definition']['mt_symbol']: item['id'] for item in objects
               if item.get('definition', {}).get('mt_symbol')}
    evaluated = _evaluate(workspace)
    point_values = {item['id']: item for item in evaluated['points']}
    points = [{'id': symbol, 'coordinates': point_values[symbols[symbol]]['coordinates']}
              for symbol in candidate['points']]
    line_objects = {symbol: next(item for item in objects if item['id'] == symbols[symbol])
                    for symbol in candidate['lines']}
    by_id = {value: key for key, value in symbols.items()}
    edges = {symbol: (by_id[obj['definition']['start_point_id']],
                      by_id[obj['definition']['end_point_id']]) for symbol, obj in line_objects.items()}
    plane, corners, matched = _rectangle(points, edges)
    occupied = {node['symbol_path'] for node in context['graph']['nodes']}
    ordinal = 1
    while f'geometry.rectangleProfile_reuse_{ordinal}' in occupied:
        ordinal += 1
    alias = payload.get('alias') or f'rectangleProfile_reuse_{ordinal}'
    if not isinstance(alias, str) or not re.fullmatch(r'[A-Za-z_]\w*', alias):
        raise ValueError('The profile instance name must be an MT identifier')
    if 'geometry.' + alias in occupied:
        raise ValueError('That profile instance name already exists')
    u, v, _ = PLANE_AXES[plane]
    base, right, top = (corners[key] for key in ((0, 0), (1, 0), (0, 1)))
    expressions = _point_expressions(source, (base, right, top))
    bindings = {'plane': f'"{plane}"', 'lx': '0 m', 'ly': '0 m', 'lz': '0 m',
                'ox': expressions[base][0], 'oy': expressions[base][1],
                'oz': expressions[base][2], 'cx': '0.5', 'cy': '0.5', 'cz': '0.5'}
    for axis, low, high in ((u, base, right), (v, base, top)):
        bindings[('lx', 'ly', 'lz')[axis]] = f'({expressions[high][axis]}) - ({expressions[low][axis]})'
    old_to_new = {old: f'geometry.{alias}.{port}' for port, old in matched.items()}
    proposed, block, counts = _rewrite(source, old_to_new, bindings, alias)
    proposed_workspace = library_workspace(root, path, source_override=proposed,
                                           allowed_paths=index.allowed_paths(project))
    if proposed_workspace.get('compilation_error'):
        raise ValueError('The proposed replacement does not compile: ' + proposed_workspace['compilation_error'])
    checked = []
    for name, values in _parameter_cases(workspace):
        before_points, before_lines = _wireframe_signature(_evaluate(workspace, values))
        after_points, after_lines = _wireframe_signature(_evaluate(proposed_workspace, values))
        additional_points = after_points - before_points
        if (before_lines != after_lines or sum(additional_points.values()) != 4
                or any(count > before_points[point] for point, count in additional_points.items())
                or any(after_points[point] < count for point, count in before_points.items())):
            raise ValueError(f'The proposed profile changes the wireframe for {name}')
        checked.append(name)
    graph = index.graph(project, path, source_override=proposed)
    if graph['revision']['index_status'] != 'Complete':
        raise ValueError('The proposed MT cannot be fully indexed')
    graph_symbols = {row['symbol_path'] for row in graph['nodes']}
    if f'geometry.{alias}' not in graph_symbols or any(old in graph_symbols for old in old_to_new):
        raise ValueError('The proposed profile or removed lines are not reflected in the knowledge graph')
    for old, new in old_to_new.items():
        resolved = sum(row['expression_text'].replace('geometryObjects.', 'geometry.', 1) == new
                       and row['resolution_status'] == 'Resolved' for row in graph['bindings'])
        if resolved != counts[old]:
            raise ValueError(f'The proposed graph has unresolved consumers for {old}')
    new_outputs = list(old_to_new.values())
    steps = [
        {'id': 'inputs', 'title': 'Keep the corner points', 'detail': 'Existing point producers and their configuration bindings remain.',
         'symbols': candidate['points'], 'effect': 'keep'},
        {'id': 'instance', 'title': 'Add RectangleProfile2', 'detail': f'Create {alias} on the {plane} plane with traced bindings.',
         'symbols': candidate['points'], 'effect': 'add'},
        {'id': 'rewire', 'title': 'Reconnect the assembly', 'detail': 'Use the profile edge outputs wherever the four old lines were members.',
         'symbols': list(old_to_new) + new_outputs, 'effect': 'change'},
        {'id': 'remove', 'title': 'Remove redundant lines', 'detail': 'Delete only the four direct line objects and their producer methods.',
         'symbols': list(old_to_new), 'effect': 'remove'},
        {'id': 'verify', 'title': 'Verify the wireframe', 'detail': f'Identical lines in {len(checked)} parameter cases; the profile adds four coincident points.',
         'symbols': candidate['points'] + list(old_to_new), 'effect': 'verify'},
    ]
    diff = ''.join(difflib.unified_diff(source.splitlines(keepends=True), proposed.splitlines(keepends=True),
                                        fromfile=path, tofile=f'{path} (draft)'))
    return {'source_path': path, 'source_hash': content_hash(source),
            'proposed_source': proposed, 'proposed_hash': content_hash(proposed),
            'label': alias, 'block': block, 'method': METHOD, 'plane': plane,
            'bindings': bindings, 'output_map': old_to_new, 'steps': steps, 'diff': diff,
            'removed_symbols': list(old_to_new), 'preserved_symbols': candidate['points'],
            'reference_counts': counts,
            'verification': {'compiled': True, 'indexed': True, 'wireframe_equal': True,
                             'parameter_cases': checked}, 'read_only': True}
