"""Executable MT Map, typed method invocation, and configuration/source lifecycle."""
import copy
import math
from pathlib import Path
import re
import shutil
import tempfile
import unittest

from kg2_methods import compile_catalog,parse_mt
from mt_descriptor import parse_descriptor
from mt_composites import method_class
from mt_compute import ComputeRuntime,wrap,plain
from studio_source_editing import authored_workspace,save_source
from studio_configuration import edit_configuration
from studio_body_editing import edit_module
from studio_library import source_path

ROOT=Path(__file__).resolve().parents[1]
LIBRARY=ROOT/'model_library'
MAP='Standard Library/Collections/Loop.mt'
WRAPPER='Standard Library/Collections/Loops/LoopStationsToProfiles.mt'
ADAPTER='Standard Library/Geometry/05Profiles/StationToProfile.mt'
SECTION='Standard Library/Geometry/05Profiles/CircularSection.mt'
EXAMPLE=source_path(LIBRARY,'User Library/GrasshopperBenchmarks/StationProfileMapExample.mt').relative_to(LIBRARY).as_posix()
B1='User Library/GrasshopperBenchmarks/B1VariableThicknessPipe.mt'
NORMAL='Geometry.Profiles.StationToProfile'
WIDE='GrasshopperBenchmarks.library.StationToProfileWide'
POINT='Geometry.Points.IndexToPoint'
STATIONS=[dict(index=30,position=5,radius=.75,normal=[1,0,0]),dict(index=10,position=0,radius=1,normal=[1,0,0])]


class GenericMapTests(unittest.TestCase):
    def run_map(self,items=STATIONS,types='Station,Profile',method=NORMAL,overrides=None):
        catalog=compile_catalog(LIBRARY,source_overrides=overrides)
        self.assertFalse(catalog['problems'])
        definition=method_class(catalog,'Collections.Loop<'+types+'>')
        actual=definition['type_arguments']
        runtime=ComputeRuntime(catalog)
        result=plain(runtime.call(definition,{'items':wrap(copy.deepcopy(items),'List<'+actual[0]+'>'),
            'method':wrap(method,'Method<'+','.join(actual)+'>')},'proof'))
        return result,runtime,catalog,definition

    def test_actual_map_body_and_explicit_type_substitution(self):
        source=(LIBRARY/MAP).read_text(encoding='utf-8')
        parsed=parse_descriptor(source)
        self.assertEqual(parsed['type_parameters'],['T','R'])
        self.assertFalse(any(s['kind']=='map' for s in parsed['body']))
        self.assertNotIn('operation ',source)
        self.assertIn('for each item in itemsInput.value',source)
        result,runtime,catalog,definition=self.run_map()
        self.assertEqual([p['center'][0] for p in result['results']],[5,0])
        self.assertEqual([p['source_item']['index'] for p in result['results']],[30,10])
        self.assertEqual([(p['name'],p['type']) for p in definition['method_signature']['outputs']],[('results','List<Profile>')])
        self.assertEqual(definition['method_signature']['value_inputs'][1]['type'],'Method<Station,Profile>')
        self.assertEqual(definition['method_signature']['value_inputs'][1]['arguments'],['Station','Profile'])
        self.assertFalse(any(m.get('operation')=='collectionMap' for m in [definition]))
        self.assertEqual(sum(c['source_path']==ADAPTER for c in runtime.trace),2)
        self.assertEqual(sum(c['source_path']==SECTION for c in runtime.trace),2)
        self.assertEqual(result.keys(),{'results'})

    def test_same_map_mt_works_for_integer_to_point_and_renamed_type_variables(self):
        result,_,_,_=self.run_map(items=[3,1,4],types='Integer,Point',method=POINT)
        self.assertEqual([p['coordinates'] for p in result['results']],[[3,0,0],[1,0,0],[4,0,0]])
        example=authored_workspace(LIBRARY,'User Library/GrasshopperBenchmarks/IntegerPointMapExample.mt')
        self.assertEqual([p['coordinates'] for p in example['wireframe']['port_results']['make_output']['points']],[[3,0,0],[1,0,0],[4,0,0]])
        source=(LIBRARY/MAP).read_text(encoding='utf-8')
        source=re.sub(r'\bT\b','Element',source); source=re.sub(r'\bR\b','ReturnType',source)
        self.assertEqual([p['center'][0] for p in self.run_map(overrides={MAP:source})[0]['results']],[5,0])

    def test_empty_ordering_and_static_method_errors(self):
        result,runtime,_,_=self.run_map(items=[])
        self.assertEqual(result,{'results':[]})
        self.assertFalse(any(c['source_path']==ADAPTER for c in runtime.trace))
        self.assertEqual(len(self.run_map(items=STATIONS[:1])[0]['results']),1)
        for method in [POINT,'Missing.Adapter']:
            with self.subTest(method=method),self.assertRaises(ValueError): self.run_map(items=[],method=method)
        c=compile_catalog(LIBRARY)
        for name in ['Collections.Loop','Collections.Loop<Station>','Collections.Loop<Station,Profile,Point>','Collections.Loop<Unknown,Profile>']:
            with self.subTest(name=name),self.assertRaises(ValueError): method_class(c,name)
        nested=method_class(c,'Collections.Loop<List<Integer>,Point>')
        self.assertEqual(nested['method_signature']['value_inputs'][0]['type'],'List<List<Integer>>')
        with self.assertRaises(ValueError):self.run_map(types='List<Integer>,Point',items=[],method=POINT)
        with self.assertRaisesRegex(ValueError,'required binding'):
            ComputeRuntime(c).call(method_class(c,'Collections.Loop<Station,Profile>'),{},'missing')

    def test_map_algorithm_change_is_in_mt_for_both_independent_types(self):
        source=(LIBRARY/MAP).read_text(encoding='utf-8').replace(
            'for each item in itemsInput.value','for each item in [itemsInput.value[1], itemsInput.value[0]]')
        self.assertEqual([p['center'][0] for p in self.run_map(overrides={MAP:source})[0]['results']],[0,5])
        result=self.run_map(items=[3,1],types='Integer,Point',method=POINT,overrides={MAP:source})[0]
        self.assertEqual([p['coordinates'][0] for p in result['results']],[1,3])

    def test_geometry_is_owned_by_adapter_and_cannot_be_declared_in_collections(self):
        descriptor=parse_descriptor((LIBRARY/ADAPTER).read_text(encoding='utf-8'))
        self.assertTrue(all(s.get('scope')=='algorithm' for s in descriptor['body']))
        workspace=authored_workspace(LIBRARY,ADAPTER)
        self.assertEqual(workspace['body_graph']['sections'],['algorithm'])
        self.assertEqual(next(n for n in workspace['body_graph']['nodes'] if n['kind']=='Module')['class_source_path'],SECTION)
        source='''MT WrongScope { methodSignature { output Point point source collections.p.point; }
          collections { module Geometry.Points.PointXYZ p { x=0 m; y=0 m; z=0 m; }; } }'''
        c=compile_catalog(LIBRARY)
        definition=parse_mt(LIBRARY/'WrongScope.mt',LIBRARY,source=source)['methods'][0]
        with self.assertRaisesRegex(ValueError,'belong in geometry'): ComputeRuntime(c).call(definition,{},'wrong')

    def test_configuration_lists_methods_records_and_argument_override(self):
        point_adapter=authored_workspace(LIBRARY,'Standard Library/Geometry/02Points/IndexToPoint.mt')
        self.assertTrue(next(p for p in point_adapter['configuration_parameters'] if p['name']=='item')['required'])
        w=authored_workspace(LIBRARY,EXAMPLE)
        self.assertFalse(w['warnings'])
        parameters={p['name']:p for p in w['configuration_parameters']}
        self.assertEqual(parameters['stations']['type'],'List<Station>')
        self.assertEqual({p['value'] for p in parameters['method']['options']},{NORMAL,WIDE})
        d=edit_configuration(LIBRARY,{'source_path':EXAMPLE,'source':w['source'],'parameter':'method','expression':WIDE})
        self.assertEqual([p['radius'] for p in d['wireframe']['port_results']['make_output']['profiles']],[2,3,1.5])
        c=d['catalog']; definition=next(m for m in c['methods'] if m['source_path']==EXAMPLE)
        result=plain(ComputeRuntime(c).call(definition,{'stations':wrap(STATIONS,'List<Station>'),'method':wrap(NORMAL,'Method<Station,Profile>')},'override'))
        self.assertEqual([p['radius'] for p in result['profiles']],[.75,1])
        a=authored_workspace(LIBRARY,ADAPTER)
        self.assertTrue(a['configuration_parameters'][0]['required'])
        record='{index: 5, position: 250 cm, radius: 500 mm, normal: [1,0,0]}'
        a=edit_configuration(LIBRARY,{'source_path':ADAPTER,'source':a['source'],'parameter':'item','expression':record})
        self.assertEqual(a['wireframe']['port_results']['make_output']['result']['center'],[2.5,0,0])
        self.assertEqual(len(a['wireframe']['curves']),1)
        self.assertEqual(a['wireframe']['port_results']['make_output']['result']['radius'],.5)

    def test_configuration_source_patch_preserves_comments_and_rejects_invalid_types(self):
        w=authored_workspace(LIBRARY,EXAMPLE)
        source=w['source'].replace('    parameter Method','    // keep selection explanation\n    parameter Method')
        d=edit_configuration(LIBRARY,{'source_path':EXAMPLE,'source':source,'parameter':'method','expression':WIDE})
        self.assertEqual(d['source'],source.replace('default '+NORMAL,'default '+WIDE))
        trailing=source.replace('default '+NORMAL+';','default '+NORMAL+' /* preserve trailing note */;')
        preserved=edit_configuration(LIBRARY,{'source_path':EXAMPLE,'source':trailing,'parameter':'method','expression':WIDE})
        self.assertEqual(preserved['source'],trailing.replace('default '+NORMAL,'default '+WIDE))
        for method in [POINT,'Missing.Adapter','"'+NORMAL+'"']:
            with self.subTest(method=method),self.assertRaises(ValueError):
                edit_configuration(LIBRARY,{'source_path':EXAMPLE,'source':source,'parameter':'method','expression':method})
        for items in ['1','[{index:0,position:90 deg,radius:1 m,normal:[1,0,0]}]',
                      '[{index:0,position:0 m,radius:-1 m,normal:[1,0,0]}]',
                      '[{index:0,position:0 m,radius:1 m,normal:[0,0,0]}]']:
            with self.subTest(items=items),self.assertRaises(ValueError):
                edit_configuration(LIBRARY,{'source_path':EXAMPLE,'source':source,'parameter':'stations','expression':items})
        empty=edit_configuration(LIBRARY,{'source_path':EXAMPLE,'source':source,'parameter':'stations','expression':'[]'})
        self.assertEqual(empty['wireframe']['port_results']['make_output']['profiles'],[])
        required=edit_configuration(LIBRARY,{'source_path':EXAMPLE,'source':source,'parameter':'method','expression':''})
        self.assertIn('method required;',required['source'])
        self.assertIn('unresolved value input',required['evaluation_error'])

    def test_generic_instance_bindings_and_definition_projection_are_source_backed(self):
        w=authored_workspace(LIBRARY,WRAPPER)
        node=next(n for n in w['body_graph']['nodes'] if n['class_source_path']==MAP)
        self.assertEqual(node['class_name'],'Collections.Loop<Station,Profile>')
        self.assertTrue(next(p for p in node['inputs'] if p['name']=='method')['static'])
        d=edit_module(LIBRARY,{'source_path':WRAPPER,'source':w['source'],'scope':'algorithm','symbol':'mapped',
            'bindings':{**node['bindings'],'items':'[]'}})
        self.assertIn('items = [];',d['source'])
        g=authored_workspace(LIBRARY,MAP)
        self.assertTrue(g['definition_only'])
        self.assertEqual([n['class_source_path'] for n in g['body_graph']['nodes'] if n['kind']=='Module'],
            ['Standard Library/Collections/Inputs/ListInput.mt','Standard Library/Collections/Outputs/ListOutput.mt'])
        self.assertTrue(all(p['symbolic'] for p in g['configuration_parameters']))
        self.assertFalse(any(n['kind']=='RepeatedModule' for n in w['body_graph']['nodes']))

    def test_saved_configuration_method_changes_actual_b1_kernel_geometry(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-tmp') as folder:
            library=Path(folder)/'model_library';shutil.copytree(LIBRARY,library)
            before=authored_workspace(library,WRAPPER)
            base=authored_workspace(library,B1)
            draft=edit_configuration(library,{'source_path':WRAPPER,'source':before['source'],'parameter':'method','expression':WIDE})
            self.assertEqual(authored_workspace(library,B1)['wireframe']['meshes'][0]['area'],base['wireframe']['meshes'][0]['area'])
            save_source(library,WRAPPER,draft['source'],before['content_hash'])
            reopened=authored_workspace(library,WRAPPER)
            self.assertEqual(reopened['body_graph'],draft['body_graph'])
            self.assertEqual(reopened['configuration_parameters'],draft['configuration_parameters'])
            b=authored_workspace(library,B1)
            p=b['wireframe']['port_results']['make_output']['sections']
            self.assertEqual([v['radius'] for v in p],[2*v['radius'] for v in base['wireframe']['port_results']['make_output']['sections']])
            mesh=b['wireframe']['meshes'][0]
            self.assertTrue(mesh['valid']);self.assertEqual(mesh['face_count'],6)
            expected=sum(math.pi*(a['radius']+z['radius'])*math.hypot(z['center'][0]-a['center'][0],z['radius']-a['radius']) for a,z in zip(p,p[1:]))
            self.assertAlmostEqual(mesh['area'],expected,places=6)
            from geometry_backend import loft_shape
            from OCP.BRepAlgoAPI import BRepAlgoAPI_Section
            from OCP.gp import gp_Pln,gp_Pnt,gp_Dir
            from OCP.TopExp import TopExp_Explorer
            from OCP.TopAbs import TopAbs_EDGE
            from OCP.TopoDS import TopoDS
            from OCP.BRepAdaptor import BRepAdaptor_Curve
            cut=BRepAlgoAPI_Section(loft_shape(p),gp_Pln(gp_Pnt(5,0,0),gp_Dir(1,0,0)),False)
            cut.Build();edges=TopExp_Explorer(cut.Shape(),TopAbs_EDGE);self.assertTrue(edges.More())
            curve=BRepAdaptor_Curve(TopoDS.Edge_s(edges.Current()));point=curve.Value((curve.FirstParameter()+curve.LastParameter())/2)
            self.assertAlmostEqual(math.hypot(point.Y(),point.Z()),p[3]['radius'],places=6)

    def test_configure_http_draft_save_reopen(self):
        import json,threading
        from http.server import ThreadingHTTPServer
        from urllib.parse import quote
        from urllib.request import Request,urlopen
        from studio_server import StudioHandler
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-tmp') as folder:
            library=Path(folder)/'model_library';shutil.copytree(LIBRARY,library)
            class Handler(StudioHandler):
                library_root=library
                def log_message(self,*args):pass
            server=ThreadingHTTPServer(('127.0.0.1',0),Handler);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            def request(path,payload=None):
                req=Request('http://127.0.0.1:'+str(server.server_port)+path,data=json.dumps(payload).encode() if payload is not None else None,headers={'Content-Type':'application/json'})
                with urlopen(req,timeout=30) as response:return json.load(response)
            try:
                route='/api/library/workspace?path='+quote(EXAMPLE)
                w=request(route)
                d=request('/api/library/configuration',{'source_path':EXAMPLE,'source':w['source'],'parameter':'method','expression':WIDE})
                self.assertEqual(d['wireframe']['port_results']['make_output']['profiles'][0]['radius'],2)
                preview=request('/api/library/evaluate',{'source_path':EXAMPLE,'source':d['source'],'geometry':d['geometry'],'recipe':d['recipe']})
                self.assertEqual(len(preview['wireframe']['curves']),3)
                self.assertEqual(preview['wireframe']['port_results']['make_output']['profiles'][0]['radius'],2)
                self.assertEqual(request(route)['wireframe']['port_results']['make_output']['profiles'][0]['radius'],1)
                request('/api/library/save',{'source_path':EXAMPLE,'source':d['source'],'content_hash':w['content_hash']})
                again=request(route)
                self.assertEqual(again['wireframe'],d['wireframe'])
                self.assertEqual(again['configuration_parameters'],d['configuration_parameters'])
                adapter=request('/api/library/workspace?path='+quote(ADAPTER))
                a=request('/api/library/configuration',{'source_path':ADAPTER,'source':adapter['source'],'parameter':'item',
                    'expression':'{index:0,position:0 m,radius:2 m,normal:[1,0,0]}'})
                self.assertEqual(a['wireframe']['port_results']['make_output']['result']['radius'],2)
            finally:server.shutdown();server.server_close();thread.join(timeout=2)

if __name__=='__main__':unittest.main()
