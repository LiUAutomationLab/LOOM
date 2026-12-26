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


def real_path(path) -> Path:
    """`Path(path).resolve()` in the plain form. On Windows, resolve() now and then answers with the long-path prefix (\\\\?\\C:\\...): when a file
    in the folder is busy or changes between the two look-ups Python makes (ntpath.realpath), it keeps the prefix. is_relative_to(root) was then
    False for a file inside the library: one of three part agents starting together had "Choose a relative .mt path inside the library" for its
    own part, about one run in four (test_product_team, 2026-12-21)."""
    text = str(Path(path).resolve())
    if text.startswith('\\\\?\\') and not text.startswith('\\\\?\\UNC\\'):
        text = text[4:]
    return Path(text)


def contained_files(folder: Path, pattern: str = '*.mt', *, allow_file_links: bool = False) -> Iterator[Path]:
    """The files matching `pattern` anywhere under `folder` whose real location is inside the real `folder`.
    A file that is itself a symbolic link is left out, unless allow_file_links says a link whose target is inside is fine."""
    real = folder.resolve()
    parents: dict[Path, bool] = {}
    for path in (mt_files(folder) if pattern == '*.mt' else folder.rglob(pattern)):     # not into the held results (mt_files)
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


CACHE_FOLDERS = frozenset({'.mt-held', '.mt-cache', '__pycache__', '.git', 'node_modules'})   # never hold a model file


def mt_files(folder, suffix: str = '.mt') -> Iterator[Path]:
    """Every model file under `folder`, as folder.rglob('*.mt') gives them, without the cache folders beside the models (_mt_walk)."""
    for path, _entry in _mt_walk(folder, suffix):
        yield Path(path)


def mt_entries(folder, suffix: str = '.mt'):
    """(path text, os.stat_result) of every file mt_files gives, the stat taken from the folder listing (no system call more per file on
    Windows). A linked file gives its target's stat, or is left out when the link is broken."""
    for path, entry in _mt_walk(folder, suffix):
        try:
            yield path, entry.stat()
        except OSError:
            continue


def _mt_walk(folder, suffix: str):
    """Every model file under `folder` (as `folder.rglob('*.mt')` gives them, in walk order), without going into the cache folders
    beside the models: a project's held results (.mt-held) hold thousands of files, and an rglob of the library spent 0.4 s listing
    them for 1,300 .mt files (0.03 s without; speed audit SPD-017). Other hidden folders (.imports, .spec-check) are still read.
    Like os.walk, a linked folder is not entered."""
    import os
    want = suffix.lower()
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
                if entry.name not in CACHE_FOLDERS and not entry.is_symlink():
                    folders.append(entry.path)
            elif entry.name.lower().endswith(want):
                yield entry.path, entry
        stack.extend(reversed(folders))


def contained_relatives(folder, root, suffix: str = '.mt') -> list[str]:
    """The model files under `folder` as paths from `root` with /, links left out, as contained_files(folder) gives them (but not into the
    cache folders): text from one folder walk, no Path per file (a Chat request listed the library four times through Path objects,
    1.3 s of its 2.5 s on a busy PC; speed audit SPD-014). A linked folder is not entered, so every file found really lives inside."""
    import os
    text = os.fspath(root)
    start = len(text) + (0 if text.endswith(('/', os.sep)) else 1)
    return [path[start:].replace(os.sep, '/') for path, entry in _mt_walk(folder, suffix) if not entry.is_symlink()]
