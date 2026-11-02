"""An actual generic Standard Library list constructor, with no native opcode."""
from pathlib import Path
import shutil
import tempfile
import unittest

from kg2_methods import compile_catalog
from mt_composites import method_class
from mt_compute import ComputeRuntime, plain, wrap
from mt_descriptor import parse_descriptor
from studio_body_editing import edit_module
from studio_source_editing import authored_workspace, save_source

ROOT=Path(__file__).resolve().parents[1]
LIBRARY=ROOT/'model_library'
PACK='Standard Library/Collections/Lists/Pack3.mt'
TRUSS='User Library/B2SimpleTruss/library/Truss.mt'


class Pack3Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.catalog=compile_catalog(LIBRARY)

    def test_generic_order_and_duplicates_are_authored_in_mt(self):
        for kind,items in [('Integer',[3,1,3]),('Boolean',[True,False,True])]:
            definition=method_class(self.catalog,'Collections.Lists.Pack3<'+kind+'>')
            self.assertEqual(definition['operation'],'mtCompute')
            result=plain(ComputeRuntime(self.catalog).call(definition,
                {name:wrap(value,kind) for name,value in zip(['first','second','third'],items)},'pack'))
            self.assertEqual(result,{'items':items})
        body=parse_descriptor((LIBRARY/PACK).read_text(encoding='utf8'))['body']
        self.assertEqual(len(body),1)
        self.assertEqual(body[0]['expression']['kind'],'list')
        self.assertEqual([item['path'] for item in body[0]['expression']['items']],
            [['inputs','first'],['inputs','second'],['inputs','third']])
        nested=method_class(self.catalog,'Collections.Lists.Pack3<List<Integer>>')
        self.assertEqual(plain(ComputeRuntime(self.catalog).call(nested,
            {key:wrap(value,'List<Integer>') for key,value in zip(['first','second','third'],[[1,2],[],[3]])},'nested')),
            {'items':[[1,2],[],[3]]})

    def test_required_and_typed_inputs_are_enforced(self):
        definition=method_class(self.catalog,'Collections.Lists.Pack3<Integer>')
        for bindings in [dict(first=wrap(1,'Integer'),second=wrap(2,'Integer')),
                         dict(first=wrap(1,'Integer'),second=wrap(2,'Integer'),third=wrap(3,'Length'))]:
            with self.assertRaises(ValueError):ComputeRuntime(self.catalog).call(definition,bindings,'pack')

    def test_both_truss_nodes_open_actual_standard_library_definitions(self):
        workspace=authored_workspace(LIBRARY,TRUSS)
        expected={'divisions':('Collections.Math.MultiplyInteger','Standard Library/Collections/Math/MultiplyInteger.mt'),
                  'beams':('Collections.Lists.Pack3<Curve>',PACK)}
        for name,(class_name,path) in expected.items():
            node=next(n for n in workspace['body_graph']['nodes'] if n['label']==name)
            self.assertEqual(node['kind'],'Module');self.assertEqual(node['class_name'],class_name)
            self.assertEqual(node['class_source_path'],path)
            location=workspace['source_map'][node['id']]
            self.assertEqual(workspace['source'][location['start']:location['end']],f'module {class_name} {name};')
        output=next(n for n in workspace['body_graph']['nodes'] if n['id']=='body:@outputs')
        self.assertEqual(next(p for p in output['inputs'] if p['name']=='beams')['source_ref'],'algorithm.beams.items')

    def test_reordering_beams_is_a_typed_source_binding_edit_and_survives_reload(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-tmp') as folder:
            library=Path(folder)/'model_library';shutil.copytree(LIBRARY,library)
            original=authored_workspace(library,TRUSS)
            edited=edit_module(library,{'source_path':TRUSS,'source':original['source'],'scope':'algorithm','symbol':'beams',
                'bindings':{'first':'webBeam.curve','second':'bottomBeam.curve','third':'topBeam.curve'}})
            old=original['wireframe']['port_results']['make_output']['beams']
            new=edited['wireframe']['port_results']['make_output']['beams']
            self.assertEqual([c['points'] for c in new],[old[i]['points'] for i in [2,0,1]])
            self.assertIn('beams.first = webBeam.curve;',edited['source'])
            self.assertEqual((library/TRUSS).read_text(encoding='utf8'),original['source'])
            save_source(library,TRUSS,edited['source'],original['content_hash'])
            reopened=authored_workspace(library,TRUSS)
            self.assertEqual(reopened['body_graph'],edited['body_graph'])
            self.assertEqual(reopened['wireframe'],edited['wireframe'])
            with self.assertRaises(ValueError):edit_module(library,{'source_path':TRUSS,'source':reopened['source'],'scope':'algorithm','symbol':'beams',
                'bindings':{'first':'web.results','second':'bottomBeam.curve','third':'topBeam.curve'}})
