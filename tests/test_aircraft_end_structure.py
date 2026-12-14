"""Native disconnected Boolean results and nose-to-tail structural coverage."""
from pathlib import Path
import unittest
from unittest.mock import patch

from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from kg2_methods import compile_catalog
from mt_composites import method_class
from mt_compute import ComputeRuntime, plain, wrap
from mt_call_cache import clear, reuse_calls
from tests.test_modular_robot import native

ROOT=Path(__file__).resolve().parents[1]/'model_library'
PREFIX='AircraftConfiguratorV2.library.'


class AircraftEndStructureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog=compile_catalog(ROOT);cls.results={}

    def call(self,name,**values):
        definition=method_class(self.catalog,name)
        types={p['name']:p['type'] for p in [*definition['method_signature']['value_inputs'],*definition['method_signature']['geometry_inputs']]}
        rt=ComputeRuntime(self.catalog,defer_solid_previews=False)
        return plain(rt.call(definition,{k:wrap(v,types[k]) for k,v in values.items()},'acceptance'))

    def box(self,a,b):
        return self.call('Geometry.Solids.BoxSolid',minimum={'coordinates':a},maximum={'coordinates':b})['solid']

    def test_list_booleans_preserve_every_piece_and_empty_results(self):
        self.assertFalse(self.catalog['problems'])
        box=self.box([0,0,0],[3,3,1]);bar=self.box([1,-1,-1],[2,4,2])
        pieces=self.call('Geometry.Boolean.BooleanDifferenceParts',target=box,tool=bar)['solids']
        self.assertEqual(len(pieces),2)
        for p in pieces:native(p);self.assertAlmostEqual(p['volume'],3.,places=8)
        self.assertLess(pieces[0]['bounds'][0],pieces[1]['bounds'][0])
        notch=self.box([1,1,-1],[2,4,2])
        u=self.call('Geometry.Boolean.BooleanDifference',target=box,tool=notch)['solid']
        slab=self.box([-1,2,-1],[4,2.5,2])
        pieces=self.call('Geometry.Boolean.BooleanIntersectionParts',target=u,tool=slab)['solids']
        self.assertEqual(len(pieces),2)
        self.assertAlmostEqual(sum(p['volume'] for p in pieces),1.,places=8)
        with self.assertRaisesRegex(ValueError,'exactly one solid'):
            self.call('Geometry.Boolean.BooleanIntersection',target=u,tool=slab)
        for other in [self.box([4,0,0],[5,1,1]),self.box([3,0,0],[4,1,1])]:
            self.assertEqual(self.call('Geometry.Boolean.BooleanIntersectionParts',target=box,tool=other)['solids'],[])
        self.assertEqual(self.call('Geometry.Boolean.BooleanDifferenceParts',target=box,tool=box)['solids'],[])
        bounds=self.call('Geometry.Solids.SolidBounds',solid=box)
        for a,b in zip(bounds['minimum']['coordinates'],[0,0,0]):self.assertAlmostEqual(a,b,places=6)
        for a,b in zip(bounds['maximum']['coordinates'],[3,3,1]):self.assertAlmostEqual(a,b,places=6)

    def structure(self,name='RegularFuselage',length=24.,width=3.5,height=3.4,rootChord=5.):
        key=(name,length,width,height,rootChord)
        if key not in self.results:
            body=self.call(PREFIX+'Fuselages.'+name,length=length,width=width,height=height,rootChord=rootChord)
            self.assertEqual(body['frameRange'],[0.,length])
            frames=self.call(PREFIX+'Structure.FuselageFrames',body=body['solid'],innerSolid=body['innerSolid'],interval=body['frameRange'])['solids']
            groups={};directions=body['memberReferences']
            for heavy in [False,True]:
                indices=[i for i in range(len(body['stringerPaths'])) if (i in body['longeronIndices'])==heavy]
                args=dict(paths=[body['stringerPaths'][i] for i in indices],references=[directions[i] for i in indices] if directions else [],envelopes=[body['solid']])
                if heavy:
                    result=self.call(PREFIX+'Structure.FuselageLongerons',**args)
                else:
                    result=self.call(PREFIX+'Structure.FuselageStringers',trimEnds=False,**args)
                groups['longerons' if heavy else 'stringers']=(indices,result['solids'])
            self.results[key]=(body,frames,groups)
        return self.results[key]

    def test_native_piece_reuse_is_bounded_and_invalidates_on_operand_change(self):
        import geometry_boolean_parts
        target=self.box([0,0,0],[3,3,1]);tool=self.box([1,-1,-1],[2,4,2]);changed=self.box([.5,-1,-1],[2.5,4,2])
        definition=method_class(self.catalog,'Geometry.Boolean.BooleanDifferenceParts')
        clear();self.addCleanup(clear)
        with reuse_calls(),patch('geometry_boolean_parts.boolean_parts',wraps=geometry_boolean_parts.boolean_parts) as native_call:
            results=[]
            for operand in [tool,tool,changed]:
                rt=ComputeRuntime(self.catalog)
                results.append(plain(rt.call(definition,{'target':wrap(target,'Solid'),'tool':wrap(operand,'Solid')},'cached_parts'))['solids'])
            self.assertEqual(native_call.call_count,2)
            self.assertEqual([p['volume'] for p in results[0]],[p['volume'] for p in results[1]])
            self.assertNotEqual([p['volume'] for p in results[1]],[p['volume'] for p in results[2]])

    def test_naca_frames_keep_every_face_and_stay_in_their_native_slabs(self):
        from OCP.BRepMesh import BRepMesh_IncrementalMesh
        section=self.call('Geometry.Profiles.NacaAirfoilSection',chord=1.)
        body=self.call(PREFIX+'Fuselages.BlendedWingBody',length=24.,width=5.,height=3.2,rootChord=13.2,profile=[section['upper'],section['lower']])
        with patch('OCP.BRepMesh.BRepMesh_IncrementalMesh',wraps=BRepMesh_IncrementalMesh) as mesher:
            frames=self.call(PREFIX+'Structure.FuselageFrames',body=body['solid'],innerSolid=body['innerSolid'],interval=[0.,24.])['solids']
            self.assertTrue(any(call.args[1]<.015 for call in mesher.call_args_list))
        self.assertEqual({int(p['label'].split('/')[0].split('_')[1]) for p in frames},set(range(1,25)))
        for piece in frames:
            self.assertTrue(piece['vertices'] and piece['triangles'])
            x=int(piece['label'].split('/')[0].split('_')[1])-.5
            slab=self.box([x-.009,-10.,-10.],[x+.009,10.,10.])
            # Conservative spline bounding boxes need not coincide with the
            # slab. Independently measure native intersection, not mesh bounds.
            for envelope in [slab,body['solid']]:
                common=BRepAlgoAPI_Common(native(piece),native(envelope));common.Build()
                self.assertTrue(common.IsDone())
                measure=GProp_GProps();BRepGProp.VolumeProperties_s(common.Shape(),measure,Eps=1e-10,OnlyClosed=True)
                self.assertAlmostEqual(measure.Mass()/piece['volume'],1.,places=5)

    def test_all_fuselage_families_have_frames_and_members_near_both_ends(self):
        for name in ['RegularFuselage','DoubleBubbleFuselage','BusinessFuselage','BlendedWingBody']:
            with self.subTest(family=name):
                body,frames,groups=self.structure(name)
                stations={round((f['bounds'][0]+f['bounds'][3])/2,3) for f in frames}
                self.assertEqual(stations,{i+.5 for i in range(24)})
                for f in frames:native(f)
                for indices,solids in groups.values():
                    self.assertEqual(len(indices),len(solids))
                    for index,solid in zip(indices,solids):
                        native(solid);self.assertTrue(solid['vertices'] and solid['triangles'])
                        path=body['stringerPaths'][index]
                        # CurvePoint evaluates the actual supplied rail independently
                        # of the member's native bounds and body-clipping operation.
                        start=self.call('Geometry.Points.CurvePoint',curve=path[0],parameter=0.)['point']['coordinates'][0]
                        end=self.call('Geometry.Points.CurvePoint',curve=path[-1],parameter=1.)['point']['coordinates'][0]
                        span=end-start
                        self.assertLess(solid['bounds'][0]-start,.02*span)
                        self.assertLess(end-solid['bounds'][3],.02*span)
                if name=='BlendedWingBody':
                    # This station was formerly excluded because it disconnects.
                    aft=[f for f in frames if f['label'].startswith('frame_12')]
                    self.assertGreaterEqual(len(aft),2)

    def test_size_changes_and_native_member_containment(self):
        for name,length,width,height in [('RegularFuselage',8.,1.2,1.1),('RegularFuselage',73.9,6.2,6.2),('BlendedWingBody',24.,5.,3.2)]:
            with self.subTest(family=name,length=length):
                body,frames,groups=self.structure(name,length,width,height,13.2 if name=='BlendedWingBody' else 5.)
                self.assertLess(frames[0]['bounds'][0],1.)
                self.assertGreater(frames[-1]['bounds'][3],length-1.)
                for indices,solids in groups.values():
                    # First and last members of each weight group. Whole-solid
                    # common volume must equal member volume, including the tips.
                    for solid in [solids[0],solids[-1]]:
                        operation=BRepAlgoAPI_Common(native(solid),native(body['solid']));operation.Build()
                        self.assertTrue(operation.IsDone())
                        measure=GProp_GProps();BRepGProp.VolumeProperties_s(operation.Shape(),measure,Eps=1e-10,OnlyClosed=True)
                        self.assertAlmostEqual(measure.Mass()/solid['volume'],1.,places=5)


if __name__=='__main__':unittest.main()
