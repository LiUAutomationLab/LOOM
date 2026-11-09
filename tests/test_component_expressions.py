"""The Truss pilot: one MT source, declarative wiring and alternate presentations."""
from pathlib import Path
import json
import shutil
import tempfile
import unittest

from kg2_methods import compile_catalog, parse_mt
from mt_body_graph import body_graph
from mt_compute import ComputeRuntime, plain, wrap
from mt_descriptor import parse_descriptor
from mt_iteration import validate_iterations
from mt_dataflow import ordered_body
from mt_index_extract import extract
from mt_source_document import sections, require_local_frame
from studio_source_editing import authored_workspace, save_source
from studio_body_editing import edit_expression, edit_module

ROOT=Path(__file__).resolve().parents[1]
LIBRARY=ROOT/'model_library'
TRUSS='User Library/B2SimpleTruss/library/Truss.mt'
MOVE='Standard Library/Geometry/02Points/MovePoints.mt'


def proof(expressions, components='module Collections.Math.MultiplyInteger product;'):
    return '''MT WiringProof {
      descriptor { usage Template; execution Dataflow; }
      methodSignature { output Integer result source components.product.product; }
      components { '''+components+''' }
      expressions { '''+expressions+''' }
    }'''


class ComponentExpressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog=compile_catalog(LIBRARY)

    def definition(self,source):
        return parse_mt(LIBRARY/'User Library/WiringProof/WiringProof.mt',LIBRARY,source=source)['methods'][0]

    def test_geometry_field_reads_retain_their_typed_source_dependencies(self):
        definition = self.definition('''MT WiringProof {
          descriptor { usage Template; }
          methodSignature {
            input Point origin source configuration.origin;
            output Point result source algorithm.second.point;
          }
          configuration { parameter Point origin default {coordinates: [3 m, 0 m, 0 m]}; }
          algorithm {
            module Geometry.Points.PointXYZ first;
            first.x = inputs.origin.coordinates[0];
            module Geometry.Points.PointXYZ second;
            second.x = first.point.coordinates[0];
          }
        }''')
        graph = body_graph(definition, self.catalog)
        nodes = {node['id']: node for node in graph['nodes']}
        cases = [('first', 'body:@inputs', 'origin'), ('second', 'body:algorithm.first', 'point')]
        for symbol, source, port in cases:
            with self.subTest(symbol=symbol):
                module = 'body:algorithm.' + symbol
                expression = module + '/binding/x'
                self.assertEqual(nodes[expression]['kind'], 'Expression')
                self.assertEqual(nodes[expression]['inputs'][0]['type'], 'Point')
                self.assertEqual(nodes[expression]['outputs'][0]['type'], 'Length')
                self.assertIn({'source':source, 'source_port':port, 'target':expression,
                               'target_port':'dependency1'}, graph['edges'])
                self.assertIn({'source':expression, 'source_port':'value', 'target':module,
                               'target_port':'x'}, graph['edges'])

    def test_declarations_bindings_and_formulas_are_one_typed_dependency_plan(self):
        source=proof('product.left = seed; product.right = if true then 3 else 4; let Integer seed = 7;')
        definition=self.definition(source)
        self.assertEqual([r['id'] for r in ordered_body(definition)],['seed','product'])
        self.assertEqual(plain(ComputeRuntime(self.catalog).call(definition,{},'test')),{'result':21})
        parsed=parse_descriptor(source)
        module=parsed['body'][0]
        self.assertEqual(source[slice(*module['span'])],'module Collections.Math.MultiplyInteger product;')
        self.assertEqual(source[slice(*module['binding_spans']['left'])],'seed')
        self.assertEqual(source[slice(*module['binding_statement_spans']['left'])],'product.left = seed;')
        self.assertEqual(module['bindings']['left']['path'],['expressions','seed'])
        self.assertEqual(require_local_frame(source),'')

    def test_invalid_wiring_is_rejected_before_execution(self):
        invalid=[
            proof('product.left=1; product.left=2; product.right=3;'),
            proof('missing.left=1;'),
            proof('product.product=1; product.left=2; product.right=3;'),
            proof('product.left=1 m; product.right=3;'),
            proof('product.right=3;'),
            proof('product.left=product.product; product.right=3;'),
            proof('product.left=other.product; product.right=3;'),
            proof('let Integer product=1;'),
            proof('product.left=1; product.right=2;').replace('execution Dataflow;',''),
            proof('product.left=1; product.right=2;').replace('components {','geometry {} components {'),
        ]
        for source in invalid:
            with self.subTest(source=source),self.assertRaises(ValueError):
                validate_iterations(self.definition(source),self.catalog)

    def test_truss_geometry_and_public_outputs_match_the_captured_baseline(self):
        workspace=authored_workspace(LIBRARY,TRUSS)
        self.assertFalse(workspace['warnings'])
        graph=workspace['body_graph']
        self.assertEqual(graph['sections'],['algorithm'])
        self.assertEqual(graph['execution_mode'],'Unified')
        self.assertNotIn('expressions', [s['name'] for s in sections(workspace['source'])])
        self.assertEqual(sum(n['kind']=='Module' for n in graph['nodes']),10)
        self.assertFalse(any(n['kind']=='Expression' for n in graph['nodes']))
        self.assertFalse(any(r['kind']=='let' for r in parse_descriptor(workspace['source'])['body']))
        before=json.loads((ROOT/'tests/benchmarks/high_level_before.json').read_text(encoding='utf8'))['B2']
        self.assertEqual([{'points':c['points'],'length':c['length']} for c in workspace['wireframe']['curves']],before['curves'])
        self.assertEqual(len(workspace['wireframe']['meshes']),17)
        for current,old in zip(workspace['wireframe']['meshes'],before['meshes']):
            for key in ['center','radius','bounds','closed']:self.assertEqual(current[key],old[key])
            # Native adaptive integration can differ from the captured fixed
            # quadrature at machine precision without changing the geometry.
            self.assertAlmostEqual(current['volume'],old['volume'],delta=1e-12)
        module=next(n for n in graph['nodes'] if n['label']=='topBeam')
        port=module['inputs'][0];span=workspace['source_map'][port['binding_source_id']]
        self.assertEqual(workspace['source'][span['start']:span['end']],'topBeam.points = upper.points;')
        self.assertEqual(module['bindings']['points'],'upper.points')
        self.assertEqual([s['name'] for s in graph['script_sections']],['algorithm'])

    def test_wiring_edits_add_remove_optional_bindings_and_roundtrip(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-tmp') as folder:
            library=Path(folder)/'model_library';shutil.copytree(LIBRARY,library)
            original=authored_workspace(library,TRUSS)
            for newline in ['\n','\r\n']:
                source=original['source'].replace('\r\n','\n').replace('\n',newline)
                changed=edit_module(library,{'source_path':TRUSS,'source':source,'scope':'algorithm','symbol':'upper',
                    'bindings':{'points':'alternating.unmatched','dz':'inputs.height','dx':'1 m'}})
                self.assertIn('upper.dx = 1 m;',changed['source'])
                self.assertIn('// Weave the bottom and upper points',changed['source'])
                self.assertEqual(changed['wireframe']['port_results']['make_output']['jointCenters'][1]['coordinates'],[1.5,0,2])
                restored=edit_module(library,{'source_path':TRUSS,'source':changed['source'],'scope':'algorithm','symbol':'upper',
                    'bindings':{'points':'alternating.unmatched','dz':'inputs.height'}})
                self.assertNotIn('upper.dx',restored['source'])
                self.assertEqual(restored['wireframe']['port_results']['make_output']['jointCenters'][1]['coordinates'],[.5,0,2])
            self.assertEqual((library/TRUSS).read_text(encoding='utf8'),original['source'])
            changed=edit_module(library,{'source_path':TRUSS,'source':original['source'],'scope':'algorithm','symbol':'topBeam','bindings':{'points':'web.results'}})
            self.assertIn('topBeam.points = web.results;',changed['source'])
            values=changed['wireframe']['port_results']['make_output']
            self.assertEqual(values['beams'][1]['points'],values['beams'][2]['points'])
            save_source(library,TRUSS,changed['source'],original['content_hash'])
            reopened=authored_workspace(library,TRUSS)
            self.assertEqual(reopened['source'],changed['source'])
            self.assertEqual(reopened['body_graph'],changed['body_graph'])
            self.assertEqual(reopened['wireframe'],changed['wireframe'])
            incomplete=edit_module(library,{'source_path':TRUSS,'source':reopened['source'],'scope':'algorithm','symbol':'topBeam','bindings':{}})
            self.assertTrue(any('topBeam.points' in message for message in incomplete['incomplete_inputs']))
            definition=next(m for m in incomplete['catalog']['methods'] if m['source_path']==TRUSS)
            with self.assertRaises(ValueError):validate_iterations(definition,incomplete['catalog'])

    def test_editing_the_script_changes_nodes_geometry_and_not_the_saved_file(self):
        workspace=authored_workspace(LIBRARY,TRUSS)
        section=next(s for s in sections(workspace['source']) if s['name']=='algorithm')
        edited=edit_expression(LIBRARY,{'source_path':TRUSS,'source':workspace['source'],'field':'section','scope':'algorithm',
            'expression':section['body'].replace('divisions.right = 2;','divisions.right = 3;')})
        self.assertEqual(len(edited['wireframe']['meshes']),25)
        component=next(n for n in edited['body_graph']['nodes'] if n['id']=='body:algorithm.divisions')
        self.assertEqual(component['class_name'],'Collections.Math.MultiplyInteger')
        self.assertEqual(component['bindings']['right'],'3')
        self.assertEqual(component['evaluated_outputs']['product'],24)
        self.assertEqual(len(authored_workspace(LIBRARY,TRUSS)['wireframe']['meshes']),17)
        added=edit_expression(LIBRARY,{'source_path':TRUSS,'source':workspace['source'],'field':'insert','scope':'algorithm',
            'expression':'module Geometry.Curves.LineAlongX extraBaseline;'})
        self.assertEqual(sum(n['kind']=='Module' for n in added['body_graph']['nodes']),11)
        self.assertEqual(next(n for n in added['body_graph']['nodes'] if n['label']=='extraBaseline')['class_source_path'],
            'Standard Library/Geometry/04Curves/LineAlongX.mt')
        for payload in [dict(field='section',scope='algorithm',expression='} geometry {} algorithm {'),
                        dict(field='insert',scope='algorithm',expression='module Geometry.Curves.LineAlongX extra; module Geometry.Curves.LineAlongX other;')]:
            with self.assertRaises(ValueError):edit_expression(LIBRARY,dict(source_path=TRUSS,source=workspace['source'],**payload))

    def test_loop_and_condition_have_visual_regions_and_edit_the_same_script(self):
        workspace=authored_workspace(LIBRARY,MOVE)
        loop=next(n for n in workspace['body_graph']['nodes'] if n['kind']=='Loop')
        script=loop['regions']['body']['script_sections'][0]
        self.assertIn('module Geometry.Points.PointOffset movedPoint',script['body'])
        statement=script['statement'].replace('append movedPoint.point to moved;',
            'if inputs.dz >= 0 m { append movedPoint.point to moved; } else { append point to moved; }')
        edited=edit_expression(LIBRARY,{'source_path':MOVE,'source':workspace['source'],'field':'statement','node_id':loop['id'],'expression':statement})
        region=next(n for n in edited['body_graph']['nodes'] if n['kind']=='Loop')['regions']['body']
        conditional=next(n for n in region['nodes'] if n['kind']=='Conditional')
        self.assertEqual(set(conditional['regions']),{'then','else'})
        definition=parse_mt(LIBRARY/MOVE,LIBRARY,source=edited['source'])['methods'][0]
        for height,expected in [(3,[0,0,3]),(-3,[0,0,0])]:
            result=plain(ComputeRuntime(self.catalog).call(definition,{'points':wrap([{'coordinates':[0,0,0]}],'List<Point>'),'dz':wrap(height,'Length')},'proof'))
            self.assertEqual(result['points'][0]['coordinates'],expected)
        self.assertNotIn('if inputs.dz', (LIBRARY/MOVE).read_text(encoding='utf8'))

    def test_index_contains_real_component_declarations_and_expression_targets(self):
        source=(LIBRARY/TRUSS).read_text(encoding='utf8')
        record=parse_mt(LIBRARY/TRUSS,LIBRARY,source=source)
        elements,bindings,diagnostics=extract(source,record)
        self.assertFalse(diagnostics)
        self.assertEqual(sum(e['kind']=='Module' and e['section']=='algorithm' for e in elements),10)
        binding=next(b for b in bindings if b['target_path']=='algorithm.upper' and b['target_slot']=='points')
        self.assertEqual(binding['rhs'],'alternating.unmatched')
