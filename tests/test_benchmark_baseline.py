"""Eight acceptance cases, with executable baseline checks and honest gaps."""
import json
import unittest
from pathlib import Path
from studio_source_editing import authored_workspace

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = json.loads((ROOT / 'tests/benchmarks/manifest.json').read_text())


class BenchmarkBaselineTests(unittest.TestCase):
    def test_all_eight_acceptance_cases_are_registered(self):
        cases = MANIFEST['benchmarks']
        self.assertEqual([row['id'] for row in cases], ['MT1', 'MT2', 'MT3', 'B1', 'B2', 'B3', 'B4', 'B5'])
        self.assertTrue(all(row['inputs'] and row['requires'] for row in cases))
        self.assertNotIn('passing', {row['status'] for row in cases})

    def test_b1_nominal_kernel_acceptance(self):
        from studio_library_workspace import evaluate_library_workspace
        case = MANIFEST['benchmarks'][3]
        inputs = case['inputs']
        result = evaluate_library_workspace(ROOT / 'model_library', {'source_path': case['source_path'],
            'parameter_values': {'geometry_station_count': inputs['stationCount'], 'geometry_length': inputs['length_m'],
                'geometry_radius': inputs['baseRadius_m'], 'geometry_variation': inputs['radiusAmplitude_m'] / inputs['baseRadius_m']}})
        self.assertFalse(result['warnings'])
        self.assertEqual(len(result['wireframe']['curves']), inputs['stationCount'])
        self.assertTrue(result['wireframe']['meshes'][0]['valid'])
        self.assertEqual(result['wireframe']['meshes'][0]['face_count'], inputs['stationCount'] - 1)

    def test_existing_three_models_keep_their_executable_baselines(self):
        for case in MANIFEST['benchmarks'][:3]:
            with self.subTest(model=case['name']):
                workspace = authored_workspace(ROOT / 'model_library', case['source_path'])
                self.assertFalse(workspace['compilation_error'])
                self.assertEqual(len(workspace['wireframe']['points']), case['baseline']['points'])
                self.assertEqual(len(workspace['wireframe']['edges']), case['baseline']['lines'])


def pending_benchmark(case):
    @unittest.skip('Not implemented: ' + '; '.join(case['requires']))
    def acceptance(self):
        pass
    return acceptance


for case in MANIFEST['benchmarks'][4:]:
    setattr(BenchmarkBaselineTests, 'test_' + case['id'].lower() + '_acceptance', pending_benchmark(case))
