"""Cite from the stored file: a person reads the raw file beside the document (a PDF in the viewer), types the page and the line, and the unit is written with its locator.

A PDF is stored and cited, not converted (docs/architecture/MT_DOCUMENTS.md §14.4, §14.6). Nothing here reads the PDF: the quote is what the person typed, so the unit carries
`at page N` and is shown as not machine-checked. A file the adapter can search (a Word document, a spreadsheet) is checked: a quote that does not occur in it is refused.

    native(root, path)    the raw file of a document, to be shown: bytes, content type, name; refused unless it sits beside the document and is the file the document names
    cite(root, path, page, quote, ...)   append `paragraph "<quote>" at page N;` to the document and return the document as `library.read` does
"""
from __future__ import annotations

import re
from pathlib import Path

from mtstudio.documents import library
from mtstudio.documents.adapters import registry
from mtstudio.documents.adapters.base import Raw
from mtstudio.documents.adapters.render import mt
from mtstudio.documents.parser import DocumentError, parse_document

TYPES = {'.pdf': 'application/pdf', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.txt': 'text/plain; charset=utf-8', '.csv': 'text/plain; charset=utf-8'}
VIEWABLE = tuple(TYPES)
QUOTE_LIMIT = 2000
KINDS = ('paragraph', 'note', 'caution', 'warning')


def native(root: Path, relative: str) -> dict:
    """The file a document was made from, ready to send to the viewer. Other kinds of file are not sent: a browser would open or run them."""
    path = library.safe_path(root, relative)
    parsed = parse_document(path.read_text(encoding='utf-8-sig'))
    state = library.native_state(root, relative, parsed)
    if state is None:
        raise ValueError('This document has no stored file.')
    if state.get('missing'):
        raise ValueError(f"The stored file {state['file']} is missing.")
    raw = Path(root).resolve() / state['path']
    if raw.suffix.lower() not in VIEWABLE:
        raise ValueError(f'{raw.suffix or "This kind of file"} is not shown in the viewer; open it in its own program.')
    return {'name': raw.name, 'type': TYPES[raw.suffix.lower()], 'data': raw.read_bytes(), 'matches': state['matches']}


def _document_block(lines: list[str]) -> int:
    """The index of the line that closes the `document { ... }` section (two spaces of indent, as every renderer writes it)."""
    start = next((index for index, line in enumerate(lines) if re.fullmatch(r'  document\s*\{', line.rstrip())), None)
    if start is None:
        raise ValueError('The document has no document section to add to.')
    for index in range(start + 1, len(lines)):
        if lines[index].rstrip() == '  }':
            return index
    raise ValueError('The document section is not closed.')


def cite(root: Path, relative: str, page, quote: str, *, kind: str = 'paragraph', expected_hash: str | None = None) -> dict:
    if kind not in KINDS:
        raise ValueError(f'A cited place is a {", ".join(KINDS)}, not {kind!r}.')
    try:
        number = int(page)
    except (TypeError, ValueError):
        raise ValueError('Give the page number as a whole number.') from None
    if number < 1 or number > 100_000:
        raise ValueError('The page number starts at 1.')
    quote = re.sub(r'\s+', ' ', quote or '').strip() if isinstance(quote, str) else ''
    if not quote:
        raise ValueError('Type the line as the page prints it.')
    if len(quote) > QUOTE_LIMIT:
        raise ValueError(f'Cite a line or a short passage (up to {QUOTE_LIMIT} characters), not a whole page.')
    with library.locked(root, relative):
        path = library.safe_path(root, relative)
        source = path.read_text(encoding='utf-8-sig')
        try:
            parsed = parse_document(source)
        except DocumentError as error:
            raise ValueError(f'The document does not read: {error}') from error
        state = library.native_state(root, relative, parsed)
        if state is None:
            raise ValueError('Only a document made from a stored file is cited from it.')
        if state.get('missing'):
            raise ValueError(f"The stored file {state['file']} is missing.")
        if not state['matches']:
            raise ValueError('The stored file has changed since the document was made; import it again before citing from it.')
        adapter = registry.find(state['file']) or registry.RECORD
        checked = adapter.verify({'kind': kind, 'text': quote}, Raw(state['file'], (Path(root).resolve() / state['path']).read_bytes()))
        if checked is False:
            raise ValueError(f'That line does not occur in {state["file"]}: check the spelling, or cite a shorter piece.')
        close = parse_document(source)['spans'].get('document_close')   # the parser's place, however the file is indented (R2-P42)
        if close is None:
            raise ValueError('The document has no document section to add to.')
        line_start = source.rfind('\n', 0, close) + 1
        indent = source[line_start:close] if not source[line_start:close].strip() else '  '
        line = f'{indent}  {kind} {mt(quote)} at page {number};\n'
        changed = source[:line_start] + line + source[line_start:] if not source[line_start:close].strip() else source[:close] + '\n' + line + source[close:]
        return library.write_source(root, relative, changed, expected_hash=expected_hash) | {'machine_checked': checked is True}
