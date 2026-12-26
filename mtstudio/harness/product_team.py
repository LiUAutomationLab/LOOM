"""The parts of a planned product drawn by several agents at the same time (the user, 2026-12-17: "why we dont have subagents concurrently building the
parts of the assembly at once with collaboration"). Eleven parts of a mouse took 23 minutes one after another; nothing in them had to wait.

Who does what:
  - the **lead** is the run the person started. It plans, draws the outer shape alone (a `form`), then calls product.build, which hands out the parts, puts
    each one in the assembly as it comes back, and returns when they are all in, when an agent asks something, or after SLICE seconds;
  - a **PartAgent** draws one part: a conversation, a tool key and a draft of its own (OpenCodeAgent). It can read everything and write its own part file only.

A shared size is the lead's to change. A PartAgent that needs one calls product.ask and waits; the lead decides with product.answer, once, and the new
value goes into the plan, the assembly, the finished parts that use it and the drafts of the agents still at work.

Only the lead's thread touches the assembly and the run's record; the agents write their own file and, under its lock, the plan (product_tools.changing).
An agent that stops early, or whose model has no free use left, gives its part back: the lead draws it itself, and what was begun is still there.
"""
from __future__ import annotations

import collections
import json
import re
import threading
import time

from mtstudio.harness import file_kind, product_tools, runs, tools, web_tools
from mtstudio.harness.draft import Draft
from mtstudio.harness.opencode_acp import OpenCodeError, online, session_for
from mtstudio.harness.opencode_agent import Bridge, OpenCodeAgent
from mtstudio.harness.tools import Param, Tool, ToolContext, ToolError, register, result, source

IDS = ('product.build', 'product.answer')      # the lead's
OWN = ('product.finish', 'product.ask')        # a PartAgent's
SLICE = 240.0        # seconds one product.build waits: a tool call that runs longer may be given up by the agent program that made it
CHECK_WITHIN = 60.0  # the parts are checked against each other in the same call only when it is this young
ANSWER_WAIT = 200.0  # seconds product.ask waits for the lead
QUIET = 600.0        # an agent not heard from for this long is stuck: its part is given back
LONGEST = 2400.0     # seconds on one part
LAST_WORDS = 25.0    # the report waits this long for what the last agent says of its part
NUDGES = 2           # times an agent that stops with its part unfinished is sent back to it
LOOKUPS = ('mt_reference', 'mt_grammar', 'mt_describe_class', 'mt_find_usage', 'mt_find_class')      # what one agent looks up, the next one is handed
KNOWN_EACH, KNOWN_ALL = 1500, 6000      # characters of one answer, and of all of them in an agent's first words
# not a PartAgent's business: the plan, other files, the assembly, the person
_NOT_OURS = ('assembly.', 'file.', 'document.', 'feedback.', 'product.', 'studio.')
_NOT_THESE = {'part.component', 'part.mate', 'doc.bind', 'skill.draft', 'plugin.draft'}

SYSTEM = """You are one of several design agents in LOOM. Together you build one product: each of you draws one part, at the same time, and the lead agent puts them together. Your part is open in a file of its own: the part and draft tools work on that file and on nothing else.

Work in this order:
1. Read what your part must have, its sizes, what it joins and what it is cut from (below). Think of the real thing: what shape is it, and what sits inside it.
2. Draw it as one solid, with everything on its list. Its shared sizes are parameters of the file (parameters.name): use them, never type the number.
3. Look at it with view_look and measure it. Ask what is missing.
4. product_finish(). It checks and saves the part. Then reply in at most three sentences, for the lead: what you assumed about the parts beside yours, and any shared size that made your part poor.

Drawing: part_sketch on a plane (statements such as ["point c 0 0", "rectangle r centre c 100mm 60mm", "circle hole c dia 10mm"]; sizes with units, or parameters.name), part_extrude, part_cut, part_join, part_pattern, part_mirror. Other features (a loft, a revolve, a sweep, a fillet, a chamfer) with draft_insert, after mt_describe_class has shown their inputs. A real product is seldom boxes: round what a hand touches, curve what is curved, hollow what is a shell.

The part beside yours is drawn by someone else right now, from the same plan. Keep to the shared sizes and places, and you will meet. If your part cannot fit with a shared size as it is, or comes out poor with it (a wall too thin to make), or you and a neighbour need a size the plan does not have (the hole your stem goes through), ask the lead with product_ask before you draw on: never change or invent a shared size yourself. Small things only you use you decide yourself.

The person follows your work as it goes. Before each feature you draw and each thing you mend, write one short line: what you do now and why.

Rules: use only these tools; if a call is refused, its hint gives a correct example: copy it. Work out every sum with calc_evaluate, never in your head. Try a fault twice, then leave it, name it in left_out and finish."""


def most_for(root, model: str) -> int:
    """How many agents may draw at the same time with this model: the person's setting, and one on this PC, whose GPUs hold one model at a time."""
    from mtstudio.harness import opencode_acp
    return opencode_acp.builders(root) if online(model) else 1


def _sketch_words() -> str:
    """The statements of a sketch, as the sketch-language skill gives them: every part agent looked them up first, one model turn each (2026-12-18)."""
    from pathlib import Path
    try:
        text = (Path(__file__).resolve().parents[2] / 'skills' / 'sketch-language' / 'SKILL.md').read_text(encoding='utf-8')
        start = text.index('## Sketch entities and statements')
        end = text.find('\n## ', start + 10)
        return text[start:end if end > 0 else None].strip()[:4000]
    except (OSError, ValueError):
        return ''


class PartAgent(OpenCodeAgent):
    """One part of the plan, drawn in a conversation and a draft of its own."""

    def __init__(self, team: 'Team', name: str, seat: int, note: str = ''):
        lead = team.lead
        context = ToolContext(lead.context.root, project=lead.context.project, allow=tuple(lead.context.allow), providers=lead.context._providers)
        super().__init__(context, lead.client, studio_url=lead.studio_url, say=lead.say, think=lead.think, skill_choice=lead.skill_choice)
        self.team, self.name, self.seat, self.note = team, name, seat, note
        self.box, self.boxed = [], threading.Lock()      # what the lead and the person say to it meanwhile
        self.done, self.why, self.doing, self.heard, self.born = False, '', 'Starting', time.monotonic(), time.monotonic()
        self.busy_call, self.halted, self.session = False, False, None
        home = lead.context.state.get('product_home') or lead.context.state['draft']
        context.state.update({key: lead.context.state[key] for key in ('project', 'pinned_project', 'allowed_commands', 'protected', 'allowances', 'web') if key in lead.context.state})
        context.state.update(draft=Draft(context.root, home.source_path, home.source), crew=self, use_project_spec=False)
        context.granted = {key for key in lead.context.granted if not _kept_from(key)} | set(OWN)
        context.stop = self.over
        self.run = {'id': '', 'project': lead.run['project'], 'task': lead.run.get('task') or '', 'source_path': home.source_path, 'usage': {'tool_calls': 0, 'edit_steps': 0, 'seconds': 0.0}}
        self.activity = lead.activity.by(name) if getattr(lead, 'activity', None) is not None else None
        self.on_step, self.job, self.begun = None, lead.job, time.monotonic()
        self.tools = [key for key in lead.tools if not _kept_from(key)] + list(OWN)
        self.extra = [row for row in lead.extra if row['name'] == 'todo_write']
        self.schemas = []
        self.thread = threading.Thread(target=self._go, daemon=True, name=f'part-{name}')

    # -- what the rest of the run hears of it -----------------------------------------------------------------------------------
    def row(self) -> dict:
        return {'part': self.name, 'seat': self.seat, 'doing': self.doing, 'seconds': round(time.monotonic() - self.born), 'calls': self.run['usage']['tool_calls']}

    def _progress(self, text: str = '') -> None:
        self.doing = text or 'Thinking'

    def _live_step(self, tool: str, arguments: dict) -> None:
        from mtstudio.harness.design_agent import live_label
        draft = self.context.state.get('draft')
        if product_tools.open_part(self.context) and draft is not None:
            self.team.show_part({'name': self.name, 'path': draft.source_path, 'source': draft.source, 'label': live_label(tool, arguments), 'by': self.seat})

    def over(self) -> bool:
        """Is this the end of its work, whatever it is doing?"""
        return self.team.ended or self.halted or bool(self.job is not None and self.job.cancelled)

    def _should_end(self) -> bool:
        now = time.monotonic()
        if self.done:
            return False      # it may say its last sentence; _go gives that little time
        if not self.busy_call and now - self.heard > QUIET:
            self.why, self.halted = f'no word from it for {QUIET / 60:.0f} minutes', True
        elif now - self.born > LONGEST:
            self.why, self.halted = f'not finished after {LONGEST / 60:.0f} minutes', True
        return self.over()

    # -- words to it ------------------------------------------------------------------------------------------------------------
    def tell(self, text: str, sizes: list | None = None) -> None:
        with self.boxed:
            self.box.append({'text': text, 'sizes': sizes or []})

    def _read_told(self, root, run: dict, messages: list) -> None:
        with self.boxed:
            rows, self.box = self.box, []
        for row in rows:
            draft = self.context.state.get('draft')
            for size in row['sizes'] if product_tools.open_part(self.context) else []:
                there = size['name'] in {item['name'] for item in draft.parameters}
                try:
                    draft.apply('parameter.edit' if there else 'parameter.add', {'name': size['name'], 'default': size['text'], **({} if there else {'type': size['type']})})
                except ValueError as error:
                    row['text'] += f' It did not go into your file ({error}): put it in yourself.'
            messages.append({'role': 'user', 'content': row['text']})

    def saved(self, name: str, size: str, gaps: list) -> None:
        """product.finish has saved its file."""
        self.done = True
        self.team.finished(self, size, gaps)

    def use(self, name: str, arguments: dict) -> tuple[list[dict], bool]:
        if self.done:
            return [{'type': 'text', 'text': f'{self.name} is saved. Make no more calls: reply in at most three sentences, with what you assumed about the parts beside yours.'}], True
        self.heard, self.busy_call = time.monotonic(), True
        try:
            content, failed = super().use(name, arguments)
            if any('ended (or began) with a stray' in str(row.get('text') or '') for row in content):
                self.quote_fixes = getattr(self, 'quote_fixes', 0) + 1
            if name in LOOKUPS and not failed:
                self.team.learned(name, arguments, ' '.join(str(row.get('text') or '') for row in content if row.get('type') == 'text'))
            return content, failed
        finally:
            self.heard, self.busy_call = time.monotonic(), False

    def _hear(self, update: dict) -> None:
        self.heard = time.monotonic()
        super()._hear(update)

    # -- its work ---------------------------------------------------------------------------------------------------------------
    def _words(self, opened: dict) -> str:
        from mtstudio.harness.design_agent import skills_for_task
        home, plan = self.context.state['product_home'], product_tools._plan(self.context)
        row = product_tools._row(plan, self.name)
        skills, _ = skills_for_task(self.context.root, self.run['project'], f'{row["name"]}: {row["what"]}. {"; ".join(row["has"])}', create=True, choice=self.skill_choice)
        others = '\n'.join(f'- {item["name"]}: {item["what"]}' for item in product_tools.view(self.context.root, home, plan)['parts'] if item['name'] != self.name)
        opened = {key: value for key, value in opened.items() if key != 'file_kind'}
        return (f'{SYSTEM}\n\nThe product: {plan["product"]}. What the person asked for, in their words (the lead answers for the whole; you for your part):\n{self.say[:4000]}\n\n'
                f'The other parts:\n{others}\n\nYour part, open now:\n{json.dumps(opened, indent=1, ensure_ascii=False)}'
                + (f'\n\nThe lead says: {self.note}' if self.note else '') + self._head_start(skills) + skills)

    def _head_start(self, skills: str) -> str:
        """What an agent of its own would spend its first calls on: three agents drew six parts in 2,630 s of agent time against 1,518 s for one, each
        starting with the file, the sketch statements and a search for a drawing (2026-12-18)."""
        from mtstudio.harness import brief as briefs
        draft, words = self.context.state['draft'], []
        words.append(f'Your file as it is now, so do not read it before you draw (draft_read shows it after your changes):\n{draft.source.strip()[:3000]}')
        sketch = _sketch_words()
        if sketch and sketch[:60] not in skills:
            words.append('The statements of a sketch, so do not look them up:\n' + sketch)
        try:
            folder = briefs.project_folder(self.context.root, self.run['project'])
            pictures = [item for item in folder.iterdir() if item.is_file() and item.suffix.lower() in ('.png', '.jpg', '.jpeg')]
        except (OSError, ValueError):
            pictures = [True]
        if not pictures and not runs.attachment_images(self.context.root, self.team.lead.run):
            words.append('There is no drawing and no document of this part: the plan above is all there is, so do not look for one (view_drawing, part_sources, the doc tools).')
        known = self.team.known()
        if known:
            words.append('Looked up already by the agents before you, so do not ask again:\n' + known)
        return '\n\n' + '\n\n'.join(words)

    def _go(self) -> None:
        error = ''
        try:
            opened = product_tools._part(self.context, self.name)['data']
            with Bridge(self) as wire:
                self.session = session_for(self.client.full, self.context.root)(self.studio_url, wire.key, self.run['project'])
                try:
                    self.session.open(self.client.full, '', self.think)
                    if not wire.connected(self.over) and not self.over():
                        raise ToolError('It did not get the tools of LOOM in time.')
                    text, images = self._words(opened), [] if self._text_only() else runs.attachment_images(self.context.root, self.team.lead.run)
                    for turn in range(NUDGES + 1):
                        self.session.prompt(text, images, on_update=self._hear, stop=lambda: self._should_end() or self.done and time.monotonic() - self.heard > 20)
                        self.why = self.why or self._flush_words()[:600]
                        if self.done or self.over():
                            break
                        text, images = f'{self.name} is not finished. Complete it, then call product_finish(): only that saves it. If something on its list cannot be made, name it in left_out.', ()
                finally:
                    self.stopping = True
                    self.session.close()
        except OpenCodeError as failure:
            error = str(failure)
        except ToolError as failure:
            self.why = f'{failure} {failure.hint}'.strip()
        except Exception as failure:   # noqa: BLE001  (one agent's crash is not the others')
            self.why = f'{type(failure).__name__}: {failure}'[:300]
        finally:
            try:
                product_tools.close(self.context)      # what it had drawn of an unfinished part stays with the plan
            except Exception as failure:   # noqa: BLE001
                self.why = self.why or str(failure)[:300]
            self.team.left(self, error)


def _trouble(agent: 'PartAgent') -> str:
    """What went wrong with an agent's calls, when much did: how many were refused, the error said most often (its quoted values left out, so one
    error with many values counts once), and how many values had a stray quote taken off (tools._unquoted)."""
    errors = [str(error) for rows in (getattr(agent, 'failed_calls', None) or {}).values() for error in rows]
    calls, quotes = agent.run['usage'].get('tool_calls') or 0, getattr(agent, 'quote_fixes', 0)
    if len(errors) < 5 and not quotes:
        return ''
    kinds = collections.Counter(re.sub(r"'[^']*'|\"[^\"]*\"|\d+(\.\d+)?", '...', error)[:160] for error in errors)
    common, count = kinds.most_common(1)[0] if kinds else ('', 0)
    return (f'{len(errors)} of {calls} calls refused' + (f'; most often ({count}): {common}' if common else '')
            + (f'; {quotes} calls had a stray " taken off their values' if quotes else '') + '. Its own account of what went wrong may be mistaken: judge by this.')


def _kept_from(key: str) -> bool:
    return key.startswith(_NOT_OURS) or key in _NOT_THESE or key in file_kind.IDS


class Team:
    """The agents that draw parts for one run. Its state is guarded by `change`; waking the lead when something happened is `change.notify_all`."""

    def __init__(self, lead, most: int):
        self.lead, self.most, self.ended = lead, most, False
        self.change = threading.Condition(threading.RLock())
        self.agents: dict[str, PartAgent] = {}      # at work now, by part
        self.back: dict[str, str] = {}              # given back, with why
        self.tries: dict[str, int] = {}
        self.ready: list[str] = []                  # saved, not in the assembly yet
        self.again: dict[str, str] = {}             # finished parts the lead sends back, with what is wrong
        self.asked: list[dict] = []
        self.told: list[str] = []                   # what the person said meanwhile, for the lead
        self.usage = {'tool_calls': 0, 'cost': 0.0}
        self.times: dict[str, int] = {}
        self.said: dict[str, str] = {}      # each agent's closing words: the Clicker of a pen guessed the bore it goes into, and only the card showed it (2026-12-17)
        self.looked: dict[str, str] = {}    # what the part agents looked up, for the ones that start later
        self.rubs: dict[str, list] = {}     # what a part did not fit with when it was saved (product_tools._beside)
        self.trouble: dict[str, str] = {}   # an agent's refused calls and its most repeated error: the Arm of a floor lamp had 56 of 166 refused, 41 for one stray
                                            # quote, and its lead heard only "a draft_insert binding bug" (2026-12-19)
        self.drawn, self.checked, self.ever = {}, False, False

    # -- what the lead's other tools ask of it ----------------------------------------------------------------------------------
    def busy(self) -> bool:
        with self.change:
            return bool(self.agents or self.ready)

    def working(self) -> list[str]:
        with self.change:
            return list(self.agents)

    def drawing(self) -> list[str]:
        """The parts being drawn: without the ones that are saved and whose agent says its last words."""
        with self.change:
            return [name for name, agent in self.agents.items() if not agent.done]

    def waiting(self, plan: dict) -> list[dict]:
        """The parts still to hand out, in build order."""
        built = plan.get('built') or {}
        with self.change:
            return [row for row in plan['parts'] if not row.get('form') and not row.get('existing') and row['name'] not in self.agents and row['name'] not in self.back
                    and row['name'] not in self.ready and (row['name'] in self.again or row['name'] not in built)]

    def how(self, plan: dict) -> str:
        """What the lead does next, or '' when the rest is better drawn by itself."""
        if not plan:
            return ''
        shape = next((row['name'] for row in plan['parts'] if row.get('form') and row['name'] not in (plan.get('built') or {})), '')
        rest = self.waiting(plan)
        if self.busy():
            return 'Other agents are drawing parts: product_build() waits for them.'
        if len(rest) < 2 or self.most < 2:
            return ''
        if shape:
            return f'First the outer shape, by yourself: product_part(name="{shape}"), draw it, product_finish(). Then product_build() has the {len(rest)} parts cut from it drawn at the same time, by {min(self.most, len(rest))} agents.'
        return f'Next: product_build(). It has the {len(rest)} parts drawn at the same time, by {min(self.most, len(rest))} agents, and puts them in the assembly.'

    def check_part(self, plan: dict, row: dict) -> None:
        """product.part by the lead: not a part another agent is on, and not one that is better handed out."""
        if row['name'] in self.working():
            raise ToolError(f'Another agent is drawing {row["name"]} now.', hint='product_build() waits for it.')
        if not row.get('form') and row['name'] in {item['name'] for item in self.waiting(plan)} and (next_ := self.how(plan)):
            raise ToolError(f'{row["name"]} is drawn by an agent of its own, at the same time as the other parts.', hint=next_)

    # -- called from the agents' threads ----------------------------------------------------------------------------------------
    def show_part(self, part: dict) -> None:
        if self.lead.on_step is not None:
            self.lead.on_step({'part': part})

    def learned(self, name: str, arguments: dict, text: str) -> None:
        key = f'{name}({", ".join(f"{key}={value!r}" for key, value in sorted((arguments or {}).items()) if key != "note")})'[:200]
        with self.change:
            if text.strip() and key not in self.looked and len(self.looked) < 40:
                self.looked[key] = ' '.join(text.split())[:KNOWN_EACH]

    def known(self) -> str:
        with self.change:
            rows, room = [], KNOWN_ALL
            for key, text in self.looked.items():
                if len(key) + len(text) > room:
                    break
                rows.append(f'{key} -> {text}')
                room -= len(key) + len(text)
        return '\n'.join(rows)

    def finished(self, agent: PartAgent, size: str, gaps: list) -> None:
        with self.change:
            if gaps:
                self.rubs[agent.name] = list(gaps)[:4]
            else:
                self.rubs.pop(agent.name, None)
            self.ready.append(agent.name)
            self.times[agent.name] = round(time.monotonic() - agent.born)
            self.change.notify_all()

    def left(self, agent: PartAgent, error: str) -> None:
        """An agent has stopped, with its part saved or not."""
        name = agent.name
        with self.change:
            self.agents.pop(name, None)
            if agent.done and agent.why:
                self.said[name] = agent.why
            self.usage['tool_calls'] += agent.run['usage']['tool_calls']
            if trouble := _trouble(agent):
                self.trouble[name] = trouble
            self.usage['cost'] += agent.run['usage'].get('cost') or 0.0
            for ask in self.asked:
                if ask['part'] == name:
                    ask['gone'] = True
            if not agent.done and not self.ended:
                self.tries[name] = self.tries.get(name, 0) + 1
                if error:      # the model refused or its program ended: fewer at once, and the part goes to the next one
                    self.most = max(0, min(self.most, len(self.agents)))
                    if self.tries[name] < 2 and self.most:
                        self.note(f'{name} waits for another agent: {error}')
                    else:
                        self.back[name] = error
                else:
                    self.back[name] = agent.why or 'it stopped before the part was finished'
                if name in self.back:
                    self.note(f'{name} was given back: {self.back[name][:200]}')
            self.change.notify_all()
        if self.lead.on_step is not None:
            self.lead.on_step({'part_done': name})

    def note(self, text: str) -> None:
        if getattr(self.lead, 'activity', None) is not None:
            self.lead.activity.note(text)

    def ask(self, agent: PartAgent, question: str, size: str, value: str) -> dict:
        """product.ask: wait for the lead's answer. The same question again goes on waiting for the same answer."""
        with self.change:
            mine = next((row for row in self.asked if row['part'] == agent.name and row['question'] == question), None)
            if mine is None:
                mine = {'part': agent.name, 'question': question, 'size': size, 'value': value, 'answer': None}
                self.asked.append(mine)
                self.note(f'{agent.name} asks the lead: {question}')
                self.change.notify_all()
            until = time.monotonic() + ANSWER_WAIT
            while mine['answer'] is None and time.monotonic() < until and not agent.over():
                self.change.wait(0.5)
            if mine['answer'] is None:
                return {'answer': None, 'next': 'The lead has not answered yet. Go on with what does not depend on it, then send the same question again.'}
            return {'answer': mine['answer'], 'next': 'Go on with that. A changed size is in your file already.'}

    # -- the lead's thread ------------------------------------------------------------------------------------------------------
    def open_asks(self) -> list[dict]:
        with self.change:
            return [row for row in self.asked if row['answer'] is None and not row.get('gone')]

    def _hand_out(self, plan: dict) -> None:
        built = set(plan.get('built') or {}) | {row['name'] for row in plan['parts'] if row.get('existing')}
        for row in self.waiting(plan):
            with self.change:
                if self.ended or len(self.agents) >= self.most:
                    return
                if any(name not in built or name in self.agents or name in self.again for name in row.get('after') or []):
                    continue
                name, seats = row['name'], {agent.seat for agent in self.agents.values()}
                agent = self.agents[name] = PartAgent(self, name, next(seat for seat in range(1, 99) if seat not in seats), self.again.pop(name, ''))
                self.ever, self.checked = True, False
            self.note(f'An agent of its own starts on {name}')
            agent.thread.start()

    def _put_in(self, context) -> None:
        """The saved parts into the assembly."""
        while True:
            with self.change:
                if not self.ready:
                    return
                name = self.ready[0]
            home = product_tools._home(context)
            plan = product_tools._plan(context)
            row = product_tools._row(plan, name)
            context.forget('library')      # its class was not there when the library was read
            context.state.pop('evaluation', None)
            try:
                _resize(context, home, plan, row)      # saved just before the lead changed a size it uses
                product_tools._seat(context, home, product_tools._plan(context), row, None)
            except ToolError as error:
                self.note(str(error))
                with self.change:
                    self.back.setdefault(name, f'{error} {error.hint}')
            finally:
                with self.change:
                    self.ready.remove(name)
            context.state.setdefault('part_files', {})[product_tools._path(context.root, product_tools._project(home), name)] = name
            self.lead.run['usage']['edit_steps'] += 1
            self.lead._live_step('product.build', {'name': name})

    def _news(self, context) -> None:
        """The card: who is on what, and how far the plan is."""
        with self.change:
            agents = sorted(self.agents.values(), key=lambda agent: agent.seat)
            rows, calls = [agent.row() for agent in agents], self.usage['tool_calls'] + sum(agent.run['usage']['tool_calls'] for agent in self.agents.values())
        if self.lead.on_step is not None:
            self.lead.on_step({'builders': rows})
        state = ([row['part'] for row in rows], len(self.back), len(self.ready))
        if state != self.drawn:      # the run's file is written when something changed, not every second
            self.drawn = state
            usage = self.lead.run['usage']
            usage['team_calls'] = calls
            plan = product_tools._plan(context)
            product_tools._show(context, plan)
            done = sum(1 for row in plan['parts'] if not row.get('form') and row['name'] in (plan.get('built') or {}))
            self.lead._progress(f'{len(rows)} agent{"" if len(rows) == 1 else "s"} drawing {", ".join(row["part"] for row in rows)}; {done} of {sum(1 for row in plan["parts"] if not row.get("form"))} parts drawn' if rows else 'Putting the parts together')

    def _hear_person(self) -> None:
        messages: list = []
        self.lead._read_told(self.lead.context.root, self.lead.run, messages)
        for row in messages:
            self.told.append(row['content'])
            with self.change:
                for agent in self.agents.values():
                    agent.tell(row['content'] + ' Where it is about your part, do it; the lead and the other agents heard it too.')

    def build(self, context, parts=(), note: str = '') -> dict:
        plan, begun = product_tools._plan(context), time.monotonic()
        home = product_tools._home(context)
        if product_tools.open_part(context):
            raise ToolError(f'The part {product_tools.open_part(context)} is open.', hint='product_finish() first.')
        if self.ended:
            raise ToolError('The person stopped this.')
        shape = next((row['name'] for row in plan['parts'] if row.get('form') and row['name'] not in (plan.get('built') or {})), '')
        if shape:
            raise ToolError(f'The other parts are cut from {shape}, which is not drawn yet.', hint=f'Draw it by yourself first: product_part(name="{shape}"), then product_finish().')
        for name in parts or ():
            row = product_tools._row(plan, name)
            if row.get('form') or row.get('existing'):
                raise ToolError(f'{row["name"]} is not handed out.', hint='Open the outer shape yourself with product_part.' if row.get('form') else 'It is the person\'s own file.')
            if row['name'] in self.working():
                self.agents[row['name']].tell(f'The lead says: {note}')
                continue
            with self.change:
                self.back.pop(row['name'], None)
                self.tries.pop(row['name'], None)
                self.most = max(1, self.most)
                self.again[row['name']] = str(note or 'Look at it again: it does not fit the others yet.')[:1500]
        while True:
            if self.lead.job is not None and self.lead.job.cancelled or self.ended:
                raise ToolError('The person stopped this.', hint='Make no more calls.')
            self._put_in(context)
            plan = product_tools._plan(context)
            self._hand_out(plan)
            self._news(context)
            self._hear_person()
            asks = self.open_asks()
            if asks or self.told:
                said, self.told = self.told, []
                return result({**({'asks': [{'part': row['part'], 'question': row['question'], **({'size': row['size'], 'value': row['value'],
                                                                                              'used_by': [part['name'] for part in plan['parts'] if row['size'] in part['needs']]} if row['size'] else {})} for row in asks]} if asks else {}),
                               **({'the_person_said': said} if said else {}), 'drawing_now': self.working(),
                               'next': ('Decide for the whole product, once: product_answer(part="' + asks[0]['part'] + '", answer="...", sizes=["name = value"]) (leave sizes out when nothing changes). Then ' if asks else '')
                               + 'product_build() to go on. The other agents keep working meanwhile.'}, [source('model', home.source_path)])
            if not self.busy():
                break
            if time.monotonic() - begun > SLICE:
                return result({'drawing_now': self.working(), 'left': product_tools.left(context.root, home), 'next': 'They are still at work. Call product_build() again to wait for them.'}, [source('model', home.source_path)])
            with self.change:
                if not self.ready:
                    self.change.wait(1.0)
        return self._report(context, home, plan, time.monotonic() - begun < CHECK_WITHIN)

    def _report(self, context, home, plan: dict, young: bool) -> dict:
        """Every agent is done: what came of it, and what does not fit."""
        waiting = product_tools.left(context.root, home)
        with self.change:
            self.change.wait_for(lambda: self.ended or not self.agents, LAST_WORDS)      # what the last one assumed is worth a few seconds
            back, said = dict(self.back), dict(self.said)
        data = {'in_the_assembly': [row['name'] for row in product_tools.view(context.root, home, plan)['parts'] if row['state'] == 'done'], 'left': waiting,
                **({'given_back': back} if back else {}), **({'what_they_said': said} if said else {}), **({'did_not_fit_when_saved': dict(self.rubs)} if self.rubs else {}),
                **({'seconds_on_each': self.times} if self.times else {}), **({'refused_calls': dict(self.trouble)} if self.trouble else {}),
                **({'left_out': left_out} if (left_out := {name: made['left_out'] for name, made in (plan.get('built') or {}).items() if made.get('left_out')}) else {})}
        if waiting:
            stuck = [row['name'] for row in self.waiting(plan)]      # they wait for a part that was given back
            first = next((name for name in waiting if name in back), waiting[0])
            data['next'] = (f'Draw {first} yourself: product_part(name="{first}"); what was begun is still in it. ' + (f'Then product_build() has {", ".join(stuck)} drawn.' if len(stuck) > 1 else 'Then the next one.'))
            return result(data, [source('model', home.source_path)])
        gaps = list(dict.fromkeys(gap for row in plan['parts'] if not row.get('form') for gap in product_tools._gaps(plan, row)))
        if not young:
            return result({**data, 'next': 'Every part is in. product_build() once more checks how they fit together.'}, [source('model', home.source_path)])
        self._hear_person()
        self.lead._progress('Checking how the parts fit together')
        seen = tools.call('draft.measure', context, {'evaluator': 'geometry.interference'})
        clash = next((row for row in (seen['data'] or {}).get('results') or [] if row['quantity'] == 'interference_count'), None)
        self.checked = True
        data.update({'does_not_reach': gaps} if gaps else {})
        remarks = {name: made['remarks'] for name, made in (plan.get('built') or {}).items() if made.get('remarks')}
        data.update({'remarks_when_saved': remarks} if remarks else {})
        data.update({'sources': plan['sources']} if plan.get('sources') else {})      # the pages its sizes came from: name them in your answer
        if clash and clash.get('value'):
            data['inside_each_other'] = clash.get('note') or f'{clash["value"]:g} pairs'
        elif not seen['ok']:
            data['not_checked'] = seen['error']
        fits, mend = product_tools.fit(context, home, plan)
        data.update(fits)
        send = 'Send a part back with product_build(parts=["Name"], note="what is wrong, with sizes"), all the faulty ones in one call; a small thing you mend yourself with product_part. ' if gaps or mend or clash and clash.get('value') else ''
        data['next'] = send + mend + ('Read what_they_said: where one assumed something about a part beside it, look whether that part is so. ' if said else '') + product_tools._outside(plan) + product_tools._moving(plan) + product_tools._story(plan) + 'Look at the whole with view_look from two sides: does it look like the real thing, with nothing open or missing? A part that does not goes back the same way.'
        return result(data, [source('model', home.source_path)])

    def answer(self, context, part: str, answer: str, sizes=()) -> dict:
        row = next((item for item in self.open_asks() if item['part'].lower() == str(part or '').strip().lower()), None)
        if row is None and not sizes:
            raise ToolError(f'{part or "Nobody"} has no open question.', hint='product_build() shows the questions that wait.')
        changed, mend = change_sizes(context, sizes, row['part'] if row else '', skip=self.drawing()) if sizes else ([], {})
        words = '; '.join(f'{item["name"]} = {item["text"]}' + (f' (it was {item["was"]})' if item['was'] else ' (new)') for item in changed)
        plan = product_tools._plan(context)
        with self.change:
            for name, agent in self.agents.items():
                mine = [item for item in changed if item['name'] in product_tools._row(plan, name)['needs']]
                if mine:
                    agent.tell(f'The lead changed a shared size: {words}. It is in your file now. Why: {answer} Check what you have drawn against it.', mine)
            if row is not None:
                row['answer'] = str(answer or 'Go on as planned.') + (f' Now {words}.' if words else '')
            self.change.notify_all()
        if changed:
            self.note(f'The lead decided: {words}')
            self.lead._live_step('product.plan', {})
        return result({'told': row['part'] if row else [], **({'changed': words} if words else {}), **({'must_be_mended': mend} if mend else {}),
                       'next': (f'These finished parts do not build with it: product_build(parts={json.dumps(list(mend))}, note="...") sends them back. ' if mend else '') + 'product_build() to go on.'},
                      [source('model', product_tools._home(context).source_path)])

    def stop(self) -> None:
        """The run is over: every agent ends, and with it its program."""
        with self.change:
            self.ended = True
            agents = list(self.agents.values())
            self.change.notify_all()
        for agent in agents:
            if agent.thread.is_alive():
                agent.thread.join(12)
        if self.lead.on_step is not None and self.ever:
            self.lead.on_step({'builders': []})


# ---- a shared size changes ------------------------------------------------------------------------------------------------------------
def change_sizes(context, given, asker: str = '', skip=()) -> tuple[list[dict], dict]:
    """["tube_d = 150 mm"] into the plan, the assembly and the finished parts that use it. -> ([{name, text, type, was}], {finished part: why it does not build now})"""
    home, lines = product_tools._home(context), {}
    for text in product_tools._lines(given):
        lines[text.partition('=')[0].strip()] = text
    plain = lambda formula: formula.replace('parameters.', '')      # noqa: E731
    with product_tools.changing(context.root, home.source_path) as plan:
        was, places, faults = {row['name']: row['text'] for row in plan['sizes']}, {row['name']: row['at_mm'] for row in plan['places']}, []
        new = [name for name in lines if name not in was]
        rows, names = product_tools._read_sizes([lines.get(row['name']) or f'{row["name"]} = {plain(row["formula"])}' for row in plan['sizes']] + [lines[name] for name in new], faults)
        spots = product_tools._read_places([f'{row["name"]}: {", ".join(plain(formula) for formula in row["formulas"])}' for row in plan['places']], names, faults, [])
        if faults:
            raise ToolError('Nothing was changed: ' + ' '.join(faults[:4]), hint='sizes=["tube_d = 150 mm"]: the name, then its value with a unit or a sum of sizes before it.')
        plan['sizes'], plan['places'] = rows, spots
        if new and asker:      # a size two neighbours agree on: both follow it
            beside = {asker} | {join['to'] if join['part'] == asker else join['part'] for join in plan['joins'] if asker in (join['part'], join['to'])}
            for row in plan['parts']:
                if row['name'] in beside and (row['name'] == asker or row['name'] not in (plan.get('built') or {})):
                    row['needs'] += new
    changed = [{**row, 'was': was.get(row['name'], '')} for row in rows if was.get(row['name']) != row['text']]
    product_tools._into_assembly(home, {'sizes': changed, 'places': [row for row in spots if row['at_mm'] != places.get(row['name'])]})
    context.state.pop('evaluation', None)
    names, mend = {row['name'] for row in changed}, {}
    for row in plan['parts']:      # the outer shape first, as in the plan
        if row['name'] in (plan.get('built') or {}) and row['name'] not in skip and names & set(row['needs']):
            why = _resize(context, home, plan, row)
            if why:
                mend[row['name']] = why
    return changed, mend


def _resize(context, home, plan: dict, row: dict) -> str:
    """A finished part's file with the sizes of the plan as it is now, measured again when one was different. -> why it does not build, or ''."""
    from mtstudio.harness import part_grade
    from mtstudio.harness.part_tools import _draft_solids
    relative = product_tools._path(context.root, product_tools._project(home), row['name'])
    draft = Draft(context.root, relative)
    own = ToolContext(context.root, project=context.project, allow=tuple(context.allow))
    own.state['draft'], own.stop = draft, context.stop
    has = {item['name']: ' '.join(str(item.get('default') or '').split()) for item in draft.parameters}
    late = [size for size in plan['sizes'] if size['name'] in row['needs'] and has.get(size['name'], size['text']) != size['text']]
    if not late:
        return ''
    try:
        for size in late:
            draft.apply('parameter.edit', {'name': size['name'], 'default': size['text']})
        box = [round(value * 1000, 3) for value in part_grade._box(_draft_solids(own))]
        with product_tools.changing(context.root, home.source_path) as plan:
            product_tools._save(context, relative, draft.source, plan, row['name'])
            product_tools._built(context.root, plan, row['name'], relative, box, (plan['built'][row['name']]).get('left_out', ''))
    except (ToolError, ValueError) as error:
        return str(error)[:300]
    return ''


# ---- the tools -------------------------------------------------------------------------------------------------------------------------
def offer(lead) -> None:
    """Give a run its team, when its model may have several agents at once."""
    most = most_for(lead.context.root, lead.client.full)
    if most < 2 or 'product.plan' not in lead.tools or 'team' in lead.context.state:
        return
    lead.team = lead.context.state['team'] = Team(lead, most)
    lead.context.granted |= set(IDS)
    lead.tools = [*lead.tools, *IDS]


def _team(context) -> Team:
    if context.state.get('team') is None:
        raise ToolError('The parts of this product are drawn one at a time here.', hint='product_part(name="...").')
    return context.state['team']


def _ask(context, question: str, size: str = '', value: str = ''):
    crew = context.state.get('crew')
    if crew is None:
        raise ToolError('You are the lead: you decide this yourself.', hint='product_answer(sizes=["name = value"]) changes a shared size.')
    if not str(question or '').strip():
        raise ToolError('Say what you need to know.')
    return result(crew.team.ask(crew, ' '.join(str(question).split())[:600], str(size or '').strip(), str(value or '').strip()), [])


def register_tools() -> None:
    register(Tool('product.build', 'Build the parts together', 'Have the parts of the agreed plan drawn by several agents at the same time, each in its own file, and put them in the assembly as they come back. The outer shape '
                  '(form) must be finished first. It returns when every part is in, when an agent asks you something, or after a few minutes with some still at work: call it again to go on. When all are in it says which '
                  'parts run into each other or do not meet. With parts and a note it sends finished parts back to be mended.',
                  (Param('parts', 'array', 'Only to send parts back: their names', False, default=[]), Param('note', 'string', 'With parts: what is wrong, with sizes', False, default='')),
                  lambda context, parts=(), note='': _team(context).build(context, parts, note), access='screen', returns='{in_the_assembly, left, asks, given_back, inside_each_other, does_not_reach, next}', example='product_build()'))
    register(Tool('product.answer', 'Answer an agent that draws a part', 'Answer a question product_build brought you, and change shared sizes when that is needed. You decide once for the whole product: the new value goes into the plan, '
                  'the assembly, the finished parts that use it and the files of the agents at work.',
                  (Param('part', 'string', 'The part whose agent asked', False, default=''), Param('answer', 'string', 'What you decided and why, in a sentence', False, default=''),
                   Param('sizes', 'array', 'Shared sizes to change or add: ["tube_d = 150 mm"]', False, default=[])),
                  lambda context, part='', answer='', sizes=(): _team(context).answer(context, part, answer, sizes), access='screen', returns='{told, changed, must_be_mended, next}',
                  example='product_answer(part="Axle", answer="Make the bore larger, not the axle thinner", sizes=["axle_d = 22 mm"])'))
    register(Tool('product.ask', 'Ask the lead', 'Ask the lead agent when your part cannot fit with a shared size as it is, or when you and a neighbour need a size the plan does not have. It waits for the answer. A size the lead changes '
                  'is put in your file.',
                  (Param('question', 'string', 'What does not fit, in a sentence, with the numbers'), Param('size', 'string', 'The shared size it is about, or a name for a new one', False, default=''),
                   Param('value', 'string', 'What you would make it, with its unit', False, default='')),
                  _ask, access='screen', returns='{answer, next}', example='product_ask(question="The bearing is 47 mm outside and the housing is 45 mm wide. Can it be wider?", size="housing_w", value="60 mm")'))


register_tools()
