"""What an assistant is doing in this Studio right now, so that nothing stops the Studio under it (2026-12-13).

    GET /api/working   {'working': [{'kind', 'what', 'where', 'since'}], 'say': 'An agent run is working: ...'}

studio_ctl asks this before it stops a Studio for a restart, an update or a stop, and the window's Update button asks it too. Three things
count: an agent job (a run, a live build in the Chat, a drawing being read, a skill being written), a Chat answer that is being made, and an
outside agent that used the Studio's tools in the last two minutes. A quick check after a save does not count: it is done again.
"""
from __future__ import annotations

import json
import threading
import time
from contextlib import contextmanager
from pathlib import Path

OUTSIDE_MINUTES = 2      # an outside agent thinks between its calls; after this long without one it has stopped
AGENT_JOBS = {'agent-run': 'An agent run', 'agent-variants': 'An agent run with variants', 'spec-read': 'A drawing is being read', 'spec-build': 'A document is being read',
              'instructions-draft': 'Build instructions', 'skill-draft': 'A skill is being written', 'skill-evals': 'A test of a skill'}

_turns: dict[int, dict] = {}
_guard = threading.Lock()


@contextmanager
def turn(question: str = ''):
    """Held while the Chat makes one answer."""
    row = {'kind': 'chat', 'what': 'A Chat answer', 'where': _short(question), 'since': time.time()}
    with _guard:
        _turns[id(row)] = row
    try:
        yield
    finally:
        with _guard:
            _turns.pop(id(row), None)


def _short(text, limit: int = 70) -> str:
    line = ' '.join(str(text or '').split())
    return line if len(line) <= limit else line[:limit - 3].rstrip() + '...'


def _run(root: Path, run_id: str) -> dict:
    for path in (root / 'User Library').glob(f'*/harness/runs/{run_id}.json'):
        try:
            return json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return {}
    return {}


def _named(root: Path, run_id: str) -> tuple[str, str]:
    """(what, where) of a run: a live build is the Chat's, the rest are agent runs."""
    run = _run(root, run_id)
    task, project = _short(run.get('task')), run.get('project') or ''
    return 'A Chat build' if run.get('live') or run.get('kind') == 'step-build' else 'An agent run', f'"{task}"' + (f' in {project}' if project else '') if task else run_id


def rows(root) -> list[dict]:
    root, found = Path(root), []
    from mtstudio.harness import jobs, run_activity, runs
    for job in list(jobs.MANAGER._jobs.values()):
        if job.status in jobs.FINAL or job.kind not in AGENT_JOBS:
            continue
        match = runs.RUN_ID.search(job.label)
        what, where = _named(root, match.group(0)) if match else (AGENT_JOBS[job.kind], _short(job.label))
        found.append({'kind': job.kind, 'what': what, 'where': where, 'since': job.started or job.created})
    for run_id in sorted(runs._LIVE):
        what, where = _named(root, run_id)
        found.append({'kind': 'step-build', 'what': what, 'where': where, 'since': None})
    with _guard:
        turns = [dict(row) for row in _turns.values()]
    found += [{**row, 'where': f'"{row["where"]}"' if row['where'] else ''} for row in turns]
    try:
        for folder in (root / 'User Library').glob('*/harness'):
            for row in run_activity.live_sessions(root, folder.parent.name, OUTSIDE_MINUTES):
                found.append({'kind': 'outside', 'what': 'An outside agent', 'where': f'{row["client"]} in {folder.parent.name}', 'since': None})
    except (OSError, ValueError):
        pass
    return found


def say(found: list[dict], clock=time.time) -> str:
    """One plain sentence, '' when nothing is working."""
    if not found:
        return ''
    first = found[0]
    ago = f', for {_ago(clock() - first["since"])}' if first.get('since') else ''
    more = f' {len(found) - 1} more {"is" if len(found) == 2 else "are"} working too.' if len(found) > 1 else ''
    return f'{first["what"]} is working{": " + first["where"] if first.get("where") else ""}{ago}.{more}'.replace('is being read is working', 'is being read').replace('is being written is working', 'is being written')


def _ago(seconds: float) -> str:
    minutes = int(max(0, seconds) // 60)
    return 'less than a minute' if minutes < 1 else f'{minutes} minute{"" if minutes == 1 else "s"}' if minutes < 120 else f'{minutes // 60} hours'


def now(root) -> dict:
    found = rows(root)
    return {'working': found, 'say': say(found)}
