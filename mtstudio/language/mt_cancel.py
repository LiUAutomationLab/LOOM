"""Cancel and progress for model builds.

The evaluator reports its statement position. Interactive native workers also
report their current operation and can be interrupted during a boolean or mesh.

Each build registers a token for its file (`begin`/`end` around it, set as the current token for the thread through a context variable);
the studio server answers /api/library/progress and /api/library/cancel from the tokens.
"""
from __future__ import annotations

import contextlib
import contextvars
import threading
import time

CURRENT = contextvars.ContextVar('mt_build_token', default=None)
STOP = contextvars.ContextVar('mt_stop', default=None)      # () -> has the work this build belongs to (an agent's run, a job) been stopped?
_lock = threading.Lock()
_tokens: dict[str, list['Token']] = {}
_primers: dict[str, 'Token'] = {}      # background builds nobody waits for (workspace_prime); never listed in _tokens


class BuildCancelled(ValueError):
    """The build was cancelled by the user (Cancel on the 'Updating the model' notice), or the run it belongs to was stopped."""


GRACE = 1.0      # seconds a build goes on after its run was stopped: a quick step is finished and kept, as before; a long one ends


@contextlib.contextmanager
def stopping_when(check):
    """Inside, every build and every piece of native geometry work also stops as soon as `check()` says so: an agent's run passes its
    Cancel, so stopping the run ends the geometry work it started instead of leaving it to run on. It ends GRACE seconds after the Stop is
    first heard: the step an agent is in is kept when it is a quick one. None changes nothing."""
    if check is None:
        yield
        return
    outer, heard = STOP.get(), []
    def over():
        if not heard and check():
            heard.append(time.monotonic())
        return bool(heard) and time.monotonic() - heard[0] >= GRACE or outer is not None and outer()
    reset = STOP.set(over)
    try:
        yield
    finally:
        STOP.reset(reset)


def stopped() -> bool:
    """Has the current build been cancelled, or the work it belongs to stopped?"""
    token, check = CURRENT.get(), STOP.get()
    return bool(token is not None and token.cancelled.is_set() or check is not None and check())


class Token:
    def __init__(self, path: str):
        self.path, self.cancelled, self.done, self.total, self.started = path, threading.Event(), 0, 0, time.monotonic()
        self.operations = {}
        self.peak = 0

    def operation(self, ident, label):
        with _lock:
            if label is None:
                self.operations.pop(ident, None)
            else:
                self.operations[ident] = label
                self.peak = max(self.peak, len(self.operations))


def begin(path: str, token: Token | None = None) -> tuple[Token, contextvars.Token]:
    """Register a build of `path` (a Token made beforehand can be given, so another thread can cancel it before it starts) and make it current."""
    token = token or Token(str(path or ''))
    with _lock:
        stale = _primers.pop(token.path, None)    # a build somebody waits for takes over from the background one of the same file
        _tokens.setdefault(token.path, []).append(token)
    if stale is not None:
        stale.cancelled.set()
    return token, CURRENT.set(token)


def begin_primer(path: str) -> tuple[Token, contextvars.Token]:
    """Like begin, for a build that only fills the caches (mtstudio.studio.workspace_prime): the window never sees it (progress and cancel
    do not list it) and the next real build of the file stops it. What it has built by then stays in the caches."""
    token = Token(str(path or ''))
    with _lock:
        previous = _primers.get(token.path)
        _primers[token.path] = token
    if previous is not None:
        previous.cancelled.set()
    return token, CURRENT.set(token)


def end_primer(pair) -> None:
    token, reset = pair
    CURRENT.reset(reset)
    with _lock:
        if _primers.get(token.path) is token:
            del _primers[token.path]


def busy() -> bool:
    """Is a build somebody waits for running (of any file)?"""
    with _lock:
        return any(_tokens.values())


def end(pair) -> None:
    token, reset = pair
    CURRENT.reset(reset)
    with _lock:
        rows = _tokens.get(token.path, [])
        if token in rows:
            rows.remove(token)
        if not rows:
            _tokens.pop(token.path, None)


def step(index: int, total: int) -> None:
    """Before statement `index` of `total` of the model's own body: record progress, stop if cancelled."""
    token = CURRENT.get()
    if token is None:
        return
    token.done, token.total = index, total
    if stopped():
        raise BuildCancelled('Build cancelled')


def cancel(path: str) -> int:
    """Signal every current build of this file and report how many received it."""
    with _lock:
        rows = list(_tokens.get(str(path or ''), []))
    for token in rows:
        token.cancelled.set()
    return len(rows)


def cancel_prefix(prefix: str) -> int:
    """Signal every current build whose path starts with `prefix` (the preview differences, which are not builds of a file) and report how many."""
    with _lock:
        rows = [token for path, tokens in _tokens.items() if path.startswith(prefix) for token in tokens]
    for token in rows:
        token.cancelled.set()
    return len(rows)


def progress(path: str) -> dict:
    """{running, done, total, seconds} of the newest build of this file (running False when none is)."""
    with _lock:
        rows = list(_tokens.get(str(path or ''), []))
    if not rows:
        return {'running': False, 'done': 0, 'total': 0, 'seconds': 0.0}
    token = rows[-1]
    with _lock:
        return {'running': True, 'done': token.done, 'total': token.total, 'seconds': round(time.monotonic() - token.started, 1),
                'operations': list(token.operations.values()), 'peak': token.peak}


from mtstudio import disk_cache as _disk_cache
_disk_cache.BUSY_CHECKS.append(busy)      # its writing threads hold off while a build somebody waits for runs (disk_cache._hold_off)
