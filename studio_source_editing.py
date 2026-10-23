"""Edit the authored library document; evaluation never creates a second MT file."""
from __future__ import annotations

import os
import copy
import re
import shutil
import tempfile
import threading
from datetime import datetime
from pathlib import Path

from kg2_methods import compile_catalog
from mt_model_source import model_source
from mt_source_document import content_hash, mask, patch_parameters, read_source, replace_section, sections, statements, identity_block, migrate_source, require_local_frame
from studio_library import source_path
from studio_library_workspace import library_workspace
from studio_model_editing import source_map
from mt_diagram_annotations import patch_diagram, workspace_positions

SOURCE_LOCK = threading.RLock()


def _has_comment(source: str) -> bool:
    index = 0
    while index < len(source):
        if source[index] == '"':
            index += 1
            while index < len(source) and source[index] != '"':
                index += 2 if source[index] == '\\' else 1
        elif source.startswith(('//', '/*'), index):
            return True
        index += 1
    return False


def _check_geometry_rewrite(source: str) -> None:
    preserved = ('operation ', 'output ', 'interface ', 'require ', 'expose ')
    object_fields = {'owner', 'label', 'origin', 'state', 'frame', 'profileFrame', 'sourceId', 'members', 'anchorPoint', 'profileScale', 'method'}
    frame_fields = {'parent', 'translation', 'rotation', 'scale'}
    assigned_fields = {'coordinates', 'samples', 'xSize', 'ySize', 'depth', 'direction', 'profileScale', 'anchorPoint',
                       'representation', 'plane', 'closure', 'profile', 'startPoint', 'endPoint'}
    for row in sections(source):
        if row['name'] not in {'geometry', 'geometryObjects', 'geometryMethods'}:
            continue
        if _has_comment(row['body']):
            raise ValueError('Node edits cannot safely rewrite MT geometry containing comments. Edit the MT source directly.')
        for statement in statements(row['body']):
            clean = mask(statement).strip()
            if not clean or clean.startswith(preserved):
                continue
            if re.fullmatch(r'conventions\s*\{\s*lengthUnit\s+m;\s*angleUnit\s+rad;\s*handedness\s+Right;\s*\}', clean):
                continue
            declaration = re.match(r'(object\s+\w+\s+[\w.]+|frame\s+CoordinateFrame\s+\w+)\s*\{', clean)
            if declaration:
                allowed = object_fields if clean.startswith('object ') else frame_fields
                body = clean[declaration.end():clean.rfind('}')]
                fields = statements(body)
                if all((mask(field).strip().split(None, 1) or [''])[0] in allowed for field in fields) and all(
                    not mask(field).strip().startswith('method ') or re.fullmatch(r'method\s+[\w.]+\s*\{(?:\s*\w+\s*=\s*[^;{}]+;)*\s*\}\s*;', mask(field).strip())
                    for field in fields):
                    continue
            if clean.startswith('relationships {') and not re.search(r'\brelation\s+(?!ReferenceFor\b|BoundaryOf\b|MirrorSymmetry\b)', clean):
                continue
            if re.fullmatch(r'module\s+[\w.]+\s+\w+\s*\{(?:\s*(?:label\s+[^;{}]+|\w+\s*=\s*[^;{}]+);)*\s*\}\s*;', clean):
                continue
            if re.match(r'(?:geometry|geometryObjects)\.[\w.]+\s*=\s*module\b', clean):
                continue
            if re.match(r'(?:geometry|geometryObjects)\.[\w.]+\.(' + '|'.join(assigned_fields) + r')\s*=', clean):
                continue
            raise ValueError('Node edits cannot safely rewrite this MT geometry declaration. Edit the MT source directly.')


def _recipe_structure(recipe: dict) -> dict:
    result = copy.deepcopy(recipe)
    for parameter in result.get('parameters', []):
        parameter.pop('default_value', None)
        parameter.pop('baseline_value', None)
    return result


def authored_workspace(root: Path, relative: str, source: str | None = None, catalog_revision_id=0) -> dict:
    if source is not None:
        require_local_frame(source)
    result = library_workspace(root, relative, catalog_revision_id, source_override=source)
    identities = {}
    from mt_descriptor_compile import identifier
    from studio_model_editing import _remap
    owner = result['geometry']['component_id']
    for symbol, key in re.findall(r'\b(?:object|parameter|frame)\s+"([^"]+)"\s+id\s+"([^"]+)"\s*;', result['source']):
        identities[owner + '_' + identifier(symbol)] = key
    old_methods = {(target, method): key for target, method, key in re.findall(r'\bmethod\s+"([^"]+)"\s+catalog\s+"([^"]+)"\s+id\s+"([^"]+)"\s*;', result['source'])}
    for row in result['recipe']['methods']:
        target = next((symbol for symbol, key in re.findall(r'\bobject\s+"([^"]+)"\s+id\s+"([^"]+)"\s*;', result['source']) if key == identities.get(row['output_object_id'], row['output_object_id'])), None)
        if (target, row['method_id']) in old_methods: identities[row['id']] = old_methods[(target, row['method_id'])]
    result = _remap(result, identities)
    result['source_map'] = source_map(result['source'], result['geometry'], result['recipe'])
    clean = mask(result['source'])
    facts = {row['id']: row for row in result['geometry'].get('geometry_objects', [])}
    for row in result['recipe']['objects']:
        symbol = (row.get('definition', {}).get('mt_symbol') or facts.get(row['id'], {}).get('definition', {}).get('mt_symbol')
                  or row['id'].removeprefix(result['geometry']['component_id'] + '_'))
        match = re.search(r'\b(?:output|module|object)\s+[\w.]+\s+' + re.escape(symbol) + r'\b', clean)
        if match and row['id'] not in result['source_map']:
            result['source_map'][row['id']] = {'start': match.start(), 'end': match.end(), 'line': result['source'].count('\n', 0, match.start()) + 1, 'symbol': symbol}
    for group in result['recipe'].get('composites', []):
        location = result['source_map'].get(group['output_object_id'])
        if not location:
            continue
        for port, object_id in group.get('exposed_ports', {}).items():
            result['source_map'].setdefault(object_id, {**location, 'symbol': group['mt_symbol'] + '.' + port,
                                                       'output_port': port, 'method_instance_id': group['method_instance_id']})
    methods = {row['id']: row for row in result['recipe'].get('methods', [])}
    for generated in result.get('wireframe', {}).get('points', []):
        provenance = generated.get('provenance', {})
        method = methods.get(provenance.get('producer_method_instance_id'), {})
        location = result['source_map'].get(method.get('output_object_id'))
        while not location and method.get('composite_parent'):
            method = methods.get(method['composite_parent'], {})
            location = result['source_map'].get(method.get('output_object_id'))
        if location:
            result['source_map'][generated['id']] = {**location, 'output_port': provenance['output_port'],
                'generated_index': provenance['generated_index'], 'method_instance_id': provenance['producer_method_instance_id']}
    result['layout_positions'] = workspace_positions(result['source'], result)
    from mt_method_ports import recipe_port_graph
    result['port_graph'] = recipe_port_graph(result['recipe'], result['catalog'])
    meshes = {row['id']: row for row in result.get('wireframe', {}).get('meshes', [])}
    for instance in result['port_graph']['instances']:
        values = result.get('wireframe', {}).get('port_results', {}).get(instance['id'], {})
        for port in instance['outputs']:
            if port.get('object_id') in meshes:
                mesh = meshes[port['object_id']]
                port.update(evaluation_status=mesh['status'], backend=mesh['backend'], representation=mesh['kind'])
            if port['name'] in values:
                value = values[port['name']]
                port.update(evaluation_status='valid', count=len(value) if isinstance(value, list) else 1)
    result['node_positions'] = [{'node_id': key, **value} for key, value in result['layout_positions'].items()]
    result['node_edit_error'] = ''
    if not result['definition_only']:
        try:
            _check_geometry_rewrite(result['source'])
        except ValueError as error:
            result['node_edit_error'] = str(error)
    return result


def project_source(root: Path, payload: dict) -> dict:
    relative, source = payload['source_path'], payload['source']
    current = authored_workspace(root, relative, source, catalog_revision_id=(payload.get('recipe') or {}).get('catalog_revision_id', 0))
    if current.get('compilation_error'):
        raise ValueError(current['compilation_error'])
    if payload['geometry'] == current['geometry'] and payload.get('recipe') == current['recipe']:
        if payload.get('node_positions') is not None:
            source = patch_diagram(source, payload['node_positions'])
        return authored_workspace(root, relative, source)
    source = patch_parameters(source, payload['geometry'].get('parameters', []))
    recipe = payload.get('recipe')
    if recipe and _recipe_structure(recipe) != _recipe_structure(current['recipe']):
        geometry_body = next((row['body'] for row in sections(source) if row['name'] in {'geometry', 'geometryObjects'}), '')
        has_objects = bool(re.search(r'\bobject\s+\w+\s+[\w.]+\s*\{', geometry_body))
        has_direct_modules = bool(re.search(r'\bmodule\s+[\w.]+\s+\w+\s*\{', geometry_body))
        native = has_objects or has_direct_modules
        if native:
            _check_geometry_rewrite(source)
            generated = model_source(current['architecture'], payload['geometry'], recipe, payload.get('catalog') or current['catalog'], root,
                                     direct_modules=has_direct_modules and not has_objects)
            old_bodies = [row['body'] for row in sections(source) if row['name'] in {'geometry', 'geometryObjects', 'geometryMethods'}]
            opaque = [statement for old in old_bodies for statement in statements(old)
                      if mask(statement).strip().startswith(('operation ', 'output ', 'interface ', 'require ', 'expose '))]
            body = next(row['body'] for row in sections(generated) if row['name'] == 'geometry')
            source = replace_section(migrate_source(source), 'geometry', body + '\n' + ''.join(opaque))
        else:
            # Primitive declarations keep their operation and interface contracts.
            values = next(iter(recipe.get('methods', [])), {}).get('values', {})
            old_values = next(iter(current['recipe'].get('methods', [])), {}).get('values', {})
            argument = next((statement for row in sections(source) if row['name'] in {'geometry', 'geometryMethods'}
                             for statement in statements(row['body']) if mask(statement).strip().startswith('arguments ')), None)
            if argument:
                changed = argument
                for port, expression in values.items():
                    if expression == old_values.get(port): continue
                    for parameter in payload['geometry'].get('parameters', []):
                        expression = re.sub(r'\b' + re.escape(parameter['id']) + r'\b', 'configuration.' + parameter.get('source_symbol', parameter['label']), str(expression))
                    changed = re.sub(r'(\b' + re.escape(port) + r'\s*=\s*)[^;]+;', lambda match: match[1] + str(expression) + ';', changed)
                source = source.replace(argument, changed, 1)
    if current['entry'].get('source_binding', {}).get('componentId') and recipe:
        annotation = next((row['body'] for row in sections(source) if row['name'] == 'annotation'), '')
        preserved = ''.join(statement for statement in statements(annotation) if not mask(statement).strip().startswith('identities '))
        source = replace_section(source, 'annotation', preserved + '\n' + identity_block(payload['geometry'], recipe))
    if payload.get('node_positions') is not None:
        source = patch_diagram(source, payload['node_positions'])
    result = authored_workspace(root, relative, source)
    from studio_model_editing import _remap
    from mt_model_source import model_symbols
    from mt_descriptor_compile import identifier
    owner = payload['geometry']['component_id']
    identities = {owner + '_' + identifier(name): key for names in model_symbols(payload['geometry'], recipe).values() for key, name in names.items()}
    old_methods = {(row['output_object_id'], row['method_id']): row['id'] for row in (recipe or {}).get('methods', [])}
    for row in result['recipe']['methods']:
        previous = old_methods.get((identities.get(row['output_object_id'], row['output_object_id']), row['method_id']))
        if previous: identities[row['id']] = previous
    return _remap(result, identities)


def save_source(root: Path, relative: str, source: str, expected_hash: str, *, node_positions: dict | None = None) -> dict:
    with SOURCE_LOCK:
        path = source_path(root, relative)
        if not expected_hash or content_hash(read_source(path)) != expected_hash:
            raise ValueError('The MT file changed on disk. Reload or reconcile it before saving.')
        if node_positions is not None: source = patch_diagram(source, node_positions)
        require_local_frame(source)
        workspace = authored_workspace(root, relative, source)
        if workspace['entry'].get('parse_error'):
            raise ValueError(workspace['entry']['parse_error'])
        if workspace.get('compilation_error'):
            raise ValueError(workspace['compilation_error'])
        catalog = compile_catalog(root, source_overrides={relative: source})
        if catalog['problems']:
            raise ValueError('; '.join(catalog['problems']))
        backup = root.parent / 'output' / 'backups' / ('mt_edit_' + datetime.now().strftime('%Y%m%d_%H%M%S_%f')) / relative
        backup.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(path, backup)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', newline='', dir=path.parent, suffix='.tmp', delete=False) as handle:
                temporary = Path(handle.name); handle.write(source); handle.flush(); os.fsync(handle.fileno())
            os.replace(temporary, path)
        finally:
            if temporary and temporary.exists(): temporary.unlink()
        result = authored_workspace(root, relative)
        result['backup'] = str(backup)
        return result
