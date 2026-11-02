"""Current canonical Standard Library and the five active benchmark projects."""
import json,unittest,zipfile
import shutil,tempfile
from pathlib import Path
from kg2_methods import compile_catalog
from library_structure_inventory import inventory
from mt_structure_contract import validate_structure
from mt_source_document import mask
from studio_library import library_projects
from mt_knowledge import KnowledgeIndex

ROOT=Path(__file__).resolve().parents[1];LIBRARY=ROOT/'model_library'


class StandardSanityArchiveTests(unittest.TestCase):
    def test_new_file_starter_is_canonical_and_executes_the_actual_standard_line(self):
        import re
        from kg2_methods import parse_mt
        from mt_compute import ComputeRuntime,plain
        source=re.search(r'const INITIAL_SOURCE = `([\s\S]*?)`;', (ROOT/'ui/src/App.jsx').read_text(encoding='utf8'))[1]
        catalog=compile_catalog(LIBRARY);validate_structure(source,catalog=catalog)
        definition=parse_mt(LIBRARY/'User Library/Starter/NewModel.mt',LIBRARY,source=source)['methods'][0]
        line=plain(ComputeRuntime(catalog).call(definition,{},'starter'))['line']
        self.assertEqual(line['startPoint']['coordinates'],[0,0,0]);self.assertEqual(line['endPoint']['coordinates'],[1,0,0])

    def test_every_standard_file_uses_latest_structure_and_only_standard_dependencies(self):
        report=inventory(LIBRARY);catalog=compile_catalog(LIBRARY)
        self.assertFalse(catalog['problems'])
        for row in report['files']:
            if row['library']!='standard':continue
            source=(LIBRARY/row['path']).read_text(encoding='utf8')
            with self.subTest(path=row['path']):
                validate_structure(source,catalog=catalog)
                self.assertNotRegex(mask(source),r'\b(?:components|expressions|primitive|geometry|collections)\s*\{')
                self.assertFalse(row['unresolved_dependencies'])
                self.assertTrue(all(p.startswith('Standard Library/') for p in row['dependencies']))

    def test_five_benchmarks_and_explicit_demonstrations_archive_sources_remain_present(self):
        self.assertEqual(library_projects(LIBRARY),['B2SimpleTruss','B3SlopedRoof','B4DiagonalPanels','B5WovenCurves','GrasshopperBenchmarks','SaddleRoof'])
        manifest=json.loads((ROOT/'tests/benchmarks/manifest.json').read_text(encoding='utf8'))
        self.assertEqual([r['id'] for r in manifest['benchmarks']],['B1','B2','B3','B4','B5'])
        mapping=json.loads((ROOT/'output/user-project-archive.json').read_text(encoding='utf8'))
        for old,new in mapping['paths'].items():
            self.assertFalse((LIBRARY/old).exists());self.assertTrue((LIBRARY/new).is_file())
        for row in manifest['benchmarks']:self.assertTrue((LIBRARY/row['source_path']).is_file())

    def test_archive_preserves_every_file_except_explicit_relocated_mt_class_references(self):
        from migrate_standard_library import code_replace
        import re
        mapping=json.loads((ROOT/'output/user-project-archive.json').read_text(encoding='utf8'))
        classes=mapping['classes'];pattern=re.compile(r'(?<![\w.])('+'|'.join(re.escape(s) for s in sorted(classes,key=len,reverse=True))+r')(?![\w.])')
        with zipfile.ZipFile(ROOT/'output/user-projects-pre-archive.zip') as archive:
            for old,new in mapping['paths'].items():
                original=archive.read(old);current=(LIBRARY/new).read_bytes()
                if old.endswith('.mt'):
                    expected=code_replace(original.decode('utf8'),pattern,lambda m:classes[m[1]])
                    self.assertEqual(current.decode('utf8'),expected)
                else:self.assertEqual(current,original)

    def test_default_knowledge_scope_contains_only_current_benchmarks_archives_stay_viewable(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-tmp') as folder:
            root=Path(folder)/'library';shutil.copytree(LIBRARY,root)
            index=KnowledgeIndex(root)
            self.assertEqual({r['project_id'] for r in index.projects() if r['enabled']},set(library_projects(root)))
            summary=index.sync()
            self.assertEqual(set(summary['classes']),{'standard',*library_projects(root)})
            self.assertEqual(summary['classes']['standard'],len(list((root/'Standard Library').rglob('*.mt'))))
            self.assertEqual(next(p for p in index.projects() if p['project_id']=='SaddleRoof')['origin'],'demonstration')
            view=index.visualization_graph('User Library/old/DescriptorReview/ThreeSectionWing.mt')
            self.assertTrue(view['visualization_only']);self.assertTrue(view['nodes'])
            self.assertNotIn('old',{r['project_id'] for r in index.projects()})
