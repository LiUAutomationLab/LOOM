"""Tables from spreadsheets and delimited text: CSV, TSV and XLSX (docs/architecture/MT_DOCUMENTS.md §14, phase 3).

A CSV file is one table (the first row is the column headings, so `Torque [Nm]` becomes a typed column). A workbook is one section per sheet, each holding
one table. Cells keep their text exactly as written (a decimal comma stays a comma until the table is typed); a number the workbook stores as a number is written
the way a person would type it. Each row says where it came from (`line 12`, or `sheet "Holes" cell "A12"`), so a value can always be checked against the file.

Not read, and counted in `skipped`: formulas (the cached result is read), merged cells, charts, images, macros and every sheet after the 40th. A workbook is a zip of XML
files; it is read with the standard library only, XML that declares entities is refused, and nothing in it is run.
"""
from __future__ import annotations

import csv
import io
import re
import zipfile
import zlib
from functools import wraps
from pathlib import Path
from xml.etree import ElementTree as ET

from mtstudio.documents.adapters.base import Adapter, Outline, Raw, normalise
from mtstudio.documents.adapters.markdown import guess_id

MAX_ROWS, MAX_SHEETS, MAX_UNPACKED = 2000, 40, 30_000_000
NS = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main', 'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships',
      'rel': 'http://schemas.openxmlformats.org/package/2006/relationships'}
Numbered = list  # [(source row number, [cell text])]


def safe_xml(data: bytes) -> ET.Element:
    """Parse untrusted XML: a document type declaration (where entity tricks live) is refused, and damaged XML is a ValueError."""
    if re.search(rb'<!(?:DOCTYPE|ENTITY)', data[:20000], re.I):
        raise ValueError('The file declares XML entities, which are not read.')
    try:
        return ET.fromstring(data)
    except ET.ParseError as error:
        raise ValueError(f'The file is not well-formed XML ({error}).') from error


DAMAGED = (zipfile.BadZipFile, ET.ParseError, NotImplementedError, KeyError, zlib.error, EOFError, RuntimeError, IndexError, OverflowError)


def readable(method):
    """An adapter method whose failures on a damaged or unusual file (a bad archive, an encrypted or truncated member, a missing part) are one ValueError, which is what an importer reports."""
    @wraps(method)
    def wrapper(*arguments, **options):
        try:
            return method(*arguments, **options)
        except ValueError:
            raise
        except DAMAGED as error:
            raise ValueError(f'The file is damaged or not of the kind its name says ({type(error).__name__}: {error}).') from error
    return wrapper


def read_zip(raw: Raw) -> zipfile.ZipFile:
    try:
        archive = zipfile.ZipFile(io.BytesIO(raw.data))
    except zipfile.BadZipFile as error:
        raise ValueError('This is not a zip-based Office file.') from error
    if sum(info.file_size for info in archive.infolist()) > MAX_UNPACKED:
        raise ValueError('The file unpacks to more than 30 MB; it is not read.')
    return archive


def table_block(title: str, numbered: Numbered, locator, skipped: dict) -> dict | None:
    """A table block from rows (source row number, cells) whose first row is the headings. Empty rows are dropped; rows past the limit are counted."""
    width = max((len(cells) for _, cells in numbered), default=0)
    rows = [(number, cells + [''] * (width - len(cells))) for number, cells in numbered if any(cell.strip() for cell in cells)]
    if len(rows) < 2:
        return None
    if len(rows) - 1 > MAX_ROWS:
        skipped['rows past the 2000th'] = skipped.get('rows past the 2000th', 0) + len(rows) - 1 - MAX_ROWS
        rows = rows[:MAX_ROWS + 1]
    columns = [cell.strip() or f'Column {index}' for index, cell in enumerate(rows[0][1], 1)]
    return {'kind': 'table', 'title': title, 'columns': columns, 'locator': locator(rows[0][0]),
            'rows': [{'cells': [cell.strip() for cell in cells], 'confidence': 0.95, 'locator': locator(number)} for number, cells in rows[1:]]}


def describe_file(adapter: Adapter, raw: Raw) -> dict:
    identifier, guessed = guess_id(raw.name)
    return {'id': identifier, 'title': Path(raw.name).stem.replace('_', ' '), 'revision': 'snapshot', 'status': 'as-received', 'date': '', 'profile': adapter.profile, 'genre': adapter.genre,
            'file': raw.name, 'id_guessed': guessed}


def guess_note(container: dict) -> list[str]:
    return [f"The document id {container['id']!r} was guessed from the file name; change it in Write if it is wrong."] if container.pop('id_guessed') else []


class CsvAdapter(Adapter):
    id = 'csv'
    label = 'CSV and TSV'
    accepts = ('.csv', '.tsv')
    profile = 'list'
    genre = 'record'
    description = 'One table: the first row is the headings. A heading such as "Torque [Nm]" gives the column its unit.'
    pipeline = 'csv'

    def describe(self, raw: Raw) -> dict:
        return describe_file(self, raw)

    def rows(self, raw: Raw) -> Numbered:
        """(the line a record ends on, its cells) for every record."""
        text = raw.text()
        head = text[:4000]
        delimiter = chr(9) if raw.name.lower().endswith('.tsv') else max(',;' + chr(9) + '|', key=head.count)
        try:
            reader = csv.reader(io.StringIO(text), delimiter=delimiter)
            return [(reader.line_num, row) for row in reader]
        except csv.Error as error:
            raise ValueError(f'The file is not valid delimited text: {error}') from error

    def translate(self, raw: Raw) -> Outline:
        container = self.describe(raw)
        notes, skipped = guess_note(container), {}
        block = table_block(container['title'], self.rows(raw), lambda number: {'line': number}, skipped)
        if block is None:
            notes.append('The file has no heading row and data rows, so it holds no table.')
        return Outline(container=container, blocks=[block] if block else [], skipped=skipped, notes=notes, summary=f'Table from {raw.name}.')

    def haystack(self, raw: Raw) -> str:
        return normalise(' '.join(cell for _, row in self.rows(raw) for cell in row))


def _column(reference: str) -> int:
    letters = re.match(r'[A-Z]+', reference or '')
    number = 0
    for char in letters.group(0) if letters else 'A':
        number = number * 26 + ord(char) - 64
    return number - 1


def _number(text: str) -> str:
    """A stored number as a person would type it: no trailing .0, no float noise."""
    try:
        value = float(text)
    except ValueError:
        return text
    return f'{value:.12g}'


class XlsxAdapter(Adapter):
    id = 'xlsx'
    label = 'Excel workbook'
    accepts = ('.xlsx', '.xlsm')
    profile = 'list'
    genre = 'record'
    description = 'One section per sheet, each with one table (first row is the headings). Formulas are read as their last result; nothing is run.'
    pipeline = 'xlsx'

    def describe(self, raw: Raw) -> dict:
        return describe_file(self, raw)

    @readable
    def sheets(self, raw: Raw) -> tuple[list[tuple[str, Numbered]], dict]:
        archive, skipped = read_zip(raw), {}
        names = set(archive.namelist())
        if 'xl/workbook.xml' not in names:
            raise ValueError('This zip file is not an Excel workbook (no xl/workbook.xml).')
        strings: list[str] = []
        if 'xl/sharedStrings.xml' in names:
            for item in safe_xml(archive.read('xl/sharedStrings.xml')).findall('m:si', NS):
                strings.append(''.join(node.text or '' for node in item.iter(f"{{{NS['m']}}}t")))
        relations = ({row.get('Id'): row.get('Target') for row in safe_xml(archive.read('xl/_rels/workbook.xml.rels')).findall('rel:Relationship', NS)}
                     if 'xl/_rels/workbook.xml.rels' in names else {})
        found = []
        listed = safe_xml(archive.read('xl/workbook.xml')).findall('m:sheets/m:sheet', NS)
        if len(listed) > MAX_SHEETS:
            skipped['sheets past the 40th'] = len(listed) - MAX_SHEETS
        formulas = 0
        for sheet in listed[:MAX_SHEETS]:
            target = relations.get(sheet.get(f"{{{NS['r']}}}id"), '')
            path = target.lstrip('/') if target.startswith('/') else f'xl/{target}'
            if path not in names:
                continue
            data = archive.read(path)
            formulas += data.count(b'<f')
            rows: dict[int, dict[int, str]] = {}
            for cell in safe_xml(data).iter(f"{{{NS['m']}}}c"):
                kind, value = cell.get('t'), cell.find('m:v', NS)
                if kind == 's' and value is not None:
                    text = strings[int(value.text)] if value.text and value.text.isdigit() and int(value.text) < len(strings) else ''
                elif kind == 'inlineStr':
                    text = ''.join(node.text or '' for node in cell.iter(f"{{{NS['m']}}}t"))
                elif value is not None and value.text is not None:
                    text = value.text if kind in {'str', 'e', 'b'} else _number(value.text)
                else:
                    continue
                reference = cell.get('r') or ''
                rows.setdefault(int(re.sub(r'\D', '', reference) or 0), {})[_column(reference)] = text
            grid = [(number, [line.get(index, '') for index in range(max(line) + 1)]) for number, line in sorted(rows.items())]
            found.append((sheet.get('name') or 'Sheet', grid))
        if formulas:
            skipped['formulas (the last result is read)'] = formulas
        return found, skipped

    def translate(self, raw: Raw) -> Outline:
        container = self.describe(raw)
        notes = guess_note(container)
        sheets, skipped = self.sheets(raw)
        blocks = []
        for name, grid in sheets:
            table = table_block(name, grid, lambda number, name=name: {'sheet': name, 'cell': f'A{number}'}, skipped)
            if table:
                blocks.append({'kind': 'section', 'title': name, 'children': [table], 'locator': {'sheet': name}})
        if not blocks:
            notes.append('No sheet has a heading row and data rows, so the workbook holds no table.')
        return Outline(container=container, blocks=blocks, skipped=skipped, notes=notes, summary=f'Workbook {raw.name}: {len(blocks)} sheet(s) with a table.')

    def haystack(self, raw: Raw) -> str:
        sheets, _ = self.sheets(raw)
        return normalise(' '.join(cell for _, grid in sheets for _, row in grid for cell in row))
