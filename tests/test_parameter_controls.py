"""Shared source bindings, MT math/context, and editable collection/3D parameter proofs."""
import copy
import math
from pathlib import Path
import shutil
import tempfile
import unittest

from kg2_methods import compile_catalog
from mt_composites import method_class
from mt_compute import ComputeRuntime,wrap,plain
from studio_configuration import edit_configuration
from studio_parameter_controls import edit_input_control,replace_value_path
from studio_source_editing import authored_workspace,save_source
from studio_library_workspace import evaluate_library_workspace
from studio_library import source_path

ROOT=Path(__file__).resolve().parents[1];LIBRARY=ROOT/'model_library'
RANGE='Standard Library/Collections/Range.mt'
LINEAR='Standard Library/Collections/LinearStations.mt'
EXAMPLE=source_path(LIBRARY,'User Library/GrasshopperBenchmarks/StationProfileMapExample.mt').relative_to(LIBRARY).as_posix()
B1='User Library/GrasshopperBenchmarks/B1VariableThicknessPipe.mt'


class ParameterControlTests(unittest.TestCase):
    def test_math_is_mt_authored_in_collections_and_preserves_geometry(self):
        catalog=compile_catalog(LIBRARY);self.assertFalse(catalog['problems'])
        self.assertEqual(list((LIBRARY/'Standard Library/Math').glob('*.mt')),[])
        for name in ['AddReal','MultiplyReal','SubtractInteger','DivideInteger','ScaleAngle','Sin','ScaleLength','SinusoidalFactor']:
            p=LIBRARY/'Standard Library/Collections/Math'/(name+'.mt');source=p.read_text(encoding='utf-8')
            self.assertNotIn('geometry {',source);self.assertNotIn('operation ',source)
            self.assertIsNotNone(method_class(catalog,'Collections.Math.'+name).get('mt_body'))
        self.assertNotIn('LegacyMap',(LIBRARY/LINEAR).read_text(encoding='utf-8'))
        b=authored_workspace(LIBRARY,B1);self.assertFalse(b['warnings'])
        mesh=b['wireframe']['meshes'][0];self.assertEqual(mesh['face_count'],6);self.assertTrue(mesh['valid'])
        self.assertAlmostEqual(mesh['area'],63.33773628762535,places=7)

    def test_scalar_input_library_contracts_have_actual_controls(self):
        for kind,expression,expected in [('Integer','4',4),('Real','0.25',.25),('Ratio','0.5',.5),('Length','250 cm',2.5),('Angle','90 deg',math.pi/2)]:
            relative='Standard Library/Collections/Inputs/'+kind+'Input.mt'
            w=authored_workspace(LIBRARY,relative)
            definition=method_class(w['catalog'],'Collections.Inputs.'+kind+'Input')
            self.assertTrue(definition['parameter_input'])
            d=edit_configuration(LIBRARY,dict(source_path=relative,source=w['source'],parameter='value',expression=expression))
            self.assertAlmostEqual(d['wireframe']['port_results']['make_output']['value'],expected)

    def test_node_and_configuration_target_the_identical_parameter_source(self):
        w=authored_workspace(LIBRARY,RANGE)
        node=next(n for n in w['body_graph']['nodes'] if n['label']=='countInput')
        control=node['parameter_control'];self.assertEqual(control['target'],{'parameter':'count'})
        self.assertEqual((control['minimum'],control['maximum']),(0,4096))
        a=edit_configuration(LIBRARY,dict(source_path=RANGE,source=w['source'],parameter='count',expression='3'))
        b=edit_input_control(LIBRARY,dict(source_path=RANGE,source=w['source'],node_id=node['id'],expression='3'))
        self.assertEqual(a['source'],b['source']);self.assertEqual(a['body_graph'],b['body_graph'])
        self.assertEqual(b['wireframe']['port_results']['make_output']['values'],[0,1,2])
        self.assertNotEqual((LIBRARY/RANGE).read_text(encoding='utf-8'),b['source'])
        for bad in ['3.5','-1','4097','90 deg']:
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                edit_input_control(LIBRARY,dict(source_path=RANGE,source=w['source'],node_id=node['id'],expression=bad))

    def test_instance_literals_edit_only_that_instance_and_driven_inputs_are_protected(self):
        source=(LIBRARY/RANGE).read_text(encoding='utf-8').replace('value = inputs.count;','value = 3;')
        w=authored_workspace(LIBRARY,RANGE,source);node=next(n for n in w['body_graph']['nodes'] if n['label']=='countInput')
        d=edit_input_control(LIBRARY,dict(source_path=RANGE,source=source,node_id=node['id'],expression='4'))
        self.assertIn('value = 4;',d['source']);self.assertIn('count domain [0, 4096] default 7;',d['source'])
        for expression in ['inputs.count + 1','algorithm.startInput.value']:
            driven=source.replace('value = 3;','value = '+expression+';')
            with self.subTest(expression=expression),self.assertRaisesRegex(ValueError,'driven'):
                edit_input_control(LIBRARY,dict(source_path=RANGE,source=driven,node_id=node['id'],expression='8'))
        self.assertIn('default 0;', (LIBRARY/'Standard Library/Collections/Inputs/IntegerInput.mt').read_text(encoding='utf-8'))

    def test_station_cell_patch_preserves_comments_units_and_drives_preview(self):
        source=(LIBRARY/EXAMPLE).read_text(encoding='utf-8').replace('radius: 1.5 m','radius: /* retain this note */ 150 cm').replace('position: 5 m','position: 5000 mm')
        d=edit_configuration(LIBRARY,dict(source_path=EXAMPLE,source=source,parameter='stations',path=[1,'radius'],expression='2 m'))
        self.assertIn('radius: /* retain this note */ 2 m',d['source']);self.assertIn('position: 5000 mm',d['source'])
        preview=evaluate_library_workspace(LIBRARY,dict(source_path=EXAMPLE,source=d['source'],geometry=d['geometry'],recipe=d['recipe']))
        self.assertEqual([p['radius'] for p in preview['wireframe']['port_results']['make_output']['profiles']],[1,2,.75])
        self.assertEqual(len(preview['wireframe']['curves']),3)
        self.assertEqual(preview['wireframe']['points'][1]['provenance']['parameter_origin'],{'parameter':'stations','row':1})
        for bad in ['-2 m','0 m','90 deg']:
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                edit_configuration(LIBRARY,dict(source_path=EXAMPLE,source=source,parameter='stations',path=[1,'radius'],expression=bad))
        driven=source.replace('  configuration {','  configuration {\n    parameter Length baseRadius default 1 m;').replace('radius: 1 m','radius: configuration.baseRadius')
        configured=authored_workspace(LIBRARY,EXAMPLE,driven)
        self.assertIn('radius',next(p for p in configured['configuration_parameters'] if p['name']=='stations')['driven_fields'][0])
        with self.assertRaisesRegex(ValueError,'driven'):
            edit_configuration(LIBRARY,dict(source_path=EXAMPLE,source=driven,parameter='stations',path=[0,'radius'],expression='2 m'))

    def test_order_add_remove_and_save_reopen(self):
        w=authored_workspace(LIBRARY,EXAMPLE)
        def edit(source,**change):return edit_configuration(LIBRARY,dict(source_path=EXAMPLE,source=source,parameter='stations',**change))
        d=edit(w['source'],path=[2],action='up',expression='')
        self.assertEqual([p['center'][0] for p in d['wireframe']['port_results']['make_output']['profiles']],[0,5,2])
        d=edit(d['source'],path=[0],action='remove',expression='')
        d=edit(d['source'],path=[],action='append',expression='{index:40,position:8 m,radius:1 m,normal:[1,0,0]}')
        self.assertEqual([p['center'][0] for p in d['wireframe']['port_results']['make_output']['profiles']],[5,2,8])
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-tmp') as folder:
            library=Path(folder)/'model_library';shutil.copytree(LIBRARY,library)
            saved=authored_workspace(library,EXAMPLE)
            save_source(library,EXAMPLE,d['source'],saved['content_hash'])
            again=authored_workspace(library,EXAMPLE)
            self.assertEqual(again['wireframe'],d['wireframe']);self.assertEqual(again['configuration_parameters'],d['configuration_parameters'])
        literal='[/* first */ {x:1}, /* second */ {x:2}]'
        changed=replace_value_path(literal,[0],'',action='down')
        self.assertIn('/* first */',changed);self.assertIn('/* second */',changed)

    def test_generated_origin_follows_invoked_record_after_map_order_changes(self):
        # Work against saved copied dependencies, as the UI does for other files.
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-tmp') as folder:
            library=Path(folder)/'model_library';shutil.copytree(LIBRARY,library)
            p=library/'Standard Library/Collections/Loop.mt';source=p.read_text(encoding='utf-8')
            p.write_text(source.replace('invoke(inputs.method, item)','invoke(inputs.method, inputs.items[count(inputs.items) - 1 - item])').replace('for each item in itemsInput.value','for each item in range(count(itemsInput.value))'),encoding='utf-8')
            result=evaluate_library_workspace(library,dict(source_path=EXAMPLE))
            self.assertEqual([p['provenance']['parameter_origin']['row'] for p in result['wireframe']['points']],[2,1,0])

    def test_typed_context_uses_same_map_and_rejects_wrong_or_unbound_context(self):
        c=compile_catalog(LIBRARY);definition=method_class(c,'Collections.Loop<Integer,Real>');r=ComputeRuntime(c)
        bound=r.expression(__import__('studio_body_editing').parse_expression('bind(Collections.Math.FractionAtIndex, 4)'),{})
        value=plain(r.call(definition,{'items':wrap([0,1,4],'List<Integer>'),'method':bound},'context'))
        self.assertEqual(value['results'],[0,.25,1])
        for expression in ['bind(Collections.Math.FractionAtIndex, 4 m)','bind(Geometry.Profiles.StationToProfile, 2)']:
            with self.subTest(expression=expression),self.assertRaises(ValueError):r.expression(__import__('studio_body_editing').parse_expression(expression),{})
        with self.assertRaises(ValueError):r.call(definition,{'items':wrap([],'List<Integer>'),'method':wrap('Collections.Math.FractionAtIndex','Method<Integer,Real>')},'invalid')

    def test_http_input_configuration_preview_and_save_use_one_mt_source(self):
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
                route='/api/library/workspace?path='+quote(RANGE);w=request(route)
                d=request('/api/library/input',dict(source_path=RANGE,source=w['source'],node_id='body:algorithm.countInput',expression='4'))
                self.assertEqual(next(p['number'] for p in d['configuration_parameters'] if p['name']=='count'),4)
                self.assertEqual(request(route)['source'],w['source'])
                preview=request('/api/library/evaluate',dict(source_path=RANGE,source=d['source'],geometry=d['geometry'],recipe=d['recipe']))
                self.assertEqual(preview['wireframe']['port_results']['make_output']['values'],[0,1,2,3])
                request('/api/library/save',dict(source_path=RANGE,source=d['source'],content_hash=w['content_hash']))
                self.assertEqual(request(route)['body_graph'],d['body_graph'])
                w=request('/api/library/workspace?path='+quote(EXAMPLE))
                d=request('/api/library/configuration',dict(source_path=EXAMPLE,source=w['source'],parameter='stations',path=[1,'radius'],expression='2 m'))
                preview=request('/api/library/evaluate',dict(source_path=EXAMPLE,source=d['source'],geometry=d['geometry'],recipe=d['recipe']))
                self.assertEqual(preview['wireframe']['points'][1]['provenance']['parameter_origin'],{'parameter':'stations','row':1})
                self.assertEqual(preview['wireframe']['port_results']['make_output']['profiles'][1]['radius'],2)
            finally:server.shutdown();server.server_close();thread.join(timeout=2)


if __name__=='__main__':unittest.main()
