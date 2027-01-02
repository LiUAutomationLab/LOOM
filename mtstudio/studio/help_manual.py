"""The whole LOOM manual as one text, for the helper's "model with the manual" mode (Preferences > Assistant > Helper answers).

The normal helper looks facts up and lets a small model pick among them (help_agent.py). This mode is the other design: the model is given everything the
app knows about itself at once (every ribbon button with its place and key, every setting, every library class, the FAQ, the tutorials and the MT grammar)
and answers from that. It needs a model with a long context (MiMo 256K, llama3.2 128K); the text is the same for every question, so Ollama keeps it
processed between questions and only the question is new. Built from the same sources as the helper's lookups, so the two modes know the same things.
"""
from __future__ import annotations

import re
from functools import lru_cache

INSIDES = ('architecture and MT', 'The system in one picture', 'in-memory representations', 'Python files', 'Open and inspect a class', 'Edit, preview, and save', 'Reuse or extract a class',
           'Nodes, source and indexing', 'Boundaries worth remembering', 'workspace orchestration', 'parsing, compilation, and generation', 'recipes, evaluation, and reuse',
           'The older geometry model', 'What the editor gets back', 'Added in work package', 'Compatibility forms')      # parts of the MT guide for who works on the app, not in it
KINDS = ('ribbon', 'setting', 'behaviour', 'class')   # what a person can use (help_agent.FOR_PEOPLE); 'command'/'tool' rows are the agents' layer
HEAD = ('You are the helper inside LOOM, a parametric CAD application where every feature is a line of MT code. Below is the complete LOOM '
        'manual. Answer only from it. Name the real button and where it is (workspace > tab > group > button, and its key). If the manual does not '
        'cover the question, say you do not know; never invent menus, dialogs or fields. Questions about anything other than LOOM: say it is outside '
        'what you can help with. Keep answers short: a sentence or a few steps.')


def _line(row: dict) -> str:
    from mtstudio.studio import feature_registry
    detail = row.get('detail') if isinstance(row.get('detail'), dict) else {}
    where = feature_registry.where(row)
    if row.get('kind') in ('ribbon', 'setting'):      # "... > Draw / Circle > 2-point circle": the button's name stands in front already
        where = where.removesuffix(f" > {row['name']}")
    keys = f" (key {row['keys']})" if row.get('keys') else ''
    use = (detail.get('use_when') or '').strip()
    summary = re.sub(r'\s+', ' ', str(row.get('summary') or '')).strip()
    if row.get('kind') == 'class':   # 700 classes: the name and what it is is enough to point at one (the class reference has the rest)
        return f"- {row['name']}: {summary[:60]}"
    if len(summary) > 190:      # a setting's whole story: its first part is enough, and the manual must fit a 128K model
        summary = summary[:190].rsplit(' ', 1)[0] + ' ...'
    return f"- {row['name']}{keys}: {where}. {summary}" + (f' Use when: {use}' if use and len(summary) < 60 else '')   # (to fit ~80K tokens)


@lru_cache(maxsize=1)
def text() -> str:
    """The manual: a short instruction, then each section. Cached for the life of the server (the registry refreshes itself only at start)."""
    from mtstudio.studio import feature_registry, studio_help
    rows = [row for row in feature_registry.load()['features'] if row.get('kind') in KINDS and (row.get('status') or 'built') == 'built']
    parts = [HEAD]
    for kind, title in (('ribbon', 'Ribbon buttons (name (key): workspace > tab > group it is in. what it does)'), ('setting', 'Preferences'), ('behaviour', 'How the app behaves'),
                        ('class', 'MT library classes (usable in MT code)')):
        lines = sorted({_line(row) for row in rows if row['kind'] == kind})
        parts.append(f'\n## {title}\n' + '\n'.join(lines))
    faq, guides = [], []
    for title, body, source in studio_help._static_corpus():
        if source.startswith('FAQ'):
            faq.append(f'Q: {title}\nA: {body}')
        elif source.startswith(('MT guide', 'MT grammar', 'Sketch language')) and any(words in title for words in INSIDES):
            continue
        elif source.startswith(('MT grammar', 'MT guide', 'Sketch language')):   # (the tutorials' steps repeat the buttons and the FAQ: left out to fit)
            guides.append(f'### {title} ({source})\n{body[:900]}')
    parts.append('\n## Frequently asked questions\n' + '\n\n'.join(faq))
    parts.append('\n## The MT language\n' + '\n\n'.join(guides))
    return '\n'.join(parts)


def tokens() -> int:
    """About how many tokens the manual is (four characters a token)."""
    return len(text()) // 4


MODES = ('bare', 'manual', 'graph')   # 'graph': help_graph.py walks the app's knowledge graph   # Preferences > Assistant > Helper answers: 'app' (the normal helper) never comes here
BARE = 'You are the help assistant inside LOOM, a parametric CAD application. Answer the user\'s question briefly.'


def context_for(mode: str) -> int:
    """num_ctx for a mode: the manual and room for the talk, in steps of 8K (Ollama reserves the whole context up front, so no more than needed)."""
    if mode != 'manual':
        return 4096
    need = int(tokens() * 1.2) + 4096   # (four characters a token undercounts code and names a little)
    return min(262144, -(-need // 8192) * 8192)


def answer(question: str, helper: dict | None, mode: str, history: list | None = None, seconds: float = 300.0) -> dict:
    """The model's own answer, with nothing looked up: 'bare' (one line saying where it is) or 'manual' (the whole manual above). For comparing designs:
    the reply says which it was, and carries no sources, buttons or confidence of the app's own. The first 'manual' question takes long (the model reads
    the manual once); later ones reuse it while the model stays loaded."""
    import json
    import time
    import urllib.request
    if not helper:
        return {'mood': 'confused', 'kind': 'gap', 'answer': 'No helper model is available (Preferences > Assistant > Helper model, and is Ollama running?).',
                'sources': [], 'confidence': 'none', 'mode': mode}
    messages = [{'role': 'system', 'content': text() if mode == 'manual' else BARE}]
    for turn in (history or [])[-3:]:
        if isinstance(turn, dict) and turn.get('question') and turn.get('answer'):
            messages += [{'role': 'user', 'content': str(turn['question'])[:600]}, {'role': 'assistant', 'content': str(turn['answer'])[:1200]}]
    messages.append({'role': 'user', 'content': question})
    body = {'model': helper['model'], 'stream': False, 'think': False, 'keep_alive': '30m', 'messages': messages,
            'options': {'temperature': 0.2, 'num_predict': 400, 'num_ctx': context_for(mode)}}
    started = time.monotonic()
    try:
        request = urllib.request.Request(helper['base_url'].rstrip('/').removesuffix('/v1') + '/api/chat', data=json.dumps(body).encode('utf-8'),
                                         headers={'Content-Type': 'application/json'}, method='POST')
        with urllib.request.urlopen(request, timeout=seconds) as response:
            reply = json.loads(response.read().decode('utf-8'))
    except Exception as failure:
        return {'mood': 'confused', 'kind': 'failed', 'answer': f'The model did not answer: {failure}', 'sources': [], 'confidence': 'none', 'mode': mode,
                'model': helper['model']}
    content = ((reply.get('message') or {}).get('content') or '').strip()
    content = re.sub(r'<think>.*?</think>', '', content, flags=re.S).strip()   # (a thinking model that thinks anyway)
    return {'mood': 'happy', 'kind': 'answer', 'title': '', 'answer': content or '(no answer)', 'sources': [], 'confidence': 'unchecked', 'mode': mode,
            'model': helper['model'], 'by_model_only': True, 'seconds': round(time.monotonic() - started, 1), 'prompt_tokens': reply.get('prompt_eval_count')}


def _ollama_root(root) -> str:
    from mtstudio.studio import studio_helper_model
    return studio_helper_model._base_url(root).rstrip('/').removesuffix('/v1')


def models(root) -> dict:
    """The Ollama models the helper can try (Preferences > Assistant > Helper answers), with size and whether each is loaded now; embedding models left out."""
    import json
    import urllib.request
    base = _ollama_root(root)
    try:
        with urllib.request.urlopen(base + '/api/tags', timeout=5) as response:
            tags = json.loads(response.read().decode('utf-8')).get('models') or []
        with urllib.request.urlopen(base + '/api/ps', timeout=5) as response:
            loaded = {row.get('name') for row in json.loads(response.read().decode('utf-8')).get('models') or []}
    except Exception as failure:
        return {'models': [], 'error': f'Ollama did not answer at {base}: {failure}'}
    rows = [{'name': row['name'], 'gb': round((row.get('size') or 0) / 1e9, 1), 'loaded': row['name'] in loaded} for row in tags
            if 'embed' not in row['name'] and 'bert' not in str((row.get('details') or {}).get('family') or '')]
    from mtstudio.studio import studio_help
    automatic = studio_help.helper_model(root, '')   # what "automatic" means here, for the helper's "runs on" chip
    return {'models': sorted(rows, key=lambda row: row['gb']), 'helper': automatic['model'] if automatic else ''}


def switch(root, model: str, previous: str) -> dict:
    """The helper's model was changed from `previous` to `model`: unload `previous` from the GPU, unless it is the Chat model or the normal helper model
    (something else is using it), so trying models one after another does not pile them up."""
    import json
    import urllib.request
    keep = set()
    try:
        from mtstudio.studio.chat.service import ModelConfig
        keep.add(ModelConfig.load(root).model)
    except Exception:
        pass
    from mtstudio.studio import studio_help
    normal = studio_help.helper_model(root, '')
    if normal:
        keep.add(normal['model'])
    previous = str(previous or '').strip()
    if not previous or previous == model or previous in keep:
        return {'unloaded': '', 'kept': previous if previous in keep else ''}
    try:
        request = urllib.request.Request(_ollama_root(root) + '/api/generate', data=json.dumps({'model': previous, 'keep_alive': 0}).encode('utf-8'),
                                         headers={'Content-Type': 'application/json'}, method='POST')
        urllib.request.urlopen(request, timeout=20).read()
    except Exception as failure:
        return {'unloaded': '', 'error': str(failure)}
    return {'unloaded': previous}
