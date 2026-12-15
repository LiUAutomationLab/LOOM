"""A PDF with text in it, read by program: no model, nothing guessed about what a sentence means.

Used by the Documents trial (documents/trial.py). It is not registered, so an import into a project still stores a PDF as a record until this reader has been tried on enough files.

  text       lines in the order the file has them, joined to paragraphs; a numbered bold or larger line is a section; `1.` starts a list item
  tables     ruled tables only, with merged cells and headings over several rows; a caption above gives the title
  figures    a caption gives a figure, and the short words inside the drawing one line of text; the picture itself is not carried over
  repeated   what every page prints (header, footer, margin) is kept once, in the section "Printed on every page"
  raised     a small raised mark is kept apart from its number: 47 with the note 3) is `47 ³⁾`, never 473)

PyMuPDF (optional, see requirements.txt) reads the file. A page that is only a picture has no text, and is said so.
"""
from __future__ import annotations

import re
from collections import Counter

from mtstudio.documents.adapters.base import Adapter, Outline, Raw, normalise
from mtstudio.documents.adapters.structured import _nest, merged_rows
from mtstudio.documents.adapters.tabular import describe_file, guess_note, table_block

MAX_PAGES = 60
RAISED = str.maketrans('0123456789()+-', '⁰¹²³⁴⁵⁶⁷⁸⁹⁽⁾⁺⁻')
NUMBERED = re.compile(r'^(\d{1,2}(?:\.\d{1,2}){0,4})\.?\s+[^\W\d_]')
ITEM = re.compile(r'^(?:\d{1,2}[.)]|[a-z]\)|[•–\-])\s+\S')
CAPTION = re.compile(r'^(table|tabell|figure|figur|fig\.?|tabelle|abbildung)\s+[A-Z]?\d+', re.I)
REPEATED = 'Printed on every page'


def _open(raw: Raw):
    try:
        import pymupdf
    except ImportError as error:
        raise ValueError('Reading a PDF needs PyMuPDF, which is not installed: pip install pymupdf (or run setup again).') from error
    try:
        document = pymupdf.open(stream=raw.data, filetype='pdf')
    except RuntimeError as error:
        raise ValueError(f'The PDF is damaged ({error}).') from error
    if document.needs_pass:
        raise ValueError('The PDF is locked with a password.')
    return document


def _line(line: dict) -> dict | None:
    """One printed line: its words, where it is, its size and whether all of it is bold. A raised mark is written raised, with a space before it."""
    spans = [span for span in line['spans'] if span['text'].strip()]
    if not spans:
        return None
    size = max(span['size'] for span in spans)
    text = ''
    for span in line['spans']:
        raised = span['text'].strip() and text.strip() and (span['flags'] & 1 or span['size'] < size * 0.8 and span['bbox'][3] < line['bbox'][3] - size * 0.15)
        text = f"{text.rstrip()} {span['text'].strip().translate(RAISED)} " if raised else text + span['text']
    words = ' '.join(text.split())
    return {'text': words, 'box': [round(value, 1) for value in line['bbox']], 'size': size, 'bold': all(span['flags'] & 16 for span in spans if len(span['text'].strip()) > 1 or len(spans) == 1),
            'level': line['dir'][0] > 0.99}


def _inside(box, area, slack: float = 1.0) -> bool:
    x, y = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    return area[0] - slack <= x <= area[2] + slack and area[1] - slack <= y <= area[3] + slack


def _grid(table, lines: list) -> list[list[str]]:
    """The rows of a ruled table. A place the reader reports as empty belongs to the merged cell that covers it."""
    rows = [[cell and list(cell) for cell in row.cells] for row in table.rows]
    words = lambda box: ' '.join(line['text'] for line in lines if _inside(line['box'], box, 0.5))
    width = max(len(row) for row in rows)
    edges = []
    for column in range(width):
        full = [row[column] for row in rows if column < len(row) and row[column]]
        edges.append(min(full, key=lambda box: box[2] - box[0]) if full else None)
    out = []
    for at, row in enumerate(rows):
        line, column = [], 0
        while column < len(row):
            box = row[column]
            if box:
                span = 1
                while column + span < len(row) and not row[column + span] and edges[column + span] and (edges[column + span][0] + edges[column + span][2]) / 2 < box[2]:
                    span += 1
                line.append((words(box), span, False))
                column += span
            else:
                line.append(('', 1, at > 0))
                column += 1
        out.append(line)
    return merged_rows(out)


class PdfAdapter(Adapter):
    id = 'pdf'
    label = 'PDF'
    accepts = ('.pdf',)
    profile = 'narr'
    genre = 'description'
    description = 'The text of a PDF with its pages: sections, paragraphs, ruled tables and captions. Pictures are not carried over.'
    pipeline = 'pdf-text'

    def pages(self, raw: Raw) -> list[dict]:
        """[{number, width, height, lines, tables, drawn, pictures}]; a line carries `repeated` when most pages print it."""
        if '_pages' in raw.__dict__:   # reading the tables of a page is slow, and one trial asks for the pages several times
            return raw.__dict__['_pages']
        document = _open(raw)
        if document.page_count > MAX_PAGES:
            raise ValueError(f'The PDF has {document.page_count} pages; the trial reads up to {MAX_PAGES}.')
        pages = []
        for page in document:
            lines = []
            for number, block in enumerate(page.get_text('dict')['blocks']):
                for line in block.get('lines', []):
                    found = _line(line)
                    if found:
                        lines.append({**found, 'block': number})
            tables = [table for table in page.find_tables().tables if len(table.rows) > 1]
            drawn = [list(area) for area in page.cluster_drawings() if area.height > 40 and area.width > 40 and not any(_inside(area, table.bbox) or _inside(table.bbox, area) for table in tables)]
            pages.append({'number': page.number + 1, 'width': page.rect.width, 'height': page.rect.height, 'lines': lines, 'drawn': drawn, 'pictures': len(page.get_images()),
                          'tables': [{'box': list(table.bbox), 'rows': _grid(table, lines)} for table in tables]})
        key = lambda line: (re.sub(r'\d+', '#', line['text']), round(line['box'][1] / 4), line['level'])
        seen = Counter(key(line) for page in pages for line in {key(line): line for line in page['lines']}.values())
        often = max(2, round(len(pages) * 0.6))
        for page in pages:
            edge = page['height'] * 0.12
            for line in page['lines']:
                line['repeated'] = not line['level'] or seen[key(line)] >= often and (line['box'][1] < edge or line['box'][3] > page['height'] - edge)
        raw.__dict__['_pages'] = pages
        return pages

    def describe(self, raw: Raw, pages: list | None = None) -> dict:
        container = describe_file(self, raw)
        first = [line for page in (pages or self.pages(raw))[:1] for line in page['lines'] if not line['repeated']]
        if first:
            largest = max(first, key=lambda line: line['size'])
            body = Counter(round(line['size'], 1) for line in first).most_common(1)[0][0]
            if largest['size'] > body * 1.25:
                container['title'] = ' '.join(line['text'] for line in first if line['block'] == largest['block'] and abs(line['size'] - largest['size']) < 0.2)[:160]
        return container

    def translate(self, raw: Raw) -> Outline:
        pages = self.pages(raw)
        container = self.describe(raw, pages)
        notes, skipped, blocks = guess_note(container), {}, []
        stack = [(0, blocks)]
        sizes = Counter()
        for page in pages:
            for line in page['lines']:
                if not line['repeated']:
                    sizes[round(line['size'], 1)] += len(line['text'])
        body = sizes.most_common(1)[0][0] if sizes else 10
        printed: list[str] = []
        for page in pages:
            here = {'page': page['number']}
            free = []
            for line in page['lines']:
                if line['repeated']:
                    if re.sub(r'\d+', '#', line['text']) not in {re.sub(r'\d+', '#', text) for text in printed}:
                        printed.append(line['text'])
                else:
                    free.append(line)
            if not free and not page['tables']:
                notes.append(f"Page {page['number']} has no text in it{': it is a picture' if page['pictures'] else ''}.")
                skipped['pages without text'] = skipped.get('pages without text', 0) + 1
            self._page(page, free, here, stack, body, skipped)
            figures = len(page['drawn']) + page['pictures']
            if figures:
                skipped['pictures and drawings'] = skipped.get('pictures and drawings', 0) + figures
        if printed:
            blocks.append({'kind': 'section', 'title': REPEATED, 'locator': {'page': 1}, 'children': [{'kind': 'paragraph', 'text': text, 'confidence': 0.9, 'locator': {'page': 1}} for text in printed]})
        return Outline(container=container, blocks=blocks, skipped=skipped, notes=notes)

    def _page(self, page: dict, lines: list, here: dict, stack: list, body: float, skipped: dict) -> None:
        done, caption, labels = set(), [], {}
        paragraph: list[str] = []
        last = None

        def close():
            if paragraph:
                stack[-1][1].append({'kind': 'paragraph', 'text': ' '.join(paragraph), 'confidence': 0.85, 'locator': dict(here)})
                paragraph.clear()

        for line in lines:
            table = next((index for index, table in enumerate(page['tables']) if _inside(line['box'], table['box'])), None)
            if table is not None:
                close()
                if table not in done:
                    done.add(table)
                    title = ' / '.join(caption) or f"Table on page {page['number']}"
                    caption = []
                    block = table_block(title, list(enumerate(page['tables'][table]['rows'], 1)), lambda number: dict(here), skipped)
                    if block:
                        stack[-1][1].append(block)
                continue
            follows = last is not None and last['block'] == line['block']   # the next line of a paragraph, whatever it looks like
            area = next((index for index, area in enumerate(page['drawn']) if _inside(line['box'], area, 30)), None)
            if area is not None and not follows and len(line['text']) < 25 and not CAPTION.match(line['text']):
                if area not in labels:
                    close()
                    labels[area] = {'kind': 'paragraph', 'text': 'In the figure: ' + line['text'], 'confidence': 0.7, 'locator': dict(here)}
                    stack[-1][1].append(labels[area])
                else:
                    labels[area]['text'] += '; ' + line['text']
                last = None
                continue
            if CAPTION.match(line['text']) and len(line['text']) < 120 and (line['bold'] or not follows):
                close()
                below = any(0 <= table['box'][1] - line['box'][3] < 40 for table in page['tables'])
                if below:
                    caption.append(line['text'])
                else:
                    before = stack[-1][1][-1] if stack[-1][1] else None
                    if before and before['kind'] == 'figure' and before['_block'] >= line['block'] - 1 and before['locator'] == here:   # the same caption in a second language
                        before['title'] += ' / ' + line['text']
                    elif CAPTION.match(line['text']).group(1).lower().startswith(('tab',)):
                        paragraph.append(line['text'])
                        close()
                    else:
                        stack[-1][1].append({'kind': 'figure', 'title': line['text'], 'source': f"page {page['number']} of the original", 'locator': dict(here), '_block': line['block']})
                last = None
                continue
            numbered = NUMBERED.match(line['text'])
            if len(line['text']) < 120 and (numbered and (line['bold'] or line['size'] > body * 1.1) or not numbered and line['size'] > body * 1.12 and line['bold']):
                close()
                _nest(stack, numbered.group(1).count('.') + 1 if numbered else 1, line['text'], dict(here))
                last = None
                continue
            same_row = last and abs(last['box'][1] - line['box'][1]) < 3 and line['box'][0] > last['box'][2]
            joins = last and last['block'] == line['block'] and (same_row or line['box'][1] > last['box'][1]) and not (ITEM.match(line['text']) and not same_row)
            if joins and not same_row and (last.get('cells') or last['bold'] != line['bold']):   # a list in columns: every printed row is its own line
                joins = False
            if not joins:
                close()
            paragraph.append(line['text'])
            last = {**line, 'cells': bool(same_row) or bool(joins and not same_row and last.get('cells'))}
        close()

    def haystack(self, raw: Raw) -> str:
        return normalise(' '.join(line['text'] for page in self.pages(raw) for line in page['lines']))

    def verify(self, unit: dict, raw: Raw) -> bool | None:
        """As for any file, but the words are read once for the whole document."""
        hay = raw.__dict__.setdefault('_words', None) or self.haystack(raw)
        raw.__dict__['_words'] = hay
        wanted = normalise(unit.get('statement') or unit.get('text') or '')
        return wanted in hay if wanted and unit.get('kind') != 'table' else None
