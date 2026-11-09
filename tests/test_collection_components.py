"""Generic library calls, real graph editing, source persistence and native B1 proof."""
import copy
import math
from pathlib import Path
import shutil
import tempfile
import unittest

from kg2_methods import compile_catalog, parse_mt
from mt_descriptor import parse_descriptor
from mt_descriptor_compile import compile_descriptor
from studio_collection_editing import edit_collection_call
from studio_parameter_controls import edit_input_control
from studio_body_editing import edit_module
from studio_source_editing import authored_workspace, project_source, save_source

ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / 'model_library'
LINEAR = 'Standard Library/Collections/LinearStations.mt'
SECTIONS = 'Standard Library/Geometry/05Profiles/CircularSections.mt'
B1 = 'User Library/GrasshopperBenchmarks/B1VariableThicknessPipe.mt'
MAPPER = 'Standard Library/Collections/Loops/LoopStationsToProfiles.mt'
ADAPTER = 'Standard Library/Geometry/05Profiles/StationToProfile.mt'


class CollectionComponentTests(unittest.TestCase):
    def compile(self, source, additions=()):
        catalog = compile_catalog(LIBRARY)
        for name, text in additions:
            catalog['methods'].extend(parse_mt(LIBRARY / ('User Library/CollectionProof/' + name + '.mt'), LIBRARY, source=text)['methods'])
        return compile_descriptor(parse_descriptor(source), catalog), catalog

    def test_map_is_a_library_component_and_lists_each_named_output(self):
        target = '''MT ScalarPair {
          methodSignature { input Integer amount; output Integer original source geometry.keep.difference;
            output Integer doubled source geometry.twice.difference; }
          geometry {
            frame CoordinateFrame localFrame { translation [0 m,0 m,0 m]; rotation [0,0,0,1]; scale [1,1,1]; }
            module Collections.Math.SubtractInteger keep { left = inputs.amount; right = 0; };
            module Collections.Math.SubtractInteger twice { left = inputs.amount; right = -inputs.amount; };
          }
        }'''
        source = '''MT Proof { geometry {
          frame CoordinateFrame localFrame { translation [0 m,0 m,0 m]; rotation [0,0,0,1]; scale [1,1,1]; }
          module Collections.LegacyMap repeated { itemType = Integer; items = [3,1,4]; method = CollectionProof.ScalarPair;
            bindings = {amount: item}; };
          module Collections.Count size { itemType = Integer; items = geometry.repeated.original; };
        } }'''
        model, catalog = self.compile(source, [('ScalarPair', target)])
        self.assertFalse(model['warnings'])
        results = model['wireframe']['port_results']['realize_repeated']
        self.assertEqual(results, {'original': [3,1,4], 'doubled': [6,2,8]})
        self.assertEqual(model['wireframe']['port_results']['realize_size']['count'], 3)
        definition = next(m for m in catalog['methods'] if m.get('collection', {}).get('method') == 'CollectionProof.ScalarPair')
        self.assertEqual({p['name']:p['type'] for p in definition['method_signature']['outputs']},
                         {'original': 'List<Integer>', 'doubled': 'List<Integer>'})
        self.assertEqual(definition['source_path'], 'Standard Library/Collections/LegacyMap.mt')

    def test_map_reuses_unrelated_geometry_primitives(self):
        source = '''MT PointProof { geometry {
          frame CoordinateFrame localFrame { translation [0 m,0 m,0 m]; rotation [0,0,0,1]; scale [1,1,1]; }
          module Collections.LegacyMap points { itemType = Length; items = [0 m,1 m,2 m]; method = Geometry.Points.PointXYZ;
            bindings = {x: item, y: 0 m, z: 0 m}; };
          module Collections.LegacyMap moved { itemType = Point; items = geometry.points.point; method = Geometry.Points.PointOffset;
            bindings = {referencePoint: item, dx: 2 m, dy: 0 m, dz: 0 m}; };
        } }'''
        model, _ = self.compile(source)
        self.assertFalse(model['warnings'])
        self.assertEqual([p['coordinates'] for p in model['wireframe']['port_results']['realize_moved']['point']],
                         [[2,0,0],[3,0,0],[4,0,0]])

    def test_linear_and_section_calls_use_the_real_editable_recipe(self):
        workspace=authored_workspace(LIBRARY,LINEAR)
        self.assertFalse(workspace['warnings']);self.assertFalse(workspace['collection_calls'])
        self.assertEqual(workspace['body_graph']['basis'],'MT source control flow')
        maps=[n for n in workspace['body_graph']['nodes'] if (n.get('class_source_path') or '').endswith('/Map.mt')]
        self.assertEqual(len(maps),4)
        self.assertTrue(all('bind(Collections.Math.' in n['bindings']['method'] for n in maps))
        self.assertEqual(sum(bool(n.get('parameter_control')) for n in workspace['body_graph']['nodes']),4)
        workspace=authored_workspace(LIBRARY,SECTIONS)
        self.assertFalse(workspace['collection_calls'])
        self.assertEqual(workspace['body_graph']['basis'],'MT source control flow')
        self.assertEqual([n for n in workspace['body_graph']['nodes'] if n['kind']=='Module'][1]['class_source_path'],MAPPER)

    def test_default_native_geometry_is_unchanged_and_count_is_measured(self):
        workspace = authored_workspace(LIBRARY, B1)
        self.assertFalse(workspace['warnings'])
        result = workspace['wireframe']['port_results']['make_output']
        self.assertEqual(result['count'], len(result['stations']))
        for i, profile in enumerate(result['sections']):
            self.assertAlmostEqual(profile['center'][0], 10*i/6)
            self.assertAlmostEqual(profile['radius'], 1 + .3*math.sin(2*math.pi*i/6))
        mesh = workspace['wireframe']['meshes'][0]
        self.assertTrue(mesh['valid'])
        self.assertEqual(mesh['face_count'], 6)
        self.assertAlmostEqual(mesh['area'], 63.33773628762535, places=6)

    def test_node_shared_input_edit_roundtrips_twice(self):
        workspace=authored_workspace(LIBRARY,LINEAR)
        for value in ['20 m','15 m']:
            workspace=edit_input_control(LIBRARY,dict(source_path=LINEAR,source=workspace['source'],node_id='body:algorithm.lengthInput',expression=value))
            self.assertFalse(workspace['warnings'])
            self.assertIn('parameter Length length domain [0.01 m, 100 m] default '+value,workspace['source'])
            again=authored_workspace(LIBRARY,LINEAR,workspace['source'])
            self.assertEqual(again['body_graph'],workspace['body_graph'])
            self.assertEqual(again['wireframe']['port_results']['make_output']['positions'][-1],float(value.split()[0]))

    def test_canvas_binding_edit_saved_dependency_drives_native_b1(self):
        with tempfile.TemporaryDirectory(dir=ROOT / '.test-tmp') as folder:
            library = Path(folder) / 'model_library'
            shutil.copytree(LIBRARY, library)
            workspace = authored_workspace(library, ADAPTER)
            row = next(n for n in workspace['body_graph']['nodes'] if (n.get('class_source_path') or '').endswith('/CircularSection.mt'))
            draft = edit_module(library, {'source_path':ADAPTER,'source':workspace['source'],'scope':'algorithm','symbol':'section',
                'bindings':{**row['bindings'],'radius':'inputs.item.radius * 2'}})
            self.assertIn('radius = inputs.item.radius * 2;', draft['source'])
            self.assertEqual((library / ADAPTER).read_text(encoding='utf-8'), workspace['source'].replace('\r\n','\n'))
            save_source(library, ADAPTER, draft['source'], workspace['content_hash'])
            reloaded = authored_workspace(library, B1)
            self.assertFalse(reloaded['warnings'])
            self.assertAlmostEqual(reloaded['wireframe']['port_results']['make_output']['sections'][0]['radius'], 2)
            self.assertTrue(reloaded['wireframe']['meshes'][0]['valid'])
            self.assertNotAlmostEqual(reloaded['wireframe']['meshes'][0]['area'], 63.33773628762535)

    def test_canvas_can_add_a_map_without_rewriting_other_source(self):
        # Explicit compatibility fixture; the installed LinearStations uses generic Map.
        source='''MT LinearStations {
          // Preserve this user comment
          geometry {
            frame CoordinateFrame localFrame { translation [0 m,0 m,0 m]; rotation [0,0,0,1]; scale [1,1,1]; }
            module Collections.LegacyMap fractions { itemType = Integer; items = [0,1];
              method = Collections.Math.DivideInteger; bindings = {numerator:item,denominator:1}; };
          }
        }'''
        edited=edit_collection_call(LIBRARY,dict(source_path=LINEAR,source=source,symbol='proof',item_type='Real',items='geometry.fractions.quotient',method='Collections.Math.ScaleLength',bindings={'length':'2 m','factor':'item'}))
        self.assertIn('// Preserve this user comment',edited['source'])
        self.assertEqual(edited['wireframe']['port_results']['realize_proof']['scaled'][-1],2)
        self.assertIn('module Collections.LegacyMap proof',edited['source'])
        recipe=copy.deepcopy(edited['recipe'])
        instance=next(m for m in recipe['methods'] if m['id']=='realize_proof')
        recipe['methods'].remove(instance)
        recipe['objects']=[o for o in recipe['objects'] if o['id']!=instance['output_object_id']]
        removed=project_source(LIBRARY,dict(source_path=LINEAR,source=edited['source'],geometry=edited['geometry'],recipe=recipe))
        self.assertNotIn('module Collections.LegacyMap proof',removed['source'])

    def test_invalid_bindings_types_scopes_and_nested_results_are_rejected(self):
        workspace = authored_workspace(LIBRARY, ADAPTER)
        row = next(n for n in workspace['body_graph']['nodes'] if (n.get('class_source_path') or '').endswith('/CircularSection.mt'))
        for field, expression, message in [('radius', 'inputs.item.normal[0]', 'cannot bind'),
                ('radius', 'inputs.item.missing', 'no declared field'), ('radius', 'inputs.item.radius * configuration.factor', 'no declared field')]:
            with self.subTest(expression=expression), self.assertRaisesRegex(ValueError, message):
                edit_module(LIBRARY,{'source_path':ADAPTER,'source':workspace['source'],'scope':'algorithm','symbol':'section',
                    'bindings':{**row['bindings'],field:expression}})

    def test_empty_map_and_strict_collection_shape(self):
        source = '''MT Empty { geometry {
          frame CoordinateFrame localFrame { translation [0 m,0 m,0 m]; rotation [0,0,0,1]; scale [1,1,1]; }
          module Collections.LegacyMap values { itemType = Real; items = []; method = Collections.Math.ScaleLength;
            bindings = {length: 1 m, factor: item}; };
        } }'''
        model, _ = self.compile(source)
        self.assertEqual(model['wireframe']['port_results']['realize_values']['scaled'], [])
        with self.assertRaisesRegex(ValueError, 'ordered list'):
            self.compile(source.replace('items = []', 'items = 1'))

    def test_legacy_composites_and_nested_results_are_not_offered_as_callable(self):
        catalog = compile_catalog(LIBRARY)
        rectangle = next(m for m in catalog['methods'] if m['mt_name'] == 'RectangleProfile2')
        self.assertFalse(rectangle['collection_callable'])
        source = '''MT Nested { geometry {
          frame CoordinateFrame localFrame { translation [0 m,0 m,0 m]; rotation [0,0,0,1]; scale [1,1,1]; }
          module Collections.LegacyMap values { itemType = Integer; items = [2,3]; method = Collections.Range;
            bindings = {start: 0, step: 1, count: item}; };
        } }'''
        with self.assertRaisesRegex(ValueError, 'nested collection'):
            self.compile(source)


if __name__ == '__main__': unittest.main()
