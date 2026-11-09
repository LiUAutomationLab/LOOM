import shutil
import tempfile
import unittest
from pathlib import Path

from kg2_methods import compile_catalog,parse_mt
from mt_compute import ComputeRuntime,plain,wrap
from mt_composites import method_class
from mt_signature_source import canonical_input_source,signature_locations
from studio_library import library_inventory
from studio_configuration import edit_configuration
from studio_source_editing import authored_workspace,save_source

ROOT=Path(__file__).resolve().parents[1];LIBRARY=ROOT/'model_library'
MODEL='User Library/SplineWing/WingWithRibs.mt'


class LoopRibsInputTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog=compile_catalog(LIBRARY)
        cls.base=authored_workspace(LIBRARY,MODEL)

    def test_typed_input_is_equivalent_to_legacy_value_and_cardinality_is_preserved(self):
        source='''MT InputProof {
          methodSignature { value Length value source configuration.value; output Length result source algorithm.result; }
          configuration { parameter Length value default 2 m; }
          algorithm { let Length result = inputs.value * 3; }
        }'''
        modern=canonical_input_source(source)
        self.assertIn('input Length value source',modern)
        self.assertIn('inputs.value * 3',modern)
        old=parse_mt(LIBRARY/'User Library/InputProof.mt',LIBRARY,source=source)['methods'][0]
        new=parse_mt(LIBRARY/'User Library/InputProof.mt',LIBRARY,source=modern)['methods'][0]
        self.assertEqual(old['method_signature'],new['method_signature'])
        self.assertEqual(plain(ComputeRuntime(self.catalog).call(new,{},'p')),{'result':6})
        self.assertEqual(canonical_input_source(modern),modern)
        line=method_class(self.catalog,'Geometry.Curves.TwoPointLine')['method_signature']
        self.assertEqual(len(line['geometry_inputs']),2);self.assertFalse(line['value_inputs'])
        adapter=method_class(self.catalog,'SplineWing.library.RibFromStationThickness')['method_signature']
        self.assertFalse(adapter['geometry_inputs']);self.assertEqual(adapter['value_inputs'][1]['type'],'Solid')

    def test_input_and_static_signature_locations_are_exact(self):
        source=(LIBRARY/'Standard Library/Collections/Loop.mt').read_text()
        spans=signature_locations(source)
        self.assertIn('items',spans['inputs']);self.assertIn('method',spans['inputs'])
        self.assertTrue(spans['inputs']['items']['declaration'].startswith('input List<T> items'))
        self.assertTrue(spans['inputs']['method']['declaration'].startswith('static Method<T, R> method'))

    def test_loop_is_canonical_old_name_is_hidden_and_still_executable(self):
        entries=library_inventory(LIBRARY)
        paths={e['source_path'] for e in entries}
        self.assertIn('Standard Library/Collections/Loop.mt',paths)
        self.assertNotIn('Standard Library/Collections/Map.mt',paths)
        self.assertNotIn('Standard Library/Collections/Maps/MapStationsToProfiles.mt',paths)
        values={'items':wrap([3,1,4],'List<Integer>'),'method':wrap('Geometry.Points.IndexToPoint','Method<Integer,Point>')}
        result=[]
        for name in ['Collections.Loop<Integer,Point>','Collections.Map<Integer,Point>']:
            r=plain(ComputeRuntime(self.catalog).call(method_class(self.catalog,name),values,'proof'))
            result.append([p['coordinates'] for p in r['results']])
        self.assertEqual(result[0],result[1]);self.assertEqual(result[0],[[3,0,0],[1,0,0],[4,0,0]])
        for p in LIBRARY.rglob('*.mt'):
            if p.relative_to(LIBRARY).parts[:2]==('User Library','old'):continue
            source=p.read_text(encoding='utf8')
            self.assertEqual(source,canonical_input_source(source),p)

    def test_six_ribs_are_ordered_real_solids_from_one_shared_wing(self):
        w=self.base
        self.assertFalse(w['compilation_error']);self.assertNotIn('evaluation_error',w)
        values=w['wireframe']['port_results']['make_output'];stations=values['stations']
        self.assertEqual(len(values['ribs']),6)
        for index,(station,rib) in enumerate(zip(stations,values['ribs'])):
            self.assertAlmostEqual(station,-5*(index+1)/7)
            self.assertTrue(rib['closed']);self.assertTrue(rib['valid']);self.assertTrue(rib['visibility'])
            self.assertAlmostEqual(rib['bounds'][1],station-.02,delta=2e-7)
            self.assertAlmostEqual(rib['bounds'][4],station+.02,delta=2e-7)
            coefficient=(.5+.35)*(6-.35)/60;chord=3-abs(station)/5;slope=-1/5
            self.assertAlmostEqual(rib['volume'],coefficient*(chord*chord*.04+slope*slope*.04**3/12),delta=2e-8)
        self.assertFalse(values['wing']['visibility'])
        modules=[n for n in w['body_graph']['nodes'] if n['kind']=='Module']
        self.assertEqual([n['label'] for n in modules],['wing','stations','ribs'])
        self.assertEqual(modules[-1]['class_name'],'Collections.Loop<List<Length>,Solid>')
        trace=w['wireframe']['program_trace']
        self.assertEqual(sum(c['source_path']=='User Library/SplineWing/SplineWing.mt' for c in trace),1)
        self.assertEqual(sum(c['operation']=='clipSolidByPlane' for c in trace),12)

    def test_count_changes_geometry_and_invalid_spacing_is_rejected(self):
        changed=edit_configuration(LIBRARY,dict(source_path=MODEL,source=self.base['source'],parameter='ribCount',expression='3'))
        values=changed['wireframe']['port_results']['make_output']
        self.assertEqual(values['stations'],[-1.25,-2.5,-3.75]);self.assertEqual(len(values['ribs']),3)
        with self.assertRaisesRegex(ValueError,'check failed'):
            edit_configuration(LIBRARY,dict(source_path=MODEL,source=self.base['source'],parameter='ribThickness',expression='1 m'))

    def test_save_reopen_retains_ribs_stations_visibility_and_layout(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-tmp') as temporary:
            library=Path(temporary)
            shutil.copytree(LIBRARY/'Standard Library',library/'Standard Library')
            shutil.copytree(LIBRARY/'User Library/SplineWing',library/'User Library/SplineWing')
            w=authored_workspace(library,MODEL)
            changed=edit_configuration(library,dict(source_path=MODEL,source=w['source'],parameter='ribCount',expression='3'))
            positions={'body:algorithm.ribs':{'x':850,'y':210}}
            save_source(library,MODEL,changed['source'],w['content_hash'],node_positions=positions)
            reopened=authored_workspace(library,MODEL)
            self.assertIn('input Integer ribCount',reopened['source'])
            self.assertEqual(reopened['wireframe']['port_results']['make_output']['stations'],[-1.25,-2.5,-3.75])
            self.assertEqual([m['vertices'] for m in reopened['wireframe']['meshes']],[m['vertices'] for m in changed['wireframe']['meshes']])
            self.assertEqual(reopened['layout_positions']['body:algorithm.ribs'],positions['body:algorithm.ribs'])


if __name__=='__main__':unittest.main()
