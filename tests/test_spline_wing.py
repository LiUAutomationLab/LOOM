from pathlib import Path
import math
import shutil
import tempfile
import unittest

from geometry_splines import native_spline
from kg2_methods import compile_catalog
from mt_compute import ComputeRuntime, plain
from mt_composites import method_class
from studio_configuration import edit_configuration
from studio_source_editing import authored_workspace, save_source

ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / 'model_library'
WING = 'User Library/SplineWing/SplineWing.mt'
HALF = 'User Library/SplineWing/library/HalfWing.mt'
PROFILE = 'Standard Library/Geometry/05Profiles/TangentAirfoilProfile.mt'


class SplineWingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = authored_workspace(LIBRARY, WING)

    def configured(self, **values):
        workspace = self.base
        for name, expression in values.items():
            workspace = edit_configuration(LIBRARY, {
                'source_path': WING, 'source': workspace['source'],
                'parameter': name, 'expression': expression})
        self.assertFalse(workspace.get('compilation_error'))
        self.assertNotIn('evaluation_error', workspace)
        self.assertFalse(workspace['warnings'])
        return workspace

    def test_public_controls_graph_and_actual_native_preview(self):
        w = self.base
        self.assertFalse(w['compilation_error'])
        self.assertNotIn('evaluation_error', w)
        self.assertFalse(w['warnings'])
        self.assertEqual([p['name'] for p in w['configuration_parameters']],
                         ['span', 'sweep', 'rootChord', 'tipChord', 'upperStrength', 'lowerStrength'])
        modules = [n for n in w['body_graph']['nodes'] if n['kind'] == 'Module']
        self.assertCountEqual([n['instance_symbol'] for n in modules], ['left', 'volume', 'sections'])
        self.assertEqual(len(w['wireframe']['meshes']), 5)
        self.assertEqual(len(w['wireframe']['curves']), 4)
        solids=[m for m in w['wireframe']['meshes'] if m.get('closed')]
        self.assertEqual(len(solids),1)
        self.assertEqual(solids[0]['face_count'],4)
        self.assertGreater(solids[0]['volume'],0)
        for mesh in w['wireframe']['meshes']:
            self.assertTrue(mesh['triangles'])
            self.assertTrue(mesh['vertices'])
            self.assertIn('Open CASCADE', mesh['backend'])
        for curve in w['wireframe']['curves']:
            self.assertEqual(curve['degree'], 3)
            self.assertEqual(len(curve['points']), 65)
        profile = authored_workspace(LIBRARY, PROFILE)
        self.assertEqual([n['class_name'] for n in profile['body_graph']['nodes'] if n['kind'] == 'Module'],
                         ['Geometry.Points.PointXYZ', 'Geometry.Points.PointXYZ',
                          'Geometry.Curves.SplineCurve', 'Geometry.Curves.SplineCurve'])

    def test_span_and_leading_edge_sweep_follow_mt_equations(self):
        w = self.configured(span='14 m', sweep='35 deg',rootChord='2 m',tipChord='1.1 m')
        vertices = [p for mesh in w['wireframe']['meshes'] for p in mesh['vertices']]
        self.assertAlmostEqual(min(p[1] for p in vertices), -7, places=7)
        self.assertAlmostEqual(max(p[1] for p in vertices), 0, places=7)
        curves = w['wireframe']['curves']
        for index, sign in [(2, -1)]:
            self.assertAlmostEqual(curves[index]['points'][0][0], 7 * math.tan(math.radians(35)), places=7)
            self.assertAlmostEqual(curves[index]['points'][0][1], sign * 7, places=7)
            self.assertAlmostEqual(curves[index]['points'][-1][0] - curves[index]['points'][0][0], 1.1)

    def test_upper_and_lower_strengths_change_only_their_own_section_curve(self):
        original = self.base['wireframe']['curves']
        upper = self.configured(upperStrength='0.8')['wireframe']['curves']
        lower = self.configured(lowerStrength='0.7')['wireframe']['curves']
        self.assertEqual(upper[1]['points'], original[1]['points'])
        self.assertEqual(lower[0]['points'], original[0]['points'])
        self.assertGreater(max(p[2] for p in upper[0]['points']), max(p[2] for p in original[0]['points']))
        self.assertLess(min(p[2] for p in lower[1]['points']), min(p[2] for p in original[1]['points']))
        self.assertEqual(original[0]['points'][0], original[1]['points'][0])
        self.assertEqual(original[0]['points'][-1], original[1]['points'][-1])

    def test_root_and_tip_chords_change_independently_on_left_half(self):
        original = self.base['wireframe']['curves']
        root_changed = self.configured(rootChord='4 m')
        tip_changed = self.configured(tipChord='0.8 m')
        for index in (0, 1):
            points = root_changed['wireframe']['curves'][index]['points']
            self.assertAlmostEqual(points[-1][0] - points[0][0], 4)
            self.assertEqual(tip_changed['wireframe']['curves'][index]['points'], original[index]['points'])
        for index in (2, 3):
            points = tip_changed['wireframe']['curves'][index]['points']
            self.assertAlmostEqual(points[-1][0] - points[0][0], .8)
            self.assertEqual(root_changed['wireframe']['curves'][index]['points'], original[index]['points'])
        self.assertGreater(sum(m['area'] for m in root_changed['wireframe']['meshes']),
                           sum(m['area'] for m in self.base['wireframe']['meshes']))

    def test_native_derivatives_match_generic_chord_scaled_tangent_contract(self):
        points = [{'coordinates': [0, 0, 0]}, {'coordinates': [2, 0, 0]}]
        options = dict(startTangentX=0, startTangentY=0, startTangentZ=1,
                       endTangentX=1, endTangentY=0, endTangentZ=0,
                       startTangencyStrength=.5, endTangencyStrength=.35)
        curve = native_spline(points, **options)
        self.assertEqual(curve['endpoint_derivatives'][0], [0, 0, 1])
        self.assertAlmostEqual(curve['endpoint_derivatives'][1][0], .7)
        self.assertGreater(curve['length'], 2)
        for change in [dict(closed=True), dict(startTangencyPlane={}),
                       dict(startTangencyStrength=0), dict(startTangentZ=0)]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                native_spline(points, **{**options, **change})
        with self.assertRaisesRegex(ValueError, 'exactly two'):
            native_spline([*points, {'coordinates':[3, 0, 0]}], **options)

    def test_helper_mt_source_changes_geometry_without_python_design_rules(self):
        source = (LIBRARY / HALF).read_text(encoding='utf8').replace('root.chord = inputs.rootChord;', 'root.chord = inputs.rootChord * 1.5;')
        catalog = compile_catalog(LIBRARY, source_overrides={HALF: source})
        from mt_compute import wrap
        results = plain(ComputeRuntime(catalog).call(method_class(catalog, 'SplineWing.SplineWing'), {'rootChord':wrap(2,'Length')}, 'wing'))
        root = results['sections'][0]['points']
        self.assertEqual(root[1]['coordinates'][0] - root[0]['coordinates'][0], 3)
        self.assertTrue(all(face['status'] == 'valid' and face['area'] > 0 for face in results['skin']))

    def test_save_reopen_preserves_source_geometry_and_both_graph_layouts(self):
        with tempfile.TemporaryDirectory(dir=ROOT / '.test-tmp') as temporary:
            library = Path(temporary)
            shutil.copytree(LIBRARY / 'Standard Library', library / 'Standard Library')
            shutil.copytree(LIBRARY / 'User Library/SplineWing', library / 'User Library/SplineWing')
            before = authored_workspace(library, WING)
            draft = edit_configuration(library, dict(source_path=WING, source=before['source'],
                                                      parameter='upperStrength', expression='0.8'))
            draft = edit_configuration(library, dict(source_path=WING, source=draft['source'],
                                                      parameter='rootChord', expression='2.8 m'))
            draft = edit_configuration(library, dict(source_path=WING, source=draft['source'],
                                                      parameter='tipChord', expression='0.9 m'))
            positions = {'body:algorithm.left': {'x': 150, 'y': 80},
                         'implementation:body:algorithm.left': {'x': 320, 'y': 160}}
            saved = save_source(library, WING, draft['source'], before['content_hash'], node_positions=positions)
            reopened = authored_workspace(library, WING)
            self.assertEqual(reopened['source'], saved['source'])
            self.assertEqual(reopened['layout_positions'], {**before['layout_positions'],**positions})
            self.assertEqual([c['points'] for c in reopened['wireframe']['curves']],
                             [c['points'] for c in draft['wireframe']['curves']])
            self.assertEqual([m['vertices'] for m in reopened['wireframe']['meshes']],
                             [m['vertices'] for m in draft['wireframe']['meshes']])


if __name__ == '__main__':
    unittest.main()
