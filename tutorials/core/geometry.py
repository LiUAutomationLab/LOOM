# %% Quantities keep units meaningful during arithmetic
"""A unit-aware point/line evaluator, independent of the production application."""
from dataclasses import dataclass
import math

UNITS = {"": (1, "scalar"), "m": (1, "length"), "mm": (0.001, "length"),
         "cm": (0.01, "length"), "rad": (1, "angle"), "deg": (math.pi/180, "angle")}


@dataclass(frozen=True)
class Quantity:
    value: float
    dimension: str


def evaluate_expression(tree, parameters):
    kind = tree["kind"]
    if kind == "number":
        factor, dimension = UNITS[tree.get("unit", "")]
        result = Quantity(tree["value"] * factor, dimension)
    elif kind == "ref":
        if not tree["path"].startswith("configuration."):
            raise ValueError("Numeric expressions may reference configuration parameters only")
        name = tree["path"].split(".", 1)[1]
        if name not in parameters:
            raise ValueError(f"Unknown parameter {name}")
        result = parameters[name]
    elif kind == "unary":
        value = evaluate_expression(tree["value"], parameters)
        result = Quantity((-1 if tree["op"] == "-" else 1)*value.value, value.dimension)
    elif kind == "binary":
        left = evaluate_expression(tree["left"], parameters)
        right = evaluate_expression(tree["right"], parameters)
        operator = tree["op"]
        if operator in {"+", "-"}:
            if left.dimension != right.dimension:
                raise ValueError("Addition/subtraction needs matching dimensions")
            result = Quantity(left.value + (right.value if operator == "+" else -right.value), left.dimension)
        elif operator == "*":
            if left.dimension != "scalar" and right.dimension != "scalar":
                raise ValueError("Multiplication needs a dimensionless factor")
            result = Quantity(left.value*right.value, right.dimension if left.dimension == "scalar" else left.dimension)
        elif operator == "/":
            if right.value == 0:
                raise ValueError("Division by zero")
            if right.dimension != "scalar" and right.dimension != left.dimension:
                raise ValueError("Incompatible division")
            dimension = "scalar" if left.dimension == right.dimension else left.dimension
            result = Quantity(left.value/right.value, dimension)
        else:
            raise ValueError("Unknown arithmetic operator")
    else:
        raise ValueError(f"Not a numeric expression: {kind}")
    if not math.isfinite(result.value):
        raise ValueError("A numeric value must be finite")
    return result


# %% Normalize parameter defaults and check edits
def parameter_values(rows, overrides=None):
    overrides = overrides or {}
    if set(overrides) - {row["name"] for row in rows}:
        raise ValueError("Unknown parameter override")
    result = {}
    for row in rows:
        dimension = {"Length": "length", "Real": "scalar", "Angle": "angle"}.get(row["type"])
        if dimension is None:
            raise ValueError("Unsupported parameter type")
        default = evaluate_expression(row["default"], {})
        if default.dimension != dimension:
            raise ValueError("Parameter default has the wrong dimension")
        value = overrides.get(row["name"], default.value)
        if type(value) not in {float, int} or not math.isfinite(value):
            raise ValueError("Overrides must be finite numbers in SI units")
        if row["domain"]:
            domain = row["domain"]
            if domain["kind"] != "list" or len(domain["items"]) != 2:
                raise ValueError("A domain needs lower and upper bounds")
            low, high = [evaluate_expression(item, {}) for item in domain["items"]]
            if low.dimension != dimension or high.dimension != dimension or low.value > high.value:
                raise ValueError("Invalid parameter bounds")
            if not low.value <= value <= high.value:
                raise ValueError(f"{row['name']} is outside its allowed range")
        result[row["name"]] = Quantity(float(value), dimension)
    return result


# %% Resolve dependencies before executing methods
def method_order(recipe):
    producers = {obj["id"]: obj["producer_method_instance_id"] for obj in recipe["objects"]}
    methods = {method["id"]: method for method in recipe["methods"]}
    pending = {key: {producers[obj] for ids in method["inputs"].values() for obj in ids}
               for key, method in methods.items()}
    order = []
    while pending:
        ready = sorted(key for key, dependencies in pending.items() if not dependencies)
        if not ready:
            raise ValueError("Cyclic method dependency")
        order.extend(methods[key] for key in ready)
        for key in ready:
            del pending[key]
        for dependencies in pending.values():
            dependencies.difference_update(ready)
    return order


# %% Execute selected operations and assemble the wireframe contract
def evaluate_recipe(recipe, overrides=None):
    parameters = parameter_values(recipe["parameters"], overrides)
    points, edges, groups, trace = {}, [], {}, []

    def length(method, port):
        value = evaluate_expression(method["values"][port], parameters)
        if value.dimension != "length":
            raise ValueError(f"{method['id']}.{port} requires a length")
        return value.value

    for method in method_order(recipe):
        identifier, operation = method["output_object_id"], method["operation"]
        inputs = method["inputs"]
        if operation == "pointXYZ":
            points[identifier] = [length(method, port) for port in "xyz"]
        elif operation == "pointOffset":
            origin = points[inputs["referencePoint"][0]]
            points[identifier] = [value + length(method, port)
                                  for value, port in zip(origin, ("dx", "dy", "dz"))]
        elif operation == "lineBetweenPoints":
            start, end = inputs["startPoint"][0], inputs["endPoint"][0]
            if math.dist(points[start], points[end]) <= 1e-10:
                raise ValueError("Line endpoints coincide")
            edges.append({"id": identifier, "source": start, "target": end})
        elif operation == "groupGeometry":
            groups[identifier] = inputs["members"]
        else:
            raise ValueError(f"Unsupported operation {operation}")
        trace.append({"method": method["id"], "operation": operation, "output": identifier})
    return {"wireframe": {"unit": "m", "points": [
                {"id": key, "label": key, "coordinates": value} for key, value in points.items()],
                "edges": edges, "curves": []},
            "parameters": {key: item.value for key, item in parameters.items()},
            "groups": groups, "trace": trace}
