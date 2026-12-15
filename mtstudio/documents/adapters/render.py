"""Write an outline as an MT document. This is the only place that knows how an imported document looks in MT.

Block kinds an adapter or the interpreter may produce (all are dicts with `kind`):

    section      title, children, locator
    paragraph    text, locator, confidence
    item         text, locator           (inside a list)
    list         children
    table        columns, rows [{cells: [str], locator, confidence}], title, locator
    figure       title, source, locator
    message      header {from, to, cc, date, messageId, inReplyTo, references, subject, file, sha256}, children, locator
    attachment   name, file, type, bytes, sha256, locator
    requirement  modality, title, statement, limit, native, locator, confidence     (proposed by interpret.py)
    decision     text, limit, quotes, locator, confidence                            (proposed by interpret.py)
    step         text, locator, confidence                                           (proposed by statement_agent.py)
    value        role, title, text, limit, locator, confidence                         (proposed by statement_agent.py)

A requirement, decision, step or value may also carry `applies` (conditions, as the document words them) and `about` (names), and a decision its `state`.

Every text from outside goes inside an MT string (json.dumps), so it is data: it cannot open a section, end a block or run anything.
"""
from __future__ import annotations

import json
import re
from datetime import date

from mtstudio.documents.adapters.base import Outline

PREFIX = {'message': 'M', 'requirement': 'E', 'decision': 'D', 'table': 'T', 'figure': 'F', 'attachment': 'A', 'step': 'S', 'value': 'V'}


def mt(text) -> str:
    return json.dumps(str(text), ensure_ascii=False)


class Anchors:
    """Hands out anchors that are unique in one document: native ones when the source had them, M-1, E-2, T-1 otherwise."""

    def __init__(self, used=()):
        self.used = set(used)
        self.counters: dict[str, int] = {}
        for anchor in self.used:
            match = re.fullmatch(r'([A-Z]+)-(\d+)', anchor)
            if match:
                self.counters[match.group(1)] = max(self.counters.get(match.group(1), 0), int(match.group(2)))

    def take(self, prefix: str, wanted: str | None = None) -> str:
        if wanted and re.fullmatch(r'[A-Za-z][A-Za-z0-9]*(?:[-.][A-Za-z0-9]+)*', wanted) and wanted not in self.used:
            self.used.add(wanted)
            return wanted
        number = self.counters.get(prefix, 0) + 1
        while f'{prefix}-{number}' in self.used:
            number += 1
        self.counters[prefix] = number
        self.used.add(f'{prefix}-{number}')
        return f'{prefix}-{number}'


def locator_text(locator: dict | None) -> str:
    parts = []
    for key in ('page', 'line', 'sheet', 'cell', 'message', 'paragraph'):
        if locator and locator.get(key) not in (None, ''):
            value = locator[key]
            parts.append(f'{key} {mt(value) if isinstance(value, str) else value}')
    return ' at ' + ' '.join(parts) if parts else ''


def _tail(block: dict) -> str:
    return f"{locator_text(block.get('locator'))} confidence {block.get('confidence', 0.9):g} review {block.get('review', 'extracted')}"


def _limit(limit: dict | None) -> str:
    return f" limit {limit['op']} {limit['value']:g} {limit['unit']}".rstrip() if limit else ''


def _says(block: dict) -> list[str]:
    """What a statement is said about, and when it holds."""
    about = [f"about {', '.join(map(mt, block['about']))}"] if block.get('about') else []
    return about + [f'applies when {mt(condition)}' for condition in block.get('applies') or []]


class Writer:
    def __init__(self, anchors: Anchors, depth: int = 2):
        self.anchors, self.depth, self.lines = anchors, depth, []

    def add(self, text: str):
        self.lines.append('  ' * self.depth + text)

    def open(self, text: str):
        self.add(text + ' {')
        self.depth += 1

    def close(self):
        self.depth -= 1
        self.add('}')

    def blocks(self, blocks: list, message: str | None = None):
        for block in blocks:
            getattr(self, 'do_' + block['kind'])(block, message)

    def do_section(self, block, message):
        self.open(f"section {mt(block['title'])}{locator_text(block.get('locator'))} review extracted")
        self.blocks(block['children'], message)
        self.close()

    def do_paragraph(self, block, message):
        self.add(f"paragraph {mt(block['text'])}{_tail(block)};")

    def do_item(self, block, message):
        self.add(f"item {mt(block['text'])}{_tail(block)};")

    def do_list(self, block, message):
        self.open('list')
        self.blocks(block['children'], message)
        self.close()

    def do_figure(self, block, message):
        anchor = self.anchors.take('F')
        self.add(f"figure {anchor} {mt(block['title'] or 'Figure')} from {mt(block['source'])}{locator_text(block.get('locator'))} review extracted;")

    def do_table(self, block, message):
        anchor = self.anchors.take('T')
        self.open(f"table {anchor} {mt(block.get('title') or 'Table ' + anchor.split('-')[-1])}{locator_text(block.get('locator'))}")
        self.add('columns ' + ', '.join(mt(column) for column in block['columns']) + ';')
        for row in block['rows']:
            self.add('row ' + ', '.join(mt(cell) for cell in row['cells']) + _tail(row) + ';')
        self.close()

    def do_requirement(self, block, message):
        anchor = self.anchors.take('E', block.get('native'))
        parts = [f"statement {mt(block['statement'])}"]
        if block.get('limit'):
            parts.append(_limit(block['limit']).strip())
        if locator_text(block.get('locator')):
            parts.append(locator_text(block['locator']).strip())
        if block.get('default'):
            parts.append('default')
        parts += _says(block)
        parts += [f"confidence {block['confidence']:g}", f"review {block.get('review', 'extracted')}"]
        self.add(f"requirement {anchor} {block['modality']} {mt(block['title'])} {{ {'; '.join(parts)}; }}")

    def do_decision(self, block, message):
        anchor = self.anchors.take('D')
        quotes = f' quotes {message}' if message and block.get('quotes') else ''
        self.add(f"decision {anchor} {block.get('state', 'proposed')} {mt(block['text'])}{quotes}{_limit(block.get('limit'))}{_tail(block)}{''.join(' ' + said for said in _says(block))};")

    def do_step(self, block, message):
        self.add(f"step {self.anchors.take('S')} {mt(block['text'])}{_tail(block)}{''.join(' ' + said for said in _says(block))};")

    def do_value(self, block, message):
        self.add(f"value {self.anchors.take('V')} {block['role']} {mt(block['title'])} {mt(block['text'])}{_limit(block.get('limit'))}{_tail(block)}{''.join(' ' + said for said in _says(block))};")

    def do_attachment(self, block, message):
        anchor = self.anchors.take('A')
        self.add(f"attachment {anchor} {mt(block['name'])} file {mt(block['file'])} type {mt(block.get('type') or 'application/octet-stream')} "
                 f"bytes {int(block.get('bytes') or 0)} sha256 {mt(block.get('sha256') or '')};")

    def do_message(self, block, message):
        anchor = self.anchors.take('M')
        header = ' '.join(f'{key} {mt(value)}' for key, value in block['header'].items() if value)
        self.open(f"message {anchor} {header}".rstrip() + locator_text(block.get('locator')) + ' review extracted')
        self.blocks(block['children'], anchor)
        self.close()


def render_blocks(blocks: list, anchors: Anchors, depth: int = 2) -> list[str]:
    writer = Writer(anchors, depth)
    writer.blocks(blocks)
    return writer.lines


def render_message(block: dict, anchors: Anchors, depth: int = 2) -> list[str]:
    writer = Writer(anchors, depth)
    writer.do_message(block, None)
    return writer.lines


def render_document(name: str, outline: Outline, *, native: str | None, sha256: str | None, mode: str, pipeline: str, extra_source: dict | None = None,
                    anchors: Anchors | None = None) -> str:
    """The whole MT file of a translated document. `native` is the raw file's path beside it, or None for a document that only links."""
    container, today = outline.container, date.today().isoformat()
    anchors = anchors or Anchors()
    source_lines = []
    if native:
        source_lines += [f'    native {mt(native)};', f'    sha256 {mt(sha256 or "")};']
    source_lines.append(f'    mode {mode};')
    for key, value in {**outline.source, **(extra_source or {})}.items():
        if value not in (None, ''):
            source_lines.append(f'    {key} {mt(value)};')
    source_lines.append(f'    extraction {{ pipeline {mt(pipeline)}; version "1"; date {mt(today)}; review extracted; }}')
    descriptor = ['    role Document;', f"    id {mt(container['id'])};", f"    title {mt(container['title'][:200])};", f"    revision {mt(container.get('revision') or 'snapshot')};",
                  f"    status {mt(container.get('status') or 'as-received')};", f"    date {mt(container.get('date') or today)};", f"    profile {container['profile']};",
                  f"    genre {container['genre']};", f"    origin {container.get('origin') or 'external'};", '    contentAuthority native;']
    if container.get('issuer'):
        descriptor.insert(-1, f"    issuer {mt(container['issuer'])};")
    body = render_blocks(outline.blocks, anchors)
    summary = outline.summary or (f"Imported {container['file']} ({pipeline}); not reviewed yet." if container.get('file') else f'Imported with {pipeline}; not reviewed yet.')
    return '\n'.join([f"MT {name} {{", '  descriptor {', *descriptor, '  }', '  source {', *source_lines, '  }',
                      f'  about {{ summary {mt(summary)}; }}', '  document {', *body, '  }', '}', ''])
