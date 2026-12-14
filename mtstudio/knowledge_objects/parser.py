"""Read and write the `knowledge { }` section of a model or class file (docs/architecture/MT_KNOWLEDGE_OBJECTS.md section 4.4).

The section holds declarations only: it adds no geometry and runs nothing, so the model parser skips it (it is a passive section). This module
reads it with the document parser's tokens and expressions, so strings, numbers with units and `applies when` conditions are the ones MT already has.

    knowledge {
      notes "BR-STANDARD-NOTES@C";
      note PN-8 "Fastener installation per BST-4314." governedBy "BST-4314@D";
      flag FL-6 "Countersink fastener holes." onto Holes.Fastener;
      definition strengthCriticality = "Not Applicable" allowed "Applicable", "Not Applicable" source typed;
      know R-1 rationale "Wall 3 mm." relatesTo R-2.1;
    }

A statement is `<word> <id> ["statement"] [= value] <clauses> ;`. The word is a declared kind (`note`, `flag`, ...) or `know` followed by the kind.
"""
from __future__ import annotations

import json

from mtstudio.documents.parser import DocumentParser
from mtstudio.knowledge_objects import kinds as kind_table
from mtstudio.language.mt_descriptor import DescriptorError
from mtstudio.language.mt_source_document import replace_section, sections

LINK_CLAUSES = ('governedBy', 'derivedFrom', 'relatesTo', 'supersedes', 'overrides')
CLAUSES = ('onto', *LINK_CLAUSES, 'applies', 'source', 'author', 'recorded', 'transcript', 'review', 'status', 'category', 'allowed', 'set', 'unresolved')


class KnowledgeError(DescriptorError):
    pass


class _Parser(DocumentParser):
    def ref_item(self, what: str, faces: bool = False) -> str:
        if self.peek().startswith('"'):
            return self.string(what)
        text = self.anchor()
        if faces and self.peek() == '[':   # `plate.solid[top]`: the faces of that solid a kernel selector names
            self.take('[')
            words = ''
            while self.peek() != ']':
                if self.index >= len(self.tokens):
                    self.fail('A face selector ends with ]')
                words += self.take()[1]
            self.take(']')
            text += f'[{words}]'
        return text

    def ref_list(self, what: str, faces: bool = False) -> list[str]:
        items = [self.ref_item(what, faces)]
        while self.peek() == ',':
            self.take(',')
            items.append(self.ref_item(what, faces))
        return items

    def value(self) -> dict:
        expression, text = self.spanned_expression()
        kind = expression['kind']
        if kind == 'number':
            number = expression['value']
            return {'text': text, 'value': int(number) if float(number).is_integer() else number, 'unit': expression.get('unit') or ''}
        if kind == 'string':
            return {'text': text, 'value': expression['value']}
        if kind == 'ref':
            return {'text': text, 'value': '.'.join(expression['path'])}
        self.fail('A value is a string, a number with a unit, or a name')

    def value_list(self) -> list[dict]:
        items = [self.value()]
        while self.peek() == ',':
            self.take(',')
            items.append(self.value())
        return items

    def statement(self, known: dict) -> dict:
        token = self.take()
        word, offset = token[1], token[2]
        if token[0] != 'name':
            self.fail(f"Expected a knowledge statement such as note, flag or know, found '{word}'", offset)
        line = self.line(offset)
        if word == 'notes':
            ref = self.string('the note set, for example "BR-STANDARD-NOTES@C"')
            self.take(';')
            return {'id': f'notes:{ref}', 'kind': kind_table.NOTESET, 'statement': '', 'ref': ref, 'line': line}
        if word == 'know':
            identifier = self.anchor()
            kind = self.name()
        elif word in known:
            identifier, kind = self.anchor(), word
        else:
            self.fail(f"'{word}' is not a knowledge statement. Use `know <id> <kind> ...` or a kind: {', '.join(sorted(known))}", offset)
        obj = {'id': identifier, 'kind': kind, 'statement': '', 'value': None, 'onto': [], 'links': {}, 'applies': [], 'source': {}, 'review': None,
               'status': 'active', 'allowed': [], 'category': [], 'fields': {}, 'unresolved': [], 'line': line}
        if self.peek().startswith('"'):
            obj['statement'] = self.string('the statement')
        if self.peek() == '=':
            self.take('=')
            obj['value'] = self.value()
        seen: set = set()
        while self.peek() != ';':
            if self.index >= len(self.tokens):
                self.fail('A knowledge statement ends with ;')
            key = self.take()[1]
            if key in seen and key not in {'applies', 'unresolved'}:   # several conditions, and several things an importer lost, may be written
                self.fail(f"'{key}' is given twice")
            seen.add(key)
            if key == 'onto':
                obj['onto'] = self.ref_list('what it is on', faces=True)
            elif key in LINK_CLAUSES:
                obj['links'][key] = self.ref_list('a reference')
            elif key == 'applies':
                obj['applies'].append(self.condition())
            elif key == 'source':
                how = self.name()
                if how not in kind_table.HOW:
                    self.fail(f'A source is one of {", ".join(kind_table.HOW)}')
                obj['source']['how'] = how
            elif key in {'author', 'recorded', 'transcript'}:
                obj['source'][key] = self.string(f'the {key}')
            elif key == 'review':
                state = self.name()
                if state not in kind_table.REVIEW:
                    self.fail(f'A review state is one of {", ".join(kind_table.REVIEW)}')
                obj['review'] = state
            elif key == 'status':
                state = self.name()
                if state not in kind_table.STATUS:
                    self.fail(f'A status is one of {", ".join(kind_table.STATUS)}')
                obj['status'] = state
            elif key == 'category':
                obj['category'] = self.ref_list('a question category')
            elif key == 'unresolved':   # what an importer could not carry over (a flag's target, an override, the issue of a standard), as text
                obj['unresolved'].append(self.string('what is unresolved'))
            elif key == 'allowed':
                obj['allowed'] = self.value_list()
            elif key == 'set':
                while True:
                    name = self.name()
                    obj['fields'][name] = self.value()
                    if self.peek() != ',':
                        break
                    self.take(',')
            else:
                self.fail(f"'{key}' is not a knowledge clause. Clauses: {', '.join(CLAUSES)}")
        self.take(';')
        return obj


def parse_body(body: str, known: dict, base_line: int = 0) -> list[dict]:
    """The objects of a knowledge section's text. `base_line` is the number of lines before the body, so reported lines are the file's."""
    try:
        parser = _Parser('\n' * base_line + body)
        rows = []
        while parser.index < len(parser.tokens):
            rows.append(parser.statement(known))
    except DescriptorError as error:
        raise KnowledgeError(str(error)) from None
    seen: dict = {}
    for row in rows:
        if row['id'] in seen and row['kind'] != kind_table.NOTESET:
            raise KnowledgeError(f"Line {row['line']}: the id {row['id']} is already used on line {seen[row['id']]}")
        seen.setdefault(row['id'], row['line'])
    return rows


def parse_source(source: str, known: dict) -> list[dict]:
    """The objects a model or class file declares; none when it has no knowledge section."""
    try:
        row = next((item for item in sections(source) if item['name'] == 'knowledge'), None)
    except ValueError as error:
        raise KnowledgeError(str(error)) from None
    if row is None:
        return []
    return parse_body(row['body'], known, source.count('\n', 0, row['open'] + 1))


# ----- writing -----

def _words(items: list[str]) -> str:
    return ', '.join(json.dumps(item) if not _bare(item) else item for item in items)


def _bare(text: str) -> bool:
    base, bracket, rule = text.partition('[')
    if bracket:   # a face selector, `plate.solid[top,normal:+z]`
        return _bare(base) and rule.endswith(']') and all(char.isalnum() or char in ':+-,' for char in rule[:-1])
    return bool(text) and all(char.isalnum() or char in '-._' for char in text) and (text[0].isalnum() or text[0] == '_') and '@' not in text


def render(obj: dict, known: dict | None = None) -> str:
    """One object as a statement, in the form `parse_body` reads back to the same object."""
    if obj['kind'] == kind_table.NOTESET:
        return f'notes {json.dumps(obj["ref"])};'
    sugar = known is not None and obj['kind'] in known
    head = f"{obj['kind']} {obj['id']}" if sugar else f"know {obj['id']} {obj['kind']}"
    parts = [head]
    if obj.get('statement'):
        parts.append(json.dumps(obj['statement']))
    if obj.get('value') is not None:
        parts.append('= ' + obj['value']['text'])
    if obj.get('onto'):
        parts.append('onto ' + _words(obj['onto']))
    for key in LINK_CLAUSES:
        if obj.get('links', {}).get(key):
            parts.append(f'{key} ' + _words(obj['links'][key]))
    for condition in obj.get('applies', []):
        parts.append('applies when ' + condition['text'] if condition['kind'] != 'text' else 'applies when ' + json.dumps(condition['text']))
    if obj.get('allowed'):
        parts.append('allowed ' + ', '.join(item['text'] for item in obj['allowed']))
    if obj.get('fields'):
        parts.append('set ' + ', '.join(f"{name} {value['text']}" for name, value in obj['fields'].items()))
    if obj.get('category'):
        parts.append('category ' + _words(obj['category']))
    source = obj.get('source') or {}
    if source.get('how'):
        parts.append(f"source {source['how']}")
    for key in ('author', 'recorded', 'transcript'):
        if source.get(key):
            parts.append(f'{key} {json.dumps(source[key])}')
    if obj.get('review'):
        parts.append(f"review {obj['review']}")
    for text in obj.get('unresolved') or []:
        parts.append(f'unresolved {json.dumps(text)}')
    if obj.get('status') and obj['status'] != 'active':
        parts.append(f"status {obj['status']}")
    return ' '.join(parts) + ';'


def write_objects(source: str, objects: list[dict], known: dict | None = None) -> str:
    """The file with its knowledge section replaced by these objects (other sections untouched)."""
    return replace_section(source, 'knowledge', '\n'.join('    ' + render(obj, known) for obj in objects))
