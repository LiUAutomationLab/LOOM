"""Modelling-intent tests: modify only MT, observe independently checked geometry."""
from pathlib import Path
import copy
import math
import tempfile
import unittest
from unittest.mock import patch

from kg2_methods import compile_catalog, parse_mt
from mt_descriptor import parse_descriptor
from mt_descriptor_compile import compile_descriptor
from mt_compute import ComputeRuntime, Datum
from mt_index_extract import extract
from studio_source_editing import authored_workspace, save_source

ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / 'model_library'
B1 = 'User Library/GrasshopperBenchmarks/B1VariableThicknessPipe.mt'
LAW = 'Standard Library/Collections/LinearStations.mt'
SECTION = 'Standard Library/Geometry/05Profiles/CircularSection.mt'
SECTIONS = 'Standard Library/Geometry/05Profiles/CircularSections.mt'
MAPPER = 'Standard Library/Geometry/05Profiles/StationToProfile.mt'
FACTOR = 'Standard Library/Collections/Math/SinusoidalFactor.mt'


class ComputeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = compile_catalog(LIBRARY)
        cls.source = (LIBRARY / B1).read_text(encoding='utf-8')

    def model(self, changes=None):
        catalog = compile_catalog(LIBRARY, source_overrides=changes or {})
        self.assertFalse(catalog['problems'])
        with patch('studio_library_workspace.compile_catalog', return_value=catalog):
            workspace = authored_workspace(LIBRARY, B1, self.source)
        error = workspace.get('compilation_error') or workspace.get('evaluation_error')
        if error:
            raise ValueError(error)
        return workspace

    def test_no_authored_compatibility_output_or_b1_native_dispatch(self):
        from mt_value_evaluator import OPERATIONS
        self.assertTrue({'linearStations', 'stationPairs', 'sortStations', 'circularSections'}.isdisjoint(OPERATIONS))
        for relative in [LAW, SECTION, SECTIONS, 'Standard Library/Collections/StationPairs.mt', 'Standard Library/Collections/SortStations.mt']:
            source = (LIBRARY / relative).read_text(encoding='utf-8')
            self.assertNotIn('output GeometryCollection', source)
            self.assertNotIn('operation ', source)
            record = parse_mt(LIBRARY / relative, LIBRARY, source=source)
            self.assertTrue(record['methods'][0]['selectable'])
            self.assertIn(record['methods'][0]['operation'], {'mtCompute', 'compositePointLine'})
            self.assertIsNotNone(record['methods'][0].get('mt_body'))

    def test_mt_radius_law_replacement_changes_kernel_area(self):
        source = (LIBRARY / FACTOR).read_text(encoding='utf-8').replace(
            'right = algorithm.wave.value', 'right = inputs.fraction')
        model = self.model({FACTOR: source})
        profiles = model['wireframe']['port_results']['make_output']['sections']
        self.assertEqual(len(profiles), 7)
        for i, profile in enumerate(profiles):
            self.assertAlmostEqual(profile['radius'], 1 + 0.3*i/6)
        expected = sum(math.pi * (a['radius'] + b['radius']) * math.hypot(
            b['center'][0]-a['center'][0], b['radius']-a['radius']) for a, b in zip(profiles, profiles[1:]))
        self.assertAlmostEqual(model['wireframe']['meshes'][0]['area'], expected, places=6)
        self.assertNotAlmostEqual(expected, self.model()['wireframe']['meshes'][0]['area'], places=2)

    def test_mt_spacing_law_changes_actual_native_sections(self):
        source = (LIBRARY / LAW).read_text(encoding='utf-8').replace('items = algorithm.fractions.results;', 'items = [fraction * fraction for fraction in algorithm.fractions.results];', 1)
        model = self.model({LAW: source})
        profiles = model['wireframe']['port_results']['make_output']['sections']
        from geometry_backend import loft_shape
        from OCP.BRepAlgoAPI import BRepAlgoAPI_Section
        from OCP.gp import gp_Pln, gp_Pnt, gp_Dir
        from OCP.TopAbs import TopAbs_EDGE
        from OCP.TopExp import TopExp_Explorer
        from OCP.TopoDS import TopoDS
        from OCP.BRepAdaptor import BRepAdaptor_Curve
        shape = loft_shape(profiles)
        for i, profile in enumerate(profiles):
            self.assertAlmostEqual(profile['center'][0], 10*(i/6)**2)
        x, radius = profiles[3]['center'][0], profiles[3]['radius']
        section = BRepAlgoAPI_Section(shape, gp_Pln(gp_Pnt(x, 0, 0), gp_Dir(1, 0, 0)), False)
        section.Build()
        edges = TopExp_Explorer(section.Shape(), TopAbs_EDGE)
        self.assertTrue(edges.More())
        while edges.More():
            curve = BRepAdaptor_Curve(TopoDS.Edge_s(edges.Current()))
            point = curve.Value((curve.FirstParameter()+curve.LastParameter())/2)
            self.assertAlmostEqual(point.X(), 2.5, places=6)
            self.assertAlmostEqual(math.hypot(point.Y(), point.Z()), radius, places=6)
            edges.Next()

    def test_mt_low_level_coordinate_edit_moves_mesh_off_world_axis(self):
        source = (LIBRARY / SECTION).read_text(encoding='utf-8').replace('center.y = 0 m;', 'center.y = 2 m;').replace('center.z = 0 m;', 'center.z = -3 m;')
        model = self.model({SECTION: source})
        profiles = model['wireframe']['port_results']['make_output']['sections']
        self.assertTrue(all(p['center'][1:] == [2, -3] for p in profiles))
        bounds = model['wireframe']['meshes'][0]['bounds']
        self.assertAlmostEqual((bounds[1]+bounds[4])/2, 2, places=6)
        self.assertAlmostEqual((bounds[2]+bounds[5])/2, -3, places=6)
        self.assertTrue(model['wireframe']['meshes'][0]['valid'])

    def test_mt_can_move_the_same_model_to_z_axis_without_python_edit(self):
        section = (LIBRARY / SECTION).read_text(encoding='utf-8').replace(
            'center.x = inputs.position;', 'center.x = 0 m;').replace('center.z = 0 m;', 'center.z = inputs.position;')
        pairs = 'Standard Library/Collections/StationPairs.mt'
        source = (LIBRARY / pairs).read_text(encoding='utf-8').replace('normal: [1, 0, 0]', 'normal: [0, 0, 1]')
        model = self.model({SECTION: section, pairs: source})
        profiles = model['wireframe']['port_results']['make_output']['sections']
        self.assertEqual(profiles[-1]['center'], [0, 0, 10])
        self.assertEqual(profiles[-1]['normal'], [0, 0, 1])
        bounds = model['wireframe']['meshes'][0]['bounds']
        self.assertAlmostEqual(bounds[2], 0, places=6)
        self.assertAlmostEqual(bounds[5], 10, places=6)
        self.assertTrue(model['wireframe']['meshes'][0]['valid'])

    def test_kernel_options_are_authored_in_mt(self):
        relative = 'Standard Library/Geometry/07Operations/LoftSurface.mt'
        source = (LIBRARY / relative).read_text(encoding='utf-8').replace('ruled = true', 'ruled = false')
        model = self.model({relative: source})
        self.assertEqual(model['wireframe']['meshes'][0]['kind'], 'open shell')
        self.assertTrue(model['wireframe']['meshes'][0]['valid'])

    def test_map_invokes_existing_mt_primitives_with_traceable_bindings(self):
        model = self.model()
        trace = model['wireframe']['program_trace']
        for operation in ['pointXYZ', 'planeThroughPointNormal', 'circleProfile']:
            calls = [row for row in trace if row['operation'] == operation]
            self.assertEqual(len(calls), 7)
            self.assertTrue(all(row['declared_at']['source_path'] == SECTION for row in calls))
        circles = [row for row in trace if row['operation'] == 'circleProfile']
        profiles = model['wireframe']['port_results']['make_output']['sections']
        for i, (call, profile) in enumerate(zip(circles, profiles)):
            self.assertIn(f'each_item[{i}].algorithm.result.invoke.section.circle', call['instance_path'])
            self.assertEqual(call['inputs']['centerPoint']['coordinates'], profile['center'])
            chain = [row['source_path'] for row in profile['mt_call_chain']]
            self.assertIn(SECTION, chain)
            self.assertIn(SECTIONS, chain)
            self.assertIn('Standard Library/Geometry/05Profiles/CircleProfile.mt', chain)

    def add_method(self, source, class_name):
        catalog = copy.deepcopy(self.catalog)
        path = LIBRARY / ('User Library/ComputeProof/' + class_name + '.mt')
        record = parse_mt(path, LIBRARY, source=source)
        catalog['methods'].extend(record['methods'])
        return catalog

    def test_same_map_language_runs_unrelated_existing_point_offset_mt(self):
        source = '''MT OffsetPoints {
          methodSignature { input Length spacing; output List<Point> points source geometry.points; }
          geometry { compute {
            module Geometry.Points.PointXYZ origin { x = 1 m; y = 2 m; z = 3 m; };
            map Geometry.Points.PointOffset offsets over range(4) as i {
              referencePoint = origin.point; dx = inputs.spacing * i; dy = 0 m; dz = 0 m;
            };
            let List<Point> points = [item.point for item in offsets];
          } }
        }'''
        catalog = self.add_method(source, 'OffsetPoints')
        caller = '''MT DifferentModel { geometry {
          frame CoordinateFrame localFrame { translation [0 m,0 m,0 m]; rotation [0,0,0,1]; scale [1,1,1]; }
          module ComputeProof.OffsetPoints chain { spacing = 500 mm; };
        } }'''
        model = compile_descriptor(parse_descriptor(caller), catalog)
        self.assertEqual([p['coordinates'] for p in model['wireframe']['points']],
                         [[1, 2, 3], [1.5, 2, 3], [2, 2, 3], [2.5, 2, 3]])
        self.assertEqual(sum(row['operation'] == 'pointOffset' for row in model['wireframe']['program_trace']), 4)

    def test_invalid_mt_units_unknown_symbols_and_bounds_report_source(self):
        original = (LIBRARY / LAW).read_text(encoding='utf-8')
        for before, after, message in [
            ('algorithm.lengthInput.value);', '90 deg);', 'cannot bind'),
            ('count = algorithm.countInput.value;', 'count = 5000;', 'limit'),
            ('items = algorithm.fractions.results;', 'items = [item[100] for item in algorithm.fractions.results];', 'ordered list'),
            ('items = algorithm.fractions.results;', 'items = [missing * item for item in algorithm.fractions.results];', 'Unknown MT'),
            ('right = 1;', 'right = inputs.count;', 'division by zero')]:
            with self.subTest(after=after), self.assertRaisesRegex(ValueError, message) as error:
                self.model({LAW: original.replace(before, after)})

    def test_ordered_map_is_not_repeat_last_and_sort_is_source_controlled(self):
        original = (LIBRARY / MAPPER).read_text(encoding='utf-8')
        changed = original.replace('radius = inputs.item.radius;', 'radius = inputs.item.radius * 2;')
        profiles = self.model({MAPPER: changed})['wireframe']['port_results']['make_output']['sections']
        baseline = self.model()['wireframe']['port_results']['make_output']['sections']
        self.assertEqual([p['radius'] for p in profiles], [2*p['radius'] for p in baseline])
        self.assertEqual([p['source_item']['index'] for p in profiles], list(range(7)))

    def test_compute_kg_contains_expressions_and_map_instead_of_opaque_metadata(self):
        for relative in [LAW]:
            source = (LIBRARY / relative).read_text(encoding='utf-8')
            elements, bindings, diagnostics = extract(source, parse_mt(LIBRARY / relative, LIBRARY, source=source))
            self.assertFalse(diagnostics)
            self.assertTrue(any(e['kind'] == 'Module' and e['construction_name'] == 'Collections.Loop<Integer,Real>' for e in elements))
            self.assertTrue(any(b['target_slot'] == 'method' for b in bindings))
            self.assertTrue(any(e['kind']=='BoundMethod' and e['construction_name'].startswith('Collections.Math.') for e in elements))
            self.assertTrue(any(e['section'] == 'algorithm' for e in elements))
        source = (LIBRARY/MAPPER).read_text(encoding='utf-8')
        elements, bindings, diagnostics = extract(source,parse_mt(LIBRARY/MAPPER,LIBRARY,source=source))
        self.assertFalse(diagnostics)
        self.assertTrue(any(e['kind']=='Module' and e['section']=='algorithm' and e['construction_name']=='Geometry.Profiles.CircularSection' for e in elements))
        self.assertTrue(any(b['target_slot']=='radius' for b in bindings))

    def test_invalid_map_class_and_recursive_calls_fail_instead_of_fabricating_geometry(self):
        source = (LIBRARY / MAPPER).read_text(encoding='utf-8').replace('Geometry.Profiles.CircularSection', 'Missing.Circle')
        with self.assertRaisesRegex(ValueError, 'Unavailable|Unsupported'):
            self.model({MAPPER: source})
        source = '''MT Loop {
          methodSignature { output List<Length> values source geometry.child.values; }
          geometry { compute { module ComputeProof.Loop child {}; } }
        }'''
        catalog = self.add_method(source, 'Loop')
        definition = next(m for m in catalog['methods'] if m['source_path'] == 'User Library/ComputeProof/Loop.mt')
        with self.assertRaisesRegex(ValueError, 'Cyclic'):
            ComputeRuntime(catalog).call(definition, {}, 'loop')

    def test_body_does_not_silently_ignore_nonidentity_frames(self):
        source = (LIBRARY / SECTION).read_text(encoding='utf-8')
        changed = source.replace('  algorithm {', '  geometry { frame CoordinateFrame extra { translation [1 m,0 m,0 m]; } }\n  algorithm {')
        with self.assertRaisesRegex(ValueError, 'canonical|legacy'):
            parse_mt(LIBRARY / SECTION, LIBRARY, source=changed)

    def test_saved_mt_law_reload_is_the_only_persisted_change(self):
        # Save a real MT dependency, construct a fresh catalogue and evaluate the caller.
        import shutil
        with tempfile.TemporaryDirectory(dir=ROOT / '.test-tmp') as folder:
            library = Path(folder) / 'model_library'
            shutil.copytree(LIBRARY, library)
            before = authored_workspace(library, FACTOR)
            source = before['source'].replace('right = algorithm.wave.value', 'right = inputs.fraction')
            save_source(library, FACTOR, source, before['content_hash'])
            model = authored_workspace(library, B1)
            self.assertFalse(model['compilation_error'])
            self.assertFalse(model['warnings'])
            self.assertAlmostEqual(model['wireframe']['port_results']['make_output']['sections'][-1]['radius'], 1.3)
            with (library / FACTOR).open(encoding='utf-8', newline='') as handle:
                self.assertEqual(handle.read(), source)


if __name__ == '__main__':
    unittest.main()
