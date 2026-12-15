"""Which units apply here (docs/architecture/MT_DOCUMENTS.md §16.3 step 3).

A clause of a standard or a line of a manual holds only in some situations: for plates wider than 200 mm, in wet areas, above a load. A unit says so with
`applies when`, as many times as it needs:

    requirement R-4 shall "Seal the edge" : edgeGap <= 0.5 mm by geometry.interference
        applies when Plate.span > 0.2 m  applies when "the joint is in a wet area";

A condition is judged the way a requirement is, by the harness (§7), so there is one way to say "this holds":

  - a comparison (`Plate.span > 0.2 m`, with `by <evaluator>` for a measured quantity) gets a verdict from the subject model:
    pass means it applies, fail that it does not, anything else (uncertain, unknown, an error) that nobody can say yet;
  - a sentence cannot be measured: it is unknown until a person answers (the answer is recorded in the evidence ledger, `applies:<ref>#<n>`).

A section's conditions govern everything inside it, so a unit applies when all its own and its ancestors' conditions do. The result is three-valued:
`True`, `False`, or `None` with `needs`: who or what would settle each open condition (a measurement, a model value, a person). It is never guessed.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from mtstudio.disk_cache import just_saved
from mtstudio.documents import library, links
from mtstudio.harness import brief as briefs
from mtstudio.harness import builtin, evaluators, verification  # noqa: F401  (builtin registers the evaluators)

PASS, FAIL = {'pass'}, {'fail'}
SECTIONS = {'section', 'clause', 'procedure'}
ANSWER = 'applies:'


def ancestors(parsed: dict, unit: dict) -> list[dict]:
    """The sections that enclose a unit, outermost first (units carry the titles of their sections as `path`)."""
    known, chain = {}, []
    for other in parsed['units']:
        if other is unit:
            break
        if other['kind'] in SECTIONS:
            known[tuple(other.get('path') or []) + (other.get('title') or '',)] = other
    path = tuple(unit.get('path') or [])
    for depth in range(1, len(path) + 1):
        if path[:depth] in known:
            chain.append(known[path[:depth]])
    return chain


def conditions_of(parsed: dict, unit: dict) -> list[dict]:
    """Every condition that governs a unit: its own, then those of its enclosing sections, each with where it was written."""
    rows = []
    for owner in [*ancestors(parsed, unit), unit]:
        for number, condition in enumerate(owner.get('applies') or []):
            rows.append({**condition, 'owner': owner['anchor'], 'number': number + 1, 'inherited': owner is not unit})
    return rows


def _answers(root: Path, project: str | None) -> dict:
    if not project:
        return {}
    from mtstudio.harness import ledger
    found = {}
    for row in ledger.read(root, project, kind='asserted', limit=5000):
        if row.get('quantity', '').startswith(ANSWER) and row['quantity'] not in found:
            found[row['quantity']] = row
    return found


def _check_row(number: int, condition: dict) -> dict:
    check = condition['check']
    return {'id': f'C{number}', 'title': condition['text'][:120], 'statement': '', 'priority': 'must', 'status': 'proposed', 'source': {'kind': 'other', 'reference': 'condition'},
            'quantity': check['quantity'], 'op': check['op'], 'limit': check['limit'], 'unit': check['unit'], 'check': check['evaluator']}


_MEASURED: dict = {}   # (root, model, the model file's time and size, the check) -> (when, verdict)
LIFETIME = 60.0        # seconds a measurement is reused: the same model, the same check, one measuring (a document's conditions share most of them)


def _measure(root: Path, model: str | None, conditions: list[dict], source: str | None = None) -> dict:
    """The harness verdict of each comparison, by condition number. No subject model: every comparison is unknown, and says why.

    The checks that are not measured yet are measured together, once each, and kept for a minute (a changed model file is measured again), because a document of
    thirty conditions on the same mass would otherwise build the model thirty times."""
    wanted = [(number, row) for number, row in enumerate(conditions) if row['kind'] == 'check']
    if not wanted:
        return {}
    if not model:
        return {number: {'verdict': 'unknown', 'message': 'the document has no subject model to measure'} for number, _ in wanted}
    try:
        stat = (Path(root) / model).stat()
        file = Path(root) / model
        stamp = (stat.st_mtime_ns, stat.st_size, just_saved([(file, stat.st_mtime_ns)]).get(file))
    except OSError:
        stamp = None
    now, found, missing = time.monotonic(), {}, {}
    for number, row in wanted:
        key = (str(root), model, stamp, hash(source), json.dumps(row['check'], sort_keys=True, default=str))
        hit = _MEASURED.get(key)
        if hit and now - hit[0] < LIFETIME and stamp is not None:
            found[number] = hit[1]
        else:
            missing.setdefault(key, []).append((number, row))
    if missing:
        rows = [_check_row(index, group[0][1]) for index, group in enumerate(missing.values())]
        report = verification.verify_brief(briefs.clean({'requirements': rows}), evaluators.Context(root, model, source=source, revision=None if source is None else f'draft{abs(hash(source)):x}'))
        by_id = {verdict['id']: verdict for verdict in report['verdicts']}
        for index, (key, group) in enumerate(missing.items()):
            verdict = by_id.get(f'C{index}', {'verdict': 'unknown', 'message': 'not measured'})
            _MEASURED[key] = (now, verdict)
            for number, _ in group:
                found[number] = verdict
    return found


def _text_parameter(root: Path, model: str | None, name: str):
    """The text a model parameter holds as saved (`parameter Text material default "steel"`), or None when the model has no such text parameter."""
    if not model:
        return None
    from mtstudio.language.mt_descriptor import parse_descriptor
    try:
        parsed = parse_descriptor((Path(root) / model).read_text(encoding='utf-8-sig'))
    except (OSError, ValueError):
        return None
    row = next((item for item in parsed.get('parameters', []) if item['id'] == name.split('.')[-1]), None)
    node = (row or {}).get('default') or {}
    return node['value'] if node.get('kind') == 'string' else None


def conditions_of_row(parsed: dict, table: dict, row: dict) -> list[dict]:
    """The conditions that govern one row of a table: those of the table and its sections, then the row's own. A row's are numbered `r<line>.<n>`."""
    own = [{**condition, 'owner': table['anchor'], 'number': f"r{row['locator'].get('mt_line')}.{number}", 'inherited': False} for number, condition in enumerate(row.get('applies') or [], 1)]
    return [*conditions_of(parsed, table), *own]


def judge_row(root: Path, index: links.Index, doc: dict, table: dict, row: dict) -> dict:
    return judge_conditions(Path(root), index, doc, conditions_of_row(doc['parsed'], table, row))


def judge(root: Path, index: links.Index, doc: dict, unit: dict) -> dict:
    """{applies: True | False | None, conditions: [...]} for one unit. A unit with no condition applies."""
    return judge_conditions(Path(root), index, doc, conditions_of(doc['parsed'], unit))


def judge_conditions(root: Path, index: links.Index, doc: dict, conditions: list[dict]) -> dict:
    if not conditions:
        return {'applies': True, 'conditions': []}
    measured, answers = _measure(root, doc['model'], conditions, doc.get('source')), _answers(root, index.project)
    rows = []
    for number, condition in enumerate(conditions):
        row = {'text': condition['text'], 'kind': condition['kind'], 'owner': condition['owner'], 'inherited': condition['inherited']}
        if condition['kind'] == 'check':
            verdict = measured.get(number) or {}
            state = verdict.get('verdict')
            row.update(verdict=state, applies=True if state in PASS else False if state in FAIL else None)
            if verdict.get('value') is not None:
                row['value'] = verdict['value']
            if row['applies'] is None:
                row['needs'] = f"a value for {condition['check']['quantity']}: {verdict.get('message') or 'the harness could not measure it'}"
        elif condition['kind'] == 'equals':   # a text fact about the model: material == "steel"
            have = _text_parameter(root, doc['model'], condition['name'])
            if have is None:
                row.update(verdict='unknown', applies=None, needs=f"a value for {condition['name']}: the model has no text parameter of that name")
            else:
                holds = (have == condition['value']) == (condition['op'] == '==')
                row.update(verdict='pass' if holds else 'fail', applies=holds, value=have)
        else:
            key = f"{ANSWER}{links.ref_text(doc['ref'], condition['owner'])}#{condition['number']}"
            said = answers.get(key)
            answer = said['value'] if said else None
            row.update(verdict='answered' if said else 'unknown', applies=True if answer == 'yes' else False if answer == 'no' else None, answer_key=key)
            if said:
                row['answered_by'] = said['provenance'].get('by')
            else:
                row['needs'] = 'a person to say whether this holds'
        rows.append(row)
    states = [row['applies'] for row in rows]
    return {'applies': False if False in states else None if None in states else True, 'conditions': rows}


def answer(root: Path, project: str | None, doc_ref: str, owner: str, number, said: str, by: str | None = None) -> dict:
    """A person says whether a sentence condition holds (yes or no). It is recorded in the evidence ledger, and can be changed by saying it again."""
    from mtstudio.documents import evidence
    from mtstudio.harness import ledger
    if said not in {'yes', 'no'}:
        raise ValueError('The answer is yes or no.')
    if not project:
        raise ValueError('An answer is recorded in a project\'s evidence ledger: choose a project.')
    key = f"{ANSWER}{links.ref_text(doc_ref.replace('@-', ''), owner)}#{number}"
    return ledger.append(root, project, {'kind': 'asserted', 'quantity': key, 'value': said, 'provenance': {'by': evidence.who(by), 'reason': 'applicability'}})


def report(root: Path, index: links.Index, path: str, anchor: str | None = None) -> dict:
    """Every unit of a document that has conditions (its own or inherited), judged; or one unit."""
    doc = index.docs[path]
    rows = []
    _measure(Path(root), doc['model'], [condition for unit in doc['parsed']['units'] for condition in conditions_of(doc['parsed'], unit)])   # every check of the document, measured together
    for unit in doc['parsed']['units']:
        if anchor and unit['anchor'] != anchor:
            continue
        verdict = judge(root, index, doc, unit)
        if verdict['conditions'] or anchor:
            rows.append({'ref': links.ref_text(doc['ref'], unit['anchor']), 'kind': unit['kind'], 'title': unit.get('title') or unit.get('text', '')[:60], **verdict})
    return {'document': doc['ref'], 'subject': doc['model'], 'units': rows,
            'summary': {'applies': sum(1 for r in rows if r['applies'] is True), 'does_not_apply': sum(1 for r in rows if r['applies'] is False), 'open': sum(1 for r in rows if r['applies'] is None)}}
