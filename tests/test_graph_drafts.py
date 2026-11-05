"""Source-backed graph editing may be incomplete while execution stays strict."""
from pathlib import Path
import shutil
import tempfile
import unittest

from mt_composites import method_class
from mt_compute import ComputeRuntime
from studio_body_editing import edit_graph, edit_module
from studio_source_editing import authored_workspace, save_source

ROOT = Path(__file__).resolve().parents[1]
SOURCE = '''MT Draft {
  descriptor { usage Template; }
  methodSignature { output Line line source algorithm.baseline.line; }
  algorithm {
    module Geometry.Curves.LineAlongX baseline;
  }
}'''


class GraphDraftTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=ROOT / '.test-tmp')
        self.addCleanup(self.temp.cleanup)
        self.library = Path(self.temp.name) / 'library'
        shutil.copytree(ROOT / 'model_library' / 'Standard Library', self.library / 'Standard Library')
        self.path = 'User Library/Draft/Draft.mt'
        file = self.library / self.path
        file.parent.mkdir(parents=True)
        file.write_text(SOURCE, encoding='utf8')

    def edit(self, action, source=SOURCE, **fields):
        return edit_graph(self.library, dict(action=action, source_path=self.path, source=source, **fields))

    def test_drop_required_inputs_save_reopen_then_connect_each_input(self):
        before = authored_workspace(self.library, self.path)
        draft = self.edit('insert', method_path='Standard Library/Geometry/04Curves/TwoPointLine.mt')
        self.assertEqual(draft['inserted_node_id'], 'body:algorithm.newTwoPointLine')
        self.assertEqual(len(draft['incomplete_inputs']), 2)
        with self.assertRaises(ValueError):
            ComputeRuntime(draft['catalog']).call(method_class(draft['catalog'], 'Draft.Draft'), {}, 'test')
        save_source(self.library, self.path, draft['source'], before['content_hash'])
        reopened = authored_workspace(self.library, self.path)
        self.assertEqual(reopened['source'], draft['source'])
        self.assertEqual(len(reopened['incomplete_inputs']), 2)
        start = '{coordinates: [0 m, 0 m, 0 m]}'
        arguments = dict(source_path=self.path, source=draft['source'], scope='algorithm', symbol='newTwoPointLine')
        partial = edit_module(self.library, dict(**arguments, bindings={'startPoint': start}))
        self.assertEqual(len(partial['incomplete_inputs']), 1)
        arguments['source'] = partial['source']
        complete = edit_module(self.library, dict(**arguments, bindings={
            'startPoint': start, 'endPoint': '{coordinates: [2 m, 0 m, 0 m]}'}))
        self.assertFalse(complete['incomplete_inputs'])
        self.assertNotIn('evaluation_error', complete)
        with self.assertRaises(ValueError):
            edit_module(self.library, dict(**arguments, bindings={'startPoint': '1 m'}))

    def test_delete_producer_keeps_output_boundary_reconnectable(self):
        draft = self.edit('delete', node_ids=['body:algorithm.baseline'])
        self.assertNotIn('module Geometry.Curves.LineAlongX baseline;', draft['source'])
        self.assertTrue(draft['incomplete_inputs'])
        self.assertTrue(any(node['id'] == 'body:@outputs' for node in draft['body_graph']['nodes']))
        inserted = self.edit('insert', source=draft['source'], method_path='Standard Library/Geometry/04Curves/LineAlongX.mt')
        repaired = self.edit('connect_output', source=inserted['source'], port='line', expression='algorithm.newLineAlongX.line')
        self.assertFalse(repaired['incomplete_inputs'])
        self.assertTrue(repaired['wireframe']['edges'])

    def test_disconnect_removes_binding_and_supports_generic_draft(self):
        source = SOURCE.replace('baseline;', 'baseline;\n    baseline.length = 2 m;')
        draft = self.edit('delete', source=source, connections=[dict(target='body:algorithm.baseline', target_port='length')])
        self.assertNotIn('baseline.length = 2 m;', draft['source'])
        generic = self.edit('insert', method_path='Standard Library/Collections/Lists/Transpose.mt')
        self.assertIn('module Collections.Lists.Transpose newTranspose;', generic['source'])
        self.assertIn('choose explicit type arguments', generic['incomplete_inputs'][0])
        self.assertEqual((self.library / self.path).read_text(encoding='utf8'), SOURCE)

    def test_delete_connected_module_retains_consumers_as_incomplete_draft(self):
        source = SOURCE.replace('baseline;', '''baseline;
    module Geometry.Curves.DivideLine divided;
    divided.baseline = baseline.line;''')
        draft = self.edit('delete', source=source, node_ids=['body:algorithm.baseline'])
        self.assertNotIn('module Geometry.Curves.LineAlongX baseline;', draft['source'])
        self.assertIn('divided.baseline = baseline.line;', draft['source'])
        self.assertTrue(any('baseline.line' in message for message in draft['incomplete_inputs']))
        self.assertTrue(any(node['instance_symbol'] == 'divided' for node in draft['body_graph']['nodes'] if node['kind'] == 'Module'))
        with self.assertRaises(ValueError):
            ComputeRuntime(draft['catalog']).call(method_class(draft['catalog'], 'Draft.Draft'), {}, 'test')


if __name__ == '__main__':
    unittest.main()
