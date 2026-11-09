"""Acceptance tests for the shipped lessons, KG evidence and agent activity."""
import json
import shutil
import tempfile
import threading
import unittest
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import unquote, urlparse
from urllib.request import Request, urlopen
from http.server import ThreadingHTTPServer

from langchain_core.messages import AIMessage
from mt_knowledge import KnowledgeIndex
from mt_solid_composition import preview_composition
from mt_source_document import content_hash, read_source
from studio_chat import ChatService
from studio_chat_activity import public_arguments
from studio_configuration import edit_configuration
from studio_source_editing import authored_workspace, save_source
from tools.verify_wing_tutorial import ROOT, TUTORIAL, LESSONS, capture, checkpoint_hashes


class Links(HTMLParser):
    def __init__(self):
        super().__init__(); self.links = []; self.ids = set()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if 'id' in attrs: self.ids.add(attrs['id'])
        self.links.extend(attrs[key] for key in ['href', 'src', 'data-source'] if key in attrs)


class WingTutorialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = ROOT / '.test-tmp'; scratch.mkdir(exist_ok=True)
        cls.temp = tempfile.TemporaryDirectory(dir=scratch)
        cls.libraries = {}; cls.measured = {}
        for lesson in LESSONS:
            library = Path(cls.temp.name) / lesson / 'model_library'
            shutil.copytree(ROOT / 'model_library/Standard Library', library / 'Standard Library')
            expected, trace = capture(lesson, library)
            cls.libraries[lesson] = library; cls.measured[lesson] = (expected, trace)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def service(self, lesson='02-wing-surfaces', model=None):
        root = self.libraries[lesson]
        return root, ChatService(root, index=KnowledgeIndex(root), model_factory=lambda: model)

    def test_each_checkpoint_matches_its_measured_record_and_archive(self):
        for lesson in LESSONS:
            with self.subTest(lesson=lesson):
                record = json.loads((TUTORIAL / lesson / 'evidence/expected-results.json').read_text())
                actual, trace = self.measured[lesson]
                self.assertEqual(actual['checkpoint_hashes'], record['checkpoint_hashes'])
                self.assertEqual(actual['output_types'], record['output_types'])
                self.assertEqual(actual['preview'], record['preview'])
                if actual['solid']:
                    self.assertTrue(actual['solid']['valid']); self.assertTrue(actual['solid']['closed'])
                    self.assertAlmostEqual(actual['solid']['volume'], record['solid']['volume'], delta=1e-8)
                    self.assertEqual(actual['solid']['face_count'], 4)
                else:
                    self.assertIsNone(record['solid'])
                with zipfile.ZipFile(TUTORIAL / lesson / 'checkpoint.zip') as archive:
                    files = {p.as_posix(): archive.read(p.as_posix()) for p in map(Path, archive.namelist())}
                folder = TUTORIAL / lesson / 'checkpoint'
                self.assertEqual(files, {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob('*.mt')})
                self.assertEqual(trace['agent_activity']['model_invocations'], 0)

    def test_all_handout_links_and_source_blocks_resolve(self):
        for page in TUTORIAL.rglob('*.html'):
            parser = Links(); parser.feed(page.read_text())
            for link in parser.links:
                target = urlparse(link)
                if target.scheme or target.netloc: continue
                path = (page.parent / unquote(target.path)).resolve() if target.path else page
                with self.subTest(page=page.name, link=link):
                    self.assertTrue(path.is_file(), str(path))
                    if target.fragment:
                        other = Links(); other.feed(path.read_text())
                        self.assertIn(target.fragment, other.ids)

    def test_actual_model_routing_is_recorded_and_persisted(self):
        class Model:
            calls = 0

            def bind_tools(self, *args, **kwargs): return self

            def invoke(self, messages):
                self.calls += 1
                return AIMessage(content='', tool_calls=[{'name': 'plan_construction', 'id': 'wing',
                    'args': {'request': 'Build a left wing solid using TutorialHalfWing.'}}])

        model = Model(); root, chat = self.service(model=model)
        payload = {'project': 'WingTutorial', 'source_path': 'User Library/WingTutorial/TutorialWing.mt'}
        answer = chat.send({**payload, 'message': 'Tell me what this file contains.'})
        self.assertEqual(model.calls, 1)
        activity = answer['agent_activity']
        self.assertEqual(activity['model_invocations'], 1)
        self.assertEqual([s['routing'] for s in activity['supervisor_steps']], ['deterministic', 'model', 'tool_evidence'])
        self.assertEqual([s['stage'] for s in activity['events']], ['supervisor', 'skills', 'supervisor', 'skills', 'supervisor'])
        self.assertEqual([s['skill'] for s in answer['trace']], ['inspect_model', 'plan_construction'])
        self.assertTrue(all(s['elapsed_ms'] >= 0 and isinstance(s['arguments'], dict) for s in answer['trace']))
        stored = chat.history({**payload, 'thread_id': answer['thread_id']})['turns'][-1]
        self.assertEqual(stored['agent_activity'], activity)
        self.assertEqual(stored['trace'], answer['trace'])

    def test_activity_arguments_do_not_expose_forged_configuration(self):
        result = public_arguments({'request': 'password=hello Bearer ABC', 'api_key': 'do-not-store'}, {'request'})
        self.assertEqual(result, {'request': 'password=[redacted] Bearer [redacted]'})

    def test_discovery_and_chat_construction_on_tutorial_classes(self):
        root, chat = self.service()
        path = 'User Library/WingTutorial/TutorialWing.mt'
        payload = {'project': 'WingTutorial', 'source_path': path}
        before = checkpoint_hashes(root / 'User Library/WingTutorial')
        found = chat.send({**payload, 'message': 'Find methods producing Solid.'})
        self.assertIn('Geometry.Solids.ClosedSurfaceSolid', [m['qualified_name'] for m in found['observations'][-1]['result']['methods']])
        answer = chat.send({**payload, 'message': 'Build a left wing solid using TutorialHalfWing.'})
        self.assertEqual(answer['agent_activity']['model_invocations'], 0)
        plan = answer['observations'][-1]['result']['composition']
        proposal = {**payload, **plan, 'reuse_symbol': 'algorithm.halfWing', 'solid_alias': 'wingVolume', 'output_name': 'wing'}
        with self.assertRaises(ValueError):
            preview_composition(root, chat.index, {**proposal, 'surface_ports': plan['surface_ports'][:-1]})
        preview = preview_composition(root, chat.index, proposal)
        self.assertEqual(before, checkpoint_hashes(root / 'User Library/WingTutorial'))
        self.assertIn('module Geometry.Solids.ClosedSurfaceSolid wingVolume;', preview['proposed_source'])
        self.assertNotIn('module WingTutorial.library.TutorialHalfWing chatWing;', preview['proposed_source'])
        saved = save_source(root, path, preview['proposed_source'], content_hash(read_source(root / path)))
        reopened = authored_workspace(root, path)
        self.assertEqual(saved['source'], reopened['source'])
        solid = reopened['wireframe']['port_results']['make_output']['wing']
        self.assertAlmostEqual(solid['volume'], self.measured['03-wing-solid'][0]['solid']['volume'], delta=1e-8)
        self.assertTrue(any(n['id'] == 'body:algorithm.wingVolume' for n in reopened['body_graph']['nodes']))
        graph = chat.index.graph('WingTutorial', path)
        self.assertEqual(graph['revision']['index_status'], 'Complete')

    def test_complete_wing_parameter_change_and_sweep_placement(self):
        root = self.libraries['03-wing-solid']; path = 'User Library/WingTutorial/TutorialWing.mt'
        source = read_source(root / path)
        draft = edit_configuration(root, {'source_path': path, 'source': source, 'parameter': 'span', 'expression': '12 m'})
        solid = draft['wireframe']['port_results']['make_output']['wing']
        self.assertTrue(solid['valid']); self.assertTrue(solid['closed'])
        self.assertAlmostEqual(solid['bounds'][1], -6, delta=1e-6)
        self.assertEqual(read_source(root / path), source)
        draft = edit_configuration(root, {'source_path': path, 'source': source, 'parameter': 'sweep', 'expression': '0 deg'})
        solid = draft['wireframe']['port_results']['make_output']['wing']
        self.assertAlmostEqual(solid['bounds'][3], 3, delta=1e-6)

    def test_deliberate_section_and_cap_errors_are_real_failures(self):
        root = self.libraries['01-wing-section']; path = 'User Library/WingTutorial/TutorialSection.mt'
        source = read_source(root / path).replace('section.chord = inputs.chord;', 'section.chord = 20 deg;')
        bad = authored_workspace(root, path, source)
        self.assertTrue(bad.get('compilation_error') or bad.get('evaluation_error') or bad.get('warnings'))
        root = self.libraries['02-wing-surfaces']; path = 'User Library/WingTutorial/library/TutorialHalfWing.mt'
        source = read_source(root / path).replace('rootCap.reversed = [false, true];', 'rootCap.reversed = [false, false];')
        bad = authored_workspace(root, path, source)
        self.assertIn('not connected', bad.get('evaluation_error', ''))

    def test_bundled_handouts_http_and_path_boundary(self):
        from studio_server import StudioHandler
        class Handler(StudioHandler):
            library_root = self.libraries['01-wing-section']
            def log_message(self, *args): pass

        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        worker = threading.Thread(target=server.serve_forever, daemon=True); worker.start()
        base = f'http://127.0.0.1:{server.server_port}'
        try:
            with urlopen(base + '/tutorials/loom-wing/') as response:
                self.assertIn('Build a wing.', response.read().decode())
            with urlopen(base + '/tutorials/loom-wing/03-wing-solid/checkpoint.zip') as response:
                self.assertIn('attachment', response.headers['Content-Disposition'])
                self.assertTrue(response.read().startswith(b'PK'))
            for path in ['/tutorials/%2e%2e/README.md', '/tutorials/missing.html', '/tutorials/loom-wing/../../%2e%2e/studio_server.py']:
                with self.subTest(path=path), self.assertRaises(HTTPError) as error:
                    urlopen(base + path)
                self.assertEqual(error.exception.code, 404)
        finally:
            server.shutdown(); worker.join(); server.server_close()


if __name__ == '__main__': unittest.main()
