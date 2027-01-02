"""Kits of tools: what an agent starts with, and what it opens when the job needs more (the user, 2026-12-22: "studio chat lacks some and doesnt
design as good as opencode and opencode calls all which might slow things, what is the best way forward, so all our tools are usefully used").

Each run starts with its route's list (design_agent: a new part, a change, a drawing), plus the kits its file needs: an assembly opens the
assembly kit, a document the document kit. Everything else is a kit it opens itself with tools_open, or by calling one of its tools by name.
So a small model gets a short list, a large one does not carry 129 tools (about 25,000 tokens) in every request, and no tool is out of reach.

Studio's own agent gets an opened kit as tools of its own. OpenCode reads its tool list once, so it calls an opened kit's tools through
tool_use(name, arguments) (opencode_agent.py).
"""
from __future__ import annotations

from mtstudio.harness import tools

# name: (what it is for, in a line the model reads, its tools; 'doc.' is every tool of that family). Only registered read or propose tools are used.
KITS: dict[str, tuple[str, list[str]]] = {
    'shapes': ('shape steps by sketch: sketch, extrude, cut, loft between sketches, a part cut from an outer form, pattern, mirror, join, offset '
               'planes, flex, which side of a plane, material',
               ['part.sketch', 'part.extrude', 'part.cut', 'part.probe', 'sketch.solve', 'part.loft', 'part.from_form', 'part.pattern', 'part.mirror',
                'part.join', 'part.offset_plane', 'draft.flex', 'plane.side', 'part.material']),
    'assembly': ('put parts together: components, mates, place, attach, repeat, group, explode, fasten with screws and bolts, work out a gear train',
                 ['part.component', 'part.mate', 'assembly.state', 'assembly.attach', 'assembly.place', 'assembly.repeat', 'assembly.explode',
                  'assembly.group', 'assembly.ungroup', 'assembly.fasten', 'part.material', 'calc.gear_train']),
    'view': ('look and point: move the view, pick a face or edge, light, select, what the person has selected, the window as they see it, '
             'compare with an outline',
             ['view.move', 'view.pick', 'view.light', 'view.select', 'view.from_window', 'view.person_selection', 'view.compare_outline']),
    'tries': ('try before keeping: try a value and see what it does, solve for a value, validate against the part spec, go back to the start, '
              'the evaluations of the project',
              ['draft.try_input', 'draft.try_parameter', 'calc.solve', 'draft.validate', 'draft.revert', 'eval.list']),
    'optimise': ('run a study: set up, check, start, follow and read the best designs and what matters most',
                 ['optimise.describe', 'optimise.setup', 'optimise.check', 'optimise.start', 'optimise.status', 'optimise.results', 'optimise.stop',
                  'optimise.sensitivity']),
    'files': ('other files: list, read, where used, export, import a STEP file, new file, save as, switch, take a part out, copy a design, '
              'search the project',
              ['file.list', 'file.reads', 'file.used_in', 'file.export', 'file.import_step', 'file.import_status', 'file.new', 'file.save_as',
               'file.switch', 'file.extract_part', 'file.copy_design', 'file.close', 'project.files', 'project.search', 'make.file']),
    'documents': ('documents and standards: find, read, look up, cite and bind a value, tables, compare, trace, write',
                  ['doc.', 'evidence.', 'table.read', 'table.threads']),
    'knowledge': ('the library and the app: where a class is used, the MT reference and grammar, check MT text, how a feature works in the '
                  'app and where it is in the ribbon, the knowledge graph',
                  ['mt.find_usage', 'mt.reference', 'mt.grammar', 'mt.check', 'part.sources', 'app.feature', 'app.how_to', 'app.where_in_ribbon', 'kg.']),
    'drawing': ('drawings: the features a drawing shows, try a change on the sheet, look at the drawing',
                ['drawing.features', 'drawing.try_edit', 'view.drawing']),
    'makers': ('write a skill or a plugin for the person to keep', ['skill.draft', 'plugin.draft']),
}
HELD = {'draft.open', 'draft.proposal', 'spec.reread', 'studio.submit', 'studio.task', 'studio.continue'}   # one file, already open; nothing to hand in; the drawing loop adds its own
OPEN = 'tools_open'
CALL = 'tool_use'
WIDE = ('read', 'propose')


def _usable(name: str) -> bool:
    tool = tools.REGISTRY.get(name)
    return tool is not None and tool.access in WIDE


def _expand(listed: list[str]) -> list[str]:
    return [tool for entry in listed for tool in (sorted(name for name in tools.REGISTRY if name.startswith(entry)) if entry.endswith('.') else [entry])]


def kits() -> dict[str, list[str]]:
    """Every kit by name with its usable tools; the registered tools in no kit and no route are the kit 'more', so none is out of reach."""
    found = {name: [tool for tool in dict.fromkeys(_expand(listed)) if _usable(tool)] for name, (_, listed) in KITS.items()}
    placed = {tool for listed in found.values() for tool in listed}
    from mtstudio.harness import design_agent
    started = set(design_agent.TOOLS) | set(design_agent.CREATE_TOOLS) | set(design_agent.SAFE_TOOLS)
    rest = sorted(name for name in tools.REGISTRY if _usable(name) and name not in placed and name not in started and name not in HELD)
    return {**{name: listed for name, listed in found.items() if listed}, **({'more': rest} if rest else {})}


def kit_of(tool: str) -> str:
    """The first kit a tool is in, '' when it is in none."""
    return next((name for name, listed in kits().items() if tool in listed), '')


def for_file(draft) -> list[str]:
    """The kits a file opens by itself: an assembly its assembly kit, a document its documents."""
    if draft is None or getattr(draft, 'kind', 'model') == 'drawing':
        return []
    from mtstudio.harness.file_kind import kind_of
    kind = kind_of(draft)
    return ['assembly'] if kind == 'assembly' else ['documents'] if kind == 'document' else []


def schema(through: str = '') -> dict:
    """tools_open as the model sees it: every kit in a line with its tools. `through`: the tool the opened ones are called with, '' when they are
    offered as tools of their own."""
    lines = []
    for name, listed in kits().items():
        purpose = KITS[name][0] if name in KITS else 'the other tools'
        lines.append(f'{name}: {purpose} ({", ".join(tool.replace(".", "_", 1) for tool in listed)})')
    how = (f' Its tools are then called with {through}(name, arguments).' if through else ' Its tools are then yours.')
    return {'type': 'function', 'function': {'name': OPEN, 'description': (
        'Open a kit of more tools when the job needs one you do not have.' + how + ' Calling a tool of a kit by its name opens the kit too. Kits:\n'
        + '\n'.join(lines)),
        'parameters': {'type': 'object', 'properties': {'kit': {'type': 'string', 'enum': list(kits()), 'description': 'the kit to open'}}, 'required': ['kit']}}}


def use_schema() -> dict:
    """tool_use: a tool of an opened kit, for a model that reads its tool list once (OpenCode)."""
    return {'type': 'function', 'function': {'name': CALL, 'description': (
        'Call a tool of a kit opened with tools_open (or any tool its answer named): name as tools_open gave it, arguments as its parameters say.'),
        'parameters': {'type': 'object', 'properties': {'name': {'type': 'string', 'description': 'the tool, for example assembly_fasten'},
                                                        'arguments': {'type': 'object', 'description': 'its arguments'}},
                       'required': ['name']}}}
