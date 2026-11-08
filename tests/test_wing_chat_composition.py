"""Real KG → chat → reviewed MT draft → CAD solid → source persistence proof."""
import shutil
import json
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from mt_knowledge import KnowledgeIndex
from mt_solid_composition import preview_composition
from mt_source_document import content_hash, read_source
from studio_chat import ChatService
from studio_source_editing import authored_workspace, save_source
from langchain_core.messages import AIMessage


LIBRARY = Path(__file__).resolve().parents[1] / 'model_library'
WING = 'User Library/SplineWing/SplineWing.mt'
EXAMPLE = 'User Library/SplineWing/WingChatExample.mt'
HALF = 'User Library/SplineWing/library/HalfWing.mt'
REQUEST = 'Build a left wing solid using the existing HalfWing MT.'


class WingChatCompositionTests(unittest.TestCase):
    def setUp(self):
        scratch = LIBRARY.parent / '.test-tmp'
        scratch.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=scratch)
        self.root = Path(self.temp.name) / 'model_library'
        for name in ['Standard Library', 'User Library/SplineWing']:
            shutil.copytree(LIBRARY / name, self.root / name)
        self.index = KnowledgeIndex(self.root)
        self.index.initialize()
        self.assertTrue(next(p for p in self.index.projects() if p['project_id'] == 'SplineWing')['enabled'])
        self.chat = ChatService(self.root, index=self.index, model_factory=lambda: None)
        self.payload = {'project': 'SplineWing', 'source_path': WING}

    def tearDown(self):
        self.temp.cleanup()

    def hashes(self):
        return {p.relative_to(self.root).as_posix(): content_hash(read_source(p)) for p in self.root.rglob('*.mt')}

    def plan(self, **extra):
        answer = self.chat.send({**self.payload, 'message': REQUEST, **extra})
        self.assertEqual([t['skill'] for t in answer['trace']], ['inspect_model', 'plan_construction'])
        self.assertIn('Nothing has been built or saved yet', answer['reply'])
        result = answer['observations'][-1]['result']['composition']
        self.assertEqual(result['producer_path'], HALF)
        return {**self.payload, **result, **extra}

    def test_visibility_indexes_real_output_ports_and_modern_selection(self):
        before = self.hashes()
        for name in ['SplineWing', 'WingWithRibs', 'WingWithRibsScripted']:
            path = f'User Library/SplineWing/{name}.mt'
            if not (self.root / path).exists():
                continue
            context = self.chat.context({**self.payload, 'source_path': path})
            self.assertEqual(context['graph']['revision']['index_status'], 'Complete')
            nodes = {n['element_id']: n for n in context['graph']['nodes']}
            settings = [b for b in context['graph']['bindings'] if b['kind'] == 'Visibility'
                        and b['target_slot'] == 'visibility']
            self.assertTrue(settings)
            self.assertTrue(any(nodes[b['target_element_id']]['section'] == 'methodSignature' for b in settings))
            self.assertFalse(any('algorithm.outputs.' in n['symbol_path'] for n in nodes.values()))
        context = self.chat.context({**self.payload, 'selected_symbol': 'algorithm.left'})
        self.assertEqual(context['selected_symbol'], 'algorithm.left')
        source = context['source'].replace('outputs.skin.visibility = true', 'outputs.skin.visibility = false')
        context = self.chat.context({**self.payload, 'source': source})
        self.assertTrue(context['unsaved'])
        self.assertEqual(self.hashes(), before)

    def test_solid_discovery_and_no_source_writes_from_plan_or_preview(self):
        before = self.hashes()
        reply = self.chat.send({**self.payload, 'message': 'Find methods producing Solid.'})
        result = reply['observations'][-1]['result']
        self.assertEqual(result['output_type'], 'Solid')
        self.assertIn('Geometry.Solids.ClosedSurfaceSolid', [m['qualified_name'] for m in result['methods']])
        proposal = self.plan()
        self.assertEqual(proposal['bindings']['fullSpan'], 'inputs.span')
        self.assertEqual(proposal['bindings']['side'], '-1')
        preview = preview_composition(self.root, self.index, proposal)
        self.assertTrue(preview['verification']['closed'])
        self.assertGreater(preview['preview_triangles'], 0)
        self.assertFalse(preview['source_changed'])
        self.assertEqual(self.hashes(), before)

    def test_new_module_composition_small_nominal_large_and_existing_outputs(self):
        proposal = self.plan()
        before = authored_workspace(self.root, WING)
        old = before['wireframe']['port_results']['make_output']
        volumes = []
        for span, root, tip, sweep in [(4, 1, .5, 0), (10, 3, 2, 30), (16, 4, 1.2, 35)]:
            bindings = {**proposal['bindings'], 'fullSpan': f'{span} m', 'rootChord': f'{root} m',
                        'tipChord': f'{tip} m', 'sweep': f'{sweep} deg'}
            preview = preview_composition(self.root, self.index, {**proposal, 'bindings': bindings})
            source = preview['proposed_source']
            self.assertIn('module SplineWing.library.HalfWing chatWing;', source)
            self.assertIn('module Geometry.Solids.ClosedSurfaceSolid chatVolume;', source)
            self.assertIn('output Solid chatSolid source algorithm.chatVolume.solid;', source)
            self.assertIn('chatVolume.surfaces = [chatWing.upperSkin, chatWing.lowerSkin, chatWing.rootCap, chatWing.tipCap];', source)
            workspace = authored_workspace(self.root, WING, source)
            outputs = workspace['wireframe']['port_results']['make_output']
            solid = outputs['chatSolid']
            self.assertTrue(solid['valid']); self.assertTrue(solid['closed'])
            self.assertEqual(solid['face_count'], 4)
            self.assertAlmostEqual(solid['bounds'][1], -span / 2, delta=1e-6)
            self.assertAlmostEqual(solid['bounds'][4], 0, delta=1e-6)
            mesh = next(m for m in workspace['wireframe']['meshes'] if m['id'] == solid['id'])
            self.assertGreater(len(mesh['triangles']), 0)
            volumes.append(solid['volume'])
            def geometry(value):
                # Adding signature lines changes source-location provenance.
                if isinstance(value, dict):
                    return {k: geometry(v) for k, v in value.items() if k not in {'authored_at', 'mt_call_chain'}}
                if isinstance(value, list):
                    return [geometry(v) for v in value]
                return value
            for key, value in old.items():
                self.assertEqual(geometry(outputs[key]), geometry(value), key)
        self.assertEqual(volumes, sorted(volumes))

    def test_reuse_existing_instance_roundtrip_and_graph_connections(self):
        self.payload['source_path'] = EXAMPLE
        before = authored_workspace(self.root, EXAMPLE)
        self.assertNotIn('solid', before['wireframe']['port_results']['make_output'])
        proposal = self.plan(selected_symbol='algorithm.left')
        preview = preview_composition(self.root, self.index, {**proposal, 'reuse_symbol': 'algorithm.left'})
        self.assertNotIn('module SplineWing.library.HalfWing chatWing;', preview['proposed_source'])
        self.assertIn('chatVolume.surfaces = [left.upperSkin, left.lowerSkin, left.rootCap, left.tipCap];', preview['proposed_source'])
        saved = save_source(self.root, EXAMPLE, preview['proposed_source'], content_hash(read_source(self.root / EXAMPLE)))
        reopened = authored_workspace(self.root, EXAMPLE)
        self.assertEqual(reopened['source'], saved['source'])
        outputs = reopened['wireframe']['port_results']['make_output']
        reference = authored_workspace(self.root, WING)['wireframe']['port_results']['make_output']['solid']
        self.assertAlmostEqual(outputs['chatSolid']['volume'], reference['volume'], delta=1e-9)
        nodes = reopened['body_graph']['nodes']
        self.assertTrue(any(n['id'] == 'body:algorithm.chatVolume' for n in nodes))
        graph = self.index.graph('SplineWing', EXAMPLE)
        ids = {n['element_id']: n['symbol_path'] for n in graph['nodes']}
        self.assertTrue(any(ids.get(b['source_element_id']) == 'algorithm.left' and
                            ids.get(b['target_element_id']) == 'algorithm.chatVolume' for b in graph['bindings']))

    def test_reject_open_shell_invalid_bindings_collisions_and_stale_snapshots(self):
        proposal = self.plan()
        before = self.hashes()
        cases = [
            {'surface_ports': proposal['surface_ports'][:-1]},
            {'bindings': {**proposal['bindings'], 'rootChord': '-1 m'}},
            {'bindings': {**proposal['bindings'], 'fullSpan': '20 deg'}},
            {'bindings': {**proposal['bindings'], 'fullSpan': '2 m; check false;'}},
            {'producer_alias': 'left'}, {'solid_alias': 'volume'}, {'output_name': 'solid'},
            {'reuse_symbol': 'algorithm.volume'}, {'producer_path': WING},
            {'source_hash': 'stale'}, {'source_set_hash': 'stale'},
            {'source': read_source(self.root / WING) + '\n// newer draft\n'},
        ]
        for override in cases:
            with self.subTest(override=override), self.assertRaises(ValueError):
                preview_composition(self.root, self.index, {**proposal, **override})
        self.assertEqual(before, self.hashes())
        dependency = self.root / HALF
        dependency.write_text(read_source(dependency) + '\n// dependency changed\n')
        with self.assertRaisesRegex(ValueError, 'source or library changed'):
            preview_composition(self.root, self.index, proposal)

    def test_invalid_output_visibility_is_not_silently_accepted(self):
        source = read_source(self.root / WING)
        for bad in ['outputs.missing.visibility = true', 'outputs.skin.visibility = 1 m']:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.chat.context({**self.payload, 'source': source.replace('outputs.skin.visibility = true', bad)})

    def test_model_tool_dispatch_uses_same_read_only_composition_planner(self):
        class Supervisor:
            calls = 0

            def bind_tools(self, schemas, **options):
                self.schemas = schemas
                return self

            def invoke(self, messages):
                self.calls += 1
                if self.calls > 1:
                    # The model now reads the deterministic evidence and writes the reply.
                    return AIMessage(content='The composition plan is attached below.')
                return AIMessage(content='', tool_calls=[{'name': 'plan_construction',
                    'args': {'request': REQUEST}, 'id': 'compose'}])

        model = Supervisor()
        chat = ChatService(self.root, index=self.index, model_factory=lambda: model)
        before = self.hashes()
        answer = chat.send({**self.payload, 'message': 'Could you help with my wing?'})
        self.assertEqual(answer['mode'], 'model')
        self.assertEqual(model.calls, 2)
        self.assertIn('composition', answer['observations'][-1]['result'])
        self.assertEqual(self.hashes(), before)

    def test_visibility_for_an_output_sharing_an_input_name(self):
        path = 'User Library/SplineWing/library/SolidIdentity.mt'
        (self.root / path).write_text('''MT SolidIdentity {
          methodSignature {
            input Solid item source configuration.item;
            output Solid item source algorithm.result;
          }
          configuration { parameter Solid item required; }
          algorithm { let Solid result = inputs.item; outputs.item.visibility = false; }
        }''')
        context = self.chat.context({**self.payload, 'source_path': path})
        nodes = {n['element_id']: n for n in context['graph']['nodes']}
        binding = next(b for b in context['graph']['bindings'] if b['kind'] == 'Visibility')
        self.assertEqual(nodes[binding['target_element_id']]['symbol_path'], 'methodSignature.output.item')

    def test_http_preview_endpoint_verifies_but_does_not_save(self):
        from studio_server import StudioHandler
        class Handler(StudioHandler):
            library_root = self.root

            def log_message(self, *args):
                pass

        before = self.hashes()
        proposal = self.plan(source_path=EXAMPLE)
        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            endpoint = f'http://127.0.0.1:{server.server_port}/api/construction/solid/preview'
            def post(payload):
                with urlopen(Request(endpoint, data=json.dumps(payload).encode(),
                                     headers={'Content-Type': 'application/json'}), timeout=60) as response:
                    return json.load(response)
            preview = post({**proposal, 'reuse_symbol': 'algorithm.left'})
            self.assertTrue(preview['verification']['closed'])
            self.assertIn('chatVolume.surfaces', preview['proposed_source'])
            with self.assertRaises(HTTPError) as failure:
                post({**proposal, 'source_hash': 'stale'})
            self.assertEqual(failure.exception.code, 400)
            self.assertEqual(self.hashes(), before)
        finally:
            server.shutdown(); worker.join(); server.server_close()


if __name__ == '__main__':
    unittest.main()
