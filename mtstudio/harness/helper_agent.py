"""Helpers: a sub-agent the Chat or the design agent asks one narrow question, in a fresh context.

The asking agent calls `ask_helper` (Chat) or `agent_delegate` (design agent) with a short task and, optionally, the names it is about. The
helper is a bounded tool loop on the same local model (agents.HELPER), and it starts fresh: it is given only the task, the file's path, the names
and the current draft source, never the conversation or the run's messages, so a long thread does not crowd a small model's context and the
answer rests on its own reading.

What it may do is narrow on purpose (agents.HELPER, access 'read'): read the source, list the modules and parameters, find which step makes
something, measure with one evaluator (mass, volume, box, interference with a clearance ...), check the Brief and read a class. It cannot edit,
open a draft, reach the web or MCP, or ask another helper (one level deep). A call to anything else is refused with the reason and still counts as
a step. It stops at its step and time caps and answers from what it found.

Each helper run is kept as a run of kind 'helper' (runs.record_helper), a child of the run that asked it, so Missions shows it under its parent;
from the Chat it carries the conversation's id and is linked to the turn's change when the turn made one. What it returns is marked as the
helper's ('by': 'helper'), with its evidence: the tool calls it made and a short result of each.
"""
from __future__ import annotations

import json
import time

from mtstudio.harness import agents, tools

MAX_TASK = 400
SOURCE_CHARS = 12_000   # the draft source the helper starts with whole; past this it gets the file's outline and reads exact lines with read_source
RESULT_CHARS = 2_000    # one tool result as the helper's model reads it
EVIDENCE_CHARS = 300    # one tool result as the asking agent gets it back
NOTE = "A helper's answer (a read-only sub-agent on the same model), not the person's words: check its evidence before relying on it."
DELEGATE_NAMES = {'agent_delegate', 'agent.delegate', 'ask_helper'}

SYSTEM = """You are a helper in LOOM. Another agent asked you one narrow question about an MT model. You can only read and measure: you cannot change the model, open a draft or ask another helper.
Use your tools to find the answer: list_modules and read_source for what is in the model, find and open_page for which step makes something, measure for mass, volume, size or clearance (evaluator geometry.mass, geometry.interference ...), check_brief for the requirements.
Always call at least one tool before you answer: the model's material and its mass come from measure, not from the source text.
Then reply in two or three sentences: the answer, with the numbers and names your tools gave. Never state a number no tool returned. If your tools cannot answer it, say so plainly."""

NO_TOOL_NUDGE = ('You answered without using a tool. Call the tool that answers it first (measure with evaluator geometry.mass gives mass, volume and size; '
                 'check_brief the requirements; find which step makes something), then answer from what it returns.')


class HelperError(Exception):
    pass


# ---- the helper's tools: read-only, over the draft it was given ----------------------------------------------------------------------

class _Reader:
    """The model the helper reads: one file at one draft text, measured once however many questions are asked."""

    def __init__(self, root, source_path: str, source: str):
        self.root, self.source_path, self.source = root, source_path, source
        self._context = None

    def evaluation(self):
        if self._context is None:
            from mtstudio.harness import builtin, evaluators  # noqa: F401  (importing builtin registers the evaluators)
            self._context = evaluators.Context(self.root, self.source_path, source=self.source)
        return self._context

    def graph(self, build: bool):
        from mtstudio.harness import model_graph
        return model_graph.pages(self.root, self.source_path, self.source, build=build)


def _read_source(reader, module='', lines='', users_of='', inputs_of='', component=''):
    from mtstudio.studio.chat.edit import read_source
    return read_source(reader.source, str(module or ''), str(lines or ''), users_of=str(users_of or ''), inputs_of=str(inputs_of or ''),
                       component=str(component or ''), root=reader.root, source_path=reader.source_path)


def _list_modules(reader):
    graph = reader.graph(build=False)
    steps = [{'name': page['title'], 'class': page.get('qualified', ''), 'inputs': page.get('inputs', {})} for page in graph.values() if page['kind'] == 'step']
    parameters = [page['text'] for page in graph.values() if page['kind'] == 'parameter']
    return {'modules': steps[:40], 'parameters': parameters[:30], **({'more_modules': len(steps) - 40} if len(steps) > 40 else {})}


def _find(reader, words):
    from mtstudio.harness import model_graph
    try:
        graph = reader.graph(build=True)
    except Exception:   # noqa: BLE001  (a model that does not build: its text still names the steps)
        graph = reader.graph(build=False)
    found = model_graph.search(str(words or ''), graph)
    return {'found': found} if found else {'found': [], 'note': f'Nothing in the model matches "{words}".'}


def _open_page(reader, id):   # noqa: A002  (the parameter name the model sends)
    from mtstudio.harness import model_graph
    try:
        graph = reader.graph(build=True)
    except Exception:   # noqa: BLE001
        graph = reader.graph(build=False)
    page = model_graph.open_page(str(id or ''), graph)
    if page is None:
        raise HelperError(f'No page {id!r}: use an id from find.')
    return page


def _measure(reader, evaluator, args=None):
    from mtstudio.harness import evaluators
    from mtstudio.studio.chat.skills import MEASURE_EVALUATORS
    if evaluator not in MEASURE_EVALUATORS:
        raise HelperError(f'There is no evaluator {evaluator!r} for a model. Known: {", ".join(MEASURE_EVALUATORS)}.')
    rows = evaluators.run(evaluator, reader.evaluation(), args if isinstance(args, dict) else {})
    keep = ('quantity', 'value', 'unit', 'status', 'note')
    return {'evaluator': evaluator, 'results': [{key: row.get(key) for key in keep if row.get(key) not in (None, '')} for row in rows][:12]}


def _check_brief(reader):
    from mtstudio.harness import brief as briefs, verification
    from mtstudio.harness.guards import project_of
    project = project_of(reader.source_path)
    if not project:
        raise HelperError('The model is not in a User Library project, so it has no Brief.')
    brief = briefs.read(reader.root, project)['brief']
    if not brief['requirements']:
        return {'summary': 'The project has no requirements.', 'verdicts': []}
    report = verification.verify_brief(brief, reader.evaluation())
    return {'summary': report['summary'], 'verdicts': [{key: row.get(key) for key in ('id', 'title', 'verdict', 'value', 'unit')} for row in report['verdicts']][:20]}


def _describe_class(reader, name):
    from mtstudio.harness import mt_tools  # noqa: F401  (registers mt.describe_class)
    envelope = tools.call('mt.describe_class', tools.ToolContext(reader.root, allow=('read',)), {'name': str(name or '')})
    if not envelope['ok']:
        raise HelperError(envelope['error'] + (f' {envelope["hint"]}' if envelope.get('hint') else ''))
    return envelope['data']


def _string(description):
    return {'type': 'string', 'description': description}


TOOLS = {   # name: (description, properties, required, run)
    'list_modules': ('The modules (steps) of the model with their class and inputs, and its parameters.', {}, [], _list_modules),
    'read_source': ('Exact numbered lines of the model source: every line about one module (module), a line range (lines "40-90"), what uses a '
                    'parameter, module or value (users_of), or what a module or value is built from (inputs_of). component reads a part file of '
                    'an assembly instead (module name, class or library path), with the same options. Find before you read: locate, then read '
                    'only the lines you need.',
                    {'module': _string('A module name'), 'lines': _string('A line range, "start-end"'),
                     'users_of': _string('A parameter, module or value: the lines that use it'),
                     'inputs_of': _string('A module or value: the lines it is built from'),
                     'component': _string('A component of the assembly to read instead (module name, class or library path)')}, [], _read_source),
    'find': ('Find the steps, faces and parameters the words name ("top plate", "mounting hole"): which module makes something.',
             {'words': _string('What to look for')}, ['words'], _find),
    'open_page': ('Read one page from find: a step (its class, inputs, size, what it feeds), a face (where it is, which step made it) or a parameter.',
                  {'id': _string('A page id from find, such as step:base or face:base.top')}, ['id'], _open_page),
    'measure': ('Measure the model with one evaluator: geometry.mass (mass, volume, box), geometry.interference (overlaps; args {"clearance": metres} '
                'for pairs closer than that), part.topology (faces, edges, holes), part.shape (bodies, box sides), model.builds (does it build), '
                'assembly.mates, cost.material; the list holds the rest.',
                {'evaluator': _string('The evaluator id, such as geometry.mass'),   # schemas() adds the list of ids (MEASURE_EVALUATORS)
                 'args': {'type': 'object', 'description': 'Its arguments (optional)'}}, ['evaluator'], _measure),
    'check_brief': ("Check the model against the project's Brief: a verdict for every requirement.", {}, [], _check_brief),
    'describe_class': ('The exact declaration of one MT class: its inputs with types, units and defaults, and its outputs.',
                       {'name': _string('The class name, such as Geometry.Solids.Box')}, ['name'], _describe_class),
}


def schemas() -> list[dict]:
    """The helper's tools as the model sees them. measure lists every evaluator it may run (the Chat's measure list), so a small model picks
    one by name instead of guessing an id ("the others the Chat can run" named none: agents review 2026-12-09)."""
    from mtstudio.studio.chat.skills import MEASURE_EVALUATORS

    def shown(name, properties):
        if name != 'measure':
            return properties
        return {**properties, 'evaluator': {**properties['evaluator'], 'enum': list(MEASURE_EVALUATORS)}}
    return [{'type': 'function', 'function': {'name': name, 'description': description,
                                              'parameters': {'type': 'object', 'properties': shown(name, properties), 'required': required}}}
            for name, (description, properties, required, _) in TOOLS.items()]


def _refusal(name: str) -> str | None:
    """Why a call the helper may not make is refused, or None when it is one of its tools."""
    if name in TOOLS:
        return None
    if name in DELEGATE_NAMES:
        return 'A helper cannot ask another helper: delegation is one level deep. Answer from your own tools.'
    resolved = tools.resolve_name(name)
    if resolved in tools.REGISTRY and tools.REGISTRY[resolved].access != 'read':
        return f'{name} is a {tools.REGISTRY[resolved].access} tool: a helper may only read and measure, never change the model or reach outside it.'
    return f'{name} is not one of your tools. Your tools: {", ".join(TOOLS)}.'


def _run_tool(reader, name: str, arguments) -> dict:
    refused = _refusal(name)
    if refused:
        return {'ok': False, 'error': refused}
    description, properties, required, run = TOOLS[name]
    arguments = arguments if isinstance(arguments, dict) else {}
    arguments = {key: value for key, value in arguments.items() if key in properties}
    missing = [key for key in required if arguments.get(key) in (None, '')]
    if missing:
        return {'ok': False, 'error': f'{name} needs {", ".join(missing)}.'}
    try:
        return {'ok': True, 'data': run(reader, **arguments)}
    except (HelperError, ValueError, KeyError, TypeError, OSError) as error:
        return {'ok': False, 'error': str(error)[:400]}
    except Exception as error:   # noqa: BLE001  (a tool that breaks is that call's result, never the end of the helper)
        return {'ok': False, 'error': f'{name} failed: {type(error).__name__}: {error}'[:400]}


# ---- the model ------------------------------------------------------------------------------------------------------------------------

def bounded(client, seconds: float):
    """The asking agent's own model client, with its HTTP wait cut to the helper's time cap (an Ollama call is not stopped part-way otherwise)."""
    from mtstudio.harness.model_answerer import OllamaClient
    if isinstance(client, OllamaClient):
        return OllamaClient(client.url[:-len('/api/chat')] if client.url.endswith('/api/chat') else client.url, client.model, think=client.think,
                            temperature=client.temperature, timeout=max(5, int(seconds)), seed=client.seed, context=client.context, max_tokens=client.max_tokens)
    return client


def chat_client(root, seconds: float):
    """(client, model, problem) for a helper the Chat asks: the Chat's own local model. A hosted or missing model gives a problem, not a client."""
    from mtstudio.studio.chat.service import CHAT_CONTEXT, ModelConfig
    try:
        config = ModelConfig.load(root)
    except Exception as error:   # noqa: BLE001
        return None, '', f'The Chat model settings could not be read ({type(error).__name__}).'
    if config.provider != 'ollama' or not config.model:
        return None, config.model or '', 'A helper runs on a local Ollama model, and the Chat has none set.'
    from mtstudio.harness.model_answerer import OllamaClient
    try:
        # the Chat's own context size: the same model at another num_ctx makes Ollama reload it twice in the Chat's turn (audit CS-018)
        return OllamaClient(config.base_url, config.model, timeout=max(5, int(seconds)), context=config.context or CHAT_CONTEXT), config.model, ''
    except ValueError as error:   # an address that is not this PC or a private network
        return None, config.model, str(error)


# ---- one delegation -------------------------------------------------------------------------------------------------------------------

def _opening(task: str, source_path: str, source: str, names) -> str:
    named = ', '.join(str(item)[:80] for item in (names if isinstance(names, list) else [names] if names else []) if str(item).strip())[:400]
    text = source if len(source) <= SOURCE_CHARS else _outline(source)
    return (f'Question: {task}\n' + (f'About: {named}\n' if named else '') + f'\nModel: {source_path}\n\nIts source as it is now (unsaved changes included):\n{text}')


def _outline(source: str) -> str:
    """A draft too long to start with whole: its outline (descriptor, signature, configuration, module declarations), cut to SOURCE_CHARS, and
    how to read the rest. The start of the file alone (the old way) showed the parameters but none of the modules past the cut."""
    from mtstudio.studio.chat.source import FIND_FIRST, outline
    shortened = outline(source)
    if shortened is None:
        return source[:SOURCE_CHARS] + f'\n... ({len(source) - SOURCE_CHARS} more characters: read them with read_source)'
    if len(shortened) > SOURCE_CHARS:
        shortened = shortened[:SOURCE_CHARS].rsplit('\n', 1)[0] + '\n// ... the rest of the outline is not shown'
    total = source.count('\n') + 1
    return f'(an outline: the file is {total} lines, too long to give whole; assignments are not shown. {FIND_FIRST})\n' + shortened


def _short(value, limit: int) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)
    return text if len(text) <= limit else text[:limit] + '...'


def delegate(root, *, task: str, source_path: str, source: str, client, model: str = '', names=None, parent: str = '', thread: str = '',
             caller: str = '', depth: int = 0, steps: int | None = None, seconds: float | None = None, clock=time.monotonic) -> dict:
    """Ask a helper one question and return its answer with its evidence. Never raises: a refusal or a failure is a result with `error`."""
    steps = int(steps or agents.HELPER['steps'])
    seconds = float(seconds or agents.HELPER['seconds'])
    task = ' '.join(str(task or '').split())[:MAX_TASK]
    out = {'by': 'helper', 'task': task, 'note': NOTE, 'answer': '', 'evidence': [], 'steps': 0, 'seconds': 0.0, 'model': model or getattr(client, 'model', '') or '',
           'limits': {'steps': steps, 'seconds': seconds}}
    if depth >= 1:
        return {**out, 'ok': False, 'error': 'A helper cannot ask another helper: delegation is one level deep.'}
    if not task:
        return {**out, 'ok': False, 'error': 'Say what the helper should find out.'}
    if client is None:
        return {**out, 'ok': False, 'error': 'No local model is available for a helper.'}
    reader = _Reader(root, source_path, source or '')
    messages = [{'role': 'system', 'content': SYSTEM}, {'role': 'user', 'content': _opening(task, source_path, source or '', names)}]
    offered = schemas()
    started, calls, answer, stopped, failure, nudged = clock(), 0, '', '', '', False
    try:
        while True:
            if clock() - started > seconds:
                stopped = 'time'
                break
            message = client.chat(messages, offered if calls < steps else [])
            messages.append({key: value for key, value in message.items() if key in ('role', 'content', 'tool_calls')})
            asked = message.get('tool_calls') or []
            text = (message.get('content') or '').strip()
            if not asked and calls == 0 and not nudged and steps > 0:   # a small model may answer from the source alone: once, send it to its tools (2026-12-09 GPU check)
                nudged = True
                messages.append({'role': 'user', 'content': NO_TOOL_NUDGE})
                continue
            if not asked or calls >= steps:
                answer = text
                break
            for call in asked:
                function = call.get('function', {})
                name, arguments = str(function.get('name') or ''), function.get('arguments') or {}
                if isinstance(arguments, str):
                    try:
                        arguments = json.loads(arguments)
                    except ValueError:
                        arguments = {}
                if calls >= steps:
                    messages.append({'role': 'tool', 'tool_name': name, 'content': json.dumps({'ok': False, 'error': 'No steps left: answer now.'})})
                    continue
                calls += 1
                envelope = _run_tool(reader, name, arguments)
                messages.append({'role': 'tool', 'tool_name': name, 'content': _short({key: value for key, value in envelope.items()}, RESULT_CHARS)})
                out['evidence'].append({'tool': name, 'args': _short(arguments, 160), 'ok': envelope['ok'],
                                        'result': _short(envelope.get('data') if envelope['ok'] else envelope.get('error'), EVIDENCE_CHARS)})
            if calls >= steps:
                messages.append({'role': 'user', 'content': f'You have used your {steps} steps. Answer now from what you found.'})
    except Exception as error:   # noqa: BLE001  (the model is off, unreachable or too slow: a clear failure, never a crash in the asking agent)
        failure = f'The helper could not reach its model ({type(error).__name__}: {error})'[:300]
    out.update(steps=calls, seconds=round(clock() - started, 1))
    if failure:
        out.update(ok=False, error=failure)
    elif not answer:
        out.update(ok=False, error='The helper stopped at its time cap before it answered.' if stopped == 'time' else 'The helper gave no answer.')
    else:
        out.update(ok=True, answer=answer[:1500], stopped='steps' if calls >= steps else '')
    out['run'] = _record(root, source_path, out, parent=parent, thread=thread, caller=caller)
    return out


def _record(root, source_path: str, out: dict, *, parent: str, thread: str, caller: str) -> dict | None:
    """Keep the helper run beside the other runs, under its parent. A file outside a project has no runs folder; a failure to write never costs the answer."""
    from mtstudio.harness import runs
    from mtstudio.harness.guards import project_of
    project = project_of(source_path)
    if not project:
        return None
    try:
        run = runs.record_helper(root, project, source_path=source_path, task=out['task'] or 'A question for a helper', model=out['model'], parent=parent,
                                 thread=thread, caller=caller, answer=out.get('answer') or '', error=out.get('error') or '', evidence=out['evidence'],
                                 steps=out['steps'], seconds=out['seconds'])
        return {'id': run['id'], 'project': project}
    except Exception as error:   # noqa: BLE001
        return {'error': f'{type(error).__name__}: {error}'[:200]}
