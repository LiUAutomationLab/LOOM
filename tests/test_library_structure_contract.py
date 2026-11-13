"""Executable migration contract, proved in isolated copies of the library."""
from pathlib import Path
import hashlib
import shutil
import tempfile
import unittest

from kg2_methods import compile_catalog, parse_mt
from library_structure_inventory import inventory, dependency_batches
from mt_composites import method_class
from mt_compute import ComputeRuntime, plain, wrap
from mt_descriptor import parse_descriptor
from mt_iteration import validate_iterations
from mt_structure_contract import validate_structure
from mt_source_document import require_local_frame
from studio_body_editing import edit_module, edit_expression
from studio_source_editing import authored_workspace, save_source

ROOT=Path(__file__).resolve().parents[1];LIBRARY=ROOT/'model_library'
FIXTURES=ROOT/'tests/fixtures/mt_structure'
FILES={'MultiplyInteger':'Standard Library/Collections/Math/MultiplyInteger.mt',
       'Range':'Standard Library/Collections/Range.mt','Map':'Standard Library/Collections/Loop.mt',
       'MovePoints':'Standard Library/Geometry/02Points/MovePoints.mt',
       'PointXYZ':'Standard Library/Geometry/02Points/PointXYZ.mt',
       'Sphere':'Standard Library/Geometry/06Solids/Sphere.mt'}


def fixture(name):return (FIXTURES/(name+'.mt')).read_text(encoding='utf8')
def hashes():return {p.relative_to(LIBRARY).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in LIBRARY.rglob('*.mt')}


class LibraryInventoryTests(unittest.TestCase):
    def test_inventory_is_complete_read_only_and_distinguishes_support_from_execution(self):
        before=hashes();report=inventory(LIBRARY)
        self.assertEqual(hashes(),before)
        self.assertEqual({row['path'] for row in report['files']},set(before))
        standard=sum(path.startswith('Standard Library/') for path in before)
        self.assertEqual(report['counts'],{'all':len(before),'standard':standard,'user':len(before)-standard})
        self.assertEqual(sum(report['standard_roles'].values()),standard)
        self.assertEqual(sum(report['standard_forms'].values()),standard)
        self.assertFalse(report['catalogue_problems'])
        self.assertFalse(any(row['diagnostics'] or row['unresolved_dependencies'] for row in report['files']))
        rows={row['class']:row for row in report['files']}
        self.assertEqual(rows['Collections.Loop']['role'],'algorithm')
        self.assertIn('dynamic typed Method invocation',rows['Collections.Loop']['issues'])
        self.assertEqual(rows['Collections.Lists.Pack3']['role'],'expression')
        self.assertEqual(rows['B2SimpleTruss.library.Truss']['form'],'canonical')
        self.assertEqual(rows['Geometry.Solids.Sphere']['declared_support'],['backend_required'])
        self.assertEqual(rows['Geometry.Interfaces.CurveInterface']['role'],'interface')
        self.assertEqual(rows['Analysis.FEM.FEMAnalysis']['role'],'declaration')

    def test_dependency_order_keeps_cycles_and_every_definition(self):
        rows=[{'path':k,'dependencies':v} for k,v in {'A':['B'],'B':['C'],'C':[],'D':['E'],'E':['D'],'F':['F']}.items()]
        batches=dependency_batches(rows)
        order={name:i for i,group in enumerate(batches) for name in group['files']}
        self.assertEqual(set(order),{'A','B','C','D','E','F'})
        self.assertLess(order['C'],order['B']);self.assertLess(order['B'],order['A'])
        self.assertTrue(next(b for b in batches if 'D' in b['files'])['cycle'])
        self.assertEqual(order['D'],order['E'])
        self.assertTrue(next(b for b in batches if 'F' in b['files'])['cycle'])


class CanonicalContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before=hashes();cls.old=compile_catalog(LIBRARY)
        cls.overrides={relative:fixture(name) for name,relative in FILES.items()}
        cls.catalog=compile_catalog(LIBRARY,source_overrides=cls.overrides)

    @classmethod
    def tearDownClass(cls):
        if hashes()!=cls.before:raise AssertionError('A contract test modified a production MT')

    def call(self,name,values,catalog=None):
        catalog=catalog or self.catalog;definition=method_class(catalog,name)
        specs={p['name']:p['type'] for p in definition['method_signature']['value_inputs']}
        runtime=ComputeRuntime(catalog)
        return plain(runtime.call(definition,{key:wrap(value,specs[key]) for key,value in values.items()},'proof')),runtime

    def test_all_executable_roles_parse_and_preserve_public_port_contracts(self):
        self.assertFalse(self.catalog['problems'])
        expected={'MultiplyInteger':'expression','Range':'composition','Map':'algorithm','MovePoints':'algorithm','PointXYZ':'primitive','Sphere':'primitive'}
        for name,role in expected.items():
            with self.subTest(name=name):
                source=fixture(name);contract=validate_structure(source,catalog=self.catalog)
                self.assertEqual(contract['role'],role);self.assertEqual(require_local_frame(source),'')
                record=parse_mt(LIBRARY/FILES[name],LIBRARY,source=source)
                if role=='algorithm':self.assertEqual(record['methods'][0]['execution_sections'],['algorithm'])
                old=parse_mt(LIBRARY/FILES[name],LIBRARY)
                for direction in ['value_inputs','geometry_inputs','outputs']:
                    self.assertEqual([(p['name'],p['type']) for p in record['method_signature'][direction]],
                                     [(p['name'],p['type']) for p in old['method_signature'][direction]])
        source=(LIBRARY/'User Library/B2SimpleTruss/library/Truss.mt').read_text(encoding='utf8')
        self.assertEqual(validate_structure(source)['role'],'composition')

    def test_expression_and_composition_outputs_match_legacy(self):
        for values in [{'left':-3,'right':7},{'left':0,'right':4}]:
            self.assertEqual(self.call('Collections.Math.MultiplyInteger',values)[0],self.call('Collections.Math.MultiplyInteger',values,self.old)[0])
        for values in [{},{'count':0},{'start':5,'step':-2,'count':4}]:
            self.assertEqual(self.call('Collections.Range',values)[0],self.call('Collections.Range',values,self.old)[0])
        with self.assertRaises(ValueError):self.call('Collections.Range',{'count':-1})

    def test_typed_map_preserves_order_empty_inputs_and_selected_method(self):
        for items in [[],[4,1,7]]:
            values={'items':items,'method':'Geometry.Points.IndexToPoint'}
            current,_=self.call('Collections.Loop<Integer,Point>',values)
            old,_=self.call('Collections.Loop<Integer,Point>',values,self.old)
            self.assertEqual([p['coordinates'] for p in current['results']],[p['coordinates'] for p in old['results']])
            self.assertEqual([p['coordinates'][0] for p in current['results']],items)

    def test_repeated_components_preserve_geometry_and_iteration_identity(self):
        points=[{'coordinates':[0,1,2]},{'coordinates':[3,4,5]}]
        values={'points':points,'dx':2,'dz':-1}
        current,runtime=self.call('Geometry.Points.MovePoints',values)
        old,old_runtime=self.call('Geometry.Points.MovePoints',values,self.old)
        self.assertEqual([p['coordinates'] for p in current['points']],[p['coordinates'] for p in old['points']])
        self.assertEqual([t['instance_path'] for t in runtime.trace if t['operation']=='pointOffset'],
                         [t['instance_path'] for t in old_runtime.trace if t['operation']=='pointOffset'])
        self.assertEqual(points,[{'coordinates':[0,1,2]},{'coordinates':[3,4,5]}])
        self.assertEqual(self.call('Geometry.Points.MovePoints',{'points':[]})[0],{'points':[]})

    def test_primitives_use_existing_backends_and_preserve_measurements(self):
        for name,values in [('Geometry.Points.PointXYZ',{'x':1,'y':2,'z':3}),
                            ('Geometry.Solids.Sphere',{'center':{'coordinates':[1,2,3]},'radius':.4})]:
            current,_=self.call(name,values);old,_=self.call(name,values,self.old)
            if 'point' in current:self.assertEqual(current['point']['coordinates'],old['point']['coordinates'])
            else:
                for key in ['center','radius','volume','bounds','closed']:self.assertEqual(current['solid'][key],old['solid'][key])

    def test_invalid_modes_and_ignored_primitive_modelling_expressions_are_rejected(self):
        invalid=[fixture('MovePoints').replace('execution Ordered','execution Dataflow'),
                 fixture('MovePoints').replace('  algorithm {','  expressions {}\n  algorithm {'),
                 fixture('PointXYZ').replace('  primitive {','  algorithm {}\n  primitive {'),
                 fixture('PointXYZ').replace('x = inputs.x; y = inputs.y; z = inputs.z;',''),
                 fixture('PointXYZ').replace('x = inputs.x;','x = inputs.x * 2;'),
                 fixture('PointXYZ').replace('      point;', '      point source algorithm.wrong;'),
                 fixture('MultiplyInteger').replace('source configuration.left','source configuration.missing'),
                 fixture('MultiplyInteger').replace('let Integer product = inputs.left * inputs.right;',''),
                 fixture('MultiplyInteger').replace('  expressions {','  mystery {}\n  expressions {')]
        for source in invalid:
            with self.subTest(source=source),self.assertRaises(ValueError):validate_structure(source)

    def test_local_group_is_declarative_but_the_surrounding_loop_and_branches_are_ordered(self):
        source=fixture('MovePoints').replace('      components {','      if point.coordinates[0] >= 0 m {\n      components {').replace(
            '      append movedPoint.point to moved;','      append movedPoint.point to moved;\n      } else { append point to moved; }')
        record=parse_mt(LIBRARY/FILES['MovePoints'],LIBRARY,source=source)
        definition=record['methods'][0];validate_iterations(definition,self.catalog)
        result=plain(ComputeRuntime(self.catalog).call(definition,{'points':wrap([{'coordinates':[1,0,0]},{'coordinates':[-1,0,0]}],'List<Point>'),'dz':wrap(3,'Length')},'proof'))
        self.assertEqual([p['coordinates'] for p in result['points']],[[1,0,3],[-1,0,0]])
        invalid=fixture('MovePoints').replace('movedPoint.dx = inputs.dx;','movedPoint.dx = inputs.dx; movedPoint.dx = 1 m;')
        with self.assertRaises(ValueError):parse_descriptor(invalid)
        body=fixture('MovePoints').replace('let List<Point> moved = [];','append inputs.points[0] to inputs.points; let List<Point> moved = [];')
        with self.assertRaises(ValueError):validate_iterations(parse_mt(LIBRARY/FILES['MovePoints'],LIBRARY,source=body)['methods'][0],self.catalog)

    def test_local_group_forward_dependencies_and_cycles_use_the_same_typed_plan(self):
        source='''MT OrderProof {
          descriptor { execution Ordered; }
          methodSignature { output Integer result source algorithm.first.product; }
          algorithm {
            components {
              module Collections.Math.MultiplyInteger first;
              module Collections.Math.MultiplyInteger later;
            }
            expressions {
              first.left = algorithm.later.product; first.right = 2;
              later.left = 3; later.right = 4;
            }
          }
        }'''
        validate_structure(source,catalog=self.catalog)
        definition=parse_mt(LIBRARY/'User Library/OrderProof.mt',LIBRARY,source=source)['methods'][0]
        self.assertEqual([row['id'] for row in definition['mt_body']],['later','first'])
        self.assertEqual(plain(ComputeRuntime(self.catalog).call(definition,{},'proof')),{'result':24})
        with self.assertRaisesRegex(ValueError,'Cyclic'):
            parse_descriptor(source.replace('later.left = 3;','later.left = first.product;'))

    def test_nested_node_edits_save_reload_layout_and_sql_resolve_the_real_local_instance(self):
        from mt_knowledge import KnowledgeIndex
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-tmp') as folder:
            library=Path(folder)/'model_library';library.mkdir();index=KnowledgeIndex(library);index.initialize()
            shutil.copytree(LIBRARY,library,dirs_exist_ok=True)
            for relative,source in self.overrides.items():(library/relative).write_text(source,encoding='utf8')
            relative=FILES['MovePoints'];source=fixture('MovePoints').replace('parameter List<Point> points required;','parameter List<Point> points default [{coordinates:[0 m,0 m,0 m]}];')
            before=authored_workspace(library,relative,source)
            loop=next(n for n in before['body_graph']['nodes'] if n['kind']=='Loop')
            node=next(n for n in loop['regions']['body']['nodes'] if n['kind']=='Module')
            port=next(p for p in node['inputs'] if p['name']=='referencePoint')
            span=before['source_map'][port['binding_source_id']]
            self.assertEqual(source[span['start']:span['end']],'movedPoint.referencePoint = point;')
            edited=edit_module(library,{'source_path':relative,'source':source,'scope':'algorithm','symbol':'movedPoint','node_id':node['id'],
                'bindings':{'referencePoint':'point','dx':'1 m','dy':'inputs.dy','dz':'inputs.dz'}})
            self.assertEqual(edited['wireframe']['port_results']['make_output']['points'][0]['coordinates'],[1,0,0])
            position={node['id']:{'x':30,'y':-90}}
            saved=save_source(library,relative,edited['source'],before['content_hash'],node_positions=position)
            reopened=authored_workspace(library,relative)
            self.assertEqual(saved['source'],reopened['source']);self.assertEqual(reopened['layout_positions'],position)
            self.assertEqual(saved['wireframe'],reopened['wireframe'])
            index.register_project('B2SimpleTruss');graph=index.graph('B2SimpleTruss',relative)
            self.assertEqual(graph['revision']['index_status'],'Complete',graph['revision']['diagnostic_text'])
            symbols={n['element_id']:n['symbol_path'] for n in graph['nodes']}
            binding=next(b for b in graph['bindings'] if symbols[b['target_element_id']]=='algorithm.each_point.movedPoint' and b['target_slot']=='referencePoint')
            self.assertEqual(symbols[binding['source_element_id']],'algorithm.each_point.point')
            self.assertEqual(binding['resolution_status'],'Resolved')

    def test_unknown_backend_operation_is_definition_only_and_never_a_geometry_result(self):
        source=fixture('Sphere').replace('operation sphere;','operation missingKernelOperation;')
        record=parse_mt(LIBRARY/FILES['Sphere'],LIBRARY,source=source)
        definition=record['methods'][0]
        self.assertEqual(definition['runtime_support']['status'],'definition_only')
        with self.assertRaisesRegex(ValueError,'unsupported'):
            ComputeRuntime(self.catalog).call(definition,{'center':wrap({'coordinates':[0,0,0]},'Point')},'proof')
