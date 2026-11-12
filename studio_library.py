from __future__ import annotations
import hashlib
import re
from pathlib import Path
from typing import Any
from kg2_methods import MTParseError, _block, _without_comments, parse_mt
from mt_descriptor import DescriptorError, parse_descriptor

def source_path(root: Path, relative: str) -> Path:
    root = root.resolve()
    requested = Path(relative)
    if not relative or requested.is_absolute() or requested.drive:
        raise ValueError('Choose a relative MT library path')
    candidate = (root / requested).resolve()
    if not candidate.is_relative_to(root) or candidate.suffix.lower() != '.mt':
        raise ValueError('Source must be an MT file inside the library')
    if not candidate.is_file():
        raise ValueError('MT library source was not found')
    return candidate

def _entry(root: Path, path: Path) -> dict[str, Any]:
    relative = path.relative_to(root).as_posix()
    parts = path.relative_to(root).parts
    group = parts[0] if parts and parts[0] in {'Standard Library', 'User Library'} else 'Unsorted'
    folders = [re.sub('^\\d+', '', part) for part in (parts[1:-1] if group != 'Unsorted' else parts[:-1])]
    entry: dict[str, Any] = {'source_path': relative, 'source_absolute_path': str(path.resolve()), 'name': path.stem, 'namespace': '.'.join(folders), 'category': folders[0] if folders else 'Library', 'library_group': group, 'project': parts[1] if group == 'User Library' and len(parts) > 2 else None, 'kind': 'Definition', 'summary': '', 'parameters': [], 'method_signature': None, 'operations': [], 'parse_error': None, 'geometry_descriptor': None}
    try:
        record = parse_mt(path, root)
        entry['deprecated']=record.get('deprecated',False)
        entry.update({key: record[key] for key in ('name', 'summary', 'parameters', 'method_signature')})
        if record.get('class_features'):
            entry['class_features'] = record['class_features']
        entry['operations'] = [method['operation'] for method in record['methods']]
        source = _without_comments(path.read_text(encoding='utf-8'))
        interface = 'Interfaces' in folders or bool(re.search(r'\brole\s+Interface\s*;', _block(source, 'descriptor') or ''))
        entry['kind'] = 'Example' if record['is_example'] else 'Method' if record['method_signature'] else 'Interface' if interface else 'Definition'
        geometry_block = _block(source, 'geometry') or _block(source, 'geometryObjects') or ''
        if re.search('\\bobject\\s+\\w+\\s+[\\w.]+\\s*\\{', geometry_block):
            descriptor = parse_descriptor(source)
            entry['kind'] = 'Example' if record['is_example'] else 'Descriptor'
            entry['geometry_descriptor'] = {'usage': descriptor['metadata'].get('usage', 'Instance'), 'object_count': len(descriptor['objects']), 'method_count': len(descriptor['methods']), 'frame_count': len(descriptor['frames']), 'module_count': len(descriptor['modules'])}
    except (OSError, UnicodeError, MTParseError, DescriptorError) as exc:
        entry['parse_error'] = str(exc)
        entry['kind'] = 'Unparsed'
    entry['qualified_name'] = '.'.join([*folders, entry['name']])
    metadata = _block(_without_comments(path.read_text(encoding='utf-8')), 'descriptor') or ''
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
    return {'entry': _entry(root, path), 'source': source, 'content_hash': hashlib.sha256(source.encode('utf-8')).hexdigest()}
