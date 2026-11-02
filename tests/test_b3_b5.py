"""Independent native geometry and MT/source/graph evidence for B3, B4 and B5."""
import copy
import math
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from kg2_methods import compile_catalog,parse_mt
from mt_composites import method_class
from mt_compute import ComputeRuntime,plain,wrap
from mt_port_types import port_type
from mt_descriptor import parse_descriptor
from studio_source_editing import authored_workspace,save_source
from studio_configuration import edit_configuration
from studio_body_editing import edit_module

ROOT=Path(__file__).resolve().parents[1];LIBRARY=ROOT/'model_library'
PATHS={k:f'User Library/{name}/{name}.mt' for k,name in [('B3','B3SlopedRoof'),('B4','B4DiagonalPanels'),('B5','B5WovenCurves')]}


class StructuredCollectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.catalog=compile_catalog(LIBRARY)

    def call(self,name,**values):
        method=method_class(self.catalog,name);types={p['name']:p['type'] for p in method['method_signature']['value_inputs']}
        return plain(ComputeRuntime(self.catalog).call(method,{n:wrap(v,types[n]) for n,v in values.items()},'proof'))

    def test_nested_lists_transpose_empty_ragged_and_exact_type_contracts(self):
        rows=[[100*r+c for c in range(17)] for r in range(5)]
        flipped=self.call('Collections.Lists.Transpose<Integer>',rows=rows)['columns']
        self.assertEqual(flipped,[[100*r+c for r in range(5)] for c in range(17)])
        self.assertEqual(self.call('Collections.Lists.Transpose<Integer>',rows=flipped)['columns'],rows)
        for value in [[],[[],[]]]:self.assertEqual(self.call('Collections.Lists.Transpose<Integer>',rows=value),{'columns':[]})
        with self.assertRaisesRegex(ValueError,'check failed'):self.call('Collections.Lists.Transpose<Integer>',rows=[[1],[2,3]])
        self.assertEqual(self.call('Collections.Lists.Flatten<Integer>',rows=[[3,1],[],[3]]),{'items':[3,1,3]})
        self.assertEqual(port_type('List<List<Point>>')['rank'],2)
        self.assertEqual(port_type('List<List<List<Real>>>')['leaf_type'],'Real')
        with self.assertRaises(ValueError):port_type('List<List<List<List<List<Point>>>>>')
        with self.assertRaises(ValueError):self.call('Collections.Lists.Transpose<Integer>',rows=[1,2])

    def test_relative_pairs_exclude_boundaries_without_wrapping_or_repeat_last(self):
        grid=[[0,1,2],[10,11,12]]
        forward=self.call('Collections.Grids.RelativePairs<Integer>',grid=grid)
        self.assertEqual(forward,{'first':[0,1],'second':[11,12],'addresses':[[0,0],[0,1]],'neighborAddresses':[[1,1],[1,2]]})
        reverse=self.call('Collections.Grids.RelativePairs<Integer>',grid=grid,rowOffset=-1,columnOffset=-1)
        self.assertEqual(reverse['first'],[11,12]);self.assertEqual(reverse['second'],[0,1])
        self.assertEqual(self.call('Collections.Grids.RelativePairs<Integer>',grid=grid,rowOffset=8)['first'],[])


class NativeSurfaceCurveTests(unittest.TestCase):
    def test_triangle_is_a_native_face_with_independent_area_and_bounds(self):
        from geometry_surfaces_curves import planar_surface
        from geometry_extrusion import polygon_face
        from OCP.TopAbs import TopAbs_FACE
        coords=[(0,0,0),(1,1,0),(1,1,.25)]
        shape=polygon_face(tuple(coords));self.assertEqual(shape.ShapeType(),TopAbs_FACE)
        result=planar_surface({'points':[{'coordinates':list(p)} for p in coords]})
        self.assertTrue(result['valid']);self.assertFalse(result['closed']);self.assertEqual(result['face_count'],1)
        self.assertAlmostEqual(result['area'],math.sqrt(2)*.25/2)
        for a,b in zip(result['bounds'],[0,0,0,1,1,.25]):self.assertAlmostEqual(a,b,places=6)
        with self.assertRaises(ValueError):planar_surface({'points':[{'coordinates':[i,0,0]} for i in range(3)]})
        with patch.dict('sys.modules',{'OCP':None}),self.assertRaises(ValueError):planar_surface({'points':[{'coordinates':list(p)} for p in coords]})

    def test_native_interpolation_visits_every_point_and_is_not_a_polyline(self):
        from geometry_surfaces_curves import interpolated_curve,interpolation_geometry
        from OCP.GeomAPI import GeomAPI_ProjectPointOnCurve
        from OCP.gp import gp_Pnt
        points=[{'coordinates':p} for p in [[0,0,0],[1,0,1],[2,0,-1],[3,0,1],[4,0,0]]]
        value=interpolated_curve(points);self.assertEqual(value['kind'],'interpolated B-spline')
        self.assertGreater(value['degree'],1);self.assertLess(value['interpolation_error'],1e-6)
        curve=interpolation_geometry(tuple(tuple(p['coordinates']) for p in points))
        for point in points:self.assertLess(GeomAPI_ProjectPointOnCurve(gp_Pnt(*point['coordinates']),curve).LowerDistance(),1e-6)
        self.assertGreater(len(value['samples']),len(points))
        self.assertGreater(value['length'],sum(math.dist(a['coordinates'],b['coordinates']) for a,b in zip(points,points[1:])))
        for bad in [[],[points[0]],[points[0],points[0]]]:
            with self.assertRaises(ValueError):interpolated_curve(bad)
        with patch.dict('sys.modules',{'OCP':None}),self.assertRaises(ValueError):interpolated_curve(points)

    def test_patch_sampling_uses_native_derivatives_on_tilted_and_curved_faces(self):
        from geometry_surfaces_curves import bilinear_surface,sample_patch
        for twist in [0,1.6]:
            corners=[{'coordinates':p} for p in [[0,0,0],[6,0,1.2],[0,8,.8],[6,8,2+twist]]]
            surface=bilinear_surface(*corners);self.assertTrue(surface['valid'])
            u,v=.37,.61;sample=sample_patch(surface,u,v)
            self.assertEqual(sample['point']['coordinates'][:2],[6*u,8*v])
            self.assertAlmostEqual(sample['point']['coordinates'][2],1.2*u+.8*v+twist*u*v)
            du=[6,0,1.2+twist*v];dv=[0,8,.8+twist*u]
            n=[du[1]*dv[2]-du[2]*dv[1],du[2]*dv[0]-du[0]*dv[2],du[0]*dv[1]-du[1]*dv[0]]
            scale=math.sqrt(sum(x*x for x in n))
            for a,b in zip(sample['normal'],[x/scale for x in n]):self.assertAlmostEqual(a,b,places=10)
            self.assertNotEqual(sample['normal'],[0,0,1])
            if twist:self.assertNotEqual(sample_patch(surface,0,0)['normal'],sample_patch(surface,1,1)['normal'])
            with self.assertRaises(ValueError):sample_patch(surface,-.01,.5)


class B3B5ProjectTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.workspaces={k:authored_workspace(LIBRARY,p) for k,p in PATHS.items()}

    def changed(self,key,**parameters):
        w=self.workspaces[key]
        for name,value in parameters.items():w=edit_configuration(LIBRARY,{'source_path':PATHS[key],'source':w['source'],'parameter':name,'expression':value})
        self.assertFalse(w.get('compilation_error'));self.assertFalse(w.get('evaluation_error'));self.assertFalse(w['warnings'])
        return w

    def values(self,w):return w['wireframe']['port_results']['make_output']

    def test_b3_reuses_actual_truss_and_preserves_rows_columns_neighbor_order(self):
        w=self.workspaces['B3'];self.assertFalse(w['warnings']);values=self.values(w)
        self.assertEqual((len(values['trussBeams']),len(values['trussBeams'][0])),(5,3))
        self.assertEqual((len(values['jointRows']),len(values['jointRows'][0])),(5,17))
        self.assertEqual((len(values['jointColumns']),len(values['jointColumns'][0])),(17,5))
        self.assertEqual((len(values['jointSolids']),len(values['jointSolids'][0])),(5,17))
        self.assertEqual((len(values['beams']),len(values['joints']),len(values['crossBeams'])),(15,85,17))
        for t,row in enumerate(values['jointRows']):
            for j,point in enumerate(row):
                self.assertEqual(point['coordinates'],[j*.5,t*2,2+t*.25 if j%2 else 0])
                self.assertEqual(point['geometry_id'],values['jointColumns'][j][t]['geometry_id'])
        self.assertEqual(w['wireframe']['meshes'][23]['provenance']['collection_path'],[1,6])
        self.assertEqual(len(w['wireframe']['points']),85)
        for j,curve in enumerate(values['crossBeams']):
            self.assertEqual([p['coordinates'] for p in curve['points']],[row[j]['coordinates'] for row in values['jointRows']])
        trace=w['wireframe']['program_trace'];calls=[t for t in trace if t['source_path']=='User Library/B2SimpleTruss/library/Truss.mt']
        self.assertEqual(len(calls),5)
        self.assertTrue(all('each_trussIndex[' in t['instance_path'] for t in calls))

    def test_b3_count_height_law_and_spacing_changes_rebuild_correct_links(self):
        for count,runs in [(2,2),(3,3),(6,4)]:
            w=self.changed('B3',trussCount=str(count),runCount=str(runs),spacing='1.5 m',heightStep='0.5 m')
            values=self.values(w);self.assertEqual(len(values['crossBeams']),2*runs+1)
            self.assertEqual(len(values['joints']),count*(2*runs+1))
            self.assertTrue(all(len(c['points'])==count for c in values['crossBeams']))
            self.assertEqual(values['jointRows'][-1][1]['coordinates'][1:],[1.5*(count-1),2+.5*(count-1)])
            self.assertEqual(values['jointSolids'][1][2]['id'],self.values(self.workspaces['B3'])['jointSolids'][1][2]['id'])

    def test_b4_matches_diagonal_blueprint_and_has_twelve_native_faces(self):
        w=self.workspaces['B4'];self.assertFalse(w['warnings']);values=self.values(w)
        expected=[[r,c] for r in range(3) for c in range(4)]
        self.assertEqual(values['addresses'],expected)
        self.assertEqual(values['neighborAddresses'],[[r+1,c+1] for r,c in expected])
        self.assertEqual(len(w['wireframe']['meshes']),12)
        for (r,c),panel,mesh in zip(expected,values['panels'],w['wireframe']['meshes']):
            self.assertTrue(mesh['valid']);self.assertAlmostEqual(mesh['area'],math.sqrt(2)*.25/2)
            self.assertEqual([p['coordinates'] for p in panel['points']],[[r,c,0],[r+1,c+1,0],[r+1,c+1,.25]])
            self.assertEqual(mesh['provenance']['source_item'],[r,c])
            self.assertEqual(len(mesh['provenance']['source_points']),3)
            self.assertTrue(all(p['geometry_id'] for p in mesh['provenance']['source_points']))

    def test_b4_asymmetric_minimum_grid_offset_and_degenerate_inputs(self):
        for rows,columns,offset in [(2,2,'.5 m'),(5,3,'-.25 m')]:
            w=self.changed('B4',rows=str(rows),columns=str(columns),offset=offset);v=self.values(w)
            self.assertEqual(len(v['panels']),(rows-1)*(columns-1))
            self.assertEqual(len(set(tuple(a) for a in v['addresses'])),len(v['panels']))
        with self.assertRaises(ValueError):
            edit_configuration(LIBRARY,{'source_path':PATHS['B4'],'source':self.workspaces['B4']['source'],'parameter':'offset','expression':'0 m'})
        bad=authored_workspace(LIBRARY,PATHS['B4'],self.workspaces['B4']['source'].replace('parameter Length offset default 0.25 m;','parameter Length offset default 0 m;'))
        self.assertTrue(bad.get('evaluation_error'));self.assertFalse(bad.get('wireframe',{}).get('meshes'))

    def test_b5_native_row_and_column_interpolation_and_opposite_phases(self):
        for parameters in [{},{'rows':'5','columns':'6','riseX':'1.2 m','riseY':'0.8 m','twist':'1.6 m'},{'rows':'2','columns':'3'}]:
            w=self.changed('B5',**parameters);v=self.values(w)
            rows=len(v['samplePoints']);columns=len(v['samplePoints'][0])
            self.assertEqual((len(v['rowCurves']),len(v['columnCurves'])),(rows,columns))
            for r in range(rows):
                for c in range(columns):
                    base=v['samplePoints'][r][c]['coordinates'];normal=v['sampleNormals'][r][c];sign=1 if (r+c)%2==0 else -1
                    for a,b in zip(v['rowCurves'][r]['points'][c]['coordinates'],[x+sign*.1*n for x,n in zip(base,normal)]):self.assertAlmostEqual(a,b)
                    for a,b in zip(v['columnCurves'][c]['points'][r]['coordinates'],[x-sign*.1*n for x,n in zip(base,normal)]):self.assertAlmostEqual(a,b)
            self.assertTrue(all(c['interpolation_error']<1e-6 for c in [*v['rowCurves'],*v['columnCurves']]))
            self.assertTrue(all(len(c['points'])>max(rows,columns) for c in w['wireframe']['curves']))
        flipped=self.values(self.changed('B5',phase='1'))
        nominal=self.values(self.workspaces['B5'])
        self.assertEqual(flipped['rowCurves'][0]['points'][0]['coordinates'],nominal['columnCurves'][0]['points'][0]['coordinates'])

    def test_default_graphs_are_small_real_mts_and_geometry_stays_in_mt(self):
        for key,count in [('B3',3),('B4',3),('B5',5)]:
            w=self.workspaces[key];graph=w['body_graph']
            self.assertEqual(graph['sections'],['algorithm'])
            modules=[n for n in graph['nodes'] if n['kind']=='Module']
            self.assertEqual(len(modules),count)
            self.assertTrue(all((LIBRARY/n['class_source_path']).exists() for n in modules))
            self.assertFalse(any(n['kind'] in {'Loop','Expression'} for n in graph['nodes']))
            self.assertEqual(len({c['label'] for c in w['wireframe']['curves']}),len(w['wireframe']['curves']))
        source=(LIBRARY/'Standard Library/Geometry/02Points/WeaveGrid.mt').read_text(encoding='utf8')
        self.assertIn('row + column + inputs.phase',source)
        self.assertIn('first.distance = sign * inputs.offset;',source)

    def test_drafts_graph_connections_layout_save_reload_and_stale_source_are_mt_only(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-tmp') as folder:
            library=Path(folder)/'model_library';shutil.copytree(LIBRARY,library)
            for key,parameter,value in [('B3','trussCount','3'),('B4','offset','0.5 m'),('B5','phase','1')]:
                original=authored_workspace(library,PATHS[key]);saved=(library/PATHS[key]).read_bytes()
                draft=edit_configuration(library,{'source_path':PATHS[key],'source':original['source'],'parameter':parameter,'expression':value})
                self.assertEqual((library/PATHS[key]).read_bytes(),saved)
                node=next(n for n in draft['body_graph']['nodes'] if n['kind']=='Module')
                positions={node['id']:{'x':120,'y':35}}
                save_source(library,PATHS[key],draft['source'],original['content_hash'],node_positions=positions)
                reopened=authored_workspace(library,PATHS[key])
                self.assertEqual(reopened['wireframe'],draft['wireframe']);self.assertEqual(reopened['layout_positions'],positions)
                with self.assertRaises(ValueError):save_source(library,PATHS[key],original['source'],original['content_hash'])
            original=authored_workspace(library,PATHS['B4'])
            draft=edit_module(library,{'source_path':PATHS['B4'],'source':original['source'],'scope':'algorithm','symbol':'diagonals',
                'bindings':{'grid':'algorithm.grid.points','rowOffset':'0','columnOffset':'1'}})
            self.assertIn('diagonals.rowOffset = 0;',draft['source'])
            self.assertEqual(len(draft['wireframe']['meshes']),16)
            with self.assertRaises(ValueError):edit_module(library,{'source_path':PATHS['B3'],'source':self.workspaces['B3']['source'],'scope':'algorithm','symbol':'columns',
                'bindings':{'rows':'algorithm.trusses.beamRows'}})

    def test_kg_contains_algorithm_source_and_nested_values_without_inventing_geometry(self):
        from mt_knowledge import KnowledgeIndex
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-tmp') as folder:
            library=Path(folder)/'model_library';library.mkdir();index=KnowledgeIndex(library);index.initialize()
            shutil.copytree(LIBRARY,library,dirs_exist_ok=True)
            for key,path in PATHS.items():
                index.register_project(path.split('/')[1]);graph=index.graph(path.split('/')[1],path)
                self.assertEqual(graph['revision']['index_status'],'Complete',graph['revision']['diagnostic_text'])
                body=next(n for n in graph['nodes'] if n['kind']=='Computation' and n['section']=='algorithm')
                self.assertTrue(body['source_text'])
                self.assertFalse(any(n['kind']=='Computation' and n['section']=='components' for n in graph['nodes']))
                visualization=index.visualization_graph(path)
                shown=next(n for n in visualization['nodes'] if n['kind']=='Computation' and n['section']=='algorithm')
                self.assertTrue(shown['source_text'])
                self.assertFalse(shown['source_truncated'])
            helper='Standard Library/Geometry/02Points/WeaveGrid.mt'
            graph=index.graph('B5WovenCurves',helper)
            self.assertEqual(graph['revision']['index_status'],'Complete',graph['revision']['diagnostic_text'])
            self.assertTrue(any(n['kind']=='ComputedValue' and n['mt_type']=='List<List<Point>>' for n in graph['nodes']))


if __name__=='__main__':unittest.main()
