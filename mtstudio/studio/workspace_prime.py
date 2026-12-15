"""After a big model opens from its saved reply, build it once more in the background so that the first edit finds its calls reused.

A saved reply (workspace_cache) needs no build, so a freshly started server has built nothing: the call reuse cache (mt_call_cache, kept in
memory only) is empty. The first edit then evaluates all of the model's calls (about 10,000 for the Bicycle: 14 s with every solid already on disk,
29 to 45 s on a busy laptop) where the next edits reuse nearly all of them (3.5 to 5 s). This builds the unchanged model on a thread of its own,
right after the saved reply has gone out, with the same reuse the edit would have, so by the time somebody changes a parameter the calls are there.

* Only for a model whose reply is big (MIN_BYTES): a small one is built by its first edit in a moment anyway.
* Nobody waits for it: it is not listed as a build (mt_cancel.begin_primer), and the first real build of the same file stops it
  (mt_cancel.begin); what it has built by then is already in the cache, so an early edit loses nothing.
* It never starts while a real build runs, and once per file for as long as the cache is not emptied.
* It changes no result: it fills the cache that every build fills, under the keys every build uses. MT_PRIME_CALLS=0 switches it off.
"""
from __future__ import annotations

import contextvars
import os
import threading

MIN_BYTES = 8_000_000      # plain size of the saved reply: the Bicycle is 58 MB, a table is 1 MB

_lock = threading.Lock()
_running: dict[str, threading.Thread] = {}
_done: dict[str, int] = {}      # file -> the call cache generation it was primed in


def enabled() -> bool:
    return os.environ.get('MT_PRIME_CALLS', '1') != '0'


def start(root, relative: str, plain_length: int):
    """Begin priming `relative` on a daemon thread, with the context of the request that opened it (mesh quality, detail). Returns the
    thread, or None when nothing is started."""
    from mtstudio.language import mt_call_cache, mt_cancel
    if not enabled() or plain_length < MIN_BYTES or mt_cancel.busy():
        return None
    with _lock:
        if relative in _running or _done.get(relative) == mt_call_cache.generation():
            return None
        generation = mt_call_cache.generation()
        thread = threading.Thread(target=contextvars.copy_context().run, args=(_run, root, relative), daemon=True, name='prime-calls')
        _running[relative] = thread
        _done[relative] = generation
    thread.start()
    return thread


def _run(root, relative: str) -> None:
    from mtstudio.language import mt_cancel
    from mtstudio.language.mt_call_cache import reuse_calls
    from mtstudio.studio.studio_source_editing import authored_workspace
    pair = mt_cancel.begin_primer(relative)
    try:
        if mt_cancel.busy():        # somebody asked for a build between start and here: theirs comes first
            return
        from mtstudio.studio.open_parts import window
        with reuse_calls(True), window():
            authored_workspace(root, relative)
    except BaseException:       # a stopped or failed build leaves what it made in the cache; the first edit reports any real problem itself
        pass
    finally:
        mt_cancel.end_primer(pair)
        with _lock:
            _running.pop(relative, None)


def forget() -> None:
    """For tests: start again from nothing."""
    with _lock:
        _done.clear()
