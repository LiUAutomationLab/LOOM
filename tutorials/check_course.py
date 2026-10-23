"""Run the standalone teaching core's checks: python -B check_course.py."""
import copy
import hashlib
from pathlib import Path
import sqlite3
import tempfile
import json
import unittest

from core.mt_reader import Parser, parse_mt
from core.model_catalog import load_catalog, make_recipe
from core.composites import expand_composites
from core.geometry import evaluate_expression, evaluate_recipe
from core.knowledge import connect_index, graph_from_sql, index_class, index_library, find_producers, export_graph, graph_svg

ROOT = Path(__file__).resolve().parent


class CourseChecks(unittest.TestCase):
    def setUp(self):
        self.catalog = load_catalog(ROOT / "examples")
        self.document = self.catalog["Lesson.LineExample"]["document"]
        self.recipe = make_recipe(self.document, self.catalog)

    def test_precedence_units_and_dimensions(self):
        tree = Parser("1 m + 250 mm * 2").expression()
        quantity = evaluate_expression(tree, {})
        self.assertEqual((quantity.value, quantity.dimension), (1.5, "length"))
        self.assertEqual(evaluate_expression(Parser("2 m / 500 mm").expression(), {}).value, 4)
        with self.assertRaises(ValueError):
            evaluate_expression(Parser("1 m + 2 deg").expression(), {})
        with self.assertRaises(ValueError):
            evaluate_expression(Parser("1 m / 0").expression(), {})

    def test_parser_rejects_unsupported_duplicate_and_unfinished_input(self):
        for text in ("MT A { bad {} }", "MT A { configuration { parameter Length x default 1 m; parameter Length x default 2 m; } }",
                     "MT A {", "MT A {} trailing"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse_mt(text)

    def test_recipe_checks_names_types_cardinality_and_operation(self):
        source = self.catalog["Lesson.LineExample"]["source"]
        for text in (source.replace("geometry.a", "geometry.missing"),
                     source.replace("startPoint = geometry.a", "startPoint = geometry.edge"),
                     source.replace("startPoint = geometry.a;", "")):
            with self.subTest(source=text), self.assertRaises(ValueError):
                make_recipe(parse_mt(text), self.catalog)
        broken_catalog = copy.deepcopy(self.catalog)
        broken_catalog["Geometry.Points.PointXYZ"]["document"]["signature"]["output"]["type"] = "Line"
        with self.assertRaises(ValueError):
            make_recipe(self.document, broken_catalog)

    def test_evaluation_uses_dependencies_and_retains_topology(self):
        result = evaluate_recipe(self.recipe)["wireframe"]
        points = {p["id"]: p["coordinates"] for p in result["points"]}
        self.assertEqual(points, {"a": [0, 0, 0], "b": [2, 0, 0.5]})
        shuffled = copy.deepcopy(self.recipe)
        shuffled["methods"].reverse()
        self.assertEqual(evaluate_recipe(shuffled)["wireframe"], result)
        changed = evaluate_recipe(self.recipe, {"rise": 1.2})["wireframe"]
        self.assertEqual(changed["edges"], result["edges"])
        self.assertEqual(next(p["coordinates"] for p in changed["points"] if p["id"] == "b"), [2, 0, 1.2])

    def test_bounds_unknown_overrides_and_nonfinite_values(self):
        for overrides in ({"rise": -1}, {"unknown": 3}, {"rise": float("nan")}, {"rise": True}):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                evaluate_recipe(self.recipe, overrides)

    def test_geometry_cycle_is_rejected(self):
        frame = self.catalog["Geometry.Points.PointXYZ"]["source"].split("geometry {", 1)[1].split("operation", 1)[0]
        source = "MT Cycle { geometry {" + frame + """
        module Geometry.Points.PointOffset a { referencePoint = geometry.b; dx = 1 m; dy = 0 m; dz = 0 m; };
        module Geometry.Points.PointOffset b { referencePoint = geometry.a; dx = 1 m; dy = 0 m; dz = 0 m; };
        } }"""
        with self.assertRaisesRegex(ValueError, "Cyclic"):
            evaluate_recipe(make_recipe(parse_mt(source), self.catalog))

    def test_composite_expansion_preserves_parameters_and_unique_ids(self):
        document = self.catalog["Lesson.FrameStructure"]["document"]
        original = copy.deepcopy(document)
        expanded = expand_composites(document, self.catalog)
        recipe = make_recipe(expanded, self.catalog)
        result = evaluate_recipe(recipe)
        self.assertEqual((len(result["wireframe"]["points"]), len(result["wireframe"]["edges"]), len(result["groups"])), (12, 20, 4))
        changed = evaluate_recipe(recipe, {"height": 2.5, "spacing": 1.5})["wireframe"]
        self.assertEqual(next(p["coordinates"] for p in changed["points"] if p["id"] == "r2.c"), [2, 3, 2.5])
        self.assertEqual(changed["edges"], result["wireframe"]["edges"])
        self.assertEqual(document, original)

    def test_recursive_composite_is_rejected(self):
        catalog = copy.deepcopy(self.catalog)
        rectangle = catalog["Lesson.Rectangle"]["document"]
        rectangle["modules"] = [{"class": "Lesson.Rectangle", "name": "frame", "arguments": {}}]
        with self.assertRaisesRegex(ValueError, "Cyclic"):
            expand_composites(catalog["Lesson.FrameStructure"]["document"], catalog)

    def test_sql_index_graph_and_immutable_revisions(self):
        connection = connect_index(":memory:")
        try:
            revisions = index_library(connection, self.catalog)
            old = revisions["Lesson.LineExample"]
            graph = graph_from_sql(connection, old)
            labels = {node["id"]: node["label"] for node in graph["nodes"]}
            self.assertTrue(any(labels[e["source"]] == "geometry.b" and labels[e["target"]] == "geometry.edge" for e in graph["edges"]))
            self.assertIn("Geometry.Points.PointXYZ", find_producers(connection, "Point"))
            original = self.catalog["Lesson.LineExample"]
            source = original["source"].replace("2000 mm", "3000 mm")
            draft = {**original, "source": source, "source_hash": hashlib.sha256(source.encode()).hexdigest(), "document": parse_mt(source)}
            new = index_class(connection, "Lesson.LineExample", draft, self.catalog)
            self.assertNotEqual(old, new)
            self.assertEqual(graph_from_sql(connection, old), graph)
            before = connection.execute("SELECT COUNT(*) FROM mt_element").fetchone()[0]
            index_class(connection, "Lesson.LineExample", draft, self.catalog)
            self.assertEqual(before, connection.execute("SELECT COUNT(*) FROM mt_element").fetchone()[0])
            element = connection.execute("SELECT element_id FROM mt_element WHERE revision_id=? LIMIT 1", (old,)).fetchone()[0]
            target = connection.execute("SELECT element_id FROM mt_element WHERE revision_id=? LIMIT 1", (new,)).fetchone()[0]
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute("INSERT INTO mt_binding VALUES (?,?,?,?,?,?)", ("invalid", new, element, target, "port", "{}"))
            connection.rollback()
        finally:
            connection.close()

    def test_graph_exports_are_portable_and_match_sql(self):
        connection = connect_index(":memory:")
        try:
            revision = index_library(connection, self.catalog)["Lesson.LineExample"]
            graph = graph_from_sql(connection, revision)
            generated = ROOT / "generated"
            generated.mkdir(exist_ok=True)
            with tempfile.TemporaryDirectory(dir=generated) as folder:
                paths = export_graph(graph, folder)
                self.assertEqual(json.loads(paths["json"].read_text(encoding="utf-8")), graph)
                self.assertEqual(paths["svg"].read_text(encoding="utf-8"), graph_svg(graph))
                self.assertIn("(line_example_graph.svg)", paths["md"].read_text(encoding="utf-8"))
                page = paths["html"].read_text(encoding="utf-8")
                self.assertIn("<svg", page)
                self.assertIn("geometry.edge", page)
                self.assertNotIn("<script", page)
                with self.assertRaises(ValueError):
                    export_graph(graph, folder, "../escape")
        finally:
            connection.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
