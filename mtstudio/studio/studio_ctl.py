"""Start, find, stop and update a Studio: one implementation for Windows, macOS and Linux.

The scripts at the repository root (studio.ps1 on Windows, studio.sh on macOS and Linux) only pass their options here, so a fix is made
once. Everything about *which* Studio is where comes from the Studio itself: it answers /api/about with its process id, its checkout and
its library, and writes a small file in the registry (studio_registry) when it starts. No process-inspection library is needed.

    python -m mtstudio.studio.studio_ctl list
    python -m mtstudio.studio.studio_ctl start  [--port N] [--host H] [--background] [--open|--no-open] [--restart] [--build] [--force]
    python -m mtstudio.studio.studio_ctl stop   [--port N] [--force]
    python -m mtstudio.studio.studio_ctl update [--port N] [--check] [--dry-run] [--no-pull] [--no-build] [--no-restart] [--no-merge] [--force]
    python -m mtstudio.studio.studio_ctl stable [--port N] [--path DIR] [--ref REF]

A *stable checkout* is a second folder (a detached git worktree, by default <this folder>-stable) that nobody edits. The Studio you keep open runs
from it and the update only moves it to origin/main, so a half-finished edit by a session in the working checkout never runs live and the
stale-code chip stops flapping. `stable` makes it and moves the Studio on --port into it; from then on `update --port N` (from either checkout)
and the window's Update button keep it current.

What it settles, in the words of the people who ran into it:

* "It says a Studio is already running and I cannot find it": the message now names the address, the checkout it belongs to, its commit, when it
  started and whether its code is behind; a Studio of this checkout is opened; one of another checkout leaves yours to start on the next free port.
* "The update did not update anything": the reasons it used to stop (a Studio that was started by `studio start` and so has no library argument,
  a checkout with a commit of its own that origin lacks) are handled, and whatever still stops it says so first and last, with the way on.
* "Reload did not reload": a start now says when the interface build is older than its source (the page cannot show what was never built), and
  the window's Update button works on macOS too.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from datetime import datetime
from pathlib import Path

from mtstudio.studio import studio_registry as registry

REPO = Path(__file__).resolve().parents[2]
DEFAULT_PORT = 3031
WINDOWS = os.name == 'nt'
NO_WINDOW, DETACHED, NEW_GROUP = 0x08000000, 0x00000008, 0x00000200
SERVER_MODULE = 'mtstudio.studio.studio_server'


def say(text: str = '') -> None:
    print(text, flush=True)


# ------------------------------------------------------------------ small helpers
def same_path(a, b) -> bool:
    def norm(value):
        return os.path.normcase(os.path.realpath(str(value))).rstrip('\\/')
    return norm(a) == norm(b)


def venv_python(repo: Path | None = None) -> Path | None:
    repo = repo or REPO
    for candidate in (repo / '.venv' / 'Scripts' / 'python.exe', repo / '.venv' / 'bin' / 'python'):
        if candidate.is_file():
            return candidate
    return None


_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))      # a proxy in the environment must never sit between us and localhost


def ask(port: int, path: str, timeout: float = 2.5):
    """(decoded JSON or None, HTTP status or 0) of a GET on this computer's port."""
    try:
        with _OPENER.open(f'http://127.0.0.1:{port}{path}', timeout=timeout) as reply:
            return json.loads(reply.read().decode('utf-8', 'replace')), reply.status
    except urllib.error.HTTPError as error:
        return None, error.code
    except (OSError, ValueError):
        return None, 0


def port_open(port: int) -> bool:
    return registry.port_open(port, timeout=0.5)


def port_free(port: int) -> bool:
    return not port_open(port)


def free_port_from(start: int, limit: int = 60) -> int | None:
    for port in range(start, start + limit):
        if port_free(port):
            return port
    return None


def stamp(text: str) -> str:
    """An ISO time as the local clock reads it, for people."""
    try:
        return datetime.fromisoformat(text).astimezone().strftime('%Y-%m-%d %H:%M')
    except (TypeError, ValueError):
        return text or 'unknown'


def run(command: list[str], cwd: Path | None = None, timeout: float | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(command, cwd=str(cwd or REPO), capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout,
                          stdin=subprocess.DEVNULL, creationflags=NO_WINDOW if WINDOWS else 0)


def git(*arguments: str, check: bool = True) -> str:
    result = run(['git', *arguments])
    if check and result.returncode != 0:
        raise RuntimeError(f'git {" ".join(arguments)} failed: {(result.stderr or result.stdout).strip()}')
    return result.stdout.strip()


def how(command: str, *options: str, port: int | None = None) -> str:
    """The command to type for this, on this kind of computer: how('stop', port=3031) -> '.\\studio.ps1 stop -Port 3031' (Windows) or
    './studio.sh stop --port 3031'. Options are written the Windows way ('-Restart') and become '--restart' elsewhere."""
    if port is not None:
        options = (*options, '-Port', str(port))
    if WINDOWS:
        return ' '.join(['.\\studio.ps1', command, *options])
    flags = [f'--{re.sub(r"(?<!^)(?=[A-Z])", "-", option[1:]).lower()}' if option.startswith('-') else option for option in options]
    return ' '.join(['./studio.sh', command, *flags])


def confirm(question: str) -> bool:
    """Ask only when a person is there to answer; a script, a log or the window's Update button gets 'no' and is told how to say yes."""
    if not sys.stdin or not sys.stdin.isatty():
        return False
    try:
        return input(f'{question} [y/N] ').strip().lower() in {'y', 'yes'}
    except EOFError:
        return False


# ------------------------------------------------------------------ who is on a port
def parse_netstat(text: str, port: int) -> int | None:
    """The process id listening on `port` in the output of `netstat -ano`. Read by the shape of the columns: a listening line has
    port 0 as its foreign address. The word LISTENING is translated
    (LYSSNAR on Swedish Windows, ABHÖREN on German), so matching it found no Studio there."""
    for line in text.splitlines():
        parts = line.split()
        if (len(parts) >= 5 and parts[0].upper().startswith('TCP') and parts[2].endswith(':0') and parts[1].rsplit(':', 1)[-1] == str(port)
                and parts[-1].isdigit()):
            return int(parts[-1])
    return None


def pid_on_port(port: int) -> int | None:
    try:
        if WINDOWS:
            return parse_netstat(run(['netstat', '-ano', '-p', 'tcp'], timeout=15).stdout, port)
        out = run(['lsof', '-nP', f'-iTCP:{port}', '-sTCP:LISTEN', '-t'], timeout=15).stdout.split()
        return int(out[0]) if out else None
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def process_command(pid: int) -> str:
    try:
        if WINDOWS:
            return run(['powershell', '-NoProfile', '-Command', f'(Get-CimInstance Win32_Process -Filter "ProcessId={int(pid)}").CommandLine'], timeout=20).stdout.strip()
        return run(['ps', '-p', str(int(pid)), '-o', 'command='], timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ''


def probe(port: int) -> dict | None:
    """What the Studio on `port` says about itself, or None when nothing there answers as a Studio."""
    about, _ = ask(port, '/api/about')
    if not isinstance(about, dict) or 'commit' not in about or 'kernel' not in about:
        return None
    entry = registry._read(registry.registry_dir() / f'{port}.json') or {}
    fresh, _ = ask(port, '/api/freshness')
    state = fresh if isinstance(fresh, dict) and 'server_stale' in fresh else None      # None: a server older than the check cannot say
    return {'port': port, 'url': f'http://127.0.0.1:{port}/', 'commit': about.get('commit') or '', 'branch': about.get('branch') or '',
            'kernel': bool(about.get('kernel')), 'pid': about.get('pid') or entry.get('pid'), 'root': about.get('root') or '',
            'library_root': about.get('library_root') or entry.get('library_root') or '', 'host': about.get('host') or entry.get('host') or '127.0.0.1',
            'started': about.get('started') or entry.get('started') or '', 'fresh': state,
            'launch': about.get('launch') if isinstance(about.get('launch'), dict) else {},
            'page_seen_ago': about.get('page_seen_ago')}


PAGE_SEEN_SECONDS = 150   # an open page asks every half minute; a background tab may be slowed to once a minute


def page_open(info: dict | None) -> bool:
    """Is a Studio page already open on this server (its status bar asked lately)? Then no second browser tab is opened."""
    seen = (info or {}).get('page_seen_ago')
    return isinstance(seen, (int, float)) and seen < PAGE_SEEN_SECONDS


def fresh_url(url: str) -> str:
    """The address a launched tab opens: ?fresh=1 starts on the Start screen without reopening last time's models."""
    return url.rstrip('/') + '/?fresh=1'


def belongs_here(info: dict, repo: Path | None = None) -> bool | None:
    """True when the Studio runs this checkout's code, False when another's, None when it cannot say (an old server with no registry file)."""
    repo = repo or REPO
    if info.get('root'):
        return same_path(info['root'], repo)
    if info.get('library_root'):
        return same_path(Path(info['library_root']).parent, repo)
    return None


def code_state(info: dict) -> str:
    fresh = info.get('fresh')
    if fresh is None:
        return 'unknown (this server is older than the check: restart it to be sure)'
    if fresh.get('server_stale'):
        return f"BEHIND the files on disk ({fresh.get('changed_count', 0)} code file(s) changed since it started): needs a restart"
    return 'current'


def describe(info: dict, repo: Path | None = None) -> list[str]:
    repo = repo or REPO
    here = belongs_here(info, repo)
    owner = 'this checkout' if here else ('ANOTHER checkout' if here is False else 'a checkout that cannot be told')
    where = info.get('root') or (str(Path(info['library_root']).parent) if info.get('library_root') else 'unknown folder')
    lines = [f"  address:   {info['url']}",
             f"  checkout:  {where}  ({owner}; {info.get('branch') or '?'} at {info.get('commit') or '?'})",
             f"  started:   {stamp(info.get('started', ''))}, process {info.get('pid') or '?'}" + ('' if info.get('host') in ('127.0.0.1', 'localhost', '', None) else f", reachable from the network ({info['host']})"),
             f"  code:      {code_state(info)}"]
    if not info.get('kernel'):
        lines.append('  WARNING:   its geometry kernel (Open CASCADE) is not available, so solids fail: it was not started with the project Python')
    return lines


def busy_message(port: int, reason: str) -> str:
    """What the server prints when it cannot take its port: who has it, where, and what to do (the old message said only 'in use')."""
    info = probe(port)
    lines = [f'Port {port} is already in use ({reason}).']
    if info:
        here = belongs_here(info)
        lines.append('It is a Studio' + (' of this checkout' if here else ' of ANOTHER checkout' if here is False else '') + ':')
        lines += describe(info)
        lines.append(f"Open {info['url']} to use it, or stop it first ({how('stop', port=port)}),")
        lines.append('or start this one on a free port with --port N.')
    else:
        pid = pid_on_port(port)
        lines.append(f'Something that is not a Studio holds it' + (f' (process {pid}: {process_command(pid)[:120]}).' if pid else '.'))
        lines.append('Start this one on a free port with --port N.')
    return chr(10).join(lines)


def working_on(port: int) -> str:
    """What an assistant is doing in the Studio on `port`, in one sentence; '' when nothing is, or an older Studio cannot tell."""
    reply, _ = ask(port, '/api/working', timeout=10)
    return str(reply.get('say') or '') if isinstance(reply, dict) else ''


def held_by_work(port: int, force: bool, command: str, then: str = 'Nothing was stopped.') -> bool:
    """True, with a plain sentence, when an agent run or a Chat build works in the Studio on `port` and --force was not given."""
    busy = working_on(port)
    if not busy:
        return False
    if force:
        say(f'{busy} Going on all the same: it is stopped with the Studio.')
        return False
    say(f'STOPPED: {busy} {then}')
    say(f"Wait until it is done, or stop it all the same with:  {how(command, *(['-Restart'] if command == 'start' else []), '-Force', port=port)}")
    return True


def stop_studio(port: int) -> bool:
    """Stop the Studio on `port` (only a Studio: anything else on the port is left alone). True when the port is free afterwards."""
    info = probe(port)
    pid = (info or {}).get('pid') or pid_on_port(port)
    if not pid:
        say(f'Nothing is listening on port {port}.')
        return port_free(port)
    if not info and SERVER_MODULE not in process_command(int(pid)):
        say(f'Port {port} is held by something that is not a Studio server (process {pid}); not touching it.')
        return False
    pid = int(pid)
    if WINDOWS:
        run(['taskkill', '/PID', str(pid), '/F'], timeout=30)       # no /T: the window's Update runs from a child of this server and must survive it
    else:
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        for _ in range(20):
            time.sleep(0.2)
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                break
        else:
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
    for _ in range(50):
        if port_free(port):
            say(f'Stopped the Studio on port {port} (process {pid}).')
            return True
        time.sleep(0.2)
    say(f'Port {port} is still in use after stopping process {pid}.')
    return False


def find_studios() -> list[dict]:
    """Every Studio running on this computer: the registered ones plus the usual ports, each asked for what it is."""
    ports = {entry['port'] for entry in registry.live()} | {DEFAULT_PORT, 3033, 3081}
    found = []
    for port in sorted(ports):
        if port_open(port):
            info = probe(port)
            if info:
                found.append(info)
    return found


def list_studios() -> int:
    studios = find_studios()
    if not studios:
        say('No Studio is running on this computer.')
        say(f"Start one with:  {how('start')}")
        return 0
    say(f'{len(studios)} Studio(s) running on this computer:')
    for info in studios:
        say('')
        say(f"Port {info['port']}:")
        for line in describe(info):
            say(line)
    return 0


# ------------------------------------------------------------------ the interface build
def newest_ui_source(repo: Path | None = None) -> float:
    repo = repo or REPO
    newest = 0.0
    ui = repo / 'ui'
    for name in ('index.html', 'package.json'):
        if (ui / name).is_file():
            newest = max(newest, (ui / name).stat().st_mtime)
    for path in (ui / 'src').rglob('*') if (ui / 'src').is_dir() else []:
        if path.is_file():
            newest = max(newest, path.stat().st_mtime)
    return newest


SOURCE_STAMP = '.mt-source-stamp'   # in ui/dist: the fingerprint of the sources a build was made from


def ui_source_fingerprint(repo: Path | None = None) -> str:
    """A hash of what the interface is built from (index.html, package files, public/ and src/), by content, not by file times."""
    import hashlib
    repo = repo or REPO
    ui = repo / 'ui'
    files = [ui / name for name in ('index.html', 'package.json', 'package-lock.json')]
    for folder in ('src', 'public'):
        if (ui / folder).is_dir():
            files += [path for path in (ui / folder).rglob('*') if path.is_file()]
    digest = hashlib.sha256()
    for path in sorted(path for path in files if path.is_file()):
        digest.update(path.relative_to(ui).as_posix().encode('utf-8') + b'\0')
        try:
            digest.update(path.read_bytes())
        except OSError:
            digest.update(b'?')   # a file being written right now: unreadable is a change too
        digest.update(b'\0')
    return digest.hexdigest()


def ui_stale(repo: Path | None = None) -> bool:
    """Whether ui/dist was not built from the sources as they are now.

    A build made by build_ui records the sources' fingerprint from before it started, so a source edited while a build runs (the build
    then finishes after the edit, with the old code) still counts as stale; comparing file times alone said "current" there. A build
    made another way (npm run build by hand) has no record, and file times are the best there is."""
    repo = repo or REPO
    built = repo / 'ui' / 'dist' / 'index.html'
    if not built.is_file():
        return True
    stamp = repo / 'ui' / 'dist' / SOURCE_STAMP
    if stamp.is_file() and stamp.stat().st_mtime >= built.stat().st_mtime - 5:   # the record belongs to this build, not an older one
        return stamp.read_text(encoding='utf-8').strip() != ui_source_fingerprint(repo)
    return built.stat().st_mtime < newest_ui_source(repo)


ASSETS_KEPT_DAYS = 7


def _keep_assets(assets: Path) -> dict[str, tuple]:
    """The files of the build before this one. A tab opened before a rebuild still asks for its own chunks when it opens the sketch editor or a
    panel, and they were gone (the user, 2026-12-22: "Failed to fetch dynamically imported module ... SketchEditor-C_uNnppM.js")."""
    if not assets.is_dir():
        return {}
    cutoff = time.time() - ASSETS_KEPT_DAYS * 86400
    return {item.name: (item.read_bytes(), item.stat().st_mtime) for item in assets.iterdir() if item.is_file() and item.stat().st_mtime >= cutoff}


def _restore_assets(assets: Path, earlier: dict[str, tuple]) -> None:
    """Put back the earlier build's files the new build did not make, for a week from when they were built. A name holds its content (Vite names
    them by it), so a file of the same name is the same file."""
    if not assets.is_dir():
        return
    for name, (content, built) in earlier.items():
        if not (assets / name).exists():
            (assets / name).write_bytes(content)
            os.utime(assets / name, (built, built))   # its own age: it goes a week after it was built, not after the last rebuild


def build_ui(repo: Path | None = None) -> bool:
    repo = repo or REPO
    ui = repo / 'ui'
    if not (ui / 'node_modules').is_dir():
        say(f'STOPPED: {ui / "node_modules"} is missing; run setup.ps1 (Windows) or ./setup-mac.sh (macOS) first.')
        return False
    fingerprint = ui_source_fingerprint(repo)   # before the build reads the sources: an edit during the build makes it stale
    npm = 'npm.cmd' if WINDOWS else 'npm'
    earlier = _keep_assets(ui / 'dist' / 'assets')
    result = run([npm, 'run', 'build'], cwd=ui)
    _restore_assets(ui / 'dist' / 'assets', earlier)
    if result.returncode != 0:
        for line in (result.stderr + result.stdout).strip().splitlines()[-15:]:
            say(f'  {line}')
        say('STOPPED: the interface build failed. The running Studio is untouched, but ui/dist may be partly written: rebuild it before relying on it.')
        return False
    if (ui / 'dist').is_dir():
        (ui / 'dist' / SOURCE_STAMP).write_text(fingerprint, encoding='utf-8')
    return True


# ------------------------------------------------------------------ starting
def server_command(host: str, port: int, library: str | None = None, launch: dict | None = None) -> list[str]:
    """The command that starts a Studio, preserving its static directory and no-warm option on restart."""
    python = venv_python() or Path(sys.executable)
    command = [str(python), '-B', '-m', SERVER_MODULE, '--host', host, '--port', str(port)]
    launch = launch if isinstance(launch, dict) else {}
    if library:
        command += ['--library-root', library]
    if launch.get('static'):
        command += ['--static', str(launch['static'])]
    if launch.get('no_warm'):
        command.append('--no-warm')
    return command


# The chat settings that, found in a server's environment, override Preferences > Assistant and lock its model list ("Environment variables
# named MT_CHAT_... are set on this computer and override this page"). A Studio started or restarted here does not inherit them from
# the shell that ran this: a session that had loaded .env into its shell restarted 3031 with three of them, and the model could no longer
# be chosen (2026-12-07). .env and Preferences still give the model. MT_KEEP_CHAT_ENV=1 keeps them on purpose. The same names as
# studio_chat.ModelConfig.load reads (a test checks they agree).
CHAT_OVERRIDES = ('MT_CHAT_PROVIDER', 'MT_CHAT_MODEL', 'MT_CHAT_BASE_URL', 'MT_CHAT_API_KEY', 'MT_CHAT_INCLUDE_SOURCE', 'MT_CHAT_NUM_CTX',
                  'MT_CHAT_MODE', 'MT_CHAT_REQUEST_MODEL', 'MT_CHAT_ROUTER', 'MT_CHAT_LOOK_AFTER', 'MT_CHAT_TOOLS', 'MT_CHAT_VISION')


def studio_environment(environment=None) -> dict:
    environment = dict(os.environ if environment is None else environment)
    if environment.get('MT_KEEP_CHAT_ENV') == '1':
        return environment
    return {key: value for key, value in environment.items() if key not in CHAT_OVERRIDES}


def spawn_background(command: list[str], log: Path) -> None:
    log.parent.mkdir(parents=True, exist_ok=True)
    out = open(log, 'ab')
    options = {'cwd': str(REPO), 'stdin': subprocess.DEVNULL, 'stdout': out, 'stderr': subprocess.STDOUT, 'env': studio_environment()}
    if WINDOWS:
        options['creationflags'] = NO_WINDOW | NEW_GROUP      # a hidden console of its own: DETACHED made the venv launcher's child open a visible, empty terminal window
    else:
        options['start_new_session'] = True
    try:
        subprocess.Popen(command, **options)
    finally:
        out.close()


def wait_for_studio(port: int, seconds: float = 90) -> dict | None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        info = probe(port)
        if info:
            return info
        time.sleep(0.5)
    return None


def open_page(url: str) -> None:
    try:
        webbrowser.open(url)
    except Exception:       # no browser here: the address has been printed
        pass


def python_note() -> None:
    # the Windows download has no .venv: its own Python carries Open CASCADE (tools/build_windows_download.py)
    if venv_python() is None and importlib.util.find_spec('OCP') is None:
        say('WARNING: the project Python (.venv) was not found, so this uses the system Python, which has no Open CASCADE: solids will fail.')
        say('         Run setup.ps1 (Windows) or ./setup-mac.sh (macOS) first.')


def start(port: int | None, host: str, background: bool, open_it: bool | None, restart: bool, build: bool, force: bool = False) -> int:
    explicit = port is not None
    port = port or DEFAULT_PORT
    python_note()
    if build or not (REPO / 'ui' / 'dist' / 'index.html').is_file():
        if not (REPO / 'ui' / 'dist' / 'index.html').is_file() and not build:
            say('The interface is not built yet: building it now (one time).')
        if not build_ui():
            return 1
    elif ui_stale():
        if (REPO / 'ui' / 'node_modules').is_dir():   # a restart always shows the newest interface: the build is redone here, so nobody has to remember -Build
            say('The interface build is older than its source: rebuilding it now.')
            if not build_ui():
                return 1
        else:
            say('NOTE: the interface build is older than the interface source, so the page cannot show newer changes (reload will not help).')
            say(f"      Rebuild it with:  {how('start', '-Build')}   or  {how('update')}")
    if open_it is None:
        open_it = bool(sys.stdin and sys.stdin.isatty())          # a person at a terminal gets the page; a script does not
    info = probe(port)
    launch = {}
    if info:
        here = belongs_here(info)
        if here is not False and not restart:
            say(f'A Studio is already running on port {port}. It is yours, no second one is needed:')
            for line in describe(info):
                say(line)
            stale = (info.get('fresh') or {}).get('server_stale') or info.get('fresh') is None
            if stale and confirm('Its code is behind the files on disk (or cannot be told). Restart it on the latest code now?'):
                restart = True
            else:
                if stale:
                    say(f"To run the latest code, restart it:  {how('start', '-Restart', port=port)}")
                if open_it and page_open(info):
                    say('It is already open in a browser tab: switch to that tab (no new tab opened).')
                elif open_it:
                    say('Opening it in your browser.')
                    open_page(fresh_url(info['url']))
                else:
                    say(f"Open that address in your browser. To stop it:  {how('stop', port=port)}")
                return 0
        if restart and here is not False:
            if held_by_work(port, force, 'start'):
                return 1
            if open_it and page_open(info):   # the open tab finds the restarted Studio itself: no second tab
                say('A browser tab is already open on it: it reconnects after the restart (no new tab opened).')
                open_it = False
            host = info.get('host') or host
            launch = info.get('launch') or {}
            if not stop_studio(port):
                return 1
        elif here is False:
            say(f'Port {port} is used by a Studio of ANOTHER checkout (not the code in {REPO}):')
            for line in describe(info):
                say(line)
            if explicit:
                say(f"You asked for that port, so nothing was started. Pick another port, or stop that Studio first ({how('stop', port=port)}).")
                return 2
            chosen = free_port_from(port + 1)
            if chosen is None:
                say('No free port found after it.')
                return 2
            say(f'Starting yours on port {chosen} instead.')
            port = chosen
    elif port_open(port):
        pid = pid_on_port(port)
        command = process_command(pid) if pid else ''
        say(f'Port {port} is in use by something that is not a Studio' + (f' (process {pid}: {command[:120]})' if pid else '') + '.')
        if explicit:
            say(f"Pick another port ({how('start', '-Port', 'N')}), or stop that program.")
            return 2
        chosen = free_port_from(port + 1)
        if chosen is None:
            say('No free port found after it.')
            return 2
        say(f'Starting yours on port {chosen} instead.')
        port = chosen
    command = server_command(host, port, launch=launch)
    url = f'http://127.0.0.1:{port}/'
    if background:
        log = REPO / 'output' / f'studio-{port}.log'
        spawn_background(command, log)
        up = wait_for_studio(port)
        if not up:
            say(f"The Studio did not answer within 90 s. Run it in a window to see why ({how('start')}, without background); the log is {log}.")
            return 1
        say(f'LOOM is running in the background: {url}')
        say(f"Stop it with:  {how('stop', port=port)}")
        if open_it:
            open_page(fresh_url(url))
        return 0
    say(f'Starting LOOM at {url}   (Ctrl+C stops it)')
    if open_it:
        threading.Thread(target=lambda: (wait_for_studio(port) and open_page(fresh_url(url))), daemon=True).start()
    try:
        return subprocess.call(command, cwd=str(REPO))
    except KeyboardInterrupt:
        return 0


# ------------------------------------------------------------------ updating
def plan_pull(ahead: int, behind: int, dirty: list[str], incoming: list[str], no_merge: bool) -> tuple[str, str]:
    """What to do about origin: ('none'|'fast-forward'|'merge'|'stop', a sentence). Pure, so it can be tested."""
    if behind == 0:
        return 'none', ''
    overlap = sorted(set(incoming) & set(dirty))
    if overlap:
        return 'stop', ('the pull would change files that also have uncommitted edits here: ' + ', '.join(overlap)
                        + '. Commit or set those edits aside first. Nothing was changed.')
    if ahead == 0:
        return 'fast-forward', f'pull {behind} commit(s) ({len(incoming)} files)'
    if no_merge:
        return 'stop', (f'this checkout has {ahead} commit(s) that origin does not, and origin has {behind} that it does not: it has diverged. '
                        'Nothing was changed (without --no-merge the update would merge origin into it).')
    return 'merge', f'merge {behind} commit(s) from origin into this checkout\'s {ahead} of its own ({len(incoming)} files)'


def studios_to_update(port: int | None, repo: Path | None = None) -> tuple[list[dict], list[str]]:
    repo = repo or REPO
    """The Studios the update restarts, and the notes about ones it leaves alone. With --port: that one. Without: every Studio of this checkout."""
    notes = []
    if port is not None:
        info = probe(port)
        if info is None:
            if port_open(port):
                notes.append(f'Port {port} is held by something that is not a Studio; not touching it.')
            return [], notes
        if belongs_here(info, repo) is False:
            notes.append(f'The Studio on port {port} belongs to another checkout ({info.get("root") or Path(info["library_root"]).parent}); not touching it.')
            return [], notes
        return [info], notes          # unknown ownership is taken as yours when you named the port
    mine = []
    for info in find_studios():
        if belongs_here(info, repo):
            mine.append(info)
        else:
            notes.append(f'Port {info["port"]}: a Studio of {"another checkout" if belongs_here(info, repo) is False else "a checkout that cannot be told"}; left alone (name its port to update it).')
    return mine, notes


# One update at a time per checkout. Two at once (the window's button pressed twice, or the button and a terminal) pulled and built
# over each other, and the second truncated the first one's log. The lock file holds the id of the process doing the update; a file
# whose process has gone is stale and taken over. The window's button takes it with the server's id and the updater it starts takes
# it over (HANDOVER in its environment), because the update stops that server.
UPDATE_BUSY = 'An update is already running'
HANDOVER = 'MT_UPDATE_LOCK_HANDOVER'


def update_lock_path(repo: Path | None = None) -> Path:
    return Path(repo or REPO) / 'output' / 'update.lock'


def take_update_lock(path: Path, pid: int | None = None) -> bool:
    """Create the lock file with `pid` in it; False when a running process already holds it."""
    pid = pid or os.getpid()
    path.parent.mkdir(parents=True, exist_ok=True)
    for _ in range(2):
        try:
            descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            try:
                holder = int(path.read_text(encoding='utf-8').strip() or 0)
            except (OSError, ValueError):
                holder = 0
            if holder and registry.pid_alive(holder):      # this process too: the button pressed twice
                return False
            try:
                path.unlink()       # stale: its process has gone
            except OSError:
                pass
            continue
        with os.fdopen(descriptor, 'w', encoding='utf-8') as handle:
            handle.write(str(pid))
        return True
    return False


def release_update_lock(path: Path, pid: int | None = None) -> None:
    """Remove the lock file if `pid` (this process) holds it."""
    try:
        if path.read_text(encoding='utf-8').strip() == str(pid or os.getpid()):
            path.unlink()
    except (OSError, ValueError):
        pass


def update(port: int | None, check: bool, dry_run: bool, no_pull: bool, no_build: bool, no_restart: bool, no_merge: bool, force: bool) -> int:
    if check or dry_run:        # these only look
        return _update(port, check, dry_run, no_pull, no_build, no_restart, no_merge, force)
    lock = update_lock_path()
    if os.environ.pop(HANDOVER, None) and lock.is_file():      # started by the window's button, which took the lock for us
        lock.write_text(str(os.getpid()), encoding='utf-8')
    elif not take_update_lock(lock):
        say(f'STOPPED: {UPDATE_BUSY} for this checkout (see {lock}). Nothing was changed.')
        return 1
    try:
        return _update(port, check, dry_run, no_pull, no_build, no_restart, no_merge, force)
    finally:
        release_update_lock(lock)


def _update(port: int | None, check: bool, dry_run: bool, no_pull: bool, no_build: bool, no_restart: bool, no_merge: bool, force: bool) -> int:
    try:
        branch = git('rev-parse', '--abbrev-ref', 'HEAD')
        follow = branch == 'HEAD'          # a detached checkout is a stable one: it only ever moves to origin/main
        if follow:
            branch = 'main'
        head = git('rev-parse', '--short', 'HEAD')
        dirty = [line for line in git('diff', '--name-only', 'HEAD').splitlines() if line]
    except RuntimeError as error:
        say(f'STOPPED: {error}')
        return 1
    studios, notes = studios_to_update(port)
    say(f'Checkout:  {REPO}  (' + (f'stable, following origin/main, at {head}' if follow else f'{branch} at {head}') + ')')
    if studios:
        for info in studios:
            say(f"Studio:    port {info['port']} reports commit {info['commit']} ({info['branch']}); code {code_state(info)}")
    else:
        say('Studio:    ' + (f'nothing is running on port {port}' if port is not None else 'no Studio of this checkout is running'))
    for note in notes:
        say(f'           {note}')
    fetched = run(['git', 'fetch', '--quiet', 'origin'])
    if fetched.returncode != 0:
        say(f'Could not reach origin ({(fetched.stderr or "").strip().splitlines()[0] if fetched.stderr.strip() else "no answer"}); going on with what is here.')
    upstream = f'origin/{branch}'
    have = run(['git', 'rev-parse', '--verify', '--quiet', upstream]).returncode == 0
    ahead = behind = 0
    if have:
        ahead, behind = (int(n) for n in git('rev-list', '--left-right', '--count', f'HEAD...{upstream}').split())
    say('Origin:    ' + (f'no {upstream} to compare with' if not have else f'this checkout is level with {upstream}' if not behind and not ahead
                         else f'this checkout is {behind} behind and {ahead} ahead of {upstream}'))
    if dirty:
        say(f'Uncommitted edits here ({len(dirty)}): {", ".join(dirty)}')
    stale_ui = ui_stale()
    say('')
    say('Interface build:  ' + ('STALE (not built from the interface source as it is now): needs a rebuild' if stale_ui else 'current'))
    say('Files on disk:    ' + (f'BEHIND origin by {behind} commit(s): needs a pull' if behind else 'current'))
    restarting = [info for info in studios if 'commit' in info] if not no_restart else []
    if check:
        for info in restarting:
            busy = working_on(info['port'])
            if busy:
                say(f"Working now:      port {info['port']}: {busy} An update waits for it (or use --force).")
        return 0
    if not dry_run and any(held_by_work(info['port'], force, 'update', 'Nothing was changed.') for info in restarting):   # before the pull and the build
        return 1

    # 1. origin
    if not no_pull and have:
        incoming = [line for line in git('diff', '--name-only', 'HEAD', upstream).splitlines() if line]
        action, sentence = plan_pull(ahead, behind, dirty, incoming, no_merge or follow)
        if follow and action == 'stop' and ahead and not set(incoming) & set(dirty):
            sentence = f'this stable checkout has {ahead} commit(s) that origin/main lacks; it must only follow origin/main. Nothing was changed.'
        if action == 'stop':
            say(f'STOPPED: {sentence}')
            return 1
        if action != 'none':
            say('')
            if dry_run:
                say(f'Would {sentence}.')
            else:
                before = head
                try:
                    say(f'Doing: {sentence}...')
                    if action == 'fast-forward' and follow:
                        git('checkout', '--detach', '--quiet', upstream)
                    elif action == 'fast-forward':
                        git('pull', '--ff-only', '--quiet', 'origin', branch)
                    else:
                        merged = run(['git', 'merge', '--no-edit', upstream])
                        if merged.returncode != 0:
                            run(['git', 'merge', '--abort'])
                            say('STOPPED: the merge had conflicts, so it was undone and nothing was changed. Resolve it by hand: git merge ' + upstream)
                            return 1
                except RuntimeError as error:
                    say(f'STOPPED: {error}')
                    return 1
                head = git('rev-parse', '--short', 'HEAD')
                say(f'  now at {head}' + ('  (a merge commit: your own commits are kept, nothing was pushed)' if action == 'merge' else ''))
                if 'ui/package-lock.json' in git('diff', '--name-only', before, 'HEAD').splitlines():
                    say('  the interface dependencies changed: npm ci')
                    install = run(['npm.cmd' if WINDOWS else 'npm', 'ci', '--no-audit', '--no-fund'], cwd=REPO / 'ui')
                    if install.returncode != 0:
                        say('STOPPED: npm ci failed: ' + ' '.join((install.stderr + install.stdout).strip().splitlines()[-4:]))
                        return 1
                stale_ui = ui_stale()

    # 2. the interface
    if not no_build and (stale_ui or force):
        say('')
        if dry_run:
            say('Would rebuild the interface.')
        else:
            say('Rebuilding the interface...')
            if not build_ui():
                return 1
            say('  built.')
    elif not no_build:
        say('')
        say('Interface build is current: not rebuilt (use --force to rebuild anyway).')

    # 3. the servers
    if no_restart:
        say('')
        say('Not restarting (--no-restart).')
        return 0
    if venv_python() is None:
        say('STOPPED: the project Python (.venv) is missing; the system Python has no Open CASCADE, so solids would fail. Run setup.ps1 (Windows) or ./setup-mac.sh (macOS).')
        return 1
    targets = studios or []
    if not targets:
        if port is not None and not port_open(port):
            targets = [{'port': port, 'host': '127.0.0.1', 'library_root': '', 'name': ''}]
        elif port is None:
            targets = [{'port': DEFAULT_PORT if port_free(DEFAULT_PORT) else (free_port_from(DEFAULT_PORT) or DEFAULT_PORT), 'host': '127.0.0.1', 'library_root': '', 'name': ''}]
    if not targets:
        return 0
    failed = False
    for info in targets:
        target = info['port']
        library = library_after(info, follow)
        host = info.get('host') or '127.0.0.1'
        running = 'commit' in info
        say('')
        if dry_run:
            say((f'Would stop the Studio on port {target} and start it again' if running else f'Would start a Studio on port {target}') + f' with host {host} and library {library}.')
            continue
        say((f'Restarting the Studio on port {target} (was process {info.get("pid") or "?"})' if running else f'Starting the Studio on port {target}') + f' with host {host}...')
        if running and not force and held_by_work(target, False, 'update', 'It started while the update was made. The new code is in place, but the Studio was not restarted.'):
            failed = True
            continue
        if running and not stop_studio(target):
            failed = True
            continue
        command = server_command(host, target, library=library, launch=info.get('launch'))
        spawn_background(command, REPO / 'output' / f'studio-{target}.log')
        up = wait_for_studio(target)
        if not up:
            say(f'STOPPED: the Studio did not answer on port {target} within 90 s. Run it in a window to see why:  ' + ' '.join(command))
            failed = True
            continue
        say(f"  up: commit {up['commit']} ({up['branch']}), kernel: {up['kernel']}")
        if not up['kernel']:
            say('WARNING: the geometry kernel (Open CASCADE) is not available, so solids will fail. Is this the project Python?')
        now = git('rev-parse', '--short', 'HEAD')
        if up['commit'] != now:
            say(f"WARNING: it reports {up['commit']} but this checkout is now at {now}.")
        say(f"  address: {up['url']}   (it now runs without a window; stop it with {how('stop', port=target)})")
    if dirty and not dry_run:
        say(f'Note: these uncommitted files are part of what now runs: {", ".join(dirty)}')
    if not dry_run and not failed:
        say('Reload the browser tab (Ctrl+F5) to load the new interface.')
    return 1 if failed else 0


# ------------------------------------------------------------------ the stable checkout
def stable_path(path: str | None = None) -> Path:
    return Path(path).resolve() if path else REPO.parent / f'{REPO.name}-stable'


def link_folder(link: Path, target: Path) -> bool:
    """A directory link (a junction on Windows, a symlink elsewhere): the stable checkout shares the working checkout's .venv and node_modules."""
    if link.exists() or not target.is_dir():
        return link.exists()
    link.parent.mkdir(parents=True, exist_ok=True)
    if WINDOWS:
        return run(['cmd', '/c', 'mklink', '/J', str(link), str(target)]).returncode == 0
    os.symlink(target, link, target_is_directory=True)
    return True


def is_stable_checkout(root: str | Path) -> bool:
    """True for another checkout of this repository that is on a detached HEAD (the stable kind)."""
    root = Path(root)
    if same_path(root, REPO) or not (root / 'mtstudio' / 'studio' / 'studio_ctl.py').is_file():
        return False
    known = [Path(line.split(' ', 1)[1]) for line in git('worktree', 'list', '--porcelain', check=False).splitlines() if line.startswith('worktree ')]
    if not any(same_path(root, other) for other in known):
        return False
    head = run(['git', '-C', str(root), 'rev-parse', '--abbrev-ref', 'HEAD'])
    return head.returncode == 0 and head.stdout.strip() == 'HEAD'


def primary_checkout() -> Path:
    """The main checkout of this repository (the folder that holds the .git directory every worktree shares)."""
    common = git('rev-parse', '--path-format=absolute', '--git-common-dir', check=False)
    return Path(common).parent if common else REPO


def library_after(info: dict, follow: bool) -> str:
    """The library a Studio gets when it is started again: its own when that is no checkout's model_library (a test Studio on a scratch library went
    on over the real one after an update, 2026-12-17), else this checkout's."""
    own = Path(str(info.get('library_root') or ''))
    if info.get('library_root') and own.is_dir() and not (own.name == 'model_library' and (own.parent / 'mtstudio').is_dir()):
        return str(own)
    return library_for(follow)


def library_for(follow: bool) -> str:
    """The model library a Studio of this checkout serves. A stable checkout serves the main checkout's library, so the models you make or edit in the
    window are saved where you commit them, not in a folder nobody looks at; its code (and so its kernel) stays the stable one."""
    shared = primary_checkout() / 'model_library'
    return str(shared if follow and shared.is_dir() else REPO / 'model_library')


def run_in(root: Path, arguments: list[str]) -> int:
    """Run studio_ctl of another checkout (its own code, its own Python) in the foreground."""
    python = venv_python(root) or venv_python() or Path(sys.executable)
    environment = {**os.environ, 'PYTHONPATH': str(root)}
    return subprocess.run([str(python), '-B', '-m', 'mtstudio.studio.studio_ctl', *arguments], cwd=str(root), env=environment).returncode


def make_stable(port: int | None, path: str | None, ref: str) -> int:
    """Create the stable checkout (if missing), then move the Studio on `port` into it."""
    target = stable_path(path)
    try:
        if not target.exists():
            run(['git', 'fetch', '--quiet', 'origin'])
            say(f'Creating the stable checkout {target} at {ref} (detached)...')
            git('worktree', 'add', '--detach', str(target), ref)
        elif not is_stable_checkout(target):
            say(f'STOPPED: {target} exists but is not a detached checkout of this repository; pick another --path.')
            return 1
        for name, source in (('.venv', REPO / '.venv'), ('ui/node_modules', REPO / 'ui' / 'node_modules')):
            if not link_folder(target / name, source):
                say(f'STOPPED: could not link {target / name} to {source}. Run setup first so that folder exists.')
                return 1
    except RuntimeError as error:
        say(f'STOPPED: {error}')
        return 1
    if port is None:
        say(f'Stable checkout ready: {target}. Move a Studio into it with:  stable --port N')
        return 0
    info = probe(port)
    if info and not belongs_here(info, target) and held_by_work(port, False, 'stop'):
        return 1
    if info and belongs_here(info, target):
        say(f'The Studio on port {port} already runs from the stable checkout; updating it.')
        return run_in(target, ['update', '--port', str(port)])
    if info:
        say(f"Moving the Studio on port {port} (now from {info.get('root') or 'another checkout'}) into the stable checkout...")
        if not stop_studio(port):
            return 1
    elif port_open(port):
        say(f'STOPPED: port {port} is held by something that is not a Studio.')
        return 1
    return run_in(target, ['update', '--port', str(port), '--force'])


# ------------------------------------------------------------------ command line
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog='studio_ctl', description=__doc__.split('\n')[0])
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('list', help='every Studio running on this computer')
    begin = sub.add_parser('start', help='start a Studio (or say where the running one is)')
    begin.add_argument('--port', type=int)
    begin.add_argument('--host', default='127.0.0.1')
    begin.add_argument('--background', action='store_true')
    begin.add_argument('--open', dest='open', action='store_true', default=None)
    begin.add_argument('--no-open', dest='open', action='store_false')
    begin.add_argument('--restart', action='store_true')
    begin.add_argument('--build', action='store_true')
    begin.add_argument('--force', action='store_true')
    end = sub.add_parser('stop', help='stop the Studio on a port')
    end.add_argument('--port', type=int, default=DEFAULT_PORT)
    end.add_argument('--force', action='store_true')
    renew = sub.add_parser('update', help='pull, rebuild the interface and restart the Studios of this checkout')
    renew.add_argument('--port', type=int)
    for flag in ('check', 'dry-run', 'no-pull', 'no-build', 'no-restart', 'no-merge', 'force'):
        renew.add_argument(f'--{flag}', action='store_true')
    keep = sub.add_parser('stable', help='make the stable checkout and move the Studio on --port into it')
    keep.add_argument('--port', type=int)
    keep.add_argument('--path')
    keep.add_argument('--ref', default='origin/main')
    args = parser.parse_args(argv)
    if args.command == 'stable':
        return make_stable(args.port, args.path, args.ref)
    if args.command == 'update' and args.port is not None:      # a Studio that runs from the stable checkout is updated by that checkout's own code
        info = probe(args.port)
        if info and belongs_here(info) is False and info.get('root') and is_stable_checkout(info['root']):
            say(f"The Studio on port {args.port} runs from the stable checkout {info['root']}; updating it from there.")
            return run_in(Path(info['root']), list(argv if argv is not None else sys.argv[1:]))
    if args.command == 'list':
        return list_studios()
    if args.command == 'stop':
        return 1 if held_by_work(args.port, args.force, 'stop') else 0 if stop_studio(args.port) else 1
    if args.command == 'start':
        return start(args.port, args.host, args.background, args.open, args.restart, args.build, args.force)
    return update(args.port, args.check, args.dry_run, args.no_pull, args.no_build, args.no_restart, args.no_merge, args.force)


if __name__ == '__main__':
    sys.exit(main())
