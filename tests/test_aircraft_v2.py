"""Layered aircraft: explicit contracts, MT-owned modelling, native geometry and persistence."""
import itertools
import math
from pathlib import Path
import re
import shutil
import tempfile
import unittest

from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.TopAbs import TopAbs_IN, TopAbs_OUT
from OCP.gp import gp_Pnt

from geometry_mesh import read_native_solid
from kg2_methods import compile_catalog
from mt_composites import method_class
from mt_compute import ComputeRuntime, plain, wrap
from mt_knowledge import KnowledgeIndex
from mt_source_document import read_source
from studio_configuration import edit_configuration, edit_replacement, redeclare_source
from studio_source_editing import authored_workspace, save_source
from studio_library import source_path

ROOT = Path(__file__).resolve().parents[1] / 'model_library'
PROJECT = source_path(ROOT,'User Library/AircraftConfiguratorV2/Aircraft.mt').parent.relative_to(ROOT).as_posix()
MODEL = PROJECT + '/Aircraft.mt'
PREFIX = 'AircraftConfiguratorV2.library.'


def outputs(workspace):
    return workspace['wireframe']['port_results']['make_output']


def native(test, solid):
    test.assertTrue(solid['valid'] and solid['closed'])
    test.assertGreater(solid['volume'], 0)
    shape = read_native_solid(solid, 'Aircraft V2 acceptance')
    test.assertTrue(BRepCheck_Analyzer(shape).IsValid())
    return shape


def state(shape, coordinates):
    return BRepClass3d_SolidClassifier(shape, gp_Pnt(*coordinates), 1e-6).State()


class AircraftV2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = ROOT.parent / '.test-tmp'
        scratch.mkdir(exist_ok=True)
        cls.temporary = tempfile.TemporaryDirectory(dir=scratch)
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.root = Path(cls.temporary.name) / 'model_library'
        for folder in ('Standard Library', PROJECT):
            shutil.copytree(ROOT / folder, cls.root / folder)
        cls.index = KnowledgeIndex(cls.root)
        cls.base = authored_workspace(cls.root, MODEL)
        cls.variants = {}

    def variant(self, fuselage='RegularFuselage', wing='TangentWing', rib='SolidRib'):
        key = (fuselage, wing, rib)
        if key not in self.variants:
            source = self.base['source']
            for slot, folder, selected in [('fuselage', 'Fuselages', fuselage),
                                            ('wing', 'Wings', wing), ('rib', 'Structure', rib)]:
                source = redeclare_source(source, slot, PREFIX + folder + '.' + selected)
            self.variants[key] = authored_workspace(self.root, MODEL, source)
        result = self.variants[key]
        self.assertFalse(result.get('compilation_error'))
        self.assertFalse(result.get('evaluation_error'))
        self.assertFalse(result.get('warnings'))
        return result

    def test_all_sixteen_combinations_are_native_and_follow_actual_wing(self):
        for body, wing, rib in itertools.product(
                ['RegularFuselage', 'DoubleBubbleFuselage', 'BlendedWingBody', 'BusinessFuselage'],
                ['TangentWing', 'SlimWing'], ['SolidRib', 'LightenedRib']):
            with self.subTest(body=body, wing=wing, rib=rib):
                workspace = self.variant(body, wing, rib)
                result = outputs(workspace)
                self.assertEqual({k: len(v) for k, v in result.items() if isinstance(v, list)},
                                 dict(wings=2, ribs=10, spars=4,
                                      frames=len(result['frames']) if body == 'BlendedWingBody' else 24,
                                      stringers={'BlendedWingBody': 18, 'DoubleBubbleFuselage': 4}.get(body, 8),
                                      longerons=4, tailRibs=0 if body=='BlendedWingBody' else 12,
                                      tailSpars=0 if body=='BlendedWingBody' else 6,
                                      tail=0 if body == 'BlendedWingBody' else 3, engines=2, pylons=2))
                # Aft BWB bays may split differently for different supplied
                # airfoil profiles. Require every requested station, rather
                # than confusing a solid-piece count with a station count.
                stations={round((s['bounds'][0]+s['bounds'][3])/2,3) for s in result['frames']}
                self.assertEqual(stations,{i+.5 for i in range(24)})
                for group in result.values():
                    for solid in group if isinstance(group, list) else [group]:
                        native(self, solid)
                trace = workspace['wireframe']['program_trace']
                self.assertTrue(all(mesh['triangles'] and mesh['vertices']
                                    for mesh in workspace['wireframe']['meshes']))
                self.assertFalse(any('naca' in row['class'].lower() for row in trace))
                wings = [row for row in trace if row['class'] == wing]
                # Tail halves are also tangent wings, so select the declared aircraft slot.
                wings = [row for row in wings if (row.get('declared_at') or {}).get('replaceable_slot') == 'wing']
                self.assertEqual(len(wings), 2)
                for call, solid in zip(wings, result['wings']):
                    shape = native(self, solid)
                    self.assertAlmostEqual(abs(call['outputs']['tip']['origin']['coordinates'][1]), 16)
                    self.assertEqual(state(shape, call['outputs']['engineMount']['origin']['coordinates']), TopAbs_IN)
                ribs = [row for row in trace if (row.get('declared_at') or {}).get('replaceable_slot') == 'rib']
                self.assertEqual(len(ribs), 10)
                self.assertEqual(len({row['instance_path'] for row in ribs}), 10)
                for i, row in enumerate(ribs):
                    self.assertEqual(row['inputs']['wing']['geometry_id'], result['wings'][i // 5]['geometry_id'])
                self.assertTrue(all(solid['visibility'] for solid in result['wings']))

    def test_shape_choices_change_geometry_and_holes_remove_real_material(self):
        regular = outputs(self.variant())
        double = outputs(self.variant('DoubleBubbleFuselage'))
        blended = outputs(self.variant('BlendedWingBody'))
        regular_shape = native(self, regular['fuselage'])
        double_shape = native(self, double['fuselage'])
        # At constant cabin section the double bubble has a real central waist.
        point = [12, 0, .45 * 3.4]
        self.assertEqual(state(regular_shape, point), TopAbs_IN)
        self.assertEqual(state(double_shape, point), TopAbs_OUT)
        self.assertEqual(state(double_shape, [12, .28 * 3.5, .45 * 3.4]), TopAbs_IN)
        self.assertGreater(blended['fuselage']['bounds'][4] - blended['fuselage']['bounds'][1], 2 * 3.5)
        thin = outputs(self.variant(wing='SlimWing'))
        self.assertLess(thin['wings'][0]['volume'], regular['wings'][0]['volume'])
        light_workspace = self.variant(rib='LightenedRib')
        light = outputs(light_workspace)
        calls = [row for row in light_workspace['wireframe']['program_trace']
                 if (row.get('declared_at') or {}).get('replaceable_slot') == 'rib']
        for before, after, call in zip(regular['ribs'], light['ribs'], calls):
            args = call['inputs']
            self.assertAlmostEqual(before['volume'] - after['volume'],
                                   math.pi * (.02 * args['chord'])**2 * args['thickness'], places=8)
            x, y, z = args['section']['origin']['coordinates']
            point = [x + .4 * args['chord'], y, z]
            self.assertEqual(state(native(self, before), point), TopAbs_IN)
            self.assertEqual(state(native(self, after), point), TopAbs_OUT)

    def test_kg_contracts_drafts_save_and_reopen(self):
        choices = {row['name']: row for row in self.index.replacement_choices(MODEL)}
        self.assertEqual(set(choices), {'fuselage', 'wing', 'rib', 'airfoil'})
        for slot, names in {'fuselage': {'RegularFuselage', 'DoubleBubbleFuselage', 'BlendedWingBody', 'BusinessFuselage'},
                            'wing': {'TangentWing', 'SlimWing'}, 'rib': {'SolidRib', 'LightenedRib'},
                            'airfoil': {'TangentAirfoilSection', 'NacaAirfoilSection', 'SymmetricAirfoilSection'}}.items():
            self.assertEqual({row['class'].split('.')[-1] for row in choices[slot]['options']}, names)
            self.assertEqual(choices[slot]['interface'], 'Geometry.Interfaces.' +
                             {'fuselage': 'FuselageConstructor', 'wing': 'WingConstructor', 'rib': 'RibConstructor',
                              'airfoil':'AirfoilProfileConstructor'}[slot])
        profiled = edit_replacement(self.root, self.index, dict(source_path=MODEL, source=self.base['source'],
                                   slot='airfoil', **{'class':'Geometry.Profiles.NacaAirfoilSection'}))
        changed = edit_replacement(self.root, self.index, dict(source_path=MODEL, source=profiled['source'],
                                   slot='rib', **{'class': PREFIX + 'Structure.LightenedRib'}))
        self.assertIn('redeclare airfoil = Geometry.Profiles.NacaAirfoilSection;',changed['source'])
        self.assertEqual(read_source(self.root / MODEL), self.base['source'])
        with tempfile.TemporaryDirectory(dir=self.root.parent) as temporary:
            clone = Path(temporary) / 'model_library'
            shutil.copytree(self.root, clone, ignore=shutil.ignore_patterns('.mt-cache'))
            save_source(clone, MODEL, changed['source'], self.base['content_hash'])
            reopened = authored_workspace(clone, MODEL)
            self.assertEqual(reopened['source'], changed['source'])
            self.assertEqual(outputs(reopened)['ribs'][0]['volume'], outputs(changed)['ribs'][0]['volume'])
            self.assertTrue(reopened['body_graph']['nodes'])

    def test_zero_ribs_parameter_changes_and_invalid_span(self):
        empty = edit_configuration(self.root, dict(source_path=MODEL, source=self.base['source'],
                                   parameter='ribCount', expression='0'))
        self.assertEqual(outputs(empty)['ribs'], [])
        changed = edit_configuration(self.root, dict(source_path=MODEL, source=empty['source'],
                                     parameter='sweep', expression='35 deg'))
        self.assertNotEqual(outputs(changed)['wings'][0]['bounds'], outputs(empty)['wings'][0]['bounds'])
        with self.assertRaisesRegex(ValueError, 'check failed'):
            edit_configuration(self.root, dict(source_path=MODEL,
                source=self.variant('BlendedWingBody')['source'], parameter='span', expression='8 m'))

    def test_generic_extrusion_retains_native_topology_for_placement(self):
        catalog = compile_catalog(self.root)
        runtime = ComputeRuntime(catalog)
        method = method_class(catalog, 'Geometry.Solids.PlateFromCorners')
        args = {'corners': wrap([{'coordinates': value} for value in
            [[0, 0, 0], [2, 0, 0], [2, 3, 0], [0, 3, 0]]], 'List<Point>')}
        args['thickness'] = wrap(.2, 'Length')
        plate = plain(runtime.call(method, args, 'plate'))['solid']
        self.assertAlmostEqual(plate['volume'], 1.2)
        native(self, plate)
        moved = plain(runtime.call(method_class(catalog, 'Geometry.Solids.PlaceSolidInXY'), {
            'solid': wrap(plate, 'Solid'), 'origin': wrap({'coordinates': [10, -5, 2]}, 'Point'),
            'heading': wrap(math.pi / 2, 'Angle')}, 'move'))['solid']
        self.assertAlmostEqual(moved['volume'], plate['volume'])
        self.assertEqual(state(native(self, moved), [8.5, -4, 2.1]), TopAbs_IN)

    def test_mt_station_law_itself_drives_native_shape(self):
        relative = PROJECT + '/library/Fuselages/RegularStations.mt'
        source = read_source(self.root / relative)
        # Edit the MT algorithm, with no runtime or parameter-editor changes.
        changed = source.replace('inputs.height', '(0.8 * inputs.height)')
        catalog = compile_catalog(self.root, source_overrides={relative: changed})
        self.assertFalse(catalog['problems'])
        result = plain(ComputeRuntime(catalog).call(
            method_class(catalog, PREFIX + 'Fuselages.RegularFuselage'), {}, 'proof'))
        before = outputs(self.base)['fuselage']
        self.assertAlmostEqual(result['solid']['volume'] / before['volume'], .8, places=7)
        self.assertEqual(read_source(self.root / relative), source)
        native(self, result['solid'])

    def test_small_and_larger_parameter_sets(self):
        cases = [dict(length='12 m', width='2 m', height='2 m', span='18 m',
                      rootChord='3 m', tipChord='1 m', ribCount='3'),
                 dict(length='36 m', width='5 m', height='5 m', span='50 m',
                      rootChord='8 m', tipChord='3 m', ribCount='8')]
        for values in cases:
            with self.subTest(values=values):
                source = self.base['source']
                for name, expression in values.items():
                    source = re.sub(r'(parameter \w+ ' + name + r'\b[^;]*default )[^;]+;',
                                    lambda m: m[1] + expression + ';', source)
                workspace = authored_workspace(self.root, MODEL, source)
                self.assertFalse(workspace.get('evaluation_error'))
                result = outputs(workspace)
                self.assertEqual(len(result['ribs']), 2 * int(values['ribCount']))
                for mesh in workspace['wireframe']['meshes']:
                    native(self, mesh)


if __name__ == '__main__':
    unittest.main()
