"""Who uses what in one MT file, by line: the index behind targeted reading (request 41, 2026-12-09).

An agent working on a big part or an assembly should not need the whole file in its context to change one thing. It finds the thing
(an outline, a module name, a parameter), reads the exact lines about it, edits, and checks. This module answers the two questions that
make the reading narrow:

  * users_of(name): the statements that reference a parameter, a module or a `let` value (`inputs.width`, `base.solid`, `railRise`);
  * inputs_of(name): what a module or value is built from: its own statements and the declarations of every name they reference.

The file is split with the language's own section and statement reader (mt_source_document.sections/statements, comments and strings
masked), and the references of each statement come from the MT expression parser (mt_descriptor.Parser `ref` nodes); a statement the
expression parser cannot read (a list comprehension, a for/if block's header) falls back to the identifier paths of its masked text, the
same rule mt_index_extract.reference_paths uses. Every unit keeps its 1-based line span in the file, so the lines shown are the file's
own text and an edit block can copy them.

Names: a parameter is referenced as `inputs.x` or `parameters.x` and indexed as `x`; `steps.m.port` (an output line, a check) is
indexed as `m`; anything else by the first word of its path. Only names the file defines count as references, so a loop variable or a
function name is not reported.
"""
from __future__ import annotations

import re

from mtstudio.language.mt_source_document import closing, mask, sections, statements

MODULE = re.compile(r'^\s*module\s+([\w.]+(?:\s*<[^>]*>)?)\s+([A-Za-z_]\w*)\s*;\s*$', re.S)
BINDING = re.compile(r'^\s*([A-Za-z_]\w*)\.([A-Za-z_]\w*)\s*=\s*(.+?)\s*;\s*$', re.S)
LET = re.compile(r'^\s*let\s+(?:[\w.]+(?:\s*<[^>]*>)?\s+)?([A-Za-z_]\w*)\s*=\s*(.+?)\s*;\s*$', re.S)
APPEND = re.compile(r'^\s*append\s+(.+?)\s+to\s+([A-Za-z_]\w*)\s*;\s*$', re.S)
PARAMETER = re.compile(r'^\s*parameter\s+[\w.]+(?:\s*<[^>]*>)?\s+([A-Za-z_]\w*)\b(.*);\s*$', re.S)
BLOCK = re.compile(r'^\s*(for|if)\b')
PATH = re.compile(r'\b[A-Za-z_]\w*(?:\s*\.\s*[A-Za-z_]\w*)*')
SCOPES = {'inputs', 'configuration', 'parameters'}


def _parsed_paths(expression: str) -> list[list[str]] | None:
    """The reference paths of one expression from the MT parser, or None when the parser cannot read it."""
    from mtstudio.language.mt_descriptor import DescriptorError, Parser
    try:
        tree = Parser(expression).expression()
    except (DescriptorError, IndexError, ValueError, KeyError, TypeError):
        return None
    found = []

    def walk(node):
        if isinstance(node, list):
            for item in node:
                walk(item)
        elif isinstance(node, dict):
            if node.get('kind') == 'ref' and isinstance(node.get('path'), list):
                found.append([str(part) for part in node['path']])
            for value in node.values():
                if isinstance(value, (dict, list)):
                    walk(value)
    walk(tree)
    return found


def _text_paths(text: str) -> list[list[str]]:
    """Identifier paths of masked text: comments and strings are blanked first, so a word inside them is not a reference."""
    try:
        clean = mask(text)
    except ValueError:
        clean = text
    return [re.sub(r'\s+', '', match.group()).split('.') for match in PATH.finditer(clean)]


def _name(path: list[str]) -> str:
    if len(path) >= 2 and path[0] in SCOPES:
        return path[1]
    if len(path) >= 2 and path[0] in ('steps', 'algorithm'):
        return path[1]
    return path[0]


def _refs(expression: str) -> set[str]:
    paths = _parsed_paths(expression)
    if paths is None:
        paths = _text_paths(expression)
    return {_name(path) for path in paths if path}


def _line_of(text: str, offset: int) -> int:
    return text.count('\n', 0, offset) + 1


class ReferenceIndex:
    """The units of one MT file (statements, with block statements split into their header and inner statements), each with the
    lines it spans, the names it defines and the names it references."""

    def __init__(self, source: str):
        self.source = source.replace('\r\n', '\n')
        self.units: list[dict] = []
        self.parameters: dict[str, int] = {}   # parameter name -> its declaration line
        self.modules: dict[str, dict] = {}     # module name -> {'class', 'line'}
        self.lets: dict[str, int] = {}         # let name -> its line
        for row in sections(self.source):      # ValueError for a file that cannot be split: the caller says so
            if row['name'] in ('algorithm', 'configuration', 'methodSignature', 'collections', 'components', 'expressions'):
                self._statements(row['body'], row['open'] + 1, row['name'])
        self.defined = set(self.parameters) | set(self.modules) | set(self.lets)
        for unit in self.units:
            unit['refs'] = {name for name in unit['refs'] if name in self.defined and name not in unit['defines']}

    # ---- reading ---------------------------------------------------------------------------------------------------------------
    def _statements(self, body: str, offset: int, section: str):
        try:
            rows = statements(body)
        except ValueError:
            return
        position = 0
        for text in rows:
            start = offset + position
            position += len(text)
            stripped = re.sub(r'^(\s*//[^\n]*\n)+', '', text)   # a comment above a statement belongs to its neighbours, not to it
            at = start + len(text) - len(stripped)   # where the statement itself starts
            begin = at + len(stripped) - len(stripped.lstrip())
            if not stripped.strip():
                continue
            if BLOCK.match(stripped):
                self._block(stripped, at, section)
                continue
            self._unit(stripped.strip(), begin, section)

    def _block(self, text: str, offset: int, section: str):
        """A for/if block: each header (`for each i in range(n)`, `if a > b`, `else`) is a unit of its own, and its body is read as
        statements."""
        try:
            clean = mask(text)
        except ValueError:
            clean = text
        position = 0
        while True:
            opened = clean.find('{', position)
            if opened < 0:
                break
            header = text[position:opened]
            if header.strip():
                at = offset + position + (len(header) - len(header.lstrip()))
                self._add('block', at, header.strip(), set(), _refs_text(header))
            try:
                end = closing(clean, opened)
            except ValueError:
                return
            self._statements(text[opened + 1:end], offset + opened + 1, section)
            position = end + 1

    def _unit(self, text: str, offset: int, section: str):
        if section == 'configuration':
            found = PARAMETER.match(text)
            if found:
                self.parameters.setdefault(found.group(1), _line_of(self.source, offset))
                self._add('parameter', offset, text, {found.group(1)}, _refs_text(found.group(2)))
                return
        found = MODULE.match(text)
        if found:
            self.modules.setdefault(found.group(2), {'class': re.sub(r'\s+', '', found.group(1)), 'line': _line_of(self.source, offset)})
            self._add('module', offset, text, {found.group(2)}, set())
            return
        found = LET.match(text)
        if found:
            self.lets.setdefault(found.group(1), _line_of(self.source, offset))
            self._add('let', offset, text, {found.group(1)}, _refs(found.group(2)))
            return
        found = BINDING.match(text)
        if found and found.group(1) not in SCOPES:
            self._add('binding', offset, text, {found.group(1)}, _refs(found.group(3)))
            return
        found = APPEND.match(text)
        if found:
            self._add('append', offset, text, {found.group(2)}, _refs(found.group(1)))
            return
        self._add('other', offset, text, set(), _refs_text(text))

    def _add(self, kind: str, offset: int, text: str, defines: set, refs: set):
        first = _line_of(self.source, offset)
        self.units.append({'kind': kind, 'first': first, 'last': first + text.count('\n'), 'defines': set(defines), 'refs': set(refs)})

    # ---- questions -------------------------------------------------------------------------------------------------------------
    def kind_of(self, name: str) -> str:
        if name in self.modules:
            return 'module'
        if name in self.parameters:
            return 'parameter'
        if name in self.lets:
            return 'value'
        return ''

    def declaration(self, name: str) -> int | None:
        """The line that declares a name: its parameter line, its module line or its let line."""
        if name in self.modules:
            return self.modules[name]['line']
        return self.parameters.get(name) or self.lets.get(name)

    def users_of(self, name: str) -> tuple[list[dict], list[str]]:
        """(the units that reference name, the names those units define, in file order)."""
        hits = [unit for unit in self.units if name in unit['refs']]
        names = []
        for unit in hits:
            for defined in sorted(unit['defines']):
                if defined not in names and defined != name:
                    names.append(defined)
        return hits, names

    def inputs_of(self, name: str) -> tuple[list[dict], list[str]]:
        """(the units that define name, the names they reference, in the order they are declared)."""
        own = [unit for unit in self.units if name in unit['defines']]
        names = sorted({used for unit in own for used in unit['refs']}, key=lambda used: (self.declaration(used) or 0, used))
        return own, names


def _refs_text(text: str) -> set[str]:
    return {_name(path) for path in _text_paths(text) if path}


def resolve_name(name: str) -> str:
    """The indexed name for what a model may write: `inputs.width` -> width, `steps.base.solid` -> base, `base.solid` -> base."""
    parts = [part for part in re.split(r'\s*\.\s*', (name or '').strip()) if part]
    return _name(parts) if parts else ''
