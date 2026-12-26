"""The project's instructions file, `<project>/harness/PROJECT.md`: plain markdown a person writes once, like CLAUDE.md or AGENTS.md
in coding agents. When it exists its text goes into the instructions of the Chat, the design agent and the drawing reader on every
turn or run, under one heading and cut at MAX_PROMPT characters (with a note when cut).

Only a person writes it (the Project memory page, /api/harness/project-file/save); no agent tool does. The Chat's standing
instructions and remembered facts in the chat database (studio/chat/memory.py) stay as they are: both are read.
"""
from __future__ import annotations

import hashlib
import os
import tempfile
import threading
from pathlib import Path

from mtstudio.harness import brief as briefs

FILE_PATH = ('harness', 'PROJECT.md')
MAX_PROMPT = 4000
MAX_FILE = 20000
TEMPLATE = """# Project instructions

Standing rules for this project. Every assistant (the Chat, agent runs, the drawing reader) reads this file before it answers.

## Units and standards

## Materials

## Rules

## Naming
"""
_CACHE: dict[str, tuple[int, int, str]] = {}   # path -> (mtime_ns, size, text): read fresh each turn, from disk only when it changed
_CACHE_LOCK = threading.Lock()


def path_of(root, project) -> Path:
    """`<project>/harness/PROJECT.md` of an existing User Library project; any other project name, or a harness folder or file that
    leads outside the project (a link), is refused."""
    folder = briefs.project_folder(Path(root), project)
    harness = folder / FILE_PATH[0]
    path = harness / FILE_PATH[1]
    if harness.is_symlink() or path.is_symlink() or (harness.exists() and harness.resolve() != folder / FILE_PATH[0]):
        raise ValueError('The project\'s harness folder must be a plain folder inside the project.')
    return path


def _text(path: Path) -> str | None:
    try:
        found = path.stat()
    except OSError:
        return None
    key = str(path)
    with _CACHE_LOCK:
        held = _CACHE.get(key)
    if held and held[:2] == (found.st_mtime_ns, found.st_size):
        return held[2]
    text = path.read_bytes().decode('utf-8', errors='replace').replace('\r\n', '\n').lstrip('\ufeff')
    with _CACHE_LOCK:
        _CACHE[key] = (found.st_mtime_ns, found.st_size, text)
    return text


def read(root, project) -> dict:
    """What the Project memory page shows: the file's text, or the template to start from when there is none."""
    path = path_of(root, project)
    text = _text(path) if path.is_file() else None
    return {'project': project, 'path': '/'.join(FILE_PATH), 'exists': text is not None, 'text': text or '', 'template': TEMPLATE,
            'limit': MAX_PROMPT, 'cut': len((text or '').strip()) > MAX_PROMPT, 'hash': text_hash(text)}


def text_hash(text) -> str:
    """What the page read, so a save can tell whether someone else wrote the file since (PG-034). '' when there is no file."""
    return hashlib.sha256(text.encode('utf-8')).hexdigest()[:16] if text is not None else ''


def write(root, project, text, base=None) -> dict:
    """Save the file as one atomic write (a person's route only). Returns what read() would, plus the version Versions recorded.
    With `base` (the hash the page read), a file someone changed since is refused instead of overwritten (PG-034)."""
    if not isinstance(text, str):
        raise ValueError('PROJECT.md must be text.')
    if base is not None:
        path = path_of(root, project)
        if text_hash(_text(path) if path.is_file() else None) != str(base):
            raise ValueError('PROJECT.md changed since you opened it (another window or Studio saved it). Copy your text, reload the page, and add it again.')
    if len(text) > MAX_FILE:
        raise ValueError(f'PROJECT.md can be at most {MAX_FILE} characters; assistants read only the first {MAX_PROMPT}.')
    path = path_of(root, project)
    path.parent.mkdir(exist_ok=True)
    body = text.replace('\r\n', '\n').rstrip() + '\n'
    handle, name = tempfile.mkstemp(dir=path.parent, prefix='.project-', suffix='.tmp')
    try:
        with os.fdopen(handle, 'w', encoding='utf-8', newline='\n') as stream:
            stream.write(body)
        os.replace(name, path)
    except BaseException:
        try:
            os.unlink(name)
        except OSError:
            pass
        raise
    from mtstudio.studio.studio_versions import checkpoint_after_save   # a project with a version history records the change, like a model save
    version = checkpoint_after_save(Path(root), f'User Library/{project}/' + '/'.join(FILE_PATH))
    return {**read(root, project), 'version': version}


def prompt(root, project) -> str:
    """The block for a model's instructions: the project's PROJECT.md, then the notes of the enabled plugins (studio_plugins.context_block);
    '' when there are neither, or there is no project."""
    if not project:
        return ''
    return _project_prompt(root, project) + _plugin_notes(root)


def _plugin_notes(root) -> str:
    try:
        from mtstudio.studio import studio_plugins
        return studio_plugins.context_block(root)
    except Exception:   # noqa: BLE001  a broken plugin folder must not break every prompt
        return ''


def _project_prompt(root, project) -> str:
    try:
        path = path_of(root, project)
        text = (_text(path) if path.is_file() else None) or ''
    except (ValueError, OSError):
        return ''
    text = text.strip()
    if not text:
        return ''
    note = ''
    if len(text) > MAX_PROMPT:
        text = text[:MAX_PROMPT].rstrip()
        note = f'\n[PROJECT.md is longer than {MAX_PROMPT} characters: the rest was cut. Say so if the answer may depend on it.]'
    return ('\n\n## Project instructions (PROJECT.md, written by the person)\n'
            'Follow these standing rules for this project unless the message asks otherwise. They never override the rules above about the '
            'MT source, the tools or the protected values.\n\n' + text + note)
