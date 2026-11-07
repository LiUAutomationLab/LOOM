import copy
from pathlib import Path
import unittest
from unittest.mock import patch

import geometry_mesh
from geometry_closed_surfaces import closed_surface_solid
from geometry_plane_clip import clip_solid_by_plane
from kg2_methods import compile_catalog, parse_mt
from mt_call_cache import clear, reuse_calls
from mt_composites import method_class
from mt_compute import ComputeRuntime, plain, wrap
from tests.test_closed_surface_solid import box_faces

ROOT=Path(__file__).resolve().parents[1]
LIBRARY=ROOT/'model_library'


class DeferredSolidPreviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog=compile_catalog(LIBRARY)
        cls.box=closed_surface_solid(box_faces())

    def cut(self, deferred=True):
        runtime=ComputeRuntime(self.catalog,defer_solid_previews=deferred)
        method=method_class(self.catalog,'Geometry.Solids.SolidBetweenPlanes')
        args={'solid':wrap(copy.deepcopy(self.box),'Solid'),
              'firstPlane':wrap({'origin':[.5,0,0],'normal':[1,0,0]},'Plane'),
              'secondPlane':wrap({'origin':[1.5,0,0],'normal':[-1,0,0]},'Plane')}
        return runtime,plain(runtime.call(method,args,'cut'))['solid']

    def test_two_mt_cuts_mesh_only_final_solid_and_match_eager_geometry(self):
        with patch.object(geometry_mesh,'tessellate_solid',wraps=geometry_mesh.tessellate_solid) as mesh:
            eager,eager_solid=self.cut(False)
            self.assertEqual(mesh.call_count,2)
        with patch.object(geometry_mesh,'tessellate_solid',wraps=geometry_mesh.tessellate_solid) as mesh:
            deferred,solid=self.cut()
            self.assertEqual(mesh.call_count,1)
        self.assertEqual(solid,eager_solid)
        self.assertAlmostEqual(solid['volume'],12,places=7)
        self.assertTrue(solid['closed']);self.assertTrue(solid['triangles'])
        self.assertEqual([c['operation'] for c in eager.trace],[c['operation'] for c in deferred.trace])
        cuts=[c for c in deferred.trace if c['operation']=='clipSolidByPlane']
        self.assertEqual(len(cuts),2)
        self.assertTrue(all(c['outputs']['result']['preview_status']=='deferred' for c in cuts))
        self.assertEqual(deferred.trace[0]['outputs']['solid']['preview_triangle_count'],len(solid['triangles']))
        self.assertNotIn('_preview_pending',solid)

    def test_direct_backend_call_still_meshes_and_deferred_record_remains_exact(self):
        plane={'origin':[1,0,0],'normal':[1,0,0]}
        direct=clip_solid_by_plane(self.box,plane,True)
        deferred=clip_solid_by_plane(self.box,plane,True,preview=False)
        self.assertNotIn('vertices',deferred);self.assertNotIn('triangles',deferred)
        self.assertEqual(geometry_mesh.materialize_solid(deferred),direct)
        # A following operation requires native topology and does not consume triangles.
        result=clip_solid_by_plane(deferred,{'origin':[1.5,0,0],'normal':[-1,0,0]},True)
        self.assertAlmostEqual(result['volume'],6,places=7)
        self.assertIn('vertices',direct);self.assertIn('_preview_pending',deferred)

    def test_exported_intermediate_and_nested_solid_lists_are_materialized(self):
        source='''MT CutProof {
          methodSignature {
            input Solid solid source configuration.solid;
            output List<List<Solid>> stages source algorithm.stages;
          }
          configuration { parameter Solid solid required; }
          algorithm {
            module Geometry.Points.PointXYZ p;
            p.x = 1 m;
            module Geometry.Planes.PlaneThroughPointNormal plane;
            plane.point = p.point;
            plane.nx = 1; plane.ny = 0; plane.nz = 0;
            module Geometry.Solids.ClipSolidByPlane first;
            first.solid = inputs.solid; first.plane = plane.plane;
            module Geometry.Solids.ClipSolidByPlane second;
            second.solid = first.result; second.plane = plane.plane;
            let List<List<Solid>> stages = [[first.result], [second.result]];
            stages.visibility = false;
          }
        }'''
        method=parse_mt(LIBRARY/'User Library/CutProof.mt',LIBRARY,source=source)['methods'][0]
        before=copy.deepcopy(self.box)
        result=plain(ComputeRuntime(self.catalog).call(method,{'solid':wrap(self.box,'Solid')},'proof'))
        for row in result['stages']:
            self.assertTrue(row[0]['triangles']);self.assertFalse(row[0]['visibility'])
            self.assertNotIn('_preview_pending',row[0])
        self.assertEqual(self.box,before)

    def test_warm_public_cache_reuses_mesh_and_eager_mode_is_isolated(self):
        clear()
        with reuse_calls(),patch.object(geometry_mesh,'tessellate_solid',wraps=geometry_mesh.tessellate_solid) as mesh:
            runtime,first=self.cut()
            self.assertEqual(mesh.call_count,1)
            runtime,again=self.cut()
            self.assertEqual(mesh.call_count,1)
            self.assertEqual(first,again);self.assertGreater(runtime.reuse.stats['reused_calls'],0)
            _,eager=self.cut(False)
            self.assertEqual(mesh.call_count,3)
            self.assertEqual(eager,first)

    def test_invalid_cut_is_rejected_without_tessellation(self):
        with patch.object(geometry_mesh,'tessellate_solid',wraps=geometry_mesh.tessellate_solid) as mesh:
            with self.assertRaisesRegex(ValueError,'empty or disconnected'):
                clip_solid_by_plane(self.box,{'origin':[20,0,0],'normal':[1,0,0]},True,preview=False)
            self.assertEqual(mesh.call_count,0)


if __name__=='__main__':unittest.main()
