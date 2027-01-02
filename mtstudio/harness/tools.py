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

import json
import re
import time
from dataclasses import dataclass, field
from difflib import get_close_matches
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
    pattern: str = ''       # the form a text must have (a regular expression), told in the schema; the tool still checks it and says why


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
    """A request a tool cannot satisfy. `hint` says what to try, so a model can correct itself. `steer`: nothing went wrong, the harness sends the
    agent another way (plan a product before drawing it): shown as a turn in the build, not as a failure in red. `corrected`: the arguments to change
    when there is only one sensible correction; the hint then ends with the whole call, ready to send. Never a guess that could change the geometry."""

    def __init__(self, message: str, hint: str = '', suggestions: list | None = None, steer: bool = False, corrected: dict | None = None):
        super().__init__(message)
        self.hint, self.suggestions, self.steer, self.corrected = hint, suggestions or [], steer, corrected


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

    def forget(self, name: str) -> None:
        """Read a facility afresh when it is next asked for: the class library, once this run has written a class."""
        self._made.pop(name, None)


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
    if param.pattern:
        spec['pattern'] = param.pattern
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


# The Chat's names for the same tools (skills were written with either): one name works on every surface (TL-016)
CHAT_NAMES = {'measure': 'draft.measure', 'read_source': 'draft.read', 'read_skill': 'skill.read', 'flex_check': 'draft.flex', 'calculate': 'calc.evaluate',
              'find_class': 'mt.find_class'}


_A = {'integer': 'a whole number', 'number': 'a number', 'string': 'text', 'boolean': 'true or false', 'object': 'an object {...}', 'array': 'a list [...]'}


def resolve_name(name: str) -> str:
    """The tool id for a name a model sent: ids use dots, function names cannot, so `find_class` and `mt.find_class` both work."""
    if name in REGISTRY:
        return name
    if CHAT_NAMES.get(name) in REGISTRY:
        return CHAT_NAMES[name]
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


def _ready(tool: Tool, args: dict, corrected: dict) -> str:
    """The refused call with its correction, to send as it is. None takes an argument out. A long call is not repeated: only what changes is said."""
    whole = {key: value for key, value in {**args, **corrected}.items() if value is not None}
    text, gone = json.dumps(whole, ensure_ascii=False), [key for key, value in corrected.items() if value is None]
    if len(text) > 600:
        return 'Send the same call with ' + json.dumps({key: value for key, value in corrected.items() if value is not None}, ensure_ascii=False) + (f', without {", ".join(gone)}.' if gone else '.')
    return f'Send this: {tool.id.replace(".", "_")} {text}'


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


PROSE = {'note', 'answer', 'question', 'left_out', 'text', 'summary', 'say', 'reason', 'message', 'why', 'content', 'body', 'description', 'title', 'comment', 'query'}   # words, where a lone " may be meant
STRAY_QUOTES = ('Values of this call ended (or began) with a stray " and it was taken off: send ["base", "boss"] and "x = 10 mm", '
                'not ["base\\"", "boss\\""] and "x = 10 mm\\"". Check how you write the next call.')


def _unquoted(value, fixed: list):
    """A value with an odd number of " that ends (or starts) with one: a model's escaping slipped, as each value of a part agent's calls
    did in the floor lamp (41 of the Arm's 56 refusals, 2026-12-19: 'tube_outer"', 'Geometry.Solids.HollowTube"', "reach = 825 mm\""). An odd
    count is never MT (a text in quotes is never closed), so the stray one goes, and the call says so."""
    if isinstance(value, str):
        if value.count('"') % 2:
            if value.endswith('"'):
                fixed.append(value)
                return value[:-1]
            if value.startswith('"'):
                fixed.append(value)
                return value[1:]
        return value
    if isinstance(value, list):
        return [_unquoted(item, fixed) for item in value]
    if isinstance(value, dict):
        return {key: _unquoted(item, fixed) for key, item in value.items()}
    return value


def _plain(param: Param, value):
    """The value as the parameter's type when its meaning is beyond doubt: "true" for true, "3" or 3.0 for 3, Part for part. Else as it was sent."""
    if param.type == 'string' and isinstance(value, (int, float)) and not isinstance(value, bool):      # section_at_mm: 0 is as good as "0"
        value = repr(value)
    if isinstance(value, str):
        text = value.strip()
        if param.enum and value not in param.enum:
            value = next((item for item in param.enum if isinstance(item, str) and item.lower() == text.lower()), value)
        if param.type == 'boolean' and text.lower() in ('true', 'false'):
            return text.lower() == 'true'
        if param.type in ('integer', 'number') and re.fullmatch(r'[+-]?\d+(\.\d+)?', text):
            value = float(text) if '.' in text else int(text)
    if param.type == 'integer' and isinstance(value, float) and value.is_integer():
        value = int(value)
    return value


def _arguments(tool: Tool, given, fixed: list | None = None) -> dict:
    if given is None:
        given = {}
    if not isinstance(given, dict):
        raise ToolError(f'The arguments of {tool.id} must be an object.', hint=_usage(tool))
    fixed = [] if fixed is None else fixed
    given = {key: value if key in PROSE else _unquoted(value, fixed) for key, value in given.items()}
    names = {p.name for p in tool.params}
    sent = set(given)
    given = dict(given)
    for wrong, right in tool.aliases:   # the name a model often sends for a parameter, taken as the right one when that one is not also given
        if wrong in given and wrong not in names and right not in given:
            given[right] = given.pop(wrong)
    called, usage, wrong, renamed, other, values = tool.id.replace('.', '_'), _usage(tool), [], {}, None, {}      # every problem is told at once, not one per call
    unknown = sorted(set(given) - names)
    if unknown:
        other = _better_tool(tool, sent)
        wrong.append(f'{called} does not take {", ".join(unknown)}.')
        for name in unknown:      # a slip of spelling (projct), when nothing else could be meant
            near = get_close_matches(name, [item for item in names if item not in given], n=2, cutoff=0.8)
            if len(near) == 1 and near[0] not in renamed.values():
                renamed[name] = near[0]
    for param in tool.params:
        value = given.get(param.name, UNSET)
        if value is UNSET or value is None:
            if param.required and param.name not in renamed.values():
                wrong.append(f'{called} needs {param.name}: {param.description}'.strip().rstrip(':'))
            values[param.name] = param.default
            continue
        value = _plain(param, value)
        if not isinstance(value, PARAM_TYPES[param.type]) or (param.type in {'integer', 'number'} and isinstance(value, bool)):
            wrong.append(f'{called}: {param.name} must be {_A.get(param.type, "a " + param.type)}.')   # the name the model called, and how (TL-017)
        elif param.enum and value not in param.enum:
            wrong.append(f'{called}: {param.name} must be one of {", ".join(map(str, param.enum))}.')
        values[param.name] = value
    if wrong:
        ready = len(wrong) == 1 and unknown and set(renamed) == set(unknown)
        raise ToolError(' '.join(wrong), hint=usage + (f' These arguments fit {other.id.replace(".", "_")} instead: {_usage(other)}' if other else ''),
                        corrected={**{name: None for name in unknown}, **{right: given[name] for name, right in renamed.items()}} if ready and other is None else None)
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
        place = context.state.get('check_place')      # a planned product: shapes belong in the part's own file (product_tools.py)
        if place is not None:
            place(tool.id, context, args or {})
        with stopping_when(getattr(context, 'stop', None)):      # the run's Cancel also ends the geometry work this call started
            fixed = []
            values = _arguments(tool, args, fixed)
            if fixed:
                envelope['note'] = STRAY_QUOTES
            output = tool.run(context, **values)
        envelope.update(ok=True, data=output['data'], sources=output.get('sources', []))
    except ToolError as error:   # every refusal says what to do: one with no hint of its own gets the tool's usage (TL-017)
        known = REGISTRY.get(envelope['tool'])
        envelope.update(error=str(error), hint=error.hint or (_usage(known) if known is not None else ''), suggestions=error.suggestions)
        if known is not None and getattr(error, 'corrected', None) and isinstance(args, dict):
            envelope['hint'] = f'{envelope["hint"]} {_ready(known, args, error.corrected)}'.strip()
        if getattr(error, 'steer', False):
            envelope['steer'] = True
    except ValueError as error:   # an unknown tool id
        envelope['error'] = str(error)
    except Exception as error:   # a bug or an unreadable file in a tool: reported, never raised into a model loop
        envelope['error'] = f'{tool_id} failed: {type(error).__name__}: {error}'
    envelope['seconds'] = round(time.monotonic() - clock, 3)
    return envelope
