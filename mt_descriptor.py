"""Native MT geometry-object and realization declarations, without CAD execution."""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path
from typing import Any

from kg2_methods import _without_comments


TOKEN = re.compile(
    r'(?P<space>\s+)|(?P<string>"(?:\\.|[^"\\])*")|'
    r'(?P<number>(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)|'
    r'(?P<name>[A-Za-z_]\w*)|(?P<symbol>==|!=|<=|>=|[{}\[\]().,:;=+*/%<>-])'
)
UNITS = {"m", "mm", "cm", "ft", "in", "deg", "rad"}
UNIT_ALIASES = {'meter': 'm', 'meters': 'm', 'metre': 'm', 'metres': 'm', 'millimeters': 'mm', 'millimetres': 'mm',
                'centimeters': 'cm', 'centimetres': 'cm', 'degrees': 'deg', 'radians': 'rad', 'dimensionless': '', 'count': ''}


class DescriptorError(ValueError):
    pass


def reference(expression: dict) -> str:
    if expression.get("kind") != "ref":
        raise DescriptorError("Expected an object or property reference")
    return ".".join(expression["path"])


def literal(expression: dict | None, default: Any = None) -> Any:
    if expression is None:
        return default
    kind = expression["kind"]
    if kind == "number":
        value = expression["value"]
        return int(value) if value.is_integer() else value
    if kind in {"string", "boolean"}:
        return expression["value"]
    if kind == "ref":
        value = reference(expression)
        return {"none": None, "true": True, "false": False}.get(value, value)
    if kind == "list":
        return [literal(item) for item in expression["items"]]
    raise DescriptorError("This declaration requires a literal value")


class Parser:
    def __init__(self, source: str):
        if len(source) > 2_000_000:
            raise DescriptorError("MT source exceeds the 2 MB limit")
        self.source = _without_comments(source,preserve_width=True)
        self.tokens: list[tuple[str, str, int]] = []
        offset = 0
        while offset < len(self.source):
            match = TOKEN.match(self.source, offset)
            if not match:
                self.fail("Unsupported MT token", offset)
            if match.lastgroup != "space":
                self.tokens.append((match.lastgroup, match.group(), offset))
            offset = match.end()
        for index, token in enumerate(self.tokens[:-1]):
            if token[0] == "name" and token[1] == "geometry" and self.tokens[index + 1][1] == ".":
                self.tokens[index] = ("name", "geometryObjects", token[2])
        self.index = 0
        self.depth = 0

    def fail(self, message: str, offset: int | None = None):
        if offset is None:
            offset = self.tokens[self.index][2] if self.index < len(self.tokens) else len(self.source)
        line = self.source.count("\n", 0, offset) + 1
        raise DescriptorError(f"Line {line}: {message}")

    def peek(self) -> str:
        return self.tokens[self.index][1] if self.index < len(self.tokens) else ""

    def take(self, expected: str | None = None) -> tuple[str, str, int]:
        if self.index >= len(self.tokens):
            self.fail(f"Expected {expected or 'a token'}, reached end of MT source")
        token = self.tokens[self.index]
        if expected is not None and token[1] != expected:
            self.fail(f"Expected '{expected}', found '{token[1]}'")
        self.index += 1
        return token

    def name(self) -> str:
        token = self.take()
        if token[0] != "name":
            self.fail("Expected an identifier", token[2])
        return token[1]

    def type_name(self):
        name = self.name()
        if self.peek() == '<':
            self.take('<'); args = [self.type_name()]
            while self.peek() == ',': self.take(','); args.append(self.type_name())
            self.take('>'); name += '<' + ','.join(args) + '>'
        return name

    def class_name(self):
        name = self.name()
        while self.peek()=='.':self.take('.');name+='.'+self.name()
        if self.peek() == '<':
            self.take('<'); args = [self.type_name()]
            while self.peek() == ',': self.take(','); args.append(self.type_name())
            self.take('>'); name += '<' + ','.join(args) + '>'
        return name

    def expression(self, minimum: int = 0) -> dict:
        self.depth += 1
        if self.depth > 80:
            self.fail("Expression nesting exceeds the supported limit")
        try:
            token = self.take()
            value = token[1]
            if token[0] == "number":
                result = {"kind": "number", "value": float(value)}
                if self.peek() in UNITS or self.peek() in UNIT_ALIASES:
                    unit = self.take()[1]
                    unit = UNIT_ALIASES.get(unit, unit)
                    if unit: result["unit"] = unit
            elif token[0] == "string":
                result = {"kind": "string", "value": json.loads(value)}
            elif value in {'true', 'false'}:
                result = {'kind':'boolean', 'value':value == 'true'}
            elif value == 'if':
                condition = self.expression(); self.take('then')
                when_true = self.expression(); self.take('else')
                result = {'kind':'conditional', 'condition':condition, 'then':when_true, 'else':self.expression()}
            elif value == 'not':
                result = {'kind':'unary', 'operator':'not', 'operand':self.expression(3)}
            elif token[0] == "name":
                path = [value]
                while self.peek() == ".":
                    self.take(".")
                    path.append(self.name())
                result = {"kind": "ref", "path": path}
                if self.peek() == "(":
                    self.take("(")
                    arguments = []
                    while self.peek() != ")":
                        arguments.append(self.expression())
                        if self.peek() != ",":
                            break
                        self.take(",")
                    self.take(")")
                    result = {"kind": "call", "name": ".".join(path), "arguments": arguments}
            elif value == "[":
                items = []
                comprehension = None
                while self.peek() != "]":
                    items.append(self.expression())
                    if self.peek() == 'for':
                        if len(items) != 1: self.fail('A comprehension has exactly one body expression')
                        self.take('for')
                        variable = self.name()
                        self.take('in')
                        sequence = self.expression()
                        comprehension = {'kind': 'comprehension', 'body': items[0], 'variable': variable, 'sequence': sequence}
                        break
                    if self.peek() != ",":
                        break
                    self.take(",")
                self.take("]")
                result = comprehension or {"kind": "list", "items": items}
            elif value == '{':
                fields = {}
                while self.peek() != '}':
                    key = self.name()
                    if key in fields:
                        self.fail('Duplicate record field ' + key)
                    self.take(':')
                    fields[key] = self.expression()
                    if self.peek() != ',': break
                    self.take(',')
                self.take('}')
                result = {'kind': 'record', 'fields': fields}
            elif value == "(":
                result = self.expression()
                self.take(")")
            elif value in {"+", "-"}:
                result = {"kind": "unary", "operator": value, "operand": self.expression(30)}
            else:
                self.fail(f"Expected a value, found '{value}'", token[2])
            while self.peek() in {'[', '.'}:
                if self.peek() == '.':
                    self.take('.')
                    result = {'kind': 'field', 'object': result, 'field': self.name()}
                else:
                    self.take("[")
                    index = self.expression()
                    self.take("]")
                    result = {"kind": "index", "object": result, "index": index}
            precedence = {'or':1, 'and':2, '==':5, '!=':5, '<':5, '<=':5, '>':5, '>=':5,
                          "+":10, "-":10, "*":20, "/":20, '%':20}
            while self.peek() in precedence and precedence[self.peek()] >= minimum:
                operator = self.take()[1]
                right = self.expression(precedence[operator] + 1)
                result = {"kind": "binary", "operator": operator, "left": result, "right": right}
            return result
        finally:
            self.depth -= 1

    def properties(self) -> dict:
        self.take("{")
        result = {}
        while self.peek() != "}":
            key = self.name()
            if key in result:
                self.fail(f"Duplicate property '{key}'")
            result[key] = self.expression()
            self.take(";")
        self.take("}")
        return result

    def component_declarations(self):
        self.take('{');rows=[]
        while self.peek()!='}':
            start=self.tokens[self.index][2]
            self.take('module');class_name=self.class_name();name=self.name();end=self.take(';')
            rows.append({'kind':'module','class':class_name,'id':name,'scope':'components',
                'bindings':{},'binding_spans':{},'line':self.source.count('\n',0,start)+1,
                'span':[start,end[2]+1],'source_section':'components'})
        self.take('}');return rows

    def expression_statements(self):
        opened=self.take('{');rows=[];bindings=[]
        while self.peek()!='}':
            if self.peek() in {'let','check'}:
                rows.append({**self.body_statement(),'scope':'expressions','source_section':'expressions'})
            else:
                start=self.tokens[self.index][2];target=reference(self.expression()).split('.')
                self.take('=');begin=self.tokens[self.index][2];value=self.expression()
                token=self.tokens[self.index-1];finish=token[2]+len(token[1]);end=self.take(';')
                bindings.append({'target':target,'expression':value,'expression_span':[begin,finish],'span':[start,end[2]+1]})
        end=self.take('}');return rows,bindings,[opened[2]+1,end[2]]

    def append_body_statement(self,rows):
        row=self.body_statement()
        rows.extend(row['body'] if row['kind']=='componentGroup' else [row])

    def body_statement(self, kind=None):
        """Shared grammar for ordinary module calls, expressions and ordered maps."""
        if kind is not None:
            self.index -= 1
        start = self.tokens[self.index][2]
        line = self.source.count('\n', 0, start) + 1
        def expression_with_span(row, key):
            begin = self.tokens[self.index][2]
            row[key] = self.expression()
            token = self.tokens[self.index-1]
            row[key+'_span'] = [begin, token[2]+len(token[1])]
        kind = self.name()
        if kind == 'components':
            if not getattr(self,'in_algorithm',False):self.fail('Local component groups belong inside algorithm')
            declarations=self.component_declarations()
            if self.peek()!='expressions':
                for child in declarations:child.pop('scope',None)
                token=self.tokens[self.index-1]
                return {'kind':'componentGroup','body':declarations,'line':line,'span':[start,token[2]+1]}
            self.take('expressions');values,bindings,span=self.expression_statements()
            from mt_component_sections import finish_components
            group={'body':declarations+values,'component_bindings':bindings}
            finish_components(group,qualify_references=False)
            for child in group['body']:
                child.pop('scope',None)
                child['declarative_group']=start
                if child['kind']=='module':child['binding_section_span']=span
            from mt_dataflow import ordered_body
            planned=ordered_body({'execution_mode':'Dataflow','mt_body':[{**child,'scope':'algorithm'} for child in group['body']]})
            for child in planned:child.pop('scope',None)
            row={'kind':'componentGroup','body':planned}
        elif kind == 'let':
            type_name = self.type_name()
            name = self.name()
            self.take('=')
            row = {'kind': 'let', 'type': type_name, 'id': name}
            expression_with_span(row, 'expression')
            self.take(';')
        elif kind in {'replaceable', 'redeclare'}:
            if not getattr(self, 'in_algorithm', False):
                self.fail(f'{kind} belongs in an algorithm')
            if kind == 'redeclare' and getattr(self, 'loop_depth', 0):
                self.fail('redeclare belongs in the top-level algorithm')
            if kind == 'replaceable':
                self.take('module')
                class_name = self.class_name()
                name = self.name() if self.peek() != ';' else class_name.split('<', 1)[0].rsplit('.', 1)[-1]
                contract = None
                if self.peek() == 'default':
                    self.take('default')
                    contract, class_name = class_name, self.class_name()
                row = {'kind': 'module', 'id': name, 'class': class_name, 'contract': contract, 'replaceable': True,
                       'bindings': {}, 'binding_spans': {}, 'source_section': 'algorithm'}
            else:
                name = self.name()
                self.take('=')
                class_index = self.index
                row = {'kind': 'redeclare', 'id': name, 'class': self.class_name()}
                token = self.tokens[self.index-1]
                row['class_span'] = [self.tokens[class_index][2], token[2] + len(token[1])]
            self.take(';')
        elif kind in {'module', 'map'}:
            direct = getattr(self,'in_algorithm',False)
            if direct and kind=='map':self.fail('Use a declared MT module or an explicit for each loop in algorithm')
            class_name = self.class_name()
            name = self.name()
            row = {'kind': kind, 'class': class_name, 'id': name}
            if kind == 'map':
                self.take('over'); expression_with_span(row, 'sequence')
                self.take('as'); row['variable'] = self.name()
            if direct:
                self.take(';')
                row.update(bindings={},binding_spans={},source_section='algorithm')
            else:
                self.take('{')
                row['bindings'] = self.argument_assignments()
                row['binding_spans'] = self.last_argument_spans
                self.take('}'); self.take(';')
        elif kind == 'check':
            row = {'kind': 'check'}
            expression_with_span(row, 'expression')
            self.take(';')
        elif kind == 'for':
            self.loop_depth=getattr(self,'loop_depth',0)+1
            if self.loop_depth>16:self.fail('MT loops exceed the nesting limit of 16')
            self.take('each'); variable=self.name(); self.take('in')
            row={'kind':'forEach','variable':variable}
            expression_with_span(row,'sequence'); self.take('{')
            body_start=self.tokens[self.index-1][2]+1
            counts=getattr(self,'loop_counts',{});counts[variable]=counts.get(variable,0)+1;self.loop_counts=counts
            identifier='each_'+variable+('_'+str(counts[variable]) if counts[variable]>1 else '')
            body=[]
            while self.peek()!='}':self.append_body_statement(body)
            row['body_span']=[body_start,self.tokens[self.index][2]]
            self.take('}')
            if self.peek()==';':self.take(';')
            row.update(id=identifier,body=body)
            self.loop_depth-=1
        elif kind == 'if':
            self.loop_depth=getattr(self,'loop_depth',0)+1
            if self.loop_depth>16:self.fail('MT control nesting exceeds the nesting limit of 16')
            self.if_count=getattr(self,'if_count',0)+1
            row={'kind':'if','id':'if_'+str(self.if_count)}
            expression_with_span(row,'condition'); self.take('{')
            then_start=self.tokens[self.index-1][2]+1
            row['then']=[]
            while self.peek()!='}':self.append_body_statement(row['then'])
            row['then_span']=[then_start,self.tokens[self.index][2]]
            self.take('}');row['else']=[]
            if self.peek()=='else':
                self.take('else');self.take('{')
                else_start=self.tokens[self.index-1][2]+1
                while self.peek()!='}':self.append_body_statement(row['else'])
                row['else_span']=[else_start,self.tokens[self.index][2]]
                self.take('}')
            if self.peek()==';':self.take(';')
            self.loop_depth-=1
        elif kind == 'append':
            row={'kind':'append'}
            expression_with_span(row,'expression');self.take('to');expression_with_span(row,'target');self.take(';')
            if row['target']['kind']!='ref':self.fail('Append target must be a local list name')
        elif getattr(self,'in_algorithm',False) and self.peek()=='.':
            self.index-=1;target=reference(self.expression()).split('.')
            self.take('=');row={'kind':'binding','target':target}
            expression_with_span(row,'expression');self.take(';')
        else:
            self.fail('MT bodies support module, let, for each, append, map and check declarations')
        token=self.tokens[self.index-1]
        return {**row, 'line':line, 'span':[start,token[2]+len(token[1])]}

    def argument_assignments(self):
        values, spans = {}, {}
        while self.peek() != '}':
            port = self.name()
            if port in values: self.fail('Duplicate argument ' + port)
            self.take('='); start=self.tokens[self.index][2]; values[port]=self.expression()
            token=self.tokens[self.index-1];spans[port]=[start,token[2]+len(token[1])];self.take(';')
        self.last_argument_spans=spans
        return values

    def computation(self):
        # Read compatibility for earlier drafts; current library source has no wrapper.
        self.take('{')
        rows = []
        while self.peek() != '}': rows.append(self.body_statement())
        self.take('}')
        return rows

    def object_properties(self, identifier: str) -> tuple[dict, dict | None, list[dict]]:
        self.take("{")
        properties, method, bindings = {}, None, []
        while self.peek() != "}":
            key = self.name()
            if key == "method":
                if method is not None:
                    self.fail("A geometry object can have only one producing method")
                class_name = reference(self.expression())
                method_id = "realize_" + identifier.replace(".", "__")
                method = {"id": method_id, "class": class_name, "target": "geometryObjects." + identifier,
                          "anonymous": True}
                self.take("{")
                while self.peek() != "}":
                    port = self.name()
                    if port == "placement":
                        self.fail("placement is no longer supported; pass position through method inputs")
                    self.take("=")
                    bindings.append({"target": method_id + "." + port, "expression": self.expression()})
                    self.take(";")
                self.take("}")
                self.take(";")
            else:
                if key in properties:
                    self.fail(f"Duplicate property '{key}'")
                properties[key] = self.expression()
                self.take(";")
        self.take("}")
        return properties, method, bindings

    def bindings(self) -> list[dict]:
        self.take("{")
        result = []
        seen = set()
        while self.peek() != "}":
            target = reference(self.expression())
            if target in seen:
                self.fail(f"Duplicate binding for '{target}'")
            seen.add(target)
            self.take("=")
            result.append({"target": target, "expression": self.expression()})
            self.take(";")
        self.take("}")
        return result

    def skip_block(self) -> list[tuple[str, str, int]]:
        self.take("{")
        start = self.index
        depth = 1
        while depth:
            token = self.take()
            depth += (token[1] == "{") - (token[1] == "}")
        return self.tokens[start:self.index - 1]

    def module(self, allow_target: bool = False, allow_body: bool = False) -> tuple[dict, list[dict], bool]:
        class_name = self.class_name()
        identifier = self.name()
        result = {"id": identifier, "class": class_name}
        if allow_body and self.peek() == "{":
            method_id = "realize_" + identifier
            result.update(id=method_id, target=identifier, anonymous=True)
            bindings = []
            self.take("{")
            while self.peek() != "}":
                port = self.name()
                if port == "placement":
                    self.fail("placement is no longer supported; pass position through method inputs")
                if port == "label" and self.peek() != "=":
                    if "label" in result:
                        self.fail("A module output can declare only one label")
                    result["label"] = self.expression()
                    self.take(";")
                    continue
                self.take("=")
                bindings.append({"target": method_id + "." + port, "expression": self.expression()})
                self.take(";")
            self.take("}")
            self.take(";")
            return result, bindings, True
        if allow_target and self.peek() == "=":
            self.take("=")
            result["target"] = reference(self.expression())
        self.take(";")
        return result, [], False

    def object_method(self, target: str) -> tuple[dict, list[dict]]:
        if not target.startswith("geometryObjects."):
            self.fail("Object-first realizations must target a geometry object")
        self.take("module")
        class_name = reference(self.expression())
        identifier = "realize_" + target.removeprefix("geometryObjects.").replace(".", "__")
        if self.peek() not in {"{", ";"}:
            identifier = self.name()
        values = []
        if self.peek() == "{":
            self.take("{")
            while self.peek() != "}":
                port = self.name()
                self.take("=")
                values.append({"target": identifier + "." + port, "expression": self.expression()})
                self.take(";")
            self.take("}")
        self.take(";")
        return {"id": identifier, "class": class_name, "target": target, "anonymous": True}, values

    def parse(self) -> dict:
        self.take("MT")
        result = {"name": self.name(), "metadata": {}, "summary": "", "parameters": [],
                  "frames": [], "objects": [], "modules": [], "bindings": [], "relationships": [],
                  "products": [], "components": [], "methods": [], "realizations": [],
                  "functions": [], "physical_relationships": [],
                  "method_bindings": [], "positions": {}, "conventions": {}, "constraints": [], "outputs": [], 'body': [], 'interfaces': []}
        result['type_parameters'] = []
        if self.peek() == '<':
            self.take('<'); result['type_parameters'].append(self.name())
            while self.peek() == ',': self.take(','); result['type_parameters'].append(self.name())
            self.take('>')
            if len(set(result['type_parameters'])) != len(result['type_parameters']): self.fail('Duplicate type parameter')
        if self.peek() == 'extends':
            self.take('extends')
            result['base_class'] = self.class_name()
        self.take("{")
        sections = set()
        while self.peek() != "}":
            section = self.name()
            if section in sections:
                self.fail(f"Duplicate section '{section}'")
            sections.add(section)
            if section == "descriptor":
                result["metadata"] = {key: literal(value) for key, value in self.properties().items()}
            elif section == "configuration":
                if result['metadata'].get('role')=='Declaration':
                    self.skip_block();continue
                self.take("{")
                while self.peek() != "}":
                    self.take("parameter")
                    item = {"type": self.type_name(), "id": self.name()}
                    if self.peek() == "domain":
                        self.take("domain")
                        item["domain"] = self.expression()
                    if self.peek() in {'required','optional'}:
                        mode=self.take()[1]; item.update(required=mode=='required', optional=mode=='optional', default=None)
                    else:
                        self.take("default"); item["default"] = self.expression()
                    self.take(";")
                    result["parameters"].append(item)
                self.take("}")
            elif section == "engineering":
                if result['metadata'].get('role') in {'Declaration','Interface'}:
                    # Non-executable engineering contracts retain their exact source.
                    # They are indexed, never promoted to executable CAD methods.
                    self.skip_block();continue
                self.take("{")
                while self.peek() != "}":
                    kind = self.name()
                    if kind == "relationship":
                        result["physical_relationships"].append({"type": self.name(), "id": self.name(), "properties": self.properties()})
                    elif kind in {"product", "component", "function"}:
                        result[{"product": "products", "component": "components", "function": "functions"}[kind]].append(
                            {"id": self.name(), "properties": self.properties()})
                    else:
                        self.fail("Descriptor engineering supports product, component, function and relationship declarations")
                self.take("}")
            elif section == 'components':
                result['body'].extend(self.component_declarations())
            elif section == 'expressions':
                rows,bindings,_=self.expression_statements();result['body'].extend(rows)
                result.setdefault('component_bindings',[]).extend(bindings)
            elif section == 'algorithm':
                opened=self.take('{');self.in_algorithm=True;rows=[]
                if self.peek()=='operation' and self.index+1<len(self.tokens) and self.tokens[self.index+1][0]=='name':
                    self.take('operation');result['operations']=[self.name()];self.take(';')
                    self.take('arguments');self.take('{');result['arguments']=self.argument_assignments();self.take('}')
                    result['algorithm_operation']=True
                    while self.peek()!='}':self.append_body_statement(rows)
                else:
                    while self.peek()!='}':self.append_body_statement(rows)
                result['algorithm_span']=[opened[2]+1,self.tokens[self.index][2]]
                self.take('}');self.in_algorithm=False
                redeclarations = [row for row in rows if row['kind'] == 'redeclare']
                if redeclarations:
                    result['redeclarations'] = redeclarations
                result['body'].extend({**row,'scope':'algorithm'} for row in rows if row['kind'] != 'redeclare')
            elif section == 'primitive':
                self.take('{');self.take('operation');result['operations']=[self.name()];self.take(';')
                self.take('arguments');self.take('{');result['arguments']=self.argument_assignments();self.take('}');self.take('}')
            elif section == 'declarations':
                result['declarative_objects']=True
                self.take('{')
                while self.peek()!='}':
                    self.take('object');type_name=self.name();identifier=self.name()
                    result['objects'].append({'type':type_name,'id':identifier,'properties':self.properties()})
                self.take('}')
            elif section == 'contract':
                self.take('{')
                while self.peek()!='}':
                    self.take('interface');type_name=self.name();identifier=self.name();self.take('{');fields=[]
                    while self.peek()!='}':
                        if type_name == 'Method':
                            from mt_port_types import port_type
                            direction = self.name()
                            if direction not in {'input', 'output'}:
                                self.fail('Method interfaces declare input and output ports')
                            port = {'direction': direction, 'type': self.type_name(), 'id': self.name()}
                            port_type(port['type'])
                            if any(f['direction'] == direction and f['id'] == port['id'] for f in fields):
                                self.fail('Duplicate method interface port')
                            self.take(';'); fields.append(port); continue
                        self.take('field');field={'type':self.name(),'id':self.name(),'optional':False}
                        if self.peek()=='optional':self.take('optional');field['optional']=True
                        if self.peek()=='placeholder':self.take('placeholder');field['placeholder']=self.expression()
                        elif not field['optional']:self.fail('Required interface fields need a placeholder')
                        self.take(';')
                        if any(f['id']==field['id'] for f in fields):self.fail('Duplicate interface field')
                        fields.append(field)
                    self.take('}');result['interfaces'].append({'type':type_name,'id':identifier,'fields':fields})
                self.take('}')
            elif section == 'collections':
                self.take('{')
                while self.peek() != '}':
                    if self.peek() not in {'module', 'map', 'let', 'check','for','append','if'}:
                        self.fail('Collections supports module, let, for each, append, map and check statements')
                    result['body'].append({**self.body_statement(), 'scope': 'collections'})
                self.take('}')
            elif section in {"geometry", "geometryObjects", "geometryMethods"}:
                unified = section == "geometry"
                object_syntax = section != "geometryMethods"
                method_syntax = section != "geometryObjects"
                self.take("{")
                while self.peek() != "}":
                    kind = self.name()
                    if kind == "placement":
                        self.fail("placement is no longer supported; use one local frame and method inputs")
                    if object_syntax and kind in {"frame", "object"}:
                        type_name = self.name()
                        identifier = reference(self.expression())
                        properties, method, bindings = self.object_properties(identifier) if kind == "object" and unified else (self.properties(), None, [])
                        if kind == "object":
                            if "placement" in properties or "profilePlacement" in properties:
                                self.fail("placement is no longer supported; use one local frame and method inputs")
                        result["objects" if kind == "object" else "frames"].append(
                            {"type": type_name, "id": identifier, "properties": properties,
                             **({"source_kind": kind} if kind != "object" else {})})
                        if method is not None:
                            result["methods"].append(method)
                            result["realizations"].append({"target": method["target"], "method": method["id"]})
                            result["method_bindings"].extend(bindings)
                    elif kind == "module":
                        declaration_line = self.source.count('\n', 0, self.tokens[self.index - 1][2]) + 1
                        module, bindings, produces_object = self.module(allow_target=method_syntax, allow_body=unified)
                        if produces_object:
                            result['body'].append({'kind': 'module', 'id': module['target'], 'class': module['class'],
                                'bindings': {row['target'].split('.', 1)[1]: row['expression'] for row in bindings}, 'line': declaration_line})
                            result["objects"].append({"type": "MethodOutput", "id": module["target"],
                                                      "properties": {}, "source_kind": "method_output"})
                            result["methods"].append(module)
                            result["realizations"].append({"target": module["target"], "method": module["id"]})
                            result["method_bindings"].extend(bindings)
                        elif section == "geometryMethods" or "target" in module:
                            result["methods"].append(module)
                            if "target" in module:
                                result["realizations"].append({"target": module["target"], "method": module["id"]})
                        else:
                            result["modules"].append(module)
                    elif unified and kind == 'compute':
                        result['legacy_compute'] = True
                        result['body'].extend(self.computation())
                    elif unified and kind in {'let', 'map', 'check', 'for', 'append','if'}:
                        result['body'].append(self.body_statement(kind))
                    elif kind == "bindings":
                        result["method_bindings" if section == "geometryMethods" else "bindings"].extend(self.bindings())
                    elif object_syntax and kind == "conventions":
                        result["conventions"] = {key: literal(value) for key, value in self.properties().items()}
                    elif object_syntax and kind == "relationships":
                        self.take("{")
                        while self.peek() != "}":
                            self.take("relation")
                            relation_type, identifier = self.name(), self.name()
                            properties = self.properties()
                            if "placement" in properties:
                                self.fail("placement is no longer supported; use the local frame")
                            result["relationships"].append({"type": relation_type, "id": identifier, "properties": properties})
                        self.take("}")
                    elif object_syntax and kind == 'interface':
                        type_name, identifier = self.name(), self.name()
                        fields = []
                        self.take('{')
                        while self.peek() != '}':
                            self.take('field')
                            field = {'type': self.name(), 'id': self.name(), 'optional': False}
                            if self.peek() == 'optional': self.take('optional'); field['optional'] = True
                            self.take('placeholder')
                            field['placeholder'] = self.expression()
                            self.take(';')
                            if any(row['id'] == field['id'] for row in fields): self.fail('Duplicate interface field')
                            fields.append(field)
                        self.take('}')
                        result['interfaces'].append({'type': type_name, 'id': identifier, 'fields': fields})
                    elif object_syntax and kind == "output":
                        type_name, identifier = self.name(), self.name()
                        self.skip_block()
                        if kind == "output":
                            result["outputs"].append({"type": type_name, "id": identifier})
                    elif object_syntax and kind in {"require", "expose", "placeholder"}:
                        while self.peek() != ";":
                            if self.peek() == "{": self.skip_block()
                            else: self.take()
                        self.take(";")
                    elif method_syntax and kind == "realize":
                        target = reference(self.expression())
                        self.take("using")
                        result["realizations"].append({"target": target, "method": self.name()})
                        self.take(";")
                    elif method_syntax and kind == "operation":
                        result.setdefault("operations", []).append(self.name()); self.take(";")
                    elif method_syntax and kind == 'arguments':
                        self.take('{')
                        result['arguments'] = self.argument_assignments()
                        self.take('}')
                    elif method_syntax and kind == 'connections':
                        self.skip_block()
                    elif method_syntax and self.peek() in {".", "="}:
                        self.index -= 1
                        target = reference(self.expression())
                        self.take("=")
                        if self.peek() == "module":
                            module, bindings = self.object_method(target)
                            result["methods"].append(module)
                            result["realizations"].append({"target": target, "method": module["id"]})
                            result["method_bindings"].extend(bindings)
                        else:
                            result["bindings" if target.startswith("geometryObjects.") else "method_bindings"].append(
                                {"target": target, "expression": self.expression()})
                            self.take(";")
                    else:
                        self.fail(f"Unsupported {section} declaration '{kind}'")
                self.take("}")
            elif section == "constraints":
                self.take("{")
                while self.peek() != "}":
                    kind = self.name()
                    if kind not in {"positive", "zero"}:
                        self.fail("Composite constraints support positive and zero")
                    result["constraints"].append({"kind": kind, "expression": self.expression()})
                    self.take(";")
                self.take("}")
            else:
                while self.peek() != "{": self.take()
                skipped = self.skip_block()
                if section == "naturalLanguage":
                    for index, token in enumerate(skipped[:-1]):
                        if token[1] == "summary" and skipped[index + 1][0] == "string":
                            result["summary"] = json.loads(skipped[index + 1][1])
        self.take("}")
        from mt_visibility import extract_output_visibility
        result['body']=extract_output_visibility(result,result['body'])
        canonical={'components','expressions','algorithm','primitive'} & sections
        if canonical:
            if {'geometry','geometryObjects','geometryMethods','collections'} & sections:
                raise DescriptorError('Use canonical body sections or legacy geometry/collections sections, not both')
            if 'primitive' in sections and len(canonical)!=1:
                raise DescriptorError('A primitive cannot also declare a scripted body')
            if 'algorithm' in sections and canonical & {'expressions','primitive'}:
                raise DescriptorError('Use one algorithm body; do not combine it with top-level expressions or primitive')
            if 'algorithm' not in sections and canonical & {'components','expressions'} and result['metadata'].get('execution') != 'Dataflow':
                raise DescriptorError('Component/expression compositions require execution Dataflow')
            if 'algorithm' in sections:
                if result['metadata'].get('execution') not in {None,'Ordered','Unified'}:
                    raise DescriptorError('An algorithm uses unified binding/procedure rules, not execution Dataflow')
                if result.get('algorithm_operation'):
                    if result['body']:raise DescriptorError('A backend operation cannot also declare an MT component/script body')
                else:
                    from mt_algorithm import finish_algorithm
                    finish_algorithm(result)
            elif canonical & {'components','expressions'}:
                from mt_component_sections import finish_components
                finish_components(result)
        names = [(row.get('scope', 'geometry'), row['id']) for row in result['body'] if 'id' in row]
        if len(names) != len(set(names)):
            raise DescriptorError('Duplicate geometry body symbol')
        if self.peek():
            self.fail("Unexpected content after MT declaration")
        if 'methodSignature' in sections:
            from kg2_methods import _block, _method_signature
            from mt_signature_source import implements_statement, interface_bindings
            from mt_source_document import statements
            implementations = []
            if 'implements' in self.source:
                implementations = [interface_bindings(statement)[0]
                                   for statement in statements(_block(self.source, 'methodSignature'))
                                   if implements_statement(statement)]
            if implementations:
                result['implemented_interfaces'] = implementations
            else:
                result['method_signature'] = _method_signature(self.source)
        if "geometry" in sections and ({"geometryObjects", "geometryMethods"} & sections):
            raise DescriptorError("Use one geometry block or the legacy split blocks, not both")
        if not ({"geometry", "geometryObjects", 'collections', 'components', 'expressions','algorithm','primitive','contract'} & sections) and result['metadata'].get('role')!='Declaration' and not result.get('base_class'):
            raise DescriptorError("MT descriptor requires an executable body section")
        if "geometry" in sections:
            realized = {item["method"] for item in result["realizations"]}
            for module in result["modules"][:]:
                if module["id"] in realized:
                    result["modules"].remove(module)
                    result["methods"].append(module)
            method_ids = {item["id"] for item in result["methods"]}
            object_bindings = []
            for binding in result["bindings"]:
                target = binding["target"]
                candidate = target.removeprefix("geometryObjects.").split(".", 1)[0]
                if not target.startswith("geometryObjects.") and candidate in method_ids:
                    result["method_bindings"].append({**binding, "target": target.removeprefix("geometryObjects.")})
                else:
                    object_bindings.append(binding)
            result["bindings"] = object_bindings
        for binding in [*result["bindings"], *result["method_bindings"]]:
            if binding["target"].split(".")[-1] in {"placement", "profilePlacement"}:
                raise DescriptorError("placement is no longer supported; use method inputs")
        for key in ("parameters", "frames", "objects", "modules", "components", "methods", "relationships", "functions", "physical_relationships", 'interfaces'):
            ids = [item["id"] for item in result[key]]
            if len(ids) != len(set(ids)):
                raise DescriptorError(f"Duplicate identifier in {key}")
        symbols = [item["id"] for key in ("frames", "objects", "modules") for item in result[key]]
        if len(symbols) != len(set(symbols)):
            raise DescriptorError("Frames, objects and descriptor modules must have distinct identifiers")
        return result


def parse_descriptor(source: str) -> dict:
    try:
        return Parser(source).parse()
    except RecursionError as exc:
        raise DescriptorError("MT nesting exceeds the supported limit") from exc


def qualified_name(root: Path, path: Path) -> str:
    parts = path.relative_to(root).with_suffix("").parts
    if len(parts) > 2 and parts[0] == 'User Library' and parts[1] != 'old':
        from mt_identity import project_details
        parts = ('User Library', project_details(root, root / 'User Library' / parts[1])['namespace'], *parts[2:])
    if parts and parts[0] in {"Standard Library", "User Library"}:
        parts = parts[1:]
    return ".".join(re.sub(r"^\d+", "", part) for part in parts)


def load_descriptor(path: Path, root: Path, stack: tuple[Path, ...] = (), *, source_override: str | None = None,
                    allowed_paths: set[str] | None = None, source_overrides=None) -> dict:
    """Resolve native descriptor modules, confined to the existing library."""
    root, path = root.resolve(), path.resolve()
    if not path.is_relative_to(root) or path.suffix != ".mt" or not path.is_file():
        raise DescriptorError("MT descriptor must be a file inside the library")
    if allowed_paths is not None and path.relative_to(root).as_posix() not in allowed_paths:
        raise DescriptorError('MT descriptor is outside the active project')
    if path in stack or len(stack) > 12:
        raise DescriptorError("Cyclic or excessively nested MT descriptor module")
    if source_override is None:
        source_override = (source_overrides or {}).get(path.relative_to(root).as_posix())
    result = parse_descriptor(path.read_text(encoding="utf-8") if source_override is None else source_override)
    result["source_path"] = path.relative_to(root).as_posix()
    if not result["modules"]:
        return result
    library = {}
    for candidate in root.rglob("*.mt"):
        if allowed_paths is not None and candidate.relative_to(root).as_posix() not in allowed_paths:
            continue
        if candidate.resolve().is_relative_to(root):
            library.setdefault(qualified_name(root, candidate), []).append(candidate)
    for module in result["modules"]:
        candidates = library.get(module["class"], [])
        if len(candidates) != 1:
            raise DescriptorError(f"Descriptor module '{module['class']}' is missing or ambiguous")
        child = load_descriptor(candidates[0], root, (*stack, path), allowed_paths=allowed_paths, source_overrides=source_overrides)
        if child["parameters"] or child["methods"] or child["components"]:
            raise DescriptorError("Reusable descriptor modules currently support geometry-only definitions")
        local_frame = next((row["id"] for row in result["frames"] if row.get("source_kind", "frame") == "frame"), None)
        if len(child["frames"]) > 1 or child["frames"] and local_frame is None:
            raise DescriptorError("Imported geometry must use one identity local frame")
        for frame in child["frames"]:
            properties = frame["properties"]
            if (literal(properties.get("parent")) not in (None, "none")
                or literal(properties.get("translation"), [0, 0, 0]) != [0, 0, 0]
                or literal(properties.get("rotation"), [0, 0, 0, 1]) != [0, 0, 0, 1]
                or literal(properties.get("scale"), [1, 1, 1]) != [1, 1, 1]):
                raise DescriptorError("Imported geometry frame must be identity; use method inputs for positioning")
        frame_aliases = {row["id"]: local_frame for row in child["frames"]}
        symbols = {item["id"] for key in ("frames", "objects") for item in child[key]}
        prefix = module["id"] + "."

        def qualify(value):
            if isinstance(value, list):
                return [qualify(item) for item in value]
            if not isinstance(value, dict):
                return value
            value = {key: qualify(item) for key, item in value.items()}
            if value.get("kind") == "ref":
                ref = ".".join(value["path"])
                if ref in frame_aliases:
                    value["path"] = [frame_aliases[ref]]
                    return value
                first = value["path"][0]
                if ref in symbols or first in symbols:
                    value["path"] = [module["id"], *value["path"]]
            return value

        for key in ("objects", "relationships"):
            for item in child[key]:
                copied = qualify(copy.deepcopy(item))
                copied["id"] = prefix + item["id"]
                result[key].append(copied)
        for binding in child["bindings"]:
            result["bindings"].append({"target": prefix + binding["target"], "expression": qualify(binding["expression"])})
    return result
