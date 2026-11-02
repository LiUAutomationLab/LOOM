import math
import unittest
from pathlib import Path
from mt_diagram_annotations import diagram_positions, patch_diagram, only_diagram_changed
from studio_source_editing import authored_workspace, project_source
from tests import test_mt_source_authoring as fixtures
EXAMPLE, POINT = (fixtures.EXAMPLE, fixtures.POINT)

class DiagramTests(unittest.TestCase):

    def test_patch_preserves_other_annotation_settings(self):
        source = 'MT A { annotation { diagram { canvas width 600 height 400; place point x 1 y 2; } parameterView x tab "Position"; preferredView diagram; } }'
        updated = patch_diagram(source, {'point': {'x': -10, 'y': 40}, '@view/["focused"]::point': {'x': 90, 'y': 15}})
        self.assertEqual(diagram_positions(updated)['point'], {'x': -10, 'y': 40})
        self.assertIn('canvas width 600 height 400;', updated)
        self.assertIn('parameterView x tab "Position";', updated)
        self.assertIn('preferredView diagram;', updated)
        self.assertIn('@view/["focused"]::point', diagram_positions(updated))
        self.assertEqual(patch_diagram(updated, diagram_positions(updated)), updated)
        self.assertTrue(only_diagram_changed(source, updated))
        self.assertFalse(only_diagram_changed(source, updated.replace('tab "Position"', 'tab "Other"')))

    def test_no_annotation_and_comments_are_handled(self):
        source = 'MT A { naturalLanguage { summary "A"; } }'
        updated = patch_diagram(source, {'node': {'x': 10, 'y': 20}})
        self.assertEqual(diagram_positions(updated), {'node': {'x': 10, 'y': 20}})
        source = 'MT A { annotation { diagram { // place fake x 2 y 3;\n place real x 4 y 5; } } }'
        self.assertEqual(set(diagram_positions(source)), {'real'})

    def test_invalid_coordinates_are_rejected(self):
        for position in ({'x': math.inf, 'y': 2}, {'x': '3', 'y': 2}, {'x': 1}):
            with self.assertRaises(ValueError):
                patch_diagram('MT A {}', {'node': position})

class DiagramSourceTests(unittest.TestCase):
    setUp = fixtures.SourceAuthoringTests.setUp
    tearDown = fixtures.SourceAuthoringTests.tearDown

    def test_projection_layout_does_not_change_geometry(self):
        before = authored_workspace(self.root, EXAMPLE, catalog_revision_id=7)
        result = project_source(self.root, {'source_path': EXAMPLE, 'source': before['source'], 'geometry': before['geometry'], 'recipe': before['recipe'], 'node_positions': {'geometry_start_point': {'x': 55, 'y': 66}}})
        self.assertEqual(result['layout_positions']['geometry_start_point'], {'x': 55, 'y': 66})
        self.assertEqual(result['wireframe'], before['wireframe'])
        self.assertTrue(only_diagram_changed(before['source'], result['source']))
        self.assertIn('preferredView diagram;', result['source'])

    def test_new_class_is_local_and_has_selected_node_annotations(self):
        from mt_class_extraction import extract_class
        before = authored_workspace(self.root, EXAMPLE)
        result = extract_class(self.root, {'source_path': EXAMPLE, 'class_name': 'LocalPair', 'geometry': before['geometry'], 'recipe': before['recipe'], 'node_ids': ['geometry_start_point', 'geometry_end_point'], 'node_positions': {'geometry_start_point': {'x': 100, 'y': 200}, 'geometry_end_point': {'x': 100, 'y': 400}}}, before['catalog'])
        self.assertEqual(Path(result['source_path']).parent, Path('User Library/old/Examples/library'))
        self.assertEqual(result['qualified_name'], 'Examples.library.LocalPair')
        self.assertEqual(set(diagram_positions(result['source'])), {'startPoint', 'endPoint'})
        self.assertTrue(next((row for row in result['catalog']['methods'] if row['source_path'] == result['source_path']))['selectable'])
