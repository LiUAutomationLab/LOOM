"""Direct MT call scopes, compatibility and lossless efficient projections."""
import copy
import json
from pathlib import Path
import unittest
from unittest.mock import patch
import zipfile

from kg2_methods import compile_catalog,parse_mt
from mt_compute import ComputeRuntime,plain,wrap
from mt_composites import method_class
from direct_mt_modules import direct_module_source,migration_sources
from studio_transport import shared_workspace

ROOT=Path(__file__).resolve().parents[1];LIBRARY=ROOT/'model_library'


def hydrate(value):
    if value.get('mt_transport')!='shared-workspace-v1':return value
    root=value['value']
    for destination,source in value['refs']:
        item=root
        for key in source:item=item[key]
        parent=root
        for key in destination[:-1]:parent=parent[key]
        parent[destination[-1]]=item
    return root


class DirectModulesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.catalog=compile_catalog(LIBRARY)

    def run_source(self,source,values=None):
        definition=parse_mt(LIBRARY/'User Library/DirectProof.mt',LIBRARY,source=source)['methods'][0]
        types={p['name']:p['type'] for p in definition['method_signature']['value_inputs']}
        return plain(ComputeRuntime(self.catalog).call(definition,{k:wrap(v,types[k]) for k,v in (values or {}).items()},'proof'))

    def test_forward_calls_and_procedural_loop_scopes(self):
        source='''MT Proof {
          methodSignature { input List<Integer> items; output List<Integer> results source algorithm.results; }
          algorithm {
            let List<Integer> results=[];
            for each item in inputs.items {
              module Collections.Math.MultiplyInteger second;
              second.left=first.product; second.right=2;
              module Collections.Math.MultiplyInteger first;
              first.left=item; first.right=3;
              if item > 0 { append second.product to results; }
            }
          }
        }'''
        self.assertEqual(self.run_source(source,{'items':[0,2,3]}),{'results':[12,18]})
        self.assertEqual(self.run_source(source,{'items':[]}),{'results':[]})
        for bad in [source.replace('first.right=3','first.right=90 deg'),
                    source.replace('first.left=item','first.left=second.product'),
                    source.replace('append second.product to results','append first.product to inputs.items')]:
            with self.assertRaises(ValueError):self.run_source(bad,{'items':[]})

    def test_migration_preserves_contracts_and_saved_positions_and_is_idempotent(self):
        self.assertEqual(migration_sources(LIBRARY),{})
        with zipfile.ZipFile(ROOT/'tests/fixtures/library_pre_direct_modules.zip') as archive:
            before={p:archive.read(p).decode('utf8') for p in archive.namelist()}
        old=compile_catalog(LIBRARY,source_overrides=before)
        new={r['source_path']:r for r in self.catalog['templates']}
        from mt_diagram_annotations import diagram_positions
        for record in old['templates']:
            path=record['source_path']
            if path not in before:continue
            with self.subTest(path=path):
                source=(LIBRARY/path).read_text(encoding='utf8')
                self.assertEqual(direct_module_source(before[path]),source)
                self.assertNotRegex(source,r'\bcomponents\s*\{')
                from mt_source_document import mask
                self.assertNotRegex(mask(source),r'\bcomponents\.')
                self.assertEqual([r['runtime_support'] for r in record['methods']],
                                 [r['runtime_support'] for r in new[path]['methods']])
                for key in ['geometry_inputs','value_inputs','outputs']:
                    contract=lambda r:[{k:v for k,v in p.items() if k not in {'source','source_namespace'}} for p in r['method_signature'][key]]
                    self.assertEqual(contract(record),contract(new[path]))
                expected={k.replace('body:components.','body:algorithm.',1):v for k,v in diagram_positions(before[path]).items()}
                self.assertEqual(expected,diagram_positions(source))

    def test_legacy_wrappers_still_execute_with_same_geometry(self):
        with zipfile.ZipFile(ROOT/'tests/fixtures/library_pre_direct_modules.zip') as archive:
            before={p:archive.read(p).decode('utf8') for p in archive.namelist()}
        old=compile_catalog(LIBRARY,source_overrides=before)
        cases=[('Collections.Range',{'count':4}),('Geometry.Points.MovePoints',{'points':[{'coordinates':[1,2,3]}],'dx':2}),
               ('Geometry.Profiles.CircularSection',{'position':2,'radius':.5})]
        def geometry(v):
            if isinstance(v,list):return [geometry(x) for x in v]
            if isinstance(v,dict):return {k:geometry(x) for k,x in v.items() if k not in {'authored_at','mt_call_chain'}}
            return v
        for name,args in cases:
            results=[]
            for catalog in [old,self.catalog]:
                definition=method_class(catalog,name);specs={p['name']:p['type'] for p in definition['method_signature']['value_inputs']}
                results.append(geometry(plain(ComputeRuntime(catalog).call(definition,{k:wrap(v,specs[k]) for k,v in args.items()},'proof'))))
            self.assertEqual(*results)


class EfficientWorkspaceTests(unittest.TestCase):
    def test_http_transport_negotiation_and_compression_remain_lossless(self):
        import gzip,io
        from types import SimpleNamespace
        from studio_server import StudioHandler
        wire={'points':list(range(20000)),'meshes':[],'edges':[],'curves':[]}
        value={'geometry':{'wireframe':copy.deepcopy(wire)},'wireframe':wire,'recipe':{}}
        for negotiation,encoding,compressed in [(False,'gzip',False),(True,'gzip',True),(True,'gzip;q=0',False)]:
            headers={};output=io.BytesIO()
            handler=SimpleNamespace(headers={'X-MT-Transport':'shared-workspace-v1' if negotiation else '',
                    'Accept-Encoding':encoding},send_response=lambda status:None,
                    send_header=lambda key,item:headers.update({key:item}),end_headers=lambda:None,wfile=output)
            StudioHandler.json_response(handler,value)
            self.assertEqual(headers.get('Content-Encoding')=='gzip',compressed)
            data=gzip.decompress(output.getvalue()) if compressed else output.getvalue()
            self.assertEqual(hydrate(json.loads(data)),value)

    def test_real_b3_transport_preserves_all_public_geometry_and_graph_data(self):
        from studio_source_editing import authored_workspace
        workspace=authored_workspace(LIBRARY,'User Library/B3SlopedRoof/B3SlopedRoof.mt')
        encoded=shared_workspace(workspace)
        restored=hydrate(json.loads(json.dumps(encoded)))
        self.assertEqual(restored,workspace)
        self.assertLess(len(json.dumps(encoded)),len(json.dumps(workspace))*.6)
        self.assertEqual(len(restored['wireframe']['meshes']),85)
        self.assertIs(restored['geometry']['wireframe'],restored['wireframe'])

    def test_empty_and_identity_remaps_never_parse_or_traverse_and_real_aliases_work(self):
        from studio_model_editing import _remap
        original={'geometry':{'id':'old'},'expression':'old + 2'}
        with patch('studio_model_editing.ast.parse',side_effect=AssertionError('no AST work')):
            self.assertIs(_remap(original,{}),original)
            self.assertIs(_remap(original,{'old':'old'}),original)
        changed=_remap(original,{'old':'new'})
        self.assertEqual(changed,{'geometry':{'id':'new'},'expression':'new + 2'})
        self.assertEqual(original['geometry']['id'],'old')

    def test_transport_roundtrip_is_lossless_shared_and_never_mutates_workspace(self):
        wire={'points':list(range(20)),'meshes':[{'vertices':list(range(100))}],'program_trace':[],'port_results':{}}
        value={'geometry':{'wireframe':copy.deepcopy(wire)},'wireframe':wire,'source':'MT X {}','recipe':{},'body_graph':{'wire':wire}}
        before=json.dumps(value);encoded=shared_workspace(value)
        self.assertEqual(json.dumps(value),before)
        result=hydrate(json.loads(json.dumps(encoded)))
        self.assertEqual(result,value)
        self.assertIs(result['geometry']['wireframe'],result['wireframe'])
        self.assertIs(result['body_graph']['wire'],result['wireframe'])
        self.assertLess(len(json.dumps(encoded)),len(before))
        self.assertEqual(shared_workspace({'error':'bad'}),{'error':'bad'})

    def test_preview_evaluates_once_and_parameter_override_still_changes_geometry(self):
        import studio_library_workspace as workspace
        relative='Standard Library/Geometry/02Points/PointXYZ.mt'
        with patch.object(workspace,'evaluate_point_line_recipe',wraps=workspace.evaluate_point_line_recipe) as evaluate:
            result=workspace.evaluate_library_workspace(LIBRARY,{'source_path':relative})
            self.assertEqual(evaluate.call_count,1)
            self.assertEqual(result['wireframe']['points'][0]['coordinates'],[0,0,0])
        overridden=workspace.evaluate_library_workspace(LIBRARY,{'source_path':relative,'parameter_values':{'geometry_x':2.5}})
        self.assertEqual(overridden['wireframe']['points'][0]['coordinates'],[2.5,0,0])


if __name__=='__main__':unittest.main()
