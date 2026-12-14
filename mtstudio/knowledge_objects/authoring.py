"""Write knowledge objects into a model's source: add, edit, remove and review one object at a time (docs/architecture/MT_KNOWLEDGE_OBJECTS.md, section 4.5).

The same functions serve the Browser's form, the app's commands (`knowledge.add` and the rest) and the harness tools (`kg.propose` shows the statement,
`kg.write` writes it). Each takes the model's source text and returns the new source, so a draft in the editor and a file on disk are edited the same way.
Every object records how it was made (typed, spoken, proposed, imported), who made it and when; one a person did not type is `review extracted` until a person reviews it.
Edits work on the statements of the section, so formatting and comments inside it stay as they were.
"""
from __future__ import annotations

import json
import re
from datetime import date

from mtstudio.knowledge_objects import kinds as kind_table
from mtstudio.knowledge_objects.parser import KnowledgeError, LINK_CLAUSES, parse_body, render
from mtstudio.language.mt_source_document import replace_section, sections, statements

LITERAL = re.compile(r'^[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?\s*[A-Za-z]*$')
PREFIX = {'note': 'N', 'flag': 'FL', 'warning': 'W', 'definition': 'D', 'rationale': 'R', 'assumption': 'A', 'question': 'Q', 'process': 'PC', 'joint': 'JD',
          'characteristic': 'CH', 'classification': 'CL', 'variant': 'V'}
LISTS = ('onto', *LINK_CLAUSES, 'category')


def _as_list(value) -> list[str]:
    if value is None or value == '':
        return []
    return [str(item).strip() for item in (value if isinstance(value, (list, tuple)) else [value]) if str(item).strip()]


def _quoted(items: list[str]) -> str:
    return ', '.join(json.dumps(item) if not _bare(item) else item for item in items)


def _bare(text: str) -> bool:
    base, bracket, rule = text.partition('[')
    if bracket:
        return _bare(base) and rule.endswith(']') and all(char.isalnum() or char in ':+-,' for char in rule[:-1])
    return bool(text) and all(char.isalnum() or char in '-._' for char in text) and (text[0].isalnum() or text[0] == '_') and '@' not in text


def value_text(value) -> str:
    """A value as written: a number with its unit stays bare, a string already in quotes is kept, anything else becomes a string."""
    if isinstance(value, bool):
        return json.dumps(str(value).lower())
    if isinstance(value, (int, float)):
        return str(value)
    text = str(value).strip()
    return text if LITERAL.match(text) or (len(text) >= 2 and text.startswith('"') and text.endswith('"')) else json.dumps(text)


def read(source: str, known: dict) -> tuple[list[dict], list[str]]:
    """The section's objects and the text of each statement, in order; none when the file has no knowledge section."""
    row = next((item for item in sections(source) if item['name'] == 'knowledge'), None)
    if row is None:
        return [], []
    texts = [text.strip() for text in statements(row['body']) if text.strip()]
    objects = [parse_body(text, known)[0] for text in texts]
    return objects, texts


KIND_WORDS = (('warning', re.compile(r'\b(warning|caution|danger|hazard|do not|don\'t|never|must not|hot|sharp|burn\w*|injur\w*)\b', re.I)),
              ('question', re.compile(r'(\?\s*$|^\s*(tbd|open question|to be decided)\b)', re.I)),
              ('rationale', re.compile(r'\b(because|rationale|reason|so that|in order to|chosen|we chose|why)\b', re.I)),
              ('assumption', re.compile(r'\bassum\w+\b', re.I)),
              ('process', re.compile(r'\b(sealant|seal|coating|paint\w*|anodi[sz]\w*|weld\w*|heat[- ]treat\w*|shot[- ]peen\w*|peen\w*|surface finish|polish\w*)\b', re.I)))
STANDARD_ID = re.compile(r'\b(?:STD|ISO|DIN|EN|MIL|NAS|AMS|ASME|ASTM|FS|GENI|BST|SAE|AS)[ _-]?\d[\w.-]*', re.I)


def infer_kind(statement: str, onto=None) -> str:
    """The kind a sentence most likely is: a warning if it warns, a process call-out if it names a process, a rationale if it gives a reason, a question if it asks one;
    else a flag when it is on something, a note when it is not."""
    for kind, pattern in KIND_WORDS:
        if pattern.search(statement or ''):
            return kind
    return 'flag' if _as_list(onto) else 'note'


def detect_references(statement: str, docs) -> list[str]:
    """The documents a sentence names: a standard the library holds (its newest issue, `ID@REV`), and a standard id written in the text that it does not hold (written as it was,
    so the missing standard shows up as a dead end instead of being lost)."""
    refs: list[str] = []
    held_ids: set[str] = set()
    if docs is not None:
        for target, matched in docs._mention_targets(statement or '', None):
            refs.append(target['ref'])
            held_ids.add(' '.join(re.sub(r'[\s_\-]+', ' ', matched.casefold()).split()))
    for match in STANDARD_ID.finditer(statement or ''):
        text = match.group(0).strip().rstrip('.,;:')
        key = ' '.join(re.sub(r'[\s_\-]+', ' ', text.casefold()).split())
        if key not in held_ids and not any(key in held for held in held_ids) and text not in refs:
            refs.append(text)
    return list(dict.fromkeys(refs))


def next_id(kind: str, taken: set[str]) -> str:
    prefix = PREFIX.get(kind) or ''.join(char for char in kind.title() if char.isupper()) or kind[:2].upper()
    number = 1
    while f'{prefix}-{number}' in taken:
        number += 1
    return f'{prefix}-{number}'


def statement_text(known: dict, params: dict, taken: set[str]) -> str:
    """One statement from plain parameters: kind, statement, id, onto, links, value, fields, applies_when, allowed, category, source, author, transcript, review, status."""
    kind = str(params.get('kind') or '').strip()
    if kind == kind_table.NOTESET:
        return f'notes {json.dumps(str(params.get("ref") or "").strip())};'
    if not kind:
        raise ValueError(f'Say which kind of knowledge this is: {", ".join(sorted(known))}.')
    if kind not in known:
        raise ValueError(f'{kind!r} is not a declared kind. Kinds: {", ".join(sorted(known))}.')
    identifier = str(params.get('id') or '').strip() or next_id(kind, taken)
    if identifier in taken:
        raise ValueError(f'The id {identifier} is already used in this model.')
    parts = [f'{kind} {identifier}']
    if params.get('statement'):
        parts.append(json.dumps(str(params['statement'])))
    if params.get('value') not in (None, ''):
        parts.append('= ' + value_text(params['value']))
    for key in LISTS:
        items = _as_list(params.get(key))
        if items:
            parts.append(f'{key} {_quoted(items)}')
    for condition in _as_list(params.get('applies_when')):
        parts.append('applies when ' + (condition if not condition.startswith('"') and re.search(r'[<>=]', condition) else json.dumps(condition.strip('"'))))
    if params.get('allowed'):
        parts.append('allowed ' + ', '.join(value_text(item) for item in _as_list(params['allowed'])))
    fields = params.get('fields') or {}
    if fields:
        parts.append('set ' + ', '.join(f'{name} {value_text(value)}' for name, value in fields.items()))
    how = str(params.get('source') or 'typed')
    if how not in kind_table.HOW:
        raise ValueError(f'The source is one of {", ".join(kind_table.HOW)}.')
    parts.append(f'source {how}')
    if params.get('author'):
        parts.append(f'author {json.dumps(str(params["author"]))}')
    parts.append(f'recorded {json.dumps(str(params.get("recorded") or date.today().isoformat()))}')
    if params.get('transcript'):
        parts.append(f'transcript {json.dumps(str(params["transcript"]))}')
    review = params.get('review') or ('extracted' if how in {'proposed', 'imported'} else None)
    if review:
        parts.append(f'review {review}')
    for item in _as_list(params.get('unresolved')):
        parts.append(f'unresolved {json.dumps(item)}')
    if params.get('status') and params['status'] != 'active':
        parts.append(f'status {params["status"]}')
    return ' '.join(parts) + ';'


def add(source: str, known: dict, params: dict) -> tuple[str, dict]:
    """The source with one object added at the end of the knowledge section, and the object as it reads back."""
    objects, texts = read(source, known)
    text = statement_text(known, params, {obj['id'] for obj in objects})
    try:
        parsed = parse_body(text, known)[0]
    except KnowledgeError as error:
        raise ValueError(str(error)) from None
    return replace_section(source, 'knowledge', '\n'.join('    ' + item for item in [*texts, text])), parsed


def _find(objects: list[dict], identifier: str) -> int:
    for index, obj in enumerate(objects):
        if obj['id'] == identifier:
            return index
    raise ValueError(f'No knowledge object {identifier!r} in this model. It has: {", ".join(obj["id"] for obj in objects) or "none"}.')


def remove(source: str, known: dict, identifier: str) -> tuple[str, dict]:
    objects, texts = read(source, known)
    index = _find(objects, identifier)
    gone = objects[index]
    rest = [text for number, text in enumerate(texts) if number != index]
    return replace_section(source, 'knowledge', '\n'.join('    ' + item for item in rest)), gone


def edit(source: str, known: dict, identifier: str, changes: dict) -> tuple[str, dict]:
    """Change the named parts of one object (statement, value, onto, links, fields, review, status, ...); the rest stays as written."""
    objects, texts = read(source, known)
    index = _find(objects, identifier)
    current = dict(objects[index])
    merged = {'kind': current['kind'], 'id': identifier, 'statement': current['statement'], 'source': (current['source'] or {}).get('how') or 'typed', 'author': (current['source'] or {}).get('author'),
              'recorded': (current['source'] or {}).get('recorded'), 'transcript': (current['source'] or {}).get('transcript'), 'review': current['review'], 'status': current['status'],
              'value': current['value']['text'] if current['value'] else None, 'allowed': [item['text'] for item in current['allowed']],
              'fields': {name: row['text'] for name, row in current['fields'].items()}, 'category': current['category'], 'onto': current['onto'],
              'applies_when': [item['text'] if item['kind'] != 'text' else f'"{item["text"]}"' for item in current['applies']], 'unresolved': current.get('unresolved') or []}
    merged.update({key: current['links'].get(key, []) for key in LINK_CLAUSES})
    for key, value in changes.items():
        if key in {'id', 'kind'}:
            raise ValueError(f'The {key} of an object is not changed; remove it and add another.')
        merged[key] = value
    taken = {obj['id'] for number, obj in enumerate(objects) if number != index}
    text = statement_text(known, {**merged, 'id': identifier}, taken)
    try:
        parsed = parse_body(text, known)[0]
    except KnowledgeError as error:
        raise ValueError(str(error)) from None
    texts[index] = text
    return replace_section(source, 'knowledge', '\n'.join('    ' + item for item in texts)), parsed


def review(source: str, known: dict, identifier: str, state: str, author: str | None = None) -> tuple[str, dict]:
    """A person marks an object reviewed, trusted or rejected."""
    if state not in kind_table.REVIEW:
        raise ValueError(f'A review state is one of {", ".join(kind_table.REVIEW)}.')
    return edit(source, known, identifier, {'review': state, **({'author': author} if author else {})})
