"""The evidence ledger: every number the harness relied on, and every verdict it reached, with where each came from and when.

One append-only JSON-lines file per project, `<project>/harness/evidence.jsonl`, so it is versioned with the project and readable
without the Studio. Each record is chained to the one before by a hash, so an edit or a deleted line is detectable
(`verify_chain`), which is what lets a person trust it as an audit trail.

Four kinds of record:

  computed  an evaluator measured it: evaluator, version, arguments, the model revision it measured
  cited     taken from a document or a page: the source, when it was retrieved, the quoted text
  asserted  a person said so: who, and optionally why
  verdict   the judgement of one requirement at one moment: the verdict, the value it rested on, and the evidence behind it

A value is **stale** when the model it measured has changed since (`stale`). Nothing here edits a model or a brief, and nothing is
ever rewritten: a new measurement is a new record, so the history of a requirement is simply its verdict records in order.
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from mtstudio.harness import brief as briefs

KINDS = ('computed', 'cited', 'asserted', 'verdict')
FILE = ('harness', 'evidence.jsonl')
MAX_BYTES = 8_000_000   # about 30,000 records: past this, a person archives the file rather than the harness silently dropping history
GENESIS = '0' * 24
_LOCKS: dict[str, threading.Lock] = {}
_GUARD = threading.Lock()


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


SHARED = ':standards'   # the ledger of the shared Standards: reviews of a standard are seen from every project (DOC-095)


def path_of(root, project) -> Path:
    if project == SHARED:
        return Path(root) / 'Standards' / '.evidence' / 'evidence.jsonl'
    return briefs.project_folder(Path(root), project).joinpath(*FILE)


def _lock(path: Path) -> threading.Lock:
    with _GUARD:
        return _LOCKS.setdefault(str(Path(path).resolve()).lower(), threading.Lock())


@contextmanager
def _file_lock(path: Path, timeout: float = 10.0, stale: float = 30.0):
    """A lock between processes (the Studio, a script, a second window): a lock file made with O_EXCL, given up if its owner vanished."""
    lock = path.with_name(path.name + '.lock')
    path.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + timeout
    while True:
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            break
        except FileExistsError:
            try:
                if time.time() - lock.stat().st_mtime > stale:
                    lock.unlink(missing_ok=True)
                    continue
            except OSError:
                pass
            if time.monotonic() > deadline:
                raise ValueError('The evidence file is busy with another writer. Try again in a moment.')
            time.sleep(0.01)
    try:
        yield
    finally:
        for _ in range(50):
            try:
                lock.unlink(missing_ok=True)
                break
            except PermissionError:
                time.sleep(0.01)


def _last_valid(lines: list[str]) -> dict | None:
    """The newest record that can be read. A torn last line (a crash mid-write) is skipped, not allowed to wedge every later append."""
    for line in reversed(lines):
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and 'hash' in row and 'id' in row:
            return row
    return None


def _ends_with_newline(path: Path) -> bool:
    if not path.is_file() or path.stat().st_size == 0:
        return True
    with path.open('rb') as stream:
        stream.seek(-1, os.SEEK_END)
        return stream.read(1) == b'\n'



def _digest(record: dict) -> str:
    body = {key: value for key, value in record.items() if key != 'hash'}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode('utf-8')).hexdigest()[:24]


def _text(value, limit: int) -> str:
    return '' if value is None else str(value).strip()[:limit]


def _number(value):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value or value in (float('inf'), float('-inf')):
        raise ValueError('A value must be a finite number.')
    return float(value)


def _clean(record: dict) -> dict:
    """The record checked and tidied: what a ledger line may hold, with nothing the caller invented."""
    if not isinstance(record, dict) or record.get('kind') not in KINDS:
        raise ValueError(f'A record is one of: {", ".join(KINDS)}.')
    kind = record['kind']
    provenance = record.get('provenance') if isinstance(record.get('provenance'), dict) else {}
    out = {'kind': kind, 'quantity': _text(record.get('quantity'), 80), 'subject': {'source_path': _text((record.get('subject') or {}).get('source_path'), 300), 'revision': _text((record.get('subject') or {}).get('revision'), 40)},
           'used_for': [_text(item, 24) for item in (record.get('used_for') or [])][:20], 'run': _text(record.get('run'), 40), 'brief_hash': _text(record.get('brief_hash'), 24)}
    if not out['quantity']:
        raise ValueError('A record needs a quantity (or, for a verdict, the requirement id).')
    value = record.get('value')
    out['value'] = value if isinstance(value, (bool, str)) or value is None else _number(value)
    if isinstance(out['value'], str):
        out['value'] = out['value'][:300]
    out.update(unit=_text(record.get('unit'), 12), low=_number(record.get('low')), high=_number(record.get('high')), status=_text(record.get('status') or 'ok', 20), note=_text(record.get('note'), 400))
    if kind == 'computed':
        if not provenance.get('evaluator'):
            raise ValueError('A computed value names its evaluator.')
        out['provenance'] = {key: provenance.get(key) for key in ('evaluator', 'version', 'args', 'seconds', 'fidelity') if key in provenance}
    elif kind == 'cited':
        if not provenance.get('source') or not provenance.get('quote'):
            raise ValueError('A cited value names its source and quotes the text it was taken from.')
        out['provenance'] = {'source': _text(provenance['source'], 300), 'quote': _text(provenance['quote'], 600), 'retrieved': _text(provenance.get('retrieved') or now()[:10], 20),
                             **({'second_source': _text(provenance['second_source'], 300)} if provenance.get('second_source') else {}), **({'reviewed_by': _text(provenance['reviewed_by'], 80)} if provenance.get('reviewed_by') else {})}
    elif kind == 'asserted':
        if not _text(provenance.get('by'), 80):
            raise ValueError('An asserted value says who asserted it.')
        out['provenance'] = {'by': _text(provenance['by'], 80), **({'reason': _text(provenance['reason'], 400)} if provenance.get('reason') else {})}
    else:
        from mtstudio.harness.verification import VERDICTS
        if record.get('verdict') not in VERDICTS:
            raise ValueError(f'A verdict is one of: {", ".join(VERDICTS)}.')
        out['verdict'] = record['verdict']
        out['margin'] = _number(record.get('margin'))
        out['evidence'] = [_text(item, 24) for item in (record.get('evidence') or [])][:20]
        out['provenance'] = {'priority': _text(provenance.get('priority'), 12), 'agreed': bool(provenance.get('agreed'))}
    return out


def _lines(path: Path) -> list[str]:
    if not path.is_file():
        return []
    return [line for line in path.read_text(encoding='utf-8').split('\n') if line.strip()]


def append(root, project: str, record: dict) -> dict:
    """Add one record. It gets its id, its time and its place in the hash chain here; the caller cannot choose any of them."""
    path = path_of(root, project)
    cleaned = _clean(record)
    with _lock(path):
        with _file_lock(path):
            lines = _lines(path)
            if path.is_file() and path.stat().st_size > MAX_BYTES:
                raise ValueError('The evidence file is full. Archive harness/evidence.jsonl (move it aside) to start a new one.')
            previous = _last_valid(lines)
            number = int(previous['id'][1:]) + 1 if previous else 1
            full = {'id': f'e{number:05d}', 'at': now(), **cleaned, 'prev': previous['hash'] if previous else GENESIS}
            full['hash'] = _digest(full)
            path.parent.mkdir(parents=True, exist_ok=True)
            prefix = '' if _ends_with_newline(path) else '\n'   # a torn last line is left in place for verify_chain to report; the new record starts on its own line
            with path.open('a', encoding='utf-8', newline='\n') as stream:
                stream.write(prefix + json.dumps(full, ensure_ascii=False, separators=(',', ':')) + '\n')
                stream.flush()
                os.fsync(stream.fileno())
    return full


def append_many(root, project: str, records: list[dict]) -> list[dict]:
    return [append(root, project, row) for row in records]


def read(root, project: str, *, kind: str | None = None, quantity: str | None = None, run: str | None = None, source_path: str | None = None, limit: int = 200) -> list[dict]:
    """Records newest first, optionally narrowed. A line that cannot be read is skipped here and reported by `verify_chain`."""
    rows = []
    for line in reversed(_lines(path_of(root, project))):
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if (kind in (None, row.get('kind'))) and (quantity in (None, row.get('quantity'))) and (run in (None, row.get('run'))) and (source_path in (None, row.get('subject', {}).get('source_path'))):
            rows.append(row)
            if len(rows) >= limit:
                break
    return rows


def verify_chain(root, project: str) -> dict:
    """Is the ledger intact? Every record's hash must match its content and its `prev` must be the hash of the record before it."""
    previous, count = GENESIS, 0
    for number, line in enumerate(_lines(path_of(root, project)), 1):
        try:
            row = json.loads(line)
        except ValueError:
            return {'ok': False, 'records': count, 'broken_at': f'line {number}', 'reason': 'a line is not valid JSON'}
        if row.get('prev') != previous:
            return {'ok': False, 'records': count, 'broken_at': row.get('id', f'line {number}'), 'reason': 'a record was removed or reordered before this one'}
        if row.get('hash') != _digest(row):
            return {'ok': False, 'records': count, 'broken_at': row.get('id', f'line {number}'), 'reason': 'this record was changed after it was written'}
        previous, count = row['hash'], count + 1
    return {'ok': True, 'records': count}


def latest(root, project: str, source_path: str | None = None) -> dict:
    """The newest computed, cited or asserted record for each quantity, with a verdict-free view of what is currently known."""
    seen: dict = {}
    for row in read(root, project, source_path=source_path, limit=2000):
        if row['kind'] != 'verdict' and row['quantity'] not in seen:
            seen[row['quantity']] = row
    return seen


def stale(row: dict, current_revision: str | None) -> bool:
    """A measurement is stale when the model it measured has changed. Cited and asserted values have no model, so they never go stale this way."""
    return row['kind'] == 'computed' and bool(current_revision) and bool(row['subject'].get('revision')) and row['subject']['revision'] != current_revision


def history(root, project: str, requirement: str, limit: int = 50) -> list[dict]:
    """How one requirement's verdict has moved: its verdict records, newest first."""
    return [row for row in read(root, project, kind='verdict', quantity=requirement, limit=limit)]


def record_report(root, project: str, report: dict, *, run: str = '', by: str = '') -> dict:
    """Write what a verification measured and decided: one computed record per result, then one verdict per requirement pointing at them."""
    subject = {'source_path': report['source_path'], 'revision': report['revision']}
    ids = {}
    for result in report.get('results', []):
        record = append(root, project, {'kind': 'computed', 'quantity': result['quantity'], 'value': result['value'], 'unit': result['unit'], 'low': result['low'], 'high': result['high'],
                                        'status': result['status'], 'note': result['note'], 'subject': subject, 'run': run, 'brief_hash': report['brief_hash'],
                                        'provenance': {key: result['provenance'].get(key) for key in ('evaluator', 'version', 'args', 'seconds')} | {'fidelity': result['fidelity']}})
        ids[(result['evaluator'], result['quantity'])] = record['id']
    verdicts = []
    for row in report.get('verdicts', []):
        evidence = [ids[(row['evaluator'], row['quantity'])]] if (row.get('evaluator'), row['quantity']) in ids else []
        verdicts.append(append(root, project, {'kind': 'verdict', 'quantity': row['id'], 'verdict': row['verdict'], 'value': row['value'], 'unit': row['unit'], 'margin': row['margin'],
                                               'note': row['note'], 'subject': subject, 'run': run, 'brief_hash': report['brief_hash'], 'evidence': evidence,
                                               'provenance': {'priority': row['priority'], 'agreed': row['agreed']}}))
    return {'measurements': len(ids), 'verdicts': len(verdicts), 'ids': [row['id'] for row in verdicts]}
