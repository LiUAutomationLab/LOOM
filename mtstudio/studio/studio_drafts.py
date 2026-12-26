"""Drafts: where a new MT file starts when no project is chosen (the person's pick of 2026-12-12).

A draft is a small project folder of its own, `User Library/<Name>/<Name>.mt`, tagged `draft` in its project.json. The library lists
drafts together under Drafts, not as projects. So each draft has its own drawings, builds, chats and versions, and takes them along.

    create(root, name, source)                     a new draft
    rename(root, payload)                          a new name, in the same place; a draft with a name of its own is a draft no more
    rename_folder(root, payload)                   a new name for a project, or for a folder in one
    move(root, payload)                            into a project, a new one or one that is there, or into another folder of its own

Renaming or moving a file changes its class name, so the models that use it are rewritten to the new name."""
from __future__ import annotations

import json
import os
import re
import shutil
from pathlib import Path
from mtstudio.language.path_scope import mt_files
from mtstudio.studio import library_main
from mtstudio.studio.project_places import folder_for, is_part_place

TAG = 'draft'
OPEN_SECONDS = 180      # another window counts as having the file open when it said so this recently


def is_draft(root: Path, project: str) -> bool:
    from mtstudio.studio.studio_project_tags import _read
    return _read(Path(root).resolve() / 'User Library' / str(project or '')).get('tag') == TAG


def mark(root: Path, project: str, draft: bool) -> None:
    from mtstudio.studio.studio_project_tags import FILE, _folder, _read
    folder = _folder(Path(root), project)
    data = _read(folder)
    if draft:
        data['tag'] = TAG
    elif data.get('tag') == TAG:
        data.pop('tag')
        data.pop('for', None)      # where a blank file was opened from (blank_files.py): it has a place now
    path = folder / FILE
    if data:
        path.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
    elif path.exists():
        path.unlink()


def create(root: Path, name: str, source: str) -> dict:
    from mtstudio.studio.studio_server import create_file
    made = create_file(root, f'User Library/{name}/{name}.mt', source, create_project=True, draft=True)
    mark(root, name, True)
    return {**made, 'draft': True}


def _cache(folder: Path, path: Path) -> bool:
    """In a hidden folder of the project (.mt-held: built shapes kept for speed, made again when needed)?"""
    return any(part.startswith('.') for part in path.relative_to(folder).parts[:-1])


def _drop_cache(folder: Path) -> None:
    shutil.rmtree(folder / '.mt-held', ignore_errors=True)


def holds_more(root: Path, project: str, besides: Path | None = None) -> bool:
    """Does the project's folder have a file other than `besides` and its project.json?"""
    folder = Path(root).resolve() / 'User Library' / project
    return any(path.is_file() and path.name != 'project.json' and path != besides and not _cache(folder, path) for path in folder.rglob('*'))


def clear_empty(root: Path, project: str) -> bool:
    """Remove a draft's folder once its file is gone and nothing else was kept in it (drawings, builds, documents)."""
    folder = Path(root).resolve() / 'User Library' / project
    if not folder.is_dir() or not is_draft(root, project) or holds_more(root, project):
        return False
    (folder / 'project.json').unlink()
    _drop_cache(folder)
    _remove_empty(folder)
    return not folder.exists()


def _remove_empty(folder: Path) -> None:
    for path in sorted((path for path in folder.rglob('*') if path.is_dir()), key=lambda path: len(path.parts), reverse=True):
        try:
            path.rmdir()
        except OSError:
            pass
    try:
        folder.rmdir()
    except OSError:
        pass


# ---- the checks both share ---------------------------------------------------------------------------------------------------------

def _file(root: Path, payload: dict) -> tuple[str, Path, str]:
    """(path in the library, the file, its text), once nothing else is using it."""
    from mtstudio.studio.open_files import open_elsewhere
    from mtstudio.studio.studio_library import source_path
    from mtstudio.studio.studio_new_model import _being_built
    from mtstudio.studio.studio_server import content_hash, read_source
    relative = payload.get('source_path')
    parts = Path(relative).parts if isinstance(relative, str) else ()
    if len(parts) < 3 or parts[0] != 'User Library' or not parts[-1].endswith('.mt'):
        raise ValueError('Choose a model of the User Library')
    path = source_path(root, relative)
    text = read_source(path)
    expected = payload.get('content_hash')
    if isinstance(expected, str) and content_hash(text) != expected:
        raise ValueError('The MT file changed on disk. Reload it first.')
    if _being_built(root, relative):
        raise ValueError('A build is working on this file. Wait for it, or stop it first.')
    if open_elsewhere(relative, str(payload.get('page') or ''), OPEN_SECONDS):
        raise ValueError('This file is open in another window. Close it there first.')
    return Path(relative).as_posix(), path, text


def _header(text: str, old: str, new: str) -> str:
    if old == new:
        return text
    changed = re.sub(rf'^(\s*MT\s+){re.escape(old)}\b', rf'\g<1>{new}', text, count=1, flags=re.MULTILINE)
    if changed == text:
        raise ValueError('The MT header was not found')
    return changed


class _Edits:
    """Files written as one step: undo() puts every one back as it was."""

    def __init__(self):
        self.before: list[tuple[Path, bytes | None]] = []

    def write(self, path: Path, text: str) -> None:
        self.before.append((path, path.read_bytes() if path.exists() else None))
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('w', encoding='utf-8', newline='') as handle:
            handle.write(text)

    def undo(self) -> None:
        for path, data in reversed(self.before):
            try:
                path.unlink(missing_ok=True) if data is None else path.write_bytes(data)
            except OSError:
                pass


def _users(root: Path, names: set[str], skip: set[Path], prefix: str = '') -> list[Path]:
    """The models outside `skip` that name one of the classes, in their code or in a text, or a file under the library path `prefix` (a STEP file)."""
    from mtstudio.studio.studio_server import read_source
    found = []
    for path in mt_files((root / 'User Library')):
        if path.resolve() not in skip:
            text = read_source(path)
            if prefix and prefix in text or any(name in text for name in names) and _renamed_classes(text, {name: '' for name in names}) != text:
                found.append(path)
    return found


def _renamed_classes(text: str, names: dict[str, str]) -> str:
    """Every qualified class name of `names` written as its new one."""
    if not names:
        return text
    pattern = re.compile(r'(?<![\w.])(' + '|'.join(re.escape(name) for name in sorted(names, key=len, reverse=True)) + r')(?!\w)')
    return pattern.sub(lambda found: names[found.group(1)], text)


def _check(root: Path, paths: list[Path]) -> None:
    from mtstudio.studio.studio_server import parse_mt, read_source
    for path in paths:
        parse_mt(path, root, source=read_source(path))


def _tell(chats, *moved) -> None:
    """The conversations follow the file; when their database cannot be written the model is moved all the same."""
    if chats:
        try:
            chats(*moved)
        except Exception as error:   # noqa: BLE001
            print(f'The chats of a moved model stayed under its old name: {error}', flush=True)


# ---- rename ------------------------------------------------------------------------------------------------------------------------

def rename(root: Path, payload: dict, chats=None) -> dict:
    """Give a file a new name where it is. The main model of a project (and a draft) carries the folder's name, so the folder is renamed
    with it."""
    from mtstudio.language.mt_names import check_free_name, check_name
    from mtstudio.studio.studio_naming import check_new_name
    from mtstudio.studio.studio_new_model import PINNED
    from mtstudio.studio.studio_server import SOURCE_LOCK
    root = Path(root).resolve()
    new = str(payload.get('new_name') or '').strip().removesuffix('.mt')
    check_name(new, 'model name')
    with SOURCE_LOCK:
        relative, path, text = _file(root, payload)
        old, project = path.stem, Path(relative).parts[1]
        if new == old:
            raise ValueError('That is the name it already has')
        from mtstudio.studio import blank_files
        if blank_files.draft_of(root, relative) and (home := blank_files.target(root, project)):      # a blank file opened from a project goes there
            return move(root, {**payload, 'project': home, 'new_project': False, 'new_name': new, 'folder': None}, chats)
        # the shared NewModel project of before drafts holds unrelated models: there only the file is renamed
        if Path(relative).parts[2:] == (f'{project}.mt',) and (project != PINNED or is_draft(root, project)):
            return _rename_project(root, project, new, chats, draft=False)      # named: it leaves Drafts (the person, 2026-12-12)
        target = path.with_name(f'{new}.mt')
        check_free_name(path.parent, target.name)
        if target.exists():
            raise ValueError(f'{target.name} is already there. Choose another name.')
        target_relative = target.relative_to(root).as_posix()
        check_new_name(root, target_relative)
        result = _move_files(root, {relative: target_relative}, project, project, whole=False, chats=chats)
        if len(Path(relative).parts) == 3:
            library_main.renamed(root, project, path.name, target.name)
        return result


def _rename_project(root: Path, old: str, new: str, chats, *, draft: bool | None = None) -> dict:
    """User Library/<old>/ becomes User Library/<new>/ with its main model, and everything that names it follows."""
    from mtstudio.language.mt_names import check_free_name
    from mtstudio.studio.studio_naming import check_new_name
    from mtstudio.studio.studio_project_groups import project_renamed
    from mtstudio.studio.studio_server import project_folder, read_source
    folder, target = root / 'User Library' / old, root / 'User Library' / new
    was_draft = is_draft(root, old)
    old_rel, new_rel = f'User Library/{old}/{old}.mt', f'User Library/{new}/{new}.mt'
    edits, moved = _Edits(), {}
    if new != old:
        check_free_name(root / 'User Library', new)
        project_folder(root, new, existing=False)
        check_new_name(root, new_rel)
        inside = {path: path.relative_to(folder) for path in mt_files(folder)}
        classes = {'.'.join([old, *at.with_suffix('').parts]): '.'.join([new, *([new] if at.as_posix() == f'{old}.mt' else at.with_suffix('').parts)])
                   for at in inside.values()}
        users = _users(root, set(classes), {path.resolve() for path in inside}, f'User Library/{old}/')
        moved = {f'User Library/{old}/{at.as_posix()}': new_rel if at.as_posix() == f'{old}.mt' else f'User Library/{new}/{at.as_posix()}' for at in inside.values()}
        try:
            os.rename(folder, target)
        except OSError as error:
            raise ValueError(f'The folder {old} could not be renamed: a file in it is open in another program ({error.strerror or error}).') from None
        try:
            os.rename(target / f'{old}.mt', target / f'{new}.mt')
            touched = []
            for at in inside.values():
                place = target / (f'{new}.mt' if at.as_posix() == f'{old}.mt' else at)
                text = read_source(place)
                changed = _header(text, old, new) if at.as_posix() == f'{old}.mt' else text
                changed = _renamed_classes(changed, classes).replace(f'User Library/{old}/', f'User Library/{new}/')
                if changed != text:
                    edits.write(place, changed)
                    touched.append(place)
            for place in users:
                edits.write(place, _renamed_classes(read_source(place), classes).replace(f'User Library/{old}/', f'User Library/{new}/'))
                touched.append(place)
            _check(root, touched)
            _records(target, {old_rel: new_rel}, old, new, {}, edits)
        except Exception:
            edits.undo()
            if (target / f'{new}.mt').exists():
                os.rename(target / f'{new}.mt', target / f'{old}.mt')
            os.rename(target, folder)
            raise
        library_main.renamed(root, new, f'{old}.mt', f'{new}.mt')
        _versions(root, old, new)
        project_renamed(root, old, new)
        _register(root, new)
    if draft is not None and draft != was_draft:
        mark(root, new, draft)
    if new != old:
        _tell(chats, old, new, moved, True)
    return {'source_path': new_rel, 'project': new, 'renamed_from': old_rel, 'draft': is_draft(root, new), 'moved': moved}


def _register(root: Path, project: str) -> None:
    """The knowledge index learns of a project whose files are in place already. One it was told to leave out stays out: no reason to call the
    move or the restore a failure."""
    from mtstudio.studio.studio_server import register_project_soon
    try:
        register_project_soon(root, project)
    except ValueError:
        pass


FIXED = {'library', 'harness', 'documents', 'drawings', 'studies', 'presentations', 'parts', 'assemblies', 'pictures', 'stations'}      # folders of a project the app looks for by name
IN_PARTS = {'made', 'bought', 'fasteners'}      # and the same inside Parts
NOT_FOR_MODELS = {'harness', 'studies', 'presentations', 'pictures', 'reference', 'stations'}


def rename_folder(root: Path, payload: dict, chats=None) -> dict:
    """A new name for a project, with or without a main model of its name, or for a folder in one. What names its classes or its files follows.
    payload: source_path (the folder), new_name, page (the window that asks)."""
    from mtstudio.language.mt_names import check_free_name, check_name
    from mtstudio.studio.open_files import open_elsewhere
    from mtstudio.studio.studio_new_model import PINNED, _being_built
    from mtstudio.studio.studio_server import SOURCE_LOCK, project_folder, user_folder
    root = Path(root).resolve()
    new = str(payload.get('new_name') or '').strip()
    check_name(new, 'project name' if len(Path(str(payload.get('source_path') or '')).parts) == 2 else 'folder name')
    with SOURCE_LOCK:
        folder = user_folder(root, payload.get('source_path'))
        at = folder.relative_to(root)
        old, project, whole = folder.name, at.parts[1], len(at.parts) == 2
        if new == old:
            raise ValueError('That is the name it already has')
        fixed = FIXED if len(at.parts) == 3 else IN_PARTS if len(at.parts) == 4 and at.parts[2].lower() == 'parts' else ()
        if not whole and old.lower() in fixed:
            raise ValueError(f'The folder {old} keeps its name: LOOM looks for it by that name')
        if not whole and new.lower() in fixed:
            raise ValueError(f'{new} is a folder LOOM uses itself. Choose another name.')
        inside = [path.relative_to(folder) for path in mt_files(folder)]
        for part in inside:
            relative = (at / part).as_posix()
            if _being_built(root, relative):
                raise ValueError(f'A build is working on {part.name}. Wait for it, or stop it first.')
            if open_elsewhere(relative, str(payload.get('page') or ''), OPEN_SECONDS):
                raise ValueError(f'{part.name} is open in another window. Close it there first.')
        if whole and (folder / f'{old}.mt').is_file() and (project != PINNED or is_draft(root, project)):
            return _rename_project(root, old, new, chats, draft=False)
        target = folder.with_name(new)
        if whole:
            project_folder(root, new, existing=False)
        else:
            check_free_name(folder.parent, new)
            if target.exists():
                raise ValueError(f'{new} is already there. Choose another name.')
        return _rename_plain(root, folder, target, inside, whole, chats)


def _rename_plain(root: Path, folder: Path, target: Path, inside: list[Path], whole: bool, chats) -> dict:
    """The folder under its new name, its models under their own; everything that names them or a file beside them is rewritten."""
    from mtstudio.language.mt_descriptor import qualified_name
    from mtstudio.studio.studio_project_groups import project_renamed
    from mtstudio.studio.studio_server import read_source
    old_at, new_at = folder.relative_to(root).as_posix() + '/', target.relative_to(root).as_posix() + '/'
    origin, project = Path(old_at).parts[1], Path(new_at).parts[1]
    classes = {qualified_name(root, folder / at): qualified_name(root, target / at) for at in inside}
    users = _users(root, set(classes), {(folder / at).resolve() for at in inside}, old_at)
    edits = _Edits()
    try:
        os.rename(folder, target)
    except OSError as error:
        raise ValueError(f'The folder {folder.name} could not be renamed: a file in it is open in another program ({error.strerror or error}).') from None
    try:
        touched = []
        for place in [*(target / at for at in inside), *users]:
            text = read_source(place)
            changed = _renamed_classes(text, classes).replace(old_at, new_at)
            if changed != text:
                edits.write(place, changed)
                touched.append(place)
        _check(root, touched)
        _records(root / 'User Library' / project, {old_at: new_at}, origin, project, {}, edits)
    except Exception:
        edits.undo()
        os.rename(target, folder)
        raise
    if whole:
        _versions(root, origin, project)
        project_renamed(root, origin, project)
        _register(root, project)
        if is_draft(root, project):
            mark(root, project, False)
    moved = {old_at + at.as_posix(): new_at + at.as_posix() for at in inside}
    _tell(chats, origin, project, moved, whole)
    return {'source_path': new_at.rstrip('/'), 'project': project, 'renamed_from': old_at.rstrip('/'), 'draft': False, 'moved': moved}


def _versions(root: Path, old: str, new: str) -> None:
    """The project's version history goes with its name; one already kept under the new name is left alone."""
    place = root.parent / 'output' / 'versions'
    if (place / f'{old}.git').is_dir() and not (place / f'{new}.git').exists():
        try:
            os.rename(place / f'{old}.git', place / f'{new}.git')
        except OSError:
            pass      # in use: the history stays under the old name, the model is not affected


# ---- move --------------------------------------------------------------------------------------------------------------------------

def move(root: Path, payload: dict, chats=None) -> dict:
    """Put a file in a project. payload: source_path, content_hash, project, new_project (make it first), new_name (else it keeps its own).
    A draft goes with everything it has; a file of a project goes with its own builds. With `folder` ('' = the top) it goes to that folder of its own project;
    `into` is the folder of another project it goes to, one of the app's own ('' = the top), else a part goes with the parts and the rest to the top."""
    from mtstudio.language.mt_names import check_name
    from mtstudio.studio.studio_server import SOURCE_LOCK, create_project, project_folder
    root = Path(root).resolve()
    project, making = str(payload.get('project') or '').strip(), bool(payload.get('new_project'))
    with SOURCE_LOCK:
        relative, path, text = _file(root, payload)
        origin = Path(relative).parts[1]
        name = str(payload.get('new_name') or path.stem).strip().removesuffix('.mt')
        check_name(name, 'model name')
        draft = is_draft(root, origin)
        into = payload.get('into')
        if into is not None and not (into == '' or isinstance(into, str) and is_part_place(into.split('/'))):
            raise ValueError('That is not a folder for parts or assemblies')
        main = Path(relative).parts[2:] == (f'{origin}.mt',)
        if making:
            project = project or name
            if draft and main and project == name:      # the draft's own folder becomes the project
                return _rename_project(root, origin, name, chats, draft=False)
        elif not project:
            raise ValueError('Choose a project to move it to')
        if project == origin and payload.get('folder') is not None and not making:
            return _move_inside(root, relative, path, payload['folder'], chats)
        if project == origin:
            raise ValueError('It is already in that project')
        if main and not draft and any(other != path for other in mt_files(path.parent)):
            raise ValueError(f'{origin}.mt is the main model of the project {origin}, which has other models. Duplicate the project, or move its parts one by one.')
        if not making and is_draft(root, project):
            raise ValueError(f'{project} is a draft, not a project: move that one to a project first')
        made = False
        if making:
            create_project(root, project)
            made = True
        folder = project_folder(root, project, existing=True)
        try:
            files = {}
            for other in (sorted(mt_files((root / 'User Library' / origin))) if draft else [path]):
                at = other.relative_to(root / 'User Library' / origin)
                if other == path:
                    part = bool(re.search(r'\brole\s+Part\s*;', text))
                    place = Path(into) / f'{name}.mt' if into is not None else Path(folder_for(root, project)) / f'{name}.mt' if part and project != name else Path(f'{name}.mt')
                else:
                    place = at if len(at.parts) > 1 else Path(folder_for(root, project)) / at
                files[other.relative_to(root).as_posix()] = (Path('User Library') / project / place).as_posix()
            taken = [to for to in files.values() if (root / to).exists()]
            if taken:
                raise ValueError(f'{project} already has {", ".join(Path(to).name for to in taken)}. Give this file another name.')
            result = _move_files(root, files, origin, project, whole=draft, chats=chats)
            if len(Path(relative).parts) == 3 and not draft:
                library_main.left(root, origin, path.name)
            return result
        except Exception:
            if made:
                _remove_empty(folder)
            raise


def _move_inside(root: Path, relative: str, path: Path, folder: str, chats) -> dict:
    """A file into another folder of its own project. The folder is one that is there, or one of the app's own (project_places.py), made now."""
    from mtstudio.documents.role import is_document_file
    from mtstudio.language.mt_names import check_free_name
    if not isinstance(folder, str):
        raise ValueError('Choose a folder of the project')
    project, parts = Path(relative).parts[1], [part for part in folder.replace('\\', '/').split('/') if part]
    if is_draft(root, project):
        raise ValueError(f'{project} is a draft, not a project: move it to a project first')
    home = root / 'User Library' / project
    if any(part.startswith('.') or not re.fullmatch(r'\w+', part) for part in parts) or parts and parts[0].lower() in NOT_FOR_MODELS:
        raise ValueError('Models do not go in that folder. Choose another one.')
    if parts and parts[0].lower() in {'documents', 'drawings'} and not is_document_file(path):
        raise ValueError('That folder is for documents. Choose another one.')
    target_folder = home.joinpath(*parts)
    if not target_folder.is_dir() and not is_part_place(parts):
        raise ValueError(f'{project} has no folder {"/".join(parts)}')
    if not target_folder.resolve().is_relative_to(home.resolve()):
        raise ValueError('That folder leads outside the project')
    if target_folder.is_dir():      # Parts typed as parts: the class name takes the name on disk
        target_folder = target_folder.resolve()
    if target_folder == path.parent.resolve():
        raise ValueError('It is already in that folder')
    if Path(relative).parts[2:] == (f'{project}.mt',):
        raise ValueError(f'{project}.mt carries the name of the project, so it stays at the top of it')
    if target_folder.is_dir():
        check_free_name(target_folder, path.name)
    target = (target_folder / path.name).relative_to(root).as_posix()
    if (root / target).exists():
        raise ValueError(f'{"/".join(parts) or project} already has {path.name}. Give one of them another name first.')
    made = [place for place in (target_folder, target_folder.parent) if not place.exists()]
    try:
        result = _move_files(root, {relative: target}, project, project, whole=False, chats=chats)
    except Exception:
        for place in made:
            _remove_empty(place)
        raise
    if len(Path(relative).parts) == 3:
        library_main.left(root, project, path.name)
    return result


def _move_files(root: Path, files: dict[str, str], origin: str, project: str, *, whole: bool, chats) -> dict:
    """Move the models (old path: new path), rewrite what names them, and take the draft's other files (`whole`) or the models' builds along."""
    from mtstudio.language.mt_descriptor import qualified_name
    from mtstudio.studio.studio_naming import check_new_name
    from mtstudio.studio.studio_server import read_source
    old_folder, new_folder = root / 'User Library' / origin, root / 'User Library' / project
    for new in files.values():
        if (root / new).exists():      # never written over, whoever calls
            raise ValueError(f'{new} is already there')
        if origin != project:
            check_new_name(root, new)
    classes = {qualified_name(root, root / old): qualified_name(root, root / new) for old, new in files.items()}
    users = _users(root, set(classes), {(root / old).resolve() for old in files})
    extras = []
    if whole:      # drawings, documents, studies, imported STEP files ...: to the same place in the project
        for path in old_folder.rglob('*'):
            at = path.relative_to(old_folder)
            if path.is_file() and path.suffix != '.mt' and not _cache(old_folder, path) and at.parts[0] != 'harness' and at.as_posix() != 'project.json':
                if (new_folder / at).exists():
                    raise ValueError(f'{project} already has {at.as_posix()}. Rename one of them first.')
                extras.append((path, new_folder / at))
    edits, moved = _Edits(), []
    try:
        written = []
        for old, new in files.items():
            text = _header(read_source(root / old), Path(old).stem, Path(new).stem)
            text = _renamed_classes(text, classes)
            if whole:
                text = text.replace(f'User Library/{origin}/', f'User Library/{project}/')
            edits.write(root / new, text)
            written.append(root / new)
        for path in users:
            edits.write(path, _renamed_classes(read_source(path), classes))
            written.append(path)
        for old, new in files.items():
            edits.before.append((root / old, (root / old).read_bytes()))
            (root / old).unlink()
        _check(root, written)
        for path, target in extras:
            target.parent.mkdir(parents=True, exist_ok=True)
            os.replace(path, target)
            moved.append((path, target))
        if origin != project:
            _move_harness(old_folder, new_folder, files, origin, project, whole, edits, moved)
        elif (new_folder / 'harness').is_dir():
            _records(new_folder, files, origin, project, {}, edits)
    except Exception:
        for path, target in reversed(moved):
            path.parent.mkdir(parents=True, exist_ok=True)
            os.replace(target, path)
        edits.undo()
        raise
    if whole:
        (old_folder / 'project.json').unlink(missing_ok=True)
        _drop_cache(old_folder)
        _remove_empty(old_folder)
    _tell(chats, origin, project, files, whole)
    first = next(iter(files)) if len(files) == 1 else next((old for old in files if Path(old).parts[2:] == (f'{origin}.mt',)), next(iter(files)))
    return {'source_path': files[first], 'project': project, 'renamed_from': first, 'draft': is_draft(root, project), 'moved': files}


def _move_harness(old_folder: Path, new_folder: Path, files: dict, origin: str, project: str, whole: bool, edits: _Edits, moved: list) -> None:
    """The builds and drawings of the moved models. Pictures get the model's name in front (every project has a chat-drawing-1.png); what
    a project has one of (its spec, brief, notes) goes in harness/from_<name>/ when the project has its own."""
    source, target = old_folder / 'harness', new_folder / 'harness'
    if not source.is_dir():
        return
    stem = Path(next(iter(files.values()))).stem
    if whole:
        going = [path for path in source.rglob('*') if path.is_file() and not path.name.endswith('.lock')]
    else:
        going = []
        for path in (source / 'runs').glob('*.json'):
            try:
                if json.loads(path.read_text(encoding='utf-8')).get('source_path') in files:
                    going += [beside for beside in path.parent.glob(f'{path.stem}*') if beside.is_file()]      # with its activity log
            except (OSError, ValueError):
                continue
        said = ''.join(path.read_text(encoding='utf-8', errors='replace') for path in going)
        pictures = [path for path in (source / 'attachments').glob('*') if path.is_file() and path.name in said]
    renamed, places = {}, []
    for path in going if whole else [*going, *pictures]:
        at = path.relative_to(source)
        if at.parts[0] == 'attachments':
            place = target / 'attachments' / f'{stem}-{path.name}'
            number = 2
            while place.exists():
                place = target / 'attachments' / f'{stem}-{number}-{path.name}'
                number += 1
            renamed[path.name] = place.name
        elif at.parts[0] == 'runs':
            place = target / at
        else:
            place = target / at if not (target / at.parts[0]).exists() else target / f'from_{stem}' / at
        places.append((path, place))
    for path, place in places:
        place.parent.mkdir(parents=True, exist_ok=True)
        if place.exists():
            raise ValueError(f'{project} already has {place.relative_to(new_folder).as_posix()}')
        if not whole and path.parent.name == 'attachments':      # other models of that project may show the same picture: a copy
            shutil.copy2(path, place)
            edits.before.append((place, None))
        else:
            os.replace(path, place)
            moved.append((path, place))
    _records(target, files, origin, project, renamed, edits, only=[place for _, place in places])


def _records(folder: Path, files: dict, origin: str, project: str, pictures: dict, edits: _Edits, only: list | None = None) -> None:
    """Paths written in the project's JSON records (runs, spec, ledger, drawings): the moved files and pictures under their new names."""
    for path in only if only is not None else [path for path in folder.rglob('*') if path.is_file()]:
        if path.suffix not in ('.json', '.jsonl'):
            continue
        try:
            text = path.read_text(encoding='utf-8')
        except (OSError, UnicodeDecodeError):
            continue
        changed = text
        for old, new in files.items():
            changed = changed.replace(old, new)
        if pictures or only is not None or origin != project:
            for old, new in pictures.items():
                changed = re.sub(rf'(?<![\w.-]){re.escape(old)}(?![\w-])', new, changed)
            changed = changed.replace(f'User Library/{origin}/', f'User Library/{project}/')
            changed = re.sub(rf'("project"\s*:\s*"){re.escape(origin)}"', lambda found: f'{found.group(1)}{project}"', changed)
        if changed != text:
            edits.write(path, changed)
