"""Expand authored MT point/line composites using immutable catalog snapshots."""
from __future__ import annotations

import copy
import re

from mt_descriptor import DescriptorError, reference


def method_class(catalog, class_name):
    matches = [item for item in catalog.get("methods", []) if item.get("selectable")
               and ".".join(re.sub(r"^\d+", "", part) for part in item["source_path"].removesuffix(".mt").split("/")) == class_name]
    if len(matches) != 1:
        raise DescriptorError(f"Unavailable or ambiguous method class {class_name}")
    return matches[0]


def expand_composites(descriptor, catalog):
    result = copy.deepcopy(descriptor)
    expanded = set()
    groups = []
    while True:
        candidates = [module for module in result["methods"] if module["id"] not in expanded]
        if not candidates:
            break
        for module in candidates:
            expanded.add(module["id"])
            method = method_class(catalog, module["class"])
            body = method.get("composite")
            if not body:
                continue
            ancestors = module.get("composite_ancestors", [])
            if method["id"] in ancestors or len(ancestors) >= 8:
                raise DescriptorError("Cyclic or excessively nested composite method")
            signature = method["method_signature"]
            root = signature["output"]["name"]
            target = next(item["target"].removeprefix("geometryObjects.") for item in result["realizations"] if item["method"] == module["id"])
            host = next((item for item in result["objects"] if item["id"] == target), None)
            if host is None:
                raise DescriptorError(f"Composite target {target} is not declared")
            original = next((item for item in body["objects"] if item["id"] == root), None)
            if original is None or original["type"] != host["type"]:
                raise DescriptorError("Composite output must name a matching declared geometry object")
            bindings = {item["target"].removeprefix("geometryMethods."): item["expression"] for item in result["method_bindings"]}
            parameters = {item["id"]: item for item in body["parameters"]}
            ports = {item["name"]: item for item in signature["value_inputs"]}
            borrowed = {}
            for spec in signature["geometry_inputs"]:
                expression = bindings.get(module['id'] + '.' + spec['name'])
                if expression is None or expression.get('kind') != 'ref':
                    raise DescriptorError(f"Missing composite geometry input {module['id']}.{spec['name']}")
                borrowed[spec['name']] = reference(expression).removeprefix('geometryObjects.')
            for port, spec in ports.items():
                parameter_name = (spec.get("source") or "").removeprefix("configuration.")
                parameter = parameters.get(parameter_name)
                key = module["id"] + "." + port
                if key not in bindings:
                    if not parameter:
                        raise DescriptorError(f"Missing composite input {key}")
                    result["method_bindings"].append({"target": key, "expression": copy.deepcopy(parameter["default"])})
            symbols = {item["id"]: target if item["id"] == root else target + "." + item["id"]
                       for key in ("objects", "frames") for item in body[key]}
            symbols.update(borrowed)
            method_ids = {item["id"]: module["id"] + "__" + item["id"] for item in body["methods"]}

            def qualify(value):
                if isinstance(value, list): return [qualify(item) for item in value]
                if not isinstance(value, dict): return value
                if value.get("kind") == "ref":
                    path = reference(value)
                    if path.startswith("configuration."):
                        parameter_name = path.removeprefix("configuration.")
                        port = next((key for key, spec in ports.items() if spec.get("source") == path), None)
                        if port is None:
                            raise DescriptorError(f"Composite configuration {parameter_name} is not a declared input")
                        return {"kind": "method_value", "method": module["id"], "port": port, "type": ports[port]["type"]}
                    path = path.removeprefix("geometryObjects.")
                    for symbol in sorted(symbols, key=len, reverse=True):
                        if path == symbol or path.startswith(symbol + "."):
                            if path == symbol and any(frame['id'] == symbol for frame in body['frames']):
                                return {'kind': 'ref', 'path': symbols[symbol].split('.')}
                            return {"kind": "ref", "path": ["geometryObjects", *symbols[symbol].split("."), *path[len(symbol):].strip(".").split(".")] if path != symbol else ["geometryObjects", *symbols[symbol].split(".")]}
                return {key: qualify(item) for key, item in value.items()}

            host["properties"] = {**qualify(copy.deepcopy(original["properties"])), **host["properties"]}
            for port, spec in ports.items():
                host["properties"].setdefault(port, {"kind": "method_value", "method": module["id"], "port": port, "type": spec["type"]})
            group = {"method": module["id"], "target": target, "members": [], "methods": [], "checks": [], "explicit_methods": [], 'frames': [symbols[frame['id']] for frame in body['frames']]}
            declared = {item["id"]: item for item in result["objects"]}
            authored_targets = {item["target"].removeprefix("geometryObjects.") for item in result["realizations"]}
            for item in body["objects"]:
                if item["id"] == root or item['id'] in borrowed: continue
                identifier = symbols[item["id"]]
                properties = qualify(copy.deepcopy(item["properties"]))
                for key in ("frame", "owner"):
                    if key not in properties and key in host["properties"]:
                        properties[key] = copy.deepcopy(host["properties"][key])
                if identifier in declared:
                    if declared[identifier]["type"] != item["type"]:
                        raise DescriptorError(f"Composite child type mismatch at {identifier}")
                    declared[identifier]["properties"] = {**properties, **declared[identifier]["properties"]}
                else:
                    result["objects"].append({**item, "id": identifier, "properties": properties})
                group["members"].append(identifier)
            for frame in body["frames"]:
                row = qualify(copy.deepcopy(frame)); row["id"] = symbols[frame["id"]]
                result["frames"].append(row)
            child_realizations = {item["method"]: item["target"].removeprefix("geometryObjects.") for item in body["realizations"]}
            for child in body["methods"]:
                child_target = symbols[child_realizations[child["id"]]]
                if child_target in authored_targets:
                    explicit_id = next(item["method"] for item in result["realizations"] if item["target"].removeprefix("geometryObjects.") == child_target)
                    group["methods"].append(explicit_id)
                    group["explicit_methods"].append(explicit_id)
                    next(item for item in result["methods"] if item["id"] == explicit_id)["composite_parent"] = module["id"]
                    continue
                row = copy.deepcopy(child)
                row.update(id=method_ids[child["id"]], target="geometryObjects." + child_target,
                           composite_parent=module["id"], composite_ancestors=[*ancestors, method["id"]])
                result["methods"].append(row)
                result["realizations"].append({"target": row["target"], "method": row["id"]})
                group["methods"].append(row["id"])
            for binding in body["method_bindings"]:
                alias, port = binding["target"].split(".", 1)
                if method_ids[alias] not in group["methods"]: continue
                result["method_bindings"].append({"target": method_ids[alias] + "." + port, "expression": qualify(binding["expression"])})
            existing_bindings = {item["target"] for item in result["bindings"]}
            for binding in body["bindings"]:
                target_ref = qualify({"kind": "ref", "path": binding["target"].split(".")})
                qualified_target = reference(target_ref)
                if qualified_target not in existing_bindings:
                    result["bindings"].append({"target": qualified_target, "expression": qualify(binding["expression"])})
            for parameter_name, parameter in parameters.items():
                if parameter.get("domain"):
                    port = next((key for key, spec in ports.items() if spec.get("source") == "configuration." + parameter_name), None)
                    if port:
                        group["checks"].append({"kind": "range", "expression": qualify({"kind": "ref", "path": ["configuration", parameter_name]}), "bounds": parameter["domain"]})
            group["checks"].extend(qualify(copy.deepcopy(body.get("constraints", []))))
            group['exposed_ports'] = {port['name']: symbols.get(port['source'], target + '.' + port['source']) for port in signature.get('output_ports', [])}
            groups.append(group)
            if len(result["objects"]) > 2000 or len(result["methods"]) > 2000:
                raise DescriptorError("Composite expansion exceeds the 2000-object/method limit")
    result["composites"] = groups
    return result
