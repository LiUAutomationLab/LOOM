"""Dragging any part of a linkage moves the whole linkage (2026-12-14, user's choice 4C). part_drag.py asks here first.

The parts and their mates are the system of linkage.py. The dragged part is led in small steps to where it is wanted; in each step every mate holds, the
part comes as near to the wanted place as the mates let it, and the others move as little as they can. It stops at a joint's limit, and at contact when
that is asked. A part that cannot move at all is named with the mates that lock it.

Nothing is built while the part is dragged. Letting go writes the pose: the numbers of the joints, and where the parts of a Mate set or a Constrain start.
The model is then built, and the pose is only kept when the parts stand where they were shown.

A wanted move is 3 x 4 (metres, from where the part is drawn). `from` ({mesh: 3 x 4}) is where the parts were shown last: a drag goes on from there, so a
linkage can be led round more than half a turn."""
from __future__ import annotations

import math
import re

from mtstudio.motion import linkage as K

STEPS = 40
BISECTIONS = 9
MISS = 2e-5      # metres between the pose shown and the pose built


def _np():
    import numpy as np
    return np


def _four(m):
    np = _np()
    return np.vstack([np.array(m, float).reshape(3, 4), [0, 0, 0, 1]])


def _three(m):
    return [[float(v) for v in row] for row in m[:3]]


def _still(m):
    np = _np()
    return float(np.max(np.abs(m[:3, :3] - np.eye(3)))) < 1e-7 and float(np.max(np.abs(m[:3, 3]))) < 1e-8


def _round(a):
    """An angle brought to -180 .. 180 degrees."""
    return (a + math.pi) % (2 * math.pi) - math.pi


class Pull:
    """One drag: the system round the dragged body, and the steps it takes."""

    def __init__(self, linkage, body, poses=None):
        np = _np()
        self.linkage, self.body, self.system = linkage, body, linkage.system(body)
        self.state = self.system.start()
        for index in self.system.moving if poses else ():
            shown = next((poses[mesh] for mesh in linkage.bodies[index]['meshes'] if mesh in poses), None)
            if shown is not None:
                self.state[index] = _four(shown)
        if poses:
            self.state = self.system.settle(self.state) or self.system.start()
        self.values = [(relation, value) for relation in self.system.relations for value in relation['values'] if not value.get('held')]
        self.now = []
        for relation, value in self.values:      # where each joint stands, the turn counted on from its number and inside its limits
            stand = value['value'] + K.stand(self.state, relation, value)
            if value['way'] == 'turn':
                ways = [stand + 2 * math.pi * k for k in (-1, 0, 1)]
                stand = min(ways, key=lambda v: (not value['low'] - 1e-6 <= v <= value['high'] + 1e-6, abs(v - value['value'])))
            self.now.append(stand)
        self.centre = np.array(linkage.bodies[body]['centre'], float)

    def locked(self):
        _, J = self.system.slopes(self.state)
        k = self.system.slot[self.body]
        return not K._span(self.system.null(J)[k:k + 6, :]).shape[1]

    def _stands(self, state, near):
        found = []
        for (relation, value), was in zip(self.values, near):
            stand = value['value'] + K.stand(state, relation, value)
            found.append(was + _round(stand - was) if value['way'] == 'turn' else stand)
        return found

    def _stops(self, at, near):
        """The rows that hold joints at a limit: {number of the value: the limit}."""
        np, system = _np(), self.system

        def rows(state):
            r, J = [], []
            for k, limit in at.items():
                relation, value = self.values[k]
                size = 1.0 if value['way'] == 'turn' else system.scale
                stand = self._stands(state, near)[k]
                line = np.zeros(6 * len(system.moving))
                for body in {relation['a'], relation['b']} & set(system.slot):
                    middle = state[body][:3, :3] @ system.centres[body] + state[body][:3, 3]
                    for i in range(6):
                        x = np.zeros(6)
                        x[i] = 1e-7 * (system.scale if i < 3 else 1.0)
                        line[system.slot[body] + i] = (self._stands({**state, body: K.small_move(x, middle) @ state[body]}, near)[k] - stand) / 1e-7 / size
                r.append((stand - limit) / size)
                J.append(line)
            return np.array(r, float), np.array(J).reshape(len(r), 6 * len(system.moving))
        return rows

    def toward(self, state, goal, turns, shifts, near):
        """(the state nearest to the goal pose of the dragged body, where its joints stand, the joints at a limit), or None."""
        np, system = _np(), self.system
        k, at = system.slot[self.body], {}
        target = goal[:3, :3] @ self.centre + goal[:3, 3]
        size = system.linkage.bodies[self.body]['size'] / system.scale

        def miss(there):
            m, out, J = there[self.body], [], []
            if shifts or not turns:
                out.append((m[:3, :3] @ self.centre + m[:3, 3] - target) / system.scale)
                J.append(np.hstack([np.eye(3), np.zeros((3, 3))]))
            if turns:      # the turn still to go, as a vector: near the goal its slope is the turn itself
                R = m[:3, :3] @ goal[:3, :3].T
                skew = np.array([R[2][1] - R[1][2], R[0][2] - R[2][0], R[1][0] - R[0][1]]) / 2
                sine = float(np.linalg.norm(skew))
                angle = math.atan2(sine, (float(np.trace(R)) - 1) / 2)
                out.append(size * (skew * angle / sine if sine > 1e-12 else skew))
                J.append(np.hstack([np.zeros((3, 3)), size * np.eye(3)]))
            whole = np.zeros((sum(len(row) for row in out), 6 * len(system.moving)))
            whole[:, k:k + 6] = np.vstack(J)
            return np.concatenate(out), whole
        for _ in range(len(self.values) + 1):
            stops, trial = self._stops(at, near), state
            for _ in range(30):
                r, J = system.slopes(trial)
                r2, J2 = stops(trial)
                r, J = np.concatenate([r, r2]), np.vstack([J, J2])
                dx = np.linalg.lstsq(J, -r, rcond=K.RANK)[0] if len(r) else np.zeros(6 * len(system.moving))
                N = system.null(J)
                g, G = miss(trial)
                if N.shape[1]:
                    A = G @ N
                    z = np.linalg.solve(A.T @ A + 1e-6 * np.eye(N.shape[1]), -A.T @ (g + G @ dx))
                    dx = dx + N @ z
                largest = float(np.max(np.abs(dx)))
                trial = system.moved(trial, dx if largest <= 0.3 else dx * 0.3 / largest)
                if largest < 1e-7:
                    break
            trial = system.settle(trial, stops if at else None)
            if trial is None:
                return None
            stands = self._stands(trial, near)
            over = [(max(value['low'] - stand, stand - value['high']) / (1.0 if value['way'] == 'turn' else system.scale), i, value['low'] if stand < value['low'] else value['high'])
                    for i, ((_, value), stand) in enumerate(zip(self.values, stands)) if i not in at]
            worst = max(over, default=(0.0, 0, 0.0))
            if worst[0] <= 1e-9:
                return trial, stands, at
            at = {**at, worst[1]: worst[2]}
        return None

    def run(self, wanted, hits=None):
        """Lead the part to `wanted`. `hits(state)` tells what a pose runs into. Returns {state, stands, at, hit, stuck, short}."""
        from mtstudio.motion.part_drag import partway
        np, system = _np(), self.system
        D, here = _four(wanted), self.state[self.body]
        turns = float(np.max(np.abs(D[:3, :3] - np.eye(3)))) > 1e-9
        shifts = float(np.linalg.norm(D[:3, :3] @ self.centre + D[:3, 3] - self.centre)) > 1e-9
        rest = D @ K._inverse(here)      # what is left to go, about where the part's middle is now
        middle = here[:3, :3] @ self.centre + here[:3, 3]
        if not turns:      # only its place is asked: the turn is the mates' own
            rest = np.eye(4)
            rest[:3, 3] = D[:3, :3] @ self.centre + D[:3, 3] - middle
        far = float(np.linalg.norm(rest[:3, :3] @ middle + rest[:3, 3] - middle)) / system.scale
        angle = math.acos(max(-1.0, min(1.0, (float(np.trace(rest[:3, :3])) - 1) / 2)))
        count = int(min(STEPS, max(1, math.ceil(max(far / 0.25, angle / 0.35)))))

        def aim(s):
            return _four(partway(_three(rest), s, middle)) @ here
        out = {'state': self.state, 'stands': list(self.now), 'at': {}, 'hit': [], 'stuck': False}
        done = 0.0
        for k in range(1, count + 1):
            found = self.toward(out['state'], aim(k / count), turns, shifts, out['stands'])
            if found is None:
                out['stuck'] = True
                break
            hit = hits(found[0]) if hits else []
            if hit:      # back to the last clear place between this step and the one before
                low, high, kept = done, k / count, None
                for _ in range(BISECTIONS):
                    between = (low + high) / 2
                    trial = self.toward(out['state'], aim(between), turns, shifts, out['stands'])
                    less = hits(trial[0]) if trial else hit
                    if less:
                        high, hit = between, less
                    else:
                        low, kept = between, trial
                if kept:
                    out.update(state=kept[0], stands=kept[1], at=kept[2])
                out['hit'] = hit
                break
            out.update(state=found[0], stands=found[1], at=found[2])
            done = k / count
        there = out['state'][self.body]
        gap = float(np.linalg.norm((there - D)[:3, :3] @ self.centre + (there - D)[:3, 3])) / system.scale if shifts or not turns else 0.0
        out['short'] = max(gap, float(np.max(np.abs((there - D)[:3, :3]))) if turns else 0.0) > 1e-4
        return out


# ---------------------------------------------------------------- the asks of part_drag
def _changed(pull, stands):
    """The joints whose number changes: [(relation, value, new number)]."""
    return [(relation, value, stand) for (relation, value), stand in zip(pull.values, stands) if abs(stand - value['value']) > (1e-6 if value['way'] == 'turn' else 1e-8)]


def _read_by_others(linkage, changed) -> bool:
    """Whether another step or another parameter reads one of these joints: then more moves than the mates say, and the model has to be built to see it."""
    from mtstudio.studio import studio_commands as sc
    parameters = sc.list_parameters(linkage.source)
    for relation, value, _ in changed:
        name, port = value['row'].get('parameter'), f'{relation["name"]}.{value["port"]}'
        words = re.compile(rf'\binputs\.{name}\b' if name else rf'\b{re.escape(port)}\b')
        if any(words.search(str(text)) for other, module in linkage.modules.items() if other != relation['name'] for text in (module.get('bindings') or {}).values()):
            return True
        if name and any(re.search(rf'\b{name}\b', str(row.get('default') or '')) for row in parameters if row['name'] != name):
            return True
    return False


def body_of(linkage, mesh_id):
    return next((i for i, body in enumerate(linkage.bodies) if str(mesh_id) in body['meshes']), None)


def _linkage(root, source_path, source, mesh_id):
    """(the linkage, the body of this mesh) when the mates of the part are all known and it is not set by a formula, else (None, None)."""
    try:
        linkage = K.of_source(root, source_path, source)
        body = body_of(linkage, mesh_id)
        from mtstudio.motion.part_drag import _mesh, placement
        where = placement(source, _mesh(linkage.meshes, mesh_id) or {})
        if where['kind'] not in ('mates', 'joint') or where.get('why'):
            return None, None      # an exploded step, a part that is fixed or that nothing mates
        if body is None or linkage.bodies[body]['fixed'] or linkage.bodies[body]['free'] or body in linkage.locked_parts():
            return None, None
        if any(value.get('formula') for relation in linkage.relations if relation['a'] == body for value in relation['values']):
            return None, None
        return linkage, body
    except Exception:      # noqa: BLE001  (a model this cannot read is dragged the older way, by building it)
        return None, None


def carried(linkage, state) -> dict:
    """{mesh: 3 x 4} of every part that has moved, with the parts that sit on them (a screw in its hole)."""
    poses = {}
    for body, move in state.items():
        if not _still(move):
            for index in (body, *linkage.riders(body)):
                for mesh in linkage.bodies[index]['meshes']:
                    poses[mesh] = _three(move)
    return poses


def _contact(linkage, moved=None):
    """hits(state): the pairs of parts that run into each other there and did not as drawn. `moved(state)`: {mesh: move}, when the state is of a linkage inside a
    sub-assembly of this one (inner_drag.py)."""
    from mtstudio.motion import part_drag
    if not hasattr(linkage, 'shapes'):
        linkage.shapes = part_drag._shapes(linkage.meshes)
    shapes, allowed = linkage.shapes, part_drag._baseline(linkage.source, linkage.shapes)
    owner = {mesh: i for i, body in enumerate(linkage.bodies) for mesh in body['meshes']}

    def hits(state):
        poses = moved(state) if moved else carried(linkage, state)
        there = {key: part_drag._moved_shape(shape, poses[key]) if key in poses else shape for key, shape in shapes.items()}
        moving = [key for key in there if key in poses]
        for n, key in enumerate(moving):
            others = {other: there[other] for other in there if (other not in poses or other in moving[n + 1:]) and (moved or owner.get(other) is None or owner.get(other) != owner.get(key))
                      and frozenset((key, other)) not in allowed}
            found = [row for row in part_drag._overlaps({key: there[key]}, others) if frozenset((row['a'], row['b'])) not in allowed]
            if found:
                return found
        return []
    return hits


def _number(value, stand) -> str:
    return f'{round(math.degrees(stand), 2) + 0.0:.10g} deg' if value['way'] == 'turn' else f'{round(1000 * stand, 3) + 0.0:.10g} mm'


def _named(relation, value) -> str:
    return (value['row'].get('parameter') if value.get('row') else None) or f'{relation["name"]}.{value["port"]}'


def drag(root, source_path, source, params, matrix, around=None) -> dict | None:
    """Where the linkage goes for this drag, or None: then part_drag goes the older way (a part nothing mates, a joint that another reads).
    `around`: the assembly this one stands in, when a part inside a sub-assembly is dragged: what it runs into there, and the names (inner_drag.py)."""
    linkage, body = _linkage(root, source_path, source, params.get('mesh'))
    if linkage is None:
        return None
    first = next((relation['name'] for relation in linkage.relations if relation['a'] == body), None)
    reply = {'ok': True, 'module': first, 'poses': {}, 'matrix': K.IDENTITY, 'fraction': 1.0, 'stopped': False, 'contact': '', 'linkage': True}
    pull = Pull(linkage, body, params.get('from') or None)
    if not pull.system.relations:
        return None
    if pull.locked():
        names = list(dict.fromkeys(K.relation_words(linkage, relation) for relation in K.holders(linkage, body)))
        return {**reply, 'kind': 'joint', 'stopped': True, 'holders': names, 'why': f'{linkage.bodies[body]["name"]} cannot move: {" and ".join(names)} {"hold" if len(names) > 1 else "holds"} it'}
    out = pull.run(matrix, (around.hits(linkage) if around else _contact(linkage)) if params.get('contact') is not False else None)
    changed = _changed(pull, out['stands'])
    if _read_by_others(linkage, changed):
        return None
    label = around.label if around else {str(mesh['id']): str(mesh.get('label') or mesh['id']) for mesh in linkage.meshes}
    said = ''
    if out['hit']:
        said = f'{label[out["hit"][0]["a"]]} runs into {label[out["hit"][0]["b"]]}'
    elif out['at'] and out['short']:
        said = ' and '.join(f'{_named(*pull.values[k])} is at its limit of {_number(pull.values[k][1], limit)}' for k, limit in out['at'].items())
    elif out['stuck']:
        said = 'the mates cannot be met further on'
    return {**reply, 'kind': 'drive' if changed else 'mates', 'poses': carried(linkage, out['state']), 'matrix': _three(out['state'][body]), 'stopped': bool(said), 'contact': said,
            **({'values': ', '.join(f'{_named(relation, value)} = {_number(value, stand)}' for relation, value, stand in changed)} if changed else {}),
            'moved': [linkage.bodies[i]['name'] for i, move in out['state'].items() if not _still(move)]}


# ---------------------------------------------------------------- writing it
def _enough(pull, state, changed):
    """The numbers to write: those the file has, then of the others only as many as it takes to set the pose (a ring closes itself)."""
    np, system = _np(), pull.system
    numbers = {id(value): k for k, (_, value) in enumerate(pull.values)}
    _, J = system.slopes(state)

    def line(value):
        return pull._stops({numbers[id(value)]: 0.0}, pull.now)(state)[1]

    def rank(m):
        return int(np.linalg.matrix_rank(m, tol=K.RANK))
    for _, value in pull.values:
        if value['written']:
            J = np.vstack([J, line(value)])
    keep = []
    for row in changed:
        if row[1]['written']:
            keep.append(row)
        elif rank(np.vstack([J, line(row[1])])) > rank(J):
            J = np.vstack([J, line(row[1])])
            keep.append(row)
    return keep


def _ring_parts(linkage) -> set:
    """The parts that mate lines hold together in a ring, or that a line `mate a on b` placed last: no number and no start of one line sets their place,
    but their own place in the file does."""
    found = {part for step, row in linkage.trace if K.made_by_lines(step) for solid in K._solids(row.get('outputs') or {}) for part in linkage._all_of(solid)}
    last = {relation['a']: relation for relation in linkage.relations}
    return found | {part for part, relation in last.items() if relation['class'] == 'Constrain' and linkage.modules[relation['name']].get('mate_line')}


def _places(root, linkage, state, source, parts) -> str:
    """The place (placeDx ... placeAngle) of each part of a ring set to where it was let go: the ring is solved from there, so it closes the same way.
    A part that tilts has no such place and is left alone."""
    from mtstudio.motion import part_drag
    from mtstudio.studio import studio_commands as sc
    modules = part_drag._modules(source)
    for body, move in state.items():
        name = linkage.bodies[body]['name']
        if body not in parts:
            continue
        placed = {key: text for key, text in (modules[name].get('bindings') or {}).items() if key in ('placeDx', 'placeDy', 'placeDz', 'placeAngle')}
        zero = sc.edit_module(root, source, {'name': name, 'bindings': {key: None for key in placed}})[0] if placed else source
        found = part_drag.place_after(root, zero, {'module': name}, _three(move @ linkage._end(body, K._own_pose)))
        if found:
            source = sc.edit_module(root, zero, {'name': found[0], 'bindings': found[1]})[0]
    return source


def _starts(root, linkage, state, source, source_path) -> str:
    """Where the parts of a Mate set or a Constrain start: where they were let go."""
    from mtstudio.motion import part_drag
    from mtstudio.studio import studio_commands as sc
    np = _np()
    mates = {mate['name'] for mate in linkage.record['mates']}
    last = {}      # part -> the step that places it last
    for step, row in linkage.trace:
        if step in mates or K.made_by_lines(step):
            for solid in K._solids(row.get('outputs') or {}):
                for part in linkage._all_of(solid):
                    last[part] = step
    sets = []
    for body, move in state.items():
        step = last.get(body)
        module = linkage.modules.get(step or '')
        if module and module['class'].rsplit('.', 1)[-1] in ('MateSet', 'Constrain') and not K.made_by_lines(step) and not _still(move) and step not in sets and not module.get('mate_line'):
            sets.append(step)
    if not sets:
        return source
    built = K.of_source(root, source_path, source)
    for step in sets:
        whole = linkage.modules[step]['class'].endswith('MateSet')
        inputs = next(row for name, row in built.trace if name == step)['inputs']
        numbers = []
        for solid in list(inputs.get('parts') or []) if whole else [inputs['solid']]:
            part = linkage._body_of(solid)
            move = state.get(part, np.eye(4))
            numbers += [v for row in _three(move @ linkage._end(part) @ K._inverse(K._pose(solid))) for v in row]
        text = '[' + ', '.join(part_drag._number(v) for v in numbers) + ']'
        source = sc.edit_module(root, source, {'name': step, 'bindings': {'starts' if whole else 'start': text}})[0]
    return source


def write(root, source_path, source, params, matrix):
    """(the source with the pose written, what was done, {name}) or None when the older way writes it. ValueError when the built parts would not stand
    where they were shown."""
    linkage, body = _linkage(root, source_path, source, params.get('mesh'))
    if linkage is None:
        return None
    pull = Pull(linkage, body, params.get('poses') or None)
    if not pull.system.relations:
        return None
    if params.get('poses'):
        state, stands = pull.state, pull.now
    else:
        out = pull.run(matrix)
        state, stands = out['state'], out['stands']
    changed = _changed(pull, stands)
    if _read_by_others(linkage, changed):
        return None
    if all(_still(move) for move in state.values()):
        raise ValueError(f'{linkage.bodies[body]["name"]} did not move: its mates hold it there')
    ring, keep = _ring_parts(linkage), _enough(pull, state, changed)
    tries = [keep]
    if ring:      # a ring keeps its pose by where its parts are placed: a hinge the file gives no number stays without one, when that is enough
        tries.insert(0, [row for row in keep if row[1]['written'] or row[0]['a'] not in ring])
    problem = None
    for keep in tries:
        try:
            return _written(root, source_path, source, linkage, body, pull, state, keep, ring)
        except ValueError as error:
            problem = problem or error
    raise problem


def _written(root, source_path, source, linkage, body, pull, state, keep, ring):
    from mtstudio.motion import joint_drag
    np, after = _np(), source
    by_step = {}
    for relation, value, stand in keep:
        by_step.setdefault(relation['name'], []).append((value['row'], stand))
    for step, rows in by_step.items():
        after = joint_drag.with_values(root, after, step, [row for row, _ in rows], [stand for _, stand in rows])
    after = _places(root, linkage, state, after, ring) if ring else after
    after = _starts(root, linkage, state, after, source_path)
    if after == source:
        raise ValueError('No number in these mates can hold the new pose: give one of the hinges a turn, for example hinge crank.h1 in frame.h1 turn 30 deg')
    built = K.of_source(root, source_path, after)
    for i, move in state.items():
        one = linkage.bodies[i]
        if one['key'] not in built.index:
            continue
        there = built._end(built.index[one['key']]) @ K._inverse(linkage._end(i))
        off = max(float(np.linalg.norm((there - move)[:3, :3] @ (one['centre'] + one['size'] * way) + (there - move)[:3, 3])) for way in (*np.eye(3), -np.eye(3)[0]))
        if off > MISS + 2e-4 * one['size'] * len(pull.values):      # the numbers are written in hundredths of a degree
            raise ValueError(f'The mates put {one["name"]} {1000 * off:.3g} mm from where it was let go, so nothing was changed. Give the joint that drives it a number')
    said = ', '.join(f'{_named(relation, value)} = {_number(value, stand)}' for relation, value, stand in keep)
    return after, f'Dragged {linkage.bodies[body]["name"]}' + (f': {said}' if said else ': its mates start from there'), {'name': next(iter(by_step), None) or pull.system.relations[0]['name']}
