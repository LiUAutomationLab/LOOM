"""Lossless MT section access and geometry-block migration."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from mtstudio.language.mt_words import section_id, word


def at(text: str, offset: int) -> str:
    """' (line N)' for an offset, so the editor can mark the line."""
    return f' (line {text.count(chr(10), 0, max(0, offset)) + 1})'


_SKIPPED = re.compile(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|/\*|"', re.S)   # a comment or a string; the last two only match when it is never closed
_NOT_NEWLINE = re.compile(r'[^\r\n]')


def mask(source: str) -> str:
    """The source with every comment and string blanked out (line breaks kept), so that delimiters can be matched without reading into them."""
    def blank(found):
        text = found.group()
        if text == '"':
            raise ValueError('Unclosed MT string' + at(source, found.start()))
        if text == '/*':
            raise ValueError('Unclosed MT comment' + at(source, found.start()))
        return _NOT_NEWLINE.sub(' ', text)
    return _SKIPPED.sub(blank, source)


def quoted_text(inner: str) -> str:
    """The text between two quotes as written, its escapes read (\\", \\\\, \\n, \\u00d8). Letters such as Ø and ° stay as they are: reading them with
    `unicode_escape` turned them into two wrong letters each (MT review D5, 2026-12-13). An escape MT does not know is left as written."""
    if '\\' not in inner:
        return inner
    try:
        return json.loads(f'"{inner}"', strict=False)
    except ValueError:
        return inner


def closing(masked: str, start: int) -> int:
    stack, opened, suspect = [], [], None
    pairs = {'}': '{', ')': '(', ']': '['}

    def line_indent(offset):   # leading spaces of the line an offset is on, and whether the offset is the first thing on that line
        begin = masked.rfind(chr(10), 0, offset) + 1
        return len(masked[begin:]) - len(masked[begin:].lstrip(' 	')), not masked[begin:offset].strip()

    for index in range(start, len(masked)):
        char = masked[index]
        if char in '{([':
            stack.append(char); opened.append(index)
        elif char in '})]':
            if not stack or stack.pop() != pairs[char]:
                raise ValueError('Unbalanced MT delimiters' + at(masked, index))
            partner = opened.pop()
            if suspect is None and char == '}':   # a closing brace that starts its line normally sits under the line that opened it; if not, a brace between them is missing
                (closer_indent, alone), (opener_indent, _) = line_indent(index), line_indent(partner)
                if alone and closer_indent != opener_indent: suspect = partner
            if not stack:
                return index
    raise ValueError('Unclosed MT block' + at(masked, suspect if suspect is not None else opened[-1] if opened else start))   # where a closing brace is most likely missing


def sections(source: str) -> list[dict]:
    if len(source) > 2_000_000:
        raise ValueError('MT source exceeds 2 MB')
    clean = mask(source)
    declaration = re.match(r'\s*(?:use\s+[\w.]+(?:\.\*)?\s*;\s*)*MT\s+([A-Za-z_]\w*)(?:\s*<\s*\w+(?:\s*,\s*\w+)*\s*>)?(?:\s+extends\s+[A-Za-z_][\w.]*)?\s*\{', clean.lstrip('\ufeff'))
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
            raise ValueError('Top-level MT declarations must be blocks' + at(clean, start))
        header = clean[start:opened].strip()
        if not re.fullmatch(r'[A-Za-z_]\w*(?:\s+[A-Za-z_]\w*)?', header):
            raise ValueError('Invalid MT section header' + at(clean, start))
        finish = closing(clean, opened)
        written, _, rest = header.partition(' ')      # `name` is the section's id, `word` is what the file says (mt_words)
        rows.append({'name': section_id(written), 'word': written, 'header': f'{section_id(written)} {rest}'.strip(), 'start': start, 'open': opened, 'end': finish + 1,
                     'body': source[opened + 1:finish]})
        position = finish + 1
    words = {row['word'] for row in rows}      # an older document and drawing has `about { object X; }` beside its `naturalLanguage`
    names = [row['header'] for row in rows if row['word'] != 'naturalLanguage' or 'about' not in words]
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
    return geometry_from_sections(sections(source))


def geometry_from_sections(rows) -> str | None:
    bodies = [row['body'] for row in rows if row['name'] in {'geometry', 'geometryObjects', 'geometryMethods','primitive'}
              or row['name']=='algorithm' and re.match(r'\s*operation\s+\w+\s*;',mask(row['body']))]
    return '\n'.join(bodies) if bodies else None


DATA_SECTIONS = {'collections', 'components', 'expressions', 'algorithm', 'primitive', 'contract', 'engineering', 'implementation'}


def needs_no_frame(all_sections) -> bool:
    """A definition without a geometry block that has no spatial frame: data-only bodies, and any Declaration (never built,
    so mt_descriptor accepts one with configuration only). require_local_frame and migrate_local_frame both ask this."""
    if any(item['name'] in DATA_SECTIONS for item in all_sections):
        return True
    descriptor = next((item['body'] for item in all_sections if item['name'] == 'descriptor'), '')
    return bool(re.search(r'\brole\s+Declaration\s*;', mask(descriptor)))


def require_local_frame(source: str) -> str:
    all_sections = sections(source)
    row = next((item for item in all_sections if item['name'] == 'geometry'), None)
    if row is None:
        if needs_no_frame(all_sections):
            return ''  # data-only definitions and Declarations have no spatial coordinate frame
        from mtstudio.language.mt_descriptor import OLD_SECTIONS, SECTIONS
        import difflib
        for item in all_sections:   # no body section was found: most often one of them is misspelled, so say that rather than ask for a geometry block
            if item['word'] not in SECTIONS and item['word'] == item['name'] and item['name'] not in OLD_SECTIONS:
                near = difflib.get_close_matches(item['name'], sorted(SECTIONS), 1) or [OLD_SECTIONS[old] for old in difflib.get_close_matches(item['name'], OLD_SECTIONS, 1)]
                raise ValueError(f"Unknown section '{item['name']}'{at(source, item['start'])}" + (f". Did you mean '{near[0]}'?" if near else ''))
        raise ValueError('MT source needs a body section: steps { ... }')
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
    all_sections = sections(source)
    row = next((item for item in all_sections if item['name'] == 'geometry'), None)
    if row is None:
        if needs_no_frame(all_sections):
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
    """A file's MT text. A file in a form MT no longer reads comes back upgraded (mt_descriptor.upgraded), so it opens, its spans
    match the text the editor holds, and saving it writes the current form."""
    # utf-8-sig: an editor such as Notepad may save the file with a byte-order mark, which is not MT text ("Unsupported MT token")
    # and must not count in the content hash either, so every reader of .mt sources drops it.
    with path.open(encoding='utf-8-sig', newline='') as handle:
        source = handle.read()
    from mtstudio.language.mt_descriptor import upgraded
    try:
        return upgraded(source)
    except ValueError:   # an unbalanced file: the parser reports it where it is read
        return source


def content_hash(source: str) -> str:
    return hashlib.sha256(source.encode('utf-8')).hexdigest()


def replace_section(source: str, name: str, body: str) -> str:
    row = next((item for item in sections(source) if item['name'] == name), None)
    if not row:
        end = closing(mask(source), mask(source).find('{'))
        return source[:end] + f'  {word(name)} {{\n{body}\n  }}\n' + source[end:]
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
    from mtstudio.language.mt_model_source import model_symbols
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
