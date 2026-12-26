"""All the mates of an assembly as one system (2026-12-14): what each part can still do (gap audit AS-087), and where the whole linkage goes when one part of
it is dragged (user's choice 4C). linkage_drag.py shows and writes the drag.

The system is read from the last build. Its bodies are the assembly's components; the parts nothing moves stay. Every mate gives `rows`, the conditions of
the Mate set's solver (kernel/geometry_mateset.residuals) between two entities, taken where the parts stand at the end of the build:

  a mate line            what the line left on its part (named_faces.joint_asks, mate_asks), in the parts' own coordinates
  a Mate set             its picks, as the set reads them
  Constrain              what it left on its part (mates_together.asked)
  a frame joint          its axis and its place on the axis

The number in a joint (turn 30 deg) is where the joint stands now, so it is left free here and given as a `value`, with its stops. The number in a mate
(an angle or a distance of a Mate set) holds the part. A joint whose number is a formula follows another joint: it is held where it is.

A small move of a body is (v, w): its middle goes along v while it turns about w. What all the rows together leave is their null space: `freedoms` gives it
for each part, with the others free to follow and with the others held still."""
from __future__ import annotations

import hashlib
import math
import re
from pathlib import Path

RANK = 1e-6
MET = 1e-7
IDENTITY = [[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0], [0.0, 0.0, 1.0, 0.0]]
# frame joint: (what it holds of the frame: the axis line, the place on the axis, the point only, the plane), and its values: port -> turns or slides
JOINTS = {'RigidJoint': ('axis place turn', {}), 'RevoluteJoint': ('axis place', {'angle': 'turn'}), 'SliderJoint': ('axis turn', {'offset': 'slide'}),
          'CylindricalJoint': ('axis', {'angle': 'turn', 'offset': 'slide'}), 'MateSolid': ('axis', {'angle': 'turn', 'offset': 'slide'}), 'BallJoint': ('point', None),
          'PlanarJoint': ('plane', None), 'RotateJoint': ('axis place', {'angle': 'turn'}), 'ScrewJoint': ('axis screw', None)}
BY_KIND = {'rigid': 'RigidJoint', 'revolute': 'RevoluteJoint', 'slider': 'SliderJoint', 'cylindrical': 'CylindricalJoint', 'ball': 'BallJoint', 'planar': 'PlanarJoint'}
BY_PLACE = {'symmetric': 'plane', 'width': 'plane', 'profileCentre': 'axis place'}      # Constrain kinds the solver has no words for: held as they stand
AXES = ('X', 'Y', 'Z')


def _np():
    import numpy as np
    return np


# ---------------------------------------------------------------- poses
def _pose(solid):
    """The rigid moves at the top of a solid's build, as a 4 x 4 matrix: the same part in two steps differs by these."""
    from mtstudio.kernel.geometry_mate_check import _rigid_base, _rows
    np = _np()
    return np.vstack([np.array(_rows(_rigid_base(solid)[1]), float), [0, 0, 0, 1]])


def _own_pose(solid):
    from mtstudio.kernel.geometry_mate_check import _rows
    from mtstudio.kernel.named_faces import own_shape
    np = _np()
    return np.vstack([np.array(_rows(own_shape(solid)[1]), float), [0, 0, 0, 1]])


def _inverse(m):
    np = _np()
    out = np.eye(4)
    out[:3, :3] = m[:3, :3].T
    out[:3, 3] = -m[:3, :3].T @ m[:3, 3]
    return out


def _put(m, entity):
    """An entity ({kind, p, d, r ...}) moved by a 4 x 4 matrix, as numpy arrays."""
    np = _np()
    p = np.array(entity['p'], float)
    d = entity.get('d')
    return {'kind': entity['kind'], 'r': float(entity.get('r') or 0.0), 'outside': entity.get('outside'), 'outward': entity.get('outward', 1.0),
            'p': m[:3, :3] @ p + m[:3, 3], 'd': None if d is None else m[:3, :3] @ np.array(d, float)}


def rotation(w):
    from mtstudio.kernel.geometry_mateset import rotation as turned
    return turned(w)


def small_move(x, centre):
    """The 4 x 4 move of a body whose middle `centre` goes by x[:3] while it turns by the vector x[3:]."""
    np = _np()
    out = np.eye(4)
    out[:3, :3] = rotation(np.array(x[3:], float))
    out[:3, 3] = centre + np.array(x[:3], float) - out[:3, :3] @ centre
    return out


# ---------------------------------------------------------------- reading the mates
def _names(solid):
    """The steps of this file a solid came through, the first one first."""
    out = []
    for step in solid.get('mt_call_chain') or []:
        path = str(step.get('instance_path') or '').split('.')
        if len(path) == 2 and path[1] not in out:
            out.append(path[1])
    return out


def _solids(outputs):
    many = [item for item in outputs.get('solids') or [] if isinstance(item, dict)] if isinstance(outputs.get('solids'), list) else []
    return many or ([outputs['solid']] if isinstance(outputs.get('solid'), dict) else [])


def _axis_rows(holds, at, way):
    """The rows of a frame joint: the two frames lie on each other where the joint put them."""
    from mtstudio.kernel.geometry_mechanism import _perpendicular
    words = holds.split()
    axis = {'kind': 'axis', 'p': at, 'd': way, 'r': 0.0}
    plane = {'kind': 'plane', 'p': at, 'd': way, 'r': 0.0}
    side = {'kind': 'plane', 'p': at, 'd': list(_perpendicular(way)), 'r': 0.0}
    rows = []
    if 'axis' in words:
        rows.append(('concentric', axis))
    if 'place' in words or 'plane' in words:
        rows.append(('coincident', plane))
    if 'turn' in words:
        rows.append(('angle', side))
    if 'point' in words:
        rows.append(('coincident', {'kind': 'point', 'p': at, 'd': None, 'r': 0.0}))
    return [{'kind': kind, 'a': item, 'b': item, 'distance': 0.0, 'angle': 0.0, 'flip': kind != 'concentric'} for kind, item in rows]


class Linkage:
    """bodies: [{name, meshes, centre, size, fixed}]; relations: [{name, class, a, b, rows, values}] with a, b body indices (b None: the assembly itself).
    `unknown`: the parts a step moves whose mate has no rows here, with that step."""

    def __init__(self, source, wireframe):
        from mtstudio.studio import studio_commands as sc
        from mtstudio.studio.assembly_mates import record
        self.source, self.modules = source, {row['name']: row for row in sc.list_modules(source) if not row.get('suppressed')}
        self.record = record(list(self.modules.values()), source)
        self.meshes = wireframe.get('meshes') or []
        self.trace = [(str(row['instance_path']).split('.')[1], row) for row in wireframe.get('program_trace') or [] if str(row.get('instance_path') or '').count('.') == 1]
        self.parts = {row['name'] for row in self.record['components']}
        self.mates = {row['name'] for row in self.record['mates']}
        self.bodies, self.index = [], {}      # a body is a component with the mates it came through: one leg set on a table by four mates is four bodies
        for mesh in self.meshes:
            key = self._key(mesh)
            if key is None:
                continue
            if key not in self.index:
                self.index[key] = len(self.bodies)
                self.bodies.append({'name': key[0], 'key': key, 'meshes': [], 'boxes': []})
            self.bodies[self.index[key]]['meshes'].append(str(mesh['id']))
            if mesh.get('bounds'):
                self.bodies[self.index[key]]['boxes'].append(mesh['bounds'])
        np = _np()
        for body in self.bodies:
            boxes = np.array(body.pop('boxes') or [[0, 0, 0, .01, .01, .01]], float)
            low, high = boxes[:, :3].min(0), boxes[:, 3:].max(0)
            body.update(centre=(low + high) / 2, size=max(float(np.linalg.norm(high - low)) / 2, 1e-4))
        self.last = {}      # body -> the solid its last step gave
        for _, row in self.trace:
            for solid in _solids(row.get('outputs') or {}):
                for part in self._all_of(solid):
                    self.last[part] = solid
        self.ends = {}
        self.relations, self.unknown = [], {}
        for step, row in self.trace:
            module = self.modules.get(step)
            mate = next((item for item in self.record['mates'] if item['name'] == step), None)
            if module is None or mate is None or mate['target'] == 'weld':      # a weld moves nothing
                continue
            try:
                self._read(step, module, mate, row)
            except Exception:      # noqa: BLE001  (a mate this cannot read leaves its parts unknown; the rest of the assembly is still told)
                for part, body in enumerate(self.bodies):
                    if body['name'] in mate['parts'] and (step in body['key'][1] or len(self._copies(body['name'])) == 1):
                        self.unknown[part] = step
        stays = set(self.record['base']) | set(self.record['said_fixed']) | {row['name'] for row in self.record['components'] if row['state'] in ('fixed', 'welded', 'in hole', 'in context', 'on layout')}
        moved = {relation['a'] for relation in self.relations} | set(self.unknown)
        for part, body in enumerate(self.bodies):
            if body.get('between'):
                body.update(fixed=False, free=False)
                continue
            body['fixed'] = body['name'] in stays or part not in moved
            body['free'] = body['name'] not in stays and part not in moved      # nothing holds it: it goes where it is dragged

    def _key(self, solid):
        """(the component, the mates it came through) of a solid, or None."""
        names = _names(solid)
        part = next((step for step in names if step in self.parts), None)
        return None if part is None else (part, frozenset(step for step in names if step in self.mates))

    def _copies(self, name):
        return [index for index, body in enumerate(self.bodies) if body['name'] == name and body['key']]

    def _all_of(self, solid):
        """The bodies a solid becomes by the end of the build."""
        key = self._key(solid)
        return [] if key is None else [index for index in self._copies(key[0]) if key[1] <= self.bodies[index]['key'][1]] or (self._copies(key[0]) if len(self._copies(key[0])) == 1 else [])

    def _end(self, part, pose=_pose):
        key = (part, pose.__name__)
        if key not in self.ends:
            self.ends[key] = pose(self.last[part])
        return self.ends[key]

    def _since(self, part, solid):
        """How the part moved between this step's solid and the end of the build."""
        return _np().eye(4) if part is None or part not in self.last else self._end(part) @ _inverse(_pose(solid))

    def _body_of(self, solid):
        return next(iter(self._all_of(solid)), None) if isinstance(solid, dict) else None

    def _named(self, name):
        return next(iter(self._copies(name)), None) if name else None

    def _add(self, step, module, part, parent, rows, values=()):
        if part is None or part == parent:
            return
        self.relations.append({'name': step, 'class': module['class'].rsplit('.', 1)[-1], 'a': part, 'b': parent, 'rows': rows, 'values': list(values)})

    def _read(self, step, module, mate, row):
        short, inputs, outputs = module['class'].rsplit('.', 1)[-1], row.get('inputs') or {}, row.get('outputs') or {}
        solids = _solids(outputs)
        if not solids or module.get('made_for'):
            return
        if short == 'MateSet':
            return self._mate_set(step, module, inputs)
        lead = next((solid for solid in solids if solid.get('lines') or solid.get('holds') or solid.get('mated')), solids[0])
        part = self._body_of(lead)
        if part is None:
            part = self._named(mate['part'])
        line = next((item for item in lead.get('lines') or [] if item['name'] == step), None)
        if line:
            return self._line(step, module, part, line)
        parent = self._body_of(inputs.get('parent'))
        if parent is None and inputs.get('parent') is not None:
            parent = self._named(mate['parent'])
        mine = self._since(part, lead)
        theirs = self._since(parent, inputs['parent']) if parent is not None else _np().eye(4)
        if short == 'Constrain':
            if not lead.get('holds') or str(inputs.get('kind') or 'coincident') in BY_PLACE:
                return self._add(step, module, part, parent, self._by_place(inputs, part))
            asked = lead['holds'][-1]
            rows = [{**asked, 'a': _put(mine, asked['a']), 'b': _put(theirs, asked['b'])}]
            if str(inputs.get('lockTurn')).lower() == 'true' and rows[0]['b']['d'] is not None:
                held = _axis_rows('turn', [float(c) for c in rows[0]['b']['p']], [float(c) for c in rows[0]['b']['d']])
                rows += [{**row, 'a': _put(_np().eye(4), row['a']), 'b': _put(_np().eye(4), row['b'])} for row in held]
            return self._add(step, module, part, parent, rows)
        through = self._after(step, part, inputs.get('solid') or lead)
        self._joint(step, module, part if through is None else through, parent, lead, inputs, mine, theirs)

    def _after(self, step, part, solid):
        """A joint of a part that another joint has already moved: the wheel spins on its axle and the whole of it then turns with the fork. The first joint
        is then between the part and something that only the second one moves; that something is given here as a body of its own, or None."""
        before = [relation for relation in self.relations if relation['a'] == part and relation['name'] in _names(solid) and relation['class'] in JOINTS
                  and not self.modules[relation['name']].get('mate_line')]
        if not before:
            return None
        body = self.bodies[part]
        self.bodies.append({'name': body['name'], 'key': None, 'meshes': [], 'centre': body['centre'], 'size': body['size'], 'between': step})
        for relation in before:
            relation['b'] = len(self.bodies) - 1
            for row in relation['rows']:
                row['b'] = row['a']
            axis = next((row['a'] for row in relation['rows'] if row['kind'] == 'concentric'), None)
            for value in relation['values']:
                value['axis'] = axis or value['axis']
        return len(self.bodies) - 1

    def _by_place(self, inputs, part):
        """Symmetric, width and profile centre hold the part's picked flat face where the build put it."""
        from mtstudio.kernel.geometry_joint_options import on_parent, on_part
        from mtstudio.kernel.geometry_kernel import _point
        from mtstudio.kernel.geometry_mechanism import entity
        from mtstudio.kernel.named_faces import resolve
        kind = str(inputs.get('kind') or '')
        if kind not in BY_PLACE:
            raise ValueError('no rows for this kind')
        raw = on_part(on_parent(resolve(dict(inputs))))
        point = raw['fromPoint']
        face = entity(raw['solid'], list(_point(point, 'fromPoint')), str(raw.get('fromEntity') or 'face').strip().lower(), name=point.get('face') if isinstance(point, dict) else None)
        if face['kind'] != 'plane':
            raise ValueError('no rows for this face')
        here = _put(self._since(part, raw['solid']), face)
        rows = _axis_rows(BY_PLACE[kind], [float(c) for c in here['p']], [float(c) for c in here['d']])
        return [{**row, 'a': _put(_np().eye(4), row['a']), 'b': _put(_np().eye(4), row['b'])} for row in rows]

    def riders(self, body):
        """The parts that go along with a body: a screw in its hole, a part made from it."""
        if not hasattr(self, '_riders'):
            self._riders = {}
            states = {row['name']: row['state'] for row in self.record['components']}
            for index, one in enumerate(self.bodies):
                if states.get(one['name']) not in ('in hole', 'in context'):
                    continue
                seen, queue, found = {one['name']}, [one['name']], []
                while queue and not found:
                    module = self.modules.get(queue.pop(0)) or {}
                    for name in re.findall(r'\b([A-Za-z_]\w*)\.', ' '.join(str(text) for text in (module.get('bindings') or {}).values())):
                        if not found and name in self.parts and name not in seen:
                            found = self._copies(name)[:1]
                        if name not in seen and name in self.modules:
                            seen.add(name)
                            queue.append(name)
                if found:
                    self._riders.setdefault(found[0], []).append(index)
        return self._riders.get(body, [])

    def _mate_set(self, step, module, inputs):
        from mtstudio.kernel.ops.mate_set import read_mates
        if list(inputs.get('kinds') or [''])[0] in ('lines', 'follow'):
            return
        picks, mates, solids = read_mates(inputs)
        parts = [self._body_of(solid) for solid in solids]
        for number, ((a, b), mate) in enumerate(zip(picks, mates), 1):
            one, other = parts[mate['from']], parts[mate['to']]
            rows = [{**mate, 'a': _put(self._since(one, solids[mate['from']]), a), 'b': _put(self._since(other, solids[mate['to']]), b)}]
            if one is None:
                raise ValueError('a part of the set is not shown')
            self._add(step, module, one, other, rows)
            self.relations[-1]['mate'] = number

    def _line(self, step, module, part, line):
        short, parent = module['class'].rsplit('.', 1)[-1], self._named(line['parent'])
        mine, theirs = self._end(part, _own_pose), self._end(parent, _own_pose) if parent is not None else _np().eye(4)
        if parent is None and short != 'Constrain':
            raise ValueError('the parent is not shown')
        rows = [{**row, 'a': _put(mine, row['a']), 'b': _put(theirs, row['b'])} for row in line['rows']]
        values = []
        if short in ('RevoluteJoint', 'SliderJoint'):
            turns = short == 'RevoluteJoint'
            axis = next(row['b'] for row in rows if row['kind'] == 'concentric')
            values = self._values(step, module, {'angle': 'turn'} if turns else {'offset': 'slide'}, axis)
            rows = [row for row in rows if row['kind'] != ('angle' if turns else 'coincident')]      # where the joint stands now, not what it holds
            if line.get('stop'):      # no number written: the stand is measured
                from mtstudio.kernel.named_faces import _about
                a, b, way = _put(mine, line['at'][0]), _put(theirs, line['at'][1]), _put(theirs, line['axis'])
                now = _about(list(way['d']), list(b['d']), list(a['d'])) if turns else float((a['p'] - b['p']) @ way['d'])
                for value in values:
                    value.update(value=now, written=False)
            rows += [row for value in values if value.get('held') for row in value['held']]
        self._add(step, module, part, parent, rows, values)

    def _values(self, step, module, ports, axis):
        """The numbers of a joint: {port, way, value, low, high, axis, row: as joint_drag writes it}; one that is a formula is held: {held: rows}."""
        from mtstudio.kernel.geometry_mechanism import _perpendicular
        from mtstudio.motion.joint_drag import free_values
        if not hasattr(self, 'parameters'):
            from mtstudio.studio.studio_commands import list_parameters
            self.parameters = list_parameters(self.source)
        found, formulas = free_values(self.source, module, self.parameters)
        out = []
        for port, way in ports.items():
            row = next((item for item in found if item['port'] == port), None)
            if row is None:
                side = {'kind': 'plane', 'p': axis['p'], 'd': _np().array(_perpendicular([float(c) for c in axis['d']])), 'r': 0.0, 'outside': None, 'outward': 1.0}
                item = side if way == 'turn' else {**side, 'd': axis['d']}
                out.append({'port': port, 'way': way, 'formula': port in formulas, 'axis': axis,
                            'held': [{'kind': 'angle' if way == 'turn' else 'coincident', 'a': item, 'b': item, 'distance': 0.0, 'angle': 0.0, 'flip': True}]})
            else:
                out.append({'port': port, 'way': way, 'value': row['value'], 'low': row['low'], 'high': row['high'], 'axis': axis, 'row': row, 'written': True})
        return out

    def _joint(self, step, module, part, parent, lead, inputs, mine, theirs):
        short = module['class'].rsplit('.', 1)[-1]
        if short in ('OriginJoint', 'AsBuiltJoint'):
            short = BY_KIND.get(str(inputs.get('kind') or ('rigid' if short == 'OriginJoint' else 'revolute')), short)
        if short not in JOINTS:
            raise ValueError('no rows for this joint')
        holds, ports = JOINTS[short]
        build = lead.get('build') or {}
        at, way = build.get('to_origin') or build.get('axis_start'), build.get('to_axis')
        if way is None and build.get('axis_start') and build.get('axis_end'):
            way = [b - a for a, b in zip(build['axis_start'], build['axis_end'])]
        if not at or not way:
            if short == 'RigidJoint':
                at, way = [0.0, 0.0, 0.0], [0.0, 0.0, 1.0]
            else:
                raise ValueError('the axis of the joint is not in the build')
        size = math.hypot(*way)
        way = [c / size for c in way]
        rows = [{**row, 'a': _put(mine, row['a']), 'b': _put(theirs, row['b'])} for row in _axis_rows(holds, at, way)]
        axis = _put(theirs, {'kind': 'axis', 'p': at, 'd': way, 'r': 0.0})
        if 'screw' in holds:
            build_pitch = float(inputs.get('pitch') or 0.0) * (-1.0 if str(inputs.get('hand') or 'right').strip('"') == 'left' else 1.0)
            rows.append({'kind': 'screw', 'a': _put(mine, {'kind': 'axis', 'p': at, 'd': way}), 'b': axis, 'pitch': build_pitch})
        values = self._values(step, module, ports, axis) if ports else []
        rows += [row for value in values if value.get('held') for row in value['held']]
        self._add(step, module, part, parent, rows, values)

    # ------------------------------------------------------------ the conditions
    def system(self, about=None, skip=()):
        """The bodies that move and the mates between them: all, or those that hang together with body `about` (not through a part that stays)."""
        relations = [relation for relation in self.relations if relation not in skip]
        if about is None:
            moving = [i for i, body in enumerate(self.bodies) if not body['fixed']]
        else:
            moving, queue = [], [about]
            while queue:
                here = queue.pop()
                if here in moving or here is None or self.bodies[here]['fixed']:
                    continue
                moving.append(here)
                queue += [relation[other] for relation in relations for side, other in (('a', 'b'), ('b', 'a')) if relation[side] == here]
        relations = [relation for relation in relations if relation['a'] in moving or relation['b'] in moving]
        return System(self, moving, relations)

    def locked_parts(self):
        """{body: step}: the parts some step moves in a way this does not know, and every part that hangs on one."""
        found, more = dict(self.unknown), True
        while more:
            more = False
            for relation in self.relations:
                for here, there in ((relation['a'], relation['b']), (relation['b'], relation['a'])):
                    if here in found and there is not None and there not in found and not self.bodies[here]['fixed'] and not self.bodies[there]['fixed']:
                        found[there], more = found[here], True
        return found


class System:
    """The conditions of some mates on some bodies. A state is {body index: 4 x 4 move from where it is drawn}."""

    def __init__(self, linkage, moving, relations):
        from mtstudio.kernel import geometry_mateset as solver
        np = _np()
        self.linkage, self.moving, self.relations = linkage, moving, relations
        self.slot = {body: 6 * k for k, body in enumerate(moving)}
        sizes = [linkage.bodies[body]['size'] for body in moving]
        self.scale = max(sizes) if sizes else 0.01
        rows = [(relation, row) for relation in relations for row in relation['rows']]
        plain = [row for _, row in rows if row['kind'] != 'screw']
        hinged = iter(solver._hinged([{**row, 'from': relation['a'], 'to': relation['b']} for relation, row in rows if row['kind'] != 'screw'], [(row['a'], row['b']) for row in plain]))
        self.rows = []
        for relation, row in rows:
            row = row if row['kind'] == 'screw' else next(hinged)
            if row.get('hinge') is not None:
                row = {**row, 'turn': solver._turn_about(row['b']['d'], row['a']['d'], row['hinge'])}      # where the angle stands: it is met as built
            self.rows.append({'relation': relation, **row, 'signs': [] if row['kind'] == 'screw' else solver._signs(row, row['a'], row['b'])})
        self.centres = {body: np.array(linkage.bodies[body]['centre'], float) for body in moving}

    def start(self):
        np = _np()
        return {body: np.eye(4) for body in self.moving}

    def _entity(self, state, body, entity):
        return entity if body not in state else _put(state[body], entity)

    def _residual(self, row, state):
        from mtstudio.kernel import geometry_mateset as solver
        np = _np()
        a, b = self._entity(state, row['relation']['a'], row['a']), self._entity(state, row['relation']['b'], row['b'])
        if row['kind'] == 'screw':
            turned = _twist(state, row['relation'], row['b'])
            return [(float((a['p'] - b['p']) @ b['d']) - row['pitch'] * turned / (2 * math.pi)) / self.scale]
        if row['kind'] == 'angle' and row.get('hinge') is None and a['kind'] == b['kind'] and abs(math.sin(row['angle'])) < 1e-6:
            return list(np.cross(a['d'], b['d']))      # in line: the cosine says nothing about a small turn there
        if row.get('hinge') is not None:
            row = {**row, 'hinge': self._entity(state, row['relation']['b'], {'kind': 'axis', 'p': np.zeros(3), 'd': row['hinge']})['d']}
        return solver.residuals(row, a, b, self.scale, row['signs'])

    def values(self, state):
        return np_array([v for row in self.rows for v in self._residual(row, state)])

    def slopes(self, state):
        """(the residuals, how they change with a small move of each body). Each row only looks at its own two bodies."""
        np = _np()
        found, lines = [], []
        step = 1e-7
        for row in self.rows:
            now = self._residual(row, state)
            block = np.zeros((len(now), 6 * len(self.moving)))
            for body in {row['relation']['a'], row['relation']['b']} & set(self.slot):
                middle = state[body][:3, :3] @ self.centres[body] + state[body][:3, 3]
                for k in range(6):
                    x = np.zeros(6)
                    x[k] = step * (self.scale if k < 3 else 1.0)
                    after = self._residual(row, {**state, body: small_move(x, middle) @ state[body]})
                    block[:, self.slot[body] + k] = [(b - a) / step for a, b in zip(now, after)]
            found += now
            lines.append(block)
        return np.array(found, float), np.vstack(lines) if lines else np.zeros((0, 6 * len(self.moving)))

    def moved(self, state, x):
        """The state after the small moves x (6 per body: the shift over `scale`, the turn)."""
        out = {}
        for body, k in self.slot.items():
            middle = state[body][:3, :3] @ self.centres[body] + state[body][:3, 3]
            out[body] = small_move([*(self.scale * x[k:k + 3]), *x[k + 3:k + 6]], middle) @ state[body]
        return out

    def settle(self, state, extra=None, rounds=25):
        """The nearest state that meets every mate (and the rows of `extra(state)`), or None."""
        np = _np()
        for _ in range(rounds):
            r, J = self.slopes(state)
            if extra:
                r2, J2 = extra(state)
                r, J = np.concatenate([r, r2]), np.vstack([J, J2])
            if not len(r) or float(np.max(np.abs(r))) < MET * 0.01:
                return state
            dx = np.linalg.lstsq(J, -r, rcond=RANK)[0]
            size = float(np.max(np.abs(dx))) if len(dx) else 0.0
            state = self.moved(state, dx if size <= 0.3 else dx * 0.3 / size)
        r = self.values(state)
        if extra:
            r = np.concatenate([r, extra(state)[0]])
        return state if not len(r) or float(np.max(np.abs(r))) < MET * 10 else None

    def null(self, J):
        """The moves (columns) that change none of the rows."""
        np = _np()
        if not J.shape[0]:
            return np.eye(J.shape[1])
        _, s, vt = np.linalg.svd(J)
        rank = int(np.sum(s > RANK * max(1.0, float(s[0]))))
        return vt[rank:].T


def np_array(values):
    return _np().array(values, float)


def _twist(state, relation, axis):
    """How far the part has turned about the axis against its parent, from where it is drawn (-180 to 180 degrees)."""
    from mtstudio.kernel.geometry_mechanism import _perpendicular
    from mtstudio.kernel.geometry_mateset import _turn_about
    np = _np()
    side = np.array(_perpendicular([float(c) for c in axis['d']]))
    a, b = (state.get(relation[key]) if relation[key] is not None else None for key in ('a', 'b'))
    mine, theirs, way = side if a is None else a[:3, :3] @ side, side if b is None else b[:3, :3] @ side, axis['d'] if b is None else b[:3, :3] @ axis['d']
    return _turn_about(theirs, mine, way)


def stand(state, relation, value):
    """How far a joint's value has gone from where it is drawn (rad or m)."""
    axis = value['axis']
    if value['way'] == 'turn':
        return _twist(state, relation, axis)
    a, b = (state.get(relation[key]) if relation[key] is not None else None for key in ('a', 'b'))
    p = axis['p']
    mine, theirs, way = p if a is None else a[:3, :3] @ p + a[:3, 3], p if b is None else b[:3, :3] @ p + b[:3, 3], axis['d'] if b is None else b[:3, :3] @ axis['d']
    return float((mine - theirs) @ way)


# ---------------------------------------------------------------- what is free
def _span(m, tiny=1e-6):
    """An orthonormal basis of the columns of m."""
    np = _np()
    if not m.size:
        return np.zeros((m.shape[0], 0))
    u, s, _ = np.linalg.svd(m, full_matrices=False)
    return u[:, :int(np.sum(s > tiny))]


def _tidy(basis):
    """The columns of an orthonormal basis turned onto x, y, z where the space holds them."""
    np = _np()
    count, out = basis.shape[1], []
    for axis in np.eye(3):
        if len(out) < count and float(np.linalg.norm(basis.T @ axis)) > 1 - 1e-6:
            out.append(axis)
    for k in range(count):
        if len(out) == count:
            break
        rest = basis[:, k] - sum((float(basis[:, k] @ other) * other for other in out), np.zeros(3))
        if float(np.linalg.norm(rest)) > 1e-4:
            rest = rest / float(np.linalg.norm(rest))
            out.append(rest if rest[int(np.argmax(np.abs(rest)))] > 0 else -rest)
    return out


def _way(v):
    k = int(_np().argmax(_np().abs(v)))
    return AXES[k] if abs(abs(float(v[k])) - 1) < 1e-4 else None


def describe(moves, centre, scale, hinges):
    """{dof, slides, turns: [{axis, at}], text} of the moves (6 rows: the shift of the middle over `scale`, the turn). `hinges` are the axes of mates
    with parts that stay: a turn about anything else changes as the linkage moves, and is called that."""
    np = _np()
    U = _span(moves)
    count = U.shape[1]
    if not count:
        return {'dof': 0, 'way': None, 'slides': [], 'turns': [], 'linked': False, 'text': 'cannot move'}
    _, s, vt = np.linalg.svd(U[3:]) if count else (None, [], None)
    rank = int(np.sum(np.array(s) > 1e-6))
    slides = _tidy(_span(U[:3] @ vt[rank:].T)) if rank < count else []
    turns, linked = [], False
    for way in _tidy(_span(U[3:])):
        x = U @ np.linalg.lstsq(U[3:], way, rcond=1e-9)[0]
        shift = scale * x[:3]
        for slide in slides:
            shift = shift - float(shift @ slide) * slide
        at = centre + np.cross(way, shift)      # the point of the axis nearest the middle
        fixed = any(abs(abs(float(d @ way)) - 1) < 1e-6 and (len(slides) > 0 or float(np.linalg.norm(np.cross(p - at, way))) < 1e-5) for p, d in hinges)
        if not fixed and rank < 3 and not slides:
            linked = True
        turns.append({'axis': [round(float(c), 9) + 0.0 for c in way], 'at': [round(float(c), 9) + 0.0 for c in at]})

    def say(ways, verb, one, many):
        return [] if not ways else [f'{verb} {" and ".join(map(_way, ways))}' if all(map(_way, ways)) else one if len(ways) == 1 else many.format(len(ways))]
    words = say(slides, 'slides along', 'slides one way', 'slides {} ways') + say([np.array(turn['axis']) for turn in turns], 'turns about', 'turns about one axis', 'turns about {} axes')
    if linked and count == 1:
        words = ['moves with the linkage']
    way = None
    if linked and count == 1 and float(np.linalg.norm(U[:3, 0])) > 1e-6:      # where its middle goes now
        way = [round(float(c), 9) + 0.0 for c in U[:3, 0] / float(np.linalg.norm(U[:3, 0]))]
    return {'dof': count, 'way': way, 'slides': [[round(float(c), 9) + 0.0 for c in way] for way in slides], 'turns': turns, 'linked': linked, 'text': '; '.join(words)}


def freedoms(linkage) -> dict:
    """{part: {dof, held, slides, turns, text, by}}: the moves a part has left with the other parts free to follow (dof) and with them held still (held).
    A part that is moved by a step this cannot read has {by, unknown: the step}."""
    np = _np()
    out, lost = {}, linkage.locked_parts()
    system = linkage.system()
    state = system.start()
    residuals, J = system.slopes(state)
    starts, at = {}, 0
    for row in system.rows:
        count = len(system._residual(row, state))
        starts.setdefault(id(row['relation']), []).extend(range(at, at + count))
        at += count
    free = system.null(J)
    for index, body in enumerate(linkage.bodies):
        mine = [relation for relation in linkage.relations if index in (relation['a'], relation['b'])]
        names = list(dict.fromkeys(relation['name'] for relation in mine if relation['a'] == index or not linkage.bodies[relation['a']]['fixed']))
        if index in lost:
            out.setdefault(body['name'], {'by': names or [lost[index]], 'unknown': lost[index]})
            continue
        if body['free'] or body['fixed'] or body.get('between'):
            continue
        slot = system.slot[index]
        own = [k for relation in mine for k in starts.get(id(relation), [])]
        held = 6 - int(np.linalg.matrix_rank(J[own][:, slot:slot + 6], tol=RANK)) if own else 6
        alone = held == _span(free[slot:slot + 6, :]).shape[1]      # its own mates leave what the whole system leaves: the axes of its own mates are the true ones
        hinges = [(row['b']['p'], row['b']['d']) for relation in mine for row in relation['rows'] if row['b'].get('d') is not None and row['kind'] in ('concentric', 'insert', 'coincident')
                  and relation['a'] == index and (alone or relation['b'] is None or linkage.bodies[relation['b']]['fixed'])]
        found = describe(free[slot:slot + 6, :], system.centres[index], system.scale, hinges)
        found['held'] = held
        found['by'] = names
        if body['name'] not in out or out[body['name']].get('dof', 7) < found['dof']:      # of several copies the one that moves most
            out[body['name']] = found
    return out


def holders(linkage, index) -> list:
    """The mates that lock a part: each one without which it could move. Together, when no single one does it."""
    np = _np()
    system = linkage.system(index)
    _, J = system.slopes(system.start())
    slot, alone, at = system.slot[index], [], 0
    spans = {}
    for row in system.rows:
        count = len(system._residual(row, system.start()))
        spans.setdefault(id(row['relation']), (row['relation'], []))[1].extend(range(at, at + count))
        at += count
    for relation, lines in spans.values():
        rest = np.delete(J, lines, axis=0)
        if _span(system.null(rest)[slot:slot + 6, :]).shape[1]:
            alone.append(relation)
    return alone or [relation for relation, _ in spans.values() if index in (relation['a'], relation['b'])]


def relation_words(linkage, relation) -> str:
    """A mate as the user knows it: "links mate 5 (angle 60 deg, crank to base)", "rocker_mate"."""
    row = relation['rows'][0] if relation['rows'] else {}
    if not relation.get('mate'):
        return relation['name']
    size = f' {math.degrees(row["angle"]):.4g} deg' if row.get('kind') == 'angle' else f' {1000 * row["distance"]:.4g} mm' if row.get('kind') == 'distance' else ''
    ends = [linkage.bodies[relation[key]]['name'] if relation[key] is not None else 'the assembly' for key in ('a', 'b')]
    return f'{relation["name"]} mate {relation["mate"]} ({row.get("kind")}{size}, {ends[0]} to {ends[1]})'


_READ: dict = {}


def files_stamp(root, source, seen=None) -> str:
    """The files of the parts a source puts in, and of their parts: when each was written last. A sub-assembly can change with the text round it the same."""
    seen = {} if seen is None else seen
    for name in re.findall(r'\bmodule\s+([A-Za-z_][\w.]*)\s+\w', source):
        name = name.split('.Variant_')[0]
        if name in seen or name.startswith(('Geometry.', 'Collections.')):
            continue
        path = Path(root, 'User Library', *name.split('.')).with_suffix('.mt')
        try:
            seen[name] = path.stat().st_mtime_ns
            files_stamp(root, path.read_text(encoding='utf-8-sig'), seen)
        except (OSError, UnicodeDecodeError):
            seen.setdefault(name, 0)
    return str(sorted(seen.items()))


def of_source(root, source_path, source):
    """The linkage of a source, kept for the last few: a drag asks many times about one source. ValueError when the model does not build."""
    from mtstudio.studio.studio_library_workspace import evaluate_library_workspace
    key = hashlib.sha1(f'{root}|{source_path}|{source}|{files_stamp(root, source)}'.encode('utf-8')).hexdigest()
    if key not in _READ:
        result = evaluate_library_workspace(root, {'source_path': source_path, 'source': source, 'parameter_values': {}})
        wireframe = result.get('wireframe') or {}
        if not wireframe.get('meshes'):
            raise ValueError(str(result.get('evaluation_error') or result.get('compilation_error') or 'The model does not build')[:400])
        while len(_READ) >= 4:
            _READ.pop(next(iter(_READ)))
        _READ[key] = Linkage(source, wireframe)
    return _READ[key]


def read_freedoms(root, payload) -> dict:
    """motion.freedoms: what each part of the assembly can still do."""
    try:
        linkage = of_source(root, payload['source_path'], payload['source'])
    except ValueError as error:
        return {'ok': False, 'error': str(error), 'parts': {}}
    return {'ok': True, 'parts': freedoms(linkage)}


def made_by_lines(name: str) -> bool:
    return bool(re.match(r'ring_of_', name))
