"""Requirements in documents and the harness Brief: one requirement system, two forms (MT_DOCUMENTS.md §7).

- *Check* a document: its requirements are judged by the harness verification against the document's subject model, without
  touching the Brief. The verdicts are the harness verdicts (pass, fail, uncertain, unknown, unchecked, error, waived).
- *Import to Brief*: each requirement becomes a Brief row whose source references `<doc id>@<revision>#<anchor>`. A row a person
  had agreed goes back to `proposed` when its limit, unit, quantity or check changed, because they agreed to the old one.
- *Publish*: agreed Brief rows that come from no document are written into a new revision of a specification
  (`PaperPlaneSpec_B.mt`, revision B, status draft, supersedes A). The released revision itself is never edited.
"""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

from mtstudio.documents import applicability, links
from mtstudio.documents.library import USER, project_of, read, reference, safe_path, subject_model, write_source
from mtstudio.documents.parser import parse_document
from mtstudio.harness import brief as briefs
from mtstudio.harness import builtin, evaluators, units, verification  # noqa: F401  (builtin registers the evaluators)

PRIORITY_TO_MODALITY = {'must': 'shall', 'should': 'should', 'nice': 'may'}
COMPARED = ('quantity', 'op', 'limit', 'unit', 'check')


def brief_id(anchor: str) -> str:
    """`R-2.1` -> `R2_1`: the Brief allows letters, digits and underscores."""
    text = re.sub(r'\.+', '_', anchor.replace('-', ''))
    text = re.sub(r'[^A-Za-z0-9_]', '', text)
    text = text if text[:1].isalpha() else 'R' + text
    return text[:24].strip('_') or 'R'


def _source_kind(descriptor: dict) -> str:
    origin, genre = descriptor.get('origin'), descriptor.get('genre')
    if origin == 'customer':
        return 'customer'
    if origin == 'external' and genre == 'specification':
        return 'standard'
    return 'other'


def brief_rows(parsed: dict) -> list[dict]:
    """The document's requirements as Brief rows (not yet merged with an existing Brief)."""
    ref, rows = reference(parsed), []
    for unit in parsed['units']:
        if unit['kind'] != 'requirement' or unit.get('review') == 'rejected':
            continue
        check = unit.get('check')
        when = '; '.join(condition['text'] for condition in applicability.conditions_of(parsed, unit))
        row = {'id': brief_id(unit['anchor']), 'title': unit['title'][:120],
               'statement': ((unit.get('statement') or unit.get('rationale') or '') + (f' Applies when: {when}.' if when else '')).strip()[:2000],
               'priority': unit['priority'], 'status': 'proposed',
               'source': {'kind': _source_kind(parsed['descriptor']), 'reference': f"{ref}#{unit['anchor']}"}}
        if check:
            row.update(quantity=check['quantity'], op=check['op'], limit=check['limit'], unit=check['unit'], check=check['evaluator'])
        else:
            row.update(quantity=unit.get('verify') or 'review', op='is_true', check=None)
        rows.append(row)
    return rows


def check(root: Path, relative: str) -> dict:
    """Verdicts for a document's requirements against its subject model, computed by the harness. The Brief is not changed."""
    parsed = parse_document(safe_path(root, relative).read_text(encoding='utf-8-sig'))
    model = subject_model(root, relative, parsed)
    if not model:
        return {'path': relative, 'subject': None, 'verdicts': [], 'summary': None,
                'note': 'This document has no subject model in its project (a standard applies through a specification), so nothing is checked.'}
    rows = brief_rows(parsed)
    by_ref = {row['source']['reference'].split('#', 1)[1]: row['id'] for row in rows}
    index = links.index_for(root, project_of(relative))
    doc = index.docs.get(relative)
    open_conditions, skipped = {}, []
    if doc is not None:   # a requirement that does not apply here is not judged (it would fail for a plate it was never meant for); one whose conditions are open is judged and says so
        for anchor, brief in list(by_ref.items()):
            judged = applicability.judge(root, index, doc, next(u for u in doc['parsed']['units'] if u['anchor'] == anchor))
            if judged['applies'] is False:
                skipped.append({'anchor': anchor, 'conditions': [c['text'] for c in judged['conditions'] if c.get('applies') is False]})
                rows = [row for row in rows if row['id'] != brief]
                del by_ref[anchor]
            elif judged['applies'] is None:
                open_conditions[anchor] = [c['needs'] for c in judged['conditions'] if c.get('needs')]
    report = verification.verify_brief(briefs.clean({'requirements': rows}), evaluators.Context(root, model))
    anchors = {value: key for key, value in by_ref.items()}
    for verdict in report['verdicts']:
        verdict['anchor'] = anchors.get(verdict['id'])
        if verdict['anchor'] in open_conditions:
            verdict['applies'] = None
            verdict['conditions_open'] = open_conditions[verdict['anchor']]
    return {'path': relative, 'subject': model, 'revision': report['revision'], 'verdicts': report['verdicts'], 'summary': report['summary'],
            'results': report['results'], 'generated': report['generated'], 'not_applicable': skipped}


def import_to_brief(root: Path, relative: str, *, dry: bool = False) -> dict:
    """Merge the document's requirements into its project's Brief. Returns what changed. `dry` says what would change and writes nothing."""
    project = project_of(relative)
    if not project:
        raise ValueError('A shared standard is applied to a project from that project; open a specification of the project instead.')
    parsed = parse_document(safe_path(root, relative).read_text(encoding='utf-8-sig'))
    doc_id = parsed['descriptor'].get('id') or parsed['name']
    state = briefs.read(root, project)['brief']
    existing = {row['id']: row for row in state['requirements']}
    added, updated, reopened, unchanged = [], [], [], []
    for row in brief_rows(parsed):
        tidy = briefs.clean_requirement(row)
        old = existing.get(tidy['id'])
        if old is None:
            existing[tidy['id']] = tidy
            added.append(tidy['id'])
            continue
        old_ref = old.get('source', {}).get('reference', '')
        if not old_ref.startswith(f'{doc_id}@'):
            raise ValueError(f'The Brief already has a requirement {tidy["id"]} from {old_ref or "a person"}. Rename the anchor in the document or in the Brief.')
        changed = any(old.get(key) != tidy.get(key) for key in COMPARED)
        tidy['status'] = old['status']
        if old['status'] == 'waived':
            tidy['waiver'] = old['waiver']
        if changed and old['status'] == 'agreed':
            tidy['status'] = 'proposed'
            reopened.append(tidy['id'])
        tidy['owner'] = old.get('owner', '')
        if changed or old_ref != tidy['source']['reference'] or old.get('title') != tidy['title'] or old.get('statement') != tidy['statement']:
            updated.append(tidy['id'])
        else:
            unchanged.append(tidy['id'])
        existing[tidy['id']] = tidy
    order = [row['id'] for row in state['requirements']] + [rid for rid in added]
    state['requirements'] = [existing[rid] for rid in order]
    if dry:
        return {'project': project, 'added': added, 'updated': updated, 'reopened': reopened, 'unchanged': unchanged, 'brief_hash': None, 'dry': True}
    saved = briefs.write(root, project, state)
    return {'project': project, 'added': added, 'updated': updated, 'reopened': reopened, 'unchanged': unchanged, 'brief_hash': saved['hash']}


def next_revision(revision: str) -> str:
    text = str(revision or 'A')
    if text.isdigit():
        return str(int(text) + 1)
    if re.fullmatch(r'[A-Z]+', text):
        letters = list(text)
        index = len(letters) - 1
        while index >= 0:
            if letters[index] != 'Z':
                letters[index] = chr(ord(letters[index]) + 1)
                return ''.join(letters)
            letters[index] = 'A'
            index -= 1
        return 'A' + ''.join(letters)
    return text + '.1'


def _requirement_line(row: dict, subject: str | None) -> str:
    modality = PRIORITY_TO_MODALITY.get(row['priority'], 'should')
    title = json.dumps(row['title'], ensure_ascii=False)
    check = row.get('check')
    statement = f' statement {json.dumps(row["statement"], ensure_ascii=False)};' if row.get('statement') else ''
    if check and row['op'] in {'<=', '>=', '<', '>', '=='}:
        unit = units.label(row.get('unit', '')) if row.get('unit') else ''
        limit = f'{row["limit"]:g} {unit}'.strip()
        if check['evaluator'] == 'model.parameter':
            name = (check.get('args') or {}).get('name') or row['quantity']
            expression = f'{subject}.{name}' if subject else name
            return f'requirement {row["id"]} {modality} {title} {{ check {expression} {row["op"]} {limit};{statement} }}'
        quantity = check.get('quantity') or row['quantity']
        return f'requirement {row["id"]} {modality} {title} {{ check {quantity} {row["op"]} {limit} by {check["evaluator"]};{statement} }}'
    note = statement or f' statement {json.dumps(f"{row["quantity"]} {row["op"]} {row.get("limit", "")}".strip(), ensure_ascii=False)};'
    return f'requirement {row["id"]} {modality} {title} {{ verify review;{note} }}'


def publish(root: Path, relative: str) -> dict:
    """Write agreed Brief rows that come from no document into the next revision of this specification, as a new file."""
    project = project_of(relative)
    if not project:
        raise ValueError('Publish works on a specification of a project.')
    path = safe_path(root, relative)
    source = path.read_text(encoding='utf-8-sig')
    parsed = parse_document(source)
    descriptor = parsed['descriptor']
    if descriptor.get('profile') != 'norm':
        raise ValueError('Publish writes requirements into a specification (profile norm).')
    state = briefs.read(root, project)['brief']
    rows = [row for row in state['requirements'] if row['status'] == 'agreed' and '@' not in row.get('source', {}).get('reference', '')]
    if not rows:
        raise ValueError('There are no agreed Brief requirements that are not already in a document.')
    anchors = {brief_id(unit['anchor']) for unit in parsed['units'] if unit['kind'] == 'requirement'}
    clash = [row['id'] for row in rows if row['id'] in anchors]
    if clash:
        raise ValueError(f'The specification already has {", ".join(clash)}. Rename them in the Brief first.')
    revision = next_revision(descriptor.get('revision') or 'A')
    doc_id = descriptor.get('id') or parsed['name']
    subject = (parsed.get('about') or {}).get('object')
    spans = parsed['spans']
    insertion = ''.join(['    section "Requirements from the Brief" {\n',
                         *[f'      {_requirement_line(row, subject)}\n' for row in rows], '    }\n  '])
    close = spans['document_close']
    text = source[:close].rstrip(' ') + insertion + source[close:]
    start, end = spans['descriptor']
    block = text[start:end]
    block = _set(block, 'revision', revision)
    block = _set(block, 'status', 'draft')
    block = _set(block, 'date', json.dumps(date.today().isoformat()))
    block = _set(block, 'supersedes', json.dumps(f'{doc_id}@{descriptor.get("revision") or "A"}'))
    text = text[:start] + block + text[end:]
    base = re.sub(r'_[A-Z0-9.]+$', '', parsed['name'])
    name = f'{base}_{revision.replace(".", "_")}'
    a, b = spans['name']
    text = text[:a] + name + text[b:]
    target = path.parent / f'{name}.mt'
    new_relative = target.relative_to(Path(root).resolve()).as_posix()
    result = write_source(root, new_relative, text, create=True)
    new_ref = f'{doc_id}@{revision}'
    for row in state['requirements']:
        if row in rows:
            row['source'] = {**row['source'], 'reference': f'{new_ref}#{row["id"]}'}
    briefs.write(root, project, state)
    return {'path': new_relative, 'reference': new_ref, 'published': [row['id'] for row in rows], 'document': result}


def _set(block: str, key: str, value: str) -> str:
    """Set one descriptor property, writing it if it is missing. `value` is MT text (a name or a quoted string)."""
    pattern = re.compile(rf'(\b{key}\s+)([^;]*)(;)')
    if pattern.search(block):
        return pattern.sub(lambda m: m.group(1) + value + m.group(3), block, count=1)
    return block.replace('role Document;', f'role Document;\n    {key} {value};', 1)
