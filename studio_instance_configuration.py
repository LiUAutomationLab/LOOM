"""Project named MT results into an inspector and edit keyed configuration rows."""
import json
import math
import re

from mt_compute import SCHEMAS
from mt_descriptor import Parser
from mt_source_document import mask, sections, statements
from mt_collection_components import expression_source


def replaceable_loops(statements, path=(), enclosing=None):
    """Find the nearest authored loop for each replaceable module declaration."""
    for statement in statements:
        if statement['kind'] == 'forEach':
            loop_path = (*path, statement['id'])
            loop = {'id': '.'.join(loop_path), 'label': 'For each ' + statement['variable']}
            yield from replaceable_loops(statement['body'], loop_path, loop)
        elif statement['kind'] == 'if':
            for branch in ('then', 'else'):
                yield from replaceable_loops(statement[branch], (*path, statement['id'], branch), enclosing)
        elif enclosing and statement.get('replaceable_slot'):
            yield statement['replaceable_slot'], enclosing, statement['authored_at']['source_path']


def instance_views(source):
    annotation = next((block['body'] for block in sections(source) if block['name'] == 'annotation'), '')
    for statement in statements(annotation):
        if mask(statement).strip().split(maxsplit=1)[:1] != ['instanceView']:
            continue
        parser = Parser(statement)
        parser.take('instanceView')
        parser.take('outputs'); parser.take('.'); output = parser.name()
        parser.take('geometry'); parser.take('outputs'); parser.take('.'); geometry = parser.name()
        parser.take('overrides'); parser.take('configuration'); parser.take('.'); overrides = parser.name()
        view = {'output': output, 'geometry': geometry, 'overrides': overrides, 'fields': []}
        parser.take('{')
        while parser.peek() != '}':
            mode = parser.take()[1]
            if mode == 'loop':
                view['slot'] = parser.name()
                view['label'] = json.loads(parser.take()[1])
            elif mode == 'rows':
                parser.take('configuration'); parser.take('.'); parameter = parser.name()
                parser.take('key'); key = parser.name()
                defaults = parser.expression()
                if defaults['kind'] != 'record':
                    raise ValueError('Instance row defaults require a record')
                view['rows'] = {'parameter': parameter, 'key': key, 'defaults': defaults['fields']}
            elif mode in {'edit', 'read'}:
                name = parser.name()
                label_token = parser.take()
                if label_token[0] != 'string':
                    raise ValueError('Instance fields require a quoted label')
                label = json.loads(label_token[1])
                driver = None
                if parser.peek() == 'drivenBy':
                    parser.take('drivenBy'); driver = parser.name()
                view['fields'].append({'name': name, 'label': label, 'editable': mode == 'edit', 'driver': driver})
            else:
                raise ValueError('Instance view expects loop, edit, read, or rows')
            parser.take(';')
        parser.take('}')
        yield view


def keyed_rows(expression, key):
    if not expression or expression['kind'] != 'list':
        return None
    rows = {}
    for index, row in enumerate(expression['items']):
        fields = row.get('fields', {})
        identifier = fields.get(key, {})
        if row['kind'] != 'record' or identifier.get('kind') != 'string' or identifier['value'] in rows:
            return None
        rows[identifier['value']] = (index, fields)
    return rows


def instance_configuration(method, parameters, wireframe, views, field_controls=()):
    from studio_parameter_controls import any_refs

    ports = {port['name']: port['type'] for port in method['method_signature'].get('outputs', [])}
    outputs = wireframe.get('port_results', {}).get('make_output', {})
    controls = {row['id']: row for row in parameters}
    for control in field_controls:
        controls[control['name']]={**controls.get(control['name'],{}),**control}
    loops = {}
    slots = {}
    for slot, loop, path in replaceable_loops(method.get('mt_body', [])):
        loops.setdefault(loop['id'], loop)
        slots[path, slot] = loop['id']
    calls = {}
    for call in wireframe.get('program_trace', []):
        declaration = call.get('declared_at') or {}
        slot = declaration.get('replaceable_slot')
        loop_id = slots.get((declaration.get('source_path'), slot))
        call_path = re.sub(r'\[\d+\]', '', call['instance_path'])
        if loop_id and call_path == f'make_output.{loop_id}.{slot}':
            calls.setdefault(loop_id, []).append(call)
    instances = []
    for view in views:
        output = view['output']
        geometry = {item.get('label'): item.get('id') for item in outputs.get(view['geometry'], [])}
        schema = SCHEMAS.get(ports.get(output, '')[5:-1], {})
        parameter = controls.get(view['overrides'], {})
        override_schema = SCHEMAS.get(parameter.get('type', '')[5:-1], {})
        override_rows = keyed_rows(parameter.get('default'), 'name')
        row_spec = view.get('rows')
        target_rows = keyed_rows(controls.get(row_spec['parameter'], {}).get('default'), row_spec['key']) if row_spec else None
        target_schema = SCHEMAS.get(controls.get(row_spec['parameter'], {}).get('type', '')[5:-1], {}) if row_spec else {}
        if view.get('slot'):
            loop_id = slots.get((method['source_path'], view['slot']))
            if not loop_id:
                raise ValueError(f"Instance view refers to {view['slot']}, which is not declared in a loop")
            loops[loop_id]['label'] = view['label']
        view_calls = {
            call['inputs'].get('instanceName'): (key, call)
            for key, group in calls.items() for call in group
            if isinstance(call['inputs'].get('instanceName'), str)
            and (not view.get('slot') or call['declared_at'].get('replaceable_slot') == view['slot'])
        }
        for item in outputs.get(output, []):
            name = item['name']
            loop_id, call = view_calls.get(name, (None, None))
            if not call:
                continue
            authored = (override_rows or {}).get(name, (None, {}))[1]
            fields = []
            for field in view['fields']:
                key = field['name']
                kind = schema[key]
                editable = field['editable'] and override_schema.get(key) == f'List<{kind}>'
                driven = any_refs(authored.get(key))
                value = item[key]
                unit = {'Length': 'm', 'Angle': 'deg'}.get(kind, '')
                if kind == 'Angle':
                    value = math.degrees(value)
                fields.append({**field, 'value': value, 'unit': unit, 'type': kind,
                               'driver': item.get(field['driver']) if field['driver'] else None,
                               'editable': editable and kind in {'Length', 'Angle', 'Real', 'Integer', 'Ratio'}
                               and override_rows is not None and not driven,
                               'overridden': bool(authored.get(key, {}).get('items')) if not driven else True})
            target = None
            if row_spec and target_rows is not None:
                values = target_rows.get(name, (None, row_spec['defaults']))[1]
                parameter_fields={f['name']:f for f in controls.get(row_spec['parameter'],{}).get('fields',[])}
                target = {'fields': [
                    {'name': key, 'expression': expression_source(values[key]), 'type': target_schema[key],
                     'choices':parameter_fields.get(key,{}).get('choices'),
                     'editable': not any_refs(values[key]) or (target_schema[key].startswith(('Method<','List<Method<'))
                         and expression_source(values[key]) in [c['value'] for c in parameter_fields.get(key,{}).get('choices',[])])}
                    for key in row_spec['defaults'] if key in values
                ]}
            instances.append({'name': name, 'parent': item.get('parent'), 'geometry_id': geometry.get(name),
                              'fields': fields, 'target': target, 'loop_id': loop_id, 'id': output + ':' + name,
                              'call_path': call['instance_path'], 'view': output})
    configured = {row['call_path'] for row in instances}
    for loop_id, group in calls.items():
        for call in group:
            if call['instance_path'] in configured:
                continue
            instance_name = call['inputs'].get('instanceName', call['instance_path'].removeprefix('make_output.'))
            instances.append({'name': instance_name, 'parent': None, 'geometry_id': None, 'target': None,
                              'fields': [], 'loop_id': loop_id, 'id': call['instance_path'],
                              'call_path': call['instance_path'],
                              'implementation': call['class']})
    return instances, list(loops.values())


def edit_instance(root, payload):
    from studio_configuration import edit_configuration, parameter_default_span
    from studio_parameter_controls import replace_value_path, any_refs
    from studio_source_editing import authored_workspace
    from studio_body_editing import parse_expression

    source, relative, name = (payload[key] for key in ('source', 'source_path', 'instance'))
    operation, field = payload.get('operation'), payload.get('field')
    workspace = authored_workspace(root, relative, source)
    call_path = payload.get('call_path')
    instance = next((item for item in workspace.get('instance_configuration', [])
                     if item['name'] == name and (not call_path or item['call_path'] == call_path)), None)
    if not instance:
        raise ValueError('Select a generated instance in the current MT draft')
    view = next((view for view in instance_views(source) if view['output'] == instance.get('view')), None)
    if not view:
        raise ValueError('This instance has no editable fields declared in MT source')

    def authored_rows(parameter, key):
        kind, start, end = parameter_default_span(source, parameter)
        parser = Parser(source[start:end])
        _, keyword, offset = parser.take('default')
        default = source[start + offset + len(keyword):end].lstrip()
        rows = keyed_rows(Parser(default).expression(), key)
        if rows is None:
            raise ValueError('Edit the instance bindings in MT source')
        return kind, default, rows

    if operation in {'set', 'reset'}:
        control = next((row for row in instance['fields'] if row['name'] == field and row['editable']), None)
        if not control:
            raise ValueError('This instance value is driven by MT source')
        parameter = view['overrides']
        kind, default, rows = authored_rows(parameter, 'name')
        index, values = rows.get(name, (None, {}))
        if operation == 'reset':
            if not control['overridden']:
                return workspace
            remaining = any(node.get('items') or any_refs(node) for key, node in values.items()
                            if key not in {'name', field})
            changed = replace_value_path(default, [index, field], '[]') if remaining else (
                replace_value_path(default, [index], '', 'remove'))
        else:
            expression = payload['expression'].strip()
            if any_refs(parse_expression(expression)):
                raise ValueError('Use a literal value in the instance inspector')
            value = '[' + expression + ']'
            if index is None:
                schema = SCHEMAS[kind[5:-1]]
                fields = [f'{key}: {value if key == field else "[]"}' for key in schema if key != 'name']
                row = '{name: ' + json.dumps(name) + ', ' + ', '.join(fields) + '}'
                changed = replace_value_path(default, [], row, 'append')
            else:
                changed = replace_value_path(default, [index, field], value)
    elif operation == 'target' and instance['target'] is not None:
        row_spec = view['rows']
        parameter, key = row_spec['parameter'], row_spec['key']
        _, default, rows = authored_rows(parameter, key)
        index, _ = rows.get(name, (None, {}))
        if not any(control['name'] == field and control['editable'] for control in instance['target']['fields']):
            raise ValueError('This instance value is driven by MT source')
        expression = payload['expression'].strip()
        control=next(control for control in instance['target']['fields'] if control['name']==field)
        choices=[c['value'] for c in control.get('choices') or []]
        if any_refs(parse_expression(expression)) and expression not in choices:
            raise ValueError('Use a literal value in the instance inspector')
        if index is None:
            fields = [f'{k}: {expression if k == field else expression_source(node)}'
                      for k, node in row_spec['defaults'].items()]
            row = '{' + key + ': ' + json.dumps(name) + ', ' + ', '.join(fields) + '}'
            changed = replace_value_path(default, [], row, 'append')
        else:
            changed = replace_value_path(default, [index, field], expression,reference_values=choices)
    else:
        raise ValueError('Unknown instance edit')
    return edit_configuration(root, {'source_path': relative, 'source': source,
                                     'parameter': parameter, 'expression': changed})
