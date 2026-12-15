"""Headless design-agent runs: one run from the command line, recorded like a run started in the Studio, so it shows on Proposals and Missions.

    python -m mtstudio.harness.run_cli --file "User Library/Demo/Block.mt" --task "Make it 20 % lighter" [--library-root model_library]
                                       [--steps N] [--minutes M]   (0 or left out: no limit) [--model qwen3.8:27b] [--plan-first] [--json]

The run is the app's own: `runs.create` makes the run file in `<project>/harness/runs/`, and `design_agent.DesignAgent.work` does the work in this
process, with the same tools, guards and checks as a run started on Proposals. Nothing is saved to the model: a person applies or rejects the
proposal in the Studio. While the run works, the file records this process (`headless.pid`), so the Studio does not mark it lost, and Cancel on
Proposals leaves a marker this process stops at.

Prints the run as JSON (id, state, summary, the proposal's run file) and exits
    0  proposed (or, with --plan-first, its plan is ready for a person),
    1  failed, stopped, or could not start,
    2  no change (the agent changed nothing, so there is nothing to review).

--file is a .mt model inside a User Library project: an absolute path, a path from the current folder, or one from --library-root (for example
"User Library/Demo/Block.mt"). Without --library-root the library is the folder that holds the file's "User Library". --model is an Ollama model
(default: the agent model the Studio would choose, Preferences > Assistant > Agent model and so on).

A long run holds the GPUs, so it goes through the GPU queue (tools/gpu_queue.py), never straight onto them. The line, from the repository folder:

    C:\\LOOM\\.venv\\Scripts\\python.exe tools\\gpu_queue.py run --name mission-Demo --owner <session> --priority normal --minutes 15
        --models qwen3.8:27b [--night] -- C:\\LOOM\\.venv\\Scripts\\python.exe -m mtstudio.harness.run_cli
        --file "User Library/Demo/Block.mt" --library-root model_library --task "..." --model qwen3.8:27b --minutes 10 --json

Run it in the background and wait for it to exit; `queue_command` below builds it (the Automations "mission tonight" step uses it with --night).
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import sys
from pathlib import Path

from mtstudio.harness import runs

REPO = Path(__file__).resolve().parents[2]
QUEUE_SCRIPT = REPO / 'tools' / 'gpu_queue.py'
DEFAULT_LIBRARY = REPO / 'model_library'
PROPOSED, FAILED, NO_CHANGE = 0, 1, 2


def locate(file: str, library_root: str = '') -> tuple[Path, str, str]:
    """(library root, project, library path of the model) for a .mt file given on the command line, or ValueError."""
    given = Path(str(file or ''))
    candidates = []
    root = Path(library_root).resolve() if library_root else None
    if given.is_absolute():
        candidates.append(given)
    else:
        if root:
            candidates.append(root / given)
        candidates.append(Path.cwd() / given)
        if not root:
            candidates.append(DEFAULT_LIBRARY / given)
    path = next((candidate.resolve() for candidate in candidates if candidate.is_file()), None)
    if path is None or path.suffix != '.mt':
        raise ValueError(f'There is no .mt model {file}.')
    if root is None:
        library = next((parent for parent in path.parents if parent.name == 'User Library'), None)
        if library is None:
            raise ValueError(f'{file} is not in a User Library project: give --library-root.')
        root = library.parent
    try:
        relative = path.relative_to(root).as_posix()
    except ValueError:
        raise ValueError(f'{file} is not inside the library {root}.') from None
    parts = relative.split('/')
    if len(parts) < 3 or parts[0] != 'User Library':
        raise ValueError(f'{file} is not in a User Library project of {root}.')
    return root, parts[1], relative


class _Headless:
    """What DesignAgent.work reads as its job: cancelled once a person pressed Cancel on Proposals (studio_harness.run_cancel leaves the marker)."""

    def __init__(self, root, project: str, run_id: str):
        self.marker = runs.cancel_marker(root, project, run_id)

    @property
    def cancelled(self) -> bool:
        return self.marker.is_file()


def exit_code(run: dict) -> int:
    if run.get('status') in ('proposed', 'planned'):
        return PROPOSED
    failing = [row for row in run.get('guards') or [] if row.get('level') == 'fail']
    if run.get('status') == 'failed' and failing and all(row.get('code') == 'no-change' for row in failing):
        return NO_CHANGE
    return FAILED


def report(root, run: dict) -> dict:
    """What the command prints: the run as the Studio lists it, with where its proposal is."""
    path = runs.folder(root, run['project']) / f'{run["id"]}.json'
    return {'id': run['id'], 'project': run['project'], 'source_path': run['source_path'], 'state': run['status'], 'ok': bool(run.get('ok')),
            'model': run.get('model') or '', 'task': run.get('task') or '', 'summary': run.get('summary') or '', 'message': run.get('message') or '',
            'steps': len(run.get('script') or []), 'usage': run.get('usage') or {}, 'run_path': str(path),
            'proposal': str(path) if run['status'] in ('proposed', 'planned') else '', 'plan': ((run.get('plan') or {}).get('text') or '') if run['status'] == 'planned' else '',
            'exit': exit_code(run)}


def run(root, project: str, source_path: str, task: str, *, client, model: str, steps: int = 12, minutes: float = 10, plan_first: bool = False) -> dict:
    """One design-agent run in this process, recorded as the Studio records one. Returns the finished run."""
    from mtstudio.harness import design_agent, tools
    created = runs.create(root, project, source_path=source_path, task=task, model=model, budget={'steps': int(steps), 'seconds': int(round(float(minutes) * 60))}, plan_first=plan_first)
    created['headless'] = {'pid': os.getpid(), 'host': socket.gethostname()[:80]}   # the Studio sees this process alive and leaves the run alone
    created['history'][-1]['by'] = 'command line'
    runs.save(root, created)
    agent = design_agent.DesignAgent(tools.ToolContext(root, project=project, allow=('read', 'propose')), client, steps=created['budget']['steps'], seconds=created['budget']['seconds'],
                                     skill_choice=design_agent.skill_choice_for(model))
    job = _Headless(root, project, created['id'])
    try:
        return agent.work(root, created, job)
    finally:
        job.marker.unlink(missing_ok=True)


def _client(root, model: str):
    """The Ollama client and model a Studio run would use (agent_status), or ValueError with the Studio's note."""
    from mtstudio.harness import model_answerer
    from mtstudio.studio import studio_harness
    status = studio_harness.agent_status(root, model)
    if not status['ready']:
        raise ValueError(status['note'])
    return model_answerer.OllamaClient(status['endpoint'], status['model']), status['model']


def parser() -> argparse.ArgumentParser:
    found = argparse.ArgumentParser(prog='python -m mtstudio.harness.run_cli', description='Run the design agent once on a model, as a run the Studio lists.')
    found.add_argument('--file', required=True, help='the .mt model, inside a User Library project')
    found.add_argument('--task', required=True, help='what the agent should do')
    found.add_argument('--library-root', default='', help='the folder that holds "User Library" (default: found from --file)')
    found.add_argument('--steps', type=int, default=runs.DEFAULT_BUDGET['steps'], help='edit steps the agent may use (0: no limit)')
    found.add_argument('--minutes', type=float, default=runs.DEFAULT_BUDGET['seconds'] / 60, help=f'time budget in minutes (0: no limit; up to {runs.MAX_SECONDS // 60})')
    found.add_argument('--model', default='', help='the Ollama model (default: the Studio\'s agent model)')
    found.add_argument('--plan-first', action='store_true', help='write the plan and stop for a person before any edit')
    found.add_argument('--json', action='store_true', help='print only the JSON')
    return found


def main(argv=None, *, client=None) -> int:
    """`client` is for tests (a scripted model); the command line always asks the Studio's agent model settings."""
    args = parser().parse_args(argv)
    try:
        root, project, source_path = locate(args.file, args.library_root)
        if client is None:
            client, model = _client(root, args.model)
        else:
            model = args.model or getattr(client, 'model', '') or 'scripted'
        done = run(root, project, source_path, args.task, client=client, model=model, steps=args.steps, minutes=args.minutes, plan_first=args.plan_first)
    except ValueError as error:
        out = {'id': '', 'state': 'not started', 'ok': False, 'error': str(error), 'exit': FAILED}
        print(json.dumps(out) if args.json else f'Not started: {error}', file=sys.stdout if args.json else sys.stderr)
        return FAILED
    out = report(root, done)
    if not args.json:
        print(f'{out["id"]}: {out["state"]} on {out["source_path"]} ({out["model"]}): {out["message"] or out["summary"]}')
    print(json.dumps(out, ensure_ascii=False))
    return out['exit']


# ---- the GPU queue -------------------------------------------------------------------------------------------------------------

NO_LIMIT_ESTIMATE = 120   # minutes the queue reserves for a run with no time limit (a night run must fit before 07:00)

def cli_command(root, source_path: str, task: str, *, model: str, steps: int, minutes: float, python: str = '') -> list[str]:
    """The run_cli command line for one run."""
    return [python or sys.executable, '-m', 'mtstudio.harness.run_cli', '--file', source_path, '--library-root', str(Path(root).resolve()), '--task', task,
            '--steps', str(int(steps)), '--minutes', f'{float(minutes):g}', '--model', model, '--json']


def queue_command(root, source_path: str, task: str, *, name: str, model: str, steps: int = 0, minutes: float = 0, night: bool = False, owner: str = 'mt-studio',
                  priority: str = 'normal', python: str = '') -> list[str]:
    """The gpu_queue.py line that queues one headless run: it waits its turn (with `night`, the 23:00-07:00 window), runs alone, and unloads its model."""
    python = python or sys.executable
    line = [python, str(QUEUE_SCRIPT), 'run', '--name', name, '--owner', owner, '--priority', priority, '--minutes', str(int(minutes) + 5 if minutes else NO_LIMIT_ESTIMATE), '--models', model]   # no limit: the queue still needs a guess
    if night:
        line.append('--night')
    return line + ['--', *cli_command(root, source_path, task, model=model, steps=steps, minutes=minutes, python=python)]


def queue_folder() -> Path:
    return Path(os.environ.get('GPU_QUEUE_DIR') or Path.home() / '.gpu-queue')


def ticket(queue_id: str) -> dict | None:
    """A queued job's ticket, as `gpu_queue.py status` reads it (state waiting, running, done, failed, cancelled or gone), or None."""
    if not queue_id or not all(ch in '0123456789abcdef' for ch in queue_id):
        return None
    try:
        row = json.loads((queue_folder() / f'{queue_id}.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    if row.get('state') in ('waiting', 'running') and not runs.process_alive(row.get('pid', 0)):
        row['state'] = 'gone'
    return {key: row.get(key) for key in ('id', 'name', 'state', 'priority', 'minutes', 'after', 'before', 'code', 'created', 'started', 'ended')}


if __name__ == '__main__':
    raise SystemExit(main())
