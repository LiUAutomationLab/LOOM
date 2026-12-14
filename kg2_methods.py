"""Compile a passive catalog of geometric methods from MT files."""

from __future__ import annotations

import hashlib
import json
import re
from copy import deepcopy
from functools import lru_cache
from pathlib import Path
from typing import Any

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

COMPILER_VERSION = "kg2-method-catalog-v32-stable-class-identities"


class MTParseError(ValueError):
    pass


def slug(value: str) -> str:
    candidate = re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")
    return candidate or "item"


def _without_comments(source: str, preserve_width=False) -> str:
    """Remove MT comments without treating // inside a string as a comment."""
    result: list[str] = []
    index = 0
    quote = False
    escaped = False
    while index < len(source):
        char = source[index]
        nxt = source[index + 1] if index + 1 < len(source) else ""
        if quote:
            result.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                quote = False
            index += 1
            continue
        if char == '"':
            quote = True
            result.append(char)
            index += 1
            continue
        if char == "/" and nxt == "/":
            while index < len(source) and source[index] not in "\r\n":
                if preserve_width: result.append(' ')
                index += 1
            continue
        if char == "/" and nxt == "*":
            if preserve_width: result.extend('  ')
            index += 2
            while index + 1 < len(source) and source[index:index + 2] != "*/":
                if preserve_width: result.append(source[index] if source[index] in '\r\n' else ' ')
                index += 1
            if preserve_width: result.extend('  ')
            index += 2
            continue
        result.append(char)
        index += 1
    if quote:
        raise MTParseError("unclosed string literal")
    return "".join(result)


def _block(source: str, keyword: str) -> str | None:
    match = re.search(rf"\b{re.escape(keyword)}\s*\{{", source)
    if not match:
        return None
    start = source.find("{", match.start())
    depth = 0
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
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return source[start + 1:index]
    raise MTParseError(f"unclosed {keyword} block")


def _quoted_values(block: str | None) -> list[str]:
    if not block:
        return []
    return [bytes(value, "utf-8").decode("unicode_escape") for value in re.findall(r'"((?:\\.|[^"\\])*)"', block)]


def _concept_values(block: str | None) -> list[str]:
    if not block:
        return []
    return re.findall(r"\b([A-Za-z_][\w]*(?:\.[A-Za-z_][\w]*)+)\s*;", block)


def _parameter_rows(configuration: str | None) -> list[dict[str, Any]]:
    if not configuration:
        return []
    from mt_descriptor import Parser
    from mt_source_document import statements
    rows = []
    for statement in statements(configuration):
        if not re.match(r'\s*parameter\b', statement): continue
        try:
            parser = Parser(statement)
            parser.take('parameter'); kind, name = parser.type_name(), parser.name()
            domain = None
            if parser.peek() == 'domain': parser.take('domain'); domain = parser.expression()
            required = parser.peek() == 'required'
            optional = parser.peek() == 'optional'
            if required or optional:
                parser.take(); expression, default = None, None
            else:
                parser.take('default')
                start = parser.tokens[parser.index][2]
                expression = parser.expression()
                finish = parser.tokens[parser.index][2]
                default = statement[start:finish].strip()
            parser.take(';')
            rows.append({'name':name,'type':kind,'default':default,'expression':expression,'domain':domain,'required':required,'optional':optional})
        except ValueError as exc:
            if '<' in statement or re.search(r'\brequired\b',statement): raise MTParseError(str(exc)) from exc
            legacy = re.match(r'\s*parameter\s+(\w+)\s+(\w+)\s+(.*)',statement,re.S)
            if not legacy: raise MTParseError(str(exc)) from exc
            default = re.search(r'\bdefault\s+(.+?)(?=\s+annotation\b|;|$)',legacy[3],re.S)
            rows.append({'name':legacy[2],'type':legacy[1],'default':default[1].strip() if default else None,
                         'expression':None,'domain':None,'required':False})
    return rows


def _method_signature(source: str) -> dict[str, Any] | None:
    """Read the user-facing type contract declared by an MT method.

    The contract is deliberately explicit. Interface bundles remain useful to
    the MT runtime, but they are not a reliable source of individual argument
    types or cardinalities for interactive recipe construction.
    """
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
    from mt_descriptor import Parser
    from mt_source_document import statements
    from mt_port_types import port_type, is_value_type
    header = re.search(r'\bMT\s+\w+\s*<([^>]+)>', source)
    type_parameters = [p.strip() for p in header[1].split(',')] if header else []
    value_inputs, outputs = [], []
    for statement in statements(block):
        if not re.match(r'\s*(?:input|value|static|output|redeclare)\b', statement): continue
        parser = Parser(statement)
        direction = parser.name()
        if direction == 'redeclare':
            parser.take('output')
            direction = 'output'
        kind, name = parser.type_name(), parser.name()
        # Cardinality inputs retain the legacy geometry-object connection
        # contract. Plain typed inputs replace the former `value` spelling.
        if direction=='input' and parser.peek()=='cardinality':continue
        source_name, namespace = None, None
        if parser.peek() == 'source':
            parser.take('source'); path = parser.expression()['path']
            namespace, source_name = path[0], '.'.join(path[1:])
            if namespace == 'geometryObjects': namespace = 'geometry'
        optional = parser.peek() == 'optional'
        if optional: parser.take('optional')
        parser.take(';')
        if parser.peek(): raise MTParseError('Unexpected method signature content')
        try: shape = port_type(kind, type_parameters)
        except ValueError as exc:
            raise MTParseError(('Unsupported output declaration: ' if direction=='output' else '')+str(exc)) from exc
        if direction == 'output':
            if namespace and namespace not in {'geometry','geometryObjects','configuration','collections','components','expressions','algorithm','declarations'}:
                raise MTParseError('Unsupported output source namespace ' + namespace)
            outputs.append({'type':kind,'name':name,**shape,
                            **({'source':source_name,'source_namespace':namespace} if source_name else {})})
        else:
            if direction == 'static' and not kind.startswith('Method<'):
                raise MTParseError('Static inputs require a typed Method contract')
            value_inputs.append({'type':kind,'name':name,'source':(namespace+'.'+source_name) if namespace else None,
                                 'optional':optional,**shape,**({'static':True} if direction=='static' else {})})
    if not outputs: raise MTParseError('methodSignature must declare at least one output')
    if len({p['name'] for p in outputs}) != len(outputs): raise MTParseError('methodSignature output names must be unique')
    if len({p['name'] for p in [*geometry_inputs,*value_inputs]}) != len(geometry_inputs)+len(value_inputs): raise MTParseError('methodSignature input names must be unique')
    # Only the old geometry evaluator needs a carrier. Typed results never become objects.
    output = outputs[0] if not is_value_type(outputs[0]['type']) and outputs[0].get('source', outputs[0]['name']) == outputs[0]['name'] else {
        'type': 'GeometryCollection', 'name': 'mtOutputs', 'internal': True}
    signature = {"geometry_inputs": geometry_inputs, "value_inputs": value_inputs,
                 "output": output, "outputs": outputs}
    exposed = [{"type": kind, "name": name, "source": target} for kind, name, target in re.findall(
        r'\bexpose\s+(\w+)\s+(\w+)\s+source\s+(?:geometry|geometryObjects)\.([\w.]+)\s*;', block)]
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


def parse_mt(path: Path, source_root: Path, *, source: str | None = None, resolver=None) -> dict[str, Any]:
    from mt_class_features import ClassResolver, uses_class_features
    from mt_source_document import read_source
    raw = read_source(path) if source is None else source
    if not uses_class_features(raw):
        return _bind_identity(_parse_mt(path, source_root, source=raw), source_root, path, raw)
    root = source_root.resolve()
    path = root / path.relative_to(source_root)
    try:
        if resolver is None:
            resolver = ClassResolver(root, root.rglob('*.mt'), {path.relative_to(root).as_posix(): raw})
        resolved = resolver.resolve(path, raw)
        record = _parse_mt(path, root, source=resolved.source)
        record['content_hash'] = hashlib.sha256(raw.encode('utf-8')).hexdigest()
        record['class_features'] = resolved.features
        record['effective_source'] = resolved.source
        for method in record['methods']:
            method['effective_content_hash'] = method['content_hash']
            method['content_hash'] = record['content_hash']
            method['class_features'] = resolved.features
            resolved.locate(method.get('mt_body', []))
            resolved.validate_slots(method)
        return _bind_identity(record, root, path, raw)
    except (ValueError, IndexError) as exc:
        raise MTParseError(f'{path.relative_to(root)}: {exc}') from exc


def _bind_identity(record, root, path, source):
    from mt_identity import identity, preserve_class_details, source_identity
    try:
        details = source_identity(root, path, source)
        if path.is_file():
            from mt_source_document import read_source
            saved = read_source(path)
            if saved != source:
                identity_source = preserve_class_details(saved, source, details['project_id'], details['qualified_class'], path.stem)
                details = source_identity(root, path, identity_source)
    except ValueError as exc:
        raise MTParseError(f'{path.relative_to(root)}: {exc}') from exc
    record.update(details)
    name = details['qualified_class']
    for method in record['methods']:
        legacy = method['id']
        method.update(project_id=details['project_id'], class_id=details['class_id'], qualified_class=name)
        scoped = f'method_{slug(name)}_{slug(method["operation"])}'
        suffix = '_' + hashlib.sha256(name.encode('utf-8')).hexdigest()[:16]
        method['legacy_ids'] = list(dict.fromkeys([
            legacy, scoped, legacy + suffix, scoped + suffix,
        ]))
        method['id'] = 'method_' + identity(details['project_id'], details['class_id'], method['operation'])
    return record


def _parse_mt(path: Path, source_root: Path, *, source: str | None = None) -> dict[str, Any]:
    from mt_source_document import read_source
    raw_source = read_source(path) if source is None else source
    source = _without_comments(raw_source, preserve_width=True)
    declaration = re.search(r"\bMT\s+([A-Za-z_]\w*)(?:\s*<([^>]+)>)?\s*\{", source)
    if not declaration:
        raise MTParseError(f"{path}: missing MT declaration")
    name = declaration.group(1)
    type_parameters = [p.strip() for p in (declaration.group(2) or '').split(',') if p.strip()]
    natural = _block(source, "naturalLanguage")
    from mt_source_document import geometry_program, sections, mask
    geometry = geometry_program(source)
    top_sections={row['name']:row['body'] for row in sections(source)}
    collections = top_sections.get('collections')
    components = top_sections.get('components')
    expressions = top_sections.get('expressions')
    algorithm = top_sections.get('algorithm')
    primitive = top_sections.get('primitive')
    backend_algorithm = bool(algorithm is not None and re.match(r'\s*operation\s+\w+\s*;', mask(algorithm)))
    declared_composite = 'declarations' in top_sections
    execution = '\n'.join(part for part in (geometry, collections, components, expressions, algorithm) if part is not None)
    summary_match = re.search(r'\bsummary\s+"((?:\\.|[^"\\])*)"\s*;', natural or "")
    summary = (
        bytes(summary_match.group(1), "utf-8").decode("unicode_escape")
        if summary_match else ""
    )
    aliases = _quoted_values(_block(natural or "", "aliases"))
    concepts = _concept_values(_block(natural or "", "concepts"))
    relative = path.relative_to(source_root).as_posix()
    method_signature = _method_signature(source)
    record: dict[str, Any] = {
        "name": name,
        "source_path": relative,
        "summary": summary,
        "aliases": aliases,
        "concepts": concepts,
        "parameters": _parameter_rows(_block(source, "configuration")),
        "methods": [],
        "content_hash": hashlib.sha256(raw_source.encode("utf-8")).hexdigest(),
        "is_example": any(part.lower().endswith("examples") or "examples" in part.lower() for part in path.parts)
                      and not bool(re.search(r'\busage\s+Template\s*;', _block(source, 'descriptor') or '')),
        "method_signature": method_signature,
    }
    if not execution.strip() and algorithm is None:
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
    from mt_source_document import mask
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
        from mt_descriptor import parse_descriptor
        parsed_primitive=parse_descriptor(source)
        if not method_signature:raise MTParseError('A primitive requires explicit methodSignature inputs and outputs')
        from mt_runtime_support import INTRINSIC_ARGUMENTS
        if operations[0] in INTRINSIC_ARGUMENTS and not parsed_primitive.get('arguments'):
            raise MTParseError('A canonical primitive must explicitly route its intrinsic arguments')
    if not declared_composite and not backend_algorithm and (algorithm is not None or components is not None or expressions is not None or collections is not None or configured_body or dataflow or re.search(r'\bcompute\s*\{|\b(?:let|map|check|for|append|if)\b', geometry_syntax)):
        authored_composition = False
        from mt_descriptor import parse_descriptor, DescriptorError, literal
        try:
            implementation = parse_descriptor(source)
        except DescriptorError as exc:
            raise MTParseError(str(exc)) from exc
        program = implementation['body']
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
            raise MTParseError('MT compute classes use explicit signature outputs and typed inputs, without legacy operations/outputs')
        if any(not port.get('source') or port.get('source_namespace') not in {'geometry', 'geometryObjects', 'collections', 'components', 'expressions','algorithm'}
               for port in method_signature['outputs']):
            raise MTParseError('MT compute outputs require an explicit body symbol source mapping')
        types = {(row.get('scope', 'geometry'), row['id']): row['type'] for row in program if row['kind'] == 'let'}
        from mt_port_types import compatible
        for port in method_signature['outputs']:
            key = ('geometry' if port.get('source_namespace') == 'geometryObjects' else port.get('source_namespace'), port['source'])
            if key in types and not compatible(types[key], port['type']):
                raise MTParseError(f"{name}.{port['name']}: declared output conflicts with expression runtime contract")
        method_signature['output'] = {'type': 'GeometryCollection', 'name': 'mtOutputs', 'internal': True}
        operations = ['mtCompute']
    from mt_port_types import NATIVE_CONTRACTS
    for operation in operations:
        if operation in NATIVE_CONTRACTS:
            contract_inputs, results = NATIVE_CONTRACTS[operation]
            if (not method_signature
                    or {row['name']: row['type'] for row in [*method_signature['value_inputs'], *method_signature['geometry_inputs']]} != contract_inputs
                    or {row['name']: row['type'] for row in method_signature['outputs']} != results):
                raise MTParseError(f'{name}: methodSignature does not match the {operation} runtime contract')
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
        from mt_runtime_support import runtime_support
        record['methods'][-1]['parameter_input'] = bool(re.search(r'\brole\s+ParameterInput\s*;', _block(source, 'descriptor') or ''))
        if record['methods'][-1]['parameter_input']:
            if (not method_signature or method_signature['geometry_inputs']
                or len(method_signature['value_inputs']) != 1 or method_signature['value_inputs'][0]['name'] != 'value'
                or len(method_signature['outputs']) != 1 or method_signature['outputs'][0]['name'] != 'value'
                or method_signature['outputs'][0]['type'] != method_signature['value_inputs'][0]['type']):
                raise MTParseError('ParameterInput requires matching value input and value output')
        record['methods'][-1]['runtime_support'] = runtime_support(operation)
        deprecated=bool(re.search(r'\bdeprecated\s+true\s*;',_block(source,'descriptor') or ''))
        record['deprecated']=deprecated
        record['methods'][-1]['deprecated']=deprecated
        if deprecated:record['methods'][-1]['selectable']=False
        if algorithm is not None:
            from mt_descriptor import parse_descriptor
            record['methods'][-1]['output_visibility']=parse_descriptor(source).get('output_visibility',[])
            if backend_algorithm and record['methods'][-1]['output_visibility']:
                from mt_visibility import validate_settings
                output_types={p['name']:p['type'] for p in method_signature['outputs']}
                env={'inputs':{p['name']:p['type'] for p in [*method_signature['value_inputs'],*method_signature['geometry_inputs']]},
                     'configuration':{p['name']:p['type'] for p in record['parameters']}}
                for setting in record['methods'][-1]['output_visibility']:
                    if setting['port'] not in output_types:raise MTParseError('Unknown geometry output '+setting['port'])
                    validate_settings(output_types[setting['port']],[setting],env)
        record['methods'][-1]['definition_domain'] = 'primitive' if primitive is not None or backend_algorithm else 'composition' if components is not None or expressions is not None or algorithm is not None else 'geometry' if geometry and collections is None else 'collections'
        record['methods'][-1]['configuration'] = [{'id':p['name'],'type':p['type'],'default':p['expression'],'domain':p['domain'],'required':p['required'],'optional':p.get('optional',False)} for p in record['parameters']]
        from mt_parameter_choices import method_field_interfaces
        record['methods'][-1]['method_field_interfaces']=method_field_interfaces(source)
        if _block(geometry, 'arguments') is not None:
            from mt_descriptor import parse_descriptor, DescriptorError, literal
            from mt_runtime_support import validate_intrinsic_arguments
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
            record['methods'][-1]['configuration'] = [{'id':p['name'],'type':p['type'],'default':p['expression'],'domain':p['domain'],'required':p['required']} for p in record['parameters']]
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
        from mt_descriptor import parse_descriptor, DescriptorError
        try:
            implementation = parse_descriptor(source)
        except DescriptorError as exc:
            raise MTParseError(f"{relative}: {exc}") from exc
        if not method_signature or implementation["components"] or implementation["products"]:
            raise MTParseError("Composite point/line classes require a methodSignature and no physical architecture")
        if authored_composition:
            from mt_descriptor import literal
            for frame in implementation['frames']:
                properties = frame['properties']
                if (literal(properties.get('translation'), [0, 0, 0]) != [0, 0, 0]
                        or literal(properties.get('rotation'), [0, 0, 0, 1]) != [0, 0, 0, 1]
                        or literal(properties.get('scale'), [1, 1, 1]) != [1, 1, 1]
                        or literal(properties.get('parent')) is not None):
                    raise MTParseError('Composition requires an identity local frame; express geometry through method inputs')
        from mt_method_ports import adapt_composite_outputs
        adapt_composite_outputs(implementation, method_signature)
        for method in record["methods"]:
            if method["operation"] == "compositePointLine":
                method["composite"] = implementation
                if declared_composite:
                    method['component_body']=implementation['body']
                if authored_composition:
                    method['mt_body'] = implementation['body']
    elif method_signature and method_signature['output'].get('internal') and not set(operations) <= {'solidBounds', 'booleanIntersectionParts', 'booleanDifferenceParts', 'mtCompute', 'scaleLength', 'collectionMap', 'collectionCount', 'addReal', 'multiplyReal', 'subtractInteger', 'divideInteger', 'scaleAngle', 'sine'}:
        raise MTParseError('Typed/multiple outputs require an authored composite or a supported typed runtime operation')
    if method_signature and method_signature['output'].get('internal'):
        for method in record['methods']:
            method['kg1_types'] = ['GeometricAssembly']
            method['outputs'] = [{**port, 'kg1_types': OUTPUT_TYPE_COMPATIBILITY.get(port['type'], [])} for port in method_signature['outputs']]
            method['runtime_output'] = {**method_signature['output'], 'kg1_types': ['GeometricAssembly']}
    if set(operations) & {'collectionMap', 'collectionCount'}:
        for method in record['methods']:
            method['generic'] = True
    return record


@lru_cache(maxsize=512)
def _cached_mt(path: Path, source_root: Path, modified_ns: int, size: int, project_stamp=None) -> dict[str, Any]:
    return parse_mt(path, source_root)


_CATALOGS: dict[Any, bytes] = {}


def compile_catalog(source_root: Path, *, source_overrides: dict[str, str] | None = None,
                    allowed_paths: set[str] | None = None) -> dict[str, Any]:
    """Compile the MT catalog, reusing the last result while no .mt file changed.

    The key holds every file's path, modification time and size plus the
    overrides and scope, so any edit, addition or removal recompiles. Callers
    receive a private copy and may annotate it.
    """
    import pickle
    source_root = source_root.resolve()
    files = sorted(source_root.rglob("*.mt"))
    stamps = []
    metadata_files = sorted((source_root / 'User Library').glob('*/.loom-project.json'))
    for path in [*files, *metadata_files]:
        try:
            stat = path.stat()
            stamps.append((path.as_posix(), stat.st_mtime_ns, stat.st_size))
        except OSError:
            stamps.append((path.as_posix(), None, None))
    key = (COMPILER_VERSION, str(source_root), tuple(stamps),
           tuple(sorted((source_overrides or {}).items())),
           None if allowed_paths is None else tuple(sorted(allowed_paths)))
    cached = _CATALOGS.get(key)
    if cached is None:
        cached = pickle.dumps(_compile_catalog(source_root, files, source_overrides, allowed_paths),
                              protocol=pickle.HIGHEST_PROTOCOL)
        if len(_CATALOGS) >= 8:
            _CATALOGS.pop(next(iter(_CATALOGS)))
        _CATALOGS[key] = cached
    return pickle.loads(cached)


def _compile_catalog(source_root: Path, files: list[Path], source_overrides: dict[str, str] | None,
                     allowed_paths: set[str] | None) -> dict[str, Any]:
    from mt_class_features import ClassResolver, uses_class_features
    from mt_source_document import read_source
    templates: list[dict[str, Any]] = []
    methods: list[dict[str, Any]] = []
    problems: list[str] = []
    resolver = None
    files = [path for path in files if allowed_paths is None or path.relative_to(source_root).as_posix() in allowed_paths]
    for path in files:
        try:
            override = (source_overrides or {}).get(path.relative_to(source_root).as_posix())
            source = read_source(path) if override is None else override
            if uses_class_features(source):
                if resolver is None:
                    resolver = ClassResolver(source_root, files, source_overrides)
                template = parse_mt(path, source_root, source=source, resolver=resolver)
            elif override is None:
                stat = path.stat()
                parts = path.relative_to(source_root).parts
                metadata = source_root / 'User Library' / parts[1] / '.loom-project.json' if len(parts) > 2 and parts[0] == 'User Library' else None
                stamp = metadata.stat() if metadata and metadata.is_file() else None
                project_stamp = (stamp.st_mtime_ns, stamp.st_size) if stamp else None
                template = deepcopy(_cached_mt(path, source_root, stat.st_mtime_ns, stat.st_size, project_stamp))
            else:
                template = parse_mt(path, source_root, source=override)
            templates.append(template)
            from mt_descriptor import qualified_name
            for method in template['methods']:
                method['qualified_class'] = qualified_name(source_root, path)
            methods.extend(template["methods"])
        except (OSError, UnicodeError, MTParseError) as exc:
            problems.append(str(exc))
    identities = {}
    symbols = {}
    project_roots = {}
    for template in templates:
        identities.setdefault((template['project_id'], template['class_id']), []).append(template)
        symbols.setdefault(template['qualified_class'], []).append(template)
        parts = Path(template['source_path']).parts
        if len(parts) > 2 and parts[0] == 'User Library':
            project_roots.setdefault(template['project_id'], set()).add(parts[1])
    invalid_paths = set()
    identity_problems = {}
    def reject_identity(paths, problem):
        problems.append(problem)
        invalid_paths.update(paths)
        for path in paths:
            identity_problems.setdefault(path, []).append(problem)
    for scope, folders in project_roots.items():
        if len(folders) > 1:
            reject_identity([t['source_path'] for t in templates if t['project_id'] == scope],
                            f'Duplicate MT project identity {scope}: ' + ', '.join(sorted(folders)))
    for key, matches in identities.items():
        if len(matches) > 1:
            paths = sorted(t['source_path'] for t in matches)
            reject_identity(paths, f'Duplicate MT class identity {key[0]}/{key[1]}: ' + ', '.join(paths))
    for name, matches in symbols.items():
        if len(matches) > 1:
            paths = sorted(t['source_path'] for t in matches)
            reject_identity(paths, f'Ambiguous qualified MT class {name}: ' + ', '.join(paths))
    # Conflicting durable identities must not reach last-wins recipe/cache maps.
    templates = [t for t in templates if t['source_path'] not in invalid_paths]
    methods = [m for m in methods if m['source_path'] not in invalid_paths]
    digest = hashlib.sha256(
        json.dumps(
            [COMPILER_VERSION, *[(item["project_id"], item["class_id"], item["source_path"], item["content_hash"]) for item in templates]],
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()
    result = {
        "source_root": str(source_root.resolve()),
        "content_hash": digest,
        "templates": templates,
        "methods": methods,
        "problems": problems,
        "identity_problems": identity_problems,
    }
    from mt_collection_components import collection_callable
    for method in methods:
        method['collection_callable'] = collection_callable(method, result)
    from mt_iteration import validate_iterations
    for method in methods:
        if method.get('class_features', {}).get('implements') and method.get('mt_body') is not None:
            try:
                validate_iterations(method, result, allow_incomplete=True, require_bound_outputs=True)
            except ValueError as exc:
                problems.append(f'{method["source_path"]}: {exc}')
                method['selectable'] = False
    return result
