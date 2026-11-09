import shutil
import tempfile
import unittest
from pathlib import Path

from mt_descriptor import parse_descriptor
from studio_configuration import edit_configuration
from studio_source_editing import authored_workspace,save_source

ROOT=Path(__file__).resolve().parents[1];LIBRARY=ROOT/'model_library'
SCRIPTED='User Library/SplineWing/WingWithRibsScripted.mt'
COMPONENT='User Library/SplineWing/WingWithRibs.mt'


class ScriptedWingRibsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scripted=authored_workspace(LIBRARY,SCRIPTED)
        cls.component=authored_workspace(LIBRARY,COMPONENT)

    def assert_equivalent(self,scripted,component):
        for w in [scripted,component]:
            self.assertFalse(w['compilation_error']);self.assertNotIn('evaluation_error',w)
        left,right=[w['wireframe']['port_results']['make_output'] for w in [scripted,component]]
        self.assertEqual(len(left['ribs']),len(right['ribs']))
        for a,b in zip(left['stations'],right['stations']):self.assertAlmostEqual(a,b,places=12)
        for a,b in zip([left['wing'],*left['ribs']],[right['wing'],*right['ribs']]):
            self.assertTrue(a['valid']);self.assertTrue(a['closed'])
            self.assertEqual(a['visibility'],b['visibility'])
            self.assertEqual(a['face_count'],b['face_count'])
            self.assertAlmostEqual(a['volume'],b['volume'],delta=1e-8)
            self.assertAlmostEqual(a['area'],b['area'],delta=1e-7)
            for x,y in zip(a['bounds'],b['bounds']):self.assertAlmostEqual(x,y,delta=3e-7)

    def test_explicit_mt_loop_and_direct_rib_instances_produce_equivalent_solids(self):
        w=self.scripted
        self.assert_equivalent(w,self.component)
        body=parse_descriptor(w['source'])['body']
        loop=next(s for s in body if s['kind']=='forEach')
        self.assertEqual(loop['variable'],'ribIndex')
        self.assertEqual([s['class'] for s in loop['body'] if s['kind']=='module'],['SplineWing.library.Rib'])
        self.assertEqual(sum(s['kind']=='append' for s in loop['body']),2)
        trace=w['wireframe']['program_trace']
        self.assertFalse(any(c['source_path'].startswith('Standard Library/Collections/Loop') for c in trace))
        self.assertFalse(any(c['source_path'].endswith('/RibFromStationThickness.mt') for c in trace))
        self.assertEqual(sum(c['source_path'].endswith('/SplineWing/SplineWing.mt') for c in trace),1)
        self.assertEqual(sum(c['source_path'].endswith('/SplineWing/library/Rib.mt') for c in trace),6)
        self.assertEqual(sum(c['operation']=='clipSolidByPlane' for c in trace),12)
        self.assertEqual(len(w['wireframe']['meshes']),7)

    def test_parameter_changes_match_component_version_and_overlap_is_rejected(self):
        changes=[('ribCount','3'),('span','14 m'),('sweep','-20 deg'),('ribThickness','0.08 m')]
        for parameter,expression in changes:
            with self.subTest(parameter=parameter):
                variants=[edit_configuration(LIBRARY,dict(source_path=path,source=w['source'],parameter=parameter,expression=expression))
                          for path,w in [(SCRIPTED,self.scripted),(COMPONENT,self.component)]]
                self.assert_equivalent(*variants)
        with self.assertRaisesRegex(ValueError,'check failed'):
            edit_configuration(LIBRARY,dict(source_path=SCRIPTED,source=self.scripted['source'],parameter='ribThickness',expression='1 m'))

    def test_save_reopen_keeps_scripted_source_geometry_visibility_and_positions(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-tmp') as temporary:
            library=Path(temporary)
            shutil.copytree(LIBRARY/'Standard Library',library/'Standard Library')
            shutil.copytree(LIBRARY/'User Library/SplineWing',library/'User Library/SplineWing')
            before=authored_workspace(library,SCRIPTED)
            draft=edit_configuration(library,dict(source_path=SCRIPTED,source=before['source'],parameter='ribCount',expression='3'))
            positions={'body:algorithm.wing':{'x':240,'y':100}}
            saved=save_source(library,SCRIPTED,draft['source'],before['content_hash'],node_positions=positions)
            reopened=authored_workspace(library,SCRIPTED)
            self.assertEqual(reopened['source'],saved['source'])
            self.assertEqual(reopened['layout_positions']['body:algorithm.wing'],positions['body:algorithm.wing'])
            self.assertEqual([m['vertices'] for m in reopened['wireframe']['meshes']],[m['vertices'] for m in draft['wireframe']['meshes']])
            self.assertEqual([m['visibility'] for m in reopened['wireframe']['meshes']],[False,True,True,True])


if __name__=='__main__':unittest.main()
