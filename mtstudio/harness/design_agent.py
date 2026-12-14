"""The design agent: a model that changes a model, on a draft, and hands a person a proposal.

The agent may only call the draft tools (the Studio's own commands) and look things up. Its loop is bounded by a budget of edit steps
and seconds and stops when a person cancels. The harness, not the model, then checks the result:

  * **No regressions.** A requirement that passed before must still pass after. Any that does not is a guard failure, and the run
    ends `failed` with the reason, though its edit script is kept for a person to read.
  * **It must achieve something.** If the brief had a requirement unmet and the change makes none newly pass, the run ends `failed`: a
    harmless but pointless proposal is not worth a person's attention. (A brief that was already satisfied, or has no requirements,
    can still get a proposal, since the task may be about something the requirements do not measure.)
  * **Something changed.** An empty edit script is a failed run, not an empty proposal.
  * **Destructive edits are flagged.** Anything the semantic diff shows as removed (a module, an output) is listed in the proposal,
    because the cheapest way to lower a measurement is to delete what is being measured.
  * **Nothing is saved.** The proposal waits for a person to apply it (runs.apply).

The verdicts that decide all this come from the brief's evaluators on the draft, never from what the model says it did.
"""
from __future__ import annotations

import json
import re
import secrets
import time
from datetime import datetime
from pathlib import Path

from mtstudio.harness import part_spec
from mtstudio.harness import brief as briefs
from mtstudio.harness import allowances, builtin, doc_tools, draft_tools, evaluators, lessons, mt_tools, objective as objectives, part_tools, protected, quotes, runs, skills, tools, units, verification, view_tools  # noqa: F401  (importing registers the tools)
from mtstudio.harness.draft import Draft, fingerprint
from mtstudio.harness.guards import rule_guards
from mtstudio.harness.drawing_draft import COMMANDS as DRAWING_COMMANDS, open_draft
from mtstudio.harness.model_answerer import _trim

TOOLS = ['draft.try_input', 'draft.try_parameter', 'draft.set_input', 'draft.set_parameter', 'draft.insert', 'draft.apply', 'draft.undo', 'draft.state', 'draft.verify', 'draft.measure', 'eval.list', 'mt.describe_class', 'mt.find_class', 'mt.find_usage', 'mt.grammar', 'doc.lookup', 'doc.cite', 'doc.bind', 'project.rules', 'table.read', 'plane.side', 'drawing.features', 'sketch.solve', 'skill.list', 'skill.read', 'spec.read',
         'view.look', 'view.move', 'view.pick']   # look at the draft (skill check-by-looking): the facts as the result, the picture as an image
AGENT_COMMANDS = {'module.insert', 'module.edit', 'module.rename', 'module.delete', 'module.suppress', 'module.unsuppress', 'parameter.add', 'parameter.edit', 'parameter.set', 'parameter.delete', 'sketch.commit', 'output.remove'}
EDITS = {'draft.set_input', 'draft.set_parameter', 'draft.insert', 'draft.apply', 'part.sketch', 'part.extrude', 'part.cut', 'part.join', 'part.offset_plane'}   # the one-step part tools change the draft too: they count toward the budget, reset the idle count and trigger the brief check
SAFE_TOOLS = ['draft.try_input', 'draft.try_parameter', 'draft.set_input', 'draft.set_parameter', 'draft.undo', 'draft.state', 'draft.verify', 'draft.measure', 'eval.list', 'project.rules']   # a closed list of moves: no new modules, no other commands
SAFE_COMMANDS = {'module.edit', 'parameter.set'}
CREATE_SKILL_READS = 3   # skill_read calls a create run may make: round 1 spent 14 of 57 calls re-reading skills before building
CREATE_SKILL_CAP = 8000   # a part from nothing: the method and one example, so the model builds instead of reading (eval round 1, 2026-12-07)
SKILL_CAP = 14000   # characters of skill text the opening message may carry: the best match's body and first example, then the skills it uses while they fit;
                    # the rest is loaded when asked for (skill_read, its references), as Anthropic's Agent Skills load in levels
SAFE_SYSTEM = """You are a design agent in MT Studio. You change a draft of an MT model that is never saved, to do the task and meet the project's requirements. A person reviews what you did before anything reaches the real model.

You have a short list of moves, and they are enough:
1. draft_state shows the modules and parameters. A size or value written inside a module is changed with draft_set_input (module, input, value); a named model parameter with draft_set_parameter (name, value). Values carry units: 80 mm, 45 deg.
2. Before you change anything, try it: draft_try_input and draft_try_parameter say what a change would do to every requirement and keep nothing. Keep a change (make it with draft_set_input or draft_set_parameter) only when the try says it improves something and breaks nothing.
3. Never make a requirement that passes fail. Some values are protected by a person: leave them, and say so if the task needs them.
4. Stop as soon as every must requirement passes. If no move helps, say so and stop; do not force it.
5. When finished, reply in a few sentences: what you changed and why."""

CREATE_TOOLS = ['part.sketch', 'part.extrude', 'part.cut', 'part.join', 'part.offset_plane', 'part.probe', 'draft.insert', 'draft.set_input', 'draft.apply', 'draft.undo', 'draft.state', 'draft.verify', 'draft.measure', 'mt.find_usage',
                'sketch.solve', 'mt.describe_class', 'mt.find_class', 'mt.grammar', 'skill.list', 'skill.read', 'spec.read']   # a part from nothing: the one-step part tools first, fewer choices (the create benchmark)
CREATE_SYSTEM = """You are a design agent in MT Studio. You build a part from nothing in a draft that is never saved, to meet the project's requirements. A person reviews what you did before anything reaches the real model.

Build it in this order, one call each:
1. part_sketch: a sketch on a plane (XY, XZ or YZ, or one you made with part_offset_plane), with its statements, for example ["point c 0 0", "rectangle r centre c 100mm 60mm", "circle hole c 10mm"]. Write sizes with units. The answer says whether the outline closes.
2. part_extrude: the sketch into a body (way normal, reverse or both). part_cut: a sketch cut out of a body (through, or to a depth).
3. part_join: bodies that touch or overlap into one, the main body first.
4. draft_measure with geometry.mass, or draft_verify, to check the size and volume against the requirements. Fix a wrong size with draft_set_input on the sketch or the extrude.
5. The requirements check only the overall size, the hole count and one body: a solid block or a hole drilled the wrong way passes them. So check the part against the task itself with part_probe: for each feature the task states, a point that must be solid and one that must be empty, and each hole's axis and place. Fix what does not hold.

Rules: use only these tools; if a call is refused, its hint gives a correct example: copy it. Read the skill in this message for the sketch statements (rectangle, circle, line, arc, tangent, fillet, slot). Stop when every must requirement passes and the part_probe check holds, and reply in a few sentences with what you built and what you checked; if you cannot, say what blocks you."""
CREATE_SKILL_RULE = """

A skill for this kind of part is in the task message, and it decides how the part is built: follow its method, its feature order and its worked example. The order above is only for the parts it fits (an outline extruded, cut and joined). Where the skill names a class the part tools do not make (RevolveProfile for a turned part, Sweep or LoftSketches, IsoHoleSeries and HoleWizard for holes, BaseFlange and EdgeFlange for sheet metal, StructuralMember for a frame, Component, JointOrigin and OriginJoint for an assembly), insert it with draft_insert: read its inputs once with mt_describe_class (or a real use with mt_find_usage), then insert it, copying the worked example's lines. Sketches can still be made with part_sketch. Do not read more than the classes you need: make the first feature within your first few calls, then check it."""
VALIDATE = ('The draft now meets the brief, but the brief checks only the overall size, the number of holes and one body. Before you stop, check the part against the task, '
            'feature by feature (the check-against-description skill):\n'
            '1. List every feature the task states, with where it is: each block, wall, step, slot, gusset and hole.\n'
            '2. For each, pick a point that must be solid and a point next to it that must be empty, in mm (the middle of a wall; just past its end; the middle of a hole).\n'
            '3. Call part_probe once with all the points. Compare each hole in its answer (diameter, axis x/y/z, axis_through_mm) with the task.\n'
            '4. If anything does not hold, fix it with the part tools and probe again. If everything holds, reply with a short summary that lists the checks you made.')
DRAWING_TOOLS = ['draft.apply', 'draft.undo', 'draft.state', 'draft.verify', 'draft.measure', 'eval.list', 'drawing.features', 'project.rules']   # a drawing is edited with its own commands: no MT classes to look up
DRAWING_SYSTEM = """You are a design agent in MT Studio working on a drawing sheet, not on a 3D model. You change a draft of the drawing that is never saved, and a person reviews what you did before anything reaches the real drawing.

Rules:
1. Change the drawing only with draft_apply and its three commands: sheet.set {key, value} for a layout setting, views.add {statement} for a view, section, detail, auxiliary or broken view, and views.remove {id}. draft_state shows the sheet and its views.
2. After every change measure with draft_measure: drawing.layout (the score: lower is cleaner) and drawing.redraw (every feature of the part must stay sized and shown: its `missing` count must stay 0).
3. Prefer the smallest change first: a sheet setting (size, scale, spacing) before adding or removing views.
4. Dimension values, tolerances, notes and the status are not yours to change and cannot be reached. Never try to release the drawing.
5. If you cannot improve the sheet without losing a dimension, say so and stop.
6. When finished, reply in a few sentences: what you changed and why."""
SYSTEM = """You are a design agent in MT Studio. You change an MT model in a draft that is never saved, to do the task and to meet the project's requirements. A person reviews what you did before anything reaches the real model.

Rules:
1. Change the model only with the draft tools. Values are MT expressions with units, for example 80 mm, 45 deg, inputs.width.
2. Before changing or adding a class, read its inputs with mt_describe_class. Never guess an input or a class name. Use draft_state to see the module names.
3. A value from a standard or specification comes from doc_lookup, never from memory: set it with the draft tools, then plan its citation with doc_bind (a person applies the plan together with your edit). Some values are protected by a person and a step that touches one is undone: leave them and say so if the task needs them. After a change, check with draft_verify (every requirement) or draft_measure (one measurement). Continue until every must requirement passes, or you cannot make progress.
4. Never make a requirement that passes fail. Do not delete modules to lower a measurement. Do not try to change the requirements.
5. Prefer the smallest change: draft_set_input (a size or value written inside a module) or draft_set_parameter (a named model parameter) before adding modules. draft_apply is for the other commands.
6. If the task cannot be done within the requirements, for example they conflict, stop and say so. Do not force it.
7. Stop as soon as every must requirement passes: reply with your summary and do not try other values. If you are repeating states you already tried, stop and say what blocks you.
8. If the task mentions a standard, a specification, a table or a document, start with doc_find and doc_lookup, take the number from there, and plan its citation with doc_bind.
9. When finished, reply in a few sentences: what you changed and why, and anything you could not do."""


def _empty(draft) -> bool:
    """A model with nothing to change yet: no module but the origin point a new model starts with."""
    rows = [row for row in getattr(draft, 'modules', []) if row.get('class')]
    if getattr(draft, 'parameters', None):   # a model with parameters is a design to change, even before its modules exist
        return False
    return all(row.get('name') == 'origin' and str(row.get('class', '')).endswith('PointXYZ') for row in rows)


def _table(report: dict | None) -> list[dict]:
    if not report:
        return []
    return [{'id': row['id'], 'title': row['title'], 'priority': row['priority'], 'verdict': row['verdict'], 'value': row['value'], 'unit': row['unit'], 'margin': row['margin'],
             'note': str(row.get('note') or '')[:300], 'findings': list(row.get('findings') or [])[:12]}   # where the number comes from: a person can go and look
            for row in report['verdicts']]


def _brief_text(brief: dict, rows: list[dict]) -> str:
    verdict = {row['id']: row for row in rows}
    lines = []
    for item in brief['requirements']:
        now = verdict.get(item['id'], {})
        value = '' if now.get('value') is None else f', now {now["value"]:.6g} {now.get("unit", "")}' if isinstance(now.get('value'), (int, float)) and not isinstance(now.get('value'), bool) else f', now {now.get("value")}'
        limit = briefs_text(item)
        lines.append(f'- {item["id"]} ({item["priority"]}, {item["status"]}): {item["title"]}: {item["quantity"]} {limit}; verdict {now.get("verdict", "not measured")}{value}')
    return '\n'.join(lines) or '(the project has no requirements)'


def briefs_text(item: dict) -> str:
    unit = units.label(item.get('unit', '')) if item.get('unit') else ''
    if item['op'] in {'is_true', 'is_false'}:
        return item['op'].replace('_', ' ')
    if item['op'] == 'between':
        return f'between {item["limit"]:g} and {item["limit_high"]:g} {unit}'.strip()
    return f'{item["op"]} {item["limit"]:g} {unit}'.strip()


class DesignAgent:
    def __init__(self, context: tools.ToolContext, client, *, steps: int = 12, seconds: float = 600.0, skill_choice: str = 'match'):
        self.context, self.client, self.steps, self.seconds = context, client, steps, seconds
        # how the run's skills are chosen: 'match' hands it the skills the task's words fit (a small local model cannot pick well among
        # many), 'model' lists every skill by its description and lets the model read the ones it wants (a capable model, as Claude
        # picks Agent Skills), 'none' offers none (the without-skills arm of tools/skill_evals.py)
        self.skill_choice = skill_choice
        self.skill_reads = 0
        self.skill_led = False   # a matched skill went into the opening (a create run then follows it, CREATE_SKILL_RULE)
        self.tools = TOOLS   # narrowed to the drawing tools when the run turns out to be on a drawing
        self.schemas = tools.schemas(TOOLS, access=('read', 'propose'))
        self.trace: list[dict] = []
        self.seen: list[float] = []   # the numbers the tools returned to the agent: it may quote those
        self.brief: dict = {'requirements': []}
        self.before, self.goal, self.was = None, None, None
        self.edit_limit = steps

    # -- one tool call ----------------------------------------------------------------------------------------------------------
    def _call(self, call: dict, started: float, messages: list, usage: dict) -> None:
        function = call.get('function', {})
        name, arguments = function.get('name', ''), function.get('arguments') or {}
        if isinstance(arguments, str):
            try:
                arguments = json.loads(arguments)
            except ValueError:
                arguments = {}
        resolved = tools.resolve_name(name)
        if resolved in EDITS and usage['edit_steps'] >= self.edit_limit:   # the budget is checked between model turns, so one turn of many calls could pass it: refuse the rest
            envelope = {'tool': resolved, 'ok': False, 'data': None, 'sources': [], 'error': 'The edit step budget is used up.', 'hint': 'Reply now with your summary.', 'suggestions': [], 'args': arguments}
            messages.append({'role': 'tool', 'tool_name': name, 'content': json.dumps({'ok': False, 'error': envelope['error'], 'hint': envelope['hint']})})
            return
        if resolved == 'skill.read' and getattr(self, 'create', False):
            self.skill_reads += 1
        if resolved == 'skill.read' and getattr(self, 'create', False) and self.skill_reads > CREATE_SKILL_READS:
            envelope = {'tool': resolved, 'ok': False, 'data': None, 'sources': [], 'args': arguments, 'seconds': 0.0, 'suggestions': [],
                        'error': f'You have read {CREATE_SKILL_READS} skills already; the one for this task and its worked example are in the first message.',
                        'hint': 'Build now: make the first feature the skill names (part_sketch, or draft_insert with the class), then check it with draft_measure.'}
        elif resolved not in self.tools:   # a model can name any registered tool; it may only use the ones it was offered
            envelope = {'tool': resolved, 'ok': False, 'data': None, 'sources': [], 'error': f'{name} is not one of your tools.', 'hint': 'Your tools: ' + ', '.join(t.replace('.', '_') for t in self.tools) + '.', 'suggestions': [], 'args': arguments, 'seconds': 0.0}
        else:
            envelope = tools.call(resolved, self.context, arguments)
        usage['tool_calls'] += 1
        if envelope['ok'] and len(self.seen) < 4000:
            self.seen += quotes.numbers_in(json.dumps(_trim(envelope['data']), default=str))
        if envelope['tool'] == 'doc.bind' and envelope['ok']:   # a planned citation travels with the proposal: a person applies it together with the edit
            data = envelope['data'] or {}
            plans = self.context.state.setdefault('bindings', [])
            if not any(row['receipt'] == data.get('receipt') and row['element'] == data.get('element') for row in plans):
                plans.append({key: data.get(key) for key in ('receipt', 'element', 'value', 'unit', 'drift', 'suggested_edit', 'created')})
        if envelope['tool'] in EDITS and envelope['ok']:
            usage['edit_steps'] += 1
            self.good_try = None
        data = envelope['data'] if isinstance(envelope.get('data'), dict) else {}
        if envelope['tool'] in {'draft.try_input', 'draft.try_parameter'} and envelope['ok'] and data.get('improves') and not data.get('breaks'):
            self.good_try = (envelope['tool'], dict(arguments))
        picture = None
        if envelope['tool'].startswith('view.') and isinstance(envelope.get('data'), dict) and envelope['data'].get('image'):
            data = dict(envelope['data'])   # the picture goes to the model as an image, not as base64 text in the result
            picture = data.pop('image')
            envelope = {**envelope, 'data': data}
        summary = {key: envelope[key] for key in ('ok', 'error', 'hint', 'suggestions') if envelope.get(key)}
        summary['data'] = _trim(envelope['data'])
        messages.append({'role': 'tool', 'tool_name': name, 'content': json.dumps(summary)})
        if picture and picture.get('base64'):
            for row in messages:   # only the newest picture stays: each one is a large part of a small model's context
                if row.get('role') == 'user' and str(row.get('content', '')).startswith('The picture view_') and row.get('images'):
                    row.pop('images')
            messages.append({'role': 'user', 'content': f'The picture {name} drew (its facts are in the result above).', 'images': [picture['base64']]})
        if len(self.trace) < 80:
            self.trace.append({'t': round(time.monotonic() - started, 1), 'tool': envelope['tool'], 'ok': envelope['ok'],
                               'args': json.dumps(arguments)[:240], 'result': (envelope['error'] if not envelope['ok'] else json.dumps(_trim(envelope['data'])))[:300]})

    # -- the run ----------------------------------------------------------------------------------------------------------------
    def work(self, root, run: dict, job=None) -> dict:
        """Execute a created run: fills in and saves the run record as it goes, and returns it."""
        started, usage = time.monotonic(), run['usage']
        save = lambda message, progress: (run.update(message=message, progress=progress), runs.save(root, run))
        runs.move(run, 'start')
        save('Opening a draft', 0.02)
        draft = None
        try:
            draft = open_draft(root, run['source_path'])
            self.context.state['draft'] = draft
            self.context.state.setdefault('project', run.get('project'))   # skill_list and skill_read find the project's own skills
            safe = run.get('mode') == 'safe' and draft.kind != 'drawing'   # a closed list of moves, for a model that does better with fewer choices
            create = not safe and draft.kind != 'drawing' and (run.get('mode') == 'create' or (run.get('mode') in (None, '') and _empty(draft)))   # a part from nothing
            self.create = create
            self.validate = create   # a part from nothing: when the brief first passes, it is checked against the task before the agent is told to stop
            self.context.state['validated'] = False
            if safe:
                self.tools, self.schemas = SAFE_TOOLS, tools.schemas(SAFE_TOOLS, access=('read', 'propose'))
            elif create:
                self.tools, self.schemas = CREATE_TOOLS, tools.schemas(CREATE_TOOLS, access=('read', 'propose'))
            self.context.state['allowed_commands'] = SAFE_COMMANDS if safe else set(DRAWING_COMMANDS) if draft.kind == 'drawing' else AGENT_COMMANDS   # no unit changes, authorship edits or class extraction from an agent; a drawing only its sheet and views
            self.context.state['protected'] = rules = protected.read(root, run['project'])   # a person's rules: values the agent may read and not change
            self.context.state['allowances'] = pairs = allowances.read(root, run['project'])
            run['base_revision'], run['base_hash'] = fingerprint(draft.base), self._hash(draft.base)
            state = briefs.read(root, run['project'])
            brief = state['brief']
            self.brief = brief
            before = verification.verify_brief(brief, draft.context()) if brief['requirements'] else None
            goal = run.get('objective')
            was = objectives.snapshot(goal, draft.context()) if goal else None   # measured by the harness on the untouched draft
            run['before'] = {'summary': before['summary'], 'verdicts': _table(before)} if before else None
            self.before, self.goal, self.was = before, goal, was   # the baseline the stop rule and the guards compare with: the model as it really was
            carried = self._carry(draft, run)   # only now: a carried step must be judged against the real model, not against itself
            run['evidence'] = {'before': self._record(root, run, before)}
            usage['seconds'] = runs.stamp(started)
            save('Measured the model against the brief', 0.1)
            if draft.kind == 'drawing':
                self.tools, self.schemas = DRAWING_TOOLS, tools.schemas(DRAWING_TOOLS, access=('read', 'propose'))
            opening = self._opening(run, draft, brief, before)   # before the system message: it says whether a skill leads a create run
            system = DRAWING_SYSTEM if draft.kind == 'drawing' else SAFE_SYSTEM if safe else (CREATE_SYSTEM + (CREATE_SKILL_RULE if self.skill_led else '')) if create else SYSTEM
            messages = [{'role': 'system', 'content': system}, {'role': 'user', 'content': opening + self._remembered(root, run) + carried}]
            images = runs.attachment_images(root, run)
            if images:   # a drawing or photo to work from: shown once, with the task (a model without vision ignores it)
                messages[1]['images'] = images
                messages[1]['content'] += '\n\nAttached: ' +', '.join(run['attachments']) + ('. It is the drawing the part spec below was read from: the spec\'s numbers are the ones a person checked.' if run.get('spec')
                                          else '. Read every dimension from the image; take the sizes in it as millimetres unless it says otherwise.')
            messages[1]['content'] += self._spec(root, run)
            summary = self._loop(root, run, messages, started, usage, job, save)
            self.check_and_propose(root, run, draft, summary, save)
        except _Stopped as stopped:
            runs.move(run, 'cancel' if stopped.kind == 'cancel' else 'budget')
            run.update(trace=self.trace, summary='Stopped: ' + stopped.reason, **self._kept(draft))   # what it got to is kept, so it can be continued
            save('Stopped: ' + stopped.reason, run['progress'])
        except Exception as error:   # a model that is unreachable or a crash must leave a failed run, not a stuck one
            if run['status'] in {'running', 'checking'}:
                runs.move(run, 'error' if run['status'] == 'running' else 'give_up')
            run.update(trace=self.trace, message=f'{type(error).__name__}: {error}'[:300], **self._kept(draft))
            runs.save(root, run)
        usage['seconds'] = runs.stamp(started)
        return runs.save(root, run)

    def check_and_propose(self, root, run: dict, draft, summary: str, save) -> None:
        """The harness's own checks on what an agent did, then the run moves to proposed (a person reviews it) or failed (it says why).
        Used for Studio's own agents and for outside agents over MCP alike (outside_agent.submit), so both meet the same guards.
        Expects run in `running`, and on self: brief, before, goal, was, seen, trace, and the context's protected and allowances rules."""
        brief, before, goal, was = self.brief, self.before, self.goal, self.was
        rules, pairs = self.context.state.get('protected'), self.context.state.get('allowances')
        runs.move(run, 'propose')
        save('Checking the result', 0.9)
        after = verification.verify_brief(brief, draft.context()) if brief['requirements'] and draft.script else before
        sheet = self._sheet(draft) if draft.kind == 'drawing' and draft.script else None   # what a person needs beside Apply: does the redraw test pass, and how crowded is it
        guards = self._guards(draft, before, after)
        guards.extend(self._traced(summary, draft, brief, before, after, self.seen))   # every number the agent wrote is one the harness can vouch for
        if goal and draft.script:
            guards.extend(objectives.check(goal, was, objectives.snapshot(goal, draft.context())))
        if draft.script:   # a person's rules on the proposal as a whole (the same check the Chat's changes meet: harness/guards.py)
            try:
                remembered = lessons.read(root, run['project'])
            except ValueError:
                remembered = []
            guards.extend(rule_guards(draft.diff(), rules=rules, pairs=pairs, remembered=remembered))
        if after is not before:
            run.setdefault('evidence', {})['after'] = self._record(root, run, after)
        bindings = list(self.context.state.get('bindings', []))
        guards.extend(self._binding_guards(bindings, draft))
        run.update(sheet=sheet, bindings=bindings, script=[{k: step[k] for k in ('command', 'params', 'summary')} for step in draft.script], diff=draft.diff() if draft.script else None,
                   after={'summary': after['summary'], 'verdicts': _table(after)} if after else None, guards=guards, summary=summary, trace=self.trace)
        failures = [row for row in guards if row['level'] == 'fail']
        run['ok'] = not failures
        if run['ok']:
            runs.move(run, 'pass')
            save('Ready for a person to review', 1.0)
        else:
            runs.move(run, 'give_up', note=failures[0]['message'])
            save(f'Not proposed: {failures[0]["message"]}', 1.0)

    @staticmethod
    def _record(root, run: dict, report: dict | None):
        """Write a verification into the project's ledger under this run, so a person can trace a verdict to the measurement behind it."""
        from mtstudio.harness import ledger
        if not report:
            return None
        try:
            return ledger.record_report(root, run['project'], report, run=run['id'])
        except (ValueError, OSError) as error:   # a full or unwritable ledger must not lose the agent's work
            return {'error': str(error)}

    @staticmethod
    def _hash(source: str) -> str:
        from mtstudio.language.mt_source_document import content_hash
        return content_hash(source)

    @staticmethod
    def _sheet(draft) -> dict | None:
        """The redraw test and layout score of the drawing as proposed, measured by the harness on the draft."""
        try:
            context = draft.context()
            rows = {f'{ev}.{row["quantity"]}': row for ev in ('drawing.redraw', 'drawing.layout') for row in evaluators.run(ev, context, {})}
            redraw = rows['drawing.redraw.redraw_passed']
            return {'redraw_passed': redraw['value'], 'redraw_note': redraw.get('note') or '', 'missing': rows['drawing.redraw.missing']['value'], 'unchecked': rows['drawing.redraw.unchecked']['value'],
                    'layout_score': rows['drawing.layout.score']['value'], 'layout_note': rows['drawing.layout.score'].get('note') or ''}
        except Exception:   # the proposal is still shown: the numbers are an aid
            return None

    @staticmethod
    def _kept(draft) -> dict:
        return {'script': [{k: step[k] for k in ('command', 'params', 'summary')} for step in draft.script]} if draft is not None else {}

    def _carry(self, draft: Draft, run: dict) -> str:
        """Replay the steps of the run this one continues onto the fresh draft, and tell the agent what is already there. Each step goes through the same gates as the agent's own:
        the commands this run may use, and the person's protected values (which may have changed since the earlier run)."""
        seed = run.get('seed') or []
        if not seed:
            return ''
        allowed, rules = self.context.state.get('allowed_commands'), self.context.state.get('protected')
        done, failed = [], []
        for step in seed:
            label = step['summary'] or step['command']
            if allowed is not None and step['command'] not in allowed:
                failed.append(f'{label}: {step["command"]} is not available to this run')
                continue
            try:
                draft.apply(step['command'], step.get('params'))
            except ValueError as error:
                failed.append(f'{label}: {error}')
                continue
            found = protected.violations(draft.diff(), rules) if rules else []
            if found:
                draft.undo()
                failed.append(f'{label}: {protected.message(found)}')
                continue
            done.append(label)
        run['carried'] = {'from': run.get('parent'), 'applied': len(done), 'failed': failed}
        text = f'\n\nThis continues run {run.get("parent")}, which stopped before it finished. Its steps are already in the draft: ' + '; '.join(done[:12]) + '.'
        if failed:
            text += ' These earlier steps no longer applied: ' + '; '.join(failed[:4]) + '.'
        return text + ' Check where the draft stands with draft_verify, then carry on. Do not start over.'

    @staticmethod
    def _remembered(root, run: dict) -> str:
        try:
            return lessons.prompt(lessons.read(root, run['project']))
        except ValueError:   # a damaged lessons file must not stop an agent working
            return ''

    def _opening(self, run: dict, draft: Draft, brief: dict, before: dict | None) -> str:
        if getattr(draft, 'kind', 'model') == 'drawing':
            aim = run.get('objective')
            goal = '' if not aim else f'\n\nObjective: make {aim["improve"]["evaluator"]}.{aim["improve"]["quantity"]} {aim["improve"]["goal"]}; the harness measures it before and after.'
            return (f'Task: {run["task"]}{goal}\n\nThis is a drawing, not a model: {run["source_path"]}\n\n{draft.description()}\n\nYour commands (draft_apply): sheet.set {{key, value}}, views.add {{statement}}, views.remove {{id}}. '
                    f'Forms of a view statement: ' + '; '.join(__import__('mtstudio.harness.drawing_draft', fromlist=['FORMS']).FORMS) + f'. Check with draft_measure drawing.layout and drawing.redraw. You have {run["budget"]["steps"]} edit steps. Dimension values, tolerances, notes and the status are not yours to change.')
        parameters = '\n'.join(f'- {row["name"]} ({row["type"]}) = {row["default"]}' for row in draft.parameters) or '(none)'
        modules = '\n'.join(f'- {row["name"]}: {row["class"]}' for row in draft.modules) or '(none)'
        aim = run.get('objective')
        held = ', '.join(f'{row["evaluator"]}.{row["quantity"]}' for row in aim['hold']) if aim else ''
        goal = '' if not aim else (f'\n\nObjective: make {aim["improve"]["evaluator"]}.{aim["improve"]["quantity"]} {aim["improve"]["goal"]}, and do not let {held or "anything else"} get worse. The harness measures both before and after.')
        document = None if run.get('spec') else re.search(r'\b(standard(?!\s+(?:planes?|library)\b)|specification|spec|table|iso|din|clause|datasheet|document)\b', run['task'], re.I)   # "standard planes" is geometry, not a document
        goal += '\n\nThe task points at a document or standard: start with doc_find and doc_lookup, take the number from there, and plan its citation with doc_bind.' if document else ''
        goal += f'\n\nThis is one of several variants of the same task, each tried from a different angle. Your angle: {run["angle"]}.' if run.get('angle') else ''
        return (f'Task: {run["task"]}{goal}\n\nModel: {run["source_path"]}\n\nParameters:\n{parameters}\n\nModules:\n{modules}\n\nRequirements and where the model stands now:\n'
                f'{_brief_text(brief, _table(before))}{self._skills(run)}\n\nYou have {run["budget"]["steps"]} edit steps. Start by reading what you need, then change the draft.')

    @staticmethod
    def _spec(root, run: dict) -> str:
        """With a part spec: the features to build, in order, and the volume the part should have after each one, so the agent checks each
        step against the spec instead of finding a wrong size only at the end."""
        if not run.get('spec'):
            return ''
        stored = part_spec.read(root, run['project'])
        if not stored:
            return '\n\nThe run was asked to build from the part spec, but the project has none.'
        found = stored.get('check') or {}
        text = part_spec.as_text(stored, found.get('geometry'))
        unresolved = ('\n\nThe spec still has issues nobody has resolved: ' + '; '.join(found['issues'])) if found.get('issues') else ''
        return ('\n\n' + text + '\n\nBuild one feature at a time, in this order: a sketch on the named standard plane (a is the sketch\'s first axis, b its second), '
                'then an extrude for add or an extrude cut for cut, joined to or cut from the part so far. After each feature measure the volume with draft_measure '
                'geometry.mass and compare it with the volume after that feature above; fix a mismatch before the next feature. A note is something the spec could not '
                'write as a prism: build it as the note says.' + unresolved)

    def _skills(self, run: dict) -> str:
        """The skills for the task, loaded in levels. With skill_choice 'match' (the default): the skills that fit the task, named, the best
        one's how-to and first worked example inline (a small model gets the example without searching), the skills it uses while they fit
        SKILL_CAP, and the names of its reference files to read when needed. With 'model': every skill's name and description, for the
        model to read the ones it wants. Empty when no skill fits, with 'none', or when the run was not offered the skill tools."""
        if 'skill.read' not in self.tools or self.skill_choice == 'none':
            return ''
        try:
            found, _ = skills.discover(self.context.root, self.context.state.get('project') or run.get('project'))
        except OSError:   # an unreadable skills folder must not stop an agent working
            return ''
        if self.skill_choice == 'model':
            return ('\n\nSkills you can read (skill_read with the name; its reference files with reference=...): choose the ones this task '
                    'needs from what each says it is for, read them before you write MT, and copy their worked examples:\n' + skills.catalog(found))
        picked = [skill for skill, _ in skills.match(run.get('task') or '', found)]
        if not picked:
            return ''
        best, room, parts = picked[0], (CREATE_SKILL_CAP if getattr(self, 'create', False) else SKILL_CAP), []
        self.skill_led = True
        names = '; '.join(f'{skill.name} ({skill.description.rstrip(".")})' for skill in picked)

        def add(text: str) -> bool:
            nonlocal room
            if len(text) > room:
                return False
            parts.append(text)
            room -= len(text)
            return True

        add(f'\n\n--- Skill {best.name} ---\n')
        for section in re.split(r'\n(?=#{1,3} )', best.body.strip()):
            if not add(section.strip() + '\n\n'):
                break
        if best.examples:
            example = skills.best_example(best, run.get('task') or '')   # the example nearest the task (a duct task gets the duct)
            add(f'--- Worked example {best.name}/examples/{example.name} (it builds; its volume is {example.volume_mm3:g} mm3) ---\n{example.text().strip()}\n')
        used_named = []   # skills it uses that did not go in whole: the model reads them with skill_read
        for name in best.uses:   # in the order the skill lists them: the first is the one a task needs most (part-modelling: the sketch syntax)
            skill = found.get(name)
            if skill is None:
                continue
            whole = add(f'\n--- Skill {skill.name} (used by {best.name}) ---\n')
            for section in re.split(r'\n(?=#{1,3} )', skill.body.strip()):   # section by section: the syntax a task needs is in its sections
                whole = add(section.strip() + '\n\n') and whole
            if not whole:
                used_named.append(skill.name)
        notes = []
        if best.references:
            notes.append(f'{best.name} has reference files for detail: {", ".join(best.references)} (skill_read {best.name} with reference=<name>).')
        if used_named:
            notes.append(f'It also uses {", ".join(used_named)} (not all of it is below): read them with skill_read.')
        left = [skill.name for skill in picked[1:] if skill.name not in best.uses]
        notes.append(f'Read {", ".join(left)}, or the other examples, with skill_read.' if left else 'Read its other examples with skill_read.')
        return (f'\n\nSkills for this task: {names}. The best match, {best.name}, is below with a worked example that builds. ' + ' '.join(notes)
                + ''.join(parts).rstrip())

    def _loop(self, root, run, messages, started, usage, job, save) -> str:
        budget, final = run['budget'], ''
        max_calls = budget['steps'] * 4 + 8
        closing, visited, strikes, idle, warned, nudged = False, {}, 0, 0, False, False
        while True:
            if job is not None and job.cancelled:
                raise _Stopped('cancel', 'a person cancelled it')
            if time.monotonic() - started > min(budget['seconds'], self.seconds):
                raise _Stopped('budget', 'the time budget was used up')
            if usage['edit_steps'] >= budget['steps'] or usage['tool_calls'] >= max_calls:
                final = final or 'The step budget was used up.'
                return final
            message = self.client.chat(messages, self.schemas)
            messages.append({k: v for k, v in message.items() if k in {'role', 'content', 'tool_calls'}})
            calls = message.get('tool_calls') or []
            final = (message.get('content') or '').strip() or final
            if not calls:
                if usage['edit_steps'] == 0 and not nudged and not closing:   # it says it is done and the draft is as it was (a small model reads "this would pass" as "I did it")
                    nudged = True
                    messages.append({'role': 'user', 'content': self._unkept()})
                    continue
                return final
            if closing:   # told to stop and asked for another tool anyway: nothing more is run; it is asked once more for its summary, then its last words stand
                strikes += 1
                if strikes > 1:
                    return final
                messages.append({'role': 'user', 'content': 'No more tools. Reply with your short summary now.'})
                continue
            before_edits = usage['edit_steps']
            for call in calls:
                self._call(call, started, messages, usage)
            idle = 0 if usage['edit_steps'] > before_edits else idle + len(calls)   # calls since the last edit: reading and measuring without ever changing anything
            if usage['edit_steps'] > before_edits:
                closing = self._should_stop(run, messages, visited)
            elif idle >= 30:
                messages.append({'role': 'user', 'content': 'You have looked things up many times and changed nothing. Stop now and reply with what blocks you.'})
                closing = True
            elif idle >= 14 and not warned:
                warned = True
                messages.append({'role': 'user', 'content': f'You have made {idle} calls without editing the draft. You have what you need: make an edit now, or say plainly that it cannot be done.'})
            usage['seconds'] = runs.stamp(started)
            fraction = max(usage['edit_steps'] / max(budget['steps'], 1), usage['seconds'] / max(budget['seconds'], 1))
            last = self.trace[-1]['tool'].replace('.', '_') if self.trace else ''
            save(f'Working: {usage["edit_steps"]} edit(s), {usage["tool_calls"]} tool call(s)' + (f'; last {last}' if last else ''), min(0.85, 0.1 + 0.75 * fraction))

    def _unkept(self) -> str:
        """What to say to an agent that finished without changing the draft. A try (`draft.try_*`) and a reading keep nothing. When a try said it improves and
        breaks nothing, the exact call that keeps it is given: a small model will not work that out from a description."""
        keep = {'draft.try_input': 'draft_set_input', 'draft.try_parameter': 'draft_set_parameter'}
        good = getattr(self, 'good_try', None)
        if good:
            arguments = ', '.join(f'{key}={value!r}' for key, value in good[1].items())
            return f'The draft has not been changed: a try keeps nothing. That try improved the model and broke nothing, so keep it by calling {keep[good[0]]}({arguments}) now, then reply.'
        return 'The draft has not been changed: reading, measuring and trying keep nothing. Change it with draft_set_input or draft_set_parameter (see the Modules and Parameters above for the exact names), or say plainly that it cannot be done.'

    def _should_stop(self, run: dict, messages: list, visited: dict) -> bool:
        """After an edit: would the guards pass this draft now, or is the agent going round in circles? If so, tell it to stop and report.
        "Pass" is what the harness will check at the end: every must requirement met, nothing that passed before broken, and the run's objective improved with
        its held measurements held. Measured by the harness on the draft, never taken from the agent."""
        draft = self.context.state.get('draft')
        if draft is None:
            return False
        visited[draft.revision] = visited.get(draft.revision, 0) + 1
        circling = visited[draft.revision] >= 2   # the same text of the model again: it undid its own work
        satisfied = False
        if (self.brief.get('requirements') or self.goal) and not circling:
            try:
                report = verification.verify_brief(self.brief, draft.context()) if self.brief.get('requirements') else None
                musts = [row for row in (report or {'verdicts': []})['verdicts'] if row.get('priority') == 'must']
                ok = all(row['verdict'] in {'pass', 'waived', 'not_applicable'} for row in musts)
                if ok and report is not None and self.before is not None:
                    ok = not [row for row in self._guards(draft, self.before, report) if row['level'] == 'fail']
                if ok and self.goal:
                    ok = not [row for row in objectives.check(self.goal, self.was, objectives.snapshot(self.goal, draft.context())) if row['level'] == 'fail']
                satisfied = ok and (bool(musts) or bool(self.goal))
            except Exception:   # a measurement that cannot be made is not a reason to stop
                satisfied = False
        if satisfied and getattr(self, 'validate', False) and not self.context.state.get('validated'):
            # the brief of a part from nothing holds only the box, the hole count and one body (create bench 2026-12-07: a solid block passed for an
            # L-bracket and a hole drilled top to bottom for one that runs front to back, and the agent was told to stop). Once, it checks the part
            # against the task; then a passing brief stops it as before.
            self.context.state['validated'] = True
            self.context.state['brief_passed_source'] = getattr(draft, 'source', None)   # the part as it stood: the bench grades it, to show what the check changed
            messages.append({'role': 'user', 'content': VALIDATE})
            return False
        if satisfied:
            messages.append({'role': 'user', 'content': 'The harness measured your draft: it meets the brief and the objective, and nothing that passed before is broken. Stop editing. Reply with a short summary of what you changed and why.'})
        elif circling:
            messages.append({'role': 'user', 'content': 'You are back at a state you already tried. Stop editing now. Reply with what you changed, and what blocks you if the requirements are not met.'})
        return satisfied or circling

    # -- the checks the harness enforces ----------------------------------------------------------------------------------------
    @staticmethod
    def _binding_guards(bindings: list[dict], draft: Draft) -> list[dict]:
        """A planned citation must be for a parameter the draft actually set to that value; otherwise the document would cite one number and the model use another."""
        guards = []
        for plan in bindings:
            name = str(plan['element']).partition('.')[2]
            row = next((item for item in draft.parameters if item['name'] == name), None)
            have = quotes.numbers_in(str(row['default'])) if row else []
            cited = (plan.get('value') or {}).get('value')
            if cited is not None and not any(quotes._close(number, cited) or quotes._close(number * 1e-3, cited) or quotes._close(number, cited * 1e3) for number in have):
                guards.append({'level': 'warn', 'code': 'binding-differs', 'message': f'The plan cites {plan["receipt"]} for {plan["element"]} ({cited:g}), but the draft has {name} = {row["default"] if row else "(not set)"}. A person should check which is meant.'})
        return guards

    @staticmethod
    def _traced(summary: str, draft: Draft, brief: dict, before: dict | None, after: dict | None, seen: list | None = None) -> list[dict]:
        """A warning for every number in the agent's own words that matches no measured, specified or changed value: nothing it writes is a number nobody can trace."""
        if not summary or not draft.script:
            return []
        known: list = []
        for report in (before, after):
            for row in (report or {}).get('verdicts', []):
                known += [row.get('value'), row.get('margin')]
        for item in brief.get('requirements', []):
            known += [item.get('limit'), item.get('limit_high')]
        text = json.dumps([step['params'] for step in draft.script], default=str) + ' ' + json.dumps(draft.diff(), default=str) + ' ' + ' '.join(f'{row["name"]} {row["default"]}' for row in draft.parameters)
        known += quotes.numbers_in(text) + [number for number in (seen or []) if not (abs(number) < 100 and float(number).is_integer())]   # and what a tool showed it, but not small whole numbers (counts, indices) that would match any chance
        loose = quotes.untraced_numbers(summary, known)
        if not loose:
            return []
        shown = ', '.join(f'{number:g}' for number in loose[:6])
        return [{'level': 'warn', 'code': 'untraced-numbers', 'message': f'The agent wrote numbers that match no measurement, requirement or edit: {shown}. Check them before relying on its explanation.'}]

    @staticmethod
    def _guards(draft: Draft, before: dict | None, after: dict | None) -> list[dict]:
        guards = []
        if not draft.script or draft.source == draft.base:
            return [{'level': 'fail', 'code': 'no-change', 'message': 'The agent changed nothing.' if not draft.script else 'The agent\'s steps cancel out: the model is exactly as it was.'}]
        if before and after:
            was = {row['id']: row for row in before['verdicts']}
            for row in after['verdicts']:
                prior = was.get(row['id'])
                if prior and row['verdict'] == 'not_applicable' and prior['verdict'] != 'not_applicable':   # an edit that makes a requirement stop applying has not met it: only a person decides that
                    guards.append({'level': 'fail', 'code': 'condition-flipped', 'requirement': row['id'], 'message': f'{row["id"]} ({row["title"]}) was {prior["verdict"]} and now does not apply: {row["note"]} Changing what a requirement applies to is a person\'s decision.'})
                elif prior and prior['verdict'] == 'pass' and row['verdict'] != 'pass':
                    guards.append({'level': 'fail', 'code': 'regression', 'requirement': row['id'], 'message': f'{row["id"]} ({row["title"]}) passed before and is now {row["verdict"]}.'})
            improved = [row['id'] for row in after['verdicts'] if was.get(row['id']) and was[row['id']]['verdict'] != 'pass' and row['verdict'] == 'pass']
            if improved:
                guards.append({'level': 'info', 'code': 'improved', 'message': 'Now passing: ' + ', '.join(improved) + '.'})
            elif before['summary']['overall'] in {'blocked', 'at_risk'}:   # the brief had something unmet and the change fixed none of it: not worth a person's review
                guards.append({'level': 'fail', 'code': 'not-met', 'message': 'No requirement newly passes, so this change does not do what the brief needs.'})
        diff = draft.diff()
        removed = [row['symbol'] for row in diff.get('removed', [])]
        if removed:
            guards.append({'level': 'warn', 'code': 'removes', 'message': 'This removes: ' + ', '.join(removed[:6]) + ('…' if len(removed) > 6 else '') + '. Check that nothing needed was deleted.'})
        return guards


class _Stopped(Exception):
    def __init__(self, kind: str, reason: str):
        super().__init__(reason)
        self.kind, self.reason = kind, reason


TRANSPORT = ('OSError', 'URLError', 'TimeoutError', 'ConnectionError', 'HTTPError', 'RemoteDisconnected', 'ReadTimeout', 'ConnectTimeout', 'timeout')   # a model that could not be reached or went away


def carryable(run: dict) -> bool:
    """Are a stopped run's steps worth keeping? Not when its own result failed a check (it broke a requirement, missed its objective, touched a protected value):
    those steps would be carried into the next run as if they were good."""
    return not any(row['level'] == 'fail' and row['code'] != 'no-change' for row in run.get('guards', []))


def should_escalate(run: dict) -> bool:
    """Should a bigger model take over a run that ended without a proposal? Yes when it ran out of budget, lost its model, or its own result failed the checks.
    No when a person cancelled it, when a protected value stopped it (a bigger model would be refused the same way), or when the harness itself failed (a
    damaged rules file would fail the same way again)."""
    if run['status'] not in {'failed', 'cancelled'}:
        return False
    events = [row['event'] for row in run.get('history', [])]
    if 'cancel' in events[-2:]:
        return False   # a person stopped it
    if any(row['code'] == 'protected' for row in run.get('guards', [])):
        return False
    if any('is protected by the rule' in str(row.get('result', '')) for row in run.get('trace', [])):
        return False   # its steps were undone by a protected value, and the run that follows would be undone the same way
    if events and events[-1] == 'error':
        return str(run.get('message', '')).startswith(TRANSPORT)
    return True


def start_variants(root, project: str, *, source_path: str, task: str, client, model: str, count: int = 3, budget: dict | None = None, objective: dict | None = None, mode: str = '', manager=None) -> list[dict]:
    """Ask for `count` (2 or 3) variants of one task: one run per angle, worked one after the other in a single background job (they share the model, so only one can work on it at a time)."""
    from mtstudio.harness import variants
    from mtstudio.harness.jobs import MANAGER
    count = max(2, min(int(count), variants.MAX_VARIANTS))
    key = f'{project}:{(Path(root).resolve() / source_path).resolve()}'.lower()
    group = f'g{datetime.now().strftime("%Y%m%d-%H%M%S")}-{secrets.token_hex(2)[:3]}'
    members = [runs.create(root, project, source_path=source_path, task=task, model=model, budget=budget, objective=objective, group=group, variant=number, angle=variants.angle_for(number), mode=mode) for number in range(1, count + 1)]

    def work(job):
        for member in members:
            if job.cancelled:
                runs.move(member, 'cancel')
                member['message'] = 'Cancelled before it started'
                runs.save(root, member)
                continue
            DesignAgent(tools.ToolContext(root, project=project, allow=('read', 'propose')), client, steps=member['budget']['steps'], seconds=member['budget']['seconds']).work(root, member, job)
        return {'group': group, 'runs': [member['id'] for member in members]}
    try:
        job = (manager or MANAGER).submit('agent-variants', f'Variants {group}', work, exclusive_key=key)
    except ValueError:
        for member in members:
            runs._path(root, project, member['id']).unlink(missing_ok=True)
        raise
    for member in members:
        member['job'] = job.id
        runs.save(root, member)
    return members


def skill_choice_for(model: str) -> str:
    """How a run's skills are chosen for this model: a hosted frontier model (Claude and the like) reads every skill's description and
    picks, as Agent Skills are meant to be used; a local model is handed the skills the task's words fit."""
    name = str(model or '').lower().split('/')[-1]
    return 'model' if name.startswith(('claude', 'gpt-4', 'gpt-5', 'o3', 'o4', 'gemini')) else 'match'


def start(root, project: str, *, source_path: str, task: str, client, model: str, budget: dict | None = None, objective: dict | None = None, parent: str = '', seed: list | None = None, ladder: list | None = None, mode: str = '', manager=None, attachments: list | None = None, spec: bool = False, agent: str = '') -> dict:
    """Create a run and work on it in the background. Returns the queued run; poll `runs.read` for its progress.

    With a `ladder` of further (client, model) pairs, a run that ends without a proposal for a reason a bigger model could fix (see should_escalate) is continued on the next
    one, in the same background job, from the steps it got to (or from the start when it broke a requirement). Each attempt is its own run, linked to the one before."""
    from mtstudio.harness.jobs import MANAGER
    run = runs.create(root, project, source_path=source_path, task=task, model=model, budget=budget, objective=objective, parent=parent, seed=seed, mode=mode, attachments=attachments, spec=spec, agent=agent)
    agent = DesignAgent(tools.ToolContext(root, project=project, allow=('read', 'propose')), client, steps=run['budget']['steps'], seconds=run['budget']['seconds'],
                        skill_choice=skill_choice_for(model))
    key = f'{project}:{(Path(root).resolve() / source_path).resolve()}'.lower()   # the same model under another spelling is still the same model

    deadline = time.monotonic() + 2 * run['budget']['seconds']   # at most twice the first budget, however many rungs

    def work(job):
        done = agent.work(root, run, job)
        for next_client, next_model in (ladder or []):
            if job.cancelled or not should_escalate(done):
                break
            remaining = deadline - time.monotonic()
            if remaining < 30:   # the whole chain has a time limit, not each rung
                break
            rung = {**done['budget'], 'seconds': int(min(done['budget']['seconds'], remaining))}
            following = runs.create(root, project, source_path=source_path, task=task, model=next_model, budget=rung, objective=objective, parent=done['id'], seed=done.get('script') if carryable(done) else None, mode=mode, attachments=attachments, spec=spec)
            following['job'] = job.id
            runs.save(root, following)
            done['continued_by'] = following['id']
            runs.save(root, done)
            done = DesignAgent(tools.ToolContext(root, project=project, allow=('read', 'propose')), next_client, steps=following['budget']['steps'], seconds=following['budget']['seconds'],
                               skill_choice=skill_choice_for(next_model)).work(root, following, job)
        return done
    try:
        job = (manager or MANAGER).submit('agent-run', f'Agent run {run["id"]}', work, exclusive_key=key)
    except ValueError:   # another run is already working on this model: this one never started, so leave no queued run behind
        runs._path(root, project, run['id']).unlink(missing_ok=True)
        raise
    run['job'] = job.id
    runs.save(root, run)   # the job id is kept in the file so a person can cancel from another page
    return run
