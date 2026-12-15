from __future__ import annotations
import hashlib
import os
import shutil
import pickle
import re
import threading
from functools import lru_cache
from pathlib import Path
from typing import Any
from mtstudio.documents.role import is_document_file
from mtstudio.language.kg2_methods import MTParseError, _block, _without_comments, parse_mt
from mtstudio.language.mt_descriptor import DescriptorError, class_parts, parse_descriptor
from mtstudio.language.mt_source_document import read_source
from mtstudio.language.path_scope import contained_files

def source_path(root: Path, relative: str) -> Path:
    root = root.resolve()
    requested = Path(relative)
    if not relative or requested.is_absolute() or requested.drive:
        raise ValueError('Choose a relative MT library path')
    candidate = (root / requested).resolve()
    if not candidate.is_relative_to(root) or candidate.suffix.lower() != '.mt':
        raise ValueError('Source must be an MT file inside the library')
    if not candidate.is_file():
        raise ValueError('MT library source was not found')
    return candidate

def _entry(root: Path, path: Path, raw_source: str | None = None) -> dict[str, Any]:
    relative = path.relative_to(root).as_posix()
    parts = path.relative_to(root).parts
    group = parts[0] if parts and parts[0] in {'Standard Library', 'User Library'} else 'Unsorted'
    folders = class_parts(([group] + list(parts[1:-1])) if group != 'Unsorted' else parts[:-1])
    entry: dict[str, Any] = {'source_path': relative, 'source_absolute_path': str(path.resolve()), 'name': path.stem, 'namespace': '.'.join(folders), 'category': folders[0] if folders else 'Library', 'library_group': group, 'project': parts[1] if group == 'User Library' and len(parts) > 2 else None, 'kind': 'Definition', 'summary': '', 'parameters': [], 'method_signature': None, 'operations': [], 'parse_error': None, 'geometry_descriptor': None}
    if raw_source is None:
        raw_source = read_source(path)
    try:
        source = _without_comments(raw_source.replace('\r\n', '\n').replace('\r', '\n'))
    except MTParseError:   # an unclosed string: the parse below reports it; the rest of this entry reads the text as it is
        source = raw_source
    try:
        record = parse_mt(path, root, source=raw_source)
        entry.update({key: record[key] for key in ('name', 'summary', 'parameters', 'method_signature')})
        entry['operations'] = [method['operation'] for method in record['methods']]
        entry['kind'] = 'Example' if record['is_example'] else 'Method' if record['method_signature'] else 'Interface' if 'Interfaces' in folders else 'Definition'
        entry['features'] = len(re.findall(r'(?m)^\s*module\s+\w+', source))   # the model's features, shown beside the file in the library
        geometry_block = _block(source, 'geometry') or _block(source, 'geometryObjects') or ''
        if re.search('\\bobject\\s+\\w+\\s+[\\w.]+\\s*\\{', geometry_block):
            descriptor = parse_descriptor(source)
            entry['kind'] = 'Example' if record['is_example'] else 'Descriptor'
            entry['geometry_descriptor'] = {'usage': descriptor['metadata'].get('usage', 'Instance'), 'object_count': len(descriptor['objects']), 'method_count': len(descriptor['methods']), 'frame_count': len(descriptor['frames']), 'module_count': len(descriptor['modules'])}
    except (OSError, UnicodeError, MTParseError, DescriptorError) as exc:
        entry['parse_error'] = str(exc)
        entry['kind'] = 'Unparsed'
    entry['qualified_name'] = '.'.join([*folders, entry['name']])
    metadata = _block(source, 'descriptor') or ''
    binding = {key: json_value for key, json_value in re.findall('\\b(designId|componentId)\\s+"([^"\\\\]*)"\\s*;', metadata)}
    if binding:
        entry['source_binding'] = binding
    return entry

_entry_disk = None


def _entry_store():
    """The parsed summaries kept on disk (see mtstudio/disk_cache.py): an entry is decided by its own file and by the parsing code, so it is filed under
    the text of the language package and of this file, and survives a restart, an edit elsewhere and a merge. Listing 400 files cost about four seconds
    after every restart before this."""
    global _entry_disk
    if _entry_disk is None:
        from mtstudio.disk_cache import DiskCache, content_version
        _entry_disk = DiskCache('library-entries', content_version('language', 'studio/studio_library.py', 'documents/role.py'), limit_mb=64)
    return _entry_disk


@lru_cache(maxsize=2048)
def _entry_cached(root: str, path: str, modified_ns: int, size: int) -> dict[str, Any]:
    key = f'{root}|{path}|{modified_ns}|{size}'
    stored = _entry_store().get(key)
    if stored is not None:
        return stored
    entry = _entry(Path(root), Path(path))
    _entry_store().put(key, entry)
    return entry


@lru_cache(maxsize=2048)
def _entry_pickled(root: str, path: str, modified_ns: int, size: int) -> bytes:
    return pickle.dumps(_entry_cached(root, path, modified_ns, size), pickle.HIGHEST_PROTOCOL)


def library_inventory(root: Path) -> list[dict[str, Any]]:
    """Every MT file with its parsed summary. An entry depends only on its own file, so it is reused until that file changes (the page asks
    for this list on every load, and parsing all files took over a second)."""
    root = root.resolve()
    files = []
    complete = True
    for path in sorted(contained_files(root, allow_file_links=True)):
        try:
            stat = path.stat()
            signature = (stat.st_mtime_ns, stat.st_size)
        except OSError:
            signature = None
            complete = False
        files.append((str(path), signature))

    # One read on restart instead of reopening each source and each cached summary.
    store = _entry_store()
    key = f'inventory|{root}'
    if complete:
        snapshot = store.get(key)
        if snapshot is not None and snapshot[0] == files:
            return snapshot[1]

    entries = []
    for filename, signature in files:
        path = Path(filename)
        if is_document_file(path):   # documents are listed by the Documents workspace
            continue
        if signature is None:
            entries.append(_entry(root, path))
            continue
        # a private copy: callers add keys to entries. The entry is pickled once per file version, so only the loading is paid per call.
        entries.append(pickle.loads(_entry_pickled(str(root), filename, *signature)))
    if complete:
        store.put(key, (files, entries))
    return entries


# ---- The lazy library: listing it never parses a file ---------------------------------------------------------------------------------------------------
# What the library panel needs at load is the shape: which folders and files there are. A file's parsed summary (kind, parameters, signature ...) is only
# looked at when a folder is opened, a model is picked, or a search wants it. The summaries seen so far are kept in ONE small index file on disk (rows of
# [modified time, size, summary] per file), refreshed only for the files that changed, and a file with no current row is listed by name alone until
# someone asks for its details. Nothing in library_shape calls the parser; library_details does, for the files it is given.
_index_disk = None
_INDEX: dict[str, dict[str, tuple]] = {}
_INDEX_LOCK = threading.Lock()


def _index_store():
    global _index_disk
    if _index_disk is None:
        from mtstudio.disk_cache import DiskCache, content_version
        _index_disk = DiskCache('library-index', content_version('language', 'studio/studio_library.py'), limit_mb=64)
    return _index_disk


def _index_rows(root: Path) -> dict[str, tuple]:
    key = str(root)
    with _INDEX_LOCK:
        rows = _INDEX.get(key)
        if rows is None:
            stored = _index_store().get(f'index|{key}')
            rows = _INDEX[key] = dict(stored) if isinstance(stored, dict) else {}
        return rows


def _shallow(root: Path, path: Path) -> dict[str, Any]:
    """An entry from the file's place and name alone (no read of the file): what the panel needs to put it in its folder."""
    relative = path.relative_to(root).as_posix()
    parts = path.relative_to(root).parts
    group = parts[0] if parts and parts[0] in {'Standard Library', 'User Library'} else 'Unsorted'
    folders = class_parts(([group] + list(parts[1:-1])) if group != 'Unsorted' else parts[:-1])
    return {'source_path': relative, 'source_absolute_path': str(path), 'name': path.stem, 'namespace': '.'.join(folders), 'category': folders[0] if folders else 'Library',
            'library_group': group, 'project': parts[1] if group == 'User Library' and len(parts) > 2 else None,
            'kind': 'Interface' if 'Interfaces' in folders else 'Definition', 'summary': '', 'parameters': [], 'method_signature': None, 'operations': [],
            'parse_error': None, 'geometry_descriptor': None, 'qualified_name': '.'.join([*folders, path.stem]), 'details': False}


def _listed(root: Path):
    for path in sorted(contained_files(root, allow_file_links=True)):
        if is_document_file(path):   # documents are listed by the Documents workspace
            continue
        try:
            stat = path.stat()
        except OSError:
            stat = None
        yield path, stat


def library_shape(root: Path) -> list[dict[str, Any]]:
    """Every MT file, without parsing any. A file whose summary the index holds (and has not changed since) carries it; any other is listed by name
    with details False, and its summary comes from library_details when it is wanted."""
    root = root.resolve()
    rows = _index_rows(root)
    entries = []
    for path, stat in _listed(root):
        relative = path.relative_to(root).as_posix()
        row = rows.get(relative)
        if row is not None and stat is not None and row[0] == stat.st_mtime_ns and row[1] == stat.st_size:
            entries.append(dict(row[2]))
        else:
            entries.append(_shallow(root, path))
    return entries


def library_details(root: Path, relatives: list[str]) -> list[dict[str, Any]]:
    """The parsed summaries of the named files (and only those), kept in the index. This is where a file is first read."""
    root = root.resolve()
    rows = _index_rows(root)
    found, changed = [], False
    for relative in relatives:
        try:
            path = source_path(root, relative)
            stat = path.stat()
        except (ValueError, OSError):
            continue
        row = rows.get(relative)
        if row is not None and row[0] == stat.st_mtime_ns and row[1] == stat.st_size:
            found.append(dict(row[2]))
            continue
        entry = dict(_entry_cached(str(root), str(path), stat.st_mtime_ns, stat.st_size))
        entry['details'] = True
        with _INDEX_LOCK:
            rows[relative] = (stat.st_mtime_ns, stat.st_size, entry)
        changed = True
        found.append(dict(entry))
    if changed:
        _index_store().put_later(f'index|{root}', dict(rows))
    return found


def library_folder_details(root: Path, folder: str) -> list[dict[str, Any]]:
    """The summaries of the model files directly in one library folder (what the panel asks for when the folder is opened)."""
    root = root.resolve()
    base = (root / folder).resolve() if folder else root
    if not base.is_dir() or not base.is_relative_to(root):
        raise ValueError('That library folder was not found')
    names = sorted(path.relative_to(root).as_posix() for path in base.glob('*.mt') if not is_document_file(path))
    return library_details(root, names)


def library_projects(root: Path) -> list[str]:
    user = root.resolve() / 'User Library'
    return sorted(path.name for path in user.iterdir() if path.is_dir() and path.name not in ('old', *SCRATCH_FOLDERS)) if user.is_dir() else []


def library_modified(root: Path) -> dict[str, float]:
    """When each project was last changed (the newest model file in its folder, one level down), for listing the recent ones first."""
    user = root.resolve() / 'User Library'
    found = {}
    if user.is_dir():
        for folder in user.iterdir():
            if not folder.is_dir() or folder.name == 'old':
                continue
            newest = 0.0
            try:
                for path in folder.glob('*.mt'):
                    newest = max(newest, path.stat().st_mtime)
                newest = newest or folder.stat().st_mtime
            except OSError:
                pass
            found[folder.name] = newest
    return found


def _bring_to_front(path: str, name: str) -> None:
    """A window opened by a background process starts behind the others (Windows does not let it take the focus): find the file-browser window
    of that folder and raise it. The Alt key press is the usual way to be allowed to."""
    import ctypes
    import time
    user32 = ctypes.windll.user32
    found = []
    callback = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def look(handle, _):
        length = user32.GetWindowTextLengthW(handle)
        if length and user32.IsWindowVisible(handle):
            buffer = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(handle, buffer, length + 1)
            klass = ctypes.create_unicode_buffer(64)
            user32.GetClassNameW(handle, klass, 64)
            shown = buffer.value.removesuffix(' - File Explorer')      # the title is the folder's name, or its whole path, as the person has set it
            if klass.value == 'CabinetWClass' and shown in (name, path):
                found.append(handle)
        return True
    for _ in range(20):      # the window takes a moment to appear
        user32.EnumWindows(callback(look), 0)
        if found:
            break
        time.sleep(0.15)
    for handle in found[:1]:
        kernel32 = ctypes.windll.kernel32
        front = user32.GetForegroundWindow()
        front_thread = user32.GetWindowThreadProcessId(front, None)
        this_thread = kernel32.GetCurrentThreadId()
        user32.keybd_event(0x12, 0, 0, 0)          # Alt down and up: lets this process take the focus
        user32.keybd_event(0x12, 0, 2, 0)
        user32.AttachThreadInput(this_thread, front_thread, True)      # act as part of the window that has the focus
        user32.ShowWindow(handle, 9)               # restore if minimised
        user32.BringWindowToTop(handle)
        user32.SetForegroundWindow(handle)
        user32.SwitchToThisWindow(handle, True)
        user32.AttachThreadInput(this_thread, front_thread, False)


def reveal_folder(root: Path, section: str) -> dict:
    """Open the folder a library section lists, in the computer's file browser (the Studio runs on the same computer)."""
    import os
    import subprocess
    import sys
    folder = {'references': root.resolve()}.get(section, root.resolve() / 'User Library')
    if not folder.is_dir():
        raise ValueError('That folder does not exist')
    if sys.platform == 'win32':
        os.startfile(folder)      # noqa: S606 - a folder inside the library, chosen by the section name, not by the caller
        _bring_to_front(str(folder), folder.name)
    else:
        subprocess.Popen(['open' if sys.platform == 'darwin' else 'xdg-open', str(folder)])
    return {'opened': str(folder)}


SCRATCH_FOLDERS = ('_SpecBuild', '_StepBuild')   # where the Chat's builds try a part before it is saved


def clear_scratch(folder: Path) -> None:
    """Remove a scratch folder no build is using (no model left in it), with the results held for it: those kept it from going, so it
    came back in the library after every build (the user, 2026-12-12)."""
    if folder.name in SCRATCH_FOLDERS and folder.is_dir() and not any(folder.glob('*.mt')):
        shutil.rmtree(folder, ignore_errors=True)


def library_folders(root: Path) -> list[str]:
    root = root.resolve()
    user = root / 'User Library'
    if not user.is_dir():
        return []
    # Hidden folders (.mt-held: results held with a project, .git, editor folders) are not library folders, and are not walked.
    # A project's harness folder (agent runs, pictures sent to them, drawing readings) holds no models: it stood there as a tree of empty
    # folders, each counting 0 (the user, 2026-12-12). The builds' scratch folders are Studio's own, made again by the next build: not listed.
    found = []
    for folder, names, _files in os.walk(user):
        inside = Path(folder).parent == user
        names[:] = sorted(name for name in names if not name.startswith('.') and not (inside and name == 'harness')
                          and not (Path(folder) == user and name in SCRATCH_FOLDERS))
        for name in list(names):
            path = Path(folder) / name
            if not path.is_symlink() and not (hasattr(path, 'is_junction') and path.is_junction()) and path.resolve().is_relative_to(user):
                found.append(path.relative_to(root).as_posix())
            else:
                names.remove(name)
    return sorted(found)

def library_source(root: Path, relative: str) -> dict[str, Any]:
    root = root.resolve()
    path = source_path(root, relative)
    source = read_source(path)
    return {'entry': _entry(root, path, source), 'source': source, 'content_hash': hashlib.sha256(source.encode('utf-8')).hexdigest()}
