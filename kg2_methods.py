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

COMPILER_VERSION = "kg2-method-catalog-v9-typed-ports"


class MTParseError(ValueError):
    pass


def slug(value: str) -> str:
    candidate = re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")
    return candidate or "item"


def _without_comments(source: str) -> str:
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
                index += 1
            continue
        if char == "/" and nxt == "*":
            index += 2
            while index + 1 < len(source) and source[index:index + 2] != "*/":
                index += 1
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
    pattern = re.compile(
        r"\bparameter\s+(?P<type>[A-Za-z_]\w*)\s+(?P<name>[A-Za-z_]\w*)"
        r"(?P<body>[^;]*);"
    )
    rows: list[dict[str, Any]] = []
    for match in pattern.finditer(configuration):
        body = match.group("body")
        default_match = re.search(r"\bdefault\s+(.+?)(?=\s+annotation\b|$)", body.strip())
        rows.append({
            "name": match.group("name"),
            "type": match.group("type"),
            "default": default_match.group(1).strip() if default_match else None,
        })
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
    value_inputs: list[dict[str, Any]] = []
    for match in re.finditer(
        r"\bvalue\s+(?P<type>[A-Za-z_]\w*(?:<[A-Za-z_]\w*>)?)\s+(?P<name>[A-Za-z_]\w*)"
        r"(?:\s+source\s+(?P<source>[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*))?"
        r"(?P<optional>\s+optional)?\s*;",
        block,
    ):
        value_inputs.append({
            "name": match.group("name"),
            "type": match.group("type"),
            "source": match.group("source"),
            "optional": bool(match.group("optional")),
        })
    from mt_port_types import port_type, is_value_type
    outputs = []
    for kind, name, namespace, source in re.findall(
        r'\boutput\s+(\w+(?:<\w+>)?)\s+(\w+)(?:\s+source\s+(geometry|geometryObjects|configuration)\.([\w.]+))?\s*;', block
    ):
        try:
            shape = port_type(kind)
        except ValueError as exc:
            raise MTParseError(str(exc)) from exc
        outputs.append({"type": kind, "name": name, **shape,
            **({"source": source, "source_namespace": namespace} if source else {})})
    from mt_source_document import statements
    output_declarations = [row for row in statements(block) if re.match(r'\s*output\b', row)]
    if len(output_declarations) != len(outputs):
        raise MTParseError('Unsupported output declaration: expected output Type name [source geometry.object];')
    if not outputs:
        raise MTParseError("methodSignature must declare at least one output")
    if len({row['name'] for row in outputs}) != len(outputs):
        raise MTParseError("methodSignature output names must be unique")
    for port in value_inputs:
        try:
            port.update(port_type(port['type']))
        except ValueError as exc:
            raise MTParseError(str(exc)) from exc
    # Only the old geometry evaluator needs a carrier. Typed results never become objects.
    output = outputs[0] if len(outputs) == 1 and not is_value_type(outputs[0]['type']) and outputs[0].get('source', outputs[0]['name']) == outputs[0]['name'] else {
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


def parse_mt(path: Path, source_root: Path, *, source: str | None = None) -> dict[str, Any]:
    source = _without_comments(path.read_text(encoding="utf-8") if source is None else source)
    declaration = re.search(r"\bMT\s+([A-Za-z_]\w*)\s*\{", source)
    if not declaration:
        raise MTParseError(f"{path}: missing MT declaration")
    name = declaration.group(1)
    natural = _block(source, "naturalLanguage")
    from mt_source_document import geometry_program
    geometry = geometry_program(source)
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
        "content_hash": hashlib.sha256(source.encode("utf-8")).hexdigest(),
        "is_example": any(part.lower().endswith("examples") or "examples" in part.lower() for part in path.parts)
                      and not bool(re.search(r'\busage\s+Template\s*;', _block(source, 'descriptor') or '')),
        "method_signature": method_signature,
    }
    if not geometry:
        return record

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
    operations = re.findall(r"\boperation\s+([A-Za-z_]\w*)\s*;", geometry)
    from mt_port_types import NATIVE_CONTRACTS
    for operation in operations:
        if operation in NATIVE_CONTRACTS:
            inputs, results = NATIVE_CONTRACTS[operation]
            if (not method_signature or method_signature['geometry_inputs']
                    or {row['name']: row['type'] for row in method_signature['value_inputs']} != inputs
                    or any(results.get(row['name']) != row['type'] for row in method_signature['outputs'])):
                raise MTParseError(f'{name}: methodSignature does not match the {operation} runtime contract')
    if outputs and not operations:
        operations = ["composite"]
    for operation in operations:
        compatible = sorted({value for output in outputs for value in output["kg1_types"]})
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
            "selectable": not record["is_example"] and bool(outputs),
            "content_hash": record["content_hash"],
            "method_signature": method_signature,
        })
    if "compositePointLine" in operations:
        from mt_descriptor import parse_descriptor, DescriptorError
        try:
            implementation = parse_descriptor(source)
        except DescriptorError as exc:
            raise MTParseError(f"{relative}: {exc}") from exc
        if not method_signature or implementation["components"] or implementation["products"]:
            raise MTParseError("Composite point/line classes require a methodSignature and no physical architecture")
        from mt_method_ports import adapt_composite_outputs
        adapt_composite_outputs(implementation, method_signature)
        for method in record["methods"]:
            if method["operation"] == "compositePointLine":
                method["composite"] = implementation
    elif method_signature and method_signature['output'].get('internal') and not set(operations) <= {'linearStations', 'sortStations', 'stationPairs', 'circularSections', 'scaleLength'}:
        raise MTParseError('Typed/multiple outputs require an authored composite or a supported typed runtime operation')
    if method_signature and method_signature['output'].get('internal'):
        for method in record['methods']:
            method['kg1_types'] = ['GeometricAssembly']
            method['outputs'] = [{**port, 'kg1_types': OUTPUT_TYPE_COMPATIBILITY.get(port['type'], [])} for port in method_signature['outputs']]
            method['runtime_output'] = {**method_signature['output'], 'kg1_types': ['GeometricAssembly']}
    return record


@lru_cache(maxsize=512)
def _cached_mt(path: Path, source_root: Path, modified_ns: int, size: int) -> dict[str, Any]:
    return parse_mt(path, source_root)


def compile_catalog(source_root: Path, *, source_overrides: dict[str, str] | None = None,
                    allowed_paths: set[str] | None = None) -> dict[str, Any]:
    source_root = source_root.resolve()
    templates: list[dict[str, Any]] = []
    methods: list[dict[str, Any]] = []
    problems: list[str] = []
    for path in sorted(source_root.rglob("*.mt")):
        if allowed_paths is not None and path.relative_to(source_root).as_posix() not in allowed_paths:
            continue
        try:
            override = (source_overrides or {}).get(path.relative_to(source_root).as_posix())
            if override is None:
                stat = path.stat()
                template = deepcopy(_cached_mt(path, source_root, stat.st_mtime_ns, stat.st_size))
            else:
                template = parse_mt(path, source_root, source=override)
            if allowed_paths is not None:
                # Scoped tools must not confuse two classes with the same basename.
                parts=path.relative_to(source_root).with_suffix('').parts
                if parts and parts[0] in {'Standard Library','User Library'}:parts=parts[1:]
                namespace='.'.join(re.sub(r'^\d+','',part) for part in parts)
                for method in template['methods']:
                    method['id']=f'method_{slug(namespace)}_{slug(method["operation"])}'
            templates.append(template)
            methods.extend(template["methods"])
        except (OSError, UnicodeError, MTParseError) as exc:
            problems.append(str(exc))
    digest = hashlib.sha256(
        json.dumps(
            [COMPILER_VERSION, *[(item["source_path"], item["content_hash"]) for item in templates]],
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()
    return {
        "source_root": str(source_root.resolve()),
        "content_hash": digest,
        "templates": templates,
        "methods": methods,
        "problems": problems,
    }
