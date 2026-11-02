"""Library-wide contracts, references and executable-template regressions."""
from pathlib import Path
import re
import unittest

from kg2_methods import OUTPUT_TYPE_COMPATIBILITY, _block, _without_comments, compile_catalog
from mt_descriptor import qualified_name
from mt_source_document import require_local_frame, sections
from recipe_contract import MT_INPUT_TYPES, validate_recipe
from studio_library_workspace import evaluate_library_workspace, library_workspace


ROOT = Path(__file__).resolve().parents[1] / 'model_library'
STANDARD = ROOT / 'Standard Library'
EXAMPLES = ROOT / 'User Library' / 'old' / 'Examples'


class StandardLibraryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = compile_catalog(ROOT)
        cls.paths = sorted(STANDARD.rglob('*.mt'))
        cls.by_name = {qualified_name(ROOT, path): path for path in [*cls.paths,*EXAMPLES.rglob('*.mt')]}
        cls.records = {row['source_path']: row for row in cls.catalog['templates']}

    def test_class_identity_metadata_frames_and_references(self):
        self.assertFalse(self.catalog['problems'])
        for path in self.paths:
            with self.subTest(path=path.relative_to(ROOT)):
                source = path.read_text()
                clean = _without_comments(source)
                record = self.records[path.relative_to(ROOT).as_posix()]
                self.assertEqual(path.stem, record['name'])
                self.assertTrue(record['summary'])
                require_local_frame(source)
                configuration = _block(clean, 'configuration') or ''
                parameters = set(re.findall(r'\b(?:parameter|derived)\s+\w+(?:<[^;]+?>)?\s+(\w+)', configuration))
                self.assertFalse(set(re.findall(r'\bconfiguration\.(\w+)', clean)) - parameters)
                for section in sections(source):
                    if section['name'] not in {'geometry', 'engineering'}:
                        continue
                    references = re.findall(r'\b(?:module|method)\s+([\w.]+)\s*(?:\w+\s*)?[;{]',
                                            _without_comments(section['body']))
                    for reference in references:
                        self.assertIn(reference, self.by_name)
                        if path.relative_to(STANDARD).parts[0] == 'Geometry':
                            self.assertTrue(reference.startswith('Geometry.'))

    def test_every_reusable_geometry_method_has_a_consistent_signature(self):
        for method in self.catalog['methods']:
            if not method['source_path'].startswith('Standard Library/') or not method['selectable']:
                continue
            with self.subTest(method=method['mt_name']):
                signature = method['method_signature']
                self.assertIsNotNone(signature)
                output = signature['output']
                if output.get('internal'):
                    self.assertEqual([p['name'] for p in method['outputs']], [p['name'] for p in signature['outputs']])
                    declared = method['runtime_output']
                else:
                    declared = next(row for row in method['outputs'] if row['name'] == output['name'])
                accepted = set(OUTPUT_TYPE_COMPATIBILITY.get(output['type'], [output['type']]))
                self.assertTrue(accepted & set(declared['kg1_types']))
                for port in signature['geometry_inputs']:
                    self.assertIn(port['type'], MT_INPUT_TYPES)
                    self.assertGreaterEqual(port['minimum'], 0)
                    if port['maximum'] is not None:
                        self.assertGreaterEqual(port['maximum'], port['minimum'])
                parameters = {row['name']: row for row in method['parameters']}
                for port in signature['value_inputs']:
                    if port.get('source'):
                        parameter = parameters[port['source'].removeprefix('configuration.')]
                        self.assertEqual(parameter['type'], port['type'])

    def test_required_exported_interface_fields_are_bound(self):
        for path in (STANDARD / 'Geometry').rglob('*.mt'):
            source = _without_comments(path.read_text())
            geometry = _block(source, 'geometry') or ''
            modules = dict((alias, name) for name, alias in re.findall(r'\bmodule\s+([\w.]+)\s+(\w+)\s*;', geometry))
            bindings = _block(geometry, 'bindings') or ''
            for alias in re.findall(r'\bexpose\s+interface\s+(\w+)\.contract\s+as\s+\w+', geometry):
                with self.subTest(path=path.relative_to(ROOT), interface=alias):
                    interface = _without_comments(self.by_name[modules[alias]].read_text())
                    contract = _block(interface, 'contract') or ''
                    for field, optional in re.findall(r'\bfield\s+\w+\s+(\w+)(\s+optional)?', contract):
                        if not optional:
                            self.assertRegex(bindings, r'\b' + re.escape(alias) + r'\.contract\.' + re.escape(field) + r'\s*=')

    def test_all_standard_workspaces_compile_and_evaluate_without_invalid_recipes(self):
        for path in self.paths:
            relative = path.relative_to(ROOT).as_posix()
            with self.subTest(path=relative):
                workspace = library_workspace(ROOT, relative)
                self.assertFalse(workspace.get('compilation_error'))
                self.assertFalse(validate_recipe(workspace['recipe'], workspace['catalog']))
                # Templates may legitimately have unresolved inputs, and CAD
                # operations may return unsupported-operation warnings.
                result = evaluate_library_workspace(ROOT, {'source_path': relative})
                self.assertIn('wireframe', result)

    def test_implementation_requests_forward_parameters_and_resolve_class_names(self):
        for path in self.paths:
            source = path.read_text()
            record = self.records[path.relative_to(ROOT).as_posix()]
            for section in sections(source):
                if section['name'] != 'implementation':
                    continue
                with self.subTest(path=path.relative_to(ROOT)):
                    body = section['body']
                    used = set(re.findall(r'configuration\.(\w+)', body))
                    self.assertTrue({row['name'] for row in record['parameters']} <= used)
                    for reference in re.findall(r'\b\w*Class\s*=\s*"([\w.]+)"', body):
                        self.assertIn(reference, self.by_name)

    def test_geometry_examples_connect_their_declared_output(self):
        for path in (EXAMPLES / 'Geometry').rglob('*.mt'):
            source = _without_comments(path.read_text())
            geometry = _block(source, 'geometry') or ''
            with self.subTest(path=path.relative_to(ROOT)):
                output = re.search(r'\boutput\s+\w+\s+(\w+)\s*\{', geometry)[1]
                objects = set(re.findall(r'\bobject\s+\w+\s+(\w+)\s*\{', geometry))
                if output in objects:
                    self.assertRegex(geometry, r'geometry\.' + re.escape(output) + r'\s*=\s*module\s+')
                else:
                    bindings = _block(geometry, 'bindings') or ''
                    target = re.search(r'\b' + re.escape(output) + r'\s*=\s*(\w+)\.(\w+)\s*;', bindings)
                    self.assertIsNotNone(target)
                    modules = dict((alias, name) for name, alias in re.findall(r'\bmodule\s+([\w.]+)\s+(\w+)\s*;', geometry))
                    record = self.records[self.by_name[modules[target[1]]].relative_to(ROOT).as_posix()]
                    self.assertIn(target[2], {row['name'] for method in record['methods'] for row in method['outputs']})

    def test_bookshelf_spacing_respects_the_reused_leg_height_domain(self):
        def bounds(class_name, declaration, name):
            source = self.by_name[class_name].read_text()
            match = re.search(r'\b' + declaration + r'\s+Length\s+' + name + r'\s+domain\s*\[([\d.]+) m, ([\d.]+) m\]', source)
            return tuple(map(float, match.groups()))
        spacing = bounds('Examples.Engineering.Furniture.Bookshelf', 'parameter', 'shelfSpacing')
        derived = bounds('Examples.Engineering.Furniture.Bookshelf', 'derived', 'legHeight')
        leg = bounds('Engineering.Furniture.Leg', 'parameter', 'height')
        for actual, expected in zip(derived, (3 * spacing[0], 3 * spacing[1])):
            self.assertAlmostEqual(actual, expected)
        self.assertGreaterEqual(derived[0], leg[0])
        self.assertLessEqual(derived[1], leg[1])


if __name__ == '__main__':
    unittest.main()
