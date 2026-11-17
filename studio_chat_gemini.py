"""Connect the LOOM supervisor to Gemini's native GenerateContent API."""
import json
import re
from random import uniform
from time import sleep
from urllib.parse import quote
from uuid import uuid4

import httpx
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import PrivateAttr, SecretStr

from studio_chat_providers import ModelRequestError


class GeminiChat(BaseChatModel):
    model_name: str
    api_key: SecretStr
    base_url: str
    _retried_rate_limit: bool = PrivateAttr(default=False)

    @property
    def _llm_type(self):
        return 'loom-gemini'

    def bind_tools(self, tools, **kwargs):
        declarations = [
            {'name': tool['function']['name'], 'description': tool['function']['description'],
             'parametersJsonSchema': tool['function']['parameters']}
            for tool in tools
        ]
        return self.bind(declarations=declarations)

    def test_connection(self, tools):
        checks = (
            ('Basic Gemini request', self, [HumanMessage(content='Reply with OK.')]),
            ('LOOM tool request', self.bind_tools(tools), [
                SystemMessage(content='You are the LOOM assistant.'),
                HumanMessage(content='Call inspect_model with no arguments.'),
            ]),
        )
        for label, model, messages in checks:
            try:
                result = model.invoke(messages)
                if not result.content and not result.tool_calls:
                    raise ValueError('Gemini returned no answer.')
            except ModelRequestError as error:
                raise ValueError(f'{label} failed. {error.describe("Google Gemini")}') from None
            except Exception as error:
                reason = ModelRequestError(error).describe('Google Gemini')
                raise ValueError(f'{label} failed. {reason}') from None
        return ('Gemini accepted your key, model, and LOOM’s tool schemas. '
                'No MT source or conversation was sent.')

    def _generate(self, messages, stop=None, run_manager=None, *, declarations=()):
        payload = self._payload(messages, declarations)
        if stop:
            payload['generationConfig'] = {'stopSequences': stop}
        model = quote(self.model_name.removeprefix('models/'), safe='')
        url = f'{self.base_url.rstrip("/")}/models/{model}:generateContent'
        headers = {'x-goog-api-key': self.api_key.get_secret_value()}
        backoffs = iter((1, 2))
        while True:
            response = httpx.post(url, headers=headers, json=payload, timeout=40)
            if response.status_code < 400:
                break
            try:
                response.raise_for_status()
            except httpx.HTTPStatusError as error:
                failure = ModelRequestError(error)
            if failure.status == 429:
                delay = failure.retry_after
                if (self._retried_rate_limit or failure.rate_limit not in ('tokens per minute', 'requests per minute')
                        or delay is None or delay > 55 or failure.request_too_large):
                    raise failure from None
                self._retried_rate_limit = True
                sleep(max(1, delay) + uniform(0, 0.25))
                continue
            backoff = next(backoffs, None)
            if failure.status != 503 or backoff is None:
                raise failure from None
            retry_after = response.headers.get('Retry-After', '')
            if re.fullmatch(r'[0-9]{1,8}', retry_after):
                delay = int(retry_after)
                if delay > 10:
                    raise failure from None
                backoff = max(backoff, delay)
            sleep(backoff + uniform(0, 0.25))
        response.raise_for_status()
        body = response.json()
        candidates = body.get('candidates') or []
        if not candidates:
            raise ValueError('Gemini returned no answer.')
        candidate = candidates[0]
        if candidate.get('finishReason') == 'MALFORMED_FUNCTION_CALL':
            raise ModelRequestError(tool_failed=True)
        content = candidate.get('content') or {}
        parts = content.get('parts', [])
        calls = []
        original_calls = {}
        for part in parts:
            call = part.get('functionCall')
            if call:
                call_id = uuid4().hex
                calls.append({'name': call['name'], 'args': call.get('args') or {}, 'id': call_id})
                original_calls[call_id] = (call['name'], call.get('id'))
        message = AIMessage(
            content=''.join(part.get('text', '') for part in parts if not part.get('thought')),
            tool_calls=calls,
            additional_kwargs={'gemini_parts': parts, 'gemini_calls': original_calls},
        )
        return ChatResult(generations=[ChatGeneration(message=message)])

    @staticmethod
    def _payload(messages, declarations):
        contents = []
        instructions = []
        local_calls = {}
        original_calls = {}

        def append(role, part):
            if contents and contents[-1]['role'] == role:
                contents[-1]['parts'].append(part)
            else:
                contents.append({'role': role, 'parts': [part]})

        for message in messages:
            if isinstance(message, SystemMessage):
                instructions.append({'text': message.content})
            elif message.additional_kwargs.get('loom_local_calls'):
                local_calls.update((call['id'], call['name']) for call in message.tool_calls)
            elif isinstance(message, ToolMessage):
                if message.tool_call_id in local_calls:
                    evidence = {'skill': local_calls[message.tool_call_id], 'result': json.loads(message.content)}
                    append('user', {'text': 'LOOM local tool evidence: ' + json.dumps(evidence, ensure_ascii=False)})
                    continue
                name, original_id = original_calls[message.tool_call_id]
                result = {'name': name, 'response': json.loads(message.content)}
                if original_id:
                    result['id'] = original_id
                append('user', {'functionResponse': result})
            elif isinstance(message, AIMessage):
                if 'gemini_parts' in message.additional_kwargs:
                    # Preserve Gemini's exact parts and thought signatures on follow-up rounds.
                    contents.append({'role': 'model', 'parts': list(message.additional_kwargs['gemini_parts'])})
                    original_calls.update(message.additional_kwargs['gemini_calls'])
                else:
                    append('model', {'text': message.content})
            else:
                append('user', {'text': message.content})

        payload = {'contents': contents}
        if instructions:
            payload['systemInstruction'] = {'parts': instructions}
        if declarations:
            payload['tools'] = [{'functionDeclarations': list(declarations)}]
        return payload
