"""Bug reports and missing tools an agent may look through and draft, and never save or send (skill report-a-bug, 2026-12-12 and -13).

    feedback.find    is it how the tool works, or reported already: the app's own pages and the reports on this computer, with the errors
                     and steps of this window.
    feedback.draft   put a draft on the person's screen as a card (ui/src/chat/BugReportCard.jsx). Nothing is written: the card's Save
                     report button, which only a person can press, calls /api/feedback/create with `keep_here`, so a report made this way is
                     not shared even when sharing is set to automatic.

Both have the access class `screen`: they show and read what is on the person's own screen and computer. A run has them only by `grant`: the
Chat, every live build (Studio's own agent, OpenCode, the Claude Agent) and an agent run a person starts under Proposals, whose card then
shows the draft. Outside agents over /mcp, automations and benchmarks never do: nobody is looking at a card of theirs.
"""
from __future__ import annotations

from mtstudio.harness.tools import Param, Tool, ToolContext, ToolError, register, result, source

IDS = ('feedback.find', 'feedback.draft')
SKILL = 'report-a-bug'
MAX_ERRORS, MAX_STEPS = 5, 12
# For an agent at work: a fault it meets is worth a report too, and only it saw what the tool answered (2026-12-13)
WHILE_WORKING = ('\n\nIf a tool of LOOM itself fails or gives a wrong result though you called it as it says (not a mistake in the model or in your call: '
                 'those you correct), finish the job another way if you can. Then call feedback_find once and, when it is not reported yet, feedback_draft once, '
                 'with what you called, what it answered and what it should have done. The person decides whether to save it.')


def grant(context: ToolContext, recent: dict | None = None) -> ToolContext:
    context.granted |= set(IDS)
    if recent:
        context.state['recent'] = recent
    return context


def recent(value) -> dict:
    """What the window says of the last minutes (help/recorder.js): the version, the errors shown and the last steps, cleaned as a report is."""
    from mtstudio.studio.studio_feedback import _clip
    value = value if isinstance(value, dict) else {}
    rows = lambda key, count: [_clip(row, 200) for row in (value.get(key) if isinstance(value.get(key), list) else [])[-count:] if str(row).strip()]   # noqa: E731
    found = {'version': _clip(value.get('version'), 80), 'where': _clip(value.get('where'), 80), 'picked': _clip(value.get('picked'), 120), 'made_by': _clip(value.get('made_by'), 300), 'errors': rows('errors', MAX_ERRORS), 'steps': rows('steps', MAX_STEPS)}
    return {key: item for key, item in found.items() if item}


def _score(words: set, text: str) -> float:
    from mtstudio.studio.studio_help import _words as tokens
    there = set(tokens(text))
    return len(words & there) / max(3, len(words)) if words else 0.0


def similar(root, text: str, limit: int = 4) -> list[dict]:
    """The reports about the same thing: the same error (its fingerprint), or most of the same words."""
    from mtstudio.studio import studio_feedback as feedback
    from mtstudio.studio.studio_help import _words as tokens
    words, print_ = set(tokens(text)), feedback.fingerprint(text)
    rows = []
    for row in feedback.listing(root)['reports']:
        if row.get('kind') not in ('bug', 'idea', 'tool'):
            continue
        try:
            report = feedback.read(root, row['id'])
        except (OSError, ValueError):
            continue
        said = ' '.join([str(report.get('title') or ''), str(report.get('description') or ''), ' '.join(map(str, report.get('errors') or []))])
        score = 1.0 if print_ != 'unknown' and len(print_.split()) > 2 and report.get('fingerprint') == print_ else _score(words, said)
        if score >= 0.45:
            rows.append((score, {'id': row['id'], 'title': row['title'], 'kind': row['kind'], 'status': row['status'], 'created': str(row['created'])[:10],
                                 'what': str(report.get('description') or '')[:300], 'resolution': str(report.get('resolution') or '')[:300]}))
    return [row for _, row in sorted(rows, key=lambda item: -item[0])[:limit]]


def _find(context: ToolContext, problem: str) -> dict:
    problem = ' '.join(str(problem or '').split())
    if not problem:
        raise ToolError('Say what goes wrong, in a few words.', hint='feedback_find(problem="the fillet preview does not match the result")')
    from mtstudio.studio import studio_help
    pages = [{'title': row['title'], 'text': row['text'][:700], 'where': row['source']} for row in studio_help.search(context.root, problem, 3) if row['score'] >= 2.0]
    reports = similar(context.root, problem)
    now = context.state.get('recent') or {}
    for error in now.get('errors', [])[-2:]:   # the error on screen may be reported in other words than the person's
        reports += [row for row in similar(context.root, error, 2) if row['id'] not in {item['id'] for item in reports}]
    said = ['The app\'s pages above may explain it: if they do, say how it works and do not draft a report.' if pages else 'No page of the app explains this.',
            'A report may be about this already: name it, its status and its resolution.' if reports else 'Nothing like it is reported yet.']
    return result({'problem': problem, 'how_it_works': pages, 'reports': reports[:5], 'this_window': now, 'note': ' '.join(said)},
                  [source('faq', f'{row["where"]}#{row["title"]}', row['title']) for row in pages] + [source('report', row['id'], row['title']) for row in reports[:5]])


def _draft(context: ToolContext, title: str, happened: str, expected: str = '', steps=None, same_as: str = '', kind: str = 'bug') -> dict:
    from mtstudio.studio import studio_feedback as feedback
    clean = lambda text, size: feedback._clip(text, size)   # noqa: E731
    title, happened, expected = clean(title, 160), clean(happened, 2000), clean(expected, 1000)
    steps = [steps] if isinstance(steps, str) else steps
    steps = [clean(step, 300) for step in (steps or []) if str(step).strip()][:feedback.MAX_STEPS]
    if not title or not happened:
        raise ToolError('A report needs a title and what happened (for a missing tool: what the task needed).', hint='feedback_draft(title="Fillet fails on a hole edge", happened="...", expected="...", steps=["...", "..."])')
    if same_as:
        try:
            feedback.read(context.root, same_as)
        except ValueError:
            raise ToolError(f'There is no report {same_as}.', hint='Leave same_as out, or give an id feedback_find returned.') from None
    wanted = (('what the tool should give', expected),) if kind == 'tool' else (('what was expected', expected), ('the steps that bring it back', steps))
    missing = [name for name, there in wanted if not there]
    draft = {'kind': kind, 'title': title, 'happened': happened, 'expected': expected, 'steps': steps, 'same_as': same_as, 'missing': missing}
    about = context.state.get('draft')
    if getattr(about, 'source_path', ''):      # the file the agent worked on: the window may show another one when the person saves it
        draft['file'] = about.source_path
    if kind == 'bug' and context.state.get('failed_calls'):
        draft['tool_errors'] = context.state['failed_calls'][-3:]   # the agent's own failed calls: the window never saw them
    context.state['bug_report'] = draft
    return result({**draft, 'note': 'The draft is on the person\'s screen. It is NOT saved and not sent: only they can save it, with Save report on the card.'},
                  [source('report', 'draft', title)])


def register_tools() -> None:
    register(Tool('feedback.find', 'Is it known', 'Before a bug report: what the app\'s own pages say about this (it may be how the tool works), the reports already '
                  'on this computer about the same thing with their status and resolution, and this window\'s version, last errors and last steps. Call it once, first.',
                  (Param('problem', 'string', 'What goes wrong, in a few words, with the error text when there is one'),), _find, access='screen',
                  returns='{how_it_works, reports: [{id, title, status, resolution}], this_window: {version, errors, steps}, note}',
                  aliases=(('words', 'problem'), ('query', 'problem'), ('text', 'problem')), example='feedback_find(problem="the fillet preview does not match the result")'))
    register(Tool('feedback.draft', 'Draft a bug report', 'Show the person a draft report of a bug, or of a tool that is missing (kind "tool"), to check, change and save. It saves and sends nothing. The version, the last '
                  'steps and the errors are added by the card: do not repeat them. Write only what the person said or a tool showed.',
                  (Param('title', 'string', 'One line: what fails, where'), Param('happened', 'string', 'What happened, in plain words, with the error text'),
                   Param('expected', 'string', 'What the person expected instead (empty when they did not say)', False, default=''),
                   Param('steps', 'array', 'The steps that bring it back, one each (empty when not known)', False, default=[]),
                   Param('same_as', 'string', 'The id of a report about the same thing, from feedback_find', False, default=''),
                   Param('kind', 'string', 'bug, or tool for something the task needed and no tool does: then happened is what was needed, expected what the tool should take and give, '
                         'steps how you did it without', False, ('bug', 'tool'), 'bug')), _draft, access='screen',
                  returns='{kind, title, happened, expected, steps, missing, note}', aliases=(('description', 'happened'), ('actual', 'happened'), ('duplicate_of', 'same_as')),
                  example='feedback_draft(title="Fillet fails on a hole edge", happened="The fillet stops with: no edge found", expected="A rounded edge", steps=["Pick the hole edge", "Press Fillet"])'))


register_tools()
