"""Evaluate a small, unit-aware point/line recipe without executing CAD code."""

from __future__ import annotations

import ast
import json
import math
from dataclasses import dataclass
from typing import Any, Callable

from mtstudio.kernel.solid_copy import DEFERRED_MESH


from mtstudio.language.mt_lexicon import ANGLE_UNITS, LENGTH_UNITS  # noqa: F401  (MT's one unit table, re-exported)
FUNCTIONS = {"sin", "cos", "tan", "anchor", "coord", "input", "planeCoord", "planeComponent", "result"}
PLANE_AXES = {"XY": (0, 1, 2), "XZ": (0, 2, 1), "YZ": (1, 2, 0)}


class EvaluationError(ValueError):
    pass



def _preview_mesh(mesh, seen, counts=None):
    """A mesh as the viewer receives it: vertices to a micrometre (sixteen digits of float are wasted on a screen)
    and the source item without its own copy of the solid."""
    out = dict(mesh)
    if 'source_item' in out:
        out['source_item'] = _light(out['source_item'], seen, counts)
    provenance = out.get('provenance')
    if isinstance(provenance, dict) and isinstance(provenance.get('source_item'), (dict, list)):
        # the item a map ran over, kept for parameter origins (points, stations, integer lists, which _light copies as they are):
        # a solid item carried its own copy of a whole mesh here, or a deferred one its marker
        out['provenance'] = {**provenance, 'source_item': _light(provenance['source_item'], seen, counts)}
    if 'vertices' in out:
        out['vertices'] = _rounded(out['vertices'])
    return out


_ROUNDED = {}            # id(vertex list) -> (that list, its rounded copy); the list is held so its id is not reused
ROUNDED_ENTRIES = 8192   # a large model shows about a thousand solids


def _rounded(vertices):
    """Vertices to a micrometre. A solid's vertex list is made once and shared by every copy of the solid and never changed
    (kernel.solid_copy), so its rounded copy is kept too and shared in turn: rounding a bicycle's meshes again on every
    build was a tenth of rebuilding it."""
    key = id(vertices)
    kept = _ROUNDED.get(key)
    if kept is not None and kept[0] is vertices:
        return kept[1]
    rounded = [[round(c, 6) for c in vertex] for vertex in vertices]
    if len(_ROUNDED) >= ROUNDED_ENTRIES:
        _ROUNDED.pop(next(iter(_ROUNDED)))
    _ROUNDED[key] = (vertices, rounded)
    return rounded


def _light(value, seen, counts=None):
    """Copy of a result with each solid's vertex and triangle arrays left out. Every solid is also held in the
    mesh list, so the port results, the call trace and each mesh's source item would otherwise repeat it: a rack
    of 20 bicycles went to 270 MB of JSON and the viewer could not load it. A solid whose mesh was deferred (never
    shown, so never meshed) is left out the same way; `counts` gives the vertex and triangle counts of the shown ones."""
    if isinstance(value, dict):
        key = id(value)
        if key not in seen:
            deferred = DEFERRED_MESH in value
            bulky = 'vertices' in value and 'triangles' in value or deferred and 'preview_vertex_count' not in value
            seen[key] = {k: v if type(v) in _SCALARS else _light(v, seen, counts) for k, v in value.items()
                         if k != DEFERRED_MESH and not (bulky and k in ('vertices', 'triangles', 'provenance', 'mt_call_chain', 'authored_at'))}
            shown = (counts or {}).get(_mesh_key(value)) if deferred else None
            if deferred and 'preview_vertex_count' in value:          # a solid in the call trace (mt_compute.trace_plain)
                if shown:
                    seen[key]['preview_vertex_count'], seen[key]['preview_triangle_count'] = shown
                else:
                    seen[key].pop('preview_vertex_count'); seen[key].pop('preview_triangle_count', None)
            elif bulky and not deferred:
                seen[key]['vertex_count'], seen[key]['triangle_count'] = len(value['vertices']), len(value['triangles'])
            elif shown:
                seen[key]['vertex_count'], seen[key]['triangle_count'] = shown
        return seen[key]
    if isinstance(value, (list, tuple)):
        if len(value) >= POINT_LIST_MIN and type(value[0]) is list and _point_list(value):
            return _interned(value)
        return [item if type(item) in _SCALARS else _light(item, seen, counts) for item in value]
    return value


_SCALARS = frozenset({str, int, float, bool, type(None)})

# A list of points (a curve's samples, a path's points) is handed to every call that follows it, and each call's trace row holds its own copy
# (mt_compute copies module inputs): a chain's path went into 110 rows, 27 MB of a RoadBike reply. Equal point lists are made one list here,
# so the transport (studio_transport.share) sends it once and refers to it after. Lossless: the same numbers.
POINT_LIST_MIN = 8
_INTERNED = {}           # hash of a point list's JSON -> the one list with those numbers
INTERNED_KEPT = 4096     # values change with every edit of what made them: a longer memory only keeps old ones alive


SHARED_VALUE_MIN = 4096      # bytes of JSON from which a call's input or output value is made one object with its equals (_shared_values)


def _shared_values(light):
    """A light trace row whose large input and output values are the very objects of earlier rows with the same content: a module input (a
    chain's path record, a list of points) goes into the row of every call that reads it, each a copy (mt_compute.copy_inputs)."""
    if not isinstance(light, dict):
        return light
    try:
        import orjson
    except ImportError:
        return light
    import hashlib
    out = light
    for field in ('inputs', 'outputs'):
        values = light.get(field)
        if not isinstance(values, dict):
            continue
        changed = None
        for name, value in values.items():
            if not isinstance(value, (dict, list)):
                continue
            try:
                text = orjson.dumps(value, option=orjson.OPT_NON_STR_KEYS)
            except (TypeError, ValueError):
                continue
            if len(text) < SHARED_VALUE_MIN:
                continue
            key = b'v' + hashlib.blake2b(text, digest_size=16).digest()
            kept = _INTERNED.get(key)
            if kept is None:
                if len(_INTERNED) >= INTERNED_KEPT:
                    for stale in list(_INTERNED)[:INTERNED_KEPT // 4]:
                        _INTERNED.pop(stale, None)
                kept = _INTERNED[key] = value
            if kept is not value:
                changed = changed or dict(values)
                changed[name] = kept
        if changed is not None:
            out = {**out, field: changed}
    return out


def _point_list(value):
    return all(type(item) is list and len(item) <= 4 and all(type(c) in (float, int) for c in item) for item in value)


def _interned(value):
    import hashlib
    try:
        import orjson
        text = orjson.dumps(value)
    except Exception:
        return [list(item) for item in value]
    key = hashlib.blake2b(text, digest_size=16).digest()
    kept = _INTERNED.get(key)
    if kept is None:
        if len(_INTERNED) >= INTERNED_KEPT:
            for stale in list(_INTERNED)[:INTERNED_KEPT // 4]:
                _INTERNED.pop(stale, None)
        kept = _INTERNED[key] = [list(item) for item in value]
    return kept


class _Consulted:
    """`counts` for _light, writing down each mesh key it was asked for and the answer, so a kept light copy can be checked later."""
    __slots__ = ('counts', 'asked')

    def __init__(self, counts, asked):
        self.counts, self.asked = counts or {}, asked

    def get(self, key):
        found = self.counts.get(key)
        self.asked.append((key, found))
        return found


_LIGHT_ROWS = {}         # id(trace row) -> (that row, its light copy, [(mesh key, shown counts it was made with)]); the row is held so its id is not reused
LIGHT_ROWS = 40000       # a bicycle traces about 10,000 calls


def _light_rows(rows, counts):
    """_light of the call trace, row by row, keeping each row's light copy. A call reused from mt_call_cache brings back the very same
    row objects every time (mt_call_cache.CallReuse.get), so an edit copies only the rows of the calls it ran again; walking the whole
    trace again (350,000 records in a bicycle) was the biggest part of making the wireframe. A kept copy is used only while the shown-mesh
    counts it read are unchanged. Each row has a `seen` of its own: two rows that hold the same record get equal copies, not one shared."""
    from mtstudio.kernel.solid_copy import GUARD, read_only
    out = []
    for row in rows:
        if type(row) in _SCALARS:
            out.append(row)
            continue
        kept = _LIGHT_ROWS.get(id(row))
        if kept is not None and kept[0] is row and all((counts or {}).get(key) == found for key, found in kept[2]):
            out.append(kept[1])
            continue
        asked = []
        light = _light(row, {}, _Consulted(counts, asked))
        if GUARD:
            light = read_only(light)
        light = _shared_values(light)
        if GUARD:
            light = read_only(light)      # the shared values are read-only already, so they stay the very objects
        if len(_LIGHT_ROWS) >= LIGHT_ROWS:
            for stale in list(_LIGHT_ROWS)[:LIGHT_ROWS // 4]:
                gone = _LIGHT_ROWS.pop(stale, None)
                if gone is not None:
                    _KEPT_LIGHT.pop(id(gone[1]), None)
        _LIGHT_ROWS[id(row)] = (row, light, asked)
        _KEPT_LIGHT[id(light)] = [light, _UNSET]
        out.append(light)
    return out


_KEPT_LIGHT = {}         # id(kept light copy) -> [that copy, its fingerprint or _UNSET]
_UNSET = object()


def kept_fingerprint(item, compute):
    """compute(item), worked out once for a light trace row that _light_rows keeps (nobody changes one: it is only encoded), so a
    reply's delta (studio_delta) does not write the same 9,000 unchanged rows to JSON again on every edit to name them."""
    kept = _KEPT_LIGHT.get(id(item))
    if kept is None or kept[0] is not item:
        return compute(item)
    if kept[1] is _UNSET:
        kept[1] = compute(item)
    return kept[1]


def _mesh_key(solid):
    build = solid.get('build')
    if isinstance(build, dict):        # the same text as json.dumps(sort_keys=True), written once per spec (geometry_kernel.canonical_build)
        from mtstudio.kernel.geometry_kernel import canonical_build
        return canonical_build(build), solid.get(DEFERRED_MESH)
    return json.dumps(build, sort_keys=True, separators=(',', ':')), solid.get(DEFERRED_MESH)


def _shown_meshes(meshes):
    """The shown solids with their meshes made (geometry_kernel.realize_mesh), and {mesh key: (vertex count, triangle count)}."""
    from mtstudio.kernel.geometry_kernel import MESH_DETAIL, QUALITY_FACTORS, SHEET_FLAT, realize_mesh
    shown, counts, detail, flat = [], {}, MESH_DETAIL.get() or {}, SHEET_FLAT.get()
    for mesh in meshes:
        if flat and isinstance(mesh, dict) and mesh.get('sheet'):     # Sheet > Flatten (audit SM-005): the part shown as its flat pattern, no module added
            from mtstudio.kernel.geometry_sheet import flattened
            mesh = flattened(mesh)
        if isinstance(mesh, dict) and DEFERRED_MESH in mesh:
            chosen = detail.get(str(mesh.get('output_port'))) or detail.get(str(mesh.get('label')))
            if chosen in QUALITY_FACTORS:   # this body's own mesh detail (Browser > body > Mesh detail)
                mesh = {**mesh, DEFERRED_MESH: chosen}
            key = _mesh_key(mesh)
            mesh = realize_mesh(mesh)
            counts[key] = (len(mesh.get('vertices') or ()), len(mesh.get('triangles') or ()))
        if isinstance(mesh, dict) and mesh.get('face_colours') and mesh.get('face_ends'):   # faces with their own appearance, drawn in it
            try:
                from mtstudio.kernel.ops.menu_operations import face_tints
                mesh = {**mesh, 'face_tints': face_tints(mesh)}
            except Exception:   # never lose the body over a colour
                pass
        shown.append(mesh)
    return shown, counts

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
    """Resolve recipe points, then lines; the stored source geometry is untouched. Solids are made without their preview
    meshes while the model is evaluated, and only the shown ones are meshed at the end (geometry_kernel.DEFER_MESH)."""
    from mtstudio.kernel.solid_copy import mesh_deferral
    with mesh_deferral():
        return _evaluate_point_line_recipe(geometry, recipe, catalog, overrides)


def _evaluate_point_line_recipe(geometry, recipe, catalog, overrides=None):
    parameters =parameter_quantities(geometry.get("parameters", []), overrides)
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

    from mtstudio.language.mt_value_evaluator import ValueEvaluator, OPERATIONS as VALUE_OPERATIONS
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
        plane_origin, normal = plane(one_input(instance, 'plane'))
        radius = port_value(instance, 'radius', 'length')
        if radius <= 1e-10:
            raise EvaluationError(f"{instance['id']}: circle radius must be positive")
        from mtstudio.kernel.geometry_primitives import circle_samples, resolved_circle
        samples = circle_samples(resolved_circle(center, plane_origin, normal, radius), segments=48)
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
    seen = {}
    shown, counts = _shown_meshes(typed.meshes)
    try:      # audit AS-002: the mates measured again on the built parts; one a later mate or move undid is a warning on its module
        from mtstudio.kernel.geometry_mate_check import broken_mate_warnings
        mate_warnings = broken_mate_warnings(shown, typed.program_trace)
    except Exception:      # noqa: BLE001 - a check never costs the model its build
        mate_warnings = []
    wireframe = {
        "component_id": geometry["component_id"],
        "frame_id": geometry.get("wireframe", {}).get("frame_id", "product_global"),
        "unit": "m",
        "meshes": [_preview_mesh(mesh, seen, counts) for mesh in shown],
        "port_results": _light(typed.results, seen, counts),
        "program_trace": _light_rows(typed.program_trace, counts),
        "points": typed.points + [{"id": identifier, "coordinates": values,
                    "label": objects[identifier].get("label", identifier), "value_state": "Derived"}
                   for identifier, values in resolved.items()],
        "edges": edges + typed.edges,
        "curves": resolved_curves + typed.curves,
        "planes": typed.planes,
        **({"mate_warnings": mate_warnings} if mate_warnings else {}),
    }
    measurements = [{"id": item["id"], "label": item["label"], "unit": item.get("unit", "m"),
                     "value": evaluate_expression(item["expression"], parameters, coordinate)}
                    for item in geometry.get("measurements", [])]
    result = {"wireframe": wireframe, **({'evaluation_stats':typed.evaluation_stats} if typed.evaluation_stats else {}),
            **({'module_timings':{name:round(seconds*1000,1) for name,seconds in typed.module_timings.items()}} if typed.module_timings else {}),
            **({'module_reused':typed.module_reused} if typed.module_reused else {}), "planes": [{"id": identifier, "origin": origin, "normal": normal}
            for identifier, (origin, normal) in resolved_planes.items()],
            "warnings": warnings, "represented_profiles": sorted(represented_profiles), "measurements": measurements,
            "parameter_values": {item["id"]: (overrides or {}).get(item["id"], item["default_value"])
                                 for item in geometry.get("parameters", [])}}
    if typed.partial_failure is not None:      # still a failed build: what could be shown goes with the error
        typed.partial_failure.partial_build = result
        raise typed.partial_failure
    return result
