"""The chat model chosen in Preferences: where Ollama runs, which model, and a safe way to look at it.

The choice is saved next to the chat history (``output/chat/model-settings.json``) so it belongs to this
computer, not to a browser. Environment variables still win, then this file, then ``.env``.

Chat messages carry facts about the open model, so the address is restricted: only this PC or a private
network (loopback, 192.168.x.x, 10.x.x.x, 172.16-31.x.x and their IPv6 equivalents) is accepted. A public
address or a cloud metadata address is refused before anything is sent.

Claude (provider ``anthropic``) is the one choice that leaves the network: it is an optional add-on, chosen on purpose in
Preferences, which says so before saving. Its API key is kept in the same file and never sent back to the browser. Provider ``compatible``
(chat/compatible.py) is any other server with the common chat format; one outside the network is named and confirmed before it is used.
"""
import ipaddress
import json
import os
import re
import socket
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

LOCAL_URL = 'http://127.0.0.1:11434'
PROVIDERS = {'', 'ollama', 'anthropic', 'compatible'}   # '' means library tools only, no model; anthropic is the optional Claude add-on
PROBE_TIMEOUT = 8
PING_TIMEOUT = 240           # a cold 27B model can take a while to load into memory


def settings_path(root):
    return Path(root).resolve().parent / 'output' / 'chat' / 'model-settings.json'


def _address_problem(address):
    if address.is_unspecified or address.is_multicast or address.is_link_local:
        return 'link-local, multicast and unspecified addresses are not allowed'
    if address.is_loopback or address.is_private:
        return ''
    return 'only this PC or a private network address is allowed (for example 127.0.0.1, 192.168.x.x, 10.x.x.x)'


def normalise_host(text):
    """Return ``http://host:port`` for a user-typed Ollama address, or raise ValueError with a plain reason."""
    raw = str(text or '').strip()
    if not raw:
        raise ValueError('Enter the address of the Ollama machine, for example http://192.168.1.20:11434')
    if '://' not in raw:
        raw = 'http://' + raw
    parts = urlsplit(raw)
    if parts.scheme not in {'http', 'https'}:
        raise ValueError('The address must start with http:// or https://')
    if parts.username or parts.password:
        raise ValueError('Do not put a user name or password in the address')
    host = parts.hostname
    if not host:
        raise ValueError('The address has no host name')
    try:
        port = 11434 if parts.port is None else parts.port   # port 0 is a mistake, not "use the default"
    except ValueError:
        raise ValueError('The port is not a number between 1 and 65535') from None
    if not 1 <= port <= 65535:
        raise ValueError('The port is not a number between 1 and 65535')
    try:
        found = {info[4][0] for info in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)}
    except OSError:
        raise ValueError(f'Cannot find {host}. Check the address and your network.') from None
    for text_address in found:
        problem = _address_problem(ipaddress.ip_address(text_address.split('%')[0]))
        if problem:
            raise ValueError(f'{host} resolves to {text_address}: {problem}.')
    shown = f'[{host}]' if ':' in host else host
    return f'{parts.scheme}://{shown}:{port}'


def _request(base, path, payload=None, timeout=PROBE_TIMEOUT):
    data = json.dumps(payload).encode('utf-8') if payload is not None else None
    request = urllib.request.Request(base + path, data=data, method='POST' if data else 'GET',
                                     headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode('utf-8'))
    except urllib.error.HTTPError as error:
        raise ValueError(f'The Ollama machine answered {error.code} for {path}') from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise ValueError(f'Could not reach Ollama at {base}. Is it running, and is the address right?') from None
    except ValueError:
        raise ValueError(f'{base} answered, but not like Ollama does. Check the address and port.') from None


_SHOWN: dict = {}      # (base, model name, digest) -> capabilities: /api/show per model was asked again at every listing (speed audit SPD-020)


def _capabilities(base, item):
    name = item.get('name') or item.get('model')
    version = item.get('digest') or item.get('modified_at')
    if not version:            # nothing names the installed version: ask every time, as before
        try:
            return _request(base, '/api/show', {'model': name}).get('capabilities') or []
        except ValueError:
            return []
    key = (base, name, version)
    if key not in _SHOWN:
        try:
            _SHOWN[key] = _request(base, '/api/show', {'model': name}).get('capabilities') or []
        except ValueError:
            return []      # not kept: asked again next time
    return _SHOWN[key]


def list_models(base_url):
    """The models installed on an Ollama machine, with whether each can call tools (chat needs that). Each model's capabilities are kept
    per installed version (its digest), and asked for several models at once."""
    base = normalise_host(base_url)
    version = _request(base, '/api/version').get('version', '')
    rows = []
    items = [item for item in sorted(_request(base, '/api/tags').get('models', []), key=lambda row: row.get('name', ''))[:80]
             if (item.get('name') or item.get('model')) and not (item.get('name') or item.get('model')).startswith('llamacpp:')]
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=8) as pool:
        found = list(pool.map(lambda item: _capabilities(base, item), items))
    for item, capabilities in zip(items, found):
        name = item.get('name') or item.get('model')
        details = item.get('details') or {}
        rows.append({'name': name, 'size_gb': round(item.get('size', 0) / 1e9, 1), 'parameters': details.get('parameter_size', ''),
                     'quantization': details.get('quantization_level', ''), 'tools': 'tools' in capabilities,
                     'completion': 'completion' in capabilities, 'vision': 'vision' in capabilities,
                     'embedding_only': 'embedding' in capabilities})   # Ollama lists 'tools' for some embedding models, so tools alone is not enough
    seen, unique = set(), []
    for row in rows:   # a machine can list the same model twice under different tags
        if row['name'] not in seen:
            seen.add(row['name'])
            unique.append(row)
    return {'base_url': base, 'version': version, 'models': unique}


def test_connection(base_url, model, ping=False):
    """Check the machine, the model and its tool support; optionally ask it for one word to time a real answer."""
    listing = list_models(base_url)
    row = next((item for item in listing['models'] if item['name'] == model), None)
    if row is None:
        raise ValueError(f'{model} is not installed on {listing["base_url"]}.')
    usable = row['tools'] and row['completion'] and not row['embedding_only']
    result = {'base_url': listing['base_url'], 'version': listing['version'], 'model': model, 'tools': row['tools'],
              'ok': usable, 'seconds': None,
              'message': 'Connected.' if usable else 'Connected, but this model cannot be used for chat: the assistant needs a text model that can call tools.'}
    if ping and usable:
        started = time.perf_counter()
        answer = _request(listing['base_url'], '/api/chat', {'model': model, 'stream': False, 'think': False,
                                                              'messages': [{'role': 'user', 'content': 'Reply with the single word: ready'}],
                                                              'options': {'num_predict': 12, 'temperature': 0}}, timeout=PING_TIMEOUT)
        result['seconds'] = round(time.perf_counter() - started, 1)
        result['reply'] = (answer.get('message') or {}).get('content', '').strip()[:80]
        result['message'] = f'Connected. The model answered in {result["seconds"]} s (the first answer after a rest includes loading time).'
    return result


def load_saved(root):
    path = settings_path(root)
    try:
        value = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    return value if isinstance(value, dict) else None


def save(root, provider, model='', base_url='', include_source=True, api_key='', confirm_host=''):
    """Validate and store the choice. ``provider`` '' turns the model off (library tools only).

    Switching keeps what the other choice needs: the Ollama address (the help bot still uses Ollama) and a saved Claude key."""
    provider = str(provider or '').strip().lower()
    if provider not in PROVIDERS:
        raise ValueError('Choose Ollama, Claude or another model server, or turn the model off')
    before = load_saved(root) or {}
    value = {'provider': provider, 'model': '', 'base_url': before.get('base_url', '') if provider != 'ollama' else '',
             'include_source': bool(include_source)}
    key = str(api_key or '').strip()
    if provider != 'compatible' and key and (len(key) < 20 or any(character.isspace() for character in key)):
        raise ValueError('That does not look like an Anthropic API key. Copy it again from console.anthropic.com.')
    if before.get('source_budget'):   # the source budget (chat/source.py MT_CHAT_SOURCE_BUDGET) is kept when the model is changed
        value['source_budget'] = before['source_budget']
    value.update({name: before[name] for name in ADVANCED if name in before})   # how a message starts and the context size (CH-013)
    value.update({name: before[name] for name in before if name.startswith('compatible_')})   # kept when another choice is made, as the Claude key is
    claude_key = key if provider != 'compatible' else ''
    if claude_key or before.get('anthropic_api_key'):
        value['anthropic_api_key'] = claude_key or before['anthropic_api_key']
    if provider == 'compatible':
        from mtstudio.studio.chat import compatible
        value.pop('compatible_api_key', None)   # it belongs to the address it was given for
        value.update(compatible.to_save(root, before, model, base_url, key, confirm_host))
    if provider == 'ollama':
        value['model'] = str(model or '').strip()
        if not value['model']:
            raise ValueError('Choose a model')
        value['base_url'] = normalise_host(base_url or LOCAL_URL)
    elif provider == 'anthropic':
        value['model'] = str(model or '').strip()
        if value['model'] not in CLAUDE_MODELS:
            raise ValueError('Choose one of the Claude models')
        if not value.get('anthropic_api_key') and not os.environ.get('ANTHROPIC_API_KEY'):
            raise ValueError('Paste your Anthropic API key')
    path = settings_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(value, indent=1), encoding='utf-8')
    os.replace(temporary, path)
    return public(value)


def public(saved):
    """The saved choice as the browser may see it: never the key itself, only whether one is kept."""
    if saved is None:
        return None
    shown = {name: value for name, value in saved.items() if not name.endswith('api_key')}
    shown['has_api_key'] = bool(saved.get('anthropic_api_key'))
    shown['has_compatible_key'] = bool(saved.get('compatible_api_key'))
    return shown


def to_environment_names(saved):
    """The saved choice in the names ModelConfig reads. Ollama's OpenAI-compatible API lives under /v1."""
    provider = saved.get('provider', '')
    base = saved.get('base_url', '') if provider == 'ollama' else ''
    ours = provider == 'compatible'
    return {'MT_CHAT_PROVIDER': provider, 'MT_CHAT_MODEL': saved.get('model', ''),
            'MT_CHAT_BASE_URL': saved.get('compatible_url', '') if ours else (base.rstrip('/') + '/v1') if base else '',
            'MT_CHAT_API_KEY': saved.get('anthropic_api_key', '') if provider == 'anthropic' else saved.get('compatible_api_key', '') if ours else '',
            'MT_CHAT_TOOLS': '0' if ours and not saved.get('compatible_tools', True) else '1',
            'MT_CHAT_VISION': '1' if ours and saved.get('compatible_vision') else '',
            'MT_CHAT_INCLUDE_SOURCE': '1' if saved.get('include_source', True) else '0',
            **({'MT_CHAT_MODE': saved['start_mode']} if saved.get('start_mode') in START_MODES else {}),
            **({'MT_CHAT_ROUTER': saved['router']} if saved.get('start_mode') == 'router' and saved.get('router') else {}),
            **({'MT_CHAT_NUM_CTX': str(saved['num_ctx'])} if saved.get('num_ctx') else {})}


# Preferences > Assistant > Advanced (CH-013): how a message starts and the context size, once only in .env. A process environment setting
# still wins (ModelConfig.load). 'led': the model decides (the default); 'pipeline': the request is read first, always; 'router': a small
# decision model picks the route first.
START_MODES = ('led', 'pipeline', 'router')
ADVANCED = ('start_mode', 'router', 'num_ctx')
CONTEXT_RANGE = (2048, 1_048_576)


def save_advanced(root, start_mode='led', router='', num_ctx=0):
    """Store how a message starts and the context size beside the model choice. num_ctx 0: Ollama's own setting."""
    start_mode = str(start_mode or 'led').strip().lower()
    if start_mode not in START_MODES:
        raise ValueError('How a message starts is led, pipeline or router.')
    router = str(router or '').strip()
    if start_mode == 'router' and not re.fullmatch(r'[\w.:/-]{1,120}', router):
        raise ValueError('Name the local model that picks the route (for example qwen3.5:4b).')
    try:
        num_ctx = int(num_ctx or 0)
    except (TypeError, ValueError):
        raise ValueError('The context size is a whole number of tokens.') from None
    if num_ctx and not CONTEXT_RANGE[0] <= num_ctx <= CONTEXT_RANGE[1]:
        raise ValueError(f'The context size is 0 (Ollama decides) or {CONTEXT_RANGE[0]:,} to {CONTEXT_RANGE[1]:,} tokens.')
    value = load_saved(root) or {}
    value.update({'start_mode': start_mode, 'router': router if start_mode == 'router' else '', 'num_ctx': num_ctx})
    path = settings_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(value, indent=1), encoding='utf-8')
    os.replace(temporary, path)
    return public(value)


# ---- Claude (Anthropic), an optional add-on: pip install langchain-anthropic (setup installs it with the other extras) ----
# Unlike Ollama this sends the chat to Anthropic over the internet, so the page says so before it is saved.
CLAUDE_MODELS = {
    'claude-sonnet-5-5': 'Sonnet 5.5: fast and capable (recommended)',
    'claude-opus-5-5': 'Opus 5.5: most capable, slower and costs more',
    'claude-haiku-5-5': 'Haiku 5.5: fastest and cheapest',
    'claude-fable-5-2': 'Fable 5.2',
}


def claude_available():
    import importlib.util
    return importlib.util.find_spec('langchain_anthropic') is not None


def claude_options():
    return {'available': claude_available(), 'models': [{'name': name, 'label': label} for name, label in CLAUDE_MODELS.items()],
            'install': 'pip install langchain-anthropic   (or run setup.ps1 again)'}


def test_claude(root, model, api_key=''):
    """Ask Claude for one word with the typed key, or the saved one, and time it. The key never appears in a message."""
    if not claude_available():
        raise ValueError('The Claude add-on is not installed. Run: pip install langchain-anthropic (or setup.ps1 again).')
    if model not in CLAUDE_MODELS:
        raise ValueError('Choose one of the Claude models')
    key = str(api_key or '').strip() or (load_saved(root) or {}).get('anthropic_api_key') or os.environ.get('ANTHROPIC_API_KEY', '')
    if not key:
        raise ValueError('Paste your Anthropic API key')
    import anthropic
    from langchain_anthropic import ChatAnthropic
    started = time.perf_counter()
    try:
        answer = ChatAnthropic(model=model, api_key=key, max_tokens=16, timeout=60, max_retries=0).invoke('Reply with the single word: ready')
    except anthropic.AuthenticationError:
        raise ValueError('Anthropic refused the API key. Check it at console.anthropic.com.') from None
    except anthropic.PermissionDeniedError:
        raise ValueError(f'This key may not use {model}.') from None
    except anthropic.NotFoundError:
        raise ValueError(f'Anthropic does not know the model {model}.') from None
    except anthropic.RateLimitError:
        raise ValueError('Anthropic says the rate limit or credit is used up for this key.') from None
    except anthropic.APIConnectionError:
        raise ValueError('Could not reach api.anthropic.com. Check the internet connection or proxy.') from None
    except anthropic.APIStatusError as error:
        raise ValueError(f'Anthropic answered {error.status_code}.') from None
    seconds = round(time.perf_counter() - started, 1)
    reply = answer.content if isinstance(answer.content, str) else ''.join(part.get('text', '') for part in answer.content if isinstance(part, dict))
    return {'ok': True, 'model': model, 'tools': True, 'seconds': seconds, 'reply': reply.strip()[:80],
            'message': f'Connected. Claude answered in {seconds} s.'}
