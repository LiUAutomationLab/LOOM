"""The gaps of a trial (trial.py): what the MT file leaves out or leaves open, each with where it is, for a person to look at.

First what is missing: hidden sheets, comments, text and numbers that were not found. Then what is there but not whole: pictures, formulas, headings, units,
two languages, rules with no condition. All by program; a gap that needs judgement says so and judges nothing.
"""
from __future__ import annotations

import re
from collections import defaultdict

from mtstudio.documents import interpret
from mtstudio.documents.adapters.pdf import CAPTION
from mtstudio.documents.trial import MADE_UP, many, pieces_of, place_label, place_of

SWEDISH_RULE = re.compile(r'\b(ska|skall|bör|måste)\b', re.I)
UNIT = r'(Nm|N|kN|mm|µm|kg|g|MPa|bar|°C|%|s|min|h|V|A|W|kW|l/min)'
UNIT_IN_TITLE = re.compile(rf'[(\[]\s*{UNIT}\s*[)\]]|,\s*in\s+{UNIT}(?![\w/])')
LEFT_OUT = {'comment': 'A comment', 'note': 'A footnote', 'header': 'A header or footer', 'quoted': 'A quoted part of an earlier mail', 'attachment': 'An attachment'}


def _gap(title: str, text: str = '', where: dict | None = None, piece: dict | None = None, unit: str = '') -> dict:
    return {'title': title, 'text': text, 'where': place_label(where), 'piece': (piece or {}).get('id', ''), 'unit': unit}


def _short(text: str, limit: int = 110) -> str:
    text = ' '.join((text or '').split())
    return text if len(text) <= limit else text[:limit - 1].rstrip() + '…'


def _left_out(pages: list, counts: dict) -> list[dict]:
    found = []
    for page in (page for page in pages if page.get('hidden')):
        cells = [cell for _, cell in pieces_of([page]) if cell.get('state') in {'missing', 'part'}]
        if cells:
            found.append(_gap(f'The sheet “{page["title"]}” is hidden, and left out', _short(', '.join(cell['text'] for cell in cells)), {'sheet': page['title']}, cells[0]))
    for page, piece in pieces_of(pages):
        if page.get('hidden') or piece.get('state') not in {'missing', 'part'}:
            continue
        said = f'“{_short(piece["text"])}”'
        if piece['kind'] in LEFT_OUT:
            found.append(_gap(f'{LEFT_OUT[piece["kind"]]} is left out', said, piece['where'], piece))
        elif piece['state'] == 'part':
            found.append(_gap('Some words are missing', f'{said} Not found: {", ".join(piece.get("lost", []))}.', piece['where'], piece))
        else:
            found.append(_gap('Not in the MT file', said, piece['where'], piece))
    lost = defaultdict(list)
    for row in counts['lost_numbers']:
        lost[place_label(row['where'])].append(row)
    for rows in lost.values():
        found.append(_gap(f'{many(len(rows), "number")} not found in the MT file', ', '.join(row['number'] for row in rows[:20]), rows[0]['where']))
    return found


def _pictures(pages: list, units: list) -> list[dict]:
    found, waiting = [], [unit for unit in units if unit['kind'] == 'figure']
    for _, piece in pieces_of(pages):
        if piece['kind'] == 'formula':
            found.append(_gap('Formulas have no result in the file, so their cells are empty' if piece.get('empty') else 'Formulas are kept only as their last result', piece['text'], piece['where'], piece))
        if piece['kind'] != 'picture':
            continue
        figure = next((unit for unit in waiting if place_of(unit.get('locator')) == place_of(piece['where'])), None)
        if figure:
            waiting.remove(figure)
            found.append(_gap(f'“{_short(figure["title"], 60)}” has no picture', 'Its caption and words are kept, the drawing is not.', piece['where'], piece, figure['anchor']))
        else:
            found.append(_gap('A picture is left out', '', piece['where'], piece))
    return found


def _tables(units: list) -> list[dict]:
    found, previous = [], None
    for unit in units:
        if unit['kind'] == 'table':
            at = {'where': unit.get('locator'), 'unit': unit['anchor']}
            if sum(bool(re.fullmatch(r'Column \d+', str(column))) for column in unit.get('columns') or []) > 1:
                found.append(_gap(f'The headings of table {unit["anchor"]} are probably wrong', 'Its first line was taken as the headings, and most of that line is empty.', **at))
            caption = previous['text'] if previous and previous['kind'] == 'paragraph' and CAPTION.match(previous.get('text') or '') else ''
            if caption and MADE_UP.match(unit.get('title') or ''):
                found.append(_gap(f'Table {unit["anchor"]} does not carry its caption', f'“{_short(caption, 70)}” stands before it as a paragraph.', **at))
            stated = UNIT_IN_TITLE.search(f'{unit.get("title") or ""} {caption}')
            if stated and not any(unit.get('column_units') or []):
                found.append(_gap(f'The unit of table {unit["anchor"]} is only in its title', f'Its numbers do not know that they are {stated.group(1) or stated.group(2)}.', **at))
        previous = unit
    return found


def _meaning(units: list, finder: str) -> list[dict]:
    found, numbers = [], defaultdict(list)
    for unit in units:
        match = re.match(r'(\d+(?:\.\d+)*)\s+\D', unit.get('title') or '') if unit['kind'] == 'section' else None
        if match:
            numbers[match.group(1)].append(unit)
    twice = [number for number, rows in numbers.items() if len(rows) > 1]
    if twice:
        found.append(_gap(f'{many(len(twice), "section number")} used twice', f'{", ".join(twice[:10])}. Probably two languages side by side. Each is kept as its own text' + (f'; {finder} compared them.' if finder else ', and nobody has compared them.'),
                          unit=numbers[twice[0]][0]['anchor']))
    quoted = {' '.join((unit.get('statement') or unit.get('text') or '').split()) for unit in units if unit['kind'] in {'requirement', 'procedure_step', 'decision'}}
    swedish = [(sentence, unit) for unit in units if unit['kind'] in {'paragraph', 'item'} for sentence in interpret.sentences(unit.get('text') or '')
               if SWEDISH_RULE.search(sentence) and not interpret.MODAL.search(sentence) and not any(sentence in text or text in sentence for text in quoted)]
    if swedish:
        found.append(_gap(f'{many(len(swedish), "Swedish sentence")} with “ska” or “bör” not read as rules', f'{finder + " did not list them" if finder else "The simple rule reads only English"}. The first: “{_short(swedish[0][0], 90)}”',
                          swedish[0][1].get('locator'), unit=swedish[0][1]['anchor']))
    rules = [unit for unit in units if unit['kind'] == 'requirement']
    unsaid = [unit for unit in rules if not unit.get('applies') and not unit.get('conditions')]
    if unsaid:
        found.append(_gap(f'{len(unsaid)} of {many(len(rules), "rule")} {"does" if len(unsaid) == 1 else "do"} not say when {"it applies" if len(unsaid) == 1 else "they apply"}', f'{finder} found no condition for them in the file.' if finder else 'To say it needs an agent or a person.', unit=unsaid[0]['anchor']))
    return found


def find_gaps(pages: list | None, parsed: dict, counts: dict | None, sorted_as: dict, notes: list, finder: str = '') -> list[dict]:
    if pages is None:
        return [_gap('Nothing here can read this kind of file', 'An import would store it with a record of what it is, and no text.')]
    units = parsed['units']
    found = [*_left_out(pages, counts), *_pictures(pages, units), *_tables(units), *_meaning(units, finder)]
    if not sorted_as['sure']:
        found.append(_gap('What kind of document this is, is a guess' if sorted_as['kind'] else 'What kind of document this is, is not known',
                          f'The words that spoke for it: {", ".join(sorted_as["because"])}.' if sorted_as['because'] else ''))
    return found + [_gap(note) for note in notes]
