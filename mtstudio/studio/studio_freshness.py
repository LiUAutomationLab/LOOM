"""Is this running Studio behind the code on disk?

A Studio never updates itself: Python reads its code once, when the server starts, and the interface is a build (ui/dist) the browser loaded.
So after a pull, or after anyone edits a file, the Studio carries on with what it loaded. This module lets the window say so.

The server remembers the size and modified time of every .py file of the package as they were when it started (`note_start`); the answer
compares that with the files now. It looks at files, not git commits, because the Studio runs the working tree: an uncommitted edit makes
it stale just as a pull does, and a commit comparison would miss that. It also only reports a difference that is really there.

The interface is judged by the name of the bundle it loaded (ui/dist/assets/index-<hash>.js): a rebuild gives a new name. The window compares
it with the one it was started from (ui/src/freshness.js).
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1]          # .../mtstudio
REPO = PACKAGE.parent
TTL = 20.0                                             # seconds a look at the disk is reused, so many windows polling cost one look (a walk is ~0.1 s; the page asks every 30 s)
SHOWN = 8                                              # changed files named in the answer

_lock = threading.Lock()
_walking = threading.Lock()                            # one walk at a time: pollers that arrive during it wait and reuse it (speed audit SPD-018)
_started: dict[Path, dict[str, tuple[int, int]]] = {}  # package folder -> its files when the server started
_looked: dict[Path, tuple[float, dict[str, tuple[int, int]]]] = {}


def snapshot(package: Path = PACKAGE) -> dict[str, tuple[int, int]]:
    """{path inside the package: (size, modified time)} of every .py file."""
    found = {}
    for path in package.rglob('*.py'):
        try:
            info = path.stat()
        except OSError:      # deleted while we looked
            continue
        found[path.relative_to(package).as_posix()] = (info.st_size, info.st_mtime_ns)
    return found


def changed(before: dict, now: dict) -> list[str]:
    """The files that were added, removed or modified, by name."""
    return sorted(name for name in before.keys() | now.keys() if before.get(name) != now.get(name))


def note_start(package: Path = PACKAGE) -> None:
    """Remember the code as it is now: called when the server starts (and lazily by the first question if it never was).
    For the real package it also settles what About says: that is worked out at its first call and then kept, so left alone it would name
    the commit at the first About request, which can be long after the start, and so a newer commit than the code that was loaded."""
    with _lock:
        _started[package] = snapshot(package)
    if package == PACKAGE:      # on a thread: git takes 0.5 s or more, and the port should answer meanwhile (speed audit SPD-012)
        def settle():
            try:
                from mtstudio.studio.studio_about import about
                about()
            except Exception:       # About works it out at its first call instead
                pass
        threading.Thread(target=settle, name='about-at-start', daemon=True).start()


def _now(package: Path, clock=time.monotonic) -> dict:
    with _lock:
        stamp = clock()
        held = _looked.get(package)
        if held and stamp - held[0] < TTL:
            return held[1]
    with _walking:
        with _lock:
            held = _looked.get(package)
        if held and clock() - held[0] < TTL:       # another poller walked while this one waited
            return held[1]
        fresh = snapshot(package)
        with _lock:
            _looked[package] = (clock(), fresh)
    return fresh


def bundle(static_root: Path) -> str | None:
    """The interface bundle index.html names now, e.g. 'assets/index-AbC123.js'."""
    try:
        text = (Path(static_root) / 'index.html').read_text(encoding='utf-8', errors='replace')
    except OSError:
        return None
    match = re.search(r'assets/index-[\w-]+\.js', text)
    return match.group(0) if match else None


def update_script(repo: Path = REPO, platform: str = sys.platform) -> Path:
    """The script that starts, stops and updates a Studio on this kind of computer: studio.ps1 on Windows, studio.sh on macOS and Linux."""
    return Path(repo) / ('studio.ps1' if platform.startswith('win') else 'studio.sh')


def update_command(port: int, repo: Path = REPO, platform: str = sys.platform) -> str | None:
    """The command that brings a Studio up to date, when the checkout has the script for this kind of computer."""
    script = update_script(repo, platform)
    if not script.is_file():
        return None
    if platform.startswith('win'):
        return f'powershell -NoProfile -ExecutionPolicy Bypass -File "{script}" update -Port {port}'
    return f'"{script}" update --port {port}'


def freshness(static_root: Path, port: int, package: Path = PACKAGE, repo: Path = REPO) -> dict:
    """What the window needs to know: is the server's code behind the files, which ones, the interface bundle now, and the command to update."""
    if package not in _started:
        note_start(package)
    now = _now(package)
    files = changed(_started[package], now)
    return {'server_stale': bool(files), 'changed_count': len(files), 'changed_files': files[:SHOWN],
            'ui_bundle': bundle(static_root), 'update_command': update_command(port, repo)}


def update_log(repo: Path = REPO, lines: int = 25) -> str:
    """The end of the last update's report (output/update-studio.log), so the window can say why an update stopped."""
    try:
        text = (Path(repo) / 'output' / 'update-studio.log').read_text(encoding='utf-8', errors='replace')
    except OSError:
        return ''
    return chr(10).join(text.strip().splitlines()[-lines:])[-3000:]


def start_update(port: int, repo: Path = REPO, launch=subprocess.Popen, platform: str = sys.platform, force: bool = False) -> dict:
    """Run the update (pull, rebuild, restart) detached from this server, which the update stops and starts again.
    It runs studio_ctl directly with the project Python, with no shell script in between: a script started without a console loses what it prints
    on Windows, and the report is what tells the window why an update stopped. The same report goes to output/update-studio.log."""
    if not (Path(repo) / 'mtstudio' / 'studio' / 'studio_ctl.py').is_file():
        raise ValueError('This checkout has no studio_ctl.py, so it cannot update itself from the window')
    from mtstudio.studio import studio_ctl
    python = studio_ctl.venv_python(Path(repo)) or Path(sys.executable)
    lock = studio_ctl.update_lock_path(Path(repo))
    if not studio_ctl.take_update_lock(lock):       # before the log is opened: 'wb' would wipe the running update's report
        raise ValueError(studio_ctl.UPDATE_BUSY)
    log = Path(repo) / 'output' / 'update-studio.log'
    log.parent.mkdir(parents=True, exist_ok=True)
    command = [str(python), '-B', '-m', 'mtstudio.studio.studio_ctl', 'update', '--port', str(int(port)), *(['--force'] if force else [])]
    environment = {**os.environ, studio_ctl.HANDOVER: '1'}       # the updater takes the lock over: it outlives this server
    try:
        out = open(log, 'wb')
        try:
            if platform.startswith('win'):
                launch(command, cwd=str(repo), stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, env=environment,
                       creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0) | getattr(subprocess, 'CREATE_NEW_PROCESS_GROUP', 0))
            else:       # its own session, so stopping this server does not stop the update that is restarting it
                launch(command, cwd=str(repo), stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, env=environment, start_new_session=True)
        finally:
            out.close()
    except BaseException:       # nothing was started: the next press must not be refused
        studio_ctl.release_update_lock(lock)
        raise
    return {'started': True, 'log': 'output/update-studio.log'}
