"""Try a file: what its MT file would say, and what it would leave out (the Documents trial tab of the Agentic workspace).

The same readers as an import, plus the PDF reader that an import does not use yet (adapters/pdf.py). Nothing is written: no project, no library, no raw file.
The original is read a second time, apart from the adapters (originals.py), and every printed piece and every number of it is looked for in the MT file, at
the same place. So a piece counts as kept only when the MT file says it, and the count is the same whoever wrote the MT text: the program, a person who
corrected it (`source`), or an agent later. A PDF is the exception: both readings take the lines the PDF itself stores, so a word that is only in a picture of
the page is seen by neither, and a page with no stored text is reported as a gap.

Six steps, as in docs/proposals/ui/documents-graph/import: Sort, Copy, Outline, Statements, Connect, Check. Copy, Outline and Check are programs. Sort, Statements
and Connect are simple rules, and each step says which it is. Only when a person asks for it does Claude find the statements instead (statement_agent.py).
The gaps are found in trial_gaps.py.
"""
from __future__ import annotations

import hashlib
import re
from collections import Counter, defaultdict
from pathlib import Path

from mtstudio.documents import interpret, originals, statement_agent
from mtstudio.documents.adapters import registry
from mtstudio.documents.adapters.base import Raw
from mtstudio.documents.adapters.pdf import REPEATED, PdfAdapter
from mtstudio.documents.adapters.render import render_document
from mtstudio.documents.cell_links import PART_HEADINGS
from mtstudio.documents.importer import MAX_BYTES, _class_name, _slug, verify_blocks
from mtstudio.documents.parser import DocumentError, parse_document

# kind, profile, genre, the words that speak for it (a word in the first lines counts three times)
KINDS = (
    ('Standard', 'norm', 'specification', ('company standard', 'this standard', 'standarden', 'standard')),
    ('Specification', 'norm', 'specification', ('specification', 'kravspecifikation', 'the supplier shall', 'the system shall')),
    ('Drawing', 'form', 'specification', ('drawing no', 'scale 1:', 'first angle', 'projection', 'ritningsnummer', 'general tolerances')),
    ('Engineering model', 'narr', 'description', ('part 21', 'cad model', 'finite element')),
    ('Parts list', 'list', 'record', ('parts list', 'bill of materials', 'stycklista', 'part no', 'quantity')),
    ('Supplier data', 'narr', 'description', ('data sheet', 'datasheet', 'certificate', 'typical values', 'ordering')),
    ('Verification record', 'narr', 'report', ('test report', 'inspection report', 'measurement report', 'results', 'uncertainty', 'calibrated')),
    ('Manual', 'proc', 'procedure', ('manual', 'instruction', 'maintenance', 'before you start', 'bruksanvisning')),
    ('Change record', 'form', 'request', ('change order', 'change request', 'change notice', 'reason for the change', 'ändringsorder')),
    ('Correspondence', 'conv', 'correspondence', ()),
)
BY_EXTENSION = {'.eml': 'Correspondence', '.msg': 'Correspondence', '.step': 'Engineering model', '.stp': 'Engineering model', '.dxf': 'Drawing', '.dwg': 'Drawing'}
NUMBER = re.compile(r'\d+(?:[.,]\d+)*')
WORD = re.compile(r'[^\W_]+(?:[.,][^\W_]+)*')
REVISION = re.compile(r'\b(?i:rev\.?|revision|utgåva|issue)\s*:?\s+([A-Z]{1,2}|\d{1,2})\b(?!\.\d)')
NAME = re.compile(r'(?<![\w-])(?:(?:SS[- ])?(?:EN[- ])?(?:ISO|EN|SS|DIN|ASTM|IEC)\s?\d[\d-]*\d|[A-Z]{1,5}-\d{2,5}(?:-\d{1,3})?|[A-Z]{2,5}-[A-Z]{1,3}\d{1,5})(?![\w-])')
PROPOSED = {'requirement', 'decision', 'procedure_step', 'parameter_value'}
PLACES = ('page', 'paragraph', 'sheet', 'line')
UNITS_SHOWN = 1500
MADE_UP = re.compile(r'^(?:Column \d+|Table (?:\d+|on page \d+|at line \d+))$')   # a heading or a title a reader wrote because the file had none: not words of the file


def squash(text: str) -> str:
    return re.sub(r'[\s*_`|#]+', '', text or '').lower()


def _number(text: str) -> str:
    plain = text.replace(',', '.')
    return f'{float(plain):g}' if plain.count('.') <= 1 else text


def _numbers(text: str) -> Counter:
    return Counter(map(_number, NUMBER.findall(text or '')))


def place_of(locator: dict | None) -> tuple:
    return next(((key, locator[key]) for key in PLACES if (locator or {}).get(key) not in (None, '')), ())


def place_label(locator: dict | None) -> str:
    if (locator or {}).get('outside'):
        return {'comments': 'in the comments', 'footnotes': 'in the footnotes', 'endnotes': 'in the endnotes'}.get(locator['outside'], 'in the ' + re.sub(r'\d', '', locator['outside']))
    return ', '.join(f'{key} {locator[key]}' for key in ('page', 'paragraph', 'line', 'sheet', 'cell') if (locator or {}).get(key) not in (None, ''))


def many(count: int, one: str, more: str = '') -> str:
    return f'{count} {one if count == 1 else more or one + "s"}'


def pieces_of(pages: list):
    """(page, piece) for every piece; a table gives its cells, each with the place of its table."""
    for page in pages:
        for piece in page['pieces']:
            if piece['kind'] != 'table':
                yield page, piece
                continue
            for row in piece['rows']:
                for cell in row:
                    cell.setdefault('kind', 'cell')
                    cell.setdefault('where', piece['where'])
                    yield page, cell


def sort(name: str, words: str) -> dict:
    """Which of the ten kinds the file is, by counting words, with the words that decided. `sure` is False when nothing or little spoke for it."""
    known = BY_EXTENSION.get(Path(name).suffix.lower())
    if known:
        return {'kind': known, 'because': [f'a {Path(name).suffix.lower()} file'], 'sure': True}
    text = ' '.join(words.lower().split())
    top, scores = text[:500], []
    for kind, _, _, signs in KINDS:
        found = [sign for sign in signs if re.search(rf'\b{re.escape(sign)}', text)]
        scores.append((sum(3 if sign in top else 1 for sign in found), kind, found))
    best = max(scores, key=lambda row: row[0])
    if not best[0]:
        return {'kind': '', 'because': [], 'sure': False}
    others = max(score for score, kind, _ in scores if kind != best[1])
    return {'kind': best[1], 'because': best[2], 'sure': best[0] >= 3 and best[0] > others}


def _identity(name: str, words: str) -> tuple[str, str]:
    """(the number printed in the file, its revision), each '' when not found. A number counts only when the file name says it too."""
    stem = Path(name).stem
    loose = r'[-_ ]?'.join(re.escape(part) for part in re.split(r'[-_ ]+', stem) if part)
    found = re.search(rf'(?<![\w-]){loose}(?![\w-])', words, re.I) if loose and re.search(r'\d', stem) else None
    revision = REVISION.search(' '.join(words.split())[:3000])
    return found.group(0) if found else '', revision.group(1) if revision else ''


# ----- what the MT file says, by place -----

def _heads(table: dict) -> list[str]:
    return [text for text in (table.get('title') or '', *(str(column) for column in table.get('columns') or [])) if not MADE_UP.match(text)]


def texts_of(unit: dict) -> list[str]:
    """What a unit says, each text once. A title that repeats the text is not counted twice."""
    if unit['kind'] == 'table':
        cells = [cell.get('text') or str(cell.get('expression') or '') for row in unit.get('rows') or [] for cell in row['cells']]
        return [*_heads(unit), *cells]
    if unit['kind'] == 'message':
        return [str(value) for key, value in (unit.get('header') or {}).items() if key not in {'file', 'sha256', 'messageId', 'inReplyTo', 'references'}]
    if unit['kind'] == 'parameter_value':
        return [unit['title'], str(unit['expression']).strip('"')]
    said: list[str] = []
    for key in ('statement', 'text', 'title', 'rationale', 'expression', 'name'):
        value = str(unit.get(key) or '').strip().strip('"')
        if value and not any(value in other for other in said):
            said = [other for other in said if other not in value] + [value]
    limit = unit.get('limit')
    if isinstance(limit, dict) and isinstance(limit.get('value'), (int, float)):
        value = f"{limit['value']:g}"
        if value not in _numbers(' '.join(said)):
            said.append(f"{value} {limit.get('unit') or ''}".strip())
    return said


class Said:
    """The words and numbers of an MT file, at each place of the original they say they come from."""

    def __init__(self, parsed: dict):
        self.at: dict[tuple, list[dict]] = defaultdict(list)
        paragraphs: dict[tuple, str] = defaultdict(str)
        for unit in parsed['units']:
            if unit['kind'] in {'paragraph', 'item', 'note', 'warning', 'caution'}:
                paragraphs[place_of(unit.get('locator'))] += squash(unit.get('text'))
        for unit in parsed['units']:
            where = place_of(unit.get('locator'))
            if unit['kind'] in PROPOSED and squash(texts_of(unit)[-1] if unit['kind'] == 'parameter_value' else unit.get('statement') or unit.get('text')) in paragraphs[where]:
                continue   # a proposal that quotes the paragraph before it: the same words, not a second copy of them
            if unit['kind'] == 'table':
                rows = defaultdict(list)
                rows[where] = _heads(unit)
                for row in unit.get('rows') or []:
                    rows[place_of(row.get('locator')) or where] += [cell.get('text') or str(cell.get('expression') or '') for cell in row['cells']]
                for spot, cells in rows.items():
                    self.at[spot].append({'anchor': unit['anchor'], 'texts': cells})
            else:
                self.at[where].append({'anchor': unit['anchor'], 'texts': texts_of(unit)})
        front = [str(value) for key, value in parsed['descriptor'].items() if key in {'id', 'title', 'revision', 'issuer', 'status', 'date'} and value]
        self.at[('front',)] = [{'anchor': '', 'texts': front}]
        self.squashed = {spot: [(row['anchor'], squash(' '.join(row['texts']))) for row in rows] for spot, rows in self.at.items()}
        self.words = {spot: {word.lower() for row in rows for text in row['texts'] for word in WORD.findall(text)} for spot, rows in self.at.items()}
        self.numbers = {spot: sum((_numbers(text) for row in rows for text in row['texts']), Counter()) for spot, rows in self.at.items()}

    def find(self, text: str, spot: tuple) -> tuple[str, list[str], str]:
        """(kept, part or missing; the words not found; the anchor of the statement that says it)."""
        wanted, words = squash(text), WORD.findall(text)
        here = [place for place in dict.fromkeys((spot, ())) if place in self.at]   # the same place, or a statement that names no place
        anywhere = len(wanted) >= 24 or spot[:1] == ('line',)   # a long text is the same text wherever it stands; a line of plain text may belong to a paragraph that began above
        spots = [*here, *(other for other in self.at if other not in here)] if anywhere else here
        for place in spots:
            if len(wanted) < 8 and not all(word.lower() in self.words[place] for word in words):
                continue   # "5" is not found inside "15"
            for anchor, said in self.squashed[place]:
                if wanted in said:
                    return 'kept', [], anchor
        known = set().union(self.words[('front',)], *(self.words[place] for place in here))
        lost = [word for word in words if word.lower() not in known]
        if not lost:
            return 'kept', [], next((anchor for anchor, said in self.squashed.get(spot, []) if any(squash(word) in said for word in words if len(word) > 3)), '')
        return 'missing' if len(lost) > 0.6 * len(words) else 'part', lost, ''


def compare(pages: list, parsed: dict) -> dict:
    """Mark every piece of the original with its state, and count. Pages are changed in place."""
    said = Said(parsed)
    texts = kept = 0
    before: dict[tuple, Counter] = defaultdict(Counter)
    told: dict[tuple, Counter] = defaultdict(Counter)
    for index, (_, piece) in enumerate(pieces_of(pages)):
        piece['id'] = f'o{index}'
        if piece.get('repeated') or piece['kind'] in {'picture', 'formula'} or not WORD.search(piece.get('text') or ''):
            piece['state'] = 'repeated' if piece.get('repeated') else 'picture' if piece['kind'] == 'picture' else 'plain'
            continue
        text, spot = piece.get('value') or piece['text'], place_of(piece['where'])
        piece['state'], lost, anchor = said.find(text, spot)
        if piece['state'] == 'part' and (piece['kind'] in {'comment', 'note', 'quoted'} or piece['where'].get('outside')):
            piece['state'] = 'missing'   # a few of its words stand elsewhere, but nobody copied it
        if anchor:
            piece['unit'] = anchor
        if lost:
            piece['lost'] = lost[:12]
        texts += 1
        kept += piece['state'] == 'kept'
        before[('line',) if spot[:1] == ('line',) else spot] += _numbers(text)
        if piece['state'] != 'kept':
            told[('line',) if spot[:1] == ('line',) else spot] += _numbers(text)
    total = lost = 0
    lost_numbers, spare = [], said.numbers[('front',)] + said.numbers.get((), Counter())   # what the MT file says without naming a place may stand for any place
    for spot, wanted in before.items():
        total += sum(wanted.values())
        there = sum((numbers for place, numbers in said.numbers.items() if place[:1] == ('line',)), Counter()) if spot == ('line',) else said.numbers.get(spot, Counter()) if spot else Counter()
        missing = wanted - there
        missing, spare = missing - spare, spare - missing
        lost += sum(missing.values())
        lost_numbers += [{'number': number, 'where': dict([spot]) if len(spot) == 2 else {}} for number in (missing - told[spot]).elements()]   # a number of a text already reported is not a second gap
    return {'texts': texts, 'texts_kept': kept, 'numbers': total, 'numbers_kept': total - lost, 'lost_numbers': lost_numbers}


# ----- the six steps -----

def _steps(sorted_as: dict, revision: str, counts: dict | None, parsed: dict, names: list, found: list, edited: bool, finder: str = '') -> list[dict]:
    kinds = Counter(unit['kind'] for unit in parsed['units'] if unit.get('title') != REPEATED)
    whole = bool(counts) and 0 < counts['texts'] == counts['texts_kept']
    copied = 'not read' if counts is None else 'no text in the file' if not counts['texts'] else 'every word' if whole else f'all but {counts["texts"] - counts["texts_kept"]}'
    statements = ', '.join(many(kinds[kind], word) for kind, word in (('requirement', 'rule'), ('procedure_step', 'step'), ('parameter_value', 'value'), ('decision', 'decision'), ('table', 'table')) if kinds[kind])
    outline = many(kinds['message'], 'message') if kinds['message'] else many(kinds['section'], 'section')
    by = lambda who: 'corrected by you' if edited else who
    step = lambda name, who, done, said: {'id': name.lower(), 'label': name, 'by': who, 'state': 'done' if done else 'look', 'said': said}
    return [
        step('Sort', 'simple rule', sorted_as['sure'], (sorted_as['kind'].lower() or 'kind not known') + (f', rev. {revision}' if revision else '')),
        step('Copy', by('program'), whole, copied),
        step('Outline', by('program'), kinds['section'] or kinds['message'], outline),
        step('Statements', by(finder or 'simple rule'), statements, statements or 'none found'),
        step('Connect', 'simple rule', names, many(len(names), 'name') + ' found' if names else 'no names found'),
        step('Check', 'program', not found, many(len(found), 'gap') if found else 'no gaps'),
    ]


def _parts(parsed: dict) -> list[str]:
    """The part numbers a list in this document gives: what stands under a heading such as Part no, in whatever row the heading is."""
    found = []
    for unit in parsed['units']:
        if unit['kind'] != 'table':
            continue
        column = None
        for row in [[str(column) for column in unit.get('columns') or []], *([cell.get('text') or '' for cell in row['cells']] for row in unit.get('rows') or [])]:
            heading = next((index for index, text in enumerate(row) if text.strip().lower() in PART_HEADINGS), None)
            if heading is not None:
                column = heading
            elif column is not None and column < len(row) and re.search(r'\d', row[column]):
                found.append(row[column].strip())
    return list(dict.fromkeys(found))


def _names(parsed: dict, own: str) -> list[dict]:
    """The names of other things in the text: CS-021, ISO 898-1, P-118. What a name is, is known only when a list or a document with that name is here."""
    found: dict[str, dict] = {}
    for unit in parsed['units']:
        if unit['kind'] in PROPOSED | {'message'}:
            continue
        for match in (match for text in texts_of(unit) for match in NAME.finditer(text)):
            name = ' '.join(match.group(0).split())
            if squash(name) != squash(own):
                found.setdefault(name, {'name': name, 'times': 0, 'unit': unit['anchor'], 'where': place_label(unit.get('locator'))})['times'] += 1
    return list(found.values())


def _with_unit(parsed: dict) -> int:
    """Values that carry a unit: typed cells, cells of a column with a unit, limits and quantities."""
    count = 0
    for unit in parsed['units']:
        if unit['kind'] == 'table':
            units = unit.get('column_units') or []
            for row in unit.get('rows') or []:
                for index, cell in enumerate(row['cells']):
                    typed = cell.get('typed') or {}
                    count += bool(typed.get('kind') == 'quantity' and (typed.get('unit') or index < len(units) and units[index]))
        else:
            count += bool(isinstance(unit.get('limit'), dict) and unit['limit'].get('unit') or unit.get('quantity'))
    return count


def _shown(parsed: dict) -> list[dict]:
    """The statements as the right-hand page draws them."""
    rows = []
    for unit in parsed['units'][:UNITS_SHOWN]:
        row = {'anchor': unit['anchor'], 'kind': unit['kind'], 'depth': len(unit.get('path') or []), 'title': unit.get('title') or '', 'text': unit.get('statement') or unit.get('text') or '',
               'where': place_label(unit.get('locator')), 'line': (unit.get('locator') or {}).get('mt_line')}
        if unit['kind'] in PROPOSED:
            row['when'] = [condition['text'] for condition in unit.get('applies') or []]
            row['about'] = unit.get('about') or []
        if unit['kind'] == 'table':
            row['columns'] = [str(column) for column in unit.get('columns') or []]
            row['rows'] = [[cell.get('text') or str(cell.get('expression') or '') for cell in line['cells']] for line in (unit.get('rows') or [])[:originals.SHOWN_ROWS]]
        elif unit['kind'] == 'requirement':
            row['modality'] = unit.get('modality') or ''
        limit = unit.get('limit')
        if unit['kind'] in PROPOSED:
            row['limit'] = f"{limit.get('op', '')} {limit.get('value'):g} {limit.get('unit') or ''}".strip() if isinstance(limit, dict) else ''
        if unit['kind'] == 'parameter_value':
            row['text'], row['role'] = ': '.join(texts_of(unit)), unit.get('role') or ''
        elif unit['kind'] == 'decision':
            row['state'] = unit.get('state') or ''
        elif unit['kind'] == 'message':
            row['header'] = {key: (unit.get('header') or {}).get(key) or '' for key in ('from', 'to', 'cc', 'date')}
        rows.append(row)
    return rows


# ----- the whole trial -----

def translate(raw: Raw, pages: list | None, ask=None, model: str = '') -> tuple[str, dict, str, list[str], dict | None]:
    """(MT source, how the file was sorted, the revision found, notes, what the agent said). `ask` puts Claude in the place of the simple rules."""
    adapter = PdfAdapter() if Path(raw.name).suffix.lower() == '.pdf' else registry.find(raw.name) or registry.RECORD
    try:
        outline = adapter.translate(raw)
    except ValueError:
        raise
    except Exception as error:   # a file the reader cannot read at all is reported as such, not as a crash
        raise ValueError(f'{raw.name} could not be read as {adapter.label.lower() or adapter.id}: {error}') from error
    words = ' \n '.join(piece['text'] for _, piece in pieces_of(pages or []) if piece.get('text') and piece['kind'] != 'picture')
    sorted_as, (number, revision), notes = sort(raw.name, words), _identity(raw.name, words), list(outline.notes)
    container = outline.container
    if container['profile'] == 'conv':
        revision = ''
    else:
        if number:
            container['id'] = number
            notes = [note for note in notes if 'was guessed from the file name' not in note]
        if revision:
            container['revision'] = revision
        if sorted_as['sure']:
            container['profile'], container['genre'] = next((profile, genre) for kind, profile, genre, _ in KINDS if kind == sorted_as['kind'])
    told = statement_agent.apply(outline.blocks, ask) if ask else None
    if not ask:
        interpret.apply(outline.blocks, conversation=container['profile'] == 'conv')
    verify_blocks(outline.blocks, adapter, raw)
    holder = next((block['children'] for block in outline.blocks if block['kind'] == 'message'), outline.blocks)
    for item in outline.attachments:
        holder.append({'kind': 'attachment', 'name': item['name'], 'file': f'attachments/{item["name"]}', 'type': item['type'], 'bytes': len(item['data']),
                       'sha256': hashlib.sha256(item['data']).hexdigest(), 'locator': {}})
    name = _class_name(container['title'] if container['profile'] == 'conv' else _slug(Path(raw.name).stem))
    source = render_document(name, outline, native=raw.name, sha256=hashlib.sha256(raw.data).hexdigest(), mode='archive',
                             pipeline=(adapter.pipeline or adapter.id) + (f', statements by {model}' if ask else ''))
    return source, sorted_as, revision, notes, told


def _agent(told: dict, model: str, parsed: dict) -> dict:
    """What the agent did, for the page: the model, what it cost, and what a person should look at, each with the statement or paragraph it is about."""
    def at(quote):
        return next((unit['anchor'] for unit in parsed['units'] if unit['kind'] in statement_agent.PLAIN and quote and quote in statement_agent.plain(unit.get('text'))), '')
    look = [{'title': 'Two places disagree', 'text': f'{row["what"]} “{row["first"]}” and “{row["second"]}”', 'unit': at(row['first'])} for row in told['disagreements']]
    look += [{'title': 'A tolerance or two limits: MT keeps only one limit, so none is written', 'text': f'“{row["quote"]}”', 'unit': at(row['quote'])} for row in told['two_limits']]
    look += [{'title': f'Left off, because the file does not say it there: {row["what"]}', 'text': f'“{row["quote"]}”', 'unit': at(row['quote'])} for row in told['left_off']]
    look += [{'title': 'Refused', 'text': f'“{row["quote"]}” {row["why"]}', 'unit': at(row['quote'])} for row in told['refused']]
    return {'model': model, 'label': statement_agent.label_of(model), 'found': told['found'], 'refused': len(told['refused']), 'parts': told['parts'], 'look': look,
            'tokens': told['tokens_in'] + told['tokens_out'], 'dollars': statement_agent.cost(model, told['tokens_in'], told['tokens_out'])}


def run(filename: str, data: bytes, source: str | None = None, ask=None, model: str = '') -> dict:
    """Try one file. With `source`, the MT text a person corrected is counted against the original instead of the program's own. With `ask`
    (statement_agent.claude), Claude finds the statements; without it nothing leaves this computer."""
    from mtstudio.documents.trial_gaps import find_gaps   # it counts with the functions above
    name = Path(filename or '').name
    if not name or not data or len(data) > MAX_BYTES:
        raise ValueError('Try a file of up to 6 MB.')
    raw = Raw(name, data)
    pages = originals.read(raw)
    made, sorted_as, revision, notes, told = translate(raw, pages, ask, model)
    edited = source is not None and source.replace('\r\n', '\n') != made
    text = source if edited else made
    try:
        parsed = parse_document(text)
    except DocumentError as error:
        raise ValueError(f'MT cannot read this text: {error}') from error
    counts = compare(pages, parsed) if pages is not None else None
    finder = statement_agent.label_of(model) if ask else ''
    found = find_gaps(pages, parsed, counts, sorted_as, notes, finder)
    own = str(parsed['descriptor'].get('id') or '')
    names = _names(parsed, own)
    shown = {**{key: value for key, value in counts.items() if key != 'lost_numbers'}, 'with_unit': _with_unit(parsed)} if counts else None
    return {'name': name, 'sorted': sorted_as, 'id': own, 'title': str(parsed['descriptor'].get('title') or ''), 'revision': revision, 'source': text, 'edited': edited, 'original': pages,
            'units': _shown(parsed), 'counts': shown, 'names': names, 'parts': _parts(parsed), 'steps': _steps(sorted_as, revision, counts, parsed, names, found, edited, finder), 'gaps': found,
            'agent': _agent(told, model, parsed) if told else None}
