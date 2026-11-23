"""Official nominal DH tables, native UR-style bodies and persistent joint choices."""
import copy
import math
from pathlib import Path
import shutil
import tempfile
import unittest

from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.TopAbs import TopAbs_OUT
from OCP.gp import gp_Pnt

from kg2_methods import compile_catalog
from mt_compute import ComputeRuntime, plain, wrap
from mt_composites import method_class
from studio_configuration import edit_configuration
from studio_instance_configuration import edit_instance
from studio_library import source_path
from studio_source_editing import authored_workspace, save_source
from tests.test_modular_robot import native, overlap, ports

ROOT=Path(__file__).resolve().parents[1]/'model_library'
MODEL=source_path(ROOT,'User Library/ModularIndustrialRobot/UniversalRobot.mt').relative_to(ROOT).as_posix()
VENDOR='Geometry.Robotics.Vendors.UniversalRobots.'
HARMONIC='Geometry.Robotics.Vendors.HarmonicDrive.'
LINK='Geometry.Robotics.Links.'
# Reference: official UR DH article, read 20 November 2026. These expected
# numbers are independent of the product MT constructor implementations.
TABLES={
 'UR8Long':([0,-.8989,-.7149,0,0,0],[.2186,0,0,.1824,.1361,.1434]),
 'UR15':([0,-.6475,-.5164,0,0,0],[.2186,0,0,.1824,.1361,.1434]),
 'UR18':([0,-.475,-.3389,0,0,0],[.2186,0,0,.1824,.1361,.1434]),
 'UR20':([0,-.862,-.7287,0,0,0],[.2363,0,0,.201,.1593,.1543]),
 'UR30':([0,-.637,-.5037,0,0,0],[.2363,0,0,.201,.1593,.1543]),
}


def matrix_frames(a,d,settings):
    matrix=[[1.,0.,0.,0.],[0.,1.,0.,0.],[0.,0.,1.,0.],[0.,0.,0.,1.]]
    result=[]
    for i,row in enumerate(settings):
        theta=row['angle'];alpha=[math.pi/2,0,0,math.pi/2,-math.pi/2,0][i]
        ct,st,ca,sa=math.cos(theta),math.sin(theta),math.cos(alpha),math.sin(alpha)
        length=a[i]*row['lengthScale'];offset=d[i]*row['offsetScale']
        step=[[ct,-st*ca,st*sa,length*ct],[st,ct*ca,-ct*sa,length*st],[0.,sa,ca,offset],[0.,0.,0.,1.]]
        matrix=[[sum(matrix[r][k]*step[k][c] for k in range(4)) for c in range(4)] for r in range(4)]
        result.append(dict(origin=dict(coordinates=[matrix[k][3] for k in range(3)]),
                           axes=[[matrix[k][j] for k in range(3)] for j in range(3)]))
    return result


class UniversalRobotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch=ROOT.parent/'.test-tmp';scratch.mkdir(exist_ok=True)
        temporary=tempfile.TemporaryDirectory(dir=scratch);cls.addClassCleanup(temporary.cleanup)
        cls.root=Path(temporary.name)/'model_library'
        for folder in ['Standard Library',str(Path(MODEL).parent)]:shutil.copytree(ROOT/folder,cls.root/folder)
        cls.catalog=compile_catalog(cls.root)
        cls.model=method_class(cls.catalog,'ModularIndustrialRobot.UniversalRobot')
        parameter=next(p for p in cls.model['configuration'] if p['id']=='joints')
        cls.defaults=plain(ComputeRuntime(cls.catalog).argument(parameter['default'],parameter['type'],{}))
        cls.results={}

    def robot(self,model='UR15',actuator=None,link=None,angle=None,scale=1):
        key=(model,actuator,link,angle,scale)
        if key not in self.results:
            settings=copy.deepcopy(self.defaults)
            if actuator:settings[2]['actuator']=[actuator]
            if link:settings[2]['link']=LINK+link
            if angle is not None:settings[1]['angle']=angle
            settings[1]['lengthScale']=scale
            self.results[key]=plain(ComputeRuntime(self.catalog).call(self.model,{
                'model':wrap(VENDOR+model,'Method<Length,URRobotSpec>'),
                'joints':wrap(settings,'List<URJointSettings>')},'robot'))
        return self.results[key]

    def test_all_five_presets_have_native_geometry_and_official_kinematics(self):
        self.assertFalse(self.catalog['problems'])
        for name,(a,d) in TABLES.items():
            with self.subTest(model=name):
                specification=plain(ComputeRuntime(self.catalog).call(method_class(self.catalog,VENDOR+name),{},'spec'))['result']
                self.assertEqual(specification['a'],a);self.assertEqual(specification['d'],d)
                result=self.robot(name)
                self.assertEqual(len(result['jointSettings']),6)
                self.assertEqual(len(result['jointFrames']),7)
                solids=[result['base'],result['tool'],*result['actuators'],*result['rotors'],*result['links']]
                self.assertEqual(len(solids),20)
                for solid in solids:
                    native(solid);self.assertTrue(solid['vertices'] and solid['triangles'])
                for actual,expected in zip(result['jointFrames'][1:],matrix_frames(a,d,result['jointSettings'])):
                    for x,y in zip(actual['origin']['coordinates'],expected['origin']['coordinates']):self.assertAlmostEqual(x,y,places=11)
                    for row,expected_row in zip(actual['axes'],expected['axes']):
                        for x,y in zip(row,expected_row):self.assertAlmostEqual(x,y,places=11)
                # Standard tool holes are actually absent material, not circles drawn on a cap.
                frame=result['toolFrame'];shape=native(result['tool'])
                local=[specification['toolBoltRadius'],0,-.009]
                point=[frame['origin']['coordinates'][k]+sum(frame['axes'][j][k]*local[j] for j in range(3)) for k in range(3)]
                self.assertEqual(BRepClass3d_SolidClassifier(shape,gp_Pnt(*point),1e-7).State(),TopAbs_OUT)

    def test_changes_reshape_both_adjacent_links_and_preserve_other_joints(self):
        original=self.robot()
        for selected in [VENDOR+'HeavyElbowEnvelope',HARMONIC+'FHA17C']:
            changed=self.robot(actuator=selected)
            for i in [1,2]:self.assertNotAlmostEqual(original['links'][i]['volume'],changed['links'][i]['volume'],places=9)
            for i in [0,3,4,5]:self.assertAlmostEqual(original['links'][i]['volume'],changed['links'][i]['volume'],places=10)
            self.assertEqual(original['jointFrames'],changed['jointFrames'])
        offset=self.robot(link='OffsetRoundHollowLink')
        native(offset['links'][2]);self.assertNotAlmostEqual(original['links'][2]['volume'],offset['links'][2]['volume'],places=9)
        changed=self.robot(angle=-1.2,scale=1.1)
        expected=matrix_frames(*TABLES['UR15'],changed['jointSettings'])[-1]
        for x,y in zip(changed['toolFrame']['origin']['coordinates'],expected['origin']['coordinates']):self.assertAlmostEqual(x,y,places=11)

    def test_native_installation_clearances(self):
        for result in [self.robot(),self.robot('UR20'),self.robot(actuator=HARMONIC+'FHA17C')]:
            for i,link in enumerate(result['links']):
                shape=native(link)
                for index in [i]+([i+1] if i<5 else []):
                    for group in ['actuators','rotors']:
                        self.assertLess(abs(overlap(shape,native(result[group][index]))),1e-10)

    def test_inspector_override_survives_preset_switch_and_save_reopen(self):
        initial=authored_workspace(self.root,MODEL)
        self.assertFalse(initial.get('evaluation_error'))
        model=next(p for p in initial['configuration_parameters'] if p['name']=='model')
        self.assertEqual({c['value'] for c in model['options']},{VENDOR+n for n in TABLES})
        elbow=next(i for i in initial['instance_configuration'] if i['name']=='elbow')
        control=next(f for f in elbow['target']['fields'] if f['name']=='actuator')
        self.assertEqual(control['expression'],'[]');self.assertTrue(control['editable'])
        changed=edit_instance(self.root,dict(source_path=MODEL,source=initial['source'],instance='elbow',operation='target',
                                             field='actuator',expression='['+HARMONIC+'FHA17C]'))
        changed=edit_configuration(self.root,dict(source_path=MODEL,source=changed['source'],parameter='model',expression=VENDOR+'UR20'))
        self.assertEqual(ports(changed)['jointSettings'][2]['actuator'],[HARMONIC+'FHA17C'])
        self.assertTrue(all(not row['actuator'] for i,row in enumerate(ports(changed)['jointSettings']) if i!=2))
        save_source(self.root,MODEL,changed['source'],initial['content_hash'])
        reopened=authored_workspace(self.root,MODEL)
        self.assertEqual(reopened['source'],changed['source'])
        self.assertEqual(ports(reopened)['jointSettings'],ports(changed)['jointSettings'])
        restored=edit_instance(self.root,dict(source_path=MODEL,source=reopened['source'],instance='elbow',operation='target',field='actuator',expression='[]'))
        self.assertIn('HeavyElbow',ports(restored)['actuatorSpecs'][2]['model'])
        self.assertFalse(ports(restored)['jointSettings'][2]['actuator'])

    def test_proxy_dimensions_are_explicit_and_no_internal_holes_are_invented(self):
        runtime=ComputeRuntime(self.catalog)
        for family in ['Compact','Heavy']:
            for role in ['BaseShoulder','Elbow','Wrist']:
                method=method_class(self.catalog,VENDOR+family+role+'Envelope')
                result=plain(runtime.call(method,{},'proxy'))['result']
                self.assertIn('approximate',result['model'])
                self.assertEqual(result['mountBoltCount'],0);self.assertEqual(result['outputBoltCount'],0)
                self.assertNotIn('operation ',(self.root/method['source_path']).read_text())


if __name__=='__main__':unittest.main()
