from __future__ import annotations
import copy
import math
import tempfile
import unittest
from pathlib import Path
from kg2_methods import compile_catalog
from mt_descriptor import DescriptorError, load_descriptor, parse_descriptor
from mt_descriptor_compile import compile_descriptor
from mt_model_source import model_source
from point_line_evaluator import EvaluationError, evaluate_point_line_recipe
from recipe_contract import validate_recipe
ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / 'model_library'
REVIEW = LIBRARY / 'Sandbox' / 'DescriptorReview'

class MTDescriptorTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.catalog = compile_catalog(LIBRARY)

    def descriptor(self, name='ThreeSectionWing'):
        return load_descriptor(REVIEW / (name + '.mt'), LIBRARY)

    def compile(self, name='ThreeSectionWing', **options):
        return compile_descriptor(self.descriptor(name), self.catalog, **options)

    def test_wing_realizes_each_point_and_line_without_duplicate_objects(self):
        result = self.compile()
        self.assertEqual(len(result['objects']), 19)
        self.assertEqual(len(result['methods']), 13)
        self.assertEqual(len(result['wireframe']['points']), 6)
        self.assertEqual(len(result['wireframe']['edges']), 7)
        geometry_ids = {item['id'] for item in result['geometry']['geometry_objects']}
        recipe_ids = {item['id'] for item in result['recipe']['objects']}
        self.assertEqual(geometry_ids, recipe_ids)
        self.assertEqual(len(geometry_ids), len(result['geometry']['geometry_objects']))
        self.assertTrue(all((item['output_object_id'] in geometry_ids for item in result['recipe']['methods'])))
        self.assertEqual(validate_recipe(result['recipe'], self.catalog, complete=True), [])

    def test_positioning_uses_vector_length_and_tip_element_scale(self):
        points = {item['id']: item['coordinates'] for item in self.compile()['wireframe']['points']}
        self.assertEqual(points['wing_root_leading'], [2.8, 0, 0.5])
        self.assertAlmostEqual(points['wing_tip_leading'][0], 3.0789169765942246)
        self.assertAlmostEqual(points['wing_tip_leading'][1], 3.488279507784785)
        self.assertAlmostEqual(math.dist(points['wing_root_leading'], points['wing_middle_leading']), 0.5)
        self.assertAlmostEqual(math.dist(points['wing_middle_leading'], points['wing_tip_leading']), 3)
        self.assertAlmostEqual(math.dist(points['wing_tip_leading'], points['wing_tip_trailing']), 0.5)

    def test_shared_profile_is_preserved_once_with_all_samples(self):
        result = self.compile()
        profiles = [item for item in result['geometry']['geometry_objects'] if item['type'] == 'Profile']
        self.assertEqual(len(profiles), 1)
        samples = profiles[0]['definition']['samples']
        self.assertEqual(len(samples), 161)
        self.assertEqual(samples[80], [0, 0, 0])
        self.assertEqual(samples[0], [1, 0, -0.00126])
        self.assertEqual(samples[-1], [1, 0, 0.00126])
        self.assertEqual(profiles[0]['definition']['closure'], 'Open')
        sections = [item for item in result['geometry']['geometry_objects'] if item['type'] == 'CrossSection']
        self.assertTrue(all((item['definition']['profile_id'] == profiles[0]['id'] for item in sections)))

    def test_wing_parameters_have_recipe_connectors_and_change_the_preview(self):
        result = self.compile()
        expected = {item['id'] for item in result['geometry']['parameters']}
        bound = {identifier for item in result['recipe']['value_bindings'] for identifier in item['parameter_ids']}
        self.assertEqual(expected, bound)
        original = copy.deepcopy(result['geometry'])
        changed = evaluate_point_line_recipe(result['geometry'], result['recipe'], self.catalog, {'wing_tip_scale': 0.75, 'wing_outer_elevation': 10})
        points = {item['id']: item['coordinates'] for item in changed['wireframe']['points']}
        self.assertAlmostEqual(math.dist(points['wing_tip_leading'], points['wing_tip_trailing']), 0.75)
        self.assertAlmostEqual(points['wing_tip_leading'][2], 0.5 + 3 * math.cos(math.radians(5)) * math.sin(math.radians(10)))
        self.assertEqual(result['geometry'], original)

    def test_wall_geometry_and_source_placement_are_not_centered_at_world_origin(self):
        result = self.compile('StraightWall')
        points = result['wireframe']['points']
        self.assertEqual(len(points), 10)
        self.assertEqual(len(result['wireframe']['edges']), 13)
        for axis, expected in enumerate(((0, 5), (0, 0.27), (0, 2))):
            self.assertEqual((min((p['coordinates'][axis] for p in points)), max((p['coordinates'][axis] for p in points))), expected)
        changed = evaluate_point_line_recipe(result['geometry'], result['recipe'], self.catalog, {'wall_height': 4})
        self.assertEqual(max((p['coordinates'][2] for p in changed['wireframe']['points'])), 4)
        self.assertEqual(len(result['methods']), 23)
        frames = {item['id']: item for item in result['frames']}
        self.assertEqual(frames['wall_wall_frame']['parent_frame_id'], 'wall_world')

    def test_legacy_methods_remain_passive_and_unchanged(self):
        self.assertFalse(self.catalog['problems'])
        self.assertEqual(sum((item['mt_name'] == 'PointXYZ' for item in self.catalog['methods'])), 1)
        self.assertFalse(any((item['mt_name'] in {'ThreeSectionWing', 'StraightWall'} for item in self.catalog['methods'])))

    def test_reject_duplicate_declarations_and_bad_tokens(self):
        for source in ('MT X { geometryObjects { object Point p {} object Point p {} } }', 'MT X { geometryObjects { object Point p { coordinates [0 m, 0 m, 0 m]; } } } trailing', 'MT X { geometryObjects { object Point p { coordinates [0 m, 0 m, 0 m]; } }'):
            with self.subTest(source=source), self.assertRaises(DescriptorError):
                parse_descriptor(source)

    def test_reject_multiple_producers_and_missing_point_bindings(self):
        descriptor = self.descriptor()
        descriptor['realizations'].append(copy.deepcopy(descriptor['realizations'][0]))
        with self.assertRaisesRegex(DescriptorError, 'unique'):
            compile_descriptor(descriptor, self.catalog)
        descriptor = self.descriptor()
        descriptor['method_bindings'] = [item for item in descriptor['method_bindings'] if item['target'] != 'rootLeadingM.x']
        with self.assertRaisesRegex(DescriptorError, 'requires x, y and z'):
            compile_descriptor(descriptor, self.catalog)

    def test_reject_wrong_namespace_and_wrong_object_input_types(self):
        descriptor = self.descriptor()
        descriptor['methods'][0]['class'] = 'Geometry.DoesNotExist.PointXYZ'
        with self.assertRaisesRegex(DescriptorError, 'Unavailable'):
            compile_descriptor(descriptor, self.catalog)
        descriptor = self.descriptor()
        binding = next((item for item in descriptor['method_bindings'] if item['target'] == 'rootChordM.startPoint'))
        binding['expression'] = {'kind': 'ref', 'path': ['geometryObjects', 'rootSection']}
        with self.assertRaisesRegex(DescriptorError, 'not compatible'):
            compile_descriptor(descriptor, self.catalog)

    def test_reject_frame_and_property_cycles(self):
        descriptor = self.descriptor()
        descriptor['frames'][0]['properties']['parent'] = {'kind': 'ref', 'path': ['wingFrame']}
        with self.assertRaisesRegex(DescriptorError, 'Cyclic coordinate frame'):
            compile_descriptor(descriptor, self.catalog)
        descriptor = self.descriptor()
        descriptor['bindings'].append({'target': 'rootLeading.coordinates', 'expression': {'kind': 'ref', 'path': ['rootLeading', 'coordinates']}})
        with self.assertRaisesRegex(DescriptorError, 'Cyclic geometry binding'):
            compile_descriptor(descriptor, self.catalog)

    def test_reject_invalid_quaternion_units_and_functions(self):
        descriptor = self.descriptor()
        descriptor['frames'][0]['properties']['rotation']['items'][-1]['value'] = 0
        with self.assertRaisesRegex(DescriptorError, 'unit quaternion'):
            compile_descriptor(descriptor, self.catalog)
        descriptor = self.descriptor()
        descriptor['frames'][0]['properties']['translation']['items'][0]['unit'] = 'deg'
        with self.assertRaisesRegex(DescriptorError, 'length property'):
            compile_descriptor(descriptor, self.catalog)
        descriptor = self.descriptor()
        binding = next((item for item in descriptor['method_bindings'] if item['target'] == 'rootLeadingM.x'))
        binding['expression'] = {'kind': 'call', 'name': '__import__', 'arguments': []}
        with self.assertRaisesRegex(DescriptorError, 'Unsupported descriptor expression'):
            compile_descriptor(descriptor, self.catalog)

    def test_units_are_checked_through_arithmetic_and_method_bindings(self):
        for value in ('5 deg * 1', '1 m * 2 m', 'sin(2 m)', '1 m / 2 deg'):
            with self.subTest(value=value), self.assertRaises(DescriptorError):
                descriptor = parse_descriptor('MT BadUnits { geometryObjects { object Point p { coordinates [' + value + ', 0 m, 0 m]; } } }')
                compile_descriptor(descriptor, self.catalog)
        descriptor = self.descriptor()
        binding = next((item for item in descriptor['method_bindings'] if item['target'] == 'rootLeadingM.x'))
        binding['expression'] = {'kind': 'number', 'value': 5, 'unit': 'deg'}
        with self.assertRaisesRegex(DescriptorError, 'length property'):
            compile_descriptor(descriptor, self.catalog)

    def test_fixed_quaternion_and_local_placement_expressions_are_preserved(self):
        descriptor = self.descriptor()
        descriptor['frames'][0]['properties']['rotation'] = {'kind': 'list', 'items': [{'kind': 'number', 'value': value} for value in (0, 0, math.sqrt(0.5), math.sqrt(0.5))]}
        result = compile_descriptor(descriptor, self.catalog)
        point = next((item for item in result['wireframe']['points'] if item['id'] == 'wing_root_leading'))
        self.assertAlmostEqual(point['coordinates'][0], 0)
        self.assertAlmostEqual(point['coordinates'][1], 2.8)
        self.assertAlmostEqual(point['coordinates'][2], 0.5)
        source_point = next((item for item in result['geometry']['geometry_objects'] if item['id'] == point['id']))
        self.assertEqual(source_point['definition']['local_frame_id'], 'wing_root_profile_frame')
        self.assertEqual(len(source_point['definition']['local_coordinate_expressions']), 3)
        wing_frame = next((item for item in result['frames'] if item['id'] == 'wing_wing_frame'))
        self.assertIn('wing_offset_x', wing_frame['transform_to_parent']['translation_expressions'][0])

    def test_module_resolution_is_library_confined_and_cycle_checked(self):
        with self.assertRaisesRegex(DescriptorError, 'inside the library'):
            load_descriptor(ROOT / 'README.md', LIBRARY)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = 'MT X { geometryObjects { module X child; object Point p { coordinates [0 m, 0 m, 0 m]; } } }'
            (root / 'X.mt').write_text(source, encoding='utf-8')
            with self.assertRaisesRegex(DescriptorError, 'Cyclic'):
                load_descriptor(root / 'X.mt', root)

    def test_no_standalone_provenance_section_is_required(self):
        for path in REVIEW.rglob('*.mt'):
            self.assertNotIn('provenance {', path.read_text(encoding='utf-8'))

    def test_compact_syntax_and_legacy_syntax_have_the_same_meaning(self):
        compact = 'MT X { geometryObjects { object Point p { origin Derived; } } geometryMethods { module Geometry.Points.PointXYZ pM = geometryObjects.p; pM.x = 1 m; pM.y = 2 m; pM.z = 3 m; } }'
        legacy = compact.replace('pM = geometryObjects.p;', 'pM; realize geometryObjects.p using pM;').replace('pM.x = 1 m; pM.y = 2 m; pM.z = 3 m;', 'bindings { pM.x = 1 m; pM.y = 2 m; pM.z = 3 m; }')
        self.assertEqual(compile_descriptor(parse_descriptor(compact), self.catalog)['wireframe'], compile_descriptor(parse_descriptor(legacy), self.catalog)['wireframe'])

    def test_objects_are_enriched_by_their_methods(self):
        descriptor = self.descriptor('StraightWall')
        self.assertNotIn('coordinates', next((item for item in descriptor['objects'] if item['id'] == 't0'))['properties'])
        result = compile_descriptor(descriptor, self.catalog)
        top = next((item for item in result['geometry']['geometry_objects'] if item['id'] == 'wall_t0'))
        self.assertEqual(top['coordinates'], [0, 0, 2])
        self.assertEqual(top['definition']['origin'], 'Derived')
        self.assertTrue(top['definition']['evaluated_by_method'])
        offsets = [item for item in result['recipe']['methods'] if self.catalog_method(item)['operation'] == 'pointOffset']
        self.assertEqual(len(offsets), 4)
        self.assertEqual(offsets[0]['inputs']['referencePoint'], ['wall_b0'])

    def catalog_method(self, instance):
        return next((item for item in self.catalog['methods'] if item['id'] == instance['method_id']))

    def test_execution_uses_declared_operation_not_class_name(self):
        catalog = copy.deepcopy(self.catalog)
        for method in catalog['methods']:
            if method['operation'] in {'pointXYZ', 'lineBetweenPoints', 'pointOffset'}:
                method['mt_name'] = 'RenamedClass'
        result = self.compile('StraightWall')
        self.assertEqual(evaluate_point_line_recipe(result['geometry'], result['recipe'], catalog)['wireframe'], result['wireframe'])

    def test_removed_derived_producer_does_not_use_cached_coordinates(self):
        result = self.compile('StraightWall')
        producer = next((item for item in result['recipe']['methods'] if item['output_object_id'] == 'wall_t0'))
        result['recipe']['methods'].remove(producer)
        with self.assertRaisesRegex(EvaluationError, 'active producing method'):
            evaluate_point_line_recipe(result['geometry'], result['recipe'], self.catalog)

    def test_generated_mt_round_trip_preserves_point_line_results(self):
        for name in ('ThreeSectionWing', 'StraightWall'):
            with self.subTest(name=name):
                result = self.compile(name)
                source = model_source(result['architecture'], result['geometry'], result['recipe'], self.catalog, LIBRARY)
                self.assertNotIn('realize ', source)
                self.assertNotIn('bindings {', source)
                if name == 'StraightWall':
                    self.assertNotIn('axis_start_m.x =', source)
                    self.assertNotIn('reference_line_m.startPoint =', source)
                round_trip = compile_descriptor(parse_descriptor(source), self.catalog)
                before = {item['id']: item['coordinates'] for item in result['wireframe']['points']}
                after = {item['id']: item['coordinates'] for item in round_trip['wireframe']['points']}
                self.assertEqual(before, after)
                self.assertEqual(len(result['wireframe']['edges']), len(round_trip['wireframe']['edges']))
                self.assertEqual(result['architecture']['functions'], round_trip['architecture']['functions'])
                self.assertEqual(result['architecture']['physical_relationships'], round_trip['architecture']['physical_relationships'])
                self.assertEqual(result['geometry'].get('symmetry'), round_trip['geometry'].get('symmetry'))

    def test_source_model_preserves_independent_points_and_placeholders(self):
        source = 'MT Independent { geometryObjects { object Point a { coordinates [0 m, 0 m, 0 m]; } object Point b { coordinates [1 m, 2 m, 3 m]; } object Point pending { state Placeholder; origin Derived; } } }'
        result = compile_descriptor(parse_descriptor(source), self.catalog)
        self.assertEqual(len(result['geometry']['geometry_objects']), 3)
        self.assertEqual(len(result['wireframe']['points']), 2)
        self.assertEqual(result['geometry']['geometry_objects'][-1]['value_state'], 'Placeholder')

    def test_point_offset_applies_rotation_and_scale_without_translating_delta(self):
        descriptor = self.descriptor('StraightWall')
        frame = next((item for item in descriptor['frames'] if item['id'] == 'footprintFrame'))
        frame['properties']['rotation'] = {'kind': 'list', 'items': [{'kind': 'number', 'value': value} for value in (0, 0, math.sqrt(0.5), math.sqrt(0.5))]}
        frame['properties']['scale'] = {'kind': 'list', 'items': [{'kind': 'number', 'value': value} for value in (2, 1, 1)]}
        body = next((item for item in descriptor['objects'] if item['id'] == 'body'))
        body['properties']['direction'] = {'kind': 'list', 'items': [{'kind': 'number', 'value': value} for value in (1, 0, 0)]}
        result = compile_descriptor(descriptor, self.catalog)
        points = {item['id']: item['coordinates'] for item in result['wireframe']['points']}
        delta = [top - bottom for top, bottom in zip(points['wall_t0'], points['wall_b0'])]
        for value, expected in zip(delta, (0, 4, 0)):
            self.assertAlmostEqual(value, expected)
if __name__ == '__main__':
    unittest.main()
