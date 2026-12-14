"""Chat entry point: load a scoped MT snapshot, run the agent, save its reply.

Start with ``ChatService.send`` to follow one request. ``context`` validates the
active project and draft. ``StudioSkills`` queries indexed MT facts, and
``StudioAgent`` runs the LangGraph loop. MT files remain authoritative.
"""
from __future__ import annotations
from mtstudio.paths import REPO_ROOT

import json
import os
import re
import sqlite3
import threading
import time
import uuid
from types import SimpleNamespace
from dataclasses import dataclass
from pathlib import Path

from mtstudio.language.mt_descriptor import qualified_name
from mtstudio.knowledge.mt_knowledge import knowledge_index
from mtstudio.knowledge.mt_reuse_match import match_line_group
from mtstudio.language.mt_source_document import read_source, content_hash
from mtstudio.studio.studio_database import database_path
from mtstudio.studio.chat.skills import SKILLS, StudioSkills
from mtstudio.studio.chat.memory import MAX_FACT, MAX_FACTS, MAX_INSTRUCTIONS, auto_title, generic_question, remembered_fact, snippet
from mtstudio.studio.studio_library_workspace import library_workspace


CHAT_CONTEXT = 32768   # tokens: the Chat's prompt (instructions, tools, evidence, the open file) with room for its answer; MT_CHAT_NUM_CTX changes it


def ollama_root(base_url: str) -> str:
    """The address of an Ollama server without the OpenAI-style /v1 an older setting may carry (http://127.0.0.1:11434/v1 -> http://127.0.0.1:11434)."""
    return (base_url or 'http://127.0.0.1:11434').strip().rstrip('/').removesuffix('/v1')


def ollama_loaded(base_url: str, model: str):
    """Whether `model` is in memory on its Ollama server now (its /api/ps): True, False, or None when the server does not answer."""
    import urllib.request
    try:
        with urllib.request.urlopen(ollama_root(base_url) + '/api/ps', timeout=1.5) as reply:   # the chat's own Ollama address
            names = {row.get('name') for row in json.loads(reply.read().decode('utf-8')).get('models', [])}
    except Exception:   # noqa: BLE001  (no answer: unknown, not "unloaded")
        return None
    return model in names or (':' not in model and f'{model}:latest' in names)


@dataclass(frozen=True)
class ModelConfig:
    """Local settings for the optional model; library tools work without it."""

    provider: str = ''
    model: str = ''
    base_url: str = ''
    api_key: str = ''
    origin: str = ''   # where the choice came from: environment, preferences, .env or nothing
    include_source: bool = True   # put the MT source of the open file in the model's prompt
    context: int = 0   # Ollama: the context size in tokens asked for (MT_CHAT_NUM_CTX); 0 is CHAT_CONTEXT
    # How a message starts (the stage-1 comparison, 2026-12-07). mode 'pipeline': stage 1 reads every message, then inspect_model, then the
    # model; 'led': the model starts, calls inspect_model when it needs it and start_request when the message asks for something to be made.
    # 'led' is the default (the user, 2026-12-07, after qwen3.8 took the right route 12/12 led against 10/12 for the pipeline, in 60% of the time)
    mode: str = 'led'
    request_model: str = ''   # Ollama model for stage 1 (the request record); '' is the chat model
    router: str = ''          # Ollama decision model (d3) that picks the route first; a question then skips the record

    @classmethod
    def load(cls, root):
        # Read only documented settings; no shell expansion, logging or global env changes.
        names = {'MT_CHAT_PROVIDER', 'MT_CHAT_MODEL', 'MT_CHAT_BASE_URL', 'MT_CHAT_API_KEY', 'MT_CHAT_INCLUDE_SOURCE', 'MT_CHAT_NUM_CTX', 'OPENAI_API_KEY', 'ANTHROPIC_API_KEY',
                 'MT_CHAT_MODE', 'MT_CHAT_REQUEST_MODEL', 'MT_CHAT_ROUTER'}
        values = {}
        path = Path(root).parent / '.env'
        if path.is_file():
            for line in path.read_text(encoding='utf-8-sig', errors='replace').splitlines():
                line = line.strip()
                if line.startswith('#'):
                    continue
                key, sep, value = line.removeprefix('export ').partition('=')
                key = key.strip()
                if sep and key in names:
                    values[key] = value.strip().strip('\"\'')
        origin = '.env' if values.get('MT_CHAT_PROVIDER') else ''
        # The model chosen in Preferences replaces .env; a process environment setting replaces both.
        from mtstudio.studio.chat.model import load_saved, to_environment_names
        saved = load_saved(root)
        if saved is not None:
            values.update(to_environment_names(saved))
            origin = 'preferences'
        environment = {key: os.environ[key] for key in names if key in os.environ}
        if any(key.startswith('MT_CHAT_') for key in environment):
            origin = 'environment'
        values.update(environment)
        provider = values.get('MT_CHAT_PROVIDER', '').strip().lower()
        api_key = values.get('MT_CHAT_API_KEY')
        if not api_key and provider in {'openai', 'anthropic'}:
            api_key = values.get('OPENAI_API_KEY' if provider == 'openai' else 'ANTHROPIC_API_KEY', '')
        return cls(
            provider=provider,
            model=values.get('MT_CHAT_MODEL', '').strip(),
            base_url=values.get('MT_CHAT_BASE_URL', '').strip(),
            api_key=api_key or '',
            origin=origin,
            include_source=values.get('MT_CHAT_INCLUDE_SOURCE', '').strip().lower() not in {'0', 'false', 'no', 'off'},
            context=int(values['MT_CHAT_NUM_CTX']) if str(values.get('MT_CHAT_NUM_CTX', '')).strip().isdigit() else 0,
            mode='pipeline' if values.get('MT_CHAT_MODE', '').strip().lower() == 'pipeline' else 'led',
            request_model=values.get('MT_CHAT_REQUEST_MODEL', '').strip(),
            router=values.get('MT_CHAT_ROUTER', '').strip(),
        )

    def problem(self):
        if not self.provider:
            return 'Connect a model in local configuration for open-ended chat. Library tools are ready.'
        if self.provider not in {'openai', 'ollama', 'compatible', 'anthropic'}:
            return 'MT_CHAT_PROVIDER must be openai, ollama, compatible or anthropic.'
        if not self.model:
            return 'Set MT_CHAT_MODEL in local configuration.'
        if self.provider == 'openai' and not self.api_key:
            return 'Set MT_CHAT_API_KEY or OPENAI_API_KEY in local configuration.'
        if self.provider == 'anthropic':
            from mtstudio.studio.chat.model import claude_available
            if not claude_available():
                return 'Claude is chosen but its add-on is not installed: run pip install langchain-anthropic (or setup.ps1 again).'
            if not self.api_key:
                return 'Claude is chosen but no API key is set: add it in Preferences > Assistant (or ANTHROPIC_API_KEY).'
        if self.provider == 'compatible' and not self.base_url:
            return 'Set MT_CHAT_BASE_URL for the compatible provider.'
        return ''

    def create(self):
        """Create the model client only when chat actually sends a message."""
        if self.problem():
            return None
        if self.provider == 'anthropic':
            # Claude: native tool calls and streaming; prompt caching is asked for per call by the agent (see StudioAgent)
            from langchain_anthropic import ChatAnthropic
            options = {'model': self.model, 'api_key': self.api_key, 'timeout': 120, 'max_retries': 2, 'max_tokens': 4096, 'stream_usage': True}
            if self.base_url:
                options['base_url'] = self.base_url
            return ChatAnthropic(**options)
        if self.provider == 'ollama':
            # Ollama's own API, not its OpenAI-style /v1: only the native call takes the context size. Through /v1 every model got Ollama's default,
            # the largest context that fits (llama3.2:3b loaded with 131k tokens in 22 GB; inkling-2-mini asked for its 1M and ran out of memory).
            # Thinking off and output limited, as before: local cold starts and prefill take longer.
            from langchain_ollama import ChatOllama
            return ChatOllama(model=self.model, base_url=ollama_root(self.base_url), temperature=0.2, num_predict=1600, num_ctx=self.context or CHAT_CONTEXT,
                              reasoning=False, keep_alive='30m', client_kwargs={'timeout': 180})
        from langchain_openai import ChatOpenAI
        options = {
            'model': self.model,
            'api_key': self.api_key or 'local-model',
            'timeout': 40,
            'max_retries': 0,
            'use_responses_api': self.provider == 'openai',
        }
        if self.base_url:
            options['base_url'] = self.base_url
        return ChatOpenAI(**options)


class ChatService:
    """Own the active library scope, read-only skills, and chat history."""

    def __init__(self, root, *, index=None, model_factory=None):
        self.root = Path(root).resolve()
        self.index = index or knowledge_index(self.root)
        self.memory_path = database_path(self.index.storage.parent / 'chat', 'chat')
        self.model_factory = model_factory
        self.embed = None if model_factory is None else (lambda texts, kind='document': None)   # texts -> unit vectors (search by meaning); tests have none unless they set one
        self.lock = threading.RLock()
        self._workspaces = {}   # (project, path, source hash, source-set hash) -> evaluated workspace, the last few (see context)

    _warmed: dict = {}   # (endpoint, model) -> when it was last asked to load

    def warm(self, config) -> bool:
        """Load the chat model on its Ollama server in the background, and keep it for 30 minutes: the panel opening is the moment to
        pay the cold load (10-60 s for a 27B model), not the person's first question. At most once in 5 minutes per model."""
        if config.provider != 'ollama' or not config.model:
            return False
        base = (config.base_url or 'http://127.0.0.1:11434').rstrip('/')
        base = base[:-3] if base.endswith('/v1') else base
        key, now = (base, config.model), time.time()
        if now - self._warmed.get(key, 0) < 300:
            return False
        self._warmed[key] = now

        def load():
            import urllib.request
            body = json.dumps({'model': config.model, 'keep_alive': '30m'}).encode('utf-8')   # no prompt: Ollama only loads the model
            try:
                request = urllib.request.Request(base + '/api/generate', data=body, headers={'Content-Type': 'application/json'})
                with urllib.request.urlopen(request, timeout=300):   # the chat's own Ollama address (this PC or a private network)
                    pass
            except Exception:   # noqa: BLE001  (warming is a courtesy: a failure shows on the first real question)
                pass
        threading.Thread(target=load, name='chat-warm', daemon=True).start()
        return True

    @staticmethod
    def loaded(config):
        """Whether the chat model is loaded on its Ollama server: True, False, or None (not Ollama, or no answer)."""
        return ollama_loaded(config.base_url, config.model) if config.provider == 'ollama' and config.model else None

    def status(self):
        """Tell the UI whether a model is configured and which skills are ready."""
        config = ModelConfig.load(self.root)
        try:
            import langgraph.graph  # noqa: F401
            available = True
        except ImportError:
            available = False

        problem = config.problem()
        message = problem or 'Model supervisor configured. The connection is checked when sending a message.'
        if not available:
            message = 'Install requirements.txt in the project virtual environment to enable chat.'

        return {
            'graph_available': available,
            'model_configured': not bool(problem),
            'provider': config.provider,
            'model': config.model,
            'origin': config.origin,
            'include_source': config.include_source,
            'endpoint': (config.base_url[:-3] if config.base_url.endswith('/v1') else config.base_url) or ('http://127.0.0.1:11434' if config.provider == 'ollama' else
                                                                                                         'https://api.anthropic.com' if config.provider == 'anthropic' else ''),
            'loaded': self.loaded(config) if not problem else None,
            'mode': 'model' if not problem else 'library_tools',
            'message': message,
            'read_only': True,
            'skills': [{'name': name, **skill} for name, skill in SKILLS.items()],
            'projects': [
                {'project_id': project['project_id'], 'enabled': project['enabled']}
                for project in self.index.projects()
            ],
        }

    def _scope(self, payload):
        """Reject paths outside the active project and shared Standard Library."""
        project, path = payload.get('project'), payload.get('source_path')
        if not isinstance(project, str) or not isinstance(path, str):
            raise ValueError('Choose an enabled project and an MT file for chat')
        if path not in self.index.allowed_paths(project):
            raise ValueError('Chat source is outside the active project and Standard Library')
        return project, path

    def _available_templates(self, project, allowed_paths):
        """List reusable MT classes from this project's library folder."""
        prefix = f'User Library/{project}/'
        templates = []
        for path in sorted(allowed_paths):
            if path.startswith(prefix) and '/library/' in path:
                templates.append({
                    'source_path': path,
                    'qualified_name': qualified_name(self.root, self.root / path),
                    'name': Path(path).stem,
                })
        return templates

    @staticmethod
    def _selected_object(payload, graph):
        """Normalize the UI selection to the current source's geometry symbol."""
        selected = payload.get('selected_symbol') or ''
        if not isinstance(selected, str):
            raise ValueError('Selected object must be an MT symbol')
        selected = selected.replace('geometryObjects.', 'geometry.', 1)
        if selected and not selected.startswith(('geometry.', 'configuration.', 'engineering.', '@')):
            selected = 'geometry.' + selected
        node = next((item for item in graph['nodes'] if item['symbol_path'] == selected), None)
        if selected and node is None:
            raise ValueError('The selected object is absent from the current MT source')
        return selected, node

    @classmethod
    def _selected_objects(cls, payload, graph):
        raw = payload.get('selected_symbols') or []
        if not isinstance(raw, list) or len(raw) > 64:
            raise ValueError('Select at most 64 MT geometry objects')
        symbols = []
        for item in raw:
            symbol, node = cls._selected_object({'selected_symbol': item}, graph)
            if not node or node['kind'] != 'GeometryObject' or not symbol.startswith('geometry.'):
                raise ValueError('Selection must contain current MT geometry objects')
            if symbol not in symbols:
                symbols.append(symbol)
        return symbols

    @staticmethod
    def _selected_template(payload, templates, graph, selected_node, project):
        """Use an explicit template or infer one only when there is one choice."""
        explicit = payload.get('template_path') or ''
        if not isinstance(explicit, str):
            raise ValueError('Template path must be text')
        if explicit and explicit not in {item['source_path'] for item in templates}:
            raise ValueError('Choose a reusable template from the active project library')

        selected_class = selected_node['construction_name'] if selected_node else None
        referenced = {
            node['construction_name']
            for node in graph['nodes']
            if node['definition_scope'] == project
        }
        matching_selection = [item for item in templates if item['qualified_name'] == selected_class]
        inferred = matching_selection or [item for item in templates if item['qualified_name'] in referenced]
        return explicit or (inferred[0]['source_path'] if len(inferred) == 1 else '')

    def context(self, payload):
        """Compile and index exactly the saved source or unsaved draft being viewed."""
        project, path = self._scope(payload)
        draft = payload.get('source')
        if draft is not None and (not isinstance(draft, str) or len(draft) > 1_000_000):
            raise ValueError('Chat source must be MT text smaller than 1 MB')

        saved_source = read_source(self.root / path)
        source = saved_source if draft is None else draft
        is_draft = source != saved_source
        allowed_paths = self.index.allowed_paths(project)
        graph = self.index.graph(project, path, source_override=source if is_draft else None)

        # Reject invalid source rather than reading a stale saved graph for a draft.
        if graph['revision']['index_status'] != 'Complete':
            raise ValueError('The current MT source has incomplete indexed facts: ' + (graph['revision']['diagnostic_text'] or 'unknown declarations'))
        # The workspace evaluation is most of a turn's set-up time (Bicycle 2.5 s warm), yet the same file and library give the same result:
        # keep the last few by the source text and the hash of every library file it depends on.
        source_set_hash = self.index.source_set_hash(project, path, source)
        key = (project, path, content_hash(source), source_set_hash)
        workspace = self._workspaces.get(key)
        if workspace is None:
            workspace = library_workspace(self.root, path, source_override=source, allowed_paths=allowed_paths)
            with self.lock:
                if len(self._workspaces) >= 8:
                    self._workspaces.pop(next(iter(self._workspaces)))
                self._workspaces[key] = workspace
        if workspace.get('compilation_error'):
            raise ValueError('The current MT source cannot be compiled: ' + workspace['compilation_error'])

        templates = self._available_templates(project, allowed_paths)
        selected, selected_node = self._selected_object(payload, graph)
        selected_symbols = self._selected_objects(payload, graph)
        chosen = self._selected_template(payload, templates, graph, selected_node, project)
        revision = graph['revision']
        return {
            'project': project,
            'source_path': path,
            'source': source,
            'graph': graph,
            'catalog': workspace['catalog'],
            '_geometry': workspace['geometry'],
            '_recipe': workspace['recipe'],
            'source_hash': revision['source_hash'],
            'saved_source_hash': content_hash(saved_source),
            'source_set_hash': source_set_hash,
            'revision_kind': revision['revision_kind'],
            'unsaved': is_draft,
            'templates': templates,
            'template_path': chosen,
            'selected_symbol': selected,
            'selected_symbols': selected_symbols,
            'read_only': True,
        }

    @staticmethod
    def _pick(raw):
        """A face, edge or corner the person pointed at in 3D, checked: plain data only, small, as the panel sends it."""
        if raw is None:
            return None
        if not isinstance(raw, dict) or raw.get('kind') not in ('face', 'edge', 'corner'):
            raise ValueError('A pointed face, edge or corner must say which it is')
        def text(value, limit):
            return value[:limit] if isinstance(value, str) else ''
        def triple(value):
            return [round(float(v), 4) for v in value] if isinstance(value, list) and len(value) == 3 and all(isinstance(v, (int, float)) for v in value) else None
        words = [text(word, 80) for word in (raw.get('words') or [])[:8] if isinstance(word, str)]
        point, direction = triple(raw.get('point_mm')), triple(raw.get('direction'))
        as_mt = ''
        if point:   # the way the Studio itself writes a picked point (module.inline_picks): a fillet's or chamfer's `at` takes a list of them
            d = direction or [0, 0, 0]
            as_mt = 'Pick(' + ', '.join(f'{v:g} mm' for v in point) + ', ' + ', '.join(f'{v:g}' for v in d) + ')'
        return {'kind': raw['kind'], 'feature': text(raw.get('owner'), 80), 'solid': text(raw.get('solid'), 120), 'named_by': words,
                'meaning': text(raw.get('meaning'), 400), 'point_mm': point, 'direction': direction, 'point_as_mt': as_mt,
                'how_to_use': ('This is what the person means by "this face", "this edge" or "this corner". feature is the module that made it. '
                               'To round or chamfer that edge, keep selector "all" and set at = [' + (as_mt or 'Pick(...)') + '] on the '
                               'FilletEdges or ChamferEdges of that feature (only the edge nearest the point is treated). named_by are the '
                               'faces that meet there, for your answer in words; they are not selector values.')}

    def guided_check(self, payload):
        """The vision model's yes or no on each built step's picture (the step card's Check the pictures)."""
        self._scope(payload)
        steps = payload.get('steps')
        if not isinstance(steps, list) or not steps or len(steps) > 12:
            raise ValueError('Send the built steps (at most 12) to check')
        from mtstudio.studio.chat import guided as studio_chat_guided
        return {'checks': studio_chat_guided.picture_check(self.root, [{'label': str(row.get('label', ''))[:200], 'image': row.get('image', '')}
                                                                          for row in steps if isinstance(row, dict)])}

    def guided_build(self, payload):
        """Build a planned part (a spec from the chat's plan card) step by step: each step's measurements, picture and MT up to that step.
        Nothing is saved: the person puts a step's MT in the draft or saves it as a new part from the card."""
        self._scope(payload)
        spec = payload.get('spec')
        if not isinstance(spec, dict) or len(json.dumps(spec)) > 200_000:
            raise ValueError('Send the planned part spec (an object) to build')
        name = payload.get('name') or spec.get('title') or 'Part'
        if not isinstance(name, str) or len(name) > 80:
            raise ValueError('The part name must be text of at most 80 characters')
        from mtstudio.studio.chat import guided as studio_chat_guided
        return studio_chat_guided.build(self.root, spec, name)

    def assembly_build(self, payload):
        """The person approved the part plans of an assembly (the request card's Build all and place): each new part is written into
        the project's library, then the assembly is placed, built and checked. No model: seconds. The assembly itself is not saved."""
        project, _ = self._scope(payload)
        result = payload.get('result')
        if not isinstance(result, dict) or len(json.dumps(result)) > 600_000 or not isinstance(result.get('record'), dict) \
                or not isinstance(result.get('interfaces'), dict) or not isinstance(result.get('parts'), list) or not result['parts']:
            raise ValueError('Send the request card (record, interfaces and part plans) to build')
        from mtstudio.studio.chat import request as studio_chat_request
        with self.lock:
            return studio_chat_request.build_parts(self.root, project, result, {'project': project})

    def drawing_answer(self, payload):
        """The person answered the drawing card's choices (where a feature sits): put them into the project's part spec, write it out as
        MT again and propose it like the first build, with new pictures and ticks. No model: seconds, not minutes."""
        self._scope(payload)
        answers = payload.get('answers')
        if not isinstance(answers, dict) or not answers or len(json.dumps(answers)) > 4000:
            raise ValueError('Send the answers as {question id: option id}')
        from mtstudio.harness import brief as briefs, part_spec, spec_mt
        from mtstudio.studio.chat import check as studio_chat_check
        from mtstudio.studio.chat import drawing as studio_chat_drawing
        from mtstudio.studio.chat import edit as studio_chat_edit
        project, source_path, source = str(payload.get('project') or ''), str(payload.get('source_path') or ''), str(payload.get('source') or '')
        target = briefs.project_folder(self.root, project) / 'harness' / 'spec.json'
        if not project or not target.is_file():
            raise ValueError('This project has no part spec read from a drawing')
        spec = studio_chat_check.apply_choices(json.loads(target.read_text(encoding='utf-8')), answers)
        stored = part_spec.write(self.root, project, {key: value for key, value in spec.items() if key not in ('check', 'updated')})
        text = spec_mt.to_mt(stored, studio_chat_drawing.class_name(source), 'Read from a drawing in the Chat, placement chosen by the person',
                             root=self.root)
        result = studio_chat_edit.propose(self.root, {'source_path': source_path, 'source': source, 'request': ''},
                                          'The part from the drawing with your choices.\n\n```mt\n' + text.rstrip() + '\n```')
        if result and result.get('ok'):
            result['drawing'] = {**studio_chat_check.review(self.root, source_path, result['proposed_source'], stored),
                                 'sheets': list(payload.get('sheets') or [])[:3], 'project': project, 'answered': answers}
        return result or {'ok': False, 'problems': ['The answers made no change']}

    # ---- the step agent (docs/harness/17): a part built one class call at a time, in the background, followed by the chat's card -----
    _agent_jobs: dict = {}
    _agent_lock = threading.Lock()
    AGENT_JOBS_KEPT = 4

    def _agent_client(self):
        """The model the step agent talks to: the chat's own Ollama model; MT_AGENT_SCRIPT (a JSON list of answers) on a test server."""
        script = os.environ.get('MT_AGENT_SCRIPT')
        if script:
            answers = json.loads(Path(script).read_text(encoding='utf-8'))

            class Scripted:
                model = 'scripted'

                def answer(self, messages, schema=None, variant=0):
                    time.sleep(float(os.environ.get('MT_AGENT_SCRIPT_DELAY', '0.3')))
                    return {'content': json.dumps(answers.pop(0)) if answers else '{"steps": []}', 'tokens_in': 0, 'tokens_out': 0}   # last: the review
            return Scripted(), None
        config = ModelConfig.load(self.root)
        if config.provider != 'ollama' or not config.model:
            raise ValueError('The step agent needs a model on Ollama: choose one in Preferences > Assistant')
        from mtstudio.harness.model_answerer import OllamaClient
        base = (config.base_url or 'http://127.0.0.1:11434').rstrip('/')
        base = base[:-3] if base.endswith('/v1') else base
        context = int(os.environ.get('MT_CHAT_NUM_CTX', '32768'))
        small = os.environ.get('MT_AGENT_SMALL_MODEL', '')
        return (OllamaClient(base, config.model, timeout=300, context=context),
                OllamaClient(base, small, timeout=120, context=context) if small else None)

    @staticmethod
    def _structured_client(config):
        """Schema-forced answers on Ollama (the request record and product tree, docs/harness/23): the chat's model, no thinking."""
        if config.provider != 'ollama' or not config.model:
            return None
        from mtstudio.harness.model_answerer import OllamaClient
        base = (config.base_url or 'http://127.0.0.1:11434').rstrip('/')
        # the same context size as the chat's own calls (Preferences, .env or MT_CHAT_NUM_CTX): a different num_ctx makes Ollama reload the
        # model between stage 1 and the answer
        # stage 1 may run on a smaller model than the answer (MT_CHAT_REQUEST_MODEL, the stage-1 comparison 2026-12-07)
        return OllamaClient(base[:-3] if base.endswith('/v1') else base, config.request_model or config.model, timeout=180,
                            context=config.context or CHAT_CONTEXT)

    def agent_start(self, payload):
        """Start building a part with the step agent. The person's words and the plan card's checked design go to the agent; the part is
        built in a scratch file and nothing else is written until the person puts it in the draft or saves it. Returns the job's id."""
        self._scope(payload)
        request = payload.get('request')
        if not isinstance(request, str) or not request.strip() or len(request) > 6000:
            raise ValueError('Send the part to build in words (at most 6000 characters)')
        name = payload.get('name') or 'Part'
        if not isinstance(name, str) or not re.fullmatch(r'[A-Za-z_]\w{0,40}', name):
            name = 'Part'
        design = ''
        if isinstance(payload.get('spec'), dict):
            from mtstudio.harness import part_spec
            try:
                design = part_spec.as_text(part_spec.clean(payload['spec']))
            except Exception:   # noqa: BLE001  (the words alone are enough to start)
                design = ''
        client, small = self._agent_client()
        from mtstudio.harness.step_agent import StepAgent
        job_id = uuid.uuid4().hex[:12]
        job = {'id': job_id, 'status': 'running', 'events': [], 'result': None, 'stop': threading.Event(), 'name': name, 'started': time.time()}
        scratch = f'User Library/_StepBuild/{name}_{job_id}.mt'
        description = request.strip() + (f'\n\nThe design, checked by the harness:\n{design}' if design else '')
        job['run'] = self._step_run(payload, request, client)   # kept as a run beside the agents' (harness/runs, kind 'step-build')

        def run():
            agent = StepAgent(self.root, client, class_name=name, source_path=scratch, stop=job['stop'], small_client=small, features=not os.environ.get('MT_AGENT_SCRIPT'),
                              pictures=_sees(client),
                              on_event=lambda event: job['events'].append(_agent_event(event)))
            try:
                job['result'] = agent.run(description)
                job['status'] = job['result']['status']
            except Exception as error:   # noqa: BLE001  (a crash ends the job with its words, never the server)
                job['result'] = {'status': 'failed', 'message': f'{type(error).__name__}: {error}'[:400], 'source': '', 'telemetry': agent.telemetry}
                job['status'] = 'failed'
            finally:
                if job.get('run'):
                    try:
                        from mtstudio.harness import runs
                        result = job['result'] or {}
                        runs.finish_step_build(self.root, job['run']['project'], job['run']['id'], result, seconds=time.time() - job['started'], calls=len(result.get('telemetry') or []))
                    except Exception:   # noqa: BLE001  (the card still has the part)
                        pass
                (self.root / scratch).unlink(missing_ok=True)
                try:
                    (self.root / scratch).parent.rmdir()   # only when no other job is using it
                except OSError:
                    pass
        with self._agent_lock:
            finished = sorted((row for row in self._agent_jobs.values() if row['status'] != 'running'), key=lambda row: row['started'])
            for old in finished[:max(0, len(finished) - (self.AGENT_JOBS_KEPT - 1))]:   # keep the newest few that are done
                self._agent_jobs.pop(old['id'], None)
            self._agent_jobs[job_id] = job
        threading.Thread(target=run, name=f'step-agent-{job_id}', daemon=True).start()
        return {'job': job_id}

    def _step_run(self, payload, request, client):
        """The run that keeps this build on Proposals and Missions; None for a file outside a User Library project."""
        path = str(payload.get('source_path') or '')
        if not path.startswith('User Library/'):
            return None
        try:
            from mtstudio.harness import runs
            from mtstudio.harness.guards import project_of
            base = payload.get('source') if isinstance(payload.get('source'), str) else read_source(self.root / path)
            run = runs.start_step_build(self.root, project_of(path), source_path=path, task=request, model=getattr(client, 'model', ''), base_source=base)
            return {'id': run['id'], 'project': run['project']}
        except Exception:   # noqa: BLE001  (the build goes on without its run)
            return None

    def agent_status(self, payload):
        """Where a step-agent job is: its plan, every step's state, and the finished part's MT when it is done."""
        job = self._agent_jobs.get(str(payload.get('job') or ''))
        if job is None:
            raise ValueError('No such build: it ended a while ago or the Studio restarted')
        result = job['result'] or {}
        plan, steps = None, {}
        for event in job['events']:
            if event['type'] == 'plan':            # the plan as last written: a replan keeps the steps before it and drops the rest
                plan = event['plan']
                steps = {index: row for index, row in steps.items() if event.get('replan') is not None and index < event['replan']}
            elif event['type'] == 'step':
                steps[event['index']] = event      # the last try of each step
        telemetry = result.get('telemetry') or []
        return {'job': job['id'], 'status': job['status'], 'name': job['name'], 'plan': plan, 'run': job.get('run'),
                'steps': [steps[index] for index in sorted(steps)], 'message': result.get('message', ''), 'source': result.get('source', ''),
                'seconds': round(time.time() - job['started'], 1), 'calls': len(telemetry),
                'tokens': sum((row.get('tokens_in') or 0) + (row.get('tokens_out') or 0) for row in telemetry)}

    def agent_stop(self, payload):
        job = self._agent_jobs.get(str(payload.get('job') or ''))
        if job is None:
            raise ValueError('No such build')
        job['stop'].set()
        return {'job': job['id'], 'stopping': job['status'] == 'running'}

    def public_context(self, payload):
        context = self.context(payload)
        return {k: v for k, v in context.items() if k not in {'graph', 'source', 'catalog'} and not k.startswith('_')}

    def _db(self):
        """Open chat history; this database is separate from the MT knowledge index."""
        self.memory_path.parent.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(self.memory_path, timeout=30)
        con.row_factory = sqlite3.Row
        con.execute('PRAGMA foreign_keys=ON')
        con.executescript('''
            CREATE TABLE IF NOT EXISTS chat_thread (
                thread_id TEXT PRIMARY KEY, project_id TEXT NOT NULL, source_path TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS chat_turn (
                turn_id INTEGER PRIMARY KEY, thread_id TEXT NOT NULL REFERENCES chat_thread(thread_id),
                question TEXT NOT NULL, response_json TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS chat_note (
                project_id TEXT PRIMARY KEY, instructions TEXT NOT NULL DEFAULT '', memory_json TEXT NOT NULL DEFAULT '[]',
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        ''')
        have = {row['name'] for row in con.execute('PRAGMA table_info(chat_thread)')}
        for column, kind in (('title', 'TEXT'), ('pinned', 'INTEGER NOT NULL DEFAULT 0'), ('folder', "TEXT NOT NULL DEFAULT ''"), ('updated_at', 'TEXT')):
            if column not in have:   # older chat databases: the columns for titles, pins and groups are added in place
                con.execute(f'ALTER TABLE chat_thread ADD COLUMN {column} {kind}')
        return con

    @staticmethod
    def _check_thread(con, thread_id, project, path):
        row = con.execute('SELECT * FROM chat_thread WHERE thread_id=?', (thread_id,)).fetchone()
        if row is None or row['project_id'] != project or row['source_path'] != path:
            raise ValueError('Conversation does not belong to this project and file')

    def delete(self, payload):
        """Delete one conversation (`thread_id`) or every conversation of the selected project and file (`all`). Only these chat records are touched."""
        project, path = self._scope(payload)
        thread_id = payload.get('thread_id')
        if payload.get('all') is not True and not isinstance(thread_id, str):
            raise ValueError('Choose a conversation to delete, or all of them')
        with self.lock:
            con = self._db()
            try:
                with con:
                    if payload.get('all') is True:
                        ids = [r['thread_id'] for r in con.execute('SELECT thread_id FROM chat_thread WHERE project_id=? AND source_path=?', (project, path))]
                    else:
                        self._check_thread(con, thread_id, project, path)
                        ids = [thread_id]
                    for item in ids:
                        con.execute('DELETE FROM chat_turn WHERE thread_id=?', (item,))
                        con.execute('DELETE FROM chat_thread WHERE thread_id=?', (item,))
                return {'deleted': len(ids)}
            finally:
                con.close()

    def history(self, payload):
        """Return only conversations belonging to the selected project and file."""
        project, path = self._scope(payload)
        thread_id = payload.get('thread_id')
        if thread_id is not None and not isinstance(thread_id, str):
            raise ValueError('Choose a conversation')
        with self.lock:
            con = self._db()
            try:
                if thread_id is None:   # pinned first, then the latest; a title the person gave wins over the automatic one
                    rows = con.execute('''SELECT t.thread_id, t.pinned, t.folder, COALESCE(t.updated_at, t.created_at) AS updated_at,
                        COALESCE(NULLIF(t.title, ''), (SELECT question FROM chat_turn WHERE thread_id=t.thread_id ORDER BY turn_id LIMIT 1)) AS title,
                        (SELECT COUNT(*) FROM chat_turn WHERE thread_id=t.thread_id) AS turns
                        FROM chat_thread t WHERE project_id=? AND source_path=? ORDER BY t.pinned DESC, COALESCE(t.updated_at, t.created_at) DESC, t.rowid DESC LIMIT 60''',
                        (project, path)).fetchall()
                    return {'threads': [{**dict(r), 'pinned': bool(r['pinned'])} for r in rows]}
                self._check_thread(con, thread_id, project, path)
                rows = con.execute('SELECT question,response_json FROM chat_turn WHERE thread_id=? ORDER BY turn_id DESC LIMIT 50', (thread_id,)).fetchall()
                from mtstudio.studio.chat.agent import clean_reply   # answers saved before notes were kept out of them
                turns = [{'question': r['question'], **json.loads(r['response_json'])} for r in reversed(rows)]
                for turn in turns:
                    if turn.get('reply'):
                        turn['reply'] = clean_reply(turn['reply'])
                return {'thread_id': thread_id, 'turns': turns}
            finally:
                con.close()

    @staticmethod
    def drawing_pages(payload):
        """A PDF dropped into the Chat, as the pictures of its first pages (the Chat sends pictures to the model, not PDFs)."""
        import base64
        from mtstudio.studio.chat import drawing as studio_chat_drawing
        text = str(payload.get('data') or '')
        try:
            raw = base64.b64decode(text.split(',', 1)[1] if text.startswith('data:') else text, validate=True)
        except ValueError:
            raise ValueError('The PDF could not be read') from None
        if not raw.startswith(b'%PDF') or len(raw) > studio_chat_drawing.MAX_BYTES:
            raise ValueError('That is not a PDF, or it is larger than 25 MB')
        try:
            return {'pages': studio_chat_drawing.pdf_pages(raw)}
        except RuntimeError as error:   # pymupdf: a damaged file
            raise ValueError(f'The PDF could not be read: {error}') from None

    def thread_update(self, payload):
        """Rename, pin or group one conversation of the selected project and file."""
        project, path = self._scope(payload)
        thread_id = payload.get('thread_id')
        if not isinstance(thread_id, str):
            raise ValueError('Choose a conversation')
        changes = {}
        if 'title' in payload:
            title = ' '.join(str(payload.get('title') or '').split())[:120]
            if not title:
                raise ValueError('A conversation needs a name')
            changes['title'] = title
        if 'pinned' in payload:
            changes['pinned'] = 1 if payload.get('pinned') is True else 0
        if 'folder' in payload:
            changes['folder'] = ' '.join(str(payload.get('folder') or '').split())[:60]
        if not changes:
            raise ValueError('Nothing to change')
        with self.lock:
            con = self._db()
            try:
                with con:
                    self._check_thread(con, thread_id, project, path)
                    con.execute(f"UPDATE chat_thread SET {', '.join(f'{key}=?' for key in changes)} WHERE thread_id=?", (*changes.values(), thread_id))
                return {'thread_id': thread_id, **{key: bool(value) if key == 'pinned' else value for key, value in changes.items()}}
            finally:
                con.close()

    def search(self, payload):
        """Find conversations by their questions and answers: in this file, this project or every project (`scope`)."""
        query = ' '.join(str(payload.get('query') or '').split())
        if len(query) < 2:
            return {'results': [], 'meaning': False}
        scope = payload.get('scope') if payload.get('scope') in ('file', 'project', 'all') else 'project'
        where, values = '', []
        if scope != 'all':
            project = payload.get('project')
            if not isinstance(project, str):
                raise ValueError('Choose a project to search in')
            where, values = ' AND t.project_id=?', [project]
            if scope == 'file':
                project, path = self._scope(payload)
                where, values = ' AND t.project_id=? AND t.source_path=?', [project, path]
        needle = '%' + query.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
        with self.lock:
            con = self._db()
            try:
                rows = con.execute(f'''SELECT t.thread_id, t.project_id, t.source_path, t.pinned, c.question, c.response_json,
                    COALESCE(NULLIF(t.title, ''), (SELECT question FROM chat_turn WHERE thread_id=t.thread_id ORDER BY turn_id LIMIT 1)) AS title
                    FROM chat_turn c JOIN chat_thread t ON t.thread_id=c.thread_id
                    WHERE (c.question LIKE ? ESCAPE '\\' OR c.response_json LIKE ? ESCAPE '\\' OR t.title LIKE ? ESCAPE '\\'){where}
                    ORDER BY COALESCE(t.updated_at, t.created_at) DESC, c.turn_id DESC LIMIT 400''', (needle, needle, needle, *values)).fetchall()
            finally:
                con.close()
        results, seen, low = [], set(), query.lower()
        for row in rows:
            if row['thread_id'] in seen:
                continue
            try:
                reply = json.loads(row['response_json']).get('reply') or ''
            except ValueError:
                reply = ''
            where_found = 'title' if low in (row['title'] or '').lower() else 'question' if low in row['question'].lower() else 'answer' if low in reply.lower() else ''
            if not where_found:
                continue   # matched only inside the stored tool results, not in anything the person can read
            seen.add(row['thread_id'])
            results.append({'thread_id': row['thread_id'], 'project_id': row['project_id'], 'source_path': row['source_path'], 'title': row['title'],
                            'pinned': bool(row['pinned']), 'found_in': where_found,
                            'snippet': snippet(reply if where_found == 'answer' else row['question'], query)})
            if len(results) >= 40:
                break
        meaning = False
        if payload.get('meaning', True) and len(query) >= 3 and len(results) < 40:   # then the ones about the same thing in other words
            found = self._search_by_meaning(query, where, values, seen)
            if found is not None:
                meaning = True
                results += found[:40 - len(results)]
        return {'results': results, 'meaning': meaning}

    # Cosine similarity (nomic-embed-text) is noisy between short CAD texts: a query scores 0.4-0.5 against every conversation, and some
    # conversations are close to everything. So both sides are measured against plain CAD questions (the anchors): the lift is the score
    # less what the query scores against the anchors and what the conversation scores against them as queries (double centring). A
    # conversation is about the same thing when its lift is at least LIFT and within BAND of the best one. Measured 2026-12-07 on 8
    # conversations and 11 queries: clear matches lift 0.22-0.35 ("fillet the corners" -> "Round the edges", "frame size inputs" -> "Which
    # parameters control the frame width", "tyre size" -> "Make the front wheel bigger", "what is it made of" -> "How heavy ... made of"),
    # unrelated ones up to 0.18 ("bicycle wheel" -> a pad-eye conversation). One-word queries that are true but weak ("weight" -> "How
    # heavy", 0.18) are left out: the search favours being right over finding everything, and the word search still answers them.
    MEANING_LIFT, MEANING_BAND, MEANING_MOST = 0.2, 0.03, 6
    MEANING_ANCHORS = ('How is this part built?', 'Change the size of this part.', 'What does this model contain?')

    def _search_by_meaning(self, query, where, values, seen):
        """Conversations close in meaning to the query that the word search did not find, best first; None when no embedding
        model answers (the word search alone is then the whole answer)."""
        embed = self.embed or __import__('mtstudio.studio.studio_help_embed', fromlist=['embed_texts']).embed_texts
        with self.lock:
            con = self._db()
            try:
                rows = con.execute(f'''SELECT t.thread_id, t.project_id, t.source_path, t.pinned, c.question, c.response_json,
                    COALESCE(NULLIF(t.title, ''), (SELECT question FROM chat_turn WHERE thread_id=t.thread_id ORDER BY turn_id LIMIT 1)) AS title
                    FROM chat_turn c JOIN chat_thread t ON t.thread_id=c.thread_id WHERE 1=1{where}
                    ORDER BY COALESCE(t.updated_at, t.created_at) DESC, c.turn_id DESC LIMIT 600''', tuple(values)).fetchall()
            finally:
                con.close()
        query = embed([query], kind='query')
        if not query:
            return None
        if not rows:
            return []
        replies = []
        for row in rows:
            try:
                replies.append(json.loads(row['response_json']).get('reply') or '')
            except ValueError:
                replies.append('')
        import numpy as np
        texts = [' | '.join((row['title'] or '', row['question'], reply[:600])) for row, reply in zip(rows, replies)]
        documents, anchor_documents, anchor_queries = (embed(texts, kind='document'), embed(list(self.MEANING_ANCHORS), kind='document'),
                                                       embed(list(self.MEANING_ANCHORS), kind='query'))
        if not documents or not anchor_documents or not anchor_queries:
            return None
        documents, anchor_documents, anchor_queries, query = (np.asarray(documents, dtype='float32'), np.asarray(anchor_documents, dtype='float32'),
                                                              np.asarray(anchor_queries, dtype='float32'), np.asarray(query[0], dtype='float32'))
        lift = (documents @ query - float((anchor_documents @ query).mean()) - (anchor_queries @ documents.T).mean(axis=0)
                + float((anchor_queries @ anchor_documents.T).mean()))
        best = {}   # a conversation's lift is that of its closest turn
        for row, value in zip(rows, lift.tolist()):
            if value > best.get(row['thread_id'], (-9.0,))[0]:
                best[row['thread_id']] = (value, row)
        top = max(value for value, _ in best.values())   # the word matches count here too: a weaker one beside them is not about the same thing
        found = []
        for value, row in sorted(best.values(), key=lambda item: -item[0]):
            if value < self.MEANING_LIFT or value < top - self.MEANING_BAND or len(found) >= self.MEANING_MOST:
                break
            if row['thread_id'] in seen:
                continue
            found.append({'thread_id': row['thread_id'], 'project_id': row['project_id'], 'source_path': row['source_path'], 'title': row['title'],
                          'pinned': bool(row['pinned']), 'found_in': 'meaning', 'score': round(value, 3), 'snippet': snippet(row['question'], '')})
        return found

    def _project_id(self, payload):
        project = payload.get('project')
        if not isinstance(project, str) or project not in {row['project_id'] for row in self.index.projects()}:
            raise ValueError('Choose a project')
        return project

    def _notes(self, con, project):
        row = con.execute('SELECT instructions, memory_json FROM chat_note WHERE project_id=?', (project,)).fetchone()
        if row is None:
            return {'instructions': '', 'memory': []}
        try:
            memory = [item for item in json.loads(row['memory_json']) if isinstance(item, dict) and item.get('text')]
        except ValueError:
            memory = []
        return {'instructions': row['instructions'] or '', 'memory': memory}

    def notes(self, payload):
        """The project's standing instructions and remembered facts, as the Chat's context panel shows them."""
        project = self._project_id(payload)
        with self.lock:
            con = self._db()
            try:
                return {'project': project, **self._notes(con, project)}
            finally:
                con.close()

    def notes_save(self, payload):
        """Save what the person edited: the instructions text and the list of facts (each {id, text})."""
        project = self._project_id(payload)
        instructions = payload.get('instructions')
        memory = payload.get('memory')
        if instructions is not None and (not isinstance(instructions, str) or len(instructions) > MAX_INSTRUCTIONS):
            raise ValueError(f'Instructions must be text of at most {MAX_INSTRUCTIONS} characters')
        if memory is not None and (not isinstance(memory, list) or len(memory) > MAX_FACTS):
            raise ValueError(f'Keep at most {MAX_FACTS} facts')
        with self.lock:
            con = self._db()
            try:
                with con:
                    old = self._notes(con, project)
                    kept = old['memory'] if memory is None else [
                        {'id': str(item.get('id') or uuid.uuid4().hex[:8]), 'text': ' '.join(str(item.get('text') or '').split())[:MAX_FACT]}
                        for item in memory if isinstance(item, dict) and str(item.get('text') or '').strip()]
                    text = old['instructions'] if instructions is None else instructions.strip()
                    self._write_notes(con, project, text, kept)
                return {'project': project, 'instructions': text, 'memory': kept}
            finally:
                con.close()

    @staticmethod
    def _write_notes(con, project, instructions, memory):
        con.execute('''INSERT INTO chat_note(project_id, instructions, memory_json, updated_at) VALUES(?,?,?,CURRENT_TIMESTAMP)
            ON CONFLICT(project_id) DO UPDATE SET instructions=excluded.instructions, memory_json=excluded.memory_json, updated_at=CURRENT_TIMESTAMP''',
                    (project, instructions, json.dumps(memory)))

    def _remember(self, project, question):
        """Read the project's notes for this turn, first keeping the fact in "remember that ..." (returned, or None)."""
        fact = remembered_fact(question)
        con = self._db()
        try:
            with con:
                notes = self._notes(con, project)
                if fact and fact.lower() not in {item['text'].lower() for item in notes['memory']}:
                    notes['memory'] = (notes['memory'] + [{'id': uuid.uuid4().hex[:8], 'text': fact}])[-MAX_FACTS:]
                    self._write_notes(con, project, notes['instructions'], notes['memory'])
            return notes, fact
        finally:
            con.close()

    def _source_is_unchanged(self, context):
        """Prevent a reply based on facts that changed while the agent ran."""
        current_set = self.index.source_set_hash(
            context['project'], context['source_path'], context['source']
        )
        if current_set != context['source_set_hash']:
            raise ValueError('Library changed while the assistant was working. Retry with the current model.')

        saved_source = read_source(self.root / context['source_path'])
        if content_hash(saved_source) != context['saved_source_hash']:
            raise ValueError('The saved source changed while the assistant was working. Reload it and retry.')

    def _save_turn(self, thread_id, context, question, response):
        """Persist the finished reply, never an MT source edit."""
        con = self._db()
        try:
            with con:
                con.execute(   # a new conversation is titled from its first question; the person can rename it
                    'INSERT OR IGNORE INTO chat_thread(thread_id,project_id,source_path,title) VALUES(?,?,?,?)',
                    (thread_id, context['project'], context['source_path'], auto_title(question)),
                )
                con.execute('UPDATE chat_thread SET updated_at=CURRENT_TIMESTAMP WHERE thread_id=?', (thread_id,))
                self._check_thread(con, thread_id, context['project'], context['source_path'])
                first = con.execute('SELECT question FROM chat_turn WHERE thread_id=? ORDER BY turn_id LIMIT 1', (thread_id,)).fetchone()
                title = con.execute('SELECT title FROM chat_thread WHERE thread_id=?', (thread_id,)).fetchone()
                if first and title and title['title'] == auto_title(first['question']) and generic_question(first['question']) \
                        and not generic_question(question):   # started from a suggestion ("How heavy is it"): named by what it went on to
                    con.execute('UPDATE chat_thread SET title=? WHERE thread_id=?', (auto_title(question), thread_id))   # be about
                con.execute(
                    'INSERT INTO chat_turn(thread_id,question,response_json) VALUES(?,?,?)',
                    (thread_id, question, json.dumps(response)),
                )
        finally:
            con.close()

    def send(self, payload, on_event=None):
        """Validate, gather current facts, run the agent, then save its reply. With on_event the agent reports
        its steps and answer text as they happen (the streamed route, /api/chat/message/stream)."""
        question = payload.get('message')
        if not isinstance(question, str) or not question.strip() or len(question) > 8_000:
            raise ValueError('Enter a chat message shorter than 8,000 characters')
        question = question.strip()
        workspace = payload.get('workspace')
        if workspace not in (None, 'documents'):
            raise ValueError('Unknown chat workspace')
        action = payload.get('action')
        if action is not None and (not isinstance(action, str) or action not in {'inspect', 'producers', 'match', 'clarify', 'complete'}):
            raise ValueError('Unknown library chat action')

        document = payload.get('document')
        if document is not None and (not isinstance(document, str) or len(document) > 200):
            raise ValueError('The open document is a reference of at most 200 characters')
        images = payload.get('images') or []
        if not isinstance(images, list) or len(images) > 3 or not all(
                isinstance(item, str) and len(item) <= 2_500_000 and re.match(r'data:image/(png|jpeg|webp);base64,[A-Za-z0-9+/=]+\Z', item) for item in images):
            raise ValueError('Attach at most 3 pictures (PNG, JPEG or WebP)')
        named = []
        if not images and not payload.get('action'):   # a drawing named by its path ("build this C:\...\drawing.pdf"): read as if attached
            from mtstudio.studio.chat import drawing as studio_chat_drawing
            try:
                images, named = studio_chat_drawing.pictures_from_message(question)
            except (OSError, ValueError, RuntimeError) as error:
                raise ValueError(f'The drawing named in the message could not be read: {error}') from None
        # The lock covers reading the context and history and saving the turn, not the agent's run: that takes minutes with a model,
        # and held the lock all the while, so listing or deleting conversations waited for it.
        pick = self._pick(payload.get('pick'))
        with self.lock:
            context = self.context(payload)
            if pick:
                context['pick'] = pick   # what the person pointed at in 3D: the model reads it in the active context ("this edge")
            if document:
                context['open_document'] = document   # the document open on the Documents page: "this specification" means it
            thread_id = payload.get('thread_id')
            if thread_id is not None and not isinstance(thread_id, str):
                raise ValueError('Conversation identifier must be text')
            ephemeral = payload.get('ephemeral') is True   # a scripted or one-off question: answered, never stored, never shown in the list of conversations
            history = self.history({**payload, 'thread_id': thread_id})['turns'] if thread_id and not ephemeral else []
            notes, remembered = self._remember(context['project'], question) if not ephemeral else ({}, None)
            context['_notes'] = notes   # the project's instructions and remembered facts go into the model's instructions, not the data
            if not ephemeral:   # and the project's Brief and rules, which the agents already read (a damaged file is said, not skipped)
                try:
                    from mtstudio.harness import project_memory
                    context['_project_rules'] = project_memory.project_block(self.root, context['source_path'])
                except Exception as error:   # noqa: BLE001  (never costs the answer)
                    context['_project_rules'] = '\n\nThe project rules could not be read (' + type(error).__name__ + ').'

        try:
            config = ModelConfig.load(self.root)
            model = self.model_factory() if self.model_factory is not None else config.create()
            if images and (not model or (self.model_factory is None and not _model_sees(config))):
                raise ValueError('The chat model cannot read pictures. Choose one that can (qwen3.8 or Claude) in Preferences > Assistant.')
            from mtstudio.studio.chat.agent import StudioAgent
            from mtstudio.studio.chat import documents as studio_chat_documents
            skills = StudioSkills(self.root, self.index, context, documents=not action and not images and studio_chat_documents.wants(question, workspace))
            agent = StudioAgent(
                context, question, history, action,
                payload.get('output_type'), model, skills, include_source=config.include_source, on_event=on_event,
                structured=self._structured_client(config) if self.model_factory is None else None,
                sees=(lambda: _model_sees(config)) if self.model_factory is None else None,
                read_requests=self.model_factory is None, images=images,   # a real model reads every message first (stage 1); scripted test models do not
                # scripted test models keep the pipeline their tests were written for; the start modes have their own tests
                mode=config.mode if self.model_factory is None else 'pipeline', router=config.router if config.provider == 'ollama' else '',
            )
        except ImportError:
            raise ValueError('Install requirements.txt in the project virtual environment to enable LangGraph chat') from None
        started = time.perf_counter()
        result = agent.run()
        seconds = round(time.perf_counter() - started, 1)
        try:
            from mtstudio.studio import perf_log
            perf_log.record('CHAT', '/chat/turn', 200, seconds, {'first_word': agent.metrics['first_word_s'], 'model': agent.metrics['model_s'],
                            'tools': sum(row['s'] for row in agent.metrics['tools'])}, note=f"{agent.metrics['input_tokens']} in, {agent.metrics['output_tokens']} out")
        except Exception:
            pass
        with self.lock:
            self._source_is_unchanged(context)

            thread_id = thread_id or uuid.uuid4().hex
            visible_context = {
                key: context[key]
                for key in ('project', 'source_path', 'source_hash', 'source_set_hash',
                            'revision_kind', 'unsaved', 'selected_symbol', 'selected_symbols', 'template_path')
            }
            response = {
                'thread_id': thread_id,
                'reply': result['reply'],
                'trace': result['trace'],
                'observations': result['observations'],
                'mode': 'model' if result['model_used'] else 'library_tools',
                'context': visible_context,
                'read_only': True,
                'seconds': seconds,          # how long the answer took, shown with its steps
                'metrics': agent.metrics,    # model calls, time to the first word, tokens, time per tool (the chat evals read these)
                'action': action,            # so Retry asks the same way
                'plan': result.get('plan') or [],   # the turn's stages as they ended (the panel's checklist)
            }
            if result.get('thoughts'):
                response['thoughts'] = result['thoughts']   # the model's notes before each tool call: the panel's Thinking, folded
            if result['model_used'] and self.model_factory is None:   # which model wrote it: the chip shows only today's model
                response['model'] = config.model
            from mtstudio.studio.chat.followups import follow_ups
            response['follow_ups'] = follow_ups(question, result['observations'], result['reply'], history,   # next questions, from the tools the turn used
                                                documents=bool(getattr(skills, 'documents', False)), picture=bool(images))
            if remembered:
                response['remembered'] = remembered   # the panel shows "Saved to memory" with a link to the list
            if images:
                response['read_picture'] = True   # the panel offers to build from what was read; the pictures themselves are not stored
            if named:
                response['read_files'] = named    # the drawing files the message named, read as attachments
            if not ephemeral:
                self._record_run(thread_id, context, question, response, config)
                self._save_turn(thread_id, context, question, response)
            return response

    def _record_run(self, thread_id, context, question, response, config):
        """The turn's change, kept as a run beside the agents' (harness/runs, kind 'chat'), so Proposals and Missions list every change an
        assistant offered. The run's id goes in the card, which marks it applied. Only the last attempt counts (earlier ones were repaired), and
        only for a file of a User Library project. A failure here never costs the answer."""
        attempts = [row for row in response.get('observations') or [] if row.get('skill') == 'propose_edit' and isinstance(row.get('result'), dict)]
        if not attempts or not str(context.get('source_path') or '').startswith('User Library/'):
            return
        result = attempts[-1]['result']
        try:
            from mtstudio.harness import runs
            from mtstudio.harness.guards import project_of
            run = runs.record_chat(self.root, project_of(context['source_path']), source_path=context['source_path'], task=question,
                                   model=f'{config.provider}:{config.model}' if config.model else config.provider, result=result,
                                   base_source=context['source'], thread=thread_id)
            result['run'] = {'id': run['id'], 'project': run['project']}
        except Exception as error:   # noqa: BLE001
            result['run_error'] = f'{type(error).__name__}: {error}'[:200]


_SERVICES = {}
_LOCK = threading.Lock()


def _agent_event(event: dict) -> dict:
    """A step agent's event as the chat card shows it: small, with no geometry."""
    if event.get('type') == 'plan':
        return {'type': 'plan', 'plan': event.get('plan'), 'replan': event.get('replan')}
    call, measured = event.get('call') or {}, event.get('measured') or {}
    return {'type': 'step', 'index': event.get('index'), 'try': event.get('try'), 'variant': event.get('variant'), 'ok': not event.get('problems'),
            'problems': [str(text)[:300] for text in (event.get('problems') or [])[:3]], 'class': call.get('class'), 'name': call.get('name'),
            'volume_mm3': measured.get('volume_mm3'), 'box_mm': measured.get('box_mm'), 'bodies': measured.get('bodies'),
            'holes': len(measured.get('holes') or []) if measured.get('builds') else None}

def chat_service(root):
    key = str(Path(root).resolve())
    with _LOCK:
        return _SERVICES.setdefault(key, ChatService(root))


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='MT chat utilities')
    parser.add_argument('command', choices=['start-ollama'])
    parser.parse_args()
    project_root = REPO_ROOT
    executable = project_root / 'output' / 'ollama' / 'runtime' / 'ollama'
    if not executable.is_file():
        parser.error('The project Ollama runtime is missing. Install Ollama or restore output/ollama/runtime.')
    environment = {**os.environ,
                   'OLLAMA_HOST': '127.0.0.1:11434',
                   'OLLAMA_MODELS': str(project_root / 'output' / 'ollama' / 'models'),
                   'OLLAMA_NO_CLOUD': '1', 'OLLAMA_NUM_PARALLEL': '1',
                   'OLLAMA_CONTEXT_LENGTH': '32768', 'OLLAMA_KEEP_ALIVE': '30m'}
    os.execve(str(executable), [str(executable), 'serve'], environment)


def _model_sees(config) -> bool:
    """True when the Chat's own model reads images: Claude does; an Ollama model when Ollama lists vision for it."""
    if config.provider == 'anthropic':
        return True
    if config.provider != 'ollama':
        return False
    return _sees(SimpleNamespace(url=ollama_root(config.base_url) + '/api/chat', model=config.model))


def _sees(client) -> bool:
    """True when the agent's model reads images (Ollama lists vision among its capabilities): the step agent is then shown the part."""
    if os.environ.get('MT_AGENT_SCRIPT') or os.environ.get('MT_AGENT_PICTURES') == '0':
        return False
    try:
        from mtstudio.studio import studio_helper_model as roles
        base = str(getattr(client, 'url', '') or '').split('/api/')[0] or roles.DEFAULT_URL
        return any(row['name'] == getattr(client, 'model', None) and 'vision' in row['capabilities'] for row in roles.installed(base))
    except Exception:      # noqa: BLE001  (no answer: no pictures)
        return False
