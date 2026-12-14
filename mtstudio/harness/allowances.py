"""Allowed engagements: overlaps between parts that are meant to overlap, kept by a person next to the model.

A screw in a hole, a press fit, a tube in a weld bead: the solids overlap by design, and an interference check that counts them buries the
real clashes. `<project>/harness/allowances.json` lists what a person has agreed to:

    {"allow": [{"a": "deckScrew*", "b": "underframe*", "max_volume_m3": 4e-8, "reason": "screws engage the tube wall"}]}

`a` and `b` are case-insensitive wildcards over the part names in either order; `max_volume_m3` bounds the overlap that is allowed (leave it
out to allow any). An overlap that exceeds its bound is a real clash again. The agent can read this file (project.rules) and no tool it
can call writes it, so it cannot make a clash go away by allowing it.
"""
from __future__ import annotations

import fnmatch
import json
from pathlib import Path

from mtstudio.harness import brief as briefs

FILE = ('harness', 'allowances.json')
LIMIT = 500


def clean(rows) -> list[dict]:
    if not isinstance(rows, list):
        raise ValueError('allow must be a list.')
    out = []
    for index, row in enumerate(rows[:LIMIT], 1):
        if not isinstance(row, dict) or not isinstance(row.get('a'), str) or not isinstance(row.get('b'), str) or not row['a'].strip() or not row['b'].strip():
            raise ValueError(f'Allowance {index} needs the two part names, a and b.')
        limit = row.get('max_volume_m3')
        if limit is not None and (isinstance(limit, bool) or not isinstance(limit, (int, float)) or limit < 0 or limit != limit):
            raise ValueError(f'Allowance {index}: max_volume_m3 is a number of zero or more.')
        out.append({'a': row['a'].strip(), 'b': row['b'].strip(), 'reason': str(row.get('reason') or '')[:300], **({'max_volume_m3': float(limit)} if limit is not None else {})})
    return out


def read(root, project) -> list[dict]:
    """The allowances of a project; none when it has none. A damaged file refuses rather than quietly allowing or forbidding everything."""
    try:
        file = briefs.project_folder(Path(root), project).joinpath(*FILE)
    except ValueError:
        return []
    if not file.is_file():
        return []
    try:
        return clean(json.loads(file.read_text(encoding='utf-8')).get('allow', []))
    except (OSError, ValueError, AttributeError) as error:
        raise ValueError(f'The allowances file is damaged ({error}).') from error


def write(root, project, rows) -> list[dict]:
    """Save the allowances (validated, replaced whole, atomically). Only a person's route calls this: no agent tool does."""
    import os
    import tempfile
    cleaned = clean(rows)
    file = briefs.project_folder(Path(root), project).joinpath(*FILE)
    file.parent.mkdir(parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(dir=file.parent, prefix='.allowances-', suffix='.tmp')
    try:
        with os.fdopen(handle, 'w', encoding='utf-8', newline='\n') as stream:
            json.dump({'allow': cleaned}, stream, indent=2)
        os.replace(name, file)
    finally:
        if os.path.exists(name):
            os.unlink(name)
    return cleaned


def _like(pattern: str, name: str) -> bool:
    return fnmatch.fnmatchcase(str(name).lower(), pattern.lower())


def naming_violations(diff: dict, allowances: list[dict]) -> list[str]:
    """Names the draft gave to new or renamed parts that an allowance would cover. An agent could otherwise make a clash \"allowed\" by calling the part deckScrew_x."""
    patterns = [rule[key] for rule in allowances for key in ('a', 'b')]
    return sorted({row['symbol'] for row in diff.get('added', []) if any(_like(pattern, row['symbol'].rsplit('.', 1)[-1]) for pattern in patterns)})


def split(overlaps: list[dict], allowances: list[dict]) -> tuple[list[dict], list[dict]]:
    """(real, allowed): the overlaps no allowance covers, and the ones one does, each allowed row carrying the reason."""
    real, allowed = [], []
    for row in overlaps:
        for rule in allowances:
            names = ((rule['a'], rule['b']), (rule['b'], rule['a']))
            if any(_like(first, row['a']) and _like(second, row['b']) for first, second in names) and row['overlap_m3'] <= rule.get('max_volume_m3', float('inf')):
                allowed.append({**row, 'reason': rule['reason']})
                break
        else:
            real.append(row)
    return real, allowed
