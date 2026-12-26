"""Rejection lessons: why a person turned a proposal down, kept for the next one.

A person rejects "make the tube thinner to save mass"; without a record the agent proposes it again next week. `<project>/harness/lessons.json`
holds what a person chose to remember:

    {"lessons": [{"id": "L1", "pattern": "Do not thin the tube to save mass", "reason": "it buckles in the 2 m span",
                  "symbols": ["algorithm.tube.wall"], "by": "A. Person", "run": "r2026...", "at": "..."}]}

`symbols` are what the rejected run changed (taken from its diff, so a person writes a sentence and not a path). Lessons persuade, they do not
enforce: the agent reads them (project.rules and its opening message), and a new proposal that touches the same symbols carries a warning with the
reason. Anything that must hold stays in protected.json. The agent can read this file and no tool it can call writes it.
"""
from __future__ import annotations

import json
import os
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path

from mtstudio.harness import brief as briefs

FILE = ('harness', 'lessons.json')
_LOCK = threading.Lock()
LIMIT = 200
SYMBOLS = 12


def _touched(diff) -> list[str]:
    """Every symbol a diff adds, removes or changes, and every binding slot it moves."""
    if not isinstance(diff, dict):
        return []
    found = [row['symbol'] for key in ('added', 'removed', 'changed') for row in diff.get(key) or [] if row.get('symbol')]
    found += [row['slot'] for row in diff.get('bindings') or [] if row.get('slot')]
    return list(dict.fromkeys(found))


def _same(a: str, b: str) -> bool:
    """One symbol is the other, or a part of it (a module and one of its inputs)."""
    return a == b or a.startswith(b + '.') or b.startswith(a + '.')


def clean(rows) -> list[dict]:
    if not isinstance(rows, list):
        raise ValueError('lessons must be a list.')
    out = []
    for index, row in enumerate(rows[:LIMIT], 1):
        if not isinstance(row, dict) or not isinstance(row.get('pattern'), str) or not row['pattern'].strip():
            raise ValueError(f'Lesson {index} needs a pattern: a sentence saying what not to propose.')
        symbols = row.get('symbols') or []
        if not isinstance(symbols, list) or not all(isinstance(item, str) for item in symbols):
            raise ValueError(f'Lesson {index}: symbols is a list of names.')
        out.append({'id': str(row.get('id') or f'L{index}')[:20], 'pattern': row['pattern'].strip()[:300], 'reason': str(row.get('reason') or '').strip()[:500],
                    'symbols': [item[:200] for item in symbols[:SYMBOLS]], 'by': str(row.get('by') or '')[:80], 'run': str(row.get('run') or '')[:60], 'at': str(row.get('at') or '')[:30]})
    return out


def read(root, project) -> list[dict]:
    """The project's lessons, oldest first; none when it has none. A damaged file refuses rather than quietly forgetting them."""
    try:
        file = briefs.project_folder(Path(root), project).joinpath(*FILE)
    except ValueError:
        return []
    if not file.is_file():
        return []
    try:
        return clean(json.loads(file.read_text(encoding='utf-8')).get('lessons', []))
    except (OSError, ValueError, AttributeError) as error:
        raise ValueError(f'The lessons file is damaged ({error}).') from error


def write(root, project, rows) -> list[dict]:
    """Save the lessons, validated, replaced whole, atomically. Only a person's route calls this."""
    cleaned = clean(rows)
    file = briefs.project_folder(Path(root), project).joinpath(*FILE)
    file.parent.mkdir(parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(dir=file.parent, prefix='.lessons-', suffix='.tmp')
    try:
        with os.fdopen(handle, 'w', encoding='utf-8', newline='\n') as stream:
            json.dump({'lessons': cleaned}, stream, indent=2)
        os.replace(name, file)
    finally:
        if os.path.exists(name):
            os.unlink(name)
    return cleaned


def add(root, project, pattern: str, reason: str, by: str, run: dict) -> list[dict]:
    """Remember a rejection. The symbols are the ones the rejected run changed."""
    if not str(pattern or '').strip():
        raise ValueError('Say in a sentence what the agent should not propose again.')
    with _LOCK:   # two rejections at once: read, add and write as one step, so neither lesson is lost (HB-027)
        return _add(root, project, pattern, reason, by, run)


def _add(root, project, pattern: str, reason: str, by: str, run: dict) -> list[dict]:
    rows = read(root, project)
    if len(rows) >= LIMIT:
        raise ValueError(f'A project keeps at most {LIMIT} lessons: remove some first.')
    number = max((int(row['id'][1:]) for row in rows if row['id'][1:].isdigit()), default=0) + 1
    rows.append({'id': f'L{number}', 'pattern': pattern, 'reason': reason or '', 'symbols': _touched(run.get('diff'))[:SYMBOLS], 'by': by, 'run': run.get('id', ''),
                 'at': datetime.now(timezone.utc).isoformat(timespec='seconds')})
    return write(root, project, rows)


def remove(root, project, lesson_id: str) -> list[dict]:
    with _LOCK:
        return _remove(root, project, lesson_id)


def _remove(root, project, lesson_id: str) -> list[dict]:
    rows = read(root, project)
    kept = [row for row in rows if row['id'] != lesson_id]
    if len(kept) == len(rows):
        raise ValueError(f'There is no lesson {lesson_id!r}.')
    return write(root, project, kept)


def matching(rows: list[dict], diff) -> list[dict]:
    """The lessons a diff runs into: those whose symbols it touches."""
    touched = _touched(diff)
    return [row for row in rows if any(_same(symbol, item) for symbol in row['symbols'] for item in touched)]


def message(rows: list[dict]) -> str:
    return 'A person rejected something like this before: ' + ' '.join(f'"{row["pattern"]}"' + (f' because {row["reason"]}' if row['reason'] else '') + f' ({row["id"]}).' for row in rows[:3])


def prompt(rows: list[dict]) -> str:
    """What the agent is told at the start: earlier rejections, newest first, so it does not propose them again without a new reason."""
    if not rows:
        return ''
    lines = [f'- {row["pattern"]}' + (f' (reason: {row["reason"]})' if row['reason'] else '') for row in reversed(rows[-8:])]
    return '\n\nA person rejected these earlier proposals in this project. Do not propose them again unless the task gives a new reason:\n' + '\n'.join(lines)
