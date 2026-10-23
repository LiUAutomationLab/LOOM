# %% Collect reusable definitions from the teaching library
"""Resolve signatures and build an explicit recipe without evaluating coordinates."""
import hashlib
from pathlib import Path
from core.mt_reader import parse_mt


def load_catalog(folder):
    folder = Path(folder)
    catalog = {}
    for path in sorted(folder.rglob("*.mt")):
        source = path.read_text(encoding="utf-8")
        document = parse_mt(source)
        if path.stem != document["name"]:
            raise ValueError(f"Filename must match MT class: {path}")
        name = ".".join(path.relative_to(folder).with_suffix("").parts)
        catalog[name] = {"document": document, "source": source,
                         "source_path": path.relative_to(folder).as_posix(),
                         "source_hash": hashlib.sha256(source.encode()).hexdigest()}
    if not catalog:
        raise ValueError("No MT definitions found")
    return catalog


def check_identity_frame(document):
    if len(document["frames"]) != 1:
        raise ValueError("Each teaching class needs one local identity frame")
    fields = document["frames"][0]["fields"]
    expected = {"translation": [0, 0, 0], "rotation": [0, 0, 0, 1], "scale": [1, 1, 1]}
    if set(fields) != set(expected):
        raise ValueError("Declare translation, rotation, and scale explicitly")
    for name, values in expected.items():
        tree = fields[name]
        if tree["kind"] != "list" or len(tree["items"]) != len(values):
            raise ValueError("Invalid local frame")
        if any(item["kind"] != "number" or item["value"] != value
               for item, value in zip(tree["items"], values)):
            raise ValueError("This lesson supports identity frames; position through method inputs")
        for item in tree["items"]:
            allowed = {"", "m", "mm", "cm"} if name == "translation" else {""}
            if item.get("unit", "") not in allowed:
                raise ValueError("Invalid frame units")


# %% Turn explicit method choices into typed objects and method instances
def make_recipe(document, catalog):
    check_identity_frame(document)
    objects, methods = {}, []
    for module in document["modules"]:
        if module["name"] in objects:
            raise ValueError("Duplicate object ID")
        if module["class"] not in catalog:
            raise ValueError(f"Unknown method class {module['class']}")
        definition = catalog[module["class"]]["document"]
        check_identity_frame(definition)
        signature = definition["signature"]
        if signature["output"] is None or definition["operation"] is None:
            raise ValueError(f"Expand composite {module['class']} before building a flat recipe")
        expected_type = {"pointXYZ": "Point", "pointOffset": "Point", "lineBetweenPoints": "Line",
                         "groupGeometry": "GeometryCollection"}.get(definition["operation"])
        if expected_type is None or signature["output"]["type"] != expected_type:
            raise ValueError("The operation and its declared output type must agree")
        method_id = "make_" + module["name"].replace(".", "__")
        objects[module["name"]] = {"id": module["name"], "type": signature["output"]["type"],
                                    "producer_method_instance_id": method_id}
        inputs, values = {}, {}
        allowed = {port["name"] for port in signature["inputs"] + signature["values"]}
        if set(module["arguments"]) - allowed:
            raise ValueError(f"Unknown ports on {module['name']}")
        for port in signature["inputs"]:
            tree = module["arguments"].get(port["name"])
            items = tree["items"] if tree and tree["kind"] == "list" else [tree] if tree else []
            if len(items) < port["minimum"] or port["maximum"] is not None and len(items) > port["maximum"]:
                raise ValueError(f"Wrong cardinality for {module['name']}.{port['name']}")
            if any(item["kind"] != "ref" or not item["path"].startswith("geometry.") for item in items):
                raise ValueError("Geometry inputs must reference geometry objects")
            inputs[port["name"]] = [item["path"].split(".", 1)[1] for item in items]
            if len(inputs[port["name"]]) != len(set(inputs[port["name"]])):
                raise ValueError("An input list must not repeat the same object")
        defaults = {p["name"]: p["default"] for p in definition["parameters"]}
        for port in signature["values"]:
            tree = module["arguments"].get(port["name"], defaults.get(port["source"]))
            if tree is None:
                raise ValueError(f"Missing value {module['name']}.{port['name']}")
            values[port["name"]] = tree
        methods.append({"id": method_id, "class": module["class"], "operation": definition["operation"],
                        "output_object_id": module["name"], "inputs": inputs, "values": values})
    if len({method["id"] for method in methods}) != len(methods):
        raise ValueError("Method IDs collide after naming")
    for method in methods:
        ports = catalog[method["class"]]["document"]["signature"]["inputs"]
        for port in ports:
            for identifier in method["inputs"][port["name"]]:
                if identifier not in objects:
                    raise ValueError(f"Unresolved geometry input {identifier}")
                if port["type"] != "GeometryMember" and objects[identifier]["type"] != port["type"]:
                    raise ValueError(f"Wrong geometry type at {method['id']}.{port['name']}")
    return {"name": document["name"], "parameters": document["parameters"],
            "objects": list(objects.values()), "methods": methods}
