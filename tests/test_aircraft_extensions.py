"""Native acceptance for profile replacement, longitudinal members and tail structure."""
import math
from pathlib import Path
import unittest

from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepGProp import BRepGProp
from OCP.GeomAPI import GeomAPI_ProjectPointOnCurve
from OCP.GProp import GProp_GProps
from OCP.gp import gp_Pnt

from geometry_curve_tools import curve_point, transform_spline, trim_spline
from geometry_mesh import read_native_solid
from geometry_splines import curve_geometry, native_curve
from kg2_methods import compile_catalog
from mt_composites import method_class
from mt_compute import ComputeRuntime, plain, wrap
from studio_configuration import redeclare_source
from studio_library_workspace import library_workspace
from studio_library import source_path

ROOT=Path(__file__).resolve().parents[1]/'model_library'
PROJECT=source_path(ROOT,'User Library/AircraftConfiguratorV2/Aircraft.mt').parent.relative_to(ROOT).as_posix()+'/'


class AircraftExtensionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog=compile_catalog(ROOT)

    def call(self,name,args=None,catalog=None):
        runtime=ComputeRuntime(catalog or self.catalog)
        result=plain(runtime.call(method_class(runtime.catalog,name),args or {},'extension'))
        self.assertLess(runtime.steps,200000)
        return result

    def test_naca0012_fit_and_generic_curve_transform_trim(self):
        result=self.call('Geometry.Profiles.NacaAirfoilSection')
        upper,lower=(result[key] for key in ['upper','lower'])
        self.assertEqual(upper['spline_spec']['kind'],'B-spline')
        self.assertGreater(upper['segment_count'],1)
        geometry=curve_geometry(native_curve(upper,'NACA fit'))
        # Independent dense sample of the closed-edge NACA 0012 thickness law.
        errors=[]
        for i in range(401):
            x=math.sin(i*math.pi/800)**2
            z=.6*(.2969*math.sqrt(x)-.126*x-.3516*x*x+.2843*x**3-.1036*x**4)
            projection=GeomAPI_ProjectPointOnCurve(gp_Pnt(x,0,z),geometry)
            self.assertGreater(projection.NbPoints(),0)
            errors.append(projection.LowerDistance())
        self.assertLess(max(errors),2.5e-4) # <=0.25 mm per metre of chord at 24 samples/side.
        for parameter in [0,.05,.3,.65,.95,1]:
            a=curve_point(upper,parameter)['coordinates']
            b=curve_point(lower,parameter)['coordinates']
            self.assertAlmostEqual(a[0],b[0],places=10)
            self.assertAlmostEqual(a[2],-b[2],places=10)
        moved=transform_spline(upper,[3,1,3],{'coordinates':[2,-7,1]})
        for parameter in [0,.2,.8,1]:
            a=curve_point(upper,parameter)['coordinates']
            b=curve_point(moved,parameter)['coordinates']
            for actual,expected in zip(b,[2+3*a[0],-7,1+3*a[2]]):self.assertAlmostEqual(actual,expected,places=9)
        trimmed=trim_spline(moved,.15,.85)
        for end,original in [(0,.15),(1,.85)]:
            self.assertLess(math.dist(curve_point(trimmed,end)['coordinates'],curve_point(moved,original)['coordinates']),1e-9)
        thick=self.call('Geometry.Profiles.NacaAirfoilSection',{'thickness':wrap(.18,'Real')})
        self.assertGreater(curve_point(thick['upper'],.3)['coordinates'][2],curve_point(upper,.3)['coordinates'][2])

    def test_longeron_section_is_physically_heavier_than_stringer(self):
        poles=[{'coordinates':[x,1,0]} for x in [0,10/3,20/3,10]]
        curve=self.call('Geometry.Curves.BezierCurve',{'controlPoints':wrap(poles,'List<Point>')})['spline']
        args={'paths':wrap([[curve]],'List<List<SplineCurve>>')}
        prefix='AircraftConfiguratorV2.library.Structure.'
        stringer=self.call(prefix+'FuselageStringers',args)['solids'][0]
        longeron=self.call(prefix+'FuselageLongerons',args)['solids'][0]
        self.assertAlmostEqual(longeron['volume'],10*(.12*.008+.08*.008-.008**2),places=9)
        self.assertGreater(longeron['volume'],8*stringer['volume'])
        read_native_solid(longeron,'Heavy longitudinal acceptance')

    def test_tail_members_are_inside_their_own_tail_solids(self):
        result=self.call('AircraftConfiguratorV2.library.Tail.TailAssembly')
        self.assertEqual(len(result['ribs']),12)
        self.assertEqual(len(result['spars']),6)
        for group,per_panel in [('ribs',4),('spars',2)]:
            for panel in range(3):
                skin=read_native_solid(result['solids'][panel],'Tail skin')
                # First and last member in every horizontal/vertical panel.
                for index in {panel*per_panel,(panel+1)*per_panel-1}:
                    member=result[group][index]
                    common=BRepAlgoAPI_Common(skin,read_native_solid(member,'Tail structure'));common.Build()
                    self.assertTrue(common.IsDone())
                    properties=GProp_GProps();BRepGProp.VolumeProperties_s(common.Shape(),properties)
                    self.assertAlmostEqual(properties.Mass()/member['volume'],1,places=5)
        fin=result['solids'][2]
        self.assertAlmostEqual(fin['bounds'][5]-fin['bounds'][2],.15*24,places=5)
        self.assertTrue(all(rib['bounds'][5]>rib['bounds'][2] for rib in result['ribs'][8:]))
        empty=self.call('AircraftConfiguratorV2.library.Tail.TailAssembly',{'enabled':wrap(False,'Boolean')})
        self.assertEqual(empty,dict(solids=[],ribs=[],spars=[]))

    def test_naca_replacement_reaches_all_reference_wings_and_bwb_shoulder(self):
        source=(ROOT/(PROJECT+'Aircraft.mt')).read_text(encoding='utf-8')
        selected=redeclare_source(source,'airfoil','Geometry.Profiles.NacaAirfoilSection')
        catalog=compile_catalog(ROOT,source_overrides={PROJECT+'Aircraft.mt':selected})
        self.assertFalse(catalog['problems'])
        for name,total in [('Airliner777Inspired',138),('BusinessJet',90),('BlendedTransport',None)]:
            with self.subTest(name=name):
                workspace=library_workspace(ROOT,PROJECT+name+'.mt',compiled_catalog=catalog)
                self.assertFalse(workspace.get('evaluation_error'))
                self.assertFalse(workspace.get('warnings'))
                wire=workspace['wireframe'];result=wire['port_results']['make_output']
                self.assertEqual(len(wire['meshes']),total if total is not None else 57+len(result['frames']))
                self.assertEqual(len(result['longerons']),4)
                self.assertTrue(all(s['valid'] and s['closed'] and s['volume']>0 and s['triangles'] for s in wire['meshes']))
                trace=wire['program_trace']
                wings=[r for r in trace if (r.get('declared_at') or {}).get('replaceable_slot')=='wing']
                self.assertEqual(len(wings),2)
                for wing in wings:
                    self.assertEqual(wing['inputs']['profile'][0]['spline_spec']['kind'],'B-spline')
                    self.assertEqual(wing['outputs']['rootSections'][0]['spline_spec']['kind'],'B-spline')
                if name=='BlendedTransport':
                    body=next(r for r in trace if r['class']=='NativeSectionLoft')
                    # A shared unit profile and exact end sections, not visually similar proxies.
                    for index,wing in [(0,wings[0]),(-1,wings[1])]:
                        shoulder=body['inputs']['sections'][index]
                        root=wing['outputs']['rootSections']
                        origin=wing['inputs']['root']['origin']['coordinates']
                        for boundary in range(2):
                            for p in [0,.2,.6,1]:
                                a=curve_point(shoulder[boundary],p)['coordinates']
                                b=curve_point(root[boundary],p)['coordinates']
                                self.assertLess(math.dist(a,[b[k]+origin[k] for k in range(3)]),1e-8)
        self.assertEqual((ROOT/(PROJECT+'Aircraft.mt')).read_text(encoding='utf-8'),source)


if __name__=='__main__':unittest.main()
