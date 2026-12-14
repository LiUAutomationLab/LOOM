"""Read the feature registry (docs/feature_registry/features.json, written by tools/build_feature_registry.py): one record for everything a person can use in MT Studio.

    search('zoom to selection')           the records that match, best first, any kind
    search('angle', kinds=('behaviour',)) only the behaviours
    search('rapid sketch', kinds=('gap', 'todo')) what is still open about it (the plans are left out unless asked for)
    get('ribbon:model:create:extrude')    one record, with what it is related to
    where(id)                             the readable place of a record: 'Design > Solid > Create > Extrude (key E)'

The bot, the agent tools and the docs all read this, so a feature is described once. The file is generated, so a record never says what the app does not.

Never stale (2026-11-24): the committed file is a snapshot. When one of its sources (the ribbon, the settings, the command layer, the agent tools, the
library's classes, the survey and gap lists, the builder itself) is newer, refresh_if_stale() rebuilds it into output/feature_registry.json (the
server does it in the background at start) and load() reads whichever copy is newest. Nobody has to remember to rebuild it, and sessions working
side by side do not fight over the committed file.
"""
from __future__ import annotations

import importlib.util
import json
import threading
from functools import lru_cache
from pathlib import Path

from mtstudio.harness import search as text_search

PLANS = ('gap', 'todo', 'parity')          # shown only when asked for: what is open, and the SolidCraft comparison
REPO = Path(__file__).resolve().parents[2]
PATH = REPO / 'docs' / 'feature_registry' / 'features.json'
CACHE = REPO / 'output' / 'feature_registry.json'
SOURCES = ('ui/src/commandMap.js', 'ui/src/settings.js', 'mtstudio/studio/studio_help_content_behaviours.py', 'mtstudio/studio/studio_commands.py',
           'docs/sketching/BEHAVIOUR_SURVEY.md', 'docs/FEATURE_IMPROVEMENT_LIST.md', 'tools/build_feature_registry.py', 'tools/feature_gaps/ribbon_verdicts.txt',
           'tools/feature_gaps/solidcraft_all_commands.py', 'tools/feature_gaps/build_ribbon_crosscheck.py')
SOURCE_TREES = (('mtstudio/harness', '*_tools.py'), ('model_library/Standard Library', '*.mt'))
_refreshing = threading.Lock()


def _mtime(path: Path) -> float:
    try:
        return path.stat().st_mtime
    except OSError:
        return 0.0


def newest_source() -> float:
    """When the newest of the registry's sources changed (seconds since the epoch)."""
    newest = max((_mtime(REPO / rel) for rel in SOURCES), default=0.0)
    for folder, pattern in SOURCE_TREES:
        for path in (REPO / folder).rglob(pattern):
            newest = max(newest, _mtime(path))
    return newest


def current_file() -> Path:
    """The newest copy: the rebuilt one in output/ when it is newer than the committed snapshot."""
    return CACHE if _mtime(CACHE) > _mtime(PATH) else PATH


def stale() -> bool:
    return newest_source() > _mtime(current_file())


def refresh() -> dict:
    """Rebuild the registry from its sources into output/feature_registry.json and read it again. One rebuild at a time."""
    with _refreshing:
        spec = importlib.util.spec_from_file_location('build_feature_registry', REPO / 'tools' / 'build_feature_registry.py')
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        registry = builder.build()
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        temporary = CACHE.with_suffix('.tmp')
        temporary.write_text(builder.text(registry), encoding='utf-8')
        temporary.replace(CACHE)
    return reload()


def refresh_if_stale(background: bool = True) -> bool:
    """Rebuild when a source is newer than the registry; in a thread when `background` (the server's start). True when a rebuild started."""
    if not stale() or _refreshing.locked():
        return False
    if background:
        threading.Thread(target=_quiet_refresh, name='feature-registry', daemon=True).start()
    else:
        refresh()
    return True


def _quiet_refresh() -> None:
    try:
        refresh()
    except Exception as error:      # the snapshot still answers; say why the rebuild did not happen
        print('feature registry not rebuilt:', error)


@lru_cache(maxsize=1)
def load() -> dict:
    """The registry (the newest copy), or an empty one (with a note) when it has not been built."""
    try:
        data = json.loads(current_file().read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {'features': [], 'relations': [], 'counts': {}, 'note': 'Run python tools/build_feature_registry.py'}
    data['_by_id'] = {row['id']: row for row in data['features']}
    return data


def reload() -> dict:
    load.cache_clear()
    return load()


def get(identifier: str) -> dict | None:
    data = load()
    row = data.get('_by_id', {}).get(identifier)
    if row is None:
        return None
    related = [{'kind': rel['kind'], 'id': rel['to'] if rel['from'] == identifier else rel['from'], 'direction': 'to' if rel['from'] == identifier else 'from'}
               for rel in data['relations'] if identifier in (rel['from'], rel['to'])]
    return {**row, 'related': related}


def where(row: dict) -> str:
    """'Design > Solid > Create / Extrude > Extrude (key E)': where a person finds it."""
    kind = row['kind']
    if kind == 'ribbon':
        place = ' > '.join(part for part in (row['workspace'], row['tab'], row['block'], row['name']) if part)
        return place + (f" (key {row['keys']})" if row['keys'] else '')
    if kind == 'setting':
        return 'Preferences > ' + ' > '.join(part for part in (row['tab'], row['block'], row['name']) if part)
    if kind == 'behaviour':
        return 'In the app' + (f" (keys {row['keys']})" if row['keys'] else '')
    if kind == 'class':
        reached = (row.get('detail') or {}).get('reached_by') or []
        return (f"{reached[0]} (library class {row['name']})" if reached else f"Library class {row['name']} (All modules, the Code view or the command search, Ctrl+K)")
    if kind == 'model':
        return f"Model {row['name']} in the {row['source'].split('/')[0]} ({row['source']})"
    if kind == 'parity':
        return (row.get('detail') or {}).get('mt_where') or 'Not in MT Studio yet'
    if kind == 'command':
        return f"Command {row['name']} (the command layer: the app and the agents)"
    if kind == 'tool':
        return f"Agent tool {row['name']}"
    return row['source']


def search(query: str, kinds: tuple | None = None, limit: int = 8, coverage: float = 0.5) -> list[dict]:
    """The records that match the question, best first. Words are split and matched as in the harness search (camelCase split, a few synonyms)."""
    rows = [row for row in load()['features'] if (row['kind'] in kinds if kinds else row['kind'] not in PLANS)]      # the plans (gaps, to-dos) only when asked for
    documents = [(index, [(row['name'], 4.0), (row['keys'], 3.0), (row['tab'] + ' ' + row['block'], 1.0), (row['summary'], 1.5)]) for index, row in enumerate(rows)]
    found = []
    for index, score in text_search.rank(query, documents, limit=limit, coverage=coverage):
        row = rows[index]
        found.append({'id': row['id'], 'kind': row['kind'], 'name': row['name'], 'where': where(row), 'keys': row['keys'], 'status': row['status'], 'summary': row['summary'][:300], 'score': round(score, 2)})
    return found
