"""One-step tools for building a part: a sketch on a plane, an extrude, a cut, a join, an offset plane.

Each is a short, fixed sequence of the same Studio commands `draft.insert` runs (so a person reviews the same edit script, and the
compiler checks every step), packaged so a model makes one call where it used to chain three and name every wire itself. They exist
because of the create benchmark: llama3.1:8b passed 0 of 20 Level 1 parts, failing on how to call the tools (wrong argument names,
missing planes and points, inputs set on modules it never made), not on the geometry. What a tool can work out, the model is not asked:

  * a standard plane (XY, XZ, YZ) is found in the draft or added, once;
  * an extrude, cut or join takes its profile and plane from the sketch, and its body from the last body made, unless told otherwise;
  * a sketch is solved straight after it is added, and the answer says whether it closes and what is left free.

All are `propose` tools on the open draft, like the draft tools; nothing is saved.
"""
from __future__ import annotations

import re

from mtstudio.harness import draft_tools, model_lints  # noqa: F401  (draft tools and sketch.solve register themselves)
from mtstudio.harness.draft_tools import _draft, _insert
from mtstudio.harness.tools import Param, Tool, ToolError, register, result, source

STANDARD = {'XY': 'plane_xy', 'XZ': 'plane_xz', 'YZ': 'plane_yz'}
WAYS = ('normal', 'reverse', 'both')
SOLID_MAKERS = ('ExtrudeClosedProfile', 'ExtrudeSymmetric', 'ExtrudeCut', 'ExtrudeCutThroughAll', 'BooleanUnion', 'Box', 'Cylinder', 'Revolve')


def _modules(context) -> list[dict]:
    return [row for row in _draft(context).modules if row.get('class')]


def _module(context, name: str) -> dict | None:
    return next((row for row in _modules(context) if row['name'] == name), None)


def _free(context, name):
    """The name asked for, or the next free one (base_sketch_2) when the draft has it already: a fix round reuses names, and a refusal
    cost the create bench's 1.1 its whole fix (2026-12-07). The tool's answer names what was made."""
    if not name or _module(context, name) is None:
        return name
    count = 2
    while _module(context, f'{name}_{count}') is not None:
        count += 1
    return f'{name}_{count}'


def _added(context, before: set) -> str:
    """The module the last insert made: the one name that was not there before."""
    new = [row['name'] for row in _modules(context) if row['name'] not in before]
    return new[-1] if new else ''


def _short(row: dict) -> str:
    return str(row.get('class', '')).rsplit('.', 1)[-1]


def _plane_ref(context, plane: str) -> str:
    """An MT reference to a plane: XY/XZ/YZ (found or added as a StandardPlane), a plane module's name, or a reference as written."""
    text = str(plane or '').strip()
    key = re.sub(r'(?i)^(origin\.|plane[ _]?)', '', text).upper()
    if key in STANDARD:
        source_text = _draft(context).source
        for row in _modules(context):   # an existing standard plane of that orientation
            if _short(row) == 'StandardPlane' and re.search(rf'\b{re.escape(row["name"])}\.orientation\s*=\s*"{key}"', source_text):
                return row['name'] + '.plane'
        before = {row['name'] for row in _modules(context)}
        name = STANDARD[key] if not _module(context, STANDARD[key]) else ''
        _insert(context, 'Geometry.Planes.StandardPlane', {'orientation': f'"{key}"'}, name, None)
        return _added(context, before) + '.plane'
    row = _module(context, text)
    if row is not None:   # a module named as the plane: its plane output
        return text + '.plane'
    if '.' in text:
        return text
    planes = ', '.join(row['name'] for row in _modules(context) if 'Plane' in _short(row) or _short(row) == 'Sketch')
    raise ToolError(f'There is no plane {plane!r}.', hint=f'Use XY, XZ or YZ, or a plane module of the draft: {planes or "none yet"}. Make an offset plane with part_offset_plane.')


def _sketch(context, name: str) -> dict:
    row = _module(context, name)
    if row is None or _short(row) != 'Sketch':
        sketches = ', '.join(row['name'] for row in _modules(context) if _short(row) == 'Sketch') or 'none yet'
        raise ToolError(f'There is no sketch called {name!r}.', hint=f'Sketches: {sketches}. Make one with part_sketch.')
    return row


def _last_body(context, skip: str = '') -> str:
    bodies = [row['name'] for row in _modules(context) if _short(row) in SOLID_MAKERS and row['name'] != skip]
    if not bodies:
        raise ToolError('The draft has no body yet.', hint='Make one first with part_extrude.')
    return bodies[-1]


def _report(context, made: str, extra: dict | None = None) -> dict:
    draft = _draft(context)
    data = {'made': made, 'modules': [row['name'] + ': ' + _short(row) for row in _modules(context)], **(extra or {})}
    return result(data, [source('model', draft.source_path)])


def _solve_note(context, sketch: str) -> dict:
    """The sketch's own check, straight after it is added: does it solve, does it close, what is left free."""
    try:
        data = model_lints._sketch_tool(context, sketch=sketch, source_path=_draft(context).source_path)['data']
    except ToolError as error:
        return {'solved': False, 'message': str(error)}
    keep = {key: data.get(key) for key in ('solved', 'closed', 'dof', 'message') if key in data}
    if not keep.get('message'):
        keep.pop('message', None)
    if keep.pop('dof', 0):      # not a list of "loose" points: they stand where their coordinates put them, and the list read as a fault (bug 20261213-ad63fbf0)
        keep['placed'] = 'by coordinates: every point is drawn where its statement puts it. Add rules or dimensions only if a size must follow another (sketch_solve lists what is free).'
    if data.get('closed') is False:
        keep['advice'] = 'The outline does not close, so it cannot be extruded: check that each line starts where the last one ended.'
    return keep


# Which way a sketch's u and v run in the part, and which way the kernel extrudes from it (measured: tests/test_harness_part_tools.py).
# XZ extrudes towards -y (u x v); class_schema.STANDARD_NORMALS says +y but uses only the axis, not the sign.
# qwen3.8 took XY's normal for +y and blamed the extrude for a block drawn on the wrong side of y (create bench 1.1, 2026-12-08).
PLANE_AXES = {'XY': 'sketch u runs along +x and v along +y; the normal is +z (extrude way normal goes +z, reverse goes -z)',
              'XZ': 'sketch u runs along +x and v along +z; the normal is -y (extrude way normal goes -y, reverse goes +y)',
              'YZ': 'sketch u runs along +y and v along +z; the normal is +x (extrude way normal goes +x, reverse goes -x)'}


def _orientation(context, ref: str, depth: int = 0) -> str | None:
    """XY, XZ or YZ for a plane reference that is a standard plane or an offset of one; None otherwise."""
    name = ref.split('.', 1)[0]
    row = _module(context, name)
    if row is None or depth > 8:
        return None
    text = _draft(context).source
    if _short(row) == 'StandardPlane':
        found = re.search(rf'\b{re.escape(name)}\.orientation\s*=\s*"(XY|XZ|YZ)"', text)
        return found.group(1) if found else 'XY'
    if _short(row) == 'OffsetPlane':
        found = re.search(rf'\b{re.escape(name)}\.plane\s*=\s*([A-Za-z_]\w*)\.plane\b', text)
        return _orientation(context, found.group(1), depth + 1) if found else None
    return None


def _axes(context, ref: str) -> dict:
    orientation = _orientation(context, ref)
    return {'axes': f'{orientation} plane: {PLANE_AXES[orientation]}'} if orientation else {}


def _spans(context) -> dict:
    """Where the part is now, in millimetres, so a body on the wrong side shows at once (the box of every model output)."""
    from mtstudio.harness import part_grade
    try:
        box = [value * 1000 for value in part_grade._box(_draft_solids(context))]
    except Exception:   # noqa: BLE001  (no solid yet, or a build error the answer reports elsewhere)
        return {}
    spans = {'part_spans_mm': ', '.join(f'{axis} {box[i]:g} to {box[i + 3]:g}' for i, axis in enumerate('xyz'))}
    if max(box[i + 3] - box[i] for i in range(3)) > 2000:   # practice 3.4 (2026-12-10): "point p2 4 0" drew 4 m, the part came out 563750 times too big
        spans['units_note'] = ('The part is over 2 m across. Bare numbers in sketch statements are metres: write 4mm, not 4. '
                               'If millimetres were meant, redo the sketch with units on every size.')
    return spans


def _part_sketch(context, plane, entities, dimensions, name, sizes=None):
    if isinstance(entities, str):   # one statement per line, as a model often writes them
        entities = [line.strip().rstrip(',') for line in entities.splitlines() if line.strip()]
    if not isinstance(entities, list) or not entities:
        raise ToolError('part_sketch needs entities: a list of sketch statements.', hint='Example: ["point c 0 0", "rectangle r centre c 100mm 60mm", "circle hole c 10mm"]. See the part-modelling skill for the statements.')
    from mtstudio.kernel import sketch_grammar
    from mtstudio.kernel.sketch import _split
    bare = [(str(item), found) for item in entities for found in [sketch_grammar.bare_lengths(_split(str(item)))] if found]
    if bare:   # practice 3.4 and 3.7 (2026-12-10): "point p2 4 0" meant 4 mm and drew 4 m; a length here always carries its unit
        said = '; '.join(f'"{text}" ({", ".join(values)})' for text, values in bare[:4])
        raise ToolError(f'Sizes without a unit: {said}. A bare number in a sketch is metres, so 4 is 4 m.',
                        hint='Write the unit on every size: point p2 4mm 0, circle h c 5mm, dim dx a b 20mm (1.2m if metres are meant). Nothing was added.')
    ref = _plane_ref(context, plane)
    bindings = {'plane': ref, 'entities': [str(item) for item in entities]}
    if dimensions:
        bindings['dimensions'] = dimensions if isinstance(dimensions, list) else [dimensions]
    if sizes:
        rows = [f'{key} = {value}' for key, value in sizes.items()] if isinstance(sizes, dict) else [str(row).strip() for row in (sizes if isinstance(sizes, list) else [sizes])]
        wrong = next((row for row in rows if not re.match(r'[A-Za-z_]\w*\s*=(?!=)\s*\S', row)), None)
        if wrong:
            raise ToolError(f'Each size is a name and a value, such as "width = 80 mm"; this one is {wrong!r}.', hint='Use dimensions for values without a name.')
        bindings['sizes'] = f'[{", ".join(rows)}]'
    before = {row['name'] for row in _modules(context)}
    _insert(context, 'Geometry.Sketches.Sketch', bindings, _free(context, name), None)
    made = _added(context, before)
    return _report(context, made, {'plane': ref, **_axes(context, ref), 'sketch': _solve_note(context, made)})


def _part_extrude(context, sketch, distance, way, name, onto=None):
    _sketch(context, sketch)
    way = (way or 'normal').lower()
    if way not in WAYS:
        raise ToolError(f'way is one of {", ".join(WAYS)}.', hint='normal: along the plane normal; reverse: the other way; both: half each way (the distance is the total).')
    before = {row['name'] for row in _modules(context)}
    bindings = {'profile': f'{sketch}.profile', 'plane': f'{sketch}.plane', 'distance': distance}
    if way == 'both':
        _insert(context, 'Geometry.Solids.ExtrudeSymmetric', bindings, _free(context, name), None)
    else:
        if way == 'reverse':
            bindings['flip'] = 'true'
        _insert(context, 'Geometry.Solids.ExtrudeClosedProfile', bindings, _free(context, name), None)
    made = _added(context, before)
    if onto:   # a boss onto a body in one step (SOLIDWORKS Extrude Boss, merged): the extrude joined to the part, a feature part_pattern repeats
        body = str(onto).strip().removesuffix('.solid')
        if _module(context, body) is None:
            raise ToolError(f'There is no body {body!r} to extrude onto.', hint='Bodies: ' + ', '.join(row['name'] for row in _modules(context) if _short(row) in SOLID_MAKERS) + '.')
        body = _finished_from(context, body) or body
        before = {row['name'] for row in _modules(context)}
        _insert(context, 'Geometry.Boolean.BooleanUnion', {'target': f'{body}.solid', 'tool': f'{made}.solid'}, _free(context, f'{made}_join'), None)
        joined = _added(context, before)
        return _report(context, joined, {'extruded': made, 'joined_onto': body, 'note': f'{joined} is the boss: part_pattern or part_mirror it by that name.',
                                         **_went(context, made), **_spans(context)})
    return _report(context, made, {**_went(context, made), **_spans(context)})


def _went(context, made: str) -> dict:
    """Where the new body is and which way it grew, in millimetres (practice 3.6 rerun, 2026-12-10: the boss went the wrong way, the
    part came out twice the volume, and the agent said it could not tell which way the extrude goes). Empty when it was not built."""
    try:
        draft = _draft(context)
        cached = context.state.get('evaluation')
        if not cached or cached[0] != draft.revision:
            cached = context.state['evaluation'] = (draft.revision, draft.context())
        meshes, _ = cached[1].built()
    except Exception:   # noqa: BLE001  (the build error is reported elsewhere)
        return {}
    row = next((m for m in meshes or [] if isinstance(m, dict) and m.get('label') == made and m.get('bounds')), None)
    if row is None:
        return {}
    box = [value * 1000 for value in row['bounds']]
    went = {'body_mm': ', '.join(f'{axis} {box[i]:.6g} to {box[i + 3]:.6g}' for i, axis in enumerate('xyz'))}
    vector = ((row.get('build') or {}).get('vector') or [])
    if len(vector) == 3 and any(abs(v) > 1e-12 for v in vector):
        axis = max(range(3), key=lambda i: abs(vector[i]))
        went['grew'] = f"towards {'+' if vector[axis] > 0 else '-'}{'xyz'[axis]} (way reverse grows the other way)"
    return went


def _finished_from(context, body: str) -> str:
    """The model output made from `body`: the body itself when it is shown, else the first shown module reached by following what reads it.
    A cut the part tools add goes at the end of the model, so a cut of a body that a later feature already read never reaches the part
    (create bench 1.4, 2026-12-07: the socket was cut from the union `part`, the output was the holes cut `partHoled` made from it, and the
    part did not change). '' when no output is made from it."""
    from mtstudio.studio.studio_commands import _exposed_names, _references, _rows
    source = _draft(context).source
    shown, rows = _exposed_names(source), _rows(source)
    seen, queue = {body}, [body]
    while queue:
        name = queue.pop(0)
        if name in shown:
            return name
        for reader in _references(source, name, rows):
            if reader in rows and reader not in seen:
                seen.add(reader)
                queue.append(reader)
    return ''


def _part_cut(context, sketch, depth, body, way, name):
    _sketch(context, sketch)
    body = body or _last_body(context)
    if _module(context, body) is None:
        raise ToolError(f'There is no body {body!r}.', hint='Bodies: ' + ', '.join(row['name'] for row in _modules(context) if _short(row) in SOLID_MAKERS) + '.')
    asked, finished = body, _finished_from(context, body)
    if finished and finished != body:   # cut what the part is now, not a step it was made from
        body = finished
    before = {row['name'] for row in _modules(context)}
    bindings = {'solid': f'{body}.solid', 'profile': f'{sketch}.profile', 'plane': f'{sketch}.plane'}
    if not depth or str(depth).strip().lower() in ('through', 'through all', 'all'):
        _insert(context, 'Geometry.Operations.ExtrudeCutThroughAll', bindings, _free(context, name), None)
    else:
        bindings['distance'] = depth
        if (way or 'normal').lower() == 'reverse':
            bindings['flip'] = 'true'
        elif (way or '').lower() == 'both':
            bindings['direction'] = 'both ways'
        _insert(context, 'Geometry.Operations.ExtrudeCut', bindings, _free(context, name), None)
    extra = {'cut_from': body}
    if body != asked:
        extra['note'] = (f'{asked} is not the finished part: {body} is made from it, so the cut went into {body}. '
                         f'A cut of {asked} itself would come after {body} and never reach the part.')
    return _report(context, _added(context, before), {**extra, **_spans(context)})


def _part_join(context, bodies, name):
    if isinstance(bodies, str):
        bodies = [part.strip() for part in re.split(r'[,\s]+', bodies) if part.strip()]
    bodies = [str(item).removesuffix('.solid') for item in (bodies or [])]
    if len(bodies) < 2:
        raise ToolError('part_join needs at least two bodies.', hint='List them in order, the main body first: ["base", "boss"].')
    missing = [item for item in bodies if _module(context, item) is None]
    if missing:
        raise ToolError(f'There is no body {missing[0]!r}.', hint='Bodies: ' + ', '.join(row['name'] for row in _modules(context) if _short(row) in SOLID_MAKERS) + '.')
    before = {row['name'] for row in _modules(context)}
    bindings = {'target': f'{bodies[0]}.solid', 'tool': f'{bodies[1]}.solid'}
    if len(bodies) > 2:
        bindings['tools'] = [f'{item}.solid' for item in bodies[2:]]
    try:
        _insert(context, 'Geometry.Boolean.BooleanUnion', bindings, _free(context, name), None)
    except ToolError as error:
        if re.search(r'do not (?:all )?touch', str(error)):      # separate by design (bricks with a fit gap, a lintel): a component, not a union
            raise ToolError(str(error), hint='If the gap is a mistake, move or lengthen a body so they touch. If they are separate pieces on purpose (a fit gap, '
                                             'bricks, boards), keep them separate and group them as one part: part_component(bodies=[...], name="wall").') from error
        raise
    return _report(context, _added(context, before), {'joined': bodies, **_spans(context)})


def _part_offset_plane(context, plane, distance, name):
    ref = _plane_ref(context, plane)
    before = {row['name'] for row in _modules(context)}
    _insert(context, 'Geometry.Planes.OffsetPlane', {'plane': ref, 'distance': distance}, _free(context, name), None)
    return _report(context, _added(context, before), {'from': ref})


FEATURES = ('ExtrudeCut', 'ExtrudeCutThroughAll', 'BooleanUnion', 'HoleAtPoints', 'LinearFeaturePattern', 'CircularFeaturePattern', 'MirrorFeature',
            'Fillet', 'Chamfer', 'Hole', 'HoleSeries')
AXES = {'X': (1, 0, 0), 'Y': (0, 1, 0), 'Z': (0, 0, 1)}


def _solid_ports(context, name: str) -> list[str]:
    """The references to every solid a module gives: [`base.solid`], or [`row.solids[0]`, `row.solids[1]` ...] for a list."""
    row = _module(context, str(name).strip())
    if row is None:
        raise ToolError(f'There is no body {name!r}.', hint='Bodies: ' + ', '.join(_bodies(context)) + '.')
    outputs = {str(item.get('name')): str(item.get('type', '')) for item in _class(context, row).outputs}
    one = next((port for port, kind in outputs.items() if kind == 'Solid'), '')
    if one:
        return [f'{row["name"]}.{one}']
    many = next((port for port, kind in outputs.items() if kind.replace(' ', '') == 'List<Solid>'), '')
    if not many:
        raise ToolError(f'{row["name"]} ({_short(row)}) makes no solid.', hint='Bodies: ' + ', '.join(_bodies(context)) + '.')
    return [f'{row["name"]}.{many}[{index}]' for index in range(_count(context, row['name'], many))]


def _solid_list(context, bodies: list[str]):
    """The solids of some bodies as a List<Solid> input: one list taken whole (it follows its count), else every solid by name."""
    ports = [port for body in bodies for port in _solid_ports(context, body)]
    return ports[0].split('[')[0] if len(bodies) == 1 and '[' in ports[0] else ports


def _shown(context, name: str) -> str:
    """The module drawn as a result of the model, when making it did not already take a result's place."""
    from mtstudio.studio.studio_commands import _exposed_names
    if name and name not in _exposed_names(_draft(context).source):
        draft_tools._apply(context, 'module.edit', {'name': name, 'expose': True})
    return name


def _class(context, row: dict):
    item, _ = context.get('library').resolve(row['class'])
    if item is None:
        raise ToolError(f'The class of {row["name"]} ({row["class"]}) is not in the library.')
    return item


def _bodies(context) -> list[str]:
    """The modules that give a solid, in the order they were made."""
    out = []
    for row in _modules(context):
        item, _ = context.get('library').resolve(row['class'])
        if item is not None and any(str(port.get('type', '')).replace(' ', '') in ('Solid', 'List<Solid>') for port in item.outputs):
            out.append(row['name'])
    return out


def _count(context, module: str, port: str) -> int:
    """How many solids a list output holds, from the build of the draft."""
    built = _draft(context).context()
    built.built()
    for entry in built.program_trace or []:
        if str(entry.get('instance_path', '')).split('.')[1:] == [module]:
            value = (entry.get('outputs') or {}).get(port)
            if isinstance(value, list) and value:
                return len(value)
    raise ToolError(f'{module} has not built, so its solids cannot be counted.', hint='draft_measure(evaluator="model.builds") says why.')


def _part_component(context, bodies, name, colour, material, grounded, on):
    if isinstance(bodies, str):
        bodies = [part.strip() for part in re.split(r'[,\s]+', bodies) if part.strip()]
    bodies = [re.sub(r'\.\w+(\[\d+\])?$', '', str(item)) for item in (bodies or [])]
    if not bodies:
        raise ToolError('part_component needs the bodies it groups.', hint='part_component(bodies=["layer1", "layer2"], name="front wall", colour="#d23c32")')
    solids = _solid_list(context, bodies)
    title = str(name or bodies[0]).strip()
    module = re.sub(r'\W+', '_', title).strip('_') or 'component'
    if module[0].isdigit():
        module = 'part_' + module
    if module in bodies:
        module += '_part'
    before = {row['name'] for row in _modules(context)}
    bindings = {'solids': solids, 'name': title}
    for key, value in (('colour', colour), ('material', material)):
        if str(value or '').strip():
            bindings[key] = str(value).strip()
    if grounded:
        bindings['grounded'] = 'true'
    _insert(context, 'Geometry.Assembly.Component', bindings, _free(context, module), None)
    made = _shown(context, _added(context, before))
    extra = {'holds': bodies, 'solids': sum(len(_solid_ports(context, body)) for body in bodies)}
    if str(on or '').strip():
        extra['mate'] = _hold(context, made, str(on).strip())
    elif not grounded:
        extra['next'] = f'{made} is not held yet: assembly_attach(part="{made}.bottom", to="the part it sits on.top") puts it on a face and holds it, part_mate(part="{made}", to="that part") holds it where it is drawn, or grounded=true for the base part.'
    return _report(context, made, extra)


def _hold(context, part: str, to: str) -> str:
    """A rigid mate that keeps `part` where it is drawn and makes it follow `to`: -> the mate's module."""
    solids, parent = _solid_ports(context, part), _solid_ports(context, to)[0]
    if part == to:
        raise ToolError('A part is held by another part, not by itself.')
    before = {row['name'] for row in _modules(context)}
    if len(solids) == 1 and '[' not in solids[0]:
        _insert(context, 'Geometry.Joints.AsBuiltJoint', {'solid': solids[0], 'parent': parent, 'kind': 'rigid'}, _free(context, f'{part}_on_{to}'), None)
    else:      # every solid of a component by one frame, from and to the same place: nothing moves
        origin = _plane_origin(context)
        before = {row['name'] for row in _modules(context)}
        _insert(context, 'Geometry.Assembly.MateSolids', {'solids': _solid_list(context, [part]), 'parent': parent, 'fromPoint': origin, 'toPoint': origin, 'toFrame': 'parent'}, _free(context, f'{part}_on_{to}'), None)
    return _shown(context, _added(context, before))


def _plane_origin(context) -> str:
    """A point at the origin: one the draft has, else a new one."""
    from mtstudio.harness.draft_tools import _origin_point
    found = _origin_point(_draft(context))
    if found:
        return found
    before = {row['name'] for row in _modules(context)}
    _insert(context, 'Geometry.Points.PointXYZ', {'x': '0 m', 'y': '0 m', 'z': '0 m'}, _free(context, 'origin_point'), None)
    return _added(context, before) + '.point'


def _part_mate(context, part, to):
    for name in (part, to):
        if _module(context, str(name or '').strip()) is None:
            raise ToolError(f'There is no part {name!r}.', hint='Parts: ' + ', '.join(_bodies(context)) + '.')
    made = _hold(context, str(part).strip(), str(to).strip())
    return _report(context, made, {'part': part, 'held_by': to, 'note': f'{part} stays where it is drawn and follows {to}. To move it onto a face instead, use '
                                                                        'draft_apply(command="module.mate", params={"line": "fix lid.bottom on box.top;"}); hinge and slide are for a part that moves.'})


def _is_body(context, row: dict) -> bool:
    """Whether a module makes a body of its own (an extrude, a revolve, a box) and does not change one: it is repeated as a whole."""
    item = _class(context, row)
    return not any(str(port.get('type', '')).replace(' ', '') in ('Solid', 'List<Solid>') and port.get('required') for port in item.inputs)


def _feature(context, feature: str) -> str:
    """The feature module to repeat: a cut, a boss (the join that added it), a hole, a fillet or an earlier pattern or mirror, made last.
    A feature that a later step already builds on is refused: its copies would take the place of its result and drop that later step."""
    feature = str(feature or '').strip().removesuffix('.solid')
    row = _module(context, feature)
    if row is None:
        made = ', '.join(row['name'] + ' (' + _short(row) + ')' for row in _modules(context) if _short(row) in FEATURES) or 'none yet'
        raise ToolError(f'There is no feature {feature!r}.', hint=f'Features: {made}. Make one first: part_cut for a hole or pocket, part_extrude then part_join for a boss.')
    finished = _finished_from(context, feature)
    if finished and finished != feature and not _is_body(context, row):      # a whole body is copied beside what was made of it
        raise ToolError(f'{feature} is not the last step: {finished} is built on it, so its copies would drop {finished}.',
                        hint=f'Repeat a feature straight after making it. Undo back to {feature} with draft_undo, or repeat {finished} instead if it is the same kind of feature.')
    return feature


def _direction(text, what='direction') -> tuple:
    """x, -y, z, or three numbers ("1, 0, 0") as a direction."""
    word = str(text or 'x').strip().upper().replace(' ', '')
    sign = -1 if word.startswith('-') else 1
    if word.lstrip('+-') in AXES:
        return tuple(sign * c for c in AXES[word.lstrip('+-')])
    numbers = re.findall(r'-?\d+(?:\.\d+)?', word)
    if len(numbers) == 3 and any(float(n) for n in numbers):
        return tuple(float(n) for n in numbers)
    raise ToolError(f'{what} is x, y or z (with - for the other way) or three numbers, not {text!r}.', hint='direction="x", or direction="1, 1, 0".')


def _body_steps(body: str, count: int, spacing, way: tuple, count2: int, spacing2, way2: tuple) -> dict:
    """The inputs that repeat a whole body: a step (dx, dy, dz) along the direction, and a second one for a grid."""
    def step(distance, direction, tail=''):
        length = sum(c * c for c in direction) ** 0.5
        return {f'd{axis}{tail}': f'({distance}) * {c / length:.9g}' if c else '0 mm' for axis, c in zip('xyz', direction)}
    if count2 > 1:
        return {'solid': f'{body}.solid', 'countA': count, 'countB': count2, **step(spacing, way, 'A'), **step(spacing2, way2, 'B')}
    return {'solid': f'{body}.solid', 'count': count, **step(spacing, way)}


def _part_pattern(context, feature, kind, count, spacing, direction, axis, angle, count2, spacing2, direction2, name):
    feature = _feature(context, feature)
    kind = str(kind or 'linear').strip().lower()
    try:
        count = int(count)
    except (TypeError, ValueError):
        raise ToolError(f'count is a whole number (every copy, the feature itself included), not {count!r}.', hint='count=6 for six holes round a bolt circle.') from None
    before = {row['name'] for row in _modules(context)}
    whole = _is_body(context, _module(context, feature))      # a body of its own: copies of it, side by side (LEGO house, 2026-12-13: "sketch_extrude is not a feature")
    note = ({'note': 'The copies are separate bodies. Copies that should be one body with each other: part_extrude with onto (a boss), then pattern that join. '
                     'Separate on purpose: part_component groups them as one part.'} if whole else {})
    if kind in ('circular', 'circle', 'polar', 'ring'):
        ref = str(axis or 'Z').strip()
        line = f'Origin.{ref.upper()}' if ref.upper() in AXES else ref
        bindings = {'feature': f'{feature}.solid', 'axis': line, 'count': count}
        if angle:
            bindings['angle'] = angle
        if whole:
            bindings = {('solid' if key == 'feature' else key): value for key, value in bindings.items()}
        _insert(context, 'Geometry.Operations.CircularPattern' if whole else 'Geometry.Operations.CircularFeaturePattern', bindings, _free(context, name), None)
    elif kind in ('linear', 'line', 'row', 'grid', 'rectangular'):
        if not spacing:
            raise ToolError('A linear pattern needs spacing: the distance between neighbouring copies, with a unit.', hint='part_pattern(feature="slot", kind="linear", count=5, spacing="12 mm", direction="x")')
        nx, ny, nz = _direction(direction)
        bindings = {'feature': f'{feature}.solid', 'nx': nx, 'ny': ny, 'nz': nz, 'spacing': spacing, 'count': count}
        if count2 and int(count2) > 1:
            nx2, ny2, nz2 = _direction(direction2 or 'y', 'direction2')
            bindings.update({'count2': int(count2), 'spacing2': spacing2 or spacing, 'nx2': nx2, 'ny2': ny2, 'nz2': nz2})
        if whole:
            bindings = _body_steps(feature, count, spacing, (nx, ny, nz), int(count2 or 1), spacing2 or spacing, _direction(direction2 or 'y', 'direction2'))
        _insert(context, 'Geometry.Operations.' + (('RectangularPattern' if 'countA' in bindings else 'LinearPattern') if whole else 'LinearFeaturePattern'), bindings, _free(context, name), None)
    else:
        raise ToolError(f'kind is linear or circular, not {kind!r}.', hint='circular: copies round an axis (a bolt circle); linear: a row (count2 for a grid).')
    return _report(context, _shown(context, _added(context, before)), {'repeated': feature, **note, **_spans(context)})


def _part_mirror(context, feature, plane, name):
    feature = _feature(context, feature)
    ref = _plane_ref(context, plane or 'YZ')
    before = {row['name'] for row in _modules(context)}
    _insert(context, 'Geometry.Operations.MirrorFeature', {'feature': f'{feature}.solid', 'plane': ref}, _free(context, name), None)
    return _report(context, _added(context, before), {'mirrored': feature, 'across': ref, **_spans(context)})


def _draft_solids(context) -> list:
    """The solids of the draft as built now (one build per draft revision, shared with draft_measure)."""
    from mtstudio.harness import part_grade
    draft = _draft(context)
    cached = context.state.get('evaluation')
    if not cached or cached[0] != draft.revision:
        cached = context.state['evaluation'] = (draft.revision, draft.context())
    meshes, _ = cached[1].built()
    if not meshes:
        raise ToolError('The draft has no solid to probe yet.', hint='Make a body first with part_extrude.')
    from mtstudio.kernel.geometry_export import _shapes
    return part_grade._solids([shape for _, shape in _shapes(meshes)[0]])


def _point_mm(text) -> tuple[float, float, float]:
    values = text if isinstance(text, (list, tuple)) else re.findall(r'-?\d+(?:\.\d+)?', str(text))
    if len(values) != 3:
        raise ToolError(f'A point is three numbers in mm: x, y, z (got {text!r}).', hint='points=["44, -14, 16", "10, -24, 50"]')
    return tuple(float(v) for v in values)


def probe_points(solids: list, points: list) -> list[dict]:
    """Each point (mm): inside the material, empty, or on a face."""
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.gp import gp_Pnt
    from OCP.TopAbs import TopAbs_IN, TopAbs_ON
    out = []
    for item in points:
        x, y, z = _point_mm(item)
        state = 'empty'
        for solid in solids:
            found = BRepClass3d_SolidClassifier(solid, gp_Pnt(x / 1000, y / 1000, z / 1000), 1e-7).State()
            if found == TopAbs_IN:
                state = 'material'
                break
            if found == TopAbs_ON:
                state = 'on a face'
        out.append({'at_mm': [x, y, z], 'is': state})
    return out


def _part_probe(context, points):
    """Points inside or outside the part, and its round holes with their axes: what checks a part against its description."""
    from mtstudio.harness import part_grade
    solids = _draft_solids(context)
    if isinstance(points, str):
        points = [part for part in re.split(r';|\n', points) if part.strip()]
    holes = [{'diameter_mm': hole['diameter_mm'], 'axis': {(1, 0, 0): 'x', (0, 1, 0): 'y', (0, 0, 1): 'z'}.get(tuple(round(abs(c)) for c in hole['axis']), list(hole['axis'])),
              'axis_through_mm': list(hole['at_mm'])} for solid in solids for hole in part_grade.round_holes(solid)]
    box = part_grade._box(solids)
    data = {'probes': probe_points(solids, list(points or [])), 'bodies': len(solids), 'holes': holes,
            'box_mm': {'x': [round(box[0] * 1000, 2), round(box[3] * 1000, 2)], 'y': [round(box[1] * 1000, 2), round(box[4] * 1000, 2)], 'z': [round(box[2] * 1000, 2), round(box[5] * 1000, 2)]},
            'note': "A hole's axis_through_mm is the point of its axis line nearest the origin: a hole along y at x 44, z 16 reads [44, 0, 16]."}
    return result(data, [source('model', _draft(context).source_path)])


NAME = Param('name', 'string', 'A name for what is made (optional)', False)


def register_tools():
    register(Tool('part.sketch', 'Sketch on a plane', 'Start a sketch on a plane in one step: XY, XZ or YZ (added if the draft has none) or a plane module. Give the sketch statements (rectangle, circle, line, arc, tangent, fillet...; repeats: pattern ROW linear DU DV COUNT ITEM or pattern RING circular CENTRE COUNT ITEM, not one statement per copy). The answer says whether the outline closes and what is left free.',
                  (Param('plane', 'string', 'XY, XZ, YZ, or a plane module name such as plane1'), Param('entities', 'array', 'The sketch statements: a list of strings, or one statement per line'),
                   Param('dimensions', 'array', 'Dimension values for #0, #1... in the statements (optional), such as ["100 mm", "60 mm"]', False, default=[]), NAME,
                   Param('sizes', 'array', 'Named sizes the statements use by name (optional), such as ["width = 100 mm", "corner = width / 10"]', False, default=[])),
                  _part_sketch, access='propose', returns='{made, plane, sketch: {solved, closed, dof}, modules}',
                  aliases=(('statements', 'entities'), ('lines', 'entities'), ('shapes', 'entities'), ('sketch', 'name'), ('on', 'plane')),
                  example='part_sketch(plane="XY", entities=["point c 0 0", "rectangle r centre c 100mm 60mm", "circle hole c 10mm"], name="base_sketch")'))
    register(Tool('part.extrude', 'Extrude a sketch', 'Make a body from a closed sketch in one step: its profile and plane come from the sketch. way: normal (along the plane normal), reverse, or both (half each way; the distance is the total). onto: join it onto a body as a boss in the same step.',
                  (Param('sketch', 'string', 'The sketch module, such as base_sketch'), Param('distance', 'string', 'How far, with a unit, such as 15 mm'),
                   Param('way', 'string', 'normal, reverse or both (optional, normal)', False, WAYS), NAME,
                   Param('onto', 'string', 'A body to join the extrude onto, as a boss (optional): the answer names the join to pattern', False)),
                  _part_extrude, access='propose', returns='{made, modules}',
                  aliases=(('profile', 'sketch'), ('depth', 'distance'), ('height', 'distance'), ('length', 'distance'), ('direction', 'way')),
                  example='part_extrude(sketch="base_sketch", distance="15 mm", name="base")'))
    register(Tool('part.cut', 'Cut with a sketch', 'Cut a closed sketch out of a body in one step: through everything, or to a depth. The body is the last one made unless you name it.',
                  (Param('sketch', 'string', 'The sketch module whose outline is cut'), Param('depth', 'string', 'through (the default), or a depth with a unit such as 10 mm', False),
                   Param('body', 'string', 'The body to cut (optional: the last body made)', False), Param('way', 'string', 'normal, reverse or both (the depth goes each way), for a cut to a depth (optional)', False, WAYS), NAME),
                  _part_cut, access='propose', returns='{made, cut_from, modules}',
                  aliases=(('profile', 'sketch'), ('distance', 'depth'), ('solid', 'body'), ('target', 'body'), ('direction', 'way')),
                  example='part_cut(sketch="hole_sketch", depth="through")'))
    register(Tool('part.join', 'Join bodies', 'Join two or more bodies into one, the main body first. Use it after making bodies that touch or overlap. Pieces that stay separate (a fit gap, bricks, boards) are grouped with part_component instead.',
                  (Param('bodies', 'array', 'The bodies to join, main body first: a list such as ["base", "boss"]'), NAME),
                  _part_join, access='propose', returns='{made, joined, modules}',
                  aliases=(('solids', 'bodies'), ('parts', 'bodies')), example='part_join(bodies=["base", "boss"], name="body")'))
    register(Tool('part.component', 'Group bodies as a part', 'Group bodies into one named part of an assembly in one step, with one colour and one material for all of them. '
                  'They stay separate solids where they are drawn, so it is right for bricks, boards and pieces with a fit gap between them. grounded: the base part. '
                  'on: the part it sits on, which then holds it.',
                  (Param('bodies', 'array', 'The bodies to group, such as ["layer1", "layer2"] or a pattern'), Param('name', 'string', 'The part\'s name, such as front wall'),
                   Param('colour', 'string', 'One colour for every solid: #rrggbb or a colour name (optional)', False), Param('material', 'string', 'One material for every solid, such as ABS Plastic or Oak (optional; it gives the mass)', False),
                   Param('grounded', 'boolean', 'The base part, which does not move (optional)', False, default=False),
                   Param('on', 'string', 'The part it sits on: it is held there, where it is drawn (optional)', False)),
                  _part_component, access='propose', returns='{made, holds, solids, mate, modules}',
                  aliases=(('solids', 'bodies'), ('parts', 'bodies'), ('color', 'colour'), ('fixed', 'grounded'), ('parent', 'on'), ('to', 'on')),
                  example='part_component(bodies=["layer1", "layer2"], name="front wall", colour="#d23c32", material="ABS Plastic", on="baseplate")'))
    register(Tool('part.mate', 'Hold a part on another', 'Mate a part that is already drawn in its place to the part it sits on, in one step: it stays where it is and follows that part. '
                  'For a part that must move to a face, or that turns or slides, use draft_apply with module.mate and one line: fix lid.bottom on box.top; hinge door.pin in frame.barrel;',
                  (Param('part', 'string', 'The part or component to hold, such as roof'), Param('to', 'string', 'The part that holds it, such as walls')),
                  _part_mate, access='propose', returns='{made, part, held_by, modules}',
                  aliases=(('solid', 'part'), ('body', 'part'), ('parent', 'to'), ('on', 'to')), example='part_mate(part="roof", to="walls")'))
    register(Tool('part.offset_plane', 'Offset a plane', 'A plane parallel to another, a distance along its normal (negative for the other side). Sketch on it with part_sketch.',
                  (Param('plane', 'string', 'XY, XZ, YZ or a plane module'), Param('distance', 'string', 'How far, with a unit, such as 55 mm or -30 mm'), NAME),
                  _part_offset_plane, access='propose', returns='{made, from, modules}',
                  aliases=(('from', 'plane'), ('offset', 'distance')), example='part_offset_plane(plane="XY", distance="55 mm", name="top")'))
    register(Tool('part.pattern', 'Pattern a feature', 'Repeat a feature you just made (a cut or hole, a boss made with part_extrude then part_join, a fillet): circular puts count copies '
                  'round an axis (a bolt circle: the feature itself is the first, the rest spread evenly over 360 deg); linear puts count copies spacing apart along a '
                  'direction, and count2 adds a second direction for a grid. A whole body (an extrude of its own, such as one layer of bricks) is repeated as separate bodies. Make one, then pattern it: never draw each copy.',
                  (Param('feature', 'string', 'The feature module to repeat, such as hole1 or boss_join'), Param('kind', 'string', 'circular or linear'),
                   Param('count', 'integer', 'How many in all, the feature itself included'),
                   Param('spacing', 'string', 'linear: distance between neighbours with a unit, such as 12 mm', False),
                   Param('direction', 'string', 'linear: x, y or z (-x for the other way), or three numbers', False, default='x'),
                   Param('axis', 'string', 'circular: X, Y or Z through the origin (default Z), or a line module output such as hub_axis.line', False),
                   Param('angle', 'string', 'circular: the angle the copies spread over (default 360 deg)', False),
                   Param('count2', 'integer', 'linear: copies in a second direction, for a grid (optional)', False, default=1),
                   Param('spacing2', 'string', 'linear: spacing in the second direction (default: spacing)', False),
                   Param('direction2', 'string', 'linear: the second direction (default y)', False), NAME),
                  _part_pattern, access='propose', returns='{made, repeated, modules}',
                  aliases=(('of', 'feature'), ('seed', 'feature'), ('type', 'kind'), ('number', 'count'), ('instances', 'count'), ('pitch', 'spacing'), ('distance', 'spacing')),
                  example='part_pattern(feature="hole1", kind="circular", count=6, axis="Z")'))
    register(Tool('part.mirror', 'Mirror a feature', 'Make a feature you just made (a cut, a hole, a boss join, a pattern) again on the other side of a plane: '
                  'XY, XZ, YZ through the origin, or a plane module. A symmetric part: build one side, mirror it.',
                  (Param('feature', 'string', 'The feature module to mirror, such as notch1'), Param('plane', 'string', 'XY, XZ, YZ, or a plane module (default YZ)', False), NAME),
                  _part_mirror, access='propose', returns='{made, mirrored, across, modules}',
                  aliases=(('of', 'feature'), ('across', 'plane'), ('about', 'plane')), example='part_mirror(feature="notch1", plane="YZ")'))
    register(Tool('part.probe', 'Probe the part', 'Check the part against what was asked: for each point (x, y, z in mm) whether it is in the material, empty or on a face; '
                  'and every round hole with its diameter, its axis (x, y or z) and where the axis runs. Probe one point that must be solid and one that must be '
                  'empty for each feature the task states: a wall, a step, a slot, the middle of a hole.',
                  (Param('points', 'array', 'Points in mm as "x, y, z" strings, such as ["44, -14, 16", "50, -24, 60"]', False, default=[]),),
                  _part_probe, access='read', returns='{probes: [{at_mm, is}], bodies, holes: [{diameter_mm, axis, axis_through_mm}], box_mm}',
                  aliases=(('point', 'points'), ('at', 'points')), example='part_probe(points=["44, -14, 16", "50, -24, 60"])'))


PART_TOOLS = ['part.sketch', 'part.extrude', 'part.cut', 'part.join', 'part.pattern', 'part.mirror', 'part.offset_plane', 'part.component', 'part.mate', 'part.probe']

register_tools()
