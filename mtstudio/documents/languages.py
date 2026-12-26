"""A document in more than one language: what is a label, which labels a language has translated, and writing the `languages` section (docs/architecture/MT_DOCUMENT_LANGUAGES.md).

A document is written in one language. It becomes bilingual only when it says so, in a `languages` section:

    languages {
      written en;                       the language the text of the document is in
      show sv;                          optional: what a reader sees first (a language, or `both`); the written language when left out
      sv {                              one block for each other language: a label, and what it is called there
        "Single fault" = Enkelfel;
        Condition = Villkor;
      }
    }

A translation is keyed by the written label, so it applies wherever that text is a label: a section title, a paragraph, a table title, an axis, a member, a heading, a footnote, a cell that holds
words. Nothing in the table or the sentence changes, so the cells, lookups and links mean the same in every language. A label with no translation is shown in the written language, and `coverage`
says which ones those are, so an agent that is asked for a document in another language knows what is left. A document without the section is in one language and shows no language control.
"""
from __future__ import annotations

import json
import re

KINDS_WITH_TEXT = {'paragraph', 'note', 'caution', 'warning', 'item', 'procedure_step', 'statement'}
IDENT = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*$')
NUMBERISH = re.compile(r'^[-+]?[\d.,]+(\s*[A-Za-z%°]+)?$')


def labels(units: list[dict], parsed: dict | None = None) -> list[dict]:
    """Every label of the document that a translation can name, in reading order, each once: {label, kinds}. With the parsed document, its title and summary come first."""
    found: dict[str, list[str]] = {}

    def add(text, kind):
        text = (text or '').strip() if isinstance(text, str) else ''
        data = kind in {'member', 'cell', 'column'}   # a member or a cell may be a number, a quantity or a one-letter sample id: that is data, not a label ("1 Purpose" as a heading is a label)
        if text and not (data and (NUMBERISH.match(text) or len(text) < 2)):
            kinds = found.setdefault(text, [])
            if kind not in kinds:
                kinds.append(kind)

    if parsed:
        add((parsed.get('descriptor') or {}).get('title'), 'document title')
        add(parsed.get('summary'), 'summary')
    for unit in units:
        kind = unit.get('kind')
        if kind in {'section', 'clause', 'procedure'}:
            add(unit.get('title'), 'heading')
        elif kind in KINDS_WITH_TEXT:
            add(unit.get('text'), 'text')
        elif kind == 'requirement':
            add(unit.get('title'), 'requirement')
        elif kind == 'figure':
            add(unit.get('title'), 'figure caption')
        elif kind == 'table':
            add(unit.get('title'), 'table title')
            for axis in unit.get('axes') or []:
                add(axis['name'], 'axis')
                for member in axis['members']:
                    add(member, 'member')
            if unit.get('axes'):
                for value in unit.get('values') or []:
                    add(value, 'value heading')
            else:
                for column in unit.get('column_names') or unit.get('columns') or []:
                    add(column, 'column')
            for mark in ((unit.get('read') or {}).get('marks') or {}).values():
                add(mark.get('text'), 'footnote')
            skip = len(unit.get('axes') or [])   # in a table with axes the first cells of a row name its members, which are already labels
            for row in unit.get('rows') or []:
                for cell in (row.get('cells') or [])[skip:]:
                    if not cell.get('typed') and not cell.get('quantity') and not cell.get('value'):
                        add(cell.get('text'), 'cell')
    return [{'label': label, 'kinds': kinds} for label, kinds in found.items()]


def coverage(parsed: dict) -> dict:
    """What a document's languages cover: for each language, the labels translated, the labels still missing, and translations that name no label of the document."""
    block = parsed.get('languages')
    if not block:
        return {'languages': None, 'note': 'The document is in one language: it has no languages section.'}
    inventory = labels(parsed['units'], parsed)
    names = [row['label'] for row in inventory]
    per = {}
    for language, entries in block['translations'].items():
        missing = [row for row in inventory if row['label'] not in entries]
        per[language] = {'translated': len(names) - len(missing), 'missing': missing, 'unused': [key for key in entries if key not in names]}
    return {'written': block['written'], 'show': block['show'] or block['written'], 'languages': [block['written'], *block['translations']], 'labels': len(names), 'by_language': per,
            'complete': all(not row['missing'] for row in per.values())}


def reverse(block: dict | None, parsed: dict | None = None) -> dict:
    """What a translated label stands for in the written language, across every language of the document, so a question asked in Swedish (`Villkor: Enkelfel`) finds the same cells as the written
    one. A translation that is also a written label of the document, or that two different labels share, is left out: it would be a guess. With the parsed
    document every label counts as written, also one with no translation: else a translation equal to it would turn a written name into another."""
    if not block:
        return {}
    written = {label for entries in block['translations'].values() for label in entries}
    if parsed:
        written |= {row['label'] for row in labels(parsed.get('units') or [], parsed)}
    found: dict[str, str] = {}
    unclear = set()
    for entries in block['translations'].values():
        for label, translated in entries.items():
            if translated == label or translated in written:
                continue
            if found.get(translated, label) != label:
                unclear.add(translated)
            found.setdefault(translated, label)
    return {translated: label for translated, label in found.items() if translated not in unclear}


def _word(text: str) -> str:
    return text if IDENT.match(text) else json.dumps(text, ensure_ascii=False)


def section_text(written: str, show: str | None, translations: dict, indent: str = '  ') -> str:
    """The `languages` section as MT, every label that needs quotes quoted."""
    lines = [f'{indent}languages {{', f'{indent}  written {_word(written)};']
    if show:
        lines.append(f'{indent}  show {_word(show)};')
    for language, entries in translations.items():
        lines.append(f'{indent}  {_word(language)} {{')
        lines += [f'{indent}    {_word(key)} = {_word(value)};' for key, value in entries.items()]
        lines.append(f'{indent}  }}')
    lines.append(f'{indent}}}')
    return chr(10).join(lines)


def set_languages(root, project, ref: str, written: str | None = None, show: str | None = None, translations: dict | None = None, remove: list | None = None) -> dict:
    """Write the `languages` section of a document. Translations given here are added to what is there (a label given again is replaced), `remove` drops whole languages, and `written`/`show`
    change those two lines. The text of the document is not touched; the result is read back and checked before it is written."""
    from mtstudio.documents import library, links
    from mtstudio.documents.compact import _block_end
    from mtstudio.documents.parser import DocumentError, parse_document
    index = links.index_for(root, project)
    found = index.resolve(ref)
    if found['status'] != 'resolved' or not found['document']:
        raise ValueError(f'{ref!r} is not a document. Use a reference such as MTS-SHOWCASE.')
    path = found['document']['path']
    translations = {language: {str(k): str(v) for k, v in (entries or {}).items()} for language, entries in (translations or {}).items()}
    with library.locked(root, path):
        text = library.safe_path(root, path).read_text(encoding='utf-8-sig')
        before = parse_document(text).get('languages')
        written = written or (before or {}).get('written')
        if not written:
            raise ValueError('Say which language the document is written in (written), for example en.')
        merged = {language: dict(entries) for language, entries in ((before or {}).get('translations') or {}).items()}
        for language in remove or []:
            merged.pop(language, None)
        for language, entries in translations.items():
            merged.setdefault(language, {}).update(entries)
        merged = {language: entries for language, entries in merged.items() if entries}
        shown = show if show is not None else (before or {}).get('show')
        if shown in (written, '') or (shown and shown != 'both' and shown not in merged):
            shown = None
        if not merged:
            new_text = _without_section(text, _block_end)
        else:
            section = section_text(written, shown, merged)
            existing = re.search(r'(?m)^[ \t]*languages\s*\{', text)
            if existing:
                opening = text.index('{', existing.start())
                closing = _block_end(text, opening)
                new_text = text[:existing.start()] + section + text[closing + 1:]
            else:
                anchor = re.search(r'(?m)^[ \t]*document\s*\{', text)
                if anchor is None:
                    raise ValueError('The document has no document section to put the languages section before.')
                new_text = text[:anchor.start()] + section + chr(10) + text[anchor.start():]
        try:
            after = parse_document(new_text)
        except DocumentError as error:
            return {'applied': False, 'reason': str(error)}
        if [(u.get('kind'), u.get('text'), u.get('title')) for u in after['units']] != [(u.get('kind'), u.get('text'), u.get('title')) for u in parse_document(text)['units']]:
            return {'applied': False, 'reason': 'The rewritten document did not match the original, so nothing was written.'}
        library.write_source(root, path, new_text)
    return {'applied': True, 'path': path, 'languages': after.get('languages'), 'coverage': coverage(after)}


def _without_section(text: str, block_end) -> str:
    existing = re.search(r'(?m)^[ \t]*languages\s*\{', text)
    if not existing:
        return text
    opening = text.index('{', existing.start())
    closing = block_end(text, opening)
    end = closing + 1
    while end < len(text) and text[end] in ' \t':
        end += 1
    if end < len(text) and text[end] == chr(10):
        end += 1
    return text[:existing.start()] + text[end:]
