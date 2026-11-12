"""All-library structure/compatibility checks against the saved MT baseline."""
import copy
from pathlib import Path
import tempfile
import unittest
import zipfile

from kg2_methods import compile_catalog
from migrate_standard_library import convert, migrate
from library_structure_inventory import inventory
from mt_composites import method_class
from mt_compute import ComputeRuntime, plain, wrap
from mt_descriptor import parse_descriptor
from mt_diagram_annotations import diagram_positions
from mt_source_document import sections
from mt_structure_contract import validate_structure

ROOT=Path(__file__).resolve().parents[1]
LIBRARY=ROOT/'model_library'
BASELINE=ROOT/'tests/fixtures/standard_library_pre_structure.zip'


def meanings(value):
    """Compare values/geometry, allowing the deliberately changed private scope IDs."""
    if isinstance(value,list):return [meanings(v) for v in value]
    if isinstance(value,dict):return {k:meanings(v) for k,v in value.items() if k not in {
        'id','instance_path','source_item','provenance','station_id','source_path','geometry_id','authored_at'}}
    return value


class StandardLibraryMigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with zipfile.ZipFile(BASELINE) as archive:cls.before={p:archive.read(p).decode('utf8') for p in archive.namelist()}
        standard = {p.relative_to(LIBRARY).as_posix() for p in (LIBRARY / 'Standard Library').rglob('*.mt')}
        cls.old=compile_catalog(LIBRARY,source_overrides=cls.before,allowed_paths=standard)
        cls.current=compile_catalog(LIBRARY)

    def test_every_standard_file_is_canonical_and_validates_in_its_actual_role(self):
        self.assertEqual(len(self.before),135)
        self.assertFalse(self.current['problems'])
        report=inventory(LIBRARY)
        self.assertEqual(report['standard_forms'],{'canonical':report['counts']['standard']})
        for relative in [p.relative_to(LIBRARY).as_posix() for p in (LIBRARY/'Standard Library').rglob('*.mt')]:
            with self.subTest(path=relative):
                source=(LIBRARY/relative).read_text(encoding='utf8')
                self.assertFalse({'geometry','geometryObjects','geometryMethods','collections'} & {r['name'] for r in sections(source)})
                validate_structure(source,catalog=self.current)

    def test_public_ports_defaults_metadata_and_declared_runtime_support_are_preserved(self):
        old={t['source_path']:t for t in self.old['templates']}
        new={t['source_path']:t for t in self.current['templates']}
        def ports(signature):
            if not signature:return None
            return {direction:[{k:v for k,v in p.items() if k not in {'source','source_namespace'}} for p in signature[direction]]
                    for direction in ['geometry_inputs','value_inputs','outputs']}
        for relative,source in self.before.items():
            with self.subTest(path=relative):
                old_ports,new_ports=ports(old[relative].get('method_signature')),ports(new[relative].get('method_signature'))
                spline_upgrade=relative=='Standard Library/Geometry/04Curves/SplineCurve.mt'
                if spline_upgrade:
                    # Deliberate native-spline upgrade from a many-Point
                    # connector to an explicit ordered value list.
                    old_points=next(p for p in old_ports['geometry_inputs'] if p['name']=='points')
                    new_points=next(p for p in new_ports['value_inputs'] if p['name']=='points')
                    self.assertEqual(old_points,{'name':'points','type':'Point','minimum':2,'maximum':None})
                    self.assertEqual(new_points['type'],'List<Point>')
                    self.assertEqual(new_points['shape'],'list')
                    self.assertFalse(new_points['optional'])
                    old_ports['geometry_inputs'].remove(old_points)
                    new_ports['value_inputs'].remove(new_points)
                if relative.endswith('/BooleanDifference.mt'):
                    self.assertEqual([(p['name'], p['type']) for p in old_ports['geometry_inputs']],
                                     [(p['name'], p['type']) for p in new_ports['value_inputs']])
                    self.assertEqual(old_ports['outputs'], new_ports['outputs'])
                    self.assertEqual(new_ports['geometry_inputs'], [])
                else:
                    self.assertEqual(old_ports,new_ports)
                for parameter in old[relative]['parameters']:
                    updated = next(p for p in new[relative]['parameters'] if p['name'] == parameter['name'])
                    if relative == 'Standard Library/Collections/Series.mt' and parameter['name'] == 'count':
                        self.assertEqual(updated['default'], parameter['default'])
                        self.assertEqual([v['value'] for v in updated['domain']['items']], [0, 4096])
                    else:
                        self.assertEqual(parameter, updated)
                self.assertEqual([m['runtime_support'] for m in old[relative]['methods']],[m['runtime_support'] for m in new[relative]['methods']])
                self.assertEqual([m['parameter_input'] for m in old[relative]['methods']],[m['parameter_input'] for m in new[relative]['methods']])
                old_sections={s['header']:s['body'] for s in sections(source.replace('\r\n','\n'))}
                new_sections={s['header']:s['body'] for s in sections((LIBRARY/relative).read_text(encoding='utf8'))}
                for name in ['naturalLanguage','implementation mock','engineering']:
                    if (spline_upgrade or relative=='Standard Library/Collections/Map.mt' or new[relative].get('class_features')) and name=='naturalLanguage':continue  # Later language and native-operation documentation.
                    if name in old_sections and name in new_sections:self.assertEqual(old_sections[name],new_sections[name])
                if not old[relative]['methods'] and 'configuration' in old_sections:
                    self.assertEqual(old_sections['configuration'],new_sections['configuration'])
                self.assertEqual(diagram_positions(source),diagram_positions((LIBRARY/relative).read_text(encoding='utf8')))

    def test_migration_is_idempotent(self):
        self.assertEqual(migrate(LIBRARY),{})

    def test_node_pin_ids_follow_migrated_scopes_without_changing_coordinates(self):
        relative='Standard Library/Geometry/02Points/MovePoints.mt'
        source=self.before[relative].rstrip()[:-1]+'''annotation { diagram {
          place "body:geometry.each_point" x 50 y -90;
          place "body:geometry.each_point/movedPoint" x 130 y 25;
        } } }'''
        record={'path':relative,'role':'algorithm'}
        changed=convert(source,record,self.old)
        self.assertEqual(diagram_positions(changed),{
            'body:algorithm.each_point':{'x':50,'y':-90},
            'body:algorithm.each_point/movedPoint':{'x':130,'y':25}})

    def test_representative_scalar_collection_map_and_native_geometry_values_match_baseline(self):
        points=[{'coordinates':[0,0,0]},{'coordinates':[2,1,0]},{'coordinates':[4,0,0]}]
        cases=[
          ('Collections.Math.MultiplyInteger',{'left':3,'right':7}),
          ('Collections.Math.ScaleLength',{'length':2,'factor':3}),
          ('Collections.Range',{'start':7,'step':-2,'count':4}),
          ('Collections.Range',{'count':0}),
          ('Collections.DomainRange',{'start':-1,'end':2,'steps':3}),
          ('Collections.Loop<Integer,Point>',{'items':[0,2,4],'method':'Geometry.Points.IndexToPoint'}),
          ('Collections.Lists.DispatchPattern<Point>',{'items':points,'pattern':[True,False]}),
          ('Collections.Lists.Interleave<Integer>',{'left':[1,3],'right':[2,4,6]}),
          ('Collections.StationPairs',{'positions':[0,2,5],'radii':[1,2,1]}),
          ('Collections.SortStations',{'stations':[{'index':2,'position':3,'radius':1,'normal':[1,0,0]},
                                                 {'index':1,'position':0,'radius':2,'normal':[1,0,0]}]}),
          ('Geometry.Points.PointXYZ',{'x':1,'y':2,'z':3}),
          ('Geometry.Points.MovePoints',{'points':points,'dx':1,'dz':2}),
          ('Geometry.Curves.DivideLine',{'baseline':{'startPoint':points[0],'endPoint':points[2]},'divisions':4}),
          ('Geometry.Profiles.CircularSection',{'position':3,'radius':2}),
          ('Geometry.Solids.Sphere',{'center':points[0],'radius':.3}),
          ('Geometry.Solids.SpheresAtPoints',{'centers':points,'radius':.2}),
        ]
        for name,values in cases:
            with self.subTest(method=name):
                results=[]
                for catalog in [self.old,self.current]:
                    definition=method_class(catalog,name)
                    types={p['name']:p['type'] for p in [*definition['method_signature']['value_inputs'],*definition['method_signature']['geometry_inputs']]}
                    inputs={k:wrap(copy.deepcopy(v),types[k]) for k,v in values.items()}
                    results.append(meanings(plain(ComputeRuntime(catalog).call(definition,inputs,'proof'))))
                self.assertEqual(results[0],results[1])

    def test_source_edit_save_reload_and_index_use_canonical_binding_sources(self):
        from studio_source_editing import authored_workspace, save_source
        from studio_body_editing import edit_module
        from mt_knowledge import KnowledgeIndex
        import shutil
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-tmp') as folder:
            library=Path(folder)/'model_library';library.mkdir()
            index=KnowledgeIndex(library);index.initialize()
            shutil.copytree(LIBRARY,library,dirs_exist_ok=True)
            relative='Standard Library/Geometry/05Profiles/CircularSection.mt'
            source=(library/relative).read_text(encoding='utf8').replace('    module Geometry.Profiles.CircleProfile',
                '    // Preserve comment width and CRLF source offsets.\n    module Geometry.Profiles.CircleProfile').replace('\n','\r\n')
            workspace=authored_workspace(library,relative,source)
            graph=workspace['body_graph'];self.assertEqual(graph['basis'],'MT source control flow')
            modules=[n for n in graph['nodes'] if n['kind']=='Module']
            self.assertEqual({n['instance_symbol'] for n in modules},{'center','plane','circle'})
            circle=next(n for n in modules if n['instance_symbol']=='circle')
            edited=edit_module(library,{'source_path':relative,'source':workspace['source'],'scope':'algorithm',
                'symbol':'circle','node_id':circle['id'],'bindings':{'centerPoint':'algorithm.center.point','plane':'algorithm.plane.plane','radius':'2 m'}})
            self.assertIn('circle.radius',edited['source']);self.assertIn('2 m',edited['source'])
            positions={circle['id']:{'x':900,'y':70}}
            saved=save_source(library,relative,edited['source'],workspace['content_hash'],node_positions=positions)
            reopened=authored_workspace(library,relative)
            self.assertEqual(reopened['source'],saved['source']);self.assertEqual(reopened['layout_positions'],positions)
            self.assertEqual(reopened['body_graph'],saved['body_graph'])
            self.assertIn('// Preserve comment width and CRLF source offsets.',reopened['source'])
            self.assertEqual(reopened['wireframe'],saved['wireframe'])
            index.register_project('B2SimpleTruss')
            indexed=index.graph('B2SimpleTruss',relative)
            self.assertEqual(indexed['revision']['index_status'],'Complete')
            names={n['element_id']:n['symbol_path'] for n in indexed['nodes']}
            binding=next(b for b in indexed['bindings'] if names[b['target_element_id']]=='algorithm.circle' and b['target_slot']=='centerPoint')
            self.assertEqual(names[binding['source_element_id']],'algorithm.center')
            self.assertEqual(binding['resolution_status'],'Resolved')

    def test_declared_geometry_record_has_real_nodes_and_no_self_referential_primary_export(self):
        from studio_source_editing import authored_workspace
        from studio_body_editing import edit_module
        relative='Standard Library/Geometry/05Profiles/RectangleProfile2.mt'
        workspace=authored_workspace(LIBRARY,relative)
        self.assertFalse(workspace['compilation_error'])
        self.assertEqual(workspace['warnings'],['Descriptive only: Profile'])
        self.assertEqual(len(workspace['wireframe']['points']),4)
        self.assertEqual(len(workspace['wireframe']['edges']),4)
        self.assertEqual(len(workspace['body_graph']['nodes']),8)
        self.assertTrue(all(n['kind']=='Module' and n['class_source_path'] for n in workspace['body_graph']['nodes']))
        node=next(n for n in workspace['body_graph']['nodes'] if n['instance_symbol']=='baseLeft')
        edited=edit_module(LIBRARY,{'source_path':relative,'source':workspace['source'],'scope':'algorithm','symbol':'baseLeft',
            'bindings':{**node['bindings'],'x':'-2 m'}})
        self.assertFalse(edited['compilation_error'])
        self.assertEqual(min(p['coordinates'][0] for p in edited['wireframe']['points']),-2)
        self.assertIn('declarations {',edited['source'])
        self.assertFalse(any(r['subject_id']==r['object_id'] for r in edited['geometry']['geometry_relations']))

    def test_optional_native_parameters_and_plane_configuration_keep_their_contracts(self):
        from studio_configuration import edit_configuration
        from studio_source_editing import authored_workspace
        relative='Standard Library/Geometry/04Curves/SplineCurve.mt'
        workspace=authored_workspace(LIBRARY,relative)
        parameter=next(p for p in workspace['configuration_parameters'] if p['name']=='startTangencyStrength')
        self.assertTrue(parameter['optional']);self.assertFalse(parameter['required'])
        changed=edit_configuration(LIBRARY,{'source_path':relative,'source':workspace['source'],'parameter':'startTangencyStrength','expression':'0.3'})
        cleared=edit_configuration(LIBRARY,{'source_path':relative,'source':changed['source'],'parameter':'startTangencyStrength','expression':''})
        self.assertIn('parameter Real startTangencyStrength optional;',cleared['source'])
        relative='Standard Library/Geometry/05Profiles/RectangleProfile2.mt'
        source=(LIBRARY/relative).read_text(encoding='utf8').replace('ly domain [0 mm, 1000000 mm] default 1000 mm;',
            'ly domain [0 mm, 1000000 mm] default 0 mm;').replace('lz domain [0 mm, 1000000 mm] default 0 mm;',
            'lz domain [0 mm, 1000000 mm] default 1000 mm;')
        changed=edit_configuration(LIBRARY,{'source_path':relative,'source':source,'parameter':'plane','expression':'"XZ"'})
        self.assertEqual(changed['warnings'],['Descriptive only: Profile'])
        self.assertTrue(all(p['coordinates'][1]==0 for p in changed['wireframe']['points']))


if __name__=='__main__':unittest.main()
