"""File-backed LOOM application with project-scoped CPACS wireframe import."""
from __future__ import annotations

import argparse
import hashlib
import json
import mimetypes
import re
import shutil
import socket
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from studio_version import application_version, release_history
from urllib.parse import parse_qs, unquote, urlparse

from kg2_methods import compile_catalog, parse_mt, _without_comments
from cpacs_wireframe import cpacs_wireframe_source
from mt_class_extraction import extract_class
from mt_descriptor import DescriptorError, parse_descriptor, qualified_name
from mt_composite_recipe import instantiate_composite
from mt_source_document import CLASS_HEADER, content_hash, mask, read_source, require_local_frame
from mt_identity import (PROJECT_METADATA, available_name, class_details, display_name, new_id, project_details,
                         available_namespace, canonical_library_path, project_directory_name,
                         project_storage_key, with_class_details, write_project_details)
from studio_library import library_folders, library_inventory, library_project, library_projects, library_source, project_entries, source_path
from studio_library_workspace import evaluate_library_workspace
from studio_source_editing import SOURCE_LOCK, authored_workspace, project_source, save_source
from mt_knowledge import knowledge_index
from studio_chat import chat_service
from mt_reuse_match import match_line_group
from mt_reuse_plan import apply_reuse, preview_reuse, undo_reuse
from mt_duplicate_plan import preview_duplicate, preview_group_between
from mt_solid_composition import preview_composition
from mt_profile_replace_plan import preview_profile_replacement

ROOT = Path(__file__).resolve().parent


class StudioHTTPServer(ThreadingHTTPServer):
    # Windows SO_REUSEADDR can let two live backends share one address. Requests
    # can then reach an older interpreter with an obsolete primitive registry.
    allow_reuse_address = not hasattr(socket, 'SO_EXCLUSIVEADDRUSE')

    def server_bind(self):
        if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def project_folder(root: Path, name: str, *, existing: bool) -> Path:
    if not isinstance(name, str) or not name or name in {'.', '..'} or any(c in '/\\:' for c in name):
        raise ValueError('Choose a project folder inside User Library')
    if not existing and not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', name):
        raise ValueError('Project name must start with a letter or underscore and contain only letters, digits, or underscores')
    if name.casefold() == 'standard' or not existing and name.casefold() == 'old':
        raise ValueError(f'The project identifier {name} is reserved')
    root = root.resolve()
    folder = (root / 'User Library' / name).resolve()
    if not folder.is_relative_to(root / 'User Library'):
        raise ValueError('Project folder must stay inside User Library')
    if existing and not folder.is_dir():
        raise ValueError('Create the project before adding MT files')
    if not existing and folder.exists():
        raise ValueError('That project already exists')
    return folder


def create_project(root: Path, name: str) -> dict:
    label = display_name(name)
    if label.casefold() in {'standard', 'old'}:
        raise ValueError(f'The project identifier {label} is reserved')
    root = root.resolve()
    knowledge_index(root).initialize()
    with SOURCE_LOCK:
        namespace = available_namespace(root, label)
        project_id = new_id()
        key = project_directory_name(namespace, project_id)
        folder = project_folder(root, key, existing=False)
        folder.parent.mkdir(parents=True, exist_ok=True)
        folder.mkdir()
        try:
            (folder / 'library').mkdir()
            write_project_details(folder, project_id, label, namespace=namespace, path_aliases=[namespace])
            knowledge_index(root).register_project(key)
        except Exception:
            remove_empty_project(folder)
            raise
        return {**project_details(root, folder), 'path': folder.relative_to(root).as_posix()}


def remove_empty_project(folder: Path) -> None:
    (folder / PROJECT_METADATA).unlink(missing_ok=True)
    if (folder / 'library').is_dir():
        (folder / 'library').rmdir()
    folder.rmdir()


def rename_display(root: Path, payload: dict) -> dict:
    label = display_name(payload.get('display_name'))
    root = root.resolve()
    with SOURCE_LOCK:
        if relative := payload.get('source_path'):
            document = library_source(root, relative)
            entry = document['entry']
            if entry['library_group'] != 'User Library' or entry['project'] == 'old':
                raise ValueError('Choose an active User Library MT file')
            if document['content_hash'] != payload.get('content_hash'):
                raise ValueError('The MT file changed on disk. Reload it before renaming.')
            source = with_class_details(document['source'], entry['class_id'], label)
            return save_source(root, entry['source_path'], source, document['content_hash'])
        project = library_project(root, payload['project_id'])
        folder = root / project['root_path']
        write_project_details(folder, project['project_id'], label)
        return project_details(root, folder)


def import_cpacs(root: Path, payload: dict) -> dict:
    name = payload.get('class_name')
    selected = payload.get('project_id') or payload.get('project')
    project = library_project(root, selected)['name'] if selected else name
    new_project = not selected
    source_name = str(payload.get('source_name') or 'aircraft.xml')
    if len(source_name) > 255 or '/' in source_name or '\\' in source_name:
        raise ValueError('Choose a CPACS XML filename without path separators')
    translated = cpacs_wireframe_source(payload.get('xml', ''), name, source_name)
    relative = f'User Library/{project}/{name}.mt'
    workspace = create_file(root, relative, translated['source'], create_project=new_project,
                            allow_duplicate=payload.get('allow_duplicate') is True)
    entry = workspace['entry']
    return {'entry': entry, 'source_path': entry['source_path'],
            'counts': translated['counts'], 'warnings': translated['warnings'],
            'created_project': entry['project'] if new_project else None}


def create_file(root: Path, relative: str, source: str, *, create_project: bool = False, allow_duplicate: bool = False) -> dict:
    knowledge_index(root).initialize()
    root = root.resolve()
    if not create_project:
        relative = canonical_library_path(root, relative)
    requested = Path(relative)
    path = (root / requested).resolve()
    if (not relative or requested.is_absolute() or requested.drive or '..' in requested.parts
            or not path.is_relative_to(root) or path.suffix != '.mt'):
        raise ValueError('Choose a relative .mt path inside the library')
    parts = requested.parts
    if parts and parts[0] == 'User Library':
        if len(parts) < 3:
            raise ValueError('User MT files must belong to a project folder')
        if create_project and (len(parts) != 3 or parts[1] != path.stem):
            raise ValueError('A new project must contain its matching root MT file')
        if not (create_project and allow_duplicate):
            project_folder(root, parts[1], existing=not create_project)
        elif parts[1].casefold() in {'standard', 'old'}:
            raise ValueError(f'The project identifier {parts[1]} is reserved')
    elif create_project:
        raise ValueError('New projects must be created inside User Library')
    require_local_frame(source)
    record = parse_mt(path, root, source=source)
    if path.stem != record['name']:
        raise ValueError('The filename must match the MT class name')
    label = class_details(source, '', '', path.stem)['display_name']
    with SOURCE_LOCK:
        project_key = parts[1] if parts[0] == 'User Library' else None
        if create_project:
            namespace = available_namespace(root, project_key)
            if not allow_duplicate and namespace != project_storage_key(project_key):
                raise ValueError('That project namespace already exists')
            project_id = new_id()
            project_key = project_directory_name(namespace, project_id)
            path = root / 'User Library' / project_key / path.name
        folder = project_folder(root, project_key, existing=not create_project) if project_key else None
        if folder and not path.is_relative_to(folder):
            raise ValueError('MT source must stay inside its project')
        if allow_duplicate:
            stem = available_name(path.parent, path.stem, '.mt')
            if stem != path.stem:
                clean = mask(source).replace('\ufeff', ' ', 1) if source.startswith('\ufeff') else mask(source)
                header = CLASS_HEADER.match(clean)
                start, end = header.span('name')
                source = source[:start] + stem + source[end:]
                path = path.with_name(stem + '.mt')
        relative = path.relative_to(root).as_posix()
        if path.exists(): raise ValueError('That MT file already exists; no file was overwritten')
        source = with_class_details(source, new_id(), label if label != path.stem else None)
        if create_project:
            folder.parent.mkdir(parents=True, exist_ok=True)
            folder.mkdir()
        created_file = False
        try:
            if create_project:
                (folder / 'library').mkdir()
                write_project_details(folder, project_id, parts[1], namespace=namespace, path_aliases=[namespace])
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('x', encoding='utf-8', newline='') as handle:
                created_file = True
                handle.write(source)
            workspace = authored_workspace(root, relative)
            if workspace['entry'].get('parse_error'): raise ValueError(workspace['entry']['parse_error'])
            if workspace.get('compilation_error'): raise ValueError(workspace['compilation_error'])
            if workspace['catalog']['problems']: raise ValueError('; '.join(workspace['catalog']['problems']))
            if create_project: knowledge_index(root).register_project(project_key)
            return workspace
        except Exception:
            if created_file and path.is_file(): path.unlink()
            if create_project:
                remove_empty_project(folder)
            raise


def mt_references(source: str) -> set[str]:
    from mt_class_features import authored_dependencies
    try:
        descriptor = parse_descriptor(source)
        return authored_dependencies(source) | {item['class'] for item in [*descriptor['modules'], *descriptor['methods']]}
    except (DescriptorError, ValueError):
        return set(re.findall(r'\b(?:module|method)\s+([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)\b', _without_comments(source)))


def referencing_files(root: Path, targets: set[Path]) -> list[str]:
    names = {qualified_name(root, path) for path in targets}
    dependents = []
    for candidate in root.rglob('*.mt'):
        if candidate.resolve() in targets:
            continue
        if names & mt_references(read_source(candidate)):
            dependents.append(candidate.relative_to(root).as_posix())
    return sorted(dependents)


def delete_file(root: Path, payload: dict) -> dict:
    root = root.resolve()
    relative = payload.get('source_path')
    expected_hash = payload.get('content_hash')
    if not isinstance(relative, str):
        raise ValueError('Choose an MT file to delete')
    with SOURCE_LOCK:
        path = source_path(root, relative)
        user_root = (root / 'User Library').resolve()
        if not path.is_relative_to(user_root) or len(Path(relative).parts) < 3:
            raise ValueError('Only User Library MT files can be deleted')
        if not isinstance(expected_hash, str) or content_hash(read_source(path)) != expected_hash:
            raise ValueError('The MT file changed on disk. Reload it before deleting.')
        dependents = referencing_files(root, {path})
        if dependents:
            raise ValueError('MT file is used by: ' + ', '.join(sorted(dependents)))
        path.unlink()
    return {'deleted_source_path': relative}


def user_folder(root: Path, relative: str) -> Path:
    root = root.resolve()
    if not isinstance(relative, str):
        raise ValueError('Choose a User Library folder')
    requested = Path(relative)
    parts = requested.parts
    if requested.is_absolute() or requested.drive or len(parts) < 2 or parts[0] != 'User Library' or '..' in parts:
        raise ValueError('Only folders inside User Library can be deleted')
    user_directory = root / 'User Library'
    if user_directory.is_symlink() or (hasattr(user_directory, 'is_junction') and user_directory.is_junction()):
        raise ValueError('Linked library folders cannot be deleted in the app')
    user_root = user_directory.resolve()
    if not user_root.is_relative_to(root):
        raise ValueError('User Library must stay inside the workspace')
    path = (root / requested).resolve()
    if not path.is_relative_to(user_root) or path == user_root or not path.is_dir():
        raise ValueError('User Library folder was not found')
    for count in range(2, len(parts) + 1):
        segment = root.joinpath(*parts[:count])
        if segment.is_symlink() or (hasattr(segment, 'is_junction') and segment.is_junction()):
            raise ValueError('Linked folders cannot be deleted in the app')
    return path


def folder_manifest(root: Path, relative: str) -> dict:
    root = root.resolve()
    with SOURCE_LOCK:
        path = user_folder(root, relative)
        directories, files, mt_files = [], [], []
        for item in path.rglob('*'):
            if item.is_symlink() or (hasattr(item, 'is_junction') and item.is_junction()) or not item.resolve().is_relative_to(path):
                raise ValueError('Folder contains a linked or external item and cannot be deleted in the app')
            name = item.relative_to(path).as_posix()
            if item.is_dir():
                directories.append(name)
            elif item.is_file():
                files.append((name, hashlib.sha256(item.read_bytes()).hexdigest()))
                if item.suffix.lower() == '.mt':
                    mt_files.append(item.relative_to(root).as_posix())
            else:
                raise ValueError('Folder contains an unsupported filesystem item')
        snapshot = {'directories': sorted(directories), 'files': sorted(files)}
        digest = hashlib.sha256(json.dumps(snapshot, separators=(',', ':')).encode('utf-8')).hexdigest()
        return {'source_path': path.relative_to(root).as_posix(), 'name': path.name,
                'content_hash': digest, 'mt_files': sorted(mt_files),
                'mt_file_count': len(mt_files), 'other_file_count': len(files) - len(mt_files),
                'directory_count': len(directories)}


def delete_folder(root: Path, payload: dict) -> dict:
    root = root.resolve()
    with SOURCE_LOCK:
        manifest = folder_manifest(root, payload.get('source_path'))
        if payload.get('confirm_name') != manifest['name']:
            raise ValueError('Type the folder name to confirm deletion')
        if payload.get('content_hash') != manifest['content_hash']:
            raise ValueError('The folder changed on disk. Reopen the delete dialog.')
        path = user_folder(root, manifest['source_path'])
        targets = {source_path(root, relative) for relative in manifest['mt_files']}
        dependents = referencing_files(root, targets) if targets else []
        if dependents:
            raise ValueError('MT files in this folder are used by: ' + ', '.join(dependents))
        shutil.rmtree(path)
        return {'deleted_folder_path': manifest['source_path'], 'deleted_source_paths': manifest['mt_files']}


def extract_and_save(root: Path, payload: dict) -> dict:
    with SOURCE_LOCK:
        origin = source_path(root, payload['source_path'])
        expected_hash = payload['content_hash']
        if content_hash(read_source(origin)) != expected_hash:
            raise ValueError('The MT file changed on disk. Reload or reconcile it before extracting.')
        catalog = compile_catalog(root)
        catalog['catalog_revision_id'] = 0
        result = extract_class(root, payload, catalog)
        created = create_file(root, result['source_path'], result['source'])
        new_path = source_path(root, result['source_path'])
        try:
            result['recipe']['catalog_revision_id'] = 0
            projected = project_source(root, {**payload, 'geometry': result['geometry'],
                                              'recipe': result['recipe'], 'catalog': created['catalog']})
            if projected.get('compilation_error'):
                raise ValueError(projected['compilation_error'])
            workspace = save_source(root, payload['source_path'], projected['source'], expected_hash,
                                    node_positions=payload.get('node_positions'))
        except Exception:
            if content_hash(read_source(origin)) == expected_hash and new_path.is_file() and content_hash(read_source(new_path)) == created['content_hash']:
                new_path.unlink()
            raise
        return {'source_path': result['source_path'], 'root_object_id': result['root_object_id'],
                'input_ports': result['input_ports'], 'output_ports': result['output_ports'],
                'workspace': workspace}


def create_reusable_group(root: Path, payload: dict) -> dict:
    relative = payload['source_path']
    source_path(root, relative)
    parts = Path(relative).parts
    if len(parts) < 3 or parts[0] != 'User Library':
        raise ValueError('Reusable groups must be created from a User Library project MT file')
    project_folder(root, parts[1], existing=True)
    selected = payload['object_ids']
    if (not isinstance(selected, list) or len(selected) < 2 or any(not isinstance(item, str) for item in selected)
            or len(selected) != len(set(selected))):
        raise ValueError('Select at least two distinct geometry objects')
    name = payload['name']
    if not isinstance(name, str) or not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{0,79}', name):
        raise ValueError('Group name must be an MT class identifier')
    current = authored_workspace(root, relative, payload['source'])
    if current.get('compilation_error'):
        raise ValueError(current['compilation_error'])
    available = {row['id'] for row in current['geometry']['geometry_objects']}
    if not set(selected) <= available:
        raise ValueError('Selection contains objects outside this MT file')
    return extract_and_save(root, {
        'source_path': relative, 'class_name': name,
        'class_path': f'User Library/{parts[1]}/library/{name}.mt',
        'source': payload['source'], 'content_hash': payload['content_hash'],
        'geometry': current['geometry'], 'recipe': current['recipe'],
        'node_ids': selected, 'node_positions': payload.get('node_positions') or {},
    })


class StudioHandler(BaseHTTPRequestHandler):
    library_root = ROOT / 'model_library'
    static_root = ROOT / 'ui' / 'dist'

    def require_local_model_settings(self):
        host = self.headers.get('Host', '')
        origin = self.headers.get('Origin')
        local = {'localhost', '127.0.0.1', '::1'}
        if (self.client_address[0] not in local or urlparse('//' + host).hostname not in local or
                (origin and origin not in {f'http://{host}', f'https://{host}'})):
            raise ValueError('Cloud model settings are available from the local LOOM window only.')

    def json_response(self, value, status=HTTPStatus.OK):
        shared=self.headers.get('X-MT-Transport')=='shared-workspace-v1'
        if shared:
            from studio_transport import shared_workspace
            value=shared_workspace(value)
        body = json.dumps(value, allow_nan=False).encode('utf-8')
        compressed=shared and len(body)>65536 and any(
            part.strip().split(';')[0]=='gzip' and not re.search(r';\s*q=0(?:\.0*)?\s*$',part)
            for part in self.headers.get('Accept-Encoding','').split(','))
        if compressed:
            import gzip
            body=gzip.compress(body,compresslevel=1)
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        if compressed:self.send_header('Content-Encoding','gzip')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def read_json(self):
        length = int(self.headers.get('Content-Length', '0'))
        limit = 8_000_000 if self.path.startswith('/api/library/import/cpacs') else 2_000_000
        if length < 0 or length > limit: raise ValueError('Request body exceeds the allowed size')
        def invalid_constant(value): raise ValueError('JSON values must be finite')
        value = json.loads(self.rfile.read(length), parse_constant=invalid_constant)
        if not isinstance(value, dict): raise ValueError('Request must be a JSON object')
        return value

    def do_GET(self):
        from mt_call_cache import reuse_calls
        with reuse_calls(self.headers.get('X-MT-Evaluation')!='full'):
            self._get()

    def _get(self):
        route = urlparse(self.path)
        try:
            if route.path == '/api/version':
                self.json_response(application_version(ROOT))
            elif route.path == '/api/releases':
                self.json_response({'build': application_version(ROOT), 'releases': release_history(ROOT)})
            elif route.path == '/api/chat/status':
                self.json_response(chat_service(self.library_root).status())
            elif route.path == '/api/chat/models':
                self.json_response(chat_service(self.library_root).models())
            elif route.path == '/api/chat/model-settings':
                from studio_chat_providers import CLOUD_MODELS
                self.require_local_model_settings()
                self.json_response(CLOUD_MODELS.settings())
            elif route.path == '/api/knowledge/projects':
                self.json_response({'projects': knowledge_index(self.library_root).projects()})
            elif route.path == '/api/knowledge/visualization':
                relative = parse_qs(route.query).get('path', [''])[0]
                self.json_response(knowledge_index(self.library_root).visualization_graph(relative))
            elif route.path == '/api/knowledge/library-map':
                self.json_response(knowledge_index(self.library_root).library_map())
            elif route.path in {'/api/knowledge/graph','/api/knowledge/producers'}:
                query=parse_qs(route.query)
                project=query.get('project',[''])[0]
                index=knowledge_index(self.library_root)
                result=index.graph(project,query.get('path',[''])[0]) if route.path.endswith('/graph') else index.producers(project,query.get('type',[''])[0])
                self.json_response(result)
            elif route.path == '/api/library':
                self.json_response({'entries': library_inventory(self.library_root), 'projects': library_projects(self.library_root),
                                    'project_entries': project_entries(self.library_root),
                                    'folders': library_folders(self.library_root)})
            elif route.path.startswith('/tutorials/'):
                self.serve_tutorial(route.path)
            elif route.path == '/api/library/folder':
                relative = parse_qs(route.query).get('path', [''])[0]
                self.json_response(folder_manifest(self.library_root, relative))
            elif route.path in {'/api/library/source', '/api/library/workspace'}:
                relative = parse_qs(route.query).get('path', [''])[0]
                result = library_source(self.library_root, relative) if route.path.endswith('/source') else authored_workspace(self.library_root, relative)
                self.json_response(result)
            elif route.path.startswith('/api/'):
                self.json_response({'error': 'Unknown endpoint'}, HTTPStatus.NOT_FOUND)
            else:
                self.serve_static(route.path)
        except (ValueError, KeyError, OSError) as error:
            self.json_response({'error': str(error)}, HTTPStatus.BAD_REQUEST)

    def do_POST(self):
        from mt_call_cache import reuse_calls
        with reuse_calls(self.headers.get('X-MT-Evaluation')!='full'):
            self._post()

    def _post(self):
        route = urlparse(self.path).path
        allowed = {'/api/library/edit', '/api/library/visibility', '/api/library/configuration', '/api/library/input', '/api/library/expression', '/api/library/module', '/api/library/collection', '/api/library/project', '/api/library/save', '/api/library/evaluate', '/api/library/group', '/api/library/delete', '/api/library/folder/delete',
                   '/api/library/create', '/api/library/projects', '/api/library/import/cpacs', '/api/library/rename',
                   '/api/library/classes/extract', '/api/model/expand-composite',
                   '/api/knowledge/index','/api/knowledge/match','/api/knowledge/graph',
                   '/api/chat/context', '/api/chat/history', '/api/chat/message', '/api/chat/model-settings',
                   '/api/reuse/preview', '/api/reuse/apply', '/api/reuse/undo',
                   '/api/construction/preview', '/api/construction/group-between/preview', '/api/construction/solid/preview',
                   '/api/construction/repeat/preview',
                   '/api/construction/external/context', '/api/construction/external/check',
                   '/api/profile-replacement/preview'}
        allowed.update({'/api/library/graph-edit', '/api/library/redeclare', '/api/knowledge/replacements',
                        '/api/knowledge/source-completions', '/api/library/interface-impact',
                        '/api/library/interface-version', '/api/library/instance-configuration'})
        if route not in allowed:
            self.json_response({'error': 'Unknown endpoint'}, HTTPStatus.NOT_FOUND)
            return
        try:
            payload = self.read_json()
            if route == '/api/chat/model-settings':
                from studio_chat_providers import CLOUD_MODELS
                self.require_local_model_settings()
                if self.headers.get_content_type() != 'application/json':
                    raise ValueError('Model settings require a JSON request.')
                if payload.get('action') == 'test_connection':
                    from studio_chat import ModelConfig
                    from studio_chat_agent import StudioAgent
                    model_id = payload.get('model')
                    if payload.get('provider') != 'gemini' or not isinstance(model_id, str):
                        raise ValueError('Choose a saved Gemini model to test.')
                    model = ModelConfig(*CLOUD_MODELS.resolve(f'cloud:gemini:{model_id}')).create()
                    result = {'message': model.test_connection(StudioAgent._tool_schemas())}
                else:
                    result = CLOUD_MODELS.update(payload)
            elif route.startswith('/api/chat/'):
                if route.endswith('/message') and str(payload.get('model', '')).startswith('cloud:'):
                    self.require_local_model_settings()
                chat = chat_service(self.library_root)
                result = chat.send(payload) if route.endswith('/message') else chat.history(payload) if route.endswith('/history') else chat.public_context(payload)
            elif route == '/api/reuse/preview':
                result = preview_reuse(self.library_root, knowledge_index(self.library_root), payload)
            elif route == '/api/reuse/apply':
                result = apply_reuse(self.library_root, knowledge_index(self.library_root), payload)
            elif route == '/api/reuse/undo':
                result = undo_reuse(self.library_root, knowledge_index(self.library_root), payload)
            elif route == '/api/construction/preview':
                result = preview_duplicate(self.library_root, knowledge_index(self.library_root), payload)
            elif route == '/api/construction/group-between/preview':
                result = preview_group_between(self.library_root, knowledge_index(self.library_root), payload)
            elif route == '/api/construction/solid/preview':
                result = preview_composition(self.library_root, knowledge_index(self.library_root), payload)
            elif route == '/api/construction/repeat/preview':
                from mt_repeat_plan import preview_repeat
                result = preview_repeat(self.library_root, knowledge_index(self.library_root), payload)
            elif route == '/api/construction/external/context':
                from mt_edit_plan import external_context_payload
                result = external_context_payload(self.library_root, knowledge_index(self.library_root), payload)
            elif route == '/api/construction/external/check':
                from mt_edit_plan import preview_external_edit
                result = preview_external_edit(self.library_root, knowledge_index(self.library_root), payload)
            elif route == '/api/profile-replacement/preview':
                result = preview_profile_replacement(self.library_root, knowledge_index(self.library_root), payload)
            elif route == '/api/knowledge/index':
                result=knowledge_index(self.library_root).sync(payload.get('project'))
            elif route == '/api/knowledge/graph':
                result=knowledge_index(self.library_root).graph(payload['project'],payload['source_path'],source_override=payload.get('source'))
            elif route == '/api/knowledge/replacements':
                choices = knowledge_index(self.library_root).replacement_choices(payload['source_path'], payload.get('source'))
                result = {'slots': choices}
            elif route == '/api/knowledge/source-completions':
                result = knowledge_index(self.library_root).source_completions(payload['source_path'], payload.get('source'))
            elif route == '/api/library/interface-impact':
                from studio_interface_impact import preview_interface_impact
                with SOURCE_LOCK:
                    result = preview_interface_impact(self.library_root, knowledge_index(self.library_root), payload)
            elif route == '/api/library/interface-version':
                from studio_interface_impact import interface_version_source
                with SOURCE_LOCK:
                    path = source_path(self.library_root, payload['source_path'])
                    target, source = interface_version_source(path, payload['source'], payload['content_hash'])
                    relative = target.relative_to(self.library_root.resolve()).as_posix()
                    created = create_file(self.library_root, relative, source)
                    result = {'entry': created['entry'], 'source_path': relative}
            elif route == '/api/knowledge/match':
                result=match_line_group(knowledge_index(self.library_root),payload['project'],payload['source_path'],payload['template_path'],payload.get('source'))
            elif route == '/api/library/edit':
                result = authored_workspace(self.library_root, payload['source_path'], payload['source'])
                if result.get('compilation_error'): raise ValueError(result['compilation_error'])
            elif route == '/api/library/collection':
                from studio_collection_editing import edit_collection_call
                result = edit_collection_call(self.library_root, payload)
            elif route == '/api/library/expression':
                from studio_body_editing import edit_expression
                result = edit_expression(self.library_root, payload)
            elif route == '/api/library/configuration':
                from studio_configuration import edit_configuration
                result = edit_configuration(self.library_root,payload)
            elif route == '/api/library/instance-configuration':
                from studio_instance_configuration import edit_instance
                result = edit_instance(self.library_root, payload)
            elif route == '/api/library/redeclare':
                from studio_configuration import edit_replacement
                result = edit_replacement(self.library_root, knowledge_index(self.library_root), payload)
            elif route == '/api/library/input':
                from studio_parameter_controls import edit_input_control
                result = edit_input_control(self.library_root,payload)
            elif route == '/api/library/module':
                from studio_body_editing import edit_module
                result = edit_module(self.library_root, payload)
            elif route == '/api/library/visibility':
                from studio_visibility import edit_visibility
                result = edit_visibility(self.library_root,payload)
            elif route == '/api/library/graph-edit':
                from studio_body_editing import edit_graph
                result = edit_graph(self.library_root,payload)
            elif route == '/api/library/group':
                result = create_reusable_group(self.library_root, payload)
            elif route == '/api/library/delete':
                result = delete_file(self.library_root, payload)
            elif route == '/api/library/folder/delete':
                result = delete_folder(self.library_root, payload)
            elif route == '/api/library/project':
                result = project_source(self.library_root, payload)
            elif route == '/api/library/save':
                result = save_source(self.library_root, payload['source_path'], payload['source'], payload['content_hash'], node_positions=payload.get('node_positions'))
            elif route == '/api/library/evaluate':
                result = evaluate_library_workspace(self.library_root, payload)
            elif route == '/api/library/create':
                result = create_file(self.library_root, payload['source_path'], payload['source'],
                                     create_project=payload.get('create_project', False),
                                     allow_duplicate=payload.get('allow_duplicate') is True)
            elif route == '/api/library/projects':
                result = create_project(self.library_root, payload.get('name'))
            elif route == '/api/library/import/cpacs':
                result = import_cpacs(self.library_root, payload)
            elif route == '/api/library/rename':
                result = rename_display(self.library_root, payload)
            elif route == '/api/library/classes/extract':
                result = extract_and_save(self.library_root, payload)
            else:
                catalog = compile_catalog(self.library_root)
                catalog['catalog_revision_id'] = 0
                result = {'recipe': instantiate_composite(payload['geometry'], payload['recipe'], catalog, payload['method_instance_id'], self.library_root)}
            self.json_response(result)
        except (ValueError, KeyError, OSError) as error:
            self.json_response({'error': str(error)}, HTTPStatus.BAD_REQUEST)

    def do_PUT(self):
        self.json_response({'error': 'Unknown endpoint'}, HTTPStatus.NOT_FOUND)

    do_DELETE = do_PUT

    def serve_tutorial(self, route):
        """Serve only bundled handouts/checkpoints, never arbitrary library files."""
        root = (ROOT / 'tutorials').resolve()
        path = (root / unquote(route.removeprefix('/tutorials/'))).resolve()
        if path.is_dir():
            path = path / 'index.html'
        if not path.is_relative_to(root) or not path.is_file() or path.suffix.lower() not in {
                '.html', '.css', '.js', '.svg', '.png', '.jpg', '.json', '.mt', '.zip', '.md'}:
            self.json_response({'error': 'Tutorial file not found'}, HTTPStatus.NOT_FOUND)
            return
        data = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header('Content-Type', mimetypes.guess_type(path.name)[0] or 'application/octet-stream')
        self.send_header('Content-Length', str(len(data)))
        if path.suffix in {'.zip', '.mt'}:
            self.send_header('Content-Disposition', f'attachment; filename="{path.name}"')
        self.end_headers()
        self.wfile.write(data)

    def serve_static(self, route):
        root = self.static_root.resolve()
        path = (root / (unquote(route).lstrip('/') or 'index.html')).resolve()
        if not path.is_relative_to(root):
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        if not path.is_file(): path = root / 'index.html'
        if not path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND, 'Build the UI first')
            return
        body = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header('Content-Type', mimetypes.guess_type(path.name)[0] or 'application/octet-stream')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=3031)
    parser.add_argument('--static', type=Path, default=ROOT / 'ui' / 'dist')
    parser.add_argument('--library-root', type=Path, default=ROOT / 'model_library')
    args = parser.parse_args()
    StudioHandler.library_root = args.library_root.resolve()
    StudioHandler.static_root = args.static.resolve()
    from mt_project_storage import migrate_projects
    migration = migrate_projects(StudioHandler.library_root)
    if migration['moved']:
        print(f"Migrated {len(migration['moved'])} project folders; backup: {migration['backup']}", flush=True)
    knowledge_index(StudioHandler.library_root).sync()
    print(f'LOOM running at http://{args.host}:{args.port}', flush=True)
    StudioHTTPServer((args.host, args.port), StudioHandler).serve_forever()


if __name__ == '__main__': main()
