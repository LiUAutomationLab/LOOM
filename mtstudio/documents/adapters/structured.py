"""Word documents, web pages and ReqIF: formats that already carry structure (docs/architecture/MT_DOCUMENTS.md §14, phase 3).

  DOCX   headings (styles Heading 1..9 or Title) become sections; paragraphs and tables are read in order. Comments, tracked changes (the final text is read),
         headers and footers, text boxes and images are not read and are counted in `skipped`. A paragraph says where it came from (`paragraph 12`).
  HTML   headings, paragraphs, list items and tables of a saved page; script, style and navigation are dropped. `title` becomes the document title.
  REQIF  the requirements interchange format of RM tools (DOORS, Polarion, Jama ...): a specification's hierarchy becomes sections, an object with text a
         paragraph that carries the tool's own identifier. Relations between objects, attachments and attribute types other than text are not read.

All three are read with the standard library, XML that declares entities is refused, and nothing in them is run. Sentences that say shall, must or should
are proposed as requirements afterwards, exactly as for any other document.
"""
from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path

from mtstudio.documents.adapters.base import Adapter, Outline, Raw, normalise
from mtstudio.documents.adapters.markdown import guess_id
from mtstudio.documents.adapters.tabular import describe_file, guess_note, read_zip, readable, safe_xml, table_block

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
HEADING = re.compile(r'^(?:heading|rubrik|überschrift)\s*([1-9])$|^title$', re.I)


def _spans(cell) -> tuple[int, bool]:
    """(columns the cell is wide, True when it continues the cell above)."""
    wide, down = cell.find(f'{W}tcPr/{W}gridSpan'), cell.find(f'{W}tcPr/{W}vMerge')
    width = wide.get(f'{W}val', '1') if wide is not None else '1'
    return min(int(width), 63) if width.isdigit() and int(width) else 1, down is not None and down.get(f'{W}val', 'continue') == 'continue'


def merged_rows(table: list) -> list[list[str]]:
    """Rows of plain cells from rows of (text, width, continues above). A merged cell's text stands in every place it covers, so no value slides under another heading, and headings
    written over two rows become one: "Torque" over "After 24 h" is "Torque: After 24 h"."""
    rows, heading = [], 1
    for number, cells in enumerate(table):
        row, continued = [], False
        for text, width, above in cells:
            for _ in range(width):
                upper = rows[-1][len(row)] if above and rows and len(row) < len(rows[-1]) else ''
                continued = continued or bool(upper)
                row.append(upper or text)
        rows.append(row)
        if number == heading and continued:   # a heading that reaches down into this row makes it a heading row too
            heading += 1
    for row in rows[1:heading]:
        rows[0] = [top if top == cell or not cell else f'{top}: {cell}' if top else cell for top, cell in zip(rows[0], row + [''] * len(rows[0]))]
    return rows[:1] + rows[heading:]


def _nest(stack: list, level: int, title: str, locator: dict) -> None:
    while len(stack) > 1 and stack[-1][0] >= level:
        stack.pop()
    section = {'kind': 'section', 'title': title, 'children': [], 'locator': locator}
    stack[-1][1].append(section)
    stack.append((level, section['children']))


class DocxAdapter(Adapter):
    id = 'docx'
    label = 'Word document'
    accepts = ('.docx',)
    profile = 'narr'
    genre = 'description'
    description = 'Headings become sections; paragraphs and tables are read in order. Comments, tracked deletions, headers, footers and images are not read.'
    pipeline = 'docx'

    @readable
    def describe(self, raw: Raw) -> dict:
        container = describe_file(self, raw)
        archive = read_zip(raw)
        if 'docProps/core.xml' in archive.namelist():
            for node in safe_xml(archive.read('docProps/core.xml')):
                tag = node.tag.rsplit('}', 1)[-1]
                if tag == 'title' and (node.text or '').strip():
                    container['title'] = node.text.strip()
                elif tag == 'created' and node.text:
                    container['date'] = node.text[:10]
        return container

    @readable
    def paragraphs(self, raw: Raw):
        """(kind, text or rows, style, ordinal): paragraphs and tables of the body in order."""
        archive = read_zip(raw)
        if 'word/document.xml' not in archive.namelist():
            raise ValueError('This zip file is not a Word document (no word/document.xml).')
        body = safe_xml(archive.read('word/document.xml')).find(f'{W}body')
        if body is None:
            return [], {}
        skipped, rows, ordinal = {}, [], 0

        def text_of(node) -> str:
            parts = []
            for item in node.iter():
                if item.tag == f'{W}t' and item.text:
                    parts.append(item.text)
                elif item.tag in {f'{W}tab', f'{W}br'}:
                    parts.append(' ')
            return ''.join(parts).strip()

        for child in body:
            if child.tag == f'{W}p':
                ordinal += 1
                style = child.find(f'{W}pPr/{W}pStyle')
                rows.append(('paragraph', text_of(child), (style.get(f'{W}val') if style is not None else '') or '', ordinal))
            elif child.tag == f'{W}tbl':
                ordinal += 1
                table = merged_rows([[(' '.join(text_of(paragraph) for paragraph in cell.iter(f'{W}p')).strip(), *_spans(cell)) for cell in row.iter(f'{W}tc')] for row in child.iter(f'{W}tr')])
                rows.append(('table', table, '', ordinal))
        for name in read_zip(raw).namelist():
            if name.startswith(('word/media/', 'word/embeddings/')):
                skipped['images and embedded objects'] = skipped.get('images and embedded objects', 0) + 1
        if b'<w:ins ' in archive.read('word/document.xml') or b'<w:del ' in archive.read('word/document.xml'):
            skipped['tracked changes (the text as accepted is read)'] = 1
        return rows, skipped

    def translate(self, raw: Raw) -> Outline:
        container = self.describe(raw)
        notes = guess_note(container)
        rows, skipped = self.paragraphs(raw)
        blocks: list = []
        stack = [(0, blocks)]
        for kind, content, style, ordinal in rows:
            locator = {'paragraph': ordinal}
            if kind == 'table':
                block = table_block(f'Table {ordinal}', [(index, row) for index, row in enumerate(content, 1)], lambda number: dict(locator), skipped)
                if block:
                    stack[-1][1].append(block)
            elif content:
                heading = HEADING.match(style.replace(' ', '')) or HEADING.match(style)
                if heading:
                    _nest(stack, int(heading.group(1) or 0), content, locator)   # a Title is the outermost section (level 0)
                else:
                    stack[-1][1].append({'kind': 'paragraph', 'text': content, 'confidence': 0.9, 'locator': locator})
        return Outline(container=container, blocks=blocks, skipped=skipped, notes=notes)

    def haystack(self, raw: Raw) -> str:
        rows, _ = self.paragraphs(raw)
        return normalise(' '.join(content if kind == 'paragraph' else ' '.join(cell for row in content for cell in row) for kind, content, _, _ in rows))


class _Page(HTMLParser):
    """Visible blocks of an HTML page, in order: headings, paragraphs, list items, tables."""
    SKIP = {'script', 'style', 'nav', 'header', 'footer', 'noscript', 'svg', 'head'}
    BLOCKS = {'p', 'li', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'dt', 'dd', 'blockquote', 'pre'}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.items: list = []          # ('heading', level, text, line) | ('paragraph', text, line) | ('table', rows, line)
        self.title, self.skip, self.buffer, self.kind, self.line = '', 0, [], None, 0
        self.in_title, self.table, self.row, self.cell, self.table_line = False, None, None, None, 0
        self.visible: list[str] = []

    def flush(self):
        text = ' '.join(''.join(self.buffer).split())
        if text and self.kind:
            self.items.append(('heading', int(self.kind[1]), text, self.line) if self.kind[0] == 'h' and len(self.kind) == 2 else ('paragraph', text, self.line))
        self.buffer, self.kind = [], None

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP and tag != 'head':
            self.skip += 1
        if tag == 'title':
            self.in_title = True
        elif tag == 'table' and not self.skip:
            self.flush()
            self.table, self.table_line = [], self.getpos()[0]
        elif tag == 'tr' and self.table is not None:
            self.row = []
        elif tag in {'td', 'th'} and self.row is not None:
            self.cell = []
        elif tag in self.BLOCKS and not self.skip and self.table is None:
            self.flush()
            self.kind, self.line = tag, self.getpos()[0]

    def handle_endtag(self, tag):
        if tag in self.SKIP and tag != 'head' and self.skip:
            self.skip -= 1
        if tag == 'title':
            self.in_title = False
        elif tag in {'td', 'th'} and self.cell is not None and self.row is not None:
            self.row.append(' '.join(''.join(self.cell).split()))
            self.cell = None
        elif tag == 'tr' and self.row is not None and self.table is not None:
            self.table.append(self.row)
            self.row = None
        elif tag == 'table' and self.table is not None:
            self.items.append(('table', self.table, self.table_line))
            self.table = None
        elif tag in self.BLOCKS and self.table is None:
            self.flush()

    def handle_data(self, data):
        if self.in_title:
            self.title += data
        elif not self.skip:
            if data.strip():
                self.visible.append(data)
            if self.cell is not None:
                self.cell.append(data)
            elif self.kind:
                self.buffer.append(data)

    def close(self):
        super().close()
        self.flush()


class HtmlAdapter(Adapter):
    id = 'html'
    label = 'Web page (HTML)'
    accepts = ('.html', '.htm')
    profile = 'narr'
    genre = 'description'
    description = 'Headings, paragraphs, list items and tables of a saved page; script, style and navigation are dropped.'
    pipeline = 'html'

    def describe(self, raw: Raw) -> dict:
        container = describe_file(self, raw)
        page = self.page(raw)
        if page.title.strip():
            container['title'] = ' '.join(page.title.split())[:160]
        return container

    def page(self, raw: Raw) -> _Page:
        page = _Page()
        page.feed(raw.text())
        page.close()
        return page

    def translate(self, raw: Raw) -> Outline:
        container = self.describe(raw)
        notes = guess_note(container)
        page, skipped = self.page(raw), {}
        blocks: list = []
        stack = [(0, blocks)]
        heading, tables = '', 0
        for item in page.items:
            if item[0] == 'heading':
                _nest(stack, item[1], item[2], {'line': item[3]})
                heading = str(item[2])
            elif item[0] == 'paragraph':
                stack[-1][1].append({'kind': 'paragraph', 'text': item[1], 'confidence': 0.9, 'locator': {'line': item[2]}})
            else:
                tables += 1   # named after the heading above it, as a reader would (R2-F35); the line stays in the locator
                block = table_block(heading or f'Table {tables}', [(index, row) for index, row in enumerate(item[1], 1)], lambda number, line=item[2]: {'line': line}, skipped)
                if block:
                    stack[-1][1].append(block)
        return Outline(container=container, blocks=blocks, skipped=skipped, notes=notes)

    def haystack(self, raw: Raw) -> str:
        return normalise(' '.join(self.page(raw).visible))


def _local(tag: str) -> str:
    return tag.rsplit('}', 1)[-1]


class ReqifAdapter(Adapter):
    id = 'reqif'
    label = 'ReqIF'
    accepts = ('.reqif',)
    profile = 'norm'
    genre = 'specification'
    description = 'A requirements export: the hierarchy becomes sections and each object with text a paragraph carrying the tool\'s own identifier. Relations and attachments are not read.'
    pipeline = 'reqif'

    @readable
    def parse(self, raw: Raw) -> tuple[dict, list, dict]:
        """(header, hierarchy [(depth, id, title, text)], counts of what was not read)."""
        root = safe_xml(raw.data)
        if _local(root.tag) != 'REQ-IF':
            raise ValueError('This XML file is not ReqIF (its root is not REQ-IF).')
        definitions = {node.get('IDENTIFIER'): node.get('LONG-NAME') or '' for node in root.iter() if _local(node.tag).startswith('ATTRIBUTE-DEFINITION')}
        objects = {}
        for node in root.iter():
            if _local(node.tag) != 'SPEC-OBJECT':
                continue
            fields = {}
            for value in node.iter():
                tag = _local(value.tag)
                if not tag.startswith('ATTRIBUTE-VALUE'):
                    continue
                reference = next((child for child in value.iter() if _local(child.tag).startswith('ATTRIBUTE-DEFINITION-') and _local(child.tag).endswith('-REF')), None)
                name = definitions.get(reference.text.strip(), '') if reference is not None and reference.text else ''
                text = value.get('THE-VALUE') or ' '.join(' '.join(''.join(piece.itertext()).split()) for piece in value if _local(piece.tag) == 'THE-VALUE')
                if text.strip():
                    fields[name or tag] = ' '.join(text.split())
            objects[node.get('IDENTIFIER')] = {'id': fields.get('ReqIF.ForeignID') or node.get('LONG-NAME') or node.get('IDENTIFIER'), 'fields': fields}
        order, counts = [], {}

        def walk(node, depth):
            for child in node:
                if _local(child.tag) != 'SPEC-HIERARCHY':
                    if _local(child.tag) == 'CHILDREN':
                        walk(child, depth)
                    continue
                reference = next((item for item in child.iter() if _local(item.tag) == 'SPEC-OBJECT-REF'), None)
                found = objects.get(reference.text.strip()) if reference is not None and reference.text else None
                children = next((item for item in child if _local(item.tag) == 'CHILDREN'), None)
                if found:
                    fields = found['fields']
                    heading = fields.get('ReqIF.ChapterName') or fields.get('ReqIF.Name')
                    text = fields.get('ReqIF.Text') or next((value for name, value in fields.items() if name not in {'ReqIF.ForeignID', 'ReqIF.ChapterName', 'ReqIF.Name'}), '')
                    order.append((depth, found['id'], heading or '', '' if heading else text))
                    if heading and fields.get('ReqIF.Text'):
                        order.append((depth + 1, found['id'], '', fields['ReqIF.Text']))
                if children is not None:
                    walk(children, depth + 1)

        for node in root.iter():
            if _local(node.tag) == 'SPECIFICATION':
                title = node.get('LONG-NAME') or node.get('IDENTIFIER') or ''
                order.append((0, node.get('IDENTIFIER'), title, ''))
                for child in node:
                    if _local(child.tag) == 'CHILDREN':
                        walk(child, 1)
        counts['relations'] = sum(1 for node in root.iter() if _local(node.tag) == 'SPEC-RELATION')
        header = next((node for node in root.iter() if _local(node.tag) == 'REQ-IF-HEADER'), None)
        facts = {_local(child.tag): (child.text or '').strip() for child in header} if header is not None else {}
        return facts, order, {key: value for key, value in counts.items() if value}

    def describe(self, raw: Raw) -> dict:
        container = describe_file(self, raw)
        facts, _, _ = self.parse(raw)
        container['title'] = facts.get('TITLE') or container['title']
        container['date'] = (facts.get('CREATION-TIME') or '')[:10]
        if facts.get('SOURCE-TOOL-ID'):
            container['issuer'] = facts['SOURCE-TOOL-ID'][:60]
        return container

    def translate(self, raw: Raw) -> Outline:
        container = self.describe(raw)
        notes = guess_note(container)
        facts, order, skipped = self.parse(raw)
        blocks: list = []
        stack = [(0, blocks)]
        for position, (depth, identifier, title, text) in enumerate(order, 1):
            locator = {'paragraph': position}
            if title:
                _nest(stack, depth + 1, title, locator)
            elif text:
                stack[-1][1].append({'kind': 'paragraph', 'text': text, 'confidence': 0.9, 'locator': locator, 'native_id': identifier})
        return Outline(container=container, blocks=blocks, skipped={f'{key} (not read)': value for key, value in skipped.items()}, notes=notes,
                       source={'key': facts.get('IDENTIFIER', '')[:80], 'system': facts.get('SOURCE-TOOL-ID', '')[:60]} if facts else {})

    def haystack(self, raw: Raw) -> str:
        _, order, _ = self.parse(raw)
        return normalise(' '.join(f'{title} {text}' for _, _, title, text in order))
