"""Resolve explicit MT inheritance and statically replaceable algorithm modules."""
from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, replace

from mt_descriptor import DescriptorError, Parser, qualified_name
from mt_source_document import CLASS_HEADER, mask, read_source, sections, statements
from mt_signature_source import implements_statement, interface_bindings


def class_header(source):
    clean = mask(source)
    return CLASS_HEADER.match(clean.replace('\ufeff', ' ', 1) if clean.startswith('\ufeff') else clean)


def uses_class_features(source):
    if not re.search(r'\b(?:extends|replaceable|redeclare|implements)\b', source):
        return False
    clean = mask(source)
    header = CLASS_HEADER.match(clean.lstrip('\ufeff'))
    return bool((header and header['base'])
                or re.search(r'(?:^|[;{}])\s*(?:replaceable\s+module|redeclare\s+|implements\b)', clean))


def algorithm_directives(statement):
    if not re.search(r'\b(?:replaceable\s+module|redeclare\s+)\b', mask(statement)):
        return
    parser = Parser(statement)
    parser.in_algorithm = True
    root = parser.body_statement()
    if parser.peek():
        raise DescriptorError('Unexpected content after MT class directive')
    from mt_collection_components import body_statements
    for row in body_statements([root]):
        if row.get('replaceable') or row['kind'] == 'redeclare':
            yield row


def authored_dependencies(source):
    """Read explicit dependencies even when their target classes cannot resolve."""
    if not uses_class_features(source):
        return set()
    header = class_header(source)
    names = {header['base']} if header and header['base'] else set()
    for block in sections(source):
        if block['name'] == 'methodSignature':
            for statement in statements(block['body']):
                if implements_statement(statement):
                    parser = Parser(statement)
                    parser.take('implements')
                    names.add(parser.class_name())
        if block['name'] != 'algorithm':
            continue
        for statement in statements(block['body']):
            for directive in algorithm_directives(statement):
                names.add(directive['class'])
                if directive.get('contract'):
                    names.add(directive['contract'])
    return names


def selectable_implementation(record):
    return any(method['selectable'] and method['runtime_support']['status'] != 'definition_only'
               for method in record['methods'])


def defaulted_ports(record):
    defaults = {'configuration.' + row['name'] for row in record['parameters'] if row.get('expression') is not None}
    signature = record.get('method_signature') or {}
    return {row['name'] for row in signature.get('value_inputs', []) if row.get('source') in defaults}


def supports_inheritance(header, blocks, *, require_body=False):
    allowed = {'descriptor', 'naturalLanguage', 'methodSignature', 'configuration', 'algorithm', 'annotation'}
    return (header is not None and not header['types'] and blocks.keys() <= allowed
            and not re.match(r'\s*operation\b', mask(blocks.get('algorithm', '')))
            and (not require_body or {'algorithm', 'methodSignature'} <= blocks.keys()))


def replacement_issue(fields, signature, defaulted):
    """The same named-port rules serve the compiler and the indexed picker."""
    inputs = {row['name']: row for row in signature['value_inputs']}
    outputs = {row['name']: row for row in signature['outputs']}
    declared_inputs = set()
    for field in fields:
        name, direction = field['id'], field['direction']
        if direction == 'input':
            declared_inputs.add(name)
        actual = (inputs if direction == 'input' else outputs).get(name, {})
        if actual.get('type') != field['type'] or actual.get('static'):
            return f'must provide {direction} {field["type"]} {name}'
    extra = [name for name, row in inputs.items()
             if name not in declared_inputs and not row['optional'] and name not in defaulted]
    extra.extend(row['name'] for row in signature['geometry_inputs'] if row['minimum'] > 0)
    return 'adds required inputs: ' + ', '.join(extra) if extra else None


@dataclass(frozen=True)
class Statement:
    text: str
    source_path: str
    offset: int
    line: int
    slots: tuple = ()

    def render(self, slots):
        cursor = 0
        for start, end, name in self.slots:
            yield self.text[cursor:start], cursor, start, None
            yield f"module {slots[name]['selected']} {name};", start, end, name
            cursor = end
        yield self.text[cursor:], cursor, len(self.text), None


@dataclass
class ResolvedClass:
    source: str
    blocks: dict
    body: list
    features: dict
    ranges: list

    def locate(self, rows):
        def position(offset, end=False):
            for lower, upper, statement, start, finish, slot in self.ranges:
                if lower <= offset < upper:
                    if slot is None:
                        local = start + offset - lower + int(end)
                    else:
                        local = finish if end else start
                    return statement, local, slot
            return None, None, None

        for row in rows:
            start, end = row['span']
            statement, local, slot = position(start)
            last, finish, _ = position(end - 1, end=True)
            if statement and last is statement:
                row['authored_at'] = {'source_path': statement.source_path,
                                      'line': statement.line + statement.text.count('\n', 0, local),
                                      'span': [statement.offset + local, statement.offset + finish]}
                if slot:
                    row['replaceable_slot'] = slot
            for key in ('body', 'then', 'else'):
                if key in row:
                    self.locate(row[key])

    def validate_slots(self, method):
        from mt_call_cache import nodes

        slots = self.features['slots']
        body = method.get('mt_body', [])
        roots = {row['id']: row['replaceable_slot'] for row in body if 'replaceable_slot' in row}

        def check_output(path, local):
            qualified = path[0] == 'algorithm'
            alias = path[1:] if qualified else path
            slot = (roots if qualified else local).get(alias[0]) if alias else None
            if slot and (len(alias) < 2 or alias[1] not in slots[slot]['outputs']):
                raise DescriptorError(f'{".".join(path)} is outside the replaceable module interface')

        def walk(rows, inherited):
            local = dict(inherited)
            for row in rows:
                if row['kind'] in {'module', 'let'}:
                    local.pop(row['id'], None)
                    if slot := row.get('replaceable_slot'):
                        local[row['id']] = slot
                        expected = set(slots[slot]['inputs'])
                        if set(row['bindings']) != expected:
                            raise DescriptorError(f'{slot}: replaceable module requires explicit bindings for '
                                                  f'{", ".join(sorted(expected))}')
            for row in rows:
                for key in ('expression', 'bindings', 'sequence', 'condition', 'visibility'):
                    for node in nodes(row.get(key)):
                        if node.get('kind') == 'ref':
                            check_output(node['path'], local)
                for key in ('body', 'then', 'else'):
                    if key in row:
                        nested = dict(local)
                        if row.get('variable'):
                            nested.pop(row['variable'], None)
                        walk(row[key], nested)

        walk(body, {})
        for port in method['method_signature']['outputs']:
            if port.get('source'):
                check_output([port['source_namespace'], *port['source'].split('.')], {})


def merge_signature(parent, child, interface_ports=()):
    ports = {}
    for inherited, block in [(True, parent), (False, child)]:
        for statement in statements(block):
            parser = Parser(statement)
            if not parser.peek():
                continue
            start = parser.tokens[0][2]
            direction = parser.name()
            override = direction == 'redeclare'
            if override:
                parser.take('output')
                direction = 'output'
                statement = statement[:start] + statement[start + len('redeclare'):]
            if direction not in {'input', 'value', 'static', 'output'}:
                raise DescriptorError('Inherited method signatures use typed inputs and outputs')
            kind, name = parser.type_name(), parser.name()
            key = ('output' if direction == 'output' else 'input', name)
            previous = ports.get(key)
            if override:
                if inherited or not previous or not previous[2]:
                    raise DescriptorError(f'redeclare output requires an inherited output: {name}')
                if previous[0] != kind:
                    raise DescriptorError(f'redeclare output must preserve the inherited type {previous[0]}: {name}')
            elif previous and not (previous[2] and key in interface_ports and previous[0] == kind):
                raise DescriptorError(f'Duplicate inherited port {name}; use redeclare output for a new source')
            ports[key] = kind, statement, inherited
    return ''.join(statement for _, statement, _ in ports.values())


class ClassResolver:
    """A catalogue snapshot supplies every dependency, including draft overrides."""

    def __init__(self, root, files, overrides=None):
        self.root = root
        self.overrides = overrides or {}
        self.paths = defaultdict(list)
        for path in files:
            if not path.is_symlink() and path.resolve().is_relative_to(root):
                self.paths[qualified_name(root, path)].append(path)
        self.resolved = {}
        self.resolving = []

    def path_for(self, name):
        matches = self.paths.get(name, ())
        if len(matches) != 1:
            raise DescriptorError(f'Unavailable or ambiguous MT class {name}')
        return matches[0]

    def read(self, path):
        relative = path.relative_to(self.root).as_posix()
        return self.overrides[relative] if relative in self.overrides else read_source(path)

    def resolve(self, path, source=None):
        if path in self.resolving:
            chain = ' -> '.join(p.stem for p in [*self.resolving, path])
            raise DescriptorError('Cyclic MT class dependency: ' + chain)
        if path in self.resolved:
            return self.resolved[path]
        if len(self.resolving) >= 64:
            raise DescriptorError('MT class dependency exceeds the nesting limit')
        self.resolving.append(path)
        try:
            result = self._resolve(path, self.read(path) if source is None else source)
            self.resolved[path] = result
            return result
        finally:
            self.resolving.pop()

    def _resolve(self, path, source):
        header = class_header(source)
        if not header or header['name'] != path.stem:
            raise DescriptorError(f'MT declaration must match the class filename: {path.stem}')
        source_blocks = sections(source)
        blocks = {block['name']: block['body'] for block in source_blocks}
        base = header['base']
        if not base and not uses_class_features(source):
            return ResolvedClass(source, blocks, self._statements(path, source, source_blocks), {}, [])
        native = 'primitive' in blocks or bool(re.match(r'\s*operation\s+\w+\s*;', mask(blocks.get('algorithm', ''))))
        if not native or base:
            self._check_algorithm_class(header, blocks)
        implements = []
        interface_ports = set()
        interface_inputs = {}
        signature = []
        for statement in statements(blocks.get('methodSignature', '')):
            if not implements_statement(statement):
                signature.append(statement)
                continue
            interface, bindings = interface_bindings(statement)
            if interface in implements:
                raise DescriptorError(f'Duplicate implementation of {interface}')
            fields = self._method_interface(interface)
            names = {field['id'] for field in fields}
            if len(names) != len(fields):
                raise DescriptorError(f'{interface} requires distinct input and output names in an implements block')
            if names != bindings.keys():
                missing = sorted(names - bindings.keys())
                extra = sorted(bindings.keys() - names)
                details = ([f'missing {", ".join(missing)}'] if missing else [])
                if extra:
                    details.append(f'unknown {", ".join(extra)}')
                raise DescriptorError(f'{interface} bindings: {"; ".join(details)}')
            for field in fields:
                name, kind, direction = field['id'], field['type'], field['direction']
                target = bindings[name]['source']
                if direction == 'input' and target and not re.fullmatch(r'configuration\.\w+', target):
                    raise DescriptorError(f'{interface}.{name}: input source must be a configuration parameter')
                if direction == 'input' and target:
                    interface_inputs[name] = (target, kind)
                if direction == 'output':
                    if native and target:
                        raise DescriptorError(f'{interface}.{name}: native outputs use the operation result directly')
                    if not native and (not target or not target.startswith('algorithm.')):
                        raise DescriptorError(f'{interface}.{name}: output requires an algorithm source')
                interface_ports.add((direction, name))
                source_clause = f' source {target}' if target else ''
                signature.append(f'\n    {direction} {kind} {name}{source_clause};\n')
            implements.append(interface)
        if implements:
            if not native and 'algorithm' not in blocks and not base:
                raise DescriptorError('Implementing a Method interface requires an executable body')
            blocks['methodSignature'] = ''.join(signature)
            if not base and not native:
                blocks['methodSignature'] = merge_signature('', blocks['methodSignature'])
        parent = None
        if base:
            parent_path = self.path_for(base)
            parent = self.resolve(parent_path)
            self._check_algorithm_class(class_header(parent.source), parent.blocks, require_body=True)
            blocks['methodSignature'] = merge_signature(parent.blocks['methodSignature'], blocks.get('methodSignature', ''),
                                                        interface_ports)
            configuration = parent.blocks.get('configuration', '') + '\n' + blocks.get('configuration', '')
            from kg2_methods import _parameter_rows, _without_comments
            names = [row['name'] for row in _parameter_rows(_without_comments(configuration))]
            if len(names) != len(set(names)):
                raise DescriptorError('Duplicate inherited configuration parameter')
            if configuration.strip():
                blocks['configuration'] = configuration
        elif re.search(r'\bredeclare\b', mask(blocks.get('methodSignature', ''))):
            raise DescriptorError('redeclare output requires an inherited output')
        if interface_inputs:
            from kg2_methods import _parameter_rows, _without_comments
            parameters = {row['name']: row['type'] for row in _parameter_rows(_without_comments(blocks.get('configuration', '')))}
            for name, (target, kind) in interface_inputs.items():
                if parameters.get(target.split('.')[1]) != kind:
                    raise DescriptorError(f'{name}: {target} must declare type {kind}')
        if native:
            if not implements:
                self._check_algorithm_class(header, blocks)
            section = next(row for row in source_blocks if row['name'] == 'methodSignature')
            effective = source[:section['open'] + 1] + blocks['methodSignature'] + source[section['end'] - 1:]
            return ResolvedClass(effective, blocks, [], {'base': None, 'slots': {}, 'redeclarations': {},
                                                        'implements': implements}, [])

        slots = {name: dict(slot) for name, slot in parent.features.get('slots', {}).items()} if parent else {}
        body = list(parent.body) if parent else []
        redeclarations = {}
        for statement in self._statements(path, source, source_blocks):
            directives = list(algorithm_directives(statement.text))
            if directives and directives[0]['kind'] == 'redeclare':
                directive = directives[0]
                name = directive['id']
                if name in redeclarations:
                    raise DescriptorError(f'Duplicate redeclare for module {name}')
                redeclarations[name] = directive['class']
                continue
            spans = []
            for directive in directives:
                name = directive['id']
                if name in slots:
                    raise DescriptorError(f'Duplicate replaceable module {name}; use redeclare to select a class')
                contract, inputs, outputs = self._check_replacement(name, directive['contract'], directive['class'])
                slots[name] = {'contract': contract, 'default': directive['class'],
                               'selected': directive['class'], 'inputs': inputs, 'outputs': outputs}
                spans.append((*directive['span'], name))
            body.append(replace(statement, slots=tuple(sorted(spans))))
        for name, selected in redeclarations.items():
            if name not in slots:
                raise DescriptorError(f'redeclare requires a replaceable module: {name}')
            self._check_replacement(name, slots[name]['contract'], selected)
            slots[name]['selected'] = selected

        # Feed the existing typed algorithm compiler an effective class. Keep
        # original statement locations for node navigation and execution traces.
        prefix = f"MT {header['name']} {{\n"
        prefix += ''.join(f'{name} {{{text}}}\n' for name, text in blocks.items() if name != 'algorithm')
        prefix += 'algorithm {\n'
        fragments, ranges, offset = [], [], len(prefix)
        for statement in body:
            for fragment, start, end, slot in statement.render(slots):
                ranges.append((offset, offset + len(fragment), statement, start, end, slot))
                fragments.append(fragment)
                offset += len(fragment)
            fragments.append('\n')
            offset += 1
        algorithm = ''.join(fragments)
        blocks['algorithm'] = algorithm
        return ResolvedClass(prefix + algorithm + '\n}\n}\n', blocks, body,
                             {'base': base, 'slots': slots, 'redeclarations': redeclarations,
                              **({'implements': implements} if implements else {})}, ranges)

    def _statements(self, path, source, blocks):
        algorithm = next((block for block in blocks if block['name'] == 'algorithm'), None)
        if algorithm is None:
            return []
        offset = algorithm['open'] + 1
        relative = path.relative_to(self.root).as_posix()
        result = []
        for text in statements(algorithm['body']):
            if mask(text).strip():
                result.append(Statement(text, relative, offset, source.count('\n', 0, offset) + 1))
            offset += len(text)
        return result

    @staticmethod
    def _check_algorithm_class(header, blocks, *, require_body=False):
        if not supports_inheritance(header, blocks, require_body=require_body):
            raise DescriptorError('Class extension and replacement use concrete MT algorithm classes')

    def _method_interface(self, contract_name):
        from mt_descriptor import parse_descriptor

        contract_path = self.path_for(contract_name)
        contract = parse_descriptor(self.read(contract_path))
        interfaces = contract['interfaces']
        if (contract['metadata'].get('role') != 'Interface' or len(interfaces) != 1
                or interfaces[0]['type'] != 'Method'):
            raise DescriptorError(f'{contract_name} must declare one Method interface')
        fields = interfaces[0]['fields']
        if not any(port['direction'] == 'output' for port in fields):
            raise DescriptorError(f'{contract_name}: a Method interface must declare an output')
        return fields

    def _check_replacement(self, slot, contract_name, implementation_name):
        from kg2_methods import _parse_mt

        path = self.path_for(implementation_name)
        definition = self.resolve(path)
        interfaces = definition.features.get('implements', [])
        if contract_name is None:
            if not interfaces:
                raise DescriptorError(f'{slot}: {implementation_name} must declare implements for a Method interface')
            if len(interfaces) != 1:
                raise DescriptorError(f'{slot}: {implementation_name} implements multiple interfaces. Declare the slot interface explicitly.')
            contract_name = interfaces[0]
        if contract_name not in interfaces:
            raise DescriptorError(f'{slot}: {implementation_name} must declare implements {contract_name}')
        fields = self._method_interface(contract_name)
        record = _parse_mt(path, self.root, source=definition.source)
        signature = record.get('method_signature')
        if not signature or not selectable_implementation(record):
            raise DescriptorError(f'{slot}: {implementation_name} is not an executable MT class')
        if issue := replacement_issue(fields, signature, defaulted_ports(record)):
            raise DescriptorError(f'{slot}: {implementation_name} {issue} (interface {contract_name})')
        return (contract_name, sorted(row['id'] for row in fields if row['direction'] == 'input'),
                [row['id'] for row in fields if row['direction'] == 'output'])
