"""OpenCode answering the Chat: the person's message goes to OpenCode, and OpenCode works on the open file's draft with Studio's tools.

It is a bridge, not a second builder. Two wires meet here:

* **words** go over ACP (opencode_acp.py): the person's message and pictures out; OpenCode's words, thoughts and plan back.
* **tools** come over MCP: OpenCode calls Studio's tools at this Studio's own /mcp address. A run's calls carry its key (X-MT-Run), so they
  land on that run's draft, which is the draft in the person's window, and not on a copy of the file as another outside agent's would.

The run is a live build like any other (live_build.py): OpenCodeAgent is a DesignAgent whose loop is OpenCode's instead of Studio's, so the
card, the steps, Stop, Undo, the person's rules and the checks at the end are the ones the Studio's own agent has. A message that changes
nothing is an answer, not a failed build. The person chose OpenCode for this message, so the Outside agents setting is not asked; the key
opens this one run only and ends with it.
"""
from __future__ import annotations

import json
import re
import secrets
import threading
import time

from mtstudio.harness import design_agent, feedback_tools, loop_aids, part_spec, tool_kits, plugin_from_words, product_tools, run_activity, runs, short_tools, skill_from_words, tools  # noqa: F401  (plugin_from_words, skill_from_words: skill.draft and plugin.draft)
from mtstudio.harness.mcp_server import MAX_TEXT, PROTOCOL, SUPPORTED, VERSION, _schema
from mtstudio.harness.opencode_acp import NO_PICTURES, PICTURE_LEFT_OUT, OpenCodeError, agent_name, mark_text_only, online, session_for, text_only

KEPT_BACK = {'draft.open', 'spec.reread', 'draft.proposal', 'studio.submit', 'studio.task', 'studio.continue'} | set(design_agent.LIVE_DROPPED)   # one file, already open, and nothing to hand in
_BRIDGES: dict[str, 'Bridge'] = {}
_LOCK = threading.Lock()
TOOLS_WAIT = 90.0   # seconds an agent gets to connect to Studio's tools before it is spoken to

INSTRUCTIONS = ('You are working in the Chat of LOOM, a parametric CAD app whose models are written in the MT language. The person is '
                'watching the part as you build it: every change you make with these tools shows in their window at once. Their file is '
                'already open as your draft: never ask for a path. file_kind says whether it is a part or an assembly, file_start_new goes on '
                'in a new file when the open one holds something else, and document_write writes a document. These tools are all you have.')
CHAT_RULES = ('\n\nYou are in a chat. If the person asks a question, look up the answer with the tools and change nothing. If they ask for a part or a '
              'change, build it with the tools, in the open draft or in a new file as said above: there is no hand-in, your changes are in their window as you make them, and '
              'they save the file themselves. When a size is missing and matters, use ask_person. The sizes you choose yourself ("small" with no size, '
              'say) go in one part_sources call as assumptions, so the person sees them beside the part and can change them. Finish with a short answer in plain words: '
              'what you built or found, with its sizes in mm, and anything you were not sure of. If the job needed something none of these tools '
              'does, say so plainly, never as if it were done; then call feedback_find once and, when it is not noted yet, feedback_draft with kind "tool", '
              'once, so the person can keep it for a later skill or tool.' + feedback_tools.WHILE_WORKING)
FOLLOW_UP = ('\n\n(The open file may have changed since your last message: the person can edit it or undo your work. Read it with draft_state '
             'before you change it.)')


RULES_AGAIN = ('The rules for this message (ACP has no system message, so they come with every message of the person; they are chosen for what is '
               'asked now and override the ones of earlier messages):')
THOUGHT_CHARS = 900   # a long train of thought goes on the card in parts of about this size


class Client:
    """What the rest of the harness asks of a run's model: its name, and its address when it works on this PC's GPUs."""

    def __init__(self, model: str, endpoint: str = 'http://127.0.0.1:11434'):
        self.full = model
        here = model.startswith('ollama/') and not online(model)
        self.model = model.split('/', 1)[1] if here else model
        self.url = endpoint.rstrip('/') + '/api/chat' if here else ''


class Bridge:
    """Studio's side of the tool wire for one run: the MCP messages OpenCode sends to /mcp with the run's key."""

    def __init__(self, agent: 'OpenCodeAgent'):
        self.agent, self.key = agent, secrets.token_urlsafe(24)
        self.lock = threading.Lock()   # one call at a time: they change one draft
        self.listed = threading.Event()   # the agent has read the list of tools

    def __enter__(self) -> 'Bridge':
        with _LOCK:
            _BRIDGES[self.key] = self
        return self

    def __exit__(self, *_) -> None:
        with _LOCK:
            _BRIDGES.pop(self.key, None)

    def connected(self, stop=None, within: float = TOOLS_WAIT) -> bool:
        """Wait until the agent has the tools. OpenCode opens a conversation before that, and what it is told first then goes to a model with no tools of ours
        (2026-12-17, on a busy PC: 40 s, and a part given back because "the LOOM part tools are not available in this session")."""
        until = time.monotonic() + within
        while not self.listed.wait(0.2):
            if time.monotonic() > until or (stop is not None and stop()):
                return False
        return True

    def post(self, body: bytes) -> tuple[int, dict, dict | list | None]:
        """(HTTP status, headers, reply), as mcp_server.HttpSessions.post."""
        try:
            message = json.loads(body.decode('utf-8'))
        except (ValueError, UnicodeDecodeError):
            return 400, {}, {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32700, 'message': 'Parse error.'}}
        replies = [reply for reply in (self.handle(row) for row in (message if isinstance(message, list) else [message])) if reply is not None]
        headers = {'Mcp-Session-Id': self.key[:16]}
        if not replies:
            return 202, headers, None
        return 200, headers, replies if isinstance(message, list) else replies[0]

    def handle(self, message) -> dict | None:
        if not isinstance(message, dict) or 'id' not in message:
            return None
        method, params = message.get('method'), message.get('params') if isinstance(message.get('params'), dict) else {}
        reply = {'jsonrpc': '2.0', 'id': message['id']}
        if method == 'initialize':
            asked = params.get('protocolVersion')
            return {**reply, 'result': {'protocolVersion': asked if asked in SUPPORTED else PROTOCOL, 'capabilities': {'tools': {'listChanged': False}},
                                        'serverInfo': {'name': 'mt-studio', 'version': VERSION}, 'instructions': INSTRUCTIONS}}
        if method == 'ping':
            return {**reply, 'result': {}}
        if method == 'tools/list':
            offered = self.agent.listing()
            self.listed.set()
            return {**reply, 'result': {'tools': offered}}
        if method == 'tools/call':
            arguments = params.get('arguments') if isinstance(params.get('arguments'), dict) else {}
            with self.lock:
                content, failed = self.agent.use(str(params.get('name') or ''), arguments)
            return {**reply, 'result': {'content': content, 'isError': failed}}
        return {**reply, 'error': {'code': -32601, 'message': f'Method not found: {method}'}}


def bridge(key: str | None) -> Bridge | None:
    """The working run a request's X-MT-Run names, or None (ended, or never one)."""
    with _LOCK:
        return _BRIDGES.get(key or '')


class OpenCodeAgent(design_agent.DesignAgent):
    """A live build whose model turns are OpenCode's own. Everything before and after them is DesignAgent.work."""
    reads_first = False   # it looks at the drawing itself; Studio reads it on its own afterwards, as the check

    ANSWERS = True   # "A message that changes nothing is an answer, not a failed build"

    def __init__(self, context, client: Client, *, studio_url: str, say: str = '', earlier: str = '', reader=None, recent: dict | None = None, think: str = '', **options):
        super().__init__(context, client, **options)
        self.studio_url, self.say, self.earlier, self.reader, self.recent = studio_url, say, earlier, reader, recent
        self.think = think
        self.words, self.thoughts, self.stopping = [], [], False
        self.team = None   # the agents that draw a product's parts beside it (product_team.py)
        self.watch, self.met = self._watch(), False   # what keeps it on track, as Studio's own loop has it (design_agent._after_calls), and whether a /goal passes

    # -- the tools it gets ------------------------------------------------------------------------------------------------------
    CALL_THROUGH = tool_kits.CALL   # it reads its tool list once: an opened kit's tools are called through tool_use

    def _roomy(self) -> bool:
        """A model with room for every tool from the start: an online one, or one here that is loaded with a large context."""
        return not self.client.url or loop_aids.context_of(self.client) >= short_tools.WHOLE_FROM

    def _offer(self, run: dict) -> None:
        """The run's own list, as Studio's own agent has it for this job, and the kits it opens when it needs more (tool_kits.py). It had every
        read and propose tool, about 25,000 tokens of them in every request, 61 of 129 never called in a month of Chat runs (2026-12-22).
        A model with room has them all again, as in OpenCode's own app, where the same models built better (user, 2027-01-02: "why short list, it lacks here")."""
        self.closed = set(self.closed) | KEPT_BACK
        if self.kits_on and self._roomy():
            self.tools = list(dict.fromkeys([*self.tools, *(name for listed in tool_kits.kits().values() for name in listed)]))
            self.tools = [name for name in self.tools if name not in self.closed]
        self.tools = [key for key in [*self.tools, *feedback_tools.IDS] if key not in KEPT_BACK]   # a bug report: drafted on the card, saved by the person
        if not part_spec.read(self.context.root, run['project']):      # every agent of a pen asked for it and was refused (2026-12-17)
            self.tools = [key for key in self.tools if key != 'spec.read']
        feedback_tools.grant(self.context, self.recent)
        helpers = {'agent_delegate', 'agent_build_piece', 'agent_keep_piece'}   # they run on Studio's own model client, which this run has not got
        product_team = __import__('mtstudio.harness.product_team', fromlist=['offer'])      # it is made of agents of this kind, so it is read after this file
        product_team.offer(self)
        self.extra = [row['function'] for row in self.schemas if row['function']['name'] in ({'ask_person', tool_kits.OPEN} | loop_aids.TODO_NAMES) - helpers]
        if self.kits_on:
            self.extra.append(tool_kits.use_schema()['function'])
        self.schemas = [row for row in self.schemas if row['function']['name'] not in helpers]
        self.context.state['pinned_project'] = run['project']   # the other projects of the library are not its business

    def listing(self) -> list[dict]:
        rows = [{'name': tool.id.replace('.', '_'), 'description': tool.description, 'inputSchema': _schema(tool)}   # mcp.plm.get_part is mcp_plm_get_part: no dot in a function name (TL-022)
                for tool in (tools.REGISTRY[key] for key in self.tools if key in tools.REGISTRY)]
        return rows + [{'name': row['name'], 'description': row['description'], 'inputSchema': row['parameters']} for row in self.extra]

    def _shown(self, data):
        return data   # OpenCode keeps its own context: an answer is not cut to fit a small model's

    def use(self, name: str, arguments: dict) -> tuple[list[dict], bool]:
        """One tool call: run as the Studio's own agent's is (rules, steps to the window, the activity feed). -> (MCP content, failed)."""
        if self.stopping:
            return [{'type': 'text', 'text': 'The person stopped this. Make no more calls.'}], True
        if name == tool_kits.CALL and self.kits_on:      # a tool of an opened kit: run as if it had been called by its own name
            name, arguments = str((arguments or {}).get('name') or ''), (arguments or {}).get('arguments') or {}
            if isinstance(arguments, str):
                try:
                    arguments = json.loads(arguments)
                except ValueError:
                    arguments = {}
        time.sleep(0.05)   # its words come on another wire than its calls: let the ones before this call arrive first
        self._flush_words()
        usage, messages = self.run['usage'], []
        known = tools.REGISTRY.get(tools.resolve_name(name))
        if self.met and getattr(self, 'quality_told', None) is None and known is not None and known.access == 'propose':   # told to stop: only the look at how it is built comes after
            return [{'type': 'text', 'text': (f'Requirement {self.run["goal"]}, the goal of this build, passes.' if self.run.get('goal') else 'Every must requirement of this build passes.') + ' Make no more edits: reply with your short summary.'}], True
        if self.watch['closing'] and not self.met:   # told to stop (the same call again and again, no edit in many calls, going round in circles)
            return [{'type': 'text', 'text': 'No more tools: you were told to stop. Reply with your short summary now, with sizes in mm, and what blocked you.'}], True
        edits = usage['edit_steps']
        self._progress(f'Using {name.replace("_", " ")}')
        self._call({'function': {'name': name, 'arguments': arguments}}, self.begun, messages, usage)
        usage['seconds'] = runs.stamp(self.begun)
        told = self._after_calls(self.run, [{'function': {'name': name, 'arguments': arguments}}], edits, self.watch, messages)   # as Studio's own loop does
        if told:      # goes back with this call's answer: OpenCode has no turn of Studio's in between
            messages.append({'role': 'user', 'content': told})
        self._progress()
        self._read_told(self.context.root, self.run, messages)   # what the person typed on the card meanwhile goes back with the answer
        content, failed = [], False
        for row in messages:
            text = str(row.get('content') or '')
            if row.get('role') == 'tool':
                failed = ('"ok": false' in text[:60] or text.startswith('{"error": ')) and '"steer": true' not in text[-60_000:]   # a refusal is told with or without ok
            if len(text) > MAX_TEXT:
                text = text[:MAX_TEXT] + f'\n... cut here: the first {MAX_TEXT:,} of {len(text):,} characters. Ask for a narrower part to read the rest.'
            content.append({'type': 'text', 'text': text})
            if row.get('images') and self._text_only():
                content.append({'type': 'text', 'text': PICTURE_LEFT_OUT})
            else:
                content += [{'type': 'image', 'data': picture, 'mimeType': 'image/png'} for picture in row.get('images') or []]
        return content, failed

    def _text_only(self) -> bool:
        return text_only(self.context.root, self.client.full)

    # -- what it says -----------------------------------------------------------------------------------------------------------
    def _progress(self, text: str = '') -> None:
        usage = self.run['usage']
        self.run.update(message=text or 'Thinking', progress=min(0.85, 0.1 + 0.75 * usage['edit_steps'] / (usage['edit_steps'] + 12)))
        runs.save(self.context.root, self.run)

    def _flush_words(self) -> str:
        """What it wrote since its last tool call, as a note on the card (after what it thought before that)."""
        self._flush_thoughts()
        said, self.words = ''.join(self.words).strip(), []
        if said and getattr(self, 'activity', None) is not None:
            self.activity.note(said)
        return said

    def _flush_thoughts(self) -> None:
        """Its thinking comes in pieces, some of one word: kept together, and put on the card a paragraph at a time."""
        thought, self.thoughts = ''.join(self.thoughts).strip(), []
        if thought and getattr(self, 'activity', None) is not None:
            self.activity.note('', thought)

    def _hear(self, update: dict) -> None:
        """One ACP session/update."""
        kind, content = update.get('sessionUpdate'), update.get('content') if isinstance(update.get('content'), dict) else {}
        if kind == 'agent_message_chunk' and content.get('type') == 'text':
            self._flush_thoughts()
            if not self.words:
                self._progress('Writing')
            self.words.append(str(content.get('text') or ''))
        elif kind == 'agent_thought_chunk' and content.get('type') == 'text':
            if not self.thoughts:
                self._progress('Thinking')
            piece = str(content.get('text') or '')
            if self.thoughts and self.thoughts[-1][-1:] in {'.', '!', '?'} and piece[:1].isupper():   # one thought after another, sent without a space between
                piece = ' ' + piece
            self.thoughts.append(piece)
            if self.thoughts[-1].endswith('\n\n') or sum(map(len, self.thoughts)) > THOUGHT_CHARS:
                self._flush_thoughts()
        elif kind == 'usage_update' and isinstance(update.get('cost'), dict):   # what this conversation has cost so far, when the model is paid by use
            amount = update['cost'].get('amount')
            if isinstance(amount, (int, float)) and amount > 0:
                amount += self.team.usage['cost'] if self.team is not None else 0.0      # and what the agents that drew its parts cost
                self.run['usage'].update(cost=round(float(amount), 4), currency=str(update['cost'].get('currency') or 'USD')[:3])
        elif kind == 'tool_call':   # its own words before a call are a note, not the start of its answer
            self._flush_words()
        if kind == 'tool_call_update' and NO_PICTURES.search(json.dumps(update, ensure_ascii=False)[:4000]):
            mark_text_only(self.context.root, self.client.full)      # from now on its pictures go as numbers (PICTURE_LEFT_OUT)

    # -- the work ---------------------------------------------------------------------------------------------------------------
    def _first_words(self, messages: list, resumed: bool) -> tuple[str, list]:
        """(text, pictures) of the message to OpenCode. ACP has no system message: a new conversation starts with the rules."""
        images = [] if self._text_only() else messages[1].get('images') or []
        if resumed:   # a later message of the same chat: the rules again, since this message may be another kind of job (a product now, a question before)
            return f'{RULES_AGAIN}\n{messages[0]["content"]}\n\nThe person\'s message, in their own words:\n{self.say}{FOLLOW_UP}', images
        return f'{messages[0]["content"]}{CHAT_RULES}\n\n{messages[1]["content"]}\n\nThe person\'s message, in their own words:\n{self.say}', images

    def _loop(self, root, run, messages, started, usage, job, save) -> str:
        self.begun, self.job = started, job
        self._offer(run)
        stop = lambda: bool(job is not None and job.cancelled)
        with Bridge(self) as wire:
            save(f'Starting {agent_name(self.client.full)}', 0.1)
            session = None
            try:
                session = session_for(self.client.full, root)(self.studio_url, wire.key, run['project'])
                run['agent_session'] = session.open(self.client.full, self.earlier, self.think)
                if session.NAME == 'OpenCode':
                    wire.connected(stop)
                save('Thinking', 0.12)
                text, images = self._first_words(messages, session.resumed)
                final, checked = '', False
                while True:
                    why = session.prompt(text, images, on_update=self._hear, stop=stop)
                    if why == 'stopped':
                        raise design_agent._Stopped('cancel', 'a person stopped it')
                    final = self._flush_words() or final
                    told: list = []
                    self._read_told(root, run, told)
                    if told:   # typed while it wrote its last words
                        text, images = '\n'.join(row['content'] for row in told), ()
                        continue
                    if not checked and usage['edit_steps'] and run.get('attachments'):
                        checked = True
                        wrong = self._against_drawing(root, run, job, save)
                        if stop():
                            raise design_agent._Stopped('cancel', 'a person stopped it')
                        if wrong:
                            text, images = wrong, ()
                            continue
                    if why not in ('max_tokens', 'refusal', 'max_turn_requests'):
                        mend = self._product_round() or self._quality_round(run, draft=self.context.state['draft'], usage=usage, job=job, save=save)
                        if stop():
                            raise design_agent._Stopped('cancel', 'a person stopped it')
                        if mend:
                            self.watch['closing'] = False      # the mends are still open
                            text, images = mend, ()
                            continue
                        mend = self._said_done(root, final, usage, self.watch)      # its to-do list, its questions as prose, nothing changed: as Studio's own loop
                        if stop():
                            raise design_agent._Stopped('cancel', 'a person stopped it')
                        if mend:
                            text, images = mend, ()
                            continue
                    if why in ('max_tokens', 'refusal', 'max_turn_requests') and not final:
                        final = {'refusal': 'The model declined to answer.'}.get(why, 'The model ran out of room before it finished.')
                    return final
            except OpenCodeError as error:
                product_tools.close(self.context)
                run.update(**self._kept(self.context.state['draft']))
                raise design_agent._PlanFailed(str(error)) from error
            finally:
                self.stopping = True
                if self.team is not None:
                    self.team.stop()
                if session is not None:
                    session.close()

    def _product_round(self) -> str:
        """It says it is done while other agents still draw its parts: they are waited for here, and it hears only of what it has to do."""
        while self.team is not None and self.team.busy() and not product_tools.open_part(self.context):
            try:
                data = self.team.build(self.context)['data']
            except tools.ToolError:      # stopped, or a plan that is gone
                break
            if not self.team.busy() or data.get('asks') or data.get('the_person_said'):
                return f'The agents that draw the parts have news: {json.dumps(data, ensure_ascii=False)}'
        return super()._product_round()

    def _against_drawing(self, root, run: dict, job, save) -> str:
        """The finished part against the drawing that came with the message, which Studio's Drawing reader reads on its own, knowing nothing of
        what OpenCode read. What differs goes back to OpenCode once, to look at the drawing again and correct the part or say why it is
        right. Without a reader, or with its GPUs busy, the card says the part was not checked. -> what to tell OpenCode, or ''."""
        from mtstudio.harness import gpu_gate
        reader = self.reader
        if reader is None:
            run['drawing_check'] = 'Not checked against the drawing: no Drawing reader is set (Preferences > Assistant).'
            return ''
        if gpu_gate.enabled() and gpu_gate.on_this_pc(reader) and gpu_gate.holder():
            run['drawing_check'] = f'Not checked against the drawing: {gpu_gate.holder()}.'
            return ''
        save('Reading the drawing to check the part', 0.86)
        with gpu_gate.turn(root, run, job, reader):
            if not design_agent.read_drawing_first(root, run, reader, job):
                run['drawing_check'] = 'Not checked against the drawing: Studio could not read its sizes.'
                return ''
        wrong = design_agent.drawing_mismatches(root, run, self.context.state['draft'])
        run['drawing_check'] = '' if wrong else 'Checked against Studio\'s own reading of the drawing: every size it read matches.'
        if not wrong:
            return ''
        if getattr(self, 'activity', None) is not None:
            self.activity.note('Studio compared the part with the drawing: ' + wrong[0]['message'])
        return ('LOOM read the drawing on its own and compared your part with it. ' + wrong[0]['message'] + ' Either reading can be wrong. Look at the '
                'drawing again for each of these: correct the part where it is wrong, and where your reading is right leave it and say so in your answer.')

    def check_and_propose(self, root, run: dict, draft, summary: str, save) -> None:
        if draft.script:
            return super().check_and_propose(root, run, draft, summary, save)
        self._keep_made(run)
        self._answer(root, run, summary, save)   # nothing was changed: it answered


def maker(**options):
    """What design_agent.start calls to make the run's agent."""
    return lambda context, client, **rest: OpenCodeAgent(context, client, **options, **rest)
