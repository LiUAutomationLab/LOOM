import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import httpx
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from studio_chat import ModelConfig
from studio_chat_agent import StudioAgent
from studio_chat_providers import CloudModels, PROVIDERS, ModelRequestError


class CloudChatModelsTests(unittest.TestCase):
    def test_groq_errors_report_the_cause_without_exposing_response_text(self):
        config = ModelConfig('groq', 'openai/gpt-oss-20b', api_key='fixture-key')
        for status, code, message, expected in [
            (429, 'rate_limit_exceeded', 'Request too large on tokens per minute', 'exceeds the token limit (tokens per minute)'),
            (429, 'rate_limit_exceeded', 'Rate limit reached on tokens per day', 'rate limit (tokens per day)'),
            (401, 'invalid_api_key', 'Invalid API Key', 'rejected the API key'),
            (404, 'model_not_found', 'The model does not exist', 'could not find this model'),
            (400, 'tool_use_failed', 'Failed to call a function', 'reported an invalid tool call'),
        ]:
            with self.subTest(status=status, code=code):
                error = ModelRequestError(SimpleNamespace(status_code=status, body={'error': {
                    'code': code, 'message': message + ' fixture-key',
                }}))
                result = config.connection_failure(error)
                self.assertIn(expected, result)
                self.assertNotIn('fixture-key', result)

    def test_add_model_with_key_activates_it_without_persisting_the_key(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'models.json'
            registry = CloudModels(path)
            payload = {'provider': 'gemini', 'action': 'add_model', 'model': 'gemini-fixture',
                       'api_key': 'fake\ninvalid'}
            with self.assertRaisesRegex(ValueError, 'valid provider API key'):
                registry.update(payload)
            self.assertFalse(path.exists())
            snapshot = registry.update({**payload, 'api_key': 'fixture-key'})
            self.assertTrue(snapshot['providers'][0]['key_configured'])
            self.assertTrue(registry.rows()[0]['key_configured'])
            self.assertEqual(registry.resolve('cloud:gemini:gemini-fixture')[-1], 'fixture-key')
            self.assertNotIn('fixture-key', json.dumps(snapshot))
            self.assertEqual(json.loads(path.read_text()), {'gemini': ['gemini-fixture']})

    def test_provider_selection_persists_model_ids_and_keeps_keys_in_memory(self):
        unset_keys = {variable: '' for _, _, variable in PROVIDERS.values()}
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, unset_keys):
            path = Path(directory) / 'models.json'
            registry = CloudModels(path)
            for provider, (label, base_url, _) in PROVIDERS.items():
                selection = f'cloud:{provider}:sample/model'
                registry.update({'provider': provider, 'action': 'add_model', 'model': 'sample/model'})
                with self.assertRaisesRegex(ValueError, 'API key'):
                    registry.resolve(selection)
                snapshot = registry.update({'provider': provider, 'action': 'set_key', 'api_key': 'fixture-key'})
                self.assertNotIn('fixture-key', json.dumps(snapshot))
                self.assertNotIn('fixture-key', path.read_text())
                config = ModelConfig(*registry.resolve(selection))
                self.assertNotIn('fixture-key', repr(config))
                client = config.create()
                self.assertEqual(client.base_url if provider == 'gemini' else client.openai_api_base, base_url)
                self.assertEqual(client.model_name, 'sample/model')
                self.assertTrue(base_url.startswith('https://'))
                self.assertIn(label, config.connection_failure())
                self.assertFalse(CloudModels(path).rows()[-1]['key_configured'])
                registry.update({'provider': provider, 'action': 'clear_key'})
                with self.assertRaisesRegex(ValueError, 'API key'):
                    registry.resolve(selection)
                registry.update({'provider': provider, 'action': 'remove_model', 'model': 'sample/model'})
                with self.assertRaisesRegex(ValueError, 'no longer configured'):
                    registry.resolve(selection)

    def test_gemini_uses_native_tools_and_replays_signed_parallel_calls(self):
        provider = ModelConfig('gemini', 'models/gemini-test', api_key='fixture-key').create()
        agent = object.__new__(StudioAgent)
        bound = provider.bind_tools(agent._tool_schemas(), strict=False)
        parts = [
            {'functionCall': {'id': 'provider-call', 'name': 'inspect_model', 'args': {}},
             'thoughtSignature': 'fixture-signature'},
            {'functionCall': {'name': 'class_contract', 'args': {'name': 'WingTutorial.WingRib'}}},
        ]
        local = AIMessage(content='', additional_kwargs={'loom_local_calls': True},
                          tool_calls=[{'id': 'local', 'name': 'inspect_model', 'args': {}}])
        messages = [SystemMessage(content='LOOM instructions'), HumanMessage(content='What does this model do?'),
                    local, ToolMessage(content='{"summary":"Local evidence"}', tool_call_id='local')]
        url = PROVIDERS['gemini'][1] + '/models/gemini-test:generateContent'
        def response(returned_parts):
            return httpx.Response(200, request=httpx.Request('POST', url),
                                  json={'candidates': [{'content': {'role': 'model', 'parts': returned_parts}}]})
        with patch('studio_chat_gemini.httpx.post', side_effect=[response(parts), response([{'text': 'A rib.'}])]) as post:
            answer = bound.invoke(messages)
            results = [ToolMessage(content='{"evidence":true}', tool_call_id=call['id']) for call in answer.tool_calls]
            reply = bound.invoke([*messages, answer, *results])
        self.assertEqual(reply.content, 'A rib.')
        args, kwargs = post.call_args_list[0]
        self.assertEqual(args, (url,))
        self.assertEqual(kwargs['headers'], {'x-goog-api-key': 'fixture-key'})
        first = kwargs['json']
        self.assertEqual(first['systemInstruction'], {'parts': [{'text': 'LOOM instructions'}]})
        self.assertIn('Local evidence', first['contents'][0]['parts'][1]['text'])
        declarations = {row['name']: row['parametersJsonSchema'] for row in first['tools'][0]['functionDeclarations']}
        self.assertEqual(declarations['inspect_model']['properties'], {})
        bindings = declarations['propose_edit']['properties']['add_instances']['items']['properties']['bindings']
        self.assertEqual(bindings['additionalProperties'], {'type': 'string'})
        follow_up = post.call_args_list[1].kwargs['json']['contents']
        self.assertEqual([row['role'] for row in follow_up], ['user', 'model', 'user'])
        self.assertEqual(follow_up[1]['parts'], parts)
        self.assertEqual(follow_up[2]['parts'], [
            {'functionResponse': {'name': 'inspect_model', 'id': 'provider-call', 'response': {'evidence': True}}},
            {'functionResponse': {'name': 'class_contract', 'response': {'evidence': True}}},
        ])

    def test_gemini_http_400_invalid_key_is_reported_as_a_key_error(self):
        request = httpx.Request('POST', PROVIDERS['gemini'][1])
        response = httpx.Response(400, request=request, json={'error': {
            'message': 'API key not valid. Do not expose private data.',
            'details': [{'reason': 'API_KEY_INVALID'}],
        }})
        with self.assertRaises(httpx.HTTPStatusError) as caught:
            response.raise_for_status()
        message = ModelRequestError(caught.exception).describe('Google Gemini')
        self.assertIn('rejected the API key', message)
        self.assertNotIn('private data', message)

    def test_gemini_connection_test_distinguishes_a_tool_schema_rejection(self):
        model = ModelConfig('gemini', 'gemini-test', api_key='fixture-key').create()
        request = httpx.Request('POST', PROVIDERS['gemini'][1])
        ok = httpx.Response(200, request=request, json={'candidates': [{'content': {'parts': [{'text': 'OK'}]}}]})
        bad_tools = httpx.Response(400, request=request, json={'error': {'details': [{
            'fieldViolations': [{'field': 'tools[0].functionDeclarations[7]'}],
        }]}})
        with patch('studio_chat_gemini.httpx.post', side_effect=[ok, bad_tools]) as post:
            with self.assertRaisesRegex(ValueError, r'LOOM tool request failed.*tools\[0\]\.functionDeclarations\[7\]'):
                model.test_connection(StudioAgent._tool_schemas())
        plain, tools = [call.kwargs['json'] for call in post.call_args_list]
        self.assertNotIn('tools', plain)
        self.assertEqual(len(tools['tools'][0]['functionDeclarations']), len(StudioAgent._tool_schemas()))
        self.assertNotIn('fixture-key', json.dumps(tools))

    def test_gemini_retries_service_unavailability_without_changing_the_request(self):
        model = ModelConfig('gemini', 'gemini-test', api_key='fixture-key').create()
        request = httpx.Request('POST', PROVIDERS['gemini'][1])
        busy = httpx.Response(503, request=request, headers={'Retry-After': '3'})
        ok = httpx.Response(200, request=request, json={'candidates': [{'content': {'parts': [{'text': 'OK'}]}}]})
        with patch('studio_chat_gemini.httpx.post', side_effect=[busy, busy, ok]) as post, \
                patch('studio_chat_gemini.sleep') as wait, patch('studio_chat_gemini.uniform', return_value=0):
            self.assertEqual(model.invoke([HumanMessage(content='Reply with OK.')]).content, 'OK')
        self.assertEqual(post.call_count, 3)
        self.assertEqual(post.call_args_list[0], post.call_args_list[-1])
        self.assertEqual([call.args for call in wait.call_args_list], [(3,), (3,)])

    def test_gemini_waits_for_the_minute_limit_only_once_per_turn(self):
        model = ModelConfig('gemini', 'gemini-test', api_key='fixture-key').create()
        request = httpx.Request('POST', PROVIDERS['gemini'][1])
        limit = httpx.Response(429, request=request, json={'error': {'details': [
            {'violations': [{'quotaId': 'GenerateContentInputTokensPerModelPerMinute-FreeTier'}]},
            {'retryDelay': '2.25s'},
        ]}})
        ok = httpx.Response(200, request=request, json={'candidates': [{'content': {'parts': [{'text': 'OK'}]}}]})
        messages = [HumanMessage(content='Reply with OK.')]
        with patch('studio_chat_gemini.httpx.post', side_effect=[limit, ok, limit]) as post, \
                patch('studio_chat_gemini.sleep') as wait, patch('studio_chat_gemini.uniform', return_value=0):
            self.assertEqual(model.invoke(messages).content, 'OK')
            with self.assertRaises(ModelRequestError) as caught:
                model.invoke(messages)
        self.assertEqual(post.call_count, 3)
        wait.assert_called_once_with(3)
        self.assertIn('tokens per minute', caught.exception.describe('Google Gemini'))
        self.assertIn('3 seconds', caught.exception.describe('Google Gemini'))
