"""The contact searches of a loop of welds, run side by side (docs/benchmarks/ASSEMBLY_BUNDLES_2026-11-26.md, parallel welds).

A welded frame welds pair after pair in one `for each` (RoadBike: 19 pairs, about 8 s of a first build, one after the other). Every pair's
search is decided by its two solids, the leg size and the solids to avoid, and none depends on another, so when such a loop starts
(mt_prefetch.prefetch_welds) the pairs it will weld are handed to the native worker processes: each gets the two shapes in Open CASCADE's
binary format (no operand is rebuilt there) and sends back the beads the same way. The loop then runs as before; a weld whose pair a worker
has not started yet is searched in this process instead (`take` cancels the waiting job), so this process and the workers all search.
Nothing here changes what a weld gives: the worker runs the very function this process would (geometry_contact_weld.beads_and_seams), and a
job that fails is searched again here.
"""
from __future__ import annotations

import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context

_pending: dict = {}           # pair key -> Future of a tuple of bead shapes
_lock = threading.Lock()
_pool: ThreadPoolExecutor | None = None
MAX_PENDING = 256
# what the prefetch did, for the build statistics (evaluation_stats 'weld_prefetch') and the log: handed to a worker, used by the weld that
# asked for it, taken back before a worker started it (searched here instead), failed in the worker (searched here again)
COUNTS: Counter = Counter()


def _executor():
    global _pool
    from mtstudio.kernel import native_workers
    if _pool is None:
        # one worker fewer than there are: the build itself sends each solid it makes to a worker (facts, mesh), and with every worker
        # searching contacts those waited behind them (RoadBike frame: 2 s saved of a possible 5)
        _pool = ThreadPoolExecutor(max_workers=max(1, native_workers.LIMIT - 1), thread_name_prefix="weld-prefetch")
    return _pool


def submit(keys):
    """Hand the contact searches of these pair keys (geometry_contact_weld._pair_key) to the native workers. Keys already searched, already
    on their way, or whose bead volumes are kept on disk (no search will be made) are skipped. Returns how many were handed over."""
    from mtstudio.kernel import geometry_contact_weld as cw
    from mtstudio.kernel.geometry_kernel import _solid_store
    fresh = []
    with _lock:
        if len(_pending) >= MAX_PENDING:      # searches of a build that was cancelled before its loop asked for them
            for stale in [key for key, future in _pending.items() if future.done()]:
                del _pending[stale]
    for key in dict.fromkeys(keys):
        with _lock:
            if key in _pending or len(_pending) >= MAX_PENDING:
                continue
        if cw.searched(key) or _solid_store().get('contact|' + key) is not None:
            continue
        fresh.append(key)
    if len(fresh) < 2:            # one search gains nothing from a worker: it is made here when the weld asks for it
        return 0
    import json
    from mtstudio.kernel.geometry_kernel import _canonical, _shape_to_bytes, build_shape
    pool, written = _executor(), {}
    def data(spec):          # built and written here, in the build's own thread; a member welded to several others is written once
        text = _canonical(spec)
        if text not in written:
            written[text] = _shape_to_bytes(build_shape(spec))
        return written[text]
    for key in fresh:
        s = json.loads(key)
        shapes = [data(s['a']), data(s['b']), [data(x) for x in s['avoid']]]
        future = pool.submit(copy_context().run, _search_in_worker, shapes, s['size'])
        with _lock:
            _pending[key] = future
    COUNTS['handed'] += len(fresh)
    return len(fresh)


def take(key):
    """The beads of a pair a worker searched (waiting for it if it is under way), or None: not handed over, not started yet (it is then
    taken back, and this process searches it), or failed."""
    with _lock:
        future = _pending.pop(key, None)
    if future is None:
        return None
    if future.cancel():
        COUNTS['taken_back'] += 1
        return None
    try:
        found = future.result()
    except Exception:
        COUNTS['failed'] += 1
        return None
    COUNTS['used'] += 1
    from mtstudio.kernel.geometry_kernel import _shape_from_bytes
    return tuple((_shape_from_bytes(data), seam) for data, seam in found)        # read back here, in the build's thread: no OCC work on the pool's threads


def _search_in_worker(shapes, size):
    from mtstudio.kernel import native_workers
    return native_workers.run('contact', 'Finding weld contacts', shapes, size)


def search_bytes(shapes, size):
    """What a worker runs ('contact' task): the beads between the two shapes, in OCC's binary format, each with its seam."""
    from mtstudio.kernel import geometry_contact_weld as cw
    from mtstudio.kernel.geometry_kernel import _shape_from_bytes, _shape_to_bytes
    a, b, avoid = _shape_from_bytes(shapes[0]), _shape_from_bytes(shapes[1]), [_shape_from_bytes(x) for x in shapes[2]]
    return [(_shape_to_bytes(bead), seam) for bead, seam in cw.beads_and_seams(a, b, size, avoid)]
