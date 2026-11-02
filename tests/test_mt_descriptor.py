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
from mt_source_document import migrate_source, migrate_local_frame, require_local_frame, sections
from point_line_evaluator import EvaluationError, evaluate_point_line_recipe
from recipe_contract import validate_recipe
ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / 'model_library'
REVIEW = LIBRARY / 'User Library' / 'old' / 'DescriptorReview'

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
        self.assertEqual(len(result['objects']), 23)
        self.assertEqual(len(result['methods']), 19)
        self.assertEqual(len(result['wireframe']['points']), 7)
        self.assertEqual(len(result['wireframe']['edges']), 8)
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
        self.assertEqual(len([item for item in self.compile()['recipe']['methods'] if self.catalog_method(item)['operation'] == 'angleNormalLine']), 2)

    def test_angle_lines_follow_signed_sweep_and_inclined_support_plane(self):
        result = self.compile()
        evaluated = evaluate_point_line_recipe(result['geometry'], result['recipe'], self.catalog,
                                                {'wing_inner_sweep': -30, 'wing_inner_elevation': 20,
                                                 'wing_inner_distance': 2})
        points = {item['id']: item['coordinates'] for item in evaluated['wireframe']['points']}
        delta = [b - a for a, b in zip(points['wing_root_leading'], points['wing_middle_leading'])]
        expected = [2 * math.sin(math.radians(-30)),
                    2 * math.cos(math.radians(30)) * math.cos(math.radians(20)),
                    2 * math.cos(math.radians(30)) * math.sin(math.radians(20))]
        for actual, value in zip(delta, expected):
            self.assertAlmostEqual(actual, value)
        edges = {item['id']: item for item in evaluated['wireframe']['edges']}
        self.assertEqual(edges['wing_inner_leading']['target'], edges['wing_outer_leading']['source'])
        self.assertAlmostEqual(math.dist(points['wing_root_leading'], points['wing_middle_leading']), 2)

    def test_angle_line_rejects_invalid_normal_reference_and_length(self):
        for changed, message in (
            ({'realize_innerSupport.ny': '0', 'realize_innerSupport.nz': '0'}, 'normal must be nonzero'),
            ({'realize_spanReferenceEnd.dy': '0 m', 'realize_spanReferenceEnd.dz': '1 m'}, 'perpendicular'),
            ({'realize_innerLeading.length': '-1 m'}, 'length must be positive'),
        ):
            with self.subTest(changed=changed), self.assertRaisesRegex(ValueError, message):
                source = (REVIEW / 'ThreeSectionWing.mt').read_text(encoding='utf-8')
                for target, value in changed.items():
                    method_name, port = target.split('.')
                    source = source.replace(port + ' = ' + {
                        'realize_innerSupport.ny': 'sin(configuration.innerElevation)',
                        'realize_innerSupport.nz': '-cos(configuration.innerElevation)',
                        'realize_spanReferenceEnd.dy': '1 m',
                        'realize_spanReferenceEnd.dz': '0 m',
                        'realize_innerLeading.length': 'configuration.innerDistance',
                    }[target] + ';', port + ' = ' + value + ';', 1)
                parsed = parse_descriptor(source)
                descriptor = self.descriptor()
                for target in changed:
                    expression = next(item['expression'] for item in parsed['method_bindings'] if item['target'] == target)
                    next(item for item in descriptor['method_bindings'] if item['target'] == target)['expression'] = expression
                compile_descriptor(descriptor, self.catalog)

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
        self.assertEqual({item['definition']['anchor_point_id'] for item in sections},
                         {'wing_root_leading', 'wing_middle_leading', 'wing_tip_leading'})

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

    def test_wall_geometry_is_not_centered_at_world_origin(self):
        result = self.compile('StraightWall')
        points = result['wireframe']['points']
        # The saved wall includes a reused four-point rectangular profile.
        self.assertEqual(len(points), 14)
        self.assertEqual(len(result['wireframe']['edges']), 13)
        for axis, expected in enumerate(((0, 5), (0, 0.27), (0, 2))):
            self.assertEqual((min((p['coordinates'][axis] for p in points)), max((p['coordinates'][axis] for p in points))), expected)
        changed = evaluate_point_line_recipe(result['geometry'], result['recipe'], self.catalog, {'wall_height': 4})
        self.assertEqual(max((p['coordinates'][2] for p in changed['wireframe']['points'])), 4)
        self.assertEqual(len(result['methods']), 28)
        self.assertEqual(len(result['geometry']['coordinate_frames']), 1)
        self.assertEqual(result['geometry']['placements'], [])
        self.assertEqual(result['placements'], [])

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
        descriptor['method_bindings'] = [item for item in descriptor['method_bindings'] if item['target'] != 'realize_rootLeading.x']
        with self.assertRaisesRegex(DescriptorError, 'requires x, y and z'):
            compile_descriptor(descriptor, self.catalog)

    def test_reject_wrong_namespace_and_wrong_object_input_types(self):
        descriptor = self.descriptor()
        descriptor['methods'][0]['class'] = 'Geometry.DoesNotExist.PointXYZ'
        with self.assertRaisesRegex(DescriptorError, 'Unavailable'):
            compile_descriptor(descriptor, self.catalog)
        descriptor = self.descriptor()
        binding = next((item for item in descriptor['method_bindings'] if item['target'] == 'realize_rootChord.startPoint'))
        binding['expression'] = {'kind': 'ref', 'path': ['geometryObjects', 'rootSection']}
        with self.assertRaisesRegex(DescriptorError, 'not compatible'):
            compile_descriptor(descriptor, self.catalog)

    def test_reject_frame_and_property_cycles(self):
        descriptor = self.descriptor()
        descriptor['frames'][0]['properties']['parent'] = {'kind': 'ref', 'path': ['world']}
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
        binding = next((item for item in descriptor['method_bindings'] if item['target'] == 'realize_rootLeading.x'))
        binding['expression'] = {'kind': 'call', 'name': '__import__', 'arguments': []}
        with self.assertRaisesRegex(DescriptorError, 'Unsupported descriptor expression'):
            compile_descriptor(descriptor, self.catalog)

    def test_units_are_checked_through_arithmetic_and_method_bindings(self):
        for value in ('5 deg * 1', '1 m * 2 m', 'sin(2 m)', '1 m / 2 deg'):
            with self.subTest(value=value), self.assertRaises(DescriptorError):
                descriptor = parse_descriptor('MT BadUnits { geometryObjects { object Point p { coordinates [' + value + ', 0 m, 0 m]; } } }')
                compile_descriptor(descriptor, self.catalog)
        descriptor = self.descriptor()
        binding = next((item for item in descriptor['method_bindings'] if item['target'] == 'realize_rootLeading.x'))
        binding['expression'] = {'kind': 'number', 'value': 5, 'unit': 'deg'}
        with self.assertRaisesRegex(DescriptorError, 'length property'):
            compile_descriptor(descriptor, self.catalog)

    def test_fixed_quaternion_rotates_the_shared_frame_and_method_geometry(self):
        descriptor = self.descriptor()
        descriptor['frames'][0]['properties']['rotation'] = {'kind': 'list', 'items': [{'kind': 'number', 'value': value} for value in (0, 0, math.sqrt(0.5), math.sqrt(0.5))]}
        result = compile_descriptor(descriptor, self.catalog)
        point = next((item for item in result['wireframe']['points'] if item['id'] == 'wing_root_leading'))
        self.assertAlmostEqual(point['coordinates'][0], 0)
        self.assertAlmostEqual(point['coordinates'][1], 2.8)
        self.assertAlmostEqual(point['coordinates'][2], 0.5)
        source_point = next((item for item in result['geometry']['geometry_objects'] if item['id'] == point['id']))
        self.assertEqual(source_point['definition']['local_frame_id'], 'wing_world')
        self.assertNotIn('placement_id', source_point['definition'])
        self.assertEqual(len(source_point['definition']['local_coordinate_expressions']), 3)
        inner = next(item for item in result['geometry']['geometry_objects'] if item['id'] == 'wing_inner_support')
        self.assertEqual(inner['definition']['normal'], [0, 0, -1])

    def test_module_resolution_is_library_confined_and_cycle_checked(self):
        with self.assertRaisesRegex(DescriptorError, 'inside the library'):
            load_descriptor(ROOT / 'README.md', LIBRARY)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = 'MT X { geometryObjects { module X child; object Point p { coordinates [0 m, 0 m, 0 m]; } } }'
            (root / 'X.mt').write_text(source, encoding='utf-8')
            with self.assertRaisesRegex(DescriptorError, 'Cyclic'):
                load_descriptor(root / 'X.mt', root)
            (root / 'Child.mt').write_text('MT Child { geometry { frame CoordinateFrame local { translation [1 m, 0 m, 0 m]; } object Point p { origin Provided; coordinates [0 m, 0 m, 0 m]; frame local; } } }', encoding='utf-8')
            (root / 'Parent.mt').write_text('MT Parent { geometry { frame CoordinateFrame world { translation [0 m, 0 m, 0 m]; } module Child part; } }', encoding='utf-8')
            with self.assertRaisesRegex(DescriptorError, 'frame must be identity'):
                load_descriptor(root / 'Parent.mt', root)

    def test_no_standalone_provenance_section_is_required(self):
        for path in REVIEW.rglob('*.mt'):
            self.assertNotIn('provenance {', path.read_text(encoding='utf-8'))

    def test_compact_syntax_and_legacy_syntax_have_the_same_meaning(self):
        compact = 'MT X { geometryObjects { object Point p { origin Derived; } } geometryMethods { module Geometry.Points.PointXYZ pM = geometryObjects.p; pM.x = 1 m; pM.y = 2 m; pM.z = 3 m; } }'
        legacy = compact.replace('pM = geometryObjects.p;', 'pM; realize geometryObjects.p using pM;').replace('pM.x = 1 m; pM.y = 2 m; pM.z = 3 m;', 'bindings { pM.x = 1 m; pM.y = 2 m; pM.z = 3 m; }')
        self.assertEqual(compile_descriptor(parse_descriptor(compact), self.catalog)['wireframe'], compile_descriptor(parse_descriptor(legacy), self.catalog)['wireframe'])

    def test_unified_geometry_uses_library_point_method(self):
        source = ('MT X { geometry { object Point p { origin Derived; } '
                  'geometry.p = module Geometry.Points.PointXYZ { x = 1 m; y = 2 m; z = 3 m; }; } }')
        result = compile_descriptor(parse_descriptor(source), self.catalog)
        self.assertEqual(result['wireframe']['points'][0]['coordinates'], [1, 2, 3])
        self.assertEqual(len(result['recipe']['methods']), 1)
        self.assertEqual(self.catalog_method(result['recipe']['methods'][0])['mt_name'], 'PointXYZ')

    def test_derived_shape_requires_a_catalog_producer(self):
        source = 'MT X { geometry { object Point p { origin Derived; coordinates [1 m, 2 m, 3 m]; } } }'
        with self.assertRaisesRegex(DescriptorError, 'producing library method'):
            compile_descriptor(parse_descriptor(source), self.catalog)
        source = source.replace('origin Derived', 'origin Provided')
        self.assertEqual(len(compile_descriptor(parse_descriptor(source), self.catalog)['wireframe']['points']), 1)

    def test_split_source_migrates_without_changing_comments_or_strings(self):
        source = ('MT X { geometryObjects { // geometryObjects.p remains in a comment\n'
                  'object Point p { origin Derived; label "geometryObjects.p"; } } '
                  'geometryMethods { geometryObjects.p = module Geometry.Points.PointXYZ '
                  '{ x = 1 m; y = 2 m; z = 3 m; }; } }')
        migrated = migrate_source(source)
        self.assertEqual([row['name'] for row in sections(migrated)], ['geometry'])
        self.assertIn('// geometryObjects.p remains in a comment', migrated)
        self.assertIn('label "geometryObjects.p"', migrated)
        self.assertIn('geometry.p = module Geometry.Points.PointXYZ', migrated)
        self.assertEqual(migrate_source(migrated), migrated)
        self.assertEqual(compile_descriptor(parse_descriptor(source), self.catalog)['wireframe'],
                         compile_descriptor(parse_descriptor(migrated), self.catalog)['wireframe'])

    def test_spatial_descriptors_have_one_frame_and_data_definitions_need_none(self):
        for path in LIBRARY.rglob('*.mt'):
            with self.subTest(path=path):
                source = path.read_text(encoding='utf-8')
                frame = require_local_frame(source)
                if any(row['name'] == 'geometry' for row in sections(source)):
                    self.assertTrue(frame)
                else:
                    self.assertEqual(frame, '')
                self.assertEqual(migrate_local_frame(source), source)

    def test_extra_frames_require_method_input_migration(self):
        source = ('MT X { geometry { frame CoordinateFrame world { translation [0 m, 0 m, 0 m]; } '
                  'frame CoordinateFrame shifted { parent world; translation [2 m, 0 m, 0 m]; } '
                  'object Point p { origin Derived; frame shifted; } '
                  'geometry.p = module Geometry.Points.PointXYZ { x = 1 m; y = 0 m; z = 0 m; }; } }')
        with self.assertRaisesRegex(ValueError, 'exactly one local frame'):
            migrate_local_frame(source)
        rejected = source.replace('frame CoordinateFrame shifted', 'placement shifted')
        with self.assertRaisesRegex(DescriptorError, 'placement is no longer supported'):
            parse_descriptor(rejected)

    def test_all_authored_placement_forms_are_rejected(self):
        sources = (
            'placement shifted { translation [1 m, 0 m, 0 m]; }',
            'object Point p { placement world; origin Provided; coordinates [0 m, 0 m, 0 m]; }',
            'object CrossSection section { profilePlacement world; origin Provided; }',
            'module Geometry.Points.PointXYZ p { placement world; x = 0 m; y = 0 m; z = 0 m; };',
            'object Point p { origin Derived; method Geometry.Points.PointXYZ { placement world; x = 0 m; y = 0 m; z = 0 m; }; }',
            'object Point p { origin Provided; coordinates [0 m, 0 m, 0 m]; } geometry.p.placement = world;',
        )
        for fragment in sources:
            with self.subTest(fragment=fragment), self.assertRaisesRegex(DescriptorError, 'placement is no longer supported'):
                parse_descriptor('MT X { geometry { frame CoordinateFrame world { translation [0 m, 0 m, 0 m]; } ' + fragment + ' } }')

    def test_missing_local_frame_is_added_and_multiple_are_rejected(self):
        source = 'MT X { geometry { object Point p { origin Provided; coordinates [0 m, 0 m, 0 m]; } } }'
        with self.assertRaisesRegex(ValueError, 'exactly one'):
            require_local_frame(source)
        self.assertEqual(require_local_frame(migrate_local_frame(source)), 'localFrame')
        duplicate = migrate_local_frame(source).replace('object Point p',
            'frame CoordinateFrame extra { translation [0 m, 0 m, 0 m]; } object Point p')
        with self.assertRaisesRegex(ValueError, 'exactly one'):
            require_local_frame(duplicate)

    def test_rib_source_round_trips_without_authored_placements(self):
        result = self.compile('RibFrameRectangles')
        authored = (REVIEW / 'RibFrameRectangles.mt').read_text(encoding='utf-8')
        self.assertEqual(authored.count('module Geometry.Profiles.RectangleProfile2 rib'), 7)
        self.assertEqual(authored.count('module Geometry.Curves.TwoPointLine rail'), 8)
        self.assertEqual(authored.count('module old.DescriptorReview.library.ds ds_reuse_'), 3)
        self.assertIn('module old.DescriptorReview.library.ds ds {', authored)
        self.assertIn('module Geometry.Assembly.GeometryGroup frameAssembly {', authored)
        self.assertNotIn('object Profile ', authored)
        self.assertNotIn('object Line ', authored)
        self.assertNotIn('object GeometricAssembly ', authored)
        self.assertNotIn('placement ', authored)
        self.assertFalse(any(item.get('placement_id') for item in result['recipe']['methods'] if item['output_object_id'].startswith('rib_frame_rib') and '.' not in item['output_object_id']))
        self.assertEqual(len(result['wireframe']['points']), 28)
        self.assertEqual(len(result['wireframe']['edges']), 52)
        self.assertEqual(len(result['geometry']['coordinate_frames']), 1)
        self.assertEqual(result['geometry']['placements'], [])
        assembly = next(item for item in result['recipe']['objects'] if item['id'] == 'rib_frame_frame_assembly')
        self.assertIsNotNone(assembly['producer_method_instance_id'])
        stretched = evaluate_point_line_recipe(result['geometry'], result['recipe'], self.catalog,
                                                {'rib_frame_length': 9000})
        points = {item['id']: item['coordinates'] for item in stretched['wireframe']['points']}
        self.assertEqual(points['rib_frame_rib6_top_right'], [9, 4, 3])
        source = model_source(result['architecture'], result['geometry'], result['recipe'], self.catalog, LIBRARY)
        require_local_frame(source)
        self.assertNotIn('placement ', source)
        regenerated = compile_descriptor(parse_descriptor(source), self.catalog)
        self.assertEqual(result['wireframe'], regenerated['wireframe'])

    def test_rib_method_inputs_name_station_offsets(self):
        source = (REVIEW / 'RibFrameRectangles.mt').read_text(encoding='utf-8')
        for station in range(7):
            self.assertIn(f'ox = configuration.length * {station}.0 / 6.0;' if station else 'ox = 0.0;', source)

    def test_three_section_wing_has_one_frame_and_no_authored_placements(self):
        result = self.compile('ThreeSectionWing')
        geometry = result['geometry']
        self.assertEqual([item['id'] for item in geometry['coordinate_frames']], ['wing_world'])
        source = (REVIEW / 'ThreeSectionWing.mt').read_text(encoding='utf-8')
        self.assertNotIn('placement ', source)
        self.assertIn('module Geometry.Points.PointOffset tipTrailing {', source)
        self.assertNotIn('object Point ', source)
        self.assertNotIn('object Line ', source)
        self.assertNotIn('object Plane ', source)
        self.assertNotIn('object GeometricAssembly ', source)
        self.assertIn('module Geometry.Assembly.GeometryGroup wingSkeleton {', source)
        self.assertIn('module Geometry.Assembly.GeometryGroup wingAssembly {', source)
        self.assertEqual(len(geometry['placements']), 0)
        root = next(item for item in geometry['geometry_objects'] if item['id'] == 'wing_root_section')
        self.assertEqual(root['definition']['anchor_point_id'], 'wing_root_leading')
        self.assertEqual(root['definition']['profileScale'], 1)
        tip = next(item for item in geometry['geometry_objects'] if item['id'] == 'wing_tip_trailing')
        self.assertEqual(tip['type'], 'Point')
        self.assertEqual(tip['definition']['origin'], 'Derived')
        self.assertEqual(tip['definition']['state'], 'Resolved')
        self.assertEqual(tip['definition']['local_frame_id'], 'wing_world')

    def test_migrated_library_examples_compile_without_placements(self):
        paths = (
            'User Library/old/DescriptorReview/StraightWall.mt',
            'User Library/old/DescriptorReview/StraightWallRectangles.mt',
            'User Library/old/DescriptorReview/RibFrameRectangles.mt',
            'User Library/old/DescriptorReview/ThreeSectionWing.mt',
            'User Library/old/ConceptAircraft/library/Fuselage.mt',
            'User Library/old/ConceptAircraft/library/Wing.mt',
        )
        for relative in paths:
            with self.subTest(path=relative):
                path = LIBRARY / relative
                source = path.read_text(encoding='utf-8')
                self.assertNotIn('placement ', source)
                self.assertEqual(require_local_frame(source), next(row['id'] for row in parse_descriptor(source)['frames']))
                descriptor = load_descriptor(path, LIBRARY)
                result = compile_descriptor(descriptor, self.catalog, design_id=descriptor['metadata'].get('designId'))
                self.assertEqual(result['geometry']['placements'], [])
                self.assertFalse(result['warnings'] and any('Unresolved' in warning for warning in result['warnings']))
                regenerated = model_source(result['architecture'], result['geometry'], result['recipe'], self.catalog, LIBRARY)
                self.assertNotIn('placement ', regenerated)
                parse_descriptor(regenerated)

    def test_wing_assemblies_are_produced_by_library_method_with_ordered_members(self):
        result = self.compile('ThreeSectionWing')
        relations = result['geometry']['geometry_relations']
        expected = {
            'wing_wing_skeleton': ['root_chord', 'middle_chord', 'tip_chord', 'inner_leading',
                                   'outer_leading', 'inner_trailing', 'outer_trailing'],
            'wing_wing_assembly': ['root_section', 'middle_section', 'tip_section', 'wing_skeleton'],
        }
        for assembly_id, suffixes in expected.items():
            with self.subTest(assembly=assembly_id):
                members = sorted((row for row in relations if row['subject_id'] == assembly_id
                                  and row['predicate'] == 'OrderedMember'), key=lambda row: row['sequence_index'])
                self.assertEqual([row['object_id'] for row in members], ['wing_' + name for name in suffixes])
                self.assertTrue(all(row['provenance'] == 'Derived' for row in members))
                assembly = next(row for row in result['geometry']['geometry_objects'] if row['id'] == assembly_id)
                self.assertEqual(assembly['definition']['origin'], 'Derived')
                self.assertTrue(assembly['definition']['evaluated_by_method'])
        self.assertFalse(any('GeometricAssembly' in warning for warning in result['warnings']))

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
                require_local_frame(source)
                self.assertEqual([row['name'] for row in sections(source)].count('geometry'), 1)
                self.assertNotIn('geometryObjects {', source)
                self.assertNotIn('geometryMethods {', source)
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

    def test_point_offset_applies_local_frame_rotation_and_scale_without_translating_delta(self):
        # Isolate frame transformation from the wall's reused XZ rectangle;
        # changing that wall to an X sweep makes the saved rectangle degenerate.
        descriptor = parse_descriptor('''MT OffsetFrame {
          geometry {
            frame CoordinateFrame world { translation [3 m,5 m,7 m]; rotation [0,0,0,1]; scale [1,1,1]; }
            object Point bottom { frame world; origin Derived; }
            object Point top { frame world; origin Derived; }
            module Geometry.Points.PointXYZ bottomM = geometry.bottom;
            bottomM.x = 1 m; bottomM.y = 0 m; bottomM.z = 0 m;
            module Geometry.Points.PointOffset topM = geometry.top;
            topM.referencePoint = geometry.bottom;
            topM.dx = 2 m; topM.dy = 0 m; topM.dz = 0 m;
          }
        }''')
        frame = next((item for item in descriptor['frames'] if item['id'] == 'world'))
        frame['properties']['rotation'] = {'kind': 'list', 'items': [{'kind': 'number', 'value': value} for value in (0, 0, math.sqrt(0.5), math.sqrt(0.5))]}
        frame['properties']['scale'] = {'kind': 'list', 'items': [{'kind': 'number', 'value': value} for value in (2, 1, 1)]}
        result = compile_descriptor(descriptor, self.catalog)
        points = {item['id']: item['coordinates'] for item in result['wireframe']['points']}
        bottom, top = (next(v for k,v in points.items() if k.endswith('_'+name)) for name in ('bottom','top'))
        delta = [a - b for a,b in zip(top,bottom)]
        for value, expected in zip(delta, (0, 4, 0)):
            self.assertAlmostEqual(value, expected)
        for value, expected in zip(bottom, (3,7,7)):
            self.assertAlmostEqual(value, expected)

    def test_degenerate_reused_wall_rectangle_is_rejected(self):
        descriptor = self.descriptor('StraightWall')
        body = next(item for item in descriptor['objects'] if item['id'] == 'body')
        body['properties']['direction'] = {'kind':'list','items':[{'kind':'number','value':x} for x in (1,0,0)]}
        with self.assertRaisesRegex(EvaluationError, 'positive constraint failed'):
            compile_descriptor(descriptor, self.catalog)
if __name__ == '__main__':
    unittest.main()
