"""Generate native MT from the current workspace, never a second saved model."""
from __future__ import annotations

import json
import re
import ast

from mt_descriptor import qualified_name
from pathlib import Path
from mt_expressions import simplify_expression


def model_symbols(geometry: dict, recipe: dict | None = None) -> dict:
    recipe = recipe or {}
    owner = geometry.get("component_id", recipe.get("owner_id", "component"))
    def symbol(value):
        name = re.sub(r"[^a-zA-Z0-9_]", "_", str(value).removeprefix(owner + "_"))
        return name if name and not name[0].isdigit() else "n_" + name
    result = {"parameters": {row["id"]: row.get('source_symbol') or symbol(row["id"]) for row in geometry.get("parameters", [])},
              "objects": {row["id"]: symbol(row["id"]) for row in recipe.get("objects", geometry.get("geometry_objects", []))},
              "frames": {row["id"]: row.get('source_symbol') or symbol(row["id"]) for row in geometry.get("coordinate_frames", [])}}
    facts = {row["id"]: row for row in geometry.get("geometry_objects", [])}
    for key, fact in facts.items():
        if fact.get('definition', {}).get('mt_symbol'): result['objects'][key] = fact['definition']['mt_symbol']
    for group in recipe.get("composites", []):
        result["objects"][group["output_object_id"]] = group["mt_symbol"]
        for key in group["member_object_ids"]:
            name = facts.get(key, {}).get("definition", {}).get("mt_symbol")
            if name:
                result["objects"][key] = name
    return result


def model_source(architecture: dict, geometry: dict | None, recipe: dict | None, catalog: dict, library_root: Path) -> str:
    geometry, recipe = geometry or {}, recipe or {}
    owner = geometry.get("component_id", recipe.get("owner_id", "component"))

    def symbol(value):
        name = str(value).removeprefix(owner + "_")
        name = re.sub(r"[^a-zA-Z0-9_]", "_", name)
        return name if name and not name[0].isdigit() else "n_" + name

    symbols = model_symbols(geometry, recipe)
    parameters, objects, frames = (symbols[key] for key in ("parameters", "objects", "frames"))
    internal_frames = {key for group in recipe.get('composites', []) for key in group.get('member_frame_ids', [])}
    public_frames = [row for row in geometry.get('coordinate_frames', []) if row['id'] not in internal_frames]
    def identity_frame(item):
        transform = item.get("transform_to_parent", {})
        try:
            return not item.get("parent_frame_id") and [float(value) for value in transform.get("translation_expressions", transform.get("translation", []))] == [0, 0, 0] and [float(value) for value in transform.get("scaling_expressions", transform.get("scaling", []))] == [1, 1, 1] and transform.get("rotation_quaternion_xyzw") == [0, 0, 0, 1]
        except (ValueError, TypeError):
            return False
    world_frame = next((frames[item["id"]] for item in public_frames if identity_frame(item)), None)
    new_world = world_frame is None
    if new_world:
        names = {re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name).lower() for name in [*frames.values(), *objects.values()]}
        world_frame, index = "modelWorld", 2
        while re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", world_frame).lower() in names:
            world_frame = "modelWorld" + str(index); index += 1
    facts = {**{item["id"]: item for item in recipe.get("objects", [])}, **{item["id"]: item for item in geometry.get("geometry_objects", [])}}
    methods = {item["id"]: item for item in catalog.get("methods", [])}
    groups = recipe.get("composites", [])
    group_by_method = {item["method_instance_id"]: item for item in groups}
    group_by_object = {item["output_object_id"]: item for item in groups}
    instances = {item["id"]: item for item in recipe.get("methods", [])}
    hidden_objects, hidden_methods = set(), set()
    for group in groups:
        objects[group["output_object_id"]] = group["mt_symbol"]
        for identifier in group["member_object_ids"]:
            name = facts.get(identifier, {}).get("definition", {}).get("mt_symbol")
            if name: objects[identifier] = name
        unchanged = set()
        for identifier, initial in group.get("initial_methods", {}).items():
            current = instances.get(identifier)
            if current is None:
                raise ValueError("Cannot export a composite with a removed internal method")
            if identifier not in group.get("explicit_method_ids", []) and all(current.get(key) == initial.get(key) for key in ("method_id", "output_object_id", "values", "inputs")):
                unchanged.add(identifier)
        hidden_methods.update(unchanged)
        hidden_objects.update(instances[identifier]["output_object_id"] for identifier in unchanged)

    def expr(value):
        if isinstance(value, list):
            return "[" + ", ".join(expr(item) for item in value) + "]"
        text = str(value)
        try:
            tree = ast.parse(simplify_expression(text), mode="eval")
            def input_ref(node):
                if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in group_by_method:
                    name = objects[group_by_method[node.value.id]["output_object_id"]] + "." + node.attr
                    return ast.parse("geometryObjects." + name, mode="eval").body
                return node
            class References(ast.NodeTransformer):
                def visit_Call(self, node):
                    if isinstance(node.func, ast.Name) and node.func.id == "input" and len(node.args) == 1:
                        mapped = input_ref(node.args[0])
                        if mapped is not node.args[0]: return mapped
                    if isinstance(node.func, ast.Name) and node.func.id in {"planeCoord", "planeComponent"}:
                        node.args[0] = input_ref(node.args[0])
                    return self.generic_visit(node)
            text = ast.unparse(ast.fix_missing_locations(References().visit(tree)))
        except (SyntaxError, RecursionError):
            pass
        return re.sub(r"\b[A-Za-z_]\w*\b", lambda match: "configuration." + parameters[match[0]] if match[0] in parameters else match[0], text)

    def quoted(value):
        return json.dumps(value, ensure_ascii=True)

    def vector(values):
        return "[" + ", ".join(str(value) for value in values) + "]"

    lines = [f"MT {symbol(architecture.get('product', {}).get('id', 'Product'))} {{", "  descriptor { version \"0.4\"; usage Instance; }",
             "  naturalLanguage { summary " + json.dumps(architecture.get('product', {}).get('role', ''), ensure_ascii=True) + "; }", "  configuration {"]
    for item in geometry.get("parameters", []):
        kind = item.get("type", "Real")
        bounds = f" domain [{item['minimum']} {item.get('unit', '')}, {item['maximum']} {item.get('unit', '')}]" if "minimum" in item and "maximum" in item else ""
        lines.append(f"    parameter {kind} {parameters[item['id']]}{bounds} default {item['default_value']} {item.get('unit', '')};")
    lines += ["  }", "  engineering {"]
    product = architecture.get("product", {})
    lines.append(f"    product product {{ label {quoted(product.get('label', 'Product'))}; }}")
    for item in architecture.get("functions", []):
        lines.append(f"    function {item['id']} {{ label {quoted(item['label'])}; }}")
    for item in architecture.get("components", []):
        parent = item.get("parent_id") or "product"
        props = f"label {quoted(item['label'])}; parent {parent}; quantity {item.get('quantity', 1)}; role {quoted(item.get('role', ''))};"
        props += " functions [" + ", ".join(item.get("function_ids", [])) + "];"
        if item.get("external_ref", {}).get("source_id"):
            props += f" sourceId {quoted(item['external_ref']['source_id'])};"
        if item["id"] == owner:
            props += " geometry geometryObjects;"
        lines.append(f"    component {item['id']} {{ {props} }}")
    for item in architecture.get("physical_relationships", []):
        lines.append(f"    relationship {item['relationship_kind']} {item['id']} {{ from {item['source_component_id']}; to {item['target_component_id']}; role {quoted(item.get('role', ''))}; }}")
    lines += ["  }", "  geometryObjects {", "    conventions { lengthUnit m; angleUnit rad; handedness Right; }"]
    if new_world:
        lines.append(f"    frame CoordinateFrame {world_frame} {{ translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }}")
    for item in public_frames:
        transform = item.get("transform_to_parent", {})
        lines.append(f"    frame CoordinateFrame {frames[item['id']]} {{")
        if item.get("parent_frame_id") in frames:
            lines.append(f"      parent {frames[item['parent_frame_id']]};")
        lines += [f"      translation {expr(transform.get('translation_expressions', transform.get('translation', [0, 0, 0])))};",
                  f"      rotation {vector(transform.get('rotation_quaternion_xyzw', [0, 0, 0, 1]))};",
                  f"      scale {expr(transform.get('scaling_expressions', transform.get('scaling', [1, 1, 1])))};", "    }"]
    fact_lines = []
    for item in recipe.get("objects", geometry.get("geometry_objects", [])):
        if item["id"] in hidden_objects: continue
        fact = facts.get(item["id"], item)
        definition = fact.get("definition", {})
        produced = bool(item.get("producer_method_instance_id"))
        origin = definition.get("origin", "Derived" if produced or item.get("origin") == "Generated" else "Provided")
        state = "Resolved" if produced or fact.get("coordinates") is not None or definition.get("state") == "Resolved" else "Placeholder"
        frame_id = group_by_object.get(item["id"], {}).get("frame_id", fact.get("frame_id"))
        frame = frames.get(frame_id, world_frame) if item["type"] != "Point" else world_frame
        lines += [f"    object {item['type']} {objects[item['id']]} {{", f"      owner {owner}; label {quoted(item['label'])}; origin {origin}; state {state}; frame {frame};"]
        def fact_line(key, value):
            fact_lines.append(f"    geometryObjects.{objects[item['id']]}.{key} = {value};")
        if (not produced or origin == "Provided") and fact.get("coordinates") is not None:
            fact_line("coordinates", expr([fact.get('coordinate_expressions', {}).get(axis, value) for axis, value in zip('xyz', fact['coordinates'])]))
        for key in ("samples", "xSize", "ySize", "depth", "direction"):
            if key in definition and item["id"] not in group_by_object:
                fact_line(key, expr(definition.get('expressions', {}).get(key, definition[key])))
        for key in ("representation", "plane", "closure"):
            if key in definition and item["id"] not in group_by_object:
                fact_line(key, quoted(definition[key]))
        for key, target in (("profile", "profile_id"), ("startPoint", "start_point_id"), ("endPoint", "end_point_id")):
            if definition.get(target) in objects and (not produced or origin == "Provided" or key == "profile"):
                fact_line(key, "geometryObjects." + objects[definition[target]])
        if definition.get("profile_frame_id") in frames:
            lines.append(f"      profileFrame {frames[definition['profile_frame_id']]};")
        if fact.get("external_ref", {}).get("source_id"):
            lines.append(f"      sourceId {quoted(fact['external_ref']['source_id'])};")
        members = sorted((row for row in geometry.get("geometry_relations", []) if row["subject_id"] == item["id"] and row["predicate"] == "OrderedMember"), key=lambda row: row.get("sequence_index") or 0)
        if members and item["id"] not in group_by_object:
            lines.append("      members [" + ", ".join(objects[row["object_id"]] for row in members) + "];" )
        lines.append("    }")
    lines.append("    relationships {")
    for index, row in enumerate(geometry.get("geometry_relations", [])):
        if row["predicate"] in {"References", "BoundedBy"} and row["subject_id"] in objects and row["object_id"] in objects and row.get("provenance") != "Derived":
            kind, a, b = ("ReferenceFor", "reference", "target") if row["predicate"] == "References" else ("BoundaryOf", "region", "boundary")
            lines.append(f"      relation {kind} relation{index} {{ {a} {objects[row['subject_id']]}; {b} {objects[row['object_id']]}; }}")
    for index, symmetry in enumerate(geometry.get("symmetry", [])):
        if symmetry.get("target_id") in objects:
            lines.append(f"      relation MirrorSymmetry mirror{index} {{ target {objects[symmetry['target_id']]}; frame {frames.get(symmetry.get('frame_id'), world_frame)}; planeOrigin {vector(symmetry['plane_origin'])}; planeNormal {vector(symmetry['plane_normal'])}; }}")
    lines += ["    }", "  }", "  geometryMethods {", *fact_lines]
    for instance in recipe.get("methods", []):
        if instance["id"] in hidden_methods: continue
        method = methods.get(instance["method_id"])
        if not method or instance.get("output_object_id") not in objects:
            continue
        class_name = qualified_name(library_root, library_root / method["source_path"])
        lines.append(f"    geometryObjects.{objects[instance['output_object_id']]} = module {class_name} {{")
        target = facts.get(instance["output_object_id"], {})
        provided = target.get("definition", {}).get("origin") == "Provided"
        mappings = (method.get("method_signature") or {}).get("object_mapping", {})
        for port, value in instance.get("values", {}).items():
            if value is not None:
                coordinate = re.fullmatch(r"coordinates\[([0-2])\]", mappings.get(port, ""))
                if provided and coordinate and target.get("coordinates"):
                    index = int(coordinate[1])
                    source_value = target.get("coordinate_expressions", {}).get("xyz"[index], target["coordinates"][index])
                    if str(value) == str(source_value):
                        continue
                value_text = quoted(value) if next((slot['type'] for slot in (method.get('method_signature') or {}).get('value_inputs', []) if slot['name'] == port), None) == 'PlaneSelection' else expr(value)
                lines.append(f"      {port} = {value_text};")
        for port, values in instance.get("inputs", {}).items():
            source_key = {"startPoint": "start_point_id", "endPoint": "end_point_id", "profile": "profile_id"}.get(mappings.get(port))
            if provided and source_key and values == [target.get("definition", {}).get(source_key)]:
                continue
            references = ["geometryObjects." + objects[value] for value in values if value in objects]
            if references:
                lines.append(f"      {port} = " + (references[0] if len(references) == 1 else "[" + ", ".join(references) + "]") + ";")
        lines.append("    };")
    return "\n".join([*lines, "  }", "}", ""])
