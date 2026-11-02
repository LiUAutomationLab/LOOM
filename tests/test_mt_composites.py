from __future__ import annotations
import copy
import math
import unittest
from pathlib import Path
from kg2_methods import compile_catalog
from mt_composite_recipe import instantiate_composite
from mt_descriptor import DescriptorError, load_descriptor, parse_descriptor
from mt_descriptor_compile import compile_descriptor
from mt_expressions import simplify_expression
from mt_model_source import model_source
from point_line_evaluator import EvaluationError, evaluate_point_line_recipe
from recipe_contract import validate_recipe
ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / 'model_library'

class MTCompositeTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.catalog = compile_catalog(LIBRARY)

    def compile(self, name):
        return compile_descriptor(load_descriptor(LIBRARY / 'User Library/old/DescriptorReview' / (name + '.mt'), LIBRARY), self.catalog)

    def rectangle(self, plane='XY', sizes=(2000, 1000, 0), centres=(0.5, 0.5, 0.5), placement=''):
        frame = 'frame CoordinateFrame local { ' + placement + ' }' if placement else ''
        source = f'''MT RectangleTest {{\n          geometryObjects {{ {frame} object Profile rectangle {{ owner component; {('frame local;' if placement else '')} }} }}\n          geometryMethods {{ geometryObjects.rectangle = module Geometry.Profiles.RectangleProfile2 {{\n            plane = "{plane}"; lx = {sizes[0]} mm; ly = {sizes[1]} mm; lz = {sizes[2]} mm;\n            cx = {centres[0]}; cy = {centres[1]}; cz = {centres[2]};\n          }}; }}\n        }}'''
        return compile_descriptor(parse_descriptor(source), self.catalog)

    def test_rectangle_method_accepts_signed_xyz_offsets(self):
        source = ('MT X { geometry { frame CoordinateFrame world { translation [0 m, 0 m, 0 m]; } '
                  'module Geometry.Profiles.RectangleProfile2 rectangle { '
                  'plane = "XY"; lx = 2 m; ly = 1 m; lz = 0 m; '
                  'cx = 0.5; cy = 0.5; cz = 0; '
                  'ox = -2 m; oy = 3 m; oz = -1 m; }; } }')
        result = compile_descriptor(parse_descriptor(source), self.catalog)
        self.assertEqual(self.bounds(result), [(-2, 0), (3, 4), (-1, -1)])

    @staticmethod
    def bounds(result):
        points = result['wireframe']['points']
        return [(min((item['coordinates'][axis] for item in points)), max((item['coordinates'][axis] for item in points))) for axis in range(3)]

    def test_object_first_anonymous_declarations_match_legacy(self):
        objects = 'geometryObjects { object Point a { origin Derived; } object Point b { origin Derived; } object Line edge { origin Derived; } }'
        anonymous = 'geometryMethods { geometryObjects.a = module Geometry.Points.PointXYZ { x = 0 mm; y = 0 mm; z = 0 mm; }; geometryObjects.b = module Geometry.Points.PointXYZ { x = 1000 mm; y = 0 mm; z = 0 mm; }; geometryObjects.edge = module Geometry.Curves.TwoPointLine { startPoint = geometryObjects.a; endPoint = geometryObjects.b; }; }'
        result = compile_descriptor(parse_descriptor('MT X {' + objects + anonymous + '}'), self.catalog)
        self.assertEqual(len(result['wireframe']['points']), 2)
        self.assertEqual(len(result['wireframe']['edges']), 1)
        self.assertEqual(validate_recipe(result['recipe'], self.catalog, complete=True), [])
        self.assertTrue(all((item['anonymous'] for item in parse_descriptor('MT X {' + objects + anonymous + '}')['methods'])))

    def test_rectangle_has_four_points_four_lines_and_one_profile_identity(self):
        result = self.rectangle()
        self.assertEqual(self.bounds(result), [(0, 2), (0, 1), (0, 0)])
        self.assertEqual(len(result['wireframe']['points']), 4)
        self.assertEqual(len(result['wireframe']['edges']), 4)
        self.assertEqual(sum((item['type'] == 'Profile' for item in result['objects'])), 1)
        self.assertEqual(len(result['recipe']['composites']), 1)
        self.assertEqual(validate_recipe(result['recipe'], self.catalog, complete=True), [])

    def test_planes_and_normalized_centres(self):
        for plane, sizes, expected in [('XY', (2000, 1000, 0), [(0, 2), (0, 1), (0, 0)]), ('XZ', (2000, 0, 1000), [(0, 2), (0, 0), (0, 1)]), ('YZ', (0, 2000, 1000), [(0, 0), (0, 2), (0, 1)])]:
            with self.subTest(plane=plane):
                self.assertEqual(self.bounds(self.rectangle(plane, sizes)), expected)
        self.assertEqual(self.bounds(self.rectangle(centres=(0, 1, 0.5))), [(-1, 1), (0.5, 1.5), (0, 0)])

    def test_frame_rotation_translation_and_scale(self):
        q = math.sqrt(0.5)
        result = self.rectangle(placement=f'translation [10000 mm, 20000 mm, 30000 mm]; rotation [0, 0, {q}, {q}]; scale [2, 3, 1];')
        for actual, expected in zip(self.bounds(result), [(7, 10), (20, 24), (30, 30)]):
            for a, e in zip(actual, expected):
                self.assertAlmostEqual(a, e)

    def test_invalid_plane_dimensions_units_and_ratios_rejected(self):
        for options in ({'plane': 'ABC'}, {'sizes': (1000, 1000, 1000)}, {'sizes': (0, 1000, 0)}, {'centres': (1.1, 0.5, 0.5)}, {'centres': (0.5, -0.1, 0.5)}):
            with self.subTest(options=options), self.assertRaises((DescriptorError, EvaluationError)):
                self.rectangle(**options)
        source = 'MT X { geometryObjects {object Profile p {}} geometryMethods {geometryObjects.p = module Geometry.Profiles.RectangleProfile2 {lx = 5 deg;};} }'
        with self.assertRaises(DescriptorError):
            compile_descriptor(parse_descriptor(source), self.catalog)

    def test_live_parent_inputs_drive_internals_and_plane(self):
        result = self.rectangle()
        recipe = copy.deepcopy(result['recipe'])
        parent = next((item for item in recipe['methods'] if item['id'] == recipe['composites'][0]['method_instance_id']))
        parent['values'].update(plane='YZ', lx='0', ly='4', lz='3', cy='0', cz='0')
        changed = evaluate_point_line_recipe(result['geometry'], recipe, self.catalog)
        self.assertEqual(self.bounds(changed), [(0, 0), (-2, 2), (-1.5, 1.5)])
        parent['values']['ly'] = '0'
        with self.assertRaises(EvaluationError):
            evaluate_point_line_recipe(result['geometry'], recipe, self.catalog)

    def test_wall_uses_two_rectangles_and_four_corner_connections(self):
        result = self.compile('StraightWallRectangles')
        self.assertEqual(self.bounds(result), [(0, 5), (0, 0.27), (0, 2)])
        self.assertEqual(len(result['wireframe']['edges']), 13)
        self.assertEqual(len(result['wireframe']['points']), 10)
        self.assertEqual(len(result['recipe']['composites']), 2)
        changed = evaluate_point_line_recipe(result['geometry'], result['recipe'], self.catalog, {'wall_length': 7000, 'wall_height': 4000})
        self.assertEqual(self.bounds(changed), [(0, 7), (0, 0.27), (0, 4)])
        method_map = {item['id']: item for item in self.catalog['methods']}
        self.assertNotIn('pointOffset', {method_map[item['method_id']]['operation'] for item in result['recipe']['methods']})
        for index, corner in enumerate(('base_left', 'base_right', 'top_right', 'top_left')):
            connector = next((item for item in result['recipe']['methods'] if item['output_object_id'] == f'wall_vertical{index}'))
            self.assertEqual(connector['inputs'], {'startPoint': [f'wall_footprint_{corner}'], 'endPoint': [f'wall_top_{corner}']})
        parents = [item for item in result['recipe']['methods'] if item['id'] in {group['method_instance_id'] for group in result['recipe']['composites']}]
        self.assertEqual({key: value for key, value in parents[0]['values'].items() if key != 'oz'},
                         {key: value for key, value in parents[1]['values'].items() if key != 'oz'})
        self.assertNotEqual(parents[0]['values']['oz'], parents[1]['values']['oz'])
        bound = {p for binding in result['recipe']['value_bindings'] for p in binding['parameter_ids']}
        self.assertEqual(bound, {p['id'] for p in result['geometry']['parameters']})

    def test_wall_rectangles_share_size_and_centre_but_only_top_moves_with_height(self):
        result = self.compile('StraightWallRectangles')
        changed = evaluate_point_line_recipe(result['geometry'], result['recipe'], self.catalog, {'wall_length': 8000, 'wall_thickness': 500, 'wall_height': 3000, 'wall_centre_x': 0.25, 'wall_centre_y': 0.75})
        points = {item['id']: item['coordinates'] for item in changed['wireframe']['points']}
        for corner in ('base_left', 'base_right', 'top_right', 'top_left'):
            bottom, top = (points['wall_footprint_' + corner], points['wall_top_' + corner])
            self.assertEqual(bottom[:2], top[:2])
            self.assertEqual(bottom[2], 0)
            self.assertEqual(top[2], 3)
        self.assertEqual(points['wall_footprint_base_left'], [-2, 0.125, 0])
        self.assertEqual(points['wall_top_top_right'], [6, 0.625, 3])

    def test_compact_export_preserves_composites_and_nested_references(self):
        for name in ('RibFrameRectangles', 'StraightWallRectangles'):
            result = self.compile(name)
            source = model_source(result['architecture'], result['geometry'], result['recipe'], self.catalog, LIBRARY)
            self.assertNotIn('object Point rib0.baseLeft', source)
            self.assertNotIn('input(', source)
            self.assertIn('method Geometry.Profiles.RectangleProfile2 {', source)
            after = compile_descriptor(parse_descriptor(source), self.catalog)
            self.assertEqual({p['id']: p['coordinates'] for p in result['wireframe']['points']}, {p['id']: p['coordinates'] for p in after['wireframe']['points']})
            self.assertEqual(len(result['recipe']['composites']), len(after['recipe']['composites']))

    def test_internal_override_survives_two_source_round_trips(self):
        result = self.rectangle()
        child = next((item for item in result['recipe']['methods'] if item['output_object_id'] == 'component_rectangle_base_left'))
        child['values']['z'] = '0.2'
        for _ in range(2):
            source = model_source(result['architecture'], result['geometry'], result['recipe'], self.catalog, LIBRARY)
            result = compile_descriptor(parse_descriptor(source), self.catalog)
            point = next((item for item in result['wireframe']['points'] if item['id'] == 'component_rectangle_base_left'))
            self.assertEqual(point['coordinates'][2], 0.2)

    def test_missing_internal_method_is_not_recovered_from_cache(self):
        result = self.rectangle()
        missing = result['recipe']['composites'][0]['member_method_ids'][0]
        result['recipe']['methods'] = [item for item in result['recipe']['methods'] if item['id'] != missing]
        with self.assertRaisesRegex(EvaluationError, 'missing an internal method'):
            evaluate_point_line_recipe(result['geometry'], result['recipe'], self.catalog)

    def test_parent_input_cycles_are_rejected_without_cached_geometry(self):
        result = self.rectangle()
        parent = next((item for item in result['recipe']['methods'] if item['id'] == result['recipe']['composites'][0]['method_instance_id']))
        parent['values']['lx'] = f"input({parent['id']}.ly)"
        parent['values']['ly'] = f"input({parent['id']}.lx)"
        with self.assertRaisesRegex(EvaluationError, '[Cc]yclic'):
            evaluate_point_line_recipe(result['geometry'], result['recipe'], self.catalog)

    def test_composite_execution_uses_authored_class_not_its_name(self):
        catalog = copy.deepcopy(self.catalog)
        method = next((item for item in catalog['methods'] if item['mt_name'] == 'RectangleProfile2'))
        method.update(mt_name='AnotherProfile', source_path='Standard Library/Geometry/05Profiles/AnotherProfile.mt',
                      qualified_class='Geometry.Profiles.AnotherProfile')
        source = 'MT X {geometryObjects {object Profile p {}} geometryMethods {geometryObjects.p = module Geometry.Profiles.AnotherProfile {};}}'
        result = compile_descriptor(parse_descriptor(source), catalog)
        self.assertEqual(len(result['wireframe']['edges']), 4)

    def test_drag_instantiation_preserves_existing_methods_and_geometry(self):
        result = self.compile('StraightWall')
        original = copy.deepcopy(result['recipe'])
        target = {'id': 'wall_extra_rectangle', 'type': 'Profile', 'label': 'Extra rectangle', 'origin': 'Generated', 'required': False, 'producer_method_instance_id': 'extra_rectangle_method'}
        recipe = copy.deepcopy(original)
        recipe['objects'].append(target)
        recipe['methods'].append({'id': 'extra_rectangle_method', 'method_id': next((item['id'] for item in self.catalog['methods'] if item['mt_name'] == 'RectangleProfile2')), 'output_object_id': target['id'], 'inputs': {}, 'values': {}})
        expanded = instantiate_composite(result['geometry'], recipe, self.catalog, 'extra_rectangle_method', LIBRARY)
        self.assertEqual(expanded['methods'][:len(original['methods'])], original['methods'])
        self.assertEqual(len(expanded['composites']), len(original.get('composites', [])) + 1)
        previous_edges = len(evaluate_point_line_recipe(result['geometry'], original, self.catalog)['wireframe']['edges'])
        self.assertEqual(len(evaluate_point_line_recipe(result['geometry'], expanded, self.catalog)['wireframe']['edges']), previous_edges + 4)

    def test_safe_simplification_preserves_invalid_operations_and_unit_sensitive_products(self):
        self.assertEqual(simplify_expression('0 + 1 * (0 + 1 * offset_x)'), 'offset_x')
        self.assertIn('1 / 0', simplify_expression('0 * (1 / 0)'))
        self.assertEqual(simplify_expression('tip_scale * 1.0'), 'tip_scale * 1.0')
        wing = self.compile('ThreeSectionWing')
        root = next((item for item in wing['recipe']['methods'] if item['output_object_id'] == 'wing_root_leading'))
        self.assertEqual(root['values']['x'], 'wing_offset_x')
if __name__ == '__main__':
    unittest.main()
