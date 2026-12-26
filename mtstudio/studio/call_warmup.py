"""Fill the call reuse (mt_call_cache) behind a model opened from its saved reply, so the first edit is as quick as the ones after it.

A model opened from the disk cache of finished replies (workspace_cache) is sent without being built, which is what makes reopening fast;
but then nothing it calls is in the call reuse of this process, and its first edit evaluated the whole model from nothing: a bicycle's first
wheelbase edit took about twice as long as the second. So after a saved reply is sent, the model is built once in a background thread with
the reuse on, under the request's display quality, and the result is thrown away; only the reused calls stay. An edit of the same file that
arrives meanwhile stops that build at its next statement (mt_cancel) and waits for it to stop, then reuses what it had made: waiting for the
whole build made an edit sent right after opening slower than with no warm-up (16.9 s against 11.6 s), and running both at once shares one
interpreter. Each model is warmed once per process. MT_WARM_CALLS=0 turns it off.
"""
from __future__ import annotations

import contextvars
import os
import threading

WAIT_SECONDS = 180          # an edit never waits longer than this for the warm-up (it then builds on its own, as before)
_lock = threading.Lock()
_running: dict[tuple, threading.Event] = {}
_builds: dict[tuple, object] = {}       # key -> the mt_cancel token of its running warm-up
_warmed: set[tuple] = set()
_local = threading.local()


def _key(root, relative):
    import json
    from mtstudio.kernel.geometry_kernel import MESH_DETAIL, MESH_QUALITY, SHEET_FLAT
    return str(root), relative, MESH_QUALITY.get(), json.dumps(MESH_DETAIL.get(), sort_keys=True), SHEET_FLAT.get()


def warm_after_saved_open(root, relative) -> threading.Event | None:
    """Start the background build for a model whose saved reply was just sent; the Event is set when it has finished (None: not started,
    because it is turned off, running or done already)."""
    if os.environ.get('MT_WARM_CALLS', '1') == '0':
        return None
    key = _key(root, relative)
    with _lock:
        if key in _running or key in _warmed:
            return None
        done = _running[key] = threading.Event()
        from mtstudio.language import mt_cancel
        token = _builds[key] = mt_cancel.Token(relative)      # made here, so an edit arriving at once can already stop it
    context = contextvars.copy_context()      # the request's display quality and detail; what marks a request's progress is cleared in _warm
    threading.Thread(target=context.run, args=(_warm, key, root, relative, done, token), name='call-warmup', daemon=True).start()
    return done


def _warm(key, root, relative, done, token):
    from mtstudio.language import mt_cancel
    from mtstudio.language.mt_call_cache import inner_calls_only, reuse_calls
    from mtstudio.studio import load_progress
    from mtstudio.studio.studio_source_editing import authored_workspace
    load_progress._current.set(None)           # the open request's load row is finished: this build must not count solids into it
    mt_cancel.CURRENT.set(None)
    _local.warming = True
    build = mt_cancel.begin(relative, token)   # library_workspace takes it as the current build; an edit can stop it (wait_for_warmup)
    try:
        from mtstudio.studio.open_parts import window
        with reuse_calls(True), inner_calls_only(), window():
            authored_workspace(root, relative)
    except Exception:                          # stopped by an edit, or a model that does not build (it says so when it is edited, as before)
        pass
    finally:
        mt_cancel.end(build)
        with _lock:
            _warmed.add(key)
            _running.pop(key, None)
            _builds.pop(key, None)
        done.set()


def wait_for_warmup(root, relative, timeout: float = WAIT_SECONDS) -> bool:
    """Before a build of this file: stop its warm-up if one is running (not in the warm-up itself) and wait until it has stopped, so the
    build reuses what it made. True when there was one."""
    if getattr(_local, 'warming', False):
        return False
    root = str(root)
    with _lock:
        rows = [(event, _builds[key]) for key, event in _running.items() if key[0] == root and key[1] == relative]
    for event, token in rows:
        token.cancelled.set()
        event.wait(timeout)
    return bool(rows)
