import copy
import importlib.util
import json
import shutil
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from studio_server import StudioHandler

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = '03Geometry/09Examples/01PointAndLine/PointLineExample.mt'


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
        request = Request(self.base + path, data=json.dumps(data).encode() if data is not None else None,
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
        status, created = self.request('/api/library/create', {'source_path': 'UserClasses/NewUserModel.mt', 'source': source})
        self.assertEqual(status, 200)
        self.assertEqual(created['entry']['name'], 'NewUserModel')
        for path in ('UserClasses/NewUserModel.mt', '../NewUserModel.mt'):
            status, _ = self.request('/api/library/create', {'source_path': path, 'source': source})
            self.assertEqual(status, 400)

    def test_extracted_class_is_local_and_saved_caller_survives_reload(self):
        _, original = self.request('/api/library/workspace?path=' + EXAMPLE)
        status, group = self.request('/api/library/classes/extract', {'source_path': EXAMPLE, 'class_name': 'Pair',
            'source': original['source'], 'content_hash': original['content_hash'],
            'geometry': original['geometry'], 'recipe': original['recipe'], 'node_ids': ['geometry_start_point', 'geometry_end_point']})
        self.assertEqual(status, 200, group)
        self.assertEqual(Path(group['source_path']).parent, Path(EXAMPLE).parent)
        self.assertNotEqual(group['workspace']['content_hash'], original['content_hash'])
        _, reloaded = self.request('/api/library/workspace?path=' + EXAMPLE)
        self.assertEqual(len(reloaded['recipe']['composites']), 1)
        status, evaluated = self.request('/api/library/evaluate', {'source_path': EXAMPLE, 'source': reloaded['source']})
        self.assertEqual(status, 200)
        self.assertEqual((len(evaluated['wireframe']['points']), len(evaluated['wireframe']['edges'])), (2, 1))

    def test_extraction_rolls_back_new_class_when_caller_cannot_be_projected(self):
        _, original = self.request('/api/library/workspace?path=' + EXAMPLE)
        source = original['source'].replace('geometryObjects {', 'geometryObjects {\n    // Keep this source comment.', 1)
        status, response = self.request('/api/library/classes/extract', {'source_path': EXAMPLE,
            'class_name': 'RolledBackPair', 'source': source, 'content_hash': original['content_hash'],
            'geometry': original['geometry'], 'recipe': original['recipe'],
            'node_ids': ['geometry_start_point', 'geometry_end_point']})
        self.assertEqual(status, 400, response)
        self.assertIn('cannot safely rewrite', response['error'])
        self.assertFalse((self.root / 'library' / Path(EXAMPLE).parent / 'RolledBackPair.mt').exists())
        self.assertEqual((self.root / 'library' / EXAMPLE).read_text(encoding='utf-8'), original['source'])

    def test_no_ai_database_or_external_source_endpoints(self):
        for path in ['/api/designs/import/cpacs-wing', '/api/designs/propose', '/api/design/example/chat/messages',
                     '/api/design/example/architecture/approve', '/api/design/example/recipe/component/body/auto-bind']:
            self.assertEqual(self.request(path, {})[0], 404)
        for name in ['studio_agent', 'studio_chat', 'generate_kg1', 'semantic_role_classifier', 'kg1_store', 'kg2_store']:
            self.assertIsNone(importlib.util.find_spec(name), name)
