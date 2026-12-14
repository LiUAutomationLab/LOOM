"""Independent folding-door geometry, configuration and source persistence proofs."""
import math
from pathlib import Path
import shutil
import tempfile
import unittest

from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.TopAbs import TopAbs_IN,TopAbs_OUT
from OCP.gp import gp_Pnt
from kg2_methods import compile_catalog,parse_mt
from mt_call_cache import reuse_calls
from mt_composites import method_class
from mt_compute import ComputeRuntime,plain,wrap
from mt_knowledge import KnowledgeIndex
from studio_configuration import edit_configuration
from studio_source_editing import authored_workspace,save_source
from tests.test_modular_robot import native,overlap

ROOT=Path(__file__).resolve().parents[1]/'model_library'
PROJECT=next((ROOT/'User Library').glob('IndustrialDoor__*')).relative_to(ROOT)
MODEL=(PROJECT/'FoldingDoorConfigurator.mt').as_posix()
LAYOUTS=['0+2','2+0','1+2','2+1','2+2','2+3','3+2','3+3','4+4']


class IndustrialDoorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch=ROOT.parent/'.test-tmp';scratch.mkdir(exist_ok=True)
        cls.temp=tempfile.TemporaryDirectory(dir=scratch);cls.addClassCleanup(cls.temp.cleanup)
        cls.root=Path(cls.temp.name)/'model_library'
        for folder in ['Standard Library',str(PROJECT)]:shutil.copytree(ROOT/folder,cls.root/folder)
        cls.catalog=compile_catalog(cls.root)
        cls.reuse=reuse_calls();cls.reuse.__enter__();cls.addClassCleanup(cls.reuse.__exit__,None,None,None)

    def call(self,name='Geometry.Doors.FoldingDoor',**values):
        definition=method_class(self.catalog,name)
        types={p['name']:p['type'] for p in definition['method_signature']['value_inputs']}
        runtime=ComputeRuntime(self.catalog)
        result=plain(runtime.call(definition,{k:wrap(v,types[k]) for k,v in values.items()},'door_test'))
        self.assertLess(runtime.steps,200000)
        return result

    def test_all_nine_layouts_closed_half_open_and_fully_stacked_are_native_and_separated(self):
        self.assertFalse(self.catalog['problems'])
        for layout in LAYOUTS:
            for angle in [0.,math.radians(5),math.pi/4,math.radians(85),math.pi/2]:
                with self.subTest(layout=layout,angle=angle):
                    result=self.call(layout=layout,openingAngle=angle,ribbed=False)
                    n=sum(map(int,layout.split('+')))
                    self.assertEqual(result['panelCount'],n)
                    self.assertEqual(len(result['cores']),n)
                    self.assertEqual(len(result['hinges']),3*n)
                    self.assertEqual(len(result['hingePoints']),n)
                    self.assertAlmostEqual(result['panelWidth'],math.sqrt((4/n)**2-.048**2)-.008)
                    solids=[s for k,v in result.items() if isinstance(v,list) and k not in ['hingePoints','headings'] for s in v]
                    for s in solids:
                        self.assertTrue(s['closed'] and s['valid'] and s['volume']>0 and s['vertices'] and s['triangles'])
                    cores=[native(s) for s in result['cores']]
                    # Check actual topology, not projected bounding boxes.
                    for i,a in enumerate(cores):
                        for b in cores[i+1:]:self.assertLess(abs(overlap(a,b)),1e-8)
                        for frame in result['frame']:self.assertLess(abs(overlap(a,native(frame))),1e-8)
                    self.assertTrue(all(not p['visibility'] for p in result['hingePoints']))

    def test_opening_direction_and_pose_are_mt_owned_and_preserve_volume(self):
        args=dict(layout='3+2',openingAngle=math.pi/3,ribbed=False)
        a=self.call(**args);b=self.call(**args,openingDirection='Outward')
        for p,q in zip(a['hingePoints'],b['hingePoints']):
            self.assertAlmostEqual(p['coordinates'][0],q['coordinates'][0])
            self.assertAlmostEqual(p['coordinates'][1],-q['coordinates'][1])
        for x,y in zip(a['cores'],b['cores']):self.assertAlmostEqual(x['volume'],y['volume'],places=9)
        # A modelling-law edit in MT changes the actual hinge coordinates.
        path=self.root/'Standard Library/Geometry/Doors/Components/PanelPose.mt'
        source=path.read_text();changed=source.replace('(inputs.thickness+inputs.gap)/2','(inputs.thickness+inputs.gap)/1.5')
        catalog=compile_catalog(self.root,source_overrides={path.relative_to(self.root).as_posix():changed})
        d=method_class(catalog,'Geometry.Doors.Components.PanelPose')
        value=plain(ComputeRuntime(catalog).call(d,{'angle':wrap(math.pi/3,'Angle'),'index':wrap(1,'Integer')},'changed'))
        original=self.call('Geometry.Doors.Components.PanelPose',angle=math.pi/3,index=1)
        self.assertNotEqual(value['hinge']['coordinates'],original['hinge']['coordinates'])
        self.assertEqual(path.read_text(),source)

    def test_real_glazing_holes_and_full_glazing_keep_native_layers(self):
        for rows,full in [(1,False),(4,False),(0,True)]:
            with self.subTest(rows=rows,full=full):
                result=self.call('Geometry.Doors.Panels.SandwichPanel',windowRows=rows,fullGlazing=full,ribbed=False)
                self.assertEqual(len(result['glazing']),1 if full else rows)
                body=native(result['cores'][0])
                for glass in result['glazing']:
                    shape=native(glass);b=glass['bounds'];p=[(b[k]+b[k+3])/2 for k in range(3)]
                    self.assertEqual(BRepClass3d_SolidClassifier(body,gp_Pnt(*p),1e-7).State(),TopAbs_OUT)
                    self.assertEqual(BRepClass3d_SolidClassifier(shape,gp_Pnt(*p),1e-7).State(),TopAbs_IN)
                self.assertEqual(BRepClass3d_SolidClassifier(body,gp_Pnt(.02,0,.2),1e-7).State(),TopAbs_IN)

    def test_wicket_is_a_cut_with_independent_motion_and_an_interlock(self):
        a=self.call(ribbed=False,windowRows=1,wicketPanel=2)
        b=self.call(ribbed=False,windowRows=1,wicketPanel=2,wicketAngle=math.pi/3)
        self.assertEqual(len(a['glazing']),3);self.assertEqual(len(a['wickets']),5)
        self.assertNotEqual(a['wickets'][0]['bounds'],b['wickets'][0]['bounds'])
        self.assertAlmostEqual(a['wickets'][0]['volume'],b['wickets'][0]['volume'],places=9)
        with self.assertRaisesRegex(ValueError,'check failed'):self.call(ribbed=False,wicketPanel=2,wicketAngle=.5,openingAngle=.5)
        with self.assertRaisesRegex(ValueError,'check failed'):self.call(wicketPanel=2,fullGlazing=True,ribbed=False)
        with self.assertRaisesRegex(ValueError,'check failed'):self.call(width=2.,layout='4+4',ribbed=False)

    def test_three_frame_sections_and_equipment_change_real_geometry(self):
        areas={'Angle':.14*.005+.085*.005,'Channel':2*.14*.005+.08*.005,'Tube':.14*.09-.13*.08}
        for style,area in areas.items():
            result=self.call('Geometry.Doors.Frames.'+style+'Frame')
            self.assertEqual(len(result['solids']),3)
            self.assertAlmostEqual(sum(s['volume'] for s in result['solids']),area*(2*4+4+2*.14),places=8)
            for s in result['solids']:native(s)
        result=self.call(frameProfile='Tube',motorized=True,electrical=True,ribbed=False,includeFrame=False)
        self.assertEqual(result['frame'],[]);self.assertEqual(len(result['operators']),3)

    def test_grouped_choices_materials_kg_draft_save_reopen_and_graph(self):
        workspace=authored_workspace(self.root,MODEL)
        self.assertFalse(workspace.get('evaluation_error'));self.assertFalse(workspace.get('compilation_error'))
        parameters={p['name']:p for p in workspace['configuration_parameters']}
        self.assertEqual(parameters['layout']['editor'],'choice');self.assertEqual(len(parameters['layout']['options']),9)
        self.assertEqual(parameters['width']['group'],'Opening and layout')
        source=workspace['source'];saved_bytes=(self.root/MODEL).read_bytes()
        changed=edit_configuration(self.root,dict(source_path=MODEL,source=source,parameter='outsideFinish',expression='"RAL5010"'))
        changed=edit_configuration(self.root,dict(source_path=MODEL,source=changed['source'],parameter='windowRows',expression='1'))
        self.assertEqual((self.root/MODEL).read_bytes(),saved_bytes)
        meshes=changed['wireframe']['meshes']
        self.assertTrue(any(m.get('color')=='#0e518d' for m in meshes))
        glass=[m for m in meshes if m.get('opacity')==.35]
        self.assertEqual(len(glass),4)
        positions={'body:algorithm.door':{'x':420,'y':180}}
        save_source(self.root,MODEL,changed['source'],workspace['content_hash'],node_positions=positions)
        reopened=authored_workspace(self.root,MODEL)
        # Saving positions adds an MT annotation; configuration and geometry
        # remain the same and a subsequent ordinary save is byte-stable.
        self.assertEqual({p['name']:p['expression'] for p in reopened['configuration_parameters']},
                         {p['name']:p['expression'] for p in changed['configuration_parameters']})
        save_source(self.root,MODEL,reopened['source'],reopened['content_hash'])
        self.assertEqual(authored_workspace(self.root,MODEL)['source'],reopened['source'])
        self.assertEqual(reopened['layout_positions']['body:algorithm.door'],positions['body:algorithm.door'])
        self.assertTrue(reopened['body_graph']['nodes'])
        self.assertTrue(reopened['body_graph']['edges'])
        index=KnowledgeIndex(self.root);index.initialize()
        frame_path='Standard Library/Geometry/Doors/FoldingDoor.mt'
        choices=index.replacement_choices(frame_path)
        self.assertTrue(any(p['name']=='panel' and p['options'] for p in choices))

    def test_presentation_is_typed_bounded_and_does_not_mutate_aliases(self):
        source='''MT AppearanceProof {
          methodSignature { output Solid red source algorithm.box.solid; output Solid plain source algorithm.alias; }
          algorithm {
            module Geometry.Solids.BoxSolid box;
            box.minimum = {coordinates:[0 m,0 m,0 m]}; box.maximum = {coordinates:[1 m,1 m,1 m]};
            let Solid alias = box.solid;
            outputs.red.color = "#ff0000";
            outputs.red.opacity = 0.3;
          }
        }'''
        def run(text):
            d=parse_mt(self.root/'Standard Library/AppearanceProof.mt',self.root,source=text)['methods'][0]
            return plain(ComputeRuntime(self.catalog).call(d,{},'appearance'))
        r=run(source)
        self.assertEqual(r['red']['color'],'#ff0000');self.assertEqual(r['red']['opacity'],.3)
        self.assertNotIn('color',r['plain']);self.assertNotIn('opacity',r['plain'])
        self.assertEqual(r['red']['native_brep'],r['plain']['native_brep'])
        for boundary in [0,1]:self.assertEqual(run(source.replace('opacity = 0.3','opacity = '+str(boundary)))['red']['opacity'],boundary)
        for value in ['1.5','-0.1','"transparent"']:
            with self.subTest(value=value),self.assertRaises(ValueError):run(source.replace('opacity = 0.3','opacity = '+value))
        with self.assertRaisesRegex(ValueError,'hexadecimal'):run(source.replace('#ff0000','red'))


if __name__=='__main__':unittest.main()
