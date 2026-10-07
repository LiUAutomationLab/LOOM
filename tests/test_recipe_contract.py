from __future__ import annotations

import unittest

from recipe_contract import seed_recipe, validate_recipe


CATALOG = {
    "catalog_revision_id": 1,
    "methods": [{
        "id": "method_surface",
        "mt_name": "SurfaceMethod",
        "selectable": True,
        "kg1_types": ["Surface"],
        "method_signature": {
            "geometry_inputs": [
                {"name": "profiles", "type": "Profile", "minimum": 2, "maximum": 2},
            ],
            "value_inputs": [],
            "output": {"name": "surface", "type": "Surface"},
        },
    }],
}


class RecipeContractTests(unittest.TestCase):
    def test_seed_contains_goals_but_no_automatic_method_choice(self) -> None:
        recipe = seed_recipe(
            "Component", "rudder", 4, 1,
            {
                "parameters": [{
                    "id": "rudder_height", "label": "Rudder height",
                    "type": "Length", "default_value": 2.5, "unit": "m",
                    "measurement_kind": "Distance", "provenance": "Defaulted",
                }],
                "geometry_objects": [{
                    "id": "rudder_surface", "type": "Surface",
                    "label": "Rudder surface",
                }],
            },
        )
        self.assertEqual(recipe["methods"], [])
        self.assertIsNone(recipe["objects"][0]["producer_method_instance_id"])
        self.assertEqual(recipe["parameters"][0]["status"], "Unbound")
        self.assertEqual(recipe["coordinate_frame"]["parent_frame_id"], "product_global")

    def test_explicit_complete_recipe_validates(self) -> None:
        recipe = {
            "scope": "Component", "owner_id": "rudder",
            "goal_revision_id": 4, "catalog_revision_id": 1,
            "objects": [
                {"id": "surface", "type": "Surface", "label": "Surface", "origin": "Goal", "required": True, "producer_method_instance_id": "make_surface"},
                {"id": "root", "type": "Profile", "label": "Root", "origin": "Existing", "required": False, "producer_method_instance_id": None},
                {"id": "tip", "type": "Profile", "label": "Tip", "origin": "Existing", "required": False, "producer_method_instance_id": None},
            ],
            "methods": [{
                "id": "make_surface", "method_id": "method_surface",
                "output_object_id": "surface", "inputs": {"profiles": ["root", "tip"]},
                "values": {},
            }],
        }
        self.assertEqual(validate_recipe(recipe, CATALOG, complete=True), [])

    def test_duplicate_connector_binding_is_rejected(self) -> None:
        recipe = {
            "scope": "Component", "owner_id": "rudder",
            "goal_revision_id": 4, "catalog_revision_id": 1,
            "objects": [
                {"id": "surface", "type": "Surface", "label": "Surface", "origin": "Goal", "required": True, "producer_method_instance_id": "make_surface"},
                {"id": "root", "type": "Profile", "label": "Root", "origin": "Existing", "required": False, "producer_method_instance_id": None},
            ],
            "methods": [{
                "id": "make_surface", "method_id": "method_surface",
                "output_object_id": "surface", "inputs": {"profiles": ["root", "root"]},
                "values": {},
            }],
        }
        self.assertIn(
            "make_surface.profiles: the same object cannot be connected more than once",
            validate_recipe(recipe, CATALOG),
        )


if __name__ == "__main__":
    unittest.main()
