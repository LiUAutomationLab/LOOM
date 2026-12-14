"""Lints and checks on the model's own structure, before and beside the geometry: consumed outputs, sketch validity, a feature's volume.

Asked for by the Toolbox build (docs/harness/needs/toolbox.md), who found these by hand over 27 bugs:

  model.lint            outputs that another operation consumes: a solid that goes into a Shell or a Boolean is a step, not a result, and listing it
                        as an output double-counts it (the status bar adds the box and its shell). The fix is the command `output.remove`.
  sketch.validity       for every Sketch module: does it solve, does it close into one outer loop with holes inside, how many degrees of freedom
                        are left, and which points are loose
  model.feature_volume  the volume of one named solid, so a requirement can say hammerHead = 30 x 95 x 25 mm
  sketch.solve (tool)   the solved points and the degrees of freedom left of one sketch, so an agent verifies a sketch and does not trust a screen

They read the text being measured (a draft's source, else the file), so an edit is seen at once. They never change anything.
"""
from __future__ import annotations

import re
from pathlib import Path

from mtstudio.harness import units
from mtstudio.harness.evaluators import Evaluator, NotApplicable, Output, finding, measurement, register, symbol_at
from mtstudio.harness.tools import Param, Tool, ToolError, model_path, register as register_tool, result, source as cite

CONSUMERS = ('Geometry.Operations.', 'Geometry.Boolean.',
             # the operations moved into the folder of what they make (2026-12-07) read their solids the same way
             'Geometry.Assembly.MateSolid', 'Geometry.Assembly.GlueParts', 'Geometry.Assembly.Explode', 'Geometry.Joints.RotateJoint',
             'Geometry.Surfaces.LoftSurface', 'Geometry.Surfaces.MultiSectionSurface', 'Geometry.Surfaces.SmoothLoftSurface',
             'Geometry.Surfaces.PartingSurface')   # classes that take a solid in and make another: what they read is used up
SKETCH = 'Geometry.Sketches.Sketch'


def _source(context) -> str:
    if getattr(context, 'source', None) is not None:
        return context.source
    try:
        return (Path(context.root) / context.source_path).read_text(encoding='utf-8-sig')
    except OSError as error:
        raise NotApplicable(f'The model cannot be read: {error}') from error


def _graph(root, source_path, text):
    from mtstudio.language.kg2_methods import parse_mt
    from mtstudio.language.mt_index_extract import extract
    root = Path(root).resolve()
    try:
        record = parse_mt(root / source_path, root, source=text)
        elements, bindings, _ = extract(text, record)
    except Exception as error:   # a model that does not parse has nothing to lint: say so
        raise NotApplicable(f'The model does not parse: {str(error).splitlines()[0][:160]}') from error
    return elements, bindings


def consumed_outputs(elements: list, bindings: list) -> list[dict]:
    """Outputs whose module is read by a consuming operation: [{'output', 'consumer', 'module'}]."""
    modules = {row['display_name']: row.get('construction_name') or '' for row in elements if row['kind'] == 'Module'}
    outputs = {row['display_name']: row for row in elements if row['kind'] == 'Port' and row.get('direction') == 'Output' and row['section'] == 'methodSignature'}
    source_of = {row['target_path'].split('.', 1)[1]: row['rhs'] for row in bindings if row['kind'] == 'OutputSource'}
    found = []
    for name, port in outputs.items():
        origin = re.match(r'algorithm\.(\w+)\.', str(source_of.get(name) or ''))
        if not origin or not (port.get('mt_type') == 'Solid' or str(port.get('mt_type') or '').replace(' ', '').startswith('List<Solid')):
            continue
        module = origin.group(1)
        pattern = re.compile(r'(?<![\w.])' + re.escape(module) + r'\.(\w*(?:solid|body|bodies|shape|member|result)\w*)', re.I)   # a solid port: reading a volume or a face of it does not use it up
        for row in bindings:
            if row['kind'] != 'Assignment' or not row['target_path'].startswith('algorithm.'):
                continue
            reader = row['target_path'].split('.', 1)[1]
            if reader != module and modules.get(reader, '').startswith(CONSUMERS) and pattern.search(str(row['rhs'])):
                found.append({'output': name, 'module': module, 'consumer': reader})
                break
    return found


def _lint(context):
    elements, bindings = _graph(context.root, context.source_path, _source(context))
    consumed = consumed_outputs(elements, bindings)
    named = '; '.join(f'{row["output"]} (consumed by {row["consumer"]})' for row in consumed[:6]) + (f' and {len(consumed) - 6} more' if len(consumed) > 6 else '')
    return [measurement('consumed_outputs', len(consumed), 'count', note=(named + ': each is a step that is used up, so listing it as an output double-counts it. Remove it with output.remove.') if consumed else 'No output is consumed by a later operation.',
                        findings=[finding(row['output'], f'consumed by {row["consumer"]}', symbol_at(f'geometry.{row["module"]}'), symbol_at(f'geometry.{row["consumer"]}')) for row in consumed]),
            measurement('outputs', sum(1 for row in elements if row['kind'] == 'Port' and row.get('direction') == 'Output'), 'count')]


# ---- sketches ----------------------------------------------------------------------------------------------------------------------

def _split_top(text: str) -> list[str]:
    """The items of a bracketed list written in MT, split at the commas that are not inside quotes or brackets."""
    inner, depth, quoted, parts, current = text.strip()[1:-1], 0, False, [], ''
    for char in inner:
        if char == '"':
            quoted = not quoted
        if not quoted and char in '([':
            depth += 1
        elif not quoted and char in ')]':
            depth -= 1
        if char == ',' and not quoted and depth == 0:
            parts.append(current.strip())
            current = ''
        else:
            current += char
    if current.strip():
        parts.append(current.strip())
    return parts


def _number(item: str, parameters: dict):
    """An item's value in metres, from a literal with a unit or a parameter's literal default; None when it is any other expression."""
    item = item.strip()
    if item.startswith('inputs.') and item[7:] in parameters:
        item = parameters[item[7:]]
    found = re.fullmatch(r'(-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)\s*([A-Za-z]*)', item)
    if not found:
        return None
    value, unit = float(found.group(1)), found.group(2) or 'm'
    try:
        return units.convert(value, unit, 'm')
    except ValueError:
        return None


def sketches_of(elements: list, bindings: list) -> list[dict]:
    """Every Sketch module with its entity statements, its dimensions in metres (None where an expression cannot be read here) and angles."""
    parameters = {row['display_name']: str(row.get('source_text') or '') for row in elements if row['kind'] == 'Parameter'}
    defaults = {}
    for row in elements:
        if row['kind'] == 'Parameter' and row.get('value_number') is not None:
            defaults[row['display_name']] = f'{row["value_number"]} {row.get("unit") or ""}'.strip()
    del parameters
    out = []
    for module in (row for row in elements if row['kind'] == 'Module' and row.get('construction_name') == SKETCH):
        name, slots = module['display_name'], {row['target_slot']: row['rhs'] for row in bindings if row['target_path'] == f'algorithm.{module["display_name"]}'}
        entities = re.findall(r'"([^"]*)"', str(slots.get('entities') or ''))
        raw = _split_top(str(slots['dimensions'])) if str(slots.get('dimensions') or '').strip().startswith('[') else []
        angles = _split_top(str(slots['angles'])) if str(slots.get('angles') or '').strip().startswith('[') else []
        needs_closed = any(re.search(r'(?<![\w.])' + re.escape(name) + r'\.profile\b', str(row['rhs'])) for row in bindings if row['kind'] == 'Assignment')   # an extrude or revolve reads its profile: it must close
        out.append({'name': name, 'entities': entities, 'raw_dimensions': raw, 'dimensions': [_number(item, defaults) for item in raw],
                    'angles': [_angle(item) for item in angles], 'needs_closed': needs_closed})
    return out


def _angle(item: str):
    found = re.fullmatch(r'(-?\d+(?:\.\d+)?)\s*(deg|rad)?', item.strip())
    return None if not found else (float(found.group(1)) if found.group(2) != 'rad' else float(found.group(1)) * 57.29577951308232)


def solve_sketch(sketch: dict) -> dict:
    """The editor's own analysis of a sketch: solved or not, closed or not, degrees of freedom and loose points. Dimensions that are expressions this reading cannot evaluate make it unknown."""
    if any(value is None for value in sketch['dimensions']) or any(value is None for value in sketch['angles']):
        return {'name': sketch['name'], 'known': False, 'message': 'A dimension is an expression that is not a number with a unit here, so the sketch cannot be solved from its text alone.'}
    from mtstudio.kernel.sketch import SketchError, editor_state
    try:
        state = editor_state(sketch['entities'], sketch['dimensions'], angles=sketch['angles'])
    except (SketchError, ValueError, KeyError, IndexError) as error:
        return {'name': sketch['name'], 'known': True, 'solved': False, 'closed': False, 'dof': None, 'message': str(error), 'points': {}, 'loose_points': [], 'failed': []}
    return {'name': sketch['name'], 'known': True, 'solved': state['solved'], 'closed': state['closed'], 'path_ok': state['path_ok'], 'dof': state.get('dof'),
            'loose_points': state.get('loose_points', []), 'failed': state['failed'], 'redundant': state.get('redundant', []), 'message': state['profile_message'], 'points': {key: [round(v, 9) for v in value] for key, value in state['points'].items()}}


def _validity(context):
    elements, bindings = _graph(context.root, context.source_path, _source(context))
    sketches = sketches_of(elements, bindings)
    if not sketches:
        raise NotApplicable('The model has no sketches.')
    solved = [solve_sketch(sketch) for sketch in sketches]
    known = [row for row in solved if row['known']]
    unsolved = [row for row in known if not row['solved']]
    needs = {sketch['name']: sketch['needs_closed'] for sketch in sketches}
    open_ones = [row for row in known if row['solved'] and not row['closed'] and (needs[row['name']] or not row.get('path_ok'))]
    free = [row for row in known if row['solved'] and (row.get('dof') or 0) > 0]
    problems = '; '.join(f'{row["name"]}: ' + (row['message'] or '; '.join(row['failed']) or 'does not solve') for row in [*unsolved, *open_ones][:4])
    return [measurement('sketches', len(sketches), 'count'), measurement('unchecked_sketches', len(sketches) - len(known), 'count', note='Sketches with a dimension that is an expression, which the text alone cannot solve: not counted below, so a requirement that they are fine is not shown.' if len(known) < len(sketches) else ''),
            measurement('unsolved_sketches', len(unsolved), 'count', note=problems, findings=[finding(row['name'], row['message'] or '; '.join(row['failed']) or 'does not solve', symbol_at(f'geometry.{row["name"]}')) for row in unsolved]),
            measurement('open_profiles', len(open_ones), 'count', note='A sketch whose profile an extrusion reads must close; any other must be a closed profile or open paths.' if open_ones else '', findings=[finding(row['name'], 'the profile is not closed', symbol_at(f'geometry.{row["name"]}')) for row in open_ones]),
            measurement('free_degrees', sum(row['dof'] for row in free), 'count', note='; '.join(f'{row["name"]} has {row["dof"]} free: {", ".join(row["loose_points"][:4])}' for row in free[:4])),
            measurement('underdefined_sketches', len(free), 'count', findings=[finding(row['name'], f'{row["dof"]} free: {", ".join(row["loose_points"][:4])}', symbol_at(f'geometry.{row["name"]}')) for row in free])]


def _feature_volume(context, feature):
    meshes, _ = context.built()
    rows = [mesh for mesh in meshes if feature in {str(mesh.get('label') or ''), str(mesh.get('output_port') or '').split('[')[0], str(mesh.get('id') or '')}]
    if not rows:
        known = sorted({str(mesh.get('label') or '') for mesh in meshes if mesh.get('label')})[:8]
        raise NotApplicable(f'The model has no solid called {feature!r}.' + (f' It has: {", ".join(known)}.' if known else ''))
    return [measurement('volume', sum(float(row.get('volume') or 0.0) for row in rows), 'm3', note=f'{len(rows)} solid(s) named {feature}.' if len(rows) > 1 else '')]


def _sketch_tool(context, source_path, sketch):
    draft = context.state.get('draft')
    if draft is not None and draft.source_path == source_path:
        text = draft.source   # the draft being worked on, not the file
    else:
        try:
            text = model_path(context, source_path).read_text(encoding='utf-8-sig')
        except OSError as error:
            raise ToolError(f'Cannot read {source_path}: {error}') from error
    try:
        elements, bindings = _graph(context.root, source_path, text)
    except NotApplicable as error:
        raise ToolError(str(error)) from error
    found = {row['name']: row for row in sketches_of(elements, bindings)}
    if sketch not in found:
        raise ToolError(f'There is no sketch module called {sketch!r}.', hint='Sketches: ' + (', '.join(sorted(found)) or 'none') + '.', suggestions=sorted(found))
    return result(solve_sketch(found[sketch]), [cite('model', source_path)])


# ---- tree style: is the tree the one an engineer would build? ---------------------------------------------------------------------
# Skills say how an engineer builds a part (skills/part-modelling); this check is what makes it stick, because a primitives-and-booleans
# tree passes every geometry check. It reads the text only and never changes anything. See docs/implementation-notes/SKILLS_REDESIGN_2026-12-06.md.

PRIMITIVES = {f'Geometry.Solids.{name}' for name in ('Box', 'Cylinder', 'CylinderAt', 'Sphere', 'Cone', 'Wedge', 'Torus')}
UNION, DIFFERENCE = 'Geometry.Boolean.BooleanUnion', 'Geometry.Boolean.BooleanDifference'
HELPERS = ('Geometry.Points.', 'Geometry.Planes.', 'Geometry.Vectors.')   # inputs to features, not features
FEATURES = re.compile(r'\.(\w*Hole\w*|ExtrudeCut\w*|Fillet\w*|Chamfer\w*|Rib|StiffeningRib|Pocket\w*|Boss\w*|Emboss|Slot\w*)$')   # features that change a body's material
REPEATERS = re.compile(r'\.(Mirror\w*|\w*Pattern\w*)$')   # mirrors and patterns are the remedy for copies, not copies
PLACE_PORTS = {'solid', 'target', 'tool', 'tools', 'feature', 'at', 'points', 'base', 'corner', 'center', 'centre', 'origin', 'plane', 'profile'}


def _modules_and_inputs(elements: list, bindings: list) -> tuple[dict, dict]:
    modules = {row['display_name']: row.get('construction_name') or '' for row in elements if row['kind'] == 'Module'}
    inputs: dict = {name: {} for name in modules}
    for row in bindings:
        if row['kind'] != 'Assignment' or not row['target_path'].startswith('algorithm.'):
            continue
        parts = row['target_path'].split('.')
        port = row.get('target_slot') or (parts[2] if len(parts) >= 3 else '')
        if len(parts) >= 2 and parts[1] in inputs and port:
            inputs[parts[1]][port] = re.sub(r'\s+', ' ', str(row['rhs'])).strip()
    return modules, inputs


def _reads(rhs: str) -> set:
    return set(re.findall(r'(?<![\w.])(\w+)\.\w+', re.sub(r'(?<![\w.])algorithm\.', '', rhs or '')))


def tree_style(elements: list, bindings: list, text: str) -> dict:
    """The tree's habits that an engineer would not have, each with where it is and what to use instead."""
    modules, inputs = _modules_and_inputs(elements, bindings)
    primitive = {name for name, cls in modules.items() if cls in PRIMITIVES}
    built, cut_with, bends, copies = [], [], [], []
    for name, cls in modules.items():
        ports = inputs.get(name, {})
        if cls == UNION:
            parts = set().union(*(_reads(ports.get(port, '')) for port in ('target', 'tool', 'tools')))
            if parts & primitive:
                built.append(finding(name, f'joins primitive solids ({", ".join(sorted(parts & primitive))}): sketch the outline once and extrude it '
                                           '(a rounded plate is one rectangle with fillets), or add a boss from a sketch', symbol_at(f'geometry.{name}')))
        elif cls == DIFFERENCE:
            tools_read = _reads(ports.get('tool', '')) | _reads(ports.get('tools', ''))
            if tools_read & primitive:
                cut_with.append(finding(name, f'cuts with primitive solids ({", ".join(sorted(tools_read & primitive))}): sketch the cut and use '
                                              'ExtrudeCut / ExtrudeCutThroughAll, or HoleWizard / IsoHoleSeries for holes', symbol_at(f'geometry.{name}')))
        if cls == 'Geometry.Solids.Torus':
            bends.append(finding(name, 'a torus used as a bend: model a bent bar or tube with BentTube (points + bend radius), ShapedTube '
                                       'or Sweep along a path', symbol_at(f'geometry.{name}')))
    groups: dict = {}
    for name, cls in modules.items():
        if not FEATURES.search(cls) or REPEATERS.search(cls):
            continue
        same = tuple(sorted((port, value) for port, value in inputs.get(name, {}).items() if port not in PLACE_PORTS))
        groups.setdefault((cls, same), []).append(name)
    for (cls, _), names in groups.items():
        chained = [name for name in names if _reads(inputs.get(name, {}).get('solid', '')) & set(names)]   # copies made one after another on one body
        if len(names) >= 2 and chained:
            remedy = ('sketch the hole centres as points and make one IsoHoleSeries at SketchPoints.points, or make one and mirror or pattern it'
                      if re.search(r'\.(HoleWizard|HoleAtPoints|HoleSolid)$', cls) else
                      'make one and repeat it with MirrorFeature, LinearFeaturePattern, CircularFeaturePattern or PatternAtPoints')
            copies.append(finding(', '.join(names), f'{len(names)} {cls.rsplit(".", 1)[-1]} steps with the same settings in different places: {remedy}',
                                  *[symbol_at(f'geometry.{name}') for name in names[:2]]))
    features = [name for name, cls in modules.items() if not cls.startswith(HELPERS)]
    points = [name for name, cls in modules.items() if cls.startswith('Geometry.Points.')]
    configuration = re.search(r'\bconfiguration\s*\{(.*?)\n\s*\}', text, re.S)
    parameters = len(re.findall(r'\bparameter\s+\w', configuration.group(1))) if configuration else 0
    return {'built': built, 'cut_with': cut_with, 'bends': bends, 'copies': copies, 'features': len(features), 'points': len(points), 'parameters': parameters}


def _tree_style(context):
    elements, bindings = _graph(context.root, context.source_path, _source(context))
    found = tree_style(elements, bindings, _source(context))
    issues = len(found['built']) + len(found['cut_with']) + len(found['bends']) + len(found['copies'])
    no_parameters = found['parameters'] == 0 and found['features'] >= 4
    summary = []
    if found['built']:
        summary.append(f'{len(found["built"])} union(s) of primitives: sketch outlines instead')
    if found['cut_with']:
        summary.append(f'{len(found["cut_with"])} cut(s) with primitives: sketch the cut or use a hole feature')
    if found['bends']:
        summary.append('a torus used as a bend: use BentTube, ShapedTube or Sweep')
    if found['copies']:
        summary.append(f'{len(found["copies"])} group(s) of copied features: make one, then mirror or pattern it')
    return [measurement('tree_issues', issues, 'count', note=('; '.join(summary) + '. See skill part-modelling, "The sins".') if summary else
                        'The tree is built from features the way an engineer would build it.',
                        findings=found['built'] + found['cut_with'] + found['bends'] + found['copies']),
            measurement('feature_steps', found['features'], 'count', note='Steps that are not points or planes. Each should be a feature an engineer would name.'),
            measurement('point_modules', found['points'], 'count'),
            measurement('parameters', found['parameters'], 'count', note='No driving parameters: put the few numbers that matter (sizes, spacings) in configuration and use inputs.<name>.' if no_parameters else '')]


def register_lints():
    register(Evaluator('model.tree_style', 'Tree style', 'Whether the tree is built the way an engineer builds a part: outlines sketched and extruded, holes as hole features, '
                       'repeats mirrored or patterned, bends as bent bars, driving parameters. Flags unions and cuts of primitive solids, torus bends and copied features.',
                       (Output('tree_issues', 'count', 'number', 'Habits an engineer would not have: primitive unions or cuts, torus bends, copied features'),
                        Output('feature_steps', 'count', 'number', 'Steps that are not points or planes'), Output('point_modules', 'count', 'number', 'Point modules'),
                        Output('parameters', 'count', 'number', 'Driving parameters in configuration')),
                       _tree_style, requires=('model',), fidelity=0, cost={'seconds': 0.5, 'money': 0.0}))
    register(Evaluator('model.lint', 'Model lint', 'Outputs that a later operation consumes (a shelled box, the parts of a union): steps listed as results, which double-count.',
                       (Output('consumed_outputs', 'count', 'number', 'Outputs that are used up by a Shell or Boolean'), Output('outputs', 'count', 'number', 'Outputs of the model')),
                       _lint, requires=('model',), fidelity=0, cost={'seconds': 0.5, 'money': 0.0}))
    register(Evaluator('sketch.validity', 'Sketch validity', 'For every sketch: whether it solves, closes into outer loops with holes inside, and how many degrees of freedom are left.',
                       (Output('sketches', 'count', 'number', 'Sketches in the model'), Output('unchecked_sketches', 'count', 'number', 'Sketches that could not be read from the text, so are not checked'), Output('unsolved_sketches', 'count', 'number', 'Sketches whose constraints do not solve or whose profile does not build'),
                        Output('open_profiles', 'count', 'number', 'Sketches that are neither a closed profile nor open paths'), Output('free_degrees', 'count', 'number', 'Degrees of freedom left across sketches'),
                        Output('underdefined_sketches', 'count', 'number', 'Sketches that are not fully defined')),
                       _validity, requires=('model',), fidelity=0, cost={'seconds': 1.0, 'money': 0.0}))
    register(Evaluator('model.feature_volume', 'Feature volume', 'The volume of one named solid of the model, to compare with what it should be.',
                       (Output('volume', 'm3', 'number', 'Volume of the solid'),), _feature_volume, requires=('model', 'solids'), fidelity=0, cost={'seconds': 3.0, 'money': 0.0},
                       args={'feature': {'type': 'text', 'description': 'The output or solid name, for example hammerHead'}}))
    register_tool(Tool('sketch.solve', 'Solve a sketch', 'Solve one sketch of a model (or of the open draft) and report whether it solves, whether it closes, the degrees of freedom left, which points are loose and every solved point in metres. Use it to verify a sketch instead of trusting the screen.',
                       (Param('source_path', 'string', 'The model, relative to the library'), Param('sketch', 'string', 'The sketch module name, such as sketch1')), _sketch_tool, access='read',
                       returns='{solved, closed, dof, loose_points, failed, message, points}'))


register_lints()
