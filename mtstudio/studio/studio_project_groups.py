"""Folders that group projects in the Library (Samples, YouTube showcase): a list kept by the library, `User Library/library-folders.json`.

Nothing moves on disk. A project's place is part of its class names (GearTrial.library.Piston), so a real folder around it would rename its
classes and break the models that use them, its versions and its agent runs. A project is in one folder or in none."""
from __future__ import annotations

import json
import os
import threading
from pathlib import Path

from mtstudio.studio.studio_project_tags import _folder

FILE = 'library-folders.json'
MAX_NAME, MAX_FOLDERS = 60, 200
_LOCK = threading.Lock()


def _place(root: Path) -> Path:
    return root.resolve() / 'User Library' / FILE


def _order(rows: list[dict]) -> list[dict]:
    return sorted(rows, key=lambda row: row['name'].lower())


def _saved(root: Path) -> list[dict]:
    """The rows as they are in the file; one that was edited by hand into something else is left out, not an error for the whole Library."""
    try:
        data = json.loads(_place(root).read_text(encoding='utf-8-sig'))
    except (OSError, ValueError):
        return []
    rows, names, taken = [], set(), set()
    for row in (data.get('folders') if isinstance(data, dict) else None) or []:
        name = row.get('name') if isinstance(row, dict) else None
        if not isinstance(name, str) or not name.strip() or name.lower() in names:
            continue
        names.add(name.lower())
        listed = row.get('projects') if isinstance(row.get('projects'), list) else []
        projects = [item for item in dict.fromkeys(item for item in listed if isinstance(item, str)) if item not in taken]
        taken.update(projects)
        rows.append({'name': name, 'projects': projects})
    return rows


def project_groups(root: Path) -> list[dict]:
    """[{'name', 'projects'}], by name. A project that is no longer in the library is left out."""
    user = root.resolve() / 'User Library'
    return _order([{**row, 'projects': [name for name in row['projects'] if (user / name).is_dir()]} for row in _saved(root)])


def _name(value) -> str:
    name = ' '.join(str(value or '').split())
    if not name:
        raise ValueError('Give the folder a name')
    if len(name) > MAX_NAME:
        raise ValueError(f'A folder name has at most {MAX_NAME} characters')
    return name


def _find(rows: list[dict], name) -> dict:
    row = next((row for row in rows if row['name'].lower() == str(name or '').strip().lower()), None)
    if row is None:
        raise ValueError(f"No Library folder named '{name}'")
    return row


def change_groups(root: Path, payload: dict) -> dict:
    """One change, then the new list. action: add (name, and a project to put in it), rename (name, to), remove (name: its projects stay),
    put (project, name; no name takes it out of its folder)."""
    action = payload.get('action')
    with _LOCK:
        rows = _saved(root)
        if action == 'add':
            name = _name(payload.get('name'))
            if any(row['name'].lower() == name.lower() for row in rows):
                raise ValueError(f"There is a folder named '{name}' already")
            if len(rows) >= MAX_FOLDERS:
                raise ValueError(f'The Library has at most {MAX_FOLDERS} folders')
            rows.append({'name': name, 'projects': []})
            if payload.get('project'):
                _put(root, rows, payload['project'], name)
        elif action == 'rename':
            row, name = _find(rows, payload.get('name')), _name(payload.get('to'))
            if any(other is not row and other['name'].lower() == name.lower() for other in rows):
                raise ValueError(f"There is a folder named '{name}' already")
            row['name'] = name
        elif action == 'remove':
            rows.remove(_find(rows, payload.get('name')))
        elif action == 'put':
            _put(root, rows, payload.get('project'), payload.get('name'))
        else:
            raise ValueError('action is add, rename, remove or put')
        _write(root, rows)
    return {'groups': project_groups(root)}


def _put(root: Path, rows: list[dict], project, name) -> None:
    project = _folder(root, project).name
    row = _find(rows, name) if name else None      # looked up first: a wrong folder name changes nothing
    for other in rows:
        other['projects'] = [item for item in other['projects'] if item != project]
    if row is not None:
        row['projects'].append(project)


def project_renamed(root: Path, old: str, new: str) -> None:
    """A renamed project stays in its folder."""
    with _LOCK:
        rows = _saved(root)
        if any(old in row['projects'] for row in rows):
            _write(root, [{**row, 'projects': [new if item == old else item for item in row['projects'] if item != new]} for row in rows])


def _write(root: Path, rows: list[dict]) -> None:
    place = _place(root)
    place.parent.mkdir(parents=True, exist_ok=True)
    kept = [{'name': row['name'], 'projects': sorted(row['projects'], key=str.lower)} for row in _order(rows)]
    part = place.with_name(f'.{FILE}.part')
    part.write_text(json.dumps({'folders': kept}, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    os.replace(part, place)
