"""The document register: which documents exist, what each one is, and one document read in full with its values resolved.

Documents live in two places:
  - `User Library/<project>/Documents/...`: a project's specifications, manuals, reports and its imported files;
  - `Standards/...`: the shared collection, such as standards used by many projects.
Only `.mt` files that declare `role Document` count. Every path is relative to the library root and checked to stay inside it.
"""
from __future__ import annotations

import contextlib
import hashlib
import os
import re
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path

from mtstudio.disk_cache import just_saved, unchanged
from mtstudio.documents.parser import DocumentError, parse_document
from mtstudio.documents import role
from mtstudio.documents.role import is_document_file, is_document_source

STANDARDS = 'Standards'
USER = 'User Library'
TEMPLATES = 'Templates'   # <project>/Documents/Templates and Standards/Templates: documents to start new ones from, not listed as documents
INTERPOLATION = re.compile(r'\{([^{}]{1,120})\}')


def _projects(root: Path) -> list[str]:
    user = root / USER
    return sorted(p.name for p in user.iterdir() if p.is_dir() and p.name != 'old') if user.is_dir() else []


def _inside(path: Path, folder: Path) -> bool:
    try:
        return not path.is_symlink() and path.resolve().is_relative_to(folder.resolve())
    except OSError:
        return False


def _template_home(root: Path, directory: str) -> bool:
    """`directory` holds the templates folder New document reads: <project>/Documents or the Standards."""
    parts = Path(directory).resolve().relative_to(root).parts
    return parts == (STANDARDS,) or (len(parts) == 3 and parts[0] == USER and parts[2] == 'Documents')


def document_paths(root: Path, project: str | None = None) -> list[str]:
    """Every document of one project plus the shared Standards, as library-relative paths. No project (None) is every project; the empty name is the Standards alone."""
    root = Path(root).resolve()
    if project and project not in _projects(root):   # '..' or a name that is no project would walk the whole library (DOC-009)
        if not isinstance(project, str) or re.search(r'[\\/]|^\.+$', project):
            raise ValueError(f'{project!r} is not a project of the User Library.')
        project = ''   # a model outside the User Library (the Standard Library, say) has no project: only the shared Standards
    folders = [root / STANDARDS] + [root / USER / name for name in ([project] if project else [] if project == '' else _projects(root))]
    candidates = []
    for folder in folders:
        if not folder.is_dir() or not _inside(folder, root):
            continue
        # One walk that does not follow links: a link is skipped by name, so no file needs resolving (that cost two system calls per file and dominated every request).
        for directory, subfolders, names in os.walk(folder, followlinks=False):
            subfolders[:] = [name for name in subfolders if not name.startswith('.') and not (name == TEMPLATES and _template_home(root, directory)) and not os.path.islink(os.path.join(directory, name))]   # only <project>/Documents/Templates and Standards/Templates: a Templates folder of the person's own stays listed (R2-P25)   # .trash holds deleted documents (DOC-011), Templates the starting points (DOC-083)
            for name in names:
                if name.endswith('.mt'):
                    full = os.path.join(directory, name)
                    if not os.path.islink(full):
                        candidates.append(full)
    role.warm(candidates)   # the files not looked at yet are opened several at a time
    found = [Path(full).relative_to(root).as_posix() for full in candidates if is_document_file(full)]
    return sorted(found, key=str.casefold)


def safe_path(root: Path, relative: str, *, must_exist: bool = True) -> Path:
    """The absolute path of a document, refused unless it is an .mt file under User Library or Standards."""
    root = Path(root).resolve()
    if not isinstance(relative, str) or not relative.endswith('.mt') or '\\' in relative or relative.startswith('/'):
        raise ValueError('Choose a document (.mt) of the library.')
    path = (root / relative).resolve()
    if not (path.is_relative_to(root / USER) or path.is_relative_to(root / STANDARDS)):
        raise ValueError('Documents live under User Library or Standards.')
    if must_exist and not path.is_file():
        raise ValueError(f'There is no document {relative}.')
    return path


def project_of(relative: str) -> str | None:
    if not isinstance(relative, str):
        return None
    parts = relative.split('/')
    return parts[1] if len(parts) > 2 and parts[0] == USER else None


def reference(parsed: dict) -> str:
    """`PP-SPEC-001@A`: the id of one document revision."""
    descriptor = parsed['descriptor']
    return f"{descriptor.get('id') or parsed['name']}@{descriptor.get('revision') or '-'}"


_PARSED: dict = {}
_LOCKS: dict = {}
_GUARD = threading.Lock()


@contextlib.contextmanager
def named_lock(key: str):
    """One writer at a time for whatever `key` names (a document file, a project's cited values): a read-modify-write of a document is not interleaved with another one, so no update is lost."""
    with _GUARD:
        lock = _LOCKS.setdefault(key.lower(), threading.RLock())
    with lock:
        yield


def locked(root: Path, relative: str):
    return named_lock(str(safe_path(root, relative, must_exist=False)))
LEVELS = {'written': 'written in MT', 0: 'record', 1: 'cited', 2: 'structured', 3: 'interpreted'}


def preload(root: Path, relatives: list[str]) -> None:
    """Read and parse many documents at once (the reading is waiting, and waiting overlaps); each lands in the same cache parsed_document uses."""
    if len(relatives) < 8:
        return
    from concurrent.futures import ThreadPoolExecutor

    def one(relative):
        try:
            parsed_document(root, relative)
        except (DocumentError, ValueError, OSError):
            pass   # build reports it, with the reason
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(one, relatives))


def parsed_document(root: Path, relative: str) -> dict:
    """The parsed document, cached until its file changes. The result is shared: callers must not change it (`read` parses its own copy)."""
    path = safe_path(root, relative)
    stat = path.stat()
    stamp = (stat.st_mtime_ns, stat.st_size)
    hit = _PARSED.get(str(path))
    if hit and hit[0] == stamp and unchanged(hit[2]):
        return hit[1]
    held = just_saved([(path, stat.st_mtime_ns)])
    key = f'{path}|{stat.st_mtime_ns}|{stat.st_size}'
    parsed = None if held else _disk().get(key)   # parsed by an earlier process: a restart does not pay for the library again
    if parsed is None:
        parsed = parse_document(source_text(path))
        if not held:
            _disk().put_later(key, parsed)   # written by the cache's own thread: a write costs milliseconds and a cold index makes a thousand
    _PARSED[str(path)] = (stamp, parsed, held)
    return parsed


_DISK = None


def _disk():
    """The parsed documents kept on disk, filed under the version of the code that parses them (mtstudio/disk_cache.py). Off in the test suite unless a test turns it on."""
    global _DISK
    if _DISK is None:
        from mtstudio.disk_cache import DiskCache, content_version
        _DISK = DiskCache('documents', content_version('documents', 'language'), limit_mb=256)
    return _DISK


def level_of(parsed: dict):
    """How far a document is translated: 'written' (authored in MT), 0 a record, 1 cited units only, 2 structured, 3 with proposals (docs/architecture/MT_DOCUMENTS.md §14.6)."""
    if not parsed.get('source'):
        return 'written'
    reviewed = [unit for unit in parsed['units'] if unit.get('review')]
    if not parsed['units']:
        return 0
    if any(unit['kind'] in {'requirement', 'decision'} for unit in reviewed):
        return 3
    return 2 if reviewed else 1


def native_state(root: Path, relative: str, parsed: dict) -> dict | None:
    """The raw file beside a document and whether it still matches the hash recorded when it was translated. None for a document with no raw file."""
    source = parsed.get('source') or {}
    if not source.get('native'):
        return None
    path = safe_path(root, relative)
    raw = path.parent / source['native']
    if not (_inside(raw, path.parent) and raw.is_file()):
        return {'file': source['native'], 'missing': True}
    digest = hashlib.sha256(raw.read_bytes()).hexdigest()
    return {'file': source['native'], 'path': raw.relative_to(Path(root).resolve()).as_posix(), 'bytes': raw.stat().st_size, 'sha256': digest, 'matches': digest == source.get('sha256')}


def summary(root: Path, relative: str) -> dict:
    """One line of the register. A document that does not parse is still listed, with its error."""
    row = {'path': relative, 'project': project_of(relative), 'name': Path(relative).stem, 'error': None}
    try:
        parsed = parsed_document(root, relative)
    except (OSError, UnicodeError, ValueError) as error:
        return {**row, 'error': str(error)}
    descriptor, counts = parsed['descriptor'], {}
    for unit in parsed['units']:
        counts[unit['kind']] = counts.get(unit['kind'], 0) + 1
    to_review = sum(1 for unit in parsed['units'] if unit.get('review') == 'extracted') + sum(
        1 for unit in parsed['units'] if unit['kind'] == 'table' for r in unit.get('rows', []) if r.get('review') == 'extracted')
    return {**row, 'name': parsed['name'], 'reference': reference(parsed), 'summary': parsed['summary'], 'about': parsed['about'],
            **{key: descriptor.get(key) for key in ('id', 'title', 'revision', 'status', 'date', 'profile', 'genre', 'phase', 'origin', 'issuer')},
            'document_type': descriptor.get('documentType'),
            'content_authority': descriptor.get('contentAuthority') or ('native' if parsed['source'] else 'mt'),
            'native': (parsed['source'] or {}).get('native'), 'counts': counts, 'requirements': counts.get('requirement', 0), 'to_review': to_review,
            'level': level_of(parsed), 'level_name': LEVELS[level_of(parsed)], 'mode': (parsed['source'] or {}).get('mode') or ('archive' if (parsed['source'] or {}).get('native') else None),
            'system': (parsed['source'] or {}).get('system'), 'uri': (parsed['source'] or {}).get('uri')}


def listing(root: Path, project: str | None = None) -> dict:
    from mtstudio.documents import starters
    return {'project': project, 'documents': [summary(root, path) for path in document_paths(root, project)], 'templates': starters.templates(root, project)}


# ----- the subject model and values in text -----

def subject_model(root: Path, relative: str, parsed: dict) -> str | None:
    """The model the document is about: `<object>.mt` in the document's project that is not itself a document."""
    about = parsed.get('about') or {}
    name = about.get('instanceOf') or about.get('object')
    return model_named(root, relative, str(name).split('.')[-1]) if name else None


def model_named(root: Path, relative: str, name: str) -> str | None:
    """`<name>.mt` in the document's project that is not itself a document: the subject, or another model the text names (`{Wheel.mass}`)."""
    project = project_of(relative)
    if not name or not project or not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', name):
        return None
    folder = Path(root).resolve() / USER / project
    for path in sorted(folder.rglob(f'{name}.mt')):
        if _inside(path, folder) and not is_document_file(path):
            return path.relative_to(Path(root).resolve()).as_posix()
    return None


def model_parameters(root: Path, model: str | None) -> dict:
    """name -> {value, unit} for every parameter with a plain number default."""
    if not model:
        return {}
    from mtstudio.language.mt_descriptor import parse_descriptor
    try:
        parsed = parse_descriptor((Path(root) / model).read_text(encoding='utf-8-sig'))
    except (OSError, ValueError):
        return {}
    values = {}
    for row in parsed.get('parameters', []):
        node, sign = row.get('default') or {}, 1.0
        if node.get('kind') == 'unary' and node.get('operator') == '-':
            node, sign = node.get('operand') or {}, -1.0
        if node.get('kind') == 'number':
            values[row['id']] = {'value': sign * node['value'], 'unit': node.get('unit', '')}
    return values


def _resolve(expression: str, about: dict | None, parameters: dict, model: str | None, revision: str, *, others=None) -> dict:
    """One `{...}` of a document: a parameter of the subject model, or an output that building a model gives (mass, size, material;
    model_values.py) once the model has been measured at its present revision. `others(name)` finds another model of the project."""
    from mtstudio.documents import model_values
    path = [part.strip() for part in expression.strip().split('.')]
    subject = str((about or {}).get('object', '')).split('.')[-1]
    if len(path) == 2 and path[0] == subject:
        path = path[1:]
    if len(path) == 1 and path[0] in parameters:
        value = parameters[path[0]]
        return {'expression': expression, 'resolved': True, 'value': value['value'], 'unit': value['unit'],
                'text': f"{value['value']:g} {value['unit']}".strip(), 'kind': 'computed',
                'source': f'parameter {path[0]} of {model}', 'revision': revision}
    target, target_revision = model, revision
    if len(path) == 2 and others:
        target = others(path[0])
        if target:
            path, target_revision = path[1:], None
            if path[0] in (other := model_parameters(others.root, target)):
                value = other[path[0]]
                return {'expression': expression, 'resolved': True, 'value': value['value'], 'unit': value['unit'],
                        'text': f"{value['value']:g} {value['unit']}".strip(), 'kind': 'computed',
                        'source': f'parameter {path[0]} of {target}', 'revision': model_values.revision_of(others.root, target)}
    if len(path) == 1 and path[0] in model_values.OUTPUTS and target:
        entry = model_values.cached(others.root, target, target_revision) if others else None
        if entry is None:
            return {'expression': expression, 'resolved': False, 'pending': True, 'model': target, 'text': '{' + expression + '}',
                    'note': f'{Path(target).stem} has not been measured since it last changed.'}
        if entry.get('error'):
            return {'expression': expression, 'resolved': False, 'pending': False, 'model': target, 'text': '{' + expression + '}', 'note': entry['error']}
        value = model_values.shown(path[0], entry)
        return {'expression': expression, 'resolved': True, **value, 'kind': 'measured', 'note': entry.get('note') or '',
                'source': f'{path[0]} of {target}, measured from the built model', 'revision': entry['revision']}
    return {'expression': expression, 'resolved': False, 'text': '{' + expression + '}',
            'note': 'Not a parameter of the subject model, nor one of ' + ', '.join(model_values.OUTPUTS) + '.'}


class _Models:
    """Finds another model of the document's project by name, once per name in one read."""

    def __init__(self, root: Path, relative: str):
        self.root, self.relative, self._found = Path(root), relative, {}

    def __call__(self, name: str) -> str | None:
        if name not in self._found:
            self._found[name] = model_named(self.root, self.relative, name)
        return self._found[name]


def source_text(path: Path) -> str:
    """The text of a document file. A file that is not UTF-8 is a DocumentError that says so, not a crash of the whole register (R2-P01)."""
    try:
        return Path(path).read_text(encoding='utf-8-sig')
    except UnicodeDecodeError as error:
        raise DocumentError(f'{Path(path).name} is not UTF-8 text (byte {error.start}): save it as UTF-8 and it reads.') from error


def read(root: Path, relative: str, source: str | None = None) -> dict:
    """One document: its source, the parsed container and units, the subject model, and every {value} in its text resolved.

    With `source`, the document as that unsaved text reads (the page beside the code while a person types); nothing is written, and the
    register row and the links are still those of the file on disk."""
    path = safe_path(root, relative)
    source_given = source is not None
    try:
        source = source_text(path) if source is None else source
    except DocumentError as error:   # not UTF-8 text: said, and the register still lists the others (R2-P01)
        return {'path': relative, 'source': '', 'error': str(error), 'content_hash': ''}
    try:
        parsed = parse_document(source)
    except DocumentError as error:
        return {'path': relative, 'source': source, 'error': str(error), 'content_hash': _hash(source)}
    model = subject_model(root, relative, parsed)
    revision = hashlib.sha1((Path(root) / model).read_bytes()).hexdigest()[:12] if model else ''
    parameters = model_parameters(root, model)
    native_authority = (parsed['descriptor'].get('contentAuthority') == 'native') or bool(parsed['source'])
    others = _Models(root, relative)
    cited = references(parsed)
    for unit in parsed['units']:
        if not native_authority:   # text taken from outside is never evaluated
            found = [cited(match) if match.startswith('#') else _resolve(match, parsed['about'], parameters, model, revision, others=others) for match in INTERPOLATION.findall(unit.get('text') or '')]
            if found:
                unit['text_values'] = found   # not 'values': a table keeps its value headings there
            if unit['kind'] == 'table':
                _fill_parts_list(root, unit, parsed['about'], model, others)
            for row in unit.get('rows', []):
                for cell in row['cells']:
                    if 'expression' in cell and (cell.get('typed') or {}).get('kind') != 'formula':   # a formula cell is worked out from the table's variables in a lookup, not read from the model
                        cell['value'] = _resolve(cell['expression'], parsed['about'], parameters, model, revision, others=others)
    from mtstudio.documents import vocabulary   # each unit an instance of its block class; profile and type checked against the classes
    classes = vocabulary.classify(root, parsed)
    native = native_state(root, relative, parsed)
    from mtstudio.documents import links   # the index reads documents through this module, so it is imported here
    try:
        issues = links.index_for(root, project_of(relative)).issues(relative)
    except Exception as error:   # the register must still open when the index cannot be built
        issues = [{'level': 'warning', 'kind': 'index', 'anchor': None, 'line': None, 'message': f'The link index could not be built: {error}'}]
    from mtstudio.documents import model_values
    unknown = [{'level': 'warning', 'kind': 'value', 'anchor': unit['anchor'], 'line': (unit.get('locator') or {}).get('mt_line'),
                'message': f"{{{value['expression']}}} is not a parameter of {Path(model).stem if model else 'a model (the document is about no model)'} nor a measured value ({', '.join(model_values.OUTPUTS)}), so it stays as written."}
               for unit in parsed['units'] for value in [*(unit.get('text_values') or []), *(cell['value'] for row in unit.get('rows', []) for cell in row['cells'] if isinstance(cell.get('value'), dict))]
               if isinstance(value, dict) and value.get('resolved') is False and not value.get('pending') and not value.get('model') and not value.get('reference')]   # a misspelt {Plate.spn} is said, not left as braces on the page
    pending = sorted({value['model'] for unit in parsed['units'] for value in [*(unit.get('text_values') or []), *([unit['parts_list']] if isinstance(unit.get('parts_list'), dict) else []),
                      *(cell['value'] for row in unit.get('rows', []) for cell in row['cells'] if isinstance(cell.get('value'), dict))]
                      if isinstance(value, dict) and value.get('pending') and value.get('model')})
    failed = [{'level': 'warning', 'kind': 'measure', 'anchor': None, 'line': None, 'message': message}
              for message in sorted({value['note'] for unit in parsed['units'] for value in unit.get('text_values') or []
                                     if isinstance(value, dict) and value.get('model') and not value.get('pending') and value.get('resolved') is False})]
    failed += [{'level': 'warning', 'kind': 'measure', 'anchor': unit['anchor'], 'line': (unit.get('locator') or {}).get('mt_line'), 'message': f"Table {unit['anchor']}: {unit['parts_list']['note']}"}
               for unit in parsed['units'] if isinstance(unit.get('parts_list'), dict) and not unit['parts_list'].get('resolved') and not unit['parts_list'].get('pending')
               and unit['parts_list']['note'] not in {row['message'] for row in failed}]   # a model that did not build is said once
    from mtstudio.documents.parser import descriptor_issues
    unknown += [{'level': 'warning', 'kind': 'reference', 'anchor': unit['anchor'], 'line': (unit.get('locator') or {}).get('mt_line'), 'message': value['note']}
                for unit in parsed['units'] for value in unit.get('text_values') or [] if isinstance(value, dict) and value.get('reference') and value.get('resolved') is False]
    from mtstudio.documents import model_seen   # the model changed since the document was last saved or checked (DOC-039)
    outdated = [found] if (found := model_seen.issue(root, relative, model, revision) if source_given is False else None) else []
    from mtstudio.documents import figures as _figures
    issues = [*issues, *outdated, *classes['issues'], *unknown, *failed, *table_issues(parsed['units']), *history_issues(parsed), *layout_issues(parsed), *_figures.file_issues(root, relative, parsed), *({'level': 'error', 'kind': 'descriptor', 'anchor': None, 'line': None, 'message': message} for message in descriptor_issues(parsed['descriptor']))]
    return {'path': relative, 'source': source, 'content_hash': _hash(source), 'error': None, 'reference': reference(parsed),
            'summary_row': summary(root, relative), 'document': {key: parsed[key] for key in ('name', 'descriptor', 'about', 'source', 'summary', 'languages', 'revisions', 'approvals', 'blocks')},
            'units': [_flat(unit) for unit in parsed['units']], 'subject': model, 'subject_revision': revision, 'native': native,
            'interpolated': not native_authority, 'measure_needed': pending, 'level': level_of(parsed), 'level_name': LEVELS[level_of(parsed)], 'issues': issues,
            'classes': {'profile': classes['profile_class'], 'type': classes['type']}}


REFERENCE_WORDS = {'en': {'table': 'Table', 'figure': 'Figure', 'equation': 'Equation'}, 'sv': {'table': 'Tabell', 'figure': 'Figur', 'equation': 'Ekvation'}}


def references(parsed: dict):
    """cite('#T-1') -> what {#T-1} in a text prints (DOC-086): "Table 1" for a table, "Figure 2", "4.2" or the title of a section or clause,
    the number of a footnote. Numbers are those the page prints, so a renumbering is followed: T-4 is Table 4 when the tables are named
    T-n, otherwise the tables are counted in order."""
    units = parsed['units']
    code = str(((parsed.get('languages') or {}).get('written')) or 'en').lower().split('-')[0]
    words = REFERENCE_WORDS.get(code, REFERENCE_WORDS['en'])

    def number(kind: str, letter: str, anchor: str):
        same = [unit['anchor'] for unit in units if unit['kind'] == kind]
        own = [re.fullmatch(rf'{letter}-(\d+)', name) for name in same]
        if any(own):
            found = re.fullmatch(rf'{letter}-(\d+)', anchor)
            return found[1] if found else None
        return str(same.index(anchor) + 1)

    def cite(expression: str) -> dict:
        anchor = expression[1:].strip()
        unit = next((row for row in units if row['anchor'] == anchor), None)
        base = {'expression': expression, 'reference': True, 'ref': anchor}
        if unit is None:
            return {**base, 'resolved': False, 'note': f'{{{expression}}} names no line of this document: there is no {anchor}.'}
        kind = unit['kind']
        if kind in {'table', 'figure', 'equation'}:
            shown = number(kind, {'table': 'T', 'figure': 'F', 'equation': 'E'}[kind], anchor)
            text = f"{words[kind]} {shown}" if shown else anchor
            return {**base, 'resolved': True, 'kind': kind, 'number': shown, 'text': text}
        if kind == 'footnote':
            shown = str([row['anchor'] for row in units if row['kind'] == 'footnote'].index(anchor) + 1)
            return {**base, 'resolved': True, 'kind': 'footnote', 'number': shown, 'text': shown}
        if kind in {'section', 'clause', 'procedure'}:
            title = unit.get('title') or anchor
            return {**base, 'resolved': True, 'kind': kind, 'text': anchor if unit.get('native_anchor') else (title.split(' ', 1)[0] if re.match(r'\d+(\.\d+)*\s', title) else title)}
        return {**base, 'resolved': True, 'kind': kind, 'text': anchor}
    return cite


def layout_issues(parsed: dict) -> list[dict]:
    """A footnote no text cites never shows its number in the text (R2-P46); a title page after other blocks is no cover (R2-U36)."""
    rows = []
    cited = set()
    for unit in parsed['units']:
        for text in (unit.get('text'), unit.get('title'), unit.get('statement')):
            cited.update(match.strip() for match in re.findall(r'\{\s*#([^{}]+?)\s*\}', str(text or '')))
    for unit in parsed['units']:
        if unit['kind'] == 'footnote' and unit.get('anchor') not in cited:
            rows.append({'level': 'warning', 'kind': 'footnote', 'anchor': unit['anchor'], 'line': (unit.get('locator') or {}).get('mt_line'),
                         'message': f"Footnote {unit['anchor']} is cited nowhere: write {{#{unit['anchor']}}} where it belongs, or remove it."})
    blocks = parsed.get('blocks') or []
    if any(unit.get('kind') == 'titlepage' for unit in blocks[1:]) or any(unit['kind'] == 'titlepage' and len(unit.get('path') or []) for unit in parsed['units']):
        rows.append({'level': 'warning', 'kind': 'titlepage', 'anchor': None, 'line': None,
                     'message': 'A title page is the first block of the document: move it to the top, before every section.'})
    return rows


def _same_revision(row, said) -> bool:
    """A history row and the descriptor name the same revision: 1.10 is not 1.1, though both read as one number (R2-P31)."""
    def text(value):
        return value if isinstance(value, str) else f'{value}'
    if text(row) == text(said):
        return True
    try:
        return float(row) == float(said)   # the descriptor's 1.10 has already been read as the number 1.1
    except (TypeError, ValueError):
        return False


def history_issues(parsed: dict) -> list[dict]:
    """The revision history and approvals against the descriptor (DOC-088): the last row names the revision the descriptor says, dates are
    dates, and a released document that lists approvals has someone who approved it."""
    from datetime import date as day
    found, descriptor = [], parsed.get('descriptor') or {}
    rows, approvals = parsed.get('revisions') or [], parsed.get('approvals') or []
    say = lambda message: found.append({'level': 'warning', 'kind': 'history', 'anchor': None, 'line': None, 'message': message})
    if rows and descriptor.get('revision') and _same_revision(rows[-1]['revision'], descriptor['revision']) is False:
        say(f"The descriptor says revision {descriptor['revision']}, but the last row of the revision history is {rows[-1]['revision']}.")
    for row in [*rows, *approvals]:
        if row.get('date'):
            try:
                if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', str(row['date'])):   # 20261219 is not written YYYY-MM-DD, though Python would read it (R2-P31)
                    raise ValueError
                day.fromisoformat(row['date'])
            except ValueError:
                say(f"{row.get('revision') or row.get('role')}: {row['date']!r} is not a date written YYYY-MM-DD.")
    if approvals and descriptor.get('status') == 'released' and not any(row['role'] == 'approved' for row in approvals):
        say('The document is released, but its approvals name no one who approved it.')
    return found


COUNT_UNITS = {'-', '1', 'pcs', 'pc', 'st', 'ea', 'qty', 'count', 'no', 'no.', 'items', 'times', 'x'}   # a heading unit that counts, not a quantity


def table_issues(units_: list) -> list:
    """What is legal in a table but almost always a slip: a column named twice, a value in the wrong kind of unit for its column,
    a line of a grid left out, a footnote mark with no text, and a cell such as 1,000 whose number cannot be told (DOC-023, 027-029)."""
    from mtstudio.documents import tables
    from mtstudio.harness import units as unit_names
    found = []

    def say(unit, message, line=None):
        found.append({'level': 'warning', 'kind': 'table', 'anchor': unit['anchor'], 'line': line or (unit.get('locator') or {}).get('mt_line'), 'message': f"Table {unit['anchor']}: {message}"})

    for unit in units_:
        if unit.get('kind') != 'table':
            continue
        columns = unit.get('columns') or []
        names = [tables.split_heading(column)[0].casefold() for column in columns]
        for name in sorted({name for name in names if name and names.count(name) > 1}):
            say(unit, f'two columns are named {name!r}; a lookup cannot tell them apart.')
        wanted = [tables.split_heading(column)[1] for column in columns]
        for column in columns:   # [furlong]: kept as part of the name, never converted or checked (DOC-034)
            written = tables.HEADING_UNIT.search(column or '')
            if written and column.rstrip().endswith(']') and not unit_names.known(written.group(1)) and written.group(1).strip().casefold() not in COUNT_UNITS:
                say(unit, f"[{written.group(1)}] in {column!r} is not a unit the app knows, so its values are not converted or checked against other units.")
        if unit.get('rest_unused'):
            say(unit, '`rest` covers nothing: every cell is already stated, so the line can go.')
        for row in unit.get('rows') or []:
            line = (row.get('locator') or {}).get('mt_line')
            for column, unit_name, cell in zip(columns, wanted, row.get('cells') or []):
                typed = cell.get('typed') or {}
                if unit_name and typed.get('unit') and unit_names.family(typed['unit']) and unit_names.family(unit_name) and unit_names.family(typed['unit']) != unit_names.family(unit_name):
                    say(unit, f"{cell.get('text')!r} is in {typed['unit']}, but the column {column!r} is in {unit_name}.", line)
                if tables.THOUSANDS.search(cell.get('text') or ''):
                    say(unit, f"{cell.get('text')!r} could be a thousand (English) or one (decimal comma), so it is kept as text: write 1000, or 1 for one.", line)
        axes = unit.get('axes') or []
        if len(axes) == 2 and (unit.get('statements') or unit.get('rows')):   # a grid's lines are read into rows, the first cell the member
            given = {(statement.get('members') or [None])[0] for statement in unit.get('statements') or []}
            given |= {((row.get('cells') or [{}])[0].get('text') or '').strip() for row in unit.get('rows') or []}
            missing = [member for member in axes[0].get('members') or [] if member not in given]
            if missing and len(missing) < len(axes[0].get('members') or []):
                say(unit, f"{', '.join(map(str, missing))} {'has' if len(missing) == 1 else 'have'} no values; a lookup for {'it' if len(missing) == 1 else 'them'} finds nothing.")
        texts = (unit.get('read') or {}).get('marks') or {}
        used = {marker for row in [*(unit.get('rows') or []), *(unit.get('statements') or [])] for marker in row.get('marks') or []}
        for marker in sorted(used - set(texts)):
            say(unit, f'the mark {marker} has no footnote text: write it beside its first use (mark {marker} "...").')
    return found


def _fill_parts_list(root: Path, unit: dict, about: dict | None, model: str | None, others: _Models) -> None:
    """`table T-3 "Parts list" from Bicycle.parts;`: the rows come from the built model (model_values.py), one line per group of equal parts."""
    from mtstudio.documents import model_values
    source = str(unit.get('from') or '')
    name, _, word = source.rpartition('.')
    if word not in model_values.TABLE_WORDS or not name or '/' in name or '#' in name:
        return
    if unit.get('rows'):
        unit['parts_list'] = {'resolved': False, 'model': None, 'note': 'A parts list table is filled from the model: remove its rows.'}
        return
    target = model if name == str((about or {}).get('object', '')).split('.')[-1] and model else others(name)
    if not target:
        unit['parts_list'] = {'resolved': False, 'note': f'No model named {name} in this project.'}
        return
    entry = model_values.cached(root, target)
    if entry is None:
        unit['parts_list'] = {'resolved': False, 'pending': True, 'model': target, 'note': f'{Path(target).stem} has not been measured since it last changed.'}
        return
    if entry.get('error') or not entry.get('parts_list'):
        unit['parts_list'] = {'resolved': False, 'model': target, 'note': entry.get('error') or f'{Path(target).stem} gave no parts.'}
        return
    rows_from = entry['parts_list']
    if word != model_values.PARTS_LIST:      # a production table (cut list, cost, bends, weld table, shop check, route): Production audit PRD-041
        made = (entry.get('tables') or {}).get(word)
        if made is None:
            unit['parts_list'] = {'resolved': False, 'pending': True, 'model': target, 'note': f'{Path(target).stem} was measured before production tables were kept: measure it again.'}
            return
        if made.get('error'):
            unit['parts_list'] = {'resolved': False, 'model': target, 'note': made['error']}
            return
        rows_from = made
    from mtstudio.documents.parser import parse_document
    filled = parse_document('MT P {\n descriptor { role Document; id "P"; title "P"; revision A; status draft; profile norm; genre report; origin internal; }\n'
                            ' document { table T-1 "P" {\n' + model_values.parts_rows_source(rows_from) + '\n} }\n}')
    table = next(row for row in filled['units'] if row['kind'] == 'table')
    for key in ('columns', 'rows', 'column_names', 'column_units'):
        unit[key] = table.get(key)
    for row in unit['rows']:
        row['locator'] = dict(unit.get('locator') or {})   # every line was written by the model, so each points at the table's own line
    unit['parts_list'] = {'resolved': True, 'model': target, 'revision': entry['revision'], 'kind': 'measured',
                          'source': f'the parts of {target}, from the built model' if word == model_values.PARTS_LIST else f'the {word} of {target}, from the built model'}


def _flat(unit: dict) -> dict:
    return {key: value for key, value in unit.items() if key != 'children'}


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


# ----- writing a document -----

def write_source(root: Path, relative: str, source: str, *, expected_hash: str | None = None, create: bool = False, seen: bool = False, review_only: bool = False) -> dict:
    """Save a document's source. It must parse as a document first, so a broken or executable file is never written. `seen`: a person
    saved it, having read it against the model as it is now; an agent's edit, a review click or a publish does not clear that flag (R2-P10).
    `review_only`: the change marks rows reviewed and nothing else, which a released document still takes."""
    with locked(root, relative):
        return _write_source(root, relative, source, expected_hash=expected_hash, create=create, seen=seen, review_only=review_only)


def _write_source(root: Path, relative: str, source: str, *, expected_hash: str | None, create: bool, seen: bool = False, review_only: bool = False) -> dict:
    path = safe_path(root, relative, must_exist=not create)
    if create:
        from mtstudio.language.mt_names import check_path_case      # `spec` beside `Spec.mt`, or a `documents` folder beside `Documents`
        check_path_case(root, relative)
    if create and path.exists():
        raise ValueError(f'{relative} already exists.')
    if not create:
        current = path.read_text(encoding='utf-8-sig')
        from mtstudio.documents.role import is_document_source
        if not is_document_source(current):      # a part, assembly or other MT file is never replaced by a document save
            raise ValueError(f'{relative} is not a document, so a document is not saved over it.')
        if expected_hash and _hash(current) != expected_hash:
            raise ValueError('The document changed on disk since it was opened. Reload it before saving.')
    if not isinstance(source, str) or len(source) > 1_900_000:
        raise ValueError('A document source is text of at most 1.9 MB; split a larger one into parts.')
    parsed = parse_document(source)
    was = None
    if not create:
        try:
            was = parse_document(current)
        except DocumentError:
            was = None
    named = lambda name: name == path.stem or name.casefold() == Path(relative).stem.casefold()
    if was is not None and named(was['name']) and not named(parsed['name']):   # the class is named after its file: an edit does not part them (R2-F22)
        raise ValueError(f'The document is called MT {was["name"]} after its file {path.name}: keep that name, or use Rename to change both.')
    if was is not None and parsed['descriptor'].get('profile') != 'draw' and str(was['descriptor'].get('status') or '').lower() == 'released':
        from mtstudio.documents.requirements import set_descriptor
        status_at = parsed['spans'].get('descriptor_values', {}).get('status')
        only_status = status_at and set_descriptor(current, 'status', source[status_at[0]:status_at[1]]) == source
        if source != current and not only_status and not review_only:   # what was released stays as it was released; a change is a new revision (R2-F02)
            raise ValueError('This document is released, so its text is kept as released. Make a new revision to change it '
                             '(This document > Next revision), or set its status to withdrawn or superseded.')
    if not create and parsed['descriptor'].get('profile') == 'draw':      # whoever writes it (the editor, an agent, an import), a released drawing stays as it was
        from mtstudio.studio.studio_drawing_release import refuse_change
        refuse_change(root, relative, source, parsed['descriptor'].get('status'))
    replace_text(path, source)
    if str(parsed['descriptor'].get('status') or '').lower() == 'released' and (was is None or str(was['descriptor'].get('status') or '').lower() != 'released'):
        _supersede(root, relative, parsed['descriptor'].get('supersedes'))
    if not (seen or create):
        return read(root, relative)
    try:   # saved by a person: read against the model as it is now (DOC-039)
        from mtstudio.documents import model_seen
        model = subject_model(root, relative, parsed)
        model_seen.mark(root, relative, model, hashlib.sha1((Path(root) / model).read_bytes()).hexdigest()[:12] if model else '')
    except (OSError, ValueError):
        pass
    return read(root, relative)


def _supersede(root: Path, relative: str, reference) -> None:
    """A revision is released: the one it supersedes says so, so the list and search no longer offer it as current (R2-F06)."""
    if not reference or '@' not in str(reference):
        return
    from mtstudio.documents import links
    from mtstudio.documents.requirements import set_descriptor
    wanted_id, _, wanted_revision = str(reference).partition('@')
    index = links.index_for(root, project_of(relative))
    for other in index.by_id.get(links.id_key(wanted_id), []):
        if other == relative or links.revision_key(index.docs[other]['revision']) != links.revision_key(wanted_revision):
            continue
        with locked(root, other):
            try:
                text = safe_path(root, other).read_text(encoding='utf-8-sig')
                if str(parse_document(text)['descriptor'].get('status') or '').lower() in {'released', 'draft', 'in-review'}:
                    replace_text(safe_path(root, other), set_descriptor(text, 'status', 'superseded'))
            except (OSError, ValueError):
                pass   # the release is written; a superseded mark that cannot be set shows as two current revisions, as before


def _home_of(relative: str) -> str:
    """The folder a document may move within: its project in the User Library, or the shared Standards. Judged on the path as written
    once `..` is gone, so `Plate/../../Standards` is the Standards (R2-P12)."""
    if not isinstance(relative, str) or not relative.strip():
        raise ValueError('Say which document: its path in the library, such as User Library/Bracket/Documents/BracketSpec.mt.')
    parts = [part for part in os.path.normpath(relative.replace('\\', '/')).replace('\\', '/').split('/') if part not in ('', '.')]
    if '..' in parts:
        raise ValueError(f'{relative} leaves the library.')
    if parts and parts[0] == USER and len(parts) > 2:
        return f'{USER}/{parts[1]}'
    if parts and parts[0] == STANDARDS:
        return STANDARDS
    raise ValueError('Only documents in a project of the User Library or in the Standards can be moved or deleted.')


def _plain(relative: str) -> str:
    """The path as the register writes it: forward slashes, no `.` or `..`."""
    return os.path.normpath(relative.replace('\\', '/')).replace('\\', '/')


def cited_by(root: Path, relative: str) -> list[dict]:
    """The other documents that link to this one: what a rename, move or delete should show first."""
    from mtstudio.documents import links
    rows = links.index_for(root, project_of(relative)).backlinks(relative)
    seen, found = set(), []
    for row in rows:
        source = row.get('from') or {}
        key = (source.get('path'), source.get('anchor'))
        if source.get('path') and source['path'] != relative and key not in seen:
            seen.add(key)
            found.append({'path': source['path'], 'anchor': source.get('anchor'), 'ref': source.get('ref'), 'kind': row.get('kind')})
    return found


def _class_renamed(source: str, old: str, new: str) -> str:
    """`MT Old {` becomes `MT New {` when the class was named after its file, so the two keep matching."""
    return re.sub(rf'^(\s*MT\s+){re.escape(old)}\b', lambda match: match[1] + new, source, count=1, flags=re.M)


def move_document(root: Path, relative: str, to: str, *, confirmed: bool = False) -> dict:
    """Rename a document or move it to another folder of the same project (the inbox to Documents, say). Documents that cite it are
    returned first (`needs_confirm`) unless `confirmed`; links by reference (its id) still find it, links by path need fixing by hand."""
    root = Path(root).resolve()
    if not isinstance(to, str) or not to.lower().endswith('.mt'):
        raise ValueError('The new place is a path ending in .mt, such as User Library/Bracket/Documents/BracketSpec.mt.')
    if _home_of(relative) != _home_of(to):
        raise ValueError('A document moves within its own project (or within the Standards).')
    relative, to = _plain(relative), _plain(to)
    folders = to.split('/')[:-1]
    if any(part.startswith('.') or part.casefold() == 'templates' for part in folders):
        raise ValueError('A document is not moved into a hidden folder or into Templates: the list would not show it. Use Save as template for a template.')
    if folders[0] == USER and (len(folders) < 3 or folders[2] != 'Documents'):   # beside the models or into Drawings it is lost among files of another kind (R2-F13)
        raise ValueError("A project's documents live in its Documents folder (and folders inside it), such as User Library/Bracket/Documents/BracketSpec.mt.")
    stem = Path(to).stem
    if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,59}', stem):
        raise ValueError('A document name is letters, digits and underscores, starting with a letter (no spaces or dashes).')
    first, second = sorted([relative, to], key=str.casefold)
    with locked(root, first), locked(root, second):   # both ends: two moves onto one name cannot both pass the check (R2-P02)
        path = safe_path(root, relative)
        source = path.read_text(encoding='utf-8-sig')
        if not is_document_source(source):
            raise ValueError(f'{relative} is not a document.')
        target = safe_path(root, to, must_exist=False)
        same_file = target.exists() and os.path.samefile(target, path)
        if target.exists() and not same_file:
            raise ValueError(f'{to} already exists.')
        parsed = parse_document(source)
        if (parsed.get('source') or {}).get('native') and target.parent.resolve() != path.parent.resolve():
            raise ValueError('An imported document keeps its raw file beside it: rename it in its own folder, or move the whole folder outside the app.')
        citing = cited_by(root, relative)
        if citing and not confirmed:
            return {'needs_confirm': True, 'cited_by': citing, 'path': relative, 'to': to}
        from mtstudio.language.mt_names import check_path_case
        if not same_file:
            check_path_case(root, to)
        renamed = _class_renamed(source, path.stem, stem)
        parse_document(renamed)   # still a document under its new name
        target.parent.mkdir(parents=True, exist_ok=True)
        if renamed != source:
            replace_text(path, renamed)   # the class name first, in place: one file at every moment, never two with one id (R2-P23)
        if same_file and path.name != Path(to).name:   # only the case of the name changes: through a passing name (R2-P26)
            passing = path.with_name(f'{path.stem}.renaming-{os.getpid()}.mt')
            os.replace(path, passing)
            os.replace(passing, path.with_name(Path(to).name))
        elif not same_file:
            os.replace(path, target)
        _PARSED.pop(str(path), None)
        from mtstudio.documents import model_seen
        model_seen.moved(root, relative, to)
    return {'moved': True, 'path': to, 'from': relative, 'cited_by': citing}


def delete_document(root: Path, relative: str, *, confirmed: bool = False) -> dict:
    """Move a document to its project's .trash folder (nothing is lost; the file can be moved back). A released document is withdrawn,
    not deleted; one that others cite is deleted only once a person has seen who cites it (`confirmed`). An imported document's raw
    file goes to the trash with it."""
    root = Path(root).resolve()
    home = _home_of(relative)
    relative = _plain(relative)
    with locked(root, relative):
        path = safe_path(root, relative)
        source = path.read_text(encoding='utf-8-sig')
        if not is_document_source(source):
            raise ValueError(f'{relative} is not a document.')
        try:
            parsed = parse_document(source)
        except DocumentError:
            parsed = {'descriptor': {}}   # a broken document can still be put in the trash (R2-U28)
        status = (parsed['descriptor'].get('status') or '').lower()
        if status == 'released':
            raise ValueError('A released document is not deleted: set its status to withdrawn or superseded, so what cites it still finds it.')
        citing = cited_by(root, relative)
        if citing and not confirmed:
            return {'needs_confirm': True, 'cited_by': citing, 'path': relative}
        folder = root / home / '.trash'
        folder.mkdir(parents=True, exist_ok=True)
        with named_lock(str(folder)):
            stamp = datetime.now().strftime('%Y%m%d-%H%M%S-%f')
            trash = folder / f'{stamp}-{path.name}'   # never the name of one already there (R2-P03)
            count = 1
            while trash.exists():
                count += 1
                trash = folder / f'{stamp}-{count}-{path.name}'
            os.replace(path, trash)
            native = (parsed.get('source') or {}).get('native')
            raw = path.parent / native if native else None
            moved_raw = None
            if raw is not None and _inside(raw, path.parent) and raw.is_file():
                moved_raw = trash.with_name(f'{trash.stem}-{raw.name}')
                os.replace(raw, moved_raw)
            import json
            trash.with_name(trash.name + '.from').write_text(json.dumps({'path': relative, 'raw': raw.relative_to(root).as_posix() if moved_raw else None,
                                                                         'raw_in_trash': moved_raw.name if moved_raw else None}), encoding='utf-8')   # where Restore puts it back (R2-F27)
        _PARSED.pop(str(path), None)
    return {'deleted': True, 'path': relative, 'trash': trash.relative_to(root).as_posix(), 'cited_by': citing}


def trash_of(root: Path, project: str | None) -> list[dict]:
    """The documents in a project's .trash (or the Standards'), newest first, with where each came from."""
    import json
    root = Path(root).resolve()
    if project and project not in _projects(root):
        raise ValueError(f'There is no project {project}.')
    folder = root / (f'{USER}/{project}' if project else STANDARDS) / '.trash'
    rows = []
    for note in sorted(folder.glob('*.mt.from'), reverse=True) if folder.is_dir() else []:
        try:
            came = json.loads(note.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        file = note.with_name(note.name[:-len('.from')])
        if file.is_file():
            rows.append({'trash': file.relative_to(root).as_posix(), 'path': came.get('path'), 'deleted': datetime.fromtimestamp(note.stat().st_mtime).isoformat(timespec='minutes')})
    return rows


def restore_document(root: Path, trash: str) -> dict:
    """Put a document from the trash back where it was (R2-F27); refused when that place is taken."""
    import json
    root = Path(root).resolve()
    file = safe_path(root, trash)
    if '.trash' not in Path(trash).parts:
        raise ValueError('Restore takes a document from a .trash folder.')
    note = file.with_name(file.name + '.from')
    try:
        came = json.loads(note.read_text(encoding='utf-8'))
    except (OSError, ValueError) as error:
        raise ValueError('This file does not say where it came from: move it back by hand.') from error
    back = _plain(str(came.get('path') or ''))
    if _home_of(back) != _home_of(_plain(trash).split('/.trash/')[0] + '/x/x.mt'):
        raise ValueError('That document came from another project.')
    with locked(root, back):
        target = safe_path(root, back, must_exist=False)
        if target.exists():
            raise ValueError(f'{back} exists again: rename it first, or restore by hand.')
        target.parent.mkdir(parents=True, exist_ok=True)
        os.replace(file, target)
        if came.get('raw_in_trash') and (file.parent / came['raw_in_trash']).is_file() and came.get('raw'):
            raw = safe_path(root, came['raw'], must_exist=False)
            if not raw.exists():
                os.replace(file.parent / came['raw_in_trash'], raw)
        note.unlink(missing_ok=True)
    return {'restored': True, 'path': back}


def replace_text(path: Path, text: str) -> None:
    """Write `text` to `path` all at once: a reader sees the old file or the new one, never half of it."""
    replace_bytes(path, text.encode('utf-8'))


def replace_bytes(path: Path, data: bytes) -> None:
    """Write `data` to `path` all at once (replace_text for a picture)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(dir=path.parent, prefix='.doc-', suffix='.tmp')
    try:
        with os.fdopen(handle, 'wb') as stream:
            stream.write(data)
        for attempt in range(40):   # Windows refuses to replace a file another process (a scan, an editor) has open for a moment
            try:
                os.replace(name, path)
                break
            except PermissionError:
                if attempt == 39:
                    raise
                time.sleep(0.025)
    except BaseException:
        try:
            os.unlink(name)
        except OSError:
            pass
        raise


REVIEW = re.compile(r'\breview\s+(extracted|reviewed|trusted|rejected)\b')


def set_review(root: Path, relative: str, line: int, state: str) -> dict:
    """Mark the unit on one line of the document reviewed, trusted or rejected. A person does this, never an agent."""
    return set_review_lines(root, relative, [line], state)


def set_review_lines(root: Path, relative: str, numbers: list, state: str, *, expected_hash: str | None = None) -> dict:
    """Change the review state on several lines in one write (a table and its rows). Nothing is written unless every line has a state to change."""
    from mtstudio.documents.parser import REVIEW_STATES
    if state not in REVIEW_STATES:
        raise ValueError(f'A review state is one of {", ".join(REVIEW_STATES)}.')
    path = safe_path(root, relative)
    with locked(root, relative):   # read, change, write: nothing else writes this document in between
        source = path.read_text(encoding='utf-8-sig')
        if expected_hash and _hash(source) != expected_hash:     # the line numbers were read from other text: they may now name another unit
            raise ValueError('The document changed since it was shown. Reload it and review again.')
        lines = source.split('\n')
        for line in numbers:
            if not isinstance(line, int) or not 1 <= line <= len(lines) or not REVIEW.search(lines[line - 1]):
                raise ValueError('That line has no review state to change.')
        for line in numbers:
            lines[line - 1] = REVIEW.sub(f'review {state}', lines[line - 1], count=1)
        return write_source(root, relative, '\n'.join(lines), review_only=True)


def new_specification(root: Path, project: str, name: str, *, subject: str | None = None) -> dict:
    """Start a draft specification in `<project>/Documents/<name>.mt` from the template."""
    if not isinstance(name, str) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,59}', name):
        raise ValueError('A document name is letters, digits and underscores, starting with a letter.')
    if project not in _projects(Path(root).resolve()):
        raise ValueError('Choose a project from the User Library.')
    from datetime import date
    subject = subject or project
    source = TEMPLATE.format(name=name, id=re.sub(r'[^A-Z0-9]+', '-', name.upper()).strip('-')[:20] + '-SPEC', subject=subject,
                             today=date.today().isoformat())
    return write_source(root, f'{USER}/{project}/Documents/{name}.mt', source, create=True)


def new_document_from_source(root: Path, project: str, name: str, source: str) -> dict:
    """Start a document in `<project>/Documents/<name>.mt` from the given text; its class name is set to `name`."""
    if not isinstance(name, str) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,59}', name):
        raise ValueError('A document name is letters, digits and underscores, starting with a letter.')
    if project not in _projects(Path(root).resolve()):
        raise ValueError('Choose a project from the User Library.')
    if not isinstance(source, str):
        raise ValueError('A document source is text.')
    source = re.sub(r'^(\s*MT\s+)[A-Za-z_]\w*', lambda match: match[1] + name, source, count=1)
    return write_source(root, f'{USER}/{project}/Documents/{name}.mt', source, create=True)


TEMPLATE = '''MT {name} {{
  descriptor {{
    role Document;
    id "{id}";
    title "{subject} specification";
    revision A;
    status draft;
    date "{today}";
    profile norm;
    genre specification;
    phase "A-requirements";
    origin internal;
  }}
  about {{ summary "What {subject} must achieve."; object {subject}; level type; }}
  document {{
    section "1 Scope" {{
      paragraph "This specification covers {subject}.";
    }}
    section "2 Requirements" {{
      requirement R-2.1 should "Write the first requirement" {{ verify review; }}
    }}
  }}
}}
'''
