"""A person's rules for a project, checked on any change an assistant makes, whichever route made it.

The rules live next to the model (`<project>/harness/`): protected values (protected.json), allowed engagements (allowances.json) and
rejection lessons (lessons.json). Agent runs (design_agent), outside agents over MCP (outside_agent, through the same run) and the Chat
(chat/edit.propose, and every Chat card that puts text in the draft, through /api/harness/guard) all call `rule_guards`, so a value a
person protected is protected from every assistant, not only from the one that happened to read the file.

A guard row is {'level': 'fail'|'warn', 'code': ..., 'message': ...}: a fail stops the change, a warn travels with it to the person.
"""
from __future__ import annotations

import re
from pathlib import Path

from mtstudio.harness import allowances, lessons, protected

PROJECT = re.compile(r'^User Library/([^/]+)/')


def project_of(source_path: str) -> str:
    """The User Library project a file belongs to; '' for a file outside the User Library (no project, no rules)."""
    found = PROJECT.match(str(source_path or '').replace('\\', '/'))
    return found.group(1) if found else ''


def read_rules(root, project: str) -> dict:
    """The project's rules, or a fail row when a file is damaged: a guard that silently turns off is worse than no guard."""
    out = {'protected': [], 'allow': [], 'lessons': [], 'damaged': []}
    if not project:
        return out
    for key, module in (('protected', protected), ('allow', allowances), ('lessons', lessons)):
        try:
            out[key] = module.read(root, project)
        except ValueError as error:
            out['damaged'].append(str(error))
    return out


def rule_guards(diff: dict | None, *, rules: list | None = None, pairs: list | None = None, remembered: list | None = None) -> list[dict]:
    """What a model diff does against a person's rules: a protected value touched or a part named so an allowance would cover it
    (fail), and a change like one a person rejected before (warn, with their reason)."""
    if not diff:
        return []
    guards = []
    if pairs:   # the names it chose: none may match a pair a person allowed
        named = allowances.naming_violations(diff, pairs)
        if named:
            guards.append({'level': 'fail', 'code': 'allowance-naming',
                           'message': f'It named a part {named[0].rsplit(".", 1)[-1]}, which matches an allowed engagement: only a person allows an overlap.'})
    if rules:
        found = protected.violations(diff, rules)
        if found:
            guards.append({'level': 'fail', 'code': 'protected', 'message': protected.message(found), 'symbols': [row['what'] for row in found]})
    if remembered:
        similar = lessons.matching(remembered, diff)
        if similar:
            guards.append({'level': 'warn', 'code': 'rejected-before', 'message': lessons.message(similar)})
    return guards


def check_source(root, source_path: str, before: str | None, after: str | None) -> list[dict]:
    """The rule guards for a change of one file's text, as the Chat makes it. Nothing for a file outside a project or a change that
    leaves the text as it is."""
    project = project_of(source_path)
    if not project or after is None or (before or '') == after:
        return []
    rules = read_rules(root, project)
    if rules['damaged']:
        return [{'level': 'fail', 'code': 'rules-damaged', 'message': message} for message in rules['damaged']]
    if not (rules['protected'] or rules['allow'] or rules['lessons']):
        return []   # most projects have no rules: no diff to work out
    from mtstudio.studio.studio_versions import semantic_diff
    diff = semantic_diff(Path(root), source_path, before or '', after)
    if set(diff.get('errors') or {}) == {'before'}:   # the open draft is broken (a fix is often what is proposed): compare with the saved file
        try:
            saved = (Path(root) / source_path).read_text(encoding='utf-8')
        except OSError:
            saved = None
        if saved is not None:
            diff = semantic_diff(Path(root), source_path, saved, after)
    if diff.get('errors'):   # a side that does not parse would read as every object removed or added: say the rules could not be checked
        side = 'proposed' if 'after' in diff['errors'] else 'current'
        return [{'level': 'fail', 'code': 'rules-unchecked',
                 'message': f'The {side} text could not be read as MT, so the project\'s protected values could not be checked: {next(iter(diff["errors"].values()))}'}]
    return rule_guards(diff, rules=rules['protected'], pairs=rules['allow'], remembered=rules['lessons'])


def check_apply(root, source_path: str, before: str | None, after: str | None, *, what: str = 'Chat change') -> list[dict]:
    """A change about to go in (a Chat card into the draft, a proposal into the file): the rule guards, then, when they pass, the project's
    before_apply hooks (harness/automations.py): a hook set to block adds a fail row, any other finding a warn row."""
    rows = check_source(root, source_path, before, after)
    if failures(rows):
        return rows
    from mtstudio.harness import automations
    return rows + automations.before_apply(root, source_path, before, after, what=what)


def failures(guards: list[dict]) -> list[str]:
    return [row['message'] for row in guards if row.get('level') == 'fail']
