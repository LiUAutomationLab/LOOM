"""Lossless MT section access and geometry-block migration."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

CLASS_HEADER = re.compile(
    r'\s*MT\s+(?P<name>[A-Za-z_]\w*)(?:\s*<(?P<types>\s*\w+(?:\s*,\s*\w+)*\s*)>)?'
    r'(?:\s+extends\s+(?P<base>[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*))?\s*\{'
)

def mask(source: str) -> str:
    result = list(source)
    index = 0
    while index < len(source):
        start = index
        if source.startswith('//', index):
            end = source.find('\n', index)
            index = len(source) if end < 0 else end
        elif source.startswith('/*', index):
            end = source.find('*/', index + 2)
            if end < 0:
                raise ValueError('Unclosed MT comment')
            index = end + 2
        elif source[index] == '"':
            index += 1
            while index < len(source) and source[index] != '"':
                index += 2 if source[index] == '\\' else 1
            if index >= len(source):
                raise ValueError('Unclosed MT string')
            index += 1
        else:
            index += 1
            continue
        for position in range(start, index):
            if result[position] not in '\r\n':
                result[position] = ' '
    return ''.join(result)


def closing(masked: str, start: int) -> int:
    stack = []
    pairs = {'}': '{', ')': '(', ']': '['}
    for index in range(start, len(masked)):
        char = masked[index]
        if char in '{([':
            stack.append(char)
        elif char in '})]':
            if not stack or stack.pop() != pairs[char]:
                raise ValueError('Unbalanced MT delimiters')
            if not stack:
                return index
    raise ValueError('Unclosed MT block')


def sections(source: str) -> list[dict]:
    if len(source) > 2_000_000:
        raise ValueError('MT source exceeds 2 MB')
    clean = mask(source)
    declaration = CLASS_HEADER.match(clean.replace('\ufeff', ' ', 1) if clean.startswith('\ufeff') else clean)
    if not declaration:
        raise ValueError('Expected one MT class declaration')
    root = declaration.end() - 1
    end = closing(clean, root)
    if clean[end + 1:].strip():
        raise ValueError('Unexpected content after MT class')
    rows, position = [], root + 1
    while position < end:
        match = re.search(r'\S', clean[position:end])
        if not match:
            break
        start = position + match.start()
        opened = clean.find('{', start, end)
        if opened < 0 or ';' in clean[start:opened]:
            raise ValueError('Top-level MT declarations must be blocks')
        header = clean[start:opened].strip()
        if not re.fullmatch(r'[A-Za-z_]\w*(?:\s+[A-Za-z_]\w*)?', header):
            raise ValueError('Invalid MT section header')
        finish = closing(clean, opened)
        rows.append({'name': header.split()[0], 'header': header, 'start': start, 'open': opened, 'end': finish + 1,
                     'body': source[opened + 1:finish]})
        position = finish + 1
    names = [row['header'] for row in rows]
    if len(names) != len(set(names)):
        raise ValueError('Duplicate MT section')
    return rows


def statements(body: str) -> list[str]:
    clean, rows, start, position = mask(body), [], 0, 0
    while position < len(clean):
        char = clean[position]
        if char in '{([':
            position = closing(clean, position) + 1
            if char == '{':
                tail = position
                while tail < len(clean) and clean[tail].isspace():
                    tail += 1
                # Keep an if/else together for lossless source edits and indexing.
                if re.match(r'else\b',clean[tail:]) and re.match(r'\s*if\b',clean[start:]):
                    position=tail+4
                    continue
                if tail < len(clean) and clean[tail] == ';':
                    position = tail + 1
                rows.append(body[start:position]); start = position
        elif char == ';':
            position += 1; rows.append(body[start:position]); start = position
        else:
            position += 1
    if mask(body[start:]).strip():
        raise ValueError('Unterminated MT statement')
    if body[start:].strip():
        rows.append(body[start:])
    return rows


def geometry_program(source: str) -> str | None:
    bodies = [row['body'] for row in sections(source) if row['name'] in {'geometry', 'geometryObjects', 'geometryMethods','primitive'}
              or row['name']=='algorithm' and re.match(r'\s*operation\s+\w+\s*;',mask(row['body']))]
    return '\n'.join(bodies) if bodies else None


def require_local_frame(source: str) -> str:
    all_sections = sections(source)
    row = next((item for item in all_sections if item['name'] == 'geometry'), None)
    if row is None:
        header = CLASS_HEADER.match(mask(source))
        if (header and header['base']) or any(item['name'] in {'collections','components','expressions','algorithm','primitive','contract','engineering','implementation'} for item in all_sections):
            return ''  # Data-only definitions have no spatial coordinate frame.
        raise ValueError('MT source needs a geometry block with one local frame')
    declarations = [match[1] for statement in statements(row['body'])
                    if (match := re.match(r'\s*frame\s+CoordinateFrame\s+([A-Za-z_]\w*)\s*\{', mask(statement)))]
    if len(declarations) != 1:
        raise ValueError('An MT file must declare exactly one local CoordinateFrame in geometry')
    return declarations[0]


def migrate_source(source: str) -> str:
    rows = sections(source)
    old = [row for row in rows if row['name'] in {'geometryObjects', 'geometryMethods'}]
    if not old:
        return source
    if any(row['name'] == 'geometry' for row in rows):
        raise ValueError('Cannot merge split geometry blocks with an existing geometry block')
    old.sort(key=lambda row: row['start'])
    newline = '\r\n' if '\r\n' in source else '\n'
    bodies = [row['body'].strip('\r\n').rstrip() for row in old]
    body = (newline + newline).join(part for part in bodies if part)
    merged = 'geometry {' + newline + body + newline + '  }'
    replacements = [(old[0]['start'], old[0]['end'], merged)]
    replacements.extend((row['start'], row['end'], '') for row in old[1:])
    result = source
    for start, end, text in sorted(replacements, reverse=True):
        result = result[:start] + text + result[end:]
    clean = mask(result)
    for match in reversed(list(re.finditer(r'\bgeometryObjects\b', clean))):
        result = result[:match.start()] + 'geometry' + result[match.end():]
    sections(result)
    return result


def migrate_library(root: Path) -> list[Path]:
    changed = []
    root = root.resolve()
    for path in sorted(root.rglob('*.mt')):
        if not path.resolve().is_relative_to(root):
            raise ValueError('MT file resolves outside the library')
        source = read_source(path)
        migrated = migrate_source(source)
        if migrated != source:
            with path.open('w', encoding='utf-8', newline='') as handle:
                handle.write(migrated)
            changed.append(path)
    return changed


def migrate_local_frame(source: str) -> str:
    row = next((item for item in sections(source) if item['name'] == 'geometry'), None)
    if row is None:
        if any(item['name'] in {'collections','components','expressions','algorithm','primitive','contract','engineering','implementation'} for item in sections(source)):
            return source
        return replace_section(source, 'geometry',
                               '    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }')
    body = row['body']
    clean = mask(body)
    declarations = list(re.finditer(r'\bframe\s+CoordinateFrame\s+([A-Za-z_]\w*)\s*\{', clean))
    newline = '\r\n' if '\r\n' in source else '\n'
    if not declarations:
        name, index = 'localFrame', 2
        while re.search(r'\b' + re.escape(name) + r'\b', clean):
            name = 'localFrame' + str(index)
            index += 1
        insertion = (newline + f'    frame CoordinateFrame {name} '
                     '{ translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }')
        return source[:row['open'] + 1] + insertion + source[row['open'] + 1:]
    if len(declarations) == 1:
        return source
    raise ValueError('MT geometry must have exactly one local frame; migrate geometry into method inputs')


def migrate_library_frames(root: Path) -> list[Path]:
    changed = []
    root = root.resolve()
    for path in sorted(root.rglob('*.mt')):
        if not path.resolve().is_relative_to(root):
            raise ValueError('MT file resolves outside the library')
        source = read_source(path)
        migrated = migrate_local_frame(source)
        if migrated != source:
            with path.open('w', encoding='utf-8', newline='') as handle:
                handle.write(migrated)
            changed.append(path)
    return changed


def read_source(path: Path) -> str:
    with path.open(encoding='utf-8', newline='') as handle:
        return handle.read()


def content_hash(source: str) -> str:
    return hashlib.sha256(source.encode('utf-8')).hexdigest()


def replace_section(source: str, name: str, body: str) -> str:
    row = next((item for item in sections(source) if item['name'] == name), None)
    if not row:
        end = closing(mask(source), mask(source).find('{'))
        return source[:end] + f'  {name} {{\n{body}\n  }}\n' + source[end:]
    return source[:row['open'] + 1] + '\n' + body.rstrip() + '\n  ' + source[row['end'] - 1:]


def patch_parameters(source: str, parameters: list[dict]) -> str:
    row = next((item for item in sections(source) if item['name'] == 'configuration'), None)
    if not row:
        return source
    body = row['body']
    for parameter in parameters:
        symbol = parameter.get('source_symbol') or parameter.get('label')
        pattern = re.compile(r'(\bparameter\s+\w+\s+' + re.escape(symbol or '') + r'\b[^;]*?\bdefault\s+)([^;]+)')
        match = pattern.search(body)
        if not match:
            continue
        value = parameter['default_value']
        text = json.dumps(value) if isinstance(value, (str, bool, list)) else str(value)
        unit = parameter.get('unit')
        if unit:
            text += ' ' + unit
        annotation = re.search(r'\s+annotation\b.*', match[2], re.S)
        body = body[:match.start(2)] + text + (annotation[0] if annotation else '') + body[match.end(2):]
    return source[:row['open'] + 1] + body + source[row['end'] - 1:]


def identity_block(geometry: dict, recipe: dict) -> str:
    from mt_model_source import model_symbols
    symbols = model_symbols(geometry, recipe)
    lines = ['    identities {']
    for category, kind in (('objects', 'object'), ('parameters', 'parameter'), ('frames', 'frame')):
        lines.extend(f'      {kind} {json.dumps(name)} id {json.dumps(key)};' for key, name in symbols[category].items())
    lines.extend(f'      method {json.dumps(symbols["objects"][row["output_object_id"]])} catalog {json.dumps(row["method_id"])} id {json.dumps(row["id"])};' for row in recipe.get('methods', []) if row['output_object_id'] in symbols['objects'])
    return '\n'.join([*lines, '    }'])


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Merge legacy MT geometry blocks')
    parser.add_argument('library_root', type=Path)
    parser.add_argument('--one-local-frame', action='store_true')
    arguments = parser.parse_args()
    operation = migrate_library_frames if arguments.one_local_frame else migrate_library
    for path in operation(arguments.library_root):
        print(path)
