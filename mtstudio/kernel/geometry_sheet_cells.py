"""The cells of the first worksheet of an Excel file, as rows of text, for bend tables kept in Excel (design tools audit SM-001, round 3,
2026-12-09). SolidWorks ships its bend tables as .xls and shops keep theirs in Excel, so a table need not be saved as CSV first.

Both formats are read with the standard library only (no spreadsheet package is installed with MT Studio):
  .xlsx  a zip of XML parts: the workbook names its first sheet, the sheet holds numbers and indexes into the shared strings;
  .xls   Excel 97-2003 (BIFF8) inside an OLE2 compound file: the Workbook stream's records give the shared strings (SST, CONTINUE) and the
         first worksheet's cells (NUMBER, RK, MULRK, LABELSST, LABEL, a FORMULA's cached number).
Only values are read: formats, merged cells and further sheets are not. A number is given as Python writes it ('4.8'), so the caller parses
cells the same way whatever the file was.
"""
from __future__ import annotations

import re
import struct
import zipfile
from pathlib import Path
from xml.etree import ElementTree


def sheet_rows(path) -> list[list[str]]:
    """The first worksheet's rows as lists of cell text ('' for an empty cell), for a .xlsx or .xls file."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == '.xlsx':
        return _xlsx_rows(path)
    if suffix == '.xls':
        return _xls_rows(path)
    raise ValueError(f'{path.name}: a spreadsheet is read from .xlsx or .xls')


def _text(value) -> str:
    """A cell value as text: whole numbers without '.0', so '2' reads as it was typed."""
    if isinstance(value, float):
        return str(int(value)) if value.is_integer() and abs(value) < 1e15 else repr(value)
    return str(value)


def _grid(cells: dict) -> list[list[str]]:
    """{(row, column): text} as rows of text, gaps filled with ''."""
    if not cells:
        return []
    last_row = max(row for row, _ in cells)
    width = max(column for _, column in cells) + 1
    return [[cells.get((row, column), '') for column in range(width)] for row in range(last_row + 1)]


# ---------------------------------------------------------------- .xlsx
_MAIN = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
_REL = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
_PACKAGE_REL = '{http://schemas.openxmlformats.org/package/2006/relationships}'


def _column_index(reference: str) -> int:
    letters = re.match(r'[A-Z]+', reference or '')
    index = 0
    for letter in (letters.group(0) if letters else 'A'):
        index = index * 26 + ord(letter) - 64
    return index - 1


def _xlsx_rows(path: Path) -> list[list[str]]:
    try:
        archive = zipfile.ZipFile(path)
    except zipfile.BadZipFile:
        raise ValueError(f'{path.name} is not an Excel .xlsx file') from None
    with archive:
        names = set(archive.namelist())
        shared = []
        if 'xl/sharedStrings.xml' in names:
            for item in ElementTree.fromstring(archive.read('xl/sharedStrings.xml')).iter(_MAIN + 'si'):
                shared.append(''.join(node.text or '' for node in item.iter(_MAIN + 't')))
        sheet = 'xl/worksheets/sheet1.xml'
        try:     # the workbook's first sheet, through its relationship, when the file says
            workbook = ElementTree.fromstring(archive.read('xl/workbook.xml'))
            first = next(workbook.iter(_MAIN + 'sheet'))
            target = next(rel.get('Target') for rel in ElementTree.fromstring(archive.read('xl/_rels/workbook.xml.rels')).iter(_PACKAGE_REL + 'Relationship')
                          if rel.get('Id') == first.get(_REL + 'id'))
            sheet = target.lstrip('/') if target.startswith('/') else 'xl/' + target
        except (KeyError, StopIteration, ElementTree.ParseError):
            pass
        if sheet not in names:
            raise ValueError(f'{path.name} has no worksheet')
        cells = {}
        for row_number, row in enumerate(ElementTree.fromstring(archive.read(sheet)).iter(_MAIN + 'row')):
            row_index = int(row.get('r') or row_number + 1) - 1
            for position, cell in enumerate(row.iter(_MAIN + 'c')):
                kind, value = cell.get('t') or 'n', cell.find(_MAIN + 'v')
                column = _column_index(cell.get('r')) if cell.get('r') else position
                if kind == 'inlineStr':
                    text = ''.join(node.text or '' for node in cell.iter(_MAIN + 't'))
                elif value is None or value.text is None:
                    continue
                elif kind == 's':
                    text = shared[int(value.text)]
                elif kind == 'n':
                    text = _text(float(value.text))
                else:            # str (a formula's text), b, e
                    text = value.text
                cells[(row_index, column)] = text
        return _grid(cells)


# ---------------------------------------------------------------- .xls (BIFF8 in an OLE2 compound file)
_OLE = b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1'
_END = 0xFFFFFFFE


def _ole_stream(data: bytes, wanted: tuple[str, ...]) -> bytes:
    """The bytes of the first stream named in `wanted` from an OLE2 compound file."""
    if data[:8] != _OLE:
        raise ValueError('not an Excel 97-2003 .xls file')
    sector = 1 << struct.unpack_from('<H', data, 0x1E)[0]
    mini_sector = 1 << struct.unpack_from('<H', data, 0x20)[0]
    fat_count, directory_start = struct.unpack_from('<II', data, 0x2C)
    cutoff, minifat_start, _, difat_start, difat_count = struct.unpack_from('<IIIII', data, 0x38)

    def at(index):
        start = (index + 1) * sector
        return data[start:start + sector]

    fat_sectors = [s for s in struct.unpack_from('<109I', data, 0x4C) if s < _END]
    next_difat = difat_start
    for _ in range(difat_count):
        if next_difat >= _END:
            break
        block = struct.unpack(f'<{sector // 4}I', at(next_difat))
        fat_sectors += [s for s in block[:-1] if s < _END]
        next_difat = block[-1]
    fat = []
    for index in fat_sectors[:fat_count]:
        fat += struct.unpack(f'<{sector // 4}I', at(index))

    def chain(start, table, read):
        out, seen, index = [], set(), start
        while index < _END and index < len(table) and index not in seen:
            seen.add(index)
            out.append(read(index))
            index = table[index]
        return b''.join(out)

    directory = chain(directory_start, fat, at)
    entries = []
    for offset in range(0, len(directory) - 127, 128):
        length = struct.unpack_from('<H', directory, offset + 64)[0]
        name = directory[offset:offset + max(0, length - 2)].decode('utf-16-le', 'replace')
        kind = directory[offset + 66]
        start, size = struct.unpack_from('<II', directory, offset + 116)
        entries.append((name, kind, start, size))
    if not entries:
        raise ValueError('the .xls file has no directory')
    root = entries[0]
    for name, kind, start, size in entries:
        if kind == 2 and name in wanted:
            if size >= cutoff:
                return chain(start, fat, at)[:size]
            mini_stream, table = chain(root[2], fat, at), chain(minifat_start, fat, at)      # a small stream lives in the mini stream
            minifat = struct.unpack(f'<{len(table) // 4}I', table)
            return chain(start, minifat, lambda i: mini_stream[i * mini_sector:(i + 1) * mini_sector])[:size]
    raise ValueError('the .xls file has no workbook in it (an Excel 5 file or older is not read; save it again from Excel)')


def _records(stream: bytes, start: int = 0):
    position = start
    while position + 4 <= len(stream):
        kind, length = struct.unpack_from('<HH', stream, position)
        yield kind, stream[position + 4:position + 4 + length], position
        position += 4 + length


class _Pieces:
    """Bytes split over a record and its CONTINUE records: a string that runs into the next piece starts that piece with a fresh flags byte."""
    def __init__(self, pieces):
        self.pieces, self.piece, self.at = pieces, 0, 0

    def _left(self):
        while self.at >= len(self.pieces[self.piece]) and self.piece + 1 < len(self.pieces):
            self.piece, self.at = self.piece + 1, 0
        return len(self.pieces[self.piece]) - self.at

    def take(self, count):
        out = b''
        while count > 0:
            if self._left() <= 0:
                raise ValueError('the .xls string table is cut short')
            step = min(count, len(self.pieces[self.piece]) - self.at)
            out += self.pieces[self.piece][self.at:self.at + step]
            self.at += step
            count -= step
        return out

    def string(self):
        count, flags = struct.unpack('<HB', self.take(3))
        runs = struct.unpack('<H', self.take(2))[0] if flags & 0x08 else 0
        extra = struct.unpack('<I', self.take(4))[0] if flags & 0x04 else 0
        text, wide = [], bool(flags & 0x01)
        while count > 0:
            if self.at >= len(self.pieces[self.piece]):       # the characters go on in a CONTINUE, after a flags byte of their own
                self._left()
                wide = bool(self.take(1)[0] & 0x01)
            room = len(self.pieces[self.piece]) - self.at
            step = min(count, room // 2 if wide else room) or 1
            raw = self.take(step * (2 if wide else 1))
            text.append(raw.decode('utf-16-le' if wide else 'latin-1'))
            count -= step
        self.take(4 * runs + extra)
        return ''.join(text)


def _rk(value: int) -> float:
    """An RK number: a 30-bit integer, or the top 30 bits of a double, either one possibly times 100."""
    if value & 0x02:
        number = float((value - (1 << 32) if value & 0x80000000 else value) >> 2)
    else:
        number = struct.unpack('<d', struct.pack('<Q', (value & 0xFFFFFFFC) << 32))[0]
    return number / 100 if value & 0x01 else number


def _xls_rows(path: Path) -> list[list[str]]:
    try:
        stream = _ole_stream(path.read_bytes(), ('Workbook', 'Book'))
    except (ValueError, struct.error, IndexError) as why:
        raise ValueError(f'{path.name}: {why}') from None
    shared, sheet_at, records = [], None, list(_records(stream))
    for index, (kind, body, _) in enumerate(records):
        if kind == 0x0085 and sheet_at is None and len(body) >= 6 and body[5] == 0:     # BOUNDSHEET: the first worksheet
            sheet_at = struct.unpack_from('<I', body)[0]
        elif kind == 0x00FC:                                                             # SST and its CONTINUE records
            pieces = [body[8:]]
            for later, more, _ in records[index + 1:]:
                if later != 0x003C:
                    break
                pieces.append(more)
            reader = _Pieces(pieces)
            for _ in range(struct.unpack_from('<I', body, 4)[0]):
                shared.append(reader.string())
        elif kind == 0x000A:                                                             # the end of the workbook globals
            break
    if sheet_at is None:
        raise ValueError(f'{path.name} has no worksheet')
    cells = {}
    pending = None                                                                       # a FORMULA whose text comes in the next STRING record
    for kind, body, _ in _records(stream, sheet_at):
        if kind == 0x000A:
            break
        if kind in (0x0203, 0x027E, 0x00FD, 0x0204, 0x0006, 0x00BD) and len(body) >= 6:
            row, column = struct.unpack_from('<HH', body)
            if kind == 0x0203:
                cells[(row, column)] = _text(struct.unpack_from('<d', body, 6)[0])
            elif kind == 0x027E:
                cells[(row, column)] = _text(_rk(struct.unpack_from('<I', body, 6)[0]))
            elif kind == 0x00FD:
                index = struct.unpack_from('<I', body, 6)[0]
                cells[(row, column)] = shared[index] if index < len(shared) else ''
            elif kind == 0x0204:
                cells[(row, column)] = _label(body[6:])
            elif kind == 0x0006:
                result = body[6:14]
                if result[6:8] == b'\xff\xff':
                    pending = (row, column) if result[0] == 0 else None
                else:
                    cells[(row, column)] = _text(struct.unpack('<d', result)[0])
            else:                                                                        # MULRK: a run of numbers in one row
                count = (len(body) - 6) // 6
                for step in range(count):
                    cells[(row, column + step)] = _text(_rk(struct.unpack_from('<I', body, 4 + step * 6 + 2)[0]))
        elif kind == 0x0207 and pending:                                                 # STRING: a formula's text result
            cells[pending] = _label(body)
            pending = None
    return _grid(cells)


def _label(body: bytes) -> str:
    """A LABEL's (or STRING's) text: a 16-bit count, a flags byte, then 8- or 16-bit characters."""
    count, flags = struct.unpack_from('<HB', body)
    wide = bool(flags & 0x01)
    raw = body[3:3 + count * (2 if wide else 1)]
    return raw.decode('utf-16-le' if wide else 'latin-1')
