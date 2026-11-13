"""Read-only checks for MT Method interface drafts and their consumers."""
from collections import defaultdict, deque
from pathlib import Path
import re

from kg2_methods import compile_catalog
from library_structure_inventory import dependency_batches
from mt_class_features import class_header
from mt_descriptor import parse_descriptor
from mt_iteration import validate_iterations
from mt_source_document import content_hash, read_source
from studio_library import source_path
from studio_library_workspace import evaluate_workspace, library_workspace


def method_interface(source):
    descriptor = parse_descriptor(source)
    contracts = descriptor['interfaces']
    if descriptor['metadata'].get('role') != 'Interface' or len(contracts) != 1 or contracts[0]['type'] != 'Method':
        raise ValueError('Choose an MT with one Method interface')
    fields = contracts[0]['fields']
    if not any(port['direction'] == 'output' for port in fields):
        raise ValueError('A Method interface requires an output')
    if len({port['id'] for port in fields}) != len(fields):
        raise ValueError('Use distinct input and output names in the Method interface')
    return descriptor


def port_changes(saved, proposed):
    def ports(descriptor):
        return {(port['direction'], port['id']): port['type'] for port in descriptor['interfaces'][0]['fields']}

    before, after = ports(saved), ports(proposed)
    return [{'direction': direction, 'name': name, 'before': before.get((direction, name)),
             'after': after.get((direction, name))}
            for direction, name in sorted(before.keys() | after.keys())
            if before.get((direction, name)) != after.get((direction, name))]


def dependent_models(saved_links, relative, draft_links=None):
    """Walk reverse links, retaining the saved impact set during rechecks."""
    reverse = defaultdict(list)
    for link in draft_links if draft_links is not None else saved_links:
        reverse[link['target_path']].append({'path': link['source_path'], 'kind': link.get('kind', 'Uses')})
    saved_reverse = defaultdict(set)
    for link in saved_links:
        saved_reverse[link['target_path']].add(link['source_path'])
    reasons = defaultdict(list)
    seen = {relative}
    queue = deque([relative])
    while queue:
        target = queue.popleft()
        consumers = saved_reverse[target].copy()
        for link in reverse[target]:
            path = link['path']
            if path == relative:
                continue
            reasons[path].append({'path': target, 'kind': link['kind']})
            consumers.add(path)
        for path in sorted(consumers):
            if path not in seen:
                seen.add(path)
                reasons.setdefault(path, [])
                queue.append(path)
    return reasons


def checked_interface_draft(path, source, expected_hash):
    saved = read_source(path)
    if content_hash(saved) != expected_hash:
        raise ValueError('The interface changed on disk. Reload it before continuing.')
    if not isinstance(source, str):
        raise ValueError('Provide the interface draft source')
    proposed = method_interface(source)
    if proposed['name'] != path.stem:
        raise ValueError('Keep the saved MT class name in the interface draft')
    return method_interface(saved), proposed


def preview_interface_impact(root, index, payload):
    root = Path(root).resolve()
    path = source_path(root, payload['source_path'])
    relative = path.relative_to(root).as_posix()
    source = payload['source']
    saved, proposed = checked_interface_draft(path, source, payload['content_hash'])
    changes = port_changes(saved, proposed)
    drafts = payload.get('drafts', {})
    if not isinstance(drafts, dict) or any(not isinstance(value, str) for value in drafts.values()):
        raise ValueError('Dependent drafts must map MT file paths to source text')
    saved_links = index.library_map()['links'] if changes or drafts else []
    saved_reasons = dependent_models(saved_links, relative)
    if drafts.keys() - saved_reasons.keys():
        raise ValueError('Only drafts for affected MT files can be checked here')
    reasons = dependent_models(saved_links, relative, index.library_map(drafts)['links']) if drafts else saved_reasons
    if not reasons:
        return {'changes': changes, 'models': []}

    overrides = {relative: source, **drafts}
    catalog = compile_catalog(root, source_overrides=overrides)
    problems = defaultdict(list)
    for problem in catalog['problems']:
        filename, _, message = problem.partition('.mt:')
        if message:
            filename = Path(filename + '.mt')
            if filename.is_absolute() and filename.is_relative_to(root):
                filename = filename.relative_to(root)
            problems[filename.as_posix()].append(message.strip())
    methods = defaultdict(list)
    for method in catalog['methods']:
        methods[method['source_path']].append(method)

    batches = dependency_batches([{'path': item, 'dependencies': [link['path'] for link in links]}
                                  for item, links in reasons.items()])
    results = {}
    for batch in batches:
        for item in batch['files']:
            result = {'source_path': item, 'references': reasons[item], 'draft': item in drafts,
                      'compilation': 'Passed', 'geometry': 'Not checked', 'diagnostics': []}
            results[item] = result
            blocked = [link['path'] for link in reasons[item]
                       if results.get(link['path'], {}).get('compilation') in {'Failed', 'Blocked'}]
            if blocked:
                result.update(compilation='Blocked', diagnostics=['Fix ' + ', '.join(sorted(set(blocked))) + ' first.'])
                if problems[item]:
                    result['diagnostics'].extend(problems[item])
                continue
            try:
                if problems[item]:
                    raise ValueError('\n'.join(problems[item]))
                for method in methods[item]:
                    if method.get('mt_body') is not None and not method.get('composite'):
                        validate_iterations(method, catalog)
            except ValueError as error:
                result.update(compilation='Failed', diagnostics=[str(error)])
                continue

            try:
                workspace = library_workspace(root, item, source_override=overrides[item] if item in overrides else read_source(root / item),
                                              compiled_catalog=catalog, source_overrides=overrides)
            except ValueError as error:
                result.update(compilation='Failed', diagnostics=[str(error)])
                continue
            if workspace['compilation_error']:
                result.update(compilation='Failed', diagnostics=[workspace['compilation_error']])
                continue
            error = workspace.get('evaluation_error')
            if workspace['definition_only']:
                result['geometry'] = 'No geometry declared'
            else:
                signature = workspace['entry'].get('method_signature') or {}
                if any(port['minimum'] > 0 for port in signature.get('geometry_inputs', [])):
                    result.update(geometry='Needs inputs', diagnostics=['Supply the required geometry inputs to evaluate this MT.'])
                    continue
                try:
                    evaluated = evaluate_workspace(workspace, {}) if not error else {}
                except ValueError as failure:
                    error = str(failure)
                    evaluated = {}
                if not error and workspace.get('wireframe') is None:
                    error = next((warning.removeprefix('Unresolved inputs: ') for warning in evaluated.get('warnings', [])
                                  if warning.startswith('Unresolved inputs: ')), None)
                if error:
                    needs_inputs = 'required binding' in error or 'missing input' in error.lower()
                    result.update(geometry='Needs inputs' if needs_inputs else 'Failed', diagnostics=[error])
                else:
                    wireframe = evaluated.get('wireframe', {})
                    result['geometry'] = ('Evaluated' if any(wireframe.get(key) for key in ('points', 'edges', 'curves', 'meshes'))
                                          else 'No preview geometry')
    return {'changes': changes, 'models': list(results.values())}


def ensure_interface_save_is_compatible(index, relative, saved, source):
    """Require a new class for a changed Method contract with existing consumers."""
    before, after = method_interface(saved), method_interface(source)
    if port_changes(before, after) and any(link['target_path'] == relative for link in index.library_map()['links']):
        raise ValueError('This Method interface has dependent MTs. Use Interface impact to preview the change or create a new interface version.')


def interface_version_source(path, source, expected_hash):
    """Name a sibling version and keep the draft's authored contract."""
    checked_interface_draft(path, source, expected_hash)
    match = re.fullmatch(r'(.*)V([1-9]\d*)', path.stem)
    stem = match[1] if match else path.stem
    version = int(match[2]) + 1 if match else 2
    existing = {child.name.casefold() for child in path.parent.iterdir()}
    while f'{stem}V{version}.mt'.casefold() in existing:
        version += 1
    name = f'{stem}V{version}'
    start, end = class_header(source).span('name')
    return path.with_name(name + '.mt'), source[:start] + name + source[end:]
