"""LOOM as an MCP server: an outside agent (Claude Desktop, Claude Code, another tool) reads the project's documents through the same tools Studio's own chat uses.

    .venv\\Scripts\\python -m mtstudio.harness.mcp_server --library-root model_library --project Plate

speaks the Model Context Protocol on standard input and output (one JSON message per line, the form `mcp_client.py` speaks too). It offers the `doc` tools
(find, read, lookup, compare, applicable, closure, search ...) by the names `doc_find`, `doc_lookup`, and so on. What an outside agent may do is narrower than what
Studio's own chat may do, and it is decided here in code, not by the agent:

* Only `read` tools are offered unless a person starts the server with `--allow read,propose`. A `propose` tool makes a proposal that a person approves in Studio; it changes
  no document by itself.
* `act` tools (sign a review, write a pack, bind a value into a document) and `reach` tools (fetch from the web or another MCP server) are never offered, whatever the flags
  say: those are a person's decisions, made in Studio.
* One project at a time (`--project`), or the shared Standards only when none is given. The library root is fixed when the server starts; an agent cannot point it elsewhere.
  To change project without restarting the client, start with `--project-file <file>` instead: the file holds a project name (one line), is read again before every request, and a
  person changes it (`Set-Content project.txt Plate`). An empty or missing file means the shared Standards only; a name that is not a project of the library is an error the agent reads.
* A wrong request comes back as an error result an agent can read and correct, as it does for the chat; nothing a tool raises reaches the connection.

Every answer is the tool's own envelope (data, sources, error, hint) as JSON text, so an agent can cite what it read by the same references Studio shows.

Registering it with Claude Desktop or Claude Code (in the client's MCP settings):

    {"mcpServers": {"mt-studio-documents": {"command": "<LOOM folder>\\\\.venv\\\\Scripts\\\\python.exe",
                                            "args": ["-m", "mtstudio.harness.mcp_server", "--library-root", "<LOOM folder>\\\\model_library", "--project", "Plate"],
                                            "cwd": "<LOOM folder>"}}}

Deliberately not here: HTTP transports, resources and prompts, sampling, OAuth (as in the client). Add them when a client needs them.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import sys
from pathlib import Path

from mtstudio.documents import library
from mtstudio.harness import tools
from mtstudio.harness import doc_tools, knowledge_tools  # noqa: F401  (importing registers the doc.* and kg.* tools and their facilities)

PROTOCOL = '2024-11-05'
SUPPORTED = ('2024-11-05', '2025-03-26', '2025-06-18', '2025-11-25')
NEVER = ('act', 'reach', 'screen')    # a person's decisions, made in Studio
OFFERABLE = ('read', 'propose')
MAX_TEXT = 200_000
VERSION = '1'
STANDARDS_ONLY = ''   # the empty project name: the Standards alone (`None` would mean every project, which an outside agent must not get by omission)


def _schema(tool: tools.Tool) -> dict:
    properties = {}
    for param in tool.params:
        spec = tools.param_schema(param)
        if not param.required and param.default is not None:
            spec['default'] = param.default
        properties[param.name] = spec
    return {'type': 'object', 'properties': properties, 'required': [param.name for param in tool.params if param.required]}


class DocumentServer:
    """The protocol over a ToolContext. `handle` takes one decoded message and returns the reply, or None for a notification."""

    def __init__(self, root, *, project: str | None = None, groups: tuple = ('doc',), allow: tuple = ('read',), project_file: Path | None = None):
        allowed = tuple(dict.fromkeys(allow))
        refused = [access for access in allowed if access not in OFFERABLE]
        if refused:
            raise ValueError(f'An outside agent may not be offered {", ".join(refused)} tools: {", ".join(NEVER)} are a person\'s decisions, made in Studio. Offerable: {", ".join(OFFERABLE)}.')
        self.root, self.project_file = Path(root), (Path(project_file) if project_file else None)
        self.context = tools.ToolContext(root, project=project or STANDARDS_ONLY, allow=allowed)
        self.groups, self.allow = tuple(groups), allowed

    def _follow_project_file(self) -> str | None:
        """The project named in `--project-file`, read now; the context is rebuilt when it changed. Returns a reason when the name is not a project."""
        if self.project_file is None:
            return None
        try:
            name = self.project_file.read_text(encoding='utf-8-sig').strip().splitlines()[0].strip() if self.project_file.exists() else ''
        except (OSError, IndexError):
            name = ''
        name = name or STANDARDS_ONLY
        if name != self.context.project:
            if name != STANDARDS_ONLY and not any((self.root / folder / name).is_dir() for folder in (library.USER,)):
                return f'{name!r} is not a project of this library (User Library/{name}). Ask the person to correct {self.project_file.name}.'
            self.context = tools.ToolContext(self.root, project=name, allow=self.allow)

        return None

    # ----- what is offered -----
    def offered(self) -> list[tools.Tool]:
        return [tools.REGISTRY[key] for key in sorted(tools.REGISTRY)
                if tools.REGISTRY[key].access in self.allow and key.partition('.')[0] in self.groups]

    def listing(self) -> list[dict]:
        return [{'name': tool.id.replace('.', '_'), 'description': f'{tool.description} (access: {tool.access})', 'inputSchema': _schema(tool)} for tool in self.offered()]

    # ----- the protocol -----
    def handle(self, message) -> dict | None:
        if not isinstance(message, dict) or message.get('jsonrpc') != '2.0':
            return self._error(message.get('id') if isinstance(message, dict) else None, -32600, 'Not a JSON-RPC 2.0 message.')
        method, identifier, params = message.get('method'), message.get('id'), message.get('params') or {}
        if 'id' not in message:      # a notification (initialized, cancelled ...): nothing to answer
            return None
        if not isinstance(method, str):
            return self._error(identifier, -32600, 'A request needs a method.')
        try:
            if method == 'initialize':
                asked = params.get('protocolVersion') if isinstance(params, dict) else None
                return self._result(identifier, {'protocolVersion': asked if asked in SUPPORTED else PROTOCOL, 'capabilities': {'tools': {'listChanged': False}},
                                                 'serverInfo': {'name': 'mt-studio-documents', 'version': VERSION},
                                                 'instructions': 'The documents of a LOOM project: standards, specifications, tables and mail, each unit with a reference you can cite. '
                                                                 'Start with doc_overview or doc_find; read a table with doc_lookup (it refuses rather than guess between rows).'})
            if method == 'ping':
                return self._result(identifier, {})
            if method == 'tools/list':
                return self._result(identifier, {'tools': self.listing()})
            if method == 'tools/call':
                return self._call(identifier, params if isinstance(params, dict) else {})
        except Exception as error:   # noqa: BLE001 - the connection must survive whatever a request does
            return self._error(identifier, -32603, f'{type(error).__name__}: {error}')
        return self._error(identifier, -32601, f'Method not found: {method}')

    def _call(self, identifier, params: dict) -> dict:
        name = params.get('name')
        if not isinstance(name, str):
            return self._error(identifier, -32602, 'tools/call needs a tool name.')
        tool = next((tool for tool in self.offered() if tool.id.replace('.', '_') == name or tool.id == name), None)
        if tool is None:
            return self._error(identifier, -32602, f'Unknown tool {name!r}. Offered: {", ".join(t.id.replace(".", "_") for t in self.offered())}.')
        refusal = self._follow_project_file()
        if refusal:
            return self._result(identifier, {'content': [{'type': 'text', 'text': json.dumps({'tool': tool.id, 'ok': False, 'data': None, 'sources': [], 'error': refusal}, ensure_ascii=False)}], 'isError': True})
        with contextlib.redirect_stdout(sys.stderr):    # whatever a tool prints is a log line, never part of the conversation
            envelope = tools.call(tool.id, self.context, params.get('arguments'))
        text = json.dumps(envelope, ensure_ascii=False, default=str)
        if len(text) > MAX_TEXT:
            envelope = {**envelope, 'data': None, 'sources': [], 'ok': False, 'error': f'The answer is {len(text):,} characters, more than this server sends in one reply. Ask for less (a narrower query, a smaller limit).'}
            text = json.dumps(envelope, ensure_ascii=False)
        return self._result(identifier, {'content': [{'type': 'text', 'text': text}], 'isError': not envelope['ok']})

    @staticmethod
    def _result(identifier, result: dict) -> dict:
        return {'jsonrpc': '2.0', 'id': identifier, 'result': result}

    @staticmethod
    def _error(identifier, code: int, message: str) -> dict:
        return {'jsonrpc': '2.0', 'id': identifier, 'error': {'code': code, 'message': message}}

    # ----- the connection -----
    def serve(self, source, sink) -> None:
        for line in source:
            line = line.strip()
            if not line:
                continue
            try:
                message = json.loads(line)
            except ValueError:
                reply = self._error(None, -32700, 'Parse error: one JSON message per line.')
            else:
                batch = message if isinstance(message, list) else [message]
                replies = [reply for reply in (self.handle(item) for item in batch) if reply is not None]
                reply = (replies if isinstance(message, list) else replies[0]) if replies else None
            if reply is not None:
                sink.write(json.dumps(reply, ensure_ascii=False) + '\n')
                sink.flush()


STUDIO_INSTRUCTIONS = ('LOOM, a parametric CAD app whose models are written in the MT language. '
                       'START with studio_task (the model and your task in a sentence): it gives what Studio\'s own agents are handed before they start, '
                       'the brief your hand-in is measured against, the skill for the task with a worked example that builds, how to build (the tools in order) '
                       'and the project\'s drawing as a picture. Follow that skill: it decides how the part is built. '
                       'Find models with studio_projects, read one with studio_read_mt, see it with studio_build and studio_screenshot. '
                       'To change one: draft_open it (its answer says whether the file is a part, an assembly or a document and names the skills for that: read those first), then for a part from nothing the one-step part tools (part_sketch, part_extrude, part_cut, part_join, part_pattern, '
                       'part_mirror, and part_component to make bodies a part of an assembly), for an assembly the one-step assembly tools (assembly_attach moves a part onto a face of another and '
                       'holds it, assembly_place, assembly_repeat, assembly_fasten, assembly_group, assembly_explode, part_material, and assembly_state to see how each part is held); for other changes draft_insert, draft_set_input, draft_set_parameter or draft_apply (the commands the Studio buttons run; '
                       'the compiler checks every step and nothing is saved). Not sure of a name? mt_reference(topic) gives the exact sketch statement forms, the '
                       'classes, tools and skills for a topic in a line each, never guess one. A part from a drawing: part_sources first (where each size '
                       'comes from; never the volume). Sketch statements: mt_grammar (such as "sketch linear pattern"); other skills: '
                       'skill_list and skill_read; class inputs: mt_describe_class and mt_find_usage (a real use to copy). Check with draft_verify, '
                       'draft_validate (a part from a drawing) and studio_screenshot, and hand in with studio_submit (with the name of your model, so a person can tell proposals from several agents apart). A person then reviews it in Studio '
                       '(Orchestrate > Proposals) and decides. The person can watch your work live there: give a tool call a short `note` when you '
                       'start something new, so they can follow why.')
NOTE_HELP = ('Optional: one short line on what you are doing and why ("reading the Sketch inputs before the base outline"). '
             'It is shown live to the person watching in Studio, between your tool calls.')
RESOURCES = {   # read-only text an outside assistant may read as context: the feature registry's map and what it still lacks
    'registry://map': ('Capability map', 'What LOOM can do, grouped (the feature registry).', 'docs/feature_registry/CAPABILITY_MAP.md'),
    'registry://coverage': ('Registry coverage', 'What the feature records still lack.', 'docs/feature_registry/COVERAGE.md'),
}
REPO = Path(__file__).resolve().parents[2]


class StudioServer(DocumentServer):
    """One outside agent's connection to a Studio: every read and propose tool, one draft, the in-app agents' rules.

    With `settings_root` (the running Studio), the access level and the pinned project are read from the person's settings before every request
    (outside_agent.read_settings), so a person who turns access down in Studio is obeyed at once. Without it (a stdio server a person started),
    `allow` and `project` are what the person passed on the command line."""

    def __init__(self, root, *, allow: tuple = ('read',), project: str | None = None, settings_root=None, groups: tuple | None = None):
        from mtstudio.harness import design_agent, outside_agent, plugin_from_words, skill_from_words, studio_tools, view_tools  # noqa: F401  (importing registers every agent tool)
        self.settings_root = Path(settings_root) if settings_root else None
        self.fixed_project = project or ''
        super().__init__(root, project=project or STANDARDS_ONLY, groups=groups or (), allow=allow)
        self.context.state['pinned_project'] = self.fixed_project
        self.all_groups = groups is None
        self.refresh()

    def refresh(self) -> str:
        """Read the person's settings again (when this serves a running Studio). Returns the access level."""
        from mtstudio.harness import outside_agent
        if self.settings_root is None:
            return 'propose' if 'propose' in self.allow else 'read'
        settings = outside_agent.read_settings(self.settings_root)
        self.allow = outside_agent.ALLOW[settings['access']]
        self.context.allow = set(self.allow)
        pinned = settings['project']
        if pinned != self.context.state.get('pinned_project'):
            self.context.state['pinned_project'] = pinned
            self.context.project = pinned or STANDARDS_ONLY
            draft = self.context.state.get('draft')
            if draft is not None and pinned and outside_agent.project_of(draft.source_path) != pinned:
                self.context.state.pop('draft', None)   # the person narrowed the scope: a draft outside it is dropped
        return settings['access']

    def offered(self) -> list[tools.Tool]:
        return [tools.REGISTRY[key] for key in sorted(tools.REGISTRY)
                if tools.REGISTRY[key].access in self.allow and tools.REGISTRY[key].access in OFFERABLE and (self.all_groups or key.partition('.')[0] in self.groups)]

    def listing(self) -> list[dict]:
        """Every tool also takes an optional `note`: one line on what the agent is doing and why, shown live to the person in Studio
        (Orchestrate > Proposals). Studio never sees an outside model's thinking; this is what it chooses to say."""
        rows = super().listing()
        for row in rows:
            properties = row['inputSchema'].setdefault('properties', {})
            properties.setdefault('note', {'type': 'string', 'description': NOTE_HELP})
        return rows

    def log(self):
        """This session's live activity log (run_activity.OutsideLog), made on first use; its key is kept with the session across a restart."""
        from mtstudio.harness import run_activity
        found = getattr(self, '_log', None)
        if found is None:
            found = self._log = run_activity.OutsideLog(self.root, self.context.state.get('live_key') or '', self.context.state.get('client_name') or '')
            self.context.state['live_key'] = found.key
        found.client = self.context.state.get('client_name') or found.client
        draft = self.context.state.get('draft')
        if draft is not None and not found.project:   # a session restored after a restart, its draft already open
            from mtstudio.harness import outside_agent
            found.located(outside_agent.project_of(draft.source_path), draft.source_path)
        return found

    def handle(self, message) -> dict | None:
        if isinstance(message, dict) and message.get('method') == 'initialize' and 'id' in message:
            params = message.get('params') if isinstance(message.get('params'), dict) else {}
            client = params.get('clientInfo') if isinstance(params.get('clientInfo'), dict) else {}
            self.context.state['client_name'] = str(client.get('name') or 'outside agent')[:60]
            asked = params.get('protocolVersion')
            return self._result(message['id'], {'protocolVersion': asked if asked in SUPPORTED else PROTOCOL,
                                                 'capabilities': {'tools': {'listChanged': False}, 'resources': {'listChanged': False}},
                                                 'serverInfo': {'name': 'mt-studio', 'version': VERSION}, 'instructions': STUDIO_INSTRUCTIONS})
        if isinstance(message, dict) and message.get('method') in {'resources/list', 'resources/read', 'resources/templates/list'} and 'id' in message:
            return self._resources(message['id'], message['method'], message.get('params') if isinstance(message.get('params'), dict) else {})
        if isinstance(message, dict) and message.get('method') == 'tools/list':
            self.refresh()
        return super().handle(message)

    def _resources(self, identifier, method: str, params: dict) -> dict:
        if method == 'resources/templates/list':
            return self._result(identifier, {'resourceTemplates': []})
        if method == 'resources/list':
            return self._result(identifier, {'resources': [{'uri': uri, 'name': name, 'description': text, 'mimeType': 'text/markdown'} for uri, (name, text, _) in RESOURCES.items()]})
        uri = params.get('uri')
        if uri not in RESOURCES:
            return self._error(identifier, -32002, f'Resource not found: {uri}')
        file = REPO / RESOURCES[uri][2]
        text = file.read_text(encoding='utf-8') if file.is_file() else '(not built yet: run tools/build_feature_registry.py)'
        return self._result(identifier, {'contents': [{'uri': uri, 'mimeType': 'text/markdown', 'text': text[:MAX_TEXT]}]})

    def _call(self, identifier, params: dict) -> dict:
        from mtstudio.harness import outside_agent
        if self.refresh() == 'off':
            return self._error(identifier, -32001, 'A person has turned outside agents off in this Studio.')
        name = params.get('name')
        tool = next((tool for tool in self.offered() if isinstance(name, str) and (tool.id.replace('.', '_') == name or tool.id == name)), None)
        if tool is None:
            return super()._call(identifier, params)   # the refusal names what is offered
        arguments = params.get('arguments') if isinstance(params.get('arguments'), dict) else {}
        note = ''
        if 'note' in arguments and not any(param.name == 'note' for param in tool.params):   # a line for the person watching, not an input of the tool
            arguments = dict(arguments)
            note = ' '.join(str(arguments.pop('note') or '').split())[:600]
        log = self.log()
        named = str(arguments.get('source_path') or '').replace('\\', '/')
        if outside_agent.project_of(named):   # a call about a model of a project goes in that project's log (one MCP session may serve many runs)
            log.located(outside_agent.project_of(named), named)
        index = log.call(tool.id, arguments, note)
        envelope = self._call_tool(tool, arguments)
        if tool.id == 'draft.open' and envelope['ok']:
            draft = self.context.state.get('draft')
            if draft is not None:
                log.located(outside_agent.project_of(draft.source_path), draft.source_path)
        log.done(index, envelope)
        if tool.id == 'studio.submit' and envelope['ok'] and isinstance(envelope.get('data'), dict) and envelope['data'].get('run'):
            log.hand_in({'project': envelope['data'].get('project'), 'id': envelope['data']['run']})
        return self._reply(identifier, envelope)

    def _call_tool(self, tool, arguments: dict) -> dict:
        from mtstudio.harness import outside_agent
        if tool.id == 'draft.open':   # a draft is opened only inside a User Library project, and inside the pinned one when a person pinned one
            path = str(arguments.get('source_path') or '').replace('\\', '/')
            refusal = '' if outside_agent.project_of(path) else 'An outside agent can open a draft only of a model in a User Library project (User Library/<Project>/<Model>.mt).'
            if not refusal:
                try:
                    outside_agent.in_scope(self.context, path)
                except tools.ToolError as error:
                    refusal = f'{error} {error.hint}'
            if refusal:
                return {'tool': tool.id, 'ok': False, 'data': None, 'sources': [], 'error': refusal, 'refused_here': True}
        with contextlib.redirect_stdout(sys.stderr):
            envelope = tools.call(tool.id, self.context, arguments)
        if tool.id == 'draft.open' and envelope['ok']:
            try:
                outside_agent.policy(self.context, self.context.state['draft'])
            except ValueError as error:   # a damaged rules file: no draft rather than a draft without its guards
                self.context.state.pop('draft', None)
                envelope.update(ok=False, data=None, error=f'The project\'s rules could not be read, so no draft was opened: {error}')
        outside_agent.note_call(self.context, envelope)
        return envelope

    def _reply(self, identifier, envelope: dict) -> dict:
        if envelope.pop('refused_here', False):
            return self._text(identifier, envelope, error=True)   # a refusal made here, before the tool ran: sent as it always was
        content = []
        data = envelope.get('data')
        if envelope['ok'] and isinstance(data, dict) and isinstance(data.get('image'), dict) and data['image'].get('base64'):
            image = data['image']
            content.append({'type': 'image', 'data': image['base64'], 'mimeType': image.get('mime', 'image/png')})
            envelope = {**envelope, 'data': {key: value for key, value in data.items() if key != 'image'}}
        text = json.dumps(envelope, ensure_ascii=False, default=str)
        if len(text) > MAX_TEXT:
            envelope = {**envelope, 'data': None, 'sources': [], 'ok': False, 'error': f'The answer is {len(text):,} characters, more than this server sends in one reply. Ask for less.'}
            text, content = json.dumps(envelope, ensure_ascii=False), []
        return self._result(identifier, {'content': content + [{'type': 'text', 'text': text}], 'isError': not envelope['ok']})

    def _text(self, identifier, envelope: dict, *, error: bool) -> dict:
        return self._result(identifier, {'content': [{'type': 'text', 'text': json.dumps(envelope, ensure_ascii=False)}], 'isError': error})


class HttpSessions:
    """MCP over HTTP inside a running Studio (the Streamable HTTP transport, JSON replies only): POST /mcp with one JSON-RPC message or a batch.

    `initialize` opens a session and the reply carries `Mcp-Session-Id`; every later request sends it back. Each session is one StudioServer: one
    draft, its own trace. Sessions idle for longer than IDLE seconds are dropped; at most LIMIT are kept (the oldest goes)."""
    IDLE, LIMIT = 4 * 3600, 16

    def __init__(self, root):
        import threading
        self.root = Path(root)
        self.sessions: dict[str, tuple] = {}    # id -> (server, lock, last used)
        self.guard = threading.Lock()

    def _open(self):
        import secrets
        import threading
        import time
        with self.guard:
            now = time.monotonic()
            for key in [key for key, (_, _, used) in self.sessions.items() if now - used > self.IDLE]:
                self.sessions.pop(key, None)
            while len(self.sessions) >= self.LIMIT:
                self.sessions.pop(min(self.sessions, key=lambda key: self.sessions[key][2]))
            identifier = secrets.token_urlsafe(18)
            server = StudioServer(self.root, allow=('read', 'propose'), settings_root=self.root)
            self.sessions[identifier] = (server, threading.Lock(), now)
            return identifier, server, self.sessions[identifier][1]

    def _find(self, identifier):
        import time
        with self.guard:
            entry = self.sessions.get(identifier or '')
            if entry is None:
                entry = self._restore(identifier)   # the Studio restarted (an update) while an agent worked: its draft comes back
                if entry is None:
                    return None
            self.sessions[identifier] = (entry[0], entry[1], time.monotonic())
            return entry[0], entry[1]

    # A session's draft is kept on disk after every call, so a Studio restart does not lose an outside agent's work (2026-12-10: two
    # cloud models lost their drafts when 3031 was updated mid-run and thought another session had taken them).
    KEPT = ('client_name', 'trace', 'seen', 'size_sources', 'drawing_task', 'validated', 'bindings', 'live_key')

    def _kept(self, identifier) -> Path | None:
        import re as _re
        if not identifier or not _re.fullmatch(r'[A-Za-z0-9_-]{8,64}', identifier):
            return None
        return self.root / '.mcp-sessions' / f'{identifier}.json'

    def keep(self, identifier, server) -> None:
        path = self._kept(identifier)
        if path is None:
            return
        state = server.context.state
        draft = state.get('draft')
        record = {'state': {key: state[key] for key in self.KEPT if key in state},
                  'draft': {'kind': getattr(draft, 'kind', 'model'), 'source_path': draft.source_path, 'base': draft.base,
                            'script': [{key: step[key] for key in ('command', 'params', 'summary') if key in step} for step in draft.script]} if draft is not None else None}
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_suffix('.tmp')
            temporary.write_text(json.dumps(record, default=str), encoding='utf-8')
            temporary.replace(path)
        except OSError:
            pass   # keeping is a convenience: a full disk never fails the agent's call

    def _restore(self, identifier):
        import threading
        import time
        path = self._kept(identifier)
        if path is None or not path.is_file() or time.time() - path.stat().st_mtime > self.IDLE:
            return None
        try:
            record = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return None
        server = StudioServer(self.root, allow=('read', 'propose'), settings_root=self.root)
        server.context.state.update(record.get('state') or {})
        kept = record.get('draft')
        if kept:
            from mtstudio.harness.draft import Draft
            from mtstudio.harness.drawing_draft import DrawingDraft
            cls = DrawingDraft if kept.get('kind') == 'drawing' else Draft
            try:
                draft, failed = cls.replay(self.root, kept['source_path'], kept['base'], kept['script'])
            except (OSError, ValueError, KeyError):
                draft, failed = None, True
            if draft is not None and not failed:
                server.context.state['draft'] = draft
        return server, threading.Lock(), time.monotonic()

    def close(self, identifier) -> bool:
        path = self._kept(identifier)
        if path is not None:
            path.unlink(missing_ok=True)
        with self.guard:
            return self.sessions.pop(identifier or '', None) is not None

    def post(self, body: bytes, session_id: str | None) -> tuple[int, dict, dict | list | None]:
        """(HTTP status, extra headers, JSON reply or None)."""
        from mtstudio.harness import outside_agent
        if outside_agent.read_settings(self.root)['access'] == 'off':
            return 403, {}, {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32001, 'message': 'Outside agents are off in this Studio. A person turns them on in Preferences (or starts the Studio with --mcp propose).'}}
        try:
            message = json.loads(body.decode('utf-8'))
        except (ValueError, UnicodeDecodeError):
            return 400, {}, {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32700, 'message': 'Parse error: the body is one JSON-RPC message or a batch.'}}
        batch = message if isinstance(message, list) else [message]
        initializing = any(isinstance(item, dict) and item.get('method') == 'initialize' for item in batch)
        headers = {}
        if initializing:
            identifier, server, lock = self._open()
            headers['Mcp-Session-Id'] = identifier
        else:
            found = self._find(session_id)
            if found is None:
                code = 404 if session_id else 400
                return code, {}, {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32000, 'message': 'Unknown or expired session: initialize again.' if session_id else 'Send Mcp-Session-Id (from the initialize reply).'}}
            server, lock = found
        with lock:
            replies = [reply for reply in (server.handle(item) for item in batch) if reply is not None]
            if any(isinstance(item, dict) and item.get('method') == 'tools/call' for item in batch):
                self.keep(headers.get('Mcp-Session-Id') or session_id, server)
        if not replies:
            return 202, headers, None
        return 200, headers, (replies if isinstance(message, list) else replies[0])


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description='Serve the documents of a LOOM project over the Model Context Protocol (standard input and output).')
    parser.add_argument('--library-root', type=Path, default=Path(__file__).resolve().parents[2] / 'model_library')
    parser.add_argument('--project', default=None, help='the project whose documents are served (default: the shared Standards only)')
    parser.add_argument('--project-file', type=Path, default=None, help='a file holding the project name, read before every request, so a person can switch project without restarting the client')
    parser.add_argument('--groups', default='doc', help='tool groups to offer, comma separated (default: doc; "all" with --studio)')
    parser.add_argument('--allow', default='read', help='access classes to offer, comma separated: read, and optionally propose (default: read)')
    parser.add_argument('--studio', action='store_true', help='serve the whole Studio tool set (models, drafts, builds, pictures, hand-in) in this process, not only documents; '
                                                              'to use a running Studio instead, see mcp_bridge')
    arguments = parser.parse_args(argv)
    groups = tuple(part for part in arguments.groups.split(',') if part)
    allow = tuple(part for part in arguments.allow.split(',') if part)
    try:
        if arguments.studio:
            server = StudioServer(arguments.library_root, allow=allow, project=arguments.project, groups=None if arguments.groups in ('doc', 'all') else groups)
        else:
            server = DocumentServer(arguments.library_root, project=arguments.project, groups=groups, allow=allow, project_file=arguments.project_file)
    except ValueError as error:
        print(str(error), file=sys.stderr)
        return 2
    sys.stdin.reconfigure(encoding='utf-8')
    sys.stdout.reconfigure(encoding='utf-8')
    server.serve(sys.stdin, sys.stdout)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
