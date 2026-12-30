"""The brief: what a project must achieve, written so that a check can pass or fail it.

A brief is one JSON file, `<project>/harness/brief.json`, so it is versioned with the project by the Versions tab, can be diffed,
and can be read by agents and by people. It holds a purpose in plain words, the requirements, the assumptions made, and the
questions still open.

A requirement has a quantity, an operator, a limit with its unit, a priority, a source (who or what it comes from) and, when it
can be measured, a `check`: the evaluator that measures it. Requirements start as `proposed` when an agent drafts them; only a
person moves one to `agreed` or `waived`, and a waiver needs a reason. Verdicts on a requirement nobody has agreed are marked so.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from mtstudio.harness import units

SCHEMA = 1
OPERATORS = {
    '<=': 'at most', '>=': 'at least', '<': 'less than', '>': 'more than', '==': 'equal to, within the tolerance',
    'between': 'between the limit and the upper limit', 'is_true': 'true', 'is_false': 'false',
}
NUMERIC = {'<=', '>=', '<', '>', '==', 'between'}
PRIORITIES = ('must', 'should', 'nice')
STATUSES = ('proposed', 'agreed', 'waived')
SOURCE_KINDS = ('person', 'customer', 'standard', 'regulation', 'agent', 'other')
NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9._ -]{0,60}')
IDENTIFIER = re.compile(r'[A-Za-z][A-Za-z0-9_]{0,23}')
BRIEF_PATH = ('harness', 'brief.json')
TEXT_LIMIT = 2000


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def empty() -> dict:
    return {'schema': SCHEMA, 'title': '', 'purpose': '', 'requirements': [], 'assumptions': [], 'questions': [], 'updated': now()}


def project_folder(root: Path, project) -> Path:
    """The folder of an existing User Library project; anything else is refused."""
    if not isinstance(project, str) or not NAME.fullmatch(project):
        raise ValueError('Choose a project from the User Library.')
    folder = Path(root).resolve() / 'User Library' / project
    if not folder.is_dir() or folder.resolve().name != project:   # on Windows `demo` and `Demo.` reach the folder `Demo`: one project has one name
        raise ValueError('Choose a project from the User Library.')
    return folder.resolve()


def _text(value, field, *, limit=TEXT_LIMIT, required=False) -> str:
    text = '' if value is None else str(value).strip()
    if required and not text:
        raise ValueError(f'{field} is needed.')
    if len(text) > limit:
        raise ValueError(f'{field} is longer than {limit} characters.')
    return text


def _number(value, field):
    if isinstance(value, bool) or value is None or value == '':
        raise ValueError(f'{field} must be a number.')
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f'{field} must be a number.') from None
    if number != number or number in (float('inf'), float('-inf')):
        raise ValueError(f'{field} must be a finite number.')
    return number


def clean_check(check) -> dict | None:
    """A check names the evaluator and the quantity it should read from it, with arguments for the evaluator."""
    if not check:
        return None
    if not isinstance(check, dict) or not isinstance(check.get('evaluator'), str) or not check['evaluator'].strip():
        raise ValueError('A check names an evaluator, for example geometry.mass.')
    arguments = check.get('args') or {}
    if not isinstance(arguments, dict):
        raise ValueError('The arguments of a check must be an object.')
    result = {'evaluator': check['evaluator'].strip()}
    if check.get('quantity'):
        result['quantity'] = _text(check['quantity'], 'The check quantity', limit=60)
    if arguments:
        result['args'] = json.loads(json.dumps(arguments))
    return result


def clean_source(source) -> dict:
    if source in (None, ''):
        return {'kind': 'person', 'reference': ''}
    if isinstance(source, str):
        return {'kind': 'other', 'reference': _text(source, 'The source', limit=300)}
    if not isinstance(source, dict):
        raise ValueError('A source is a kind and a reference.')
    kind = source.get('kind') or 'other'
    if kind not in SOURCE_KINDS:
        raise ValueError(f'A source kind is one of: {", ".join(SOURCE_KINDS)}.')
    return {'kind': kind, 'reference': _text(source.get('reference'), 'The source reference', limit=300)}


CONDITION_LIMIT = 8


def clean_conditions(rows, rid: str) -> list[dict]:
    """`applies_when`: the situations in which a requirement holds. A condition is a measured comparison (the way a requirement is: an evaluator, a quantity,
    an operator and a limit with its unit) or a sentence that only a person can say yes or no to."""
    if not isinstance(rows, list):
        raise ValueError(f'Requirement {rid}: applies_when is a list.')
    if len(rows) > CONDITION_LIMIT:
        raise ValueError(f'Requirement {rid}: at most {CONDITION_LIMIT} conditions.')
    out = []
    for number, row in enumerate(rows, 1):
        where = f'Requirement {rid} condition {number}'
        if not isinstance(row, dict):
            raise ValueError(f'{where}: a condition is an object with a text and, to measure it, an evaluator, a quantity, an operator and a limit.')
        text = _text(row.get('text'), f'{where} text', limit=200, required=True)
        if not row.get('evaluator'):
            out.append({'kind': 'person', 'text': text})   # a sentence: unknown until a person answers
            continue
        shape = clean_requirement({'id': 'C1', 'title': text, 'quantity': row.get('quantity') or '', 'op': row.get('op'), 'limit': row.get('limit'), 'limit_high': row.get('limit_high'),
                                   'tolerance': row.get('tolerance'), 'unit': row.get('unit'), 'check': {'evaluator': row['evaluator'], 'quantity': row.get('quantity'), 'args': row.get('args') or {}}})
        item = {'kind': 'check', 'text': text, 'evaluator': shape['check']['evaluator'], 'quantity': shape['check'].get('quantity') or shape['quantity'], 'op': shape['op']}
        item.update({key: shape[key] for key in ('unit', 'limit', 'limit_high', 'tolerance') if key in shape})
        if shape['check'].get('args'):
            item['args'] = shape['check']['args']
        out.append(item)
    return out


def clean_requirement(row, *, identifier=None) -> dict:
    """One requirement, checked and tidied; the error names the first thing that is wrong."""
    if not isinstance(row, dict):
        raise ValueError('A requirement is an object.')
    rid = identifier or row.get('id')
    if not isinstance(rid, str) or not IDENTIFIER.fullmatch(rid):
        raise ValueError('A requirement id is letters, digits and underscores, starting with a letter (for example R1).')
    operator = row.get('op')
    if operator not in OPERATORS:
        raise ValueError(f'Requirement {rid}: the operator is one of {", ".join(OPERATORS)}.')
    unit = units.normal(row.get('unit'))
    result = {
        'id': rid,
        'title': _text(row.get('title'), f'Requirement {rid} title', limit=120, required=True),
        'statement': _text(row.get('statement'), f'Requirement {rid} statement'),
        'quantity': _text(row.get('quantity'), f'Requirement {rid} quantity', limit=60, required=True),
        'op': operator,
        'priority': row.get('priority') or 'must',
        'source': clean_source(row.get('source')),
        'owner': _text(row.get('owner'), f'Requirement {rid} owner', limit=80),
        'status': row.get('status') or 'proposed',
        'check': clean_check(row.get('check')),
    }
    if result['priority'] not in PRIORITIES:
        raise ValueError(f'Requirement {rid}: the priority is one of {", ".join(PRIORITIES)}.')
    if result['status'] not in STATUSES:
        raise ValueError(f'Requirement {rid}: the status is one of {", ".join(STATUSES)}.')
    if operator in NUMERIC:
        if unit and not units.known(unit):
            raise ValueError(f'Requirement {rid}: unknown unit {row.get("unit")!r}.')
        result['unit'] = unit
        result['limit'] = _number(row.get('limit'), f'Requirement {rid} limit')
        if operator == 'between':
            result['limit_high'] = _number(row.get('limit_high'), f'Requirement {rid} upper limit')
            if result['limit_high'] < result['limit']:
                raise ValueError(f'Requirement {rid}: the upper limit is below the lower limit.')
        if operator == '==':
            result['tolerance'] = abs(_number(row.get('tolerance', 0), f'Requirement {rid} tolerance'))
    if row.get('hidden'):   # an answer key (a test's volume): measured at the hand-in and shown to the person, never shown to an agent (2026-12-10)
        result['hidden'] = True
    if row.get('applies_when'):   # only when there is one, so a brief without conditions keeps its fingerprint
        result['applies_when'] = clean_conditions(row['applies_when'], rid)
    if result['status'] == 'waived':
        waiver = row.get('waiver') if isinstance(row.get('waiver'), dict) else {}
        result['waiver'] = {'reason': _text(waiver.get('reason'), f'Requirement {rid} waiver reason', limit=500, required=True),
                            'by': _text(waiver.get('by'), f'Requirement {rid} waiver by', limit=80, required=True), 'date': waiver.get('date') or now()}
    return result


def for_agent(brief: dict) -> dict:
    """The brief as an agent may see it: without its hidden requirements (an answer key such as a practice problem's volume). The hand-in
    still measures them; the person sees their verdicts."""
    if not any(item.get('hidden') for item in brief.get('requirements', [])):
        return brief
    return {**brief, 'requirements': [item for item in brief['requirements'] if not item.get('hidden')]}


def hidden_ids(brief: dict) -> set[str]:
    return {item['id'] for item in brief.get('requirements', []) if item.get('hidden')}


def _notes(rows, kind) -> list[dict]:
    if not isinstance(rows, list):
        raise ValueError(f'The {kind} are a list.')
    seen, result = set(), []
    for index, row in enumerate(rows, 1):
        row = {'text': row} if isinstance(row, str) else row
        if not isinstance(row, dict):
            raise ValueError(f'Each of the {kind} is text.')
        rid = row.get('id') or f'{kind[0].upper()}{index}'
        if not IDENTIFIER.fullmatch(str(rid)) or rid in seen:
            raise ValueError(f'The {kind} need unique ids.')
        seen.add(rid)
        item = {'id': rid, 'text': _text(row.get('text'), f'Each of the {kind}', required=True)}
        if kind == 'assumptions':
            item['source'] = clean_source(row.get('source'))
        result.append(item)
    return result


def clean(brief) -> dict:
    """The whole brief, checked: unique requirement ids, every field valid, unknown fields dropped."""
    if not isinstance(brief, dict):
        raise ValueError('A brief is an object.')
    rows, seen = brief.get('requirements') or [], set()
    if not isinstance(rows, list):
        raise ValueError('The requirements are a list.')
    requirements = []
    for row in rows:
        item = clean_requirement(row)
        if item['id'] in seen:
            raise ValueError(f'Two requirements are called {item["id"]}.')
        seen.add(item['id'])
        requirements.append(item)
    return {'schema': SCHEMA, 'title': _text(brief.get('title'), 'The title', limit=120), 'purpose': _text(brief.get('purpose'), 'The purpose'),
            'requirements': requirements, 'assumptions': _notes(brief.get('assumptions') or [], 'assumptions'),
            'questions': _notes(brief.get('questions') or [], 'questions'), 'updated': brief.get('updated') or now()}


def fingerprint(brief: dict) -> str:
    """A short hash of the brief's content (not its timestamp), so evidence can say which brief it was measured against."""
    body = {key: value for key, value in brief.items() if key != 'updated'}
    return hashlib.sha1(json.dumps(body, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest()[:12]


def path_of(root: Path, project) -> Path:
    return project_folder(root, project).joinpath(*BRIEF_PATH)


def _solvers(brief: dict, kept: dict) -> dict:
    """The brief with the solver of every check written down (evaluators.KEPT_BEFORE, KEPT_NOW)."""
    from mtstudio.harness.evaluators import named
    rows = []
    for row in brief.get('requirements', []):
        row = {**row, 'check': named(row.get('check'), kept)}
        if row.get('applies_when'):
            row['applies_when'] = [named(item, kept) if item.get('kind') == 'check' else item for item in row['applies_when']]
        rows.append(row)
    return {**brief, 'requirements': rows}


def read(root: Path, project) -> dict:
    """The saved brief, or an empty one when the project has none yet."""
    path = path_of(root, project)
    if not path.is_file():
        brief = empty()
        return {'exists': False, 'brief': brief, 'hash': fingerprint(brief)}
    try:
        brief = clean(json.loads(path.read_text(encoding='utf-8')))
    except ValueError as error:
        raise ValueError(f'The brief of {project} cannot be read: {error}') from error
    from mtstudio.harness.evaluators import KEPT_BEFORE
    brief = _solvers(brief, KEPT_BEFORE)
    return {'exists': True, 'brief': brief, 'hash': fingerprint(brief)}


def write(root: Path, project, brief: dict) -> dict:
    """Check the brief and save it as one atomic write. Returns what read() would."""
    path = path_of(root, project)
    from mtstudio.harness.evaluators import KEPT_NOW
    tidy = _solvers(clean(brief), KEPT_NOW)      # what was kept before came through read(), which named its solver
    tidy['updated'] = now()
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(dir=path.parent, prefix='.brief-', suffix='.tmp')
    try:
        with os.fdopen(handle, 'w', encoding='utf-8', newline='\n') as stream:
            json.dump(tidy, stream, indent=2, ensure_ascii=False)
            stream.write('\n')
        os.replace(name, path)
    except BaseException:
        try:
            os.unlink(name)
        except OSError:
            pass
        raise
    return {'exists': True, 'brief': tidy, 'hash': fingerprint(tidy)}


def next_id(brief: dict) -> str:
    taken = {row['id'] for row in brief.get('requirements', [])}
    number = 1
    while f'R{number}' in taken:
        number += 1
    return f'R{number}'


def upsert(root: Path, project, row: dict, *, by_person: bool) -> dict:
    """Add or replace one requirement. An agent's requirement always starts as `proposed` and cannot overwrite an agreed one."""
    state = read(root, project)['brief']
    row = dict(row)
    rid = row.get('id') or next_id(state)
    existing = next((item for item in state['requirements'] if item['id'] == rid), None)
    if not by_person:
        if existing and existing['status'] != 'proposed':
            raise ValueError(f'Only a person can change requirement {rid}: it is {existing["status"]}.')
        row['status'] = 'proposed'
        row['source'] = {**clean_source(row.get('source')), 'kind': 'agent'}
    row['id'] = rid
    item = clean_requirement(row)
    state['requirements'] = [item if entry['id'] == rid else entry for entry in state['requirements']] if existing else [*state['requirements'], item]
    return write(root, project, state)


def remove(root: Path, project, rid: str, *, by_person: bool) -> dict:
    if not by_person:
        raise ValueError('Only a person can remove a requirement.')
    state = read(root, project)['brief']
    if not any(row['id'] == rid for row in state['requirements']):
        raise ValueError(f'There is no requirement {rid}.')
    state['requirements'] = [row for row in state['requirements'] if row['id'] != rid]
    return write(root, project, state)


def decide(root: Path, project, rid: str, status: str, *, by: str, reason: str = '') -> dict:
    """A person agrees to a requirement, returns it to proposed, or waives it with a reason. Never callable by an agent."""
    if status not in STATUSES:
        raise ValueError(f'The status is one of {", ".join(STATUSES)}.')
    state = read(root, project)['brief']
    row = next((item for item in state['requirements'] if item['id'] == rid), None)
    if row is None:
        raise ValueError(f'There is no requirement {rid}.')
    row['status'] = status
    row.pop('waiver', None)
    if status == 'waived':
        row['waiver'] = {'reason': reason, 'by': by, 'date': now()}
    return write(root, project, state)
