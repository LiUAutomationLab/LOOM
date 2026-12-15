"""What the cells of a table point at (docs/architecture/MT_DOCUMENTS.md §14.8): a cell is written as on paper, and the names in it are found.

  a document   `DRW-1120`, or exactly `DRW-1120@B`, `CS-014#T-1`, `CS-014#T-1[M8, Dry]`
  a rule, a table, a figure   `R-1, R-2` of this document, `CS-014 R-4.2` of another one
  a part       `P-118`, when a parts list of the project has it: a document of profile `list` with a column headed Part no

A name is a link only when what it names exists, so a word that only looks like a number of something (`W-07`) stays a word. The exception is a
reference written out with `#` or `@` after the id of a document that is held: that is meant as a link, and is flagged when it leads nowhere.
"""
from __future__ import annotations

import re
from pathlib import Path

PART_HEADINGS = {'part no', 'part number', 'part nr', 'part'}
EDGE, END = r'(?<![A-Za-z0-9_#@-])', r'(?![A-Za-z0-9_]|[-.]\w)'
ANCHOR = r'[A-Za-z]{1,4}-\d+(?:\.\d+)*[a-z]?'
EXACT = r'(?P<exact>(?:@[A-Za-z0-9]+)?(?:#[A-Za-z0-9][\w.-]*\w|#\w)?(?:(?<=\w)\[[^\[\]]+\])?)'


def _pattern(names, tail: str = '') -> re.Pattern | None:
    words = sorted(set(names), key=len, reverse=True)
    return re.compile(rf"{EDGE}(?P<name>{'|'.join(r'[ ]+'.join(re.escape(part) for part in word.split()) for word in words)}){tail}{END}", re.I) if words else None


def _text(cell: dict) -> str:
    return '' if cell.get('value') else str(cell.get('text') or '')


def part_rows(index) -> dict[str, list[dict]]:
    """Part number -> where a parts list has it. Only the latest revision of a list counts."""
    from mtstudio.documents.links import id_key, ref_text
    found: dict[str, list[dict]] = {}
    for paths in index.by_id.values():
        doc = index.docs[paths[-1]]
        if doc['parsed']['descriptor'].get('profile') != 'list':
            continue
        for unit in doc['parsed']['units']:
            names = [id_key(name).rstrip('.') for name in (unit.get('column_names') or unit.get('columns') or [])] if unit['kind'] == 'table' else []
            column = next((i for i, name in enumerate(names) if name in PART_HEADINGS), None)
            if column is None:
                continue
            called = next((i for i, name in enumerate(names) if name in {'name', 'description', 'title'}), None)
            for row in unit.get('rows', []):
                number = _text(row['cells'][column]).strip()
                if not re.search(r'\d', number) or len(number) < 3 or number.isdigit():   # 12 would be found in every other cell
                    continue
                title = _text(row['cells'][called]).strip() if called is not None else ''
                found.setdefault(id_key(number), []).append({
                    'type': 'unit', 'path': doc['path'], 'anchor': unit['anchor'], 'part': number, 'title': f'{number}: {title}' if title else number,
                    'ref': f"{ref_text(doc['ref'], unit['anchor'])}[{str(row['cells'][0].get('text') or number)}]"})
    return found


class Finder:
    """The names that can be written in a cell, gathered once for an index."""

    def __init__(self, index):
        self.index, self.parts = index, part_rows(index)
        self.documents = _pattern((doc['id'] for doc in index.docs.values() if len(doc['id']) >= 4), EXACT)
        self.part_numbers = _pattern(row['part'] for rows in self.parts.values() for row in rows)
        self.places = re.compile(rf'(?<![A-Za-z0-9_@.-])(?P<hash>#)?(?P<name>{ANCHOR}){END}')

    def _document(self, ref: str) -> tuple[dict, str, str]:
        """(target, status, note) of a document or a place in one."""
        from mtstudio.documents.links import ref_text
        found = self.index.resolve(ref)
        if found['status'] != 'resolved':
            return {'type': 'unit', 'ref': ref, 'title': ref}, 'dangling', found['message']
        target = {key: found['document'][key] for key in ('path', 'ref', 'title')}
        if not found['unit']:
            return {'type': 'doc', **target}, 'mentioned', ''
        return self._place(target['path'], found['unit']['anchor'], ref_text(target['ref'], found['unit']['anchor']), found['value']), 'mentioned', ''

    def _place(self, path: str, anchor: str, ref: str | None = None, value: str | None = None) -> dict:
        unit, doc = self.index.unit_of(path, anchor), self.index.docs[path]
        title = unit.get('title') or unit.get('text') or ''
        return {'type': 'unit', 'path': path, 'anchor': unit['anchor'], 'ref': ref or f"{doc['ref']}#{unit['anchor']}", 'title': f'{title}: {value}' if value else title}

    def things(self, name: str) -> list[dict]:
        """What `about "<name>"` means: a part of a parts list (every list that has it), a document or a place in one, or a model or a parameter of one. Empty when nothing has the name."""
        from mtstudio.documents.links import _element_names, id_key
        if rows := self.parts.get(id_key(name)):
            return rows
        target, status, _ = self._document(name)
        if status != 'dangling':
            return [target]
        stem, _, element = name.partition('.')
        found = []
        for model in self.index.models:
            if Path(model).stem != stem:
                continue
            if not element:
                found.append({'type': 'model', 'path': model, 'ref': stem, 'title': stem})
            elif info := _element_names(self.index.root, model).get(element):
                found.append({'type': 'element', 'path': model, 'name': element, 'ref': name, 'title': name, 'element': info['kind']})
        return found

    def in_text(self, doc: dict, unit: dict, text: str) -> list[dict]:
        """Every name in one cell, in order: {'text', 'target', 'status', 'note'}."""
        from mtstudio.documents.links import id_key
        taken, found = [], []

        def add(start, end, target, status='mentioned', note=''):
            taken.append((start, end))
            if target and not (target.get('path') == doc['path'] and target.get('anchor') == unit['anchor']):   # a table does not point at itself
                found.append((start, {'text': text[start:end], 'target': target, 'status': status, 'note': note}))

        free = lambda start, end: all(end <= a or start >= b for a, b in taken)
        named = []
        for match in self.documents.finditer(text) if self.documents else ():
            exact = match.group('exact')
            if not exact and id_key(match.group('name')) == id_key(doc['id']):
                taken.append(match.span())
                continue
            add(*match.span(), *self._document(match.group(0)))
            if not exact:
                named.append((match.end(), self.index.docs[self.index.by_id[id_key(match.group('name'))][-1]]))
        for match in self.part_numbers.finditer(text) if self.part_numbers else ():
            rows = self.parts[id_key(match.group('name'))]
            if free(*match.span()):
                own = [row for row in rows if row['path'] == doc['path']] or rows
                for row in own:   # the same part in several lists: every list is a link
                    add(*match.span(), row)
        for match in self.places.finditer(text):
            if not free(*match.span()):
                continue
            anchor = match.group('name')
            here = self.index.unit_of(doc['path'], anchor)
            before = next(((text[end:match.start()], other) for end, other in reversed(named) if end <= match.start()), None)
            there = before and self.index.unit_of(before[1]['path'], anchor)
            if before and not before[0].strip():   # `CS-014 R-4.2`: the rule of that document, never one of this document
                here = None
            elif before and before[0].strip() != ',':
                there = None
            if here and there:
                continue   # `CS-014, R-1` where both documents have an R-1: a person must say which
            if here or there:
                add(*match.span(), self._place(doc['path'] if here else before[1]['path'], anchor))
        return [row for _, row in sorted(found, key=lambda pair: pair[0])]

    def in_table(self, doc: dict, unit: dict) -> list[dict]:
        """Every name in the cells of one table, each with its row and column (counted from 0) and the heading of the column."""
        rows = unit.get('rows') or []
        joined = '\n'.join(_text(cell) for row in rows for cell in row['cells'])
        if not any(pattern and pattern.search(joined) for pattern in (self.documents, self.part_numbers, self.places)):
            return []
        columns = unit.get('column_names') or unit.get('columns') or []
        return [{'row': r, 'column': c, 'heading': columns[c] if c < len(columns) else '', 'key': _text(row['cells'][0]) or str(row['cells'][0].get('text') or ''), **hit}
                for r, row in enumerate(rows) for c, cell in enumerate(row['cells']) if _text(cell) for hit in self.in_text(doc, unit, _text(cell))]


def of_document(index, path: str) -> list[dict]:
    """The links in the cells of one document, for the page: anchor of the table, row, column, the words, and where they lead."""
    doc = index.docs.get(path)
    if not doc:
        return []
    return [{'anchor': unit['anchor'], **hit} for unit in doc['parsed']['units'] if unit['kind'] == 'table' for hit in index.cells.in_table(doc, unit)]
