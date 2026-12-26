"""Whether an .mt file is a document (`role Document`) or a drawing (a document of `profile draw`) rather than a model: the one
test, used by the library walks, the class catalog, the knowledge index, the drawing reader and the read-back of written files
(mtstudio.documents.parser and mtstudio.language.mt_drawing forward to it). Imports nothing from the language, so any of them can
call it without an import cycle."""
from __future__ import annotations

import os
import re
from functools import lru_cache
from pathlib import Path

HEAD = 8000   # the descriptor comes first; a document is known from the start of its file
_HIDDEN = re.compile(r'//[^\n]*|/\*.*?(?:\*/|$)|"(?:\\.|[^"\\\n])*"', re.S)   # comments and strings: never read a role out of one
_DESCRIPTOR = re.compile(r'\bdescriptor\s*\{([^{}]*)\}')
_ROLE = re.compile(r'\brole\s+Document\b')
_DRAW = re.compile(r'\bprofile\s+draw\b')


def _descriptor(source: str) -> str:
    head = _HIDDEN.sub(lambda match: ' ' * len(match[0]), source[:HEAD])
    found = _DESCRIPTOR.search(head)
    return found[1] if found else ''


def is_document_source(source: str) -> bool:
    return bool(_ROLE.search(_descriptor(source)))


def is_drawing_source(source: str) -> bool:
    descriptor = _descriptor(source)
    return bool(_ROLE.search(descriptor) and _DRAW.search(descriptor))


@lru_cache(maxsize=4096)
def _cached(path: str, modified_ns: int, size: int) -> bool:
    try:
        with open(path, encoding='utf-8', errors='replace') as stream:
            return is_document_source(stream.read(8000))
    except OSError:
        return False


def warm(paths) -> None:
    """Look at many files at once. Opening a file is mostly waiting (a virus scanner looks at each new one for several milliseconds), and waiting overlaps;
    a file already looked at costs a dictionary lookup."""
    from concurrent.futures import ThreadPoolExecutor
    keys = []
    for path in paths:
        try:
            stat = os.stat(path)
        except OSError:
            continue
        keys.append((str(Path(path)), stat.st_mtime_ns, stat.st_size))
    keys = [key for key in keys if key not in _looked_at]     # starting 16 threads for files all looked at already was a third of a docs list
    if len(keys) > 8:
        with ThreadPoolExecutor(16) as pool:
            list(pool.map(lambda key: _cached(*key), keys))
    if len(_looked_at) > 8192:
        _looked_at.clear()
    _looked_at.update(keys)


_looked_at: set = set()      # (path, modified, size) that warm has had looked at (a set, as lru_cache cannot be asked what it holds)


def is_document_file(path) -> bool:
    try:
        stat = os.stat(path)
    except OSError:
        return False
    return _cached(str(Path(path)), stat.st_mtime_ns, stat.st_size)


def is_document_stat(path, stat) -> bool:
    """is_document_file for a path whose os.stat the caller already has."""
    return _cached(str(Path(path)), stat.st_mtime_ns, stat.st_size)
