from __future__ import annotations
import json
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from studio_library import library_inventory, library_source
from studio_server import StudioHandler
ROOT = Path(__file__).resolve().parents[1]

class StudioLibraryTests(unittest.TestCase):

    def test_inventory_includes_methods_examples_and_physical_definitions(self):
        entries = {entry['name']: entry for entry in library_inventory(ROOT / 'model_library')}
        self.assertEqual(entries['PointXYZ']['kind'], 'Method')
        self.assertEqual(entries['PointXYZ']['qualified_name'], 'Geometry.Points.PointXYZ')
        self.assertEqual(entries['PointXYZ']['method_signature']['output']['type'], 'Point')
        self.assertEqual(len(entries['PointXYZ']['parameters']), 3)
        self.assertEqual(entries['PointLineExample']['kind'], 'Example')
        physical_wing = next((entry for entry in library_inventory(ROOT / 'model_library') if entry['source_path'] == 'Standard Library/Engineering/02Aircraft/Wing.mt'))
        self.assertEqual(physical_wing['kind'], 'Definition')
        self.assertEqual(entries['PointInterface']['kind'], 'Interface')
        self.assertTrue(all((not entry['parse_error'] for entry in entries.values())))

    def test_source_matches_file_and_read_operations_do_not_modify_it(self):
        root = ROOT / 'model_library'
        relative = 'Standard Library/Geometry/02Points/PointXYZ.mt'
        before = (root / relative).read_bytes()
        source = library_source(root, relative)
        self.assertEqual(source['source'], (root / relative).read_text(encoding='utf-8'))
        self.assertEqual(source['entry']['source_path'], relative)
        self.assertEqual(len(source['content_hash']), 64)
        library_inventory(root)
        self.assertEqual((root / relative).read_bytes(), before)

    def test_invalid_source_paths_are_rejected(self):
        root = ROOT / 'model_library'
        for path in ('', '../README.md', '../studio_server.py', 'README.md', 'missing.mt', str(ROOT / 'model_library/Standard Library/Geometry/02Points/PointXYZ.mt')):
            with self.subTest(path=path), self.assertRaises(ValueError):
                library_source(root, path)

    def test_parse_failure_does_not_hide_source_from_review(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'Unsupported.mt').write_text('kind: ProductInstance\n', encoding='utf-8')
            entries = library_inventory(root)
            self.assertEqual(entries[0]['kind'], 'Unparsed')
            self.assertIn('missing MT declaration', entries[0]['parse_error'])
            self.assertEqual(library_source(root, 'Unsupported.mt')['source'], (root / 'Unsupported.mt').read_bytes().decode('utf-8'))

class StudioLibraryHTTPTests(unittest.TestCase):

    def setUp(self):

        class ReadOnlyHandler(StudioHandler):
            library_root = ROOT / 'model_library'
            kg2_store = SimpleNamespace(load_catalog=lambda: None)

            def log_message(self, format, *args):
                pass
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), ReadOnlyHandler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f'http://127.0.0.1:{self.server.server_port}'

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def request(self, path, method='GET'):
        request = Request(self.base + path, method=method, data=None if method == 'GET' else b'{}')
        try:
            response = urlopen(request, timeout=5)
        except HTTPError as error:
            response = error
        with response:
            return (response.status, json.loads(response.read()))

    def test_inventory_and_source_endpoints(self):
        status, inventory = self.request('/api/library')
        self.assertEqual(status, 200)
        entry = next((item for item in inventory['entries'] if item['name'] == 'PointLineExample'))
        status, source = self.request('/api/library/source?' + urlencode({'path': entry['source_path']}))
        self.assertEqual(status, 200)
        self.assertIn('MT PointLineExample {', source['source'])

    def test_http_paths_cannot_escape_library(self):
        status, error = self.request('/api/library/source?' + urlencode({'path': '../studio_server.py'}))
        self.assertEqual(status, 400)
        self.assertIn('inside the library', error['error'])

    def test_source_has_no_write_endpoint(self):
        status, _ = self.request('/api/library/source', method='PUT')
        self.assertEqual(status, 404)
if __name__ == '__main__':
    unittest.main()
