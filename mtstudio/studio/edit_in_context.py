"""Edit in context (audit AS-025, 2026-12-08): edit one component of an assembly with the others shown faded, and give its inputs from picks on them.

SolidWorks' Edit Part in the assembly makes the other parts transparent and records an external reference when a sketch or feature uses their
geometry. In MT an in-context reference is a binding of the component's input to another part's output (`cola.inside = glass.inside`): the part
follows the other when it changes, and the Browser tags it 'in context' (assembly_mates.py). The UI (ui/src/EditInContext.jsx) asks:

  context.inputs  {name}                   -> the component's geometric inputs (type, binding, which part it reads: its external references), the
                                              meshes it draws (kept solid in the 3D view; the rest are faded) and the other components
  context.pick    {name, input, mesh, point?, direction?}
                                           -> what a pick on another part can give that input: that part's outputs of the input's type (its
                                              placed solid first: a mate moves the part after its own outputs are made), and for a point
                                              input the picked point itself. The UI writes the chosen one with module.edit (one undo step);
                                              Break takes the binding out again (module.edit with null), for an input that has a default.
"""
from __future__ import annotations

from pathlib import Path

VALUE_TYPES = {'Length', 'Angle', 'Real', 'Integer', 'Boolean', 'String', 'Ratio', 'Mass', 'Area', 'Volume', 'Density', 'Force', 'Pressure', 'Time',
               'Speed', 'Temperature', 'Colour', 'Color', 'Material', 'PlaneSelection'}


def _base(type_name: str) -> str:
    text = str(type_name or '')
    return text[5:-1] if text.startswith('List<') and text.endswith('>') else text


def geometric(type_name: str) -> bool:
    """An input another part's geometry can give (a solid, point, plane, line, curve, profile ...), not a number, word or choice."""
    base = _base(type_name)
    return bool(base) and base not in VALUE_TYPES and not base.startswith('Method<')


def _modules(root: Path, source: str) -> dict:
    from mtstudio.studio.studio_commands import _with_outputs, list_modules
    return {row['name']: row for row in _with_outputs(root, list_modules(source)) if not row.get('suppressed')}


def _components(modules: dict, source: str) -> dict:
    from mtstudio.studio.assembly_mates import record
    found = record(list(modules.values()), source)
    return {row['name']: row for row in found['components']}


def _top(mesh: dict, modules: dict) -> list[tuple[str, str]]:
    """(module, output port) of this file for each step of the mesh's call chain."""
    steps = []
    for step in mesh.get('mt_call_chain') or []:
        parts = str(step.get('instance_path') or '').split('.')
        if len(parts) == 2 and parts[1] in modules:
            steps.append((parts[1], str(step.get('output_port') or '')))
    return steps


def _build(root: Path, payload: dict) -> list[dict]:
    from mtstudio.motion.assembly_study import _build as build
    return build(root, payload['source_path'], payload['source'])['meshes']


def _owner(steps, components) -> str | None:
    """The component a mesh shows: the last part it went through (a fill made from the inside of a cup is the fill's, not the cup's), or a standard
    part or group when no part file of the project made it."""
    named = [name for name, _ in steps if name in components]
    own = [name for name in named if not str(components[name].get('class') or '').startswith('Geometry.')]
    return own[-1] if own else named[0] if named else None


def context_inputs(root: Path, payload: dict) -> dict:
    from mtstudio.studio.assembly_mates import reads_from
    from mtstudio.studio.studio_commands import describe_module
    source, name = payload['source'], str((payload.get('params') or {}).get('name') or '')
    modules = _modules(root, source)
    if name not in modules:
        raise ValueError(f'No module named {name!r}')
    components = _components(modules, source)
    if name not in components:
        raise ValueError(f'{name} is not a component of this assembly: Edit in context edits a part')
    module = modules[name]
    described = describe_module(root, module['class'])
    bindings = module.get('bindings') or {}
    inputs = []
    for row in described['parameters']:
        if not geometric(row['type']):
            continue
        text = str(bindings.get(row['name']) or '').strip()
        source_module = reads_from(text)
        reads = source_module if source_module in components and source_module != name else None
        inputs.append({'name': row['name'], 'type': row['type'], 'binding': text, 'reads': reads, 'required': bool(row.get('required')) and not row.get('default'),
                       'default': row.get('default')})
    keep = []
    for mesh in _build(root, payload):
        if _owner(_top(mesh, modules), components) == name:
            keep.append(str(mesh['id']))
    return {'name': name, 'class': module['class'], 'state': components[name]['state'], 'inputs': inputs, 'keep': keep,
            'others': [other for other in components if other != name], 'references': [row for row in inputs if row['reads']]}


def _fits(output_type: str, input_type: str) -> str | None:
    """How an output is written into an input of this type: 'same', 'item' (a list input given one), or None (it does not fit)."""
    if output_type == input_type:
        return 'same'
    if input_type.startswith('List<') and _base(input_type) == output_type:
        return 'item'
    return None


def _placing(steps, modules, part):
    """(module, port) of the mate or placement that put the part where the view draws it, the one written last; None when nothing moves it."""
    from mtstudio.studio.assembly_mates import PLACEMENT, is_mate
    movers = [step for step in steps if step[0] != part and (is_mate(modules[step[0]]) or PLACEMENT.match(modules[step[0]].get('class') or ''))]
    if not movers:
        return None
    name, port = max(movers, key=lambda step: modules[step[0]].get('line') or 0)
    return name, 'solid' if port == 'solids' else port


def context_pick(root: Path, payload: dict) -> dict:
    from mtstudio.studio.studio_commands import _inline_pick, describe_module
    params = payload.get('params') or {}
    source, name, port = payload['source'], str(params.get('name') or ''), str(params.get('input') or '')
    modules = _modules(root, source)
    if name not in modules:
        raise ValueError(f'No module named {name!r}')
    wanted = next((row for row in describe_module(root, modules[name]['class'])['parameters'] if row['name'] == port), None)
    if wanted is None:
        raise ValueError(f'{name} has no input {port!r}')
    components = _components(modules, source)
    mesh = next((row for row in _build(root, payload) if str(row.get('id')) == str(params.get('mesh'))), None)
    if mesh is None:
        raise ValueError('Pick a part in the 3D view')
    steps = _top(mesh, modules)
    part = _owner(steps, components)
    if part is None:
        raise ValueError('That is not a part of this assembly: pick one of the other parts')
    if part == name:
        raise ValueError(f'That is {name} itself: pick one of the other parts (they are shown faded)')
    moved = components[part]['state'] in ('mated', 'placed')
    candidates = []

    def add(text, label, kind):
        if all(row['text'] != text for row in candidates):
            candidates.append({'text': text, 'label': label, 'kind': kind})
    shown = _placing(steps, modules, part)   # the solid the view draws for the part: where it stands in the assembly
    if shown is None and components[part].get('placed_by') == part:
        moved = False      # placed by its own bindings (placeDx ..., audit AS-014): its outputs are already where it stands
    if shown and _fits('Solid', wanted['type']):
        text = f'{shown[0]}.{shown[1]}'
        add(text if _fits('Solid', wanted['type']) == 'same' else f'[{text}]', f'{part} where it stands ({text})', 'placed')
    for output in modules[part].get('outputs') or []:
        fit = _fits(output['type'], wanted['type'])
        if not fit:
            continue
        text = f'{part}.{output["name"]}'
        note = ', as drawn before its mate moves it' if moved else ''
        add(text if fit == 'same' else f'[{text}]', f'{part}.{output["name"]} ({output["type"]}{note})', 'output')
    point = params.get('point')
    if _base(wanted['type']) == 'Point' and isinstance(point, (list, tuple)) and len(point) == 3:
        direction = params.get('direction') if isinstance(params.get('direction'), (list, tuple)) and len(params['direction']) == 3 else None
        text = _inline_pick(*point, *(direction or [])) if direction else _inline_pick(*point)
        add(text if _fits('Point', wanted['type']) == 'same' else f'[{text}]', f'this point on {part} (fixed: it does not follow {part})', 'point')
    if not candidates:
        raise ValueError(f'{part} gives nothing that fits {port} ({wanted["type"]})')
    return {'part': part, 'input': port, 'type': wanted['type'], 'candidates': candidates}


READ_COMMANDS = {
    'context.inputs': ('Edit in context: a component\'s geometric inputs and which other parts they read, and the meshes it draws', 'name', context_inputs),
    'context.pick': ('Edit in context: what a pick on another part can give one input of the component (its outputs of that type, or the picked point)',
                     'name; input; mesh: id; point?: [x, y, z] (m); direction?: [dx, dy, dz]', context_pick),
}
