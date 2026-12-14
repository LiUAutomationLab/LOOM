"""Verify a model against its brief: run the evaluators the requirements name and judge each result against its limit.

A verdict is one of: pass, fail, uncertain (the value's known range straddles the limit), unknown (the evaluator could not run, or
returned nothing), unchecked (the requirement has no evaluator yet), error (the requirement and the result cannot be compared, for
example a unit mismatch) or waived (a person set it aside, with a reason).

The summary answers the question a reviewer asks first. `blocked`: a must requirement fails. `at_risk`: no must fails, but one is
uncertain, unknown, unchecked or in error. `unagreed`: every must requirement passes, but a person has not yet agreed to one. `ready`:
every must passes and a person agreed. Nothing here edits a model or a brief.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from mtstudio.harness import brief as briefs
from mtstudio.harness import evaluators, units

VERDICTS = ('pass', 'fail', 'uncertain', 'unknown', 'unchecked', 'error', 'waived', 'not_applicable')
SET_ASIDE = ('waived', 'not_applicable')   # neither passes nor fails: a person set it aside, or its own condition says it does not apply here


def _satisfied(operator: str, requirement: dict, value: float) -> tuple[bool, float]:
    """(whether `value` meets the limit, the margin: positive when it does and by how much, in the requirement's unit)."""
    limit = requirement['limit']
    if operator == '<=':
        return value <= limit, limit - value
    if operator == '<':
        return value < limit, limit - value
    if operator == '>=':
        return value >= limit, value - limit
    if operator == '>':
        return value > limit, value - limit
    if operator == '==':
        tolerance = requirement.get('tolerance', 0.0)
        return abs(value - limit) <= tolerance, tolerance - abs(value - limit)
    high = requirement['limit_high']   # between
    return limit <= value <= high, min(value - limit, high - value)


def judge(requirement: dict, results: list[dict]) -> dict:
    """The verdict for one requirement against the results that were produced for it."""
    verdict = {'id': requirement['id'], 'title': requirement['title'], 'priority': requirement['priority'], 'agreed': requirement['status'] == 'agreed',
               'requirement_status': requirement['status'], 'quantity': requirement['quantity'], 'op': requirement['op'], 'limit': requirement.get('limit'),
               'limit_high': requirement.get('limit_high'), 'tolerance': requirement.get('tolerance'), 'unit': units.label(requirement.get('unit', '')) if requirement.get('unit') else '',
               'verdict': 'unknown', 'value': None, 'low': None, 'high': None, 'margin': None, 'evaluator': None, 'note': '', 'provenance': None, 'findings': [], 'applies': True, 'conditions': []}
    if requirement['status'] == 'waived':
        return {**verdict, 'verdict': 'waived', 'note': requirement['waiver']['reason']}
    check = requirement.get('check')
    if not check:
        return {**verdict, 'verdict': 'unchecked', 'note': 'No evaluator is assigned, so nothing measures this yet.'}
    wanted = check.get('quantity') or requirement['quantity']
    verdict['evaluator'] = check['evaluator']
    row = next((result for result in results if result['evaluator'] == check['evaluator'] and result['quantity'] == wanted), None)
    if row is None:
        return {**verdict, 'note': f'{check["evaluator"]} does not report {wanted}.', 'verdict': 'error'}
    verdict.update(provenance=row['provenance'], note=row['note'], findings=list(row.get('findings') or []))
    if row['status'] != 'ok':
        return {**verdict, 'verdict': 'unknown', 'note': f'{row["status"].replace("_", " ").capitalize()}: {row["note"]}'.strip().rstrip(':')}
    operator = requirement['op']
    if operator in {'is_true', 'is_false'}:
        value = bool(row['value'])
        return {**verdict, 'value': value, 'verdict': 'pass' if value == (operator == 'is_true') else 'fail'}
    if isinstance(row['value'], bool) or not isinstance(row['value'], (int, float)):
        return {**verdict, 'verdict': 'error', 'note': f'{wanted} is not a number, so it cannot be compared with {requirement["limit"]}.'}
    target = requirement.get('unit', '')
    try:
        def lift(number):
            if number is None:
                return None
            result_unit = row['unit']
            if units.family(target) == 'count' and units.family(result_unit) == 'count':
                return number      # a plain count: no unit written on one side and `count` on the other mean the same
            if target and result_unit:
                return units.convert(number, result_unit, target)
            if target or result_unit:
                raise ValueError(f'The requirement is in {units.label(target) or "no unit"} and the result in {units.label(result_unit) or "no unit"}.')
            return number
        value, low, high = lift(float(row['value'])), lift(row['low']), lift(row['high'])
    except ValueError as error:
        return {**verdict, 'verdict': 'error', 'note': str(error)}
    low = value if low is None else low
    high = value if high is None else high
    verdict.update(value=value, low=low if row['low'] is not None else None, high=high if row['high'] is not None else None)
    ok_value, margin = _satisfied(operator, requirement, value)
    ok_low, _ = _satisfied(operator, requirement, low)
    ok_high, _ = _satisfied(operator, requirement, high)
    verdict['margin'] = margin
    if ok_low and ok_high and ok_value:
        verdict['verdict'] = 'pass'
    elif not ok_low and not ok_high and not ok_value:
        verdict['verdict'] = 'fail'
    else:
        verdict['verdict'] = 'uncertain'
        verdict['note'] = (verdict['note'] + ' ' if verdict['note'] else '') + 'The range of the result crosses the limit.'
    return verdict


def summarise(verdicts: list[dict]) -> dict:
    counts = {name: 0 for name in VERDICTS}
    for row in verdicts:
        counts[row['verdict']] += 1
    musts = [row for row in verdicts if row['priority'] == 'must' and row['verdict'] not in SET_ASIDE]
    others = [row for row in verdicts if row['priority'] != 'must' and row['verdict'] not in ('pass', *SET_ASIDE)]
    if any(row['verdict'] == 'fail' for row in musts):
        overall = 'blocked'
    elif not musts and others:      # nothing is a must, so nothing can pass vacuously while the rest fails or is unmeasured
        overall = 'at_risk'
    elif any(row['verdict'] != 'pass' for row in musts):
        overall = 'at_risk'
    elif any(not row['agreed'] for row in musts):
        overall = 'unagreed'
    else:
        overall = 'ready'
    if not musts and not verdicts:
        overall = 'empty'
    explanation = {
        'blocked': 'A must requirement fails.', 'at_risk': 'No must requirement fails, but one is uncertain, unknown, unchecked or in error.',
        'unagreed': 'Every must requirement passes, but a person has not agreed to all of them yet.', 'ready': 'Every must requirement passes and has been agreed.',
        'empty': 'The brief has no requirements.'}[overall]
    return {'overall': overall, 'explanation': explanation, 'counts': counts, 'requirements': len(verdicts)}


def checks_needed(brief: dict) -> list[tuple[str, dict]]:
    """The distinct (evaluator, arguments) runs the brief's checks call for, in the order they first appear."""
    seen, needed = set(), []
    for row in brief['requirements']:
        check = row.get('check')
        if not check or row['status'] == 'waived':
            continue
        arguments = check.get('args') or {}
        key = (check['evaluator'], repr(sorted(arguments.items())))
        if key not in seen:
            seen.add(key)
            needed.append((check['evaluator'], arguments))
    return needed


ANSWER = 'condition:'   # a person's answer to a sentence condition is an asserted record in the ledger: `condition:R2#1` is yes or no


def answer_key(requirement: str, number: int) -> str:
    return f'{ANSWER}{requirement}#{number}'


def applicability(brief: dict, context: evaluators.Context, answers: dict | None = None) -> dict:
    """{requirement id: {applies: True | False | None, conditions: [...]}} for the requirements that have conditions.

    A measured condition is judged the way a requirement is (the same evaluators, on the same context, so nothing is built twice): pass means the
    requirement applies, fail that it does not, anything else that nobody can say yet. A sentence is unknown until a person answers yes or no.
    A requirement applies when all its conditions hold; one that fails means it does not; otherwise it is open. An open condition is never read as
    "does not apply": the requirement is still judged, and a person is asked."""
    if answers is None:   # whoever measures (a run, a recheck, the page) sees the same answers: they are the project's, in its ledger
        parts = (context.source_path or '').replace(chr(92), '/').split('/')
        answers = answers_of(context.root, parts[1]) if len(parts) > 2 and parts[0] == 'User Library' else {}
    rows, owners = [], []
    for requirement in brief['requirements']:
        if requirement['status'] == 'waived':
            continue
        for number, condition in enumerate(requirement.get('applies_when') or [], 1):
            if condition['kind'] == 'check':
                row = {'id': f'C{len(rows) + 1}', 'title': condition['text'], 'priority': 'must', 'status': 'proposed', 'quantity': condition['quantity'], 'op': condition['op'],
                       'unit': condition.get('unit'), 'limit': condition.get('limit'), 'limit_high': condition.get('limit_high'), 'tolerance': condition.get('tolerance'),
                       'check': {'evaluator': condition['evaluator'], 'quantity': condition['quantity'], 'args': condition.get('args') or {}}}
                rows.append({key: value for key, value in row.items() if value is not None})
                owners.append((requirement['id'], number))
    judged = {}
    if rows:
        measured = verify_brief(briefs.clean({'requirements': rows}), context)['verdicts']
        judged = {owner: verdict for owner, verdict in zip(owners, measured)}
    found = {}
    for requirement in brief['requirements']:
        if requirement['status'] == 'waived' or not requirement.get('applies_when'):
            continue
        shown = []
        for number, condition in enumerate(requirement['applies_when'], 1):
            row = {'number': number, 'text': condition['text'], 'kind': condition['kind']}
            if condition['kind'] == 'check':
                verdict = judged[(requirement['id'], number)]
                state = verdict['verdict']
                row.update(verdict=state, applies=True if state == 'pass' else False if state == 'fail' else None, value=verdict['value'], unit=verdict['unit'])
                if row['applies'] is None:
                    row['needs'] = f'a value for {condition["quantity"]}: {verdict["note"] or "the harness could not measure it"}'
            else:
                said = answers.get(answer_key(requirement['id'], number))
                row.update(verdict='answered' if said in {'yes', 'no'} else 'unknown', applies=True if said == 'yes' else False if said == 'no' else None)
                if row['applies'] is None:
                    row['needs'] = 'a person to say whether this holds'
            shown.append(row)
        states = [row['applies'] for row in shown]
        found[requirement['id']] = {'applies': False if False in states else None if None in states else True, 'conditions': shown}
    return found


def verify_brief(brief: dict, context: evaluators.Context, answers: dict | None = None) -> dict:
    """Run what the brief's checks need against one model and judge every requirement. The report is plain data."""
    conditions = applicability(brief, context, answers) if any(row.get('applies_when') for row in brief['requirements']) else {}
    results, problems = [], {}
    for evaluator_id, arguments in checks_needed(brief):
        try:
            results.extend(evaluators.run(evaluator_id, context, arguments))
        except ValueError as error:   # an unknown evaluator or a wrong argument belongs to that requirement, not to the whole report
            problems[(evaluator_id, repr(sorted(arguments.items())))] = str(error)
    verdicts = []
    for requirement in brief['requirements']:
        check = requirement.get('check')
        key = (check['evaluator'], repr(sorted((check.get('args') or {}).items()))) if check else None
        if key in problems and requirement['status'] != 'waived':
            row = judge({**requirement, 'check': None}, [])
            verdicts.append({**row, 'verdict': 'error', 'evaluator': check['evaluator'], 'note': problems[key]})
            continue
        own = [result for result in results if check and result['evaluator'] == check['evaluator'] and result['provenance']['args'] == evaluators._arguments(evaluators.get(check['evaluator']), check.get('args'))]
        verdict = judge(requirement, own)
        when = conditions.get(requirement['id'])
        if when:
            verdict.update(applies=when['applies'], conditions=when['conditions'])
            if when['applies'] is False:   # its own condition says it does not apply to this model: not a pass, not a fail
                why = next(row for row in when['conditions'] if row['applies'] is False)
                shown = f' (it is {why["value"]:g})' if isinstance(why.get('value'), (int, float)) and not isinstance(why.get('value'), bool) else ''
                verdict.update(verdict='not_applicable', margin=None, note=f'Does not apply: {why["text"]}{shown}')
        verdicts.append(verdict)
    return {'source_path': context.source_path, 'revision': context.revision, 'brief_hash': briefs.fingerprint(brief), 'results': results,
            'verdicts': verdicts, 'summary': summarise(verdicts), 'generated': datetime.now(timezone.utc).isoformat(timespec='seconds')}


def answers_of(root: Path, project: str) -> dict:
    """What a person has answered to the sentence conditions of this project's requirements: {condition:R2#1: 'yes'|'no'}, the latest first."""
    from mtstudio.harness import ledger
    found = {}
    try:
        for row in ledger.read(root, project, kind='asserted', limit=5000):
            if str(row.get('quantity', '')).startswith(ANSWER) and row['quantity'] not in found:
                found[row['quantity']] = row.get('value')
    except (ValueError, OSError):
        pass
    return found


def answer(root: Path, project: str, requirement: str, number: int, said: str, by: str) -> dict:
    """A person says whether a sentence condition holds. It is recorded in the evidence ledger with their name, and can be changed by saying it again."""
    from mtstudio.harness import ledger
    if said not in {'yes', 'no'}:
        raise ValueError('The answer is yes or no.')
    row = next((item for item in briefs.read(root, project)['brief']['requirements'] if item['id'] == requirement), None)
    conditions = (row or {}).get('applies_when') or []
    if not row or not (1 <= int(number) <= len(conditions)) or conditions[int(number) - 1]['kind'] != 'person':
        raise ValueError(f'{requirement} has no sentence condition number {number}: only a sentence is answered by a person; a measured one is judged by the harness.')
    return ledger.append(root, project, {'kind': 'asserted', 'quantity': answer_key(requirement, int(number)), 'value': said, 'provenance': {'by': (by or 'A person')[:80], 'reason': 'condition'}})


def verify(root: Path, project: str, source_path: str, *, loader=None, record: bool = False, run: str = '') -> dict:
    """Read the project's brief and verify the model at `source_path` (relative to the library root) against it.

    With `record`, what was measured and decided is also written to the project's evidence ledger. A ledger that cannot be written never
    stops a verification: the report says so instead."""
    state = briefs.read(root, project)
    context = evaluators.Context(root, source_path, loader=loader)
    report = verify_brief(state['brief'], context, answers_of(root, project))
    report['project'] = project
    report['brief_exists'] = state['exists']
    if record:
        from mtstudio.harness import ledger
        try:
            report['ledger'] = ledger.record_report(root, project, report, run=run)
        except (ValueError, OSError) as error:
            report['ledger_error'] = str(error)
    return report
