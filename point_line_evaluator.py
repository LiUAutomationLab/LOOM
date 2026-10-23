"""Evaluate a small, unit-aware point/line recipe without executing CAD code."""

from __future__ import annotations

import ast
import math
from dataclasses import dataclass
from typing import Any, Callable


LENGTH_UNITS = {"m": 1.0, "mm": 0.001, "cm": 0.01, "ft": 0.3048, "in": 0.0254}
ANGLE_UNITS = {"rad": 1.0, "deg": math.pi / 180.0}
FUNCTIONS = {"sin", "cos", "tan", "anchor", "coord", "input", "planeCoord", "planeComponent", "result"}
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
    method_result: Callable[[str, str], Quantity] | None = None,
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
            if name == "result" and method_result and isinstance(argument, ast.Attribute) and isinstance(argument.value, ast.Name):
                return method_result(argument.value.id, argument.attr)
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
    resolved_lines: dict[str, tuple[str, str, list[float], list[float]]] = {}
    visiting_lines: set[str] = set()
    resolved_planes: dict[str, tuple[list[float], list[float]]] = {}
    visiting_planes: set[str] = set()
    resolved_curves: list[dict[str, Any]] = []
    represented_profiles: set[str] = set()
    line_endpoints: dict[str, str] = {}
    for instance in recipe.get("methods", []):
        if method_operation(catalog_methods.get(instance.get("method_id"), {})) == "lineEndpoint":
            references = instance.get("inputs", {}).get("line", [])
            if len(references) != 1 or references[0] in line_endpoints:
                raise EvaluationError(f"{instance['id']}: LineEndpoint needs one uniquely claimed line")
            line_endpoints[references[0]] = instance["output_object_id"]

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
        if spec['type'].startswith('List<'):
            return typed.input(identifier, port)
        input_stack.add(key)
        try:
            dimension = {"Length": "length", "Angle": "angle"}.get(spec["type"], "scalar")
            value = typed.input(identifier, port)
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

    def port_value(instance: dict, port: str, dimension: str) -> float:
        binding = bindings.get((instance["id"], port))
        expression = binding["expression"] if binding else instance.get("values", {}).get(port)
        if expression is None:
            raise EvaluationError(f"{instance['id']}.{port}: value is unresolved")
        return evaluate_expression(expression, parameters, coordinate,
                                   expected_dimension=dimension, method_input=method_input, method_result=typed.scalar)

    from mt_value_evaluator import ValueEvaluator, OPERATIONS as VALUE_OPERATIONS
    typed = ValueEvaluator(recipe, catalog,
        lambda expression, dimension: evaluate_expression(expression, parameters, coordinate,
            expected_dimension=dimension, method_input=method_input, method_result=typed.scalar), method_input)

    def one_input(instance: dict, port: str) -> str:
        identifiers = instance.get("inputs", {}).get(port, [])
        if len(identifiers) != 1:
            raise EvaluationError(f"{instance['id']}.{port}: needs exactly one geometry input")
        return identifiers[0]

    def plane(identifier: str) -> tuple[list[float], list[float]]:
        if identifier in resolved_planes:
            return resolved_planes[identifier]
        if identifier in visiting_planes:
            raise EvaluationError(f"Cyclic plane dependency at {identifier}")
        item = objects.get(identifier)
        producer = methods.get((item or {}).get("producer_method_instance_id"))
        operation = method_operation(catalog_methods.get((producer or {}).get("method_id"), {}))
        if not item or item.get("type") != "Plane" or operation != "planeThroughPointNormal":
            raise EvaluationError(f"{identifier}: plane needs a supported producing method")
        visiting_planes.add(identifier)
        try:
            origin = point(one_input(producer, "point"))
            components = [port_value(producer, port, "scalar") for port in ("nx", "ny", "nz")]
            magnitude = math.sqrt(sum(value * value for value in components))
            if not math.isfinite(magnitude) or magnitude <= 1e-12:
                raise EvaluationError(f"{producer['id']}: plane normal must be nonzero")
            result = (origin, [value / magnitude for value in components])
            resolved_planes[identifier] = result
            return result
        finally:
            visiting_planes.remove(identifier)

    def line(identifier: str) -> tuple[str, str, list[float], list[float]]:
        if identifier in resolved_lines:
            return resolved_lines[identifier]
        if identifier in visiting_lines:
            raise EvaluationError(f"Cyclic line dependency at {identifier}")
        item = objects.get(identifier)
        producer = methods.get((item or {}).get("producer_method_instance_id"))
        operation = method_operation(catalog_methods.get((producer or {}).get("method_id"), {}))
        if not item or item.get("type") != "Line" or operation not in {"lineBetweenPoints", "angleNormalLine"}:
            raise EvaluationError(f"{identifier}: line needs a supported producing method")
        visiting_lines.add(identifier)
        try:
            start_id = one_input(producer, "startPoint")
            start = point(start_id)
            if operation == "lineBetweenPoints":
                end_id = one_input(producer, "endPoint")
                end = point(end_id)
            else:
                reference = line(one_input(producer, "referenceLine"))
                plane_origin, normal = plane(one_input(producer, "referencePlane"))
                if abs(sum((value - origin) * axis for value, origin, axis in zip(start, plane_origin, normal))) > 1e-8:
                    raise EvaluationError(f"{producer['id']}: start point must lie in the support plane")
                direction = [b - a for a, b in zip(reference[2], reference[3])]
                projection = sum(value * axis for value, axis in zip(direction, normal))
                direction = [value - projection * axis for value, axis in zip(direction, normal)]
                magnitude = math.sqrt(sum(value * value for value in direction))
                if not math.isfinite(magnitude) or magnitude <= 1e-12:
                    raise EvaluationError(f"{producer['id']}: reference line is perpendicular to the support plane")
                basis = [value / magnitude for value in direction]
                tangent = [normal[1] * basis[2] - normal[2] * basis[1],
                           normal[2] * basis[0] - normal[0] * basis[2],
                           normal[0] * basis[1] - normal[1] * basis[0]]
                angle = port_value(producer, "angle", "angle")
                length = port_value(producer, "length", "length")
                if length <= 1e-10:
                    raise EvaluationError(f"{producer['id']}: line length must be positive")
                end = [start[axis] + length * (math.cos(angle) * basis[axis] + math.sin(angle) * tangent[axis])
                       for axis in range(3)]
                end_id = line_endpoints.get(identifier)
                if end_id is None:
                    raise EvaluationError(f"{producer['id']}: AngleNormalLine needs a LineEndpoint point")
            if start_id == end_id or math.dist(start, end) <= 1e-10:
                raise EvaluationError(f"{producer['id']}: line endpoints coincide")
            result = (start_id, end_id, start, end)
            resolved_lines[identifier] = result
            return result
        finally:
            visiting_lines.remove(identifier)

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
            if operation not in {"pointXYZ", "pointOffset", "lineEndpoint"}:
                raise EvaluationError(f"{identifier}: preview does not support {method.get('operation') or method.get('mt_name')}")
            if operation == "lineEndpoint":
                values = list(line(one_input(producer, "line"))[3])
            else:
                origin = [0.0, 0.0, 0.0]
                ports = "xyz"
                if operation == "pointOffset":
                    origin = point(one_input(producer, "referencePoint"))
                    ports = ("dx", "dy", "dz")
                values = [origin[index] + port_value(producer, axis, "length")
                          for index, axis in enumerate(ports)]
        else:
            values = source_coordinates(identifier)
        visiting.remove(identifier)
        resolved[identifier] = values
        return values

    def preview_spline(instance: dict) -> bool:
        endpoints = instance.get('inputs', {}).get('points', [])
        tangent_ports = tuple(f'{end}Tangent{axis}' for end in ('start', 'end') for axis in 'XYZ')
        strengths = ('startTangencyStrength', 'endTangencyStrength')
        if len(endpoints) != 2 or any(port not in instance.get('values', {}) for port in tangent_ports + strengths):
            return False
        start, end = (point(identifier) for identifier in endpoints)
        chord = math.dist(start, end)
        if chord <= 1e-10:
            raise EvaluationError(f"{instance['id']}: spline endpoints coincide")
        tangents = []
        for side in ('start', 'end'):
            direction = [port_value(instance, f'{side}Tangent{axis}', 'scalar') for axis in 'XYZ']
            magnitude = math.sqrt(sum(value * value for value in direction))
            strength = port_value(instance, f'{side}TangencyStrength', 'scalar')
            if magnitude <= 1e-12 or strength < 0:
                raise EvaluationError(f"{instance['id']}: spline tangent needs a direction and nonnegative strength")
            tangents.append([chord * strength * value / magnitude for value in direction])
        # A cubic Hermite curve uses one position and one scaled tangent at each endpoint.
        samples = []
        for index in range(33):
            t = index / 32
            h00, h10 = 2*t**3 - 3*t**2 + 1, t**3 - 2*t**2 + t
            h01, h11 = -2*t**3 + 3*t**2, t**3 - t**2
            samples.append([h00*start[axis] + h10*tangents[0][axis] + h01*end[axis] + h11*tangents[1][axis]
                            for axis in range(3)])
        resolved_curves.append({'id': instance['output_object_id'], 'points': samples,
                                'source': endpoints[0], 'target': endpoints[1]})
        return True

    def preview_circle(instance: dict) -> None:
        center_id = one_input(instance, 'centerPoint')
        center = point(center_id)
        _, normal = plane(one_input(instance, 'plane'))
        radius = port_value(instance, 'radius', 'length')
        if radius <= 1e-10:
            raise EvaluationError(f"{instance['id']}: circle radius must be positive")
        reference = [0, 0, 1] if abs(normal[2]) < 0.9 else [1, 0, 0]
        u = [reference[1]*normal[2] - reference[2]*normal[1],
             reference[2]*normal[0] - reference[0]*normal[2],
             reference[0]*normal[1] - reference[1]*normal[0]]
        length = math.sqrt(sum(value*value for value in u))
        u = [value / length for value in u]
        v = [normal[1]*u[2] - normal[2]*u[1], normal[2]*u[0] - normal[0]*u[2],
             normal[0]*u[1] - normal[1]*u[0]]
        samples = [[center[axis] + radius*(math.cos(index*math.tau/48)*u[axis]
                    + math.sin(index*math.tau/48)*v[axis]) for axis in range(3)]
                   for index in range(49)]
        resolved_curves.append({'id': instance['output_object_id'], 'points': samples,
                                'source': center_id, 'target': center_id})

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

    warnings = []
    for instance in recipe.get("methods", []):
        method = catalog_methods.get(instance.get("method_id"), {})
        operation = method_operation(method)
        if operation in VALUE_OPERATIONS:
            typed.evaluate(instance['id'])
        elif operation in {"pointXYZ", "pointOffset", "lineEndpoint"}:
            point(instance["output_object_id"])
        elif operation in {"lineBetweenPoints", "angleNormalLine"}:
            line(instance["output_object_id"])
        elif operation == "planeThroughPointNormal":
            plane(instance["output_object_id"])
        elif operation == 'createSpline':
            if not preview_spline(instance):
                warnings.append(f"{instance['id']}: spline preview needs two points and both tangent vectors and strengths")
        elif operation == 'circleProfile':
            preview_circle(instance)
        elif operation == 'createClosedProfile':
            boundary_ids = instance.get('inputs', {}).get('boundaryCurves', [])
            curves_by_id = {curve['id']: curve for curve in resolved_curves}
            boundary = [curves_by_id.get(identifier) for identifier in boundary_ids]
            if boundary and all(boundary) and all(curve['target'] == boundary[(index + 1) % len(boundary)]['source']
                                                   for index, curve in enumerate(boundary)):
                represented_profiles.add(instance['output_object_id'])
            else:
                warnings.append(f"{instance['id']}: closed profile boundary is not fully previewed or connected")
        elif operation == "groupGeometry":
            pass
        elif operation == "compositePointLine":
            if not any(group["method_instance_id"] == instance["id"] for group in recipe.get("composites", [])):
                raise EvaluationError(f"{instance['id']}: composite has not been expanded")
        else:
            warnings.append(f"{instance['id']}: {operation or method.get('mt_name')} is outside the point/line preview")
    for group in recipe.get('composites', []):
        if group.get('output_values'):
            typed.evaluate(group['method_instance_id'])
    edges = [{"id": instance["output_object_id"], "source": resolved_lines[instance["output_object_id"]][0],
              "target": resolved_lines[instance["output_object_id"]][1]}
             for instance in recipe.get("methods", []) if instance["output_object_id"] in resolved_lines]
    wireframe = {
        "component_id": geometry["component_id"],
        "frame_id": geometry.get("wireframe", {}).get("frame_id", "product_global"),
        "unit": "m",
        "meshes": typed.meshes,
        "port_results": typed.results,
        "points": typed.points + [{"id": identifier, "coordinates": values,
                    "label": objects[identifier].get("label", identifier), "value_state": "Derived"}
                   for identifier, values in resolved.items()],
        "edges": edges,
        "curves": resolved_curves + typed.curves,
    }
    measurements = [{"id": item["id"], "label": item["label"], "unit": item.get("unit", "m"),
                     "value": evaluate_expression(item["expression"], parameters, coordinate)}
                    for item in geometry.get("measurements", [])]
    return {"wireframe": wireframe, "planes": [{"id": identifier, "origin": origin, "normal": normal}
            for identifier, (origin, normal) in resolved_planes.items()],
            "warnings": warnings, "represented_profiles": sorted(represented_profiles), "measurements": measurements,
            "parameter_values": {item["id"]: (overrides or {}).get(item["id"], item["default_value"])
                                 for item in geometry.get("parameters", [])}}
