"""Preview and apply a verified, one-interval replacement with an MT group."""
from __future__ import annotations

import hashlib
import json
import re
import threading
import uuid
from collections import Counter
from pathlib import Path

from mtstudio.knowledge.mt_knowledge import KnowledgeIndex
from mtstudio.knowledge.mt_reuse_match import match_line_group
from mtstudio.language.mt_source_document import content_hash, mask, read_source, sections, statements
from mtstudio.language.point_line_evaluator import evaluate_point_line_recipe
from mtstudio.studio.studio_library_workspace import library_workspace
from mtstudio.studio.studio_source_editing import SOURCE_LOCK, save_source


_UNDO = {}
_UNDO_LOCK = threading.Lock()


def _geometry_statements(source):
    section = next((row for row in sections(source) if row['name'] == 'geometry'), None)
    if section is None:
        raise ValueError('The MT file has no geometry block')
    offset = section['open'] + 1
    rows = []
    for statement in statements(section['body']):
        rows.append((offset, offset + len(statement), statement))
        offset += len(statement)
    return rows


def _has_comment(value):
    clean = mask(value)
    return any(value[i:i + 2] in {'//', '/*'} and clean[i:i + 2] == '  '
               for i in range(len(value) - 1))


def _rewrite(source, candidate, qualified_name):
    outputs = candidate['output_map']
    old_to_new = {row['old_symbol']: row['replacement_reference'] for row in outputs}
    if len(old_to_new) != len(outputs) or len(outputs) != 4:
        raise ValueError('Expected four distinct rail outputs')
    if not re.fullmatch(r'[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+', qualified_name):
        raise ValueError('Invalid reusable class name')
    alias = candidate['candidate_id']
    if not re.fullmatch(r'[A-Za-z_]\w*', alias):
        raise ValueError('Invalid replacement instance name')
    old_names = {symbol.removeprefix('geometry.') for symbol in old_to_new}
    deletions = []
    for start, end, statement in _geometry_statements(source):
        clean = mask(statement)
        declaration = re.search(r'\bmodule\s+Geometry\.Curves\.TwoPointLine\s+([A-Za-z_]\w*)\s*\{', clean)
        if declaration and declaration.group(1) in old_names:
            if _has_comment(statement[declaration.start():]):
                raise ValueError('A rail declaration contains comments; edit this replacement in MT source')
            deletions.append((start, start + declaration.start(), end, declaration.group(1)))
    if {name for _, _, _, name in deletions} != old_names:
        raise ValueError('The candidate rails are not four unique top-level TwoPointLine declarations')
    newline = '\r\n' if '\r\n' in source else '\n'
    inputs = ''.join(f'{newline}      {name} = {value};' for name, value in candidate['input_map'].items())
    module = f'module {qualified_name} {alias} {{{newline}      label "{alias}";{inputs}{newline}    }};'
    first = min(declaration_start for _, declaration_start, _, _ in deletions)
    edits = [(declaration_start if declaration_start == first else statement_start, end,
              module if declaration_start == first else '')
             for statement_start, declaration_start, end, _ in deletions]
    clean = mask(source)
    replacement_counts = {}
    for old, new in old_to_new.items():
        found = list(re.finditer(r'(?<![\w.])' + re.escape(old) + r'(?![\w.])', clean))
        found = [match for match in found if not any(start <= match.start() < end for start, _, end, _ in deletions)]
        expected = len(next(row for row in outputs if row['old_symbol'] == old)['consumers'])
        if len(found) != expected:
            raise ValueError(f'{old} has {len(found)} source references but {expected} indexed consumers')
        replacement_counts[old] = len(found)
        edits.extend((match.start(), match.end(), new) for match in found)
    result = source
    for start, end, replacement in sorted(edits, key=lambda item: item[0], reverse=True):
        result = result[:start] + replacement + result[end:]
    if any(re.search(r'(?<![\w.])' + re.escape(old) + r'(?![\w.])', mask(result)) for old in old_to_new):
        raise ValueError('An old rail reference remains after rewriting')
    return result, replacement_counts


def _wireframe_signature(wireframe):
    points = {row['id']: tuple(round(float(value), 7) for value in row['coordinates'])
              for row in wireframe.get('points', [])}
    edges = Counter()
    for row in wireframe.get('edges', []):
        if row['source'] not in points or row['target'] not in points:
            raise ValueError('Wireframe edge has an unresolved point')
        ends = tuple(sorted((points[row['source']], points[row['target']])))
        edges[ends] += 1
    return Counter(points.values()), edges


def _evaluate(workspace, values=None):
    result = evaluate_point_line_recipe(workspace['geometry'], workspace['recipe'], workspace['catalog'], values or {})
    if result.get('warnings'):
        raise ValueError('Wireframe evaluation reported: ' + '; '.join(result['warnings']))
    return result['wireframe']


def _geometry_ids(workspace, symbols):
    wanted = set(symbols)
    return sorted(row['id'] for row in workspace['geometry']['geometry_objects']
                  if 'geometry.' + str(row.get('definition', {}).get('mt_symbol', '')).removeprefix('geometry.') in wanted)


def _parameter_cases(workspace):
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
    return cases


def preview_reuse(root, index: KnowledgeIndex, payload):
    from mtstudio.studio.project_places import in_parts
    root = Path(root).resolve()
    project, path, template = payload.get('project'), payload.get('source_path'), payload.get('template_path')
    if not all(isinstance(value, str) for value in (project, path, template)):
        raise ValueError('Choose a project, MT file, and reusable class')
    if not index.has_path(project, path) or not index.has_path(project, template):
        raise ValueError('MT file or reusable class is outside the active project')
    if not template.startswith(f'User Library/{project}/') or not in_parts(template):
        raise ValueError('Choose a reusable class in this project library')
    source = payload.get('source')
    if source is None:
        source = read_source(root / path)
    if not isinstance(source, str) or len(source) > 1_000_000:
        raise ValueError('MT source must be text smaller than 1 MB')
    candidate_id = payload.get('candidate_id')
    if not isinstance(candidate_id, str) or not re.fullmatch(r'[A-Za-z_]\w*', candidate_id):
        raise ValueError('Choose one matching interval')
    matches = match_line_group(index, project, path, template, source)
    candidate = next((row for row in matches['candidates'] if row['candidate_id'] == candidate_id), None)
    if candidate is None:
        raise ValueError('The selected interval is no longer a matching construction')
    model_graph = index.graph(project, path, source_override=source)
    seed_symbol = matches['existing_instances'][0]
    seed_node = next(node for node in model_graph['nodes'] if node['symbol_path'] == seed_symbol)
    seed_inputs = {row['target_slot']: row['expression_text'] for row in model_graph['bindings']
                   if row['target_element_id'] == seed_node['element_id'] and row['source_element_id']
                   and row['parent_binding_id'] is None}
    qualified = index.graph(project, template)['class']['qualified_name']
    proposed, reference_counts = _rewrite(source, candidate, qualified)
    original_workspace = library_workspace(root, path, source_override=source)
    proposed_workspace = library_workspace(root, path, source_override=proposed)
    if proposed_workspace.get('compilation_error'):
        raise ValueError('Proposed MT does not compile: ' + proposed_workspace['compilation_error'])
    verified_cases = []
    for name, values in _parameter_cases(original_workspace):
        before_points, before_edges = _wireframe_signature(_evaluate(original_workspace, values))
        after_points, after_edges = _wireframe_signature(_evaluate(proposed_workspace, values))
        if (before_points, before_edges) != (after_points, after_edges):
            raise ValueError(f'Proposed reuse changes the point-line wireframe for {name}')
        verified_cases.append(name)
    proposed_graph = index.graph(project, path, source_override=proposed)
    if proposed_graph['revision']['index_status'] != 'Complete':
        raise ValueError('Proposed MT cannot be fully indexed')
    old_symbols = [row['old_symbol'] for row in candidate['output_map']]
    new_symbols = [row['replacement_reference'] for row in candidate['output_map']]
    proposed_symbols = {node['symbol_path'] for node in proposed_graph['nodes']}
    if any(symbol in proposed_symbols for symbol in old_symbols) or f'geometry.{candidate_id}' not in proposed_symbols:
        raise ValueError('Proposed MT still contains old rails or lacks the reusable instance')
    proposed_nodes = {node['element_id']: node['symbol_path'] for node in proposed_graph['nodes']}
    for output in candidate['output_map']:
        for consumer in output['consumers']:
            if not any(proposed_nodes.get(binding['target_element_id']) == consumer['target']
                       and binding['target_slot'] == consumer['slot']
                       and binding['position'] == consumer['position']
                       and binding['expression_text'].replace('geometryObjects.', 'geometry.', 1) == output['replacement_reference']
                       and binding['resolution_status'] == 'Resolved'
                       for binding in proposed_graph['bindings']):
                raise ValueError(f'{consumer["target"]} is not bound to {output["replacement_reference"]}')
    providers = candidate['providers']
    consumers = sorted({row['target'] for output in candidate['output_map'] for row in output['consumers']})
    geometry_ids = _geometry_ids(original_workspace, old_symbols)
    input_geometry_ids = _geometry_ids(original_workspace, candidate['input_map'].values())
    if len(geometry_ids) != len(old_symbols):
        raise ValueError('Could not map each old rail to one 3D object')
    proposed_hash = content_hash(proposed)
    plan_id = hashlib.sha256(json.dumps([project, path, template, candidate_id, matches['source_hash'],
                                          matches['source_set_hash'], matches['template_hash'], proposed_hash], separators=(',', ':')).encode()).hexdigest()
    steps = [
        {'id': 'inputs', 'title': 'Keep the rib providers', 'detail': f'Following {seed_symbol}, bind existing corner points to the reusable class.',
         'symbols': providers + sorted(set(candidate['input_map'].values())), 'geometry_ids': input_geometry_ids, 'effect': 'keep'},
        {'id': 'instance', 'title': 'Create the reusable instance', 'detail': f'Create {candidate_id} with eight Point bindings.',
         'symbols': [f'geometry.{candidate_id}'] + new_symbols, 'geometry_ids': geometry_ids, 'effect': 'add'},
        {'id': 'rewire', 'title': 'Reconnect consumers', 'detail': 'Replace each old rail reference with the matching exposed output.',
         'symbols': old_symbols + new_symbols + consumers, 'geometry_ids': geometry_ids, 'effect': 'change'},
        {'id': 'remove', 'title': 'Remove redundant rails', 'detail': 'Delete four direct TwoPointLine declarations; preserve all ribs and points.',
         'symbols': old_symbols, 'geometry_ids': geometry_ids, 'effect': 'remove'},
        {'id': 'verify', 'title': 'Verify the model', 'detail': f'Compiled; {sum(before_points.values())} points and {sum(before_edges.values())} line segments unchanged across {len(verified_cases)} parameter cases.',
         'symbols': old_symbols + new_symbols, 'geometry_ids': geometry_ids, 'effect': 'verify'},
    ]
    return {'plan_id': plan_id, 'project': project, 'source_path': path, 'template_path': template,
            'candidate_id': candidate_id, 'source_hash': matches['source_hash'],
            'source_set_hash': matches['source_set_hash'], 'template_hash': matches['template_hash'],
            'seed_instance': seed_symbol, 'seed_inputs': seed_inputs,
            'proposed_source': proposed, 'proposed_hash': proposed_hash, 'steps': steps,
            'input_map': candidate['input_map'], 'output_map': candidate['output_map'],
            'removed_symbols': old_symbols, 'preserved_symbols': providers,
            'reference_counts': reference_counts,
            'verification': {'compiled': True, 'indexed': True, 'wireframe_equal': True,
                             'points': sum(before_points.values()), 'lines': sum(before_edges.values()),
                             'parameter_cases': verified_cases},
            'read_only': True}


def apply_reuse(root, index: KnowledgeIndex, payload):
    if not payload.get('approved') or not isinstance(payload.get('plan_id'), str):
        raise ValueError('Review and approve the exact plan before applying it')
    with SOURCE_LOCK:
        plan = preview_reuse(root, index, payload)
        if plan['plan_id'] != payload['plan_id']:
            raise ValueError('The plan changed; preview it again before applying')
        saved = read_source(Path(root) / plan['source_path'])
        if content_hash(saved) != plan['source_hash']:
            raise ValueError('Save or discard the current MT draft before applying a reuse plan')
        workspace = save_source(root, plan['source_path'], plan['proposed_source'], plan['source_hash'])
        index.sync(plan['project'])
        undo_id = uuid.uuid4().hex
        with _UNDO_LOCK:
            _UNDO[undo_id] = (str(Path(root).resolve()), plan['project'], plan['source_path'],
                              content_hash(plan['proposed_source']), workspace['backup'])
        return {'source_path': plan['source_path'], 'applied_plan_id': plan['plan_id'],
                'content_hash': content_hash(plan['proposed_source']), 'workspace': workspace,
                'backup': workspace.get('backup'), 'undo_id': undo_id, 'verification': plan['verification']}


def undo_reuse(root, index: KnowledgeIndex, payload):
    undo_id = payload.get('undo_id')
    if not isinstance(undo_id, str):
        raise ValueError('Choose an applied reuse plan to undo')
    with SOURCE_LOCK:
        with _UNDO_LOCK:
            receipt = _UNDO.get(undo_id)
        if not receipt or receipt[:3] != (str(Path(root).resolve()), payload.get('project'), payload.get('source_path')):
            raise ValueError('This undo receipt is unavailable or belongs to another MT file')
        _, project, path, applied_hash, backup_path = receipt
        if not index.has_path(project, path):
            raise ValueError('MT file is outside the active project')
        backup = Path(backup_path).resolve()
        backup_root = Path(root).resolve().parent / 'output' / 'backups'
        if not backup.is_relative_to(backup_root.resolve()) or not backup.is_file():
            raise ValueError('The approved MT backup is unavailable')
        if content_hash(read_source(Path(root) / path)) != applied_hash:
            raise ValueError('The MT file changed after this plan was applied; undo it manually from the backup')
        workspace = save_source(root, path, read_source(backup), applied_hash)
        index.sync(project)
        with _UNDO_LOCK:
            _UNDO.pop(undo_id, None)
        return {'source_path': path, 'content_hash': content_hash(workspace['source']),
                'workspace': workspace, 'backup': workspace.get('backup')}
