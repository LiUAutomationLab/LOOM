"""Native fixtures, datum-driven adaptation and durable typed replacement choices."""
from pathlib import Path
import shutil
import tempfile
import unittest

from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.TopAbs import TopAbs_IN, TopAbs_OUT
from OCP.gp import gp_Pnt
from kg2_methods import compile_catalog
from mt_composites import method_class
from mt_compute import ComputeRuntime, plain, wrap
from mt_knowledge import KnowledgeIndex
from studio_configuration import edit_configuration
from studio_library import source_path
from studio_source_editing import authored_workspace, save_source
from tests.test_modular_robot import native, overlap, ports

ROOT=Path(__file__).resolve().parents[1]/'model_library'
CASES={'FloorFixture':(10,5),'BodySideFixture':(10,3),'RailFixture':(7,6)}
PROJECT=source_path(ROOT,'User Library/BIWFixtures/FloorFixture.mt').parent.relative_to(ROOT)


def intersects(a,b):
    x,y=a['bounds'],b['bounds']
    return all(min(x[k+3],y[k+3])-max(x[k],y[k])>1e-7 for k in range(3))


class BIWFixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch=ROOT.parent/'.test-tmp';scratch.mkdir(exist_ok=True)
        tmp=tempfile.TemporaryDirectory(dir=scratch);cls.addClassCleanup(tmp.cleanup)
        cls.root=Path(tmp.name)/'model_library'
        for p in ['Standard Library',str(PROJECT)]:shutil.copytree(ROOT/p,cls.root/p)
        cls.catalog=compile_catalog(cls.root);cls.results={}

    def case(self,name='FloorFixture',**changes):
        key=(name,repr(changes))
        if key not in self.results:
            definition=method_class(self.catalog,'BIWFixtures.'+name)
            types={p['name']:p['type'] for p in definition['method_signature']['value_inputs']}
            values={k:wrap(v,types[k]) for k,v in changes.items()}
            self.results[key]=plain(ComputeRuntime(self.catalog,defer_solid_previews=False).call(definition,values,'proof'))
        return self.results[key]

    def test_three_cases_have_native_closed_geometry_and_aligned_contacts(self):
        self.assertFalse(self.catalog['problems'])
        for name,(count,parts) in CASES.items():
            with self.subTest(case=name):
                r=self.case(name)
                self.assertEqual(len(r['contacts']),count);self.assertEqual(len(r['product']),parts)
                self.assertEqual(len(set(c['name'] for c in r['contacts'])),count)
                for solid in r['product']+r['base']+r['units']:
                    native(solid);self.assertTrue(solid['vertices'] and solid['triangles'])
                for c,tip in zip(r['contacts'],r['tips']):
                    for a,b in zip(c['frame']['origin']['coordinates'],tip['coordinates']):self.assertAlmostEqual(a,b,places=10)
                # Each hole is absent material at the sheet mid-plane; positive
                # material exists outside its rim. The matching pin is smaller.
                panel=native(r['product'][0])
                for c in r['contacts']:
                    if c['role']!='locator':continue
                    p=c['frame']['origin']['coordinates'];n=c['frame']['axes'][2]
                    point=[p[k]+n[k]*.0015 for k in range(3)]
                    self.assertEqual(BRepClass3d_SolidClassifier(panel,gp_Pnt(*point),1e-7).State(),TopAbs_OUT)
                    rim=[point[k]+c['frame']['axes'][0][k]*c['holeRadius']*1.8 for k in range(3)]
                    self.assertEqual(BRepClass3d_SolidClassifier(panel,gp_Pnt(*rim),1e-7).State(),TopAbs_IN)
                    pin=next(s for s in r['units'] if s['label']==c['name']+'/04')
                    self.assertAlmostEqual(pin['volume'],3.141592653589793*(c['holeRadius']-.0002)**2*.011,places=10)

    def test_dimensions_recompute_contacts_towers_and_base(self):
        for name,changes in [('FloorFixture',dict(width=1.8,height=.8,length=2.8)),('BodySideFixture',dict(length=3.5,roofHeight=1.4)),('RailFixture',dict(length=2.2,bend=.45))]:
            with self.subTest(case=name):
                a,b=self.case(name),self.case(name,**changes)
                self.assertEqual([c['name'] for c in a['contacts']],[c['name'] for c in b['contacts']])
                self.assertNotEqual(a['contacts'],b['contacts']);self.assertNotEqual(a['base'][0]['bounds'],b['base'][0]['bounds'])
                for c,tip in zip(b['contacts'],b['tips']):
                    for a,v in zip(c['frame']['origin']['coordinates'],tip['coordinates']):self.assertAlmostEqual(a,v,places=10)
        floor=self.case('FloorFixture',width=1.8,height=.8,length=2.8)
        self.assertAlmostEqual(floor['contacts'][0]['frame']['origin']['coordinates'][1],-.35*1.8)
        self.assertAlmostEqual(floor['contacts'][0]['frame']['origin']['coordinates'][2],.8-.003)
        # Default support offset -40 mm, plus 12 mm overlap at the column top.
        riser=next(s for s in floor['units'] if s['label']=='floor_support_1/01')
        self.assertAlmostEqual(riser['bounds'][5],.8-.003-.040+.012,places=6)

    def test_clamp_motion_and_independent_named_overrides(self):
        closed=self.case();opened=self.case(open=True)
        for i,c in enumerate(closed['contacts']):
            if c['role']=='clamp':self.assertNotEqual(closed['tips'][i],opened['tips'][i])
            else:self.assertEqual(closed['tips'][i],opened['tips'][i])
        changed=self.case(overrides=[dict(name='floor_clamp_2',reach=[.23],open=[True])])
        for i,row in enumerate(changed['settings']):
            self.assertEqual(row['open'],row['name']=='floor_clamp_2')
            if row['name']!='floor_clamp_2':self.assertEqual(changed['tips'][i],closed['tips'][i])
        for bad in [[dict(name='missing',reach=[],open=[])],[dict(name='floor_clamp_2',reach=[.01],open=[])]]:
            with self.assertRaises(ValueError):self.case(overrides=bad)

    def test_native_interference_at_nominal_closed_and_open_endpoints(self):
        for name in CASES:
            for opened in [False,True]:
                r=self.case(name,open=opened)
                # Intended pad contacts and pin/hole fits are NOT excluded: at
                # nominal geometry they must have zero penetrating volume too.
                for a in r['units']:
                    for b in r['product']:
                        if intersects(a,b):self.assertLess(abs(overlap(native(a),native(b))),1e-9,(name,opened,a['label'],b['label']))
                # Overlaps within a fixture unit form its joints. Different
                # named units must not penetrate one another.
                for i,a in enumerate(r['units']):
                    for b in r['units'][i+1:]:
                        if a['label'].split('/')[0]!=b['label'].split('/')[0] and intersects(a,b):
                            self.assertLess(abs(overlap(native(a),native(b))),1e-9,(name,opened,a['label'],b['label']))

    def test_typed_replacements_and_save_reopen_preserve_choices(self):
        path=(PROJECT/'FloorFixture.mt').as_posix()
        initial=authored_workspace(self.root,path);self.assertFalse(initial.get('evaluation_error'))
        control=next(p for p in initial['configuration_parameters'] if p['name']=='locatorMethod')
        values={p['value'] for p in control['options']}
        alternative='Geometry.Fixtures.Factories.RelievedPinLocatorUnitFactory'
        self.assertIn(alternative,values);self.assertNotIn('Geometry.Fixtures.Factories.SwingClampFactory',values)
        with self.assertRaisesRegex(ValueError,'explicitly implements'):
            edit_configuration(self.root,dict(source_path=path,source=initial['source'],parameter='locatorMethod',expression='Geometry.Fixtures.Factories.SwingClampFactory'))
        changed=edit_configuration(self.root,dict(source_path=path,source=initial['source'],parameter='locatorMethod',expression=alternative))
        changed=edit_configuration(self.root,dict(source_path=path,source=changed['source'],parameter='overrides',expression='[{name: "floor_clamp_2",reach: [220 mm],open: [true]}]'))
        self.assertFalse(changed.get('evaluation_error'));self.assertIn(alternative,changed['source'])
        save_source(self.root,path,changed['source'],initial['content_hash'])
        reopened=authored_workspace(self.root,path)
        self.assertEqual(reopened['source'],changed['source']);self.assertEqual(ports(reopened)['settings'],ports(changed)['settings'])
        default_pin=next(s for s in self.case()['units'] if s['label']=='floor_locator_1/04')
        replaced=next(s for s in ports(reopened)['units'] if s['label']=='floor_locator_1/04')
        self.assertLess(replaced['volume'],default_pin['volume']);native(replaced)

    def test_sql_knowledge_projection_keeps_contact_dependencies(self):
        index=KnowledgeIndex(self.root)
        index.register_project('BIWFixtures')
        path=(PROJECT/'RailFixture.mt').as_posix()
        graph=index.graph('BIWFixtures',path)
        modules={n['symbol_path']:n['construction_name'] for n in graph['nodes'] if n['kind']=='Module'}
        self.assertEqual(modules['algorithm.part'],'BIWFixtures.library.RailAssembly')
        self.assertEqual(modules['algorithm.fixture'],'Geometry.Fixtures.FixtureAssembly')
        self.assertTrue(any(b['target_slot']=='contacts' and 'part.contacts' in b['expression_text'] for b in graph['bindings']))
        self.assertTrue(any(n['symbol_path']=='configuration.locatorMethod' and n['mt_type']=='Method<FixtureRequest,FixtureUnitResult>' for n in graph['nodes']))


if __name__=='__main__':unittest.main()
