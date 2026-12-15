"""Facts an assistant suggests remembering, kept apart until a person accepts them (Qwen Code gap 5, docs/agentic/QWEN_CODE_GAPS_2026-12-09.md).

When a design-agent run ends with a proposal, and when a person applies a Chat change, the harness reads the run and picks at most
MAX_PER_RUN candidate facts from what it holds, with no model call: a material chosen, a parameter or size the change set, the answers the
person gave to the Chat's questions, a requirement that now passes. They are written to `<project>/harness/proposed_facts.json` with the
run (and Chat thread) they came from.

A suggested fact is never put in a model's instructions: the Chat reads only its own remembered facts (chat/memory.py notes_prompt) and
the project block reads only the Brief, the rules and PROJECT.md (project_memory.py). A person accepts one into the remembered facts or
dismisses it on the Project memory page (/api/harness/facts/accept and /dismiss, only from the Studio window); a dismissed fact is not
suggested again. Candidates that match a remembered, waiting or dismissed fact are dropped.

The same file keeps a short log of what a person removed from the remembered facts (Forget, Merge on the Project memory page, or "forget
that ..." in the Chat): the Chat's notes hold only what is remembered now, so this is where a removed fact can still be read.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path

from mtstudio.harness import brief as briefs

FILE_PATH = ('harness', 'proposed_facts.json')
MAX_PER_RUN = 3
MAX_PENDING = 30
MAX_DISMISSED = 200
MAX_LOG = 100
MAX_FACT = 300   # as chat/memory.py MAX_FACT
_LOCK = threading.RLock()
_ANSWER = re.compile(r'^\s*-\s*(?P<question>[^\n]+?)\s*(?:→|->)\s*(?P<answer>[^\n]+?)\s*$', re.M)
_VALUE = re.compile(r'^-?\d+(?:\.\d+)?\s*(?:mm|cm|m|in|deg|°|kg|g|N|MPa|GPa|%)?$')
_WORDS = re.compile(r'[^0-9a-z]+')


def key(text) -> str:
    """The form two facts are compared in: lower case, punctuation and spacing ignored."""
    return _WORDS.sub(' ', str(text or '').lower()).strip()


def _clean(text) -> str:
    return ' '.join(str(text or '').split())[:MAX_FACT]


def _model(run: dict) -> str:
    name = str(run.get('source_path') or '').rsplit('/', 1)[-1]
    return name[:-3] if name.endswith('.mt') else name


def _short(symbol: str) -> str:
    """'algorithm.frame.material' -> 'frame material'; 'configuration.width' -> 'width'."""
    parts = [part for part in str(symbol or '').split('.') if part]
    if parts and parts[0] in ('steps', 'algorithm', 'parameters', 'configuration', 'inputs', 'outputs'):
        parts = parts[1:]
    return ' '.join(parts)


def _value(text) -> str:
    return _clean(str(text or '').strip().strip('"'))


def candidates(run: dict, known=()) -> list[str]:
    """Up to MAX_PER_RUN facts a run supports, most telling first, none matching `known` (texts already remembered, waiting or dismissed).
    Read from the run file only: its diff, its Chat questions answered, its verdicts. No model is asked."""
    model = _model(run)
    where = f' in {model}' if model else ''
    found: list[tuple[str, str]] = []   # (topic, text): one fact per topic, so a value is not suggested twice
    diff = run.get('diff') or {}
    bindings = [row for row in diff.get('bindings') or [] if isinstance(row, dict) and row.get('after')]
    # a material chosen: a binding or parameter whose name says material
    for row in bindings:
        if 'material' in str(row.get('slot') or '').lower():
            found.append((row['slot'], f'{_short(row["slot"]).capitalize()}{where} is {_value(row["after"])}'))
    for row in diff.get('parameters_changed') or []:
        if isinstance(row, dict) and row.get('value'):
            found.append((row.get('symbol'), f'{_short(row.get("symbol"))}{where} is {_value(row["value"])}'))
    # the answers the person gave to the Chat's questions ("My answers: - Which edges ...? → All edges")
    task = str(run.get('task') or '')
    if 'my answers' in task.lower():
        for match in _ANSWER.finditer(task.replace(' - ', '\n- ')):
            question = match.group('question').rstrip(' ?')
            found.append(('answer:' + key(question), f'{question}{where}: {match.group("answer")}'))
    # a size the change set: a binding to a plain value with a unit
    for row in bindings:
        if 'material' not in str(row.get('slot') or '').lower() and _VALUE.match(_value(row['after'])):
            found.append((row['slot'], f'{_short(row["slot"])}{where} is {_value(row["after"])}'))
    # a requirement that now passes
    improved = ' '.join(row.get('message') or '' for row in run.get('guards') or [] if isinstance(row, dict) and row.get('code') == 'improved')
    for row in (run.get('after') or {}).get('verdicts') or []:
        if row.get('verdict') == 'pass' and row.get('id') and re.search(rf'\b{re.escape(row["id"])}\b', improved):
            value = row.get('value')
            now = f' at {value:.4g} {row.get("unit") or ""}'.rstrip() if isinstance(value, (int, float)) and not isinstance(value, bool) else ''
            found.append(('req:' + row['id'], f'{row["id"]} ({row.get("title") or "requirement"}) passes{where}{now} after this change'))
    seen = {key(text) for text in known}
    topics, out = set(), []
    for topic, text in found:
        text = _clean(text)
        if not text or topic in topics or key(text) in seen:
            continue
        topics.add(topic)
        seen.add(key(text))
        out.append(text)
        if len(out) == MAX_PER_RUN:
            break
    return out


def path_of(root, project) -> Path:
    folder = briefs.project_folder(Path(root), project)   # a User Library project, or refused
    return folder.joinpath(*FILE_PATH)


def _read(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        data = {}
    pending = [row for row in data.get('pending') or [] if isinstance(row, dict) and row.get('id') and row.get('text')]
    dismissed = [str(text) for text in data.get('dismissed') or [] if text]
    log = [row for row in data.get('log') or [] if isinstance(row, dict) and row.get('kind')]
    return {'pending': pending, 'dismissed': dismissed, 'log': log}


def _write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(dir=path.parent, prefix='.facts-', suffix='.tmp')
    try:
        with os.fdopen(handle, 'w', encoding='utf-8', newline='\n') as stream:
            json.dump(data, stream, indent=1, ensure_ascii=False)
        os.replace(name, path)
    except BaseException:
        try:
            os.unlink(name)
        except OSError:
            pass
        raise


def propose_from_run(root, run: dict, known=()) -> list[dict]:
    """Keep the run's candidate facts as suggestions (never in a prompt until accepted). `known`: the remembered facts, or a function giving
    them. Returns the ones added; a failure here never costs the run, so it returns [] instead of raising."""
    try:
        known = known() if callable(known) else known
        project = run.get('project') or ''
        path = path_of(root, project)
        with _LOCK:
            data = _read(path)
            texts = candidates(run, [*known, *(row['text'] for row in data['pending']), *data['dismissed']])
            stamp = datetime.now(timezone.utc).isoformat(timespec='seconds')
            source = {'run': str(run.get('id') or ''), 'kind': 'chat' if run.get('kind') in ('chat', 'step-build') else 'agent',
                      'thread': str(run.get('thread') or ''), 'task': _clean(run.get('task'))[:160], 'source_path': str(run.get('source_path') or '')}
            added = [{'id': secrets.token_hex(4), 'text': text, 'source': source, 'at': stamp} for text in texts]
            if added:
                data['pending'] = (data['pending'] + added)[-MAX_PENDING:]
                _write(path, data)
            return added
    except Exception:   # noqa: BLE001
        return []


def pending(root, project: str, known=()) -> list[dict]:
    """The suggestions waiting for a person, newest first; one that is already remembered (added by hand meanwhile) is left out."""
    seen = {key(text) for text in known}
    with _LOCK:
        rows = _read(path_of(root, project))['pending']
    return [row for row in reversed(rows) if key(row['text']) not in seen]


def take(root, project: str, fact_id: str, *, dismiss: bool = False) -> dict:
    """Remove one suggestion and return it; a dismissed one is remembered as dismissed so it is not suggested again."""
    path = path_of(root, project)
    with _LOCK:
        data = _read(path)
        found = next((row for row in data['pending'] if row['id'] == fact_id), None)
        if found is None:
            raise ValueError('That suggested fact is no longer waiting.')
        data['pending'] = [row for row in data['pending'] if row['id'] != fact_id]
        if dismiss:
            data['dismissed'] = (data['dismissed'] + [found['text']])[-MAX_DISMISSED:]
        _write(path, data)
        return found


def record(root, project: str, kind: str, removed, kept=None, how: str = '') -> dict:
    """Note in the log that a person removed remembered facts: kind 'forget' or 'merge', the texts removed, the one kept (merge), and how
    (the page's button or the Chat). A failure to write the log never undoes the removal, so it returns {} instead of raising."""
    entry = {'kind': kind, 'removed': [_clean(text) for text in removed], 'how': how,
             'at': datetime.now(timezone.utc).isoformat(timespec='seconds')}
    if kept:
        entry['kept'] = _clean(kept)
    try:
        path = path_of(root, project)
        with _LOCK:
            data = _read(path)
            data['log'] = (data['log'] + [entry])[-MAX_LOG:]
            _write(path, data)
        return entry
    except Exception:   # noqa: BLE001
        return {}


def log(root, project: str) -> list[dict]:
    """What a person removed from the remembered facts, newest first."""
    with _LOCK:
        return list(reversed(_read(path_of(root, project))['log']))
