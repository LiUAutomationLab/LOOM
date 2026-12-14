"""Independent native checks for the reference-inspired bodies and reusable structure."""
import math
from pathlib import Path
import unittest

from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.TopAbs import TopAbs_IN, TopAbs_OUT
from OCP.gp import gp_Pnt

from geometry_mesh import read_native_solid
from kg2_methods import compile_catalog
from mt_composites import method_class
from mt_compute import ComputeRuntime, wrap, plain
from studio_source_editing import authored_workspace
from studio_library import source_path

ROOT=Path(__file__).resolve().parents[1]/'model_library'
PROJECT=source_path(ROOT,'User Library/AircraftConfiguratorV2/Aircraft.mt').parent.relative_to(ROOT).as_posix()+'/'


class AircraftStructureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog=compile_catalog(ROOT)

    def call(self,name,args):
        runtime=ComputeRuntime(self.catalog)
        result=plain(runtime.call(method_class(self.catalog,name),args,'test'))
        self.assertLess(runtime.steps,200000)
        return result

    def test_straight_l_stringer_volume_matches_its_mt_section(self):
        points=[{'coordinates':p} for p in [[0,1,0],[10/3,1,0],[20/3,1,0],[10,1,0]]]
        curve=self.call('Geometry.Curves.BezierCurve',{'controlPoints':wrap(points,'List<Point>')})['spline']
        solid=self.call('Geometry.Solids.AngleStringer',{'path':wrap([curve],'List<SplineCurve>')})['solid']
        self.assertAlmostEqual(solid['volume'],10*(.04*.003+.025*.003-.003**2),places=10)
        read_native_solid(solid,'L-section acceptance')

    def test_analytic_arcs_do_not_require_cubic_control_points(self):
        from geometry_splines import arc_curve
        from mt_compute import cast
        from mt_value_evaluator import validate_value
        arc=arc_curve({'coordinates':[0,0,0]}, {'origin':[0,0,0],'normal':[1,0,0]},1,0,math.pi)
        self.assertNotIn('controlPoints',arc)
        cast(wrap(arc,'SplineCurve'),'SplineCurve')
        validate_value(arc,'SplineCurve')

    def test_smooth_patch_seams_share_positions_and_physical_derivatives(self):
        curves=[]
        for x,width in [(0,1),(2,2),(5,3),(8,2)]:
            row=self.call('Geometry.Profiles.TangentOvalSection',{
                'x':wrap(x,'Length'),'width':wrap(width,'Length'),'height':wrap(width,'Length')})
            curves.append(row['curves'][0])
        nets=[]
        for neighbours, parameters in [([curves[0],curves[0],curves[1],curves[2]],[0,0,2,5]),
                                        ([curves[0],curves[1],curves[2],curves[3]],[0,2,5,8])]:
            result=self.call('Geometry.Surfaces.CubicLoftPatch',{
                'neighbours':wrap(neighbours,'List<SplineCurve>'),
                'parameters':wrap(parameters,'List<Length>')})
            self.assertTrue(result['surface']['valid'])
            nets.append(result['controlPoints'])
        for pole in range(4):
            self.assertEqual(nets[0][3][pole]['coordinates'],nets[1][0][pole]['coordinates'])
            for axis in range(3):
                incoming=3*(nets[0][3][pole]['coordinates'][axis]-nets[0][2][pole]['coordinates'][axis])/2
                outgoing=3*(nets[1][1][pole]['coordinates'][axis]-nets[1][0][pole]['coordinates'][axis])/3
                self.assertAlmostEqual(incoming,outgoing,places=10)

    def test_i_beam_has_actual_web_flanges_and_open_sides(self):
        corners=[{'coordinates':p} for p in [[0,0,-.5],[0,0,.5],[0,-10,.5],[0,-10,-.5]]]
        args={'corners':wrap(corners,'List<Point>'),'webThickness':wrap(.01,'Length'),
              'flangeWidth':wrap(.12,'Length'),'flangeThickness':wrap(.02,'Length')}
        solid=self.call('Geometry.Solids.TaperedIBeam',args)['solid']
        self.assertAlmostEqual(solid['volume'],.146,places=8)
        shape=read_native_solid(solid,'I-beam acceptance')
        for point, expected in [([.01,-5,0],TopAbs_IN),([.04,-5,0],TopAbs_OUT),([.04,-5,.5],TopAbs_IN)]:
            self.assertEqual(BRepClass3d_SolidClassifier(shape,gp_Pnt(*point),1e-7).State(),expected)

    def test_reference_presets_use_the_same_assembly_and_real_open_frames(self):
        for name, total, span, stringers, style in [
                ('Airliner777Inspired',138,64.8,8,'underwing'),
                ('BusinessJet',90,30.35,8,'aft'),
                ('BlendedTransport',None,50,18,'dorsal')]:
            with self.subTest(name=name):
                workspace=authored_workspace(ROOT,PROJECT+name+'.mt')
                self.assertFalse(workspace.get('evaluation_error'))
                self.assertFalse(workspace.get('warnings'))
                wire=workspace['wireframe'];out=wire['port_results']['make_output']
                self.assertEqual(len(wire['meshes']),total if total is not None else 57+len(out['frames']))
                length=73.9 if name=='Airliner777Inspired' else 30.4 if name=='BusinessJet' else 24
                # Native bounds of trimmed spline faces can conservatively
                # overestimate an extremum by a few hundredths of a millimetre.
                stations={round((s['bounds'][0]+s['bounds'][3])/2,3) for s in out['frames']}
                for frame in out['frames']:
                    center=(frame['bounds'][0]+frame['bounds'][3])/2
                    self.assertAlmostEqual(center,round(center-.5)+.5,delta=1e-4)
                self.assertEqual(stations,{i+.5 for i in range(math.ceil(length-.5))})
                self.assertEqual(len(out['stringers']),stringers)
                self.assertEqual(len(out['longerons']),4)
                self.assertEqual(len(out['tailRibs']),0 if name=='BlendedTransport' else 12)
                self.assertEqual(len(out['tailSpars']),0 if name=='BlendedTransport' else 6)
                self.assertTrue(all(m['valid'] and m['closed'] and m['volume']>0 and m['triangles'] for m in wire['meshes']))
                all_bounds=[s['bounds'] for s in out['wings']]
                self.assertAlmostEqual(max(b[4] for b in all_bounds)-min(b[1] for b in all_bounds),span,places=5)
                trace=wire['program_trace']
                engine=next(row for row in trace if row['class']=='EnginePair')
                self.assertEqual(engine['inputs']['style'],style)
                self.assertFalse(any('naca' in row['class'].lower() for row in trace))
                patches=[row for row in trace if row['class']==('NativeSectionLoft' if name=='BlendedTransport' else 'BezierSurface')]
                self.assertTrue(patches)
                for frame in out['frames'][::max(1,len(out['frames'])//4)]:
                    native=read_native_solid(frame,'Perimeter frame acceptance')
                    x=(frame['bounds'][0]+frame['bounds'][3])/2
                    self.assertEqual(BRepClass3d_SolidClassifier(native,gp_Pnt(x,0,0),1e-6).State(),TopAbs_OUT)
                if name=='Airliner777Inspired':
                    frame=out['frames'][len(out['frames'])//2]
                    x=(frame['bounds'][0]+frame['bounds'][3])/2
                    native=read_native_solid(frame,'Frame depth test')
                    self.assertEqual(BRepClass3d_SolidClassifier(native,gp_Pnt(x,.485*6.2,0),1e-6).State(),TopAbs_IN)
                    self.assertLess(frame['volume']/(math.pi*(6.2/2)**2*.018),.15)


if __name__=='__main__': unittest.main()
