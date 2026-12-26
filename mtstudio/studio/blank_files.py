"""The blank file that New, the plus button and a build from the Chat open: one draft called Untitled, kept out of git (2026-12-24).

It is a draft like any other (studio_drafts.py): `User Library/Untitled/Untitled.mt`, tagged `draft`. Its name is what git goes by: the shared
.gitignore leaves out Untitled, Untitled2 ... Untitled999 and nothing else, and no project can be given such a name (`reserved`), so a real
project is never hidden. While it is empty it is used again; the next number is taken only when it holds something.

    open_blank(root, payload)     the empty Untitled that is there, else a new one
    describe(root, relative)      is it a blank file's draft, is it still empty, and the project it was opened from
    settle(root, payload, chats)  what it is was chosen (part, assembly, skeleton, document): it becomes a real file of a project
    home(root, project, name)     the project an agent's other files go in when it works in such a draft

project.json of the draft keeps `for`: the project that was open when it was made, offered as the place it goes."""
from __future__ import annotations

import json
import os
import re
import time
from datetime import datetime
from pathlib import Path

STEM = 'Untitled'
LAST = 999      # .gitignore names one, two and three digits
NAME = re.compile(rf'{STEM}\d{{0,3}}', re.IGNORECASE)
KINDS = ('part', 'assembly', 'skeleton', 'document')


def reserved(name) -> bool:
    """A name git is told to leave out: only drafts have it."""
    return isinstance(name, str) and bool(NAME.fullmatch(name))


def draft_of(root: Path, relative) -> str:
    """The draft's folder when `relative` is the file of an Untitled draft, else ''."""
    from mtstudio.studio.studio_drafts import is_draft
    parts = str(relative or '').replace('\\', '/').split('/')
    if len(parts) == 3 and parts[0] == 'User Library' and reserved(parts[1]) and parts[2] == f'{parts[1]}.mt' and is_draft(root, parts[1]):
        return parts[1]
    return ''


def is_blank_text(text: str, name: str) -> bool:
    from mtstudio.studio.studio_new_model import _same_text, starter_sources
    return any(_same_text(text, starter) for starter in starter_sources(name))


def _starter(kind: str, name: str) -> str:
    from mtstudio.studio.studio_new_model import STARTER, STARTERS_FOLDER
    path = STARTERS_FOLDER / f'{kind}.mt'
    if not path.is_file():
        if kind == 'blank':
            return STARTER.format(name=name)
        raise ValueError(f'The {kind} starter is missing ({path.name})')
    return re.sub(r'^MT\s+[A-Za-z_]\w*', f'MT {name}', path.read_text(encoding='utf-8').replace('\r\n', '\n').rstrip('\n'), count=1)


# ---- the project it was opened from ------------------------------------------------------------------------------------------------

def target(root: Path, draft: str) -> str:
    """The project the draft was opened from, while it is still there."""
    from mtstudio.studio.studio_project_tags import _read
    name = _read(Path(root).resolve() / 'User Library' / draft).get('for')
    return name if _is_project(root, name) else ''


def _is_project(root: Path, name) -> bool:
    from mtstudio.studio.studio_drafts import is_draft
    return isinstance(name, str) and bool(re.fullmatch(r'\w+', name)) and (Path(root) / 'User Library' / name).is_dir() and not is_draft(root, name)


def _remember(root: Path, draft: str, project) -> None:
    from mtstudio.studio.studio_project_tags import FILE, _folder, _read
    folder = _folder(Path(root), draft)
    data = _read(folder)
    if reserved(project):      # opened from another blank file: what that one was opened from
        project = target(root, project)
    if (data.get('for') or '') == (project or ''):
        return
    data.pop('for', None)
    if _is_project(root, project):
        data['for'] = project
    (folder / FILE).write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')


# ---- open --------------------------------------------------------------------------------------------------------------------------

def _empty(root: Path, name: str, page: str, unsaved: set[str]) -> bool:
    """Is the draft `name` still as it was made, and in nobody's hands? What cannot be read counts as holding something."""
    from mtstudio.studio.open_files import _key, open_elsewhere
    from mtstudio.studio.studio_drafts import holds_more
    from mtstudio.studio.studio_new_model import _being_built
    relative = f'User Library/{name}/{name}.mt'
    path = Path(root) / relative
    if draft_of(root, relative) != name or not path.is_file() or _key(relative) in unsaved:
        return False
    try:
        if not is_blank_text(path.read_text(encoding='utf-8'), name):
            return False
    except (OSError, UnicodeDecodeError):
        return False
    return not (holds_more(root, name, path) or open_elsewhere(relative, page) or _being_built(root, relative))


_OPENED: dict[str, float] = {}      # when a blank file was last opened, by path: a tab that closes at that moment must not take it away


def opened_since(relative: str, moment: float) -> bool:
    from mtstudio.studio.open_files import _key
    return _OPENED.get(_key(relative), 0.0) > moment


def _clear_remains(root: Path, name: str) -> bool:
    """The folder of a draft whose file was removed, with nothing in it but shapes kept for speed (a build that ended after the tab closed writes
    them again): removed, so its name is free. Any other file in it, and it stays."""
    from mtstudio.studio.studio_drafts import _drop_cache, _remove_empty, holds_more, is_draft
    folder = root / 'User Library' / name
    if not folder.is_dir() or holds_more(root, name) or (folder / 'project.json').exists() and not is_draft(root, name):
        return False
    (folder / 'project.json').unlink(missing_ok=True)
    _drop_cache(folder)
    _remove_empty(folder)
    return not folder.exists()


def _set_history_aside(root: Path, name: str) -> None:
    """An earlier Untitled went to a project or was deleted, and its versions stayed under the name: they are not the new file's. Kept, renamed."""
    place = Path(root).parent / 'output' / 'versions'
    if (place / f'{name}.git').is_dir():
        stamp = datetime.now().strftime('%Y%m%d-%H%M%S-%f')
        try:
            os.rename(place / f'{name}.git', place / f'{name}-before-{stamp}.git')
        except OSError:
            pass      # in use: the new file's versions are added after them, nothing is lost


def open_blank(root: Path, payload: dict) -> dict:
    """payload: page (the window that asks), unsaved (paths with edits that window has not saved), project (the one open there).
    Returns {source_path, name, reused, project} and, for a new file, what create_file answers."""
    from mtstudio.studio import open_files
    from mtstudio.studio.studio_drafts import create
    from mtstudio.studio.studio_new_model import _standard_names
    from mtstudio.studio.studio_server import SOURCE_LOCK
    root = Path(root).resolve()
    page, unsaved = str(payload.get('page') or ''), {open_files._key(path) for path in payload.get('unsaved') or [] if isinstance(path, str)}
    with SOURCE_LOCK:      # two clicks are one file
        base = root / 'User Library'
        there = {path.name.lower() for path in base.iterdir()} if base.is_dir() else set()
        standard = _standard_names(root)
        for number in range(1, LAST + 1):
            name = STEM if number == 1 else f'{STEM}{number}'
            relative = f'User Library/{name}/{name}.mt'
            reused = name.lower() in there and not _clear_remains(root, name)
            if reused and not _empty(root, name, page, unsaved) or name.lower() in standard:
                continue
            made = {}
            if not reused:
                _set_history_aside(root, name)
                made = create(root, name, _starter('blank', name))
            _remember(root, name, payload.get('project'))
            _OPENED[open_files._key(relative)] = time.perf_counter()
            open_files.add(page, relative)      # said now: another window that asks a moment later gets one of its own
            return {**made, 'source_path': relative, 'name': name, 'reused': reused, 'draft': True, 'project': target(root, name)}
    raise ValueError(f'There are {LAST} Untitled drafts. Name or delete some of them first (Model Library, Drafts).')


def describe(root: Path, relative) -> dict:
    root = Path(root).resolve()
    name = draft_of(root, relative)
    if not name:
        return {'draft': False}
    path = root / 'User Library' / name / f'{name}.mt'
    return {'draft': True, 'name': name, 'empty': path.is_file() and is_blank_text(path.read_text(encoding='utf-8', errors='replace'), name), 'project': target(root, name)}


# ---- it is something now -----------------------------------------------------------------------------------------------------------

def _as_kind(root: Path, relative: str, text: str, kind: str) -> str:
    """The model's text marked as what was chosen. What is in it stays."""
    from mtstudio.studio.studio_commands import run_command
    role = 'Assembly' if kind == 'assembly' else 'Part'
    text = run_command(root, {'command': 'document.properties.set', 'params': {'values': {'role': role}}, 'source': text, 'source_path': relative})['source']
    if kind == 'skeleton' and not re.search(r'\bdescriptor\s*\{[^}]*\bskeleton\s+true\s*;', text):
        text = re.sub(r'(\bdescriptor\s*\{[^}]*?)\s*\}', r'\1 skeleton true; }', text, count=1)
    return text


def _free(root: Path, project: str, name: str) -> str:
    """`name`, or the next number of it that the project does not have. With no project: that is free for a project of its own."""
    from mtstudio.studio.studio_new_model import _standard_names, _taken_names
    taken = _taken_names(root, project or None) | _standard_names(root)
    stem, number, found = name, 2, name
    while found.lower() in taken or not project and reserved(found):
        found, number = f'{stem}{number}', number + 1
    return found


def settle(root: Path, payload: dict, chats=None) -> dict:
    """An Untitled draft becomes a real file. payload: source_path, content_hash, page, kind, name; project (a project that is there) or none (it gets
    one of its own, called new_project or else `name`); into (the folder of the project, else where its kind goes); source (the text to start with,
    used only while the draft is empty); auto (an agent chose: a name that is taken gets a number).
    Everything the draft has goes along (studio_drafts.move). When it is refused, the draft is as it was."""
    from mtstudio.language.mt_names import check_name
    from mtstudio.studio import project_places
    from mtstudio.studio.studio_drafts import _file, _header, move
    from mtstudio.studio.studio_server import SOURCE_LOCK, content_hash, read_source
    root = Path(root).resolve()
    kind = str(payload.get('kind') or '')
    if kind not in KINDS:
        raise ValueError(f'Choose what it is: {", ".join(KINDS)}')
    with SOURCE_LOCK:
        relative, path, text = _file(root, payload)
        draft = draft_of(root, relative)
        if not draft:
            raise ValueError('Only an Untitled draft is given its kind this way. Use Rename or Move to project.')
        project, making = str(payload.get('project') or '').strip(), not payload.get('project')
        if not making and not _is_project(root, project):
            raise ValueError(f'There is no project {project}. Choose another one.')
        name = str(payload.get('name') or '').strip().removesuffix('.mt')
        check_name(name, 'model name')
        if reserved(name):
            raise ValueError(f'{name} is the name of a file that is nothing yet. Give it a name of its own.')
        if payload.get('auto'):
            name = _free(root, project, name)
        making_name = str(payload.get('new_project') or '').strip() or name if making else ''
        blank = is_blank_text(text, draft)
        given = payload.get('source') if blank and isinstance(payload.get('source'), str) else None
        if kind == 'document':
            if not blank:
                raise ValueError('This file holds a model, so it cannot become a document. Choose part, assembly or skeleton.')
            return _document(root, draft, path, project or making_name, making, name, given or _starter('document', name))
        if given is not None:
            new = re.sub(r'^(\s*MT\s+)[A-Za-z_]\w*', rf'\g<1>{draft}', given, count=1)
        elif blank:
            new = _starter(kind, draft)
        else:
            new = _as_kind(root, relative, text, kind)
        _header(new, draft, name)      # refused now when it has no MT header
        into = payload.get('into')
        if into is None:
            places = project_places.new_file_places(root, project or None)
            into = '' if kind == 'skeleton' or making and making_name == name else places['assembly' if kind == 'assembly' else 'made']
        before = path.read_bytes()
        try:
            with path.open('w', encoding='utf-8', newline='') as handle:
                handle.write(new)
            result = move(root, {'source_path': relative, 'content_hash': content_hash(read_source(path)), 'page': payload.get('page'), 'new_name': name, 'into': into,
                                 **({'project': making_name, 'new_project': True} if making else {'project': project})}, chats=chats)
        except Exception:
            path.write_bytes(before)
            raise
    return {**result, 'kind': kind}


def _document(root: Path, draft: str, path: Path, project: str, making: bool, name: str, source: str) -> dict:
    """An empty draft that is a document after all: the document is written in the project and the draft goes."""
    from mtstudio.documents import library
    from mtstudio.studio.studio_drafts import _remove_empty, clear_empty, holds_more
    from mtstudio.studio.studio_server import create_project
    if making:
        create_project(root, project)
    try:
        made = library.new_document_from_source(root, project, name, source)
    except Exception:
        if making:
            _remove_empty(root / 'User Library' / project)
        raise
    kept = holds_more(root, draft, path)
    if not kept:
        path.unlink()
        clear_empty(root, draft)
    return {'source_path': made.get('path') or f'User Library/{project}/Documents/{name}.mt', 'project': project, 'kind': 'document', 'draft': False, 'moved': {},
            'removed': '' if kept else f'User Library/{draft}/{draft}.mt'}


def home(root: Path, project: str, name: str) -> str:
    """Where another file goes that an agent makes while it works in the draft `project`: the project the draft was opened from, else one made
    now for it, which the draft then goes to as well. Any other project is itself."""
    from mtstudio.studio.studio_drafts import is_draft
    from mtstudio.studio.studio_server import create_project
    root = Path(root).resolve()
    if not reserved(project) or not is_draft(root, project):
        return project
    found = target(root, project)
    if not found:
        found = create_project(root, _free(root, '', name))['name']
        _remember(root, project, found)
    return found


def beside(root: Path, relative: str) -> str:
    """The path for a named file asked for beside a blank draft (the Chat's Save as new part): a real file, so never in the folder git leaves out."""
    parts = str(relative or '').replace('\\', '/').split('/')
    if len(parts) < 3 or parts[0] != 'User Library' or not reserved(parts[1]):
        return relative
    return '/'.join([parts[0], home(root, parts[1], parts[-1].removesuffix('.mt')), *parts[2:]])
