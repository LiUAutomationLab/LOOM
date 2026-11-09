import copy
import unittest
from pathlib import Path

from geometry_closed_surfaces import closed_surface_solid
from geometry_surfaces_curves import bilinear_surface
from geometry_splines import native_spline, planar_spline_face
from studio_source_editing import authored_workspace
from studio_configuration import edit_configuration

LIBRARY=Path(__file__).resolve().parents[1]/'model_library'
WING='User Library/SplineWing/SplineWing.mt'


def box_faces(offset=0):
    def p(x,y,z):return {'coordinates':[x+offset,y,z]}
    faces=[[(0,0,0),(2,0,0),(0,3,0),(2,3,0)],
           [(0,0,4),(2,0,4),(0,3,4),(2,3,4)],
           [(0,0,0),(2,0,0),(0,0,4),(2,0,4)],
           [(0,3,0),(2,3,0),(0,3,4),(2,3,4)],
           [(0,0,0),(0,3,0),(0,0,4),(0,3,4)],
           [(2,0,0),(2,3,0),(2,0,4),(2,3,4)]]
    return [bilinear_surface(*(p(*point) for point in face)) for face in faces]


class ClosedSurfaceSolidTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.box=box_faces()
        cls.wing=authored_workspace(LIBRARY,WING)

    def test_generic_box_proves_operation_uses_supplied_surfaces(self):
        result=closed_surface_solid(self.box)
        self.assertTrue(result['closed']);self.assertTrue(result['valid'])
        self.assertEqual(result['face_count'],6)
        self.assertEqual(result['free_edge_count'],0)
        self.assertEqual(result['shell_count'],1)
        self.assertAlmostEqual(result['volume'],24,places=7)
        self.assertAlmostEqual(result['area'],52,places=7)
        changed=copy.deepcopy(self.box)
        for face in changed:face['vertices']=[];face['triangles']=[]
        # Closure/volume comes from native topology, not preview triangles.
        self.assertAlmostEqual(closed_surface_solid(changed)['volume'],24,places=7)

    def test_missing_duplicate_disconnected_and_non_native_faces_are_rejected(self):
        gapped=list(self.box)
        gapped[1]=bilinear_surface(*[{'coordinates':p} for p in [(0,0,4.01),(2,0,4.01),(0,3,4.01),(2,3,4.01)]])
        for faces in [self.box[:-1],[*self.box,self.box[0]],[*self.box,*box_faces(10)],gapped]:
            with self.subTest(count=len(faces)),self.assertRaises(ValueError):
                closed_surface_solid(faces)
        fake=copy.deepcopy(self.box);fake[0].pop('native_brep')
        with self.assertRaisesRegex(ValueError,'native face topology'):
            closed_surface_solid(fake)
        for tolerance in [0,float('nan'),.1]:
            with self.subTest(tolerance=tolerance),self.assertRaises(ValueError):
                closed_surface_solid(self.box,tolerance)

    def test_wing_caps_topology_and_independently_calculated_volume(self):
        w=self.wing
        self.assertFalse(w['compilation_error']);self.assertNotIn('evaluation_error',w)
        solid=next(m for m in w['wireframe']['meshes'] if m.get('closed'))
        parameters={p['name']:p['number'] for p in w['configuration_parameters']}
        # Exact integral of the cubic upper-minus-lower profile times dx/dt,
        # integrated along the linearly tapered ruled half-wing.
        coefficient=(parameters['upperStrength']+parameters['lowerStrength'])*(6-.35)/60
        root,tip=parameters['rootChord'],parameters['tipChord']
        expected=parameters['span']/2*coefficient*(root*root+root*tip+tip*tip)/3
        self.assertAlmostEqual(solid['volume'],expected,places=7)
        self.assertEqual(solid['face_count'],4)
        self.assertEqual(solid['free_edge_count'],0)
        surfaces=[m for m in w['wireframe']['meshes'] if not m.get('closed')]
        self.assertEqual(len(surfaces),4)
        self.assertEqual(sum(m['representation']=='planar spline cap' for m in surfaces),2)
        with self.assertRaisesRegex(ValueError,'free edges'):
            closed_surface_solid(surfaces[:-1])

    def test_removing_tip_cap_in_mt_never_returns_a_solid(self):
        source=self.wing['source'].replace(', left.tipCap]',']')
        self.assertNotEqual(source,self.wing['source'])
        draft=authored_workspace(LIBRARY,WING,source)
        self.assertIn('free edges',draft['evaluation_error'])
        self.assertFalse(any(m.get('closed') for m in draft.get('wireframe',{}).get('meshes',[])))

    def test_sweep_is_a_shear_and_span_scales_the_volume(self):
        w=self.wing
        original=next(m['volume'] for m in w['wireframe']['meshes'] if m.get('closed'))
        swept=edit_configuration(LIBRARY,dict(source_path=WING,source=w['source'],parameter='sweep',expression='-20 deg'))
        self.assertAlmostEqual(next(m['volume'] for m in swept['wireframe']['meshes'] if m.get('closed')),original,places=7)
        stretched=edit_configuration(LIBRARY,dict(source_path=WING,source=w['source'],parameter='span',expression='20 m'))
        span=next(p['number'] for p in w['configuration_parameters'] if p['name']=='span')
        self.assertAlmostEqual(next(m['volume'] for m in stretched['wireframe']['meshes'] if m.get('closed')),original*20/span,places=7)

    def test_cap_requires_explicit_closed_orientation(self):
        points=[{'coordinates':[0,0,0]},{'coordinates':[2,0,0]}]
        opts=dict(startTangentX=0,startTangentY=0,endTangentX=1,endTangentY=0,endTangentZ=0,
                  startTangencyStrength=.5,endTangencyStrength=.35)
        upper=native_spline(points,**opts,startTangentZ=1)
        lower=native_spline(points,**opts,startTangentZ=-1)
        face=planar_spline_face([upper,lower],[False,True])
        self.assertGreater(face['area'],0)
        with self.assertRaisesRegex(ValueError,'orientation'):
            planar_spline_face([upper,lower],[False,False])


if __name__=='__main__':unittest.main()
