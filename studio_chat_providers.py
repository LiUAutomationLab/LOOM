"""Cloud model preferences for the local LOOM assistant."""
import json
from math import ceil
import os
import re
import tempfile
import threading
from pathlib import Path


PROVIDERS = {
    'gemini': ('Google Gemini', 'https://generativelanguage.googleapis.com/v1beta', 'GEMINI_API_KEY'),
    'groq': ('Groq', 'https://api.groq.com/openai/v1', 'GROQ_API_KEY'),
    'openai': ('OpenAI (ChatGPT)', 'https://api.openai.com/v1', 'OPENAI_API_KEY'),
}
MODEL_ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9._:/-]{0,199}')


class ModelRequestError(ValueError):
    """Keep only the information LOOM needs to explain a provider failure."""

    def __init__(self, error=None, *, tool_failed=False):
        super().__init__('Model connection failed. Check local chat configuration, endpoint and model availability.')
        self.status = getattr(error, 'status_code', None)
        body = getattr(error, 'body', None)
        response = getattr(error, 'response', None)
        if response is not None and self.status is None:
            self.status = response.status_code
            try:
                body = response.json()
            except ValueError:
                body = None
        if isinstance(body, list) and body:
            body = body[0]
        body = body.get('error', body) if isinstance(body, dict) else {}
        body = body if isinstance(body, dict) else {}
        code = body.get('code')
        self.model_missing = code in ('model_not_found', 'model_decommissioned')
        self.tool_failed = tool_failed or code == 'tool_use_failed' or 'failed_generation' in body
        self.timeout = type(error).__name__ in (
            'APITimeoutError', 'ConnectTimeout', 'ReadTimeout', 'WriteTimeout', 'PoolTimeout',
        )
        details = body.get('details')
        details = [detail for detail in details if isinstance(detail, dict)] if isinstance(details, list) else []
        reasons = [detail.get('reason') for detail in details]
        message = body.get('message')
        message = message.lower() if isinstance(message, str) else ''
        self.invalid_api_key = (
            any(reason in ('API_KEY_INVALID', 'API_KEY_EXPIRED') for reason in reasons)
            or 'api key not valid' in message or 'api key was reported as leaked' in message
        )
        self.key_restricted = any(isinstance(reason, str) and reason.endswith('_BLOCKED')
                                  and reason.startswith('API_KEY_') for reason in reasons)
        self.location_restricted = 'location is not supported' in message or 'unsupported country' in message
        self.billing_required = 'billing' in message and body.get('status') == 'FAILED_PRECONDITION'
        self.tools_unsupported = 'function calling is not supported' in message or 'does not support function calling' in message
        violations = (detail.get('fieldViolations') for detail in details)
        paths = (violation.get('field') for items in violations if isinstance(items, list)
                 for violation in items if isinstance(violation, dict))
        self.invalid_fields = tuple(dict.fromkeys(path for path in paths
                                    if isinstance(path, str) and re.fullmatch(
                                        r'(?:tools|contents|systemInstruction|generationConfig)(?:[.\[\]0-9A-Za-z_]{0,90})',
                                        path,
                                    )))[:3]
        self.request_too_large = (
            code == 'context_length_exceeded' or 'request too large' in message or self.status == 413
        )
        self.rate_limit = next((limit for limit in (
            'tokens per minute', 'tokens per day', 'requests per minute', 'requests per day',
        ) if limit in message), None)
        self.retry_after = None
        if self.status == 429:
            headers = response.headers if response is not None else {}
            hint = headers.get('Retry-After', '')
            if re.fullmatch(r'[0-9]{1,8}', hint):
                self.retry_after = int(hint)
            for detail in details:
                delay = detail.get('retryDelay')
                if isinstance(delay, str) and re.fullmatch(r'[0-9]{1,8}(?:\.[0-9]{1,9})?s', delay):
                    self.retry_after = max(self.retry_after or 0, ceil(float(delay[:-1])))
                violations = detail.get('violations')
                if not self.rate_limit and isinstance(violations, list):
                    for violation in violations:
                        if not isinstance(violation, dict):
                            continue
                        quota = str(violation.get('quotaId', '')).lower()
                        units = 'tokens' if 'token' in quota else 'requests' if 'request' in quota else None
                        window = 'minute' if 'perminute' in quota else 'day' if 'perday' in quota else None
                        if units and window:
                            self.rate_limit = f'{units} per {window}'
                            break

    def describe(self, provider_label):
        if self.request_too_large:
            limit = f' ({self.rate_limit})' if self.rate_limit else ''
            return (f'{provider_label} rejected this request because it exceeds the token limit{limit}. '
                    'Try a shorter conversation or a smaller active MT file.')
        if self.status == 429:
            limit = f' ({self.rate_limit})' if self.rate_limit else ''
            if self.retry_after is not None and self.rate_limit in ('tokens per minute', 'requests per minute'):
                return f'{provider_label} reported a rate limit{limit}. The provider suggests retrying in {self.retry_after} seconds.'
            return f'{provider_label} reported a rate limit{limit}. Check the provider\'s usage and retry when the limit resets.'
        if self.status == 401 or self.invalid_api_key:
            return f'{provider_label} rejected the API key. Set a valid key in Model settings.'
        if self.key_restricted:
            return f'{provider_label} blocked this API key. Check its API and application restrictions.'
        if self.billing_required or self.location_restricted:
            return f'{provider_label} rejected the request because of account billing or regional availability. Check the API key’s project and region.'
        if self.tools_unsupported:
            return f'{provider_label} reports that this model does not support function calling. Select a model with function calling.'
        if self.status == 403:
            return f'{provider_label} denied access. Check the API key\'s project and model permissions.'
        if self.status == 404 or self.model_missing:
            return f'{provider_label} could not find this model. Check the exact model ID and availability for your account.'
        if self.tool_failed:
            return (f'{provider_label} reported an invalid tool call from the model. '
                    'Retry the question or select another model that supports tool calling.')
        if self.timeout:
            return f'{provider_label} did not respond before the request timed out. Try again.'
        if self.status == 503:
            return f'{provider_label} is temporarily unavailable (HTTP 503). Try again shortly.'
        if isinstance(self.status, int) and 400 <= self.status <= 599:
            fields = f' Invalid fields: {", ".join(self.invalid_fields)}.' if self.invalid_fields else ''
            return f'{provider_label} rejected the chat request (HTTP {self.status}).{fields}'
        return f'LOOM could not complete the request to {provider_label}. Check connectivity and try again.'


class CloudModels:
    def __init__(self, path=None):
        if path is None:
            directory = Path(os.environ.get('LOCALAPPDATA') or os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config')
            path = directory / 'LOOM' / 'chat-models.json'
        self.path = Path(path)
        self.keys = {}
        self.lock = threading.RLock()

    def _read(self):
        try:
            models = json.loads(self.path.read_text(encoding='utf-8'))
            if not isinstance(models, dict) or any(
                not isinstance(rows, list) or any(not isinstance(row, str) or not MODEL_ID.fullmatch(row) for row in rows)
                for rows in models.values()
            ):
                raise ValueError
            return models
        except FileNotFoundError:
            return {}
        except (OSError, ValueError):
            raise ValueError('Could not read LOOM model preferences.') from None

    def _write(self, models):
        temporary = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=self.path.parent, delete=False) as stream:
                temporary = Path(stream.name)
                json.dump(models, stream, indent=2)
            temporary.replace(self.path)
        except OSError:
            raise ValueError('Could not save LOOM model preferences.') from None
        finally:
            if temporary:
                temporary.unlink(missing_ok=True)

    def _key(self, provider):
        return self.keys.get(provider) or os.environ.get(PROVIDERS[provider][2], '').strip()

    @staticmethod
    def _validate_key(key):
        if not isinstance(key, str) or not re.fullmatch(r'[!-~]{1,512}', key.strip()):
            raise ValueError('Enter a valid provider API key.')
        return key.strip()

    def settings(self):
        with self.lock:
            models = self._read()
            return {'providers': [
                {'id': provider, 'label': label, 'key_configured': bool(self._key(provider)),
                 'session_key': provider in self.keys, 'key_variable': variable,
                 'models': models.get(provider, [])}
                for provider, (label, _, variable) in PROVIDERS.items()
            ]}

    def update(self, payload):
        provider, action = payload.get('provider'), payload.get('action')
        if not isinstance(provider, str) or provider not in PROVIDERS:
            raise ValueError('Choose a supported cloud provider.')
        with self.lock:
            if action in ('add_model', 'remove_model'):
                model = payload.get('model')
                if not isinstance(model, str) or not MODEL_ID.fullmatch(model):
                    raise ValueError('Enter the model ID as listed by the provider.')
                key = self._validate_key(payload['api_key']) if action == 'add_model' and 'api_key' in payload else None
                models = self._read()
                existing = set(models.get(provider, []))
                if action == 'add_model':
                    existing.add(model)
                else:
                    existing.discard(model)
                models[provider] = sorted(existing)
                self._write(models)
                if key is not None:
                    self.keys[provider] = key
            elif action == 'set_key':
                self.keys[provider] = self._validate_key(payload.get('api_key'))
            elif action == 'clear_key':
                self.keys.pop(provider, None)
            else:
                raise ValueError('Unknown model settings action.')
            return self.settings()

    def rows(self):
        return [
            {'id': f'cloud:{provider["id"]}:{model}', 'name': model, 'provider': provider['id'],
             'provider_label': provider['label'], 'key_configured': provider['key_configured']}
            for provider in self.settings()['providers'] for model in provider['models']
        ]

    def resolve(self, selection):
        with self.lock:
            row = next((row for row in self.rows() if row['id'] == selection), None)
            if not row:
                raise ValueError('The selected cloud model is no longer configured. Open Model settings.')
            provider = row['provider']
            key = self._key(provider)
            if not key:
                raise ValueError(f'Add a {row["provider_label"]} API key in Model settings.')
            return provider, row['name'], PROVIDERS[provider][1], key


CLOUD_MODELS = CloudModels()
