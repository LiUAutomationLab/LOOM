"""The Library's trash: what is deleted in the User Library goes here, and can be put back where it was.

It is beside the library (`output/trash/<id>/`), like the version histories: git does not see it, and no walk of the library reads it. One
folder per deletion, with `entry.json` (what it was) and `item` (the file or folder itself). A project's cache of built shapes (.mt-held)
is not kept: it is made again when the model is opened. Nothing leaves the trash by itself.

    put(root, relative)                     one file or folder of the User Library into the trash
    delete_projects(root, payload)          several projects or drafts at once; one that is in use is kept, and it says why
    listing(root), restore(root, payload), empty(root, payload)"""
from __future__ import annotations

import json
import os
import re
import shutil
import uuid
from datetime import datetime
from pathlib import Path

from mtstudio.language.path_scope import mt_files

ENTRY = re.compile(r'\d{8}-\d{6}-[0-9a-f]{8}')
MAX_AT_ONCE = 500


def _place(root: Path) -> Path:
    return Path(root).resolve().parent / 'output' / 'trash'


def _folder(root: Path, entry) -> Path:
    if not isinstance(entry, str) or not ENTRY.fullmatch(entry) or not (_place(root) / entry / 'entry.json').is_file():
        raise ValueError('That is no longer in the trash')
    return _place(root) / entry


def put(root: Path, relative: str) -> dict:
    """Move `User Library/...` into the trash. The caller has checked that it may go."""
    from mtstudio.studio.studio_drafts import is_draft
    root = Path(root).resolve()
    source = root / relative
    parts = Path(relative).parts
    kind = 'file' if source.is_file() else 'project' if len(parts) == 2 else 'folder'
    row = {'id': f'{datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:8]}', 'path': Path(relative).as_posix(), 'name': source.stem if kind == 'file' else source.name,
           'kind': 'draft' if kind == 'project' and is_draft(root, parts[1]) else kind, 'deleted': datetime.now().isoformat(timespec='seconds'),
           'models': 1 if kind == 'file' else sum(1 for _ in mt_files(source))}
    folder = _place(root) / row['id']
    folder.mkdir(parents=True)
    try:
        (folder / 'entry.json').write_text(json.dumps(row, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
        os.rename(source, folder / 'item')      # one step: all of it is here, or all of it is still there
    except OSError as error:
        shutil.rmtree(folder, ignore_errors=True)
        raise ValueError(f'{source.name} could not be deleted: a file in it is open in another program ({error.strerror or error}).') from None
    if kind == 'project':
        shutil.rmtree(folder / 'item' / '.mt-held', ignore_errors=True)
    return row


def listing(root: Path) -> list[dict]:
    """What is in the trash, newest first."""
    place, rows = _place(root), []
    for folder in place.iterdir() if place.is_dir() else ():
        try:
            row = json.loads((folder / 'entry.json').read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        if ENTRY.fullmatch(folder.name) and isinstance(row, dict) and row.get('path') and (folder / 'item').exists():
            rows.append({**row, 'id': folder.name})
    return sorted(rows, key=lambda row: row['id'], reverse=True)


def restore(root: Path, payload: dict) -> dict:
    """Put one or more entries (`ids`) back where they were. A place that is taken again is never written over. An entry that cannot go
    back stays in the trash, with the reason."""
    from mtstudio.language.mt_names import check_path_case
    from mtstudio.studio.studio_server import SOURCE_LOCK
    from mtstudio.studio.studio_drafts import _register
    root = Path(root).resolve()
    restored, kept = [], []
    with SOURCE_LOCK:
        for entry in _ids(payload):
            try:
                folder = _folder(root, entry)
                row = json.loads((folder / 'entry.json').read_text(encoding='utf-8'))
                parts = Path(str(row.get('path') or '')).parts
                if len(parts) < 2 or parts[0] != 'User Library' or '..' in parts or Path(row['path']).is_absolute():
                    raise ValueError('The trash does not say where it was')
                target = root / row['path']
                if target.exists():
                    raise ValueError(f"There is a {'file' if row['kind'] == 'file' else 'project or folder'} named {target.name} there again. Rename that one first.")
                check_path_case(root, row['path'])
                target.parent.mkdir(parents=True, exist_ok=True)
                os.rename(folder / 'item', target)
                shutil.rmtree(folder, ignore_errors=True)
                if len(parts) == 2:
                    _register(root, parts[1])
                restored.append({'id': entry, 'path': row['path'], 'kind': row['kind']})
            except (OSError, ValueError) as error:
                kept.append({'id': entry, 'reason': str(error)})
    if kept and not restored:
        raise ValueError(kept[0]['reason'])
    return {'restored': restored, 'kept': kept, 'trash': listing(root)}


def empty(root: Path, payload: dict) -> dict:
    """Delete entries for good: the ones in `ids`, which the page showed the person. Nothing newer goes with them."""
    removed = []
    for entry in _ids(payload):
        try:
            folder = _folder(root, entry)
        except ValueError:
            continue
        shutil.rmtree(folder, ignore_errors=True)
        if not folder.exists():
            removed.append(entry)
    return {'removed': removed, 'trash': listing(root)}


def _ids(payload: dict) -> list[str]:
    ids = payload.get('ids')
    if not isinstance(ids, list) or not ids or not all(isinstance(entry, str) for entry in ids):
        raise ValueError('Choose what to take from the trash')
    return list(dict.fromkeys(ids))


# ---- several projects at once ------------------------------------------------------------------------------------------------------

def _users_of(root: Path, projects: list[str]) -> dict[str, dict[str, str]]:
    """{project: {who: file}}: for each of `projects`, the other projects (or 'Standard Library') that use it, with one file that does.
    One read of the library for all of them."""
    from mtstudio.studio.studio_server import mt_references, read_source
    from mtstudio.language.mt_descriptor import qualified_name
    owner = {qualified_name(root, path): project for project in projects for path in mt_files(root / 'User Library' / project)}
    prefixes = {f'User Library/{project}/': project for project in projects}
    users: dict[str, dict[str, str]] = {project: {} for project in projects}
    for path in mt_files(root):
        relative = path.relative_to(root).as_posix()
        parts = relative.split('/')
        who = parts[1] if parts[0] == 'User Library' else parts[0]
        try:
            text = read_source(path)
        except (OSError, ValueError):
            continue
        used = {owner[name] for name in mt_references(text) if name in owner} | {project for prefix, project in prefixes.items() if prefix in text}
        for project in used - {who}:
            users[project].setdefault(who, relative)
    return users


def delete_projects(root: Path, payload: dict) -> dict:
    """Projects and drafts into the trash. payload: projects (their names), page (the window that asks). One that another project uses, that is
    open in another window or that a build works on is kept. Projects that use only each other go together."""
    from mtstudio.studio.open_files import open_elsewhere
    from mtstudio.studio.studio_drafts import OPEN_SECONDS
    from mtstudio.studio.studio_new_model import _being_built
    from mtstudio.studio.studio_server import SOURCE_LOCK, user_folder
    names = payload.get('projects')
    if not isinstance(names, list) or not names or not all(isinstance(name, str) and name and not re.search(r'[\\/]', name) for name in names):
        raise ValueError('Choose the projects to delete')
    if len(names) > MAX_AT_ONCE:
        raise ValueError(f'Delete at most {MAX_AT_ONCE} projects at once')
    root = Path(root).resolve()
    deleted, kept = [], {}
    with SOURCE_LOCK:
        going = []
        for name in dict.fromkeys(names):
            try:
                folder = user_folder(root, f'User Library/{name}')
                for path in mt_files(folder):
                    relative = path.relative_to(root).as_posix()
                    if open_elsewhere(relative, str(payload.get('page') or ''), OPEN_SECONDS):
                        raise ValueError(f'{path.name} is open in another window')
                    if _being_built(root, relative):
                        raise ValueError(f'a build is working on {path.name}')
                going.append(name)
            except ValueError as error:
                kept[name] = str(error)
        users = _users_of(root, going) if going else {}
        while True:      # one that is kept keeps what it uses
            held = {name: next(file for who, file in users[name].items() if who not in going) for name in going if any(who not in going for who in users[name])}
            if not held:
                break
            kept.update({name: f'{file} uses it' for name, file in held.items()})
            going = [name for name in going if name not in held]
        for name in going:
            try:
                deleted.append(put(root, f'User Library/{name}'))
            except ValueError as error:
                kept[name] = str(error)
    return {'deleted': deleted, 'kept': [{'project': name, 'reason': reason} for name, reason in kept.items()]}
