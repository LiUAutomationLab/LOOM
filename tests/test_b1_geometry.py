from pathlib import Path
import copy
import math
import shutil
import tempfile
import unittest
from unittest.mock import patch

from geometry_backend import loft_shape, loft_circles, BackendUnavailable, _loft_cached
from kg2_methods import compile_catalog, _method_signature, parse_mt
from mt_descriptor import parse_descriptor, DescriptorError
from mt_descriptor_compile import compile_descriptor
from mt_model_source import model_source
from mt_index_extract import extract
from mt_method_ports import recipe_port_graph
from recipe_contract import validate_recipe
from studio_source_editing import authored_workspace, project_source, save_source
from studio_library_workspace import evaluate_library_workspace

ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / 'model_library'
B1 = 'User Library/GrasshopperBenchmarks/B1VariableThicknessPipe.mt'
PIPE = 'User Library/GrasshopperBenchmarks/library/VariablePipe.mt'


def setUpModule():
    # Keep testing old recipe editing explicitly, alongside the current
    # algorithm acceptance suite in test_active_benchmark_migration.py.
    global LIBRARY, _legacy_library
    from tests.legacy_benchmark_fixture import pre_complete_migration
    _legacy_library, LIBRARY = pre_complete_migration(ROOT)


def tearDownModule():
    _legacy_library.cleanup()


class LegacyB1CompatibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workspace = authored_workspace(LIBRARY, B1)
        if cls.workspace['compilation_error']:
            raise AssertionError(cls.workspace['compilation_error'])

    def test_explicit_class_interface_does_not_export_children(self):
        w = self.workspace
        instance = next(row for row in w['port_graph']['instances'] if row['id'] == 'realize_pipe')
        self.assertEqual([p['name'] for p in instance['outputs']], ['skin', 'stations', 'sections', 'count'])
        self.assertNotIn('positions', [p['name'] for p in instance['outputs']])
        source = w['source'].replace('\r\n', '\n').replace('  }\n}', '    module Geometry.Points.PointXYZ probe { x = geometry.pipe.stations.positions; y = 0 m; z = 0 m; };\n  }\n}')
        with self.assertRaisesRegex(DescriptorError, 'not a declared public output'):
            compile_descriptor(parse_descriptor(source), w['catalog'])

    def test_ordered_results_and_compact_recipe(self):
        w = self.workspace
        self.assertFalse(w['warnings'])
        self.assertLessEqual(len(w['recipe']['methods']), 20)  # Library components, never one recipe node per generated circle.
        self.assertEqual(sum(not row.get('composite_parent') for row in w['recipe']['methods']), 1)
        result = w['wireframe']['port_results']['realize_pipe']
        self.assertEqual(result['count'], 7)
        self.assertEqual([s['index'] for s in result['stations']], list(range(7)))
        self.assertEqual([p['source_item']['index'] for p in result['sections']], list(range(7)))
        self.assertEqual(w['wireframe']['meshes'][0]['profile_order'], [p['id'] for p in result['sections']])

    def test_kernel_valid_shell_bounds_and_frustum_area(self):
        w = self.workspace
        mesh = w['wireframe']['meshes'][0]
        profiles = w['wireframe']['port_results']['realize_pipe']['sections']
        expected_area = sum(math.pi * (a['radius'] + b['radius']) * math.hypot(
            b['center'][0] - a['center'][0], b['radius'] - a['radius']) for a, b in zip(profiles, profiles[1:]))
        self.assertTrue(mesh['valid'])
        self.assertEqual(mesh['kind'], 'open ruled shell')
        self.assertEqual(mesh['face_count'], 6)
        self.assertAlmostEqual(mesh['area'], expected_area, places=6)
        radius = max(p['radius'] for p in profiles)
        for actual, expected in zip(mesh['bounds'], [0, -radius, -radius, 10, radius, radius]):
            self.assertAlmostEqual(actual, expected, places=6)
        self.assertTrue(mesh['triangles'])
        self.assertTrue(all(len(triangle) == 3 and all(0 <= i < len(mesh['vertices']) for i in triangle) for triangle in mesh['triangles']))
        # Triangle normals have area and are finite, rather than an empty or degenerate preview.
        self.assertTrue(all(all(math.isfinite(c) for c in vertex) for vertex in mesh['vertices']))
        from OCP.TopAbs import TopAbs_SHELL
        shape = loft_shape(profiles)
        self.assertEqual(shape.ShapeType(), TopAbs_SHELL)
        self.assertFalse(shape.Closed())
        for triangle in mesh['triangles']:
            a, b, c = [mesh['vertices'][index] for index in triangle]
            u, v = [b[i] - a[i] for i in range(3)], [c[i] - a[i] for i in range(3)]
            cross = [u[1]*v[2] - u[2]*v[1], u[2]*v[0] - u[0]*v[2], u[0]*v[1] - u[1]*v[0]]
            self.assertGreater(sum(x*x for x in cross), 1e-20)

    def test_actual_kernel_cross_sections_match_station_and_midspan_radii(self):
        from OCP.BRepAlgoAPI import BRepAlgoAPI_Section
        from OCP.gp import gp_Pln, gp_Pnt, gp_Dir
        from OCP.TopExp import TopExp_Explorer
        from OCP.TopAbs import TopAbs_EDGE
        from OCP.TopoDS import TopoDS
        from OCP.BRepAdaptor import BRepAdaptor_Curve
        profiles = self.workspace['wireframe']['port_results']['realize_pipe']['sections']
        shape = loft_shape(profiles)
        samples = [(p['center'][0], p['radius']) for p in profiles[1:-1]]
        samples += [((a['center'][0] + b['center'][0]) / 2, (a['radius'] + b['radius']) / 2) for a, b in zip(profiles, profiles[1:])]
        for x, expected_radius in samples:
            section = BRepAlgoAPI_Section(shape, gp_Pln(gp_Pnt(x, 0, 0), gp_Dir(1, 0, 0)), False)
            section.Build()
            self.assertTrue(section.IsDone())
            explorer = TopExp_Explorer(section.Shape(), TopAbs_EDGE)
            count = 0
            while explorer.More():
                curve = BRepAdaptor_Curve(TopoDS.Edge_s(explorer.Current()))
                for i in range(16):
                    point = curve.Value(curve.FirstParameter() + (curve.LastParameter() - curve.FirstParameter()) * i / 15)
                    self.assertAlmostEqual(point.X(), x, places=6)
                    self.assertAlmostEqual(math.hypot(point.Y(), point.Z()), expected_radius, places=6)
                count += 1
                explorer.Next()
            self.assertGreater(count, 0)

    def test_count_and_radius_recompute_preserving_generated_indices(self):
        for count in (2, 5, 12, 64):
            result = evaluate_library_workspace(LIBRARY, {'source_path': B1, 'parameter_values': {
                'geometry_station_count': count, 'geometry_radius': 2, 'geometry_length': 15, 'geometry_variation': 0.4}})
            self.assertFalse(result['warnings'])
            self.assertEqual(len(result['wireframe']['points']), count)
            self.assertEqual(len(result['wireframe']['curves']), count)
            self.assertEqual(result['wireframe']['points'][0]['id'], 'geometry_pipe_sections.profiles[0]')
            self.assertEqual(result['wireframe']['meshes'][0]['face_count'], count - 1)
            self.assertAlmostEqual(result['wireframe']['port_results']['realize_pipe']['sections'][0]['radius'], 2)
        result = evaluate_library_workspace(LIBRARY, {'source_path': B1, 'parameter_values': {'geometry_station_count': 7.5}})
        self.assertTrue(any('integer' in warning.lower() for warning in result['warnings']))
        self.assertFalse(result['wireframe'].get('meshes'))

    def test_generated_station_provenance_and_source_mapping(self):
        w = self.workspace
        row = w['wireframe']['points'][4]
        self.assertEqual(row['provenance']['generated_index'], 4)
        self.assertEqual(row['provenance']['producer_method_instance_id'], 'realize_pipe_realize_sections')
        location = w['source_map'][row['id']]
        self.assertIn('VariablePipe pipe', w['source'][location['start']:location['end']])
        self.assertEqual(location['output_port'], 'profiles')

    def test_sort_preserves_station_radius_pairs_and_rejects_duplicates(self):
        from mt_value_evaluator import ValueEvaluator
        w = self.workspace
        recipe = copy.deepcopy(w['recipe'])
        evaluator = ValueEvaluator(recipe, w['catalog'], None, None)
        values = copy.deepcopy(w['wireframe']['port_results']['realize_pipe_realize_stations'])
        values['stations'].reverse()
        evaluator.results['realize_pipe_realize_stations'] = values
        evaluator.evaluate('realize_pipe_realize_ordered')
        self.assertEqual(evaluator.results['realize_pipe_realize_ordered']['stations'], w['wireframe']['port_results']['realize_pipe']['stations'])
        evaluator.results.pop('realize_pipe_realize_ordered')
        values['stations'][1]['position'] = values['stations'][0]['position']
        with self.assertRaisesRegex(ValueError, 'distinct'):
            evaluator.evaluate('realize_pipe_realize_ordered')

    def test_loft_rejects_degenerate_geometry_without_imposing_an_axis(self):
        profiles = self.workspace['wireframe']['port_results']['realize_pipe']['sections']
        for changed in ([profiles[0], profiles[0]], [{**profiles[0], 'radius': 0}, profiles[1]],
                        [{**profiles[0], 'normal': [0, 0, 0]}, profiles[1]]):
            with self.assertRaises(ValueError):
                loft_circles(changed)

    def test_missing_backend_never_claims_a_surface(self):
        with patch('geometry_backend.loft_circles', side_effect=BackendUnavailable('LoftSurface unsupported: missing Open CASCADE')):
            result = evaluate_library_workspace(LIBRARY, {'source_path': B1})
        self.assertFalse(result['wireframe'].get('meshes'))
        self.assertTrue(any('unsupported' in warning for warning in result['warnings']))

    def test_repeat_evaluation_uses_bounded_kernel_cache(self):
        before = _loft_cached.cache_info()
        profiles = self.workspace['wireframe']['port_results']['realize_pipe']['sections']
        a, b = loft_circles(profiles), loft_circles(profiles)
        self.assertGreaterEqual(_loft_cached.cache_info().hits, before.hits + 2)
        a['vertices'].clear()
        self.assertTrue(b['vertices'])

    def test_typed_connections_and_source_roundtrip(self):
        w = self.workspace
        for direct in (True, False):
            source = model_source(w['architecture'], w['geometry'], w['recipe'], w['catalog'], LIBRARY, direct_modules=direct)
            self.assertNotIn('mtOutputs', source)
            compiled = compile_descriptor(parse_descriptor(source), w['catalog'])
            self.assertEqual(compiled['wireframe'], w['wireframe'])
        inner = authored_workspace(LIBRARY, PIPE)
        self.assertFalse(inner['compilation_error'])
        source = model_source(inner['architecture'], inner['geometry'], inner['recipe'], inner['catalog'], LIBRARY, direct_modules=True)
        self.assertIn('stations = geometry.stations.stations', source)
        self.assertIn('profiles = geometry.sections.profiles', source)
        compiled = compile_descriptor(parse_descriptor(source), inner['catalog'])
        self.assertEqual(compiled['wireframe'], inner['wireframe'])

    def test_typed_forgery_shape_mismatch_and_cycle_rejected(self):
        w = self.workspace
        for port in ('count', 'radii', 'missing'):
            recipe = copy.deepcopy(w['recipe'])
            target = next(row for row in recipe['methods'] if row['id'] == 'realize_pipe_realize_ordered')
            target['value_port_bindings']['stations']['port_id'] = port
            target['values']['stations'] = f'result(realize_pipe_realize_paired.{port})'
            self.assertTrue(any('strict matching' in p for p in validate_recipe(recipe, w['catalog'])))
        recipe = copy.deepcopy(w['recipe'])
        target = next(row for row in recipe['methods'] if row['id'] == 'realize_pipe_realize_ordered')
        target['value_port_bindings']['stations'] = {'instance_id': target['id'], 'port_id': 'stations'}
        target['values']['stations'] = f"result({target['id']}.stations)"
        self.assertIn('recipe contains a cyclic method dependency', validate_recipe(recipe, w['catalog']))

    def test_malformed_value_connections_return_diagnostics(self):
        w = self.workspace
        for malformed in (None, [], {'stations': []}, {'stations': {'instance_id': [], 'port_id': 'stations'}}):
            recipe = copy.deepcopy(w['recipe'])
            next(row for row in recipe['methods'] if row['id'] == 'realize_pipe_realize_ordered')['value_port_bindings'] = malformed
            self.assertTrue(validate_recipe(recipe, w['catalog']))

    def test_scalar_output_connects_to_low_level_mt_and_recomputes(self):
        source = '''MT ScalarPortTest {
          configuration { parameter Length length default 2 m; }
          geometry {
            frame CoordinateFrame localFrame { translation [0,0,0]; rotation [0,0,0,1]; scale [1,1,1]; }
            module Collections.Math.ScaleLength scale { length = configuration.length; factor = 3; };
            module Geometry.Points.PointXYZ point { x = geometry.scale.scaled; y = 0 m; z = 0 m; };
          }
        }'''
        catalog = self.workspace['catalog']
        compiled = compile_descriptor(parse_descriptor(source), catalog)
        self.assertEqual(compiled['wireframe']['points'][0]['coordinates'], [6, 0, 0])
        self.assertTrue(any(row.get('kind') == 'value' for row in recipe_port_graph(compiled['recipe'], catalog)['connections']))
        again = model_source(compiled['architecture'], compiled['geometry'], compiled['recipe'], catalog, LIBRARY, direct_modules=True)
        self.assertIn('x = geometry.scale.scaled', again)
        self.assertEqual(compile_descriptor(parse_descriptor(again), catalog, parameter_values={'geometry_length': 4})['wireframe']['points'][0]['coordinates'], [12, 0, 0])

    def test_list_literals_units_strict_matching_and_scalar_broadcast_rejection(self):
        source = """MT PairLiteral {
          geometry {
            frame CoordinateFrame localFrame { translation [0,0,0]; rotation [0,0,0,1]; scale [1,1,1]; }
            module Collections.StationPairs pairs { positions = [0 mm, 2000 mm, 4000 mm]; radii = [500 mm, 700 mm, 600 mm]; };
            module Collections.SortStations ordered { stations = geometry.pairs.stations; };
          }
        }"""
        result = compile_descriptor(parse_descriptor(source), self.workspace['catalog'])
        stations = result['wireframe']['port_results']['realize_ordered']['stations']
        self.assertEqual([s['position'] for s in stations], [0, 2, 4])
        for actual, expected in zip([s['radius'] for s in stations], [0.5, 0.7, 0.6]):
            self.assertAlmostEqual(actual, expected)
        for changed, message in [(source.replace('[500 mm, 700 mm, 600 mm]', '[500 mm, 700 mm]'), 'equal ordered'),
                                 (source.replace('[500 mm, 700 mm, 600 mm]', '500 mm'), 'ordered list'),
                                 (source.replace('500 mm', '30 deg'), 'units')]:
            with self.assertRaisesRegex(ValueError, message):
                compile_descriptor(parse_descriptor(changed), self.workspace['catalog'])

    def test_composite_cannot_lie_about_exported_scalar_or_list_type(self):
        source = (LIBRARY / PIPE).read_text()
        changed = source.replace('output List<Station> stations', 'output List<Length> stations')
        catalog = compile_catalog(LIBRARY, source_overrides={PIPE: changed})
        with self.assertRaisesRegex(ValueError, 'incompatible declared output source'):
            compile_descriptor(parse_descriptor(self.workspace['source']), catalog)

    def test_runtime_declaration_cannot_relabel_a_length_as_an_angle(self):
        path = LIBRARY / 'Standard Library/Collections/Math/ScaleLength.mt'
        source = path.read_text().replace('output Length scaled', 'output Angle scaled')
        with self.assertRaisesRegex(ValueError, 'runtime contract'):
            parse_mt(path, LIBRARY, source=source)

    def test_expanded_instance_list_reconnect_survives_two_source_roundtrips(self):
        w = self.workspace
        recipe = copy.deepcopy(w['recipe'])
        target = next(row for row in recipe['methods'] if row['id'] == 'realize_pipe_realize_sections')
        target['value_port_bindings']['stations'] = {'instance_id': 'realize_pipe_realize_stations', 'port_id': 'stations'}
        target['values']['stations'] = 'result(realize_pipe_realize_stations.stations)'
        for _ in range(2):
            w = project_source(LIBRARY, {'source_path': B1, 'source': w['source'], 'geometry': w['geometry'], 'recipe': recipe})
            self.assertFalse(w['compilation_error'])
            self.assertFalse(w['warnings'])
            self.assertIn('geometry.pipe.sections = module Geometry.Profiles.CircularSections', w['source'])
            self.assertIn('stations = geometry.pipe.stations.stations', w['source'])
            reloaded = authored_workspace(LIBRARY, B1, w['source'])
            self.assertEqual(reloaded['wireframe'], w['wireframe'])
            self.assertEqual(reloaded['port_graph'], w['port_graph'])
            recipe = copy.deepcopy(w['recipe'])

    def test_kg_preserves_typed_public_exports(self):
        record = parse_mt(LIBRARY / PIPE, LIBRARY)
        elements, bindings, problems = extract((LIBRARY / PIPE).read_text(), record)
        ports = [p for p in elements if p.get('direction') == 'Output' and p['section'] == 'methodSignature']
        self.assertEqual({p['mt_type'] for p in ports}, {'Surface', 'List<Station>', 'List<Profile>', 'Integer'})
        self.assertTrue(any(b['rhs'] == 'geometry.size.count' for b in bindings if b['kind'] == 'OutputSource'))

    def test_public_list_export_connects_across_class_boundary(self):
        source = self.workspace['source'].replace('\r\n', '\n').replace('  }\n}',
            '    module Geometry.Operations.LoftSurface second { profiles = geometry.pipe.sections; };\n  }\n}')
        compiled = compile_descriptor(parse_descriptor(source), self.workspace['catalog'])
        self.assertEqual(len(compiled['wireframe']['meshes']), 2)
        self.assertEqual(compiled['wireframe']['meshes'][0]['profile_order'], compiled['wireframe']['meshes'][1]['profile_order'])

    def test_extraction_does_not_export_private_value_carriers_as_geometry(self):
        from mt_class_extraction import extract_class
        w = self.workspace
        with self.assertRaisesRegex(ValueError, 'Class extraction of typed value/list graphs is not supported'):
            extract_class(LIBRARY, {'source_path': B1, 'class_name': 'TypedExtractionUnsupported',
                'geometry': w['geometry'], 'recipe': w['recipe'], 'node_ids': ['geometry_pipe']}, w['catalog'])

    def test_same_named_input_and_output_remain_separate_in_kg(self):
        path = LIBRARY / 'Standard Library/Collections/SortStations.mt'
        elements, _, _ = extract(path.read_text(), parse_mt(path, LIBRARY))
        ports = [p for p in elements if p.get('direction') in {'ValueInput', 'Output'} and p['section'] == 'methodSignature']
        self.assertEqual({p['direction'] for p in ports}, {'ValueInput', 'Output'})
        self.assertEqual(len({p['symbol_path'] for p in ports}), 2)

    def test_http_actual_kernel_evaluation_and_source_save_reload(self):
        import json
        import threading
        from http.server import ThreadingHTTPServer
        from urllib.parse import quote
        from urllib.request import Request, urlopen
        from studio_server import StudioHandler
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
            def request(route, payload=None):
                req = Request(f'http://127.0.0.1:{server.server_port}' + route,
                    data=json.dumps(payload).encode() if payload is not None else None, headers={'Content-Type': 'application/json'})
                with urlopen(req, timeout=20) as response:
                    return json.load(response)
            try:
                route = '/api/library/workspace?path=' + quote(B1)
                workspace = request(route)
                result = request('/api/library/evaluate', {'source_path': B1, 'parameter_values': {'geometry_station_count': 12}})
                self.assertFalse(result['warnings'])
                self.assertEqual(result['wireframe']['meshes'][0]['face_count'], 11)
                geometry = copy.deepcopy(workspace['geometry'])
                next(p for p in geometry['parameters'] if p['id'] == 'geometry_station_count')['default_value'] = 12
                projected = request('/api/library/project', {'source_path': B1, 'source': workspace['source'], 'geometry': geometry, 'recipe': workspace['recipe']})
                request('/api/library/save', {'source_path': B1, 'source': projected['source'], 'content_hash': workspace['content_hash']})
                reloaded = request(route)
                self.assertEqual(reloaded['wireframe'], projected['wireframe'])
                self.assertEqual(reloaded['wireframe']['port_results']['realize_pipe']['count'], 12)
                sections_path = 'Standard Library/Geometry/05Profiles/StationToProfile.mt'
                definition = request('/api/library/workspace?path=' + quote(sections_path))
                call = next(n for n in definition['body_graph']['nodes'] if (n.get('class_source_path') or '').endswith('/CircularSection.mt'))
                changed = request('/api/library/module', {'source_path':sections_path,'source':definition['source'],
                    'scope':'algorithm','symbol':'section','bindings':{**call['bindings'],'radius':'inputs.item.radius * 2'}})
                self.assertIn('radius = inputs.item.radius * 2;', changed['source'])
                request('/api/library/save', {'source_path': sections_path, 'source': changed['source'], 'content_hash': definition['content_hash']})
                pipe = request(route)
                self.assertEqual(pipe['wireframe']['port_results']['realize_pipe']['sections'][0]['radius'], 2)
                self.assertTrue(pipe['wireframe']['meshes'][0]['valid'])
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=2)

    def test_project_save_reload_from_source_only(self):
        with tempfile.TemporaryDirectory(dir=ROOT / '.test-tmp') as folder:
            library = Path(folder) / 'model_library'
            shutil.copytree(LIBRARY, library)
            w = authored_workspace(library, PIPE)
            recipe = copy.deepcopy(w['recipe'])
            target = next(row for row in recipe['methods'] if row['id'] == 'realize_sections')
            target['value_port_bindings']['stations'] = {'instance_id': 'realize_stations', 'port_id': 'stations'}
            target['values']['stations'] = 'result(realize_stations.stations)'
            projected = project_source(library, {'source_path': PIPE, 'source': w['source'], 'geometry': w['geometry'], 'recipe': recipe})
            self.assertIn('stations = geometry.stations.stations', projected['source'])
            saved = save_source(library, PIPE, projected['source'], w['content_hash'])
            reloaded = authored_workspace(library, PIPE)
            self.assertEqual(saved['wireframe'], reloaded['wireframe'])
            self.assertEqual(saved['port_graph'], reloaded['port_graph'])


if __name__ == '__main__':
    unittest.main()
