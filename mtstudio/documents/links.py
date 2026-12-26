"""The link index and the resolver (docs/architecture/MT_DOCUMENTS.md §14.8).

One index over every document of a project and the shared Standards, rebuilt from the files whenever one changes. It answers:

  - what does `PP-SPEC-001@A#R-2.1` (or `ISO-273#T-1[M5, medium]`, or `#R-2.1` inside a document) point at?
  - who points at this unit, this document, this model parameter?
  - which references are broken, point at a superseded revision, rest on a raw file that changed, or disagree with the model?

Links come from *providers*, each a small function over one document or model, so a new way of binding a document to a model (an
annotation in a model, a PLM cross-reference) is one more provider and nothing else changes:

  declared     derivedFrom, verifies, from, quotes, when, binds, controls, requirement checks, about, supersedes, inReplyTo, attachments
  mentioned    the id of another document written in a unit's text ("Install per STD 3292") or in a model's source
  cells        a document, a rule or a part named in a cell of a table (cell_links.py); the link keeps the row and the column
  (planned)    a model's own annotation, a PLM or OSLC cross-reference

Direction matters: a document points at the model, never the other way. A model needs no change to be governed by a document, and a
shared Standard Library class can be governed by a project's specification.
"""
from __future__ import annotations

import difflib
import os
import re
from pathlib import Path

from mtstudio.disk_cache import just_saved, unchanged
from mtstudio.documents import cell_links, library
from mtstudio.documents.parser import DocumentError
from mtstudio.language.path_scope import mt_files

LINK_KINDS = {
    'ABOUT': 'a document is about a model, or a statement is about a part, a document or a model',
    'SUPERSEDES': 'a revision replaces an earlier one',
    'CONSTRAINS': 'a requirement limits a model parameter or an evaluator quantity',
    'BINDS': 'a cited value is meant for a model parameter',
    'CONTROLS': 'a procedure step controls a model parameter',
    'DERIVES': 'a requirement comes from a clause or another requirement',
    'VERIFIES': 'a result or inspection verifies a requirement',
    'CITES': 'a value is taken from a place in another document',
    'QUOTES': 'a proposal quotes a message of the same document',
    'WHEN': 'a requirement holds under an assumption of the same document',
    'REPLIES_TO': 'a message answers another message',
    'ATTACHES': 'a message carries a stored file',
    'MENTIONS': 'the id of a document is written in a unit or in a model, or a cell of a table names a document, a rule or a part',
    'REQUIRES': 'a document cannot be applied without another (its normative references)',
}
NORMATIVE = re.compile(r'normative\s+references?|referenced\s+documents?|applicable\s+documents?|^references?$', re.I)
STANDARD_ID = re.compile(r'(?<![A-Za-z0-9])(?:ISO|IEC|DIN|EN|ASME|ASTM|MIL|NAS|STD|SAE|AS|BS|NF)(?:[\s-]+[A-Z]{1,3})?[\s-]?\d[A-Za-z0-9.:/-]*(?:\s?-\s?\d+)?')
REF = re.compile(r'^\s*(?P<id>[^@#\[]*?)\s*(?:@(?P<rev>[^#\[]+?))?\s*(?:#(?P<anchor>[^\[]+?))?\s*(?:\[(?P<sub>.*)\])?\s*$', re.S)
LOWEST_REVISIONS = {'', '-', 'snapshot', 'thread'}


def parse_ref(text: str) -> dict:
    """`ISO 273@1979#T-1[M5, medium]` as {id, revision, anchor, sub}; every part but the id may be missing."""
    match = REF.match(text or '')
    if not match:
        return {'id': (text or '').strip(), 'revision': None, 'anchor': None, 'sub': None}
    return {'id': match.group('id').strip(), 'revision': (match.group('rev') or '').strip() or None, 'anchor': (match.group('anchor') or '').strip() or None,
            'sub': (match.group('sub') or '').strip() or None}


def id_key(text: str) -> str:
    """An id as a key: case, spaces, hyphens and underscores do not tell ids apart (`ISO 273`, `iso-273` and `ISO_273` are one), because people and models write them every way."""
    return ' '.join(re.sub(r'[\s_\-]+', ' ', (text or '').casefold()).split())


def revision_key(revision: str) -> tuple:
    """Revisions in order: 'snapshot' < A < B < Z < AA < 1 < 2 < 10."""
    text = (revision or '').strip()
    if text.casefold() in LOWEST_REVISIONS:
        return ()
    return tuple((0, len(part), part.upper()) if part.isalpha() else (1, int(part), '') for part in re.findall(r'\d+|[A-Za-z]+', text))


def ref_text(doc_ref: str, anchor: str | None = None) -> str:
    return f'{doc_ref}#{anchor}' if anchor else doc_ref


def _element_names(root: Path, model: str | None) -> dict:
    """name -> {kind, type} for every parameter, value input and output of a model."""
    if not model:
        return {}
    from mtstudio.language.kg2_methods import _block
    from mtstudio.language.mt_descriptor import parse_descriptor
    try:
        source = (Path(root) / model).read_text(encoding='utf-8-sig')
        names = {row['id']: {'kind': 'parameter', 'type': ''} for row in parse_descriptor(source).get('parameters', [])}
        for kind, kind_type, name in re.findall(r'^\s*(value|output)\s+(\S+)\s+(\w+)', _block(source, 'methodSignature') or '', re.M):
            names.setdefault(name, {'kind': kind, 'type': kind_type})
        return names
    except (OSError, ValueError):
        return {}


class Index:
    """The documents and models of one scope, and the links between them. Read-only after `build`."""

    def __init__(self, root: Path, project: str | None):
        self.root, self.project = Path(root).resolve(), project
        self.docs: dict[str, dict] = {}       # path -> {path, id, revision, ref, parsed, project, model, elements, error}
        self.by_id: dict[str, list[str]] = {}
        self.links: list[dict] = []
        self.models: list[str] = []
        self.errors: dict[str, str] = {}
        self._messages: dict[str, tuple[str, dict]] = {}
        self._out: dict[tuple, list] = {}
        self._back: dict[str, list] = {}

    # ----- building -----
    def build(self) -> 'Index':
        paths = library.document_paths(self.root, self.project)
        library.preload(self.root, paths)
        for path in paths:
            try:
                parsed = library.parsed_document(self.root, path)
            except (DocumentError, ValueError, OSError) as error:
                self.errors[path] = str(error)
                continue
            descriptor = parsed['descriptor']
            model = library.subject_model(self.root, path, parsed)
            doc = {'path': path, 'id': descriptor.get('id') or parsed['name'], 'revision': descriptor.get('revision') or '', 'parsed': parsed, 'project': library.project_of(path),
                   'model': model, 'elements': _element_names(self.root, model), 'title': descriptor.get('title') or parsed['name'], 'status': descriptor.get('status') or ''}
            doc['ref'] = f"{doc['id']}@{doc['revision']}" if doc['revision'] else doc['id']
            self.docs[path] = doc
            self.by_id.setdefault(id_key(doc['id']), []).append(path)
            for unit in parsed['units']:
                if unit['kind'] == 'message' and unit.get('header', {}).get('messageId'):
                    self._messages[unit['header']['messageId']] = (path, unit)
        for paths in self.by_id.values():
            paths.sort(key=lambda p: revision_key(self.docs[p]['revision']))
        self.models = self._project_models()
        self._mention_pattern = self._mentions_regex()
        self.cells = cell_links.Finder(self)
        for doc in self.docs.values():
            self._declared(doc)
            self._mentions_in_document(doc)
        for model in self.models:
            self._mentions_in_model(model)
        for link in self.links:
            self._out.setdefault((link['from'].get('path'), link['from'].get('anchor')), []).append(link)
            self._back.setdefault(self.target_key(link['to']), []).append(link)
        return self

    def _project_models(self) -> list[str]:
        from mtstudio.documents.role import is_document_file
        base = self.root / library.USER
        folders = [base / self.project] if self.project else [] if self.project == '' else [folder for folder in base.iterdir() if folder.is_dir()] if base.is_dir() else []
        found = []
        for folder in folders:
            if folder.name == 'old' or not folder.is_dir():
                continue
            for path in sorted(mt_files(folder)):
                if not path.is_symlink() and not is_document_file(path):
                    found.append(path.relative_to(self.root).as_posix())
        return found

    def _mentions_regex(self):
        words = sorted({doc['id'] for doc in self.docs.values() if len(doc['id']) >= 4 and not doc['id'].startswith(('IMP-', 'MAIL-', 'LINK-'))}, key=len, reverse=True)
        if not words:
            return None
        alternatives = '|'.join(r'\s+'.join(re.escape(part) for part in word.split()) for word in words)
        return re.compile(rf'(?<![A-Za-z0-9])(?:{alternatives})(?![A-Za-z0-9])', re.I)

    # ----- targets -----
    @staticmethod
    def target_key(target: dict) -> str:
        kind = target['type']
        if kind == 'unit':
            return f"unit:{target.get('path') or target.get('ref')}#{target.get('anchor') or ''}"
        if kind == 'element':
            return f"element:{target['path']}:{target['name']}"
        if kind in {'doc', 'model', 'file'}:
            return f"{kind}:{target.get('path') or target.get('ref')}"   # a model that does not exist has no path, only the name written
        return f"{kind}:{target.get('ref')}"

    def unit_of(self, path: str, anchor: str) -> dict | None:
        doc = self.docs.get(path)
        return next((unit for unit in doc['parsed']['units'] if unit['anchor'] == anchor), None) if doc else None

    def doc_of_ref(self, text: str, from_path: str | None = None) -> tuple[dict | None, dict, list]:
        """(the document a reference names, the parsed reference, the revisions that exist). A reference without an id is the current document."""
        ref = parse_ref(text)
        if not ref['id'] and from_path:
            return self.docs.get(from_path), ref, []
        paths = self.by_id.get(id_key(ref['id']), [])
        if not paths:
            return None, ref, []
        if ref['revision']:
            match = next((p for p in paths if id_key(self.docs[p]['revision']) == id_key(ref['revision'])), None)
            return (self.docs[match] if match else None), ref, [self.docs[p]['revision'] for p in paths]
        return self.docs[paths[-1]], ref, [self.docs[p]['revision'] for p in paths]

    def resolve(self, text: str, from_path: str | None = None) -> dict:
        """What a document reference points at: status, the document, the unit, a table cell, and the newer revisions if it points at an old one."""
        doc, ref, revisions = self.doc_of_ref(text, from_path)
        out = {'ref': text, 'parsed': ref, 'status': 'resolved', 'document': None, 'unit': None, 'value': None, 'newer': [], 'latest': True, 'suggestions': [], 'message': ''}
        if doc is None:
            ids = sorted({self.docs[p]['id'] for p in self.docs})
            if revisions:
                out.update(status='dangling_revision', message=f"{ref['id']} exists, but not in revision {ref['revision']}. Revisions: {', '.join(revisions)}.", suggestions=revisions)
            else:
                out.update(status='dangling_document', message=f"No document with id {ref['id']!r} in the library.", suggestions=difflib.get_close_matches(ref['id'], ids, n=3, cutoff=0.6))
            return out
        out['document'] = {'path': doc['path'], 'id': doc['id'], 'revision': doc['revision'], 'ref': doc['ref'], 'title': doc['title'], 'status': doc['status']}
        siblings = self.by_id.get(id_key(doc['id']), [])
        newer = [self.docs[p]['revision'] for p in siblings if revision_key(self.docs[p]['revision']) > revision_key(doc['revision'])]
        out.update(newer=newer, latest=not newer)
        if not ref['anchor']:
            return out
        unit = self.unit_of(doc['path'], ref['anchor'])
        if unit is None:
            anchors = [u['anchor'] for u in doc['parsed']['units']]
            out.update(status='dangling_anchor', message=f"{doc['ref']} has no unit {ref['anchor']!r}.", suggestions=difflib.get_close_matches(ref['anchor'], anchors, n=3, cutoff=0.6))
            return out
        out['unit'] = brief_unit(unit)
        if ref['sub']:
            cell = self._cell(unit, ref['sub'])
            if cell is None:
                out.update(status='dangling_locator', message=f"{ref['anchor']} has no row and column {ref['sub']!r}.")
            else:
                out['value'] = cell
                found = self._find(unit, ref['sub'])
                if found and found[1] is not None:
                    out['typed'] = found[0]['cells'][found[1]].get('typed')   # the cell as a number with its unit, when it is one
                    out['column'] = (unit.get('column_names') or unit.get('columns'))[found[1]]
        return out

    @staticmethod
    def _find(unit: dict, sub: str):
        """(the row, the column index or None) a table locator such as `M5, steel, Torque` names, or None."""
        if unit['kind'] != 'table':
            return None
        parts = [part.strip() for part in sub.split(',')]
        columns = [id_key(column) for column in (unit.get('column_names') or unit.get('columns', []))]
        column = parts[-1] if len(parts) > 1 and id_key(parts[-1]) in columns else None
        keys = parts[:-1] if column else parts
        row = Index._row(unit, keys)
        return (row, (columns.index(id_key(column)) if column else None)) if row else None

    @staticmethod
    def _row(unit: dict, keys: list[str]):
        """The row a locator names: by its leading cells, or, when several rows share them (one for each condition), by `line N`, the line of the row in the MT file."""
        wanted = re.fullmatch(r'line\s+(\d+)', keys[0], re.I) if len(keys) == 1 else None
        for row in unit.get('rows', []):
            if wanted:
                if row['locator'].get('mt_line') == int(wanted.group(1)):
                    return row
                continue
            cells = [cell.get('text', '') for cell in row['cells']]
            if len(keys) <= len(cells) and all(id_key(cells[i]) == id_key(key) for i, key in enumerate(keys)):
                return row
        return None

    @staticmethod
    def _cell(unit: dict, sub: str) -> str | None:
        """`M5, medium` in a table: the row whose first cell is M5, the column headed medium. A table with a key of several columns writes them all:
        `M5, steel, Torque` is the row whose first two cells are M5 and steel, in the column headed Torque. Without a column the whole row comes back."""
        if unit['kind'] != 'table':
            return None
        parts = [part.strip() for part in sub.split(',')]
        columns = [id_key(column) for column in (unit.get('column_names') or unit.get('columns', []))]
        column = parts[-1] if len(parts) > 1 and id_key(parts[-1]) in columns else None
        keys = parts[:-1] if column else parts
        row = Index._row(unit, keys)
        if row is None:
            return None
        cells = [cell.get('text', '') for cell in row['cells']]
        return cells[columns.index(id_key(column))] if column else ' | '.join(cells)

    def element(self, doc: dict, name_path: list[str]) -> tuple[dict | None, str]:
        """(element info, the name looked for) for a path such as `PaperPlane.span` or `span` in the document's subject model."""
        names = list(name_path)
        about = (doc['parsed'].get('about') or {}).get('object') or ''
        stems = {str(about).split('.')[-1], Path(doc['model'] or '').stem}
        if len(names) > 1 and names[0] in stems:
            names = names[1:]
        name = names[0] if names else ''
        return doc['elements'].get(name), name

    # ----- providers -----
    def _add(self, kind, source, target, via, status='resolved', note=''):
        self.links.append({'kind': kind, 'from': source, 'to': target, 'via': via, 'status': status, 'note': note})

    def _source(self, doc, unit=None):
        return {'type': 'unit' if unit else 'doc', 'path': doc['path'], 'anchor': unit['anchor'] if unit else None, 'ref': ref_text(doc['ref'], unit['anchor'] if unit else None),
                'title': unit.get('title') or unit.get('text', '')[:80] if unit else doc['title'], 'line': unit['locator'].get('mt_line') if unit else None,
                'standing': (unit.get('state') or unit.get('role') or ('assumption' if unit.get('statementType') == 'assumption' else None)) if unit else None}   # a rejected decision must not read as a rule

    def _reference_link(self, doc, unit, kind, text, via):
        found = self.resolve(text, doc['path'])
        if found['unit']:
            target = {'type': 'unit', 'path': found['document']['path'], 'anchor': found['unit']['anchor'], 'ref': ref_text(found['document']['ref'], found['unit']['anchor']),
                      'title': found['unit']['title']}
        elif found['document']:
            target = {'type': 'doc', 'path': found['document']['path'], 'ref': found['document']['ref'], 'title': found['document']['title']}
        else:
            target = {'type': 'unit', 'ref': text, 'title': text}
        status = 'resolved' if found['status'] == 'resolved' else 'dangling'
        note = found['message'] or (f"revision {', '.join(found['newer'])} exists" if found['newer'] else '')
        if found['status'] == 'resolved' and found['newer']:
            status = 'superseded'
        self._add(kind, self._source(doc, unit), target, via, status, note)

    def _declared(self, doc):
        parsed = doc['parsed']
        about = parsed.get('about') or {}
        if about.get('object'):
            target = {'type': 'model', 'path': doc['model'], 'ref': str(about['object']), 'title': str(about['object'])} if doc['model'] else {'type': 'model', 'ref': str(about['object']), 'title': str(about['object'])}
            self._add('ABOUT', self._source(doc), target, 'about', 'resolved' if doc['model'] else 'dangling', '' if doc['model'] else f"No model named {about['object']} in this project.")
        if parsed['descriptor'].get('supersedes'):
            self._reference_link(doc, None, 'SUPERSEDES', parsed['descriptor']['supersedes'], 'supersedes')
        self._requires(doc)
        for unit in parsed['units']:
            for key, kind in (('derivedFrom', 'DERIVES'), ('verifies', 'VERIFIES')):
                if unit.get(key):
                    self._reference_link(doc, unit, kind, unit[key], key)
            for name in unit.get('about') or []:
                targets = self.cells.things(name)
                for target in targets:
                    self._add('ABOUT', self._source(doc, unit), target, 'about')
                if not targets:
                    self._add('ABOUT', self._source(doc, unit), {'type': 'thing', 'ref': name, 'title': name}, 'about', 'dangling', f'Nothing in this project is named {name!r}: no parts list, document or model has it.')
            source = unit.get('from')
            if source and '(' not in source and ('#' in source or '@' in source or id_key(source.split('#')[0]) in self.by_id):
                self._reference_link(doc, unit, 'CITES', source, 'from')
            for key, kind in (('quotes', 'QUOTES'), ('when', 'WHEN')):
                if unit.get(key):
                    self._reference_link(doc, unit, kind, f"#{unit[key]}", key)
            for key, kind in (('binds', 'BINDS'), ('controls', 'CONTROLS')):
                if unit.get(key):
                    self._element_link(doc, unit, kind, str(unit[key]), key)
            check = unit.get('check')
            if check:
                evaluator = check['evaluator']
                if evaluator['evaluator'] == 'model.parameter':
                    self._element_link(doc, unit, 'CONSTRAINS', f"{(evaluator.get('args') or {}).get('name', check['quantity'])}", 'check')
                else:
                    self._evaluator_link(doc, unit, evaluator['evaluator'], evaluator.get('quantity') or check['quantity'])
            reply = unit.get('header', {}).get('inReplyTo')
            if unit['kind'] == 'message' and reply:
                found = self._messages.get(reply)
                if found:
                    self._add('REPLIES_TO', self._source(doc, unit), {'type': 'unit', 'path': found[0], 'anchor': found[1]['anchor'], 'ref': ref_text(self.docs[found[0]]['ref'], found[1]['anchor']),
                                                                        'title': found[1].get('title') or ''}, 'inReplyTo')
                else:
                    self._add('REPLIES_TO', self._source(doc, unit), {'type': 'external', 'ref': reply, 'title': reply}, 'inReplyTo', 'external', 'The message it answers is not in the library.')
            if unit['kind'] == 'attachment':
                self._attachment_link(doc, unit)

    def _requires(self, doc):
        """REQUIRES links: the `requires { ... }` section, and the standard ids written under a section titled normative references (found even when the standard is not held)."""
        wanted = {}
        for row in doc['parsed'].get('requires') or []:
            wanted.setdefault(id_key(parse_ref(row['ref'])['id']), (row['ref'], 'requires', row['line']))
        for unit in doc['parsed']['units']:
            if not any(NORMATIVE.search(title) for title in unit.get('path') or []) and not (unit['kind'] in {'section', 'clause'} and NORMATIVE.search(unit.get('title') or '')):
                continue
            for match in STANDARD_ID.finditer(' '.join(str(part) for part in (unit.get('title'), unit.get('text')) if part)):
                text = ' '.join(match.group(0).split()).rstrip('.,;:')
                wanted.setdefault(id_key(parse_ref(text)['id']), (text, 'normative references', unit['locator'].get('mt_line')))
        for key, (text, via, line) in wanted.items():
            if key == id_key(doc['id']):
                continue
            found = self.resolve(text, doc['path'])
            if found['status'] == 'resolved':
                state = 'superseded' if found['newer'] else 'held'
                target = {'type': 'doc', 'path': found['document']['path'], 'ref': found['document']['ref'], 'title': found['document']['title']}
            else:
                state = 'wrong_revision' if found['status'] == 'dangling_revision' else 'missing'
                target = {'type': 'unit', 'ref': text, 'title': text}   # not held: there is no path to point at
            target['written'] = text
            note = {'superseded': f"revision {', '.join(found['newer'])} exists", 'held': '', 'wrong_revision': found['message'], 'missing': f'{text} is not in the library.'}[state]
            self._add('REQUIRES', {**self._source(doc), 'line': line}, target, via, 'resolved' if state == 'held' else 'superseded' if state == 'superseded' else 'dangling', note)
            self.links[-1]['state'] = state
            self.links[-1]['revisions'] = found['suggestions'] if state == 'wrong_revision' else []

    def closure(self, path: str) -> dict:
        """Everything a document requires, directly and through what it requires: held, held in a newer revision, held in another revision, or not held."""
        root, seen, rows, cycles = self.docs[path], {path}, {}, []
        frontier = [(path, 1, [path])]
        while frontier:
            current, level, chain = frontier.pop(0)
            for link in self._out.get((current, None), []):
                if link['kind'] != 'REQUIRES':
                    continue
                target = link['to']
                key = target.get('path') or id_key(target['written'])
                who = self.docs[current]['ref']
                if key in rows:
                    rows[key]['required_by'].append(who)
                    continue
                if target.get('path') in chain:
                    cycles.append(f"{who} requires {target['ref']}, which requires it back")
                    continue
                rows[key] = {'ref': target['ref'], 'as_written': target['written'], 'state': link['state'], 'level': level, 'required_by': [who], 'via': link['via'],
                             'title': target.get('title') if link['state'] in {'held', 'superseded'} else '', 'revisions': link.get('revisions') or [], 'note': link['note']}
                if target.get('path') and target['path'] not in seen:
                    seen.add(target['path'])
                    frontier.append((target['path'], level + 1, [*chain, target['path']]))
        ordered = sorted(rows.values(), key=lambda row: (row['level'], row['ref']))
        counts = {state: sum(1 for row in ordered if row['state'] == state) for state in ('held', 'superseded', 'wrong_revision', 'missing')}
        return {'document': root['ref'], 'required': ordered, 'counts': counts, 'complete': not counts['missing'] and not counts['wrong_revision'], 'cycles': cycles}

    def wanted(self) -> list[dict]:
        """Documents that something requires and the library does not hold (or holds only in another revision), with who needs them."""
        found: dict = {}
        for link in self.links:
            if link['kind'] == 'REQUIRES' and link.get('state') in {'missing', 'wrong_revision'}:
                row = found.setdefault(id_key(parse_ref(link['to']['written'])['id']), {'ref': link['to']['written'], 'state': link['state'], 'held_revisions': link.get('revisions') or [], 'needed_by': []})
                if link['from']['ref'] not in row['needed_by']:
                    row['needed_by'].append(link['from']['ref'])
        return sorted(found.values(), key=lambda row: (-len(row['needed_by']), row['ref']))

    def _element_link(self, doc, unit, kind, expression: str, via: str):
        info, name = self.element(doc, [part.strip() for part in expression.split('.')])
        model = doc['model']
        if info and model:
            self._add(kind, self._source(doc, unit), {'type': 'element', 'path': model, 'name': name, 'ref': f"{Path(model).stem}.{name}", 'title': f"{Path(model).stem}.{name}", 'element': info['kind']}, via)
        else:
            reason = f"{Path(model).stem if model else 'the subject model'} has no parameter or output named {name!r}." if model else f"The document has no subject model, so {expression!r} cannot be resolved."
            self._add(kind, self._source(doc, unit), {'type': 'element', 'path': model or '', 'name': name, 'ref': expression, 'title': expression}, via, 'dangling', reason)

    def _evaluator_link(self, doc, unit, evaluator: str, quantity: str):
        from mtstudio.harness import builtin, evaluators  # noqa: F401  (builtin registers the evaluators)
        known = evaluator in evaluators.REGISTRY and quantity in evaluators.REGISTRY[evaluator].quantities()
        self._add('CONSTRAINS', self._source(doc, unit), {'type': 'evaluator', 'ref': f'{evaluator}.{quantity}', 'title': f'{evaluator}.{quantity}'}, 'check', 'resolved' if known else 'dangling',
                  '' if known else f'No evaluator quantity {evaluator}.{quantity}.')

    def _attachment_link(self, doc, unit):
        info = unit.get('attachment') or {}
        path = (self.root / doc['path']).parent / (info.get('file') or '')
        relative = path.relative_to(self.root).as_posix() if path.is_relative_to(self.root) else info.get('file', '')
        if not info.get('file') or not path.is_file():
            self._add('ATTACHES', self._source(doc, unit), {'type': 'file', 'path': relative, 'ref': info.get('file', ''), 'title': unit['text']}, 'attachment', 'dangling', 'The stored file is missing.')
            return
        import hashlib
        same = not info.get('sha256') or hashlib.sha256(path.read_bytes()).hexdigest() == info['sha256']
        self._add('ATTACHES', self._source(doc, unit), {'type': 'file', 'path': relative, 'ref': info['file'], 'title': unit['text']}, 'attachment', 'resolved' if same else 'stale',
                  '' if same else 'The stored file changed after it was recorded.')

    def _mention_targets(self, text: str, own: str | None):
        if not self._mention_pattern or not text:
            return
        seen = set()
        for match in self._mention_pattern.finditer(text):
            key = id_key(match.group(0))
            if key in self.by_id and key not in seen and (own is None or key != id_key(own)):
                seen.add(key)
                yield self.docs[self.by_id[key][-1]], match.group(0)

    def _mentions_in_document(self, doc):
        for unit in doc['parsed']['units']:
            text = ' '.join(str(part) for part in (unit.get('title'), unit.get('text'), unit.get('statement'), unit.get('rationale')) if part)
            for target, matched in self._mention_targets(text, doc['id']):
                self._add('MENTIONS', self._source(doc, unit), {'type': 'doc', 'path': target['path'], 'ref': target['ref'], 'title': target['title']}, matched, 'mentioned')
            if unit['kind'] == 'table':
                self._cell_links(doc, unit)

    def _cell_links(self, doc, unit):
        """One link from a table to each thing its cells name, with the cells that name it."""
        grouped: dict = {}
        for hit in self.cells.in_table(doc, unit):
            grouped.setdefault((hit['target']['ref'], hit['status']), []).append(hit)
        for hits in grouped.values():
            self._add('MENTIONS', self._source(doc, unit), hits[0]['target'], hits[0]['text'], hits[0]['status'], hits[0]['note'])
            self.links[-1]['cells'] = [{key: hit[key] for key in ('row', 'column', 'heading', 'key', 'text')} for hit in hits]

    def _mentions_in_model(self, model: str):
        try:
            text = (self.root / model).read_text(encoding='utf-8-sig')
        except (OSError, UnicodeError):
            return
        for target, matched in self._mention_targets(text, None):
            self._add('MENTIONS', {'type': 'model', 'path': model, 'anchor': None, 'ref': Path(model).stem, 'title': Path(model).stem, 'line': None},
                      {'type': 'doc', 'path': target['path'], 'ref': target['ref'], 'title': target['title']}, matched, 'mentioned')

    # ----- questions -----
    def outgoing(self, path: str, anchor: str | None = None) -> list[dict]:
        """The links that start at a unit, or at the document itself (anchor None) and all its units."""
        if anchor is not None:
            return list(self._out.get((path, anchor), []))
        return [link for (p, _), rows in self._out.items() if p == path for link in rows]

    def backlinks(self, path: str, anchor: str | None = None) -> list[dict]:
        """The links that end at a unit, or at the document and all its units (anchor None)."""
        if anchor is not None:
            return list(self._back.get(f'unit:{path}#{anchor}', []))
        rows = list(self._back.get(f'doc:{path}', []))
        for key, links in self._back.items():
            if key.startswith(f'unit:{path}#'):
                rows += links
        return rows

    def element_backlinks(self, model: str, name: str | None = None) -> list[dict]:
        """Every link that ends at a model, or at one parameter or output of it: the documents that govern it."""
        rows = []
        for key, links in self._back.items():
            if (name is None and key == f'model:{model}') or (key.startswith(f'element:{model}:') and (name is None or key == f'element:{model}:{name}')):
                rows += links
        return rows

    def about(self, name: str) -> dict:
        """What the documents say about one thing, such as the part `P-118`: `says`, the statements that name it with `about`, and `named`, the tables with a cell that only has its name in it."""
        key = id_key(name)
        says = [link for link in self.links if link['kind'] == 'ABOUT' and link['from'].get('anchor') and key in {id_key(link['to'].get('part')), id_key(link['to'].get('ref'))}]
        named = [link for link in self.links if link.get('cells') and id_key(link['to'].get('part')) == key]
        return {'is': self.cells.parts.get(key) or [], 'says': says, 'named': named}

    def mentions_of(self, text: str) -> list[dict]:
        """Every link whose target document has this id (how a standard is referred to across the library)."""
        paths = self.by_id.get(id_key(text), [])
        rows = []
        for path in paths:
            rows += self.backlinks(path)
        return rows

    def issues(self, path: str) -> list[dict]:
        """What is wrong or worth a look in one document: broken and outdated references, stale raw files, values that drifted from the model."""
        doc = self.docs.get(path)
        if doc is None:
            return [{'level': 'error', 'kind': 'unreadable', 'anchor': None, 'line': None, 'message': self.errors.get(path, 'The document cannot be read.')}]
        found = []
        for link in self.outgoing(path):
            where = {'anchor': link['from'].get('anchor'), 'line': link['from'].get('line'), 'ref': link['to'].get('ref')}
            if link['status'] == 'dangling':
                found.append({'level': 'warning', 'kind': 'dangling', **where, 'message': f"{link['via']} {link['to'].get('ref')}: {link['note']}"})
            elif link['status'] == 'superseded':
                found.append({'level': 'warning', 'kind': 'superseded', **where, 'message': f"{link['via']} {link['to'].get('ref')}: {link['note']}."})
            elif link['status'] == 'stale':
                found.append({'level': 'error', 'kind': 'stale', **where, 'message': f"{link['to'].get('ref')}: {link['note']}"})
        found += self._native_issues(doc) + self._drift(doc) + self._review_issues(doc) + self._duplicate_issues(doc)
        return sorted(found, key=lambda row: (row['level'] != 'error', row.get('line') or 0))

    def _native_issues(self, doc) -> list[dict]:
        rows = []
        state = library.native_state(self.root, doc['path'], doc['parsed'])
        if state and (state.get('missing') or not state.get('matches')):
            rows.append({'level': 'error', 'kind': 'stale', 'anchor': None, 'line': None, 'ref': state['file'],
                         'message': f"The raw file {state['file']} is missing." if state.get('missing') else f"The raw file {state['file']} changed after it was translated, so the translation is stale."})
        for unit in doc['parsed']['units']:
            header = unit.get('header') or {}
            if unit['kind'] == 'message' and header.get('file') and header.get('sha256'):
                path = (self.root / doc['path']).parent / header['file']
                import hashlib
                if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != header['sha256']:
                    rows.append({'level': 'error', 'kind': 'stale', 'anchor': unit['anchor'], 'line': unit['locator'].get('mt_line'), 'ref': header['file'],
                                 'message': f"The raw message {header['file']} is missing or changed."})
        return rows

    def _review_issues(self, doc) -> list[dict]:
        """A unit marked reviewed whose content changed after the ledger recorded the review."""
        from mtstudio.documents import evidence
        return evidence.changed_since_review(self.root, self.project, doc)   # with no project, the shared ledger: a standard read on its own still says it changed (R2-P08)

    def _duplicate_issues(self, doc) -> list[dict]:
        """Two documents with the same id and revision: a reference to either one would be a guess."""
        same = [path for path in self.by_id.get(id_key(doc['id']), []) if path != doc['path'] and revision_key(self.docs[path]['revision']) == revision_key(doc['revision'])]
        if not same:
            return []
        return [{'level': 'error', 'kind': 'duplicate', 'anchor': None, 'line': None, 'ref': doc['ref'],
                 'message': f"{doc['ref']} is also the id and revision of {', '.join(same)}. A reference to it cannot tell them apart: change a revision or remove one."}]

    def _drift(self, doc) -> list[dict]:
        """A cited value bound to a model parameter must still equal that parameter's value in the model."""
        rows = []
        parameters = library.model_parameters(self.root, doc['model'])
        for unit in doc['parsed']['units']:
            if not unit.get('binds') or not unit.get('quantity'):
                continue
            name = self.element(doc, [part.strip() for part in str(unit['binds']).split('.')])[1]
            current = parameters.get(name)
            if not current:
                continue
            quantity = unit['quantity']
            same = _same(quantity, current)
            if not same:
                rows.append({'level': 'warning', 'kind': 'drift', 'anchor': unit['anchor'], 'line': unit['locator'].get('mt_line'), 'ref': unit['binds'],
                             'message': f"{unit['anchor']} says {quantity['value']:g} {quantity['unit']}, but {unit['binds']} is {current['value']:g} {current['unit']} in the model."})
        return rows


def _same(quantity: dict, current: dict) -> bool:
    """Is a cited quantity equal to a model parameter's value (after converting units)?"""
    from mtstudio.harness import units
    if not quantity['unit'] and not current['unit']:
        return quantity['value'] == current['value']
    try:
        converted = units.convert(quantity['value'], quantity['unit'], current['unit'])
    except ValueError:
        return False
    return abs(converted - current['value']) <= 1e-9 * max(1.0, abs(current['value']))


def brief_unit(unit: dict) -> dict:
    keys = ('anchor', 'kind', 'title', 'text', 'statement', 'modality', 'review', 'confidence', 'locator', 'limit', 'check', 'quantity', 'path')
    return {key: unit.get(key) for key in keys if unit.get(key) is not None}


_CACHE: dict = {}


def _stamp(root: Path, project: str | None) -> tuple:
    """What the index depends on: every file under the Standards and the project folders (documents, models, and the raw files, messages and
    attachments beside them: a changed raw file makes a translation stale), by name, time and size. One walk that reads the sizes and times the
    directory listing already carries, so it costs a few microseconds a file."""
    root = Path(root)
    base = root / library.USER
    folders = [root / library.STANDARDS]
    if project:
        folders.append(base / project)
    elif project != '' and base.is_dir():
        folders += [folder for folder in sorted(base.iterdir()) if folder.is_dir() and folder.name != 'old']
    rows: list = []

    def walk(folder: str):
        try:
            with os.scandir(folder) as entries:
                for entry in sorted(entries, key=lambda e: e.name):
                    if entry.is_symlink():
                        continue
                    if entry.is_dir():
                        walk(entry.path)
                    else:
                        stat = entry.stat()
                        rows.append((entry.path, stat.st_mtime_ns, stat.st_size))
        except OSError:
            pass

    for folder in folders:
        walk(str(folder))
    return tuple(rows)


def index_for(root: Path, project: str | None = None) -> Index:
    """The index of a project (and the shared Standards), cached until a document or a model of it changes."""
    root = Path(root).resolve()
    stamp = _stamp(root, project)
    key = (str(root), project)
    hit = _CACHE.get(key)
    if hit and hit[0] == stamp and unchanged(hit[2]):
        return hit[1]
    held = just_saved(stamp)      # before the files are read
    index = Index(root, project).build()
    _CACHE[key] = (stamp, index, held)
    return index
