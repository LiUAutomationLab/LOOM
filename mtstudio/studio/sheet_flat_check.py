"""Sheet features the flat pattern does not hold (hands-on HS-04, 2026-12-08).

A FlatPattern (or Unfold) unfolds the solid its `sheet` names, as that solid stood: `flat.sheet = tray.solid` is the tray before anything added
later. An Edge flange or Hem inserted after it on the same sheet (`flange_1.sheet = tray.solid`) builds, but the flat keeps the old outline and
nothing said so. The flat is not moved to follow the newest feature on its own: its input is a written reference like any other, and a file may
mean to unfold an earlier stage. So the build warns on the flat pattern instead, naming the features it misses and the one to point it at.

Read from the module bindings of the file (studio_commands.list_modules), so it costs no geometry.
"""
from __future__ import annotations

import re

FLAT_CLASSES = ('FlatPattern', 'Unfold')
_REFERENCE = re.compile(r'(?<![\w.])([A-Za-z_]\w*)\.[A-Za-z_]\w*')


def _short(cls):
    return str(cls or '').split('<')[0].split('.')[-1]


def _is_sheet_feature(row):
    """A sheet-metal feature that changes the sheet (an Edge flange, a Hem, a Jog ...): a SheetMetal class that takes a `sheet`, not a flat."""
    cls = str(row.get('class') or '')
    return '.SheetMetal.' in f'.{cls}' and 'sheet' in (row.get('bindings') or {}) and _short(cls) not in FLAT_CLASSES


def flat_pattern_warnings(source: str) -> list[str]:
    """`flat: ...` warnings, one per flat pattern that misses sheet features built on the same sheet, in the form the Browser marks a module by."""
    from mtstudio.studio.studio_commands import list_modules
    try:
        modules = [row for row in list_modules(source) if not row.get('suppressed') and row.get('class')]
    except Exception:      # noqa: BLE001 - a check never costs the model its build
        return []
    by_name = {row['name']: row for row in modules}
    reads = {row['name']: {found for text in (row.get('bindings') or {}).values() for found in _REFERENCE.findall(str(text))
                           if found in by_name and found != row['name'] and found != 'inputs'} for row in modules}
    upstream_memo = {}

    def upstream(name, seen=()):
        if name in upstream_memo:
            return upstream_memo[name]
        found = set()
        for other in reads.get(name, ()):
            if other in seen:
                continue
            found |= {other, *upstream(other, (*seen, name))}
        upstream_memo[name] = found
        return found

    out = []
    for flat in modules:
        if _short(flat['class']) not in FLAT_CLASSES:
            continue
        before = upstream(flat['name'])
        sheets = {name for name in before if '.SheetMetal.' in f".{by_name[name]['class']}"}      # the sheet the flat unfolds, back to its base flange
        if not sheets:
            continue
        missed = [row['name'] for row in modules if _is_sheet_feature(row) and row['name'] not in before and row['name'] != flat['name']
                  and flat['name'] not in upstream(row['name']) and upstream(row['name']) & sheets]
        if not missed:
            continue
        # the newest of them: the one no other missed feature builds on, where the flat should read from
        last = [name for name in missed if not any(name in upstream(other) for other in missed if other != name)]
        names = ' and '.join(missed) if len(missed) <= 2 else ', '.join(missed[:-1]) + ' and ' + missed[-1]
        verb = 'comes' if len(missed) == 1 else 'come'
        pronoun = 'it' if len(missed) == 1 else 'them'
        hint = f' (set its sheet to {last[0]}.solid)' if len(last) == 1 else ''
        out.append(f"{flat['name']}: {names} {verb} after the flat pattern and {'is' if len(missed) == 1 else 'are'} not in it: "
                   f"move Flat pattern to the end{hint} so it unfolds {pronoun} too")
    return out
