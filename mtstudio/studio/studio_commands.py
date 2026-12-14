"""Command layer: every design action is a named command with JSON parameters.

Modelled on the idea that a button, a dialog, the command palette, a script and the chat assistant should all
do the same thing: call ``run_command(root, {"command": "module.insert", "params": {...}, ...})``. A command
takes the current MT source text and returns the new source text. It never reserialises the file: it edits the
exact spans of the module statements it touches, so comments and layout elsewhere survive. The result is
checked by compiling it before it is returned, so a command either gives valid source or raises ValueError.

Commands act on the ``algorithm`` section, where a model is a list of ``module`` instances:

    module Geometry.Operations.ShellSolid tray;
    tray.solid = rounded.solid; tray.thickness = inputs.wall; tray.open = "top";

Suppressing a module keeps its text inside a ``/*@suppressed ... */`` comment, so it can be restored exactly.
"""
from __future__ import annotations

import json
import re
import threading
from functools import lru_cache
from pathlib import Path

from mtstudio.language.kg2_methods import _block, _parameter_rows, _without_comments, compile_catalog
from mtstudio.language.mt_control_graph import statement_paths
from mtstudio.language.mt_descriptor import class_parts, parse_descriptor
from mtstudio.language.mt_place import PORTS as PLACE_PORTS, is_place_port
from mtstudio.language.mt_source_document import mask, sections, statements
from mtstudio.studio.studio_body_editing import parse_expression

NAME = re.compile(r'^[A-Za-z_]\w*$')
SUPPRESSED = re.compile(r'/\*@suppressed (\w+) (\{[^\n]*?\}) ::(.*?)\*/', re.S)
PASS_THROUGH_INPUTS = ('solid', 'target')


# ------------------------------------------------------------------ source access
def _algorithm(source: str) -> dict:
    section = next((row for row in sections(source) if row['name'] == 'algorithm'), None)
    if not section:
        raise ValueError('This MT file has no algorithm section; module commands edit algorithm bodies')
    return section


def _rows(source: str) -> dict[str, dict]:
    parsed = parse_descriptor(source)['body']
    return {row['id']: row for _, scope, row in statement_paths(parsed) if row['kind'] == 'module' and scope == 'algorithm'}


def _ranges(source: str, row: dict) -> list[tuple[int, int]]:
    """The module statement and its binding statements, merged where only whitespace separates them."""
    spans = sorted([tuple(row['span'])] + [tuple(span) for span in row.get('binding_statement_spans', {}).values()])
    merged = [spans[0]]
    for start, end in spans[1:]:
        if not source[merged[-1][1]:start].strip():
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    return merged


def _suppressed(source: str) -> dict[str, list[re.Match]]:
    found: dict[str, list[re.Match]] = {}
    for match in SUPPRESSED.finditer(source):
        found.setdefault(match[1], []).append(match)
    return found


def _row(source: str, name: str) -> dict:
    rows = _rows(source)
    if name not in rows:
        if name in _suppressed(source):
            raise ValueError(f"Module '{name}' is suppressed; unsuppress it first")
        raise ValueError(f"No module named '{name}'. Modules: {', '.join(rows) or 'none'}")
    return rows[name]


def _indent(source: str, rows: dict) -> str:
    for row in rows.values():
        start = row['span'][0]
        line = source[source.rfind('\n', 0, start) + 1:start]
        if not line.strip():
            return line
    return '    '


def _line_start(source: str, offset: int) -> str:
    """The leading whitespace of the line holding `offset`."""
    line = source[source.rfind('\n', 0, offset) + 1:]
    return line[:len(line) - len(line.lstrip(' \t'))]


def _binding_extra(source: str, rows: dict, row: dict | None = None) -> str:
    """How much deeper than its `module` line a module's `name.port = value;` lines are written: two spaces (nested, the default for a file with no
    bindings yet) or none. A module that already has bindings keeps the way they are written; otherwise the file's majority wins, so a file written flat
    stays flat until Format is run, and a new file starts nested."""
    def of(candidate):
        spans = candidate.get('binding_statement_spans') or {}
        if not spans:
            return None
        first = min(start for start, _ in spans.values())
        return len(_line_start(source, first)) - len(_line_start(source, candidate['span'][0]))
    if row is not None and of(row) is not None:
        return ' ' * max(0, of(row))
    votes = [value for value in (of(candidate) for candidate in rows.values()) if value is not None]
    nested = sum(1 for value in votes if value > 0)
    return '  ' if not votes or nested * 2 >= len(votes) else ''


def _line_cut(source: str, start: int, end: int) -> tuple[int, int]:
    """Widen a deletion to the whole line when nothing else shares it."""
    left = start
    while left > 0 and source[left - 1] in ' \t':
        left -= 1
    right = end
    while right < len(source) and source[right] in ' \t':
        right += 1
    at_line_start = left == 0 or source[left - 1] == '\n'
    at_line_end = right >= len(source) or source[right] in '\r\n'
    if at_line_start and at_line_end:
        if source.startswith('\r\n', right):
            right += 2
        elif right < len(source):
            right += 1
        return left, right
    return start, end


def _apply(source: str, edits: list[tuple[int, int, str]]) -> str:
    for start, end, text in sorted(edits, reverse=True):
        source = source[:start] + text + source[end:]
    return source


def _suppressed_readers(source: str, pattern: str, skip: str | None = None) -> list[str]:
    """Suppressed modules (kept as comments, so the masked searches never see them) whose text matches ``pattern``."""
    return [found for found, blocks in _suppressed(source).items() if found != skip and any(re.search(pattern, block[3]) for block in blocks)]


def _references(source: str, name: str, rows: dict) -> dict[str, list[tuple[int, int]]]:
    """Where other statements of the algorithm read ``name.<port>``, keyed by the module that reads it."""
    section = _algorithm(source)
    masked = mask(source)
    own = _ranges(source, rows[name]) if name in rows else []
    owners = [(start, end, key) for key, row in rows.items() if key != name for start, end in _ranges(source, row)]
    hits: dict[str, list[tuple[int, int]]] = {}
    pattern = re.compile(r'(?<![\w.])' + re.escape(name) + r'\.(\w+)')
    for match in pattern.finditer(masked, section['open'] + 1, section['end'] - 1):
        if any(start <= match.start() < end for start, end in own):
            continue
        owner = next((key for start, end, key in owners if start <= match.start() < end), '(other statement)')
        hits.setdefault(owner, []).append((match.start(), match.end()))
    outputs = re.compile(r'(?<![\w.])algorithm\.' + re.escape(name) + r'\.\w+')
    for match in outputs.finditer(masked):   # `output Solid solid source algorithm.<module>.<port>;`
        if not section['open'] < match.start() < section['end']:
            hits.setdefault('(model output)', []).append((match.start(), match.end()))
    return hits


# ------------------------------------------------------------------ library knowledge
def _library_signature(root: Path) -> tuple:
    """A digest of (relative path, size, modified time) of every .mt file. The file count and newest time used before missed a rename
    or a move (same count, and a rename keeps the time), so the class lists kept the old name. About as fast: 25 ms for 900 files.
    Hidden folders count too, because compile_catalog reads them (workspace_cache.library_files skips them)."""
    import hashlib
    import os
    digest, count, base = hashlib.sha256(), 0, str(root)
    for folder, folders, files in os.walk(base):
        folders.sort()
        for name in sorted(files):
            if not name.endswith('.mt'):
                continue
            path = os.path.join(folder, name)
            try:
                stat = os.stat(path)
            except OSError:     # deleted while we walked; the next call sees the library without it
                continue
            count += 1
            digest.update(f'{os.path.relpath(path, base)}|{stat.st_size}|{stat.st_mtime_ns}\n'.encode())
    return (count, digest.hexdigest())


@lru_cache(maxsize=4)
def _catalog(root: str, signature: tuple) -> dict:
    return compile_catalog(Path(root))


# After a Save every open file asks for the class lists at once; without a lock each request missed the cache and compiled the catalog itself.
_catalog_lock = threading.RLock()


def _library_key(root: Path) -> tuple[str, tuple]:
    return str(Path(root).resolve()), _library_signature(root)


def _current_catalog(root: Path) -> dict:
    key = _library_key(root)
    with _catalog_lock:
        return _catalog(*key)


def _method(root: Path, class_name: str) -> dict:
    catalog = _current_catalog(root)
    if '.Variant_' in class_name:
        from mtstudio.language.mt_composites import method_class
        return _interface(method_class(catalog, class_name))
    for method in catalog['methods']:
        if method.get('qualified_class') == class_name:
            return _interface(method)
    near = sorted({m['qualified_class'] for m in catalog['methods'] if m.get('qualified_class') and class_name.split('.')[-1].lower() in m['qualified_class'].lower()})[:5]
    raise ValueError(f"Unknown MT class '{class_name}'" + (f'. Did you mean: {", ".join(near)}?' if near else ''))


def _interface(method: dict) -> dict:
    """The class as its users see it: its outputs, then the ports MT adds to it, such as an assembly's `parts` (HA-07,
    mtstudio/language/mt_assembly_parts.py), marked `generated`. The catalog's own record is left as it is."""
    generated = (method.get('method_signature') or {}).get('generated_outputs')
    if not generated:
        return method
    return {**method, 'outputs': [*method.get('outputs', []), *({'name': port['name'], 'type': port['type'], 'generated': port['generated'],
                                                                   'members': list(port['members'])} for port in generated)]}


def _shown_port(method: dict) -> dict | None:
    """The one result of a class that insert draws: its one shown output, or for an assembly with several, its `parts` port (the generated
    one, or the author's own `output List<Solid> parts`, which wins), so a sub-assembly is one output line and moves as one unit (HA-07).
    None when there is no single result to show."""
    outputs = method.get('outputs', [])
    produced = [o for o in outputs if o['type'] in SHOWN_TYPES and not o.get('generated')]
    if len(produced) == 1:
        return produced[0]
    if len(produced) > 1 and (method.get('method_signature') or {}).get('assembly'):
        return next((o for o in outputs if o['name'] == 'parts' and o['type'] == 'List<Solid>'), None)
    return None


def _domain(domain) -> dict | None:
    if isinstance(domain, dict) and domain.get('kind') == 'call' and domain.get('name') == 'specNames':   # a drop-down of the names in a spec pack
        args = domain.get('arguments') or []
        if args and all(a.get('kind') == 'string' for a in args):
            from mtstudio.kernel.geometry_pipes import spec_names
            try:
                return {'options': spec_names(args[0]['value'], len(args) == 2)}
            except (ValueError, OSError):
                return None
    items = domain.get('items') if isinstance(domain, dict) and domain.get('kind') == 'list' else None
    if items and all(i.get('kind') == 'string' for i in items):   # `domain ["top","bottom"]`: a choice, shown as a drop-down
        return {'options': [i['value'] for i in items]}
    def signed(item):   # a number, or a number with a minus sign in front (`-1000 m` is read as a unary operator)
        if item.get('kind') == 'unary' and item.get('operator') == '-' and isinstance(item.get('operand'), dict) and item['operand'].get('kind') == 'number':
            return {**item['operand'], 'value': -item['operand']['value']}
        return item
    items = [signed(i) for i in items] if items else items
    if items and len(items) == 2 and all(i.get('kind') == 'number' for i in items):
        return {'min': f"{items[0]['value']:g} {items[0].get('unit') or ''}".strip(), 'max': f"{items[1]['value']:g} {items[1].get('unit') or ''}".strip()}
    return None


def _place_ports(method: dict) -> set:
    """placeDx, placeDy, placeDz, placeAngle: bindings every module that makes a solid takes without declaring them (mtstudio/language/mt_place.py,
    audit AS-014): they move its solids after it runs. Empty for a class with no Solid or List<Solid> output."""
    from mtstudio.language import mt_place
    return set(mt_place.PORTS) if mt_place.placeable(method) else set()


def _no_input(class_name: str, port: str, known, module: str = '') -> str:
    from mtstudio.language import mt_place
    if mt_place.is_place_port(port):
        return mt_place.refusal(module or class_name.rsplit('.', 1)[-1], class_name, port)
    return f"{class_name} has no input '{port}'. Inputs: {', '.join(known)}"


def _geometry_inputs(method: dict) -> list[dict]:
    """Inputs declared as `input Point startPoint cardinality [1, 1];`. They are bound with `name.port = expression;` like value
    inputs but are not configuration parameters, so they are listed apart and are always required."""
    seen = {p['name'] for p in method.get('parameters', [])}
    return [{'name': row['name'], 'type': row['type'], 'default': None, 'required': True, 'domain': None, 'geometry': True}
            for row in (method.get('method_signature') or {}).get('geometry_inputs', []) if row['name'] not in seen]


def describe_module(root: Path, class_name: str) -> dict:
    method = _method(root, class_name)
    component = method.get('source_path', '').startswith('User Library/') and any(o['type'] in ('Solid', 'List<Solid>') for o in method.get('outputs', []))
    configurations = []
    if component:
        from mtstudio.studio.studio_configurations import configurations_of
        configurations = [row['name'] for row in configurations_of((root / method['source_path']).read_text(encoding='utf-8-sig'))['configurations']]
    return {
        'class': class_name, 'summary': method.get('summary', ''),
        'component': component, 'configurations': configurations,
        'parameters': [{'name': p['name'], 'type': p['type'], 'default': p.get('default'), 'required': bool(p.get('required')),
                        'domain': _domain(p.get('domain')), **({'unless': p['unless']} if p.get('unless') else {})} for p in method.get('parameters', [])] + _geometry_inputs(method),
        # the generated parts port is marked, and shown names the one result insert draws (_shown_port): the panel's "Show in the 3D view"
        # follows it, so a sub-assembly of several parts is shown when inserted (HA-07 live check 2026-12-08)
        'outputs': [{'name': o['name'], 'type': o['type'], **({'generated': o['generated']} if o.get('generated') else {})} for o in method.get('outputs', [])],
        'shown': (_shown_port(method) or {}).get('name'),
    }


def part_bounds(root: Path, class_name: str) -> dict:
    """The box a part of the library fills when it builds with its defaults ([xmin, ymin, zmin, xmax, ymax, zmax], metres, in its own
    coordinates), or None when it makes no solid. An assembly's Insert places a new part beside what is there with it: the offset was
    worked out from the assembly's extent alone, so a cup drawn round its axis landed 40 mm inside a box (hands-on HA-09, 2026-12-08)."""
    from mtstudio.studio.studio_library_workspace import _evaluate_library_workspace
    method = _method(root, class_name)
    relative = method.get('source_path') or ''
    if not relative:
        return {'class': class_name, 'bounds': None}
    meshes = (_evaluate_library_workspace(root, {'source_path': relative}).get('wireframe') or {}).get('meshes') or []
    boxes = [mesh['bounds'] for mesh in meshes if isinstance(mesh.get('bounds'), (list, tuple)) and len(mesh['bounds']) == 6]
    if not boxes:
        return {'class': class_name, 'bounds': None}
    return {'class': class_name, 'bounds': [min(box[i] for box in boxes) for i in range(3)] + [max(box[i] for box in boxes) for i in range(3, 6)]}


# ------------------------------------------------------------------ read commands
def list_modules(source: str) -> list[dict]:
    rows = _rows(source)
    exposed = _exposed_names(source)
    modules = [{'name': name, 'class': row['class'], 'line': row['line'], 'suppressed': False, 'exposed': name in exposed,
                'bindings': {port: source[start:end] for port, (start, end) in row['binding_spans'].items()}} for name, row in rows.items()]
    for name, blocks in _suppressed(source).items():
        modules.append({'name': name, 'class': None, 'line': source.count('\n', 0, blocks[0].start()) + 1, 'suppressed': True, 'bindings': {}})
    return sorted(modules, key=lambda row: row['line'])


# ------------------------------------------------------------------ write commands
# The word a new module is named after (extrude1, fillet1, hole1): what a CAD browser calls the feature, not the class
# (extrude_closed_profile1, fillet_edges1, hole_wizard1). Only new modules get these names; nothing already in a file is renamed.
SHORT_NAMES = {
    'extrude': ('Extrude', 'ExtrudeClosedProfile', 'ExtrudeDrafted', 'ExtrudeSymmetric', 'ExtrudeThin', 'ExtrudeToFace', 'ExtrudeToPlane', 'ExtrudeTwoSides', 'ExtrudedProfile'),
    'cut': ('ExtrudeCut', 'ExtrudeCutThroughAll', 'CutToFace', 'RevolveCut'),
    'revolve': ('RevolveProfile',),
    'hole': ('HoleWizard', 'HoleSolid'),
    'fillet': ('FilletEdges', 'FilletEdgesVariable'),
    'chamfer': ('ChamferEdges', 'ChamferEdgesAngle', 'ChamferEdgesTwoDistances'),
    'shell': ('ShellSolid',),
    'draft': ('DraftFaces',),
    'mirror': ('MirrorSolid', 'MirrorFeature', 'MirrorFeatures'),
    'pattern': ('LinearPattern', 'CircularPattern', 'PatternOnPath', 'LinearFeaturePattern', 'CircularFeaturePattern'),
    'loft': ('LoftSolid', 'LoftSketches', 'GuidedLoft'),
    'pipe': ('PipeAlongCurve',),
    'union': ('BooleanUnion',),
    'difference': ('BooleanDifference',),
    'intersection': ('BooleanIntersection',),
    'move': ('TranslateSolid',),
    'rotate': ('RotateSolid',),
    'scale': ('ScaleSolid', 'ScaleSolids'),
    'split': ('SplitSolid',),
    'plane': ('PlaneOnFace', 'OffsetPlane', 'AnglePlane', 'PlaneThroughPoint', 'PlaneThroughPointNormal'),
    'point': ('PointXYZ',),
    'rectangle': ('RectangleProfile',),
    'circle': ('CircleProfile',),
    'flange': ('BaseFlange', 'EdgeFlange', 'MiterFlange', 'SheetMetalFlange'),
    'bend': ('SketchedBend',),
    'weld': ('WeldBead', 'WeldAtContact', 'ContactWeldBead', 'IntermittentWeld', 'WeldBeadAtFaces', 'IntermittentWeldAtFaces'),
    'member': ('StructuralMember', 'FrameMember'),
    'material': ('AssignMaterial',),
    'sketch3d': ('Sketch3D',),
}
_SHORT_BY_CLASS = {cls: word for word, classes in SHORT_NAMES.items() for cls in classes}


def _short_base(class_name: str) -> str:
    short = class_name.split('<')[0].split('.')[-1]
    return _SHORT_BY_CLASS.get(short) or re.sub(r'(?<!^)(?=[A-Z])', '_', short).lower().replace('__', '_')


def _unique(source: str, wanted: str | None, class_name: str) -> str:
    taken = set(_rows(source)) | set(_suppressed(source))
    if wanted:
        from mtstudio.language.mt_names import name_problem
        problem = name_problem(wanted, 'name')
        if problem:
            raise ValueError(problem + ' (use letters, digits and underscores, not starting with a digit)')
        if wanted in taken:
            raise ValueError(f"A module named '{wanted}' already exists")
        return wanted
    base = _short_base(class_name)
    index = 1
    # extrude_1, fillet_2: the number apart, so the name reads (and searches) as its words; `_` is the one separator an MT name may have
    # (`.` is a path, `-` and `/` are arithmetic, `=` a binding). Names already in a model keep their spelling.
    while f'{base}_{index}' in taken:
        index += 1
    return f'{base}_{index}'



# Results drawn in 3D: solids (a list of them too: a pattern, a split) and surfaces. A surface that is not a model output was built but never
# shown, so an Extrude surface or Fill surface stayed invisible until something thickened it.
SHOWN_TYPES = ('Solid', 'List<Solid>', 'Surface')
OUTPUT_LINE = re.compile(r'(output\s+(List<Solid>|\w+)\s+(\w+)\s+source\s+algorithm\.)(\w+)\.(\w+)(\s*;)')


# Modules whose `solid` input is only a body to stop at or measure from, not one they change: Extrude up to a body or a face makes a new body
# beside it. Reading it must not take it off the model's outputs (found in a browser pass: the body the extrusion stopped at vanished).
# Solid inputs a class only reads (to find a face on), so inserting it does not take the model's output over: a gusset is a part of its own,
# drawn beside the column it braces, not in its place
REFERENCE_SOLID_PORTS = {'Geometry.Solids.ExtrudeToBody': {'solid'}, 'Geometry.Solids.ExtrudeToFace': {'solid'}, 'Geometry.Solids.Extrude': {'upTo'},   # Audit PF-001: the body an end stops at
                         'Geometry.Weldments.GussetAtFaces': {'solid', 'other'},
                         # a mate or joint moves its part onto the parent: the parent (and the part a Mate many pick lies on) is only read, so it stays drawn
                         **{name: {'parent', 'fromSolid'} for name in ('Geometry.Assembly.MateSolid', 'Geometry.Assembly.MateSolids', 'Geometry.Joints.MateFaces',
                                                                       'Geometry.Joints.Constrain', 'Geometry.Joints.RigidJoint', 'Geometry.Joints.RevoluteJoint',
                                                                       'Geometry.Joints.SliderJoint', 'Geometry.Joints.CylindricalJoint', 'Geometry.Joints.BallJoint',
                                                                       'Geometry.Joints.PlanarJoint', 'Geometry.Joints.PinSlotJoint')},
                         # a weld only reads the bodies it stops at (avoid: the gussets in the corner), so they stay drawn
                         'Geometry.Weldments.WeldBeadAtFaces': {'solid', 'other', 'avoid'}, 'Geometry.Weldments.IntermittentWeldAtFaces': {'solid', 'other', 'avoid'},
                         # the body an axis was clicked on (axisAt): a pin made in a plate's hole or a part turned about a shaft leaves the plate or shaft drawn
                         **{name: {'axisSolid'} for name in ('Geometry.Solids.Cylinder', 'Geometry.Solids.Cone', 'Geometry.Operations.RotateSolid',
                                                             'Geometry.Operations.CircularPattern', 'Geometry.Operations.CircularFeaturePattern',
                                                             'Geometry.Solids.RectBeam', 'Geometry.Solids.Coil', 'Geometry.Operations.RevolveCut',
                                                             'Geometry.Operations.FeatureRevolve', 'Geometry.Operations.RevolvedRib', 'Geometry.Surfaces.RevolveSurface',
                                                             'Geometry.Joints.AsBuiltJoint', 'Geometry.Joints.GearCoupling', 'Geometry.Joints.ScrewJoint',
                                                             'Geometry.Joints.RackPinion', 'Geometry.Joints.CamFollower', 'Geometry.Hardware.StandardPart',
                                                             'Geometry.Hardware.IsoFastenerStack', 'Geometry.Hardware.IsoScrew', 'Geometry.Hardware.IsoHexBolt',
                                                             'Geometry.Hardware.IsoNut', 'Geometry.Hardware.IsoWasher', 'Geometry.Hardware.IsoThreadedRod',
                                                             'Geometry.Hardware.FastenerPart', 'Geometry.Planes.PerpendicularPlane', 'Geometry.Curves.SpunProfile',
                                                             'Geometry.Operations.PlaceSolid', 'Geometry.Joints.RotateJoint')}}


def _consumed_results(found, name, method, bindings):
    outputs = method.get('outputs', [])
    if len(outputs) != 1:
        return []
    types = {outputs[0]['type']}
    if method.get('qualified_class') == 'Geometry.Operations.ScaleSolids':
        types.add('Solid')
    if types & {'Solid', 'List<Solid>'}:
        types.add('Surface')        # a solid made from a shown surface (Thicken, Close) takes its place: the surface is not drawn inside it
    # axisSolid is only ever the body an axis was clicked on, whatever the tool (a Torus round a shaft, a pattern along a plate's edge): never consumed
    reference = REFERENCE_SOLID_PORTS.get(method.get('qualified_class'), set()) | {'axisSolid'}
    read = [value for port, value in bindings.items() if port not in reference]
    return [m for m in found if m.group(2) in types and m.group(4) != name and
            any(re.search(r'(?<![\w.])' + re.escape(m.group(4) + '.' + m.group(5)) + r'\b', str(value))
                for value in read)]


def _retarget_output(source: str, name: str, method: dict, bindings: dict) -> tuple[str, bool]:
    """The preview shows only what the model's `output`s point at. When the new module reads a result that is a model output and makes
    a value of the same type, it consumes that result: the first such output moves to the new module, so the edit is visible, and any
    other output it consumes is dropped, so a solid used by a later feature is not drawn on top of the result."""
    section = next((row for row in sections(source) if row['name'] == 'methodSignature'), None)
    if not section:
        return source, False
    found = list(OUTPUT_LINE.finditer(mask(source), section['open'], section['end']))
    consumed = _consumed_results(found, name, method, bindings)
    if not consumed:
        return source, False
    first, others = consumed[0], consumed[1:]
    output = method['outputs'][0]
    edits = [(first.start(4), first.end(5), f'{name}.{output["name"]}')]
    if first.group(2) != output['type']:
        edits.append((first.start(2), first.end(2), output['type']))
    edits += [(*_line_cut(source, other.start(), other.end()), '') for other in others]
    return _apply(source, edits), True


def _consume_outputs(source: str, name: str, method: dict, bindings: dict) -> tuple[str, str]:
    """An edit that makes a module read another shown result (a union given more tools, a cut given a new tool body) consumes it, as an
    insert does: if the module is shown already, the results it now reads stop being drawn on their own; if it is not, the first one moves
    to it. Without this, a body added to a union's `tools` stayed drawn and counted beside the union."""
    if not bindings:
        return source, ''
    if name not in _exposed_names(source):
        changed, moved = _retarget_output(source, name, method, bindings)
        return changed, (' (now the model output)' if moved else '')
    section = next((row for row in sections(source) if row['name'] == 'methodSignature'), None)
    if not section:
        return source, ''
    consumed = _consumed_results(OUTPUT_LINE.finditer(mask(source), section['open'], section['end']), name, method, bindings)
    if not consumed:
        return source, ''
    return _apply(source, [(*_line_cut(source, m.start(), m.end()), '') for m in consumed]), ' (the results it now uses are no longer drawn on their own)'


def _exposed_names(source: str) -> set[str]:
    """The modules that have a result declared as a model output (`output Solid x source algorithm.<module>.<port>;`): the ones drawn in 3D."""
    section = next((row for row in sections(source) if row['name'] == 'methodSignature'), None)
    if not section:
        return set()
    return {found.group(4) for found in OUTPUT_LINE.finditer(mask(source), section['open'], section['end'])}


def _unexpose_output(source: str, name: str) -> str:
    """Take the module's result out of the model outputs, so it is no longer drawn: its lines are cut, nothing else changes."""
    section = next((row for row in sections(source) if row['name'] == 'methodSignature'), None)
    if not section:
        return source
    lines = [found for found in OUTPUT_LINE.finditer(mask(source), section['open'], section['end']) if found.group(4) == name]
    return _apply(source, [(*_line_cut(source, line.start(), line.end()), '') for line in lines])


_EMPTY_PARTS_OUTPUT = re.compile(r'\n[ \t]*output List<Solid> parts source algorithm\.parts;[^\n]*')
_EMPTY_PARTS_LET = re.compile(r'\n[ \t]*let List<Solid> parts = \[\];[^\n]*')


def _drop_empty_parts(source: str) -> str:
    """The New file Assembly starter's empty `parts` list, once a part is in: every inserted part is an output of its own (and a mate turns
    that output to the moved body), so the empty list stayed an output that never held anything. A list someone filled is kept."""
    if len(_EMPTY_PARTS_LET.findall(source)) != 1 or len(_EMPTY_PARTS_OUTPUT.findall(source)) != 1:
        return source
    rest = re.sub(r'//[^\n]*', '', _EMPTY_PARTS_LET.sub('', _EMPTY_PARTS_OUTPUT.sub('', source)))
    if re.search(r'[=,(\[+]\s*parts\b|\bparts\s*[\[.+]', rest):
        return source        # something reads the list
    return _EMPTY_PARTS_LET.sub('', _EMPTY_PARTS_OUTPUT.sub('', source, count=1), count=1)


def _expose_output(source: str, name: str, method: dict) -> tuple[str, bool]:
    """A solid or surface only shows in 3D when it is a model output. Add `output Solid <name> source algorithm.<name>.<port>;` after the
    model's last output, with a name no other output has. A sub-assembly shows through its `parts` port (_shown_port)."""
    produced = _shown_port(method)
    section = next((row for row in sections(source) if row['name'] == 'methodSignature'), None)
    if not section or not produced:
        return source, False
    masked = mask(source)
    outputs = [m for m in re.finditer(r'\boutput\b[^;]*;', masked[:section['end']]) if m.start() > section['open']]
    if not outputs:
        return source, False
    taken = {found.group(1) for found in (re.search(r'\boutput\s+[\w<>, ]+?\s+(\w+)\s*(?:source\b|;)', m.group(0)) for m in outputs) if found}
    label, count = name, 2
    while label in taken:
        label, count = f'{name}{count}', count + 1
    last = outputs[-1]
    indent = source[source.rfind('\n', 0, last.start()) + 1:last.start()]
    line = f'output {produced["type"]} {label} source algorithm.{name}.{produced["name"]};'
    return source[:last.end()] + '\n' + indent + line + source[last.end():], True


# ------------------------------------------------------------------ the built-in origin
ORIGIN_NAME = re.compile(r'^\s*Origin\.(O|X|Y|Z|XY|XZ|YZ)\s*$', re.IGNORECASE)
ZERO_LENGTH = re.compile(r'^\s*0(?:\.0*)?\s*(?:m|mm|cm|in|ft)?\s*$')
AXIS_END = {'X': ('1 m', '0 m', '0 m'), 'Y': ('0 m', '1 m', '0 m'), 'Z': ('0 m', '0 m', '1 m')}


def _free_name(source: str, base: str) -> str:
    taken = set(_rows(source)) | set(_suppressed(source))
    name, count = base, 2
    while name in taken:
        name, count = f'{base}_{count}', count + 1
    return name


def _origin_point(root: Path, source: str) -> tuple[str, str]:
    """The expression for the origin point O: a PointXYZ already at (0, 0, 0), or a new one called ``origin``."""
    for name, row in _rows(source).items():
        spans = row['binding_spans']
        if row['class'] == 'Geometry.Points.PointXYZ' and all(axis in spans and ZERO_LENGTH.match(source[slice(*spans[axis])]) for axis in 'xyz'):
            return source, f'{name}.point'
    source, _, extra = insert_module(root, source, {'class': 'Geometry.Points.PointXYZ', 'name': _free_name(source, 'origin'), 'bindings': {'x': '0 m', 'y': '0 m', 'z': '0 m'}})
    return source, f"{extra['name']}.point"


def _origin_axis(root: Path, source: str, letter: str) -> tuple[str, str]:
    """The expression for the X, Y or Z axis: a 1 m line from O, kept as ``x_axis`` (with its end point) and reused afterwards."""
    name = f'{letter.lower()}_axis'
    row = _rows(source).get(name)
    if row and row['class'] == 'Geometry.Curves.TwoPointLine':
        return source, f'{name}.line'
    source, start = _origin_point(root, source)
    source, _, end = insert_module(root, source, {'class': 'Geometry.Points.PointXYZ', 'name': _free_name(source, f'{name}_end'), 'bindings': dict(zip('xyz', AXIS_END[letter]))})
    source, _, line = insert_module(root, source, {'class': 'Geometry.Curves.TwoPointLine', 'name': name,
                                                   'bindings': {'startPoint': start, 'endPoint': f"{end['name']}.point"}})
    return source, f"{line['name']}.line"


NUMBER = r'(-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)'
PICK = re.compile(r'Pick\(\s*' + NUMBER + r'\s*,\s*' + NUMBER + r'\s*,\s*' + NUMBER + r'(?:\s*,\s*' + NUMBER + r'\s*,\s*' + NUMBER + r'\s*,\s*' + NUMBER + r')?(\s*,\s*"[^"]*")?\s*\)')     # and the face's name (audit AS-010)


def _mm(metres: float) -> str:
    return f'{round(float(metres) * 1000, 6) + 0.0:g} mm'


def _inline_pick(x: str, y: str, z: str, dx: str | None = None, dy: str | None = None, dz: str | None = None, named: str = '') -> str:
    """A point picked in the 3D view (metres) as the expression written where it is used: ``Pick(40 mm, 10 mm, 6 mm)``, or with the way the face or edge
    pointed there, ``Pick(40 mm, 10 mm, 6 mm, 0, 0, 1)`` (so the kernel can tell which of several faces or edges that meet at the point was clicked)."""
    parts = [_mm(x), _mm(y), _mm(z)]
    if dx is not None:
        parts += [f'{round(float(value), 4) + 0.0:g}' for value in (dx, dy, dz)]
    return f"Pick({', '.join(parts)}{named})"


def resolve_picks(root: Path, source: str, bindings: dict) -> tuple[str, dict]:
    """``Pick(0.02, 0, 0.01)`` (metres) anywhere in a binding is a point clicked in the 3D view. It stays in the MT as ``Pick(20 mm, 0 mm, 10 mm)``, with the
    values in the unit the model reads in, so a face or edge can be named by clicking it without a helper module (one line instead of seven)."""
    resolved = dict(bindings)
    for port, text in bindings.items():
        if text is None or 'Pick(' not in str(text):
            continue
        resolved[port] = PICK.sub(lambda found: _inline_pick(*[group for group in found.groups()[:6] if group is not None], named=found.group(7) or ''), str(text))
    return source, resolved


def resolve_origin(root: Path, source: str, bindings: dict) -> tuple[str, dict]:
    """``Origin.O``, ``Origin.X``/``Y``/``Z`` and ``Origin.XY``/``XZ``/``YZ`` as a binding mean the model's built-in origin point,
    axes and planes, the ones the Browser lists. The module behind each is added the first time it is used, so a new file
    needs no helper modules and the MT text still holds plain references (``plane_xy.plane``), never the placeholder."""
    resolved = dict(bindings)
    for port, text in bindings.items():
        found = ORIGIN_NAME.match(str(text)) if text is not None else None
        if not found:
            continue
        item = found[1].upper()
        if item == 'O':
            source, resolved[port] = _origin_point(root, source)
        elif item in AXIS_END:
            source, resolved[port] = _origin_axis(root, source, item)
        else:
            source, resolved[port] = _sketch_plane(root, source, {'orientation': item})
    from mtstudio.studio.port_refs import resolve_ports   # a port marker clicked in 3D: PortOn(part.solid, "outlet") becomes a Port in module (tool guide batch D)
    source, resolved = resolve_ports(root, source, resolved)
    return resolve_picks(root, source, resolved)


# ------------------------------------------------------------------ series: one module for a chain of the same operation
SERIES = {'HoleAtPoints': ('solid', 'at')}   # class -> (the solid it works on, the list it repeats over)


def _binding_text(source: str, row: dict, port: str) -> str | None:
    span = row['binding_spans'].get(port)
    return source[span[0]:span[1]].strip() if span else None


def _list_items(text: str | None) -> list[str] | None:
    """The entries of a list literal ``[a, b]`` (or the one entry of a lone ``Pick(...)``), split at the top level; None for anything else (a name, a call)."""
    if text is None:
        return None
    text = text.strip()
    if not text.startswith('['):
        return [text] if re.match(r'^Pick\s*\(', text) and text.endswith(')') and text.count('(') == text.count(')') else None
    if not text.endswith(']'):
        return None
    inner, items, depth, current = text[1:-1], [], 0, ''
    for char in inner:
        if char in '([{':
            depth += 1
        elif char in ')]}':
            depth -= 1
        if char == ',' and depth == 0:
            items.append(current.strip())
            current = ''
        else:
            current += char
    if current.strip():
        items.append(current.strip())
    return items if depth == 0 and all(items) else None


def _series_of(row: dict) -> tuple[str, str] | None:
    return SERIES.get(row['class'].split('<')[0].split('.')[-1])


def _squeeze(text: str | None) -> str:
    return re.sub(r'\s+', '', text or '')


def _same_settings(source: str, one: dict, other: dict, skip: tuple[str, str]) -> bool:
    ports = (set(one['binding_spans']) | set(other['binding_spans'])) - set(skip)
    return all(_squeeze(_binding_text(source, one, port)) == _squeeze(_binding_text(source, other, port)) for port in ports)


def _joins(source: str, rows: dict, before: str, after: str) -> bool:
    """True when ``after`` drills into what ``before`` made, they share every other setting, and nothing else reads ``before``."""
    one, two = rows[before], rows[after]
    series = _series_of(one)
    if not series or one['class'] != two['class']:
        return False
    if _squeeze(_binding_text(source, two, series[0])) != f'{before}.{series[0]}':
        return False
    if set(_references(source, before, rows)) != {after} or _suppressed_readers(source, r'(?<![\w.])' + re.escape(before) + r'\.\w+', skip=before):
        return False
    if _list_items(_binding_text(source, one, series[1])) is None or _list_items(_binding_text(source, two, series[1])) is None:
        return False
    return _same_settings(source, one, two, series)


def _chains(source: str) -> list[list[str]]:
    rows = _rows(source)
    follows = {name: next((other for other in rows if other != name and _joins(source, rows, name, other)), None) for name in rows}
    starts = [name for name in rows if follows[name] and not any(follows[other] == name for other in rows)]
    chains = []
    for start in starts:
        chain = [start]
        while follows[chain[-1]]:
            chain.append(follows[chain[-1]])
        chains.append(chain)
    return chains


def _list_literal(items: list[str], indent: str) -> str:
    one = '[' + ', '.join(items) + ']'
    return one if len(one) <= 100 else _list_text(items, indent)


def merge_series(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    """Fold a chain of one operation (hole1.solid feeds hole2 feeds hole3, same size) into a single module over all the points. The last module of the chain
    stays, so whatever reads it keeps working. ``name`` limits it to the chain holding that module; without it every chain in the file is merged."""
    chains = _chains(source)
    if params.get('name'):
        chains = [chain for chain in chains if params['name'] in chain]
    if not chains:
        raise ValueError('Nothing to merge: no chain of the same operation with identical settings, each feeding the next and read by nothing else')
    merged = 0
    for chain in chains:
        rows = _rows(source)
        solid, listed = _series_of(rows[chain[0]])
        items = [item for name in chain for item in _list_items(_binding_text(source, rows[name], listed))]
        last = chain[-1]
        indent = _indent(source, rows) + _binding_extra(source, rows, rows[last])
        source = edit_module(root, source, {'name': last, 'bindings': {solid: _binding_text(source, rows[chain[0]], solid), listed: _list_literal(items, indent)}})[0]
        for name in reversed(chain[:-1]):
            source = delete_module(root, source, {'name': name})[0]
        merged += len(chain) - 1
    return source, f'Merged {merged + len(chains)} modules into {len(chains)}', {'merged': merged}


def _join_series(root: Path, source: str, class_name: str, bindings: dict) -> tuple[str, str, dict] | None:
    """A new holes module that drills into the output of an identical one is added to that one instead: its points join the existing list."""
    series = SERIES.get(class_name.split('<')[0].split('.')[-1])
    found = re.match(r'^\s*(\w+)\.' + re.escape(series[0]) + r'\s*$', str(bindings.get(series[0], ''))) if series else None
    rows = _rows(source)
    if not found or found[1] not in rows or rows[found[1]]['class'] != class_name:
        return None
    row, listed = rows[found[1]], series[1]
    new_items, old_items = _list_items(str(bindings.get(listed, ''))), _list_items(_binding_text(source, row, listed))
    users = set(_references(source, found[1], rows)) - {'(model output)'}
    if new_items is None or old_items is None or users:
        return None
    for port in (set(bindings) | set(row['binding_spans'])) - set(series):
        if _squeeze(str(bindings.get(port) or '')) != _squeeze(_binding_text(source, row, port)):
            return None
    indent = _indent(source, rows) + _binding_extra(source, rows, row)
    changed = edit_module(root, source, {'name': found[1], 'bindings': {listed: _list_literal(old_items + new_items, indent)}})[0]
    return changed, f'Added {len(new_items)} point{"s" if len(new_items) != 1 else ""} to {found[1]}', {'name': found[1], 'output_moved': False, 'output_added': False, 'joined': True}


POINT_CLASSES = {'PointXYZ': 'xyz', 'DirectedPoint': 'xyzd'}
LITERAL = re.compile(r'^-?\d+(?:\.\d+)?(?:[eE]-?\d+)?(?:\s*(?:m|mm|cm|in|ft))?$')


def inline_picks(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    """Older files hold a picked point as a module of its own (seven lines: ``module Geometry.Points.DirectedPoint pick_17;`` and six values). When such a point
    is plain numbers and only one thing reads it, it moves to where it is used as ``Pick(139.934 mm, -119.934 mm, -1.49 mm, -0.2847, 0.2847, 0.9154)`` and
    the module goes. ``name`` limits it to that one module; without it every such point is moved."""
    changed = 0
    for name in list(_rows(source)):
        if params.get('name') and params['name'] != name:
            continue
        rows = _rows(source)
        row = rows.get(name)
        kind = POINT_CLASSES.get(row['class'].split('.')[-1]) if row else None
        if not kind or not set(row['binding_spans']) <= {'x', 'y', 'z', 'dx', 'dy', 'dz'}:
            continue
        values = {port: _binding_text(source, row, port) for port in row['binding_spans']}
        if any(not LITERAL.match(text or '') for text in values.values()) or not all(port in values for port in 'xyz'):
            continue
        users = _references(source, name, rows)
        hits = [span for spans in users.values() for span in spans]
        if len(hits) != 1 or '(model output)' in users or '(other statement)' in users or _suppressed_readers(source, r'(?<![\w.])' + re.escape(name) + r'\.\w+', skip=name):
            continue
        start, end = hits[0]
        if source[start:end] != f'{name}.point':
            continue
        direction = [values.get(port, default) for port, default in (('dx', '0'), ('dy', '0'), ('dz', '1'))] if kind == 'xyzd' else []
        pick = 'Pick(' + ', '.join([values['x'], values['y'], values['z'], *direction]) + ')'
        source = delete_module(root, source[:start] + pick + source[end:], {'name': name})[0]
        changed += 1
    if not changed:
        raise ValueError('No picked point to move: a point module of plain numbers that exactly one other module reads')
    return source, f'Moved {changed} picked point{"s" if changed != 1 else ""} to where {"it is" if changed == 1 else "they are"} used', {'moved': changed}


PICK_CALL = re.compile(r'Pick\s*\(([^()]*)\)')


def _module_lines(source: str, row: dict, class_name: str, name: str, bindings: dict) -> str:
    """The text of a module and its bindings, written the way the module ``row`` is (same indent, nested or flat bindings), ending in a line break."""
    start = row['span'][0]
    indent = _line_start(source, start)
    extra = _binding_extra(source, _rows(source), row)
    return ''.join([f'{indent}module {class_name} {name};\n'] + [f'{indent}{extra}{name}.{port} = {text};\n' for port, text in bindings.items()])


def _line_begin(source: str, offset: int) -> int:
    return source.rfind('\n', 0, offset) + 1


def _expand_series(source: str, params: dict) -> tuple[str, int]:
    changed = 0
    for name in list(_rows(source)):
        rows = _rows(source)
        row = rows.get(name)
        series = _series_of(row) if row else None
        if not series or (params.get('name') and params['name'] != name):
            continue
        solid, listed = series
        items = _list_items(_binding_text(source, row, listed))
        if not items or len(items) < 2:
            continue
        taken = set(rows) | set(_suppressed(source))
        names = []
        for index in range(len(items) - 1):
            number = index + 1
            while f'{name}_{number}' in taken:
                number += 1
            taken.add(f'{name}_{number}')
            names.append(f'{name}_{number}')
        others = {port: _binding_text(source, row, port) for port in row['binding_spans'] if port not in series}
        text, feed = '', _binding_text(source, row, solid)
        for made, item in zip(names, items):
            text += _module_lines(source, row, row['class'], made, {solid: feed, listed: f'[{item}]', **others})
            feed = f'{made}.{solid}'
        begin = _line_begin(source, row['span'][0])
        source = _apply(source, [(begin, begin, text), (*row['binding_spans'][solid], feed), (*row['binding_spans'][listed], f'[{items[-1]}]')])
        changed += len(names)
    return source, changed


def _expand_picks(source: str, params: dict) -> tuple[str, int]:
    changed = 0
    while True:
        rows = _rows(source)
        found = None
        for name, row in rows.items():
            if params.get('name') and params['name'] != name:
                continue
            for port, (start, end) in row['binding_spans'].items():
                match = PICK_CALL.search(source[start:end])
                if match:
                    found = (name, row, start + match.start(), start + match.end(), match.group(1))
                    break
            if found:
                break
        if not found:
            return source, changed
        name, row, start, end, inside = found
        values = [part.strip() for part in inside.split(',')]
        if len(values) not in (3, 6):
            raise ValueError(f'A Pick needs three coordinates, or three and a direction: Pick({inside})')
        values[:3] = [value if re.search(r'[A-Za-z]', value) else f'{value} m' for value in values[:3]]   # a plain number in a Pick is metres
        taken = set(rows) | set(_suppressed(source))
        number = 1
        while f'pick_{number}' in taken:
            number += 1
        made = f'pick_{number}'
        ports = ['x', 'y', 'z', 'dx', 'dy', 'dz'][:len(values)]
        class_name = 'Geometry.Points.DirectedPoint' if len(values) == 6 else 'Geometry.Points.PointXYZ'
        begin = _line_begin(source, row['span'][0])
        source = _apply(source, [(begin, begin, _module_lines(source, row, class_name, made, dict(zip(ports, values)))), (start, end, f'{made}.point')])
        changed += 1


def expand_source(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    """The reverse of Tidy: a merged hole list becomes one module per point again, each fed by the one before, and every inline ``Pick(...)`` becomes a point
    module of its own (``pick_1``, with its values on separate lines) that is read as ``pick_1.point``. For editing a value by hand, or for tools that
    want every step to be a module. ``name`` limits it to one module."""
    source, series = _expand_series(source, params)
    source, picks = _expand_picks(source, params)
    source, values = expand_values(source) if not params.get('name') else (source, 0)
    if not series and not picks and not values:
        raise ValueError('Nothing to expand: no merged hole list, no inline Pick(...) and no "values configuration;"')
    parts = ([f'"values configuration;" written as {values} value lines'] if values else []) + ([f'{series} hole module{"s" if series != 1 else ""} split out'] if series else []) + ([f'{picks} pick{"s" if picks != 1 else ""} written as modules'] if picks else [])
    return source, '; '.join(parts), {'series': series, 'picks': picks}


VALUE_LINE = re.compile(r'(?m)^([ \t]*)value\s+([\w<>, ]+?)\s+(\w+)\s+source\s+configuration\.(\w+)(\s+optional)?\s*;[ \t]*\r?\n')
# a parameter declared `optional` (no default) is an optional input, written out as `value T x source configuration.x optional;`
OPTIONAL_PARAMETER = re.compile(r'(?m)(?:^|;)[ \t]*parameter\s+[\w<>, ]+?\s+(\w+)\s+(?:domain\s+\[[^\]]*\]\s+)?optional\s*;')
PARAMETER_LINE = re.compile(r'(?m)(?:^|;)[ \t]*parameter\s+([\w<>, ]+?)\s+(\w+)\b')   # several declarations may share a line
SHORT_VALUES = re.compile(r'(?m)^([ \t]*)values\s+configuration\s*;[ \t]*\r?\n')


def _signature_and_parameters(source: str):
    signature, configuration = _section(source, 'methodSignature'), _section(source, 'configuration')
    parameters = [(match[2], match[1].strip()) for match in PARAMETER_LINE.finditer(source[configuration['open'] + 1:configuration['end'] - 1])]
    return signature, parameters


def _optional_parameters(source: str) -> set[str]:
    configuration = _section(source, 'configuration')
    return set(OPTIONAL_PARAMETER.findall(source[configuration['open'] + 1:configuration['end'] - 1]))


def tidy_values(source: str) -> tuple[str, int]:
    """Replace the run of ``value <Type> x source configuration.x;`` lines that only repeat the parameters (1,990 of the library's 2,006 value lines do) with the
    one line ``values configuration;``. Only when no parameter is deliberately left out of the signature (the short form exposes every parameter that has no
    line of its own), and only for a run at the end of the value lines that is in the parameters' order, so the inputs keep their order."""
    try:
        signature, parameters = _signature_and_parameters(source)
    except ValueError:
        return source, 0
    body_start, body_end = signature['open'] + 1, signature['end'] - 1
    body = source[body_start:body_end]
    if SHORT_VALUES.search(body) or not parameters:
        return source, 0
    types, optional = dict(parameters), _optional_parameters(source)
    lines = [match for match in re.finditer(r'(?m)^[ \t]*value\s[^;]*;[ \t]*\r?\n', body)]
    simple = {match.start(): VALUE_LINE.match(body, match.start()) for match in lines}
    # a line folds only when the short form would mean the same: `optional` exactly when the parameter is declared optional (the short form
    # makes such a parameter an optional input, so a plain line of one is required on purpose and stays)
    simple = {start: match if match and bool(match[5]) == (match[3] in optional) else None for start, match in simple.items()}
    covered = {match[3] for match in simple.values() if match and match[3] == match[4] and types.get(match[3]) == match[2].strip()}
    if set(types) - covered:
        return source, 0                      # a parameter without its own line (kept out of the signature on purpose, or exposed under another name)
    suffix = []
    for match in reversed(lines):
        found = simple[match.start()]
        if not (found and found[3] == found[4] and types.get(found[3]) == found[2].strip()):
            break
        suffix.insert(0, (match, found[3]))
    order = [name for name, _ in parameters]
    while suffix and [name for _, name in suffix] != [name for name in order if name in {item[1] for item in suffix}]:
        suffix.pop(0)                         # the part that is not in the parameters' order stays as written
    if len(suffix) < 2:
        return source, 0
    removed = {name for _, name in suffix}
    if removed != set(types) - {match[3] for match in simple.values() if match and match[3] not in removed and match[3] == match[4]}:
        return source, 0
    first, last = suffix[0][0], suffix[-1][0]
    indent = re.match(r'[ \t]*', first.group(0))[0]
    newline = '\r\n' if first.group(0).endswith('\r\n') else '\n'
    start, end = body_start + first.start(), body_start + last.end()
    return source[:start] + f'{indent}values configuration;{newline}' + source[end:], len(suffix)


def expand_values(source: str) -> tuple[str, int]:
    """The reverse: ``values configuration;`` becomes one ``value`` line for each parameter that has none of its own, in the parameters' order."""
    try:
        signature, parameters = _signature_and_parameters(source)
    except ValueError:
        return source, 0
    body_start, body_end = signature['open'] + 1, signature['end'] - 1
    body = source[body_start:body_end]
    short = SHORT_VALUES.search(body)
    if not short:
        return source, 0
    named = set(re.findall(r'(?m)(?:^|;)[ \t]*(?:value|static)\s+[\w<>, ]+?\s+(\w+)\b', body))
    newline = '\r\n' if short.group(0).endswith('\r\n') else '\n'
    optional = _optional_parameters(source)
    lines = ''.join(f'{short[1]}value {kind} {name} source configuration.{name}{" optional" if name in optional else ""};{newline}'
                    for name, kind in parameters if name not in named)
    start, end = body_start + short.start(), body_start + short.end()
    # The parser puts the implied inputs after every value line written out, wherever the short form stands, so the lines go after the last one
    # (a joint with `values configuration;` first and `value Solid parent ... optional;` after it keeps parent as its first input).
    later = [match for match in re.finditer(r'(?m)^[ \t]*(?:value|static)\b[^\n]*\n', body) if match.start() >= short.end()]
    if later:
        insert = body_start + later[-1].end()
        return source[:start] + source[end:insert] + lines + source[insert:], len(lines.splitlines())
    return source[:start] + lines + source[end:], len(lines.splitlines())


def tidy_source(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    """Picked points inline first (so the hole lists are plain lists of picks), then identical hole chains merged: one change, one new source."""
    notes = []
    for step in (inline_picks, merge_series):
        try:
            source, note, _ = step(root, source, {})
            notes.append(note)
        except ValueError:
            pass
    source, folded = tidy_values(source)
    if folded:
        notes.append(f'{folded} value lines folded into "values configuration;"')
    if not notes:
        raise ValueError('Nothing to tidy: no old pick modules and no chains of identical holes')
    return source, '; '.join(notes), {}


def insert_module(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    if params.get('activeComponent'):
        return _insert_in_component(root, source, params)
    class_name = params['class']
    configuration = params.get('configuration')
    if configuration:
        class_name += '.Variant_' + configuration.encode('utf-8').hex()
    method = _method(root, class_name)
    rows = _rows(source)
    name = _unique(source, params.get('name'), params['class'])
    bindings = dict(params.get('bindings') or {})
    known = {p['name']: p for p in method.get('parameters', [])} | {p['name']: p for p in _geometry_inputs(method)}
    unknown = sorted(set(bindings) - set(known) - _place_ports(method))
    if unknown:
        raise ValueError(_no_input(class_name, unknown[0], known))
    if params.get('framePicks'):     # face picks named (audit AS-010, pick_names.py); picks on a moving parent go on the parent (audit AS-020, joint_frames.py)
        from mtstudio.studio.joint_frames import on_parent
        from mtstudio.studio.pick_names import named_picks
        bindings = named_picks(root, str(params['framePicks']), source, set(known), {}, bindings)
        bindings = on_parent(root, str(params['framePicks']), source, class_name, set(known), {}, bindings)
    before = source
    source, bindings = resolve_origin(root, source, bindings)
    if source != before:   # helper modules were added at the end, so the new module goes after them
        params = {key: value for key, value in params.items() if key != 'after'}
        name = _unique(source, params.get('name'), class_name)
    source, bindings = _lift_named_values(root, source, class_name, bindings)
    if params.get('driveParameter'):
        source, bindings = _drive_parameter(source, class_name, name, bindings)
    if not params.get('separate') and not params.get('after'):
        joined = _join_series(root, source, class_name, bindings)
        if joined:
            return joined
    rows = _rows(source)
    missing = [p for p, row in known.items() if row.get('required') and not row.get('default') and p not in bindings]
    if missing:
        raise ValueError(f"{class_name} needs a value for: {', '.join(missing)}")
    placement = params.get('placement') or {}
    if placement:
        if set(placement) - {'dx', 'dy', 'dz', 'angle'}:
            raise ValueError('Unknown component placement coordinate')
        if not _place_ports(method):
            raise ValueError(f'{class_name} has no solid to place')
        # a bare number from another caller (the UI adds the file's unit) reads as mm or deg instead of failing to bind (HP-07)
        placement = {key: f"{value} {'deg' if key == 'angle' else 'mm'}" if re.fullmatch(r'\s*[-+]?\d+(\.\d+)?\s*', str(value)) else value for key, value in placement.items()}
        # where it goes is written on the part itself (audit AS-014, mtstudio/language/mt_place.py): one statement per component, and a
        # sub-assembly's solids (its `parts`) all move with it
        from mtstudio.language.mt_place import FROM_PLACE_SOLID, ORDER
        given = {FROM_PLACE_SOLID[key]: value for key, value in placement.items()}
        bindings.update({port: given[port] for port in ORDER if port in given})
    for port, text in bindings.items():
        parse_expression(str(text))
    indent = _indent(source, rows)
    extra = _binding_extra(source, rows)
    lines = [f'{indent}module {class_name} {name};'] + [f'{indent}{extra}{name}.{port} = {str(text).strip()};' for port, text in bindings.items()]
    after = params.get('after')
    if after:
        at = _ranges(source, _row(source, after))[-1][1]
        changed = source[:at] + '\n' + '\n'.join(lines) + source[at:]
    elif _one_line(source, _algorithm(source)):      # `algorithm { }`: its closing brace goes on a line of its own (HA-20)
        changed = _append_line(source, _algorithm(source), '\n'.join(lines).lstrip(), indent)
    else:
        section = _algorithm(source)
        at = section['end'] - 1
        while at > section['open'] + 1 and source[at - 1].isspace():
            at -= 1
        changed = source[:at] + '\n' + '\n'.join(lines) + source[at:]
    # keepOutputs: a copy that only feeds others (cable travel's posed copies) leaves the model's outputs where they are
    changed, retargeted = (changed, False) if params.get('keepOutputs') else _retarget_output(changed, name, method, {port: text for port, text in bindings.items() if not is_place_port(port)})
    exposed = False
    if params.get('expose') and not retargeted:
        changed, exposed = _expose_output(changed, name, method)
        if exposed:
            changed = _drop_empty_parts(changed)
    note = ' (now the model output)' if retargeted else ' (added as a model output)' if exposed else ''
    return changed, f'Inserted {class_name} as {name}{note}', {'name': name, 'output_moved': retargeted, 'output_added': exposed}


def _insert_in_component(root, source, params):
    """Insert before the component consumes its local parts, including any origin helpers."""
    component = params['activeComponent']
    target = _row(source, component)
    if target['class'] != 'Geometry.Assembly.Component':
        raise ValueError('Activate an assembly component first.')
    start, end = target['binding_spans']['solids']
    parts = source[start:end]
    changed, message, result = insert_module(root, source, {**params, 'activeComponent': None, 'after': None, 'expose': False, 'separate': True})
    original = _rows(source)
    added = {name: row for name, row in _rows(changed).items() if name not in original}
    spans = sorted(_line_cut(changed, a, b) for row in added.values() for a, b in _ranges(changed, row))
    import textwrap
    statements = '\n'.join(textwrap.dedent(changed[a:b]).strip() for a, b in spans)
    original_text = changed
    changed = _apply(changed, [(a, b, '') for a, b in spans])
    # A local feature never takes an assembly-level output away from a sibling.
    old_sig = next(sec for sec in sections(source) if sec['name'] == 'methodSignature')
    new_sig = next(sec for sec in sections(changed) if sec['name'] == 'methodSignature')
    changed = changed[:new_sig['open']] + source[old_sig['open']:old_sig['end']] + changed[new_sig['end']:]
    name = result['name']
    method = _method(root, added[name]['class'])
    shown = _shown_port(method)   # a sub-assembly: all its parts, through its `parts` port (HA-07)
    output = shown if shown and shown['type'] in ('Solid', 'List<Solid>') else next((p for p in method.get('outputs', []) if p['type'] in ('Solid', 'List<Solid>')), None)
    if output:
        local = _list_items(parts)
        consumed = {str(value).strip() for value in (params.get('bindings') or {}).values()}
        kept = [p for p in local if p not in consumed] if local is not None else None
        ref = name + '.' + output['name']
        if params.get('placement'):
            for feature, row in added.items():
                if row['class'] in ('Geometry.Operations.PlaceSolid', 'Geometry.Operations.PlaceSolids'):
                    if any(ref == original_text[a:b].strip() for a,b in row['binding_spans'].values()):
                        ref = feature + ('.solid' if output['type'] == 'Solid' else '.placed')
                        break
        if kept is not None and output['type'] == 'Solid':
            expression = '[' + ', '.join([*kept, ref]) + ']'
        else:
            existing = parts if kept is None else '[' + ', '.join(kept) + ']'
            extra = ref if output['type'] == 'List<Solid>' else '[' + ref + ']'
            merged = _free_name(changed, name + '_members')
            statements += f'\nmodule Collections.Lists.Flatten<Solid> {merged};\n{merged}.rows = [{existing}, {extra}];'
            expression = merged + '.items'
        a, b = _row(changed, component)['binding_spans']['solids']
        changed = changed[:a] + expression + changed[b:]
    at = _ranges(changed, _row(changed, component))[0][0]
    indent = _indent(changed, _rows(changed))
    beginning = changed.rfind('\n', 0, at) + 1
    if not changed[beginning:at].strip():
        at = beginning
    return changed[:at] + '\n'.join(indent + line for line in statements.splitlines()) + '\n' + changed[at:], message, result


def edit_module(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    switched = ''
    if params.get('class') and params['class'] != _row(source, params['name'])['class']:
        # the edit panel's Multiple radius tick (Audit PF-007, round 3): the class is switched in the same edit, as Replace component does,
        # and the bindings below are those of the new class
        source, switched, _ = replace_module(root, source, {'name': params['name'], 'class': params['class']})
    row = _row(source, params['name'])
    method = _method(root, row['class'])
    known = {p['name'] for p in [*method.get('parameters', []), *_geometry_inputs(method)]}
    bindings = params.get('bindings') or {}
    expose = params.get('expose')      # True shows the module's result in 3D (a model output), False stops drawing it
    if not bindings and expose is None:
        if switched:
            return source, switched, {}
        raise ValueError('Give at least one binding to change')
    unknown = sorted(set(bindings) - known - _place_ports(method))
    if unknown:
        raise ValueError(_no_input(row['class'], unknown[0], sorted(known), params['name']))
    if params.get('framePicks'):     # face picks named (audit AS-010, pick_names.py); picks on a moving parent go on the parent (audit AS-020, joint_frames.py)
        from mtstudio.studio.joint_frames import on_parent
        from mtstudio.studio.pick_names import named_picks
        current = {port: source[a:b].strip() for port, (a, b) in row.get('binding_spans', {}).items()}
        bindings = named_picks(root, str(params['framePicks']), source, known, current, bindings)
        bindings = on_parent(root, str(params['framePicks']), source, row['class'], known, current, bindings)
    source, bindings = resolve_origin(root, source, bindings)
    source, bindings = _lift_named_values(root, source, row['class'], bindings)
    row = _row(source, params['name'])
    all_rows = _rows(source)
    indent = _indent(source, all_rows) + _binding_extra(source, all_rows, row)
    edits, additions = [], []
    for port, text in bindings.items():
        if text is None:
            if port in row.get('binding_statement_spans', {}):   # a module written with no input lines has no spans at all
                edits.append((*_line_cut(source, *row['binding_statement_spans'][port]), ''))
            continue
        parse_expression(str(text))
        if port in row.get('binding_spans', {}):
            edits.append((*row['binding_spans'][port], str(text).strip()))
        else:
            additions.append(f"\n{indent}{params['name']}.{port} = {str(text).strip()};")
    if additions:
        last = max([row['span'][1]] + [end for _, end in row.get('binding_statement_spans', {}).values()])
        edits.append((last, last, ''.join(additions)))
    changed, note = _apply(source, edits), ''
    changed, consumed_note = _consume_outputs(changed, params['name'], method, {port: text for port, text in bindings.items()
                                                                              if text is not None and not is_place_port(port)})
    note += consumed_note
    if expose is True and params['name'] not in _exposed_names(changed):
        changed, added = _expose_output(changed, params['name'], method)
        note = ' (now shown in 3D)' if added else ''
    elif expose is False and params['name'] in _exposed_names(changed):
        if _exposed_names(changed) == {params['name']}:
            raise ValueError('A model needs at least one result shown in 3D: show another result first, then hide this one')
        changed, note = _unexpose_output(changed, params['name']), ' (no longer drawn)'
    return changed, f"Edited {params['name']}{note}" + (f' ({switched})' if switched else ''), {}


def rename_module(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    old, new = params['name'], params['new_name']
    if old not in _rows(source) and old not in _suppressed(source):
        raise ValueError(f"No module named '{old}'")
    if new == old:
        raise ValueError('The new name is the same as the old one')
    _unique(source, new, 'x')
    section = _algorithm(source)
    masked = mask(source)
    pattern = re.compile(r'(?<![\w.])' + re.escape(old) + r'\b')
    edits = [(m.start(), m.end(), new) for m in pattern.finditer(masked, section['open'] + 1, section['end'] - 1)]
    for match in re.finditer(r'(?<![\w.])algorithm\.' + re.escape(old) + r'(?=\.\w)', masked):   # `output Solid x source algorithm.<module>.<port>;`
        edits.append((match.start() + len('algorithm.'), match.end(), new))
    for match in SUPPRESSED.finditer(source):   # suppressed text is a comment, so masked search skips it
        header = match.start(1) if match[1] == old else None
        if header is not None:
            edits.append((match.start(1), match.end(1), new))
        edits += [(match.start(3) + m.start(), match.start(3) + m.end(), new) for m in pattern.finditer(match[3])]
    edits += _knowledge_selector_edits(source, masked, old, new)   # a flag or note `onto` the module follows it to its new name
    from mtstudio.studio.studio_document import rename_rollback
    return rename_rollback(_apply(source, edits), old, new), f'Renamed {old} to {new}', {'name': new}   # the roll-back bar follows it too


def replace_module(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    """Replace component (audit AS-016): the module keeps its name, so every mate, joint and output that reads it reads the new part; only the class
    on its `module <Class> <name>;` line changes. Input lines the new class has stay; the ones it has not are taken out and named in the message, and
    ports other modules read that the new class does not give are named too (those lines then fail to build and show in Problems)."""
    name, new_class = params['name'], str(params.get('class') or '').strip()
    row = _row(source, name)
    if not new_class:
        raise ValueError('Give the class of the part that replaces it')
    if new_class == row['class']:
        raise ValueError(f'{name} is already a {new_class}')
    method = _method(root, new_class)
    known = {p['name'] for p in [*method.get('parameters', []), *_geometry_inputs(method)]}
    ports = {p['name'] for p in method.get('outputs', [])}
    start, end = row['span']
    header = source[start:end]
    at = header.find(row['class'])
    if at < 0:
        raise ValueError(f'Could not find the class on the line of {name}')
    edits = [(start + at, start + at + len(row['class']), new_class)]
    dropped = sorted(port for port in row.get('binding_statement_spans', {}) if port not in known)
    edits += [(*_line_cut(source, *row['binding_statement_spans'][port]), '') for port in dropped]
    changed = _apply(source, edits)
    masked = mask(changed)
    read = set(re.findall(r'(?<![\w.])' + re.escape(name) + r'\.(\w+)', masked)) | set(re.findall(r'algorithm\.' + re.escape(name) + r'\.(\w+)', masked))
    missing = sorted(port for port in read - known if ports and port not in ports)
    note = f'Replaced {name} ({row["class"]}) by {new_class}'
    if dropped:
        note += f'; inputs it has not, taken out: {", ".join(dropped)}'
    if missing:
        note += f'; read by other lines but not given by {new_class}: {", ".join(missing)}'
    return changed, note, {'name': name, 'dropped': dropped, 'missing': missing}


def pattern_component(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    """Component pattern, in a row (audit AS-015, first step): `count` instances of the component in all, each copy the same class with the same
    inputs (so the bill of materials counts one part file) and its own placement (its place bindings, placeDx ..., AS-014) moved on by
    (dx, dy, dz) mm from the one before. When the component is already placed (its bindings, or a PlaceSolid on it), the copies start from that placement. Mates and joints on the first are not copied:
    the copies are placed parts."""
    name = params['name']
    row = _row(source, name)
    count = int(params.get('count') or 0)
    if count < 2 or count > 200:
        raise ValueError('A component pattern needs 2 to 200 instances in all')
    if str(params.get('kind') or 'row') == 'circular':      # round an axis (audit AS-015 round 3)
        if params.get('axisAt'):                            # round any axis: a clicked edge or round face (audit AS-015, 2026-12-09)
            return _axis_pattern(root, source, params, name, row, count)
        return _circular_pattern(root, source, params, name, row, count)
    step = [float(params.get(key) or 0.0) for key in ('dx', 'dy', 'dz')]
    if params.get('along') not in (None, '', []):           # a row along a clicked edge: its direction times the spacing (audit AS-015, 2026-12-09)
        way = _direction_of(params['along'])
        spacing = float(params.get('spacing') or 0.0)
        if not spacing:
            raise ValueError('Give the spacing between instances along the edge (mm)')
        step = [round(spacing * value, 6) + 0.0 for value in way]
    if not any(step):
        raise ValueError('Give the step between instances (dx, dy or dz, in mm)')
    texts = {port: source[a:b].strip() for port, (a, b) in row.get('binding_spans', {}).items() if not is_place_port(port)}   # its place is given apart
    placed = _placement_of(source, name)   # the placement already on the first instance, if any
    exposed = name in _exposed_names(source) or any(word.startswith(name + '_place_') for word in _exposed_names(source))
    names = []
    mm = lambda value: f'{value:g}'
    changed = source
    for index in range(1, count):
        placement = {}
        for axis, key in enumerate(('dx', 'dy', 'dz')):
            moved = step[axis] * index
            start = placed.get(key)
            if moved and start:
                placement[key] = f'{start} + {mm(moved)} mm'
            elif moved or start:
                placement[key] = start or f'{mm(moved)} mm'
        if placed.get('angle'):
            placement['angle'] = placed['angle']
        copy = _free_name(changed, f'{name}_{index + 1}')
        changed, _, result = insert_module(root, changed, {'class': row['class'], 'name': copy, 'bindings': texts, 'separate': True,
                                                           'expose': exposed, 'placement': placement})
        names.append(result['name'])
    return changed, f'Patterned {name}: {count} in a row ({", ".join(names)} added)', {'names': names}


def _placement_of(source: str, name: str) -> dict:
    """Where the component `name` is placed ({dx, dy, dz, angle: text}), or {}: its place bindings (placeDx ..., audit AS-014), else the
    PlaceSolid that reads it (component_node.placement_of)."""
    from mtstudio.studio.component_node import placement_of
    return placement_of(source, name)[1]


def _plain_number(text: str, unit: str, what: str) -> float:
    found = re.fullmatch(r'\s*([-+]?\d+(?:\.\d+)?)\s*(' + unit + r')?\s*', str(text or '0'))
    if not found:
        raise ValueError(f'The placement {what} of the first instance is {text!r}, not a plain number: a circular pattern needs plain numbers to turn')
    return float(found[1])


def _circular_pattern(root: Path, source: str, params: dict, name: str, row: dict, count: int) -> tuple[str, str, dict]:
    """Circular component pattern (audit AS-015 round 3): `count` instances in all round the vertical axis through (cx, cy) mm, each turned `angle`
    deg on from the one before (none or 0: evenly round the whole turn). Each copy is the same class with the same inputs and its own place bindings:
    turned by the first's angle plus its share, and moved so the turn is about (cx, cy), not the origin. The axis is the vertical one only, as
    PlaceSolid turns (an axis line on PlaceSolid is not written here)."""
    import math
    step = float(params.get('angle') or 0.0) or 360.0 / count
    cx, cy = float(params.get('cx') or 0.0), float(params.get('cy') or 0.0)
    placed = _placement_of(source, name)
    a0 = _plain_number(placed.get('angle', '0'), 'deg', 'angle')
    d0 = [_plain_number(placed.get(key, '0'), 'mm', key) for key in ('dx', 'dy', 'dz')]
    texts = {port: source[a:b].strip() for port, (a, b) in row.get('binding_spans', {}).items() if not is_place_port(port)}   # its place is given apart
    exposed = name in _exposed_names(source) or any(word.startswith(name + '_place_') for word in _exposed_names(source))
    names, changed = [], source
    for index in range(1, count):
        turn = math.radians(step * index)
        c, s_ = math.cos(turn), math.sin(turn)
        # p -> R(turn) (R(a0) p + d0 - centre) + centre: angle a0 + turn, move R(turn)(d0 - centre) + centre
        rx, ry = d0[0] - cx, d0[1] - cy
        dx, dy = c * rx - s_ * ry + cx, s_ * rx + c * ry + cy
        placement = {'angle': f'{round(a0 + step * index, 9):g} deg', 'dx': f'{round(dx, 6):g} mm', 'dy': f'{round(dy, 6):g} mm'}
        if d0[2]:
            placement['dz'] = f'{d0[2]:g} mm'
        copy = _free_name(changed, f'{name}_{index + 1}')
        changed, _, result = insert_module(root, changed, {'class': row['class'], 'name': copy, 'bindings': texts, 'separate': True,
                                                           'expose': exposed, 'placement': placement})
        names.append(result['name'])
    return changed, f'Patterned {name}: {count} round the axis through ({cx:g}, {cy:g}) mm, {step:g} deg apart ({", ".join(names)} added)', {'names': names}


def _direction_of(value) -> list[float]:
    """A unit direction from [x, y, z] numbers or a directed pick text Pick(x, y, z, nx, ny, nz) (an edge click gives the edge's way)."""
    import math
    if isinstance(value, str):
        numbers = re.findall(r'[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?', value)
        if len(numbers) != 6 or not value.strip().startswith('Pick('):
            raise ValueError('The direction is a click on a straight edge: Pick(x, y, z, nx, ny, nz)')
        value = numbers[3:]
    way = [float(item) for item in value]
    size = math.hypot(*way) if len(way) == 3 else 0.0
    if size <= 1e-12:
        raise ValueError('The direction has no length: click a straight edge for it')
    return [item / size for item in way]


def _body_reference(root: Path, source: str, body: str) -> str:
    """`name.port` for a clicked body: as given when it names a port, else the module's one solid result."""
    body = str(body or '').strip()
    if re.fullmatch(r'[A-Za-z_]\w*\.[A-Za-z_]\w*', body):
        return body
    if not re.fullmatch(r'[A-Za-z_]\w*', body):
        raise ValueError('Name the body the axis is on (the module clicked)')
    method = _method(root, _row(source, body)['class'])
    shown = _shown_port(method) or next((o for o in method.get('outputs', []) if o['type'] == 'Solid'), None)
    if not shown or shown['type'] != 'Solid':
        raise ValueError(f'{body} has no single solid for the axis to be on')
    return f'{body}.{shown["name"]}'


def _axis_pattern(root: Path, source: str, params: dict, name: str, row: dict, count: int) -> tuple[str, str, dict]:
    """Circular component pattern round any axis (audit AS-015, 2026-12-09): the axis is a click (axisAt, a Pick) on a round face (its axis), a
    circular edge (through its centre, square to it) or a straight edge (along it) of axisBody. Each copy is the same class with the same inputs,
    placed as the first is (its PlaceSolid copied), then turned about that axis by its share with a PlaceSolid of its own (axisAt + axisSolid,
    read by the kernel, so the copies follow the axis when the part it is on changes)."""
    step = float(params.get('angle') or 0.0) or 360.0 / count
    pick = str(params['axisAt']).strip()
    picks = pick if pick.startswith('[') else f'[{pick}]'
    body = _body_reference(root, source, params.get('axisBody') or '')
    placed = _placement_of(source, name)
    method = _method(root, row['class'])
    shown = _shown_port(method)
    if not shown or shown['type'] != 'Solid':
        raise ValueError(f'{name} has no single solid to turn round an axis')
    texts = {port: source[a:b].strip() for port, (a, b) in row.get('binding_spans', {}).items() if not is_place_port(port)}   # its place is given apart
    exposed = name in _exposed_names(source) or any(word.startswith(name + '_place_') for word in _exposed_names(source))
    names, changed = [], source
    for index in range(1, count):
        copy = _free_name(changed, f'{name}_{index + 1}')
        changed, _, result = insert_module(root, changed, {'class': row['class'], 'name': copy, 'bindings': texts, 'separate': True,
                                                           'expose': exposed, 'placement': dict(placed)})
        copy = result['name']
        anchor = _placement_of(changed, copy) and next((other for other, data in _rows(changed).items() if data['class'] == 'Geometry.Operations.PlaceSolid'
                                                       and source_binding(changed, data, 'solid') == f'{copy}.{shown["name"]}'), None)
        turned = f'{anchor}.solid' if anchor else f'{copy}.{shown["name"]}'
        turn = _free_name(changed, f'{copy}_turn')
        changed, _, _ = insert_module(root, changed, {'class': 'Geometry.Operations.PlaceSolid', 'name': turn, 'after': anchor or copy,
                                                      'bindings': {'solid': turned, 'axisAt': picks, 'axisSolid': body, 'angle': f'{round(step * index, 9):g} deg'}})
        names.append(copy)
    return changed, f'Patterned {name}: {count} round the axis clicked on {body.split(".")[0]}, {step:g} deg apart ({", ".join(names)} added)', {'names': names}


def source_binding(source: str, row: dict, port: str) -> str:
    span = row.get('binding_spans', {}).get(port)
    return source[slice(*span)].strip() if span else ''


MIRROR_PLANES = {'YZ': ('1', '0', '0'), 'XZ': ('0', '1', '0'), 'XY': ('0', '0', '1')}


def mirror_component(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    """Mirror component (audit AS-015 round 3): the component's mirror image across an origin plane (YZ, XZ or XY) moved `offset` mm along its
    normal, as a MirrorSolid on the component (on its placement when it is placed), shown as a model output. The image is the opposite hand: its own
    part in the bill of materials, built from the first, so it follows every change to it."""
    name = params['name']
    row = _row(source, name)
    plane = str(params.get('plane') or 'YZ').upper()
    if plane not in MIRROR_PLANES:
        raise ValueError('Mirror across YZ, XZ or XY')
    method = _method(root, row['class'])
    shown = _shown_port(method)
    if not shown or shown['type'] != 'Solid':
        raise ValueError(f'{name} has no single solid to mirror')
    target = f'{name}.{shown["name"]}'
    for other_name, other in _rows(source).items():      # the placed instance, when it is placed
        spans = other.get('binding_spans', {})
        if other['class'] == 'Geometry.Operations.PlaceSolid' and 'solid' in spans and source[slice(*spans['solid'])].strip() == target:
            target = f'{other_name}.solid'
            break
    nx, ny, nz = MIRROR_PLANES[plane]
    offset = float(params.get('offset') or 0.0)
    point = [offset if axis == '1' else 0.0 for axis in (nx, ny, nz)]
    bindings = {'solid': target, 'point': 'Pick(' + ', '.join(f'{value / 1000:g}' for value in point) + ')', 'nx': nx, 'ny': ny, 'nz': nz}   # metres, written in mm
    copy = _free_name(source, f'{name}_mirror')
    changed, _, result = insert_module(root, source, {'class': 'Geometry.Operations.MirrorSolid', 'name': copy, 'after': name, 'bindings': bindings,
                                                      'expose': True})
    return changed, f'Mirrored {name} across {plane}' + (f' {offset:g} mm out' if offset else '') + f' ({result["name"]} added)', {'name': result['name']}


def _cable_travel(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    from mtstudio.studio.cable_travel import travel   # tool guide TG-014 (2026-12-09)
    return travel(root, source, params)


def _auto_explode(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    from mtstudio.studio.auto_explode import auto_explode      # audit AS-022 round 3
    return auto_explode(root, source, params)


def _component_place(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    from mtstudio.studio.component_node import place      # audit AS-014 round 3
    return place(root, source, params)


def _pick_frame(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    from mtstudio.studio.pick_names import pick_frame      # audit AS-010
    return pick_frame(root, source, params)


def flexible_component(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    """Sub-assembly rigid / flexible (audit AS-014, first step). Flexible: every joint parameter of the inserted assembly's own file (a parameter its
    joints read, assembly_study.joint_parameters) becomes a parameter of this model, `<component>_<parameter>`, with the file's default, and the
    instance reads it (`legs.fold = inputs.legs_fold`), so Positions, Drive, Study and Drag move the sub-assembly's joints from here. Rigid takes
    those lines and parameters out again: the sub-assembly builds at its own file's values, as one piece."""
    from mtstudio.motion.assembly_study import joint_parameters
    name, flexible = params['name'], params.get('flexible', True) not in (False, 'false', 0)
    row = _row(source, name)
    method = _method(root, row['class'])
    path = (root / str(method.get('source_path') or '')) if method.get('source_path') else None
    if path is None or not path.is_file():
        raise ValueError(f'{name} is not an inserted file: only a design from the library can be flexible')
    joints = joint_parameters(path.read_text(encoding='utf-8'))
    if not joints:
        raise ValueError(f'{row["class"].rsplit(".", 1)[-1]} has no joint parameters: it is rigid either way')
    changed, done = source, []
    for joint in joints:
        lifted, port = f'{name}_{joint["name"]}', joint['name']
        if flexible:
            if lifted in {r['name'] for r in _config_rows(changed)}:
                continue
            kind = joint['type'] if joint['type'] in ('Angle', 'Length', 'Real', 'Integer') else 'Real'
            changed = _declare(changed, lifted, kind, joint['default'] or '0')
            changed, _, _ = edit_module(root, changed, {'name': name, 'bindings': {port: f'inputs.{lifted}'}})
            done.append(lifted)
        else:
            bound = _row(changed, name).get('binding_spans', {}).get(port)
            if bound and changed[slice(*bound)].strip() == f'inputs.{lifted}':
                changed, _, _ = edit_module(root, changed, {'name': name, 'bindings': {port: None}})
            if lifted in {r['name'] for r in _config_rows(changed)} and not _input_users(changed, lifted):
                changed, _, _ = delete_parameter(root, changed, {'name': lifted})
                done.append(lifted)
    word = 'flexible: its joints move from here' if flexible else 'rigid: it builds at its own values'
    return changed, f'{name} is {word}' + (f' ({", ".join(done)})' if done else ''), {'parameters': done, 'flexible': flexible}


def _knowledge_selector_edits(source: str, masked: str, old: str, new: str) -> list[tuple[int, int, str]]:
    """The `onto <selector>` words of the knowledge section that start with this module's name (`onto plate, plate.top`)."""
    from mtstudio.language.mt_source_document import sections
    found = []
    try:
        rows = [row for row in sections(source) if row['name'] == 'knowledge']
    except ValueError:
        return found
    for row in rows:
        for clause in re.finditer(r'\bonto\s+([^;]*)', masked[row['open'] + 1:row['end'] - 1]):
            base = row['open'] + 1 + clause.start(1)
            for word in re.finditer(r'(?<![\w.])' + re.escape(old) + r'(?![\w])', clause.group(1)):
                found.append((base + word.start(), base + word.end(), new))
    return found


def _output_statements(source: str, name: str) -> list[tuple[int, int, str]]:
    """The `output <type> <name> source algorithm.<module>.<port>;` lines of the signature that read this module: (start, end, text without the line break)."""
    from mtstudio.language.mt_source_document import sections
    found = []
    for row in sections(source):
        if row['name'] != 'methodSignature':
            continue
        for match in re.finditer(r'(?m)(?:^[ \t]*|(?<=;)[ \t]*)output\s+[\w<>, ]+?\s+\w+\s+source\s+algorithm\.' + re.escape(name) + r'\.\w+\s*;[ \t]*\r?\n?', row['body']):
            start = row['open'] + 1 + match.start()
            found.append((start, start + len(match.group(0)), match.group(0).strip()))
    return found


def _only_outputs(users: dict) -> bool:
    return bool(users) and set(users) == {'(model output)'}


def _hand_back_outputs(source: str, row: dict, name: str, rows: dict) -> tuple[str, list[str]] | None:
    """Deleting the module that makes the model's only output (the last feature, as in a CAD tree): each of its output lines is pointed at the
    result it read instead (`plastic.solid = block.solid;` -> `output Solid solid source algorithm.block.solid;`), so the model is left as it was
    before that feature. A binding that is one plain `module.port` reference with the same port name is taken first, then one of the same kind
    (solid/solids). None when an output line has nothing to go back to (the module reads no such result): the delete then refuses."""
    plain = []
    for port, (start, end) in row['binding_spans'].items():
        found = re.fullmatch(r'\s*([A-Za-z_]\w*)\.([A-Za-z_]\w*)\s*', source[start:end])
        if found and found.group(1) in rows and found.group(1) != name:
            plain.append(found.groups())
    edits, given = [], []
    for start, end, text in _output_statements(source, name):
        port = re.search(r'algorithm\.' + re.escape(name) + r'\.(\w+)', text).group(1)
        kind = 'solids' if port.endswith('solids') else 'solid' if port.endswith('solid') else port
        pick = next((ref for ref in plain if ref[1] == port), None) or next((ref for ref in plain if ref[1].endswith(kind)), None)
        if not pick:
            return None
        target = f'algorithm.{name}.{port}'
        at = source.index(target, start, end)
        edits.append((at, at + len(target), f'algorithm.{pick[0]}.{pick[1]}'))
        given.append(f'{pick[0]}.{pick[1]}')
    return (_apply(source, edits), given) if edits else None


def _spare_outputs(source: str, name: str) -> bool:
    """True when taking this module's outputs out still leaves the model with one: a model must declare at least one."""
    from mtstudio.language.mt_source_document import sections
    every = sum(len(re.findall(r'(?m)(?:^[ \t]*|(?<=;)[ \t]*)output\s+[\w<>, ]+?\s+\w+\s+source\s+', row['body'])) for row in sections(source) if row['name'] == 'methodSignature')
    return every > len(_output_statements(source, name))


def _dependants(source: str, name: str, rows: dict) -> list[str]:
    """Every module that reads `name`, and every module that reads one of those, and so on, readers last (the order to delete them in
    reversed)."""
    readers, queue = {}, [name]
    while queue:
        here = queue.pop(0)
        readers[here] = [user for user in _references(source, here, rows) if user in rows and user != name]
        queue += [user for user in readers[here] if user not in readers and user not in queue]
    # Readers last in topological order, not breadth-first: on a diamond (b reads a, d reads b, c reads a and d) breadth-first gives
    # b, c, d, and deleting in reverse took d while c still read it. Depth-first, each module is finished after everything that reads it.
    finished, seen = [], set()
    def visit(key):
        if key in seen:
            return
        seen.add(key)
        for user in readers.get(key, []):
            visit(user)
        finished.append(key)
    visit(name)
    return [key for key in reversed(finished) if key != name]


def delete_plan(source: str, params: dict) -> dict:
    """Delete, dry run (SolidCraft's Delete lists what goes before it goes): what deleting the module would take out of the draft and why a
    plain delete would refuse. Nothing is changed. module: the one asked for; dependants: the modules that read it, directly or through
    others (joints and features on it among them), which delete with cascade takes too; outputs: the model outputs that go with them;
    blocked: why a plain delete refuses (empty when it would go ahead)."""
    name = str(params.get('name') or '')
    rows = _rows(source)
    _row(source, name)
    dependants = _dependants(source, name, rows)
    outputs = [text for key in [name, *dependants] for _, _, text in _output_statements(source, key)]
    users = _references(source, name, rows)
    readers = [key for key in users if key != '(model output)']
    hidden = _suppressed_readers(source, r'(?<![\w.])' + re.escape(name) + r'\.\w+', skip=name)
    blocked = ''
    if readers or hidden:
        blocked = f"used by {', '.join([*readers, *(f'{other} (suppressed)' for other in hidden)])}"
    from mtstudio.language.mt_source_document import sections
    every = sum(len(re.findall(r'(?m)^[ \t]*output\s+[\w<>, ]+?\s+\w+\s+source\s+', row['body'])) for row in sections(source) if row['name'] == 'methodSignature')
    handed = _hand_back_outputs(source, rows[name], name, rows) if outputs and len(outputs) >= every and not dependants and not readers and not hidden else None
    if outputs and len(outputs) >= every and handed is None:
        blocked = (blocked + '; ' if blocked else '') + "it would take the model's last output"
    classes = {key: rows[key].get('class') for key in [name, *dependants] if key in rows}
    return {'module': name, 'class': classes.get(name), 'dependants': [{'name': key, 'class': classes.get(key)} for key in dependants],
            'outputs': outputs, 'suppressed_readers': list(hidden), 'blocked': blocked,
            'handed_back': handed[1] if handed else []}   # the last feature: the results the output goes back to (delete_module)


def delete_module(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    name = params['name']
    if params.get('cascade'):       # the module and everything that reads it (delete_plan lists them first), readers first
        rows = _rows(source)
        _row(source, name)
        dependants = _dependants(source, name, rows)
        plan = delete_plan(source, params)
        if "the model's last output" in plan['blocked']:
            raise ValueError(f"Cannot delete '{name}' with what reads it: that would take the model's last output. Make another module the output first")
        changed = source
        for key in [*reversed(dependants), name]:
            changed = delete_module(root, changed, {'name': key})[0]
        return changed, f'Deleted {name}' + (f" and {len(dependants)} module{'s' if len(dependants) != 1 else ''} that read it ({', '.join(dependants)})" if dependants else ''), {}
    rows = _rows(source)
    row = _row(source, name)
    users = _references(source, name, rows)
    hidden = _suppressed_readers(source, r'(?<![\w.])' + re.escape(name) + r'\.\w+', skip=name)   # restoring one of these later would find nothing to read
    readers = {key: value for key, value in users.items() if key != '(model output)'}
    if '(model output)' in users and not readers and not hidden and not _spare_outputs(source, name):
        handed = _hand_back_outputs(source, row, name, rows)
        if handed is None:
            raise ValueError(f"Cannot delete '{name}': it makes the model's only output, and it reads no solid that could be the output instead. Make another module the output first")
        changed, given = handed
        changed = _apply(changed, [(*_line_cut(changed, start, end), '') for start, end in _ranges(changed, _rows(changed)[name])])
        return changed, f"Deleted {name}; the model's output is {', '.join(given)} again", {}
    if readers or hidden:
        raise ValueError(f"Cannot delete '{name}': used by {', '.join([*readers, *(f'{other} (suppressed)' for other in hidden)])}. Delete or rewire those first")
    edits = [(*_line_cut(source, start, end), '') for start, end in _ranges(source, row)]
    outputs = _output_statements(source, name) if '(model output)' in users else []
    edits += [(start, end, '') for start, end, _ in outputs]   # a solid that was only shown as a model output (Show in the 3D view) takes that line with it
    changed = _apply(source, edits)
    brought_back = []
    if outputs:       # the results it used were taken off the outputs when it was added (so they were not drawn under it): they are drawn on their own again
        changed, brought_back = _restore_consumed(root, source, changed, row, name)
    note = f'Deleted {name}' + (f' and its {len(outputs)} model output{"s" if len(outputs) != 1 else ""}' if outputs else '')
    return changed, note + (f' ({", ".join(brought_back)} drawn again)' if brought_back else ''), {}


def _restore_consumed(root: Path, before: str, changed: str, row: dict, name: str) -> tuple[str, list[str]]:
    """After a module that was a model output is deleted: each solid it read, that no other module reads and that is not an output, becomes an
    output again. Without this, deleting a Mate (or a Union, or a Hole) left the parts it joined out of the 3D view."""
    texts = [before[slice(*span)] for span in row['binding_spans'].values()]
    seen, brought_back = [], []
    for text in texts:
        for found in re.finditer(r'(?<![\w.])([A-Za-z_]\w*)\.([A-Za-z_]\w*)', text):
            module, port = found.groups()
            if module == name or module in seen:
                continue
            seen.append(module)
            rows = _rows(changed)
            if module not in rows or module in _exposed_names(changed):
                continue
            try:
                method = _method(root, rows[module]['class'])
            except (ValueError, TypeError, OSError):       # a class this library does not know: nothing to bring back
                continue
            shown = _shown_port(method)      # a sub-assembly comes back through its parts port, as insert showed it (HA-07)
            if not shown or shown['name'] != port:
                continue
            if any(key != '(model output)' for key in _references(changed, module, rows)):
                continue
            again, added = _expose_output(changed, module, method)
            if added:
                changed = again
                brought_back.append(module)
    return changed, brought_back


def move_module(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    """Move a module (its statement and its binding statements) before or after another one. Refused when a module would then come before one it reads:
    the algorithm runs top to bottom, so the order is the order of the work."""
    name = str(params.get('name') or '').strip()
    before, after = params.get('before'), params.get('after')
    if bool(before) == bool(after):
        raise ValueError('Say where to move it: before another module, or after another module.')
    target_name = str(before or after).strip()
    if target_name == name:
        raise ValueError('A module cannot be moved next to itself.')
    rows = _rows(source)
    row, target = _row(source, name), _row(source, target_name)
    order = sorted(rows, key=lambda key: rows[key]['span'][0])
    ranges = _ranges(source, row)
    target_ranges = _ranges(source, target)
    if any(start <= target_ranges[0][0] < end for start, end in ranges):
        raise ValueError(f"'{target_name}' is part of the same statement as '{name}'.")
    # where it goes: the start of the line of the target's first statement, or the end of the line of its last one
    if before:
        at = source.rfind('\n', 0, target_ranges[0][0]) + 1
    else:
        end = target_ranges[-1][1]
        newline = source.find('\n', end)
        at = len(source) if newline < 0 else newline + 1
    pieces = []
    for start, end in ranges:
        line_start = source.rfind('\n', 0, start) + 1
        indent = source[line_start:start] if not source[line_start:start].strip() else ''
        pieces.append(f'{indent}{source[start:end]}')
    block = '\n'.join(pieces) + '\n'
    if at > 0 and source[at - 1] != '\n':
        block = '\n' + block
    edits = [(*_line_cut(source, start, end), '') for start, end in ranges]
    if any(cut_start < at < cut_end for cut_start, cut_end, _ in edits):
        raise ValueError(f"'{name}' is already there.")
    edits.append((at, at, block))
    changed = _apply(source, edits)
    new_rows = _rows(changed)
    new_order = sorted(new_rows, key=lambda key: new_rows[key]['span'][0])
    if new_order == order:
        raise ValueError(f"'{name}' is already {'before' if before else 'after'} '{target_name}'.")
    position = {key: index for index, key in enumerate(new_order)}
    for key in new_order:
        for reader in _references(changed, key, new_rows):
            if reader in position and position[reader] < position[key]:
                raise ValueError(f"Cannot move '{name}' there: '{reader}' reads '{key}', so '{reader}' must stay after it.")
    return changed, f"Moved {name} {'before' if before else 'after'} {target_name}", {}


def remove_output(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    """Take an output out of the signature (the module that makes it stays). Used when a solid is only an intermediate step: another module consumes it,
    so listing it as a result double-counts it."""
    from mtstudio.language.mt_source_document import sections
    name = str(params.get('name') or '').strip()
    if not re.fullmatch(r'[A-Za-z_]\w*', name):
        raise ValueError('Name the output to remove.')
    for row in sections(source):
        if row['name'] != 'methodSignature':
            continue
        body = row['body']
        found = re.search(r'(?m)^[ \t]*output\s+[\w<>, ]+?\s+' + re.escape(name) + r'\s+source\s+[^;]+;[ \t]*\r?\n?', body)
        if not found:
            raise ValueError(f"There is no output called '{name}'")
        start = row['open'] + 1 + found.start()
        return source[:start] + source[start + len(found.group(0)):], f'Removed output {name}', {}
    raise ValueError('The model has no methodSignature')


def _passthrough(method: dict, row: dict, source: str) -> tuple[str, str]:
    outputs = [o['name'] for o in method.get('outputs', [])]
    port = next((p for p in PASS_THROUGH_INPUTS if p in row['binding_spans']), None)
    if len(outputs) != 1 or port is None:
        raise ValueError('It has no single input that can stand in for its output')
    start, end = row['binding_spans'][port]
    return outputs[0], source[start:end].strip()


def _suppress_with_dependants(root: Path, source: str, name: str) -> tuple[str, str, dict]:
    """Suppress ``name`` and every module that reads it, directly or through others (audit PF-035, SolidWorks' suppress with children).
    The readers go first, the deepest first, so each is suppressed while nothing live reads it; one command, so one Undo brings all back."""
    order: list[str] = []
    seen: set[str] = set()

    def visit(current: str) -> None:
        for user in _references(source, current, _rows(source)):
            if user.startswith('(') or user in seen:
                continue
            seen.add(user)
            visit(user)
            order.append(user)

    visit(name)
    changed = source
    for current in [*order, name]:
        # Round 3 PF-035 (2026-12-09): when the model output shows one of them (the last feature, as usual), the output steps back to that
        # module's input as it is suppressed, the way Suppress anyway does, so the chain can go however deep the output sits
        users = _references(changed, current, _rows(changed))
        bypass = _only_outputs(users) and not _spare_outputs(changed, current)
        changed, _, _ = suppress_module(root, changed, {'name': current, 'bypass': bypass})
    return changed, f'Suppressed {name}' + (f' and {len(order)} that use it ({", ".join(order)})' if order else ''), {}


def suppress_module(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    name = params['name']
    if params.get('cascade'):
        return _suppress_with_dependants(root, source, name)
    rows = _rows(source)
    row = _row(source, name)
    users = _references(source, name, rows)
    meta: dict = {}
    edits: list[tuple[int, int, str]] = []
    if _only_outputs(users) and not params.get('bypass') and _spare_outputs(source, name):   # only shown as a model output: the output steps aside with it and comes back when the module does
        outputs = _output_statements(source, name)
        meta = {'outputs': [text for _, _, text in outputs]}
        edits += [(start, end, '') for start, end, _ in outputs]
        users = {}
    if users:
        if not params.get('bypass'):
            raise ValueError(f"Cannot suppress '{name}': used by {', '.join(users)}. "
                             "Suppress those first, or pass bypass: true to feed them its input instead")
        if '(other statement)' in users:
            raise ValueError(f"Cannot bypass '{name}': a statement that is not a module reads it")
        method = _method(root, row['class'])
        try:
            output, expression = _passthrough(method, row, source)
        except ValueError as error:
            raise ValueError(f"Cannot bypass '{name}': {error}")
        replacement = expression if re.fullmatch(r'[\w.]+', expression) else f'({expression})'
        changed_ports: dict[str, list[str]] = {}
        for user in users:
            if user == '(model output)':
                continue
            other = rows[user]
            for port, (start, end) in other['binding_spans'].items():
                text = source[start:end]
                reads = re.findall(r'(?<![\w.])' + re.escape(name) + r'\.(\w+)', text)
                if not reads:
                    continue
                if any(r != output for r in reads):
                    raise ValueError(f"Cannot bypass '{name}': '{user}' reads an output other than '{output}'")
                edits.append((start, end, re.sub(r'(?<![\w.])' + re.escape(name) + r'\.' + re.escape(output) + r'\b', replacement, text)))
                changed_ports.setdefault(user, []).append(port)
        meta = {'out': output, 'expr': replacement, 'users': changed_ports}
        if '(model output)' in users:   # the model output moves to the module's input, so the result stays visible
            if not re.fullmatch(r'[A-Za-z_]\w*\.\w+', expression):
                raise ValueError(f"Cannot bypass '{name}': the model output cannot point at '{expression}'")
            for start, end in users['(model output)']:
                edits.append((start, end, f'algorithm.{expression}'))
            meta['output'] = {'expr': expression, 'out': output}
    pieces = _ranges(source, row)
    for index, (start, end) in enumerate(pieces):
        text = source[start:end]
        if '*/' in text or '/*' in text:
            raise ValueError(f"Cannot suppress '{name}': its text contains a comment")
        header = json.dumps(meta if index == 0 else {}, separators=(',', ':'))
        edits.append((start, end, f'/*@suppressed {name} {header} ::{text}*/'))
    return _apply(source, edits), f'Suppressed {name}' + (' (inputs routed to its users)' if meta else ''), {}


def unsuppress_module(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    name = params['name']
    blocks = _suppressed(source).get(name)
    if not blocks:
        raise ValueError(f"'{name}' is not suppressed")
    meta = json.loads(blocks[0][2])
    changed = _apply(source, [(m.start(), m.end(), m[3]) for m in blocks])
    if meta.get('outputs'):   # the model outputs that were set aside with the module go back at the end of the signature
        signature = next((row for row in sections(changed) if row['name'] == 'methodSignature'), None)
        if signature:
            at = signature['end'] - 1
            lines = ''.join(f'    {text}\n' for text in meta['outputs'] if text not in changed)
            changed = changed[:at] + ('' if changed[:at].endswith('\n') else '\n') + lines + changed[at:]
    if meta.get('output'):   # point the model output back at this module
        signature = next((row for row in sections(changed) if row['name'] == 'methodSignature'), None)
        found = signature and re.search(r'(?<![\w.])algorithm\.' + re.escape(meta['output']['expr']) + r'(?![\w.])', mask(changed)[signature['open']:signature['end']])
        if found:
            at = signature['open']
            changed = changed[:at + found.start()] + f"algorithm.{name}.{meta['output']['out']}" + changed[at + found.end():]
    if meta.get('users'):
        rows = _rows(changed)
        edits = []
        for user, ports in meta['users'].items():
            if user not in rows:
                continue
            for port in ports:
                span = rows[user]['binding_spans'].get(port)
                if span:
                    text = changed[span[0]:span[1]]
                    edits.append((*span, re.sub(r'(?<![\w.])' + re.escape(meta['expr']) + r'(?!\w)', lambda _: f"{name}.{meta['out']}", text)))
        changed = _apply(changed, edits)
    return changed, f'Restored {name}', {}



# ------------------------------------------------------------------ parameters
TYPED_NAME = re.compile(r'^\s*#?([A-Za-z_]\w*)\s*=(?!=)\s*(.+?)\s*$', re.S)


def _config_rows(source: str) -> list[dict]:
    return _parameter_rows(_block(_without_comments(source), 'configuration'))


def _section(source: str, name: str) -> dict:
    found = next((row for row in sections(source) if row['name'] == name), None)
    if not found:
        raise ValueError(f'This MT file has no {name} section')
    return found


def _statement_span(source: str, section_name: str, pattern: str) -> tuple[int, int] | None:
    section = _section(source, section_name)
    offset = section['open'] + 1
    for statement in statements(section['body']):
        if re.match(pattern, mask(statement)):
            return offset + (len(statement) - len(statement.lstrip())), offset + len(statement.rstrip())
        offset += len(statement)
    return None


def _input_users(source: str, name: str) -> list[str]:
    """Modules (and other statements) of the algorithm that read ``inputs.<name>``."""
    section = _algorithm(source)
    masked = mask(source)
    owners = [(start, end, key) for key, row in _rows(source).items() for start, end in _ranges(source, row)]
    users: list[str] = []
    body = masked[section['open'] + 1:section['end'] - 1]
    for match in re.finditer(r'(?<![\w.])inputs\.' + re.escape(name) + r'\b', body):
        position = section['open'] + 1 + match.start()
        owner = next((key for start, end, key in owners if start <= position < end), '(other statement)')
        if owner not in users:
            users.append(owner)
    users += [f'{other} (suppressed)' for other in _suppressed_readers(source, r'(?<![\w.])inputs\.' + re.escape(name) + r'\b')]
    return users


def list_parameters(source: str) -> list[dict]:
    try:
        rows = _config_rows(source)
        return [{'name': row['name'], 'type': row['type'], 'default': row['default'], 'required': row['required'],
                 'users': _input_users(source, row['name'])} for row in rows]
    except ValueError:
        return []


def _one_line(source: str, section: dict) -> bool:
    """A block written on one line: `configuration { }`, as the New file templates have it."""
    return '\n' not in source[section['open']:section['end']]


def _append_line(source: str, section: dict, line: str, indent: str) -> str:
    """`line` as the last statement of a block, on a line of its own before the closing brace. A block written on one line
    (`configuration { }`) is opened up first, so its closing brace goes on a line of its own as everywhere else in the file: Drive joints
    wrote `configuration {` + newline + `parameter ...; }` (hands-on HA-20, 2026-12-08)."""
    close = section['end'] - 1
    if not _one_line(source, section):
        at = close
        while at > section['open'] + 1 and source[at - 1].isspace():
            at -= 1
        return source[:at] + f'\n{indent}{line}' + source[at:]
    start = source.rfind('\n', 0, section['open']) + 1
    outer = re.match(r'[ \t]*', source[start:])[0]
    body = source[section['open'] + 1:close].strip()
    kept = f'\n{indent}{body}' if body else ''
    return source[:section['open'] + 1] + kept + f'\n{indent}{line}\n{outer}' + source[close:]


def _declare(source: str, name: str, kind: str, default: str) -> str:
    """Add ``parameter <kind> <name> default <default>;`` and its methodSignature value, or set an existing default."""
    from mtstudio.studio.studio_configuration import parameter_default_span
    parse_expression(default)
    if not NAME.match(name):
        raise ValueError(f"'{name}' is not a valid parameter name")
    if not any(row['name'] == name for row in _config_rows(source)):      # a new parameter: its name must be a usable MT name
        from mtstudio.language.mt_names import check_name
        check_name(name, 'parameter name')
    if any(row['name'] == name for row in _config_rows(source)):
        _, start, end = parameter_default_span(source, name)
        return source[:start] + f'default {default.strip()}' + source[end:]
    if name in _rows(source) or name in _suppressed(source):
        raise ValueError(f"'{name}' is already the name of a module")
    config = _section(source, 'configuration')
    indent = '    '
    first = re.search(r'\n([ \t]+)parameter\b', source[config['open']:config['end']])
    if first:
        indent = first[1]
    changed = _append_line(source, config, f'parameter {kind} {name} default {default.strip()};', indent)
    signature = _section(changed, 'methodSignature')
    if SHORT_VALUES.search(changed[signature['open']:signature['end']]):
        return changed                    # `values configuration;` already exposes every parameter: a new one needs no value line
    values = list(re.finditer(r'(?m)^([ \t]*)value\s[^;]*;', changed[signature['open']:signature['end']]))
    if values:
        last = values[-1]
        pos = signature['open'] + last.end()
        line = f'\n{last[1]}value {kind} {name} source configuration.{name};'
    elif _one_line(changed, signature):
        return _append_line(changed, signature, f'value {kind} {name} source configuration.{name};', '    ')
    else:
        pos = signature['open'] + 1
        line = f'\n    value {kind} {name} source configuration.{name};'
    return changed[:pos] + line + changed[pos:]


def add_parameter(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    changed = _declare(source, params['name'], params.get('type', 'Length'), str(params['default']))
    return changed, f"Added parameter {params['name']}", {'name': params['name']}


def edit_parameter(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    if not any(row['name'] == params['name'] for row in _config_rows(source)):
        raise ValueError(f"No parameter named '{params['name']}'")
    return _declare(source, params['name'], '', str(params['default'])), f"Set {params['name']} to {params['default']}", {}


def set_parameters(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    values = params.get('values') or {}
    if not values:
        raise ValueError('Give at least one parameter value')
    for name, value in values.items():
        names = [row['name'] for row in _config_rows(source)]
        if name not in names:
            raise ValueError(f"No parameter named '{name}'. The parameters are: {', '.join(names) or 'none'}. A size or other input of a module (such as sizeZ of base) is not a parameter: change it with module.edit, or the draft_set_input tool.")
        source = _declare(source, name, '', _in_unit_of(source, name, str(value)))
    return source, f'Set {len(values)} parameter(s)', {}


NUMBER_WITH_UNIT = re.compile(r'^\s*(-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)\s*([A-Za-z]*)\s*$')


def _in_unit_of(source: str, name: str, text: str) -> str:
    """A parameter's default and its domain share one unit, so a value given in another unit ("0.08 m" for a parameter in mm) is written in the parameter's own:
    otherwise the domain check compares 0.08 with 10 and refuses a value that is in range. A bare number is taken to be in the parameter's unit. Anything else
    (an expression, an unknown unit) is left as it was written."""
    from mtstudio.language.point_line_evaluator import ANGLE_UNITS, LENGTH_UNITS
    from mtstudio.studio.studio_configuration import parameter_default_span
    try:
        _, start, end = parameter_default_span(source, name)
    except ValueError:
        return text
    current = NUMBER_WITH_UNIT.match(source[start:end].replace('default', '', 1))
    given = NUMBER_WITH_UNIT.match(text)
    if not current or not given or not current[2]:
        return text
    table = LENGTH_UNITS if current[2] in LENGTH_UNITS else ANGLE_UNITS if current[2] in ANGLE_UNITS else None
    if table is None or given[2] == current[2]:
        return text
    if not given[2]:
        return f'{given[1]} {current[2]}'
    if given[2] not in table:
        return text
    return f'{float(given[1]) * table[given[2]] / table[current[2]]:.10g} {current[2]}'


def delete_parameter(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    name = params['name']
    if not any(row['name'] == name for row in _config_rows(source)):
        raise ValueError(f"No parameter named '{name}'")
    users = _input_users(source, name)
    if users:
        raise ValueError(f"Cannot delete parameter '{name}': used by {', '.join(users)}")
    first = _statement_span(source, 'configuration', r'\s*parameter\s+\S+\s+' + re.escape(name) + r'\b')
    second = _statement_span(source, 'methodSignature', r'\s*value\s+\S+\s+' + re.escape(name) + r'\s+source\s+configuration\.' + re.escape(name) + r'\b')
    edits = [(*_line_cut(source, *span), '') for span in (first, second) if span]
    return _apply(source, edits), f'Deleted parameter {name}', {}


# Audit AS-006 (2026-12-08): Drive, Study, Reach and Trace move a joint through a document parameter it reads (assembly_study.joint_parameters), so a joint
# inserted from its panel had to be bound to one by hand before it could move. A joint with one motion now gets its own parameter as it is inserted, in
# the same edit (one undo step): revolute1.angle = inputs.revolute1_angle. Ball and planar joints move in two or three ways and are left as they are.
# class -> (driving input, unit word for the parameter name, input of the lower stop, of the upper stop, domain when no stops are typed)
DRIVEN_JOINTS = {
    'RevoluteJoint': ('angle', 'angle', 'angleMin', 'angleMax', '[-360 deg,360 deg]'),
    'RotateJoint': ('angle', 'angle', 'angleMin', 'angleMax', '[-360 deg,360 deg]'),
    'CylindricalJoint': ('angle', 'angle', 'angleMin', 'angleMax', '[-360 deg,360 deg]'),
    'PinSlotJoint': ('angle', 'angle', 'angleMin', 'angleMax', '[-360 deg,360 deg]'),
    'ScrewJoint': ('angle', 'angle', 'angleMin', 'angleMax', '[-3600 deg,3600 deg]'),
    'SliderJoint': ('offset', 'offset', 'offsetMin', 'offsetMax', None),
    'GearCoupling': ('driverAngle', 'angle', None, None, '[-360 deg,360 deg]'),
    'RackPinion': ('driverAngle', 'angle', None, None, '[-360 deg,360 deg]'),
    'CamFollower': ('camAngle', 'angle', None, None, '[-360 deg,360 deg]'),
}
DRIVE_LITERAL = re.compile(r'^\s*-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?\s*([A-Za-z]*)\s*$')


def _drive_parameter(source: str, class_name: str, name: str, bindings: dict) -> tuple[str, dict]:
    """The joint's driving input as a new document parameter ``<joint>_angle`` (or ``_offset``), its default what was typed (else 0) and its domain the
    joint's stops when both are typed numbers, else the input's own range. An input already bound to an expression (a parameter, a formula) is kept."""
    spec = DRIVEN_JOINTS.get(class_name.split('.')[-1])
    if not spec:
        return source, bindings
    port, word, low, high, domain = spec
    typed = str(bindings.get(port, '') or '').strip()
    if typed and not DRIVE_LITERAL.match(typed):
        return source, bindings
    kind = 'Angle' if word == 'angle' else 'Length'
    unit = 'deg' if kind == 'Angle' else 'mm'
    default = (typed if DRIVE_LITERAL.match(typed)[1] else f'{typed} {unit}') if typed else f'0 {unit}'
    stops = [str(bindings.get(key, '') or '').strip() for key in (low, high) if key]
    if len(stops) == 2 and all(stop and DRIVE_LITERAL.match(stop) and DRIVE_LITERAL.match(stop)[1] for stop in stops):
        domain = f'[{stops[0]},{stops[1]}]'
    taken = {row['name'] for row in _config_rows(source)} | set(_rows(source)) | set(_suppressed(source)) | {name}
    parameter, count = f'{name}_{word}', 2
    while parameter in taken:
        parameter, count = f'{name}_{word}_{count}', count + 1
    source = _declare(source, parameter, kind, default)
    if domain:
        source = re.sub(rf'(parameter\s+{kind}\s+{re.escape(parameter)})\s+default\b', lambda match: f'{match[1]} domain {domain} default', source, count=1)
    return source, {**bindings, port: f'inputs.{parameter}'}


def _lift_named_values(root: Path, source: str, class_name: str, bindings: dict) -> tuple[str, dict]:
    """``width = 40`` as a binding creates the parameter ``width`` (default 40) and binds ``inputs.width``."""
    known = {p['name']: p for p in _method(root, class_name).get('parameters', [])}
    lifted = dict(bindings)
    for port, text in bindings.items():
        match = TYPED_NAME.match(str(text)) if text is not None else None
        if not match:
            continue
        kind = known[port]['type'] if port in known else PLACE_PORTS.get(port, 'Length')
        source = _declare(source, match[1], kind, match[2])
        lifted[port] = f'inputs.{match[1]}'
    return source, lifted


# ------------------------------------------------------------------ sketches
def _list_text(items: list[str], indent: str) -> str:
    """A list literal with one entry per line, so a sketch reads as a list of statements in the code view."""
    if not items:
        return '[]'
    return '[\n' + ',\n'.join(f'{indent}  {item}' for item in items) + f'\n{indent}]'


def _sketch_plane(root: Path, source: str, plane: dict, after: str | None = None) -> tuple[str, str]:
    """The expression for the plane a new sketch sits on, adding the reference plane module if the model does not have it yet."""
    if plane.get('ref'):
        return source, parse_expression(plane['ref']) and str(plane['ref']).strip()
    if plane.get('orientation'):
        orientation = str(plane['orientation']).upper()
        if orientation not in ('XY', 'XZ', 'YZ'):
            raise ValueError('A sketch plane orientation is XY, XZ or YZ')
        for name, row in _rows(source).items():
            if row['class'] == 'Geometry.Planes.StandardPlane' and source[slice(*row['binding_spans'].get('orientation', (0, 0)))].strip('" ').upper() == orientation:
                return source, f'{name}.plane'
        taken = set(_rows(source)) | set(_suppressed(source))
        base, name, count = f'plane_{orientation.lower()}', f'plane_{orientation.lower()}', 2
        while name in taken:
            name, count = f'{base}_{count}', count + 1
        source, _, extra = insert_module(root, source, {'class': 'Geometry.Planes.StandardPlane', 'name': name, 'bindings': {'orientation': f'"{orientation}"'},
                                                        **({'after': after} if after else {})})
        return source, f"{extra['name']}.plane"
    face = plane.get('face')
    if face:
        source, _, extra = insert_module(root, source, {**_face_plane(root, source, face), **({'after': after} if after else {})})
        return source, f"{extra['name']}.plane"
    raise ValueError('A new sketch needs a plane: orientation, ref or face')


def _face_plane(root: Path, source: str, face: dict) -> dict:
    """The module for a plane on a face clicked in the 3D view (point and outward normal in metres, and the module whose solid was clicked):
    PlaneFromFace on that module's solid output with the click as a Pick, so the plane follows the face when the part changes; PlaneOnFace
    with the numbers when the clicked object is not a module's solid of this file."""
    point, normal = [float(value) for value in face['point']], [float(value) for value in face['normal']]
    row = _rows(source).get(str(face.get('module') or ''))
    port = None
    if row:
        try:
            port = next((o['name'] for o in _method(root, row['class']).get('outputs', []) if o['type'] == 'Solid'), None)
        except ValueError:
            port = None
    if port:
        pick = f"Pick({', '.join(f'{value:.9g}' for value in point + normal)})"   # metres; resolve_picks writes it in mm
        return {'class': 'Geometry.Planes.PlaneFromFace', 'bindings': {'solid': f"{face['module']}.{port}", 'at': f'[{pick}]'}}
    bindings = {key: f'{value:.9g} m' for key, value in zip('xyz', point)} | {f'n{axis}': f'{value:.9g}' for axis, value in zip('xyz', normal)}
    return {'class': 'Geometry.Planes.PlaneOnFace', 'bindings': bindings}


def plane_on_face(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    """Plane on face from the 3D view: a reference plane module on the clicked face (see _face_plane)."""
    insert = _face_plane(root, source, params)
    if params.get('after'):
        insert['after'] = params['after']      # the History marker
    changed, message, extra = insert_module(root, source, insert)
    return changed, message, extra


def commit_sketch(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    """Write the sketch editor's result as one Sketch module: a new one on a plane, or new statements for an existing one."""
    entities = [str(row) for row in params.get('entities') or []]
    if not entities:
        raise ValueError('The sketch is empty')
    dimensions = []
    for text in params.get('dimensions') or []:
        named = TYPED_NAME.match(str(text))
        if named:      # `height = 120 mm` typed as a dimension makes a model parameter
            source = _declare(source, named[1], 'Length', named[2])
            dimensions.append(f'inputs.{named[1]}')
        else:
            parse_expression(str(text))
            dimensions.append(str(text).strip())
    angles = []
    for text in params.get('angles') or []:
        named = TYPED_NAME.match(str(text))
        if named:      # `tilt = 30 deg` typed as an angle makes a model parameter
            source = _declare(source, named[1], 'Angle', named[2])
            angles.append(f'inputs.{named[1]}')
        else:
            parse_expression(str(text))
            angles.append(str(text).strip())
    indent = _indent(source, _rows(source))
    entity_text = _list_text([json.dumps(row) for row in entities], indent)
    dimension_text = _list_text(dimensions, indent) if dimensions else None
    angle_text = _list_text(angles, indent) if angles else None
    linked = {'references': '[' + ', '.join(params['references']) + ']'} if 'references' in params else {}
    def with_included_edges(text, name):
        if not any(row.startswith('include ') for row in entities):
            return text
        section = next(row for row in sections(text) if row['name'] == 'methodSignature')
        if re.search(r'\bsource\s+algorithm\.' + re.escape(name) + r'\.included\s*;', section['body']):
            return text
        label = _free_name(text, name + '_edges')
        at = section['end'] - 1
        return text[:at] + f'\n    output List<Curve> {label} source algorithm.{name}.included;\n' + text[at:]

    if params.get('name'):
        changed, _, _ = edit_module(root, source, {'name': params['name'], 'bindings': {'entities': entity_text, 'dimensions': dimension_text, 'angles': angle_text, **linked}})
        return with_included_edges(changed, params['name']), f"Updated sketch {params['name']}", {'name': params['name']}
    after = params.get('after')      # the History marker: the sketch (and a reference plane made for it) goes in after that feature
    known = set(_rows(source))
    source, plane = _sketch_plane(root, source, params.get('plane') or {}, after)
    if after and plane.split('.')[0] not in known and plane.split('.')[0] in _rows(source):
        after = plane.split('.')[0]      # a plane made just now sits right after the marker, and the sketch after the plane that it reads
    bindings = {**linked, 'plane': plane, 'entities': entity_text, **({'dimensions': dimension_text} if dimension_text else {}), **({'angles': angle_text} if angle_text else {})}
    changed, _, extra = insert_module(root, source, {'class': 'Geometry.Sketches.Sketch', 'name': params.get('label'), 'bindings': bindings, **({'after': after} if after else {})})
    return with_included_edges(changed, extra['name']), f"Added sketch {extra['name']}", {'name': extra['name']}


def pcb_layer_sketch(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    """Convert the finished Gerber artwork into a regular editable MT sketch."""
    import math
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Line
    from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
    from mtstudio.kernel.geometry_kernel import _boolean_shape
    from mtstudio.kernel.geometry_surface_recipes import edges_of
    from mtstudio.kernel.ops.make import GERBER, _library_file
    from mtstudio.kernel.ops.insert_options import artwork_face, parse_gerber_artwork
    from mtstudio.kernel.sketch import length_text
    file = _library_file(params.get('path'), GERBER + ('.gtl', '.gbl', '.gto', '.gts', '.gbs', '.gtp', '.gbp'), 'Gerber layer')
    merged = None
    for piece in parse_gerber_artwork(file.read_text(encoding='utf-8-sig'), polarity=True):
        face = artwork_face(piece)
        if face is None:
            continue
        if piece[0].startswith('clear_'):
            if merged is not None:
                merged = _boolean_shape('difference', merged, face)
        else:
            merged = face if merged is None else _boolean_shape('union', merged, face)
    if merged is None:
        raise ValueError('The layer has no exposed artwork')
    unify = ShapeUpgrade_UnifySameDomain(merged, True, True, True)
    unify.Build()
    entities, points = [], {}
    def point(p):
        key = (round(p.X(), 10), round(p.Y(), 10))
        if key not in points:
            points[key] = f'p{len(points)+1}'
            entities.append(f'point {points[key]} {length_text(key[0])} {length_text(key[1])}')
        return points[key]
    for i, edge in enumerate(edges_of(unify.Shape())):
        curve = BRepAdaptor_Curve(edge)
        a, b = curve.FirstParameter(), curve.LastParameter()
        if curve.GetType() == GeomAbs_Line:
            entities.append(f'line line{i} {point(curve.Value(a))} {point(curve.Value(b))}')
        elif curve.GetType() == GeomAbs_Circle:
            circle = curve.Circle()
            centre = point(circle.Location())
            if b-a > 2*math.pi-1e-7:
                entities.append(f'circle circle{i} {centre} {length_text(circle.Radius())}')
            else:
                ends = [point(curve.Value(t)) for t in (a,b)]
                if circle.Axis().Direction().Z() < 0:
                    ends.reverse()
                entities.append(f'arc arc{i} {centre} {ends[0]} {ends[1]}')
    source, plane = _sketch_plane(root, source, {'orientation': 'XY'})
    height = str(params.get('height') or '0 mm')
    if height != '0 mm':
        source, _, offset = insert_module(root, source, {'class': 'Geometry.Planes.OffsetPlane', 'bindings': {'plane': plane, 'distance': height}})
        plane = offset['name'] + '.plane'
    return commit_sketch(root, source, {'entities': entities, 'plane': {'ref': plane}, 'label': params.get('label')})


def commit_sketch3d(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    """Write the 3D sketch editor's statements (point NAME X Y Z, line, arc, spline) as one Sketch3D module: a new one, or new statements for an existing one."""
    entities = [str(row).strip() for row in params.get('entities') or [] if str(row).strip()]
    if not entities:
        raise ValueError('The 3D sketch is empty')
    if not any(row.split()[0] in ('line', 'arc', 'spline') for row in entities):
        raise ValueError('A 3D sketch needs at least one line, arc or spline')
    entity_text = _list_text([json.dumps(row) for row in entities], _indent(source, _rows(source)))
    if params.get('name'):
        changed, _, _ = edit_module(root, source, {'name': params['name'], 'bindings': {'entities': entity_text}})
        return changed, f"Updated 3D sketch {params['name']}", {'name': params['name']}
    insert = {'class': 'Geometry.Sketches.Sketch3D', 'name': params.get('label'), 'bindings': {'entities': entity_text}}
    if params.get('after'):
        insert['after'] = params['after']
    changed, _, extra = insert_module(root, source, insert)
    return changed, f"Added 3D sketch {extra['name']}", {'name': extra['name']}


# ------------------------------------------------------------------ parameter sweep
def _shape_rows(meshes: list) -> list:
    """The solids of a variant to draw (the gallery's pictures, its 3D compare): id, label, colour, triangles and vertices rounded to 10 um."""
    return [{**{key: m[key] for key in ('id', 'label', 'color') if key in m}, 'triangles': m['triangles'],
             'vertices': [[round(c, 5) for c in v] for v in m['vertices']]} for m in meshes if m.get('vertices') and m.get('triangles')]


def _measure(root: Path, relative: str, trial: str, entry: dict, shapes: bool = False) -> dict:
    """Build `trial` (the model's text with changed values) and add to `entry` what it made: ok, solids, volume (m3), size (m), mass (kg, from
    the bodies with a material) and seconds; or ok False and the error."""
    import time
    from mtstudio.studio.studio_library_workspace import evaluate_library_workspace
    began = time.perf_counter()
    entry['ok'] = False
    try:
        result = evaluate_library_workspace(root, {'source_path': relative, 'source': trial, 'parameter_values': {}})
        meshes = result['wireframe'].get('meshes', [])
        if result['warnings']:
            entry['error'] = '; '.join(result['warnings'])[:300]
        else:
            entry.update(ok=True, solids=len(meshes), volume=sum(m.get('volume', 0) for m in meshes))
            bounds = [m['bounds'] for m in meshes if m.get('bounds')]
            if bounds:
                entry['size'] = [max(b[i + 3] for b in bounds) - min(b[i] for b in bounds) for i in range(3)]
            weighed = [m for m in meshes if m.get('density')]
            if weighed:      # kg, from the bodies that have a material (the sweep chart can plot mass); `weighed` says how many of them
                entry.update(mass=sum(m.get('volume', 0) * m['density'] for m in weighed), weighed=len(weighed))
            if shapes:
                entry['meshes'] = _shape_rows(meshes)
    except ValueError as error:
        entry['error'] = str(error)[:300]
    entry['seconds'] = round(time.perf_counter() - began, 2)
    return entry


def variant_source(root: Path, source: str, variant: dict) -> str:
    """The model's text as one variant makes it. {'configuration': name} is a configuration saved in the file, built as Apply makes it: its
    values, the features it suppresses, its materials and appearances. Otherwise {'values': {parameter: text}} sets those defaults only (a
    swept value, or a configuration an older MT Studio kept in the browser). Raises ValueError for a name or value the model does not have."""
    name = variant.get('configuration')
    if name:
        from mtstudio.studio.studio_configurations import KEY, apply_configuration, configurations_of
        if any(row['name'] == name for row in configurations_of(source)[KEY]):
            return apply_configuration(root, source, {'name': name})[0]
    known = {r['name'] for r in _config_rows(source)}
    trial = source
    for parameter, value in (variant.get('values') or {}).items():
        if parameter not in known:
            raise ValueError(f'No parameter named {parameter}')
        trial = _declare(trial, parameter, '', str(value))
    return trial


DIFFERENCE_SECONDS = 20      # as Optimise's compare: the colours are a bonus, never worth a long wait
DIFFERENCE_BODIES = 40


def variant_difference(root: Path, payload: dict) -> dict:
    """Explore > Gallery > Compare in 3D: the exact material removed and added going from variant `a` to variant `b` (each {parameter: value
    text}), as the Optimise preview gets it: {'difference': {'exact', 'removed', 'added', 'not_compared'} or {'exact': False, 'why'}}."""
    import threading
    from mtstudio.kernel.preview_difference import difference
    from mtstudio.studio.studio_source_editing import authored_workspace
    source, relative, params = payload['source'], payload['source_path'], payload.get('params') or {}

    def rows(variant):
        trial = variant_source(root, source, variant if isinstance(variant, dict) and ('configuration' in variant or 'values' in variant) else {'values': variant or {}})
        return (authored_workspace(Path(root), relative, trial).get('wireframe') or {}).get('meshes') or []
    before, after = rows(params.get('a')), rows(params.get('b'))
    built = lambda items: [row for row in items if row.get('build')]
    found = {}
    worker = threading.Thread(target=lambda: found.update(difference(relative, built(before), built(after), max_bodies=DIFFERENCE_BODIES, budget=DIFFERENCE_SECONDS - 2)), daemon=True)
    worker.start()
    worker.join(DIFFERENCE_SECONDS)
    result = found if not worker.is_alive() and found else {'exact': False, 'why': f'the comparison took longer than {DIFFERENCE_SECONDS} s'}
    return {'difference': {**result, 'not_compared': max(len(before) - len(built(before)), len(after) - len(built(after)))}}


def sweep_parameter(root: Path, payload: dict) -> dict:
    """Rebuild the model at several values of one parameter and report what holds at each. With `sets` ([{name, values: {parameter: text}}],
    the saved configurations) it builds each set instead, for the side-by-side comparison: {'sets': [{name, ok, volume, size, mass, ...}]}.
    With `meshes` every row or set also carries its solids to draw (Explore > Gallery)."""
    source, relative, params = payload['source'], payload['source_path'], payload.get('params') or {}
    shapes = bool(params.get('meshes'))      # Explore > Gallery draws each variant: send its solids too
    if 'sets' in params:
        sets = params['sets'] or []
        if not 1 <= len(sets) <= 12:
            raise ValueError('Compare between 1 and 12 configurations')
        known = {r['name'] for r in _config_rows(source)}
        out = []
        for item in sets:
            entry = {'name': str(item.get('name') or ''), **{key: item[key] for key in ('configuration', 'values') if key in item}}   # what makes it, for Apply and the difference
            try:
                trial = variant_source(root, source, item)
            except ValueError as error:      # a value that does not read, a parameter or feature gone: that set fails, the others still build
                out.append({**entry, 'ok': False, 'error': str(error)[:300]})
                continue
            out.append(_measure(root, relative, trial, entry, shapes))
        return {'sets': out}
    name = params['parameter']
    row = next((r for r in _config_rows(source) if r['name'] == name), None)
    if not row or row['default'] is None:
        raise ValueError(f"No parameter named '{name}' with a default to sweep")
    found = re.fullmatch(r'\s*-?[\d.]+(?:[eE][-+]?\d+)?\s*([A-Za-z]+)?\s*', row['default'])
    unit = (found[1] or '') if found else ''
    if 'values' in params:
        values = [str(v) for v in params['values']]
    else:
        low, high, steps = float(params['from']), float(params['to']), int(params.get('steps', 5))
        if not 2 <= steps <= 41:
            raise ValueError('steps must be between 2 and 41')
        values = [f'{low + (high - low) * i / (steps - 1):.6g}' for i in range(steps)]
    if not 1 <= len(values) <= 41:
        raise ValueError('Give between 1 and 41 values')
    rows = []
    for value in values:
        text = value if re.search(r'[A-Za-z]', value) or not unit else f'{value} {unit}'
        try:
            trial = _declare(source, name, '', text)
        except ValueError as error:
            rows.append({'value': text, 'ok': False, 'error': str(error)[:300], 'seconds': 0})
            continue
        rows.append(_measure(root, relative, trial, {'value': text}, shapes))
    return {'parameter': name, 'rows': rows, 'failed': sum(1 for r in rows if not r['ok'])}


# ------------------------------------------------------------------ catalog for the ribbon
def library_catalog(root: Path) -> list[dict]:
    """Insertable classes of the standard geometry library, grouped like its folders (06Solids -> Solids)."""
    return list(_library_catalog(*_library_key(root)))


@lru_cache(maxsize=4)
def _library_catalog(root: str, signature: tuple) -> tuple[dict, ...]:   # kept per library state, like the catalog itself
    with _catalog_lock:
        catalog = _catalog(root, signature)
    rows = []
    for method in catalog['methods']:
        path = method.get('source_path', '')
        match = re.match(r'Standard Library/Geometry/(\d+)([A-Za-z]+)/', path) or re.match(r'Standard Library/(Plugins)/[^/]+/[^/]+\.mt$', path)   # an enabled plugin's classes (studio_plugins) are a group of their own
        if not match or not method.get('selectable') or method.get('type_parameters') or not method.get('qualified_class'):
            continue
        summary = re.split(r'(?<=[.!?])\s', method.get('summary') or '', maxsplit=1)[0][:200]
        plugin = match[1] == 'Plugins'
        rows.append({'class': method['qualified_class'], 'name': method['mt_name'], 'group': 'Plugins' if plugin else match[2], 'order': 999 if plugin else int(match[1]),
                     'summary': summary, 'outputs': [{'name': o['name'], 'type': o['type']} for o in method.get('outputs', [])],
                     'inputs': _all_inputs(method), 'shows': _shows(method, root)})
    return tuple(sorted(rows, key=lambda row: (row['order'], row['name'])))


def _shows(method: dict, root: str) -> dict:
    """How the Browser shows the class: {section, kind, step}, worked out from the class and its knowledge file's `shows` exceptions."""
    from mtstudio.studio.class_presentation import presentation
    found = presentation(method, root)
    return {key: found[key] for key in ('section', 'kind', 'step', 'label') if key in found}

def _with_outputs(root: Path, modules: list[dict]) -> list[dict]:
    """The modules with the outputs of a class the ribbon's catalog does not hold (a part of the user's own project inserted into an
    assembly): without them the panels knew no `cap1.solid`, so a click on that part filled neither the part nor the parent of a mate."""
    standard = {row['class'] for row in library_catalog(root)}
    wanted = {module.get('class') for module in modules if module.get('class') and module.get('class') not in standard}
    if not wanted:
        return modules
    outputs = _class_outputs(*_library_key(root))
    facts = _class_facts(*_library_key(root))
    return [{**module, 'outputs': outputs[module['class']], **facts.get(module['class'], {})} if module.get('class') in wanted and module['class'] in outputs else module
            for module in modules]


SOLID_TYPES = ('Solid', 'List<Solid>')
WELD_WORDS = re.compile(r'Weld(?!ment)|Bead', re.I)
PASS_THROUGH = re.compile(r'\.(AssignMaterial|BodyAppearance|SetProperty|AssignPlasticRule|FaceAppearance)$')


@lru_cache(maxsize=4)
def _class_facts(root: str, signature: tuple) -> dict:
    """What the Browser needs to show a class the ribbon's catalog does not hold (a class of the project's own library, a Collections
    helper): `part` (a User Library class that makes a solid of its own: no solid goes in, so it is not a feature worked on a given body,
    and it is not a weld), `summary`, and `builds_on`, the standard class that makes its first solid output (the tree colours it by that)."""
    with _catalog_lock:
        catalog = _catalog(root, signature)
    methods = {method['qualified_class']: method for method in catalog['methods'] if method.get('qualified_class')}
    facts = {}
    for name, method in methods.items():
        if name.startswith('Geometry.'):
            continue
        outs = method.get('outputs', [])
        solid_in = any(row['type'] in SOLID_TYPES for row in (method.get('method_signature') or {}).get('geometry_inputs', [])) or \
            any(row['type'] in SOLID_TYPES for row in method.get('parameters', []))
        user = method.get('source_path', '').startswith('User Library/')
        weld = bool(WELD_WORDS.search(name.split('.')[-1])) or any(WELD_WORDS.search(row['name']) for row in outs)
        builds_on = _builds_on(Path(root), method, methods)
        shows = _shows(method, root)
        if builds_on in methods:                       # a project class takes the colour of the standard class that makes its body
            shows['kind'] = _shows(methods[builds_on], root)['kind']
        facts[name] = {'part': user and any(row['type'] in SOLID_TYPES for row in outs) and not solid_in and not weld,
                       'summary': method.get('summary', ''), 'builds_on': builds_on, 'shows': shows}
    return facts


def _builds_on(root: Path, method: dict, methods: dict, depth: int = 0) -> str | None:
    """The standard (Geometry.*) class whose module makes the class's first solid output, followed through project classes (4 deep)."""
    path = method.get('source_path')
    if not path or depth > 4:
        return None
    try:
        text = (root / path).read_text(encoding='utf-8-sig')
    except OSError:
        return None
    match = re.search(r'output\s+(?:List<)?Solid>?\s+\w+\s+source\s+algorithm\.(\w+)\.\w+', text)
    rows = _rows(text)
    row = rows.get(match[1]) if match else None
    for _ in range(8):   # a step that only passes the solid on (a material, an appearance, a property): the step before it made the body
        if not row or not PASS_THROUGH.search(row['class'] or '') or 'solid' not in row['binding_spans']:
            break
        start, end = row['binding_spans']['solid']
        source = re.match(r'\s*(\w+)\.\w+\s*$', text[start:end])
        row = rows.get(source[1]) if source else None
    cls = row and row['class']
    if not cls or cls.startswith('Geometry.'):
        return cls or None
    return _builds_on(root, methods[cls], methods, depth + 1) if cls in methods else None


@lru_cache(maxsize=4)
def _class_outputs(root: str, signature: tuple) -> dict:
    with _catalog_lock:
        catalog = _catalog(root, signature)
    # with an assembly's `parts` and what it holds, so the Browser folds a sub-assembly's parts out under its row (HA-07)
    return {method['qualified_class']: [{'name': o['name'], 'type': o['type'], **({'generated': o['generated'], 'members': o['members']} if o.get('generated') else {})}
                                        for o in _interface(method).get('outputs', [])]
            for method in catalog['methods'] if method.get('qualified_class')}


def _all_inputs(method: dict) -> list[dict]:
    """Typed geometry inputs (a profile, a plane, two points) followed by value inputs (a length with a default).
    A geometry input needs at least one connection; a value input is required only when it has no default."""
    signature = method.get('method_signature') or {}
    rows = [{'name': g['name'], 'type': g['type'], 'required': g.get('minimum', 1) >= 1, 'kind': 'geometry'} for g in signature.get('geometry_inputs', [])]
    rows += [{'name': p['name'], 'type': p['type'], 'required': bool(p.get('required')) and not p.get('default'), 'kind': 'value', 'default': p.get('default'),
              **({'unless': p['unless']} if p.get('unless') else {})} for p in method.get('parameters', [])]   # `required unless solids`: either one set will do
    seen, unique = set(), []
    for row in rows:
        if row['name'] not in seen:
            seen.add(row['name']); unique.append(row)
    return unique


def library_symbols(root: Path) -> list[dict]:
    """Every class in every library with the file that defines it, for go to definition, hover and live checks in the editor.
    Generic variants (Flatten<Point>) collapse into their base class."""
    return list(_library_symbols(*_library_key(root)))


@lru_cache(maxsize=4)
def _library_symbols(root: str, signature: tuple) -> tuple[dict, ...]:
    with _catalog_lock:
        catalog = _catalog(root, signature)
    rows = {}
    for method in catalog['methods']:
        base = (method.get('qualified_class') or '').split('<')[0]
        if not base or base in rows:
            continue
        rows[base] = {'class': base, 'name': method['mt_name'].split('<')[0], 'source_path': method.get('source_path', ''),
                      'summary': re.split(r'(?<=[.!?])\s', method.get('summary') or '', maxsplit=1)[0][:200],
                      'generic': bool(method.get('type_parameters')),
                      'inputs': _all_inputs(method),
                      'outputs': [{'name': o['name'], 'type': o['type']} for o in _interface(method).get('outputs', [])]}   # with an assembly's `parts` (HA-07)
    # files the method catalog leaves out (interfaces, for one) are still valid module classes: list them by path, without ports
    root = Path(root)
    taken = {row['source_path'] for row in rows.values()}
    for path in sorted(root.rglob('*.mt')):
        relative = path.relative_to(root).as_posix()
        if relative in taken:
            continue
        parts = class_parts(relative[:-3].split('/'))
        qualified = '.'.join(parts)
        if qualified and qualified not in rows:
            rows[qualified] = {'class': qualified, 'name': parts[-1], 'source_path': relative, 'summary': '', 'generic': False, 'inputs': [], 'outputs': [], 'ports_unknown': True}
    return tuple(sorted(rows.values(), key=lambda row: row['class']))

from mtstudio.studio.studio_document import clear_layout, delete_view, document_properties, save_view, set_layout, set_binder, set_display, set_favourites, set_fixed, set_folders, set_lightweight, set_rollback, set_freeze, set_properties, set_tags
from mtstudio.studio.studio_configurations import apply_configuration, save_configurations

def extract_module_class(root: Path, source: str, params: dict) -> tuple[str, str, dict]:
    from mtstudio.studio.studio_extraction import extract_modules
    return extract_modules(root, source, params)


# ------------------------------------------------------------------ registry
COMMANDS = {
    'commands.list': ('List every command', '', None),
    'module.describe': ('Inputs, defaults and outputs of an MT class', 'class: qualified class name', None),
    'part.bounds': ('The extent of a part of the library as it builds with its defaults, in its own coordinates (metres)', 'class: qualified class name', None),
    'module.list': ('Modules of the algorithm, in source order, with suppressed ones', '', None),
    'component.node': ('One component node: its part file (the class it is) and its transform (its placement), read as one', 'name', None),   # AS-014 round 3
    'assembly.mates': ('The assembly read as parts and mates: each part fixed, mated, in context, in its hole, placed or free (with loop counts), each mate with what it joins, how its target frame is given and the motion it leaves, the parts list, and what to change (skills/assembly-mating)', '', None),
    'module.catalog': ('Insertable classes of the geometry library, grouped for the ribbon', '', None),
    'module.symbols': ('Every library class with its source file, inputs and outputs, for the code editor', '', None),
    'module.insert': ('Add a module instance', 'class; name?; bindings?: {input: expression}; after?: module', insert_module),
    'module.plane_on_face': ('Add a reference plane on a face clicked in the 3D view: Plane from face on the solid of the clicked module, or Plane on face with numbers', 'point: [x, y, z]; normal: [nx, ny, nz] (metres); module?: the module whose solid was clicked', plane_on_face),
    'pcb.layer_sketch': ('Make an editable sketch from Gerber layer artwork', 'path; height?; label?', pcb_layer_sketch),
    'sketch.commit': ('Write a sketch as a Sketch module, new or existing', 'entities: [..]; dimensions?: [expression]; angles?: [expression]; name? (edit) | plane: {orientation | ref | face: {point, normal, module?}}; label?; after?: module', commit_sketch),
    'sketch3d.commit': ('Write a 3D sketch as a Sketch3D module, new or existing', 'entities: [point NAME X Y Z | line NAME P Q | arc NAME P M Q | spline NAME P1 P2 ...]; name? (edit) | label?; after?: module', commit_sketch3d),
    'history.upto': ('The draft as it was right after one feature, for replaying the history in 3D (the draft is not changed)', 'name: feature (module) name', None),
    'module.merge_series': ('Fold a chain of identical operations (same size holes, each on the result of the last) into one module over all the points', 'name?: any module of the chain (default: every chain)', merge_series),
    'module.inline_picks': ('Move picked-point modules of plain numbers (pick_17 and its six lines) to where they are used, as Pick(x, y, z, dx, dy, dz)', 'name?: one point module (default: all)', inline_picks),
    'module.expand': ('The reverse of tidy: split a merged hole list into one module per point, and write each inline Pick(...) as a point module', 'name?: one module (default: all)', expand_source),
    'module.tidy': ('Move picked-point modules inline, then merge chains of identical holes', '', tidy_source),
    'module.edit': ('Change, add or remove (null) input bindings, or show/hide the result in 3D', 'name; bindings?: {input: expression | null}; expose?: true | false; class?: another class to switch to first (Multiple radius)', edit_module),
    'module.rename': ('Rename a module and every reference to it', 'name; new_name', rename_module),
    'component.flexible': ('Sub-assembly rigid or flexible: its joint parameters lifted into this model (flexible) or left at its own values (rigid)', 'name; flexible?: true | false', flexible_component),
    'joint.pick_frame': ('Save a mate pick as a frame: a JointOrigin on the part at the picked point (snapped to the face), and the mate reads its point', 'name; side?: to | from', _pick_frame),
    'component.fix': ('Fix a part in place or Float it (free to move): a Component grounded input, or the file list of fixed parts for a part module', 'name; fixed?: true | false', set_fixed),
    'component.lightweight': ('Graphics only (lightweight): a component not built again while other parts are edited or driven (its last build is shown), or resolved', 'name | names: [..]; lightweight?: true | false', set_lightweight),
    'component.pattern': ('Component pattern in a row or round an axis: copies of a component, each placed a step on', 'name; count; dx?; dy?; dz? (mm); along? (an edge direction or its Pick) and spacing? (mm); kind?: row | circular; angle? (deg); cx?; cy? (mm); axisAt? (a Pick on an edge or round face) and axisBody? (the module clicked)', pattern_component),
    'cable.travel': ('Cable travel from one cable: the route copied at two values of the joint (steps ending _poseA, _poseB) and a Cable travel on the two', 'cable (a Cable run or a route step); joint; valueA; valueB (deg or mm); port? (the joint input); slack? (mm)', _cable_travel),   # tool guide TG-014
    'explode.auto': ('Auto explode: an exploded step for each mated part, along its mate, the part mated last first', 'distance? (mm, 50)', _auto_explode),   # AS-022 round 3
    'component.place': ('Place a component: its transform as placeDx/placeDy/placeDz/placeAngle on the part (or on its PlaceSolid, when the file places it with one)', 'name; dx?; dy?; dz? (mm); angle? (deg)', _component_place),   # AS-014
    'component.mirror': ('Mirror component: its mirror image across an origin plane', 'name; plane?: YZ | XZ | XY; offset? (mm)', mirror_component),   # audit AS-015 round 3
    'module.replace': ('Replace component: put another class on a module, keeping its name and the inputs the new class has', 'name; class', replace_module),
    'module.move': ('Move a module before or after another one; refused when a module would come before one it reads', 'name; before?: module | after?: module', move_module),
    'module.delete': ('Delete a module nothing else uses; cascade also deletes every module that reads it', 'name; cascade?: boolean', delete_module),
    'module.delete_plan': ('Delete, dry run: what deleting a module would take with it (the modules that read it, model outputs) and why a plain delete refuses; nothing changes', 'name', None),
    'module.suppress': ('Comment a module out, keeping its text; bypass routes its users to its input; cascade suppresses the modules that use it too', 'name; bypass?: boolean; cascade?: boolean', suppress_module),
    'module.unsuppress': ('Restore a suppressed module', 'name', unsuppress_module),
    'document.get': ('Units, precision, design properties and saved views kept in the file', '', None),
    'document.properties.set': ('Set units, precision and design properties kept in the file; empty text removes one', 'values: {units | precision | project | part_number | revision | author | organization | license | description: text; role: Part | Assembly}', set_properties),
    'document.view.save': ('Save a named camera view in the file (same name replaces it), with its section cuts', 'name; position: [x, y, z]; target: [x, y, z]; section: the cuts or null (optional)', save_view),
    'module.folder': ('Set the user folders of the Features list (only how the tree is drawn; the model does not change)', 'folders: [{name, members: [module]}]', set_folders),
    'document.favourites.set': ('Set the starred rows of the Browser (kept in the file; the model does not change)', 'favourites: ["module:Name" | "body:Key", ...]', set_favourites),
    'document.rollback.set': ('Keep where the roll-back bar is in the file (the Browser opens rolled back to it; the model does not change)', 'name?: feature the bar sits under; none = the end', set_rollback),
    'document.freeze.set': ('Put the freeze bar under a feature: it and every feature above it keep their last result and are not rebuilt (Round 3 PF-057)', 'name?: feature the bar sits under; none = no bar', set_freeze),
    'document.tags.set': ('Set the tags on features (kept in the file; the Browser filter finds them)', 'tags: {module: [tag, ...]}', set_tags),
    'document.binder.set': ('Set the design binder: notes, links and file paths kept in the file', 'entries: [{kind: note | link | file, title, target?}]', set_binder),
    'document.view.delete': ('Delete a saved view', 'name', delete_view),
    'document.layout.set': ("Keep a window layout in the file (panel widths, panes, ribbon pins, layout settings); opening the file offers it. The model ignores it", 'name; snapshot: {keys: {mt-...: text}, settings: {layout.*: value}}', set_layout),
    'document.layout.clear': ('Stop keeping a window layout in the file', '', clear_layout),
    'document.display.set': ('Set what the 3D view draws of the construction geometry (kept in the file; the model and its outputs do not change)',
                             'hide_construction?: [sketches | profiles | curves | lines | planes | points]; hidden_bodies?: [instance:port, ...] (replaces the list); hide? | show? | reset?: feature name', set_display),
    'configuration.save': ('Write the configuration table (and its rules) into the file: rows of parameter values, suppressed features, materials and appearances',
                           'rows?: [{name, values?: {parameter: expression}, features?: {module: true (suppressed) | false}, materials?: {module: material}, appearances?: {module: colour}}]; rules?: [{rule, enabled?}]',
                           save_configurations),
    'configuration.apply': ('Make a configuration of the file current: its parameter values, suppressed features, materials and appearances in one step', 'name', apply_configuration),
    'output.remove': ('Remove an output from the signature; the module that makes it stays', 'name', remove_output),
    'module.extract': ('Move modules into a new reusable class and put one instance of it in their place', 'class_name; names: [module, ...]', extract_module_class),
    'pick.words': ('Selector words that name picked faces on a solid, if every pick has one', 'solid: module.port; picks: [{point: [x, y, z], direction: [dx, dy, dz]}] (metres)', None),
    'pick.edge_words': ('Selector words that name picked edges on a solid by the two faces they join (edge:top/normal:-y), if every pick has one', 'solid: module.port; picks: [{point: [x, y, z]}] (metres)', None),
    'pick.corner_words': ('Selector words that name picked corners on a solid by the three faces that meet there (corner:top/normal:-x/normal:-y), if every pick has one', 'solid: module.port; picks: [{point: [x, y, z]}] (metres)', None),
    'parameter.list': ('Configuration parameters with their defaults and the modules that use them', '', None),
    'parameter.add': ('Add a configuration parameter', 'name; type?: Length; default: expression', add_parameter),
    'parameter.edit': ('Set a parameter default', 'name; default: expression', edit_parameter),
    'parameter.set': ('Set several parameter defaults at once', 'values: {name: expression}', set_parameters),
    'parameter.delete': ('Delete a parameter nothing uses', 'name', delete_parameter),
    'inspect.sweep': ('Rebuild at several values of a parameter and report what holds', 'parameter; from, to, steps? | values: [..]', None),
    'inspect.variant_difference': ('The exact material removed and added between two variants (Explore > Gallery)', 'a, b: {parameter: value} or {configuration: name} or {values: {...}}', None),
}

# Assemble > Position, Motion and Contact (positions, reach point, motion study and trace, contact sets): mtstudio/motion/assembly_study.py
from mtstudio.motion.assembly_study import EDIT_COMMANDS as _ASSEMBLY_EDITS, READ_COMMANDS as _ASSEMBLY_READS  # noqa: E402
COMMANDS.update({**_ASSEMBLY_EDITS, **{key: (row[0], row[1], None) for key, row in _ASSEMBLY_READS.items()}})
# Find limits, several joints driven in one run, a motion study as a table, contact checks without the pairs meant to touch (P13): mtstudio/motion/assembly_options_p13.py
from mtstudio.motion.assembly_options_p13 import READ_COMMANDS as _P13_READS  # noqa: E402
COMMANDS.update({key: (row[0], row[1], None) for key, row in _P13_READS.items()})
# Drag a part through its mates, stopping at contact (audit AS-017): mtstudio/motion/part_drag.py
from mtstudio.motion.part_drag import EDIT_COMMANDS as _DRAG_EDITS, READ_COMMANDS as _DRAG_READS  # noqa: E402
COMMANDS.update({**_DRAG_EDITS, **{key: (row[0], row[1], None) for key, row in _DRAG_READS.items()}})
# Edit in context: a component's inputs from picks on the other parts (audit AS-025): mtstudio/studio/edit_in_context.py
from mtstudio.studio.edit_in_context import READ_COMMANDS as _CONTEXT_READS  # noqa: E402
COMMANDS.update({key: (row[0], row[1], None) for key, row in _CONTEXT_READS.items()})
from mtstudio.studio.studio_knowledge_edit import KNOWLEDGE_COMMANDS   # knowledge.add, .edit, .remove, .review
COMMANDS.update(KNOWLEDGE_COMMANDS)


def _unknown(command: str) -> ValueError:
    near = [c for c in COMMANDS if c.split('.')[-1] == command.split('.')[-1] or command.split('.')[0] == c.split('.')[0]][:3]
    return ValueError(f"unknown command '{command}'" + (f'; did you mean {", ".join(near)}?' if near else ''))


def run_command(root: Path, payload: dict) -> dict:
    command = str(payload.get('command', ''))
    params = payload.get('params') or {}
    if command not in COMMANDS:
        raise _unknown(command)
    if command == 'commands.list':
        return {'commands': [{'id': key, 'summary': row[0], 'params': row[1]} for key, row in COMMANDS.items()]}
    if command == 'module.describe':
        return describe_module(root, params['class'])
    if command == 'part.bounds':
        return part_bounds(root, params['class'])
    if command == 'module.catalog':
        return {'classes': library_catalog(root)}
    if command == 'module.symbols':
        return {'classes': library_symbols(root)}
    source = payload['source']
    if command == 'module.list':
        return {'modules': _with_outputs(root, list_modules(source))}
    if command == 'assembly.mates':
        from mtstudio.harness.assembly_evaluators import mate_record
        from mtstudio.studio.assembly_mates import build_findings, findings
        found = mate_record(root, source)
        return {**found, 'findings': findings(found) + build_findings(root, payload.get('source_path') or '', source)}   # and the mates the build found undone (AS-002)
    if command == 'component.node':      # one component: its part file and its transform (audit AS-014 round 3)
        from mtstudio.studio.component_node import node
        return {'node': node(root, source, str(params.get('name') or ''))}
    if command == 'parameter.list':
        return {'parameters': list_parameters(source)}
    if command == 'module.delete_plan':
        return {'plan': delete_plan(source, params)}
    if command == 'knowledge.suggest':   # the kind a sentence most likely is, and the documents it names
        from mtstudio.studio.studio_knowledge_edit import suggest
        return suggest(root, payload.get('source_path') or '', str(params.get('statement') or ''), params.get('onto'))
    if command == 'knowledge.list':   # the knowledge objects of the text being edited, with their issues
        from mtstudio.studio.studio_knowledge import draft_knowledge
        return draft_knowledge(root, payload['source_path'], source)
    if command == 'document.get':
        return {'document': document_properties(source, root)}
    if command == 'history.upto':
        from mtstudio.studio.studio_history_replay import history_upto
        return history_upto(root, source, params)
    if command == 'inspect.sweep':
        return sweep_parameter(root, payload)
    if command == 'inspect.variant_difference':
        return variant_difference(root, payload)
    if command == 'pick.words':
        from mtstudio.studio.studio_pick_words import pick_words
        return pick_words(root, source, payload['source_path'], params)
    if command == 'pick.edge_words':
        from mtstudio.studio.studio_pick_words import pick_edge_words
        return pick_edge_words(root, source, payload['source_path'], params)
    if command == 'pick.corner_words':
        from mtstudio.studio.studio_pick_words import pick_corner_words
        return pick_corner_words(root, source, payload['source_path'], params)
    if command in _P13_READS:
        return _P13_READS[command][2](root, payload)
    if command in _ASSEMBLY_READS:
        return _ASSEMBLY_READS[command][2](root, payload)
    if command in _DRAG_READS:
        return _DRAG_READS[command][2](root, payload)
    if command in _CONTEXT_READS:
        return _CONTEXT_READS[command][2](root, payload)
    if command in ('module.extract', 'joint.pick_frame') or command in _ASSEMBLY_EDITS or command in _DRAG_EDITS or command in KNOWLEDGE_COMMANDS:
        params = {**params, 'source_path': payload['source_path']}
    changed, summary, extra = COMMANDS[command][2](root, source, params)
    if command == 'knowledge.edit_in':    # another file was changed and saved; the open model's text is as it was, so whether it builds is not this edit's business
        return {'source': changed, 'summary': summary, 'modules': _with_outputs(root, list_modules(changed)), 'parameters': list_parameters(changed), 'document': document_properties(changed, root), **extra}
    parse_descriptor(changed)
    from mtstudio.studio.studio_source_editing import authored_workspace
    result = authored_workspace(root, payload['source_path'], changed)
    if result.get('compilation_error'):
        raise ValueError(result['compilation_error'])
    if result.get('evaluation_error') and 'unresolved value input' not in result['evaluation_error']:
        raise ValueError(result['evaluation_error'])
    return {'source': changed, 'summary': summary, 'modules': _with_outputs(root, list_modules(changed)), 'parameters': list_parameters(changed), 'document': document_properties(changed, root), **extra}
