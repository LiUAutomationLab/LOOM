"""MT-authored ordered instantiation: fixed public ports, source edits and native geometry."""
import copy
import math
from pathlib import Path
import shutil
import tempfile
import unittest

from kg2_methods import compile_catalog, parse_mt
from mt_compute import ComputeRuntime, wrap, plain
from mt_descriptor import parse_descriptor
from mt_body_graph import body_graph
from mt_index_extract import extract
from studio_source_editing import authored_workspace, save_source
from studio_body_editing import edit_module

ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT/'model_library'
MAPPER = 'Standard Library/Collections/Loops/LoopStationsToProfiles.mt'
SECTIONS = 'Standard Library/Geometry/05Profiles/CircularSections.mt'
SECTION = 'Standard Library/Geometry/05Profiles/CircularSection.mt'
ADAPTER = 'Standard Library/Geometry/05Profiles/StationToProfile.mt'
MAP = 'Standard Library/Collections/Loop.mt'
EXAMPLE = 'User Library/GrasshopperBenchmarks/StationProfileMapExample.mt'
B1 = 'User Library/GrasshopperBenchmarks/B1VariableThicknessPipe.mt'
STATIONS = [dict(index=30,position=5,radius=.75,normal=[1,0,0]),
            dict(index=10,position=0,radius=1,normal=[1,0,0]),
            dict(index=20,position=2,radius=1.5,normal=[1,0,0])]


class AuthoredMapTests(unittest.TestCase):
    def run_map(self, items=STATIONS, source=None, overrides=None):
        overrides = {**(overrides or {}), **({MAPPER:source} if source else {})}
        catalog = compile_catalog(LIBRARY,source_overrides=overrides)
        self.assertFalse(catalog['problems'])
        definition = next(m for m in catalog['methods'] if m['source_path']==MAPPER)
        before = copy.deepcopy(definition['method_signature'])
        count = len(catalog['methods'])
        runtime = ComputeRuntime(catalog)
        results = plain(runtime.call(definition,{'items':wrap(copy.deepcopy(items),'List<Station>')},'proof'))
        self.assertEqual(before,definition['method_signature'])
        self.assertEqual(len(catalog['methods']),count)  # No specialization invents methods or result ports.
        return results, runtime.trace, catalog

    def payload(self, workspace, **changes):
        row = next(n for n in workspace['body_graph']['nodes'] if n['class_source_path']==SECTION)
        return dict(source_path=ADAPTER,source=workspace['source'],scope='algorithm',symbol='section',
                    bindings={**row['bindings'],**changes})

    def test_iteration_and_fixed_result_are_authored_in_mt(self):
        source = (LIBRARY/MAPPER).read_text(encoding='utf-8')
        self.assertNotIn('operation ',source)
        self.assertNotIn('Collections.Loop ',source)
        body = parse_descriptor(source)['body']
        self.assertFalse(any(s['kind']=='map' for s in body))
        self.assertTrue(any(s.get('class')=='Collections.Loop<Station,Profile>' for s in body))
        self.assertIn('for each item in algorithm.itemsInput.value',(LIBRARY/MAP).read_text(encoding='utf-8'))
        result, trace, catalog = self.run_map()
        method = next(m for m in catalog['methods'] if m['source_path']==MAPPER)
        self.assertEqual([(p['name'],p['type']) for p in method['method_signature']['outputs']], [('results','List<Profile>')])
        self.assertEqual(set(result),{'results'})
        self.assertEqual([p['center'][0] for p in result['results']],[5,0,2])
        self.assertEqual([p['source_item']['index'] for p in result['results']],[30,10,20])
        calls = [r for r in trace if r['source_path']==SECTION]
        self.assertEqual([r['instance_path'] for r in calls],[f'proof.mapped.each_item[{i}].algorithm.result.invoke.section' for i in range(3)])
        self.assertTrue(all(r['declared_at']['source_path']==ADAPTER for r in calls))
        for operation in ['pointXYZ','planeThroughPointNormal','circleProfile']:
            self.assertEqual(sum(r['operation']==operation for r in trace),3)

    def test_empty_and_singleton_mapping_preserve_shape(self):
        result, trace, _ = self.run_map(items=[])
        self.assertEqual(result,{'results':[]})
        self.assertFalse(any(r['source_path']==SECTION for r in trace))
        result, _, _ = self.run_map(items=STATIONS[:1])
        self.assertEqual(len(result['results']),1)
        self.assertEqual(result['results'][0]['radius'],.75)
        with self.assertRaisesRegex(ValueError,'ordered list'):
            self.run_map(items=1)

    def test_additional_child_output_does_not_leak_into_map_contract(self):
        source = (LIBRARY/SECTION).read_text(encoding='utf-8').replace(
            '    output Profile profile source algorithm.circle.profile;',
            '    output Profile profile source algorithm.circle.profile;\n    output Point debug source algorithm.center.point;')
        result, _, catalog = self.run_map(overrides={SECTION:source})
        self.assertEqual(set(result),{'results'})
        adapter = next(m for m in catalog['methods'] if m['source_path']==ADAPTER)
        child = next(n for n in body_graph(adapter,catalog)['nodes'] if n['kind']=='Module')
        self.assertEqual([(p['name'],p['type']) for p in child['outputs']],[('profile','Profile'),('debug','Point')])
        definition = next(m for m in catalog['methods'] if m['source_path']==MAPPER)
        self.assertEqual([p['name'] for p in definition['method_signature']['outputs']],['results'])

    def test_canvas_uses_real_library_definitions_and_honest_iteration_ports(self):
        workspace=authored_workspace(LIBRARY,MAPPER)
        graph={**workspace['body_graph'],'nodes':[n for n in workspace['body_graph']['nodes'] if n['kind']=='Module']}
        self.assertEqual([(n['kind'],n['class_name']) for n in graph['nodes']], [
            ('Module','Collections.Inputs.StationListInput'),('Module','Collections.Loop<Station,Profile>'),
            ('Module','Collections.Outputs.ProfileListOutput')])
        self.assertEqual(graph['nodes'][1]['class_source_path'],MAP)
        self.assertEqual([(p['name'],p['type']) for p in graph['nodes'][1]['outputs']],[('results','List<Profile>')])
        self.assertTrue(next(p for p in graph['nodes'][1]['inputs'] if p['name']=='method')['static'])
        for node in graph['nodes']: self.assertTrue((LIBRARY/node['class_source_path']).is_file())
        adapter=authored_workspace(LIBRARY,ADAPTER)
        self.assertEqual(adapter['body_graph']['sections'],['algorithm'])
        self.assertEqual(next(n for n in adapter['body_graph']['nodes'] if n['kind']=='Module')['class_source_path'],SECTION)
        wrapper=authored_workspace(LIBRARY,SECTIONS)
        self.assertFalse(wrapper['collection_calls'])
        self.assertEqual([n for n in wrapper['body_graph']['nodes'] if n['kind']=='Module'][1]['class_source_path'],MAPPER)

    def test_source_span_edit_of_unbound_repetition_is_validated_and_exact(self):
        workspace=authored_workspace(LIBRARY,ADAPTER)
        workspace['source']=workspace['source'].replace('    section.radius =','    // preserve explanation\n    section.radius =')
        draft=edit_module(LIBRARY,self.payload(workspace,radius='inputs.item.radius * 2'))
        self.assertEqual(draft['source'],workspace['source'].replace('radius = inputs.item.radius;','radius = inputs.item.radius * 2;'))
        self.assertEqual(self.run_map(overrides={ADAPTER:draft['source']})[0]['results'][0]['radius'],1.5)
        for expression,message in [('inputs.item.normal[0]','cannot bind'),('inputs.item.missing','no declared field'),
                                   ('90 deg','cannot bind'),
                                   ('inputs.item.radius; operation wrong;','one MT expression')]:
            with self.subTest(expression=expression),self.assertRaisesRegex(ValueError,message):
                edit_module(LIBRARY,self.payload(workspace,radius=expression))
        incomplete=edit_module(LIBRARY,self.payload(workspace,radius='missing * inputs.item.radius'))
        self.assertTrue(any('Unknown MT symbol missing' in issue for issue in incomplete['incomplete_inputs']))
        with self.assertRaisesRegex(ValueError,'Unknown MT symbol'):
            self.run_map(overrides={ADAPTER:incomplete['source']})

    def test_bad_per_item_binding_is_rejected_even_for_empty_input(self):
        source = (LIBRARY/ADAPTER).read_text(encoding='utf-8').replace('radius = inputs.item.radius;','radius = inputs.item.normal[0];')
        with self.assertRaisesRegex(ValueError,'cannot bind'):
            self.run_map(items=[],overrides={ADAPTER:source})
        source = (LIBRARY/ADAPTER).read_text(encoding='utf-8').replace('Geometry.Profiles.CircularSection','Missing.Circle')
        with self.assertRaisesRegex(ValueError,'Unavailable|Unsupported'):
            self.run_map(items=[],overrides={ADAPTER:source})

    def test_same_collections_iteration_language_runs_unrelated_point_mt(self):
        from mt_composites import method_class
        catalog=compile_catalog(LIBRARY)
        definition=method_class(catalog,'Collections.Loop<Integer,Point>')
        result=plain(ComputeRuntime(catalog).call(definition,{'items':wrap([0,1,2],'List<Integer>'),
            'method':wrap('Geometry.Points.IndexToPoint','Method<Integer,Point>')},'unrelated'))
        self.assertEqual([p['coordinates'] for p in result['results']],[[0,0,0],[1,0,0],[2,0,0]])

    def test_example_is_executable_and_has_actual_child_calls(self):
        workspace = authored_workspace(LIBRARY,EXAMPLE)
        self.assertFalse(workspace['warnings'])
        self.assertEqual(len(workspace['wireframe']['curves']),3)
        profiles = workspace['wireframe']['port_results']['make_output']['profiles']
        self.assertEqual([p['center'][0] for p in profiles],[0,2,5])
        mapped = next(n for n in workspace['body_graph']['nodes'] if n['class_source_path']==MAPPER)
        self.assertEqual(sum(c['source_path']==MAPPER for c in mapped['runtime_calls']),1)
        self.assertEqual(sum(c['source_path']==SECTION for c in workspace['wireframe']['program_trace']),3)

    def test_saved_repetition_edit_drives_native_b1_geometry_and_roundtrips(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-tmp') as folder:
            library = Path(folder)/'model_library'
            shutil.copytree(LIBRARY,library)
            baseline = authored_workspace(library,B1)
            before = authored_workspace(library,ADAPTER)
            draft = edit_module(library,self.payload(before,radius='inputs.item.radius * 2'))
            self.assertEqual(authored_workspace(library,B1)['wireframe']['meshes'][0]['area'],baseline['wireframe']['meshes'][0]['area'])
            save_source(library,ADAPTER,draft['source'],before['content_hash'])
            again = authored_workspace(library,ADAPTER)
            self.assertEqual(again['source'],draft['source'])
            self.assertEqual(again['body_graph'],draft['body_graph'])
            model = authored_workspace(library,B1)
            self.assertFalse(model['warnings'])
            profiles = model['wireframe']['port_results']['make_output']['sections']
            old = baseline['wireframe']['port_results']['make_output']['sections']
            self.assertEqual([p['radius'] for p in profiles],[2*p['radius'] for p in old])
            mesh = model['wireframe']['meshes'][0]
            self.assertTrue(mesh['valid'])
            self.assertEqual(mesh['face_count'],6)
            expected = sum(math.pi*(a['radius']+b['radius'])*math.hypot(b['center'][0]-a['center'][0],b['radius']-a['radius']) for a,b in zip(profiles,profiles[1:]))
            self.assertAlmostEqual(mesh['area'],expected,places=6)
            self.assertNotAlmostEqual(mesh['area'],baseline['wireframe']['meshes'][0]['area'],places=2)
            # Independent native section checks the radius really entered the kernel.
            from geometry_backend import loft_shape
            from OCP.BRepAlgoAPI import BRepAlgoAPI_Section
            from OCP.gp import gp_Pln,gp_Pnt,gp_Dir
            from OCP.TopExp import TopExp_Explorer
            from OCP.TopAbs import TopAbs_EDGE
            from OCP.TopoDS import TopoDS
            from OCP.BRepAdaptor import BRepAdaptor_Curve
            section = BRepAlgoAPI_Section(loft_shape(profiles),gp_Pln(gp_Pnt(5,0,0),gp_Dir(1,0,0)),False)
            section.Build(); edges = TopExp_Explorer(section.Shape(),TopAbs_EDGE)
            self.assertTrue(edges.More())
            curve = BRepAdaptor_Curve(TopoDS.Edge_s(edges.Current()))
            point = curve.Value((curve.FirstParameter()+curve.LastParameter())/2)
            self.assertAlmostEqual(math.hypot(point.Y(),point.Z()),profiles[3]['radius'],places=6)
            example = authored_workspace(library,EXAMPLE)
            self.assertEqual(example['wireframe']['port_results']['make_output']['profiles'][0]['radius'],2)

    def test_knowledge_retains_collection_scope_and_actual_method(self):
        source=(LIBRARY/MAPPER).read_text(encoding='utf-8')
        elements,bindings,diagnostics=extract(source,parse_mt(LIBRARY/MAPPER,LIBRARY,source=source))
        self.assertFalse(diagnostics)
        mapped=next(e for e in elements if e['symbol_path']=='algorithm.mapped')
        self.assertEqual(mapped['construction_name'],'Collections.Loop<Station,Profile>')
        self.assertTrue(any(e['symbol_path']=='configuration.method' and e['construction_name']=='Geometry.Profiles.StationToProfile' for e in elements))
        self.assertFalse(any(e['kind']=='MappedModule' for e in elements))

    def test_sqlite_indexes_actual_repeated_method_and_lexical_item_fields(self):
        from mt_knowledge import KnowledgeIndex
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-tmp') as folder:
            library=Path(folder)/'model_library';shutil.copytree(LIBRARY,library)
            graph=KnowledgeIndex(library).graph('GrasshopperBenchmarks',MAPPER)
            self.assertEqual(graph['revision']['index_status'],'Complete',graph['revision']['diagnostic_text'])
            mapped=next(n for n in graph['nodes'] if n['symbol_path']=='algorithm.mapped')
            self.assertEqual(mapped['construction_name'],'Collections.Loop<Station,Profile>')
            self.assertEqual(mapped['definition_scope'],'standard')
            method=next(n for n in graph['nodes'] if n['symbol_path']=='configuration.method')
            self.assertEqual(method['mt_type'],'Method<Station,Profile>')
            self.assertEqual(method['definition_scope'],'standard')
            graph=KnowledgeIndex(library).graph('GrasshopperBenchmarks',MAP)
            self.assertEqual(graph['revision']['index_status'],'Complete',graph['revision']['diagnostic_text'])
            self.assertTrue(any(n['symbol_path']=='algorithm.each_item.result' and 'invoke' in (n['expression_text'] or '') for n in graph['nodes']))

    def test_http_unbound_repetition_edit_save_and_reopen(self):
        import json
        import threading
        from http.server import ThreadingHTTPServer
        from urllib.parse import quote
        from urllib.request import Request,urlopen
        from studio_server import StudioHandler
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-tmp') as folder:
            library = Path(folder)/'model_library'; shutil.copytree(LIBRARY,library)
            class Handler(StudioHandler):
                library_root = library
                def log_message(self,*args): pass
            server = ThreadingHTTPServer(('127.0.0.1',0),Handler)
            thread = threading.Thread(target=server.serve_forever,daemon=True); thread.start()
            def request(route,payload=None):
                req = Request('http://127.0.0.1:'+str(server.server_port)+route,
                              data=json.dumps(payload).encode() if payload is not None else None,headers={'Content-Type':'application/json'})
                with urlopen(req,timeout=30) as response: return json.load(response)
            try:
                workspace = request('/api/library/workspace?path='+quote(ADAPTER))
                draft = request('/api/library/module',self.payload(workspace,radius='inputs.item.radius * 2'))
                route = '/api/library/workspace?path='+quote(EXAMPLE)
                self.assertEqual(request(route)['wireframe']['port_results']['make_output']['profiles'][0]['radius'],1)
                request('/api/library/save',{'source_path':ADAPTER,'source':draft['source'],'content_hash':workspace['content_hash']})
                self.assertEqual(request(route)['wireframe']['port_results']['make_output']['profiles'][0]['radius'],2)
                self.assertEqual(request('/api/library/workspace?path='+quote(ADAPTER))['body_graph'],draft['body_graph'])
            finally:
                server.shutdown(); server.server_close(); thread.join(timeout=2)


if __name__ == '__main__': unittest.main()
