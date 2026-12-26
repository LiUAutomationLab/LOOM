"""A document as a file for people outside the Studio: Markdown, HTML, Word (.docx) or PDF (DOC-040).

Every format is made from the same reading of the document (`library.read`): the values in its text are filled in as the page shows them,
tables are written with their cells, and figures carry their pictures (a sketch figure is drawn as SVG in HTML and PDF). A drawing
(profile draw) is not exported here: the Drawings tab exports a sheet at its true size.

Word is written as plain Office Open XML with the standard library, so nothing has to be installed. PDF needs PyMuPDF (an optional
package of Studio); without it the export says so.
"""
from __future__ import annotations

import base64
import html
import io
import re
import zipfile
from pathlib import Path

from mtstudio.documents import library

FORMATS = {'md': ('text/markdown; charset=utf-8', '.md'), 'html': ('text/html; charset=utf-8', '.html'),
           'docx': ('application/vnd.openxmlformats-officedocument.wordprocessingml.document', '.docx'), 'pdf': ('application/pdf', '.pdf')}
HEADS = {'section', 'clause', 'procedure'}
MARKED = {'note': 'Note', 'caution': 'Caution', 'warning': 'Warning'}
OPS = {'<=': 'at most', '>=': 'at least', '<': 'below', '>': 'above', '==': ''}
# The words the export adds around the document's own (as ui/src/documents/pageWords.js does on the page), in the language it is written in (DOC-048).
WORDS = {
    'en': {'Table': 'Table', 'Figure': 'Figure', 'Note': 'Note', 'Caution': 'Caution', 'Warning': 'Warning', 'shall': 'shall', 'should': 'should', 'may': 'may', 'be': 'be',
           'at most': 'at most', 'at least': 'at least', 'below': 'below', 'above': 'above'},
    'sv': {'Table': 'Tabell', 'Figure': 'Figur', 'Note': 'Not', 'Caution': 'Observera', 'Warning': 'Varning', 'shall': 'ska', 'should': 'bör', 'may': 'får', 'be': 'vara',
           'at most': 'högst', 'at least': 'minst', 'below': 'under', 'above': 'över',
           'Contents': 'Innehåll', 'Revision history': 'Revisionshistorik', 'Approvals': 'Godkännanden', 'Revision': 'Revision', 'Date': 'Datum', 'Change': 'Ändring', 'Name': 'Namn', 'Role': 'Roll',
           'Number': 'Nummer', 'Status': 'Status', 'Owner': 'Ägare', 'Prepared': 'Upprättad', 'Reviewed': 'Granskad', 'Checked': 'Kontrollerad', 'Approved': 'Godkänd',
           'draft': 'utkast', 'in-review': 'under granskning', 'released': 'fastställd', 'superseded': 'ersatt', 'withdrawn': 'indragen', 'as-received': 'som mottagen',
           'archived': 'arkiverad', 'live': 'levande', 'must': 'måste', 'can': 'kan', 'Issuer': 'Utfärdare', 'Assumption': 'Antagande', 'Decision': 'Beslut', 'Identity': 'Identitet', 'candidate': 'kandidat', 'resolved': 'fastställd',
           'accepted': 'godtaget', 'rejected': 'avslaget', 'proposed': 'föreslaget', 'open': 'öppet', 'not known': 'okänt'},
}


def language_of(read: dict) -> str:
    return str(((read.get('document') or {}).get('languages') or {}).get('written') or 'en').lower().split('-')[0]


def words_of(read: dict):
    """w(word) in the document's written language (its `languages` section; English when it has none). A word with no translation stays English."""
    own = WORDS.get(language_of(read), {})
    return lambda word: own.get(word, word)


def export(root: Path, relative: str, fmt: str) -> dict:
    """{data: bytes, type, filename} of the saved document in `fmt` (md, html, docx or pdf)."""
    fmt = str(fmt or '').lower().lstrip('.')   # MD and .md are md too (R2-F39)
    if fmt not in FORMATS:
        raise ValueError('Export as one of: ' + ', '.join(FORMATS) + '.')
    read = library.read(root, relative)
    if read.get('error'):
        raise ValueError(f'The document does not read, so it cannot be exported: {read["error"]}')
    if read['document']['descriptor'].get('profile') == 'draw':
        raise ValueError('A drawing is exported from the Drawings tab (PDF, SVG or DXF), at its true size.')
    blocks = _blocks(root, read)
    data = {'md': _markdown, 'html': _html, 'docx': _docx, 'pdf': _pdf}[fmt](blocks)
    content_type, suffix = FORMATS[fmt]
    return {'data': data, 'type': content_type, 'filename': Path(relative).stem + suffix}


# ----- one reading for every format -----

def _filled(unit: dict, text: str | None = None) -> str:
    """The unit's text with its {values} as the page shows them. A value that names nothing known is marked, not left in braces as if it
    were the document's own words (R2-F08)."""
    values = iter(unit.get('text_values') or [])

    def one(match):
        value = next(values, {})
        if value.get('reference') and value.get('kind') == 'footnote' and value.get('resolved'):
            return f"[{value['text']}]"   # a footnote's number, which in plain text would run into the word before it
        if value.get('reference'):   # {#T-9} that names nothing stays as written; read says so
            return str(value.get('text') or match[0]) if value.get('resolved') else match[0]
        if value.get('text') not in (None, '') and value.get('resolved') is not False:
            return str(value['text'])
        return f'[{match[0][1:-1].strip()}: {_W.get("not known", "not known")}]'
    text = unit.get('text') or '' if text is None else text
    return library.INTERPOLATION.sub(one, text) if unit.get('text_values') else text


_W: dict = {}   # the words of the document being exported (set by _blocks)


def _cell(cell: dict) -> str:
    if isinstance(cell.get('value'), dict):
        return str(cell['value'].get('text', cell.get('text', '')))
    if (cell.get('typed') or {}).get('kind') == 'formula':
        return '= ' + str(cell.get('text', ''))
    return str(cell.get('text', ''))


def _plain(value) -> str:
    return f'{round(value, 4):g}' if isinstance(value, (int, float)) else str(value)


def requirement_text(unit: dict, w=lambda word: word) -> str:
    """As the page says it (ui/src/documents/pageKinds.js requirementText): the statement with its values filled (R2-P21), or the title and its limit."""
    if unit.get('statement'):
        return _filled(unit) if unit.get('text_values') and unit.get('text') == unit['statement'] else unit['statement']
    title = unit.get('title') or ''
    check = unit.get('check') or {}
    limit = {'op': check.get('op'), 'value': check.get('limit'), 'unit': check.get('unit')} if check else unit.get('limit') or {}
    if not isinstance(limit, dict) or limit.get('value') is None or limit.get('op') not in OPS:
        return title + ('' if title.endswith(('.', '!', '?')) else '.')
    return f"{title.rstrip('.')}: {w(unit.get('modality') or 'shall')} {w('be')} {' '.join(part for part in (OPS[limit['op']] and w(OPS[limit['op']]), _plain(limit['value']), limit.get('unit') or '') if part)}."


def _figure(root: Path, relative: str, unit: dict) -> dict:
    from mtstudio.documents import figures
    shown = {'caption': unit.get('title') or '', 'picture': None, 'svg': None, 'missing': ''}
    if not unit.get('from'):
        shown['missing'] = 'The figure names no file.'
        return shown
    try:
        found = figures.show(root, relative, unit['anchor'])
        if found['kind'] == 'picture':
            shown['picture'] = figures.picture(root, relative, unit['anchor'])
        else:
            shown['svg'] = found.get('svg')
    except (ValueError, OSError) as error:
        shown['missing'] = str(error)
    return shown


def _blocks(root: Path, read: dict) -> dict:
    descriptor = read['document']['descriptor']
    title = str(descriptor.get('title') or read['document']['name'])
    w = words_of(read)
    _W.clear()
    _W.update(WORDS.get(language_of(read), {}))
    cite = library.references({'units': read['units'], 'languages': read['document'].get('languages')})

    def caption(unit: dict, word: str, counted: int) -> str:   # the number {#T-3} prints, so text and caption agree (R2-P18); {#..} in it filled (R2-P35)
        shown = cite('#' + unit['anchor']).get('number') if unit.get('anchor') else None
        title = re.sub(r'\{\s*(#[^{}]+?)\s*\}', lambda match: str(cite(match[1]).get('text') or match[0]), str(unit.get('title') or ''))
        return f'{w(word)} {shown or counted}. {title}'.strip()
    meta = ' · '.join(str(part) for part in (read.get('reference'), descriptor.get('status') and w(str(descriptor['status'])), descriptor.get('date')) if part)
    rows, tables, figures_seen, footnotes = [], 0, 0, []
    for unit in read['units']:
        kind, depth = unit['kind'], len(unit.get('path') or [])
        if kind in HEADS:
            rows.append(('heading', min(depth + 1, 6), _filled(unit) or unit.get('title') or unit['anchor']))
        elif kind == 'table':
            tables += 1
            columns = [str(name) + (f' [{unit_name}]' if unit_name and f'[{unit_name}]' not in str(name) else '')
                       for name, unit_name in zip(unit.get('column_names') or unit.get('columns') or [], unit.get('column_units') or [None] * 999)]
            body = [[_cell(cell) for cell in row['cells']] for row in unit.get('rows') or []]
            note = (unit.get('parts_list') or {}).get('note', '') if not (unit.get('parts_list') or {}).get('resolved', True) else ''
            rows.append(('table', caption(unit, 'Table', tables), columns, body, note))
        elif kind == 'figure':
            figures_seen += 1
            figure = _figure(root, read['path'], unit)
            figure['caption'] = caption(unit, 'Figure', figures_seen)
            rows.append(('figure', figure))
        elif kind == 'list':
            continue   # its items follow it
        elif kind in {'item', 'step', 'procedure_step'}:
            rows.append(('item', _filled(unit), kind != 'item'))
        elif kind == 'requirement':
            rows.append(('para', f"{unit['anchor']} {requirement_text(unit, w)}", 'requirement', unit.get('rationale') or ''))
        elif kind in MARKED:
            rows.append(('para', f'{w(MARKED[kind])}: {_filled(unit)}', kind, ''))
        elif kind == 'footnote':   # at the end, numbered (DOC-089)
            footnotes.append(_filled(unit))
        elif kind == 'quote':
            rows.append(('para', f'“{_filled(unit)}”' + (f" ({unit['source']})" if unit.get('source') else ''), 'note', ''))
        elif kind == 'contents':   # the headings that follow, as a list (DOC-087)
            rows.append(('para', w('Contents'), 'requirement', ''))
            rows += [('item', other.get('title') or other['anchor'], False) for other in read['units'] if other['kind'] in HEADS and len(other.get('path') or []) < 2]
        elif kind == 'pagebreak':   # a new page in Word and PDF, a rule in Markdown (R2-P22)
            rows.append(('pagebreak',))
        elif kind == 'equation':   # numbered as {#E-1} cites it (R2-P22)
            shown = cite('#' + unit['anchor']).get('number') if unit.get('anchor') else None
            rows.append(('para', _filled(unit) + (f'   ({shown})' if shown else ''), 'equation', ''))
        elif unit.get('statementType') in {'assumption', 'decision', 'identity'}:   # with its anchor and state, as the page shows them (R2-P37)
            state, said = unit.get('state'), unit['statementType']
            rows.append(('para', f"{unit.get('anchor') or ''} {w(said.capitalize())}{f' ({w(state)})' if state else ''}: {_filled(unit)}".strip(), 'requirement', ''))
        elif kind == 'titlepage':   # the export starts with the title already: the line under it and the facts of the cover (DOC-087)
            if unit.get('text'):
                rows.append(('para', _filled(unit), 'note', ''))
            facts = [(w('Number'), descriptor.get('id')), (w('Revision'), descriptor.get('revision')), (w('Status'), descriptor.get('status') and w(str(descriptor['status']))),
                     (w('Date'), descriptor.get('date')), (w('Issuer'), descriptor.get('issuer'))]   # the descriptor's issuer, named so (R2-P38)
            rows.append(('para', ' · '.join(f'{name}: {value}' for name, value in facts if value), None, ''))
            rows.append(('pagebreak',))   # then a new page, as on the page
        elif kind == 'code':   # shown as written (DOC-089)
            rows.append(('code', str(unit.get('text') or ''), str(unit.get('language') or '')))
        elif kind == 'parameter_value':
            rows.append(('para', f"{unit.get('title')}: {str(unit.get('expression') or '').strip(chr(34))}", None, ''))
        else:
            text = _filled(unit)
            if text:
                rows.append(('para', text, None, ''))
    rows += [('para', f'{number}. {text}', 'note', '') for number, text in enumerate(footnotes, 1)]
    history, approvals = read['document'].get('revisions') or [], read['document'].get('approvals') or []
    if history:   # as at the end of the page (DOC-088)
        rows.append(('table', w('Revision history'), [w('Revision'), w('Date'), w('Change'), w('Name')], [[row['revision'], row['date'], row['change'], row.get('by') or ''] for row in history], ''))
    if approvals:
        rows.append(('table', w('Approvals'), [w('Role'), w('Name'), w('Date')], [[w(row['role'].capitalize()), row['name'], row.get('date') or ''] for row in approvals], ''))
    return {'title': title, 'meta': meta, 'summary': read['document'].get('summary') or '', 'rows': rows, 'lang': language_of(read)}


# ----- Markdown -----

def _md_cell(text: str) -> str:
    return str(text).replace('|', '\\|').replace('\n', ' ')


def _markdown(blocks: dict) -> bytes:
    out = [f"# {blocks['title']}", '', f"_{blocks['meta']}_" if blocks['meta'] else '', '']
    if blocks['summary']:
        out += [str(blocks['summary']), '']
    for row in blocks['rows']:
        if row[0] == 'heading':
            out += ['#' * min(row[1] + 1, 6) + ' ' + row[2], '']
        elif row[0] == 'para':
            text = f'**{row[1].split(" ", 1)[0]}** {row[1].split(" ", 1)[1] if " " in row[1] else ""}' if row[2] == 'requirement' else (row[1] if row[2] == 'equation' else f'> {row[1]}' if row[2] else row[1])
            out += [text, *([f'_{row[3]}_'] if row[3] else []), '']
        elif row[0] == 'item':
            out.append(('1. ' if row[2] else '- ') + row[1])
        elif row[0] == 'pagebreak':
            out += ['', '---', '']
        elif row[0] == 'code':
            fence = '````' if '```' in row[1] else '```'
            out += [fence + row[2], row[1], fence, '']
        elif row[0] == 'table':
            _, caption, columns, body, note = row
            out += ['', f'**{caption}**', '']
            if columns:
                out += ['| ' + ' | '.join(map(_md_cell, columns)) + ' |', '|' + '---|' * len(columns)]
                out += ['| ' + ' | '.join(_md_cell(cell) for cell in cells) + ' |' for cells in body]
            if note:
                out.append(f'_{note}_')
            out.append('')
        elif row[0] == 'figure':
            figure = row[1]
            if figure['picture']:
                out += [f"![{figure['caption']}](data:{figure['picture']['type']};base64,{base64.b64encode(figure['picture']['data']).decode()})"]
            elif figure['svg']:
                out += [f"![{figure['caption']}](data:image/svg+xml;base64,{base64.b64encode(figure['svg'].encode('utf-8')).decode()})"]
            out += [f"_{figure['caption']}_" + (f" ({figure['missing']})" if figure['missing'] else ''), '']
    return ('\n'.join(out).replace('\n\n\n', '\n\n').strip() + '\n').encode('utf-8')


# ----- HTML (also the source of the PDF) -----

STYLE = '''body { font-family: Georgia, "Times New Roman", serif; max-width: 46em; margin: 2em auto; padding: 0 1em; color: #111; line-height: 1.45; }
h1 { font-size: 1.6em; margin-bottom: .2em; } .meta { color: #555; font-size: .9em; margin-bottom: 1.5em; }
table { border-collapse: collapse; margin: .4em 0 1em; font-size: .92em; } th, td { border: 1px solid #888; padding: 3px 7px; text-align: left; vertical-align: top; }
th { background: #eee; } caption, figcaption, .caption { font-weight: bold; text-align: left; margin: .8em 0 .3em; } pre.code { font-family: Consolas, "Courier New", monospace; font-size: .88em; background: #f4f4f4; padding: .5em .8em; white-space: pre-wrap; }
.note, .caution, .warning { border-left: 3px solid #888; padding-left: .7em; } .warning { border-color: #b00; } .caution { border-color: #c80; }
.req b { font-family: Consolas, monospace; } .why { color: #555; font-style: italic; } figure { margin: 1em 0; } figure img, figure svg { max-width: 100%; height: auto; }
.missing { color: #777; font-style: italic; } .equation { text-align: center; font-style: italic; } .pagebreak { break-after: page; height: 0; }'''
PAGE_BREAK = '<div class="pagebreak"></div>'


def _html_body(blocks: dict, *, picture=None, inline_svg=True) -> str:
    """picture(figure) -> the src of its image; the HTML file embeds it, the PDF names a file in its archive."""
    esc = html.escape
    out = [f"<h1>{esc(blocks['title'])}</h1>", f"<div class=\"meta\">{esc(blocks['meta'])}</div>" if blocks['meta'] else '']
    if blocks['summary']:
        out.append(f"<p><i>{esc(str(blocks['summary']))}</i></p>")
    listing = None
    for number, row in enumerate(blocks['rows']):
        if row[0] == 'item':
            tag = 'ol' if row[2] else 'ul'
            if listing != tag:
                out.append(f'</{listing}>' if listing else '')
                out.append(f'<{tag}>')
                listing = tag
            out.append(f'<li>{esc(row[1])}</li>')
            continue
        if listing:
            out.append(f'</{listing}>')
            listing = None
        if row[0] == 'heading':
            level = min(row[1] + 1, 6)
            out.append(f'<h{level}>{esc(row[2])}</h{level}>')
        elif row[0] == 'para':
            if row[2] == 'requirement':
                anchor, _, text = row[1].partition(' ')
                out.append(f'<p class="req"><b>{esc(anchor)}</b> {esc(text)}' + (f'<br><span class="why">{esc(row[3])}</span>' if row[3] else '') + '</p>')
            else:
                out.append(f'<p class="{row[2]}">{esc(row[1])}</p>' if row[2] else f'<p>{esc(row[1])}</p>')
        elif row[0] == 'code':
            out.append(f'<pre class="code"><code>{esc(row[1])}</code></pre>')
        elif row[0] == 'pagebreak':
            out.append(PAGE_BREAK)
        elif row[0] == 'table':
            _, caption, columns, body, note = row
            # the caption above the table in the PDF too, where <caption> fell below it (R2-F33)
            out.append(f'<p class="caption">{esc(caption)}</p><table>' + ('<tr>' + ''.join(f'<th>{esc(name)}</th>' for name in columns) + '</tr>' if columns else '')
                       + ''.join('<tr>' + ''.join(f'<td>{esc(cell)}</td>' for cell in cells) + '</tr>' for cells in body) + '</table>'
                       + (f'<p class="missing">{esc(note)}</p>' if note else ''))
        elif row[0] == 'figure':
            figure = row[1]
            src = picture(figure, number) if picture else None
            inside = f'<img src="{esc(src)}" alt="{esc(figure["caption"])}">' if src else figure['svg'] if figure['svg'] and inline_svg else ''
            out.append(f'<figure>{inside}<figcaption class="caption">{esc(figure["caption"])}</figcaption>' + (f'<p class="missing">{esc(figure["missing"])}</p>' if figure['missing'] else '') + '</figure>')
    if listing:
        out.append(f'</{listing}>')
    return '\n'.join(part for part in out if part)


def _html(blocks: dict) -> bytes:
    def embedded(figure, _):
        if figure['picture']:
            return f"data:{figure['picture']['type']};base64,{base64.b64encode(figure['picture']['data']).decode()}"
        return None
    body = _html_body(blocks, picture=embedded)
    return (f'<!DOCTYPE html>\n<html lang="{html.escape(blocks.get("lang") or "en")}"><head><meta charset="utf-8"><title>{html.escape(blocks["title"])}</title>'
            f'<style>{STYLE}</style></head><body>\n{body}\n</body></html>\n').encode('utf-8')


# ----- PDF -----

def _pdf(blocks: dict) -> bytes:
    try:
        import pymupdf as fitz
    except ImportError:
        try:
            import fitz
        except ImportError as error:
            raise ValueError('PDF export needs PyMuPDF (pip install pymupdf). Export as HTML and print it to PDF from the browser meanwhile.') from error
    archive, names = fitz.Archive(), {}

    def stored(figure, number):
        data, suffix = None, ''
        if figure['picture'] and figure['picture']['type'] in {'image/png', 'image/jpeg', 'image/gif'}:
            data, suffix = figure['picture']['data'], {'image/png': '.png', 'image/jpeg': '.jpg', 'image/gif': '.gif'}[figure['picture']['type']]
        elif figure['svg'] or (figure['picture'] and figure['picture']['type'] == 'image/svg+xml'):
            svg = figure['svg'] or figure['picture']['data'].decode('utf-8', 'replace')
            try:
                data, suffix = fitz.open(stream=svg.encode('utf-8'), filetype='svg').get_page_pixmap(0, dpi=150).tobytes('png'), '.png'
            except Exception:   # an SVG the PDF library cannot draw is left out, its caption kept
                return None
        if data is None:
            return None
        name = f'figure{number}{suffix}'
        archive.add(data, name)
        names[name] = True
        return name
    body = _html_body(blocks, picture=stored, inline_svg=False)
    css = STYLE.replace('max-width: 46em; margin: 2em auto; padding: 0 1em;', '') + ' body { font-size: 10pt; } img { width: 100%; }'
    out = io.BytesIO()
    writer = fitz.DocumentWriter(out)
    page_box, frame = fitz.paper_rect('a4'), fitz.paper_rect('a4') + (56, 56, -56, -64)
    pages = 0
    for piece in body.split(PAGE_BREAK):   # each page break starts a new page (R2-P22)
        if not piece.strip() and pages:
            continue
        story, more = fitz.Story(html=f'<body>{piece}</body>', user_css=css, archive=archive), True
        while more:
            device = writer.begin_page(page_box)
            more, _ = story.place(frame)
            story.draw(device)
            writer.end_page()
            pages += 1
    writer.close()
    numbered = fitz.open(stream=out.getvalue(), filetype='pdf')   # page numbers at the foot, which the browser's print left out (DOC-045)
    title = blocks['title'].translate({0x2013: '-', 0x2014: '-', 0x2018: "'", 0x2019: "'", 0x201c: '"', 0x201d: '"'})      # the foot's plain font has no en dash: a hyphen, not a dot (R2-F34)
    room = page_box.width / 2 - 20 - 56 - 12      # from the margin to the page number
    if fitz.get_text_length(title, fontsize=8) > room:
        while title and fitz.get_text_length(title + '...', fontsize=8) > room:
            title = title[:-1]
        title = title.rstrip() + '...'
    for index, page in enumerate(numbered, 1):
        page.insert_text((page.rect.width / 2 - 20, page.rect.height - 30), f'{index} / {pages}', fontsize=8, color=(0.35, 0.35, 0.35))
        page.insert_text((56, page.rect.height - 30), title, fontsize=8, color=(0.35, 0.35, 0.35))
    return numbered.tobytes(garbage=3, deflate=True)


# ----- Word -----

def _x(text) -> str:
    return html.escape(re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff\ud800-\udfff]', '', str(text)), quote=False)   # what XML cannot hold (R2-P34)


def _run(text: str, *, bold=False, italic=False, mono=False) -> str:
    props = ('<w:rFonts w:ascii="Consolas" w:hAnsi="Consolas" w:cs="Consolas"/>' if mono else '') + ('<w:b/>' if bold else '') + ('<w:i/>' if italic else '')   # rFonts comes first in rPr
    return f'<w:r>{f"<w:rPr>{props}</w:rPr>" if props else ""}<w:t xml:space="preserve">{_x(text)}</w:t></w:r>'


def _para(runs: str, style: str | None = None) -> str:
    props = '<w:pPr><w:pStyle w:val="' + style + '"/></w:pPr>' if style else ''
    return f'<w:p>{props}{runs}</w:p>'


def _docx(blocks: dict) -> bytes:
    body, media = [], []
    body.append(_para(_run(blocks['title']), 'Title'))
    if blocks['meta']:
        body.append(_para(_run(blocks['meta'], italic=True)))
    if blocks['summary']:
        body.append(_para(_run(str(blocks['summary']), italic=True)))
    count = 0
    for row in blocks['rows']:
        count = count + 1 if row[0] == 'item' else 0   # Word lists need a numbering part; the bullet or number is written in the text instead
        if row[0] == 'heading':
            body.append(_para(_run(row[2]), f'Heading{min(row[1], 6)}'))
        elif row[0] == 'para':
            if row[2] == 'requirement':
                anchor, _, text = row[1].partition(' ')
                body.append(_para(_run(anchor + ' ', bold=True) + _run(text)))
                if row[3]:
                    body.append(_para(_run(row[3], italic=True)))
            else:
                body.append(_para(_run(row[1]), 'Quote' if row[2] and row[2] != 'equation' else None))
        elif row[0] == 'item':
            body.append(_para(_run((f'{count}.' if row[2] else '•') + '\t' + row[1]), 'ListNumber' if row[2] else 'ListBullet'))
        elif row[0] == 'pagebreak':
            body.append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')
        elif row[0] == 'code':   # a line to a paragraph, in a fixed-width font
            body += [_para(_run(line or ' ', mono=True)) for line in row[1].split('\n')]
        elif row[0] == 'table':
            _, caption, columns, body_rows, note = row
            body.append(_para(_run(caption, bold=True), 'Caption'))
            if columns:
                cell = lambda text, head=False: f'<w:tc><w:tcPr><w:tcW w:w="0" w:type="auto"/></w:tcPr>{_para(_run(text, bold=head))}</w:tc>'
                grid = ''.join('<w:gridCol/>' for _ in columns)
                lines = ['<w:tr>' + ''.join(cell(name, True) for name in columns) + '</w:tr>'] + ['<w:tr>' + ''.join(cell(text) for text in cells) + '</w:tr>' for cells in body_rows]
                borders = ''.join(f'<w:{side} w:val="single" w:sz="4" w:space="0" w:color="888888"/>' for side in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'))
                body.append(f'<w:tbl><w:tblPr><w:tblW w:w="0" w:type="auto"/><w:tblBorders>{borders}</w:tblBorders></w:tblPr><w:tblGrid>{grid}</w:tblGrid>{"".join(lines)}</w:tbl>')
            if note:
                body.append(_para(_run(note, italic=True)))
            body.append(_para(''))
        elif row[0] == 'figure':
            figure = row[1]
            picture = figure['picture'] if figure['picture'] and figure['picture']['type'] in {'image/png', 'image/jpeg'} else None
            if picture:
                media.append(picture)
                body.append(_para(_picture(len(media), picture['data'])))
            body.append(_para(_run(figure['caption'] + (f" ({figure['missing']})" if figure['missing'] else ''), italic=True), 'Caption'))
    document = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
                'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
                'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
                f'<w:body>{"".join(body)}<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134" w:header="567" w:footer="567" w:gutter="0"/></w:sectPr></w:body></w:document>')
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as package:
        package.writestr('[Content_Types].xml', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                         '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
                         '<Default Extension="png" ContentType="image/png"/><Default Extension="jpeg" ContentType="image/jpeg"/>'
                         '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
                         '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/></Types>')
        package.writestr('_rels/.rels', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                         '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        rels = ''.join(f'<Relationship Id="rIdImg{index}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/image{index}.{"png" if item["type"] == "image/png" else "jpeg"}"/>'
                       for index, item in enumerate(media, 1))
        package.writestr('word/_rels/document.xml.rels', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                         '<Relationship Id="rIdStyles" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>' + rels + '</Relationships>')
        for index, item in enumerate(media, 1):
            package.writestr(f'word/media/image{index}.{"png" if item["type"] == "image/png" else "jpeg"}', item['data'])
        package.writestr('word/styles.xml', _STYLES)
        package.writestr('word/document.xml', document)
    return out.getvalue()


def _picture(index: int, data: bytes) -> str:
    width, height = _size(data)
    most = 6.0 * 914400   # 6 inches across at most, in EMU
    cx = int(min(most, width * 9525))
    cy = int(cx * height / width) if width else int(most * 0.6)
    return (f'<w:r><w:drawing><wp:inline><wp:extent cx="{cx}" cy="{cy}"/><wp:docPr id="{index}" name="Figure {index}"/>'
            f'<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic><pic:nvPicPr><pic:cNvPr id="{index}" name="image{index}"/><pic:cNvPicPr/></pic:nvPicPr>'
            f'<pic:blipFill><a:blip r:embed="rIdImg{index}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
            f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>')


def _size(data: bytes) -> tuple[int, int]:
    try:
        from PIL import Image
        with Image.open(io.BytesIO(data)) as picture:
            return picture.size
    except Exception:
        return (600, 400)


_STYLES = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
           '<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/><w:sz w:val="22"/></w:rPr></w:rPrDefault>'
           '<w:pPrDefault><w:pPr><w:spacing w:after="120"/></w:pPr></w:pPrDefault></w:docDefaults>'
           '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>'
           '<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:basedOn w:val="Normal"/><w:rPr><w:b/><w:sz w:val="40"/></w:rPr></w:style>'
           + ''.join(f'<w:style w:type="paragraph" w:styleId="Heading{level}"><w:name w:val="heading {level}"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/>'
                     f'<w:pPr><w:keepNext/><w:spacing w:before="240" w:after="80"/><w:outlineLvl w:val="{level - 1}"/></w:pPr><w:rPr><w:b/><w:sz w:val="{max(22, 34 - 4 * level)}"/></w:rPr></w:style>'
                     for level in range(1, 7))
           + '<w:style w:type="paragraph" w:styleId="Caption"><w:name w:val="caption"/><w:basedOn w:val="Normal"/><w:rPr><w:sz w:val="20"/></w:rPr></w:style>'
           '<w:style w:type="paragraph" w:styleId="Quote"><w:name w:val="Quote"/><w:basedOn w:val="Normal"/><w:pPr><w:ind w:left="567"/></w:pPr><w:rPr><w:i/></w:rPr></w:style>'
           '<w:style w:type="paragraph" w:styleId="ListBullet"><w:name w:val="List Bullet"/><w:basedOn w:val="Normal"/><w:pPr><w:ind w:left="567" w:hanging="283"/></w:pPr></w:style>'
           '<w:style w:type="paragraph" w:styleId="ListNumber"><w:name w:val="List Number"/><w:basedOn w:val="Normal"/><w:pPr><w:ind w:left="567" w:hanging="283"/></w:pPr></w:style>'
           '</w:styles>')
