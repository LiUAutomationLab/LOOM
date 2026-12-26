"""What the About dialog shows: the build this server is running and what it runs on."""
import json
import threading
import os
import platform
import subprocess
from datetime import datetime, timezone
from functools import lru_cache
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STARTED = datetime.now(timezone.utc).isoformat(timespec='seconds')      # when this server process began
# The options this server was started with that a restart must give again (studio_ctl start --restart and update): the server's
# main() fills it. Without them a restart dropped --no-warm and --static.
LAUNCH: dict = {}


def _git(*args):
    try:
        out = subprocess.run(['git', *args], cwd=ROOT, capture_output=True, text=True, timeout=3,
                             creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))   # a Studio with no console of its own must not open one for every git call
        return out.stdout.strip() if out.returncode == 0 else ''
    except (OSError, subprocess.SubprocessError):
        return ''


def _package(name):
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return ''


_working_out = threading.Lock()


def about():
    """What this Studio is (version, commit, packages), worked out once. One caller works it out while any other waits: the server starts
    it on a thread (studio_freshness.note_start), and a window asking meanwhile must get that same answer, not ask git again later."""
    with _working_out:
        return _about()


@lru_cache(maxsize=1)
def _about():
    try:
        version = json.loads((ROOT / 'ui' / 'package.json').read_text(encoding='utf-8')).get('version', '')
    except (OSError, ValueError):
        version = ''
    try:
        import OCP  # noqa: F401  the native kernel: without it only points and lines evaluate
        kernel = True
    except ImportError:
        kernel = False
    return {
        'version': version,
        'commit': _git('rev-parse', '--short', 'HEAD'),
        'commit_date': _git('log', '-1', '--format=%cs'),
        'branch': _git('rev-parse', '--abbrev-ref', 'HEAD'),
        'python': platform.python_version(),
        'kernel': kernel,
        'kernel_version': _package('cadquery-ocp'),
    }


def identity(library_root=None, host=None, port=None):
    """About, plus who this server is: its process, checkout, library and address. The start and update scripts ask for it to know which
    Studio is on a port and whose it is (see studio_ctl); the About dialog ignores the extra fields."""
    library = library_root or ROOT / 'model_library'
    try:
        from mtstudio.knowledge.mt_knowledge import link_warnings
        warnings = link_warnings(library)
    except Exception:   # about must always answer
        warnings = []
    return {**about(), 'pid': os.getpid(), 'root': str(ROOT), 'library_root': str(library), 'started': STARTED,
            'host': host, 'port': port, 'library_warnings': warnings, 'launch': dict(LAUNCH)}


about.cache_clear = _about.cache_clear      # as when about was the cached function itself
