"""Library-wide language checks and real CircularSection graph/source lifecycle."""
import copy
from pathlib import Path
import shutil
import tempfile
import unittest

from library_language_audit import audit
from kg2_methods import compile_catalog, parse_mt
from mt_descriptor import parse_descriptor
from mt_descriptor_compile import compile_descriptor
from recipe_contract import validate_recipe
from studio_source_editing import authored_workspace, project_source, save_source
from studio_body_editing import edit_module

ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / 'model_library'
SECTION = 'Standard Library/Geometry/05Profiles/CircularSection.mt'
B1 = 'User Library/GrasshopperBenchmarks/B1VariableThicknessPipe.mt'


class LibraryLanguageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = compile_catalog(LIBRARY)

    def test_every_collections_and_geometry_file_uses_the_common_language(self):
        result = audit(LIBRARY)
        expected={p.relative_to(LIBRARY).as_posix() for folder in ['Collections','Geometry']
                  for p in (LIBRARY/'Standard Library'/folder).rglob('*.mt')}
        self.assertEqual({row['path'] for row in result['files']},expected)
        self.assertIn('Standard Library/Collections/Lists/Pack3.mt',{row['path'] for row in result['files']})
        self.assertEqual(result['errors'], 0, result)
        self.assertEqual(sum(row['role'] == 'interface' for row in result['files']), 15)
        self.assertTrue(all(row['inputs'] or row['outputs'] for row in result['files'] if row['role'] != 'interface'))

    def test_circular_section_has_three_executable_methods_and_real_port_edges(self):
        workspace = authored_workspace(LIBRARY, SECTION)
        self.assertFalse(workspace['compilation_error'])
        self.assertFalse(workspace['warnings'])
        self.assertFalse(workspace['node_edit_error'])
        graph=workspace['body_graph'];methods=[n for n in graph['nodes'] if n['kind']=='Module']
        self.assertEqual([n['instance_symbol'] for n in methods],['center','plane','circle'])
        calls=workspace['wireframe']['program_trace']
        self.assertEqual([c['operation'] for c in calls[1:]],['pointXYZ','planeThroughPointNormal','circleProfile'])
        edges=[e for e in graph['edges'] if e['source'] in {n['id'] for n in methods} and e['target'] in {n['id'] for n in methods}]
        self.assertEqual({(e['source'],e['source_port'],e['target'],e['target_port']) for e in edges},{
            ('body:algorithm.center','point','body:algorithm.plane','point'),
            ('body:algorithm.center','point','body:algorithm.circle','centerPoint'),
            ('body:algorithm.plane','plane','body:algorithm.circle','plane')})
        self.assertFalse(validate_recipe(copy.deepcopy(workspace['recipe']), workspace['catalog'], complete=True))
        self.assertEqual(len(workspace['wireframe']['curves']), 1)

    def test_node_radius_edit_roundtrips_and_drives_mapped_b1_after_save(self):
        with tempfile.TemporaryDirectory(dir=ROOT / '.test-tmp') as folder:
            library = Path(folder) / 'model_library'
            shutil.copytree(LIBRARY, library)
            workspace = authored_workspace(library, SECTION)
            node=next(n for n in workspace['body_graph']['nodes'] if n.get('instance_symbol')=='circle')
            projected = edit_module(library, {'source_path':SECTION,'source':workspace['source'],'scope':'algorithm','symbol':'circle',
                'bindings':{**node['bindings'],'radius':'2.0 m'}})
            self.assertFalse(projected['compilation_error'])
            self.assertFalse(projected['warnings'])
            self.assertIn('radius = 2.0 m;', projected['source'])
            self.assertIn('centerPoint = algorithm.center.point;', projected['source'])
            self.assertIn('plane = algorithm.plane.plane;', projected['source'])
            self.assertNotIn('compute {', projected['source'])
            save_source(library, SECTION, projected['source'], workspace['content_hash'])
            again = authored_workspace(library, SECTION)
            self.assertEqual(again['wireframe'], projected['wireframe'])
            self.assertEqual(again['port_graph'], projected['port_graph'])
            pipe = authored_workspace(library, B1)
            self.assertFalse(pipe['warnings'])
            profiles = pipe['wireframe']['port_results']['make_output']['sections']
            self.assertTrue(all(p['radius'] == 2 for p in profiles))
            self.assertTrue(pipe['wireframe']['meshes'][0]['valid'])

    def test_module_call_and_expression_parser_share_body_ast(self):
        for relative in ['Standard Library/Collections/LinearStations.mt', SECTION]:
            source = (LIBRARY / relative).read_text(encoding='utf-8')
            descriptor = parse_descriptor(source)
            record = parse_mt(LIBRARY / relative, LIBRARY, source=source)
            self.assertEqual(descriptor['body'], record['methods'][0]['mt_body'])
            self.assertFalse(descriptor.get('legacy_compute'))
            self.assertTrue(any(row['kind'] == 'module' for row in descriptor['body']))
        # Words in comments must not select a different execution path.
        source = (LIBRARY / SECTION).read_text(encoding='utf-8').replace(
            'center;', 'center; // map compute check')
        record = parse_mt(LIBRARY / SECTION, LIBRARY, source=source)
        self.assertEqual(record['methods'][0]['operation'],'mtCompute')

    def test_collection_and_map_definition_graphs_come_from_executable_ast(self):
        for relative in ['Standard Library/Collections/StationPairs.mt', 'Standard Library/Collections/SortStations.mt']:
            workspace = authored_workspace(LIBRARY, relative)
            graph = workspace['body_graph']
            self.assertEqual(graph['basis'], 'MT source control flow')
            self.assertEqual(graph['editing'], 'expressions')
            self.assertEqual(workspace['node_edit_mode'], 'expressions')
            self.assertFalse(workspace['node_edit_error'])
            body = parse_descriptor(workspace['source'])['body']
            self.assertEqual(len(graph['nodes']), len(body) + 2)
            self.assertTrue(graph['edges'])
            for row in graph['nodes']:
                if row['line']: self.assertIn(row['id'], workspace['source_map'])
            if 'CircularSections' in relative:
                mapped = next(n for n in graph['nodes'] if n['kind'] == 'Map')
                self.assertEqual(mapped['label'], 'Map CircularSection')
                self.assertEqual(mapped['class_source_path'], SECTION)
                self.assertEqual([p['type'] for p in mapped['outputs']], ['List<Profile>'])

    def test_primitive_arguments_cannot_hide_ignored_modelling_expressions(self):
        relative = 'Standard Library/Geometry/05Profiles/CircleProfile.mt'
        source = (LIBRARY / relative).read_text(encoding='utf-8').replace('radius = inputs.radius;', 'radius = inputs.radius * 2;')
        with self.assertRaisesRegex(ValueError, 'put modelling expressions on module inputs'):
            parse_mt(LIBRARY / relative, LIBRARY, source=source)

    def test_invalid_circle_plane_is_rejected_in_the_editable_recipe_path(self):
        source = (LIBRARY / SECTION).read_text(encoding='utf-8').replace(
            '    module Geometry.Planes.PlaneThroughPointNormal plane;',
            '    module Geometry.Points.PointXYZ other;\n    module Geometry.Planes.PlaneThroughPointNormal plane;').replace(
            '  algorithm {','  algorithm {\n    other.x = inputs.position + 1 m; other.y = 0 m; other.z = 0 m;').replace(
            'plane.point = algorithm.center.point;', 'plane.point = algorithm.other.point;')
        invalid=authored_workspace(LIBRARY,SECTION,source)
        self.assertIn('center must lie on input plane',invalid['evaluation_error'])

    def test_unsupported_native_methods_are_not_reported_as_executable(self):
        for name in ['BooleanUnion', 'GuidedLoft', 'MultiSectionSurface', 'GuideCurve', 'ProfileProjector']:
            method = next(m for m in self.catalog['methods'] if m['mt_name'] == name)
            self.assertEqual(method['runtime_support']['status'], 'definition_only')
        self.assertEqual(next(m for m in self.catalog['methods'] if m['mt_name'] == 'SplineCurve')['runtime_support']['status'], 'partial')
        self.assertEqual(next(m for m in self.catalog['methods'] if m['mt_name'] == 'LoftSurface')['runtime_support']['status'], 'backend_required')

    def test_interface_fields_are_parsed_instead_of_skipped(self):
        for path in (LIBRARY / 'Standard Library/Geometry/01Interfaces').glob('*.mt'):
            descriptor = parse_descriptor(path.read_text(encoding='utf-8'))
            self.assertEqual(len(descriptor['interfaces']), 1)
            self.assertTrue(descriptor['interfaces'][0]['fields'])
        source = (LIBRARY / 'Standard Library/Geometry/01Interfaces/PointInterface.mt').read_text(encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'placeholder'):
            parse_descriptor(source.replace('point placeholder', 'point missingKeyword'))


if __name__ == '__main__':
    unittest.main()
