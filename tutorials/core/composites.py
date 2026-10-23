# %% Substitute a caller's values into a reusable construction
"""Expand authored method modules while preserving names and references."""
import copy
from core.model_catalog import check_identity_frame


def substitute(tree, parameters, object_names):
    if isinstance(tree, list):
        return [substitute(item, parameters, object_names) for item in tree]
    if not isinstance(tree, dict):
        return tree
    if tree.get("kind") == "ref":
        path = tree["path"]
        if path.startswith("configuration."):
            name = path.split(".", 1)[1]
            if name not in parameters:
                raise ValueError(f"Unbound composite parameter {name}")
            return copy.deepcopy(parameters[name])
        if path.startswith("geometry."):
            name = path.split(".", 1)[1]
            root, *tail = name.split(".", 1)
            if root not in object_names:
                raise ValueError(f"Unknown local geometry {root}")
            return {"kind": "ref", "path": "geometry." + object_names[root] + ("."+tail[0] if tail else "")}
    return {key: substitute(value, parameters, object_names) for key, value in tree.items()}


# %% Expand child methods, rather than replacing them with cached coordinates
def expand_composites(document, catalog):
    def expand(current, prefix, parameters, ancestors):
        check_identity_frame(current)
        output = current["signature"]["output"]
        names = {module["name"]: prefix if prefix and output and module["name"] == output["name"]
                 else ".".join(filter(None, (prefix, module["name"]))) for module in current["modules"]}
        expanded = []
        for module in current["modules"]:
            if module["class"] not in catalog:
                raise ValueError(f"Unknown class {module['class']}")
            definition = catalog[module["class"]]["document"]
            arguments = substitute(module["arguments"], parameters, names)
            if definition["operation"] is not None:
                expanded.append({"class": module["class"], "name": names[module["name"]], "arguments": arguments})
                continue
            if module["class"] in ancestors or len(ancestors) >= 8:
                raise ValueError("Cyclic or excessively nested reusable class")
            if not definition["signature"]["output"]:
                raise ValueError("A reusable class needs an output signature")
            if definition["signature"]["inputs"]:
                raise ValueError("This lesson's composites take value inputs only")
            ports = definition["signature"]["values"]
            if set(arguments) - {port["name"] for port in ports}:
                raise ValueError("Unknown composite value input")
            values = {p["name"]: p["default"] for p in definition["parameters"]}
            for port in ports:
                if port["name"] in arguments:
                    values[port["source"]] = arguments[port["name"]]
                elif port["source"] not in values:
                    raise ValueError(f"Missing composite input {port['name']}")
            expanded.extend(expand(definition, names[module["name"]], values, ancestors + [module["class"]]))
        if output and prefix and prefix not in {module["name"] for module in expanded}:
            raise ValueError("The composite output must name one of its constructed objects")
        return expanded

    result = copy.deepcopy(document)
    root_parameters = {p["name"]: {"kind": "ref", "path": "configuration."+p["name"]}
                       for p in document["parameters"]}
    result["modules"] = expand(document, "", root_parameters, [])
    return result
