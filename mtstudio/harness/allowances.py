"""Allowed engagements: overlaps between parts that are meant to overlap, kept by a person next to the model.

A screw in a hole, a press fit, a tube in a weld bead: the solids overlap by design, and an interference check that counts them buries the
real clashes. `<project>/harness/allowances.json` lists what a person has agreed to:

    {"allow": [{"a": "deckScrew*", "b": "underframe*", "max_volume_m3": 4e-8, "reason": "screws engage the tube wall"}]}

`a` and `b` are case-insensitive wildcards over the part names in either order; `max_volume_m3` bounds the overlap that is allowed (leave it
out to allow any). An overlap that exceeds its bound is a real clash again. `min_gap_m` is the same for a pair that sits closer than the
clearance asked for: accepted down to that gap. `on` is the day it was agreed. Review > Inspect > Interference writes a row per accepted pair
(`accept`), the Brief's rules card edits the list as text. The agent can read this file (project.rules) and no tool it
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
        gap = row.get('min_gap_m')
        if gap is not None and (isinstance(gap, bool) or not isinstance(gap, (int, float)) or gap < 0 or gap != gap):
            raise ValueError(f'Allowance {index}: min_gap_m is a number of zero or more.')
        out.append({'a': row['a'].strip(), 'b': row['b'].strip(), 'reason': str(row.get('reason') or '')[:300], **({'max_volume_m3': float(limit)} if limit is not None else {}),
                    **({'min_gap_m': float(gap)} if gap is not None else {}), **({'on': row['on'][:10]} if isinstance(row.get('on'), str) and row['on'] else {})})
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
        state, rule = judge(row, allowances)
        if state == 'accepted':
            allowed.append({**row, 'reason': rule['reason']})
        else:
            real.append(row)
    return real, allowed


SLACK = 1.05   # an accepted overlap may grow by this much (a rounding, a small edit) before it is asked about again


def covers(rule: dict, a: str, b: str) -> bool:
    """Whether a rule is about these two parts, in either order."""
    return any(_like(first, a) and _like(second, b) for first, second in ((rule['a'], rule['b']), (rule['b'], rule['a'])))


def judge(row: dict, allowances: list[dict]) -> tuple[str, dict | None]:
    """('accepted' | 'changed' | 'open', the rule) of one overlap ({'overlap_m3'}) or too-close pair ({'distance_m'}): 'changed' is a pair a
    person accepted that has got worse than what they accepted."""
    about = [rule for rule in allowances if covers(rule, row['a'], row['b'])]
    for rule in about:
        limit = rule.get('max_volume_m3')
        if 'distance_m' in row:      # a pair allowed to overlap may also sit close; a gap has its own bound
            if (limit != 0 and 'min_gap_m' not in rule) or row['distance_m'] >= rule.get('min_gap_m', float('inf')):
                return 'accepted', rule
        elif limit is None or (limit > 0 and row['overlap_m3'] <= limit):
            return 'accepted', rule
    return ('changed', about[0]) if about else ('open', None)


def _exactly(name: str) -> str:
    """The pattern that matches this name only: part names carry [ ], which a wildcard reads as a set of letters."""
    return ''.join(f'[{letter}]' if letter in '*?[' else letter for letter in str(name))


def accept(root, project, pairs: list[dict], *, reason: str = '') -> list[dict]:
    """A person accepts pairs as they are now, each {'a', 'b'} with its 'overlap_m3' (a little slack, then it is asked about again) or its
    'distance_m'. Replaces what was accepted for the same two names. An overlap whose size could not be measured is accepted at any size."""
    import datetime
    new = {}
    for pair in pairs:
        a, b, overlap, gap = pair.get('a'), pair.get('b'), pair.get('overlap_m3'), pair.get('distance_m')
        if not str(a or '').strip() or not str(b or '').strip():
            raise ValueError('Accepting a pair needs the names of both parts.')
        for value in (overlap, gap):
            if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value < float('inf')):
                raise ValueError('The overlap or gap to accept is a number of zero or more.')
        row = {'a': _exactly(a), 'b': _exactly(b), 'reason': str(reason or '').strip(), 'on': datetime.date.today().isoformat()}
        key = frozenset((row['a'], row['b']))
        if gap is not None:
            row.update(max_volume_m3=0.0, min_gap_m=gap / SLACK)
        elif overlap:
            row['max_volume_m3'] = max(overlap * SLACK, new.get(key, {}).get('max_volume_m3', 0.0))      # two bodies of one name: the bigger overlap
        new[key] = row
    rows = [rule for rule in read(root, project) if frozenset((rule['a'], rule['b'])) not in new]
    if len(rows) + len(new) > LIMIT:
        raise ValueError(f'A project keeps up to {LIMIT} accepted pairs. Take some away first.')
    return write(root, project, [*rows, *new.values()])


def forget(root, project, a: str, b: str) -> list[dict]:
    """Take one rule away, named by its own two patterns as `read` gives them: the pair is asked about again."""
    rows = read(root, project)
    kept = [rule for rule in rows if {rule['a'], rule['b']} != {a, b}]
    if len(kept) == len(rows):
        raise ValueError('That accepted pair is not in the list any more.')
    return write(root, project, kept)
