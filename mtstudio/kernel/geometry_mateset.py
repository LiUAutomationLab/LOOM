"""Mate set (SC104): several mates between several parts solved together, not one after another.

Constrain (geometry_mechanism.constrain) moves one part by the smallest move that satisfies one mate, so a chain of Constrain modules depends on its
order: a later mate's turn can undo what an earlier one set. A mate set takes every mate at once and solves the poses of all moving parts together:
each moving part gets a rigid move (a rotation vector about the middle of its picks and a shift, six unknowns), every mate gives residuals that are
zero when it holds, and Levenberg-Marquardt over a numeric Jacobian (numpy only) brings them all to zero from where the parts are drawn.

The same Jacobian at the answer says how well the set is posed:
- freedom   = 6 x moving parts - rank: the motions no mate holds (a part still free to slide or turn); 0 is fully constrained
- redundant = conditions the mates name - rank: conditions that repeat others (consistent, so harmless, but worth knowing)
- a mate left unmet at the best answer is a conflict: the set is over-constrained and the error names the mates that are still off.

Entities are the ones Constrain picks (geometry_mechanism.entity): planes (flat faces, tangent planes), axes (cylinders, cones, straight and circular
edges) and points (sphere centres), each with a radius for tangent. Lengths are metres and angles radians, as in the kernel.
"""
from __future__ import annotations

import math

KINDS = ('coincident', 'distance', 'angle', 'parallel', 'perpendicular', 'tangent', 'concentric', 'insert', 'point on axis', 'flush')
MET = 1e-7          # a mate is met when every residual (lengths over the assembly size, angles in radians) is below this
RANK = 1e-6         # singular values below this x the largest are no condition


def _np():
    import numpy
    return numpy


def rotation(w):
    """The rotation matrix of rotation vector w (Rodrigues)."""
    np = _np()
    w = np.asarray(w, float)
    angle = float(np.linalg.norm(w))
    if angle < 1e-15:
        return np.eye(3)
    k = w / angle
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + math.sin(angle) * K + (1 - math.cos(angle)) * (K @ K)


def _off_axis(p, base, d):
    np = _np()
    v = p - base
    return v - d * float(np.dot(v, d))


def _pair(a, b):
    return a['kind'], b['kind']


def conditions(kind, a, b):
    """How many conditions mate `kind` between entities a and b names (the degrees of freedom it would take away on its own)."""
    ka, kb = _pair(a, b)
    pair = {ka, kb}
    if kind == 'insert':
        return 5
    if kind == 'parallel':
        return 2
    if kind in ('perpendicular', 'angle'):
        return 1
    if kind == 'tangent':
        if pair == {'axis'}:
            return 3
        return 2 if pair == {'plane', 'axis'} else 1
    if pair == {'plane'}:
        return 3
    if pair == {'plane', 'axis'}:
        return 2
    if 'plane' in pair:
        return 1
    if kind == 'distance':
        return 3 if pair == {'axis'} else 1
    return {frozenset({'axis'}): 4, frozenset({'axis', 'point'}): 2, frozenset({'point'}): 3}[frozenset(pair)]


def check(kind, a, b):
    """The error for a mate that cannot be made between these entities, or None."""
    ka, kb = _pair(a, b)
    if kind not in KINDS:
        return f"kind must be one of: {', '.join(KINDS)}"
    if kind == 'insert' and any(e.get('surface') != 'circular edge' for e in (a, b)):
        return 'An insert mate needs two circular rims'
    if kind == 'point on axis' and (ka, kb) != ('point', 'axis'):
        return 'Point on axis needs a point on the moving part and an axis on the target'
    if kind == 'flush' and (ka, kb) != ('plane', 'plane'):
        return 'Flush needs two flat faces'
    if kind in ('angle', 'parallel', 'perpendicular') and 'point' in (ka, kb):
        return f'An {kind} mate needs a direction on both sides: pick a flat face, a cylinder or an edge, not a sphere'
    if kind == 'concentric' and 'plane' in (ka, kb):
        return 'A concentric mate needs a round face, a circular or straight edge, or a sphere on both sides'
    if kind == 'tangent' and ka == kb == 'plane':
        return 'Two flat faces are not tangent: use coincident (face against face) or distance'
    return None


def residuals(mate, a, b, scale, signs):
    """The residuals of one mate between posed entities a and b (numpy arrays p, d and radius r): zero when it holds. Lengths are divided by `scale`.
    signs: the side each signed distance was on where the parts are drawn (so a distance keeps the part on the side it started)."""
    np = _np()
    kind, gap, angle, flip = mate['kind'], mate['distance'], mate['angle'], mate['flip']
    ka, kb = _pair(a, b)
    out = []
    if kind == 'insert':
        target = b['d'] * signs[0] * (-1 if flip else 1)
        return [*(a['d'] - target), *((a['p'] - b['p'] - b['d'] * gap) / scale)]
    if kind == 'flush':
        flip = not flip
    if kind == 'tangent':
        gap = gap + a['r'] + b['r']
    elif kind in ('coincident', 'concentric'):
        gap = 0.0
    if kind == 'parallel':
        return list(np.cross(a['d'], b['d']))
    if kind == 'perpendicular':
        return [float(np.dot(a['d'], b['d']))]
    if kind == 'angle':
        if ka == kb == 'plane':
            return [float(np.dot(a['d'], b['d'] if flip else -b['d'])) - math.cos(angle)]
        return [signs[0] * float(np.dot(a['d'], b['d'])) - math.cos(angle)]
    if ka == kb == 'plane':
        out += list(a['d'] - b['d'] if flip else a['d'] + b['d'])
        out.append((float(np.dot(a['p'] - b['p'], b['d'])) - gap) / scale)
        return out
    if 'plane' in (ka, kb):
        plane, other = (a, b) if ka == 'plane' else (b, a)
        if other['kind'] == 'axis':
            out.append(float(np.dot(other['d'], plane['d'])))
        out.append((float(np.dot(other['p'] - plane['p'], plane['d'])) - signs[0] * gap) / scale)
        return out
    if ka == kb == 'axis':
        out += list(np.cross(a['d'], b['d']))
        off = _off_axis(a['p'], b['p'], b['d'])
        if kind in ('distance', 'tangent'):
            out.append((float(np.linalg.norm(off)) - gap) / scale)
        else:
            out += list(off / scale)
        return out
    if 'axis' in (ka, kb):
        axis, other = (a, b) if ka == 'axis' else (b, a)
        off = _off_axis(other['p'], axis['p'], axis['d'])
        if kind in ('distance', 'tangent'):
            return [(float(np.linalg.norm(off)) - gap) / scale]
        return list(off / scale)
    off = a['p'] - b['p']
    if kind in ('distance', 'tangent'):
        return [(float(np.linalg.norm(off)) - gap) / scale]
    return list(off / scale)


def _signs(mate, a, b):
    """Which side of the other a signed mate starts on (+1 or -1)."""
    np = _np()
    ka, kb = _pair(a, b)
    if mate['kind'] in ('angle', 'insert') and not ka == kb == 'plane':
        return [1.0 if float(np.dot(a['d'], b['d'])) >= 0 else -1.0]
    if 'plane' in (ka, kb) and ka != kb:
        plane, other = (a, b) if ka == 'plane' else (b, a)
        side = float(np.dot(other['p'] - plane['p'], plane['d']))
        return [1.0 if side >= -1e-12 else -1.0]
    return [1.0]


def solve(entities, mates, moving, iterations=200, fixed=()):
    """entities: per mate (a, b) as dicts {kind, p, d, r} where the parts are drawn; mates: [{kind, from, to, distance, angle, flip}] with part indices
    (0 is the fixed part, 1..moving the parts that move). Returns {'poses': [(R, t, centre)] per moving part (x -> R (x - c) + c + t), 'freedom',
    'redundant', 'conditions', 'rank', 'errors': [largest residual per mate], 'iterations'}."""
    np = _np()
    for index, (mate, (a, b)) in enumerate(zip(mates, entities)):
        problem = check(mate['kind'], a, b)
        if problem:
            raise ValueError(f'Mate {index + 1}: {problem}')
        if mate['from'] == mate['to']:
            raise ValueError(f'Mate {index + 1} is between part {mate["from"]} and itself: a mate joins two different parts')
        for key in ('from', 'to'):
            if not 0 <= mate[key] <= moving:
                raise ValueError(f'Mate {index + 1}: part {mate[key]} does not exist (0 is the fixed part, 1 to {moving} the parts that move)')
    base = [({'kind': a['kind'], 'p': np.array(a['p'], float), 'd': None if a.get('d') is None else np.array(a['d'], float), 'r': float(a.get('r') or 0.0)},
             {'kind': b['kind'], 'p': np.array(b['p'], float), 'd': None if b.get('d') is None else np.array(b['d'], float), 'r': float(b.get('r') or 0.0)})
            for a, b in entities]
    points = [e['p'] for pair in base for e in pair]
    span = float(np.max(np.ptp(np.array(points), axis=0))) if points else 0.0
    scale = max(span, 1e-3)
    centres = []
    for part in range(1, moving + 1):
        own = [e['p'] for mate, pair in zip(mates, base) for key, e in zip(('from', 'to'), pair) if mate[key] == part]
        centres.append(np.mean(own, axis=0) if own else np.zeros(3))
    signs = [_signs(mate, a, b) for mate, (a, b) in zip(mates, base)]
    slots = {part: 6 * i for i, part in enumerate(p for p in range(1, moving + 1) if p not in fixed)}

    def posed(x, part, e):
        if part not in slots:
            return e
        k = slots[part]
        w, t = x[k:k + 3], x[k + 3:k + 6] * scale
        R, c = rotation(w), centres[part - 1]
        return {'kind': e['kind'], 'p': R @ (e['p'] - c) + c + t, 'd': None if e['d'] is None else R @ e['d'], 'r': e['r']}

    def each(x):
        return [residuals(mate, posed(x, mate['from'], a), posed(x, mate['to'], b), scale, sign) for mate, (a, b), sign in zip(mates, base, signs)]

    def F(x):
        return np.array([v for rows in each(x) for v in rows], float)

    def jacobian(x, f0):
        J = np.zeros((len(f0), len(x)))
        for i in range(len(x)):
            h = 1e-7
            step = x.copy()
            step[i] += h
            J[:, i] = (F(step) - f0) / h
        return J

    x = np.zeros(6 * len(slots))
    f = F(x)
    cost = float(f @ f)
    damping, used = 1e-3, 0
    for used in range(1, iterations + 1):
        if cost < 1e-28 or not slots:
            break
        J = jacobian(x, f)
        A, g = J.T @ J, J.T @ f
        improved = False
        for _ in range(12):
            try:
                dx = -np.linalg.solve(A + damping * (np.diag(np.diag(A)) + np.eye(len(x))), g)
            except np.linalg.LinAlgError:
                damping *= 10
                continue
            trial = x + dx
            ft = F(trial)
            ct = float(ft @ ft)
            if ct < cost:
                small = float(np.linalg.norm(dx)) < 1e-14
                x, f, cost = trial, ft, ct
                damping = max(damping / 5, 1e-12)
                improved = True
                if small:
                    improved = False
                break
            damping *= 6
        if not improved:
            break
    J = jacobian(x, f)
    values = np.linalg.svd(J, compute_uv=False) if J.size else np.zeros(0)
    rank = int(np.sum(values > RANK * max(1.0, float(values[0]) if len(values) else 1.0)))
    named = sum(conditions(mate['kind'], a, b) for mate, (a, b) in zip(mates, base))
    errors = [max((abs(v) for v in rows), default=0.0) for rows in each(x)]
    poses = []
    for part, centre in enumerate(centres, 1):
        if part in slots:
            k = slots[part]
            poses.append((rotation(x[k:k + 3]), x[k + 3:k + 6] * scale, centre))
        else:
            poses.append((np.eye(3), np.zeros(3), centre))
    return {'poses': poses, 'freedom': len(x) - rank, 'redundant': max(0, named - rank), 'conditions': named, 'rank': rank, 'errors': errors,
            'scale': scale, 'iterations': used}


def status(result):
    free, extra = result['freedom'], result['redundant']
    text = 'fully constrained' if free == 0 else f"under-constrained: {free} degree{'s' if free != 1 else ''} of freedom left"
    if extra:
        text += f"; {extra} condition{'s' if extra != 1 else ''} repeat{'s' if extra == 1 else ''} other mates"
    return text
