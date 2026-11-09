"""MT topology, native straight members and source-backed roof demonstrations."""
import copy
import hashlib
import json
import math
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

from geometry_backend import BackendUnavailable
from geometry_curves_solids import cylinder_shape, native_cylinder
from kg2_methods import compile_catalog, parse_mt
from mt_composites import method_class
from mt_compute import ComputeRuntime, plain, wrap
from mt_structure_contract import validate_structure
from studio_body_editing import edit_module
from studio_configuration import edit_configuration
from studio_source_editing import authored_workspace, save_source

ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / 'model_library'
ROOF = 'User Library/SaddleRoof/SaddleRoof.mt'
DIAGRID = 'User Library/SaddleRoof/SaddleDiagrid.mt'
CYLINDER = 'Standard Library/Geometry/06Solids/Cylinder.mt'
WEB = 'Standard Library/Geometry/09Assembly/PyramidalCellWeb.mt'
SADDLE = 'Standard Library/Geometry/10Surfaces/SaddleSurface.mt'


def axis(start, end):
    return {'startPoint': {'coordinates': start}, 'endPoint': {'coordinates': end}}


class NativeCylinderTests(unittest.TestCase):
    def test_real_oriented_solid_has_three_faces_native_volume_area_and_tight_bounds(self):
        from OCP.BRepAdaptor import BRepAdaptor_Surface
        from OCP.BRepCheck import BRepCheck_Analyzer
        from OCP.TopAbs import TopAbs_SOLID, TopAbs_FACE
        from OCP.TopExp import TopExp_Explorer
        from OCP.TopoDS import TopoDS
        from OCP.GeomAbs import GeomAbs_Cylinder
        for a, b in [([1, 2, 3], [1, 2, 8]), ([2, -3, 4], [-1, 1, 6]), ([0, 0, 5], [0, 0, 0])]:
            with self.subTest(axis=(a, b)):
                r = .17
                shape = cylinder_shape(axis(a, b), r)
                self.assertEqual(shape.ShapeType(), TopAbs_SOLID)
                self.assertTrue(BRepCheck_Analyzer(shape).IsValid())
                explorer = TopExp_Explorer(shape, TopAbs_FACE)
                native, faces = None, 0
                while explorer.More():
                    surface = BRepAdaptor_Surface(TopoDS.Face_s(explorer.Current()))
                    if surface.GetType() == GeomAbs_Cylinder:
                        native = surface.Cylinder()
                    faces += 1
                    explorer.Next()
                self.assertEqual(faces, 3)
                self.assertIsNotNone(native)
                self.assertAlmostEqual(native.Radius(), r)
                direction = native.Axis().Direction()
                length = math.dist(a, b)
                expected_direction = [(y-x)/length for x, y in zip(a, b)]
                for actual, expected in zip([direction.X(), direction.Y(), direction.Z()], expected_direction):
                    self.assertAlmostEqual(actual, expected)
                result = native_cylinder(axis(a, b), r)
                self.assertTrue(result['valid'] and result['closed'])
                self.assertEqual(result['representation'], 'flat-capped cylinder')
                self.assertAlmostEqual(result['volume'], math.pi*r*r*length, places=10)
                self.assertAlmostEqual(result['area'], 2*math.pi*r*(length+r), places=10)
                radial = [r*math.sqrt(1-d*d) for d in expected_direction]
                bounds = [min(x, y)-d for x, y, d in zip(a, b, radial)] + [max(x, y)+d for x, y, d in zip(a, b, radial)]
                for actual, expected in zip(result['bounds'], bounds):
                    self.assertAlmostEqual(actual, expected, places=6)

    def test_bad_axes_radii_and_absent_backend_fail_even_with_a_warm_cache(self):
        valid = axis([0, 0, 0], [0, 0, 2])
        native_cylinder(valid, .1)
        for value in [0, -1, True, float('inf'), float('nan')]:
            with self.subTest(radius=value), self.assertRaises(ValueError):
                native_cylinder(valid, value)
        for value in [axis([1, 2, 3], [1, 2, 3]), axis([0, 0, 0], [1, float('inf'), 0]), axis([0, 0], [1, 2])]:
            with self.subTest(axis=value), self.assertRaises(ValueError):
                native_cylinder(value, .1)
        with patch.dict(sys.modules, {'OCP': None}), self.assertRaises(BackendUnavailable):
            native_cylinder(valid, .1)
        changed = native_cylinder(valid, .1)
        changed['vertices'][0][0] = 900
        self.assertNotEqual(native_cylinder(valid, .1)['vertices'][0][0], 900)

    def test_native_mt_contract_rejects_forged_units_or_ignored_argument_expressions(self):
        source = (LIBRARY / CYLINDER).read_text(encoding='utf8')
        for bad in [source.replace('input Length radius', 'input Real radius'),
                    source.replace('radius = inputs.radius;', 'radius = inputs.radius * 2;')]:
            with self.assertRaises(ValueError):
                parse_mt(LIBRARY / CYLINDER, LIBRARY, source=bad)


class SaddleTopologyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = compile_catalog(LIBRARY)

    def call(self, name, **values):
        method = method_class(self.catalog, name)
        types = {p['name']: p['type'] for p in method['method_signature']['value_inputs']}
        return plain(ComputeRuntime(self.catalog).call(method, {n: wrap(v, types[n]) for n, v in values.items()}, 'proof'))

    def surfaces(self):
        upper = self.call('Geometry.Surfaces.SaddleSurface', width=12, depth=10, elevation=6, rise=3)['surface']
        lower = self.call('Geometry.Surfaces.SaddleSurface', width=12, depth=10, elevation=4, rise=0)['surface']
        return upper, lower

    def test_collection_cell_addresses_corners_and_rectangular_shape_are_explicit(self):
        grid = [[0, 1, 2], [10, 11, 12], [20, 21, 22]]
        result = self.call('Collections.Grids.CellCorners<Integer>', grid=grid)
        self.assertEqual(result, {'corner00': [0, 1, 10, 11], 'corner10': [10, 11, 20, 21],
            'corner01': [1, 2, 11, 12], 'corner11': [11, 12, 21, 22], 'addresses': [[0, 0], [0, 1], [1, 0], [1, 1]]})
        self.assertEqual(self.call('Collections.Grids.CornerItems<Integer>', grid=grid)['items'], [0, 20, 22, 2])
        for malformed in [[], [[0]], [[0, 1], [2]]]:
            with self.subTest(grid=malformed), self.assertRaises(ValueError):
                self.call('Collections.Grids.CellCorners<Integer>', grid=malformed)

    def test_saddle_is_native_and_cell_centre_sampling_has_correct_uv_and_normals(self):
        upper, _ = self.surfaces()
        self.assertTrue(upper['valid'])
        self.assertEqual([p[2] for p in upper['surface_spec']['corners']], [9, 6, 6, 9])
        grid = self.call('Geometry.Surfaces.SampleCellCenters', surface=upper, uDivisions=3, vDivisions=5)
        self.assertEqual([len(grid['points']), len(grid['points'][0])], [3, 5])
        for r in range(3):
            for c in range(5):
                u, v = (r+.5)/3, (c+.5)/5
                p = grid['points'][r][c]['coordinates']
                self.assertEqual(grid['uv'][r][c], [u, v])
                self.assertAlmostEqual(p[0], 12*u)
                self.assertAlmostEqual(p[1], 10*v)
                self.assertAlmostEqual(p[2], 6+3*((1-u)*(1-v)+u*v))
                self.assertAlmostEqual(sum(x*x for x in grid['normals'][r][c]), 1)
        self.assertNotEqual(grid['normals'][0][0], grid['normals'][-1][-1])

    def test_asymmetric_space_frame_topology_has_no_missing_duplicate_or_cross_cell_members(self):
        upper, lower = self.surfaces()
        for u, v in [(2, 2), (3, 5), (4, 3), (8, 8)]:
            with self.subTest(divisions=(u, v)):
                f = self.call('Geometry.Assembly.SpaceFrameBetweenSurfaces', upperSurface=upper, lowerSurface=lower, uDivisions=u, vDivisions=v)
                self.assertEqual((len(f['upperNodes']), len(f['upperNodes'][0])), (u+1, v+1))
                self.assertEqual((len(f['lowerNodes']), len(f['lowerNodes'][0])), (u, v))
                self.assertEqual([len(f[k]) for k in ['upperLines', 'lowerLines', 'webLines']], [2*u*v+u+v, 2*u*v-u-v, 4*u*v])
                self.assertEqual(f['cellAddresses'], [[r, c] for r in range(u) for c in range(v)])
                all_lines = [*f['upperLines'], *f['lowerLines'], *f['webLines']]
                edges = [tuple(sorted(tuple(line[k]['coordinates']) for k in ['startPoint', 'endPoint'])) for line in all_lines]
                self.assertEqual(len(set(edges)), 8*u*v)
                for index, (r, c) in enumerate(f['cellAddresses']):
                    group = f['cellWebs'][index]
                    expected = [f['upperNodes'][a][b]['coordinates'] for a, b in [(r, c), (r+1, c), (r, c+1), (r+1, c+1)]]
                    self.assertEqual([line['endPoint']['coordinates'] for line in group], expected)
                    self.assertTrue(all(line['startPoint']['coordinates'] == f['lowerNodes'][r][c]['coordinates'] for line in group))
                    self.assertAlmostEqual(f['lowerNodes'][r][c]['coordinates'][0], 12*(r+.5)/u)
                    self.assertAlmostEqual(f['lowerNodes'][r][c]['coordinates'][1], 10*(c+.5)/v)
                self.assertEqual(len(f['supportNodes']), 4)

    def test_diagrid_phase_changes_endpoints_and_only_exports_connected_nodes(self):
        upper, _ = self.surfaces()
        for u, v in [(1, 1), (3, 4), (4, 4)]:
            results = []
            for phase in [0, 1]:
                result = self.call('Geometry.Assembly.DiagridOnSurface', surface=upper, uDivisions=u, vDivisions=v, phase=phase)
                self.assertEqual(len(result['lines']), u*v)
                expected = [[r, c] for r in range(u+1) for c in range(v+1) if (r+c+phase)%2 == 0]
                self.assertEqual(result['nodeAddresses'], expected)
                nodes = {tuple(p['coordinates']) for p in result['nodes']}
                endpoints = {tuple(line[k]['coordinates']) for line in result['lines'] for k in ['startPoint', 'endPoint']}
                self.assertEqual(nodes, endpoints)
                results.append(nodes)
            self.assertFalse(results[0] & results[1])

    def test_ground_supports_follow_node_xy_and_stop_at_authored_ground(self):
        nodes = [{'coordinates': p} for p in [[1, 2, 6], [3, -4, 9]]]
        result = self.call('Geometry.Assembly.SupportColumns', nodes=nodes, groundZ=-1, radius=.2)
        for line, solid, node in zip(result['axes'], result['solids'], nodes):
            self.assertEqual(line['startPoint']['coordinates'], node['coordinates'])
            self.assertEqual(line['endPoint']['coordinates'], [*node['coordinates'][:2], -1])
            self.assertAlmostEqual(solid['bounds'][2], -1, places=6)
            self.assertAlmostEqual(solid['volume'], math.pi*.2**2*(node['coordinates'][2]+1))
        for z in [6, 7]:
            with self.assertRaises(ValueError):
                self.call('Geometry.Curves.VerticalLinesToElevation', nodes=[nodes[0]], groundZ=z)


class SaddleProjectTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.saved_hashes = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in LIBRARY.rglob('*.mt')}
        cls.workspaces = {p: authored_workspace(LIBRARY, p) for p in [ROOF, DIAGRID]}

    @classmethod
    def tearDownClass(cls):
        if cls.saved_hashes != {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in LIBRARY.rglob('*.mt')}:
            raise AssertionError('Roof tests must not edit installed modelling sources')

    def test_default_roofs_are_real_native_solids_and_graphs_only_show_declared_mt_calls(self):
        expected = {ROOF: (133, [40, 24, 64, 4]), DIAGRID: (30, [16, 13])}
        for relative, (meshes, counts) in expected.items():
            w = self.workspaces[relative]
            self.assertFalse(w['compilation_error'])
            self.assertFalse(w.get('evaluation_error'))
            self.assertFalse(w['warnings'])
            self.assertEqual(len(w['wireframe']['meshes']), meshes)
            self.assertEqual(len([n for n in w['body_graph']['nodes'] if n['kind'] == 'Module']), 4)
            for mesh in w['wireframe']['meshes']:
                self.assertTrue(mesh['valid'])
                if 'volume' in mesh:
                    self.assertTrue(mesh['closed'])
                    self.assertEqual(mesh['representation'], 'flat-capped cylinder')
                    self.assertAlmostEqual(mesh['volume'], math.pi*mesh['radius']**2*mesh['axis_length'], places=9)
            values = w['wireframe']['port_results']['make_output']
            keys = ['upperMembers', 'lowerMembers', 'webMembers', 'columns'] if relative == ROOF else ['members', 'columns']
            self.assertEqual([len(values[k]) for k in keys], counts)
            self.assertTrue(all((LIBRARY / n['class_source_path']).is_file() for n in w['body_graph']['nodes'] if n['kind'] == 'Module'))

    def test_configuration_recomputes_members_phase_and_native_radius_without_saving(self):
        w = self.workspaces[ROOF]
        for parameter, expression in [('uDivisions', '3'), ('vDivisions', '5'), ('memberRadius', '0.12 m'), ('groundZ', '-1 m')]:
            w = edit_configuration(LIBRARY, dict(source_path=ROOF, source=w['source'], parameter=parameter, expression=expression))
        self.assertEqual(len(w['wireframe']['meshes']), 8*3*5+4+1)
        v = w['wireframe']['port_results']['make_output']
        self.assertTrue(all(s['radius'] == .12 for name in ['upperMembers', 'lowerMembers', 'webMembers'] for s in v[name]))
        self.assertTrue(all(s['axis_end'][2] == -1 for s in v['columns']))
        phase = edit_configuration(LIBRARY, dict(source_path=DIAGRID, source=self.workspaces[DIAGRID]['source'], parameter='phase', expression='1'))
        self.assertEqual(len(phase['wireframe']['port_results']['make_output']['columns']), 12)
        self.assertEqual(len(authored_workspace(LIBRARY, ROOF)['wireframe']['meshes']), 133)

    def test_eight_by_eight_roof_has_512_members_four_columns_and_a_native_surface(self):
        from mt_source_document import patch_parameters
        for divisions in [8, 12]:
            with self.subTest(divisions=divisions):
                source = patch_parameters(self.workspaces[ROOF]['source'], [
                    {'source_symbol': 'uDivisions', 'default_value': divisions}, {'source_symbol': 'vDivisions', 'default_value': divisions}])
                w = authored_workspace(LIBRARY, ROOF, source)
                self.assertFalse(w['warnings'])
                self.assertEqual(len(w['wireframe']['meshes']), 8*divisions**2+5)
                values = w['wireframe']['port_results']['make_output']
                self.assertEqual([len(values[p]) for p in ['upperMembers', 'lowerMembers', 'webMembers', 'columns']],
                    [2*divisions**2+2*divisions, 2*divisions**2-2*divisions, 4*divisions**2, 4])
                self.assertEqual(len({m['id'] for m in w['wireframe']['meshes']}), 8*divisions**2+5)
                for mesh in w['wireframe']['meshes']:
                    self.assertTrue(mesh['valid'])
                    if 'volume' in mesh:
                        self.assertTrue(mesh['closed'])
                        self.assertAlmostEqual(mesh['volume'], math.pi*mesh['radius']**2*mesh['axis_length'], places=9)

    def test_invalid_layer_geometry_domains_and_backend_fail_without_fake_preview(self):
        w = self.workspaces[ROOF]
        for parameter, expression in [('uDivisions', '1'), ('uDivisions', '4.5'), ('lowerRise', '3 m'), ('groundZ', '9 m'), ('memberRadius', '90 deg')]:
            with self.subTest(parameter=parameter, expression=expression), self.assertRaises(ValueError):
                edit_configuration(LIBRARY, dict(source_path=ROOF, source=w['source'], parameter=parameter, expression=expression))
        with patch.dict(sys.modules, {'OCP': None}):
            failed = authored_workspace(LIBRARY, ROOF)
        self.assertTrue(failed.get('evaluation_error'))
        self.assertFalse(failed.get('wireframe', {}).get('meshes'))

    def test_mt_only_topology_and_corner_law_edits_change_the_actual_native_members(self):
        with tempfile.TemporaryDirectory(dir=ROOT / '.test-tmp') as folder:
            library = Path(folder) / 'model_library'
            shutil.copytree(LIBRARY, library)
            before = authored_workspace(library, ROOF)
            original = (library / WEB).read_text(encoding='utf8')
            changed = original.replace('a.endPoint = inputs.corner00;', 'a.endPoint = inputs.corner11;')
            self.assertNotEqual(changed, original)
            (library / WEB).write_text(changed, encoding='utf8')
            after = authored_workspace(library, ROOF)
            a = before['wireframe']['port_results']['make_output']['webMembers'][0]
            b = after['wireframe']['port_results']['make_output']['webMembers'][0]
            self.assertNotEqual(a['axis_end'], b['axis_end'])
            self.assertNotEqual(a['volume'], b['volume'])
            source = (library / SADDLE).read_text(encoding='utf8')
            (library / SADDLE).write_text(source.replace('p11.z = inputs.elevation + inputs.rise;', 'p11.z = inputs.elevation + inputs.rise * 1.5;'), encoding='utf8')
            tilted = authored_workspace(library, ROOF)
            self.assertFalse(tilted['warnings'])
            self.assertNotEqual(after['wireframe']['meshes'][0]['bounds'], tilted['wireframe']['meshes'][0]['bounds'])

    def test_node_binding_layout_save_and_reopen_persist_only_mt_source(self):
        with tempfile.TemporaryDirectory(dir=ROOT / '.test-tmp') as folder:
            library = Path(folder) / 'model_library'
            shutil.copytree(LIBRARY, library)
            for relative, symbol, bindings in [(ROOF, 'frame', {'radius': 'inputs.columnRadius'}), (DIAGRID, 'diagrid', {'phase': '1'})]:
                before = authored_workspace(library, relative)
                saved = (library / relative).read_bytes()
                node = next(n for n in before['body_graph']['nodes'] if n['id'] == 'body:algorithm.' + symbol)
                draft = edit_module(library, dict(source_path=relative, source=before['source'], scope='algorithm', symbol=symbol,
                    bindings={**node['bindings'], **bindings}))
                self.assertFalse(draft['warnings'])
                self.assertEqual((library / relative).read_bytes(), saved)
                positions = {'body:algorithm.' + symbol: {'x': 250, 'y': -110}}
                save_source(library, relative, draft['source'], before['content_hash'], node_positions=positions)
                reopened = authored_workspace(library, relative)
                self.assertEqual(reopened['wireframe'], draft['wireframe'])
                self.assertEqual(reopened['layout_positions'], positions)
                self.assertNotIn('vertices', reopened['source'])
                with self.assertRaisesRegex(ValueError, 'changed on disk'):
                    save_source(library, relative, before['source'], before['content_hash'])

    def test_cylinder_provenance_reaches_axis_mt_and_primitive_declaration(self):
        w = self.workspaces[ROOF]
        value = w['wireframe']['port_results']['make_output']['webMembers'][7]
        mesh = next(m for m in w['wireframe']['meshes'] if m['id'] == value['id'])
        provenance = mesh['provenance']
        self.assertEqual(provenance['output_port'], 'webMembers')
        self.assertEqual(provenance['element_type'], 'Solid')
        self.assertEqual(provenance['authored_at']['source_path'], 'Standard Library/Geometry/06Solids/CylindersAlongLines.mt')
        self.assertIn(CYLINDER, [row['source_path'] for row in provenance['mt_call_chain']])
        self.assertEqual(provenance['source_item']['startPoint']['coordinates'], mesh['axis_start'])
        self.assertEqual(provenance['source_item']['endPoint']['coordinates'], mesh['axis_end'])

    def test_all_new_library_sources_are_canonical_and_demo_does_not_expand_benchmark_set(self):
        manifest = json.loads((ROOT / 'tests/benchmarks/saddle_roof_demonstration.json').read_text(encoding='utf8'))
        catalog = compile_catalog(LIBRARY)
        new = [LIBRARY / p for p in manifest['standard_library_additions'] + manifest['project_sources']]
        self.assertEqual(len(new), 15)
        for path in new:
            validate_structure(path.read_text(encoding='utf8'), catalog=catalog)
        self.assertEqual([c['id'] for c in json.loads((ROOT / 'tests/benchmarks/manifest.json').read_text(encoding='utf8'))['benchmarks']], ['B1', 'B2', 'B3', 'B4', 'B5'])

    def test_kg_resolves_demo_and_all_geometry_dependencies_without_claiming_benchmark_acceptance(self):
        from mt_knowledge import KnowledgeIndex
        with tempfile.TemporaryDirectory(dir=ROOT / '.test-tmp') as folder:
            library = Path(folder) / 'model_library'
            shutil.copytree(LIBRARY, library)
            index = KnowledgeIndex(library)
            self.assertEqual(next(p for p in index.projects() if p['project_id'] == 'SaddleRoof')['origin'], 'demonstration')
            for relative in [ROOF, DIAGRID, WEB, CYLINDER]:
                graph = index.graph('SaddleRoof', relative)
                self.assertEqual(graph['revision']['index_status'], 'Complete', graph['revision']['diagnostic_text'])
                self.assertTrue(any(n['section'] == 'algorithm' for n in graph['nodes']))

    def test_http_configuration_preview_save_and_reopen_use_compact_mt_source(self):
        import threading
        from http.server import ThreadingHTTPServer
        from urllib.parse import quote
        from urllib.request import Request, urlopen
        from studio_server import StudioHandler
        with tempfile.TemporaryDirectory(dir=ROOT / '.test-tmp') as folder:
            library = Path(folder) / 'model_library'
            shutil.copytree(LIBRARY, library)
            class Handler(StudioHandler):
                library_root = library
                def log_message(self, *args):
                    pass
            server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            def request(route, payload=None):
                body = json.dumps(payload).encode('utf8') if payload is not None else None
                req = Request('http://127.0.0.1:' + str(server.server_port) + route, data=body, headers={'Content-Type': 'application/json'})
                with urlopen(req, timeout=45) as response:
                    return json.load(response)
            try:
                route = '/api/library/workspace?path=' + quote(ROOF)
                before = request(route)
                draft = request('/api/library/configuration', dict(source_path=ROOF, source=before['source'], parameter='uDivisions', expression='3'))
                self.assertEqual(len(draft['wireframe']['meshes']), 101)
                self.assertEqual(len(request(route)['wireframe']['meshes']), 133)
                payload = dict(source_path=ROOF, source=draft['source'])
                self.assertLess(len(json.dumps(payload)), 6000)
                preview = request('/api/library/evaluate', payload)
                # The preview route additionally annotates parameter origins;
                # every geometry, measurement, identity and trace value remains
                # exactly equal to the source-backed draft evaluation.
                def geometry_values(value):
                    if isinstance(value, list):
                        return [geometry_values(v) for v in value]
                    if isinstance(value, dict):
                        return {k: geometry_values(v) for k, v in value.items()
                                if k not in {'configuration_dependencies', 'parameter_origin'}}
                    return value
                self.assertEqual(geometry_values(preview['wireframe']), geometry_values(draft['wireframe']))
                member = next(m for m in preview['wireframe']['meshes'] if 'volume' in m)
                self.assertIn('memberRadius', member['provenance']['configuration_dependencies'])
                request('/api/library/save', dict(**payload, content_hash=before['content_hash']))
                reopened = request(route)
                self.assertEqual(reopened['source'], draft['source'])
                self.assertEqual(reopened['wireframe'], draft['wireframe'])
            finally:
                server.shutdown()
                server.server_close()
                thread.join()


if __name__ == '__main__':
    unittest.main()
