"""Reviews and cited values as evidence (docs/architecture/MT_DOCUMENTS.md §16.3 step 1).

A review state in a document says *that* a unit was checked. The project's evidence ledger (harness/ledger.py) says who checked it, when, and what
the unit said at that moment. Two uses:

  - `review_unit` / `review_line` set the state in the document and add an `asserted` ledger record `review:<ref>` whose note carries a digest of
    the unit's content (its text, statement, limit, quantity and table cells; not its review state).
  - `changed_since_review` compares each reviewed unit's digest with the one in the ledger. A unit edited after its review is reported, because the
    review was of other words. The check runs in `links.Index.issues`, so the Unit panel, `doc.read` and the checks all show it.

Reviewing a table marks every row that waits for review in one write, and records one ledger entry for the table. Who reviewed is the name of the
person using the Studio unless the caller says otherwise; an explicit sign-off (a second person, a role) is a later refinement of `by`.
"""
from __future__ import annotations

import getpass
import hashlib
import json
import re
from pathlib import Path

from mtstudio.documents import library, links
from mtstudio.harness import ledger

PREFIX = 'review:'
SIGNOFF = 'signoff:'
DIGEST = re.compile(r'\bdigest ([0-9a-f]{12})\b')


def who(by: str | None = None) -> str:
    if by and by.strip():
        return by.strip()[:80]
    try:
        return getpass.getuser()[:80] or 'a person'
    except Exception:   # noqa: BLE001 - no user name on this machine
        return 'a person'


def digest(unit: dict) -> str:
    """What a reviewer read: the words and numbers of the unit, never its review state, its confidence or where it sits in the file."""
    body = {key: unit.get(key) for key in ('kind', 'title', 'text', 'statement', 'limit', 'quantity', 'binds', 'from', 'columns')}
    body['rows'] = [[cell.get('text', '') for cell in row['cells']] for row in unit.get('rows', [])]
    return hashlib.sha256(json.dumps(body, sort_keys=True, default=str, ensure_ascii=False).encode('utf-8')).hexdigest()[:12]


def owner(parsed: dict, line: int) -> dict | None:
    """The unit that owns a line: the unit written there, or the table one of whose rows is written there."""
    for unit in parsed['units']:
        if unit['locator'].get('mt_line') == line:
            return unit
        if any(row['locator'].get('mt_line') == line for row in unit.get('rows', [])):
            return unit
    return None


def _target(project: str | None, path: str | None) -> str | None:
    """The ledger a review is written to: the shared one for a document in the Standards, the project's for the rest (DOC-095)."""
    return ledger.SHARED if str(path or '').startswith(library.STANDARDS + '/') else project


def _rows(root: Path, project: str | None, **query) -> list[dict]:
    """Rows of the project's ledger and the shared one together, newest first: a standard reviewed from any project is seen in all."""
    rows = []
    for name in dict.fromkeys(name for name in (project, ledger.SHARED) if name):
        try:
            rows += ledger.read(Path(root), name, **query)
        except (OSError, ValueError):
            continue
    return sorted(rows, key=lambda row: str(row.get('at') or ''), reverse=True)


def _record(root: Path, project: str | None, doc_ref: str, path: str, unit: dict, state: str, by: str, rows: int) -> dict | None:
    project = _target(project, path)
    if not project:
        return None   # a document outside any project has no ledger to write to
    ref = links.ref_text(doc_ref, unit['anchor'])
    descriptor_revision = doc_ref.partition('@')[2]
    note = f"digest {digest(unit)}" + (f"; {rows} rows" if rows else '')
    try:
        return ledger.append(root, project, {'kind': 'asserted', 'quantity': PREFIX + ref, 'value': state, 'subject': {'source_path': path, 'revision': descriptor_revision},
                                             'note': note, 'provenance': {'by': by, 'reason': f'review {state}'}})
    except ValueError:
        return None   # a full or busy ledger must not block a review; the state in the document still changes


def _as_read(root: Path, relative: str, expected_hash: str | None) -> tuple[dict, str]:
    """The document parsed from the text on disk now, and that text's hash: the write then checks the file is still that text, so a save in between
    (which can move every line) never makes a review land on another unit."""
    from mtstudio.documents.parser import parse_document
    text = library.safe_path(root, relative).read_text(encoding='utf-8-sig')
    seen = library._hash(text)
    if expected_hash and seen != expected_hash:
        raise ValueError('The document changed since it was shown. Reload it and review again.')
    return parse_document(text), seen


def review_line(root: Path, project: str | None, relative: str, line: int, state: str, by: str | None = None, expected_hash: str | None = None) -> dict:
    """Set one review state (the unit on `line`, or one row) and record it. `expected_hash` is the content_hash of the text the line number was read from."""
    root = Path(root).resolve()
    try:
        line = int(line)   # "26" from a form is line 26 (R2-F30)
    except (TypeError, ValueError) as error:
        raise ValueError('Say which line to mark: its number, such as 26.') from error
    parsed, seen = _as_read(root, relative, expected_hash)
    unit = owner(parsed, line)
    result = library.set_review_lines(root, relative, [line], state, expected_hash=seen)
    if unit is not None:
        fresh = library.parsed_document(root, relative)
        current = next((u for u in fresh['units'] if u['anchor'] == unit['anchor']), unit)
        _record(root, project, library.reference(parsed).replace('@-', ''), relative, current, state, who(by), 0)
    return result


def review_unit(root: Path, project: str | None, relative: str, anchor: str, state: str, by: str | None = None, expected_hash: str | None = None) -> dict:
    """Review a unit and, for a table, every row that is waiting (`extracted`), in one write and one ledger record."""
    from mtstudio.documents.parser import REVIEW_STATES
    root = Path(root).resolve()
    if state not in REVIEW_STATES:
        raise ValueError(f'A review state is one of {", ".join(REVIEW_STATES)}.')
    parsed, seen = _as_read(root, relative, None)   # by anchor, so an older view on the client is fine; the lines are found in this text
    unit = next((u for u in parsed['units'] if u['anchor'] == anchor), None)
    if unit is None:
        raise ValueError(f'{relative} has no unit {anchor}.')
    lines = [row['locator']['mt_line'] for row in unit.get('rows', []) if row.get('review') == 'extracted']
    if unit.get('review'):
        lines.insert(0, unit['locator']['mt_line'])
    if not lines:
        raise ValueError(f'{anchor} has nothing waiting for review.' if unit.get('rows') else f'{anchor} was written in MT, not extracted, so it has no review state.')
    result = library.set_review_lines(root, relative, lines, state, expected_hash=seen)
    fresh = library.parsed_document(root, relative)
    current = next((u for u in fresh['units'] if u['anchor'] == anchor), unit)
    entry = _record(root, project, library.reference(parsed).replace('@-', ''), relative, current, state, who(by), len(lines) - (1 if unit.get('review') else 0))
    return {**result, 'reviewed_lines': len(lines), 'ledger': entry['id'] if entry else None}


def countersign(root: Path, project: str | None, relative: str, anchor: str, by: str) -> dict:
    """A second person signs off a review: someone other than the reviewer, and only while the unit still says what the reviewer read. Recorded in the ledger as `signoff:<ref>`."""
    project = _target(project, relative)
    if not project:
        raise ValueError('A sign-off is recorded in a project\'s evidence ledger: choose a project.')
    if not (by or '').strip():
        raise ValueError('Say who signs off.')
    root = Path(root).resolve()
    parsed = library.parsed_document(root, relative)
    unit = next((u for u in parsed['units'] if u['anchor'] == anchor), None)
    if unit is None:
        raise ValueError(f'{relative} has no unit {anchor}.')
    ref = links.ref_text(library.reference(parsed).replace('@-', ''), anchor)
    review = latest(root, project).get(PREFIX + ref)
    if review is None or review.get('value') not in {'reviewed', 'trusted'}:
        raise ValueError(f'{ref} has not been reviewed, so there is nothing to sign off.')
    seen = DIGEST.search(review.get('note') or '')
    if seen and seen.group(1) != digest(unit):
        raise ValueError(f'{ref} changed after it was reviewed. It needs a new review before it can be signed off.')
    if who(by).casefold() == str(review['provenance'].get('by') or '').strip().casefold():   # "alice " is Alice (DOC-013)
        raise ValueError(f"{who(by)} reviewed {ref}; a sign-off is by someone else.")
    waiting = [row.get('anchor') or str(index) for index, row in enumerate(unit.get('rows') or [], 1) if row.get('review') in {'rejected', 'extracted'}]
    if waiting:   # a table is signed off whole, so no row of it may be rejected or still waiting (R2-F28)
        raise ValueError(f'{ref} has rows that are rejected or not reviewed yet ({", ".join(map(str, waiting[:8]))}): settle them before signing off.')
    for earlier in _rows(root, project, kind='asserted', quantity=SIGNOFF + ref, limit=20):   # the same person signing the same content again adds nothing (R2-F28)
        if str(earlier['provenance'].get('by') or '').strip().casefold() == who(by).casefold() and f'digest {digest(unit)}' in str(earlier.get('note') or ''):
            return earlier
    return ledger.append(root, project, {'kind': 'asserted', 'quantity': SIGNOFF + ref, 'value': 'signed', 'subject': {'source_path': relative, 'revision': ref.partition('@')[2].partition('#')[0]},
                                         'note': f"digest {digest(unit)}; reviewed by {review['provenance'].get('by')}", 'provenance': {'by': who(by), 'reason': 'sign-off'}})


def signatures(root: Path, project: str | None, doc_ref: str, anchor: str, unit: dict | None = None) -> dict:
    """Who reviewed a unit, who signed it off, when, and whether each still holds for what the unit says now."""
    ref = links.ref_text(doc_ref, anchor)
    current = digest(unit) if unit else None
    out = {}
    for key, name in ((PREFIX, 'review'), (SIGNOFF, 'sign_off')):
        rows = _rows(root, project, kind='asserted', quantity=key + ref, limit=50)
        if rows:
            row = rows[0]
            seen = DIGEST.search(row.get('note') or '')
            out[name] = {'state': row['value'], 'by': row['provenance'].get('by'), 'at': row['at'], 'current': bool(seen and current and seen.group(1) == current) if seen and current else None}
    return out


def latest(root: Path, project: str | None) -> dict:
    """The newest review record of each unit: `review:<ref>` to the ledger row."""
    found = {}
    for row in _rows(root, project, kind='asserted', limit=10 ** 9):   # every row: an old review is still the newest of its unit (DOC-095); the file is read whole either way
        quantity = row.get('quantity', '')
        if quantity.startswith(PREFIX) and quantity not in found:
            found[quantity] = row
    return found


def changed_since_review(root: Path, project: str | None, doc: dict) -> list[dict]:
    """Units of one indexed document whose content is not what the latest ledger review saw."""
    records = latest(root, project)
    if not records:
        return []
    rows = []
    for unit in doc['parsed']['units']:
        record = records.get(PREFIX + links.ref_text(doc['ref'], unit['anchor']))
        if not record or record.get('value') not in {'reviewed', 'trusted'}:
            continue
        seen = DIGEST.search(record.get('note') or '')
        if seen and seen.group(1) != digest(unit):
            rows.append({'level': 'warning', 'kind': 'changed_since_review', 'anchor': unit['anchor'], 'line': unit['locator'].get('mt_line'), 'ref': links.ref_text(doc['ref'], unit['anchor']),
                         'message': f"{unit['anchor']} was marked {record['value']} by {record['provenance'].get('by')} on {record['at'][:10]}, and its content has changed since. Review it again."})
    return rows
