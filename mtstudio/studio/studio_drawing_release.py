"""What a drawing states besides its views, and what becomes of it when it is released (docs/architecture/MT_DRAWINGS.md, "Released drawings").

  - The lines of a drawing's `document { }` block (requirements, values, notes) are printed on the sheet with their anchors, so that a limit another
    document set can be read on the sheet and cited from it.
  - Releasing keeps the sheet as it was: the source, the PDF, the SVG and the DXF go into `Drawings/Released/`, with a fingerprint of every file the
    model is built from. From then on that revision is shown from what was kept, never drawn again, and its file cannot be changed.
  - A change is a new revision, in a file of its own, that says which one it supersedes. The sheet then carries a table of its revisions, and the
    program says what differs from the one before.

Nothing here changes how a drawing is written: it only uses statements the document and drawing parsers already read.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path

from mtstudio.documents.parser import DocumentError, parse_document

FOLDER = 'Released'
KEPT = ('svg', 'pdf', 'dxf')
AFTER_RELEASE = ('released', 'superseded', 'withdrawn', 'archived')      # the only statuses a released revision may take
OPS = {'<=': 'at most', '>=': 'at least', '<': 'below', '>': 'above', '==': ''}
_FOLLOWS = re.compile(r'^Revision \S+ follows (.+?)\.?$')
_STATUS = re.compile(r'(\bstatus\s+)("[^"]*"|[\w-]+)(\s*;)')


def _text_hash(text: str) -> str:
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


# ----- the lines a drawing states -----

def _limit(unit: dict) -> str:
    check, limit = unit.get('check') or {}, unit.get('limit') or {}
    op, value, name = (check.get('op'), check.get('limit'), check.get('unit')) if check else (limit.get('op'), limit.get('value'), limit.get('unit'))
    if op not in OPS or value is None or isinstance(value, bool):
        return ''
    number = f'{value:g}' if isinstance(value, (int, float)) else str(value)
    return ' '.join(part for part in (OPS[op], number, name) if part)


def _applies(unit: dict) -> str:
    rows = unit.get('applies') or []
    rows = rows if isinstance(rows, list) else [rows]
    return '; '.join(str(row.get('text') or '') if isinstance(row, dict) else str(row) for row in rows).strip('; ')


def _sources(unit: dict) -> list[str]:
    follows = _FOLLOWS.match(unit.get('text') or '') if unit['kind'] == 'note' else None      # the note `new_revision` writes; the link index finds the document's id in its words
    found = [follows.group(1)] if follows else []
    for key in ('derivedFrom', 'from'):
        said = unit.get(key)
        found += [str(ref) for ref in (said if isinstance(said, list) else [said]) if ref]
    return list(dict.fromkeys(found))


def stated_lines(source: str) -> list[dict]:
    """[{anchor, text, sources}] for the lines of the drawing's `document { }` block that belong on the sheet, in the order they are written."""
    try:
        units = parse_document(source)['units']
    except (DocumentError, ValueError):
        return []
    rows = []
    for unit in units:
        if unit.get('drawing') or unit['kind'] not in ('requirement', 'parameter_value', 'note', 'caution', 'warning'):
            continue
        said = unit.get('statement') or unit.get('title') or unit.get('text') or ''
        if unit['kind'] == 'requirement':
            limit = _limit(unit)
            text = said.rstrip('.') + (f': {unit.get("modality") or "shall"} be {limit}' if limit and not unit.get('statement') else '')
        else:
            text = unit.get('text') or said
        condition, sources = _applies(unit), _sources(unit)
        text = text.rstrip('.') + (f', for {condition}' if condition else '') + (f' ({", ".join(sources)})' if sources and unit['kind'] != 'note' else '') + '.'
        rows.append({'anchor': unit['anchor'], 'text': f'{unit["anchor"]}  {text}' if unit.get('native_anchor') else text, 'sources': sources})
    return rows


# ----- released revisions -----

def _record_path(root: Path, source_path: str, ending: str) -> Path:
    path = Path(root).resolve() / source_path
    return path.parent / FOLDER / f'{path.stem}.{ending}'


def _same_text(one: str, other: str) -> bool:
    """Whether two sources are the same apart from the status (a released revision may become superseded or withdrawn) and line endings."""
    plain = [_STATUS.sub(r'\1-\3', text.replace('\r\n', '\n').lstrip('﻿'), count=1).strip() for text in (one, other)]
    return plain[0] == plain[1]


def record(root, source_path: str | None) -> dict | None:
    """What was kept when this drawing was released, or None."""
    if not source_path:
        return None
    path = _record_path(root, source_path, 'json')
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None


def _model_files(root: Path, subject_path: str) -> dict:
    """{path: hash} of the model and of every file its build can read."""
    from mtstudio.studio.workspace_cache import dependencies
    found = {}
    for relative in dependencies(Path(root).resolve(), subject_path):
        try:
            found[relative] = hashlib.sha256((Path(root) / relative).read_bytes().replace(b'\r\n', b'\n')).hexdigest()
        except OSError:
            found[relative] = ''
    return found


def changed_files(root, kept: dict) -> list[str]:
    """The files of the model that differ from when the drawing was released."""
    before, now = kept.get('model_files') or {}, _model_files(root, kept['subject_path'])
    return sorted(path for path in {*before, *now} if before.get(path) != now.get(path))


def keep(root, source_path: str, source: str, reply: dict, files: dict) -> dict:
    """Keep a drawing as it is released. `reply` is the rendered sheet, `files` its {svg, pdf, dxf} bytes."""
    descriptor = reply['descriptor']
    kept = {'source': source, 'source_hash': _text_hash(source), 'id': descriptor.get('id') or '', 'revision': descriptor.get('revision') or '',
            'approved_by': descriptor.get('approvedBy') or '', 'released_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
            'subject_path': reply['subject_path'], 'model_files': _model_files(root, reply['subject_path']),
            'sheet': {key: value for key, value in reply.items() if key not in ('svg', 'content_hash')},
            'files': {ending: hashlib.sha256(data).hexdigest() for ending, data in files.items()}}
    _record_path(root, source_path, 'json').parent.mkdir(parents=True, exist_ok=True)
    for ending, data in files.items():
        _record_path(root, source_path, ending).write_bytes(data)
    _record_path(root, source_path, 'json').write_text(json.dumps(kept, ensure_ascii=False, indent=1), encoding='utf-8', newline='\n')   # last: a record is complete or it is not there
    return kept


def release_facts(root, kept: dict) -> dict:
    return {'revision': kept['revision'], 'approved_by': kept['approved_by'], 'released_at': kept['released_at'], 'model_changed': changed_files(root, kept)}


def kept_sheet(root, source_path: str | None, source: str, fmt: str):
    """The released sheet for this source, in the form `render_drawing` answers with, or None when it has to be drawn."""
    kept = record(root, source_path)
    if kept is None or not _same_text(kept['source'], source):
        return None
    if fmt == 'inspection':      # the sizes the released sheet states, not the model's of today
        from mtstudio.kernel.drawing_inspection import named_table
        return named_table((kept['sheet'].get('redraw') or {}).get('inspection'), (kept['id'] or Path(source_path).stem).replace('/', '-'))
    name = f'{(kept["id"] or Path(source_path).stem).replace("/", "-")}'
    try:
        data = _record_path(root, source_path, 'svg' if fmt == 'json' else fmt).read_bytes()
    except OSError:
        return None
    if hashlib.sha256(data).hexdigest() != (kept.get('files') or {}).get('svg' if fmt == 'json' else fmt):
        raise ValueError('The kept sheet of this released drawing was changed outside LOOM, so it is not shown as the released one.')
    if fmt != 'json':
        return data, f'{name}.{fmt}', {'pdf': 'application/pdf', 'svg': 'image/svg+xml', 'dxf': 'application/dxf'}[fmt]
    return {**kept['sheet'], 'svg': data.decode('utf-8'), 'content_hash': _text_hash(source), 'release': release_facts(root, kept)}


def refuse_change(root, source_path: str, source: str, status: str | None) -> None:
    """A released revision stays as it was: only its status may move on. Raises ValueError for anything else."""
    kept = record(root, source_path)
    if kept is None:
        return
    if not _same_text(kept['source'], source) or status not in AFTER_RELEASE:
        raise ValueError(f'Revision {kept["revision"]} of {kept["id"]} is released, so it cannot be changed. Make a new revision to change it.')


# ----- revisions -----

def _reference(descriptor: dict) -> str:
    return f'{descriptor.get("id") or ""}@{descriptor.get("revision") or ""}'


def _siblings(root, source_path: str) -> dict:
    """{reference: (path, descriptor, source)} of the drawings beside this one."""
    from mtstudio.language.mt_drawing import is_drawing, parse_drawing
    found = {}
    for path in sorted((Path(root).resolve() / source_path).parent.glob('*.mt')):
        try:
            text = path.read_text(encoding='utf-8-sig')
        except OSError:
            continue
        if is_drawing(text):
            descriptor = parse_drawing(text)['descriptor']
            found.setdefault(_reference(descriptor), (path, descriptor, text))
    return found


def _cited(source: str) -> list[str]:
    return list(dict.fromkeys(ref.split('#')[0] for row in stated_lines(source) for ref in row['sources']))


def _changed_by(source: str, before: str) -> str:
    """What changed a revision: the order its own note says it follows, else the documents its lines cite that the one before did not."""
    own, earlier = [row for row in stated_lines(source) if _FOLLOWS.match(row['text'])], {row['text'] for row in stated_lines(before)}
    follows = [ref for row in own if row['text'] not in earlier for ref in row['sources']]
    return ', '.join(follows or [ref for ref in _cited(source) if ref not in _cited(before)])


def history(root, source_path: str | None, source: str, descriptor: dict) -> list[dict]:
    """The revisions of this drawing, newest first, following what each one says it supersedes."""
    if not source_path:
        return []
    beside, rows, seen = None, [], set()
    while descriptor and _reference(descriptor) not in seen:
        seen.add(_reference(descriptor))
        rows.append({'revision': descriptor.get('revision') or '', 'date': descriptor.get('date') or '', 'change': '', 'first': not descriptor.get('supersedes'),
                     'status': descriptor.get('status') or 'draft', 'approved_by': descriptor.get('approvedBy') or ''})
        if not descriptor.get('supersedes'):
            break
        beside = _siblings(root, source_path) if beside is None else beside
        found = beside.get(descriptor['supersedes'])
        if not found:
            break
        _, descriptor, older = found
        rows[-1]['change'] = _changed_by(source, older)
        source = older
    return rows


def revision_table(rows: list[dict]) -> dict | None:
    """The revision table of the sheet, or None for a first revision."""
    if len(rows) < 2:
        return None
    short = lambda text, size: text if len(text) <= size else f'{text[:size - 1]}…'      # noqa: E731
    return {'title': 'REVISIONS', 'role': 'revisions', 'columns': ['Rev.', 'Date', 'Changed by', 'Approved'], 'widths': [12.0, 32.0, 44.0, 38.0], 'left': [True] * 4,
            'rows': [[row['revision'], row['date'], short('First issue' if row['first'] else row['change'] or '-', 22), short(row['approved_by'] or '-', 18)] for row in rows]}


def new_revision(root, source_path: str, change: str = '') -> dict:
    """The next revision of a released drawing, as a draft in a file of its own. `change` names the document that asks for it (a change order)."""
    from mtstudio.documents.requirements import next_revision, set_descriptor
    root = Path(root).resolve()
    path = root / source_path
    source = path.read_text(encoding='utf-8-sig')
    parsed = parse_document(source)
    descriptor = parsed['descriptor']
    if descriptor.get('status') not in AFTER_RELEASE:
        raise ValueError('This revision is not released yet, so it can still be changed. A new revision is made from a released one.')
    beside, old = _siblings(root, source_path), _reference(descriptor)
    newer = next((row for row in beside.values() if row[1].get('supersedes') == old), None)
    if newer:
        raise ValueError(f'{old} already has a next revision: {newer[0].name}.')
    revision = next_revision(descriptor.get('revision') or 'A')
    text = source
    if change.strip():
        line = f'note {json.dumps(f"Revision {revision} follows {change.strip()}.", ensure_ascii=False)};'
        close = parsed['spans'].get('document_close')
        if close is not None:
            text = f'{text[:close].rstrip()}\n    {line}\n  {text[close:]}'
        else:
            end = text.rstrip().rfind('}')
            text = f'{text[:end].rstrip()}\n  document {{\n    {line}\n  }}\n{text[end:]}'
    for key, value in (('revision', revision), ('status', 'draft'), ('date', json.dumps(date.today().isoformat())), ('approvedBy', '""'), ('supersedes', json.dumps(old))):
        text = set_descriptor(text, key, value)   # by the parser's spans, so a word inside a quoted title is never taken for a key (R2-P06)
    start, end = parse_document(text)['spans']['descriptor']
    text = text[:start] + re.sub(r'\s*\bcheckedBy\s+"[^"]*"\s*;', '', text[start:end]) + text[end:]
    name = f'{re.sub(r"_[A-Z0-9]+$", "", parsed["name"])}_{re.sub(r"[^A-Za-z0-9]+", "_", revision)}'
    a, b = parsed['spans']['name']
    text = text[:a] + name + text[b:]
    target = path.parent / f'{name}.mt'
    if target.exists():
        raise ValueError(f'{target.name} already exists.')
    parse_document(text)
    target.write_text(text, encoding='utf-8', newline='\n')
    return {'source_path': target.relative_to(root).as_posix(), 'source': text, 'reference': f'{descriptor.get("id") or ""}@{revision}', 'supersedes': old}


def supersede(root, source_path: str, descriptor: dict) -> str | None:
    """When a revision is released, the one it supersedes says so. Returns that reference, or None."""
    found = _siblings(root, source_path).get(descriptor.get('supersedes') or '')
    if not found or found[1].get('status') != 'released':
        return None
    path, _, text = found
    path.write_text(_STATUS.sub(r'\1superseded\3', text, count=1), encoding='utf-8', newline='\n')
    return descriptor['supersedes']


# ----- what changed -----

def _sizes(reply: dict) -> Counter:
    return Counter((row['feature'], row['quantity']) for row in ((reply.get('redraw') or {}).get('items') or []) if row['status'] not in ('datum', 'absorbed'))


def _notes(source: str) -> list[str]:
    from mtstudio.language.mt_drawing import parse_drawing
    return [*parse_drawing(source)['notes'], *[row['text'] for row in stated_lines(source)]]


def differences(before: dict, after: dict, old_source: str, new_source: str) -> dict:
    """What differs between two sheets: the sizes the redraw test lists, the notes and lines, and the sheet's own settings."""
    old, new = _sizes(before), _sizes(after)
    old_notes, new_notes = _notes(old_source), _notes(new_source)
    rows = lambda counter: [{'feature': feature, 'quantity': quantity, 'count': count} for (feature, quantity), count in sorted(counter.items())]     # noqa: E731
    settings = [{'name': name, 'before': (before.get('sheet') or {}).get(key), 'after': (after.get('sheet') or {}).get(key)}
                for key, name in (('size', 'Sheet size'), ('scale_label', 'Scale'), ('projection', 'Projection'))]
    result = {'sizes': {'gone': rows(old - new), 'new': rows(new - old)}, 'notes': {'gone': [n for n in old_notes if n not in new_notes], 'new': [n for n in new_notes if n not in old_notes]},
              'sheet': [row for row in settings if row['before'] != row['after']]}
    result['same'] = not (result['sheet'] or any(result['sizes'].values()) or any(result['notes'].values()))
    return result


def since_last_revision(root, source_path: str | None, source: str, descriptor: dict, reply: dict) -> dict | None:
    """What this revision changes against the released one it supersedes; None when that one was not kept."""
    if not source_path or not descriptor.get('supersedes'):
        return None
    found = _siblings(root, source_path).get(descriptor['supersedes'])
    kept = record(root, found[0].relative_to(Path(root).resolve()).as_posix()) if found else None
    return {'since': descriptor['supersedes'], **differences(kept['sheet'], reply, kept['source'], source)} if kept else None


def if_drawn_today(root, source_path: str) -> dict:
    """What a released drawing would show if it were drawn from the model as it is now."""
    from mtstudio.studio.studio_drawings import render_drawing
    kept = record(root, source_path)
    if kept is None:
        raise ValueError('This drawing has no released sheet to compare with.')
    live = render_drawing(root, source_path, source=kept['source'], use_kept=False)
    if live['problems']:
        raise ValueError(f'It cannot be drawn from the model as it is now: {live["problems"][0]}')
    return {'since': f'{kept["id"]}@{kept["revision"]}', **differences(kept['sheet'], live, kept['source'], kept['source'])}
