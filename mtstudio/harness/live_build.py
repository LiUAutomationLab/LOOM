"""Live build (/live in the Chat, docs/harness/CHAT_LIVE_BUILD_PLAN_2026-12-10.md phase 1): a design-agent run on the open file's own
unsaved draft, as the browser holds it, with every edit sent back as it is made. The browser puts each step in the draft at once, so
the part, the tree and the code update while the agent works; the whole build is one Undo. There is no proposal: the run's checks
still run at the end and say what passed or broke, and saving stays the person's.

    start(root, project, source_path, source, task, model='')   -> {'id', 'status', 'job'}
    status(root, project, run_id, after=0)                     -> the run's state and the steps after `after`
    Stop is the runs' own cancel (/api/harness/runs/cancel): the model turn in progress is cut and what was built stays.

The steps are held in this process only (a restart ends the run anyway: jobs do not survive it).
"""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

STEPS_KEPT = 400        # steps held per run; a step is the whole file after one edit
RUNS_KEPT = 8           # live runs remembered (the newest)
_LIVE: dict = {}
_LOCK = threading.Lock()


def _remember(run_id: str) -> dict:
    with _LOCK:
        held = _LIVE.setdefault(run_id, {'steps': [], 'lost': 0})
        while len(_LIVE) > RUNS_KEPT:
            _LIVE.pop(next(iter(_LIVE)))
        return held


def _on_step(run_id: str):
    def add(step: dict) -> None:
        held = _remember(run_id)
        with _LOCK:
            held['steps'].append({'index': len(held['steps']) + held['lost'] + 1, **step})
            if len(held['steps']) > STEPS_KEPT:   # the oldest go; the browser has had them already
                held['steps'].pop(0)
                held['lost'] += 1
    return add


def _scripted(path: str):
    """MT_LIVE_SCRIPT on a test server: each model turn is the next message of the file (a tool call or the last words), after
    MT_LIVE_SCRIPT_DELAY seconds, so the browser can be watched following the steps without a model."""
    turns = json.loads(Path(path).read_text(encoding='utf-8'))

    class Scripted:
        model = 'scripted'

        def chat(self, messages, schemas):
            time.sleep(float(os.environ.get('MT_LIVE_SCRIPT_DELAY', '1.5')))
            return dict(turns.pop(0)) if turns else {'role': 'assistant', 'content': 'Done.'}
    return Scripted()


def start(root, project: str, source_path: str, source: str, task: str, model: str = '', *, client=None, manager=None, budget: dict | None = None,
          conversation: str = '', goal: str = '', images: list | None = None,
          attachments: list | None = None, reader_model: str = '', reader=None,
          agent: str = '', agent_session: str = '', studio_url: str = '', recent: dict | None = None, think: str = '') -> dict:
    """Start a live build on `source` (the browser's draft of `source_path`). `client` is for tests; otherwise the agent model is used.
    `images` are pictures sent with the message (data URLs: a drawing, a sketch, a photo): kept in the project's harness/attachments and
    shown to the agent with its task, as a design-agent run's attachments are (2026-12-11: /live dropped them). `attachments` are pictures
    the Chat saved there already. `reader_model` is the person's Drawing reader (Preferences): it reads the drawing into the spec, and the
    agent model builds from it. With `agent` 'opencode' the person's message goes to OpenCode instead, with its own model `model` and Studio's
    tools at `studio_url` (opencode_agent.py); `agent_session` takes up the conversation its last answer named, and `think`
    ('low', 'medium', 'high' or '') is how much it thinks first."""
    from mtstudio.harness import design_agent, feedback_tools, model_answerer
    from mtstudio.studio import studio_harness
    if not isinstance(task, str) or not task.strip():
        raise ValueError('Say what to build or change: /live a block 40 x 20 x 10 mm with a 6 mm hole through it')
    if not isinstance(source, str):
        raise ValueError('The draft to build on was not sent')
    if client is None and os.environ.get('MT_LIVE_SCRIPT'):   # a test server: scripted model turns (a JSON list), no model or GPU
        client = _scripted(os.environ['MT_LIVE_SCRIPT'])
    make = None
    if agent == 'opencode':
        client, make, task = _opencode(root, model, task.strip(), agent_session, studio_url, reader_model if images or attachments else None, reader, recent, think)
        reader = None   # it reads the drawing after the build, to check it (opencode_agent._against_drawing)
    if client is None:
        status = studio_harness.agent_status(root, model)
        if not status['ready']:
            raise ValueError(status['note'])
        if (images or attachments) and reader is None:
            found = studio_harness.reader_status(Path(root), reader_model or '', model or '')
            if found['ready']:
                reader = model_answerer.OllamaClient(found['endpoint'], found['model'], timeout=900, context=32768)
        client, model = model_answerer.OllamaClient(status['endpoint'], status['model']), status['model']
    attachments = [*(attachments if isinstance(attachments, list) else []), *save_images(root, project, images)]
    hold = {'add': None, 'early': []}   # the run's id is known only once it is created: a step made before that waits here
    gate = threading.Lock()

    def on_step(step: dict) -> None:
        with gate:
            if hold['add'] is None:
                hold['early'].append(step)
                return
        hold['add'](step)
    run = design_agent.start(root, project, source_path=source_path, task=task.strip(), client=client, model=model or getattr(client, 'model', ''),
                             budget=budget, manager=manager, live_source=source, on_step=on_step,
                             conversation=conversation if isinstance(conversation, str) else '', goal=goal if isinstance(goal, str) else '',
                             attachments=attachments or None, reader=reader, make=make, report=feedback_tools.recent(recent), show_thinking=True)   # the person watches it work
    add = _on_step(run['id'])
    with gate:
        for step in hold['early']:
            add(step)
        hold['add'] = add
    return {key: run.get(key) for key in ('id', 'status', 'job')}


MAX_SAY = 20000   # characters of a message to OpenCode


def _opencode(root, model: str, say: str, earlier: str, studio_url: str, reader_model: str | None, reader, recent=None, think=''):
    """(client, what makes the run's agent, the run's task) for a message to OpenCode. `reader_model` is None when no picture came with it."""
    from mtstudio.harness import feedback_tools, model_answerer, opencode_acp, opencode_agent, runs
    from mtstudio.studio import studio_harness
    problem = opencode_acp.refusal(root, model)
    if problem:
        raise ValueError(problem)
    if not studio_url:
        raise ValueError(f'{opencode_acp.agent_name(model)} can be used only from a running Studio.')
    if reader is None and reader_model is not None:
        found = studio_harness.reader_status(Path(root), reader_model, '')
        if found['ready']:
            reader = model_answerer.OllamaClient(found['endpoint'], found['model'], timeout=900, context=32768)
    make = opencode_agent.maker(studio_url=studio_url, say=say[:MAX_SAY], earlier=earlier, reader=reader, recent=feedback_tools.recent(recent), think=str(think or ''))
    return opencode_agent.Client(model), make, ' '.join(say.split())[:runs.MAX_TASK]   # the record keeps the start of a long message; OpenCode gets it all


IMAGE_SUFFIX = {'image/png': '.png', 'image/jpeg': '.jpg', 'image/jpg': '.jpg', 'image/webp': '.webp'}


def save_images(root, project: str, images) -> list[str]:
    """The message's pictures saved in the project (harness/attachments/live-picture*.png), as paths relative to it."""
    from mtstudio.harness import runs
    from mtstudio.studio import studio_harness
    if not images:
        return []
    if not isinstance(images, list) or len(images) > runs.MAX_ATTACHMENTS:
        raise ValueError(f'A live build takes at most {runs.MAX_ATTACHMENTS} pictures.')
    saved = []
    for data in images:
        text = str(data or '')
        mime = text[5:text.index(';')] if text.startswith('data:') and ';' in text else 'image/png'
        if mime not in IMAGE_SUFFIX:
            raise ValueError('A live build takes pictures: png, jpg or webp.')
        saved.append(studio_harness.attachment_save(root, project, f'live-picture{IMAGE_SUFFIX[mime]}', text)['path'])
    return saved


def _work(root, project: str, run_id: str, since: int) -> dict:
    """What it did since event `since` (run_activity.py), each tool call with the words and the kind the card shows."""
    from mtstudio.harness import run_activity
    found = run_activity.read(root, project, run_id, since)
    return {'events': found['events'], 'events_next': found['next']}


def status(root, project: str, run_id: str, after: int = 0, events_after: int = 0) -> dict:
    """Where a live build is: its state, message and progress, its tool activity count, and the steps after `after` (each with the whole
    file after that edit). `done` once the run has finished; then `checks` says what the end-of-run checks found."""
    from mtstudio.harness import runs
    run = runs.read(root, project, run_id)
    if not run.get('live'):
        raise ValueError('This run is not a live build')
    held = _LIVE.get(run_id) or {'steps': [], 'lost': 0}
    with _LOCK:
        new = [dict(step) for step in held['steps'] if step['index'] > int(after or 0)]
        total = len(held['steps']) + held['lost']
    done = run['status'] not in {'queued', 'running', 'checking'}
    guards = run.get('guards') or []
    onward = {**run['start_new'], 'attachments': run.get('attachments') or []} if done and run['status'] == 'answered' and run.get('start_new') else None
    return {**_work(root, project, run_id, events_after), 'id': run_id, 'status': run['status'], 'done': done, 'message': run.get('message') or '', 'progress': run.get('progress') or 0,
            'usage': run.get('usage') or {}, 'steps': new, 'total': total, 'summary': run.get('summary') or '' if done else '',
            'checks': [{'level': row.get('level'), 'message': row.get('message'), 'code': row.get('code') or ''} for row in guards if isinstance(row, dict)] if done else [],
            'measured': run.get('measured') if done else None, 'quality': run.get('quality') if done else None, 'drawing_check': (run.get('drawing_check') or '') if done else '', 'web_pages': run.get('web_pages') or [], 'bug_report': run.get('bug_report') if done else None, 'maker_draft': run.get('maker_draft') if done else None,
            'agent_session': run.get('agent_session') or '', 'model': run.get('model') or '', 'todos': run.get('todos') or [], 'squeezes': len(run.get('squeezes') or []),
            'documents': run.get('documents') or [] if done else [], 'start_new': onward,   # beside the draft: what it wrote, and the new file it goes on in (file_kind.py)
            'helpers': [] if done else list(run.get('pieces_running') or []),
            'asking': None if done else run.get('asking')}   # the agent's questions, waiting on the person (design_agent.ask_person)
