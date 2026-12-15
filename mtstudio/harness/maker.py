"""What New skill and New plugin have in common (2026-12-14): the questions asked before a draft, and the drafts kept for a person.

`questions` is one short model call. Most descriptions need none; when something only the person knows would change the result, it gives at
most MAX_QUESTIONS, and the person may leave any of them unanswered.

A draft, from the form or from an agent (skill.draft, plugin.draft), is kept in `output/maker/drafts/<id>.json` beside the library: outside
every project and plugin folder, so no agent reads it as a skill and nothing loads it as a plugin. It is there until a person saves or drops
it on Agentic > Skills or > Plugins. Nothing here writes a skill or a plugin: skill_from_runs.save and plugin_from_words.save do, and only the
Studio window calls those.
"""
from __future__ import annotations

import json
import re
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

KINDS = ('skill', 'plugin')
MAX_QUESTIONS, MAX_DRAFTS, MAX_DRAFT = 3, 40, 400_000
MAX_AGENT = 10          # drafts agents may have waiting at once, so a loop cannot fill the page
_ID = re.compile(r'^[a-z]+-[0-9a-f]{12}$')
_LOCK = threading.RLock()


class Stopped(Exception):
    """The person pressed Stop while a model was answering."""


QUESTIONS_SCHEMA = {'type': 'object', 'required': ['questions'], 'properties': {'questions': {'type': 'array', 'items': {
    'type': 'object', 'required': ['question', 'why'], 'properties': {'question': {'type': 'string'}, 'why': {'type': 'string'}, 'options': {'type': 'array', 'items': {'type': 'string'}}}}}}}
_ASK = {'skill': """A person wants a skill for the design agents of LOOM, a CAD program. A skill teaches a METHOD: the steps an expert takes, in
order, the decisions on the way, and the mistakes to avoid. Before it is written, decide whether something essential is missing.
Essential: without it the skill would teach something wrong or nothing at all, and only this person knows it. Such as: what the job is when they
named only a tool; how their team does it when they only gave a topic; what must never happen. Not essential: names, format, which tool or
check to use, sizes a task will give.""",
        'plugin': """A person wants a plugin for LOOM, a CAD program. A plugin adds ribbon buttons, commands made of the program's own editing steps, new
part classes, Chat commands and standing notes for agents. It runs no code. Before it is written, decide whether something essential is missing.
Essential: without it the plugin would do the wrong thing, and only this person knows it. Such as: what a button should make when they named only
a topic, or which sizes should be asked each time when that changes the plugin. Not essential: names, icons, defaults you can choose."""}


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def read_object(text: str, key: str) -> dict:
    """The JSON object holding `key` in a model's answer, with or without a fence or words around it."""
    decoder = json.JSONDecoder(strict=False)
    for found in re.finditer(r'\{', text or ''):
        try:
            value, _ = decoder.raw_decode(text[found.start():])
        except ValueError:
            continue
        if isinstance(value, dict) and key in value:
            return value
    raise ValueError(f'The answer is not one JSON object with {key!r}.')


def _line(value, size: int) -> str:
    return ' '.join(str(value or '').split())[:size]


def questions(kind: str, words: str, ask, stop) -> list[dict]:
    """What to ask before drafting: [{question, why, options}]. An answer that cannot be read means no questions: the draft says what it assumed."""
    text = (f'{_ASK[kind]}\n\nMost descriptions need no question: then answer {{"questions": []}}. Otherwise ask at most {MAX_QUESTIONS}, the one that matters most first, each '
            'short, in plain words, about one thing. `why`: what it changes, in a few words. `options`: two to four likely answers when there are some.\n'
            f'Answer with one JSON object and nothing else.\n\nWhat the person said:\n<<<\n{words}\n>>>')
    said = ask([{'role': 'user', 'content': text}], stop, schema=QUESTIONS_SCHEMA)   # a model that cannot be reached is said at once
    try:
        rows = read_object(said, 'questions')['questions']
    except ValueError:
        return []
    found = []
    for row in rows if isinstance(rows, list) else []:
        row = {'question': row} if isinstance(row, str) else row
        if isinstance(row, dict) and _line(row.get('question'), 300):
            options = row.get('options') if isinstance(row.get('options'), list) else []
            found.append({'question': _line(row['question'], 300), 'why': _line(row.get('why'), 200), 'options': [_line(item, 120) for item in options if _line(item, 120)][:4]})
    return found[:MAX_QUESTIONS]


def with_answers(words: str, answers) -> str:
    """The description with the person's answers under it; a question left open is for the draft to decide and to say so."""
    rows = [row for row in (answers if isinstance(answers, list) else []) if isinstance(row, dict) and _line(row.get('question'), 300)][:MAX_QUESTIONS]
    if not rows:
        return words
    said = [f'- {_line(row["question"], 300)}\n  {str(row.get("answer") or "").strip()[:1000] or "(not answered: choose what is usual and list it in `assumed`)"}' for row in rows]
    return words + '\n\nAsked and answered:\n' + '\n'.join(said)


# ---- the drafts a person has not saved yet -----------------------------------------------------------------------------------------

def _folder(root) -> Path:
    return Path(root).resolve().parent / 'output' / 'maker' / 'drafts'


def _file(root, draft_id: str) -> Path:
    if not _ID.match(str(draft_id or '')):
        raise ValueError('That is not a draft.')
    return _folder(root) / f'{draft_id}.json'


def keep(root, kind: str, draft: dict, *, project: str = '', by: str = 'you', words: str = '') -> str:
    """Keep a draft for a person; returns its id. An agent's later draft of the same thing takes the place of its earlier one."""
    if kind not in KINDS:
        raise ValueError(f'A draft is a {" or a ".join(KINDS)}.')
    with _LOCK:
        rows = listing(root)
        same = next((row for row in rows if by != 'you' and (row['kind'], row['project'], row['name'], row['by']) == (kind, project, draft['name'], by)), None)
        if same is None and by != 'you' and sum(row['by'] != 'you' for row in rows) >= MAX_AGENT:
            raise ValueError(f'{MAX_AGENT} drafts by agents are waiting already: a person saves or drops them on Agentic > Skills and Plugins first.')
        draft_id = same['id'] if same else f'{kind}-{uuid.uuid4().hex[:12]}'
        text = json.dumps({**draft, 'id': draft_id, 'kind': kind, 'project': project, 'by': by, 'words': words, 'created': now()}, indent=1, ensure_ascii=False)
        if len(text) > MAX_DRAFT:
            raise ValueError('The draft is too large to keep.')
        _folder(root).mkdir(parents=True, exist_ok=True)
        _file(root, draft_id).write_text(text, encoding='utf-8')
        for row in [row for row in rows if row['id'] != draft_id][MAX_DRAFTS - 1:]:   # the oldest go
            drop(root, row['id'])
    return draft_id


def read(root, draft_id: str) -> dict:
    try:
        return json.loads(_file(root, draft_id).read_text(encoding='utf-8'))
    except OSError:
        raise ValueError('That draft is gone: it was saved or dropped.') from None


def update(root, draft_id: str, *, name=None, files=None, problems=None) -> dict:
    """The draft with the person's own changes, kept for later. It stays a draft: nothing is checked or used here."""
    if not isinstance(files, dict) or not files or not all(isinstance(key, str) and isinstance(text, str) for key, text in files.items()):
        raise ValueError('The files of the draft are missing.')
    with _LOCK:
        row = read(root, draft_id)
        row.update({'files': files, **({'name': _line(name, 80)} if name else {}), **({'problems': [str(item) for item in problems][:40]} if isinstance(problems, list) else {})})
        text = json.dumps(row, indent=1, ensure_ascii=False)
        if len(text) > MAX_DRAFT:
            raise ValueError('The draft is too large to keep.')
        _file(root, draft_id).write_text(text, encoding='utf-8')
    return {'id': draft_id, 'name': row['name']}


def drop(root, draft_id: str) -> None:
    _file(root, draft_id).unlink(missing_ok=True)


def listing(root, kind: str = '', project: str | None = None) -> list[dict]:
    """The drafts waiting, newest first: {id, kind, project, name, by, created, about, problems (how many)}."""
    rows = []
    for file in _folder(root).glob('*.json') if _folder(root).is_dir() else []:
        try:
            row = json.loads(file.read_text(encoding='utf-8'))
            rows.append({'id': file.stem, **{key: str(row.get(key) or '') for key in ('kind', 'project', 'name', 'by', 'created')}, 'about': _line(row.get('about'), 240), 'problems': len(row.get('problems') or [])})
        except (OSError, ValueError, AttributeError):
            continue
    return sorted([row for row in rows if (not kind or row['kind'] == kind) and (project is None or row['project'] == project)], key=lambda row: row['created'], reverse=True)


# ---- the job a form waits for -------------------------------------------------------------------------------------------------------

def job_status(kind: str, job_id: str, manager=None, stop: bool = False) -> dict:
    """How far it is; when it is done: the draft, or the questions to answer first, or what a trial answered."""
    from mtstudio.harness.jobs import MANAGER
    manager = manager or MANAGER
    try:
        job = manager.get(str(job_id or ''))
    except (KeyError, ValueError):
        job = None
    if job is None or job.kind != f'{kind}-draft':
        raise ValueError('That draft is gone: the Studio was restarted. Write it again.')
    if stop:
        manager.cancel(job.id)
    row = job.describe()
    row['error'] = re.sub(r'^\w+(Error|Exception): ', '', row['error'])
    made = (job.result if row['status'] == 'done' else None) or {}
    return {**{key: row[key] for key in ('id', 'status', 'message', 'error', 'seconds')}, 'questions': made.get('questions') or [], 'draft': made if 'files' in made else None, 'answer': made.get('answer') or ''}
