"""Bring a robot description in as an MT model file: URDF, and MuJoCo's MJCF.

The Robotics workspace reads a robot from an MT model (`model.py`): its joints are the turns and slides the model binds to parameters.
`to_mt` writes such a model from a description file, so a robot that comes as a URDF can be planned, checked and exported like one drawn
here. `save` puts it in the library.

What the model holds, in the pattern of the robots in User Library/Robotics (Motion reads its joints from the steps, with no nudging):
- every link's shapes as solids in the base frame, where the file draws them with every joint at zero: boxes, cylinders and spheres;
- one Angle or Length parameter per moving joint, with the file's stops (degrees, metres). Its value is the file's joint value;
- for each solid, one step per joint that carries it, the joint nearest the solid first: a RotateSolid about the joint's axis line for a
  hinge, a SliderJoint along the axis for a slider. Solids of the base link have none;
- each solid states its share of its link's mass (the property Mass), so the robot weighs what the file says.

A URDF is read with the standard library's XML reader. An MJCF is read by MuJoCo itself (it knows the defaults, classes and angle units of
its own format), after the shapes that need a file are swapped for stand-ins.

Limits:
- mesh files do not come with the text. A link whose shape is a mesh is drawn from its collision boxes, cylinders and spheres when it has
  some, else as a box with the mass and inertia the file gives it, else as a small box. `notes` says how many links of each;
- a link on a fixed joint becomes part of the link it is fixed to; its own frame (a tool or camera frame) is not kept;
- floating, planar, ball and free joints are held fixed; a joint that follows another (mimic) gets a parameter of its own;
- a hinge turns 360 degrees each way at most (what a rotation step takes): wider stops are cut to that;
- only the mass of a link comes across: its centre of mass and inertia are then those of the drawn shapes;
- speed and force limits, damping, friction, colours, sensors, motors and anything for one simulator only are not read;
- a xacro file must be run through xacro first, and files an MJCF includes are not followed;
- a capsule is drawn as a cylinder of its full length and an ellipsoid as a box of its size.
"""
from __future__ import annotations

import math
import os
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field, replace
from pathlib import Path, PurePosixPath

import numpy as np

from mtstudio.language.mt_names import check_path_case, mt_name

KINDS = {'urdf': 'a URDF file', 'mjcf': 'a MuJoCo file'}
ROOT_TAGS = {'robot': 'urdf', 'mujoco': 'mjcf'}
FOLDER = 'User Library/Robotics/Imported'
MAX_TEXT = 20_000_000          # characters: a description is text, and a far larger one is something else
STAND_IN = 0.05                # m: the side of the box drawn for a link the file gives no size
THINNEST = 0.001               # m: the thinnest side of a box drawn from an inertia
AXIS_LENGTH = 0.1              # m: how long a joint's axis line is drawn
FULL_TURN = 2 * math.pi        # rad: the most a rotation step turns, each way
FREE_SLIDE = 1.0               # m: the travel each way given to a slider without stops
URDF_JOINTS = ('revolute', 'continuous', 'prismatic', 'fixed', 'floating', 'planar')


# ---------------------------------------------------------------- what is read from a file
@dataclass
class _Shape:
    """One solid of a link. `pose` is its 4 x 4 frame in the base frame with every joint at zero; a cylinder runs along its own z."""
    kind: str                          # 'box' (size x, y, z), 'cylinder' (radius, length), 'sphere' (radius) or 'mesh' (not drawn)
    size: tuple = ()
    pose: np.ndarray = field(default_factory=lambda: np.eye(4))
    was: str = ''                      # 'capsule' or 'ellipsoid' when the file's shape was one
    mass: float | None = None          # kg, its share of its link's mass
    name: str = ''

    def volume(self) -> float:
        if self.kind == 'box':
            return float(np.prod(self.size))
        if self.kind == 'cylinder':
            return math.pi * self.size[0] ** 2 * self.size[1]
        return 4.0 / 3.0 * math.pi * self.size[0] ** 3


@dataclass
class _Joint:
    """A hinge or a slider, in the base frame with every joint at zero. `lower` and `upper` are radians or metres; None: no stops."""
    name: str
    kind: str                          # 'hinge' or 'slide'
    point: np.ndarray
    axis: np.ndarray
    lower: float | None
    upper: float | None
    said: str                          # the file's word for it (revolute, continuous, prismatic, hinge, slide)


@dataclass
class _Link:
    name: str
    parent: int | None                 # the link it hangs on (an index into the list: parents come first)
    joint: _Joint | None               # None: fixed to its parent (the first link: to the ground)
    origin: np.ndarray                 # where its frame sits, for a stand-in box
    visuals: list = field(default_factory=list)
    collisions: list = field(default_factory=list)
    mass: float = 0.0
    inertia_box: _Shape | None = None
    shapes: list = field(default_factory=list)
    how: str = ''                      # where its shapes come from: own, collision, part, inertia, stand-in or nothing


@dataclass
class _Body:
    """The links that move as one: a link on a moving joint and the links fixed to it. The first body is the base."""
    joint: _Joint | None
    parent: int | None
    links: list = field(default_factory=list)
    parameter: str = ''

    def shapes(self) -> list:
        return [shape for link in self.links for shape in link.shapes]


@dataclass
class _Robot:
    kind: str
    name: str
    links: list
    in_file: int = 0                   # how many links the file has (an MJCF: its bodies)
    bodies: list = field(default_factory=list)
    counts: dict = field(default_factory=dict)
    notes: list = field(default_factory=list)

    def count(self, what, by=1):
        self.counts[what] = self.counts.get(what, 0) + by


# ---------------------------------------------------------------- small maths and words
def _turn(rpy) -> np.ndarray:
    """Roll, pitch and yaw in radians about the fixed x, y and z (as a URDF writes a turn): R = Rz Ry Rx."""
    r, p, y = rpy
    cr, sr, cp, sp, cy, sy = math.cos(r), math.sin(r), math.cos(p), math.sin(p), math.cos(y), math.sin(y)
    return np.array([[cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr],
                     [sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr],
                     [-sp, cp * sr, cp * cr]])


def _frame(rotation=None, at=None) -> np.ndarray:
    frame = np.eye(4)
    if rotation is not None:
        frame[:3, :3] = rotation
    if at is not None:
        frame[:3, 3] = at
    return frame


def _num(value, digits=9) -> str:
    text = f'{float(value):.{digits}f}'.rstrip('0').rstrip('.')
    return '0' if text in ('-0', '') else text


def _said(text) -> str:
    """Text from the file for inside an MT string or a one-line comment: no quote, backslash or line break."""
    return ' '.join(str(text).replace('\\', '/').replace('"', "'").split())


def _many(count, one, many=None) -> str:
    return f'{count} {one if count == 1 else (many or one + "s")}'


def _listed(names, most=8) -> str:
    names = [f"'{name}'" for name in names]
    return ', '.join(names[:most]) + (f' and {len(names) - most} more' if len(names) > most else '')


def _inertia_box(mass, pose, tensor) -> _Shape | None:
    """The box of even density with this mass and inertia (`tensor`, 3 x 3, about the centre of mass in the frame `pose`), or None when the
    numbers are not the inertia of any solid."""
    tensor = np.asarray(tensor, float)
    if not (mass > 0 and np.all(np.isfinite(tensor))):
        return None
    size = float(np.trace(tensor))
    if size <= 0:
        return None
    if np.max(np.abs(tensor - np.diag(np.diag(tensor)))) <= 1e-9 * size:      # already about its own axes: keep them as they are
        moments, axes = np.diag(tensor).copy(), np.eye(3)
    else:
        moments, axes = np.linalg.eigh((tensor + tensor.T) / 2)
        if np.linalg.det(axes) < 0:
            axes[:, 2] = -axes[:, 2]
    squares = 6.0 * (moments.sum() - 2.0 * moments) / mass      # a box: Ix = m (y2 + z2) / 12, so x2 = 6 (Iy + Iz - Ix) / m
    if np.any(squares < -1e-6 * 6.0 * size / mass):
        return None
    sides = np.sqrt(np.maximum(squares, THINNEST ** 2))
    return _Shape('box', tuple(float(v) for v in sides), pose @ _frame(axes))


# ---------------------------------------------------------------- URDF
def _floats(text, count, what) -> list:
    try:
        values = [float(v) for v in str(text).split()]
    except ValueError:
        values = []
    if len(values) != count or not all(math.isfinite(v) for v in values):
        raise ValueError(f'{what} is {_many(count, "number")} (the file says "{_said(text)}").')
    return values


def _attribute(element, name, count, what, default) -> list:
    text = element.get(name) if element is not None else None
    return list(default) if text is None or not text.strip() else _floats(text, count, what)


def _above_zero(values, what) -> tuple:
    if min(values) <= 0:
        raise ValueError(f'{what} must be above zero (the file says "{" ".join(_num(v) for v in values)}").')
    return tuple(values)


def _origin(holder, what) -> np.ndarray:
    element = holder.find('origin') if holder is not None else None
    return _frame(_turn(_attribute(element, 'rpy', 3, f'{what}: origin rpy', (0, 0, 0))), _attribute(element, 'xyz', 3, f'{what}: origin xyz', (0, 0, 0)))


def _urdf_shape(holder, what) -> _Shape | None:
    """The shape of one <visual> or <collision>, in its link's frame. A mesh, or a shape this import does not know, comes back as 'mesh'."""
    geometry = holder.find('geometry')
    if geometry is None or len(geometry) == 0:
        return None
    pose, given = _origin(holder, what), geometry[0]
    if given.tag == 'box':
        return _Shape('box', _above_zero(_floats(given.get('size'), 3, f'{what}: the size of a box'), f'{what}: the size of a box'), pose)
    if given.tag in ('cylinder', 'capsule'):
        radius, length = _above_zero([_floats(given.get(key), 1, f'{what}: the {key} of a {given.tag}')[0] for key in ('radius', 'length')], f'{what}: the radius and length of a {given.tag}')
        return _Shape('cylinder', (radius, length), pose) if given.tag == 'cylinder' else _Shape('cylinder', (radius, length + 2 * radius), pose, was='capsule')
    if given.tag == 'sphere':
        return _Shape('sphere', _above_zero(_floats(given.get('radius'), 1, f'{what}: the radius of a sphere'), f'{what}: the radius of a sphere'), pose)
    return _Shape('mesh', pose=pose)


def _urdf_inertial(element, what, frame):
    """(mass, the box with that mass and inertia or None) of a link whose frame is `frame`."""
    inertial = element.find('inertial')
    if inertial is None:
        return 0.0, None
    mass = _attribute(inertial.find('mass'), 'value', 1, f'{what}: its mass', (0,))[0]
    given = inertial.find('inertia')
    if mass <= 0 or given is None:
        return max(mass, 0.0), None
    xx, xy, xz, yy, yz, zz = (_attribute(given, key, 1, f'{what}: its inertia {key}', (0,))[0] for key in ('ixx', 'ixy', 'ixz', 'iyy', 'iyz', 'izz'))
    return mass, _inertia_box(mass, frame @ _origin(inertial, f'{what}: its inertial'), [[xx, xy, xz], [xy, yy, yz], [xz, yz, zz]])


def _urdf_tree(links, joints) -> tuple:
    """(the base link, {link: the joint it hangs on}, {link: the joints that hang on it}); ValueError when the links are not one tree."""
    hangs_on, carries = {}, {name: [] for name in links}
    for joint in joints:
        for end in ('parent', 'child'):
            if joint[end] not in links:
                raise ValueError(f"Joint '{joint['name']}' names the link '{joint[end]}', which the file does not have. Its links are {_listed(links)}.")
        if joint['parent'] == joint['child']:
            raise ValueError(f"Joint '{joint['name']}' joins the link '{joint['child']}' to itself: give it two different links.")
        if joint['child'] in hangs_on:
            raise ValueError(f"The link '{joint['child']}' hangs on two joints ('{hangs_on[joint['child']]['name']}' and '{joint['name']}'). Each link has one parent "
                             'here, so links that close a loop cannot be brought in: take one of the two joints out.')
        hangs_on[joint['child']] = joint
        carries[joint['parent']].append(joint)
    bases = [name for name in links if name not in hangs_on]
    if not bases:
        raise ValueError(f'The links form a loop ({_listed(links, 5)}): none of them is the base. Take out the joint that closes the loop.')
    if len(bases) > 1:
        raise ValueError(f'The file holds {len(bases)} robots that are not joined: the links {_listed(bases)} hang on nothing. Join them with a joint '
                         '(a fixed one will do), so one base is left.')
    reached, queue = {bases[0]}, [bases[0]]
    while queue:
        for joint in carries[queue.pop()]:
            reached.add(joint['child'])
            queue.append(joint['child'])
    loose = [name for name in links if name not in reached]
    if loose:
        raise ValueError(f'The links {_listed(loose, 5)} form a loop that does not reach the base link \'{bases[0]}\'. Take out the joint that closes the loop.')
    return bases[0], hangs_on, carries


def _read_urdf(root) -> _Robot:
    robot = _Robot('urdf', (root.get('name') or '').strip(), [])
    links = {}
    for element in root.findall('link'):
        name = (element.get('name') or '').strip()
        if not name:
            raise ValueError('A link has no name: give every <link> a name, as the joints find their links by it.')
        if name in links:
            raise ValueError(f"Two links are called '{name}': give each its own name, as the joints find their links by it.")
        links[name] = element
    if not links:
        raise ValueError('The file has no links: a robot is at least one <link>.')
    joints, seen = [], set()
    for number, element in enumerate(root.findall('joint'), 1):
        name = (element.get('name') or '').strip() or f'joint_{number}'
        if name in seen:
            raise ValueError(f"Two joints are called '{name}': give each its own name.")
        seen.add(name)
        kind = (element.get('type') or '').strip()
        if kind not in URDF_JOINTS:
            raise ValueError(f"Joint '{name}' is of the type '{_said(kind)}': a URDF joint is one of {', '.join(URDF_JOINTS)}.")
        ends = {}
        for end in ('parent', 'child'):
            given = element.find(end)
            ends[end] = (given.get('link') or '').strip() if given is not None else ''
            if not ends[end]:
                raise ValueError(f"Joint '{name}' does not say its {end} link: add <{end} link=\"...\"/>.")
        joints.append({'name': name, 'kind': kind, 'element': element, **ends})
    base, hangs_on, carries = _urdf_tree(links, joints)
    order, frames, queue = [], {base: np.eye(4)}, [base]
    while queue:      # the base first, then each link after the one it hangs on, in the order the file gives the joints
        name = queue.pop(0)
        order.append(name)
        for joint in carries[name]:
            frames[joint['child']] = frames[name] @ _origin(joint['element'], f"Joint '{joint['name']}'")
            queue.append(joint['child'])
    index = {name: n for n, name in enumerate(order)}
    for name in order:
        element, frame, joint = links[name], frames[name], hangs_on.get(name)
        link = _Link(name, index[joint['parent']] if joint else None, _urdf_joint(robot, joint, frame) if joint else None, frame[:3, 3].copy())
        for tag, kept in (('visual', link.visuals), ('collision', link.collisions)):
            for holder in element.findall(tag):
                shape = _urdf_shape(holder, f"Link '{name}'")
                if shape is not None:
                    kept.append(replace(shape, pose=frame @ shape.pose))
        link.mass, link.inertia_box = _urdf_inertial(element, f"Link '{name}'", frame)
        robot.links.append(link)
    robot.in_file = len(robot.links)
    return robot


def _urdf_joint(robot, joint, frame) -> _Joint | None:
    """The joint a link hangs on, with the link's frame at zero. None for a fixed joint, and for a kind that is held fixed here."""
    name, kind, element = joint['name'], joint['kind'], joint['element']
    if kind == 'fixed':
        robot.count('fixed')
        return None
    if kind in ('floating', 'planar'):
        robot.count('held ' + kind)
        return None
    given = _attribute(element.find('axis'), 'xyz', 3, f"Joint '{name}': its axis", (1, 0, 0))
    length = math.sqrt(sum(v * v for v in given))
    if length < 1e-9:
        raise ValueError(f"Joint '{name}' has the axis 0 0 0: give it the direction it turns about or slides along.")
    lower = upper = None
    if kind == 'continuous':
        robot.count('continuous')
    else:
        limit = element.find('limit')
        low, high = (_attribute(limit, key, 1, f"Joint '{name}': its {key} limit", (0,))[0] for key in ('lower', 'upper'))
        if high > low:
            lower, upper = low, high
        else:
            robot.count('no stops')
    if element.find('mimic') is not None:
        robot.count('mimic')
    return _Joint(name, 'slide' if kind == 'prismatic' else 'hinge', frame[:3, 3].copy(), frame[:3, :3] @ (np.asarray(given, float) / length), lower, upper, kind)


# ---------------------------------------------------------------- MJCF
def _read_mjcf(text) -> _Robot:
    """MuJoCo reads its own format: the file is compiled with every shape that needs a file swapped for a marked stand-in, and the links,
    joints and shapes are taken from the compiled model, where they stand in the reference pose."""
    try:
        import mujoco
    except ImportError:
        raise ValueError('A MuJoCo file is read by MuJoCo itself: run  pip install mujoco  in the Studio environment, then restart the Studio. A URDF needs nothing.') from None
    kinds = mujoco.mjtGeom
    try:
        spec = mujoco.MjSpec.from_string(text)
    except Exception as error:      # MuJoCo names the element and the line
        raise ValueError(_mujoco_said(error, 'MuJoCo cannot read this file')) from None
    taken = {item.name for group in (spec.bodies, spec.joints, spec.geoms) for item in group if item.name}

    def named(item, lead):
        number = 0
        while not item.name:      # the file leaves it unnamed: it is found again by name after the build
            number += 1
            if f'{lead}_{number}' not in taken:
                item.name = f'{lead}_{number}'
                taken.add(item.name)
        return item.name

    from_file, own_inertia = set(), set()
    for body in spec.bodies:
        if named(body, 'body') and body.explicitinertial:
            own_inertia.add(body.name)
    for joint in spec.joints:
        named(joint, 'joint')
    for geom in spec.geoms:
        geom.material = ''
        if geom.type in (kinds.mjGEOM_MESH, kinds.mjGEOM_SDF, kinds.mjGEOM_HFIELD):      # its file is not here: a box stands in, and is not drawn
            geom.type, geom.meshname, geom.hfieldname = kinds.mjGEOM_BOX, '', ''
            geom.size = [STAND_IN / 2] * 3
            from_file.add(named(geom, 'geom'))
    for site in spec.sites:
        site.material = ''
    for tendon in spec.tendons:
        tendon.material = ''
    for group in (spec.skins, spec.flexes, spec.meshes, spec.hfields, spec.materials, spec.textures):      # everything that reads a file
        for item in list(group):
            spec.delete(item)
    try:
        model = spec.compile()
    except Exception as error:
        raise ValueError(_mujoco_said(error, 'MuJoCo cannot build this file')) from None
    data = mujoco.MjData(model)
    mujoco.mj_kinematics(model, data)
    mujoco.mj_comPos(model, data)
    robot = _Robot('mjcf', (spec.modelname or '').strip(), [], in_file=model.nbody - 1)
    if robot.name == 'MuJoCo Model':      # MuJoCo's own name for a file that gives none
        robot.name = ''
    geoms = {}
    for gid in range(model.ngeom):
        geoms.setdefault(int(model.geom_bodyid[gid]), []).append(gid)
    last = {}      # body id -> the link that holds its shapes
    for bid in range(model.nbody):
        name = model.body(bid).name or 'world'
        parent = None if bid == 0 else last[int(model.body_parentid[bid])]
        moving = []
        for jid in range(int(model.body_jntadr[bid]), int(model.body_jntadr[bid]) + int(model.body_jntnum[bid])):
            kind = int(model.jnt_type[jid])
            if kind not in (int(mujoco.mjtJoint.mjJNT_HINGE), int(mujoco.mjtJoint.mjJNT_SLIDE)):
                robot.count('held free' if kind == int(mujoco.mjtJoint.mjJNT_FREE) else 'held ball')
                continue
            lower = upper = None
            zero = float(model.qpos0[model.jnt_qposadr[jid]])
            if model.jnt_limited[jid] and model.jnt_range[jid][1] > model.jnt_range[jid][0]:
                lower, upper = (float(v) - zero for v in model.jnt_range[jid])
            else:
                robot.count('no stops')
            if abs(zero) > 1e-12:
                robot.count('reference')
            slide = kind == int(mujoco.mjtJoint.mjJNT_SLIDE)
            moving.append(_Joint(model.joint(jid).name, 'slide' if slide else 'hinge', data.xanchor[jid].copy(), data.xaxis[jid].copy(), lower, upper, 'slide' if slide else 'hinge'))
        for joint in moving[:-1]:      # several joints on one body: each but the last carries an empty link
            robot.links.append(_Link(f'{name}_{joint.name}', parent, joint, joint.point.copy()))
            parent = len(robot.links) - 1
        link = _Link(name, parent, moving[-1] if moving else None, data.xpos[bid].copy())
        if bid and not moving:
            robot.count('fixed')
        stood_in = False
        seen_only = [gid for gid in geoms.get(bid, []) if not model.geom_contype[gid] and not model.geom_conaffinity[gid]]
        for gid in geoms.get(bid, []):
            pose = _frame(data.geom_xmat[gid].reshape(3, 3), data.geom_xpos[gid])
            kind, size = int(model.geom_type[gid]), [float(v) for v in model.geom_size[gid]]
            if model.geom(gid).name in from_file:
                shape, stood_in = _Shape('mesh', pose=pose), True
            elif kind == int(kinds.mjGEOM_BOX):
                shape = _Shape('box', (2 * size[0], 2 * size[1], 2 * size[2]), pose)
            elif kind == int(kinds.mjGEOM_ELLIPSOID):
                shape = _Shape('box', (2 * size[0], 2 * size[1], 2 * size[2]), pose, was='ellipsoid')
            elif kind == int(kinds.mjGEOM_CYLINDER):
                shape = _Shape('cylinder', (size[0], 2 * size[1]), pose)
            elif kind == int(kinds.mjGEOM_CAPSULE):
                shape = _Shape('cylinder', (size[0], 2 * size[1] + 2 * size[0]), pose, was='capsule')
            elif kind == int(kinds.mjGEOM_SPHERE):
                shape = _Shape('sphere', (size[0],), pose)
            else:      # a plane: the floor of the file's scene, not a part of the robot
                robot.count('plane')
                continue
            (link.visuals if not seen_only or gid in seen_only else link.collisions).append(shape)
        if bid and (name in own_inertia or (geoms.get(bid) and not stood_in)):      # a mass MuJoCo did not work out from a stand-in
            link.mass = float(model.body_mass[bid])
        if bid and name in own_inertia:
            link.inertia_box = _inertia_box(link.mass, _frame(data.ximat[bid].reshape(3, 3), data.xipos[bid]), np.diag(model.body_inertia[bid]))
        robot.links.append(link)
        last[bid] = len(robot.links) - 1
    return robot


def _mujoco_said(error, lead) -> str:
    said = ' '.join(str(error).split())
    said = re.sub(r'^(XML )?Error:\s*', '', said)
    if 'opening file' in said:
        return f'{lead}: {said}. Files it includes do not come with the text: put their contents into the one file.'
    return f'{lead}: {said}.'


# ---------------------------------------------------------------- from a file's text to the robot
def _read(text, kind=None) -> _Robot:
    if kind is not None and kind not in KINDS:
        raise ValueError(f"kind is one of {', '.join(KINDS)} (got {kind!r}); leave it out and the file says which it is.")
    if not isinstance(text, str) or not text.strip():
        raise ValueError('The file is empty: give the text of a URDF or a MuJoCo file.')
    if len(text) > MAX_TEXT:
        raise ValueError(f'The file is over {MAX_TEXT // 1_000_000} million characters: a robot description is a short text. Meshes are not read, so leave them out.')
    if re.search(r'<!(DOCTYPE|ENTITY)\b', text):
        raise ValueError('The file declares a DOCTYPE or an entity, which a robot description does not need: take that line out.')
    try:
        root = ET.fromstring(text.lstrip('﻿ \t\r\n'))
    except ET.ParseError as error:
        if re.search(r'<\s*xacro:|\$\{', text):
            raise ValueError('This is a xacro file: run it through xacro first (xacro robot.urdf.xacro > robot.urdf) and bring in the result.') from None
        raise ValueError(f'This is not XML ({error}): a URDF or a MuJoCo file is XML text. Mend that line, or write the file again from where it came.') from None
    if any('xacro' in element.tag for element in root.iter() if isinstance(element.tag, str)) or re.search(r'<\s*xacro:|\$\{', text):      # a macro element or a ${value}; a finished URDF may still name the xacro namespace
        raise ValueError('This is a xacro file: run it through xacro first (xacro robot.urdf.xacro > robot.urdf) and bring in the result.')
    for element in root.iter():      # a file may put its elements in a namespace: the names are the same without it
        if isinstance(element.tag, str) and element.tag.startswith('{'):
            element.tag = element.tag.rsplit('}', 1)[1]
    found = ROOT_TAGS.get(root.tag)
    if kind == 'urdf' and found != 'urdf':
        raise ValueError(f'A URDF starts with <robot>, and this file starts with <{_said(root.tag)}>: it has no <robot> to read.')
    if kind == 'mjcf' and found != 'mjcf':
        raise ValueError(f'A MuJoCo file starts with <mujoco>, and this file starts with <{_said(root.tag)}>.')
    if found is None:
        raise ValueError(f'This file starts with <{_said(root.tag)}>: a URDF starts with <robot> and a MuJoCo file with <mujoco>. '
                         + ('An SDF is not read: export a URDF from where the robot came.' if root.tag == 'sdf' else 'Give one of those.'))
    robot = _read_urdf(root) if found == 'urdf' else _read_mjcf(text)
    _draw(robot)
    _join(robot)
    if not any(body.shapes() for body in robot.bodies):
        raise ValueError('The file has nothing to draw and no joint that moves: there is no robot to bring in.')
    return robot


def _draw(robot):
    """Choose what each link is drawn from: its own shapes, else what stands in for a mesh."""
    for link in robot.links:
        meshes = [shape for shape in link.visuals if shape.kind == 'mesh']
        solids = [shape for shape in link.visuals if shape.kind != 'mesh']
        guards = [shape for shape in link.collisions if shape.kind != 'mesh']
        any_mesh = bool(meshes) or len(guards) < len(link.collisions)
        if solids and not meshes:
            link.shapes, link.how = solids, 'own'
        elif guards:
            link.shapes, link.how = guards, 'collision'
        elif solids:
            link.shapes, link.how = solids, 'part'
        elif any_mesh and link.inertia_box is not None:
            link.shapes, link.how = [link.inertia_box], 'inertia'
        elif any_mesh:
            link.shapes, link.how = [_Shape('box', (STAND_IN,) * 3, _frame(at=link.origin))], 'stand-in'
        else:
            link.shapes, link.how = [], 'nothing'
        link.shapes = [replace(shape) for shape in link.shapes]
        for shape in link.shapes:
            if shape.was:
                robot.count(shape.was)
        robot.count(link.how)


def _join(robot):
    """The bodies: every link on a moving joint with the links fixed to it. A body that carries nothing drawn gets a small box, so its
    joint is kept (Motion finds a joint by the parts it moves). The shapes of a link share its mass by volume; the mass of a link with
    nothing drawn goes to the shapes of its body that state one, so the body weighs what the file says."""
    robot.bodies, body_of = [_Body(None, None)], {}
    for number, link in enumerate(robot.links):
        if link.joint is None:
            body_of[number] = 0 if link.parent is None else body_of[link.parent]
        else:
            robot.bodies.append(_Body(link.joint, body_of[link.parent]))
            body_of[number] = len(robot.bodies) - 1
        robot.bodies[body_of[number]].links.append(link)
    carries = [bool(body.shapes()) for body in robot.bodies]
    for number in range(len(robot.bodies) - 1, 0, -1):      # the furthest first, so one box at the end of an empty chain keeps all its joints
        body = robot.bodies[number]
        if not carries[number]:
            body.links[0].shapes.append(_Shape('box', (STAND_IN,) * 3, _frame(at=body.joint.point)))
            carries[number] = True
            robot.count('kept')
        carries[body.parent] = True
    for body in robot.bodies:
        for link in body.links:
            volume = sum(shape.volume() for shape in link.shapes)
            if link.shapes and link.mass > 0 and volume > 0:
                for shape in link.shapes:
                    shape.mass = link.mass * shape.volume() / volume
            elif link.shapes:
                robot.count('no mass')
        stated = sum(shape.mass for shape in body.shapes() if shape.mass is not None)
        loose = sum(link.mass for link in body.links if not link.shapes)
        if stated > 0 and loose > 0:
            for shape in body.shapes():
                if shape.mass is not None:
                    shape.mass *= 1 + loose / stated


# ---------------------------------------------------------------- writing the MT model
class _Names:
    """Names for the steps and parameters of one model: each given out once."""

    def __init__(self):
        self.taken = set()

    def new(self, wanted) -> str:
        name, number = wanted, 1
        while name in self.taken:
            number += 1
            name = f'{wanted}_{number}'
        self.taken.add(name)
        return name


def _stops(robot, joint) -> tuple:
    """(lower, upper, where it is drawn) of a joint's parameter, in degrees or metres."""
    lower, upper = joint.lower, joint.upper
    if joint.kind == 'hinge':
        if lower is not None and (lower < -FULL_TURN - 1e-9 or upper > FULL_TURN + 1e-9):
            lower, upper = max(lower, -FULL_TURN), min(upper, FULL_TURN)
            robot.count('cut')
        if lower is None or upper <= lower:
            lower, upper = -FULL_TURN, FULL_TURN
        lower, upper = (round(math.degrees(v), 4) for v in (lower, upper))      # a ten-thousandth of a degree: the file's 3.141593 is 180 deg
    elif lower is None:
        lower, upper = -FREE_SLIDE, FREE_SLIDE
    return lower, upper, min(max(0.0, lower), upper)


def _turned(shape) -> bool:
    return shape.kind == 'box' and _aligned(shape.pose[:3, :3]) is None


def _aligned(rotation):
    """Which model axis each of a box's own axes lies along, or None when the box is turned out of the model's axes."""
    along = [int(np.argmax(np.abs(rotation[:, k]))) for k in range(3)]
    if sorted(along) != [0, 1, 2] or any(abs(abs(rotation[along[k], k]) - 1.0) > 1e-9 for k in range(3)):
        return None
    return along


class _Writer:
    def __init__(self):
        self.names, self.lines, self.origin = _Names(), [], None

    def module(self, class_path, name, *bindings):
        self.lines.append(f'    module {class_path} {name};')
        for row in bindings:
            self.lines.append('    ' + ' '.join(f'{name}.{port} = {value};' for port, value in row))

    def comment(self, text):
        self.lines.append(f'    // {_said(text)}')

    def point(self, name, xyz) -> str:
        name = self.names.new(name)
        self.module('Geometry.Points.PointXYZ', name, [(axis, f'{_num(value)} m') for axis, value in zip('xyz', xyz)])
        return name

    def line(self, name, start, end) -> str:
        first, second = self.point(f'{name}_from', start), self.point(f'{name}_to', end)
        name = self.names.new(name)
        self.module('Geometry.Curves.TwoPointLine', name, [('startPoint', f'{first}.point'), ('endPoint', f'{second}.point')])
        return name

    def shape(self, shape, name, placed) -> str:
        """The steps that draw one shape where it stands with every joint at zero: the step `name`, and for a box turned out of the model's
        axes (`_turned`) the step `placed` that carries it there from the origin. Returns the step that holds the solid."""
        centre, rotation = shape.pose[:3, 3], shape.pose[:3, :3]
        if shape.kind == 'sphere':
            at = self.point(f'{name}_centre', centre)
            self.module('Geometry.Solids.Sphere', name, [('center', f'{at}.point'), ('radius', f'{_num(shape.size[0])} m')])
            return name
        if shape.kind == 'cylinder':
            half = rotation[:, 2] * shape.size[1] / 2
            axis = self.line(f'{name}_axis', centre - half, centre + half)
            self.module('Geometry.Solids.Cylinder', name, [('axis', f'{axis}.line'), ('radius', f'{_num(shape.size[0])} m')])
            return name
        along = _aligned(rotation)
        sizes = shape.size if along is None else [shape.size[along.index(k)] for k in range(3)]
        if along is None and self.origin is None:
            self.origin = self.point('model_origin', (0, 0, 0))
        at = self.origin if along is None else self.point(f'{name}_centre', centre)
        self.module('Geometry.Solids.Box', name, [('corner', f'{at}.point'), ('anchor', '"centre"')], [(f'size{axis}', f'{_num(value)} m') for axis, value in zip('XYZ', sizes)])
        if along is not None:
            return name
        self.module('Geometry.Operations.PlaceByMatrix', placed, [('solid', f'{name}.solid')],
                    *([(f'm{row + 1}{column + 1}', _num(rotation[row, column])) for column in range(3)] for row in range(3)),
                    [(f'd{axis}', f'{_num(value)} m') for axis, value in zip('xyz', centre)])
        return placed


def _summary(robot, name, moving) -> str:
    source = f'{_said(robot.name)}, ' if robot.name and _said(robot.name) != name else ''
    return (f'{source}brought in from {KINDS[robot.kind]}: {_many(robot.in_file, "link")} and {_many(moving, "moving joint")}. Each joint is a parameter with the '
            "file's stops and zero; the solids stand where the file draws them at zero. A link whose shape was a mesh file is drawn as a stand-in. "
            'Redraw the solids as you like: a joint is the rotation or slide steps bound to its parameter.')


def _notes(robot, changed) -> list:
    """What a person should know about this import, one plain sentence each."""
    counts, notes = robot.counts, []

    def note(what, one, many):
        if counts.get(what):
            notes.append((one if counts[what] == 1 else many).format(n=counts[what]))

    note('collision', '1 link is drawn from its collision shapes: its own shape is a mesh file, which does not come with the text, or it has none.',
         '{n} links are drawn from their collision shapes: their own shapes are mesh files, which do not come with the text, or they have none.')
    note('inertia', '1 link is drawn as a box with the mass and inertia the file gives it: its shape is a mesh file, which does not come with the text.',
         '{n} links are drawn as boxes with the mass and inertia the file gives them: their shapes are mesh files, which do not come with the text.')
    note('stand-in', f'1 link is drawn as a small box ({_num(STAND_IN * 1000)} mm): its shape is a mesh file, which does not come with the text, and the file gives no size for it.',
         f'{{n}} links are drawn as small boxes ({_num(STAND_IN * 1000)} mm): their shapes are mesh files, which do not come with the text, and the file gives no size for them.')
    note('part', '1 link lacks some of its shapes: they are mesh files, which do not come with the text.',
         '{n} links lack some of their shapes: they are mesh files, which do not come with the text.')
    note('kept', f'1 joint carries nothing that is drawn: it gets a small box ({_num(STAND_IN * 1000)} mm), so the joint is kept.',
         f'{{n}} joints carry nothing that is drawn: each gets a small box ({_num(STAND_IN * 1000)} mm), so the joints are kept.')
    note('fixed', '1 link on a fixed joint is part of the link it is fixed to.', '{n} links on fixed joints are part of the links they are fixed to.')
    note('continuous', '1 joint turns without stops in the file: here it turns from -360 to 360 deg.', '{n} joints turn without stops in the file: here they turn from -360 to 360 deg.')
    note('no stops', f'1 joint has no stops in the file: a hinge gets -360 to 360 deg and a slider {_num(-FREE_SLIDE)} to {_num(FREE_SLIDE)} m.',
         f'{{n}} joints have no stops in the file: a hinge gets -360 to 360 deg and a slider {_num(-FREE_SLIDE)} to {_num(FREE_SLIDE)} m.')
    note('cut', '1 joint turns further than 360 deg in the file: its stops are cut to what a rotation step takes.',
         '{n} joints turn further than 360 deg in the file: their stops are cut to what a rotation step takes.')
    note('mimic', '1 joint follows another joint in the file (mimic): here it has a parameter of its own.', '{n} joints follow another joint in the file (mimic): here each has a parameter of its own.')
    held = {what[5:]: count for what, count in counts.items() if what.startswith('held ') and count}
    if held:
        total = sum(held.values())
        notes.append(f"{_many(total, 'joint')} ({', '.join(sorted(held))}) {'is' if total == 1 else 'are'} held fixed: the workspace moves hinges and sliders.")
    note('reference', '1 joint has a reference value in the file: here its zero is the pose the file draws.', '{n} joints have a reference value in the file: here their zero is the pose the file draws.')
    note('capsule', '1 capsule is drawn as a cylinder of its full length.', '{n} capsules are drawn as cylinders of their full length.')
    note('ellipsoid', '1 ellipsoid is drawn as a box of its size.', '{n} ellipsoids are drawn as boxes of their size.')
    note('plane', '1 plane (a floor) is left out: add the floor to the cell.', '{n} planes (floors) are left out: add the floor to the cell.')
    note('no mass', '1 link has no mass in the file: it is weighed as water until its solids get a material.', '{n} links have no mass in the file: they are weighed as water until their solids get a material.')
    for joint, value, unit in robot.counts.get('off zero', []):
        notes.append(f"The stops of joint '{_said(joint)}' leave out zero: the model is drawn with it at {_num(value, 6)} {unit}.")
    if changed:
        shown = ', '.join(f"'{_said(old)}' is {new}" for old, new in changed[:3])
        notes.append(f"{_many(len(changed), 'name was', 'names were')} changed to fit MT: {shown}{' and so on' if len(changed) > 3 else ''}.")
    return notes


def _written(robot, name) -> dict:
    """The MT text of a read robot under the model name `name`, with what `to_mt` gives back."""
    robot = replace(robot, counts=dict(robot.counts))
    writer, bodies, changed = _Writer(), robot.bodies, []
    for body in bodies[1:]:
        body.parameter = writer.names.new(mt_name(body.joint.name, style='keep', prefix='joint_', max_len=48))
        if body.parameter != body.joint.name:
            changed.append((body.joint.name, body.parameter))
    for body in bodies:
        for link in body.links:
            wanted = mt_name(link.name, style='keep', prefix='link_', max_len=48)
            for number, shape in enumerate(link.shapes):
                shape.name = writer.names.new(wanted if number == 0 else f'{wanted}_{number + 1}')
            if link.shapes and link.shapes[0].name != link.name:
                changed.append((link.name, link.shapes[0].name))
    parameters, off_zero = [], []
    for body in bodies[1:]:
        joint = body.joint
        lower, upper, drawn = _stops(robot, joint)
        kind, unit = ('Angle', 'deg') if joint.kind == 'hinge' else ('Length', 'm')
        if drawn != 0:
            off_zero.append((joint.name, drawn, unit))
        parameters.append(f'    parameter {kind} {body.parameter} domain [{_num(lower, 6)} {unit},{_num(upper, 6)} {unit}] default {_num(drawn, 6)} {unit};   // {_said(joint.said)} joint {_said(joint.name)}')
    robot.counts['off zero'] = off_zero
    axes = {}
    if len(bodies) > 1:
        writer.comment('Where each joint turns or slides, with every joint at zero.')
    for number, body in enumerate(bodies[1:], 1):
        if body.joint.kind == 'hinge':
            axes[number] = writer.line(f'{body.parameter}_axis', body.joint.point, body.joint.point + body.joint.axis * AXIS_LENGTH)
        else:
            axes[number] = writer.point(f'{body.parameter}_at', body.joint.point)
    outputs = []
    for number, body in enumerate(bodies):
        chain, at = [], number
        while bodies[at].joint is not None:      # the joints that carry this body: its own first, the one on the base last
            chain.append(at)
            at = bodies[at].parent
        for link in body.links:
            if not link.shapes:
                continue
            writer.comment(f"Link {link.name}" + (': on the base.' if not chain else f": carried by {', '.join(bodies[k].parameter for k in chain)}."))
            for shape in link.shapes:
                # the steps one solid goes through: drawn, carried to its place, weighed, then moved by each joint. The last has the solid's name.
                stages = ['shape'] + ['placed'] * _turned(shape) + ['weighed'] * (shape.mass is not None) + [f'on_{bodies[k].parameter}' for k in chain]
                steps = [writer.names.new(f'{shape.name}_{stage}') for stage in stages[:-1]] + [shape.name]
                made = writer.shape(shape, steps[0], steps[1] if _turned(shape) else None)
                if shape.mass is not None:
                    step = steps[1 + _turned(shape)]
                    writer.module('Geometry.Operations.SetProperty', step, [('solid', f'{made}.solid'), ('name', '"Mass"'), ('value', f'"{shape.mass:.6g} kg"')])
                    made = step
                for k, step in zip(chain, steps[len(steps) - len(chain):]):
                    joint, parameter = bodies[k].joint, bodies[k].parameter
                    if joint.kind == 'hinge':
                        writer.module('Geometry.Operations.RotateSolid', step, [('solid', f'{made}.solid'), ('axis', f'{axes[k]}.line'), ('angle', f'inputs.{parameter}')])
                    else:
                        way = [_num(v) for v in joint.axis]
                        writer.module('Geometry.Joints.SliderJoint', step, [('solid', f'{made}.solid'), ('fromPoint', f'{axes[k]}.point'), ('toPoint', f'{axes[k]}.point')],
                                      [(f'{side}N{axis}', value) for side in ('from', 'to') for axis, value in zip('xyz', way)], [('offset', f'inputs.{parameter}')])
                    made = step
                outputs.append(f'    output Solid {shape.name} source steps.{shape.name}.solid;')
    moving = len(bodies) - 1
    text = '\n'.join([f'MT {name} {{', '  descriptor { version "0.1"; usage Instance; }', f'  about {{ summary "{_summary(robot, name, moving)}"; }}',
                      '  outputs {', *outputs, '  }', '  parameters {',
                      *(["    // The file's joints: a hinge in degrees, a slider in metres. Zero is the pose the file draws."] if parameters else []), *parameters, '  }',
                      '  steps {', *writer.lines, '  }', '}', ''])
    from mtstudio.language.mt_written import check_source
    check_source(text, f'{name}.mt')
    return {'mt': text, 'name': name, 'links': robot.in_file, 'joints': moving, 'notes': _notes(robot, changed),
            'joint_names': {body.joint.name: body.parameter for body in bodies[1:]}}


def _model_name(name, robot, fallback=None) -> str:
    """The model's name: the one asked for, else the robot's name in the file, else `fallback` (the file's own name), else Robot."""
    wanted = name if name and str(name).strip() else (robot.name or (fallback or '').strip() or 'Robot')
    return mt_name(wanted, style='pascal', prefix='Robot', max_len=40)


# ---------------------------------------------------------------- the two calls
def to_mt(text: str, name: str | None = None, kind: str | None = None) -> dict:
    """The MT model of a robot description: {'mt': the MT file text, 'name': the model's name, 'links': how many links the file has,
    'joints': how many joints move here, 'notes': [plain sentences on what was changed or stood in for], 'joint_names': {the file's joint:
    the MT parameter}}. `name` names the model (else the file's own robot name); `kind` is 'urdf' or 'mjcf' (else the file says which).
    ValueError with a plain reason when the file cannot be read."""
    robot = _read(text, kind)
    return _written(robot, _model_name(name, robot))


def save(root, text: str, name: str | None = None, kind: str | None = None, folder: str = FOLDER, fallback: str | None = None) -> dict:
    """Write the MT model of a robot description into the library at `root`, in `folder` (inside the User Library). It never writes over a
    file: when the name is taken (by a file there, or by any class of the library) the model gets the next free one (Arm, Arm2, Arm3).
    `fallback` names it when neither `name` nor the file does. Returns what `to_mt` gives, without 'mt', and 'path': the new file,
    relative to `root`, with forward slashes."""
    from mtstudio.language.mt_written import check_written
    from mtstudio.language.path_scope import mt_files
    robot = _read(text, kind)
    root = Path(root)
    parts = PurePosixPath(str(folder or '').replace('\\', '/')).parts
    if not parts or parts[0] != 'User Library' or any(part in ('.', '..') or re.search(r'[<>:"|?*]', part) for part in parts):
        raise ValueError(f"A robot is saved inside the User Library: give a folder such as '{FOLDER}' (got {folder!r}).")
    if not (root / 'User Library').is_dir():
        raise ValueError(f'{root} is not a model library: it has no User Library folder.')
    relative = '/'.join(parts)
    check_path_case(root, relative)
    target = root / relative
    target.mkdir(parents=True, exist_ok=True)
    taken = {path.stem.casefold() for path in mt_files(root)} | {entry.rsplit('.', 1)[0].casefold() for entry in os.listdir(target)}
    base, number = _model_name(name, robot, fallback), 1
    while True:
        wanted = base if number == 1 else f'{base}{number}'
        number += 1
        if wanted.casefold() in taken:
            continue
        result, path = _written(robot, wanted), target / f'{wanted}.mt'
        try:
            with open(path, 'x', encoding='utf-8', newline='\n') as handle:      # 'x': never over a file made in the meantime
                handle.write(result['mt'])
        except FileExistsError:
            continue
        break
    try:
        check_written([path], root)
    except ValueError:
        path.unlink(missing_ok=True)
        raise
    return {**{key: value for key, value in result.items() if key != 'mt'}, 'path': path.relative_to(root).as_posix()}
