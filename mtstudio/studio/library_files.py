"""The pictures and text documents that stand in a project's folders beside its models, for the Library to show and open.

They are listed apart from the models (`files` in /api/library, never in `entries`), so nothing that reads the model list, such as search, the parts
you can insert or the agents, takes one for a model. The Library only shows them: there is no way here to write or delete one.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from mtstudio.studio.studio_library import SCRATCH_FOLDERS

PICTURES = {'.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png'}
TEXTS = {'.md': 'text/plain; charset=utf-8'}
TEXT_LIMIT = 2_000_000   # bytes: a text document longer than this is not one to read in a window


def kind_of(name: str) -> str | None:
    suffix = Path(name).suffix.lower()
    return 'picture' if suffix in PICTURES else 'text' if suffix in TEXTS else None


def library_files(root: Path, folders: list[str]) -> list[dict[str, Any]]:
    """The pictures and text documents of the given library folders (library_folders: hidden folders, links and an agent's own files are not among them)."""
    root = root.resolve()
    found = []
    for folder in folders:
        try:
            with os.scandir(root / folder) as rows:
                names = sorted((row.name for row in rows if not row.name.startswith('.') and kind_of(row.name) and row.is_file(follow_symlinks=False)), key=str.casefold)
        except OSError:   # gone since the folders were listed
            continue
        found.extend({'path': f'{folder}/{name}', 'name': name, 'kind': kind_of(name)} for name in names)
    return found


def library_elsewhere(root: Path, folders: list[str]) -> dict[str, dict[str, int]]:
    """{folder: {documents, other}}: what stands directly in a folder and is not in the Library's Models list, so that a folder with files in it does not
    look empty. `documents`: MT documents and drawings, listed under Documents. `other`: files only the computer opens (PDF, Word, STEP, mail), counted in a
    project's Documents and Drawings folders."""
    from mtstudio.documents.role import is_document_stat
    root = root.resolve()
    found = {}
    for folder in folders:
        filed = folder.split('/')[2:3] in (['Documents'], ['Drawings'])
        documents = other = 0
        try:
            with os.scandir(root / folder) as rows:
                for row in rows:
                    if row.name.startswith('.') or kind_of(row.name) or not row.is_file(follow_symlinks=False):
                        continue
                    if row.name.lower().endswith('.mt'):
                        documents += is_document_stat(row.path, row.stat())
                    else:
                        other += filed
        except OSError:   # gone since the folders were listed
            continue
        if documents or other:
            found[folder] = {'documents': documents, 'other': other}
    return found


def read_file(root: Path, relative: str) -> tuple[str, bytes]:
    """The type and the bytes of one of those files. Refused unless it is a picture or a text document inside a project that the Library lists."""
    user = (root.resolve() / 'User Library').resolve()
    parts = relative.split('/') if isinstance(relative, str) else []
    hidden = any(part in ('', '..') or part.startswith('.') or '\\' in part or ':' in part for part in parts)
    if len(parts) < 3 or parts[0] != 'User Library' or hidden or parts[1] in SCRATCH_FOLDERS or parts[2] == 'harness' or not kind_of(parts[-1]):
        raise ValueError('Choose a picture or a text document of a project in the User Library.')
    path = user.joinpath(*parts[1:])
    if path.is_symlink() or not path.resolve().is_relative_to(user) or not path.is_file():
        raise ValueError(f'There is no file {relative}.')
    suffix = path.suffix.lower()
    if suffix in TEXTS and path.stat().st_size > TEXT_LIMIT:
        raise ValueError(f'{parts[-1]} is too long to show here. Open its folder on this computer instead.')
    return PICTURES.get(suffix) or TEXTS[suffix], path.read_bytes()
