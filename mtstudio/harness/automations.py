"""Automations: work the harness does on its own when something happens in a project.

The first was built in: verify the Brief when a model is saved (`verify_on_save`). Since 2026-12-09 a person can also write their own
**workflows**, and a plugin can bring some:

    {"id": "lint-on-save", "name": "Lint on save", "description": "...", "enabled": true,
     "trigger": "save" | "manual" | "schedule",   "model": "Block.mt" ('' = any model of the project; needed for a schedule),
     "every_minutes": 60 (schedule only),
     "steps": [{"check": "model.lint"}, {"check": "brief.verify"}, {"check": "geometry.mass", "args": {...}},
               {"command": "parameter.edit", "params": {"name": "width", "default": "40 mm"}}]}

A step is either a **check** (the Brief, `brief.verify`, or any evaluator of the harness, as the Brief's checks name them) or a **command**
(any of the Studio's editing commands, the plugin commands included: the same list a draft and an agent run use, `draft.editing_commands`).
Steps run in order. Commands are applied to a **draft** (harness/draft.py), never to the file, and a check after a command measures the
draft. When the commands changed the model, the result becomes a **proposal** (a run of kind 'automation' on Agents > Proposals), checked
against the project's rules like every change an assistant makes (harness/guards.py); only a person applies it. So an automation never
changes a model on its own. While one of its proposals waits for a person, the same automation makes no other proposal for that file.

A step may also be a **mission tonight**: `{"mission": "tonight", "task": "...", "model": "" (the agent model), "steps": 12, "minutes": 10}`.
It queues one design-agent run on the model through the GPU queue's night window (`tools/gpu_queue.py run --night ... -- python -m
mtstudio.harness.run_cli ...`, harness/run_cli.py): the run starts between 23:00 and 07:00 when the GPUs are free, and ends as a proposal
on Agents > Proposals like any agent run. While one is waiting or running for the automation and model, it is not queued again. The queue's
id and state, and the run's id once it has one, show in the log.

**Hooks** (2026-12-09) are workflows on three more triggers, written by a person the same way:

- `before_apply`: a Chat change or a proposal is about to go into the draft or the file. Its steps are checks only, measured on the text
  that would go in, and it says what a failed check does: `"on_fail": "warn"` (the change goes ahead; a notice names the check) or
  `"block"` (the change is refused with the reason, as a guard refusal is). All before_apply hooks together get HOOK_SECONDS; a check that
  errors, or is not reached in time, only ever warns. Called through guards.check_apply (the Chat's /api/harness/guard) and runs.apply.
- `after_save`: after a model is saved, like `save` (kept for files that have it).
- `after_run`: after a design-agent run on a model of the project finishes (proposed, failed or stopped), once per run.

Every hook run is one entry in the log, like any automation.

`<project>/harness/automations.json` holds what a person set:

    {"verify_on_save": true, "workflows": [...], "plugins": {"mt.checks/lint-on-save": true}}

Nothing an agent calls writes it (the Studio window's routes only). A plugin's automations (plugin.json "automations") are offered in every
project while the plugin is on, each off until a person switches it on for a project. `harness/automations-log.json` keeps a short history
that the Agentic Automations page shows.
"""
from __future__ import annotations

import json
import os
import re
import tempfile
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from mtstudio.harness import brief as briefs
from mtstudio.harness.guards import project_of
from mtstudio.harness.runs import _retry

FILE = ('harness', 'automations.json')
LOG = ('harness', 'automations-log.json')
SCHEDULE = ('harness', 'automations-schedule.json')   # when each scheduled workflow last fired: kept apart from the short log (audit AW-008)
CLOCK = '.automations-clock.json'   # in the User Library: which Studio's clock fires the schedules (audit AW-009)
CLOCK_LEASE = 180.0   # seconds: a clock that has not ticked for this long is taken over
KEEP = 40
KNOWN = {'verify_on_save': False}
TRIGGERS = {'save': 'When a model of the project is saved', 'manual': 'Only when you press Run now', 'schedule': 'Every so many minutes',
            'before_apply': 'Hook: before a Chat change or a proposal goes in (checks only)', 'after_save': 'Hook: after a model is saved',
            'after_run': 'Hook: after a design-agent run finishes'}
SAVE_TRIGGERS = ('save', 'after_save')
ON_FAIL = ('warn', 'block')
HOOK_SECONDS = 20.0   # every before_apply hook of one change together; what is not done by then warns, never blocks
BRIEF_CHECK = 'brief.verify'
WORKFLOW_ID = re.compile(r'^[a-z][a-z0-9-]{0,40}$')
MAX_WORKFLOWS, MAX_STEPS = 30, 20
MINUTES = (5, 7 * 24 * 60)
MISSION = 'tonight'
MISSION_FOLDER = ('harness', 'missions')


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def _write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(dir=path.parent, prefix='.auto-', suffix='.tmp')
    try:
        with os.fdopen(handle, 'w', encoding='utf-8', newline='\n') as stream:
            json.dump(data, stream, indent=2)
        _retry(lambda: os.replace(name, path))      # a virus scanner or the page reading the old file: wait a moment
    finally:
        if os.path.exists(name):
            os.unlink(name)


def _path(root, project: str) -> Path:
    return briefs.project_folder(Path(root), project).joinpath(*FILE)


_THREAD_LOCKS: dict[str, threading.Lock] = {}
_THREAD_GUARD = threading.Lock()


class _FileLock:
    """A lock that holds across threads and across Studios on one library: a lock file made with O_EXCL beside `path`. A lock file older
    than `stale` seconds is taken as left by a process that died. Two writers of the log no longer lose an entry (audit AW-010)."""

    def __init__(self, path: Path, wait: float = 5.0, stale: float = 30.0):
        self.path, self.wait, self.stale = Path(str(path) + '.lock'), wait, stale
        with _THREAD_GUARD:
            self.thread = _THREAD_LOCKS.setdefault(str(self.path).lower(), threading.Lock())

    def __enter__(self):
        if not self.thread.acquire(timeout=self.wait):
            raise TimeoutError(f'{self.path.name} is held by another thread')
        deadline = time.monotonic() + self.wait
        self.path.parent.mkdir(parents=True, exist_ok=True)
        while True:
            try:
                os.close(os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
                return self
            except FileExistsError:
                try:
                    if time.time() - self.path.stat().st_mtime > self.stale:
                        self.path.unlink(missing_ok=True)
                        continue
                except OSError:
                    pass
                if time.monotonic() > deadline:
                    self.thread.release()
                    raise TimeoutError(f'{self.path.name} is held by another Studio') from None
                time.sleep(0.02)
            except OSError:
                self.thread.release()
                raise

    def __exit__(self, *exc):
        try:
            self.path.unlink(missing_ok=True)
        finally:
            self.thread.release()
        return False


def _raw(root, project: str) -> dict:
    """The file as saved ({} when there is none). Raises ValueError when it is damaged."""
    path = _path(root, project)
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError) as error:
        raise ValueError(f'The automations file is damaged ({error}); everything is off until it is fixed.') from None
    if not isinstance(data, dict):
        raise ValueError('The automations file is damaged (it is not an object); everything is off until it is fixed.')
    return data


def _save_raw(root, project: str, data: dict) -> None:
    path = _path(root, project)
    if path.is_file():
        try:
            _raw(root, project)
        except ValueError:   # a damaged file is kept beside the new one, never silently lost
            path.replace(path.with_name('automations.damaged.json'))
    _write_json(path, data)
    if data.get('verify_on_save') or any(row.get('enabled') for row in data.get('workflows') or []) or any((data.get('plugins') or {}).values()):
        from mtstudio.harness import history   # work that runs on its own needs the history to go back to
        history.ensure(root, project)


def read(root, project: str) -> dict:
    """The project's built-in switches (all off when it has none). A damaged file reads as all off and says so."""
    out = {**KNOWN, 'problem': ''}
    try:
        data = _raw(root, project)
    except ValueError as error:
        out['problem'] = str(error) if 'damaged' in str(error) else ''   # not a project: all off, nothing to say
        return out
    out.update({key: bool(data.get(key, default)) for key, default in KNOWN.items()})
    return out


def write(root, project: str, settings: dict) -> dict:
    """A person's built-in switches. Only the Studio window's route calls this. The workflows in the file are kept."""
    if not isinstance(settings, dict):
        raise ValueError('Send the automations as an object.')
    unknown = set(settings) - set(KNOWN) - {'problem'}
    if unknown:
        raise ValueError(f'Unknown automation: {", ".join(sorted(unknown))}.')
    try:
        data = _raw(root, project)
    except ValueError:
        data = {}
    data.update({key: bool(settings.get(key, default)) for key, default in KNOWN.items()})
    _save_raw(root, project, data)
    return read(root, project)


# ----- what a step may be ---------------------------------------------------------------------------------------------------------
def _evaluators():
    from mtstudio.harness import builtin, evaluators  # noqa: F401  (builtin registers the evaluators)
    return evaluators


def catalog() -> dict:
    """What a workflow can be made of, for the form: the triggers, the checks (the Brief and every evaluator) and the editing commands."""
    from mtstudio.harness.draft import editing_commands
    evaluators = _evaluators()
    checks = [{'id': BRIEF_CHECK, 'label': 'Check the Brief', 'description': 'Measure the model against every requirement of the project\'s Brief; the verdicts of a saved model go to the evidence ledger.', 'args': {}}]
    checks += [{key: row[key] for key in ('id', 'label', 'description', 'args')} for row in evaluators.catalog()]
    commands = [{'id': key, 'summary': row['summary'], 'params': row['params']} for key, row in sorted(editing_commands().items())]
    return {'triggers': TRIGGERS, 'checks': checks, 'commands': commands}


def clean_step(step, *, known: dict | None = None) -> dict:
    """One step, cleaned. With `known` ({'checks': set, 'commands': set}) the check or command must exist now; without it only the shape is checked."""
    if not isinstance(step, dict) or sum(bool(step.get(kind)) for kind in ('check', 'command', 'mission')) != 1:
        raise ValueError('A step is either a check ({"check": id}), a command ({"command": id, "params": {...}}) or a mission ({"mission": "tonight", "task": ...}).')
    if step.get('mission'):
        return clean_mission(step)
    if step.get('check'):
        name = str(step['check'])
        args = step.get('args') or {}
        if not isinstance(args, dict):
            raise ValueError(f'Check {name}: args must be an object.')
        if known is not None:
            if name != BRIEF_CHECK and name not in known['checks']:
                raise ValueError(f'There is no check {name}.')
            if name == BRIEF_CHECK and args:
                raise ValueError('Checking the Brief takes no arguments.')
            if name != BRIEF_CHECK:
                evaluators = _evaluators()
                evaluators._arguments(evaluators.get(name), args)   # raises with the evaluator's own words
        return {'check': name, 'args': args}
    name = str(step['command'])
    params = step.get('params') or {}
    if not isinstance(params, dict):
        raise ValueError(f'Command {name}: params must be an object.')
    if known is not None and name not in known['commands']:
        raise ValueError(f'{name} is not one of the Studio\'s editing commands (a read-only or unknown command cannot be a step).')
    return {'command': name, 'params': params}


def clean_mission(step: dict) -> dict:
    """A mission-tonight step: an agent task queued for the night on the automation's model."""
    from mtstudio.harness import runs
    if step.get('mission') != MISSION:
        raise ValueError(f'A mission step is {{"mission": "{MISSION}"}}: an agent run queued for the night.')
    task = ' '.join(str(step.get('task') or '').split())
    if not task:
        raise ValueError('Mission tonight: say what the agent should do.')
    if len(task) > runs.MAX_TASK:
        raise ValueError(f'Mission tonight: the task is longer than {runs.MAX_TASK} characters.')
    model = str(step.get('model') or '').strip()
    if len(model) > 80 or any(ch.isspace() for ch in model):
        raise ValueError('Mission tonight: that is not a model name.')
    try:
        steps = int(runs.DEFAULT_BUDGET['steps'] if step.get('steps') in (None, '') else step['steps'])
        minutes = int(runs.DEFAULT_BUDGET['seconds'] // 60 if step.get('minutes') in (None, '') else step['minutes'])
    except (TypeError, ValueError):
        raise ValueError('Mission tonight: the steps and minutes are whole numbers.') from None
    if not ((steps == 0 or 1 <= steps <= runs.MAX_STEPS) and (minutes == 0 or 1 <= minutes <= runs.MAX_SECONDS // 60)):
        raise ValueError(f'Mission tonight: 1 to {runs.MAX_STEPS} edit steps and 1 to {runs.MAX_SECONDS // 60} minutes, or 0 for no limit.')
    return {'mission': MISSION, 'task': task, 'model': model, 'steps': steps, 'minutes': minutes}


def known_steps() -> dict:
    from mtstudio.harness.draft import editing_commands
    return {'checks': set(_evaluators().REGISTRY), 'commands': set(editing_commands())}


def clean_workflow(raw, *, known: dict | None = None) -> dict:
    """A workflow, cleaned, or ValueError naming every problem found."""
    if not isinstance(raw, dict):
        raise ValueError('Send the automation as an object.')
    problems = []
    workflow_id = str(raw.get('id') or '')
    if not WORKFLOW_ID.fullmatch(workflow_id):
        problems.append('The id is lower case with dashes, such as lint-on-save.')
    name = ' '.join(str(raw.get('name') or '').split())[:80]
    if not name:
        problems.append('Give the automation a name.')
    trigger = raw.get('trigger') or 'manual'
    if trigger not in TRIGGERS:
        problems.append('The trigger is one of: ' + ', '.join(TRIGGERS) + '.')
    model = str(raw.get('model') or '').replace('\\', '/').strip().lstrip('/')
    if model and (not model.endswith('.mt') or '..' in model.split('/')):
        problems.append('The model is a .mt file of the project, such as Block.mt, or empty for any model.')
    minutes = 0
    if trigger == 'schedule':
        try:
            minutes = int(raw.get('every_minutes') or 0)
        except (TypeError, ValueError):
            minutes = 0
        if not MINUTES[0] <= minutes <= MINUTES[1]:
            problems.append(f'A schedule runs every {MINUTES[0]} to {MINUTES[1]} minutes.')
        if not model:
            problems.append('A scheduled automation needs the model it works on.')
    steps = raw.get('steps')
    if not isinstance(steps, list) or not steps:
        problems.append('Add at least one step.')
        steps = []
    if len(steps) > MAX_STEPS:
        problems.append(f'An automation has at most {MAX_STEPS} steps.')
    cleaned = []
    for number, step in enumerate(steps[:MAX_STEPS], 1):
        try:
            cleaned.append(clean_step(step, known=known))
        except ValueError as error:
            problems.append(f'Step {number}: {error}')
    on_fail = raw.get('on_fail') or 'warn'
    if trigger == 'before_apply':
        if any(not step.get('check') for step in cleaned):
            problems.append('A before-apply hook has checks only (a change about to go in is measured, not edited).')
        if on_fail not in ON_FAIL:
            problems.append('When a check fails, a before-apply hook either warns or blocks (on_fail "warn" or "block").')
    if problems:
        raise ValueError(' '.join(problems))
    return {'id': workflow_id, 'name': name, 'description': ' '.join(str(raw.get('description') or '').split())[:400], 'enabled': bool(raw.get('enabled')),
            'trigger': trigger, 'model': model, 'every_minutes': minutes, 'steps': cleaned, **({'on_fail': on_fail} if trigger == 'before_apply' else {})}


def edits_model(workflow: dict) -> bool:
    return any(step.get('command') or step.get('mission') for step in workflow.get('steps') or [])


# ----- the project's workflows and the plugins' ------------------------------------------------------------------------------------
def _plugin_automations(root) -> list[dict]:
    """The automations of every enabled plugin: [{..workflow, plugin, plugin_name, key}]."""
    try:
        from mtstudio.studio import studio_plugins
        rows = studio_plugins.discover(root)
    except Exception:   # noqa: BLE001  (a plugin problem never hides a project's own automations)
        return []
    found = []
    for row in rows:
        if not row.get('enabled'):
            continue
        for workflow in row.get('automations') or []:
            found.append({**workflow, 'plugin': row['id'], 'plugin_name': row['name'], 'key': f'{row["id"]}/{workflow["id"]}'})
    return found


def workflows(root, project: str) -> list[dict]:
    """The project's own workflows and the enabled plugins' ones, each with `key`, `source` ('project' | 'plugin') and `enabled` for this project."""
    try:
        data = _raw(root, project)
    except ValueError:
        return []   # a damaged file: everything is off (read() says so)
    rows = []
    for raw in data.get('workflows') or []:
        try:
            workflow = clean_workflow(raw)
        except ValueError as error:
            rows.append({'id': str((raw or {}).get('id') or '?') if isinstance(raw, dict) else '?', 'name': str((raw or {}).get('name') or 'A damaged automation') if isinstance(raw, dict) else 'A damaged automation',
                         'enabled': False, 'trigger': 'manual', 'model': '', 'every_minutes': 0, 'steps': [], 'description': '', 'problem': str(error), 'key': '', 'source': 'project'})
            continue
        rows.append({**workflow, 'key': workflow['id'], 'source': 'project', 'edits': edits_model(workflow)})
    switched = data.get('plugins') if isinstance(data.get('plugins'), dict) else {}
    for workflow in _plugin_automations(root):
        rows.append({**workflow, 'enabled': bool(switched.get(workflow['key'])), 'source': 'plugin', 'edits': edits_model(workflow)})
    return rows


def find(root, project: str, key: str) -> dict:
    for row in workflows(root, project):
        if row.get('key') and row['key'] == key:
            return row
    raise ValueError(f'There is no automation {key} in {project}.')


def save_workflow(root, project: str, raw) -> dict:
    """A person adds or changes one of the project's workflows (by id). Returns it cleaned."""
    workflow = clean_workflow(raw, known=known_steps())
    data = _raw(root, project)
    rows = [row for row in data.get('workflows') or [] if not (isinstance(row, dict) and row.get('id') == workflow['id'])]
    if len(rows) >= MAX_WORKFLOWS:
        raise ValueError(f'A project has at most {MAX_WORKFLOWS} automations.')
    order = [row.get('id') for row in data.get('workflows') or [] if isinstance(row, dict)]
    rows.insert(order.index(workflow['id']) if workflow['id'] in order else len(rows), workflow)
    data['workflows'] = rows
    _save_raw(root, project, data)
    return workflow


def remove_workflow(root, project: str, workflow_id: str) -> None:
    data = _raw(root, project)
    rows = [row for row in data.get('workflows') or [] if not (isinstance(row, dict) and row.get('id') == workflow_id)]
    if len(rows) == len(data.get('workflows') or []):
        raise ValueError(f'There is no automation {workflow_id} in {project}.')
    data['workflows'] = rows
    _save_raw(root, project, data)


def set_enabled(root, project: str, key: str, on: bool) -> dict:
    """Switch one automation on or off for the project: its own (by id) or a plugin's (by plugin id/automation id)."""
    row = find(root, project, key)
    data = _raw(root, project)
    if row['source'] == 'plugin':
        data['plugins'] = {**(data.get('plugins') if isinstance(data.get('plugins'), dict) else {}), key: bool(on)}
    else:
        data['workflows'] = [{**item, 'enabled': bool(on)} if isinstance(item, dict) and item.get('id') == key else item for item in data.get('workflows') or []]
    _save_raw(root, project, data)
    return find(root, project, key)


def state(root, project: str) -> dict:
    """Everything the Automations page reads; a queued mission's step carries the queue's state now, and the automation jobs queued or running now."""
    entries = log(root, project)
    for entry in entries:
        for step in entry.get('steps') or []:
            if step.get('kind') == 'mission' and isinstance(step.get('queue'), dict):
                step['queue'] = mission_state(root, project, step['queue'])
    return {'settings': read(root, project), 'workflows': workflows(root, project), 'log': entries, 'running': running_jobs(project)}


# ----- the log --------------------------------------------------------------------------------------------------------------------
def log(root, project: str) -> list[dict]:
    try:
        path = briefs.project_folder(Path(root), project).joinpath(*LOG)
        return json.loads(path.read_text(encoding='utf-8')).get('entries', []) if path.is_file() else []
    except (OSError, ValueError, AttributeError):
        return []


def _append(root, project: str, entry: dict) -> None:
    path = briefs.project_folder(Path(root), project).joinpath(*LOG)
    with _FileLock(path):   # read, add and write as one step: two jobs finishing together both keep their entry
        rows = [entry, *log(root, project)][:KEEP]
        _write_json(path, {'entries': rows})


def running_jobs(project: str) -> list[dict]:
    """The automation jobs of this project that are queued or running now, for the page's Cancel buttons (audit AW-012)."""
    from mtstudio.harness import jobs
    inside = f'User Library/{project}/'
    return [{**job.describe(), 'key': job.key} for job in list(jobs.MANAGER._jobs.values())
            if job.kind == 'automation' and job.status not in jobs.FINAL and inside in str(getattr(job, 'key', '') or '')]


def cancel(root, project: str, job: str = '', queue: str = '') -> str:
    """A person stops an automation job of this project, or a mission of it that waits in the GPU queue. Returns what was done."""
    from mtstudio.harness import jobs
    briefs.project_folder(Path(root), project)
    if job:
        if not any(row['id'] == job for row in running_jobs(project)):
            raise ValueError('That automation is not queued or running in this project.')
        jobs.MANAGER.cancel(job)
        return f'Cancelled {job}: a check that is running stops after its current step.'
    if not queue:
        raise ValueError('Say which job or queued mission to cancel.')
    ours = [step['queue'] for entry in log(root, project) for step in entry.get('steps') or []
            if step.get('kind') == 'mission' and isinstance(step.get('queue'), dict)]
    found = next((mission_state(root, project, row) for row in ours if row.get('id') == queue or mission_state(root, project, row).get('id') == queue), None)
    if found is None:
        raise ValueError(f'No mission of {project} was queued as {queue}.')
    if found.get('state') != 'waiting':
        raise ValueError(f'The mission {queue} is {found.get("state")}: only one still waiting can be cancelled here (a running one: cancel its run on Agents > Proposals).')
    import subprocess
    import sys
    from mtstudio.harness import run_cli
    done = subprocess.run([sys.executable, str(run_cli.QUEUE_SCRIPT), 'cancel', queue], capture_output=True, text=True, timeout=30, cwd=str(run_cli.REPO))
    if done.returncode != 0:
        raise ValueError((done.stderr or done.stdout or 'The GPU queue refused it.').strip()[:300])
    return f'Cancelled the mission {queue} in the GPU queue.'


# ----- running ----------------------------------------------------------------------------------------------------------------------
def verify_now(root, project: str, source_path: str) -> dict:
    """Measure the saved model against the Brief and keep the outcome in the log. Returns the log entry."""
    from mtstudio.harness import verification
    started = _now()
    try:
        report = verification.verify(root, project, source_path, record=True)
        verdicts = report.get('verdicts') or []
        summary = report.get('summary') if isinstance(report.get('summary'), dict) else {}   # verification.summarise: overall, explanation, counts
        counts = {name: value for name, value in (summary.get('counts') or {}).items() if value}
        failing = [f'{row["id"]} {row.get("title", "")}'.strip() for row in verdicts if row.get('verdict') == 'fail'][:6]
        entry = {'at': started, 'what': 'verify_on_save', 'source_path': source_path, 'ok': not counts.get('fail') and not counts.get('error'),
                 'overall': str(summary.get('overall') or ''), 'counts': counts, 'failing': failing,
                 'summary': str(summary.get('explanation') or (f'{len(verdicts)} requirement(s) checked' if verdicts else 'No requirement could be measured'))[:300]}
    except Exception as error:   # noqa: BLE001  (a failed check is logged, never raised into a save)
        entry = {'at': started, 'what': 'verify_on_save', 'source_path': source_path, 'ok': False, 'counts': {}, 'failing': [], 'summary': f'Could not verify: {error}'[:300]}
    _append(root, project, entry)
    return entry


def _brief_step(root, project: str, source_path: str, draft) -> dict:
    from mtstudio.harness import verification
    if not briefs.read(Path(root), project)['brief'].get('requirements'):
        return {'level': 'ok', 'summary': 'The Brief has no requirements yet: nothing to check.'}
    if draft is None:   # the saved model: recorded in the evidence ledger, as Verify does
        report = verification.verify(root, project, source_path, record=True)
    else:   # the automation's draft: measured, not recorded (it is not a model anyone saved)
        report = verification.verify_brief(briefs.read(Path(root), project)['brief'], draft.context(), verification.answers_of(Path(root), project))
    summary = report.get('summary') if isinstance(report.get('summary'), dict) else {}
    counts = {name: value for name, value in (summary.get('counts') or {}).items() if value}
    failing = [f'{row["id"]} {row.get("title", "")}'.strip() for row in report.get('verdicts') or [] if row.get('verdict') == 'fail'][:6]
    level = 'fail' if counts.get('fail') or counts.get('error') else 'warn' if summary.get('overall') == 'at_risk' else 'ok'
    return {'level': level, 'summary': str(summary.get('explanation') or 'The Brief was checked')[:300] + (f': {", ".join(failing)}' if failing else ''), 'counts': counts,
            'failed': bool(counts.get('fail')), **({'error': True} if counts.get('error') and not counts.get('fail') else {})}


def _evaluator_step(root, source_path: str, name: str, args: dict, draft, contexts: dict) -> dict:
    evaluators = _evaluators()
    key = draft.revision if draft is not None else 'saved'
    if key not in contexts:   # every check on the same text shares one build
        contexts[key] = draft.context() if draft is not None else evaluators.Context(root, source_path)
    rows = evaluators.run(name, contexts[key], args)
    statuses = {row['status'] for row in rows}
    findings = [item for row in rows for item in row.get('findings') or []]
    shown = []
    for row in rows[:4]:
        value = row.get('value')
        if value is None:
            continue
        shown.append(f'{row["quantity"]} {round(value, 4) if isinstance(value, float) else value}{(" " + row["unit"]) if row.get("unit") else ""}')
    if 'failed' in statuses:
        note = next((row['note'] for row in rows if row['status'] == 'failed'), '')
        return {'level': 'fail', 'summary': f'It could not run: {note}'[:300], 'error': True}
    if 'unavailable' in statuses:
        return {'level': 'warn', 'summary': f'Not available here: {next((row["note"] for row in rows if row["status"] == "unavailable"), "")}'[:300], 'error': True}
    if statuses == {'not_applicable'}:
        return {'level': 'ok', 'summary': f'Nothing to check: {rows[0].get("note") or "not applicable"}'[:300]}
    text = ', '.join(shown) or 'checked'
    if findings:
        first = findings[0]
        text += f'; {len(findings)} finding(s): {first.get("item", "")} {first.get("detail", "")}'.rstrip()
    return {'level': 'warn' if findings else 'ok', 'summary': text[:300], 'failed': bool(findings)}


def _waiting_proposal(root, project: str, key: str, source_path: str) -> str:
    from mtstudio.harness import runs
    for row in runs.listing(root, project):
        if row.get('kind') == 'automation' and row.get('status') == 'proposed' and row.get('source_path') == source_path:
            try:
                if runs.read(root, project, row['id']).get('automation') == key:
                    return row['id']
            except ValueError:
                continue
    return ''


def run_workflow(root, project: str, workflow: dict, source_path: str, *, trigger: str = 'manual', extra: dict | None = None) -> dict:
    """Run one workflow on one model: checks measure, commands edit a draft, and a changed draft becomes a proposal a person decides.
    Never writes the model. Returns the log entry (also appended to the log). `extra` goes into the entry (after_run: the run's id)."""
    from mtstudio.language.mt_source_document import read_source
    started = _now()
    key = workflow.get('key') or workflow['id']
    entry = {'at': started, 'what': key, 'name': workflow.get('name') or key, 'trigger': trigger, 'source_path': source_path, 'ok': True, 'overall': '',
             'counts': {}, 'failing': [], 'steps': [], 'proposal': '', 'summary': '', **(extra or {})}
    try:
        base = read_source(Path(root).resolve() / source_path)
    except OSError as error:
        entry.update(ok=False, summary=f'Could not read {source_path}: {error}'[:300])
        _append(root, project, entry)
        return entry
    draft, contexts, stopped = None, {}, ''
    for number, step in enumerate(workflow.get('steps') or [], 1):
        label = step.get('check') or step.get('command')
        try:
            if step.get('mission'):
                row = _mission_step(root, project, key, source_path, step)
            elif step.get('command'):
                if draft is None:
                    from mtstudio.harness.draft import Draft
                    draft = Draft(root, source_path, base)
                done = draft.apply(step['command'], step.get('params') or {})
                row = {'level': 'ok', 'summary': f'On a draft: {done.get("summary") or step["command"]}'[:300]}
            elif step['check'] == BRIEF_CHECK:
                row = _brief_step(root, project, source_path, draft if draft is not None and draft.script else None)
            else:
                row = _evaluator_step(root, source_path, step['check'], step.get('args') or {}, draft if draft is not None and draft.script else None, contexts)
        except Exception as error:   # noqa: BLE001  (a step that fails stops the workflow and is logged, never raised into a save)
            row = {'level': 'fail', 'summary': str(error)[:300]}
            if step.get('command'):
                stopped = f'Step {number} ({label}) failed, so the steps after it did not run and nothing was proposed.'
        entry['steps'].append({'step': number, 'kind': 'mission' if step.get('mission') else 'command' if step.get('command') else 'check', 'id': 'mission tonight' if step.get('mission') else label, **row})
        if stopped:
            break
    levels = [row['level'] for row in entry['steps']]
    entry['counts'] = {name: levels.count(level) for name, level in (('passed', 'ok'), ('warning', 'warn'), ('failed', 'fail')) if levels.count(level)}
    entry['failing'] = [f'step {row["step"]} {row["id"]}' for row in entry['steps'] if row['level'] == 'fail'][:6]
    entry['ok'] = 'fail' not in levels
    entry['overall'] = 'at_risk' if entry['ok'] and 'warn' in levels else ''
    notes = [stopped] if stopped else []
    if draft is not None and draft.script and not stopped:
        if draft.source == base:
            notes.append('The commands would not change the model: it already has these changes.')
        else:
            waiting = _waiting_proposal(root, project, key, source_path)
            if waiting:
                notes.append(f'A proposal from this automation ({waiting}) is still waiting on Agents > Proposals: apply or reject it first.')
            else:
                run = _propose(root, project, workflow, key, source_path, base, draft)
                entry['proposal'] = run['id']
                notes.append(('Proposed the change on Agents > Proposals; nothing is saved until you apply it.' if run['status'] == 'proposed'
                              else f'Not proposed: {run.get("message", "")}')[:300])
                if run['status'] != 'proposed':
                    entry['ok'] = False
    checked = sum(1 for row in entry['steps'] if row['kind'] == 'check')
    entry['summary'] = (' '.join(notes) or f'{checked} check(s) run' + (f', {entry["counts"].get("failed", 0)} failed' if entry['counts'].get('failed') else ''))[:300]
    _append(root, project, entry)
    return entry


# ----- missions tonight -------------------------------------------------------------------------------------------------------------
def _agent_model(root) -> str:
    from mtstudio.studio import studio_harness
    status = studio_harness.agent_status(root, '')
    if not status['ready']:
        raise ValueError(status['note'])
    return status['model']


def _launch(line: list[str], log_path: Path) -> str:
    """Start `gpu_queue.py run ...` in the background, its output in `log_path`, and return the queue id it prints first ('' if not yet).
    The queue process waits for the night window on its own and outlives this call; the Studio does not wait for it."""
    import subprocess
    import time
    from mtstudio.harness import run_cli
    log_path.parent.mkdir(parents=True, exist_ok=True)
    flags = (subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW) if os.name == 'nt' else 0
    with log_path.open('w', encoding='utf-8') as out:
        subprocess.Popen(line, stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, cwd=str(run_cli.REPO), creationflags=flags,
                         start_new_session=os.name != 'nt', env={**os.environ, 'PYTHONIOENCODING': 'utf-8'})
    for _ in range(50):   # it prints "queued <id> ..." as soon as its ticket is written
        found = _queue_id(log_path)
        if found:
            return found
        time.sleep(0.1)
    return ''


def _queue_id(log_path: Path) -> str:
    try:
        first = log_path.read_text(encoding='utf-8', errors='replace').split('\n', 1)[0].split()
    except OSError:
        return ''
    return first[1] if len(first) > 1 and first[0] == 'queued' else ''


def mission_state(root, project: str, queue: dict) -> dict:
    """A queued mission as it is now: the queue's ticket state, and the run's id and state once the run has printed them."""
    from mtstudio.harness import run_cli
    out = dict(queue)
    folder = briefs.project_folder(Path(root), project)
    log_path = (folder / str(queue.get('log') or '')).resolve() if queue.get('log') else None
    if log_path is not None and folder not in log_path.parents:
        log_path = None
    if not out.get('id') and log_path is not None:
        out['id'] = _queue_id(log_path)
    if not out.get('id') and log_path is not None:   # the queue has not printed its id yet (audit AW-011): starting while its log is new, gone after
        try:
            out['state'] = 'starting' if time.time() - log_path.stat().st_mtime < 120 else 'gone'
        except OSError:
            out['state'] = 'gone'
    found = run_cli.ticket(out.get('id') or '')
    if found:
        out['state'] = found['state']
        if found.get('code') is not None:
            out['code'] = found['code']
    elif out.get('id'):   # the queue writes its ticket before it prints the id: no ticket is a queue process that is gone
        out['state'] = 'gone'
    if log_path is not None and log_path.is_file():
        for line in reversed(log_path.read_text(encoding='utf-8', errors='replace').splitlines()[-40:]):
            if line.startswith('{') and '"id"' in line:
                try:
                    printed = json.loads(line)
                except ValueError:
                    continue
                out['run'], out['run_state'] = printed.get('id') or '', printed.get('state') or ''
                break
    return out


def _queued_mission(root, project: str, key: str, source_path: str) -> dict | None:
    """This automation's mission on this model that is still waiting or running in the queue, if any."""
    for entry in log(root, project):
        if entry.get('what') != key or entry.get('source_path') != source_path:
            continue
        for step in entry.get('steps') or []:
            if step.get('kind') == 'mission' and isinstance(step.get('queue'), dict) and (step['queue'].get('id') or step['queue'].get('log')):
                now = mission_state(root, project, step['queue'])   # one whose id was not printed in time is read from its log (audit AW-011)
                if now.get('state') in ('waiting', 'running', 'starting'):
                    return now
    return None


def _mission_step(root, project: str, key: str, source_path: str, step: dict) -> dict:
    """Queue the step's agent run for tonight through the GPU queue. The run itself proposes, like any agent run; nothing is saved."""
    from mtstudio.harness import run_cli
    waiting = _queued_mission(root, project, key, source_path)
    if waiting:
        return {'level': 'warn', 'summary': f'A mission from this automation is already {waiting.get("state")} in the GPU queue ({waiting.get("id")}): not queued again.', 'queue': waiting}
    model = step.get('model') or _agent_model(root)
    folder = briefs.project_folder(Path(root), project)
    log_path = folder.joinpath(*MISSION_FOLDER) / f'{datetime.now().strftime("%Y%m%d-%H%M%S")}-{key}.log'
    line = run_cli.queue_command(root, source_path, step['task'], name=f'mission {project}/{key}'[:80], model=model, steps=step.get('steps') or 12,
                                 minutes=step.get('minutes') or 10, night=True, owner=f'LOOM automation {key}'[:80])
    queue_id = _launch(line, log_path)
    queue = {'id': queue_id, 'state': 'waiting', 'model': model, 'log': log_path.relative_to(folder).as_posix(), 'night': True}
    return {'level': 'ok', 'summary': f'Queued for tonight on {model} in the GPU queue{f" ({queue_id})" if queue_id else ""}: the run starts between 23:00 and 07:00 when the GPUs are free and ends as a proposal.'[:300],
            'queue': queue}


def _propose(root, project: str, workflow: dict, key: str, source_path: str, base: str, draft) -> dict:
    """The draft as a proposal (a run of kind 'automation'), held to the project's rules like any assistant's change."""
    from mtstudio.harness import guards, runs
    checks = guards.check_source(root, source_path, base, draft.source)
    return runs.record_automation(root, project, source_path=source_path, task=f'{workflow.get("name") or key} (automation)', automation=key,
                                  proposal=draft.proposal(), base_source=base, guards=checks)


def _model_path(project: str, workflow: dict, source_path: str = '') -> str:
    """The library path of the model a workflow runs on: its own model, else the one given (which must be in the project)."""
    if workflow.get('model'):
        return f'User Library/{project}/{workflow["model"]}'
    if source_path and project_of(source_path) == project and str(source_path).endswith('.mt'):
        return str(source_path).replace('\\', '/')
    raise ValueError('Open a model of this project, or set the model the automation works on.')


def run_now(root, project: str, key: str, source_path: str = '') -> str:
    """A person pressed Run now: queue the automation (any trigger, even one switched off) on its model. Returns the job id."""
    from mtstudio.harness import jobs
    if key == 'verify_on_save':
        target = _model_path(project, {}, source_path)
        job = jobs.MANAGER.submit('automation', f'Verify {Path(target).name} against the Brief', lambda job: verify_now(root, project, target), exclusive_key=f'verify-on-save:{target}')
        return job.id
    workflow = find(root, project, key)
    if workflow.get('problem'):
        raise ValueError(workflow['problem'])
    target = _model_path(project, workflow, source_path)
    if not (Path(root).resolve() / target).is_file():
        raise ValueError(f'There is no model {target}.')
    job = jobs.MANAGER.submit('automation', f'{workflow["name"]} on {Path(target).name}', lambda job: run_workflow(root, project, workflow, target, trigger='manual'),
                              exclusive_key=f'automation:{key}:{target}')
    return job.id


def after_save(root, source_path: str) -> str:
    """Called after every save: queue what the file's project asked for (the Brief check, workflows triggered by a save).
    Returns the first job id, or '' when nothing was queued."""
    project = project_of(source_path)
    if not project or not str(source_path).endswith('.mt'):
        return ''
    from mtstudio.harness import jobs
    queued = []
    if read(root, project).get('verify_on_save'):
        try:
            has_requirements = bool(briefs.read(Path(root), project)['brief'].get('requirements'))
        except ValueError:
            has_requirements = False
        if has_requirements:
            try:
                queued.append(jobs.MANAGER.submit('automation', f'Verify {Path(source_path).name} against the Brief', lambda job: verify_now(root, project, source_path),
                                                  exclusive_key=f'verify-on-save:{source_path}').id)
            except ValueError:   # one is already queued or running for this file: it will see a save at most a moment old
                pass
    relative = str(source_path).replace('\\', '/')[len(f'User Library/{project}/'):]
    for workflow in workflows(root, project):
        if not workflow.get('enabled') or workflow.get('trigger') not in SAVE_TRIGGERS or workflow.get('problem'):
            continue
        if workflow.get('model') and workflow['model'] != relative:
            continue
        try:
            queued.append(jobs.MANAGER.submit('automation', f'{workflow["name"]} on {Path(source_path).name}',
                                              lambda job, workflow=workflow: run_workflow(root, project, workflow, source_path, trigger=workflow['trigger']),
                                              exclusive_key=f'automation:{workflow["key"]}:{source_path}').id)
        except ValueError:
            pass
    return queued[0] if queued else ''


# ----- hooks ------------------------------------------------------------------------------------------------------------------------
def _hooks(root, project: str, trigger: str, source_path: str) -> list[dict]:
    """The switched-on workflows of one hook trigger that apply to this model."""
    relative = str(source_path).replace('\\', '/')[len(f'User Library/{project}/'):]
    try:
        rows = workflows(root, project)
    except Exception:   # noqa: BLE001  (a bad automations file never stops a change or a save)
        return []
    return [row for row in rows if row.get('enabled') and row.get('trigger') == trigger and not row.get('problem') and (not row.get('model') or row['model'] == relative)]


def _timed(work, seconds: float):
    """work() in a helper thread, waited for at most `seconds`; TimeoutError when it is not done (the thread is left to end on its own)."""
    box = {}

    def target():
        try:
            box['value'] = work()
        except BaseException as error:   # noqa: BLE001
            box['error'] = error
    thread = threading.Thread(target=target, name='automation-hook', daemon=True)
    thread.start()
    thread.join(max(0.0, seconds))
    if thread.is_alive():
        raise TimeoutError
    if 'error' in box:
        raise box['error']
    return box['value']


def _run_hook(root, project: str, workflow: dict, source_path: str, after: str, deadline: float, what: str) -> tuple[dict, list[dict]]:
    """One before_apply hook on the text about to go in. Returns its log entry and the guard rows it adds ({'level', 'code', 'message'})."""
    key = workflow.get('key') or workflow['id']
    name = workflow.get('name') or key
    on_fail = workflow.get('on_fail') if workflow.get('on_fail') in ON_FAIL else 'warn'
    entry = {'at': _now(), 'what': key, 'name': name, 'trigger': 'before_apply', 'source_path': source_path, 'applying': what, 'on_fail': on_fail,
             'ok': True, 'overall': '', 'counts': {}, 'failing': [], 'steps': [], 'proposal': '', 'summary': '', 'outcome': 'passed'}
    held, contexts, out_of_time = {}, {}, False

    def measure(step):
        if 'draft' not in held:   # the text that would go in, measured as a draft; never written
            from mtstudio.harness.draft import Draft
            held['draft'] = Draft(root, source_path, after)
        if step['check'] == BRIEF_CHECK:
            return _brief_step(root, project, source_path, held['draft'])
        return _evaluator_step(root, source_path, step['check'], step.get('args') or {}, held['draft'], contexts)

    for number, step in enumerate(workflow.get('steps') or [], 1):
        label = step.get('check') or step.get('command') or 'mission'
        remaining = deadline - time.monotonic()
        if not step.get('check'):
            row = {'level': 'warn', 'error': True, 'summary': 'A before-apply hook only runs checks; this step was skipped.'}
        elif out_of_time or remaining <= 0:
            out_of_time = True
            row = {'level': 'warn', 'error': True, 'summary': f'Not run: the hooks\' {HOOK_SECONDS:g} s for one change were used up.'}
        else:
            try:
                row = _timed(lambda step=step: measure(step), remaining)
            except TimeoutError:
                out_of_time = True
                row = {'level': 'warn', 'error': True, 'summary': f'Stopped: the hooks\' {HOOK_SECONDS:g} s for one change ran out while it measured.'}
            except Exception as error:   # noqa: BLE001  (a check that errors only warns)
                row = {'level': 'warn', 'error': True, 'summary': f'It could not run: {error}'[:300]}
        if row.get('error'):
            row = {**row, 'level': 'warn', 'failed': False}
        elif row.get('failed'):
            row = {**row, 'level': 'fail'}
        entry['steps'].append({'step': number, 'kind': 'check', 'id': label, **row})
    failed = [row for row in entry['steps'] if row.get('failed')]
    errors = [row for row in entry['steps'] if row.get('error')]
    levels = [row['level'] for row in entry['steps']]
    entry['counts'] = {name_: levels.count(level) for name_, level in (('passed', 'ok'), ('warning', 'warn'), ('failed', 'fail')) if levels.count(level)}
    entry['failing'] = [f'step {row["step"]} {row["id"]}' for row in failed][:6]
    guards = []
    if failed:
        first = failed[0]
        reason = f'{first["id"]} failed ({first["summary"]})'[:300]
        if on_fail == 'block':
            entry['outcome'] = 'blocked'
            guards.append({'level': 'fail', 'code': 'hook-block', 'hook': key, 'message': f'The automation "{name}" refused it: {reason}.'})
        else:
            entry['outcome'] = 'warned'
            guards.append({'level': 'warn', 'code': 'hook-warn', 'hook': key, 'message': f'The automation "{name}" warns: {reason}. The change went ahead.'})
    if errors:
        if entry['outcome'] == 'passed':
            entry['outcome'] = 'warned'
        guards.append({'level': 'warn', 'code': 'hook-warn', 'hook': key,
                       'message': f'The automation "{name}" could not finish {len(errors)} check(s) ({errors[0]["summary"]}); that only warns.'[:400]})
    entry['ok'] = entry['outcome'] != 'blocked'
    entry['overall'] = 'at_risk' if entry['outcome'] == 'warned' else ''
    entry['summary'] = {'blocked': f'Refused the {what}: {guards[0]["message"] if guards else ""}', 'warned': f'The {what} went ahead with a warning.',
                        'passed': f'Every check passed; the {what} went ahead.'}[entry['outcome']][:300]
    return entry, guards


def before_apply(root, source_path: str, before: str | None, after: str | None, *, what: str = 'change', seconds: float | None = None) -> list[dict]:
    """The before_apply hooks on a change about to go into a model's draft or file: guard rows, a 'fail' only where a hook set to block
    had a check that really failed. Bounded by `seconds` (HOOK_SECONDS) for all hooks together; never raises."""
    project = project_of(source_path)
    if not project or after is None or (before or '') == after or not str(source_path).endswith('.mt'):
        return []
    rows = []
    try:
        hooks = _hooks(root, project, 'before_apply', source_path)
        deadline = time.monotonic() + (HOOK_SECONDS if seconds is None else seconds)
        for workflow in hooks:
            entry, guards = _run_hook(root, project, workflow, source_path, after, deadline, what)
            rows.extend(guards)
            try:
                _append(root, project, entry)
            except OSError:
                pass
    except Exception as error:   # noqa: BLE001  (the hooks themselves broke: a warning, never a refusal)
        rows.append({'level': 'warn', 'code': 'hook-warn', 'message': f'The before-apply automations could not run: {error}'[:400]})
    return rows


_FIRED: set = set()
_FIRED_LOCK = threading.Lock()
FINISHED = {'proposed', 'failed', 'cancelled', 'answered', 'merged', 'rejected'}


def after_run(root, run: dict) -> list[str]:
    """A design-agent run finished: queue the project's after_run hooks on its model, once per run. Returns the job ids queued."""
    from mtstudio.harness import jobs
    project, source_path, run_id = run.get('project') or '', str(run.get('source_path') or ''), run.get('id') or ''
    if not project or not run_id or run.get('kind') == 'automation' or run.get('status') not in FINISHED or not source_path.endswith('.mt'):
        return []
    hooks = _hooks(root, project, 'after_run', source_path)
    if not hooks:
        return []
    done_before = {(row.get('what'), row.get('run')) for row in log(root, project) if row.get('trigger') == 'after_run'}
    queued = []
    for workflow in hooks:
        mark = (project, run_id, workflow['key'])
        with _FIRED_LOCK:
            if mark in _FIRED or (workflow['key'], run_id) in done_before:
                continue
            _FIRED.add(mark)
        extra = {'run': run_id, 'run_status': run.get('status') or ''}
        try:
            queued.append(jobs.MANAGER.submit('automation', f'{workflow["name"]} after run {run_id}',
                                              lambda job, workflow=workflow, extra=extra: run_workflow(root, project, workflow, source_path, trigger='after_run', extra=extra),
                                              exclusive_key=f'automation:{workflow["key"]}:run:{run_id}').id)
        except ValueError:
            pass
    return queued


def _schedule_path(root, project: str) -> Path:
    return briefs.project_folder(Path(root), project).joinpath(*SCHEDULE)


def _fired(root, project: str) -> dict:
    try:
        data = json.loads(_schedule_path(root, project).read_text(encoding='utf-8'))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _claim(root, project: str, key: str, now: datetime, minutes: float) -> bool:
    """Is this scheduled workflow due? If so, its time is written before it runs, under the lock, so no other tick or Studio fires it too."""
    path = _schedule_path(root, project)
    with _FileLock(path):
        last = _last_run(root, project, key)
        if last is not None and now - last < timedelta(minutes=minutes):
            return False
        _write_json(path, {**_fired(root, project), key: now.isoformat(timespec='seconds')})
        return True


def _last_run(root, project: str, key: str) -> datetime | None:
    stamp = _fired(root, project).get(key)
    if stamp:
        try:
            found = datetime.fromisoformat(stamp)
            return found if found.tzinfo else found.replace(tzinfo=timezone.utc)
        except ValueError:
            pass
    for row in log(root, project):   # before the schedule file: the newest scheduled entry in the log
        if row.get('what') == key and row.get('trigger') == 'schedule':
            try:
                return datetime.fromisoformat(row['at'])
            except (KeyError, ValueError):
                return None
    return None


def tick(root, now: datetime | None = None) -> list[str]:
    """Queue every switched-on scheduled automation whose time has come, in every project. The Studio calls this once a minute.
    Returns the job ids queued."""
    from mtstudio.harness import jobs
    now = now or datetime.now(timezone.utc)
    library = Path(root).resolve() / 'User Library'
    queued = []
    if not library.is_dir():
        return queued
    for folder in sorted(path for path in library.iterdir() if path.is_dir() and (path / FILE[0] / FILE[1]).is_file()):
        project = folder.name
        try:
            rows = workflows(root, project)
        except ValueError:
            continue
        for workflow in rows:
            if not workflow.get('enabled') or workflow.get('trigger') != 'schedule' or workflow.get('problem') or not workflow.get('model'):
                continue
            last = _last_run(root, project, workflow['key'])
            if last is not None and now - last < timedelta(minutes=workflow['every_minutes']):
                continue
            target = f'User Library/{project}/{workflow["model"]}'
            if not (Path(root).resolve() / target).is_file():
                continue
            try:
                if not _claim(root, project, workflow['key'], now, workflow['every_minutes']):
                    continue
            except (OSError, TimeoutError):
                continue
            try:
                queued.append(jobs.MANAGER.submit('automation', f'{workflow["name"]} on {Path(target).name}',
                                                  lambda job, workflow=workflow, project=project, target=target: run_workflow(root, project, workflow, target, trigger='schedule'),
                                                  exclusive_key=f'automation:{workflow["key"]}:{target}').id)
            except ValueError:
                pass
    return queued


def own_clock(root, now: float | None = None) -> bool:
    """Does this Studio run the schedules of this library? One does: the first to tick holds a lease it renews each tick; another Studio takes
    over when the holder has stopped (its process is gone) or has not ticked for CLOCK_LEASE seconds (audit AW-009)."""
    from mtstudio.harness import runs
    library = Path(root).resolve() / 'User Library'
    if not library.is_dir():
        return False
    path, now = library / CLOCK, time.time() if now is None else now
    me = {'pid': runs.OWNER['pid'], 'host': runs.OWNER['host'], 'started': runs.OWNER['started']}
    with _FileLock(path):
        try:
            held = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            held = {}
        mine = held.get('pid') == me['pid'] and held.get('host') == me['host'] and held.get('started') == me['started']
        if held and not mine:
            fresh = now - float(held.get('at') or 0) < CLOCK_LEASE
            alive = runs.foreign_owner({'owner': held}) is not None
            if fresh and alive:
                return False
        _write_json(path, {**me, 'at': now})
        return True


def start_clock(root, every: float = 60.0) -> None:
    """A daemon thread that calls tick() once a minute while the Studio runs, in the one Studio that holds the library's clock.
    Scheduled automations only check and propose, never save."""
    import threading
    import time

    def loop():
        while True:
            time.sleep(every)
            try:
                if own_clock(root):
                    tick(root)
            except Exception:   # noqa: BLE001  (a bad file in one project never stops the clock)
                pass
    threading.Thread(target=loop, name='automations-clock', daemon=True).start()
