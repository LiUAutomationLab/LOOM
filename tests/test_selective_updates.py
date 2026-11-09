"""Call reuse must match full MT evaluation, including geometry and provenance."""
import copy,json,unittest
from unittest.mock import patch
from pathlib import Path
from kg2_methods import compile_catalog,parse_mt
from mt_call_cache import clear,reuse_calls
from mt_composites import method_class
from mt_compute import ComputeRuntime,plain,wrap
from studio_source_editing import authored_workspace
from studio_configuration import edit_configuration

ROOT=Path(__file__).resolve().parents[1];LIBRARY=ROOT/'model_library'
PATHS={n:f'User Library/{folder}/{folder}.mt' for n,folder in [(3,'B3SlopedRoof'),(4,'B4DiagonalPanels'),(5,'B5WovenCurves')]}


class SelectiveUpdatesTests(unittest.TestCase):
    def setUp(self):clear()

    def test_cache_is_bounded_and_evicts_old_entries(self):
        from mt_call_cache import CallReuse,cache_info
        cache=CallReuse({'methods':[],'source_root':'proof'})
        with patch('mt_call_cache.MAX_BYTES',10000),patch('mt_call_cache.MAX_ENTRY',10000):
            for i in range(8):cache.put(bytes([i]),{'value':str(i)*3000})
            self.assertLessEqual(cache_info()['bytes'],10000)
            self.assertIsNone(cache.get(bytes([0])))
            self.assertEqual(cache.get(bytes([7]))['value'],'7'*3000)

    def compare(self,workspace,path):
        full=authored_workspace(LIBRARY,path,workspace['source'])
        wire=copy.deepcopy(workspace['wireframe'])
        self.assertEqual(wire,full['wireframe'])

    def test_radius_only_reexecutes_spheres_and_retains_all_beam_values_and_provenance(self):
        path=PATHS[3]
        with reuse_calls():
            before=authored_workspace(LIBRARY,path)
            changed=edit_configuration(LIBRARY,{'source_path':path,'source':before['source'],'parameter':'jointRadius','expression':'.045 m'})
            again=authored_workspace(LIBRARY,path,changed['source'])
        stats=changed['evaluation_stats'][0]
        self.assertEqual(stats['executed_operations'].get('polyline',0),0)
        self.assertEqual(stats['executed_operations']['sphere'],85)
        self.assertGreater(stats['reused_calls'],0)
        self.assertFalse(set(again['evaluation_stats'][0]['executed_operations'])-{'mtCompute'})
        self.assertEqual(changed['wireframe']['curves'],before['wireframe']['curves'])
        self.compare(changed,path);self.compare(again,path)

    def test_b3_b4_b5_geometry_and_trace_match_full_evaluation_across_parameter_variants(self):
        cases=[(3,{'trussCount':'3','runCount':'5','spacing':'2.4 m','heightStep':'.4 m'}),
               (4,{'rows':'3','columns':'4','offset':'.4 m'}),
               (5,{'rows':'4','columns':'5','phase':'1','riseX':'1 m','twist':'.7 m'})]
        for number,parameters in cases:
            path=PATHS[number]
            with reuse_calls():
                workspace=authored_workspace(LIBRARY,path)
                for name,expression in parameters.items():
                    workspace=edit_configuration(LIBRARY,{'source_path':path,'source':workspace['source'],'parameter':name,'expression':expression})
            self.compare(workspace,path)

    def test_selected_method_source_changes_invalidate_cached_map_results(self):
        catalog=compile_catalog(LIBRARY)
        def adapter(factor):
            source=f'''MT Double {{ methodSignature {{ input Integer item; output Integer result source algorithm.value; }}
              algorithm {{ let Integer value=inputs.item * {factor}; }} }}'''
            result=parse_mt(LIBRARY/'User Library/CacheProof/Double.mt',LIBRARY,source=source)['methods'][0]
            result['qualified_class']='CacheProof.Double';return result
        catalog['methods'].append(adapter(2))
        outer='''MT Outer { methodSignature { input Integer item; output Integer result source algorithm.child.result; }
          algorithm { module CacheProof.Double child; child.item=inputs.item; } }'''
        definition=parse_mt(LIBRARY/'User Library/CacheProof/Outer.mt',LIBRARY,source=outer)['methods'][0]
        definition['qualified_class']='CacheProof.Outer';catalog['methods'].append(definition)
        def call(c):
            method=method_class(c,'Collections.Loop<Integer,Integer>');runtime=ComputeRuntime(c)
            return plain(runtime.call(method,{'items':wrap([1,2],'List<Integer>'),
                'method':wrap('CacheProof.Outer','Method<Integer,Integer>')},'proof'))
        with reuse_calls():
            self.assertEqual(call(catalog)['results'],[2,4])
            changed=copy.deepcopy(catalog)
            changed['methods']=[m for m in changed['methods'] if m.get('qualified_class')!='CacheProof.Double']+[adapter(3)]
            self.assertEqual(call(changed)['results'],[3,6])

    def test_callee_provenance_never_mutates_caller_inputs(self):
        catalog=compile_catalog(LIBRARY);definition=method_class(catalog,'Geometry.Curves.Polyline')
        points=wrap([{'coordinates':[0,0,0],'mt_call_chain':[]},{'coordinates':[1,0,0],'mt_call_chain':[]}],'List<Point>')
        before=copy.deepcopy(points)
        with reuse_calls():ComputeRuntime(catalog).call(definition,{'points':points},'proof')
        self.assertEqual(points,before)
