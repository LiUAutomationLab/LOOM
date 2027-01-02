"""File-backed LOOM: the library, its projects, models, documents and the engine commands."""
from __future__ import annotations
from mtstudio.paths import REPO_ROOT

import argparse
import hashlib
import json
import mimetypes
import os
import re
import shutil
import socket
import sys
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from mtstudio.language.kg2_methods import compile_catalog, parse_mt, _without_comments
from mtstudio.language.mt_descriptor import DescriptorError, parse_descriptor, qualified_name
from mtstudio.language.mt_names import check_name, check_free_name, check_path_case, free_name
from mtstudio.language.mt_composite_recipe import instantiate_composite
from mtstudio.language.mt_source_document import content_hash, read_source, require_local_frame
from mtstudio.studio.studio_library import library_details, library_folder_details, library_shape, library_folders, library_inventory, library_modified, library_projects, reveal_folder, library_source, source_path
from mtstudio.studio.studio_project_tags import project_tags, set_tag as set_project_tag
from mtstudio.studio.studio_project_groups import change_groups, project_groups
from mtstudio.studio.studio_library_workspace import evaluate_library_workspace
from mtstudio.studio.open_parts import window
from mtstudio.studio.studio_source_editing import SOURCE_LOCK, authored_workspace, project_source, save_source
from mtstudio.knowledge.mt_knowledge import knowledge_index, prepare_new_project, register_project_soon
from mtstudio.studio.chat.service import chat_service
from mtstudio.knowledge.mt_reuse_match import match_line_group
from mtstudio.knowledge.mt_reuse_plan import apply_reuse, preview_reuse, undo_reuse
from mtstudio.knowledge.mt_duplicate_plan import preview_duplicate, preview_group_between
from mtstudio.knowledge.mt_profile_replace_plan import preview_profile_replacement
from mtstudio.language.path_scope import mt_files

ROOT = REPO_ROOT
# Windows' registry often lacks these, so fonts would go out as application/octet-stream (and uncompressed)
for _type, _suffix in (('font/ttf', '.ttf'), ('font/otf', '.otf'), ('font/woff', '.woff'), ('font/woff2', '.woff2'),
                       ('application/javascript', '.js'), ('text/css', '.css'), ('image/svg+xml', '.svg')):
    mimetypes.add_type(_type, _suffix)


def project_folder(root: Path, name: str, *, existing: bool, draft: bool = False) -> Path:
    if not existing:      # a new project's name becomes `MT <name>` and `<name>.<class>`: it must be a usable MT name, not only a folder name
        check_name(name, 'project name')
        from mtstudio.studio.blank_files import reserved
        if reserved(name) and not draft:      # .gitignore leaves these out: a project with such a name would be hidden from git
            raise ValueError(f'{name} is the name of a blank draft. Give the project a name of its own.')
    if not isinstance(name, str) or not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', name):
        raise ValueError('Project name must start with a letter or underscore and contain only letters, digits, or underscores')
    if name=='standard':
        raise ValueError('The project identifier standard is reserved for shared definitions')
    root = root.resolve()
    folder = (root / 'User Library' / name).resolve()
    if not folder.is_relative_to(root / 'User Library'):
        raise ValueError('Project folder must stay inside User Library')
    if existing and not folder.is_dir():
        raise ValueError('Create the project before adding MT files')
    if not existing:
        check_free_name(root / 'User Library', name)      # `table` beside `Table`: the same folder on Windows and macOS
        if folder.exists():
            from mtstudio.studio.studio_library import is_leftover
            if is_leftover(folder):      # not in the Library's list, so say what is in the way
                raise ValueError(f'The folder {name} is still there, with saved studies or results of a project that was removed. Choose another name, or move that folder away')
            raise ValueError('That project already exists')
    return folder


def create_project(root: Path, name: str, *, draft: bool = False) -> dict:
    prepare_new_project(root)      # a busy knowledge index is not waited for (mt_knowledge.register_project_soon)
    with SOURCE_LOCK:
        folder = project_folder(root, name, existing=False, draft=draft)
        folder.parent.mkdir(parents=True, exist_ok=True)
        folder.mkdir()
        try:
            register_project_soon(root, name)
        except Exception:   # do not leave an empty folder that looks like a project but cannot be used
            folder.rmdir()
            raise
    return {'name': name, 'path': folder.relative_to(root.resolve()).as_posix()}


def copy_project(root: Path, payload: dict) -> dict:
    """Make a project of your own from another one (a shipped sample, or one of yours): the folder is copied under a new name, and the
    root class `<project>.mt` is renamed with it (file, class header and every use inside the copy). The copy is a plain Product."""
    source = payload.get('project')
    origin = project_folder(root, source, existing=True)
    name = payload.get('name')
    if not name:
        name = free_name(root.resolve() / 'User Library', f'{source}Copy')
    prepare_new_project(root)
    with SOURCE_LOCK:
        folder = project_folder(root, name, existing=False)
        shutil.copytree(origin, folder, ignore=shutil.ignore_patterns('__pycache__', '.git', 'runs'))
        try:
            old_root = folder / f'{source}.mt'
            if old_root.is_file():
                from mtstudio.studio.studio_naming import check_new_name
                check_new_name(root, f'User Library/{name}/{name}.mt')
                check_free_name(folder, f'{name}.mt')      # a file of the copy that differs only in case from the renamed root
                old_root.rename(folder / f'{name}.mt')
            # Also when the project has no file of its own name (an assembly called Main): its copy used the originals without a word until 2026-12-14.
            # Only the project's own references: the `MT <Name>` header, a qualified name that starts with it (Name.library.Part)
            # and a `User Library/<Name>/` path. A segment in the middle of a dotted name is someone else's class: a project
            # named Solids must leave `Geometry.Solids.Box` alone.
            pattern = re.compile(rf'(?<![\w.]){re.escape(source)}(?!\w)')
            for path in mt_files(folder):
                text = path.read_text(encoding='utf-8-sig')
                renamed = pattern.sub(name, text)
                if renamed != text:
                    path.write_text(renamed, encoding='utf-8', newline='\n')
            from mtstudio.language.mt_written import check_folder
            check_folder(folder, root)      # a copy that does not parse fails here, not when it is opened
            from mtstudio.studio.library_main import chosen
            main = chosen(root, source)
            kept = {'main': f'{name}.mt' if main == f'{source}.mt' else main} if main else {}
            (folder / 'project.json').write_text(json.dumps({'tag': 'product', **kept}, indent=2) + '\n', encoding='utf-8')
            register_project_soon(root, name)
        except Exception:   # leave no half-copied project behind
            shutil.rmtree(folder, ignore_errors=True)
            raise
    root_file = f'User Library/{name}/{name}.mt'
    from mtstudio.studio.model_files import outside
    return {'name': name, 'outside': outside(root, name), 'path': folder.relative_to(root.resolve()).as_posix(), 'source_path': root_file if (folder / f'{name}.mt').is_file() else None}


def create_file(root: Path, relative: str, source: str, *, create_project: bool = False, draft: bool = False) -> dict:
    prepare_new_project(root)      # a busy knowledge index is not waited for: it once held a new file 30 s, then failed it
    from mtstudio.language.path_scope import real_path
    root = real_path(root)
    requested = Path(relative)
    path = real_path(root / requested)      # not resolve(): it now and then keeps the \\?\ prefix, and the file was then "outside the library"
    if not relative or requested.is_absolute() or requested.drive or not path.is_relative_to(root) or path.suffix != '.mt':
        raise ValueError('Choose a relative .mt path inside the library')
    check_path_case(root, relative)      # every folder and the file, before anything resolves 'table' to the existing 'Table'
    parts = requested.parts
    if parts and parts[0] == 'User Library':
        from mtstudio.studio.project_places import is_part_place
        if len(parts) < 3:
            raise ValueError('User MT files must belong to a project folder')
        # A new project's first file is in the project folder, or in Parts/ for a part (a project named apart from it: Pen, with the part
        # Barrel). Project and file are made in this one call: made in two, a refused file left an empty project that then blocked the retry.
        if create_project and not (len(parts) == 3 or is_part_place(parts[2:-1])):
            raise ValueError("A new project's first file belongs in the project folder or in its folder for parts")
        project_folder(root, parts[1], existing=not create_project, draft=draft)
    elif create_project:
        raise ValueError('New projects must be created inside User Library')
    from mtstudio.studio.studio_naming import check_new_name
    check_new_name(root, relative)
    check_name(path.stem, 'class name')
    require_local_frame(source)
    record = parse_mt(path, root, source=source)
    if path.stem != record['name']:
        raise ValueError('The filename must match the MT class name')
    with SOURCE_LOCK:
        folder = project_folder(root, parts[1], existing=not create_project, draft=draft) if parts[0] == 'User Library' else None
        if path.exists(): raise ValueError('That MT file already exists; no file was overwritten')
        if create_project:
            folder.mkdir(parents=True)      # a fresh library may not have its User Library folder yet
            path.parent.mkdir(parents=True, exist_ok=True)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with path.open('x', encoding='utf-8', newline='') as handle: handle.write(source)
            workspace = authored_workspace(root, relative)
            if workspace['entry'].get('parse_error'): raise ValueError(workspace['entry']['parse_error'])
            if workspace.get('compilation_error'): raise ValueError(workspace['compilation_error'])
            # Problems elsewhere in the library are not this file's fault. Every catalog problem names the file it is about (a parse error,
            # an extends that does not resolve), so this file's are the ones that name it. The whole library used to be compiled once more
            # before the write to tell them apart: a fifth of the time a new file took to open.
            introduced = [problem for problem in workspace['catalog']['problems'] if relative in problem]
            if introduced: raise ValueError('; '.join(introduced))
            if create_project: register_project_soon(root, parts[1])
            # The library list's row for the new file and the folders it made, so the window adds them to the list it has instead of
            # reading the whole library list again (1 MB, and it competes with the new model's first build).
            from mtstudio.studio.studio_library import _shallow
            made = [folder.relative_to(root).as_posix() for folder in (path.parent, *path.parent.parents)
                    if folder.is_relative_to(root / 'User Library') and folder != root / 'User Library']
            return {**workspace, 'library_entry': _shallow(root, path), 'library_folders': sorted(made)}
        except Exception:
            if path.is_file() and content_hash(read_source(path)) == content_hash(source): path.unlink()
            if create_project:      # this call made the folder; a cleanup that fails must not hide the error that got us here
                shutil.rmtree(folder, ignore_errors=True)
            raise


def mt_references(source: str) -> set[str]:
    """The class names the code uses: after module, method or extends, and every other qualified name (Pen.library.Cap). Read from the text:
    the parsed descriptor lists no modules for a model written with one algorithm, which let a part in use be deleted without a word."""
    code = re.sub(r'"(?:[^"\\\n]|\\.)*"', '""', _without_comments(source))
    return (set(re.findall(r'\b(?:module|method|extends)\s+([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)', code))
            | set(re.findall(r'(?<![\w.])[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+', code)))


def referencing_files(root: Path, targets: set[Path]) -> list[str]:
    names = {qualified_name(root, path) for path in targets}
    dependents = []
    for candidate in mt_files(root):
        if candidate.resolve() in targets:
            continue
        if names & mt_references(read_source(candidate)):
            dependents.append(candidate.relative_to(root).as_posix())
    return sorted(dependents)


def _proposals_on(root: Path, relative: str) -> int:
    """How many agent proposals wait on this model (they are replayed on it when applied)."""
    from mtstudio.harness import runs
    parts = Path(relative).parts
    if len(parts) < 3 or parts[0] != 'User Library':
        return 0
    try:
        return sum(1 for row in runs.listing(root, parts[1]) if row.get('status') == 'proposed' and row.get('source_path') == relative)
    except (OSError, ValueError):
        return 0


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
        waiting = _proposals_on(root, relative)
        if waiting:   # their steps replay on this file: deleting it loses every one of them (2026-12-10, CloudTest/Part.mt)
            raise ValueError(f'{waiting} agent proposal{"s wait" if waiting > 1 else " waits"} on this model in Orchestrate > Proposals. '
                             'Apply or reject them first, or open them as copies to compare.')
        from mtstudio.studio.studio_drafts import is_draft
        from mtstudio.studio.studio_trash import put
        project = Path(relative).parts[1]
        whole = is_draft(root, project) and not any(other != path for other in mt_files(root / 'User Library' / project))
        readers = file_readers_outside(root, f'User Library/{project}') if whole else []
        if readers:
            raise ValueError('Files of this draft are read by models outside it: ' + ', '.join(readers[:8]))
        entry = put(root, f'User Library/{project}' if whole else relative)      # a draft goes with its file: its builds and pictures belong to no other model
    return {'deleted_source_path': relative, 'trash': entry}


def rename_model(root: Path, payload: dict) -> dict:
    """A new name for a model where it is (studio_drafts.rename); its chats follow."""
    from mtstudio.studio import studio_drafts
    return studio_drafts.rename(root, payload, chats=lambda *moved: chat_service(root).files_moved(*moved))


def rename_library_folder(root: Path, payload: dict) -> dict:
    """A new name for a project or a folder in one (studio_drafts.rename_folder); its chats follow."""
    from mtstudio.studio import studio_drafts
    return studio_drafts.rename_folder(root, payload, chats=lambda *moved: chat_service(root).files_moved(*moved))


def move_model(root: Path, payload: dict) -> dict:
    """A model put in another project, with its drawings, builds and chats (studio_drafts.move)."""
    from mtstudio.studio import studio_drafts
    return studio_drafts.move(root, payload, chats=lambda *moved: chat_service(root).files_moved(*moved))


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


def file_readers_outside(root: Path, folder_path: str) -> list[str]:
    """The MT files outside `folder_path` (library-relative) that name a file inside it by its library path, such as a STEP reference
    "User Library/ExampleBeam/reference/Nose_P0001.step". Deleting the folder would leave them without their geometry."""
    root = root.resolve()
    folder = (root / folder_path).resolve()
    needle = folder.relative_to(root).as_posix().rstrip('/') + '/'
    readers = []
    for path in mt_files((root / 'User Library')):
        if folder in path.resolve().parents:
            continue
        try:
            if needle in path.read_text(encoding='utf-8', errors='ignore'):
                readers.append(path.relative_to(root).as_posix())
        except OSError:
            continue
    return sorted(readers)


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
        readers = file_readers_outside(root, manifest['source_path'])
        if readers:      # a STEP, mesh or image file in this folder that another project reads (a copied project pointing back at it)
            raise ValueError('Files in this folder are read by models outside it, which would stop building: ' + ', '.join(readers[:8])
                             + (f' and {len(readers) - 8} more' if len(readers) > 8 else '') + '. Copy the files into those projects first.')
        from mtstudio.studio.studio_trash import put
        entry = put(root, manifest['source_path'])
        return {'deleted_folder_path': manifest['source_path'], 'deleted_source_paths': manifest['mt_files'], 'trash': entry}


def shared_transport(headers):
    return headers.get('X-MT-Transport')=='shared-workspace-v1'


def encode_json(headers, value, timing=None, delta=True):
    """A reply body as JSON bytes, in the shared transport when the browser asked for it, leaving out the records it says it holds
    (X-MT-Delta, see studio_delta) unless delta is False (a body that is saved and sent to anyone later must be whole).
    With a 'timing' dict, the seconds spent sharing records ('share') and writing the JSON ('json') are put in it."""
    if shared_transport(headers):
        from mtstudio.studio.studio_transport import shared_workspace
        from mtstudio.studio import studio_delta
        began=time.perf_counter()
        value=shared_workspace(value,studio_delta.parse(headers.get('X-MT-Delta')) if delta else None)
        if timing is not None:timing['share']=time.perf_counter()-began
    began=time.perf_counter()
    body=_dump_json(value)
    if timing is not None:timing['json']=time.perf_counter()-began
    return body


try:
    import orjson as _orjson       # about seven times faster than json.dumps on a 70 MB workspace reply (1.0 s to 0.14 s); optional
except ImportError:
    _orjson=None


def _dump_json(value):
    """Reply bytes. orjson writes the same numbers and text as json.dumps (the parsed result is identical); anything it does not take
    (a number beyond 64 bits, a type json also refuses) goes through json.dumps, which keeps the old errors. NaN and infinity, which
    json.dumps(allow_nan=False) refused, are sent as null."""
    if _orjson is not None:
        try:return _orjson.dumps(value,option=_orjson.OPT_NON_STR_KEYS)
        except (TypeError,ValueError):pass
    return json.dumps(value, allow_nan=False).encode('utf-8')


def server_timing(handler, timing):
    """The Server-Timing header text for a reply: each stage in 'timing' (seconds) and the total since the request came in, in
    milliseconds. The browser's developer tools show it under Network > Timing, and fetch can read it from the resource timing entry."""
    parts=dict(timing or {})
    started=getattr(handler,'started',None)
    if started is not None:parts['total']=time.perf_counter()-started
    return ', '.join(f'{name};dur={1000*seconds:.1f}' for name,seconds in parts.items())


def wants_gzip(headers, plain_length):
    return plain_length>65536 and accepts_gzip(headers)


def _on_this_computer(handler):
    """True for a request from this machine: compressing a 70 MB reply for a loopback connection costs about a second and saves nothing."""
    if os.environ.get('MT_COMPRESS_LOOPBACK'):return False      # for measuring the compressed path from this machine
    try:return str(handler.client_address[0]) in ('127.0.0.1','::1','::ffff:127.0.0.1')
    except (AttributeError,IndexError,TypeError):return False


def _own_host_name(name: str) -> bool:
    """A name that can only mean this computer: localhost, an IP address, or this machine's name.
    A page on another site that its DNS points at 127.0.0.1 sends its own name in both Origin and Host, so matching is not enough."""
    import ipaddress
    name = name.lower().strip('[]').rstrip('.')
    if name == 'localhost':
        return True
    try:
        ipaddress.ip_address(name)
        return True
    except ValueError:
        pass
    machine, full = _machine_names()
    return name in {machine, full} or name.split('.', 1)[0] == machine and '.' not in machine


_MACHINE_NAMES = None


def _machine_names() -> tuple[str, str]:
    """This computer's name and full name, looked up once: getfqdn asks DNS and can take seconds."""
    global _MACHINE_NAMES
    if _MACHINE_NAMES is None:
        _MACHINE_NAMES = (socket.gethostname().lower(), socket.getfqdn().lower())
    return _MACHINE_NAMES


def own_host(host: str | None) -> bool:
    """Whether a request was addressed to this computer by name. A page whose DNS name is pointed at 127.0.0.1 (DNS rebinding) is
    same-origin with itself and may read any GET reply (feedback bundles, version diffs, documents); its Host header still names its
    own site, so a Host that is not localhost, an IP address or this machine's name is refused. No Host (HTTP/1.0 tools) passes."""
    if host is None:
        return True
    name = urlparse('//' + host.strip()).hostname
    if not name or not _own_host_name(name):
        return False
    return True


def same_origin(origin: str | None, host: str | None) -> bool:
    """Whether a write may go ahead. A browser sends Origin on every POST, and a page on another site can still send a 'simple'
    text/plain POST without asking first (no-cors), so a write whose Origin is not this Studio's own page is refused. A request
    with no Origin (curl, tools, tests) is not from a web page and passes. The host must equal the Host header exactly, port included:
    another server on the same computer is another site."""
    if origin is None:
        return True
    parsed = urlparse(origin.strip())
    if parsed.scheme not in ('http', 'https') or not parsed.netloc or parsed.path not in ('', '/'):
        return False        # includes 'null', which a sandboxed frame or a file: page sends
    netloc = parsed.netloc.lower()
    hosts = {host.strip().lower()} if host else set()
    if parsed.scheme == 'http':     # a browser leaves the default port out of Origin; a Host header may still carry it
        hosts |= {value[:-3] for value in hosts if value.endswith(':80')}
    else:
        hosts |= {value[:-4] for value in hosts if value.endswith(':443')}
    return netloc in hosts and _own_host_name(parsed.hostname or '')


def send_json_bytes(handler, body, status=HTTPStatus.OK, plain_length=None, timing=None):
    """Send an encoded JSON body, gzipped when the browser takes it. With plain_length, 'body' is already gzipped (a saved reply).
    'timing' (seconds per stage, see encode_json) goes out as a Server-Timing header, with the gzip time added."""
    already = plain_length is not None
    plain_length = plain_length if already else len(body)
    compressed = already or (wants_gzip(handler.headers, plain_length) and not _on_this_computer(handler))
    if compressed and not already:
        import gzip
        began=time.perf_counter()
        body=gzip.compress(body,compresslevel=1)
        if timing is not None:timing['gzip']=time.perf_counter()-began
    handler.send_response(status)
    handler.send_header('Content-Type', 'application/json; charset=utf-8')
    handler.stages = dict(timing or {})      # for the request record (perf_log)
    handler.sent_bytes = len(body)
    if timing is not None:handler.send_header('Server-Timing', server_timing(handler, timing))
    if compressed:handler.send_header('Content-Encoding','gzip')
    handler.send_header('X-MT-Length', str(plain_length))     # what the browser receives once decompressed, for its download progress
    handler.send_header('Content-Length', str(len(body)))
    handler.send_header('Cache-Control', 'no-store')
    handler.end_headers()
    handler.wfile.write(body)


class StudioHandler(BaseHTTPRequestHandler):
    # The Server header names only the app: by default it would announce the Python version to anyone who asks
    # (a network scan found an old one that way). Error pages use the same two values.
    server_version = 'MT-Studio'
    sys_version = ''
    library_root = ROOT / 'model_library'

    def version_string(self):
        return self.server_version
    static_root = ROOT / 'ui' / 'dist'

    def json_response(self, value, status=HTTPStatus.OK):
        # 'build' is everything since the request arrived and before the reply was encoded: reading it, finding the answer
        timing = {'build': time.perf_counter() - self.started} if hasattr(self, 'started') else {}
        send_json_bytes(self, encode_json(self.headers, value, timing), status, timing=timing)

    def workspace_reply(self, relative):
        """A model's workspace: the saved reply when nothing it depends on has changed (see workspace_cache), else a fresh build,
        sent first and saved after."""
        from mtstudio.kernel.geometry_kernel import MESH_QUALITY
        from mtstudio.studio import load_progress
        from mtstudio.studio.workspace_cache import cache_for
        cache = cache_for(self.library_root) if self.headers.get('X-MT-Evaluation') != 'full' else None
        from mtstudio.kernel.geometry_kernel import MESH_DETAIL, SHEET_FLAT
        variant = {'quality': MESH_QUALITY.get(), 'shared': shared_transport(self.headers), **({'detail': MESH_DETAIL.get()} if MESH_DETAIL.get() else {}),
                   **({'flat': True} if SHEET_FLAT.get() else {})}
        began = time.perf_counter()
        if cache is not None:
            hit = cache.get_names(relative, variant)
            if hit is not None:
                gzipped, plain_length, lists, arrays = hit
                load_progress.stage('send')
                timing = {'cache': time.perf_counter() - began}      # a saved reply: nothing was built
                self.send_saved_reply(gzipped, plain_length, lists, variant, timing, arrays)
                from mtstudio.studio.call_warmup import warm_after_saved_open
                warm_after_saved_open(self.library_root, relative)   # then the call reuse is filled behind it, so the first edit is quick too
                return
        timing = {}
        stamp = cache.stamp(relative) if cache is not None else None
        if cache is not None: timing['stamp'] = time.perf_counter() - began      # what the cache needs to know the reply can be saved
        built = time.perf_counter()
        from mtstudio.language.mt_cancel import BuildCancelled
        try:
            from mtstudio.documents.role import is_document_file
            if is_document_file(self.library_root / relative):      # the open file of a project with only documents: read in the Documents workspace, nothing to build
                from mtstudio.studio.studio_library_workspace import unread_workspace
                result = {**unread_workspace(self.library_root, relative, ''), 'unread': False, 'warnings': []}
            else:
                with window():
                    result = authored_workspace(self.library_root, relative)
        except BuildCancelled:
            raise
        except ValueError as exc:      # its text does not read: it opens with the text and the reason, to be repaired in the Code view
            from mtstudio.studio.studio_library_workspace import unread_workspace
            result, cache = unread_workspace(self.library_root, relative, str(exc)), None      # not kept: a class it misses may be made in another file
        timing['build'] = time.perf_counter() - built
        load_progress.stage('send')
        body = encode_json(self.headers, result, timing)
        send_json_bytes(self, body, timing=timing)
        if cache is not None:
            # what is saved must be whole: a reply that leaves out what this browser holds is of no use to the next one. A browser that
            # sent X-MT-Delta got a shortened body, so the whole one is written again: on a thread of its own, so this connection is free
            # for the browser's next request (a bicycle's whole encode is 0.2-0.4 s; speed audit SPD-005)
            if self.headers.get('X-MT-Delta'):
                import threading
                headers = {'X-MT-Transport': self.headers.get('X-MT-Transport')} if self.headers.get('X-MT-Transport') else {}
                threading.Thread(target=lambda: cache.put(relative, variant, encode_json(headers, result, delta=False), stamp),
                                 name='workspace-cache-save', daemon=True).start()
            else:
                cache.put(relative, variant, body, stamp)
        stats = (result.get('evaluation_stats') or [{}])[0] if isinstance(result, dict) and isinstance(result.get('evaluation_stats'), list) else {}
        if isinstance(stats, dict) and stats.get('reused_calls') and not stats.get('executed_calls'):
            # the whole model came from its held results in one call: fill the calls inside it behind the reply, as after a saved reply,
            # so the first edit does not run all of them (speed audit SPD-001)
            from mtstudio.studio.call_warmup import warm_after_saved_open
            warm_after_saved_open(self.library_root, relative)

    def send_saved_reply(self, gzipped, plain_length, lists, variant, timing, arrays=None):
        """Send a saved workspace reply. A browser that keeps track of what it holds (X-MT-Delta) gets the records named, as in a built
        reply (studio_delta.register and attach), so its first edit sends only what changed; that costs unpacking the saved body."""
        import gzip
        from mtstudio.studio import studio_delta
        request = studio_delta.parse(self.headers.get('X-MT-Delta')) if lists and variant['shared'] else None
        if request is not None:
            began = time.perf_counter()
            plain = gzip.decompress(gzipped)
            named = studio_delta.attach(plain, studio_delta.register(request, lists, arrays))
            if named is not None:
                timing['name'] = time.perf_counter() - began
                send_json_bytes(self, named, timing=timing)
                studio_delta.warm(plain)      # what its records were, so the first edit sends moved solids as moved (behind the reply)
                return
        if wants_gzip(self.headers, plain_length):
            send_json_bytes(self, gzipped, plain_length=plain_length, timing=timing)
        else:
            send_json_bytes(self, gzip.decompress(gzipped), timing=timing)

    def parse_request(self):
        self.started = time.perf_counter()      # for the Server-Timing header
        ok = super().parse_request()
        if ok:   # Graphics > Display quality arrives as a header, so every route meshes at the user's chosen detail
            from mtstudio.kernel import geometry_kernel
            value = self.headers.get('X-Mesh-Quality', 'normal')
            geometry_kernel.MESH_QUALITY.set(value if value in geometry_kernel.QUALITY_FACTORS else 'normal')
            try:   # Browser > body > Mesh detail: {output port or label: quality} for some bodies
                detail = json.loads(self.headers.get('X-Mesh-Detail', '') or '{}')
                detail = {str(key): str(value) for key, value in detail.items() if str(value) in geometry_kernel.QUALITY_FACTORS} if isinstance(detail, dict) else {}
            except ValueError:
                detail = {}
            geometry_kernel.MESH_DETAIL.set(detail or None)
            geometry_kernel.SHEET_FLAT.set(self.headers.get('X-Sheet-Flat', '') == '1')   # Sheet > Flatten for the file asked about (audit SM-005)
        return ok

    def read_json(self):
        length = int(self.headers.get('Content-Length', '0'))
        limit = 40_000_000 if self.path.startswith('/api/presentations/image') else 12_000_000 if self.path.startswith(('/api/harness/attachments/save', '/api/chat/drawing-pages', '/api/chat/drawing-answer', '/api/harness/live/start', '/api/docs/trial')) else 8_000_000 if self.path.startswith(('/api/library/open-file', '/api/materials/import', '/api/feedback/import', '/api/docs/import')) else 8_000_000 if self.path.startswith('/api/chat/message') else 2_000_000
        if length < 0 or length > limit: raise ValueError('Request body exceeds the allowed size')
        def invalid_constant(value): raise ValueError('JSON values must be finite')
        value = json.loads(self.rfile.read(length), parse_constant=invalid_constant)
        if not isinstance(value, dict): raise ValueError('Request must be a JSON object')
        return value

    def send_response(self, code, message=None):
        self.status_sent = int(code)
        super().send_response(code, message)

    def note_request(self, method):
        """Add this request to the always-on timing record (perf_log): API routes only, never raising."""
        try:
            if not self.path.startswith('/api/') or self.path.startswith('/api/perf'):return
            from mtstudio.studio import perf_log
            perf_log.record(method, self.path, getattr(self, 'status_sent', 0), time.perf_counter() - self.started,
                            getattr(self, 'stages', None), getattr(self, 'sent_bytes', 0))
        except Exception:
            pass

    def _foreign_host(self) -> bool:
        """True (and answered 403) when the Host header names another site: see own_host."""
        if own_host(self.headers.get('Host')):
            return False
        self.close_connection = True
        self.json_response({'error': 'Refused: this request was addressed to another site'}, HTTPStatus.FORBIDDEN)
        return True

    def do_GET(self):
        from mtstudio.language.mt_call_cache import reuse_calls
        if self._foreign_host():
            self.note_request('GET')
            return
        if urlparse(self.path).path == '/api/runs/events':     # live run updates, a stream held on this thread (run_events)
            from mtstudio.studio import run_events
            run_events.serve(self)
            return
        from mtstudio.studio import gc_pause
        try:
            with reuse_calls(self.headers.get('X-MT-Evaluation')!='full'), gc_pause.paused(urlparse(self.path).path in gc_pause.ROUTES):
                self._get()
        finally:
            self.note_request('GET')

    def _get(self):
        route = urlparse(self.path)
        try:
            if route.path == '/mcp':
                from mtstudio.studio import studio_mcp
                studio_mcp.get(self)
                return
            if route.path == '/api/plugins':     # plugins found, their state and the ribbon tabs of the enabled ones (studio_plugins)
                from mtstudio.studio import studio_plugins
                self.json_response({**studio_plugins.listing(self.library_root), 'ribbon': studio_plugins.ribbon(self.library_root)})
                return
            if route.path == '/api/me':     # who uses this window: the name this computer's Git uses, offered when none is set (studio_person)
                from mtstudio.studio import studio_person
                self.json_response(studio_person.suggest())
                return
            if route.path == '/api/view-mirror':     # the live window mirror: an agent's newest view after the window's last (view_mirror)
                from mtstudio.studio import view_mirror
                try:
                    after = int((parse_qs(route.query).get('after') or ['0'])[0])
                except ValueError:
                    after = 0
                self.json_response(view_mirror.since(after))
                return
            if route.path == '/api/mcp/settings':     # outside agents: the person's access setting and how to connect (studio_mcp)
                from mtstudio.studio import studio_mcp
                self.json_response(studio_mcp.settings(self.library_root, self.server.server_port))
                return
            if route.path == '/api/mcp/questions':     # what agents outside the Studio ask the person (harness/outside_questions.py)
                from mtstudio.harness import outside_questions
                self.json_response({'questions': outside_questions.listing(self.library_root)})
                return
            if route.path == '/api/harness/web':     # may the Chat and the agents open web pages (harness/web_tools.py)
                from mtstudio.harness import web_tools
                self.json_response({'use': 'on' if web_tools.allowed(self.library_root) else 'off', 'set': web_tools._settings_path(self.library_root).is_file()})
                return
            if route.path == '/api/opencode':     # OpenCode in the Chat's model menu: is it here, and its models (harness/opencode_acp.py)
                from mtstudio.harness import opencode_acp
                self.json_response(opencode_acp.status(self.library_root, fresh='fresh=1' in (route.query or '')))
                return
            if route.path == '/api/claude-agent':     # the Claude Agent in the same menu (harness/claude_acp.py): installed, a key or not (never the key), its models
                from mtstudio.harness import claude_acp
                self.json_response(claude_acp.status(self.library_root))
                return
            if route.path == '/api/chat/loaded':      # the model chip's dot: is the chat model in memory now (no warming)
                from mtstudio.studio.chat.service import ModelConfig
                service = chat_service(self.library_root)
                self.json_response({'loaded': service.loaded(ModelConfig.load(self.library_root))})
                return
            if route.path == '/api/chat/status':
                service = chat_service(self.library_root)
                if os.environ.get('MT_CHAT_WARM') == '1' and not os.environ.get('MT_CHAT_NO_WARM'):   # opt-in only: a refreshed, empty Studio
                    # loaded the chat model into the GPUs for 30 minutes every time (the person, 2026-12-11); the first question loads it
                    from mtstudio.studio.chat.service import ModelConfig
                    service.warm(ModelConfig.load(self.library_root))
                self.json_response(service.status())
            elif route.path in {'/api/chat/model', '/api/chat/model/models'}:
                from mtstudio.studio.chat import model as chat_model
                if route.path.endswith('/models'): result = chat_model.list_models(parse_qs(route.query).get('base_url', [''])[0])
                else: result = {'saved': chat_model.public(chat_model.load_saved(self.library_root)), 'effective': chat_service(self.library_root).status(),
                                'claude': chat_model.claude_options()}
                self.json_response(result)
            elif route.path == '/api/knowledge/projects':
                self.json_response({'projects': knowledge_index(self.library_root).projects()})
            elif route.path == '/api/knowledge/visualization':
                relative = parse_qs(route.query).get('path', [''])[0]
                self.json_response(knowledge_index(self.library_root).visualization_graph(relative))
            elif route.path == '/api/knowledge/library-map':
                query = parse_qs(route.query)      # the open project's map by default; the whole library only when asked for (scope=library)
                index = knowledge_index(self.library_root)
                if query.get('scope', [''])[0] == 'library':      # only an explicit whole-library read fills an empty cache on all cores (library_prewarm)
                    from mtstudio.studio import library_prewarm
                    library_prewarm.prewarm(self.library_root)
                    self.json_response(index.library_map())
                else: self.json_response(index.scoped_map(query.get('project', [''])[0] or None, query.get('path', [''])[0] or None))
            elif route.path in {'/api/knowledge/graph','/api/knowledge/producers'}:
                query=parse_qs(route.query)
                project=query.get('project',[''])[0]
                index=knowledge_index(self.library_root)
                result=index.graph(project,query.get('path',[''])[0]) if route.path.endswith('/graph') else index.producers(project,query.get('type',[''])[0])
                self.json_response(result)
            elif route.path == '/api/motion/simulate/status':
                from mtstudio.motion import run as motion_run
                self.json_response(motion_run.status())
            elif route.path == '/api/motion/clashes/status':
                from mtstudio.motion import clashes as motion_clashes
                self.json_response(motion_clashes.status())
            elif route.path == '/api/studies':
                from mtstudio.studio import studio_studies
                self.json_response(studio_studies.listing(self.library_root, parse_qs(route.query).get('project', [''])[0]))
            elif route.path == '/api/studies/read':
                from mtstudio.studio import studio_studies
                query = parse_qs(route.query)
                self.json_response(studio_studies.read(self.library_root, query.get('project', [''])[0], query.get('name', [''])[0]))
            elif route.path == '/api/twin/state':
                from mtstudio.robotics.twin import TWIN
                self.json_response(TWIN.state())
            elif route.path.startswith('/api/optimization/'):
                from mtstudio.optimization import manager
                try:
                    result = manager.handle_get(self.library_root, route.path.rsplit('/', 1)[-1], parse_qs(route.query))
                except LookupError:
                    self.json_response({'error': 'Unknown endpoint'}, HTTPStatus.NOT_FOUND); return
                self.json_response(result)
            elif route.path == '/api/git/status':
                from mtstudio.studio import studio_git
                self.json_response(studio_git.status(ROOT))
            elif route.path.startswith('/api/feedback'):
                from mtstudio.studio import studio_feedback as feedback
                query = {key: values[0] for key, values in parse_qs(route.query).items()}
                kind = route.path
                if kind == '/api/feedback': result = feedback.listing(self.library_root, query.get('kind') or None, query.get('status') or None)
                elif kind == '/api/feedback/read': result = feedback.read(self.library_root, query.get('id'))
                elif kind == '/api/feedback/digest': result = feedback.digest(self.library_root)
                elif kind == '/api/feedback/bundle': result = feedback.bundle(self.library_root, [item for item in (query.get('ids') or '').split(',') if item])
                else: self.json_response({'error': 'Unknown endpoint'}, HTTPStatus.NOT_FOUND); return
                self.json_response(result)
            elif route.path.startswith('/api/versions') or route.path.startswith('/api/diagrams') or route.path == '/api/agentic/lifecycle':
                from mtstudio.studio import studio_agent_runs, studio_diagrams, studio_versions as versions
                query = {key: values[0] for key, values in parse_qs(route.query).items()}
                project, kind = query.get('project'), route.path
                if kind == '/api/versions': result = versions.overview(self.library_root)
                elif kind == '/api/versions/status': result = versions.status(self.library_root, project)
                elif kind == '/api/versions/history': result = versions.history(self.library_root, project, query.get('path') or None, query.get('limit') or 60, checkpoints=query.get('checkpoints') == '1', skip=query.get('skip') or 0)
                elif kind == '/api/versions/diff': result = versions.diff(self.library_root, project, query.get('path'), query.get('before') or 'HEAD', query.get('after') or versions.WORKING)
                elif kind == '/api/versions/mermaid': result = {'mermaid': versions.history_mermaid(self.library_root, project)}
                elif kind == '/api/agentic/lifecycle': result = {'mermaid': studio_agent_runs.lifecycle_mermaid(), 'states': studio_agent_runs.STATES}
                elif kind == '/api/diagrams': result = studio_diagrams.listing(self.library_root, project)
                elif kind == '/api/diagrams/read': result = studio_diagrams.read(self.library_root, project, query.get('name'))
                else: self.json_response({'error': 'Unknown endpoint'}, HTTPStatus.NOT_FOUND); return
                self.json_response(result)
            elif route.path in {'/api/docs/list', '/api/docs/read', '/api/docs/search', '/api/docs/links', '/api/docs/cells', '/api/docs/conflicts', '/api/docs/adapters', '/api/docs/lookup', '/api/docs/models', '/api/docs/applicable', '/api/docs/closure', '/api/docs/table-graph', '/api/docs/table-card', '/api/docs/figure', '/api/knowledge/tables', '/api/knowledge/model'}:
                from mtstudio.studio import studio_documents as documents
                query = {key: values[0] for key, values in parse_qs(route.query).items()}
                if route.path == '/api/docs/list': result = documents.listing(self.library_root, query.get('project'))
                elif route.path == '/api/docs/read': result = documents.read(self.library_root, query.get('path'))
                elif route.path == '/api/docs/figure': result = documents.figure(self.library_root, query.get('path'), query.get('anchor'))
                elif route.path == '/api/docs/links': result = documents.links_of(self.library_root, query.get('path'), query.get('anchor'))
                elif route.path == '/api/docs/cells': result = documents.cells_of(self.library_root, query.get('path') or '')
                elif route.path == '/api/docs/conflicts': result = documents.conflicts(self.library_root, query.get('path'), query.get('project'))
                elif route.path == '/api/docs/adapters': result = documents.adapters()
                elif route.path == '/api/docs/models': result = documents.models_of(self.library_root, query.get('project'))
                elif route.path == '/api/docs/closure': result = documents.closure_of(self.library_root, query.get('path'), query.get('project'))
                elif route.path == '/api/knowledge/tables': result = documents.knowledge_tables(self.library_root, query.get('project'))
                elif route.path == '/api/knowledge/model':
                    from mtstudio.studio import studio_knowledge
                    result = studio_knowledge.model_knowledge(self.library_root, query.get('path') or '')
                elif route.path == '/api/docs/table-card': result = documents.table_card_of(self.library_root, query.get('path'), query.get('anchor'), query.get('project'))
                elif route.path == '/api/docs/table-graph': result = documents.table_graph_of(self.library_root, query.get('path'), query.get('anchor'), query.get('detail'), query.get('project'))
                elif route.path == '/api/docs/applicable': result = documents.applicable(self.library_root, query.get('path'), query.get('anchor'), query.get('project'))
                elif route.path == '/api/docs/lookup': result = documents.lookup_table(self.library_root, query.get('ref', ''), query.get('where') or '{}', query.get('column'), query.get('project'))
                else: result = documents.find(self.library_root, query.get('q', ''), query.get('project'), query.get('kind'))
                self.json_response(result)
            elif route.path == '/api/help/models':   # the Ollama models the helper can be tried with (Helper answers: model alone / with the manual)
                from mtstudio.studio import help_manual
                self.json_response(help_manual.models(self.library_root))
            elif route.path == '/api/help/digest':   # the helper's answers, followed or not: for whoever improves it (studio_help_log)
                from mtstudio.studio import studio_help_log
                self.json_response(studio_help_log.digest(self.library_root))
            elif route.path == '/api/help/voice':   # can Oscar speak here, and if not, why not
                from mtstudio.studio import studio_voice
                self.json_response(studio_voice.statuses())
            elif route.path == '/api/harness/skills/from-words':   # a skill a model is writing: how far, and the draft (harness/skill_from_words.py)
                from mtstudio.harness import skill_from_words
                try:
                    self.json_response(skill_from_words.status((parse_qs(route.query).get('job') or [''])[0]))
                except ValueError as error:
                    self.json_response({'error': str(error)}, status=HTTPStatus.BAD_REQUEST)
            elif route.path in ('/api/plugins/from-words', '/api/harness/drafts', '/api/harness/drafts/read'):   # a plugin a model is writing; the skill and plugin drafts waiting for a person (harness/maker.py)
                from mtstudio.harness import maker, plugin_from_words
                query = {key: values[0] for key, values in parse_qs(route.query).items()}
                try:
                    if route.path.endswith('from-words'): self.json_response(plugin_from_words.status(query.get('job') or ''))
                    elif route.path.endswith('read'): self.json_response(maker.read(self.library_root, query.get('id') or ''))
                    else: self.json_response({'drafts': maker.listing(self.library_root, query.get('kind') or '', query.get('project'))})
                except ValueError as error:
                    self.json_response({'error': str(error)}, status=HTTPStatus.BAD_REQUEST)
            elif route.path == '/api/harness/skills/from-runs':   # the applied runs a person can make a skill from (harness/skill_from_runs.py)
                from mtstudio.harness import skill_from_runs
                query = {key: values[0] for key, values in parse_qs(route.query).items()}
                try:
                    self.json_response({'runs': skill_from_runs.applied_runs(self.library_root, query.get('project') or '')})
                except ValueError as error:
                    self.json_response({'error': str(error)}, status=HTTPStatus.BAD_REQUEST)
            elif route.path == '/api/harness/quality-report':   # what agents' builds keep getting wrong, and which skill or tool to improve (harness/quality_report.py)
                from mtstudio.harness import quality_report
                found = quality_report.report(self.library_root)
                self.json_response({**found, 'markdown': quality_report.markdown(found)})
            elif route.path == '/api/harness/mcp-servers':   # a project's MCP servers (harness/mcp.json) and the ones enabled plugins suggest
                from mtstudio.studio import studio_plugins
                query = {key: values[0] for key, values in parse_qs(route.query).items()}
                if query.get('project'):   # PG-018
                    from mtstudio.harness import brief as project_briefs
                    try:
                        project_briefs.project_folder(self.library_root, query['project'])
                    except ValueError as error:
                        self.json_response({'error': str(error)}, status=HTTPStatus.BAD_REQUEST); return
                self.json_response(studio_plugins.mcp_page(self.library_root, query.get('project') or ''))
            elif route.path in {'/api/harness/inbox', '/api/harness/brief', '/api/harness/evaluators', '/api/harness/runs', '/api/harness/runs/read', '/api/harness/runs/activity', '/api/harness/runs/live', '/api/harness/evidence', '/api/harness/loadcases', '/api/harness/rules', '/api/harness/baselines', '/api/harness/sources', '/api/harness/spec', '/api/harness/skills', '/api/harness/skills/evals', '/api/harness/models', '/api/harness/missions', '/api/harness/agents', '/api/harness/project-memory', '/api/harness/project-file', '/api/harness/automations', '/api/harness/usage', '/api/harness/project-agents'}:
                from mtstudio.studio import studio_harness as harness, studio_agents as agents
                query = {key: values[0] for key, values in parse_qs(route.query).items()}
                if query.get('project'):   # every project route answers an unknown or '..' project the same way: 400 with the reason (PG-018)
                    from mtstudio.harness import brief as project_briefs
                    try:
                        project_briefs.project_folder(self.library_root, query['project'])
                    except ValueError as error:
                        self.json_response({'error': str(error)}, status=HTTPStatus.BAD_REQUEST); return
                if route.path.endswith('/skills'): self.json_response(agents.skills_list(self.library_root, query.get('project') or '')); return
                if route.path.endswith('/skills/evals'): self.json_response(agents.skills_evals_read(query.get('project') or '', query.get('name') or '', self.library_root)); return
                if route.path.endswith('/models'): self.json_response(agents.models(self.library_root, query.get('model') or '')); return
                if route.path.endswith('/missions'): self.json_response(agents.missions(self.library_root, query.get('project') or '')); return
                if route.path.endswith('/usage') or route.path.endswith('/project-agents'):   # what a project's runs cost; the agents written for it (harness/agents.py)
                    from mtstudio.harness import agents as definitions
                    name = query.get('project') or ''
                    if route.path.endswith('/usage') and query.get('export') == 'jsonl':   # the runs and their tool calls as JSON Lines (HB-031)
                        import tempfile
                        from mtstudio.harness import run_stats
                        with tempfile.TemporaryDirectory() as scratch:
                            out = Path(scratch) / 'runs.jsonl'
                            run_stats.export(self.library_root, name, out)
                            self.json_response({'jsonl': out.read_text(encoding='utf-8')}); return
                    if route.path.endswith('/usage'):   # with outcomes over time, by week or by what a person picked (HB-031)
                        from mtstudio.harness import run_stats
                        by = query.get('by') if query.get('by') in run_stats.BY else 'week'
                        self.json_response({**definitions.usage(self.library_root, name), 'outcomes': run_stats.stats(self.library_root, name, by)}); return
                    self.json_response(definitions.project_agents(self.library_root, name)); return
                if route.path == '/api/harness/inbox':   # what needs the person now, across projects (LD-006)
                    from mtstudio.harness import inbox
                    self.json_response(inbox.items(self.library_root)); return
                if route.path.endswith('/automations'):   # what a person switched on for the project and what it did (harness/automations.py)
                    from mtstudio.harness import automations
                    self.json_response({**automations.state(self.library_root, query.get('project') or ''), **({} if query.get('catalog') == '0' else {'catalog': automations.catalog()})}); return
                if route.path.endswith('/project-file'):   # the project's PROJECT.md, as every assistant reads it (harness/project_file.py)
                    from mtstudio.harness import project_file
                    self.json_response(project_file.read(self.library_root, query.get('project') or '')); return
                if route.path.endswith('/project-memory'):   # the Brief and the person's rules, as every assistant reads them (harness/project_memory.py)
                    from mtstudio.harness import project_memory
                    self.json_response(project_memory.summary(self.library_root, query.get('project') or '')); return
                if route.path.endswith('/agents'):   # every assistant, its model and why (harness/agents.py)
                    from mtstudio.harness import agents as definitions
                    self.json_response(definitions.describe(self.library_root, {key: value for key, value in query.items() if key.startswith('assistant.')})); return
                if route.path.endswith('/spec'): self.json_response(harness.spec_get(self.library_root, query.get('project'), query.get('model') or '', query.get('agent_model') or ''))
                elif route.path.endswith('/sources'): self.json_response(harness.sources_read(self.library_root, query.get('project')))
                elif route.path.endswith('/loadcases'): self.json_response(harness.loadcases_read(self.library_root, query.get('project')))
                elif route.path.endswith('/rules'): self.json_response(harness.rules_read(self.library_root, query.get('project')))
                elif route.path.endswith('/baselines'): self.json_response(harness.baselines_read(self.library_root, query.get('project')))
                elif route.path.endswith('/evidence'): self.json_response(harness.evidence(self.library_root, query.get('project'), query.get('source_path') or None, query.get('requirement') or None, int(query.get('limit') or 60)))
                elif route.path.endswith('/runs/read'): self.json_response(harness.run_read(self.library_root, query.get('project'), query.get('id')))
                elif route.path.endswith('/runs/activity'):   # what an agent is doing, from event `since` on (harness/run_activity.py)
                    from mtstudio.harness import run_activity
                    try:
                        self.json_response(run_activity.read(self.library_root, query.get('project') or '', query.get('id') or '', int(query.get('since') or 0)))
                    except ValueError as error:
                        self.json_response({'error': str(error)}, status=HTTPStatus.BAD_REQUEST)
                elif route.path.endswith('/runs/live'):   # outside agents working on the project now, before they hand in
                    from mtstudio.harness import run_activity
                    self.json_response({'sessions': run_activity.live_sessions(self.library_root, query.get('project') or '')})
                elif route.path.endswith('/runs'): self.json_response(harness.run_list(self.library_root, query.get('project'), query.get('model') or ''))
                else: self.json_response(harness.overview(self.library_root, query.get('project')) if route.path.endswith('/brief') else harness.catalog())
            elif route.path == '/api/harness/runs/waiting':   # proposals waiting for a person, per file: the library's pill
                from mtstudio.harness import runs as agent_runs
                self.json_response({'files': agent_runs.waiting(self.library_root)})
            elif route.path == '/api/library':
                # The library is a pointer: this lists its shape (folders, file names) and parses nothing. ?details=1 is the explicit whole-library read
                # (every file parsed, or found in the cache); the panel asks for one folder's details with /api/library/details when it is opened.
                whole = parse_qs(route.query).get('details', [''])[0] == '1'
                if whole:      # only the explicit whole-library read fills an empty cache on all cores (library_prewarm); the shape never does
                    from mtstudio.studio import library_prewarm
                    library_prewarm.prewarm(self.library_root)
                from mtstudio.studio.library_files import library_elsewhere, library_files
                from mtstudio.studio import library_main
                folders = library_folders(self.library_root)
                entries = library_inventory(self.library_root) if whole else library_shape(self.library_root)
                self.json_response({'entries': entries, **library_main.listing(self.library_root, entries),
                                    'projects': library_projects(self.library_root),
                                    'folders': folders, 'files': library_files(self.library_root, folders), 'elsewhere': library_elsewhere(self.library_root, folders), 'tags': project_tags(self.library_root),
                                    'groups': project_groups(self.library_root), 'modified': library_modified(self.library_root), 'lazy': not whole})
            elif route.path == '/api/library/unfinished':      # work an agent did not hand in, and unsaved changes of a page kept on disk
                from mtstudio.harness import unfinished
                self.json_response({'work': unfinished.listing(self.library_root), 'pages': unfinished.pages(self.library_root)})
            elif route.path == '/api/library/trash':
                from mtstudio.studio import studio_trash
                self.json_response({'trash': studio_trash.listing(self.library_root)})
            elif route.path == '/api/library/details':      # the parsed summaries of one folder's models, or of the named files: parsed now, kept in the index
                query = parse_qs(route.query)
                paths = query.get('path', [])
                self.json_response({'entries': library_details(self.library_root, paths) if paths else library_folder_details(self.library_root, query.get('folder', [''])[0])})
            elif route.path == '/api/library/changes':      # what changed on disk since the page last asked (diskWatch.js)
                from mtstudio.studio.library_changes import library_changes
                self.json_response(library_changes(self.library_root, parse_qs(route.query).get('open', [])))
            elif route.path == '/api/library/structure':      # a project as its main assembly is put together; counted=1 builds it for the counts the code does not give
                from mtstudio.studio import library_structure
                query = parse_qs(route.query)
                self.json_response((library_structure.counted if query.get('counted', [''])[0] == '1' else library_structure.structure)(self.library_root, query.get('project', [''])[0]))
            elif route.path == '/api/library/blank':   # an Untitled draft: still empty, and the project it was opened from
                from mtstudio.studio.blank_files import describe
                self.json_response(describe(self.library_root, parse_qs(route.query).get('path', [''])[0]))
            elif route.path == '/api/library/new-model':   # where a new model goes and a name that is free on disk right now
                from mtstudio.studio.studio_new_model import suggest_new_model
                query = parse_qs(route.query)
                self.json_response(suggest_new_model(self.library_root, query.get('project', [''])[0] or None, query.get('new', [''])[0] == '1'))
            elif route.path == '/api/library/folder':
                relative = parse_qs(route.query).get('path', [''])[0]
                self.json_response(folder_manifest(self.library_root, relative))
            elif route.path == '/api/materials':
                from mtstudio.kernel import materials
                table = materials.catalog(self.library_root)
                self.json_response({'materials': [{'name': name, **row} for name, row in sorted(table.items())],
                                    'imported': sum(1 for row in table.values() if row.get('source'))})
            elif route.path == '/api/sheet/forming-tools':      # the forming-tool catalogue for the drawer (Sheet > Forms > Tool catalogue)
                from mtstudio.kernel import geometry_sheet_catalogue as forming
                try:
                    self.json_response({'tools': forming.listing(self.library_root), 'file': forming.USER_FILE})
                except ValueError as error:      # a forming_tools.json that does not read: the built-in tools, and why
                    tools = [{'name': name, **entry, 'sizes': forming.sizes_text(entry), 'builtIn': True} for name, entry in forming.BUILT_IN.items()]
                    self.json_response({'tools': tools, 'file': forming.USER_FILE, 'error': str(error)})
            elif route.path == '/api/materials/prices':
                from mtstudio.kernel import material_prices
                self.json_response({'prices': material_prices.listing(self.library_root), 'stale_days': material_prices.STALE_DAYS})
            elif route.path == '/api/perf':       # how long the Studio has been taking to answer (perf_log); ?since=<unix seconds>
                from mtstudio.studio import perf_log
                query = parse_qs(route.query)
                self.json_response(perf_log.summary(float(query.get('since', ['0'])[0] or 0)))
            elif route.path == '/api/about':
                from mtstudio.studio.studio_about import identity
                about = identity(self.library_root, self.server.server_address[0], self.server.server_port)
                seen = getattr(self.server, 'page_seen', None)   # when an open Studio page last asked (?page=1): the launcher opens no second tab
                about['page_seen_ago'] = None if seen is None else round(time.monotonic() - seen, 1)
                self.json_response(about)
            elif route.path == '/api/studio/update-log':      # why the last update stopped (the window shows it when the Studio did not restart)
                from mtstudio.studio import studio_freshness
                self.json_response({'log': studio_freshness.update_log()})
            elif route.path == '/api/working':        # what an assistant is doing now: the scripts ask before they stop this Studio (working_now.py)
                from mtstudio.studio import working_now
                self.json_response(working_now.now(self.library_root))
            elif route.path == '/api/page-alive':     # an open Studio page, even a hidden tab, says it is there: the launcher opens no second tab
                self.server.page_seen = time.monotonic()
                self.json_response({'ok': True})
            elif route.path == '/api/freshness':      # is this Studio behind the code on disk? (the status bar asks every half minute)
                from mtstudio.studio import studio_freshness
                if 'page=1' in (route.query or ''):
                    self.server.page_seen = time.monotonic()   # an open page's status bar, not the launcher's probe
                self.json_response(studio_freshness.freshness(self.static_root, self.server.server_port))
            elif route.path == '/api/library/import/step/status':
                from mtstudio.studio import step_import
                self.json_response(step_import.status(parse_qs(route.query).get('job', [''])[0]))
            elif route.path == '/api/library/build':   # a model build's progress (modules done of the model's statements), for the Updating notice
                from mtstudio.language import mt_cancel
                self.json_response(mt_cancel.progress(parse_qs(route.query).get('path', [''])[0]))
            elif route.path == '/api/library/progress':
                from mtstudio.studio import load_progress
                self.json_response(load_progress.read(parse_qs(route.query).get('load', [''])[0]))
            elif route.path == '/api/library/graph':   # the node graph from the declarations alone, shown while the model builds
                from mtstudio.studio.studio_library_workspace import workspace_graph
                self.json_response(workspace_graph(self.library_root, parse_qs(route.query).get('path', [''])[0]))
            elif route.path == '/api/library/source':
                self.json_response(library_source(self.library_root, parse_qs(route.query).get('path', [''])[0]))
            elif route.path == '/api/library/workspace':
                from mtstudio.studio import load_progress
                query = parse_qs(route.query)
                relative = query.get('path', [''])[0]
                token, ok = load_progress.begin(query.get('load', [''])[0], relative), False
                try:
                    self.workspace_reply(relative)
                    ok = True
                finally:
                    load_progress.finish(token, ok)
            elif route.path == '/api/docs/picture':   # the picture file a figure names (documents/figures.py)
                from mtstudio.documents import figures
                query = {key: values[0] for key, values in parse_qs(route.query).items()}
                found = figures.picture(self.library_root, query.get('path', ''), query.get('anchor', ''))
                self.send_response(HTTPStatus.OK)
                self.send_header('Content-Type', found['type'])
                self.send_header('Content-Length', str(len(found['data'])))
                self.send_header('X-Content-Type-Options', 'nosniff')
                self.send_header('Content-Security-Policy', "sandbox; default-src 'none'; style-src 'unsafe-inline'")   # an SVG may hold a script; here it can never run
                self.send_header('Cache-Control', 'no-cache')
                self.end_headers()
                self.wfile.write(found['data'])
            elif route.path == '/api/docs/native':   # the file a document was made from, shown beside it in the viewer (a PDF)
                from mtstudio.documents import cite_file
                native = cite_file.native(self.library_root, parse_qs(route.query).get('path', [''])[0])
                self.send_response(HTTPStatus.OK)
                self.send_header('Content-Type', native['type'])
                self.send_header('Content-Length', str(len(native['data'])))
                self.send_header('Content-Disposition', 'inline')
                self.send_header('X-Content-Type-Options', 'nosniff')
                if native['type'] != 'application/pdf':   # Chrome's own PDF viewer does not run inside a sandbox; every other file type is shown sandboxed
                    self.send_header('Content-Security-Policy', "sandbox")
                else:   # the viewer still shows the PDF; scripts in the page it makes never run (DOC-094)
                    self.send_header('Content-Security-Policy', "script-src 'none'; object-src 'self'; base-uri 'none'; form-action 'none'")
                self.send_header('Cache-Control', 'no-cache')
                self.end_headers()
                self.wfile.write(native['data'])
            elif route.path == '/api/library/file':   # a picture or a text document of a project, for the Library to show
                from mtstudio.studio import library_files
                try:
                    kind, data = library_files.read_file(self.library_root, parse_qs(route.query).get('path', [''])[0])
                except ValueError as error:
                    self.json_response({'error': str(error)}, status=HTTPStatus.NOT_FOUND)
                    return
                self.send_response(HTTPStatus.OK)
                self.send_header('Content-Type', kind)
                self.send_header('Content-Length', str(len(data)))
                self.send_header('X-Content-Type-Options', 'nosniff')
                self.send_header('Cache-Control', 'no-cache')
                self.end_headers()
                self.wfile.write(data)
            elif route.path == '/api/library/asset':   # a decal's image, from inside the library
                from mtstudio.kernel.geometry_decal import IMAGE_TYPES, asset_file
                file = asset_file(parse_qs(route.query).get('path', [''])[0])
                data = file.read_bytes()
                self.send_response(HTTPStatus.OK)
                self.send_header('Content-Type', IMAGE_TYPES[file.suffix.lower()])
                self.send_header('Content-Length', str(len(data)))
                self.send_header('Cache-Control', 'no-cache')
                self.end_headers()
                self.wfile.write(data)
            elif route.path == '/api/presentations/list':
                from mtstudio.studio.studio_presentations import list_presentations
                query = parse_qs(route.query)
                self.json_response({'presentations': list_presentations(self.library_root, query.get('model', [''])[0] or None, query.get('project', [''])[0] or None)})
            elif route.path == '/api/presentations/image':
                from mtstudio.studio.studio_presentations import IMAGE_TYPES, image_file
                file = image_file(self.library_root, parse_qs(route.query).get('path', [''])[0])
                data = file.read_bytes()
                self.send_response(HTTPStatus.OK)
                self.send_header('Content-Type', IMAGE_TYPES[file.suffix.lower()])
                self.send_header('Content-Length', str(len(data)))
                self.send_header('Cache-Control', 'no-cache')
                self.end_headers()
                self.wfile.write(data)
            elif route.path == '/api/drawings/list':
                from mtstudio.studio.studio_drawings import list_drawings
                self.json_response({'drawings': list_drawings(self.library_root)})
            elif route.path == '/api/drawings/render':
                from mtstudio.studio.studio_drawings import render_drawing
                query = parse_qs(route.query)
                fmt = query.get('format', ['json'])[0]
                if fmt not in ('json', 'svg', 'pdf', 'dxf', 'inspection'):
                    raise ValueError('format must be json, svg, pdf, dxf or inspection')
                result = render_drawing(self.library_root, query.get('path', [''])[0], fmt=fmt)
                if fmt == 'json':
                    self.json_response(result)
                else:
                    data, filename, content_type = result
                    self.send_response(HTTPStatus.OK)
                    self.send_header('Content-Type', content_type)
                    self.send_header('Content-Length', str(len(data)))
                    self.send_header('Content-Disposition', f'attachment; filename="{filename}"')
                    self.send_header('Cache-Control', 'no-store')
                    self.end_headers()
                    self.wfile.write(data)
            elif route.path == '/api/library/analysis':   # Inspect analyses (P5): measure, section, surface quality, checks; JSON with a 3D overlay
                import json as _json
                from mtstudio.studio.studio_analysis import run_analysis
                query = parse_qs(route.query)
                options = _json.loads(query.get('options', ['{}'])[0] or '{}')
                if not isinstance(options, dict):
                    raise ValueError('options must be a JSON object')
                self.json_response(run_analysis(self.library_root, query.get('path', [''])[0], query.get('kind', [''])[0], options))
            elif route.path.startswith('/api/robotics/'):   # the Robotics workspace (studio_robotics)
                from mtstudio.studio import studio_robotics
                try:
                    self.json_response(studio_robotics.handle_get(self.library_root, route.path, {key: values[0] for key, values in parse_qs(route.query).items()}))
                except KeyError:
                    self.json_response({'error': 'Unknown endpoint'}, HTTPStatus.NOT_FOUND)
                except (ValueError, OSError) as error:
                    self.json_response({'error': str(error)}, HTTPStatus.BAD_REQUEST)
            elif route.path.startswith('/api/p6/'):   # rules dialogs, links, slicer (studio_p6)
                from mtstudio.studio import studio_p6
                self.json_response(studio_p6.handle_get(self.library_root, route.path, {key: values[0] for key, values in parse_qs(route.query).items()}))
            elif route.path == '/api/library/import/step/projects':   # the ones a newer STEP file can update
                from mtstudio.studio.step_update import projects
                self.json_response({'projects': projects(self.library_root)})
            elif route.path == '/api/library/export':
                query = parse_qs(route.query)
                density = query.get('density', [''])[0]
                from mtstudio.kernel.geometry_export import export_model
                data, filename, content_type, skipped, warnings = export_model(
                    self.library_root, query.get('path', [''])[0], query.get('format', ['step'])[0],
                    float(density) if density else None,
                    ignore_same_group={'check': False, 'ignore': True}.get(query.get('sameGroup', [''])[0]),
                    clearance=float(query.get('clearance', ['0'])[0] or 0),
                    sheet={key: query[key][0] for key in ('size', 'orientation', 'projection', 'scale', 'hidden', 'iso', 'holetable', 'kerf', 'tool', 'stepover', 'stepdown', 'feed', 'plunge', 'minradius', 'exclude', 'budget', 'levels', 'groupby', 'columns', 'lay',
                                                   'material', 'dxfsplines', 'dxfnotes', 'dxfnoteheight', 'dxflayers', 'dxflabels', 'dxftolerance', 'dxfsplit', 'dxfforms', 'unit', 'frame', 'drawings', 'appclasses') if key in query},
                    only=[item for item in query.get('only', [''])[0].split(',') if item] or None, module=query.get('module', [''])[0] or None)
                self.send_response(HTTPStatus.OK)
                self.send_header('Content-Type', content_type)
                self.send_header('Content-Length', str(len(data)))
                self.send_header('Content-Disposition', f'attachment; filename="{filename}"')
                self.send_header('X-Export-Skipped', str(len(skipped)))
                if warnings:
                    self.send_header('X-Export-Warning', str(warnings[0]).replace(chr(10), ' ')[:300])
                self.send_header('Cache-Control', 'no-store')
                self.end_headers()
                self.wfile.write(data)
            elif route.path.startswith('/api/'):
                self.json_response({'error': 'Unknown endpoint'}, HTTPStatus.NOT_FOUND)
            else:
                self.serve_static(route.path)
        except ConnectionError:
            self.close_connection = True   # the browser went away (a reload, a closed tab); nobody is left to answer
        except (ValueError, KeyError, OSError) as error:
            self.json_response({'error': str(error)}, HTTPStatus.BAD_REQUEST)
        except Exception as error:
            self.internal_error(error)

    def stream_chat(self):
        """One chat turn sent as it happens: a line of JSON per event (status, step, text, text_reset), then done with the
        saved reply, or error. When the browser goes away (Stop) the next write fails and the turn ends unsaved."""
        from mtstudio.studio.chat.agent import ChatCancelled
        try:
            payload = self.read_json()
        except ValueError as error:
            self.json_response({'error': str(error)}, HTTPStatus.BAD_REQUEST)
            return
        self.send_response(HTTPStatus.OK)
        self.send_header('Content-Type', 'application/x-ndjson; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Connection', 'close')
        self.end_headers()
        self.close_connection = True

        def emit(event):
            try:
                self.wfile.write((json.dumps(event, ensure_ascii=False) + '\n').encode('utf-8'))
                self.wfile.flush()
            except OSError:
                raise ChatCancelled() from None

        try:
            from mtstudio.studio import working_now
            with working_now.turn(payload.get('message') if isinstance(payload, dict) else ''):   # an update waits for the answer
                done = chat_service(self.library_root).send(payload, on_event=emit)
            emit({'type': 'done', 'response': done})
        except ChatCancelled:
            pass
        except ValueError as error:
            try: emit({'type': 'error', 'error': str(error)})
            except ChatCancelled: pass
        except Exception:
            import traceback
            traceback.print_exc()
            try: emit({'type': 'error', 'error': 'The Studio server failed while answering. See its console.'})
            except ChatCancelled: pass

    def internal_error(self, error):
        """Answer an unexpected failure with a readable 500 instead of dropping the connection, which the browser
        reports only as "Failed to fetch". The traceback still goes to this server's console."""
        if isinstance(error, ConnectionError):   # the client left mid-request: not a fault of ours, nothing to log or answer
            self.close_connection = True
            return
        import traceback
        traceback.print_exc()
        hint = (' The Studio server is running older code than the files on disk. Stop it and start it again.'
                if isinstance(error, (ImportError, AttributeError)) else '')
        message = f'{type(error).__name__}: {error}'.rstrip('.') + '.' + hint
        try:
            self.json_response({'error': message}, HTTPStatus.INTERNAL_SERVER_ERROR)
        except OSError:
            pass   # the browser went away while we were answering

    def do_POST(self):
        if self._foreign_host():
            self.note_request('POST')
            return
        if not same_origin(self.headers.get('Origin'), self.headers.get('Host')):
            self.close_connection = True        # the body is left unread
            self.json_response({'error': 'Refused: this request came from another web page'}, HTTPStatus.FORBIDDEN)
            self.note_request('POST')
            return
        if urlparse(self.path).path == '/mcp':      # outside agents over MCP (studio_mcp): checked there, local only
            try:
                from mtstudio.studio import studio_mcp
                studio_mcp.post(self)
            except Exception as error:
                self.internal_error(error)
            finally:
                self.note_request('POST')
            return
        try:
            from mtstudio.language.mt_call_cache import reuse_calls
            from mtstudio.studio import gc_pause
            with reuse_calls(self.headers.get('X-MT-Evaluation')!='full'), gc_pause.paused(urlparse(self.path).path in gc_pause.ROUTES):
                self._post()
        except Exception as error:   # _post answers the errors it expects; this catches the rest, such as a failed import
            self.internal_error(error)
        finally:
            self.note_request('POST')

    def _post(self):
        route = urlparse(self.path).path
        allowed = {'/api/library/analysis', '/api/library/face-makers', '/api/library/mark', '/api/library/cancel', '/api/library/preview-difference', '/api/library/input-ghost', '/api/library/sheet-measure', '/api/sketch/solve', '/api/library/command', '/api/library/edit', '/api/library/configuration', '/api/library/input', '/api/library/expression', '/api/library/module', '/api/library/connect', '/api/library/graph/add', '/api/library/collection', '/api/library/project', '/api/library/save', '/api/library/generator/propose', '/api/library/generator/keep', '/api/library/evaluate', '/api/library/delete', '/api/library/rename', '/api/library/folder/delete', '/api/library/folder/rename', '/api/library/projects/delete', '/api/library/trash/restore', '/api/library/trash/empty', '/api/library/unfinished',
                   '/api/library/create', '/api/library/open-file', '/api/library/new-model/discard', '/api/library/blank', '/api/library/blank/settle', '/api/library/open-files', '/api/library/move', '/api/library/projects', '/api/library/project/copy', '/api/library/tag', '/api/library/main', '/api/library/groups', '/api/library/convert/step', '/api/library/rebuild/step', '/api/library/reveal',
                   '/api/drawings/render', '/api/drawings/place', '/api/drawings/size-behind', '/api/drawings/size-change', '/api/drawings/new', '/api/drawings/revision', '/api/drawings/today', '/api/drawings/save', '/api/presentations/save', '/api/presentations/image', '/api/presentations/reveal', '/api/drawings/critique', '/api/drawings/bake', '/api/drawings/faces', '/api/drawings/propose', '/api/drawings/roundtrip',
                   '/api/model/expand-composite',
                   '/api/knowledge/index','/api/knowledge/match','/api/knowledge/graph',
                   '/api/chat/context', '/api/chat/slash', '/api/chat/drawing-pages', '/api/chat/drawing-answer', '/api/chat/history', '/api/chat/delete', '/api/chat/message', '/api/chat/message/stream', '/api/chat/model', '/api/chat/model/test', '/api/chat/guided/build', '/api/chat/guided/check', '/api/chat/assembly/build', '/api/chat/agent/start', '/api/chat/agent/status', '/api/chat/agent/stop', '/api/chat/thread', '/api/chat/search', '/api/chat/notes', '/api/chat/notes/save',
                   '/api/reuse/preview', '/api/reuse/apply', '/api/reuse/undo',
                   '/api/construction/preview', '/api/construction/group-between/preview',
                   '/api/profile-replacement/preview',
                   '/api/optimization/study', '/api/optimization/start', '/api/optimization/example', '/api/optimization/preview', '/api/optimization/cancel', '/api/optimization/apply', '/api/optimization/surrogate', '/api/optimization/verify', '/api/twin/configure',
                   '/api/optimization/resume', '/api/optimization/delete', '/api/optimization/check', '/api/optimization/robust', '/api/optimization/report', '/api/optimization/fitted', '/api/optimization/outlook',
                   '/api/flight/simulate', '/api/simulation/frame', '/api/simulation/frame/check', '/api/simulation/solid', '/api/simulation/solid/check', '/api/simulation/solid/expected', '/api/simulation/joint-stress', '/api/simulation/joint-stress/check', '/api/simulation/joint-stress/parts', '/api/simulation/joint-stress/glue', '/api/simulation/large', '/api/simulation/large/check', '/api/simulation/buckling', '/api/simulation/buckling/check', '/api/simulation/thermal', '/api/simulation/thermal/check', '/api/simulation/thermal-stress', '/api/simulation/thermal-stress/check', '/api/simulation/heat-over-time', '/api/simulation/heat-over-time/check', '/api/motion/simulate', '/api/motion/simulate/start', '/api/motion/simulate/cancel', '/api/motion/clashes/start', '/api/motion/clashes/cancel', '/api/studies/save', '/api/studies/report', '/api/materials/import', '/api/materials/clear', '/api/materials/prices/refresh', '/api/materials/prices/apply', '/api/materials/prices/mine',
                   '/api/git/remote', '/api/git/commit', '/api/git/push', '/api/studio/update',
                   '/api/versions/start', '/api/versions/checkpoint', '/api/versions/branch', '/api/versions/branch-switch', '/api/versions/branch-delete', '/api/versions/branch-compare', '/api/versions/branch-merge', '/api/versions/restore', '/api/versions/before-change', '/api/diagrams/save', '/api/agentic/model-diagram',
                   '/api/help/answer', '/api/help/outcome', '/api/help/model', '/api/help/speak', '/api/feedback/create', '/api/feedback/update', '/api/feedback/delete', '/api/feedback/share', '/api/feedback/config',
                   '/api/feedback/import', '/api/feedback/collect', '/api/feedback/signals', '/api/feedback/suggest',
                   '/api/harness/brief/save', '/api/harness/project-file/save', '/api/harness/guard', '/api/harness/automations/save', '/api/harness/automations/pause', '/api/harness/inbox/dismiss', '/api/harness/automations/workflow', '/api/harness/automations/remove', '/api/harness/automations/enable', '/api/harness/automations/run', '/api/harness/automations/cancel', '/api/harness/project-agents/save', '/api/harness/project-agents/remove', '/api/harness/requirement', '/api/harness/requirement/decide', '/api/harness/requirement/answer', '/api/harness/baselines/sign', '/api/harness/requirement/remove', '/api/harness/verify',
                   '/api/harness/rules/save', '/api/harness/clash', '/api/harness/stack', '/api/harness/watch', '/api/harness/runs/start', '/api/harness/live/start', '/api/harness/live/picture', '/api/harness/live/status', '/api/harness/live/drop-files', '/api/harness/live/running', '/api/harness/live/tell', '/api/harness/runs/resume', '/api/harness/runs/recheck', '/api/harness/runs/apply', '/api/harness/runs/reject', '/api/harness/runs/chat-applied', '/api/harness/runs/scratch', '/api/harness/lessons/remove', '/api/harness/runs/cancel', '/api/harness/runs/archive', '/api/harness/runs/export', '/api/harness/runs/archived', '/api/harness/runs/build-plan', '/api/harness/runs/discard-plan', '/api/harness/evidence/assert', '/api/harness/loadcases/save', '/api/harness/loadcases/remove', '/api/harness/sources/save', '/api/harness/sources/remove', '/api/harness/attachments/save', '/api/harness/spec/read', '/api/harness/spec/save', '/api/harness/spec/accept', '/api/harness/spec/model', '/api/harness/spec/build', '/api/harness/instructions/draft', '/api/harness/skills/evals',
                   '/api/docs/cite-file', '/api/docs/measure', '/api/docs/export', '/api/docs/pictures', '/api/docs/keep-picture', '/api/docs/import', '/api/docs/trial', '/api/docs/save', '/api/docs/preview', '/api/docs/review', '/api/docs/new', '/api/docs/check', '/api/docs/to-brief', '/api/docs/publish', '/api/docs/attach', '/api/docs/bind', '/api/docs/applies-answer', '/api/docs/compile-pack', '/api/docs/countersign', '/api/docs/move', '/api/docs/delete', '/api/docs/save-template', '/api/docs/revise', '/api/docs/trash', '/api/docs/restore'}
        if route in ('/api/harness/skills/from-words/start', '/api/harness/skills/from-words/check', '/api/harness/skills/from-words/try', '/api/harness/skills/from-words/stop'):   # a skill written from a description; saved with from-runs/save
            try:
                if self.headers.get('X-MT-Transport') != 'shared-workspace-v1':   # only the Studio page itself: another site cannot send this header
                    raise ValueError('Skills are only made from the LOOM window')
                from mtstudio.harness import skill_from_words
                payload = self.read_json()
                if route.endswith('/start'):
                    self.json_response(skill_from_words.start(self.library_root, payload.get('project') or '', payload.get('words') or '', answers=payload.get('answers'), ask_first='answers' not in payload, model=payload.get('model') or '', opencode=payload.get('opencode') or ''))
                elif route.endswith('/try'):
                    self.json_response(skill_from_words.start_try(self.library_root, payload.get('project') or '', payload.get('name') or '', payload.get('files'), payload.get('task') or '', model=payload.get('model') or '', opencode=payload.get('opencode') or ''))
                elif route.endswith('/stop'):
                    self.json_response(skill_from_words.status(payload.get('job') or '', stop=True))
                else:
                    self.json_response(skill_from_words.check(self.library_root, payload.get('project') or '', payload.get('name') or '', payload.get('files')))
            except ValueError as error:
                self.json_response({'error': str(error)}, status=HTTPStatus.BAD_REQUEST)
            return
        if route in ('/api/harness/skills/from-runs/draft', '/api/harness/skills/from-runs/save'):   # a skill drafted from applied runs; written only when saved
            try:
                if self.headers.get('X-MT-Transport') != 'shared-workspace-v1':   # only the Studio page itself: another site cannot send this header
                    raise ValueError('Skills are only made from the LOOM window')
                from mtstudio.harness import skill_from_runs
                payload = self.read_json()
                if route.endswith('/draft'):
                    self.json_response(skill_from_runs.draft(self.library_root, payload.get('project') or '', payload.get('runs'), payload.get('name') or ''))
                else:
                    if payload.get('draft'):   # a described skill never takes the place of another by its name
                        from mtstudio.harness import skill_from_words
                        skill_from_words.refuse_taken(self.library_root, payload.get('project') or '', payload.get('name') or '')
                    saved = skill_from_runs.save(self.library_root, payload.get('project') or '', payload.get('name') or '', payload.get('files'))
                    if payload.get('draft'):   # the draft it came from is done (harness/maker.py)
                        from mtstudio.harness import maker
                        maker.drop(self.library_root, payload['draft'])
                    self.json_response(saved)
            except ValueError as error:
                self.json_response({'error': str(error)}, status=HTTPStatus.BAD_REQUEST)
            return
        if route in ('/api/plugins/from-words/start', '/api/plugins/from-words/check', '/api/plugins/from-words/stop', '/api/plugins/from-words/save', '/api/harness/drafts/drop', '/api/harness/drafts/update'):   # a plugin written from a description (harness/plugin_from_words.py)
            try:
                if self.headers.get('X-MT-Transport') != 'shared-workspace-v1':   # only the Studio page itself: another site cannot send this header
                    raise ValueError('Plugins are only made from the LOOM window')
                from mtstudio.harness import maker, plugin_from_words
                payload = self.read_json()
                if route.endswith('/start'):
                    self.json_response(plugin_from_words.start(self.library_root, payload.get('words') or '', answers=payload.get('answers'), ask_first='answers' not in payload, model=payload.get('model') or '', opencode=payload.get('opencode') or ''))
                elif route.endswith('/stop'):
                    self.json_response(plugin_from_words.status(payload.get('job') or '', stop=True))
                elif route.endswith('/check'):
                    self.json_response(plugin_from_words.check(self.library_root, payload.get('files')))
                elif route.endswith('/update'):   # kept for later with the person's changes
                    self.json_response(maker.update(self.library_root, payload.get('id') or '', name=payload.get('name'), files=payload.get('files'), problems=payload.get('problems')))
                elif route.endswith('/drop'):
                    maker.drop(self.library_root, payload.get('id') or '')
                    self.json_response({'dropped': payload.get('id')})
                else:
                    saved = plugin_from_words.save(self.library_root, payload.get('files'))
                    if payload.get('draft'):
                        maker.drop(self.library_root, payload['draft'])
                    self.json_response(saved)
            except ValueError as error:
                self.json_response({'error': str(error)}, status=HTTPStatus.BAD_REQUEST)
            return
        if route == '/api/view-mirror/window':   # the live window mirror: the window's camera, model and selection, for view_from_window
            try:
                from mtstudio.studio import view_mirror
                if self.headers.get('X-MT-Transport') != 'shared-workspace-v1':
                    raise ValueError('Only the LOOM window reports its view')
                self.json_response(view_mirror.report_window(self.read_json()))
            except ValueError as error:
                self.json_response({'error': str(error)}, status=HTTPStatus.BAD_REQUEST)
            return
        if route == '/api/knowledge/project-enabled':   # turn the assistant on (or off) for a project: a person's decision, from the Studio window
            try:
                if self.headers.get('X-MT-Transport') != 'shared-workspace-v1':
                    raise ValueError('The assistant is only turned on for a project from the LOOM window')
                payload = self.read_json()
                knowledge_index(self.library_root).set_project_enabled(str(payload.get('project') or ''), bool(payload.get('enabled')))
                self.json_response({'projects': knowledge_index(self.library_root).projects()})
            except ValueError as error:
                self.json_response({'error': str(error)}, HTTPStatus.BAD_REQUEST)
            return
        if route in {'/api/plugins/check', '/api/plugins/enable', '/api/plugins/disable'}:   # a person's decision, so only from the Studio window
            try:
                from mtstudio.studio import studio_plugins
                if self.headers.get('X-MT-Transport') != 'shared-workspace-v1':
                    raise ValueError('Plugins are only switched from the LOOM window')
                payload = self.read_json()
                plugin_id = str(payload.get('id') or '')
                if route == '/api/plugins/check': result = studio_plugins.check(self.library_root, plugin_id)
                elif route == '/api/plugins/enable': result = studio_plugins.enable(self.library_root, plugin_id, payload.get('by') or 'person')
                else: result = studio_plugins.disable(self.library_root, plugin_id)
                self.json_response(result)
            except studio_plugins.PluginError as error:
                self.json_response({'error': str(error), 'problems': error.problems}, HTTPStatus.BAD_REQUEST)
            except ValueError as error:
                self.json_response({'error': str(error)}, HTTPStatus.BAD_REQUEST)
            return
        if route == '/api/harness/mcp-servers':   # add, remove, switch an MCP server of a project: a person's decision, so only from the Studio window
            try:
                from mtstudio.studio import studio_plugins
                if self.headers.get('X-MT-Transport') != 'shared-workspace-v1':
                    raise ValueError('MCP servers are only added or changed from the LOOM window')
                payload = self.read_json()
                self.json_response(studio_plugins.mcp_change(self.library_root, str(payload.get('project') or ''), str(payload.get('action') or ''), str(payload.get('id') or ''),
                                                             payload.get('server'), payload.get('plugin') or '', payload.get('enabled')))
            except (ValueError, OSError) as error:
                self.json_response({'error': str(error)}, HTTPStatus.BAD_REQUEST)
            return
        if route == '/api/harness/web':      # Preferences > Chat > Web pages, for the runs the Studio starts: a person's decision, as below
            try:
                from mtstudio.harness import web_tools
                if self.headers.get('X-MT-Transport') != 'shared-workspace-v1':
                    raise ValueError('This setting is only changed from the LOOM window')
                self.json_response({'use': 'on' if web_tools.save_allowed(self.library_root, str(self.read_json().get('use') or '')) else 'off'})
            except ValueError as error:
                self.json_response({'error': str(error)}, HTTPStatus.BAD_REQUEST)
            return
        if route == '/api/claude-agent':      # the Claude Agent in the Chat, on or off: a person's decision, so only from the Studio window
            try:
                from mtstudio.harness import claude_acp
                if self.headers.get('X-MT-Transport') != 'shared-workspace-v1':
                    raise ValueError('This setting is only changed from the LOOM window')
                claude_acp.save_use(self.library_root, str(self.read_json().get('use') or ''))
                self.json_response(claude_acp.status(self.library_root))
            except ValueError as error:
                self.json_response({'error': str(error)}, HTTPStatus.BAD_REQUEST)
            return
        if route == '/api/opencode':      # which OpenCode models the Chat may use: a person's decision, so only from the Studio window
            try:
                from mtstudio.harness import opencode_acp
                if self.headers.get('X-MT-Transport') != 'shared-workspace-v1':
                    raise ValueError('This setting is only changed from the LOOM window')
                asked = self.read_json()
                if 'builders' in asked:
                    opencode_acp.save_builders(self.library_root, asked['builders'])
                if 'use' in asked or 'builders' not in asked:
                    opencode_acp.save_use(self.library_root, str(asked.get('use') or ''))
                self.json_response(opencode_acp.status(self.library_root))
            except ValueError as error:
                self.json_response({'error': str(error)}, HTTPStatus.BAD_REQUEST)
            return
        if route == '/api/mcp/questions':      # the person's answer to an outside agent: only from the Studio window
            try:
                from mtstudio.harness import outside_questions
                if self.headers.get('X-MT-Transport') != 'shared-workspace-v1':
                    raise ValueError('A question is only answered from the LOOM window')
                payload = self.read_json()
                self.json_response(outside_questions.answer(self.library_root, payload.get('id'), payload.get('answer')))
            except ValueError as error:
                self.json_response({'error': str(error)}, HTTPStatus.BAD_REQUEST)
            return
        if route == '/api/mcp/settings':      # outside agents' access: a person's decision, so only from the Studio window
            try:
                from mtstudio.studio import studio_mcp
                if self.headers.get('X-MT-Transport') != 'shared-workspace-v1':
                    raise ValueError('This setting is only changed from the LOOM window')
                self.json_response(studio_mcp.save_settings(self.library_root, self.read_json(), self.server.server_port))
            except ValueError as error:
                self.json_response({'error': str(error)}, HTTPStatus.BAD_REQUEST)
            return
        if route in {'/api/harness/facts', '/api/harness/facts/accept', '/api/harness/facts/dismiss', '/api/harness/facts/upkeep',
                     '/api/harness/facts/forget', '/api/harness/facts/merge'}:   # facts runs suggested (harness/fact_proposals.py) and the remembered ones' upkeep
            try:   # accepting, dismissing, forgetting or merging is a person's decision, so only from the Studio window; no agent tool reaches these
                if route not in ('/api/harness/facts', '/api/harness/facts/upkeep') and self.headers.get('X-MT-Transport') != 'shared-workspace-v1':
                    raise ValueError('Facts are only accepted, dismissed, forgotten or merged from the LOOM window')
                payload, chat = self.read_json(), chat_service(self.library_root)
                self.json_response(chat.facts_suggested(payload) if route == '/api/harness/facts' else chat.fact_upkeep(payload) if route.endswith('/upkeep')
                                   else chat.fact_forget(payload) if route.endswith('/forget') else chat.fact_merge(payload) if route.endswith('/merge')
                                   else chat.fact_decide(payload, route.endswith('/accept')))
            except ValueError as error:
                self.json_response({'error': str(error)}, HTTPStatus.BAD_REQUEST)
            return
        if route == '/api/perf/ui':           # a time only the page can see, such as edit to model on screen (perf_log)
            try:
                from mtstudio.studio import perf_log
                payload = self.read_json()
                name = str(payload.get('name', ''))[:60]
                if not name or not isinstance(payload.get('ms'), (int, float)) or not 0 <= payload['ms'] < 3_600_000:raise ValueError('name and ms are needed')
                perf_log.record('UI', 'ui:' + name, 200, payload['ms'] / 1000, source='ui', note=payload.get('note', ''))
                self.json_response({'ok': True})
            except ValueError as error:
                self.json_response({'error': str(error)}, HTTPStatus.BAD_REQUEST)
            return
        if route == '/api/library/import/step':      # the STEP file itself is the request body (it can be 100 MB: not JSON); see step_import
            try:
                from mtstudio.studio import step_import
                name = unquote(self.headers.get('X-File-Name', ''))
                self.json_response(step_import.start_import(self.library_root, self.rfile, int(self.headers.get('Content-Length', '0')),
                    name, create_project, self.headers.get('X-Part-Names', 'product'), self.headers.get('X-Keep-Joints', 'true') == 'true', unquote(self.headers.get('X-Update-Project', ''))))
            except ValueError as error:
                self.json_response({'error': str(error)}, HTTPStatus.BAD_REQUEST)
            return
        if route.startswith('/api/robotics/'):   # the Robotics workspace (studio_robotics): it writes station files, so only from the Studio window itself
            try:
                from mtstudio.studio import studio_robotics
                if self.headers.get('X-MT-Transport') != 'shared-workspace-v1':
                    raise ValueError('These commands are only accepted from the LOOM window')
                self.json_response(studio_robotics.handle_post(self.library_root, route, self.read_json()))
            except KeyError:
                self.json_response({'error': 'Unknown endpoint'}, HTTPStatus.NOT_FOUND)
            except InterruptedError:
                self.json_response({'error': 'Stopped'}, HTTPStatus.BAD_REQUEST)
            except (ValueError, OSError) as error:
                self.json_response({'error': str(error)}, HTTPStatus.BAD_REQUEST)
            return
        if route.startswith('/api/p6/'):   # rules dialogs, links, slicer (studio_p6): they write files, so only from the Studio window itself
            try:
                from mtstudio.studio import studio_p6
                if self.headers.get('X-MT-Transport') != 'shared-workspace-v1':
                    raise ValueError('These commands are only accepted from the LOOM window')
                payload = self.read_json()
                if route == '/api/p6/slicer' and not _on_this_computer(self):
                    payload = {**payload, 'launch': False}      # the browser is on another machine: the slicer is opened there, from the download (audit PRD-023)
                self.json_response(studio_p6.handle_post(self.library_root, route, payload))
            except KeyError:
                self.json_response({'error': 'Unknown endpoint'}, HTTPStatus.NOT_FOUND)
            except (ValueError, OSError) as error:
                self.json_response({'error': str(error)}, HTTPStatus.BAD_REQUEST)
            return
        if route == '/api/library/import/file':      # a mesh, point cloud, IGES or BREP file as the request body; see file_import
            try:
                from mtstudio.studio import file_import
                name = unquote(self.headers.get('X-File-Name', ''))
                self.json_response(file_import.import_file(self.library_root, self.rfile, int(self.headers.get('Content-Length', '0')), name,
                                                           self.headers.get('X-Unit', 'mm'), create_project))
            except ValueError as error:
                self.json_response({'error': str(error)}, HTTPStatus.BAD_REQUEST)
            return
        if route == '/api/chat/commands/save':   # Save as command: a person's own /command written into the project (chat/command_args.py)
            try:
                from mtstudio.studio.chat import command_args
                self.json_response(command_args.save_command(self.library_root, self.read_json(),
                                                             from_window=self.headers.get('X-MT-Transport') == 'shared-workspace-v1'))
            except (ValueError, OSError) as error:
                self.json_response({'error': str(error)}, HTTPStatus.BAD_REQUEST)
            return
        if route == '/api/library/dwg':      # a DWG drawing as the request body, its DXF text back (dwg_files)
            try:
                from mtstudio.studio import dwg_files
                if self.headers.get('X-MT-Transport') != 'shared-workspace-v1':   # it starts a program: only the Studio page itself
                    raise ValueError('Files are only accepted from the LOOM window')
                length = int(self.headers.get('Content-Length', '0'))
                if not 0 < length <= dwg_files.MAX_BYTES:
                    raise ValueError('The DWG file is empty or larger than 100 MB')
                self.json_response({'text': dwg_files.to_dxf(self.rfile.read(length)).decode('utf-8', 'replace')})
            except (ValueError, OSError) as error:
                self.json_response({'error': str(error)}, HTTPStatus.BAD_REQUEST)
            return
        if route == '/api/library/reference/upload':      # a file chosen with Browse in an insert panel, as the request body; see reference_upload
            try:
                from mtstudio.studio import reference_upload
                if self.headers.get('X-MT-Transport') != 'shared-workspace-v1':   # it writes into a project: only the Studio page itself
                    raise ValueError('Files are only accepted from the LOOM window')
                self.json_response(reference_upload.save_reference(self.library_root, unquote(self.headers.get('X-Source-Path', '')), self.rfile,
                                                                   int(self.headers.get('Content-Length', '0')), unquote(self.headers.get('X-File-Name', ''))))
            except (ValueError, OSError) as error:
                self.json_response({'error': str(error)}, HTTPStatus.BAD_REQUEST)
            return
        if route not in allowed:
            self.json_response({'error': 'Unknown endpoint'}, HTTPStatus.NOT_FOUND)
            return
        if route == '/api/chat/message/stream':
            self.stream_chat()
            return
        try:
            payload = self.read_json()
            if route in {'/api/chat/model', '/api/chat/model/test'}:
                if self.headers.get('X-MT-Transport') != 'shared-workspace-v1':   # these repoint the chat and agent model at an address: only the Studio page itself, not another site
                    raise ValueError('The chat model can only be changed from the LOOM window')
                from mtstudio.studio.chat import model as chat_model
                if route.endswith('/test') and payload.get('provider') == 'anthropic': result = chat_model.test_claude(self.library_root, payload.get('model'), payload.get('api_key'))
                elif route.endswith('/test') and payload.get('provider') == 'compatible':
                    from mtstudio.studio.chat import compatible
                    result = compatible.test(self.library_root, payload)
                elif route.endswith('/test'): result = chat_model.test_connection(payload.get('base_url'), payload.get('model'), bool(payload.get('ping')))
                elif isinstance(payload.get('advanced'), dict):   # how a message starts and the context size (CH-013)
                    given = payload['advanced']
                    result = {'saved': chat_model.save_advanced(self.library_root, given.get('start_mode'), given.get('router'), given.get('num_ctx')),
                              'effective': chat_service(self.library_root).status()}
                else: result = {'saved': chat_model.save(self.library_root, payload.get('provider'), payload.get('model'), payload.get('base_url'), payload.get('include_source', True),
                                                         payload.get('api_key', ''), payload.get('confirm_host', '')),
                                'effective': chat_service(self.library_root).status()}
            elif route == '/api/studio/update':   # the status bar's "Update and restart": this machine's own window only
                from mtstudio.studio import studio_freshness
                if self.headers.get('X-MT-Transport') != 'shared-workspace-v1' or not _on_this_computer(self):
                    raise ValueError('The Studio can only be updated from its own window on this machine')
                from mtstudio.studio import working_now
                busy = '' if payload.get('force') is True else working_now.now(self.library_root)['say']
                result = {'started': False, 'working': busy} if busy else studio_freshness.start_update(self.server.server_port, **({'force': True} if payload.get('force') is True else {}))
            elif route.startswith('/api/git/'):
                from mtstudio.studio import studio_git
                if self.headers.get('X-MT-Transport') != 'shared-workspace-v1':   # only the Studio page itself: another site cannot send this header
                    raise ValueError('Git commands are only accepted from the LOOM window')
                if route.endswith('/remote'): result = studio_git.set_remote(ROOT, payload.get('url'))
                elif route.endswith('/commit'): result = studio_git.commit(ROOT, payload.get('message'))
                else: result = studio_git.push(ROOT)
            elif route.startswith('/api/feedback/') or route in ('/api/help/answer', '/api/help/outcome', '/api/help/model'):
                from mtstudio.studio import studio_feedback as feedback, studio_help as help_bot
                if self.headers.get('X-MT-Transport') != 'shared-workspace-v1':   # only the Studio page itself: another site cannot send this header
                    raise ValueError('Help and feedback are only accepted from the LOOM window')
                name = route.rsplit('/', 1)[-1]
                if route == '/api/help/answer': result = help_bot.answer(self.library_root, payload)
                elif route == '/api/help/model':   # the helper's model was switched: unload the last one (help_manual.switch)
                    from mtstudio.studio import help_manual
                    result = help_manual.switch(self.library_root, str(payload.get('model') or ''), str(payload.get('previous') or ''))
                elif route == '/api/help/outcome':   # what happened to an answer (helped, ran the command it named...): the helper's learning log, on this computer
                    from mtstudio.studio import studio_help_log
                    result = studio_help_log.record(self.library_root, payload)
                elif name == 'create': result = feedback.create(self.library_root, payload)
                elif name == 'update': result = feedback.update(self.library_root, payload.get('id'), payload.get('status'), payload.get('resolution'))
                elif name == 'delete': result = feedback.delete(self.library_root, payload.get('id'))
                elif name == 'share': result = feedback.share(self.library_root, payload.get('ids') or None, again=payload.get('again') is True)   # only the new ones unless again (PG-015)
                elif name == 'config': result = feedback.save_config(self.library_root, payload)
                elif name == 'import': result = feedback.import_bundle(self.library_root, payload.get('bundle'))
                elif name == 'collect': result = feedback.collect_inbox(self.library_root)
                elif name == 'suggest': result = help_bot.suggest_resolution(self.library_root, payload.get('id'), bool(payload.get('use_model', True)))
                else: result = feedback.record_signals(self.library_root, payload.get('events'))
            elif route.startswith('/api/versions/') or route in {'/api/diagrams/save', '/api/agentic/model-diagram'}:
                from mtstudio.studio import studio_agent_runs, studio_diagrams, studio_versions as versions
                if self.headers.get('X-MT-Transport') != 'shared-workspace-v1':   # only the Studio page itself: another site cannot send this header
                    raise ValueError('Version commands are only accepted from the LOOM window')
                project = payload.get('project')
                if route.endswith('/start'): result = versions.start(self.library_root, project)
                elif route.endswith('/checkpoint'):   # saved under the person's own name (Preferences > General > Your name), as agents save under theirs
                    from mtstudio.studio import studio_person
                    result = versions.checkpoint(self.library_root, project, payload.get('message'), path=payload.get('path'), editor=payload.get('editor'),
                                                 author=studio_person.from_header(self.headers.get('X-MT-Person')))
                elif route.endswith('/branch'): result = versions.create_branch(self.library_root, project, payload.get('name'), payload.get('at') or 'HEAD')
                elif route.endswith('/branch-switch'): result = versions.switch_branch(self.library_root, project, payload.get('name'))   # PG-020
                elif route.endswith('/branch-delete'): result = versions.delete_branch(self.library_root, project, payload.get('name'), payload.get('force') is True)
                elif route.endswith('/branch-compare'): result = versions.compare_branch(self.library_root, project, payload.get('name'))
                elif route.endswith('/branch-merge'):
                    from mtstudio.studio import studio_person
                    result = versions.merge_branch(self.library_root, project, payload.get('name'), author=studio_person.from_header(self.headers.get('X-MT-Person')))
                elif route == '/api/versions/before-change':   # a saved Chat change: the version before it, what restoring undoes, and (confirm) its text as a draft
                    from mtstudio.studio import studio_rewind
                    result = studio_rewind.before_change(self.library_root, project, payload.get('path'), version=payload.get('version'),
                                                         applied_at=payload.get('appliedAt'), confirm=payload.get('confirm') is True)
                elif route.endswith('/restore'): result = versions.restore_source(self.library_root, project, payload.get('path'), payload.get('revision'), forget_newer=payload.get('forgetNewer') is True)
                elif route == '/api/diagrams/save': result = studio_diagrams.save(self.library_root, project, payload.get('name'), payload.get('text'))
                else: result = studio_agent_runs.model_mermaid(self.library_root, payload['source_path'], payload['source'])
            elif route.startswith('/api/docs/'):
                from mtstudio.studio import studio_documents as documents
                if self.headers.get('X-MT-Transport') != 'shared-workspace-v1':   # only the Studio page itself: another site cannot send this header
                    raise ValueError('Documents are only changed from the LOOM window')
                result = documents.POST[route](self.library_root, payload)
            elif route.startswith('/api/harness/'):
                from mtstudio.studio import studio_harness as harness
                if self.headers.get('X-MT-Transport') != 'shared-workspace-v1':   # only the Studio page itself: another site cannot send this header
                    raise ValueError('The brief is only changed from the LOOM window')
                project = payload.get('project')
                if route == '/api/harness/brief/save': result = harness.save(self.library_root, project, payload.get('brief'))
                elif route == '/api/harness/project-file/save':   # a person writes the project's PROJECT.md; no agent tool does (harness/project_file.py)
                    from mtstudio.harness import project_file
                    if payload.get('path') not in (None, '/'.join(project_file.FILE_PATH)):
                        raise ValueError('Only the project\'s harness/PROJECT.md is written here.')
                    result = project_file.write(self.library_root, project, payload.get('text'), base=payload.get('base'))   # PG-034
                elif route in ('/api/harness/project-agents/save', '/api/harness/project-agents/remove'):   # a person writes an agent for the project
                    from mtstudio.harness import agents as definitions
                    result = definitions.save_agent(self.library_root, project, payload.get('name'), payload.get('agent') or {}, replace=payload.get('replace') is True, mine=payload.get('mine') is True) if route.endswith('/save') else definitions.remove_agent(self.library_root, project, payload.get('name'))
                elif route == '/api/harness/automations/save':   # a person's switches (harness/automations.py)
                    from mtstudio.harness import automations
                    automations.write(self.library_root, project, payload.get('settings'))
                    result = automations.state(self.library_root, project)
                elif route in ('/api/harness/automations/workflow', '/api/harness/automations/remove', '/api/harness/automations/enable', '/api/harness/automations/run'):
                    from mtstudio.harness import automations   # a person adds, changes, removes, switches or runs a workflow; a workflow only ever proposes a change
                    job = ''
                    if route.endswith('/workflow'): automations.save_workflow(self.library_root, project, payload.get('workflow'))
                    elif route.endswith('/remove'): automations.remove_workflow(self.library_root, project, str(payload.get('id') or ''))
                    elif route.endswith('/enable'): automations.set_enabled(self.library_root, project, str(payload.get('key') or ''), payload.get('on') is True or str(payload.get('on')).lower() in ('true', '1', 'on', 'yes'))   # "false" is off (PG-009)
                    else: job = automations.run_now(self.library_root, project, str(payload.get('key') or ''), str(payload.get('source_path') or ''))
                    result = {**automations.state(self.library_root, project), **({'job': job} if job else {})}
                elif route == '/api/harness/inbox/dismiss':   # LD-006
                    from mtstudio.harness import inbox
                    result = inbox.dismiss(self.library_root, payload.get('id'))
                elif route == '/api/harness/automations/pause':   # every schedule of the project held or freed (PG-026)
                    from mtstudio.harness import automations
                    automations.pause_schedules(self.library_root, project, payload.get('paused') is True)
                    result = automations.state(self.library_root, project)
                elif route == '/api/harness/automations/cancel':   # a person stops an automation job or a mission waiting in the GPU queue (audit AW-012)
                    from mtstudio.harness import automations
                    done = automations.cancel(self.library_root, project, str(payload.get('job') or ''), str(payload.get('queue') or ''))
                    result = {**automations.state(self.library_root, project), 'done': done}
                elif route == '/api/harness/guard':   # a person's project rules and before_apply hooks on a change the Chat puts in the draft (harness/guards.py)
                    from mtstudio.harness import guards
                    result = {'guards': guards.check_apply(self.library_root, str(payload.get('source_path') or ''), payload.get('before'), payload.get('after'))}   # rules, then before_apply hooks
                elif route == '/api/harness/requirement': result = harness.upsert(self.library_root, project, payload.get('requirement'))
                elif route == '/api/harness/baselines/sign': result = harness.baseline_sign(self.library_root, project, payload.get('source_path'), payload.get('by'), payload.get('note') or '')
                elif route == '/api/harness/requirement/answer': result = harness.condition_answer(self.library_root, project, payload.get('id'), payload.get('number'), payload.get('answer'), payload.get('by'))
                elif route == '/api/harness/requirement/decide': result = harness.decide(self.library_root, project, payload.get('id'), payload.get('status'), payload.get('by'), payload.get('reason'))
                elif route == '/api/harness/requirement/remove': result = harness.remove(self.library_root, project, payload.get('id'))
                elif route == '/api/harness/runs/recheck': result = harness.run_recheck(self.library_root, project, payload.get('id'))
                elif route == '/api/harness/runs/resume': result = harness.run_resume(self.library_root, project, payload.get('id'), payload.get('model') or '', payload.get('carry') is not False, payload.get('upto'))   # upto: back to step N (HB-030)
                elif route == '/api/harness/runs/start': result = harness.run_start(self.library_root, project, payload.get('source_path'), payload.get('task'), payload.get('budget'), payload.get('objective'), payload.get('model') or '', bool(payload.get('escalate')), int(payload.get('variants') or 1), bool(payload.get('safe')), payload.get('attachments') or None, bool(payload.get('spec')), str(payload.get('agent') or ''), bool(payload.get('plan_first')), variant_models=payload.get('variant_models') or None, goal=str(payload.get('goal') or ''), show_thinking=bool(payload.get('show_thinking')))
                elif route == '/api/harness/live/start':   # /live in the Chat: a design agent on the open file's draft, each edit sent back (harness/live_build.py)
                    from mtstudio.harness import live_build
                    result = live_build.start(self.library_root, project, payload.get('source_path'), payload.get('source'), payload.get('task'), payload.get('model') or '',
                                              conversation=payload.get('conversation') or '', pointed=payload.get('pointed') or '', only=payload.get('only') or None, looking=payload.get('looking') or None, goal=payload.get('goal') or '', images=payload.get('images') or None,
                                              attachments=payload.get('attachments') or None, reader_model=str(payload.get('reader_model') or '')[:80],
                                              agent=str(payload.get('agent') or ''), agent_session=str(payload.get('agent_session') or '')[:120],
                                              recent=payload.get('recent') or None, think=str(payload.get('think') or '')[:10], studio_url=f'http://127.0.0.1:{self.server.server_port}/mcp')
                elif route == '/api/harness/live/tell':   # a person's words and picks for a working live build (hybrid building)
                    from mtstudio.harness import runs as agent_runs
                    result = agent_runs.tell(self.library_root, project, payload.get('id'), payload.get('text') or '', payload.get('picks'))
                elif route == '/api/harness/live/running':   # the live builds still working on this file: the Chat shows their card again after a reload (CH-004)
                    from mtstudio.harness import live_build
                    result = {'running': live_build.running(self.library_root, project, str(payload.get('source_path') or ''))}
                elif route == '/api/harness/live/status':
                    from mtstudio.harness import live_build
                    result = live_build.status(self.library_root, project, payload.get('id'), int(payload.get('after') or 0), int(payload.get('events_after') or 0), int(payload.get('part_after') or 0))
                elif route == '/api/harness/live/drop-files':   # Undo, the part files too (CH-015)
                    from mtstudio.harness import live_build
                    result = live_build.drop_files(self.library_root, project, payload.get('id'))
                elif route == '/api/harness/live/picture':   # one finished part, for its tile under the 3D view (ui/src/chat/PartStrip.jsx)
                    from mtstudio.harness import product_tools
                    result = {'picture': product_tools.picture(self.library_root, project, payload.get('name'))}
                elif route == '/api/harness/runs/build-plan': result = harness.run_build_plan(self.library_root, project, payload.get('id'), payload.get('plan') or '', payload.get('model') or '', payload.get('by') or '')
                elif route == '/api/harness/runs/discard-plan': result = harness.run_discard_plan(self.library_root, project, payload.get('id'), payload.get('by') or '')
                elif route == '/api/harness/attachments/save': result = harness.attachment_save(self.library_root, project, payload.get('name'), payload.get('data'))
                elif route == '/api/harness/spec/read': result = harness.spec_read_start(self.library_root, project, payload.get('attachments'), payload.get('note') or '', payload.get('model') or '', payload.get('agent_model') or '', int(payload.get('attempts') or 1))
                elif route == '/api/harness/spec/save': result = harness.spec_save(self.library_root, project, payload.get('spec'))
                elif route == '/api/harness/spec/accept': result = harness.spec_accept(self.library_root, project, payload.get('by') or '', bool(payload.get('anyway')))
                elif route == '/api/harness/instructions/draft': result = harness.instructions_draft_start(self.library_root, project, payload.get('attachments'), payload.get('note') or '', payload.get('model') or '', payload.get('agent_model') or '')
                elif route == '/api/harness/spec/build': result = harness.spec_build_start(self.library_root, project, payload.get('document') or '', payload.get('model') or '')
                elif route == '/api/harness/spec/model': result = harness.spec_model(self.library_root, project, payload.get('name') or '')
                elif route == '/api/harness/runs/apply': result = harness.run_apply(self.library_root, project, payload.get('id'), payload.get('by'))
                elif route == '/api/harness/runs/chat-applied' and payload.get('undo') is True:   # the Chat took it back out of the draft (audit CU-016)
                    from mtstudio.harness import runs as harness_runs
                    result = harness_runs.mark_chat_undone(self.library_root, project, payload.get('id'), payload.get('by') or 'A person')
                elif route == '/api/harness/runs/chat-applied':   # a person put a Chat change in their draft: its run is merged (harness/runs.py)
                    from mtstudio.harness import runs as harness_runs
                    result = harness_runs.mark_chat_applied(self.library_root, project, payload.get('id'), payload.get('by') or 'A person', auto=bool(payload.get('auto')))
                    from mtstudio.harness import fact_proposals   # up to 3 facts the applied change suggests, for a person to accept or dismiss
                    result = {**result, 'facts_proposed': len(fact_proposals.propose_from_run(self.library_root, result, lambda: chat_service(self.library_root).memory_texts(project)))}
                elif route == '/api/harness/runs/reject': result = harness.run_reject(self.library_root, project, payload.get('id'), payload.get('by'), payload.get('reason'), payload.get('remember') or '')
                elif route == '/api/harness/lessons/remove': result = harness.lesson_remove(self.library_root, project, payload.get('id'))
                elif route == '/api/harness/runs/scratch': result = harness.run_scratch(self.library_root, project, payload.get('id'))
                elif route == '/api/harness/runs/cancel': result = harness.run_cancel(self.library_root, project, payload.get('id'), bool(payload.get('all')))
                elif route in ('/api/harness/runs/archive', '/api/harness/runs/export', '/api/harness/runs/archived'):   # PG-022
                    from mtstudio.harness import runs as run_files
                    if route.endswith('/archive'): result = run_files.archive(self.library_root, project, payload.get('id'), back=payload.get('back') is True)
                    elif route.endswith('/export'): result = run_files.export(self.library_root, project, payload.get('id'))
                    else: result = {'runs': run_files.archived(self.library_root, project)}
                elif route == '/api/harness/sources/save': result = harness.sources_declare(self.library_root, project, payload.get('source'))
                elif route == '/api/harness/sources/remove': result = harness.sources_forget(self.library_root, project, payload.get('id'))
                elif route == '/api/harness/rules/save': result = harness.rules_save(self.library_root, project, payload.get('protected'), payload.get('allow'))
                elif route == '/api/harness/clash': result = harness.clash_accept(self.library_root, payload)   # Analysis > Check > Interference: accept a pair, or take it back
                elif route == '/api/harness/stack': result = harness.stack_keep(self.library_root, payload)   # Analysis > Check > Tolerance stack-up
                elif route == '/api/harness/watch': result = harness.watch_keep(self.library_root, payload)   # Review > Model check > Watched values
                elif route == '/api/harness/loadcases/save': result = harness.loadcases_save(self.library_root, project, payload.get('name'), payload.get('case'))
                elif route == '/api/harness/loadcases/remove': result = harness.loadcases_remove(self.library_root, project, payload.get('name'))
                elif route == '/api/harness/evidence/assert': result = harness.assert_value(self.library_root, project, payload.get('quantity'), payload.get('value'), payload.get('unit'), payload.get('by'), payload.get('reason'), payload.get('source_path'))
                elif route == '/api/harness/skills/evals':
                    from mtstudio.studio import studio_agents
                    result = studio_agents.skills_evals_start(self.library_root, project or '', payload.get('name'))
                else: result = harness.verify(self.library_root, project, payload.get('source_path'))
            elif route == '/api/help/speak':   # the helper's voice: the answer's prose as WAV audio, from Phonon (ptts) on this computer
                from mtstudio.studio import studio_voice
                if self.headers.get('X-MT-Transport') != 'shared-workspace-v1':   # only the Studio page itself: another site cannot send this header
                    raise ValueError('Speech is only accepted from the LOOM window')
                audio = studio_voice.speak(payload.get('text'), payload.get('voice') or None)
                self.send_response(HTTPStatus.OK)
                self.send_header('Content-Type', 'audio/wav')
                self.send_header('Content-Length', str(len(audio)))
                self.send_header('Cache-Control', 'no-store')
                self.end_headers()
                self.wfile.write(audio)
                return
            elif route == '/api/chat/slash':   # /check, /measure, /param, /diff, /memory, /status and the rest: answered by the Studio, no model (chat/slash.py)
                from mtstudio.studio.chat import slash
                result = slash.run(self.library_root, payload, from_window=self.headers.get('X-MT-Transport') == 'shared-workspace-v1')
            elif route.startswith('/api/chat/'):
                chat = chat_service(self.library_root)
                result = chat.drawing_pages(payload) if route == '/api/chat/drawing-pages' else chat.drawing_answer(payload) if route == '/api/chat/drawing-answer' else chat.thread_update(payload) if route == '/api/chat/thread' else chat.search(payload) if route == '/api/chat/search' else chat.notes(payload) if route == '/api/chat/notes' else chat.notes_save(payload) if route == '/api/chat/notes/save' else chat.agent_start(payload) if route.endswith('/agent/start') else chat.agent_status(payload) if route.endswith('/agent/status') else chat.agent_stop(payload) if route.endswith('/agent/stop') else chat.assembly_build(payload) if route.endswith('/assembly/build') else chat.guided_build(payload) if route.endswith('/guided/build') else chat.guided_check(payload) if route.endswith('/guided/check') else chat.send(payload) if route.endswith('/message') else chat.history(payload) if route.endswith('/history') else chat.delete(payload) if route.endswith('/delete') else chat.public_context(payload)
            elif route == '/api/materials/import':
                from mtstudio.kernel import materials_import
                result = materials_import.import_table(self.library_root, str(payload.get('text', '')), bool(payload.get('replace')), payload.get('files') if isinstance(payload.get('files'), list) else None)
            elif route == '/api/materials/prices/refresh':
                from mtstudio.kernel import material_prices
                result = material_prices.propose(self.library_root)      # a proposal only: nothing is written
            elif route == '/api/materials/prices/apply':
                from mtstudio.kernel import material_prices
                result = material_prices.apply_items(self.library_root, payload.get('items'))
            elif route == '/api/materials/prices/mine':
                from mtstudio.kernel import material_prices
                result = material_prices.set_mine(self.library_root, str(payload.get('name', '')), payload.get('price_sek_kg'))
            elif route == '/api/materials/clear':
                from mtstudio.kernel import materials_import
                result = materials_import.clear_imported(self.library_root)
            elif route == '/api/flight/simulate':
                from mtstudio.flight import glide
                result = glide.fly(self.library_root, payload)
                from mtstudio.studio import studio_studies   # kept so Save as study can save this glide (LIBRARY_ROOTS 3.6 step 4)
                studio_studies.remember('flight', payload.get('source_path') or payload.get('path') or '', payload, result, self.library_root)
            elif route in ('/api/simulation/frame', '/api/simulation/frame/check'):   # Analysis > Strength > Frame check (audit SIM-002)
                from mtstudio.studio import studio_simulation
                result = (studio_simulation.check if route.endswith('/check') else studio_simulation.frame)(self.library_root, payload)
            elif route in ('/api/simulation/solid', '/api/simulation/solid/check', '/api/simulation/solid/expected'):   # Analysis > Strength > Solid stress (audit SIM-042)
                from mtstudio.studio import studio_simulation
                result = (studio_simulation.solid_check if route.endswith('/check') else studio_simulation.solid_expected if route.endswith('/expected') else studio_simulation.solid)(self.library_root, payload)
            elif route.startswith('/api/simulation/joint-stress'):   # Simulation > Dynamics > Joint forces > Send to Solid stress
                from mtstudio.studio import joint_stress
                result = (joint_stress.parts if route.endswith('/parts') else joint_stress.check if route.endswith('/check') else joint_stress.glue if route.endswith('/glue') else joint_stress.run)(self.library_root, payload)
            elif route in ('/api/simulation/large', '/api/simulation/large/check'):   # Bending and yielding
                from mtstudio.studio import studio_simulation
                result = (studio_simulation.large_check if route.endswith('/check') else studio_simulation.large)(self.library_root, payload)
            elif route in ('/api/simulation/buckling', '/api/simulation/buckling/check'):
                from mtstudio.studio import studio_simulation
                result = (studio_simulation.buckling_check if route.endswith('/check') else studio_simulation.buckling)(self.library_root, payload)
            elif route in ('/api/simulation/heat-over-time', '/api/simulation/heat-over-time/check'):
                from mtstudio.studio import studio_simulation
                result = (studio_simulation.heat_over_time_check if route.endswith('/check') else studio_simulation.heat_over_time)(self.library_root, payload)
            elif route in ('/api/simulation/thermal-stress', '/api/simulation/thermal-stress/check'):
                from mtstudio.studio import studio_simulation
                result = (studio_simulation.thermal_stress_check if route.endswith('/check') else studio_simulation.thermal_stress)(self.library_root, payload)
            elif route in ('/api/simulation/thermal', '/api/simulation/thermal/check'):   # Analysis > Thermal > Temperature (audit SIM-043)
                from mtstudio.studio import studio_simulation
                result = (studio_simulation.thermal_check if route.endswith('/check') else studio_simulation.thermal)(self.library_root, payload)
            elif route == '/api/motion/simulate':
                from mtstudio.motion import run as motion_run
                result = motion_run.simulate(self.library_root, payload)
                from mtstudio.studio import studio_studies
                studio_studies.remember('motion', result.get('source_path') or '', payload, result, self.library_root)
            elif route in ('/api/motion/simulate/start', '/api/motion/simulate/cancel'):   # in the background, with Stop (audit SIM-015)
                from mtstudio.motion import run as motion_run
                result = motion_run.start(self.library_root, payload) if route.endswith('/start') else motion_run.cancel()
            elif route in ('/api/motion/clashes/start', '/api/motion/clashes/cancel'):
                from mtstudio.motion import clashes as motion_clashes
                result = motion_clashes.start(self.library_root, payload) if route.endswith('/start') else motion_clashes.cancel()
            elif route == '/api/studies/save':
                from mtstudio.studio import studio_studies
                result = studio_studies.save(self.library_root, payload)
            elif route == '/api/studies/report':   # a SimulationReport document from a saved study (audit SIM-031)
                from mtstudio.studio import simulation_report
                result = simulation_report.make(self.library_root, str(payload.get('project') or ''), str(payload.get('name') or ''), payload.get('report'))
            elif route == '/api/twin/configure':
                from mtstudio.robotics.twin import TWIN
                result = TWIN.configure(payload.get('model'), payload.get('source'), payload.get('host'), payload.get('arm'))
            elif route.startswith('/api/optimization/'):
                from mtstudio.optimization import manager
                result = manager.handle_post(self.library_root, route.rsplit('/', 1)[-1], payload)   # every Optimise action (optimization/manager.py)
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
            elif route == '/api/profile-replacement/preview':
                result = preview_profile_replacement(self.library_root, knowledge_index(self.library_root), payload)
            elif route == '/api/knowledge/index':
                result=knowledge_index(self.library_root).sync(payload.get('project'))
            elif route == '/api/knowledge/graph':
                result=knowledge_index(self.library_root).graph(payload['project'],payload['source_path'],source_override=payload.get('source'))
            elif route == '/api/knowledge/match':
                result=match_line_group(knowledge_index(self.library_root),payload['project'],payload['source_path'],payload['template_path'],payload.get('source'))
            elif route == '/api/sketch/solve' and payload.get('referencePreview'):
                from re import escape, fullmatch, search
                from mtstudio.language.mt_source_document import sections
                from mtstudio.kernel.ops.sketch import picked_reference, reference_statements
                expression = str(payload.get('reference') or '')
                from mtstudio.kernel.sketch_datums import LISTS
                listed = LISTS.get(str(payload.get('statement') or '').split(' ')[0])      # another sketch, a curve, an axis or a point (audit SK-080)
                if not listed and not fullmatch(r'[A-Za-z_]\w*\.[A-Za-z_]\w*', expression):
                    raise ValueError('Choose a solid output from a feature in this model.')
                source = payload['source']
                if listed:
                    from mtstudio.studio.sketch_memory import linked_value
                    workspace = authored_workspace(self.library_root, payload['source_path'], source)
                    if workspace.get('compilation_error') or workspace.get('evaluation_error'):
                        raise ValueError(workspace.get('compilation_error') or workspace['evaluation_error'])
                    solid = linked_value(workspace, expression, source)
                else:
                    signature = next((s for s in sections(source) if s['name'] == 'methodSignature'), None)
                    if signature is None:       # a bare StopIteration here was a 500; a model without outputs is the caller's problem
                        raise ValueError('This model has no outputs section to show the reference from.')
                    alias = 'sketchReferencePreview'
                    while alias in source:
                        alias += '_'
                    exposed = search(r'\boutput\s+Solid\s+(\w+)\s+source\s+(?:steps|algorithm)\.' + escape(expression) + r'\s*;', signature['body'])
                    if exposed:
                        alias = exposed[1]
                    else:
                        at = signature['end'] - 1
                        source = source[:at] + f'\n    output Solid {alias} source steps.{expression};\n' + source[at:]
                    workspace = authored_workspace(self.library_root, payload['source_path'], source)
                    if workspace.get('compilation_error') or workspace.get('evaluation_error'):
                        raise ValueError(workspace.get('compilation_error') or workspace['evaluation_error'])
                    solids = workspace['geometry']['wireframe']['meshes']
                    solid = next((row for row in solids if row.get('output_port') == alias or row.get('label') == alias), None)
                    if solid is None:
                        raise ValueError(f'{expression} did not produce a solid for the sketch.')
                said, kept, lost, near = [], [], [], payload.get('near')      # what is not certain about the names, the statement with what they stand for now (audit SK-078), the lost names (SK-079)
                if near and not near.get('for'):      # a click on the part: which edge, loop or corner it is (SK-073)
                    rows, statement = picked_reference(payload['statement'], solid, payload['plane'], near, names=[])
                    kept.append(statement)
                else:
                    rows = reference_statements([payload['statement']], [solid], payload['plane'], notes=said, links=kept, names=payload.get('names') or [], near=near, lost=lost, others={listed: [solid]} if listed else None,
                                                sketch=payload.get('entities'),
                                                sizes=(payload.get('dimensions') or [], payload.get('angles') or [], payload.get('counts') or []) if payload.get('entities') else None)
                result = {'entities': rows, 'notes': said, 'statement': kept[0], 'lost': lost}
            elif route == '/api/sketch/solve' and payload.get('sketch3d'):      # the 3D sketch editor (audit SK-108 to SK-111)
                from mtstudio.studio.studio_sketch3d import solve_sketch3d
                result = solve_sketch3d(self.library_root, payload)
            elif route == '/api/sketch/solve':
                from mtstudio.kernel.sketch import editor_state
                result = editor_state(payload['entities'], payload.get('dimensions') or [], drag=payload.get('drag'), angles=payload.get('angles') or [], auto=payload.get('auto'), quick=bool(payload.get('quick')), counts=payload.get('counts') or [])      # quick: a drag step (audit SK-052)
            elif route == '/api/library/analysis':   # the same analyses on the draft on screen (its text comes in the body), not the saved file
                from mtstudio.studio.studio_analysis import run_analysis
                if not isinstance(payload.get('options') or {}, dict):
                    raise ValueError('options must be a JSON object')
                result = run_analysis(self.library_root, str(payload.get('path') or ''), str(payload.get('kind') or ''), payload.get('options') or {}, payload.get('source'))
            elif route == '/api/library/command':
                from mtstudio.studio.studio_commands import run_command
                from mtstudio.kernel.preview_difference import cancel_running
                cancel_running()      # a command is about to build: an earlier preview's difference gives the workers up
                result = run_command(self.library_root, payload, for_window=True)
            elif route == '/api/library/face-makers':   # which step made each face of one body (hover names it, a pick points at its step)
                from mtstudio.studio.studio_face_makers import face_makers
                with window():      # the window's own build: asking for the whole one would build the parts that are not open
                    result = face_makers(self.library_root, payload)
            elif route == '/api/library/mark':   # a spot, circle, line or arrow drawn on the view, in words for the Chat (mark_words.py)
                from mtstudio.studio.mark_words import describe
                with window():
                    result = describe(self.library_root, payload)
            elif route == '/api/library/input-ghost':   # a feature's input drawn faded while its panel is open (Thicken's surface)
                from mtstudio.studio.studio_input_ghost import input_ghost
                with window():
                    result = input_ghost(self.library_root, payload)
            elif route == '/api/library/sheet-measure':   # the thickness Convert to sheet metal measures, shown in its panel (audit SM-024)
                from mtstudio.studio.studio_sheet_measure import sheet_measure
                result = sheet_measure(self.library_root, payload)
            elif route == '/api/library/preview-difference':   # F-c: the exact removed (red) and added (green) material of a feature preview
                from mtstudio.studio.studio_preview_difference import preview_difference
                with window():
                    result = preview_difference(self.library_root, payload)
            elif route == '/api/library/edit':
                from mtstudio.kernel.preview_difference import cancel_running
                cancel_running()      # a build is wanted now: an earlier preview's difference gives the workers up
                if payload.get('build_upto'):   # a feature panel's preview while that feature is edited: built up to it (Round 3 PF-031)
                    from mtstudio.studio.edit_rollback import rolled_workspace
                    result = rolled_workspace(self.library_root, payload['source_path'], payload['source'], str(payload['build_upto']))
                else:
                    with window():
                        result = authored_workspace(self.library_root, payload['source_path'], payload['source'])
                if result.get('compilation_error'): raise ValueError(result['compilation_error'])
            elif route == '/api/library/collection':
                from mtstudio.studio.studio_collection_editing import edit_collection_call
                result = edit_collection_call(self.library_root, payload)
            elif route == '/api/library/expression':
                from mtstudio.studio.studio_body_editing import edit_expression
                result = edit_expression(self.library_root, payload)
            elif route == '/api/library/configuration':
                from mtstudio.studio.studio_configuration import edit_configuration
                result = edit_configuration(self.library_root,payload)
            elif route == '/api/library/input':
                from mtstudio.studio.studio_parameter_controls import edit_input_control
                result = edit_input_control(self.library_root,payload)
            elif route == '/api/library/module':
                from mtstudio.studio.studio_body_editing import edit_module
                result = edit_module(self.library_root, payload)
            elif route == '/api/library/connect':
                from mtstudio.language.mt_graph_connect import connect
                result = connect(self.library_root, payload)
            elif route == '/api/library/graph/add':
                from mtstudio.language.mt_graph_connect import add_node
                result = add_node(self.library_root, payload)
            elif route == '/api/library/delete':
                result = delete_file(self.library_root, payload)
            elif route == '/api/library/rename':
                result = rename_model(self.library_root, payload)
            elif route == '/api/library/move':      # into a project, a new one or one that is there
                result = move_model(self.library_root, payload)
            elif route == '/api/library/folder/delete':
                result = delete_folder(self.library_root, payload)
            elif route == '/api/library/folder/rename':
                result = rename_library_folder(self.library_root, payload)
            elif route in {'/api/library/projects/delete', '/api/library/trash/restore', '/api/library/trash/empty'}:   # the Library's trash (studio_trash.py)
                from mtstudio.studio import studio_trash
                act = {'delete': studio_trash.delete_projects, 'restore': studio_trash.restore, 'empty': studio_trash.empty}[route.rsplit('/', 1)[1]]
                result = act(self.library_root, payload)
            elif route == '/api/library/unfinished':
                from mtstudio.harness import unfinished
                act = payload.get('act')
                if act not in {'keep', 'bring_back', 'drop'}:
                    raise ValueError('act is keep, bring_back or drop.')
                result = unfinished.keep_page(self.library_root, payload) if act == 'keep' else (unfinished.bring_back if act == 'bring_back' else unfinished.drop)(self.library_root, payload.get('id'))
            elif route == '/api/library/tag':
                result = set_project_tag(self.library_root, payload)
            elif route == '/api/library/main':   # the assembly shown first in its project
                from mtstudio.studio.library_main import set_main
                result = set_main(self.library_root, payload)
            elif route == '/api/library/groups':   # the Library's own folders around projects; no file moves
                result = change_groups(self.library_root, payload)
            elif route == '/api/library/project':
                result = project_source(self.library_root, payload)
            elif route in {'/api/library/generator/propose', '/api/library/generator/keep'}:   # carry an edit of a generated file into its script
                from mtstudio.studio import studio_generator
                if route.endswith('/propose'):
                    result = studio_generator.propose(self.library_root, payload['source_path'], payload['source'])
                else:
                    result = studio_generator.keep(self.library_root, payload['script'], payload['script_text'], payload['base'])
            elif route == '/api/library/save':
                with window():
                    result = save_source(self.library_root, payload['source_path'], payload['source'], payload['content_hash'], node_positions=payload.get('node_positions'))
                from mtstudio.studio.studio_versions import checkpoint_after_save
                version = checkpoint_after_save(self.library_root, payload['source_path'])   # a project with a version history records every save
                if version: result['version'] = version
                try:   # a project that asked for it checks the saved model against its Brief in the background (harness/automations.py)
                    from mtstudio.harness import automations
                    if automations.after_save(self.library_root, payload['source_path']): result['automation'] = 'queued'
                except Exception:   # noqa: BLE001  (never fails a save)
                    pass
            elif route == '/api/drawings/render':
                from mtstudio.studio.studio_drawings import render_drawing
                result = render_drawing(self.library_root, payload.get('source_path') or None, source=payload.get('source'))
            elif route == '/api/drawings/critique':
                from mtstudio.studio.studio_drawings import critique_drawing
                result = critique_drawing(self.library_root, payload.get('source_path') or None, payload.get('source'),
                                          payload.get('model') or None, payload.get('url') or None)
            elif route == '/api/drawings/propose':
                from mtstudio.studio.studio_drawing_agents import propose_drawing
                result = propose_drawing(self.library_root, payload.get('source_path') or None, payload.get('source'),
                                         model=payload.get('model') or None, url=payload.get('url') or None)
            elif route == '/api/drawings/roundtrip':
                from mtstudio.studio.studio_drawing_agents import roundtrip_drawing
                result = roundtrip_drawing(self.library_root, payload.get('source_path') or None, payload.get('source'),
                                           model=payload.get('model') or None, url=payload.get('url') or None)
            elif route == '/api/drawings/faces':
                from mtstudio.studio.studio_drawings import subject_faces
                result = {'faces': subject_faces(self.library_root, payload.get('source_path') or None, payload.get('source'))}
            elif route == '/api/drawings/place':      # a click on the sheet: a size or a symbol there (audit DM-157)
                from mtstudio.studio.studio_drawing_marks import place
                result = place(self.library_root, payload)
            elif route in ('/api/drawings/size-behind', '/api/drawings/size-change'):      # a size double-clicked on the sheet, changed in the model (audit DM-158)
                from mtstudio.studio.model_sizes import behind, change
                with window():
                    result = (behind if route.endswith('behind') else change)(self.library_root, payload)
            elif route == '/api/drawings/bake':
                from mtstudio.studio.studio_drawings import bake_drawing
                result = bake_drawing(self.library_root, payload.get('source_path') or None, payload.get('source'))
            elif route == '/api/drawings/revision':
                from mtstudio.studio.studio_drawing_release import new_revision
                result = new_revision(self.library_root, payload['source_path'], payload.get('change') or '')
            elif route == '/api/drawings/today':
                from mtstudio.studio.studio_drawing_release import if_drawn_today
                result = if_drawn_today(self.library_root, payload['source_path'])
            elif route == '/api/drawings/new':
                from mtstudio.studio.studio_drawings import new_drawing, new_piping_drawings
                result = new_piping_drawings(self.library_root, payload['subject_path']) if payload.get('kind') == 'piping' else new_drawing(self.library_root, payload['subject_path'], payload.get('name') or None, payload.get('after') or None, payload.get('kind') or None)
            elif route == '/api/presentations/save':
                from mtstudio.studio.studio_presentations import save_presentation
                result = save_presentation(self.library_root, payload.get('model', ''), payload.get('shots'), payload.get('path') or None, payload.get('title', ''), payload.get('expected_hash') or None)
            elif route == '/api/presentations/image':
                from mtstudio.studio.studio_presentations import save_image
                result = save_image(self.library_root, payload.get('path', ''), payload.get('shot', ''), payload.get('data', ''), payload.get('format', 'png'))
            elif route == '/api/presentations/reveal':
                from mtstudio.studio.studio_presentations import reveal_presentation
                result = reveal_presentation(self.library_root, payload.get('path', ''))
            elif route == '/api/drawings/save':
                from mtstudio.studio.studio_drawings import save_drawing
                result = save_drawing(self.library_root, payload['source_path'], payload['source'], payload.get('content_hash'))
            elif route == '/api/library/cancel':   # Cancel on the Updating notice: builds of this file stop at their next module
                from mtstudio.language import mt_cancel
                result = {'cancelled': mt_cancel.cancel(payload.get('path', ''))}
            elif route == '/api/library/evaluate':
                with window():
                    result = evaluate_library_workspace(self.library_root, {**payload, 'partial': True})
            elif route == '/api/library/open-file':   # File > Open: a file from disk, opened as a copy in User Library (studio_open_file.py)
                from mtstudio.studio.studio_open_file import open_file_copy
                result = open_file_copy(self.library_root, payload)
            elif route == '/api/library/create':
                if payload.get('draft'):      # no project chosen: a draft (studio_drafts.py)
                    from mtstudio.studio.studio_drafts import create as create_draft
                    result = create_draft(self.library_root, Path(payload['source_path']).stem, payload['source'])
                else:
                    from mtstudio.studio.blank_files import beside
                    result = create_file(self.library_root, beside(self.library_root, payload['source_path']), payload['source'],
                                         create_project=payload.get('create_project', False))
            elif route == '/api/library/blank':   # New, the plus button and a build from the Chat: the empty Untitled draft (blank_files.py)
                from mtstudio.studio.blank_files import open_blank
                result = open_blank(self.library_root, payload)
            elif route == '/api/library/blank/settle':   # it is a part, an assembly, a skeleton or a document: a real file of a project
                from mtstudio.studio.blank_files import settle
                result = settle(self.library_root, payload, chats=lambda *moved: chat_service(self.library_root).files_moved(*moved))
            elif route == '/api/library/new-model/discard':   # a new model's tab closed: remove the file if it is still the untouched starter
                from mtstudio.studio.studio_new_model import discard_untouched
                result = discard_untouched(self.library_root, payload.get('source_path', ''), payload.get('page', ''))
            elif route == '/api/library/open-files':   # the files this page has in its tabs: an empty new file open elsewhere is not removed
                from mtstudio.studio import open_files
                open_files.note(payload.get('page', ''), payload.get('paths'))
                result = {'ok': True}
            elif route == '/api/library/projects':
                result = create_project(self.library_root, payload.get('name'), draft=bool(payload.get('draft')))
                if payload.get('draft'):      # a document made with no project chosen
                    from mtstudio.studio.studio_drafts import mark as mark_draft
                    mark_draft(self.library_root, result['name'], True)
            elif route == '/api/library/project/copy':
                result = copy_project(self.library_root, payload)
            elif route == '/api/library/reveal':
                result = reveal_folder(self.library_root, str(payload.get('section', '')), payload.get('folder'))
            elif route == '/api/library/rebuild/step':   # the measured facts of an imported part, for the Chat's Rebuild
                from mtstudio.studio import step_facts
                result = step_facts.rebuild_request(self.library_root, str(payload.get('source_path', '')))
            elif route == '/api/library/convert/step':
                from mtstudio.studio import step_import
                result = step_import.start_convert(self.library_root, str(payload.get('source_path', '')))
            else:
                catalog = compile_catalog(self.library_root)
                catalog['catalog_revision_id'] = 0
                result = {'recipe': instantiate_composite(payload['geometry'], payload['recipe'], catalog, payload['method_instance_id'], self.library_root)}
            self.json_response(result)
        except ConnectionError:
            self.close_connection = True   # the browser went away; nobody is left to answer
        except (ValueError, KeyError, OSError) as error:
            self.json_response({'error': str(error)}, HTTPStatus.BAD_REQUEST)
        except Exception as error:
            self.internal_error(error)

    def do_PUT(self):
        self.json_response({'error': 'Unknown endpoint'}, HTTPStatus.NOT_FOUND)

    def do_DELETE(self):
        if self._foreign_host():
            return
        if urlparse(self.path).path == '/mcp':      # an outside agent ends its MCP session
            from mtstudio.studio import studio_mcp
            studio_mcp.delete(self)
            return
        self.do_PUT()

    def serve_static(self, route):
        root = self.static_root.resolve()
        path = (root / (unquote(route).lstrip('/') or 'index.html')).resolve()
        if not path.is_relative_to(root):
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        if not path.is_file() and (path.parent == root / 'assets' or path.suffix):   # a file that is not there (an older build's chunk asked for by a
            self.send_error(HTTPStatus.NOT_FOUND)   # tab opened before a rebuild): the start page in its place is no script, and broke the sketch editor
            return
        if not path.is_file(): path = root / 'index.html'   # an address of the app itself
        if not path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND, 'Build the UI first')
            return
        info = path.stat()
        tag = f'"{info.st_mtime_ns:x}-{info.st_size:x}"'
        content_type = mimetypes.guess_type(path.name)[0] or 'application/octet-stream'
        # Vite names the files under assets/ by their content, so a browser may keep them for good; everything else
        # (index.html above all) is checked each time, and answered with 304 when unchanged.
        hashed = path.parent == root / 'assets'
        cache_control = 'public, max-age=31536000, immutable' if hashed else 'no-cache'
        if self.headers.get('If-None-Match') == tag:
            self.send_response(HTTPStatus.NOT_MODIFIED)
            self.send_header('ETag', tag)
            self.send_header('Cache-Control', cache_control)
            self.end_headers()
            return
        body, encoded = static_body(path, info, content_type, accepts_gzip(self.headers))
        self.send_response(HTTPStatus.OK)
        self.send_header('Content-Type', content_type)
        if encoded: self.send_header('Content-Encoding', 'gzip')
        if compressible(content_type): self.send_header('Vary', 'Accept-Encoding')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('ETag', tag)
        self.send_header('Cache-Control', cache_control)
        self.end_headers()
        self.wfile.write(body)


_STATIC_GZIP = {}     # (path, mtime, size) -> gzipped bytes; the built UI is a few MB, compressed once per build


def compressible(content_type):
    return content_type.startswith('text/') or content_type in {
        'application/javascript', 'application/json', 'image/svg+xml', 'font/ttf', 'font/otf', 'application/x-font-ttf'}


def accepts_gzip(headers):
    return any(part.strip().split(';')[0] == 'gzip' and not re.search(r';\s*q=0(?:\.0*)?\s*$', part)
               for part in headers.get('Accept-Encoding', '').split(','))


def static_body(path, info, content_type, gzip_ok):
    """A UI file's bytes, gzipped when the browser takes it and that saves something. Returns (bytes, gzipped?)."""
    if not (gzip_ok and info.st_size > 1024 and compressible(content_type)):
        return path.read_bytes(), False
    key = (str(path), info.st_mtime_ns, info.st_size)
    body = _STATIC_GZIP.get(key)
    if body is None:
        import gzip
        body = gzip.compress(path.read_bytes(), compresslevel=6)
        for old in [k for k in _STATIC_GZIP if k[0] == key[0]]: _STATIC_GZIP.pop(old, None)
        _STATIC_GZIP[key] = body
    return body, True


class StudioServer(ThreadingHTTPServer):
    # On Windows, address reuse lets a second server bind a port that is already serving, so an old and a new Studio share it
    # and answer requests at random. Refuse the second one there; elsewhere keep the usual quick restart.
    allow_reuse_address = sys.platform != 'win32'
    # The listen queue: Python's default of 5 made Windows refuse connections outright when a view opened (the Graph view loads
    # its script and style chunks while the model build is polled), so the page waited on a model that never arrived.
    request_queue_size = 128


class DualStackServer(StudioServer):
    """Listens on IPv6 and IPv4 at once. Windows resolves 'localhost' to ::1 first, and a browser waits about 300 ms on
    every new connection before it falls back to 127.0.0.1 when only IPv4 is listening."""
    address_family = socket.AF_INET6

    def server_bind(self):
        self.socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
        super().server_bind()


def make_servers(host, port, handler):
    """The servers for --host: all addresses on both IP versions for 0.0.0.0, and for a loopback host the IPv4 one plus
    ::1 on the same port when that is free, so 'localhost' connects at once either way."""
    if host in {'0.0.0.0', '', '::'} and socket.has_ipv6:
        try:
            return [DualStackServer(('::', port), handler)]
        except OSError as error:
            if getattr(error, 'winerror', None) == 10048 or error.errno in {48, 98}: raise    # the port is in use
    first = StudioServer((host, port), handler)
    servers = [first]
    if host in {'127.0.0.1', 'localhost'} and socket.has_ipv6:
        class Loopback6(StudioServer): address_family = socket.AF_INET6
        try: servers.append(Loopback6(('::1', first.server_port), handler))
        except OSError: pass    # no IPv6 loopback here: IPv4 alone still works
    return servers


def start_warmer(library_root):
    """Build the library's models into the disk cache in a low-priority helper process (see workspace_warm), so first opens are
    fast too. Off with --no-warm, MT_WORKSPACE_WARM=0, or MT_WORKSPACE_CACHE=0. It stops by itself when this server stops."""
    import os, subprocess
    if os.environ.get('MT_WORKSPACE_WARM', '1') == '0' or os.environ.get('MT_WORKSPACE_CACHE', '1') == '0':
        return None
    flags = 0x00004000 | 0x08000000 if os.name == 'nt' else 0      # BELOW_NORMAL_PRIORITY_CLASS | CREATE_NO_WINDOW
    try:
        return subprocess.Popen([sys.executable, '-B', '-m', 'mtstudio.studio.workspace_warm', '--library-root', str(library_root),
                                 '--parent', str(os.getpid())], cwd=str(REPO_ROOT), creationflags=flags)
    except OSError as error:
        print(f'Background warm-up not started: {error}', flush=True)
        return None


def register_studio(port, library_root, host):
    """Track this Studio for studio_ctl without affecting startup."""
    def work():
        try:
            import atexit
            from mtstudio.studio import studio_registry as registry
            entry = registry.register(port, library_root, host, repo_root=REPO_ROOT)
            atexit.register(registry.unregister, entry)
        except Exception as error:      # Studio serving continues if tracking fails
            print(f'Studio tracking unavailable: {error}', flush=True)
    import threading
    threading.Thread(target=work, daemon=True).start()


def use_library(root):
    """Serve this library: the handler's root, and the kernel's, where the files a model reads (STEP, meshes, DXF, pictures) are looked up.
    Left at the checkout's own library, a Studio on another library built every imported file from the wrong folder (audit EXC-001)."""
    from mtstudio.kernel import geometry_kernel
    StudioHandler.library_root = Path(root).resolve()
    geometry_kernel.STEP_ROOT = StudioHandler.library_root


def main():
    import threading
    from mtstudio.kernel.native_workers import enable, prestart
    enable()
    threading.Thread(target=prestart, daemon=True, name='native-worker-prestart').start()   # workers ready (OCP imported) before the first build (SPD-027)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=3031)
    parser.add_argument('--static', type=Path, default=ROOT / 'ui' / 'dist')
    parser.add_argument('--library-root', type=Path, default=ROOT / 'model_library')
    parser.add_argument('--no-warm', action='store_true', help='(the default now) do not build the library models into the cache in the background')
    parser.add_argument('--warm', action='store_true', help='build the most recent library models into the cache in the background after start')
    parser.add_argument('--allow-no-kernel', action='store_true', help='start even when Open CASCADE cannot be loaded (solids will fail)')
    parser.add_argument('--mcp', choices=('off', 'read', 'propose'), default=None, help='outside agents over MCP at /mcp, for this run (default: the setting saved in Studio, off unless a person turned it on)')
    args = parser.parse_args()
    if args.mcp:
        from mtstudio.harness import outside_agent
        outside_agent.set_flag(args.mcp)
    from mtstudio.kernel.geometry_backend import occ_available, missing_message
    if not occ_available() and not args.allow_no_kernel and not os.environ.get('MT_ALLOW_NO_KERNEL'):
        # The wrong Python (the system one, not the project's .venv) has no Open CASCADE: a Studio started with it looks fine and
        # then fails on every solid. Refuse at once instead, before the port is taken.
        raise SystemExit('STOPPED: ' + missing_message('This Studio') + r' Start it with .\studio.ps1 (Windows) or ./studio.sh, which use the project Python.')
    use_library(args.library_root)
    StudioHandler.static_root = args.static.resolve()
    from mtstudio.studio import studio_about
    studio_about.LAUNCH.update(no_warm=bool(args.no_warm),
                               static='' if StudioHandler.static_root == (ROOT / 'ui' / 'dist').resolve() else str(StudioHandler.static_root))
    try:
        servers = make_servers(args.host, args.port, StudioHandler)
    except OSError as error:
        from mtstudio.studio import studio_ctl
        raise SystemExit(studio_ctl.busy_message(args.port, error.strerror or str(error)))
    print(f'MT-only Studio running at http://{args.host}:{args.port}', flush=True)
    try:   # the plugins a person enabled, as they were checked: classes installed, commands registered (studio_plugins)
        from mtstudio.studio import studio_plugins
        plugins = studio_plugins.load(StudioHandler.library_root)
        if plugins['loaded'] or plugins['skipped']:
            print('plugins:', ', '.join(plugins['loaded']) or 'none', ''.join(f'; not loaded {row["id"]}: {row["reason"]}' for row in plugins['skipped']), flush=True)
    except Exception as error:   # a plugin never stops the Studio from starting
        print('plugins not loaded:', error, flush=True)
    try:   # scheduled automations: a clock that queues the ones whose time has come (they check and propose, never save; harness/automations.py)
        from mtstudio.harness import automations
        automations.start_clock(StudioHandler.library_root)
    except Exception as error:   # noqa: BLE001
        print('automations clock not started:', error, flush=True)
    # Nothing of the library is read at start: the server lists it when asked and parses a model when it is picked (docs/benchmarks/LAZY_LIBRARY_2026-11-20.md).
    # The agent knowledge index, the model warm-up and the help passages are built when first used; each can still be started at launch (below).
    if os.environ.get('MT_KNOWLEDGE_SCAN') == '1':
        from mtstudio.knowledge.mt_knowledge import sync_in_background
        sync_in_background(StudioHandler.library_root)
    register_studio(servers[0].server_port, StudioHandler.library_root, args.host)
    if not occ_available():      # only with --allow-no-kernel
        print('WARNING: ' + missing_message('Solids, extrusions and exports'), flush=True)
    # fix the cache's code version to the code this process loaded, now: worked out at the first request instead, a code update
    # in between would stamp replies built by old code with the new version (and disagree with the warm-up helper's stamp)
    from mtstudio.studio.workspace_cache import code_fingerprint
    code_fingerprint()
    from mtstudio.studio import studio_freshness
    studio_freshness.note_start()      # the code as it is now: the window says so when the files move on (studio_freshness)
    if args.warm and not args.no_warm:      # off by default: it builds library models in the background, which is what slowed a restart (--warm turns it on)
        start_warmer(StudioHandler.library_root)
    # The caches hold millions of small objects (meshes, catalogs). The cyclic collector walked all of them every few thousand
    # allocations: collect once, leave what exists alone, and collect rarely. Only reference cycles wait longer; plain garbage is freed at once.
    import gc
    gc.collect()
    gc.freeze()
    gc.set_threshold(200_000, 20, 20)
    import threading
    def warm_help():      # the help bot's meaning search: embed any passage not yet embedded now, so the first question does not wait (nothing happens without an embedding model)
        try:
            from mtstudio.studio import studio_help
            studio_help.warm(StudioHandler.library_root)   # the library this Studio serves (a test Studio on a scratch library warmed the real one's solved reports)
        except Exception:
            pass
    if os.environ.get('MT_HELP_WARM') == '1':      # off by default: the passages are embedded when the first question needs them
        threading.Thread(target=warm_help, daemon=True).start()
    def fresh_registry():   # the feature registry rebuilt when a source changed since it was built, so the bot and the agents read today's app
        try:
            from mtstudio.studio import feature_registry
            feature_registry.refresh_if_stale(background=False)
        except Exception as error:
            print('feature registry not rebuilt:', error)
    if os.environ.get('MT_REGISTRY_REFRESH', '1') != '0':
        threading.Thread(target=fresh_registry, name='feature-registry', daemon=True).start()
    for extra in servers[1:]: threading.Thread(target=extra.serve_forever, daemon=True).start()
    from mtstudio.language.kg2_methods import prewarm_catalog
    prewarm_catalog(StudioHandler.library_root, delay=0.2)      # the class catalogue, compiled once on a thread of its own while the window loads
    try:
        servers[0].serve_forever()
    finally:
        from mtstudio.studio import run_events
        run_events.close_all()      # end the live run streams, so their threads do not outlive the server


if __name__ == '__main__': main()
