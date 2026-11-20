"""Rebuildable SQLite library indexes and project-isolated graph queries."""
from __future__ import annotations

import re
import sqlite3
import threading
from contextlib import closing, contextmanager
from functools import lru_cache
from pathlib import Path

from kg2_methods import parse_mt, compile_catalog
from mt_descriptor import qualified_name
from mt_index_extract import extract, expression, reference_paths, scalar
from mt_identity import class_details, identity, project_details
from mt_source_document import content_hash, read_source, mask
from studio_database import database_path
from studio_library import project_entries, source_path

INDEX_VERSION = 'mt-knowledge-v29-inferred-slot-interfaces'
SEED_PROJECTS = {'GrasshopperBenchmarks','B2SimpleTruss','B3SlopedRoof','B4DiagonalPanels','B5WovenCurves'}
# Tutorial projects ship with LOOM, so a fresh install must not exclude them from the knowledge graph.
DEMONSTRATION_PROJECTS = {'SaddleRoof', 'SplineWing', 'WingTutorial', 'WingTour', 'SimpleFuselage', 'FuselageTutorial'}
EXECUTABLE = {'pointXYZ', 'pointOffset', 'lineEndpoint', 'lineBetweenPoints',
              'angleNormalLine', 'planeThroughPointNormal', 'groupGeometry',
              'scaleLength', 'mtCompute'}


def _construction_names(root, path, source, resolver=None):
    elements, _, _ = extract(source, parse_mt(path, root, source=source, resolver=resolver))
    return frozenset(element['construction_name'] for element in elements if element.get('construction_name'))


# Ordinary definitions can be parsed from their own source. Inherited ones
# must be resolved again against the current library and draft overrides.
_local_construction_names = lru_cache(maxsize=512)(_construction_names)


CLASS_COLUMNS = '''(
 project_id TEXT NOT NULL, class_id TEXT NOT NULL, qualified_name TEXT NOT NULL,
 display_name TEXT NOT NULL, domain TEXT, source_path TEXT NOT NULL,
 current_revision_id TEXT, active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
 PRIMARY KEY(project_id,class_id)
)'''
ACTIVE_NAMES = '''CREATE UNIQUE INDEX IF NOT EXISTS mt_active_class_name
    ON mt_class(project_id,qualified_name) WHERE active=1'''
SCHEMA = f'''
CREATE TABLE IF NOT EXISTS mt_class {CLASS_COLUMNS};
{ACTIVE_NAMES};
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
'''


class KnowledgeIndex:
    def __init__(self, root, storage=None):
        self.root = Path(root).resolve()
        self.storage = Path(storage or self.root.parent / 'output' / 'knowledge').resolve()
        self.standard_db = database_path(self.storage, 'standard')
        self.user_db = database_path(self.storage, 'user')
        self.lock = threading.RLock()

    @contextmanager
    def db(self, user=False):
        self.storage.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(self.user_db if user else self.standard_db, timeout=30)
        con.row_factory = sqlite3.Row
        con.execute('PRAGMA foreign_keys=ON')
        try:
            con.executescript(SCHEMA)
            self._migrate_class_names(con)
            if user:
                con.execute('''CREATE TABLE IF NOT EXISTS project (
                    project_id TEXT PRIMARY KEY, display_name TEXT NOT NULL,
                    root_path TEXT NOT NULL, enabled INTEGER NOT NULL CHECK(enabled IN (0,1)),
                    origin TEXT NOT NULL, registered_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)''')
            yield con
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()

    @staticmethod
    def _migrate_class_names(con):
        """Allow a new class to reuse a deleted class's symbol and retain revision history."""
        def has_legacy_constraint():
            schema = con.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='mt_class'").fetchone()[0]
            return 'UNIQUE(project_id,qualified_name)' in schema

        if not has_legacy_constraint():
            return
        con.execute('PRAGMA foreign_keys=OFF')
        con.execute('BEGIN IMMEDIATE')
        if has_legacy_constraint():
            con.execute(f'CREATE TABLE mt_class_next {CLASS_COLUMNS}')
            con.execute('INSERT INTO mt_class_next SELECT * FROM mt_class')
            con.execute('DROP TABLE mt_class')
            con.execute('ALTER TABLE mt_class_next RENAME TO mt_class')
            con.execute(ACTIVE_NAMES)
        con.commit()
        con.execute('PRAGMA foreign_keys=ON')

    def initialize(self):
        """Persist the initial exclusion list, then opt in subsequently added folders."""
        with self.lock, self.db(True) as con:
            projects = project_entries(self.root)
            active = {row['project_id'] for row in projects}
            for row in con.execute('SELECT project_id,root_path,origin,enabled FROM project').fetchall():
                scope = row['project_id']
                name = Path(row['root_path']).name
                if scope not in active and row['origin'] not in {'archived', 'missing'}:
                    origin='archived' if name=='old' or (self.root/'User Library/old'/name).is_dir() else 'missing'
                    con.execute('UPDATE project SET enabled=0,origin=? WHERE project_id=?',(origin,scope))
                    con.execute('UPDATE mt_class SET active=0 WHERE project_id=?',(scope,))
            initial = con.execute('PRAGMA user_version').fetchone()[0] == 0
            for row in projects:
                name, scope = row['namespace'], row['project_id']
                benchmark=name in SEED_PROJECTS or bool(re.fullmatch(r'B[1-9]\d*(?:[A-Z_]\w*)?',name))
                demonstration = name in DEMONSTRATION_PROJECTS
                enabled = int(benchmark or demonstration or not initial or scope != name)
                origin = 'seed' if enabled and initial else 'new' if enabled else 'excluded-at-initialization'
                con.execute('''INSERT INTO project(project_id,display_name,root_path,enabled,origin) VALUES(?,?,?,?,?)
                    ON CONFLICT(project_id) DO UPDATE SET display_name=excluded.display_name,root_path=excluded.root_path,
                        enabled=CASE WHEN project.origin IN ('missing','archived') THEN excluded.enabled ELSE project.enabled END,
                        origin=CASE WHEN project.origin IN ('missing','archived') THEN excluded.origin ELSE project.origin END
                    WHERE project.display_name!=excluded.display_name OR project.root_path!=excluded.root_path
                        OR project.origin IN ('missing','archived')''',
                            (scope, row['display_name'], row['root_path'], enabled, origin))
                if benchmark or demonstration:
                    con.execute('UPDATE project SET enabled=1,origin=? WHERE project_id=?',
                                ('demonstration' if demonstration else 'benchmark', scope))
            con.execute('PRAGMA user_version=1')

    def register_project(self, name):
        return self.require_project(name)

    def projects(self):
        self.initialize()
        with self.db(True) as con:
            return [{**dict(row), 'name': Path(row['root_path']).name} for row in con.execute(
                "SELECT * FROM project WHERE origin NOT IN ('archived','missing') ORDER BY display_name COLLATE NOCASE,root_path")]

    def require_project(self, name):
        self.initialize()
        from studio_library import library_project
        name = library_project(self.root, name)['project_id']
        with self.db(True) as con:
            row = con.execute('''SELECT * FROM project WHERE enabled=1 AND (project_id=? OR root_path=?)
                ORDER BY (project_id=?) DESC LIMIT 1''', (name, f'User Library/{name}', name)).fetchone()
        if row is None:
            raise ValueError('Project is not enabled for knowledge queries')
        folder = self.root / row['root_path']
        if not folder.is_dir() or folder.is_symlink() or not folder.resolve().is_relative_to(self.root / 'User Library'):
            raise ValueError('Project folder is missing or linked outside the library')
        return {**dict(row), 'name': folder.name, 'namespace': project_details(self.root, folder)['namespace']}

    def project_scope(self, project):
        return 'standard' if project == 'standard' else self.require_project(project)['project_id']

    def allowed_paths(self, project):
        row = self.require_project(project)
        return self._paths_in([self.root / 'Standard Library', self.root / row['root_path']])

    def _paths_in(self, folders):
        return {p.relative_to(self.root).as_posix() for folder in folders for p in folder.rglob('*.mt')
                if not folder.is_symlink() and folder.resolve().is_relative_to(self.root)
                and p.resolve().is_relative_to(folder.resolve()) and not p.is_symlink()}

    def scoped_catalog(self, project, overrides=None):
        allowed = self.allowed_paths(project)
        project = self.project_scope(project)
        definitions = {('standard' if p.startswith('Standard Library/') else project, qualified_name(self.root, self.root / p)):
                       (self.root / p, content_hash((overrides or {}).get(p, read_source(self.root / p)))) for p in allowed}
        definitions = self.definition_dependencies(definitions, overrides)
        return compile_catalog(self.root, source_overrides=overrides,
                               allowed_paths={p.relative_to(self.root).as_posix() for p, _ in definitions.values()})

    def definition_dependencies(self, definitions, overrides=None):
        """Resolve explicit MT calls without enrolling another project's sources.

        Only the referenced definition and its transitive dependencies enter the
        catalogue/metadata set. Query entry paths remain project-scoped. The
        visualization path remains read-only and never initializes an index.
        """
        from mt_types import split_type
        from mt_class_features import ClassResolver, authored_dependencies, uses_class_features
        result = dict(definitions)
        available = {}
        for project in project_entries(self.root):
            folder = self.root / project['root_path']
            resolved_folder = folder.resolve()
            for path in folder.rglob('*.mt'):
                if path.is_symlink() or not path.resolve().is_relative_to(resolved_folder):
                    continue
                available[qualified_name(self.root, path)] = (project['project_id'], path)
        pending = list(result.values())
        resolver = None
        while pending:
            path, _ = pending.pop()
            relative = path.relative_to(self.root).as_posix()
            source = overrides[relative] if overrides and relative in overrides else read_source(path)
            names = set()
            try:
                if uses_class_features(source):
                    names = authored_dependencies(source)
                    if resolver is None:
                        resolver = ClassResolver(self.root, self.root.rglob('*.mt'), overrides)
                    names.update(_construction_names(self.root, path, source, resolver))
                else:
                    names = _local_construction_names(self.root, path, source)
            except (ValueError, IndexError):
                pass  # The ordinary indexer reports malformed definitions.
            for name in sorted(names):
                name = split_type(name)[0]
                if any(n == name for _, n in result) or name not in available:
                    continue
                scope, dependency = available[name]
                text = (overrides or {}).get(dependency.relative_to(self.root).as_posix(), read_source(dependency))
                value = (dependency, content_hash(text))
                result[scope, name] = value
                pending.append(value)
        return result

    def sync(self, project=None):
        if project is not None:
            project = self.project_scope(project)
        with self.lock:
            enabled = [p for p in self.projects() if p['enabled'] and (project is None or p['project_id'] == project)]
            groups = [('standard', self.root / 'Standard Library'), *[(p['project_id'], self.root / p['root_path']) for p in enabled]]
            definitions = {}
            sources = {}
            for scope, folder in groups:
                if folder.is_symlink() or not folder.resolve().is_relative_to(self.root):continue
                for path in sorted(folder.rglob('*.mt')):
                    if path.is_symlink() or not path.resolve().is_relative_to(folder.resolve()): continue
                    sources[path] = read_source(path)
                    key = (scope, qualified_name(self.root, path))
                    if key in definitions:
                        raise ValueError(f'Multiple MT sources declare the symbol {key[1]}')
                    definitions[key] = (path, content_hash(sources[path]))
            counts = {}
            for scope, folder in groups:
                scoped_definitions = self.definition_dependencies({key: value for key, value in definitions.items()
                    if key[0] in {'standard', scope}})
                source_set_hash = identity(*sorted(s + ':' + n + ':' + value[1] for (s,n),value in scoped_definitions.items()))
                with self.db(scope != 'standard') as con:
                    con.execute('UPDATE mt_class SET active=0 WHERE project_id=?', (scope,))
                    indexed = 0
                    seen_ids = set()
                    for (definition_scope, name), (path, source_hash) in definitions.items():
                        if definition_scope != scope: continue
                        source = sources[path]
                        details = class_details(source, scope, name, path.stem)
                        class_id = details['class_id']
                        if class_id in seen_ids:
                            raise ValueError(f'Multiple MT files in {folder.name} declare the class ID {class_id}')
                        seen_ids.add(class_id)
                        rel = path.relative_to(self.root).as_posix()
                        revision_id = identity(class_id, source_hash, source_set_hash, INDEX_VERSION, rel)
                        con.execute('''INSERT INTO mt_class(project_id,class_id,qualified_name,display_name,domain,source_path,active)
                            VALUES(?,?,?,?,?,?,1) ON CONFLICT(project_id,class_id) DO UPDATE SET active=1,
                                source_path=excluded.source_path,qualified_name=excluded.qualified_name,
                                display_name=excluded.display_name,domain=excluded.domain''',
                            (scope, class_id, name, details['display_name'], name.split('.')[0], rel))
                        if not con.execute('SELECT 1 FROM mt_revision WHERE project_id=? AND revision_id=?', (scope, revision_id)).fetchone():
                            self._index_revision(con, scope, class_id, revision_id, rel, source, scoped_definitions, source_set_hash)
                        con.execute('UPDATE mt_class SET current_revision_id=? WHERE project_id=? AND class_id=?', (revision_id, scope, class_id))
                        indexed += 1
                    counts['standard' if scope == 'standard' else folder.name] = indexed
            return {'classes': counts, 'standard_db': str(self.standard_db), 'user_db': str(self.user_db), 'indexer_version': INDEX_VERSION}

    def _index_revision(self, con, scope, class_id, revision_id, relative, source, definitions, source_set_hash, revision_kind='Saved'):
        diagnostics = []
        try:
            from mt_class_features import ClassResolver, uses_class_features
            resolver = (ClassResolver(self.root, [path for path, _ in definitions.values()], {relative: source})
                        if uses_class_features(source) else None)
            record = parse_mt(self.root / relative, self.root, source=source, resolver=resolver)
            elements, bindings, diagnostics = extract(source, record)
            if record.get('class_features', {}).get('implements'):
                allowed = {path.relative_to(self.root).as_posix() for path, _ in definitions.values()}
                catalogue = compile_catalog(self.root, allowed_paths=allowed,
                                            source_overrides={relative: source} if revision_kind == 'Draft' else None)
                diagnostics.extend(problem for problem in catalogue['problems'] if problem.startswith(relative + ':'))
        except (ValueError, IndexError) as exc:
            record = {'summary': ''}; elements = []; bindings = []; diagnostics = [str(exc)]
        con.execute('INSERT INTO mt_revision(project_id,revision_id,class_id,source_hash,source_text,source_path,source_set_hash,revision_kind,indexer_version,index_status,diagnostic_text,summary) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
                    (scope, revision_id, class_id, content_hash(source), source, relative, source_set_hash, revision_kind, INDEX_VERSION, 'Partial' if diagnostics else 'Complete', '\n'.join(diagnostics), record.get('summary', '')))
        paths = {row['symbol_path']: identity(revision_id, row['symbol_path']) for row in elements}
        root=next((e for e in elements if e['symbol_path']=='@class'),None)
        if root:
            paths['@class'] = class_id
            saved_label = con.execute('SELECT display_name FROM mt_class WHERE project_id=? AND class_id=?',
                                      (scope, class_id)).fetchone()['display_name']
            root['display_name'] = class_details(source, scope, '', saved_label)['display_name']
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
                from mt_types import split_type
                construction = split_type(construction)[0]
                candidates = [(s, value) for (s, n), value in definitions.items() if n == construction]
                if len(candidates) == 1:
                    s, (definition_path, h) = candidates[0]; row.update(definition_scope=s, definition_hash=h)
                    definition=parse_mt(definition_path,self.root)
                    if not row.get('mt_type') and definition.get('method_signature'):
                        row['mt_type']=definition['method_signature']['output']['type']
                else:
                    diagnostics.append('Unavailable scoped class: ' + construction)
            operation = row.get('operation_name')
            from mt_runtime_support import runtime_support
            support = {'backend_required': 'BackendRequired', 'composition': 'Composite', 'supported': 'Supported',
                       'partial': 'Partial', 'definition_only': 'DefinitionOnly'}[runtime_support(operation)['status']] if operation else None
            columns = ['symbol_path', 'kind', 'display_name', 'section', 'mt_type', 'value_number', 'value_text', 'unit', 'minimum', 'maximum',
                       'direction', 'cardinality_min', 'cardinality_max', 'unbounded', 'optional', 'construction_name', 'definition_scope', 'definition_hash',
                       'operation_name', 'expression_text', 'geometry_origin', 'resolution_state', 'source_text', 'origin']
            values = [row.get(k) for k in columns]
            con.execute('INSERT INTO mt_element(project_id,revision_id,element_id,parent_element_id,execution_support,' + ','.join(columns) + ') VALUES(' + ','.join('?' for _ in range(len(columns)+5)) + ')',
                        [scope, revision_id, paths[row['symbol_path']], paths.get(row.get('parent_path')), support, *values])
        def resolve(ref, owner=None):
            ref = ref.replace('geometryObjects.', 'geometry.', 1)
            if ref.startswith('inheritance.'):
                return paths.get(ref), None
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
        relative = source_path(self.root, relative).relative_to(self.root).as_posix()
        project = self.project_scope(project)
        scope = 'standard' if relative.startswith('Standard Library/') else project
        allowed = (self._paths_in([self.root / 'Standard Library']) if project == scope == 'standard'
                   else self.allowed_paths(project))
        if relative not in allowed: raise ValueError('Source is outside the active project and Standard Library')
        self.sync(project)
        with self.db(scope != 'standard') as con:
            cls = con.execute('SELECT * FROM mt_class WHERE project_id=? AND source_path=? AND active=1', (scope,relative)).fetchone()
            if cls is None: raise ValueError('Class is not indexed')
            revision_id = cls['current_revision_id']
            if source_override is not None:
                if parse_mt(self.root / relative,self.root,source=source_override)['name'] != Path(relative).stem:
                    raise ValueError('A draft cannot rename its indexed class')
                from mt_identity import preserve_class_details
                preserve_class_details(read_source(self.root / relative), source_override,
                                       scope, cls['qualified_name'], Path(relative).stem)
                definitions = {}
                for path in sorted(allowed):
                    p=self.root/path;s='standard' if path.startswith('Standard Library/') else project
                    definitions[(s,qualified_name(self.root,p))]=(p,content_hash(source_override if path==relative else read_source(p)))
                definitions = self.definition_dependencies(definitions, {relative: source_override})
                source_set_hash=identity(*sorted(s+':'+n+':'+v[1] for (s,n),v in definitions.items()))
                revision_id=identity(cls['class_id'],content_hash(source_override),source_set_hash,INDEX_VERSION,'draft')
                if not con.execute('SELECT 1 FROM mt_revision WHERE project_id=? AND revision_id=?',(scope,revision_id)).fetchone():
                    self._index_revision(con,scope,cls['class_id'],revision_id,relative,source_override,definitions,source_set_hash,'Draft')
            revision = con.execute('SELECT * FROM mt_revision WHERE project_id=? AND revision_id=?', (scope,revision_id)).fetchone()
            nodes = [dict(r) for r in con.execute('SELECT * FROM mt_element WHERE project_id=? AND revision_id=? ORDER BY symbol_path', (scope,revision['revision_id']))]
            links = [dict(r) for r in con.execute('SELECT * FROM mt_binding WHERE project_id=? AND revision_id=? ORDER BY target_element_id,target_slot,position', (scope,revision['revision_id']))]
        return {'project_id': project, 'class': dict(cls), 'revision': dict(revision), 'nodes': nodes, 'bindings': links}

    def _replacement_facts(self, scope):
        """Read current interface fields, implementation ports, and concepts."""
        facts = {}
        with self.db(scope != 'standard') as con:
            rows = con.execute('''SELECT c.qualified_name, c.source_path, r.summary, r.index_status,
                e.kind, e.display_name, e.direction, e.mt_type, e.optional, e.cardinality_min,
                e.resolution_state, e.value_text, e.construction_name
                FROM mt_class c
                JOIN mt_revision r ON r.project_id=c.project_id AND r.revision_id=c.current_revision_id
                JOIN mt_element e ON e.project_id=r.project_id AND e.revision_id=r.revision_id
                WHERE c.project_id=? AND c.active=1
                  AND (e.kind IN ('ClassRoot','BaseClass','InterfaceField','Concept','Interface','ImplementedInterface')
                       OR (e.kind='Port' AND e.section='methodSignature'
                           AND e.symbol_path NOT LIKE 'methodSignature.expose.%'))''', (scope,))
            for row in rows:
                name = row['qualified_name']
                record = facts.setdefault(name, {
                    'source_path': row['source_path'], 'summary': row['summary'], 'selectable': False,
                    'fields': [], 'method_interfaces': 0, 'implements': set(), 'concepts': set(), 'defaulted': set(),
                    'signature': {'value_inputs': [], 'geometry_inputs': [], 'outputs': []}})
                kind, direction = row['kind'], row['direction']
                if kind == 'ClassRoot':
                    state = row['resolution_state'] if row['index_status'] == 'Complete' else None
                    record.update(selectable=state in {'Selectable', 'Extendable'},
                                  extendable=state == 'Extendable', generic=state == 'Generic')
                elif kind == 'BaseClass':
                    record['base'] = row['construction_name']
                elif kind == 'ImplementedInterface':
                    record['implements'].add(row['construction_name'])
                elif kind == 'Interface' and row['mt_type'] == 'Method':
                    record['method_interfaces'] += 1
                elif kind == 'Concept':
                    record['concepts'].add(row['value_text'])
                elif kind == 'InterfaceField' and direction in {'Input', 'Output'}:
                    record['fields'].append({'id': row['display_name'], 'type': row['mt_type'],
                                             'direction': direction.lower()})
                elif kind == 'Port':
                    key = {'Input': 'geometry_inputs', 'ValueInput': 'value_inputs',
                           'StaticInput': 'value_inputs', 'Output': 'outputs'}.get(direction)
                    if key:
                        port = {'name': row['display_name'], 'type': row['mt_type'], 'optional': bool(row['optional']),
                                'static': direction == 'StaticInput', 'minimum': row['cardinality_min']}
                        record['signature'][key].append(port)
                        if row['resolution_state'] == 'Defaulted':
                            record['defaulted'].add(port['name'])
        return facts

    def _class_lookup(self, relative, source_override):
        path = source_path(self.root, relative)
        parts = path.relative_to(self.root).parts
        if parts[0] == 'Standard Library':
            project = 'standard'
        elif parts[0] == 'User Library' and len(parts) >= 3:
            project = parts[1]
        else:
            raise ValueError('Choose a Standard or User Library MT file')
        relative = path.relative_to(self.root).as_posix()
        if source_override is not None and not isinstance(source_override, str):
            raise ValueError('MT draft source must be text')
        if source_override is not None and source_override == read_source(path):
            source_override = None
        with self.lock:
            graph = self.graph(project, relative, source_override)
            facts = self._replacement_facts('standard')
            if project != 'standard':
                facts.update(self._replacement_facts(graph['project_id']))
        return graph, facts, relative

    def replacement_choices(self, relative, source_override=None):
        """Suggest classes using the indexed slot interface and scoped class facts."""
        return self._slot_choices(*self._class_lookup(relative, source_override))

    @staticmethod
    def _slot_choices(graph, facts, relative):
        from mt_class_features import replacement_issue

        slots = [row for row in graph['nodes'] if row['kind'] == 'SlotInterface']
        nodes = {row['element_id']: row for row in graph['nodes']}
        defaults = {row['parent_element_id']: row['construction_name']
                    for row in graph['nodes'] if row['kind'] == 'DefaultClass'}
        choices = []
        for slot in slots:
            instance = nodes[slot['parent_element_id']]
            contract_name = slot['construction_name']
            contract = facts.get(contract_name, {})
            fields = contract.get('fields', [])
            default = defaults.get(instance['element_id'], instance['construction_name'])
            concepts = contract.get('concepts', set()) | facts.get(default, {}).get('concepts', set())
            options = [name for name, record in facts.items()
                       if fields and record['selectable'] and record['source_path'] != relative
                       and contract_name in record['implements']
                       and replacement_issue(fields, record['signature'], record['defaulted']) is None]
            options.sort(key=lambda name: (name != default, -len(concepts & facts[name]['concepts']), name))
            choices.append({'name': instance['display_name'], 'interface': contract_name, 'default': default,
                            'selected': instance['construction_name'],
                            'options': [{'class': name, 'summary': facts[name]['summary'],
                                         'source_path': facts[name]['source_path']} for name in options]})
        return sorted(choices, key=lambda row: row['name'])

    def source_completions(self, relative, source_override=None):
        """Return project-scoped symbols and compatible slot classes for a valid draft."""
        graph, facts, relative = self._class_lookup(relative, source_override)
        def ports(rows):
            return [{'name': row['name'], 'type': row['type']} for row in rows]

        current = graph['class']['qualified_name']

        def can_extend(name):
            seen = {current}
            while name:
                if name in seen:
                    return False
                seen.add(name)
                name = facts.get(name, {}).get('base')
            return True

        classes = {}
        for name, fact in sorted(facts.items()):
            if not (fact['selectable'] or fact.get('generic')):
                continue
            signature = fact['signature']
            classes[name] = {'summary': fact['summary'], 'extendable': fact['extendable'] and can_extend(name),
                             'generic': fact['generic'], 'current': name == current,
                             'interfaces': sorted(fact['implements']),
                             'inputs': ports(signature['geometry_inputs'] + signature['value_inputs']),
                             'outputs': ports(signature['outputs'])}
        nodes = graph['nodes']
        aliases = {row['display_name']: row['construction_name'] for row in nodes
                   if row['kind'] == 'Module' and re.fullmatch(r'algorithm\.\w+', row['symbol_path'])}
        inputs = ports({'name': row['display_name'], 'type': row['mt_type']} for row in nodes
                       if row['kind'] == 'Port' and row['section'] == 'methodSignature'
                       and row['direction'] in {'Input', 'ValueInput', 'StaticInput'})
        configuration = ports({'name': row['display_name'], 'type': row['mt_type']} for row in nodes
                              if row['kind'] == 'Parameter' and row['section'] == 'configuration')
        slots = self._slot_choices(graph, facts, relative)
        for slot in slots:
            fields = facts.get(slot['interface'], {}).get('fields', [])
            slot.update({side + 's': ports({'name': row['id'], 'type': row['type']} for row in fields
                                          if row['direction'] == side) for side in ('input', 'output')})
        interfaces = {name: {'summary': fact['summary'], 'fields': fact['fields']}
                      for name, fact in facts.items()
                      if fact['method_interfaces'] == 1 and any(field['direction'] == 'output' for field in fact['fields'])
                      and len({field['id'] for field in fact['fields']}) == len(fact['fields'])}
        bindings = {row['target_element_id']: row['expression_text'] for row in graph['bindings']
                    if row['kind'] in {'ParameterSource', 'OutputSource'}}
        signature_sources = {row['display_name']: {'type': row['mt_type'], 'source': bindings[row['element_id']]}
                             for row in nodes if row['section'] == 'methodSignature' and row['element_id'] in bindings}
        return {'classes': classes, 'interfaces': interfaces, 'signature_sources': signature_sources,
                'aliases': aliases, 'inputs': inputs, 'configuration': configuration, 'slots': slots}

    def visualization_graph(self, relative):
        """Inspect any library MT file without adding its project to the agent index."""
        path = source_path(self.root, relative)
        relative = path.relative_to(self.root).as_posix()
        parts = path.relative_to(self.root).parts
        if parts[0] == 'Standard Library':
            scope = 'standard'
            folders = [('standard', self.root / 'Standard Library')]
        elif parts[0] == 'User Library' and len(parts) >= 3:
            folder = self.root / 'User Library' / parts[1]
            scope = project_details(self.root, folder)['project_id']
            folders = [('standard', self.root / 'Standard Library'), (scope, folder)]
        else:
            raise ValueError('Choose a Standard or User Library MT file')
        definitions = {}
        for definition_scope, folder in folders:
            if not folder.is_dir() or folder.is_symlink() or not folder.resolve().is_relative_to(self.root):
                continue
            for candidate in folder.rglob('*.mt'):
                if candidate.is_symlink() or not candidate.resolve().is_relative_to(folder.resolve()):
                    continue
                definitions[(definition_scope, qualified_name(self.root, candidate))] = (candidate, content_hash(read_source(candidate)))
        name = qualified_name(self.root, path)
        if (scope, name) not in definitions:
            raise ValueError('MT file is not available for visualization')
        definitions = self.definition_dependencies(definitions)
        source = read_source(path)
        source_set_hash = identity(*sorted(s + ':' + n + ':' + value[1] for (s, n), value in definitions.items()))
        details = class_details(source, scope, name, path.stem)
        class_id = details['class_id']
        revision_id = identity(class_id, content_hash(source), source_set_hash, INDEX_VERSION, 'visualization')
        with closing(sqlite3.connect(':memory:')) as con:
            con.row_factory = sqlite3.Row
            con.execute('PRAGMA foreign_keys=ON')
            con.executescript(SCHEMA)
            con.execute('''INSERT INTO mt_class(project_id,class_id,qualified_name,display_name,domain,source_path,current_revision_id)
                VALUES(?,?,?,?,?,?,?)''', (scope, class_id, name, details['display_name'], name.split('.')[0], relative, revision_id))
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

    def library_map(self, source_overrides=None):
        """Resolve authored module references across library files without indexing projects."""
        from mt_class_features import ClassResolver, authored_dependencies
        files = {}
        for path in self.root.rglob('*.mt'):
            if path.is_symlink() or not path.resolve().is_relative_to(self.root):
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
        source_overrides = source_overrides or {}
        resolver = ClassResolver(self.root, self.root.rglob('*.mt'), source_overrides)
        for (scope, _), (relative, path) in files.items():
            try:
                source = source_overrides[relative] if relative in source_overrides else read_source(path)
                record = parse_mt(path, self.root, source=source, resolver=resolver)
                elements, _, _ = extract(source, record)
            except (ValueError, IndexError, OSError, UnicodeError):
                if relative in source_overrides:
                    continue
                # A broken consumer can still contain an authored dependency.
                try:
                    source = read_source(path)
                    names = authored_dependencies(source)
                    names.update(re.findall(r'\b(?:module|method)\s+([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)',
                                            mask(source)))
                except (ValueError, OSError):
                    continue
                for name in names:
                    target = files.get((scope, name)) or files.get(('standard', name))
                    if target:
                        links[relative, target[0], 'Uses'] = 1
                continue
            slot_modules = {element['parent_path'] for element in elements if element['kind'] == 'SlotInterface'}
            for element in elements:
                name = element.get('construction_name')
                if not name:
                    continue
                target = files.get((scope, name)) or files.get(('standard', name))
                if target is None and element['kind'] in {'BaseClass', 'SlotInterface', 'DefaultClass', 'ImplementedInterface'}:
                    candidates = [value for (_, cls), value in files.items() if cls == name]
                    if len(candidates) == 1:
                        target = candidates[0]
                if target is None:
                    unresolved[relative] = unresolved.get(relative, 0) + 1
                    continue
                kind = {'BaseClass': 'Extends', 'SlotInterface': 'ConstrainedBy', 'ImplementedInterface': 'Implements',
                        'DefaultClass': 'DefaultImplementation'}.get(element['kind'], 'Uses')
                if element['symbol_path'] in slot_modules:
                    slot = record.get('class_features', {}).get('slots', {}).get(element['display_name'])
                    if slot and slot['default'] != slot['selected']:
                        kind = 'Redeclares'
                key = (relative, target[0], kind)
                links[key] = links.get(key, 0) + 1
        return {'links': [{'source_path': source, 'target_path': target, 'count': count,
                           **({'kind': kind} if kind != 'Uses' else {})}
                          for (source, target, kind), count in sorted(links.items())],
                'unresolved': unresolved}

    def source_set_hash(self, project, relative=None, source_override=None):
        values=[]
        paths = self.allowed_paths(project)
        project = self.project_scope(project)
        for path in paths:
            p=self.root/path;scope='standard' if path.startswith('Standard Library/') else project
            source=source_override if path==relative and source_override is not None else read_source(p)
            values.append(scope+':'+qualified_name(self.root,p)+':'+content_hash(source))
        return identity(*sorted(values))

    def producers(self, project, output_type):
        from recipe_contract import MT_INPUT_TYPES
        from kg2_methods import OUTPUT_TYPE_COMPATIBILITY
        project = self.project_scope(project)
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


_INDEXES = {}
_INDEX_LOCK = threading.Lock()


def knowledge_index(root):
    root = str(Path(root).resolve())
    with _INDEX_LOCK:
        return _INDEXES.setdefault(root, KnowledgeIndex(root))
