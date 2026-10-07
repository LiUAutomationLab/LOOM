"""Lossless MT section access and geometry-block migration."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path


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
    declaration = re.match(r'\s*MT\s+([A-Za-z_]\w*)\s*\{', clean.lstrip('\ufeff'))
    if not declaration:
        raise ValueError('Expected one MT class declaration')
    root = clean.find('{', declaration.start())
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
    bodies = [row['body'] for row in sections(source) if row['name'] in {'geometry', 'geometryObjects', 'geometryMethods'}]
    return '\n'.join(bodies) if bodies else None


def migrate_source(source: str) -> str:
    rows = sections(source)
    legacy = next((row for row in rows if row['name'] == 'geometry'), None)
    if not legacy:
        return source
    objects, methods = [], []
    for statement in statements(legacy['body']):
        clean = mask(statement).strip()
        kind = clean.split(None, 1)[0] if clean else ''
        object_declaration = kind in {'output', 'interface', 'require', 'expose', 'placeholder', 'point', 'plane', 'profile', 'axis', 'direction'}
        if kind == 'module' and '.Interfaces.' in clean:
            object_declaration = True
        (objects if object_declaration else methods).append(statement)
    newline = '\r\n' if '\r\n' in source else '\n'
    replacements = [(legacy['start'], legacy['end'], '')]
    additions = []
    for name, values in (('geometryObjects', objects), ('geometryMethods', methods)):
        existing = next((row for row in rows if row['name'] == name), None)
        body = ''.join(values).strip('\r\n')
        if existing:
            if body.strip():
                replacements.append((existing['end'] - 1, existing['end'] - 1, newline + body + newline + '  '))
        else:
            additions.append(name + ' {' + newline + body + newline + '  }')
    replacements[0] = (legacy['start'], legacy['end'], (newline + '  ').join(additions))
    result = source
    for start, end, text in sorted(replacements, reverse=True):
        result = result[:start] + text + result[end:]
    sections(result)
    return result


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
