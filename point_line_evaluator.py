"""Evaluate a small, unit-aware point/line recipe without executing CAD code."""

from __future__ import annotations

import ast
import math
from dataclasses import dataclass
from typing import Any, Callable


LENGTH_UNITS = {"m": 1.0, "mm": 0.001, "cm": 0.01, "ft": 0.3048, "in": 0.0254}
ANGLE_UNITS = {"rad": 1.0, "deg": math.pi / 180.0}
FUNCTIONS = {"sin", "cos", "tan", "anchor", "coord", "input", "planeCoord", "planeComponent"}
PLANE_AXES = {"XY": (0, 1, 2), "XZ": (0, 2, 1), "YZ": (1, 2, 0)}


class EvaluationError(ValueError):
    pass


def method_operation(method: dict) -> str | None:
    operation = method.get("operation")
    if operation:
        return operation
    return {"PointXYZ": "pointXYZ", "TwoPointLine": "lineBetweenPoints"}.get(method.get("mt_name"))


@dataclass(frozen=True)
class Quantity:
    value: float
    dimension: str | None = None


def expression_parameter_ids(expression: str, parameter_ids: set[str]) -> list[str]:
    try:
        tree = ast.parse(str(expression), mode="eval")
    except SyntaxError as exc:
        raise EvaluationError(f"Invalid coordinate expression: {expression}") from exc
    return sorted({node.id for node in ast.walk(tree) if isinstance(node, ast.Name)
                   and node.id in parameter_ids})


def parameter_quantities(parameters: list[dict], overrides: dict | None = None) -> dict[str, Quantity]:
    overrides = overrides or {}
    known = {item["id"] for item in parameters}
    if set(overrides) - known:
        raise EvaluationError("Unknown parameter: " + ", ".join(sorted(set(overrides) - known)))
    result = {}
    for parameter in parameters:
        identifier = parameter["id"]
        value = overrides.get(identifier, parameter.get("default_value"))
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise EvaluationError(f"{identifier}: value must be a finite number")
        if parameter.get("editable") is False and value != parameter.get("default_value"):
            raise EvaluationError(f"{identifier}: topology is fixed in this preview")
        if value < parameter.get("minimum", -math.inf) or value > parameter.get("maximum", math.inf):
            raise EvaluationError(f"{identifier}: value is outside its allowed range")
        kind = parameter.get("type")
        unit = parameter.get("unit", "")
        if kind == "Length":
            if unit not in LENGTH_UNITS:
                raise EvaluationError(f"{identifier}: unsupported length unit {unit}")
            result[identifier] = Quantity(float(value) * LENGTH_UNITS[unit], "length")
        elif kind == "Angle":
            if unit not in ANGLE_UNITS:
                raise EvaluationError(f"{identifier}: unsupported angle unit {unit}")
            result[identifier] = Quantity(float(value) * ANGLE_UNITS[unit], "angle")
        elif kind in {"Integer", "Ratio", "Real"}:
            if kind == "Integer" and int(value) != value:
                raise EvaluationError(f"{identifier}: value must be an integer")
            result[identifier] = Quantity(float(value), "scalar")
        else:
            raise EvaluationError(f"{identifier}: unsupported numeric parameter type {kind}")
    return result


def evaluate_expression(
    expression: str | float, parameters: dict[str, Quantity],
    point_coordinate: Callable[[str, str, bool], float],
    *, expected_dimension: str | None = "length",
    method_input: Callable[[str, str], Quantity | str] | None = None,
) -> float:
    try:
        tree = ast.parse(str(expression), mode="eval")
    except SyntaxError as exc:
        raise EvaluationError(f"Invalid coordinate expression: {expression}") from exc
    if sum(1 for _ in ast.walk(tree)) > 400:
        raise EvaluationError("Coordinate expression is too complex")

    def visit(node: ast.AST) -> Quantity:
        if isinstance(node, ast.Constant) and type(node.value) in {int, float}:
            return Quantity(float(node.value))
        if isinstance(node, ast.Name) and node.id in parameters:
            return parameters[node.id]
        if isinstance(node, ast.Name):
            raise EvaluationError(f"Unknown coordinate parameter: {node.id}")
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            item = visit(node.operand)
            return Quantity(item.value * (-1 if isinstance(node.op, ast.USub) else 1), item.dimension)
        if isinstance(node, ast.BinOp):
            left, right = visit(node.left), visit(node.right)
            if isinstance(node.op, (ast.Add, ast.Sub)):
                if left.dimension and right.dimension and left.dimension != right.dimension:
                    raise EvaluationError("Cannot add coordinates with incompatible units")
                return Quantity(left.value + (right.value if isinstance(node.op, ast.Add) else -right.value),
                                left.dimension or right.dimension)
            if isinstance(node.op, ast.Mult):
                if left.dimension not in {None, "scalar"} and right.dimension not in {None, "scalar"}:
                    raise EvaluationError("Coordinate multiplication needs a dimensionless factor")
                dimension = right.dimension if left.dimension in {None, "scalar"} else left.dimension
                return Quantity(left.value * right.value, dimension)
            if isinstance(node.op, ast.Div):
                if right.value == 0:
                    raise EvaluationError("Division by zero in coordinate expression")
                if right.dimension not in {None, "scalar", left.dimension}:
                    raise EvaluationError("Coordinate division has incompatible units")
                dimension = "scalar" if right.dimension == left.dimension and right.dimension else left.dimension
                return Quantity(left.value / right.value, dimension)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords:
            name = node.func.id
            if name in {"planeCoord", "planeComponent"} and method_input:
                if len(node.args) != (4 if name == "planeCoord" else 5):
                    raise EvaluationError("Invalid plane expression")
                plane_ref = node.args[0]
                if not isinstance(plane_ref, ast.Attribute) or not isinstance(plane_ref.value, ast.Name):
                    raise EvaluationError("Plane selection must reference a composite input")
                plane = method_input(plane_ref.value.id, plane_ref.attr)
                if plane not in PLANE_AXES:
                    raise EvaluationError("Plane input must be XY, XZ or YZ")
                index = visit(node.args[1])
                if index.dimension or index.value not in {0, 1, 2}:
                    raise EvaluationError("Plane component index must be 0, 1 or 2")
                values = [visit(item) for item in node.args[2:]]
                axes = PLANE_AXES[plane]
                if name == "planeComponent":
                    return values[axes[int(index.value)]]
                return values[0] if int(index.value) == axes[0] else values[1] if int(index.value) == axes[1] else Quantity(0, values[0].dimension)
            if len(node.args) != 1:
                raise EvaluationError("Unsupported coordinate function arguments")
            argument = node.args[0]
            if name == "input" and method_input and isinstance(argument, ast.Attribute) and isinstance(argument.value, ast.Name):
                value = method_input(argument.value.id, argument.attr)
                if not isinstance(value, Quantity):
                    raise EvaluationError("Numeric expressions require a numeric method input")
                return value
            if name in {"anchor", "coord"} and isinstance(argument, ast.Attribute) and isinstance(argument.value, ast.Name):
                if argument.attr not in {"x", "y", "z"}:
                    raise EvaluationError("Point coordinates must use x, y, or z")
                return Quantity(point_coordinate(argument.value.id, argument.attr, name == "anchor"), "length")
            if name in {"sin", "cos", "tan"}:
                angle = visit(argument)
                if angle.dimension not in {None, "angle"}:
                    raise EvaluationError(f"{name} requires an angle")
                return Quantity(getattr(math, name)(angle.value), "scalar")
        raise EvaluationError("Unsupported coordinate expression: " + str(expression))

    try:
        result = visit(tree.body)
    except (OverflowError, RecursionError) as exc:
        raise EvaluationError("Coordinate expression exceeds numeric limits") from exc
    if expected_dimension is not None and result.dimension not in {None, expected_dimension}:
        raise EvaluationError("Point coordinate must have length units")
    if not math.isfinite(result.value):
        raise EvaluationError("Point coordinate must be finite")
    return result.value


def evaluate_point_line_recipe(
    geometry: dict[str, Any], recipe: dict[str, Any], catalog: dict[str, Any],
    overrides: dict | None = None,
) -> dict[str, Any]:
    """Resolve recipe points, then lines; the stored source geometry is untouched."""
    parameters = parameter_quantities(geometry.get("parameters", []), overrides)
    baseline = {item["id"]: item for item in (geometry.get("wireframe") or {}).get("points", [])}
    baseline.update({item["id"]: item for item in geometry.get("geometry_objects", []) if item.get("type") == "Point"})
    objects = {item["id"]: item for item in recipe.get("objects", [])}
    methods = {item["id"]: item for item in recipe.get("methods", [])}
    catalog_methods = {item["id"]: item for item in catalog.get("methods", [])}
    bindings = {(item["method_instance_id"], item["value_port"]): item
                for item in recipe.get("value_bindings", [])}
    resolved: dict[str, list[float]] = {}
    visiting: set[str] = set()
    input_stack: set[tuple[str, str]] = set()

    def method_input(identifier: str, port: str):
        key = identifier, port
        if key in input_stack:
            raise EvaluationError(f"Cyclic composite input at {identifier}.{port}")
        instance = methods.get(identifier)
        catalog_method = catalog_methods.get((instance or {}).get("method_id"), {})
        if not instance or not catalog_method.get("composite"):
            raise EvaluationError(f"Unknown composite input {identifier}.{port}")
        spec = next((item for item in catalog_method["method_signature"]["value_inputs"] if item["name"] == port), None)
        if not spec or port not in instance.get("values", {}):
            raise EvaluationError(f"Unresolved composite input {identifier}.{port}")
        binding = bindings.get(key)
        expression = binding["expression"] if binding else instance["values"][port]
        if spec["type"] == "PlaneSelection":
            if expression not in PLANE_AXES:
                raise EvaluationError("Plane input must be XY, XZ or YZ")
            return expression
        input_stack.add(key)
        try:
            dimension = {"Length": "length", "Angle": "angle"}.get(spec["type"], "scalar")
            value = evaluate_expression(expression, parameters, coordinate, expected_dimension=dimension, method_input=method_input)
            return Quantity(value, dimension)
        finally:
            input_stack.remove(key)

    def source_coordinates(identifier: str, anchored: bool = False) -> list[float]:
        item = baseline.get(identifier, {})
        if not anchored and (item.get("definition") or {}).get("evaluated_by_method"):
            raise EvaluationError(f"{identifier}: derived coordinates require an active producing method")
        values = item.get("baseline_coordinates", item.get("coordinates")) if anchored else item.get("coordinates")
        if not isinstance(values, list) or len(values) != 3 or any(type(value) not in {int, float} or not math.isfinite(value) for value in values):
            raise EvaluationError(f"{identifier}: no resolved source coordinates")
        return list(values)

    def coordinate(identifier: str, axis: str, anchored: bool) -> float:
        return (source_coordinates(identifier, True) if anchored else point(identifier))["xyz".index(axis)]

    def point(identifier: str) -> list[float]:
        if identifier in resolved:
            return resolved[identifier]
        if identifier in visiting:
            raise EvaluationError(f"Cyclic point dependency at {identifier}")
        item = objects.get(identifier)
        if item is None or item.get("type") != "Point":
            raise EvaluationError(f"{identifier}: line endpoint must be a recipe Point")
        visiting.add(identifier)
        producer = methods.get(item.get("producer_method_instance_id"))
        if producer:
            method = catalog_methods.get(producer.get("method_id"), {})
            operation = method_operation(method)
            if operation not in {"pointXYZ", "pointOffset"}:
                raise EvaluationError(f"{identifier}: preview does not support {method.get('operation') or method.get('mt_name')}")
            origin = [0.0, 0.0, 0.0]
            ports = "xyz"
            if operation == "pointOffset":
                references = producer.get("inputs", {}).get("referencePoint", [])
                if len(references) != 1:
                    raise EvaluationError(f"{producer['id']}.referencePoint: needs exactly one point")
                origin = point(references[0])
                ports = ("dx", "dy", "dz")
            values = []
            for index, axis in enumerate(ports):
                binding = bindings.get((producer["id"], axis))
                expression = binding["expression"] if binding else producer.get("values", {}).get(axis)
                if expression is None:
                    raise EvaluationError(f"{producer['id']}.{axis}: coordinate is unresolved")
                values.append(origin[index] + evaluate_expression(expression, parameters, coordinate, method_input=method_input))
        else:
            values = source_coordinates(identifier)
        visiting.remove(identifier)
        resolved[identifier] = values
        return values

    for group in recipe.get("composites", []):
        instance = methods.get(group["method_instance_id"])
        if not instance or not catalog_methods.get(instance.get("method_id"), {}).get("composite"):
            raise EvaluationError("Composite group requires an active authored method")
        if any(identifier not in objects for identifier in group["member_object_ids"]):
            raise EvaluationError("Composite geometry is missing an internal object")
        if any(identifier not in methods for identifier in group["member_method_ids"]):
            raise EvaluationError("Composite geometry is missing an internal method")
        for port in instance.get("values", {}):
            method_input(instance["id"], port)
        for check in group.get("checks", []):
            value = evaluate_expression(check["expression"], parameters, coordinate, expected_dimension=None, method_input=method_input)
            if (check["kind"] == "positive" and value <= 0
                    or check["kind"] == "zero" and abs(value) > 1e-9
                    or check["kind"] == "range" and not check["minimum"] <= value <= check["maximum"]):
                raise EvaluationError(f"{instance['id']}: composite {check['kind']} constraint failed")

    edges = []
    warnings = []
    for instance in recipe.get("methods", []):
        method = catalog_methods.get(instance.get("method_id"), {})
        operation = method_operation(method)
        if operation in {"pointXYZ", "pointOffset"}:
            point(instance["output_object_id"])
        elif operation == "lineBetweenPoints":
            endpoints = []
            for port in ("startPoint", "endPoint"):
                identifiers = instance.get("inputs", {}).get(port, [])
                if len(identifiers) != 1:
                    raise EvaluationError(f"{instance['id']}.{port}: needs exactly one point")
                point(identifiers[0])
                endpoints.append(identifiers[0])
            if math.dist(resolved[endpoints[0]], resolved[endpoints[1]]) <= 1e-10:
                raise EvaluationError(f"{instance['id']}: line endpoints coincide")
            edges.append({"id": instance["output_object_id"], "source": endpoints[0], "target": endpoints[1]})
        elif operation == "compositePointLine":
            if not any(group["method_instance_id"] == instance["id"] for group in recipe.get("composites", [])):
                raise EvaluationError(f"{instance['id']}: composite has not been expanded")
        else:
            warnings.append(f"{instance['id']}: {operation or method.get('mt_name')} is outside the point/line preview")
    wireframe = {
        "component_id": geometry["component_id"],
        "frame_id": geometry.get("wireframe", {}).get("frame_id", "product_global"),
        "unit": "m",
        "points": [{"id": identifier, "coordinates": values,
                    "label": objects[identifier].get("label", identifier), "value_state": "Derived"}
                   for identifier, values in resolved.items()],
        "edges": edges,
    }
    measurements = [{"id": item["id"], "label": item["label"], "unit": item.get("unit", "m"),
                     "value": evaluate_expression(item["expression"], parameters, coordinate)}
                    for item in geometry.get("measurements", [])]
    return {"wireframe": wireframe, "warnings": warnings, "measurements": measurements,
            "parameter_values": {item["id"]: (overrides or {}).get(item["id"], item["default_value"])
                                 for item in geometry.get("parameters", [])}}
