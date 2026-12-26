"""Markdown and plain text, including the flavour that table and PDF reconstruction tools write.

Read: headings (sections), paragraphs, bulleted and numbered lists, pipe tables, HTML tables, images (figures), the page markers
`<!-- PAGE 3 START -->` that reconstruction tools leave (each unit then says which page it came from), and a YAML-style header
(`id:`, `title:`, `revision:`, `status:`, `date:`). A document id is taken from the header or guessed from the file name
(`STD_3112_manual_final.md` is `STD 3112`), and the outline says when it guessed.

Not read, and counted in `skipped`: column and row spans in HTML tables are kept as empty cells, other HTML tags are dropped.
"""
from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path

from mtstudio.documents.adapters.base import Adapter, Outline, Raw, normalise, split_lines

PAGE = re.compile(r'^\s*<!--\s*PAGE\s+(\d+)\s+(START|END)\s*-->\s*$', re.I)
COMMENT = re.compile(r'^\s*<!--.*?-->\s*$')
HEADING = re.compile(r'^(#{1,6})\s+(.*?)\s*#*\s*$')
RULE = re.compile(r'^\s*(?:-{3,}|\*{3,}|_{3,})\s*$')
BULLET = re.compile(r'^\s*(?:[-*+]|\d+[.)])\s+(.*)$')
IMAGE = re.compile(r'^\s*!\[([^\]]*)\]\(([^)]*)\)\s*$')
FRONT = re.compile(r'\A---\s*\n(.*?)\n---\s*\n', re.S)
CODE = re.compile(r'^([A-Za-z]{2,6})[ _-]?(\d{3,6})(?:[ _-]?(?:appendix|annex|bil|bilaga)[ _-]?([A-Za-z0-9]))?', re.I)


def clean_title(text: str) -> str:
    return normalise(text)


def guess_id(filename: str) -> tuple[str, bool]:
    """(document id, guessed): `STD_3112_Appendix_A_manual_final.md` is `STD 3112 Annex A`; a name with no code is `IMP-<NAME>`."""
    stem = Path(filename).stem
    match = CODE.match(stem)
    if match:
        code = f'{match.group(1).upper()} {match.group(2)}'
        return (f'{code} Annex {match.group(3).upper()}' if match.group(3) else code), True
    return 'IMP-' + (re.sub(r'[^A-Za-z0-9]+', '-', stem).strip('-').upper()[:40] or 'DOCUMENT'), False


class HtmlTable(HTMLParser):
    """The rows of one <table>, as lists of cell text. Spans are not expanded: a colspan adds empty cells, a rowspan is counted."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows, self.row, self.cell, self.spans, self.colspan = [], None, None, 0, 1

    @staticmethod
    def number(value) -> int:
        return int(value) if str(value or '').isdigit() else 1

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == 'tr':
            self.row = []
        elif tag in {'td', 'th'}:
            self.cell = []
            self.colspan = self.number(attributes.get('colspan'))
            if self.number(attributes.get('rowspan')) > 1:
                self.spans += 1
        elif tag == 'br' and self.cell is not None:
            self.cell.append(' ')

    def handle_endtag(self, tag):
        if tag in {'td', 'th'} and self.cell is not None and self.row is not None:
            self.row.append(' '.join(''.join(self.cell).split()))
            self.row += [''] * (self.colspan - 1)
            self.cell = None
        elif tag == 'tr' and self.row is not None:
            self.rows.append(self.row)
            self.row = None

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)


def parse_front(text: str) -> tuple[dict, str, int]:
    """(header fields, the rest of the text, lines removed)."""
    match = FRONT.match(text)
    if not match:
        return {}, text, 0
    fields = {}
    for line in split_lines(match.group(1)):
        key, _, value = line.partition(':')
        if value.strip():
            fields[key.strip().lower()] = value.strip().strip('"\'')
    return fields, text[match.end():], match.group(0).count('\n')


def pipe_cells(line: str) -> list[str]:
    """The cells of a pipe-table line. Only the one pipe at each end is taken off, so an empty first or last cell keeps its place."""
    return [clean_title(cell) for cell in line.removeprefix('|').removesuffix('|').split('|')]


class MarkdownAdapter(Adapter):
    id = 'markdown'
    label = 'Markdown'
    accepts = ('.md', '.markdown')
    profile = 'narr'
    genre = 'description'
    description = 'Headings, paragraphs, lists, pipe and HTML tables, images and page markers. Sentences that say shall, must or should are proposed as requirements.'
    pipeline = 'markdown'

    def describe(self, raw: Raw) -> dict:
        fields, body, _ = parse_front(raw.text())
        title = fields.get('title') or next((clean_title(m.group(2)) for line in split_lines(body) if (m := HEADING.match(line)) and len(m.group(1)) == 1), '')
        guessed_id, guessed = guess_id(raw.name)
        return {'id': fields.get('id') or guessed_id, 'title': title or Path(raw.name).stem, 'revision': fields.get('revision') or 'snapshot', 'status': fields.get('status') or 'as-received',
                'date': fields.get('date') or '', 'profile': self.profile, 'genre': self.genre, 'file': raw.name, 'id_guessed': not fields.get('id') and guessed}

    def haystack(self, raw: Raw) -> str:
        return normalise(re.sub(r'<[^>]+>', ' ', raw.text()))

    def translate(self, raw: Raw) -> Outline:
        container = self.describe(raw)
        _, body, removed = parse_front(raw.text())
        lines = split_lines(body)
        skipped: dict = {}
        notes = [f"The document id {container['id']!r} was guessed from the file name; change it in Write if it is wrong."] if container.pop('id_guessed') else []
        root: list = []
        stack: list[tuple[int, list]] = [(0, root)]   # (heading level, the list of blocks that heading's section fills)
        page, buffer, start, list_block = None, [], 0, None

        def target() -> list:
            return stack[-1][1]

        def place(number: int, **extra) -> dict:
            locator = {'page': page} if page else {}
            locator['line'] = number + removed
            return {**extra, 'locator': locator}

        def flush():
            nonlocal buffer
            if buffer:
                target().append({'kind': 'paragraph', 'text': ' '.join(buffer), 'confidence': 0.9, **place(start)})
                buffer = []

        def end_list():
            nonlocal list_block
            list_block = None

        index = 0
        while index < len(lines):
            line, number = lines[index], index + 1
            stripped = line.strip()
            marker = PAGE.match(line)
            if marker:
                flush(); end_list()
                page = int(marker.group(1)) if marker.group(2).upper() == 'START' else page
            elif COMMENT.match(line) or RULE.match(line):
                flush(); end_list()
            elif HEADING.match(stripped):
                flush(); end_list()
                heading = HEADING.match(stripped)
                level, title = len(heading.group(1)), clean_title(heading.group(2))
                while len(stack) > 1 and stack[-1][0] >= level:
                    stack.pop()
                section = {'kind': 'section', 'title': title, 'children': [], **place(number)}
                target().append(section)
                stack.append((level, section['children']))
            elif stripped.lower().startswith('<table'):
                flush(); end_list()
                chunk = [stripped]
                while '</table>' not in chunk[-1].lower() and index + 1 < len(lines):
                    index += 1
                    chunk.append(lines[index].strip())
                table = HtmlTable()
                table.feed(' '.join(chunk))
                width = max((len(row) for row in table.rows), default=0)
                rows = [row + [''] * (width - len(row)) for row in table.rows if any(cell for cell in row)]
                if rows and width:
                    skipped['table spans'] = skipped.get('table spans', 0) + table.spans
                    target().append({'kind': 'table', 'columns': rows[0], 'rows': [{'cells': row, 'confidence': 0.9, **place(number)} for row in rows[1:]], **place(number)})
            elif stripped.startswith('|') and index + 1 < len(lines) and re.match(r'^\|?\s*:?-{3,}', lines[index + 1].strip()):
                flush(); end_list()
                columns = pipe_cells(stripped)
                rows = []
                first = number
                index += 2
                while index < len(lines) and lines[index].strip().startswith('|'):
                    rows.append({'cells': pipe_cells(lines[index].strip()), 'confidence': 0.9, **place(index + 1)})
                    index += 1
                width = max([len(columns), *(len(row['cells']) for row in rows)])   # a row wider than its heading keeps every cell
                columns += [''] * (width - len(columns))
                for row in rows:
                    row['cells'] += [''] * (width - len(row['cells']))
                target().append({'kind': 'table', 'columns': columns, 'rows': rows, **place(first)})
                continue
            elif IMAGE.match(stripped):
                flush(); end_list()
                image = IMAGE.match(stripped)
                target().append({'kind': 'figure', 'title': clean_title(image.group(1)), 'source': image.group(2), **place(number)})
            elif BULLET.match(line):
                flush()
                if list_block is None:
                    list_block = {'kind': 'list', 'children': []}
                    target().append(list_block)
                list_block['children'].append({'kind': 'item', 'text': clean_title(BULLET.match(line).group(1)), **place(number)})
            elif not stripped:
                flush(); end_list()
            else:
                end_list()
                if not buffer:
                    start = number
                buffer.append(stripped)
            index += 1
        flush()
        return Outline(container=container, blocks=root, skipped={k: v for k, v in skipped.items() if v}, notes=notes)
