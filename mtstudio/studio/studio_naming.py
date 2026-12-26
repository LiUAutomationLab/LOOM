"""Class-name hygiene between the Standard Library and user projects.

A standard class is always reachable by its full path (Geometry.Hardware.IsoScrew), but a model may also name a class by its short name, and two classes
with one short name make that ambiguous. So a user class may not take the short name of a standard-library class, and the standard library may not hold
the same short name twice. `name_clashes` audits an existing library; `check_new_name` guards creating a file."""
from __future__ import annotations

from pathlib import Path
from mtstudio.language.path_scope import mt_files

STANDARD = 'Standard Library'


def standard_names(root: Path) -> dict[str, list[str]]:
    """Short class name -> the library-relative paths of the standard-library files that define it."""
    found: dict[str, list[str]] = {}
    base = Path(root) / STANDARD
    for path in sorted(mt_files(base)):
        found.setdefault(path.stem, []).append(path.relative_to(root).as_posix())
    return found


def free_project_name(root: Path, base: str) -> str:
    """`base`, or base2, base3 ...: the first name that is neither a project folder in the User Library (in any spelling of its case)
    nor the short name of a standard class. An importer names the project's root class after the file, and box.stl must not make a
    class Box beside the standard Box (check_new_name refuses that for a file made by hand)."""
    import os
    try:
        taken = {entry.casefold() for entry in os.listdir(Path(root) / 'User Library')}
    except OSError:
        taken = set()
    taken |= {name.casefold() for name in standard_names(root)}
    name, number = base, 1
    while name.casefold() in taken:
        number += 1
        name = f'{base}{number}'
    return name


def check_new_name(root: Path, relative: str) -> None:
    """Raise ValueError when a new user class would take a standard class's short name."""
    parts = Path(relative).parts
    if not parts or parts[0] == STANDARD:
        return
    taken = standard_names(root).get(Path(relative).stem)
    if taken:
        raise ValueError(f"'{Path(relative).stem}' is already a standard-library class ({taken[0]}): name your class something else, for example with your project's prefix")


def name_clashes(root: Path) -> dict[str, list[str]]:
    """Short names defined more than once, between the standard library and user projects or inside either: name -> files."""
    root = Path(root)
    everything: dict[str, list[str]] = {}
    for path in sorted(mt_files(root)):
        relative = path.relative_to(root).as_posix()
        if relative.startswith(('Standard Library/', 'User Library/')):
            everything.setdefault(path.stem, []).append(relative)
    standard = standard_names(root)
    clashes = {}
    for name, files in everything.items():
        if name in standard and (len(standard[name]) > 1 or len(files) > len(standard[name])):
            clashes[name] = files
        elif len(standard.get(name, [])) > 1:
            clashes[name] = files
    return clashes
