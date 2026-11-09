"""A selected language model plans MT edits; LOOM renders, verifies and lets it repair them.

Checked here with scripted models (no network):
* "Library tools" (an empty model choice) never calls a configured model;
* a model reads a class contract, proposes a structured edit, sees LOOM's error and repairs it;
* the verified proposal carries the exact draft source and a result comparison, and nothing is written;
* contracts report defaults, checks and execution support; non-executable classes are refused;
* the copy-and-paste route for external models returns a self-contained context and checks a pasted answer.
"""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from langchain_core.messages import AIMessage

from mt_edit_plan import class_contract, class_contracts, external_context, parse_external_answer, preview_external_edit, render_edit, verify_edit
from mt_knowledge import KnowledgeIndex
from mt_source_document import content_hash, read_source, sections
from mt_descriptor import parse_descriptor
from studio_chat import ChatService

LIBRARY = Path(__file__).resolve().parents[1] / 'model_library'
FIXTURES = Path(__file__).resolve().parent / 'fixtures' / 'wing_pattern'
PATH = 'User Library/WingTutorial/RibbedWing.mt'
COPIED = {'span': 'inputs.span', 'sweep': 'inputs.sweep', 'rootChord': 'inputs.rootChord', 'tipChord': 'inputs.tipChord',
          'upperStrength': 'inputs.upperStrength', 'lowerStrength': 'inputs.lowerStrength', 'thickness': 'inputs.ribThickness'}


def rib(name, station):
    return {'class': 'WingTutorial.WingRib', 'name': name, 'bindings': {**COPIED, 'station': station}}


def extend(*names):
    return {'type': 'List<Solid>', 'name': 'ribs', 'expression': '[' + ', '.join(f'{n}.solid' for n in names) + ']'}


BEYOND_TIP = {'explanation': 'Continue the step.', 'add_instances': [rib('rib4', '-1.0 * halfSpan'), rib('rib5', '-1.2 * halfSpan')],
              'set_lets': [extend('rib0', 'rib1', 'rib2', 'rib3', 'rib4', 'rib5')]}
INSIDE = {'explanation': 'Two ribs between rib3 and the tip.', 'add_instances': [rib('rib4', '-0.9 * halfSpan'), rib('rib5', '-1.0 * halfSpan')],
          'set_lets': [extend('rib0', 'rib1', 'rib2', 'rib3', 'rib4', 'rib5')]}


class ScriptedModel:
    """Plays back tool calls and records what LOOM sent back."""

    def __init__(self, steps):
        self.steps, self.calls, self.seen = list(steps), 0, []

    def bind_tools(self, schemas, **options):
        self.tools = [schema['function']['name'] for schema in schemas]
        return self

    def invoke(self, messages):
        self.calls += 1
        self.seen.append(messages)
        step = self.steps.pop(0)
        if isinstance(step, str):
            return AIMessage(content=step)
        return AIMessage(content='', tool_calls=[{'name': name, 'args': args, 'id': f'call{self.calls}{i}'}
                                                 for i, (name, args) in enumerate(step)])


class NoModel:
    def bind_tools(self, *args, **kwargs):
        return self

    def invoke(self, messages):
        raise AssertionError('Library tools must not call a language model')


class ModelEditTests(unittest.TestCase):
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
        shutil.copy(FIXTURES / 'RibbedWingFourRibsByHand.mt', self.root / PATH)
        self.index.register_project('WingTutorial')
        self.payload = {'project': 'WingTutorial', 'source_path': PATH}

    def tearDown(self):
        self.temp.cleanup()

    def hashes(self):
        return {p.relative_to(self.root).as_posix(): content_hash(read_source(p)) for p in self.root.rglob('*.mt')}

    def context(self):
        chat = ChatService(self.root, index=self.index, model_factory=lambda: None)
        return chat, chat.context(self.payload)

    def test_library_tools_choice_never_calls_the_model(self):
        chat = ChatService(self.root, index=self.index, model_factory=NoModel)
        answer = chat.send({**self.payload, 'message': 'Add 2 more WingRib after rib3.', 'model': ''})
        self.assertEqual(answer['mode'], 'library_tools')
        self.assertEqual(answer['agent_activity']['model_invocations'], 0)
        self.assertIn('repeat', answer['observations'][-1]['result'])

    def test_model_repairs_an_edit_after_loom_reports_the_error(self):
        model = ScriptedModel([
            [('class_contract', {'name': 'WingRib'})],
            [('propose_edit', BEYOND_TIP)],
            [('propose_edit', INSIDE)],
            'rib5 would lie beyond the tip, so I placed the two ribs at 90 % and 100 % of the half span.',
        ])
        chat = ChatService(self.root, index=self.index, model_factory=lambda: model)
        before = self.hashes()
        answer = chat.send({**self.payload, 'message': 'Add 2 more ribs after rib3, continuing the pattern.'})
        self.assertEqual(self.hashes(), before)
        self.assertEqual(answer['mode'], 'model')
        self.assertEqual(model.calls, 4)
        self.assertIn('propose_edit', model.tools)
        # The model saw the contract (with the station check) and LOOM's error before repairing.
        contract = json.loads(model.seen[1][-1].content)
        self.assertIn('inputs.station >= -halfSpan', contract['checks'])
        error = json.loads(model.seen[2][-1].content)
        self.assertFalse(error['verified'])
        self.assertIn('check failed', error['error'])
        self.assertNotIn('proposed_source', error)
        attempts = [item['result'] for item in answer['observations'] if item['skill'] == 'propose_edit']
        self.assertEqual([a['verified'] for a in attempts], [False, True])
        final = attempts[-1]
        self.assertIn('module WingTutorial.WingRib rib5;', final['proposed_source'])
        self.assertIn('rib5.station = -1.0 * halfSpan;', final['proposed_source'])
        self.assertEqual(final['verification']['unchanged'], ['wing', 'ribs[0]', 'ribs[1]', 'ribs[2]', 'ribs[3]'])
        self.assertEqual([row['id'] for row in final['verification']['added']], ['ribs[4]', 'ribs[5]'])
        self.assertTrue(all(row['closed'] and row['volume'] > 0 for row in final['verification']['added']))
        # The activity record keeps the model's own proposals for the student to inspect.
        proposed = [row for row in answer['trace'] if row['skill'] == 'propose_edit']
        self.assertIn('-1.2 * halfSpan', proposed[0]['arguments']['add_instances'])

    def test_contracts_report_defaults_checks_and_execution(self):
        _, context = self.context()
        rib_contract = class_contract(self.root, self.index, context, 'WingRib')
        self.assertEqual(rib_contract['class'], 'WingTutorial.WingRib')
        station = next(port for port in rib_contract['inputs'] if port['name'] == 'station')
        self.assertEqual(station['default'], '-2.5 m')
        self.assertTrue(rib_contract['executable'])
        several = class_contracts(self.root, self.index, context, names=['WingSkin', 'Geometry.Solids.SolidBetweenPlanes', 'NoSuchClass'])
        self.assertEqual([row['class'] for row in several['contracts']], ['WingTutorial.WingSkin', 'Geometry.Solids.SolidBetweenPlanes'])
        self.assertEqual(several['missing'][0]['name'], 'NoSuchClass')
        boolean = class_contract(self.root, self.index, context, 'Geometry.Boolean.BooleanIntersection')
        self.assertFalse(boolean['executable'])
        refused = verify_edit(self.root, self.index, context, {'explanation': 'x', 'add_instances': [
            {'class': 'Geometry.Boolean.BooleanIntersection', 'name': 'cut', 'bindings': {'target': 'wingVolume.solid', 'tool': 'rib0.solid'}}]})
        self.assertFalse(refused['verified'])
        self.assertIn('NOT EXECUTABLE', refused['error'])

    def test_render_preserves_line_endings_and_trailing_annotations(self):
        _, context = self.context()
        original = context['source'].replace('\r\n', '\n').rstrip()
        original = original.rsplit('}', 1)[0] + '  annotations { diagram { place "body:algorithm.rib0" x 10 y 20; } }\n}\n'
        edit = {**INSIDE, 'add_outputs': [{'type': 'List<Solid>', 'name': 'allRibs', 'source': 'algorithm.ribs'}]}
        for newline in ('\n', '\r\n'):
            with self.subTest(newline=repr(newline)):
                source = original.replace('\n', newline)
                proposed, _ = render_edit(self.root, self.index, {**context, 'source': source}, edit)
                parse_descriptor(proposed)
                self.assertIn('module WingTutorial.WingRib rib5;', proposed)
                self.assertIn('output List<Solid> allRibs source algorithm.ribs;' + newline, proposed)
                before = {row['name']: row['body'] for row in sections(source)}
                after = {row['name']: row['body'] for row in sections(proposed)}
                self.assertEqual(before.keys(), after.keys())
                for name in ('configuration', 'annotations'):
                    self.assertEqual(after[name], before[name])
                if newline == '\r\n':
                    self.assertNotIn('\n', proposed.replace('\r\n', ''))

    def test_edits_are_checked_against_contracts_before_running(self):
        _, context = self.context()
        cases = [
            ({'add_instances': [rib('rib0', '-0.5 * halfSpan')]}, 'already used'),
            ({'add_instances': [{**rib('rib9', '-0.5 * halfSpan'), 'bindings': {'chord': '1 m'}}]}, 'no input chord'),
            ({'add_instances': [rib('rib9', '-0.5 * halfSpan; x = 1')]}, 'not one valid MT expression'),
            ({'add_instances': [{**rib('ribs[i]', '-0.5 * halfSpan')}]}, 'identifier'),
            ({'remove_instances': ['nothing']}, 'no top-level instance'),
            ({'explanation': 'empty'}, 'changes nothing'),
        ]
        for edit, message in cases:
            with self.subTest(message=message):
                result = verify_edit(self.root, self.index, context, edit)
                self.assertFalse(result['verified'])
                self.assertIn(message, result['error'])

    def test_external_model_round_trip_by_copy_and_paste(self):
        chat, context = self.context()
        text = external_context(self.root, self.index, context, 'Add 2 more ribs after rib3.')
        self.assertIn('class WingTutorial.WingRib', text)
        self.assertIn('check inputs.station >= -halfSpan', text)
        self.assertIn('rib3.station = -0.8 * halfSpan;', text)
        self.assertIn('"add_instances"', text)
        before = self.hashes()
        answer = 'Here is the edit:\n```json\n' + json.dumps(INSIDE) + '\n```\nLet me know.'
        self.assertEqual(parse_external_answer(answer)['add_instances'][1]['name'], 'rib5')
        result = preview_external_edit(self.root, self.index, {**self.payload, 'answer': answer,
                                                               'source_hash': context['source_hash']})
        self.assertTrue(result['verified'])
        failed = preview_external_edit(self.root, self.index, {**self.payload, 'answer': json.dumps(BEYOND_TIP)})
        self.assertFalse(failed['verified'])
        self.assertIn('check failed', failed['feedback'])
        unreadable = preview_external_edit(self.root, self.index, {**self.payload, 'answer': 'I would add two ribs.'})
        self.assertEqual(unreadable['stage'], 'parse')
        with self.assertRaises(ValueError):
            preview_external_edit(self.root, self.index, {**self.payload, 'answer': answer, 'source_hash': 'stale'})
        self.assertEqual(self.hashes(), before)


if __name__ == '__main__':
    unittest.main()
