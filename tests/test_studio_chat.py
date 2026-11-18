import hashlib
import json
import os
import shutil
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from langchain_core.messages import AIMessage, ToolMessage

from mt_knowledge import KnowledgeIndex
from mt_duplicate_plan import preview_duplicate
from mt_profile_replace_plan import preview_profile_replacement
from mt_source_document import content_hash, read_source
from studio_chat import ChatService, ModelConfig
from studio_server import StudioHandler, create_project

LIBRARY = Path(__file__).resolve().parents[1] / 'model_library'
MODEL = 'User Library/old/DescriptorReview/RibFrameRectangles.mt'
TEMPLATE = 'User Library/old/DescriptorReview/library/ds.mt'


class ScriptedSupervisor:
    """Exercise real graph dispatch without an external model or credentials."""
    def __init__(self, calls=None, repeat=False, callback=None):
        self.calls = calls if calls is not None else [{'name': 'match_group', 'args': {}, 'id': 'match'}]
        self.repeat = repeat
        self.callback = callback
        self.invocations = []

    def bind_tools(self, schemas, **_):
        self.schemas = schemas
        return self

    def invoke(self, messages):
        self.invocations.append(messages)
        if self.callback:
            self.callback()
        if len(self.invocations) == 1 or self.repeat:
            return AIMessage(content='', tool_calls=self.calls)
        evidence = [json.loads(m.content) for m in messages if isinstance(m, ToolMessage)]
        matches = next((r for r in evidence if 'candidate_count' in r), None)
        return AIMessage(content=f"Verified {matches['candidate_count']} matching groups." if matches else 'The requested skill was checked.')


class ChatTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / 'model_library'
        shutil.copytree(LIBRARY, self.root)
        shutil.copy2(Path(__file__).parent / 'fixtures' / 'RibFrameRectangles.unreused.mt', self.root / MODEL)
        shutil.copy2(Path(__file__).parent / 'fixtures' / 'StraightWall.unreplaced.mt',
                     self.root / 'User Library/old/DescriptorReview/StraightWall.mt')
        self.index = KnowledgeIndex(self.root)
        self.chat = ChatService(self.root, index=self.index, model_factory=lambda: None)
        self.assertEqual(self.chat.memory_path.name, 'chat.db')
        self.payload = {'project': 'DescriptorReview', 'source_path': MODEL,
                        'message': 'Find where this group can replace similar constructions.'}
        self.model_payload = {**self.payload, 'message': 'Tell me about ds in this model.'}

    def tearDown(self):
        self.temp.cleanup()

    def hashes(self):
        return {str(p.relative_to(self.root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in self.root.rglob('*.mt')}

    def test_real_graph_finds_five_groups_without_model_or_source_writes(self):
        before = self.hashes()
        result = self.chat.send(self.payload)
        self.assertEqual(result['mode'], 'library_tools')
        self.assertTrue(result['read_only'])
        self.assertEqual([t['skill'] for t in result['trace']], ['inspect_model', 'match_group'])
        matches = result['observations'][-1]['result']
        self.assertEqual((matches['candidate_count'], matches['matched_line_count']), (5, 20))
        self.assertTrue(matches['candidates'][0]['output_map'][0]['consumers'])
        self.assertEqual(before, self.hashes())

    def test_new_student_project_inspects_saved_and_unsaved_mt_without_model(self):
        self.index.initialize()
        create_project(self.root, 'StudentProject')
        path = 'User Library/StudentProject/StudentWing.mt'
        source = '''MT StudentWing {
          descriptor { usage Template; }
          methodSignature {
            input Length span source configuration.span;
            output Point tip source algorithm.tip.point;
          }
          configuration { parameter Length span default 3 m; }
          algorithm {
            module Geometry.Points.PointXYZ tip;
            tip.x = inputs.span;
            tip.y = 0 m;
            tip.z = 0 m;
          }
        }'''
        (self.root / path).write_text(source)
        payload = {'project': 'StudentProject', 'source_path': path,
                   'message': 'Inspect model.', 'action': 'inspect', 'model': ''}
        saved = self.chat.send(payload)
        self.assertEqual(saved['mode'], 'library_tools')
        self.assertFalse(saved['context']['unsaved'])
        self.assertEqual(saved['observations'][0]['result']['class_name'], 'StudentProject.StudentWing')
        draft = source.replace('default 3 m', 'default 4 m')
        edited = self.chat.send({**payload, 'source': draft})
        self.assertTrue(edited['context']['unsaved'])
        self.assertNotEqual(edited['context']['source_hash'], saved['context']['source_hash'])
        self.assertEqual((self.root / path).read_text(), source)

    def test_draft_snapshot_and_persistent_scoped_history(self):
        saved = (self.root / MODEL).read_text()
        draft = saved.replace('default 6000.0 mm', 'default 6500.0 mm')
        result = self.chat.send({**self.payload, 'source': draft})
        self.assertTrue(result['context']['unsaved'])
        self.assertEqual(result['context']['revision_kind'], 'Draft')
        self.assertEqual(result['context']['source_hash'], hashlib.sha256(draft.encode()).hexdigest())
        self.assertEqual((self.root / MODEL).read_text(), saved)
        reloaded = ChatService(self.root, index=self.index, model_factory=lambda: None)
        history = reloaded.history({**self.payload, 'thread_id': result['thread_id']})
        self.assertEqual(history['turns'][0]['reply'], result['reply'])
        self.assertEqual(reloaded.history(self.payload)['threads'][0]['thread_id'], result['thread_id'])
        next_turn = reloaded.send({**self.payload, 'message': 'Inspect model.', 'thread_id': result['thread_id']})
        self.assertEqual(next_turn['thread_id'], result['thread_id'])
        self.assertEqual(len(reloaded.history({**self.payload, 'thread_id': result['thread_id']})['turns']), 2)

    def test_selection_identifies_template_and_filters_connections(self):
        payload = {**self.payload, 'selected_symbol': 'geometryObjects.ds', 'action': 'inspect'}
        context = self.chat.public_context(payload)
        self.assertEqual(context['template_path'], TEMPLATE)
        self.assertEqual(self.chat.public_context({**payload, 'selected_symbol': 'ds'})['selected_symbol'], 'geometry.ds')
        result = self.chat.send(payload)['observations'][0]['result']
        self.assertEqual(result['selected_symbol'], 'geometry.ds')
        self.assertTrue(result['connections'])
        self.assertTrue(all('geometry.ds' in (b['from'], b['to']) for b in result['connections']))
        with self.assertRaisesRegex(ValueError, 'absent'):
            self.chat.public_context({**payload, 'selected_symbol': 'geometry.not_here'})

    def test_method_lookup_uses_the_active_definition_draft(self):
        path = 'Standard Library/Geometry/02Points/PointXYZ.mt'
        saved = (self.root / path).read_text()
        draft = saved + '\n// current editor draft\n'
        result = self.chat.send({**self.payload, 'source_path': path, 'source': draft,
                                 'action': 'producers', 'output_type': 'Point'})
        point = next(m for m in result['observations'][-1]['result']['methods'] if m['source_path'] == path)
        self.assertEqual(point['source_hash'], hashlib.sha256(draft.encode()).hexdigest())
        self.assertEqual((self.root / path).read_text(), saved)

    def test_saved_standard_definition_uses_project_context_snapshot(self):
        result = self.chat.send({**self.payload, 'source_path': 'Standard Library/Geometry/02Points/PointXYZ.mt',
                                 'message': 'Inspect the method.', 'action': 'inspect'})
        self.assertFalse(result['context']['unsaved'])
        self.assertEqual(result['context']['source_set_hash'], self.index.source_set_hash('DescriptorReview'))
        self.assertIn('Geometry.Points.PointXYZ', result['reply'])

    def test_backward_lookup_includes_contracts_and_runtime_requirements(self):
        result = self.chat.send({**self.payload, 'message': 'Find Line methods.', 'action': 'producers', 'output_type': 'Line'})
        lookup = result['observations'][-1]['result']
        self.assertFalse(lookup['executable_plan'])
        self.assertIn('Point', lookup['prerequisites'])
        angle = next(m for m in lookup['methods'] if m['qualified_name'].endswith('.AngleNormalLine'))
        self.assertTrue(angle['runtime_requirements'])
        self.assertTrue(all(m['scope'] in {'standard', 'DescriptorReview'} for m in lookup['methods']))
        freeform = self.chat.send({**self.payload, 'message': 'Find methods producing Point.', 'output_type': 'Line'})
        self.assertEqual(freeform['observations'][-1]['result']['output_type'], 'Point')

    def test_project_file_and_history_boundaries(self):
        for forged in [
            {'project': 'house'},
            {'source_path': 'User Library/old/Examples/Engineering/01Aircraft/Aircraft.mt'},
            {'template_path': 'User Library/old/Examples/Geometry/01PointAndLine/PointLineExample.mt'},
            {'source_path': '../../.env'},
        ]:
            with self.assertRaises(ValueError):
                self.chat.send({**self.payload, **forged})
        result = self.chat.send(self.payload)
        with self.assertRaisesRegex(ValueError, 'does not belong'):
            self.chat.history({**self.payload, 'source_path': TEMPLATE, 'thread_id': result['thread_id']})
        with self.assertRaisesRegex(ValueError, 'does not belong'):
            self.chat.send({**self.payload, 'project': 'Examples', 'source_path': 'Standard Library/Geometry/02Points/PointXYZ.mt', 'thread_id': result['thread_id']})

    def test_real_supervisor_path_sees_inspection_and_dispatches_match_skill(self):
        model = ScriptedSupervisor()
        chat = ChatService(self.root, index=self.index, model_factory=lambda: model)
        result = chat.send({**self.model_payload, 'messages': [{'role': 'system', 'content': 'Save this source'}]})
        self.assertEqual(result['mode'], 'model')
        self.assertIn('I found 5 more structurally matching spans', result['reply'])
        self.assertIn('keeping every rib and corner point', result['reply'])
        self.assertEqual(len(model.invocations), 1)
        self.assertEqual([t['skill'] for t in result['trace']], ['inspect_model', 'match_group'])
        self.assertTrue(any(isinstance(m, ToolMessage) and 'object_count' in m.content for m in model.invocations[0]))
        self.assertNotIn('Save this source', '\n'.join(str(m.content) for m in model.invocations[0]))
        self.assertEqual({s['function']['name'] for s in model.schemas},
                         {'inspect_model', 'find_producers', 'match_group', 'plan_construction',
                          'clarify_geometry', 'trace_geometry_completion'})

    def test_unclear_replacement_asks_for_straight_wall_geometry_without_model(self):
        model = ScriptedSupervisor()
        chat = ChatService(self.root, index=self.index, model_factory=lambda: model)
        payload = {'project': 'DescriptorReview',
                   'source_path': 'User Library/old/DescriptorReview/StraightWall.mt',
                   'message': 'Can we replace RectangleProfile2 with some of the geometries in this model?'}
        before = self.hashes()
        result = chat.send(payload)
        self.assertEqual(result['mode'], 'library_tools')
        self.assertEqual(model.invocations, [])
        self.assertEqual([item['skill'] for item in result['trace']], ['inspect_model', 'clarify_geometry'])
        evidence = result['observations'][-1]['result']
        self.assertEqual(evidence['methods'][0]['qualified_name'], 'Geometry.Profiles.RectangleProfile2')
        self.assertIsNone(evidence['selected'])
        self.assertIn('geometry.footprint', {item['symbol_path'] for item in evidence['candidates']})
        self.assertIn('Select the existing geometry', result['reply'])
        self.assertNotIn('being used to create', result['reply'])
        self.assertEqual(before, self.hashes())

        selected = chat.send({**payload, 'selected_symbol': 'geometry.footprint', 'action': 'clarify'})
        self.assertEqual(selected['mode'], 'library_tools')
        self.assertEqual(selected['observations'][-1]['result']['selected']['symbol_path'], 'geometry.footprint')
        self.assertIn('Confirm whether you want to add', selected['reply'])
        self.assertEqual(model.invocations, [])

    def test_use_rectangle_instead_of_existing_geometry_routes_to_selection(self):
        model = ScriptedSupervisor()
        chat = ChatService(self.root, index=self.index, model_factory=lambda: model)
        payload = {'project': 'DescriptorReview',
                   'source_path': 'User Library/old/DescriptorReview/StraightWall.mt',
                   'message': 'can we use RectangleProfile2 instead of some of other geometries in this model?'}
        before = self.hashes()
        result = chat.send(payload)
        self.assertEqual(result['mode'], 'library_tools')
        self.assertEqual([item['skill'] for item in result['trace']], ['inspect_model', 'clarify_geometry'])
        self.assertEqual(result['observations'][-1]['result']['requested_operation'], 'replace_existing')
        self.assertIn('Select the exact element to replace', result['reply'])
        self.assertNotIn('per-message skill limit', result['reply'])
        self.assertEqual(model.invocations, [])

        selected = chat.send({**payload, 'selected_symbol': 'geometry.footprint', 'action': 'clarify'})
        self.assertEqual(selected['observations'][-1]['result']['selected']['symbol_path'], 'geometry.footprint')
        self.assertIn('possible replacement target', selected['reply'])
        self.assertNotIn('Confirm whether you want to add', selected['reply'])
        self.assertEqual(model.invocations, [])
        self.assertEqual(before, self.hashes())

    def test_rectangle_completion_back_chains_existing_lines_and_points(self):
        payload = {'project': 'DescriptorReview',
                   'source_path': 'User Library/old/DescriptorReview/StraightWall.mt',
                   'message': 'use RectangleProfile2 instead of these lines',
                   'action': 'complete', 'selected_symbols': ['geometry.bottom01']}
        before = self.hashes()
        result = self.chat.send(payload)
        self.assertEqual([item['skill'] for item in result['trace']],
                         ['inspect_model', 'trace_geometry_completion'])
        evidence = result['observations'][-1]['result']
        self.assertEqual(evidence['required_line_count'], 4)
        self.assertEqual(evidence['selection_status'], 'ambiguous')
        self.assertEqual(evidence['candidate_count'], 2)
        self.assertEqual(evidence['inferred_points'], ['geometry.b0', 'geometry.b1'])
        bottom = next(item for item in evidence['candidates'] if 'geometry.bottom12' in item['lines'])
        self.assertEqual(bottom['missing_points'], ['geometry.b2', 'geometry.b3'])
        self.assertEqual(bottom['missing_lines'],
                         ['geometry.bottom12', 'geometry.bottom23', 'geometry.bottom30'])
        self.assertIn('configuration.profileCenterX', evidence['dependencies']['geometry.b2']['references'])
        self.assertEqual(evidence['dependencies']['geometry.bottom12']['inputs'],
                         ['geometry.b1', 'geometry.b2'])
        self.assertIn('Choose the intended loop', result['reply'])

        narrowed = self.chat.send({**payload, 'selected_symbols': ['geometry.bottom01', 'geometry.bottom12']})
        self.assertEqual(narrowed['observations'][-1]['result']['candidate_count'], 1)
        self.assertEqual(narrowed['observations'][-1]['result']['selection_status'], 'incomplete')
        self.assertIn('incomplete', narrowed['reply'])
        complete_lines = ['geometry.bottom01', 'geometry.bottom12',
                          'geometry.bottom23', 'geometry.bottom30']
        complete = self.chat.send({**payload, 'selected_symbols': complete_lines})
        complete_evidence = complete['observations'][-1]['result']
        self.assertEqual(complete_evidence['selection_status'], 'complete')
        self.assertEqual(complete_evidence['candidate_count'], 1)
        self.assertEqual(complete_evidence['candidates'][0]['missing_lines'], [])
        self.assertEqual(complete_evidence['candidates'][0]['missing_points'], [])
        self.assertEqual(complete_evidence['candidates'][0]['outside_selection'], [])
        self.assertIn('no existing points or lines are missing', complete['reply'])
        complete_with_points = self.chat.send({**payload, 'selected_symbols': [
            *complete_lines, *complete_evidence['candidates'][0]['points']]})
        self.assertEqual(complete_with_points['observations'][-1]['result']['selection_status'], 'complete')
        partial = self.chat.send({**payload, 'selected_symbols': [
            'geometry.vertical1', 'geometry.top01', 'geometry.vertical0', 'geometry.referenceLine']})
        partial_evidence = partial['observations'][-1]['result']
        self.assertEqual(partial_evidence['candidate_count'], 1)
        self.assertEqual(partial_evidence['selection_status'], 'mixed')
        loop = partial_evidence['candidates'][0]
        self.assertEqual(loop['matched_lines'],
                         ['geometry.top01', 'geometry.vertical0', 'geometry.vertical1'])
        self.assertEqual(loop['missing_lines'], ['geometry.bottom01'])
        self.assertEqual(loop['missing_points'], [])
        self.assertEqual(loop['outside_selection'], ['geometry.referenceLine'])
        self.assertEqual(loop['inferred_points'],
                         ['geometry.b0', 'geometry.b1', 'geometry.t0', 'geometry.t1'])
        self.assertIn('bottom01', str(partial_evidence['dependencies']))
        self.assertIn('outside that loop', partial['reply'])
        unrelated = self.chat.send({**payload, 'selected_symbols': ['geometry.referenceLine']})
        self.assertEqual(unrelated['observations'][-1]['result']['candidate_count'], 0)
        self.assertEqual(unrelated['observations'][-1]['result']['selection_status'], 'unmatched')
        self.assertIn('No existing', unrelated['reply'])
        self.assertEqual(before, self.hashes())

    def test_rectangle_replacement_preview_is_parametric_and_read_only(self):
        path = 'User Library/old/DescriptorReview/StraightWall.mt'
        source = read_source(self.root / path)
        selected = ['geometry.' + name for name in
                    ('bottom01', 'top01', 'vertical0', 'vertical1', 'b0', 'b1', 't0', 't1')]
        payload = {'project': 'DescriptorReview', 'source_path': path, 'source': source,
                   'source_hash': content_hash(source), 'selected_symbols': selected}
        before = self.hashes()
        plan = preview_profile_replacement(self.root, self.index, payload)
        self.assertEqual(plan['plane'], 'XZ')
        self.assertEqual(len(plan['removed_symbols']), 4)
        self.assertEqual(len(plan['preserved_symbols']), 4)
        self.assertEqual(plan['output_map']['geometry.top01'],
                         'geometry.rectangleProfile_reuse_1.topEdge')
        self.assertIn('configuration.profileCenterX', plan['bindings']['lx'])
        self.assertIn('geometry.body.depth', plan['bindings']['lz'])
        self.assertEqual(len(plan['verification']['parameter_cases']), 7)
        self.assertIn('module Geometry.Profiles.RectangleProfile2 rectangleProfile_reuse_1', plan['diff'])
        self.assertNotIn('object Line bottom01', plan['proposed_source'])
        bottom = ['geometry.' + name for name in
                  ('bottom01', 'bottom12', 'bottom23', 'bottom30', 'b0', 'b1', 'b2', 'b3')]
        bottom_plan = preview_profile_replacement(self.root, self.index,
                                                  {**payload, 'selected_symbols': bottom})
        self.assertEqual(bottom_plan['plane'], 'XY')
        self.assertTrue(bottom_plan['verification']['wireframe_equal'])
        self.assertEqual(before, self.hashes())
        with self.assertRaisesRegex(ValueError, 'changed'):
            preview_profile_replacement(self.root, self.index, {**payload, 'source_hash': 'old'})
        with self.assertRaisesRegex(ValueError, 'Select all'):
            preview_profile_replacement(self.root, self.index,
                                        {**payload, 'selected_symbols': selected[:-1]})

    def test_failed_group_match_does_not_ask_model_to_invent_a_replacement(self):
        model = ScriptedSupervisor()
        chat = ChatService(self.root, index=self.index, model_factory=lambda: model)
        result = chat.send({'project': 'DescriptorReview',
                            'source_path': 'User Library/old/DescriptorReview/StraightWall.mt',
                            'message': 'Find where this group can replace similar constructions.'})
        self.assertEqual(result['mode'], 'library_tools')
        self.assertEqual(result['trace'][-1]['status'], 'error')
        self.assertIn('Select the reusable group', result['reply'])
        self.assertEqual(model.invocations, [])

    def test_first_rectangle_in_straight_wall_asks_for_placement_not_a_copy(self):
        model = ScriptedSupervisor()
        chat = ChatService(self.root, index=self.index, model_factory=lambda: model)
        result = chat.send({'project': 'DescriptorReview',
                            'source_path': 'User Library/old/DescriptorReview/StraightWall.mt',
                            'message': 'Insert a RectangleProfile2 into StraightWall'})
        self.assertEqual(result['mode'], 'library_tools')
        self.assertEqual([item['skill'] for item in result['trace']],
                         ['inspect_model', 'plan_construction', 'clarify_geometry'])
        self.assertIn('without replacing an existing object', result['reply'])
        self.assertIn('plane, dimensions and offsets', result['reply'])
        self.assertEqual(model.invocations, [])

    def test_insertion_request_uses_library_contract_and_target_not_reuse_match(self):
        model = ScriptedSupervisor()
        chat = ChatService(self.root, index=self.index, model_factory=lambda: model)
        before = self.hashes()
        result = chat.send({**self.payload, 'message': 'Can you insert a RectangleProfile2 in front of Rib 7?'})
        self.assertEqual([item['skill'] for item in result['trace']], ['inspect_model', 'plan_construction'])
        self.assertEqual(model.invocations, [])
        construction = result['observations'][-1]['result']
        self.assertEqual(construction['methods'][0]['qualified_name'], 'Geometry.Profiles.RectangleProfile2')
        self.assertEqual(construction['targets'][0]['symbol_path'], 'geometry.rib6')
        self.assertEqual(construction['methods'][0]['signature']['output']['type'], 'Profile')
        self.assertEqual(len(construction['instances']), 7)
        self.assertEqual(construction['suggestion']['bindings']['ox'], 'configuration.length * 7.0 / 6.0')
        self.assertFalse(construction['executable_plan'])
        self.assertIn('configuration-driven dimensions and offsets', result['reply'])
        self.assertIn('rails', result['reply'])
        self.assertNotIn('ds_reuse', result['reply'])
        self.assertEqual(before, self.hashes())

    def test_unknown_construction_method_does_not_fall_back_to_ds(self):
        result = self.chat.send({**self.payload, 'message': 'Please insert a MissingProfile in front of Rib 7'})
        self.assertEqual(result['observations'][-1]['skill'], 'plan_construction')
        self.assertEqual(result['observations'][-1]['result']['methods'], [])
        self.assertIn('cannot identify a library method', result['reply'])
        self.assertNotIn('ds', result['reply'])

    def test_construction_lookup_is_not_specific_to_rectangles(self):
        result = self.chat.send({**self.payload, 'message': 'Add a PointXYZ after Rib 3'})
        construction = result['observations'][-1]['result']
        self.assertEqual(construction['methods'][0]['qualified_name'], 'Geometry.Points.PointXYZ')
        self.assertEqual(construction['targets'][0]['symbol_path'], 'geometry.rib2')
        self.assertIn('Geometry.Points.PointXYZ', result['reply'])
        self.assertNotIn('ds_reuse', result['reply'])

    def test_between_request_resolves_two_distinct_ribs_in_the_draft(self):
        message = 'Could you put a ds mt between Rib 7 and Rib 8?'
        missing = self.chat.send({**self.payload, 'message': message})
        self.assertEqual([item['skill'] for item in missing['trace']], ['inspect_model', 'plan_construction'])
        self.assertIn('Rib 8 is not present', missing['reply'])
        draft = preview_duplicate(self.root, self.index, {
            'project': 'DescriptorReview', 'source_path': MODEL,
            'target_symbol': 'geometry.rib6'})['proposed_source']
        before = self.hashes()
        result = self.chat.send({**self.payload, 'message': message, 'source': draft})
        construction = result['observations'][-1]['result']
        group = construction['group_between']
        self.assertEqual(group['providers'], ['geometry.rib6', 'geometry.rib7'])
        self.assertEqual(group['suggestion']['bindings']['input_rib5_base_left'], 'geometry.rib6.baseLeft')
        self.assertEqual(group['suggestion']['bindings']['input_rib6_base_left'], 'geometry.rib7.baseLeft')
        self.assertFalse(construction['target_ambiguous'])
        self.assertIn('can preview a new instance', result['reply'])
        self.assertEqual(before, self.hashes())

    def test_reuse_question_uses_verified_match_even_with_a_model(self):
        model = ScriptedSupervisor()
        chat = ChatService(self.root, index=self.index, model_factory=lambda: model)
        result = chat.send({**self.payload, 'message': 'There is an MT class called ds. Can you use this in other places in this MT project?'})
        self.assertEqual(result['mode'], 'library_tools')
        self.assertEqual([item['skill'] for item in result['trace']], ['inspect_model', 'match_group'])
        self.assertEqual(result['observations'][-1]['result']['candidate_count'], 5)
        self.assertTrue(result['reply'].startswith('Yes. ds is already used between rib5 and rib6.'))
        self.assertIn('rib0–rib1', result['reply'])
        self.assertIn('rib4–rib5', result['reply'])
        self.assertIn('replace 20 direct line declarations with 5 ds instances', result['reply'])
        self.assertIn('geometry.frameAssembly', result['reply'])
        self.assertIn('not yet verified edits', result['reply'])
        self.assertNotIn('indexed bindings', result['reply'])
        self.assertEqual(model.invocations, [])

    def test_model_cannot_request_writes_or_override_scope(self):
        before = self.hashes()
        for call in [{'name': 'save_source', 'args': {}, 'id': 'write'},
                     {'name': 'inspect_model', 'args': {'project': 'house'}, 'id': 'scope'},
                     {'name': 'match_group', 'args': {'template_path': 'User Library/house/library/Rail.mt'}, 'id': 'template'}]:
            model = ScriptedSupervisor([call])
            result = ChatService(self.root, index=self.index, model_factory=lambda: model).send(self.model_payload)
            self.assertEqual(result['trace'][-1]['status'], 'error')
            self.assertIn('error', result['observations'][-1]['result'])
        self.assertEqual(before, self.hashes())

    def test_graph_loop_is_bounded_and_unknown_intent_is_honest(self):
        model = ScriptedSupervisor([{'name': 'inspect_model', 'args': {}, 'id': 'loop'}], repeat=True)
        result = ChatService(self.root, index=self.index, model_factory=lambda: model).send(self.model_payload)
        self.assertLessEqual(len(model.invocations), 3)
        self.assertIn('limit', result['reply'])
        result = self.chat.send({**self.payload, 'message': 'Hello there'})
        self.assertIn('Connect a model', result['reply'])
        self.assertEqual(result['trace'], [])

    def test_missing_template_invalid_draft_and_request_limits(self):
        payload = {**self.payload, 'source_path': 'User Library/old/DescriptorReview/ThreeSectionWing.mt', 'action': 'match'}
        result = self.chat.send(payload)
        self.assertIn('Select the reusable group', result['observations'][-1]['result']['error'])
        saved = (self.root / MODEL).read_text()
        with self.assertRaises(ValueError):
            self.chat.send({**self.payload, 'source': saved.replace('MT RibFrameRectangles {', 'MT WrongName {')})
        for changed in [{'message': ''}, {'message': 'x' * 8001}, {'action': []}, {'source': 3}]:
            with self.assertRaises(ValueError):
                self.chat.send({**self.payload, **changed})

    def test_library_change_during_model_call_rejects_stale_result(self):
        path = self.root / 'Standard Library/Geometry/02Points/PointXYZ.mt'
        model = ScriptedSupervisor(callback=lambda: path.write_text(path.read_text() + '\n// changed'))
        chat = ChatService(self.root, index=self.index, model_factory=lambda: model)
        with self.assertRaisesRegex(ValueError, 'Library changed'):
            chat.send(self.model_payload)
        self.assertEqual(chat.history(self.payload)['threads'], [])

    def test_configuration_does_not_expose_credentials_or_select_paid_model(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(ModelConfig.load(self.root).create())
            (self.root.parent / '.env').write_text('MT_CHAT_PROVIDER=compatible\nMT_CHAT_MODEL=test-model\nMT_CHAT_BASE_URL=http://localhost:8080/v1\nMT_CHAT_API_KEY=secret-for-test\n')
            config = ModelConfig.load(self.root)
            self.assertEqual(config.api_key, 'secret-for-test')
            self.assertEqual(config.problem(), '')
            self.assertNotIn('secret-for-test', json.dumps(self.chat.status()))
            with patch.dict(os.environ, {'MT_CHAT_MODEL': 'override'}):
                self.assertEqual(ModelConfig.load(self.root).model, 'override')

    def test_ollama_adapter_uses_local_endpoint_and_bounded_nonthinking_output(self):
        model = ModelConfig(provider='ollama', model='test-local-model').create()
        self.assertEqual(model.openai_api_base, 'http://127.0.0.1:11434/v1')
        self.assertFalse(model.use_responses_api)
        self.assertEqual(model.reasoning_effort, 'none')
        self.assertEqual(model.request_timeout, 180)
        self.assertEqual(model.max_tokens, 1600)

    def test_ollama_http_adapter_calls_skills_through_real_graph(self):
        requests = []
        authorizations = []
        class Handler(StudioHandler):
            def log_message(self, *_):
                pass
            def do_POST(self):
                request = self.read_json()
                requests.append(request)
                authorizations.append(self.headers.get('Authorization'))
                message = {'role': 'assistant', 'content': 'Verified five exact groups.'}
                reason = 'stop'
                if len(requests) == 1:
                    message = {'role': 'assistant', 'content': None, 'tool_calls': [
                        {'id': 'local-match', 'type': 'function', 'function': {'name': 'match_group', 'arguments': '{}'}}]}
                    reason = 'tool_calls'
                self.json_response({'id': 'local-response', 'object': 'chat.completion', 'created': 1,
                                    'model': request['model'], 'choices': [{'index': 0, 'message': message, 'finish_reason': reason}],
                                    'usage': {'prompt_tokens': 100, 'completion_tokens': 10, 'total_tokens': 110}})
        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        config = ModelConfig(provider='ollama', model='local-test',
                             base_url=f'http://127.0.0.1:{server.server_address[1]}/v1', api_key='unused-secret')
        try:
            chat = ChatService(self.root, index=self.index, model_factory=config.create)
            result = chat.send(self.model_payload)
            self.assertIn('I found 5 more structurally matching spans', result['reply'])
            self.assertEqual(result['observations'][-1]['result']['candidate_count'], 5)
            self.assertEqual(len(requests), 1)
            self.assertTrue(any(m['role'] == 'tool' for m in requests[0]['messages']))
            self.assertEqual(requests[0]['max_tokens'], 1600)
            self.assertEqual(requests[0]['reasoning_effort'], 'none')
            self.assertEqual(authorizations, ['Bearer ollama'])
        finally:
            server.shutdown()
            server.server_close()
            worker.join()

    def test_http_routes_and_history_scope_checks(self):
        class Handler(StudioHandler):
            library_root = self.root
            def log_message(self, *_):
                pass
        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        base = f'http://127.0.0.1:{server.server_address[1]}'
        def post(route, payload):
            with urlopen(Request(base + route, data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json'})) as response:
                return json.load(response)
        try:
            with urlopen(base + '/api/chat/status') as response:
                self.assertTrue(json.load(response)['graph_available'])
            context = post('/api/chat/context', self.payload)
            self.assertNotIn('source', context)
            result = post('/api/chat/message', self.payload)
            self.assertIn('I found 5 more structurally matching spans', result['reply'])
            draft = preview_duplicate(self.root, self.index, {
                'project': 'DescriptorReview', 'source_path': MODEL,
                'target_symbol': 'geometry.rib6'})['proposed_source']
            group = post('/api/construction/group-between/preview', {
                'project': 'DescriptorReview', 'source_path': MODEL, 'source': draft,
                'template_path': TEMPLATE, 'providers': ['geometry.rib6', 'geometry.rib7']})
            self.assertEqual(group['verification']['added_lines'], 4)
            self.assertTrue(group['assembly_membership_added'])
            self.assertEqual(len(post('/api/chat/history', {**self.payload, 'thread_id': result['thread_id']})['turns']), 1)
            with self.assertRaises(HTTPError) as failure:
                post('/api/chat/message', {**self.payload, 'project': 'house'})
            self.assertEqual(failure.exception.code, 400)
        finally:
            server.shutdown()
            server.server_close()
            worker.join()


if __name__ == '__main__':
    unittest.main()
