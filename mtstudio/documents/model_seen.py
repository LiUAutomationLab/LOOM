"""Which revision of its model a document was last saved or checked against (DOC-039).

A report or specification says things about its model. When the model changes after that, the document may no longer be true, so
reading it says so in To look at, as a drawing's out-of-date flag does. Saving the document or checking it against the model marks it
as read at the model's present revision.

The record is kept with the project in `<project>/.mt-held/documents-seen.json` (git-ignored, skipped by the library, like the held
build results). The first time a document is read, its model's revision is taken as the one it was written against. MT_HELD=0 keeps
the record in memory only.
"""
from __future__ import annotations

import json
import os
import threading
from datetime import datetime
from pathlib import Path

_MEMORY: dict = {}
_GUARD = threading.Lock()


def _file(root: Path, relative: str) -> Path | None:
    parts = Path(relative).parts
    if os.environ.get('MT_HELD', '1') == '0' or len(parts) < 3 or parts[0] != 'User Library':
        return None
    return Path(root) / parts[0] / parts[1] / '.mt-held' / 'documents-seen.json'


def _load(root: Path, relative: str) -> dict:
    path = _file(root, relative)
    if path is None:
        return _MEMORY.setdefault(str(Path(root).resolve()), {})
    try:
        found = json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}
    except (OSError, ValueError):
        found = {}
    return found if isinstance(found, dict) else {}


def _store(root: Path, relative: str, rows: dict) -> None:
    path = _file(root, relative)
    if path is None:
        return
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix('.tmp')
        temporary.write_text(json.dumps(rows, indent=1, sort_keys=True), encoding='utf-8')
        os.replace(temporary, path)
    except OSError:
        pass   # a record that cannot be written only means the flag may show once more


def mark(root: Path, relative: str, model: str | None, revision: str | None) -> None:
    """The document was saved or checked while its model was at `revision`."""
    if not model or not revision:
        return
    with _GUARD:
        rows = _load(root, relative)
        rows[relative] = {'model': model, 'revision': revision, 'at': datetime.now().isoformat(timespec='minutes')}
        _store(root, relative, rows)


def issue(root: Path, relative: str, model: str | None, revision: str | None) -> dict | None:
    """A To look at row when the model changed since the document was last saved or checked; None while it has not."""
    if not model or not revision:
        return None
    with _GUARD:
        rows = _load(root, relative)
        seen = rows.get(relative)
        if not isinstance(seen, dict) or seen.get('model') != model:
            rows[relative] = {'model': model, 'revision': revision, 'at': datetime.now().isoformat(timespec='minutes')}
            _store(root, relative, rows)
            return None
    if seen.get('revision') == revision:
        return None
    when = str(seen.get('at') or '').replace('T', ' ')
    return {'level': 'warning', 'kind': 'model', 'anchor': None, 'line': None, 'model_changed': True,
            'message': f"{Path(model).stem} changed since this document was last saved or checked{f' ({when})' if when else ''}. "
                       'Read what it says about the model again; saving it or checking it against the model marks it as read.'}


def moved(root: Path, old: str, new: str) -> None:
    """A renamed or moved document keeps its record, so the changed-model warning does not vanish with the move (R2-P11)."""
    with _GUARD:
        rows = _load(root, old)
        seen = rows.pop(old, None)
        if seen is None:
            return
        _store(root, old, rows)
        target = _load(root, new)
        target[new] = seen
        _store(root, new, target)
