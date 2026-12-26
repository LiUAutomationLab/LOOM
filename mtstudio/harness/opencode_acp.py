"""OpenCode as a background program, spoken to over the Agent Client Protocol (`opencode acp`: JSON-RPC, one message a line, on its standard
input and output). Editors drive an agent the same way: the client sends what the person says, the agent sends back its words, thoughts, plan
and tool calls as it works, and the tools it may use are an MCP server the client names.

This file knows the protocol and the process only. What OpenCode may do in Studio, and the run it works in, are in opencode_agent.py.

OpenCode runs with its own configuration and its own models (`models()`), on top of which Studio puts a closed permission list: every tool of
its own (shell, file edits, web, automations) is denied, and only the tools of the one MCP server given are allowed. The server is named in
the process's environment, not in a file, because its address carries the run's key.
"""
from __future__ import annotations

import json
import math
import os
import queue
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path

SERVER = 'mt-studio'
THINK = ('low', 'medium', 'high')   # what the Chat's model menu offers beside the model's own default
CALL_MS = 3 * 3600 * 1000      # one tool call may wait on the person (ask_person) or on a slow build
START_SECONDS = 60.0
LOCAL_PROVIDERS = {'ollama', 'lmstudio', 'llamacpp', 'llama.cpp'}
_MODELS: dict = {}


class OpenCodeError(RuntimeError):
    """What went wrong, in words for the person."""


def command() -> str:
    """The OpenCode program, or '' when it is not installed. MT_OPENCODE names another one (tests)."""
    return os.environ.get('MT_OPENCODE') or shutil.which('opencode') or ''


def _argv(program: str, *rest: str) -> list[str]:
    if program.endswith('.py'):   # the tests' stand-in
        import sys
        return [sys.executable, program, *rest]
    return [program, *rest]


def _quiet() -> dict:
    return {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {'start_new_session': True}


def kill_tree(process: subprocess.Popen) -> None:
    """End a process and everything it started. subprocess.run's timeout kills only the process it started: on 2026-12-11 `opencode run`'s
    child (`opencode serve --stdio`) kept the pipes open and the fair test waited 5 h 20 min past a 30-minute limit."""
    if os.name == 'nt':
        subprocess.run(['taskkill', '/PID', str(process.pid), '/T', '/F'], capture_output=True)
    else:
        try:
            os.killpg(process.pid, 9)
        except (ProcessLookupError, PermissionError):
            pass
    process.kill()


# -- which models -----------------------------------------------------------------------------------------------------------------
def online(model: str) -> bool:
    """Whether a model runs on someone else's computer: the drawing and the model's code then leave this PC. Anything not known to be
    here counts as online."""
    provider, _, name = str(model or '').partition('/')
    return provider not in LOCAL_PROVIDERS or bool(re.search(r'[:-]cloud$', name))


def label(model: str) -> str:
    """`ollama/eriktonon/qwen3.8-uncensored:27b` -> `qwen3.8-uncensored:27b`."""
    return str(model or '').split('/')[-1].removesuffix(':latest')


def _ask(*rest: str, seconds: float = 30.0) -> str:
    program = command()
    if not program:
        raise OpenCodeError('OpenCode is not installed on this computer.')
    try:
        done = subprocess.run(_argv(program, *rest), capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=seconds, cwd=str(work_folder()),
                              stdin=subprocess.DEVNULL, **({'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}))
    except (OSError, subprocess.TimeoutExpired) as error:
        raise OpenCodeError(f'OpenCode did not answer ({type(error).__name__}).') from error
    return done.stdout or ''


def version() -> str:
    found = re.search(r'\d+\.\d+[\w.\-]*', _ask('--version'))
    return found.group(0) if found else ''


def models(fresh: bool = False) -> list[dict]:
    """OpenCode's own models: [{'id', 'label', 'online'}], this PC's first. Kept for five minutes: asking starts the program."""
    kept = _MODELS.get('rows')
    if kept is not None and not fresh and time.monotonic() - _MODELS['at'] < (300 if kept else 60):   # an empty answer kept a minute too: asking starts the program each time (speed audit SPD-021)
        return kept
    seen = [line.strip() for line in _ask('models').splitlines()]
    rows = [{'id': name, 'label': label(name), 'online': online(name)} for name in dict.fromkeys(seen) if re.fullmatch(r'[\w.\-]+/\S+', name)]
    rows.sort(key=lambda row: row['online'])
    _MODELS.update(rows=rows, at=time.monotonic())
    return rows


def work_folder(project: str = '') -> Path:
    """Where OpenCode is started: an empty folder of its own, outside every repository, so it reads no project instructions of ours."""
    place = Path(os.environ.get('MT_OPENCODE_WORK') or Path.home() / '.mt-studio' / 'opencode')
    if project:
        place = place / re.sub(r'[^\w\- ]+', '_', project)
    place.mkdir(parents=True, exist_ok=True)
    return place


# OpenCode's own tools it keeps. With none, its free online models answer every request with "free limit reached" (seen 2026-12-12, while the
# same model answered `opencode acp` beside it). These only read, and only in the work folder: external_directory stays refused.
OWN_TOOLS = ('read', 'glob', 'grep')


def config(url: str, key: str) -> dict:
    """What Studio lays over the person's OpenCode settings for this one process."""
    offered = [{'action': f'{SERVER}_*', 'resource': '*', 'effect': 'allow'}] if url else []   # no url: a question that needs no tools (ask)
    return {'automations': False, 'share': 'disabled', 'snapshots': False, 'update': 'disable',
            'permissions': [{'action': '*', 'resource': '*', 'effect': 'deny'}, *({'action': name, 'resource': '*', 'effect': 'allow'} for name in OWN_TOOLS),
                            {'action': 'external_directory', 'resource': '*', 'effect': 'deny'}, *offered],
            'mcp': {'servers': {} if not url else {SERVER: {'type': 'remote', 'url': url, 'headers': {'X-MT-Run': key}, 'oauth': False, 'codemode': False,
                                         'timeout': {'startup': 30000, 'catalog': 60000, 'execution': CALL_MS}}}}}


# -- one working OpenCode ---------------------------------------------------------------------------------------------------------
class Session:
    """One `opencode acp` process and one conversation in it. `on_update(update)` gets every session/update of a prompt, in order, on the
    thread that called `prompt`. Another agent that speaks ACP is a subclass that says how it starts and what it is given (claude_acp.py)."""
    NAME = 'OpenCode'

    def __init__(self, url: str, key: str, project: str):
        self.url, self.key = url, key
        arguments, self.folder, environment = self._launch(project)
        try:
            self.process = subprocess.Popen(arguments, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, cwd=str(self.folder),
                                            env=environment, **_quiet())
        except OSError as error:
            raise OpenCodeError(f'{self.NAME} did not start: {error}') from error
        self.inbox: queue.Queue = queue.Queue()
        self.count, self.id, self.resumed = 0, '', False
        self.sending = threading.Lock()
        threading.Thread(target=self._read, daemon=True, name='opencode-acp').start()

    def _launch(self, project: str) -> tuple[list[str], Path, dict]:
        """(the command, the folder it works in, its environment)."""
        program = command()
        if not program:
            raise OpenCodeError('OpenCode is not installed on this computer. Install it from opencode.ai, then choose it again.')
        return (_argv(program, 'acp'), work_folder(project),
                {**os.environ, 'OPENCODE_CONFIG_CONTENT': json.dumps(config(self.url, self.key)), 'OPENCODE_DISABLE_CLAUDE_CODE': '1'})

    def _place(self) -> dict:
        """What a conversation is opened with. OpenCode has its tools from its configuration already."""
        return {'cwd': str(self.folder), 'mcpServers': []}

    def _plain(self, error: dict) -> str:
        return plain_error(error)

    def _read(self) -> None:
        for raw in self.process.stdout:
            try:
                self.inbox.put(json.loads(raw.decode('utf-8', 'replace')))
            except ValueError:   # a log line
                continue
        self.inbox.put(None)

    def _send(self, message: dict) -> None:
        try:
            with self.sending:
                self.process.stdin.write((json.dumps({'jsonrpc': '2.0', **message}) + '\n').encode('utf-8'))
                self.process.stdin.flush()
        except (OSError, ValueError) as error:
            if not self.id:   # it ended before it heard anything: what is in the inbox says so
                return
            raise OpenCodeError(f'{self.NAME} stopped working.') from error

    def _request(self, method: str, params: dict, *, seconds: float | None = START_SECONDS, on_update=None, stop=None) -> dict:
        """Send a request and wait for its answer, passing on the updates that come before it. `stop()` true ends the wait (None returned)."""
        self.count += 1
        number, deadline = self.count, time.monotonic() + seconds if seconds else None
        self._send({'id': number, 'method': method, 'params': params})
        while True:
            if stop is not None and stop():
                return {'stopped': True}
            if deadline and time.monotonic() > deadline:
                raise OpenCodeError(f'{self.NAME} did not answer within {int(seconds)} s.')
            try:
                message = self.inbox.get(timeout=0.25)
            except queue.Empty:
                continue
            if message is None:
                raise OpenCodeError(f'{self.NAME} stopped before it finished.' if self.id else f'{self.NAME} could not start on this computer: its program ended at once. '
                                    'Try it in a terminal to see why. On a computer an IT department looks after, a policy may block it.')
            if 'method' in message:
                if 'id' in message:
                    self._answer(message)
                elif message['method'] == 'session/update' and on_update is not None:
                    on_update((message.get('params') or {}).get('update') or {})
            elif message.get('id') == number:
                if message.get('error'):
                    raise OpenCodeError(self._plain(message['error']))
                return message.get('result') or {}

    def _answer(self, message: dict) -> None:
        """A request from OpenCode. A permission it asks for is refused: what it may use was allowed beforehand, so this is something else."""
        if message['method'] == 'session/request_permission':
            options = (message.get('params') or {}).get('options') or []
            no = next((row.get('optionId') for row in options if str(row.get('kind') or '').startswith('reject')), None)
            self._send({'id': message['id'], 'result': {'outcome': {'outcome': 'selected', 'optionId': no} if no else {'outcome': 'cancelled'}}})
        else:
            self._send({'id': message['id'], 'error': {'code': -32601, 'message': 'Not offered by LOOM.'}})

    def open(self, model: str, earlier: str = '', think: str = '') -> str:
        """Start a conversation, or take up an `earlier` one, with `model`. `resumed` says which. `think` is how much it thinks first (THINK),
        '' to leave that to the model. Returns its id."""
        self._request('initialize', {'protocolVersion': 1, 'clientCapabilities': {}, 'clientInfo': {'name': 'mt-studio', 'version': '1'}})
        place = self._place()
        if earlier:
            try:
                self._request('session/resume', {'sessionId': earlier, **place})
                self.id, self.resumed = earlier, True
            except OpenCodeError:   # deleted, or made by another version: a new one
                if self.process.poll() is not None:
                    raise
        if not self.id:
            self.id = str(self._request('session/new', place).get('sessionId') or '')
        if not self.id:
            raise OpenCodeError(f'{self.NAME} opened no conversation.')
        if model:
            offered = self._request('session/set_config_option', {'sessionId': self.id, 'configId': 'model', 'value': model})
            self._think(offered.get('configOptions'), think)
        return self.id

    def _think(self, options, wanted: str) -> None:
        """Ask the model to think as much as the person chose, when it has such a setting. Some models send their thinking only then: Muse Ember sends
        none at its own default and a line or two at low, medium and high (tried 2026-12-13)."""
        row = next((row for row in options or [] if isinstance(row, dict) and row.get('category') == 'thought_level'), None)
        if wanted not in THINK or row is None or not any(choice.get('value') == wanted for choice in row.get('options') or [] if isinstance(choice, dict)):
            return
        try:
            self._request('session/set_config_option', {'sessionId': self.id, 'configId': row.get('id'), 'value': wanted})
        except OpenCodeError:   # a nicety: the message goes out all the same
            if self.process.poll() is not None:
                raise

    def prompt(self, text: str, images=(), *, on_update=None, stop=None) -> str:
        """Say something and wait until it has finished working. Returns why it stopped: end_turn, max_tokens, refusal ... or 'stopped'."""
        blocks = [{'type': 'text', 'text': text}] + [{'type': 'image', 'data': data, 'mimeType': picture_type(data)} for data in images]
        done = self._request('session/prompt', {'sessionId': self.id, 'prompt': blocks}, seconds=None, on_update=on_update, stop=stop)
        if done.get('stopped'):
            self._send({'method': 'session/cancel', 'params': {'sessionId': self.id}})
            return 'stopped'
        return str(done.get('stopReason') or 'end_turn')

    def close(self) -> None:
        """End the process. Its conversation stays in OpenCode's own history, to be taken up by the next message."""
        if self.process.poll() is None:
            try:
                self.process.stdin.close()   # it ends by itself when its input ends, and saves first
                self.process.wait(3)
            except (OSError, subprocess.TimeoutExpired):
                pass
        if self.process.poll() is None:
            kill_tree(self.process)


def picture_type(data: str) -> str:
    """The type of a base64 picture, by its first bytes."""
    return 'image/jpeg' if data.startswith('/9j/') else 'image/webp' if data.startswith('UklGR') else 'image/gif' if data.startswith('R0lGOD') else 'image/png'


def plain_error(error: dict) -> str:
    """An ACP error as one sentence for the person."""
    data = error.get('data') if isinstance(error.get('data'), dict) else {}
    text = re.sub(r'^Internal error:\s*', '', str(error.get('message') or 'OpenCode could not go on.')).strip()
    wait = data.get('retryAfterMs')
    if data.get('status') == 429 or 'limit' in str(data.get('errorName') or ''):
        left = wait / 60000 if isinstance(wait, (int, float)) and wait > 0 else 0   # minutes: a short wait was told as "about 1 h" (2026-12-14)
        after = '' if not left else f' It opens again in about {round(left / 60)} h.' if left >= 90 else f' It opens again in about {max(1, math.ceil(left))} min.'
        return f'OpenCode says the free limit of this model is used up.{after} Until then, choose another model in the Chat\'s model menu.'
    return text[:400]


def session_for(model: str, root):
    """What opens a conversation with `model`: the Claude Agent for its own models (claude_acp.py), else OpenCode."""
    from mtstudio.harness import claude_acp
    return claude_acp.opener(root) if claude_acp.mine(model) else Session


def agent_name(model: str) -> str:
    from mtstudio.harness import claude_acp
    return claude_acp.NAME if claude_acp.mine(model) else Session.NAME


def refusal(root, model: str) -> str:
    """Why this model may not be used in the Chat now, for the person, or '' when it may."""
    from mtstudio.harness import claude_acp
    if claude_acp.mine(model):
        return claude_acp.refusal(root, model)
    if not command():
        return 'OpenCode is not installed on this computer. Install it from opencode.ai, or choose another model.'
    if not model:
        return 'Choose one of OpenCode\'s models in the Chat\'s model menu.'
    allowed = use(root)
    if allowed == 'off' or (allowed == 'local' and online(model)):
        return 'This OpenCode model is not allowed in the Chat. Choose another in the model menu, or change it under Preferences > Outside agents.'
    return ''


def ask(model: str, text: str, *, root=None, stop=None) -> str:
    """One question to one of OpenCode's models (or the Claude Agent's), with none of Studio's tools. Returns what it answered."""
    words = []

    def hear(update):
        content = update.get('content') if isinstance(update.get('content'), dict) else {}
        if update.get('sessionUpdate') == 'agent_message_chunk' and content.get('type') == 'text':
            words.append(str(content.get('text') or ''))
    session = session_for(model, root)('', '', '')
    try:
        session.open(model)
        session.prompt(text, on_update=hear, stop=stop)
    finally:
        session.close()
    return ''.join(words)


# -- the person's setting ---------------------------------------------------------------------------------------------------------
USES = ('off', 'local', 'all')   # in the Chat's model menu: not there, models on this PC only, every model


def _settings_path(root) -> Path:
    return Path(root).resolve().parent / 'output' / 'mcp' / 'opencode.json'


def use(root) -> str:
    try:
        found = json.loads(_settings_path(root).read_text(encoding='utf-8')).get('use', 'all')      # another setting may be the only one kept
    except FileNotFoundError:
        return 'all'
    except (OSError, ValueError, AttributeError):
        return 'local'   # a setting that cannot be read is not a yes to sending anything off this PC
    return found if found in USES else 'local'


def save_use(root, value: str) -> str:
    if value not in USES:
        raise ValueError(f'OpenCode in the Chat is one of {", ".join(USES)}.')
    _keep(root, use=value)
    return value


BUILDERS, MOST_BUILDERS = 3, 6   # agents that draw the parts of a product at the same time (product_team.py)


def builders(root) -> int:
    found = kept(root).get('builders')
    return min(MOST_BUILDERS, max(1, found)) if isinstance(found, int) else BUILDERS


def save_builders(root, value) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or not 1 <= value <= MOST_BUILDERS:
        raise ValueError(f'Between 1 and {MOST_BUILDERS} agents can draw parts at the same time.')
    _keep(root, builders=value)
    return value


def kept(root) -> dict:
    """The settings file: {'use': for OpenCode, 'claude': for the Claude Agent}."""
    try:
        found = json.loads(_settings_path(root).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def _keep(root, **values) -> None:
    path = _settings_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({**kept(root), **values}), encoding='utf-8')


NO_PICTURES = re.compile(r'(does not|doesn.t|cannot) (support|read|accept) image', re.I)   # OpenCode's words when a picture reaches a text-only model
PICTURE_LEFT_OUT = ('(A picture was left out here: this model reads no pictures. Judge by the numbers instead: size_m, bounds_m and body counts of a '
                    'screenshot, sizes and text of a web page, and assembly_state, draft_measure and the clash tools for how parts sit. Never say you saw it.)')


def text_only(root, model: str) -> bool:
    """A model OpenCode has said cannot read pictures (floor lamp, 2026-12-19: the lead "saw" screenshots its model could not read)."""
    return bool(model) and model in (kept(root).get('text_only') or [])


def mark_text_only(root, model: str) -> None:
    if model and not text_only(root, model):
        _keep(root, text_only=sorted({*(kept(root).get('text_only') or []), model}))


def status(root, fresh: bool = False) -> dict:
    """For the Chat's model menu and Preferences: whether OpenCode is here, and which of its models the person lets the Chat use."""
    chosen = use(root)
    out = {'installed': bool(command()), 'use': chosen, 'builders': builders(root), 'most_builders': MOST_BUILDERS, 'version': '', 'models': [], 'hidden': 0, 'problem': ''}
    if not out['installed']:
        return out
    try:
        if 'version' not in _MODELS or fresh:     # asked once per Studio run, also when it said nothing (it starts the program)
            _MODELS['version'] = version()
        out['version'] = _MODELS['version']
        rows = models(fresh)
        out['models'] = [] if chosen == 'off' else [row for row in rows if chosen == 'all' or not row['online']]
        out['hidden'] = len(rows) - len(out['models'])
    except OpenCodeError as error:
        out['problem'] = str(error)
    return out
