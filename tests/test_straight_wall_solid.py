"""MT2: independent MT modelling, actual native solid and source/UI contracts."""
from collections import Counter
import copy, hashlib, json, math, shutil, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from geometry_extrusion import closed_polygon, extrude_polygon, extrusion_shape
from geometry_backend import BackendUnavailable
from mt_collection_components import body_statements
from mt_descriptor import parse_descriptor
from studio_configuration import edit_configuration
from studio_body_editing import edit_module
from studio_source_editing import authored_workspace, project_source, save_source
from studio_library_workspace import evaluate_library_workspace
from tests.test_ribframe_collections import edge_keys

ROOT=Path(__file__).resolve().parents[1];LIBRARY=ROOT/'model_library'
MODEL='User Library/old/StraightWallSolid/StraightWallSolid.mt'
WALL='User Library/old/StraightWallSolid/library/Wall.mt'
FOOTPRINT='User Library/old/StraightWallSolid/library/Footprint.mt'
ORIGINAL='User Library/old/DescriptorReview/StraightWall.mt'

def point(*coordinates):return {'coordinates':list(coordinates)}
def polygon(coordinates):return closed_polygon([point(*p) for p in coordinates])
XY={'origin':[0,0,0],'normal':[0,0,1]}


class ExtrusionKernelTests(unittest.TestCase):
    def test_generic_triangle_concave_polygon_oblique_normal_and_negative_distance(self):
        triangle=polygon([(0,0,0),(2,0,0),(0,3,0)])
        self.assertAlmostEqual(extrude_polygon(triangle,XY,4)['volume'],12)
        self.assertAlmostEqual(extrude_polygon(triangle,XY,-4)['volume'],12)
        self.assertEqual(extrude_polygon(triangle,XY,-4)['bounds'],[0,0,-4,2,3,0])
        concave=polygon([(0,0,0),(2,0,0),(2,1,0),(1,1,0),(1,2,0),(0,2,0)])
        self.assertAlmostEqual(extrude_polygon(concave,XY,3)['volume'],9)
        tilted=polygon([(0,0,0),(2,0,0),(2,1,1),(0,1,1)])
        mesh=extrude_polygon(tilted,{'origin':[0,0,0],'normal':[0,-1,1]},2)
        self.assertAlmostEqual(mesh['volume'],4*math.sqrt(2))

    def test_invalid_boundaries_planes_and_distances_fail_without_fake_result(self):
        for points in [[(0,0,0),(1,0,0)],[(0,0,0),(1,0,0),(2,0,0)],
                       [(0,0,0),(1,0,0),(1,0,0),(0,1,0)],
                       [(0,0,0),(1,0,0),(1,1,1),(0,1,0)],
                       [(0,0,0),(1,1,0),(0,1,0),(1,0,0)],
                       [(0,0,0),(1,0,0),(0,1,0),(0,0,0)]]:
            with self.subTest(points=points),self.assertRaises(ValueError):polygon(points)
        p=polygon([(0,0,0),(1,0,0),(0,1,0)])
        for plane,distance in [(XY,0),(XY,float('nan')),({'origin':[0,0,1],'normal':[0,0,1]},1),
                               ({'origin':[0,0,0],'normal':[0,0,0]},1)]:
            with self.subTest(plane=plane,distance=distance),self.assertRaises(ValueError):extrude_polygon(p,plane,distance)
        with patch.dict(sys.modules,{'OCP':None}),self.assertRaises(BackendUnavailable):extrude_polygon(p,XY,1)
        with patch.dict(sys.modules,{'OCP':None}),self.assertRaises(BackendUnavailable):closed_polygon(p['points'])


class StraightWallSolidTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.workspace=authored_workspace(LIBRARY,MODEL)

    def changed(self,**parameters):
        w=self.workspace
        for name,text in parameters.items():w=edit_configuration(LIBRARY,dict(source_path=MODEL,source=w['source'],parameter=name,expression=text))
        return w

    def test_native_solid_independent_topology_mass_and_triangulation(self):
        from OCP.BRepCheck import BRepCheck_Analyzer
        from OCP.TopAbs import TopAbs_SOLID,TopAbs_SHELL
        from OCP.TopExp import TopExp_Explorer
        from OCP.BRepGProp import BRepGProp
        from OCP.GProp import GProp_GProps
        w=self.workspace;self.assertFalse(w['warnings']);self.assertFalse(w['compilation_error'])
        values=w['wireframe']['port_results']['realize_wall'];self.assertEqual(set(values),{'solid','axis','skeleton','footprint'})
        shape=extrusion_shape(values['footprint'],XY,2)
        self.assertEqual(shape.ShapeType(),TopAbs_SOLID);self.assertTrue(BRepCheck_Analyzer(shape).IsValid())
        shells=TopExp_Explorer(shape,TopAbs_SHELL);self.assertTrue(shells.More());self.assertTrue(shells.Current().Closed())
        props=GProp_GProps();BRepGProp.VolumeProperties_s(shape,props);self.assertAlmostEqual(props.Mass(),2.7)
        mesh=w['wireframe']['meshes'][0]
        self.assertTrue(mesh['closed']);self.assertTrue(mesh['valid']);self.assertEqual(mesh['face_count'],6)
        self.assertAlmostEqual(mesh['volume'],2.7);self.assertAlmostEqual(mesh['area'],23.78)
        for a,b in zip(mesh['bounds'],[0,0,0,5,.27,2]):self.assertAlmostEqual(a,b)
        # Independently integrate the outward-oriented preview triangles.
        signed_volume=0
        for triangle in mesh['triangles']:
            a,b,c=[mesh['vertices'][i] for i in triangle]
            cross=[b[1]*c[2]-b[2]*c[1],b[2]*c[0]-b[0]*c[2],b[0]*c[1]-b[1]*c[0]]
            signed_volume+=sum(a[i]*cross[i] for i in range(3))/6
        self.assertAlmostEqual(signed_volume,2.7)

    def test_original_lines_match_and_axis_is_independent(self):
        old=authored_workspace(LIBRARY,ORIGINAL);new=self.workspace
        self.assertEqual(edge_keys(old['wireframe']),edge_keys(new['wireframe']))
        self.assertEqual(len(new['wireframe']['edges']),13)
        self.assertEqual(len(new['wireframe']['port_results']['realize_wall']['skeleton']),12)
        changed=self.changed(axisLength='8 m')
        self.assertEqual(changed['wireframe']['meshes'],new['wireframe']['meshes'])
        self.assertEqual(changed['wireframe']['port_results']['realize_wall']['axis']['endPoint']['coordinates'],[8,0,0])
        self.assertEqual(changed['wireframe']['port_results']['realize_wall']['skeleton'],new['wireframe']['port_results']['realize_wall']['skeleton'])

    def test_dimensions_and_position_recompute_native_geometry(self):
        w=self.changed(length='6 m',thickness='0.5 m',height='3 m',profileCenterX='10 m',profileCenterY='-2 m')
        mesh=w['wireframe']['meshes'][0];self.assertAlmostEqual(mesh['volume'],9)
        for a,b in zip(mesh['bounds'],[7,-2.25,0,13,-1.75,3]):self.assertAlmostEqual(a,b)
        for name,value in [('height','0 m'),('length','-1 m'),('thickness','90 deg')]:
            with self.subTest(name=name),self.assertRaises(ValueError):self.changed(**{name:value})

    def test_source_provenance_public_ports_and_actual_graph(self):
        w=self.workspace;self.assertEqual(len(w['recipe']['methods']),1)
        ports=w['port_graph']['instances'][0]['outputs']
        self.assertEqual([p['type'] for p in ports],['Solid','Line','List<Line>','ClosedProfile'])
        self.assertTrue(all(p['status']=='bound' and p['evaluation_status']=='valid' for p in ports))
        mesh=w['wireframe']['meshes'][0];self.assertIn(mesh['id'],w['source_map'])
        self.assertEqual(mesh['provenance']['authored_at']['source_path'],WALL)
        self.assertTrue(mesh['provenance']['mt_call_chain'])
        helper=authored_workspace(LIBRARY,WALL)
        self.assertEqual({n['class_name'] for n in helper['body_graph']['nodes'] if n['kind']=='Module'},
          {'old.StraightWallSolid.library.Footprint','Geometry.Solids.ExtrudeClosedProfile','Geometry.Curves.LineAlongX','Geometry.Assembly.PrismaticSkeleton'})
        self.assertFalse(any(n['kind']=='Loop' for n in helper['body_graph']['nodes']))
        self.assertTrue(any(e['source_port']=='profile' and e['target_port']=='profile' for e in helper['body_graph']['edges']))

    def test_source_only_changes_drive_solid_and_graph_edits_roundtrip(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-tmp') as folder:
            library=Path(folder)/'model_library';shutil.copytree(LIBRARY,library)
            before=authored_workspace(library,WALL)
            draft=edit_module(library,dict(source_path=WALL,source=before['source'],scope='geometry',symbol='body',
                bindings={'profile':'geometry.footprint.profile','plane':'geometry.footprint.plane','distance':'inputs.height * 2'}))
            self.assertIn('distance = inputs.height * 2;',draft['source'])
            self.assertAlmostEqual(authored_workspace(library,MODEL)['wireframe']['meshes'][0]['volume'],2.7)
            save_source(library,WALL,draft['source'],before['content_hash'])
            after=authored_workspace(library,MODEL)
            self.assertAlmostEqual(after['wireframe']['meshes'][0]['volume'],5.4)
            self.assertEqual(after['wireframe']['port_results']['realize_wall']['skeleton'],self.workspace['wireframe']['port_results']['realize_wall']['skeleton'])
            footprint=authored_workspace(library,FOOTPRINT)
            # Turn the rectangle into a trapezoid solely in MT source.
            source=footprint['source'].replace('p2 { x = right;', 'p2 { x = right - 1 m;')
            save_source(library,FOOTPRINT,source,footprint['content_hash'])
            self.assertAlmostEqual(authored_workspace(library,MODEL)['wireframe']['meshes'][0]['volume'],4.86)

    def test_configuration_draft_preview_save_and_reopen(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-tmp') as folder:
            library=Path(folder)/'model_library';shutil.copytree(LIBRARY,library)
            before=authored_workspace(library,MODEL)
            draft=edit_configuration(library,dict(source_path=MODEL,source=before['source'],parameter='height',expression='3 m'))
            preview=evaluate_library_workspace(library,dict(source_path=MODEL,source=draft['source'],geometry=draft['geometry'],recipe=draft['recipe']))
            self.assertAlmostEqual(preview['wireframe']['meshes'][0]['volume'],4.05)
            self.assertAlmostEqual(authored_workspace(library,MODEL)['wireframe']['meshes'][0]['volume'],2.7)
            save_source(library,MODEL,draft['source'],before['content_hash'])
            again=authored_workspace(library,MODEL);self.assertEqual(again['wireframe'],draft['wireframe'])
            self.assertEqual(again['port_graph'],draft['port_graph'])

    def test_originals_unchanged_and_helpers_counted(self):
        for row in json.loads((ROOT/'tests/benchmarks/revisit_baselines.json').read_text())['comparisons']:
            self.assertEqual(hashlib.sha256((LIBRARY/row['original_source_path']).read_bytes()).hexdigest(),row.get('archived_source_sha256',row['original_source_sha256']))
        paths=list((LIBRARY/'User Library/old/StraightWallSolid').rglob('*.mt'))
        self.assertEqual(len(paths),3)
        self.assertEqual(sum(sum(s['kind']=='module' for s in body_statements(parse_descriptor(p.read_text(encoding='utf-8'))['body'])) for p in paths),11)
        self.assertFalse(any('DescriptorReview.' in p.read_text(encoding='utf-8') for p in paths))

    def test_missing_backend_reports_failure_and_has_no_solid_preview(self):
        with patch('geometry_extrusion.backend',side_effect=BackendUnavailable('Open CASCADE unavailable for test')):
            w=authored_workspace(LIBRARY,MODEL)
        self.assertTrue(any('unavailable' in message.lower() for message in w['warnings']))
        self.assertFalse(w['wireframe'].get('meshes'))
        self.assertNotIn('realize_wall',w['wireframe'].get('port_results',{}))

    def test_archive_visualization_keeps_actual_native_operations_and_modules(self):
        from mt_knowledge import KnowledgeIndex
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-tmp') as folder:
            library=Path(folder)/'model_library';library.mkdir()
            index=KnowledgeIndex(library);index.initialize()
            shutil.copytree(LIBRARY,library,dirs_exist_ok=True)
            graph=index.visualization_graph(WALL)
            self.assertEqual(graph['revision']['index_status'],'Complete',graph['revision']['diagnostic_text'])
            body=next(n for n in graph['nodes'] if n['symbol_path']=='geometry.body')
            self.assertEqual(body['construction_name'],'Geometry.Solids.ExtrudeClosedProfile')
            self.assertEqual(body['definition_scope'],'standard')
            native=index.visualization_graph('Standard Library/Geometry/06Solids/ExtrudeClosedProfile.mt')
            self.assertTrue(any(n['operation_name']=='extrudeClosedProfile' and n['execution_support']=='BackendRequired' for n in native['nodes']))

    def test_explicit_geometry_value_ports_connect_across_root_nodes_and_roundtrip(self):
        source='''MT StraightWallSolid { descriptor { usage Instance; } geometry {
          frame CoordinateFrame localFrame { translation [0 m,0 m,0 m]; rotation [0,0,0,1]; scale [1,1,1]; }
          module old.StraightWallSolid.library.Footprint footprint { length=2 m; thickness=1 m; profileCenterX=1 m; profileCenterY=0.5 m; };
          module Geometry.Solids.ExtrudeClosedProfile extrusion { profile=geometry.footprint.profile; plane=geometry.footprint.plane; distance=3 m; };
        } }'''
        w=authored_workspace(LIBRARY,MODEL,source)
        self.assertFalse(w['compilation_error']);self.assertFalse(w['warnings'])
        self.assertAlmostEqual(w['wireframe']['meshes'][0]['volume'],6)
        self.assertEqual({(e['source']['port_id'],e['target']['port_id']) for e in w['port_graph']['connections']},{('profile','profile'),('plane','plane')})
        recipe=copy.deepcopy(w['recipe']);next(m for m in recipe['methods'] if m['id']=='realize_extrusion')['values']['distance']='4.0'
        edited=project_source(LIBRARY,dict(source_path=MODEL,source=source,geometry=w['geometry'],recipe=recipe))
        self.assertIn('profile = geometry.footprint.profile;',edited['source'])
        self.assertIn('plane = geometry.footprint.plane;',edited['source'])
        self.assertFalse(edited['warnings']);self.assertAlmostEqual(edited['wireframe']['meshes'][0]['volume'],8)
        invalid=authored_workspace(LIBRARY,MODEL,source.replace('profile=geometry.footprint.profile','profile=geometry.footprint.plane'))
        self.assertIn('Plane cannot bind to ClosedProfile',invalid['compilation_error'])

if __name__=='__main__':unittest.main()
