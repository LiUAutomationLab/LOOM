"""The knowledge objects of one open model, for the Browser's Knowledge group (docs/architecture/MT_KNOWLEDGE_OBJECTS.md)."""
from __future__ import annotations

from pathlib import Path

from mtstudio.documents import library
from mtstudio.knowledge_objects import index as knowledge_index


def model_knowledge(root: Path, path: str) -> dict:
    """The objects a model or class file declares, their issues, and the kinds that may be written. A path outside the library is refused."""
    root = Path(root)
    library.safe_path(root, path)
    if not path.endswith('.mt'):
        raise ValueError('Give the path of a .mt model.')
    project = library.project_of(path)
    index = knowledge_index.index_for(root, project if project is not None else '')
    info = knowledge_index._info(root.resolve(), path, index.known)
    return {'path': path, 'objects': [{**index.brief(obj), 'model': path} for obj in info['objects']], 'error': info['error'],
            'issues': index.issues(path) if path in index.models else [], 'kinds': sorted(index.known)}


def draft_knowledge(root: Path, path: str, source: str) -> dict:
    """The objects of the text being edited (not the file on disk), with the issues each would have, and the kinds with their fields for the Add form.

    References to documents are judged against the project as it is saved; a selector is read against the names the saved file declares, so a name added in the
    same unsaved edit is reported until it is saved.
    """
    from mtstudio.knowledge_objects.parser import KnowledgeError, parse_source
    root = Path(root)
    project = library.project_of(path)
    index = knowledge_index.index_for(root, project if project is not None else '')
    kinds = {name: {'label': row['label'], 'about': row['about'], 'fields': row['fields'], 'needs_onto': row['needs_onto'], 'needs_value': row['needs_value'], 'categories': row['categories']}
             for name, row in sorted(index.known.items())}
    try:
        objects, error = parse_source(source, index.known), None
    except KnowledgeError as problem:
        objects, error = [], str(problem)
    rows, issues = [], []
    for obj in objects:
        rows.append({**index.brief(obj), 'model': path})
        issues += index.check_new(path, obj)
    try:
        inherited = index.inherited(path)
    except Exception:   # a model that is not on disk yet has nothing inherited to show
        inherited = []
    info = knowledge_index._info(root.resolve(), path, index.known)
    elements = [{'name': name, 'kind': row['kind']} for name, row in info['elements'].items()]
    return {'path': path, 'objects': rows, 'error': error, 'issues': issues, 'kinds': kinds, 'inherited': inherited, 'elements': elements}
