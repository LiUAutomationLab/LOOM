"""Chat entry point: load a scoped MT snapshot, run the agent, save its reply.

Start with ``ChatService.send`` to follow one request. ``context`` validates the
active project and draft. ``StudioSkills`` queries indexed MT facts, and
``StudioAgent`` runs the LangGraph loop. MT files remain authoritative.
"""
from __future__ import annotations

import json
import os
import sqlite3
import threading
import uuid
from dataclasses import dataclass, field, replace
from pathlib import Path

from mt_descriptor import qualified_name
from mt_identity import identity
from mt_knowledge import knowledge_index
from mt_reuse_match import match_line_group
from mt_source_document import read_source, content_hash
from studio_database import database_path
from studio_chat_skills import SKILLS, StudioSkills
from studio_chat_providers import CLOUD_MODELS, PROVIDERS, ModelRequestError
from studio_library import library_source
from studio_library_workspace import library_workspace

CHAT_SCOPE = 'project_id=? AND (class_id=? OR (class_id IS NULL AND source_path=?))'


@dataclass(frozen=True)
class ModelConfig:
    """Local settings for the optional model; library tools work without it."""

    provider: str = ''
    model: str = ''
    base_url: str = ''
    api_key: str = field(default='', repr=False)

    @classmethod
    def load(cls, root):
        # Read only documented settings; no shell expansion, logging or global env changes.
        names = {'MT_CHAT_PROVIDER', 'MT_CHAT_MODEL', 'MT_CHAT_BASE_URL', 'MT_CHAT_API_KEY', 'OPENAI_API_KEY'}
        values = {}
        path = Path(root).parent / '.env'
        if path.is_file():
            for line in path.read_text().splitlines():
                key, sep, value = line.strip().partition('=')
                if sep and key in names:
                    values[key] = value.strip().strip('\"\'')
        # A process environment setting overrides the same key in .env.
        values.update({key: os.environ[key] for key in names if key in os.environ})
        provider = values.get('MT_CHAT_PROVIDER', '').strip().lower()
        api_key = values.get('MT_CHAT_API_KEY')
        if not api_key and provider == 'openai':
            api_key = values.get('OPENAI_API_KEY', '')
        return cls(
            provider=provider,
            model=values.get('MT_CHAT_MODEL', '').strip(),
            base_url=values.get('MT_CHAT_BASE_URL', '').strip(),
            api_key=api_key or '',
        )

    def problem(self):
        if not self.provider:
            return 'Connect a model in local configuration for open-ended chat. Library tools are ready.'
        if self.provider not in {*PROVIDERS, 'ollama', 'compatible'}:
            return 'MT_CHAT_PROVIDER must be openai, ollama or compatible.'
        if not self.model:
            return 'Set MT_CHAT_MODEL in local configuration.'
        if self.provider == 'openai' and not self.api_key:
            return 'Set MT_CHAT_API_KEY or OPENAI_API_KEY in local configuration.'
        if self.provider in {'gemini', 'groq'} and not self.api_key:
            return f'Add an API key for {PROVIDERS[self.provider][0]} in Model settings.'
        if self.provider == 'compatible' and not self.base_url:
            return 'Set MT_CHAT_BASE_URL for the compatible provider.'
        return ''

    def create(self):
        """Create the model client only when chat actually sends a message."""
        if self.problem():
            return None
        if self.provider == 'gemini':
            from studio_chat_gemini import GeminiChat
            base_url = (self.base_url or PROVIDERS['gemini'][1]).rstrip('/').removesuffix('/openai')
            return GeminiChat(model_name=self.model, api_key=self.api_key, base_url=base_url)
        from langchain_openai import ChatOpenAI
        options = {
            'model': self.model,
            'api_key': self.api_key or 'local-model',
            'timeout': 40,
            'max_retries': 0,
            'use_responses_api': self.provider == 'openai',
        }
        if self.provider == 'ollama':
            # Local cold starts/prefill take longer; limit output and disable Qwen thinking.
            options.update(
                api_key='ollama',
                timeout=180,
                reasoning_effort='none',
                temperature=0.2,
                max_tokens=1600,
                extra_body={'max_tokens': 1600},
            )
        url = self.base_url or ('http://127.0.0.1:11434/v1' if self.provider == 'ollama' else
                                PROVIDERS[self.provider][1] if self.provider in PROVIDERS else '')
        if url:
            options['base_url'] = url
        return ChatOpenAI(**options)

    def _ollama_request(self, route, body=None):
        """Query only the Ollama server selected in local configuration."""
        from urllib.error import URLError
        from urllib.parse import urlsplit, urlunsplit
        from urllib.request import Request, urlopen
        if self.provider != 'ollama':
            raise ValueError('Model selection is available for the Ollama connection only.')
        try:
            url = urlsplit(self.base_url or 'http://127.0.0.1:11434/v1')
            if url.scheme not in {'http', 'https'} or not url.hostname or url.username:
                raise ValueError
            base = urlunsplit((url.scheme, url.netloc, url.path.rstrip('/').removesuffix('/v1'), '', ''))
        except ValueError:
            raise ValueError('Check MT_CHAT_BASE_URL in local chat configuration.') from None
        request = Request(base + route, data=None if body is None else json.dumps(body).encode(),
                          headers={'Content-Type': 'application/json'})
        try:
            with urlopen(request, timeout=5) as response:
                value = json.load(response)
            if not isinstance(value, dict) or value.get('error'):
                raise ValueError
            return value
        except (URLError, OSError, ValueError):
            raise ValueError('Could not read Ollama models. Start Ollama, check the configured endpoint, and refresh models.') from None

    def ollama_models(self):
        if self.provider != 'ollama':
            return {'available': False, 'models': [], 'default_model': self.model}
        rows = self._ollama_request('/api/tags').get('models')
        if not isinstance(rows, list):
            raise ValueError('Ollama returned an invalid model list. Refresh models or check the server.')
        models = {}
        for row in rows:
            if not isinstance(row, dict) or not isinstance(row.get('name'), str) or not row['name']:
                continue
            capabilities = row.get('capabilities')
            models[row['name']] = {
                'name': row['name'],
                # Older Ollama versions expose capabilities only through /api/show.
                'tools': 'tools' in capabilities if isinstance(capabilities, list) else None,
            }
        return {'available': True, 'models': sorted(models.values(), key=lambda row: row['name']),
                'default_model': self.model}

    def with_ollama_model(self, name):
        if not isinstance(name, str) or not name or len(name) > 256:
            raise ValueError('Choose an installed Ollama model.')
        installed = self.ollama_models()
        if not installed['available']:
            raise ValueError('Model selection is available for the Ollama connection only.')
        if name not in {row['name'] for row in installed['models']}:
            raise ValueError('The selected Ollama model is no longer installed. Refresh models and choose an installed model.')
        details = self._ollama_request('/api/show', {'model': name})
        if 'tools' not in (details.get('capabilities') or []):
            raise ValueError('The selected Ollama model does not support tool calling. Choose a tool-capable chat model.')
        return replace(self, model=name)

    def connection_failure(self, error=None):
        """Explain a model failure without exposing provider exception data."""
        generic = 'Model connection failed. Check local chat configuration, endpoint and model availability.'
        if self.provider in PROVIDERS:
            label = PROVIDERS[self.provider][0]
            return error.describe(label) if error else f'{label} request failed. Check Model settings.'
        if self.provider != 'ollama':
            return generic
        from urllib.error import HTTPError, URLError
        from urllib.parse import urlsplit, urlunsplit
        from urllib.request import Request, urlopen
        try:
            url = urlsplit(self.base_url or 'http://127.0.0.1:11434/v1')
        except ValueError:
            return generic
        if url.hostname not in {'127.0.0.1', 'localhost', '::1'} or url.scheme != 'http' or url.username:
            return generic
        base = urlunsplit((url.scheme, url.netloc, url.path.rstrip('/').removesuffix('/v1'), '', ''))
        repair = 'On Windows run setup-ollama.ps1 to repair local chat. On macOS start Ollama with .venv/bin/python studio_chat.py start-ollama.'
        try:
            with urlopen(base + '/api/version', timeout=3):
                pass
        except (URLError, OSError, ValueError):
            return 'Ollama is not responding at the configured local endpoint. ' + repair
        try:
            request = Request(base + '/api/show', data=json.dumps({'model': self.model}).encode(),
                              headers={'Content-Type': 'application/json'})
            with urlopen(request, timeout=3):
                pass
        except HTTPError as error:
            if error.code == 404:
                return 'The configured Ollama model is missing. Run setup-ollama.ps1 on Windows, or pull/create the configured model in Ollama.'
            return 'Ollama is running but could not inspect the configured model. ' + repair
        except (URLError, OSError, ValueError):
            return 'Ollama stopped responding while checking the configured model. ' + repair
        return 'Ollama is running and the model is installed, but inference failed. Check available memory, model tool support and the Ollama server logs.'


class ChatService:
    """Own the active library scope, read-only skills, and chat history."""

    def __init__(self, root, *, index=None, model_factory=None):
        self.root = Path(root).resolve()
        self.index = index or knowledge_index(self.root)
        self.memory_path = database_path(self.index.storage.parent / 'chat', 'chat')
        self.model_factory = model_factory
        self.lock = threading.RLock()

    def models(self):
        config = ModelConfig.load(self.root)
        try:
            result = config.ollama_models()
        except ValueError as error:
            result = {'available': False, 'models': [], 'default_model': '', 'local_error': str(error)}
        if config.provider != 'ollama' and not config.problem():
            result.update(default_model='configured:default')
            result['models'].append({'id': 'configured:default', 'name': config.model, 'provider_label': 'Local configuration'})
        result['models'].extend(CLOUD_MODELS.rows())
        return result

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
            'mode': 'model' if not problem else 'library_tools',
            'message': message,
            'read_only': True,
            'skills': [{'name': name, **skill} for name, skill in SKILLS.items()],
            'projects': [
                {key: project[key] for key in ('project_id', 'name', 'display_name', 'enabled')}
                for project in self.index.projects()
            ],
        }

    def _scope(self, payload):
        """Reject paths outside the active project and shared Standard Library."""
        project, path = payload.get('project'), payload.get('source_path')
        if not isinstance(project, str) or not isinstance(path, str):
            raise ValueError('Choose an enabled project and an MT file for chat')
        scope = self.index.require_project(project)
        from studio_library import source_path
        path = source_path(self.root, path).relative_to(self.root).as_posix()
        if path not in self.index.allowed_paths(scope['project_id']):
            raise ValueError('Chat source is outside the active project and Standard Library')
        return scope, path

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
        if selected and not selected.startswith(('geometry.', 'algorithm.', 'components.', 'collections.', 'expressions.', 'methodSignature.', 'configuration.', 'engineering.', '@')):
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
    def _selected_template(payload, templates, graph, selected_node):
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
            if node['definition_scope'] == graph['project_id']
        }
        matching_selection = [item for item in templates if item['qualified_name'] == selected_class]
        inferred = matching_selection or [item for item in templates if item['qualified_name'] in referenced]
        return explicit or (inferred[0]['source_path'] if len(inferred) == 1 else '')

    def context(self, payload):
        """Compile and index exactly the saved source or unsaved draft being viewed."""
        scope, path = self._scope(payload)
        project = scope['name']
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
        workspace = library_workspace(self.root, path, source_override=source, allowed_paths=allowed_paths)
        if workspace.get('compilation_error'):
            raise ValueError('The current MT source cannot be compiled: ' + workspace['compilation_error'])
        # Required caller inputs may be unbound in a reusable definition, but
        # invalid types/visibility must not be presented as a valid chat draft.
        from mt_iteration import validate_iterations
        for method in workspace['catalog']['methods']:
            if method['source_path'] == path and method.get('mt_body') is not None:
                validate_iterations(method, workspace['catalog'], allow_incomplete=True)

        templates = self._available_templates(project, allowed_paths)
        selected, selected_node = self._selected_object(payload, graph)
        selected_symbols = self._selected_objects(payload, graph)
        chosen = self._selected_template(payload, templates, graph, selected_node)
        revision = graph['revision']
        return {
            'project': project,
            'project_id': scope['project_id'],
            'class_id': graph['class']['class_id'],
            'source_path': path,
            'source': source,
            'graph': graph,
            'catalog': workspace['catalog'],
            '_geometry': workspace['geometry'],
            '_recipe': workspace['recipe'],
            'source_hash': revision['source_hash'],
            'saved_source_hash': content_hash(saved_source),
            'source_set_hash': self.index.source_set_hash(project, path, source),
            'revision_kind': revision['revision_kind'],
            'unsaved': is_draft,
            'templates': templates,
            'template_path': chosen,
            'selected_symbol': selected,
            'selected_symbols': selected_symbols,
            'read_only': True,
        }

    def public_context(self, payload):
        context = self.context(payload)
        return {k: v for k, v in context.items() if k not in {'graph', 'source', 'catalog', '_geometry', '_recipe'}}

    def _db(self):
        """Open chat history; this database is separate from the MT knowledge index."""
        self.memory_path.parent.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(self.memory_path, timeout=30)
        con.row_factory = sqlite3.Row
        con.execute('PRAGMA foreign_keys=ON')
        con.executescript('''
            CREATE TABLE IF NOT EXISTS chat_thread (
                thread_id TEXT PRIMARY KEY, project_id TEXT NOT NULL, source_path TEXT NOT NULL,
                class_id TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS chat_turn (
                turn_id INTEGER PRIMARY KEY, thread_id TEXT NOT NULL REFERENCES chat_thread(thread_id),
                question TEXT NOT NULL, response_json TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        ''')
        def has_class_id():
            return any(row['name'] == 'class_id' for row in con.execute('PRAGMA table_info(chat_thread)'))

        if not has_class_id():
            with con:
                con.execute('BEGIN IMMEDIATE')
                if not has_class_id():
                    con.execute('ALTER TABLE chat_thread ADD COLUMN class_id TEXT')
        return con

    @staticmethod
    def _thread_filter(project_id, class_id, path, qualified):
        scope = 'standard' if path.startswith('Standard Library/') else project_id
        legacy_path = path if identity(scope, qualified) == class_id else None
        return project_id, class_id, legacy_path

    @staticmethod
    def _check_thread(con, thread_id, scope):
        if con.execute(f'SELECT 1 FROM chat_thread WHERE thread_id=? AND {CHAT_SCOPE}',
                       (thread_id, *scope)).fetchone() is None:
            raise ValueError('Conversation does not belong to this project and file')

    def history(self, payload):
        """Return only conversations belonging to the selected project and file."""
        project, path = self._scope(payload)
        entry = library_source(self.root, path)['entry']
        scope = self._thread_filter(project['project_id'], entry['class_id'], path, entry['qualified_name'])
        thread_id = payload.get('thread_id')
        if thread_id is not None and not isinstance(thread_id, str):
            raise ValueError('Choose a conversation')
        with self.lock:
            con = self._db()
            try:
                if thread_id is None:
                    rows = con.execute(f'''SELECT t.thread_id,
                        (SELECT question FROM chat_turn WHERE thread_id=t.thread_id ORDER BY turn_id LIMIT 1) AS title
                        FROM chat_thread t WHERE {CHAT_SCOPE} ORDER BY rowid DESC LIMIT 30''', scope).fetchall()
                    return {'threads': [dict(r) for r in rows]}
                self._check_thread(con, thread_id, scope)
                rows = con.execute('SELECT question,response_json FROM chat_turn WHERE thread_id=? ORDER BY turn_id DESC LIMIT 50', (thread_id,)).fetchall()
                return {'thread_id': thread_id, 'turns': [{'question': r['question'], **json.loads(r['response_json'])} for r in reversed(rows)]}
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
        scope = self._thread_filter(context['project_id'], context['class_id'], context['source_path'],
                                    context['graph']['class']['qualified_name'])
        con = self._db()
        try:
            with con:
                con.execute(
                    'INSERT OR IGNORE INTO chat_thread(thread_id,project_id,source_path,class_id) VALUES(?,?,?,?)',
                    (thread_id, context['project_id'], context['source_path'], context['class_id']),
                )
                self._check_thread(con, thread_id, scope)
                con.execute('UPDATE chat_thread SET class_id=? WHERE thread_id=? AND class_id IS NULL',
                            (context['class_id'], thread_id))
                con.execute(
                    'INSERT INTO chat_turn(thread_id,question,response_json) VALUES(?,?,?)',
                    (thread_id, question, json.dumps(response)),
                )
        finally:
            con.close()

    def send(self, payload):
        """Validate, gather current facts, run the agent, then save its reply."""
        question = payload.get('message')
        if not isinstance(question, str) or not question.strip() or len(question) > 8_000:
            raise ValueError('Enter a chat message shorter than 8,000 characters')
        question = question.strip()
        action = payload.get('action')
        if action is not None and (not isinstance(action, str) or action not in {'inspect', 'producers', 'match', 'clarify', 'complete'}):
            raise ValueError('Unknown library chat action')

        with self.lock:
            context = self.context(payload)
            thread_id = payload.get('thread_id')
            if thread_id is not None and not isinstance(thread_id, str):
                raise ValueError('Conversation identifier must be text')
            history = self.history({**payload, 'thread_id': thread_id})['turns'] if thread_id else []

            try:
                # An empty model choice means "Library tools": rule-based routing, no model.
                library_tools = payload.get('model') == ''
                config = ModelConfig.load(self.root) if self.model_factory is None and not library_tools else None
                if config and payload.get('model') and payload['model'] != 'configured:default':
                    selection = payload['model']
                    if isinstance(selection, str) and selection.startswith('cloud:'):
                        config = ModelConfig(*CLOUD_MODELS.resolve(selection))
                    else:
                        config = config.with_ollama_model(selection)
                if library_tools:
                    model = None
                else:
                    model = self.model_factory() if self.model_factory is not None else config.create()
                from studio_chat_agent import StudioAgent
                skills = StudioSkills(self.root, self.index, context)
                agent = StudioAgent(
                    context, question, history, action,
                    payload.get('output_type'), model, skills,
                    compact_context=bool(config and config.provider == 'gemini'),
                )
            except ImportError:
                raise ValueError('Install requirements.txt in the project virtual environment to enable LangGraph chat') from None
            try:
                result = agent.run()
            except ModelRequestError as error:
                if config:
                    failure = config.connection_failure(error)
                    if config.provider == 'gemini' and error.status == 400:
                        phase = 'the first model request' if agent.model_invocations == 1 else 'a follow-up model request'
                        failure += f' This happened on {phase}.'
                    raise ValueError(failure) from None
                raise
            self._source_is_unchanged(context)

            thread_id = thread_id or uuid.uuid4().hex
            visible_context = {
                key: context[key]
                for key in ('project', 'project_id', 'class_id', 'source_path', 'source_hash', 'source_set_hash',
                            'revision_kind', 'unsaved', 'selected_symbol', 'selected_symbols', 'template_path')
            }
            response = {
                'thread_id': thread_id,
                'reply': result['reply'],
                'trace': result['trace'],
                'observations': result['observations'],
                'agent_activity': result['agent_activity'],
                'mode': 'model' if result['model_used'] else 'library_tools',
                'model': config.model if config and result['model_used'] else None,
                'context': visible_context,
                'read_only': True,
            }
            self._save_turn(thread_id, context, question, response)
            return response


_SERVICES = {}
_LOCK = threading.Lock()


def chat_service(root):
    key = str(Path(root).resolve())
    with _LOCK:
        return _SERVICES.setdefault(key, ChatService(root))


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='MT chat utilities')
    parser.add_argument('command', choices=['start-ollama'])
    parser.parse_args()
    project_root = Path(__file__).resolve().parent
    executable = project_root / 'output' / 'ollama' / 'runtime' / 'ollama'
    if not executable.is_file():
        parser.error('The project Ollama runtime is missing. Install Ollama or restore output/ollama/runtime.')
    environment = {**os.environ,
                   'OLLAMA_HOST': '127.0.0.1:11434',
                   'OLLAMA_MODELS': str(project_root / 'output' / 'ollama' / 'models'),
                   'OLLAMA_NO_CLOUD': '1', 'OLLAMA_NUM_PARALLEL': '1',
                   'OLLAMA_CONTEXT_LENGTH': '32768', 'OLLAMA_KEEP_ALIVE': '30m'}
    os.execve(str(executable), [str(executable), 'serve'], environment)
