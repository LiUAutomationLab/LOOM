"""A file as it stands, read for showing and counting (documents/trial.py), apart from the adapters.

The adapters decide what becomes MT, so they cannot also say what was left out. This module reads everything a person could find in the file, the parts an
adapter skips included: cell comments, hidden sheets, notes, headers, quoted mail, pictures. It returns pages of pieces:

    {title, kind: pdf | word | sheet | mail | text, image?, width?, height?, hidden?, pieces}
    piece: {kind, text, where, box?}            kind: line, heading, paragraph, comment, note, header, quoted, attachment, picture, formula
           {kind: 'table', rows: [[{text}]]}    each cell is a piece of its own
    `where` is the place as a locator of the adapter writes it ({page}, {paragraph}, {sheet, cell}, {line}), so a piece finds its statement in the MT file.

Nothing in a file is run.
"""
from __future__ import annotations

import base64
import posixpath
import re
from pathlib import Path

from mtstudio.documents.adapters.base import Raw
from mtstudio.documents.adapters.mail import Message
from mtstudio.documents.adapters.pdf import PdfAdapter, _open
from mtstudio.documents.adapters.structured import HEADING, HtmlAdapter, W
from mtstudio.documents.adapters.tabular import NS, CsvAdapter, XlsxAdapter, read_zip, readable, safe_xml

PICTURES = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.gif': 'image/gif'}
PICTURE_BYTES, PICTURES_BYTES = 1_500_000, 12_000_000   # one picture, and all of one file: past this the page is shown without
SHOWN_ROWS = 400


def _data_url(data: bytes, kind: str) -> str:
    return f'data:{kind};base64,{base64.b64encode(data).decode("ascii")}'


def pdf(raw: Raw) -> list[dict]:
    """Each page as a picture with its printed lines on it. What every page repeats is counted on the first."""
    import pymupdf
    document, pages, spent, printed = _open(raw), [], 0, set()
    for page in PdfAdapter().pages(raw):
        pieces = []
        for line in page['lines']:
            again = re.sub(r'\d+', '#', line['text'])
            piece = {'kind': 'line', 'text': line['text'], 'where': {'page': page['number']}, 'box': line['box']}
            if line['repeated']:
                piece['where'] = {'page': 1}
                if again in printed:
                    piece['repeated'] = True
                printed.add(again)
            pieces.append(piece)
        pieces += [{'kind': 'picture', 'text': 'A drawing or picture', 'where': {'page': page['number']}, 'box': [round(value, 1) for value in area]} for area in page['drawn']]
        found = {'title': f"Page {page['number']}", 'kind': 'pdf', 'width': page['width'], 'height': page['height'], 'pieces': pieces}
        if spent < PICTURES_BYTES:
            picture = document[page['number'] - 1].get_pixmap(matrix=pymupdf.Matrix(1.7, 1.7), alpha=False).tobytes('png')
            spent += len(picture)
            found['image'] = _data_url(picture, 'image/png')
        pages.append(found)
    return pages


def _words(node) -> str:
    return ''.join(item.text or '' if item.tag == f'{W}t' else ' ' if item.tag in {f'{W}tab', f'{W}br'} else '' for item in node.iter()).strip()


@readable
def word(raw: Raw) -> list[dict]:
    archive = read_zip(raw)
    names = set(archive.namelist())
    relations = {}
    if 'word/_rels/document.xml.rels' in names:
        relations = {row.get('Id'): row.get('Target') or '' for row in safe_xml(archive.read('word/_rels/document.xml.rels'))}
    body = safe_xml(archive.read('word/document.xml')).find(f'{W}body')
    pieces, ordinal = [], 0
    for child in body if body is not None else []:
        if child.tag not in {f'{W}p', f'{W}tbl'}:
            continue
        ordinal += 1
        where = {'paragraph': ordinal}
        if child.tag == f'{W}tbl':
            rows = []
            for row in child.iter(f'{W}tr'):
                cells = []
                for cell in row.iter(f'{W}tc'):
                    wide = cell.find(f'{W}tcPr/{W}gridSpan')
                    cells.append({'text': ' '.join(_words(part) for part in cell.iter(f'{W}p')).strip(), 'span': int(wide.get(f'{W}val', '1')) if wide is not None and wide.get(f'{W}val', '1').isdigit() else 1})
                rows.append(cells)
            pieces.append({'kind': 'table', 'where': where, 'rows': rows})
            continue
        text, style = _words(child), child.find(f'{W}pPr/{W}pStyle')
        name = (style.get(f'{W}val') or '') if style is not None else ''
        if text:
            pieces.append({'kind': 'heading' if HEADING.match(name) else 'paragraph', 'text': text, 'where': where})
        for item in child.iter():
            link = next((value for key, value in item.attrib.items() if key.endswith('}embed')), None) if item.tag.endswith('}blip') else None
            target = posixpath.normpath(posixpath.join('word', relations.get(link, ''))) if link else ''
            if link:
                kind = PICTURES.get(Path(target).suffix.lower())
                data = archive.read(target) if target in names and kind else b''
                pieces.append({'kind': 'picture', 'text': 'A picture', 'where': where, **({'image': _data_url(data, kind)} if data and len(data) <= PICTURE_BYTES else {})})
    pages = [{'title': 'The text', 'kind': 'word', 'pieces': pieces}]
    outside = []
    for name in sorted(names):
        part = re.fullmatch(r'word/(comments|footnotes|endnotes|header\d*|footer\d*)\.xml', name)
        if part:
            kind = 'comment' if part.group(1) == 'comments' else 'note' if part.group(1).endswith('notes') else 'header'
            holders = [node for node in safe_xml(archive.read(name)) if _words(node)]
            outside += [{'kind': kind, 'text': _words(node), 'where': {'outside': part.group(1)}} for node in holders]
    if outside:
        pages.append({'title': 'Outside the text', 'kind': 'word', 'pieces': outside})
    return pages


@readable
def sheets(raw: Raw) -> list[dict]:
    archive = read_zip(raw)
    names = set(archive.namelist())
    grids, _ = XlsxAdapter().sheets(raw)
    grids = dict(grids)
    links = {row.get('Id'): row.get('Target') or '' for row in safe_xml(archive.read('xl/_rels/workbook.xml.rels')).findall('rel:Relationship', NS)} if 'xl/_rels/workbook.xml.rels' in names else {}
    pages = []
    for sheet in safe_xml(archive.read('xl/workbook.xml')).findall('m:sheets/m:sheet', NS):
        title, target = sheet.get('name') or 'Sheet', links.get(sheet.get(f"{{{NS['r']}}}id"), '')
        path = target.lstrip('/') if target.startswith('/') else f'xl/{target}'
        grid = grids.get(title, [])
        pieces = [{'kind': 'table', 'where': {'sheet': title}, 'rows': [[{'text': cell} for cell in row] for _, row in grid[:SHOWN_ROWS]], 'numbers': [number for number, _ in grid[:SHOWN_ROWS]]}] if grid else []
        if path in names:
            worked = [cell for cell in safe_xml(archive.read(path)).iter(f"{{{NS['m']}}}c") if cell.find('m:f', NS) is not None]
            formulas, empty = [cell.get('r') for cell in worked], any(not (cell.findtext('m:v', '', NS) or '').strip() for cell in worked)
            if formulas:
                pieces.append({'kind': 'formula', 'text': f"{len(formulas)} cells are worked out by a formula: {', '.join(formulas[:8])}{' …' if len(formulas) > 8 else ''}", 'empty': empty, 'where': {'sheet': title}})
            rels = f'{posixpath.dirname(path)}/_rels/{posixpath.basename(path)}.rels'
            for row in safe_xml(archive.read(rels)) if rels in names else []:
                if (row.get('Type') or '').endswith('/comments'):
                    file = row.get('Target') or ''
                    file = file.lstrip('/') if file.startswith('/') else posixpath.normpath(posixpath.join(posixpath.dirname(path), file))
                    for note in safe_xml(archive.read(file)).iter(f"{{{NS['m']}}}comment") if file in names else []:
                        text = ''.join(part.text or '' for part in note.iter(f"{{{NS['m']}}}t")).strip()
                        pieces.append({'kind': 'comment', 'text': text, 'where': {'sheet': title, 'cell': note.get('ref') or ''}})
        pages.append({'title': title, 'kind': 'sheet', 'hidden': sheet.get('state') in {'hidden', 'veryHidden'}, 'pieces': pieces})
    return pages


def mail(raw: Raw) -> list[dict]:
    message = Message(raw.data)
    pieces = [{'kind': 'header', 'text': f'{name}: {message.header[key]}', 'value': message.header[key], 'where': {}} for name, key in (('From', 'from'), ('To', 'to'), ('Cc', 'cc'), ('Date', 'date'), ('Subject', 'subject')) if message.header.get(key)]
    read = {line for line, _ in message.paragraphs()}
    blocks, buffer, start = [], [], 1
    for number, line in enumerate([*message.text.splitlines(), ''], 1):
        if line.strip():
            start = start if buffer else number
            buffer.append(line.strip())
        elif buffer:
            blocks.append((start, ' '.join(buffer)))
            buffer = []
    for line, text in blocks:
        pieces.append({'kind': 'paragraph' if line in read else 'quoted', 'text': text, 'where': {'line': line}})
    for item in message.attachments:
        kind = PICTURES.get(Path(item['name']).suffix.lower())
        pieces.append({'kind': 'attachment', 'text': item['name'], 'where': {}, **({'image': _data_url(item['data'], kind)} if kind and len(item['data']) <= PICTURE_BYTES else {})})
    return [{'title': message.header.get('subject') or 'Email', 'kind': 'mail', 'pieces': pieces}]


def text(raw: Raw) -> list[dict]:
    return [{'title': 'The text', 'kind': 'text', 'pieces': [{'kind': 'line', 'text': line.strip(), 'where': {'line': number}} for number, line in enumerate(raw.text().splitlines(), 1) if line.strip()]}]


def table(raw: Raw) -> list[dict]:
    rows = CsvAdapter().rows(raw)[:SHOWN_ROWS]
    return [{'title': 'The table', 'kind': 'sheet', 'pieces': [{'kind': 'table', 'where': {}, 'rows': [[{'text': cell} for cell in row] for _, row in rows], 'numbers': [number for number, _ in rows]}]}]


def page(raw: Raw) -> list[dict]:
    return [{'title': 'The page', 'kind': 'text', 'pieces': [{'kind': 'line', 'text': ' '.join(words.split()), 'where': {}} for words in HtmlAdapter().page(raw).visible]}]


READERS = {'.pdf': pdf, '.docx': word, '.xlsx': sheets, '.xlsm': sheets, '.eml': mail, '.csv': table, '.tsv': table, '.html': page, '.htm': page, '.md': text, '.markdown': text, '.txt': text}


def read(raw: Raw) -> list[dict] | None:
    """The pages of a file, or None for a kind nothing here can read."""
    reader = READERS.get(Path(raw.name).suffix.lower())
    return reader(raw) if reader else None
