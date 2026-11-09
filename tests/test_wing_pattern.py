"""KG + LangGraph pattern continuation: the agent adds ribs exactly as a person would write them.

Proof obligations checked here:
* the request is routed by rule (no language model) to inspect_model and plan_construction;
* the plan comes from the indexed bindings of the existing instances;
* the previewed draft is byte-identical to the same ribs written by hand;
* the draft compiles, evaluates, keeps existing results and adds valid solids;
* nothing is written to disk by planning or previewing; stale or invalid input is refused.
"""
import shutil
import tempfile
import unittest
from pathlib import Path

from mt_knowledge import KnowledgeIndex
from mt_repeat_plan import preview_repeat, requested_count
from mt_source_document import content_hash, read_source
from studio_chat import ChatService
from studio_source_editing import authored_workspace

LIBRARY = Path(__file__).resolve().parents[1] / 'model_library'
FIXTURES = Path(__file__).resolve().parent / 'fixtures' / 'wing_pattern'
PATH = 'User Library/WingTutorial/RibbedWing.mt'
REQUEST = 'Add 2 more WingRib after rib1.'


class NoModel:
    """A configured model that must never be called for this request."""
    def bind_tools(self, *args, **kwargs):
        return self

    def invoke(self, messages):
        raise AssertionError('Library tools must not call a language model')


class WingPatternTests(unittest.TestCase):
    def setUp(self):
        scratch = LIBRARY.parent / '.test-tmp'
        scratch.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=scratch)
        self.root = Path(self.temp.name) / 'model_library'
        shutil.copytree(LIBRARY / 'Standard Library', self.root / 'Standard Library')
        (self.root / 'User Library').mkdir()
        self.index = KnowledgeIndex(self.root)
        self.index.initialize()
        shutil.copytree(FIXTURES / 'WingTutorial', self.root / 'User Library' / 'WingTutorial')
        self.index.register_project('WingTutorial')
        self.chat = ChatService(self.root, index=self.index, model_factory=lambda: None)
        self.payload = {'project': 'WingTutorial', 'source_path': PATH}

    def tearDown(self):
        self.temp.cleanup()

    def hashes(self):
        return {p.relative_to(self.root).as_posix(): content_hash(read_source(p)) for p in self.root.rglob('*.mt')}

    def plan(self, message=REQUEST, chat=None, **extra):
        answer = (chat or self.chat).send({**self.payload, 'message': message, **extra})
        self.assertEqual([t['skill'] for t in answer['trace']], ['inspect_model', 'plan_construction'])
        self.assertEqual(answer['agent_activity']['model_invocations'], 0)
        return answer, answer['observations'][-1]['result']['repeat']

    def preview(self, repeat, **changes):
        return preview_repeat(self.root, self.index, {**self.payload, 'source_hash': repeat['source_hash'],
                                                      'source_set_hash': repeat['source_set_hash'],
                                                      'method': repeat['method'], 'proposed': repeat['proposed'], **changes})

    def test_plan_reads_the_pattern_from_the_kg_without_a_model(self):
        before = self.hashes()
        answer, repeat = self.plan()
        routes = [e['routing'] for e in answer['agent_activity']['events'] if e['stage'] == 'supervisor']
        self.assertEqual(routes, ['deterministic', 'tool_evidence'])
        self.assertEqual([i['alias'] for i in repeat['instances']], ['rib0', 'rib1'])
        self.assertEqual(repeat['varying'], {'station': {'values': ['-0.2 * halfSpan', '-0.4 * halfSpan'],
                                                         'next': ['-0.6 * halfSpan', '-0.8 * halfSpan']}})
        self.assertEqual([p['alias'] for p in repeat['proposed']], ['rib2', 'rib3'])
        self.assertEqual(len(repeat['copied']), 7)
        self.assertEqual(repeat['collections'], [{'name': 'ribs', 'port': 'solid'}])
        self.assertIn('Nothing has been built or saved yet', answer['reply'])
        self.assertEqual(self.hashes(), before)

    def test_library_tools_choice_never_calls_a_configured_model(self):
        # Choosing "Library tools" in the chat sends an empty model name.
        chat = ChatService(self.root, index=self.index, model_factory=NoModel)
        self.plan(chat=chat, model='')

    def test_preview_equals_the_ribs_written_by_hand(self):
        before = self.hashes()
        _, repeat = self.plan()
        result = self.preview(repeat)
        reference = read_source(FIXTURES / 'RibbedWingFourRibsByHand.mt')
        self.assertEqual(result['proposed_source'], reference)
        check = result['verification']
        self.assertEqual(check['existing_results_preserved'], 3)
        self.assertEqual([r['id'] for r in check['new_results']], ['ribs[2]', 'ribs[3]'])
        self.assertTrue(all(r['closed'] and r['volume'] > 0 for r in check['new_results']))
        self.assertEqual(check['collections_extended'], ['ribs'])
        self.assertEqual(check['lines_added'], 20)
        # The hand-written file gives the same rib solids.
        (self.root / 'User Library/WingTutorial/Reference.mt').write_text(reference.replace('MT RibbedWing {', 'MT Reference {'))
        self.index.sync('WingTutorial')
        meshes = authored_workspace(self.root, 'User Library/WingTutorial/Reference.mt')['wireframe']['meshes']
        volumes = {str(m['id']).replace('geometry_mt_outputs.', ''): m['volume'] for m in meshes}
        for rib in check['new_results']:
            self.assertAlmostEqual(volumes[rib['id']], rib['volume'], places=12)
        (self.root / 'User Library/WingTutorial/Reference.mt').unlink()
        self.assertEqual(self.hashes(), before)

    def test_three_more_reach_the_tip_and_counts_are_parsed(self):
        self.assertEqual(requested_count('Add another WingRib'), 1)
        self.assertEqual(requested_count('add three more WingRib'), 3)
        self.assertEqual(requested_count('Add 2 more WingRib'), 2)
        _, repeat = self.plan('Add 3 more WingRib after rib1.')
        self.assertEqual(repeat['proposed'][-1]['bindings']['station'], '-1.0 * halfSpan')
        result = self.preview(repeat)
        self.assertEqual(len(result['verification']['new_results']), 3)

    def test_inputs_that_differ_otherwise_are_flagged_for_review(self):
        path = self.root / PATH
        source = read_source(path).replace('rib1.thickness = inputs.ribThickness;', 'rib1.thickness = 2 * inputs.ribThickness;')
        _, repeat = self.plan(source=source)
        self.assertEqual(repeat['unresolved'], ['thickness'])
        self.assertEqual(repeat['proposed'][0]['bindings']['thickness'], '2 * inputs.ribThickness')

    def test_stale_colliding_and_invalid_proposals_are_refused(self):
        _, repeat = self.plan()
        with self.assertRaisesRegex(ValueError, 'changed'):
            self.preview(repeat, source_hash='0' * 64)
        taken = [dict(repeat['proposed'][0], alias='rib1')]
        with self.assertRaisesRegex(ValueError, 'already in use'):
            self.preview(repeat, proposed=taken)
        bad = [dict(repeat['proposed'][0], bindings=dict(repeat['proposed'][0]['bindings'], station='-0.6 * halfSpan; x'))]
        with self.assertRaises(ValueError):
            self.preview(repeat, proposed=bad)
        outside = [dict(repeat['proposed'][0], bindings=dict(repeat['proposed'][0]['bindings'], station='-2 * halfSpan'))]
        with self.assertRaisesRegex(ValueError, 'do not evaluate'):
            self.preview(repeat, proposed=outside)


if __name__ == '__main__':
    unittest.main()
