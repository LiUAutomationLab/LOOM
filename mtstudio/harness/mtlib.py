"""The MT library as knowledge: every class, with what it does, what it takes and what it gives, read from the .mt files themselves.

This is the facade the knowledge tools and the benchmark both use, so there is one reading of the library and one place to fix it.
Each class is described only from its own declaration: the about summary, the outputs (typed inputs and
outputs, units) and the configuration (defaults and allowed ranges). Nothing is written by hand or guessed; if the library changes,
the knowledge changes with it. Files are parsed once and re-parsed when they change on disk.
"""
from __future__ import annotations

import difflib
import re
import threading
from dataclasses import dataclass, field
from pathlib import Path

from mtstudio.harness import search
from mtstudio.language.path_scope import mt_files

STANDARD, USER = 'standard', 'user'
MODULE_LINE = re.compile(r'^[ \t]*module\s+([A-Za-z_][\w.]*)(?:<[^>]*>)?\s+([A-Za-z_]\w*)\s*;', re.M)
LINE_COMMENT = re.compile(r'//[^\n]*')


def value_text(value) -> str:
    """A configuration value or domain as MT writes it: `1 m`, `[26.5 mm, 30 mm]`, `"XZ"`."""
    if value is None:
        return ''
    if isinstance(value, dict):
        kind = value.get('kind')
        if kind == 'number':
            number = value.get('value')
            text = f'{number:g}' if isinstance(number, (int, float)) else str(number)
            return f'{text} {value["unit"]}' if value.get('unit') else text
        if kind == 'unary' and value.get('operator') == '-':
            return '-' + value_text(value.get('operand'))
        if kind == 'list':
            return '[' + ', '.join(value_text(item) for item in value.get('items', [])) + ']'
        if kind in {'string', 'text'}:
            return f'"{value.get("value", "")}"'
        if 'value' in value:
            return str(value['value'])
        return ', '.join(f'{key} {value_text(item) if isinstance(item, (dict, list)) else item}' for key, item in value.items() if key != 'kind')
    if isinstance(value, list):
        return '[' + ', '.join(value_text(item) for item in value) + ']'
    return str(value)


@dataclass
class MtClass:
    qualified_name: str
    name: str
    scope: str                 # standard or user
    project: str               # the User Library project, or ''
    source_path: str           # relative to the library root
    summary: str = ''
    aliases: list = field(default_factory=list)
    concepts: list = field(default_factory=list)
    kind: str = 'declared'     # primitive (a kernel operation), composed (built from other classes), declared (interface or declaration)
    inputs: list = field(default_factory=list)    # {name, type, unit, optional, required, default, domain, category}
    outputs: list = field(default_factory=list)   # {name, type, unit}
    source: str = ''

    @property
    def namespace(self) -> str:
        return self.qualified_name.rsplit('.', 1)[0] if '.' in self.qualified_name else ''

    def brief(self) -> dict:
        return {'qualified_name': self.qualified_name, 'name': self.name, 'summary': self.summary, 'kind': self.kind, 'scope': self.scope,
                'inputs': [row['name'] for row in self.inputs], 'outputs': [f'{row["name"]}: {row["type"]}' for row in self.outputs]}

    def full(self) -> dict:
        return {**self.brief(), 'project': self.project, 'source_path': self.source_path, 'aliases': self.aliases, 'concepts': self.concepts,
                'inputs': self.inputs, 'outputs': self.outputs}


def _read_class(root: Path, path: Path) -> MtClass | None:
    from mtstudio.language.kg2_methods import parse_mt
    from mtstudio.language.mt_descriptor import parse_descriptor, qualified_name
    source = path.read_text(encoding='utf-8', errors='replace')
    record = parse_mt(path, root, source=source)
    relative = path.relative_to(root).as_posix()
    parts = relative.split('/')
    scope = STANDARD if parts[0] == 'Standard Library' else USER
    project = parts[1] if scope == USER and len(parts) > 2 else ''
    try:
        descriptor = parse_descriptor(source)
    except Exception:
        descriptor = {}
    configured = {row['id']: row for row in descriptor.get('parameters', []) if isinstance(row, dict) and 'id' in row}
    signature = record.get('method_signature') or {}
    inputs = []
    for category, ports in (('geometry', signature.get('geometry_inputs', [])), ('value', signature.get('value_inputs', []))):
        for port in ports:
            parameter = configured.get((port.get('source') or '').removeprefix('configuration.'), {})
            inputs.append({'name': port['name'], 'type': port.get('type', ''), 'unit': port.get('unit') or '', 'optional': bool(port.get('optional')),
                           'required': bool(parameter.get('required')) or not (port.get('optional') or parameter.get('default') is not None),
                           'default': value_text(parameter.get('default')), 'domain': value_text(parameter.get('domain')), 'category': category,
                           **({'unless': parameter['unless']} if parameter.get('unless') else {})})     # `required unless solids`: either one set will do
    outputs = [{'name': port['name'], 'type': port.get('type', ''), 'unit': port.get('unit') or ''} for port in signature.get('outputs', [])]
    kind = 'primitive' if descriptor.get('algorithm_operation') else 'composed' if MODULE_LINE.search(LINE_COMMENT.sub('', source)) else 'declared'
    return MtClass(qualified_name(root, path), record['name'], scope, project, relative, record.get('summary', ''), list(record.get('aliases') or []),
                   list(record.get('concepts') or []), kind, inputs, outputs, source)


class MtLibrary:
    """All the classes under a library root, searchable and describable. Safe to share between threads."""

    _lock = threading.Lock()
    _cache: dict = {}    # (root, relative path) -> (mtime_ns, size, MtClass or None)

    def __init__(self, root):
        self.root = Path(root).resolve()
        self._classes: list[MtClass] | None = None
        self._by_name: dict | None = None
        self._usage: dict | None = None
        self.problems: list[str] = []

    def classes(self) -> list[MtClass]:
        if self._classes is None:
            rows, self.problems = [], []
            for path in sorted(mt_files(self.root)):
                try:
                    stat = path.stat()
                except OSError:
                    continue
                key = (str(self.root), path.relative_to(self.root).as_posix())
                with self._lock:
                    cached = self._cache.get(key)
                if not cached or cached[0] != stat.st_mtime_ns or cached[1] != stat.st_size:
                    try:
                        item = _read_class(self.root, path)
                    except Exception as error:   # one unreadable file must not hide the rest of the library
                        item = None
                        self.problems.append(f'{key[1]}: {error}')
                    cached = (stat.st_mtime_ns, stat.st_size, item)
                    with self._lock:
                        self._cache[key] = cached
                if cached[2]:
                    rows.append(cached[2])
            self._classes = rows
        return self._classes

    def _names(self) -> dict:
        if self._by_name is None:
            qualified, short, lower = {}, {}, {}
            for item in self.classes():
                qualified[item.qualified_name] = item
                short.setdefault(item.name, []).append(item)
                lower.setdefault(item.qualified_name.lower(), []).append(item)
            self._by_name = {'qualified': qualified, 'short': short, 'lower': lower}
        return self._by_name

    def resolve(self, name: str, scope: str | None = None) -> tuple[MtClass | None, list[MtClass]]:
        """(the class, []) for a qualified or unambiguous short name; (None, candidates) when it is ambiguous; (None, []) when unknown."""
        names, text = self._names(), (name or '').strip()
        if '/' in text:   # a path, as a model's source path or a citation gives it
            path = text if text.endswith('.mt') else text + '.mt'
            match = [item for item in self.classes() if item.source_path == path]
            return (match[0], []) if match else (None, [])
        text = re.sub(r'^(Standard|User) Library\.', '', text).removesuffix('.mt')
        if text in names['qualified']:
            return names['qualified'][text], []
        for table in (names['short'].get(text, []), names['lower'].get(text.lower(), []),
                      [item for key, items in names['short'].items() if key.lower() == text.lower() for item in items]):
            table = [item for item in table if scope in (None, 'all', item.scope)]
            if len(table) == 1:
                return table[0], []
            if len(table) > 1:
                return None, table
        return None, []

    def suggest(self, name: str, limit: int = 4) -> list[str]:
        """The closest real class names to something that is not one."""
        names = self._names()
        pool = list(names['qualified']) + list(names['short'])
        close = difflib.get_close_matches(name, pool, n=limit * 3, cutoff=0.6)
        found = []
        for text in close:
            for item in ([names['qualified'][text]] if text in names['qualified'] else names['short'][text]):
                if item.qualified_name not in found:
                    found.append(item.qualified_name)
        return found[:limit]

    def search(self, query: str, limit: int = 5, scope: str | None = None) -> list[tuple[MtClass, float]]:
        rows = [item for item in self.classes() if scope in (None, 'all', item.scope)]
        documents = [(index, [(item.name, 4.0), (item.namespace, 2.0), (' '.join(item.aliases + item.concepts), 3.0), (item.summary, 1.0),
                              (' '.join(row['name'] + ' ' + row['type'] for row in item.inputs), 0.3)]) for index, item in enumerate(rows)]
        ranked = search.rank(query, documents, limit=max(limit * 4, 20), coverage=0.5)
        asked = set(search.words(query))
        bonus = lambda item: 3.0 * (lambda name: len(name & asked) / len(name) if name else 0.0)(set(search.words(item.name)))   # a class named for what was asked beats one that only mentions it
        scored = sorted(((rows[index], round(score + bonus(rows[index]), 3)) for index, score in ranked), key=lambda row: -row[1])
        return scored[:limit]

    def usages(self, qualified: str, limit: int = 3) -> list[dict]:
        """Real uses of a class in the library's own models: the module line and the lines that set its inputs."""
        if self._usage is None:
            self._usage = {}
            for item in self.classes():
                text = LINE_COMMENT.sub('', item.source)
                for match in MODULE_LINE.finditer(text):
                    reference, instance = match.group(1), match.group(2)
                    lines = [match.group(0).strip()] + [row.strip() for row in re.findall(rf'^[ \t]*{re.escape(instance)}\.\w+\s*=[^;]*;', text, re.M)]
                    self._usage.setdefault(reference, []).append({'source_path': item.source_path, 'in_class': item.qualified_name, 'instance': instance, 'snippet': '\n'.join(lines)})
        rows = self._usage.get(qualified, [])
        rows = sorted(rows, key=lambda row: (row['source_path'].startswith('User Library'), -len(row['snippet'].splitlines()) if len(row['snippet'].splitlines()) <= 8 else 0, row['source_path']))
        return rows[:limit]


def library(root) -> MtLibrary:
    return MtLibrary(root)
