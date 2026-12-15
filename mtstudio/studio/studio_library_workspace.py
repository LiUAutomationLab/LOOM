"""Temporary MT workspaces; never save products, recipes, or library files."""
from __future__ import annotations
import copy
import re
from pathlib import Path
from mtstudio.language.kg2_methods import _block, _without_comments, compile_catalog
from mtstudio.language.mt_descriptor import DescriptorError, parse_descriptor, load_descriptor, qualified_name
from mtstudio.language.mt_descriptor_compile import Compiler, compile_descriptor, identifier
from mtstudio.language.point_line_evaluator import evaluate_point_line_recipe
from mtstudio.language.recipe_contract import seed_recipe, validate_recipe
from mtstudio.language.recipe_parameter_binding import normalize_recipe
from mtstudio.language.kg1_contract import validate_component_geometry
from mtstudio.studio.studio_library import library_source
from mtstudio.studio import load_progress
from mtstudio.studio.component_marks import mark as mark_components
from mtstudio.studio.spool_marks import mark as mark_spools
from mtstudio.language.mt_source_document import geometry_program, sections

def _parameters(entry, source):
    """The parameters of a file as the parser reads them, with every worked-out default as the number it comes to."""
    return _worked_out(_declared_parameters(entry, source), source)


def parameter_line(source: str, name: str) -> str:
    """'Line 12: ' for the declaration of a parameter, for a message about it."""
    from mtstudio.language.mt_source_document import mask
    found = re.search(r'\bparameter\s+[\w<>, ]+?\s+' + re.escape(name) + r'\b', mask(source))
    return f"Line {source.count(chr(10), 0, found.start()) + 1}: " if found else ''


_NUMERIC = {'Length', 'Angle', 'Real', 'Ratio', 'Integer'}
_PLACEHOLDERS = {'None', 'none', 'unresolved', 'Placeholder'}


def _plain_default(expression) -> bool:
    node = expression.get('operand') if expression.get('kind') == 'unary' else expression
    return node.get('kind') == 'number' or node.get('kind') == 'ref' and '.'.join(node['path']) in _PLACEHOLDERS


def _read_names(node):
    if isinstance(node, dict):
        if node.get('kind') == 'ref':
            return [node['path']] if len(node['path']) > 1 or node['path'][0] not in {'pi', 'tau', 'e'} else []
        node = list(node.values())
    return [path for part in node for path in _read_names(part)] if isinstance(node, list) else []


def _first_unit(node, units):
    if isinstance(node, dict):
        if node.get('kind') == 'number' and node.get('unit'):
            return node['unit']
        if node.get('kind') == 'ref' and node['path'][-1] in units:
            return units[node['path'][-1]]
    for part in node.values() if isinstance(node, dict) else node if isinstance(node, list) else ():
        unit = _first_unit(part, units) if isinstance(part, (dict, list)) else None
        if unit:
            return unit
    return None


def _worked_out(parameters, source, given=None):
    """`parameter Length h default parameters.w / 2;`: a default may use the parameters above it. A class used by another one works it out when it
    is called (mt_compute._call); the file itself refused it (MT review C5, 2026-12-13). `given` holds values set apart from the text (name -> (value,
    unit)), so a default that uses one of them follows it. The expression is kept in 'default_expression'."""
    if not given and all(row.get('default') is None or row['type'] not in _NUMERIC or _plain_default(row['default']) for row in parameters):
        return parameters
    from mtstudio.language.mt_compute import ComputeRuntime, Datum, cast
    from mtstudio.language.point_line_evaluator import ANGLE_UNITS, LENGTH_UNITS
    runtime, values, units, rows = ComputeRuntime({'methods': [], 'source_root': '.'}), {}, {}, []
    from mtstudio.language.mt_parameter_order import in_reading_order, reads
    try:
        ordered = in_reading_order(parameters)      # a parameter may read one below it (DM-068)
    except ValueError as exc:
        first = next(row for row in parameters if re.search(r'\b' + re.escape(row['id']) + r' reads\b', str(exc)))
        raise DescriptorError(f"{parameter_line(source, first['id'])}{exc}") from exc
    for row in ordered:
        expression, kind = row.get('default'), row['type']
        table = LENGTH_UNITS if kind == 'Length' else ANGLE_UNITS if kind == 'Angle' else {}
        if given and row['id'] in given:
            number, unit = given[row['id']]
            expression = {'kind': 'number', 'value': number, **({'unit': unit} if unit else {})}
        if expression is not None:
            worked = kind in _NUMERIC and not _plain_default(expression)
            unknown = next((path for path in _read_names(expression) if path[0] != 'configuration' or len(path) < 2 or path[1] not in values), None) if worked else None
            if unknown:
                name = unknown[1] if unknown[0] in {'configuration', 'inputs'} and len(unknown) > 1 else unknown[0]
                there = any(item['id'] == name for item in parameters)
                raise DescriptorError(f"{parameter_line(source, row['id'])}parameter {row['id']}: the default reads {'.'.join(unknown)}; "
                                      + (f'{name} has no value of its own' if there and unknown[0] == 'configuration' else f'write parameters.{name}' if there else f'there is no parameter {name}'))
            try:
                value = cast(runtime.expression(expression, {'configuration': Datum('Record', dict(values))}), kind)
            except (ValueError, KeyError, TypeError) as exc:
                if worked:
                    raise DescriptorError(f"{parameter_line(source, row['id'])}parameter {row['id']}: the default cannot be worked out: {exc}") from exc
                value = None
            if value is not None:
                values[row['id']] = value
            unit = _first_unit(expression, units)
            if table:
                units[row['id']] = unit = unit if unit in table else 'mm' if kind == 'Length' else 'deg'
            if worked:
                number = value.value / table[unit] if table else value.value
                row = {**row, 'default_expression': expression,
                       'default': {'kind': 'number', 'value': float(f'{number:.12g}'), **({'unit': unit} if table else {})}}
        rows.append(row)
    made = {row['id']: row for row in rows}
    return [made[row['id']] for row in parameters]      # as the file lists them


def _declared_parameters(entry, source):
    if any('<' in p['type'] or p.get('required') or p['type'] in {'Station','Profile','Point','Plane','Record'} for p in entry['parameters']):
        return parse_descriptor(source)['parameters']
    result = []
    configuration = _block(_without_comments(source), 'configuration') or ''
    for row in entry['parameters']:
        match = re.search('\\bparameter\\s+\\w+\\s+' + re.escape(row['name']) + '\\b[^;]*;', configuration)
        declaration = match[0] if match else f"parameter {row['type']} {row['name']} default {row.get('default') or '0'};"
        try:
            parameter = parse_descriptor('MT Preview { parameters {' + declaration + '} geometry { object GeometricAssembly parameters {} } }')['parameters'][0]
        except DescriptorError:
            parameter = {'id': row['name'], 'type': row['type'], 'default': {'kind': 'string', 'value': row.get('default') or ''}}
        result.append(parameter)
    return result

from mtstudio.studio.studio_parameter_controls import in_unit as _in_unit

def _numeric_parameters(parameters, owner='geometry', include_other=False):
    result = []
    for parameter in parameters:
        if parameter.get('default') is None: continue
        try:
            value, unit = Compiler.parameter_default(parameter['default'], parameter['type'])
        except DescriptorError:
            if include_other:
                result.append({'id': owner + '_' + identifier(parameter['id']), 'label': parameter['id'], 'type': parameter['type'], 'default_value': parameter['default'].get('value', ''), 'unit': '', 'status': 'Unbound', 'editable': False})
            continue
        row = {'id': owner + '_' + identifier(parameter['id']), 'label': parameter['id'], 'type': parameter['type'], 'default_value': value, 'baseline_value': value, 'unit': unit, 'status': 'Unbound', 'parameter_role': 'Driving'}
        row['measurement_kind']={'Length':'Distance','Angle':'Angle','Integer':'Count','Ratio':'Ratio'}.get(parameter['type'],'Scalar')
        domain = parameter.get('domain')
        if domain and domain.get('kind') == 'list' and (len(domain['items']) == 2):
            # the bounds are in their own unit and the value in the default's (domain [2 mm, 0.1 m] default 7 mm): compare in one unit
            for key, item in (('minimum', domain['items'][0]), ('maximum', domain['items'][1])):
                try:
                    bound, bound_unit = Compiler.parameter_default(item, parameter['type'])
                except DescriptorError as exc:
                    raise DescriptorError(f"parameter {parameter['id']}: domain: {exc}") from exc
                row[key] = _in_unit(bound, bound_unit, unit)
        result.append(row)
    return result

def _bind_defaults(recipe, geometry, method, parameters):
    by_name = {item['id']: item for item in parameters}
    numeric = {item['id']: item for item in geometry['parameters']}
    instance = next((item for item in recipe['methods'] if item['method_id'] == method['id'] and (not item.get('composite_parent'))))
    for port in method['method_signature']['value_inputs']:
        name = (port.get('source') or '').removeprefix('configuration.')
        parameter = by_name.get(name)
        if not parameter:
            continue
        parameter_id = geometry['component_id'] + '_' + identifier(name)
        if parameter_id in numeric:
            expression = parameter_id
            recipe['value_bindings'] = [item for item in recipe['value_bindings'] if (item['method_instance_id'], item['value_port']) != (instance['id'], port['name'])]
            recipe['value_bindings'].append({'id': instance['id'] + '_' + port['name'], 'parameter_id': parameter_id, 'parameter_ids': [parameter_id], 'method_instance_id': instance['id'], 'value_port': port['name'], 'expression': expression, 'status': 'Bound', 'source': 'MTDescriptor'})
        elif port['type'] == 'PlaneSelection':
            expression = parameter['default'].get('value', 'XY')
        else:
            continue
        instance.setdefault('values', {})[port['name']] = expression

def _legacy_geometry(source, entry, catalog):
    """Lower only explicitly typed, connected legacy geometry modules."""
    block = geometry_program(source) or ''
    modules = re.findall('\\bmodule\\s+([A-Za-z_]\\w*(?:\\.[A-Za-z_]\\w*)*)\\s+([A-Za-z_]\\w*)\\s*;', block)
    root = Path(catalog['source_root'])
    methods = {qualified_name(root, root / item['source_path']): item for item in catalog['methods'] if item.get('selectable') and item.get('method_signature')}
    if not modules or any((name not in methods for name, _ in modules)):
        return None
    objects, declarations, outputs = ([], [], {})
    for class_name, alias in modules:
        method = methods[class_name]
        if not method['kg1_types']:
            return None
        objects.append(f"object {method['kg1_types'][0]} {alias} {{ origin Derived; }}")
        declarations.append(f'geometry.{alias} = module {class_name} {{}};')
        outputs[alias] = method['method_signature']['output']['name']
    configuration = _block(_without_comments(source), 'configuration') or ''
    descriptor = parse_descriptor(f"MT {entry['name']} {{ parameters {{ {configuration} }} geometry {{ {' '.join(objects + declarations)} }} }}")
    ids = {item['target'].removeprefix('geometryObjects.'): item['method'] for item in descriptor['realizations']}
    bindings = _block(block, 'bindings') or ''
    for statement in bindings.split(';'):
        if not statement.strip():
            continue
        target, separator, expression = statement.partition('=')
        path = target.strip().split('.')
        if not separator or path[0] not in ids:
            return None
        class_name = next((name for name, alias in modules if alias == path[0]))
        signature = methods[class_name]['method_signature']
        port = path[-1]
        if port not in {item['name'] for item in signature['geometry_inputs'] + signature['value_inputs']}:
            return None
        parsed = parse_descriptor(f'MT Binding {{ geometry {{ object GeometricAssembly placeholder {{}} {ids[path[0]]}.{port} = {expression}; }} }}')['method_bindings'][0]
        value = parsed['expression']
        if value.get('kind') == 'ref' and value['path'][0] in outputs:
            if value['path'][1:] != [outputs[value['path'][0]]]:
                return None
            value['path'] = ['geometryObjects', value['path'][0]]
        descriptor['method_bindings'].append(parsed)
    return compile_descriptor(descriptor, catalog)

def _check_defaults(parameters, source=''):
    """Reject a numeric default that is not a valid value of its type (the errors a workspace reports)."""
    for parameter in parameters:
        if parameter['type'] in {'Length', 'Angle', 'Real', 'Ratio', 'Integer'}:
            expression = parameter['default']
            if expression is None:
                continue
            if expression.get('kind') == 'ref' and '.'.join(expression['path']) in {'None', 'none', 'unresolved', 'Placeholder'}:
                continue
            try:
                Compiler.parameter_default(expression, parameter['type'])
            except DescriptorError as exc:      # which parameter, and where (MT review E4)
                raise DescriptorError(f"{parameter_line(source, parameter['id'])}parameter {parameter['id']}: {exc}") from exc


def _following_defaults(root, payload, workspace):
    """The values to build with: those sent, and every worked-out default that follows one of them. A value sent for such a parameter itself wins,
    unless it is only the number its default came to."""
    sent = dict(payload.get('parameter_values') or {})
    source = workspace.get('source') or payload.get('source') or ''
    if not sent or not source:
        return sent
    entry = workspace.get('entry') or library_source(root, str(payload.get('source_path') or ''))['entry']
    try:
        parameters = _parameters(entry, source)
    except (ValueError, KeyError):
        return sent
    if not any(row.get('default_expression') for row in parameters):
        return sent
    rows = {row['label']: row for row in workspace['geometry'].get('parameters', [])}
    declared = {row['id']: row for row in parameters}
    given = {name: (sent[row['id']], row.get('unit') or '') for name, row in rows.items() if row['id'] in sent and name in declared
             and not (declared[name].get('default_expression') and sent[row['id']] == row.get('default_value'))}
    # the file's own expressions again, with the values sent
    again = _worked_out([{**row, 'default': row.get('default_expression') or row.get('default')} for row in parameters], source, given)
    for row in again:
        if row.get('default_expression') and row['id'] in rows and row['id'] not in given:
            node, shown = row['default'], rows[row['id']]
            sent[shown['id']] = _in_unit(node['value'], node.get('unit', ''), shown.get('unit', ''))
    return sent


def _method_and_mode(catalog, relative, source):
    """The catalog method of a file, and whether it takes the object-first (`native`) descriptor path instead of the method contract."""
    method = next((item for item in catalog['methods'] if item['source_path'] == relative and (item.get('selectable') or item.get('type_parameters')) and item.get('method_signature') and not item.get('type_definition_id')), None)
    clean_source = _without_comments(source)
    geometry_body = _block(clean_source, 'geometry') or _block(clean_source, 'geometryObjects') or _block(clean_source,'declarations') or ''
    native = bool(re.search('\\bobject\\s+\\w+\\s+[\\w.]+\\s*\\{', geometry_body)
                  or ((method is None or method.get('composite')) and re.search('\\bmodule\\s+[\\w.]+\\s+\\w+\\s*\\{', geometry_body)))
    if method and method.get('mt_body') is not None and not method.get('composite'):
        native = False
    return method, native


def workspace_parameters(root: Path, relative: str):
    """The `geometry.parameters` rows `library_workspace` returns, without building the model.

    Reading a model's parameters needs only its declarations, not its solids: a bicycle takes 20 s to build and 1 s to
    read. Returns None when the file does not take the method-contract path (object-first descriptors, definitions
    without a method), so that callers fall back to the full workspace."""
    document = library_source(root, relative)
    entry, source = document['entry'], document['source']
    catalog = compile_catalog(root)
    method, native = _method_and_mode(catalog, relative, source)
    if native or not method or method.get('type_parameters'):
        return None
    parameters = _parameters(entry, source)
    _check_defaults(parameters, source)
    return _numeric_parameters(parameters)


def workspace_graph(root: Path, relative: str):
    """The node graph of a file from its declarations alone, without building the model.

    The Nodes view shows this while the full workspace builds (the bicycle: about a second against twenty), then swaps
    in the built graph with its evaluated values. Returns {'body_graph': None} for files that have no MT body graph
    (object-first descriptors, definitions); those wait for the full workspace."""
    document = library_source(root, relative)
    entry, source = document['entry'], document['source']
    catalog = compile_catalog(root)
    method, native = _method_and_mode(catalog, relative, source)
    graph = None
    if method and not native:
        if method.get('mt_body') is not None and not method.get('composite'):
            from mtstudio.language.mt_body_graph import body_graph
            graph = body_graph(method, catalog)
        elif method.get('component_body'):
            from mtstudio.language.mt_body_graph import collection_instances_graph
            graph = collection_instances_graph({**method, 'mt_body': method['component_body'],
                                                'execution_sections': ['declarations', 'components', 'expressions']}, catalog)
    from mtstudio.language.mt_diagram_annotations import diagram_positions
    from mtstudio.language.mt_graph_connect import port_rules
    return {'entry': entry, 'source_path': relative, 'body_graph': graph, 'port_rules': port_rules(),
            'layout_positions': diagram_positions(source) if graph else {}, 'preview': True}


def apply_default_material(wireframe, name, root):
    """Give every solid without a material the file's default material (Document Settings): its density, so mass counts it,
    and its colour, so the 3D view shows what the file says it is made of. material_source 'document' marks them."""
    if not name or not isinstance(wireframe, dict):
        return
    from mtstudio.kernel import materials
    try:
        row = materials.get(name, root)
    except ValueError:
        return                          # a material since removed from materials.json: leave the bodies as they are
    for mesh in wireframe.get('meshes') or []:
        if mesh.get('material') or not mesh.get('closed', True):
            continue
        mesh.update(material=name, density=row['density'], color=row['color'], material_source='document')
        if row.get('opacity') is not None:
            mesh['opacity'] = row['opacity']


def _module_timings(exc):
    """Milliseconds per module an evaluation error carries (what ran before it stopped), looking through re-raised errors."""
    seen = set()
    while exc is not None and id(exc) not in seen:
        seen.add(id(exc))
        timings = getattr(exc, 'module_timings', None)
        if isinstance(timings, dict):
            return {name: round(seconds * 1000, 1) for name, seconds in timings.items()}
        exc = exc.__cause__ or exc.__context__
    return None


def _module_reused(exc):
    """The modules that ran before it stopped and were answered by an earlier build."""
    return {name: None for name, kept in (_carried(exc, 'module_reused') or {}).items() if kept}


def _carried(exc, name):
    """An attribute an evaluation error carries (mt_compute records it), looking through re-raised errors."""
    seen = set()
    while exc is not None and id(exc) not in seen:
        seen.add(id(exc))
        value = getattr(exc, name, None)
        if value is not None:
            return value
        exc = exc.__cause__ or exc.__context__
    return None


# What an error says when a name it reads is not bound (a missing input, a mistyped module or field): an unresolved input.
UNRESOLVED_MARKS = ('unresolved value input', 'Unknown MT compute symbol', 'Unknown MT symbol', 'no declared field or input named',
                    'Unavailable or ambiguous method class')


def _unresolved(text):
    return any(mark in text for mark in UNRESOLVED_MARKS)


def _mated_on(trace):
    """The steps whose part a later mate moves on. A part held by two mates stands halfway after the first one: an overlap there is not one of the
    assembly (2026-12-14: a bar on a pivot and then on the plate was told to overlap the plate). The last mate of the part says it."""
    found = set()
    for entry in trace:
        given = entry.get('inputs') or {}
        if given.get('parent') is None or ('solid' not in given and 'solids' not in given):
            continue
        for body in [given.get('solid'), *(given.get('solids') or [])]:
            if isinstance(body, dict) and body.get('owner'):
                found.add(body['owner'])
    return found


def output_warnings(wireframe):
    """The warnings modules put in their outputs while building (a sketch's profile says it is over-defined), as `module: text`,
    the form the Browser and the code view mark a module by. They were only inside the trace, so a finished over-defined sketch
    had no mark in the feature tree."""
    found, trace = [], (wireframe or {}).get('program_trace') or []
    halfway = _mated_on(trace) if any('overlaps its parent' in str(text) for entry in trace for value in (entry.get('outputs') or {}).values()
                                      if isinstance(value, dict) for text in value.get('warnings') or []) else set()
    for entry in trace:
        name = str(entry.get('instance_path') or '').rsplit('.', 1)[-1]
        if name == 'make_output':      # the model's own call hands on its modules' outputs, warnings and all: the module that made one is named (hands-on HA-15)
            continue
        for value in (entry.get('outputs') or {}).values():
            for text in (value.get('warnings') or []) if isinstance(value, dict) else []:
                row = f'{name}: {text}'
                if isinstance(text, str) and 'overlaps its parent' in text and entry.get('instance_path') in halfway:
                    continue
                if name and isinstance(text, str) and row not in found:
                    found.append(row)
            for item in value if isinstance(value, list) else []:      # a list of parts (screws in holes): said once, by the module that made them
                for text in (item.get('warnings') or []) if isinstance(item, dict) else []:
                    if name and isinstance(text, str) and not ('overlaps its parent' in text and entry.get('instance_path') in halfway) and not any(row.endswith(f': {text}') for row in found):
                        found.append(f'{name}: {text}')
    deep = {}      # said by a mate inside a sub-assembly and again by the sub-assembly that hands its part on: the mate's own line stays
    for entry in trace:
        for value in (entry.get('outputs') or {}).values():
            for text in (value.get('warnings') or []) if isinstance(value, dict) else []:
                deep.setdefault(text, []).append(str(entry.get('instance_path') or ''))
    for text, paths in deep.items():
        for path in paths:
            row = f"{path.rsplit('.', 1)[-1]}: {text}"
            if row in found and any(other.startswith(path + '.') for other in paths) and not any(row == f"{other.rsplit('.', 1)[-1]}: {text}" for other in paths if other != path):
                found.remove(row)
    for row in (wireframe or {}).get('mate_warnings') or []:      # mates a later mate or move undid (audit AS-002, geometry_mate_check)
        if row not in found:
            found.append(row)
    return found


def _failure_text(row):
    """One failed module of a build, said as what it is: a sketch error, an input that does not resolve, or a build error
    (a kernel operation, a boolean, a fillet ...). The file:line stays in the text, so the Browser and the Code view find it."""
    text, module, kind = row.get('text') or '', row.get('module'), (row.get('class') or '').rsplit('.', 1)[-1]
    if module is None:
        return failure_warning(text)
    at = f"{module} ({kind})" if kind else module
    if 'Sketch statement' in text or kind == 'Sketch':
        label = 'Sketch error in '
    elif _unresolved(text):
        label = 'Unresolved input in '
    else:
        label = 'Build error in '
    return f"{label}{at} at {text}"


def failure_warning(text):
    """An evaluation error that is not one module's (a check, the outputs, a class opened without its inputs), labelled."""
    if _unresolved(text):
        return 'Unresolved inputs: ' + text
    label = 'Build stopped' if 'check failed' in text else 'Build error'   # a failed check of the inputs stops the build
    return label + (' at ' if re.match(r'^[^:]+\.mt:\d+: ', text) else ': ') + text


def build_warnings(exc):
    """The warnings of a failed build: every failed module in the order it failed (the first is the evaluation error), then
    the modules not built because they read a failed one, once per failed module."""
    failures = _carried(exc, 'build_failures')
    if not failures:
        return [failure_warning(str(exc))]
    warnings = [_failure_text(row) for row in failures]
    waiting = {}
    for name, root in (_carried(exc, 'module_blocked_by') or {}).items():
        waiting.setdefault(root, []).append(name)
    for root, names in waiting.items():
        warnings.append(f"Not built because {root} failed: {', '.join(names)}")
    return warnings


def _module_blocked_by(exc):
    blocked = _carried(exc, 'module_blocked_by')
    return dict(blocked) if blocked else None


def _module_states(exc):
    """The model's module states an evaluation error carries (mt_compute records them), looking through re-raised errors."""
    seen = set()
    while exc is not None and id(exc) not in seen:
        seen.add(id(exc))
        states = getattr(exc, 'module_states', None)
        if isinstance(states, dict):
            return dict(states)
        exc = exc.__cause__ or exc.__context__
    return None


def library_workspace(root: Path, relative: str, catalog_revision_id=0, **options):
    """The evaluated workspace of a library file (see _library_workspace), registered as a build of that file so the window can show its
    progress and cancel it (mtstudio.language.mt_cancel). The calls that took long are held in the file's project (held_results)."""
    from mtstudio.language import held_results
    with held_results.holding(root, relative):
        return _registered_workspace(root, relative, catalog_revision_id, **options)


def _registered_workspace(root: Path, relative: str, catalog_revision_id=0, **options):
    from mtstudio.language import mt_cancel
    from mtstudio.kernel.native_workers import interactive
    from mtstudio.studio import library_prewarm
    library_prewarm.prewarm(root)      # the first build of a new install parses every library file for the catalog: several processes do it, once
    if mt_cancel.CURRENT.get() is not None and mt_cancel.CURRENT.get().path == relative:
        return _library_workspace(root, relative, catalog_revision_id, **options)
    build = mt_cancel.begin(relative)
    try:
        result = _library_workspace(root, relative, catalog_revision_id, **options)
        if build[0].cancelled.is_set() and interactive():
            raise mt_cancel.BuildCancelled('Build cancelled')
        return result
    finally:
        mt_cancel.end(build)


def _library_workspace(root: Path, relative: str, catalog_revision_id=0, *, source_override: str | None=None,
                      allowed_paths: set[str] | None=None):
    if allowed_paths is not None and relative not in allowed_paths:
        raise ValueError('Source is outside the active project')
    document = library_source(root, relative)
    document['saved_source'] = document['source']
    if source_override is not None:
        from mtstudio.language.kg2_methods import parse_mt
        sections(source_override)
        record = parse_mt(root / relative, root, source=source_override)
        if record['name'] != document['entry']['name']:
            raise ValueError('Rename classes with a new library path; do not change their identity in place')
        document['source'] = source_override
        if document['entry'].get('parse_error'):     # the saved text did not read, this one does: its facts come from this text (the save was refused for the old error)
            from mtstudio.studio.studio_library import _entry
            document['entry'] = _entry(root.resolve(), (root / relative).resolve(), source_override)
        document['entry'] = {**document['entry'], **{key: record[key] for key in ('name', 'summary', 'parameters', 'method_signature')}}
    entry, source = (document['entry'], document['source'])
    load_progress.stage('compile')
    catalog = compile_catalog(root, source_overrides={relative: source_override} if source_override is not None else None,
                              allowed_paths=allowed_paths)
    catalog['catalog_revision_id'] = int(catalog_revision_id or 0)
    parameters = _parameters(entry, source)
    _check_defaults(parameters, source)
    method, native = _method_and_mode(catalog, relative, source)
    model, problem = (None, '')
    from mtstudio.studio.missing_parts import built_without      # a part file that is gone: the rest of the assembly opens (AS-103)
    rest = built_without(root, source, catalog, lambda text: _library_workspace(root, relative, catalog_revision_id, source_override=text, allowed_paths=allowed_paths))
    if rest is not None:
        return {**rest, 'saved_source': document['saved_source']}
    from mtstudio.studio import open_parts      # the window opens with only the chosen parts (AS-151)
    some = open_parts.built_open(source, lambda text: _library_workspace(root, relative, catalog_revision_id, source_override=text, allowed_paths=allowed_paths))
    if some is not None:
        return {**some, 'saved_source': document['saved_source']}
    load_progress.stage('build')
    if native:
        try:
            descriptor = load_descriptor(root / relative, root, source_override=source, allowed_paths=allowed_paths)
            constants = {row['id']: row['default'] for row in descriptor['parameters'] if row['type'] not in {'Length', 'Angle', 'Ratio', 'Real', 'Integer'}}

            def substitute(value):
                if isinstance(value, list):
                    return [substitute(item) for item in value]
                if not isinstance(value, dict):
                    return value
                if value.get('kind') == 'ref' and value.get('path', [])[:1] == ['configuration'] and (value['path'][1] in constants):
                    return copy.deepcopy(constants[value['path'][1]])
                row = {key: substitute(item) for key, item in value.items()}
                if row.get('kind') == 'call' and row['name'] in {'planeComponents', 'planeCoordinates'} and (row['arguments'][0].get('kind') == 'string'):
                    from mtstudio.language.point_line_evaluator import PLANE_AXES
                    axes = PLANE_AXES.get(row['arguments'][0]['value'])
                    if axes is None:
                        raise DescriptorError('Plane must be XY, XZ or YZ')
                    if row['name'] == 'planeComponents':
                        return {'kind': 'list', 'items': [row['arguments'][1]['items'][axis] for axis in axes]}
                    items = [{'kind': 'number', 'value': 0.0, 'neutral': True} for _ in range(3)]   # the padding zero of the third axis has no unit of its own: it takes its neighbour's
                    items[axes[0]], items[axes[1]] = row['arguments'][1:]
                    return {'kind': 'list', 'items': items}
                return row
            descriptor = substitute(descriptor)
            descriptor['parameters'] = [row for row in descriptor['parameters'] if row['id'] not in constants]
            model = compile_descriptor(descriptor, catalog, design_id=descriptor['metadata'].get('designId'), allow_unresolved=True)
            for parameter in model['geometry']['parameters']:
                parameter['source_symbol'] = next((row['id'] for row in descriptor['parameters'] if model['geometry']['component_id'] + '_' + identifier(row['id']) == parameter['id']))
            for frame in model['geometry'].get('coordinate_frames', []):
                frame['source_symbol'] = next((row['id'] for row in descriptor['frames'] if model['geometry']['component_id'] + '_' + identifier(row['id']) == frame['id']), frame['id'].removeprefix(model['geometry']['component_id'] + '_'))
        except (DescriptorError, ValueError) as exc:
            problem = str(exc)
    elif method and not method.get('type_parameters'):
        from mtstudio.language.recipe_contract import MT_INPUT_TYPES
        signature = method['method_signature']
        from mtstudio.language.kg1_contract import GEOMETRY_TYPES
        output_kind=signature['output']['type']
        output_type = output_kind if output_kind in GEOMETRY_TYPES else sorted(MT_INPUT_TYPES.get(output_kind, {method['kg1_types'][0]}))[0]
        output_id = 'geometry_' + identifier(signature['output']['name'])
        geometry = {'component_id': 'geometry', 'geometry_mode': 'FinalTargets', 'parameters': _numeric_parameters(parameters), 'geometry_objects': [{'id': output_id, 'type': output_type, 'label': signature['output']['name'], 'resolution_state': 'Placeholder'}], 'geometry_relations': [], 'parameter_bindings': []}
        for port in signature['geometry_inputs']:
            geometry['geometry_objects'].append({'id': 'geometry_' + identifier(port['name']), 'type': sorted(MT_INPUT_TYPES.get(port['type'], {port['type']}))[0], 'label': port['name'], 'resolution_state': 'Placeholder', 'value_state': 'Placeholder'})
        for preview_object in geometry['geometry_objects']:
            preview_object['roles'] = ['SourceGeometry']
        recipe = seed_recipe('Component', 'geometry', 0, catalog['catalog_revision_id'], geometry)
        recipe['methods'] = [{'id': 'make_output', 'method_id': method['id'], 'output_object_id': output_id, 'inputs': {port['name']: ['geometry_' + identifier(port['name'])] for port in signature['geometry_inputs']}, 'values': {}}]
        recipe['objects'][0]['producer_method_instance_id'] = 'make_output'
        _bind_defaults(recipe, geometry, method, parameters)
        recipe = normalize_recipe(recipe, geometry)
        model = {'geometry': geometry, 'recipe': recipe, 'metadata': {'usage': 'Template'}}
        if method.get('mt_body') is not None:
            # Evaluate the same authored body for the Node values inspector.
            # No UI-specific implementation of the expression is used.
            try:
                from mtstudio.studio.reanchor_warnings import collecting, warnings_for
                from mtstudio.language.mt_call_cache import lightweight
                from mtstudio.studio.studio_document import lightweight_marks
                from mtstudio.kernel.pick_memory import held as held_picks      # Round 4 PF-036: what picks remember survives a restart
                with collecting() as moved_picks, lightweight(relative, lightweight_marks(source)) as old_parts, held_picks(relative):      # audit PF-036: re-found picks marked on their feature; AS-030: graphics-only components keep their last build
                    evaluated = evaluate_point_line_recipe(geometry, recipe, catalog)
                # One wireframe, in both places: evaluate_point_line_recipe made it new (_light), and the reply's transport merged the two
                # again whenever they were equal (normalize_workspace). A copy here cost 0.3 s of a bicycle edit and the transport's deep
                # comparison of the two as much again; the only difference it kept was the file's default material, missing from this one.
                evaluated['wireframe'] = open_parts.simplify(evaluated['wireframe'], source)      # the window draws simplified parts (AS-150)
                geometry['wireframe'] = evaluated['wireframe']
                model.update(evaluated)
                built_with = output_warnings(evaluated.get('wireframe'))
                built_with += [row for row in warnings_for(moved_picks, source) if row not in built_with]
                from mtstudio.studio.studio_document import lightweight_components
                light_parts = set(lightweight_components(source)) if old_parts else set()      # a frozen feature is meant to stay as it was
                built_with += [f'{name}: graphics only, and out of date: what it reads has changed. Resolve it to build it again' for name in old_parts if name in light_parts]
                from mtstudio.studio.sheet_flat_check import flat_pattern_warnings
                built_with += [row for row in flat_pattern_warnings(source) if row not in built_with]   # hands-on HS-04: sheet features the flat misses
                from mtstudio.studio.forgotten_sizes import forgotten_sizes
                built_with += [row for row in forgotten_sizes(source, catalog) if row not in built_with]   # MT review Q7: a Box without sizeZ is 1 m high
                from mtstudio.studio.bare_sketch_sizes import bare_sketch_sizes
                built_with += [row for row in bare_sketch_sizes(source) if row not in built_with]   # MT review Q8: `circle h c 5` is 5 m
                if built_with:      # a module that built but warns (an over-defined sketch): named, so the Browser marks it
                    model['warnings'] = [*(model.get('warnings') or []), *built_with]
            except ValueError as exc:
                from mtstudio.studio.bare_sketch_sizes import bare_sketch_sizes
                from mtstudio.studio.forgotten_sizes import forgotten_sizes
                if _carried(exc, 'partial_build'):      # an assembly with a bad mate or part: the others are drawn (gap audit AS-082, AS-083)
                    model.update(_carried(exc, 'partial_build'))
                    geometry['wireframe'] = model['wireframe']
                model.update(evaluation_error=str(exc), warnings=[*build_warnings(exc), *forgotten_sizes(source, catalog), *bare_sketch_sizes(source)])      # such a size is often why
                states = _module_states(exc)
                if states is not None:
                    model['module_states'] = states   # built / failed per module; a module not listed was not run
                if _module_blocked_by(exc):
                    model['module_blocked_by'] = _module_blocked_by(exc)   # not run: the failed module each one reads
                if _module_timings(exc):
                    model['module_timings'] = _module_timings(exc)
                    model['module_reused'] = _module_reused(exc)
    else:
        try:
            model = _legacy_geometry(source, entry, catalog)
        except (DescriptorError, ValueError) as exc:
            problem = str(exc)
    load_progress.stage('prepare')
    definition_only = model is None
    if definition_only and not problem:
        # a file the catalog refused (a bad binding, an unknown class) has no method, so it would show as a plain definition and the build
        # would say only "No geometric realization is declared"; the catalog's own reason is the one to show (cell C, docs/harness/27)
        problem = '; '.join(row.split(': ', 1)[1] for row in catalog.get('problems', []) if row.startswith(relative + ': '))
    if definition_only:
        geometry = {'component_id': 'definition', 'parameters': _numeric_parameters(parameters, 'definition', include_other=True), 'geometry_objects': [], 'geometry_relations': [], 'parameter_bindings': []}
        modules = []
        for section in ('engineering', 'geometry', 'optimization', 'production', 'analysis'):
            block = (geometry_program(source) if section == 'geometry' else _block(_without_comments(source), section)) or ''
            modules.extend(re.findall('\\bmodule\\s+([A-Za-z_]\\w*(?:\\.[A-Za-z_]\\w*)*)\\s+([A-Za-z_]\\w*)\\s*;', block))
        objects = [{'id': 'definition_root', 'type': 'MT definition', 'label': entry['name'], 'origin': 'Existing', 'required': False}]
        objects.extend(({'id': 'definition_module_' + str(index), 'type': 'MT module', 'label': alias, 'origin': 'Existing', 'required': False, 'class_name': name} for index, (name, alias) in enumerate(modules)))
        if native:
            descriptor = parse_descriptor(source)
            objects.extend(({'id': 'definition_object_' + item['id'], 'type': 'MT module', 'label': item['id'], 'origin': 'Existing', 'required': False, 'class_name': item['type']} for item in descriptor['objects']))
        recipe = {'scope': 'Component', 'owner_id': 'definition', 'goal_revision_id': 0, 'catalog_revision_id': catalog['catalog_revision_id'], 'objects': objects, 'methods': [], 'parameters': geometry['parameters'], 'value_bindings': []}
        recipe = normalize_recipe(recipe, geometry)
        model = {'geometry': geometry, 'recipe': recipe, 'metadata': {'usage': 'Definition'}}
    for parameter in model['geometry']['parameters']:
        parameter.setdefault('source_symbol', next((row['id'] for row in parameters if model['geometry']['component_id'] + '_' + identifier(row['id']) == parameter['id']), parameter['label']))
        parameter['label'] = parameter['source_symbol']
    if method and method.get('mt_body') is not None and not method.get('composite'):
        from mtstudio.language.mt_body_graph import body_graph
        model['body_graph'] = body_graph(method, catalog)
    elif method and method.get('component_body'):
        from mtstudio.language.mt_body_graph import collection_instances_graph
        model['body_graph']=collection_instances_graph({**method,'mt_body':method['component_body'],
            'execution_sections':['declarations','components','expressions']},catalog)
    from mtstudio.studio.studio_configuration import configuration_parameters
    model['configuration_parameters'] = configuration_parameters(source,method,catalog)
    if method and model.get('body_graph'):
        from mtstudio.studio.studio_parameter_controls import input_controls
        controls=input_controls(method,catalog,model['configuration_parameters'])
        for node in model['body_graph']['nodes']:
            if node['id'] in controls:node['parameter_control']=controls[node['id']]
    from mtstudio.studio.studio_document import document_properties
    properties = document_properties(source, root)
    _with_parameter_origins(model, entry, catalog)
    apply_default_material(model.get('wireframe'), properties.get('material'), root)
    mark_components(model.get('wireframe'), root, source)      # Reference only, Not in parts list (AS-016, AS-155)
    mark_spools(model.get('wireframe'))      # the spool each piece of pipe is made in (TR-114)
    return {**model, **document, 'document_properties': properties, 'catalog': catalog, 'definition_only': definition_only, 'source_backed': True, 'compilation_error': problem if native or definition_only else '', 'warnings': model.get('warnings', []) + ([problem] if problem else []), 'architecture': model.get('architecture') or _preview_architecture(entry, model['geometry']['component_id'])}

def unread_workspace(root: Path, relative: str, problem: str, catalog_revision_id=0) -> dict:
    """The workspace of a saved file whose text cannot be read as a model (a missing brace, a misspelt class, an empty file): its text, what
    is wrong with it, and nothing to draw. The window opens it in the Code view, where it is repaired (2026-12-13: the file did not open at
    all, so a mistake saved from another editor could not be put right in the Studio)."""
    document = library_source(root, relative)
    source, entry = document['source'], document['entry']
    catalog = compile_catalog(root)
    catalog['catalog_revision_id'] = int(catalog_revision_id or 0)
    geometry = {'component_id': 'definition', 'parameters': [], 'geometry_objects': [], 'geometry_relations': [], 'parameter_bindings': []}
    objects = [{'id': 'definition_root', 'type': 'MT definition', 'label': entry['name'], 'origin': 'Existing', 'required': False}]
    recipe = normalize_recipe({'scope': 'Component', 'owner_id': 'definition', 'goal_revision_id': 0, 'catalog_revision_id': catalog['catalog_revision_id'],
                               'objects': objects, 'methods': [], 'parameters': [], 'value_bindings': []}, geometry)
    from mtstudio.language.mt_graph_connect import port_rules
    from mtstudio.language.mt_method_ports import recipe_port_graph
    from mtstudio.studio.studio_document import document_properties
    try:
        properties = document_properties(source, root)
    except ValueError:
        properties = {}
    return {'geometry': geometry, 'recipe': recipe, 'metadata': {'usage': 'Definition'}, 'configuration_parameters': [], **document, 'saved_source': source,
            'document_properties': properties, 'catalog': catalog, 'definition_only': True, 'source_backed': True, 'unread': True,
            'compilation_error': problem, 'warnings': [problem], 'architecture': _preview_architecture(entry, 'definition'),
            # what authored_workspace adds to a model that reads, empty
            'source_map': {}, 'layout_positions': {}, 'node_positions': [], 'node_edit_error': '', 'node_edit_mode': 'recipe', 'collection_calls': [],
            'port_graph': recipe_port_graph(recipe, catalog), 'port_rules': port_rules()}


def _preview_architecture(entry, component_id):
    return {'product': {'id': identifier(entry['name']), 'label': entry['name'], 'role': entry['summary']},
            'functions': [{'id': 'describe_geometry', 'label': 'Unspecified preview function'}],
            'components': [{'id': component_id, 'label': entry['name'], 'role': 'Library preview', 'quantity': 1, 'parent_id': None, 'function_ids': ['describe_geometry']}],
            'physical_relationships': []}


def _with_parameter_origins(model, entry, catalog):
    """Give the built workspace's solids the parameter origins /api/library/evaluate writes into its own reply (`generated_parameter_origins`), so
    a solid's record is the same in both replies and the window, which holds one of them, is not sent the records of the other again
    (studio_delta fingerprints a record by its content). The rows are copied first: a call's rows may be held by the call reuse cache."""
    wireframe = model.get('wireframe')
    if not isinstance(wireframe, dict) or 'configuration_parameters' not in model:
        return
    own = _own_provenance(wireframe)
    from mtstudio.studio.studio_parameter_controls import generated_parameter_origins
    generated_parameter_origins({'catalog': catalog, 'entry': entry, 'configuration_parameters': model['configuration_parameters']}, {'wireframe': own})
    geometry = model.get('geometry')
    if isinstance(geometry, dict) and geometry.get('wireframe') is wireframe:
        model['geometry'] = {**geometry, 'wireframe': own}
    model['wireframe'] = own


def _own_provenance(wireframe):
    """The wireframe with its own rows and provenance records (sharing everything else): generated_parameter_origins writes into
    those, and a kept workspace (studio_source_editing.built_workspace) is shared by every reply that uses it."""
    return {**wireframe, **{key: [{**row, 'provenance': dict(row['provenance'])} if isinstance(row.get('provenance'), dict) else dict(row)
                                  for row in wireframe[key]] for key in ('points', 'edges', 'curves', 'meshes') if isinstance(wireframe.get(key), list)}}


def evaluate_library_workspace(root, payload):
    from mtstudio.language import mt_cancel
    build = mt_cancel.begin(str(payload.get('source_path') or ''))
    try:
        result = _evaluate_library_workspace(root, payload)
        if build[0].cancelled.is_set():
            raise mt_cancel.BuildCancelled('Build cancelled')
        if result.get('evaluation_error') and not payload.get('partial'):
            # an assembly with a bad mate or part keeps the parts that did build (mt_partial_build) for the 3D view only: a check, an export or an
            # agent takes any shapes it is given for the finished model
            result = {**result, 'wireframe': {'points': [], 'edges': []}}
        return result
    finally:
        mt_cancel.end(build)


def _no_realization(source: str) -> str:
    """Why a file builds nothing, in words that say what to write. The bare "No geometric realization is declared" led a model to
    write a `realization { }` block, which MT does not have (cell C, docs/harness/27)."""
    text = _without_comments(source)
    if not re.search(r'\b(?:steps|algorithm)\s*\{', text):
        return ('No geometric realization is declared: the file has no steps { } block. The modules that build the part go in '
                'steps { ... }, and outputs names the result (output Solid solid source steps.<module>.solid;)')
    if not re.search(r'\boutput\s+\w', text):
        return 'No geometric realization is declared: outputs is empty (output Solid solid source steps.<module>.solid;)'
    return 'No geometric realization is declared'


def _evaluate_library_workspace(root, payload):
    relative, source = str(payload.get('source_path') or ''), payload.get('source') or None
    workspace = None
    if source is not None:
        # finishing a sketch or a feature: the command that made this text has just built it, and the window asks for it here too
        from mtstudio.studio.studio_source_editing import built_workspace
        workspace = built_workspace(root, relative, source, wait=True)
        if workspace is not None and isinstance(workspace.get('wireframe'), dict):
            workspace['wireframe'] = _own_provenance(workspace['wireframe'])
    if workspace is None:
        workspace = library_workspace(root, relative, source_override=source)
    if workspace['definition_only']:
        return {'wireframe': {'points': [], 'edges': []}, 'warnings': [workspace.get('compilation_error') or _no_realization(workspace.get('source') or '')], 'basis': 'MT definition'}
    recipe = copy.deepcopy(payload.get('recipe') or workspace['recipe'])
    geometry = payload.get('geometry') or workspace['geometry']
    if geometry['component_id'] != workspace['geometry']['component_id']:
        raise ValueError('Library preview geometry does not match the selected file')
    if payload.get('geometry') is not None:
        component = next((row for row in workspace['architecture']['components'] if row['id'] == geometry['component_id']))
        problems = validate_component_geometry(geometry, component, workspace['architecture'])
        if problems:
            raise ValueError('; '.join(problems))
    recipe['catalog_revision_id'] = workspace['catalog']['catalog_revision_id']
    if recipe.get('owner_id') != geometry['component_id'] or recipe.get('goal_revision_id') != 0:
        raise ValueError('Library preview recipe does not match the selected file')
    problems = validate_recipe(recipe, workspace['catalog'])
    if problems:
        raise ValueError('; '.join(problems))
    try:
        defaults={row['id']:row.get('default_value') for row in geometry.get('parameters',[])}
        unchanged=not payload.get('geometry') and not payload.get('recipe') and all(
            key in defaults and defaults[key]==value for key,value in (payload.get('parameter_values') or {}).items())
        values=payload.get('parameter_values') if unchanged else _following_defaults(root,payload,workspace)
        if unchanged and workspace.get('wireframe') is not None:
            result={'wireframe':workspace['wireframe'],'warnings':workspace.get('warnings',[]),
                    **({'missing_parts':workspace['missing_parts']} if workspace.get('missing_parts') else {}),
                    **({'evaluation_error':workspace['evaluation_error']} if workspace.get('evaluation_error') else {}),
                    **({'evaluation_stats':workspace['evaluation_stats']} if workspace.get('evaluation_stats') else {}),
                    **({'module_states':workspace['module_states']} if workspace.get('module_states') else {}),
                    **({'module_blocked_by':workspace['module_blocked_by']} if workspace.get('module_blocked_by') else {}),
                    **({'module_timings':workspace['module_timings']} if workspace.get('module_timings') else {}),
                    **({'module_reused':workspace['module_reused']} if workspace.get('module_reused') else {})}
        else:
            from mtstudio.studio.reanchor_warnings import collecting, warnings_for
            with collecting() as moved_picks:      # audit PF-036: as for the file's own build
                result = evaluate_point_line_recipe(geometry, recipe, workspace['catalog'], values)
            from mtstudio.studio.open_parts import simplify
            result['wireframe'] = simplify(result.get('wireframe'), workspace.get('source') or '')
            moved = [row for row in warnings_for(moved_picks, workspace.get('source') or '') if row not in (result.get('warnings') or [])]
            if moved:
                result['warnings'] = [*(result.get('warnings') or []), *moved]
    except ValueError as exc:
        result = {'wireframe': {'points': [], 'edges': []}, **(_carried(exc, 'partial_build') or {}), 'warnings': build_warnings(exc), 'evaluation_error': str(exc)}
        states = _module_states(exc)
        if states is not None:
            result['module_states'] = states
        if _module_blocked_by(exc):
            result['module_blocked_by'] = _module_blocked_by(exc)
        if _module_timings(exc):
            result['module_timings'] = _module_timings(exc)
            result['module_reused'] = _module_reused(exc)
    from mtstudio.studio.studio_parameter_controls import generated_parameter_origins
    generated_parameter_origins(workspace,result)
    apply_default_material(result.get('wireframe'), (workspace.get('document_properties') or {}).get('material'), root)
    mark_components(result.get('wireframe'), root, workspace.get('source') or '')
    mark_spools(result.get('wireframe'))
    return {**result, 'basis': 'MT source'}
