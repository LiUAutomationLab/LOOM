"""One authoring body, executable dependency/sequence rules and source lifecycle."""
import copy
from pathlib import Path
import shutil
import tempfile
import unittest
import zipfile

from kg2_methods import compile_catalog, parse_mt
from mt_composites import method_class
from mt_compute import ComputeRuntime, plain, wrap
from mt_dataflow import ordered_body
from mt_descriptor import parse_descriptor
from mt_source_document import sections, read_source
from unify_mt_algorithms import unified_source, migrate

ROOT=Path(__file__).resolve().parents[1];LIBRARY=ROOT/'model_library'


class UnifiedAlgorithmTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        standard = {p.relative_to(LIBRARY).as_posix() for p in (LIBRARY / 'Standard Library').rglob('*.mt')}
        with zipfile.ZipFile(ROOT/'tests/fixtures/standard_library_pre_unified.zip') as archive:
            cls.before={path:archive.read(path).decode('utf8') for path in archive.namelist()}
        cls.legacy=compile_catalog(LIBRARY,source_overrides=cls.before,allowed_paths=standard)
        cls.new={path:unified_source(source) for path,source in cls.before.items()}
        cls.catalog=compile_catalog(LIBRARY,source_overrides=cls.new,allowed_paths=standard)

    def definition(self,source):
        return parse_mt(LIBRARY/'User Library/AlgorithmProof.mt',LIBRARY,source=source)['methods'][0]

    def run_source(self,source,values=None):
        definition=self.definition(source);runtime=ComputeRuntime(self.catalog)
        specs={p['name']:p['type'] for p in definition['method_signature']['value_inputs']}
        result=runtime.call(definition,{k:wrap(v,specs[k]) for k,v in (values or {}).items()},'proof')
        return plain(result),runtime

    def test_forward_component_connections_and_literal_bindings_need_no_expressions_wrapper(self):
        source='''MT Forward {
          methodSignature { output Integer result source components.first.product; }
          components {
            module Collections.Math.MultiplyInteger first;
            module Collections.Math.MultiplyInteger second;
          }
          algorithm {
            first.left=components.second.product; first.right=2;
            second.left=3; second.right=4;
          }
        }'''
        self.assertEqual([r['id'] for r in ordered_body(self.definition(source))],['second','first'])
        self.assertEqual(self.run_source(source)[0],{'result':24})
        for bad in [source.replace('second.left=3','second.left=first.product'),
                    source.replace('first.right=2','first.right=2; first.right=3'),
                    source.replace('first.right=2','first.product=2'),
                    source.replace('first.right=2','missing.right=2')]:
            with self.subTest(source=bad),self.assertRaises(ValueError):self.run_source(bad)

    def test_component_output_after_loop_sees_completed_list_but_procedural_read_sees_initial_version(self):
        source='''MT Accumulate {
          methodSignature {
            output List<Integer> values source components.output.value;
            output Integer before source algorithm.before;
          }
          components { module Collections.Outputs.IntegerListOutput output; }
          algorithm {
            output.value=algorithm.values;
            let List<Integer> values=[];
            let Integer before=count(values);
            for each i in range(3) { append i to values; }
          }
        }'''
        self.assertEqual([r['kind'] for r in ordered_body(self.definition(source))],['let','let','forEach','module'])
        self.assertEqual(self.run_source(source)[0],{'values':[0,1,2],'before':0})
        # Repeated writers and the selected branch preserve their procedural order.
        changed=source.replace('for each i in range(3) { append i to values; }',
            'for each i in range(2) { append i to values; } if true { append 8 to values; } else { append 9 to values; } for each j in range(2) { append j + 10 to values; }')
        self.assertEqual(self.run_source(changed)[0]['values'],[0,1,8,10,11])
        with self.assertRaisesRegex(ValueError,'procedural|Cyclic'):
            self.run_source(source.replace('let Integer before=count(values);','let Integer before=count(components.output.value);'))

    def test_direct_local_component_bindings_create_actual_per_iteration_instances(self):
        source='''MT Repeat {
          methodSignature { input List<Integer> items source configuration.items; output List<Integer> results source algorithm.results; }
          configuration { parameter List<Integer> items required; }
          algorithm {
            let List<Integer> results=[];
            for each item in inputs.items {
              components { module Collections.Math.MultiplyInteger twice; }
              twice.left=item; twice.right=2;
              append twice.product to results;
            }
          }
        }'''
        result,runtime=self.run_source(source,{'items':[2,1,4]})
        self.assertEqual(result,{'results':[4,2,8]})
        self.assertEqual([c['instance_path'] for c in runtime.trace if c['class']=='MultiplyInteger'],
            ['proof.each_item[0].twice','proof.each_item[1].twice','proof.each_item[2].twice'])
        self.assertEqual(self.run_source(source,{'items':[]})[0],{'results':[]})
        with self.assertRaises(ValueError):self.run_source(source.replace('twice.right=2','twice.right=90 deg'),{'items':[]})
        with self.assertRaises(ValueError):self.run_source(source.replace('append twice.product to results','append twice.product to inputs.items'),{'items':[]})

    def test_procedural_values_cannot_be_read_before_declaration_or_bound_outside_lexical_scope(self):
        source='''MT WrongOrder {
          methodSignature { output Integer result source algorithm.result; }
          algorithm { let Integer result=later+1; let Integer later=2; }
        }'''
        with self.assertRaisesRegex(ValueError,'procedural|Cyclic'):self.run_source(source)
        source='''MT Scope {
          methodSignature { output Integer result source algorithm.result; }
          components { module Collections.Math.MultiplyInteger outer; }
          algorithm {
            outer.left=1; outer.right=2;
            if true { outer.right=3; }
            let Integer result=components.outer.product;
          }
        }'''
        with self.assertRaisesRegex(ValueError,'same lexical scope'):self.run_source(source)

    def test_backend_invocation_uses_same_algorithm_body_and_preserves_native_geometry(self):
        relative='Standard Library/Geometry/06Solids/Sphere.mt'
        source=self.new[relative]
        self.assertIn('algorithm {',source);self.assertNotIn('primitive {',source)
        results=[]
        for catalog in [self.legacy,self.catalog]:
            definition=method_class(catalog,'Geometry.Solids.Sphere')
            result=plain(ComputeRuntime(catalog).call(definition,{'center':wrap({'coordinates':[1,2,3]},'Point'),'radius':wrap(.4,'Length')},'sphere'))['solid']
            results.append({k:result[k] for k in ['center','radius','volume','bounds','closed']})
        self.assertEqual(results[0],results[1])
        with self.assertRaisesRegex(ValueError,'modelling expressions'):
            self.definition(source.replace('radius = inputs.radius','radius = inputs.radius * 2'))
        definition=self.definition(source.replace('operation sphere;','operation missingKernel;'))
        self.assertEqual(definition['runtime_support']['status'],'definition_only')
        with self.assertRaisesRegex(ValueError,'unsupported'):
            ComputeRuntime(self.catalog).call(definition,{'center':wrap({'coordinates':[0,0,0]},'Point')},'missing')

    def test_all_standard_executable_definitions_have_one_body_and_preserve_interfaces(self):
        self.assertFalse(self.catalog['problems'])
        old={r['source_path']:r for r in self.legacy['templates']};new={r['source_path']:r for r in self.catalog['templates']}
        executable=0
        for path,source in self.new.items():
            with self.subTest(path=path):
                blocks=[r['name'] for r in sections(source)]
                if old[path]['methods']:
                    executable+=1;self.assertEqual(blocks.count('algorithm'),1)
                    self.assertFalse({'expressions','primitive'}&set(blocks))
                    self.assertFalse(__import__('re').search(r'\bexpressions\s*\{',source))
                    for key in ['geometry_inputs','value_inputs','outputs']:
                        contract=lambda r:[{k:v for k,v in p.items() if k not in {'source','source_namespace'}} for p in r['method_signature'][key]]
                        self.assertEqual(contract(old[path]),contract(new[path]))
                else:self.assertEqual(source,self.before[path])
                self.assertEqual([m['runtime_support'] for m in old[path]['methods']],[m['runtime_support'] for m in new[path]['methods']])
        self.assertEqual(executable,103)

    def test_migration_is_idempotent_preserves_diagram_coordinates_and_matches_saved_library(self):
        from mt_diagram_annotations import diagram_positions
        for path,source in self.new.items():
            with self.subTest(path=path):
                self.assertEqual(unified_source(source),source)
                current=read_source(LIBRARY/path)
                if path=='Standard Library/Geometry/04Curves/SplineCurve.mt':
                    # This migrated primitive was subsequently upgraded to the
                    # typed native endpoint-spline contract (covered separately).
                    self.assertEqual(unified_source(current),current)
                    self.assertIn('input List<Point> points',current)
                elif path in {'Standard Library/Collections/Map.mt','Standard Library/Collections/Maps/MapStationsToProfiles.mt','Standard Library/Collections/LegacyMap.mt'}:
                    # These historical names now deliberately remain hidden
                    # compatibility entries, with unchanged public contracts.
                    self.assertIn('deprecated true;',current)
                    self.assertEqual(unified_source(current),current)
                    if path.endswith('/Map.mt'):self.assertIn('module Collections.Loop<T, R>',current)
                elif (updated := parse_mt(LIBRARY / path, LIBRARY)).get('class_features') or path.endswith('/BooleanDifference.mt'):
                    # Later class features and the native Boolean operation
                    # preserve the public port names and types.
                    old = parse_mt(LIBRARY / path, LIBRARY, source=source)
                    def public(record):
                        signature = record['method_signature']
                        inputs = [(port['name'], port['type']) for key in ('geometry_inputs', 'value_inputs')
                                  for port in signature[key]]
                        outputs = [(port['name'], port['type']) for port in signature['outputs']]
                        return inputs, outputs
                    self.assertEqual(public(updated), public(old))
                else:
                    expected=source.replace('Collections.Maps.MapStationsToProfiles','Collections.Loops.LoopStationsToProfiles').replace('Collections.Map<','Collections.Loop<')
                    self.assertEqual(current,expected)
        source='''MT Pin {
          methodSignature { output Integer value source expressions.value; }
          expressions { let Integer value=3; }
          annotation { diagram { place "body:expressions.value" x 12 y -3; } }
        }'''
        migrated=unified_source(source)
        self.assertEqual(diagram_positions(migrated),{'body:algorithm.value':{'x':12.0,'y':-3.0}})
        self.assertEqual(self.run_source(migrated)[0],{'value':3})

    def test_direct_binding_source_edits_save_reload_layout_index_and_loop_graph(self):
        from studio_source_editing import authored_workspace,save_source
        from studio_body_editing import edit_module
        from mt_knowledge import KnowledgeIndex
        from mt_index_extract import extract
        relative='Standard Library/Geometry/02Points/MovePoints.mt'
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-tmp') as folder:
            library=Path(folder)/'model_library';library.mkdir();index=KnowledgeIndex(library);index.initialize()
            shutil.copytree(LIBRARY / 'Standard Library', library / 'Standard Library')
            shutil.copytree(LIBRARY / 'User Library/B2SimpleTruss', library / 'User Library/B2SimpleTruss')
            for path,source in self.new.items():(library/path).write_text(source,encoding='utf8')
            source=self.new[relative].replace('parameter List<Point> points required;',
                'parameter List<Point> points default [{coordinates:[0 m,0 m,0 m]}];')
            workspace=authored_workspace(library,relative,source)
            loop=next(n for n in workspace['body_graph']['nodes'] if n['kind']=='Loop')
            node=next(n for n in loop['regions']['body']['nodes'] if n['kind']=='Module')
            edited=edit_module(library,{'source_path':relative,'source':source,'scope':'algorithm','node_id':node['id'],
                'bindings':{'referencePoint':'point','dx':'2 m','dy':'inputs.dy','dz':'inputs.dz'}})
            self.assertNotIn('expressions {',edited['source'])
            self.assertEqual(edited['wireframe']['port_results']['make_output']['points'][0]['coordinates'],[2,0,0])
            saved=save_source(library,relative,edited['source'],workspace['content_hash'],node_positions={node['id']:{'x':120,'y':30}})
            reopened=authored_workspace(library,relative)
            self.assertEqual(saved['source'],reopened['source']);self.assertEqual(saved['wireframe'],reopened['wireframe'])
            self.assertEqual(saved['body_graph'],reopened['body_graph'])
            index.register_project('B2SimpleTruss');graph=index.graph('B2SimpleTruss',relative)
            self.assertEqual(graph['revision']['index_status'],'Complete',graph['revision']['diagnostic_text'])
            names={n['element_id']:n['symbol_path'] for n in graph['nodes']}
            binding=next(b for b in graph['bindings'] if names[b['target_element_id']]=='algorithm.each_point.movedPoint' and b['target_slot']=='referencePoint')
            self.assertEqual(names[binding['source_element_id']],'algorithm.each_point.point')
            # Top-level component bindings inside algorithm still resolve to components.
            path='Standard Library/Geometry/05Profiles/CircularSection.mt'
            elements,bindings,diagnostics=extract(self.new[path],parse_mt(library/path,library,source=self.new[path]))
            self.assertFalse(diagnostics)
            self.assertTrue(any(b['target_path']=='algorithm.circle' and b['target_slot']=='centerPoint' for b in bindings))

    def test_node_insertion_uses_direct_bindings_and_defaulted_ports_can_be_added(self):
        from studio_source_editing import authored_workspace
        from studio_body_editing import edit_expression, edit_module
        relative='Standard Library/Geometry/05Profiles/CircularSection.mt'
        source=self.new[relative]
        inserted=edit_expression(LIBRARY,{'source_path':relative,'source':source,'field':'insert','scope':'algorithm',
            'expression':'module Collections.Logic.Not negated; negated.value=false;'})
        self.assertNotIn('expressions {',inserted['source'])
        self.assertTrue(any(n.get('instance_symbol')=='negated' for n in inserted['body_graph']['nodes']))
        with self.assertRaisesRegex(ValueError,'only include its input bindings'):
            edit_expression(LIBRARY,{'source_path':relative,'source':source,'field':'insert','scope':'algorithm',
                'expression':'module Collections.Logic.Not negated; let Boolean another=true;'})
        # A defaulted native input need not be bound until a node edit adds it.
        source=source.replace('center.y = 0 m;','')
        unbound=authored_workspace(LIBRARY,relative,source)
        self.assertNotIn('y',next(n for n in unbound['body_graph']['nodes'] if n.get('instance_symbol')=='center')['bindings'])
        edited=edit_module(LIBRARY,{'source_path':relative,'source':source,'scope':'algorithm','symbol':'center',
            'bindings':{'x':'inputs.position','y':'0 m','z':'0 m'}})
        self.assertIn('center.y = 0 m;',edited['source'])
        self.assertNotIn('expressions {',edited['source'])


if __name__=='__main__':unittest.main()
