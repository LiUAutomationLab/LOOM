from __future__ import annotations

import copy
import shutil
import tempfile
import unittest
import json
import threading
from http.server import ThreadingHTTPServer
from urllib.request import Request, urlopen
from pathlib import Path

from kg2_methods import MTParseError, _method_signature, parse_mt
from mt_descriptor import parse_descriptor
from mt_descriptor_compile import compile_descriptor
from mt_index_extract import extract
from mt_method_ports import recipe_port_graph
from mt_model_source import model_source
from mt_composite_recipe import instantiate_composite
from recipe_contract import validate_recipe
from studio_library_workspace import evaluate_library_workspace
from studio_source_editing import authored_workspace, project_source, save_source
from studio_server import StudioHandler

ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / 'model_library'
EXAMPLE = 'User Library/old/PortBenchmarks/NamedOutputExample.mt'
TEMPLATE = 'User Library/old/PortBenchmarks/library/PointPair.mt'


class NamedOutputTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workspace = authored_workspace(LIBRARY, EXAMPLE)

    def test_three_public_outputs_and_no_public_carrier(self):
        w = self.workspace
        self.assertFalse(w['compilation_error'])
        self.assertFalse(w['warnings'])
        pair = next(row for row in w['port_graph']['instances'] if row['id'] == 'realize_pair_a')
        self.assertEqual([row['name'] for row in pair['outputs']], ['near', 'far', 'axis'])
        self.assertEqual([row['type'] for row in pair['outputs']], ['Point', 'Point', 'Line'])
        self.assertTrue(all(row['status'] == 'bound' for row in pair['outputs']))

    def test_connections_keep_both_output_port_addresses(self):
        links = [row for row in self.workspace['port_graph']['connections'] if row['target']['instance_id'] == 'realize_same_pair']
        self.assertEqual([(row['source']['port_id'], row['target']['port_id']) for row in links],
                         [('near', 'startPoint'), ('far', 'endPoint')])

    def test_public_output_maps_to_its_authored_component_declaration(self):
        w = self.workspace
        location = w['source_map']['geometry_pair_a_end_point']
        self.assertEqual(location['output_port'], 'far')
        self.assertEqual(location['symbol'], 'pairA.far')
        self.assertIn('PointPair pairA', w['source'][location['start']:location['end']])

    def test_geometry_recomputes_from_parent_parameters(self):
        w = self.workspace
        result = evaluate_library_workspace(LIBRARY, {'source_path': EXAMPLE, 'parameter_values': {'geometry_spacing': 4, 'geometry_gap': 1}})
        self.assertFalse(result['warnings'])
        points = {row['id']: row['coordinates'] for row in result['wireframe']['points']}
        self.assertEqual(points['geometry_pair_a_end_point'], [4, 0, 0])
        self.assertEqual(points['geometry_pair_b_start_point'], [5, 0, 0])
        self.assertEqual(points['geometry_pair_b_end_point'], [9, 0, 0])
        self.assertEqual(len(result['wireframe']['edges']), 4)

    def test_source_roundtrip_retains_public_aliases_and_geometry(self):
        w = self.workspace
        for direct in (False, True):
            source = model_source(w['architecture'], w['geometry'], w['recipe'], w['catalog'], LIBRARY, direct_modules=direct)
            self.assertIn('geometry.pairA.near', source)
            self.assertIn('geometry.pairA.far', source)
            self.assertNotIn('mtOutputs', source)
            compiled = compile_descriptor(parse_descriptor(source), w['catalog'])
            self.assertEqual(compiled['wireframe'], w['wireframe'])
            graph = recipe_port_graph(compiled['recipe'], w['catalog'])
            self.assertEqual(graph['connections'], w['port_graph']['connections'])

    def test_named_binding_forgery_is_rejected(self):
        w = self.workspace
        for field, value in [('port_id', 'axis'), ('instance_id', 'missing'), ('object_id', 'missing')]:
            recipe = copy.deepcopy(w['recipe'])
            target = next(row for row in recipe['methods'] if row['id'] == 'realize_bridge')
            target['input_port_bindings']['startPoint'][0][field] = value
            self.assertTrue(any('output port does not match' in row for row in validate_recipe(recipe, w['catalog'])))

    def test_insert_multi_output_component_projects_to_source(self):
        w = self.workspace
        recipe = copy.deepcopy(w['recipe'])
        definition = next(row for row in w['catalog']['methods'] if row['source_path'] == TEMPLATE)
        recipe['objects'].append({'id': 'geometry_extra_pair', 'type': 'GeometricAssembly', 'label': 'Extra pair',
                                  'origin': 'Generated', 'required': False, 'producer_method_instance_id': 'extra_pair_method'})
        recipe['methods'].append({'id': 'extra_pair_method', 'method_id': definition['id'],
                                  'output_object_id': 'geometry_extra_pair', 'inputs': {}, 'values': {'x': '12', 'spacing': '2'}})
        expanded = instantiate_composite(w['geometry'], recipe, w['catalog'], 'extra_pair_method', LIBRARY)
        projected = project_source(LIBRARY, {'source_path': EXAMPLE, 'source': w['source'],
                                            'geometry': w['geometry'], 'recipe': expanded})
        self.assertFalse(projected['compilation_error'])
        self.assertEqual(len(projected['wireframe']['points']), 6)
        self.assertEqual(len(projected['wireframe']['edges']), 5)
        self.assertNotIn('mtOutputs', projected['source'])
        ports = next(row['outputs'] for row in projected['port_graph']['instances'] if row['object_id'] == 'geometry_extra_pair')
        self.assertEqual([row['name'] for row in ports], ['near', 'far', 'axis'])

    def test_duplicate_missing_and_wrong_type_outputs_are_rejected(self):
        with self.assertRaises(MTParseError):
            _method_signature('methodSignature { output Point a; output Point a; }')
        nested=_method_signature('methodSignature { output Point a; output List<List<Point>> points; }')
        self.assertEqual(nested['outputs'][1]['rank'],2)
        with self.assertRaises(MTParseError):
            _method_signature('methodSignature { output Point a; output List<Set<Point>> points; }')
        source = (LIBRARY / TEMPLATE).read_text()
        for changed in (source.replace('source geometry.startPoint', 'source geometry.missing'),
                        source.replace('output Point near', 'output Line near')):
            with self.assertRaises(MTParseError):
                parse_mt(LIBRARY / TEMPLATE, LIBRARY, source=changed)

    def test_index_exposes_actual_outputs_and_their_sources(self):
        source = (LIBRARY / TEMPLATE).read_text()
        record = parse_mt(LIBRARY / TEMPLATE, LIBRARY)
        elements, bindings, diagnostics = extract(source, record)
        self.assertFalse(diagnostics)
        ports = [row for row in elements if row.get('direction') == 'Output' and row['section'] == 'methodSignature']
        self.assertEqual({row['display_name'] for row in ports}, {'near', 'far', 'axis'})
        self.assertEqual(sum(row['kind'] == 'OutputSource' for row in bindings), 3)

    def test_graph_reconnect_project_save_reload(self):
        with tempfile.TemporaryDirectory(dir=ROOT / '.test-tmp') as folder:
            library = Path(folder) / 'model_library'
            shutil.copytree(LIBRARY, library)
            w = authored_workspace(library, EXAMPLE)
            recipe = copy.deepcopy(w['recipe'])
            bridge = next(row for row in recipe['methods'] if row['id'] == 'realize_bridge')
            bridge['inputs']['startPoint'] = ['geometry_pair_a_start_point']
            bridge['input_port_bindings']['startPoint'] = [{'instance_id': 'realize_pair_a', 'port_id': 'near', 'object_id': 'geometry_pair_a_start_point'}]
            projected = project_source(library, {'source_path': EXAMPLE, 'source': w['source'], 'geometry': w['geometry'], 'recipe': recipe})
            self.assertFalse(projected['compilation_error'])
            self.assertIn('startPoint = geometry.pairA.near;', projected['source'])
            saved = save_source(library, EXAMPLE, projected['source'], w['content_hash'])
            loaded = authored_workspace(library, EXAMPLE)
            self.assertEqual(saved['port_graph'], loaded['port_graph'])
            self.assertEqual(saved['wireframe'], loaded['wireframe'])
            self.assertNotIn('mtOutputs', loaded['source'])

    def test_http_workspace_projection_save_reload_and_evaluation(self):
        with tempfile.TemporaryDirectory(dir=ROOT / '.test-tmp') as folder:
            library = Path(folder) / 'model_library'
            shutil.copytree(LIBRARY, library)
            class Handler(StudioHandler):
                library_root = library
                def log_message(self, *args):
                    pass
            server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            base = f'http://127.0.0.1:{server.server_port}'
            def request(route, payload=None):
                req = Request(base + route, data=json.dumps(payload).encode() if payload is not None else None,
                              headers={'Content-Type': 'application/json'})
                with urlopen(req, timeout=10) as response:
                    return json.load(response)
            try:
                from urllib.parse import quote
                route = '/api/library/workspace?path=' + quote(EXAMPLE)
                workspace = request(route)
                self.assertEqual(len(workspace['port_graph']['instances'][0]['outputs']), 3)
                geometry = copy.deepcopy(workspace['geometry'])
                geometry['parameters'][0]['default_value'] = 4
                projected = request('/api/library/project', {'source_path': EXAMPLE, 'source': workspace['source'],
                                     'geometry': geometry, 'recipe': workspace['recipe']})
                saved = request('/api/library/save', {'source_path': EXAMPLE, 'source': projected['source'], 'content_hash': workspace['content_hash']})
                reloaded = request(route)
                self.assertEqual(saved['port_graph'], reloaded['port_graph'])
                result = request('/api/library/evaluate', {'source_path': EXAMPLE})
                self.assertFalse(result['warnings'])
                point = next(row for row in result['wireframe']['points'] if row['id'] == 'geometry_pair_a_end_point')
                self.assertEqual(point['coordinates'], [4, 0, 0])
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=2)


if __name__ == '__main__':
    unittest.main()
