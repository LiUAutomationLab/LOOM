"""What holds for a quantity once defaults and overrides are taken into account (docs/architecture/MT_DOCUMENTS.md §16.3 step 5).

Documents state limits and values about the same quantity at different levels. A standard says "surface roughness shall be stated in the design; if
not, Ra <= 3.2 um shall apply" (a *default*). A specification says Ra <= 1.6 um. The Brief has an agreed requirement. This module answers "what holds?"
without choosing silently:

  - a **default** (`default` on a unit) holds only where no explicit statement about the quantity exists; otherwise it is *overridden*, and listed;
  - an explicit **value** (`== v`) is decided by precedence: an agreed Brief requirement, then a specification (released before draft), then a standard,
    then a report, then mail. A lower value is overridden by the highest one, and is listed with who overrode it;
  - **bounds** do not override each other, they combine: every one holds, so the allowed range is their intersection (the tightest upper bound and the
    tightest lower one). Bounds that cannot all hold are a conflict, and a value outside the bounds is a violation. Both are reported, not resolved.

The result always lists what was used and what was overridden, each with its reference and review state, so a person can see why.
"""
from __future__ import annotations

import math
from pathlib import Path

from mtstudio.documents import compare, links
from mtstudio.harness import brief as briefs
from mtstudio.harness import units

TIERS = {6: 'agreed requirement', **compare.AUTHORITY}
# Who decides a value: the project's agreed requirement, then its specification (it chooses within what a standard allows), then the standard, a report, mail.
# (compare.authority orders the other way for reporting, with the standard first: a standard's bounds bind a specification; its values do not.)
RANK = {6: 6, 4: 5, 3: 4, 5: 3, 2: 2, 1: 1, 0: 0}


def _brief_rows(root: Path, project: str | None, name: str) -> list[dict]:
    if not project:
        return []
    rows = []
    for requirement in briefs.read(root, project)['brief']['requirements']:
        if requirement.get('status') != 'agreed' or requirement.get('op') not in {'<=', '<', '>=', '>', '=='} or requirement.get('limit') is None or not requirement.get('unit'):
            continue
        if str(requirement.get('quantity', '')).split('.')[-1].casefold() != name.casefold() or not units.known(requirement['unit']):
            continue
        family = units.family(requirement['unit'])
        rows.append({'ref': f"Brief#{requirement['id']}", 'doc': 'Brief', 'doc_title': 'The project Brief', 'path': '', 'anchor': requirement['id'], 'kind': 'requirement', 'title': requirement.get('title', ''),
                     'op': requirement['op'], 'value': requirement['limit'], 'unit': requirement['unit'], 'family': family, 'name': name, 'default': False,
                     'si': units.convert(requirement['limit'], requirement['unit'], next(iter(units.FAMILIES[family]))), 'authority': 6, 'authority_name': TIERS[6], 'review': 'agreed', 'origin': 'project'})
    return rows


def _show(row: dict) -> str:
    return f"{row['op']} {row['value']:g} {row['unit']}".strip()


def _brief(row: dict, **extra) -> dict:
    return {'ref': row['ref'], 'says': _show(row), 'from': row['authority_name'], 'review': row['review'], 'default': row['default'], **extra}


def effective(index: links.Index, root: Path, project: str | None, name: str) -> dict:
    """What holds for the quantity called `name` (`span`, `Plate.span`, `mass`): see the module docstring."""
    short = name.split('.')[-1]
    rows = [row for row in compare.statements(index) if row['name'] and row['name'].split('.')[-1].casefold() == short.casefold()] + _brief_rows(root, project, short)
    if not rows:
        return {'quantity': name, 'status': 'none', 'effective': None, 'used': [], 'overridden': [], 'message': f'No document or agreed requirement states a limit or value for {name}.'}
    families = {row['family'] for row in rows}
    if len(families) > 1:
        return {'quantity': name, 'status': 'mixed', 'effective': None, 'used': [_brief(r) for r in rows], 'overridden': [], 'message': f'{name} is stated in different kinds of quantity ({", ".join(sorted(families))}); that needs a person.'}
    inapplicable = [row for row in rows if row.get('applies') is False]
    rows = [row for row in rows if row.get('applies') is not False]
    explicit = [row for row in rows if not row['default']]
    pool = explicit or [row for row in rows if row['default']]
    overridden = [_brief(row, reason='its condition does not hold for this model') for row in inapplicable]
    overridden += [_brief(row, reason='a default: holds only where nothing is stated, and an explicit statement exists') for row in rows if explicit and row['default']]
    fixed = [row for row in pool if row['op'] == '==']
    bounds = [row for row in pool if row['op'] != '==']
    used, status, message, winner = [], 'ok', '', None
    if fixed:
        top = max(RANK[row['authority']] for row in fixed)
        winners = [row for row in fixed if RANK[row['authority']] == top]
        if any(not math.isclose(row['si'], winners[0]['si'], rel_tol=1e-9) for row in winners):
            status, message = 'conflict', f"Statements of the same level ({winners[0]['authority_name']}) fix {short} to different values; a person decides."
        else:
            winner = winners[0]
            used.append(_brief(winner))
            for row in fixed:
                if row is not winner and row not in winners:
                    overridden.append(_brief(row, reason=f"overridden by {winner['ref']} ({winner['authority_name']})"))
                elif row is not winner:
                    used.append(_brief(row))
    lower = max((row for row in bounds if row['op'] in compare.LOWER), key=lambda row: row['si'], default=None)
    upper = min((row for row in bounds if row['op'] in compare.UPPER), key=lambda row: row['si'], default=None)
    kept = [row for row in (lower, upper) if row]
    for row in bounds:
        if any(row is other for other in kept):
            used.append(_brief(row))
        else:
            overridden.append(_brief(row, reason=f"holds, but {(upper if row['op'] in compare.UPPER else lower)['ref']} is tighter"))
    if status == 'ok':
        if lower and upper and (lower['si'] > upper['si'] or (lower['si'] == upper['si'] and not (lower['op'] == '>=' and upper['op'] == '<='))):
            status, message = 'conflict', f"{lower['ref']} ({_show(lower)}) and {upper['ref']} ({_show(upper)}) cannot both hold."
        elif winner:
            bad = [row for row in (lower, upper) if row and not compare.contains(compare.interval(row['op'], row['si']), winner['si'])]
            if bad:
                status, message = 'violates', f"{winner['ref']} fixes {short} at {_show(winner)}, which {bad[0]['ref']} ({_show(bad[0])}) does not allow."
    result = None
    if status == 'ok':
        result = {'text': _show(winner) if winner else ' and '.join(_show(row) for row in (lower, upper) if row), 'fixed': bool(winner)}
    return {'quantity': name, 'status': status, 'effective': result, 'defaults_only': not explicit, 'used': used, 'overridden': overridden, 'message': message}
