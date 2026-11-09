import math
import unittest
from pathlib import Path

from geometry_closed_surfaces import closed_surface_solid, thicken_surface
from geometry_splines import arc_curve, native_ruled_surface, native_spline, planar_spline_face
from studio_source_editing import authored_workspace

LIBRARY = Path(__file__).resolve().parents[1] / 'model_library'
D = math.pi / 180


def section(x, r, h=0.0):
    centre = {'coordinates': [x, 0.0, h]}
    plane = {'origin': [x, 0.0, h], 'normal': [1.0, 0.0, 0.0]}
    return arc_curve(centre, plane, r, 180 * D, 0.0), arc_curve(centre, plane, r, 180 * D, 360 * D)


def solid(meshes, suffix):
    return next(m for m in meshes if str(m.get('id', '')).endswith(suffix))


class ArcCurveTests(unittest.TestCase):
    def test_angles_follow_the_circle_profile_rule_and_turn_without_wrapping(self):
        upper, lower = section(2.0, 1.5)
        for got, want in ((upper['samples'][0], [2, -1.5, 0]), (upper['samples'][32], [2, 0, 1.5]),
                          (upper['samples'][-1], [2, 1.5, 0]), (lower['samples'][32], [2, 0, -1.5])):
            for a, b in zip(got, want):
                self.assertAlmostEqual(a, b, places=9)
        self.assertAlmostEqual(upper['length'], 1.5 * math.pi, places=9)
        self.assertEqual(upper['spline_spec']['kind'], 'circular arc')

    def test_invalid_arcs_are_refused(self):
        centre = {'coordinates': [0.0, 0.0, 0.0]}
        plane = {'origin': [0.0, 0.0, 0.0], 'normal': [1.0, 0.0, 0.0]}
        with self.assertRaisesRegex(ValueError, 'center must lie on its plane'):
            arc_curve({'coordinates': [0.1, 0.0, 0.0]}, plane, 1.0, 0.0, 1.0)
        with self.assertRaisesRegex(ValueError, 'turn between 0 and 360'):
            arc_curve(centre, plane, 1.0, 1.0, 1.0)
        with self.assertRaisesRegex(ValueError, 'positive radius'):
            arc_curve(centre, plane, 0.0, 0.0, 1.0)

    def test_arcs_make_an_exact_closed_body_and_mix_with_splines(self):
        first, second = section(0.0, 1.0), section(3.0, 0.5, 0.2)
        faces = [native_ruled_surface(first[0], second[0]), native_ruled_surface(first[1], second[1]),
                 planar_spline_face([first[0], first[1]], [False, True]),
                 planar_spline_face([second[0], second[1]], [True, False])]
        body = closed_surface_solid(faces)
        self.assertEqual(body['face_count'], 4)
        self.assertAlmostEqual(body['volume'], math.pi * 3 * (1 + 0.5 + 0.25) / 3, places=6)
        spline = native_spline([{'coordinates': [3.0, -0.5, 0.2]}, {'coordinates': [3.0, 0.5, 0.2]}],
                               startTangentX=0, startTangentY=0, startTangentZ=1, endTangentX=0, endTangentY=0,
                               endTangentZ=-1, startTangencyStrength=2, endTangencyStrength=2)
        self.assertEqual(native_ruled_surface(first[0], spline)['status'], 'valid')


class ThickenSurfaceTests(unittest.TestCase):
    def band(self, station=6.0, thickness=0.04, r0=1.0, r1=1.0):
        a, b = section(station - thickness / 2, r0), section(station + thickness / 2, r1)
        return [native_ruled_surface(a[0], b[0]), native_ruled_surface(a[1], b[1])]

    def test_a_cylindrical_band_thickened_inward_is_an_exact_ring(self):
        ring = thicken_surface(self.band(), 0.08, {'coordinates': [6.0, 0.0, 0.0]})
        self.assertTrue(ring['closed'])
        self.assertEqual(ring['face_count'], 8)
        self.assertAlmostEqual(ring['volume'], math.pi * (1 - 0.92 ** 2) * 0.04, places=8)

    def test_the_point_chooses_the_side(self):
        top = self.band()[0]
        outward = thicken_surface([top], 0.08, {'coordinates': [6.0, 0.0, 5.0]})
        inward = thicken_surface([top], 0.08, {'coordinates': [6.0, 0.0, 0.0]})
        self.assertAlmostEqual(outward['volume'], math.pi / 2 * (1.08 ** 2 - 1) * 0.04, places=8)
        self.assertAlmostEqual(inward['volume'], math.pi / 2 * (1 - 0.92 ** 2) * 0.04, places=8)

    def test_an_ambiguous_point_and_bad_inputs_are_refused(self):
        faces = self.band()
        with self.assertRaisesRegex(ValueError, 'different sides'):
            thicken_surface(faces, 0.08, {'coordinates': [6.0, 0.0, 5.0]})
        with self.assertRaisesRegex(ValueError, 'thickness must be between'):
            thicken_surface(faces, 0.0, {'coordinates': [6.0, 0.0, 0.0]})
        apart = self.band(station=9.0)
        with self.assertRaisesRegex(ValueError, 'one connected sheet'):
            thicken_surface([faces[0], apart[0]], 0.08, {'coordinates': [6.0, 0.0, 0.0]})


class SimpleFuselageTests(unittest.TestCase):
    def test_round_body_frames_and_stringers(self):
        body = authored_workspace(LIBRARY, 'User Library/SimpleFuselage/SimpleFuselage.mt')
        self.assertFalse(body.get('evaluation_error'))
        v = math.pi * (2.5 * (0.0625 + 0.25 + 1) / 3 + 5.5 + 4 * (1 + 0.2 + 0.04) / 3)
        self.assertAlmostEqual(solid(body['wireframe']['meshes'], '.solid')['volume'], v, places=5)
        ring = math.pi * (2 * 0.08 - 0.08 ** 2) * 0.04
        for name in ('FuselageWithFrame', 'FuselageWithFrameBuilt'):
            w = authored_workspace(LIBRARY, f'User Library/SimpleFuselage/{name}.mt')
            self.assertFalse(w.get('evaluation_error'))
            frame = solid(w['wireframe']['meshes'], '.frame')
            self.assertEqual(frame['face_count'], 8)
            self.assertAlmostEqual(frame['volume'], ring, places=6)
        w = authored_workspace(LIBRARY, 'User Library/SimpleFuselage/FuselageWithStringer.mt')
        self.assertFalse(w.get('evaluation_error'))
        stringer = solid(w['wireframe']['meshes'], '.stringer')
        self.assertTrue(stringer['closed'])
        bounds = stringer['bounds']
        self.assertLess(bounds[0], 0.01)
        self.assertGreater(bounds[3], 11.99)


if __name__ == '__main__':
    unittest.main()
