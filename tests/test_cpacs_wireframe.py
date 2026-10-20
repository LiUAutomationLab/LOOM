import math
import unittest
from pathlib import Path

from cpacs_wireframe import cpacs_wireframe_source
from kg2_methods import compile_catalog
from mt_descriptor import parse_descriptor
from mt_descriptor_compile import compile_descriptor
from point_line_evaluator import evaluate_point_line_recipe


ROOT = Path(__file__).resolve().parents[1] / 'model_library'
SAMPLE = '''<cpacs><vehicles><aircraft><model uID="aircraft">
  <wings><wing uID="Wing" symmetry="x-z-plane"><name>Wing</name>
    <transformation><translation><x>2.8</x><z>0.5</z></translation></transformation>
    <sections>
      <section uID="s1"><elements><element uID="e1"><airfoilUID>NACA</airfoilUID></element></elements></section>
      <section uID="s2"><elements><element uID="e2"><airfoilUID>NACA</airfoilUID></element></elements></section>
      <section uID="s3"><elements><element uID="e3"><airfoilUID>NACA</airfoilUID>
        <transformation><scaling><x>0.5</x></scaling></transformation>
      </element></elements></section>
    </sections>
    <positionings>
      <positioning><length>0.5</length><sweepAngle>2</sweepAngle><toSectionUID>s2</toSectionUID></positioning>
      <positioning><length>3</length><sweepAngle>5</sweepAngle><fromSectionUID>s2</fromSectionUID><toSectionUID>s3</toSectionUID></positioning>
    </positionings>
    <segments>
      <segment><fromElementUID>e1</fromElementUID><toElementUID>e2</toElementUID></segment>
      <segment><fromElementUID>e2</fromElementUID><toElementUID>e3</toElementUID></segment>
    </segments>
  </wing></wings>
</model></aircraft></vehicles><profiles><wingAirfoils>
  <wingAirfoil uID="NACA"><pointList><x>1;0.5;0;0.5;1</x></pointList></wingAirfoil>
</wingAirfoils></profiles></cpacs>'''

FUSELAGE = '''<cpacs><vehicles><aircraft><model>
  <fuselages><fuselage uID="Body"><sections>
    <section uID="s1"><elements><element uID="e1"><profileUID>Round</profileUID>
      <transformation><scaling><y>0</y><z>0</z></scaling></transformation>
    </element></elements></section>
    <section uID="s2"><transformation><translation><x>4</x></translation></transformation>
      <elements><element uID="e2"><profileUID>Round</profileUID>
        <transformation><scaling><y>2</y><z>3</z></scaling></transformation>
      </element></elements></section>
  </sections><segments><segment><fromElementUID>e1</fromElementUID>
    <toElementUID>e2</toElementUID></segment></segments></fuselage></fuselages>
</model></aircraft><profiles><fuselageProfiles><fuselageProfile uID="Round">
  <standardProfile><superEllipse><lowerHeightFraction>0.5</lowerHeightFraction></superEllipse></standardProfile>
</fuselageProfile></fuselageProfiles></profiles></vehicles></cpacs>'''


class CPACSWireframeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = compile_catalog(ROOT)

    def test_point_line_source_compiles_and_sweep_distance_and_chord_are_parametric(self):
        imported = cpacs_wireframe_source(SAMPLE, 'ImportedAircraft', 'simpleAircraft.xml')
        source = imported['source']
        self.assertEqual(imported['counts'], {'wings': 1, 'fuselages': 0, 'points': 6, 'lines': 7})
        self.assertNotIn('object ', source)
        self.assertNotIn('CrossSection', source)
        self.assertIn('module Geometry.Points.PointOffset', source)
        result = compile_descriptor(parse_descriptor(source), self.catalog)
        self.assertEqual((len(result['wireframe']['points']), len(result['wireframe']['edges'])), (6, 7))
        baseline = {row['id']: row['coordinates'] for row in result['wireframe']['points']}
        def parameter(name):
            return next(row['id'] for row in result['geometry']['parameters'] if row['id'].endswith(name))
        for name, value in (('_w1_distance3', 5), ('_w1_sweep3', 15), ('_w1_chord3', 0.8)):
            with self.subTest(parameter=name):
                changed = evaluate_point_line_recipe(result['geometry'], result['recipe'], self.catalog,
                    {parameter(name): value})['wireframe']
                points = {row['id']: row['coordinates'] for row in changed['points']}
                self.assertNotEqual(points, baseline)
                first = next(key for key in baseline if key.endswith('w1_leading1'))
                self.assertEqual(points[first], baseline[first])

    def test_unsupported_or_unsafe_cpacs_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'DTD'):
            cpacs_wireframe_source('<!DOCTYPE cpacs [<!ENTITY x SYSTEM "file:///etc/passwd">]>' + SAMPLE, 'X')
        with self.assertRaisesRegex(ValueError, 'No CPACS aircraft wings'):
            cpacs_wireframe_source('<cpacs><vehicles><aircraft><model/></aircraft></vehicles></cpacs>', 'X')
        with self.assertRaisesRegex(ValueError, 'absLocal'):
            cpacs_wireframe_source(SAMPLE.replace('<translation><x>2.8</x>', '<translation refType="relative"><x>2.8</x>'), 'X')

    def test_wing_section_and_element_rotations_compose_and_remain_parametric(self):
        rotated = SAMPLE.replace('<translation><x>2.8</x>',
                                 '<rotation><z>90</z></rotation><translation><x>2.8</x>')
        rotated = rotated.replace('<section uID="s3">',
                                  '<section uID="s3"><transformation><rotation><y>-30</y></rotation></transformation>')
        rotated = rotated.replace('<scaling><x>0.5</x></scaling>',
                                  '<scaling><x>0.5</x></scaling><rotation><y>10</y></rotation>')
        compiled = compile_descriptor(parse_descriptor(
            cpacs_wireframe_source(rotated, 'RotatedWing')['source']), self.catalog)

        def chord(wireframe):
            points = {row['id'].removeprefix('geometry_'): row['coordinates']
                      for row in wireframe['points']}
            return [b - a for a, b in zip(points['w1_leading3'], points['w1_trailing3'])]

        baseline = chord(compiled['wireframe'])
        self.assertAlmostEqual(baseline[0], 0, places=8)
        self.assertAlmostEqual(baseline[1], 0.5 * math.cos(math.radians(20)), places=8)
        self.assertAlmostEqual(baseline[2], 0.5 * math.sin(math.radians(20)), places=8)
        section_angle = next(row['id'] for row in compiled['geometry']['parameters']
                             if row['id'].endswith('_w1_section3_rotation_y'))
        changed = evaluate_point_line_recipe(compiled['geometry'], compiled['recipe'], self.catalog,
                                             {section_angle: 0})['wireframe']
        self.assertAlmostEqual(chord(changed)[2], -0.5 * math.sin(math.radians(10)), places=8)

    def test_positioning_without_from_section_starts_at_wing_origin(self):
        direct = SAMPLE.replace('<fromSectionUID>s2</fromSectionUID>', '')
        result = compile_descriptor(parse_descriptor(cpacs_wireframe_source(direct, 'DirectTip')['source']), self.catalog)
        tip = next(row['coordinates'] for row in result['wireframe']['points'] if row['id'].endswith('w1_leading3'))
        self.assertAlmostEqual(tip[1], 3 * math.cos(math.radians(5)), places=8)

    def test_nonidentity_parent_transform_is_rejected(self):
        with_parent = SAMPLE.replace('<wings>', '<fuselages><fuselage uID="F"><transformation><translation><x>5</x></translation></transformation></fuselage></fuselages><wings>')
        with_parent = with_parent.replace('<wing uID="Wing" symmetry="x-z-plane">', '<wing uID="Wing" symmetry="x-z-plane"><parentUID>F</parentUID>')
        with self.assertRaisesRegex(ValueError, 'nonidentity parent'):
            cpacs_wireframe_source(with_parent, 'X')

    def test_fuselage_only_standard_profile_compiles_and_is_parametric(self):
        imported = cpacs_wireframe_source(FUSELAGE, 'ImportedFuselage', 'fuselageGeometry.xml')
        self.assertEqual(imported['counts'], {'wings': 0, 'fuselages': 1, 'points': 10, 'lines': 9})
        source = imported['source']
        self.assertNotIn('object ', source)
        self.assertNotIn('placement ', source)
        result = compile_descriptor(parse_descriptor(source), self.catalog)
        baseline = {row['id']: row['coordinates'] for row in result['wireframe']['points']}
        width_id = next(row['id'] for row in result['geometry']['parameters'] if row['id'].endswith('_f1_width2'))
        changed = evaluate_point_line_recipe(result['geometry'], result['recipe'], self.catalog,
                                             {width_id: 4})['wireframe']
        points = {row['id']: row['coordinates'] for row in changed['points']}
        right = next(key for key in points if key.endswith('f1_right2'))
        center = next(key for key in points if key.endswith('f1_center2'))
        self.assertNotEqual(points[right], baseline[right])
        self.assertEqual(points[center], baseline[center])

    def test_fuselage_point_list_profile_compiles(self):
        xml = FUSELAGE.replace(
            '<standardProfile><superEllipse><lowerHeightFraction>0.5</lowerHeightFraction></superEllipse></standardProfile>',
            '<pointList><x>0;0;0;0</x><y>0;1;0;-1</y><z>1;0;-1;0</z></pointList>')
        imported = cpacs_wireframe_source(xml, 'PointListFuselage')
        result = compile_descriptor(parse_descriptor(imported['source']), self.catalog)
        self.assertEqual(len(result['wireframe']['points']), 10)

    def test_fuselage_rectangle_profile_uses_height_ratio(self):
        xml = FUSELAGE.replace(
            '<standardProfile><superEllipse><lowerHeightFraction>0.5</lowerHeightFraction></superEllipse></standardProfile>',
            '<standardProfile><rectangle><heightToWidthRatio>0.75</heightToWidthRatio></rectangle></standardProfile>')
        imported = cpacs_wireframe_source(xml, 'RectangleFuselage')
        result = compile_descriptor(parse_descriptor(imported['source']), self.catalog)
        top = next(row['coordinates'] for row in result['wireframe']['points']
                   if row['id'].endswith('f1_top2'))
        bottom = next(row['coordinates'] for row in result['wireframe']['points']
                      if row['id'].endswith('f1_bottom2'))
        self.assertAlmostEqual(top[2] - bottom[2], 3 * 0.75)
