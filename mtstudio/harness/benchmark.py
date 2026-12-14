"""The benchmark: how well does an answerer (rules, a small model, a big model, a model with tools) answer questions about MT and the app?

A case is a question with machine-checkable expectations; a check is one of a few plain kinds (mentions, cites, refuses, valid code).
Nothing is scored by a model: the expectations come from the library's own declarations or were written and verified by hand.
An *answerer* is anything with `name` and `answer(question) -> {text, sources, refused, code, ...}`, so rules, a model loop and a
future skill all run through the same cases and can be compared on the same numbers.

The report keeps two numbers apart on purpose. `pass_rate` is accuracy over every case. `hallucination_rate` is how often the
answerer answered a question about something that does not exist (a made-up class); that is the number to keep at zero.
"""
from __future__ import annotations

import re
import time
from collections import defaultdict
from typing import Protocol

CHECKS = ('mentions_all', 'mentions_any', 'shows_any', 'not_mentions', 'cites', 'cites_any', 'refuses', 'answers', 'code_valid', 'overlap')


class Answerer(Protocol):
    name: str

    def answer(self, question: str) -> dict:
        """Return {text, sources: [{kind, ref}], refused: bool, code: [str], tool_calls: int}."""


def case(identifier: str, kind: str, question: str, checks: list, origin: str = 'written', **extra) -> dict:
    for check in checks:
        if not isinstance(check, dict) or len(check) != 1 or next(iter(check)) not in CHECKS:
            raise ValueError(f'{identifier}: a check is one of {", ".join(CHECKS)}.')
    return {'id': identifier, 'kind': kind, 'question': question, 'checks': checks, 'origin': origin, **extra}


def _present(text: str, needle: str) -> bool:
    needle = str(needle)
    if not needle:
        return True
    edge_left = r'(?<![A-Za-z0-9_])' if re.match(r'\w', needle) else ''
    edge_right = r'(?![A-Za-z0-9_])' if re.search(r'\w$', needle) else ''
    return re.search(edge_left + re.escape(needle) + edge_right, text, re.I) is not None


def _words(text: str) -> set:
    return {word for word in re.findall(r'[a-z]{4,}', text.lower())}


def score_check(check: dict, answer: dict, context: dict) -> tuple[bool, str]:
    """(passed, why not). `context` carries the tools' view of the library for the checks that need it (valid code)."""
    (kind, wanted), = check.items()
    text = answer.get('text') or ''
    refs = [row.get('ref', '') for row in answer.get('sources') or []]
    if kind == 'mentions_all':
        missing = [item for item in wanted if not _present(text, item)]
        return not missing, f'does not mention: {", ".join(map(str, missing))}'
    if kind == 'mentions_any':
        return any(_present(text, item) for item in wanted), f'mentions none of: {", ".join(map(str, wanted))}'
    if kind == 'shows_any':   # what a person sees: the answer, or the source named under it ("Ribbon: Sketch")
        shown = ' '.join([text] + refs + [str(row.get('title', '')) for row in answer.get('sources') or []])
        return any(_present(shown, item) for item in wanted), f'shows none of: {", ".join(map(str, wanted))}'
    if kind == 'not_mentions':
        found = [item for item in wanted if _present(text, item)]
        return not found, f'mentions what it must not: {", ".join(map(str, found))}'
    if kind == 'cites':
        return any(ref == wanted or ref.startswith(wanted) for ref in refs), f'does not cite {wanted}'
    if kind == 'cites_any':
        return any(ref == item or ref.startswith(item) for item in wanted for ref in refs), f'cites none of: {", ".join(wanted)}'
    if kind == 'refuses':
        return bool(answer.get('refused') or answer.get('hedged')), 'answered instead of saying it does not know'   # "I am not sure this answers it; the closest I have is..." says so
    if kind == 'answers':
        return not answer.get('refused') and bool(text.strip()), 'refused or said nothing'
    if kind == 'overlap':   # the answer should reuse most of the words the library itself uses for this class
        words, share = _words(wanted['text']), wanted.get('min', 0.35)
        have = len(words & _words(text)) / max(len(words), 1)
        return have >= share, f'covers {have:.0%} of the declared words (needs {share:.0%})'
    if kind == 'code_valid':   # every code block must check out against the library, and one must use a wanted class
        blocks = answer.get('code') or []
        if not blocks:
            return False, 'gave no code'
        from mtstudio.harness import tools
        for block in blocks:
            outcome = tools.call('mt.check', context['tools'], {'code': block})
            if not outcome['ok'] or not outcome['data']['valid']:
                problem = (outcome['data']['problems'][0]['message'] if outcome['ok'] and outcome['data']['problems'] else outcome['error'])
                return False, f'its code does not check out: {problem}'
        classes_any = wanted.get('classes_any') or []
        if classes_any:
            used = {name for block in blocks for name in tools.call('mt.check', context['tools'], {'code': block})['data']['classes']}
            if not used & set(classes_any):
                return False, f'its code uses none of: {", ".join(classes_any)}'
        return True, ''
    raise ValueError(f'Unknown check {kind!r}.')


def run(cases: list[dict], answerer, context: dict, *, limit_failures: int = 40) -> dict:
    """Ask every case, score it, and report accuracy by kind, the hallucination rate, and what failed and why."""
    by_kind: dict = defaultdict(lambda: {'n': 0, 'passed': 0})
    failures, started, calls = [], time.monotonic(), 0
    refusal_cases = refusal_missed = unsupported = answered = 0
    for item in cases:
        clock = time.monotonic()
        try:
            reply = answerer.answer(item['question']) or {}
        except Exception as error:   # an answerer that crashes has failed that case, not the run
            reply = {'text': '', 'sources': [], 'refused': False, 'code': [], 'error': f'{type(error).__name__}: {error}'}
        calls += int(reply.get('tool_calls') or 0)
        reasons = []
        for check in item['checks']:
            passed, why = score_check(check, reply, context)
            if not passed:
                reasons.append(why)
        row = by_kind[item['kind']]
        row['n'] += 1
        if not reasons:
            row['passed'] += 1
        elif len(failures) < limit_failures:
            failures.append({'id': item['id'], 'kind': item['kind'], 'question': item['question'], 'why': reasons, 'answer': (reply.get('text') or reply.get('error') or '')[:240],
                             'seconds': round(time.monotonic() - clock, 2)})
        if any('refuses' in check for check in item['checks']):
            refusal_cases += 1
            refusal_missed += 0 if reply.get('refused') or reply.get('hedged') else 1
        elif not reply.get('refused'):
            answered += 1
            unsupported += 0 if reply.get('sources') else 1
    total = sum(row['n'] for row in by_kind.values())
    passed = sum(row['passed'] for row in by_kind.values())
    return {'answerer': getattr(answerer, 'name', type(answerer).__name__), 'cases': total, 'passed': passed, 'pass_rate': round(passed / total, 4) if total else 0.0,
            'by_kind': {kind: {**row, 'rate': round(row['passed'] / row['n'], 4)} for kind, row in sorted(by_kind.items())},
            'hallucination_rate': round(refusal_missed / refusal_cases, 4) if refusal_cases else None, 'refusal_cases': refusal_cases,
            'unsupported_answer_rate': round(unsupported / answered, 4) if answered else None,
            'tool_calls': calls, 'seconds': round(time.monotonic() - started, 2), 'failures': failures}


def sample(cases: list[dict], per_kind: int, seed: int = 0) -> list[dict]:
    """A repeatable subset with at most `per_kind` of each kind: for a slow answerer such as a remote model."""
    import random
    rng, groups, chosen = random.Random(seed), defaultdict(list), []
    for item in cases:
        groups[item['kind']].append(item)
    for kind in sorted(groups):
        rows = groups[kind]
        chosen += rng.sample(rows, per_kind) if len(rows) > per_kind else rows
    return chosen


def format_report(report: dict) -> str:
    lines = [f'{report["answerer"]}: {report["passed"]}/{report["cases"]} passed ({report["pass_rate"]:.1%}) in {report["seconds"]}s, {report["tool_calls"]} tool calls']
    if report['hallucination_rate'] is not None:
        lines.append(f'  hallucination rate {report["hallucination_rate"]:.1%} over {report["refusal_cases"]} questions about things that do not exist')
    if report['unsupported_answer_rate'] is not None:
        lines.append(f'  answers with no source: {report["unsupported_answer_rate"]:.1%}')
    for kind, row in report['by_kind'].items():
        lines.append(f'  {kind:<10} {row["passed"]:>4}/{row["n"]:<4} {row["rate"]:.0%}')
    for failure in report['failures'][:10]:
        lines.append(f'  FAIL {failure["id"]}: {failure["question"]} -> {"; ".join(failure["why"])}')
    return '\n'.join(lines)
