"""MT body-node placement uses the existing source annotation lifecycle."""
from pathlib import Path
import copy
import shutil
import tempfile
import unittest

from mt_diagram_annotations import diagram_positions, only_diagram_changed
from studio_source_editing import authored_workspace, project_source, save_source

ROOT=Path(__file__).resolve().parents[1]
LIBRARY=ROOT/'model_library'
TRUSS='User Library/B2SimpleTruss/library/Truss.mt'
MOVE='Standard Library/Geometry/02Points/MovePoints.mt'


class BodyLayoutTests(unittest.TestCase):
    def test_saving_default_positions_records_both_views_without_changing_geometry(self):
        relative='User Library/SplineWing/WingWithRibs.mt'
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-tmp') as folder:
            library=Path(folder)/'model_library'
            shutil.copytree(LIBRARY/'Standard Library',library/'Standard Library')
            shutil.copytree(LIBRARY/'User Library/SplineWing',library/'User Library/SplineWing')
            before=authored_workspace(library,relative)
            positions={'body:@inputs':{'x':0,'y':0},'body:algorithm.wing':{'x':200,'y':0},
                       'body:algorithm.stations':{'x':400,'y':0},'body:algorithm.ribs':{'x':600,'y':0},
                       'body:@outputs':{'x':800,'y':0},'implementation:body:algorithm.wing':{'x':350,'y':120}}
            saved=save_source(library,relative,before['source'],before['content_hash'],node_positions=positions)
            self.assertTrue(only_diagram_changed(before['source'],saved['source']))
            reopened=authored_workspace(library,relative)
            self.assertEqual(reopened['layout_positions'],positions)
            self.assertEqual([m['vertices'] for m in reopened['wireframe']['meshes']],
                             [m['vertices'] for m in before['wireframe']['meshes']])

    def test_component_positions_patch_only_annotations_and_survive_save_and_source_edits(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'.test-tmp') as folder:
            library=Path(folder)/'model_library';shutil.copytree(LIBRARY,library)
            before=authored_workspace(library,TRUSS)
            positions={'body:components.beams':{'x':1900,'y':-140},'body:@inputs':{'x':0,'y':60}}
            expected={**before['layout_positions'],**positions}
            geometry=copy.deepcopy(before['geometry']);geometry.pop('wireframe',None)
            draft=project_source(library,{'source_path':TRUSS,'source':before['source'],'geometry':geometry,
                'recipe':before['recipe'],'node_positions':positions})
            self.assertTrue(only_diagram_changed(before['source'],draft['source']))
            self.assertEqual(diagram_positions(draft['source']),expected)
            self.assertEqual(draft['wireframe'],before['wireframe'])
            self.assertEqual((library/TRUSS).read_text(encoding='utf8'),before['source'])
            save_source(library,TRUSS,draft['source'],before['content_hash'],node_positions=positions)
            reopened=authored_workspace(library,TRUSS)
            self.assertEqual(reopened['layout_positions'],expected)
            changed=authored_workspace(library,TRUSS,reopened['source'].replace('divisions.right = 2;','divisions.right = 3;'))
            self.assertEqual(changed['layout_positions'],expected)
            self.assertEqual(len(changed['wireframe']['meshes']),25)

    def test_nested_loop_layout_preserves_its_independent_source_identity(self):
        workspace=authored_workspace(LIBRARY,MOVE)
        loop=next(n for n in workspace['body_graph']['nodes'] if n['kind']=='Loop')
        child=next(n for n in loop['regions']['body']['nodes'] if n['kind']=='Module')
        positions={loop['id']:{'x':420,'y':-30},child['id']:{'x':110,'y':250},
                   'implementation:'+child['id']:{'x':510,'y':120}}
        geometry=copy.deepcopy(workspace['geometry']);geometry.pop('wireframe',None)
        draft=project_source(LIBRARY,{'source_path':MOVE,'source':workspace['source'],'geometry':geometry,
            'recipe':workspace['recipe'],'node_positions':positions})
        self.assertTrue(only_diagram_changed(workspace['source'],draft['source']))
        self.assertEqual(draft['layout_positions'],positions)
