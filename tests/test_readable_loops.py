"""Explicit MT iteration is ordered, typed, bounded and source-authored."""
from pathlib import Path
import unittest
from kg2_methods import compile_catalog,parse_mt
from mt_compute import ComputeRuntime,plain,wrap
from mt_composites import method_class
from mt_descriptor import parse_descriptor
from mt_iteration import validate_iterations
from mt_index_extract import extract
from studio_source_editing import authored_workspace

ROOT=Path(__file__).resolve().parents[1];LIBRARY=ROOT/'model_library'
MAP='Standard Library/Collections/Loop.mt'

def proof(body,output='collections.results'):
    return '''MT LoopProof {
      descriptor { usage Template; }
      methodSignature { input List<Integer> items source configuration.items; output List<Integer> results source '''+output+'''; }
      configuration { parameter List<Integer> items default []; }
      collections { '''+body+''' }
    }'''

class ReadableLoopTests(unittest.TestCase):
    def evaluate(self,source,items=()):
        catalog=compile_catalog(LIBRARY)
        definition=parse_mt(LIBRARY/'User Library/LoopProof/LoopProof.mt',LIBRARY,source=source)['methods'][0]
        runtime=ComputeRuntime(catalog)
        return plain(runtime.call(definition,{'items':wrap(list(items),'List<Integer>')},'proof')),runtime

    def test_order_empty_singleton_and_nested_loops(self):
        source=proof('''let List<Integer> results = [];
          for each item in inputs.items {
            let Integer doubled = item * 2;
            append doubled to results;
          }''')
        for items in [[],[3],[3,1,-2]]:
            result,_=self.evaluate(source,items);self.assertEqual(result['results'],[i*2 for i in items])
        nested=proof('''let List<Integer> results = [];
          for each row in inputs.items {
            for each column in range(3) { append row * 10 + column to results; }
          }''')
        self.assertEqual(self.evaluate(nested,[2,1])[0]['results'],[20,21,22,10,11,12])

    def test_lexical_scope_and_input_immutability(self):
        source=proof('''let List<Integer> results = inputs.items;
          for each item in inputs.items { append item to results; }''')
        catalog=compile_catalog(LIBRARY);d=parse_mt(LIBRARY/'User Library/LoopProof/LoopProof.mt',LIBRARY,source=source)['methods'][0]
        items=wrap([2,4],'List<Integer>');result=plain(ComputeRuntime(catalog).call(d,{'items':items},'proof'))
        self.assertEqual(result['results'],[2,4,2,4]);self.assertEqual(plain(items),[2,4])
        for source in [proof('for each item in inputs.items { let Integer hidden = item; }',output='collections.hidden'),
                       proof('let List<Integer> results = []; for each item in inputs.items { append item to inputs.items; }'),
                       proof('let List<Integer> results = []; for each configuration in inputs.items { append 0 to results; }'),
                       proof('let List<Integer> results = []; for each item in inputs.items { append 2 m to results; }')]:
            with self.subTest(source=source),self.assertRaises(ValueError):self.evaluate(source,[])

    def test_list_limit_and_step_budget_are_enforced(self):
        nested='let Integer value = 0;'
        for i in range(17):nested='for each item'+str(i)+' in [] { '+nested+' }'
        with self.assertRaisesRegex(ValueError,'nesting'):
            parse_descriptor(proof('let List<Integer> results = []; '+nested))
        with self.assertRaisesRegex(ValueError,'list limit'):
            self.evaluate(proof('''let List<Integer> results = [];
              for each item in range(2049) { append item to results; append item to results; }'''))
        with self.assertRaisesRegex(ValueError,'step budget'):
            self.evaluate(proof('''let List<Integer> results = [];
              for each a in range(64) { for each b in range(64) { for each c in range(64) { let Integer value = a+b+c; } } }'''))

    def test_same_map_remains_typed_for_independent_items_and_bound_context(self):
        source=(LIBRARY/MAP).read_text(encoding='utf-8')
        self.assertIn('for each item in algorithm.itemsInput.value',source)
        self.assertIn('append result to results;',source);self.assertNotIn('[invoke(',source)
        c=compile_catalog(LIBRARY);r=ComputeRuntime(c)
        result=plain(r.call(method_class(c,'Collections.Loop<Integer,Point>'),{
            'items':wrap([3,1,4],'List<Integer>'),'method':wrap('Geometry.Points.IndexToPoint','Method<Integer,Point>')},'map'))
        self.assertEqual([p['coordinates'][0] for p in result['results']],[3,1,4])
        from studio_body_editing import parse_expression
        bound=r.expression(parse_expression('bind(Collections.Math.FractionAtIndex, 4)'),{})
        value=plain(r.call(method_class(c,'Collections.Loop<Integer,Real>'),{'items':wrap([0,1,4],'List<Integer>'),'method':bound},'bound'))
        self.assertEqual(value['results'],[0,.25,1])

    def test_readable_loop_and_comprehension_are_equivalent(self):
        readable=proof('let List<Integer> results=[]; for each item in inputs.items { append item*2 to results; }')
        compact=proof('let List<Integer> results=[item*2 for item in inputs.items];')
        self.assertEqual(self.evaluate(readable,[3,-2,0])[0],self.evaluate(compact,[3,-2,0])[0])

    def test_loop_source_projection_is_explicit_without_fabricated_nodes(self):
        w=authored_workspace(LIBRARY,MAP)
        self.assertEqual([n['class_name'] for n in w['body_graph']['nodes'] if n['kind']=='Module'],['Collections.Inputs.ListInput<T>','Collections.Outputs.ListOutput<R>'])
        loop=next(s for s in w['body_graph']['nodes'] if s['kind']=='Loop')
        self.assertTrue(loop['editable'])
        self.assertTrue(any(n['kind']=='Append' for n in loop['regions']['body']['nodes']))
        self.assertIn(loop['id'],w['source_map'])
        elements,bindings,diagnostics=extract(w['source'],parse_mt(LIBRARY/MAP,LIBRARY,source=w['source']))
        self.assertFalse(diagnostics);self.assertTrue(any(e['kind']=='Loop' for e in elements))
        self.assertTrue(any(b['kind']=='OrderedAppend' for b in bindings))
        # Source trivia does not change dynamic instance identities.
        source=w['source'];a=parse_descriptor(source)['body'];b=parse_descriptor(source.replace('for each','// explanation\n    for each',1))['body']
        self.assertEqual(next(s['id'] for s in a if s['kind']=='forEach'),next(s['id'] for s in b if s['kind']=='forEach'))

if __name__=='__main__':unittest.main()
