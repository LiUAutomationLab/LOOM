"""What a model load is doing right now, so the Studio can show real progress instead of a spinner.

The browser opens a model with a load id (`/api/library/workspace?path=...&load=ID`) and polls
`/api/library/progress?load=ID` while it waits. The server thread that serves the load marks its stages
and counts every kernel solid it builds. The count from the last load of the same file is the
expected total, so a second opening shows a true fraction. Display only: nothing here changes a result.
"""
import contextvars
import threading
import time

STAGES = ('read', 'compile', 'build', 'prepare', 'send')
KEEP_SECONDS = 120

_current = contextvars.ContextVar('mt_load', default=None)
_lock = threading.Lock()
_loads: dict[str, dict] = {}
_totals: dict[str, int] = {}      # file -> solids built by its last complete load


def begin(load_id, path):
    """Start reporting for this thread's request; a load without an id reports nothing."""
    if not load_id:
        return None
    load_id = str(load_id)[:64]
    now = time.monotonic()
    row = {'load': load_id, 'path': path, 'stage': 'read', 'built': 0, 'expected': _totals.get(path), 'started': now, 'updated': now, 'done': False}
    with _lock:
        for key in [key for key, value in _loads.items() if now - value['updated'] > KEEP_SECONDS]:
            del _loads[key]
        _loads[load_id] = row
    return _current.set(row)


def stage(name):
    row = _current.get()
    if row is not None and name in STAGES and STAGES.index(name) >= STAGES.index(row['stage']):
        row['stage'], row['updated'] = name, time.monotonic()


def tick():
    """One kernel solid built (called from the evaluator; costs a lookup when nobody is watching)."""
    row = _current.get()
    if row is not None:
        row['built'] += 1
        row['updated'] = time.monotonic()


def finish(token, ok=True):
    row = _current.get()
    if row is not None:
        row['done'], row['updated'] = True, time.monotonic()
        if ok and row['built']:
            _totals[row['path']] = row['built']
    if token is not None:
        _current.reset(token)


def read(load_id):
    with _lock:
        row = _loads.get(str(load_id or ''))
        if row is None:
            return {'load': load_id, 'stage': 'waiting', 'built': 0, 'expected': None, 'elapsed': 0, 'done': False}
        return {**{key: row[key] for key in ('load', 'stage', 'built', 'expected', 'done')},
                'elapsed': round(time.monotonic() - row['started'], 2)}
