"""Track running Studios so studio_ctl can find them by port."""
from __future__ import annotations

import json
import os
import socket
import subprocess
from datetime import datetime, timezone
from pathlib import Path


def registry_dir() -> Path:
    override = os.environ.get('MT_STUDIO_REGISTRY')
    if override:
        return Path(override)
    base = os.environ.get('LOCALAPPDATA') or os.environ.get('XDG_STATE_HOME') or str(Path.home() / '.local' / 'state')
    return Path(base) / 'MTStudio' / 'studios'


def port_open(port: int, host: str = '127.0.0.1', timeout: float = 0.4) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _branch(repo_root: Path) -> str:
    try:
        out = subprocess.run(['git', 'rev-parse', '--abbrev-ref', 'HEAD'], cwd=str(repo_root), capture_output=True, text=True, timeout=3,
                             creationflags=0x08000000 if os.name == 'nt' else 0)
        return out.stdout.strip() if out.returncode == 0 else ''
    except (OSError, subprocess.SubprocessError):
        return ''


def _read(path: Path):
    try:
        entry = json.loads(path.read_text(encoding='utf-8'))
        return entry if isinstance(entry, dict) and isinstance(entry.get('port'), int) else None
    except (OSError, ValueError):
        return None


def pid_alive(pid) -> bool:
    """Whether a process with this id is running (as workspace_warm checks its parent). Unknown ids count as dead."""
    if not isinstance(pid, int) or pid <= 0:
        return False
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
    except PermissionError:     # someone else's process: it exists
        return True
    except OSError:
        return False


def live(directory: Path | None = None) -> list[dict]:
    """The Studios that are running now. A file whose port does not answer and whose process has gone (a Studio that
    was killed) is deleted. A busy Studio can miss the 0.4 s connect: its process is still there, so it gets a longer try, and its
    file is kept even when that misses too (it registers only once, at start)."""
    directory = directory or registry_dir()
    entries = []
    if not directory.is_dir():
        return entries
    for path in directory.glob('*.json'):
        entry = _read(path)
        if entry and port_open(entry['port']):
            entries.append(entry)
        elif entry and pid_alive(entry.get('pid')):
            if port_open(entry['port'], timeout=2.0):
                entries.append(entry)
        else:
            try:
                path.unlink()
            except OSError:
                pass
    return sorted(entries, key=lambda e: e.get('port', 0))


def register(port: int, library_root, host: str = '127.0.0.1', repo_root: Path | None = None,
             directory: Path | None = None) -> dict:
    """Record this Studio as running on `port`."""
    directory = directory or registry_dir()
    directory.mkdir(parents=True, exist_ok=True)
    entry = {'port': port, 'pid': os.getpid(), 'host': host, 'library_root': str(library_root),
             'folder': Path(repo_root).name if repo_root else '', 'branch': _branch(repo_root) if repo_root else '',
             'started': datetime.now(timezone.utc).isoformat(timespec='seconds')}
    target = directory / f'{port}.json'
    temporary = directory / f'{port}.json.{os.getpid()}.tmp'
    temporary.write_text(json.dumps(entry, indent=1), encoding='utf-8')
    os.replace(temporary, target)
    return entry


def unregister(entry: dict, directory: Path | None = None) -> None:
    path = (directory or registry_dir()) / f"{entry['port']}.json"
    current = _read(path)
    if current and current.get('pid') == entry.get('pid'):      # not a newer Studio that took the port after this one died
        try:
            path.unlink()
        except OSError:
            pass
