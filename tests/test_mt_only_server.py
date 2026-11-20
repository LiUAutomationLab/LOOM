import copy
import importlib.util
import json
import re
import shutil
import sqlite3
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

from studio_server import StudioHandler
from mt_source_document import read_source
from mt_knowledge import KnowledgeIndex

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = 'User Library/old/Examples/Geometry/01PointAndLine/PointLineExample.mt'
CPACS = '<cpacs><vehicles><aircraft><model><wings><wing uID="W"><sections><section uID="S"><elements><element uID="E"><airfoilUID>A</airfoilUID></element></elements></section></sections></wing></wings></model></aircraft></vehicles><profiles><wingAirfoils><wingAirfoil uID="A"><pointList><x>0;1</x></pointList></wingAirfoil></wingAirfoils></profiles></cpacs>'


class MTOnlyServerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        shutil.copytree(ROOT / 'model_library', self.root / 'library')
        class Handler(StudioHandler):
            def log_message(self, *args): pass
        Handler.library_root = self.root / 'library'
        Handler.static_root = self.root / 'static'
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f'http://127.0.0.1:{self.server.server_port}'

    def tearDown(self):
        self.server.shutdown(); self.server.server_close(); self.thread.join(); self.temp.cleanup()

    def request(self, path, data=None):
        request = Request(self.base + quote(path, safe='/?=&%'), data=json.dumps(data).encode() if data is not None else None,
                          headers={'Content-Type': 'application/json'})
        try: response = urlopen(request, timeout=15)
        except HTTPError as error: response = error
        with response: return response.status, json.loads(response.read())

    def test_workspace_evaluation_save_and_no_database(self):
        status, original = self.request('/api/library/workspace?path=' + EXAMPLE)
        self.assertEqual(status, 200)
        status, evaluated = self.request('/api/library/evaluate', {'source_path': EXAMPLE, 'source': original['source']})
        self.assertEqual(status, 200)
        self.assertEqual((len(evaluated['wireframe']['points']), len(evaluated['wireframe']['edges'])), (2, 1))
        positions = {'geometry_start_point': {'x': 120, 'y': 240}}
        status, saved = self.request('/api/library/save', {'source_path': EXAMPLE, 'source': original['source'],
            'content_hash': original['content_hash'], 'node_positions': positions})
        self.assertEqual(status, 200)
        self.assertEqual(saved['layout_positions']['geometry_start_point'], positions['geometry_start_point'])
        self.assertFalse(list(self.root.rglob('*.db')))
        status, _ = self.request('/api/library/save', {'source_path': EXAMPLE, 'source': original['source'], 'content_hash': original['content_hash']})
        self.assertEqual(status, 400, 'Stale saves must not overwrite the file')

    def test_new_user_file_and_invalid_paths(self):
        _, original = self.request('/api/library/source?path=' + EXAMPLE)
        source = original['source'].replace('MT PointLineExample', 'MT NewUserModel', 1)
        self.assertEqual(self.request('/api/library/projects', {'name': 'TestProject'})[0], 200)
        path = 'User Library/TestProject/NewUserModel.mt'
        status, created = self.request('/api/library/create', {'source_path': path, 'source': source})
        self.assertEqual(status, 200)
        self.assertEqual(created['entry']['name'], 'NewUserModel')
        for invalid in (path, '../NewUserModel.mt'):
            status, _ = self.request('/api/library/create', {'source_path': invalid, 'source': source})
            self.assertEqual(status, 400)
        without_frame = source.replace('MT NewUserModel', 'MT NoFrame', 1)
        without_frame = re.sub(r'\bframe CoordinateFrame \w+ \{[^{}]*\}', '', without_frame, count=1)
        status, response = self.request('/api/library/create', {'source_path': 'User Library/TestProject/NoFrame.mt', 'source': without_frame})
        self.assertEqual(status, 400, response)
        self.assertIn('exactly one local CoordinateFrame', response['error'])

    def test_new_mt_file_creates_matching_project_and_library(self):
        _, original = self.request('/api/library/source?path=' + EXAMPLE)
        source = original['source'].replace('MT PointLineExample', 'MT TestNewModel', 1)
        path = 'User Library/TestNewModel/TestNewModel.mt'
        status, created = self.request('/api/library/create', {
            'source_path': path, 'source': source, 'create_project': True,
        })
        self.assertEqual(status, 200, created)
        path = created['entry']['source_path']
        project_folder = Path(path).parent
        self.assertRegex(project_folder.name, r'^TestNewModel__[0-9a-f]{32}$')
        self.assertTrue((self.root / 'library' / path).is_file())
        self.assertTrue((self.root / 'library' / project_folder / 'library').is_dir())
        self.assertIn(project_folder.name, self.request('/api/library')[1]['projects'])
        bad_source = source.replace('MT TestNewModel', 'MT Broken', 1)
        bad_source = re.sub(r'\bframe CoordinateFrame \w+ \{[^{}]*\}', '', bad_source, count=1)
        status, _ = self.request('/api/library/create', {
            'source_path': 'User Library/Broken/Broken.mt', 'source': bad_source, 'create_project': True,
        })
        self.assertEqual(status, 400)
        self.assertFalse((self.root / 'library' / 'User Library/Broken').exists())

    def test_new_project_and_cpacs_import_create_real_mt_file(self):
        status, created = self.request('/api/library/projects', {'name': 'FlightDemo'})
        self.assertEqual(status, 200)
        self.assertEqual(created['path'], 'User Library/FlightDemo__' + created['project_id'])
        self.assertTrue((self.root / 'library' / created['path']).is_dir())
        self.assertTrue((self.root / 'library' / created['path'] / 'library').is_dir())
        self.assertIn(created['name'], self.request('/api/library')[1]['projects'])
        status, imported = self.request('/api/library/import/cpacs', {
            'project': 'FlightDemo', 'class_name': 'Skeleton', 'source_name': 'wing.xml', 'xml': CPACS,
        })
        self.assertEqual(status, 200, imported)
        self.assertEqual(imported['counts'], {'wings': 1, 'fuselages': 0, 'points': 2, 'lines': 1})
        path = self.root / 'library' / imported['source_path']
        self.assertTrue(path.is_file())
        self.assertIn('module Geometry.Points.PointXYZ', path.read_text(encoding='utf-8'))
        status, workspace = self.request('/api/library/workspace?path=' + imported['source_path'])
        self.assertEqual(status, 200, workspace)
        self.assertEqual((len(workspace['geometry']['wireframe']['points']), len(workspace['geometry']['wireframe']['edges'])), (2, 1))
        self.assertEqual(self.request('/api/library/import/cpacs', {
            'project': 'FlightDemo', 'class_name': 'Skeleton', 'source_name': 'wing.xml', 'xml': CPACS,
        })[0], 400)
        self.assertEqual(self.request('/api/library/projects', {'name': '../escape'})[0], 400)

    def test_cpacs_import_creates_own_project_by_default(self):
        status, imported = self.request('/api/library/import/cpacs', {
            'class_name': 'TestImportedWing', 'source_name': 'wing.xml', 'xml': CPACS,
        })
        self.assertEqual(status, 200, imported)
        self.assertRegex(imported['source_path'], r'^User Library/TestImportedWing__[0-9a-f]{32}/TestImportedWing\.mt$')
        self.assertEqual(imported['created_project'], Path(imported['source_path']).parent.name)
        self.assertTrue((self.root / 'library' / imported['source_path']).is_file())
        self.assertTrue((self.root / 'library' / Path(imported['source_path']).parent / 'library').is_dir())
        status, _ = self.request('/api/library/import/cpacs', {
            'class_name': 'TestImportedWing', 'source_name': 'wing.xml', 'xml': CPACS,
        })
        self.assertEqual(status, 400)

    def test_duplicate_display_names_preserve_mt_bindings_and_identity(self):
        _, first = self.request('/api/library/projects', {'name': 'Student Wing'})
        _, second = self.request('/api/library/projects', {'name': 'Student Wing'})
        self.assertNotEqual(first['project_id'], second['project_id'])
        self.assertNotEqual(first['path'], second['path'])
        self.assertEqual(first['display_name'], second['display_name'])
        self.assertTrue((self.root / 'library' / first['path'] / '.loom-project.json').is_file())

        source = '''MT Baseline {
          descriptor { usage Template; }
          methodSignature { output Line line source algorithm.axis.line; }
          algorithm { module Geometry.Curves.LineAlongX axis; axis.length = 3 m; }
        }'''
        path = first['path'] + '/Baseline.mt'
        request = {'source_path': path, 'source': source, 'allow_duplicate': True}
        status, original = self.request('/api/library/create', request)
        self.assertEqual(status, 200, original)
        status, duplicate = self.request('/api/library/create', {**request, 'source': original['source']})
        self.assertEqual(status, 200, duplicate)
        self.assertNotEqual(original['entry']['class_id'], duplicate['entry']['class_id'])
        self.assertEqual(duplicate['entry']['display_name'], 'Baseline')
        self.assertEqual(duplicate['entry']['name'], 'Baseline_2')
        self.assertEqual(duplicate['entry']['project_id'], first['project_id'])

        caller = first['path'] + '/Caller.mt'
        caller_source = source.replace('MT Baseline', 'MT Caller').replace(
            'Geometry.Curves.LineAlongX axis; axis.length = 3 m;', first['name'] + '.Baseline axis;')
        status, caller_before = self.request('/api/library/create', {'source_path': caller, 'source': caller_source})
        self.assertEqual(status, 200, caller_before)
        self.assertFalse(caller_before.get('compilation_error'))
        index = KnowledgeIndex(self.root / 'library', self.root / 'index')
        before = index.graph(first['project_id'], path)
        chat_payload = {'project': first['project_id'], 'source_path': path}
        status, chat = self.request('/api/chat/message', {
            **chat_payload, 'message': 'Inspect this model', 'action': 'inspect', 'model': '',
        })
        self.assertEqual(status, 200, chat)
        self.assertEqual(chat['context']['class_id'], original['entry']['class_id'])

        rename = {'source_path': path, 'content_hash': original['content_hash'], 'display_name': 'Main axis'}
        status, renamed = self.request('/api/library/rename', rename)
        self.assertEqual(status, 200, renamed)
        self.assertIn('classId "' + original['entry']['class_id'] + '"', renamed['source'])
        self.assertIn('displayName "Main axis";', renamed['source'])
        self.assertEqual(self.request('/api/library/rename', rename)[0], 400)
        status, project = self.request('/api/library/rename', {'project_id': first['project_id'], 'display_name': 'Demo Wing'})
        self.assertEqual(status, 200, project)
        self.assertEqual(project['root_path'], first['path'])
        after = index.graph(first['name'], path)
        self.assertEqual(after['project_id'], first['project_id'])
        self.assertEqual(after['class']['class_id'], before['class']['class_id'])
        self.assertEqual(after['class']['display_name'], 'Main axis')
        root = next(node for node in after['nodes'] if node['symbol_path'] == '@class')
        self.assertEqual(root['element_id'], before['class']['class_id'])
        self.assertEqual(root['display_name'], 'Main axis')
        rebuilt = KnowledgeIndex(self.root / 'library', self.root / 'rebuilt').graph(first['project_id'], path)
        self.assertEqual(rebuilt['class']['class_id'], after['class']['class_id'])
        self.assertEqual(index.visualization_graph(path)['class']['class_id'], after['class']['class_id'])
        status, history = self.request('/api/chat/history', {**chat_payload, 'thread_id': chat['thread_id']})
        self.assertEqual(status, 200, history)
        self.assertEqual(history['turns'][0]['question'], 'Inspect this model')
        self.assertEqual(self.request('/api/chat/history', {
            **chat_payload, 'source_path': duplicate['entry']['source_path'], 'thread_id': chat['thread_id'],
        })[0], 400)

        status, caller_after = self.request('/api/library/workspace?path=' + caller)
        self.assertEqual(status, 200, caller_after)
        self.assertEqual(caller_after['source'], caller_before['source'])
        status, evaluated = self.request('/api/library/evaluate', {'source_path': caller, 'source': caller_after['source']})
        self.assertEqual(status, 200, evaluated)
        self.assertTrue(evaluated['wireframe']['edges'])
        self.assertEqual(self.request('/api/knowledge/graph', {'project': second['project_id'], 'source_path': path})[0], 400)

        status, saved = self.request('/api/library/save', {'source_path': path,
            'source': source.replace('3 m', '4 m'), 'content_hash': renamed['content_hash']})
        self.assertEqual(status, 200, saved)
        self.assertEqual(saved['entry']['class_id'], original['entry']['class_id'])
        self.assertEqual(saved['entry']['display_name'], 'Main axis')

        duplicate_path = duplicate['entry']['source_path']
        old_duplicate = index.graph(first['project_id'], duplicate_path)
        # Reproduce the pre-identity schema with its existing class and revision data.
        db = sqlite3.connect(index.user_db)
        try:
            schema = db.execute("SELECT sql FROM sqlite_master WHERE name='mt_class'").fetchone()[0]
            old_table = schema.replace('mt_class', 'old_mt_class', 1).rstrip()[:-1] + ', UNIQUE(project_id,qualified_name))'
            db.executescript(f'''BEGIN IMMEDIATE;
                {old_table};
                INSERT INTO old_mt_class SELECT * FROM mt_class;
                DROP TABLE mt_class;
                ALTER TABLE old_mt_class RENAME TO mt_class;
                COMMIT;''')
        finally:
            db.close()
        self.assertEqual(self.request('/api/library/delete', {'source_path': duplicate_path, 'content_hash': duplicate['content_hash']})[0], 200)
        status, recreated = self.request('/api/library/create', {
            'source_path': duplicate_path, 'source': source.replace('MT Baseline', 'MT Baseline_2'),
        })
        self.assertEqual(status, 200, recreated)
        current = index.graph(first['project_id'], duplicate_path)
        self.assertNotEqual(current['class']['class_id'], old_duplicate['class']['class_id'])
        with index.db(True) as db:
            self.assertEqual(db.execute('SELECT active FROM mt_class WHERE class_id=?',
                                       (old_duplicate['class']['class_id'],)).fetchone()[0], 0)
            self.assertTrue(db.execute('SELECT 1 FROM mt_revision WHERE revision_id=?',
                                       (old_duplicate['revision']['revision_id'],)).fetchone())
            self.assertFalse(db.execute('PRAGMA foreign_key_check').fetchall())

    def test_legacy_project_and_class_keep_their_ids_when_renamed(self):
        relative = 'User Library/WingTutorial/AirfoilSection.mt'
        status, original = self.request('/api/library/source?path=' + relative)
        self.assertEqual(status, 200, original)
        root = self.root / 'library'
        manifest = root / 'User Library/WingTutorial/.loom-project.json'
        self.assertFalse(manifest.exists())
        self.assertNotIn('classId', original['source'])
        project_id = original['entry']['project_id']
        status, project = self.request('/api/library/rename', {
            'project_id': project_id, 'display_name': 'Wing Tutorial',
        })
        self.assertEqual(status, 200, project)
        self.assertEqual(project['project_id'], project_id)
        self.assertEqual(json.loads(manifest.read_text(encoding='utf-8'))['project_id'], project_id)
        status, renamed = self.request('/api/library/rename', {
            'source_path': relative, 'content_hash': original['content_hash'], 'display_name': 'Airfoil section',
        })
        self.assertEqual(status, 200, renamed)
        self.assertEqual(renamed['entry']['class_id'], original['entry']['class_id'])
        self.assertEqual(renamed['entry']['source_path'], relative)
        self.assertIn('classId "' + original['entry']['class_id'] + '";', read_source(root / relative))

    def test_delete_user_file_keeps_project_and_rejects_stale_or_standard_files(self):
        _, original = self.request('/api/library/source?path=' + EXAMPLE)
        source = original['source'].replace('MT PointLineExample', 'MT TestDeleteModel', 1)
        path = 'User Library/TestDeleteModel/TestDeleteModel.mt'
        status, created = self.request('/api/library/create', {
            'source_path': path, 'source': source, 'create_project': True,
        })
        self.assertEqual(status, 200)
        path = created['entry']['source_path']
        status, _ = self.request('/api/library/delete', {'source_path': path, 'content_hash': 'stale'})
        self.assertEqual(status, 400)
        self.assertTrue((self.root / 'library' / path).is_file())
        _, file = self.request('/api/library/source?path=' + path)
        status, deleted = self.request('/api/library/delete', {
            'source_path': path, 'content_hash': file['content_hash'],
        })
        self.assertEqual(status, 200, deleted)
        self.assertFalse((self.root / 'library' / path).exists())
        self.assertTrue((self.root / 'library' / Path(path).parent / 'library').is_dir())
        self.assertIn(Path(path).parent.name, self.request('/api/library')[1]['projects'])
        standard='Standard Library/Geometry/02Points/PointXYZ.mt'
        _, standard_source=self.request('/api/library/source?path='+standard)
        status, _ = self.request('/api/library/delete', {
            'source_path': standard, 'content_hash': standard_source['content_hash'],
        })
        self.assertEqual(status, 400)
        self.assertTrue((self.root / 'library' / EXAMPLE).is_file())

    def test_delete_referenced_library_class_is_blocked(self):
        path = 'User Library/old/DescriptorReview/library/ds.mt'
        _, file = self.request('/api/library/source?path=' + path)
        status, response = self.request('/api/library/delete', {
            'source_path': path, 'content_hash': file['content_hash'],
        })
        self.assertEqual(status, 400)
        self.assertIn('RibFrameRectangles.mt', response['error'])
        self.assertTrue((self.root / 'library' / path).is_file())

    def test_delete_empty_and_nonempty_user_folders(self):
        self.assertEqual(self.request('/api/library/projects', {'name': 'FolderDemo'})[0], 200)
        library = 'User Library/FolderDemo/library'
        _, empty = self.request('/api/library/folder?path=' + library)
        self.assertEqual((empty['mt_file_count'], empty['other_file_count']), (0, 0))
        status, _ = self.request('/api/library/folder/delete', {
            'source_path': library, 'content_hash': empty['content_hash'], 'confirm_name': 'library',
        })
        self.assertEqual(status, 200)
        self.assertFalse((self.root / 'library' / library).exists())
        self.assertTrue((self.root / 'library/User Library/FolderDemo').is_dir())
        self.assertNotIn(library, self.request('/api/library')[1]['folders'])
        _, original = self.request('/api/library/source?path=' + EXAMPLE)
        source = original['source'].replace('MT PointLineExample', 'MT FolderModel', 1)
        path = 'User Library/FolderDemo/FolderModel.mt'
        self.assertEqual(self.request('/api/library/create', {'source_path': path, 'source': source})[0], 200)
        _, stale = self.request('/api/library/folder?path=User Library/FolderDemo')
        (self.root / 'library/User Library/FolderDemo/notes.txt').write_text('keep until confirmed', encoding='utf-8')
        status, _ = self.request('/api/library/folder/delete', {
            'source_path': 'User Library/FolderDemo', 'content_hash': stale['content_hash'], 'confirm_name': 'FolderDemo',
        })
        self.assertEqual(status, 400)
        self.assertTrue((self.root / 'library' / path).is_file())
        _, current = self.request('/api/library/folder?path=User Library/FolderDemo')
        self.assertEqual((current['mt_file_count'], current['other_file_count']), (1, 1))
        status, _ = self.request('/api/library/folder/delete', {
            'source_path': 'User Library/FolderDemo', 'content_hash': current['content_hash'], 'confirm_name': 'wrong',
        })
        self.assertEqual(status, 400)
        status, deleted = self.request('/api/library/folder/delete', {
            'source_path': 'User Library/FolderDemo', 'content_hash': current['content_hash'], 'confirm_name': 'FolderDemo',
        })
        self.assertEqual(status, 200, deleted)
        self.assertFalse((self.root / 'library/User Library/FolderDemo').exists())
        self.assertNotIn('FolderDemo', self.request('/api/library')[1]['projects'])

    def test_delete_folder_blocks_external_references_and_standard_library(self):
        folder = 'User Library/old/DescriptorReview/library'
        _, manifest = self.request('/api/library/folder?path=' + folder)
        status, response = self.request('/api/library/folder/delete', {
            'source_path': folder, 'content_hash': manifest['content_hash'], 'confirm_name': 'library',
        })
        self.assertEqual(status, 400)
        self.assertIn('RibFrameRectangles.mt', response['error'])
        self.assertTrue((self.root / 'library' / folder).is_dir())
        for path in ('User Library', 'Standard Library/Geometry', 'User Library/../Standard Library'):
            self.assertEqual(self.request('/api/library/folder?path=' + path)[0], 400)

    def test_extracted_class_is_local_and_saved_caller_survives_reload(self):
        _, original = self.request('/api/library/workspace?path=' + EXAMPLE)
        status, group = self.request('/api/library/classes/extract', {'source_path': EXAMPLE, 'class_name': 'Pair',
            'source': original['source'], 'content_hash': original['content_hash'],
            'geometry': original['geometry'], 'recipe': original['recipe'], 'node_ids': ['geometry_start_point', 'geometry_end_point']})
        self.assertEqual(status, 200, group)
        self.assertEqual(Path(group['source_path']).parent, Path('User Library/old/Examples/library'))
        self.assertNotEqual(group['workspace']['content_hash'], original['content_hash'])
        _, reloaded = self.request('/api/library/workspace?path=' + EXAMPLE)
        self.assertEqual(len(reloaded['recipe']['composites']), 1)
        status, evaluated = self.request('/api/library/evaluate', {'source_path': EXAMPLE, 'source': reloaded['source']})
        self.assertEqual(status, 200)
        self.assertEqual((len(evaluated['wireframe']['points']), len(evaluated['wireframe']['edges'])), (2, 1))

    def test_rib_rail_group_creates_project_library_class(self):
        origin = 'User Library/old/DescriptorReview/RibFrameRectangles.mt'
        shutil.copy2(ROOT / 'tests' / 'fixtures' / 'RibFrameRectangles.unreused.mt',
                     self.root / 'library' / origin)
        _, original = self.request('/api/library/workspace?path=' + origin)
        symbols = {'rail4_topLeft', 'rail4_topRight', 'rail4_baseRight', 'rail4_baseLeft'}
        selected = [row['id'] for row in original['geometry']['geometry_objects']
                    if row.get('definition', {}).get('mt_symbol') in symbols]
        self.assertEqual(len(selected), 4)
        status, result = self.request('/api/library/group', {
            'source_path': origin, 'name': 'Rail4Reusable', 'source': original['source'],
            'content_hash': original['content_hash'], 'object_ids': selected,
        })
        self.assertEqual(status, 200, result)
        self.assertTrue((self.root / 'library' / result['source_path']).is_file())
        self.assertEqual(result['source_path'], 'User Library/old/DescriptorReview/library/Rail4Reusable.mt')
        _, reloaded = self.request('/api/library/workspace?path=' + origin)
        self.assertIn('DescriptorReview.library.Rail4Reusable', reloaded['source'])
        self.assertIn('ribgroup', reloaded['source'])
        self.assertIn('rgr', reloaded['source'])
        self.assertEqual(len(reloaded['geometry']['wireframe']['edges']), len(original['geometry']['wireframe']['edges']))

    def test_extraction_rolls_back_new_class_when_caller_cannot_be_projected(self):
        _, original = self.request('/api/library/workspace?path=' + EXAMPLE)
        source = original['source'].replace('geometry {', 'geometry {\n    // Keep this source comment.', 1)
        status, response = self.request('/api/library/classes/extract', {'source_path': EXAMPLE,
            'class_name': 'RolledBackPair', 'source': source, 'content_hash': original['content_hash'],
            'geometry': original['geometry'], 'recipe': original['recipe'],
            'node_ids': ['geometry_start_point', 'geometry_end_point']})
        self.assertEqual(status, 400, response)
        self.assertIn('cannot safely rewrite', response['error'])
        self.assertFalse((self.root / 'library' / Path(EXAMPLE).parent / 'RolledBackPair.mt').exists())
        self.assertEqual(read_source(self.root / 'library' / EXAMPLE), original['source'])

    def test_legacy_product_agent_endpoints_remain_removed(self):
        for path in ['/api/designs/import/cpacs-wing', '/api/designs/propose', '/api/design/example/chat/messages',
                     '/api/design/example/architecture/approve', '/api/design/example/recipe/component/body/auto-bind']:
            self.assertEqual(self.request(path, {})[0], 404)
        for name in ['studio_agent', 'generate_kg1', 'semantic_role_classifier', 'kg1_store', 'kg2_store']:
            self.assertIsNone(importlib.util.find_spec(name), name)
        self.assertIsNotNone(importlib.util.find_spec('studio_chat'))
        status, chat = self.request('/api/chat/status')
        self.assertEqual(status, 200)
        self.assertTrue(chat['read_only'])
