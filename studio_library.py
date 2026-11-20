from __future__ import annotations
import hashlib
import re
from pathlib import Path
from typing import Any
from kg2_methods import MTParseError, _block, _without_comments, parse_mt
from mt_descriptor import DescriptorError, parse_descriptor
from mt_identity import canonical_library_path, class_details, project_details

def source_path(root: Path, relative: str) -> Path:
    root = root.resolve()
    requested = Path(relative)
    if not relative or requested.is_absolute() or requested.drive:
        raise ValueError('Choose a relative MT library path')
    candidate = (root / canonical_library_path(root, relative)).resolve()
    if not candidate.is_relative_to(root) or candidate.suffix.lower() != '.mt':
        raise ValueError('Source must be an MT file inside the library')
    if not candidate.is_file():
        raise ValueError('MT library source was not found')
    return candidate

def _entry(root: Path, path: Path, source: str | None = None) -> dict[str, Any]:
    relative = path.relative_to(root).as_posix()
    parts = path.relative_to(root).parts
    group = parts[0] if parts and parts[0] in {'Standard Library', 'User Library'} else 'Unsorted'
    folders = [re.sub('^\\d+', '', part) for part in (parts[1:-1] if group != 'Unsorted' else parts[:-1])]
    if group == 'User Library' and len(parts) > 2 and parts[1] != 'old':
        folders[0] = project_details(root, root / 'User Library' / parts[1])['namespace']
    entry: dict[str, Any] = {'source_path': relative, 'source_absolute_path': str(path.resolve()), 'name': path.stem, 'namespace': '.'.join(folders), 'category': folders[0] if folders else 'Library', 'library_group': group, 'project': parts[1] if group == 'User Library' and len(parts) > 2 else None, 'kind': 'Definition', 'summary': '', 'parameters': [], 'method_signature': None, 'operations': [], 'parse_error': None, 'geometry_descriptor': None}
    if source is None:
        from mt_source_document import read_source
        source = read_source(path)
    clean_source = _without_comments(source)
    try:
        record = parse_mt(path, root, source=source)
        entry['deprecated']=record.get('deprecated',False)
        entry.update({key: record[key] for key in ('name', 'summary', 'parameters', 'method_signature')})
        if record.get('class_features'):
            entry['class_features'] = record['class_features']
        entry['operations'] = [method['operation'] for method in record['methods']]
        interface = 'Interfaces' in folders or bool(re.search(r'\brole\s+Interface\s*;', _block(clean_source, 'descriptor') or ''))
        entry['kind'] = 'Example' if record['is_example'] else 'Method' if record['method_signature'] else 'Interface' if interface else 'Definition'
        entry['method_interface'] = interface and bool(re.search(r'\binterface\s+Method\b', _block(clean_source, 'contract') or ''))
        geometry_block = _block(clean_source, 'geometry') or _block(clean_source, 'geometryObjects') or ''
        if re.search('\\bobject\\s+\\w+\\s+[\\w.]+\\s*\\{', geometry_block):
            descriptor = parse_descriptor(clean_source)
            entry['kind'] = 'Example' if record['is_example'] else 'Descriptor'
            entry['geometry_descriptor'] = {'usage': descriptor['metadata'].get('usage', 'Instance'), 'object_count': len(descriptor['objects']), 'method_count': len(descriptor['methods']), 'frame_count': len(descriptor['frames']), 'module_count': len(descriptor['modules'])}
    except (OSError, UnicodeError, MTParseError, DescriptorError) as exc:
        entry['parse_error'] = str(exc)
        entry['kind'] = 'Unparsed'
    entry['qualified_name'] = '.'.join([*folders, entry['name']])
    project = project_details(root, root / 'User Library' / entry['project']) if entry['project'] else None
    scope = project['project_id'] if project else 'standard' if group == 'Standard Library' else 'unsorted'
    entry.update(project_id=scope, project_display_name=project['display_name'] if project else None)
    try:
        entry.update(class_details(source, scope, entry['qualified_name'], entry['name']))
    except ValueError as exc:
        entry.update(class_details('', scope, entry['qualified_name'], entry['name']))
        entry.update(kind='Unparsed', parse_error=str(exc))
    metadata = _block(clean_source, 'descriptor') or ''
    binding = {key: json_value for key, json_value in re.findall('\\b(designId|componentId)\\s+"([^"\\\\]*)"\\s*;', metadata)}
    if binding:
        entry['source_binding'] = binding
    return entry

def library_inventory(root: Path) -> list[dict[str, Any]]:
    root = root.resolve()
    entries = []
    for path in sorted(root.rglob('*.mt')):
        if path.resolve().is_relative_to(root):
            entry=_entry(root,path)
            if not entry.get('deprecated'):entries.append(entry)
    return entries


def library_projects(root: Path) -> list[str]:
    user = root.resolve() / 'User Library'
    return sorted(path.name for path in user.iterdir() if path.is_dir() and path.name!='old') if user.is_dir() else []


def project_entries(root: Path) -> list[dict]:
    root = root.resolve()
    user = root / 'User Library'
    projects = []
    for name in library_projects(root):
        folder = user / name
        if name == 'standard' or folder.is_symlink() or not folder.resolve().is_relative_to(user):
            continue
        projects.append(project_details(root, folder))
    if len({row['project_id'] for row in projects}) != len(projects):
        raise ValueError('Multiple project folders declare the same project ID')
    if len({row['namespace'].casefold() for row in projects}) != len(projects):
        raise ValueError('Multiple project folders declare the same logical namespace')
    return projects


def library_project(root: Path, identifier: str) -> dict:
    projects = project_entries(root)
    for key in ('project_id', 'name', 'namespace'):
        for row in projects:
            if row[key] == identifier:
                return row
    aliases = [p for p in projects if identifier in p['path_aliases']]
    if len(aliases) == 1:
        return aliases[0]
    raise ValueError('Project was not found in User Library')


def library_folders(root: Path) -> list[str]:
    root = root.resolve()
    user = root / 'User Library'
    if not user.is_dir():
        return []
    return sorted(path.relative_to(root).as_posix() for path in user.rglob('*')
                  if path.is_dir() and not path.is_symlink() and not (hasattr(path, 'is_junction') and path.is_junction())
                  and path.resolve().is_relative_to(user))

def library_source(root: Path, relative: str) -> dict[str, Any]:
    root = root.resolve()
    path = source_path(root, relative)
    from mt_source_document import read_source
    source = read_source(path)
    return {'entry': _entry(root, path, source), 'source': source, 'content_hash': hashlib.sha256(source.encode('utf-8')).hexdigest()}
