"""Grasshopper-granularity MT composition, shared library contracts and typed dataflow."""
from pathlib import Path
import json,shutil,tempfile,unittest
from kg2_methods import compile_catalog,parse_mt
from mt_composites import method_class
from mt_compute import ComputeRuntime,wrap,plain
from mt_dataflow import ordered_body
from mt_descriptor import parse_descriptor
from mt_iteration import validate_iterations
from studio_source_editing import authored_workspace,save_source
from studio_body_editing import edit_expression,edit_module

ROOT=Path(__file__).resolve().parents[1];LIBRARY=ROOT/'model_library'
MODEL='User Library/B2SimpleTruss/B2SimpleTruss.mt'
TRUSS='User Library/B2SimpleTruss/library/Truss.mt'
WALL='User Library/old/StraightWallSolid/library/Wall.mt'

class HighLevelModellingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog=compile_catalog(LIBRARY)
        cls.before=json.loads((ROOT/'tests/benchmarks/high_level_before.json').read_text(encoding='utf8'))

    def call(self,name,**values):
        definition=method_class(self.catalog,name)
        specs={p['name']:p['type'] for p in [*definition['method_signature']['value_inputs'],*definition['method_signature']['geometry_inputs']]}
        runtime=ComputeRuntime(self.catalog)
        return plain(runtime.call(definition,{n:wrap(v,specs[n]) for n,v in values.items()},'proof')),runtime

    def test_explicit_pattern_repetition_empty_phase_and_source_indices(self):
        for count,pattern,expected in [(0,[],[]),(5,[True,False],[True,False,True,False,True]),(3,[False],[False]*3)]:
            self.assertEqual(self.call('Collections.Lists.PatternMask',count=count,pattern=pattern)[0]['mask'],expected)
        with self.assertRaises(ValueError):self.call('Collections.Lists.PatternMask',count=1,pattern=[])
        with self.assertRaises(ValueError):self.call('Collections.Lists.PatternMask',count=-1,pattern=[True])
        v,_=self.call('Collections.Lists.DispatchPattern<Integer>',items=[3,4,5,6,7],pattern=[True,False])
        self.assertEqual(v,{'matched':[3,5,7],'unmatched':[4,6],'matchedIndices':[0,2,4],'unmatchedIndices':[1,3]})

    def test_typed_pairing_neighbors_and_three_stream_order(self):
        self.assertEqual(self.call('Collections.Lists.ZipStrict<Integer,Boolean>',left=[1,2],right=[False,True])[0],
                         {'first':[1,2],'second':[False,True],'count':2})
        with self.assertRaises(ValueError):self.call('Collections.Lists.ZipStrict<Integer,Boolean>',left=[1],right=[])
        for items in [[],[3],[3,1,4]]:
            for closed in [False,True]:
                first=items[:-1];second=items[1:]
                if closed and len(items)>1:first=first+[items[-1]];second=second+[items[0]]
                self.assertEqual(self.call('Collections.Lists.ConsecutivePairs<Integer>',items=items,closed=closed)[0],{'first':first,'second':second})
        self.assertEqual(self.call('Collections.Lists.Interleave3<Integer>',first=[1,4],second=[2,5],third=[3,6])[0]['results'],[1,2,3,4,5,6])
        with self.assertRaises(ValueError):self.call('Collections.Lists.Interleave3<Integer>',first=[1],second=[],third=[3])

    def test_geometric_wrappers_call_real_mts_and_preserve_inputs(self):
        points=[{'coordinates':[0,0,0]},{'coordinates':[1,2,0]}]
        moved,r=self.call('Geometry.Points.MovePoints',points=points,dz=3)
        self.assertEqual([p['coordinates'] for p in moved['points']],[[0,0,3],[1,2,3]])
        self.assertEqual(sum(t['operation']=='pointOffset' for t in r.trace),2)
        self.assertEqual(points,[{'coordinates':[0,0,0]},{'coordinates':[1,2,0]}])
        spheres,r=self.call('Geometry.Solids.SpheresAtPoints',centers=moved['points'],radius=.1)
        self.assertEqual(sum(t['operation']=='sphere' for t in r.trace),2)
        self.assertTrue(all(s['closed'] and s['volume']>0 for s in spheres['solids']))
        self.assertEqual(self.call('Geometry.Points.MovePoints',points=[])[0]['points'],[])
        self.assertEqual(self.call('Geometry.Solids.SpheresAtPoints',centers=[])[0]['solids'],[])
        with self.assertRaises(ValueError):self.call('Geometry.Curves.ConnectPointPairs',startPoints=points,endPoints=points[:1])

    def test_shared_prismatic_skeleton_is_not_wall_specific(self):
        for coords in [[[0,0,0],[2,0,0],[1,3,0]],[[0,0,0],[2,0,0],[2,1,0],[0,1,0]]]:
            points=[{'coordinates':p} for p in coords]
            result,_=self.call('Geometry.Assembly.PrismaticSkeleton',baseCorners=points,height=4)
            self.assertEqual(len(result['lines']),3*len(points))
            self.assertEqual([p['coordinates'] for p in result['topCorners']],[[x,y,z+4] for x,y,z in coords])
            for i,p in enumerate(points):
                bottom,top,vertical=result['lines'][3*i:3*i+3]
                self.assertEqual(bottom['startPoint']['coordinates'],p['coordinates'])
                self.assertEqual(vertical['endPoint']['coordinates'],result['topCorners'][i]['coordinates'])

    def definition(self,body):
        source='''MT FlowProof { descriptor { usage Template; execution Dataflow; }
          methodSignature { output Integer result source collections.total.product; }
          collections { '''+body+''' } }'''
        return parse_mt(LIBRARY/'User Library/FlowProof/FlowProof.mt',LIBRARY,source=source)['methods'][0]

    def test_forward_dependencies_form_one_typed_plan_and_reject_cycles(self):
        definition=self.definition('''module Collections.Math.MultiplyInteger total { left = collections.seed.product; right = 3; };
            module Collections.Math.MultiplyInteger seed { left = 2; right = 4; };''')
        self.assertEqual([r['id'] for r in ordered_body(definition)],['seed','total'])
        self.assertEqual(plain(ComputeRuntime(self.catalog).call(definition,{},'proof'))['result'],24)
        for body in [
            'module Collections.Math.MultiplyInteger total { left = collections.total.product; right = 3; };',
            'module Collections.Math.MultiplyInteger total { left = collections.missing.product; right = 3; };',
            'let Integer a=1;let Integer a=2;module Collections.Math.MultiplyInteger total {left=a;right=2;};',
            'let List<Integer> values=[];for each item in [] { append 1 to values; }',
            'module Collections.Math.MultiplyInteger total { left = 2 m; right = 3; };']:
            with self.subTest(body=body),self.assertRaises(ValueError):validate_iterations(self.definition(body),self.catalog)

    def test_b2_matches_captured_geometry_with_no_project_loops(self):
        w=authored_workspace(LIBRARY,MODEL);self.assertFalse(w['warnings'])
        self.assertEqual([{'points':c['points'],'length':c.get('length')} for c in w['wireframe']['curves']],self.before['B2']['curves'])
        for current,old in zip(w['wireframe']['meshes'],self.before['B2']['meshes']):
            for key in ['center','radius','volume','bounds','closed']:self.assertEqual(current.get(key),old[key])
        t=authored_workspace(LIBRARY,TRUSS);self.assertEqual(len(t['body_graph']['nodes']),12)
        self.assertEqual(t['body_graph']['execution_mode'],'Unified')
        self.assertFalse(any(s['kind'] in {'forEach','append','if'} for s in parse_descriptor(t['source'])['body']))
        self.assertEqual(sum(n['kind']=='Module' for n in t['body_graph']['nodes']),10)
        for node in t['body_graph']['nodes']:
            if node['kind']=='Module':self.assertTrue(node['class_source_path'].startswith('Standard Library/'))

    def test_wall_keeps_native_solid_and_ordered_skeleton(self):
        w=authored_workspace(LIBRARY,self.before['Wall']['source_path']);self.assertFalse(w['warnings'])
        for current,old in zip(w['wireframe']['meshes'],self.before['Wall']['meshes']):
            for key in ['volume','bounds','closed']:self.assertEqual(current.get(key),old[key])
        old=authored_workspace(LIBRARY,WALL,self.before['Wall']['helper_source'])
        new=authored_workspace(LIBRARY,WALL)
        def endpoints(value):return [(line['startPoint']['coordinates'],line['endPoint']['coordinates']) for line in value]
        self.assertEqual(endpoints(old['wireframe']['port_results']['make_output']['skeleton']),endpoints(new['wireframe']['port_results']['make_output']['skeleton']))
        self.assertEqual(sum(n['kind']=='Module' for n in new['body_graph']['nodes']),4)

    def test_truss_accepts_a_supplied_oblique_line_and_shared_methods_are_standard(self):
        baseline={'startPoint':{'coordinates':[1,2,3]},'endPoint':{'coordinates':[9,6,7]}}
        result,_=self.call('B2SimpleTruss.library.Truss',baseline=baseline,runCount=2,height=2,jointRadius=.1)
        self.assertEqual([p['coordinates'] for p in result['jointCenters']],[[1,2,3],[3,3,6],[5,4,5],[7,5,8],[9,6,7]])
        self.assertEqual(len(result['joints']),5)
        for name in ['Collections.Lists.DispatchPattern<Point>','Collections.Lists.ZipStrict<Point,Point>',
                     'Geometry.Points.MovePoints','Geometry.Solids.SpheresAtPoints','Geometry.Assembly.PrismaticSkeleton']:
            self.assertTrue(method_class(self.catalog,name)['source_path'].startswith('Standard Library/'))

    def test_formula_and_forward_binding_edits_roundtrip(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-tmp') as folder:
            library=Path(folder)/'model_library';shutil.copytree(LIBRARY,library)
            w=authored_workspace(library,TRUSS)
            changed=edit_expression(library,{'source_path':TRUSS,'source':w['source'],'node_id':'body:algorithm.divisions','field':'binding','port':'right','expression':'3'})
            self.assertEqual(len(changed['wireframe']['port_results']['make_output']['joints']),25)
            edited=edit_module(library,{'source_path':TRUSS,'source':changed['source'],'scope':'algorithm','symbol':'topBeam','bindings':{'points':'web.results'}})
            save_source(library,TRUSS,edited['source'],w['content_hash'])
            reopened=authored_workspace(library,TRUSS)
            self.assertEqual(reopened['body_graph'],edited['body_graph']);self.assertEqual(reopened['wireframe'],edited['wireframe'])
            with self.assertRaises(ValueError):edit_module(library,{'source_path':TRUSS,'source':reopened['source'],'scope':'algorithm','symbol':'divided',
                'bindings':{'baseline':'inputs.baseline','divisions':'alternating.matchedIndices[0]'}})

    def test_class_output_boundary_maps_each_pin_to_the_exact_signature_declaration(self):
        for path in [TRUSS,WALL]:
            w=authored_workspace(LIBRARY,path)
            node=next(n for n in w['body_graph']['nodes'] if n['id']=='body:@outputs')
            self.assertEqual(node['label'],'Declared class outputs')
            self.assertEqual(node['boundary_kind'],'class_outputs')
            self.assertIsNone(node['class_source_path'])
            self.assertEqual(node['source_section'],'methodSignature')
            names={p['name'] for p in w['entry']['method_signature']['outputs']}
            self.assertEqual({p['name'] for p in node['inputs']},names)
            location=w['source_map'][node['id']]
            self.assertTrue(w['source'][location['start']:location['end']].startswith('methodSignature'))
            for port in node['inputs']:
                location=w['source_map'][port['declaration_source_id']]
                self.assertEqual(w['source'][location['start']:location['end']],port['declaration'])
                self.assertTrue(port['declaration'].startswith('output '+port['type']+' '+port['name']))
                self.assertIn('source '+port['source_ref'],port['declaration'])
                self.assertEqual(port['declaration_line'],w['source'].count('\n',0,location['start'])+1)
        changed=authored_workspace(LIBRARY,TRUSS,(LIBRARY/TRUSS).read_text(encoding='utf8').replace('output List<Point> jointCenters','output List<Point> stationPoints'))
        ports=next(n['inputs'] for n in changed['body_graph']['nodes'] if n['id']=='body:@outputs')
        self.assertEqual({p['name'] for p in ports},{'beams','joints','stationPoints'})

    def test_loop_updated_lists_are_not_presented_as_class_outputs(self):
        w=authored_workspace(LIBRARY,'Standard Library/Geometry/02Points/MovePoints.mt')
        loop=next(n for n in w['body_graph']['nodes'] if n['kind']=='Loop')
        node=next(n for n in loop['regions']['body']['nodes'] if n['kind']=='LanguageOutputs')
        self.assertEqual(node['label'],'Updated lists')
        self.assertEqual(node['boundary_kind'],'scope_updates')
        self.assertEqual([p['name'] for p in node['inputs']],['moved'])
        self.assertNotIn('source_section',node)
        self.assertFalse(any(p.get('declaration_source_id') for p in node['inputs']))

if __name__=='__main__':unittest.main()
