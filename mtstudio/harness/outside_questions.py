"""Questions of an agent outside the Studio (OpenCode's own app, Claude Code) put to the person in the Studio window.

In the Chat a build stops and waits for the answer on its card. An outside agent has no card, so its product plans were agreed by nobody. Here the
question stands in the Studio window (ui/src/OutsideQuestions.jsx). The agent's call waits HOLD seconds, then is told to ask again: an MCP client gives up
on a call that takes a minute, and a person takes longer. Nobody at the window, or no answer in WAIT: None, and the agent goes on and says so, as before."""
from __future__ import annotations

import hashlib
import json
import threading
import time
from datetime import datetime, timedelta, timezone

from mtstudio.harness.tools import ToolContext, ToolError

HOLD = 40.0        # one call waits this long
WAIT = 600.0       # a question stands this long
SEEN = 30.0        # a window that asked for the list this lately is open (it asks every 4 s)
_ROWS: dict = {}   # id -> the question
_LOOKED: dict = {}      # library root -> when a window last asked
_TURN = threading.Condition()


def _root(root) -> str:
    return str(root)


def watched(root) -> bool:
    return time.monotonic() - _LOOKED.get(_root(root), -1e9) < SEEN


def listing(root) -> list[dict]:
    """The open questions, for the Studio window. Asking is what tells that a window is open."""
    with _TURN:
        _LOOKED[_root(root)] = now = time.monotonic()
        for key in [key for key, row in _ROWS.items() if now > row['end'] + 60]:      # an agent that went away never came back for it
            _ROWS.pop(key)
        return [row['shown'] for row in _ROWS.values() if row['root'] == _root(root) and row['answer'] is None and now < row['end']]


def answer(root, identifier: str, text: str) -> dict:
    """The person's answer. Only the Studio window calls this."""
    said = ' '.join(str(text or '').split())[:2000]
    with _TURN:
        row = _ROWS.get(str(identifier or ''))
        if row is None or row['root'] != _root(root):
            raise ValueError('That question is no longer open: the agent went on, or closed.')
        if not said:
            raise ValueError('The answer is empty.')
        row['answer'] = said
        _TURN.notify_all()
    return {'answered': True}


def ask(context: ToolContext, rows: list[dict], product: dict | None = None, again: str = 'Make the same call again: it waits for the answer.') -> str | None:
    """The person's answer, or None when nobody is there to give one. Raises ToolError while the person is still thinking."""
    state, root = context.state, _root(context.root)
    home = state.get('product_home') or state.get('draft')
    source_path = getattr(home, 'source_path', '')
    questions = [{'text': ' '.join(str(row['text']).split())[:400], 'options': [str(option)[:160] for option in row.get('options') or []][:4]} for row in rows[:3]]
    key = hashlib.sha1(json.dumps([id(state), source_path, questions]).encode()).hexdigest()[:16]
    with _TURN:
        row = _ROWS.get(key)
        if row is None:
            if not watched(root):
                return None
            until = datetime.now(timezone.utc) + timedelta(seconds=WAIT)
            row = _ROWS[key] = {'root': root, 'state': id(state), 'answer': None, 'end': time.monotonic() + WAIT, 'shown': {
                'id': key, 'agent': state.get('client_name') or 'An outside agent', 'path': source_path, 'project': source_path.split('/')[1] if source_path.count('/') > 1 else '',
                'questions': questions, 'at': datetime.now(timezone.utc).isoformat(timespec='seconds'), 'until': until.isoformat(timespec='seconds'), **({'product': product} if product else {})}}
        end = min(time.monotonic() + HOLD, row['end'])
        while row['answer'] is None and time.monotonic() < end and not (context.stop is not None and context.stop()):
            _TURN.wait(min(1.0, max(end - time.monotonic(), 0.01)))
        if row['answer'] is not None or time.monotonic() >= row['end']:
            _ROWS.pop(key, None)
            return row['answer']
    raise ToolError('The person has not answered yet. The question is on their screen in LOOM.', steer=True,
                    hint=f'{again} Change nothing meanwhile. If this is said three times, tell the person in your own chat that LOOM is waiting for their answer, and ask again.')


def drop(state: dict) -> None:
    """A session ended: nobody is left to hear the answer."""
    with _TURN:
        for key in [key for key, row in _ROWS.items() if row.get('state') == id(state)]:
            _ROWS.pop(key)
