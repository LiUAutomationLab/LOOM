"""MT1 independent project: geometry equivalence, changing counts, provenance and persistence."""
from collections import Counter
import copy,hashlib,json
from pathlib import Path
import shutil,tempfile,unittest
from mt_descriptor import parse_descriptor
from mt_collection_components import body_statements
from studio_configuration import edit_configuration
from studio_source_editing import authored_workspace,save_source
from studio_library_workspace import evaluate_library_workspace

ROOT=Path(__file__).resolve().parents[1];LIBRARY=ROOT/'model_library'
MODEL='User Library/old/RibFrameCollections/RibFrameCollections.mt'
FRAME='User Library/old/RibFrameCollections/library/Frame.mt'
RIB='User Library/old/RibFrameCollections/library/RectangularRib.mt'
SPAN='User Library/old/RibFrameCollections/library/ConnectRibs.mt'
ORIGINAL='User Library/old/DescriptorReview/RibFrameRectangles.mt'

def point_key(point):return tuple(round(x,9) for x in point)
def edge_keys(wire):
    points={p['id']:point_key(p['coordinates']) for p in wire['points']}
    return Counter(tuple(sorted((points[e['source']],points[e['target']]))) for e in wire['edges'])

class RibFrameCollectionsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.workspace=authored_workspace(LIBRARY,MODEL)
    def changed(self,**parameters):
        w=self.workspace
        for name,text in parameters.items():w=edit_configuration(LIBRARY,dict(source_path=MODEL,source=w['source'],parameter=name,expression=text))
        return w

    def test_independent_project_matches_original_geometry_exactly(self):
        baseline=json.loads((ROOT/'tests/benchmarks/revisit_baselines.json').read_text())['comparisons'][0]
        self.assertEqual(hashlib.sha256((LIBRARY/ORIGINAL).read_bytes()).hexdigest(),baseline.get('archived_source_sha256',baseline['original_source_sha256']))
        old=authored_workspace(LIBRARY,ORIGINAL);new=self.workspace
        self.assertFalse(new['warnings']);self.assertFalse(new['compilation_error'])
        self.assertEqual(Counter(point_key(p['coordinates']) for p in new['wireframe']['points']),Counter(point_key(p['coordinates']) for p in old['wireframe']['points']))
        self.assertEqual(edge_keys(new['wireframe']),edge_keys(old['wireframe']))
        self.assertEqual(len(new['wireframe']['points']),28);self.assertEqual(len(new['wireframe']['edges']),52)
        self.assertEqual(len(new['recipe']['methods']),1)
        values=new['wireframe']['port_results']['realize_frame'];self.assertEqual(set(values),{'ribs','rails','ribCount'})
        self.assertEqual((len(values['ribs']),len(values['rails']),values['ribCount']),(28,24,7))

    def test_count_changes_correct_closed_ribs_and_only_adjacent_rails(self):
        for count in [2,3,11,64]:
            with self.subTest(count=count):
                w=self.changed(ribCount=str(count));wire=w['wireframe'];self.assertFalse(w['warnings'])
                self.assertEqual((len(wire['points']),len(wire['edges'])),(4*count,8*count-4))
                points={p['id']:p['coordinates'] for p in wire['points']};ribs=[];rails=[];degree=Counter()
                for edge in wire['edges']:
                    a,b=points[edge['source']],points[edge['target']];degree[edge['source']]+=1;degree[edge['target']]+=1
                    if abs(a[0]-b[0])<1e-9:ribs.append(edge)
                    else:
                        rails.append(edge);self.assertEqual(a[1:],b[1:]);self.assertAlmostEqual(abs(a[0]-b[0]),8/(count-1))
                self.assertEqual((len(ribs),len(rails)),(4*count,4*(count-1)))
                self.assertEqual(Counter(degree.values()),Counter({3:8,**({4:4*(count-2)} if count>2 else {})}))
                self.assertEqual(len(set(edge_keys(wire))),len(wire['edges']))
                self.assertEqual(w['wireframe']['port_results']['realize_frame']['ribCount'],count)

    def test_dimensions_and_centre_parameters_match_original_semantics(self):
        w=self.changed(length='10 m',width='2 m',height='5 m',centreY='0.25',centreZ='0.75')
        points=[p['coordinates'] for p in w['wireframe']['points']]
        self.assertAlmostEqual(min(p[0] for p in points),0);self.assertAlmostEqual(max(p[0] for p in points),10)
        self.assertAlmostEqual(min(p[1] for p in points),-.5);self.assertAlmostEqual(max(p[1] for p in points),1.5)
        self.assertAlmostEqual(min(p[2] for p in points),1.25);self.assertAlmostEqual(max(p[2] for p in points),6.25)
        for name,value in [('ribCount','1'),('ribCount','0'),('ribCount','2.5'),('ribCount','65'),('width','0 m'),('length','90 deg'),('centreY','1.1')]:
            with self.subTest(name=name,value=value),self.assertRaises(ValueError):self.changed(**{name:value})

    def test_generated_members_have_stable_ids_real_source_and_endpoint_provenance(self):
        w=self.workspace;changed=self.changed(ribCount='11')
        self.assertLessEqual({p['id'] for p in w['wireframe']['points']},{p['id'] for p in changed['wireframe']['points']})
        for kind in ['points','edges']:
            for member in w['wireframe'][kind]:
                provenance=member['provenance'];self.assertIn(member['id'],w['source_map'])
                self.assertIn(provenance['authored_at']['source_path'],{RIB,SPAN})
                self.assertIn(provenance['output_port'],{'ribs','rails'})
                self.assertIn(provenance['element_type'],{'Point','Line'})
                self.assertTrue(provenance['mt_call_chain']);self.assertIn('[',member['id'])

    def test_mt_only_coordinate_change_and_rail_rewiring_change_actual_geometry(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-tmp') as folder:
            library=Path(folder)/'model_library';shutil.copytree(LIBRARY,library)
            before=authored_workspace(library,RIB)
            source=before['source'].replace('x = inputs.position;', 'x = inputs.position + 1 m;')
            save_source(library,RIB,source,before['content_hash'])
            moved=authored_workspace(library,MODEL);self.assertAlmostEqual(min(p['coordinates'][0] for p in moved['wireframe']['points']),1)
            self.assertAlmostEqual(max(p['coordinates'][0] for p in moved['wireframe']['points']),9)
            before=authored_workspace(library,SPAN)
            source=before['source'].replace('endPoint = inputs.nextBaseLeft','endPoint = inputs.nextTopRight')
            save_source(library,SPAN,source,before['content_hash'])
            rewired=authored_workspace(library,MODEL);self.assertNotEqual(edge_keys(moved['wireframe']),edge_keys(rewired['wireframe']))

    def test_configuration_save_reopen_and_exact_3d_payload(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-tmp') as folder:
            library=Path(folder)/'model_library';shutil.copytree(LIBRARY,library)
            before=authored_workspace(library,MODEL)
            draft=edit_configuration(library,dict(source_path=MODEL,source=before['source'],parameter='ribCount',expression='11'))
            self.assertEqual(len(authored_workspace(library,MODEL)['wireframe']['edges']),52)
            preview=evaluate_library_workspace(library,dict(source_path=MODEL,source=draft['source'],geometry=draft['geometry'],recipe=draft['recipe']))
            self.assertEqual(len(preview['wireframe']['edges']),84)
            save_source(library,MODEL,draft['source'],before['content_hash'])
            again=authored_workspace(library,MODEL);self.assertEqual(again['wireframe'],draft['wireframe'])
            self.assertEqual(again['configuration_parameters'],draft['configuration_parameters'])

    def test_authored_work_reduction_counts_helpers_and_preserves_other_projects(self):
        paths=list((LIBRARY/'User Library/old/RibFrameCollections').rglob('*.mt'))
        authored=sum(sum(s['kind']=='module' for s in body_statements(parse_descriptor(p.read_text(encoding='utf-8'))['body'])) for p in paths)
        self.assertEqual(authored,16)
        self.assertEqual(len(paths),4)
        self.assertNotIn('DescriptorReview.', '\n'.join(p.read_text(encoding='utf-8') for p in paths))
        # The next benchmark may exist, but the frame must remain independent.
        self.assertNotIn('StraightWallSolid.', '\n'.join(p.read_text(encoding='utf-8') for p in paths))
        self.assertFalse((LIBRARY/'User Library/old/ThreeSectionWingLoft/ThreeSectionWingLoft.mt').exists())

    def test_archive_visualization_retains_loop_local_modules_and_append_targets(self):
        from mt_knowledge import KnowledgeIndex
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-tmp') as folder:
            library=Path(folder)/'model_library';library.mkdir()
            # Model the real new-project lifecycle: initialize exclusions before
            # the new folder exists, then register the added project.
            index=KnowledgeIndex(library);index.initialize()
            shutil.copytree(LIBRARY,library,dirs_exist_ok=True)
            graph=index.visualization_graph(FRAME)
            self.assertEqual(graph['revision']['index_status'],'Complete',graph['revision']['diagnostic_text'])
            ribs=[n for n in graph['nodes'] if n.get('construction_name')=='old.RibFrameCollections.library.RectangularRib']
            self.assertEqual(len(ribs),1)
            self.assertIn('each_position',ribs[0]['symbol_path'])
            self.assertTrue(any(n['kind']=='Loop' for n in graph['nodes']))

if __name__=='__main__':unittest.main()
