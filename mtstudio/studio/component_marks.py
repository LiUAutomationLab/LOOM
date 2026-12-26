"""Marks on a component of an assembly, kept in the assembly's descriptor: `reference_only ["wall"];` (a neighbour or a space model: shown, but
not counted in the mass, the clash check or the parts list), `not_in_parts_list ["jig"];` (a tool: left out of the parts list only) and
`one_line_in_parts_list ["panel"];` (a unit that is not taken apart: one line instead of its parts). They
belong to the file that places the component, so a jig a sub-assembly leaves out stays out wherever that sub-assembly is put.

`mark` writes them on the bodies of a build (mesh['reference_only'], mesh['not_in_parts_list']); kernel/mesh_origin.py counted() and listed()
read them back. What is built does not change."""
from __future__ import annotations

import re
from pathlib import Path

from mtstudio.kernel.mesh_origin import NOT_LISTED, REFERENCE, chain_of, last_name
from mtstudio.kernel.one_line_items import ONE_LINE, marked

MARKS = (REFERENCE, NOT_LISTED, ONE_LINE)
NAME = re.compile(r'"([A-Za-z_]\w*)"')
_files: dict[str, tuple] = {}      # path: (time and size of the file, its marks)


def _of_file(source: str) -> dict:
    from mtstudio.studio.assembly_mates import welded_together
    return {**marks_of(source), 'welded': welded_together(source)}


def marks_of(source: str) -> dict[str, list[str]]:
    """{mark: [component names]} of an assembly's text."""
    if not any(mark in source for mark in MARKS):
        return {mark: [] for mark in MARKS}
    from mtstudio.studio.studio_document import _read_block
    try:
        descriptor = _read_block(source, 'descriptor')
    except ValueError:
        descriptor = {}
    return {mark: list(dict.fromkeys(NAME.findall(descriptor.get(mark) or ''))) for mark in MARKS}


def _marks_in(root: Path, relative: str) -> dict:
    path = root / relative
    try:
        stat = path.stat()
        stamp = (stat.st_mtime_ns, stat.st_size)
        held = _files.get(str(path))
        if held is None or held[0] != stamp:
            held = _files[str(path)] = (stamp, _of_file(path.read_text(encoding='utf-8')))
        return held[1]
    except (OSError, ValueError):
        return {**{mark: [] for mark in MARKS}, 'welded': False}


def mark(wireframe, root, source: str) -> None:
    """Put the marks on the bodies of a build of `source`, each on a copy of its record: the kept build is shared. A mark the text no longer has
    is taken off again."""
    meshes = (wireframe or {}).get('meshes') if isinstance(wireframe, dict) else None
    if not meshes:
        return
    root, own, out = Path(root), marks_of(source or ''), []
    for mesh in meshes:
        chain = chain_of(mesh)
        files = {str(link.get('instance_path')): str(link.get('source_path') or '') for link in chain}
        main = str(chain[-1].get('instance_path')) if chain else ''
        found = {}
        for link in chain[:-1]:
            path = str(link.get('instance_path') or '')
            parent = path.rpartition('.')[0]
            marks = own if parent == main else _marks_in(root, files[parent]) if files.get(parent, 'Standard Library/').startswith('User Library/') else None
            if marks:
                found.update({kind: marked(link, chain) if kind == ONE_LINE else True for kind in MARKS if last_name(path) in marks[kind]})      # the outermost one that is one line wins
            if files[path].startswith('User Library/') and _marks_in(root, files[path])['welded']:      # its parts are all welded together: one item here
                found[ONE_LINE] = {**marked(link, chain), 'welded': True}
        if found or any(kind in mesh for kind in MARKS):
            mesh = {**{key: value for key, value in mesh.items() if key not in MARKS}, **{kind: found[kind] for kind in MARKS if kind in found}}
        out.append(mesh)
    if any(new is not old for new, old in zip(out, meshes)):
        wireframe['meshes'] = out


def _set(root, source: str, params: dict, kind: str, key: str, words: tuple[str, str]) -> tuple[str, str, dict]:
    from mtstudio.studio.studio_commands import list_modules
    from mtstudio.studio.studio_document import MAX_DISPLAY, _store
    names = [str(params['name']).strip()] if params.get('name') else [str(name).strip() for name in params.get('names') or []]
    if not names:
        raise ValueError('Give name: the component to mark')
    known = {row['name'] for row in list_modules(source)}
    missing = [name for name in names if name not in known]
    if missing:
        raise ValueError(f"No component called '{missing[0]}'")
    on = params.get(key, True) not in (False, 'false', 0)
    current = marks_of(source)[kind]
    rows = list(dict.fromkeys([*current, *names])) if on else [row for row in current if row not in names]
    rows = [row for row in rows if row in known][:MAX_DISPLAY]
    return _store(source, kind, rows), f'{", ".join(names)} {words[0] if on else words[1]}', {kind: rows}


def set_reference(root, source: str, params: dict) -> tuple[str, str, dict]:
    """component.reference: `name` (or `names`) shown for reference only, or a real part again (reference: false)."""
    return _set(root, source, params, REFERENCE, 'reference', ('is for reference only: shown, not counted in mass, clash checks or the parts list', 'counts as a part again'))


def set_unlisted(root, source: str, params: dict) -> tuple[str, str, dict]:
    """component.unlisted: `name` (or `names`) left out of the parts list, or in it again (unlisted: false)."""
    return _set(root, source, params, NOT_LISTED, 'unlisted', ('is left out of the parts list', 'is in the parts list again'))


def set_one_line(root, source: str, params: dict) -> tuple[str, str, dict]:
    """component.one_line: `name` (or `names`) as one line of the parts list, or its parts again (oneLine: false)."""
    return _set(root, source, params, ONE_LINE, 'oneLine', ('is one line of the parts list', 'is listed by its parts again'))


def unlisted_names(source: str) -> set[str]:
    """The components of the text a parts list does not count."""
    marks = marks_of(source)
    return {name for kind in (REFERENCE, NOT_LISTED) for name in marks[kind]}
