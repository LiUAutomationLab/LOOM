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
from mtstudio.language.mt_source_document import geometry_program, sections

def _parameters(entry, source):
    if any('<' in p['type'] or p.get('required') or p['type'] in {'Station','Profile','Point','Plane','Record'} for p in entry['parameters']):
        return parse_descriptor(source)['parameters']
    result = []
    configuration = _block(_without_comments(source), 'configuration') or ''
    for row in entry['parameters']:
        match = re.search('\\bparameter\\s+\\w+\\s+' + re.escape(row['name']) + '\\b[^;]*;', configuration)
        declaration = match[0] if match else f"parameter {row['type']} {row['name']} default {row.get('default') or '0'};"
        try:
            parameter = parse_descriptor('MT Preview { configuration {' + declaration + '} geometry { object GeometricAssembly parameters {} } }')['parameters'][0]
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
                bound, bound_unit = Compiler.parameter_default(item, parameter['type'])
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
    descriptor = parse_descriptor(f"MT {entry['name']} {{ configuration {{ {configuration} }} geometry {{ {' '.join(objects + declarations)} }} }}")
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

def _check_defaults(parameters):
    """Reject a numeric default that is not a valid value of its type (the errors a workspace reports)."""
    for parameter in parameters:
        if parameter['type'] in {'Length', 'Angle', 'Real', 'Ratio', 'Integer'}:
            expression = parameter['default']
            if expression is None:
                continue
            if expression.get('kind') == 'ref' and '.'.join(expression['path']) in {'None', 'none', 'unresolved', 'Placeholder'}:
                continue
            Compiler.parameter_default(expression, parameter['type'])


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
    _check_defaults(parameters)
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


def output_warnings(wireframe):
    """The warnings modules put in their outputs while building (a sketch's profile says it is over-defined), as `module: text`,
    the form the Browser and the code view mark a module by. They were only inside the trace, so a finished over-defined sketch
    had no mark in the feature tree."""
    found = []
    for entry in (wireframe or {}).get('program_trace') or []:
        name = str(entry.get('instance_path') or '').rsplit('.', 1)[-1]
        if name == 'make_output':      # the model's own call hands on its modules' outputs, warnings and all: the module that made one is named (hands-on HA-15)
            continue
        for value in (entry.get('outputs') or {}).values():
            for text in (value.get('warnings') or []) if isinstance(value, dict) else []:
                row = f'{name}: {text}'
                if name and isinstance(text, str) and row not in found:
                    found.append(row)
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
        document['entry'] = {**document['entry'], **{key: record[key] for key in ('name', 'summary', 'parameters', 'method_signature')}}
    entry, source = (document['entry'], document['source'])
    load_progress.stage('compile')
    catalog = compile_catalog(root, source_overrides={relative: source_override} if source_override is not None else None,
                              allowed_paths=allowed_paths)
    catalog['catalog_revision_id'] = int(catalog_revision_id or 0)
    parameters = _parameters(entry, source)
    _check_defaults(parameters)
    method, native = _method_and_mode(catalog, relative, source)
    model, problem = (None, '')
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
                with collecting() as moved_picks, lightweight(relative, lightweight_marks(source)), held_picks(relative):      # audit PF-036: re-found picks marked on their feature; AS-030: graphics-only components keep their last build
                    evaluated = evaluate_point_line_recipe(geometry, recipe, catalog)
                # One wireframe, in both places: evaluate_point_line_recipe made it new (_light), and the reply's transport merged the two
                # again whenever they were equal (normalize_workspace). A copy here cost 0.3 s of a bicycle edit and the transport's deep
                # comparison of the two as much again; the only difference it kept was the file's default material, missing from this one.
                geometry['wireframe'] = evaluated['wireframe']
                model.update(evaluated)
                built_with = output_warnings(evaluated.get('wireframe'))
                built_with += [row for row in warnings_for(moved_picks, source) if row not in built_with]
                from mtstudio.studio.sheet_flat_check import flat_pattern_warnings
                built_with += [row for row in flat_pattern_warnings(source) if row not in built_with]   # hands-on HS-04: sheet features the flat misses
                if built_with:      # a module that built but warns (an over-defined sketch): named, so the Browser marks it
                    model['warnings'] = [*(model.get('warnings') or []), *built_with]
            except ValueError as exc:
                model.update(evaluation_error=str(exc), warnings=build_warnings(exc))
                states = _module_states(exc)
                if states is not None:
                    model['module_states'] = states   # built / failed per module; a module not listed was not run
                if _module_blocked_by(exc):
                    model['module_blocked_by'] = _module_blocked_by(exc)   # not run: the failed module each one reads
                if _module_timings(exc):
                    model['module_timings'] = _module_timings(exc)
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
    return {**model, **document, 'document_properties': properties, 'catalog': catalog, 'definition_only': definition_only, 'source_backed': True, 'compilation_error': problem if native or definition_only else '', 'warnings': model.get('warnings', []) + ([problem] if problem else []), 'architecture': model.get('architecture') or {'product': {'id': identifier(entry['name']), 'label': entry['name'], 'role': entry['summary']}, 'functions': [{'id': 'describe_geometry', 'label': 'Unspecified preview function'}], 'components': [{'id': model['geometry']['component_id'], 'label': entry['name'], 'role': 'Library preview', 'quantity': 1, 'parent_id': None, 'function_ids': ['describe_geometry']}], 'physical_relationships': []}}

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
        return result
    finally:
        mt_cancel.end(build)


def _no_realization(source: str) -> str:
    """Why a file builds nothing, in words that say what to write. The bare "No geometric realization is declared" led a model to
    write a `realization { }` block, which MT does not have (cell C, docs/harness/27)."""
    text = _without_comments(source)
    if not re.search(r'\balgorithm\s*\{', text):
        return ('No geometric realization is declared: the file has no algorithm { } block. The modules that build the part go in '
                'algorithm { ... }, and methodSignature names the result (output Solid solid source algorithm.<module>.solid;)')
    if not re.search(r'\boutput\s+\w', text):
        return 'No geometric realization is declared: methodSignature has no output (output Solid solid source algorithm.<module>.solid;)'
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
        if unchanged and workspace.get('wireframe') is not None:
            result={'wireframe':workspace['wireframe'],'warnings':workspace.get('warnings',[]),
                    **({'evaluation_stats':workspace['evaluation_stats']} if workspace.get('evaluation_stats') else {}),
                    **({'module_states':workspace['module_states']} if workspace.get('module_states') else {}),
                    **({'module_blocked_by':workspace['module_blocked_by']} if workspace.get('module_blocked_by') else {}),
                    **({'module_timings':workspace['module_timings']} if workspace.get('module_timings') else {})}
        else:
            from mtstudio.studio.reanchor_warnings import collecting, warnings_for
            with collecting() as moved_picks:      # audit PF-036: as for the file's own build
                result = evaluate_point_line_recipe(geometry, recipe, workspace['catalog'], payload.get('parameter_values'))
            moved = [row for row in warnings_for(moved_picks, workspace.get('source') or '') if row not in (result.get('warnings') or [])]
            if moved:
                result['warnings'] = [*(result.get('warnings') or []), *moved]
    except ValueError as exc:
        result = {'wireframe': {'points': [], 'edges': []}, 'warnings': build_warnings(exc)}
        states = _module_states(exc)
        if states is not None:
            result['module_states'] = states
        if _module_blocked_by(exc):
            result['module_blocked_by'] = _module_blocked_by(exc)
        if _module_timings(exc):
            result['module_timings'] = _module_timings(exc)
    from mtstudio.studio.studio_parameter_controls import generated_parameter_origins
    generated_parameter_origins(workspace,result)
    apply_default_material(result.get('wireframe'), (workspace.get('document_properties') or {}).get('material'), root)
    return {**result, 'basis': 'MT source'}
