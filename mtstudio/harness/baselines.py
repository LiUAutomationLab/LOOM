"""A signed baseline: what a person agreed at a review, to compare later proposals with.

`<project>/harness/baselines/baseline-<n>.json` holds, for one model at one revision, the brief it was measured against, every verdict with its value, the
ledger records behind them, and who signed it and when. A later proposal or measurement is shown as a change from the newest baseline, requirement by
requirement. Written only by a person's route: no agent tool signs, and a signed file is never rewritten (a new sign-off is a new number).

A baseline records that the checks passed on the day, as the tools measured them: a green check is a rule applied, not proof the design is right. The
page says so beside every baseline.
"""
from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path

from mtstudio.harness import brief as briefs
from mtstudio.harness import verification

FOLDER = ('harness', 'baselines')
LIMIT = 200
RANK = {'pass': 4, 'not_applicable': 4, 'waived': 4, 'uncertain': 2, 'unknown': 1, 'unchecked': 1, 'error': 0, 'fail': 0}   # how good a verdict is, for the arrow


def _folder(root, project) -> Path:
    return briefs.project_folder(Path(root), project).joinpath(*FOLDER)


def _slim(row: dict) -> dict:
    return {key: row.get(key) for key in ('id', 'title', 'priority', 'verdict', 'value', 'unit', 'quantity', 'op', 'limit', 'limit_high', 'margin')}


def list_all(root, project) -> list[dict]:
    """Every baseline of the project, newest first. A file that is damaged is listed as damaged, never skipped."""
    folder = _folder(root, project)
    found = []
    for file in sorted(folder.glob('baseline-*.json')) if folder.is_dir() else []:
        match = re.fullmatch(r'baseline-(\d+)\.json', file.name)
        if not match:
            continue
        try:
            row = json.loads(file.read_text(encoding='utf-8'))
            if not isinstance(row, dict) or not isinstance(row.get('verdicts'), list):
                raise ValueError('not a baseline')
            found.append(row)
        except (OSError, ValueError) as error:
            found.append({'n': int(match.group(1)), 'damaged': str(error), 'verdicts': []})
    return sorted(found, key=lambda row: -row['n'])


def latest(root, project) -> dict | None:
    rows = [row for row in list_all(root, project) if not row.get('damaged')]
    return rows[0] if rows else None


def sign(root, project: str, source_path: str, by: str, note: str = '') -> dict:
    """A person signs off the model as it is now: measure it against the brief, record the evidence, and write the baseline."""
    from mtstudio.studio import studio_harness
    by = (by or '').strip()[:80]
    if not by:
        raise ValueError('A baseline is signed by a name.')
    report = studio_harness.verify(Path(root), project, source_path)   # checks the model belongs to the project, measures it, and records the evidence
    if not report['verdicts']:
        raise ValueError('The brief has no requirements to sign off: add some first.')
    existing = list_all(root, project)
    if len(existing) >= LIMIT:
        raise ValueError(f'A project keeps at most {LIMIT} baselines.')
    number = max((row['n'] for row in existing), default=0) + 1
    from datetime import datetime, timezone
    baseline = {'n': number, 'signed_by': by, 'signed_at': datetime.now(timezone.utc).isoformat(timespec='seconds'), 'note': str(note or '').strip()[:500], 'source_path': source_path,
                'revision': report['revision'], 'brief_hash': report['brief_hash'], 'overall': report['summary']['overall'], 'verdicts': [_slim(row) for row in report['verdicts']],
                'ledger': (report.get('ledger') or {}).get('ids', []),
                'caution': 'A green check means a rule was applied by a tool on this revision. It is not proof that the design is right.'}
    folder = _folder(root, project)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f'baseline-{number}.json'
    handle, name = tempfile.mkstemp(dir=folder, prefix='.baseline-', suffix='.tmp')
    try:
        with os.fdopen(handle, 'w', encoding='utf-8', newline='\n') as stream:
            json.dump(baseline, stream, indent=2)
        os.replace(name, target)
    finally:
        if os.path.exists(name):
            os.unlink(name)
    return baseline


def compare(baseline: dict | None, verdicts: list[dict]) -> dict | None:
    """How a set of verdicts moved from a baseline: one row per requirement in either, with a direction. None when there is no baseline."""
    if not baseline:
        return None
    then = {row['id']: row for row in baseline['verdicts']}
    now = {row['id']: row for row in verdicts or []}
    rows = []
    for rid in list(then) + [rid for rid in now if rid not in then]:
        was, is_ = then.get(rid), now.get(rid)
        if was is None:
            moved = 'new'
        elif is_ is None:
            moved = 'gone'
        else:
            gap = RANK.get(is_['verdict'], 1) - RANK.get(was['verdict'], 1)
            moved = 'better' if gap > 0 else 'worse' if gap < 0 else 'same'
        row = is_ or was
        rows.append({'id': rid, 'title': row.get('title'), 'was': was['verdict'] if was else None, 'now': is_['verdict'] if is_ else None, 'was_value': was.get('value') if was else None,
                     'now_value': is_.get('value') if is_ else None, 'unit': row.get('unit') or '', 'moved': moved})
    return {'baseline': baseline['n'], 'signed_by': baseline['signed_by'], 'signed_at': baseline['signed_at'], 'revision': baseline['revision'], 'rows': rows,
            'worse': sum(1 for row in rows if row['moved'] == 'worse'), 'better': sum(1 for row in rows if row['moved'] == 'better')}
