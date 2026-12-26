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
            if 'builders' in step:      # the agents that draw parts now, and what each is doing (product_team.py)
                held['builders'] = step['builders']
                return
            # the parts being drawn in files of their own (product_tools.py), by name. Several agents say when theirs is done; with one, an edit of the open file says so
            parts = held.setdefault('parts', {})
            alone = [] if 'part_done' in step else [name for name, part in parts.items() if not part.get('by')]
            gone = [name for name in [*alone, step.get('part_done')] if name in parts]
            if 'part' in step or gone:
                held['shown'] = held.get('shown', 0) + 1
            for name in gone:
                parts.pop(name)
            if step.get('part'):
                parts[step['part']['name']] = {**step['part'], 'at': held['shown']}
            if 'part' in step or 'part_done' in step:
                return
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
          conversation: str = '', pointed: str = '', only: list | None = None, looking: dict | None = None, goal: str = '', images: list | None = None,
          attachments: list | None = None, reader_model: str = '', reader=None,
          agent: str = '', agent_session: str = '', studio_url: str = '', recent: dict | None = None, think: str = '') -> dict:
    """Start a live build on `source` (the browser's draft of `source_path`). `client` is for tests; otherwise the agent model is used.
    `pointed` is what the person sees and points at (chat/view_note.py text): the agent reads it with its task. `looking` is the panel's own record of it
    ({view, pick, marks, selected_symbols}), when the message came here without the Chat; the lines are written from it. `only` are the parts it may change.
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
    from mtstudio.studio.chat import view_note
    if looking:
        pointed, only = _looking(looking, source_path, task)
    if client is None and os.environ.get('MT_LIVE_SCRIPT'):   # a test server: scripted model turns (a JSON list), no model or GPU
        client = _scripted(os.environ['MT_LIVE_SCRIPT'])
    make = None
    if agent == 'opencode':
        client, make, task = _opencode(root, model, view_note.with_note(task.strip(), pointed), agent_session, studio_url, reader_model if images or attachments else None, reader, recent, think)
        reader = None   # it reads the drawing after the build, to check it (opencode_agent._against_drawing)
    if client is None:
        status = studio_harness.agent_status(root, model)
        if not status['ready']:
            raise ValueError(status['note'])
        if (images or attachments) and reader is None:
            found = studio_harness.reader_status(Path(root), reader_model or '', model or '')
            if found['ready']:
                reader = model_answerer.OllamaClient(found['endpoint'], found['model'], timeout=900, context=model_answerer.reading_context(found['endpoint'], found['model']))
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
                             conversation=conversation if isinstance(conversation, str) else '', pointed=pointed if isinstance(pointed, str) else '', only=only or None, goal=goal if isinstance(goal, str) else '',
                             attachments=attachments or None, reader=reader, make=make, report=feedback_tools.recent(recent), show_thinking=True)   # the person watches it work
    _remember(run['id'])['where'] = (project, source_path)   # running() finds it again after a reload (CH-004)
    add = _on_step(run['id'])
    with gate:
        for step in hold['early']:
            add(step)
        hold['add'] = add
    return {key: run.get(key) for key in ('id', 'status', 'job')}


MAX_SAY = 20000   # characters of a message to OpenCode


def _looking(looking: dict, source_path: str, task: str) -> tuple[str, list]:
    """(the lines, the parts it may change) of a message that came straight from the panel."""
    from mtstudio.studio.chat import view_note
    from mtstudio.studio.chat.service import ChatService
    if not isinstance(looking, dict):
        raise ValueError('What the person looks at is an object')
    marks, chosen = view_note.check_marks(looking.get('marks')), looking.get('selected_symbols')
    context = {'source_path': source_path, 'view': view_note.check(looking.get('view')), 'pick': ChatService._pick(looking.get('pick')), 'marks': marks,
               'selected_symbols': [str(name)[:120] for name in chosen[:50]] if isinstance(chosen, list) else []}
    return view_note.text(context, task), view_note.allowed(marks)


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
            reader = model_answerer.OllamaClient(found['endpoint'], found['model'], timeout=900, context=model_answerer.reading_context(found['endpoint'], found['model']))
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


def status(root, project: str, run_id: str, after: int = 0, events_after: int = 0, part_after: int = 0) -> dict:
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
        shown, since, builders = held.get('shown', 0), int(part_after or 0), held.get('builders') or []
        # every part being drawn; the text of those that changed since the browser last asked (it keeps the others)
        drawing = [{key: value for key, value in part.items() if key != 'at' and (key != 'source' or part['at'] > since)} for part in (held.get('parts') or {}).values()]
    done = run['status'] not in {'queued', 'running', 'checking'}
    guards = run.get('guards') or []
    onward = {**run['start_new'], 'attachments': run.get('attachments') or []} if done and run['status'] == 'answered' and run.get('start_new') else None
    return {**_work(root, project, run_id, events_after), 'id': run_id, 'status': run['status'], 'done': done, 'message': run.get('message') or '', 'progress': run.get('progress') or 0,
            'usage': run.get('usage') or {}, 'steps': new, 'total': total, 'summary': run.get('summary') or '' if done else '',
            'made_files': [row.get('path') for row in run.get('made_files') or [] if row.get('path') and row.get('path') != run.get('source_path')] if done else [],   # CH-015
            'checks': [{'level': row.get('level'), 'message': row.get('message'), 'code': row.get('code') or ''} for row in guards if isinstance(row, dict)] if done else [],
            'measured': run.get('measured') if done else None, 'quality': run.get('quality') if done else None, 'drawing_check': (run.get('drawing_check') or '') if done else '', 'web_pages': run.get('web_pages') or [], 'bug_report': run.get('bug_report') if done else None, 'maker_draft': run.get('maker_draft') if done else None,
            'agent_session': run.get('agent_session') or '', 'model': run.get('model') or '', 'todos': run.get('todos') or [], 'squeezes': len(run.get('squeezes') or []),
            'documents': run.get('documents') or [] if done else [], 'start_new': onward, 'filed': run.get('filed') if done else None,   # beside the draft: what it wrote, and the new file it goes on in (file_kind.py)
            'part_at': shown, **({'drawing': drawing if not done else []} if shown != since else {}),   # the parts being drawn, when one changed since `part_after`
            'builders': builders if not done else [],
            'product': run.get('product'), 'part_files': run.get('part_files') or [] if done else [],   # the plan with each part's state; the files it wrote (product_tools.py)
            'helpers': [] if done else list(run.get('pieces_running') or []),
            'asking': None if done else run.get('asking'),
            'assumed': _assumed(run) if done else []}   # the sizes it chose itself: part_sources said they go to the person, and no card showed them (#9, 2026-12-22)   # the agent's questions, waiting on the person (design_agent.ask_person)


def _assumed(run: dict) -> list[dict]:
    """The sizes the agent gave itself (part_sources rows whose source is not the person, the drawing or a standard), for the card to show."""
    from mtstudio.harness.reference_tools import SETTLED
    rows = ((run.get('size_sources') or {}).get('sizes')) or []
    return [{'name': str(row.get('name') or ''), 'value': str(row.get('value') or ''), 'why': str(row.get('why') or '')[:160]}
            for row in rows if isinstance(row, dict) and row.get('source') not in SETTLED][:8]


def running(root, project: str, source_path: str) -> list[dict]:
    """The live builds of this process still working on `source_path`, so a Chat opened again (a reload, a tab closed and opened) can
    show the card again, with Stop (CH-004). Newest first."""
    from mtstudio.harness import runs
    with _LOCK:
        ids = [run_id for run_id, held in _LIVE.items() if held.get('where') == (project, source_path)]
    found = []
    for run_id in reversed(ids):
        try:
            run = runs.read(root, project, run_id)
        except (OSError, ValueError):
            continue
        if run.get('live') and run['status'] in {'queued', 'running', 'checking'}:
            found.append({'id': run_id, 'project': project, 'path': source_path, 'task': run.get('task') or '', 'model': run.get('model') or '',
                          'before': run.get('base_source'), 'agent': 'opencode' if str(run.get('model') or '').startswith('opencode') or run.get('agent_session') else ''})
    return found


def drop_files(root, project: str, run_id: str) -> dict:
    """Undo of a live build, the files too (CH-015): the part files it made, each only while it is still as the build made it and no other
    saved file uses it (runs.drop_created). The open file itself is never removed. -> {removed, kept}"""
    from mtstudio.harness import runs
    run = runs.read(root, project, run_id)
    if not run.get('live'):
        raise ValueError('This run is not a live build')
    if run['status'] in {'queued', 'running', 'checking'}:
        raise ValueError('The build is still working: Stop it first.')
    rows = [row for row in run.get('made_files') or [] if row.get('path') != run.get('source_path')]
    removed = runs.drop_created(root, {**run, 'made_files': rows}, record=False)
    if removed:
        run['removed_files'] = sorted(set(run.get('removed_files') or []) | set(removed))
        runs.save(root, run)
    return {'removed': removed, 'kept': [row['path'] for row in rows if row['path'] not in removed]}
