"""Background warm-up of the workspace cache: build the most recently edited small models ahead of time, so their first open is fast.

It does not build the whole library. A library grows without limit (imported assemblies run to hundreds of parts and thousands of modules), so a
pass is bounded: the RECENT most recently edited project models, and never one that is heavy, meaning its project holds more than HEAVY_BYTES of MT
source or an earlier build of it took longer than HEAVY_SECONDS. A heavy model, and any model outside the recent few, builds when it is opened
(File > Open, the tabs), with its progress bar, and then stays in the cache.

Runs as its own low-priority process next to the Studio server (a build in the server's own process would hold Python's
interpreter lock and slow the requests people are waiting for). The cache is on disk, so the server sends what this saves.
At start it builds every project model whose saved reply is missing or out of date, most recently edited first; then it
watches the library and, once changes have settled for a few seconds, rebuilds what went stale: only the models that use
a saved file, the others just get the new catalog (see workspace_cache). It stops with the server.

    python -m mtstudio.studio.workspace_warm --library-root model_library [--parent PID] [--once]
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path
from mtstudio.language.path_scope import mt_files

# the variant the Studio's browser asks for: shared transport at the default display quality
HEADERS = {'X-MT-Transport': 'shared-workspace-v1'}
VARIANT = {'quality': 'normal', 'shared': True}
SETTLE_SECONDS = 8          # a library that changed within this long is still being edited
POLL_SECONDS = 4
RECENT = 8                   # models a pass may build: the most recently edited
HEAVY_SECONDS = 20           # a model whose build took longer than this is not warmed again
HEAVY_BYTES = 400_000        # a project with more MT source than this is not warmed


def project_models(root: Path) -> list[str]:
    """The project models (User Library/<project>/*.mt, not the classes under library/), most recently edited first."""
    rows = []
    for path in (root / 'User Library').glob('*/*.mt'):
        try:
            rows.append((path.stat().st_mtime_ns, path.relative_to(root).as_posix()))
        except OSError:
            continue
    return [relative for _, relative in sorted(rows, reverse=True)]


def _heavy_file(cache) -> Path:
    return cache.folder.parent / 'warm_heavy.json'


def _heavy(root: Path, cache) -> set[str]:
    import json
    try:
        return set(json.loads(_heavy_file(cache).read_text(encoding='utf-8')))
    except (OSError, ValueError):
        return set()


def _remember_heavy(cache, relative: str) -> None:
    import json
    known = _heavy(None, cache) | {relative}
    try:
        _heavy_file(cache).write_text(json.dumps(sorted(known)), encoding='utf-8')
    except OSError:
        pass


def _project_bytes(root: Path, relative: str) -> int:
    folder = (root / relative).parent
    total = 0
    for path in mt_files(folder):
        try:
            total += path.stat().st_size
        except OSError:
            pass
    return total


def warm(root: Path, models: list[str] | None = None, log=print, alive=lambda: True) -> dict:
    """Build and save every model whose entry is missing or stale (or replace just its catalog when only classes it does not
    use changed). Returns {built, refreshed, fresh, failed, seconds}."""
    from mtstudio.kernel.geometry_kernel import MESH_QUALITY
    from mtstudio.language.mt_call_cache import reuse_calls
    from mtstudio.studio.studio_server import encode_json
    from mtstudio.studio.studio_source_editing import authored_workspace
    from mtstudio.studio.workspace_cache import cache_for
    cache = cache_for(root)
    report = {'built': [], 'refreshed': [], 'fresh': [], 'failed': [], 'skipped': [], 'seconds': 0.0}
    if cache is None:
        return report
    heavy = _heavy(root, cache)
    started = time.monotonic()
    MESH_QUALITY.set(VARIANT['quality'])
    for relative in models if models is not None else project_models(root)[:RECENT]:
        if not alive():
            break
        if models is None and (relative in heavy or _project_bytes(root, relative) > HEAVY_BYTES):
            report['skipped'].append(relative)      # opened on demand, not built ahead
            continue
        found = cache.fetch(relative, VARIANT)
        if found is not None:
            # 'refreshed': only classes the model does not use changed, so just its catalog was replaced (about a second)
            report[found[0]].append(relative)
            if found[0] == 'refreshed':
                log(f'refreshed the catalog of {relative}')
            continue
        stamp = cache.stamp(relative)
        t = time.monotonic()
        try:
            from mtstudio.studio.open_parts import window
            with reuse_calls(True), window():
                result = authored_workspace(root, relative)
            cache.put(relative, VARIANT, encode_json(HEADERS, result), stamp)
            report['built'].append(relative)
            log(f'warmed {relative} in {time.monotonic() - t:.1f} s')
            if time.monotonic() - t > HEAVY_SECONDS:
                _remember_heavy(cache, relative)
        except Exception as exc:          # a model that does not build is opened (and reported) by the Studio as usual
            report['failed'].append(relative)
            log(f'could not warm {relative}: {str(exc)[:200]}')
    report['seconds'] = round(time.monotonic() - started, 1)
    return report


def _lower_priority():
    try:
        if os.name == 'nt':
            import ctypes
            ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)   # BELOW_NORMAL_PRIORITY_CLASS
        else:
            os.nice(10)
    except Exception:
        pass


def _parent_alive(pid: int | None) -> bool:
    if not pid:
        return True
    if os.name == 'nt':
        import ctypes
        handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)        # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return False
        code = ctypes.c_ulong()
        ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
        ctypes.windll.kernel32.CloseHandle(handle)
        return code.value == 259                                                 # STILL_ACTIVE
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--library-root', type=Path, required=True)
    parser.add_argument('--parent', type=int, default=None, help='stop when this process (the server) has stopped')
    parser.add_argument('--once', action='store_true', help='one pass, then exit')
    args = parser.parse_args(argv)
    root = args.library_root.resolve()
    from mtstudio.kernel import geometry_kernel
    geometry_kernel.STEP_ROOT = root      # its builds read the library's own files, as the server's do (audit EXC-001)
    _lower_priority()
    alive = lambda: _parent_alive(args.parent)
    from mtstudio.studio.workspace_cache import cache_for, library_fingerprint
    cache = cache_for(root)
    if cache is None:
        return
    log_path = cache.folder.parent / 'warm.log'          # its own file: a helper process has no console of its own to write to

    def log(text):
        line = f'{time.strftime("%Y-%m-%d %H:%M:%S")} {text}'
        print(f'[warm] {line}', file=sys.stderr, flush=True)
        try:
            log_path.parent.mkdir(parents=True, exist_ok=True)
            if log_path.exists() and log_path.stat().st_size > 1_000_000:
                log_path.replace(log_path.with_suffix('.log.old'))
            with open(log_path, 'a', encoding='utf-8') as handle:
                handle.write(line + '\n')
        except OSError:
            pass
    report = warm(root, log=log, alive=alive)
    log(f"pass done: {len(report['built'])} built, {len(report['refreshed'])} catalog refreshed, {len(report['fresh'])} already fresh, {len(report['failed'])} failed, {report['seconds']} s")
    if args.once:
        return
    seen = library_fingerprint(root)
    changed_at = None
    while alive():
        time.sleep(POLL_SECONDS)
        now = library_fingerprint(root)
        if now != seen:
            seen, changed_at = now, time.monotonic()
        elif changed_at is not None and time.monotonic() - changed_at >= SETTLE_SECONDS:
            changed_at = None
            report = warm(root, log=log, alive=alive)
            log(f"after a change: {len(report['built'])} built, {len(report['refreshed'])} catalog refreshed, {len(report['failed'])} failed, {report['seconds']} s")
            seen = library_fingerprint(root)


if __name__ == '__main__':
    main()
