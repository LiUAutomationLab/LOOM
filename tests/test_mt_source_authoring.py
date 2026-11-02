from __future__ import annotations
import copy
import shutil
import tempfile
import unittest
from pathlib import Path
from kg2_methods import compile_catalog
from mt_class_extraction import extract_class
from mt_source_document import content_hash, read_source
from studio_source_editing import authored_workspace, project_source, save_source
ROOT = Path(__file__).resolve().parents[1] / 'model_library'
POINT = 'Standard Library/Geometry/02Points/PointXYZ.mt'
EXAMPLE = 'User Library/old/Examples/Geometry/01PointAndLine/PointLineExample.mt'
WING = 'User Library/old/DescriptorReview/ThreeSectionWing.mt'
RIBS = 'User Library/old/DescriptorReview/RibFrameRectangles.mt'

class SourceAuthoringTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / 'library'
        shutil.copytree(ROOT, self.root)

    def tearDown(self):
        self.temp.cleanup()

    def test_source_is_the_actual_class_and_all_angle_inputs_are_visible(self):
        path = 'Standard Library/Geometry/04Curves/AngleNormalLine.mt'
        workspace = authored_workspace(self.root, path)
        self.assertEqual(workspace['source'], read_source(self.root / path))
        self.assertNotIn('library_preview', workspace['source'])
        self.assertEqual(set(workspace['recipe']['methods'][0]['inputs']), {'startPoint', 'referenceLine', 'referencePlane'})
        self.assertEqual(workspace['recipe']['objects'][0]['type'], 'Line')

    def test_parameter_edits_preserve_annotations_and_save_the_real_file(self):
        workspace = authored_workspace(self.root, POINT)
        geometry = copy.deepcopy(workspace['geometry'])
        geometry['parameters'][0]['default_value'] = 2
        result = project_source(self.root, {'source_path': POINT, 'source': workspace['source'], 'geometry': geometry, 'recipe': workspace['recipe']})
        self.assertIn('default 2 m', result['source'])
        self.assertIn('parameterView x tab "Position"', result['source'])
        saved = save_source(self.root, POINT, result['source'], workspace['content_hash'])
        self.assertEqual(saved['source'], read_source(self.root / POINT))
        self.assertTrue(Path(saved['backup']).is_file())
        with self.assertRaisesRegex(ValueError, 'changed on disk'):
            save_source(self.root, POINT, workspace['source'], workspace['content_hash'])

    def test_invalid_source_and_paths_cannot_overwrite_files(self):
        workspace = authored_workspace(self.root, POINT)
        with self.assertRaises(ValueError):
            save_source(self.root, POINT, workspace['source'][:-8], workspace['content_hash'])
        self.assertEqual(content_hash(read_source(self.root / POINT)), workspace['content_hash'])
        with self.assertRaises(ValueError):
            save_source(self.root, '../outside.mt', workspace['source'], workspace['content_hash'])

    def test_graph_edit_does_not_discard_geometry_comments(self):
        workspace = authored_workspace(self.root, EXAMPLE)
        self.assertFalse(workspace['node_edit_error'])
        self.assertIn('containing comments', authored_workspace(self.root, WING)['node_edit_error'])
        source = workspace['source'].replace('geometry {', 'geometry {\n    // An authored note.', 1)
        recipe = copy.deepcopy(workspace['recipe'])
        recipe['objects'][0]['label'] = 'Changed'
        with self.assertRaisesRegex(ValueError, 'cannot safely rewrite'):
            project_source(self.root, {'source_path': EXAMPLE, 'source': source,
                                       'geometry': workspace['geometry'], 'recipe': recipe})

    def test_rib_methods_stay_direct_after_node_edit(self):
        workspace = authored_workspace(self.root, RIBS)
        self.assertFalse(workspace['node_edit_error'])
        self.assertEqual(len(workspace['geometry']['coordinate_frames']), 1)
        self.assertNotIn('placement ', workspace['source'])
        recipe = copy.deepcopy(workspace['recipe'])
        next(item for item in recipe['objects'] if item['id'] == 'rib_frame_rib0')['label'] = 'First rib'
        result = project_source(self.root, {'source_path': RIBS, 'source': workspace['source'],
                                             'geometry': workspace['geometry'], 'recipe': recipe})
        self.assertFalse(result['compilation_error'])
        self.assertIn('module Geometry.Profiles.RectangleProfile2 rib0 {', result['source'])
        self.assertNotIn('placement ', result['source'])
        self.assertIn('ox = 0.0 m;', result['source'])
        self.assertIn('label "First rib";', result['source'])
        self.assertIn('module Geometry.Assembly.GeometryGroup frameAssembly {', result['source'])
        self.assertNotIn('object Profile ', result['source'])
        self.assertEqual(next(item for item in result['recipe']['objects'] if item['id'] == 'rib_frame_rib0')['label'], 'First rib')
        self.assertEqual(len(result['geometry']['coordinate_frames']), 1)

    def test_semantically_invalid_descriptor_cannot_be_saved(self):
        workspace = authored_workspace(self.root, WING)
        source = workspace['source'].replace('x = configuration.offsetX + geometry.sectionProfile.airfoil.samples[80][0];',
                                             'x = 5 deg;', 1)
        invalid = authored_workspace(self.root, WING, source)
        self.assertTrue(invalid['compilation_error'])
        with self.assertRaises(ValueError):
            save_source(self.root, WING, source, workspace['content_hash'])
        self.assertEqual(read_source(self.root / WING), workspace['source'])

    def test_wing_dimensions_project_into_source_and_geometry(self):
        workspace = authored_workspace(self.root, WING)
        geometry = copy.deepcopy(workspace['geometry'])
        recipe = copy.deepcopy(workspace['recipe'])
        changes = {'wing_outer_distance': 4, 'wing_inner_sweep': 25, 'wing_outer_sweep': -15}
        for parameter in geometry['parameters']:
            if parameter['id'] in changes:
                parameter['default_value'] = changes[parameter['id']]
        for parameter in recipe['parameters']:
            if parameter['id'] in changes:
                parameter['default_value'] = changes[parameter['id']]
        result = project_source(self.root, {'source_path': WING, 'source': workspace['source'],
                                           'geometry': geometry, 'recipe': recipe})
        self.assertFalse(result['compilation_error'])
        for declaration in ('parameter Length outerDistance default 4 m;',
                            'parameter Angle innerSweep default 25 deg;',
                            'parameter Angle outerSweep default -15 deg;'):
            self.assertIn(declaration, result['source'])
        self.assertIn('module Geometry.Curves.AngleNormalLine outerLeading {', result['source'])
        before = {row['id']: row['coordinates'] for row in workspace['wireframe']['points']}
        after = {row['id']: row['coordinates'] for row in result['wireframe']['points']}
        self.assertNotEqual(before['wing_middle_leading'], after['wing_middle_leading'])
        self.assertNotEqual(before['wing_tip_leading'], after['wing_tip_leading'])

    def test_catalog_cache_isolated_and_invalidated_by_file_change(self):
        first = compile_catalog(self.root)
        first['templates'].clear()
        second = compile_catalog(self.root)
        self.assertTrue(second['templates'])
        path = self.root / POINT
        path.write_text(read_source(path).replace('MT PointXYZ', 'MT PointXYZUpdated', 1), encoding='utf-8')
        third = compile_catalog(self.root)
        self.assertNotEqual(second['content_hash'], third['content_hash'])

    def extraction(self, ids, name):
        workspace = authored_workspace(self.root, EXAMPLE)
        return (workspace, extract_class(self.root, {'class_name': name, 'source_path': EXAMPLE, 'geometry': workspace['geometry'], 'recipe': workspace['recipe'], 'node_ids': ids}, workspace['catalog']))

    def test_two_points_become_one_class_with_two_named_outputs(self):
        workspace, result = self.extraction(['geometry_start_point', 'geometry_end_point'], 'PointPairCheck')
        self.assertEqual(len(result['output_ports']), 2)
        self.assertEqual(result['input_ports'], [])
        self.assertIn('expose Point start_point source geometry.startPoint;', result['source'])
        self.assertIn('expose Point end_point source geometry.endPoint;', result['source'])
        self.assertEqual(len(result['recipe']['composites']), 1)
        self.assertFalse((self.root / result['source_path']).exists(), 'Extraction validation must not write a file')
        untouched_line = next((row for row in result['recipe']['methods'] if row['output_object_id'] == 'geometry_segment'))
        self.assertEqual(untouched_line['inputs'], next((row for row in workspace['recipe']['methods'] if row['output_object_id'] == 'geometry_segment'))['inputs'])

    def test_sequential_groups_remain_independent_after_source_save(self):
        current = authored_workspace(self.root, EXAMPLE)
        roots = []
        for key, name in [('geometry_start_point', 'FirstIndependent'), ('geometry_end_point', 'SecondIndependent')]:
            extracted = extract_class(self.root, {'source_path': EXAMPLE, 'class_name': name, 'geometry': current['geometry'], 'recipe': current['recipe'], 'node_ids': [key]}, current['catalog'])
            class_path = self.root / extracted['source_path']
            class_path.parent.mkdir(parents=True, exist_ok=True)
            class_path.write_text(extracted['source'], encoding='utf-8')
            current = project_source(self.root, {'source_path': EXAMPLE, 'source': current['source'], 'geometry': extracted['geometry'], 'recipe': extracted['recipe'], 'catalog': extracted['catalog']})
            roots.append(extracted['root_object_id'])
        groups = {group['output_object_id']: group for group in current['recipe']['composites']}
        self.assertEqual(set(groups), set(roots))
        self.assertTrue(set(groups[roots[0]]['member_object_ids']).isdisjoint(groups[roots[1]]['member_object_ids']))
        for group in groups.values():
            self.assertEqual(len(group['member_object_ids']), 1)
        saved = save_source(self.root, EXAMPLE, current['source'], current['content_hash'])
        reloaded = authored_workspace(self.root, EXAMPLE)
        self.assertEqual(saved['recipe']['composites'], reloaded['recipe']['composites'])
        self.assertEqual(set(roots), {group['output_object_id'] for group in reloaded['recipe']['composites']})

    def test_line_extraction_exposes_both_external_point_inputs(self):
        _, result = self.extraction(['geometry_segment'], 'LineCheck')
        self.assertEqual(len(result['input_ports']), 2)
        self.assertIn('input Point input_start_point cardinality [1, 1];', result['source'])
        self.assertIn('input Point input_end_point cardinality [1, 1];', result['source'])
        self.assertNotIn('input_start_point.coordinates =', result['source'])

    def test_rib_rails_can_be_extracted_as_reusable_class(self):
        shutil.copy2(Path(__file__).parent / 'fixtures' / 'RibFrameRectangles.unreused.mt', self.root / RIBS)
        workspace = authored_workspace(self.root, RIBS)
        symbols = {'rail4_topLeft', 'rail4_topRight', 'rail4_baseRight', 'rail4_baseLeft'}
        selected = [row['id'] for row in workspace['geometry']['geometry_objects']
                    if row.get('definition', {}).get('mt_symbol') in symbols]
        self.assertEqual(len(selected), 4)
        result = extract_class(self.root, {'source_path': RIBS, 'class_name': 'Rail4Group',
            'geometry': workspace['geometry'], 'recipe': workspace['recipe'], 'node_ids': selected}, workspace['catalog'])
        self.assertEqual(result['source_path'], 'User Library/old/DescriptorReview/library/Rail4Group.mt')
        self.assertEqual(len(result['output_ports']), 4)
        self.assertEqual(len(result['input_ports']), 8)

    def test_extracted_class_and_caller_source_roundtrip(self):
        workspace, result = self.extraction(['geometry_start_point', 'geometry_end_point'], 'RoundTripPair')
        path = self.root / result['source_path']
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(result['source'], encoding='utf-8')
        projected = project_source(self.root, {'source_path': EXAMPLE, 'source': workspace['source'], 'geometry': result['geometry'], 'recipe': result['recipe']})
        self.assertFalse(projected['definition_only'], projected['warnings'])
        self.assertEqual(len(projected['wireframe']['points']), 2)
        self.assertEqual(len(projected['wireframe']['edges']), 1)
        again = project_source(self.root, {'source_path': EXAMPLE, 'source': projected['source'], 'geometry': projected['geometry'], 'recipe': projected['recipe']})
        self.assertFalse(again['definition_only'], again['warnings'])
        self.assertEqual(len(again['wireframe']['points']), 2)

    def test_existing_class_and_non_geometry_only_selections_are_rejected(self):
        workspace = authored_workspace(self.root, EXAMPLE)
        with self.assertRaises(ValueError):
            extract_class(self.root, {'class_name': 'PointXYZ', 'class_path': POINT, 'geometry': workspace['geometry'], 'recipe': workspace['recipe'], 'node_ids': ['geometry_start_point']}, workspace['catalog'])
        with self.assertRaises(ValueError):
            extract_class(self.root, {'class_name': 'Empty', 'geometry': workspace['geometry'], 'recipe': workspace['recipe'], 'node_ids': []}, workspace['catalog'])
if __name__ == '__main__':
    unittest.main()
