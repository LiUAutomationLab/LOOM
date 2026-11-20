"""Acceptance coverage for the named, replaceable wing and rib instances."""
import math
from pathlib import Path
import shutil
import tempfile
import unittest

from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.TopAbs import TopAbs_IN, TopAbs_ON, TopAbs_OUT
from OCP.gp import gp_Pnt

from geometry_mesh import read_native_solid
from mt_knowledge import KnowledgeIndex
from mt_source_document import read_source
from studio_configuration import edit_configuration, edit_replacement
from studio_instance_configuration import edit_instance
from studio_source_editing import authored_workspace, save_source
from studio_library import source_path


ROOT = Path(__file__).resolve().parents[1] / 'model_library'
PROJECT = source_path(ROOT, 'User Library/WingTutorial/ReplaceableWingChain.mt').parent.relative_to(ROOT).as_posix()
MODEL = PROJECT + '/ReplaceableWingChain.mt'
CLASS = 'WingTutorial.library.'


def geometry(workspace):
    return {row['label']: row for row in workspace['wireframe']['meshes']}


class ReplaceableWingChainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = ROOT.parent / '.test-tmp'
        scratch.mkdir(exist_ok=True)
        temporary = tempfile.TemporaryDirectory(dir=scratch)
        cls.addClassCleanup(temporary.cleanup)
        cls.library = Path(temporary.name) / 'model_library'
        for folder in ('Standard Library', PROJECT):
            shutil.copytree(ROOT / folder, cls.library / folder)
        cls.index = KnowledgeIndex(cls.library)
        cls.initial = authored_workspace(cls.library, MODEL)

    def edit(self, workspace, parameter, expression, **options):
        return edit_configuration(self.library, dict(source_path=MODEL, source=workspace['source'],
                                                     parameter=parameter, expression=expression, **options))

    def test_tip_frames_match_next_roots_and_named_preview_solids(self):
        frame = '{origin: {coordinates: [2 m, -1 m, 1 m]}, heading: 30 deg}'
        workspace = self.edit(self.initial, 'root', frame)
        solids = geometry(workspace)
        self.assertEqual(list(solids), ['wing_01', 'wing_02', 'wing_03'] +
                         [f'wing_02/rib_{n:02d}' for n in range(1, 5)])
        self.assertTrue(all(s['valid'] and s['closed'] and s['volume'] > 0 and s['triangles']
                            for s in solids.values()))
        trace = workspace['wireframe']['program_trace']
        wings = [row for row in trace if row['class'] == 'WingSegment']
        self.assertEqual([row['inputs']['instanceName'] for row in wings], ['wing_01', 'wing_02', 'wing_03'])
        self.assertEqual(len({row['instance_path'] for row in wings}), 3)
        for prior, following in zip(wings, wings[1:]):
            tip_frame, root_frame = prior['outputs']['tip'], following['inputs']['root']
            self.assertEqual(tip_frame['heading'], root_frame['heading'])
            self.assertEqual(tip_frame['origin']['coordinates'], root_frame['origin']['coordinates'])
            self.assertEqual(prior['inputs']['tipChord'], following['inputs']['rootChord'])
            tip = prior['outputs']['tip']['origin']['coordinates']
            point = gp_Pnt(tip[0] + math.cos(math.pi / 6), tip[1] + math.sin(math.pi / 6), tip[2])
            for call in (prior, following):
                solid = read_native_solid(solids[call['inputs']['instanceName']], 'chain seam test')
                self.assertEqual(BRepClass3d_SolidClassifier(solid, point, 1e-6).State(), TopAbs_ON)
        ribs = [row for row in trace if (row.get('declared_at') or {}).get('replaceable_slot') == 'rib']
        self.assertEqual([row['inputs']['instanceName'] for row in ribs], list(solids)[3:])
        self.assertTrue(all(row['inputs']['wing']['geometry_id'] == solids['wing_02']['geometry_id'] for row in ribs))

    def test_select_multiple_targets_and_reject_invalid_target_edits(self):
        self.assertIn('ribTargets', self.initial['instance_configuration_parameters'])
        one = self.edit(self.initial, 'ribTargets', '"wing_03"', path=[0, 'wing'])
        self.assertIn('wing_03/rib_04', geometry(one))
        both = self.edit(one, 'ribTargets', '{wing: "wing_01", count: 2, thickness: 0.03 m}', path=[], action='append')
        self.assertEqual(list(geometry(both))[3:], [f'wing_03/rib_{n:02d}' for n in range(1, 5)] +
                         ['wing_01/rib_01', 'wing_01/rib_02'])
        with self.assertRaisesRegex(ValueError, 'check failed'):
            self.edit(both, 'wingCount', '2')
        with self.assertRaisesRegex(ValueError, 'check failed'):
            self.edit(both, 'ribTargets', '"wing_03"', path=[1, 'wing'])
        empty = self.edit(both, 'ribTargets', '[]')
        single = self.edit(empty, 'wingCount', '1')
        self.assertEqual(list(geometry(single)), ['wing_01'])

    def test_explicit_class_swaps_cut_a_through_hole_and_round_trip(self):
        source = self.initial['source']
        slots = {row['name']: row for row in self.index.replacement_choices(MODEL)}
        self.assertEqual({name: [p['class'] for p in slot['options']] for name, slot in slots.items()}, {
            'wing': [CLASS + 'WingSegment', CLASS + 'ThinWingSegment'],
            'rib': [CLASS + 'WingSegmentRib', CLASS + 'LightenedWingSegmentRib'],
        })
        thin = edit_replacement(self.library, self.index, dict(source_path=MODEL, source=source,
                                slot='wing', **{'class': CLASS + 'ThinWingSegment'}))
        self.assertLess(geometry(thin)['wing_02']['volume'], geometry(self.initial)['wing_02']['volume'])
        plain = authored_workspace(self.library, MODEL, thin['source'].replace(
            'redeclare rib = ' + CLASS + 'LightenedWingSegmentRib;', ''))
        light = edit_replacement(self.library, self.index, dict(source_path=MODEL, source=plain['source'],
                                 slot='rib', **{'class': CLASS + 'LightenedWingSegmentRib'}))
        graph = light['body_graph']
        self.assertEqual({node['label'] for node in graph['nodes'] if node['kind'] == 'Redeclare'}, {'wing', 'rib'})
        self.assertEqual([node['execution']['iterations'] for node in graph['nodes'] if node['kind'] == 'Loop'], [3, 1])
        before, after = geometry(plain), geometry(light)
        name = 'wing_02/rib_01'
        self.assertAlmostEqual(before['wing_02']['volume'], after['wing_02']['volume'])
        self.assertLess(after[name]['volume'], before[name]['volume'])
        call = next(row for row in light['wireframe']['program_trace']
                    if row['class'] == 'LightenedWingSegmentRib' and row['inputs']['instanceName'] == name)
        x, y, z = call['inputs']['section']['origin']['coordinates']
        for solid, state in ((before[name], TopAbs_IN), (after[name], TopAbs_OUT)):
            shape = read_native_solid(solid, 'rib through-hole test')
            for offset in (-0.019, 0, 0.019):
                point = gp_Pnt(x + 0.4 * call['inputs']['chord'], y + offset, z)
                self.assertEqual(BRepClass3d_SolidClassifier(shape, point, 1e-6).State(), state)

        self.assertEqual(read_source(self.library / MODEL), source)
        moved = self.edit(light, 'ribTargets', '"wing_03"', path=[0, 'wing'])
        hidden = self.edit(moved, 'showWings', 'false')
        # Save into a separate project snapshot so every test can start from the default file.
        with tempfile.TemporaryDirectory(dir=self.library.parent) as temporary:
            clone = Path(temporary) / 'model_library'
            shutil.copytree(self.library, clone, ignore=shutil.ignore_patterns('.mt-cache'))
            saved = save_source(clone, MODEL, hidden['source'], self.initial['content_hash'])
            reopened = authored_workspace(clone, MODEL)
            self.assertEqual(reopened['source'], saved['source'])
            self.assertIn('wing: "wing_03"', reopened['source'])
            self.assertIn('redeclare wing = ' + CLASS + 'ThinWingSegment;', reopened['source'])
            self.assertIn('redeclare rib = ' + CLASS + 'LightenedWingSegmentRib;', reopened['source'])
            self.assertEqual([mesh['visibility'] for mesh in geometry(reopened).values()],
                             [False] * 3 + [True] * 4)
            self.assertEqual(list(geometry(reopened))[-1], 'wing_03/rib_04')

    def test_instance_overrides_follow_attachments_and_persist(self):
        def change(workspace, instance, operation, field=None, expression=None):
            return edit_instance(self.library, dict(source_path=MODEL, source=workspace['source'],
                instance=instance, operation=operation, field=field, expression=expression))

        def settings(workspace, instance):
            entry = next(row for row in workspace['instance_configuration'] if row['name'] == instance)
            return {field['name']: field for field in entry['fields']}

        rib = 'wing_02/rib_03'
        swept = change(self.initial, 'wing_02', 'set', 'sweep', '35 deg')
        chord = change(swept, 'wing_02', 'set', 'tipChord', '2.2 m')
        adjusted = change(chord, rib, 'set', 'thickness', '0.06 m')
        self.assertEqual(geometry(adjusted)['wing_01']['bounds'], geometry(self.initial)['wing_01']['bounds'])
        next_root = settings(adjusted, 'wing_03')['root']
        self.assertEqual(next_root['driver'], 'wing_02')
        self.assertFalse(next_root['editable'])
        self.assertNotEqual(next_root['value'], settings(self.initial, 'wing_03')['root']['value'])
        self.assertAlmostEqual(settings(adjusted, 'wing_03')['rootChord']['value'], 2.2)
        self.assertAlmostEqual(settings(adjusted, rib)['thickness']['value'], 0.06)
        self.assertAlmostEqual(settings(adjusted, 'wing_02/rib_02')['thickness']['value'], 0.04)
        with self.assertRaisesRegex(ValueError, 'check failed'):
            change(adjusted, rib, 'set', 'station', '1')
        reset = change(adjusted, 'wing_02', 'reset', 'sweep')
        self.assertFalse(settings(reset, 'wing_02')['sweep']['overridden'])
        self.assertTrue(settings(reset, 'wing_02')['tipChord']['overridden'])
        loops = {loop['label']: loop['id'] for loop in adjusted['instance_configuration_loops']}
        self.assertEqual(set(loops), {'Wing loop', 'Rib loop'})
        self.assertEqual([row['name'] for row in adjusted['instance_configuration'] if row['loop_id'] == loops['Wing loop']],
                         ['wing_01', 'wing_02', 'wing_03'])
        with_six = change(adjusted, 'wing_03', 'target', 'count', '6')
        self.assertEqual([row['parent'] for row in with_six['instance_configuration'] if row['loop_id'] == loops['Rib loop']],
                         ['wing_02'] * 4 + ['wing_03'] * 6)
        self.assertIn('wing_02/rib_04', geometry(with_six))
        self.assertIn('wing_03/rib_06', geometry(with_six))
        zero = change(with_six, 'wing_03', 'target', 'count', '0')
        self.assertIn('wing_02/rib_04', geometry(zero))
        self.assertFalse(any(name.startswith('wing_03/rib_') for name in geometry(zero)))
        self.assertEqual(read_source(self.library / MODEL), self.initial['source'])

        with tempfile.TemporaryDirectory(dir=self.library.parent) as temporary:
            clone = Path(temporary) / 'model_library'
            shutil.copytree(self.library, clone, ignore=shutil.ignore_patterns('.mt-cache'))
            save_source(clone, MODEL, with_six['source'], self.initial['content_hash'])
            reopened = authored_workspace(clone, MODEL)
            self.assertAlmostEqual(settings(reopened, 'wing_02')['sweep']['value'], 35)
            self.assertIn('wing_02/rib_04', geometry(reopened))
            self.assertIn('wing_03/rib_06', geometry(reopened))
            self.assertAlmostEqual(settings(reopened, rib)['thickness']['value'], 0.06)
            self.assertTrue(settings(reopened, rib)['thickness']['overridden'])


if __name__ == '__main__':
    unittest.main()
