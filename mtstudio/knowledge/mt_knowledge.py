"""Rebuildable SQLite library indexes and project-isolated graph queries."""
from __future__ import annotations

import hashlib
import os
import re
import sqlite3
import threading
import time
from collections import OrderedDict
from contextlib import closing, contextmanager
from functools import lru_cache
from pathlib import Path

from mtstudio.documents.role import is_document_file

from mtstudio.language.kg2_methods import parse_mt, compile_catalog, _cached_mt, _fresh
from mtstudio.language.mt_descriptor import qualified_name
from mtstudio.language.mt_index_extract import extract, expression, reference_paths, scalar
from mtstudio.language.mt_source_document import content_hash, read_source, mask
from mtstudio.language.path_scope import contained_files
from mtstudio.studio.studio_database import database_path
from mtstudio.studio.studio_library import library_projects, source_path
from mtstudio.language.path_scope import CACHE_FOLDERS, mt_files

INDEX_VERSION = 'mt-knowledge-v22-revision-per-class'
COMPACT_FREE_BYTES = 256 * 1024 * 1024   # free pages past this, and past half the file, are given back to the disk after a sync
SEED_PROJECTS = {'Table'}   # on for the Chat from the start: the project the first steps use
DEMONSTRATION_PROJECTS = {'SaddleRoof'}
EXECUTABLE = {'pointXYZ', 'pointOffset', 'lineEndpoint', 'lineBetweenPoints',
              'angleNormalLine', 'planeThroughPointNormal', 'groupGeometry',
              'scaleLength', 'mtCompute'}


_FILE_HASHES: dict = {}     # path text -> (modified ns, size, content_hash of its text)
_FILE_HASHES_KEPT = 20000
SETTLED_NS = 2_000_000_000  # a file saved within this long may be saved again with the same time and size: its hash is not kept


def file_hash(path) -> str:
    """content_hash(read_source(path)), kept by the file's modified time and size: each Chat question hashed every library file's text
    twice (graph and source_set_hash; 1 s of a 2.5 s request; speed audit SPD-014)."""
    import os
    key = os.fspath(path)
    try:
        stat = os.stat(key)
    except OSError:
        return content_hash(read_source(path))
    kept = _FILE_HASHES.get(key)
    if kept is not None and kept[0] == stat.st_mtime_ns and kept[1] == stat.st_size:
        return kept[2]
    digest = content_hash(read_source(path))
    if time.time_ns() - stat.st_mtime_ns > SETTLED_NS:
        if len(_FILE_HASHES) >= _FILE_HASHES_KEPT:
            _FILE_HASHES.clear()
        _FILE_HASHES[key] = (stat.st_mtime_ns, stat.st_size, digest)
    return digest


def identity(*parts):
    return hashlib.sha256('\0'.join(map(str, parts)).encode()).hexdigest()


SCHEMA = '''
CREATE TABLE IF NOT EXISTS mt_class (
 project_id TEXT NOT NULL, class_id TEXT NOT NULL, qualified_name TEXT NOT NULL,
 display_name TEXT NOT NULL, domain TEXT, source_path TEXT NOT NULL,
 current_revision_id TEXT, active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
 PRIMARY KEY(project_id,class_id), UNIQUE(project_id,qualified_name)
);
CREATE TABLE IF NOT EXISTS mt_revision (
 project_id TEXT NOT NULL, revision_id TEXT NOT NULL, class_id TEXT NOT NULL,
 source_hash TEXT NOT NULL, source_text TEXT NOT NULL, source_path TEXT NOT NULL,
 source_set_hash TEXT NOT NULL, revision_kind TEXT NOT NULL DEFAULT 'Saved',
 indexer_version TEXT NOT NULL, index_status TEXT NOT NULL,
 diagnostic_text TEXT, summary TEXT, indexed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(project_id,revision_id),
 FOREIGN KEY(project_id,class_id) REFERENCES mt_class(project_id,class_id)
);
CREATE TABLE IF NOT EXISTS mt_element (
 project_id TEXT NOT NULL, revision_id TEXT NOT NULL, element_id TEXT NOT NULL,
 symbol_path TEXT NOT NULL, parent_element_id TEXT, kind TEXT NOT NULL,
 display_name TEXT NOT NULL, section TEXT, mt_type TEXT,
 value_number REAL, value_text TEXT, unit TEXT, minimum REAL, maximum REAL,
 direction TEXT, cardinality_min INTEGER, cardinality_max INTEGER,
 unbounded INTEGER NOT NULL DEFAULT 0, optional INTEGER NOT NULL DEFAULT 0,
 construction_name TEXT, definition_scope TEXT, definition_hash TEXT,
 operation_name TEXT, execution_support TEXT,
 expression_text TEXT, geometry_origin TEXT, resolution_state TEXT,
 source_text TEXT, origin TEXT NOT NULL,
 PRIMARY KEY(project_id,revision_id,element_id), UNIQUE(project_id,revision_id,symbol_path),
 FOREIGN KEY(project_id,revision_id) REFERENCES mt_revision(project_id,revision_id),
 FOREIGN KEY(project_id,revision_id,parent_element_id) REFERENCES mt_element(project_id,revision_id,element_id)
);
CREATE TABLE IF NOT EXISTS mt_binding (
 project_id TEXT NOT NULL, revision_id TEXT NOT NULL, binding_id TEXT NOT NULL,
 parent_binding_id TEXT, source_element_id TEXT, target_element_id TEXT NOT NULL,
 source_path TEXT, target_slot TEXT NOT NULL, kind TEXT NOT NULL,
 position INTEGER NOT NULL DEFAULT 0, expression_text TEXT NOT NULL,
 value_number REAL, value_text TEXT, unit TEXT,
 resolution_status TEXT NOT NULL, display_text TEXT NOT NULL,
 PRIMARY KEY(project_id,revision_id,binding_id),
 FOREIGN KEY(project_id,revision_id) REFERENCES mt_revision(project_id,revision_id),
 FOREIGN KEY(project_id,revision_id,source_element_id) REFERENCES mt_element(project_id,revision_id,element_id),
 FOREIGN KEY(project_id,revision_id,target_element_id) REFERENCES mt_element(project_id,revision_id,element_id),
 FOREIGN KEY(project_id,revision_id,parent_binding_id) REFERENCES mt_binding(project_id,revision_id,binding_id)
);
CREATE INDEX IF NOT EXISTS elements_kind_type ON mt_element(project_id,revision_id,kind,mt_type);
CREATE INDEX IF NOT EXISTS binding_sources ON mt_binding(project_id,revision_id,source_element_id);
CREATE INDEX IF NOT EXISTS binding_targets ON mt_binding(project_id,revision_id,target_element_id,target_slot);
CREATE INDEX IF NOT EXISTS revisions_class ON mt_revision(project_id,class_id,revision_kind);
'''


class KnowledgeIndex:
    def __init__(self, root, storage=None):
        self.root = Path(root).resolve()
        self.storage = Path(storage or self.root.parent / 'output' / 'knowledge').resolve()
        self.standard_db = database_path(self.storage, 'standard')
        self.user_db = database_path(self.storage, 'user')
        self.lock = threading.RLock()

    @contextmanager
    def db(self, user=False, timeout=30):
        self.storage.mkdir(parents=True, exist_ok=True)
        path = self.user_db if user else self.standard_db
        fresh_file = not Path(path).is_file()
        con = sqlite3.connect(path, timeout=timeout)
        con.row_factory = sqlite3.Row
        con.execute('PRAGMA foreign_keys=ON')
        try:
            ready = getattr(self, '_schema_ready', None)
            if ready is None:
                ready = self._schema_ready = set()
            if fresh_file or str(path) not in ready:   # the schema once per file and process, not on every read (speed audit SPD-016)
                con.executescript(SCHEMA)
                ready.add(str(path))
            if user and (fresh_file or 'project:' + str(path) not in ready):
                con.execute('''CREATE TABLE IF NOT EXISTS project (
                    project_id TEXT PRIMARY KEY, display_name TEXT NOT NULL,
                    root_path TEXT NOT NULL, enabled INTEGER NOT NULL CHECK(enabled IN (0,1)),
                    origin TEXT NOT NULL, registered_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)''')
                ready.add('project:' + str(path))
            yield con
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()

    def initialized(self):
        """Whether the user index has been set up once (the first initialize leaves the projects that exist then out). A read: a long scan
        writing the index does not block it. None when it cannot be told."""
        if not Path(self.user_db).is_file():
            return False
        try:
            with closing(sqlite3.connect(Path(self.user_db).resolve().as_uri() + '?mode=ro', uri=True, timeout=5)) as con:
                return con.execute('PRAGMA user_version').fetchone()[0] > 0
        except sqlite3.Error:
            return None

    def initialize(self, timeout=30):
        """Persist the initial exclusion list, then opt in subsequently added folders. `timeout`: how long to wait for another writer (a
        scan in this process or another) before giving up with sqlite3.OperationalError 'database is locked'.
        Every chat read calls this; when the project folders are the ones it last settled, there is nothing to write, so it returns at once
        without the lock a running scan holds (speed audit SPD-016)."""
        from mtstudio.studio.studio_library import library_projects
        user_library = self.root / 'User Library'
        folders = (tuple(library_projects(self.root)), (user_library / 'old').is_dir() and tuple(sorted(p.name for p in (user_library / 'old').iterdir())))
        if getattr(self, '_initialized_for', None) == folders and Path(self.user_db).is_file():
            return
        with _held(self.lock, timeout), self.db(True, timeout) as con:
            for row in con.execute('SELECT project_id FROM project').fetchall():
                name=row['project_id']
                if name=='old' or not (self.root/'User Library'/name).is_dir():
                    origin='archived' if name=='old' or (self.root/'User Library/old'/name).is_dir() else 'missing'
                    con.execute('UPDATE project SET enabled=0,origin=? WHERE project_id=?',(origin,name))
                    con.execute('UPDATE mt_class SET active=0 WHERE project_id=?',(name,))
            initial = con.execute('PRAGMA user_version').fetchone()[0] == 0
            for name in library_projects(self.root):
                folder = self.root / 'User Library' / name
                if folder.is_symlink() or not folder.resolve().is_relative_to(self.root / 'User Library'):
                    continue
                benchmark=name in SEED_PROJECTS or bool(re.fullmatch(r'B[1-9]\d*(?:[A-Z_]\w*)?',name))
                demonstration = name in DEMONSTRATION_PROJECTS
                enabled = int(name!='standard' and (benchmark or demonstration or not initial))
                con.execute('INSERT OR IGNORE INTO project(project_id,display_name,root_path,enabled,origin) VALUES(?,?,?,?,?)',
                            (name, name, f'User Library/{name}', enabled, 'seed' if enabled and initial else 'new' if enabled else 'excluded-at-initialization'))
                if benchmark or demonstration:
                    con.execute('UPDATE project SET enabled=1,origin=? WHERE project_id=?',
                                ('demonstration' if demonstration else 'benchmark', name))
            con.execute('PRAGMA user_version=1')
        self._initialized_for = folders

    def set_project_enabled(self, name, enabled, timeout=30):
        """The person turns the assistant on or off for a project: a project in the library when the index was first built stayed out
        for good (origin 'excluded-at-initialization'), and its Chat had no way in. Its rows are built at the next sync once on, and
        dropped (_drop_excluded) once off."""
        if name in {'standard', 'old'} or not re.fullmatch(r'[A-Za-z_]\w*', name or '') or not (self.root / 'User Library' / name).is_dir():
            raise ValueError('Choose a project in the User Library')
        self.initialize(timeout)
        with _held(self.lock, timeout), self.db(True, timeout) as con:
            con.execute('INSERT OR IGNORE INTO project(project_id,display_name,root_path,enabled,origin) VALUES(?,?,?,0,?)',
                        (name, name, f'User Library/{name}', 'new'))
            con.execute('UPDATE project SET enabled=?,origin=? WHERE project_id=?', (int(bool(enabled)), 'person' if enabled else 'excluded-by-person', name))

    def register_project(self, name, timeout=30):
        if name in {'standard','old'} or not re.fullmatch(r'[A-Za-z_]\w*', name or ''):
            raise ValueError('Invalid project identifier')
        self.initialize(timeout)
        with _held(self.lock, timeout), self.db(True, timeout) as con:
            row = con.execute('SELECT enabled,origin FROM project WHERE project_id=?', (name,)).fetchone()
            if row is not None and not row['enabled']:
                if row['origin'] != 'missing':   # archived, or left out when the index was first built: that choice stands
                    raise ValueError('Existing project is excluded from knowledge indexing')
                # its folder was deleted and the project is being created again under the same name: a fresh start
                con.execute('UPDATE project SET enabled=1,origin=? WHERE project_id=?', ('created', name))
            con.execute('INSERT OR IGNORE INTO project(project_id,display_name,root_path,enabled,origin) VALUES(?,?,?,1,?)',
                        (name, name, f'User Library/{name}', 'created'))

    def projects(self):
        self.initialize()
        with self.db(True) as con:
            return [dict(row) for row in con.execute("SELECT * FROM project WHERE origin NOT IN ('archived','missing') ORDER BY project_id")]

    def require_project(self, name):
        self.initialize()
        with self.db(True) as con:
            row = con.execute('SELECT * FROM project WHERE project_id=? AND enabled=1', (name,)).fetchone()
        if row is None:
            raise ValueError('Project is not enabled for knowledge queries')
        folder = self.root / row['root_path']
        if not folder.is_dir() or folder.is_symlink() or not folder.resolve().is_relative_to(self.root / 'User Library'):
            raise ValueError('Project folder is missing or linked outside the library')
        return dict(row)

    ALLOWED_SECONDS = 1.0   # one Chat request asked four times, each a walk of the whole library: 0.57 of its 0.95 s (speed audit, 2026-12-11)

    def allowed_paths(self, project, fresh: bool = False):
        """The MT files a project may use: its own and the Standard Library's. Kept for ALLOWED_SECONDS, so one request walks the library once;
        `fresh` walks again (a path just made, not in the kept list)."""
        row = self.require_project(project)
        kept = getattr(self, '_allowed_kept', None)
        if kept is None:
            kept = self._allowed_kept = {}
        now = time.monotonic()
        held = kept.get(project)
        if not fresh and held and now - held[0] < self.ALLOWED_SECONDS:
            return set(held[1])
        folders = [self.root / 'Standard Library', self.root / row['root_path']]
        # a folder that is itself a link, or really lives outside the library, contributes nothing; each file must really live inside its folder
        from mtstudio.language.path_scope import contained_relatives
        found = {relative for folder in folders
                 if not folder.is_symlink() and folder.resolve().is_relative_to(self.root)
                 for relative in contained_relatives(folder.resolve(), self.root)}
        kept[project] = (now, frozenset(found))
        return found

    def has_path(self, project, path) -> bool:
        """Whether a project may use this MT file: from the kept list, or a fresh walk when it is not there (a file made a moment ago)."""
        return path in self.allowed_paths(project) or path in self.allowed_paths(project, fresh=True)

    def scoped_catalog(self, project, overrides=None):
        allowed = self.allowed_paths(project)
        definitions = {('standard' if p.startswith('Standard Library/') else project, qualified_name(self.root, self.root / p)):
                       (self.root / p, content_hash((overrides or {}).get(p, read_source(self.root / p)))) for p in allowed}
        definitions = self.definition_dependencies(definitions, overrides)
        return compile_catalog(self.root, source_overrides=overrides,
                               allowed_paths={p.relative_to(self.root).as_posix() for p, _ in definitions.values()})

    def user_classes(self):
        """{qualified name: (project, path)} of every User Library class: where a called class of another project lives."""
        available = {}
        for project in library_projects(self.root):
            folder = self.root / 'User Library' / project
            if folder.is_symlink() or not folder.resolve().is_relative_to(self.root / 'User Library'):
                continue
            for path in contained_files(folder):
                available[qualified_name(self.root, path)] = (project, path)
        return available

    def definition_dependencies(self, definitions, overrides=None, available=None):
        """Resolve explicit MT calls without enrolling another project's sources.

        Only the referenced definition and its transitive dependencies enter the
        catalogue/metadata set. Query entry paths remain project-scoped. The
        visualization path remains read-only and never initializes an index.
        `available`: user_classes(), when the caller resolves several scopes at once (a sync: listed once, not once per project).
        """
        from mtstudio.language.mt_types import split_type
        result = dict(definitions)
        known = {name for _, name in result}
        available = self.user_classes() if available is None else available
        pending = list(result.values())
        while pending:
            path, _ = pending.pop()
            relative = path.relative_to(self.root).as_posix()
            if overrides and relative in overrides:   # an unsaved text: read it as it is
                try:
                    source = overrides[relative]
                    elements, _, _ = extract(source, parse_mt(path, self.root, source=source))
                except (ValueError, IndexError):
                    continue  # The ordinary indexer reports malformed definitions.
                names = [element['construction_name'] for element in elements if element.get('construction_name')]
            else:
                names = _construction_names(self.root, path)
                if names is None:
                    continue  # The ordinary indexer reports malformed definitions.
            for name in names:
                name = split_type(name)[0]
                if name in known or name not in available:
                    continue
                scope, dependency = available[name]
                text = (overrides or {}).get(dependency.relative_to(self.root).as_posix(), read_source(dependency))
                value = (dependency, content_hash(text))
                result[scope, name] = value
                known.add(name)
                pending.append(value)
        return result

    def library_fingerprint(self) -> int:
        """Every MT file of the Standard and User Library by name, time and size: stat only, about 20 ms for 1,200 files."""
        rows = []
        for top in ('Standard Library', 'User Library'):
            for folder, subfolders, files in os.walk(self.root / top):
                subfolders[:] = [name for name in subfolders if name not in CACHE_FOLDERS]   # held results: thousands of files, no .mt (SPD-017)
                rows.extend((folder, name, *(lambda st: (st.st_mtime_ns, st.st_size))(os.stat(os.path.join(folder, name))))
                            for name in files if name.endswith('.mt'))
        return hash(tuple(sorted(rows)))

    def sync(self, project=None):
        self.initialize()
        if project is not None: self.require_project(project)
        with self.lock:
            enabled = [p['project_id'] for p in self.projects() if p['enabled'] and (project is None or p['project_id'] == project)]
            # nothing changed since this project's last sync (no MT file added, removed, saved): its index is current. Each Chat request
            # synced again, reading and hashing every file: 0.6 of its 0.8 s (speed audit, 2026-12-11)
            try:
                mark = (self.library_fingerprint(), tuple(enabled), INDEX_VERSION)
            except OSError:
                mark = None
            done = getattr(self, '_synced', None)
            if done is None:
                done = self._synced = {}
            if mark is not None and project in done and done[project][0] == mark:
                return done[project][1]
            groups = [('standard', self.root / 'Standard Library'), *[(p, self.root / 'User Library' / p) for p in enabled]]
            definitions = {}
            for scope, folder in groups:
                if folder.is_symlink() or not folder.resolve().is_relative_to(self.root):continue
                for path in sorted(mt_files(folder)):
                    if path.is_symlink() or not path.resolve().is_relative_to(folder.resolve()) or is_document_file(path): continue
                    definitions[(scope, qualified_name(self.root, path))] = (path, content_hash(read_source(path)))
            counts, pruned = {}, 0
            available = self.user_classes()
            for scope, folder in groups:
                scoped_definitions = self.definition_dependencies({key: value for key, value in definitions.items()
                    if key[0] in {'standard', scope}}, available=available)
                dependencies = self.dependency_hashes(scoped_definitions)
                with self.db(scope != 'standard') as con:
                    con.execute('UPDATE mt_class SET active=0 WHERE project_id=?', (scope,))
                    indexed = 0
                    # the same for every class of the scope: worked out once, not once per class (1.5M generator steps per sync, 2026-12-07)
                    source_set_hash = identity(*sorted(s + ':' + n + ':' + value[1] for (s,n),value in scoped_definitions.items()))
                    for (definition_scope, name), (path, source_hash) in definitions.items():
                        if definition_scope != scope: continue
                        class_id = identity(scope, name)
                        # a class's index rows read its own text and the classes it calls, nothing else: an edit elsewhere in the library keeps
                        # its revision (it once named the whole library, so one edit re-indexed every class and kept the old copies: 6.7 GB)
                        revision_id = identity(class_id, source_hash, dependencies[definition_scope, name], INDEX_VERSION)
                        rel = path.relative_to(self.root).as_posix()
                        con.execute('''INSERT INTO mt_class(project_id,class_id,qualified_name,display_name,domain,source_path,active)
                            VALUES(?,?,?,?,?,?,1) ON CONFLICT(project_id,class_id) DO UPDATE SET active=1,source_path=excluded.source_path''',
                            (scope, class_id, name, path.stem, name.split('.')[0], rel))
                        kept = con.execute('SELECT index_status FROM mt_revision WHERE project_id=? AND revision_id=?', (scope, revision_id)).fetchone()
                        retried = self.__dict__.setdefault('_retried', set())
                        if kept is not None and kept[0] != 'Complete' and (scope, revision_id) not in retried:
                            # read again once per start: a class can fail on what is outside its text (a kernel contract it calls, changed in
                            # Python), and its revision stood Partial for good after the contract was put right (FlexSolid, SubDSolid, 2026-12-19)
                            retried.add((scope, revision_id))
                            con.execute('UPDATE mt_class SET current_revision_id=NULL WHERE project_id=? AND current_revision_id=?', (scope, revision_id))
                            for table in ('mt_binding', 'mt_element', 'mt_revision'):
                                con.execute(f'DELETE FROM {table} WHERE project_id=? AND revision_id=?', (scope, revision_id))
                            kept = None
                        if kept is None:
                            source = read_source(path)
                            if content_hash(source) != source_hash: raise ValueError('Library changed during indexing; retry')
                            self._index_revision(con, scope, class_id, revision_id, rel, source, scoped_definitions, source_set_hash)
                        else:   # the library snapshot the revision now stands for (the reuse tools compare it with the live one)
                            con.execute('UPDATE mt_revision SET source_set_hash=? WHERE project_id=? AND revision_id=? AND source_set_hash<>?',
                                        (source_set_hash, scope, revision_id, source_set_hash))
                        con.execute('UPDATE mt_class SET current_revision_id=? WHERE project_id=? AND class_id=?', (revision_id, scope, class_id))
                        indexed += 1
                    counts[scope] = indexed
                    # every saved revision no active class points at (an old one, or a deleted file's): found on each sync, so an
                    # interrupted one leaves nothing for good
                    stale = [row[0] for row in con.execute('''SELECT r.revision_id FROM mt_revision r LEFT JOIN mt_class c
                        ON c.project_id=r.project_id AND c.current_revision_id=r.revision_id AND c.active=1
                        WHERE r.project_id=? AND r.revision_kind='Saved' AND c.class_id IS NULL''', (scope,))]
                pruned += self._delete_revisions(scope != 'standard', scope, stale)
            pruned += self._drop_excluded()
            if pruned:
                self.compact()
            result = {'classes': counts, 'standard_db': str(self.standard_db), 'user_db': str(self.user_db), 'indexer_version': INDEX_VERSION,
                      'pruned': pruned}
            if mark is not None:
                done[project] = (mark, result)
            return result

    def dependency_hashes(self, definitions):
        """For each class of `definitions` ({(scope, name): (path, source hash)}), one hash of everything its index rows read from other classes:
        the text of each class it calls, directly or through those, by name (a name two scopes define, or none, is part of it too)."""
        from mtstudio.language.mt_types import split_type
        hashes, calls = {}, {}
        for (scope, name), (path, source_hash) in definitions.items():
            hashes.setdefault(name, []).append(source_hash)
            calls[scope, name] = {split_type(called)[0] for called in (_construction_names(self.root, path) or ())}
        by_name = {}
        for key in definitions:
            by_name.setdefault(key[1], []).append(key)
        result = {}
        for key in definitions:
            seen, pending = set(), list(calls[key])
            while pending:
                name = pending.pop()
                if name in seen:
                    continue
                seen.add(name)
                for other in by_name.get(name, ()):
                    pending.extend(calls[other] - seen)
            result[key] = identity(*sorted(f'{name}:{",".join(sorted(hashes.get(name, [])))}' for name in seen))
        return result

    def _drop_excluded(self):
        """The index rows of projects that are not indexed any more (left out, archived or deleted): never read, since queries need an
        enabled project, and re-indexed if one is enabled again. The project row stays, so the choice to leave it out stands."""
        dropped = 0
        with self.db(True) as con:
            gone = {}
            for project_id, revision_id in con.execute('''SELECT r.project_id, r.revision_id FROM mt_revision r
                    JOIN project p ON p.project_id=r.project_id WHERE p.enabled=0'''):
                gone.setdefault(project_id, []).append(revision_id)
        for project_id, revisions in gone.items():
            if revisions:
                dropped += self._delete_revisions(True, project_id, revisions)
                with self.lock, closing(sqlite3.connect(self.user_db, timeout=60)) as con:
                    con.execute('DELETE FROM mt_class WHERE project_id=?', (project_id,))
                    con.commit()
        return dropped

    def _delete_revisions(self, user, scope, revision_ids):
        """Delete these revisions with their elements and bindings: only a class's current revision (and its newest draft) is ever read.
        Whole revisions go at once with the foreign-key checks off: a revision's rows point only at rows of the same revision, so nothing
        is left dangling. With the checks on, each deleted row looked for children through the parent columns, which have no index:
        a scan of the whole table per row (over 20 minutes on the 6.7 GB index, 2026-12-07)."""
        if not revision_ids:
            return 0
        with self.lock, closing(sqlite3.connect(self.user_db if user else self.standard_db, timeout=60)) as con:
            con.execute('PRAGMA foreign_keys=OFF')
            con.execute('CREATE TEMP TABLE gone(revision_id TEXT PRIMARY KEY)')
            con.executemany('INSERT OR IGNORE INTO gone VALUES(?)', [(revision_id,) for revision_id in revision_ids])
            for table in ('mt_binding', 'mt_element', 'mt_revision'):
                con.execute(f'DELETE FROM {table} WHERE project_id=? AND revision_id IN (SELECT revision_id FROM gone)', (scope,))
            con.commit()
        return len(revision_ids)

    def compact(self, threshold=None):
        """Give pruned space back to the disk: VACUUM a database whose free pages pass `threshold` bytes and half its size. Once, after
        the first sync that prunes a grown index (6.7 GB to about 0.2 GB on the 3031 library); a few seconds to a minute."""
        threshold = COMPACT_FREE_BYTES if threshold is None else threshold
        done = []
        with self.lock:
            for path in (self.standard_db, self.user_db):
                if not Path(path).is_file():
                    continue
                with closing(sqlite3.connect(path, timeout=60)) as con:
                    page, pages, free = (con.execute(f'PRAGMA {name}').fetchone()[0] for name in ('page_size', 'page_count', 'freelist_count'))
                    if free * page > threshold and free * 2 > pages:
                        con.execute('VACUUM')
                        done.append(Path(path).name)
        return done

    def _index_revision(self, con, scope, class_id, revision_id, relative, source, definitions, source_set_hash, revision_kind='Saved'):
        diagnostics = []
        try:
            record = parse_mt(self.root / relative, self.root, source=source)
            elements, bindings, diagnostics = extract(source, record)
        except (ValueError, IndexError) as exc:
            record = {'summary': ''}; elements = []; bindings = []; diagnostics = [str(exc)]
        con.execute('INSERT INTO mt_revision(project_id,revision_id,class_id,source_hash,source_text,source_path,source_set_hash,revision_kind,indexer_version,index_status,diagnostic_text,summary) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
                    (scope, revision_id, class_id, content_hash(source), source, relative, source_set_hash, revision_kind, INDEX_VERSION, 'Partial' if diagnostics else 'Complete', '\n'.join(diagnostics), record.get('summary', '')))
        paths = {row['symbol_path']: identity(revision_id, row['symbol_path']) for row in elements}
        root=next((e for e in elements if e['symbol_path']=='@class'),None)
        if root and root['operation_name']=='angleNormalLine':
            runtime={'symbol_path':'@runtime.lineEndpoint','kind':'ExecutionRequirement','parent_path':'@class',
                     'display_name':'Register a LineEndpoint instance before evaluating the produced line',
                     'section':'runtime','mt_type':None,'expression_text':'LineEndpoint.input.line = this.output.line',
                     'source_text':'point_line_evaluator.py: line_endpoints lookup in line()',
                     'origin':'RuntimeDerived','unbounded':0,'optional':0}
            elements.append(runtime);paths[runtime['symbol_path']]=identity(revision_id,runtime['symbol_path'])
        for row in elements:
            construction = row.get('construction_name')
            if construction:
                from mtstudio.language.mt_types import split_type
                construction = split_type(construction)[0]
                candidates = [(s, value) for (s, n), value in definitions.items() if n == construction]
                if len(candidates) == 1:
                    s, (definition_path, h) = candidates[0]; row.update(definition_scope=s, definition_hash=h)
                    definition=_definition(self.root, definition_path)   # read only: the same few classes are used by many modules
                    if not row.get('mt_type') and definition.get('method_signature'):
                        row['mt_type']=definition['method_signature']['output']['type']
                else:
                    diagnostics.append('Unavailable scoped class: ' + construction)
            operation = row.get('operation_name')
            from mtstudio.language.mt_runtime_support import runtime_support
            support = {'backend_required': 'BackendRequired', 'composition': 'Composite', 'supported': 'Supported',
                       'partial': 'Partial', 'definition_only': 'DefinitionOnly'}[runtime_support(operation)['status']] if operation else None
            columns = ['symbol_path', 'kind', 'display_name', 'section', 'mt_type', 'value_number', 'value_text', 'unit', 'minimum', 'maximum',
                       'direction', 'cardinality_min', 'cardinality_max', 'unbounded', 'optional', 'construction_name', 'definition_scope', 'definition_hash',
                       'operation_name', 'expression_text', 'geometry_origin', 'resolution_state', 'source_text', 'origin']
            values = [row.get(k) for k in columns]
            con.execute('INSERT INTO mt_element(project_id,revision_id,element_id,parent_element_id,execution_support,' + ','.join(columns) + ') VALUES(' + ','.join('?' for _ in range(len(columns)+5)) + ')',
                        [scope, revision_id, paths[row['symbol_path']], paths.get(row.get('parent_path')), support, *values])
        from mtstudio.language.mt_words import path_id
        def resolve(ref, owner=None):
            ref = path_id(ref.replace('geometryObjects.', 'geometry.', 1))      # the records have the ids of before the rename (mt_words)
            choices = [ref] if ref.startswith(('geometry.', 'collections.', 'components.', 'expressions.', 'algorithm.', 'declarations.', 'contract.', 'configuration.', 'engineering.', '@')) else ['configuration.'+ref, 'components.'+ref, 'expressions.'+ref, 'algorithm.'+ref, 'collections.'+ref, 'geometry.'+ref, 'engineering.'+ref, 'geometry.output.'+ref, ref]
            if ref.startswith('inputs.'): choices.insert(0,'methodSignature.'+ref.removeprefix('inputs.'))
            model_scope=owner and owner.startswith(('components.','expressions.'))
            if model_scope and not ref.startswith(('inputs.','configuration.','components.','expressions.','declarations.','contract.')):
                choices=['components.'+ref,'expressions.'+ref,*choices]
            if owner and owner.startswith('algorithm.') and not ref.startswith(('inputs.','configuration.','algorithm.')):
                prefix=owner.rsplit('.',1)[0];local=[]
                while prefix.startswith('algorithm'):
                    head=prefix+'.'+re.split(r'[.\[]',ref,1)[0]
                    if head in paths:local.append(prefix+'.'+ref)
                    if '.' not in prefix:break
                    prefix=prefix.rsplit('.',1)[0]
                choices=local+choices
            elif owner and not model_scope and not ref.startswith(('geometry.', 'collections.', 'components.', 'expressions.', 'algorithm.', 'configuration.', 'engineering.', '@')):
                choices.insert(0, owner + '.' + ref)
            for candidate in choices:
                matches = [key for key in paths if candidate == key or candidate.startswith(key + '.') or candidate.startswith(key + '[')]
                if matches:
                    key = max(matches, key=len)
                    return paths[key], candidate[len(key):].lstrip('.') or None
            return None, ref
        for i, row in enumerate(bindings):
            target, target_field = resolve(row['target_path'])
            if target is None:
                diagnostics.append('Unresolved binding target: ' + row['target_path']); continue
            slot = '.'.join(filter(None, [target_field, row['target_slot']]))
            rhs = row['rhs']; node = expression(rhs)
            refs = reference_paths(rhs)
            # Simple local output/parameter references do not contain dots.
            if node and node['kind'] == 'ref': refs = ['.'.join(node['path'])]
            refs += [name for name in re.findall(r'\b[A-Za-z_]\w*\b', mask(rhs)) if any(scope+'.'+name in paths for scope in ['configuration','expressions','components','algorithm'])]
            refs = list(dict.fromkeys(refs))
            items = node['items'] if node and node['kind'] == 'list' and row['kind'] == 'Membership' else None
            expressions = [(j, item, '.'.join(item['path'])) for j,item in enumerate(items) if item['kind']=='ref'] if items is not None else [(row['position'], node, rhs)]
            for position, item, value in expressions:
                direct = item and item['kind']=='ref'
                source, field = resolve('.'.join(item['path']), row['target_path']) if direct else (None, None)
                number, text, unit = scalar(value)
                key = identity(revision_id, 'binding', i, position)
                status = 'Resolved' if source else 'Literal' if item and item['kind'] in {'number','string'} else 'Expression'
                if direct and source is None: status = 'Unresolved'
                self._binding(con, scope, revision_id, key, None, source, target, field, slot, row['kind'], position, value, number, text, unit, status)
                if not direct and items is None:
                    for j, ref in enumerate(refs):
                        dependency, member = resolve(ref, row['target_path'])
                        if dependency is not None:
                            self._binding(con, scope, revision_id, identity(key,j), key, dependency,target,member,slot,'Dependency',j,ref,None,None,None,'Resolved')
        con.execute('UPDATE mt_revision SET index_status=?,diagnostic_text=? WHERE project_id=? AND revision_id=?',
                    ('Partial' if diagnostics else 'Complete', '\n'.join(diagnostics), scope, revision_id))

    @staticmethod
    def _binding(con, scope, revision, key, parent, source, target, field, slot, kind, position, expr, number, text, unit, status):
        con.execute('''INSERT INTO mt_binding(project_id,revision_id,binding_id,parent_binding_id,source_element_id,target_element_id,
            source_path,target_slot,kind,position,expression_text,value_number,value_text,unit,resolution_status,display_text)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''', (scope,revision,key,parent,source,target,field,slot,kind,position,expr,number,text,unit,status,f'{slot} ← {expr}'))

    def graph(self, project, relative, source_override=None):
        scope = 'standard' if relative.startswith('Standard Library/') else project
        allowed = self.allowed_paths(project)
        if relative not in allowed: raise ValueError('Source is outside the active project and Standard Library')
        self.sync(project)
        with self.db(scope != 'standard') as con:
            cls = con.execute('SELECT * FROM mt_class WHERE project_id=? AND source_path=? AND active=1', (scope,relative)).fetchone()
            if cls is None: raise ValueError('Class is not indexed')
            revision_id = cls['current_revision_id']
            if source_override is not None:
                if parse_mt(self.root / relative,self.root,source=source_override)['name'] != Path(relative).stem:
                    raise ValueError('A draft cannot rename its indexed class')
                definitions = {}
                for path in sorted(allowed):
                    p=self.root/path;s='standard' if path.startswith('Standard Library/') else project
                    definitions[(s,qualified_name(self.root,p))]=(p,content_hash(source_override) if path==relative else file_hash(p))
                definitions = self.definition_dependencies(definitions, {relative: source_override})
                source_set_hash=identity(*sorted(s+':'+n+':'+v[1] for (s,n),v in definitions.items()))
                # a draft's own calls are in its unsaved text, not on disk: it names the whole library (one draft per class is kept)
                revision_id=identity(cls['class_id'],content_hash(source_override),source_set_hash,INDEX_VERSION,'draft')
                if not con.execute('SELECT 1 FROM mt_revision WHERE project_id=? AND revision_id=?',(scope,revision_id)).fetchone():
                    self._index_revision(con,scope,cls['class_id'],revision_id,relative,source_override,definitions,source_set_hash,'Draft')
            drafts = [] if source_override is None else [row[0] for row in con.execute(   # one draft per class: the newest unsaved text
                "SELECT revision_id FROM mt_revision WHERE project_id=? AND class_id=? AND revision_kind='Draft' AND revision_id<>?", (scope, cls['class_id'], revision_id))]
            revision = con.execute('SELECT * FROM mt_revision WHERE project_id=? AND revision_id=?', (scope,revision_id)).fetchone()
            nodes = [dict(r) for r in con.execute('SELECT * FROM mt_element WHERE project_id=? AND revision_id=? ORDER BY symbol_path', (scope,revision['revision_id']))]
            links = [dict(r) for r in con.execute('SELECT * FROM mt_binding WHERE project_id=? AND revision_id=? ORDER BY target_element_id,target_slot,position', (scope,revision['revision_id']))]
        self._delete_revisions(scope != 'standard', scope, drafts)
        return {'project_id': project, 'class': dict(cls), 'revision': dict(revision), 'nodes': nodes, 'bindings': links}

    def visualization_graph(self, relative):
        """Inspect any library MT file without adding its project to the agent index.

        Building it parses the whole Standard Library and the project, so the result is remembered until some MT file of the library
        is edited, added or removed (the answer is plain data: callers read it and do not change it)."""
        key = (str(self.root), relative)
        stamp = _library_stamp(self.root)
        with _MEMO_LOCK:
            hit = _VIZ_MEMO.get(key)
            if hit is not None and hit[0] == stamp:
                _VIZ_MEMO.move_to_end(key)
                return hit[1]
        result = self._visualization_graph(relative)
        with _MEMO_LOCK:
            _VIZ_MEMO[key] = (stamp, result)
            _VIZ_MEMO.move_to_end(key)
            while len(_VIZ_MEMO) > _VIZ_MEMO_SIZE:
                _VIZ_MEMO.popitem(last=False)
        return result

    def _visualization_graph(self, relative):
        path = source_path(self.root, relative)
        relative = path.relative_to(self.root).as_posix()
        parts = path.relative_to(self.root).parts
        if parts[0] == 'Standard Library':
            scope = 'standard'
            folders = [('standard', self.root / 'Standard Library')]
        elif parts[0] == 'User Library' and len(parts) >= 3:
            scope = parts[1]
            folders = [('standard', self.root / 'Standard Library'), (scope, self.root / 'User Library' / scope)]
        else:
            raise ValueError('Choose a Standard or User Library MT file')
        definitions = {}
        for definition_scope, folder in folders:
            if not folder.is_dir() or folder.is_symlink() or not folder.resolve().is_relative_to(self.root):
                continue
            for candidate in mt_files(folder):
                if candidate.is_symlink() or not candidate.resolve().is_relative_to(folder.resolve()):
                    continue
                definitions[(definition_scope, qualified_name(self.root, candidate))] = (candidate, content_hash(read_source(candidate)))
        name = qualified_name(self.root, path)
        if (scope, name) not in definitions:
            raise ValueError('MT file is not available for visualization')
        definitions = self.definition_dependencies(definitions)
        source = read_source(path)
        source_set_hash = identity(*sorted(s + ':' + n + ':' + value[1] for (s, n), value in definitions.items()))
        class_id = identity(scope, name)
        revision_id = identity(class_id, content_hash(source), source_set_hash, INDEX_VERSION, 'visualization')
        with closing(sqlite3.connect(':memory:')) as con:
            con.row_factory = sqlite3.Row
            con.execute('PRAGMA foreign_keys=ON')
            con.executescript(SCHEMA)
            con.execute('''INSERT INTO mt_class(project_id,class_id,qualified_name,display_name,domain,source_path,current_revision_id)
                VALUES(?,?,?,?,?,?,?)''', (scope, class_id, name, path.stem, name.split('.')[0], relative, revision_id))
            self._index_revision(con, scope, class_id, revision_id, relative, source, definitions, source_set_hash, 'Visualization')
            cls = dict(con.execute('SELECT * FROM mt_class WHERE project_id=? AND class_id=?', (scope, class_id)).fetchone())
            revision = dict(con.execute('SELECT * FROM mt_revision WHERE project_id=? AND revision_id=?', (scope, revision_id)).fetchone())
            nodes = [dict(row) for row in con.execute('SELECT * FROM mt_element WHERE project_id=? AND revision_id=? ORDER BY symbol_path', (scope, revision_id))]
            bindings = [dict(row) for row in con.execute('SELECT * FROM mt_binding WHERE project_id=? AND revision_id=? ORDER BY target_element_id,target_slot,position', (scope, revision_id))]
        revision.pop('source_text', None)
        for node in nodes:
            if node['kind']=='Computation' and node.get('source_text'):
                node['source_truncated']=len(node['source_text'])>24000
                node['source_text']=node['source_text'][:24000]
            else:node.pop('source_text', None)
        return {'project_id': scope, 'class': cls, 'revision': revision, 'nodes': nodes, 'bindings': bindings,
                'visualization_only': True}

    def scoped_map(self, project=None, path=None):
        """The module references of ONE project (every model of its folder), or of one model, and of what those models use: the open project's map.

        Only those files are read. The rest of the library is looked at by name alone, to find which file a used class is: a model of another project
        is never opened, and a used Standard Library class is followed to the classes it uses in turn. Returns the same links as library_map, plus
        `entries` (the summaries of the files in scope) and `scope`."""
        from mtstudio.studio.studio_library import library_details
        root = self.root
        if project:
            if not _plain_project(project):
                raise ValueError('Choose a project of the User Library')
            start = [candidate for candidate in _model_files(root / 'User Library' / project)]
            scope = project
            folders = [('standard', root / 'Standard Library'), (project, root / 'User Library' / project)]
        elif path:
            target = source_path(root, path)
            parts = target.relative_to(root).parts
            scope = 'standard' if parts[0] == 'Standard Library' else parts[1] if len(parts) >= 3 else 'standard'
            start = [target]
            folders = [('standard', root / 'Standard Library')] + ([(scope, root / 'User Library' / scope)] if scope != 'standard' else [])
        else:
            raise ValueError('Name a project or a model')
        files = {}
        for folder_scope, folder in folders:      # names only: which file each class is
            for candidate in _model_files(folder):
                files[(folder_scope, qualified_name(root, candidate))] = (candidate.relative_to(root).as_posix(), candidate)
        links, unresolved, seen, pending = {}, {}, set(), list(start)
        while pending:
            current = pending.pop()
            relative = current.relative_to(root).as_posix()
            if relative in seen:
                continue
            seen.add(relative)
            own = 'standard' if relative.startswith('Standard Library/') else scope
            names = _construction_names(root, current)
            if names is None:
                continue
            for name in names:
                target = files.get((own, name)) or files.get(('standard', name))
                if target is None:
                    unresolved[relative] = unresolved.get(relative, 0) + 1
                    continue
                key = (relative, target[0])
                links[key] = links.get(key, 0) + 1
                pending.append(target[1])
        return {'links': [{'source_path': source, 'target_path': target, 'count': count} for (source, target), count in sorted(links.items())],
                'unresolved': unresolved, 'scope': {'project': project or '', 'path': path or '', 'files': len(seen)},
                'entries': library_details(root, sorted(seen))}

    def library_map(self):
        """Resolve authored module references across library files without indexing projects. This is the WHOLE library: it reads every model, so callers
        ask for it only when the person chose the whole library (see scoped_map for the open project).

        Remembered until some MT file of the library is edited, added or removed."""
        stamp = _library_stamp(self.root)
        with _MEMO_LOCK:
            hit = _MAP_MEMO.get(str(self.root))
            if hit is not None and hit[0] == stamp:
                return hit[1]
        files = {}
        for path in mt_files(self.root):
            if path.is_symlink() or not path.resolve().is_relative_to(self.root) or is_document_file(path):
                continue
            parts = path.relative_to(self.root).parts
            if not parts or parts[0] not in {'Standard Library', 'User Library'}:
                continue
            if parts[0] == 'User Library' and len(parts) < 3:
                continue
            relative = path.relative_to(self.root).as_posix()
            scope = 'standard' if parts[0] == 'Standard Library' else parts[1]
            files[(scope, qualified_name(self.root, path))] = (relative, path)

        links = {}
        unresolved = {}
        for (scope, _), (relative, path) in files.items():
            names = _construction_names(self.root, path)
            if names is None:
                continue
            for name in names:
                target = files.get((scope, name)) or files.get(('standard', name))
                if target is None:
                    unresolved[relative] = unresolved.get(relative, 0) + 1
                    continue
                key = (relative, target[0])
                links[key] = links.get(key, 0) + 1
        result = {'links': [{'source_path': source, 'target_path': target, 'count': count}
                            for (source, target), count in sorted(links.items())],
                  'unresolved': unresolved}
        with _MEMO_LOCK:
            _MAP_MEMO[str(self.root)] = (stamp, result)
        return result

    def source_set_hash(self, project, relative=None, source_override=None):
        values=[]
        for path in self.allowed_paths(project):
            p=self.root/path;scope='standard' if path.startswith('Standard Library/') else project
            digest=content_hash(source_override) if path==relative and source_override is not None else file_hash(p)
            values.append(scope+':'+qualified_name(self.root,p)+':'+digest)
        return identity(*sorted(values))

    def producers(self, project, output_type):
        from mtstudio.language.recipe_contract import MT_INPUT_TYPES
        from mtstudio.language.kg2_methods import OUTPUT_TYPE_COMPATIBILITY
        self.sync(project); result = []
        accepted=MT_INPUT_TYPES.get(output_type,{output_type})
        for scope in ['standard', project]:
            with self.db(scope != 'standard') as con:
                rows = con.execute('''SELECT c.qualified_name,c.source_path,r.source_hash,r.source_set_hash,r.index_status,r.revision_id,
                    e.mt_type,e.display_name,e.direction,e.symbol_path,root.operation_name,root.execution_support
                    FROM mt_class c JOIN mt_revision r ON r.project_id=c.project_id AND r.revision_id=c.current_revision_id
                    JOIN mt_element e ON e.project_id=r.project_id AND e.revision_id=r.revision_id
                    JOIN mt_element root ON root.project_id=r.project_id AND root.revision_id=r.revision_id AND root.symbol_path='@class'
                    WHERE c.project_id=? AND c.active=1 AND e.section='methodSignature' AND e.direction='Output' ''', (scope,)).fetchall()
                for row in rows:
                    if not accepted & set(OUTPUT_TYPE_COMPATIBILITY.get(row['mt_type'],[row['mt_type']])):continue
                    inputs=[dict(r) for r in con.execute('''SELECT symbol_path,mt_type,direction,cardinality_min,cardinality_max,
                        unbounded,optional FROM mt_element WHERE project_id=? AND revision_id=? AND section='methodSignature'
                        AND direction IN ('Input','ValueInput') ORDER BY symbol_path''',(scope,row['revision_id']))]
                    requirements=[dict(r) for r in con.execute('SELECT display_name,expression_text,source_text,origin FROM mt_element WHERE project_id=? AND revision_id=? AND kind=?',
                                                               (scope,row['revision_id'],'ExecutionRequirement'))]
                    result.append({'scope':scope,**dict(row),'inputs':inputs,'runtime_requirements':requirements})
        return result


# What the Graph view asks for again and again is cheap to remember: the library changes rarely, and parsing all of it takes seconds.
_MEMO_LOCK = threading.Lock()
_MAP_MEMO = {}
_VIZ_MEMO = OrderedDict()
_VIZ_MEMO_SIZE = 24


def _library_stamp(root):
    """A fingerprint of every MT file of the library (path, modified time, size): the same while nothing is edited, added or removed."""
    items = []
    for scope in ('Standard Library', 'User Library'):
        for folder, _directories, names in os.walk(Path(root) / scope):
            _directories[:] = [name for name in _directories if name not in CACHE_FOLDERS]
            for name in names:
                if name.endswith('.mt'):
                    full = os.path.join(folder, name)
                    if os.path.islink(full):
                        continue
                    status = os.stat(full)
                    items.append((full, status.st_mtime_ns, status.st_size))
    items.sort()
    return hash(tuple(items))


def _plain_project(name) -> bool:
    return bool(name) and name == Path(str(name)).name and name not in {'.', '..', 'old'}


def _model_files(folder: Path):
    """The model files under one library folder (a listing: nothing is read). A link that leads outside the folder contributes nothing."""
    folder = Path(folder)
    if not folder.is_dir() or folder.is_symlink():
        return []
    return sorted(path for path in contained_files(folder) if not is_document_file(path))


def _stamp(path):
    status = os.stat(path)
    return status.st_mtime_ns, status.st_size


def _definition(root, path):
    """The parsed record of an MT file on disk, kept while the file is unchanged. Shared with the catalog: read it, do not change it."""
    modified_ns, size = _stamp(path)
    return _cached_mt(Path(path), Path(root), modified_ns, size)


_names_disk = None


def _names_store():
    """The classes each file calls, kept on disk (see mtstudio/disk_cache.py) under the text of the language package: working them out for 400 files was
    most of the three seconds the server spent indexing before it would answer, after every restart."""
    global _names_disk
    if _names_disk is None:
        from mtstudio.disk_cache import DiskCache, content_version
        _names_disk = DiskCache('construction-names', content_version('language'), limit_mb=32)
    return _names_disk


@lru_cache(maxsize=1024)
def _construction_names_of(root, path, modified_ns, size):
    key = f'{root}|{path}|{modified_ns}|{size}'
    stored = _names_store().get(key)
    if stored is not None:
        return None if stored == ('unreadable',) else stored[1]
    try:
        source = read_source(path)
        record = _fresh(_cached_mt(path, root, modified_ns, size))   # a private copy: the extractor may add to it
        elements, _, _ = extract(source, record)
    except (ValueError, IndexError, OSError, UnicodeError):
        _names_store().put(key, ('unreadable',))
        return None
    names = tuple(element['construction_name'] for element in elements if element.get('construction_name'))
    _names_store().put(key, ('names', names))
    return names


def _construction_names(root, path):
    """The classes an MT file calls, in order (a class used twice is listed twice), or None when the file cannot be read.

    Worked out once per version of the file."""
    try:
        modified_ns, size = _stamp(path)
    except OSError:
        return None
    return _construction_names_of(Path(root), Path(path), modified_ns, size)


_INDEXES = {}
_INDEX_LOCK = threading.Lock()


@contextmanager
def _held(lock, timeout):
    """`lock` held, waiting at most `timeout` seconds: a scan in this process holds it for the whole scan. Waiting too long is reported the
    way SQLite reports another process's write, so one handler covers both."""
    if not lock.acquire(timeout=timeout):
        raise sqlite3.OperationalError('database is locked (the knowledge index is being scanned)')
    try:
        yield
    finally:
        lock.release()


def is_locked(error) -> bool:
    return isinstance(error, sqlite3.OperationalError) and 'locked' in str(error).lower()


# Making a file or a project must not wait on the knowledge index (the agents' index of the library). A scan writes it in one long
# transaction per scope; a new file waited 30 s behind one and then failed with "database is locked" (File > New MT file, 2026-12-07).
QUICK_WAIT = 2.0


def prepare_new_project(root, wait=QUICK_WAIT):
    """Before a project folder is made: the index's first set-up has run, so the new folder is not taken for one that existed then (the
    first set-up leaves those out). After that first time, a busy index is not waited for: register_project_soon adds the project later."""
    index = knowledge_index(root, wait=False)
    try:
        index.initialize(wait)
    except sqlite3.OperationalError as error:
        if not is_locked(error):
            raise
        if index.initialized() is not True:   # the first set-up must come before the folder: wait for it as before
            index.initialize()


def register_project_soon(root, name, wait=QUICK_WAIT, report=print) -> str:
    """Register a project made just now: at once when the index is free ('registered'; a project the index excludes still raises
    ValueError), otherwise on a thread once the index is free ('later'; the folder is used meanwhile, the agents see it after)."""
    index = knowledge_index(root, wait=False)
    try:
        index.register_project(name, wait)
        return 'registered'
    except sqlite3.OperationalError as error:
        if not is_locked(error):
            raise

    def later():
        for _ in range(20):
            try:
                index.register_project(name, 60)
                return
            except sqlite3.OperationalError as error:
                if not is_locked(error):
                    break
            except ValueError as error:
                report(f'Project {name} was made but is not in the knowledge index: {error}')
                return
        report(f'Project {name} was made but could not be added to the knowledge index (it stayed busy); it is added at the next scan.')

    threading.Thread(target=later, name=f'register-{name}', daemon=True).start()
    return 'later'


_STARTING = {}   # root -> (thread, done): the scan a starting server runs while it is already answering


def knowledge_index(root, wait=True):
    """The index of the library at `root`. `wait=False`: do not wait for the scan a starting server runs (making a file does not need it)."""
    root = str(Path(root).resolve())
    with _INDEX_LOCK:
        index = _INDEXES.setdefault(root, KnowledgeIndex(root))
        starting = _STARTING.get(root)
    if wait and starting and starting[0] is not threading.current_thread() and not starting[1].is_set():
        starting[1].wait(120)   # a question that needs the index waits for the scan that began with the server; the page, the library list and the rest do not
    return index


def _is_link(path: Path) -> bool:
    return path.is_symlink() or bool(getattr(path, 'is_junction', lambda: False)())


def link_warnings(root) -> list[str]:
    """The library folders the agent index refuses because they are links (a symlink or a Windows junction) or lead outside the library. The refusal is
    deliberate, like everywhere else in Studio that reads the library; this makes it visible, so an empty Standard Library is explained, not mysterious."""
    root = Path(root).resolve()
    folders = [root / 'Standard Library']
    user = root / 'User Library'
    if user.is_dir():
        folders += [folder for folder in sorted(user.iterdir()) if folder.name != 'old' and (_is_link(folder) or folder.is_dir())]
    found = []
    for folder in folders:
        try:
            outside = not folder.resolve().is_relative_to(root)
            if _is_link(folder) or outside:
                found.append(f'{folder.relative_to(root).as_posix()} is a link to {folder.resolve()}: the knowledge index and the agent tools skip it. Copy the folder into the library instead of linking it.')
        except OSError:
            continue
    return found


def sync_in_background(root, report=print):
    """Scan the library into the knowledge index on a thread of its own, so a starting server can answer at once. Whoever asks `knowledge_index(root)` for the
    index while the scan runs waits for it (it takes about half a second when the per-file results are on disk, several when they are not). Returns the event
    that is set when the scan has finished, or failed (a failure is reported and the index stays as the last run left it)."""
    root = str(Path(root).resolve())
    done = threading.Event()

    def work():
        try:
            for warning in link_warnings(root):
                report(warning)
            knowledge_index(root).sync()
        except Exception as error:   # the server must not die for a scan: say so, and go on with the index as it was
            report(f'The knowledge index scan failed: {error}')
        finally:
            done.set()

    thread = threading.Thread(target=work, name='knowledge-scan', daemon=True)
    with _INDEX_LOCK:
        _STARTING[root] = (thread, done)
    thread.start()
    return done
