from pathlib import Path
import unittest

from kg2_methods import compile_catalog,parse_mt
from mt_compute import ComputeRuntime,plain
from mt_reference_style import local_algorithm_source,semantic_definition,audit
from mt_descriptor import parse_descriptor
from mt_diagram_annotations import diagram_positions
from mt_structure_contract import validate_structure

ROOT=Path(__file__).resolve().parents[1];LIBRARY=ROOT/'model_library'


class LocalAlgorithmReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.catalog=compile_catalog(LIBRARY)

    def run_source(self,source):
        method=parse_mt(LIBRARY/'User Library/ScopeProof.mt',LIBRARY,source=source)['methods'][0]
        runtime=ComputeRuntime(self.catalog)
        result=plain(runtime.call(method,{},'proof'))
        return result,[(row['class'],row['operation']) for row in runtime.trace]

    def test_nested_loops_branches_forward_wiring_and_list_collection_are_equivalent(self):
        source='''MT ScopeProof {
          methodSignature { output List<Integer> values source algorithm.results; }
          algorithm {
            module Collections.Math.MultiplyInteger doubled;
            doubled.left = algorithm.base; doubled.right = 2;
            let Integer base = 3;
            let List<Integer> results = [];
            for each index in range(2) {
              let Integer offset = algorithm.base + index;
              for each inner in range(2) {
                module Collections.Math.MultiplyInteger scale;
                scale.left = offset + inner; scale.right = algorithm.doubled.product;
                if scale.product > algorithm.base { append scale.product to results; }
              }
            }
          }
        }'''
        changed,edits=local_algorithm_source(source)
        self.assertEqual(len(edits),4)
        self.assertIn('output List<Integer> values source algorithm.results;',changed)
        self.assertEqual(semantic_definition(parse_descriptor(source)),semantic_definition(parse_descriptor(changed)))
        self.assertEqual(self.run_source(source),self.run_source(changed))
        self.assertEqual(self.run_source(changed)[0],{'values':[18,24,24,30]})
        self.assertEqual(local_algorithm_source(changed),(changed,[]))

    def test_root_qualification_is_preserved_when_shadowed_in_loop_and_comprehension(self):
        source='''MT ScopeProof {
          methodSignature { output List<Integer> values source algorithm.results; }
          algorithm {
            let Integer base = 10;
            let List<Integer> results = [];
            for each index in range(2) {
              let Integer base = index;
              append algorithm.base + base to results;
            }
            let List<Integer> extra = [algorithm.base + base for base in range(2)];
            for each item in extra { append item to results; }
          }
        }'''
        changed,edits=local_algorithm_source(source)
        self.assertEqual(edits,[])
        self.assertIn('append algorithm.base + base',changed)
        self.assertEqual(self.run_source(changed)[0],{'values':[10,11,10,11]})

    def test_comments_strings_annotations_configuration_and_signature_are_untouched(self):
        source='''MT ScopeProof {
          naturalLanguage { summary "algorithm.result stays in this string"; }
          methodSignature { input Integer number source configuration.number; output Integer value source algorithm.result; }
          configuration { parameter Integer number default 2; }
          algorithm {
            // Keep algorithm.result in this explanation.
            let Integer base = inputs.number;
            let Integer protected = algorithm /* explanation */ .base;
            let Integer result = algorithm.base + protected;
          }
          annotations { diagram { place "body:algorithm.result" x 12 y 34; } }
        }'''
        changed,edits=local_algorithm_source(source)
        self.assertEqual(len(edits),1)
        self.assertIn('algorithm /* explanation */ .base',changed)
        self.assertIn('// Keep algorithm.result in this explanation.',changed)
        self.assertIn('"algorithm.result stays in this string"',changed)
        self.assertEqual(diagram_positions(source),diagram_positions(changed))
        before,after=map(parse_descriptor,[source,changed])
        self.assertEqual(before['method_signature'],after['method_signature'])
        self.assertEqual(before['parameters'],after['parameters'])
        self.assertEqual(self.run_source(source),self.run_source(changed))
        crlf=source.replace('\n','\r\n');modern,_=local_algorithm_source(crlf)
        self.assertEqual(modern.count('\r\n'),crlf.count('\r\n'))

    def test_project_and_entire_standard_library_have_no_redundant_local_qualifiers(self):
        records=audit(LIBRARY)
        self.assertGreater(len(records),180)
        for record in records:
            with self.subTest(path=record['path']):
                self.assertEqual(record['edits'],[])
                validate_structure(record['source'],catalog=self.catalog)
        self.assertFalse(self.catalog['problems'])


if __name__=='__main__':unittest.main()
