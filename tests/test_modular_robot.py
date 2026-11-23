"""MT-owned robot layouts, supplier interfaces, typed choices and durable edits."""
import copy
import math
from pathlib import Path
import shutil
import tempfile
import unittest

from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_IN, TopAbs_OUT
from OCP.gp import gp_Pnt

from geometry_mesh import read_native_solid
from kg2_methods import compile_catalog
from mt_composites import method_class
from mt_compute import ComputeRuntime, plain, wrap
from studio_configuration import configuration_parameters, edit_configuration
from studio_instance_configuration import edit_instance
from studio_library import source_path
from studio_parameter_controls import replace_value_path
from studio_source_editing import authored_workspace, save_source

ROOT = Path(__file__).resolve().parents[1] / 'model_library'
MODEL = source_path(ROOT, 'User Library/ModularIndustrialRobot/ModularIndustrialRobot.mt').relative_to(ROOT).as_posix()
VENDOR = 'Geometry.Robotics.Vendors.HarmonicDrive.'
LINKS = 'Geometry.Robotics.Links.'


def ports(workspace):
    return workspace['wireframe']['port_results']['make_output']


def native(solid):
    if not solid['valid'] or not solid['closed'] or solid['volume'] <= 0:
        raise AssertionError('Expected a positive-volume native solid')
    result = read_native_solid(solid, 'Robot acceptance')
    if not BRepCheck_Analyzer(result).IsValid():
        raise AssertionError('Invalid native topology')
    return result


def overlap(first, second):
    shape = BRepAlgoAPI_Common(first, second).Shape()
    measure = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, measure)
    return measure.Mass()


class ModularRobotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = ROOT.parent / '.test-tmp'
        scratch.mkdir(exist_ok=True)
        cls.temp = tempfile.TemporaryDirectory(dir=scratch)
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root = Path(cls.temp.name) / 'model_library'
        for folder in ['Standard Library', str(Path(MODEL).parent)]:
            shutil.copytree(ROOT / folder, cls.root / folder)
        cls.catalog = compile_catalog(cls.root)
        cls.model = method_class(cls.catalog, 'ModularIndustrialRobot.ModularIndustrialRobot')
        runtime = ComputeRuntime(cls.catalog)
        parameter = next(p for p in cls.model['configuration'] if p['id'] == 'joints')
        cls.joints = plain(runtime.argument(parameter['default'], parameter['type'], {}))
        cls.results = {}

    def robot(self, count=6, actuator=None, link=None, length=None, angle=None):
        key = (count, actuator, link, length, angle)
        if key not in self.results:
            joints = copy.deepcopy(self.joints)
            if actuator:
                joints[2]['actuator'] = VENDOR + actuator
            if link:
                joints[2]['link'] = LINKS + link
            if length:
                joints[1]['length'] = length
            if angle is not None:
                joints[1]['angle'] = angle
            runtime = ComputeRuntime(self.catalog)
            self.results[key] = plain(runtime.call(self.model, {
                'axisCount': wrap(count, 'Integer'), 'joints': wrap(joints, 'List<RobotJoint>')}, 'robot'))
        return self.results[key]

    def test_four_to_seven_real_axes_and_preview_triangles(self):
        self.assertFalse(self.catalog['problems'])
        for count in range(4, 8):
            with self.subTest(count=count):
                result = self.robot(count)
                self.assertEqual(len(result['jointFrames']), count + 1)
                self.assertEqual([j['name'] for j in result['jointSettings']],
                                 [f'joint_{i:02}' for i in range(1, count + 1)])
                native(result['base'])
                for group in ['actuators', 'rotors', 'links']:
                    self.assertEqual(len(result[group]), count)
                    for solid in result[group]:
                        native(solid)
                        self.assertTrue(solid['vertices'] and solid['triangles'])

    def test_independent_actuator_change_reshapes_both_adjacent_links(self):
        original = self.robot()
        for selected in ['FHA14CMini', 'FHA25C']:
            with self.subTest(selected=selected):
                changed = self.robot(actuator=selected)
                self.assertNotEqual(original['actuators'][2]['volume'], changed['actuators'][2]['volume'])
                for i in [1, 2]:
                    self.assertNotAlmostEqual(original['links'][i]['volume'], changed['links'][i]['volume'], places=9)
                    native(changed['links'][i])
                for i in [0, 3, 4, 5]:
                    self.assertAlmostEqual(original['links'][i]['volume'], changed['links'][i]['volume'], places=11)
                self.assertEqual(original['jointFrames'], changed['jointFrames'])

    def test_link_constructor_replacement_and_local_seat_clearances(self):
        for result in [self.robot(), self.robot(link='OffsetHollowLink'),
                       self.robot(actuator='FHA14CMini'), self.robot(actuator='FHA25C')]:
            for i, link in enumerate(result['links']):
                shape = native(link)
                self.assertLess(abs(overlap(shape, native(result['actuators'][i]))), 1e-10)
                self.assertLess(abs(overlap(shape, native(result['rotors'][i]))), 1e-10)
                if i + 1 < len(result['links']):
                    self.assertLess(abs(overlap(shape, native(result['actuators'][i + 1]))), 1e-10)
                    self.assertLess(abs(overlap(shape, native(result['rotors'][i + 1]))), 1e-10)
        self.assertNotAlmostEqual(self.robot()['links'][2]['volume'],
                                  self.robot(link='OffsetHollowLink')['links'][2]['volume'], places=9)

    def test_forward_kinematics_has_an_independent_matrix_reference(self):
        # Reference implementation exists only in this test. Product kinematics are MT.
        for n, length, angle in [(4, None, None), (7, .5, .4)]:
            result = self.robot(n, length=length, angle=angle)
            layout = {4: 'YZXZ', 7: 'YXYXYXZ'}[n]
            origin, axes = [0., 0., .16], [[1., 0., 0.], [0., -1., 0.], [0., 0., -1.]]
            relative = {'X': [[0, 0, -1], [0, 1, 0], [1, 0, 0]],
                        'Y': [[1, 0, 0], [0, 0, -1], [0, 1, 0]],
                        'Z': [[1, 0, 0], [0, 1, 0], [0, 0, 1]]}
            for i, settings in enumerate(result['jointSettings']):
                c, s = math.cos(settings['angle']), math.sin(settings['angle'])
                axes = [[c * axes[0][k] + s * axes[1][k] for k in range(3)],
                        [-s * axes[0][k] + c * axes[1][k] for k in range(3)], axes[2]]
                origin = [origin[k] + (-axes[2][k] if i == 0 else axes[0][k]) * settings['length'] for k in range(3)]
                axes = [[sum(axes[j][k] * row[j] for j in range(3)) for k in range(3)] for row in relative[layout[i]]]
                actual = result['jointFrames'][i + 1]
                for a, b in zip(origin, actual['origin']['coordinates']): self.assertAlmostEqual(a, b, places=11)
                for row, actual_row in zip(axes, actual['axes']):
                    for a, b in zip(row, actual_row): self.assertAlmostEqual(a, b, places=11)

    def test_manufacturer_profiles_and_holes_are_native_geometry(self):
        runtime = ComputeRuntime(self.catalog)
        expected = {'FHA17C': (.064, 6), 'FHA25C': (.0775, 8), 'FHA14CMini': (.05, 4)}
        for name, (radius, bolts) in expected.items():
            spec = runtime.call(method_class(self.catalog, VENDOR + name), {}, name)['result']
            data = plain(spec)
            self.assertEqual(data['mountRadius'], radius)
            self.assertEqual(data['mountBoltCount'], bolts)
            solids = plain(runtime.call(method_class(self.catalog, 'Geometry.Robotics.Actuators.RotaryActuatorGeometry'),
                                        {'spec': spec}, name + 'Geometry'))
            stator, rotor = native(solids['stator']), native(solids['rotor'])
            phi = data['outputPhase']
            point = gp_Pnt(data['outputBoltRadius'] * math.cos(phi), data['outputBoltRadius'] * math.sin(phi),
                           -data['outputProjection'] + data['outputThickness'] / 2)
            self.assertEqual(BRepClass3d_SolidClassifier(rotor, point, 1e-7).State(), TopAbs_OUT)
            if name == 'FHA14CMini':
                self.assertEqual(BRepClass3d_SolidClassifier(stator, gp_Pnt(.035, .035, .03), 1e-7).State(), TopAbs_IN)
                self.assertEqual(BRepClass3d_SolidClassifier(stator, gp_Pnt(.039, 0, .03), 1e-7).State(), TopAbs_OUT)

    def test_method_fields_keep_upstream_expressions_driven(self):
        source = (self.root / MODEL).read_text().replace('actuator: '+VENDOR+'FHA25C', 'actuator: inputs.factory', 1)
        controls = configuration_parameters(source, self.model, self.catalog)
        joints = next(p for p in controls if p['name'] == 'joints')
        self.assertIn('actuator', joints['driven_fields'][0])
        self.assertNotIn('actuator', joints['driven_fields'][1])
        choices = next(f for f in joints['fields'] if f['name'] == 'actuator')['choices']
        self.assertTrue({VENDOR + name for name in ['FHA17C', 'FHA25C', 'FHA14CMini']} <= {c['value'] for c in choices})

    def test_optional_method_override_preserves_preset_and_rejects_multiple_classes(self):
        source = '''MT ModularIndustrialRobot {
          descriptor { usage Template; }
          methodSignature {
            input List<URJointSettings> joints source configuration.joints;
            output List<URJointSettings> result source algorithm.result;
          }
          configuration { parameter List<URJointSettings> joints default [
            {name: "joint_01", angle: 20 deg, lengthScale: 1, offsetScale: 1,
             actuator: [], link: Geometry.Robotics.Links.StraightHollowLink}
          ]; }
          algorithm { let List<URJointSettings> result = inputs.joints; }
          annotation {
            parameterChoices joints.actuator implements Geometry.Robotics.Interfaces.RotaryActuatorConstructor;
          }
        }'''
        workspace = authored_workspace(self.root, MODEL, source)
        self.assertFalse(workspace.get('evaluation_error'))
        controls = workspace['configuration_parameters'][0]
        choices = next(f['choices'] for f in controls['fields'] if f['name'] == 'actuator')
        self.assertEqual(choices[0], {'value': '[]', 'label': 'Use model preset'})
        selected = '[' + VENDOR + 'FHA17C]'
        changed = edit_configuration(self.root, dict(source_path=MODEL, source=source,
                                     parameter='joints', path=[0, 'actuator'], expression=selected))
        self.assertEqual(ports(changed)['result'][0]['actuator'], [VENDOR + 'FHA17C'])
        self.assertNotIn('actuator', changed['configuration_parameters'][0]['driven_fields'][0])
        reset = edit_configuration(self.root, dict(source_path=MODEL, source=changed['source'],
                                   parameter='joints', path=[0, 'actuator'], expression='[]'))
        self.assertEqual(reset['source'], source)
        bad = source.replace('actuator: []', 'actuator: [' + VENDOR + 'FHA17C, ' + VENDOR + 'FHA25C]')
        self.assertIn('zero or one', authored_workspace(self.root, MODEL, bad)['evaluation_error'])

    def test_zero_hole_flange_is_a_native_annulus(self):
        values = {'outerRadius': (.04, 'Length'), 'innerRadius': (.01, 'Length'),
                  'start': (0, 'Length'), 'end': (.006, 'Length'), 'holeCount': (0, 'Integer'),
                  'boltRadius': (0, 'Length'), 'holeRadius': (0, 'Length')}
        result = plain(ComputeRuntime(self.catalog).call(method_class(self.catalog, 'Geometry.Solids.DrilledFlange'),
                       {key: wrap(value, kind) for key, (value, kind) in values.items()}, 'annulus'))['solid']
        native(result)
        self.assertAlmostEqual(result['volume'], math.pi * (.04 ** 2 - .01 ** 2) * .006, places=12)

    def test_inspector_edits_round_trip_and_inactive_rows_survive(self):
        base = authored_workspace(self.root, MODEL)
        self.assertFalse(base.get('evaluation_error'))
        entry = next(i for i in base['instance_configuration'] if i['name'] == 'joint_03')
        actuator = next(f for f in entry['target']['fields'] if f['name'] == 'actuator')
        self.assertTrue(actuator['editable'])
        self.assertTrue({VENDOR + name for name in ['FHA17C', 'FHA25C', 'FHA14CMini']} <= {c['value'] for c in actuator['choices']})
        changed = edit_instance(self.root, dict(source_path=MODEL, source=base['source'], instance='joint_03',
                               operation='target', field='actuator', expression=VENDOR + 'FHA25C'))
        changed = edit_configuration(self.root, dict(source_path=MODEL, source=changed['source'],
                                     parameter='joints', path=[2, 'length'], expression='0.45 m'))
        reduced = edit_configuration(self.root, dict(source_path=MODEL, source=changed['source'],
                                     parameter='axisCount', expression='4'))
        restored = edit_configuration(self.root, dict(source_path=MODEL, source=reduced['source'],
                                      parameter='axisCount', expression='7'))
        result = ports(restored)['jointSettings']
        self.assertEqual(len(result), 7)
        for i in [0, 1, 3, 4, 5, 6]: self.assertEqual(result[i], self.joints[i])
        self.assertEqual(result[2]['actuator'], VENDOR + 'FHA25C')
        self.assertEqual(result[2]['length'], .45)
        save_source(self.root, MODEL, restored['source'], base['content_hash'])
        reopened = authored_workspace(self.root, MODEL)
        self.assertEqual(ports(reopened)['jointSettings'], result)
        self.assertEqual(reopened['source'], restored['source'])
        self.assertEqual(len(reopened['wireframe']['meshes']), 22)

    def test_bad_interfaces_driven_fields_and_invalid_dimensions_are_rejected(self):
        with self.assertRaisesRegex(ValueError, 'driven'):
            replace_value_path('[{length: inputs.length}]', [0, 'length'], '.4 m')
        # Identical ports do not implicitly implement an interface.
        vendor_path = 'Standard Library/Geometry/Robotics/Vendors/HarmonicDrive/FHA17C.mt'
        vendor = (self.root / vendor_path).read_text()
        vendor = vendor.replace('implements Geometry.Robotics.Interfaces.RotaryActuatorConstructor {\n      item source configuration.item;\n      result source algorithm.result;\n    }',
                                'input Length item source configuration.item;\n    output RotaryActuator result source algorithm.result;')
        catalog = compile_catalog(self.root, source_overrides={vendor_path: vendor})
        self.assertFalse(catalog['problems'])
        with self.assertRaisesRegex(ValueError, 'must explicitly implement'):
            ComputeRuntime(catalog).call(method_class(catalog, 'ModularIndustrialRobot.ModularIndustrialRobot'), {}, 'invalid')
        for count in [3, 8]:
            with self.assertRaisesRegex(ValueError, 'domain'):
                ComputeRuntime(self.catalog).call(self.model, {'axisCount': wrap(count, 'Integer')}, 'invalid')
        with self.assertRaisesRegex(ValueError, 'check'):
            self.robot(length=.08)


if __name__ == '__main__': unittest.main()
