"""File > Open: an MT file from disk, read by the browser and sent here as text.

The Studio only reads and writes inside the library, so a file from elsewhere is opened as a copy:
  - the same text is already in the library (a file of the same name with the same content): that file opens, nothing is written;
  - otherwise a new User Library project is made for it: `User Library/<Class>/<Class>.mt`, the file's own `MT <Class>` name
    (the folder takes the next free name, Class2, Class3 ..., when the name is taken, and the file's `MT` line and its
    `<Class>.library.` references follow);
  - other .mt files picked or dropped with it are its classes: they go into the project's folders for parts and assemblies.
Saving then goes to the copy; the original file on disk is never changed.
"""
from __future__ import annotations

import re
import shutil
from pathlib import Path

MAX_FILES = 200
MAX_TEXT = 4_000_000          # characters per file
HEADER = re.compile(r'^﻿?\s*MT\s+([A-Za-z_]\w*)', re.M)


def _class_name(text: str, file_name: str) -> str:
    found = HEADER.search(text or '')
    if not found:
        raise ValueError(f'{file_name} is not an MT file: it does not start with "MT <Name> {{"')
    return found.group(1)


def _normal(text: str) -> str:
    return (text or '').lstrip('﻿').replace('\r\n', '\n')


def _same_file_in_library(root: Path, name: str, text: str) -> str | None:
    """A library file called <name>.mt holding the same text (line endings aside), if there is one."""
    want = _normal(text)
    for path in sorted(root.rglob(f'{name}.mt')):
        try:
            if _normal(path.read_text(encoding='utf-8-sig')) == want:
                return path.relative_to(root).as_posix()
        except (OSError, UnicodeDecodeError):
            continue
    return None


def open_file_copy(root: Path, payload: dict) -> dict:
    """payload: {files: [{name, text}], main?: index of the model file (default 0)}. Returns {source_path, copied, project, classes, renamed_from}."""
    from mtstudio.studio.studio_server import create_file
    from mtstudio.language.mt_names import check_name, free_name
    from mtstudio.knowledge.mt_knowledge import prepare_new_project, register_project_soon
    from mtstudio.studio.library_main import assembly_of
    from mtstudio.studio.project_places import folder_for
    from mtstudio.studio.studio_source_editing import SOURCE_LOCK

    files = payload.get('files')
    if not isinstance(files, list) or not files:
        raise ValueError('Choose an MT file to open')
    if len(files) > MAX_FILES:
        raise ValueError(f'Open at most {MAX_FILES} files at once')
    rows = []
    for item in files:
        item = item if isinstance(item, dict) else {}
        name, text = str(item.get('name') or ''), item.get('text')
        if not name.lower().endswith('.mt') or not isinstance(text, str):
            raise ValueError(f'{name or "A file"} is not an .mt file')
        if len(text) > MAX_TEXT:
            raise ValueError(f'{name} is too large to open ({len(text):,} characters)')
        rows.append({'name': name, 'text': text.lstrip('﻿'), 'class': _class_name(text, name)})
    main_at = payload.get('main', 0)
    if not isinstance(main_at, int) or not 0 <= main_at < len(rows):
        raise ValueError('The model file to open is not among the files given')
    main, classes = rows[main_at], [row for at, row in enumerate(rows) if at != main_at]
    seen = set()
    for row in rows:
        check_name(row['class'], 'class name')
        if row['class'].casefold() in seen:
            raise ValueError(f'Two of the files are both MT {row["class"]}')
        seen.add(row['class'].casefold())

    root = root.resolve()
    if not classes:
        found = _same_file_in_library(root, main['class'], main['text'])
        if found:
            return {'source_path': found, 'copied': False, 'project': None, 'classes': 0, 'renamed_from': None}

    original = main['class']
    prepare_new_project(root)   # before the folder exists, as create_file does: a scan that met the folder first would leave the project out
    with SOURCE_LOCK:
        user = root / 'User Library'
        user.mkdir(parents=True, exist_ok=True)
        project = free_name(user, original)
        places = {row['class']: folder_for(root, project, 'assembly' if assembly_of(row['text']) == 'marked' else 'made') for row in classes}

        def rename(text):      # a class goes by the place it gets here, wherever it stood in the project it comes from
            for name, place in places.items():
                text = re.sub(rf'(?<![\w.]){re.escape(original)}\.(?:\w+\.)+{re.escape(name)}(?!\w)', f'{project}.{place.replace("/", ".")}.{name}', text)
            return text if project == original else re.sub(rf'(?<![\w.]){re.escape(original)}\.(?=(?:library|Parts|Assemblies)\.)', f'{project}.', text)
        source = rename(main['text'])
        if project != original:
            source = HEADER.sub(lambda m: m.group(0)[: m.start(1) - m.start(0)] + project, source, count=1)
        folder = user / project
        folder.mkdir()
        try:
            for row in classes:
                (folder / places[row['class']]).mkdir(parents=True, exist_ok=True)
                with (folder / places[row['class']] / f'{row["class"]}.mt').open('x', encoding='utf-8', newline='') as handle:
                    handle.write(rename(row['text']))
        except Exception:
            shutil.rmtree(folder, ignore_errors=True)
            raise
    # create_file takes the lock itself and checks the model builds into the catalog; on a failure nothing is left behind
    try:
        workspace = create_file(root, f'User Library/{project}/{project}.mt', source)
    except Exception:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    register_project_soon(root, project)
    return {'source_path': workspace['entry']['source_path'], 'entry': workspace['entry'], 'copied': True, 'project': project,
            'classes': len(classes), 'renamed_from': original if project != original else None}
