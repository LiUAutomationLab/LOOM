"""Instantiate a library composite in an unsaved recipe without rewriting its peers."""
from __future__ import annotations

import copy
import re
from pathlib import Path

from mtstudio.language.mt_descriptor import DescriptorError, parse_descriptor
from mtstudio.language.mt_descriptor_compile import compile_descriptor
from mtstudio.language.mt_model_source import model_source
from mtstudio.language.recipe_contract import validate_recipe
from mtstudio.language.recipe_parameter_binding import normalize_recipe


def instantiate_composite(geometry: dict, recipe: dict, catalog: dict, instance_id: str, root: Path) -> dict:
    instance = next((item for item in recipe["methods"] if item["id"] == instance_id), None)
    method = next((item for item in catalog["methods"] if item["id"] == (instance or {}).get("method_id")), None)
    if not method or not method.get("composite"):
        raise DescriptorError("Select an authored composite method")
    target = next((item for item in recipe["objects"] if item["id"] == instance["output_object_id"]), None)
    if not target or target["type"] not in method["kg1_types"]:
        raise DescriptorError("Composite output type does not match its object")
    owner = recipe["owner_id"]
    fact = next((item for item in geometry.get("geometry_objects", []) if item["id"] == target["id"]), target)
    temporary_geometry = {"component_id": owner, "parameters": geometry.get("parameters", []),
        "coordinate_frames": geometry.get("coordinate_frames", []),
        "geometry_objects": [{"id": target["id"], "label": target["label"], "type": target["type"],
            "frame_id": fact.get("frame_id", "product_global"),
            "definition": {}}], "geometry_relations": []}
    temporary_recipe = {**recipe, "objects": [target], "methods": [instance], "composites": []}
    architecture = {"product": {"id": "compositePreview", "label": "Composite preview"},
                    "functions": [{"id": "compose", "label": "Describe composite geometry"}],
                    "components": [{"id": owner, "label": owner, "quantity": 1, "role": "Composite geometry", "function_ids": ["compose"]}]}
    source = model_source(architecture, temporary_geometry, temporary_recipe, catalog, root)
    compiled = compile_descriptor(parse_descriptor(source), catalog, goal_revision_id=recipe["goal_revision_id"])
    compiled_recipe = compiled["recipe"]
    parent = next(item for item in compiled_recipe["methods"] if item["output_object_id"] == target["id"])
    original_parent = parent["id"]
    renamed = {item["id"]: instance_id if item["id"] == original_parent else instance_id + "_inside_" + item["id"]
               for item in compiled_recipe["methods"]}

    def remap(value):
        if isinstance(value, list): return [remap(item) for item in value]
        if isinstance(value, dict): return {renamed.get(key, key): remap(item) for key, item in value.items()}
        if isinstance(value, str):
            if value in renamed: return renamed[value]
            return re.sub(r"\b[A-Za-z_]\w*\b", lambda match: renamed.get(match[0], match[0]), value)
        return value

    compiled_recipe = remap(compiled_recipe)
    facts = {item["id"]: remap(item) for item in compiled["geometry"]["geometry_objects"]}
    old_groups = [item for item in recipe.get("composites", []) if item["output_object_id"] == target["id"]]
    removed_objects = {value for group in old_groups for value in group["member_object_ids"]}
    removed_methods = {value for group in old_groups for value in group["member_method_ids"]} | {instance_id}
    remaining_objects = [item for item in recipe["objects"] if item["id"] not in removed_objects and item["id"] != target["id"]]
    remaining_methods = [item for item in recipe["methods"] if item["id"] not in removed_methods]
    if {item["id"] for item in remaining_objects} & {item["id"] for item in compiled_recipe["objects"]}:
        raise DescriptorError("Composite child identity collides with existing geometry")
    new_objects = [{**facts[item["id"]], **item, "origin": target.get("origin", "Generated") if item["id"] == target["id"] else "Generated",
                    "required": target.get("required", False) if item["id"] == target["id"] else False} for item in compiled_recipe["objects"]]
    result = {**copy.deepcopy(recipe), "objects": [*remaining_objects, *new_objects],
        "methods": [*remaining_methods, *compiled_recipe["methods"]],
        "composites": [*[item for item in recipe.get("composites", []) if item not in old_groups], *compiled_recipe["composites"]],
        "value_bindings": [*[item for item in recipe.get("value_bindings", []) if item["method_instance_id"] not in removed_methods], *compiled_recipe["value_bindings"]]}
    result = normalize_recipe(result, geometry)
    problems = validate_recipe(result, catalog)
    if problems:
        raise DescriptorError("; ".join(problems))
    return result
