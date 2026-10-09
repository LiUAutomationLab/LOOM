from __future__ import annotations

import copy
import hashlib
import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from studio_library import library_inventory
from studio_library_workspace import evaluate_library_workspace, library_workspace
from studio_server import StudioHandler


ROOT = Path(__file__).resolve().parents[1] / "model_library"
POINT = "Standard Library/Geometry/02Points/PointXYZ.mt"
RECTANGLE = "Standard Library/Geometry/05Profiles/RectangleProfile2.mt"


class LibraryWorkspaceTests(unittest.TestCase):
    def test_all_current_files_open_without_modifying_the_library(self):
        before = {path: hashlib.sha256(path.read_bytes()).digest() for path in ROOT.rglob("*.mt")}
        for entry in library_inventory(ROOT):
            with self.subTest(path=entry["source_path"]):
                workspace = library_workspace(ROOT, entry["source_path"])
                self.assertEqual(workspace["entry"]["source_path"], entry["source_path"])
                self.assertTrue(workspace["recipe"]["objects"])
                self.assertEqual(workspace["recipe"]["goal_revision_id"], 0)
                self.assertEqual(workspace["catalog"]["catalog_revision_id"], 0)
        self.assertEqual(before, {path: hashlib.sha256(path.read_bytes()).digest() for path in ROOT.rglob("*.mt")})

    def test_typed_point_defaults_are_bound_and_editable(self):
        workspace = library_workspace(ROOT, POINT)
        self.assertFalse(workspace["definition_only"])
        self.assertEqual(len(workspace["recipe"]["value_bindings"]), 3)
        self.assertTrue(all(row["status"] == "Bound" for row in workspace["recipe"]["parameters"]))
        result = evaluate_library_workspace(ROOT, {"source_path": POINT, "parameter_values": {"geometry_x": 2.5}})
        self.assertEqual(result["wireframe"]["points"][0]["coordinates"], [2.5, 0., 0.])
        self.assertEqual(result["wireframe"]["edges"], [])

    def test_rectangle_uses_parameter_units_and_domains(self):
        workspace = library_workspace(ROOT, RECTANGLE)
        self.assertEqual(workspace["metadata"]["usage"], "Template")
        self.assertGreaterEqual(len(workspace["recipe"]["value_bindings"]), 6)
        cx = next(row for row in workspace["geometry"]["parameters"] if row["label"] == "cx")
        self.assertEqual((cx["minimum"], cx["maximum"]), (0., 1.))
        result = evaluate_library_workspace(ROOT, {"source_path": RECTANGLE, "parameter_values": {"geometry_lx": 2000}})
        self.assertEqual(len(result["wireframe"]["points"]), 4)
        self.assertEqual(len(result["wireframe"]["edges"]), 4)
        self.assertEqual(max(row["coordinates"][0] for row in result["wireframe"]["points"]), 2.)
        self.assertEqual(result["wireframe"]["unit"], "m")

    def test_explicit_legacy_point_line_connections_are_preserved(self):
        path = "Standard Library/Geometry/09Examples/01PointAndLine/PointLineExample.mt"
        result = evaluate_library_workspace(ROOT, {"source_path": path, "parameter_values": {"geometry_end_x": 7}})
        self.assertEqual(len(result["wireframe"]["points"]), 2)
        self.assertEqual(len(result["wireframe"]["edges"]), 1)
        self.assertIn([7., 2., 0.], [row["coordinates"] for row in result["wireframe"]["points"]])

    def test_missing_inputs_do_not_invent_geometry(self):
        path = "Standard Library/Geometry/04Curves/TwoPointLine.mt"
        workspace = library_workspace(ROOT, path)
        self.assertEqual(set(workspace["recipe"]["methods"][0]["inputs"]), {'startPoint', 'endPoint'})
        result = evaluate_library_workspace(ROOT, {"source_path": path})
        self.assertEqual(result['wireframe']['points'], [])
        self.assertTrue(result['warnings'])

    def test_non_geometric_classes_keep_modules_and_parameters(self):
        path = "Standard Library/Engineering/02Aircraft/Wing.mt"
        workspace = library_workspace(ROOT, path)
        self.assertTrue(workspace["definition_only"])
        self.assertEqual(len(workspace["geometry"]["parameters"]), 5)
        self.assertGreater(len(workspace["recipe"]["objects"]), 1)
        result = evaluate_library_workspace(ROOT, {"source_path": path})
        self.assertEqual(result["wireframe"], {"points": [], "edges": []})
        self.assertIn("No geometric realization", result["warnings"][0])

    def test_unrecognized_quantity_types_are_retained_read_only(self):
        workspace = library_workspace(ROOT, "Standard Library/Production/03Robots/Robot.mt")
        self.assertTrue(any(row.get("editable") is False for row in workspace["geometry"]["parameters"]))

    def test_foreign_recipe_and_path_are_rejected(self):
        workspace = library_workspace(ROOT, POINT)
        recipe = copy.deepcopy(workspace["recipe"])
        recipe["owner_id"] = "saved_product"
        with self.assertRaisesRegex(ValueError, "does not match"):
            evaluate_library_workspace(ROOT, {"source_path": POINT, "recipe": recipe})
        with self.assertRaises(ValueError):
            library_workspace(ROOT, "../studio_server.py")


class LibraryWorkspaceHTTPTests(unittest.TestCase):
    def test_workspace_and_evaluation_work_without_a_database(self):
        class ReadOnlyHandler(StudioHandler):
            library_root = ROOT
            kg2_store = SimpleNamespace(load_catalog=lambda: None)

            def log_message(self, format, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), ReadOnlyHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{server.server_port}"
        try:
            with urlopen(base + "/api/library/workspace?" + urlencode({"path": RECTANGLE}), timeout=5) as response:
                workspace = json.loads(response.read())
            self.assertEqual(workspace["metadata"]["usage"], "Template")
            payload = {"source_path": RECTANGLE, "parameter_values": {"geometry_ly": 1500}}
            request = Request(base + "/api/library/evaluate", data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
            with urlopen(request, timeout=5) as response:
                result = json.loads(response.read())
            self.assertEqual(max(row["coordinates"][1] for row in result["wireframe"]["points"]), 1.5)
            with self.assertRaises(HTTPError) as error:
                urlopen(base + "/api/library/workspace?" + urlencode({"path": "../studio_server.py"}), timeout=5)
            self.assertEqual(error.exception.code, 400)
            error.exception.close()
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
