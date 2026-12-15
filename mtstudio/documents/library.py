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
from pathlib import Path

from mtstudio.disk_cache import just_saved, unchanged
from mtstudio.documents.parser import DocumentError, parse_document
from mtstudio.documents import role
from mtstudio.documents.role import is_document_file

STANDARDS = 'Standards'
USER = 'User Library'
INTERPOLATION = re.compile(r'\{([^{}]{1,120})\}')


def _projects(root: Path) -> list[str]:
    user = root / USER
    return sorted(p.name for p in user.iterdir() if p.is_dir() and p.name != 'old') if user.is_dir() else []


def _inside(path: Path, folder: Path) -> bool:
    try:
        return not path.is_symlink() and path.resolve().is_relative_to(folder.resolve())
    except OSError:
        return False


def document_paths(root: Path, project: str | None = None) -> list[str]:
    """Every document of one project plus the shared Standards, as library-relative paths. No project (None) is every project; the empty name is the Standards alone."""
    root = Path(root).resolve()
    folders = [root / STANDARDS] + [root / USER / name for name in ([project] if project else [] if project == '' else _projects(root))]
    candidates = []
    for folder in folders:
        if not folder.is_dir() or not _inside(folder, root):
            continue
        # One walk that does not follow links: a link is skipped by name, so no file needs resolving (that cost two system calls per file and dominated every request).
        for directory, subfolders, names in os.walk(folder, followlinks=False):
            subfolders[:] = [name for name in subfolders if not os.path.islink(os.path.join(directory, name))]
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
        parsed = parse_document(path.read_text(encoding='utf-8-sig'))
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
    return {'project': project, 'documents': [summary(root, path) for path in document_paths(root, project)]}


# ----- the subject model and values in text -----

def subject_model(root: Path, relative: str, parsed: dict) -> str | None:
    """The model the document is about: `<object>.mt` in the document's project that is not itself a document."""
    about, project = parsed.get('about') or {}, project_of(relative)
    name = about.get('instanceOf') or about.get('object')
    if not name or not project:
        return None
    name = str(name).split('.')[-1]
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


def _resolve(expression: str, about: dict | None, parameters: dict, model: str | None, revision: str) -> dict:
    path = [part.strip() for part in expression.strip().split('.')]
    if about and len(path) == 2 and path[0] == str(about.get('object', '')).split('.')[-1]:
        path = path[1:]
    if len(path) == 1 and path[0] in parameters:
        value = parameters[path[0]]
        return {'expression': expression, 'resolved': True, 'value': value['value'], 'unit': value['unit'],
                'text': f"{value['value']:g} {value['unit']}".strip(), 'kind': 'computed',
                'source': f'parameter {path[0]} of {model}', 'revision': revision}
    return {'expression': expression, 'resolved': False, 'text': '{' + expression + '}',
            'note': 'Not a parameter of the subject model. Outputs and analyses are resolved in a later phase.'}


def read(root: Path, relative: str, source: str | None = None) -> dict:
    """One document: its source, the parsed container and units, the subject model, and every {value} in its text resolved.

    With `source`, the document as that unsaved text reads (the page beside the code while a person types); nothing is written, and the
    register row and the links are still those of the file on disk."""
    path = safe_path(root, relative)
    source = path.read_text(encoding='utf-8-sig') if source is None else source
    try:
        parsed = parse_document(source)
    except DocumentError as error:
        return {'path': relative, 'source': source, 'error': str(error), 'content_hash': _hash(source)}
    model = subject_model(root, relative, parsed)
    revision = hashlib.sha1((Path(root) / model).read_bytes()).hexdigest()[:12] if model else ''
    parameters = model_parameters(root, model)
    native_authority = (parsed['descriptor'].get('contentAuthority') == 'native') or bool(parsed['source'])
    for unit in parsed['units']:
        if not native_authority:   # text taken from outside is never evaluated
            found = [_resolve(match, parsed['about'], parameters, model, revision) for match in INTERPOLATION.findall(unit.get('text') or '')]
            if found:
                unit['values'] = found
            for row in unit.get('rows', []):
                for cell in row['cells']:
                    if 'expression' in cell:
                        cell['value'] = _resolve(cell['expression'], parsed['about'], parameters, model, revision)
    from mtstudio.documents import vocabulary   # each unit an instance of its block class; profile and type checked against the classes
    classes = vocabulary.classify(root, parsed)
    native = native_state(root, relative, parsed)
    from mtstudio.documents import links   # the index reads documents through this module, so it is imported here
    try:
        issues = links.index_for(root, project_of(relative)).issues(relative)
    except Exception as error:   # the register must still open when the index cannot be built
        issues = [{'level': 'warning', 'kind': 'index', 'anchor': None, 'line': None, 'message': f'The link index could not be built: {error}'}]
    issues = [*issues, *classes['issues']]
    return {'path': relative, 'source': source, 'content_hash': _hash(source), 'error': None, 'reference': reference(parsed),
            'summary_row': summary(root, relative), 'document': {key: parsed[key] for key in ('name', 'descriptor', 'about', 'source', 'summary', 'languages', 'blocks')},
            'units': [_flat(unit) for unit in parsed['units']], 'subject': model, 'subject_revision': revision, 'native': native,
            'interpolated': not native_authority, 'level': level_of(parsed), 'level_name': LEVELS[level_of(parsed)], 'issues': issues,
            'classes': {'profile': classes['profile_class'], 'type': classes['type']}}


def _flat(unit: dict) -> dict:
    return {key: value for key, value in unit.items() if key != 'children'}


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


# ----- writing a document -----

def write_source(root: Path, relative: str, source: str, *, expected_hash: str | None = None, create: bool = False) -> dict:
    """Save a document's source. It must parse as a document first, so a broken or executable file is never written."""
    with locked(root, relative):
        return _write_source(root, relative, source, expected_hash=expected_hash, create=create)


def _write_source(root: Path, relative: str, source: str, *, expected_hash: str | None, create: bool) -> dict:
    path = safe_path(root, relative, must_exist=not create)
    if create:
        from mtstudio.language.mt_names import check_path_case      # `spec` beside `Spec.mt`, or a `documents` folder beside `Documents`
        check_path_case(root, relative)
    if create and path.exists():
        raise ValueError(f'{relative} already exists.')
    if not create and expected_hash and _hash(path.read_text(encoding='utf-8-sig')) != expected_hash:
        raise ValueError('The document changed on disk since it was opened. Reload it before saving.')
    if not isinstance(source, str) or len(source) > 1_900_000:
        raise ValueError('A document source is text of at most 1.9 MB; split a larger one into parts.')
    parsed = parse_document(source)
    if not create and parsed['descriptor'].get('profile') == 'draw':      # whoever writes it (the editor, an agent, an import), a released drawing stays as it was
        from mtstudio.studio.studio_drawing_release import refuse_change
        refuse_change(root, relative, source, parsed['descriptor'].get('status'))
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(dir=path.parent, prefix='.doc-', suffix='.tmp')
    try:
        with os.fdopen(handle, 'w', encoding='utf-8', newline='\n') as stream:
            stream.write(source)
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
    return read(root, relative)


REVIEW = re.compile(r'\breview\s+(extracted|reviewed|trusted|rejected)\b')


def set_review(root: Path, relative: str, line: int, state: str) -> dict:
    """Mark the unit on one line of the document reviewed, trusted or rejected. A person does this, never an agent."""
    return set_review_lines(root, relative, [line], state)


def set_review_lines(root: Path, relative: str, numbers: list, state: str) -> dict:
    """Change the review state on several lines in one write (a table and its rows). Nothing is written unless every line has a state to change."""
    from mtstudio.documents.parser import REVIEW_STATES
    if state not in REVIEW_STATES:
        raise ValueError(f'A review state is one of {", ".join(REVIEW_STATES)}.')
    path = safe_path(root, relative)
    with locked(root, relative):   # read, change, write: nothing else writes this document in between
        source = path.read_text(encoding='utf-8-sig')
        lines = source.split('\n')
        for line in numbers:
            if not isinstance(line, int) or not 1 <= line <= len(lines) or not REVIEW.search(lines[line - 1]):
                raise ValueError('That line has no review state to change.')
        for line in numbers:
            lines[line - 1] = REVIEW.sub(f'review {state}', lines[line - 1], count=1)
        return write_source(root, relative, '\n'.join(lines))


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
