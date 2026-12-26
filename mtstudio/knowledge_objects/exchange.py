"""Bring harvested knowledge into models from a plain JSON exchange file (docs/architecture/MT_KNOWLEDGE_OBJECTS.md, section 4.7).

A harvest of a CAD system's notes (for example CATIA notes) is one writer among several: it emits this file, and MT reads the file, not the harvest's own
database. Nothing is copied into the repository: the file stays where the person keeps it, and the objects are written into the user's models and documents.
Every object arrives `source imported` and `review extracted`, and what the harvest could not carry over is written down as `unresolved`, never guessed.

    {
      "format": "mt-knowledge-exchange", "version": 1,
      "source": {"system": "CATIA harvest", "name": "harvested_cad", "extracted": "2026-11-23"},
      "noteSets": [{"id": "BR-STANDARD-NOTES", "revision": "C", "title": "Standard notes", "notes": [{"code": "SN-1", "text": "Dimensions in mm."}]}],
      "models": [{"model": "ArmBracket", "noteSets": ["BR-STANDARD-NOTES@C"],
                  "objects": [{"kind": "note", "id": "PN-8", "statement": "Fastener installation per BST-4314.", "governedBy": ["BST-4314"],
                               "fields": {"noteType": "part"}, "unresolved": ["the issue of BST-4314 was not in the harvest"]}]}]
    }

`plan` says what would be written and what could not be matched; `apply` writes it. A model is named by its path or by its name inside the project; an object whose id
the model already has is left alone (a re-run adds nothing twice). Run it from a terminal with
`python -m mtstudio.knowledge_objects.exchange --root model_library --project Brannvik harvest.json [--apply]`.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from mtstudio.documents import library
from mtstudio.knowledge_objects import authoring, kinds as kind_table
from mtstudio.language.mt_source_document import content_hash, read_source
from mtstudio.language.path_scope import mt_files

FORMAT = 'mt-knowledge-exchange'
SAFE = re.compile(r'[^A-Za-z0-9_]+')


class ExchangeError(ValueError):
    pass


def check(data) -> dict:
    if not isinstance(data, dict) or data.get('format') != FORMAT:
        raise ExchangeError(f'This is not a knowledge exchange file: it must be a JSON object with "format": "{FORMAT}".')
    if data.get('version') != 1:
        raise ExchangeError('Only version 1 of the knowledge exchange format is read.')
    for key in ('noteSets', 'models'):
        if not isinstance(data.get(key, []), list):
            raise ExchangeError(f'"{key}" must be a list.')
    return data


def _models(root: Path, project: str) -> dict:
    """The models of a project by path and by plain name."""
    from mtstudio.documents.role import is_document_file
    base = Path(root) / library.USER / project
    found: dict = {}
    for path in sorted(mt_files(base)) if base.is_dir() else []:
        if not path.is_symlink() and not is_document_file(path):
            relative = path.relative_to(root).as_posix()
            found[relative] = relative
            found.setdefault(path.stem, relative)
    return found


def _noteset_text(entry: dict, extracted: str) -> str:
    identifier, revision = str(entry['id']), str(entry.get('revision') or 'A')
    name = SAFE.sub('', identifier.title()) or 'NoteSet'
    clauses = []
    for number, note in enumerate(entry.get('notes') or [], 1):
        code = str(note.get('code') or f'N-{number}') if isinstance(note, dict) else f'N-{number}'
        text = note.get('text', '') if isinstance(note, dict) else str(note)
        clauses.append(f'    clause {SAFE.sub("-", code).strip("-") or number} {json.dumps(code)} {{ note {json.dumps(str(text))} review extracted; }}')
    return (f'MT {name}{SAFE.sub("", revision)} {{\n  descriptor {{ role Document; id {json.dumps(identifier)}; title {json.dumps(str(entry.get("title") or identifier))}; revision {SAFE.sub("", revision) or "A"}; '
            f'status as-received; profile list; genre specification; origin internal; }}\n  document {{\n' + '\n'.join(clauses) + '\n  }\n}\n')


def plan(root: Path, project: str, data: dict) -> dict:
    """What an import would write, and what it could not match. Nothing is written."""
    data = check(data)
    root = Path(root)
    by_name = _models(root, project)
    source = data.get('source') or {}
    known = kind_table.kinds(root, project)
    documents, models, unmatched = [], [], []
    base = Path(library.USER) / project / 'Documents'
    for entry in data.get('noteSets', []):
        path = (base / f"{entry['id']}_{entry.get('revision') or 'A'}.mt").as_posix()
        documents.append({'id': entry['id'], 'revision': str(entry.get('revision') or 'A'), 'path': path, 'notes': len(entry.get('notes') or []), 'exists': (root / path).is_file()})
    for entry in data.get('models', []):
        path = by_name.get(str(entry.get('model') or ''))
        row = {'model': entry.get('model'), 'path': path, 'status': 'ready' if path else 'no_such_model', 'add': [], 'skipped': [], 'errors': []}
        models.append(row)
        if not path:
            unmatched.append(entry.get('model'))
            continue
        text = (root / path).read_text(encoding='utf-8-sig')
        try:
            existing = {obj['id'] for obj in authoring.read(text, known)[0]}
        except ValueError as error:
            row.update(status='unreadable', errors=[str(error)])
            continue
        items = [{'kind': kind_table.NOTESET, 'ref': ref, 'id': f'notes:{ref}'} for ref in entry.get('noteSets') or []] + list(entry.get('objects') or [])
        for item in items:
            identifier = item.get('id')
            if identifier in existing:
                row['skipped'].append(identifier)
                continue
            params = {**item, 'source': 'imported', 'author': item.get('author') or source.get('system'), 'recorded': source.get('extracted')}
            params = {key: value for key, value in params.items() if value not in (None, '', [], {})}
            try:
                statement = authoring.statement_text(known, params, existing)
            except ValueError as error:
                row['errors'].append(f'{identifier or item.get("kind")}: {error}')
                continue
            existing.add(identifier or statement)
            row['add'].append({'id': identifier, 'statement': statement})
    return {'source': source, 'documents': documents, 'models': models, 'unmatched': unmatched,
            'counts': {'objects': sum(len(row['add']) for row in models), 'skipped': sum(len(row['skipped']) for row in models), 'errors': sum(len(row['errors']) for row in models), 'documents': sum(1 for row in documents if not row['exists'])}}


def _write_without_building(root: Path, relative: str, new: str, old_text: str) -> None:
    """Save a model whose only change is its knowledge section, without building it: the file must still parse as a model, its knowledge must read back, it must be
    the file that was read (not changed since), and a backup is kept where the Studio keeps its own. For a large assembly a full build per file would take most of an hour."""
    import os
    import shutil
    import tempfile
    from datetime import datetime
    from mtstudio.knowledge_objects.parser import parse_source
    from mtstudio.language.mt_descriptor import parse_descriptor
    path = Path(root) / relative
    if content_hash(read_source(path)) != content_hash(old_text):
        raise ExchangeError(f'{relative} changed on disk since it was read. Run the import again.')
    parse_descriptor(new)
    parse_source(new, kind_table.kinds(root))
    backup = Path(root).parent / 'output' / 'backups' / ('mt_edit_' + datetime.now().strftime('%Y%m%d_%H%M%S_%f')) / relative
    backup.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, backup)
    handle, name = tempfile.mkstemp(dir=path.parent, suffix='.tmp')
    try:
        with os.fdopen(handle, 'w', encoding='utf-8', newline='') as stream:
            stream.write(new)
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def apply(root: Path, project: str, data: dict, *, build: bool = True) -> dict:
    """Write what `plan` says: the note-set documents that do not exist yet, then the objects into each matched model.
    With `build` false a model is checked to parse and kept in a backup, but not built (the Studio's own save builds it)."""
    from mtstudio.studio.studio_server import save_source
    from mtstudio.language.mt_source_document import replace_section
    root = Path(root)
    work = plan(root, project, data)
    extracted = (data.get('source') or {}).get('extracted') or ''
    written = {'documents': [], 'models': []}
    for entry, row in zip(data.get('noteSets', []), work['documents']):
        if row['exists']:
            continue
        library.write_source(root, row['path'], _noteset_text(entry, extracted), create=True)
        written['documents'].append(row['path'])
    known = kind_table.kinds(root, project)
    for row in work['models']:
        if row['status'] != 'ready' or not row['add']:
            continue
        path = root / row['path']
        text = read_source(path)
        objects, statements = authoring.read(text, known)
        new = replace_section(text, 'knowledge', '\n'.join('    ' + item for item in [*statements, *[add['statement'] for add in row['add']]]))
        if build:
            save_source(root, row['path'], new, content_hash(text))
        else:
            _write_without_building(root, row['path'], new, text)
        written['models'].append({'path': row['path'], 'added': [add['id'] for add in row['add']]})
    return {**work, 'written': written}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description='Bring harvested knowledge into a project from a knowledge exchange JSON file.')
    parser.add_argument('file', type=Path)
    parser.add_argument('--root', type=Path, default=Path('model_library'))
    parser.add_argument('--project', required=True)
    parser.add_argument('--apply', action='store_true', help='write it (without this, only say what would be written)')
    parser.add_argument('--no-build', action='store_true', help='with --apply: do not build each model first (a backup is kept); for large assemblies')
    args = parser.parse_args(argv)
    data = json.loads(args.file.read_text(encoding='utf-8'))
    out = apply(args.root, args.project, data, build=not args.no_build) if args.apply else plan(args.root, args.project, data)
    counts = out['counts']
    print(f"{'Wrote' if args.apply else 'Would write'}: {counts['objects']} objects, {counts['documents']} note-set documents; {counts['skipped']} already there; {counts['errors']} refused.")
    for row in out['models']:
        print(f"  {row['model']}: {row['status']}, {len(row['add'])} to add" + (f", errors: {'; '.join(row['errors'])}" if row['errors'] else ''))
    if out['unmatched']:
        print('No such model in the project: ' + ', '.join(str(name) for name in out['unmatched']))
    return 1 if counts['errors'] else 0


if __name__ == '__main__':
    sys.exit(main())
