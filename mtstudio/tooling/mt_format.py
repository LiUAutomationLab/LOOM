"""Put crowded algorithm lines one statement to a line.

    python -m mtstudio.tooling.mt_format [--write] [folder ...]      (default: the Standard Library)

A line of an `algorithm` body that holds four or more statements, or several statements and more than 120 characters, is split so
each statement has its own line at the same indent. Short groups that read as one thing (`p.x = 0 m; p.y = 0 m; p.z = 1 m;`) stay.
A file is only rewritten when its catalog record (kg2_methods.parse_mt) is the same afterwards apart from line numbers and spans, so
the format can never change what a model means. Each file keeps its own line ends.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from mtstudio.language.path_scope import mt_files

LIBRARY = Path(__file__).resolve().parents[2] / 'model_library'
MAX_LINE = 120
MAX_STATEMENTS = 3
_POSITION = re.compile(r'(span|line|content_hash|source_line|declarative_group)', re.I)   # where things are, not what they are


def _strip(value):
    if isinstance(value, dict):
        return {key: _strip(item) for key, item in value.items() if not _POSITION.search(key)}
    if isinstance(value, list):
        return [_strip(item) for item in value]
    return value


def format_source(source: str) -> str:
    from mtstudio.language.mt_source_document import mask, sections, statements
    rows = sections(source)
    algorithm = next((row for row in rows if row['name'] == 'algorithm'), None)
    if algorithm is None:
        return source
    newline = '\r\n' if '\r\n' in source else '\n'
    body = algorithm['body']
    out, changed = [], False
    for line in body.split('\n'):
        text = line.rstrip('\r')
        clean = mask(text) if '"' in text or '/' in text else text
        if clean.count(';') < 2 or '{' in clean or '}' in clean or '//' in text:
            out.append(line)
            continue
        try:
            parts = [part.strip() for part in statements(text.strip())]
        except ValueError:
            out.append(line)
            continue
        if len(parts) < 2 or not (len(parts) > MAX_STATEMENTS or len(text) > MAX_LINE):
            out.append(line)
            continue
        indent = text[:len(text) - len(text.lstrip())]
        ending = '\r' if line.endswith('\r') else ''
        out.extend(indent + part + ending for part in parts)
        changed = True
    if not changed:
        return source
    return source[:algorithm['open'] + 1] + '\n'.join(out) + source[algorithm['end'] - 1:]


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    from mtstudio.language.kg2_methods import parse_mt
    write = '--write' in argv
    roots = [Path(arg) for arg in argv if not arg.startswith('--')] or [LIBRARY / 'Standard Library']
    changed = kept = 0
    for root in roots:
        for path in sorted(mt_files(root.resolve())):
            source = path.read_bytes().decode('utf-8')
            try:
                formatted = format_source(source)
            except ValueError:
                continue
            if formatted == source:
                continue
            try:
                same = _strip(parse_mt(path, LIBRARY, source=source)) == _strip(parse_mt(path, LIBRARY, source=formatted))
            except ValueError:
                same = False
            if not same:
                kept += 1
                print('left as it is (the record would change):', path.relative_to(LIBRARY))
                continue
            changed += 1
            if write:
                path.write_bytes(formatted.encode('utf-8'))
    print(('formatted' if write else 'would format'), changed, 'files;', kept, 'left as they are')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
