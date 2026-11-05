"""Current B1–B5 acceptance, separately from historical recipe compatibility."""
import math
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from kg2_methods import compile_catalog
from migrate_active_benchmarks import active_files, migration_sources
from mt_composites import method_class
from mt_compute import ComputeRuntime, plain, wrap
from mt_descriptor import parse_descriptor
from mt_diagram_annotations import diagram_positions
from mt_source_document import sections
from mt_structure_contract import validate_structure
from studio_body_editing import edit_module
from studio_configuration import edit_configuration
from studio_source_editing import authored_workspace, project_source, save_source
from tests.legacy_benchmark_fixture import pre_complete_migration

ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / 'model_library'
BASELINE = ROOT / 'tests/fixtures/active_benchmarks_pre_complete_migration.zip'


class ActiveBenchmarkMigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = active_files(LIBRARY)
        cls.catalog = compile_catalog(LIBRARY)
        cls.workspaces = {p: authored_workspace(LIBRARY, p) for p in cls.files}
        cls.roots = {case['id']: p for p, case in cls.files.items() if p == case['source_path']}
        cls.temporary, cls.legacy = pre_complete_migration(ROOT)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def test_entire_active_tree_is_canonical_including_helpers_and_examples(self):
        self.assertEqual(len(self.files), 11)
        self.assertFalse(self.catalog['problems'])
        for relative, w in self.workspaces.items():
            with self.subTest(path=relative):
                names = [r['name'] for r in sections(w['source'])]
                self.assertEqual(names.count('algorithm'), 1)
                self.assertFalse(set(names) & {'geometry', 'collections', 'components', 'expressions', 'primitive'})
                validate_structure(w['source'], catalog=self.catalog)
                self.assertFalse(w['compilation_error'])
                self.assertTrue(w.get('body_graph'))
                if relative.endswith('/StationToProfileWide.mt'):
                    self.assertIn('required binding', w.get('evaluation_error', ''))
                else:
                    self.assertFalse(w.get('evaluation_error'))
                    self.assertFalse(w['warnings'])
                graph = w['body_graph']
                modules = [n for n in graph['nodes'] if n['kind'] in {'Module', 'RepeatedModule'}]
                self.assertTrue(modules)
                self.assertTrue(all(n.get('class_source_path') for n in modules))

    def test_migration_is_idempotent_and_only_six_legacy_files_changed(self):
        self.assertEqual(migration_sources(LIBRARY), {})
        with zipfile.ZipFile(BASELINE) as archive:
            from mt_signature_source import canonical_input_source
            # The later value-to-input spelling migration changes all five
            # roots too; count structural migrations separately from spelling.
            changed = [p for p in archive.namelist() if canonical_input_source(archive.read(p).decode('utf8').replace('\r\n','\n')) != (LIBRARY / p).read_text(encoding='utf8')]
            self.assertEqual(len(changed), 6)
            for p in archive.namelist():
                old = archive.read(p).decode('utf8')
                new = (LIBRARY / p).read_text(encoding='utf8')
                self.assertEqual(diagram_positions(old), diagram_positions(new))
                old_parameters = parse_descriptor(old)['parameters']
                self.assertEqual(old_parameters, parse_descriptor(new)['parameters'])
                if p not in self.roots.values():
                    def ports(source):
                        sig = parse_descriptor(source)['method_signature']
                        return {k: [(r['name'], r['type']) for r in sig[k]]
                                for k in ['value_inputs', 'geometry_inputs', 'outputs']}
                    self.assertEqual(ports(old), ports(new))

    def test_all_five_native_previews_preserve_coordinates_topology_and_measurements(self):
        mesh_keys = ['vertices', 'triangles', 'bounds', 'area', 'volume', 'valid', 'closed', 'kind', 'face_count']
        for key, relative in self.roots.items():
            with self.subTest(benchmark=key):
                before = authored_workspace(self.legacy, relative)['wireframe']
                current = self.workspaces[relative]
                self.assertFalse(current.get('evaluation_error'))
                self.assertFalse(current['warnings'])
                after = current['wireframe']
                for kind in ['points', 'curves', 'meshes', 'edges']:
                    self.assertEqual(len(before[kind]), len(after[kind]))
                self.assertEqual([p['coordinates'] for p in before['points']], [p['coordinates'] for p in after['points']])
                self.assertEqual([p['points'] for p in before['curves']], [p['points'] for p in after['curves']])
                for a, b in zip(before['meshes'], after['meshes']):
                    self.assertEqual({k: a[k] for k in mesh_keys if k in a}, {k: b[k] for k in mesh_keys if k in b})

    def test_b1_and_b2_have_explicit_root_contracts_without_child_port_leakage(self):
        expected = {'B1': ['skin', 'stations', 'sections', 'count'],
                    'B2': ['beams', 'joints', 'jointCenters', 'baseline']}
        for key, names in expected.items():
            w = self.workspaces[self.roots[key]]
            self.assertEqual(list(w['wireframe']['port_results']['make_output']), names)
            sig = parse_descriptor(w['source'])['method_signature']
            self.assertEqual([p['name'] for p in sig['outputs']], names)
            self.assertTrue(all(p['source_namespace'] == 'algorithm' for p in sig['outputs']))
        wide = method_class(self.catalog, 'GrasshopperBenchmarks.library.StationToProfileWide')
        self.assertEqual([p['name'] for p in wide['method_signature']['value_inputs']], ['item'])

    def test_changed_b1_parameters_drive_ordered_profiles_and_analytic_loft_area(self):
        relative = self.roots['B1']
        w = self.workspaces[relative]
        for name, expression in [('stationCount', '11'), ('length', '12 m'), ('variation', '0.2')]:
            w = edit_configuration(LIBRARY, dict(source_path=relative, source=w['source'], parameter=name, expression=expression))
        self.assertFalse(w['warnings'])
        result = w['wireframe']['port_results']['make_output']
        profiles = result['sections']
        self.assertEqual(result['count'], 11)
        self.assertEqual([s['index'] for s in result['stations']], list(range(11)))
        self.assertEqual(profiles[-1]['center'][0], 12)
        mesh = w['wireframe']['meshes'][0]
        area = sum(math.pi * (a['radius'] + b['radius']) * math.hypot(b['center'][0] - a['center'][0], b['radius'] - a['radius'])
                   for a, b in zip(profiles, profiles[1:]))
        self.assertAlmostEqual(mesh['area'], area, places=6)
        self.assertEqual(mesh['face_count'], 10)
        self.assertEqual(mesh['kind'], 'open ruled shell')
        self.assertEqual(mesh['profile_order'], [p['id'] for p in profiles])

    def test_changed_b2_parameters_keep_expected_beams_joints_and_native_volume(self):
        relative = self.roots['B2']
        w = self.workspaces[relative]
        for name, expression in [('runCount', '3'), ('height', '4 m'), ('jointRadius', '0.12 m')]:
            w = edit_configuration(LIBRARY, dict(source_path=relative, source=w['source'], parameter=name, expression=expression))
        self.assertFalse(w['warnings'])
        result = w['wireframe']['port_results']['make_output']
        self.assertEqual(len(result['jointCenters']), 7)
        self.assertEqual(len(result['beams']), 3)
        self.assertEqual(sum(c['segment_count'] for c in result['beams']), 11)
        self.assertEqual(max(p['coordinates'][2] for p in result['jointCenters']), 4)
        for mesh in w['wireframe']['meshes']:
            self.assertTrue(mesh['valid'] and mesh['closed'])
            self.assertAlmostEqual(mesh['volume'], 4 * math.pi * .12**3 / 3)

    def test_node_binding_draft_save_reopen_and_layout_use_actual_mt_source(self):
        with tempfile.TemporaryDirectory(dir=ROOT / '.test-tmp') as folder:
            library = Path(folder) / 'model_library'
            shutil.copytree(LIBRARY, library)
            cases = [('B1', 'pipe', {'radius': '2 m'}), ('B2', 'truss', {'height': '4 m'})]
            for key, symbol, bindings in cases:
                relative = self.roots[key]
                before = authored_workspace(library, relative)
                draft = edit_module(library, dict(source_path=relative, source=before['source'], scope='algorithm', symbol=symbol, bindings=bindings))
                self.assertFalse(draft['warnings'])
                for name, value in bindings.items():
                    self.assertIn(f'{symbol}.{name} = {value};', draft['source'])
                self.assertEqual(authored_workspace(library, relative)['wireframe'], before['wireframe'])
                positions = {'body:algorithm.' + symbol: {'x': 410, 'y': -80}}
                projected = project_source(library, dict(source_path=relative, source=draft['source'],
                    geometry=draft['geometry'], recipe=draft['recipe'], node_positions=positions))
                save_source(library, relative, projected['source'], before['content_hash'])
                reopened = authored_workspace(library, relative)
                self.assertEqual(reopened['wireframe'], draft['wireframe'])
                self.assertEqual(reopened['layout_positions'], positions)
                self.assertEqual(reopened['body_graph'], draft['body_graph'])

    def test_typed_native_loft_obeys_mt_options_and_missing_backend_fails(self):
        profiles = [{'center': [i * 2, 0, 0], 'normal': [1, 0, 0], 'radius': 1 + i * .2, 'instance_path': f'profile{i}'} for i in range(3)]
        definition = method_class(self.catalog, 'Geometry.Operations.LoftSurface')
        runtime = ComputeRuntime(self.catalog)
        surface = plain(runtime.call(definition, {'profiles': wrap(profiles, 'List<Profile>')}, 'native'))['surface']
        self.assertTrue(surface['valid'])
        self.assertEqual(surface['kind'], 'open ruled shell')
        self.assertEqual(surface['profile_order'], ['profile0', 'profile1', 'profile2'])
        literal_profiles = [{k: v for k, v in p.items() if k != 'instance_path'} for p in profiles]
        literal = plain(ComputeRuntime(self.catalog).call(definition,
            {'profiles': wrap(literal_profiles, 'List<Profile>')}, 'literal'))['surface']
        self.assertEqual(literal['profile_order'], [f'literal.profiles[{i}]' for i in range(3)])
        self.assertEqual(literal['vertices'], surface['vertices'])
        from geometry_backend import BackendUnavailable
        with patch.dict('sys.modules', {'OCP': None}), self.assertRaises(BackendUnavailable):
            ComputeRuntime(self.catalog).call(definition, {'profiles': wrap(profiles, 'List<Profile>')}, 'missing')

    def test_kg_indexes_algorithm_and_explicit_ports_for_every_active_source(self):
        from mt_knowledge import KnowledgeIndex
        with tempfile.TemporaryDirectory(dir=ROOT / '.test-tmp') as folder:
            library = Path(folder) / 'model_library'
            shutil.copytree(LIBRARY, library)
            index = KnowledgeIndex(library)
            index.initialize()
            for relative in self.files:
                with self.subTest(path=relative):
                    project = relative.split('/')[1]
                    graph = index.graph(project, relative)
                    self.assertEqual(graph['revision']['index_status'], 'Complete', graph['revision']['diagnostic_text'])
                    algorithms = [n for n in graph['nodes'] if n['kind'] == 'Computation' and n['section'] == 'algorithm']
                    self.assertEqual(len(algorithms), 1)
                    self.assertTrue(algorithms[0]['source_text'])
                    self.assertFalse(any(n['kind'] == 'Computation' and n['section'] in {'collections', 'geometry', 'components', 'expressions'}
                                         for n in graph['nodes']))

    def test_cross_project_truss_dependency_is_resolved_without_enrolling_unrelated_sources(self):
        from mt_knowledge import KnowledgeIndex
        relative = 'User Library/B3SlopedRoof/library/TrussArray.mt'
        dependency = 'User Library/B2SimpleTruss/library/Truss.mt'
        with tempfile.TemporaryDirectory(dir=ROOT / '.test-tmp') as folder:
            library = Path(folder) / 'model_library'
            shutil.copytree(LIBRARY, library)
            index = KnowledgeIndex(library)
            index.initialize()
            before = index.graph('B3SlopedRoof', relative)
            reference = next(n for n in before['nodes'] if n['construction_name'] == 'B2SimpleTruss.library.Truss')
            self.assertEqual(reference['definition_scope'], 'B2SimpleTruss')
            catalog = index.scoped_catalog('B3SlopedRoof')
            paths = {t['source_path'] for t in catalog['templates']}
            self.assertIn(dependency, paths)
            self.assertNotIn(self.roots['B2'], paths)
            with self.assertRaisesRegex(ValueError, 'outside'):
                index.graph('B3SlopedRoof', self.roots['B2'])
            source = (library / dependency).read_text(encoding='utf8')
            (library / dependency).write_text(source + '\n// dependency revision\n', encoding='utf8')
            after = index.graph('B3SlopedRoof', relative)
            self.assertNotEqual(before['revision']['revision_id'], after['revision']['revision_id'])
            changed = next(n for n in after['nodes'] if n['construction_name'] == 'B2SimpleTruss.library.Truss')
            self.assertNotEqual(reference['definition_hash'], changed['definition_hash'])
            visualization = index.visualization_graph(relative)
            self.assertEqual(visualization['revision']['index_status'], 'Complete')
            self.assertTrue(any(n['definition_scope'] == 'B2SimpleTruss' for n in visualization['nodes']))


if __name__ == '__main__':
    unittest.main()
