"""Exercise discovery, request-scoped model switching and persisted attribution."""
import json
import os
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from urllib.error import URLError
from urllib.request import urlopen

from studio_chat import ChatService, ModelConfig
from studio_server import StudioHandler


class OllamaModelsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        class OllamaHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.respond({'models': cls.models})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                cls.inspected.append(body['model'])
                self.respond({'capabilities': ['embedding'] if body['model'] == 'embedding:latest' else ['completion', 'tools']})

            def respond(self, value):
                data = json.dumps(value).encode()
                self.send_response(200)
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *_):
                pass

        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), OllamaHandler)
        cls.worker = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.worker.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.worker.join()

    def setUp(self):
        type(self).models = [
            {'name': 'qwen3:8b'},  # Older /api/tags responses omit capabilities.
            {'name': 'cadagent-qwen3:8b', 'capabilities': ['completion', 'tools']},
            {'name': 'embedding:latest', 'capabilities': ['embedding']},
        ]
        type(self).inspected = []
        self.config = ModelConfig(provider='ollama', model='cadagent-qwen3:8b',
                                  base_url=f'http://127.0.0.1:{self.server.server_port}/v1/')

    def test_lists_installed_models_including_older_metadata(self):
        result = self.config.ollama_models()
        self.assertEqual(result['default_model'], 'cadagent-qwen3:8b')
        self.assertEqual(result['models'], [
            {'name': 'cadagent-qwen3:8b', 'tools': True},
            {'name': 'embedding:latest', 'tools': False},
            {'name': 'qwen3:8b', 'tools': None},
        ])

    def test_switch_validates_capabilities_without_mutating_default(self):
        selected = self.config.with_ollama_model('qwen3:8b')
        self.assertEqual(selected.model, 'qwen3:8b')
        self.assertEqual(self.config.model, 'cadagent-qwen3:8b')
        self.assertEqual(self.inspected, ['qwen3:8b'])

    def test_missing_model_rejected_without_inspection_or_download(self):
        with self.assertRaisesRegex(ValueError, 'no longer installed'):
            self.config.with_ollama_model('not-installed:latest')
        self.assertEqual(self.inspected, [])

    def test_non_tool_model_rejected(self):
        with self.assertRaisesRegex(ValueError, 'does not support tool calling'):
            self.config.with_ollama_model('embedding:latest')

    def test_empty_installation_and_refresh(self):
        type(self).models = []
        self.assertEqual(self.config.ollama_models()['models'], [])
        type(self).models = [{'name': 'newly-installed:latest'}]
        self.assertEqual(self.config.ollama_models()['models'][0]['name'], 'newly-installed:latest')

    def test_other_providers_are_not_probed_or_overridden(self):
        config = ModelConfig(provider='openai', model='cloud-model')
        with patch('urllib.request.urlopen') as request:
            self.assertFalse(config.ollama_models()['available'])
            with self.assertRaisesRegex(ValueError, 'Ollama connection only'):
                config.with_ollama_model('qwen3:8b')
            request.assert_not_called()

    def test_server_errors_do_not_expose_private_details(self):
        with patch('urllib.request.urlopen', side_effect=URLError('private response details')):
            with self.assertRaisesRegex(ValueError, 'Start Ollama') as raised:
                self.config.ollama_models()
        self.assertNotIn('private response details', str(raised.exception))

    def test_selection_controls_client_and_is_saved_per_reply(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / 'model_library'
            root.mkdir()
            env = root.parent / '.env'
            original = f'MT_CHAT_PROVIDER=ollama\nMT_CHAT_MODEL={self.config.model}\nMT_CHAT_BASE_URL={self.config.base_url}\n'
            env.write_text(original)
            path = 'User Library/Demo/Example.mt'
            index = SimpleNamespace(storage=root.parent / 'output/knowledge', allowed_paths=lambda _: {path})
            chat = ChatService(root, index=index)
            entry = {'class_id': 'demo-class', 'qualified_name': 'Demo.Example'}
            context = dict(project='Demo', project_id='demo-project', class_id=entry['class_id'],
                           graph={'class': entry}, source_path=path, source_hash='source', source_set_hash='set',
                           revision_kind='Saved', unsaved=False, selected_symbol=None, selected_symbols=[], template_path=None)
            chat.context = Mock(return_value=context)
            chat._scope = Mock(return_value=({'project_id': context['project_id']}, path))
            chat._source_is_unchanged = Mock()
            created = []
            scope = {'project': 'Demo', 'source_path': path}

            def create(config):
                created.append(config.model)
                return object()

            result = dict(reply='Checked.', trace=[], observations=[], agent_activity=[], model_used=True)
            clean_environment = {key: value for key, value in os.environ.items() if not key.startswith('MT_CHAT_')}
            with patch.dict(os.environ, clean_environment, clear=True), \
                    patch.object(ModelConfig, 'create', autospec=True, side_effect=create), \
                    patch('studio_chat.library_source', return_value={'entry': entry}), \
                    patch('studio_chat.StudioSkills'), patch('studio_chat_agent.StudioAgent') as agent:
                agent.return_value.run.return_value = result
                first = chat.send({**scope, 'message': 'Inspect.', 'model': 'qwen3:8b'})
                second = chat.send({**scope, 'message': 'Continue.', 'model': 'cadagent-qwen3:8b', 'thread_id': first['thread_id']})
                chat.send({**scope, 'message': 'Default connection.'})
                self.assertEqual(created, ['qwen3:8b', 'cadagent-qwen3:8b', 'cadagent-qwen3:8b'])
                self.assertEqual(second['thread_id'], first['thread_id'])
                history = chat.history({'project': 'Demo', 'source_path': path, 'thread_id': first['thread_id']})
                self.assertEqual([turn['model'] for turn in history['turns']], ['qwen3:8b', 'cadagent-qwen3:8b'])
                with self.assertRaisesRegex(ValueError, 'no longer installed'):
                    chat.send({'message': 'Unavailable.', 'model': 'removed-model'})
                self.assertEqual(len(created), 3)
            self.assertEqual(env.read_text(), original)

    def test_model_list_is_exposed_through_studio_http(self):
        class Handler(StudioHandler):
            def log_message(self, *_):
                pass

        chat = SimpleNamespace(models=self.config.ollama_models)
        with patch('studio_server.chat_service', return_value=chat):
            server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                with urlopen(f'http://127.0.0.1:{server.server_port}/api/chat/models', timeout=5) as response:
                    self.assertEqual(response.headers['Cache-Control'], 'no-store')
                    self.assertEqual(json.load(response), self.config.ollama_models())
            finally:
                server.shutdown()
                server.server_close()
                worker.join()


if __name__ == '__main__':
    unittest.main()
