"""The short tool list a live build starts with (docs: the Chat agent plan, step 0, 2026-12-24).

A build from the Chat carried every tool in every request: 95 of them for "build me a cup", about 22,800 tokens as the model counts them, most of
the context of a small local model before it had done anything. Over 112 saved runs of the skill evals 20 tools made 97 % of the calls. So code
picks the start list from the kind of file and the words of the request, in order of use, and stops at a share of the model's own context (budget);
a model with a large context starts with every tool; everything else stays
one call away: any tool called by its name is brought back, and tools_open(kit) brings a group.

    choose(rows, ...)     which offered schemas stay and which are set aside
    open_schema(groups)   tools_open as the model sees it: every group with the names of its tools

Pure functions on schemas; the design agent holds the state (design_agent.DesignAgent._shorten).
"""
from __future__ import annotations

import json
import re

CHARS_PER_TOKEN = 3.8      # measured on Qwen 3.8 with these schemas (2026-12-24): 86,416 characters were 22,799 tokens
SHARE = 0.1                # of the model's context: what the start list may cost (6,500 tokens of 65,536)
LEAST = 6000               # tokens: with 4,000 the measured everyday tools no longer fit (tests/test_short_tools.py)
WHOLE_FROM = 100_000       # tokens of context: from here on every tool is offered from the start, about 23,000 tokens
OPEN_CHARS = 8000          # what opening one group may add; the rest of a large group is named, and comes when called

CORE = ('draft.insert', 'draft.apply', 'draft.set_input', 'draft.set_parameter', 'draft.state', 'draft.measure', 'draft.read', 'draft.undo', 'mt.describe_class',
        'mt.find_class', 'skill.read', 'mt.grammar', 'agent.ask_person', 'view.look')
SHAPE = ('part.sketch', 'part.extrude')      # before the rest of an assembly's tools: its parts are drawn first
FEATURE = (*SHAPE, 'part.probe', 'part.cut', 'part.join', 'part.offset_plane')
ASSEMBLY = ('part.component', 'part.mate', 'assembly.attach', 'assembly.place', 'assembly.state')
FASTEN = ('assembly.fasten',)
DOCUMENT = ('doc.find', 'doc.lookup', 'doc.bind')
WRITE = ('document.write',)
CHANGE = ('view.pick', 'view.person_selection')
KIND = ('file.kind', 'file.start_new')
WEB = ('doc.find', 'doc.lookup', 'web.search', 'web.open', 'part.sources')      # the order the sizes rule names: the project's documents first
PRODUCT = ('product.plan', 'product.part', 'product.finish', 'product.state')
TAIL = ('draft.verify', *KIND, 'mt.find_usage', 'calc.evaluate', 'draft.flex', 'part.material', 'skill.list', 'part.pattern')

LATER = ('draft.read', 'draft.set_parameter')

TOGETHER = re.compile(r'\b(?:assembl\w*|mates?|mated|weld\w*|bolt\w*|screw\w*|hinge\w*|fasten\w*|two parts|parts?\s+(?:that|which)\s+fit|components?)\b', re.I)
FASTENED = re.compile(r'\b(?:bolt\w*|screw\w*|fasten\w*|nuts?|washers?)\b', re.I)
WRITTEN = re.compile(r'\b(?:write|draft|document|report|specification|manual|instructions?|datasheet|hand-?over)\b', re.I)
LOOKED_UP = re.compile(r'\b(?:standard(?!\s+(?:planes?|library)\b)|specification|spec|table|iso|din|clause|datasheet|document)\b', re.I)

# The two longest descriptions, with what nearly every call used; the rest of their parameters still work, and the full text comes with tools_open.
FORMS = ('module.insert', 'module.edit', 'module.rename', 'module.delete', 'module.suppress', 'module.unsuppress', 'parameter.add', 'parameter.edit', 'parameter.set',
         'parameter.delete', 'module.mate')
KINDS = {'file_kind': 'Say what the open file is, before the first feature: a part (one solid piece) or an assembly (separate pieces).',
         'file_start_new': 'Build a new part or assembly in a new file, which opens in their window; the open file is left alone. Not for a change to the open model.'}
LOOK = ('side', 'azimuth', 'elevation', 'fit', 'hide', 'only', 'highlight', 'section_axis', 'section_at_mm', 'marks')


def budget(context: int) -> int | None:
    """Characters the start list may cost for a model with this context (tokens); None: no short list, the model has room for every tool."""
    return None if context >= WHOLE_FROM else int(max(LEAST, context * SHARE) * CHARS_PER_TOKEN)


def id_of(name: str) -> str:
    """The tool id of a function name; ask_person has no family in its name."""
    return 'agent.ask_person' if name == 'ask_person' else name.replace('_', '.', 1)


def called(tool: str) -> str:
    return 'ask_person' if tool == 'agent.ask_person' else tool.replace('.', '_', 1)


def tool_of(row: dict) -> str:
    return id_of(row['function']['name'])


def size(rows) -> int:
    return len(json.dumps(list(rows)))


def tokens(rows) -> int:
    return int(size(rows) / CHARS_PER_TOKEN) if rows else 0


def brief(row: dict) -> dict:
    """A schema with its description shortened, for the start list; most are short enough as they are."""
    function = row['function']
    if function['name'] == 'draft_apply':
        from mtstudio.studio.studio_commands import COMMANDS
        text = ('Apply Studio editing commands to the draft: the ones the buttons run. Several changes at once: give steps, a list of {command, params}; they are kept only if every '
                'one of them builds. Params per command (? = optional): ' + '; '.join(f'{name} {{{COMMANDS[name][1]}}}' for name in FORMS if name in COMMANDS)
                + '. More commands (sketch.commit, component.*, explode.*, output.remove, parameter.rename): tools_open(kit="commands") gives their params.')
        return {**row, 'function': {**function, 'description': text}}
    if function['name'] == 'view_look':
        shape = function['parameters']
        return {**row, 'function': {**function, 'description': 'A picture of the model from a side or an angle, fitted to a body, with bodies hidden, shown alone or highlighted, or cut open. The '
                                    'reply says which bodies are in view and where. Changes nothing.',
                                    'parameters': {**shape, 'properties': {key: value for key, value in shape['properties'].items() if key in LOOK}}}}
    if function['name'] in KINDS:      # the rule every build starts with says when to use them (file_kind.RULE)
        return {**row, 'function': {**function, 'description': KINDS[function['name']]}}
    if function['name'] == 'calc_evaluate':
        return {**row, 'function': {**function, 'description': 'A calculator with units: use it for every sum. Named steps in order; a step may use the steps before it and the parameters of the '
                                    'draft. Has + - * / ^, sqrt, sin, cos, tan, asin, acos, atan2, min, max, hypot, pi, and circle_area, cylinder_volume, arc_length, chord, tangent_length.'}}
    return row


def more_commands() -> dict[str, str]:
    """The commands of draft_apply its short description leaves out, with their params: a line each, so a cut result still shows them all."""
    from mtstudio.harness.draft_tools import COMMON_COMMANDS
    from mtstudio.studio.studio_commands import COMMANDS
    return {name: '{' + COMMANDS[name][1] + '}' for name in COMMON_COMMANDS if name in COMMANDS and name not in FORMS}


def wanted(task: str, *, kind: str = 'part', create: bool = False, feature: bool = False, product: bool = False, drawing: bool = False, web: bool = False) -> tuple[list, set]:
    """(tools in the order they are worth their place, the ones that stay whatever the budget)."""
    task = str(task or '')
    together = kind == 'assembly' or bool(TOGETHER.search(task))
    must = (['draft.validate', 'view.drawing', 'spec.reread', 'part.sources', 'spec.read'] if drawing else []) + (list(WEB) if web else []) + (list(PRODUCT) if product else [])
    order = [*must, *CORE, *(KIND if create else ()), *(WRITE if kind == 'document' or WRITTEN.search(task) else ()), *(DOCUMENT if kind == 'document' or LOOKED_UP.search(task) else ()), *(FASTEN if together and FASTENED.search(task) else ()),
             *(SHAPE if create and not product and kind != 'document' else ()), *(ASSEMBLY if together else ()), *(FEATURE if (create or feature) and kind != 'document' else ()), *(() if create else CHANGE), *TAIL]
    if create:   # nothing to read back or set by name yet: no saved run of a new part used them before its shape was there
        order = [name for name in order if name not in LATER] + list(LATER)
    return list(dict.fromkeys(order)), set(must)


def choose(rows: list[dict], order: list, must: set, budget: int) -> tuple[list, dict]:
    """(the schemas that start, shortened; the ones set aside by tool id, whole)."""
    by_name = {tool_of(row): row for row in rows}
    kept, used = [], 0
    for name in order:
        row = by_name.get(name)
        if row is None:
            continue
        short = brief(row)
        cost = size([short])
        if name in must or used + cost <= budget:
            kept.append(short)
            used += cost
    names = {tool_of(row) for row in kept}
    return sorted(kept, key=lambda row: row['function']['name']), {name: row for name, row in by_name.items() if name not in names}


def groups(aside, tools: list, closed=()) -> dict[str, list[str]]:
    """The groups tools_open offers: the kits (tool_kits.py) without what the run already has, 'commands' (the whole of draft_apply) and 'more'."""
    from mtstudio.harness import tool_kits
    started = {name for name in tools if name not in aside}
    found = {name: [tool for tool in listed if tool not in started and tool not in closed] for name, listed in tool_kits.kits().items()}
    placed = {tool for listed in found.values() for tool in listed}
    rest = sorted(name for name in aside if name not in placed)
    return {**{name: listed for name, listed in found.items() if listed}, **({'more': rest} if rest else {}), 'commands': ['draft.apply']}


def open_schema(found: dict[str, list[str]]) -> dict:
    """tools_open: each group with the names of its tools. A name is enough to call a tool."""
    lines = '\n'.join(f'{name}: ' + (', '.join(called(tool) for tool in listed) if name != 'commands' else 'every command of draft_apply with its params')
                      for name, listed in found.items())
    return {'type': 'function', 'function': {'name': 'tools_open', 'description': (
        'You start with the tools this task most likely needs. There are more: open a group here, or call any tool named below by its name. Groups:\n' + lines),
        'parameters': {'type': 'object', 'properties': {'kit': {'type': 'string', 'enum': list(found), 'description': 'the group to open'}}, 'required': ['kit']}}}
