"""Lower generic MT facts and explicit realizations into the existing KG workflow."""

from __future__ import annotations

import copy
import functools
import math
import re
from pathlib import Path
from typing import Any

from mtstudio.language.kg1_contract import GEOMETRY_TYPES, validate_architecture, validate_component_geometry
from mtstudio.language.kg2_methods import OUTPUT_TYPE_COMPATIBILITY
from mtstudio.language.mt_descriptor import DescriptorError, literal, qualified_name, reference
from mtstudio.language.mt_composites import expand_composites
from mtstudio.language.mt_expressions import simplify_expression
from mtstudio.language.point_line_evaluator import (
    ANGLE_UNITS, LENGTH_UNITS, evaluate_expression, evaluate_point_line_recipe,
    expression_parameter_ids, method_operation, parameter_quantities,
)
from mtstudio.language.recipe_contract import seed_recipe, validate_recipe
from mtstudio.language.recipe_parameter_binding import normalize_recipe


def identifier(value: str) -> str:
    value = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", value)
    value = re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")
    return value if value and value[0].isalpha() else "object_" + value


def catalog_class(catalog: dict, method: dict) -> str:
    if 'specialized_class' in method:   # not dict.get(key, default): the default was worked out on every call
        return method['specialized_class']
    return _catalog_qualified(str(catalog['source_root']), method['source_path'])


@functools.lru_cache(maxsize=100_000)
def _catalog_qualified(root: str, source_path: str) -> str:   # asked ~90k times per library compile for a few hundred files
    return qualified_name(Path(root), Path(root) / source_path)


def number(value: float) -> str:
    if not math.isfinite(value):
        raise DescriptorError("Geometry values must be finite")
    return repr(float(value))


def combine(operator: str, left, right):
    if isinstance(left, list) or isinstance(right, list):
        if isinstance(left, list) and isinstance(right, list):
            if operator not in {"+", "-"} or len(left) != len(right):
                raise DescriptorError("Vector arithmetic requires equally sized vectors for addition/subtraction")
            return [combine(operator, a, b) for a, b in zip(left, right)]
        if operator == "*":
            return [combine(operator, a, right) for a in left] if isinstance(left, list) else [combine(operator, left, b) for b in right]
        if operator == "/" and isinstance(left, list):
            return [combine(operator, a, right) for a in left]
        raise DescriptorError("Unsupported scalar/vector operation")
    return simplify_expression(f"({left}) {operator} ({right})")


class Compiler:
    def __init__(self, descriptor: dict, catalog: dict, design_id: str, overrides: dict | None = None, *, allow_unresolved=False):
        self.descriptor, self.catalog, self.design_id = descriptor, catalog, design_id
        self.allow_unresolved = allow_unresolved
        self.objects = {item["id"]: item for item in descriptor["objects"]}
        self.method_targets = {item["target"].removeprefix("geometryObjects.") for item in descriptor["realizations"]}
        self.frames = {item["id"]: item for item in descriptor["frames"]}
        local_frames = [item["id"] for item in descriptor["frames"] if item.get("source_kind", "frame") == "frame"]
        for item in descriptor["objects"]:
            if item.get("source_kind") != "method_output":
                continue
            module = next((row for row in descriptor["methods"]
                           if row.get("target", "").removeprefix("geometryObjects.") == item["id"]), None)
            matches = [row for row in catalog.get("methods", []) if module and row.get("selectable")
                       and catalog_class(catalog, row) == module["class"]]
            if len(matches) != 1:
                raise DescriptorError(f"Unavailable or ambiguous method class for {item['id']}")
            output = (matches[0].get("method_signature") or {}).get("output", {}).get("type")
            compatible = OUTPUT_TYPE_COMPATIBILITY.get(output, [output])
            concrete = (output if output in GEOMETRY_TYPES else
                        'Spline' if output == 'SplineCurve' else
                        compatible[0] if len(compatible) == 1 else None)
            if concrete not in GEOMETRY_TYPES:
                raise DescriptorError(f"{item['id']}: method must declare one supported geometry output")
            if len(local_frames) != 1:
                raise DescriptorError(f"{item['id']}: module output requires one local frame")
            item["type"] = concrete
            item["properties"].update(frame={"kind": "ref", "path": [local_frames[0]]},
                                      origin={"kind": "ref", "path": ["Derived"]},
                                      state={"kind": "ref", "path": ["Resolved"]})
            if module.get("label") is not None:
                item["properties"]["label"] = module["label"]
        self.entities = {**self.objects, **self.frames}
        self.bindings: dict[tuple[str, str], dict] = {}
        self.method_bindings = {item["target"].removeprefix("geometryMethods."): item["expression"] for item in descriptor["method_bindings"]}
        self.method_input_stack = set()
        self.visiting: set[tuple[str, str]] = set()
        self.frame_stack: set[str] = set()
        self.cache: dict[tuple[str, str], Any] = {}
        self.source_path = descriptor.get("source_path", descriptor["name"] + ".mt")
        if not self.objects:
            raise DescriptorError("geometry must declare at least one object")
        conventions = descriptor["conventions"]
        if conventions.get("handedness", "Right") != "Right" or conventions.get("dimension", 3) != 3:
            raise DescriptorError("This iteration supports three-dimensional, right-handed geometry")
        if conventions.get("rotationFormat", "QuaternionXYZW") != "QuaternionXYZW":
            raise DescriptorError("Frame rotations must use QuaternionXYZW")
        if conventions.get("transformOrder", ["Translation", "Rotation", "Scale"]) != ["Translation", "Rotation", "Scale"]:
            raise DescriptorError("Frame transform order must be Translation, Rotation, Scale")
        if conventions.get("vectorConvention", "Column") != "Column":
            raise DescriptorError("Frame transforms require column vectors")
        owners = {literal(item["properties"].get("owner")) for item in descriptor["objects"]}
        owners.discard(None)
        candidates = [item for item in descriptor["components"] if "geometry" in item["properties"]]
        if len(candidates) > 1 or len(owners) > 1:
            raise DescriptorError("Import one geometry-bearing component per MT descriptor in this iteration")
        self.owner = candidates[0]["id"] if candidates else next(iter(owners), "geometry")
        if owners and owners != {self.owner}:
            raise DescriptorError("Object owner does not match the geometry-bearing component")
        self.component_id = identifier(self.owner)
        self.ids = {key: self.component_id + "_" + identifier(key) for key in self.entities}
        if len(set(self.ids.values())) != len(self.ids):
            raise DescriptorError("Object/frame names collide after canonical ID conversion")
        for binding in descriptor["bindings"]:
            key = self.property_key(binding["target"])
            if key in self.bindings:
                raise DescriptorError(f"Duplicate binding for {binding['target']}")
            self.bindings[key] = binding["expression"]
            self.entities[key[0]]["properties"][key[1]] = binding["expression"]
        self.parameter_ids = {item["id"]: self.component_id + "_" + identifier(item["id"]) for item in descriptor["parameters"]}
        if len(set(self.parameter_ids.values())) != len(self.parameter_ids):
            raise DescriptorError("Parameter names collide after canonical ID conversion")
        if set(self.parameter_ids.values()) & set(self.ids.values()):
            raise DescriptorError("Parameter and geometry identifiers must be distinct")
        self.parameters = []
        for item in descriptor["parameters"]:
            try:
                value, unit = self.parameter_default(item["default"], item["type"])
            except DescriptorError as exc:
                raise DescriptorError(f"parameter {item['id']}: {exc}") from exc
            parameter = {"id": self.parameter_ids[item["id"]], "label": self.label(item["id"]),
                         "type": item["type"], "default_value": value, "baseline_value": value,
                         "unit": unit, "provenance": "Imported", "value_state": "Given",
                         "parameter_role": "Driving",
                         "measurement_kind": {"Length": "Distance", "Angle": "Angle", "Integer": "Count", "Ratio": "Ratio"}.get(item["type"], "Scalar")}
            if item.get("domain"):
                domain = item["domain"]
                if domain["kind"] != "list" or len(domain["items"]) != 2:
                    raise DescriptorError("Parameter domain must contain minimum and maximum")
                low, low_unit = self.parameter_default(domain["items"][0], item["type"])
                high, high_unit = self.parameter_default(domain["items"][1], item["type"])
                # The bounds may be written in another unit of the same kind: an edit from the app writes the value in the
                # document's unit ("default 10000 mm") and leaves "domain [1 m, 40 m]", which was refused. Read them in the default's unit.
                table = LENGTH_UNITS if item["type"] == "Length" else ANGLE_UNITS if item["type"] == "Angle" else {}
                if low_unit != unit and low_unit in table and unit in table:
                    low, low_unit = low * table[low_unit] / table[unit], unit
                if high_unit != unit and high_unit in table and unit in table:
                    high, high_unit = high * table[high_unit] / table[unit], unit
                if low_unit != unit or high_unit != unit or low > high:
                    raise DescriptorError("Parameter domain must use matching units and ordered bounds")
                parameter.update(minimum=low, maximum=high)
            self.parameters.append(parameter)
        if overrides:
            unknown = set(overrides) - set(self.parameter_ids) - set(self.parameter_ids.values())
            if unknown:
                raise DescriptorError("Unknown parameter override: " + ", ".join(sorted(unknown)))
            overrides = {self.parameter_ids.get(key, key): value for key, value in overrides.items()}
        self.quantities = parameter_quantities(self.parameters, overrides)
        self.overrides = overrides

    @staticmethod
    def label(value: str) -> str:
        return re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", value).replace("_", " ").replace(".", " / ").strip().title()

    @staticmethod
    def parameter_default(expression: dict, kind: str) -> tuple[Any, str]:
        sign = 1
        if expression["kind"] == "unary":
            sign = -1 if expression["operator"] == "-" else 1
            expression = expression["operand"]
        if expression["kind"] != "number":
            raise DescriptorError("Parameter defaults must be numeric literals")
        value, unit = sign * expression["value"], expression.get("unit", "")
        if kind == "Length" and unit not in LENGTH_UNITS:
            raise DescriptorError("a Length needs a unit, for example " + f"{value:g} mm")
        if kind == "Angle" and unit not in ANGLE_UNITS:
            raise DescriptorError("an Angle needs a unit, for example " + f"{value:g} deg")
        if kind not in {"Length", "Angle", "Ratio", "Real", "Integer"}:
            raise DescriptorError(f"Unsupported descriptor parameter type {kind}")
        if kind not in {"Length", "Angle"} and unit:
            raise DescriptorError(f"{kind} has no unit, and the default is in {unit}")
        if not math.isfinite(value):
            raise DescriptorError("Parameter defaults must be finite")
        if kind == "Integer":
            if int(value) != value:
                raise DescriptorError(f"an Integer is a whole number, and the default is {value:g}")
            value = int(value)
        return value, unit

    def property_key(self, value: str) -> tuple[str, str]:
        value = value.removeprefix("geometryObjects.")
        for symbol in sorted(self.entities, key=len, reverse=True):
            if value.startswith(symbol + ".") and "." not in value[len(symbol) + 1:]:
                return symbol, value[len(symbol) + 1:]
        raise DescriptorError(f"Unknown object/frame property {value}")

    def field(self, symbol: str, property_name: str, default=None):
        key = symbol, property_name
        if key in self.cache:
            return self.cache[key]
        if key in self.visiting:
            raise DescriptorError(f"Cyclic geometry binding at {symbol}.{property_name}")
        expression = self.bindings.get(key, self.entities[symbol]["properties"].get(property_name))
        if expression is None:
            if default is None:
                raise DescriptorError(f"Missing geometry property {symbol}.{property_name}")
            return default
        self.visiting.add(key)
        try:
            dimension = "length" if property_name in {"coordinates", "translation", "samples", "xSize", "ySize", "depth"} else "scalar" if property_name in {"scale", "rotation", "direction"} else None
            if dimension:
                self.check_units(expression, dimension)
            result = self.expression(expression)
            self.cache[key] = result
            return result
        finally:
            self.visiting.remove(key)

    def check_units(self, expression: dict, dimension: str):
        def check(actual):
            if isinstance(actual, list):
                for item in actual:
                    check(item)
            elif actual not in {None, dimension}:
                raise DescriptorError(f"A {dimension} property cannot use {actual} units")
        check(self.expression_dimensions(expression))

    def output_reference(self, expression):
        if expression.get('kind') != 'ref':
            return None
        path = reference(expression).removeprefix('geometryObjects.')
        from mtstudio.language.mt_composites import method_class
        from mtstudio.language.mt_method_ports import public_outputs
        for module in self.descriptor['methods']:
            target = module.get('target', '').removeprefix('geometryObjects.') or next(
                row['target'].removeprefix('geometryObjects.') for row in self.descriptor['realizations'] if row['method'] == module['id'])
            if path.startswith(target + '.') and '.' not in path[len(target) + 1:]:
                port = next((row for row in public_outputs(method_class(self.catalog, module['class'])['method_signature'])
                             if row['name'] == path[len(target) + 1:]), None)
                if port:
                    return {'instance_id': identifier(module['id']), 'port_id': port['name'], 'type': port['type']}
        return None

    def expression_dimensions(self, expression: dict, visited: frozenset = frozenset()):
        from mtstudio.language.mt_port_types import is_value_type, dimension
        endpoint = self.output_reference(expression)
        if endpoint and is_value_type(endpoint['type']):
            return dimension(endpoint['type']) if not endpoint['type'].startswith('List<') else ['typed-list']
        kind = expression["kind"]
        if kind == "method_value":
            return {"Length": "length", "Angle": "angle", "PlaneSelection": "plane"}.get(expression["type"], "scalar")
        if kind == "number":
            unit = expression.get("unit")
            if not unit:
                return None
            if unit in LENGTH_UNITS:
                return "length"
            if unit in ANGLE_UNITS:
                return "angle"
            raise DescriptorError(f"Unsupported geometry unit {unit}")
        if kind == "list":
            return [self.expression_dimensions(item, visited) for item in expression["items"]]
        if kind == "ref":
            path = reference(expression)
            if path.startswith("configuration."):
                name = path.split(".", 1)[1]
                parameter = next((item for item in self.descriptor["parameters"] if item["id"] == name), None)
                if parameter is None:
                    raise DescriptorError(f"Unknown parameter {name}")
                return {"Length": "length", "Angle": "angle"}.get(parameter["type"], "scalar")
            key = self.property_key(path)
            if key in visited:
                raise DescriptorError(f"Cyclic geometry binding at {path}")
            value = self.bindings.get(key, self.entities[key[0]]["properties"].get(key[1]))
            if value is None:
                raise DescriptorError(f"Missing geometry property {path}")
            return self.expression_dimensions(value, visited | {key})
        if kind == "index":
            values = self.expression_dimensions(expression["object"], visited)
            index = literal(expression["index"])
            if (not isinstance(values, list) or type(index) not in {int, float}
                    or int(index) != index or not 0 <= index < len(values)
                    or expression["index"].get("unit")):
                raise DescriptorError("Invalid or out-of-range geometry sample/coordinate index")
            return values[int(index)]
        if kind == "unary":
            return self.expression_dimensions(expression["operand"], visited)
        if kind == "binary":
            if expression["operator"] in {"+", "-"}:   # a zero the compiler itself put in (the unused axis of planeCoordinates) takes the other side's unit
                for here, other in (("left", "right"), ("right", "left")):
                    if self.neutral_zero(expression[here]):
                        return self.expression_dimensions(expression[other], visited)
            return self.combine_dimensions(expression["operator"],
                self.expression_dimensions(expression["left"], visited),
                self.expression_dimensions(expression["right"], visited))
        if kind == "call":
            arguments = [self.expression_dimensions(item, visited) for item in expression["arguments"]]
            if expression["name"] in {"planeCoord", "planeComponent"} and arguments and arguments[0] == "plane":
                values = arguments[2:]
                if len(values) != (2 if expression["name"] == "planeCoord" else 3):
                    raise DescriptorError("Invalid plane expression")
                dimensions = {item for item in values if item is not None}
                if len(dimensions) > 1:
                    raise DescriptorError("Plane components require compatible dimensions")
                return next(iter(dimensions), None)
            if expression["name"] == "planeComponents" and len(arguments) == 2 and arguments[0] == "plane" and isinstance(arguments[1], list) and len(arguments[1]) == 3:
                # Plane ordering is selected at evaluation time; all three entries have one dimension.
                dimensions = {item for item in arguments[1] if item is not None}
                if len(dimensions) > 1:
                    raise DescriptorError("Plane components require compatible dimensions")
                return [next(iter(dimensions), None)] * 3
            if expression["name"] == "planeCoordinates" and len(arguments) == 3 and arguments[0] == "plane":
                dimension = self.combine_dimensions("+", arguments[1], arguments[2])
                return [dimension] * 3
            if expression["name"] == "midpoint" and len(arguments) == 2:
                return self.combine_dimensions("+", *arguments)
            if expression["name"] in {"sin", "cos", "tan"} and len(arguments) == 1:
                if isinstance(arguments[0], list) or arguments[0] not in {None, "angle"}:
                    raise DescriptorError(f"{expression['name']} requires an angle")
                return "scalar"
            raise DescriptorError(f"Unsupported descriptor expression function {expression['name']}")
        raise DescriptorError("Unsupported descriptor expression in a numeric property")

    @staticmethod
    def neutral_zero(expression: dict) -> bool:
        if expression.get("kind") == "index" and expression["object"].get("kind") == "list":
            index = literal(expression["index"])
            items = expression["object"]["items"]
            return type(index) in {int, float} and int(index) == index and 0 <= index < len(items) and bool(items[int(index)].get("neutral"))
        return bool(expression.get("neutral"))

    def combine_dimensions(self, operator: str, left, right):
        if isinstance(left, list) or isinstance(right, list):
            if isinstance(left, list) and isinstance(right, list):
                if operator not in {"+", "-"} or len(left) != len(right):
                    raise DescriptorError("Vector arithmetic requires equally sized vectors for addition/subtraction")
                return [self.combine_dimensions(operator, a, b) for a, b in zip(left, right)]
            if operator == "*":
                return [self.combine_dimensions(operator, a, right) for a in left] if isinstance(left, list) else [self.combine_dimensions(operator, left, b) for b in right]
            if operator == "/" and isinstance(left, list):
                return [self.combine_dimensions(operator, a, right) for a in left]
            raise DescriptorError("Unsupported scalar/vector operation")
        if operator in {"+", "-"}:
            # Same rule as mt_compute: a bare number is not a length or an angle, so `w + 5` is refused
            # (write `w + 5 mm`). Two bare numbers stay bare; the property they bind to decides.
            if (left or right) and left != right and {left, right} != {None, "scalar"}:
                raise DescriptorError("Cannot add geometry values with incompatible units: a length or angle needs a unit, for example 5 mm")
            return left or right
        if operator == "*":
            if left not in {None, "scalar"} and right not in {None, "scalar"}:
                raise DescriptorError("Geometry multiplication needs a dimensionless factor")
            return right if left in {None, "scalar"} else left
        if operator == "/":
            if right not in {None, "scalar", left}:
                raise DescriptorError("Geometry division has incompatible units")
            return "scalar" if right == left and right else left
        raise DescriptorError(f"Unsupported geometry operator {operator}")

    def expression(self, expression: dict):
        from mtstudio.language.mt_port_types import is_value_type
        endpoint = self.output_reference(expression)
        if endpoint and is_value_type(endpoint['type']):
            return f"result({endpoint['instance_id']}.{endpoint['port_id']})"
        kind = expression["kind"]
        if kind=='boolean':return expression['value']
        if kind == "method_value":
            return f"input({identifier(expression['method'])}.{expression['port']})"
        if kind == "number":
            unit = expression.get("unit", "")
            factor = LENGTH_UNITS.get(unit, ANGLE_UNITS.get(unit, 1))
            return number(expression["value"] * factor)
        if kind == "list":
            return [self.expression(item) for item in expression["items"]]
        if kind == "ref":
            path = reference(expression)
            if path.startswith("configuration."):
                name = path[len("configuration."):]
                if name not in self.parameter_ids:
                    raise DescriptorError(f"Unknown parameter {name}")
                return self.parameter_ids[name]
            symbol, field = self.property_key(path)
            return self.field(symbol, field)
        if kind == "index":
            sequence = self.expression(expression["object"])
            index = literal(expression["index"])
            if not isinstance(sequence, list) or not isinstance(index, (int, float)) or int(index) != index or not 0 <= index < len(sequence):
                raise DescriptorError("Invalid or out-of-range geometry sample/coordinate index")
            return sequence[int(index)]
        if kind == "unary":
            return combine("*", "-1.0", self.expression(expression["operand"])) if expression["operator"] == "-" else self.expression(expression["operand"])
        if kind == "binary":
            return combine(expression["operator"], self.expression(expression["left"]), self.expression(expression["right"]))
        if kind == "call":
            if expression["name"] in {"planeCoord", "planeComponent"}:
                plane = self.plane_input(expression["arguments"][0])
                values = [self.expression(item) for item in expression["arguments"][1:]]
                return f"{expression['name']}({identifier(plane['method'])}.{plane['port']}, {', '.join(values)})"
            if expression["name"] in {"planeCoordinates", "planeComponents"}:
                plane = self.plane_input(expression["arguments"][0])
                plane_ref = identifier(plane["method"]) + "." + plane["port"]
                values = [self.expression(item) for item in expression["arguments"][1:]]
                if expression["name"] == "planeComponents":
                    values = self.vector(values[0], 3, "planeComponents")
                elif len(values) != 2 or any(isinstance(item, list) for item in values):
                    raise DescriptorError("planeCoordinates requires two scalar values")
                function = "planeComponent" if expression["name"] == "planeComponents" else "planeCoord"
                return [f"{function}({plane_ref}, {axis}, {', '.join(values)})" for axis in range(3)]
            arguments = [self.expression(item) for item in expression["arguments"]]
            if expression["name"] == "midpoint" and len(arguments) == 2:
                return combine("/", combine("+", *arguments), "2.0")
            if expression["name"] in {"sin", "cos", "tan"} and len(arguments) == 1 and not isinstance(arguments[0], list):
                return f"{expression['name']}({arguments[0]})"
            raise DescriptorError(f"Unsupported descriptor expression function {expression['name']}")
        raise DescriptorError("Geometry expression must be numeric, a vector or a property reference")

    def plane_input(self, expression):
        if expression.get("kind") == "ref":
            key = self.property_key(reference(expression))
            expression = self.bindings.get(key, self.entities[key[0]]["properties"].get(key[1], {}))
        if expression.get("kind") != "method_value" or expression.get("type") != "PlaneSelection":
            raise DescriptorError("Plane functions require a composite plane input")
        return expression

    def numeric(self, value):
        if isinstance(value, list):
            return [self.numeric(item) for item in value]
        return evaluate_expression(value, self.quantities, lambda *_: (_ for _ in ()).throw(DescriptorError("Unresolved point reference")), expected_dimension=None, method_input=self.method_input)

    def method_input(self, method_id, port):
        from mtstudio.language.point_line_evaluator import Quantity, PLANE_AXES
        module = next((item for item in self.descriptor["methods"] if identifier(item["id"]) == method_id), None)
        if module is None:
            raise DescriptorError(f"Unknown composite method {method_id}")
        expression = self.method_bindings.get(module["id"] + "." + port)
        method = next((item for item in self.catalog["methods"] if item.get("composite") and catalog_class(self.catalog, item) == module["class"]), None)
        spec = next((item for item in (method or {}).get("method_signature", {}).get("value_inputs", []) if item["name"] == port), None)
        if not spec or expression is None:
            raise DescriptorError(f"Unknown composite input {method_id}.{port}")
        if spec["type"] == "PlaneSelection":
            value = literal(expression)
            if value not in PLANE_AXES:
                raise DescriptorError("Plane input must be XY, XZ or YZ")
            return value
        key = method_id, port
        if key in self.method_input_stack:
            raise DescriptorError("Cyclic composite input")
        self.method_input_stack.add(key)
        try:
            dimension = {"Length": "length", "Angle": "angle"}.get(spec["type"], "scalar")
            self.check_units(expression, dimension)
            return Quantity(self.numeric(self.expression(expression)), dimension)
        finally:
            self.method_input_stack.remove(key)

    def source_literal(self, expression):
        if expression and expression.get("kind") == "method_value":
            return self.method_input(identifier(expression["method"]), expression["port"])
        return literal(expression)

    @staticmethod
    def vector(value, size: int, owner: str):
        if not isinstance(value, list) or len(value) != size or any(isinstance(item, list) for item in value):
            raise DescriptorError(f"{owner} requires {size} scalar coordinates")
        return value

    def frame_transform(self, frame_id: str | None, coordinates: list[str], *, vector: bool = False) -> list[str]:
        if frame_id is None:
            return coordinates
        if frame_id not in self.frames:
            raise DescriptorError(f"Unknown coordinate frame {frame_id}")
        if frame_id in self.frame_stack:
            raise DescriptorError(f"Cyclic coordinate frame parent at {frame_id}")
        self.frame_stack.add(frame_id)
        try:
            frame = self.frames[frame_id]
            if frame["type"] != "CoordinateFrame":
                raise DescriptorError("Frames must have type CoordinateFrame")
            translation = ["0.0"] * 3 if vector else self.vector(self.field(frame_id, "translation", ["0.0"] * 3), 3, frame_id)
            scale = self.vector(self.field(frame_id, "scale", ["1.0"] * 3), 3, frame_id)
            rotation = self.vector(self.field(frame_id, "rotation", ["0.0", "0.0", "0.0", "1.0"]), 4, frame_id)
            try:
                x, y, z, w = [float(value) for value in rotation]
            except ValueError as exc:
                raise DescriptorError("Frame quaternion rotation is fixed in this iteration; use numeric XYZW values") from exc
            if abs(x*x + y*y + z*z + w*w - 1) > 1e-7:
                raise DescriptorError(f"{frame_id}: rotation must be a unit quaternion")
            matrix = [[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)],
                      [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)],
                      [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]]
            scaled = [combine("*", s, p) for s, p in zip(scale, coordinates)]
            result = []
            for axis in range(3):
                terms = [combine("*", number(factor), point) for factor, point in zip(matrix[axis], scaled) if abs(factor) > 1e-15]
                result.append(combine("+", translation[axis], " + ".join(f"({term})" for term in terms) or "0.0"))
            return self.frame_transform(literal(frame["properties"].get("parent")), result, vector=vector)
        finally:
            self.frame_stack.remove(frame_id)

    def world_point(self, symbol: str) -> list[str]:
        item = self.objects[symbol]
        coordinates = self.vector(self.field(symbol, "coordinates"), 3, symbol)
        return self.frame_transform(literal(item["properties"].get("frame")), coordinates)

    def coordinate_frame_id(self, symbol: str | None) -> str:
        return self.ids[symbol] if symbol is not None else "product_global"

    def object_reference(self, expression: dict, visited: frozenset[str] = frozenset()) -> str:
        name = reference(expression).removeprefix("geometryObjects.")
        if name in visited:
            raise DescriptorError(f"Cyclic geometry object reference at {name}")
        if name in self.objects:
            return name
        endpoint = self.output_reference(expression)
        if endpoint:
            module = next(row for row in self.descriptor['methods'] if identifier(row['id']) == endpoint['instance_id'])
            from mtstudio.language.mt_composites import method_class
            definition = method_class(self.catalog, module['class'])
            if (not definition['method_signature']['output'].get('internal')
                    and endpoint['port_id'] == definition['method_signature']['output']['name']):
                return module['target'].removeprefix('geometryObjects.')
        symbol, property_name = self.property_key(name)
        value = self.bindings.get((symbol, property_name), self.entities[symbol]["properties"].get(property_name))
        if value is None or value.get("kind") != "ref":
            raise DescriptorError(f"{name} must reference an existing geometry object")
        return self.object_reference(value, visited | {name})

    def architecture(self) -> dict:
        descriptor = self.descriptor
        if len(descriptor["products"]) > 1:
            raise DescriptorError("An MT descriptor can contain one physical product")
        product = descriptor["products"][0] if descriptor["products"] else {"id": "product", "properties": {}}
        components = descriptor["components"] or [{"id": self.owner, "properties": {}}]
        component_ids = {item["id"]: identifier(item["id"]) for item in components}
        if self.owner not in component_ids or len(set(component_ids.values())) != len(component_ids):
            raise DescriptorError("Invalid or colliding physical component identifiers")
        architecture = {"product": {"id": self.design_id,
                         "label": literal(product["properties"].get("label"), descriptor["name"]),
                         "role": descriptor["summary"] or "Source-described geometric product."},
                        "functions": [{"id": identifier(item["id"]), "label": literal(item["properties"].get("label"), self.label(item["id"]))}
                                      for item in descriptor.get("functions", [])], "components": [], "physical_relationships": []}
        for item in components:
            properties = item["properties"]
            component_id = component_ids[item["id"]]
            parent = literal(properties.get("parent"))
            if parent is not None and parent != product["id"] and parent not in component_ids:
                raise DescriptorError(f"Unknown physical parent {parent}")
            function_id = "describe_" + component_id
            label = literal(properties.get("label"), self.label(item["id"]))
            # The legacy architecture contract requires a function; geometry cannot establish one.
            functions = properties.get("functions")
            if functions is None:
                architecture["functions"].append({"id": function_id, "label": f"Unspecified function of {label}."})
                function_ids = [function_id]
            else:
                values = literal(functions)
                if not isinstance(values, list):
                    raise DescriptorError("Component functions must be a reference list")
                function_ids = [identifier(value) for value in values]
            architecture["components"].append({"id": component_id, "label": label,
                "role": literal(properties.get("role"), "Source-described component."),
                "quantity": literal(properties.get("quantity"), 1),
                "parent_id": component_ids.get(parent), "function_ids": function_ids, "provenance": "Imported"})
            if properties.get("sourceId"):
                architecture["components"][-1]["external_ref"] = {"source_id": literal(properties["sourceId"])}
            relation = literal(properties.get("parentRelation"))
            if relation and parent in component_ids:
                architecture["physical_relationships"].append({"id": component_id + "_parent_relation",
                    "source_component_id": component_id, "target_component_id": component_ids[parent],
                    "relationship_kind": relation, "role": "Source-described physical relationship.", "provenance": "Imported"})
        for item in descriptor.get("physical_relationships", []):
            properties = item["properties"]
            source, target = literal(properties.get("from")), literal(properties.get("to"))
            if source not in component_ids or target not in component_ids:
                raise DescriptorError("Physical relationships must reference declared components")
            architecture["physical_relationships"].append({"id": identifier(item["id"]),
                "source_component_id": component_ids[source], "target_component_id": component_ids[target],
                "relationship_kind": item["type"], "role": literal(properties.get("role"), "Source-described physical relationship."), "provenance": "Imported"})
        problems = validate_architecture(architecture)
        if problems:
            raise DescriptorError("; ".join(problems))
        return architecture

    def geometry(self) -> dict:
        geometry = {"geometry_mode": "SourceTopology", "component_id": self.component_id,
            "parameters": copy.deepcopy(self.parameters), "geometry_objects": [],
            "geometry_relations": [], "parameter_bindings": [], "coordinate_frames": [], "placements": [],
            "coordinate_frame": {"id": "product_global", "parent_frame_id": None,
                "handedness": "RightHanded", "axes": {"x": "X", "y": "Y", "z": "Z"}, "provenance": "Imported"},
            "source_refs": [{"source_type": "MT", "source_file": self.source_path,
                "source_id": self.descriptor["name"], "source_path": "geometry"}]}
        parameter_ids = set(self.parameter_ids.values())

        def relation(source: str, predicate: str, target: str, sequence: int | None = None):
            if target not in self.objects:
                raise DescriptorError(f"Unknown geometric relationship target {target}")
            geometry["geometry_relations"].append({"id": f"{self.ids[source]}_{identifier(predicate)}_{len(geometry['geometry_relations']) + 1}",
                "subject_id": self.ids[source], "predicate": predicate, "object_id": self.ids[target], "sequence_index": sequence, "provenance": "Imported"})

        for symbol, frame in self.frames.items():
            parent = literal(frame["properties"].get("parent"))
            if parent is not None and parent not in self.frames:
                raise DescriptorError(f"Unknown parent coordinate frame {parent}")
            self.frame_transform(symbol, ["0.0"] * 3)
            transform = {"translation": self.numeric(self.field(symbol, "translation", ["0.0"] * 3)),
                         "scaling": self.numeric(self.field(symbol, "scale", ["1.0"] * 3)),
                         "rotation_quaternion_xyzw": self.numeric(self.field(symbol, "rotation", ["0.0", "0.0", "0.0", "1.0"]))}
            transform["translation_expressions"] = self.field(symbol, "translation", ["0.0"] * 3)
            transform["scaling_expressions"] = self.field(symbol, "scale", ["1.0"] * 3)
            geometry["coordinate_frames"].append({"id": self.ids[symbol], "parent_frame_id": self.ids.get(parent),
                "handedness": "RightHanded", "axes": {"x": "X", "y": "Y", "z": "Z"},
                "transform_to_parent": transform, "provenance": "Imported"})
        for symbol, item in self.objects.items():
            if item["type"] not in GEOMETRY_TYPES:
                raise DescriptorError(f"Unknown generic geometry type {item['type']}")
            properties = item["properties"]
            frame = literal(properties.get("frame"))
            if frame is not None and frame not in self.frames:
                raise DescriptorError(f"Unknown coordinate frame {frame}")
            origin, state = literal(properties.get("origin"), "Provided"), literal(properties.get("state"), "Resolved")
            if origin not in {"Provided", "Derived"} or state not in {"Resolved", "Placeholder"}:
                raise DescriptorError(f"{symbol}: use Provided/Derived origin and Resolved/Placeholder state")
            definition = {"origin": origin, "state": state}
            definition["mt_symbol"] = symbol
            if item.get("source_kind") == "method_output":
                definition["local_frame_id"] = self.coordinate_frame_id(frame)
            row = {"id": self.ids[symbol], "type": item["type"], "label": literal(properties.get("label"), self.label(symbol)),
                "roles": ["SourceGeometry"], "concepts": ["Geometry." + item["type"]],
                "resolution_state": "Atomic" if item["type"] in {"Point", "Direction"} else "Placeholder",
                "provenance": "Derived" if origin == "Derived" else "Imported", "value_state": state,
                "frame_id": self.coordinate_frame_id(frame), "definition": definition}
            if properties.get("sourceId"):
                row["external_ref"] = {"source_id": literal(properties["sourceId"])}
            if item["type"] == "Point" and state == "Resolved":
                if "coordinates" in properties or (symbol, "coordinates") in self.bindings:
                    expressions = self.world_point(symbol)
                    row.update(coordinates=self.numeric(expressions), coordinate_expressions=dict(zip("xyz", expressions)), frame_id="product_global")
                    definition["local_frame_id"] = self.coordinate_frame_id(frame)
                    definition["local_coordinate_expressions"] = self.field(symbol, "coordinates")
                elif symbol not in self.method_targets:
                    raise DescriptorError(f"{symbol}: resolved Point needs provided coordinates or a producing method")
            if item["type"] == "Line" and state == "Resolved":
                endpoints = properties.get("endpoints")
                references = endpoints["items"] if endpoints and endpoints["kind"] == "list" else [properties.get("startPoint"), properties.get("endPoint")]
                if not any(value is not None for value in references) and symbol in self.method_targets:
                    pass
                else:
                    if len(references) != 2 or any(value is None for value in references):
                        raise DescriptorError(f"{symbol}: a line needs exactly two endpoint references")
                    start, end = [self.object_reference(value) for value in references]
                    if start == end or any(self.objects[value]["type"] != "Point" for value in (start, end)):
                        raise DescriptorError(f"{symbol}: endpoints must be distinct Point objects")
                    relation(symbol, "StartPoint", start)
                    relation(symbol, "EndPoint", end)
                    definition.update(start_point_id=self.ids[start], end_point_id=self.ids[end])
            if "profile" in properties:
                profile = self.object_reference(properties["profile"])
                if self.objects[profile]["type"] != "Profile":
                    raise DescriptorError(f"{symbol}: profile must reference a Profile object")
                relation(symbol, "DefinedBy", profile)
                definition["profile_id"] = self.ids[profile]
            if "anchorPoint" in properties:
                anchor = self.object_reference(properties["anchorPoint"])
                if self.objects[anchor]["type"] != "Point":
                    raise DescriptorError(f"{symbol}: anchorPoint must reference a Point object")
                relation(symbol, "References", anchor)
                definition["anchor_point_id"] = self.ids[anchor]
            if "profileFrame" in properties:
                placed_frame = literal(properties["profileFrame"])
                if placed_frame not in self.frames:
                    raise DescriptorError(f"{symbol}: unknown profile frame")
                definition["profile_frame_id"] = self.ids[placed_frame]
            if "members" in properties:
                members = properties["members"]
                if members["kind"] != "list":
                    raise DescriptorError("Assembly members must be an ordered reference list")
                for index, member in enumerate(members["items"], start=1):
                    relation(symbol, "OrderedMember", self.object_reference(member), index)
            numeric_fields = {"samples", "xSize", "ySize", "depth", "direction", "profileScale"}
            for field in numeric_fields:
                if field in properties or (symbol, field) in self.bindings:
                    expression = self.field(symbol, field)
                    definition[field] = self.numeric(expression)
                    if field != "samples":
                        definition.setdefault("expressions", {})[field] = expression
            for field in {"representation", "plane", "closure"}:
                if field in properties:
                    definition[field] = self.source_literal(properties[field])
            geometry["geometry_objects"].append(row)
            dependencies = set()
            for expression in row.get("coordinate_expressions", {}).values():
                dependencies.update(expression_parameter_ids(expression, parameter_ids))
            for expression in definition.get("expressions", {}).values():
                for value in expression if isinstance(expression, list) else [expression]:
                    dependencies.update(expression_parameter_ids(value, parameter_ids))
            for dependency in sorted(dependencies):
                geometry["parameter_bindings"].append({"id": dependency + "_drives_" + row["id"],
                    "parameter_id": dependency, "geometry_object_id": row["id"], "role": "MeasuredObject",
                    "sequence_index": None, "dependency_kind": "DrivesCoordinate", "provenance": "Derived"})
        for item in self.descriptor["relationships"]:
            properties = item["properties"]
            if item["type"] == "SectionConnectivity":
                relation(self.object_reference(properties["from"]), "References", self.object_reference(properties["to"]))
            elif item["type"] == "BoundaryOf":
                relation(self.object_reference(properties["region"]), "BoundedBy", self.object_reference(properties["boundary"]))
            elif item["type"] == "ReferenceFor":
                relation(self.object_reference(properties["reference"]), "References", self.object_reference(properties["target"]))
            elif item["type"] == "MirrorSymmetry":
                geometry.setdefault("symmetry", []).append({"type": "PlaneSymmetry",
                    "target_id": self.ids[self.object_reference(properties["target"])],
                    "frame_id": self.coordinate_frame_id(literal(properties.get("frame"))),
                    "plane_origin": self.numeric(self.expression(properties["planeOrigin"])),
                    "plane_normal": self.numeric(self.expression(properties["planeNormal"]))})
            else:
                raise DescriptorError(f"Unsupported geometric relationship {item['type']}")
        subjects = {item["subject_id"] for item in geometry["geometry_relations"] if item["predicate"] != "References"}
        for row in geometry["geometry_objects"]:
            if row["type"] not in {"Point", "Direction"} and row["id"] in subjects:
                row["resolution_state"] = "Decomposed"
        geometry["wireframe"] = {"component_id": self.component_id, "frame_id": "product_global", "unit": "m",
            "points": [{"id": item["id"], "label": item["label"], "coordinates": item["coordinates"]} for item in geometry["geometry_objects"] if "coordinates" in item],
            "edges": [{"id": item["id"], "source": item["definition"]["start_point_id"], "target": item["definition"]["end_point_id"]} for item in geometry["geometry_objects"] if item["type"] == "Line" and "start_point_id" in item["definition"]]}
        return geometry

    def recipe(self, geometry: dict, goal_revision_id: int) -> dict:
        recipe = seed_recipe("Component", self.component_id, goal_revision_id, int(self.catalog.get("catalog_revision_id", 0)), geometry)
        rows = {item["id"]: item for item in recipe["objects"]}
        realizations = {}
        for realization in self.descriptor["realizations"]:
            target = realization["target"].removeprefix("geometryObjects.")
            method = realization["method"]
            if target not in self.objects or method in realizations or target in realizations.values():
                raise DescriptorError("Each realization must have an existing target and a unique producing method")
            realizations[method] = target
        modules = {item["id"]: item for item in self.descriptor["methods"]}
        if set(realizations) != set(modules):
            raise DescriptorError("Each geometry method module needs exactly one realization")
        produced = set(realizations.values())
        class_outputs = {item["id"] for item in self.descriptor.get("outputs", [])} if self.descriptor.get("operations") else set()
        class_outputs.update(row.get('source', row['name']) for row in self.descriptor.get('method_signature', {}).get('outputs', []))
        for symbol, item in self.objects.items():
            origin = literal(item["properties"].get("origin"), "Provided")
            state = literal(item["properties"].get("state"), "Resolved")
            if origin == "Derived" and state == "Resolved" and symbol not in class_outputs and item["type"] != "GeometricAssembly" and symbol not in produced:
                raise DescriptorError(f"{symbol}: derived geometry needs a producing library method")
        bindings = {}
        for item in self.descriptor["method_bindings"]:
            key = item["target"].removeprefix("geometryMethods.")
            if key in bindings:
                raise DescriptorError(f"Duplicate method binding {key}")
            method, _, port = key.partition(".")
            if method not in modules or not port or "." in port:
                raise DescriptorError(f"Unknown method input {key}")
            bindings[key] = item["expression"]
        parameter_ids = set(self.parameter_ids.values())
        from mtstudio.language.mt_method_ports import public_outputs
        classes = {catalog_class(self.catalog, row): row for row in self.catalog['methods'] if row.get('selectable')}
        output_addresses = {}
        for producer_id, producer_target in realizations.items():
            contract = classes.get(modules[producer_id]['class'], {}).get('method_signature')
            if not contract:
                continue
            for port in public_outputs(contract):
                address = {'instance_id': identifier(producer_id), 'port_id': port['name']}
                output_addresses[producer_target + '.' + port['name']] = address
                if not contract['output'].get('internal') and port['name'] == contract['output']['name']:
                    output_addresses[producer_target] = address
        for method_id, module in modules.items():
            methods = [item for item in self.catalog.get("methods", []) if item.get("selectable")
                and catalog_class(self.catalog, item) == module["class"]]
            if len(methods) != 1:
                from mtstudio.language.mt_composites import near_class
                line = f"Line {module['line']}: " if module.get('line') else ''
                raise DescriptorError(f"{line}Unavailable or ambiguous method class {module['class']}{'' if methods else near_class(self.catalog, module['class'])}")
            method = methods[0]
            signature = method.get("method_signature") or {}
            target = realizations[method_id]
            row = rows[self.ids[target]]
            instance = {"id": identifier(method_id), "method_id": method["id"], "output_object_id": row["id"], "inputs": {}, "values": {}}
            if any(item["id"] == instance["id"] for item in recipe["methods"]):
                raise DescriptorError("Method instance names collide after canonical ID conversion")
            inputs = {item["name"] for item in signature.get("geometry_inputs", [])}
            values = {item["name"] for item in signature.get("value_inputs", [])}
            from mtstudio.language.mt_composites import check_binding_ports
            check_binding_ports(module, module["class"], inputs | values, signature)
            method_bindings = {key: value for key, value in bindings.items() if key.split(".")[0] == method_id}
            for port, source in signature.get("object_mapping", {}).items():
                key = method_id + "." + port
                if key in method_bindings:
                    continue
                property_name = source.split("[", 1)[0]
                if property_name not in self.objects[target]["properties"] and (target, property_name) not in self.bindings:
                    continue
                expression = {"kind": "ref", "path": ["geometryObjects", target, property_name]}
                for index in re.findall(r"\[(\d+)\]", source):
                    expression = {"kind": "index", "object": expression, "index": {"kind": "number", "value": float(index)}}
                method_bindings[key] = expression
            for key, expression in method_bindings.items():
                alias, port = key.split(".")
                if alias != method_id:
                    continue
                if port in inputs:
                    references = expression["items"] if expression["kind"] == "list" else [expression]
                    instance["inputs"][port] = [self.ids[self.object_reference(value)] for value in references]
                    endpoints = []
                    for value, object_id in zip(references, instance['inputs'][port]):
                        path = reference(value).removeprefix('geometryObjects.')
                        address = output_addresses.get(path)
                        endpoint = {**address, 'object_id': object_id} if address else None
                        endpoints.append(endpoint)
                    if any(endpoints):
                        instance.setdefault('input_port_bindings', {})[port] = endpoints
                elif port in values:
                    value_type = next(item["type"] for item in signature["value_inputs"] if item["name"] == port)
                    if value_type == "PlaneSelection":
                        from mtstudio.language.point_line_evaluator import PLANE_AXES
                        value = self.source_literal(expression)
                        if value not in PLANE_AXES:
                            raise DescriptorError("Plane input must be XY, XZ or YZ")
                        instance["values"][port] = value
                        continue
                    from mtstudio.language.mt_port_types import compatible
                    endpoint = self.output_reference(expression)
                    if endpoint:
                        if not compatible(endpoint['type'], value_type):
                            raise DescriptorError(f"{key}: {endpoint['type']} cannot bind to {value_type} (strict matching)")
                        instance.setdefault('value_port_bindings', {})[port] = {k: endpoint[k] for k in ('instance_id', 'port_id')}
                    elif expression.get('kind') == 'method_value':
                        if not compatible(expression['type'], value_type):
                            raise DescriptorError(f'{key}: incompatible composite input type')
                    elif value_type=='Boolean':
                        if expression.get('kind')!='boolean':raise DescriptorError(f'{key}: Boolean requires true or false or a typed output port')
                    elif value_type.startswith('List<'):
                        if expression.get('kind') != 'list':
                            raise DescriptorError(f"{key}: requires an ordered list or a compatible output port")
                        element = value_type[5:-1]
                        if element not in {'Length', 'Angle', 'Integer', 'Real', 'Ratio','Boolean'}:
                            raise DescriptorError(f"{key}: structured lists require a typed output port")
                        for item in expression['items']:
                            if element=='Boolean':
                                if item['kind']!='boolean':raise DescriptorError(f'{key}: Boolean list requires Boolean literals')
                            else:self.check_units(item, {'Length': 'length', 'Angle': 'angle'}.get(element, 'scalar'))
                    else:
                        self.check_units(expression, {"Length": "length", "Angle": "angle"}.get(value_type, "scalar"))
                    # A declared value input can receive an opaque geometry
                    # result too; do not reinterpret its public port as a
                    # numeric property or manufacture a legacy object.
                    value = f"result({endpoint['instance_id']}.{endpoint['port_id']})" if endpoint else self.expression(expression)
                    if isinstance(value, list) and not value_type.startswith('List<'):
                        raise DescriptorError(f"{key}: a method value port requires a scalar")
                    instance["values"][port] = value
                else:
                    from mtstudio.language.mt_place import is_place_port
                    if is_place_port(port):   # audit AS-014: a place is applied by the algorithm runtime (mt_compute), not in a components recipe
                        raise DescriptorError(f"{key}: a place binding is read in a steps body; place this part with a PlaceSolid here")
                    raise DescriptorError(f"Unknown method port {key}")
            if method_operation(method) == "pointXYZ":
                if set(instance["values"]) != {"x", "y", "z"}:
                    raise DescriptorError(f"{method_id}: PointXYZ requires x, y and z bindings")
                local = [instance["values"][axis] for axis in "xyz"]
                frame = literal(self.objects[target]["properties"].get("frame"))
                instance["values"] = dict(zip("xyz", self.frame_transform(frame, local)))
                source_row = next(item for item in geometry["geometry_objects"] if item["id"] == row["id"])
                if "coordinates" not in source_row or source_row["definition"]["origin"] == "Derived":
                    source_row["definition"].update(local_frame_id=self.coordinate_frame_id(frame), local_coordinate_expressions=local)
            elif method_operation(method) == "pointOffset":
                if set(instance["values"]) != {"dx", "dy", "dz"}:
                    raise DescriptorError(f"{method_id}: PointOffset requires dx, dy and dz inputs")
                frame = literal(self.objects[target]["properties"].get("frame"))
                delta = [instance["values"][port] for port in ("dx", "dy", "dz")]
                instance["values"] = dict(zip(("dx", "dy", "dz"), self.frame_transform(frame, delta, vector=True)))
            elif method_operation(method) == "planeThroughPointNormal":
                frame = literal(self.objects[target]["properties"].get("frame"))
                normal = [instance["values"][port] for port in ("nx", "ny", "nz")]
                instance["values"] = dict(zip(("nx", "ny", "nz"), self.frame_transform(frame, normal, vector=True)))
            if module.get("composite_parent"):
                instance["composite_parent"] = identifier(module["composite_parent"])
            for port, expression in instance["values"].items():
                expression = "[" + ", ".join(expression) + "]" if isinstance(expression, list) else expression
                dependencies = expression_parameter_ids(expression, parameter_ids)
                if dependencies:
                    recipe["value_bindings"].append({"id": instance["id"] + "_" + port + "_binding",
                        "parameter_id": dependencies[0], "parameter_ids": dependencies,
                        "method_instance_id": instance["id"], "value_port": port, "expression": expression,
                        "status": "Bound", "source": "MTDescriptor"})
            row.update(producer_method_instance_id=instance["id"], required=True, origin="Goal")
            recipe["methods"].append(instance)
        recipe["composites"] = []
        def export_expression(group, key, value):
            from mtstudio.language.mt_port_types import compatible
            from mtstudio.language.mt_method_ports import public_outputs
            from mtstudio.language.mt_composites import method_class
            module = modules[group['method']]
            spec = next(row for row in public_outputs(method_class(self.catalog, module['class'])['method_signature']) if row['name'] == key)
            endpoint = self.output_reference(value)
            actual = endpoint['type'] if endpoint else value.get('type') if value.get('kind') == 'method_value' else None
            if actual is None or not compatible(actual, spec['type']):
                raise DescriptorError(f"{group['method']}.{key}: incompatible declared output source ({actual} -> {spec['type']})")
            return self.expression(value)
        for group in self.descriptor.get("composites", []):
            checks = []
            for check in group["checks"]:
                row = {"kind": check["kind"], "expression": self.expression(check["expression"])}
                if check["kind"] == "range":
                    row.update(zip(("minimum", "maximum"), self.numeric(self.expression(check["bounds"]))))
                checks.append(row)
            parent = self.objects[group["target"]]
            recipe["composites"].append({"method_instance_id": identifier(group["method"]), "output_object_id": self.ids[group["target"]],
                "member_object_ids": [self.ids[item] for item in group["members"]],
                "member_method_ids": [identifier(item) for item in group["methods"]], "checks": checks,
                "member_frame_ids": [self.ids[item] for item in group.get('frames', [])],
                "explicit_method_ids": [identifier(item) for item in group["explicit_methods"]],
                "frame_id": self.coordinate_frame_id(literal(parent["properties"].get("frame"))),
                "mt_symbol": group["target"],
                "exposed_ports": {key: self.ids[value] for key, value in group.get('exposed_ports', {}).items()},
                "output_values": {key: export_expression(group, key, value) for key, value in group.get('output_values', {}).items()},
                "initial_methods": {identifier(item): copy.deepcopy(next(row for row in recipe["methods"] if row["id"] == identifier(item))) for item in group["methods"]}})
        for row in recipe["objects"]:
            if not row.get("producer_method_instance_id"):
                row.update(required=False, origin="Existing")
            source = next(item for item in geometry["geometry_objects"] if item["id"] == row["id"])
            for key in ("coordinates", "coordinate_expressions", "frame_id"):
                if key in source:
                    row[key] = copy.deepcopy(source[key])
        recipe["source_seed"] = {"source": "MTDescriptor", "mode": "PointLineWireframe",
            "point_object_ids": [item["id"] for item in recipe["objects"] if item["type"] == "Point"],
            "line_object_ids": [item["id"] for item in recipe["objects"] if item["type"] == "Line"],
            "source_line_object_ids": [item["id"] for item in recipe["objects"] if item["type"] == "Line"],
            "recipe_line_object_ids": [], "omitted_geometry_types": []}
        recipe = normalize_recipe(recipe, geometry)
        problems = validate_recipe(recipe, self.catalog, complete=not self.allow_unresolved)
        if problems:
            raise DescriptorError("; ".join(problems))
        return recipe

    def enrich_geometry(self, geometry: dict, recipe: dict, wireframe: dict, planes: list[dict] | None = None):
        rows = {item["id"]: item for item in geometry["geometry_objects"]}
        producers = {item["output_object_id"]: item for item in recipe["methods"]}
        catalog_methods = {item["id"]: item for item in self.catalog["methods"]}
        for point in wireframe["points"]:
            if point["id"] not in rows:
                continue
            row = rows[point["id"]]
            producer = producers.get(row["id"])
            if not producer or ("coordinates" in row and row["definition"]["origin"] == "Provided"):
                continue
            expressions = copy.deepcopy(producer["values"])
            if "referencePoint" in producer["inputs"]:
                reference_id = producer["inputs"]["referencePoint"][0]
                expressions = {axis: f"coord({reference_id}.{axis}) + ({producer['values'][port]})"
                               for axis, port in zip("xyz", ("dx", "dy", "dz"))}
                geometry["geometry_relations"].append({"id": row["id"] + "_reference_point",
                    "subject_id": row["id"], "predicate": "References", "object_id": reference_id, "provenance": "Derived"})
            row.update(coordinates=point["coordinates"], coordinate_expressions=expressions,
                       frame_id="product_global", value_state="Resolved", provenance="Derived")
            row["definition"].update(state="Resolved", evaluated_by_method=producer["id"])
            if method_operation(catalog_methods[producer["method_id"]]) == "lineEndpoint":
                geometry["geometry_relations"].append({"id": row["id"] + "_source_line",
                    "subject_id": row["id"], "predicate": "References",
                    "object_id": producer["inputs"]["line"][0], "provenance": "Derived"})
            dependencies = {identifier for value in producer["values"].values()
                            for identifier in expression_parameter_ids(value, set(self.parameter_ids.values()))}
            existing = {(item["parameter_id"], item["geometry_object_id"]) for item in geometry["parameter_bindings"]}
            for dependency in sorted(dependencies):
                if (dependency, row["id"]) not in existing:
                    geometry["parameter_bindings"].append({"id": dependency + "_drives_" + row["id"],
                        "parameter_id": dependency, "geometry_object_id": row["id"], "role": "MeasuredObject",
                        "dependency_kind": "DrivesCoordinate", "provenance": "Derived"})
        for edge in wireframe["edges"]:
            if edge['id'] not in rows:continue  # Generated MT list members remain derived wireframe results.
            row = rows[edge["id"]]
            producer = producers[row["id"]]
            if "start_point_id" in row["definition"] and row["definition"]["origin"] == "Provided":
                continue
            geometry["geometry_relations"] = [item for item in geometry["geometry_relations"]
                if item["subject_id"] != row["id"] or item["predicate"] not in {"StartPoint", "EndPoint"}]
            for predicate, target in (("StartPoint", edge["source"]), ("EndPoint", edge["target"])):
                geometry["geometry_relations"].append({"id": row["id"] + "_" + identifier(predicate),
                    "subject_id": row["id"], "predicate": predicate, "object_id": target, "provenance": "Derived"})
            row.update(resolution_state="Decomposed", value_state="Resolved", provenance="Derived")
            row["definition"].update(state="Resolved", evaluated_by_method=producer["id"],
                start_point_id=edge["source"], end_point_id=edge["target"])
            if method_operation(catalog_methods[producer["method_id"]]) == "angleNormalLine":
                for predicate, port in (("References", "referenceLine"), ("SupportedBy", "referencePlane")):
                    geometry["geometry_relations"].append({"id": row["id"] + "_" + identifier(predicate) + "_" + identifier(port),
                        "subject_id": row["id"], "predicate": predicate,
                        "object_id": producer["inputs"][port][0], "provenance": "Derived"})
        for item in planes or []:
            row = rows[item["id"]]
            row.update(value_state="Resolved", provenance="Derived")
            row["definition"].update(state="Resolved", origin_point=item["origin"], normal=item["normal"])
            producer = producers[item["id"]]
            geometry["geometry_relations"].append({"id": row["id"] + "_anchor_point",
                "subject_id": row["id"], "predicate": "References",
                "object_id": producer["inputs"]["point"][0], "provenance": "Derived"})
        for producer in recipe["methods"]:
            if method_operation(catalog_methods[producer["method_id"]]) != "groupGeometry":
                continue
            row = rows[producer["output_object_id"]]
            row.update(resolution_state="Decomposed", value_state="Resolved", provenance="Derived")
            row["definition"].update(state="Resolved", evaluated_by_method=producer["id"])
            geometry["geometry_relations"] = [relation for relation in geometry["geometry_relations"]
                if relation["subject_id"] != row["id"] or relation["predicate"] != "OrderedMember"]
            for sequence, member_id in enumerate(producer["inputs"]["members"], start=1):
                geometry["geometry_relations"].append({"id": row["id"] + "_member_" + str(sequence),
                    "subject_id": row["id"], "predicate": "OrderedMember", "object_id": member_id,
                    "sequence_index": sequence, "provenance": "Derived"})
        geometry["wireframe"] = copy.deepcopy(wireframe)
        for item in recipe["objects"]:
            for key in ("coordinates", "coordinate_expressions", "frame_id"):
                if key in rows[item["id"]]:
                    item[key] = copy.deepcopy(rows[item["id"]][key])


def compile_descriptor(descriptor: dict, catalog: dict, *, design_id: str | None = None,
                       goal_revision_id: int = 0, parameter_values: dict | None = None, allow_unresolved=False) -> dict:
    descriptor = copy.deepcopy(descriptor)
    if descriptor.get('declarative_objects') and not descriptor['frames']:
        # The legacy geometry IR needs a frame identifier. Canonical record
        # compositions use identity coordinates unless a caller supplies a frame;
        # this derived carrier is not an authored component or modelling law.
        names={item['id'] for item in descriptor['objects']};name='localFrame'
        while name in names:name+='_'
        descriptor['frames'].append({'id':name,'type':'CoordinateFrame','source_kind':'frame','properties':{}})
    signature = descriptor.get('method_signature') or {}
    formals = {row['name']: row.get('source') for row in signature.get('value_inputs', [])}
    if allow_unresolved:
        from mtstudio.language.mt_collection_components import declare_formal_inputs
        formals.update(declare_formal_inputs(descriptor, catalog))
    def bind_formals(node):
        if isinstance(node, list): return [bind_formals(item) for item in node]
        if not isinstance(node, dict): return node
        if node.get('kind') == 'ref' and node['path'][:1] == ['inputs']:
            name = '.'.join(node['path'][1:])
            source = formals.get(name)
            if not source:
                raise DescriptorError(f'Input {name} needs a configuration source for standalone authoring')
            return {'kind': 'ref', 'path': source.split('.')}
        return {key: bind_formals(value) for key, value in node.items()}
    descriptor['method_bindings'] = bind_formals(descriptor['method_bindings'])
    if any(frame.get("source_kind") == "placement" for frame in descriptor["frames"]):
        raise DescriptorError("Authored placements are no longer supported; use method inputs")
    descriptor = expand_composites(descriptor, catalog)
    compiler = Compiler(descriptor, catalog, design_id or identifier(descriptor["name"]), parameter_values, allow_unresolved=allow_unresolved)
    architecture, geometry = compiler.architecture(), compiler.geometry()
    component = next(item for item in architecture["components"] if item["id"] == compiler.component_id)
    recipe = compiler.recipe(geometry, goal_revision_id)
    evaluation_warnings = []
    try:
        evaluation = evaluate_point_line_recipe(geometry, recipe, catalog, compiler.overrides) if recipe["methods"] else {"wireframe": geometry["wireframe"]}
        wireframe = evaluation["wireframe"]; evaluation_warnings = evaluation.get("warnings", [])
    except ValueError as exc:
        if not allow_unresolved: raise
        evaluation = {}
        wireframe = {"points": [], "edges": [], "unit": "m", "component_id": geometry["component_id"]}
        evaluation_warnings = ["Unresolved class inputs: " + str(exc)]
    if recipe["methods"]:
        compiler.enrich_geometry(geometry, recipe, wireframe, evaluation.get("planes", []))
    problems = validate_component_geometry(geometry, component, architecture)
    if problems:
        raise DescriptorError("; ".join(problems))
    composite_outputs = {item["output_object_id"] for item in recipe.get("composites", [])}
    catalog_methods = {item["id"]: item for item in catalog.get("methods", [])}
    evaluated_planes = {item["output_object_id"] for item in recipe["methods"]
                        if method_operation(catalog_methods[item["method_id"]]) == "planeThroughPointNormal"}
    evaluated_groups = {item["output_object_id"] for item in recipe["methods"]
                        if method_operation(catalog_methods[item["method_id"]]) == "groupGeometry"}
    evaluated_surfaces = {item['id'] for item in wireframe.get('meshes', [])}
    evaluated_curves = {item['id'] for item in wireframe.get('curves', [])}
    represented_profiles = set(evaluation.get('represented_profiles', []))
    value_carriers = {item['output_object_id'] for item in recipe['methods'] if catalog_methods[item['method_id']].get('method_signature', {}).get('output', {}).get('internal')}
    described_types = sorted({item["type"] for item in geometry["geometry_objects"] if item["type"] not in {"Point", "Line"}
                              and item["id"] not in composite_outputs | evaluated_planes | evaluated_groups | evaluated_curves | represented_profiles | evaluated_surfaces | value_carriers})
    warnings = evaluation_warnings + (["Descriptive only: " + ", ".join(described_types)] if described_types else [])
    if geometry.get("symmetry"):
        warnings.append("Symmetry is retained as a geometric fact; the preview shows the authored side only.")
    objects = [{"name": source["id"], "id": compiler.ids[source["id"]], "type": source["type"],
                "origin": literal(source["properties"].get("origin"), "Provided"),
                "state": literal(source["properties"].get("state"), "Resolved"),
                "frame": literal(source["properties"].get("frame")),
                "method": next((item["method"] for item in descriptor["realizations"] if item["target"].removeprefix("geometryObjects.") == source["id"]), None)} for source in descriptor["objects"]]
    return {"name": descriptor["name"], "metadata": descriptor["metadata"], "summary": descriptor["summary"],
            "source_path": compiler.source_path, "objects": objects, "frames": geometry["coordinate_frames"], "placements": geometry["placements"],
            "methods": [{**module, "target": next(item["target"].removeprefix("geometryObjects.") for item in descriptor["realizations"] if item["method"] == module["id"])} for module in descriptor["methods"]],
            "architecture": architecture, "geometry": geometry, "recipe": recipe,
            "wireframe": wireframe, "warnings": warnings}
