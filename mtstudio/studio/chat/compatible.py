"""Any model server that speaks the common chat format (OpenAI-style /v1/chat/completions): LM Studio, vLLM, llama.cpp, or a hosted service.

Provider `compatible` in Preferences > Assistant > Chat model. It has an address, a model name and, if the server wants one, a key. Unlike
Ollama the server may be outside the network, so an address that is not local is named and must be confirmed (`confirm_host`) before
anything is sent to it, the check included. The key is kept with the other providers' keys (chat/model.py), is tied to the address it was
given for, and is never sent back, logged or put in a message. What a server can do is found out by asking it: a call with a tool, and a
small red picture. A server's own error text is never shown: it may repeat request headers."""
from __future__ import annotations

import http.client
import ipaddress
import json
import socket
import struct
import time
import urllib.error
import urllib.request
import zlib
from base64 import b64encode
from urllib.parse import urlsplit

PING_TIMEOUT = 240     # a server on this PC may load the model first
LIST_TIMEOUT = 15
BROKEN = (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError, http.client.HTTPException)      # no answer, or one in another format
_checked: dict = {}    # (address, model) -> {'tools', 'vision'}: what the last check found, used by the save that follows it


def address(text) -> tuple[str, str]:
    """(address ending in /v1 or the path as given, the host when it is outside this network, else ''), or ValueError with a plain reason."""
    raw = str(text or '').strip().rstrip('/')
    if not raw:
        raise ValueError('Enter the address of the model server, for example http://127.0.0.1:1234/v1')
    if '://' not in raw:
        raw = 'http://' + raw
    for tail in ('/chat/completions', '/completions', '/models'):      # the whole call pasted instead of the address
        raw = raw.removesuffix(tail)
    parts = urlsplit(raw)
    if parts.scheme not in ('http', 'https'):
        raise ValueError('The address must start with http:// or https://')
    if parts.username or parts.password:
        raise ValueError('Do not put a user name or password in the address')
    if parts.query or parts.fragment:
        raise ValueError('The address ends with its path, such as /v1: leave out what follows ? or #')
    host = parts.hostname
    if not host:
        raise ValueError('The address has no host name')
    try:
        port = parts.port
    except ValueError:
        raise ValueError('The port is not a number between 1 and 65535') from None
    try:
        found = {info[4][0].split('%')[0] for info in socket.getaddrinfo(host, port or (443 if parts.scheme == 'https' else 80), type=socket.SOCK_STREAM)}
    except OSError:
        raise ValueError(f'Cannot find {host}. Check the address and your network.') from None
    outside = False
    for one in map(ipaddress.ip_address, found):
        if one.is_unspecified or one.is_multicast or one.is_link_local:
            raise ValueError(f'{host} is not an address a model server can have.')
        outside = outside or not (one.is_loopback or one.is_private)
    if outside and parts.scheme != 'https':
        raise ValueError(f'{host} is outside your network: use its https:// address, so nobody on the way can read the messages or the key.')
    shown = (f'[{host}]' if ':' in host else host) + (f':{port}' if port else '')
    return f'{parts.scheme}://{shown}{parts.path.rstrip("/") or "/v1"}', host if outside else ''


def confirmed(outside: str, confirm_host) -> None:
    if outside and str(confirm_host or '').strip().lower() != outside.lower():
        raise ValueError(f'{outside} is outside your network. Tick "Send my chat to {outside}" first: messages, pictures and facts about the open model go there.')


class _NoRedirect(urllib.request.HTTPRedirectHandler):      # the key goes to the address the person gave and nowhere else
    def redirect_request(self, *args, **kwargs):
        return None


def _call(base: str, path: str, key: str, payload=None, timeout=LIST_TIMEOUT):
    headers = {'Content-Type': 'application/json', **({'Authorization': f'Bearer {key}'} if key else {})}
    request = urllib.request.Request(base + path, data=json.dumps(payload).encode('utf-8') if payload is not None else None, headers=headers,
                                     method='POST' if payload is not None else 'GET')
    with urllib.request.build_opener(_NoRedirect).open(request, timeout=timeout) as reply:
        return json.loads(reply.read(20_000_000).decode('utf-8'))


def _said(error, base: str) -> ValueError:
    """The plain words for a call that failed; never the server's own text."""
    host = urlsplit(base).hostname
    if isinstance(error, urllib.error.HTTPError):
        code = error.code
        if code in (401, 403):
            return ValueError(f'{host} refused the key. Check it, or paste one if this server needs one.')
        if code == 404:
            return ValueError(f'{host} does not know this address or model ({code}). The address usually ends with /v1.')
        if code == 429:
            return ValueError(f'{host} says there were too many requests, or the credit is used up.')
        if 300 <= code < 400:
            return ValueError(f'{host} sends this address on to another one. Enter the final address.')
        return ValueError(f'{host} answered {code}.')
    if isinstance(error, (TimeoutError, socket.timeout)) or isinstance(getattr(error, 'reason', None), TimeoutError):
        return ValueError(f'{host} took too long to answer.')
    if isinstance(error, OSError):
        return ValueError(f'Could not reach {host}. Is the server running, and is the address right?')
    return ValueError(f'{host} answered, but not in the common chat format. Check the address.')


def models(base: str, key: str) -> list[str]:
    """The model names the server lists (GET /models); [] when it keeps no list."""
    try:
        rows = _call(base, '/models', key)
    except urllib.error.HTTPError as error:
        if error.code in (404, 405):
            return []
        raise _said(error, base) from None
    except BROKEN as error:
        raise _said(error, base) from None
    rows = rows.get('data') if isinstance(rows, dict) else None
    return sorted({str(row.get('id')) for row in rows or [] if isinstance(row, dict) and row.get('id')})[:300]


def _red_picture() -> str:
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    size = 64
    return 'data:image/png;base64,' + b64encode(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', size, size, 8, 2, 0, 0, 0))
                                                + chunk(b'IDAT', zlib.compress((b'\0' + b'\xff\0\0' * size) * size)) + chunk(b'IEND', b'')).decode('ascii')


def _answer(base, key, model, content, **extra) -> str:
    reply = _call(base, '/chat/completions', key, {'model': model, 'messages': [{'role': 'user', 'content': content}], **extra}, PING_TIMEOUT)
    message = reply['choices'][0]['message']
    return str(message.get('content') or '').strip()


TOOL = {'type': 'function', 'function': {'name': 'ready', 'description': 'Say that you are ready.', 'parameters': {'type': 'object', 'properties': {}}}}


def check(base: str, key: str, model: str) -> dict:
    """Ask the model for one word, with a tool declared and with a small picture: whether it answers, takes tools and sees pictures."""
    if not model:
        raise ValueError('Write or choose the model name')
    started = time.perf_counter()
    try:
        reply = _answer(base, key, model, 'Reply with the single word: ready')
    except BROKEN as error:
        raise _said(error, base) from None
    seconds = round(time.perf_counter() - started, 1)

    def works(content, good=lambda text: True, **extra) -> bool:
        try:
            return good(_answer(base, key, model, content, **extra).lower())
        except BROKEN:
            return False
    tools = works('Call the tool ready.', tools=[TOOL])
    vision = works([{'type': 'text', 'text': 'Which colour is this picture? Answer with one word.'}, {'type': 'image_url', 'image_url': {'url': _red_picture()}}],
                   lambda text: 'red' in text)
    _checked[(base, model)] = {'tools': tools, 'vision': vision}
    return {'ok': True, 'base_url': base, 'model': model, 'seconds': seconds, 'reply': reply[:80], 'tools': tools, 'vision': vision,
            'message': f'Connected. The model answered in {seconds} s. ' + ('It takes tools' if tools else 'It does not take tools, so it can answer questions but not change the model')
                       + (' and sees pictures.' if vision else '. It does not see pictures.')}


def test(root, payload: dict) -> dict:
    """POST /api/chat/model/test with provider compatible: without a model the server's list of models, else the check."""
    from mtstudio.studio.chat.model import load_saved
    base, outside = address(payload.get('base_url'))
    saved = load_saved(root) or {}
    if base != saved.get('compatible_url'):      # a saved address was confirmed when it was saved
        confirmed(outside, payload.get('confirm_host'))
    key = kept_key(saved, base, payload.get('api_key'))
    model = str(payload.get('model') or '').strip()
    return {'base_url': base, 'outside': outside, 'models': models(base, key)} if not model else {**check(base, key, model), 'outside': outside}


def kept_key(saved: dict, base: str, typed) -> str:
    """The typed key, else the saved one when it was saved for this same address."""
    key = str(typed or '').strip()
    if any(character.isspace() for character in key) or len(key) > 4000:
        raise ValueError('That does not look like a key: it has a space or a line break in it.')
    return key or (saved.get('compatible_api_key', '') if saved.get('compatible_url') == base else '')


def to_save(root, before: dict, model: str, base_url: str, api_key: str, confirm_host) -> dict:
    """The fields of the settings file for this provider, after the server answered once."""
    base, outside = address(base_url or before.get('compatible_url'))
    if base != before.get('compatible_url'):
        confirmed(outside, confirm_host)
    name = str(model or '').strip()
    if not name or len(name) > 200:
        raise ValueError('Write or choose the model name')
    key = kept_key(before, base, api_key)
    same = base == before.get('compatible_url') and name == before.get('compatible_model') and not api_key
    if (base, name) not in _checked and not same:
        check(base, key, name)
    found = _checked.get((base, name)) or {'tools': before.get('compatible_tools', True), 'vision': before.get('compatible_vision', False)}
    return {'model': name, 'compatible_url': base, 'compatible_model': name, 'compatible_outside': outside, 'compatible_tools': found['tools'],
            'compatible_vision': found['vision'], **({'compatible_api_key': key} if key else {})}


def client(config, local: bool):
    """The LangChain client for a message: streaming, and tools when the server takes them."""
    from langchain_openai import ChatOpenAI

    class ChatWithoutTools(ChatOpenAI):
        """A server that refuses tools: the Chat offers none, and the model answers from what the Studio looked up first."""
        def bind_tools(self, tools, **kwargs):
            return self
    return (ChatOpenAI if config.tools else ChatWithoutTools)(
        model=config.model, api_key=config.api_key or 'local-model', base_url=config.base_url, use_responses_api=False, max_retries=0,
        timeout=180 if local else 120)      # a server on this PC or a private network loads a large model in more than 40 s (audit CS-027)
