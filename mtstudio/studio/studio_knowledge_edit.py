"""The editing commands for knowledge objects: knowledge.add, knowledge.edit, knowledge.remove, knowledge.review (docs/architecture/MT_KNOWLEDGE_OBJECTS.md, section 4.5).

They take and return the model's source text like the other edit commands (module.edit, document.tags.set), so the Browser's form, the command palette and a
draft the harness is editing all go through the same code (mtstudio.knowledge_objects.authoring).
"""
from __future__ import annotations

from pathlib import Path

from mtstudio.documents import library
from mtstudio.knowledge_objects import authoring, kinds
from mtstudio.knowledge_objects.index import Knowledge
from mtstudio.language.path_scope import mt_files


def _known(root: Path, params: dict) -> dict:
    return kinds.kinds(root, library.project_of(params.get('source_path') or ''))


def _clean(params: dict) -> dict:
    return {key: value for key, value in params.items() if key != 'source_path'}


def suggest(root: Path, source_path: str, statement: str, onto=None) -> dict:
    """What a sentence suggests: its kind, and the documents it names (held ones as ID@REV, others as written)."""
    from mtstudio.documents import links
    project = library.project_of(source_path or '')
    docs = links.index_for(Path(root), project if project is not None else '')
    return {'kind': authoring.infer_kind(statement, onto), 'governedBy': authoring.detect_references(statement, docs)}


def add(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    params = dict(params)
    guess = None
    if not params.get('kind') or not params.get('governedBy'):
        guess = suggest(root, params.get('source_path') or '', str(params.get('statement') or ''), params.get('onto'))
        if not params.get('kind'):
            params['kind'] = guess['kind']
        if not params.get('governedBy') and guess['governedBy']:
            params['governedBy'] = guess['governedBy']
    changed, obj = authoring.add(source, _known(root, params), _clean(params))
    return changed, f"Added {obj['kind']} {obj['id']}", {'knowledge': {'object': Knowledge.brief(obj)}}


def edit(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    changes = {key: value for key, value in _clean(params).items() if key != 'id'}
    changed, obj = authoring.edit(source, _known(root, params), str(params.get('id') or ''), changes)
    return changed, f"Changed {obj['id']}", {'knowledge': {'object': Knowledge.brief(obj)}}


def remove(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    changed, gone = authoring.remove(source, _known(root, params), str(params.get('id') or ''))
    return changed, f"Removed {gone['id']}", {'knowledge': {'removed': gone['id']}}


def review(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    changed, obj = authoring.review(source, _known(root, params), str(params.get('id') or ''), str(params.get('state') or ''), params.get('author'))
    return changed, f"Marked {obj['id']} {obj['review']}", {'knowledge': {'object': Knowledge.brief(obj)}}


def edit_in(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    """Change a knowledge object that lives in ANOTHER file of the library and the open model only inherits (a part's own knowledge seen from the
    assembly): `file` is that file, `id` the object, `action` edit (with `changes`), review (with `state`, `author`) or remove. The file is changed on disk
    through the usual save (checked, with a backup under output/backups), the open model's text is returned as it was, and the reply says which file changed.
    Standard Library files are shipped and refused; the open model itself is edited with knowledge.edit / .review / .remove."""
    from mtstudio.studio.studio_library import library_source
    from mtstudio.studio.studio_source_editing import save_source
    file, identifier, action = str(params.get('file') or ''), str(params.get('id') or ''), str(params.get('action') or 'edit')
    library.safe_path(root, file)
    if not file.startswith('User Library/'):
        raise ValueError('Only files of the User Library can be changed here; the Standard Library is shipped with the app.')
    if file == str(params.get('source_path') or ''):
        raise ValueError('That is the open model: edit it with knowledge.edit.')
    document = library_source(Path(root), file)
    known = kinds.kinds(root, library.project_of(file))
    if action == 'edit':
        changes = params.get('changes')
        if not isinstance(changes, dict) or not changes:
            raise ValueError('Give changes: {statement?, value?, governedBy?, ...}')
        changed, obj = authoring.edit(document['source'], known, identifier, changes)
        said = f"Changed {obj['id']}"
    elif action == 'review':
        changed, obj = authoring.review(document['source'], known, identifier, str(params.get('state') or ''), params.get('author'))
        said = f"Marked {obj['id']} {obj['review']}"
    elif action == 'remove':
        changed, obj = authoring.remove(document['source'], known, identifier)
        said = f"Removed {obj['id']}"
    else:
        raise ValueError('action is edit, review or remove')
    save_source(Path(root), file, changed, document['content_hash'])
    return source, f"{said} in {file.rsplit('/', 1)[-1]}", {'knowledge': {'file': file, 'object': Knowledge.brief(obj) if action != 'remove' else None, 'removed': identifier if action == 'remove' else None}}


def from_binder(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    """Move the binder's notes into the knowledge section as Note objects, in their order; links and file paths stay in the
    binder (shown as Attachments). One edit, so one undo puts them back."""
    from mtstudio.studio.studio_document import _binder_from, _read_block, set_binder
    entries = _binder_from(_read_block(source, 'descriptor').get('binder'))
    notes = [entry for entry in entries if entry['kind'] == 'note']
    if not notes:
        raise ValueError('The binder of this model has no notes to move')
    known, added = _known(root, params), []
    for entry in notes:
        source, obj = authoring.add(source, known, {'kind': 'note', 'statement': entry['title'], 'source': 'typed'})
        added.append(obj['id'])
    source, _, _ = set_binder(root, source, {'entries': [entry for entry in entries if entry['kind'] != 'note']})
    return source, f'Moved {len(added)} note{"" if len(added) == 1 else "s"} from the binder to Knowledge', {'knowledge': {'added': added}}


def move_binder_notes(root: Path, *, apply: bool = False, backup_to: Path | None = None) -> list[dict]:
    """The one-time move for a whole library: every file of User Library whose binder still holds notes gets them moved into Knowledge (from_binder).
    One row per such file: {path, notes, moved | error}. Nothing is written unless `apply`; with it each file is first copied under `backup_to` (kept in the
    same folder layout), and a file that cannot be moved (it does not parse, a note is too long) is reported and left as it was. Running it again finds nothing."""
    from mtstudio.studio.studio_document import _binder_from, _read_block
    root, rows = Path(root), []
    if (root / 'model_library').is_dir():   # the checkout, not a library: its User Library would be made beside the code
        raise ValueError(f'{root} is a checkout, not a model library: give its model_library folder')
    for path in sorted(mt_files((root / 'User Library'))):
        relative = path.relative_to(root).as_posix()
        try:
            source = path.read_text(encoding='utf-8-sig')
            notes = [entry for entry in _binder_from(_read_block(source, 'descriptor').get('binder')) if entry['kind'] == 'note']
        except (OSError, ValueError, UnicodeDecodeError):
            continue
        if not notes:
            continue
        row = {'path': relative, 'notes': len(notes)}
        rows.append(row)
        try:
            moved, _, _ = from_binder(root, source, {'source_path': relative})
        except Exception as error:   # a file that does not read, or a note the knowledge section refuses
            row['error'] = str(error)
            continue
        if apply:
            if backup_to is not None:
                target = Path(backup_to) / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(source, encoding='utf-8', newline='')
            path.write_text(moved, encoding='utf-8', newline='')
            row['moved'] = True
    return rows


KNOWLEDGE_COMMANDS = {
    'knowledge.from_binder': ('Move the design binder\'s notes into Knowledge as Note objects; links and file paths stay', '', from_binder),
    'knowledge.suggest': ('The kind a sentence most likely is, and the documents it names', 'statement; onto?', None),
    'knowledge.list': ('The knowledge objects of the model being edited, with their issues and the kinds that may be written', '', None),
    'knowledge.add': ('Add a knowledge object (note, flag, definition, warning, ...) to the model', 'kind; statement?; id?; onto?; governedBy?; relatesTo?; value?; fields?: {name: value}; applies_when?; source?: typed | spoken | proposed | imported; author?; transcript?', add),
    'knowledge.edit': ('Change parts of a knowledge object; the rest stays as written', 'id; statement?; value?; onto?; governedBy?; fields?; review?; status?', edit),
    'knowledge.remove': ('Remove a knowledge object', 'id', remove),
    'knowledge.edit_in': ('Change a knowledge object of another file of the User Library (a part the open model inherits it from), saved to that file', 'file; id; action?: edit | review | remove; changes?; state?; author?', edit_in),
    'knowledge.review': ('A person marks a knowledge object reviewed, trusted or rejected', 'id; state: reviewed | trusted | rejected; author?', review),
}
