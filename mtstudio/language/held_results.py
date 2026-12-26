"""Results held with the model: what a CAD file does when it saves the solid it built next to the feature tree.

A `.mt` file is source. Opening it replays every call through the kernel, so a first open on a fresh checkout, another machine or after
a change to the kernel pays the whole build again (the wing beam: about 17 minutes, almost all of it booleans). The call cache
(mt_call_cache) already knows a finished call by what decides it (its typed inputs and the definitions it depends on); here the calls
that took a while are also written into the project, under `<project>/.mt-held/`, and read back from there when the process does not
have them. Nothing here is the source of truth: a result is used only when its key (a hash of exactly those things) is the same, and
any file that cannot be read is ignored. Keys do not hold the absolute path of the library, so a project copied to another machine
finds its results.

What decides whether a held result may be used:
  - the key: typed inputs, the instance path, the definitions of the class and of everything it uses (mt_call_cache.CallReuse.key);
  - HELD_VERSION and the Open CASCADE version (the folder name): a different one starts a new folder and removes the old.
The kernel's own source is deliberately NOT part of it (the process-wide caches are filed under a hash of it, so every merge that touches
the kernel emptied them). Whoever changes what an operation computes must raise HELD_VERSION; tests/test_held_results.py compares held
results of the small shipped models with a fresh build.

MT_HELD=0 turns it off. MT_HELD_MIN_S (default 0.25) is how long a call must have taken to be held: cheaper calls are rebuilt faster
than they are read.
"""
from __future__ import annotations

import atexit
import os
import threading
import time
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

HELD_VERSION = 'held-v7'      # v7: face outlines, ring sectors and button heads keep true curves; v6: fillets that meet at shallow corners and on splines (fillet_that_meets); v5: round welds are smooth; v4: weld beads that follow their joint (geometry_bead_path); v3: finer edges (geometry_kernel.QUALITY_FACTORS); v2: small bodies meshed without the surface check (geometry_kernel.SMALL_BODY)
FOLDER = '.mt-held'
MAX_ENTRY = 96 * 1024 * 1024      # a held call may be much larger than the in-memory limit (mt_call_cache.MAX_ENTRY)
# per store (calls, solids) of one project; the oldest results go first past it. 8 GB let every earlier edit's results stay: the ChessSet,
# rebuilt over and over by agent runs, held 582 MB of calls, while the largest store a current model needs is 168 MB (2026-12-07)
LIMIT_MB = 512

_current: ContextVar[Path | None] = ContextVar('mt_held_dir', default=None)
_stores: dict[str, object] = {}
_lock = threading.Lock()


def enabled() -> bool:
    return os.environ.get('MT_HELD', '1') != '0'


def min_seconds() -> float:
    try:
        return float(os.environ.get('MT_HELD_MIN_S', '0.25'))
    except ValueError:
        return 0.25


def project_folder(root: Path, relative: str) -> Path | None:
    """The project a library file belongs to: <root>/<library>/<project> for 'User Library/Wing/library/Part.mt'. A file straight under
    a library (no project folder) has none."""
    parts = Path(relative).parts
    if len(parts) < 3:
        return None
    folder = Path(root) / parts[0] / parts[1]
    return folder if folder.is_dir() else None


@contextmanager
def holding(root: Path, relative: str):
    """Hold results in the project of `relative` for the calls made inside (the build of that file). The files are written by the cache's
    own threads after the build (disk_cache._hold_off): nothing here waits for the disk, which a build that ended with flush() did, so a
    reply waited for every solid it made to be pickled and written. flush_deferred (tests, the end of the process) waits for them."""
    folder = project_folder(root, relative) if enabled() else None
    token = _current.set(folder)
    try:
        yield folder
    finally:
        _current.reset(token)


def active() -> bool:
    return _current.get() is not None


def _tier(name: str):
    folder = _current.get()
    if folder is None:
        return None
    key = f'{name}|{folder}'
    with _lock:
        found = _stores.get(key)
        if found is None:
            from mtstudio.disk_cache import DiskCache, ocp_version
            found = _stores[key] = DiskCache(name, f'{HELD_VERSION}-{ocp_version()}', limit_mb=LIMIT_MB, base=folder / FOLDER, force=True)
        return found


def _store():
    return _tier('calls')


def solids():
    """The project's tier of the kernel's solid store (kernel/solid_store.py): the exact shapes that were slow to build and every mesh made
    while the project was held. A held call comes back without the kernel, but whatever is built from its solids afterwards (a move, a cut)
    would otherwise build them again from their specs: 53 moves of the wing beam's parts took 912 s that way."""
    return _tier('solids')


def folder() -> Path | None:
    """The project being held now, for a worker process to hold the same (kernel/native_workers.py)."""
    return _current.get()


@contextmanager
def holding_folder(path):
    """Hold in an already known project folder (a worker process: the Studio process says which)."""
    token = _current.set(Path(path) if path else None)
    try:
        yield
    finally:
        _current.reset(token)


def read(key: bytes):
    """The bytes held for a call key in the current project, or None."""
    store = _store()
    if store is None:
        return None
    return store.get(key.hex())


def write(key: bytes, data: bytes, seconds: float) -> None:
    """Hold a call's pickled (results, trace) if it took long enough."""
    if seconds < min_seconds() or len(data) > MAX_ENTRY:
        return
    store = _store()
    if store is not None:
        store.put_later(key.hex(), data)


def picks_store():
    """The current project's store of what picks remember (kernel.pick_memory.held, Round 4 PF-036), or None outside a project."""
    return _tier('picks')


def read_kept(key: bytes):
    """The bytes of a frozen feature's (or graphics-only part's) last build held for `key` in the current project, or None (PF-057 round 4:
    mt_call_cache.light_hit after a restart). Its own store (`kept`), so the calls' store shedding its oldest results does not drop them."""
    store = _tier('kept')
    return store.get(key.hex()) if store is not None else None


def write_kept(key: bytes, data: bytes) -> None:
    """Hold a frozen feature's last build (pickled (results, trace)); written by the store's own thread."""
    if len(data) > MAX_ENTRY:
        return
    store = _tier('kept')
    if store is not None:
        store.put_later(key.hex(), data)


DEFER_SECONDS = 1.5
_deferred: dict = {}          # site -> (project folder, key, encode, seconds, due): see write_later
_deferred_lock = threading.Lock()
_deferred_wake = threading.Event()
_deferred_thread: list = [None]


def write_later(key: bytes, encode, seconds: float, site) -> None:
    """Hold a call whose pickling is put off (mt_call_cache.CallReuse.put: one known to be too big for memory). `encode()` gives the
    pickled bytes (or None) and is called DEFER_SECONDS later on a thread of this module, after the reply that made the call has gone;
    a newer call at the same site before then replaces it, so a slider drag pickles and holds only its last value. Lost if the process
    ends first (only a cache; flush_deferred writes them at once)."""
    folder = _current.get()
    if folder is None or seconds < min_seconds():
        return
    with _deferred_lock:
        _deferred[site] = (folder, key, encode, seconds, time.monotonic() + DEFER_SECONDS)
        if _deferred_thread[0] is None or not _deferred_thread[0].is_alive():
            _deferred_thread[0] = threading.Thread(target=_write_deferred, name='held-results-later', daemon=True)
            _deferred_thread[0].start()
    _deferred_wake.set()


def _take_deferred(now: float | None):
    with _deferred_lock:
        ready = [site for site, item in _deferred.items() if now is None or item[4] <= now]
        return [_deferred.pop(site) for site in ready]


def _hold(items, hold_off=False) -> None:
    from mtstudio.disk_cache import _hold_off
    for folder, key, encode, seconds, _ in items:
        if hold_off:
            _hold_off()          # not while a build somebody waits for runs (pickling holds the interpreter)
        try:
            data = encode()
        except Exception:
            continue
        if data is not None:
            with holding_folder(folder):
                write(key, data, seconds)


def _write_deferred() -> None:
    while True:
        _deferred_wake.clear()
        _hold(_take_deferred(time.monotonic()), hold_off=True)
        with _deferred_lock:
            if not _deferred:
                _deferred_thread[0] = None
                return
            wait = max(0.05, min(item[4] for item in _deferred.values()) - time.monotonic())
        _deferred_wake.wait(wait)


def flush_deferred() -> None:
    """Hold every put-off call now and wait until all held results are on disk (tests, and before the process ends)."""
    _hold(_take_deferred(None))
    flush()


atexit.register(flush_deferred)


def flush() -> None:
    with _lock:
        stores = list(_stores.values())
    for store in stores:
        store.flush(120.0)


def clear_memory() -> None:
    """Forget the open stores (tests, and after a project folder is moved)."""
    with _lock:
        _stores.clear()
    with _deferred_lock:
        _deferred.clear()
