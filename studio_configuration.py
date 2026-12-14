"""Typed configuration projection and lossless parameter-default edits."""
import re

from kg2_methods import _parameter_rows, _block, _without_comments
from mt_descriptor import Parser
from mt_source_document import sections, statements, mask
from mt_types import callable_type

NUMERIC = {'Integer','Real','Ratio','Length','Angle'}


def configuration_parameters(source, definition, catalog, evaluated_outputs=None):
    from studio_parameter_controls import value_control
    from mt_collection_components import expression_source

    annotation = next((block['body'] for block in sections(source) if block['name'] == 'annotation'), '')
    field_choices = {}
    interfaces = {}
    literal_choices = {}; groups = {}
    for statement in statements(annotation):
        # Presentation hints are authored in MT; validation remains in the MT
        # algorithm, so Configure never becomes another source of model rules.
        hint=Parser(statement)
        if hint.peek()=='parameterChoices':
            hint.take();symbol=hint.name()
            if hint.peek()=='values':
                from mt_descriptor import literal
                hint.take();values=hint.expression();hint.take(';')
                if hint.peek() or values['kind']!='list':raise ValueError('parameterChoices values requires a literal list')
                literal_choices[symbol]=[{'label':str(literal(v)),'value':expression_source(v)} for v in values['items']]
        elif hint.peek()=='parameterGroup':
            from mt_descriptor import literal
            hint.take();title=literal(hint.expression());hint.take('includes');members=hint.expression();hint.take(';')
            if not isinstance(title,str) or members['kind']!='list' or hint.peek():raise ValueError('parameterGroup requires a title and parameter list')
            for member in members['items']:
                if member['kind']!='ref' or len(member['path'])!=1:raise ValueError('parameterGroup members must name configuration parameters')
                symbol=member['path'][0]
                if symbol in groups:raise ValueError('A parameter can belong to only one group')
                groups[symbol]=title
        match = re.fullmatch(r'\s*parameterChoices\s+(\w+)\.(\w+)\s+from\s+outputs\.(\w+)\s*;', mask(statement))
        if match:
            parameter, field, output = match.groups()
            names = (evaluated_outputs or {}).get(output)
            if isinstance(names, list) and all(isinstance(name, str) for name in names):
                field_choices[parameter, field] = [
                    {'label': name, 'value': expression_source({'kind': 'string', 'value': name})}
                    for name in dict.fromkeys(names)
                ]
        declared = re.fullmatch(r'\s*parameterChoices\s+(\w+)(?:\.(\w+))?\s+implements\s+([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)\s*;', mask(statement))
        if declared:
            parameter,field,interface=declared.groups();interfaces[parameter,field]=interface
    def method_options(kind, interface=None):
        from collections import Counter
        choices={}
        for method in catalog['methods']:
            if not method.get('selectable') or method.get('type_parameters'):continue
            if interface and interface not in method.get('class_features',{}).get('implements',[]):continue
            try:
                if callable_type(method)==kind:
                    name=method['qualified_class'];choices[name]={'value':name,'label':name}
            except ValueError:pass
        counts=Counter(name.rsplit('.',1)[-1] for name in choices)
        return [{**choice,'label':name.rsplit('.',1)[-1] if counts[name.rsplit('.',1)[-1]]==1 else name}
                for name,choice in choices.items()]
    result = []
    variables = definition.get('type_parameters',[]) if definition else []
    for parameter in _parameter_rows(_block(_without_comments(source),'configuration')):
        optional=parameter.get('optional',False) or bool(definition and any(
            p.get('optional') and p.get('source')=='configuration.'+parameter['name']
            for p in definition['method_signature']['value_inputs']))
        symbolic = any(re.search(r'\b'+re.escape(v)+r'\b',parameter['type']) for v in variables)
        options = []
        if parameter['type'].startswith('Method<') and not symbolic:
            options=method_options(parameter['type'],interfaces.get((parameter['name'],None)))
        control = value_control(parameter['type'], parameter.get('expression'), parameter.get('domain'))
        if parameter['name'] in literal_choices:
            control.update(editor='choice',options=literal_choices[parameter['name']])
            options=literal_choices[parameter['name']]
        for field in control.get('fields', []):
            choices = field_choices.get((parameter['name'], field['name']))
            if field['type'] == 'String' and choices is not None:
                field['choices'] = choices
            method_kind=field['type'][5:-1] if field['type'].startswith('List<Method<') else field['type']
            if method_kind.startswith('Method<'):
                field['choices']=method_options(method_kind,interfaces.get((parameter['name'],field['name'])))
                if field['type'].startswith('List<'):
                    field['choices']=[{'value':'[]','label':'Use model preset'}]+[
                        {'value':'['+c['value']+']','label':c['label']} for c in field['choices']]
                eligible={choice['value'] for choice in field['choices']}
                for index,row in enumerate(control.get('rows',[])):
                    if row.get(field['name']) not in eligible and field['name'] not in control['driven_fields'][index]:
                        control['driven_fields'][index].append(field['name'])
                    elif row.get(field['name']) in eligible and field['name'] in control['driven_fields'][index]:
                        control['driven_fields'][index].remove(field['name'])
        result.append({**control,
                       'name':parameter['name'],'type':parameter['type'],'required':parameter['required'],
                       'group':groups.get(parameter['name']),
                       'optional':optional,
                       'expression':parameter['default'] or '', 'symbolic':symbolic,
                       'target':{'parameter':parameter['name']},
                       'binding_label':'configuration.'+parameter['name'],
                       'interface':interfaces.get((parameter['name'],None)),
                       'options':options})
    return result


def parameter_default_span(source, symbol):
    for section in sections(source):
        if section['name']!='configuration': continue
        offset = section['open']+1
        for statement in statements(section['body']):
            if not re.match(r'\s*parameter\b',mask(statement)): offset+=len(statement); continue
            parser=Parser(statement)
            parser.take('parameter'); kind=parser.type_name(); name=parser.name()
            if parser.peek()=='domain': parser.take('domain'); parser.expression()
            start=parser.tokens[parser.index][2]
            if parser.peek() in {'required','optional'}: parser.take()
            else: parser.take('default'); parser.expression()
            previous=parser.tokens[parser.index-1]
            end=previous[2]+len(previous[1])
            if name==symbol:
                while end>start and statement[end-1].isspace(): end-=1
                return kind,offset+start,offset+end
            offset+=len(statement)
    raise ValueError('Configuration parameter not found: '+symbol)


def edit_configuration(root, payload):
    from studio_body_editing import parse_expression, validate_body_workspace
    from studio_source_editing import authored_workspace
    from mt_compute import ComputeRuntime, Datum
    from mt_descriptor import literal
    source,relative,name=payload['source'],payload['source_path'],payload['parameter']
    kind,start,end=parameter_default_span(source,name)
    text=payload.get('expression','').strip()
    if text: parse_expression(text)
    if 'path' in payload:
        from studio_parameter_controls import replace_value_path
        from mt_compute import SCHEMAS
        element=kind[5:-1] if kind.startswith('List<') else kind
        field=payload['path'][-1] if payload['path'] else None
        references=[]
        if isinstance(field,str) and SCHEMAS.get(element,{}).get(field,'').startswith(('Method<','List<Method<')):
            from kg2_methods import compile_catalog
            catalog=compile_catalog(root,source_overrides={relative:source})
            definition=next(m for m in catalog['methods'] if m['source_path']==relative and not m.get('type_definition_id'))
            parameter=next(p for p in configuration_parameters(source,definition,catalog) if p['name']==name)
            choices=next(f for f in parameter['fields'] if f['name']==field)['choices']
            references=[c['value'] for c in choices]
            if text not in references:raise ValueError('Choose a compatible MT class that explicitly implements the field interface')
        original=source[start:end]
        if not original.startswith('default '): raise ValueError('A structured edit requires an authored default')
        text=replace_value_path(original[len('default '):],payload['path'],text,payload.get('action'),reference_values=references)
    from mt_descriptor import parse_descriptor
    parsed = parse_descriptor(source)
    if parsed.get('implemented_interfaces'):
        from kg2_methods import parse_mt
        parsed = parse_mt(root / relative, root, source=source)
    signature = parsed.get('method_signature') or {}
    optional=any(p.get('optional') and p.get('source')=='configuration.'+name for p in signature.get('value_inputs',[]))
    changed=source[:start]+('default '+text if text else 'optional' if optional else 'required')+source[end:]
    result=authored_workspace(root,relative,changed)
    if kind.startswith('Method<') and text:
        control=next((p for p in result.get('configuration_parameters',[]) if p['name']==name),None)
        if control and control.get('interface') and text not in {p['value'] for p in control.get('options',[])}:
            raise ValueError('Choose a compatible MT class that explicitly implements the parameter interface')
    definition=next((m for m in result['catalog']['methods'] if m['source_path']==relative and not m.get('type_definition_id')),None)
    if text and definition and not definition.get('type_parameters'):
        runtime=ComputeRuntime(result['catalog'])
        configured={}
        for p in definition.get('configuration',[]):
            if p.get('default') is not None:
                if p['type'] in {'PlaneSelection','SplineType'}:
                    value=literal(p['default'])
                    if p['type']=='PlaneSelection':
                        from point_line_evaluator import PLANE_AXES
                        if value not in PLANE_AXES:raise ValueError('Plane must be XY, XZ or YZ')
                    if not isinstance(value,str):raise ValueError(p['type']+' requires a named literal')
                    configured[p['id']]=Datum(p['type'],value)
                else:configured[p['id']]=runtime.argument(p['default'],p['type'],{'configuration':Datum('Record',configured)})
                if p.get('domain') is not None:
                    bounds=runtime.expression(p['domain'],{'configuration':Datum('Record',configured)})
                    value=configured[p['id']]
                    if len(bounds.value)!=2 or not bounds.value[0].value <= value.value <= bounds.value[1].value:
                        raise ValueError(p['id']+' must be within its MT domain')
    validate_body_workspace(result)
    if result.get('compilation_error'): raise ValueError(result['compilation_error'])
    if result.get('evaluation_error') and 'unresolved value input' not in result['evaluation_error']:
        raise ValueError(result['evaluation_error'])
    return result


def redeclare_source(source, slot, implementation):
    """Patch the class reference or insert one local redeclaration."""
    from mt_class_features import algorithm_directives, class_header
    from mt_source_document import closing

    newline = '\r\n' if '\r\n' in source else '\n'
    algorithm = next((block for block in sections(source) if block['name'] == 'algorithm'), None)
    declaration = f'redeclare {slot} = {implementation};'
    if algorithm:
        body_start = algorithm['open'] + 1
        offset = body_start
        for statement in statements(algorithm['body']):
            for row in algorithm_directives(statement):
                if row['kind'] == 'redeclare' and row['id'] == slot:
                    start, end = row['class_span']
                    return source[:offset + start] + implementation + source[offset + end:]
            offset += len(statement)
        indent = re.search(r'(?m)^([ \t]+)\S', mask(algorithm['body']))
        insertion = newline + (indent[1] if indent else '    ') + declaration
        if not source[body_start:].startswith(('\r\n', '\n')):
            insertion += newline
        return source[:body_start] + insertion + source[body_start:]
    end = closing(mask(source), class_header(source).end() - 1)
    prefix = '' if source[:end].endswith('\n') else newline
    insertion = prefix + newline.join(('  algorithm {', '    ' + declaration, '  }', ''))
    return source[:end] + insertion + source[end:]


def edit_replacement(root, index, payload):
    """Apply an indexed class choice to an in-memory MT draft and evaluate it."""
    from studio_body_editing import validate_body_workspace
    from studio_source_editing import authored_workspace

    relative, source = payload['source_path'], payload['source']
    slot, implementation = payload['slot'], payload['class']
    if not isinstance(source, str):
        raise ValueError('MT draft source must be text')
    choices = index.replacement_choices(relative, source)
    choice = next((row for row in choices if row['name'] == slot), None)
    if choice is None:
        raise ValueError('Choose a replaceable component in this MT class')
    if implementation not in [row['class'] for row in choice['options']]:
        raise ValueError(f'Choose an indexed class compatible with {choice["interface"]}')
    changed = source if implementation == choice['selected'] else redeclare_source(source, slot, implementation)
    result = authored_workspace(root, relative, changed)
    validate_body_workspace(result)
    if problem := result.get('compilation_error') or result.get('evaluation_error'):
        if 'unresolved value input (required binding)' not in problem:
            raise ValueError(problem)
    return result
