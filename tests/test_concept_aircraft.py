from __future__ import annotations

import math
import unittest
from pathlib import Path

from kg2_methods import compile_catalog
from mt_descriptor import parse_descriptor
from mt_descriptor_compile import compile_descriptor
from point_line_evaluator import evaluate_point_line_recipe
from studio_library_workspace import library_workspace


ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / 'model_library'
SOURCE = LIBRARY / 'User Library' / 'old' / 'ConceptAircraft' / 'ConceptAircraft.mt'


class ConceptAircraftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = compile_catalog(LIBRARY)
        cls.compiled = compile_descriptor(parse_descriptor(SOURCE.read_text(encoding='utf-8')), cls.catalog)

    def evaluate(self, values=None):
        return evaluate_point_line_recipe(self.compiled['geometry'], self.compiled['recipe'],
                                          self.catalog, values or {})['wireframe']

    def test_airframe_has_one_frame_and_seven_preview_curves(self):
        geometry = self.compiled['geometry']
        self.assertEqual(len(geometry['coordinate_frames']), 1)
        self.assertEqual(geometry['placements'], [])
        self.assertEqual(len(self.compiled['wireframe']['curves']), 7)
        self.assertEqual(len(self.compiled['wireframe']['edges']), 18)
        self.assertEqual({item['class'] for item in self.compiled['methods'] if item['id'] in {'realize_fuselage', 'realize_wing'}},
                         {'old.ConceptAircraft.library.Fuselage', 'old.ConceptAircraft.library.Wing'})
        wing = next(item for item in self.compiled['recipe']['methods'] if item['id'] == 'realize_wing')
        self.assertEqual(wing['inputs']['rootLeading'], ['airframe_fuselage_wing_mount'])
        self.assertEqual(self.compiled['warnings'],
                         ['Symmetry is retained as a geometric fact; the preview shows the authored side only.'])
        self.assertEqual({item['id'] for item in self.compiled['wireframe']['curves']}, {
            'airframe_fuselage_front_ring', 'airframe_fuselage_mid_ring', 'airframe_fuselage_rear_ring',
            'airframe_wing_root_upper', 'airframe_wing_root_lower',
            'airframe_wing_tip_upper', 'airframe_wing_tip_lower',
        })

    def test_fuselage_lengths_and_radii_regenerate(self):
        changed = self.evaluate({'airframe_nose_length': 5, 'airframe_tail_length': 6,
                                 'airframe_body_radius': 2})
        points = {item['id']: item['coordinates'] for item in changed['points']}
        self.assertEqual(points['airframe_fuselage_front_center'], [5, 0, 0])
        self.assertEqual(points['airframe_fuselage_tail_tip'], [21, 0, 0])
        self.assertEqual(points['airframe_fuselage_mid_top'], [10, 0, 2])
        self.assertEqual(points['airframe_fuselage_wing_mount'], [7.5, 1.7, 0])
        self.assertAlmostEqual(points['airframe_wing_tip_leading'][1], 9.7)
        front = next(item for item in changed['curves'] if item['id'] == 'airframe_fuselage_front_ring')
        self.assertAlmostEqual(math.dist(front['points'][0], points['airframe_fuselage_front_center']), 1.7)

    def test_wing_placement_and_tangents_regenerate_independently(self):
        baseline = {item['id']: item for item in self.evaluate()['curves']}
        changed = self.evaluate({'airframe_wing_span': 10, 'airframe_wing_sweep': 25,
                                 'airframe_root_upper_start_angle': 70,
                                 'airframe_root_upper_start_strength': 1.5})
        points = {item['id']: item['coordinates'] for item in changed['points']}
        self.assertAlmostEqual(points['airframe_wing_tip_leading'][1], 11.0625)
        self.assertAlmostEqual(points['airframe_wing_tip_leading'][0], 5.5 + 10 * math.tan(math.radians(25)))
        curves = {item['id']: item for item in changed['curves']}
        self.assertNotEqual(curves['airframe_wing_root_upper']['points'][16], baseline['airframe_wing_root_upper']['points'][16])
        self.assertEqual(curves['airframe_wing_root_lower']['points'], baseline['airframe_wing_root_lower']['points'])
        tip_only = {item['id']: item for item in self.evaluate({
            'airframe_tip_lower_end_angle': 120, 'airframe_tip_lower_end_strength': 1.3,
        })['curves']}
        self.assertNotEqual(tip_only['airframe_wing_tip_lower']['points'][16], baseline['airframe_wing_tip_lower']['points'][16])
        self.assertEqual(tip_only['airframe_wing_root_lower']['points'], baseline['airframe_wing_root_lower']['points'])

    def test_wing_library_file_has_its_own_parameterized_preview(self):
        workspace = library_workspace(LIBRARY, 'User Library/old/ConceptAircraft/library/Wing.mt')
        self.assertEqual(workspace['compilation_error'], '')
        wireframe = workspace['geometry']['wireframe']
        self.assertEqual((len(wireframe['points']), len(wireframe['edges']), len(wireframe['curves'])), (4, 2, 4))
        moved = evaluate_point_line_recipe(workspace['geometry'], workspace['recipe'], workspace['catalog'],
                                           {'geometry_preview_root_x': 7})['wireframe']
        points = {item['id']: item['coordinates'] for item in moved['points']}
        self.assertEqual(points['geometry_root_leading'], [7, 1.0625, 0])


if __name__ == '__main__':
    unittest.main()
