"""What the help bot can read besides the FAQ and the tutorials: the app's own descriptions of itself.

Every ribbon button has a one-line tip, every library class a summary, and the sketch language has its reference. They are written where the feature is
built, so they are always right about it, and reading them means the bot knows a feature the day it exists, not the day someone writes an FAQ entry.

Each function gives passages as (title, text, source), the same shape the FAQ and tutorial passages have.
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
QUOTED = r"'((?:[^'\\]|\\.)*)'"
TAB = re.compile(r"^ {2}\{\s*id:\s*'(\w+)',\s*label:\s*" + QUOTED)           # a tab, two spaces in:   { id: 'sketch', label: 'Sketch', ...
PANEL = re.compile(r"^ {4}\{\s*label:\s*" + QUOTED + r"[^{}]*?\bcommands:")    # a group of buttons:     { label: 'Draw', stacked: true, commands: [
COMMAND = re.compile(r"^ {6}\{\s*label:\s*" + QUOTED)                          # a button
TIP = re.compile(r"\btip:\s*" + QUOTED)
CLASS = re.compile(r"\bclass:\s*'([\w.]+)'")
KEY = re.compile(r"\bkey:\s*'(\w)'")


def _plain(text: str) -> str:
    return text.replace("\\'", "'").replace('\\"', '"').strip()


@lru_cache(maxsize=1)
def summaries() -> dict:
    """The summary of every class the Insert menu offers, by class name."""
    try:
        from mtstudio.studio.studio_commands import library_catalog
        return {row['class']: re.sub(r'\s+', ' ', str(row.get('summary') or '')).strip() for row in library_catalog(REPO / 'model_library')}
    except Exception:   # the library may be unreadable: the bot still has everything else
        return {}


@lru_cache(maxsize=1)
def ribbon_passages() -> tuple:
    """One passage for each ribbon button: what it does (its tip, or its class's summary), and where to find it (tab, group) and its key."""
    path = REPO / 'ui' / 'src' / 'commandMap.js'
    if not path.is_file():
        return ()
    rows, tab, panel = [], '', ''
    for line in path.read_text(encoding='utf-8', errors='replace').splitlines():
        found = TAB.search(line)
        if found:
            tab, panel = _plain(found.group(2)), ''
            continue
        found = PANEL.search(line)
        if found:
            panel = _plain(found.group(1))
            continue
        found = COMMAND.search(line)
        if not (found and tab and panel) or re.search(r'\bplanned:\s*true', line):
            continue
        tip, cls, key = TIP.search(line), CLASS.search(line), KEY.search(line)
        text = _plain(tip.group(1)) if tip else summaries().get(cls.group(1), '') if cls else ''
        if not text:
            continue
        label = _plain(found.group(1))
        where = f'On the {tab} tab, in the {panel} group' + (f', or press {key.group(1).upper()}' if key else '') + '.'
        rows.append((label, f'{label}: {text} {where}', f'Ribbon: {tab}'))
    return tuple(rows)


@lru_cache(maxsize=1)
def class_passages() -> tuple:
    """One passage for each class of the Standard Library that the Insert menu offers: its name, group and what it does."""
    rows = []
    try:
        from mtstudio.studio.studio_commands import library_catalog
        catalog = library_catalog(REPO / 'model_library')
    except Exception:
        return ()
    for row in catalog:
        summary = re.sub(r'\s+', ' ', str(row.get('summary') or '')).strip()
        if not summary:
            continue
        name = re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', str(row['name']))
        rows.append((name, f"{name} ({row.get('group') or 'Geometry'}): {summary} Insert it with the Insert menu, or search {row['name']}.", f"Library: {row['class']}"))
    return tuple(rows)


@lru_cache(maxsize=1)
def reference_passages() -> tuple:
    """The sketch language reference, a passage for each block of it (the statements for dimensions, constraints and shapes)."""
    path = REPO / 'docs' / 'architecture' / 'MT_SKETCH_LANGUAGE.md'
    if not path.is_file():
        return ()
    rows = []
    for chunk in re.split(r'\n(?=#{1,3} )', path.read_text(encoding='utf-8', errors='replace')):
        title = chunk.split('\n', 1)[0].lstrip('# ').strip()
        text = re.sub(r'\s+', ' ', chunk.split('\n', 1)[1] if '\n' in chunk else '').strip()
        if len(text) > 120:
            rows.append((f'Sketch language: {title}', text[:1500], 'Sketch language reference'))
    return tuple(rows)


@lru_cache(maxsize=1)
def setting_passages() -> tuple:
    """Every setting of Preferences, from the feature registry: what it does and where it is (a setting has no ribbon tip, so the bot knew none of them)."""
    from mtstudio.studio import feature_registry
    rows = []
    for row in feature_registry.load().get('features', []):
        if row['kind'] != 'setting':
            continue
        where = ' > '.join(part for part in (row['tab'], row['block']) if part)
        default = row['detail'].get('default')
        shown = ('on' if default else 'off') if isinstance(default, bool) else default
        what = '' if row['summary'].strip().rstrip('.') == row['name'].strip().rstrip('.') else f"{row['summary'].rstrip('.')}. "
        rows.append((row['name'], f"{row['name']}: {what}A setting in Preferences, under {where}" + (f" (it starts {shown})." if shown not in (None, '') and not isinstance(shown, (list, dict)) else '.'), 'Preferences'))
    return tuple(rows)


def all_passages() -> tuple:
    return ribbon_passages() + class_passages() + reference_passages() + setting_passages()
