"""Tools that look across a project's files (audit TL-013, TL-025): a text search, and the pictures, drawings and documents attached.

    project.search  grep for agents: which file, line and module say a word (a parameter, a class, a material, any text)
    project.files   the pictures, PDFs, STEP and other files a project holds, to read with view_drawing or compare with view_compare_outline

Both are read tools, scoped like every file tool: the pinned project of an outside agent (outside_agent.in_scope), User Library projects only.
"""
from __future__ import annotations

import re
from pathlib import Path

from mtstudio.harness.tools import Param, Tool, ToolContext, ToolError, register, result, source

USER = 'User Library'
KINDS = ('text', 'parameter', 'class', 'material')
PICTURES = {'.png', '.jpg', '.jpeg', '.webp', '.gif', '.bmp'}
DRAWINGS = {'.pdf', '.dxf', '.dwg', '.svg'}
DOCUMENTS = {'.md', '.txt', '.docx', '.xlsx', '.csv', '.json'}
MODELS3D = {'.step', '.stp', '.stl', '.glb', '.obj', '.iges', '.igs'}
SKIP = {'harness', '.mt-held', 'node_modules', '__pycache__'}
MAX_FILES = 2000
MODULE = re.compile(r'^\s*module\s+([\w.]+)\s+(\w+)\s*;')
PARAMETER = re.compile(r'^\s*parameter\s+\w+\s+(\w+)\b')


def _projects(context: ToolContext, project: str) -> list[str]:
    """The projects a search may read: the one named, the agent's pinned project, or the run's project."""
    pinned = context.state.get('pinned_project') or ''
    wanted = (project or pinned or (context.project if context.project and not str(context.project).startswith('_') else '')).strip()
    if pinned and wanted and wanted != pinned and wanted not in (context.state.get('imported_projects') or ()):
        raise ToolError(f'A person pinned this connection to {pinned}: only its files can be searched.', hint=f'Leave project empty, or name {pinned}.')
    folder = Path(context.root) / USER
    if not wanted:
        raise ToolError('Name the project to search.', hint='studio_projects lists them.')
    if '..' in wanted or '/' in wanted or '\\' in wanted or not (folder / wanted).is_dir():
        raise ToolError(f'There is no project {wanted!r} in the User Library.', hint='studio_projects lists them.')
    return [wanted]


def _files(root: Path, project: str, suffixes: set | None = None):
    base = root / USER / project
    count = 0
    for path in sorted(base.rglob('*')):
        if count >= MAX_FILES:
            return
        if not path.is_file() or any(part in SKIP or part.startswith('.') for part in path.relative_to(base).parts[:-1]):
            continue
        if suffixes is None or path.suffix.lower() in suffixes:
            count += 1
            yield path


def _matcher(pattern: str, kind: str):
    """A test on one line for each kind: text (any text, a regex when it parses), parameter (its declaration or a use), class (a module of
    that class, the class name with or without its path), material (a material name in quotes or after material)."""
    if kind == 'parameter':
        word = re.compile(rf'\b{re.escape(pattern)}\b')
        return lambda line: bool(word.search(line))
    if kind == 'class':
        word = re.compile(rf'(^|[.\s]){re.escape(pattern)}\b')
        return lambda line: bool(MODULE.match(line)) and bool(word.search(MODULE.match(line).group(1)))
    if kind == 'material':
        word = re.compile(rf'material[^;]*\b{re.escape(pattern)}\b|"[^"]*\b{re.escape(pattern)}\b[^"]*"', re.IGNORECASE)
        return lambda line: 'material' in line.lower() and bool(word.search(line))
    try:
        compiled = re.compile(pattern, re.IGNORECASE)
    except re.error:
        compiled = re.compile(re.escape(pattern), re.IGNORECASE)
    return lambda line: bool(compiled.search(line))


def _search(context: ToolContext, pattern, project='', kind='text', limit=50):
    pattern = str(pattern or '').strip()
    if not pattern or len(pattern) > 200:
        raise ToolError('Give what to look for: up to 200 characters.', hint='project_search(pattern="wall", kind="parameter")')
    root = Path(context.root)
    test = _matcher(pattern, kind)
    hits, files = [], 0
    for name in _projects(context, project):
        for path in _files(root, name, {'.mt', '.md', '.knowledge', '.txt', '.json'} if kind == 'text' else {'.mt'}):
            files += 1
            try:
                lines = path.read_text(encoding='utf-8').splitlines()
            except (OSError, UnicodeDecodeError):
                continue
            module = ''
            for number, line in enumerate(lines, 1):
                found = MODULE.match(line)
                if found:
                    module = found.group(2)
                if test(line):
                    declared = PARAMETER.match(line)
                    hits.append({'file': str(path.relative_to(root)).replace('\\', '/'), 'line': number, 'module': module,
                                 'declares': bool(declared and declared.group(1) == pattern) if kind == 'parameter' else None, 'text': line.strip()[:200]})
                    if len(hits) >= limit:
                        break
            if len(hits) >= limit:
                break
    rows = [{key: value for key, value in hit.items() if value is not None} for hit in hits]
    return result({'pattern': pattern, 'kind': kind, 'hits': rows, 'files_read': files, 'more': len(hits) >= limit},
                  [source('model', path) for path in sorted({hit['file'] for hit in hits})][:20])


def _list_files(context: ToolContext, project='', kind='all'):
    groups = {'picture': PICTURES, 'drawing': DRAWINGS, 'document': DOCUMENTS, 'model3d': MODELS3D}
    root = Path(context.root)
    rows = []
    for name in _projects(context, project):
        for path in _files(root, name, groups.get(kind) or set().union(*groups.values())):
            suffix = path.suffix.lower()
            what = next((label for label, suffixes in groups.items() if suffix in suffixes), 'other')
            rows.append({'path': str(path.relative_to(root)).replace('\\', '/'), 'kind': what, 'size_kb': round(path.stat().st_size / 1024, 1)})
    return result({'files': rows[:300], 'more': len(rows) > 300,
                   'next': 'Read a picture or a PDF page with view_drawing(path=...); compare one with the model with view_compare_outline.'})


def register_tools():
    register(Tool('project.search', 'Search a project\'s files', 'Find where a project\'s files say something: any text (a regular expression or plain words), a '
                  'parameter (its declaration and every use), a class (the modules made from it) or a material. Gives the file, the line, the module '
                  'the line is in and the line itself. Use it before an edit that renames or changes something used in several files.',
                  (Param('pattern', 'string', 'What to look for, such as wall or Geometry.Solids.RevolveProfile'),
                   Param('project', 'string', 'The project (default: the pinned project, or the run\'s)', False, default=''),
                   Param('kind', 'string', 'What the pattern is', False, enum=KINDS, default='text'),
                   Param('limit', 'integer', 'At most this many lines (1 to 200)', False, default=50)),
                  lambda context, pattern, project, kind, limit: _search(context, pattern, project, kind, max(1, min(200, limit))),
                  returns='{hits: [{file, line, module, declares, text}], files_read, more}', example='project_search(pattern="wall", kind="parameter")'))
    register(Tool('project.files', 'Pictures and drawings of a project', 'The pictures, drawings (PDF, DXF), documents and 3D files a project holds, '
                  'with their paths: read one with view_drawing, or compare one with the model with view_compare_outline.',
                  (Param('project', 'string', 'The project (default: the pinned project, or the run\'s)', False, default=''),
                   Param('kind', 'string', 'Which files', False, enum=('all', 'picture', 'drawing', 'document', 'model3d'), default='all')),
                  _list_files, returns='{files: [{path, kind, size_kb}], more}', example='project_files(kind="picture")'))


register_tools()
