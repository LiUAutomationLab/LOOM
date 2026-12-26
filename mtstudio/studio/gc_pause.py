"""The cyclic garbage collector waits while an edit is answered, and catches up once the reply is sent.

A Bicycle parameter edit makes about 2.5 million new objects (calls, records, mesh lists). Each 200,000 of them started a collection
that walked all the young objects again: 17 of them per edit, 0.8 to 1.2 s of a 4.5 s edit, for almost no garbage, because a tree of
dicts and lists is freed by reference counting the moment it is dropped. Only reference cycles need the collector, and they can wait
a few seconds. So the routes that answer an edit run with it paused; the last one to finish turns it back on and collects the young
generations once (about 0.5 s, after the reply has gone out, on a thread of its own).

A request can be long (a motion study through a command, a big import): after MAX_SECONDS the collector is switched back on even
while it runs, so cyclic garbage never piles up for minutes. Requests may overlap (the server answers on threads): the collector is
off while at least one paused request runs, and its state from before the first one is what is restored."""
from __future__ import annotations

import gc
import threading
from contextlib import contextmanager

MAX_SECONDS = 20.0

# what the window waits for while someone edits: a model's workspace, a parameter, a feature's OK, a node edit
ROUTES = frozenset({
    '/api/library/workspace', '/api/library/edit', '/api/library/configuration', '/api/library/input', '/api/library/expression',
    '/api/library/module', '/api/library/connect', '/api/library/graph/add', '/api/library/collection', '/api/library/evaluate',
    '/api/library/command',
})

_lock = threading.Lock()
_active = 0
_was_enabled = True
_timer: threading.Timer | None = None
_generation = 0      # which pause a timer belongs to: a timer left over from a pause that has ended must not touch the next one


def _give_up(generation: int) -> None:
    with _lock:
        if generation == _generation and _active and _was_enabled:
            gc.enable()


@contextmanager
def paused(enabled: bool = True):
    """Run the block with the cyclic collector off (see the module text). With enabled False it does nothing."""
    global _active, _was_enabled, _timer, _generation
    if not enabled:
        yield
        return
    with _lock:
        _active += 1
        if _active == 1:
            _was_enabled = gc.isenabled()
            _generation += 1
            if _was_enabled:
                gc.disable()
                _timer = threading.Timer(MAX_SECONDS, _give_up, (_generation,))
                _timer.daemon = True
                _timer.start()
    try:
        yield
    finally:
        with _lock:
            _active -= 1
            last = _active == 0
            if last:
                if _timer is not None:
                    _timer.cancel()
                    _timer = None
                restore = _was_enabled
                if restore:
                    gc.enable()
        if last and restore:
            # on a thread of its own: the reply has gone, and the request's thread (and the time the perf log notes for it) should not
            # wait the ~0.5 s for it (speed audit SPD-006)
            threading.Thread(target=gc.collect, args=(1,), name='gc-after-edit', daemon=True).start()


def active() -> bool:
    """Is an edit being answered (built, encoded or sent) now?"""
    return _active > 0


from mtstudio import disk_cache as _disk_cache
_disk_cache.BUSY_CHECKS.append(active)      # the caches' writing threads wait until the reply has gone (disk_cache._hold_off)
