import copy
import shutil
import tempfile
import unittest
from pathlib import Path

from kg2_methods import compile_catalog,parse_mt
from mt_compute import ComputeRuntime,plain,wrap
from mt_composites import method_class
from mt_call_cache import reuse_calls
from geometry_plane_clip import clip_solid_by_plane
from geometry_closed_surfaces import closed_surface_solid
from tests.test_closed_surface_solid import box_faces
from studio_source_editing import authored_workspace,save_source
from studio_library_workspace import evaluate_library_workspace
from studio_configuration import edit_configuration
from studio_visibility import edit_visibility
from studio_body_editing import edit_graph

ROOT=Path(__file__).resolve().parents[1];LIBRARY=ROOT/'model_library'
EXAMPLE='User Library/SplineWing/WingWithRib.mt'


class WingRibTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog=compile_catalog(LIBRARY)
        cls.base=authored_workspace(LIBRARY,EXAMPLE)

    def test_rib_is_real_closed_intersection_with_independent_analytic_volume(self):
        w=self.base
        self.assertFalse(w['compilation_error']);self.assertNotIn('evaluation_error',w)
        meshes={m['label']:m for m in w['wireframe']['meshes']};rib=meshes['rib']
        self.assertTrue(rib['valid']);self.assertTrue(rib['closed']);self.assertEqual(rib['face_count'],4)
        self.assertAlmostEqual(rib['bounds'][1],-2.52,delta=2e-7)
        self.assertAlmostEqual(rib['bounds'][4],-2.48,delta=2e-7)
        # Exact profile area coefficient; integrate squared linear chord across
        # the 40mm slab. This is independent of native Boolean implementation.
        wing=authored_workspace(LIBRARY,'User Library/SplineWing/SplineWing.mt')
        p={r['name']:r['number'] for r in wing['configuration_parameters']}
        half=p['span']/2;slope=(p['tipChord']-p['rootChord'])/half
        chord=p['rootChord']+slope*2.5;thickness=.04
        coefficient=(p['upperStrength']+p['lowerStrength'])*(6-.35)/60
        expected=coefficient*(chord*chord*thickness+slope*slope*thickness**3/12)
        # Boolean trimming and native volume integration have finite tolerances.
        self.assertAlmostEqual(rib['volume'],expected,delta=1e-8)
        self.assertFalse(meshes['wing']['visibility']);self.assertTrue(rib['visibility'])
        calls=w['wireframe']['program_trace']
        clips=[c for c in calls if c['operation']=='clipSolidByPlane']
        self.assertEqual(len(clips),2)
        self.assertEqual([c['inputs']['plane']['normal'] for c in clips],[[0,1,0],[0,-1,0]])
        modules=[n for n in w['body_graph']['nodes'] if n['kind']=='Module']
        self.assertEqual([n['label'] for n in modules],['wing','rib'])

    def test_station_and_thickness_change_the_actual_cut_and_outside_cut_fails(self):
        def change(name,expression):
            return edit_configuration(LIBRARY,dict(source_path=EXAMPLE,source=self.base['source'],parameter=name,expression=expression))
        moved=change('station','-1 m');rib=next(m for m in moved['wireframe']['meshes'] if m['label']=='rib')
        self.assertAlmostEqual(rib['bounds'][1],-1.02,delta=2e-7)
        self.assertAlmostEqual(rib['bounds'][4],-.98,delta=2e-7)
        thicker=change('thickness','0.08 m');thick=next(m for m in thicker['wireframe']['meshes'] if m['label']=='rib')
        base=next(m for m in self.base['wireframe']['meshes'] if m['label']=='rib')
        self.assertGreater(thick['volume'],base['volume']*1.99)
        self.assertAlmostEqual(thick['bounds'][4]-thick['bounds'][1],.08,delta=3e-7)
        with self.assertRaisesRegex(ValueError,'empty or disconnected'):change('station','-20 m')
        outside=authored_workspace(LIBRARY,EXAMPLE,self.base['source'].replace('default -2.5 m','default -20 m'))
        self.assertIn('empty or disconnected',outside['evaluation_error'])
        self.assertFalse(outside.get('wireframe',{}).get('meshes'))

    def test_generic_clip_has_no_wing_assumptions_and_uses_exact_topology(self):
        box=closed_surface_solid(box_faces());box['vertices']=[];box['triangles']=[]
        plane={'origin':[1,0,0],'normal':[2,0,0]}
        for positive in [False,True]:
            cut=clip_solid_by_plane(box,plane,positive)
            self.assertAlmostEqual(cut['volume'],12,places=7);self.assertTrue(cut['closed'])
        fake=copy.deepcopy(box);fake.pop('native_brep')
        with self.assertRaisesRegex(ValueError,'exact native solid'):clip_solid_by_plane(fake,plane,True)
        with self.assertRaisesRegex(ValueError,'nonzero'):clip_solid_by_plane(box,{'origin':[0,0,0],'normal':[0,0,0]},True)

    def test_visibility_draft_save_reopen_and_geometry_invariance(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-tmp') as temporary:
            library=Path(temporary)
            shutil.copytree(LIBRARY/'Standard Library',library/'Standard Library')
            shutil.copytree(LIBRARY/'User Library/SplineWing',library/'User Library/SplineWing')
            before=authored_workspace(library,EXAMPLE)
            payload=dict(source_path=EXAMPLE,source=before['source'],port='wing',visible=True)
            shown=edit_visibility(library,payload)
            self.assertIn('outputs.wing.visibility = true;',shown['source'])
            self.assertEqual((library/EXAMPLE).read_text(),before['source'])
            hidden=edit_visibility(library,{**payload,'source':shown['source'],'visible':False})
            self.assertEqual(hidden['source'].count('outputs.wing.visibility'),1)
            for a,b in zip(before['wireframe']['meshes'],hidden['wireframe']['meshes']):
                self.assertEqual(a['vertices'],b['vertices']);self.assertEqual(a['volume'],b['volume'])
            positions={'body:algorithm.rib':{'x':760,'y':220}}
            save_source(library,EXAMPLE,hidden['source'],before['content_hash'],node_positions=positions)
            reopened=authored_workspace(library,EXAMPLE)
            self.assertIn('outputs.wing.visibility = false;',reopened['source'])
            self.assertFalse(next(m for m in reopened['wireframe']['meshes'] if m['label']=='wing')['visibility'])
            self.assertEqual(reopened['layout_positions']['body:algorithm.rib'],positions['body:algorithm.rib'])

    def run_source(self,source,values=None):
        method=parse_mt(LIBRARY/'User Library/VisibilityProof.mt',LIBRARY,source=source)['methods'][0]
        return plain(ComputeRuntime(self.catalog).call(method,values or {},'proof'))

    def test_visibility_is_typed_and_does_not_mutate_aliases_or_cached_calls(self):
        source='''MT VisibilityProof {
          methodSignature { input Boolean show source configuration.show; output Point hidden source algorithm.p.point; output Point shown source algorithm.alias; }
          configuration { parameter Boolean show default false; }
          algorithm {
            module Geometry.Points.PointXYZ p;
            let Point alias = p.point;
            p.point.visibility = inputs.show;
            outputs.shown.visibility = true;
          }
        }'''
        with reuse_calls():
            hidden=self.run_source(source);shown=self.run_source(source,{'show':wrap(True,'Boolean')})
            again=self.run_source(source)
        self.assertFalse(hidden['hidden']['visibility']);self.assertTrue(hidden['shown']['visibility'])
        self.assertTrue(shown['hidden']['visibility']);self.assertFalse(again['hidden']['visibility'])
        self.assertEqual(hidden['hidden']['coordinates'],shown['hidden']['coordinates'])
        for bad in ['1','"false"']:
            with self.subTest(bad=bad),self.assertRaisesRegex(ValueError,'Boolean'):
                self.run_source(source.replace('p.point.visibility = inputs.show','p.point.visibility = '+bad))
        invalid=source.replace('let Point alias = p.point;','let Integer alias = 2;').replace('output Point shown','output Integer shown')
        with self.assertRaisesRegex(ValueError,'only target geometry'):self.run_source(invalid)

    def test_list_and_nested_geometry_visibility_and_curve_preview(self):
        source='''MT VisibilityProof {
          methodSignature { output List<List<Point>> points source algorithm.rows; }
          algorithm {
            module Geometry.Points.PointXYZ p;
            let List<Point> empty = [];
            let List<List<Point>> rows = [[p.point], empty];
            rows.visibility = false;
          }
        }'''
        self.assertFalse(self.run_source(source)['points'][0][0]['visibility'])
        example=self.base['source'].replace('wing.visibility = false;','wing.visibility = true;')
        self.assertTrue(next(m for m in authored_workspace(LIBRARY,EXAMPLE,example)['wireframe']['meshes'] if m['label']=='wing')['visibility'])
        wing=authored_workspace(LIBRARY,'User Library/SplineWing/SplineWing.mt')
        w=edit_visibility(LIBRARY,dict(source_path='User Library/SplineWing/SplineWing.mt',source=wing['source'],port='sections',visible=False))
        self.assertTrue(w['wireframe']['curves']);self.assertTrue(all(c['visibility'] is False for c in w['wireframe']['curves']))

    def test_primitive_output_visibility_works_in_native_and_legacy_point_previews(self):
        relative='Standard Library/Geometry/02Points/PointXYZ.mt'
        source=(LIBRARY/relative).read_text()
        w=edit_visibility(LIBRARY,dict(source_path=relative,source=source,port='point',visible=False))
        evaluated=evaluate_library_workspace(LIBRARY,dict(source_path=relative,source=w['source']))
        self.assertTrue(evaluated['wireframe']['points'])
        self.assertTrue(all(p['visibility'] is False for p in evaluated['wireframe']['points']))
        cat=compile_catalog(LIBRARY,source_overrides={relative:w['source']})
        result=plain(ComputeRuntime(cat).call(method_class(cat,'Geometry.Points.PointXYZ'),{},'point'))
        self.assertFalse(result['point']['visibility'])

    def test_hidden_lines_hide_their_derived_endpoint_markers_in_flat_and_nested_outputs(self):
        source='''MT WingWithRib {
          methodSignature { output Line line source algorithm.segment.line; output List<List<Line>> rows source algorithm.rows; }
          algorithm {
            module Geometry.Points.PointXYZ a;
            module Geometry.Points.PointXYZ b;
            b.y = 1 m;
            module Geometry.Curves.TwoPointLine segment;
            segment.startPoint = a.point;
            segment.endPoint = b.point;
            segment.visibility = false;
            let List<List<Line>> rows = [[segment.line]];
          }
        }'''
        for draft in [source,source.replace('output Line line source algorithm.segment.line;','')]:
            wire=authored_workspace(LIBRARY,EXAMPLE,draft)['wireframe']
            self.assertTrue(wire['edges']);self.assertTrue(wire['points'])
            self.assertTrue(all(r['visibility'] is False for kind in ['edges','points'] for r in wire[kind]))

    def test_deleting_module_removes_its_visibility_assignment(self):
        # Use a temporary unused module so class outputs remain bound.
        source=self.base['source'].replace('    wing.visibility = false;',
            '    module Geometry.Points.PointXYZ temporary;\n    temporary.visibility = false;\n    wing.visibility = false;')
        result=edit_graph(LIBRARY,dict(source_path=EXAMPLE,source=source,action='delete',node_ids=['body:algorithm.temporary'],connections=[]))
        self.assertNotIn('temporary',result['source']);self.assertFalse(result.get('compilation_error'))


if __name__=='__main__':unittest.main()
