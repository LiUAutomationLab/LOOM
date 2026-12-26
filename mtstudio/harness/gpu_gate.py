"""Studio agent runs and the GPU queue (tools/gpu_queue.py, audit AW-022).

Every run that holds this PC's GPUs goes through one queue, one job at a time. An agent run started in the Studio is not a queued command
(it works in the Studio's own process, minutes long, with a person waiting), so it takes part in the queue the other way round:

- before its first model call it **waits while the queue runs a job** (the queue's lock is held by a live process) or the queue is paused,
  with the run's message saying so; a person can cancel it while it waits;
- while it works it **holds the queue's lock** and a ticket in state `running` named after the run, so a queued bench waits for it as it
  would for any queued job (`gpu_queue.py status` shows it), and the lock is given back when the run ends. If the Studio dies, its pid
  is gone and the queue clears the lock as it does for any dead holder.

Only a run whose model is on this PC (an Ollama address of 127.0.0.1 or localhost) takes part; a hosted model does not use the GPUs. Runs
of one Studio share the slot: the first takes the lock, the last gives it back. Under pytest nothing here touches the real queue: the gate
is off unless a test points GPU_QUEUE_DIR at its own folder. MT_GPU_GATE=0 turns it off.
"""
from __future__ import annotations

import json
import os
import threading
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

POLL = 5.0
_HELD = {'count': 0, 'ticket': None, 'raced': False}
_IN_USE: dict = {}   # model -> {'run': n, 'chat': n}: what this Studio's runs and Chat turns are using now; make_room never unloads them (HB-009)


@contextmanager
def using(model: str, who: str = 'run'):
    """Mark a model as in use by a run or a Chat turn of this Studio while the block runs."""
    model = str(model or '')
    if not model:
        yield
        return
    with _LOCK:
        row = _IN_USE.setdefault(model, {'run': 0, 'chat': 0})
        row[who] = row.get(who, 0) + 1
    try:
        yield
    finally:
        _release(model, who)


_THREAD = threading.local()


def _release(model: str, who: str) -> None:
    with _LOCK:
        row = _IN_USE.get(model) or {}
        row[who] = max(0, row.get(who, 0) - 1)
        if not any(row.values()):
            _IN_USE.pop(model, None)


def _mark_loaded(model: str) -> None:
    """From now on this thread's run works on `model`: another run with a different model waits (turn() takes the mark back)."""
    with _LOCK:
        row = _IN_USE.setdefault(model, {'run': 0, 'chat': 0})
        row['run'] = row.get('run', 0) + 1
    _THREAD.loaded = [*getattr(_THREAD, 'loaded', []), model]


def in_use(who: str | None = None) -> set:
    with _LOCK:
        return {model for model, row in _IN_USE.items() if (row.get(who, 0) if who else any(row.values()))}
_LOCK = threading.Lock()


def folder() -> Path:
    return Path(os.environ.get('GPU_QUEUE_DIR') or Path.home() / '.gpu-queue')


def enabled() -> bool:
    if os.environ.get('MT_GPU_GATE', '1') == '0':
        return False
    return not ('PYTEST_CURRENT_TEST' in os.environ and not os.environ.get('GPU_QUEUE_DIR'))   # tests never wait on, or block, the real queue


def on_this_pc(client) -> bool:
    """Whether a run's model client works on this PC's GPUs (an Ollama address here); a hosted model does not."""
    url = str(getattr(client, 'url', '') or getattr(getattr(client, 'client', None), 'url', '') or '').lower()
    return any(host in url for host in ('://127.0.0.1', '://localhost', '://[::1]'))


def _alive(pid) -> bool:
    from mtstudio.harness import runs
    return runs.process_alive(pid)


def holder() -> str:
    """Why a run may not start on the GPUs now ('' when it may): the queue runs a job of another process, or the queue is paused."""
    place = folder()
    try:
        held = json.loads((place / 'paused.pause').read_text(encoding='utf-8'))
        if not held.get('until') or time.time() < held['until']:
            return 'the GPU queue is paused' + (f" ({held['reason']})" if held.get('reason') else '')
    except (OSError, ValueError):
        pass
    try:
        lock = json.loads((place / 'running.lock').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return ''
    if not isinstance(lock, dict) or int(lock.get('pid') or 0) == os.getpid() or not _alive(lock.get('pid')):
        return ''
    return f"the GPU queue is running '{lock.get('name') or lock.get('id')}'"


def wait_turn(job=None, say=None, *, poll: float = POLL, sleep=time.sleep) -> bool:
    """Wait while the queue holds the GPUs. True when the run may start, False when it was cancelled while waiting."""
    said = ''
    while True:
        if job is not None and getattr(job, 'cancelled', False):
            return False
        why = holder()
        if not why:
            return True
        if why != said and say is not None:
            say(f'Waiting: {why}; this run starts when it ends.')
            said = why
        sleep(poll)


def _take(name: str, minutes: int, models: list) -> dict | None:
    place = folder()
    try:
        lock = json.loads((place / 'running.lock').read_text(encoding='utf-8'))
        if not _alive(lock.get('pid')):   # a holder that died: cleared, as the queue does
            (place / 'running.lock').unlink(missing_ok=True)
    except (OSError, ValueError, AttributeError):
        pass
    try:
        place.mkdir(parents=True, exist_ok=True)
        handle = os.open(place / 'running.lock', os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:   # another process took the slot a moment ago (the race HB-010): turn() waits again
        _HELD['raced'] = True
        return None
    except OSError:   # not writable: the run goes on without a ticket
        return None
    ticket = {'id': uuid.uuid4().hex[:8], 'name': name, 'owner': 'mt-studio', 'priority': 5, 'minutes': minutes, 'models': models, 'command': ['(an agent run in the Studio)'],
              'cwd': os.getcwd(), 'pid': os.getpid(), 'created': time.time(), 'started': time.time(), 'state': 'running', 'studio': True}
    with os.fdopen(handle, 'w', encoding='utf-8') as out:
        json.dump({'id': ticket['id'], 'pid': os.getpid(), 'name': name}, out)
    _write(place / f"{ticket['id']}.json", ticket)
    return ticket


def _write(path: Path, data: dict) -> None:
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(data, indent=1), encoding='utf-8')
    os.replace(temporary, path)


def _give_back(ticket: dict) -> None:
    place = folder()
    try:
        _write(place / f"{ticket['id']}.json", {**ticket, 'state': 'done', 'code': 0, 'ended': time.time()})
    except OSError:
        pass
    try:
        if json.loads((place / 'running.lock').read_text(encoding='utf-8')).get('id') == ticket['id']:
            (place / 'running.lock').unlink()
    except (OSError, ValueError):
        pass


@contextmanager
def holding(name: str, *, minutes: int = 10, models: list | None = None):
    """Hold the queue's slot while the block runs (shared by this Studio's runs: the first takes it, the last gives it back)."""
    with _LOCK:
        _HELD['count'] += 1
        if _HELD['count'] == 1:
            _HELD['raced'] = False
            _HELD['ticket'] = _take(name, minutes, list(models or []))
    try:
        yield _HELD['ticket']
    finally:
        with _LOCK:
            _HELD['count'] -= 1
            if _HELD['count'] == 0 and _HELD['ticket'] is not None:
                _give_back(_HELD['ticket'])
                _HELD['ticket'] = None


@contextmanager
def turn(root, run: dict, job, client):
    """Around a Studio agent run's work: wait for the queue, then hold it. A run on a hosted model, or with the gate off, just runs."""
    if not enabled() or not on_this_pc(client):
        yield
        return
    from mtstudio.harness import runs

    def say(text):
        run['message'] = text
        runs.save(root, run)
    model = str(run.get('model') or '')
    while True:
        if not wait_turn(job, say):   # cancelled while waiting: the work sees the cancel at once and records it
            yield
            return
        held = holding(f"Studio run {run.get('id')} ({model})", minutes=max(1, int((run.get('budget') or {}).get('seconds') or 3600) // 60), models=[model] if model else [])
        ticket = held.__enter__()
        if ticket is None and lost_race():   # a queue job took the slot between the check and the take: never run beside it (HB-010)
            held.__exit__(None, None, None)
            time.sleep(min(POLL, 2.0))
            continue
        break
    if str(run.get('message') or '').startswith('Waiting:'):
        say('Starting: the GPU queue is free')
    try:
        with using(model, 'queued'):   # its model is not unloaded by another run of this Studio while it waits or works (HB-009)
            yield
    finally:
        for name in getattr(_THREAD, 'loaded', []):   # make_room marked the model it loaded as a working run's
            _release(name, 'run')
        _THREAD.loaded = []
        held.__exit__(None, None, None)


def lost_race() -> bool:
    """Did this Studio's take of the queue's slot fail because another process holds it (rather than a folder it cannot write)?"""
    with _LOCK:
        return bool(_HELD.get('raced')) and _HELD['ticket'] is None and bool(holder())


# ---- the run's model on the GPUs (2026-12-11) ----------------------------------------------------------------------------------------
# The Chat's model (nemotron-3.5-bolt at a 131072-token context) filled both GPUs; the agent's first call then waited on an Ollama that
# never loaded the agent's model, and the live build timed out after 300 s with no call made. Before the first call: if the run's model is
# not loaded, the other loaded models are unloaded (a run holds the queue's lock, so nothing queued is using them), then the model is
# loaded with a limit, and a model that does not load in that time ends the run at once, saying what held the GPUs.

LOAD_SECONDS = 90


class ModelNotLoaded(RuntimeError):
    pass


def _ollama(base: str, path: str, body: dict | None = None, timeout: float = 10.0) -> dict:
    import urllib.request
    data = json.dumps(body).encode('utf-8') if body is not None else None
    request = urllib.request.Request(base + path, data=data, headers={'Content-Type': 'application/json'}, method='POST' if data else 'GET')
    with urllib.request.urlopen(request, timeout=timeout) as response:   # this PC's Ollama only (on_this_pc checked by turn)
        return json.loads(response.read().decode('utf-8') or '{}')


def make_room(client, say=None, *, load_seconds: float = LOAD_SECONDS, call=None, stop=None, sleep=time.sleep, poll: float = POLL) -> list[str]:
    """Load the client's model, unloading the other loaded models first when it is not loaded. Returns the models unloaded. Raises
    ModelNotLoaded when it does not load within `load_seconds`. A server that cannot be asked (an old Ollama, a test) is left alone.
    A model another run or a Chat turn of this Studio is using is never unloaded; while another run uses a different model, this one waits
    for it (one model on the GPUs at a time, not two runs reloading each other's) (HB-009)."""
    call = call or _ollama
    model = str(getattr(client, 'model', '') or '')
    url = str(getattr(client, 'url', '') or '')
    base = url[:-len('/api/chat')] if url.endswith('/api/chat') else url.rstrip('/')
    if not model or not base:
        return []
    said = ''
    while True:
        busy = sorted(in_use('run') - {model})
        if not busy or (stop is not None and stop()):
            break
        if say and said != busy[0]:
            say(f'Waiting: another run of this Studio uses {busy[0]}; this run starts when it ends.')
            said = busy[0]
        sleep(poll)
    try:
        loaded = [row.get('name') or row.get('model') for row in (call(base, '/api/ps').get('models') or [])]
    except Exception:
        return []
    if model in loaded:
        _mark_loaded(model)
        return []
    kept = in_use()
    others = [name for name in loaded if name and name not in kept]   # the Chat's model during its turn stays (HB-009)
    for name in others:
        if say:
            say(f'Starting: unloading {name} to make room for {model}')
        try:
            call(base, '/api/generate', {'model': name, 'keep_alive': 0}, 30)
        except Exception:
            pass
    if say:
        say(f'Starting: loading {model}')
    try:
        call(base, '/api/generate', {'model': model, 'keep_alive': '10m'}, load_seconds)   # no prompt: Ollama only loads the model
    except Exception as error:
        held = f' The GPUs were held by {", ".join(others)}, unloaded just before.' if others else ''
        raise ModelNotLoaded(f'The agent model {model} did not load in {int(load_seconds)} s ({error}).{held} Try again, or choose a smaller '
                             'model under Preferences > Assistant > Agent model.') from error
    _mark_loaded(model)
    return others
