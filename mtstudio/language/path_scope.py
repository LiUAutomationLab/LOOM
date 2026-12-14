"""Which files under a folder really live inside it.

The library code refuses a file whose real location (after following links and junctions) is outside the folder it is read
from. It used to ask `path.resolve()` for every file, and on Windows that is a system call or two per file, repeated for a
folder that does not change: listing the 360 library files cost 60 ms in it, and `allowed_paths` (run by every chat, reuse
and knowledge request) did three resolves per file.

A plain file's real location is its parent's real location plus its own name, so the parent folder is resolved once, and only
a file that is itself a link needs its own check. The answer is the same as resolving every file; tests/test_path_scope.py
compares the two on trees with junctions.
"""
from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path


def contained_files(folder: Path, pattern: str = '*.mt', *, allow_file_links: bool = False) -> Iterator[Path]:
    """The files matching `pattern` anywhere under `folder` whose real location is inside the real `folder`.
    A file that is itself a symbolic link is left out, unless allow_file_links says a link whose target is inside is fine."""
    real = folder.resolve()
    parents: dict[Path, bool] = {}
    for path in folder.rglob(pattern):
        parent = path.parent
        inside = parents.get(parent)
        if inside is None:
            inside = parents[parent] = parent.resolve().is_relative_to(real)
        if not inside:
            continue
        if path.is_symlink() and not (allow_file_links and path.resolve().is_relative_to(real)):
            continue
        yield path


def stat_walk(folder, *, suffix: str | None = None, hidden_folders: bool = True):
    """(path text, os.stat_result) of every file under `folder`, top-down, each folder's files and then its subfolders in name order (as
    os.walk with sorted lists gives them); `suffix` (compared without case, as Path.glob does on Windows) keeps only files ending in it,
    `hidden_folders=False` leaves out folders whose name starts with a dot. The stat comes from the folder listing itself (os.scandir):
    on Windows that costs nothing more, where os.stat or Path.stat of each file is a system call (about 0.07 ms): listing the library
    for every edit (the catalog's files, then the library fingerprint) stat-ed its 5,600 files one by one. Like os.walk, a linked folder
    is listed but not entered; a file whose listing gives no stat (a link) is stat-ed itself, and left out when that fails."""
    import os
    want = suffix.lower() if suffix else None
    stack = [os.fspath(folder)]
    while stack:
        top = stack.pop()
        try:
            with os.scandir(top) as listing:
                entries = sorted(listing, key=lambda entry: entry.name)
        except OSError:
            continue
        folders = []
        for entry in entries:
            try:
                is_folder = entry.is_dir()
            except OSError:
                is_folder = False
            if is_folder:
                if hidden_folders or not entry.name.startswith('.'):
                    folders.append(entry)
                continue
            if want is not None and not entry.name.lower().endswith(want):
                continue
            try:
                stat = entry.stat()
            except OSError:
                continue
            yield entry.path, stat
        stack.extend(entry.path for entry in reversed(folders) if not entry.is_symlink())
