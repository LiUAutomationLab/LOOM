"""What a long agent run needs besides its tools (docs/harness/CHAT_LIVE_BUILD_PLAN_2026-12-10.md, phase 3): the model's own to-do list,
squeezing a conversation that grows past the model's context, and the schemas of the helpers that build a piece on a copy of the draft.

    todo_write(items)        the whole list each time: [{text, status}], status pending | in_progress | done | dropped
    squeeze(messages, ...)   past SQUEEZE_AT of the context: older tool results become their short facts, then the middle of the
                             conversation becomes one note; the system message, the task, the to-do list and the newest turns stay whole
    agent_build_piece(task)  a helper builds one named piece on a copy of the draft and hands back its steps (design_agent._build_piece)
    agent_keep_piece(id)     the piece's steps replayed onto the run's own draft (design_agent._keep_piece)

Pure functions apart from what the design agent passes in, so they are tested without a model.
"""
from __future__ import annotations

import json
import re

STATUSES = ('pending', 'in_progress', 'done', 'dropped')
MAX_ITEMS = 30
SQUEEZE_AT = 0.7            # share of the model's context at which a run's conversation is squeezed
ANSWER_ROOM = 4096          # tokens kept free for the model's answer
KEEP_TAIL = 8               # newest messages always kept word for word
DEFAULT_CONTEXT = 32_768    # tokens assumed for a client that is not Ollama and does not say
OLLAMA_DEFAULT = 4096       # Ollama's own num_ctx when nothing sets one
IMAGE_TOKENS = 800          # a picture's rough share of the context
FACT_CHARS = 240            # an older tool result, squeezed

TODO = {'type': 'function', 'function': {'name': 'todo_write', 'description': (
    'Keep your own to-do list for this task: send the WHOLE list each time (it replaces the last one). Write it at the start of a task with '
    'several features, mark one item in_progress while you work on it and done when it is built and checked. Your list stays at the top of '
    'your context however long the run gets. Do not finish with items still pending or in_progress: do them, or mark them dropped with why.'),
    'parameters': {'type': 'object', 'properties': {'items': {'type': 'array', 'items': {'type': 'object', 'properties': {
        'text': {'type': 'string', 'description': 'One feature or check, in a few words'},
        'status': {'type': 'string', 'enum': list(STATUSES)}}, 'required': ['text', 'status']}}}, 'required': ['items']}}}
BUILD_PIECE = {'type': 'function', 'function': {'name': 'agent_build_piece', 'description': (
    'Hand one named piece of the work (a boss with its holes, a rib pattern, a pocket) to a helper that builds it on a COPY of your draft as '
    'it is now, with your tools, in a fresh context. You get back its steps and what it says; nothing reaches your draft until you call '
    'agent_keep_piece with the id. Use it for a self-contained piece, not for the whole task.'),
    'parameters': {'type': 'object', 'properties': {'task': {'type': 'string', 'description': 'The piece: what, where and its sizes, in one to three sentences'}},
                   'required': ['task']}}}
KEEP_PIECE = {'type': 'function', 'function': {'name': 'agent_keep_piece', 'description': (
    'Put a helper\'s piece (from agent_build_piece) into your draft: its steps are replayed on your draft as it is now. Steps that no longer '
    'apply are named; the rest are kept.'),
    'parameters': {'type': 'object', 'properties': {'id': {'type': 'string', 'description': 'The piece id agent_build_piece returned'}}, 'required': ['id']}}}
TODO_NAMES = {'todo_write', 'agent.todo', 'agent_todo'}
BUILD_NAMES = {'agent_build_piece', 'agent.build_piece'}
KEEP_NAMES = {'agent_keep_piece', 'agent.keep_piece'}
PIECE_SYSTEM = ('You are a helper building ONE piece of a part in LOOM, on a copy of the model. Build only the piece you are asked for, '
                'with the tools, onto the model as it is (its modules are listed below); check it with draft_measure or view_look; then '
                'reply in two or three sentences: what you built and its sizes. Do not rebuild or change what is already there.')


def clean_todos(items) -> list[dict]:
    """The list as the model sent it, cleaned: text and a known status for each, at most MAX_ITEMS. Raises ValueError for no list."""
    if isinstance(items, str):
        try:
            items = json.loads(items)
        except ValueError:
            raise ValueError('items is a list of {text, status}') from None
    if not isinstance(items, list):
        raise ValueError('items is a list of {text, status}')
    out = []
    for item in items[:MAX_ITEMS]:
        if isinstance(item, str):
            item = {'text': item, 'status': 'pending'}
        if not isinstance(item, dict):
            continue
        text = ' '.join(str(item.get('text') or item.get('content') or '').split())[:200]
        status = str(item.get('status') or 'pending').strip().lower().replace('-', '_').replace(' ', '_')
        status = {'completed': 'done', 'complete': 'done', 'doing': 'in_progress', 'todo': 'pending', 'cancelled': 'dropped'}.get(status, status)
        if text:
            out.append({'text': text, 'status': status if status in STATUSES else 'pending'})
    return out


def open_items(todos: list[dict]) -> list[dict]:
    return [item for item in todos or [] if item['status'] in ('pending', 'in_progress')]


def todo_text(todos: list[dict]) -> str:
    marks = {'pending': '[ ]', 'in_progress': '[>]', 'done': '[x]', 'dropped': '[-]'}
    return '\n'.join(f'{marks[item["status"]]} {item["text"]}' for item in todos or [])


def tokens(messages: list[dict]) -> int:
    """A rough size of the conversation in tokens: characters / 4, plus each picture."""
    size = 0
    for row in messages:
        size += len(str(row.get('content') or '')) // 4 + len(json.dumps(row.get('tool_calls') or [], default=str)) // 4
        size += IMAGE_TOKENS * len(row.get('images') or [])
    return size


def context_of(client) -> int:
    """The model's context in tokens. The client's own num_ctx when it sets one; else what Ollama says the loaded model runs with
    (/api/ps context_length, kept on the client once known); else OLLAMA_CONTEXT_LENGTH; else Ollama's own default, 4096. A client
    that is not Ollama and says nothing gets DEFAULT_CONTEXT."""
    for name in ('context', 'context_limit', 'num_ctx', 'loaded_context'):
        value = getattr(client, name, 0)
        if isinstance(value, int) and value > 0:
            return value
    url, model = str(getattr(client, 'url', '') or ''), str(getattr(client, 'model', '') or '')
    if not url.endswith('/api/chat') or not model:
        return DEFAULT_CONTEXT
    loaded = _loaded_context(url.removesuffix('/api/chat'), model)
    if loaded:
        try:
            client.loaded_context = loaded
        except AttributeError:
            pass
        return loaded
    import os
    try:
        return int(os.environ.get('OLLAMA_CONTEXT_LENGTH') or 0) or OLLAMA_DEFAULT
    except ValueError:
        return OLLAMA_DEFAULT


def _loaded_context(base: str, model: str) -> int:
    """The context Ollama loaded `model` with, or 0 (not loaded yet, or no answer)."""
    import urllib.request
    try:
        with urllib.request.urlopen(base + '/api/ps', timeout=2) as reply:
            rows = json.loads(reply.read().decode('utf-8')).get('models') or []
    except Exception:   # noqa: BLE001  (no answer: fall back)
        return 0
    for row in rows:
        if model in (row.get('name'), row.get('model')):
            return int(row.get('context_length') or 0)
    return 0


def _fact(row: dict) -> str:
    try:
        said = json.loads(row.get('content') or '{}')
    except ValueError:
        return str(row.get('content') or '')[:FACT_CHARS]
    if not isinstance(said, dict):
        return str(said)[:FACT_CHARS]
    from mtstudio.harness import run_activity
    return run_activity.short_result(bool(said.get('ok')), said.get('error') or '', said.get('data'))[:FACT_CHARS]


def _tail_start(messages: list[dict], keep: int) -> int:
    """Where the kept newest messages start: never on a tool result whose call would be cut off from it."""
    start = max(2, len(messages) - keep)
    while start > 2 and messages[start].get('role') == 'tool':
        start -= 1
    return start


def room_for(limit: int, beside: int = 0) -> int:
    """The tokens a conversation may take before it is squeezed: SQUEEZE_AT of the context, with ANSWER_ROOM left for the answer, less what goes
    beside it in every request (the tool list). Never under a quarter of the context, or a run with a long tool list would be squeezed every turn."""
    return int(max(min(SQUEEZE_AT * limit, limit - ANSWER_ROOM) - beside, 0.25 * limit) if beside else SQUEEZE_AT * limit)


def squeeze(messages: list[dict], limit: int, *, beside: int = 0, todos: list[dict] | None = None, outline: str = '') -> dict | None:
    """Squeeze `messages` in place when they pass room_for(limit, beside) tokens; `beside` is the tool list's share. Returns what was done ({'before', 'after', 'stage'}) or None.

    Stage 1: tool results older than the newest KEEP_TAIL messages become their short facts, and older pictures go. Stage 2 (still too big):
    the messages between the task and the newest turns become one note naming each call and its result in a line. The system message and
    the task (messages 0 and 1) stay whole; the to-do list and the draft's outline are put back after them."""
    before = tokens(messages)
    if len(messages) <= 2 + KEEP_TAIL or before <= room_for(limit, beside):
        return None
    start = _tail_start(messages, KEEP_TAIL)
    for row in messages[2:start]:
        if row.get('role') == 'tool' and not str(row.get('content') or '').startswith('(squeezed)'):
            row['content'] = '(squeezed) ' + _fact(row)
        if row.get('images'):
            row.pop('images')
        if row.get('role') == 'assistant' and len(str(row.get('content') or '')) > 400:
            row['content'] = str(row['content'])[:400] + ' ...'
    stage = 1
    if tokens(messages) > room_for(limit, beside) * 0.8:   # facts alone were not enough: fold the middle into one note
        lines, pending = [], {}
        for row in messages[2:start]:
            if row.get('role') == 'assistant':
                for call in row.get('tool_calls') or []:
                    function = call.get('function', {})
                    pending.setdefault(function.get('name', ''), []).append(json.dumps(function.get('arguments') or {}, default=str)[:120])
                if str(row.get('content') or '').strip():
                    lines.append('you said: ' + ' '.join(str(row['content']).split())[:200])
            elif row.get('role') == 'tool':
                name = row.get('tool_name') or ''
                arguments = (pending.get(name) or ['']).pop(0) if pending.get(name) else ''
                lines.append(f'{name}({arguments}) -> {str(row.get("content") or "").removeprefix("(squeezed) ")[:FACT_CHARS]}')
            elif row.get('role') == 'user' and str(row.get('content') or '').strip() and not str(row['content']).startswith('Squeezed'):
                lines.append('told: ' + ' '.join(str(row['content']).split())[:200])
        note = {'role': 'user', 'content': 'Squeezed: the earlier part of this run, one line per step (what you called and what it returned):\n'
                                           + '\n'.join(lines[-120:])}
        messages[2:start] = [note]
        stage = 2
    keep = [row for row in messages if not str(row.get('content') or '').startswith(('Your to-do list', 'The draft now'))]
    extra = []
    if todos:
        extra.append({'role': 'user', 'content': 'Your to-do list (yours to keep with todo_write):\n' + todo_text(todos)})
    if outline:
        extra.append({'role': 'user', 'content': 'The draft now:\n' + outline})
    messages[:] = keep[:2] + extra + keep[2:]
    return {'before': before, 'after': tokens(messages), 'stage': stage}


def outline(source: str, limit: int = 60) -> str:
    """The draft's modules in a few lines: `module Class name;` for each (what a squeezed run must not lose)."""
    rows = re.findall(r'^\s*module\s+([\w.]+)\s+(\w+)', source or '', flags=re.M)
    shown = [f'{name}: {cls}' for cls, name in rows[:limit]]
    return '\n'.join(shown) + (f'\n... and {len(rows) - limit} more' if len(rows) > limit else '')
