"""The joints of a linkage whose parts close a ring (a four-bar, a slider-crank), found from how its parts move against each other.

discover.py moves a parameter a little and gives every part that moves another way a coupled motion with one fixed ratio. That is right for gears and level
pedals, and wrong for a linkage, where the ratio changes as it turns. Here the model is rebuilt at a few values of the parameter. Where a coupled part does not
keep to its ratio, the joints are read again from pairs of parts that touch: two parts that only ever turn about one line against each other have a hinge
there, two that only ever slide one way have a slide. The joints make a tree from the held parts, and a hinge that is left over closes a ring.

Nothing is guessed: a linkage whose joints cannot be read this way, or that could move in more ways than it is driven, is refused with the reason.
"""
from __future__ import annotations

import math

import numpy as np

from mtstudio.motion.viewport import motion_of, rigid_fit

TURNS, SLIDES = (25.0, 70.0, 130.0, -50.0), (0.01, 0.025, -0.012)      # degrees, metres away from the model as drawn
NEAR = 2e-5                   # m: how exactly a part must follow
TOUCH = 5e-4                  # m between the boxes of two parts that may share a joint


def _full(m):
    return np.vstack([np.asarray(m, float), [0, 0, 0, 1]])


def _values(joint):
    low, high = joint.get('range') or (None, None)
    hinge = joint['type'] == 'hinge'
    for step in TURNS if hinge else SLIDES:
        q = math.radians(step) if joint['unit'] == 'deg' else step
        if (low is None or q >= low) and (high is None or q <= high):
            yield joint['default'] + step


def _built(root, source_path, meshes, joint, value):
    """{part: 4 x 4 move from the model as drawn} at one value, or None when the model does not build there or a part changes shape."""
    from mtstudio.motion import discover
    try:
        now = discover.build(root, source_path, {joint['id']: value})
    except ValueError:
        return None
    moves = {}
    for key, mesh in meshes.items():
        move = rigid_fit(mesh['vertices'], (now.get(key) or {}).get('vertices') or [])
        if move is None:
            return None
        moves[key] = _full(move)
    return moves


def _coupled(rider, joint, q):
    """Where a coupled part goes by its fixed ratio, seen from the joint's own part."""
    amount = q * rider['ratio'] / joint['ratio']
    m, axis = np.eye(4), np.asarray(rider['axis'], float)
    if rider['type'] != 'hinge':
        m[:3, 3] = amount * axis
        return m
    K = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
    m[:3, :3] = np.eye(3) + math.sin(amount) * K + (1 - math.cos(amount)) * K @ K
    m[:3, 3] = np.asarray(rider['pos'], float) - m[:3, :3] @ np.asarray(rider['pos'], float)
    return m


def _off(a, b, points):
    return float(np.linalg.norm((points @ a[:3, :3].T + a[:3, 3]) - (points @ b[:3, :3].T + b[:3, 3]), axis=1).max())


def _corners(meshes, parts):
    boxes = np.array([meshes[p]['bounds'] for p in parts], float)
    low, high = boxes[:, :3].min(axis=0), boxes[:, 3:].max(axis=0)
    return np.array([[(low, high)[i][0], (low, high)[j][1], (low, high)[k][2]] for i in (0, 1) for j in (0, 1) for k in (0, 1)])


def _between(moves, a, b, points):
    """How part b moves against part a over all the poses: ('fixed' | 'hinge' | 'slide' | None, axis, a point on it)."""
    ways = [np.linalg.inv(m[a]) @ m[b] for m in moves]
    if all(_off(way, np.eye(4), points) < NEAR for way in ways):
        return 'fixed', None, None
    most = max(ways, key=lambda way: _off(way, np.eye(4), points))
    turns = [motion_of(way[:3]) for way in ways]
    if max(turn['angle'] for turn in turns) < 1e-5:
        d = most[:3, 3] / np.linalg.norm(most[:3, 3])
        return ('slide', d, points.mean(axis=0)) if all(np.linalg.norm(np.cross(way[:3, 3], d)) < NEAR for way in ways) else (None, None, None)
    # the line of the turn nearest a quarter turn is the one read best
    best = min((turn for turn in turns if turn['axis'] is not None), key=lambda turn: abs(math.sin(turn['angle'])) < 0.2 or abs(abs(turn['angle']) - math.pi / 2))
    axis, on = np.array(best['axis']), np.array(best['point'])
    on = on + axis * float((points.mean(axis=0) - on) @ axis)
    for way in ways:
        for p in (on, on + 0.05 * axis):      # the line stays where it is
            if np.linalg.norm(way[:3, :3] @ p + way[:3, 3] - p) > NEAR:
                return None, None, None
    return 'hinge', axis, on


def _touch(meshes, a, b):
    for p in a:
        for q in b:
            one, two = meshes[p]['bounds'], meshes[q]['bounds']
            if all(one[k] - TOUCH <= two[k + 3] and two[k] - TOUCH <= one[k + 3] for k in range(3)):
                return True
    return False


def with_rings(root, source_path, meshes, found, progress=None) -> dict:
    """`found` as it is when every coupled part keeps to its ratio; else the same model with its joints read again and `loops`, the hinges that close rings."""
    suspects = [j for j in found['joints'] if j['riders'] and j.get('source') != 'joint step']
    ringed = [row for row in found.get('held') or [] if 'close a ring' in row.get('why', '')]
    if ringed:
        raise ValueError(f"{ringed[0]['step']} is one of the mates that close a ring, and this run cannot read a ring written as separate mates. Put the mates of the ring in one Mate set")
    poses, linked = [], False
    for j in suspects:
        for n, value in enumerate(_values(j)):
            if progress:
                progress(f'checking how the parts follow {j["parameter"]}: {n + 1}')
            moves = _built(root, source_path, meshes, j, value)
            if moves is None:
                continue
            poses.append(moves)
            q = math.radians(value - j['default']) if j['unit'] == 'deg' else value - j['default']
            lead = moves[j['own'][0]]
            for rider in j['riders']:
                linked = linked or _off(np.linalg.inv(lead) @ moves[rider['parts'][0]], _coupled(rider, j, q), _corners(meshes, rider['parts'])) > 10 * NEAR
            if not linked and n >= 1:
                break      # two far poses keep to the ratio: gears
    if not linked:
        return found
    for j in found['joints']:      # the other joints too, so parts they move are told apart
        if j not in suspects:
            for value in list(_values(j))[:2]:
                moves = _built(root, source_path, meshes, j, value)
                if moves is not None:
                    poses.append(moves)
    if len(poses) < 3:
        raise ValueError('This linkage builds in too few positions to read its joints')
    return {**found, **_read(meshes, found, poses)}


def _read(meshes, found, poses):
    groups = []      # parts that never move against each other are one body; the held parts are the first
    for key in [*found['base'], *(k for k in meshes if k not in found['base'])]:
        home = next((g for g in groups if _between(poses, g[0], key, _corners(meshes, [key]))[0] == 'fixed'), None)
        if home is None:
            groups.append([key])
        else:
            home.append(key)
    still = next((n for n, g in enumerate(groups) if all(_off(m[g[0]], np.eye(4), _corners(meshes, g)) < NEAR for m in poses)), None)
    if still is None:
        raise ValueError('No part of this linkage stands still, so there is nothing to hold it by')
    groups.insert(0, groups.pop(still))
    pairs = []
    for a in range(len(groups)):
        for b in range(a + 1, len(groups)):
            if _touch(meshes, groups[a], groups[b]):
                kind, axis, on = _between(poses, groups[a][0], groups[b][0], _corners(meshes, groups[b]))
                if kind in ('hinge', 'slide'):
                    pairs.append({'a': a, 'b': b, 'type': kind, 'axis': axis, 'pos': on})
    label = lambda n: str(meshes[groups[n][0]].get('label') or groups[n][0]) if n else 'base'
    # the driven joints keep their parameter's name: the pair whose motion is the parameter's own
    for j in found['joints']:
        lead = next(n for n, g in enumerate(groups) if j['own'][0] in g)
        for pair in pairs:
            if lead in (pair['a'], pair['b']) and 'parameter' not in pair and pair['type'] == j['type'] and np.linalg.norm(np.cross(pair['axis'], j['axis'])) < 1e-3 and (
                    j['type'] == 'slide' or np.linalg.norm(np.cross(pair['pos'] - np.array(j['pos']), j['axis'])) < 1e-4):
                pair.update(parameter=j['parameter'], own=j, axis=np.asarray(j['axis'], float))
                break
    # a tree from the held body: the driven joints first, then slides (a ring is closed by a hinge), then the other hinges, nearest the base first
    pairs.sort(key=lambda p: ('parameter' not in p, p['type'] != 'slide'))
    reached, joints, left, names = {0: None}, [], list(pairs), set()
    while True:
        pair = next((p for p in left if (p['a'] in reached) != (p['b'] in reached)), None)
        if pair is None:
            break
        left.remove(pair)
        start, end = (pair['a'], pair['b']) if pair['a'] in reached else (pair['b'], pair['a'])
        name = pair.get('parameter') or f'{label(start)} - {label(end)}'
        while name in names:
            name += "'"
        names.add(name)
        drawn = pair.get('own') or {}
        joints.append({'parameter': name, 'id': drawn.get('id'), 'unit': 'deg' if pair['type'] == 'hinge' else 'm', 'default': drawn.get('default', 0.0), 'type': pair['type'],
                       'axis': [float(v) for v in pair['axis']], 'pos': [float(v) for v in pair['pos']], 'ratio': 1.0, 'range': drawn.get('range') or [None, None],
                       'parts': list(groups[end]), 'own': list(groups[end]), 'riders': [], 'source': 'linkage', 'step': None, 'parent': reached[start], 'shares': None, 'crossing': []})
        reached[end] = name
    lost = [label(n) for n in range(len(groups)) if n not in reached]
    if lost:
        raise ValueError(f"The joint of {', '.join(lost[:4])} in this linkage could not be read: it neither only turns nor only slides against a part it touches")
    loops = []
    for pair in left:
        if pair['type'] != 'hinge':
            raise ValueError(f"{label(pair['a'])} and {label(pair['b'])} close a ring with a slide: only a hinge can close a ring here")
        loops.append({'name': f"{label(pair['a'])} - {label(pair['b'])}", 'bodies': [reached[pair['a']], reached[pair['b']]], 'pos': [float(v) for v in pair['pos']], 'axis': [float(v) for v in pair['axis']]})
        while loops[-1]['name'] in names:
            loops[-1]['name'] += "'"
        names.add(loops[-1]['name'])
    left_free = freedom(joints, loops)
    if left_free != len(found['joints']):
        raise ValueError(f"The joints read from this linkage let it move in {left_free} way{'s' if left_free != 1 else ''}, but it is driven in {len(found['joints'])}: its forces cannot be found")
    for j in joints:      # as discover's: every part a joint carries, not only its own
        j['parts'] = _carried(joints, j['parameter'])
    return {'joints': joints, 'loops': loops, 'base': list(groups[0])}


def _carried(joints, name):
    return [part for j in joints if j['parameter'] == name for part in j['own']] + [part for j in joints if j['parent'] == name for part in _carried(joints, j['parameter'])]


def freedom(joints, loops) -> int:
    """In how many ways the linkage can move as drawn: its joints less what the rings' points hold."""
    index, by_name = {j['parameter']: n for n, j in enumerate(joints)}, {j['parameter']: j for j in joints}

    def moves(body, at):      # the speed of a point of a body for each joint's speed
        rows = np.zeros((3, len(joints)))
        while body is not None:
            j = by_name[body]
            axis = np.array(j['axis'])
            rows[:, index[body]] = axis if j['type'] == 'slide' else np.cross(axis, at - np.array(j['pos']))
            body = j['parent']
        return rows
    held = [moves(loop['bodies'][0], np.array(loop['pos'])) - moves(loop['bodies'][1], np.array(loop['pos'])) for loop in loops]
    if not held:
        return len(joints)
    size = max(np.linalg.norm(np.array(j['pos']) - np.array(k['pos'])) for j in joints for k in joints) or 1.0
    scale = np.array([1.0 if j['type'] == 'slide' else 1 / size for j in joints])
    values = np.linalg.svd(np.vstack(held) * scale, compute_uv=False)
    return len(joints) - int((values > 1e-5).sum())
