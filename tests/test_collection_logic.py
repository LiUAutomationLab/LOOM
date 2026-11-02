"""Boolean/control semantics and the source-backed graph, independent of model names."""
from pathlib import Path
import itertools
import json
import shutil
import tempfile
import unittest

from kg2_methods import compile_catalog,parse_mt
from mt_compute import ComputeRuntime,plain,wrap
from mt_composites import method_class
from mt_descriptor import Parser,parse_descriptor
from mt_iteration import infer,validate_iterations
from mt_control_graph import control_graph,statement_paths
from studio_source_editing import authored_workspace,save_source
from studio_body_editing import edit_expression,edit_module

ROOT=Path(__file__).resolve().parents[1]
LIBRARY=ROOT/'model_library'
TRUSS='User Library/B2SimpleTruss/library/Truss.mt'
WALL='User Library/old/StraightWallSolid/library/Wall.mt'


def proof(body,signature='output List<Integer> values source collections.values;'):
    return 'MT LogicProof { descriptor { usage Template; } methodSignature { '+signature+' } collections { '+body+' } }'


class CollectionLogicTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.catalog=compile_catalog(LIBRARY)

    def evaluate(self,source):
        definition=parse_mt(LIBRARY/'User Library/LogicProof/LogicProof.mt',LIBRARY,source=source)['methods'][0]
        runtime=ComputeRuntime(self.catalog)
        return plain(runtime.call(definition,{},'proof')),runtime,definition

    def call(self,name,**args):
        definition=method_class(self.catalog,'Collections.'+name)
        specs={p['name']:p['type'] for p in definition['method_signature']['value_inputs']}
        return plain(ComputeRuntime(self.catalog).call(definition,{k:wrap(v,specs[k]) for k,v in args.items()},'test'))

    def test_boolean_truth_tables_and_controls(self):
        for left,right in itertools.product([False,True],repeat=2):
            for name,expected in [('And',left and right),('Or',left or right),('Xor',left!=right)]:
                self.assertIs(self.call('Logic.'+name,left=left,right=right)['result'],expected)
            self.assertIs(self.call('Logic.Not',value=left)['result'],not left)
        from studio_parameter_controls import value_control
        self.assertEqual(value_control('Boolean',Parser('false').expression())['editor'],'boolean')
        from mt_port_types import port_type,is_value_type
        self.assertTrue(is_value_type('Boolean'));self.assertEqual(port_type('List<Boolean>')['shape'],'list')

    def test_precedence_units_remainder_and_lazy_expressions(self):
        runtime=ComputeRuntime(self.catalog)
        expressions={'not 1 > 2 and true or false':True,'1000 mm == 1 m':True,'2 m < 3 m':True,
                     '-1 % 2':1,'if true then 7 else 1 / 0':7,'false and (1 / 0 > 0)':False,
                     'true or (1 / 0 > 0)':True}
        for expression,expected in expressions.items():
            node=Parser(expression).expression();infer(node,{})
            self.assertEqual(plain(runtime.expression(node,{})),expected,expression)
        for expression in ['1 m < 1 deg','true + 1','1 and false','1.5 % 2','if true then 1 m else 2 deg']:
            with self.subTest(expression=expression),self.assertRaises(ValueError):infer(Parser(expression).expression(),{})
        for expression in ['1 % 0','1 % -2']:
            with self.assertRaisesRegex(ValueError,'positive divisor'):runtime.expression(Parser(expression).expression(),{})

    def test_conditional_geometry_only_executes_selected_branch(self):
        source=proof('''let List<Integer> values=[];
          if false { module Geometry.Solids.Sphere invalid { center = {coordinates:[0 m,0 m,0 m]}; radius = -1 m; }; }
          else { append 42 to values; }''').replace('collections.values;','geometry.values;').replace('collections {','geometry {')
        result,runtime,_=self.evaluate(source)
        self.assertEqual(result['values'],[42]);self.assertFalse(any(r['operation']=='sphere' for r in runtime.trace))
        self.assertEqual(runtime.trace[0]['controls'][0]['branch'],'else')
        with self.assertRaises(ValueError):self.evaluate(source.replace('radius = -1 m','radius = 1 deg'))
        with self.assertRaises(ValueError):self.evaluate(proof('if false { let Integer hidden=1; } let List<Integer> values=[hidden];'))
        with self.assertRaises(ValueError):self.evaluate(proof('let List<Integer> values=[]; if 1 { append 2 to values; }'))

    def test_dispatch_strict_mask_order_indices_and_immutability(self):
        for items,mask in [([],[]),([4],[False]),([8,1,8,2],[True,False,False,True])]:
            result=self.call('Lists.Dispatch<Integer>',items=items,mask=mask)
            self.assertEqual(result['matched'],[v for v,m in zip(items,mask) if m])
            self.assertEqual(result['unmatched'],[v for v,m in zip(items,mask) if not m])
            recovered=[None]*len(items)
            for branch in ['matched','unmatched']:
                for index,value in zip(result[branch+'Indices'],result[branch]):recovered[index]=value
            self.assertEqual(recovered,items)
        with self.assertRaisesRegex(ValueError,'check failed'):self.call('Lists.Dispatch<Integer>',items=[1],mask=[])
        with self.assertRaises(ValueError):self.call('Lists.Dispatch<Integer>',items=[1],mask=[1])
        self.assertEqual(self.call('Lists.AppendItem<Integer>',items=[1,2],item=3)['results'],[1,2,3])

    def test_list_algorithms_and_explicit_sequence_semantics(self):
        for left,right,expected in [([],[],[]),([1,2,3],[4],[1,4,2,3]),([],[4,5],[4,5])]:
            self.assertEqual(self.call('Lists.Interleave<Integer>',left=left,right=right)['results'],expected)
        self.assertEqual(self.call('Lists.CloseSequence<Integer>',items=[])['results'],[])
        self.assertEqual(self.call('Lists.CloseSequence<Integer>',items=[2,4])['results'],[2,4,2])
        self.assertEqual(self.call('Lists.ItemAt<Integer>',items=[2,4],index=1)['item'],4)
        with self.assertRaisesRegex(ValueError,'index out of range'):self.call('Lists.ItemAt<Integer>',items=[2],index=-1)
        self.assertEqual(self.call('Series',start=3,step=-2,count=3)['values'],[3,1,-1])
        self.assertEqual(self.call('DomainRange',start=0,end=1,steps=4)['values'],[0,.25,.5,.75,1])
        with self.assertRaises(ValueError):self.call('DomainRange',steps=0)
        self.assertTrue(self.call('Comparison.CompareLength',left=1,right=2)['less'])
        self.assertEqual(self.call('Math.RemainderInteger',value=-3,divisor=2)['remainder'],1)
        self.assertEqual(self.call('Logic.Choose<Integer>',condition=False,whenTrue=3,whenFalse=4)['result'],4)

    def test_truss_and_wall_graphs_include_loops_and_actual_nested_modules(self):
        for path in [TRUSS,WALL]:
            # Keep explicit ordered-loop coverage using the captured pre-refactor MTs.
            snapshot=json.loads((ROOT/'tests/benchmarks/high_level_before.json').read_text(encoding='utf8'))
            source=snapshot['B2' if path==TRUSS else 'Wall']['helper_source']
            w=authored_workspace(LIBRARY,path,source);g=w['body_graph']
            self.assertEqual(g['basis'],'MT source control flow')
            loops=[n for n in g['nodes'] if n['kind']=='Loop'];self.assertEqual(len(loops),2)
            nested=[n for loop in loops for n in loop['regions']['body']['nodes']]
            classes=[n['class_name'] for n in nested if n['kind']=='Module']
            self.assertIn('Geometry.Points.PointOffset',classes)
            self.assertIn('Geometry.Solids.Sphere' if path==TRUSS else 'Geometry.Curves.TwoPointLine',classes)
            self.assertEqual([n['execution']['iterations'] for n in loops],[8,17] if path==TRUSS else [4,4])
            for node in [*g['nodes'],*nested]:
                if node.get('line'):self.assertIn(node['id'],w['source_map'])
            if path==TRUSS:
                polylines=[n for n in g['nodes'] if n.get('class_name')=='Geometry.Curves.Polyline']
                self.assertEqual(len(polylines),3)
                for p in polylines:self.assertTrue(any(e['target']==p['id'] and e['target_port']=='points' for e in g['edges']))
                web=next(n for n in polylines if n['label']=='webBeam')
                producer=next(e['source'] for e in g['edges'] if e['target']==web['id'])
                self.assertEqual(next(n for n in g['nodes'] if n['id']==producer)['kind'],'Append')

    def test_loop_and_nested_binding_edits_save_reopen_without_canvas_state(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-tmp') as folder:
            library=Path(folder)/'model_library';shutil.copytree(LIBRARY,library)
            snapshot=json.loads((ROOT/'tests/benchmarks/high_level_before.json').read_text(encoding='utf8'))
            w=authored_workspace(library,TRUSS,snapshot['B2']['helper_source']);g=w['body_graph'];loop=next(n for n in g['nodes'] if n['kind']=='Loop')
            top=next(n for n in loop['regions']['body']['nodes'] if n['kind']=='Module')
            changed=edit_module(library,{'source_path':TRUSS,'source':w['source'],'node_id':top['id'],
                  'bindings':{**top['bindings'],'dz':'inputs.height * 2'}})
            self.assertIn('dz = inputs.height * 2;',changed['source'])
            self.assertNotEqual(changed['wireframe']['curves'],w['wireframe']['curves'])
            saved=save_source(library,TRUSS,changed['source'],w['content_hash'])
            again=authored_workspace(library,TRUSS)
            self.assertEqual(again['body_graph'],changed['body_graph'])
            self.assertEqual(again['wireframe'],changed['wireframe'])
            shortened=edit_expression(library,{'source_path':TRUSS,'source':again['source'],'node_id':loop['id'],'expression':'range(3)'})
            self.assertEqual(next(n for n in shortened['body_graph']['nodes'] if n['kind']=='Loop')['execution']['iterations'],3)
            self.assertIn('for each run in range(3)',shortened['source'])

    def test_control_graph_has_no_wrong_list_to_scalar_wires(self):
        def check(g):
            nodes={n['id']:n for n in g['nodes']}
            for e in g['edges']:
                source=next(p for p in nodes[e['source']]['outputs'] if p['name']==e['source_port'])
                target=next(p for p in nodes[e['target']]['inputs'] if p['name']==e['target_port'])
                self.assertEqual(source['type'],target['type'])
            for n in g['nodes']:
                for child in n.get('regions',{}).values():check(child)
        for p in [TRUSS,WALL,'Standard Library/Collections/Lists/Dispatch.mt']:
            check(authored_workspace(LIBRARY,p)['body_graph'])

    def test_configure_boolean_and_input_node_reach_native_execution(self):
        from studio_configuration import edit_configuration
        from studio_parameter_controls import edit_input_control
        path='User Library/old/CollectionLogicProof/CollectionLogicProof.mt'
        w=authored_workspace(LIBRARY,path)
        self.assertFalse(w['warnings']);self.assertEqual(len(w['wireframe']['meshes']),4)
        disabled=edit_configuration(LIBRARY,{'source_path':path,'source':w['source'],'parameter':'includeJoints','expression':'false'})
        self.assertEqual(len(disabled['wireframe']['curves']),1)
        self.assertEqual(disabled['wireframe']['meshes'],[])
        self.assertFalse(any(t['operation']=='sphere' for t in disabled['wireframe']['program_trace']))
        enabled=edit_input_control(LIBRARY,{'source_path':path,'source':disabled['source'],
            'node_id':'body:collections.jointSwitch','expression':'true'})
        self.assertEqual(len(enabled['wireframe']['meshes']),4)
        self.assertIn('parameter Boolean includeJoints default true;',enabled['source'])
        self.assertEqual((LIBRARY/path).read_text(encoding='utf8'),w['source'])

    def test_whole_statement_edit_and_knowledge_conditionals(self):
        from mt_index_extract import extract
        path='User Library/old/CollectionLogicProof/CollectionLogicProof.mt'
        w=authored_workspace(LIBRARY,path)
        rows=list(statement_paths(parse_descriptor(w['source'])['body']))
        key,_,conditional=next(row for row in rows if row[2]['kind']=='if')
        text=w['source'][slice(*conditional['span'])].replace('collections.jointSwitch.value','false')
        changed=edit_expression(LIBRARY,{'source_path':path,'source':w['source'],'node_id':key,'field':'statement','expression':text})
        self.assertEqual(changed['wireframe']['meshes'],[])
        self.assertIn('if false {',changed['source'])
        elements,bindings,diagnostics=extract(w['source'],parse_mt(LIBRARY/path,LIBRARY,source=w['source']))
        self.assertFalse(diagnostics)
        self.assertTrue(any(e['kind']=='Conditional' for e in elements))
        self.assertTrue(any(b['kind']=='ConditionalTest' for b in bindings))

    def test_shadowed_accumulators_do_not_become_loop_exports(self):
        result,_,definition=self.evaluate(proof('''let List<Integer> values=[9];
            for each index in range(2) { let List<Integer> values=[]; append index to values; }'''))
        self.assertEqual(result['values'],[9])
        graph=control_graph(definition,self.catalog)
        self.assertEqual(next(n['outputs'] for n in graph['nodes'] if n['kind']=='Loop'),[])

    def test_boolean_ports_work_in_the_recipe_compiler_as_well_as_the_interpreter(self):
        from mt_descriptor_compile import compile_descriptor
        source='''MT BooleanPorts { geometry {
          frame CoordinateFrame localFrame { translation [0 m,0 m,0 m]; rotation [0,0,0,1]; scale [1,1,1]; }
          module Collections.Logic.And first { left = true; right = false; };
          module Collections.Logic.Not second { value = geometry.first.result; };
        } }'''
        w=compile_descriptor(parse_descriptor(source),self.catalog)
        self.assertFalse(w['warnings'])
        self.assertIs(w['wireframe']['port_results']['realize_first']['result'],False)
        self.assertIs(w['wireframe']['port_results']['realize_second']['result'],True)

    def test_insert_actual_mt_and_nested_control_blocks_roundtrip(self):
        path='User Library/old/CollectionLogicProof/CollectionLogicProof.mt';w=authored_workspace(LIBRARY,path)
        draft=edit_expression(LIBRARY,{'source_path':path,'source':w['source'],'field':'insert','scope':'collections',
            'expression':'module Collections.Logic.Not negated { value = false; };'})
        self.assertTrue(any(n.get('class_name')=='Collections.Logic.Not' for n in draft['body_graph']['nodes']))
        loop=next(n for n in draft['body_graph']['nodes'] if n['kind']=='Loop')
        nested=edit_expression(LIBRARY,{'source_path':path,'source':draft['source'],'field':'insert',
            'owner':loop['id'],'branch':'body','expression':'if false { append true to mask; }'})
        # Inserting source lines correctly moves provenance; geometry itself is unchanged.
        self.assertEqual([c['points'] for c in nested['wireframe']['curves']],[c['points'] for c in w['wireframe']['curves']])
        self.assertEqual([c['length'] for c in nested['wireframe']['curves']],[c['length'] for c in w['wireframe']['curves']])
        self.assertTrue(any(n['kind']=='Conditional' for n in next(n for n in nested['body_graph']['nodes'] if n['id']==loop['id'])['regions']['body']['nodes']))
        with self.assertRaises(ValueError):edit_expression(LIBRARY,{'source_path':path,'source':draft['source'],
            'field':'insert','scope':'geometry','expression':'} MT Bad { collections { let Integer injected = 1; } }'})

if __name__=='__main__':unittest.main()
