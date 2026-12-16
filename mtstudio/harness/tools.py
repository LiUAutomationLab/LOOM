"""The tool contract: the one way anything an agent (or Oscar) can do is declared, called, checked and recorded.

A tool has an id, a description written for a model ("when to use this"), typed parameters, and an access class. Calling one
always returns the same envelope, whatever the tool does:

    {tool, ok, data, sources, error, hint, seconds, args}

`sources` is the point. Every tool says what it read to produce its data (a class, a document, a command), so an answer built from
tool results can cite them, and an answer with no sources can be refused. A tool never raises to its caller: bad arguments,
missing things and internal failures come back as `ok: false` with a message a model can act on.

Plug-in model: a module registers tools with `register(Tool(...))` when imported; nothing else needs to change. The schemas are in
the function-calling shape most model servers (Ollama, OpenAI-compatible) accept, so a model loop can offer the whole registry,
or the subset a skill allows. Evaluators (see evaluators.py) measure a model; tools find out and propose. A later adapter can expose
an evaluator as a tool; the envelope is the same on purpose.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from mtstudio.language.mt_cancel import stopping_when

ACCESS = ('read', 'propose', 'act', 'reach', 'screen')   # see docs/harness/04: what a tool may touch, least to most
PARAM_TYPES = {'string': str, 'integer': int, 'number': (int, float), 'boolean': bool, 'object': dict, 'array': (list, str), 'value': (str, list, int, float)}   # value: an MT expression, or a JSON list for a list input (no MT list inside a JSON string, 2026-12-10)   # an array of strings; one string (one item per line) is accepted too
UNSET = object()


@dataclass(frozen=True)
class Param:
    name: str
    type: str = 'string'
    description: str = ''
    required: bool = True
    enum: tuple = ()
    default: object = None
    items: str = 'string'   # what an array holds, as the model is told


@dataclass(frozen=True)
class Tool:
    id: str
    label: str
    description: str          # for a model: what it does and when to reach for it
    params: tuple
    run: Callable             # run(context, **args) -> result(...)
    access: str = 'read'
    version: str = '1'
    returns: str = ''         # one line on what `data` holds
    aliases: tuple = ()       # (wrong name, right name) pairs a model often sends for a parameter, accepted as the right one
    example: str = ''         # one correct call, shown when a call is refused, e.g. 'draft_set_input(module="base", input="sizeZ", value="15 mm")'


class ToolError(Exception):
    """A request a tool cannot satisfy. `hint` says what to try, so a model can correct itself."""

    def __init__(self, message: str, hint: str = '', suggestions: list | None = None):
        super().__init__(message)
        self.hint, self.suggestions = hint, suggestions or []


def source(kind: str, ref: str, title: str = '', **extra) -> dict:
    """What a tool read. Kinds in use: class, model, doc, command, tutorial, faq."""
    return {'kind': kind, 'ref': ref, 'title': title or ref, **extra}


def result(data, sources=()) -> dict:
    return {'data': data, 'sources': list(sources)}


def model_path(context, source_path) -> Path:
    """A .mt file inside the library, as a resolved path, or a tool error. An absolute path, `..` and a path through a link that leaves the library are refused."""
    root = Path(context.root).resolve()
    try:
        file = (root / str(source_path or '')).resolve()
    except (OSError, ValueError):
        raise ToolError('Give the path of a .mt model inside the library, such as User Library/Project/Model.mt.') from None
    if root not in file.parents or file.suffix != '.mt':
        raise ToolError('Give the path of a .mt model inside the library, such as User Library/Project/Model.mt.')
    return file


class ToolContext:
    """What tools run against: the library root, an optional project scope, and the access classes this run may use.

    Facilities such as the MT library, the docs index and the ribbon map are provided lazily by name (`context.get('library')`), so
    a new tool module can bring its own without this class changing.
    """

    def __init__(self, root, *, project: str | None = None, allow: tuple = ('read',), providers: dict | None = None):
        self.root = Path(root)
        self.project = project
        self.allow = set(allow)
        self.granted: set = set()   # single tools this run may use outside its access classes: the MCP tools a person allow-listed (audit AW-001)
        self._providers = dict(PROVIDERS)
        self._providers.update(providers or {})
        self._made: dict = {}
        self.stop: Callable | None = None   # () -> has a person stopped the run this context serves?
        self.state: dict = {}   # what a run keeps between tool calls (an open draft); never shared with another run

    def get(self, name: str):
        if name not in self._made:
            if name not in self._providers:
                raise ToolError(f'This workspace has no {name!r} facility.')
            self._made[name] = self._providers[name](self)
        return self._made[name]


REGISTRY: dict[str, Tool] = {}
PROVIDERS: dict[str, Callable] = {}   # facility name -> factory(context); modules add theirs when imported


def provider(name: str):
    def wrap(factory):
        PROVIDERS[name] = factory
        return factory
    return wrap


def param_schema(param: Param) -> dict:
    """One parameter as JSON schema, the same for a model's tool list and for MCP."""
    if param.type == 'value':
        spec = {'anyOf': [{'type': 'string'}, {'type': 'number'}, {'type': 'array', 'items': {'type': 'string'}}], 'description': param.description}
    else:
        spec = {'type': param.type, 'description': param.description}
    if param.type == 'array':
        spec['items'] = {'type': param.items}
    if param.enum:
        spec['enum'] = list(param.enum)
    return spec


def register(tool: Tool) -> Tool:
    if not tool.id or ' ' in tool.id:
        raise ValueError(f'Tool id {tool.id!r} is not valid.')
    if tool.access not in ACCESS:
        raise ValueError(f'{tool.id}: access is one of {", ".join(ACCESS)}.')
    names = [param.name for param in tool.params]
    if len(set(names)) != len(names):
        raise ValueError(f'{tool.id} declares a parameter twice.')
    for param in tool.params:
        if param.type not in PARAM_TYPES:
            raise ValueError(f'{tool.id}.{param.name}: type is one of {", ".join(PARAM_TYPES)}.')
        if not param.required and param.default is None and param.type != 'string':
            raise ValueError(f'{tool.id}.{param.name}: an optional {param.type} needs a default.')
    REGISTRY[tool.id] = tool
    return tool


def get(tool_id: str) -> Tool:
    if tool_id not in REGISTRY:
        raise ValueError(f'There is no tool {tool_id!r}. Known: {", ".join(sorted(REGISTRY)) or "none"}.')
    return REGISTRY[tool_id]


def describe(tool: Tool) -> dict:
    return {'id': tool.id, 'label': tool.label, 'description': tool.description, 'access': tool.access, 'version': tool.version, 'returns': tool.returns,
            'params': [{'name': p.name, 'type': p.type, 'description': p.description, 'required': p.required, 'enum': list(p.enum), 'default': p.default} for p in tool.params]}


def catalog(access: tuple | None = None) -> list[dict]:
    return [describe(REGISTRY[key]) for key in sorted(REGISTRY) if access is None or REGISTRY[key].access in access]


def groups() -> list[str]:
    """The tool groups: the part of an id before its first dot (`mt`, `app`, `doc`, `draft`)."""
    return sorted({key.partition('.')[0] for key in REGISTRY})


def schemas(ids: list[str] | None = None, access: tuple = ('read',), groups: tuple | None = None) -> list[dict]:
    """The tools as function-calling schemas for a model server. `ids` narrows to what a skill allows, `groups` to the tool groups a workspace
    needs: a model offered only the tools that bear on the question is confused less, and spends less of its context on schemas."""
    rows = []
    for key in sorted(REGISTRY):
        tool = REGISTRY[key]
        if (ids is not None and key not in ids) or tool.access not in access or (groups is not None and key.partition('.')[0] not in groups):
            continue
        properties = {}
        for param in tool.params:
            properties[param.name] = param_schema(param)
        rows.append({'type': 'function', 'function': {'name': tool.id.replace('.', '_'), 'description': tool.description,
                                                      'parameters': {'type': 'object', 'properties': properties, 'required': [p.name for p in tool.params if p.required]}}})
    return rows


def resolve_name(name: str) -> str:
    """The tool id for a name a model sent: ids use dots, function names cannot, so `find_class` and `mt.find_class` both work."""
    if name in REGISTRY:
        return name
    for key in REGISTRY:
        if key.replace('.', '_') == name:
            return key
    short = [key for key in REGISTRY if key.rsplit('.', 1)[-1] == name]
    return short[0] if len(short) == 1 else name   # `apply` could be draft.apply or something else: guessing would run the wrong tool, so an ambiguous short name stays unresolved


def _usage(tool: Tool) -> str:
    """How to call a tool, for a refusal: its parameters and one correct example. Small models copy the example far better than they
    read a schema (the create benchmark: llama3.1:8b sent the wrong argument names 139 times in 20 tasks)."""
    takes = 'It takes: ' + (', '.join(p.name + ('' if p.required else ' (optional)') for p in tool.params) or 'no arguments') + '.'
    return takes + (f' Example: {tool.example}' if tool.example else '')


def _better_tool(tool: Tool, names: set) -> Tool | None:
    """Another tool whose parameters the call's arguments fit better: the model reached for the wrong tool (set_input with class and
    name is an insert). Only tools in the same group, so the hint stays on the same kind of work."""
    def fit(other):
        own = {p.name for p in other.params} | {wrong for wrong, _ in other.aliases}
        return len(names & own)
    group = tool.id.partition('.')[0]
    candidates = [other for key, other in REGISTRY.items() if key != tool.id and key.partition('.')[0] == group]
    best = max(candidates, key=fit, default=None)
    return best if best is not None and fit(best) > fit(tool) else None


def _arguments(tool: Tool, given) -> dict:
    if given is None:
        given = {}
    if not isinstance(given, dict):
        raise ToolError(f'The arguments of {tool.id} must be an object.', hint=_usage(tool))
    names = {p.name for p in tool.params}
    sent = set(given)
    given = dict(given)
    for wrong, right in tool.aliases:   # the name a model often sends for a parameter, taken as the right one when that one is not also given
        if wrong in given and wrong not in names and right not in given:
            given[right] = given.pop(wrong)
    unknown = sorted(set(given) - names)
    if unknown:
        other = _better_tool(tool, sent)
        hint = _usage(tool) + (f' These arguments fit {other.id.replace(".", "_")} instead: {_usage(other)}' if other else '')
        raise ToolError(f'{tool.id.replace(".", "_")} does not take {", ".join(unknown)}.', hint=hint)
    values = {}
    for param in tool.params:
        value = given.get(param.name, UNSET)
        if value is UNSET or value is None:
            if param.required:
                raise ToolError(f'{tool.id.replace(".", "_")} needs {param.name}: {param.description}'.strip().rstrip(':'), hint=_usage(tool))
            values[param.name] = param.default
            continue
        wanted = PARAM_TYPES[param.type]
        if not isinstance(value, wanted) or (param.type in {'integer', 'number'} and isinstance(value, bool)):
            raise ToolError(f'{tool.id}: {param.name} must be a {param.type}.')
        if param.enum and value not in param.enum:
            raise ToolError(f'{tool.id}: {param.name} must be one of {", ".join(map(str, param.enum))}.')
        values[param.name] = value
    return values


def call(tool_id: str, context: ToolContext, args: dict | None = None) -> dict:
    """Run a tool and return its envelope. Never raises: a wrong request is a result a model can read and fix."""
    clock = time.monotonic()
    envelope = {'tool': tool_id, 'ok': False, 'data': None, 'sources': [], 'error': '', 'hint': '', 'suggestions': [], 'args': args or {}, 'seconds': 0.0}
    try:
        tool = get(resolve_name(tool_id))
        envelope['tool'] = tool.id
        if tool.access not in context.allow and tool.id not in getattr(context, 'granted', ()):
            raise ToolError(f'{tool.id} is a {tool.access} tool and this run may only use: {", ".join(sorted(context.allow))}.')
        with stopping_when(getattr(context, 'stop', None)):      # the run's Cancel also ends the geometry work this call started
            output = tool.run(context, **_arguments(tool, args))
        envelope.update(ok=True, data=output['data'], sources=output.get('sources', []))
    except ToolError as error:
        envelope.update(error=str(error), hint=error.hint, suggestions=error.suggestions)
    except ValueError as error:   # an unknown tool id
        envelope['error'] = str(error)
    except Exception as error:   # a bug or an unreadable file in a tool: reported, never raised into a model loop
        envelope['error'] = f'{tool_id} failed: {type(error).__name__}: {error}'
    envelope['seconds'] = round(time.monotonic() - clock, 3)
    return envelope
