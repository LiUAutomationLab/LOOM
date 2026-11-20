"""Class identity is independent of labels, catalogue scope and other classes."""
import copy
from pathlib import Path
import shutil
import tempfile
import unittest

from kg2_methods import compile_catalog
from mt_catalog_identity import method_index
from mt_composites import method_class
from mt_compute import ComputeRuntime, plain
from mt_identity import new_id, with_class_details, write_project_details
from mt_knowledge import KnowledgeIndex
from recipe_contract import validate_recipe
from studio_library import library_source
from studio_library_workspace import library_workspace, evaluate_workspace


class MethodIdentityTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name) / 'library'
        self.root.mkdir()

    def tearDown(self):
        self.temporary.cleanup()

    def add(self, project, increment=1, *, class_id=None, project_id=None, name='Part'):
        folder = self.root / 'User Library' / project
        folder.mkdir(parents=True, exist_ok=True)
        if project_id:
            write_project_details(folder, project_id, 'Shared display name')
        source = '''MT %s {
          descriptor { usage Template; }
          methodSignature {
            input Integer value source configuration.value;
            output Integer result source algorithm.result;
          }
          configuration { parameter Integer value default 2; }
          algorithm { let Integer result = inputs.value + %d; }
        }''' % (name, increment)
        if class_id:
            source = with_class_details(source, class_id, 'Shared display name')
        path = folder / (name + '.mt')
        path.write_text(source, encoding='utf8')
        return path.relative_to(self.root).as_posix()

    def test_id_survives_scope_and_same_named_class_addition(self):
        first = self.add('One')
        initial = method_class(compile_catalog(self.root), 'One.Part')
        second = self.add('Two', 100)
        full = compile_catalog(self.root)
        scoped = compile_catalog(self.root, allowed_paths={first})
        self.assertEqual(initial['id'], method_class(full, 'One.Part')['id'])
        self.assertEqual(initial['id'], method_class(scoped, 'One.Part')['id'])
        self.assertNotEqual(initial['id'], method_class(full, 'Two.Part')['id'])
        (self.root / second).unlink()
        self.assertEqual(initial['id'], method_class(compile_catalog(self.root), 'One.Part')['id'])

    def test_compiler_library_and_sql_agree_after_display_rename_and_rebuild(self):
        relative = self.add('One', class_id=new_id(), project_id=new_id())
        before = method_class(compile_catalog(self.root), 'One.Part')
        entry = library_source(self.root, relative)['entry']
        self.assertEqual((before['project_id'], before['class_id']), (entry['project_id'], entry['class_id']))
        index = KnowledgeIndex(self.root, self.root.parent / 'index')
        graph = index.graph(entry['project_id'], relative)
        self.assertEqual(graph['class']['class_id'], before['class_id'])
        path = self.root / relative
        path.write_text(with_class_details(path.read_text(), before['class_id'], 'Renamed label'), encoding='utf8')
        write_project_details(path.parent, entry['project_id'], 'Renamed project label')
        after = method_class(compile_catalog(self.root), 'One.Part')
        self.assertEqual(after['id'], before['id'])
        rebuilt = KnowledgeIndex(self.root, self.root.parent / 'rebuilt').graph(entry['project_id'], relative)
        self.assertEqual(rebuilt['class']['class_id'], before['class_id'])
        self.assertEqual(rebuilt['class']['display_name'], 'Renamed label')

    def test_draft_preserves_saved_identity_and_rejects_id_replacement(self):
        relative = self.add('One', class_id=new_id(), project_id=new_id())
        path = self.root / relative
        saved = path.read_text()
        before = method_class(compile_catalog(self.root), 'One.Part')
        import re
        draft = re.sub(r'classId "[0-9a-f]+";', '', saved).replace('+ 1', '+ 9')
        catalog = compile_catalog(self.root, source_overrides={relative: draft})
        after = method_class(catalog, 'One.Part')
        self.assertEqual(after['id'], before['id'])
        self.assertEqual(after['class_id'], before['class_id'])
        result = plain(ComputeRuntime(catalog).call(after, {}, 'draft'))
        self.assertEqual(result, {'result': 11})
        changed = saved.replace(before['class_id'], new_id())
        rejected = compile_catalog(self.root, source_overrides={relative: changed})
        self.assertTrue(any('class ID is stable' in problem for problem in rejected['problems']))
        self.assertEqual(path.read_text(), saved)

    def test_project_metadata_invalidates_cached_compiler_identity(self):
        relative = self.add('One')
        initial_catalog = compile_catalog(self.root)
        before = method_class(initial_catalog, 'One.Part')
        project_id = new_id()
        write_project_details((self.root / relative).parent, project_id, 'One')
        updated_catalog = compile_catalog(self.root)
        after = method_class(updated_catalog, 'One.Part')
        self.assertEqual(after['project_id'], project_id)
        self.assertNotEqual(after['id'], before['id'])
        self.assertNotEqual(initial_catalog['content_hash'], updated_catalog['content_hash'])

    def test_duplicate_durable_id_is_rejected_and_new_copy_id_executes(self):
        relative = self.add('One', class_id=new_id(), project_id=new_id())
        path = self.root / relative
        duplicate = path.parent / 'Other.mt'
        duplicate.write_text(path.read_text().replace('MT Part', 'MT Other'), encoding='utf8')
        rejected = compile_catalog(self.root)
        self.assertTrue(any('Duplicate MT class identity' in p for p in rejected['problems']))
        self.assertFalse(rejected['methods'])
        with self.assertRaisesRegex(ValueError, 'Duplicate MT class identity'):
            library_workspace(self.root, relative, compiled_catalog=rejected)
        # A deliberate copy gets a new ID, even if its display name stays equal.
        duplicate.write_text(with_class_details(duplicate.read_text(), new_id()), encoding='utf8')
        accepted = compile_catalog(self.root)
        self.assertFalse(accepted['problems'])
        one, other = (method_class(accepted, name) for name in ['One.Part', 'One.Other'])
        self.assertNotEqual(one['id'], other['id'])
        self.assertEqual(plain(ComputeRuntime(accepted).call(other, {}, 'copy')), {'result': 3})

    def test_copied_project_manifest_is_rejected_before_evaluation(self):
        project_id = new_id()
        first = self.add('One', project_id=project_id)
        self.add('Two', 100, project_id=project_id)
        catalog = compile_catalog(self.root)
        self.assertTrue(any('Duplicate MT project identity' in p for p in catalog['problems']))
        with self.assertRaisesRegex(ValueError, 'Duplicate MT project identity'):
            library_workspace(self.root, first, compiled_catalog=catalog)

    def test_old_ids_upgrade_only_when_unambiguous(self):
        relative = self.add('One')
        catalog = compile_catalog(self.root)
        method = method_class(catalog, 'One.Part')
        workspace = library_workspace(self.root, relative, compiled_catalog=catalog)
        recipe = copy.deepcopy(workspace['recipe'])
        recipe['methods'][0]['method_id'] = 'method_part_mtcompute'
        self.assertFalse(validate_recipe(recipe, catalog))
        self.assertEqual(recipe['methods'][0]['method_id'], method['id'])
        self.assertEqual(evaluate_workspace(workspace, {'recipe': recipe})['wireframe']['port_results']['make_output'], {'result': 3})
        self.add('Two', 100)
        catalog = compile_catalog(self.root)
        recipe['methods'][0]['method_id'] = 'method_part_mtcompute'
        problems = validate_recipe(recipe, catalog)
        self.assertTrue(any('ambiguous legacy method ID' in p for p in problems))
        lookup = method_index(catalog)
        self.assertEqual(len(list(lookup.values())), len(catalog['methods']))
        self.assertIsNone(lookup.get('method_part_mtcompute'))

    def test_distinct_namespaces_that_slug_identically_do_not_collide(self):
        import hashlib
        self.add('A_B')
        self.add('A', 100, name='B_Part')
        catalog = compile_catalog(self.root)
        first, second = (method_class(catalog, name) for name in ['A_B.Part', 'A.B_Part'])
        self.assertNotEqual(first['id'], second['id'])
        lookup = method_index(catalog)
        self.assertIn('method_a_b_part_mtcompute', lookup.ambiguous)
        for method in [first, second]:
            alias = 'method_a_b_part_mtcompute_' + hashlib.sha256(method['qualified_class'].encode()).hexdigest()[:16]
            self.assertEqual(lookup[alias]['id'], method['id'])

    def test_explicit_identity_survives_move_and_project_scope_separates_copies(self):
        class_id = new_id()
        first = self.add('One', class_id=class_id, project_id=new_id())
        before = method_class(compile_catalog(self.root), 'One.Part')
        destination = (self.root / first).parent / 'library' / 'Part.mt'
        destination.parent.mkdir()
        shutil.move(self.root / first, destination)
        moved = method_class(compile_catalog(self.root), 'One.library.Part')
        self.assertEqual(moved['id'], before['id'])
        second = self.add('Two', class_id=class_id, project_id=new_id())
        copied = method_class(compile_catalog(self.root), 'Two.Part')
        self.assertNotEqual(copied['id'], moved['id'])
        self.assertEqual(copied['class_id'], moved['class_id'])
        self.assertNotEqual(copied['project_id'], moved['project_id'])

    def test_reuse_cache_separates_namesakes_and_invalidates_changed_draft(self):
        from mt_call_cache import clear, reuse_calls
        clear()

        first = self.add('One', class_id=new_id(), project_id=new_id())
        self.add('Two', 100, class_id=new_id(), project_id=new_id())
        catalog = compile_catalog(self.root)
        with reuse_calls():
            for name, result in [('One.Part', 3), ('Two.Part', 102), ('One.Part', 3)]:
                runtime = ComputeRuntime(catalog)
                method = method_class(catalog, name)
                self.assertEqual(plain(runtime.call(method, {}, 'same_instance')), {'result': result})
                self.assertEqual(runtime.trace[0]['class_id'], method['class_id'])
                self.assertEqual(runtime.trace[0]['project_id'], method['project_id'])
            self.assertGreater(runtime.reuse.stats['reused_calls'], 0)
            source = (self.root / first).read_text().replace('+ 1', '+ 9')
            draft = compile_catalog(self.root, source_overrides={first: source})
            self.assertEqual(method_class(catalog, 'One.Part')['id'], method_class(draft, 'One.Part')['id'])
            runtime = ComputeRuntime(draft)
            self.assertEqual(plain(runtime.call(method_class(draft, 'One.Part'), {}, 'same_instance')), {'result': 11})
        clear()

    def test_legacy_instance_annotation_keeps_its_authored_node_id(self):
        from studio_source_editing import authored_workspace
        relative = self.add('One')
        path = self.root / relative
        source = path.read_text().rstrip()[:-1] + '''
          annotation { identities {
            object "mtOutputs" id "kept_output";
            method "mtOutputs" catalog "method_part_mtcompute" id "kept_method";
          } }
        }'''
        path.write_text(source, encoding='utf8')
        self.add('Two', 100)
        workspace = authored_workspace(self.root, relative)
        self.assertEqual(workspace['recipe']['methods'][0]['id'], 'kept_method')
        self.assertEqual(workspace['recipe']['methods'][0]['output_object_id'], 'kept_output')
        self.assertEqual(path.read_text(), source)


if __name__ == '__main__':
    unittest.main()
