"""Collections component nodes must be the MT instances that actually execute."""
import copy
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from kg2_methods import compile_catalog, parse_mt
from mt_descriptor import parse_descriptor
from mt_descriptor_compile import compile_descriptor
from mt_compute import ComputeRuntime, Datum, plain
from mt_port_types import NATIVE_CONTRACTS
from mt_source_document import require_local_frame, migrate_local_frame
from studio_body_editing import edit_expression, edit_module, declarations
from studio_source_editing import authored_workspace, project_source, save_source

ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / 'model_library'
RANGE = 'Standard Library/Collections/Range.mt'
INDICES = 'Standard Library/Collections/IndexSequence.mt'
AFFINE = 'Standard Library/Collections/AffineIntegers.mt'
FORMULA = '[algorithm.startInput.value + algorithm.stepInput.value * i for i in algorithm.indicesInput.value]'
IO_FILES = ['Standard Library/Collections/Inputs/IntegerInput.mt',
            'Standard Library/Collections/Inputs/IntegerListInput.mt',
            'Standard Library/Collections/Outputs/IntegerListOutput.mt']


def copy_library(folder):
    library = Path(folder) / 'model_library'
    for relative in [RANGE, INDICES, AFFINE, *IO_FILES]:
        path = library / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(LIBRARY / relative, path)
    return library


class RangeMTTests(unittest.TestCase):
    def runtime(self, start=10, step=-2, count=3, overrides=None, library=LIBRARY):
        catalog = compile_catalog(library, source_overrides=overrides)
        self.assertFalse(catalog['problems'])
        definition = next(m for m in catalog['methods'] if m['source_path'] == RANGE)
        runtime = ComputeRuntime(catalog)
        value = plain(runtime.call(definition, {k:Datum('Integer',v) for k,v in
            {'start':start,'step':step,'count':count}.items()}, 'sequence'))['values']
        return value, runtime.trace

    def test_range_instantiates_actual_mt_definitions(self):
        source = (LIBRARY / RANGE).read_text(encoding='utf-8')
        self.assertNotIn('geometry {', source)
        self.assertNotIn('operation ', source)
        self.assertNotIn('integerRange', NATIVE_CONTRACTS)
        self.assertEqual(require_local_frame(source), '')
        self.assertEqual(migrate_local_frame(source), source)
        body = parse_descriptor(source)['body']
        self.assertTrue(all(s['kind']=='module' and s['scope']=='algorithm' for s in body))
        self.assertEqual([(s['class'],s['id']) for s in body], [
            ('Collections.Inputs.IntegerInput','startInput'), ('Collections.Inputs.IntegerInput','stepInput'),
            ('Collections.Inputs.IntegerInput','countInput'), ('Collections.IndexSequence','indices'),
            ('Collections.AffineIntegers','series'), ('Collections.Outputs.IntegerListOutput','valuesOutput')])
        values, trace = self.runtime()
        self.assertEqual(values, [10,8,6])
        calls = {r['instance_path']:r for r in trace}
        self.assertEqual(calls['sequence.indices']['outputs']['values'], [0,1,2])
        self.assertEqual(calls['sequence.series']['outputs']['values'], values)
        self.assertEqual(calls['sequence.valuesOutput']['outputs']['value'], values)
        for instance in body:
            call = calls['sequence.' + instance['id']]
            self.assertEqual(call['declared_at']['source_path'], RANGE)

    def test_empty_repeated_negative_step_and_invalid_counts(self):
        self.assertEqual(self.runtime(count=0)[0], [])
        self.assertEqual(self.runtime(step=0)[0], [10,10,10])
        self.assertEqual(self.runtime(start=-3,step=2)[0], [-3,-1,1])
        with self.assertRaisesRegex(ValueError, 'domain limit'): self.runtime(count=-1)
        with self.assertRaisesRegex(ValueError, 'domain limit'): self.runtime(count=4097)

    def test_mt_only_leaf_algorithm_change_changes_parent_results(self):
        source = (LIBRARY / AFFINE).read_text(encoding='utf-8').replace('stepInput.value * i for','stepInput.value * i * i for')
        self.assertEqual(self.runtime(overrides={AFFINE:source})[0], [10,8,2])

    def test_graph_nodes_match_actual_instantiations_and_evaluation(self):
        workspace = authored_workspace(LIBRARY, RANGE)
        graph = workspace['body_graph']
        self.assertEqual(graph['basis'], 'MT source control flow')
        self.assertEqual(graph['sections'], ['algorithm'])
        modules = [n for n in graph['nodes'] if n['kind']=='Module']
        self.assertTrue(all(n['kind']=='Module' and n.get('class_source_path') for n in modules))
        self.assertEqual(len(modules), 6)
        series = next(n for n in modules if n['instance_symbol']=='series')
        self.assertEqual(series['bindings']['indices'], 'algorithm.indices.values')
        self.assertEqual(series['evaluated_outputs']['values'], list(range(7)))
        self.assertEqual(graph['contract']['evaluated_outputs']['values'], list(range(7)))
        self.assertEqual(sum(e['source'] in {n['id'] for n in modules} and e['target'] in {n['id'] for n in modules} for e in graph['edges']), 5)
        for edge in graph['edges']:
            source = next(n for n in graph['nodes'] if n['id'] == edge['source'])
            target = next(n for n in graph['nodes'] if n['id'] == edge['target'])
            self.assertEqual(next(p['type'] for p in source['outputs'] if p['name']==edge['source_port']),
                             next(p['type'] for p in target['inputs'] if p['name']==edge['target_port']))
        leaf = authored_workspace(LIBRARY, INDICES)['body_graph']
        self.assertEqual([(n['instance_symbol'],n['class_source_path']) for n in leaf['nodes'] if n['kind']=='Module'],
                         [('countInput',IO_FILES[0]),('valuesOutput',IO_FILES[2])])
        self.assertEqual([s['kind'] for s in leaf['nodes'] if s['kind'] in {'Constraint','Expression'}], ['Constraint','Expression'])
        self.assertTrue(all(s['id'].startswith(('body:algorithm.','body:algorithm.')) for s in leaf['nodes'] if s.get('line') and not s.get('boundary_kind')))

    def test_every_canvas_node_is_an_actual_declared_mt_including_io(self):
        for relative in [RANGE, INDICES, AFFINE, *IO_FILES]:
            with self.subTest(relative=relative):
                workspace = authored_workspace(LIBRARY,relative)
                declared = [s for s in parse_descriptor(workspace['source'])['body'] if s['kind']=='module']
                graph = workspace['body_graph']
                self.assertEqual([(n['instance_symbol'],n['class_name']) for n in graph['nodes'] if n['kind']=='Module'],
                                 [(s['id'],s['class']) for s in declared])
                self.assertTrue(all(n['kind'] in {'Module','Expression','Constraint','LanguageInputs','LanguageOutputs'} for n in graph['nodes']))
                for node in graph['nodes']:
                    if node['kind']!='Module':
                        self.assertFalse(node.get('class_source_path'))
                        continue
                    self.assertTrue((LIBRARY/node['class_source_path']).is_file())
                    definition = next(m for m in workspace['catalog']['methods'] if m['id']==node['method_id'])
                    self.assertEqual(node['class_name'],definition['qualified_class'])
                self.assertEqual(graph['contract']['outputs'][0]['name'],workspace['entry']['method_signature']['outputs'][0]['name'])

    def test_io_library_mt_is_executed_and_changes_propagate(self):
        catalog = compile_catalog(LIBRARY)
        for relative, kind, value in [(IO_FILES[0],'Integer',5), (IO_FILES[1],'List<Integer>',[2,1]),
                                      (IO_FILES[2],'List<Integer>',[2,1])]:
            from mt_compute import wrap
            definition = next(m for m in catalog['methods'] if m['source_path']==relative)
            self.assertNotIn('operation ',(LIBRARY/relative).read_text(encoding='utf-8'))
            result = ComputeRuntime(catalog).call(definition,{'value':wrap(value,kind)},'io')
            self.assertEqual(plain(result)['value'],value)
        # One MT-only output-body change is observed by every actual invocation.
        source = (LIBRARY/IO_FILES[2]).read_text(encoding='utf-8').replace('bound = inputs.value;','bound = [i + 1 for i in inputs.value];')
        values, trace = self.runtime(step=3,count=2,overrides={IO_FILES[2]:source})
        # IndexSequence, AffineIntegers and Range each instantiate this output MT.
        self.assertEqual(values,[15,18])
        output_calls = [r for r in trace if r['source_path']==IO_FILES[2]]
        self.assertEqual(len(output_calls),3)
        self.assertTrue(all(r['outputs']['value']==[i+1 for i in r['inputs']['value']] for r in output_calls))

    def test_expression_patch_preserves_source_and_rejects_invalid_algorithm(self):
        source = (LIBRARY / INDICES).read_text(encoding='utf-8').replace('    let List','    // preserve this comment\n    let List')
        span = next(d for d in declarations(source) if d['symbol']=='values')
        replacement = '[i * i for i in range(algorithm.countInput.value)]'
        edited = edit_expression(LIBRARY, {'source_path':INDICES,'source':source,'node_id':span['id'],'expression':replacement})
        self.assertEqual(edited['source'], source[:span['start']] + replacement + source[span['end']:])
        self.assertEqual(edited['wireframe']['port_results']['make_output']['values'], [0,1,4,9,16,25,36])
        for invalid in ['missing', '[90 deg for i in range(inputs.count)]', '0; operation wrong;']:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                edit_expression(LIBRARY, {'source_path':INDICES,'source':source,'node_id':span['id'],'expression':invalid})

    def test_node_binding_edits_patch_mt_and_reject_bad_ports_and_cycles(self):
        source = (LIBRARY / RANGE).read_text(encoding='utf-8').replace('    series.start =','    // preserve binding context\n    series.start =')
        payload = {'source_path':RANGE,'source':source,'scope':'algorithm','symbol':'series',
                   'bindings':{'indices':'algorithm.indices.values','start':'10','step':'-2'}}
        draft = edit_module(LIBRARY,payload)
        self.assertEqual(draft['source'], source.replace('start = algorithm.startInput.value;','start = 10;').replace('step = algorithm.stepInput.value;','step = -2;'))
        self.assertEqual(draft['wireframe']['port_results']['make_output']['values'], [10,8,6,4,2,0,-2])
        for port, expression in [('indices','inputs.count'),('indices','algorithm.series.values'),('start','90 deg')]:
            with self.subTest(port=port,expression=expression), self.assertRaises(ValueError):
                edit_module(LIBRARY,{**payload,'bindings':{**payload['bindings'],port:expression}})
        with self.assertRaisesRegex(ValueError,'Bindings must match'):
            edit_module(LIBRARY,{**payload,'bindings':{'missing':'0'}})

    def test_parameter_binding_and_leaf_edits_save_reload_from_mt_only(self):
        with tempfile.TemporaryDirectory(dir=ROOT / '.test-tmp') as folder:
            library = copy_library(folder)
            workspace = authored_workspace(library,RANGE)
            geometry = copy.deepcopy(workspace['geometry'])
            values = {'start':10,'step':-2,'count':3}
            for p in geometry['parameters']: p['default_value'] = values[p['source_symbol']]
            draft = project_source(library,{'source_path':RANGE,'source':workspace['source'],'geometry':geometry,'recipe':workspace['recipe']})
            self.assertEqual(draft['wireframe']['port_results']['make_output']['values'], [10,8,6])
            self.assertNotIn('default 10', (library/RANGE).read_text(encoding='utf-8'))
            draft = edit_module(library,{'source_path':RANGE,'source':draft['source'],'scope':'algorithm','symbol':'series',
                'bindings':{'indices':'algorithm.indices.values','start':'inputs.start + 1','step':'inputs.step'}})
            save_source(library,RANGE,draft['source'],workspace['content_hash'])
            again = authored_workspace(library,RANGE)
            self.assertEqual(again['wireframe'],draft['wireframe'])
            self.assertEqual(again['body_graph'],draft['body_graph'])
            leaf = authored_workspace(library,AFFINE)
            leaf_draft = edit_expression(library,{'source_path':AFFINE,'source':leaf['source'],'node_id':'body:algorithm.values',
                'expression':FORMULA.replace('stepInput.value * i','stepInput.value * i * i')})
            save_source(library,AFFINE,leaf_draft['source'],leaf['content_hash'])
            self.assertEqual(authored_workspace(library,RANGE)['wireframe']['port_results']['make_output']['values'], [11,9,3])

    def test_distinct_collection_and_geometry_namespaces(self):
        source = '''MT ScopeProof { descriptor { usage Template; }
          methodSignature { value Integer count; output List<Integer> values source geometry.indices.values; }
          collections { module Collections.IndexSequence indices { count = inputs.count; }; }
          geometry {
            frame CoordinateFrame localFrame { translation [0 m,0 m,0 m]; rotation [0,0,0,1]; scale [1,1,1]; }
            module Collections.AffineIntegers indices { indices = collections.indices.values; start = 10; step = -2; };
          }
        }'''
        record = parse_mt(LIBRARY/'ScopeProof.mt',LIBRARY,source=source)
        catalog = compile_catalog(LIBRARY)
        definition = record['methods'][0]
        result = ComputeRuntime(catalog).call(definition,{'count':Datum('Integer',3)},'proof')
        self.assertEqual(plain(result)['values'],[10,8,6])
        with self.assertRaisesRegex(ValueError,'Duplicate geometry body symbol'):
            parse_descriptor(source.replace('module Collections.IndexSequence indices { count = inputs.count; };',
                'module Collections.IndexSequence indices { count = inputs.count; }; module Collections.IndexSequence indices { count = 2; };'))

    def test_b1_geometry_uses_actual_mt_sequence(self):
        workspace = authored_workspace(LIBRARY,'User Library/GrasshopperBenchmarks/B1VariableThicknessPipe.mt')
        self.assertFalse(workspace['warnings'])
        mesh = workspace['wireframe']['meshes'][0]
        self.assertTrue(mesh['valid'])
        self.assertEqual(mesh['face_count'],6)
        self.assertAlmostEqual(mesh['area'],63.33773628762535,places=6)

    def test_leaf_mt_algorithm_change_moves_native_b1_geometry(self):
        source = (LIBRARY/AFFINE).read_text(encoding='utf-8').replace('stepInput.value * i for','stepInput.value * i * i for')
        catalog = compile_catalog(LIBRARY,source_overrides={AFFINE:source})
        with patch('studio_library_workspace.compile_catalog', return_value=catalog):
            model = authored_workspace(LIBRARY,'User Library/GrasshopperBenchmarks/B1VariableThicknessPipe.mt')
        self.assertFalse(model['warnings'])
        profiles = model['wireframe']['port_results']['make_output']['sections']
        self.assertAlmostEqual(profiles[-1]['center'][0],60)
        mesh = model['wireframe']['meshes'][0]
        self.assertTrue(mesh['valid'])
        self.assertAlmostEqual(mesh['bounds'][3],60,places=5)
        self.assertEqual(mesh['face_count'],6)

    def test_http_module_draft_save_and_reopen(self):
        import json
        import threading
        from http.server import ThreadingHTTPServer
        from urllib.parse import quote
        from urllib.request import Request,urlopen
        from studio_server import StudioHandler
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-tmp') as folder:
            library = copy_library(folder)
            class Handler(StudioHandler):
                library_root = library
                def log_message(self,*args): pass
            server = ThreadingHTTPServer(('127.0.0.1',0),Handler)
            thread = threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            def request(route,payload=None):
                req = Request('http://127.0.0.1:'+str(server.server_port)+route,
                    data=json.dumps(payload).encode() if payload is not None else None,headers={'Content-Type':'application/json'})
                with urlopen(req,timeout=20) as response: return json.load(response)
            try:
                route = '/api/library/workspace?path='+quote(RANGE)
                workspace = request(route)
                draft = request('/api/library/module',{'source_path':RANGE,'source':workspace['source'],'scope':'algorithm','symbol':'series',
                    'bindings':{'indices':'algorithm.indices.values','start':'10','step':'-2'}})
                self.assertEqual(draft['wireframe']['port_results']['make_output']['values'][:3],[10,8,6])
                self.assertEqual(request(route)['wireframe']['port_results']['make_output']['values'][:3],[0,1,2])
                request('/api/library/save',{'source_path':RANGE,'source':draft['source'],'content_hash':workspace['content_hash']})
                self.assertEqual(request(route)['wireframe'],draft['wireframe'])
                leaf = request('/api/library/workspace?path='+quote(INDICES))
                changed = request('/api/library/expression',{'source_path':INDICES,'source':leaf['source'],
                    'node_id':'body:algorithm.values','expression':'[i * i for i in range(inputs.count)]'})
                self.assertEqual(changed['wireframe']['port_results']['make_output']['values'][-1],36)
            finally:
                server.shutdown(); server.server_close(); thread.join(timeout=2)


if __name__ == '__main__': unittest.main()
