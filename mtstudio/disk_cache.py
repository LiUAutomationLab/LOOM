"""A small cache on disk for results that are pure functions of their input, so they survive a server restart.

The Studio kept parsed library files and built solids in memory only, so every restart paid for them again: about 3 s to parse the 374
library files and about 10 s to build the 383 meshes of a large model, before the first reply. Both results are plain data decided by
their input alone (a file's text, a build specification), so they are saved here once and read back by later processes, including the
warm-up helper's.

Safety rests on three things. Files live in a folder named for the version of the code that made them (see `code_version`), so
changing that code, the Python or Open CASCADE leaves old files unread, and they are deleted. Each file carries its full key, which
is compared on reading, so a hash clash cannot return another result. And any file that cannot be read is ignored, and removed.

MT_WORKSPACE_CACHE=0 (as the test suite sets it) or MT_DISK_CACHE=0 turns it off; MT_CACHE_DIR moves it from <repository>/.mt-cache.
"""
from __future__ import annotations

import hashlib
import os
import pickle
import queue
import shutil
import sys
import threading
import time
from pathlib import Path

from mtstudio.paths import REPO_ROOT

_versions: dict[tuple, str] = {}
_lock = threading.Lock()


def enabled() -> bool:
    return os.environ.get('MT_WORKSPACE_CACHE', '1') != '0' and os.environ.get('MT_DISK_CACHE', '1') != '0'


JUST_SAVED = 100_000_000      # nanoseconds


def just_saved(rows) -> dict:
    """{path: a fingerprint of its text} for the files of `rows` ((path, st_mtime_ns, ...)) saved so recently that a second save could carry the same time: the
    clock behind it moves in steps of up to 16 ms. A cache that goes by time and size keeps this beside its result and asks `unchanged` before using it,
    or an edit of the same length would never be noticed."""
    now = time.time_ns()
    return {row[0]: _fingerprint(row[0]) for row in rows if abs(now - row[1]) < JUST_SAVED}


def unchanged(held: dict) -> bool:
    return all(_fingerprint(path) == found for path, found in held.items())


def _fingerprint(path) -> str:
    try:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    except OSError:
        return ''


def code_version(*packages: str) -> str:
    """A fingerprint of the .py files under the named packages of mtstudio (name, size, modified time), the Python and Open CASCADE
    versions. Computed once per process: a code change needs a restart anyway."""
    key = tuple(packages)
    with _lock:
        if key not in _versions:
            base = Path(__file__).resolve().parent
            digest = hashlib.sha256(sys.version.encode())
            for package in packages:
                for path in sorted((base / package).rglob('*.py')):
                    stat = path.stat()
                    digest.update(f'{path.relative_to(base).as_posix()}|{stat.st_size}|{stat.st_mtime_ns}\n'.encode())
            try:
                from importlib.metadata import version
                digest.update(version('cadquery-ocp').encode())
            except Exception:
                pass
            _versions[key] = digest.hexdigest()[:16]
        return _versions[key]


def ocp_version() -> str:
    try:
        from importlib.metadata import version
        return version('cadquery-ocp')
    except Exception:
        return 'unknown'


def content_version(*parts: str, base: Path | None = None) -> str:
    """Like code_version, but from what the files SAY, not when they were saved: a fingerprint of the bytes of the named parts (a package name such as
    'language' for all its .py files, or one file such as 'studio/studio_library.py', both relative to mtstudio), the Python and Open CASCADE versions.
    A cache filed under it survives a touch, a merge or a checkout that rewrites a file with the same text, and edits elsewhere in the program (a
    cache of parsed library files does not care about the web server). Computed once per process: a code change needs a restart anyway."""
    base = Path(base) if base else Path(__file__).resolve().parent
    key = ('content', str(base)) + tuple(parts)
    with _lock:
        if key not in _versions:
            digest = hashlib.sha256(sys.version.encode())
            for part in parts:
                target = base / part
                files = sorted(target.rglob('*.py')) if target.is_dir() else [target]
                for path in files:
                    try:
                        digest.update(f'{path.relative_to(base).as_posix()}|'.encode())
                        digest.update(hashlib.sha256(path.read_bytes()).digest())
                    except OSError:
                        digest.update(b'missing')
            try:
                from importlib.metadata import version
                digest.update(version('cadquery-ocp').encode())
            except Exception:
                pass
            _versions[key] = digest.hexdigest()[:16]
        return _versions[key]


BUSY_CHECKS: list = []  # () -> is somebody waiting? (language.mt_cancel: a build runs; studio.gc_pause: an edit is being answered)
HOLD_OFF_SECONDS = 5.0
_flushing = 0


def _hold_off() -> None:
    """A writing thread of put_later waits while somebody waits for a build or an edit's reply (BUSY_CHECKS; at most HOLD_OFF_SECONDS per
    value, and not while somebody flushes). Pickling a value holds the interpreter: a bicycle edit makes 27 solids, and writing each of them
    twice (this process' cache and the project's held tier) in the middle of the edit slowed the build's thread by about a fifth, and
    the encoding of its reply as much again. What waits stays readable with get, and is only a cache."""
    checks = BUSY_CHECKS
    if not checks:
        return
    waited = 0.0
    while waited < HOLD_OFF_SECONDS and not _flushing and any(check() for check in checks):
        time.sleep(0.02)
        waited += 0.02


RETRIES = 6            # a file another thread or a virus scanner holds for a moment is looked at again this many times
RETRY_PAUSE = 0.01


class Encoded:
    """A value saved under the same key by several caches (the solid store and a project's held tier: kernel/solid_store._Tiered): the file's
    bytes, pickle.dumps((key, value)) as DiskCache.put writes them, made once by whichever writing thread gets there first."""
    __slots__ = ('key', 'value', '_data', '_lock')

    def __init__(self, key: str, value):
        self.key, self.value, self._data, self._lock = key, value, None, threading.Lock()

    def data(self) -> bytes:
        with self._lock:
            if self._data is None:
                self._data = pickle.dumps((self.key, self.value), pickle.HIGHEST_PROTOCOL)
            return self._data


class DiskCache:
    IDLE_SECONDS = 2.0     # the writing thread of put_later ends after this long with nothing to write (and starts again when needed)

    def __init__(self, name: str, version: str, *, limit_mb: int = 512, base: Path | None = None, force: bool = False):
        """`version` names the folder; `limit_mb` is where the oldest files start to be deleted (down to three quarters of it). `base` files
        it under that folder instead of <repository>/.mt-cache (a cache that travels with a project: mtstudio.language.held_results);
        `force` keeps it on when MT_WORKSPACE_CACHE=0 / MT_DISK_CACHE=0 turn the process caches off."""
        self.name, self.version, self.limit = name, version, limit_mb * 1024 * 1024
        self.base, self.force = base, force
        self.writes = 0
        self._written = 0                     # bytes written since the last prune
        self._ready = False
        self._encoded: dict = {}              # key -> Encoded, for a pending value pickled once for several caches
        self._pending: dict = {}              # values handed to put_later and not yet on disk: still readable, so nothing is built twice meanwhile
        self._queue = None
        self._worker = None
        self._idle = threading.Event()
        self._idle.set()

    @property
    def folder(self) -> Path:
        base = self.base or Path(os.environ.get('MT_CACHE_DIR') or REPO_ROOT / '.mt-cache')
        return base / self.name / self.version

    def _path(self, key: str) -> Path:
        digest = hashlib.sha1(key.encode('utf-8')).hexdigest()
        return self.folder / digest[:2] / f'{digest}.pkl'

    def get(self, key: str):
        """The value saved under `key`, or None."""
        if not (self.force or enabled()):
            return None
        waiting = self._pending.get(key)
        if waiting is not None:
            return waiting
        path = self._path(key)
        try:
            for attempt in range(RETRIES):
                try:
                    with open(path, 'rb') as handle:
                        stored, value = pickle.load(handle)
                    break
                except PermissionError:   # another thread (or a virus scanner) has it this very moment: Windows refuses to open it, so look again shortly
                    if attempt == RETRIES - 1:
                        return None
                    time.sleep(RETRY_PAUSE * (attempt + 1))
        except OSError:                   # not there
            return None
        except Exception:                 # truncated or from another version of pickle: it is only a cache
            try:
                path.unlink()
            except OSError:
                pass
            return None
        return value if stored == key else None

    def put_later(self, key: str, value, encoded: 'Encoded | None' = None) -> None:
        """Like put, but the caller goes on at once: the value is written by a thread of this cache. A write costs about 14 ms on a machine whose virus
        scanner looks at every new file, and a bicycle rebuild writes 250 solids (3.5 s of a 10 s request). The value must not be changed afterwards; until it is
        on disk it can still be read back with get; if the process ends first it is simply not saved (only a cache). `encoded` (an Encoded of
        the same key and value) lets several caches that save the same value pickle it once."""
        if not (self.force or enabled()):
            return
        with _lock:
            self._pending[key] = value
            if encoded is not None:
                self._encoded[key] = encoded
            else:
                self._encoded.pop(key, None)
            self._idle.clear()
            if self._queue is None:
                self._queue = queue.SimpleQueue()
            if self._worker is None or not self._worker.is_alive():
                self._worker = threading.Thread(target=self._write_pending, name=f'disk-cache-{self.name}', daemon=True)
                self._worker.start()
        self._queue.put(key)

    def _write_pending(self) -> None:
        while True:
            try:
                key = self._queue.get(timeout=self.IDLE_SECONDS)
            except queue.Empty:
                with _lock:
                    if not self._pending:
                        self._idle.set()
                        self._worker = None
                        return
                continue
            with _lock:
                value = self._pending.get(key)
                encoded = self._encoded.get(key)
            if value is not None:            # (None: an earlier entry for this key already wrote the latest value)
                _hold_off()
                if encoded is not None and encoded.value is value:
                    self.put(key, value, encoded)
                else:
                    self.put(key, value)
            with _lock:
                if value is not None and self._pending.get(key) is value:
                    del self._pending[key]
                    self._encoded.pop(key, None)
                if not self._pending and self._queue.empty():
                    self._idle.set()

    def flush(self, timeout: float = 30.0) -> bool:
        """Wait until everything given to put_later is on disk (for tests, and for a caller that is about to read the files another way)."""
        global _flushing
        with _lock:
            _flushing += 1          # the writing threads stop holding off (_hold_off) while somebody waits for them
        try:
            return self._idle.wait(timeout)
        finally:
            with _lock:
                _flushing -= 1

    def put(self, key: str, value, encoded: 'Encoded | None' = None) -> None:
        """Save a value; never raises (a cache that cannot be written is only slower)."""
        if not (self.force or enabled()):
            return
        temporary = None
        try:
            path = self._path(key)
            self._prepare()
            temporary = path.with_name(f'{path.name}.{os.getpid()}.{threading.get_ident()}.tmp')
            try:
                handle = open(temporary, 'wb')        # the folder is nearly always there: asking for it first (mkdir) cost a third of a bicycle rebuild
            except FileNotFoundError:
                path.parent.mkdir(parents=True, exist_ok=True)
                handle = open(temporary, 'wb')
            with handle:
                if encoded is not None:
                    handle.write(encoded.data())
                else:
                    pickle.dump((key, value), handle, pickle.HIGHEST_PROTOCOL)
            for attempt in range(RETRIES):
                try:
                    os.replace(temporary, path)
                    break
                except PermissionError:   # a reader or a scanner has the old file open (Windows): try again shortly, then give up (only a cache)
                    if attempt == RETRIES - 1:
                        raise
                    time.sleep(RETRY_PAUSE * (attempt + 1))
            temporary = None
            self.writes += 1
            try:
                self._written += os.path.getsize(path)
            except OSError:
                pass
            # every 300 writes, and also once an eighth of the limit has been written since the last look: a held tier of a few large
            # calls (up to 96 MB each) grew to 891 MB of a 512 MB limit between counted prunes (speed audit SPD-030)
            if self.writes % 300 == 1 or self._written > self.limit / 8:
                self._written = 0
                self._prune()
        except Exception:        # a full disk, a value that cannot be pickled (that raises AttributeError, TypeError ...): only a cache
            pass
        finally:
            if temporary is not None:
                try:
                    temporary.unlink()
                except OSError:
                    pass

    def _prepare(self) -> None:
        """Once per process: delete what earlier versions of the code left."""
        if self._ready:
            return
        self._ready = True
        parent = self.folder.parent
        if parent.is_dir():
            for other in parent.iterdir():
                if other.is_dir() and other.name != self.version:
                    shutil.rmtree(other, ignore_errors=True)

    def _prune(self) -> None:
        files = []
        total = 0
        for path in self.folder.rglob('*.pkl'):
            try:
                stat = path.stat()
            except OSError:
                continue
            files.append((stat.st_mtime, stat.st_size, path))
            total += stat.st_size
        if total <= self.limit:
            return
        for _, size, path in sorted(files):          # oldest first
            try:
                path.unlink()
            except OSError:
                continue
            total -= size
            if total <= self.limit * 0.75:
                break
