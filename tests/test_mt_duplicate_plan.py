import shutil
import tempfile
import unittest
from pathlib import Path

from mt_duplicate_plan import inspect_instances, preview_duplicate, preview_group_between, suggest_duplicate
from mt_knowledge import KnowledgeIndex
from mt_source_document import read_source


LIBRARY = Path(__file__).resolve().parents[1] / 'model_library'
MODEL = 'User Library/old/DescriptorReview/RibFrameRectangles.mt'


class DuplicatePlanTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / 'model_library'
        shutil.copytree(LIBRARY, self.root)
        shutil.copy2(Path(__file__).parent / 'fixtures' / 'RibFrameRectangles.unreused.mt', self.root / MODEL)
        self.index = KnowledgeIndex(self.root)
        self.source = read_source(self.root / MODEL)
        self.payload = {'project': 'DescriptorReview', 'source_path': MODEL, 'source': self.source,
                        'target_symbol': 'geometry.rib6'}

    def tearDown(self):
        self.temp.cleanup()

    def test_kg_instances_reveal_parameter_pattern_and_suggest_next_offset(self):
        graph = self.index.graph('DescriptorReview', MODEL)
        method = {'qualified_name': 'Geometry.Profiles.RectangleProfile2',
                  'signature': {'value_inputs': [{'name': port} for port in
                                ('plane', 'lx', 'ly', 'lz', 'ox', 'oy', 'oz', 'cx', 'cy', 'cz')],
                                'geometry_inputs': []}}
        instances = inspect_instances(graph, method)
        self.assertEqual(len(instances), 7)
        self.assertEqual(instances[-1]['bindings']['ly'], 'configuration.width')
        self.assertEqual(instances[-1]['bindings']['lz'], 'configuration.height')
        suggestion = suggest_duplicate(instances, 'geometry.rib6')
        self.assertEqual((suggestion['alias'], suggestion['label']), ('rib7', 'Rib 8'))
        self.assertEqual(suggestion['bindings']['ox'], 'configuration.length * 7.0 / 6.0')
        self.assertIn('configuration.width', suggestion['configuration_parameters'])

    def test_preview_compiles_editable_draft_without_saving_or_connecting_rails(self):
        plan = preview_duplicate(self.root, self.index, self.payload)
        self.assertEqual(plan['new_symbol'], 'geometry.rib7')
        self.assertIn('ox = configuration.length * 7.0 / 6.0;', plan['block'])
        self.assertTrue(plan['verification']['compiled'])
        self.assertEqual((plan['verification']['added_points'], plan['verification']['added_lines']), (4, 4))
        self.assertFalse(plan['connections_added'])
        self.assertEqual(read_source(self.root / MODEL), self.source)
        edited = dict(plan['bindings'], ox='configuration.length * 7.5 / 6.0')
        changed = preview_duplicate(self.root, self.index, {**self.payload, 'bindings': edited})
        self.assertIn('ox = configuration.length * 7.5 / 6.0;', changed['block'])
        self.assertNotEqual(plan['plan_id'], changed['plan_id'])

    def test_rejects_duplicate_name_and_invalid_expression(self):
        with self.assertRaisesRegex(ValueError, 'already uses'):
            preview_duplicate(self.root, self.index, {**self.payload, 'alias': 'rib6'})
        with self.assertRaisesRegex(ValueError, 'exactly the copied'):
            preview_duplicate(self.root, self.index, {**self.payload, 'bindings': {'ox': '0 mm'}})

    def test_preview_ds_between_new_ribs_uses_the_unsaved_draft(self):
        draft = preview_duplicate(self.root, self.index, self.payload)['proposed_source']
        plan = preview_group_between(self.root, self.index, {
            'project': 'DescriptorReview', 'source_path': MODEL, 'source': draft,
            'template_path': 'User Library/old/DescriptorReview/library/ds.mt',
            'providers': ['geometry.rib6', 'geometry.rib7']})
        self.assertEqual(plan['input_map']['input_rib5_top_left'], 'geometry.rib6.topLeft')
        self.assertEqual(plan['input_map']['input_rib6_top_left'], 'geometry.rib7.topLeft')
        self.assertEqual(plan['verification']['added_lines'], 4)
        self.assertTrue(plan['verification']['existing_wireframe_preserved'])
        self.assertGreater(len(plan['verification']['parameter_cases']), 1)
        self.assertTrue(plan['assembly_membership_added'])
        self.assertIn('geometry.rib7', plan['assembly_members_added'])
        self.assertEqual(len(plan['assembly_members_added']), 5)
        self.assertIn(plan['outputs'][0], plan['proposed_source'])
        self.assertIn('module old.DescriptorReview.library.ds', plan['block'])
        self.assertEqual(read_source(self.root / MODEL), self.source)
        with self.assertRaisesRegex(ValueError, 'already connects'):
            preview_group_between(self.root, self.index, {
                'project': 'DescriptorReview', 'source_path': MODEL, 'source': plan['proposed_source'],
                'template_path': 'User Library/old/DescriptorReview/library/ds.mt',
                'providers': ['geometry.rib6', 'geometry.rib7']})


if __name__ == '__main__':
    unittest.main()
