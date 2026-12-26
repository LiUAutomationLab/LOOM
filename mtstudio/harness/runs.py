"""Agent runs as files: what was asked, what the agent did, what it measured, and what a person decided.

One JSON file per run in `<project>/harness/runs/`, so a run is versioned with the project, can be read without the Studio, and
survives a restart. A run moves through the lifecycle in `studio_agent_runs` (queued, running, checking, proposed, merged,
rejected, failed, cancelled) and only a person can merge or reject it: `apply` and `reject` are the only ways out of `proposed`.

A run holds the **edit script** (the commands the agent applied, in the Studio's own words), the verdicts before and after, the
guards that were checked, a short trace of the agent's tool calls, and its budget and usage. Applying a run replays the script on
the live file, so a model that changed meanwhile gets the agent's edits merged onto it, and steps that no longer apply refuse the
whole apply instead of half-applying it.

A change the Chat proposes is a run too (`kind` 'chat', made by `record_chat` when the turn ends), so every change an assistant offered is in one
list (Agents > Proposals, Missions) whichever route made it. Its script is the Studio commands its text translated into; when the text could not be
translated, the run keeps the proposed text, which applies only to the exact file it was made on. Applying it in the Chat puts it in the unsaved
draft and marks the run merged (`mark_chat_applied`); a Chat change that failed can be continued by an agent run (resume).
"""
from __future__ import annotations

import json
import os
import re
import secrets
import socket
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from mtstudio.harness import brief as briefs

RUN_ID = re.compile(r'r\d{8}-\d{6}-[0-9a-f]{3}')
GROUP_ID = re.compile(r'g\d{8}-\d{6}-[0-9a-f]{3}')
FOLDER = ('harness', 'runs')
# 0 means no limit (2026-12-11, plan phase 4): a run ends when the agent is done, when a person presses Stop, or when the stuck detector
# sees it going round (design_agent._loop). A person may still set a budget on a run, and the benches set theirs so results compare.
DEFAULT_BUDGET = {'steps': 0, 'seconds': 0, 'tokens': 0}   # tokens: model tokens in and out together (HB-029, PG-024); 0 = no limit
MAX_TOKENS = 50_000_000
MAX_TASK = 2000
MAX_STEPS = 1000            # what a person may type: a sanity bound on the form, not a cap the runs meet by default
MAX_SECONDS = 24 * 3600


def unlimited(budget: dict | None, key: str) -> bool:
    """True when the run's budget sets no limit for `key` ('steps' or 'seconds')."""
    return not (budget or {}).get(key)


_LOCKS: dict[str, threading.RLock] = {}
_GUARD = threading.Lock()


def _lock(path: Path) -> threading.RLock:
    """One lock per run file (by its resolved, case-folded path), so two writers, or a writer and the page polling, never overlap in this process."""
    with _GUARD:
        if len(_LOCKS) > 2000:   # one per run file ever touched: forget the ones whose file is gone (HB-020)
            for key in [key for key in _LOCKS if not Path(key).exists()]:
                del _LOCKS[key]
        return _LOCKS.setdefault(str(Path(path).resolve()).lower(), threading.RLock())


def _retry(action, tries: int = 60, pause: float = 0.01):
    """Windows refuses to replace a file while another handle has it open, even briefly: wait a moment instead of failing a healthy run."""
    for attempt in range(tries):
        try:
            return action()
        except PermissionError:
            if attempt == tries - 1:
                raise
            time.sleep(pause)


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def folder(root, project) -> Path:
    return briefs.project_folder(Path(root), project).joinpath(*FOLDER)


_GIVEN: dict = {}   # ids this process gave out, by second: two runs made in the same second never share one
_GIVEN_LOCK = threading.Lock()


def new_id(root, project) -> str:
    """A run id no run of the project has: three random hex digits per second clashed now and then, and a clash overwrote a run (HB-018)."""
    with _GIVEN_LOCK:
        second = datetime.now().strftime('%Y%m%d-%H%M%S')
        for key in [key for key in _GIVEN if key != second]:
            del _GIVEN[key]
        given = _GIVEN.setdefault(second, set())
        for _ in range(64):
            run_id = f'r{second}-{secrets.token_hex(2)[:3]}'
            if run_id not in given and not (folder(root, project) / f'{run_id}.json').exists():
                given.add(run_id)
                return run_id
    raise ValueError('No free run id this second: try again.')


def _path(root, project, run_id) -> Path:
    if not isinstance(run_id, str) or not RUN_ID.fullmatch(run_id):
        raise ValueError('That is not a run id.')
    return folder(root, project) / f'{run_id}.json'


WORKING = {'queued', 'running', 'checking', 'waiting'}
HOST = socket.gethostname()


def _process_started(pid) -> float | None:
    """When a process started (seconds since the epoch), to tell a live owner from a later process that got its pid; None when it cannot be read."""
    try:
        import psutil
        return float(psutil.Process(int(pid)).create_time())
    except Exception:   # noqa: BLE001  (no psutil, no such process, no access: the pid alone decides)
        return None


OWNER = {'pid': os.getpid(), 'host': HOST, 'started': _process_started(os.getpid())}


def _write(path: Path, run: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if run.get('status') in WORKING:   # the process that queues or works on a run owns it: a second Studio on the same library leaves it alone (audit AW-003)
        run['owner'] = dict(OWNER)
    with _lock(path):
        _write_locked(path, run)
    try:      # live updates (GET /api/runs/events): every create, state change and progress step is written here
        from mtstudio.studio import run_events
        run_events.publish(run)
    except Exception:
        pass


def _write_locked(path: Path, run: dict) -> None:
    for attempt in range(20):   # the worker may change the run while a request thread saves it: take a fresh look rather than fail (HB-022)
        try:
            text = json.dumps(run, indent=2, ensure_ascii=False)
            break
        except RuntimeError:
            if attempt == 19:
                raise
            time.sleep(0.005)
    handle, name = tempfile.mkstemp(dir=path.parent, prefix='.run-', suffix='.tmp')
    try:
        with os.fdopen(handle, 'w', encoding='utf-8', newline='\n') as stream:
            stream.write(text)
            stream.write('\n')
        _retry(lambda: os.replace(name, path))
    except BaseException:
        try:
            os.unlink(name)
        except OSError:
            pass
        raise


def create(root, project: str, *, source_path: str, task: str, model: str, budget: dict | None = None, objective: dict | None = None, parent: str = '', seed: list | None = None,
           group: str = '', variant: int = 0, angle: str = '', mode: str = '', attachments: list | None = None, spec: bool = False, agent: str = '', plan_first: bool = False,
           goal: str = '') -> dict:
    """A new run, queued. The model must be a .mt file inside the project. `attachments` are images inside the project (a drawing,
    a hand sketch, a photo) that the agent is shown with the task, for a model that can see images. With `spec`, the agent builds the
    project's part spec (harness/spec.json) feature by feature. With `plan_first`, the agent writes its plan and stops (`planned`) before
    any edit, for a person to build it (perhaps edited: build_plan) or discard it (discard_plan). With `goal` (a requirement id of the
    project's Brief, from /goal in the Chat), the run ends as soon as that requirement passes, whatever the others do."""
    folder_of_project = briefs.project_folder(Path(root), project)
    target = (Path(root).resolve() / source_path).resolve() if isinstance(source_path, str) else None
    if not target or not source_path.endswith('.mt') or folder_of_project not in target.parents or not target.is_file():
        raise ValueError('Choose a .mt model of this project for the agent to work on.')
    task = ' '.join(str(task or '').split())
    if not task:
        raise ValueError('Say what the agent should do.')
    if len(task) > MAX_TASK:
        raise ValueError(f'The task is longer than {MAX_TASK} characters.')
    limits = {**DEFAULT_BUDGET, **{key: value for key, value in (budget or {}).items() if key in DEFAULT_BUDGET}}
    if not (isinstance(limits['steps'], int) and (limits['steps'] == 0 or 1 <= limits['steps'] <= MAX_STEPS)) or \
            not (isinstance(limits['seconds'], (int, float)) and (limits['seconds'] == 0 or 10 <= limits['seconds'] <= MAX_SECONDS)):
        raise ValueError(f'The budget is 1 to {MAX_STEPS} edit steps and 10 to {MAX_SECONDS} seconds, or 0 for no limit.')
    if not (isinstance(limits['tokens'], int) and not isinstance(limits['tokens'], bool) and (limits['tokens'] == 0 or 1000 <= limits['tokens'] <= MAX_TOKENS)):
        raise ValueError(f'The token budget is 1000 to {MAX_TOKENS} tokens, or 0 for no limit.')
    if not limits['tokens']:
        limits.pop('tokens')   # no token limit: the budget is stored as it always was
    shown = _attachments(folder_of_project, attachments)
    from mtstudio.harness import objective as objectives
    objective = objectives.clean(objective)   # refused now if it names an unknown measurement
    goal = str(goal or '').strip()
    if goal:   # it must be a measured requirement of the Brief now, or the run could never see it pass
        row = next((item for item in briefs.read(root, project)['brief']['requirements'] if item['id'] == goal), None)
        if row is None:
            raise ValueError(f'The goal {goal} is not a requirement of the Brief of {project}.')
        if not row.get('check'):
            raise ValueError(f'The goal {goal} has no check, so nothing can see it pass: choose what measures it on the Brief.')
    run_id = new_id(root, project)
    run = {'id': run_id, 'project': project, 'source_path': source_path, 'task': task, 'model': model, 'status': 'queued', 'created': now(), 'updated': now(),
           'budget': limits, 'objective': objective, 'bindings': [], 'sheet': None, 'recheck': None, 'continued_by': '', 'parent': parent if RUN_ID.fullmatch(parent or '') else '', 'seed': _seed(seed),
           'group': group if GROUP_ID.fullmatch(group or '') else '', 'variant': int(variant) if GROUP_ID.fullmatch(group or '') else 0, 'angle': str(angle or '')[:300], 'mode': mode if mode in ('safe', 'create') else '', 'scratch': '', 'usage': {'edit_steps': 0, 'tool_calls': 0, 'seconds': 0.0}, 'message': 'Waiting to start', 'progress': 0.0,
           'base_revision': '', 'base_hash': '', 'script': [], 'diff': None, 'before': None, 'after': None, 'guards': [], 'ok': False, 'summary': '', 'trace': [],
           'history': [{'at': now(), 'event': 'created', 'by': 'person'}], 'applied': None, 'attachments': shown, 'spec': bool(spec), 'agent': str(agent or '')[:40],
           'plan_first': bool(plan_first), 'plan': None, **({'goal': goal} if goal else {})}
    _write(_path(root, project, run_id), run)
    return run


MAX_PLAN = 4000   # characters of a plan a person may write
MAX_PLAN_STEPS = 20
_BULLET = re.compile(r'^\s*(?:\d+\s*[.):]|[-*\u2022])\s*')


def plan_steps(text) -> list[str]:
    """A plan as its steps: one per non-empty line, without the numbers or bullets it was written with."""
    steps = []
    for line in str(text or '').splitlines():
        step = _BULLET.sub('', line).strip().strip('*').strip()
        if step:
            steps.append(step[:300])
    return steps[:MAX_PLAN_STEPS]


def build_plan(root, project: str, run_id: str, text: str, by: str) -> dict:
    """A person approves a plan-first run's plan, as written or edited: the same run is queued again and builds with it as its guide."""
    with _lock(_path(root, project, run_id)):
        run = read(root, project, run_id)
        if run['status'] != 'planned':
            raise ValueError(f'Only a run whose plan is ready can be built; this one is {run["status"]}.')
        if len(str(text or '')) > MAX_PLAN:
            raise ValueError(f'The plan is longer than {MAX_PLAN} characters.')
        steps = plan_steps(text)
        if not steps:
            raise ValueError('The plan is empty: write at least one step, or discard it.')
        written = (run.get('plan') or {}).get('steps') or []
        run['plan'] = {**(run.get('plan') or {}), 'steps': steps, 'text': '\n'.join(f'{index}. {step}' for index, step in enumerate(steps, 1)), 'approved': True,
                       'edited': steps != written, 'by': (by or 'A person')[:80], 'at': now()}
        move(run, 'build', by_person=True)
        run['message'], run['progress'] = 'Plan approved: waiting to build it', 0.0
        return save(root, run)


def discard_plan(root, project: str, run_id: str, by: str) -> dict:
    """A person discards a plan-first run's plan: the run ends cancelled, and the model was never touched."""
    with _lock(_path(root, project, run_id)):
        run = read(root, project, run_id)
        if run['status'] != 'planned':
            raise ValueError(f'Only a run whose plan is ready can be discarded; this one is {run["status"]}.')
        move(run, 'discard', by_person=True)
        run['message'] = f'Plan discarded by {(by or "a person")[:80]}; nothing was changed'
        return save(root, run)


def record_chat(root, project: str, *, source_path: str, task: str, model: str, result: dict, base_source: str, thread: str = '') -> dict:
    """A change the Chat proposed, kept as a run: proposed when it passed its checks (a person applies or rejects it, in the Chat or on
    Proposals), failed when it did not (an agent run can continue it). `result` is chat/edit.propose's; `base_source` the text it was made on."""
    from mtstudio.harness.draft import fingerprint
    from mtstudio.language.mt_source_document import content_hash
    briefs.project_folder(Path(root), project)   # a User Library project, or refused
    task = ' '.join(str(task or '').split())[:MAX_TASK] or (result.get('summary') or 'A change from the Chat')
    run_id = new_id(root, project)
    ok = bool(result.get('ok'))
    proposed = result.get('proposed_source') if ok else None
    diff = None
    if proposed:
        from mtstudio.studio.studio_versions import semantic_diff
        try:
            diff = semantic_diff(Path(root), source_path, base_source, proposed)
        except Exception:   # noqa: BLE001  (the run is kept without its model diff; the text diff is in the Chat card)
            diff = None
    problems = [str(text)[:500] for text in (result.get('problems') or [])[:6]]
    run = {'id': run_id, 'kind': 'chat', 'thread': str(thread or '')[:64], 'project': project, 'source_path': source_path, 'task': task, 'model': str(model or '')[:120],
           'status': 'queued', 'created': now(), 'updated': now(), 'budget': dict(DEFAULT_BUDGET), 'objective': None, 'bindings': [], 'sheet': None, 'recheck': None,
           'continued_by': '', 'parent': '', 'seed': [], 'group': '', 'variant': 0, 'angle': '', 'mode': '', 'scratch': '', 'usage': {'edit_steps': len(result.get('script') or []), 'tool_calls': 0, 'seconds': 0.0},
           'progress': 1.0, 'base_revision': fingerprint(base_source), 'base_hash': content_hash(base_source),
           'script': list(result.get('script') or []) if result.get('replayable') else [], 'proposed_source': proposed, 'diff': diff,
           'measures': {'before': result.get('before'), 'after': result.get('after')}, 'before': None, 'after': None,
           'guards': list(result.get('guards') or []), 'ok': ok, 'summary': str(result.get('summary') or '')[:300], 'trace': [],
           'history': [{'at': now(), 'event': 'created', 'by': 'person'}], 'applied': None, 'attachments': [], 'spec': False}
    move(run, 'start')
    move(run, 'propose')
    if ok:
        move(run, 'pass')
        run['message'] = 'Proposed in the Chat'
    else:
        move(run, 'give_up', note=(problems[0] if problems else '')[:300])
        run['message'] = 'Not proposed: ' + (problems[0] if problems else 'it did not pass its checks')[:300]
        run['problems'] = problems
    _write(_path(root, project, run_id), run)
    return run


def record_automation(root, project: str, *, source_path: str, task: str, automation: str, proposal: dict, base_source: str, guards: list | None = None) -> dict:
    """A change an automation's command steps made on a draft (harness/automations.py), kept as a run of kind 'automation': proposed when it
    passes the project's rules, failed when a rule stops it. Its script is the Studio commands it ran, so applying it on Proposals replays them
    on the file as it is then, like an agent run. Only a person applies it."""
    from mtstudio.harness.draft import fingerprint
    from mtstudio.language.mt_source_document import content_hash
    briefs.project_folder(Path(root), project)
    guards = list(guards or [])
    failed = [row['message'] for row in guards if row.get('level') == 'fail']
    run_id = new_id(root, project)
    script = list(proposal.get('script') or [])
    run = {'id': run_id, 'kind': 'automation', 'automation': str(automation or '')[:120], 'thread': '', 'project': project, 'source_path': source_path,
           'task': ' '.join(str(task or '').split())[:MAX_TASK] or 'A change from an automation', 'model': 'automation',
           'status': 'queued', 'created': now(), 'updated': now(), 'budget': dict(DEFAULT_BUDGET), 'objective': None, 'bindings': [], 'sheet': None, 'recheck': None,
           'continued_by': '', 'parent': '', 'seed': [], 'group': '', 'variant': 0, 'angle': '', 'mode': '', 'scratch': '', 'usage': {'edit_steps': len(script), 'tool_calls': 0, 'seconds': 0.0},
           'progress': 1.0, 'base_revision': fingerprint(base_source), 'base_hash': content_hash(base_source), 'script': script, 'proposed_source': None,
           'diff': proposal.get('diff'), 'measures': None, 'before': None, 'after': None, 'guards': guards, 'ok': not failed and bool(script),
           'summary': '; '.join(step.get('summary') or step.get('command') or '' for step in script)[:300], 'trace': [],
           'history': [{'at': now(), 'event': 'created', 'by': 'automation'}], 'applied': None, 'attachments': [], 'spec': False}
    move(run, 'start')
    move(run, 'propose')
    if run['ok']:
        move(run, 'pass')
        run['message'] = 'Proposed by an automation: nothing is saved until you apply it'
    else:
        reason = failed[0] if failed else 'it made no change'
        move(run, 'give_up', note=reason[:300])
        run['message'] = 'Not proposed: ' + reason[:300]
        run['problems'] = failed[:6]
    _write(_path(root, project, run_id), run)
    return run


def record_helper(root, project: str, *, source_path: str, task: str, model: str, parent: str = '', thread: str = '', caller: str = '', answer: str = '',
                  error: str = '', evidence: list | None = None, steps: int = 0, seconds: float = 0.0, open_: bool = False) -> dict:
    """A helper (sub-agent) another agent asked a question (harness/helper_agent.py), kept as a run of kind 'helper' under the run that asked
    it (`parent`), or with the Chat conversation that asked it (`thread`). It proposes nothing: it ends answered, or failed with the reason."""
    briefs.project_folder(Path(root), project)
    run_id = new_id(root, project)
    run = {'id': run_id, 'kind': 'helper', 'caller': str(caller or '')[:40], 'thread': str(thread or '')[:64], 'project': project, 'source_path': source_path,
           'task': ' '.join(str(task or '').split())[:MAX_TASK] or 'A question for a helper', 'model': str(model or '')[:120], 'status': 'queued', 'created': now(), 'updated': now(),
           'budget': {'steps': 0, 'seconds': 0}, 'objective': None, 'bindings': [], 'sheet': None, 'recheck': None, 'continued_by': '',
           'parent': parent if RUN_ID.fullmatch(parent or '') else '', 'seed': [], 'group': '', 'variant': 0, 'angle': '', 'mode': '', 'scratch': '',
           'usage': {'edit_steps': 0, 'tool_calls': int(steps or 0), 'seconds': round(float(seconds or 0), 1)}, 'progress': 1.0, 'base_revision': '', 'base_hash': '',
           'script': [], 'proposed_source': None, 'diff': None, 'measures': None, 'before': None, 'after': None, 'guards': [], 'ok': bool(answer) and not error,
           'summary': str(answer or '')[:1500], 'answer': str(answer or '')[:1500], 'evidence': list(evidence or [])[:12], 'trace': [],
           'history': [{'at': now(), 'event': 'created', 'by': 'agent'}], 'applied': None, 'attachments': [], 'spec': False}
    move(run, 'start')
    if open_:   # a building helper (design_agent._build_piece): running while it works, so a person can stop it alone; close_helper ends it
        run['message'] = 'Building its piece'
        hold(run_id)   # a run list's recover() must not mark it lost while it builds (HB-006); close_helper releases it
        _write(_path(root, project, run_id), run)
        return run
    if run['ok']:
        move(run, 'report')
        run['message'] = 'Answered the agent that asked'
    else:
        move(run, 'error', note=str(error or 'no answer')[:300])
        run['message'] = str(error or 'The helper gave no answer')[:300]
    _write(_path(root, project, run_id), run)
    return run


def adopt_helpers(root, project: str, run_ids: list, *, parent: str = '', thread: str = '') -> None:
    """Helpers a Chat turn asked, linked to that turn once it is known: the change the turn proposed (parent) and its conversation (thread)."""
    for run_id in run_ids or []:
        try:
            with _lock(_path(root, project, run_id)):
                run = read(root, project, run_id)
                if run.get('kind') != 'helper':
                    continue
                if parent and RUN_ID.fullmatch(parent) and not run.get('parent'):
                    run['parent'] = parent
                if thread and not run.get('thread'):
                    run['thread'] = str(thread)[:64]
                save(root, run)
        except (OSError, ValueError):
            continue


# Runs a thread in this process works on outside jobs.MANAGER (the Chat's step agent): recover() must not mark them lost while they work.
_LIVE: set = set()
_STOPS: dict = {}   # run id -> the threading.Event that stops the thread building it (the Chat's step agent): Cancel on Proposals sets it (HB-007)


def hold(run_id: str, stop=None) -> None:
    with _GUARD:
        _LIVE.add(run_id)
        if stop is not None:
            _STOPS[run_id] = stop


def release(run_id: str) -> None:
    with _GUARD:
        _LIVE.discard(run_id)
        _STOPS.pop(run_id, None)


def stop_held(run_id: str) -> bool:
    """Stop a run a thread of this process builds outside the job manager; False when nothing here can stop it."""
    with _GUARD:
        stop = _STOPS.get(run_id)
    if stop is None:
        return False
    stop.set()
    return True


def start_step_build(root, project: str, *, source_path: str, task: str, model: str, base_source: str, stop=None) -> dict:
    """A part the Chat's step agent builds one class call at a time, kept as a run (kind 'step-build') from the moment it starts, so it is
    listed on Proposals and Missions while it works and after. The thread that builds it holds it (hold/release); a Studio restart leaves
    it failed, as with any run."""
    from mtstudio.harness.draft import fingerprint
    from mtstudio.language.mt_source_document import content_hash
    briefs.project_folder(Path(root), project)
    run_id = new_id(root, project)
    run = {'id': run_id, 'kind': 'step-build', 'thread': '', 'project': project, 'source_path': source_path, 'task': ' '.join(str(task or '').split())[:MAX_TASK] or 'A part from the Chat',
           'model': str(model or '')[:120], 'status': 'queued', 'created': now(), 'updated': now(), 'budget': dict(DEFAULT_BUDGET), 'objective': None, 'bindings': [], 'sheet': None,
           'recheck': None, 'continued_by': '', 'parent': '', 'seed': [], 'group': '', 'variant': 0, 'angle': '', 'mode': '', 'scratch': '', 'usage': {'edit_steps': 0, 'tool_calls': 0, 'seconds': 0.0},
           'progress': 0.0, 'base_revision': fingerprint(base_source), 'base_hash': content_hash(base_source), 'script': [], 'proposed_source': None, 'diff': None,
           'measures': None, 'before': None, 'after': None, 'guards': [], 'ok': False, 'summary': '', 'trace': [], 'message': 'Building the part step by step',
           'history': [{'at': now(), 'event': 'created', 'by': 'person'}], 'applied': None, 'attachments': [], 'spec': False}
    move(run, 'start')
    hold(run_id, stop)
    _write(_path(root, project, run_id), run)
    return run


def finish_step_build(root, project: str, run_id: str, result: dict, *, seconds: float = 0.0, calls: int = 0) -> dict:
    """The step agent ended: a built part is proposed (its text replaces the open file's draft, so it applies only to the file as it was);
    anything else fails with the agent's words. The project's rules are checked as for any change (harness/guards.py)."""
    import re as _re
    with _lock(_path(root, project, run_id)):
        run = read(root, project, run_id)
        release(run_id)
        try:
            cancel_marker(root, project, run_id).unlink(missing_ok=True)   # a Cancel from Proposals (HB-007) is done with
        except (OSError, ValueError):
            pass
        source = (result or {}).get('source') or ''
        run['usage'] = {'edit_steps': calls, 'tool_calls': calls, 'seconds': round(seconds, 1)}
        run['progress'] = 1.0
        if run['status'] != 'running':
            return run
        if source and (result or {}).get('status') in ('built', 'built_with_issues'):
            from mtstudio.language.mt_source_document import read_source
            try:
                base = read_source(Path(root).resolve() / run['source_path'])
            except OSError:
                base = ''
            head = _re.search(r'\bMT\s+([A-Za-z_]\w*)', base)
            if head:   # the file keeps its class name, as the Chat card does when it puts the part in the draft
                source = _re.sub(r'^(\s*MT\s+)[A-Za-z_]\w*', lambda m: m.group(1) + head.group(1), source, count=1, flags=_re.M)
            from mtstudio.harness import guards
            run['guards'] = guards.check_source(root, run['source_path'], base, source)
            failed = guards.failures(run['guards'])
            run['proposed_source'] = None if failed else source
            move(run, 'propose')
            if failed:
                move(run, 'give_up', note=failed[0][:300])
                run['message'] = 'Not proposed: ' + failed[0][:300]
            else:
                move(run, 'pass')
                run['ok'] = True
                run['message'] = 'Built step by step in the Chat' + (f": {result['message']}" if (result or {}).get('message') else '')
                from mtstudio.studio.studio_versions import semantic_diff
                try:
                    run['diff'] = semantic_diff(Path(root), run['source_path'], base, source)
                except Exception:   # noqa: BLE001
                    run['diff'] = None
        else:
            stopped = (result or {}).get('status') in ('stopped', 'cancelled')
            move(run, 'cancel' if stopped else 'error')
            run['message'] = (result or {}).get('message') or ('Stopped' if stopped else 'The build did not finish')
        return save(root, run)


def mark_chat_applied(root, project: str, run_id: str, by: str, *, auto: bool = False) -> dict:
    """A person put a Chat change in their unsaved draft (or chose to have the Chat do it): the run is merged. Saving the file stays theirs."""
    with _lock(_path(root, project, run_id)):
        run = read(root, project, run_id)
        if run.get('kind') not in ('chat', 'step-build'):
            raise ValueError('Only a Chat change is applied from the Chat; apply an agent run on Proposals.')
        if run['status'] == 'merged':
            if (run.get('applied') or {}).get('undone'):   # put back in the draft (/redo) after an Undo: applied again
                run['applied'].pop('undone', None)
                run['history'].append({'at': now(), 'event': 'redo', 'by': 'person'})
                run['message'] = 'Put back in the unsaved draft from the Chat (redo); saving the file is up to you'
                return save(root, run)
            return run
        move(run, 'merge', by_person=True)
        from mtstudio.harness import history
        run['history_note'] = history.ensure(root, project)   # saving the draft is then recorded as a version
        run['applied'] = {'by': (by or 'A person')[:80], 'at': now(), 'where': 'draft', 'auto': bool(auto), 'version': '', 'rebased': False}
        run['message'] = 'Put in the unsaved draft from the Chat' + (' (applied automatically in that conversation)' if auto else '') + '; saving the file is up to you'
        return save(root, run)


def mark_chat_undone(root, project: str, run_id: str, by: str) -> dict:
    """A person took a Chat change back out of their draft (the card's Undo, /undo, Go back to here): the run says so (audit CU-016). It stays
    merged in the lifecycle (a merge is final; the change is still there to look at or apply again from Proposals), with `applied.undone`
    and a line in its history; /redo puts it back (mark_chat_applied)."""
    with _lock(_path(root, project, run_id)):
        run = read(root, project, run_id)
        if run.get('kind') not in ('chat', 'step-build'):
            raise ValueError('Only a Chat change is undone from the Chat.')
        if run['status'] != 'merged' or (run.get('applied') or {}).get('undone'):
            return run
        run['applied'] = {**(run.get('applied') or {}), 'undone': {'by': (by or 'A person')[:80], 'at': now()}}
        run['history'].append({'at': now(), 'event': 'undo', 'by': 'person'})
        run['message'] = 'Taken back out of the unsaved draft in the Chat (Undo); the change is kept here to look at'
        return save(root, run)


IMAGE_TYPES = ('.png', '.jpg', '.jpeg', '.webp')
MAX_ATTACHMENTS, MAX_ATTACHMENT_BYTES = 4, 8_000_000


def _attachments(project_folder: Path, attachments) -> list[str]:
    """The images a run shows its agent, as paths relative to the project: images only, inside the project, a few, not huge."""
    shown = []
    for item in attachments or []:
        path = (project_folder / str(item)).resolve()
        if project_folder.resolve() not in path.parents or path.suffix.lower() not in IMAGE_TYPES or not path.is_file():
            raise ValueError(f'An attachment is an image file (png, jpg, webp) inside the project: {item}')
        if path.stat().st_size > MAX_ATTACHMENT_BYTES:
            raise ValueError(f'The image {item} is larger than {MAX_ATTACHMENT_BYTES // 1_000_000} MB.')
        shown.append(path.relative_to(project_folder.resolve()).as_posix())
    if len(shown) > MAX_ATTACHMENTS:
        raise ValueError(f'A run shows at most {MAX_ATTACHMENTS} images.')
    return shown


def attachment_images(root, run: dict) -> list[str]:
    """The run's images as base64, the form Ollama takes in a message's `images`."""
    import base64
    folder = briefs.project_folder(Path(root), run['project'])
    return [base64.b64encode((folder / item).read_bytes()).decode('ascii') for item in run.get('attachments') or []]


def _seed(seed) -> list:
    """The steps a continued run starts from: the commands of an earlier run, kept as plain data."""
    return [{'command': str(step['command']), 'params': step.get('params') or {}, 'summary': str(step.get('summary') or '')[:200]} for step in (seed or [])[:60] if isinstance(step, dict) and step.get('command')]


RESUMABLE = {'failed', 'cancelled'}   # a run that stopped without a proposal: out of budget, cancelled, failed its checks or lost to a restart


def resume_plan(root, project: str, run_id: str) -> dict:
    """What a continued run starts from: the earlier run's task, model, objective and steps, if it stopped without a proposal and made some progress or none."""
    earlier = read(root, project, run_id)
    if earlier['status'] not in RESUMABLE:
        raise ValueError(f'Only a run that stopped without a proposal can be continued; this one is {earlier["status"]}.')
    return earlier


def save(root, run: dict) -> dict:
    run['updated'] = now()
    _write(_path(root, run['project'], run['id']), run)
    return run


def read(root, project: str, run_id: str) -> dict:
    path = _path(root, project, run_id)
    with _lock(path):
        if not path.is_file():
            raise ValueError(f'There is no run {run_id}.')
        return _retry(lambda: json.loads(path.read_text(encoding='utf-8')))


def listing(root, project: str) -> list[dict]:
    """Every run of the project, newest first, without the trace and script (read one to see them)."""
    rows = []
    for path in sorted(folder(root, project).glob('*.json'), reverse=True):
        try:
            with _lock(path):
                run = _retry(lambda: json.loads(path.read_text(encoding='utf-8')))
        except (OSError, ValueError):
            continue
        rows.append({key: run.get(key) for key in ('id', 'task', 'source_path', 'model', 'status', 'created', 'updated', 'message', 'progress', 'ok', 'budget', 'usage', 'summary', 'group', 'variant', 'parent', 'continued_by', 'angle', 'mode', 'plan_first')}
                    | {'steps': len(run.get('script') or []), 'guards': run.get('guards') or [], 'kind': run.get('kind') or 'agent', 'thread': run.get('thread') or '', 'agent': run.get('agent') or '',
                       'undone': bool((run.get('applied') or {}).get('undone'))})   # a Chat change taken back out of the draft (audit CU-016)
    rows.sort(key=lambda row: row.get('variant') or 0)   # variants of one ask keep their order (1, 2, 3) within the newest-first list
    rows.sort(key=lambda row: row.get('created') or '', reverse=True)
    return rows


_SEEN: dict = {}   # run file -> ((time, size), what waiting() needs of it): a finished run is read once


def waiting(root) -> dict:
    """The proposals a person still has to apply or reject, per model file of the User Library: {source_path: {count, newest}} (the pill
    beside the file in the library). A proposal on a file that is no longer there is not counted."""
    root, found = Path(root).resolve(), {}
    files = list((root / 'User Library').glob('/'.join(('*', *FOLDER, '*.json'))))
    if len(_SEEN) > len(files) + 500:   # runs that were deleted are not kept in memory for ever (HB-020)
        for gone in set(_SEEN) - set(files):
            _SEEN.pop(gone, None)
    for path in files:
        try:
            facts = path.stat()
            stamp, held = (facts.st_mtime_ns, facts.st_size), _SEEN.get(path)
            if held is None or held[0] != stamp:
                run = json.loads(path.read_text(encoding='utf-8'))
                held = _SEEN[path] = (stamp, (run.get('status'), str(run.get('source_path') or ''), str(run.get('created') or ''), str(run.get('id') or '')))
        except (OSError, ValueError, AttributeError):
            continue
        status, source_path, created, run_id = held[1]
        if status == 'proposed':
            found.setdefault(source_path, []).append((created, run_id))
    return {source_path: {'count': len(rows), 'newest': max(rows)[1]} for source_path, rows in found.items() if source_path and (root / source_path).is_file()}


def move(run: dict, event: str, *, by_person: bool = False, note: str = '') -> dict:
    """Change the run's state through the lifecycle, which refuses anything that is not allowed from here."""
    from mtstudio.studio import studio_agent_runs
    run['status'] = studio_agent_runs.transition(run['status'], event, by_person=by_person)
    run['history'].append({'at': now(), 'event': event, 'by': 'person' if by_person else 'agent', **({'note': note} if note else {})})
    return run


def process_alive(pid) -> bool:
    """Whether a process runs, without touching it (os.kill on Windows would end it)."""
    try:
        pid = int(pid or 0)
    except (TypeError, ValueError):
        return False
    if pid <= 0:
        return False
    if os.name != 'nt':
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False
    import ctypes
    handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)   # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return False
    code = ctypes.c_ulong()
    ok = ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
    ctypes.windll.kernel32.CloseHandle(handle)
    return bool(ok) and code.value == 259   # STILL_ACTIVE


def headless_alive(run: dict) -> bool:
    """Is a command-line run (harness/run_cli.py) on this computer still working on it?"""
    held = run.get('headless') if isinstance(run.get('headless'), dict) else {}
    return bool(held.get('pid')) and process_alive(held['pid'])


def close_helper(root, project: str, run_id: str, *, answer: str = '', error: str = '', evidence: list | None = None, steps: int = 0,
                 seconds: float = 0.0, stopped: bool = False) -> dict:
    """End a helper run left open by record_helper(open_=True): answered, failed with the reason, or cancelled (a person stopped it)."""
    release(run_id)
    run = read(root, project, run_id)
    run.update(answer=str(answer or '')[:1500], summary=str(answer or '')[:1500], evidence=list(evidence or [])[:12], ok=bool(answer) and not error and not stopped,
               usage={'edit_steps': 0, 'tool_calls': int(steps or 0), 'seconds': round(float(seconds or 0), 1)}, progress=1.0)
    if run['status'] == 'running':
        if stopped:
            move(run, 'cancel', note='a person stopped the helper')
            run['message'] = 'Stopped by a person: what it built so far went back to the agent that asked'
        elif run['ok']:
            move(run, 'report')
            run['message'] = 'Built its piece for the agent that asked'
        else:
            move(run, 'error', note=str(error or 'no answer')[:300])
            run['message'] = str(error or 'The helper built nothing')[:300]
    _write(_path(root, project, run_id), run)
    try:
        cancel_marker(root, project, run_id).unlink(missing_ok=True)
    except OSError:
        pass
    return run


def cancel_marker(root, project: str, run_id: str) -> Path:
    """The file a command-line run checks between model turns: there, a person asked it to stop."""
    return _path(root, project, run_id).with_suffix('.cancel')


def foreign_owner(run: dict) -> dict | None:
    """The other process (another Studio on the same library, or a command-line run) that owns a working run, while it still runs; None when
    this process owns it, nobody is recorded, or the owner is gone. A run owned on another computer is taken as alive: nothing here can tell."""
    owner = run.get('owner') if isinstance(run.get('owner'), dict) else {}
    pid = owner.get('pid')
    if not pid or (pid == OWNER['pid'] and owner.get('host') == HOST and owner.get('started') == OWNER['started']):
        return None
    if owner.get('host') and owner.get('host') != HOST:
        return owner
    if not process_alive(pid):
        return None
    started, now_started = owner.get('started'), _process_started(pid)
    if started and now_started and abs(float(started) - now_started) > 2:   # the pid now belongs to a later process: the owner is gone
        return None
    return owner


class RunCancel:
    """What DesignAgent.work reads as its job for one run: cancelled when its whole job is, or when a person cancelled this run alone (its
    cancel marker). One variant of an ask can be stopped without the others (audit AW-002), and a Studio that does not hold the job can ask
    the one that does (AW-003)."""

    def __init__(self, root, project: str, run_id: str, job=None):
        self.job, self.marker = job, cancel_marker(root, project, run_id)

    @property
    def cancelled(self) -> bool:
        return bool(self.job is not None and self.job.cancelled) or self.marker.is_file()

    def clear(self) -> None:
        try:
            self.marker.unlink(missing_ok=True)
        except OSError:
            pass

    def __getattr__(self, name):
        return getattr(self.job, name)


def cancel_requested(root, run: dict) -> bool:
    """Has a person asked a working run to stop (it stops after the model turn it is in)?"""
    if run.get('status') not in WORKING:
        return False
    try:
        if cancel_marker(root, run['project'], run['id']).is_file():
            return True
    except (KeyError, ValueError):
        return False
    from mtstudio.harness import jobs
    try:
        return jobs.MANAGER.get(run.get('job') or '').cancelled
    except ValueError:
        return False


def _alive(run: dict) -> bool:
    """Is a thread in this process, a command-line run, or another Studio on this library still working on the run?"""
    if run.get('id') in _LIVE:   # a thread outside the job manager is building it (start_step_build)
        return True
    if headless_alive(run):   # python -m mtstudio.harness.run_cli, perhaps from the GPU queue
        return True
    if foreign_owner(run):   # another Studio's run: only that Studio can tell whether its thread still works (audit AW-003)
        return True
    if _just_made_here(run):   # made by this process a moment ago: its job id may not be saved yet (HB-008)
        return True
    from mtstudio.harness import jobs
    try:
        return jobs.MANAGER.get(run.get('job') or '').status not in jobs.FINAL
    except ValueError:
        return False


JUST_MADE_SECONDS = 60


def _just_made_here(run: dict) -> bool:
    owner = run.get('owner') or {}
    if run.get('status') != 'queued' or owner.get('pid') != OWNER['pid'] or owner.get('host') != OWNER['host'] or run.get('job'):   # between create and the job's id
        return False
    try:
        made = datetime.fromisoformat(str(run.get('created') or ''))
    except ValueError:
        return False
    return (datetime.now(timezone.utc) - made).total_seconds() < JUST_MADE_SECONDS


# ---- archive and export (PG-022) --------------------------------------------------------------------------------------------------------
ARCHIVE = 'archive'   # under the runs folder: kept, out of the list


def archive(root, project: str, run_id: str, back: bool = False) -> dict:
    """Move a finished run (and its activity feed) out of the list into runs/archive, or with `back` into the list again."""
    home = folder(root, project)
    store = home / ARCHIVE
    source_dir, target_dir = (store, home) if back else (home, store)
    path = source_dir / _path(root, project, run_id).name
    if not path.is_file():
        raise ValueError('That run is not ' + ('archived.' if back else 'in the list.'))
    if not back:
        run = read(root, project, run_id)
        if run['status'] in WORKING:
            raise ValueError('The run is still working: stop it first.')
    target_dir.mkdir(parents=True, exist_ok=True)
    for name in (path.name, path.with_suffix('.activity.jsonl').name):
        if (source_dir / name).is_file():
            os.replace(source_dir / name, target_dir / name)
    return {'id': run_id, 'archived': not back}


def archived(root, project: str) -> list[dict]:
    """The archived runs, newest first: id, task, model, status, created."""
    rows = []
    for path in sorted((folder(root, project) / ARCHIVE).glob('*.json'), reverse=True):
        try:
            run = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        rows.append({key: run.get(key) for key in ('id', 'task', 'model', 'status', 'created', 'source_path')})
    return rows


def export(root, project: str, run_id: str) -> dict:
    """One run as one JSON: the run file, its activity feed, and the model text before and after (PG-022)."""
    from mtstudio.harness import run_activity
    run = read(root, project, run_id)
    found = run_activity.read_events(run_activity.run_path(root, project, run_id), 0)
    return {'run': run, 'activity': found.get('events') or [], 'before': run.get('base_source'), 'after': (run.get('proposal') or {}).get('source') or run.get('proposed_source'),
            'exported': now()}


def recover(root, project: str) -> int:
    """Runs marked as working whose thread is gone (the Studio restarted) are marked failed, so nothing looks alive. A run whose job is still going is left alone."""
    lost = 0
    for path in folder(root, project).glob('*.json'):
        with _lock(path):
            try:
                run = _retry(lambda: json.loads(path.read_text(encoding='utf-8')))
            except (OSError, ValueError):
                continue
            if run.get('status') in {'queued', 'running', 'checking', 'waiting'} and not _alive(run):
                run['status'], run['message'] = 'failed', 'The Studio restarted while this run was working.'
                if run.get('kept_script') and not run.get('script'):   # the steps it had made, kept as it went: Continue starts from them (HB-012)
                    run['script'] = run.pop('kept_script')
                    run['message'] += f' Its {len(run["script"])} steps were kept: Continue starts from them.'
                run['history'].append({'at': now(), 'event': 'lost', 'by': 'system'})
                save(root, run)
                lost += 1
    return lost


def cancel_queued(root, project: str, run_id: str) -> dict:
    """A run that never started (its job was cancelled while queued) must not stay `queued` for ever: move it to cancelled."""
    with _lock(_path(root, project, run_id)):
        run = read(root, project, run_id)
        if run['status'] == 'queued':
            move(run, 'cancel')
            run['message'] = 'Cancelled before it started'
            save(root, run)
        return run


def apply(root, project: str, run_id: str, by: str) -> dict:
    """A person accepts the proposal: replay its edit script on the live file, save, and record a version. All or nothing."""
    with _lock(_path(root, project, run_id)):   # apply and reject cannot both succeed: whichever comes second sees the first one's result
        done = _apply_locked(root, project, run_id, by)
    drop_scratch(root, done)
    if done.get('group'):   # one variant chosen: the others were measured on the same base and cannot both be right
        from mtstudio.harness import variants
        done['superseded'] = variants.supersede(root, project, done, by)
        save(root, done)
    return done


def scratch(root, project: str, run_id: str) -> dict:
    """Put a proposal's result in a scratch model next to the project's files, to explore in the whole Studio before deciding.

    The steps are replayed on the model as it is now and written to `scratch/<Name>_try_<id>.mt` under a new name (so it does not clash with the real one). Nothing
    changes in the real model; the copy is deleted when the proposal is applied or rejected, and a person can delete it any time like any other file."""
    from mtstudio.harness.draft import Draft
    from mtstudio.harness.drawing_draft import is_drawing_source
    from mtstudio.language.mt_source_document import read_source
    with _lock(_path(root, project, run_id)):
        run = read(root, project, run_id)
        if not (run['script'] or run.get('proposed_source')) or run['status'] not in {'proposed', 'failed', 'cancelled', 'merged'}:
            raise ValueError('A copy is made from a proposal, an applied one, or the steps of a run that stopped.')
        path = Path(root).resolve() / run['source_path']
        current = read_source(path) if path.is_file() else (run.get('base_source') or '')
        if is_drawing_source(current):
            raise ValueError('A drawing is reviewed on its sheet: a scratch copy is for models.')
        draft, failed = _result_on(root, run, current, Draft)
        if (failed or run['status'] == 'merged') and run.get('base_source'):   # another proposal (or this one) was applied since: replay on what the agent started from, so proposals stay comparable
            draft, failed = _result_on(root, run, run['base_source'], Draft)
        if failed:
            raise ValueError(f'The model has changed since the agent worked and {len(failed)} step(s) no longer apply, so there is nothing to copy.')
        header = re.search(r'^(\s*MT\s+)(\w+)', draft.source, re.M)
        if not header:
            raise ValueError('The model has no MT header to rename.')
        name = f'{header.group(2)}_{_who(run)}{run_id[-3:]}'   # named after the agent, so copies of several agents' proposals side by side say whose each is
        text = draft.source[:header.start(2)] + name + draft.source[header.end(2):]
        target = briefs.project_folder(Path(root), project) / 'scratch' / f'{name}.mt'
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding='utf-8', newline='\n')
        run['scratch'] = target.relative_to(Path(root).resolve()).as_posix()
        save(root, run)
    return run


def _who(run: dict) -> str:
    """A short name part for the agent that made a run: `muse_ember_` from 'outside: opencode · muse-ember-1.1', `qwen3_8_` from 'qwen3.8:27b', `try_` when nothing says."""
    model = str(run.get('model') or '').removeprefix('outside:').strip()
    model = model.rsplit('·', 1)[-1].strip() or model
    model = model.split(':', 1)[0].split('/')[-1]
    words = re.findall(r'[a-z]+[0-9]*|[0-9]+', model.lower())
    words = [word for word in words if word not in {'free', 'latest', 'preview'}][:2]
    return ('_'.join(words) + '_') if words else 'try_'


def _result_on(root, run: dict, current: str, cls):
    """The run's result on the model as it is now: its edit script replayed, or for a Chat change that had no Studio commands, its proposed
    text, which holds only on the very text it was made on. Returns the draft and the steps that no longer apply."""
    if run.get('script') or not run.get('proposed_source'):
        return cls.replay(root, run['source_path'], current, run['script'])
    from mtstudio.language.mt_source_document import content_hash
    draft = cls(root, run['source_path'], current)
    if content_hash(current) != run.get('base_hash'):
        return draft, [{'summary': 'The change written in the Chat', 'command': 'text',
                        'error': 'it was made on another version of the file and has no steps that can be replayed on this one'}]
    draft.source = run['proposed_source']
    return draft, []


def drop_scratch(root, run: dict) -> None:
    """Delete a run's scratch copy, if it made one: the proposal has been decided."""
    relative = run.get('scratch') or ''
    if not relative:
        return
    target = (Path(root).resolve() / relative).resolve()
    scratch_folder = (Path(root).resolve() / 'User Library' / run['project'] / 'scratch').resolve()
    if scratch_folder in target.parents:   # only ever a file in this project's scratch folder
        target.unlink(missing_ok=True)


def freshness(root, run: dict) -> dict:
    """Is the model still the one a proposed run was made on? A proposal's verdicts were measured on that base: if the file has changed, they are old."""
    from mtstudio.language.mt_source_document import content_hash, read_source
    if run.get('status') != 'proposed':
        return {'stale': False}
    try:
        now = content_hash(read_source(Path(root).resolve() / run['source_path']))
    except OSError:
        return {'stale': True, 'base': str(run.get('base_hash'))[:7], 'now': 'missing'}
    return {'stale': now != run.get('base_hash'), 'base': str(run.get('base_hash'))[:7], 'now': str(now)[:7]}


def remeasure(root, project: str, run: dict, draft, drawing: bool) -> dict:
    """Measure a run's steps on the model as it is now: the rebased draft against the brief and the run's objective, and the model itself as the baseline.

    A requirement that passes on the model today must still pass with the steps on it, and a must that the run promised (it passed in the run's own `after`) must pass
    now. The run's objective is judged the same way: improved over today's model, with the held measurements held. Returns the numbers either way."""
    from mtstudio.harness import brief as briefs
    from mtstudio.harness import objective as objectives
    from mtstudio.harness import verification
    from mtstudio.harness.drawing_draft import DrawingDraft
    from mtstudio.harness.draft import Draft
    baseline = (DrawingDraft if drawing else Draft)(root, run['source_path'], draft.base)
    brief = briefs.read(root, project)['brief']
    rows, problems = [], []
    promised = {row['id']: row['verdict'] for row in (run.get('after') or {}).get('verdicts', [])}
    if brief['requirements']:
        then, now = verification.verify_brief(brief, baseline.context()), verification.verify_brief(brief, draft.context())
        was = {row['id']: row['verdict'] for row in then['verdicts']}
        for row in now['verdicts']:
            rows.append({'id': row['id'], 'title': row['title'], 'priority': row['priority'], 'model_now': was.get(row['id']), 'with_steps': row['verdict'], 'run_said': promised.get(row['id']),
                         'value': row.get('value'), 'unit': row.get('unit')})
            if was.get(row['id']) == 'pass' and row['verdict'] != 'pass':
                problems.append(f'{row["id"]} ({row["title"]}) passes on the model as it is now and is {row["verdict"]} with these steps on it.')
            elif row['priority'] == 'must' and promised.get(row['id']) == 'pass' and row['verdict'] != 'pass':
                problems.append(f'{row["id"]} ({row["title"]}) passed when the agent worked and is {row["verdict"]} now.')
    goal = run.get('objective')
    objective = []
    if goal:
        objective = objectives.check(goal, objectives.snapshot(goal, baseline.context()), objectives.snapshot(goal, draft.context()))
        problems += [row['message'] for row in objective if row['level'] == 'fail']
    return {'ok': not problems, 'rows': rows, 'objective': objective, 'problems': problems, 'at': now_text(), 'summary': 'Still holds on the model as it is now.' if not problems else ' '.join(problems[:3])}


def now_text() -> str:
    return now()


def recheck(root, project: str, run_id: str) -> dict:
    """Measure a proposed run on the model as it is now and keep the result with the run, so a person sees it beside Apply. Changes no model."""
    with _lock(_path(root, project, run_id)):
        from mtstudio.harness.draft import Draft
        from mtstudio.harness.drawing_draft import DrawingDraft, is_drawing_source
        from mtstudio.language.mt_source_document import read_source
        run = read(root, project, run_id)
        if run['status'] != 'proposed':
            raise ValueError(f'Only a proposed run can be re-checked; this one is {run["status"]}.')
        current = read_source(Path(root).resolve() / run['source_path'])
        drawing = is_drawing_source(current)
        draft, failed = _result_on(root, run, current, DrawingDraft if drawing else Draft)
        if failed:
            run['recheck'] = {'ok': False, 'rows': [], 'objective': [], 'at': now(), 'problems': [f'{row["summary"] or row["command"]}: {row["error"]}' for row in failed],
                              'summary': f'{len(failed)} step(s) no longer apply to the model as it is now.'}
        else:
            run['recheck'] = remeasure(root, project, run, draft, drawing)
        return save(root, run)


def _apply_locked(root, project: str, run_id: str, by: str) -> dict:
    from mtstudio.harness.draft import Draft, fingerprint
    from mtstudio.harness.drawing_draft import DrawingDraft, is_drawing_source
    from mtstudio.language.mt_source_document import content_hash, read_source
    from mtstudio.studio.studio_source_editing import save_source
    from mtstudio.studio.studio_versions import checkpoint_after_save
    run = read(root, project, run_id)
    if run['status'] != 'proposed':
        raise ValueError(f'Only a proposed run can be applied; this one is {run["status"]}.')
    from mtstudio.harness import history
    run['history_note'] = history.ensure(root, project)   # the project as it is now becomes a version first, so the change can be undone
    path = Path(root).resolve() / run['source_path']
    current = read_source(path)
    drawing = is_drawing_source(current)
    draft, failed = _result_on(root, run, current, DrawingDraft if drawing else Draft)
    if failed:
        steps = '; '.join(f'{row["summary"] or row["command"]}: {row["error"]}' for row in failed[:3])
        raise ValueError(f'The model has changed since the agent worked and {len(failed)} step(s) no longer apply, so nothing was changed. {steps}')
    plans = run.get('bindings') or []
    if draft.source == current and not plans:
        raise ValueError('Applying these steps would not change the model: they are already in it.')
    rebased = content_hash(current) != run['base_hash']
    if rebased and draft.source != current:   # the verdicts the person approved were measured on the old base: measure the result that would actually be saved
        measured = remeasure(root, project, run, draft, drawing)
        run['recheck'] = measured
        if not measured['ok']:
            save(root, run)
            raise ValueError('The model changed since the agent worked, and on the model as it is now this proposal no longer holds, so nothing was changed. ' + ' '.join(measured['problems'][:4]))
    from mtstudio.harness import protected
    rules = protected.read(root, project)
    if rules and draft.source != current:   # a person may have added a rule since the agent started: the rebased result is held to it
        found = protected.violations(draft.diff(), rules)
        if found:
            raise ValueError('The rules have changed since the agent worked, so nothing was changed. ' + protected.message(found))
    if drawing:
        from mtstudio.studio.studio_drawings import parse_drawing
        if parse_drawing(current)['descriptor'].get('status') == 'released':
            raise ValueError('The drawing has been released since the agent worked: a released drawing is changed by a person, as a new revision.')
    if draft.source != current:   # the project's before_apply hooks: one set to block refuses, the rest only warn (harness/automations.py)
        from mtstudio.harness import automations
        hooked = automations.before_apply(root, run['source_path'], current, draft.source, what='proposal')
        blocked = [row['message'] for row in hooked if row['level'] == 'fail']
        if blocked:
            raise ValueError(f'{blocked[0]} Nothing was changed.')
        run['hook_warnings'] = [row['message'] for row in hooked if row['level'] == 'warn']
    from mtstudio.documents import bind as citations
    for plan in plans:   # the planned citations are checked again against today's documents before anything is written
        try:
            citations.bind(root, project, plan['receipt'], plan['element'], proposed=False, dry=True, by=by)
        except ValueError as error:
            raise ValueError(f'The cited value for {plan["element"]} no longer holds, so nothing was changed: {error}') from error
    for plan in plans:   # the citations first: they can be repeated without harm, so a failure here leaves the model untouched and the run still proposed
        citations.bind(root, project, plan['receipt'], plan['element'], proposed=False, dry=False, by=by)
    if draft.source != current:
        if drawing:   # a drawing is saved by its own writer, which also refuses a release that does not pass the redraw test
            from mtstudio.studio.studio_drawings import _hash, save_drawing
            save_drawing(root, run['source_path'], draft.source, _hash(current))
        else:
            save_source(root, run['source_path'], draft.source, content_hash(current))
    version = checkpoint_after_save(root, run['source_path']) if draft.source != current else ''
    if draft.source != current:
        try:   # applying is a save: the project's automations run as after any save
            from mtstudio.harness import automations
            automations.after_save(root, run['source_path'])
        except Exception:   # noqa: BLE001
            pass
    move(run, 'merge', by_person=True)
    run['applied'] = {'by': (by or 'A person')[:80], 'at': now(), 'version': version or '', 'rebased': rebased, 'revision': fingerprint(draft.source), 'bindings': [f"{plan['element']} <- {plan['receipt']}" for plan in plans]}
    run['message'] = 'Applied to the model' + (f' and {len(plans)} cited value(s) recorded' if plans else '') + (' (the model had changed meanwhile; the edits were merged onto it)' if run['applied']['rebased'] else '')
    if run.get('hook_warnings'):
        run['message'] += '. ' + run['hook_warnings'][0]
    return save(root, run)


def reject(root, project: str, run_id: str, by: str, reason: str = '') -> dict:
    with _lock(_path(root, project, run_id)):
        run = read(root, project, run_id)
        move(run, 'reject', by_person=True, note=(reason or '')[:300])
        run['message'] = 'Rejected' + (f': {reason.strip()[:200]}' if reason.strip() else '')
        run['applied'] = {'by': (by or 'A person')[:80], 'at': now(), 'rejected': True}
        saved = save(root, run)
    drop_scratch(root, saved)
    drop_created(root, saved)
    return saved


def drop_created(root, run: dict, *, record: bool = True) -> list[str]:
    """Take back the files an agent made for a proposal that was rejected (file tools: a new part, an assembly, an extracted class): each one
    only if it is still exactly as the agent made it and no other file of the library uses its class. Returns the paths removed."""
    from mtstudio.studio.studio_new_model import _used_elsewhere
    removed = []
    base = Path(root).resolve()
    for row in run.get('made_files') or []:
        target = (base / str(row.get('path') or '')).resolve()
        project = (base / 'User Library' / run['project']).resolve()
        if project not in target.parents or not target.is_file() or target.suffix != '.mt':
            continue
        if target.read_text(encoding='utf-8').replace('\r\n', '\n') != str(row.get('text') or '').replace('\r\n', '\n'):
            continue      # a person (or another proposal) has changed it since: it is theirs now
        if _used_elsewhere(base, target.stem, target):
            continue
        target.unlink()
        removed.append(row['path'])
    if removed and record:
        run['removed_files'] = removed
        save(root, run)
    return removed


def stamp(started: float) -> float:
    return round(time.monotonic() - started, 1)


# ---- telling a working run something (the live build card: hybrid building) ----------------------------------------------------------

TOLD_MAX = 20


def told_path(root, project: str, run_id: str) -> Path:
    return _path(root, project, run_id).with_suffix('.told.jsonl')


def tell(root, project: str, run_id: str, text: str, picks: list | None = None) -> dict:
    """A person's words (and what they picked) for a run while it works: the agent reads them before its next model turn."""
    run = read(root, project, run_id)
    if run['status'] not in WORKING:
        raise ValueError(f'This run is {run["status"]}: it is not working any more.')
    words = ' '.join(str(text or '').split())[:1200]
    clean = []
    for item in (picks if isinstance(picks, list) else [])[:6]:
        if isinstance(item, dict) and isinstance(item.get('at_mm'), list) and len(item['at_mm']) == 3:
            clean.append({'kind': str(item.get('kind') or 'point')[:10], 'at_mm': [float(v) for v in item['at_mm']],
                          **({'normal': [float(v) for v in item['normal']]} if isinstance(item.get('normal'), list) and len(item['normal']) == 3 else {})})
    if not words and not clean:
        raise ValueError('Say something to the agent, or point at something.')
    file = told_path(root, project, run_id)
    with _lock(file):   # take_told reads and clears under the same lock, so a message is never lost between the two (HB-019)
        with file.open('a', encoding='utf-8') as out:
            out.write(json.dumps({'at': now(), 'text': words, 'picks': clean}) + '\n')
    return {'ok': True, 'id': run_id}


def take_told(root, project: str, run_id: str) -> list[dict]:
    """What people told the run since it last looked (then cleared)."""
    file = told_path(root, project, run_id)
    if not file.exists():
        return []
    try:
        with _lock(file):
            lines = file.read_text(encoding='utf-8').splitlines()
            file.unlink()
    except OSError:
        return []
    rows = []
    for line in lines[-TOLD_MAX:]:
        try:
            rows.append(json.loads(line))
        except ValueError:
            continue
    return rows
