"""A file chosen with Browse in a tool's insert panel (Import STEP, From DXF, Insert mesh ...): it is kept in the open model's project folder, under
reference/, and the panel's path field gets its library path ("User Library/Bracket/reference/flange.dxf"), which the class reads. Typing a path still
works; this only saves the user finding where the file has to go (tool guide audit 2026-11-21, fix 4)."""
from __future__ import annotations

import hashlib
import io
import re
from pathlib import Path

MAX_BYTES = 300_000_000
# What the import classes read (ui/src/moduleCommands.js FILE_PORTS says which tool takes which)
SUFFIXES = {'.step', '.stp', '.igs', '.iges', '.brep', '.brp', '.xbf', '.stl', '.obj', '.gltf', '.glb', '.xyz', '.csv', '.txt', '.pts', '.asc', '.ply', '.dxf',
            '.gbr', '.ger', '.gko', '.gm1', '.gtl', '.gbl', '.gts', '.gbs', '.gto', '.gbo', '.drl', '.xln', '.exc', '.pos',
            '.png', '.jpg', '.jpeg', '.webp', '.gif', '.svg'}   # a decal's or face canvas's artwork (tool guide re-check TG-020, TG-021)


def _digest(path):
    hasher = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            hasher.update(chunk)
    return hasher.hexdigest()


SHARED_FOLDER = 'Reference files'


def reference_folder(library, source):
    """The folder a model's chosen files go in: reference/ in its User Library project (the folder under User Library that holds it). A model that is not in the
    User Library (a Standard Library class opened in the app) has no project of its own, and the shipped library is not written to: its files go in
    User Library/Reference files/reference/, which any model can read by its library path."""
    from mtstudio.studio.studio_library import source_path
    library = Path(library).resolve()
    model = source_path(library, source)
    parts = model.relative_to(library).parts
    if not parts or parts[0] != 'User Library':
        return library / 'User Library' / SHARED_FOLDER / 'reference'
    project = library / 'User Library' / parts[1] if len(parts) > 2 else model.parent
    return project / 'reference'


def save_reference(library, source, stream, length, original_name):
    """Save an uploaded file in the model's project folder; {'path': its library path, 'reused': whether the same file was there already}."""
    library = Path(library).resolve()
    suffix = Path(original_name or '').suffix.lower()
    if suffix == '.dwg':      # kept as the DXF it holds, which is what the classes read
        from mtstudio.studio import dwg_files
        if not 0 < length <= dwg_files.MAX_BYTES:
            raise ValueError('The DWG file is empty or larger than 100 MB')
        data = dwg_files.to_dxf(stream.read(length))
        return save_reference(library, source, io.BytesIO(data), len(data), Path(original_name).stem + '.dxf')
    if suffix not in SUFFIXES:
        raise ValueError(f'LOOM does not read {suffix or "files without an extension"} files here')
    if length <= 0 or length > MAX_BYTES:
        raise ValueError('The file is empty or larger than 300 MB')
    folder = reference_folder(library, source)
    folder.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r'[^A-Za-z0-9_.-]+', '_', Path(original_name).stem).strip('._')[:60] or 'file'
    partial = folder / f'.{slug}{suffix}.part'
    try:
        with open(partial, 'wb') as out:
            left = length
            while left:
                chunk = stream.read(min(1 << 20, left))
                if not chunk:
                    raise ValueError('The upload ended early')
                out.write(chunk)
                left -= len(chunk)
        digest, number = _digest(partial), 1
        while True:      # the same file chosen again is the one already there; another file of that name gets a number
            target = folder / (f'{slug}{suffix}' if number == 1 else f'{slug}_{number}{suffix}')
            if not target.exists():
                partial.replace(target)
                reused = False
                break
            if target.is_file() and _digest(target) == digest:
                reused = True
                break
            number += 1
    finally:
        partial.unlink(missing_ok=True)
    return {'path': target.relative_to(library).as_posix(), 'reused': reused}
