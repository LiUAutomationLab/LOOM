"""Temporary MT workspaces; never save products, recipes, or library files."""
from __future__ import annotations
import copy
import re
from pathlib import Path
from kg2_methods import _block, _without_comments, compile_catalog
from mt_descriptor import DescriptorError, parse_descriptor, load_descriptor, qualified_name
from mt_descriptor_compile import Compiler, compile_descriptor, identifier
from point_line_evaluator import evaluate_point_line_recipe
from recipe_contract import seed_recipe, validate_recipe
from recipe_parameter_binding import normalize_recipe
from kg1_contract import validate_component_geometry
from studio_library import library_source
from mt_source_document import geometry_program, sections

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
            row['minimum'], _ = Compiler.parameter_default(domain['items'][0], parameter['type'])
            row['maximum'], _ = Compiler.parameter_default(domain['items'][1], parameter['type'])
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

def library_workspace(root: Path, relative: str, catalog_revision_id=0, *, source_override: str | None=None,
                      allowed_paths: set[str] | None=None, compiled_catalog=None, source_overrides=None):
    from studio_library import source_path
    relative = source_path(root, relative).relative_to(root.resolve()).as_posix()
    if allowed_paths is not None and relative not in allowed_paths:
        raise ValueError('Source is outside the active project')
    document = library_source(root, relative)
    document['saved_source'] = document['source']
    if source_override is not None:
        from kg2_methods import parse_mt
        sections(source_override)
        record = (next(row for row in compiled_catalog['templates'] if row['source_path'] == relative)
                  if compiled_catalog is not None else parse_mt(root / relative, root, source=source_override))
        if record['name'] != document['entry']['name']:
            raise ValueError('The MT declaration must match its source file. Use Rename to change the display name.')
        from mt_identity import class_details
        saved_entry = document['entry']
        label = class_details(source_override, saved_entry['project_id'], saved_entry['qualified_name'], saved_entry['display_name'])
        saved_entry['display_name'] = label['display_name']
        document['source'] = source_override
        document['entry'] = {**document['entry'], **{key: record[key] for key in ('name', 'summary', 'parameters', 'method_signature')}}
        document['entry'].pop('class_features', None)
        if record.get('class_features'):
            document['entry']['class_features'] = record['class_features']
    entry, source = (document['entry'], document['source'])
    catalog = (dict(compiled_catalog) if compiled_catalog is not None else
               compile_catalog(root, source_overrides={relative: source_override} if source_override is not None else None,
                               allowed_paths=allowed_paths))
    catalog['catalog_revision_id'] = int(catalog_revision_id or 0)
    if conflicts := catalog.get('identity_problems', {}).get(relative):
        raise ValueError('; '.join(conflicts))
    template = next((item for item in catalog['templates'] if item['source_path'] == relative), {})
    if entry.get('class_features', {}).get('implements'):
        problem = next((problem for problem in catalog['problems'] if problem.startswith(relative + ':')), None)
        if problem:
            raise ValueError(problem)
    if entry.get('class_features') and not template:
        raise ValueError(next((problem for problem in catalog['problems'] if problem.startswith(relative + ':')),
                              'MT class dependencies are unavailable in this scope'))
    parameters = _parameters(entry, template.get('effective_source', source))
    for parameter in parameters:
        if parameter['type'] in {'Length', 'Angle', 'Real', 'Ratio', 'Integer'}:
            expression = parameter['default']
            if expression is None:
                continue
            if expression.get('kind') == 'ref' and '.'.join(expression['path']) in {'None', 'none', 'unresolved', 'Placeholder'}:
                continue
            Compiler.parameter_default(expression, parameter['type'])
    method = next((item for item in catalog['methods'] if item['source_path'] == relative and (item.get('selectable') or item.get('type_parameters')) and item.get('method_signature') and not item.get('type_definition_id')), None)
    model, problem = (None, '')
    clean_source = _without_comments(source)
    geometry_body = _block(clean_source, 'geometry') or _block(clean_source, 'geometryObjects') or _block(clean_source,'declarations') or ''
    native = bool(re.search('\\bobject\\s+\\w+\\s+[\\w.]+\\s*\\{', geometry_body)
                  or ((method is None or method.get('composite')) and re.search('\\bmodule\\s+[\\w.]+\\s+\\w+\\s*\\{', geometry_body)))
    if method and method.get('mt_body') is not None and not method.get('composite'):
        native = False
    if native:
        try:
            descriptor = load_descriptor(root / relative, root, source_override=source, allowed_paths=allowed_paths,
                                         source_overrides=source_overrides)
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
                    from point_line_evaluator import PLANE_AXES
                    axes = PLANE_AXES.get(row['arguments'][0]['value'])
                    if axes is None:
                        raise DescriptorError('Plane must be XY, XZ or YZ')
                    if row['name'] == 'planeComponents':
                        return {'kind': 'list', 'items': [row['arguments'][1]['items'][axis] for axis in axes]}
                    items = [{'kind': 'number', 'value': 0.0} for _ in range(3)]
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
        from recipe_contract import MT_INPUT_TYPES
        signature = method['method_signature']
        from kg1_contract import GEOMETRY_TYPES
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
                evaluated = evaluate_point_line_recipe(geometry, recipe, catalog)
                geometry['wireframe'] = copy.deepcopy(evaluated['wireframe'])
                model.update(evaluated)
            except ValueError as exc:
                model.update(evaluation_error=str(exc), warnings=['Unresolved inputs: ' + str(exc)])
    else:
        try:
            model = _legacy_geometry(source, entry, catalog)
        except (DescriptorError, ValueError) as exc:
            problem = str(exc)
    definition_only = model is None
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
        from mt_body_graph import authored_class_graph, body_graph
        model['body_graph'] = body_graph(method, catalog)
        features = method.get('class_features', {})
        if features.get('base') or features.get('redeclarations'):
            model['body_graph'] = authored_class_graph(model['body_graph'], source, features, catalog)
        from mt_iteration import validate_iterations
        incomplete=[]
        try:
            validate_iterations(method,catalog,allow_incomplete=True,diagnostics=incomplete)
        except ValueError as exc:
            model['warnings']=model.get('warnings',[])+[str(exc)]
        model['incomplete_inputs']=incomplete
        if incomplete:
            model['warnings']=['Incomplete MT draft. ' + '; '.join(incomplete)]
    elif method and method.get('component_body'):
        from mt_body_graph import collection_instances_graph
        model['body_graph']=collection_instances_graph({**method,'mt_body':method['component_body'],
            'execution_sections':['declarations','components','expressions']},catalog)
    from studio_configuration import configuration_parameters
    outputs = model.get('wireframe', {}).get('port_results', {}).get('make_output', {})
    model['configuration_parameters'] = configuration_parameters(source,method,catalog,outputs)
    if method and (method.get('class_features', {}).get('slots') or 'instanceView' in source):
        from studio_instance_configuration import instance_configuration, instance_views
        try:
            views = list(instance_views(source))
            instances, loops = instance_configuration(method, parameters, model.get('wireframe', {}), views,
                                                       model['configuration_parameters'])
            if loops:
                model['instance_configuration'] = instances
                model['instance_configuration_loops'] = loops
                model['instance_configuration_parameters'] = [
                    view['overrides'] for view in views
                ] + [view['rows']['parameter'] for view in views if 'rows' in view]
        except (ValueError, KeyError, TypeError) as exc:
            model.setdefault('warnings', []).append(f'Instance inspector: {exc}')
    if entry.get('class_features', {}).get('base'):
        authored_parameters = {row['name'] for row in model['configuration_parameters']}
        for parameter in model['geometry']['parameters']:
            if parameter['source_symbol'] not in authored_parameters:
                parameter['editable'] = False
    if method and model.get('body_graph'):
        from studio_parameter_controls import input_controls
        controls=input_controls(method,catalog,model['configuration_parameters'])
        for node in model['body_graph']['nodes']:
            if node['id'] in controls:node['parameter_control']=controls[node['id']]
    return {**model, **document, 'catalog': catalog, 'definition_only': definition_only, 'source_backed': True, 'compilation_error': problem if native else '', 'warnings': model.get('warnings', []) + ([problem] if problem else []), 'architecture': model.get('architecture') or {'product': {'id': identifier(entry['name']), 'label': entry['name'], 'role': entry['summary']}, 'functions': [{'id': 'describe_geometry', 'label': 'Unspecified preview function'}], 'components': [{'id': model['geometry']['component_id'], 'label': entry['name'], 'role': 'Library preview', 'quantity': 1, 'parent_id': None, 'function_ids': ['describe_geometry']}], 'physical_relationships': []}}

def evaluate_library_workspace(root, payload):
    workspace = library_workspace(root, str(payload.get('source_path') or ''), source_override=payload.get('source') or None)
    return evaluate_workspace(workspace, payload)


def evaluate_workspace(workspace, payload):
    if workspace['definition_only']:
        return {'wireframe': {'points': [], 'edges': []}, 'warnings': ['No geometric realization is declared'], 'basis': 'MT definition'}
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
                    **({'evaluation_stats':workspace['evaluation_stats']} if workspace.get('evaluation_stats') else {})}
        else:
            result = evaluate_point_line_recipe(geometry, recipe, workspace['catalog'], payload.get('parameter_values'))
    except ValueError as exc:
        result = {'wireframe': {'points': [], 'edges': []}, 'warnings': ['Unresolved inputs: ' + str(exc)]}
    from studio_parameter_controls import generated_parameter_origins
    generated_parameter_origins(workspace,result)
    return {**result, 'basis': 'MT source'}
