"""What changed in the library folder on disk, for the page that asks every few seconds (ui/src/diskWatch.js): files written by an agent, a
script, an editor or git show up without a reload."""
from __future__ import annotations

import hashlib
from functools import lru_cache
from pathlib import Path


def library_stamp(root: Path) -> str:
    """A short text that differs when a model or document file is added, removed or changed, or a project folder comes or goes. No file is read."""
    import os
    from mtstudio.language.path_scope import mt_entries
    root = Path(root).resolve()
    seen = hashlib.sha1()
    for path, stat in mt_entries(str(root)):
        seen.update(f'{path}|{stat.st_mtime_ns}|{stat.st_size}\n'.encode('utf-8', 'surrogatepass'))
    try:
        with os.scandir(root / 'User Library') as listing:
            for name in sorted(entry.name for entry in listing if entry.is_dir()):
                seen.update(f'{name}/\n'.encode('utf-8', 'surrogatepass'))
    except OSError:
        pass
    return seen.hexdigest()


@lru_cache(maxsize=256)
def _hash(path: str, modified_ns: int, size: int) -> str:
    from mtstudio.language.mt_source_document import content_hash, read_source
    return content_hash(read_source(Path(path)))


def library_changes(root: Path, open_files: list[str]) -> dict:
    """{library: stamp, files: {path: content hash, or None when it cannot be read}} for the files open in the page."""
    from mtstudio.studio.studio_library import source_path
    root = Path(root).resolve()
    files = {}
    for relative in open_files[:200]:
        try:
            path = source_path(root, relative)
            stat = path.stat()
            files[relative] = _hash(str(path), stat.st_mtime_ns, stat.st_size)
        except (ValueError, OSError):
            files[relative] = None
    return {'library': library_stamp(root), 'files': files}
