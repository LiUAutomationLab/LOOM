"""Disk cache of finished workspace replies, so opening a model again, even after a server restart, sends the saved reply.

A reply is the model built from its own files plus the catalog of every class in the library. Each entry carries two stamps:

- the model stamp: the Studio code, the library's data files (materials.json and other non-MT files) and the path, size and
  modified time of the model's MT dependencies: its own file, every class whose qualified name it mentions and every file
  declaring a contract (interface) name it mentions, followed through those files in turn; every MT file for a model with
  a Method<...> parameter, whose choices list the whole library (see dependencies());
- the library stamp: the code and every file in the library.

Both equal: the saved reply is sent as it is. Only the library stamp differs (a class the model does not use was saved,
added or removed): the saved model is kept and only its catalog is replaced with the current one, about a second instead of
a full build. The model stamp differs: a fresh build. Stamps are taken before the work, so a file changed meanwhile still
counts as a change next time. One file per model and request variant, overwritten on rebuild, so stale entries do not pile up.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import os
import re
from mtstudio.language.mt_descriptor import class_parts
import sys
import threading
from functools import lru_cache
from pathlib import Path

VERSION = 'workspace-reply-v2'
MAX_BYTES = 1_500_000_000          # whole cache folder; the oldest entries go first when it is fuller than this
_code_stamp = None
_lock = threading.Lock()


def code_fingerprint() -> str:
    """The Studio code and runtime; computed once per process (code changes need a restart anyway)."""
    global _code_stamp
    if _code_stamp is None:
        package = Path(__file__).resolve().parents[1]
        digest = hashlib.sha256(VERSION.encode())
        for path in sorted(package.rglob('*.py')):
            stat = path.stat()
            digest.update(f'{path.relative_to(package).as_posix()}|{stat.st_size}|{stat.st_mtime_ns}\n'.encode())
        digest.update(sys.version.encode())
        try:
            from importlib.metadata import version
            digest.update(version('cadquery-ocp').encode())
        except Exception:
            pass
        _code_stamp = digest.hexdigest()
    return _code_stamp


def library_files(root: Path) -> list[tuple[str, int, int]]:
    """(relative path, size, modified ns) of every file in the library, hidden folders aside, sorted: a few milliseconds (the stats come
    from the folder listing: path_scope.stat_walk)."""
    from mtstudio.language.path_scope import stat_walk
    root = str(root)
    start = len(root) + (0 if root.endswith(('/', os.sep)) else 1)
    rows = ((path[start:].replace(os.sep, '/'), stat) for path, stat in stat_walk(root, hidden_folders=False))
    return [(relative, stat.st_size, stat.st_mtime_ns) for relative, stat in rows if not _run_state(relative)]


_RUN_SUFFIXES = ('.tmp', '.activity.jsonl', '.told.jsonl', '.cancel')
_RUN_FOLDERS = ('/harness/runs/', '/harness/live/', '/harness/missions/', '/harness/automations-')


def _run_state(relative: str) -> bool:
    """A file the Studio writes as it runs, that no model reads: the automations clock (User Library/.automations-clock.json, written
    every few minutes), the agents' run records, temporary files. Counted in the stamp, each write made every saved reply look out of date,
    so a model whose build spanned a clock tick was built again on every reopen (a bicycle 4.5 s instead of 0.1 s; speed audit SPD-009).
    The same files studio_versions.EXCLUDE keeps out of a project's history, and any file whose name starts with a dot."""
    name = relative.rsplit('/', 1)[-1]
    return name.startswith('.') or name.endswith(_RUN_SUFFIXES) or any(folder in '/' + relative for folder in _RUN_FOLDERS)


def _digest(rows) -> str:
    digest = hashlib.sha256()
    for relative, size, modified in rows:
        digest.update(f'{relative}|{size}|{modified}\n'.encode())
    return digest.hexdigest()


def library_fingerprint(root: Path) -> str:
    """Path, size and modified time of every file in the library."""
    return _digest(library_files(root))


def qualified_name(relative: str) -> str:
    """The name a class is used by: its path without Standard/User Library and the .mt suffix, leading digits dropped
    from every part (the same rule as mt_descriptor.qualified_name)."""
    parts = relative[:-3].split('/') if relative.endswith('.mt') else relative.split('/')
    return '.'.join(class_parts(parts))


_DOTTED = re.compile(r'[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*')
_CONTRACT = re.compile(r'\binterface\s+([A-Za-z_]\w*)\s+contract\b')     # a declaration, not "interface" in a comment


@lru_cache(maxsize=4096)
def _terms(path: str, size: int, modified: int) -> tuple[frozenset, frozenset, bool]:
    """(contract names the file declares, every name and dotted name it mentions, whether it has a Method<...> type);
    keyed by size and time, so each file is read once."""
    try:
        with open(path, encoding='utf-8', errors='replace') as handle:
            text = handle.read()
    except OSError:
        return frozenset(), frozenset(), True
    mentioned = set()
    for token in _DOTTED.findall(text):
        mentioned.add(token)
        if '.' in token:
            mentioned.update(token.split('.'))
    return frozenset(_CONTRACT.findall(text)), frozenset(mentioned), 'Method<' in text


def dependencies(root: Path, relative: str, files=None) -> list[str]:
    """The MT files a model's build can read: the model and, followed through each file found, every class whose qualified
    name it mentions and every file declaring a contract name it mentions. Comments count too: mentioning a class more
    often than it is used only costs a rebuild now and then, missing one would send an out-of-date model. A model with a
    Method<...> parameter depends on every MT file. Checked against all project models: each builds the same from only
    these files as from the whole library (catalog aside)."""
    files = library_files(root) if files is None else files
    stats = {row[0]: row for row in files if row[0].endswith('.mt')}
    own = stats.get(relative)
    if own is None or _terms(os.path.join(root, relative), own[1], own[2])[2]:
        # a Method<...> parameter offers every class in the library whose call type fits (studio_configuration), so
        # the model's own controls, not just its catalog, follow every class there
        return sorted({relative, *stats})
    by_name: dict[str, list[str]] = {}
    for path, size, modified in stats.values():
        by_name.setdefault(qualified_name(path), []).append(path)
        for contract in _terms(os.path.join(root, path), size, modified)[0]:
            by_name.setdefault(contract, []).append(path)
    found, queue = {relative}, [relative]
    while queue:
        row = stats.get(queue.pop())
        if row is None:
            continue
        for token in _terms(os.path.join(root, row[0]), row[1], row[2])[1]:
            for path in by_name.get(token, ()):
                if path not in found:
                    found.add(path)
                    queue.append(path)
    return sorted(found)


def _swap_catalog(plain: bytes, catalog: dict) -> bytes | None:
    """The reply with its catalog replaced, or None when the saved reply cannot be patched safely (then it is rebuilt)."""
    value = json.loads(plain)
    if not isinstance(value, dict):
        return None
    if value.get('mt_transport') == 'shared-workspace-v1':
        from mtstudio.studio.studio_transport import lean_catalog, share
        body, refs = value.get('value'), value.get('refs')
        if not isinstance(body, dict) or 'catalog' not in body or not isinstance(refs, list):
            return None
        kept = [ref for ref in refs if ref[0][:1] != ['catalog']]
        if any(ref[1][:1] == ['catalog'] for ref in kept):
            return None                      # something outside the catalog shares a record inside it
        # trimmed as the transport trims every catalog it sends (the plain form below keeps the whole catalog for ordinary API clients)
        catalog = lean_catalog({**catalog, 'catalog_revision_id': body['catalog'].get('catalog_revision_id', 0)})
        body['catalog'], extra = share(catalog, ['catalog'])
        value['refs'] = kept + extra
    else:
        if 'catalog' not in value or not isinstance(value['catalog'], dict):
            return None
        value['catalog'] = {**catalog, 'catalog_revision_id': value['catalog'].get('catalog_revision_id', 0)}
    return json.dumps(value, allow_nan=False).encode('utf-8')


class WorkspaceCache:
    def __init__(self, library_root: Path, folder: Path | None = None):
        self.library_root = Path(library_root).resolve()
        # MT_WORKSPACE_CACHE_DIR moves the saved replies (the speed benchmark gives each run its own, so a run never finds what another left)
        self.folder = Path(folder) if folder else Path(os.environ['MT_WORKSPACE_CACHE_DIR']) if os.environ.get('MT_WORKSPACE_CACHE_DIR') else self.library_root.parent / '.mt-cache' / 'workspace'

    def stamp(self, relative: str) -> dict:
        """{'model': ..., 'library': ...} for this model, from the library as it is now (see the module notes)."""
        files = library_files(self.library_root)
        code = code_fingerprint()
        data = [row for row in files if not row[0].endswith('.mt')]
        needed = set(dependencies(self.library_root, relative, files))
        model = _digest([('code', 0, code), *data, *(row for row in files if row[0] in needed)])
        return {'model': model, 'library': hashlib.sha256((code + '|' + _digest(files)).encode()).hexdigest()}

    def _file(self, relative: str, variant: dict) -> Path:
        key = json.dumps([str(self.library_root), relative, variant], sort_keys=True)
        return self.folder / (hashlib.sha256(key.encode()).hexdigest()[:40] + '.reply')

    def _read(self, relative: str, variant: dict):
        path = self._file(relative, variant)
        try:
            with open(path, 'rb') as handle:
                header = json.loads(handle.readline())
                if header.get('path') != relative or header.get('variant') != variant:
                    return None
                body = handle.read()
        except (OSError, ValueError):
            return None
        if not isinstance(header.get('stamp'), dict) or len(body) != header.get('gzip_length'):
            return None
        return path, header, body

    def get(self, relative: str, variant: dict, refresh: bool = True) -> tuple[bytes, int] | None:
        """(gzip body, plain length) when the saved reply is current, after replacing its catalog when only classes the
        model does not use changed (unless refresh is False); None when it has to be built."""
        found = self.fetch(relative, variant, refresh)
        return found[1:3] if found else None

    def get_named(self, relative: str, variant: dict, refresh: bool = True) -> tuple[bytes, int, list | None] | None:
        """As get, with the fingerprints of the body's records (studio_delta.lists_of_body; None for a body saved without them), read
        from the same file as the body, so they always belong to it."""
        found = self.fetch(relative, variant, refresh)
        return found[1:4] if found else None

    def get_names(self, relative: str, variant: dict, refresh: bool = True) -> tuple[bytes, int, list | None, dict | None] | None:
        """As get_named, with the names of its solids' arrays (studio_delta.lists_of_body's `arrays`; None when saved without them)."""
        found = self.fetch(relative, variant, refresh)
        return found[1:] if found else None

    def fetch(self, relative: str, variant: dict, refresh: bool = True) -> tuple[str, bytes, int, list | None, dict | None] | None:
        """As get_named, with 'fresh' or 'refreshed' (its catalog was just replaced) first."""
        stamp = self.stamp(relative)
        entry = self._read(relative, variant)
        if entry is None:
            return None
        path, header, body = entry
        if header['stamp'].get('model') != stamp['model']:
            return None
        if header['stamp'].get('library') == stamp['library']:
            try:
                os.utime(path)          # recently used entries survive pruning longest
            except OSError:
                pass
            lists, arrays = header.get('delta_lists'), header.get('delta_arrays')
            if lists is not None and header.get('delta_naming') != _naming():
                # named by an older studio_delta (fewer lists): named again, so the first edit after opening leaves out all it can
                saved = self._save(relative, variant, gzip.decompress(body), header['stamp'])
                lists, arrays = saved[1:] if saved is not None else (lists, arrays)
            return 'fresh', body, header['plain_length'], lists, arrays
        if not refresh:
            return None
        from mtstudio.language.kg2_methods import compile_catalog
        try:
            plain = _swap_catalog(gzip.decompress(body), compile_catalog(self.library_root))
        except (OSError, ValueError, EOFError, KeyError, TypeError, IndexError):
            plain = None
        if plain is None:
            return None
        saved = self._save(relative, variant, plain, stamp)
        if saved is None:
            return 'refreshed', gzip.compress(plain, compresslevel=1), len(plain), None, None
        return 'refreshed', saved[0], len(plain), saved[1], saved[2]

    def put(self, relative: str, variant: dict, plain: bytes, stamp: dict) -> bytes | None:
        """Save a reply built under 'stamp' (taken before the build) and return its gzip body. Never raises: a cache that
        cannot be written is only slower."""
        saved = self._save(relative, variant, plain, stamp)
        return saved[0] if saved is not None else None

    def _save(self, relative: str, variant: dict, plain: bytes, stamp: dict) -> tuple[bytes, list | None] | None:
        """As put, returning (gzip body, the fingerprints of its records). A body in the shared transport is saved with the fingerprints
        (studio_delta.lists_of_body: about half a second for a bicycle, taken after its reply was sent), so a browser that opens the
        saved reply can be sent only what changed on its first edit."""
        try:
            lists, arrays = None, {}
            if variant.get('shared'):
                from mtstudio.studio.studio_delta import lists_of_body
                lists = lists_of_body(plain, arrays)
            body = gzip.compress(plain, compresslevel=6)
            header = json.dumps({'path': relative, 'variant': variant, 'stamp': stamp, 'plain_length': len(plain),
                                 'gzip_length': len(body),
                                 **({'delta_lists': lists, 'delta_arrays': arrays, 'delta_naming': _naming()} if lists else {})}).encode() + b'\n'
            self.folder.mkdir(parents=True, exist_ok=True)
            path = self._file(relative, variant)
            temporary = path.with_name(f'{path.name}.{os.getpid()}.{threading.get_ident()}.tmp')
            with open(temporary, 'wb') as handle:
                handle.write(header)
                handle.write(body)
            os.replace(temporary, path)
            self._prune()
            return body, lists, (arrays if lists else None)
        except OSError:
            return None

    def _prune(self) -> None:
        with _lock:
            entries = []
            for path in self.folder.glob('*.reply'):
                try:
                    stat = path.stat()
                except OSError:
                    continue
                entries.append((stat.st_mtime, stat.st_size, path))
            total = sum(size for _, size, _ in entries)
            for _, size, path in sorted(entries):
                if total <= MAX_BYTES:
                    break
                try:
                    path.unlink()
                    total -= size
                except OSError:
                    pass


_caches: dict[str, WorkspaceCache] = {}


def cache_for(library_root: Path) -> WorkspaceCache | None:
    """The cache for a library, or None when MT_WORKSPACE_CACHE=0 turns it off."""
    if os.environ.get('MT_WORKSPACE_CACHE', '1') == '0':
        return None
    key = str(Path(library_root).resolve())
    with _lock:
        if key not in _caches:
            _caches[key] = WorkspaceCache(Path(key))
        return _caches[key]


def _naming():
    """How studio_delta names a body's records now (studio_delta.NAMING): names saved another way are worked out again (fetch)."""
    from mtstudio.studio.studio_delta import NAMING
    return NAMING
