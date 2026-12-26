"""The built solids kept on disk (see mtstudio/disk_cache.py), filed under the version of the kernel code that made them.

geometry_kernel files every solid made from a build spec here. The plain primitives that skip the spec path (a cylinder, a sphere, an
extruded polygon) are kept here too, through `remembered`: they were cached in memory only, so after every restart a bicycle built and
meshed its 594 cylinders and 244 extrusions again in Open CASCADE (about 4 s of a first edit of 11 s) where reading them back takes a
fraction of that. Kept apart from Open CASCADE, so using it loads nothing.
"""
from __future__ import annotations

_store = None
_shared: dict = {}      # folder -> the store MT_SOLID_STORE_DIR names


def store():
    """The process-wide solid store; while a project holds its results (language/held_results.py) it is read through to, and written
    into, the project's own tier as well. MT_SOLID_STORE_DIR names a folder whose store is used instead, on even where the test suite turns
    the disk caches off (MT_WORKSPACE_CACHE=0): the tests that open the whole library share one, filled by the first process that builds
    each solid, where each process built every solid again (38 and 30 min files; speed audit SPD-041)."""
    global _store
    import os
    shared = os.environ.get('MT_SOLID_STORE_DIR')
    if shared:
        base = _shared.get(shared)
        if base is None:
            from pathlib import Path
            from mtstudio.disk_cache import DiskCache, content_version
            base = _shared[shared] = DiskCache('solids', content_version('kernel'), limit_mb=2048, base=Path(shared), force=True)
    else:
        if _store is None:
            from mtstudio.disk_cache import DiskCache, content_version
            _store = DiskCache('solids', content_version('kernel'), limit_mb=768)
        base = _store
    from mtstudio.language import held_results
    held = held_results.solids()
    return base if held is None else _Tiered(base, held)


NOT_HELD = ('facts|', 'contact|')      # a solid's facts are inside the held call results; the rest is cheap to find again


class _Tiered:
    def __init__(self, base, held):
        self.base, self.held = base, held

    def get(self, name):
        found = self.base.get(name)
        return found if found is not None else self.held.get(name)

    def put_later(self, name, value):
        if name.startswith(NOT_HELD):
            self.base.put_later(name, value)
            return
        from mtstudio.disk_cache import Encoded
        encoded = Encoded(name, value)       # the same file in both: pickled once (pickling holds the interpreter the build runs on)
        self.base.put_later(name, value, encoded)
        self.held.put_later(name, value, encoded)

    def __getattr__(self, name):         # flush, writes, limit ...: the process-wide store's
        return getattr(self.base, name)


def remembered(kind: str, key, build):
    """The solid `build()` makes, read back from disk when an earlier run of the server (or the warm-up helper) made it. `kind` and the
    repr of `key` (tuples of numbers: repr keeps every float exactly) name it; they never look like the spec keys geometry_kernel uses
    (a quality, a bar, then JSON). The value is shared and must not be changed (callers copy_solid it, as with the memory cache)."""
    disk = store()
    name = f'{kind}|{key!r}'
    found = disk.get(name)
    if found is not None:
        return found
    made = build()
    disk.put_later(name, made)      # written by the cache's own thread: the request does not wait for the disk
    return made
