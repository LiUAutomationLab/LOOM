"""Mermaid diagrams kept with a project: `User Library/<project>/diagrams/<name>.mmd`, so they are versioned with the model."""
from __future__ import annotations

import re
from pathlib import Path

from mtstudio.studio.studio_library import library_projects

NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9 _.-]{0,60}')
MAX_SIZE = 200_000


def _folder(root: Path, project) -> Path:
    if not isinstance(project, str) or project not in library_projects(root):
        raise ValueError('Choose a project from the User Library.')
    return root.resolve() / 'User Library' / project / 'diagrams'


def _path(root: Path, project, name) -> Path:
    name = str(name or '').strip().removesuffix('.mmd')
    if not NAME.fullmatch(name) or '..' in name:
        raise ValueError('Name the diagram with letters, digits, spaces, dots, dashes or underscores.')
    return _folder(root, project) / f'{name}.mmd'


def listing(root: Path, project) -> dict:
    folder = _folder(root, project)
    files = sorted(folder.glob('*.mmd')) if folder.is_dir() else []
    return {'project': project, 'diagrams': [{'name': path.stem, 'size': path.stat().st_size} for path in files]}


def read(root: Path, project, name) -> dict:
    path = _path(root, project, name)
    if not path.is_file():
        raise ValueError('That diagram does not exist.')
    return {'project': project, 'name': path.stem, 'text': path.read_text(encoding='utf-8')}


def save(root: Path, project, name, text) -> dict:
    if not isinstance(text, str) or len(text) > MAX_SIZE:
        raise ValueError('The diagram is empty or too large.')
    path = _path(root, project, name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.replace('\r\n', '\n'), encoding='utf-8', newline='\n')
    return {**listing(root, project), 'done': f'Saved diagrams/{path.name}', 'name': path.stem}
