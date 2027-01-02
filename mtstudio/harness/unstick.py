"""An agent that gets nowhere is helped on instead of stopped (user, 2027-01-02: "why isnt the chat able to intelligently autonomously judge, maneuvre and
navigate or correct"). It was told to stop after the same call three times or thirty calls without an edit, with nothing of what it had tried.

`note` keeps what was called and how it went; `reason` says when it gets nowhere: the same call again and again, or one refusal after another. What helps comes in
steps, each tried only when the one before did not (`help_on`):
  1 what it tried and why that failed, and to take another way
  2 back to the last state that builds
  3 the part it is stuck on set aside, and on with the next one
  4 the person is asked
After that, or after MOST times in one run, it stops and says what blocks it. Real progress (PROGRESS good edits in a row, or a part saved) starts again at 1."""
from __future__ import annotations

import copy
import json

REFUSED = 6        # calls refused one after another, whatever they were
SAME = 3           # the same call on the same draft
PROGRESS = 5
MOST = 8
BACK = 8           # steps looked back for a state that builds
KEPT = 12
OTHER_WAY = 'Try another way'
LEAVE = 'Leave that out and go on with the rest'
STOP = 'Stop here'


def fresh() -> dict:
    return {'recent': [], 'repeats': {}, 'refused': 0, 'good': 0, 'rung': 0, 'helped': 0}


def note(state: dict, name: str, arguments, ok: bool, error: str, revision, edited: bool) -> None:
    """One call and how it went. `edited`: it changed the draft."""
    words = arguments if isinstance(arguments, str) else json.dumps(arguments or {}, sort_keys=True, default=str)
    state['recent'] = [*state['recent'], {'tool': name, 'args': words, 'ok': ok, 'error': ' '.join(str(error or '').split())[:200]}][-KEPT:]
    key = (name, words, revision)
    state['repeats'][key] = state['repeats'].get(key, 0) + 1
    state['same'] = name if state['repeats'][key] >= SAME else ''
    state['refused'] = 0 if edited else state['refused'] + (not ok)
    if edited:
        undo = name.replace('.', '_') == 'draft_undo'
        state['good'] = 0 if undo else state['good'] + 1
    elif not ok:
        state['good'] = 0
    if state['good'] >= PROGRESS or (ok and name.replace('.', '_') == 'product_finish'):
        state.update(rung=0, good=0, refused=0)


def reason(state: dict) -> str:
    if state.get('same'):
        return f'You have made the same call ({state["same"]}) {SAME} times on the same draft and it changes nothing.'
    if state['refused'] >= REFUSED:
        return f'The last {state["refused"]} calls that failed changed nothing.'
    return ''


def tried(state: dict) -> str:
    """What failed lately, each thing once, with how often."""
    rows: dict = {}
    for row in state['recent']:
        if not row['ok']:
            key = (row['tool'], row['error'])
            rows[key] = rows.get(key, 0) + 1
    return '; '.join(f'{tool}{f" ({times} times)" if times > 1 else ""}: {error.rstrip(".")}' for (tool, error), times in list(rows.items())[-4:])


def steps_back(draft) -> int:
    """How many steps to take back to the last state that builds: 0 when it builds now, or none of the last BACK does."""
    from mtstudio.harness.build_quality import _built
    if draft is None or getattr(draft, 'kind', 'model') != 'model' or not draft.script:
        return 0

    def broken(one) -> bool:
        solids, said = _built(one.context())
        return not solids and bool(said)
    if not broken(draft):
        return 0
    trial = copy.copy(draft)
    trial.script, trial._before = list(draft.script), list(draft._before)
    for count in range(1, min(BACK, len(draft.script)) + 1):
        trial.undo()
        if not broken(trial):
            return count
    return 0


def help_on(state: dict, why: str, context, *, undo=None, ask=None) -> tuple[str, bool]:
    """(what the agent is told, whether it has to stop). `undo`(count) takes steps back; without it the agent is told to. `ask`(question rows) -> the person's
    answer or None; without it the person is not asked."""
    from mtstudio.harness import product_tools
    failed = tried(state)
    told = f'{why}{f" What failed: {failed}." if failed else ""} '
    state['helped'] += 1
    rung = state['rung'] = state['rung'] + 1
    state.update(repeats={}, same='', refused=0, good=0)
    if state['helped'] > MOST:
        return told + 'Stop now and reply with what blocks you.', True
    if rung <= 1:
        return (told + 'Do not send that again. Say to yourself what those have in common, and take another way to the same end: another feature for the same shape, the sketch on another plane, '
                'fewer things in one step, or the form that mt_reference, mt_describe_class or skill_read shows. If you have what you need, make the next edit.'), False
    if rung == 2:
        try:
            count = steps_back(context.state.get('draft'))
        except Exception:   # noqa: BLE001  (a help that fails is left out)
            count = 0
        if count and undo is not None:
            undo(count)
            return told + f'The model no longer built, so LOOM took back the last {count} step{"" if count == 1 else "s"}: it builds again now. Go on from there another way; do not make those steps again.', False
        if count:
            return told + f'The model no longer builds. The last state that did is {count} step{"" if count == 1 else "s"} back: call draft_undo {count} time{"" if count == 1 else "s"}, then go on another way.', False
        rung = state['rung'] = 3
    if rung == 3:
        name = product_tools.open_part(context)
        if name and context.state.get('crew') is None and (following := product_tools.set_aside(context, failed or why)):
            return told + f'{name} is set aside as it is, with its steps kept, and the assembly is open again. Go on with product_part(name="{following}"); come back to {name} at the end.', False
        rung = state['rung'] = 4
    if rung == 4 and ask is not None:
        part = product_tools.open_part(context)
        said = ask([{'text': f'The build is stuck{f" on {part}" if part else ""}. {(failed or why)[:300]}. How should it go on?', 'options': [OTHER_WAY, LEAVE, STOP]}])
        if said and STOP.lower() not in said.lower():
            state['rung'] = 0
            return told + f'The person was asked and says: {said}. Go on with that.', False
    return told + 'Stop now and reply with what blocks you.', True
