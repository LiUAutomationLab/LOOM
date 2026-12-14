"""Generate native MT from the current workspace, never a second saved model."""
from __future__ import annotations

import json
import re
import ast

from mtstudio.language.mt_descriptor import qualified_name
from pathlib import Path
from mtstudio.language.mt_expressions import simplify_expression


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


def model_source(architecture: dict, geometry: dict | None, recipe: dict | None, catalog: dict, library_root: Path, *, direct_modules=False) -> str:
    geometry, recipe = geometry or {}, recipe or {}
    owner = geometry.get("component_id", recipe.get("owner_id", "component"))

    def symbol(value):
        name = str(value).removeprefix(owner + "_")
        name = re.sub(r"[^a-zA-Z0-9_]", "_", name)
        return name if name and not name[0].isdigit() else "n_" + name

    symbols = model_symbols(geometry, recipe)
    parameters, objects, frames = (symbols[key] for key in ("parameters", "objects", "frames"))
    parameter_kinds = {row["id"]: row.get("type", "Real") for row in geometry.get("parameters", [])}
    internal_frames = {key for group in recipe.get('composites', []) for key in group.get('member_frame_ids', [])}
    public_frames = [row for row in geometry.get('coordinate_frames', []) if row['id'] not in internal_frames]
    placements = geometry.get('placements', [])
    if placements:
        raise ValueError('Cannot export placement-based geometry: ' + ', '.join(row['id'] for row in placements))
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
    recipe_objects = {item["id"]: item for item in recipe.get("objects", [])}
    methods = {item["id"]: item for item in catalog.get("methods", [])}
    groups = recipe.get("composites", [])
    group_by_method = {item["method_instance_id"]: item for item in groups}
    group_by_object = {item["output_object_id"]: item for item in groups}
    instances = {item["id"]: item for item in recipe.get("methods", [])}
    hidden_objects, hidden_methods = set(), set()
    for instance in instances.values():
        if methods.get(instance['method_id'], {}).get('formal_input'):
            hidden_methods.add(instance['id'])
            hidden_objects.add(instance['output_object_id'])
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
            if identifier not in group.get("explicit_method_ids", []) and all(current.get(key) == initial.get(key) for key in ("method_id", "output_object_id", "values", "inputs", "input_port_bindings", "value_port_bindings")):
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
                    return ast.parse("geometry." + name, mode="eval").body
                return node
            class References(ast.NodeTransformer):
                def visit_Call(self, node):
                    if isinstance(node.func, ast.Name) and node.func.id == "input" and len(node.args) == 1:
                        mapped = input_ref(node.args[0])
                        if mapped is not node.args[0]: return mapped
                    if isinstance(node.func, ast.Name) and node.func.id in {"planeCoord", "planeComponent"}:
                        node.args[0] = input_ref(node.args[0])
                    return self.generic_visit(node)
            tree = References().visit(tree)
            # Recipe strings hold lengths in metres and angles in radians without units. MT refuses `w + 1.0`, so a
            # bare number added to (or subtracted from) a length or an angle is written with its unit.
            def dimension_of(node):
                if isinstance(node, ast.Name) and node.id in parameter_kinds:
                    return {"Length": "m", "Angle": "rad"}.get(parameter_kinds[node.id])
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in {"coord", "anchor", "planeCoord", "planeComponent"}:
                    return "m"
                if isinstance(node, ast.UnaryOp):
                    return dimension_of(node.operand)
                if isinstance(node, ast.BinOp):
                    left, right = dimension_of(node.left), dimension_of(node.right)
                    if isinstance(node.op, (ast.Add, ast.Sub)): return left or right
                    if isinstance(node.op, ast.Mult): return left or right
                    if isinstance(node.op, ast.Div): return None if left and left == right else left
                return None
            class Units(ast.NodeTransformer):
                def visit_BinOp(self, node):
                    self.generic_visit(node)
                    if isinstance(node.op, (ast.Add, ast.Sub)):
                        for side, other in (("left", node.right), ("right", node.left)):
                            item = getattr(node, side)
                            unit = dimension_of(other)
                            if unit and isinstance(item, ast.Constant) and type(item.value) in {int, float}:
                                setattr(node, side, ast.Call(ast.Name("__unit_" + unit), [item], []))
                    return node
            tree = Units().visit(tree)
            text = ast.unparse(ast.fix_missing_locations(tree))
            text = re.sub(r"__unit_(m|rad)\(([^()]+)\)", r"\2 \1", text)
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
            props += " geometry geometry;"
        lines.append(f"    component {item['id']} {{ {props} }}")
    for item in architecture.get("physical_relationships", []):
        lines.append(f"    relationship {item['relationship_kind']} {item['id']} {{ from {item['source_component_id']}; to {item['target_component_id']}; role {quoted(item.get('role', ''))}; }}")
    lines += ["  }", "  geometry {", "    conventions { lengthUnit m; angleUnit rad; handedness Right; }"]
    if new_world:
        lines.append(f"    frame CoordinateFrame {world_frame} {{ translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }}")
    for item in public_frames:
        transform = item.get("transform_to_parent", {})
        lines.append(f"    frame CoordinateFrame {frames[item['id']]} {{")
        parent_id = item.get("parent_id", item.get("parent_frame_id"))
        if parent_id in frames:
            lines.append(f"      parent {frames[parent_id]};")
        lines += [f"      translation {expr(transform.get('translation_expressions', transform.get('translation', [0, 0, 0])))};",
                  f"      rotation {vector(transform.get('rotation_quaternion_xyzw', [0, 0, 0, 1]))};",
                  f"      scale {expr(transform.get('scaling_expressions', transform.get('scaling', [1, 1, 1])))};", "    }"]
    def geometry_reference(value, instance=None, endpoint=None):
        # Extraction can move a previously public primitive into a class. Its
        # old endpoint must now go through that class's declared export.
        if endpoint and endpoint.get('instance_id') in hidden_methods:
            endpoint = None
        if not endpoint:
            ancestors = set()
            parent = (instance or {}).get('composite_parent')
            while parent and parent not in ancestors:
                ancestors.add(parent)
                parent = instances.get(parent, {}).get('composite_parent')
            candidate = next(((group, name) for group in groups if group['method_instance_id'] not in ancestors
                for name, object_id in group.get('exposed_ports', {}).items() if object_id == value), None)
            if candidate:
                group, name = candidate
                endpoint = {'instance_id': group['method_instance_id'], 'port_id': name, 'object_id': value}
        producer = instances.get((endpoint or {}).get('instance_id'))
        if endpoint and producer and endpoint.get('object_id') == value:
            return 'geometry.' + objects[producer['output_object_id']] + '.' + endpoint['port_id']
        producer = next((row for row in instances.values() if row['output_object_id'] == value), None)
        if producer:
            primary = methods[producer['method_id']]['method_signature']['output']
            if not primary.get('internal'):
                return 'geometry.' + objects[value] + '.' + primary['name']
        return 'geometry.' + objects[value]

    def method_lines(instance, indent="      ", *, direct=False):
        method = methods.get(instance["method_id"])
        if not method or instance.get("output_object_id") not in objects:
            return []
        class_name = method.get('authoring_class', qualified_name(library_root, library_root / method["source_path"]))
        output_id = instance["output_object_id"]
        internal_override = direct and '.' in objects[output_id]
        declaration = (f"geometry.{objects[output_id]} = module {class_name} {instance['id']}" if internal_override else
                       f"{'module' if direct else 'method'} {class_name}{' ' + objects[output_id] if direct else ''}")
        result = [f"{indent}{declaration} {{"]
        target = facts.get(instance["output_object_id"], {})
        label = recipe_objects.get(output_id, target).get("label")
        if direct and label and not internal_override:
            result.append(f"{indent}  label {quoted(label)};")
        provided = target.get("definition", {}).get("origin") == "Provided"
        mappings = (method.get("method_signature") or {}).get("object_mapping", {})
        for port, value in instance.get("values", {}).items():
            if value is None:
                continue
            coordinate = re.fullmatch(r"coordinates\[([0-2])\]", mappings.get(port, ""))
            if provided and coordinate and target.get("coordinates"):
                index = int(coordinate[1])
                source_value = target.get("coordinate_expressions", {}).get("xyz"[index], target["coordinates"][index])
                if str(value) == str(source_value):
                    continue
            endpoint = instance.get('value_port_bindings', {}).get(port)
            if endpoint and endpoint['instance_id'] in instances:
                producer = instances[endpoint['instance_id']]
                formal = methods[producer['method_id']].get('formal_input')
                address = ('inputs.' + objects[producer['output_object_id']].removeprefix('__input_') if formal else
                           'geometry.' + objects[producer['output_object_id']] + '.' + endpoint['port_id'])
                result.append(f"{indent}  {port} = {address};")
                continue
            value_text = quoted(value) if next((slot['type'] for slot in (method.get('method_signature') or {}).get('value_inputs', []) if slot['name'] == port), None) == 'PlaneSelection' else expr(value)
            value_type = next((slot['type'] for slot in (method.get('method_signature') or {}).get('value_inputs', []) if slot['name'] == port), None)
            if value_type in {'Length', 'Angle'} and re.fullmatch(r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?', value_text, re.I):
                value_text += ' m' if value_type == 'Length' else ' rad'
            result.append(f"{indent}  {port} = {value_text};")
        for port, values in instance.get("inputs", {}).items():
            source_key = {"startPoint": "start_point_id", "endPoint": "end_point_id", "profile": "profile_id"}.get(mappings.get(port))
            if provided and source_key and values == [target.get("definition", {}).get(source_key)]:
                continue
            references = []
            bindings = instance.get('input_port_bindings', {}).get(port, [])
            for index, value in enumerate(values):
                if value not in objects:
                    continue
                endpoint = bindings[index] if index < len(bindings) else None
                references.append(geometry_reference(value, instance, endpoint))
            if references:
                result.append(f"{indent}  {port} = " + (references[0] if len(references) == 1 else "[" + ", ".join(references) + "]") + ";")
        if method.get('collection'):
            from mtstudio.language.mt_collection_components import expression_source
            config = method['collection']
            result.append(f"{indent}  itemType = {config['item_type']};")
            if config['method']:
                result.append(f"{indent}  method = {config['method']};")
                captured, ordinary = {}, []
                for line in result:
                    match = re.match(r'\s*(\w+)\s*=\s*(.*);$', line)
                    if match and match[1] in config['capture_names']: captured[match[1]] = match[2]
                    else: ordinary.append(line)
                fields = {k: expression_source(v) for k, v in config['per_item'].items()}
                fields.update(captured)
                result = [*ordinary, f"{indent}  bindings = {{" + ', '.join(k + ': ' + v for k, v in fields.items()) + '};']
        return [*result, f"{indent}}};"]

    fact_lines = []
    rendered_methods = set()
    for item in recipe.get("objects", geometry.get("geometry_objects", [])):
        if item["id"] in hidden_objects: continue
        fact = facts.get(item["id"], item)
        definition = fact.get("definition", {})
        produced = bool(item.get("producer_method_instance_id"))
        origin = definition.get("origin", "Derived" if produced or item.get("origin") == "Generated" else "Provided")
        state = "Resolved" if produced or fact.get("coordinates") is not None or definition.get("state") == "Resolved" else "Placeholder"
        instance = instances.get(item.get("producer_method_instance_id"))
        if direct_modules and instance and instance["id"] not in hidden_methods and origin == "Derived":
            embedded = method_lines(instance, "    ", direct=True)
            if embedded:
                lines.extend(embedded)
                rendered_methods.add(instance["id"])
                continue
        frame_id = (group_by_object.get(item["id"], {}).get("frame_id")
                    or fact.get("frame_id"))
        frame = frames.get(frame_id, world_frame) if item["type"] != "Point" else world_frame
        if frame != world_frame:
            raise ValueError('Cannot export placement-based geometry; use method inputs')
        spatial = f" frame {frame};"
        lines += [f"    object {item['type']} {objects[item['id']]} {{", f"      owner {owner}; label {quoted(item['label'])}; origin {origin}; state {state};{spatial}"]
        def fact_line(key, value):
            fact_lines.append(f"    geometry.{objects[item['id']]}.{key} = {value};")
        if (not produced or origin == "Provided") and fact.get("coordinates") is not None:
            fact_line("coordinates", expr([fact.get('coordinate_expressions', {}).get(axis, value) for axis, value in zip('xyz', fact['coordinates'])]))
        for key in ("samples", "xSize", "ySize", "depth", "direction", "profileScale"):
            if key in definition and item["id"] not in group_by_object:
                fact_line(key, expr(definition.get('expressions', {}).get(key, definition[key])))
        for key in ("representation", "plane", "closure"):
            if key in definition and item["id"] not in group_by_object:
                fact_line(key, quoted(definition[key]))
        for key, target in (("profile", "profile_id"), ("anchorPoint", "anchor_point_id"),
                            ("startPoint", "start_point_id"), ("endPoint", "end_point_id")):
            if definition.get(target) in objects and (not produced or origin == "Provided" or key == "profile"):
                fact_line(key, geometry_reference(definition[target], instance))
        profile_id = definition.get("profile_frame_id")
        if profile_id in frames:
            profile_frame = frames[profile_id]
            if profile_frame != world_frame:
                raise ValueError('Cannot export placed profile; use method inputs')
            lines.append(f"      profileFrame {profile_frame};")
        if fact.get("external_ref", {}).get("source_id"):
            lines.append(f"      sourceId {quoted(fact['external_ref']['source_id'])};")
        members = sorted((row for row in geometry.get("geometry_relations", []) if row["subject_id"] == item["id"] and row["predicate"] == "OrderedMember"), key=lambda row: row.get("sequence_index") or 0)
        if members and item["id"] not in group_by_object:
            lines.append("      members [" + ", ".join(geometry_reference(row["object_id"], instance) for row in members) + "];" )
        if instance and instance["id"] not in hidden_methods:
            embedded = method_lines(instance)
            if embedded:
                lines.extend(embedded)
                rendered_methods.add(instance["id"])
        lines.append("    }")
    lines.append("    relationships {")
    for index, row in enumerate(geometry.get("geometry_relations", [])):
        if row["predicate"] in {"References", "BoundedBy"} and row["subject_id"] in objects and row["object_id"] in objects and row.get("provenance") != "Derived":
            kind, a, b = ("ReferenceFor", "reference", "target") if row["predicate"] == "References" else ("BoundaryOf", "region", "boundary")
            lines.append(f"      relation {kind} relation{index} {{ {a} {objects[row['subject_id']]}; {b} {objects[row['object_id']]}; }}")
    for index, symmetry in enumerate(geometry.get("symmetry", [])):
        if symmetry.get("target_id") in objects:
            symmetry_frame = frames.get(symmetry.get('frame_id'), world_frame)
            if symmetry_frame != world_frame:
                raise ValueError('Cannot export placed symmetry; use the local frame')
            lines.append(f"      relation MirrorSymmetry mirror{index} {{ target {objects[symmetry['target_id']]}; frame {symmetry_frame}; planeOrigin {vector(symmetry['plane_origin'])}; planeNormal {vector(symmetry['plane_normal'])}; }}")
    lines += ["    }", *fact_lines]
    for instance in recipe.get("methods", []):
        if instance["id"] not in hidden_methods and instance["id"] not in rendered_methods:
            raise ValueError(f"Cannot export method {instance['id']} without its geometry object")
    return "\n".join([*lines, "  }", "}", ""])
