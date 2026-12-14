"""Parse a library that nothing has cached yet on all the processor cores instead of one.

A new install (or a new code version, which files its cache under a new name) pays for every model file twice before the first screen: once for the
library list (`studio_library._entry_cached`) and once for the class catalog (`kg2_methods._cached_mt`), 13 s one after the other for 879 files on a
20-core machine, all in one Python thread. Both results are plain data decided by their own file (see mtstudio/disk_cache.py), so a few helper
processes can fill the disk cache in parallel and the ordinary code then finds every file already parsed. If the helpers fail or the cache is off,
nothing changes: the ordinary code parses what it does not find.

    python -m mtstudio.studio.library_prewarm <root>      # what a helper runs; it reads a JSON list of [path, modified_ns, size] on stdin
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from pathlib import Path

MIN_MISSING = 48      # fewer than this many uncached files is faster to parse in place than to start helpers for
MAX_HELPERS = 8
_done: set = set()
_lock = threading.Lock()


def prewarm(root: Path) -> int:
    """Once per process and library folder: fill the disk cache for the files that are not in it. Returns how many helpers ran (0: nothing to do)."""
    root = Path(root).resolve()
    with _lock:               # a second request for the same folder waits for the first instead of starting its own helpers
        if str(root) in _done:
            return 0
        _done.add(str(root))
        try:
            return _prewarm(root)
        except Exception:     # only a speed-up
            return 0


def _prewarm(root: Path) -> int:
    from mtstudio.disk_cache import enabled
    if not enabled() or os.environ.get('MT_PREWARM') == '0':
        return 0
    from mtstudio.documents.role import is_document_file
    from mtstudio.language.kg2_methods import _template_store
    from mtstudio.language.path_scope import contained_files
    from mtstudio.studio.studio_library import _entry_store
    jobs = []
    for path in sorted(contained_files(root, allow_file_links=True)):
        if is_document_file(path):
            continue
        try:
            stat = path.stat()
        except OSError:
            continue
        key = f'{root}|{path}|{stat.st_mtime_ns}|{stat.st_size}'
        if not _entry_store()._path(key).exists() or not _template_store()._path(key).exists():
            jobs.append([str(path), stat.st_mtime_ns, stat.st_size])
    if len(jobs) < MIN_MISSING:
        return 0
    helpers = max(2, min(MAX_HELPERS, (os.cpu_count() or 4) // 2))
    shards = [jobs[index::helpers] for index in range(helpers)]      # interleaved: big and small files spread evenly
    flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
    running = []
    for shard in shards:
        try:
            process = subprocess.Popen([sys.executable, '-B', '-m', 'mtstudio.studio.library_prewarm', str(root)], stdin=subprocess.PIPE,
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags, cwd=str(Path(__file__).resolve().parents[2]))
            process.stdin.write(json.dumps(shard).encode('utf-8'))
            process.stdin.close()
            running.append(process)
        except OSError:
            break
    for process in running:
        try:
            process.wait(timeout=180)
        except subprocess.TimeoutExpired:
            process.kill()
    return len(running)


def _help(root: str) -> None:
    from mtstudio.language.kg2_methods import _cached_mt, _template_store
    from mtstudio.studio.studio_library import _entry_cached, _entry_store
    base = Path(root)
    jobs = json.loads(sys.stdin.read() or '[]')
    for path, modified_ns, size in jobs:
        try:
            _entry_cached(root, path, modified_ns, size)
        except Exception:
            pass
        try:
            _cached_mt(Path(path), base, modified_ns, size)
        except Exception:
            pass
    # Read every file back once, here and in parallel: the first read of a file that was just written is slow where a virus scanner looks at it
    # (about 6 ms each on this machine, 5 s for 879 files), and it would otherwise be the first request that waits for that.
    for path, modified_ns, size in jobs:
        key = f'{root}|{path}|{modified_ns}|{size}'
        for store in (_entry_store(), _template_store()):
            try:
                store.get(key)
            except Exception:
                pass


if __name__ == '__main__':
    _help(sys.argv[1])
