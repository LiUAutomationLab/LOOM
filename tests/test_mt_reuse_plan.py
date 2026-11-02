import shutil
import re
import tempfile
import threading
import unittest
import json
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.request import Request, urlopen

from mt_knowledge import KnowledgeIndex
from mt_reuse_plan import apply_reuse, preview_reuse, undo_reuse
from mt_reuse_match import match_line_group
from mt_source_document import content_hash
from point_line_evaluator import evaluate_point_line_recipe
from studio_library_workspace import library_workspace
from studio_server import StudioHandler


LIBRARY = Path(__file__).resolve().parents[1] / 'model_library'
MODEL = 'User Library/old/DescriptorReview/RibFrameRectangles.mt'
TEMPLATE = 'User Library/old/DescriptorReview/library/ds.mt'


class ReusePlanTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / 'model_library'
        shutil.copytree(LIBRARY, self.root)
        shutil.copy2(Path(__file__).parent / 'fixtures' / 'RibFrameRectangles.unreused.mt', self.root / MODEL)
        self.index = KnowledgeIndex(self.root)
        self.payload = {'project': 'DescriptorReview', 'source_path': MODEL,
                        'template_path': TEMPLATE, 'candidate_id': 'ds_reuse_1'}

    def tearDown(self):
        self.temp.cleanup()

    def test_preview_rewrites_one_interval_without_saving(self):
        source = (self.root / MODEL).read_text()
        plan = preview_reuse(self.root, self.index, self.payload)
        self.assertEqual((self.root / MODEL).read_text(), source)
        self.assertEqual([step['id'] for step in plan['steps']], ['inputs', 'instance', 'rewire', 'remove', 'verify'])
        self.assertEqual(len(plan['removed_symbols']), 4)
        self.assertEqual(plan['seed_instance'], 'geometry.ds')
        self.assertEqual(len(plan['seed_inputs']), 8)
        self.assertEqual(len(plan['steps'][0]['geometry_ids']), 8)
        self.assertEqual(len(plan['steps'][3]['geometry_ids']), 4)
        workspace = library_workspace(self.root, MODEL)
        evaluated = evaluate_point_line_recipe(workspace['geometry'], workspace['recipe'], workspace['catalog'])
        edge_ids = {row['id'] for row in evaluated['wireframe']['edges']}
        self.assertEqual(set(plan['steps'][3]['geometry_ids']) & edge_ids,
                         set(plan['steps'][3]['geometry_ids']), (plan['steps'][3]['geometry_ids'], sorted(edge_ids)[:12]))
        self.assertTrue(plan['verification']['compiled'])
        self.assertTrue(plan['verification']['wireframe_equal'])
        self.assertIn('module old.DescriptorReview.library.ds ds_reuse_1', plan['proposed_source'])
        inserted = plan['proposed_source'].split('module old.DescriptorReview.library.ds ds_reuse_1', 1)[1]
        inserted = inserted.split('module Geometry.Curves.TwoPointLine rail1_baseLeft', 1)[0]
        self.assertNotRegex(inserted.rstrip(' \t'), re.compile(r'(?m)^[ \t]+$'))
        self.assertNotIn('module Geometry.Curves.TwoPointLine rail0_baseLeft', plan['proposed_source'])
        self.assertIn('geometry.ds_reuse_1.rail5_base_left', plan['proposed_source'])
        self.assertIn('module Geometry.Profiles.RectangleProfile2 rib0', plan['proposed_source'])

    def test_apply_requires_approval_and_exact_snapshot(self):
        plan = preview_reuse(self.root, self.index, self.payload)
        with self.assertRaisesRegex(ValueError, 'approve'):
            apply_reuse(self.root, self.index, {**self.payload, 'plan_id': plan['plan_id']})
        with self.assertRaisesRegex(ValueError, 'plan changed'):
            apply_reuse(self.root, self.index, {**self.payload, 'plan_id': 'wrong', 'approved': True})
        result = apply_reuse(self.root, self.index, {**self.payload, 'plan_id': plan['plan_id'], 'approved': True})
        self.assertEqual(result['content_hash'], content_hash((self.root / MODEL).read_text()))
        self.assertTrue(Path(result['backup']).exists())
        with self.assertRaises(ValueError):
            apply_reuse(self.root, self.index, {**self.payload, 'plan_id': plan['plan_id'], 'approved': True})

    def test_template_change_invalidates_approved_plan(self):
        plan = preview_reuse(self.root, self.index, self.payload)
        template = self.root / TEMPLATE
        template.write_text(template.read_text() + '\n// revised library source\n')
        with self.assertRaisesRegex(ValueError, 'plan changed'):
            apply_reuse(self.root, self.index, {**self.payload, 'plan_id': plan['plan_id'], 'approved': True})
        self.assertNotIn('ds_reuse_1', (self.root / MODEL).read_text())

    def test_undo_restores_exact_source_and_rejects_intervening_edits(self):
        original = (self.root / MODEL).read_text()
        plan = preview_reuse(self.root, self.index, self.payload)
        result = apply_reuse(self.root, self.index, {**self.payload, 'plan_id': plan['plan_id'], 'approved': True})
        restored = undo_reuse(self.root, self.index, {**self.payload, 'undo_id': result['undo_id']})
        self.assertEqual((self.root / MODEL).read_text(), original)
        self.assertEqual(restored['content_hash'], content_hash(original))
        with self.assertRaisesRegex(ValueError, 'unavailable'):
            undo_reuse(self.root, self.index, {**self.payload, 'undo_id': result['undo_id']})
        next_plan = preview_reuse(self.root, self.index, self.payload)
        next_result = apply_reuse(self.root, self.index, {**self.payload, 'plan_id': next_plan['plan_id'], 'approved': True})
        (self.root / MODEL).write_text((self.root / MODEL).read_text() + '\n// newer user edit\n')
        with self.assertRaisesRegex(ValueError, 'changed after'):
            undo_reuse(self.root, self.index, {**self.payload, 'undo_id': next_result['undo_id']})

    def test_http_preview_and_approved_apply_use_same_plan(self):
        class Handler(StudioHandler):
            library_root = self.root
            def log_message(self, *_):
                pass
        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        def post(route, body):
            url = f'http://127.0.0.1:{server.server_address[1]}{route}'
            with urlopen(Request(url, data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'})) as response:
                return json.load(response)
        try:
            plan = post('/api/reuse/preview', self.payload)
            self.assertTrue(plan['read_only'])
            self.assertEqual(len(plan['steps']), 5)
            result = post('/api/reuse/apply', {**self.payload, 'plan_id': plan['plan_id'], 'approved': True})
            self.assertEqual(result['applied_plan_id'], plan['plan_id'])
            self.assertIn('ds_reuse_1', (self.root / MODEL).read_text())
        finally:
            server.shutdown()
            server.server_close()
            worker.join()

    def test_all_five_intervals_can_be_replaced_one_at_a_time(self):
        replaced = []
        for remaining in range(5, 0, -1):
            matches = match_line_group(self.index, 'DescriptorReview', MODEL, TEMPLATE)
            self.assertEqual(matches['candidate_count'], remaining)
            candidate_id = matches['candidates'][0]['candidate_id']
            plan = preview_reuse(self.root, self.index, {**self.payload, 'candidate_id': candidate_id})
            replaced.extend(plan['removed_symbols'])
            apply_reuse(self.root, self.index, {**self.payload, 'candidate_id': candidate_id,
                                                'plan_id': plan['plan_id'], 'approved': True})
        source = (self.root / MODEL).read_text()
        self.assertEqual(len(replaced), 20)
        self.assertEqual(source.count('module old.DescriptorReview.library.ds '), 6)
        self.assertNotIn('module Geometry.Curves.TwoPointLine rail', source)
        self.assertEqual(match_line_group(self.index, 'DescriptorReview', MODEL, TEMPLATE)['candidate_count'], 0)


if __name__ == '__main__':
    unittest.main()
