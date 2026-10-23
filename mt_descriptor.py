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
    r'(?P<name>[A-Za-z_]\w*)|(?P<symbol>[{}\[\]().,;=+*/<>-])'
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
    if kind == "string":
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
        self.source = _without_comments(source)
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
                while self.peek() != "]":
                    items.append(self.expression())
                    if self.peek() != ",":
                        break
                    self.take(",")
                self.take("]")
                result = {"kind": "list", "items": items}
            elif value == "(":
                result = self.expression()
                self.take(")")
            elif value in {"+", "-"}:
                result = {"kind": "unary", "operator": value, "operand": self.expression(30)}
            else:
                self.fail(f"Expected a value, found '{value}'", token[2])
            while self.peek() == "[":
                self.take("[")
                index = self.expression()
                self.take("]")
                result = {"kind": "index", "object": result, "index": index}
            precedence = {"+": 10, "-": 10, "*": 20, "/": 20}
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
        class_name = reference(self.expression())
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
                  "method_bindings": [], "positions": {}, "conventions": {}, "constraints": [], "outputs": []}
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
                self.take("{")
                while self.peek() != "}":
                    self.take("parameter")
                    item = {"type": self.name(), "id": self.name()}
                    if self.peek() == "domain":
                        self.take("domain")
                        item["domain"] = self.expression()
                    self.take("default")
                    item["default"] = self.expression()
                    self.take(";")
                    result["parameters"].append(item)
                self.take("}")
            elif section == "engineering":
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
                        module, bindings, produces_object = self.module(allow_target=method_syntax, allow_body=unified)
                        if produces_object:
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
                    elif object_syntax and kind in {"output", "interface"}:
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
                    elif method_syntax and kind in {"arguments", "connections"}:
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
        if self.peek():
            self.fail("Unexpected content after MT declaration")
        if "geometry" in sections and ({"geometryObjects", "geometryMethods"} & sections):
            raise DescriptorError("Use one geometry block or the legacy split blocks, not both")
        if not ({"geometry", "geometryObjects"} & sections):
            raise DescriptorError("MT descriptor requires a geometry block")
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
        for key in ("parameters", "frames", "objects", "modules", "components", "methods", "relationships", "functions", "physical_relationships"):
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
    if parts and parts[0] in {"Standard Library", "User Library"}:
        parts = parts[1:]
    return ".".join(re.sub(r"^\d+", "", part) for part in parts)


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
