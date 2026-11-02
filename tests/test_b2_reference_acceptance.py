"""Actual MT measurements and strict reference-gate failure probes.

No test-generated data is saved as a Grasshopper reference. Actual GH capture
is a separate host step; missing reference exports must keep acceptance closed.
"""
import copy
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from benchmark_b2_reference import (ROOT, REFERENCE, beam_measurement, compare_reference, digest, differences,
    export_mt, import_references, local_invariants, read_json, run_acceptance, validate_record, write_json)
from tools.benchmarks.prepare_b2_reference import prepare

LIBRARY = ROOT / 'model_library'


class B2ReferenceAcceptanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before = {p: digest(p) for p in LIBRARY.rglob('*.mt')}
        cls.spec = read_json(REFERENCE / 'cases.json')
        cls.adapter = read_json(REFERENCE / 'grasshopper_adapter.json')
        cls.exports = {c['id']: export_mt(LIBRARY, c, cls.spec) for c in cls.spec['cases']}

    @classmethod
    def tearDownClass(cls):
        if cls.before != {p: digest(p) for p in LIBRARY.rglob('*.mt')}:
            raise AssertionError('Reference measurement must not change any modelling source')

    def test_three_fixed_cases_use_identical_explicit_units_and_preserve_mt_source(self):
        self.assertEqual([c['id'] for c in self.spec['cases']], ['small', 'nominal', 'larger'])
        for case in self.spec['cases']:
            record, source = self.exports[case['id']]
            with self.subTest(case=case['id']):
                validate_record(record, case, self.spec, producer='mt')
                self.assertEqual(record['units'], {'length': 'm', 'area': 'm2', 'volume': 'm3'})
                self.assertEqual(record['source']['root_sha256'], hashlib.sha256(source.encode('utf8')).hexdigest())
                self.assertIn('User Library/B2SimpleTruss/library/Truss.mt', record['source']['dependency_sha256'])
                self.assertIn('Standard Library/Geometry/06Solids/Sphere.mt', record['source']['dependency_sha256'])
                for path, value in record['source']['dependency_sha256'].items():
                    if path != self.spec['source_path']:
                        self.assertEqual(value, digest(LIBRARY / path))
                self.assertIn('algorithm {', source)
                self.assertEqual(set(local_invariants(record, case, self.spec).values()), {'PASS'})

    def test_small_nominal_and_larger_have_real_native_measurements(self):
        for case, expected_joints, expected_segments in zip(self.spec['cases'], [5, 17, 49], [7, 31, 95]):
            g = self.exports[case['id']][0]['geometry']
            self.assertEqual(g['summary']['joint_count'], expected_joints)
            self.assertEqual(g['summary']['beam_count'], 3)
            self.assertEqual(g['summary']['segment_count'], expected_segments)
            self.assertTrue(all(j['valid'] and j['closed'] and j['volume'] > 0 for j in g['joints']))
            self.assertTrue(all(b['valid'] and b['length'] > 0 for b in g['beams']))
            for beam in g['beams']:
                self.assertEqual(len(beam['segment_lengths']), beam['segment_count'])
                self.assertAlmostEqual(sum(beam['segment_lengths']), beam['length'], places=10)
            self.assertIn('Open CASCADE', self.exports[case['id']][0]['producer']['backend'])

    def test_nominal_connectivity_and_native_lengths_match_tutorial_arithmetic(self):
        g = self.exports['nominal'][0]['geometry']
        self.assertEqual([b['role'] for b in g['beams']], ['bottom', 'top', 'web'])
        self.assertEqual([b['joint_indices'] for b in g['beams']], [list(range(0, 17, 2)), list(range(1, 17, 2)), list(range(17))])
        for actual, expected in zip([b['length'] for b in g['beams']], [8, 7, 32.984845004941285]):
            self.assertAlmostEqual(actual, expected, places=10)
        self.assertEqual(g['joints'][6]['center'], [3, 0, 0])
        self.assertAlmostEqual(g['joints'][6]['volume'], 4*math.pi*.08**3/3, places=12)

    def test_identical_measured_values_match_but_do_not_create_a_gh_reference(self):
        record, _ = self.exports['nominal']
        self.assertEqual(differences(record['geometry'], copy.deepcopy(record['geometry']), self.spec['tolerances']), [])
        with self.assertRaisesRegex(ValueError, 'wrong-runtime'):
            compare_reference(record, record, self.spec['cases'][1], self.spec, self.adapter)

    def test_reversed_web_and_permuted_joint_order_are_not_normalized_away(self):
        record, _ = self.exports['nominal']
        changed = copy.deepcopy(record['geometry'])
        changed['beams'][2]['points'].reverse()
        changed['beams'][2]['joint_indices'].reverse()
        self.assertTrue(differences(record['geometry'], changed, self.spec['tolerances']))
        changed = copy.deepcopy(record['geometry'])
        changed['joint_centers'][0], changed['joint_centers'][1] = changed['joint_centers'][1], changed['joint_centers'][0]
        self.assertTrue(differences(record['geometry'], changed, self.spec['tolerances']))

    def test_measurement_differences_report_coordinates_lengths_bounds_area_and_volume(self):
        g = self.exports['nominal'][0]['geometry']
        changed = copy.deepcopy(g)
        changed['joint_centers'][6][0] += .001
        changed['beams'][0]['length'] += .001
        changed['beams'][2]['segment_lengths'][0] += .001
        changed['joints'][6]['bounds'][0] += .001
        changed['joints'][6]['area'] *= 1.1
        changed['joints'][6]['volume'] *= 1.1
        paths = [row['path'] for row in differences(g, changed, self.spec['tolerances'])]
        for suffix in ['joint_centers[6][0]', 'beams[0].length', 'beams[2].segment_lengths[0]', 'joints[6].bounds[0]', 'joints[6].area', 'joints[6].volume']:
            self.assertIn('geometry.' + suffix, paths)

    def test_numeric_tolerance_never_relaxes_topology_or_bool_validity(self):
        g = self.exports['nominal'][0]['geometry']
        changed = copy.deepcopy(g)
        changed['beams'][0]['length'] += self.spec['tolerances']['length_abs'] / 2
        self.assertEqual(differences(g, changed, self.spec['tolerances']), [])
        changed['beams'][0]['joint_indices'][0] = .00000001
        changed['joints'][0]['closed'] = 1
        paths = [row['path'] for row in differences(g, changed, self.spec['tolerances'])]
        self.assertIn('geometry.beams[0].joint_indices[0]', paths)
        self.assertIn('geometry.joints[0].closed', paths)

    def test_missing_extra_or_reordered_beam_roles_fail_the_contract(self):
        for mode in ['missing', 'extra', 'order']:
            record = copy.deepcopy(self.exports['nominal'][0])
            if mode == 'missing': record['geometry']['beams'].pop()
            elif mode == 'extra': record['geometry']['beams'].append(record['geometry']['beams'][0])
            else: record['geometry']['beams'].reverse()
            with self.subTest(mode=mode), self.assertRaisesRegex(ValueError, 'beam roles'):
                validate_record(record, self.spec['cases'][1], self.spec, producer='mt')

    def test_invalid_solid_or_ambiguous_connections_are_rejected(self):
        record = copy.deepcopy(self.exports['nominal'][0])
        record['geometry']['joints'][0]['closed'] = False
        with self.assertRaisesRegex(ValueError, 'closed'):
            validate_record(record, self.spec['cases'][1], self.spec, producer='mt')
        centers = [[0, 0, 0], [0, 0, 0], [1, 0, 0]]
        with self.assertRaisesRegex(ValueError, 'exactly one'):
            beam_measurement('bottom', [[0, 0, 0], [1, 0, 0]], centers, 1, [0, 0, 0, 1, 0, 0], True)

    def test_wrong_case_inputs_units_nonfinite_and_synthetic_data_cannot_pass(self):
        original = self.exports['nominal'][0]
        for key, value in [('case_id', 'small'), ('parameters', {}), ('units', {'length': 'mm'}), ('input_receipt', {})]:
            record = {**original, key: value}
            with self.subTest(field=key), self.assertRaisesRegex(ValueError, 'contract mismatch'):
                validate_record(record, self.spec['cases'][1], self.spec, producer='mt')
        record = copy.deepcopy(original)
        record['producer']['kind'] = 'grasshopper'
        record['producer']['test_only'] = True
        with self.assertRaisesRegex(ValueError, 'synthetic'):
            compare_reference(original, record, self.spec['cases'][1], self.spec, self.adapter)
        for number in [float('nan'), float('inf'), -float('inf')]:
            with self.assertRaisesRegex(ValueError, 'finite'):
                differences({'x': 1}, {'x': number}, self.spec['tolerances'])

    def test_missing_reference_is_pending_and_cannot_advance_b3(self):
        with tempfile.TemporaryDirectory(dir=ROOT / '.test-tmp') as folder:
            report = run_acceptance(LIBRARY, folder)
            self.assertFalse(report['accepted'])
            self.assertEqual(report['status'], 'NOT_ACCEPTED_MISSING_GH_REFERENCE')
            self.assertIsNone(report['next_benchmark'])
            self.assertTrue(all(r['comparison']['status'] == 'PENDING' for r in report['cases']))
            self.assertTrue(all(set(r['comparison']['criteria'].values()) == {'PENDING'} for r in report['cases']))
            self.assertFalse((Path(folder) / 'gh').exists())
            self.assertEqual(len(list((Path(folder) / 'mt').glob('*.json'))), 3)
            for row in report['cases']:
                self.assertEqual(digest(Path(folder) / 'mt' / (row['case_id'] + '.mt')), row['mt_source_sha256'])

    def test_bad_reference_records_fail_instead_of_being_treated_as_missing(self):
        with tempfile.TemporaryDirectory(dir=ROOT / '.test-tmp') as folder:
            synthetic = copy.deepcopy(self.exports['nominal'][0])
            synthetic['producer']['kind'] = 'synthetic'
            write_json(Path(folder) / 'gh/nominal.json', synthetic)
            report = run_acceptance(LIBRARY, folder)
            self.assertFalse(report['accepted'])
            self.assertEqual(report['status'], 'FAIL')
            row = next(r for r in report['cases'] if r['case_id'] == 'nominal')
            self.assertEqual(row['comparison']['reference_validation'], 'FAIL')
            self.assertIn('wrong-runtime', row['comparison']['reason'])

    def test_cli_missing_gh_exits_nonzero_without_skipping_acceptance(self):
        with tempfile.TemporaryDirectory(dir=ROOT / '.test-tmp') as folder:
            result = subprocess.run([sys.executable, '-B', str(ROOT / 'benchmark_b2_reference.py'), '--destination', folder],
                                    capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn('NOT_ACCEPTED_MISSING_GH_REFERENCE', result.stdout)

    def test_reference_import_does_not_copy_synthetic_or_partial_capture_sets(self):
        with tempfile.TemporaryDirectory(dir=ROOT / '.test-tmp') as folder:
            incoming = Path(folder) / 'incoming'
            synthetic = copy.deepcopy(self.exports['small'][0])
            synthetic['producer']['kind'] = 'synthetic'
            write_json(incoming / 'small.json', synthetic)
            with self.assertRaisesRegex(ValueError, 'wrong-runtime'):
                import_references(LIBRARY, incoming, Path(folder) / 'reference')
            self.assertFalse((Path(folder) / 'reference/gh').exists())

    def test_unreviewed_gh_binary_is_not_prepared_or_downloaded_silently(self):
        with tempfile.TemporaryDirectory(dir=ROOT / '.test-tmp') as folder:
            supplied = Path(folder) / 'wrong.gh'
            supplied.write_bytes(b'not the official archive')
            with self.assertRaisesRegex(ValueError, 'pinned'):
                prepare(Path(folder) / 'packet', definition=supplied)
            self.assertFalse((Path(folder) / 'packet/capture-config.json').exists())
            with self.assertRaisesRegex(ValueError, 'explicitly'):
                prepare(Path(folder) / 'packet')

    def test_static_adapter_inventory_records_real_guids_but_no_solved_geometry(self):
        inspection = read_json(REFERENCE / 'source_inspection.json')
        self.assertFalse(inspection['executed'])
        self.assertEqual(inspection['definition_sha256'], self.adapter['definition_sha256'])
        self.assertNotIn('geometry', inspection)
        rows = {r['instance_ids'][0]: r for r in inspection['objects'] if r.get('instance_ids')}
        for binding in [*self.adapter['inputs'].values(), *self.adapter['beams'].values(), self.adapter['centers'], self.adapter['joints']]:
            self.assertEqual(rows[binding['id']]['Name'], binding['name'])
        self.assertEqual(rows[self.adapter['raw_beams']['id']]['source_parameter_ids'], self.adapter['raw_beam_source_ids'])
        groups = {r['NickName']: r['group_members'] for r in rows.values() if r.get('Name') == 'Group'}
        for role, group in [('bottom', 'Bottom'), ('top', 'Top'), ('web', 'Middle')]:
            self.assertEqual(groups[group], [self.adapter['beams'][role]['id']])

    def test_portable_packet_contains_only_capture_code_and_verified_external_source(self):
        # Only packet layout is tested with synthetic input bytes. These bytes
        # never enter a reference export and the Rhino adapter would reject them.
        with tempfile.TemporaryDirectory(dir=ROOT / '.test-tmp') as folder:
            definition = Path(folder) / 'layout-test-only.gh'
            definition.write_bytes(b'synthetic packet-layout test')
            adapter = {**self.adapter, 'definition_sha256': digest(definition)}
            with patch('tools.benchmarks.prepare_b2_reference.read_json', return_value=adapter):
                config_path = prepare(Path(folder) / 'portable', definition=definition)
            config = read_json(config_path)
            self.assertEqual(config['repository'], '.')
            self.assertEqual(config['output'], 'exports')
            for field in ['definition', 'cases', 'adapter']:
                self.assertFalse(Path(config[field]).is_absolute())
                self.assertTrue((config_path.parent / config[field]).is_file())
            capture = config_path.parent / 'tools/benchmarks/capture_b2_grasshopper.py'
            self.assertEqual(digest(capture), digest(ROOT / 'tools/benchmarks/capture_b2_grasshopper.py'))
            self.assertFalse((config_path.parent / 'exports').exists())

    def test_locked_scope_and_follow_on_sequence_do_not_mark_future_stages_accepted(self):
        sequence = read_json(ROOT / 'tests/benchmarks/reference/sequence.json')
        self.assertEqual(sequence['order'], ['B2', 'B3', 'B4', 'B5'])
        self.assertEqual(sequence['stages'][1]['depends_on'], ['B2'])
        self.assertEqual(sequence['stages'][1]['status'], 'WAITING_FOR_B2_ACCEPTANCE')
        self.assertEqual(sequence['separate_capability_task']['status'], 'SEPARATE_GEOMETRY_CAPABILITY')


if __name__ == '__main__':
    unittest.main()
