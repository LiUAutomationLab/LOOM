"""Agents writing documents (DOC-077): a new draft document, a block added after or inside a line, and one exact piece of text replaced.

Each change goes through the checks a person's Save goes through (the text must read as a document, its descriptor must be complete
and right, and the file must not have changed since it was read), and through three more that hold for agents only:
  - an agent never releases a document: the status it writes is draft or in-review, and a document whose status is anything else
    (released, superseded, withdrawn, archived, as-received, live) is not changed by an agent;
  - a document translated from a file (an import, `contentAuthority native` or a `source` section) is not edited: its text is the file's;
  - a drawing (profile draw) is changed through the drawing tools, not here.
The tools that call these are in harness/doc_tools.py (doc.new, doc.add, doc.edit).
"""
from __future__ import annotations

from pathlib import Path

from mtstudio.documents import library
from mtstudio.documents.parser import DocumentError, descriptor_issues, parse_document

AGENT_STATUSES = ('draft', 'in-review')


def _checked(source: str, *, before: dict | None = None) -> dict:
    """The parsed document, or ValueError with what is wrong, as the Save button would say it."""
    try:
        parsed = parse_document(source)
    except DocumentError as error:
        raise ValueError(f'The text does not read as a document: {error}') from error
    wrong = descriptor_issues(parsed['descriptor'])
    if wrong:
        raise ValueError('Not written: ' + ' '.join(wrong))
    descriptor = parsed['descriptor']
    if descriptor.get('profile') == 'draw':
        raise ValueError('A drawing is changed with the drawing tools, not written as a document.')
    if descriptor.get('status') not in AGENT_STATUSES:
        raise ValueError(f"An agent writes a document as draft or in-review, not {descriptor.get('status')!r}: a person releases it.")
    if parsed.get('approvals') != ((before or {}).get('approvals') or []):   # a sign-off is a person's name on the document: an agent never writes one (R2-P07)
        raise ValueError('An agent does not write or change approvals: a person signs the document. Leave the approvals section as it is.')
    if before is not None and before['descriptor'].get('id') != descriptor.get('id'):
        raise ValueError('The change gives the document another id; write a new document instead (doc.new).')
    return parsed


def _editable(root: Path, relative: str) -> tuple[str, dict]:
    path = library.safe_path(root, relative)
    source = path.read_text(encoding='utf-8-sig')
    try:
        parsed = parse_document(source)
    except DocumentError as error:
        raise ValueError(f'{relative} does not read as a document now ({error}); a person must mend it first.') from error
    descriptor = parsed['descriptor']
    if descriptor.get('profile') == 'draw':
        raise ValueError('A drawing is changed with the drawing tools.')
    if descriptor.get('status') not in AGENT_STATUSES:
        raise ValueError(f"{relative} is {descriptor.get('status')}: an agent changes only draft and in-review documents. Write a new revision instead (doc.new).")
    if descriptor.get('contentAuthority') == 'native' or parsed.get('source'):
        raise ValueError(f'{relative} is a translation of a file; its text is the file\'s. Write a new document that cites it instead.')
    return source, parsed


def new(root: Path, project: str, name: str, source: str) -> dict:
    """A new draft document `<project>/Documents/<name>.mt` from MT text (its class name is set to `name`). Never over a file."""
    import re
    if not isinstance(source, str) or not source.strip():
        raise ValueError('Give the document as MT text: MT <Name> { descriptor { role Document; ... } document { ... } }.')
    if not isinstance(name, str) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,59}', name):
        raise ValueError('A document name is letters, digits and underscores, starting with a letter.')
    source = re.sub(r'^(\s*MT\s+)[A-Za-z_]\w*', lambda match: match[1] + name, source, count=1)
    _checked(source)
    return library.new_document_from_source(root, project, name, source)


def edit(root: Path, relative: str, old: str, new_text: str, *, expected_hash: str | None = None) -> dict:
    """Replace `old`, which must occur exactly once, with `new_text`."""
    with library.locked(root, relative):
        source, parsed = _editable(root, relative)
        if not isinstance(old, str) or not old:
            raise ValueError('Give the exact text to replace (doc.read shows the document).')
        count = source.count(old)
        if count != 1:
            raise ValueError(f'The text to replace occurs {count} times; it must occur once. Give more of the text around it.' if count else
                             'The text to replace is not in the document. Read it again (doc.read) and copy the text exactly.')
        changed = source.replace(old, str(new_text), 1)
        _checked(changed, before=parsed)
        return library.write_source(root, relative, changed, expected_hash=expected_hash or library._hash(source))


def add(root: Path, relative: str, text: str, *, after: str = '', inside: str = '', expected_hash: str | None = None) -> dict:
    """Write the block `text` (one or more MT statements) after the unit `after`, at the end of the section `inside`, or at the end
    of the document's body when neither is given."""
    if after and inside:
        raise ValueError('Say after a line or inside a section, not both.')
    if not isinstance(text, str) or not text.strip():
        raise ValueError('Give the block to add as MT, for example: paragraph "The mass is {Bicycle.mass}.";')
    with library.locked(root, relative):
        source, parsed = _editable(root, relative)
        anchor = after or inside
        if anchor:
            unit = next((row for row in parsed['units'] if row['anchor'] == anchor), None)
            if unit is None:
                raise ValueError(f'The document has no line {anchor}. Anchors: ' + ', '.join(row['anchor'] for row in parsed['units'][:40]) + '.')
            start = _line_start(source, (unit.get('locator') or {}).get('mt_line') or 0)
            open_brace, end = _statement(source, start)
            if inside:
                if open_brace < 0:
                    raise ValueError(f'{anchor} holds no lines; add after it instead.')
                at = source.rindex('}', open_brace, end)
            else:
                at = end
        else:
            close = parsed['spans'].get('document_close')   # the parser's place, never the first "document" in a title or summary (R2-P16)
            if close is None:
                raise ValueError('The document has no document { } section to add to.')
            at = close
        if inside or not anchor:   # before the closing brace, on lines of their own
            line_start = source.rfind('\n', 0, at) + 1
            closing = source[line_start:at]
            indent = (closing if not closing.strip() else '') + '  '
            block = _indented(text, indent)
            changed = source[:line_start] + block + '\n' + source[line_start:] if not closing.strip() else source[:at] + '\n' + block + '\n' + source[at:]
        else:   # after the statement, with its indent
            line = source[start:source.find('\n', start) if source.find('\n', start) >= 0 else len(source)]
            changed = source[:at] + '\n' + _indented(text, line[:len(line) - len(line.lstrip())]) + source[at:]
        _checked(changed, before=parsed)
        return library.write_source(root, relative, changed, expected_hash=expected_hash or library._hash(source))


# ----- reading the text -----

def _line_start(source: str, line: int) -> int:
    at = 0
    for _ in range(max(line, 1) - 1):
        at = source.index('\n', at) + 1
    return at


def _indented(text: str, indent: str) -> str:
    lines = text.strip('\n').splitlines()
    least = min((len(line) - len(line.lstrip()) for line in lines if line.strip()), default=0)
    return '\n'.join(indent + line[least:] if line.strip() else '' for line in lines)


def _statement(source: str, start: int) -> tuple[int, int]:
    """(the offset of its `{`, or -1; the offset just after it) of the statement starting at `start`: up to its `;`, or its block's `}` (and a `;` after it)."""
    index, depth, open_brace = start, 0, -1
    while index < len(source):
        letter = source[index]
        if letter == '"':
            index += 1
            while index < len(source) and source[index] != '"':
                index += 2 if source[index] == '\\' else 1
        elif source.startswith('//', index):
            index = source.find('\n', index)
            if index < 0:
                return open_brace, len(source)
            continue
        elif letter == '{':
            depth += 1
            if open_brace < 0:
                open_brace = index
        elif letter == '}':
            depth -= 1
            if depth == 0:
                index += 1
                if source[index:index + 1] == ';':
                    index += 1
                return open_brace, index
        elif letter == ';' and depth == 0:
            return open_brace, index + 1
        index += 1
    raise ValueError('The statement is not closed.')
