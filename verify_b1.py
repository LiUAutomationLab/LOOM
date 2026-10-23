"""Reproduce the nominal B1 kernel proof and export its native BRep locally.

Run: .venv/Scripts/python.exe verify_b1.py
The report compares MT invariants, not measurements captured from Rhino/GH.
"""
from pathlib import Path
import json
import math

from studio_library_workspace import evaluate_library_workspace
from geometry_backend import loft_shape


def main():
    root = Path(__file__).resolve().parent
    case = json.loads((root / 'tests/benchmarks/manifest.json').read_text())['benchmarks'][3]
    inputs = case['inputs']
    result = evaluate_library_workspace(root / 'model_library', {'source_path': case['source_path'],
        'parameter_values': {'geometry_station_count': inputs['stationCount'], 'geometry_length': inputs['length_m'],
            'geometry_radius': inputs['baseRadius_m'], 'geometry_variation': inputs['radiusAmplitude_m'] / inputs['baseRadius_m']}})
    if result['warnings']:
        raise ValueError('; '.join(result['warnings']))
    wireframe = result['wireframe']
    mesh = wireframe['meshes'][0]
    profiles = wireframe['port_results']['realize_pipe']['sections']
    expected_area = sum(math.pi * (a['radius'] + b['radius']) * math.hypot(
        b['center'][0] - a['center'][0], b['radius'] - a['radius']) for a, b in zip(profiles, profiles[1:]))
    if not mesh['valid'] or abs(mesh['area'] - expected_area) > 1e-6:
        raise ValueError('Kernel shell validation or independent frustum-area check failed')
    from OCP.BRepTools import BRepTools
    output = root / 'output' / 'b1-proof'
    output.mkdir(parents=True, exist_ok=True)
    path = output / 'nominal.brep'
    if not BRepTools.Write_s(loft_shape(profiles), str(path)):
        raise ValueError('Could not write native Open CASCADE BRep')
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Shape
    from OCP.BRepCheck import BRepCheck_Analyzer
    restored = TopoDS_Shape()
    if not BRepTools.Read_s(restored, str(path), BRep_Builder()) or not BRepCheck_Analyzer(restored).IsValid():
        raise ValueError('Native BRep reload/validation failed')
    report = {'source_path': case['source_path'], 'inputs': inputs, 'backend': mesh['backend'],
        'kind': mesh['kind'], 'kernel_valid': mesh['valid'], 'station_count': len(profiles),
        'ordered_stations': [{'index': p['generated_index'], 'center': p['center'], 'radius': p['radius'], 'id': p['id']} for p in profiles],
        'bounds_m': mesh['bounds'], 'area_m2': mesh['area'], 'independent_frustum_area_m2': expected_area,
        'face_count': mesh['face_count'], 'vertex_count': len(mesh['vertices']), 'triangle_count': len(mesh['triangles']),
        'native_brep': str(path), 'native_brep_reload_valid': True,
        'gh_reference_measurements': 'not captured; no numerical equivalence claim'}
    (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({key: value for key, value in report.items() if key != 'ordered_stations'}, indent=2))


if __name__ == '__main__':
    main()
