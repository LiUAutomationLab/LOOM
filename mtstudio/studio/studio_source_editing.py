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

from mtstudio.language.kg2_methods import compile_catalog
from mtstudio.language.mt_model_source import model_source
from mtstudio.language.mt_source_document import content_hash, mask, patch_parameters, read_source, replace_section, sections, statements, identity_block, migrate_source, require_local_frame
from mtstudio.studio.studio_library import source_path
from mtstudio.studio.studio_library_workspace import library_workspace
from mtstudio.studio.studio_model_editing import source_map
from mtstudio.language.mt_diagram_annotations import patch_diagram, workspace_positions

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
            if re.fullmatch(r'module\s+[\w.]+\s+\w+\s*\{[\s\S]*\}\s*;', clean):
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


_BUILT: dict = {}            # key -> finished workspace of an edited (unsaved) source, most recent last
_PLAIN: dict = {}            # key -> True when the kept workspace's wireframe is the evaluator's own (no identity renames)
_BUILDING: dict = {}         # key -> Event of a build in progress, set when it is kept (or failed)
BUILD_WAIT = 600.0           # seconds a request waits for the same build before making its own
_BUILT_LOCK = threading.Lock()
BUILT_ENTRIES = 4            # one OK asks for the same text three or four times within a second; a workspace can be large


def _built_key(root: Path, relative: str, source: str, catalog_revision_id) -> tuple:
    """What an edited source's workspace depends on: the text, the catalog revision, the mesh quality and every file of the library
    (path, size, modified time: the catalog holds every class), so a saved class or model anywhere makes a new build."""
    import hashlib
    import json
    from mtstudio.kernel.geometry_kernel import MESH_DETAIL, MESH_QUALITY, SHEET_FLAT
    from mtstudio.studio.open_parts import WINDOW      # the window's build may leave parts out (AS-151)
    from mtstudio.studio.workspace_cache import library_fingerprint
    return (WINDOW.get(), str(Path(root).resolve()), relative, hashlib.sha256(source.encode('utf-8')).hexdigest(), int(catalog_revision_id or 0),
            MESH_QUALITY.get(), json.dumps(MESH_DETAIL.get() or {}, sort_keys=True), SHEET_FLAT.get(), library_fingerprint(Path(root)))


def built_workspace(root: Path, relative: str, source: str, catalog_revision_id=0, wait: bool = False) -> dict | None:
    """The finished workspace of this edited source if it was just built and its wireframe is the one library_workspace made (so
    /api/library/evaluate can answer from it with the same reply), else None. With `wait`, a build of the same text that is running
    right now (a command, /edit) is waited for, so the 3D view's /evaluate sent while it runs does not build the model a second time
    beside it."""
    key = _built_key(root, relative, source, catalog_revision_id)
    with _BUILT_LOCK:
        found = _BUILT.get(key) if _PLAIN.get(key) else None
        running = _BUILDING.get(key) if found is None and wait else None
    if running is not None:
        running.wait(BUILD_WAIT)
        with _BUILT_LOCK:
            found = _BUILT.get(key) if _PLAIN.get(key) else None
    return _handout(found) if found is not None else None


def forget_built() -> None:
    """Drop the kept workspaces: for code that changes what a build reads without changing a file of the library (a test that
    patches the catalog) or that measures a real rebuild."""
    with _BUILT_LOCK:
        _BUILT.clear()
        _PLAIN.clear()


def _handout(result: dict) -> dict:
    """A kept workspace for one caller: its own top level, and its own list of catalog methods, since evaluating with a catalog adds
    the specialised classes it meets to that list (each only once, so a list copied from a used catalog is already complete)."""
    copy = dict(result)
    catalog = copy.get('catalog')
    if isinstance(catalog, dict) and isinstance(catalog.get('methods'), list):
        copy['catalog'] = {**catalog, 'methods': list(catalog['methods'])}
    return copy


def authored_workspace(root: Path, relative: str, source: str | None = None, catalog_revision_id=0) -> dict:
    """The workspace of a model file, or of its edited text `source`. Finishing a sketch or a feature builds the edited text once for
    the command and the window then asks for the same text again (/edit, /evaluate, the chat context): the finished build of an edited
    text is kept, keyed by everything it depends on (_built_key), and handed out again as a shallow copy. Its contents are shared and
    must not be changed by the caller; nobody does (they read it, or encode it)."""
    if source is None:
        return _build_authored_workspace(root, relative, None, catalog_revision_id)
    key = _built_key(root, relative, source, catalog_revision_id)
    with _BUILT_LOCK:
        found = _BUILT.get(key)
        running = _BUILDING.get(key) if found is None else None
        if found is None and running is None:
            _BUILDING[key] = mine = threading.Event()
    if found is not None:
        return _handout(found)
    if running is not None:              # the same text is being built right now (OK and a preview, /edit and /evaluate): wait for it
        running.wait(BUILD_WAIT)
        with _BUILT_LOCK:
            found = _BUILT.get(key)
        if found is not None:
            return _handout(found)
        return _build_authored_workspace(root, relative, source, catalog_revision_id)   # that build failed: say why in this reply too
    try:
        notes = {}
        result = _build_authored_workspace(root, relative, source, catalog_revision_id, notes)
        with _BUILT_LOCK:
            _BUILT.pop(key, None)
            _BUILT[key] = result
            _PLAIN[key] = notes.get('plain_wireframe', False)
            while len(_BUILT) > BUILT_ENTRIES:
                _PLAIN.pop(next(iter(_BUILT)), None)
                _BUILT.pop(next(iter(_BUILT)))
    finally:
        with _BUILT_LOCK:
            _BUILDING.pop(key, None)
        mine.set()
    return _handout(result)


def _calls_under(trace: dict) -> dict:
    """{instance path: the calls at it or inside it (path + '.' or path + '['), in trace order} for every path a call key starts with,
    in one pass over the trace: asking the whole trace once per graph node was quadratic in a big model."""
    under: dict = {}
    for key, call in trace.items():
        under.setdefault(key, []).append(call)
        for index, char in enumerate(key):
            if char in '.[':
                prefix = key[:index]
                if prefix != key:
                    under.setdefault(prefix, []).append(call)
    return under


def _build_authored_workspace(root: Path, relative: str, source: str | None = None, catalog_revision_id=0, notes: dict | None = None) -> dict:
    from mtstudio.studio.call_warmup import wait_for_warmup
    wait_for_warmup(root, relative)      # a model just opened from its saved reply is being built behind it: reuse that build (call_warmup)
    if source is not None:
        require_local_frame(source)
    result = library_workspace(root, relative, catalog_revision_id, source_override=source)
    evaluated = result.get('wireframe')
    identities = {}
    from mtstudio.language.mt_descriptor_compile import identifier
    from mtstudio.studio.studio_model_editing import _remap
    owner = result['geometry']['component_id']
    for symbol, key in re.findall(r'\b(?:object|parameter|frame)\s+"([^"]+)"\s+id\s+"([^"]+)"\s*;', result['source']):
        identities[owner + '_' + identifier(symbol)] = key
    old_methods = {(target, method): key for target, method, key in re.findall(r'\bmethod\s+"([^"]+)"\s+catalog\s+"([^"]+)"\s+id\s+"([^"]+)"\s*;', result['source'])}
    for row in result['recipe']['methods']:
        target = next((symbol for symbol, key in re.findall(r'\bobject\s+"([^"]+)"\s+id\s+"([^"]+)"\s*;', result['source']) if key == identities.get(row['output_object_id'], row['output_object_id'])), None)
        if (target, row['method_id']) in old_methods: identities[row['id']] = old_methods[(target, row['method_id'])]
    result = _remap(result, identities)
    if notes is not None:            # the wireframe as /api/library/evaluate would send it (identity aliases rename it here)
        notes['plain_wireframe'] = result.get('wireframe') is evaluated
    result['source_map'] = source_map(result['source'], result['geometry'], result['recipe'])
    source_lines = result['source'].splitlines(keepends=True)
    for row in result.get('body_graph', {}).get('nodes', []):
        if row.get('line'):
            offset = sum(len(line) for line in source_lines[:row['line'] - 1])
            result['source_map'][row['id']] = {'start': offset, 'end': offset + len(source_lines[row['line'] - 1]),
                                              'line': row['line'], 'symbol': row['label']}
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
    for generated in [*result.get('wireframe', {}).get('points', []),*result.get('wireframe', {}).get('edges', []),*result.get('wireframe', {}).get('curves', []),*result.get('wireframe', {}).get('meshes', [])]:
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
    from mtstudio.language.mt_method_ports import recipe_port_graph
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
                port.update(status='bound',evaluation_status='valid', count=len(value) if isinstance(value, list) else 1)
                if isinstance(value,dict) and (value.get('id') or value.get('geometry_id')):
                    port['object_id']=value.get('id',value.get('geometry_id'))
                if isinstance(value,dict) and value.get('id') in meshes:
                    mesh=meshes[value['id']]
                    port.update(object_id=mesh['id'],backend=mesh['backend'],representation=mesh['kind'])
    result['node_positions'] = [{'node_id': key, **value} for key, value in result['layout_positions'].items()]
    result['node_edit_error'] = ''
    result['node_edit_mode'] = 'source' if result.get('body_graph') else 'recipe'
    from mtstudio.language.mt_graph_connect import port_rules
    result['port_rules'] = port_rules()
    if result.get('body_graph'):
        source=result['source']
        result['body_graph']['script_sections']=[{'name':s['name'],'body':s['body'],
            'line':source.count('\n',0,s['start'])+1} for s in sections(source)
            if s['name'] in {'components','expressions','algorithm','primitive','geometry','collections','declarations'}]
        from mtstudio.studio.studio_body_editing import declarations
        edits = {row['id']: row for row in declarations(result['source'])}
        for key,row in edits.items():
            result['source_map'][key]={'start':row['start'],'end':row['end'],'line':result['source'].count('\n',0,row['start'])+1,'symbol':row['symbol']}
        outputs = result.get('entry', {}).get('method_signature', {}).get('outputs', [])
        values = result.get('wireframe', {}).get('port_results', {}).get('make_output', {})
        instance_graph = result['body_graph'].get('basis') == 'MT module instances'
        if instance_graph:
            result['body_graph']['implementations'] = list(edits.values())
            result['body_graph']['contract']['evaluated_outputs'] = values
        trace = {row['instance_path']: row for row in result.get('wireframe', {}).get('program_trace', [])}
        under = _calls_under(trace) if instance_graph else {}
        for row in result['body_graph']['nodes']:
            if row['id'] in edits:
                row.update(expression=edits[row['id']]['expression'], editable=True)
            for port in outputs:
                if port.get('source') == row['id'].removeprefix('body:') and port['name'] in values:
                    row['result'] = values[port['name']]
            if instance_graph and row['kind'] in {'Module', 'RepeatedModule'}:
                prefix = '.collections.' if row['scope'] == 'collections' else '.'
                instance_path = 'make_output' + prefix + row['instance_symbol']
                evaluated = trace.get(instance_path)
                if evaluated:
                    row['evaluated_inputs'] = evaluated['inputs']
                    row['evaluated_outputs'] = evaluated.get('outputs', {})
                row['runtime_calls'] = list(under.get(instance_path, ()))
        if result['body_graph'].get('basis')=='MT source control flow':
            from mtstudio.language.mt_signature_source import signature_locations
            signature_source=signature_locations(result['source'])
            from mtstudio.language.mt_control_graph import statement_paths
            from mtstudio.language.mt_descriptor import parse_descriptor
            source_statements={key:r for key,_,r in statement_paths(parse_descriptor(source)['body'])}
            declared_here,events_at={},{}      # line of this file -> the calls declared there / its loop and branch events, in trace order (one pass, not one per node)
            for call in trace.values():
                declared=call.get('declared_at') or {}
                if declared.get('source_path')==relative:declared_here.setdefault(declared.get('line'),[]).append(call)
                if call.get('source_path')==relative:
                    for event in call.get('controls',[]):events_at.setdefault(event.get('line'),[]).append(event)
            def enrich(graph):
                region=graph.get('region_info')
                if region:
                    statement=source_statements.get(region['owner'])
                    span=statement and statement.get(region['branch']+'_span')
                    if span:graph['script_sections']=[{'name':region['branch'],'body':source[slice(*span)],
                        'statement':source[slice(*statement['span'])],'node_id':region['owner']}]
                for node in graph['nodes']:
                    if signature_source and node['id'] in {'body:@inputs','body:@outputs'}:
                        output=node['id']=='body:@outputs';span=signature_source['section']
                        node.update(source_span=[span['start'],span['end']],line=span['line'],source_section='methodSignature')
                        if not output:
                            node.update(boundary_kind='class_inputs',source_description='These ports are declared by input/value statements in outputs; this boundary is not an MT module instance.')
                        for port in node['inputs'] if output else node['outputs']:
                            location=signature_source['outputs' if output else 'inputs'].get(port['name'])
                            if location:
                                key=node['id']+'/port/'+port['name']
                                result['source_map'][key]={k:v for k,v in location.items() if k!='declaration'}
                                port.update(declaration=location['declaration'],declaration_line=location['line'],declaration_source_id=key)
                                if output:
                                    spec=next(p for p in graph['contract']['outputs'] if p['name']==port['name'])
                                    port['source_ref']=spec.get('source_namespace','geometry')+'.'+spec['source']
                    if node.get('source_span'):
                        start,end=node['source_span']
                        result['source_map'][node['id']]={'start':start,'end':end,'line':node['line'],'symbol':node['label']}
                    if node['kind']=='Module' and node.get('scope') in {'components','algorithm'}:
                        statement=source_statements.get(node['id'],{'binding_spans':{}})      # the steps that close a ring of mate lines have no text of their own
                        for port in node['inputs']:
                            span=statement.get('binding_statement_spans',{}).get(port['name'])
                            if span:
                                key=node['id']+'/port/'+port['name'];start,end=span
                                line=source.count('\n',0,start)+1
                                result['source_map'][key]={'start':start,'end':end,'line':line,'symbol':node['label']+'.'+port['name']}
                                port.update(binding_source_id=key,binding_line=line)
                        for name,span in statement['binding_spans'].items():node['bindings'][name]=source[slice(*span)]
                    calls=list(declared_here.get(node.get('line'),()))
                    if node['kind']=='Module':
                        node['runtime_calls']=calls
                        if calls:node['evaluated_outputs']=calls[0].get('outputs',{})
                    if node['kind'] in {'Loop','Conditional'}:
                        events=list(events_at.get(node['line'],()))
                        node['execution']={'observed':bool(events),'events':events,
                            'iterations':sum(e.get('iterations',0) for e in events),
                            'then':sum(e.get('branch')=='then' for e in events),'else':sum(e.get('branch')=='else' for e in events),
                            'bounded_trace':True}
                    for region in node.get('regions',{}).values():enrich(region)
            enrich(result['body_graph'])
            result['body_graph']['contract']['evaluated_outputs']=values
        result['body_graph']['editing'] = 'expressions'
        result['node_edit_mode'] = 'expressions'
    from mtstudio.language.mt_descriptor import parse_descriptor
    from mtstudio.language.mt_collection_components import expression_source
    result['collection_calls'] = []
    for statement in parse_descriptor(result['source'])['body']:
        if statement['kind'] != 'module': continue
        base = next((m for m in result['catalog']['methods'] if m.get('qualified_class') == statement['class'] and m.get('generic')), None)
        if base is None: continue
        fields = statement['bindings']
        result['collection_calls'].append({'symbol': statement['id'],
            'component': 'LegacyMap' if base['operation'] == 'collectionMap' else 'Count',
            'item_type': expression_source(fields['itemType']), 'items': expression_source(fields['items']),
            'method': expression_source(fields['method']) if 'method' in fields else '',
            'bindings': {k: expression_source(v) for k, v in fields.get('bindings', {}).get('fields', {}).items()}})
    if not result['definition_only'] and not result.get('body_graph'):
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
    # The browser omits derived preview data from source/layout requests.
    # A layout-only request must not rewrite parameter literals or identities.
    authored_geometry={key:value for key,value in current['geometry'].items() if key!='wireframe'}
    if (payload['geometry'] == current['geometry'] or payload['geometry'] == authored_geometry) and payload.get('recipe') == current['recipe']:
        if payload.get('node_positions') is not None:
            source = patch_diagram(source, payload['node_positions'])
        return authored_workspace(root, relative, source)
    source = patch_parameters(source, payload['geometry'].get('parameters', []))
    recipe = payload.get('recipe')
    if recipe and _recipe_structure(recipe) != _recipe_structure(current['recipe']):
        if any(row['name'] in {'components','expressions','algorithm','primitive'} for row in sections(source)):
            raise ValueError('Edit canonical MT component bindings or configuration in the source editor; a recipe rewrite cannot replace these sections')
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
                        expression = re.sub(r'\b' + re.escape(parameter['id']) + r'\b', 'parameters.' + parameter.get('source_symbol', parameter['label']), str(expression))
                    changed = re.sub(r'(\b' + re.escape(port) + r'\s*=\s*)[^;]+;', lambda match: match[1] + str(expression) + ';', changed)
                source = source.replace(argument, changed, 1)
    if current['entry'].get('source_binding', {}).get('componentId') and recipe:
        annotation = next((row['body'] for row in sections(source) if row['name'] == 'annotation'), '')
        preserved = ''.join(statement for statement in statements(annotation) if not mask(statement).strip().startswith('identities '))
        source = replace_section(source, 'annotation', preserved + '\n' + identity_block(payload['geometry'], recipe))
    if payload.get('node_positions') is not None:
        source = patch_diagram(source, payload['node_positions'])
    result = authored_workspace(root, relative, source)
    from mtstudio.studio.studio_model_editing import _remap
    from mtstudio.language.mt_model_source import model_symbols
    from mtstudio.language.mt_descriptor_compile import identifier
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
        # refuse a save that breaks the library, not one made while some other file is already broken
        introduced = [problem for problem in catalog['problems'] if problem not in compile_catalog(root)['problems']]
        if introduced:
            raise ValueError('; '.join(introduced))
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
