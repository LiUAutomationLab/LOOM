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


def same_brief_ids(parsed: dict) -> dict:
    """Brief ids that more than one requirement of the document maps to (R-1.1 and R1.1 are both R1_1): id -> the anchors."""
    found: dict = {}
    for unit in parsed['units']:
        if unit['kind'] == 'requirement' and unit.get('anchor'):
            found.setdefault(brief_id(unit['anchor']), []).append(unit['anchor'])
    return {rid: anchors for rid, anchors in found.items() if len(anchors) > 1}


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
    clashing = same_brief_ids(parsed)
    if clashing:   # one verdict would be shown for two requirements (R2-P04)
        raise ValueError('Two requirements share one check id: ' + '; '.join(f'{", ".join(anchors)} are all {rid}' for rid, anchors in clashing.items())
                         + '. Give one of them another anchor.')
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
        if verdict.get('verdict') == 'unknown' and str(verdict.get('note') or '').startswith('Not applicable:'):   # it could not be checked, which is not "does not apply" (R2-F31)
            verdict['note'] = 'Cannot check:' + verdict['note'][len('Not applicable:'):]
        if verdict['anchor'] in open_conditions:
            verdict['applies'] = None
            verdict['conditions_open'] = open_conditions[verdict['anchor']]
    said = {unit.get('modality') for unit in parsed['units'] if unit['kind'] == 'requirement'} & {'shall', 'must'}
    if said == {'shall'} and isinstance(report.get('summary'), dict):   # the document's own word, not the Brief's (DOC-073)
        report['summary'] = {**report['summary'], 'explanation': re.sub(r'\bmust\b', 'shall', report['summary'].get('explanation') or '')}
    from mtstudio.documents import model_seen
    from mtstudio.documents.model_values import revision_of
    model_seen.mark(root, relative, model, revision_of(root, model))   # checked against the model as it is now (DOC-039)
    return {'path': relative, 'subject': model, 'revision': report['revision'], 'verdicts': report['verdicts'], 'summary': report['summary'],
            'results': report['results'], 'generated': report['generated'], 'not_applicable': skipped}


def import_to_brief(root: Path, relative: str, *, dry: bool = False) -> dict:
    """Merge the document's requirements into its project's Brief. Returns what changed. `dry` says what would change and writes nothing."""
    safe_path(root, relative)   # no path, or not a document: a clear refusal, not an AttributeError (DOC-010)
    project = project_of(relative)
    if not project:
        raise ValueError('A shared standard is applied to a project from that project; open a specification of the project instead.')
    parsed = parse_document(safe_path(root, relative).read_text(encoding='utf-8-sig'))
    doc_id = parsed['descriptor'].get('id') or parsed['name']
    state = briefs.read(root, project)['brief']
    clashing = same_brief_ids(parsed)
    if clashing:   # two anchors that become one Brief id: the second would quietly replace the first (R2-P04)
        raise ValueError('Two requirements would get the same Brief id: ' + '; '.join(f'{", ".join(anchors)} are all {rid}' for rid, anchors in clashing.items())
                         + '. Give one of them another anchor.')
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
    said = ' '.join(str(part) for part in (row['quantity'], row['op'], row.get('limit', ''), units.label(row.get('unit', '')) if row.get('unit') else '') if part not in (None, ''))   # with its unit: span >= 0.1 m (R2-F17)
    note = statement or f' statement {json.dumps(said, ensure_ascii=False)};'
    return f'requirement {row["id"]} {modality} {title} {{ verify review;{note} }}'


def revise(root: Path, relative: str, change: str = '') -> dict:
    """The next revision of any document, as a new draft file beside it (R2-F07): the same text with the next revision letter, today's
    date, `supersedes` the one it came from, no approvals, and a row in its revision history. The old one is marked superseded when the
    new one is released."""
    path = safe_path(root, relative)
    if not project_of(relative) and not relative.startswith('Standards/'):
        raise ValueError('A new revision is made of a document of a project or of the Standards.')
    change = ' '.join(str(change or '').split())[:200]
    source = path.read_text(encoding='utf-8-sig')
    parsed = parse_document(source)
    descriptor = parsed['descriptor']
    if descriptor.get('profile') == 'draw':
        raise ValueError('A drawing gets its next revision on the Drawings tab (New revision there), which keeps its sheets.')
    old = str(descriptor.get('revision') or 'A')
    revision = next_revision(old)
    doc_id = descriptor.get('id') or parsed['name']
    base = re.sub(r'_[A-Z0-9.]+$', '', parsed['name'])
    name = f'{base}_{revision.replace(".", "_")}'
    target = path.parent / f'{name}.mt'
    if target.exists():
        raise ValueError(f'{target.name} already exists: open it, it is the next revision.')
    text = source
    for key, value in (('revision', revision if re.fullmatch(r'[A-Za-z0-9]+', revision) else json.dumps(revision)), ('status', 'draft'),
                       ('date', json.dumps(date.today().isoformat())), ('supersedes', json.dumps(f'{doc_id}@{old}'))):
        text = set_descriptor(text, key, value)
    text = drop_section(text, 'approvals')
    row = f'{revision if re.fullmatch(r"[A-Za-z0-9]+", revision) else json.dumps(revision)} {json.dumps(date.today().isoformat())} {json.dumps(change or "New revision", ensure_ascii=False)};'
    spans = parse_document(text)['spans']
    if 'revisions' in spans:
        r_start, r_end = spans['revisions']
        close_at = text.rindex('}', r_start, r_end + 1)
        text = text[:close_at].rstrip(' ') + f'  {row}\n  ' + text[close_at:]
    a, b = spans['name']
    text = text[:a] + name + text[b:]
    new_relative = target.relative_to(Path(root).resolve()).as_posix()
    result = write_source(root, new_relative, text, create=True)
    return {'path': new_relative, 'reference': f'{doc_id}@{revision}', 'supersedes': f'{doc_id}@{old}', 'document': result}


def publish(root: Path, relative: str) -> dict:
    """Write agreed Brief rows that come from no document into the next revision of this specification, as a new file."""
    path = safe_path(root, relative)   # first: no path is a clear refusal (DOC-010)
    project = project_of(relative)
    if not project:
        raise ValueError('Publish works on a specification of a project.')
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
    for key, value in (('revision', revision), ('status', 'draft'), ('date', json.dumps(date.today().isoformat())),
                       ('supersedes', json.dumps(f'{doc_id}@{descriptor.get("revision") or "A"}'))):
        text = set_descriptor(text, key, value)
    text = drop_section(text, 'approvals')   # the old revision's sign-offs are not the new draft's (R2-P20)
    if 'revisions' in spans:   # the history gets the new revision's row (DOC-088); text before the descriptor is unchanged, so its place holds
        r_start, r_end = parse_document(text)['spans']['revisions']   # read again: the edits above moved it
        close_at = text.rindex('}', r_start, r_end + 1)
        row = f'    {revision if re.fullmatch(r"[A-Za-z0-9]+", revision) else json.dumps(revision)} {json.dumps(date.today().isoformat())} "Requirements from the Brief: {", ".join(row["id"] for row in rows)}";\n  '
        text = text[:close_at].rstrip(' ') + row + text[close_at:]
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


def set_descriptor(source: str, key: str, value: str) -> str:
    """Set one descriptor property of a document's text, writing it if it is missing. `value` is MT text (a name or a quoted string).
    Found by the parser's place for it, so a title that says "revision" is never touched (R2-P06), and a missing key goes right
    after the descriptor's brace however the rest is written (R2-P41)."""
    from mtstudio.documents.parser import parse_document
    spans = parse_document(source)['spans']
    found = spans.get('descriptor_values', {}).get(key)
    if found:
        return source[:found[0]] + value + source[found[1]:]
    brace = spans['descriptor'][0]
    following = re.match(r'[^\n]*\n([ \t]*)', source[brace:])
    indent = following[1] if following and following[1].strip() == '' and following[1] else '    '
    return source[:brace + 1] + f'\n{indent}{key} {value};' + source[brace + 1:]


def _whole_lines(source: str, begin: int, end: int) -> tuple[int, int]:
    """Widen a piece of text to its whole lines when nothing else is on them."""
    line_start = source.rfind('\n', 0, begin) + 1
    if not source[line_start:begin].strip():
        tail = re.match(r'[ \t]*\r?\n?', source[end:])[0]
        return line_start, end + len(tail)
    return begin, end


def drop_descriptor(source: str, key: str) -> str:
    """Take one property out of the descriptor (its whole line when it has one)."""
    from mtstudio.documents.parser import parse_document
    found = parse_document(source)['spans'].get('descriptor_values', {}).get(key)
    if not found:
        return source
    begin, end = _whole_lines(source, source.rindex(key, 0, found[0]), source.index(';', found[1]) + 1)
    return source[:begin] + source[end:]


def drop_section(source: str, section: str) -> str:
    """Take one section (revisions, approvals, source, about) out of a document's text, with its line."""
    from mtstudio.documents.parser import parse_document
    found = parse_document(source)['spans'].get('sections', {}).get(section)
    if not found:
        return source
    begin, end = _whole_lines(source, *found)
    return source[:begin] + source[end:]
