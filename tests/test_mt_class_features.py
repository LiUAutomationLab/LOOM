"""Executable inheritance and replaceable components in the MT library."""
import math
import shutil
import tempfile
import unittest
from pathlib import Path

from geometry_closed_surfaces import closed_surface_solid
from geometry_mesh import read_native_solid
from kg2_methods import compile_catalog, parse_mt
from mt_composites import method_class
from mt_compute import ComputeRuntime, plain, wrap
from mt_knowledge import KnowledgeIndex
from mt_source_document import content_hash, read_source, replace_section, sections
from mt_structure_contract import validate_structure
from studio_configuration import edit_replacement, redeclare_source
from studio_source_editing import authored_workspace, save_source

ROOT = Path(__file__).resolve().parents[1] / 'model_library'
WING = 'User Library/WingTutorial/'
CIRCLE = 'Standard Library/Geometry/05Profiles/CircularSection.mt'
OFFSET = 'Standard Library/Geometry/02Points/PointFromOrigin.mt'
AIRFOIL_PROFILE = 'Standard Library/Geometry/05Profiles/TangentAirfoilProfile.mt'
AIRFOIL_INTERFACE = 'Geometry.Interfaces.AirfoilSectionConstructor'


def evaluate(catalog, name, **inputs):
    method = method_class(catalog, name)
    types = {row['name']: row['type'] for row in method['method_signature']['value_inputs']}
    runtime = ComputeRuntime(catalog)
    result = runtime.call(method, {key: wrap(value, types[key]) for key, value in inputs.items()}, 'preview')
    return plain(result), runtime.trace


class MTClassFeatureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = compile_catalog(ROOT)

    def test_standard_library_catalogue_and_legacy_alias(self):
        standard = {p.relative_to(ROOT).as_posix() for p in (ROOT / 'Standard Library').rglob('*.mt')}
        catalog = compile_catalog(ROOT, allowed_paths=standard)
        self.assertEqual(catalog['problems'], [])
        self.assertEqual({row['source_path'] for row in catalog['templates']}, standard)
        circle = method_class(catalog, 'Geometry.Profiles.CircularSection')
        self.assertEqual(circle['class_features']['slots']['center']['default'], 'Geometry.Points.PointXYZ')
        alias = method_class(catalog, 'Collections.Maps.MapStationsToProfiles')
        original = method_class(catalog, 'Collections.Loops.LoopStationsToProfiles')
        self.assertTrue(alias['deprecated'])
        self.assertEqual(alias['method_signature'], original['method_signature'])
        self.assertEqual(evaluate(catalog, 'Collections.Maps.MapStationsToProfiles')[0], {'results': []})
        values = {'start': 7, 'step': -2, 'count': 4}
        self.assertEqual(evaluate(catalog, 'Collections.Series', **values)[0], {'values': [7, 5, 3, 1]})
        contract = validate_structure(read_source(ROOT / 'Standard Library/Collections/Series.mt'), catalog=catalog)
        self.assertEqual(contract['outputs'][0]['type'], 'List<Integer>')

    def test_inherited_rib_has_two_exact_through_holes(self):
        from OCP.BRepClass3d import BRepClass3d_SolidClassifier
        from OCP.TopAbs import TopAbs_IN, TopAbs_OUT
        from OCP.gp import gp_Pnt

        plain_rib, _ = evaluate(self.catalog, 'WingTutorial.WingRib')
        lightened, trace = evaluate(self.catalog, 'WingTutorial.LightenedRib')
        plain_rib, lightened = plain_rib['solid'], lightened['solid']
        self.assertTrue(plain_rib['closed'] and lightened['closed'])
        self.assertGreater(lightened['volume'], 0)
        self.assertAlmostEqual(plain_rib['volume'] - lightened['volume'], 2 * math.pi * 0.04**2 * 0.02, places=10)
        for before, after in zip(plain_rib['bounds'], lightened['bounds']):
            self.assertAlmostEqual(before, after, places=7)
        shape = read_native_solid(lightened, 'LightenedRib')
        original = read_native_solid(plain_rib, 'WingRib')
        for fraction in (0.32, 0.57):
            x = 2.5 * math.tan(math.radians(30)) + fraction * 2.5
            for y in (-2.498, -2.49, -2.482):
                point = gp_Pnt(x, y, 0)
                self.assertEqual(BRepClass3d_SolidClassifier(original, point, 1e-7).State(), TopAbs_IN)
                self.assertEqual(BRepClass3d_SolidClassifier(shape, point, 1e-7).State(), TopAbs_OUT)
        inherited = next(row for row in trace if row['instance_path'] == 'preview.rib')
        self.assertEqual(inherited['declared_at']['source_path'], WING + 'WingRib.mt')

    def test_two_rib_types_open_as_one_loom_model(self):
        workspace = authored_workspace(ROOT, WING + 'RibVariants.mt')
        self.assertFalse(workspace.get('evaluation_error'))
        meshes = workspace['wireframe']['meshes']
        self.assertEqual({row['id'].split('.')[-1] for row in meshes}, {'plainRib', 'lightenedRib'})
        self.assertTrue(all(row['closed'] and row['triangles'] for row in meshes))

    def test_wing_redeclaration_preserves_ports_and_changes_closed_geometry(self):
        standard, _ = evaluate(self.catalog, 'WingTutorial.WingSkin')
        thin, trace = evaluate(self.catalog, 'WingTutorial.ThinWingSkin')
        self.assertEqual(set(standard), set(thin))
        plain_volume = closed_surface_solid(list(standard.values()))['volume']
        thin_volume = closed_surface_solid(list(thin.values()))['volume']
        self.assertGreater(thin_volume, 0)
        self.assertLess(thin_volume, plain_volume)
        chosen = {row['instance_path']: row['class'] for row in trace}
        self.assertEqual(chosen['preview.root'], 'ThinAirfoilSection')
        self.assertEqual(chosen['preview.tip'], 'ThinAirfoilSection')

    def test_airfoil_implements_binds_the_interface_to_real_geometry(self):
        profile = read_source(ROOT / AIRFOIL_PROFILE)
        resolved = parse_mt(ROOT / AIRFOIL_PROFILE, ROOT, source=profile)
        self.assertEqual(resolved['class_features']['implements'], [AIRFOIL_INTERFACE])
        outputs, _ = evaluate(self.catalog, 'Geometry.Profiles.TangentAirfoilProfile')
        self.assertEqual(set(outputs), {'upper', 'lower'})
        workspace = authored_workspace(ROOT, AIRFOIL_PROFILE)
        self.assertEqual(len(workspace['wireframe']['curves']), 2)
        for name, bad, error in [
            ('missing port', profile.replace('station source configuration.station;', ''), 'missing station'),
            ('input type', profile.replace('chord source configuration.chord;', 'chord source configuration.upperStrength;'),
             'configuration.upperStrength must declare type Length'),
            ('output type', profile.replace('upper source algorithm.upper.spline;', 'upper source algorithm.leadingEdge.point;'),
             'output upper has incompatible type'),
            ('unbound output', profile.replace('upper source algorithm.upper.spline;', 'upper source algorithm.unconnected_upper;'),
             'Unknown MT symbol algorithm.unconnected_upper'),
        ]:
            with self.subTest(name=name):
                catalog = compile_catalog(ROOT, source_overrides={AIRFOIL_PROFILE: bad})
                self.assertTrue(any(error in problem for problem in catalog['problems']), catalog['problems'])
                with self.assertRaisesRegex(ValueError, error):
                    authored_workspace(ROOT, AIRFOIL_PROFILE, bad)

    def test_interface_impact_rechecks_manual_drafts_and_versions_only_the_contract(self):
        from mt_identity import class_details
        from studio_interface_impact import interface_version_source, preview_interface_impact
        from studio_server import create_file

        with tempfile.TemporaryDirectory() as temporary:
            library = Path(temporary) / 'model_library'
            shutil.copytree(ROOT / 'Standard Library', library / 'Standard Library')
            shutil.copytree(ROOT / WING, library / WING)
            index = KnowledgeIndex(library)
            path = 'Standard Library/Geometry/01Interfaces/AirfoilSectionConstructor.mt'
            saved = read_source(library / path)
            original = {file: content_hash(read_source(file)) for file in library.rglob('*.mt')}
            base = {'source_path': path, 'content_hash': content_hash(saved)}
            metadata = saved.replace('Two airfoil splines', 'An upper and a lower airfoil spline')
            self.assertEqual(preview_interface_impact(library, index, {**base, 'source': metadata}),
                             {'changes': [], 'models': []})
            proposed = saved.replace('input Length chord;', 'input Real camber;\n      input Length chord;')
            report = preview_interface_impact(library, index, {**base, 'source': proposed})
            self.assertEqual(report['changes'], [{'direction': 'input', 'name': 'camber', 'before': None, 'after': 'Real'}])
            rows = {row['source_path']: row for row in report['models']}
            self.assertIn('missing camber', rows[AIRFOIL_PROFILE]['diagnostics'][0])
            self.assertEqual(rows[WING + 'ConfigurableWingSkin.mt']['compilation'], 'Blocked')
            with self.assertRaisesRegex(ValueError, 'Use Interface impact'):
                save_source(library, path, proposed, base['content_hash'])

            drafts = {}
            for file in (AIRFOIL_PROFILE, WING + 'AirfoilSection.mt', WING + 'ThinAirfoilSection.mt'):
                drafts[file] = read_source(library / file).replace('      chord source', '      camber source configuration.camber;\n      chord source')
                drafts[file] = drafts[file].replace('  configuration {', '  configuration {\n    parameter Real camber default 0;')
            file = WING + 'WingSkin.mt'
            drafts[file] = read_source(library / file).replace('    root.chord =', '    root.camber = 0;\n    root.chord =')
            drafts[file] = drafts[file].replace('    tip.chord =', '    tip.camber = 0;\n    tip.chord =')
            report = preview_interface_impact(library, index, {**base, 'source': proposed, 'drafts': drafts})
            rows = {row['source_path']: row for row in report['models']}
            for file in (AIRFOIL_PROFILE, WING + 'WingSkin.mt', WING + 'ConfigurableWingSkin.mt'):
                self.assertEqual(rows[file]['compilation'], 'Passed', rows[file])
                self.assertEqual(rows[file]['geometry'], 'Evaluated', rows[file])

            target, version = interface_version_source(library / path, proposed, base['content_hash'])
            relative = target.relative_to(library).as_posix()
            created = create_file(library, relative, version)
            self.assertEqual(target.stem, 'AirfoilSectionConstructorV2')
            self.assertNotEqual(created['entry']['class_id'], class_details(saved, 'standard', AIRFOIL_INTERFACE, (library / path).stem)['class_id'])
            self.assertIn('input Real camber;', read_source(target))
            self.assertEqual({file: content_hash(read_source(file)) for file in original}, original)
            self.assertEqual(interface_version_source(library / path, proposed, base['content_hash'])[0].stem,
                             'AirfoilSectionConstructorV3')
            with self.assertRaisesRegex(ValueError, 'changed on disk'):
                interface_version_source(library / path, proposed, 'stale')

    def test_curve_redeclaration_uses_same_rows_with_different_native_curves(self):
        rows = [[{'coordinates': [x, y, z]} for x, y in ((0, 0), (1, 1), (2, 0))]
                for z in (0, 1)]
        smooth, smooth_trace = evaluate(self.catalog, 'Geometry.Curves.InterpolateRows', rows=rows)
        straight, straight_trace = evaluate(self.catalog, 'Geometry.Curves.PolylineRows', rows=rows)
        self.assertEqual(len(smooth['curves']), len(rows))
        self.assertEqual(len(straight['curves']), len(rows))
        for actual, expected in zip(straight['curves'], rows):
            self.assertEqual([point['coordinates'] for point in actual['points']],
                             [point['coordinates'] for point in expected])
            self.assertAlmostEqual(actual['length'], 2 * math.sqrt(2))
        self.assertGreater(smooth['curves'][0]['length'], straight['curves'][0]['length'])
        self.assertEqual(sum(row['class'] == 'InterpolatedCurve' for row in smooth_trace), len(rows))
        calls = [row for row in straight_trace if row['class'] == 'Polyline']
        self.assertEqual(len(calls), len(rows))
        self.assertTrue(all(row['declared_at']['source_path'].endswith('/InterpolateRows.mt') for row in calls))

    def test_tubular_supports_preserve_axes_and_subtract_the_native_core(self):
        params = {'nodes': [{'coordinates': [0, 0, 2]}, {'coordinates': [1, 0, 3]}],
                  'groundZ': 0, 'radius': 0.2}
        solid, _ = evaluate(self.catalog, 'Geometry.Assembly.SupportColumns', **params)
        tubular, trace = evaluate(self.catalog, 'Geometry.Assembly.TubularSupportColumns', **params)
        self.assertEqual(len(tubular['solids']), 2)
        for solid_axis, tubular_axis in zip(solid['axes'], tubular['axes']):
            for endpoint in ('startPoint', 'endPoint'):
                self.assertEqual(solid_axis[endpoint]['coordinates'], tubular_axis[endpoint]['coordinates'])
        for solid_member, tube in zip(solid['solids'], tubular['solids']):
            self.assertTrue(tube['closed'])
            self.assertAlmostEqual(tube['volume'] / solid_member['volume'], 1 - 0.8**2, places=9)
        self.assertEqual(next(row['class'] for row in trace if row['instance_path'] == 'preview.members'),
                         'TubesAlongLines')

    def test_replaceable_standard_point_and_draft_dependency(self):
        args = {'position': 3, 'radius': 2}
        base, _ = evaluate(self.catalog, 'Geometry.Profiles.CircularSection', **args)
        alternate, trace = evaluate(self.catalog, 'WingTutorial.OffsetCircularSection', **args)
        self.assertEqual(base['profile']['center'], [3, 0, 0])
        self.assertEqual(alternate['profile']['center'], base['profile']['center'])
        self.assertEqual(alternate['profile']['radius'], base['profile']['radius'])
        self.assertEqual(next(row['class'] for row in trace if row['instance_path'] == 'preview.center'), 'PointFromOrigin')
        draft = read_source(ROOT / OFFSET).replace('[0 m, 0 m, 0 m]', '[0 m, 0 m, 0.25 m]')
        changed = compile_catalog(ROOT, source_overrides={OFFSET: draft})
        moved, _ = evaluate(changed, 'WingTutorial.OffsetCircularSection', **args)
        self.assertEqual(moved['profile']['center'], [3, 0, 0.25])
        self.assertEqual(read_source(ROOT / OFFSET).count('0.25 m'), 0)

    def test_default_point_slot_preserves_existing_source_edits(self):
        from studio_body_editing import edit_module

        original = read_source(ROOT / CIRCLE)
        draft = edit_module(ROOT, {'source_path': CIRCLE, 'source': original, 'scope': 'algorithm',
                                   'symbol': 'center', 'bindings': {'x': '2 m', 'y': '0 m', 'z': '0 m'}})
        self.assertIn('replaceable module Geometry.Points.PointXYZ center;', draft['source'])
        self.assertEqual(draft['wireframe']['port_results']['make_output']['profile']['center'], [2, 0, 0])
        self.assertEqual(read_source(ROOT / CIRCLE), original)

    def test_replaceable_can_infer_its_interface_and_instance_name(self):
        original = read_source(ROOT / CIRCLE)
        short = original.replace('Geometry.Points.PointXYZ center;', 'Geometry.Points.PointXYZ;')
        short = short.replace('center.', 'PointXYZ.')
        child = WING + 'OffsetCircularSection.mt'
        child_source = read_source(ROOT / child).replace('redeclare center', 'redeclare PointXYZ')
        catalog = compile_catalog(ROOT, source_overrides={CIRCLE: short, child: child_source})
        self.assertFalse(catalog['problems'])
        method = method_class(catalog, 'Geometry.Profiles.CircularSection')
        slot = method['class_features']['slots']['PointXYZ']
        self.assertEqual(slot['contract'], 'Geometry.Interfaces.PointConstructor')
        self.assertEqual(slot['default'], 'Geometry.Points.PointXYZ')
        result, trace = evaluate(catalog, 'Geometry.Profiles.CircularSection', position=3, radius=2)
        self.assertEqual(result['profile']['center'], [3, 0, 0])
        self.assertTrue(any(row['instance_path'] == 'preview.PointXYZ' for row in trace))
        _, trace = evaluate(catalog, 'WingTutorial.OffsetCircularSection', position=3, radius=2)
        self.assertTrue(any(row['instance_path'] == 'preview.PointXYZ' and row['class'] == 'PointFromOrigin' for row in trace))

        long = original.replace('Geometry.Points.PointXYZ center;',
                                'Geometry.Interfaces.PointConstructor center default Geometry.Points.PointXYZ;')
        record = parse_mt(ROOT / CIRCLE, ROOT, source=long)
        self.assertEqual(record['class_features']['slots']['center'], slot)
        wrong = short.replace('replaceable module Geometry.Points.PointXYZ;', 'replaceable module Geometry.Points.PointOffset;')
        with self.assertRaisesRegex(ValueError, 'must declare implements'):
            parse_mt(ROOT / CIRCLE, ROOT, source=wrong)

    def test_reject_incompatible_redeclarations_and_unbound_contract_ports(self):
        thin = read_source(ROOT / (WING + 'ThinWingSkin.mt'))
        rib = read_source(ROOT / (WING + 'LightenedRib.mt'))
        wing = read_source(ROOT / (WING + 'WingSkin.mt'))
        cases = (
            ('ThinWingSkin', thin.replace('WingTutorial.ThinAirfoilSection', 'Geometry.Points.PointXYZ'),
             'must declare implements Geometry.Interfaces.AirfoilSectionConstructor'),
            ('ThinWingSkin', thin.replace('redeclare root', 'redeclare upperSkin'), 'requires a replaceable module'),
            ('LightenedRib', rib.replace('redeclare output Solid', 'redeclare output Surface'), 'must preserve the inherited type Solid'),
            ('WingSkin', wing.replace('root.station = 0 m;', ''), 'requires explicit bindings'),
            ('WingSkin', wing.replace('    tipCap.boundaryCurves = [tip.upper, tip.lower];',
                '    tipCap.boundaryCurves = [tip.upper, root.leadingEdge];'),
             'outside the replaceable module interface'),
        )
        for name, source, message in cases:
            with self.subTest(name=name, message=message):
                with self.assertRaisesRegex(ValueError, message):
                    parse_mt(ROOT / (WING + name + '.mt'), ROOT, source=source)

    def test_class_resolution_is_scoped_and_rejects_cycles(self):
        paths = {WING + 'LightenedRib.mt'}
        scoped = compile_catalog(ROOT, allowed_paths=paths)
        self.assertFalse(scoped['methods'])
        self.assertIn('Unavailable or ambiguous MT class WingTutorial.WingRib', scoped['problems'][0])
        base = WING + 'WingRib.mt'
        cycle = read_source(ROOT / base).replace('MT WingRib {', 'MT WingRib extends WingTutorial.LightenedRib {')
        scoped = compile_catalog(ROOT, allowed_paths=paths | {base}, source_overrides={base: cycle})
        self.assertTrue(any('Cyclic MT class dependency' in problem for problem in scoped['problems']))

    def test_sqlite_graph_records_base_contract_and_selected_implementation(self):
        with tempfile.TemporaryDirectory() as directory:
            library = Path(directory) / 'model_library'
            shutil.copytree(ROOT / 'Standard Library', library / 'Standard Library')
            shutil.copytree(ROOT / WING, library / WING)
            index = KnowledgeIndex(library)
            graph = index.graph('WingTutorial', WING + 'ThinWingSkin.mt')
            self.assertEqual(graph['revision']['index_status'], 'Complete')
            nodes = {row['symbol_path']: row for row in graph['nodes']}
            base = nodes['inheritance.base']
            self.assertEqual(base['construction_name'], 'WingTutorial.WingSkin')
            self.assertEqual(base['definition_scope'], 'WingTutorial')
            self.assertEqual(nodes['algorithm.root']['construction_name'], 'WingTutorial.ThinAirfoilSection')
            self.assertEqual(nodes['algorithm.root.interface']['construction_name'],
                             'Geometry.Interfaces.AirfoilSectionConstructor')
            self.assertTrue(any(edge['kind'] == 'Extends' and edge['source_element_id'] == base['element_id']
                                for edge in graph['bindings']))
            links = {(row['source_path'], row['target_path'], row.get('kind')) for row in index.library_map()['links']}
            self.assertIn((WING + 'OffsetCircularSection.mt', CIRCLE, 'Extends'), links)
            self.assertIn((WING + 'OffsetCircularSection.mt', OFFSET, 'Redeclares'), links)
            self.assertIn(('Standard Library/Geometry/04Curves/PolylineRows.mt',
                           'Standard Library/Geometry/04Curves/Polyline.mt', 'Redeclares'), links)

    def test_indexed_replacement_drafts_geometry_and_saves_only_on_request(self):
        with tempfile.TemporaryDirectory() as directory:
            library = Path(directory) / 'model_library'
            shutil.copytree(ROOT / 'Standard Library', library / 'Standard Library')
            shutil.copytree(ROOT / WING, library / WING)
            thin = read_source(library / (WING + 'ThinAirfoilSection.mt'))
            other = library / 'User Library/B9Other/OtherSection.mt'
            other.parent.mkdir()
            other.write_text(thin.replace('MT ThinAirfoilSection', 'MT OtherSection'), encoding='utf-8')
            extra = (thin.replace('MT ThinAirfoilSection', 'MT NeedsExtra')
                     .replace('  methodSignature {', '  methodSignature {\n    input Length offset source configuration.offset;')
                     .replace('    parameter Length chord', '    parameter Length offset required;\n    parameter Length chord'))
            (library / (WING + 'NeedsExtra.mt')).write_text(extra, encoding='utf-8')
            resolved = parse_mt(library / (WING + 'ThinAirfoilSection.mt'), library, source=thin)
            signature = next(block['body'] for block in sections(resolved['effective_source'])
                             if block['name'] == 'methodSignature')
            structural = replace_section(thin.replace('MT ThinAirfoilSection', 'MT MatchingPorts'), 'methodSignature', signature)
            (library / (WING + 'MatchingPorts.mt')).write_text(structural, encoding='utf-8')
            index = KnowledgeIndex(library)
            index.sync('B9Other')
            self.assertTrue(index._replacement_facts('B9Other')['B9Other.OtherSection']['selectable'])

            relative = WING + 'ConfigurableWingSkin.mt'
            source = read_source(library / relative)
            choices = {row['name']: row for row in index.replacement_choices(relative)}
            self.assertEqual(set(choices), {'root', 'tip'})
            self.assertTrue(index._replacement_facts('WingTutorial')['WingTutorial.NeedsExtra']['selectable'])
            self.assertTrue(index._replacement_facts('WingTutorial')['WingTutorial.MatchingPorts']['selectable'])
            self.assertEqual([option['class'] for option in choices['root']['options']], [
                'WingTutorial.AirfoilSection', 'WingTutorial.ThinAirfoilSection', 'Geometry.Profiles.TangentAirfoilProfile'
            ])
            completions = index.source_completions(relative)
            self.assertEqual(completions['slots'][0]['options'], choices['root']['options'])
            self.assertEqual({port['name'] for port in completions['slots'][0]['outputs']}, {'upper', 'lower'})
            self.assertTrue(completions['classes']['WingTutorial.WingSkin']['extendable'])
            self.assertFalse(completions['classes']['Geometry.Points.PointXYZ']['extendable'])
            self.assertNotIn('B9Other.OtherSection', completions['classes'])
            base_completions = index.source_completions(WING + 'WingSkin.mt')
            self.assertFalse(base_completions['classes']['WingTutorial.ConfigurableWingSkin']['extendable'])
            payload = {'source_path': relative, 'source': source, 'slot': 'root'}
            with self.assertRaisesRegex(ValueError, 'must declare implements'):
                parse_mt(library / relative, library, source=redeclare_source(source, 'root', 'WingTutorial.MatchingPorts'))
            with self.assertRaisesRegex(ValueError, 'Choose an indexed class compatible'):
                edit_replacement(library, index, {**payload, 'class': 'WingTutorial.NeedsExtra'})
            draft = edit_replacement(library, index, {**payload, 'class': 'WingTutorial.ThinAirfoilSection'})
            self.assertIn('redeclare root = WingTutorial.ThinAirfoilSection;', draft['source'])
            self.assertEqual(read_source(library / relative), source)
            self.assertEqual(index.replacement_choices(relative)[0]['selected'], 'WingTutorial.AirfoilSection')
            self.assertEqual(index.replacement_choices(relative, draft['source'])[0]['selected'], 'WingTutorial.ThinAirfoilSection')

            baseline = authored_workspace(library, relative)
            self.assertEqual([row['kind'] for row in baseline['body_graph']['nodes']], ['Extends'])
            self.assertEqual([row['kind'] for row in draft['body_graph']['nodes']], ['Extends', 'Redeclare'])
            for state in (baseline, draft):
                for row in state['body_graph']['nodes']:
                    location = state['source_map'][row['id']]
                    self.assertEqual(state['source'][location['start']:location['end']], row['source_text'])
                    self.assertEqual(set(row['position']), {'x', 'y'})
            before, after = ({m['id'].split('.')[-1]: m['area'] for m in state['wireframe']['meshes']}
                             for state in (baseline, draft))
            self.assertLess(after['rootCap'], before['rootCap'])
            self.assertAlmostEqual(after['tipCap'], before['tipCap'])
            self.assertNotAlmostEqual(after['upperSkin'], before['upperSkin'])
            saved = save_source(library, relative, draft['source'], content_hash(source))
            self.assertEqual(read_source(library / relative), draft['source'])
            self.assertEqual(saved['entry']['class_features']['slots']['root']['selected'], 'WingTutorial.ThinAirfoilSection')
            self.assertEqual(index.replacement_choices(relative)[0]['selected'], 'WingTutorial.ThinAirfoilSection')

    def test_replacement_edits_existing_directive_without_reformatting(self):
        source = read_source(ROOT / (WING + 'ThinWingSkin.mt'))
        original = 'redeclare root = WingTutorial.ThinAirfoilSection;'
        source = source.replace(original, original + ' // Root section').replace('\n', '\r\n')
        replacement = 'Geometry.Profiles.TangentAirfoilProfile'
        self.assertEqual(redeclare_source(source, 'root', replacement),
                         source.replace(original, f'redeclare root = {replacement};'))

    def test_child_nodes_keep_local_operations_and_inherited_dependencies(self):
        state = authored_workspace(ROOT, WING + 'LightenedRib.mt')
        graph = state['body_graph']
        self.assertTrue(all(row['source_file'] == state['entry']['source_path'] for row in graph['nodes']))
        base = next(row for row in graph['nodes'] if row['kind'] == 'Extends')
        self.assertTrue(any(edge['source'] == base['id'] and edge['target'] == 'body:algorithm.firstCut'
                            for edge in graph['edges']))
        self.assertEqual([row['name'] for row in graph['contract']['inputs']], ['holeRadius'])
        location = state['source_map']['body:@outputs/port/solid']
        self.assertTrue(state['source'][location['start']:location['end']].startswith('redeclare output Solid solid'))


if __name__ == '__main__':
    unittest.main()
