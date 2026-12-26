"""A robot description from the model: URDF, MJCF and SDF files, and a ROS 2 package with what MoveIt 2 needs.

The description is read from the same robot the workspace works on (`model.Robot`): its links are the bodies the joints move, its joints
are the model's own joint steps, and masses and inertias come from the parts' materials. Nothing is typed in twice.

How the frames are set, the same in every format:
- zero of every joint is the pose the model is drawn in (its parameters at their saved values); each file says which parameter value that is;
- every link's frame sits on its joint (the base link's on the model's origin) and is turned like the model's own axes, so no joint has
  a turn of its own: `origin rpy` is always 0 and a joint's axis reads the same in its link as in the model;
- a link's picture is the parts as drawn (one STL per part), its collision shape is the parts' convex pieces (the same the workspace checks).

Limits: the stops are the joints' own ranges. Speeds are the station's (`limits`), else the workspace's usual ones. A force or torque limit
is the station's when given; otherwise the largest load gravity puts on the joint over many poses, doubled, and the file says it is an estimate.

`package` zips a ROS 2 description package (URDF, meshes, a launch file to look at it) with an SRDF and the MoveIt 2 settings files.
ROS 2 is not installed with the Studio: the URDF is checked here by loading it into MuJoCo and comparing poses, the package is not built here.
"""
from __future__ import annotations

import io
import math
import re
import struct
import zipfile
from xml.sax.saxutils import escape, quoteattr

import numpy as np

from mtstudio.robotics import trajectory
from mtstudio.robotics.model import Robot, dynamic_spec, matrix_rpy, rpy_matrix

FORMATS = {'urdf': 'URDF (ROS, MoveIt, most simulators)', 'mjcf': 'MJCF (MuJoCo)', 'sdf': 'SDF (Gazebo)', 'ros2': 'ROS 2 package with MoveIt 2 settings (zip)'}
EFFORT_POSES = 400


def safe(text, lead='link') -> str:
    name = re.sub(r'[^A-Za-z0-9_]+', '_', str(text)).strip('_').lower() or lead
    return name if name[0].isalpha() else f'{lead}_{name}'


def _f(value, digits=6) -> str:
    text = f'{float(value):.{digits}f}'.rstrip('0').rstrip('.')
    return '0' if text in ('-0', '') else text


def _vec(values, digits=6) -> str:
    return ' '.join(_f(v, digits) for v in values)


def stl(vertices, triangles) -> bytes:
    """A binary STL of one mesh (metres)."""
    vertices, triangles = np.asarray(vertices, np.float32).reshape(-1, 3), np.asarray(triangles, np.int64).reshape(-1, 3)
    corners = vertices[triangles]
    normals = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    lengths = np.linalg.norm(normals, axis=1)
    normals = np.where(lengths[:, None] > 0, normals / np.maximum(lengths[:, None], 1e-30), 0).astype(np.float32)
    record = np.zeros(len(triangles), dtype=[('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')])
    record['n'], record['v'] = normals, corners
    return b'LOOM'.ljust(80, b' ') + struct.pack('<I', len(triangles)) + record.tobytes()


def hull_mesh(corners) -> tuple[np.ndarray, np.ndarray]:
    """The faces of a convex piece, wound outward."""
    from scipy.spatial import ConvexHull
    corners = np.asarray(corners, float).reshape(-1, 3)
    hull = ConvexHull(corners)
    faces = hull.simplices.copy()
    centre = corners[hull.vertices].mean(axis=0)
    a, b, c = corners[faces[:, 0]], corners[faces[:, 1]], corners[faces[:, 2]]
    inward = np.einsum('ij,ij->i', np.cross(b - a, c - a), a - centre) < 0
    faces[inward] = faces[inward][:, ::-1]
    return corners, faces


def gravity_loads(robot: Robot, poses=EFFORT_POSES, seed=3) -> dict:
    """{joint: the largest torque (N m) or force (N) gravity puts on it} over random poses inside the stops."""
    import mujoco
    data = robot.data()
    rng = np.random.default_rng(seed)
    low, high = robot.limits(robot.order)
    worst = np.zeros(len(robot.order))
    for n in range(poses):
        q = (low + high) / 2 if n == 0 else rng.uniform(low, high)
        robot.pose(data, dict(zip(robot.order, (float(v) for v in q))))
        data.qvel[:] = 0
        mujoco.mj_forward(robot.model, data)
        worst = np.maximum(worst, np.abs([data.qfrc_bias[robot.joints[name]['dadr']] for name in robot.order]))
    return {name: float(value) for name, value in zip(robot.order, worst)}


class Description:
    """The links and joints of a robot, laid out once for every format."""

    def __init__(self, robot: Robot, station: dict | None = None, name: str | None = None):
        self.robot = robot
        self.station = station or {}
        self.name = safe(name or robot.source_path.rsplit('/', 1)[-1].rsplit('.', 1)[0], 'robot')
        source = robot.source
        rows = {row['name']: row for row in source['bodies']}
        self.links, self.joints, self.files = [], [], {}
        used = set()

        def unique(text, lead):
            base, n = safe(text, lead), 1
            name = base
            while name in used:
                n += 1
                name = f'{base}_{n}'
            used.add(name)
            return name

        base_parts = list(source['base'])
        base_row = next((b for b in robot.bodies if b.get('fixed')), None)
        self.base = unique('base_link', 'link')
        self.links.append(self._link(self.base, base_parts, np.zeros(3), None, base_row['mass_kg'] if base_row else 0.0))
        speeds = self._speeds()
        efforts = self._efforts()
        self.link_of = {None: self.base}
        origin = {None: np.zeros(3)}
        for row in source['bodies']:
            if row.get('shares'):
                continue
            chain = [row] + [other for other in source['bodies'] if other.get('shares') == row['name']]
            parent = self.link_of[row['parent']]
            parent_origin = origin[row['parent']]
            for k, joint in enumerate(chain):
                last = k == len(chain) - 1
                at = np.asarray(joint['pos'], float)
                link = unique(f"{row['name'].replace('~', '_rider')}_link" if last else f"{joint['joint']}_turn", 'link')
                self.links.append(self._link(link, row['parts'], at, row, row['mass']) if last else {'name': link, 'origin': at, 'parts': [], 'mass': 0.0, 'empty': True})
                span = joint['range']
                meta = robot.joints.get(joint['joint'])
                entry = {'name': unique(joint['joint'].replace('~', '_rider'), 'joint'), 'model_name': joint['joint'], 'parent': parent, 'child': link,
                         'kind': 'revolute' if joint['type'] == 'hinge' else 'prismatic', 'xyz': at - parent_origin, 'axis': np.asarray(joint['axis'], float),
                         'lower': None if span[0] is None else min(span), 'upper': None if span[1] is None else max(span),
                         'velocity': speeds.get(joint['joint']), 'effort': efforts.get(joint['joint']), 'effort_estimated': joint['joint'] not in self.given_efforts,
                         'zero': meta['default'] if meta else None, 'unit': meta['unit'] if meta else '', 'ratio': meta['ratio'] if meta else 1.0}
                if joint.get('rider_of'):
                    entry['mimic'] = (joint['rider_of'], float(joint['coupling']))
                if entry['kind'] == 'revolute' and entry['lower'] is None:
                    entry['kind'] = 'continuous'
                self.joints.append(entry)
                parent, parent_origin = link, at
            self.link_of[row['name']] = parent
            origin[row['name']] = parent_origin
        by_model = {j['model_name']: j for j in self.joints}
        for joint in self.joints:
            if joint.get('mimic'):
                lead = by_model[joint['mimic'][0]]
                joint['mimic'] = (lead['name'], joint['mimic'][1])
                joint['velocity'] = joint['velocity'] or (lead['velocity'] or 1.0) * abs(joint['mimic'][1])
                joint['effort'] = joint['effort'] or lead['effort']
        self.tools = []
        for arm in robot.arms.values():
            tcp = ((self.station.get('arms') or {}).get(arm['name']) or {}).get('tcp') or {'xyz': [0, 0, 0], 'rpy': [0, 0, 0]}
            frame = np.asarray(arm['tool']['frame'], float).reshape(3, 3).T
            point = np.asarray(arm['tool']['point'], float) + frame @ np.asarray(tcp['xyz'], float)
            turn = frame @ rpy_matrix(tcp['rpy'])
            tip_link = self.link_of[arm['tip']]
            tip_origin = next(link['origin'] for link in self.links if link['name'] == tip_link)
            self.tools.append({'arm': arm['name'], 'link': unique(f"{arm['name']}_tool" if len(robot.arms) > 1 else 'tool0', 'link'), 'parent': tip_link,
                               'xyz': point - tip_origin, 'rpy': [math.radians(v) for v in matrix_rpy(turn)], 'joints': [by_model[name]['name'] for name in arm['joints']],
                               'gripper': [by_model[name]['name'] for name in arm['gripper']], 'tip_model': arm['tip']})

    # ------------------------------------------------------------ pieces
    def _speeds(self) -> dict:
        names = list(self.robot.order)
        speed, _ = trajectory.joint_limits(self.robot, names, self.station.get('limits') or {})
        return {name: float(value) for name, value in zip(names, speed)}

    def _efforts(self) -> dict:
        given = {}
        for name, row in (self.station.get('limits') or {}).items():
            if isinstance(row, dict) and row.get('torque'):
                given[name] = float(row['torque'])
        self.given_efforts = set(given)
        loads = gravity_loads(self.robot)
        return {name: given.get(name, max(2.0 * loads.get(name, 0.0), 1.0)) for name in self.robot.order}

    def _link(self, name, parts, at, row, mass) -> dict:
        link = {'name': name, 'origin': np.asarray(at, float), 'parts': [], 'mass': float(mass or 0.0), 'collisions': []}
        for key in parts:
            mesh = self.robot.part_mesh(key)
            part = self.robot.source['parts'].get(key)
            if part is None:
                continue
            stem = safe(f"{name}_{self.robot.label(key)}", 'part')
            while f'meshes/{stem}.stl' in self.files:
                stem += '_x'
            if mesh is not None and len(mesh[1]):
                self.files[f'meshes/{stem}.stl'] = stl(mesh[0] - link['origin'], mesh[1])
                link['parts'].append({'file': f'meshes/{stem}.stl', 'label': self.robot.label(key)})
            for n, corners in enumerate(part['pieces']):
                vertices, faces = hull_mesh(corners)
                path = f'meshes/{stem}_c{n}.stl'
                self.files[path] = stl(vertices - link['origin'], faces)
                link['collisions'].append({'file': path})
            if not part['pieces'] and part.get('box'):
                centre, half = np.asarray(part['box'][:3], float), np.asarray(part['box'][3:], float)
                link['collisions'].append({'box': (2 * half).tolist(), 'xyz': (centre - link['origin']).tolist()})
        if row is not None:
            link['centre'] = np.asarray(row['centre'], float) - link['origin']
            link['inertia'] = np.asarray(row['inertia'], float).reshape(3, 3)
        else:
            base = next((b for b in self.robot.bodies if b.get('fixed')), None) or {}
            link['centre'] = np.asarray(base.get('centre') or [0, 0, 0], float)
            link['inertia'] = np.asarray(base.get('inertia') or np.eye(3).reshape(-1) * 1e-6, float).reshape(3, 3)
        return link

    def notes(self) -> list[str]:
        out = ['Zero of every joint is the pose the model is drawn in: ' + ', '.join(f"{j['model_name']} = {_f(j['zero'], 4)} {j['unit']}".strip() for j in self.joints
                                                                               if j.get('zero') is not None and not j.get('mimic')) + '.']
        estimated = [j['name'] for j in self.joints if j.get('effort_estimated') and not j.get('mimic')]
        if estimated:
            out.append('Force and torque limits are estimates (twice the largest load gravity puts on each joint): set real ones under Robot > Limits before running a controller from this file.')
        if any(j['kind'] == 'continuous' for j in self.joints):
            out.append('Joints without stops in the model are written as continuous.')
        out += [note for note in self.robot.notes if 'material' in note]
        return out

    # ------------------------------------------------------------ URDF
    def urdf(self, mesh_prefix='meshes/') -> str:
        out = ['<?xml version="1.0"?>', f'<!-- {escape(self.name)}: written by LOOM from {escape(self.robot.source_path)}. -->']
        out += [f'<!-- {escape(note)} -->' for note in self.notes()]
        out.append(f'<robot name={quoteattr(self.name)}>')
        for link in self.links:
            out.append(f'  <link name={quoteattr(link["name"])}>')
            if not link.get('empty') and link['mass'] > 0:
                i = link['inertia']
                out += ['    <inertial>', f'      <origin xyz="{_vec(link["centre"])}" rpy="0 0 0"/>', f'      <mass value="{_f(link["mass"], 6)}"/>',
                        f'      <inertia ixx="{_f(i[0, 0], 9)}" ixy="{_f(i[0, 1], 9)}" ixz="{_f(i[0, 2], 9)}" iyy="{_f(i[1, 1], 9)}" iyz="{_f(i[1, 2], 9)}" izz="{_f(i[2, 2], 9)}"/>',
                        '    </inertial>']
            for part in link.get('parts', []):
                out += ['    <visual>', '      <origin xyz="0 0 0" rpy="0 0 0"/>',
                        f'      <geometry><mesh filename={quoteattr(mesh_prefix + part["file"].split("/", 1)[1])}/></geometry>', '    </visual>']
            for shape in link.get('collisions', []):
                if 'file' in shape:
                    out += ['    <collision>', '      <origin xyz="0 0 0" rpy="0 0 0"/>',
                            f'      <geometry><mesh filename={quoteattr(mesh_prefix + shape["file"].split("/", 1)[1])}/></geometry>', '    </collision>']
                else:
                    out += ['    <collision>', f'      <origin xyz="{_vec(shape["xyz"])}" rpy="0 0 0"/>', f'      <geometry><box size="{_vec(shape["box"])}"/></geometry>', '    </collision>']
            out.append('  </link>')
        for joint in self.joints:
            out += [f'  <joint name={quoteattr(joint["name"])} type="{joint["kind"]}">', f'    <parent link={quoteattr(joint["parent"])}/>', f'    <child link={quoteattr(joint["child"])}/>',
                    f'    <origin xyz="{_vec(joint["xyz"])}" rpy="0 0 0"/>', f'    <axis xyz="{_vec(joint["axis"], 8)}"/>']
            limit = f'effort="{_f(joint["effort"] or 1.0, 3)}" velocity="{_f(joint["velocity"] or 1.0, 5)}"'
            if joint['kind'] != 'continuous' and joint['lower'] is not None:
                limit = f'lower="{_f(joint["lower"], 6)}" upper="{_f(joint["upper"], 6)}" ' + limit
            elif joint['kind'] == 'prismatic':
                limit = 'lower="-1" upper="1" ' + limit
            out.append(f'    <limit {limit}/>')
            if joint.get('mimic'):
                out.append(f'    <mimic joint={quoteattr(joint["mimic"][0])} multiplier="{_f(joint["mimic"][1], 8)}" offset="0"/>')
            out.append('  </joint>')
        for tool in self.tools:
            out += [f'  <link name={quoteattr(tool["link"])}/>', f'  <joint name={quoteattr(tool["link"] + "_fixed")} type="fixed">', f'    <parent link={quoteattr(tool["parent"])}/>',
                    f'    <child link={quoteattr(tool["link"])}/>', f'    <origin xyz="{_vec(tool["xyz"])}" rpy="{_vec(tool["rpy"], 8)}"/>', '  </joint>']
        out += ['</robot>', '']
        return '\n'.join(out)

    # ------------------------------------------------------------ SDF
    def sdf(self) -> str:
        version = '1.11' if any(j.get('mimic') for j in self.joints) else '1.9'
        out = ['<?xml version="1.0"?>', f'<!-- {escape(self.name)}: written by LOOM from {escape(self.robot.source_path)}. -->']
        out += [f'<!-- {escape(note)} -->' for note in self.notes()]
        out += [f'<sdf version="{version}">', f'  <model name={quoteattr(self.name)}>', '    <joint name="fixed_to_world" type="fixed">', '      <parent>world</parent>',
                f'      <child>{escape(self.base)}</child>', '    </joint>']
        for link in self.links:
            out += [f'    <link name={quoteattr(link["name"])}>', f'      <pose>{_vec(link["origin"])} 0 0 0</pose>']
            if not link.get('empty') and link['mass'] > 0:
                i = link['inertia']
                out += ['      <inertial>', f'        <pose>{_vec(link["centre"])} 0 0 0</pose>', f'        <mass>{_f(link["mass"], 6)}</mass>',
                        f'        <inertia><ixx>{_f(i[0, 0], 9)}</ixx><ixy>{_f(i[0, 1], 9)}</ixy><ixz>{_f(i[0, 2], 9)}</ixz><iyy>{_f(i[1, 1], 9)}</iyy><iyz>{_f(i[1, 2], 9)}</iyz><izz>{_f(i[2, 2], 9)}</izz></inertia>',
                        '      </inertial>']
            else:
                out += ['      <inertial><mass>0.000001</mass><inertia><ixx>1e-9</ixx><iyy>1e-9</iyy><izz>1e-9</izz></inertia></inertial>']
            for n, part in enumerate(link.get('parts', [])):
                out.append(f'      <visual name="v{n}"><geometry><mesh><uri>{escape(part["file"])}</uri></mesh></geometry></visual>')
            for n, shape in enumerate(link.get('collisions', [])):
                if 'file' in shape:
                    out.append(f'      <collision name="c{n}"><geometry><mesh><uri>{escape(shape["file"])}</uri></mesh></geometry></collision>')
                else:
                    out.append(f'      <collision name="c{n}"><pose>{_vec(shape["xyz"])} 0 0 0</pose><geometry><box><size>{_vec(shape["box"])}</size></box></geometry></collision>')
            out.append('    </link>')
        for joint in self.joints:
            kind = 'revolute' if joint['kind'] in ('revolute', 'continuous') else 'prismatic'
            out += [f'    <joint name={quoteattr(joint["name"])} type="{kind}">', f'      <parent>{escape(joint["parent"])}</parent>', f'      <child>{escape(joint["child"])}</child>',
                    '      <axis>', f'        <xyz expressed_in="__model__">{_vec(joint["axis"], 8)}</xyz>', '        <limit>']
            if joint['kind'] != 'continuous' and joint['lower'] is not None:
                out += [f'          <lower>{_f(joint["lower"], 6)}</lower>', f'          <upper>{_f(joint["upper"], 6)}</upper>']
            out += [f'          <effort>{_f(joint["effort"] or 1.0, 3)}</effort>', f'          <velocity>{_f(joint["velocity"] or 1.0, 5)}</velocity>', '        </limit>']
            if joint.get('mimic'):
                out.append(f'        <mimic joint={quoteattr(joint["mimic"][0])}><multiplier>{_f(joint["mimic"][1], 8)}</multiplier><offset>0</offset><reference>0</reference></mimic>')
            out += ['      </axis>', '    </joint>']
        for tool in self.tools:
            out += [f'    <frame name={quoteattr(tool["link"])} attached_to={quoteattr(tool["parent"])}>', f'      <pose relative_to={quoteattr(tool["parent"])}>{_vec(tool["xyz"])} {_vec(tool["rpy"], 8)}</pose>', '    </frame>']
        out += ['  </model>', '</sdf>', '']
        return '\n'.join(out)

    # ------------------------------------------------------------ MJCF
    def mjcf(self) -> str:
        """MuJoCo's own file, with the meshes written inside it. Neighbouring links do not collide (MuJoCo's usual rule); other links that
        touch in the drawn pose are excluded by name, so the file stands still when it is loaded."""
        spec = dynamic_spec(self.robot.source)
        spec.modelname = self.name
        spec.compile()
        text = spec.to_xml()
        head = ''.join(f'<!-- {escape(note)} -->\n' for note in [f'{self.name}: written by LOOM from {self.robot.source_path}.', *self.notes()])
        return head + text

    # ------------------------------------------------------------ SRDF and the MoveIt settings
    def srdf(self) -> str:
        out = ['<?xml version="1.0"?>', '<!-- Written by LOOM. Collisions switched off: links joined by a joint, and links that touch in the drawn pose. -->',
               f'<robot name={quoteattr(self.name)}>']
        for tool in self.tools:
            group = safe(tool['arm'], 'arm')
            out += [f'  <group name={quoteattr(group)}>', f'    <chain base_link={quoteattr(self.base)} tip_link={quoteattr(tool["link"])}/>', '  </group>']
            zero = ''.join(f'\n    <joint name={quoteattr(name)} value="0"/>' for name in tool['joints'])
            out.append(f'  <group_state name="drawn" group={quoteattr(group)}>{zero}\n  </group_state>')
            for row in self.station.get('poses') or []:
                values = self.robot.to_q({k: v for k, v in row['values'].items() if k in self.robot.joints})
                by_model = {j['model_name']: j['name'] for j in self.joints}
                listed = ''.join(f'\n    <joint name={quoteattr(by_model[name])} value="{_f(values[name], 6)}"/>' for name in self.robot.arms[tool['arm']]['joints'] if name in values)
                if listed:
                    out.append(f'  <group_state name={quoteattr(safe(row["name"], "pose"))} group={quoteattr(group)}>{listed}\n  </group_state>')
            if tool['gripper']:
                hand = f'{group}_hand'
                out.append(f'  <group name={quoteattr(hand)}>' + ''.join(f'\n    <joint name={quoteattr(name)}/>' for name in tool['gripper']) + '\n  </group>')
                out.append(f'  <end_effector name={quoteattr(hand + "_ee")} parent_link={quoteattr(tool["link"])} group={quoteattr(hand)} parent_group={quoteattr(group)}/>')
        out.append(f'  <virtual_joint name="fixed_to_world" type="fixed" parent_frame="world" child_link={quoteattr(self.base)}/>')
        for a, b, reason in self.collision_pairs():
            out.append(f'  <disable_collisions link1={quoteattr(a)} link2={quoteattr(b)} reason="{reason}"/>')
        out += ['</robot>', '']
        return '\n'.join(out)

    def collision_pairs(self) -> list[tuple[str, str, str]]:
        """Link pairs a planner need not check: joined by a joint ('Adjacent'), or touching in the drawn pose ('Default')."""
        out, seen = [], set()
        for joint in self.joints:
            pair = tuple(sorted((joint['parent'], joint['child'])))
            if pair not in seen:
                seen.add(pair)
                out.append((*pair, 'Adjacent'))
        body_link = {'world': self.base, **{name: link for name, link in self.link_of.items() if name}}
        geom_body = {name: self.robot.geom_body[gid] for gid, name in self.robot.geom_name.items()}
        for a, b in self.robot.source.get('touching', []):
            first, second = body_link.get(geom_body.get(a)), body_link.get(geom_body.get(b))
            if first and second and first != second:
                pair = tuple(sorted((first, second)))
                if pair not in seen:
                    seen.add(pair)
                    out.append((*pair, 'Default'))
        return out

    def moveit_files(self) -> dict:
        files, name = {}, self.name
        _, acceleration = trajectory.joint_limits(self.robot, self.robot.order, self.station.get('limits') or {})
        accel = dict(zip(self.robot.order, acceleration))
        rows = ['# Speed and acceleration limits MoveIt times its paths by. Written by LOOM.', 'default_velocity_scaling_factor: 0.1', 'default_acceleration_scaling_factor: 0.1', 'joint_limits:']
        for joint in self.joints:
            if joint.get('mimic'):
                continue
            rows += [f'  {joint["name"]}:', '    has_velocity_limits: true', f'    max_velocity: {_f(joint["velocity"] or 1.0, 5)}', '    has_acceleration_limits: true',
                     f'    max_acceleration: {_f(accel.get(joint["model_name"], 1.0), 5)}']
        files['config/joint_limits.yaml'] = '\n'.join(rows) + '\n'
        rows = ['# The solver MoveIt uses for each group. KDL works for any chain; change it for a faster one if you have it.']
        for tool in self.tools:
            rows += [f'{safe(tool["arm"], "arm")}:', '  kinematics_solver: kdl_kinematics_plugin/KDLKinematicsPlugin', '  kinematics_solver_search_resolution: 0.005', '  kinematics_solver_timeout: 0.05']
        files['config/kinematics.yaml'] = '\n'.join(rows) + '\n'
        rows = ['# ros2_control controllers: one joint trajectory controller per arm. Written by LOOM; the hardware interface is yours to add.',
                'controller_manager:', '  ros__parameters:', '    update_rate: 250', '    joint_state_broadcaster:', '      type: joint_state_broadcaster/JointStateBroadcaster']
        for tool in self.tools:
            rows += [f'    {safe(tool["arm"], "arm")}_controller:', '      type: joint_trajectory_controller/JointTrajectoryController']
        for tool in self.tools:
            rows += ['', f'{safe(tool["arm"], "arm")}_controller:', '  ros__parameters:', '    joints:'] + [f'      - {j}' for j in tool['joints']]
            rows += ['    command_interfaces:', '      - position', '    state_interfaces:', '      - position', '      - velocity']
        files['config/ros2_controllers.yaml'] = '\n'.join(rows) + '\n'
        rows = ['# The controllers MoveIt sends its paths to.', 'moveit_controller_manager: moveit_simple_controller_manager/MoveItSimpleControllerManager', 'moveit_simple_controller_manager:',
                '  controller_names:'] + [f'    - {safe(tool["arm"], "arm")}_controller' for tool in self.tools]
        for tool in self.tools:
            rows += [f'  {safe(tool["arm"], "arm")}_controller:', '    type: FollowJointTrajectory', '    action_ns: follow_joint_trajectory', '    default: true', '    joints:'] + [f'      - {j}' for j in tool['joints']]
        files['config/moveit_controllers.yaml'] = '\n'.join(rows) + '\n'
        files[f'config/{name}.srdf'] = self.srdf()
        return files

    def ros2_package(self) -> dict:
        """Every file of a ROS 2 description package, {path inside the package: text or bytes}."""
        name = f'{self.name}_description'
        files = {f'urdf/{self.name}.urdf': self.urdf(mesh_prefix=f'package://{name}/meshes/')}
        files.update(self.files)
        files.update(self.moveit_files())
        files['package.xml'] = f'''<?xml version="1.0"?>
<package format="3">
  <name>{name}</name>
  <version>0.1.0</version>
  <description>{escape(self.name)}: robot description written by LOOM from {escape(self.robot.source_path)}.</description>
  <maintainer email="you@example.com">Your name</maintainer>
  <license>Proprietary</license>
  <buildtool_depend>ament_cmake</buildtool_depend>
  <exec_depend>robot_state_publisher</exec_depend>
  <exec_depend>joint_state_publisher_gui</exec_depend>
  <exec_depend>rviz2</exec_depend>
  <export><build_type>ament_cmake</build_type></export>
</package>
'''
        files['CMakeLists.txt'] = f'''cmake_minimum_required(VERSION 3.8)
project({name})
find_package(ament_cmake REQUIRED)
install(DIRECTORY urdf meshes config launch DESTINATION share/${{PROJECT_NAME}})
ament_package()
'''
        files['launch/display.launch.py'] = f'''"""Show the robot in RViz with sliders for its joints:  ros2 launch {name} display.launch.py"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    urdf = os.path.join(get_package_share_directory('{name}'), 'urdf', '{self.name}.urdf')
    with open(urdf, encoding='utf-8') as handle:
        description = handle.read()
    return LaunchDescription([
        Node(package='robot_state_publisher', executable='robot_state_publisher', parameters=[{{'robot_description': description}}]),
        Node(package='joint_state_publisher_gui', executable='joint_state_publisher_gui'),
        Node(package='rviz2', executable='rviz2'),
    ])
'''
        notes = '\n'.join(f'- {note}' for note in self.notes())
        files['README.md'] = f'''# {name}

Written by LOOM from `{self.robot.source_path}`.

- `urdf/{self.name}.urdf`: the links, joints, masses and limits. `meshes/`: one STL per part as drawn, and the convex pieces used for collisions.
- `config/{self.name}.srdf`, `kinematics.yaml`, `joint_limits.yaml`, `ros2_controllers.yaml`, `moveit_controllers.yaml`: what MoveIt 2 reads.
- `launch/display.launch.py`: shows the robot in RViz with a slider for each joint.

Build it in a ROS 2 workspace: put this folder in `src/`, run `colcon build`, then `ros2 launch {name} display.launch.py`.

Checked before it was written: the URDF loads in MuJoCo and gives the same tool positions as the model in LOOM.
Not checked: the package was not built with colcon, as ROS 2 is not part of LOOM. Look at it in RViz before you plan with it.

{notes}
'''
        return files


def export(robot: Robot, station: dict | None, fmt: str, name: str | None = None) -> dict:
    """The files of one format: {format, label, name, files: {path: text or bytes}, zip: bytes, notes, links, joints}."""
    if fmt not in FORMATS:
        raise ValueError('format is one of ' + ', '.join(FORMATS))
    if not robot.joints:
        raise ValueError('This model has no joints to describe: bind a joint\'s angle or offset to a parameter first.')
    described = Description(robot, station, name)
    if fmt == 'urdf':
        files = {f'{described.name}.urdf': described.urdf(), **described.files}
    elif fmt == 'sdf':
        files = {'model.sdf': described.sdf(), 'model.config': f'<?xml version="1.0"?>\n<model>\n  <name>{escape(described.name)}</name>\n  <version>1.0</version>\n'
                                                               f'  <sdf version="1.9">model.sdf</sdf>\n  <description>Written by LOOM from {escape(robot.source_path)}.</description>\n</model>\n',
                 **described.files}
    elif fmt == 'mjcf':
        files = {f'{described.name}.xml': described.mjcf()}
    else:
        files = {f'{described.name}_description/{path}': body for path, body in described.ros2_package().items()}
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as archive:
        for path, body in sorted(files.items()):
            archive.writestr(path, body if isinstance(body, bytes) else body.encode('utf-8'))
    return {'format': fmt, 'label': FORMATS[fmt], 'name': described.name, 'files': files, 'zip': buffer.getvalue(), 'notes': described.notes(),
            'links': len(described.links), 'joints': len(described.joints), 'tools': [tool['link'] for tool in described.tools]}
