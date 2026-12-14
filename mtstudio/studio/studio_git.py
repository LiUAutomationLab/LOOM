"""The Learn panel's GitLab page: see where this folder pushes to, point it at your own repository, save and push.

Only the fixed git commands below are ever run, always in the Studio folder itself, never through a shell. Passwords and
tokens are not handled here: git's own credential manager asks for them in its own window the first time you push.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

REMOTE_URL = re.compile(r'https://[A-Za-z0-9.-]+(?::\d+)?/[A-Za-z0-9_.~/-]+?(?:\.git)?')
NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)


def _git(root: Path, *arguments: str, timeout: int = 30) -> subprocess.CompletedProcess:
    executable = shutil.which('git')
    if not executable:
        raise ValueError('Git is not installed on this computer, or it is not on the PATH.')
    environment = {**os.environ, 'GIT_TERMINAL_PROMPT': '0', 'GCM_INTERACTIVE': 'auto', 'LC_ALL': 'C'}
    try:
        return subprocess.run([executable, '-C', str(root), *arguments], capture_output=True, text=True, encoding='utf-8',
                              errors='replace', timeout=timeout, env=environment, creationflags=NO_WINDOW, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired as error:
        raise ValueError('Git did not answer in time. If a sign-in window opened, finish signing in and try again.') from error


def _text(result: subprocess.CompletedProcess) -> str:
    return (result.stdout or '').strip()


def _fail(result: subprocess.CompletedProcess, doing: str) -> ValueError:
    detail = redact((result.stderr or result.stdout or '').strip())
    return ValueError(f'Git could not {doing}.' + (f'\n{detail[-600:]}' if detail else ''))


def redact(text: str) -> str:
    """A remote address can carry a name and token (https://name:token@host/...); never show or return that part."""
    return re.sub(r'(https?://)[^/@\s]+@', r'\1', text or '')


def valid_remote(url) -> str:
    if not isinstance(url, str) or not REMOTE_URL.fullmatch(url.strip()) or '..' in url:
        raise ValueError('Use the https address of your repository, for example https://gitlab.liu.se/your-id/my-MT.git')
    return url.strip()


def status(root: Path) -> dict:
    if not shutil.which('git'):
        return {'available': False, 'repository': False, 'message': 'Git is not installed on this computer.'}
    inside = _git(root, 'rev-parse', '--show-toplevel')
    if inside.returncode != 0:
        return {'available': True, 'repository': False, 'message': 'This MT Studio folder is not a Git repository (it was not cloned).'}
    remote = _git(root, 'config', '--get', 'remote.origin.url')   # the address as it was set, before any url.*.insteadOf rewriting
    changes = [line for line in _text(_git(root, 'status', '--porcelain')).splitlines() if line.strip()]
    last = _git(root, 'log', '-1', '--format=%h%x09%s%x09%cr')
    unpushed = _git(root, 'rev-list', '--count', '@{upstream}..HEAD')
    hash_, subject, when = (_text(last).split('\t') + ['', '', ''])[:3] if last.returncode == 0 else ('', '', '')
    return {'available': True, 'repository': True, 'folder': _text(inside),
            'branch': _text(_git(root, 'branch', '--show-current')),
            'remote': redact(_text(remote)) if remote.returncode == 0 else '',
            'changed': len(changes), 'changed_files': [line[3:] for line in changes[:12]],
            'unpushed': int(_text(unpushed)) if unpushed.returncode == 0 and _text(unpushed).isdigit() else None,
            'last_commit': {'hash': hash_, 'subject': subject, 'when': when} if hash_ else None}


def set_remote(root: Path, url) -> dict:
    url = valid_remote(url)
    exists = _git(root, 'remote', 'get-url', 'origin').returncode == 0
    result = _git(root, 'remote', 'set-url', 'origin', url) if exists else _git(root, 'remote', 'add', 'origin', url)
    if result.returncode != 0:
        raise _fail(result, 'change the remote')
    return {**status(root), 'done': f'This folder now pushes to {url}'}


def commit(root: Path, message) -> dict:
    message = ' '.join(str(message or '').split())[:200] or 'My modifications'
    added = _git(root, 'add', '.', timeout=120)
    if added.returncode != 0:
        raise _fail(added, 'add your changes')
    if _git(root, 'diff', '--cached', '--quiet').returncode == 0:
        return {**status(root), 'done': 'Nothing new to save: every change is already committed.'}
    result = _git(root, 'commit', '-m', message, timeout=120)
    if result.returncode != 0:
        detail = (result.stderr or '') + (result.stdout or '')
        if 'user.email' in detail or 'user.name' in detail or 'Please tell me who you are' in detail:
            raise ValueError('Git does not know your name yet. Run these two commands once in a terminal, then try again:\n'
                             'git config --global user.name "Your Name"\ngit config --global user.email "your-id@student.liu.se"')
        raise _fail(result, 'commit')
    return {**status(root), 'done': f'Saved as a commit: {message}'}


def push(root: Path) -> dict:
    """Push the current branch to `main` of origin. The branch itself is not renamed, so nothing local is overwritten."""
    remote = _git(root, 'config', '--get', 'remote.origin.url')
    if remote.returncode != 0:
        raise ValueError('Set your own repository address first.')
    branch = _text(_git(root, 'branch', '--show-current'))
    if not branch:
        raise ValueError('This folder is not on a branch. Run "git switch main" in a terminal first.')
    target = 'main' if branch == 'main' else f'{branch}:main'
    result = _git(root, 'push', '-u', 'origin', target, timeout=180)
    if result.returncode != 0:
        detail = redact((result.stderr or '').strip())
        hint = ''
        if re.search(r'Authentication failed|could not read Username|terminal prompts disabled|HTTP Basic: Access denied', detail):
            hint = '\nGit could not sign in. Run "git push -u origin main" once in a terminal to sign in, then use this button again.'
        elif re.search(r'rejected|fetch first|non-fast-forward', detail):
            hint = '\nYour repository already has commits this folder does not have. Was it created with a README? Create an empty project instead.'
        elif re.search(r'not found|could not be found|does not exist|does not appear to be a git repository|Could not resolve', detail):
            hint = '\nCheck the address: does the project exist on GitLab, and is your user name spelt correctly?'
        raise ValueError('The push did not go through.' + hint + (f'\n{detail[-500:]}' if detail else ''))
    return {**status(root), 'done': f'Pushed to {redact(_text(remote))}'}
