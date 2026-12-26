"""Compile a passive catalog of geometric methods from MT files."""

from __future__ import annotations

import hashlib
import pickle
import json
import re
import threading
from copy import deepcopy
from functools import lru_cache
from pathlib import Path
from typing import Any

from mtstudio.documents.role import is_document_file, is_document_stat
from mtstudio.language.mt_source_document import at
from mtstudio.language.mt_words import VALUES, every_parameter_is_an_input, section_pattern, word as word_of

OUTPUT_TYPE_COMPATIBILITY = {
    "Geometry": ["GeometricAssembly"],
    "GeometryCollection": ["GeometricAssembly"],
    "SolidCollection": ["GeometricAssembly", "GeometricRegion"],
    "Solid": ["GeometricRegion"],
    "Surface": ["Surface"],
    "ClosedProfile": ["CrossSection", "Profile"],
    "Profile": ["CrossSection", "Profile"],
    "SplineCurve": ["Spline", "Curve"],
    "Curve": ["Curve"],
    "Line3D": ["Line", "Curve"],
    "Line2D": ["Line", "Curve"],
    "Line": ["Line", "Curve"],
    "Circle": ["Circle", "Curve"],
    "Arc": ["Arc", "Curve"],
    "Plane": ["Plane"],
    "Axis": ["Axis", "Direction"],
    "Point3D": ["Point"],
    "Point": ["Point"],
    "Direction3D": ["Direction"],
    "Direction": ["Direction"],
}

COMPILER_VERSION = "kg2-method-catalog-v29-interface-fields"


class MTParseError(ValueError):
    pass


def slug(value: str) -> str:
    candidate = re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")
    return candidate or "item"


_COMMENT_OR_STRING = re.compile(r'"(?:\\.|[^"\\])*"|//[^\r\n]*|/\*.*?\*/|/\*.*|"', re.S)
_NOT_LINE_BREAK = re.compile(r'[^\r\n]')


def _without_comments(source: str, preserve_width=False) -> str:
    """Remove MT comments without treating // inside a string as a comment."""
    def drop(found):
        text = found.group()
        if text[0] == '"':
            if len(text) == 1:   # only the last alternative matches a lone quote: the string is never closed
                raise MTParseError(f"Line {source.count(chr(10), 0, found.start()) + 1}: A text in quotes is not closed: its last \" is missing here or further up")
            return text
        return _NOT_LINE_BREAK.sub(' ', text) if preserve_width else ''
    return _COMMENT_OR_STRING.sub(drop, source)


def _block(source: str, keyword: str) -> str | None:
    # the word of a section, not the same word inside a text: `summary "the parameters { x }"` (MT review D4, 2026-12-13)
    found = [found for found in re.finditer(rf'"(?:\\.|[^"\\])*"|\b{section_pattern(keyword)}\s*\{{', source) if found.group()[0] != '"']
    match = next((each for each in found if each.group().startswith(keyword)), found[0] if found else None)      # an older document has `about` and `naturalLanguage`
    if not match:
        return None
    start = source.find("{", match.start())
    opened = []      # the open braces, so an unclosed block names the line of the innermost one
    quote = False
    escaped = False
    for index in range(start, len(source)):
        char = source[index]
        if quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                quote = False
            continue
        if char == '"':
            quote = True
        elif char == "{":
            opened.append(index)
        elif char == "}":
            opened.pop()
            if not opened:
                return source[start + 1:index]
    raise MTParseError(f"Unclosed {word_of(keyword)} block" + at(source, opened[-1]))


def _quoted_values(block: str | None) -> list[str]:
    if not block:
        return []
    from mtstudio.language.mt_source_document import quoted_text
    return [quoted_text(value) for value in re.findall(r'"((?:\\.|[^"\\])*)"', block)]


def _concept_values(block: str | None) -> list[str]:
    if not block:
        return []
    return re.findall(r"\b([A-Za-z_][\w]*(?:\.[A-Za-z_][\w]*)+)\s*;", block)


def _file_line(text: str, statement: str, message: str) -> str:
    """A message from a parser run on one statement says "Line k" counted from that statement; count it from `text` instead."""
    found = re.match(r'Line (\d+): ', message)
    spot = text.find(statement)
    if not found or spot < 0:
        return message
    first = text.count('\n', 0, spot) + 1
    return f"Line {first + int(found[1]) - 1}: " + message[found.end():]


def _parameter_rows(configuration: str | None, source: str | None = None) -> list[dict[str, Any]]:
    """`source`, when given, is the whole file, so an error names the file's line."""
    if not configuration:
        return []
    from mtstudio.language.mt_descriptor import Parser
    from mtstudio.language.mt_source_document import statements
    rows = []
    for statement in statements(configuration):
        statement = re.sub(r'^(?:[ \t]*//[^\n]*\n|\s*\n)+', '', statement)   # a comment line above a parameter belongs to the statement that follows it
        if not re.match(r'\s*parameter\b', statement): continue
        try:
            parser = Parser(statement)
            parser.wide_units = True   # a Declaration's parameters may be in kg or N; a model's were already refused by the file parser
            parser.take('parameter'); kind, name = parser.type_name(), parser.name()
            domain = None
            if parser.peek() == 'domain': parser.take('domain'); domain = parser.expression()
            tolerance = parser.tolerance()
            required = parser.peek() == 'required'
            optional = parser.peek() == 'optional'
            unless = None
            if required or optional:
                parser.take(); expression, default = None, None
                if required and parser.peek() == 'unless':   # `required unless solids`: this input or the other one must be bound
                    parser.take('unless'); unless = parser.name()
            else:
                parser.take('default')
                start = parser.next_offset()
                expression = parser.expression()
                finish = parser.next_offset()
                default = statement[start:finish].strip()
            parser.take(';')
            rows.append({'name':name,'type':kind,'default':default,'expression':expression,'domain':domain,'required':required,'optional':optional,
                         **({'unless': unless} if unless else {}), **({'tolerance': tolerance} if tolerance else {})})
        except ValueError as exc:   # no second, looser reading: a parameter the parser refuses is an error
            raise MTParseError(_file_line(source or configuration, statement, str(exc))) from exc
    return rows


def _method_signature(source: str) -> dict[str, Any] | None:
    """Read the user-facing type contract declared by an MT method.

    The contract is deliberately explicit. Interface bundles remain useful to
    the MT runtime, but they are not a reliable source of individual argument
    types or cardinalities for interactive recipe construction.
    """
    source = _without_comments(source, True)   # a comment between the ports is no declaration (the widths are kept, so the line numbers hold)
    block = _block(source, "methodSignature")
    if block is None:
        return None
    geometry_inputs: list[dict[str, Any]] = []
    for match in re.finditer(
        r"\binput\s+(?P<type>[A-Za-z_]\w*)\s+(?P<name>[A-Za-z_]\w*)"
        r"\s+cardinality\s*\[\s*(?P<minimum>\d+)\s*,\s*"
        r"(?P<maximum>\d+|\*)\s*\]\s*;",
        block,
    ):
        maximum = match.group("maximum")
        geometry_inputs.append({
            "name": match.group("name"),
            "type": match.group("type"),
            "minimum": int(match.group("minimum")),
            "maximum": None if maximum == "*" else int(maximum),
        })
    from mtstudio.language.mt_descriptor import Parser
    from mtstudio.language.mt_source_document import statements
    from mtstudio.language.mt_port_types import port_type, is_value_type
    header = re.search(r'\bMT\s+\w+\s*<([^>]+)>', source)
    type_parameters = [p.strip() for p in header[1].split(',')] if header else []
    value_inputs, outputs = [], []
    implied = every_parameter_is_an_input(source)
    input_form = re.compile(r"\s*input\s+[A-Za-z_]\w*\s+[A-Za-z_]\w*\s+cardinality\s*\[\s*\d+\s*,\s*(?:\d+|\*)\s*\]\s*;\s*")
    def where(text):   # the statement's line in the source, when it can be found
        spot = source.find(text.strip()[:60])
        return f'Line {source.count(chr(10), 0, spot) + 1}: ' if spot >= 0 else ''
    for statement in statements(block):
        word = (re.match(r'\s*([A-Za-z_]\w*)', statement) or [None, ''])[1]
        if word not in {'input', 'value', 'values', 'static', 'output', 'objectMapping', 'expose'}:   # a misspelled keyword used to be dropped without a word
            import difflib
            near = difflib.get_close_matches(word, ['input', 'value', 'static', 'output'], 1)
            raise MTParseError(where(statement) + f"Unknown word in outputs: '{word or statement.strip()[:20]}'" + (f". Did you mean '{near[0]}'?" if near else '') + " Use input, value, values, static or output.")
        if word in {'objectMapping', 'expose'}: continue   # a block, read below (expose lines are read below)
        if word == 'values':
            # the older `values configuration;`: every parameter is an input, as `outputs { }` has it without the line
            if not re.fullmatch(r'\s*' + VALUES.pattern + r'\s*', statement): raise MTParseError(where(statement) + 'Every parameter is an input: leave this line out')
            implied = True
            continue
        if word == 'input':
            if not input_form.fullmatch(statement): raise MTParseError(where(statement) + "An input is written: input Type name cardinality [min, max];")
            continue
        parser = Parser(statement)
        try:
            direction = parser.name()
            kind, name = parser.type_name(), parser.name()
            source_name, namespace = None, None
            if parser.peek() == 'source':
                parser.take('source'); written = parser.expression()
                # a source must be a dotted name (parameters.width); a number or a sum here raised KeyError: 'path', which says nothing
                if 'path' not in written: parser.fail('A source is a dotted name, like parameters.width or steps.box.solid.')
                path = written['path']
                namespace, source_name = path[0], '.'.join(path[1:])
                if namespace == 'geometryObjects': namespace = 'geometry'
            optional = parser.peek() == 'optional'
            if optional: parser.take('optional')
            parser.take(';')
            if parser.peek(): parser.fail('Unexpected method signature content')
        except ValueError as exc:   # the statement's parser counts lines from the statement: give the file's line instead
            raise MTParseError(_file_line(source, statement, str(exc))) from exc
        try: shape = port_type(kind, type_parameters)
        except ValueError as exc:
            raise MTParseError(('Unsupported output declaration: ' if direction=='output' else '')+str(exc)) from exc
        if direction == 'output':
            if namespace and namespace not in {'geometry','geometryObjects','configuration','collections','components','expressions','algorithm','declarations'}:
                raise MTParseError('Unsupported output source namespace ' + namespace + ': a step is read as source steps.'
                                   + namespace + ('.' + source_name if source_name else '.<output>'))
            outputs.append({'type':kind,'name':name,**shape,
                            **({'source':source_name,'source_namespace':namespace} if source_name else {})})
        else:
            if direction == 'static' and not kind.startswith('Method<'):
                raise MTParseError('Static inputs require a typed Method contract')
            value_inputs.append({'type':kind,'name':name,'source':(namespace+'.'+source_name) if namespace else None,
                                 'optional':optional,**shape,**({'static':True} if direction=='static' else {})})
    if implied:
        named = {row['name'] for row in value_inputs} | {(row['source'] or '').removeprefix('configuration.') for row in value_inputs}      # `value Ratio ratio source parameters.parameter;` gives it another name
        for row in _parameter_rows(_block(source, 'configuration'), source):
            if row['name'] in named: continue
            try: shape = port_type(row['type'], type_parameters)
            except ValueError as exc: raise MTParseError(str(exc)) from exc
            value_inputs.append({'type': row['type'], 'name': row['name'], 'source': 'configuration.' + row['name'], 'optional': row['optional'], **shape})   # a parameter declared optional is an optional input
    if not outputs: raise MTParseError('outputs must declare at least one output')
    if len({p['name'] for p in outputs}) != len(outputs): raise MTParseError('The names in outputs must be unique')
    if len({p['name'] for p in value_inputs}) != len(value_inputs): raise MTParseError('The names of the inputs must be unique')
    # Only the old geometry evaluator needs a carrier. Typed results never become objects.
    output = outputs[0] if not is_value_type(outputs[0]['type']) and outputs[0].get('source', outputs[0]['name']) == outputs[0]['name'] else {
        'type': 'GeometryCollection', 'name': 'mtOutputs', 'internal': True}
    signature = {"geometry_inputs": geometry_inputs, "value_inputs": value_inputs,
                 "output": output, "outputs": outputs}
    expose_form = re.compile(r'\s*expose\s+(\w+)\s+(\w+)\s+source\s+(?:geometry|geometryObjects)\.([\w.]+)\s*;\s*')
    exposed = []
    for statement in statements(block):
        if not re.match(r'\s*expose\b', statement): continue
        found = expose_form.fullmatch(statement)
        if not found: raise MTParseError(where(statement) + 'An exposed port is written: expose Type name source geometry.object;')
        exposed.append({"type": found[1], "name": found[2], "source": found[3]})
    if exposed:
        if (len({row['name'] for row in exposed}) != len(exposed)
                or {row['name'] for row in exposed} & {row['name'] for row in outputs}):
            raise MTParseError('Output and exposed port names must be unique')
        signature["output_ports"] = exposed
    mapping = _block(block, "objectMapping")
    if mapping is not None:
        ports = {item["name"] for item in geometry_inputs + value_inputs}
        sources = {}
        for statement in mapping.split(";"):
            if not statement.strip():
                continue
            match = re.fullmatch(r"\s*([A-Za-z_]\w*)\s*=\s*([A-Za-z_]\w*(?:\[\d+\])*)\s*", statement)
            if not match or match[1] not in ports or match[1] in sources:
                raise MTParseError("objectMapping must map each declared port at most once to an object property")
            sources[match[1]] = match[2]
        signature["object_mapping"] = sources
    return signature


from mtstudio.language.parse_memo import TextMemo as _TextMemo
_PARSED_MT = _TextMemo()


def parse_mt(path: Path, source_root: Path, *, source: str | None = None) -> dict[str, Any]:
    """The template of a class file, or of its text `source`. A given text is parsed once (mtstudio.language.parse_memo, keyed by the
    file's place and the text): an edit hands the same text to the workspace and to the catalog compile, and the saved file's library entry
    parses the unchanged saved text on every edit. Every caller gets a template of its own to change."""
    if source is None or type(source) is not str:
        return _parse_mt(path, source_root, source=source)
    return _PARSED_MT.get((str(path), str(source_root), source), lambda: _parse_mt(path, source_root, source=source))


def _parse_mt(path: Path, source_root: Path, *, source: str | None = None) -> dict[str, Any]:
    from mtstudio.language.mt_source_document import read_source
    if source is None:
        raw_source = read_source(path)
    else:
        raw_source = source
    from mtstudio.language.mt_descriptor import DescriptorError, refuse_file_geometry
    try:
        refuse_file_geometry(raw_source)      # the object form is the compiler's own now, never a file's (2026-12-22)
    except DescriptorError as exc:
        raise MTParseError(str(exc)) from exc
    source = _without_comments(raw_source, preserve_width=True)
    declaration = re.search(r"\bMT\s+([A-Za-z_]\w*)(?:\s*<([^>]+)>)?(?:\s+extends\s+[A-Za-z_][\w.]*)?\s*\{", source)
    if not declaration:
        raise MTParseError(f"{path}: missing MT declaration")
    name = declaration.group(1)
    type_parameters = [p.strip() for p in (declaration.group(2) or '').split(',') if p.strip()]
    natural = _block(source, "naturalLanguage")
    from mtstudio.language.mt_source_document import geometry_from_sections, sections, mask
    try:   # the source reader raises plain ValueError (unbalanced braces, unclosed string); callers of parse_mt catch MTParseError
        rows = sections(source)
        geometry = geometry_from_sections(rows)
    except MTParseError:
        raise
    except ValueError as exc:
        raise MTParseError(str(exc)) from exc
    top_sections={row['name']:row['body'] for row in rows}
    collections = top_sections.get('collections')
    components = top_sections.get('components')
    expressions = top_sections.get('expressions')
    algorithm = top_sections.get('algorithm')
    primitive = top_sections.get('primitive')
    backend_algorithm = bool(algorithm is not None and re.match(r'\s*operation\s+\w+\s*;', mask(algorithm)))
    declared_composite = 'declarations' in top_sections
    execution = '\n'.join(part for part in (geometry, collections, components, expressions, algorithm) if part is not None)
    summary_match = re.search(r'\bsummary\s+"((?:\\.|[^"\\])*)"\s*;', natural or "")
    if not summary_match and re.search(r'\bsummary\s+"(?:\\.|[^"\\])*"', natural or ""):
        # an MT statement ends with `;`. A summary without one used to be dropped in silence, emptying the class's
        # description in the catalog; it is an error, so whoever writes the file fixes it.
        at = source.find(natural)      # the section is taken from this very text
        at = source.find('summary', max(at, 0))
        line = source.count('\n', 0, at) + 1 if at >= 0 else 1
        raise MTParseError(f'line {line}: about: summary must end with ";" (summary "...";)')
    from mtstudio.language.mt_source_document import quoted_text
    summary = quoted_text(summary_match.group(1)) if summary_match else ""
    aliases = _quoted_values(_block(natural or "", "aliases"))
    concepts = _concept_values(_block(natural or "", "concepts"))
    relative = path.relative_to(source_root).as_posix()
    method_signature = _method_signature(source)
    if method_signature:   # an assembly also offers its parts as one `parts` port (HA-07): see mt_assembly_parts
        from mtstudio.language.mt_assembly_parts import generated_outputs, is_assembly
        if is_assembly(_block(source, 'descriptor')):
            method_signature['assembly'] = True
        generated = generated_outputs(_block(source, 'descriptor'), method_signature['outputs'])
        if generated:
            method_signature['generated_outputs'] = generated
    record: dict[str, Any] = {
        "name": name,
        "source_path": relative,
        "summary": summary,
        "aliases": aliases,
        "concepts": concepts,
        "parameters": _parameter_rows(_block(source, "configuration"), source),
        "methods": [],
        "content_hash": hashlib.sha256(raw_source.encode("utf-8")).hexdigest(),
        # the folders INSIDE the library only: a checkout or user folder called "...examples" must not turn every class into an example
        "is_example": any("examples" in part.lower() for part in Path(relative).parts)
                      and not bool(re.search(r'\busage\s+Template\s*;', _block(source, 'descriptor') or '')),
        "method_signature": method_signature,
    }
    from mtstudio.language.mt_declarations import declaration_record, extends_of
    declared = declaration_record(source)
    if declared:
        record["declaration"] = declared   # what a Declaration or Interface names; compile_catalog checks it (mt_declarations)
    if extends_of(source):
        record["extends"] = extends_of(source)
    if not execution.strip():
        if any(value is not None for value in (components,expressions,algorithm,primitive)) and method_signature:
            raise MTParseError('A canonical executable body must define a result producer')
        return record
    geometry = geometry or ''

    modules = {
        alias: class_name
        for class_name, alias in re.findall(
            r"\bmodule\s+([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)\s+([A-Za-z_]\w*)\s*;",
            geometry,
        )
    }
    inputs = []
    for alias, port, minimum, maximum in re.findall(
        r"\brequire\s+interface\s+([A-Za-z_]\w*)\.contract\s+as\s+"
        r"([A-Za-z_]\w*)\s+cardinality\s*\[\s*(\d+)\s*,\s*(\d+)\s*\]\s*;",
        geometry,
    ):
        inputs.append({
            "port": port,
            "interface": modules.get(alias, alias),
            "minimum": int(minimum),
            "maximum": int(maximum),
        })
    outputs = [
        {
            "type": type_name,
            "name": output_name,
            "kg1_types": OUTPUT_TYPE_COMPATIBILITY.get(type_name, []),
        }
        for type_name, output_name in re.findall(
            r"\boutput\s+([A-Za-z_]\w*)\s+([A-Za-z_]\w*)\s*\{", geometry
        )
    ]
    from mtstudio.language.mt_source_document import mask
    geometry_syntax = mask(geometry)
    operations = re.findall(r"\boperation\s+([A-Za-z_]\w*)\s*;", geometry_syntax)
    program = None
    configured_body = bool(method_signature and not operations and re.search(r'\bmodule\b', geometry_syntax) and
        (type_parameters or any(p.get('required') for p in record['parameters']) or any(p['type'].startswith('Method<') for p in method_signature['value_inputs']) or
         any(p['type'] not in {'Length','Angle','Real','Ratio','Integer','PlaneSelection'} for p in record['parameters'])))
    authored_composition = bool(not configured_body and method_signature and not operations and re.search(r'\bmodule\s+[\w.]+\s+\w+\s*\{', geometry_syntax)
                                and not re.search(r'\b(?:let|map|check|compute|for|append|if)\b', geometry_syntax))
    dataflow=bool(re.search(r'\bexecution\s+Dataflow\s*;',_block(_without_comments(source),'descriptor') or ''))
    if primitive is not None or backend_algorithm:
        from mtstudio.language.mt_descriptor import parse_descriptor
        parsed_primitive=parse_descriptor(source)
        if not method_signature:raise MTParseError('A primitive requires explicit outputs and inputs and outputs')
        from mtstudio.language.mt_runtime_support import INTRINSIC_ARGUMENTS
        if operations[0] in INTRINSIC_ARGUMENTS and not parsed_primitive.get('arguments'):
            raise MTParseError('A canonical primitive must explicitly route its intrinsic arguments')
    if not declared_composite and not backend_algorithm and (algorithm is not None or components is not None or expressions is not None or collections is not None or configured_body or dataflow or re.search(r'\bcompute\s*\{|\b(?:let|map|check|for|append|if)\b', geometry_syntax)):
        authored_composition = False
        from mtstudio.language.mt_descriptor import parse_descriptor, DescriptorError, literal
        try:
            implementation = parse_descriptor(source)
        except DescriptorError as exc:
            raise MTParseError(str(exc)) from exc
        program = implementation['body']
        from mtstudio.language import mt_mate_lines
        mt_mate_lines.wire(program, method_signature)      # the parts read where the mate lines put them
        from mtstudio.language import mt_part_links
        mt_part_links.wire(program)      # a link reads its part as it is without its links
        unsupported = ('modules', 'bindings',
                       'constraints', 'relationships', 'components', 'products', 'functions', 'physical_relationships', 'conventions')
        if any(implementation.get(key) for key in unsupported):
            raise MTParseError('Expression bodies support an identity local frame and direct module/let/map/check statements; additional declarations are unsupported')
        if any(row.get('source_kind') != 'method_output' for row in implementation['objects']):
            raise MTParseError('Expression bodies do not support additional declarations of geometry objects')
        if len(implementation['frames']) > 1:
            raise MTParseError('MT compute supports one identity local frame')
        for frame in implementation['frames']:
            properties = frame['properties']
            try:
                identity = (not set(properties) - {'parent', 'translation', 'rotation', 'scale'}
                    and literal(properties.get('parent')) is None
                    and literal(properties.get('translation'), [0, 0, 0]) == [0, 0, 0]
                    and literal(properties.get('rotation'), [0, 0, 0, 1]) == [0, 0, 0, 1]
                    and literal(properties.get('scale'), [1, 1, 1]) == [1, 1, 1])
            except DescriptorError:
                identity = False
            if not identity:
                raise MTParseError('MT compute requires an identity local frame; express geometry through method inputs')
        if operations or outputs or not method_signature or method_signature['geometry_inputs']:
            raise MTParseError('MT compute classes use explicit signature outputs and value inputs, without legacy operations/outputs')
        if any(not port.get('source') or port.get('source_namespace') not in {'geometry', 'geometryObjects', 'collections', 'components', 'expressions','algorithm'}
               for port in method_signature['outputs']):
            raise MTParseError('MT compute outputs require an explicit body symbol source mapping')
        types = {(row.get('scope', 'geometry'), row['id']): row['type'] for row in program if row['kind'] == 'let'}
        from mtstudio.language.mt_port_types import compatible
        for port in method_signature['outputs']:
            key = ('geometry' if port.get('source_namespace') == 'geometryObjects' else port.get('source_namespace'), port['source'])
            if key in types and not compatible(types[key], port['type']):
                raise MTParseError(f"{name}.{port['name']}: declared output conflicts with expression runtime contract")
        method_signature['output'] = {'type': 'GeometryCollection', 'name': 'mtOutputs', 'internal': True}
        operations = ['mtCompute']
    from mtstudio.language.mt_port_types import NATIVE_CONTRACTS
    for operation in operations:
        if operation in NATIVE_CONTRACTS:
            contract_inputs, results = NATIVE_CONTRACTS[operation]
            if (not method_signature
                    or {row['name']: row['type'] for row in [*method_signature['value_inputs'], *method_signature['geometry_inputs']]} != contract_inputs
                    or {row['name']: row['type'] for row in method_signature['outputs']} != results):
                raise MTParseError(f'{name}: outputs does not match the {operation} runtime contract')
    if authored_composition:
        operations = ['compositePointLine']
    if declared_composite:
        operations = ['compositePointLine']
    if not outputs and method_signature and operations:
        outputs = [{**port, 'kg1_types': OUTPUT_TYPE_COMPATIBILITY.get(port['type'], [port['type']])}
                   for port in method_signature['outputs']]
    if outputs and not operations:
        operations = ["composite"]
    for operation in operations:
        compatible = (OUTPUT_TYPE_COMPATIBILITY.get(method_signature['output']['type'], [method_signature['output']['type']])
                      if method_signature else sorted({value for output in outputs for value in output["kg1_types"]}))
        record["methods"].append({
            "id": f"method_{slug(name)}_{slug(operation)}",
            "mt_name": name,
            "source_path": relative,
            "summary": summary,
            "aliases": aliases,
            "concepts": concepts,
            "operation": operation,
            "inputs": inputs,
            "outputs": outputs,
            "parameters": record["parameters"],
            "kg1_types": compatible,
            "selectable": not record["is_example"] and bool(outputs or method_signature and operations),
            "content_hash": record["content_hash"],
            "method_signature": method_signature,
        })
        from mtstudio.language.mt_parameter_order import in_reading_order      # a default may read a parameter below it (DM-068)
        from mtstudio.language.mt_runtime_support import runtime_support
        record['methods'][-1]['parameter_input'] = bool(re.search(r'\brole\s+ParameterInput\s*;', _block(source, 'descriptor') or ''))
        if record['methods'][-1]['parameter_input']:
            if (not method_signature or method_signature['geometry_inputs']
                or len(method_signature['value_inputs']) != 1 or method_signature['value_inputs'][0]['name'] != 'value'
                or len(method_signature['outputs']) != 1 or method_signature['outputs'][0]['name'] != 'value'
                or method_signature['outputs'][0]['type'] != method_signature['value_inputs'][0]['type']):
                raise MTParseError('ParameterInput requires matching value input and value output')
        record['methods'][-1]['runtime_support'] = runtime_support(operation)
        record['methods'][-1]['definition_domain'] = 'primitive' if primitive is not None or backend_algorithm else 'composition' if components is not None or expressions is not None or algorithm is not None else 'geometry' if geometry and collections is None else 'collections'
        record['methods'][-1]['configuration'] = [{'id':p['name'],'type':p['type'],'default':p['expression'],'domain':p['domain'],'required':p['required'],'optional':p.get('optional',False),
                                                   **({'unless': p['unless']} if p.get('unless') else {})} for p in in_reading_order(record['parameters'], 'name', 'expression', strict=False)]
        if _block(geometry, 'arguments') is not None or backend_algorithm:   # an operation with no arguments block routes every input by name
            from mtstudio.language.mt_descriptor import parse_descriptor, DescriptorError, literal
            from mtstudio.language.mt_runtime_support import validate_intrinsic_arguments
            try:
                parsed = parse_descriptor(source)
                arguments = parsed.get('arguments', {})
                validate_intrinsic_arguments(operation, arguments, method_signature)
                if runtime_support(operation)['status'] != 'definition_only':
                    for frame in parsed['frames']:
                        properties = frame['properties']
                        if (literal(properties.get('translation'), [0, 0, 0]) != [0, 0, 0]
                                or literal(properties.get('rotation'), [0, 0, 0, 1]) != [0, 0, 0, 1]
                                or literal(properties.get('scale'), [1, 1, 1]) != [1, 1, 1]
                                or literal(properties.get('parent')) is not None):
                            raise MTParseError('Primitive definitions require identity local frames; position instances through module inputs')
            except (DescriptorError, ValueError) as exc:
                raise MTParseError(f'{relative}: {exc}') from exc
            record['methods'][-1]['arguments'] = arguments
        if program is not None:
            record['methods'][-1]['type_parameters'] = type_parameters
            if type_parameters: record['methods'][-1]['selectable'] = False
            record['methods'][-1]['configuration'] = [{'id':p['name'],'type':p['type'],'default':p['expression'],'domain':p['domain'],'required':p['required'],
                                                       **({'unless': p['unless']} if p.get('unless') else {})} for p in in_reading_order(record['parameters'], 'name', 'expression', strict=False)]
            record['methods'][-1]['source_component_graph'] = bool(algorithm is not None or components is not None or expressions is not None or collections is not None or configured_body)
            record['methods'][-1]['mt_body'] = program
            record['methods'][-1]['execution_mode']='Unified' if algorithm is not None else 'Dataflow' if dataflow else 'Ordered'
            record['methods'][-1]['execution_sections'] = ([s for s,v in [('components',components),('expressions',expressions),('algorithm',algorithm),('collections',collections),('geometry',geometry)] if v is not None and (s != 'geometry' or v)])
        if operation == 'loftSurface':
            options = dict(re.findall(r'\b(ruled|solid)\s*=\s*(true|false)\s*;', _block(geometry, 'arguments') or ''))
            if set(options) != {'ruled', 'solid'}:
                raise MTParseError('LoftSurface must declare ruled and solid options in MT arguments')
            record['methods'][-1]['geometry_options'] = {key: value == 'true' for key, value in options.items()}
    if "compositePointLine" in operations:
        from mtstudio.language.mt_descriptor import parse_descriptor, DescriptorError
        try:
            implementation = parse_descriptor(source)
        except DescriptorError as exc:
            raise MTParseError(f"{relative}: {exc}") from exc
        if not method_signature or implementation["components"] or implementation["products"]:
            raise MTParseError("Composite point/line classes require an outputs section and no physical architecture")
        if authored_composition:
            from mtstudio.language.mt_descriptor import literal
            for frame in implementation['frames']:
                properties = frame['properties']
                if (literal(properties.get('translation'), [0, 0, 0]) != [0, 0, 0]
                        or literal(properties.get('rotation'), [0, 0, 0, 1]) != [0, 0, 0, 1]
                        or literal(properties.get('scale'), [1, 1, 1]) != [1, 1, 1]
                        or literal(properties.get('parent')) is not None):
                    raise MTParseError('Composition requires an identity local frame; express geometry through method inputs')
        from mtstudio.language.mt_method_ports import adapt_composite_outputs
        adapt_composite_outputs(implementation, method_signature)
        for method in record["methods"]:
            if method["operation"] == "compositePointLine":
                method["composite"] = implementation
                if declared_composite:
                    method['component_body']=implementation['body']
                if authored_composition:
                    method['mt_body'] = implementation['body']
    elif method_signature and method_signature['output'].get('internal') and not set(operations) <= {'mtCompute', 'spotWelds', 'scaleLength', 'collectionCount', 'addReal', 'multiplyReal', 'subtractInteger', 'divideInteger', 'scaleAngle', 'sine', 'scaleSolids', 'mateSolids', 'intermittentWeldAtFaces', 'patternAtPoints', 'fillPattern', 'tabAndSlot', 'componentPattern', 'componentMirror', 'keyJoint', 'beltDrive', 'steppedShaft', 'splineJoint', 'discSpring', 'ringGroove', 'oringGroove', 'gearPair', 'bevelGears', 'wormGear', 'gearRatio', 'compressionSpring', 'extensionSpring', 'torsionSpring', 'snapPocket', 'rivets', 'ladder', 'handrail', 'stairFlight', 'fastenersInHoles', 'holeThroughParts', 'assemblyCut', 'drivenSize', 'harnessBundles', 'bossPair', 'lipGroovePair', 'cableTray', 'plasticVent', 'livingHinge', 'shutOffHoles', 'sideCore', 'anglePin', 'mouldLifter', 'plyStack', 'pipeFittings', 'pipeLengths', 'flangeJoint', 'pipeValve', 'pipeInline', 'pipeSupports', 'hoseAssembly', 'partLink', 'mateInside', 'weldJoint', 'weldStrength', 'boltStrength', 'rivetStrength', 'bondStrength', 'pointStrength', 'annularSector'}:
        raise MTParseError('Typed/multiple outputs require an authored composite or a supported typed runtime operation')
    if method_signature and method_signature['output'].get('internal'):
        for method in record['methods']:
            method['kg1_types'] = ['GeometricAssembly']
            method['outputs'] = [{**port, 'kg1_types': OUTPUT_TYPE_COMPATIBILITY.get(port['type'], [])} for port in method_signature['outputs']]
            method['runtime_output'] = {**method_signature['output'], 'kg1_types': ['GeometricAssembly']}
    if 'collectionCount' in operations:
        for method in record['methods']:
            method['generic'] = True
    return record


def _fresh(template):
    """A private copy of a cached template (plain JSON-like data): a pickle round trip is several times faster than deepcopy."""
    return pickle.loads(pickle.dumps(template, pickle.HIGHEST_PROTOCOL))


_template_disk = None


def _template_store():
    """Parsed library files kept on disk (see mtstudio/disk_cache.py), filed under the version of the code that parsed them."""
    global _template_disk
    if _template_disk is None:
        from mtstudio.disk_cache import DiskCache, content_version
        _template_disk = DiskCache('templates', content_version('language', 'kernel'), limit_mb=256)
    return _template_disk


# larger than the library: a cache smaller than the sequential scan of every file misses on every one (918 files, 512 slots: each compile re-parsed all of them)
@lru_cache(maxsize=4096)
def _cached_mt(path: Path, source_root: Path, modified_ns: int, size: int) -> dict[str, Any]:
    # parse_mt reads only its own file, so the record is decided by that file (its place, size and modified time) and the parsing code:
    # parsing the 374 library files took about 3 s after every restart, and reading them back takes under 0.1 s.
    key = f'{source_root}|{path}|{modified_ns}|{size}'
    stored = _template_store().get(key)
    if stored is not None:
        return stored
    record = parse_mt(path, source_root)
    _template_store().put(key, record)
    return record


@lru_cache(maxsize=4096)
def _pickled_mt(path: Path, source_root: Path, modified_ns: int, size: int) -> bytes:
    """The cached template pickled once per file version (the cached original is never modified), so a private copy costs only a load."""
    return pickle.dumps(_cached_mt(path, source_root, modified_ns, size), pickle.HIGHEST_PROTOCOL)


def _fresh_mt(path: Path, source_root: Path, modified_ns: int, size: int) -> dict[str, Any]:
    """A private copy of a file's cached template, which the catalog build may change."""
    return pickle.loads(_pickled_mt(path, source_root, modified_ns, size))


def _relative(path: Path, source_root: Path) -> str:
    return _relative_text(str(path), str(source_root))


@lru_cache(maxsize=8192)
def _relative_text(path: str, source_root: str) -> str:
    """A library file's path inside the library, as text. pathlib's relative_to is slow (a fifth of compiling the catalog, which every
    build does: about 800 files, each asked two or three times); the answer for a path never changes."""
    return Path(path).relative_to(source_root).as_posix()


def _qualified(source_root: Path, path: Path) -> str:
    return _qualified_text(str(source_root), str(path))


@lru_cache(maxsize=8192)
def _qualified_text(source_root: str, path: str) -> str:
    """qualified_name of a library file, kept (keyed by the exact text of both paths, so a renamed folder is a new key)."""
    from mtstudio.language.mt_descriptor import qualified_name
    return qualified_name(Path(source_root), Path(path))

_CATALOGS: dict = {}            # library folder -> (signature, the pickled catalog); the newest few folders
_CATALOG_FOLDERS = 4
_catalog_lock = threading.RLock()      # one compile of the whole library at a time: a request that comes while the start-up compile runs waits for it, then hits
_catalog_stats = {'hits': 0, 'misses': 0}


def _catalog_files(source_root: Path, allowed_paths: set[str] | None):
    """The library's class files, in order, as (path, stat, the error when the stat failed): documents (specifications, standards, reports,
    MT_DOCUMENTS.md) are not classes and are left out. The stat of each file comes from the folder listing (path_scope.stat_walk: free on
    Windows, where a stat per file was most of an edit's catalog time), and hidden folders are not entered: they hold no classes (the
    library fingerprint has always left them out), and a project's held results (.mt-held, thousands of files) grow with every edit."""
    from mtstudio.language.path_scope import stat_walk
    rows = []
    for path, stat in sorted((Path(text), stat) for text, stat in stat_walk(source_root, suffix='.mt', hidden_folders=False)):
        if allowed_paths is not None and _relative(path, source_root) not in allowed_paths:
            continue
        if is_document_stat(path, stat):
            continue
        rows.append((path, stat, None))
    return rows


def _catalog_signature(rows):
    """What decides the compiled catalog besides the code: every class file's place, modified time and size (the same three facts the per-file
    caches use). None when a file could not be read, which is compiled (and its problem named) every time."""
    if any(stat is None for _, stat, _ in rows):
        return None
    return tuple((str(path), stat.st_mtime_ns, stat.st_size) for path, stat, _ in rows)


def _catalog_cache_on() -> bool:
    import os
    return os.environ.get('MT_CATALOG_CACHE') != '0'


def prewarm_catalog(source_root: Path, delay: float = 0.0) -> threading.Thread | None:
    """Compile the library's catalog on a thread of its own (daemon, so it never holds the server up), so the first model opened finds it
    remembered instead of paying the first compile (1 to 6 s, most of it parsing files). The server is listening before this starts; a request
    that needs the catalog meanwhile waits on the same lock for the one compile instead of starting a second. Off with MT_CATALOG_PREWARM=0."""
    import os
    if os.environ.get('MT_CATALOG_PREWARM') == '0' or not _catalog_cache_on():
        return None
    def work():
        import time
        if delay:
            time.sleep(delay)
        try:
            compile_catalog(Path(source_root))
        except Exception:      # only a speed-up: the first request compiles it and reports what is wrong
            pass
    thread = threading.Thread(target=work, name='catalog-prewarm', daemon=True)
    thread.start()
    return thread


def forget_catalogs() -> None:
    """Drop the remembered catalogs (tests, and a library moved by hand)."""
    with _catalog_lock:
        _CATALOGS.clear()
    with _COMPILED_LOCK:
        _COMPILED.clear()


class _Compiled:
    """What the last compile of one library (and one allowed_paths scope) made, for the next compile to start from.
    files: relative path -> (stamp, finished template, the methods' IDs before the duplicate-ID suffix). A stamp is the file's
    (modified ns, size), or ('source', text) for an edited text passed as an override. The templates are shared by every catalog
    made from them and are never changed after they are stored: a later compile that needs a different ID or collection_callable
    for one of them copies it first."""
    __slots__ = ('files', 'order', 'declaration_problems')

    def __init__(self, files, order, declaration_problems):
        self.files, self.order, self.declaration_problems = files, order, declaration_problems


_COMPILED: dict[tuple, _Compiled] = {}
_COMPILED_LOCK = threading.Lock()


def _reuse_compiled() -> bool:
    import os
    return os.environ.get('MT_CATALOG_REUSE', '1') != '0'


def _declaration_view(template: dict[str, Any]) -> tuple:
    """What declaration_problems reads of a template."""
    return template['source_path'], template.get('declaration'), template.get('extends')


def compile_catalog(source_root: Path, *, source_overrides: dict[str, str] | None = None,
                    allowed_paths: set[str] | None = None) -> dict[str, Any]:
    """The catalog of the library. Two kinds of keeping make it cheap:
    - The catalog of the library as it is on disk (no source override, no scope) is remembered, pickled, until a class file is added, removed,
      renamed or changed (place, modified time or size); every caller gets a catalog of its own to change (callers add specialised methods
      to it and set its revision), made by one load (MT_CATALOG_CACHE=0 turns this off; prewarm_catalog fills it at start).
    - Every compile starts from the previous compile of the same library and scope (_Compiled): a file whose modified time and size (or
      edited text) are the same keeps its finished template, and only changed files are read again. An edit (the edited text as an
      override, 0.2 s compiled from scratch) reads one file; a saved file makes the remembered catalog new by reading that file alone.
      These catalogs share their records with the kept compile: their callers read them (MT_CATALOG_REUSE=0 turns this off).
    Both give what a compile from scratch gives (MT_CATALOG_CHECK=1 compares the second with one on every call)."""
    source_root = source_root.resolve()
    if source_overrides is None and allowed_paths is None and _catalog_cache_on():
        return _compile_whole(source_root)
    return _compile_reusing(source_root, _catalog_files(source_root, allowed_paths), source_overrides, allowed_paths)


def _compile_whole(source_root: Path) -> dict[str, Any]:
    key = str(source_root)
    with _catalog_lock:
        rows = _catalog_files(source_root, None)
        signature = _catalog_signature(rows)
        kept = _CATALOGS.get(key) if signature is not None else None
        if kept is not None and kept[0] == signature:
            _catalog_stats['hits'] += 1
            return pickle.loads(kept[1])
        _catalog_stats['misses'] += 1
        result = _compile_reusing(source_root, rows, None, None)
        try:
            blob = pickle.dumps(result, pickle.HIGHEST_PROTOCOL)
        except (pickle.PicklingError, TypeError, AttributeError, RecursionError):
            blob = None
        if signature is not None:
            _CATALOGS.pop(key, None)
            if blob is not None:
                _CATALOGS[key] = (signature, blob)
            while len(_CATALOGS) > _CATALOG_FOLDERS:
                _CATALOGS.pop(next(iter(_CATALOGS)))
        # the result shares its records with the kept compile, and a caller of this one may change its catalog: it gets a copy
        return pickle.loads(blob) if blob is not None else _compile_catalog(source_root, rows, None, None, None)[0]


def _compile_reusing(source_root: Path, files, source_overrides, allowed_paths) -> dict[str, Any]:
    """A compile that starts from the previous one of the same library and scope, and is kept for the next."""
    import os
    scope = (str(source_root), None if allowed_paths is None else frozenset(allowed_paths))
    previous = _COMPILED.get(scope) if _reuse_compiled() else None
    result, compiled = _compile_catalog(source_root, files, source_overrides, allowed_paths, previous)
    if os.environ.get('MT_CATALOG_CHECK') == '1' and previous is not None:
        whole, _ = _compile_catalog(source_root, files, source_overrides, allowed_paths, None)
        if json.dumps(result, default=repr) != json.dumps(whole, default=repr):
            raise AssertionError('compile_catalog: the reused catalog differs from a whole compile of ' + str(source_root))
    if _reuse_compiled():
        with _COMPILED_LOCK:
            _COMPILED[scope] = compiled
            while len(_COMPILED) > 8:
                _COMPILED.pop(next(iter(_COMPILED)))
    return result


def _compile_catalog(source_root: Path, files, source_overrides, allowed_paths, previous: _Compiled | None):
    templates: list[dict[str, Any]] = []
    problems: list[str] = []
    rows: list[list] = []     # [template, IDs before the suffix, shared with an earlier catalog]
    known = previous.files if previous is not None else {}
    for path, stat, missing_error in files:     # _catalog_files: class files in order, documents left out
        relative = _relative(path, source_root)
        override = (source_overrides or {}).get(relative)
        stamp = ('source', override) if override is not None else (stat.st_mtime_ns, stat.st_size) if stat is not None else None
        kept = known.get(relative)
        if stamp is not None and kept is not None and kept[0] == stamp:
            templates.append(kept[1])
            rows.append([kept[1], kept[2], True, relative, stamp])
            continue
        try:
            if override is None:
                if stat is None:
                    raise missing_error
                template = _fresh_mt(path, source_root, stat.st_mtime_ns, stat.st_size)
            else:
                template = parse_mt(path, source_root, source=override)
            if allowed_paths is not None:
                # Scoped tools must not confuse two classes with the same basename.
                namespace=_qualified(source_root,path)
                for method in template['methods']:
                    method['id']=f'method_{slug(namespace)}_{slug(method["operation"])}'
            templates.append(template)
            for method in template['methods']:
                method['qualified_class'] = _qualified(source_root, path)
            rows.append([template, tuple(method['id'] for method in template['methods']), False, relative, stamp])
        except (OSError, UnicodeError, MTParseError, ValueError) as exc:
            # One file that does not parse is skipped and named here; it must not stop every other model in the library
            # from compiling (a sections() ValueError used to escape and fail them all).
            message = str(exc)
            problems.append(message if relative in message else f'{relative}: {message}')

    copies = set()     # id() of the methods copied from a shared template in this compile: these may be changed

    def writable(row, position):
        """The method at `position` of the row's template, copied first (with the template) if it belongs to an earlier catalog."""
        method = row[0]['methods'][position]
        if not row[2] or id(method) in copies:
            return method
        if row[0] is row[5]:          # the template itself is still the stored one
            row[0] = {**row[0], 'methods': list(row[0]['methods'])}
        method = row[0]['methods'][position] = {**method}
        copies.add(id(method))
        return method

    for row in rows:
        row.append(row[0])            # row[5]: the template as it was found
    # The executor looks up methods by ID. Two projects can legitimately contain
    # the same class basename, including a component inserted into another model.
    paths_by_id = {}
    for row in rows:
        for method, base in zip(row[0]['methods'], row[1]):
            paths_by_id.setdefault(base, set()).add(method['source_path'])
    for row in rows:
        for position, (method, base) in enumerate(zip(row[0]['methods'], row[1])):
            wanted = base + '_' + hashlib.sha256(method['source_path'].encode()).hexdigest()[:16] if len(paths_by_id[base]) > 1 else base
            if method['id'] != wanted:
                writable(row, position)['id'] = wanted
    templates = [row[0] for row in rows]
    methods = [method for row in rows for method in row[0]['methods']]
    digest = hashlib.sha256(
        json.dumps(
            [COMPILER_VERSION, *[(item["source_path"], item["content_hash"]) for item in templates]],
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()
    declared = []
    if allowed_paths is None:   # a scoped catalogue does not hold every class a declaration may name
        order = [template['source_path'] for template in templates]
        if previous is not None and previous.order == order and all(
                row[2] or (row[3] in known and _declaration_view(row[0]) == _declaration_view(known[row[3]][1])) for row in rows):
            declared = list(previous.declaration_problems)     # the same classes, declared the same way
        else:
            from mtstudio.language.mt_declarations import declaration_problems
            declared = declaration_problems(source_root, templates)
        problems.extend(declared)
    result = {
        "source_root": str(source_root.resolve()),
        "content_hash": digest,
        "templates": templates,
        "methods": methods,
        "problems": problems,
    }
    from mtstudio.language.mt_collection_components import collection_callable
    from mtstudio.language.mt_composites import class_index
    memo, index = {}, class_index(result)
    # The answers never read collection_callable. A method of a shared template already holds its earlier answer, so it is written
    # (copied first) after the pass, and only when the answer changed. A method specialised during the pass (appended to `methods`
    # and answered in turn) is a deep copy of its base, so it holds the key, in the base's place, exactly when the base was answered
    # before it was made: a shared base answered later must not lend it the key early.
    compiled = len(methods)
    shared = [row[2] for row in rows for _ in row[0]['methods']]
    first = {}
    for number, method in enumerate(methods):
        first.setdefault(method['id'], number)
    answers, made, position = [], {}, 0
    while position < len(methods):
        method, before = methods[position], len(methods)
        answer = collection_callable(method, result, memo=memo, index=index)
        made.update(dict.fromkeys(range(before, len(methods)), position))
        if position >= compiled:
            base = first.get(method.get('type_definition_id'))
            if base is not None and shared[base] and base >= made[position]:
                method.pop('collection_callable', None)
            method['collection_callable'] = answer
        elif not shared[position]:
            method['collection_callable'] = answer
        answers.append(answer)
        position += 1
    number = 0
    for row in rows:
        for position in range(len(row[0]['methods'])):
            method, answer = row[0]['methods'][position], answers[number]
            if row[2] and ('collection_callable' not in method or method['collection_callable'] != answer):
                method = writable(row, position)
                method['collection_callable'] = answer
                methods[number] = method
            number += 1
    templates[:] = [row[0] for row in rows]
    files = {row[3]: (row[4], row[0], row[1]) for row in rows if row[4] is not None}
    return result, _Compiled(files, [template['source_path'] for template in templates], declared)
