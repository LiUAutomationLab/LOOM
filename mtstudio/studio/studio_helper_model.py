"""The model the corner helper answers with: a small one, chosen for speed, separate from the Chat panel's model.

The Chat panel works on the open model and may use a big model. The helper answers short questions about LOOM and the MT language, from
passages and library facts it has already found, so a small model is enough and a big one is slow for no gain. Preferences > Assistant >
Helper model names one. Empty means automatic: the smallest model installed in Ollama that can use tools. If there is none, the Chat
model is used, and if there is none of those the helper answers from the search alone, as it always could.

Only Ollama on this computer or the address the Chat model already uses is asked; nothing is downloaded or installed from here.
"""
from __future__ import annotations

import json
import os
import time
import urllib.request
from pathlib import Path

DEFAULT_URL = 'http://127.0.0.1:11434'
MIN_BYTES = 1_000_000_000   # below about 1 GB a model cannot follow "answer only from these passages"
_CACHE: dict = {}


def _base_url(root) -> str:
    try:
        from mtstudio.studio.chat.service import ModelConfig
        config = ModelConfig.load(root)
        if config.provider == 'ollama' and config.base_url:
            return config.base_url.rstrip('/').removesuffix('/v1')
        if config.provider in ('anthropic', 'compatible'):   # the chat uses Claude or another server; the help bot stays on the Ollama machine chosen before
            from mtstudio.studio.chat.model import load_saved
            saved = (load_saved(root) or {}).get('base_url', '')
            if saved:
                return saved.rstrip('/').removesuffix('/v1')
    except Exception:   # an unreadable chat config is no reason to lose the helper
        pass
    return DEFAULT_URL


def installed(base_url: str, seconds: float = 4.0) -> list[dict]:
    """The models Ollama has, with size and capabilities; empty when it does not answer. Remembered for a minute."""
    now = time.monotonic()
    hit = _CACHE.get(base_url)
    if hit and now - hit[0] < (60 if hit[1] else 10):   # a list is remembered for a minute, a failure for ten seconds
        return hit[1]
    try:
        with urllib.request.urlopen(base_url + '/api/tags', timeout=seconds) as response:
            rows = json.loads(response.read().decode('utf-8')).get('models', [])
    except Exception:   # Ollama is optional
        rows = []
    out = [{'name': row.get('name') or row.get('model') or '', 'size': int(row.get('size') or 0), 'capabilities': row.get('capabilities') or []} for row in rows]
    _CACHE[base_url] = (now, out)
    return out


def smallest(models: list[dict]) -> str | None:
    """The smallest installed model that writes text and can use tools: a plain text model before a vision one, and one that answers at once
    before one that thinks first. Embedding, OCR and decision models are never chosen, and nothing under MIN_BYTES."""
    skip = ('embed', 'ocr', 'clef', 'llamacpp:')   # llamacpp:<hash> entries are unnamed copies of other models
    fit = [row for row in models if row['name'] and not any(word in row['name'].lower() for word in skip) and row['size'] >= MIN_BYTES
           and 'tools' in row['capabilities'] and 'completion' in row['capabilities']]
    if not fit:
        return None
    small = [row for row in fit if row['size'] <= HELPER_SMALL_BYTES] or fit   # size first: a 30B coder that answers at once is not the small model (2026-12-09)
    return min(small, key=lambda row: ('thinking' in row['capabilities'], 'vision' in row['capabilities'], row['size']))['name']


HELPER_SMALL_BYTES = 8_000_000_000   # the helper's model is a small one: look among models up to about 8 GB before any bigger one


def env_model(name: str) -> str:
    """A default model named in the environment or cadagent/.env (MT_AGENT_MODEL, MT_HELPER_MODEL): used when the person chose none in the app."""
    value = os.environ.get(name, '').strip()
    if not value:
        try:
            for line in (Path(__file__).resolve().parents[2] / '.env').read_text(encoding='utf-8').splitlines():
                key, _, rest = line.partition('=')
                if key.strip() == name and not line.lstrip().startswith('#'):
                    value = rest.strip().strip('"').strip("'")
        except OSError:
            pass
    return value[:80]


AGENT_MIN_BYTES = 12_000_000_000   # a model that works a design through tools is a big one: below about 12 GB (8B and under) it loses the thread on real tasks


def largest(models: list[dict]) -> str | None:
    """The largest installed model that writes text and can use tools, at least AGENT_MIN_BYTES: the one to work a model through the agentic workspace."""
    skip = ('embed', 'ocr', 'clef', 'llamacpp:')   # llamacpp:<hash> entries are unnamed copies of other models
    fit = [row for row in models if row['name'] and not any(word in row['name'].lower() for word in skip) and row['size'] >= AGENT_MIN_BYTES
           and 'tools' in row['capabilities'] and 'completion' in row['capabilities']]
    return max(fit, key=lambda row: row['size'])['name'] if fit else None


def escalation_ladder(root, chosen: dict | None, steps: int = 2) -> list[dict]:
    """Bigger models to hand a stuck run to: installed on the same Ollama, able to use tools, at least a fifth larger than the one that worked, smallest first."""
    if not chosen:
        return []
    skip = ('embed', 'ocr', 'clef', 'llamacpp:')   # llamacpp:<hash> entries are unnamed copies of other models
    models = installed(chosen['base_url'])
    size = next((row['size'] for row in models if row['name'] == chosen['model']), 0)
    if not size:   # a model that is not listed has no known size to climb from: no ladder rather than a guess
        return []
    bigger = sorted((row for row in models if row['name'] != chosen['model'] and not any(word in row['name'].lower() for word in skip) and row['size'] > size * 1.2 and row['size'] >= AGENT_MIN_BYTES
                     and 'tools' in row['capabilities'] and 'completion' in row['capabilities']), key=lambda row: row['size'])
    unique, seen = [], set()
    for row in bigger:
        if row['size'] not in seen and row['name'] not in seen:   # the same weights under two names, or one name listed twice, are not a step up
            seen.update({row['size'], row['name']})
            unique.append({'provider': 'ollama', 'base_url': chosen['base_url'], 'model': row['name'], 'auto': True, 'source': 'bigger installed'})
    return unique[:steps]


def is_cloud(name: str) -> bool:
    """An Ollama cloud model (kimi-k3:cloud, gpt-oss:120b-cloud): it runs on ollama.com, reached through the Ollama on this computer, which is
    the one signed in. Its name is listed there only after it was pulled, so it is not looked up on the Chat model's Ollama."""
    name = str(name or '').strip().lower()
    return name.endswith(':cloud') or name.endswith('-cloud')


def resolve_reader(root, preferred: str = '', agent_preferred: str = '') -> dict | None:
    """The model that reads a drawing into a part spec: a named one (a cloud model goes to this computer's Ollama); else the agent model if it
    can see images; else the largest installed model that can, on the Chat model's Ollama or this computer's."""
    name = str(preferred or '').strip()[:80]
    if name:
        if is_cloud(name):
            return {'provider': 'ollama', 'base_url': DEFAULT_URL, 'model': name, 'auto': False, 'source': 'preferences (cloud)', 'cloud': True}
        chosen = resolve_agent(root, name)
        return {**chosen, 'source': 'preferences'} if chosen else None
    agent = resolve_agent(root, agent_preferred)
    if agent:
        if is_cloud(agent['model']) or any(row['name'] == agent['model'] and 'vision' in row['capabilities'] for row in installed(agent['base_url'])):
            return {**agent, 'source': 'agent model', **({'cloud': True} if is_cloud(agent['model']) else {})}
    base = _base_url(root)
    for url in [base] + ([DEFAULT_URL] if base != DEFAULT_URL else []):
        skip = ('embed', 'ocr', 'clef', 'llamacpp:')
        seeing = [row for row in installed(url) if row['name'] and not any(word in row['name'].lower() for word in skip) and 'vision' in row['capabilities']
                  and 'completion' in row['capabilities'] and row['size'] >= AGENT_MIN_BYTES]
        if seeing:
            return {'provider': 'ollama', 'base_url': url, 'model': max(seeing, key=lambda row: row['size'])['name'], 'auto': True, 'source': 'largest installed that can see'}
    return agent


def resolve_agent(root, preferred: str = '') -> dict | None:
    """The model an agent run works with: a named one (Preferences > Assistant > Agent model); else the Chat model, so the Chat and the
    builds it starts share one loaded model (user, 2026-12-11: two large models did not fit the GPUs together and Ollama hung loading the
    second); else the computer's MT_AGENT_MODEL (.env); else the largest suitable model installed. The best-measured model is no longer
    picked by itself: Agentic > Agents still shows the scores.

    The helper bot and the design agent are different jobs. The bot answers a short question from passages it was given, so it wants a small, quick
    model (resolve). An agent edits a model over many tool calls and has to keep requirements, guards and results in mind, so it wants a large one."""
    base = _base_url(root)
    bases = [base] + ([DEFAULT_URL] if base != DEFAULT_URL else [])
    name = str(preferred or '').strip()[:80]
    if name and is_cloud(name):   # a cloud model is reached through this computer's Ollama, the one signed in to ollama.com
        return {'provider': 'ollama', 'base_url': DEFAULT_URL, 'model': name, 'auto': False, 'source': 'preferences (cloud)', 'cloud': True}
    if name:
        for url in bases:
            if any(row['name'] == name for row in installed(url)):
                return {'provider': 'ollama', 'base_url': url, 'model': name, 'auto': False, 'source': 'preferences'}
        return {'provider': 'ollama', 'base_url': base, 'model': name, 'auto': False, 'source': 'preferences'}
    try:
        from mtstudio.studio.chat.service import ModelConfig
        config = ModelConfig.load(root)
        if not config.problem() and config.model and config.provider == 'ollama':
            return {'provider': 'ollama', 'base_url': config.base_url or base, 'model': config.model, 'auto': False, 'source': 'chat model'}
    except Exception:
        pass
    default = env_model('MT_AGENT_MODEL')   # the computer's default agent model (.env), when installed
    for url in bases if default else []:
        if any(row['name'] == default for row in installed(url)):
            return {'provider': 'ollama', 'base_url': url, 'model': default, 'auto': False, 'source': 'MT_AGENT_MODEL in .env'}
    for url in bases:
        chosen = largest(installed(url))
        if chosen:
            return {'provider': 'ollama', 'base_url': url, 'model': chosen, 'auto': True, 'source': 'largest installed'}
    return None


def resolve(root, preferred: str = '') -> dict | None:
    """{'provider': 'ollama', 'base_url', 'model', 'auto'} for the helper, or None when no model can be found.

    A named model is used on the Chat model's Ollama (or this computer's). Automatic looks for the smallest suitable model there first and then on this
    computer, and only then falls back to the Chat model itself."""
    base = _base_url(root)
    bases = [base] + ([DEFAULT_URL] if base != DEFAULT_URL else [])
    name = str(preferred or '').strip()[:80]
    if name:
        for url in bases:
            if any(row['name'] == name for row in installed(url)):
                return {'provider': 'ollama', 'base_url': url, 'model': name, 'auto': False}
        return {'provider': 'ollama', 'base_url': base, 'model': name, 'auto': False}   # not listed (or Ollama did not answer): try it anyway, the caller falls back
    default = env_model('MT_HELPER_MODEL')   # the computer's default helper model (.env), when installed
    for url in bases if default else []:
        if any(row['name'] == default for row in installed(url)):
            return {'provider': 'ollama', 'base_url': url, 'model': default, 'auto': False, 'source': 'MT_HELPER_MODEL in .env'}
    for url in bases:
        chosen = smallest(installed(url))
        if chosen:
            return {'provider': 'ollama', 'base_url': url, 'model': chosen, 'auto': True}
    try:
        from mtstudio.studio.chat.service import ModelConfig
        config = ModelConfig.load(root)
        if not config.problem() and config.model and config.provider == 'ollama':
            return {'provider': 'ollama', 'base_url': base, 'model': config.model, 'auto': True}
    except Exception:
        pass
    return None
