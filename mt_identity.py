"""Durable project and class metadata shared by Studio and its indexes."""
from __future__ import annotations

import hashlib
import json
import re
import tempfile
from pathlib import Path
from uuid import uuid4

from mt_source_document import CLASS_HEADER, mask, sections

PROJECT_METADATA = '.loom-project.json'
CLASS_ID = re.compile(r'[0-9a-f]{32}(?:[0-9a-f]{32})?\Z')


def identity(*parts):
    return hashlib.sha256('\0'.join(map(str, parts)).encode()).hexdigest()


def display_name(value):
    if not isinstance(value, str) or not 0 < len(value.strip()) <= 120:
        raise ValueError('Enter a display name of 1 to 120 characters')
    value = value.strip()
    if value in {'.', '..'} or any(c in '/\\' or not c.isprintable() for c in value):
        raise ValueError('Display names cannot contain path separators or control characters')
    return value


def project_details(root: Path, folder: Path) -> dict:
    metadata = folder / PROJECT_METADATA
    value = json.loads(metadata.read_text(encoding='utf-8')) if metadata.is_file() else {
        'project_id': folder.name, 'display_name': folder.name,
    }
    if not isinstance(value, dict):
        raise ValueError(f'Invalid project metadata in {folder.name}')
    project_id = value.get('project_id')
    if not isinstance(project_id, str) or not project_id or any(c in '/\\' or not c.isprintable() for c in project_id):
        raise ValueError(f'Invalid project ID in {folder.name}')
    if metadata.is_file() and project_id in {'standard', 'old', '.', '..'}:
        raise ValueError(f'Invalid project ID in {folder.name}')
    namespace = value.get('namespace', re.sub(r'^\d+', '', folder.name))
    if not isinstance(namespace, str) or not re.fullmatch(r'[A-Za-z_]\w*', namespace):
        raise ValueError(f'Invalid project namespace in {folder.name}')
    aliases = value.get('path_aliases', [])
    if not isinstance(aliases, list) or any(not isinstance(a, str) or not a or a in {'.', '..', 'old', 'standard'}
                                           or any(c in '/\\:' or not c.isprintable() for c in a) for a in aliases):
        raise ValueError(f'Invalid project path aliases in {folder.name}')
    return {'name': folder.name, 'project_id': project_id, 'namespace': namespace, 'path_aliases': aliases,
            'display_name': display_name(value.get('display_name')),
            'root_path': folder.relative_to(root).as_posix()}


def write_project_details(folder: Path, project_id: str, label: str, *, namespace=None, path_aliases=None):
    metadata = folder / PROJECT_METADATA
    value = json.loads(metadata.read_text(encoding='utf-8')) if metadata.is_file() else {}
    value.update(project_id=project_id, display_name=display_name(label))
    value['namespace'] = namespace if namespace is not None else value.get('namespace', re.sub(r'^\d+', '', folder.name))
    if path_aliases is not None:
        value['path_aliases'] = sorted(set(path_aliases))
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=folder, suffix='.tmp', delete=False) as handle:
            temporary = Path(handle.name)
            json.dump(value, handle, ensure_ascii=False, indent=2)
            handle.write('\n')
        temporary.replace(folder / PROJECT_METADATA)
    finally:
        if temporary and temporary.exists():
            temporary.unlink()


def project_storage_key(label: str) -> str:
    key = re.sub(r'[^A-Za-z0-9_]+', '_', label).strip('_')
    if not key or key[0].isdigit():
        key = 'Project_' + key
    if re.fullmatch(r'(?:CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])', key, re.IGNORECASE):
        key = 'Project_' + key
    return key[:80]


def project_directory_name(namespace: str, project_id: str) -> str:
    """Readable namespace plus the existing durable ID, never a SQLite row number."""
    if not re.fullmatch(r'[A-Za-z_]\w*', namespace):
        raise ValueError('Invalid project namespace')
    if not re.fullmatch(r'[A-Za-z0-9_-]+', project_id):
        raise ValueError('Project ID cannot be represented safely in a folder name')
    return namespace + '__' + project_id


def available_namespace(root: Path, label: str) -> str:
    from studio_library import project_entries
    occupied = {p['namespace'].casefold() for p in project_entries(root)} | {'old', 'standard'}
    stem = project_storage_key(label)
    candidate, number = stem, 1
    while candidate.casefold() in occupied:
        number += 1
        candidate = f'{stem}_{number}'
    return candidate


def canonical_library_path(root: Path, relative: str) -> str:
    """Resolve recorded old project paths without guessing or shadowing real files."""
    root = root.resolve()
    requested = Path(relative)
    if not relative or requested.is_absolute() or requested.drive or '..' in requested.parts:
        raise ValueError('Choose a relative MT library path inside the library')
    parts = requested.parts
    if len(parts) < 3 or parts[0] != 'User Library' or parts[1] == 'old' or (root / requested).exists():
        return requested.as_posix()
    from studio_library import project_entries
    choices = [p for p in project_entries(root) if parts[1] in p['path_aliases']]
    if len(choices) > 1:
        raise ValueError('Old project path is ambiguous; select the project by its current path')
    return (Path(choices[0]['root_path']).joinpath(*parts[2:]).as_posix() if choices else requested.as_posix())


def available_name(folder: Path, stem: str, suffix: str = '') -> str:
    occupied = {path.name.casefold() for path in folder.iterdir()} if folder.is_dir() else set()
    if not suffix:
        occupied.update({'standard', 'old'})
    candidate, number = stem, 1
    while (candidate + suffix).casefold() in occupied:
        number += 1
        candidate = f'{stem}_{number}'
    return candidate


def _class_fields(source: str):
    descriptor = next((row for row in sections(source) if row['name'] == 'descriptor'), None)
    fields = {}
    if descriptor:
        start = descriptor['open'] + 1
        for match in re.finditer(r'(?:^|(?<=;))\s*(classId|displayName)\s*;', mask(descriptor['body'])):
            name = match[1]
            value_start = start + match.end(1)
            value_end = start + match.end() - 1
            if name in fields:
                raise ValueError(f'Duplicate descriptor field {name}')
            try:
                value = json.loads(source[value_start:value_end])
            except json.JSONDecodeError as exc:
                raise ValueError(f'Descriptor field {name} requires a quoted string') from exc
            if not isinstance(value, str):
                raise ValueError(f'Descriptor field {name} requires a quoted string')
            fields[name] = (value, value_start, value_end)
    return descriptor, fields


def class_details(source: str, project_id: str, qualified_name: str, default_name: str) -> dict:
    fields = _class_fields(source)[1] if 'classId' in source or 'displayName' in source else {}
    stored_id = fields.get('classId', (None,))[0]
    if stored_id is not None and not CLASS_ID.fullmatch(stored_id):
        raise ValueError('Invalid MT class ID in descriptor')
    label = fields.get('displayName', (default_name,))[0]
    return {'class_id': stored_id or identity(project_id, qualified_name),
            'display_name': display_name(label)}


def source_identity(root: Path, path: Path, source: str) -> dict:
    """Use the same identity for source compilation, library entries and SQL.

    Legacy files retain their deterministic namespace-based identity. Reading
    identity never adds metadata or changes an MT file.
    """
    from mt_descriptor import qualified_name
    relative = path.relative_to(root)
    parts = relative.parts
    scope = (project_details(root, root / parts[0] / parts[1])['project_id']
             if len(parts) > 2 and parts[0] == 'User Library'
             else 'standard' if parts[0] == 'Standard Library' else 'unsorted')
    name = qualified_name(root, path)
    return {'project_id': scope, 'qualified_class': name,
            **class_details(source, scope, name, path.stem)}


def preserve_class_details(saved: str, draft: str, project_id: str, qualified_name: str, name: str) -> str:
    saved_details = class_details(saved, project_id, qualified_name, name)
    draft_fields = _class_fields(draft)[1] if 'classId' in draft or 'displayName' in draft else {}
    draft_id = draft_fields.get('classId', (None,))[0]
    if draft_id is not None and draft_id != saved_details['class_id']:
        raise ValueError('The MT class ID is stable and cannot be changed')
    saved_fields = _class_fields(saved)[1] if 'classId' in saved or 'displayName' in saved else {}
    if not (draft_fields or saved_fields):
        return draft
    label = saved_fields.get('displayName', (None,))[0] if 'displayName' not in draft_fields else None
    return with_class_details(draft, saved_details['class_id'], label)


def with_class_details(source: str, class_id: str, label: str | None = None) -> str:
    descriptor, fields = _class_fields(source)
    changes = {'classId': class_id}
    if label is not None:
        changes['displayName'] = display_name(label)
    inserts = []
    for name, value in changes.items():
        if name not in fields:
            inserts.append(f'{name} {json.dumps(value, ensure_ascii=False)};')
    patches = [(start, end, ' ' + json.dumps(changes[name], ensure_ascii=False))
               for name, (value, start, end) in fields.items() if name in changes and value != changes[name]]
    if inserts:
        if descriptor:
            start = descriptor['open'] + 1
            body = descriptor['body']
            multiline = re.match(r'[ \t]*(\r?\n[ \t]*)', body)
            separator = multiline[1] if multiline else ' '
            suffix = ' ' if not multiline and not body.startswith((' ', '\t')) else ''
            patches.append((start, start, separator + separator.join(inserts) + suffix))
        else:
            start = CLASS_HEADER.match(mask(source).lstrip('\ufeff')).end() + int(source.startswith('\ufeff'))
            newline = '\r\n' if '\r\n' in source else '\n'
            patches.append((start, start, f'{newline}  descriptor {{ {" ".join(inserts)} }}'))
    for start, end, value in sorted(patches, reverse=True):
        source = source[:start] + value + source[end:]
    return source


def new_id() -> str:
    return uuid4().hex
