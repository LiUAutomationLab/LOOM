import hashlib
import shutil
import sqlite3
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import json

from mt_knowledge import KnowledgeIndex
from mt_reuse_match import match_line_group
from studio_server import StudioHandler, create_project

LIBRARY=Path(__file__).resolve().parents[1]/'model_library'
MODEL='User Library/old/DescriptorReview/RibFrameRectangles.mt'
TEMPLATE='User Library/old/DescriptorReview/library/ds.mt'


class KnowledgeTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)/'library'
        shutil.copytree(LIBRARY,self.root)
        shutil.copy2(Path(__file__).parent/'fixtures'/'RibFrameRectangles.unreused.mt',self.root/MODEL)
        self.index=KnowledgeIndex(self.root)

    def tearDown(self):
        self.temp.cleanup()

    def hashes(self):
        return {p.relative_to(self.root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in self.root.rglob('*.mt')}

    def match(self,source=None):
        return match_line_group(self.index,'DescriptorReview',MODEL,TEMPLATE,source)

    def test_four_standard_tables_five_user_tables_and_initial_scope(self):
        before=self.hashes();summary=self.index.sync()
        self.assertEqual(summary['classes'],{'standard':59,'DescriptorReview':6,'Examples':13})
        for user,count in [(False,4),(True,5)]:
            with self.index.db(user) as con:
                self.assertEqual(len(list(con.execute("SELECT name FROM sqlite_master WHERE type='table'"))),count)
        with self.index.db(True) as con:
            self.assertEqual(set(r[0] for r in con.execute('SELECT DISTINCT project_id FROM mt_class')),{'DescriptorReview','Examples'})
        self.assertEqual(before,self.hashes())

    def test_project_and_revision_isolation_are_enforced_by_foreign_keys(self):
        self.index.sync()
        a=self.index.graph('DescriptorReview',MODEL)
        b=self.index.graph('Examples','User Library/old/Examples/Geometry/01PointAndLine/PointLineExample.mt')
        with self.assertRaises(sqlite3.IntegrityError),self.index.db(True) as con:
            con.execute('''INSERT INTO mt_binding(project_id,revision_id,binding_id,source_element_id,target_element_id,
                target_slot,kind,expression_text,resolution_status,display_text) VALUES(?,?,?,?,?,?,?,?,?,?)''',
                ('Examples',b['revision']['revision_id'],'forged',a['nodes'][0]['element_id'],b['nodes'][0]['element_id'],
                 'x','GeometryInput','foreign','Resolved','cross-project'))
        with self.assertRaisesRegex(ValueError,'outside'):
            self.index.graph('DescriptorReview','User Library/old/Examples/Geometry/01PointAndLine/PointLineExample.mt')
        with self.assertRaisesRegex(ValueError,'not enabled'):
            self.index.graph('house','User Library/house/Components/RibFrame.mt')
        catalog=self.index.scoped_catalog('DescriptorReview')
        self.assertTrue(all(r['source_path'].startswith(('Standard Library/','User Library/old/DescriptorReview/')) for r in catalog['templates']))

    def test_visualization_reads_excluded_project_without_enrolling_it(self):
        before = self.hashes()
        relative = 'User Library/house/Components/RibFrame.mt'
        graph = self.index.visualization_graph(relative)
        self.assertTrue(graph['visualization_only'])
        self.assertEqual(graph['revision']['revision_kind'], 'Visualization')
        self.assertTrue(graph['nodes'])
        self.assertTrue(graph['bindings'])
        self.assertEqual(before, self.hashes())
        self.assertFalse(next(project for project in self.index.projects() if project['project_id'] == 'house')['enabled'])
        with self.assertRaisesRegex(ValueError, 'not enabled'):
            self.index.graph('house', relative)
        with self.assertRaises(ValueError):
            self.index.visualization_graph('../outside.mt')

    def test_rib_frame_rail_methods_are_present_in_visualization_graph(self):
        graph = self.index.visualization_graph(MODEL)
        names = {node['symbol_path']: node for node in graph['nodes']}
        for rail in ('rail1_baseLeft', 'rail1_baseRight', 'rail1_topLeft', 'rail1_topRight'):
            node = names[f'geometry.{rail}']
            self.assertEqual(node['construction_name'], 'Geometry.Curves.TwoPointLine')

    def test_library_map_links_consumers_to_scoped_methods_without_indexing(self):
        before = self.hashes()
        result = self.index.library_map()
        links = {(link['source_path'], link['target_path']): link['count'] for link in result['links']}
        self.assertGreater(links[(
            'User Library/old/DescriptorReview/ThreeSectionWing.mt',
            'Standard Library/Geometry/02Points/PointXYZ.mt')], 0)
        self.assertGreater(links[(
            'User Library/old/DescriptorReview/ThreeSectionWing.mt',
            'Standard Library/Geometry/04Curves/AngleNormalLine.mt')], 0)
        self.assertGreater(links[(
            'User Library/old/DescriptorReview/ThreeSectionWing.mt',
            'User Library/old/DescriptorReview/Profiles/SourceAirfoil.mt')], 0)
        self.assertEqual(before, self.hashes())
        self.assertFalse(next(project for project in self.index.projects() if project['project_id'] == 'house')['enabled'])

    def test_new_projects_are_registered_and_excluded_projects_stay_excluded(self):
        self.index.initialize()
        create_project(self.root,'FreshProject')
        source='MT Fresh { geometry { frame CoordinateFrame world { translation [0 m,0 m,0 m]; rotation [0,0,0,1]; scale [1,1,1]; } } }'
        (self.root/'User Library/FreshProject/Fresh.mt').write_text(source)
        self.assertEqual(self.index.sync()['classes']['FreshProject'],1)
        self.assertFalse(next(p for p in self.index.projects() if p['project_id']=='house')['enabled'])

    def test_registration_works_when_the_initial_library_is_empty(self):
        empty=Path(self.temp.name)/'empty'
        empty.mkdir()
        index=KnowledgeIndex(empty)
        index.initialize()
        create_project(empty,'FirstProject')
        self.assertTrue(index.require_project('FirstProject')['enabled'])

    def test_reserved_scope_cannot_overwrite_the_standard_index(self):
        with self.assertRaisesRegex(ValueError,'reserved'):
            create_project(self.root,'standard')
        self.assertFalse((self.root/'User Library/standard').exists())

    def test_scoped_catalog_keeps_same_basename_methods_distinct(self):
        self.index.initialize();create_project(self.root,'FreshProject')
        folder=self.root/'User Library/FreshProject'
        source=(self.root/'Standard Library/Geometry/02Points/PointXYZ.mt').read_text()
        (folder/'PointXYZ.mt').write_text(source)
        catalog=self.index.scoped_catalog('FreshProject')
        points=[m for m in catalog['methods'] if m['mt_name']=='PointXYZ']
        self.assertEqual(len(points),2)
        self.assertEqual(len({m['id'] for m in points}),2)

    def test_definition_changes_invalidate_dependent_project_snapshots(self):
        before=self.index.graph('DescriptorReview',MODEL)
        path=self.root/'Standard Library/Geometry/04Curves/TwoPointLine.mt'
        path.write_text(path.read_text().replace('straight line','directed straight line'))
        after=self.index.graph('DescriptorReview',MODEL)
        self.assertEqual(before['revision']['source_hash'],after['revision']['source_hash'])
        self.assertNotEqual(before['revision']['source_set_hash'],after['revision']['source_set_hash'])
        self.assertNotEqual(before['revision']['revision_id'],after['revision']['revision_id'])

    def test_source_revisions_are_immutable_incremental_and_deleted_classes_retire(self):
        first=self.index.graph('DescriptorReview',MODEL)
        again=self.index.graph('DescriptorReview',MODEL)
        self.assertEqual(first['revision']['revision_id'],again['revision']['revision_id'])
        path=self.root/MODEL;path.write_text(path.read_text().replace('default 6000.0 mm','default 7000.0 mm'))
        changed=self.index.graph('DescriptorReview',MODEL)
        self.assertNotEqual(first['revision']['revision_id'],changed['revision']['revision_id'])
        with self.index.db(True) as con:
            old=con.execute('SELECT source_text FROM mt_revision WHERE project_id=? AND revision_id=?',('DescriptorReview',first['revision']['revision_id'])).fetchone()
            self.assertIn('default 6000.0 mm',old[0])
        path.unlink();self.index.sync('DescriptorReview')
        with self.assertRaisesRegex(ValueError,'outside'):
            self.index.graph('DescriptorReview',MODEL)

    def test_numeric_domains_contracts_and_runtime_requirements_are_queryable(self):
        graph=self.index.graph('DescriptorReview','Standard Library/Geometry/02Points/PointXYZ.mt')
        x=next(n for n in graph['nodes'] if n['symbol_path']=='configuration.x')
        self.assertEqual((x['value_number'],x['minimum'],x['maximum'],x['unit']),(0,-1000,1000,'m'))
        plane=self.index.graph('DescriptorReview','Standard Library/Geometry/03Planes/PlaneThroughPointNormal.mt')
        self.assertEqual(next(n for n in plane['nodes'] if n['symbol_path']=='configuration.nz')['value_number'],-1)
        methods=self.index.producers('DescriptorReview','Line')
        angle=next(m for m in methods if m['qualified_name']=='Geometry.Curves.AngleNormalLine')
        self.assertEqual(len(angle['inputs']),5)
        self.assertTrue(angle['runtime_requirements'])
        self.assertNotIn('Examples', {m['scope'] for m in methods})

    def test_exact_match_finds_five_spans_and_preserves_consumer_evidence(self):
        before=self.hashes();result=self.match()
        self.assertEqual((result['candidate_count'],result['matched_line_count']),(5,20))
        self.assertEqual(result['existing_instances'],['geometry.ds'])
        self.assertEqual(result['preview_counts'],{'points':28,'lines':52})
        for i,candidate in enumerate(result['candidates']):
            self.assertEqual(candidate['providers'],[f'geometry.rib{i}',f'geometry.rib{i+1}'])
            self.assertEqual(len(candidate['input_map']),8)
            for output in candidate['output_map']:
                self.assertTrue(output['consumers'])
                self.assertTrue(all(c['target']=='geometry.frameAssembly' for c in output['consumers']))
        self.assertEqual(before,self.hashes())

    def test_match_uses_structure_instead_of_rail_names(self):
        path=self.root/MODEL;source=path.read_text()
        for name,new in [('rail0_baseLeft','alpha'),('rail0_baseRight','beta'),('rail0_topLeft','gamma'),('rail0_topRight','delta')]:
            source=source.replace(name,new)
        path.write_text(source)
        result=self.match()
        self.assertEqual(result['candidate_count'],5)
        self.assertEqual({o['old_symbol'] for o in result['candidates'][0]['output_map']},
                         {'geometry.alpha','geometry.beta','geometry.gamma','geometry.delta'})

    def test_mismatched_members_are_not_accepted(self):
        path=self.root/MODEL;source=path.read_text()
        source=source.replace('endPoint = geometry.rib1.baseLeft;','endPoint = geometry.rib1.baseRight;',1)
        path.write_text(source)
        self.assertEqual(self.match()['candidate_count'],4)

    def test_additional_template_geometry_is_rejected(self):
        path=self.root/TEMPLATE;source=path.read_text()
        source=source.replace('object GeometricAssembly classGeometry',
                              'module Geometry.Points.PointXYZ extra { x=0 m; y=0 m; z=0 m; };\n    object GeometricAssembly classGeometry')
        path.write_text(source)
        with self.assertRaisesRegex(ValueError,'additional'):
            self.match()

    def test_draft_is_indexed_without_saving_or_changing_current_revision(self):
        saved=self.index.graph('DescriptorReview',MODEL)
        draft=saved['revision']['source_text'].replace('default 6000.0 mm','default 7200.0 mm')
        before=self.hashes();result=self.match(draft)
        self.assertEqual(result['revision_kind'],'Draft')
        self.assertEqual(result['candidate_count'],5)
        self.assertNotEqual(result['source_hash'],saved['revision']['source_hash'])
        self.assertEqual(self.index.graph('DescriptorReview',MODEL)['revision']['revision_id'],saved['revision']['revision_id'])
        self.assertEqual(before,self.hashes())

    def test_examples_migrated_with_local_references_and_no_standard_examples(self):
        self.assertFalse(any('Examples' in p.relative_to(self.root/'Standard Library').parts for p in (self.root/'Standard Library').rglob('*.mt')))
        files=list((self.root/'User Library/old/Examples').rglob('*.mt'))
        self.assertEqual(len(files),13)
        for path in files:
            self.assertNotIn('Engineering.Examples.',path.read_text())

    def test_http_endpoints_are_scoped_and_read_only(self):
        class Handler(StudioHandler):
            library_root=self.root
            def log_message(self,*args):pass
        server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        before=self.hashes()
        try:
            request=Request(f'http://127.0.0.1:{server.server_port}/api/knowledge/match',
                data=json.dumps({'project':'DescriptorReview','source_path':MODEL,'template_path':TEMPLATE}).encode(),
                headers={'Content-Type':'application/json'})
            with urlopen(request) as response:self.assertEqual(json.load(response)['candidate_count'],5)
            with self.assertRaises(HTTPError):
                urlopen(f'http://127.0.0.1:{server.server_port}/api/knowledge/graph?project=DescriptorReview&path=User%20Library/house/Components/RibFrame.mt')
            with urlopen(f'http://127.0.0.1:{server.server_port}/api/knowledge/visualization?path=User%20Library/house/Components/RibFrame.mt') as response:
                self.assertTrue(json.load(response)['visualization_only'])
            with urlopen(f'http://127.0.0.1:{server.server_port}/api/knowledge/library-map') as response:
                self.assertTrue(json.load(response)['links'])
            self.assertEqual(before,self.hashes())
        finally:
            server.shutdown();server.server_close();thread.join()


if __name__=='__main__':unittest.main()
