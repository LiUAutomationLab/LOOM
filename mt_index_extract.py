"""Source-backed, tabular MT extraction; no LLM or geometry invention."""
from __future__ import annotations

import re

from kg2_methods import _without_comments
from mt_descriptor import DescriptorError, Parser
from mt_source_document import mask, sections, statements


def expression(text):
    try:
        return Parser(text).expression()
    except (DescriptorError, IndexError):
        return None


def quantity(value):
    if value and value['kind']=='number':return value['value'],value.get('unit')
    if value and value['kind']=='unary':
        number,unit=quantity(value['operand'])
        return (number * (-1 if value['operator']=='-' else 1),unit) if number is not None else (None,None)
    return None,None


def scalar(text):
    value = expression(text)
    number,unit=quantity(value)
    if number is not None:return number,None,unit
    if value and value['kind'] == 'string':
        return None, value['value'], None
    if text.strip() in {'true', 'false'}:
        return int(text.strip() == 'true'), None, None
    return None, text.strip(), None


def reference_paths(text):
    """Keep field/index paths; quoted literals are not symbol references."""
    clean = mask(text)
    return list(dict.fromkeys(re.findall(r'\b[A-Za-z_]\w*(?:\.[A-Za-z_]\w*|\[[^\]]+\])+', clean)))


class Extractor:
    def __init__(self, source, record):
        self.source, self.record = record.get('effective_source', source), record
        self.elements, self.bindings, self.diagnostics = {}, [], []
        self.add('@class', 'ClassRoot', parent=None, display_name=record['name'])

    def add(self, symbol, kind, parent='@class', **values):
        row = self.elements.setdefault(symbol, {
            'symbol_path': symbol, 'kind': kind, 'parent_path': parent,
            'display_name': symbol.rsplit('.', 1)[-1], 'section': symbol.split('.', 1)[0],
            'mt_type': None, 'value_number': None, 'value_text': None, 'unit': None,
            'minimum': None, 'maximum': None, 'direction': None, 'cardinality_min': None,
            'cardinality_max': None, 'unbounded': 0, 'optional': 0, 'construction_name': None,
            'operation_name': None, 'expression_text': None, 'geometry_origin': None,
            'resolution_state': None, 'source_text': None, 'origin': 'Authored'})
        row.update(values)
        return symbol

    def bind(self, target, slot, rhs, kind='Assignment', position=0):
        self.bindings.append({'target_path': target, 'target_slot': slot, 'rhs': rhs.strip(),
                              'kind': kind, 'position': position})

    def field(self, parent, key, value):
        row = self.elements[parent]
        if key == 'label':
            row['display_name'] = scalar(value)[1] or value
        elif key == 'origin':
            row['geometry_origin'] = value.strip()
        elif key == 'state':
            row['resolution_state'] = value.strip()
        node = expression(value)
        if node and node['kind'] == 'record':
            from mt_collection_components import expression_source
            symbol = self.add(parent + '.' + key, 'BindingRecord', parent, expression_text=value)
            for name, item in node['fields'].items():
                self.field(symbol, name, expression_source(item))
        elif node and node['kind'] == 'list':
            # Coordinates and sampled profiles are stored component by component.
            def flatten(item, suffix):
                if item['kind'] == 'list':
                    for i, child in enumerate(item['items']): flatten(child, suffix + f'[{i}]')
                else:
                    number = item.get('value') if item['kind'] == 'number' else None
                    self.add(parent + '.' + key + suffix, 'Field', parent, value_number=number,
                             value_text=item.get('value') if item['kind'] == 'string' else None,
                             unit=item.get('unit'), expression_text=value if number is None else None)
            flatten(node, '')
        else:
            number, text, unit = scalar(value)
            self.add(parent + '.' + key, 'Field', parent, value_number=number, value_text=text,
                     unit=unit, expression_text=value)
        self.bind(parent, key, value, 'Membership' if key == 'members' else 'Property')
        if node and node['kind']=='call' and node['name']=='bind' and len(node['arguments'])==2 and node['arguments'][0]['kind']=='ref':
            from mt_collection_components import expression_source
            symbol=self.add(parent+'.'+key+'.callable','BoundMethod',parent,
                            construction_name='.'.join(node['arguments'][0]['path']),source_text=value)
            self.bind(symbol,'context',expression_source(node['arguments'][1]),'BoundContext')

    def walk(self, body, parent, section):
        parts=statements(body)
        # Declarations can be below their bindings. Register only their symbols
        # here; the normal walk retains source text and extracts bindings once.
        for raw in parts:
            code=_without_comments(raw).strip()
            candidates=statements(code[code.find('{')+1:code.rfind('}')]) if re.match(r'components\s*\{',code) else [code]
            for candidate in candidates:
                match=re.match(r'\s*module\s+([\w.]+(?:\s*<[^;{}]+>)?)\s+(\w+)',candidate)
                if match:
                    prefix=parent if self.elements.get(parent,{}).get('kind') in {'Loop','ConditionalBranch'} else section
                    self.add(prefix+'.'+match[2],'Module',parent,construction_name=re.sub(r'\s+','',match[1]))
        for raw in parts:
            text = _without_comments(raw).strip().rstrip(';').strip()
            if not text: continue
            if re.match(r'if\b',text):
                parser=Parser(raw);parser.in_algorithm=section=='algorithm'
                conditional=parser.body_statement()
                symbol=self.add(parent+'.'+conditional['id']+'.'+str(len(self.elements)),'Conditional',parent,source_text=raw)
                from mt_collection_components import expression_source
                self.bind(symbol,'condition',expression_source(conditional['condition']),'ConditionalTest')
                for branch in ['then','else']:
                    target=self.add(symbol+'.'+branch,'ConditionalBranch',symbol)
                    self.walk('\n'.join(raw[slice(*s['span'])] for s in conditional[branch]),target,section)
                continue
            loop=re.fullmatch(r'for\s+each\s+(\w+)\s+in\s+(.+?)\s*\{(.*)\}',text,re.S)
            if loop:
                prefix=parent if self.elements.get(parent,{}).get('kind') in {'Loop','ConditionalBranch'} else section
                symbol=self.add(prefix+'.each_'+loop[1],'Loop',parent,expression_text=loop[2],source_text=raw)
                self.add(symbol+'.'+loop[1],'LoopVariable',symbol)
                self.bind(symbol,'sequence',loop[2],'OrderedIteration')
                self.walk(loop[3],symbol,section)
                continue
            append=re.fullmatch(r'append\s+(.+?)\s+to\s+([\w.]+)',text,re.S)
            if append:
                symbol=self.add(parent+'.append.'+str(len(self.elements)),'Append',parent,expression_text=append[1],source_text=raw)
                self.bind(symbol,'list',append[2],'AppendTarget');self.bind(symbol,'value',append[1],'OrderedAppend')
                continue
            parameter = re.match(r'(parameter|derived)\s+(\w+(?:\s*<[^;]+?>)?)\s+(\w+)(.*)', text, re.S)
            if parameter:
                role, typ, name, tail = parameter.groups()
                typ = re.sub(r'\s+','',typ)
                symbol = 'configuration.' + name
                row = self.elements[self.add(symbol, 'Parameter', mt_type=typ,
                                              optional=int(role == 'derived'), source_text=raw)]
                domain = re.search(r'\bdomain\s*(\[[^\]]+\])', tail)
                if domain:
                    parsed = expression(domain[1])
                    if parsed and parsed['kind'] == 'list' and len(parsed['items']) == 2:
                        left, right = parsed['items']
                        lo,lo_unit=quantity(left);hi,hi_unit=quantity(right)
                        if lo is not None and hi is not None and lo_unit==hi_unit:
                            row.update(minimum=lo, maximum=hi, unit=lo_unit)
                default = re.search(r'\bdefault\s+(.+)', tail, re.S)
                if default:
                    number, value, unit = scalar(default[1])
                    row.update(value_number=number, value_text=value, unit=unit or row['unit'], expression_text=default[1])
                    if typ.startswith('Method<'):
                        node=expression(default[1])
                        if node and node['kind']=='ref': row['construction_name']='.'.join(node['path'])
                continue
            declaration = re.match(r'(object|frame|interface|module)\s+([\w.]+(?:\s*<[^;{}]+>)?)\s+([\w.]+)\s*(.*)', text, re.S)
            if declaration:
                kind, typ, name, tail = declaration.groups()
                typ = re.sub(r'\s+','',typ)
                prefix=parent if self.elements.get(parent,{}).get('kind') in {'Loop','ConditionalBranch'} else section
                symbol = prefix + '.' + name
                mapping = {'object': 'GeometryObject', 'frame': 'Frame', 'interface': 'Interface', 'module': 'Module'}
                self.add(symbol, mapping[kind], parent, mt_type=None if kind == 'module' else typ,
                         construction_name=typ if kind == 'module' else None, source_text=raw)
                if tail.startswith('{'): self.walk(tail[1:tail.rfind('}')], symbol, section)
                continue
            if section == 'contract' and self.elements[parent]['mt_type'] == 'Method':
                match = re.fullmatch(r'(input|output)\s+([\w<>,\s]+)\s+(\w+)', text)
                if match:
                    direction, kind, name = match.groups()
                    self.add(f'{parent}.{direction}.{name}', 'InterfaceField', parent, display_name=name,
                             direction=direction.title(), mt_type=re.sub(r'\s+', '', kind), source_text=raw)
                    continue
            architecture = re.match(r'(product|component|function)\s+(\w+)\s*\{(.*)\}', text, re.S)
            if architecture:
                kind, name, inner = architecture.groups()
                symbol = self.add(section + '.' + name, kind.title(), parent, source_text=raw)
                self.walk(inner, symbol, section)
                continue
            method = re.match(r'method\s+([\w.]+)\s*\{(.*)\}', text, re.S)
            if method:
                self.elements[parent]['construction_name'] = method[1]
                self.walk(method[2], parent, section)
                continue
            realize = re.match(r'((?:geometry|geometryObjects)\.[\w.]+)\s*=\s*module\s+([\w.]+)\s*\{(.*)\}', text, re.S)
            if realize:
                symbol = realize[1].replace('geometryObjects.', 'geometry.', 1)
                self.add(symbol, 'GeometryObject', construction_name=realize[2], source_text=raw)
                self.walk(realize[3], symbol, section)
                continue
            output = re.match(r'output\s+(\w+)\s+(\w+)\s*\{(.*)\}', text, re.S)
            if output:
                symbol = self.add(section + '.output.' + output[2], 'Port', mt_type=output[1], direction='Output', source_text=raw)
                self.walk(output[3], symbol, section)
                continue
            interface = re.match(r'(require|expose)\s+interface\s+([\w.]+)\s+as\s+(\w+)\s+cardinality\s*\[(\d+),\s*(\d+|\*)\]', text)
            if interface:
                direction, ref, name, minimum, maximum = interface.groups()
                symbol = self.add(section + '.port.' + name, 'Port', direction='Input' if direction == 'require' else 'Output',
                                  cardinality_min=int(minimum), cardinality_max=None if maximum == '*' else int(maximum),
                                  unbounded=int(maximum == '*'), source_text=raw)
                self.bind(symbol, 'contract', ref, 'InterfaceMapping')
                continue
            field = re.match(r'field\s+(\w+)\s+(\w+)(.*)', text, re.S)
            if field:
                typ, name, tail = field.groups()
                symbol = self.add(parent + '.' + name, 'InterfaceField', parent, mt_type=typ,
                                  optional=int(bool(re.search(r'\boptional\b', tail))), source_text=raw)
                placeholder = re.search(r'\bplaceholder\s+(.+)', tail, re.S)
                if placeholder:
                    self.elements[symbol]['expression_text'] = placeholder[1]
                    self.bind(symbol, 'placeholder', placeholder[1], 'Placeholder')
                continue
            operation = re.fullmatch(r'operation\s+(\w+)', text)
            if operation:
                self.elements['@class']['operation_name'] = operation[1]
                self.add(section + '.operation', 'Operation', operation_name=operation[1], source_text=raw)
                continue
            block = re.match(r'(\w+)\s*\{(.*)\}', text, re.S)
            if block:
                name, inner = block.groups()
                if name in {'components','expressions'} and section=='algorithm':
                    self.walk(inner,parent,section)
                elif name == 'compute':
                    self.elements['@class']['operation_name'] = 'mtCompute'
                    symbol = self.add('geometry.compute', 'Computation', operation_name='mtCompute', source_text=raw)
                    self.walk(inner, symbol, 'geometry')
                elif name in {'constraints', 'relationships', 'connections', 'relations', 'bindings', 'arguments', 'conventions', 'requires'}:
                    self.walk(inner, parent, name)
                elif name in {'aliases', 'concepts'}:
                    for i, statement in enumerate(statements(inner)):
                        value = statement.strip().rstrip(';')
                        self.add(f'@class.{name}[{i}]', 'Alias' if name == 'aliases' else 'Concept',
                                 value_text=scalar(value)[1], source_text=statement)
                else:
                    self.add(f'{parent}.{name}', 'Metadata', parent, source_text=raw, expression_text=inner)
                continue
            let = re.fullmatch(r'let\s+([\w.]+(?:\s*<[^;=]+>)?)\s+(\w+)\s*=\s*(.+)', text, re.S)
            if let:
                typ, name, rhs = let.groups()
                prefix=parent if self.elements.get(parent,{}).get('kind') in {'Loop','ConditionalBranch'} else section
                symbol = self.add(prefix + '.' + name, 'ComputedValue', parent, mt_type=typ, expression_text=rhs, source_text=raw)
                self.bind(symbol, 'expression', rhs, 'Computation')
                node = expression(rhs)
                if node and node['kind'] == 'comprehension':
                    from mt_collection_components import expression_source
                    self.add(symbol + '.' + node['variable'], 'MapVariable', symbol)
                    self.bind(symbol, 'sequence', expression_source(node['sequence']), 'OrderedProjection')
                continue
            mapped = re.fullmatch(r'map\s+([\w.]+)\s+(\w+)\s+over\s+(.+?)\s+as\s+(\w+)\s*\{(.*)\}', text, re.S)
            if mapped:
                cls, name, sequence, variable, body = mapped.groups()
                symbol = self.add(section + '.' + name, 'MappedModule', parent, construction_name=cls, source_text=raw)
                self.bind(symbol, 'sequence', sequence, 'OrderedMap')
                self.add(symbol + '.' + variable, 'MapVariable', symbol)
                self.walk(body, symbol, section)
                continue
            check = re.fullmatch(r'check\s+(.+)', text, re.S)
            if check:
                symbol = self.add(f'{parent}.check.{len(self.elements)}', 'Constraint', parent, expression_text=check[1], source_text=raw)
                self.bind(symbol, 'condition', check[1], 'Dependency')
                continue
            assignment = re.match(r'([\w.\[\]]+)\s*=\s*(.+)', text, re.S)
            if assignment:
                lhs, rhs = assignment.groups()
                if lhs.startswith('outputs.') and lhs.endswith('.visibility'):
                    name = lhs[len('outputs.'):-len('.visibility')]
                    signature = self.record.get('method_signature') or {}
                    outputs = signature.get('outputs', [signature.get('output', {})])
                    port = next((p for p in outputs if p.get('name') == name), None)
                    from mt_visibility import geometric_type
                    if not port or not geometric_type(port['type']):
                        self.diagnostics.append('Unknown or non-geometric visibility output: ' + name)
                        continue
                    inputs = [*signature.get('value_inputs', []), *signature.get('geometry_inputs', [])]
                    duplicate = any(p['name'] == name for p in inputs)
                    target = 'methodSignature.' + ('output.' if duplicate else '') + name
                    self.bind(target, 'visibility', rhs, 'Visibility')
                    continue
                if '.' in lhs:
                    target, slot = lhs.rsplit('.', 1)
                    target = target.replace('geometryObjects.', 'geometry.', 1)
                    if not target.startswith(('geometry.', 'collections.', 'components.', 'expressions.', 'algorithm.', 'declarations.', 'contract.', 'configuration.', 'engineering.')):
                        if section=='algorithm':
                            candidates=[parent+'.'+target,'algorithm.'+target,'components.'+target]
                            target=next((name for name in candidates if name in self.elements),'algorithm.'+target)
                        else:target = ('components.' if section=='expressions' else 'engineering.' if 'engineering.'+target in self.elements else 'geometry.') + target
                else:
                    target, slot = parent, lhs
                    if section=='relations' and 'configuration.'+lhs in self.elements:
                        target,slot='configuration.'+lhs,'expression'
                node = expression(rhs)
                if node and (node['kind'] == 'record' or node['kind']=='call' and node['name']=='bind') and target in self.elements:
                    self.field(target, slot, rhs)
                else:
                    self.bind(target, slot, rhs, 'Membership' if slot == 'members' else 'Visibility' if slot == 'visibility' else 'Assignment')
                continue
            constraint = re.match(r'(positive|zero)\s+(.+)', text, re.S)
            if constraint or section == 'constraints':
                symbol = f'@constraint.{len(self.elements)}'
                expr = constraint[2] if constraint else text
                self.add(symbol, 'Constraint', parent, mt_type=constraint[1] if constraint else 'Comparison',
                         expression_text=expr, source_text=raw, display_name=text)
                self.bind(symbol, 'condition', expr, 'Dependency')
                continue
            relation = re.fullmatch(r'(\w+)\s+(AttachedTo|ContainedIn|AdjacentTo|AlignedWith)\s+(\w+)(?:\s+role\s+"[^"]*")?', text)
            if relation:
                self.bind('engineering.' + relation[3], relation[2], 'engineering.' + relation[1], 'PhysicalRelation')
                continue
            relation_block = re.match(r'(?:relation|relationship)\s+(\w+)\s+(\w+)\s*\{(.*)\}', text, re.S)
            if relation_block:
                symbol = self.add(section + '.' + relation_block[2], 'Relationship', mt_type=relation_block[1], source_text=raw)
                self.walk(relation_block[3], symbol, section)
                continue
            connect = re.match(r'connect\s+([\w.]+)\s+to\s+([\w.]+)', text)
            if connect:
                target, slot = connect[2].rsplit('.', 1)
                self.bind('engineering.' + target, slot, 'engineering.' + connect[1], 'Connection')
                continue
            prop = re.match(r'(\w+)\s+(.+)', text, re.S)
            if prop:
                self.field(parent, prop[1], prop[2])
            else:
                self.add(f'{parent}.raw.{len(self.elements)}', 'RawDeclaration', parent, source_text=raw)
                if section != 'requires': self.diagnostics.append('Unmodeled declaration: ' + text[:100])

    def extract(self):
        from mt_class_features import class_header, defaulted_ports, selectable_implementation, supports_inheritance
        source_sections = sections(self.source)
        blocks = {block['name']: block['body'] for block in source_sections}
        method = next(iter(self.record.get('methods', [])), {})
        if selectable_implementation(self.record):
            extendable = supports_inheritance(class_header(self.source), blocks, require_body=True)
            self.elements['@class']['resolution_state'] = 'Extendable' if extendable else 'Selectable'
        elif method.get('type_parameters') and not self.record.get('deprecated') and method['runtime_support']['status'] != 'definition_only':
            self.elements['@class']['resolution_state'] = 'Generic'
        if method.get('operation') in {'mtCompute', 'compositePointLine'}:
            self.elements['@class']['operation_name'] = method['operation']
        if method.get('mt_body') and not method.get('composite'):
            for scope in method.get('execution_sections', ['geometry']):
                if scope=='components':continue  # Declarations are not an executable body.
                self.add(scope + '.body', 'Computation', operation_name='mtCompute',
                         source_text=blocks.get(scope))
        for block in source_sections:
            if block['name'] == 'methodSignature': continue
            self.walk(block['body'], '@class', block['name'])
        signature = self.record.get('method_signature')
        if signature:
            defaulted = defaulted_ports(self.record)
            for direction, ports in [('Input', signature['geometry_inputs']), ('ValueInput', signature['value_inputs']), ('Output', signature.get('outputs', [signature['output']]))]:
                for port in ports:
                    duplicate = direction == 'Output' and any(row['name'] == port['name'] for row in [*signature['geometry_inputs'], *signature['value_inputs']])
                    path = self.add('methodSignature.' + ('output.' if duplicate else '') + port['name'], 'Port', mt_type=port['type'], direction='StaticInput' if port.get('static') else direction,
                                    optional=int(port.get('optional', False)), cardinality_min=port.get('minimum'),
                                    cardinality_max=port.get('maximum'), unbounded=int('maximum' in port and port['maximum'] is None))
                    if direction == 'ValueInput' and port['name'] in defaulted:
                        self.elements[path]['resolution_state'] = 'Defaulted'
                    if port.get('source'):
                        self.bind(path, 'source', ((port.get('source_namespace', 'geometry') + '.') if direction == 'Output' else '') + port['source'],
                                  'OutputSource' if direction == 'Output' else 'ParameterSource')
            for port in signature.get('output_ports', []):
                path = self.add('methodSignature.expose.' + port['name'], 'Port', mt_type=port['type'], direction='Output')
                self.bind(path, 'member', 'geometry.' + port['source'], 'ExposedOutput')
            for port,field in signature.get('object_mapping', {}).items():
                self.bind('methodSignature.'+port,'objectProperty',
                          'geometry.output.'+signature['output']['name']+'.'+field,'ObjectMapping')
        if features := self.record.get('class_features'):
            for row in self.elements.values():
                if row['section'] in {'algorithm', 'configuration', 'methodSignature'}:
                    row['origin'] = 'EffectiveClass'
            if base := features['base']:
                symbol = self.add('inheritance.base', 'BaseClass', display_name=base, construction_name=base)
                self.bind('@class', 'base', symbol, 'Extends')
            for interface in features.get('implements', []):
                symbol = self.add('methodSignature.implements.' + interface, 'ImplementedInterface',
                                  display_name=interface, construction_name=interface)
                self.bind('@class', 'interface', symbol, 'Implements')
            for name, slot in features['slots'].items():
                candidates = [row['symbol_path'] for row in self.elements.values()
                              if row['kind'] == 'Module' and row['symbol_path'].endswith('.' + name)
                              and row['construction_name'] == slot['selected']]
                module = candidates[0] if len(candidates) == 1 else self.add(
                    'replaceable.' + name, 'Module', display_name=name, construction_name=slot['selected'])
                contract = self.add(module + '.interface', 'SlotInterface', module,
                                    display_name=slot['contract'], construction_name=slot['contract'])
                self.bind(module, 'interface', contract, 'ConstrainedBy')
                if slot['selected'] != slot['default']:
                    default = self.add(module + '.default', 'DefaultClass', module,
                                       display_name=slot['default'], construction_name=slot['default'])
                    self.bind(module, 'default', default, 'ReplacesDefault')
        return list(self.elements.values()), self.bindings, self.diagnostics


def extract(source, record):
    return Extractor(source, record).extract()
