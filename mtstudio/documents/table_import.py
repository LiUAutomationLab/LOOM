"""Read a table from HTML, markdown or CSV into the short form, with every row marked for review (docs/architecture/MT_DOCUMENT_GRAMMAR.md, Tables).

This is the inverse of the drawing: `tableLayout.js` turns axes and a view into merged headings and spanning labels; this reads merged headings (`colspan`, `rowspan`) and carried labels back
into axes. The reading is mechanical, from the grid alone:

  1. the header rows are the `<th>` or `<thead>` rows, or the leading rows with no number in them;
  2. the key columns are the leading columns of plain text; a blank label under a label above it is carried down;
  3. the value columns are the rest. With one header row each is an output. With more, a top label whose columns all repeat the same lower labels is an output and the lower labels are the
     members of an axis across (its name is not printed, so it is asked for); otherwise each column keeps its whole path as its name, which loses nothing;
  4. the table is unpivoted, one row for each key and across member, and the compact form is proposed from that (`compact.propose`), so `*` lines, grids and `rest` appear where the grid has them;
  5. footnote markers (a superscript, `*`, or a letter after a number that the table defines under it) become `mark`, their text is taken from the table's footnotes, and a dash or a word that means
     "no value" becomes an `absent` meaning.

Nothing here is believed. Meaning that the grid does not hold (what an unnamed axis is called, what a symbol stands for, what a marker says when the table does not define it) is returned as a
*fact* with the source `importer` and status `proposed`, for a person to confirm; the table says `review extracted`, so every row waits for review. And the result is checked: the proposed short
form is parsed, expanded and compared with the grid it came from, cell by cell, and an import whose round trip does not match is returned unverified with the first difference, not as a table.
"""
from __future__ import annotations

import csv
import io
import json
from pathlib import Path
import re
from html.parser import HTMLParser

from mtstudio.documents import compact, tables

SUP_OPEN, SUP_CLOSE = '', ''
MARKER_CHARS = '*†‡§'
SUPERSCRIPT = 'ᵃᵇᶜᵈᵉᶠᵍʰⁱʲᵏˡᵐⁿᵒᵖʳˢᵗᵘᵛʷˣʸᶻ'
SUPER_TO_PLAIN = dict(zip(SUPERSCRIPT, 'abcdefghijklmnoprstuvwxyz'))


class _Collector(HTMLParser):
    """The tables of an HTML page as rows of cells with their spans (nested tables are not read)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables, self.depth, self.row, self.cell, self.section, self.sup = [], 0, None, None, None, 0
        self.current = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'table':
            self.depth += 1
            if self.depth == 1:
                self.current = {'rows': [], 'caption': '', 'foot': []}
                self.tables.append(self.current)
        elif self.depth != 1 or self.current is None:
            return
        elif tag in ('thead', 'tbody', 'tfoot'):
            self.section = tag
        elif tag == 'tr':
            self.row = []
        elif tag in ('td', 'th') and self.row is not None:
            def span(name):
                try:
                    return max(1, min(int(attrs.get(name) or 1), 50))
                except ValueError:
                    return 1
            self.cell = {'text': '', 'th': tag == 'th' or self.section == 'thead', 'colspan': span('colspan'), 'rowspan': span('rowspan'), 'head': self.section == 'thead'}
        elif tag == 'sup' and self.cell is not None:
            self.sup += 1
            self.cell['text'] += SUP_OPEN
        elif tag == 'br' and self.cell is not None:
            self.cell['text'] += ' '
        elif tag == 'caption':
            self.section = 'caption'

    def handle_endtag(self, tag):
        if tag == 'table':
            self.depth -= 1
            if self.depth == 0:
                self.current, self.section = None, None
        elif self.depth != 1 or self.current is None:
            return
        elif tag in ('td', 'th') and self.cell is not None and self.row is not None:
            self.row.append(self.cell)
            self.cell = None
        elif tag == 'sup' and self.cell is not None and self.sup:
            self.sup -= 1
            self.cell['text'] += SUP_CLOSE
        elif tag == 'tr' and self.row is not None:
            if self.section == 'tfoot':
                self.current['foot'].append(' '.join(cell['text'] for cell in self.row).strip())
            elif self.row:
                self.current['rows'].append(self.row)
            self.row = None
        elif tag == 'caption':
            self.section = None

    def handle_data(self, data):
        if self.current is None or self.depth != 1:
            return
        if self.cell is not None:
            self.cell['text'] += data
        elif self.section == 'caption':
            self.current['caption'] += data


def _clean(text: str) -> str:
    return re.sub(r'\s+', ' ', (text or '').replace('\xa0', ' ')).strip()


def _grid(rows: list[list[dict]]) -> list[list[dict]]:
    """The cells of a table placed on a rectangle, a spanning cell repeated in every place it covers (and remembering where it began)."""
    placed: dict = {}
    width = 0
    for r, row in enumerate(rows):
        c = 0
        for cell in row:
            while (r, c) in placed:
                c += 1
            for dr in range(cell['rowspan']):
                for dc in range(cell['colspan']):
                    placed[(r + dr, c + dc)] = {**cell, 'origin': (r, c)}
            c += cell['colspan']
        width = max(width, c)
    height = max((r for r, _ in placed), default=-1) + 1
    return [[placed.get((r, c), {'text': '', 'th': False, 'head': False, 'origin': (r, c), 'colspan': 1, 'rowspan': 1}) for c in range(width)] for r in range(height)]


def _markdown_rows(text: str) -> list[list[dict]]:
    rows = []
    for line in text.strip().split('\n'):
        line = line.strip()
        if not line.startswith('|') and '|' not in line:
            continue
        cells = [part.strip() for part in line.strip('|').split('|')]
        if all(re.fullmatch(r':?-{2,}:?', c) for c in cells if c):
            continue
        rows.append([{'text': c, 'th': False, 'colspan': 1, 'rowspan': 1, 'head': False} for c in cells])
    return rows


def _csv_rows(text: str) -> list[list[dict]]:
    sample = text[:4000]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=',;\t')
    except csv.Error:
        dialect = csv.excel
    return [[{'text': c, 'th': False, 'colspan': 1, 'rowspan': 1, 'head': False} for c in row] for row in csv.reader(io.StringIO(text), dialect) if any(c.strip() for c in row)]


def _read(text: str, fmt: str, which: int) -> tuple[list[list[dict]], str, list[str]]:
    fmt = fmt if fmt != 'auto' else ('html' if re.search(r'<table\b', text, re.I) else 'markdown' if re.search(r'^\s*\|.*\|\s*$', text, re.M) and re.search(r'\|\s*:?-{2,}', text) else 'csv')
    if fmt == 'html':
        collector = _Collector()
        collector.feed(text)
        if not collector.tables:
            raise ValueError('There is no <table> in this HTML.')
        if not 0 <= which < len(collector.tables):
            raise ValueError(f'The page has {len(collector.tables)} tables; which is 0 to {len(collector.tables) - 1}.')
        found = collector.tables[which]
        return found['rows'], _clean(found['caption']), [_clean(f) for f in found['foot'] if _clean(f)]
    if fmt == 'markdown':
        return _markdown_rows(text), '', []
    if fmt == 'csv':
        return _csv_rows(text), '', []
    raise ValueError('format is auto, html, markdown or csv.')


def _numeric(text: str) -> bool:
    body = _clean(text).replace(SUP_OPEN, '').replace(SUP_CLOSE, '')
    return bool(body) and tables.parse_value(body) is not None


def _heading(text: str) -> str:
    """A heading with its unit written the way MT writes it: `Torque (Nm)` is `Torque [Nm]`; a unit nobody knows stays in the words."""
    text = _clean(text)
    match = re.match(r'^(.*?)\s*\(([^()]+)\)$', text)
    if match and tables.split_heading(f'x [{match.group(2)}]')[1]:
        return f'{match.group(1)} [{match.group(2)}]'
    return text


def _footnotes(foot: list[str], caption: str) -> dict:
    found = {}
    for line in foot + ([caption] if caption else []):
        match = re.match(r'^\(?([a-z' + re.escape(MARKER_CHARS) + r'])\)?[\s.:)]+(.+)$', line)
        if match:
            found[match.group(1)] = match.group(2).strip()
    return found


def _split_marker(text: str, notes: dict) -> tuple[str, list[str]]:
    """(the value, its footnote markers): a superscript, a symbol, or a letter after a number when the table defines that letter."""
    text = _clean(text)
    markers = []
    while True:
        match = re.match(rf'^(.*?)\s*{SUP_OPEN}([^{SUP_CLOSE}]*){SUP_CLOSE}$', text)
        if match:
            markers = [m.strip() for m in re.split(r'[,\s]+', match.group(2)) if m.strip()] + markers
            text = match.group(1)
            continue
        match = re.match(rf'^(.*?\S)\s*([{re.escape(SUPERSCRIPT + MARKER_CHARS)}])$', text) or re.match(r'^(.*?\S)\s*[\(\[]([a-z])[\)\]]$', text)
        if match and (match.group(2) in MARKER_CHARS or match.group(2) in SUPER_TO_PLAIN or match.group(2) in notes):
            markers = [SUPER_TO_PLAIN.get(match.group(2), match.group(2))] + markers
            text = match.group(1)
            continue
        match = re.match(r'^(.*?\d)\s+([a-z])$', text)
        if match and match.group(2) in notes and tables.parse_value(match.group(1)) is not None:
            markers = [match.group(2)] + markers
            text = match.group(1)
            continue
        return text.replace(SUP_OPEN, '').replace(SUP_CLOSE, ''), markers


def _parse_whole(source: str) -> dict:
    """The table unit that a whole `table ... { ... }` statement makes, parsed inside a minimal document."""
    from mtstudio.documents.parser import parse_document
    text = ('MT Probe {\n  descriptor { role Document; id "PROBE"; title "probe"; revision A; status draft; profile norm; genre specification; origin external; }\n'
            '  document { section "1 Probe" {\n' + source + '\n  } }\n}\n')
    return next(unit for unit in parse_document(text)['units'] if unit['kind'] == 'table')


def write_document(root, project: str, name: str, proposal: dict) -> dict:
    """Write a verified proposal as a new draft document of a project: the table, every row waiting for review, and the facts to confirm as a note. Never over an existing file."""
    from mtstudio.documents import library, links
    if not proposal.get('verified'):
        raise ValueError('Only a verified import is written: ' + str(proposal.get('reason', 'it did not round-trip')))
    if not isinstance(project, str) or project not in library._projects(Path(root).resolve()):   # a name such as "../Standards" or a folder that is not a project is refused
        raise ValueError('Choose a project from the User Library.')
    slug = re.sub(r'[^A-Za-z0-9]+', '-', name).strip('-') or 'TABLE'
    index = links.index_for(root, project)
    identifier, n = f'IMPORT-{slug}', 1
    while index.by_id.get(links.id_key(identifier)):
        n += 1
        identifier = f'IMPORT-{slug}-{n}'
    words = ''.join(part[:1].upper() + part[1:] for part in slug.split('-'))
    class_name = words if words[:1].isalpha() else f'Import{words}'     # the file's own name, as every other MT file has (not Import1 for all)
    path = f'{library.USER}/{project}/Documents/{class_name}.mt'
    facts = '; '.join(f"{f['kind']}: {f.get('meaning') or f.get('text') or ''}".replace('"', "'") for f in proposal['facts'])
    source = (f'MT {class_name} {{\n  descriptor {{ role Document; id {_quote(identifier)}; title {_quote(proposal["title"])}; revision A; status draft; profile norm; genre specification; origin external; }}\n'
              f'  about {{ summary {_quote("Imported table, proposed by the importer: every row waits for review. " + (("To confirm: " + facts) if facts else ""))}; }}\n'
              f'  document {{\n    section "1 Imported table" {{\n' + '\n'.join('      ' + line for line in proposal['source'].split('\n')) + '\n    }\n  }\n}\n')
    library.write_source(root, path, source, create=True)
    return {'path': path, 'id': identifier}


def _quote(text: str) -> str:
    return json.dumps(text, ensure_ascii=False)


def propose(text: str, fmt: str = 'auto', title: str | None = None, which: int = 0) -> dict:
    """The table in `text` as the short form of an MT table, or the reason it cannot be read: {'verified', 'source', 'facts', 'notes', 'cells', 'title'} or {'verified': False, 'reason'}."""
    rows, caption, foot = _read(text, fmt, which)
    if len(rows) < 2:
        return {'verified': False, 'reason': 'A table needs a heading row and at least one row of values.'}
    grid = _grid(rows)
    height, width = len(grid), len(grid[0])
    notes_defined = _footnotes(foot, caption)
    # 1. header rows
    heads = 0
    while heads < min(height - 1, 4) and all(c['th'] for c in grid[heads] if _clean(c['text'])) and any(_clean(c['text']) for c in grid[heads]) and any(c['th'] for c in grid[heads]):
        heads += 1
    if heads == 0:
        while heads < min(height - 1, 4) and not any(_numeric(c['text']) for c in grid[heads]):
            heads += 1
    if heads == 0:
        return {'verified': False, 'reason': 'No heading row was found: the first row already holds numbers, and the HTML marks no <th> or <thead>.'}
    body = grid[heads:]
    # 2. key columns
    keys = 0
    while keys < width - 1 and all(not _numeric(row[keys]['text']) for row in body if _clean(row[keys]['text']) or keys == 0) and any(_clean(row[keys]['text']) for row in body):
        keys += 1
    if keys == 0:
        return {'verified': False, 'reason': 'No column of labels was found to the left of the values (every first-column cell reads as a number).'}
    facts, notes = [], []

    def name_of(c: int) -> str:
        labels = [_clean(grid[r][c]['text']) for r in range(heads)]
        return _heading(next((label for label in reversed(labels) if label), '')) or f'Column {c + 1}'

    key_names = [name_of(c) for c in range(keys)]
    # 3. value columns and what runs across
    value_cols = list(range(keys, width))
    paths = {}
    for c in value_cols:
        path = []
        for r in range(heads):
            cell = grid[r][c]
            label = _clean(cell['text'])
            if cell['origin'][0] < r and path and path[-1][0] == cell['origin']:   # a label spanning down: the same cell as the row above
                continue
            path.append((cell['origin'], label))
        paths[c] = [label for _, label in path if label]
    top_groups: list = []   # (label, [columns])
    for c in value_cols:
        origin = grid[0][c]['origin']
        if top_groups and top_groups[-1][2] == origin:
            top_groups[-1][1].append(c)
        else:
            top_groups.append((_clean(grid[0][c]['text']), [c], origin))
    across_names: list[str] = []
    outputs: list[str] = []
    column_of: dict = {}   # value column -> (output index, tuple of across members)
    if heads == 1:
        outputs = [_heading(paths[c][0]) if paths[c] else f'Column {c + 1}' for c in value_cols]
        for index, c in enumerate(value_cols):
            column_of[c] = (index, ())
    else:
        lower = {label: [tuple(_clean(grid[r][c]['text']) for r in range(1, heads)) for c in cols] for label, cols, _ in top_groups}
        shapes = list(lower.values())
        # a column group spanning down (a single heading over a column) has no lower label: that is a plain output
        if all(shape == shapes[0] for shape in shapes) and len(shapes[0]) > 0 and any(any(label for label in member) for member in shapes[0]):
            outputs = [_heading(label) for label, _, _ in top_groups]
            levels = heads - 1
            across_names = [f'Across {i + 1}' if levels > 1 else 'Across' for i in range(levels)]
            for gi, (label, cols, _) in enumerate(top_groups):
                for c in cols:
                    column_of[c] = (gi, tuple(_clean(grid[r][c]['text']) for r in range(1, heads)))
            facts.append({'kind': 'axis_name', 'names': across_names, 'meaning': 'the heading level(s) under ' + ', '.join(outputs) + ' are not named in the table; name them', 'by': 'importer', 'status': 'proposed'})
        else:
            outputs = [_heading(' / '.join(paths[c])) if paths[c] else f'Column {c + 1}' for c in value_cols]
            for index, c in enumerate(value_cols):
                column_of[c] = (index, ())
            notes.append('The headings over the value columns do not repeat the same labels, so each column keeps its whole path as its name.')
    # 5. footnotes, carried labels, cells
    long_rows: dict = {}
    marks_seen: dict = {}
    carried = [None] * keys
    cells_in = 0
    row_order = []
    for row in body:
        labels = []
        for c in range(keys):
            label = _clean(row[c]['text'])
            if not label and carried[c]:
                label = carried[c]
                if not any(f['kind'] == 'carried' and f['column'] == key_names[c] for f in facts):
                    facts.append({'kind': 'carried', 'column': key_names[c], 'value': label, 'meaning': 'a blank label is the label above it', 'by': 'importer', 'status': 'proposed'})
            carried[c] = label
            labels.append(label)
        if not all(labels):
            notes.append('A row with no label was skipped.')
            continue
        for c in value_cols:
            raw = row[c]['text']
            if not _clean(raw):
                continue
            value, markers = _split_marker(raw, notes_defined)
            cells_in += 1
            output, combo = column_of[c]
            key = (tuple(labels), combo)
            if key not in long_rows:
                long_rows[key] = {}
                row_order.append(key)
            long_rows[key][output] = (value, markers)
            for marker in markers:
                marks_seen.setdefault(marker, notes_defined.get(marker))
    if not long_rows:
        return {'verified': False, 'reason': 'No cell of values was found under the headings.'}
    for marker, text_of in marks_seen.items():
        facts.append({'kind': 'footnote', 'marker': marker, 'text': text_of, 'meaning': 'footnote text taken from the table' if text_of else 'the table does not define this marker: say what it means', 'by': 'importer', 'status': 'proposed' if text_of else 'open'})
    # unpivot to a long table of rows and let compact.propose find the short form
    names = key_names + across_names + outputs
    lines = ['columns ' + ', '.join(_quote(n) for n in names) + ';']
    first_use = set()
    for key in row_order:
        labels, combo = key
        cells = [_quote(v) for v in labels] + [_quote(v) for v in combo]
        marks = []
        for index in range(len(outputs)):
            value, markers = long_rows[key].get(index, ('', []))
            cells.append(_quote(value))
            for marker in markers:
                if marker not in marks:
                    marks.append(marker)
        tail = ''
        for marker in marks:
            if marker not in first_use and marks_seen.get(marker):
                first_use.add(marker)
                tail += f' mark {_quote(marker)} {_quote(marks_seen[marker])}'
            else:
                tail += f' mark {_quote(marker)}'
        lines.append('row ' + ', '.join(cells) + tail + ';')
    long_source = '\n'.join(lines)
    try:
        long_table = compact.parse_lines(long_source)
    except Exception as error:   # noqa: BLE001 - whatever the page held, the answer is a reason and not a crash
        return {'verified': False, 'reason': f'The table could not be written as MT: {error}'}
    proposal = compact.propose(long_table)
    if proposal.get('source'):
        signature, _, body_text = proposal['source'].partition('\n')
        inner = body_text
    else:
        key_count = len(key_names) + len(across_names)
        signature = '(' + ', '.join(_quote(n) for n in names[:key_count]) + ') -> ' + ', '.join(_quote(n) for n in outputs)
        inner = '\n'.join(lines[1:])
    absences = sorted({value for key in long_rows for value, _ in long_rows[key].values() if value.strip().casefold() in compact.ABSENCE_WORDS})
    for symbol in absences:
        facts.append({'kind': 'absence', 'symbol': symbol, 'meaning': compact.MEANING.get(symbol.casefold(), 'none'), 'by': 'importer', 'status': 'proposed'})
    heading = title or caption or 'Imported table'
    body_text = '\n'.join('  ' + line for line in inner.split('\n') if line.strip())
    source = f'table T-1 {_quote(heading)} {signature} review extracted {{\n{body_text}\n}}'
    # verify: the short form, parsed and expanded, is the grid it came from
    try:
        again = _parse_whole(source)
    except Exception as error:   # noqa: BLE001
        return {'verified': False, 'reason': f'The proposed short form does not parse: {error}', 'source': source, 'facts': facts}
    expected = {tuple([*labels, *combo, *(long_rows[(labels, combo)].get(i, ('', []))[0] for i in range(len(outputs)))]) for labels, combo in long_rows}
    got = {tuple((c.get('text') or '').strip() for c in row['cells']) for row in again['rows']}
    # the short form states a combination only when the grid had a value there; a row with some outputs empty is padded with empty text in both
    if got != expected:
        return {'verified': False, 'reason': f'The short form does not expand to the grid: first difference {sorted(got ^ expected)[:1]}', 'source': source, 'facts': facts}
    skipped = sum(1 for row in body for c in value_cols if not _clean(row[c]['text']))
    if skipped:
        notes.append(f'{skipped} empty cell(s) in the value columns were not stated.')
    return {'verified': True, 'title': heading, 'source': source, 'signature': signature, 'body': inner, 'facts': facts, 'notes': notes, 'cells': cells_in, 'inputs': key_names + across_names, 'outputs': outputs,
            'lines_before': len(row_order), 'lines_after': proposal.get('lines_after', len(row_order))}
