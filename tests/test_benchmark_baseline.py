"""Five active benchmarks, plus preserved historical geometry checks."""
import json
import unittest
from pathlib import Path
from studio_source_editing import authored_workspace

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = json.loads((ROOT / 'tests/benchmarks/manifest.json').read_text())


class BenchmarkBaselineTests(unittest.TestCase):
    def test_five_active_acceptance_cases_are_registered(self):
        cases = MANIFEST['benchmarks']
        self.assertEqual([row['id'] for row in cases], ['B1', 'B2', 'B3', 'B4', 'B5'])
        self.assertTrue(all(row['inputs'] and row['requires'] for row in cases))
        self.assertNotIn('passing', {row['status'] for row in cases})

    def test_b1_nominal_kernel_acceptance(self):
        from studio_library_workspace import evaluate_library_workspace
        case = next(row for row in MANIFEST['benchmarks'] if row['id']=='B1')
        inputs = case['inputs']
        result = evaluate_library_workspace(ROOT / 'model_library', {'source_path': case['source_path'],
            'parameter_values': {'geometry_station_count': inputs['stationCount'], 'geometry_length': inputs['length_m'],
                'geometry_radius': inputs['baseRadius_m'], 'geometry_variation': inputs['radiusAmplitude_m'] / inputs['baseRadius_m']}})
        self.assertFalse(result['warnings'])
        self.assertEqual(len(result['wireframe']['curves']), inputs['stationCount'])
        self.assertTrue(result['wireframe']['meshes'][0]['valid'])
        self.assertEqual(result['wireframe']['meshes'][0]['face_count'], inputs['stationCount'] - 1)

    def test_existing_three_models_keep_their_executable_baselines(self):
        for case in MANIFEST['archived_benchmarks']:
            with self.subTest(model=case['name']):
                workspace = authored_workspace(ROOT / 'model_library', case['source_path'])
                self.assertFalse(workspace['compilation_error'])
                self.assertEqual(len(workspace['wireframe']['points']), case['baseline']['points'])
                self.assertEqual(len(workspace['wireframe']['edges']), case['baseline']['lines'])

    def test_b2_acceptance(self):
        case=next(row for row in MANIFEST['benchmarks'] if row['id']=='B2')
        workspace=authored_workspace(ROOT/'model_library',case['source_path'])
        self.assertFalse(workspace['warnings']);self.assertFalse(workspace['compilation_error'])
        self.assertEqual(len(workspace['wireframe']['curves']),case['baseline']['polylines'])
        self.assertEqual(len(workspace['wireframe']['meshes']),case['baseline']['joints'])
        result=workspace['wireframe']['port_results']['make_output']
        self.assertEqual(sum(b['segment_count'] for b in result['beams']),case['baseline']['beamSegments'])
        self.assertTrue(all(m['valid'] and m['closed'] for m in workspace['wireframe']['meshes']))


def structured_benchmark(case):
    def acceptance(self):
        w=authored_workspace(ROOT/'model_library',case['source_path'])
        self.assertFalse(w['warnings']);self.assertFalse(w['compilation_error'])
        values=w['wireframe']['port_results']['make_output'];expected=case['baseline']
        if case['id']=='B3':
            self.assertEqual([len(values['jointRows']),len(values['jointRows'][0])],expected['jointRows'])
            self.assertEqual([len(values['jointColumns']),len(values['jointColumns'][0])],expected['jointColumns'])
            self.assertEqual(len(values['joints']),expected['jointSolids'])
            self.assertEqual(len(values['crossBeams']),expected['crossBeamCurves'])
        elif case['id']=='B4':
            self.assertEqual(len(w['wireframe']['meshes']),expected['faces'])
            self.assertTrue(all(m['valid'] and m['face_count']==1 for m in w['wireframe']['meshes']))
        elif case['id']=='B5':
            self.assertEqual(len(values['rowCurves']),expected['rowCurves'])
            self.assertEqual(len(values['columnCurves']),expected['columnCurves'])
            self.assertTrue(all(c['interpolation_error']<1e-6 for c in [*values['rowCurves'],*values['columnCurves']]))
    return acceptance


for case in [row for row in MANIFEST['benchmarks'] if row['id'] in {'B3','B4','B5'}]:
    setattr(BenchmarkBaselineTests, 'test_' + case['id'].lower() + '_acceptance', structured_benchmark(case))
