"""Local Ollama failure diagnostics must stay useful without leaking credentials."""
import io
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from studio_chat import ModelConfig


class ModelConnectionTests(unittest.TestCase):
    def setUp(self):
        self.config = ModelConfig(provider='ollama', model='cadagent-qwen3:8b')

    @patch('urllib.request.urlopen', side_effect=URLError('private exception data'))
    def test_stopped_server(self, request):
        message = self.config.connection_failure()
        self.assertIn('Ollama is not responding', message)
        self.assertIn('setup-ollama.ps1', message)
        self.assertNotIn('private exception data', message)

    @patch('urllib.request.urlopen')
    def test_missing_model(self, request):
        request.side_effect = [io.BytesIO(b'{}'), HTTPError('local', 404, 'private', {}, None)]
        self.assertIn('model is missing', self.config.connection_failure())
        self.assertIn(b'cadagent-qwen3:8b', request.call_args.args[0].data)

    @patch('urllib.request.urlopen', side_effect=lambda *a, **k: io.BytesIO(b'{}'))
    def test_healthy_server_but_failed_inference(self, request):
        self.assertIn('inference failed', self.config.connection_failure())

    @patch('urllib.request.urlopen')
    def test_no_probes_or_credentials_for_remote_connections(self, request):
        for config in (
            ModelConfig(provider='ollama', base_url='http://remote-host:11434/v1'),
            ModelConfig(provider='ollama', base_url='http://user:secret@localhost:11434/v1'),
            ModelConfig(provider='ollama', base_url='http://[invalid'),
        ):
            self.assertEqual(config.connection_failure(), 'Model connection failed. Check local chat configuration, endpoint and model availability.')
        cloud = ModelConfig(provider='openai', api_key='secret')
        self.assertIn('OpenAI', cloud.connection_failure())
        self.assertNotIn('secret', cloud.connection_failure())
        request.assert_not_called()


if __name__ == '__main__':
    unittest.main()
