"""Parse an MT document into a container (its descriptor fields), an object of interest, a source, and an ordered tree of units.

The grammar is the MT grammar: the same tokens, strings, numbers with units and expressions as a model. A document adds its own
sections (`about`, `source`, `document`) and its own block statements (section, paragraph, requirement, table, message, ...).
Every block becomes a *unit* in the document unit envelope: an anchor, a kind, its text, qualifiers (modality, statement type,
quantity), a locator and, for imported content, a confidence and a review state.

The parser refuses the sections that make a model run (algorithm, geometry, ...), so a document can never execute anything.
"""
from __future__ import annotations

import json
import re
from datetime import date

from mtstudio.documents import formulas, looks, table_checks, tables
from mtstudio.harness import units as harness_units
from mtstudio.language.mt_descriptor import DescriptorError, Parser, literal, read_to_the_end

ROLE = 'Document'
SECTIONS = ('descriptor', 'about', 'requires', 'source', 'languages', 'revisions', 'approvals', 'document')
APPROVAL_ROLES = ('prepared', 'reviewed', 'checked', 'approved')   # who signed for what, in this order on the page (DOC-088)
OLD_SECTIONS = ('naturalLanguage',)      # its summary is written in `about` since 2026-12-14; still read
# a drawing (profile draw) carries its sheet in these blocks; mtstudio.language.mt_drawing reads them (MT_DRAWINGS.md)
LANGUAGE_CODE = re.compile(r'^[a-z]{2,3}(-[A-Za-z0-9]{2,8})?$')
DRAWING_SECTIONS = ('sheet', 'part', 'views', 'notes', 'annotations', 'tables')
PROFILES = ('norm', 'proc', 'narr', 'form', 'conv', 'list', 'worksheet', 'calc', 'draw', 'model', 'bundle')
# The block keywords Parser.block reads. Each is the short form of a block class in Standard Library/Documents
# (its descriptor `keyword`), and each profile is a class in Documents/07Profiles (its descriptor `profile`);
# tests/test_library_foundations.py keeps the two in step (LIBRARY_ROOTS.md section 3.4).
BLOCK_KEYWORDS = ('section', 'procedure', 'clause', 'paragraph', 'note', 'caution', 'warning', 'item', 'list', 'step',
                  'requirement', 'assumption', 'value', 'table', 'figure', 'message', 'decision', 'attachment', 'identity',
                  'equation', 'quote', 'footnote', 'contents', 'pagebreak', 'titlepage', 'code')   # the last seven: DOC-087, DOC-089
# Whether two names mean the same thing (SPS2027 gap: identity states). `identity I-1 candidate "CL-4 plate" same "CL4-P02";`
# candidate: may be the same, not yet shown; resolved: shown to be the same; rejected: shown to be different things.
# A resolved or rejected identity says how it is known: `basis "same drawing number and revision"`.
IDENTITY_STATES = ('candidate', 'resolved', 'rejected')
# What a decision may say about the act that made it (SPS2027 gap: the authority of an act and three separate dates).
# `decision D-1 accepted "..." authority "Change board" signed "2026-10-10" effective "2026-10-15" recorded "2026-10-11";`
# signed is when the person with authority decided, effective when it takes effect, recorded when it was entered here.
# These are the parameters of Documents.Acts.Act (tests/test_library_foundations.py keeps them in step).
ACT_FIELDS = ('authority', 'signed', 'effective', 'recorded')
# The words that may follow each block, before its ; or { (DOC-032): the parser reads exactly these, and the grammar guide
# (mtstudio/language/document_grammar.py, docs/architecture/MT_DOCUMENT_GRAMMAR.md) prints this table.
_TAIL = frozenset({'at', 'confidence', 'review', 'applies'})
_SAYS = _TAIL | {'about'}     # a block that says something: it can name the thing it says it about
BLOCK_WORDS = {
    **dict.fromkeys(('section', 'clause', 'procedure'), _TAIL),
    **dict.fromkeys(('paragraph', 'note', 'caution', 'warning', 'item'), _SAYS | {'quotes'}),
    'step': _SAYS | {'controls', 'when'},
    'requirement': _SAYS | {'by', 'when', 'verify', 'derivedFrom', 'limit', 'binds', 'default'},
    'assumption': _SAYS,
    'value': _SAYS | {'from', 'on', 'verifies', 'binds', 'limit', 'default'},
    'table': _SAYS | {'from'},
    'figure': _SAYS | {'from'},
    'decision': _SAYS | {'quotes', 'limit'} | set(ACT_FIELDS),
    'message': _TAIL,
    'attachment': _TAIL,
    'identity': _TAIL | {'basis', 'authority', 'quotes'},
    'equation': _SAYS,
    'quote': _SAYS | {'source', 'quotes'},
    'footnote': _TAIL,
    'contents': frozenset(),
    'pagebreak': frozenset(),
    'titlepage': frozenset(),
    'code': _TAIL | {'language'},
}
ACT_DATES = ('signed', 'effective', 'recorded')
# The unit kind a keyword makes, where it is not the keyword itself.
KEYWORD_OF_UNIT_KIND = {'statement': 'assumption', 'parameter_value': 'value', 'procedure_step': 'step'}   # the unit kind, and the keyword its class in Standard Library/Documents is found by
GENRES = ('specification', 'procedure', 'report', 'record', 'plan', 'policy', 'description', 'correspondence', 'request', 'model', 'dataset')
STATUSES = ('draft', 'in-review', 'released', 'superseded', 'withdrawn', 'as-received', 'archived', 'live')
ORIGINS = ('internal', 'supplier', 'customer', 'external')
REVIEW_STATES = ('extracted', 'reviewed', 'trusted', 'rejected')
MODALITIES = {'shall': 'must', 'must': 'must', 'should': 'should', 'may': 'nice', 'can': 'nice'}
STATEMENT_OF_MODALITY = {'shall': 'requirement', 'must': 'requirement', 'should': 'recommendation', 'may': 'permission', 'can': 'permission'}
VERIFY_METHODS = ('analysis', 'test', 'inspection', 'review', 'demonstration')
VALUE_ROLES = {'computed': 'nominal-value', 'nominal': 'nominal-value', 'cited': 'external-constraint', 'measured': 'measured-value', 'asserted': 'observation'}
DECISION_STATES = ('proposed', 'accepted', 'rejected')
COMPARISONS = {'<=', '>=', '<', '>', '=='}
HEADER_KEYS = ('from', 'to', 'cc', 'date', 'messageId', 'inReplyTo', 'references', 'subject', 'file', 'sha256')
LOCATOR_KEYS = {'page', 'line', 'bbox', 'sheet', 'cell', 'message', 'paragraph'}
LEVELS = ('type', 'individual')
ASPECTS = ('function', 'product', 'location')
# Descriptor words that are written in MT without quotes but hold text, e.g. `status in-review` is written `status "in-review"`.
REQUIRED_FIELDS = ('id', 'title', 'profile', 'status')


class DocumentError(DescriptorError):
    pass


class DocumentParser(Parser):
    """The MT parser, with the document's statements. Units after a number may be any unit the harness knows (g, kg, N, MPa, s ...)."""

    def __init__(self, source: str):
        super().__init__(source)
        # The model parser renames `geometry.` to `geometryObjects.`; in a document `geometry.mass` is an evaluator id, so undo it.
        self.tokens = [(kind, self.source[offset:offset + 8], offset) if value == 'geometryObjects' and self.source.startswith('geometry.', offset) else (kind, value, offset)
                       for kind, value, offset in self.tokens]
        self.raw = source
        self.units: list[dict] = []
        self.counters: dict = {}
        self.mark_texts: dict = {}

    def is_unit(self, word: str) -> bool:
        return super().is_unit(word) or (word not in {'', 'count'} and harness_units.known(word))

    # ----- small readers -----

    def line(self, offset: int) -> int:
        return self.source.count('\n', 0, offset) + 1

    def string(self, what: str, lines: bool = False) -> str:
        """A quoted string. A line break inside the quotes is a plain error, not a crash; a `code` block (lines=True) may hold several lines."""
        token = self.take()
        if token[0] != 'string':
            self.fail(f'Expected {what} in double quotes', token[2])
        text = token[1].replace('\r\n', '\n').replace('\t', '\\t')   # a pasted tab is a tab (R2-P30)
        if '\n' in text:
            if not lines:
                self.fail(f'{what[0].upper() + what[1:]} ends at the end of its line: close the quotes there, or write \\n for a new line', token[2])
            text = text.replace('\n', '\\n')
        if lines:   # code is shown as written: a backslash that starts no escape is a backslash, so C:\Users reads (R2-P29)
            text = re.sub(r'\\(?!["\\/bfnrt]|u[0-9a-fA-F]{4})', r'\\\\', text)
        try:
            return json.loads(text)
        except json.JSONDecodeError as error:
            self.fail(f'{what[0].upper() + what[1:]} has a character that is not allowed in quotes ({error.msg.lower()}): '
                      'write \\\\ for a backslash and \\" for a quote', token[2])

    def anchor(self) -> str:
        """An anchor such as R-3.1, T-1, 4.1 or M-2: the tokens written with nothing between them."""
        first = self.take()
        if first[0] not in {'name', 'number'}:
            self.fail('Expected an anchor such as R-1, T-1 or 4.1', first[2])
        text, end = first[1], first[2] + len(first[1])
        while self.index < len(self.tokens):
            token = self.tokens[self.index]
            if token[2] != end or token[0] not in {'name', 'number', 'symbol'} or (token[0] == 'symbol' and token[1] not in {'-', '.'}):
                break
            text += token[1]
            end += len(token[1])
            self.index += 1
        if text.endswith(('-', '.')):
            self.fail(f'The anchor {text!r} ends with {text[-1]!r}', first[2])
        return text

    def joined_words(self, stop: set[str] | None = None) -> str | None:
        """Bare words written together until `;` (or a word in `stop`): `not applicable`, `as-received`. Words are joined with one space; a hyphen written
        without spaces stays a hyphen. None when the next token is not a word, so the caller can read an ordinary value instead."""
        stop = stop or set()
        words, glue, start = [], False, self.index
        while self.index < len(self.tokens):
            kind, value, offset = self.tokens[self.index]
            if value == ';' or value in stop:
                break
            previous_end = self.tokens[self.index - 1][2] + len(self.tokens[self.index - 1][1]) if self.index else 0
            if kind in {'name', 'number'}:
                if glue and words and offset == previous_end:
                    words[-1] += value
                else:
                    words.append(value)
                glue = False
            elif kind == 'symbol' and value == '-' and words and offset == previous_end:
                words[-1] += '-'
                glue = True
            else:
                self.index = start
                return None
            self.index += 1
        if glue or not words:
            self.index = start
            return None
        return ' '.join(words)

    def properties(self) -> dict:
        """The descriptor's `key value;` lines. A bare word with hyphens (`status as-received`, `status in-review`) is text, as the status list itself shows it."""
        self.take('{')
        result = {}
        self.property_spans = {}   # key -> (start, end) of its value in the source: an edit sets a value by place, never by a search that can meet a title (R2-P06)
        while self.peek() != '}':
            key = self.name()
            if key in result:
                self.fail(f"Duplicate property '{key}'")
            start = self.index
            word = self.joined_words()
            if word is not None and '-' in word and ' ' not in word:
                result[key] = {'kind': 'string', 'value': word}
            else:
                self.index = start
                result[key] = self.expression()
            self.property_spans[key] = (self.tokens[start][2], self.tokens[self.index - 1][2] + len(self.tokens[self.index - 1][1]))
            self.take(';')
        self.take('}')
        return result

    def object_name(self) -> str:
        """The name in `object` and `instanceOf`: a string, or bare words joined by dots and hyphens (`PaperPlane`, `Plate.span`, `riscv-isa-manual`)."""
        if self.peek().startswith('"'):
            return self.string('the object')
        first = self.tokens[self.index] if self.index < len(self.tokens) else ('', '', len(self.source))
        if first[0] not in {'name', 'number'}:
            self.fail('Expected the name of the object', first[2])
        return self.anchor()

    def dotted(self) -> str:
        name = self.name()
        while self.peek() == '.':
            self.take('.')
            name += '.' + self.name()
        return name

    def spanned_expression(self) -> tuple[dict, str]:
        """An expression and the text it was written as."""
        start = self.tokens[self.index][2] if self.index < len(self.tokens) else len(self.source)
        expression = self.expression()
        last = self.tokens[self.index - 1]
        return expression, self.raw[start:last[2] + len(last[1])]

    def limit(self) -> dict:
        """`<= 7 g`: what a sentence says about a quantity, without saying which model quantity it is. Used to compare statements."""
        operator = self.take()[1]
        if operator not in COMPARISONS:
            self.fail('A limit starts with <=, >=, <, > or ==')
        expression = self.expression()
        quantity = _quantity(expression)
        if quantity is None:
            self.fail('A limit is an operator and a number, for example `<= 7 g`')
        if quantity['unit'] and not harness_units.known(quantity['unit']):
            self.fail(f"Unknown unit {quantity['unit']!r}")
        return {'op': operator, 'value': quantity['value'], 'unit': quantity['unit']}

    def locator(self) -> dict:
        """`at page 2`, `at page 2 bbox [x0, y0, x1, y1]`, `at line 14`, `at sheet "Sizes" cell "B4"`, `at message "<id>"`."""
        result = {}
        while True:
            key = self.name()
            if key not in LOCATOR_KEYS:
                self.fail(f"A locator is page, line, bbox, sheet, cell, message or paragraph, not '{key}'")
            result[key] = literal(self.expression())
            if self.peek() not in LOCATOR_KEYS:
                return result

    def attributes(self, unit: dict, allowed: set[str]):
        """The optional words after a block, in any order: `at ...`, `confidence 0.9`, `review reviewed`, `by geometry.mass` ..."""
        while self.peek() in allowed:
            key = self.take()[1]
            if key in unit.get('_seen', set()) and key not in {'applies', 'mark'}:   # several conditions may apply, and a line may carry several footnote marks
                self.fail(f"'{key}' is given twice")
            unit.setdefault('_seen', set()).add(key)
            if key == 'at':
                unit['locator'].update(self.locator())
            elif key == 'confidence':
                value = literal(self.expression())
                if not isinstance(value, (int, float)) or not 0 <= value <= 1:
                    self.fail('A confidence is a number from 0 to 1')
                unit['confidence'] = float(value)
            elif key == 'review':
                state = self.name()
                if state not in REVIEW_STATES:
                    self.fail(f'A review state is one of {", ".join(REVIEW_STATES)}')
                unit['review'] = state
            elif key == 'by':
                unit['by'] = self.dotted()
            elif key == 'applies':
                unit.setdefault('applies', []).append(self.condition())
            elif key == 'mark':
                marker = self.label()
                unit.setdefault('marks', []).append(marker)
                if self.peek().startswith('"'):   # the footnote text, written where the marker is first used
                    text = self.string('the footnote text')
                    if self.mark_texts.get(marker, text) != text:
                        self.fail(f'Footnote {marker} already has a text ({self.mark_texts[marker]!r}); write its text once, beside its first use')
                    self.mark_texts.setdefault(marker, text)
            elif key == 'means':
                meaning = None if self.peek().startswith('"') else self.joined_words(self.CELL_TAIL)
                unit['means'] = meaning if meaning is not None else self.label()
            elif key == 'default':
                unit['default'] = True   # holds only where nothing more specific is stated
            elif key == 'about':   # `about "P-118", "P-101-2"`: the things this statement is about, by the names the project gives them
                named = [self.string('the name of the thing, such as "P-118"').strip()]
                while self.peek() == ',':
                    self.take(',')
                    named.append(self.string('the name of the next thing').strip())
                if not all(named):
                    self.fail('about names a thing, such as about "P-118"')
                unit['about'] = list(dict.fromkeys(named))
            elif key in {'when', 'quotes'}:
                unit[key] = self.anchor()
            elif key in {'verifies', 'derivedFrom', 'on'}:
                unit[key] = self.string(f'the reference after {key}')
            elif key == 'from':
                expression, text = self.spanned_expression()
                unit['from'] = expression['value'] if expression.get('kind') == 'string' else text
            elif key == 'controls':
                _, unit['controls'] = self.spanned_expression()
            elif key == 'binds':
                unit['binds'] = self.dotted()
            elif key == 'limit':
                unit['limit'] = self.limit()
            elif key == 'source':
                unit['source'] = self.string('where the quoted words come from, such as "ISO 2768-1, 4.2"')
            elif key == 'language':
                unit['language'] = self.string('the language the code is written in, such as "mt" or "python"')
            elif key == 'basis':
                unit['basis'] = self.string('how it is known, such as "same drawing number and revision"')
            elif key in ACT_FIELDS:
                offset = self.tokens[self.index][2] if self.index < len(self.tokens) else len(self.source)
                value = self.string(f'the {key} ' + ('date, such as "2026-10-10"' if key in ACT_DATES else 'of the act, such as "Change board"'))
                if key in ACT_DATES:
                    try:
                        date.fromisoformat(value)
                        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
                            raise ValueError
                    except ValueError:
                        self.fail(f'{key} is a date written year-month-day, such as "2026-10-10", not "{value}"', offset)
                elif not value.strip():
                    self.fail('authority names who decided, such as "Change board"', offset)
                unit.setdefault('act', {})[key] = value
            elif key == 'verify':
                method = self.name()
                if method not in VERIFY_METHODS:
                    self.fail(f'A verification method is one of {", ".join(VERIFY_METHODS)}')
                unit['verify'] = method

    def condition(self) -> dict:
        """`applies when <comparison> [by evaluator]` or `applies when "a sentence"`: the condition under which a unit holds. A comparison is a requirement's check
        (so the harness judges it: pass means the unit applies, fail that it does not); a sentence cannot be measured, so a person answers it."""
        if self.peek() != 'when':
            self.fail('Write `applies when` and a condition, for example `applies when Plate.span > 0.2 m`')
        self.take('when')
        if self.peek().startswith('"'):
            return {'kind': 'text', 'text': self.string('the condition')}
        expression, text = self.spanned_expression()
        if expression.get('kind') == 'binary' and expression.get('operator') in {'==', '!='}:   # a text fact about the model: `Plate.material == "steel"`
            sides = {expression['left'].get('kind'): expression['left'], expression['right'].get('kind'): expression['right']}
            if 'ref' in sides and 'string' in sides:
                return {'kind': 'equals', 'text': text, 'name': '.'.join(sides['ref']['path']), 'op': expression['operator'], 'value': sides['string']['value']}
        evaluator = None
        if self.peek() == 'by':
            self.take('by')
            evaluator = self.dotted()
        return {'kind': 'check', 'text': text + (f' by {evaluator}' if evaluator else ''), 'check': _compile_check(expression, evaluator, self)}

    # ----- units -----

    def unit(self, kind: str, token_offset: int, path: list[str], anchor: str | None = None, **fields) -> dict:
        number = self.counters[kind] = self.counters.get(kind, 0) + 1
        unit = {'anchor': anchor or f'{kind}-{number}', 'native_anchor': bool(anchor), 'kind': kind, 'path': list(path),
                'text': '', 'title': '', 'locator': {'mt_line': self.line(token_offset)}, 'confidence': 1.0, 'review': None, **fields}
        return unit

    def finish(self, unit: dict, *, terminated: bool = True) -> dict:
        unit.pop('_seen', None)
        if terminated:
            self.take(';')
        self.units.append(unit)
        return unit

    TAIL = set(_TAIL)
    SAYS = set(_SAYS)
    CELL_TAIL = TAIL | {'mark', 'means'}
    TABLE_WORDS = {'columns', 'row', 'axis', 'values', 'cell', 'rest', 'read', 'grid', 'view', 'look', 'check'}

    def blocks(self, path: list[str]) -> list[dict]:
        self.take('{')
        rows = []
        while self.peek() != '}':
            rows.append(self.block(path))
        self.take('}')
        return rows

    def block(self, path: list[str]) -> dict:
        token = self.take()
        keyword, offset = token[1], token[2]
        if token[0] != 'name':
            self.fail(f"Expected a document block such as section, paragraph or requirement, found '{keyword}'", offset)
        if keyword in {'section', 'procedure', 'clause'}:
            anchor = None if self.peek().startswith('"') else self.anchor()
            title = self.string('the section title')
            unit = self.unit(keyword, offset, path, anchor, title=title, text=title, statementType='description')
            self.attributes(unit, BLOCK_WORDS[keyword])
            unit.pop('_seen', None)
            self.units.append(unit)
            unit['children'] = self.blocks([*path, title])
            return unit
        if keyword in {'paragraph', 'note', 'caution', 'warning', 'item'}:
            text = self.string(f'the {keyword} text')
            unit = self.unit(keyword, offset, path, text=text, statementType='description')
            self.attributes(unit, BLOCK_WORDS[keyword])
            return self.finish(unit)
        if keyword in {'equation', 'quote', 'footnote'}:   # DOC-089: a formula as written, quoted words with where they come from, a footnote the text cites as {#F-1}
            anchor = None if self.peek().startswith('"') else self.anchor()
            if keyword == 'footnote' and anchor is None:
                self.fail('A footnote has a name the text cites it by: footnote F-1 "..."; and in the text {#F-1}', offset)
            unit = self.unit(keyword, offset, path, anchor, text=self.string(f'the {keyword} text'), statementType='description')
            self.attributes(unit, BLOCK_WORDS[keyword])
            return self.finish(unit)
        if keyword in {'contents', 'pagebreak'}:   # DOC-087: the table of contents, and a new page on paper
            return self.finish(self.unit(keyword, offset, path, statementType='description'))
        if keyword == 'titlepage':   # DOC-087: a cover page from the descriptor (title, id, revision, status, date, owner), with an optional line under the title
            unit = self.unit(keyword, offset, path, text=self.string('the line under the title') if self.peek().startswith('"') else '', statementType='description')
            return self.finish(unit)
        if keyword == 'code':   # DOC-089: lines of code or a command, shown as written; the quotes may hold several lines
            anchor = None if self.peek().startswith('"') else self.anchor()
            unit = self.unit(keyword, offset, path, anchor, text=self.string('the code', lines=True), statementType='description')
            self.attributes(unit, BLOCK_WORDS[keyword])
            return self.finish(unit)
        if keyword == 'list':
            unit = self.unit('list', offset, path)
            unit.pop('_seen', None)
            self.units.append(unit)
            unit['children'] = self.blocks(path)
            return unit
        if keyword == 'step':
            anchor = self.anchor()
            unit = self.unit('procedure_step', offset, path, anchor, text=self.string('the step text'), statementType='description')
            self.attributes(unit, BLOCK_WORDS['step'])     # `when A-1`: the step belongs to the unit A-1 (a WHEN link, as on a requirement)
            return self.finish(unit)
        if keyword == 'requirement':
            return self.requirement(offset, path)
        if keyword == 'assumption':
            anchor = self.anchor()
            unit = self.unit('statement', offset, path, anchor, text=self.string('the assumption'), statementType='assumption')
            self.attributes(unit, BLOCK_WORDS['assumption'])
            return self.finish(unit)
        if keyword == 'value':
            anchor = self.anchor()
            role = self.name()
            if role not in VALUE_ROLES:
                self.fail(f'A value is one of {", ".join(VALUE_ROLES)}')
            title = self.string('the value title')
            expression, text = self.spanned_expression()
            unit = self.unit('parameter_value', offset, path, anchor, title=title, text=f'{title}: {text}', role=role,
                             statementType=VALUE_ROLES[role], expression=text, quantity=_quantity(expression))
            if unit['quantity'] is None:   # `"18 ± 2 Nm"`: the words of the document, read the way a table cell is
                typed = tables.parse_value(text.strip('"')) if text[:1] == '"' else None
                if typed and typed['kind'] == 'quantity':
                    unit['quantity'] = {'value': typed['value'], 'unit': typed['unit']}
                elif typed:
                    unit['typed'] = typed
            self.attributes(unit, BLOCK_WORDS['value'])
            return self.finish(unit)
        if keyword == 'table':
            return self.table(offset, path)
        if keyword == 'figure':
            anchor = self.anchor()
            caption = self.string('the figure caption')
            unit = self.unit('figure', offset, path, anchor, title=caption, text=caption, statementType='description')
            self.attributes(unit, BLOCK_WORDS['figure'])
            return self.finish(unit)
        if keyword == 'message':
            return self.message(offset, path)
        if keyword == 'decision':
            anchor = self.anchor()
            state = self.name()
            if state not in DECISION_STATES:
                self.fail(f'A decision is {", ".join(DECISION_STATES)}')
            unit = self.unit('decision', offset, path, anchor, text=self.string('the decision'), state=state, statementType='decision')
            self.attributes(unit, BLOCK_WORDS['decision'])
            return self.finish(unit)
        if keyword == 'attachment':
            return self.attachment(offset, path)
        if keyword == 'identity':
            anchor = self.anchor()
            state = self.name()
            if state not in IDENTITY_STATES:
                self.fail(f'An identity is {", ".join(IDENTITY_STATES)}, not {state!r}')
            name = self.string('the first name')
            if self.peek() != 'same':
                self.fail('An identity says which two names it links: identity I-1 candidate "CL-4 plate" same "CL4-P02";')
            self.take('same')
            other = self.string('the second name')
            if name.strip() == other.strip():
                self.fail('An identity links two different names')
            unit = self.unit('identity', offset, path, anchor, title=f'{name} = {other}', text=f'{name} is the same as {other}',
                             state=state, names=[name, other], statementType='identity')
            self.attributes(unit, BLOCK_WORDS['identity'])
            return self.finish(unit)
        self.fail(f"'{keyword}' is not a document block. Blocks are {', '.join(BLOCK_KEYWORDS[:-1])} and {BLOCK_KEYWORDS[-1]}", offset)   # from the one list (R2-P28)

    def requirement(self, offset: int, path: list[str]) -> dict:
        """`requirement R-3.1 shall "Span limit" : PaperPlane.span <= 0.3 m;` or the long form with a { } body."""
        anchor = self.anchor()
        modality = self.name()
        if modality not in MODALITIES:
            self.fail(f'A requirement says shall, should or may, not {modality!r}')
        title = self.string('the requirement title')
        unit = self.unit('requirement', offset, path, anchor, title=title, text=title, modality=modality,
                         statementType=STATEMENT_OF_MODALITY[modality], priority=MODALITIES[modality], check=None, expression='')
        words = BLOCK_WORDS['requirement']
        if self.peek() == ':':
            self.take(':')
            unit['_check'], unit['expression'] = self.spanned_expression()
            self.attributes(unit, words)
            self.take(';')
        else:
            self.take('{')
            while self.peek() != '}':
                key = self.peek()
                if key == 'check':
                    self.take('check')
                    unit['_check'], unit['expression'] = self.spanned_expression()
                    self.attributes(unit, {'by'})
                elif key in {'rationale', 'statement'}:
                    self.take()
                    unit[key] = self.string(f'the {key}')
                elif key in words:
                    self.attributes(unit, {key})
                else:
                    self.fail(f"A requirement body holds check, verify, rationale, statement, derivedFrom, about, when, at, confidence and review, not '{key}'")
                self.take(';')
            self.take('}')
            if self.peek() == ';':
                self.take(';')
        if unit.get('statement'):
            unit['text'] = unit['statement']
        expression = unit.pop('_check', None)
        if expression is not None:
            unit['check'] = _compile_check(expression, unit.get('by'), self)
        unit.pop('_seen', None)
        self.units.append(unit)
        return unit

    def table(self, offset: int, path: list[str]) -> dict:
        anchor = self.anchor()
        title = self.string('the table title')
        unit = self.unit('table', offset, path, anchor, title=title, text=title, statementType='description', columns=[], rows=[])
        if self.peek() == '(':
            self.signature(unit, anchor)
        self.attributes(unit, BLOCK_WORDS['table'])
        if self.peek() == ';':
            tables.apply_types(unit)
            return self.finish(unit)
        self.take('{')
        self.mark_texts = {}
        while self.peek() != '}':
            if not self.peek():
                self.fail('A table is not closed: expected }')
            if self.peek() not in self.TABLE_WORDS:   # a cell written as a path: External.Normal.* = 0.1
                unit.setdefault('statements', []).append(self.cell_statement(self.next_offset(), path_form=True))
                self.take(';')
                continue
            key = self.name()
            if key in {'columns', 'axis', 'values'} and unit.get('signature'):
                self.fail(f"Table {anchor}: the signature already declares the {'axes and values' if key != 'columns' else 'columns'}; remove this {key} line or write the table without a signature")
            if key == 'columns':
                unit['columns'] = [self.label()]
                while self.peek() == ',':
                    self.take(',')
                    unit['columns'].append(self.label())
            elif key == 'axis':
                axis = {'name': self.label(), 'members': [self.label()]}
                while self.peek() == ',':
                    self.take(',')
                    axis['members'].append(self.label())
                if len(set(axis['members'])) != len(axis['members']):
                    self.fail(f"Table {anchor}: axis {axis['name']!r} lists a member twice")
                unit.setdefault('axes', []).append(axis)
            elif key == 'values':
                unit['values'] = [self.label()]
                while self.peek() == ',':
                    self.take(',')
                    unit['values'].append(self.label())
            elif key in {'cell', 'rest'}:
                unit.setdefault('statements', []).append(self.cell_statement(self.tokens[self.index - 1][2], rest=key == 'rest'))
            elif key == 'grid':
                self.grid(unit, anchor)
                continue
            elif key == 'view':
                unit['view'] = self.view_line(anchor)
            elif key == 'check':
                unit.setdefault('checks', []).append(self.check_line(anchor, self.tokens[self.index - 1][2]))
            elif key == 'look':
                self.look_line(unit, anchor)
            elif key == 'read':
                unit['read'] = self.read_block(anchor)
                continue
            elif key == 'row':
                row_offset = self.tokens[self.index - 1][2]
                cells = [self.cell()]
                while self.peek() == ',':
                    self.take(',')
                    cells.append(self.cell())
                row = {'cells': cells, 'locator': {'mt_line': self.line(row_offset)}, 'confidence': 1.0, 'review': None}
                self.attributes(row, self.CELL_TAIL)
                row.pop('_seen', None)
                if unit['columns'] and len(cells) != len(unit['columns']):
                    self.fail(f'Table {anchor}: a row has {len(cells)} cells and the table has {len(unit["columns"])} columns', row_offset)
                unit['rows'].append(row)
            else:
                self.fail(f"A table holds columns and row lines, not '{key}'")
            self.take(';')
        self.take('}')
        unit.pop('_seen', None)
        self.fold_reading(unit)
        if unit.get('signature') and unit['signature']['form'] == 'columns':   # a table of rows with a signature: a question names the inputs
            read = unit.setdefault('read', {'key': [], 'absent': {}, 'marks': {}, 'between': 'refuse'})
            read['key'] = read['key'] or list(unit['signature']['inputs'])
        if unit.get('axes') or unit.get('statements'):
            tables.expand_axes(unit, self.fail)
        if unit.get('view'):
            tables.resolve_view(unit, self.fail)
        if unit.get('checks'):
            table_checks.validate(unit, self.fail)
        if unit.get('read'):
            tables.check_read(unit, self.fail)
        tables.apply_types(unit)
        formulas.resolve(unit, self.fail)
        unit['look_resolved'] = looks.resolve(unit.get('look'))   # what is drawn around the table: lines, shading and text by part (looks.py); grid unless the table says otherwise
        self.units.append(unit)
        return unit

    def look_line(self, unit: dict, anchor: str) -> None:
        """`look grid;` `look line groups heavy;` `look shade groups alternate soft;` `look text heading caps;`: how the table is drawn around its cells. Each statement adds to the table's look."""
        words = []
        while self.peek() not in {';', '}', None}:
            words.append(self.take()[1])
        looks.add_statement(unit.setdefault('look', {'preset': None, 'rules': []}), words, lambda message: self.fail(f'Table {anchor}: {message}'))

    def signature(self, unit: dict, anchor: str):
        """`(Contact = External, Internal; Type = Isolated, Other) -> "Max [mA]"`: the table as a function, written once after its title. Each input is an axis with its members;
        `(Size, Fit) -> "Torque [Nm]"` with no members is a table of rows whose first columns are the inputs. Several outputs are separated by commas."""
        self.take('(')
        names, axes, bare = [], [], []
        while True:
            name = self.label()
            names.append(name)
            if self.peek() != '=':
                bare.append(name)
            if self.peek() == '=':
                self.take('=')
                members = [self.label()]
                while self.peek() == ',':
                    self.take(',')
                    members.append(self.label())
                if len(set(members)) != len(members):
                    self.fail(f"Table {anchor}: axis {name!r} lists a member twice")
                axes.append({'name': name, 'members': members})
            if self.peek() in {';', ','}:
                self.take()
                continue
            break
        self.take(')')
        variables = []
        if axes:   # next to axes, an input with no members is a variable: a measurement the value depends on, with a unit in its name ("Load [%]")
            for heading in bare:
                found = tables.HEADING_UNIT.search(heading)   # "Load [%]": the unit is written in the name; an unknown label is kept as it is, with no conversion
                name = heading[:found.start()].strip() if found else heading.strip()
                unit_of = (harness_units.label(found.group(1)) if harness_units.known(found.group(1)) else found.group(1).strip()) if found else None
                if not formulas.IDENT.match(name):
                    self.fail(f"Table {anchor}: a variable is one plain word with an optional unit, for example \"Load [%]\", not {heading!r}")
                variables.append({'name': name, 'unit': unit_of, 'heading': heading})
        if len(set(names)) != len(names):
            self.fail(f"Table {anchor}: two inputs of the signature have the same name")
        self.take('-')
        self.take('>')
        outputs = [self.label()]
        while self.peek() == ',':
            self.take(',')
            outputs.append(self.label())
        if axes:
            unit['axes'], unit['values'] = axes, outputs
            if variables:
                unit['variables'] = variables
        else:
            unit['columns'] = names + outputs
        unit['signature'] = {'inputs': names, 'outputs': outputs, 'form': 'axes' if axes else 'columns', **({'variables': [v['name'] for v in variables]} if variables else {})}

    def check_line(self, anchor: str, offset: int) -> dict:
        """`check Steel.M5 expect 3.4;` or `check Tol2 in "Tol" where dT = 10 expect 0.0844;`: a lookup the table must keep answering (table_checks.py)."""
        members = [self.member()]
        while self.peek() == '.':
            self.take('.')
            members.append(self.member())
        column, where = None, {}
        if self.peek() == 'in':
            self.take('in')
            column = self.label()
        if self.peek() == 'where':
            self.take('where')
            while True:
                name = self.label()
                self.take('=')
                where[name] = self.cell()['text']
                if self.peek() != ',':
                    break
                self.take(',')
        if self.peek() != 'expect':
            self.fail(f"Table {anchor}: a check ends with `expect` and the value, for example check Steel.M5 expect 3.4")
        self.take('expect')
        return {'members': members, 'column': column, 'where': where, 'expect': self.cell()['text'].strip(), 'line': self.line(offset)}

    def view_line(self, anchor: str) -> dict:
        """`view across Type down "Body contact", Condition;`: how the table is arranged on the page. `across` axes become column headings (the first outermost), `down` axes become row
        labels; an axis left out of both goes where the other clause leaves room. The cells do not change, only where they are drawn."""
        view = {}
        while self.peek() in {'across', 'down'}:
            side = self.take()[1]
            if side in view:
                self.fail(f"Table {anchor}: a view says {side} twice")
            view[side] = [self.label()]
            while self.peek() == ',':
                self.take(',')
                view[side].append(self.label())
        if not view:
            self.fail(f"Table {anchor}: write `view across Axis` or `view down Axis`, for example view across Type down Condition")
        return view

    def label(self) -> str:
        """A name in a table: a bare word (Steel, M5), a number, or a string for anything else ("Single fault", "Non-isolated")."""
        token = self.take()
        if token[0] == 'string':
            return json.loads(token[1])
        if token[0] in {'name', 'number'}:
            return token[1]
        self.fail(f"Expected a name, a number or a string in double quotes, found '{token[1]}'", token[2])

    def member(self):
        """One position of a cell line: a member of that axis, or `*` (or `all`) for every member."""
        if self.peek() in {'*', 'all'}:
            self.take()
            return None
        return self.label()

    def cell_statement(self, offset: int, *, rest: bool = False, path_form: bool = False) -> dict:
        """`cell A, B, * = 0.1`, `A.B.* = 0.1` or `rest = "-" means none`: values for the cells named by one member of each axis (`*` = every member)."""
        members = None
        if not rest:
            members = [self.member()]
            separator = '.' if path_form else ','
            while self.peek() == separator or (not path_form and self.peek() == '.'):
                self.take()
                members.append(self.member())
        self.take('=')
        cells = [self.cell()]
        while self.peek() == ',':
            self.take(',')
            cells.append(self.cell())
        statement = {'members': members, 'cells': cells, 'locator': {'mt_line': self.line(offset)}, 'confidence': 1.0, 'review': None}
        self.attributes(statement, self.CELL_TAIL)
        statement.pop('_seen', None)
        return statement

    def grid(self, unit: dict, anchor: str):
        """`grid { Steel: 3.4, 5.9; Aluminium: 2.0, 3.5; }`: the values of a table with two axes as the paper prints them, a line for each member of the first axis,
        a value for each member of the second."""
        axes = unit.get('axes') or []
        if len(axes) != 2 or len(unit.get('values') or ['v']) != 1:
            self.fail(f'Table {anchor}: a grid needs exactly two axes and one value column declared before it')
        self.take('{')
        while self.peek() != '}':
            if not self.peek():
                self.fail('A grid is not closed: expected }')
            offset = self.next_offset()
            row = self.label()
            self.take(':')
            cells = [self.cell()]
            while self.peek() == ',':
                self.take(',')
                cells.append(self.cell())
            if row not in axes[0]['members']:
                self.fail(f"{row!r} is not a member of axis {axes[0]['name']!r}; its members are {', '.join(axes[0]['members'])}", offset)
            if len(cells) != len(axes[1]['members']):
                self.fail(f"The grid line {row!r} has {len(cells)} values and axis {axes[1]['name']!r} has {len(axes[1]['members'])} members: {', '.join(axes[1]['members'])}", offset)
            for member, cell in zip(axes[1]['members'], cells):
                unit.setdefault('statements', []).append({'members': [row, member], 'cells': [cell], 'locator': {'mt_line': self.line(offset)}, 'confidence': 1.0, 'review': None})
            self.take(';')
        self.take('}')

    def fold_reading(self, unit: dict):
        """Footnote texts written beside their first marker and meanings written beside a value become part of the table's read block, so no `read` block is needed for them."""
        means = {}
        for statement in unit.get('statements') or []:
            meaning = statement.pop('means', None)
            if meaning:
                for cell in statement['cells']:
                    if 'quantity' not in cell and cell.get('text', '').strip():
                        means[cell['text'].strip()] = meaning
        for row in unit.get('rows') or []:
            meaning = row.pop('means', None)
            if meaning:
                for cell in row['cells']:
                    if 'quantity' not in cell and cell.get('text', '').strip():
                        means[cell['text'].strip()] = meaning
        if not (means or self.mark_texts):
            return
        read = unit.setdefault('read', {'key': [], 'absent': {}, 'marks': {}, 'between': 'refuse'})
        read['absent'].update({symbol: meaning for symbol, meaning in means.items() if symbol not in read['absent']})
        for statement in unit.get('statements') or []:   # a footnote governs the value it is written beside
            headings = unit.get('values') or []
            for marker in statement.get('marks') or []:
                if marker in self.mark_texts and headings:
                    read['marks'].setdefault(marker, {'on': tables.split_heading(headings[min(len(statement['cells']), len(headings)) - 1])[0], 'text': self.mark_texts[marker]})
        for row in unit.get('rows') or []:
            for marker in row.get('marks') or []:
                if marker in self.mark_texts and unit.get('columns'):
                    read['marks'].setdefault(marker, {'on': tables.split_heading(unit['columns'][min(len(row['cells']), len(unit['columns'])) - 1])[0], 'text': self.mark_texts[marker]})
        for marker, text in self.mark_texts.items():
            read['marks'].setdefault(marker, {'on': None, 'text': text})

    def read_block(self, anchor: str) -> dict:
        """`read { key "A", "B"; absent "Not allowed" = forbidden; mark "a" on "Col" = "text"; between refuse; }`: how the table is to be read, as compact lines."""
        self.take('{')
        read = {'key': [], 'absent': {}, 'marks': {}, 'between': 'refuse'}
        while self.peek() != '}':
            word = self.name()
            if word == 'key':
                read['key'] = [self.string('an axis name')]
                while self.peek() == ',':
                    self.take(',')
                    read['key'].append(self.string('an axis name'))
            elif word == 'absent':
                symbol = self.string('the symbol the table prints')
                self.take('=')
                if self.peek().startswith('"'):
                    read['absent'][symbol] = self.string('what the symbol means')
                else:      # a meaning may be several words: `none`, `forbidden`, `discouraged`, or your own such as `not applicable`
                    meaning = self.joined_words()
                    if meaning is None:
                        self.fail('Expected what the symbol means: none, forbidden, discouraged, or words of your own such as not applicable',
                                  self.tokens[self.index][2] if self.index < len(self.tokens) else len(self.source))
                    read['absent'][symbol] = meaning
            elif word == 'mark':
                marker = self.string('the footnote marker')
                column = None
                if self.peek() == 'on':
                    self.take('on')
                    column = self.string('the column the marker governs')
                self.take('=')
                read['marks'][marker] = {'on': column, 'text': self.string('the footnote text')}
            elif word == 'between':
                read['between'] = self.name()
                if read['between'] not in {'refuse', 'interpolate'}:
                    self.fail("`between` is refuse or interpolate")
                if read['between'] == 'interpolate':
                    read['interpolate'] = self.string('the axis to interpolate along')
            else:
                self.fail(f"A read block holds key, absent, mark and between lines, not '{word}'")
            self.take(';')
        self.take('}')
        return read

    def cell(self) -> dict:
        expression, text = self.spanned_expression()
        if expression['kind'] == 'string':
            return {'text': expression['value'], 'quoted': True}   # quoted is text, always: never a member or a variable of a formula (DOC-030)
        if expression['kind'] == 'ref' and len(expression.get('path') or []) == 1 and expression['path'][0] == text.strip():   # a bare word in a table is a label, not a reference to a model parameter
            return {'text': text.strip()}
        quantity = _quantity(expression)
        return {'text': text, **({'quantity': quantity} if quantity else {'expression': text, 'ast': expression})}

    def attachment(self, offset: int, path: list[str]) -> dict:
        """`attachment A-1 "drawing.pdf" file "attachments/drawing.pdf" type "application/pdf" bytes 120344 sha256 "...";` a stored file that came with a message."""
        anchor = self.anchor()
        unit = self.unit('attachment', offset, path, anchor, text=self.string('the file name'), statementType='description', attachment={})
        unit['title'] = unit['text']
        while self.peek() in {'file', 'type', 'bytes', 'sha256'}:
            key = self.take()[1]
            value = literal(self.expression())
            unit['attachment'][key] = int(value) if key == 'bytes' and isinstance(value, (int, float)) else _text(value)
        self.attributes(unit, BLOCK_WORDS['attachment'])
        return self.finish(unit)

    def message(self, offset: int, path: list[str]) -> dict:
        """An email or chat message: `message M-1 from "a" date "2026-11-04" messageId "<id>" subject "..." { paragraphs }`."""
        anchor = self.anchor()
        unit = self.unit('message', offset, path, anchor, statementType='observation', header={})
        while self.peek() in HEADER_KEYS:
            key = self.take()[1]
            unit['header'][key] = self.string(f'the message {key}')
        unit['title'] = unit['header'].get('subject', '')
        unit['text'] = unit['title']
        self.attributes(unit, BLOCK_WORDS['message'])
        unit.pop('_seen', None)
        self.units.append(unit)
        unit['children'] = self.blocks([*path, anchor])
        return unit

    # ----- the file -----

    def languages_section(self) -> dict:
        """`languages { written en; show sv; sv { "Single fault" = Enkelfel; Condition = Villkor; } }`: a document that is read in more than one language says which one it is written in
        and, for each other language, what each label is called there. A document without this section is in one language and shows nothing extra."""
        self.take('{')
        found = {'written': None, 'show': None, 'translations': {}}
        while self.peek() != '}':
            token = self.take()
            key, offset = token[1], token[2]
            if token[0] == 'string':   # a code with a region, such as "en-GB", is quoted: en-GB unquoted reads as en minus GB (DOC-033)
                key = json.loads(key)
            elif token[0] != 'name':
                self.fail(f"Expected written, show or a language code in the languages section, found '{key}'", offset)
            if key in {'written', 'show'}:
                if found[key] is not None:
                    self.fail(f'`{key}` is said twice in the languages section', offset)
                value = self.take()
                code = json.loads(value[1]) if value[0] == 'string' else value[1] if value[0] == 'name' else None
                if code is None or not (LANGUAGE_CODE.match(code) or (key == 'show' and code == 'both')):
                    self.fail(f"`{key}` takes a language code such as en, sv or \"en-GB\"" + (' or both' if key == 'show' else ''), value[2])
                found[key] = code
                self.take(';')
                continue
            if not LANGUAGE_CODE.match(key):
                self.fail(f"'{key}' is not a language code (two or three letters, such as en, sv or nb; with a region quoted, \"en-GB\")", offset)
            if key in found['translations']:
                self.fail(f"The languages section has two blocks for '{key}'", offset)
            self.take('{')
            entries = {}
            while self.peek() != '}':
                at = self.tokens[self.index][2] if self.index < len(self.tokens) else len(self.source)
                label = self.label()
                self.take('=')
                entries_offset = at
                entry = self.label()
                if label in entries:
                    self.fail(f"'{label}' is translated twice into {key}", entries_offset)
                entries[label] = entry
                self.take(';')
            self.take('}')
            found['translations'][key] = entries
        self.take('}')
        if found['written'] is None:
            self.fail('The languages section says which language the document is written in: written en;')
        if found['written'] in found['translations']:
            self.fail(f"'{found['written']}' is the written language: it needs no translation block")
        if found['show'] not in (None, 'both', found['written'], *found['translations']):
            self.fail(f"`show {found['show']}` names a language the document does not have: {', '.join([found['written'], *found['translations']])}")
        return found

    def revisions_section(self) -> list[dict]:
        """`revisions { A "2026-11-12" "First issue" by "Ann Berg"; B "2026-12-01" "Limits from the test"; }`: the revision history, oldest first (DOC-088)."""
        self.take('{')
        rows = []
        while self.peek() != '}':
            token = self.take()
            if token[0] not in {'name', 'number', 'string'}:
                self.fail('A revision row starts with its revision, such as A, B or "1.2"', token[2])
            revision = json.loads(token[1]) if token[0] == 'string' else token[1]
            if any(row['revision'] == revision for row in rows):
                self.fail(f'Revision {revision} is in the history twice', token[2])
            row = {'revision': revision, 'date': self.string('the date of the revision, such as "2026-12-18"'), 'change': self.string('what changed in the revision'), 'by': ''}
            if self.peek() == 'by':
                self.take('by')
                row['by'] = self.string('the name of who made the revision')
            self.take(';')
            rows.append(row)
        self.take('}')
        return rows

    def approvals_section(self) -> list[dict]:
        """`approvals { prepared "Ann Berg" "2026-11-12"; checked "Bo Ek"; approved "Cia Lund" "2026-11-20"; }`: who signed the document for what (DOC-088)."""
        self.take('{')
        rows = []
        while self.peek() != '}':
            token = self.take()
            if token[0] != 'name' or token[1] not in APPROVAL_ROLES:
                self.fail(f"An approval row starts with {', '.join(APPROVAL_ROLES)}", token[2])
            row = {'role': token[1], 'name': self.string(f'the name of who {token[1]} the document'), 'date': ''}
            if self.index < len(self.tokens) and self.tokens[self.index][0] == 'string':
                row['date'] = self.string('the date')
            self.take(';')
            rows.append(row)
        self.take('}')
        return rows

    def parse_document(self) -> dict:
        self.take('MT')
        name_offset = self.tokens[self.index][2] if self.index < len(self.tokens) else 0
        result = {'name': self.name(), 'descriptor': {}, 'about': None, 'requires': [], 'source': None, 'summary': '', 'languages': None, 'revisions': [], 'approvals': [], 'blocks': [],
                  'spans': {'name': (name_offset, name_offset + len(self.tokens[self.index - 1][1]))}}
        self.take('{')
        seen = set()
        while self.peek() != '}':
            token = self.tokens[self.index] if self.index < len(self.tokens) else ('name', '', len(self.source))
            section = self.name()
            if section not in SECTIONS and section not in OLD_SECTIONS and section not in DRAWING_SECTIONS:
                self.fail(f"A document has the sections {', '.join(SECTIONS)}; '{section}' is not one of them. "
                          'A document never holds a model body such as algorithm or geometry.', token[2])
            if section in seen:
                self.fail(f"Duplicate section '{section}'", token[2])
            seen.add(section)
            section_start = token[2]
            if section == 'descriptor':
                start = self.tokens[self.index][2] if self.index < len(self.tokens) else len(self.source)   # a file cut off here is an error with a line, not an IndexError
                result['descriptor'] = {key: _text(literal(value)) for key, value in self.properties().items()}
                result['spans']['descriptor'] = (start, self.tokens[self.index - 1][2] + 1)
                result['spans']['descriptor_values'] = dict(self.property_spans)
            elif section == 'naturalLanguage':
                result['summary'] = _text(literal(self.properties().get('summary'), ''))
            elif section == 'languages':
                result['languages'] = self.languages_section()
            elif section == 'revisions':
                start = self.tokens[self.index][2] if self.index < len(self.tokens) else len(self.source)
                result['revisions'] = self.revisions_section()
                result['spans']['revisions'] = (start, self.tokens[self.index - 1][2] + 1)
            elif section == 'approvals':
                result['approvals'] = self.approvals_section()
            elif section == 'about':
                result['about'], said = self.about()
                result['summary'] = said if said is not None else result['summary']
            elif section == 'requires':
                result['requires'] = self.requires()
            elif section == 'source':
                result['source'] = self.source_section()
            elif section in DRAWING_SECTIONS:   # read by the drawing parser; here only skipped whole
                self.take('{')
                depth = 1
                while depth:
                    if self.index >= len(self.tokens):
                        self.fail(f'unclosed {section} block', token[2])
                    text = self.tokens[self.index][1]
                    if depth == 1 and self.tokens[self.index - 1][1] in {'{', ';'}:
                        self.drawing_line(section, result['blocks'])
                    self.index += 1
                    depth += (text == '{') - (text == '}')
                result.setdefault('drawing_sections', []).append(section)
            else:
                result['blocks'] += self.blocks([])
                result['spans']['document_close'] = self.tokens[self.index - 1][2]
            result['spans'].setdefault('sections', {})[section] = (section_start, self.tokens[self.index - 1][2] + 1)   # from its word to its closing brace
        self.take('}')
        if self.index != len(self.tokens):
            self.fail('Nothing may follow the closing brace of the document')
        if result['descriptor'].get('role') != ROLE:
            raise DocumentError('A document says `role Document;` in its descriptor')
        if result.get('drawing_sections') and result['descriptor'].get('profile') != 'draw':
            raise DocumentError(f"Only a drawing (profile draw) has the sections {', '.join(result['drawing_sections'])}")
        named: dict = {}
        for unit in self.units:   # two units called T-1: a reference #T-1 would quietly mean one of them
            first = named.setdefault(unit['anchor'], unit)
            if first is not unit:
                line = (unit.get('locator') or {}).get('mt_line')
                raise DocumentError(f"Two units are called {unit['anchor']} (lines {(first.get('locator') or {}).get('mt_line')} and {line}); give the second another name.")
        result['units'] = self.units
        return result

    def drawing_line(self, section: str, blocks: list[dict]) -> None:
        """A general note or a named dimension of a drawing as a line of the document, so it can be linked to and cited like any other (`note-1`, `D1`).
        Only looks ahead: what the statement means, and whether it is right, stays with the drawing parser."""
        end = next((i for i in range(self.index, len(self.tokens)) if self.tokens[i][1] in {';', '{', '}'}), None)
        words = self.tokens[self.index:end] if end is not None and self.tokens[end][1] == ';' else []
        if section == 'notes' and len(words) == 2 and words[0][1] == 'note' and words[1][0] == 'string':
            unit = self.unit('note', words[0][2], [], text=json.loads(words[1][1]), statementType='description', drawing=True)
        elif section == 'annotations' and len(words) > 5 and words[0][1] == 'dimension' and words[2][1] == 'between':
            start, split = words[3][2], next((i for i, word in enumerate(words) if word[1] == 'and'), None)
            if split is None:
                return
            one, other = self.raw[start:words[split][2]].strip(), self.raw[words[split + 1][2]:self.tokens[end][2]].strip() if split + 1 < len(words) else ''
            unit = self.unit('dimension', words[0][2], [], words[1][1], title=f'Dimension {words[1][1]}', text=f'Distance between {one} and {other}', statementType='description', drawing=True)
        else:
            return
        self.units.append(unit)
        blocks.append(unit)

    def requires(self) -> list[dict]:
        """`requires { "ISO 273"; "ISO 4762@B"; }`: the documents this one cannot be applied without (its normative references)."""
        self.take('{')
        rows = []
        while self.peek() != '}':
            offset = self.tokens[self.index][2] if self.index < len(self.tokens) else len(self.source)
            rows.append({'ref': self.string('a document reference'), 'line': self.line(offset)})
            self.take(';')
        self.take('}')
        return rows

    def about(self) -> tuple[dict | None, str | None]:
        """`about { summary "The limits of the plane."; object PaperPlane; level type; }` or `about { object "SN-004"; level individual; instanceOf PaperPlane; }`:
        each key ends with `;`. (what the document is about, None when it names no object; its summary, None when it has none)."""
        self.take('{')
        result, summary = {}, None
        while self.peek() != '}':
            key = self.name()
            if key == 'object':
                result['object'] = self.object_name()
            elif key == 'summary':
                summary = self.string('the summary')
            elif key == 'level':
                result['level'] = self.name()
                if result['level'] not in LEVELS:
                    self.fail('The level is type or individual')
            elif key == 'instanceOf':
                result['instanceOf'] = self.object_name()
            elif key in ASPECTS:
                result.setdefault('designations', {})[key] = self.string(f'the {key} designation')
            else:
                self.fail(f"About holds summary, object, level, instanceOf, function, product and location, not '{key}'")
            self.take(';')
        self.take('}')
        if 'object' not in result:
            if result or summary is None:
                self.fail('About names an object')
            return None, summary
        result.setdefault('level', 'type')
        return result, summary

    def source_section(self) -> dict:
        self.take('{')
        result = {}
        while self.peek() != '}':
            key = self.name()
            if key == 'extraction':
                result['extraction'] = {name: _text(literal(value)) for name, value in self.properties().items()}
                continue
            result[key] = _text(literal(self.expression()))
            self.take(';')
        self.take('}')
        return result


def _text(value):
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return value if isinstance(value, str) or value is None else str(value)


def _quantity(expression: dict) -> dict | None:
    """{value, unit} for a number such as `5.5 mm` or `-2 deg`; None for anything else."""
    sign = 1.0
    if expression.get('kind') == 'unary' and expression.get('operator') in {'-', '+'}:
        sign = -1.0 if expression['operator'] == '-' else 1.0
        expression = expression['operand']
    if expression.get('kind') == 'binary' and expression.get('operator') == '/' and (expression.get('right') or {}).get('kind') == 'ref':   # 7.4 m/s: a unit with a stroke in it
        inner, unit = _quantity(expression['left']), '/'.join(expression['right'].get('path') or [])
        whole = f"{inner['unit']}/{unit}" if inner and inner['unit'] else ''
        return {'value': sign * inner['value'], 'unit': whole} if whole and harness_units.known(whole) else None
    if expression.get('kind') != 'number':
        return None
    return {'value': sign * expression['value'], 'unit': expression.get('unit', '')}


def _compile_check(expression: dict, evaluator: str | None, parser: DocumentParser) -> dict:
    """`PaperPlane.span <= 0.3 m` or `mass <= 6 g` (with `by geometry.mass`) as a Brief check: quantity, operator, limit, unit, evaluator."""
    if expression.get('kind') != 'binary' or expression['operator'] not in COMPARISONS:
        parser.fail('A requirement check compares a quantity with a limit, for example `PaperPlane.span <= 0.3 m`')
    left, right, operator = expression['left'], expression['right'], expression['operator']
    flipped = {'<=': '>=', '>=': '<=', '<': '>', '>': '<', '==': '=='}
    if left.get('kind') != 'ref' and right.get('kind') == 'ref':
        left, right, operator = right, left, flipped[operator]
    limit = _quantity(right)
    if left.get('kind') != 'ref' or limit is None:
        parser.fail('A requirement check compares a name with a number, for example `mass <= 6 g`')
    if limit['unit'] and not harness_units.known(limit['unit']):
        parser.fail(f"Unknown unit {limit['unit']!r}")
    path = left['path']
    if evaluator:
        check = {'evaluator': evaluator, 'quantity': '.'.join(path)}
        quantity = '.'.join(path)
    else:
        check = {'evaluator': 'model.parameter', 'quantity': 'value', 'args': {'name': path[-1]}}
        quantity = path[-1]
    return {'quantity': quantity, 'op': operator, 'limit': limit['value'], 'unit': limit['unit'], 'evaluator': check}


def parse_document(source: str) -> dict:
    """The document as plain data. Raises DocumentError (a ValueError) with the line of the first mistake."""
    try:
        parser = DocumentParser(source)
        return read_to_the_end(parser, parser.parse_document)
    except DocumentError:
        raise
    except (ValueError, RecursionError) as error:   # DescriptorError, and the tokenizer's MTParseError (an unclosed quote): always a DocumentError, so a broken file still opens to be fixed (R2-P01)
        raise DocumentError(_plain_token_error(str(error), source)) from error


_CHARACTER_HINTS = {'^': 'a power is written d * d (or sqrt(x) for a root)', '%': 'a per cent is written in a quoted cell, "5 %", or as 0.05',
                    '$': 'a price is written in a quoted cell, "12 $"', '&': 'write "and"', '|': 'write "or"', '?': 'a question is written inside quotes'}


def _plain_token_error(message: str, source: str) -> str:
    """'Unsupported MT token' says which character cannot be written there, and what to write instead (DOC-034)."""
    found = re.match(r'Line (\d+): Unsupported MT token \(column (\d+)\)', message)
    if not found:
        return message
    lines = source.splitlines()
    line, column = int(found[1]), int(found[2])
    character = lines[line - 1][column - 1] if line <= len(lines) and 0 < column <= len(lines[line - 1]) else ''
    hint = _CHARACTER_HINTS.get(character, 'put text with this sign in double quotes')
    return f"Line {line}: '{character}' cannot be written here (column {column}): {hint}." if character else message


from mtstudio.documents.role import is_document_source  # noqa: E402,F401  (the one test; kept here for older imports)


def descriptor_issues(descriptor: dict) -> list[str]:
    """What is wrong in a document's descriptor: a missing id, title, profile or status, a word outside its list, a date that is not a date. Empty when it is right."""
    found = [f'The descriptor has no {key}.' for key in REQUIRED_FIELDS if not str(descriptor.get(key) or '').strip()]
    for key, allowed in (('status', STATUSES), ('profile', PROFILES), ('genre', GENRES), ('origin', ORIGINS)):
        value = descriptor.get(key)
        if value not in (None, '') and str(value) not in allowed:
            found.append(f'The descriptor says {key} {value}; {key} is one of {", ".join(allowed)}.')
    for key in ('date', *ACT_DATES):
        value = descriptor.get(key)
        if value in (None, ''):
            continue
        try:
            date.fromisoformat(str(value))
        except ValueError:
            found.append(f'The descriptor date {key} {value!r} is not a date written YYYY-MM-DD.')
    return found
