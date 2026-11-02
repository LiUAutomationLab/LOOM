"""B2: MT algorithms, native beams/spheres, typed lists and source persistence."""
from pathlib import Path
from collections import Counter
import copy,hashlib,json,math,shutil,sys,tempfile,unittest
from unittest.mock import patch
from geometry_curves_solids import native_polyline,native_sphere,polyline_shape,sphere_shape
from geometry_backend import BackendUnavailable
from mt_descriptor import parse_descriptor
from mt_collection_components import body_statements
from studio_source_editing import authored_workspace,save_source,project_source
from studio_configuration import edit_configuration
from studio_body_editing import edit_module
from studio_library_workspace import evaluate_library_workspace

ROOT=Path(__file__).resolve().parents[1];LIBRARY=ROOT/'model_library'
MODEL='User Library/B2SimpleTruss/B2SimpleTruss.mt'
TRUSS='User Library/B2SimpleTruss/library/Truss.mt'
DIVIDER='Standard Library/Geometry/04Curves/DivideLine.mt'


def setUpModule():
    # Historical recipe-level editor coverage uses an isolated saved source
    # snapshot. Current B2 is checked by test_active_benchmark_migration.py.
    global LIBRARY, _legacy_library
    from tests.legacy_benchmark_fixture import pre_complete_migration
    _legacy_library, LIBRARY = pre_complete_migration(ROOT)


def tearDownModule():
    _legacy_library.cleanup()


class NativeTrussPrimitiveTests(unittest.TestCase):
    def test_polyline_is_an_actual_ordered_wire_with_native_length(self):
        from OCP.TopAbs import TopAbs_WIRE,TopAbs_EDGE
        from OCP.TopExp import TopExp_Explorer
        from OCP.BRepTools import BRepTools_WireExplorer
        from OCP.BRep import BRep_Tool
        points=[{'coordinates':p} for p in [[1,2,3],[4,2,3],[4,6,3]]]
        shape=polyline_shape(points);self.assertEqual(shape.ShapeType(),TopAbs_WIRE)
        explorer=BRepTools_WireExplorer(shape);actual=[]
        while explorer.More():
            p=BRep_Tool.Pnt_s(explorer.CurrentVertex());actual.append([p.X(),p.Y(),p.Z()]);explorer.Next()
        self.assertEqual(actual,[p['coordinates'] for p in points[:-1]])
        result=native_polyline(points);self.assertAlmostEqual(result['length'],7)
        self.assertEqual(result['segment_count'],2)
        changed=native_polyline(points);changed['points'][0]['coordinates'][0]=999
        self.assertEqual(native_polyline(points)['points'][0]['coordinates'][0],1)

    def test_sphere_is_native_closed_solid_with_analytic_measurements(self):
        from OCP.TopAbs import TopAbs_SOLID,TopAbs_FACE
        from OCP.TopExp import TopExp_Explorer
        from OCP.TopoDS import TopoDS
        from OCP.BRepAdaptor import BRepAdaptor_Surface
        from OCP.BRepCheck import BRepCheck_Analyzer
        center={'coordinates':[2,-3,4]};r=.2;shape=sphere_shape(center,r)
        self.assertEqual(shape.ShapeType(),TopAbs_SOLID);self.assertTrue(BRepCheck_Analyzer(shape).IsValid())
        explorer=TopExp_Explorer(shape,TopAbs_FACE)
        sphere=BRepAdaptor_Surface(TopoDS.Face_s(explorer.Current())).Sphere()
        self.assertAlmostEqual(sphere.Radius(),r)
        self.assertEqual([sphere.Location().X(),sphere.Location().Y(),sphere.Location().Z()],center['coordinates'])
        result=native_sphere(center,r)
        self.assertTrue(result['closed']);self.assertAlmostEqual(result['volume'],4*math.pi*r**3/3)
        self.assertAlmostEqual(result['area'],4*math.pi*r*r)
        for a,b in zip(result['bounds'],[1.8,-3.2,3.8,2.2,-2.8,4.2]):self.assertAlmostEqual(a,b)
        for p in result['vertices']:self.assertAlmostEqual(math.dist(p,center['coordinates']),r)

    def test_degenerate_or_missing_backend_never_returns_fake_geometry(self):
        for points in [[],[{'coordinates':[0,0,0]}],[{'coordinates':[0,0,0]},{'coordinates':[0,0,0]}],
                       [{'coordinates':[0,0,0]},{'coordinates':[float('nan'),1,0]}]]:
            with self.subTest(points=points),self.assertRaises(ValueError):native_polyline(points)
        for r in [0,-1,float('nan'),float('inf')]:
            with self.subTest(radius=r),self.assertRaises(ValueError):native_sphere({'coordinates':[0,0,0]},r)
        with patch.dict(sys.modules,{'OCP':None}),self.assertRaises(BackendUnavailable):native_sphere({'coordinates':[0,0,0]},.08)
        with patch.dict(sys.modules,{'OCP':None}),self.assertRaises(BackendUnavailable):native_polyline([{'coordinates':[0,0,0]},{'coordinates':[1,0,0]}])


class LegacyB2CompatibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.workspace=authored_workspace(LIBRARY,MODEL)
    def changed(self,**parameters):
        w=self.workspace
        for name,expression in parameters.items():w=edit_configuration(LIBRARY,dict(source_path=MODEL,source=w['source'],parameter=name,expression=expression))
        return w

    def test_nominal_pattern_three_native_curves_and_seventeen_native_joints(self):
        w=self.workspace;self.assertFalse(w['warnings']);self.assertFalse(w['compilation_error'])
        values=w['wireframe']['port_results']['realize_truss']
        self.assertEqual(set(values),{'beams','joints','jointCenters'})
        self.assertEqual((len(values['beams']),len(values['joints']),len(values['jointCenters'])),(3,17,17))
        self.assertEqual(len(w['wireframe']['meshes']),17);self.assertEqual(len(w['wireframe']['curves']),3)
        expected=[[i*.5,0,2 if i%2 else 0] for i in range(17)]
        self.assertEqual([p['coordinates'] for p in values['jointCenters']],expected)
        for curve,points in zip(values['beams'],[expected[::2],expected[1::2],expected]):
            self.assertEqual([p['coordinates'] for p in curve['points']],points)
            self.assertIn('Open CASCADE',curve['backend']);self.assertEqual(curve['segment_count'],len(points)-1)
        self.assertAlmostEqual(values['beams'][0]['length'],8);self.assertAlmostEqual(values['beams'][1]['length'],7)
        self.assertAlmostEqual(values['beams'][2]['length'],16*math.hypot(.5,2))
        self.assertEqual(sum(b['segment_count'] for b in values['beams']),31)
        for i,solid in enumerate(values['joints']):
            self.assertEqual(solid['center'],expected[i]);self.assertAlmostEqual(solid['radius'],.08)
            self.assertTrue(solid['closed']);self.assertAlmostEqual(solid['volume'],4*math.pi*.08**3/3)

    def test_count_changes_preserve_topology_and_stable_public_joint_ids(self):
        for runs in [2,3,11,64]:
            with self.subTest(runs=runs):
                w=self.changed(runCount=str(runs));self.assertFalse(w['warnings'])
                v=w['wireframe']['port_results']['realize_truss'];centers=[p['coordinates'] for p in v['jointCenters']]
                self.assertEqual(len(v['joints']),2*runs+1)
                self.assertEqual([len(b['points']) for b in v['beams']],[runs+1,runs,2*runs+1])
                self.assertEqual(centers[0],[0,0,0]);self.assertEqual(centers[-1],[8,0,0])
                edges=[]
                for b in v['beams']:
                    points=[tuple(p['coordinates']) for p in b['points']]
                    edges.extend(tuple(sorted((a,c))) for a,c in zip(points,points[1:]))
                self.assertEqual(len(edges),4*runs-1);self.assertEqual(len(set(edges)),len(edges))
                self.assertEqual(v['joints'][4]['id'],self.workspace['wireframe']['port_results']['realize_truss']['joints'][4]['id'])
                self.assertEqual([p[2] for p in centers],[2 if i%2 else 0 for i in range(2*runs+1)])
                self.assertEqual(len(w['wireframe']['meshes']),2*runs+1)

    def test_dimensions_radius_and_reusable_origin_are_real_inputs(self):
        w=self.changed(length='12 m',height='3 m',jointRadius='0.12 m')
        v=w['wireframe']['port_results']['realize_truss']
        self.assertEqual(v['jointCenters'][1]['coordinates'],[.75,0,3])
        self.assertAlmostEqual(v['joints'][1]['volume'],4*math.pi*.12**3/3)
        source=self.workspace['source'].replace('length = configuration.length;', 'originX = 1 m; originY = 4 m; originZ = -2 m; length = configuration.length;')
        shifted=authored_workspace(LIBRARY,MODEL,source)
        self.assertEqual(shifted['wireframe']['meshes'][0]['center'],[1,4,-2])
        for name,value in [('runCount','1'),('runCount','2.5'),('runCount','65'),('jointRadius','0 m'),('height','0 m'),('length','90 deg')]:
            with self.subTest(name=name,value=value),self.assertRaises(ValueError):self.changed(**{name:value})

    def test_joint_six_and_beam_provenance_reach_actual_mt_declarations(self):
        w=self.workspace;joint=w['wireframe']['meshes'][6];p=joint['provenance']
        self.assertEqual(p['generated_index'],6);self.assertEqual(p['output_port'],'joints')
        self.assertEqual(p['source_item']['coordinates'],[3,0,0])
        self.assertEqual(p['authored_at']['source_path'],'Standard Library/Geometry/06Solids/SpheresAtPoints.mt')
        self.assertIn('.jointSpheres.each_center[6].sphere',p['instance_path'])
        self.assertIn(TRUSS,[c['source_path'] for c in p['mt_call_chain']])
        self.assertIn(joint['id'],w['source_map']);self.assertTrue(p['mt_call_chain'])
        for beam in w['wireframe']['curves']:
            self.assertEqual(beam['provenance']['authored_at']['source_path'],TRUSS)
            self.assertTrue(all(beam['point_order']));self.assertIn(beam['id'],w['source_map'])
        self.assertEqual([p['type'] for p in next(i for i in w['port_graph']['instances'] if i['id']=='realize_truss')['outputs']],['List<Curve>','List<Solid>','List<Point>'])

    def test_mt_only_pattern_radius_and_binding_edits_change_native_geometry(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-tmp') as folder:
            library=Path(folder)/'model_library';shutil.copytree(LIBRARY,library)
            before=authored_workspace(library,TRUSS)
            source=before['source'].replace('dz = inputs.height;', 'dz = inputs.height * 2;').replace('radius = inputs.jointRadius;', 'radius = inputs.jointRadius * 2;')
            save_source(library,TRUSS,source,before['content_hash'])
            native=authored_workspace(library,MODEL)['wireframe'];self.assertEqual(native['meshes'][1]['center'],[.5,0,4])
            self.assertAlmostEqual(native['meshes'][1]['volume'],8*self.workspace['wireframe']['meshes'][1]['volume'])
            w=authored_workspace(library,TRUSS)
            edit=edit_module(library,dict(source_path=TRUSS,source=w['source'],scope='algorithm',symbol='topBeam',bindings={'points':'web.results'}))
            save_source(library,TRUSS,edit['source'],w['content_hash'])
            result=authored_workspace(library,MODEL)['wireframe']['port_results']['realize_truss']
            self.assertAlmostEqual(result['beams'][1]['length'],result['beams'][2]['length'])

    def test_draft_preview_save_reopen_and_conflict_check(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-tmp') as folder:
            library=Path(folder)/'model_library';shutil.copytree(LIBRARY,library)
            before=authored_workspace(library,MODEL)
            draft=edit_configuration(library,dict(source_path=MODEL,source=before['source'],parameter='runCount',expression='11'))
            # Match the compact source-only request used by 3D, not a duplicate mesh payload.
            preview=evaluate_library_workspace(library,dict(source_path=MODEL,source=draft['source']))
            self.assertEqual(len(preview['wireframe']['meshes']),23)
            self.assertEqual(len(authored_workspace(library,MODEL)['wireframe']['meshes']),17)
            save_source(library,MODEL,draft['source'],before['content_hash'])
            again=authored_workspace(library,MODEL);self.assertEqual(again['wireframe'],draft['wireframe'])
            self.assertEqual(again['port_graph'],draft['port_graph'])
            with self.assertRaisesRegex(ValueError,'changed on disk'):save_source(library,MODEL,before['source'],before['content_hash'])

    def test_beam_and_joint_outputs_are_directly_connectable_and_roundtrip(self):
        source=self.workspace['source'].replace('    };\n  }','''    };
    module Collections.CountItems<Curve> beamCount { items = geometry.truss.beams; };
    module Collections.CountItems<Solid> jointCount { items = geometry.truss.joints; };
  }''')
        w=authored_workspace(LIBRARY,MODEL,source);self.assertFalse(w['warnings']);self.assertFalse(w['compilation_error'])
        self.assertEqual(w['wireframe']['port_results']['realize_beam_count']['count'],3)
        self.assertEqual(w['wireframe']['port_results']['realize_joint_count']['count'],17)
        source2=source.replace('items = geometry.truss.beams','items = geometry.truss.joints')
        self.assertTrue(authored_workspace(LIBRARY,MODEL,source2)['compilation_error'])

    def test_payload_trace_and_originals_remain_honest(self):
        w=self.workspace
        self.assertNotIn('vertices',w['wireframe']['port_results']['realize_truss']['joints'][0])
        trace=next(c for c in w['wireframe']['program_trace'] if c['instance_path']=='realize_truss')
        self.assertNotIn('vertices',trace['outputs']['joints'][0]);self.assertGreater(trace['outputs']['joints'][0]['preview_triangle_count'],0)
        paths=list((LIBRARY/'User Library/B2SimpleTruss').rglob('*.mt'))
        self.assertEqual(sum(sum(s['kind']=='module' for s in body_statements(parse_descriptor(p.read_text(encoding='utf-8'))['body'])) for p in paths),12)
        for row in json.loads((ROOT/'tests/benchmarks/revisit_baselines.json').read_text())['comparisons']:
            self.assertEqual(hashlib.sha256((LIBRARY/row['original_source_path']).read_bytes()).hexdigest(),row.get('archived_source_sha256',row['original_source_sha256']))
        with patch('geometry_curves_solids.backend',side_effect=BackendUnavailable('Open CASCADE unavailable for test')):
            failed=authored_workspace(LIBRARY,MODEL)
        self.assertTrue(failed['warnings']);self.assertFalse(failed.get('wireframe',{}).get('meshes'))

    def test_divider_uses_mt_interpolation_for_non_axis_aligned_line(self):
        from kg2_methods import compile_catalog
        from mt_composites import method_class
        from mt_compute import ComputeRuntime,wrap,plain
        baseline={'startPoint':{'coordinates':[1,2,3]},'endPoint':{'coordinates':[5,8,11]}}
        catalog=compile_catalog(LIBRARY)
        value=plain(ComputeRuntime(catalog).call(method_class(catalog,'Geometry.Curves.DivideLine'),
            {'baseline':wrap(baseline,'Line'),'divisions':wrap(2,'Integer')},'proof'))
        self.assertEqual(value['parameters'],[0,.5,1]);self.assertEqual([p['coordinates'] for p in value['points']],[[1,2,3],[3,5,7],[5,8,11]])

    def test_knowledge_records_actual_modules_and_explicit_list_outputs(self):
        from mt_knowledge import KnowledgeIndex
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-tmp') as folder:
            library=Path(folder)/'model_library';library.mkdir()
            index=KnowledgeIndex(library);index.initialize();shutil.copytree(LIBRARY,library,dirs_exist_ok=True);index.register_project('B2SimpleTruss')
            graph=index.graph('B2SimpleTruss',TRUSS)
            self.assertEqual(graph['revision']['index_status'],'Complete',graph['revision']['diagnostic_text'])
            self.assertTrue(any(n['construction_name']=='Geometry.Solids.SpheresAtPoints' and n['definition_scope']=='standard' for n in graph['nodes']))
            symbols={n['element_id']:n['symbol_path'] for n in graph['nodes']}
            connection=next(b for b in graph['bindings'] if symbols[b['target_element_id']]=='algorithm.upper' and b['target_slot']=='points')
            self.assertEqual(connection['resolution_status'],'Resolved')
            self.assertEqual(symbols[connection['source_element_id']],'algorithm.alternating')
            self.assertEqual(connection['source_path'],'unmatched')
            shared=index.graph('B2SimpleTruss','Standard Library/Geometry/06Solids/SpheresAtPoints.mt')
            self.assertTrue(any(n['construction_name']=='Geometry.Solids.Sphere' for n in shared['nodes']))
            self.assertTrue(any(n['mt_type']=='List<Solid>' and n['direction']=='Output' for n in graph['nodes']))

    def test_node_layout_edit_roundtrips_with_compact_authored_geometry(self):
        w=self.workspace;geometry=copy.deepcopy(w['geometry']);geometry.pop('wireframe',None)
        payload=dict(source_path=MODEL,source=w['source'],geometry=geometry,recipe=w['recipe'],node_positions={'geometry_truss':{'x':400,'y':160}})
        self.assertLess(len(json.dumps(payload)),10000)
        projected=project_source(LIBRARY,payload)
        self.assertEqual(projected['wireframe'],w['wireframe'])
        self.assertIn('place geometry_truss x 400 y 160;',projected['source'])
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-tmp') as folder:
            library=Path(folder)/'model_library';shutil.copytree(LIBRARY,library)
            save_source(library,MODEL,projected['source'],w['content_hash'])
            self.assertEqual(authored_workspace(library,MODEL)['layout_positions']['geometry_truss'],{'x':400.0,'y':160.0})

    def test_http_configuration_source_preview_save_and_reopen(self):
        import threading
        from http.server import ThreadingHTTPServer
        from urllib.request import Request,urlopen
        from urllib.parse import quote
        from studio_server import StudioHandler
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-tmp') as folder:
            library=Path(folder)/'model_library';shutil.copytree(LIBRARY,library)
            class Handler(StudioHandler):
                library_root=library
                def log_message(self,*args):pass
            server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            def request(route,payload=None):
                data=json.dumps(payload).encode() if payload is not None else None
                with urlopen(Request('http://127.0.0.1:'+str(server.server_port)+route,data=data,headers={'Content-Type':'application/json'}),timeout=30) as response:return json.load(response)
            try:
                route='/api/library/workspace?path='+quote(MODEL);before=request(route)
                draft=request('/api/library/configuration',dict(source_path=MODEL,source=before['source'],parameter='runCount',expression='11'))
                payload=dict(source_path=MODEL,source=draft['source']);self.assertLess(len(json.dumps(payload)),5000)
                self.assertEqual(len(request('/api/library/evaluate',payload)['wireframe']['meshes']),23)
                self.assertEqual(len(request(route)['wireframe']['meshes']),17)
                request('/api/library/save',dict(source_path=MODEL,source=draft['source'],content_hash=before['content_hash']))
                self.assertEqual(request(route)['wireframe'],draft['wireframe'])
            finally:server.shutdown();server.server_close();thread.join(timeout=2)

if __name__=='__main__':unittest.main()
