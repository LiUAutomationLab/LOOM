"""Where a command lives in the ribbon, read from the same file the app is built from (`ui/src/commandMap.js`).

The command map is JavaScript, but its shape is regular: workspaces list tabs, tabs list panels, panels list commands, and one
command per line. This reads it line by line, so answers about "where is X" come from the app's real layout and change when it does.
A class that has a keyboard shortcut but no button (Box) is reported as exactly that, never as a button.
"""
from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TAB = re.compile(r"^  \{ id: '([\w]+)', label: '([^']+)'")
PANEL = re.compile(r"^    \{ label: '([^']+)'")
COMMAND = re.compile(r"^\s{6}\{ label: '([^']+)'(?P<rest>.*)")
MORE = re.compile(r"more: \[(.*?)\]")
WORKSPACE = re.compile(r"^  \{ id: '(\w+)',(?: group: '\w+',)? label: '([^']+)', tabs: \[(.*?)\] \}")   # group: the stage of the workspace menu (2026-12-19)
FIELD = lambda name, text: (re.search(rf"\b{name}: '((?:[^'\\]|\\.)*)'", text) or [None, ''])[1].replace("\\'", "'")


def read_commands(path: Path | None = None) -> list[dict]:
    """Every ribbon command: {workspace (the last one that lists the tab), workspaces (all of them), tab, panel, label, class, action, key, tip, button}."""
    path = path or REPO / 'ui' / 'src' / 'commandMap.js'
    if not path.is_file():
        return []
    rows, tab, panel, tabs_of, all_of = [], ('', ''), '', {}, {}
    lines = path.read_text(encoding='utf-8', errors='replace').split('\n')
    for line in lines:
        found = WORKSPACE.match(line)
        if found:
            for tab_id in re.findall(r"'(\w+)'", found.group(3)):
                tabs_of[tab_id] = found.group(2)
                all_of.setdefault(tab_id, []).append(found.group(2))   # a tab can sit in several workspaces (Model is in Design and in Fabricate)
    for line in lines:
        if (found := TAB.match(line)) and 'panels' in line:
            tab, panel = (found.group(1), found.group(2)), ''
            continue
        if (found := PANEL.match(line)):
            panel = found.group(1)
            for extra in MORE.findall(line):   # classes that keep a shortcut but have no button
                for entry in re.findall(r"\{[^}]*\}", extra):
                    if FIELD('class', entry):
                        rows.append({'tab_id': tab[0], 'tab': tab[1], 'panel': panel, 'label': FIELD('class', entry).rsplit('.', 1)[-1], 'class': FIELD('class', entry),
                                     'action': '', 'key': FIELD('key', entry), 'tip': '', 'button': False})
            continue
        found = COMMAND.match(line)
        if found and tab[0]:
            rest = found.group('rest')
            rows.append({'tab_id': tab[0], 'tab': tab[1], 'panel': panel, 'label': found.group(1), 'class': FIELD('class', rest), 'action': FIELD('action', rest),
                         'key': FIELD('key', rest), 'tip': FIELD('tip', rest), 'button': True})
    for row in rows:
        row['workspace'] = tabs_of.get(row['tab_id'], '')
        row['workspaces'] = all_of.get(row['tab_id'], [])
    return rows
