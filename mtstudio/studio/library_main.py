"""Which models of the User Library are assemblies, and which one is the main model of its project, shown first in the Library.

The main model is, in this order: the one the person chose ("Set as main assembly", kept as `main` in the project's project.json), the file with the
project's name, the only file marked `role Assembly` at the top of the project. A project with none of them has no main model (a collection of parts)."""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

_CODE = re.compile(r'//[^\n]*|/\*.*?(?:\*/|$)|"(?:\\.|[^"\\\n])*"', re.S)
_ROLE = re.compile(r'\bdescriptor\s*\{[^{}]*\brole\s+(\w+)\s*;')
# The rule of ui/src/modelKind.js for a file that does not say what it is: joints, mates, a ground and components make an assembly
_CONNECTS = re.compile(r'\bmodule\s+Geometry\.(?:Assembly\.(?:Component|ComponentsFromBodies|MateSolids?)'
                       r'|Joints\.(?!(?:ContactSet|JointOrigin|JointPosition|OriginPoint|OriginJoint|RotateJoint|MotionTrace)\b)\w+)\s')


def assembly_of(source: str) -> str:
    """'marked' for a file that says role Assembly, 'joined' for one that says nothing and joins parts, else ''."""
    code = _CODE.sub(' ', source)
    role = _ROLE.search(code)
    if role:
        return 'marked' if role[1] == 'Assembly' else ''
    return 'joined' if _CONNECTS.search(code) else ''


@lru_cache(maxsize=4096)
def _assembly(path: str, modified_ns: int, size: int) -> str:
    try:
        with open(path, encoding='utf-8-sig', errors='replace') as stream:
            return assembly_of(stream.read())
    except OSError:
        return ''


def assemblies(root: Path, relatives: list[str]) -> dict[str, str]:
    """Those of the User Library's models that are assemblies, each with how it is known (assembly_of). A file is read once for each version of it; many new ones are read side by side,
    because opening a file is mostly waiting."""
    from concurrent.futures import ThreadPoolExecutor

    def look(relative):
        path = Path(root) / relative
        try:
            stat = path.stat()
        except OSError:
            return ''
        return _assembly(str(path), stat.st_mtime_ns, stat.st_size)
    mine = [relative for relative in relatives if relative.startswith('User Library/')]
    if len(mine) < 9:
        return {relative: how for relative in mine if (how := look(relative))}
    with ThreadPoolExecutor(8) as pool:
        return {relative: how for relative, how in zip(mine, pool.map(look, mine)) if how}


def chosen(root: Path, project: str) -> str:
    """The file name the person chose as the project's main model, or ''."""
    from mtstudio.studio.studio_project_tags import _read
    name = _read(Path(root) / 'User Library' / project).get('main')
    return name if isinstance(name, str) else ''


def main_models(root: Path, relatives: list[str], found: dict[str, str]) -> dict[str, str]:
    """{project: path of its main model}. relatives: the library's models (documents are not among them); found: those that are assemblies (assemblies())."""
    at_top: dict[str, list[str]] = {}
    for relative in relatives:
        parts = relative.split('/')
        if len(parts) == 3 and parts[0] == 'User Library':
            at_top.setdefault(parts[1], []).append(relative)
    mains = {}
    for project, files in at_top.items():
        for name in (chosen(root, project), f'{project}.mt'):
            if name and f'User Library/{project}/{name}' in files:
                mains[project] = f'User Library/{project}/{name}'
                break
        else:
            only = [relative for relative in files if found.get(relative) == 'marked']
            if len(only) == 1:
                mains[project] = only[0]
    return mains


def listing(root: Path, entries: list[dict]) -> dict:
    """What /api/library says beside its entries: {assemblies: [path], mains: {project: path}}."""
    root = Path(root).resolve()
    relatives = [entry['source_path'] for entry in entries]
    found = assemblies(root, relatives)
    return {'assemblies': list(found), 'mains': main_models(root, relatives, found)}


def write_choice(root: Path, project: str, name: str) -> None:
    """Keep `name` (a file at the top of the project) as its main model."""
    from mtstudio.studio.studio_project_tags import FILE, _folder, _read
    folder = _folder(Path(root), project)
    (folder / FILE).write_text(json.dumps({**_read(folder), 'main': name}, indent=2) + '\n', encoding='utf-8')


def renamed(root: Path, project: str, old: str, new: str) -> None:
    """The choice follows a file that got a new name."""
    if chosen(root, project) == old:
        write_choice(root, project, new)


def left(root: Path, project: str, name: str) -> None:
    """The chosen file went to another folder or project: the choice is dropped, and the rules find the main model again."""
    from mtstudio.studio.studio_project_tags import FILE, _folder, _read
    if chosen(root, project) == name:
        folder = _folder(Path(root), project)
        data = _read(folder)
        data.pop('main')
        (folder / FILE).write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8') if data else (folder / FILE).unlink()


def set_main(root: Path, payload: dict) -> dict:
    """Choose a project's main assembly. payload: source_path, an assembly at the top of a project."""
    from mtstudio.studio.studio_library import library_shape, source_path
    root = Path(root).resolve()
    relative = source_path(root, str(payload.get('source_path') or '')).relative_to(root).as_posix()
    parts = relative.split('/')
    if len(parts) != 3 or parts[0] != 'User Library':
        raise ValueError('The main assembly stands at the top of its project, not in a folder of it.')
    if not assemblies(root, [relative]):
        raise ValueError(f'{Path(relative).stem} is a part, not an assembly.')
    write_choice(root, parts[1], parts[2])
    return {'project': parts[1], **listing(root, library_shape(root))}
