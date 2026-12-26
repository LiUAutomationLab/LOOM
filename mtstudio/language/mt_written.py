"""The safety net under every importer and generator that writes .mt files: read back what was written before saying it worked.

An import used to report Done while its model would not open (a class named by a part number, 6658K721, does not parse). Each
writer calls `check_written` with the files it wrote; a file that does not parse raises GeneratedMTError, "the generated MT is
invalid: <file>: <parser message>", and the job or command fails with it.
"""
from __future__ import annotations

from pathlib import Path
from mtstudio.language.path_scope import mt_files


class GeneratedMTError(ValueError):
    pass


def _library_root(path: Path) -> Path:
    for parent in path.parents:
        if parent.name in ('User Library', 'Standard Library'):
            return parent.parent
    return path.parent


def check_source(source: str, label: str = 'MT source', *, path: Path | None = None, root: Path | None = None) -> None:
    """Parse MT text as the Studio will (a document as a document, a class as a class, and the catalog's own read of it when its
    file and library are known); GeneratedMTError when it does not."""
    try:
        from mtstudio.documents.parser import is_document_source, parse_document
        if is_document_source(source):
            parse_document(source)
            return
        from mtstudio.language.mt_descriptor import parse_descriptor
        parse_descriptor(source)
        if path is not None:
            from mtstudio.language.kg2_methods import parse_mt
            parse_mt(path, root or _library_root(path), source=source)
    except GeneratedMTError:
        raise
    except Exception as error:      # every parser error is a ValueError, but a crash on odd text must not pass as success either
        message = str(error)
        if path is not None and message.startswith(f'{path}:'):
            message = message[len(f'{path}:'):].strip()
        raise GeneratedMTError(f'the generated MT is invalid: {label}: {message}') from error


def check_written(paths, root=None) -> list[Path]:
    """Read back each .mt file in `paths` (other files are ignored) and raise GeneratedMTError for the first one that does not parse.
    `root` (the library) makes the message name the file relative to it. Returns the files checked."""
    checked = []
    for path in paths:
        path = Path(path)
        if path.suffix != '.mt':
            continue
        resolved = path.resolve()
        library = Path(root).resolve() if root is not None else _library_root(resolved)
        if not resolved.is_relative_to(library):
            library = resolved.parent
        label = resolved.relative_to(library).as_posix() if library != resolved.parent else path.as_posix()
        try:
            source = path.read_text(encoding='utf-8-sig')
        except (OSError, UnicodeError) as error:
            raise GeneratedMTError(f'the generated MT is invalid: {label}: {error}') from error
        check_source(source, label, path=resolved, root=library)
        checked.append(path)
    return checked


def check_folder(folder, root=None) -> list[Path]:
    """check_written for every .mt file under `folder`."""
    return check_written(sorted(mt_files(Path(folder))), root)
