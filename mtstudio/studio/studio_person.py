"""Who is using the Studio window: the person's name, for the Chat's greeting and as the author of what they save.

The name lives in the person's own preferences (Preferences > General > Your name) and comes with each request from the window as the
X-MT-Person header (percent-encoded). Nothing here signs anyone in: it records who did what, as the person said. When no name is set, the
window asks once and offers the name this computer's Git uses (suggest), never a login id.
"""
from __future__ import annotations

import re
import shutil
import subprocess
from urllib.parse import unquote

NAME = re.compile(r"[^\w .,'\-()]", re.UNICODE)


def clean(value) -> str:
    """A person's name as it may be stored and shown: letters, digits, spaces and a few marks, at most 80 characters; '' when none."""
    text = unquote(str(value or ''))
    return ' '.join(NAME.sub('', text).split())[:80]


def from_header(value) -> str | None:
    """The name a request from the window carries, or None (the history then keeps this computer's Git name, as before)."""
    return clean(value) or None


def suggest() -> dict:
    """The name this computer's Git uses (git config user.name), offered when the window asks who you are. '' when Git has none."""
    executable = shutil.which('git')
    if not executable:
        return {'suggested_name': ''}
    try:
        found = subprocess.run([executable, 'config', '--global', 'user.name'], capture_output=True, text=True, timeout=5,
                               encoding='utf-8', errors='replace', stdin=subprocess.DEVNULL,
                               creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)).stdout
    except (OSError, subprocess.SubprocessError):
        found = ''
    return {'suggested_name': clean(found.strip())}
