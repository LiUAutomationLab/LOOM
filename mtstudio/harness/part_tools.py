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
        data = model_lints._sketch_tool(context, _draft(context).source_path, sketch)['data']
    except ToolError as error:
        return {'solved': False, 'message': str(error)}
    keep = {key: data.get(key) for key in ('solved', 'closed', 'dof', 'loose_points', 'message') if key in data}
    if keep.get('dof'):
        keep['note'] = 'Free degrees are fine: every point is drawn where its statement puts it. Add rules or dimensions only if a size must follow another.'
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
    return {'part_spans_mm': ', '.join(f'{axis} {box[i]:g} to {box[i + 3]:g}' for i, axis in enumerate('xyz'))}


def _part_sketch(context, plane, entities, dimensions, name):
    if isinstance(entities, str):   # one statement per line, as a model often writes them
        entities = [line.strip().rstrip(',') for line in entities.splitlines() if line.strip()]
    if not isinstance(entities, list) or not entities:
        raise ToolError('part_sketch needs entities: a list of sketch statements.', hint='Example: ["rectangle r -50mm -30mm 50mm 30mm", "circle hole 0 0 10mm"]. See the part-modelling skill for the statements.')
    ref = _plane_ref(context, plane)
    bindings = {'plane': ref, 'entities': [str(item) for item in entities]}
    if dimensions:
        bindings['dimensions'] = dimensions if isinstance(dimensions, list) else [dimensions]
    before = {row['name'] for row in _modules(context)}
    _insert(context, 'Geometry.Sketches.Sketch', bindings, _free(context, name), None)
    made = _added(context, before)
    return _report(context, made, {'plane': ref, **_axes(context, ref), 'sketch': _solve_note(context, made)})


def _part_extrude(context, sketch, distance, way, name):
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
            bindings['reverse'] = 'true'
        _insert(context, 'Geometry.Solids.ExtrudeClosedProfile', bindings, _free(context, name), None)
    return _report(context, _added(context, before), _spans(context))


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
            bindings['reverse'] = 'true'
        elif (way or '').lower() == 'both':
            bindings['direction'] = 'both'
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
    _insert(context, 'Geometry.Boolean.BooleanUnion', bindings, _free(context, name), None)
    return _report(context, _added(context, before), {'joined': bodies, **_spans(context)})


def _part_offset_plane(context, plane, distance, name):
    ref = _plane_ref(context, plane)
    before = {row['name'] for row in _modules(context)}
    _insert(context, 'Geometry.Planes.OffsetPlane', {'plane': ref, 'distance': distance}, _free(context, name), None)
    return _report(context, _added(context, before), {'from': ref})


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
    register(Tool('part.sketch', 'Sketch on a plane', 'Start a sketch on a plane in one step: XY, XZ or YZ (added if the draft has none) or a plane module. Give the sketch statements (rectangle, circle, line, arc, tangent, fillet...). The answer says whether the outline closes and what is left free.',
                  (Param('plane', 'string', 'XY, XZ, YZ, or a plane module name such as plane1'), Param('entities', 'array', 'The sketch statements: a list of strings, or one statement per line'),
                   Param('dimensions', 'array', 'Dimension values for #0, #1... in the statements (optional), such as ["100 mm", "60 mm"]', False, default=[]), NAME),
                  _part_sketch, access='propose', returns='{made, plane, sketch: {solved, closed, dof}, modules}',
                  aliases=(('statements', 'entities'), ('lines', 'entities'), ('shapes', 'entities'), ('sketch', 'name'), ('on', 'plane')),
                  example='part_sketch(plane="XY", entities=["rectangle r -50mm -30mm 50mm 30mm", "circle hole 0 0 10mm"], name="base_sketch")'))
    register(Tool('part.extrude', 'Extrude a sketch', 'Make a body from a closed sketch in one step: its profile and plane come from the sketch. way: normal (along the plane normal), reverse, or both (half each way; the distance is the total).',
                  (Param('sketch', 'string', 'The sketch module, such as base_sketch'), Param('distance', 'string', 'How far, with a unit, such as 15 mm'),
                   Param('way', 'string', 'normal, reverse or both (optional, normal)', False, WAYS), NAME),
                  _part_extrude, access='propose', returns='{made, modules}',
                  aliases=(('profile', 'sketch'), ('depth', 'distance'), ('height', 'distance'), ('length', 'distance'), ('direction', 'way')),
                  example='part_extrude(sketch="base_sketch", distance="15 mm", name="base")'))
    register(Tool('part.cut', 'Cut with a sketch', 'Cut a closed sketch out of a body in one step: through everything, or to a depth. The body is the last one made unless you name it.',
                  (Param('sketch', 'string', 'The sketch module whose outline is cut'), Param('depth', 'string', 'through (the default), or a depth with a unit such as 10 mm', False),
                   Param('body', 'string', 'The body to cut (optional: the last body made)', False), Param('way', 'string', 'normal, reverse or both, for a cut to a depth (optional)', False, WAYS), NAME),
                  _part_cut, access='propose', returns='{made, cut_from, modules}',
                  aliases=(('profile', 'sketch'), ('distance', 'depth'), ('solid', 'body'), ('target', 'body'), ('direction', 'way')),
                  example='part_cut(sketch="hole_sketch", depth="through")'))
    register(Tool('part.join', 'Join bodies', 'Join two or more bodies into one, the main body first. Use it after making bodies that touch or overlap.',
                  (Param('bodies', 'array', 'The bodies to join, main body first: a list such as ["base", "boss"]'), NAME),
                  _part_join, access='propose', returns='{made, joined, modules}',
                  aliases=(('solids', 'bodies'), ('parts', 'bodies')), example='part_join(bodies=["base", "boss"], name="body")'))
    register(Tool('part.offset_plane', 'Offset a plane', 'A plane parallel to another, a distance along its normal (negative for the other side). Sketch on it with part_sketch.',
                  (Param('plane', 'string', 'XY, XZ, YZ or a plane module'), Param('distance', 'string', 'How far, with a unit, such as 55 mm or -30 mm'), NAME),
                  _part_offset_plane, access='propose', returns='{made, from, modules}',
                  aliases=(('from', 'plane'), ('offset', 'distance')), example='part_offset_plane(plane="XY", distance="55 mm", name="top")'))
    register(Tool('part.probe', 'Probe the part', 'Check the part against what was asked: for each point (x, y, z in mm) whether it is in the material, empty or on a face; '
                  'and every round hole with its diameter, its axis (x, y or z) and where the axis runs. Probe one point that must be solid and one that must be '
                  'empty for each feature the task states: a wall, a step, a slot, the middle of a hole.',
                  (Param('points', 'array', 'Points in mm as "x, y, z" strings, such as ["44, -14, 16", "50, -24, 60"]', False, default=[]),),
                  _part_probe, access='read', returns='{probes: [{at_mm, is}], bodies, holes: [{diameter_mm, axis, axis_through_mm}], box_mm}',
                  aliases=(('point', 'points'), ('at', 'points')), example='part_probe(points=["44, -14, 16", "50, -24, 60"])'))


PART_TOOLS = ['part.sketch', 'part.extrude', 'part.cut', 'part.join', 'part.offset_plane', 'part.probe']

register_tools()
