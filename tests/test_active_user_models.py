"""Active examples must execute; reusable definitions must state their inputs."""
import hashlib
import math
from pathlib import Path
import tempfile
import unittest

from kg2_methods import compile_catalog
from mt_collection_components import collection_callable
from mt_composites import method_class
from mt_descriptor import parse_descriptor
from mt_iteration import validate_iterations
from studio_library_workspace import library_workspace, evaluate_workspace
from studio_library import source_path


LIBRARY = Path(__file__).resolve().parents[1] / 'model_library'


def active_paths(root):
    user = root / 'User Library'
    return sorted(p.relative_to(root).as_posix() for p in user.rglob('*.mt')
                  if p.relative_to(user).parts[0] != 'old')


def assert_preview(test, workspace):
    test.assertFalse(workspace.get('compilation_error'))
    test.assertFalse(workspace.get('evaluation_error'))
    test.assertFalse(workspace.get('warnings'))
    result = evaluate_workspace(workspace, {})
    test.assertFalse(result.get('warnings'))
    wireframe = result['wireframe']
    test.assertTrue(wireframe.get('port_results', {}).get('make_output'))
    for mesh in wireframe.get('meshes', []):
        test.assertIsNot(mesh.get('valid'), False)
        test.assertTrue(all(math.isfinite(value) for vertex in mesh['vertices'] for value in vertex))
        if mesh.get('kind') == 'Solid':
            test.assertTrue(mesh.get('closed'))
            test.assertGreater(mesh.get('volume', 0), 0)
    return wireframe


class MethodIdentityRegressionTests(unittest.TestCase):
    def test_same_named_classes_keep_their_contracts_and_results(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for project, increment in [('One', 1), ('Two', 100)]:
                folder = root / 'User Library' / project
                folder.mkdir(parents=True)
                (folder / 'Part.mt').write_text('''MT Part {
                  methodSignature {
                    input Integer value source configuration.value;
                    output Integer result source algorithm.result;
                  }
                  configuration { parameter Integer value default 2; }
                  algorithm { let Integer result = inputs.value + %d; }
                }''' % increment)
            folder = root / 'User Library/Assembly'
            folder.mkdir()
            relative = 'User Library/Assembly/Assembly.mt'
            (root / relative).write_text('''MT Assembly {
              methodSignature { output List<Integer> values source algorithm.values; }
              algorithm {
                module One.Part first;
                module Two.Part second;
                let List<Integer> values = [first.result, second.result];
              }
            }''')
            catalog = compile_catalog(root)
            self.assertFalse(catalog['problems'])
            one, two = (method_class(catalog, name) for name in ['One.Part', 'Two.Part'])
            self.assertNotEqual(one['id'], two['id'])
            for method in [one, two]:
                template = next(t for t in catalog['templates'] if t['source_path'] == method['source_path'])
                self.assertEqual(template['methods'][0]['id'], method['id'])
            workspace = library_workspace(root, relative, compiled_catalog=catalog)
            self.assertEqual(assert_preview(self, workspace)['port_results']['make_output']['values'], [3, 102])
            # A single selected scope and a source override must also resolve by class.
            scoped = compile_catalog(root, allowed_paths=set(active_paths(root)), source_overrides={
                'User Library/Two/Part.mt': (root / 'User Library/Two/Part.mt').read_text().replace('+ 100', '+ 200')})
            workspace = library_workspace(root, relative, compiled_catalog=scoped)
            self.assertEqual(assert_preview(self, workspace)['port_results']['make_output']['values'], [3, 202])


class ActiveUserModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = compile_catalog(LIBRARY)
        cls.paths = active_paths(LIBRARY)

    def test_active_defaults_and_declared_input_requirements(self):
        before = {p: hashlib.sha256(p.read_bytes()).digest() for p in LIBRARY.rglob('*.mt')}
        self.assertFalse(self.catalog['problems'])
        self.assertEqual(len({m['id'] for m in self.catalog['methods']}), len(self.catalog['methods']))
        templates = {t['source_path']: t for t in self.catalog['templates']}
        for relative in self.paths:
            with self.subTest(path=relative):
                template = templates[relative]
                required = {p['name'] for p in template['parameters'] if p.get('required')}
                workspace = library_workspace(LIBRARY, relative, compiled_catalog=self.catalog)
                self.assertFalse(workspace.get('compilation_error'))
                method = next((m for m in self.catalog['methods'] if m['source_path'] == relative
                               and m.get('mt_body') is not None and not m.get('type_definition_id')), None)
                if method:
                    validate_iterations(method, self.catalog, allow_incomplete=True, require_bound_outputs=True)
                    self.assertTrue(collection_callable(method, self.catalog))
                if workspace['definition_only']:
                    self.assertIn('role Interface;', workspace['source'])
                    self.assertFalse(evaluate_workspace(workspace, {})['wireframe']['points'])
                elif required:
                    # Missing caller geometry/data is an intentional reusable contract.
                    self.assertRegex(workspace.get('evaluation_error', ''), r'\.(?:' + '|'.join(required) + r'): .*required binding')
                    self.assertTrue(all('required binding' in warning for warning in workspace['warnings']))
                    self.assertEqual(sum(len(evaluate_workspace(workspace, {})['wireframe'].get(k, []))
                                         for k in ['points', 'curves', 'meshes']), 0)
                else:
                    assert_preview(self, workspace)
        self.assertEqual(before, {p: hashlib.sha256(p.read_bytes()).digest() for p in LIBRARY.rglob('*.mt')})

    def test_configurator_variants_preserve_native_preview(self):
        cases = [
            ('WingConfigurator/WingConfigurator.mt', {'details': 'false'}),
            ('WingConfigurator/WingConfigurator.mt', {'side': '-1', 'hingeFraction': '0.7', 'deflection': '10 deg'}),
            ('TailConfigurator/HorizontalTail.mt', {'details': 'false', 'elevatorDeflection': '-10 deg'}),
            ('TailConfigurator/VerticalTail.mt', {'rudderDeflection': '10 deg'}),
            ('PylonConfigurator/AftPylonPair.mt', {'details': 'false'}),
            ('PylonConfigurator/UnderWingPylon.mt', {'details': 'false'}),
            ('BWBConfigurator/BWBConfigurator.mt', {'details': 'false'}),
            ('AircraftConfigurator/AircraftConfigurator.mt', {'blendedWingBody': 'true'}),
        ]
        for path, changes in cases:
            relative = 'User Library/' + path
            relative = source_path(LIBRARY,relative).relative_to(LIBRARY).as_posix()
            with self.subTest(path=relative, changes=changes):
                source = (LIBRARY / relative).read_text(encoding='utf-8')
                from mt_source_document import mask
                import re
                for name, expression in changes.items():
                    match = re.search(r'\bparameter\s+\w+\s+' + re.escape(name) + r'\b[^;]*\bdefault\s+([^;]+);', mask(source))
                    self.assertIsNotNone(match)
                    start, end = match.span(1)
                    source = source[:start] + expression + source[end:]
                parse_descriptor(source)
                catalog = compile_catalog(LIBRARY, source_overrides={relative: source})
                workspace = library_workspace(LIBRARY, relative, source_override=source, compiled_catalog=catalog)
                wireframe = assert_preview(self, workspace)
                self.assertTrue(wireframe.get('meshes'))
                outputs = wireframe['port_results']['make_output']
                if path == 'WingConfigurator/WingConfigurator.mt':
                    self.assertEqual(len(outputs['ribs']), outputs['ribCount'])
                    if changes.get('details') == 'false':
                        self.assertEqual(outputs['ribCount'], 2)
                    if changes.get('side') == '-1':
                        self.assertTrue(outputs['controlRibs'])
                        self.assertLess(outputs['frontSparPoints'][-1]['coordinates'][1], 0)
                if path == 'AircraftConfigurator/AircraftConfigurator.mt':
                    self.assertTrue(outputs['bodyRibs'])
                    self.assertTrue(outputs['cabinFloor'])
                    self.assertEqual(outputs['fuselageSkins'], [])


if __name__ == '__main__':
    unittest.main()
