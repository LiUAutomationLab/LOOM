"""Extract selected recipe nodes into a real reusable, source-backed MT class."""
from __future__ import annotations

import copy
import json
import re
from pathlib import Path

from mtstudio.language.kg2_methods import parse_mt
from mtstudio.language.mt_descriptor import parse_descriptor, qualified_name
from mtstudio.language.mt_descriptor_compile import compile_descriptor, identifier
from mtstudio.language.mt_model_source import model_source, model_symbols
from mtstudio.language.mt_source_document import sections, statements, mask
from mtstudio.language.point_line_evaluator import evaluate_point_line_recipe, expression_parameter_ids
from mtstudio.language.recipe_contract import validate_recipe
from mtstudio.language.recipe_parameter_binding import normalize_recipe
from mtstudio.studio.studio_library import source_path
from mtstudio.language.mt_diagram_annotations import patch_diagram


def extract_class(root: Path, payload: dict, catalog: dict) -> dict:
    name = payload.get('class_name', '')
    if not isinstance(name, str) or not re.fullmatch(r'[A-Za-z_]\w*', name) or len(name) > 80:
        raise ValueError('Use a valid MT class name, such as WingSection')
    from mtstudio.language.mt_names import check_name
    check_name(name, 'class name')
    origin = payload.get('source_path')
    if origin: source_path(root, origin)
    if not origin and not payload.get('class_path'):
        raise ValueError('Open the originating MT file before extracting a class')
    origin_parts = Path(origin).parts if origin else ()
    default_parent = (Path('User Library') / origin_parts[1] / 'library'
                      if len(origin_parts) >= 3 and origin_parts[0] == 'User Library'
                      else Path(origin).parent if origin else Path('.'))
    relative = payload.get('class_path') or (default_parent / (name + '.mt')).as_posix()
    path = (root / relative).resolve()
    if Path(relative).is_absolute() or not path.is_relative_to(root.resolve()) or path.suffix != '.mt' or path.stem != name:
        raise ValueError('Choose an MT class path inside the library matching its name')
    if len(origin_parts) >= 3 and origin_parts[0] == 'User Library' and path.parent != (root / default_parent).resolve():
        raise ValueError('Reusable project classes belong in that project\'s library folder')
    if path.exists():
        raise ValueError('That MT class already exists; choose a new name')
    geometry, recipe = copy.deepcopy(payload['geometry']), copy.deepcopy(payload['recipe'])
    objects = {row['id']: row for row in recipe['objects']}
    methods = {row['id']: row for row in recipe['methods']}
    selected = set(payload.get('node_ids', []))
    selected_objects = selected & objects.keys()
    selected_methods = selected & methods.keys()
    selected_objects.update(methods[key]['output_object_id'] for key in selected_methods)
    if not selected_objects:
        raise ValueError('Select at least one geometry object or construction method')
    previous = None
    while previous != (selected_objects, selected_methods):
        previous = (selected_objects.copy(), selected_methods.copy())
        selected_methods.update(objects[key]['producer_method_instance_id'] for key in selected_objects if objects[key].get('producer_method_instance_id'))
        for group in recipe.get('composites', []):
            if group['output_object_id'] in selected_objects:
                selected_objects.update(group['member_object_ids']); selected_methods.update(group['member_method_ids'])
    if any(methods[key].get('composite_parent') and methods[key]['composite_parent'] not in selected_methods for key in selected_methods):
        raise ValueError('Select the containing reusable instance when extracting its internals')
    from mtstudio.language.mt_port_types import is_value_type
    from mtstudio.language.mt_method_ports import public_outputs
    definitions = {row['id']: row for row in catalog['methods']}
    if any(methods[key].get('value_port_bindings') or any(is_value_type(port['type'])
            for port in public_outputs(definitions[methods[key]['method_id']]['method_signature'])) for key in selected_methods):
        raise ValueError('Class extraction of typed value/list graphs is not supported yet. Author an MT class with explicit value inputs and output mappings.')
    incoming = {value for key in selected_methods for ids in methods[key].get('inputs', {}).values() for value in ids} - selected_objects
    facts = {row['id']: row for row in geometry.get('geometry_objects', [])}
    available_frames = {row['id']: row for row in geometry.get('coordinate_frames', [])}
    frame_ids = {facts[key].get('frame_id') for key in selected_objects if key in facts}
    frame_ids.update(facts[key].get('definition', {}).get('profile_frame_id') for key in selected_objects if key in facts)
    frame_ids.update(group.get('frame_id') for group in recipe.get('composites', []) if group['output_object_id'] in selected_objects)
    pending = list(frame_ids)
    while pending:
        frame = available_frames.get(pending.pop())
        parent = (frame or {}).get('parent_frame_id')
        if parent and parent not in frame_ids: frame_ids.add(parent); pending.append(parent)
    used_ids = {row['id'] for row in geometry.get('parameters', [])}
    expressions = [methods[key].get('values', {}) for key in selected_methods]
    expressions += [facts.get(key, {}) for key in selected_objects]
    expressions += [available_frames[key] for key in frame_ids if key in available_frames]
    def dependencies(value):
        if isinstance(value, dict): return set().union(*(dependencies(item) for item in value.values())) if value else set()
        if isinstance(value, list): return set().union(*(dependencies(item) for item in value)) if value else set()
        if isinstance(value, str):
            try: return set(expression_parameter_ids(value, used_ids))
            except ValueError: return set()
        return set()
    used_parameters = dependencies(expressions)
    parameters = [row for row in geometry.get('parameters', []) if row['id'] in used_parameters]
    subgroup = {**geometry, 'parameters': parameters,
                'coordinate_frames': [row for row in geometry.get('coordinate_frames', []) if row['id'] in frame_ids],
                'geometry_objects': [facts.get(key, objects[key]) for key in objects if key in selected_objects | incoming],
                'geometry_relations': [row for row in geometry.get('geometry_relations', []) if row['subject_id'] in selected_objects and row['object_id'] in selected_objects | incoming]}
    subrecipe = {**recipe, 'objects': [row for row in recipe['objects'] if row['id'] in selected_objects | incoming],
                 'methods': [row for row in recipe['methods'] if row['id'] in selected_methods],
                 'composites': [row for row in recipe.get('composites', []) if row['output_object_id'] in selected_objects]}
    architecture = {'product': {'id': name, 'label': name}, 'functions': [], 'components': [], 'physical_relationships': []}
    exported = model_source(architecture, subgroup, subrecipe, catalog, root)
    body = {row['name']: row['body'] for row in sections(exported)}
    symbols = model_symbols(subgroup, subrecipe)
    class_root = 'classGeometry'
    while class_root in symbols['objects'].values(): class_root += '_'
    input_ports = {key: 'input_' + identifier(symbols['objects'][key]) for key in sorted(incoming)}
    for key, port in input_ports.items():
        symbol = symbols['objects'][key]
        body['geometry'] = ''.join(statement for statement in statements(body['geometry'])
            if not re.match(r'geometry\.' + re.escape(symbol) + r'\.', mask(statement).strip()))
        body['geometry'] = re.sub(r'\bobject\s+\w+\s+' + re.escape(symbol) + r'\s*\{[^{}]*\}',
            f'object {objects[key]["type"]} {port} {{ origin Provided; state Placeholder; }}', body['geometry'])
        body['geometry'] = re.sub(r'\bgeometry\.' + re.escape(symbol) + r'\b', 'geometry.' + port, body['geometry'])
    body['geometry'] = re.sub(r'\bowner\s+\w+\s*;', '', body['geometry'])
    visible_selected = selected_objects - {member for group in subrecipe['composites'] for member in group['member_object_ids']}
    body['geometry'] += f'\n    object GeometricAssembly {class_root} {{ origin Derived; state Resolved; members [' + ', '.join(symbols['objects'][key] for key in sorted(visible_selected)) + ']; }\n'
    ports = {key: identifier(symbols['objects'][key].replace('.', '_')) for key in sorted(selected_objects)}
    signature = [f'    input {objects[key]["type"]} {port} cardinality [1, 1];' for key, port in input_ports.items()]
    signature += [f'    value {row["type"]} {symbols["parameters"][row["id"]]} source configuration.{symbols["parameters"][row["id"]]};' for row in parameters]
    signature += [f'    output GeometryCollection {class_root};']
    signature += [f'    expose {objects[key]["type"]} {port} source geometry.{symbols["objects"][key]};' for key, port in ports.items()]
    source = f'MT {name} {{\n  naturalLanguage {{ summary "Reusable extracted geometry."; }}\n  descriptor {{ version "0.4"; usage Template; }}\n  methodSignature {{\n' + '\n'.join(signature) + '\n  }\n'
    for section in ('configuration', 'geometry'):
        source += f'  {section} {{\n' + body[section]
        if section == 'geometry': source += f'\n    output GeometryCollection {class_root} {{ realization auto; }}\n    operation compositePointLine;\n'
        source += '\n  }\n'
    source += '}\n'
    selected_positions = {symbols['objects'].get(key, key): value for key, value in payload.get('node_positions', {}).items() if key in selected_objects}
    if selected_positions:
        minimum_x = min(value['x'] for value in selected_positions.values()); minimum_y = min(value['y'] for value in selected_positions.values())
        selected_positions = {key: {'x': value['x'] - minimum_x + 80, 'y': value['y'] - minimum_y + 80} for key, value in selected_positions.items()}
        source = patch_diagram(source, selected_positions)
    record = parse_mt(path, root.resolve(), source=source)
    new_method = next(row for row in record['methods'] if row['operation'] == 'compositePointLine')
    if any(row['id'] == new_method['id'] for row in catalog['methods']):
        raise ValueError('That class name conflicts with an existing method; choose a distinct name')
    updated_catalog = {**copy.deepcopy(catalog), 'methods': [*catalog['methods'], new_method], 'templates': [*catalog.get('templates', []), record]}
    compile_descriptor(parse_descriptor(source), updated_catalog, allow_unresolved=True)
    owner = recipe['owner_id']; root_id = owner + '_' + identifier(name)
    occupied = set(objects) | set(methods); serial = 2
    while root_id in occupied: root_id = owner + '_' + identifier(name) + '_' + str(serial); serial += 1
    parent_id = root_id + '_class'
    root_symbol = root_id.removeprefix(owner + '_')
    parent = {'id': parent_id, 'method_id': new_method['id'], 'output_object_id': root_id,
              'inputs': {port: [key] for key, port in input_ports.items()},
              'values': {symbols['parameters'][row['id']]: row['id'] for row in parameters}}
    root_object = {'id': root_id, 'type': 'GeometricAssembly', 'label': name, 'origin': 'Generated', 'required': False, 'producer_method_instance_id': parent_id}
    recipe['objects'].append(root_object); recipe['methods'].append(parent)
    for row in recipe['methods']:
        if row['id'] in selected_methods and not row.get('composite_parent'): row['composite_parent'] = parent_id
        if row['id'] in selected_methods:
            row['values'] = {key: re.sub(r'\b[A-Za-z_]\w*\b', lambda match: f'input({parent_id}.{symbols["parameters"][match[0]]})' if match[0] in used_parameters else match[0], str(value)) for key, value in row.get('values', {}).items()}
    recipe['value_bindings'] = [row for row in recipe.get('value_bindings', []) if row['method_instance_id'] not in selected_methods]
    recipe['value_bindings'] += [{'id': parent_id + '_' + symbols['parameters'][row['id']], 'parameter_id': row['id'], 'parameter_ids': [row['id']],
                                'method_instance_id': parent_id, 'value_port': symbols['parameters'][row['id']], 'expression': row['id'], 'status': 'Bound', 'source': 'User'} for row in parameters]
    for key in selected_objects:
        fact = facts.setdefault(key, copy.deepcopy(objects[key])); fact.setdefault('definition', {})['mt_symbol'] = root_symbol + '.' + symbols['objects'][key]
    geometry['geometry_objects'] = list(facts.values()) + [{**root_object, 'resolution_state': 'Placeholder', 'definition': {'origin': 'Derived', 'state': 'Resolved', 'mt_symbol': root_symbol}}]
    group = {'method_instance_id': parent_id, 'output_object_id': root_id, 'member_object_ids': sorted(selected_objects), 'member_method_ids': sorted(selected_methods),
             'checks': [], 'explicit_method_ids': [], 'frame_id': 'product_global', 'mt_symbol': root_symbol,
             'exposed_ports': {port: key for key, port in ports.items()},
             'initial_methods': {key: copy.deepcopy(next(row for row in recipe['methods'] if row['id'] == key)) for key in selected_methods}}
    recipe.setdefault('composites', []).append(group)
    recipe = normalize_recipe(recipe, geometry)
    problems = validate_recipe(recipe, updated_catalog)
    if problems: raise ValueError('; '.join(problems))
    before = evaluate_point_line_recipe(payload['geometry'], payload['recipe'], catalog)['wireframe']
    after = evaluate_point_line_recipe(geometry, recipe, updated_catalog)['wireframe']
    if before != after: raise ValueError('Class extraction changed the wireframe; no file was created')
    return {'source': source, 'source_path': relative, 'qualified_name': qualified_name(root.resolve(), path), 'geometry': geometry, 'recipe': recipe,
            'catalog': updated_catalog, 'root_object_id': root_id, 'input_ports': list(input_ports.values()), 'output_ports': list(ports.values())}
