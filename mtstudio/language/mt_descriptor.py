"""Native MT geometry-object and realization declarations, without CAD execution."""

from __future__ import annotations

import copy
import functools
import json
import re
from bisect import bisect_left
from pathlib import Path
from typing import Any

from mtstudio.language import mt_mate_lines, mt_named_sizes, mt_sketch_names, mt_weld_lines
from mtstudio.language.kg2_methods import _without_comments


TOKEN = re.compile(
    r'(?P<space>\s+)|(?P<string>"(?:\\.|[^"\\])*")|'
    r'(?P<number>(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)|'
    r'(?P<name>[A-Za-z_]\w*)|(?P<symbol>==|!=|<=|>=|[{}\[\]().,:;=+*/%<>-])'
)
from mtstudio.language.mt_words import PREFIXES, own_names, section_id
from mtstudio.language.mt_lexicon import ANGLE_UNITS, LENGTH_UNITS, OLD_SECTIONS, PASSIVE_SECTIONS as _PASSIVE, SECTIONS as _SECTIONS, UNIT_ALIASES, UNITS  # noqa: F401  (re-exported)
from mtstudio.language.path_scope import mt_files


class DescriptorError(ValueError):
    pass


def _instead(character: str) -> str:
    """What stands where MT cannot read on, and what to write for it: with a column only, an agent sent the same line four times (2026-12-23)."""
    if character == "^":
        return ": MT has no ^ for a power: write r * r for r^2 (pow(a, b) takes plain numbers only)"
    if character == '"':
        return ': the text that starts here has no closing "'
    return f": {character!r} has no meaning here"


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
        if source.startswith("﻿"):    # a byte-order mark kept by a reader that did not drop it; a space keeps every offset
            source = " " + source[1:]
        self.source = _without_comments(source,preserve_width=True)
        self._newlines = None
        self.tokens: list[tuple[str, str, int]] = []
        offset = 0
        while offset < len(self.source):
            match = TOKEN.match(self.source, offset)
            if not match:
                self.fail("Unsupported MT token", offset, _instead(self.source[offset]))
            if match.lastgroup != "space":
                self.tokens.append((match.lastgroup, match.group(), offset))
            offset = match.end()
        own = own_names(self.source)      # a module called `steps` in a file from before the rename
        for index, token in enumerate(self.tokens[:-1]):
            if token[0] == "name" and self.tokens[index + 1][1] == ".":
                if token[1] == "geometry":
                    self.tokens[index] = ("name", "geometryObjects", token[2])
                elif token[1] in PREFIXES and token[1] not in own and not (index and self.tokens[index - 1][1] == "."):
                    self.tokens[index] = ("name", PREFIXES[token[1]], token[2])      # `steps.base.solid` has the id algorithm.base.solid (mt_words)
        self.index = 0
        self.depth = 0

    def check_parameter(self, item):
        """A domain written backwards, or a default outside it, is a typing mistake: say so here, with the parameter and the line,
        instead of a vague "outside its allowed range" when the model is evaluated."""
        def number(node):
            sign = 1
            if isinstance(node, dict) and node.get("kind") == "unary":
                sign, node = (-1 if node.get("operator") == "-" else 1), node.get("operand")
            return (sign * node["value"], node.get("unit", "")) if isinstance(node, dict) and node.get("kind") == "number" else None
        if item.get('tolerance'):
            from mtstudio.kernel.tolerances import read as read_tolerance
            at = self.tokens[self.index - 1][2]
            if item['type'] not in ('Length', 'Angle'): self.fail(f"Parameter {item['id']}: only a Length or an Angle has a tolerance, not a {item['type']}", at)
            size, table = number(item['default']) if item.get('default') else None, LENGTH_UNITS if item['type'] == 'Length' else ANGLE_UNITS
            try: read_tolerance(item['tolerance'], size[0] * table[size[1]] if size and size[1] in table else None, item['type'] == 'Angle')
            except ValueError as exc: self.fail(f"Parameter {item['id']}: {exc}", at)
        domain = item.get("domain")
        if not domain or domain.get("kind") != "list" or len(domain.get("items", [])) != 2: return
        low, high, default = number(domain["items"][0]), number(domain["items"][1]), number(item["default"]) if item.get("default") else None
        if not low or not high: return
        name, shown = item["id"], lambda value: f"{value[0]:g}" + (f" {value[1]}" if value[1] else "")
        at = self.tokens[self.index - 1][2]
        table = next((units for units in (LENGTH_UNITS, ANGLE_UNITS) if low[1] in units and high[1] in units), None)
        if low[1] != high[1] and table is None:      # [1 mm, 1 m] is a range (MT review Q11); a length against an angle or a plain number is not
            self.fail(f"Parameter {name}: the domain bounds use different units ({shown(low)} and {shown(high)})", at)
        table = table or {low[1]: 1.0}
        size = lambda value: value[0] * table[value[1]]
        if size(low) > size(high): self.fail(f"Parameter {name}: the domain minimum {shown(low)} is greater than the maximum {shown(high)}", at)
        if default and default[1] in table:
            near = 1e-9 * max(abs(size(low)), abs(size(high)))      # 1000 mm is 1 m, whatever the last digit says
            if not size(low) - near <= size(default) <= size(high) + near:
                self.fail(f"Parameter {name}: the default {shown(default)} is outside its domain [{shown(low)}, {shown(high)}]", at)

    def is_unit(self, word: str) -> bool:
        """Whether `word` after a number is its unit. Models know lengths and angles; the document parser widens this."""
        if word in UNITS or word in UNIT_ALIASES:
            return True
        if getattr(self, 'wide_units', False):
            from mtstudio.harness import units as harness_units
            return word not in {'', 'count'} and harness_units.known(word)
        return False

    def line_at(self, offset: int) -> int:
        if self._newlines is None:
            self._newlines = [match.start() for match in re.finditer('\n', self.source)]
        return bisect_left(self._newlines, offset) + 1

    def fail(self, message: str, offset: int | None = None, more: str = ""):
        if offset is None:
            offset = self.tokens[self.index][2] if self.index < len(self.tokens) else len(self.source)
        line = self.line_at(offset)
        column = offset - self.source.rfind("\n", 0, offset)
        raise DescriptorError(f"Line {line}: {message} (column {column}){more}")

    def stopped_early(self, wanted: str = ''):
        """The text ends in the middle of something: say where it ends and what is still open (it was "list index out of range", 2026-12-13)."""
        opened, closes = [], {'}': '{', ')': '(', ']': '['}
        for at, (_, word, offset) in enumerate(self.tokens):
            if word in closes.values():
                before = [token for token in self.tokens[max(0, at - 1):at] if token[0] == 'name']
                opened.append((word, offset, before[0][1] if before else ''))
            elif word in closes and opened and opened[-1][0] == closes[word]:
                opened.pop()
        last = self.tokens[-1] if self.tokens else ('', '', 0)
        still = ''
        if opened:
            word, offset, name = opened[-1]
            still = f". The {word} of line {self.line_at(offset)}{f' ({name})' if name else ''} is not closed"
        self.fail(f"The MT text stops here, unfinished{f' ({wanted})' if wanted else ''}{still}", last[2])

    def peek(self) -> str:
        return self.tokens[self.index][1] if self.index < len(self.tokens) else ""

    def next_offset(self) -> int:
        """Where the next token starts. A file cut off here is an error with a line, not an IndexError: read `tokens[index]` nowhere else unchecked."""
        if self.index >= len(self.tokens):
            self.stopped_early('expected one more word')
        return self.tokens[self.index][2]

    def take(self, expected: str | None = None) -> tuple[str, str, int]:
        if self.index >= len(self.tokens):
            self.stopped_early(f"expected {repr(expected) if expected else 'one more word'}")
        token = self.tokens[self.index]
        if expected is not None and token[1] != expected:
            before = self.tokens[self.index - 1] if self.index else None
            after = self.tokens[self.index + 1] if self.index + 1 < len(self.tokens) else None
            if before and before[0] == 'number' and token[0] == 'name' and expected in {';', ',', ')', ']', '}'} and (after is None or after[1] in {';', ',', ')', ']', '}', '+', '-', '*', '/'}):   # `1 kg`, `2 pi`: a name where the number's unit would be
                self.fail(f"Unknown unit '{token[1]}' after {before[1]}. The units are m, mm, cm, ft, in, deg and rad", token[2])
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
        if name == 'Text': name = 'String'      # Text is another name for String: one type from here on (MT review C4)
        if self.peek() == '<':
            self.take('<'); args = [self.type_name()]
            while self.peek() == ',': self.take(','); args.append(self.type_name())
            self.take('>'); name += '<' + ','.join(args) + '>'
        return name

    def string_value(self, token) -> str:
        """The text of a string token."""
        try:
            return json.loads(token[1], strict=False)
        except ValueError:
            wrong = next((found[0] for found in re.finditer(r'\\(?:u[0-9A-Fa-f]{4}|.)', token[1], re.S) if not re.fullmatch(r'\\(?:["\\/bfnrt]|u[0-9A-Fa-f]{4})', found[0])), '')
            self.fail((f"{wrong} is not an escape MT knows in a text" if wrong else 'This text cannot be read') + '; write \\\\ for a backslash', token[2])

    def known_type(self, name: str, offset: int) -> None:
        """A misspelled type (`Lenght`) is said where it is written. A name that is only unknown (a type parameter, a type an interface declares) is
        left to the checks that know them."""
        import difflib
        for word in re.findall(r'\w+', name):
            if word in _type_names() or word in getattr(self, 'type_parameters', ()): continue
            near = difflib.get_close_matches(word, sorted(_type_names()), 1, 0.8)
            if near: self.fail(f"Unknown type '{word}'. Did you mean {near[0]}?", offset)

    def descriptor_words(self) -> dict:
        """The descriptor section's `key value;` lines. A misspelled key, role or usage was accepted in silence and the role was lost
        (MT review B1, B2, 2026-12-13). Any other word is kept: the Studio writes its settings here (precision, layout, views ...: studio_document.py),
        and so may you."""
        import difflib
        first = self.index
        values = self.properties()
        tokens = self.tokens[first:self.index]
        spots = {token[1]: (token[2], tokens[at + 1]) for at, token in enumerate(tokens[:-1]) if at and tokens[at - 1][1] in {'{', ';'}}
        for key in values:
            offset, value = spots.get(key, (None, None))
            if key not in ('version', *DESCRIPTOR_CHOICES):
                near = difflib.get_close_matches(key, ['version', *DESCRIPTOR_CHOICES], 1, 0.75)
                said = value[1].strip('"') if value else ''
                if near and (near[0] == 'version' or said in DESCRIPTOR_CHOICES[near[0]]): self.fail(f"Unknown descriptor word '{key}'. Did you mean '{near[0]}'?", offset)
            elif key in DESCRIPTOR_CHOICES and value:
                choices, word = DESCRIPTOR_CHOICES[key], value[1].strip('"')
                near = difflib.get_close_matches(word, choices, 1) or [choice for choice in choices if choice.lower() == word.lower()]
                if word not in choices:
                    self.fail(f"Unknown {key} '{word}'" + (f". Did you mean '{near[0]}'?" if near else '') + f" One of: {', '.join(choices)}", offset)
                if value[0] == 'string': self.fail(f'Write {key} {word}; without quotes', offset)
        return values

    def natural_words(self, tokens) -> None:
        """`sumary "..."` lost the summary in silence (MT review B3)."""
        import difflib
        for at, token in enumerate(tokens[:-1]):
            if token[0] != 'name' or tokens[at + 1][0] != 'string' and tokens[at + 1][1] != '{' or at and tokens[at - 1][1] not in {';', '}', '{'} and tokens[at - 1][0] != 'string': continue
            near = token[1] not in NATURAL_WORDS and difflib.get_close_matches(token[1], NATURAL_WORDS, 1, 0.75)
            if near: self.fail(f"Unknown word '{token[1]}' in about. Did you mean '{near[0]}'?", token[2])
            if token[1] in NATURAL_WORDS and tokens[at + 1][0] == 'string' and (at + 2 >= len(tokens) or tokens[at + 2][1] != ';'):
                self.fail(f'{token[1]} in about must end with ";" ({token[1]} "...";)', token[2])

    def imports(self):
        """`use Geometry.Hardware.*;` / `use Geometry.Hardware.HoleWizard;` lines before `MT`: a short class name in a module statement means the imported one."""
        self.uses = {'exact': {}, 'wildcard': []}
        while self.peek() == 'use':
            self.take('use')
            begin = self.next_offset()
            path = self.name()
            while self.peek() == '.':
                self.take('.')
                if self.peek() == '*':
                    self.take('*')
                    path += '.*'
                    break
                path += '.' + self.name()
            self.take(';')
            self.check_use(path, begin)
            if path.endswith('.*'):
                self.uses['wildcard'].append(path[:-2])
            else:
                self.uses['exact'][path.rsplit('.', 1)[-1]] = path

    def check_use(self, path, offset):
        """A `use` line that brings in nothing was accepted, and the short names then failed one by one (MT review B4)."""
        folders = _standard_folders()
        if path.endswith('.*'):
            folder = path[:-2]
            if folder in folders and any(name.rsplit('.', 1)[0] == folder for name in _standard_classes()): return
            inside = sorted(name for name in folders if name.startswith(folder + '.'))[:3]
            if inside: self.fail(f"use {path}; brings in no class: name the folder the classes are in, such as use {inside[0]}.*;", offset)
            import difflib
            near = difflib.get_close_matches(folder, sorted(folders), 1, 0.8)
            self.fail(f"use {path}; there is no Standard Library folder {folder}" + (f". Did you mean use {near[0]}.*;?" if near else
                      "; a class of your own is brought in by its full name: use Project.ClassName;"), offset)
        if path in folders and path not in _standard_classes():
            self.fail(f"{path} is a folder, not a class: write use {path}.*; for its classes, or name one class", offset)

    def qualify_class(self, name):
        uses = getattr(self, 'uses', None)
        if not uses or '.' in name:
            return name
        if name in uses['exact']:
            return uses['exact'][name]
        for prefix in uses['wildcard']:
            if f'{prefix}.{name}' in _standard_classes():
                return f'{prefix}.{name}'
        return name

    def class_name(self):
        name = self.name()
        if self.peek() != '.':
            name = self.qualify_class(name)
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
                if self.is_unit(self.peek()):
                    unit = self.take()[1]
                    unit = UNIT_ALIASES.get(unit, unit)
                    if unit: result["unit"] = unit
            elif token[0] == "string":
                result = {"kind": "string", "value": self.string_value(token)}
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
                    items.append(mt_named_sizes.read_entry(self, items) or self.expression())      # width = 80 mm: a named size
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
                if not comprehension and items and self.is_unit(self.peek()):   # [30, 1, 2] mm: the unit of every plain number in it
                    unit = UNIT_ALIASES.get(self.peek(), self.peek()); self.take()
                    for item in items:
                        target = item['operand'] if item.get('kind') == 'unary' else item
                        if target.get('kind') != 'number' or target.get('unit'):
                            self.fail('A unit after a list applies to plain numbers only: write [1, 2, 3] mm')
                        if unit: target['unit'] = unit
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

    def append_body_statement(self,rows):
        row=self.body_statement()
        rows.extend(row['body'] if row['kind']=='componentGroup' else [row])

    def body_statement(self, kind=None):
        """Shared grammar for ordinary module calls, expressions and ordered maps."""
        if kind is not None:
            self.index -= 1
        start = self.next_offset()
        line = self.line_at(start)
        def expression_with_span(row, key):
            begin = self.next_offset()
            row[key] = self.expression()
            token = self.tokens[self.index-1]
            row[key+'_span'] = [begin, token[2]+len(token[1])]
        kind = self.name()
        if kind in mt_mate_lines.WORDS and mt_mate_lines.starts(self, kind):      # hinge door.pin in frame.barrel;
            return mt_mate_lines.read(self, kind, start, line)
        if mt_weld_lines.starts(self, kind):      # weld tube to plate size 4 mm;
            return mt_weld_lines.read(self, start, line)
        if kind == 'components':
            self.fail(REMOVED_SECTIONS['components'])
        elif kind == 'let':
            type_at = self.next_offset()
            type_name = self.type_name()
            self.known_type(type_name, type_at)
            name = self.name()
            self.take('=')
            row = {'kind': 'let', 'type': type_name, 'id': name}
            expression_with_span(row, 'expression')
            self.take(';')
        elif kind in {'module', 'map'}:
            direct = getattr(self,'in_algorithm',False)
            if direct and kind=='map':self.fail('Use a declared MT module or an explicit for each loop in steps')
            class_name = self.class_name()
            name = self.name()
            row = {'kind': kind, 'class': class_name, 'id': name}
            if kind == 'map':
                self.take('over'); expression_with_span(row, 'sequence')
                self.take('as'); row['variable'] = self.name()
            if direct:
                inline=self.inline_bindings(name) if self.peek()=='(' else []
                self.take(';')
                row.update(bindings={},binding_spans={},source_section='algorithm')
                if inline:   # module C a(p: v, q: w); is the module and one binding per input
                    token=self.tokens[self.index-1]
                    return {'kind':'componentGroup','body':[{**row,'line':line,'span':[start,token[2]+len(token[1])]},*inline]}
            else:
                self.take('{')
                row['bindings'] = self.argument_assignments()
                row['binding_spans'] = self.last_argument_spans
                self.take('}'); self.take(';')
        elif kind == 'check':
            row = {'kind': 'check'}
            expression_with_span(row, 'expression')
            row['text'] = ' '.join(self.source[slice(*row['expression_span'])].split())      # what a failed check says (MT review E5)
            if self.peek()==',':      # check inputs.w > 5 mm, "the plate is too narrow for the hole"; (MT review Q10)
                self.take(',');token=self.take()
                if token[0]!='string':self.fail('A check may end with a message in quotes: check inputs.w > 5 mm, "what is wrong";',token[2])
                row['message']=self.string_value(token)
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
            row['body_span']=[body_start,self.next_offset()]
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
            row['then_span']=[then_start,self.next_offset()]
            self.take('}');row['else']=[]
            if self.peek()=='else':
                self.take('else')
                if self.peek()=='if':      # else if ... is an if inside the else, without its braces (MT review Q10)
                    else_start=self.next_offset()
                    self.append_body_statement(row['else'])
                    row['else_span']=[else_start,self.tokens[self.index-1][2]+1]
                else:
                    self.take('{')
                    else_start=self.tokens[self.index-1][2]+1
                    while self.peek()!='}':self.append_body_statement(row['else'])
                    row['else_span']=[else_start,self.next_offset()]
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
        elif getattr(self,'in_algorithm',False) and self.peek()=='=':
            # `solid = cut.solid;`: a bare name is not a statement. Say what to write instead (cell C, docs/harness/27: qwen
            # built this four times over with only the generic message)
            self.fail(f"'{kind} = ...' is not an MT statement: to make a module's result an output of the part, declare it in "
                      f"outputs (output Solid {kind} source steps.<module>.solid;); for a local value write let <Type> {kind} = ...;")
        else:
            self.fail('MT bodies support module, let, for each, append, map and check declarations')
        token=self.tokens[self.index-1]
        return {**row, 'line':line, 'span':[start,token[2]+len(token[1])]}

    def inline_bindings(self, name):
        """`(port: value, ...)` after a module's name: a binding row for each, the same rows `name.port = value;` makes. A row's
        span takes the comma after it, so removing a binding leaves the call well formed."""
        self.take('(')
        rows = []
        while self.peek() != ')':
            start = self.next_offset()
            port = self.name()
            self.take(':')
            begin = self.next_offset()
            value = self.expression()
            token = self.tokens[self.index - 1]
            finish = end = token[2] + len(token[1])
            if self.peek() == ',':
                end = self.take(',')[2] + 1
                while end < len(self.source) and self.source[end] in ' 	':
                    end += 1
            elif self.peek() != ')':
                self.fail(f"Expected ',' or ')' after the binding of {port}")
            rows.append({'kind': 'binding', 'target': [name, port], 'expression': value, 'expression_span': [begin, finish],
                         'span': [start, end], 'line': self.line_at(start), 'inline': True})
        self.take(')')
        return rows

    def argument_assignments(self):
        values, spans = {}, {}
        while self.peek() != '}':
            port = self.name()
            if port in values: self.fail('Duplicate argument ' + port)
            self.take('='); start=self.next_offset(); values[port]=self.expression()
            token=self.tokens[self.index-1];spans[port]=[start,token[2]+len(token[1])];self.take(';')
        self.last_argument_spans=spans
        return values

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

    def configuration_parameters(self, declaration: bool = False) -> list[dict]:
        """`parameter` lines. A Declaration (an engineering contract, never built) also writes `derived Type name domain [...];`,
        `relations { name = expression; }` and `constraints { expression; }`, and may use any engineering unit (kg, N, ...)."""
        items = []
        self.take("{")
        wide, self.wide_units = getattr(self, 'wide_units', False), declaration
        try:
            while self.peek() != "}":
                if declaration and self.peek() == "derived":
                    self.take("derived"); self.type_name(); self.name()
                    if self.peek() == "domain": self.take("domain"); self.expression()
                    self.take(";"); continue
                if declaration and self.peek() in {"relations", "constraints"}:
                    relations = self.take()[1] == "relations"
                    self.take("{")
                    while self.peek() != "}":
                        if relations: self.name(); self.take("=")
                        self.expression(); self.take(";")
                    self.take("}"); continue
                items.append(self.configuration_parameter())
        finally:
            self.wide_units = wide
        self.take("}")
        return items

    def configuration_parameter(self) -> dict:
        self.take("parameter")
        type_at = self.next_offset()
        item = {"type": self.type_name(), "id": self.name()}
        if not self.wide_units: self.known_type(item['type'], type_at)
        if self.peek() == "domain":
            self.take("domain")
            item["domain"] = self.expression()
        tolerance = self.tolerance()
        if tolerance: item['tolerance'] = tolerance
        if self.peek() in {'required','optional'}:
            mode=self.take()[1]; item.update(required=mode=='required', optional=mode=='optional', default=None)
            if mode=='required' and self.peek()=='unless':   # `required unless solids`: either this input or the other one must be bound
                self.take('unless'); item['unless']=self.name()
        else:
            self.take("default"); item["default"] = self.expression()
        self.take(";")
        self.check_parameter(item)
        return item

    def tolerance(self) -> str:
        """`tolerance "H7"` between the domain and the default of a parameter (kernel/tolerances.py reads the text); '' when there is none."""
        if self.peek() != 'tolerance': return ''
        self.take('tolerance')
        node = self.expression()
        if node.get('kind') != 'string': self.fail('A tolerance is written in quotes, such as tolerance "H7" or tolerance "+/-0.1"')
        return node['value'].strip()

    def declaration_contract(self) -> None:
        """The engineering block of a Declaration or Interface: `module Class name;` and
        `expose|require interface member.contract as port cardinality [min, max];`. Checked, not built."""
        self.take("{")
        while self.peek() != "}":
            word = self.peek()
            if word == "module":
                self.take("module"); self.class_name(); self.name(); self.take(";")
            elif word in {"expose", "require"}:
                self.take(); self.take("interface"); self.name(); self.take("."); self.name()
                self.take("as"); self.name(); self.take("cardinality"); self.take("[")
                self.take(); self.take(","); self.take(); self.take("]"); self.take(";")
            else:
                self.fail(f"A declaration's engineering block holds module, expose interface and require interface lines, not '{word}'")
        self.take("}")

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
        self.imports()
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
            self.type_parameters = result['type_parameters']
            if len(set(result['type_parameters'])) != len(result['type_parameters']): self.fail('Duplicate type parameter')
        if self.peek() == 'extends':   # `MT Name extends Package.Base {`: for Declarations and Interfaces (mt_declarations checks it)
            extends_line = self.line_at(self.take('extends')[2]); result['extends'] = self.class_name()
        self.take("{")
        sections = set()
        while self.peek() != "}":
            written = self.name()
            section = section_id(written)
            if section in sections:
                self.fail(f"Duplicate section '{written}'")
            if section in REMOVED_SECTIONS:
                self.fail(REMOVED_SECTIONS[section], self.tokens[self.index - 1][2])
            sections.add(section)
            if section == "descriptor":
                result["metadata"] = {key: literal(value) for key, value in self.descriptor_words().items()}
            elif section == "configuration":
                declaration = result['metadata'].get('role') == 'Declaration'
                parameters = self.configuration_parameters(declaration=declaration)
                if not declaration:   # a declaration's parameters are read (so mistakes are found) but not built
                    result["parameters"].extend(parameters)
            elif section == "engineering":
                if result['metadata'].get('role') in {'Declaration','Interface'}:
                    # Non-executable engineering contracts retain their exact source and are indexed, never promoted to
                    # executable CAD methods; they are still read, so a typing mistake is reported instead of skipped.
                    self.declaration_contract();continue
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
            elif section == 'algorithm':
                taken = own_names(self.source) if written == 'steps' else ()
                if taken:
                    name = sorted(taken)[0]
                    self.fail(f"A step cannot be called {name}: it is a word of the language ({name}.x). Give it another name, like {name}1", self.source.find(name, self.next_offset()))
                opened=self.take('{');self.in_algorithm=True;rows=[]
                if self.peek()=='operation' and self.index+1<len(self.tokens) and self.tokens[self.index+1][0]=='name':
                    self.take('operation');result['operations']=[self.name()];self.take(';')
                    if self.peek()=='arguments':
                        self.take('arguments');self.take('{');result['arguments']=self.argument_assignments();self.take('}')
                    else:
                        result['implicit_arguments']=True   # every input goes to the operation port of the same name (filled in below)
                    result['algorithm_operation']=True
                else:
                    while self.peek()!='}':self.append_body_statement(rows)
                result['algorithm_span']=[opened[2]+1,self.next_offset()]
                self.take('}');self.in_algorithm=False
                result['body'].extend({**row,'scope':'algorithm'} for row in rows)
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
                        self.take('field');field={'type':self.name(),'id':self.name(),'optional':False}
                        if self.peek()=='optional':self.take('optional');field['optional']=True
                        if self.peek()=='placeholder':self.take('placeholder');field['placeholder']=self.expression()
                        elif not field['optional']:self.fail('Required interface fields need a placeholder')
                        self.take(';')
                        if any(f['id']==field['id'] for f in fields):self.fail('Duplicate interface field')
                        fields.append(field)
                    self.take('}');result['interfaces'].append({'type':type_name,'id':identifier,'fields':fields})
                self.take('}')
            elif section == "geometry":
                unified = object_syntax = method_syntax = True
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
                        declaration_line = self.line_at(self.tokens[self.index - 1][2])
                        module, bindings, produces_object = self.module(allow_target=method_syntax, allow_body=unified)
                        if produces_object:
                            result['body'].append({'kind': 'module', 'id': module['target'], 'class': module['class'],
                                'bindings': {row['target'].split('.', 1)[1]: row['expression'] for row in bindings}, 'line': declaration_line})
                            result["objects"].append({"type": "MethodOutput", "id": module["target"],
                                                      "properties": {}, "source_kind": "method_output"})
                            result["methods"].append(module)
                            result["realizations"].append({"target": module["target"], "method": module["id"]})
                            result["method_bindings"].extend(bindings)
                        elif "target" in module:
                            result["methods"].append(module)
                            if "target" in module:
                                result["realizations"].append({"target": module["target"], "method": module["id"]})
                        else:
                            result["modules"].append(module)
                    elif kind == 'compute':
                        self.fail("compute { ... } is no longer read: write its statements directly in the block")
                    elif unified and kind in {'let', 'map', 'check', 'for', 'append','if'}:
                        result['body'].append(self.body_statement(kind))
                    elif kind == "bindings":
                        result["bindings"].extend(self.bindings())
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
                if written not in PASSIVE_SECTIONS and written not in OLD_SECTIONS:   # a misspelled section used to be skipped as if it were not there
                    import difflib
                    near = difflib.get_close_matches(section, sorted(SECTIONS), 1) or [OLD_SECTIONS[old] for old in difflib.get_close_matches(section, OLD_SECTIONS, 1)]
                    self.fail(f"Unknown section '{section}'" + (f". Did you mean '{near[0]}'?" if near else '') + f" Sections: {', '.join(sorted(SECTIONS))}", self.tokens[self.index - 1][2])
                while self.peek() != "{": self.take()
                skipped = self.skip_block()
                if section == "naturalLanguage":
                    self.natural_words(skipped)
                    for index, token in enumerate(skipped[:-1]):
                        if token[1] == "summary" and skipped[index + 1][0] == "string":
                            result["summary"] = self.string_value(skipped[index + 1])
        self.take("}")
        if 'algorithm' in sections:
            if 'geometry' in sections:
                raise DescriptorError('Use one steps block or the older geometry block, not both')
            if result['metadata'].get('execution') not in {None,'Ordered','Unified'}:
                raise DescriptorError('A steps block uses unified binding/procedure rules, not execution Dataflow')
            if result.get('algorithm_operation'):
                if result['body']:raise DescriptorError('A backend operation cannot also declare an MT component/script body')
                if result.get('implicit_arguments'):
                    # `operation x;` with no arguments block: the inputs pass to the operation under their own names, which is what
                    # 291 of the library's 314 primitives wrote out by hand. An argument that differs is still written in arguments { }.
                    result['arguments']={row['id']:{'kind':'ref','path':['inputs',row['id']]} for row in result['parameters']}
            else:
                from mtstudio.language.mt_algorithm import finish_algorithm
                mt_mate_lines.settle(result, self.source, self.fail)
                mt_weld_lines.settle(result, self.source, self.fail)
                mt_sketch_names.settle(result)
                mt_named_sizes.settle(result, self.fail)
                finish_algorithm(result)
        names = [(row.get('scope', 'geometry'), row['id']) for row in result['body'] if 'id' in row]
        if len(names) != len(set(names)):
            raise DescriptorError('Duplicate geometry body symbol ' + _first_repeat([name for _, name in names]))
        if self.peek():
            self.fail("Unexpected content after MT declaration")
        if result.get('extends') and result['metadata'].get('role') not in {'Declaration', 'Interface'}:      # as mt_declarations says over the library (MT review B7)
            raise DescriptorError(f"Line {extends_line}: extends is for Declarations and Interfaces for now; a class that is built cannot extend {result['extends']}")
        if 'methodSignature' in sections:
            from mtstudio.language.kg2_methods import _method_signature
            result['method_signature'] = _method_signature(self.source)
        if not ({"geometry", 'algorithm', 'contract'} & sections) and result['metadata'].get('role')!='Declaration':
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
                raise DescriptorError(f"Duplicate identifier in {key}: {_first_repeat(ids)}")
        symbols = [item["id"] for key in ("frames", "objects", "modules") for item in result[key]]
        if len(symbols) != len(set(symbols)):
            raise DescriptorError("Frames, objects and descriptor modules must have distinct identifiers: " + _first_repeat(symbols))
        return result


# The words of a descriptor section the library and the Studio use, and the closed choices among their values.
DESCRIPTOR_CHOICES = {'role': ['Part', 'Assembly', 'Document', 'Declaration', 'Interface', 'ParameterInput'], 'usage': ['Template', 'Instance']}
NATURAL_WORDS = ['summary', 'useWhen', 'aliases', 'concepts']


@functools.lru_cache(maxsize=1)
def _type_names() -> frozenset:
    from mtstudio.language.mt_compute import SCHEMAS
    from mtstudio.language.mt_port_types import ELEMENTS, TYPE_OF
    return frozenset(ELEMENTS) | set(SCHEMAS) | set(TYPE_OF.values()) | {'List', 'Method', 'Tuple', 'Record', 'Type', 'Bindings', 'SplineType', 'ProjectionDirection'}


# Sections this parser reads itself, and the ones that carry text for people and tools (their content is not parsed here).
PASSIVE_SECTIONS = set(_PASSIVE)      # as written now; an older word is known by OLD_SECTIONS
SECTIONS = set(_SECTIONS) | {'geometry'}   # geometry: the older object form, still written by the recipe rewrites
# Sections MT no longer reads (no library file uses them): the message says what to write instead.
REMOVED_SECTIONS = {
    'collections': "The collections section is no longer read: write its statements in steps { ... } (map becomes a for each loop)",
    'components': "components { ... } is no longer read: declare each module in steps { module Class name; }",
    'expressions': "The expressions section is no longer read: write its let, check and binding statements in steps { ... }",
    'primitive': "The primitive section is no longer read: write steps { operation name; arguments { ... } }",
    'compute': "compute { ... } is no longer read: write its statements in steps { ... }",
    # the read-time rewrite of all of these (mt_upgrade) was retired on 2026-12-22: no file used them any more
    'geometryObjects': "geometryObjects { ... } is no longer read: write its statements in steps { ... }",
    'geometryMethods': "geometryMethods { ... } is no longer read: write its statements in steps { ... }",
}
GEOMETRY_RETIRED = 'The geometry section is no longer read in a file (retired 2026-12-22): write its statements in steps { ... }'


def refuse_file_geometry(source: str) -> None:
    """A file's text may not have a geometry section: the object form is now only the compiler's own (the text mt_model_source writes
    for a recipe, and the wrappers the workspace builds), never a file's."""
    if 'geometry' not in source:
        return
    from mtstudio.language.mt_source_document import sections
    try:
        rows = sections(source)
    except ValueError:      # an unbalanced file: the parser reports it where it is read
        return
    row = next((row for row in rows if row['name'] == 'geometry'), None)
    if row:
        raise DescriptorError(f"Line {source[:row['start']].count(chr(10)) + 1}: {GEOMETRY_RETIRED}")


@functools.lru_cache(maxsize=1)
def _standard_classes() -> frozenset:
    """Qualified names of the Standard Library, for `use Namespace.*;`. (A class of your own is brought in with an exact `use`.)"""
    root = Path(__file__).resolve().parents[2] / 'model_library'
    return frozenset(qualified_name(root, path) for path in mt_files((root / 'Standard Library')))


@functools.lru_cache(maxsize=1)
def _standard_folders() -> frozenset:
    return frozenset('.'.join(parts[:end]) for parts in (name.split('.') for name in _standard_classes()) for end in range(1, len(parts)))


def _first_repeat(names) -> str:
    seen = set()
    for name in names:
        if name in seen:
            return str(name)
        seen.add(name)
    return ''


_NAMED_AT_END = re.compile(r"([A-Za-z_]\w*)(?:\.[A-Za-z_]\w*)*\s*$")
_MASKED = re.compile(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"', re.S)


def located(source: str, message: str) -> str:
    """A check that runs after parsing (duplicates, sections that cannot be combined) knows a name, not a position. Give its
    message the line where that name is declared: the second declaration for a duplicate, else the first."""
    if message.startswith("Line "):
        return message
    found = _NAMED_AT_END.search(message.rstrip('.'))
    if not found:
        return message
    name = found[1]
    masked = _MASKED.sub(lambda m: re.sub(r'[^\n]', ' ', m[0]), source)
    spots = [m.start() for m in re.finditer(r'(?<![\w.])' + re.escape(name) + r'\b(?!\s*\.)', masked)]
    # a declaration: the name follows a word or `>` (`let Real a`, `parameter Length w`, `module X.Y a`), not an operator
    declared = [at for at in spots if re.search(r'[\w>]\s+$', masked[max(0, at - 80):at])]
    picks = declared or spots
    if not picks:
        return message
    at = picks[1] if message.lower().startswith('duplicate') and len(picks) > 1 else picks[0]
    return f"Line {source.count(chr(10), 0, at) + 1}: {message}"


from mtstudio.language.parse_memo import TextMemo as _TextMemo
_PARSED = _TextMemo()


def parse_descriptor(source: str) -> dict:
    """The parsed text. The same text is parsed once (mtstudio.language.parse_memo): every caller gets a copy of its own."""
    if type(source) is not str:
        return _parse_descriptor(source)
    return _PARSED.get(source, lambda: _parse_descriptor(source))


def read_to_the_end(parser, read):
    """`read()`, with a text that stops halfway said as that: some steps look one word ahead, and there is none."""
    try:
        return read()
    except IndexError:
        if parser.index < len(parser.tokens) - 1:   # not at the end: a fault of ours, not of the text
            raise
        parser.stopped_early()


def _parse_descriptor(source: str) -> dict:
    try:
        parser = Parser(source)
        return read_to_the_end(parser, parser.parse)
    except RecursionError as exc:
        raise DescriptorError("MT nesting exceeds the supported limit") from exc
    except DescriptorError as exc:
        text = located(source, str(exc))
        if text == str(exc):
            raise
        raise DescriptorError(text) from exc


# The Standard Library orders its folders with a two-digit prefix (01Interfaces, 04Curves, 10Surfaces): exactly two digits and a letter.
# A name made by a person or an importer (6658K721, 3D, 2024Report) is not an ordering prefix and keeps its digits.
ORDER_PREFIX = re.compile(r"^[0-9]{2}(?=[A-Za-z])")


def strip_order_prefix(part: str) -> str:
    """A library folder or file name without its ordering prefix: 04Curves -> Curves; 6658K721, 3D and 123 are unchanged."""
    return ORDER_PREFIX.sub("", part)


def class_parts(parts) -> list[str]:
    """The dotted pieces of a class name from a path's parts (suffix already removed): the library's own folder name is dropped and the
    ordering prefix is stripped from every part, but only under the Standard Library (the User Library never orders by prefix, so a
    project called 10Hole stays 10Hole)."""
    parts = list(parts)
    ordered = True
    if parts and parts[0] in {"Standard Library", "User Library"}:
        ordered = parts[0] == "Standard Library"
        parts = parts[1:]
    return [strip_order_prefix(part) if ordered else part for part in parts]


def qualified_name(root: Path, path: Path) -> str:
    return _qualified_name(str(root), str(path))


@functools.lru_cache(maxsize=200_000)
def _qualified_name(root: str, path: str) -> str:
    # pure path arithmetic, no file access: a library compile asked it ~100k times for the same few hundred files, and pathlib's
    # relative_to made that 19 s of a 28 s chat turn (2026-12-07)
    return ".".join(class_parts(Path(path).relative_to(root).with_suffix("").parts))


def load_descriptor(path: Path, root: Path, stack: tuple[Path, ...] = (), *, source_override: str | None = None,
                    allowed_paths: set[str] | None = None) -> dict:
    """Resolve native descriptor modules, confined to the existing library."""
    root, path = root.resolve(), path.resolve()
    if not path.is_relative_to(root) or path.suffix != ".mt" or not path.is_file():
        raise DescriptorError("MT descriptor must be a file inside the library")
    if allowed_paths is not None and path.relative_to(root).as_posix() not in allowed_paths:
        raise DescriptorError('MT descriptor is outside the active project')
    if path in stack or len(stack) > 12:
        raise DescriptorError("Cyclic or excessively nested MT descriptor module")
    text = path.read_text(encoding="utf-8-sig") if source_override is None else source_override
    refuse_file_geometry(text)
    result = parse_descriptor(text)
    result["source_path"] = path.relative_to(root).as_posix()
    if not result["modules"]:
        return result
    library = {}
    for candidate in mt_files(root):
        if allowed_paths is not None and candidate.relative_to(root).as_posix() not in allowed_paths:
            continue
        if candidate.resolve().is_relative_to(root):
            library.setdefault(qualified_name(root, candidate), []).append(candidate)
    for module in result["modules"]:
        candidates = library.get(module["class"], [])
        if len(candidates) != 1:
            raise DescriptorError(f"Descriptor module '{module['class']}' is missing or ambiguous")
        child = load_descriptor(candidates[0], root, (*stack, path), allowed_paths=allowed_paths)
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
