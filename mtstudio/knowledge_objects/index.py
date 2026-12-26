"""The knowledge objects of a project: listing, issues, and what governs an element (docs/architecture/MT_KNOWLEDGE_OBJECTS.md sections 4.3 and 4.6).

Objects are read from the `knowledge` section of every model of the project (documents are not models). Three things are computed on top:

* **list**: every object, filtered by kind, scope, review state, source, category or model.
* **issues**: what is wrong or open: a reference to a document that is not held, a wrong or superseded issue, a standard whose own references are not
  held, a selector that matches nothing, a value outside its allowed list, an override that is not allowed. Nothing is hidden and nothing is guessed.
* **governing(model, element)**: everything that governs an element: objects on it, objects on the whole model, and what it inherits through the class of
  the instance and through `extends`. A more specific object with the same id, or one that says `overrides <id>`, replaces the inherited one (a kind may
  forbid that: warnings cannot be overridden away). Conditions (`applies when`) are judged with the same machinery documents use.

Selectors are checked against the names a model declares (parameters, outputs, `let`s, `module` instances), following an instance into its class. They are
not checked against faces or edges of the built solid; a selector that goes past what can be read from the source is reported as unverified, not as fine.
"""
from __future__ import annotations

import difflib
import os
import re
import threading
import time
from pathlib import Path

from mtstudio.documents import links
from mtstudio.documents.role import is_document_file
from mtstudio.knowledge_objects import kinds as kind_table
from mtstudio.knowledge_objects.parser import KnowledgeError, parse_source
from mtstudio.language.mt_source_document import closing, mask, sections, statements
from mtstudio.language.path_scope import CACHE_FOLDERS

TRUST = {'extracted': 'unreviewed', 'reviewed': 'reviewed', 'trusted': 'trusted', 'rejected': 'rejected'}
MAX_DEPTH = 6
# The words a face selector may use (`plate.solid[top]`): the kernel's own list (mtstudio.kernel.geometry_kernel.FACE_SELECTORS; a test keeps the two equal).
FACE_WORDS = ('all', 'planar', 'curved', 'cylindrical', 'top', 'bottom', 'vertical', 'horizontal', 'normal:+x', 'normal:-x', 'normal:+y', 'normal:-y', 'normal:+z', 'normal:-z')
MAX_TRIANGLES = 60000
USER, LIBRARY = 'User Library', 'Standard Library'
MODULE = re.compile(r'^\s*module\s+([A-Za-z_][\w.]*)(?:\s*<[^;(]*>)?\s+([A-Za-z_]\w*)')
LET = re.compile(r'^\s*let\s+[\w.]+(?:\s*<[^=;]*>)?\s+([A-Za-z_]\w*)\s*=')
SIGNATURE = re.compile(r'^\s*(?:output|value|expose|static)\s+\S+\s+([A-Za-z_]\w*)', re.M)
BINDING = re.compile(r'^\s*([A-Za-z_]\w*)\.([A-Za-z_]\w*)\s*=\s*')
DEFAULT = re.compile(r'\bparameter\s+[\w.<>]+\s+([A-Za-z_]\w*)\b[^;]*?\bdefault\s+([^;]+?)\s*(?:annotation\b[^;]*)?;')
LITERAL = re.compile(r'^[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?\s*[A-Za-z]*$')
HEADER = re.compile(r'MT\s+([A-Za-z_]\w*)(?:\s*<[^>{]*>)?(?:\s+extends\s+([A-Za-z_][\w.]*))?\s*\{')


def trust_of(obj: dict) -> str:
    if obj.get('review'):
        return TRUST[obj['review']]
    return 'unreviewed' if (obj.get('source') or {}).get('how') in {'imported', 'proposed'} else 'written'


# ----- models -----

_INFO: dict = {}
_LOCK = threading.Lock()


def _info(root: Path, rel: str, known: dict) -> dict:
    """What one model or class file says about itself: its knowledge objects, the names it declares, its instances and what it extends. Cached by file time and size."""
    path = Path(root) / rel
    try:
        stat = path.stat()
    except OSError:
        return {'path': rel, 'name': Path(rel).stem, 'objects': [], 'error': 'the file cannot be read', 'elements': {}, 'extends': None}
    key = (str(root), rel, stat.st_mtime_ns, stat.st_size, id(known))
    with _LOCK:
        hit = _INFO.get(key)
    if hit:
        return hit
    info = {'path': rel, 'name': Path(rel).stem, 'objects': [], 'error': None, 'elements': {}, 'extends': None, 'bindings': {}, 'defaults': {}}
    try:
        source = path.read_text(encoding='utf-8-sig')
        header = HEADER.search(mask(source))
        if header:
            info['name'], info['extends'] = header[1], header[2]
        try:
            info['objects'] = parse_source(source, known) if 'knowledge' in source else []
        except KnowledgeError as error:
            info['error'] = str(error)
        elements = info['elements']
        for row in sections(source):
            body = row['body']
            if row['name'] == 'configuration':
                for match in re.finditer(r'\bparameter\s+[\w.<>]+\s+([A-Za-z_]\w*)', mask(body)):
                    elements.setdefault(match[1], {'kind': 'parameter', 'class': None})
                for match in DEFAULT.finditer(mask(body)):
                    info['defaults'][match[1]] = match[2].strip()
            elif row['name'] == 'methodSignature':
                for match in SIGNATURE.finditer(mask(body)):
                    elements.setdefault(match[1], {'kind': 'output', 'class': None})
            elif row['name'] in {'algorithm', 'declarations'}:
                for text in statements(body):
                    clean = mask(text)
                    found = MODULE.match(clean)
                    if found:
                        elements[found[2]] = {'kind': 'instance', 'class': found[1]}
                        info['bindings'].setdefault(found[2], {}).update(_arguments(text, clean, found.end()))
                        continue
                    found = BINDING.match(clean)
                    if found and found[1] in elements and elements[found[1]]['kind'] == 'instance':
                        info['bindings'].setdefault(found[1], {})[found[2]] = text[found.end():].rstrip().rstrip(';').strip()
                        continue
                    found = LET.match(clean)
                    if found:
                        elements.setdefault(found[1], {'kind': 'let', 'class': None})
    except (OSError, ValueError) as error:
        info['error'] = info['error'] or str(error)
    with _LOCK:
        if len(_INFO) > 4000:
            _INFO.clear()
        _INFO[key] = info
    return info


def _arguments(text: str, clean: str, start: int) -> dict:
    """The `(name: expression, ...)` of a `module Class name(...)` statement, as written."""
    rest = clean[start:]
    offset = start + (len(rest) - len(rest.lstrip()))
    if offset >= len(clean) or clean[offset] != '(':
        return {}
    try:
        end = closing(clean, offset)
    except ValueError:
        return {}
    found, depth, last, pieces = {}, 0, offset + 1, []
    for index in range(offset + 1, end + 1):
        char = clean[index] if index < end else ','
        if char in '([{':
            depth += 1
        elif char in ')]}':
            depth -= 1
        elif char == ',' and depth == 0:
            pieces.append(text[last:index])
            last = index + 1
    for piece in pieces:
        if ':' in piece:
            name, expression = piece.split(':', 1)
            if name.strip().isidentifier():
                found[name.strip()] = expression.strip()
    return found


def _literal(expression: str, defaults: dict) -> str | None:
    """An argument as a plain number with its unit: written so, or the plain-number default of the outer parameter it names."""
    text = (expression or '').strip()
    if LITERAL.match(text):
        return text
    named = re.fullmatch(r'(?:(?:parameters|configuration)\.|inputs\.)?([A-Za-z_]\w*)', text)
    if named and LITERAL.match(defaults.get(named[1], '')):
        return defaults[named[1]]
    return None


def _apply_bindings(source: str, values: dict) -> str:
    """The class source with the defaults of its parameters replaced by the values an instance gives them."""
    row = next((item for item in sections(source) if item['name'] == 'configuration'), None)
    if not row:
        return source
    body = row['body']
    for name, text in values.items():
        pattern = re.compile(r'(\bparameter\s+[\w.<>]+\s+' + re.escape(name) + r'\b[^;]*?\bdefault\s+)([^;]+?)(\s*annotation\b[^;]*)?(;)')
        body = pattern.sub(lambda match: match[1] + text + (match[3] or '') + match[4], body, count=1)
    return source[:row['open'] + 1] + body + source[row['end'] - 1:]


_FILES: dict = {}
FILES_LIFETIME = 60.0


def _class_files(root: Path) -> dict:
    """Class name -> the library paths that define it (every model and class file of both libraries, documents excluded when one is picked)."""
    now = time.monotonic()
    hit = _FILES.get(str(root))
    if hit and now - hit[0] < FILES_LIFETIME:
        return hit[1]
    found: dict = {}
    for top in (USER, LIBRARY):
        base = Path(root) / top
        for directory, subfolders, names in os.walk(base, followlinks=False):
            subfolders[:] = [name for name in subfolders if name != 'old' and name not in CACHE_FOLDERS and not os.path.islink(os.path.join(directory, name))]
            for name in names:
                if name.endswith('.mt'):
                    full = os.path.join(directory, name)
                    if not os.path.islink(full):
                        found.setdefault(name[:-3], []).append(Path(full).relative_to(root).as_posix())
    _FILES[str(root)] = (now, found)
    return found


def resolve_class(root: Path, qualified: str | None, near: str) -> str | None:
    """The library path of a class named as written in `module Pkg.Class name` or `extends Pkg.Base`, preferring one in the same project as `near`."""
    if not qualified:
        return None
    parts = qualified.split('.')
    wanted = [item for item in _class_files(Path(root)).get(parts[-1], []) if not is_document_file(Path(root) / item)]
    if not wanted:
        return None
    tail = '/'.join(parts) + '.mt'
    project = '/'.join(near.split('/')[:2])

    def score(item: str):
        return (not item.endswith('/' + tail) and item != tail, not item.startswith(project + '/'), item.casefold())
    return sorted(wanted, key=score)[0]


# ----- selectors -----

def split_selector(text: str) -> tuple[list[str], tuple[str, ...]]:
    """`plate.solid[top,normal:+z]` as (['plate', 'solid'], ('top', 'normal:+z')); a plain name has no rule."""
    base, _, rule = (text or '').partition('[')
    words = tuple(word.strip().lower() for word in rule.rstrip(']').split(',') if word.strip()) if rule else ()
    return [part for part in base.split('.') if part], words


def selector_state(root: Path, rel: str, known: dict, path: list[str], depth: int = 0) -> tuple[str, str]:
    """('ok' | 'unresolved' | 'unverified', why) for a selector read against the names a model declares, following an instance into its class."""
    info = _info(root, rel, known)
    element = info['elements'].get(path[0])
    base = info
    chain = 0
    while element is None and base['extends'] and chain < MAX_DEPTH:   # a name may be declared by what the model extends
        up = resolve_class(root, base['extends'], rel)
        if not up:
            return 'unverified', f"{path[0]} is not declared here and {base['extends']} was not found"
        base = _info(root, up, known)
        element, chain = base['elements'].get(path[0]), chain + 1
    if element is None:
        names = sorted(info['elements'])
        near = difflib.get_close_matches(path[0], names, 1)
        return 'unresolved', f"{info['name']} declares no {path[0]!r}" + (f". Did you mean {near[0]}?" if near else '')
    if len(path) == 1:
        return 'ok', ''
    if element['kind'] == 'instance' and depth < MAX_DEPTH:
        target = resolve_class(root, element['class'], rel)
        if target:
            return selector_state(root, target, known, path[1:], depth + 1)
        return 'unverified', f"the class {element['class']} of {path[0]} was not found"
    return 'unverified', f"{'.'.join(path[1:])} lies inside {path[0]}, a {element['kind']} whose parts are only known once it is built"


def rule_problem(words: tuple[str, ...]) -> str | None:
    """Why a selector's words are not a rule, or None. Faces are written with the kernel's words (`top`), an edge by the two faces it joins
    (`edge:top/normal:-y`), a corner by the three faces that meet there (`corner:top/normal:-x/normal:-y`; studio_pick_words.py); one selector names
    faces, edges or corners, not a mix."""
    from mtstudio.studio.studio_pick_words import corner_word, edge_word
    kinds = {('edge' if word.startswith('edge:') else 'corner' if word.startswith('corner:') else 'face') for word in words}
    if len(kinds) > 1:
        return 'a selector names faces, edges or corners, not a mix'
    for word in words:
        if word.startswith('edge:'):
            parts = edge_word(word)
            if not parts or len(set(parts)) != 2 or any(part not in FACE_WORDS for part in parts):
                return f"{word!r} is not an edge. Write the two faces it joins: edge:<face word>/<face word>, for example edge:top/normal:-y. The words are: {', '.join(FACE_WORDS)}"
        elif word.startswith('corner:'):
            parts = corner_word(word)
            if not parts or len(set(parts)) != 3 or any(part not in FACE_WORDS for part in parts):
                return f"{word!r} is not a corner. Write the three faces that meet there: corner:<face word>/<face word>/<face word>, for example corner:top/normal:-x/normal:-y. The words are: {', '.join(FACE_WORDS)}"
    unknown = [word for word in words if not word.startswith(('edge:', 'corner:')) and word not in FACE_WORDS]
    return f"{unknown[0]!r} is not a face selector. The words are: {', '.join(FACE_WORDS)}" if unknown else None


_BUILT: dict = {}


def built_faces(root: Path, rel: str, operand: str, words: tuple[str, ...]) -> tuple[str, str, int | None]:
    """('ok' | 'nothing' | 'unverified', why, how many faces) for a face selector read against the solid the model builds for `operand` (a `module.port`).

    The solid is the mesh the model evaluates to, faces as the kernel counts them; a selector is judged by the same words the kernel uses. `cylindrical` needs the
    kernel's own surface types, which the mesh does not carry, so a rule that depends on it is reported as unverified.
    """
    from mtstudio.studio import studio_pick_words as pick
    path = Path(root) / rel
    try:
        stat = path.stat()
        source = path.read_text(encoding='utf-8-sig')
    except OSError:
        return 'unverified', 'the file cannot be read', None
    key = (str(root), rel, stat.st_mtime_ns, stat.st_size, operand)
    with _LOCK:
        hit = _BUILT.get(key)
    if hit is None:
        hit = ('unverified', 'the solid could not be evaluated', None)
        probe = pick.probe_source(source, operand)
        if probe is None:
            hit = ('unverified', 'the model has no output to read the solid from', None)
        else:
            try:
                from mtstudio.studio.studio_source_editing import authored_workspace
                workspace = authored_workspace(Path(root), rel, probe)
                meshes = (workspace.get('wireframe') or {}).get('meshes') or []
                if workspace.get('compilation_error') or workspace.get('evaluation_error') or len(meshes) != 1 or not meshes[0].get('face_ends'):
                    hit = ('unverified', f'{operand} could not be evaluated to a solid', None)
                elif len(meshes[0]['triangles']) > MAX_TRIANGLES:
                    hit = ('unverified', f'{operand} is too large to check', None)
                else:
                    hit = ('built', pick.faces_of(meshes[0]), None)
            except Exception as error:   # a name the model does not have, or a solid that cannot be built
                hit = ('unverified', f'{operand} could not be evaluated ({str(error)[:100]})', None)
        with _LOCK:
            if len(_BUILT) > 64:
                _BUILT.clear()
            _BUILT[key] = hit
    if hit[0] != 'built':
        return hit
    faces, zmin, zmax = hit[1]
    if words and words[0].startswith(('edge:', 'corner:')):
        return _built_edges(operand, faces, zmin, zmax, words)
    if 'cylindrical' in words:
        return 'unverified', 'cylindrical faces need the kernel\'s surface types, which a mesh does not carry', None

    def matches(word, face):
        if word == 'all':
            return True
        if word == 'planar':
            return face['normal'] is not None
        if word == 'curved':
            return face['normal'] is None
        if word == 'vertical':
            return face['normal'] is not None and abs(face['normal'][2]) < 1e-6
        if word == 'horizontal':
            return face['normal'] is not None and abs(face['normal'][2]) > 1 - 1e-6
        return pick.word_matches(word, face, zmin, zmax)
    count = sum(1 for face in faces if any(matches(word, face) for word in words))
    return ('ok', f'{count} of {len(faces)} faces', count) if count else ('nothing', f'no face of {operand} matches {",".join(words)} ({len(faces)} faces)', 0)


def _built_edges(operand: str, faces: list, zmin: float, zmax: float, words: tuple[str, ...]) -> tuple[str, str, int | None]:
    """How many edges or corners an `edge:` / `corner:` selector names on the built solid: where the faces of its words meet."""
    from mtstudio.studio import studio_pick_words as pick
    parsed = [(pick.edge_word(word) or pick.corner_word(word)) for word in words]
    if any('cylindrical' in parts for parts in parsed):
        return 'unverified', "cylindrical faces need the kernel's surface types, which a mesh does not carry", None
    corners = words[0].startswith('corner:')
    edges, incident, total = pick.boundary_edges(faces), pick.corners_of(faces) if corners else None, 0
    for parts in parsed:
        sets = [{k for k, face in enumerate(faces) if pick.face_matches(word, face, zmin, zmax)} for word in parts]
        total += len(pick.corners_named(incident, *sets)) if corners else len(pick.runs(pick.shared_edges(edges, *sets)))
    noun = 'corner' if corners else 'edge'
    if total:
        return 'ok', f"{total} {noun}{'' if total == 1 else 's'}", total
    return 'nothing', f"no {noun} of {operand} where {' meets '.join(parsed[-1]) if not corners else ', '.join(parsed[-1]) + ' meet'} ({len(faces)} faces)", 0


# ----- references -----

def reference_state(docs: links.Index, ref: str) -> dict:
    """What a typed reference to a document comes to: held, superseded (a newer issue exists), withdrawn, in another issue, or not held, and whether what it requires is held."""
    found = docs.resolve(ref)
    if found['status'] in {'dangling_document', 'dangling_revision'}:
        state = 'missing' if found['status'] == 'dangling_document' else 'wrong_revision'
        return {'ref': ref, 'state': state, 'message': found['message'], 'suggestions': found['suggestions']}
    document = found['document']
    if found['status'] != 'resolved':
        return {'ref': ref, 'state': found['status'], 'document': document['ref'], 'message': found['message'], 'suggestions': found['suggestions']}
    state = 'superseded' if found['newer'] else 'withdrawn' if document['status'] in {'withdrawn', 'superseded'} else 'held'
    closure = docs.closure(document['path'])
    open_ones = [row for row in closure['required'] if row['state'] in {'missing', 'wrong_revision'}]
    return {'ref': ref, 'state': state, 'document': document['ref'], 'title': document['title'], 'newer': found['newer'],
            'message': f"a newer issue exists: {', '.join(found['newer'])}" if found['newer'] else '',
            'closure': {'complete': closure['complete'], 'counts': closure['counts'], 'open': [{'ref': row['as_written'], 'state': row['state'], 'required_by': row['required_by']} for row in open_ones]}}


# ----- the index -----

class Knowledge:
    """The knowledge objects of one project (or every project) and the documents they point at."""

    def __init__(self, root, project: str | None = None):
        self.root, self.project = Path(root).resolve(), project
        self.known = kind_table.kinds(self.root, project)
        self.docs = links.index_for(self.root, project)
        self.models = [path for path in self.docs.models]
        self.errors: dict = {}
        self.by_model: dict[str, list[dict]] = {}
        for rel in self.models:
            info = _info(self.root, rel, self.known)
            if info['error']:
                self.errors[rel] = info['error']
            if info['objects']:
                self.by_model[rel] = info['objects']

    # ----- list -----

    def objects(self) -> list[dict]:
        rows = []
        for rel, objects in self.by_model.items():
            for obj in objects:
                rows.append({**self.brief(obj), 'model': rel})
        return rows

    @staticmethod
    def brief(obj: dict) -> dict:
        row = {'id': obj['id'], 'kind': obj['kind'], 'statement': obj.get('statement', ''), 'scope': 'element' if obj.get('onto') else 'model', 'onto': obj.get('onto', []),
               'links': obj.get('links', {}), 'review': obj.get('review'), 'trust': trust_of(obj), 'source': obj.get('source', {}), 'status': obj.get('status', 'active'),
               'category': obj.get('category', []), 'line': obj.get('line')}
        if obj.get('value') is not None:
            row['value'] = obj['value']['value']
            row['value_text'] = obj['value'].get('text', '')      # as written ("No" with its quotes, 3 mm), for editing it back
            if obj['value'].get('unit'):
                row['unit'] = obj['value']['unit']
        if obj.get('fields'):
            row['fields'] = {name: value['value'] for name, value in obj['fields'].items()}
        if obj.get('applies'):
            row['applies_when'] = [condition['text'] for condition in obj['applies']]
        if obj.get('unresolved'):
            row['unresolved'] = obj['unresolved']
        if obj['kind'] == kind_table.NOTESET:
            row['ref'] = obj['ref']
            row['scope'] = 'model'
        else:
            row['categories'] = obj.get('category') or []
        return row

    def listing(self, *, kind: str = '', scope: str = '', review: str = '', source: str = '', category: str = '', model: str = '') -> list[dict]:
        rows = []
        for row in self.objects():
            categories = set(row['category']) | set(self.known.get(row['kind'], {}).get('categories', []))
            if kind and row['kind'] != kind or scope and row['scope'] != scope or model and row['model'] != model:
                continue
            if review and (row['review'] or 'none') != review and row['trust'] != review:
                continue
            if source and row['source'].get('how', 'typed') != source or category and category not in categories:
                continue
            rows.append(row)
        return rows

    # ----- issues -----

    def issues(self, model: str = '', built: bool = False) -> list[dict]:
        rows = []

        def add(level, code, rel, obj, message, **extra):
            rows.append({'level': level, 'code': code, 'model': rel, 'object': obj['id'] if obj else None, 'line': obj.get('line') if obj else None, 'message': message, **extra})
        for rel in self.models:
            if model and rel != model:
                continue
            if rel in self.errors:
                add('error', 'syntax', rel, None, self.errors[rel])
            objects = self.by_model.get(rel, [])
            ids = {obj['id'] for obj in objects}
            inherited = self._inherited_ids(rel)
            for obj in objects:
                self._check_object(rel, obj, add, ids, inherited, built)
        order = {'error': 0, 'warning': 1, 'info': 2}
        return sorted(rows, key=lambda row: (order[row['level']], row['model'], row['line'] or 0))

    def check_new(self, rel: str, obj: dict) -> list[dict]:
        """The issues one object would have if it were added to this model, without writing it."""
        rows: list[dict] = []

        def add(level, code, model, owner, message, **extra):
            rows.append({'level': level, 'code': code, 'model': model, 'object': owner['id'] if owner else None, 'line': None, 'message': message, **extra})
        ids = {item['id'] for item in self.by_model.get(rel, [])} | {obj['id']}
        self._check_object(rel, obj, add, ids, self._inherited_ids(rel), False)
        return rows

    def _inherited_ids(self, rel: str) -> dict:
        """The ids an object of this model could override: objects of the classes its instances use and of what it extends, with the kind each one has."""
        found: dict = {}
        info, seen = _info(self.root, rel, self.known), {rel}
        targets = [resolve_class(self.root, info['extends'], rel)] + [resolve_class(self.root, element['class'], rel) for element in info['elements'].values() if element['class']]
        frontier = [target for target in targets if target]
        while frontier and len(seen) < 200:
            current = frontier.pop(0)
            if current in seen:
                continue
            seen.add(current)
            sub = _info(self.root, current, self.known)
            for obj in sub['objects']:
                found.setdefault(obj['id'], {'kind': obj['kind'], 'model': current})
            frontier += [item for item in [resolve_class(self.root, sub['extends'], current)] + [resolve_class(self.root, e['class'], current) for e in sub['elements'].values() if e['class']] if item]
        return found

    def _check_object(self, rel: str, obj: dict, add, ids: set, inherited: dict, built: bool = False):
        if obj['kind'] == kind_table.NOTESET:
            self._check_reference(rel, obj, obj['ref'], add)
            return
        declared = self.known.get(obj['kind'])
        if declared is None:
            add('error', 'unknown_kind', rel, obj, f"{obj['id']} has the kind {obj['kind']!r}, which is not declared. Kinds: {', '.join(sorted(self.known))}")
            return
        where = 'element' if obj['onto'] else 'model'
        if where not in declared['scopes']:
            add('error', 'scope_not_allowed', rel, obj, f"a {obj['kind']} cannot be {'on an element' if obj['onto'] else 'on the whole model'}; it can be on: {', '.join(declared['scopes'])}")
        if declared['needs_onto'] and not obj['onto']:
            add('error', 'missing_onto', rel, obj, f"a {obj['kind']} must say what it is on: add `onto <name>`")
        if declared['needs_value'] and obj['value'] is None:
            add('error', 'missing_value', rel, obj, f"a {obj['kind']} holds a value: add `= <value>`")
        for name, spec in declared['fields'].items():
            have = obj['fields'].get(name)
            if have is None:
                if spec['required']:
                    add('error', 'missing_field', rel, obj, f"a {obj['kind']} needs the field {name}: add `set {name} <value>`")
                continue
            problem = _field_problem(name, spec, have)
            if problem:
                add('error', 'bad_field', rel, obj, problem)
        for name in obj['fields']:
            if name not in declared['fields']:
                add('warning', 'unknown_field', rel, obj, f"a {obj['kind']} declares no field {name!r}; its fields are: {', '.join(declared['fields']) or 'none'}")
        if obj['allowed'] and obj['value'] is not None and obj['value']['value'] not in [item['value'] for item in obj['allowed']]:
            add('error', 'bad_value', rel, obj, f"{obj['value']['value']!r} is not one of the allowed values: {', '.join(str(item['value']) for item in obj['allowed'])}")
        for path in obj['onto']:
            parts, words = split_selector(path)
            problem = rule_problem(words)
            state, why = ('unresolved', problem) if problem else selector_state(self.root, rel, self.known, parts)
            if state == 'unresolved':
                add('warning', 'selector_unresolved', rel, obj, f"{obj['id']} is on {path}, which matches nothing: {why}", selector=path)
            elif state == 'unverified' and not words:
                add('info', 'selector_unverified', rel, obj, f"{path} cannot be checked from the source: {why}", selector=path)
            elif words and built and len(parts) == 2:   # the faces of a built solid: only a plain `module.port` can be read from the model
                result, detail, _ = built_faces(self.root, rel, '.'.join(parts), words)
                if result == 'nothing':
                    add('warning', 'selector_matches_no_faces', rel, obj, f"{obj['id']} is on {path}: {detail}", selector=path)
                elif result == 'unverified':
                    add('info', 'selector_unverified', rel, obj, f"{path} could not be checked against the built solid: {detail}", selector=path)
            elif words and state != 'unresolved':
                add('info', 'selector_unbuilt', rel, obj, f"{path} names faces; they are read from the built solid (kg.issues with built true) and only for a plain module.port", selector=path)
        for key in ('governedBy', 'derivedFrom'):
            for ref in obj['links'].get(key, []):
                self._check_reference(rel, obj, ref, add)
        for key in ('relatesTo', 'supersedes'):
            for ref in obj['links'].get(key, []):
                if ref not in ids and ref not in inherited and not self._document_anchor(ref):
                    add('warning', 'unresolved_link', rel, obj, f"{key} {ref}: nothing in this model, its classes or the project's documents has that id")
        for ref in obj['links'].get('overrides', []):
            if ref not in inherited:
                add('warning', 'override_missing', rel, obj, f"{obj['id']} overrides {ref}, but nothing it inherits has that id")
            elif self.known.get(inherited[ref]['kind'], {}).get('override') == 'never':
                add('error', 'override_not_allowed', rel, obj, f"{ref} is a {inherited[ref]['kind']} from {inherited[ref]['model']}; that kind cannot be overridden")
        if ids and obj['id'] in inherited and not obj['links'].get('overrides') and self.known.get(inherited[obj['id']]['kind'], {}).get('override') == 'never':
            add('error', 'override_not_allowed', rel, obj, f"{obj['id']} has the id of a {inherited[obj['id']]['kind']} from {inherited[obj['id']]['model']}; that kind cannot be overridden")
        for text in obj.get('unresolved') or []:
            add('warning', 'unresolved_import', rel, obj, f"{obj['id']}: {text}")
        if trust_of(obj) == 'unreviewed':
            add('info', 'unreviewed', rel, obj, f"{obj['id']} was {(obj.get('source') or {}).get('how') or 'extracted'} and has not been reviewed")

    def _check_reference(self, rel: str, obj: dict, ref: str, add):
        state = reference_state(self.docs, ref)
        what = obj['id'] if obj['kind'] != kind_table.NOTESET else f'the note set {ref}'
        if state['state'] == 'missing':
            add('warning', 'reference_missing', rel, obj, f"{what} points at {ref}, which is not held. {state['message']}", ref=ref, suggestions=state['suggestions'])
        elif state['state'] == 'wrong_revision':
            add('warning', 'reference_wrong_revision', rel, obj, f"{what} points at {ref}. {state['message']}", ref=ref, suggestions=state['suggestions'])
        elif state['state'] in {'superseded', 'withdrawn'}:
            add('warning', f"reference_{state['state']}", rel, obj, f"{what} points at {ref}: {state['message'] or state['document'] + ' is ' + state['state']}", ref=ref)
        elif state['state'] != 'held':
            add('warning', 'reference_dangling', rel, obj, f"{what} points at {ref}: {state['message']}", ref=ref, suggestions=state['suggestions'])
        closure = state.get('closure')
        if closure and not closure['complete']:
            add('warning', 'closure_incomplete', rel, obj, f"{ref} is held, but it requires {', '.join(item['ref'] for item in closure['open'])}, which {'is' if len(closure['open']) == 1 else 'are'} not held (dead end)",
                ref=ref, open=closure['open'])

    def _document_anchor(self, ref: str) -> bool:
        return any(unit['anchor'] == ref for doc in self.docs.docs.values() for unit in doc['parsed']['units'])

    # ----- governing -----

    def governing(self, model: str, element: str = '', *, judge: bool = True) -> dict:
        """Everything that governs `element` of `model` (the model itself when empty), own and inherited, with overrides applied and conditions judged."""
        if model not in self.models and not (self.root / model).is_file():
            raise KeyError(model)
        path, rule = split_selector(element)
        if rule and rule_problem(rule):
            raise LookupError(rule_problem(rule))
        if path:
            state, why = selector_state(self.root, model, self.known, path)
            if state == 'unresolved':
                raise LookupError(why)
        candidates: list[dict] = []
        self._collect(model, path, 0, candidates, set(), 'own', None, rule)
        notesets = [row for row in candidates if row['kind'] == kind_table.NOTESET]
        objects = [row for row in candidates if row['kind'] != kind_table.NOTESET]
        effective, overridden, refused, order = {}, [], [], sorted(objects, key=lambda row: row['distance'])
        taken: dict = {}
        for row in order:
            if row['id'] not in taken:
                taken[row['id']] = row
                continue
            winner = taken[row['id']]   # same id, more specific wins
            if self.known.get(row['kind'], {}).get('override') == 'never':
                refused.append({**self._row(winner), 'refused_override_of': row['id'], 'reason': f"a {row['kind']} cannot be overridden"})
                taken[row['id']] = row
            else:
                overridden.append({**self._row(row), 'overridden_by': f"{winner['id']} ({winner['via']})"})
        for row in list(taken.values()):
            for target in row['links'].get('overrides', []):
                other = taken.get(target)
                if not other or other is row:
                    continue
                if other['distance'] <= row['distance']:
                    continue   # an override must come from something more specific than what it overrides
                if self.known.get(other['kind'], {}).get('override') == 'never':
                    refused.append({**self._row(row), 'refused_override_of': target, 'reason': f"a {other['kind']} cannot be overridden"})
                else:
                    overridden.append({**self._row(other), 'overridden_by': f"{row['id']} ({row['via']})"})
                    taken.pop(target)
        governing, excluded = [], []
        for row in sorted(taken.values(), key=lambda item: (item['distance'], item['line'] or 0)):
            out = self._row(row)
            verdict = self._judge(row) if judge else {'applies': True if not row['applies'] else None, 'conditions': []}
            out.update(applies=verdict['applies'], conditions=verdict['conditions'])
            (excluded if verdict['applies'] is False else governing).append(out)
        sets = [self._noteset(row) for row in sorted(notesets, key=lambda item: item['distance'])]
        references = [state for row in [*governing, *sets] for state in row.get('references', [])]
        return {'model': model, 'element': '.'.join(path), 'governing': governing, 'note_sets': sets, 'does_not_apply': excluded, 'overridden': overridden, 'refused': refused,
                'open': [row['id'] for row in governing if row['applies'] is None],
                'unheld': [state['ref'] for state in references if state['state'] in {'missing', 'wrong_revision'} or (state.get('closure') and not state['closure']['complete'])]}

    def _collect(self, rel: str, path: list[str], depth: int, out: list, seen: set, via: str, binds: dict | None, rule: tuple = ()):
        if depth > MAX_DEPTH or (rel, tuple(path), rule) in seen:
            return
        seen.add((rel, tuple(path), rule))
        info = _info(self.root, rel, self.known)
        for obj in info['objects']:
            if obj['kind'] == kind_table.NOTESET or not obj['onto']:
                level = 1
            else:
                level = 0 if any(self._covers(selector, path, rule) for selector in obj['onto']) else None
            if level is None:
                continue
            out.append({**obj, 'model': rel, 'via': via, 'distance': depth * 10 + level, 'binds': binds})
        if path:
            element = info['elements'].get(path[0])
            if element and element['kind'] == 'instance':
                target = resolve_class(self.root, element['class'], rel)
                if target:
                    given = {name: _literal(expression, info['defaults']) for name, expression in info['bindings'].get(path[0], {}).items()} if depth == 0 else None
                    self._collect(target, path[1:], depth + 1, out, seen, f"class {element['class']} of {path[0]}" + (f" ({via})" if via != 'own' else ''), given, rule)
        if info['extends']:
            base = resolve_class(self.root, info['extends'], rel)
            if base:
                self._collect(base, path, depth + 1, out, seen, f"extends {info['extends']}", None, rule)

    @staticmethod
    def _covers(selector: str, path: list[str], rule: tuple) -> bool:
        """Does a selector written on an object cover the element asked about? Its name must start the element's; a face rule on the object covers the
        faces of that solid, so it applies to the solid and to a face selection the same rule names, and not to a selection by another rule."""
        parts, words = split_selector(selector)
        if path[:len(parts)] != parts:
            return False
        return not (words and rule and set(words) != set(rule))

    def chain(self, model: str, element: str = '', category: str = '', *, judge: bool = True) -> dict:
        """Follow what governs an element to what answers a question about it: the documents its objects point at, what those require, and the tables they hold.

        It walks links and kinds, not a script for one case. `category` (installation, sealing, safety, why, ...) narrows to the objects whose kind or own categories
        answer that kind of question. The values themselves are read with `doc.lookup` on a table it reaches, with the facts of the objects as conditions.
        """
        data = self.governing(model, element, judge=judge)
        wanted = (category or '').strip().lower()

        def relevant(row):
            return not wanted or wanted in {item.lower() for item in [*row.get('category', []), *self.known.get(row['kind'], {}).get('categories', [])]}
        objects = [row for row in data['governing'] if relevant(row)]
        hops, tables, dead, seen = [], [], [], set()

        def reach(path: str, through: str):
            doc = self.docs.docs[path]
            for unit in doc['parsed']['units']:
                if unit['kind'] == 'table':
                    ref = links.ref_text(doc['ref'], unit['anchor'])
                    if ref not in seen:
                        seen.add(ref)
                        tables.append({'ref': ref, 'title': unit.get('title') or '', 'columns': unit.get('column_names') or unit.get('columns') or [], 'reached_through': through, 'document': doc['ref']})
        for row in objects:
            for ref in row['references']:
                hop = {'from': row['id'], 'defined_in': row['defined_in'], 'link': ref['link'], 'to': ref['ref'], 'state': ref['state'], 'document': ref.get('document')}
                hops.append(hop)
                if ref['state'] in {'missing', 'wrong_revision'}:
                    dead.append({'at': row['id'], 'ref': ref['ref'], 'why': ref.get('message') or ref['state']})
                    continue
                found = self.docs.resolve(ref['ref'])
                if found['status'] != 'resolved':
                    dead.append({'at': row['id'], 'ref': ref['ref'], 'why': found['message']})
                    continue
                path = found['document']['path']
                reach(path, ref['ref'])
                for need in self.docs.closure(path)['required']:
                    hops.append({'from': found['document']['ref'], 'link': 'requires', 'to': need['as_written'], 'state': need['state'], 'document': need['ref'] if need['state'] in {'held', 'superseded'} else None})
                    if need['state'] in {'missing', 'wrong_revision'}:
                        dead.append({'at': found['document']['ref'], 'ref': need['as_written'], 'why': need['note'] or need['state']})
                        continue
                    target = self.docs.resolve(need['as_written'], path)
                    if target['status'] == 'resolved':
                        reach(target['document']['path'], f"{ref['ref']} requires {need['as_written']}")
        facts = [{'object': row['id'], 'kind': row['kind'], **({'value': row['value']} if 'value' in row else {}), **({'fields': row['fields']} if row.get('fields') else {})}
                 for row in objects if row.get('fields') or 'value' in row]
        answerable = bool(tables) and not dead
        return {'model': model, 'element': element, 'category': category, 'objects': [{key: row[key] for key in ('id', 'kind', 'statement', 'defined_in', 'via', 'applies', 'trust')} for row in objects],
                'chain': hops, 'tables': tables, 'facts': facts, 'dead_ends': dead, 'note_sets': [item['ref'] for item in data['note_sets']], 'open': data['open'],
                'answerable': answerable,
                'next': (f"Read the value with doc_lookup on one of the tables, using the facts of the objects as conditions, for example {tables[0]['ref']}." if tables else
                         'No table is reachable: say what governs the element and what is missing (dead_ends), and do not give a value.')}

    def inherited(self, rel: str) -> list[dict]:
        """For each module instance of a model, the objects it gets from its class (and from what the class extends), without judging conditions or following references:
        [{element, objects: [{id, kind, statement, defined_in, via, trust}]}]. Used to show an assembly what its parts carry."""
        info = _info(self.root, rel, self.known)
        found = []
        for name, element in info['elements'].items():
            if element['kind'] != 'instance':
                continue
            rows: list[dict] = []
            self._collect(rel, [name], 0, rows, set(), 'own', None, ())
            objects = [{**{key: value for key, value in self.brief(row).items() if key in ('value', 'value_text', 'unit', 'links', 'review', 'source', 'status', 'unresolved', 'fields')},
                        'id': row['id'], 'kind': row['kind'], 'statement': row.get('statement') or row.get('ref') or '', 'defined_in': row['model'], 'via': row['via'], 'trust': trust_of(row)}
                       for row in sorted(rows, key=lambda item: item['distance']) if row['distance'] >= 10 and row['kind'] != kind_table.NOTESET]
            if objects:
                found.append({'element': name, 'objects': objects})
        return found

    def _row(self, row: dict) -> dict:
        out = {**self.brief(row), 'defined_in': row['model'], 'via': row['via'], 'distance': row['distance']}
        out['references'] = [{**reference_state(self.docs, ref), 'link': key} for key in ('governedBy', 'derivedFrom') for ref in row['links'].get(key, [])]
        return out

    def _judge(self, row: dict) -> dict:
        if not row['applies']:
            return {'applies': True, 'conditions': []}
        from mtstudio.documents import applicability
        conditions = [{**condition, 'owner': row['id'], 'number': number + 1, 'inherited': False} for number, condition in enumerate(row['applies'])]
        pseudo = {'model': row['model'], 'ref': f"knowledge:{row['model']}", 'parsed': {}}
        basis = None
        if row['distance'] >= 10:
            binds = row.get('binds')
            if binds is None:
                basis = f"the defaults of {row['model']}; the values given to the instance could not be followed to this class"
            else:
                unresolved = sorted(name for name, text in binds.items() if text is None)
                values = {name: text for name, text in binds.items() if text is not None}
                if values:
                    try:
                        pseudo['source'] = _apply_bindings((self.root / row['model']).read_text(encoding='utf-8-sig'), values)
                    except (OSError, ValueError):
                        pseudo['source'] = None
                basis = ('the values given to the instance (' + ', '.join(f'{name} = {text}' for name, text in values.items()) + ') applied to ' + row['model'] if values
                         else f"the defaults of {row['model']}, which the instance does not change")
                if unresolved:
                    basis += f"; {', '.join(unresolved)} is given as an expression that is not a plain number, so its default was used"
        try:
            verdict = applicability.judge_conditions(self.root, self.docs, pseudo, conditions)
        except Exception as error:   # a model that does not build: the condition is open, and says why
            return {'applies': None, 'conditions': [{'text': condition['text'], 'applies': None, 'needs': f'the condition could not be judged: {error}'} for condition in conditions]}
        if basis:
            for condition in verdict['conditions']:
                condition['basis'] = basis
        return verdict

    def _noteset(self, row: dict) -> dict:
        state = reference_state(self.docs, row['ref'])
        units = []
        if state['state'] in {'held', 'superseded', 'withdrawn'}:
            doc = self.docs.docs[self.docs.resolve(row['ref'])['document']['path']]
            units = [{'ref': links.ref_text(doc['ref'], unit['anchor']), 'kind': unit['kind'], 'text': unit.get('text', ''), 'trust': 'written' if not unit.get('review') else TRUST[unit['review']]}
                     for unit in doc['parsed']['units'] if unit['kind'] in {'note', 'caution', 'warning'}]
        return {'ref': row['ref'], 'defined_in': row['model'], 'via': row['via'], 'references': [state], 'units': units}


def _field_problem(name: str, spec: dict, have: dict) -> str | None:
    value = have['value']
    if spec['type'] == 'enum' and spec['allowed'] and value not in spec['allowed']:
        return f"{name} is {value!r}; it must be one of: {', '.join(spec['allowed'])}"
    if spec['type'] in {'number', 'length'} and (isinstance(value, bool) or not isinstance(value, (int, float))):
        return f'{name} is a number{" with a length unit" if spec["type"] == "length" else ""}'
    if spec['type'] == 'length' and have.get('unit') not in {'m', 'mm', 'cm', 'in', 'ft'}:
        return f'{name} is a length: write a unit such as 3 mm'
    if spec['type'] == 'text' and not isinstance(value, str):
        return f'{name} is text: write it in double quotes'
    return None


_CACHE: dict = {}


def index_for(root, project: str | None = None) -> Knowledge:
    """The knowledge of a project, cached until a model or document of it changes."""
    root = Path(root).resolve()
    stamp = links._stamp(root, project)
    key = (str(root), project)
    hit = _CACHE.get(key)
    if hit and hit[0] == stamp:
        return hit[1]
    index = Knowledge(root, project)
    _CACHE[key] = (stamp, index)
    return index
