"""Storage migration must preserve contracts, IDs, source bytes and conversations."""
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from kg2_methods import compile_catalog
from mt_composites import method_class
from mt_descriptor import qualified_name
from mt_identity import canonical_library_path, new_id, project_details, write_project_details
from mt_knowledge import KnowledgeIndex
from mt_project_storage import migrate_projects, migration_plan
from studio_chat import ChatService
from studio_library import library_inventory, library_project, library_source, project_entries, source_path
from studio_library_workspace import library_workspace
from studio_server import create_file, create_project, rename_display
from studio_source_editing import save_source

REPO=Path(__file__).resolve().parents[1]
PART='''MT Part {
  descriptor { usage Template; }
  methodSignature { input Integer value source configuration.value; output Integer result source algorithm.result; }
  configuration { parameter Integer value default 2; }
  algorithm { let Integer result = inputs.value + 1; }
}'''
ASSEMBLY='''MT Assembly {
  descriptor { usage Template; }
  methodSignature { output Integer result source algorithm.second.result; output Line line source algorithm.line.line; }
  algorithm {
    module Legacy.Part first;
    module Modern.Part second; second.value = first.result;
    module Geometry.Points.PointXYZ start;
    module Geometry.Points.PointXYZ end; end.x = 2 m;
    module Geometry.Curves.TwoPointLine line;
    line.startPoint = start.point; line.endPoint = end.point;
  }
}'''


class ProjectStorageTests(unittest.TestCase):
    def setUp(self):
        scratch=REPO/'.test-tmp';scratch.mkdir(exist_ok=True)
        self.temp=tempfile.TemporaryDirectory(dir=scratch);self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)/'model_library';self.root.mkdir()
        for name in ['Legacy','Modern','Assembly','old']:(self.root/'User Library'/name).mkdir(parents=True)
        self.modern_id=new_id()
        write_project_details(self.root/'User Library/Modern',self.modern_id,'Modern project')
        for name in ['Legacy','Modern']:(self.root/f'User Library/{name}/Part.mt').write_text(PART,encoding='utf8')
        (self.root/'User Library/Assembly/Assembly.mt').write_text(ASSEMBLY,encoding='utf8')
        (self.root/'User Library/old/Archived.mt').write_text('MT Archived {}',encoding='utf8')
        for path in ['Geometry/01Interfaces/PointConstructor.mt','Geometry/02Points/PointXYZ.mt','Geometry/04Curves/TwoPointLine.mt']:
            target=self.root/'Standard Library'/path;target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(REPO/'model_library/Standard Library'/path,target)

    def test_migration_preserves_bytes_ids_execution_graph_and_legacy_paths(self):
        before=compile_catalog(self.root);self.assertFalse(before['problems'])
        old='User Library/Assembly/Assembly.mt'
        original=library_workspace(self.root,old)
        self.assertEqual(original['wireframe']['port_results']['make_output']['result'],4)
        identities={m['qualified_class']:(m['project_id'],m['class_id'],m['id']) for m in before['methods']}
        contents={e['qualified_name']:(self.root/e['source_path']).read_bytes() for e in library_inventory(self.root)}
        result=migrate_projects(self.root)
        self.assertEqual(len(result['moved']),3)
        self.assertTrue(Path(result['backup'],'projects.zip').is_file())
        self.assertEqual((self.root/'User Library/old/Archived.mt').read_text(),'MT Archived {}')
        after=compile_catalog(self.root);self.assertFalse(after['problems'])
        self.assertEqual(identities,{m['qualified_class']:(m['project_id'],m['class_id'],m['id']) for m in after['methods']})
        self.assertEqual(contents,{e['qualified_name']:(self.root/e['source_path']).read_bytes() for e in library_inventory(self.root)})
        for entry in library_inventory(self.root):
            self.assertNotIn('__',entry['qualified_name'])
        current=library_workspace(self.root,old)
        self.assertEqual(current['entry']['source_path'],'User Library/Assembly__Assembly/Assembly.mt')
        expected=json.dumps(original['wireframe']['port_results'],sort_keys=True)
        for row in result['moved']:expected=expected.replace(row['from']+'/',row['to']+'/')
        self.assertEqual(json.dumps(current['wireframe']['port_results'],sort_keys=True),expected)
        self.assertTrue(current['body_graph']['nodes'])
        self.assertEqual(migrate_projects(self.root),dict(moved=[],backup=None))
        with zipfile.ZipFile(Path(result['backup'])/'projects.zip') as archive:
            self.assertEqual(archive.read(old),contents['Assembly.Assembly'])

    def test_save_via_old_path_updates_same_class_and_physical_file(self):
        old='User Library/Legacy/Part.mt';before=library_source(self.root,old)
        migrate_projects(self.root)
        changed=PART.replace('inputs.value + 1','inputs.value + 7')
        saved=save_source(self.root,old,changed,before['content_hash'])
        self.assertEqual(saved['entry']['class_id'],before['entry']['class_id'])
        self.assertEqual(saved['source'],changed)
        self.assertEqual((self.root/'User Library/Legacy__Legacy/Part.mt').read_text(),changed)
        self.assertFalse((self.root/'User Library/Legacy').exists())

    def test_index_and_legacy_chat_history_survive_migration_and_rebuild(self):
        index=KnowledgeIndex(self.root)
        # Legacy non-demonstration projects are explicitly enrolled for this fixture.
        index.initialize()
        with index.db(True) as con:con.execute('UPDATE project SET enabled=1')
        old='User Library/Legacy/Part.mt'
        before=index.graph('Legacy',old)
        chat=ChatService(self.root,index=index)
        con=chat._db()
        with con:
            con.execute('INSERT INTO chat_thread(thread_id,project_id,source_path,class_id) VALUES(?,?,?,NULL)',('thread','Legacy',old))
            con.execute('INSERT INTO chat_turn(thread_id,question,response_json) VALUES(?,?,?)',('thread','Keep history','{}'))
        con.close()
        migrate_projects(self.root)
        graph=index.graph('Legacy',old)
        self.assertEqual(graph['class']['class_id'],before['class']['class_id'])
        self.assertEqual(graph['class']['source_path'],'User Library/Legacy__Legacy/Part.mt')
        self.assertEqual(chat.history(dict(project='Legacy',source_path=old))['threads'][0]['thread_id'],'thread')
        turns=chat.history(dict(project='Legacy',source_path=old,thread_id='thread'))
        self.assertEqual(turns['turns'][0]['question'],'Keep history')
        rebuilt=KnowledgeIndex(self.root,Path(self.temp.name)/'rebuilt');rebuilt.initialize()
        with rebuilt.db(True) as con:con.execute('UPDATE project SET enabled=1')
        self.assertEqual(rebuilt.graph('Legacy',old)['class']['class_id'],before['class']['class_id'])
        self.assertEqual(index.require_project(self.modern_id)['namespace'],'Modern')

    def test_new_projects_use_ids_and_duplicate_labels_get_separate_namespaces(self):
        first=create_project(self.root,'Same wing');second=create_project(self.root,'Same wing')
        self.assertEqual(first['display_name'],second['display_name'])
        self.assertEqual(first['namespace'],'Same_wing');self.assertEqual(second['namespace'],'Same_wing_2')
        self.assertEqual(first['name'],'Same_wing__'+first['project_id'])
        for project in [first,second]:
            workspace=create_file(self.root,project['root_path']+'/Part.mt',PART)
            self.assertEqual(workspace['entry']['qualified_name'],project['namespace']+'.Part')
        renamed=rename_display(self.root,dict(project_id=first['project_id'],display_name='Renamed wing'))
        self.assertEqual(renamed['namespace'],first['namespace'])
        self.assertEqual(renamed['project_id'],first['project_id'])
        self.assertEqual(renamed['name'],first['name'])
        root=create_file(self.root,'User Library/NewRoot/NewRoot.mt',PART.replace('MT Part','MT NewRoot'),create_project=True)
        self.assertRegex(root['entry']['source_path'],r'^User Library/NewRoot__[0-9a-f]{32}/NewRoot\.mt$')

    def test_preflight_and_failure_do_not_leave_partial_moves(self):
        old='User Library/Legacy/Part.mt';original=(self.root/old).read_bytes()
        calls=[]
        def fail_second(*args,**kwargs):
            calls.append(args)
            if len(calls)==2:raise OSError('simulated metadata failure')
            return write_project_details(*args,**kwargs)
        with patch('mt_project_storage.write_project_details',side_effect=fail_second):
            with self.assertRaisesRegex(OSError,'simulated'):migrate_projects(self.root)
        self.assertEqual((self.root/old).read_bytes(),original)
        self.assertFalse((self.root/'User Library/Legacy/.loom-project.json').exists())
        self.assertEqual(len(migration_plan(self.root)),3)
        target=self.root/'User Library/Legacy__Legacy';target.mkdir()
        write_project_details(target,'different-id','Collision',namespace='Different')
        with self.assertRaisesRegex(ValueError,'target already exists'):migrate_projects(self.root)
        self.assertEqual((self.root/old).read_bytes(),original)


if __name__=='__main__':unittest.main()
