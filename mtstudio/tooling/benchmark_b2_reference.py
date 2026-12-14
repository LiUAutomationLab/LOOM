"""B2 measurement export and honest MT/Grasshopper acceptance gates.

This module measures evaluated results. It does not construct benchmark geometry.
The independent tutorial invariants are checks, never GH reference exports.
"""
from __future__ import annotations
from mtstudio.paths import REPO_ROOT

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path

ROOT = REPO_ROOT
REFERENCE = ROOT / 'tests/benchmarks/reference/b2'
SCHEMA = 'mt-gh-b2-measurements-v1'
GH_CRITERIA = ['joint_coordinates_and_order', 'beam_connectivity_and_order', 'native_lengths', 'native_bounds', 'native_solid_measurements']


def read_json(path):
    return parse_json(Path(path).read_text(encoding='utf8'))


def parse_json(text):
    def invalid(value):
        raise ValueError('Non-finite JSON number: ' + value)
    value = json.loads(text, parse_constant=invalid)
    finite_tree(value)
    return value


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n', encoding='utf8')


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def finite_tree(value):
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError('Measurements must contain finite numbers')
    if isinstance(value, dict):
        for child in value.values():
            finite_tree(child)
    if isinstance(value, list):
        for child in value:
            finite_tree(child)


def bounds_union(boxes):
    boxes = list(boxes)
    if not boxes:
        raise ValueError('Cannot measure bounds of an empty result')
    return [min(b[i] for b in boxes) for i in range(3)] + [max(b[i] for b in boxes) for i in range(3, 6)]


def point_bounds(points):
    return [min(p[i] for p in points) for i in range(3)] + [max(p[i] for p in points) for i in range(3)]


def joint_index(point, centers, tolerance=1e-6):
    matches = [i for i, center in enumerate(centers) if math.dist(point, center) <= tolerance]
    if len(matches) != 1:
        raise ValueError('Beam point must identify exactly one joint, not an inferred/reordered path')
    return matches[0]


def beam_measurement(role, points, centers, length, bounds, valid):
    indices = [joint_index(p, centers) for p in points]
    return {'role': role, 'points': points, 'joint_indices': indices,
            'segments': [[a, b] for a, b in zip(indices, indices[1:])],
            'segment_lengths': [math.dist(a, b) for a, b in zip(points, points[1:])],
            'segment_count': len(points) - 1, 'length': length, 'bounds': bounds, 'valid': bool(valid)}


def measured_geometry(centers, beams, joints, baseline):
    return {'joint_centers': centers, 'beams': beams, 'joints': joints, 'baseline': baseline,
            'summary': {'joint_count': len(joints), 'beam_count': len(beams),
                        'segment_count': sum(b['segment_count'] for b in beams),
                        'total_beam_length': sum(b['length'] for b in beams),
                        'total_joint_area': sum(j['area'] for j in joints),
                        'total_joint_volume': sum(j['volume'] for j in joints),
                        'bounds': bounds_union([b['bounds'] for b in beams] + [j['bounds'] for j in joints])}}


def export_mt(library, case, spec):
    from mtstudio.studio.studio_source_editing import authored_workspace
    from mtstudio.language.mt_source_document import patch_parameters
    relative = spec['source_path']
    source = (library / relative).read_text(encoding='utf8')
    parameters = [{'source_symbol': k, 'default_value': v, 'unit': None if k == 'runCount' else 'm'}
                  for k, v in case['parameters'].items()]
    source = patch_parameters(source, parameters)
    workspace = authored_workspace(library, relative, source)
    if workspace['compilation_error'] or workspace.get('evaluation_error') or workspace['warnings']:
        raise ValueError('MT evaluation failed: ' + str(workspace['warnings']))
    wire = workspace['wireframe']
    result = wire['port_results']['make_output']
    centers = [p['coordinates'] for p in result['jointCenters']]
    beams = [beam_measurement(role, [p['coordinates'] for p in value['points']], centers,
                              value['length'], point_bounds([p['coordinates'] for p in value['points']]), value['valid'])
             for role, value in zip(spec['beam_roles'], result['beams'], strict=True)]
    mesh_by_id = {m['id']: m for m in wire['meshes']}
    joints = []
    for index, value in enumerate(result['joints']):
        mesh = mesh_by_id[value['id']]
        joints.append({'index': index, 'center': mesh['center'], 'radius': mesh['radius'],
                       **{k: mesh[k] for k in ['bounds', 'area', 'volume', 'valid', 'closed']}})
    line = result['baseline']
    endpoints = [line[k]['coordinates'] for k in ['startPoint', 'endPoint']]
    baseline = {'points': endpoints, 'length': math.dist(*endpoints), 'bounds': point_bounds(endpoints)}
    geometry = measured_geometry(centers, beams, joints, baseline)
    receipt = {p['source_symbol']: p['default_value'] for p in workspace['geometry']['parameters']
               if p.get('source_symbol') in case['parameters']}
    if receipt != case['parameters']:
        raise ValueError('Evaluated MT configuration differs from the requested fixed case')
    dependency_paths = sorted({c['source_path'] for c in wire['program_trace']})
    dependencies = {p: hashlib.sha256(source.encode('utf8') if p == relative else (library / p).read_bytes()).hexdigest()
                    for p in dependency_paths}
    record = {'schema': SCHEMA, 'benchmark': 'B2', 'case_id': case['id'],
              'parameters': case['parameters'], 'input_receipt': receipt, 'units': spec['units'],
              'producer': {'kind': 'mt', 'runtime': 'MT Studio / Open CASCADE',
                           'backend': wire['meshes'][0]['backend'], 'captured_at': datetime.now(timezone.utc).isoformat()},
              'source': {'root': relative, 'root_sha256': hashlib.sha256(source.encode('utf8')).hexdigest(),
                         'dependency_sha256': dependencies}, 'geometry': geometry}
    finite_tree(record)
    return record, source


def differences(left, right, tolerances):
    """Compare measured geometry with strict structure and ordered topology."""
    found = []
    def compare(a, b, path, metric='coordinate'):
        if path.rsplit('.', 1)[-1] in {'area', 'total_joint_area'}:
            metric = 'area'
        elif path.rsplit('.', 1)[-1] in {'volume', 'total_joint_volume'}:
            metric = 'volume'
        elif path.rsplit('.', 1)[-1] in {'length', 'segment_lengths', 'total_beam_length'}:
            metric = 'length'
        if isinstance(a, dict) and isinstance(b, dict):
            if a.keys() != b.keys():
                found.append({'path': path, 'reason': 'field mismatch', 'mt': list(a), 'gh': list(b)})
            for key in a.keys() & b.keys():
                compare(a[key], b[key], path + '.' + key, metric)
        elif isinstance(a, list) and isinstance(b, list):
            if len(a) != len(b):
                found.append({'path': path, 'reason': 'count/shape mismatch', 'mt': len(a), 'gh': len(b)})
            for index, (x, y) in enumerate(zip(a, b)):
                compare(x, y, f'{path}[{index}]', metric)
        elif type(a) is bool or type(b) is bool:
            if type(a) is not type(b) or a != b:
                found.append({'path': path, 'reason': 'validity/closure mismatch', 'mt': a, 'gh': b})
        elif type(a) in {float, int} and type(b) in {float, int}:
            # Counts and connectivity are exact integers; tolerances cannot
            # convert a different joint address into a matching topology.
            topology = any(token in path for token in ['joint_indices', '.segments[', '_count', '.index'])
            equal = type(a) is int and type(b) is int and a == b if topology else math.isclose(
                a, b, rel_tol=tolerances['relative'], abs_tol=tolerances[metric + '_abs'])
            if not equal:
                found.append({'path': path, 'reason': 'topology mismatch' if topology else 'measurement mismatch', 'mt': a, 'gh': b})
        elif type(a) is not type(b) or a != b:
            found.append({'path': path, 'reason': 'value/type mismatch', 'mt': a, 'gh': b})
    finite_tree(left)
    finite_tree(right)
    compare(left, right, 'geometry')
    return sorted(found, key=lambda row: row['path'])


def validate_record(record, case, spec, *, producer):
    finite_tree(record)
    for key, value in [('schema', SCHEMA), ('benchmark', 'B2'), ('case_id', case['id']),
                       ('parameters', case['parameters']), ('input_receipt', case['parameters']), ('units', spec['units'])]:
        if record.get(key) != value:
            raise ValueError('Reference contract mismatch: ' + key)
    identity = record.get('producer', {})
    if identity.get('kind') != producer or identity.get('test_only') or record.get('test_only'):
        raise ValueError('A synthetic or wrong-runtime export cannot establish GH acceptance')
    if not identity.get('captured_at') or not identity.get('runtime'):
        raise ValueError('Runtime version and capture time are required')
    stamp = datetime.fromisoformat(identity['captured_at'])
    if stamp.tzinfo is None:
        raise ValueError('Capture time must include its timezone')
    geometry = record['geometry']
    if [b['role'] for b in geometry['beams']] != spec['beam_roles']:
        raise ValueError('Missing, duplicate or reordered named beam roles')
    centers, joints = geometry['joint_centers'], geometry['joints']
    if len(centers) != len(joints) or not centers:
        raise ValueError('Joint centers and native solids must be paired')
    def point(value):
        return isinstance(value, list) and len(value) == 3 and all(type(x) in {float, int} for x in value)
    def box(value):
        return isinstance(value, list) and len(value) == 6 and all(type(x) in {float, int} for x in value) and all(value[i] <= value[i+3] for i in range(3))
    if not all(point(c) for c in centers):
        raise ValueError('Expected three-dimensional joint coordinates')
    for index, joint in enumerate(joints):
        if type(joint['index']) is not int or joint['index'] != index or joint['valid'] is not True or joint['closed'] is not True:
            raise ValueError('Reference joints must be ordered valid closed native solids')
        if not point(joint['center']) or math.dist(joint['center'], centers[index]) > spec['tolerances']['coordinate_abs']:
            raise ValueError('Native joint center does not match its ordered point')
        if not box(joint['bounds']) or any(type(joint[k]) not in {float, int} or joint[k] <= 0 for k in ['radius', 'area', 'volume']):
            raise ValueError('Native joint measurements must be positive and bounded')
    for beam in geometry['beams']:
        if beam['valid'] is not True or len(beam['points']) < 2 or not all(point(p) for p in beam['points']):
            raise ValueError('Reference beams must be native ordered polylines')
        if not box(beam['bounds']) or type(beam['length']) not in {float, int} or beam['length'] <= 0:
            raise ValueError('Invalid native beam measurements')
        indices = [joint_index(p, centers, spec['tolerances']['coordinate_abs']) for p in beam['points']]
        if any(type(i) is not int for i in beam['joint_indices']) or any(type(i) is not int for pair in beam['segments'] for i in pair):
            raise ValueError('Connectivity addresses must be explicit integer indices')
        if indices != beam['joint_indices'] or beam['segments'] != [[a, b] for a, b in zip(indices, indices[1:])]:
            raise ValueError('Beam connectivity does not describe its actual ordered points')
        if type(beam['segment_count']) is not int or beam['segment_count'] != len(indices) - 1:
            raise ValueError('Segment count does not match ordered connectivity')
        measured_lengths = [math.dist(a, b) for a, b in zip(beam['points'], beam['points'][1:])]
        if differences({'segment_lengths': measured_lengths}, {'segment_lengths': beam['segment_lengths']}, spec['tolerances']):
            raise ValueError('Segment measurements do not match the ordered polyline vertices')
        if not math.isclose(sum(beam['segment_lengths']), beam['length'], abs_tol=spec['tolerances']['length_abs'], rel_tol=spec['tolerances']['relative']):
            raise ValueError('Native curve length does not match its straight polyline segments')
    baseline = geometry['baseline']
    if len(baseline['points']) != 2 or not all(point(p) for p in baseline['points']) or not box(baseline['bounds']):
        raise ValueError('A measured baseline needs two points and valid bounds')
    if type(baseline['length']) not in {float, int} or baseline['length'] <= 0:
        raise ValueError('Native baseline length must be positive')
    expected = measured_geometry(centers, geometry['beams'], joints, geometry['baseline'])['summary']
    if differences({'summary': expected}, {'summary': geometry['summary']}, spec['tolerances']):
        raise ValueError('Summary measurements are inconsistent with native results')


def local_invariants(record, case, spec):
    """Independent tutorial arithmetic. These are explicitly not GH evidence."""
    p, g = case['parameters'], record['geometry']
    runs = p['runCount']
    centers = [[i * p['length'] / (2 * runs), 0, p['height'] if i % 2 else 0] for i in range(2 * runs + 1)]
    paths = [list(range(0, 2*runs+1, 2)), list(range(1, 2*runs, 2)), list(range(2*runs+1))]
    lengths = [p['length'], p['length'] * (runs-1) / runs,
               2*runs * math.hypot(p['length']/(2*runs), p['height'])]
    t = spec['tolerances']
    checks = {
        'joint_coordinates_and_order': not differences({'points': centers}, {'points': g['joint_centers']}, t),
        'beam_connectivity_and_order': [b['joint_indices'] for b in g['beams']] == paths,
        'native_beam_lengths': all(math.isclose(b['length'], length, abs_tol=t['length_abs'], rel_tol=t['relative']) for b, length in zip(g['beams'], lengths)),
        'native_joint_measurements': len(g['joints']) == 2*runs+1 and all(
            j['valid'] and j['closed'] and math.isclose(j['radius'], p['jointRadius'], abs_tol=t['coordinate_abs'])
            and math.isclose(j['area'], 4*math.pi*p['jointRadius']**2, abs_tol=t['area_abs'], rel_tol=t['relative'])
            and math.isclose(j['volume'], 4*math.pi*p['jointRadius']**3/3, abs_tol=t['volume_abs'], rel_tol=t['relative']) for j in g['joints']),
        'baseline_endpoints': not differences({'points': [[0, 0, 0], [p['length'], 0, 0]]}, {'points': g['baseline']['points']}, t),
        'native_bounds': not differences({'bounds': [-p['jointRadius'], -p['jointRadius'], -p['jointRadius'],
                                            p['length'] + p['jointRadius'], p['jointRadius'], p['height'] + p['jointRadius']]},
                                        {'bounds': g['summary']['bounds']}, t),
    }
    return {name: 'PASS' if passed else 'FAIL' for name, passed in checks.items()}


def compare_reference(candidate, reference, case, spec, adapter):
    validate_record(candidate, case, spec, producer='mt')
    validate_record(reference, case, spec, producer='grasshopper')
    source = reference.get('source', {})
    if source.get('definition_url') != adapter['definition_url'] or source.get('definition_sha256') != adapter['definition_sha256']:
        raise ValueError('GH export is not from the pinned official definition')
    if source.get('adapter_sha256') != digest(REFERENCE / 'grasshopper_adapter.json'):
        raise ValueError('GH export uses a different component mapping')
    if source.get('cases_sha256') != digest(REFERENCE / 'cases.json'):
        raise ValueError('GH export uses a different fixed-case specification')
    if source.get('capture_script_sha256') != digest(ROOT / 'tools/benchmarks/capture_b2_grasshopper.py'):
        raise ValueError('GH export uses an unrecognized capture script revision')
    runtime = reference['producer']
    if not runtime.get('rhino_version') or not runtime.get('grasshopper_version') or runtime.get('document_units') != 'Meters':
        raise ValueError('Actual Rhino/GH versions and metre document units are required')
    tolerance = runtime.get('document_tolerance')
    if type(tolerance) not in {float, int} or not 0 < tolerance <= spec['tolerances']['coordinate_abs']:
        raise ValueError('The Rhino document tolerance must meet the predeclared coordinate tolerance')
    trees = reference.get('grasshopper_trees', {})
    expected_counts = {'centers': len(reference['geometry']['joint_centers']), 'joints': len(reference['geometry']['joints']),
                       'raw_beams': 3, 'bottom': 1, 'top': 1, 'web': 1, 'baseline': 1}
    if trees.keys() != expected_counts.keys() or any(len(trees[k]) != 1 or trees[k][0]['count'] != count for k, count in expected_counts.items()):
        raise ValueError('B2 list normalization requires one nonempty GH branch per output')
    if any(not isinstance(tree[0]['path'], list) or not tree[0]['path'] or any(type(i) is not int for i in tree[0]['path']) for tree in trees.values()):
        raise ValueError('Preserve actual integer GH branch paths in the reference export')
    raw = reference.get('raw_beams', [])
    by_role = {b['role']: b for b in reference['geometry']['beams']}
    if [b['role'] for b in raw] != adapter['raw_beam_roles'] or any(b != by_role[b['role']] for b in raw):
        raise ValueError('Raw GH beam order does not match the explicit named-role mapping')
    mismatches = differences(candidate['geometry'], reference['geometry'], spec['tolerances'])
    def passed(predicate):
        return 'FAIL' if any(predicate(row['path']) for row in mismatches) else 'PASS'
    criteria = {
        'joint_coordinates_and_order': passed(lambda p: '.joint_centers' in p or '.joints[' in p and any(k in p for k in ['.center', '.index'])),
        'beam_connectivity_and_order': passed(lambda p: p == 'geometry.beams' or '.beams[' in p and any(k in p for k in ['.points', '.joint_indices', '.segments', '.segment_count', '.role'])),
        'native_lengths': passed(lambda p: '.length' in p or '.segment_lengths' in p or '.total_beam_length' in p),
        'native_bounds': passed(lambda p: '.bounds' in p),
        'native_solid_measurements': passed(lambda p: p == 'geometry.joints' or '.joints[' in p and any(k in p for k in ['.area', '.volume', '.radius', '.valid', '.closed']) or any(k in p for k in ['.total_joint_area', '.total_joint_volume', '.joint_count'])),
    }
    return {'status': 'PASS' if not mismatches else 'FAIL', 'criteria': criteria,
            'difference_count': len(mismatches), 'differences': mismatches}


def import_references(library, directory, destination=REFERENCE):
    """Validate the complete capture set before preserving any reference bytes."""
    spec = read_json(REFERENCE / 'cases.json')
    adapter = read_json(REFERENCE / 'grasshopper_adapter.json')
    pending = []
    for case in spec['cases']:
        path = Path(directory) / (case['id'] + '.json')
        raw = path.read_bytes()
        candidate, _ = export_mt(Path(library), case, spec)
        # A genuine measured mismatch is saved and reported as FAIL. Invalid
        # provenance, a synthetic export or malformed data is never imported.
        compare_reference(candidate, parse_json(raw.decode('utf8')), case, spec, adapter)
        target = Path(destination) / 'gh' / path.name
        if target.exists() and target.read_bytes() != raw:
            raise ValueError('Refusing to replace an existing GH capture: ' + str(target))
        pending.append((target, raw))
    for target, raw in pending:
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            with target.open('xb') as out:
                out.write(raw)


def run_acceptance(library, destination=REFERENCE):
    spec = read_json(REFERENCE / 'cases.json')
    adapter = read_json(REFERENCE / 'grasshopper_adapter.json')
    destination = Path(destination)
    rows = []
    for case in spec['cases']:
        mt, source = export_mt(Path(library), case, spec)
        validate_record(mt, case, spec, producer='mt')
        local = local_invariants(mt, case, spec)
        write_json(destination / 'mt' / (case['id'] + '.json'), mt)
        with (destination / 'mt' / (case['id'] + '.mt')).open('w', encoding='utf8', newline='') as out:
            out.write(source)
        path = destination / 'gh' / (case['id'] + '.json')
        comparison = {'status': 'PENDING', 'criteria': {k: 'PENDING' for k in GH_CRITERIA},
                      'reason': 'No captured Rhino/Grasshopper execution export exists for this case.'}
        if path.exists():
            try:
                comparison = compare_reference(mt, read_json(path), case, spec, adapter)
            except (ValueError, KeyError, TypeError) as exc:
                comparison = {'status': 'FAIL', 'reference_validation': 'FAIL',
                              'criteria': {k: 'NOT_RUN' for k in GH_CRITERIA}, 'reason': str(exc)}
        rows.append({'case_id': case['id'], 'parameters': case['parameters'], 'mt_invariants': local,
                     'mt_export_sha256': digest(destination / 'mt' / (case['id'] + '.json')),
                     'mt_source_sha256': mt['source']['root_sha256'], 'gh_export': path.relative_to(destination).as_posix(),
                     'gh_export_sha256': digest(path) if path.exists() else None, 'comparison': comparison})
    accepted = all(all(v == 'PASS' for v in row['mt_invariants'].values()) and row['comparison']['status'] == 'PASS' for row in rows)
    failed = any('FAIL' in row['mt_invariants'].values() or row['comparison']['status'] == 'FAIL' for row in rows)
    report = {'schema': 'mt-gh-b2-acceptance-v1', 'benchmark': 'B2', 'accepted': accepted,
              'acceptance_scope': 'B2 numerical reference geometry for three fixed cases; editor regressions are verified separately.',
              'status': 'ACCEPTED' if accepted else 'FAIL' if failed else 'NOT_ACCEPTED_MISSING_GH_REFERENCE',
              'reference_kind': 'Captured execution of the official GH definition; analytic tests cannot satisfy this gate.',
              'cases_sha256': digest(REFERENCE / 'cases.json'), 'adapter_sha256': digest(REFERENCE / 'grasshopper_adapter.json'),
              'tolerances': spec['tolerances'], 'cases': rows,
              'next_benchmark': 'B3' if accepted else None, 'b1_smooth_loft': 'SEPARATE_GEOMETRY_CAPABILITY'}
    write_json(destination / 'acceptance.json', report)
    lines = ['# B2 numerical reference acceptance', '', '**' + report['status'] + '**', '',
             'GH evidence must come from an actual execution of the pinned official definition. Local arithmetic/native tests do not substitute for it.', '',
             '| Case | Runs | Length (m) | Height (m) | Radius (m) | MT invariants | Actual GH comparison |',
             '|---|---:|---:|---:|---:|---|---|']
    for row in rows:
        p = row['parameters']
        local = 'PASS' if set(row['mt_invariants'].values()) == {'PASS'} else 'FAIL'
        lines.append(f"| {row['case_id']} | {p['runCount']} | {p['length']} | {p['height']} | {p['jointRadius']} | {local} | {row['comparison']['status']} |")
    lines += ['', '| Criterion | Small | Nominal | Larger |', '|---|---|---|---|']
    for name in rows[0]['mt_invariants']:
        lines.append('| MT: ' + name + ' | ' + ' | '.join(r['mt_invariants'][name] for r in rows) + ' |')
    for name in GH_CRITERIA:
        lines.append('| GH comparison: ' + name + ' | ' + ' | '.join(r['comparison']['criteria'][name] for r in rows) + ' |')
    lines += ['', '## Evidence', '']
    for row in rows:
        name = row['case_id']
        lines.append(f'- {name}: [MT measurements](mt/{name}.json), [exact MT draft](mt/{name}.mt); GH comparison: {row["comparison"]["status"]}.')
        if row['comparison'].get('reason'):
            lines.append('  ' + row['comparison']['reason'])
        elif row['comparison'].get('difference_count'):
            lines.append('  ' + str(row['comparison']['difference_count']) + ' differences; see acceptance.json for exact paths and values.')
    lines += ['', 'B3 may proceed to reference acceptance only after B2 is accepted. B1 smooth loft remains a separate geometry capability task.',
              '', 'This record covers numerical reference geometry; source/Node/3D regressions are verified separately.', '']
    (destination / 'acceptance.md').write_text('\n'.join(lines), encoding='utf8')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, default=ROOT / 'model_library')
    parser.add_argument('--destination', type=Path, default=REFERENCE)
    parser.add_argument('--import-gh', type=Path, help='Directory of actual Rhino capture exports; existing reference bytes are never replaced')
    args = parser.parse_args()
    if args.import_gh:
        import_references(args.library, args.import_gh, args.destination)
    report = run_acceptance(args.library, args.destination)
    print(json.dumps({'status': report['status'], 'accepted': report['accepted'], 'cases': [
        {'id': row['case_id'], 'mt': row['mt_invariants'], 'gh': row['comparison']['status']} for row in report['cases']]}, indent=2))
    return 0 if report['accepted'] else 1 if report['status'] == 'FAIL' else 2


if __name__ == '__main__':
    raise SystemExit(main())
