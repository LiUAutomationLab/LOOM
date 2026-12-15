"""Protected values: parts of a model that an agent may read but not change.

Four workspaces asked for the same thing in different words: an agent may change the model, never the rule that judges it (a minimum
bend radius, a tolerance, a clash allow-list, a limit) and never reach a state only a person reaches (a drawing's `released`).
`<project>/harness/protected.json` declares them, next to the model, in plain data:

    {"rules": [{"pattern": "configuration.minBendRadius", "reason": "shop tooling"},
               {"pattern": "*.status", "forbid": ["released"], "reason": "release is a person's decision"}]}

A pattern is a case-insensitive wildcard over the symbol paths and binding slots the model diff reports (`parameters.width`,
`steps.hammer.sizeX`), matching the whole path or any tail of it (`hammer.sizeX` is enough). A rule without `forbid` refuses any change to what it names, including removing it. With `forbid` it refuses only a new
value in that list. Nothing an agent can call writes this file: it is a person's, edited outside the agent's tools.

Enforcement is on the model diff, not on the command, so it holds whichever command or sequence made the change. The draft tools undo a
step that touches a protected value and say which rule it broke, and the run's guards fail a proposal that does, as a second line.
"""
from __future__ import annotations

import fnmatch
import json
import re
from pathlib import Path

from mtstudio.harness import brief as briefs
from mtstudio.harness import units
from mtstudio.language.mt_words import path_id

FILE = ('harness', 'protected.json')
LIMIT = 200


def path_of(root, project) -> Path:
    return briefs.project_folder(Path(root), project).joinpath(*FILE)


def clean(rules) -> list[dict]:
    if not isinstance(rules, list):
        raise ValueError('rules must be a list.')
    out = []
    for index, rule in enumerate(rules[:LIMIT], 1):
        if not isinstance(rule, dict) or not isinstance(rule.get('pattern'), str) or not rule['pattern'].strip():
            raise ValueError(f'Rule {index} needs a pattern.')
        forbid = rule.get('forbid')
        if forbid is not None and (not isinstance(forbid, list) or not forbid or not all(isinstance(item, str) for item in forbid)):
            raise ValueError(f'Rule {index}: forbid is a list of values; leave it out to refuse any change to the name.')   # an empty list would silently mean the opposite
        out.append({'pattern': rule['pattern'].strip(), 'reason': str(rule.get('reason') or '')[:300], **({'forbid': [item.strip() for item in forbid]} if forbid else {})})
    return out


def read(root, project) -> list[dict]:
    """The rules of a project; none when it has none. A damaged file refuses loudly: a guard that silently turns off is worse than no guard."""
    try:
        file = path_of(root, project)
    except ValueError:
        return []
    if not file.is_file():
        return []
    try:
        return clean(json.loads(file.read_text(encoding='utf-8')).get('rules', []))
    except (OSError, ValueError, AttributeError) as error:
        raise ValueError(f'The protected values file is damaged ({error}). Fix it before an agent works on this project.') from error


def write(root, project, rules) -> list[dict]:
    """Save the rules (validated, replaced whole, atomically). Only a person's route calls this: no agent tool does."""
    import os
    import tempfile
    cleaned = clean(rules)
    file = path_of(root, project)
    file.parent.mkdir(parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(dir=file.parent, prefix='.protected-', suffix='.tmp')
    try:
        with os.fdopen(handle, 'w', encoding='utf-8', newline='\n') as stream:
            json.dump({'rules': cleaned}, stream, indent=2)
        os.replace(name, file)
    finally:
        if os.path.exists(name):
            os.unlink(name)
    return cleaned


def _matches(rule: dict, name: str) -> bool:
    """The pattern matches the whole symbol path or any tail of it, so `base.sizeY` finds `steps.base.sizeY`."""
    parts, pattern = path_id(name.lower()).split('.'), path_id(rule['pattern'].lower())      # `parameters.width` and the older `configuration.width` are one name
    return any(fnmatch.fnmatchcase('.'.join(parts[start:]), pattern) for start in range(len(parts)))


NUMBER = re.compile(r'(-?\d+(?:\.\d+)?(?:e[-+]?\d+)?)\s*([a-z][a-z0-9/%]*)?')


def _text(value) -> str:
    return str(value).strip().strip('"').strip().lower() if value is not None else ''


def _canon(value) -> tuple:
    """A value in a form where spelling does not matter: a quantity as (family, value in the base unit), anything else as its text with the spaces taken out."""
    text = _text(value)
    found = NUMBER.fullmatch(text)
    if found:
        number, unit = float(found.group(1)), found.group(2) or ''
        family = units.family(unit) if unit else 'plain'
        if family == 'plain':
            return ('q', 'plain', number)
        if family:
            return ('q', family, number * units.FAMILIES[family][units.normal(unit)])
    return ('s', re.sub(r'\s+', '', text))


def _same(a: tuple, b: tuple) -> bool:
    if a[0] == b[0] == 'q':
        return a[1] == b[1] and abs(a[2] - b[2]) <= 1e-9 * max(1.0, abs(a[2]), abs(b[2]))
    return a == b


def _forbidden(value, forbid: list) -> bool:
    return any(_same(_canon(value), item) for item in forbid)


def violations(diff: dict, rules: list[dict]) -> list[dict]:
    """The rules a model diff breaks, each with what changed."""
    found = []

    def hit(rule, what, kind):
        found.append({'pattern': rule['pattern'], 'reason': rule.get('reason', ''), 'what': what, 'change': kind})
    for rule in rules:
        forbid = [_canon(item) for item in rule.get('forbid', [])]
        for row in diff.get('added', []):   # a new symbol is checked by its value when the rule names values (a parameter added as `status` with the value `released`)
            if _matches(rule, row['symbol']) and (not forbid or _forbidden(row.get('value'), forbid)):
                hit(rule, row['symbol'], 'added')
        for row in diff.get('removed', []):
            if _matches(rule, row['symbol']) and not forbid:
                hit(rule, row['symbol'], 'removed')
        for row in diff.get('changed', []):
            if not _matches(rule, row['symbol']):
                continue
            if not forbid or any(_forbidden(field['after'], forbid) for field in row['fields']):
                hit(rule, row['symbol'], 'changed')
        for row in diff.get('bindings', []):
            if _matches(rule, row['slot']) and (not forbid or _forbidden(row['after'], forbid)):
                hit(rule, row['slot'], 'changed')
    seen, unique = set(), []
    for row in found:
        key = (row['pattern'], row['what'])
        if key not in seen:
            seen.add(key)
            unique.append(row)
    return unique


def message(found: list[dict]) -> str:
    first = found[0]
    why = f' ({first["reason"]})' if first['reason'] else ''
    return f'{first["what"]} is protected by the rule {first["pattern"]!r}{why}: an agent may not change it. A person can.'
