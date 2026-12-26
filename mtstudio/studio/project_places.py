"""Where a new file of a project goes. Every place that makes one asks here, so the folder names stand in one file.

A project that has a `library` folder keeps it: its parts and its sub-assemblies go there, as before 2026-12-23. Any other project gets

    <Project>/Assemblies            assemblies, but the first one, which stands at the top of the project
    <Project>/Parts/Made            parts, unless the person says they are bought or fasteners (LOOM cannot tell)
    <Project>/Parts/Bought
    <Project>/Parts/Fasteners

and a folder is made when its first file needs it. A project with a Parts folder of its own arrangement gets its new parts straight in Parts."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

OLD = 'library'
MADE, BOUGHT, FASTENERS, ASSEMBLIES = 'Parts/Made', 'Parts/Bought', 'Parts/Fasteners', 'Assemblies'
PART_KINDS = {'made': MADE, 'bought': BOUGHT, 'fastener': FASTENERS}
KNOWN = (OLD, MADE, BOUGHT, FASTENERS, ASSEMBLIES, 'Parts', 'SubAssemblies')      # where a project's part or sub-assembly is looked for by its name
_TOPS = {'library', 'parts', 'assemblies', 'subassemblies'}


def _project(root, project: str) -> Path:
    return Path(root) / 'User Library' / project


def _there(folder: Path) -> dict[str, Path]:
    """The folders in `folder`, by their name in small letters: Windows and macOS do not tell Library from library."""
    try:
        return {path.name.lower(): path for path in folder.iterdir() if path.is_dir()}
    except OSError:
        return {}


def folder_for(root, project: str, kind: str = 'made') -> str:
    """The folder, inside the project, of a new file of `kind`: made, bought, fastener or assembly. Nothing is made."""
    if kind != 'assembly' and kind not in PART_KINDS:
        raise ValueError('A part is made here, bought or a fastener')
    have = _there(_project(root, project))
    if OLD in have:
        return have[OLD].name
    if kind == 'assembly':
        own = have.get('assemblies') or have.get('subassemblies')
        return own.name if own else ASSEMBLIES
    parts = have.get('parts')
    if not parts:
        return PART_KINDS[kind]
    inside, wanted = _there(parts), PART_KINDS[kind].split('/')[1]
    if wanted.lower() in inside:
        return f'{parts.name}/{inside[wanted.lower()].name}'
    arranged = any(parts.glob('*.mt')) or any(name not in ('made', 'bought', 'fasteners') for name in inside)
    return parts.name if arranged and 'made' not in inside else f'{parts.name}/{wanted}'


def part_file(root, project: str, name: str, kind: str = 'made') -> str:
    """The library path of the project's part or sub-assembly called `name`: where it is, else where a new one of `kind` goes."""
    new, folder = folder_for(root, project, kind), _project(root, project)
    have = _there(folder)
    parts = have.get('parts')
    places = [have[top].name for top in ('library', 'assemblies', 'subassemblies') if top in have]
    if parts:
        inside = _there(parts)
        places += [parts.name, *(f'{parts.name}/{inside[one].name}' for one in ('made', 'bought', 'fasteners') if one in inside)]
    for place in (new, *places):      # the names as they are on disk: they are part of the class name
        if (folder / place / f'{name}.mt').is_file():
            return f'User Library/{project}/{place}/{name}.mt'
    return f'User Library/{project}/{new}/{name}.mt'


def class_of(relative: str) -> str:
    """How a `module` statement names a User Library file: Pen.Parts.Made.Cap."""
    return relative.removeprefix('User Library/').removesuffix('.mt').replace('/', '.')


def part_class(root, project: str, name: str, kind: str = 'made') -> str:
    return class_of(part_file(root, project, name, kind))


def new_file_places(root, project: str | None) -> dict[str, str]:
    """The folder of each kind for File > New ('' = the top of the project). In the new layout the first assembly stands at the top, later ones in Assemblies."""
    if not project:
        return {**PART_KINDS, 'assembly': ''}
    from mtstudio.studio.library_main import assemblies
    top = [path.relative_to(root).as_posix() for path in _project(root, project).glob('*.mt')]
    first = OLD in _there(_project(root, project)) or 'marked' not in assemblies(Path(root), top).values()
    return {**{kind: folder_for(root, project, kind) for kind in PART_KINDS}, 'assembly': '' if first else folder_for(root, project, 'assembly')}


def is_part_place(parts) -> bool:
    """Is this folder of a project (its names, without the project) one where the app puts new parts and assemblies?"""
    return '/'.join(parts) in KNOWN


def in_parts(relative: str) -> bool:
    """Is this library path a part or sub-assembly of a project, not a file at its top or one of its documents?"""
    parts = relative.split('/')
    return len(parts) > 3 and parts[0] == 'User Library' and parts[2].lower() in _TOPS


@lru_cache(maxsize=1)
def _standard() -> frozenset[str]:
    from mtstudio.language.mt_descriptor import strip_order_prefix
    shipped = Path(__file__).resolve().parents[2] / 'model_library' / 'Standard Library'
    return frozenset(strip_order_prefix(path.name) for path in shipped.iterdir() if path.is_dir()) if shipped.is_dir() else frozenset({'Geometry'})


def is_part_class(name: str) -> bool:
    """Does a class name (Pen.library.Cap, Pen.Parts.Made.Cap) name a file in a folder of a project?"""
    parts = str(name or '').split('.')
    return len(parts) > 2 and parts[1].lower() in _TOPS and parts[0] not in _standard()


def own_part(name: str, project: str) -> str:
    """The part a class of this project's folders names ('Pen.Parts.Made.Cap' -> 'Cap'), else ''."""
    parts = str(name or '').split('.')
    return parts[-1] if len(parts) > 2 and parts[0] == project and parts[1].lower() in _TOPS else ''
