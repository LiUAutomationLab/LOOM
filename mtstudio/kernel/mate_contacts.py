"""Where the bodies of an assembly touch: the round axes they share and the flat faces that lie on each other (gap audit AS-160, "Find mates").

The faces of a body are read once, in the coordinates of its own file, and kept by the body's shape: ten copies of a screw are read once. A body
standing in the assembly is (faces, rotation, shift). `between(a, b)` compares two of them with numpy and gives the contacts, each with the
conditions it would put on the moving part, as rows over (turn, shift): `Held` counts how many of them are new and says what motion is left.

Lengths are metres, as in the kernel. Nothing here changes a model."""
from __future__ import annotations

import math
from collections import OrderedDict

import numpy as np

NEAR = 5e-6         # two planes, or two axes, this close are the same one: half of what a part may shift
TURN = 1e-5         # the sine of the angle within which two directions are the same
FULL = math.radians(170)        # a round face goes at least half way round: the rounding of a corner is no axis to mate to
GRID = 40
_kept: OrderedDict = OrderedDict()


# ---------------------------------------------------------------- the faces of one body, in its own coordinates
def faces_of(spec) -> dict:
    """{'flat': [{p, n, area, face, row}], 'round': [{p, d, r, low, high, inward, rows}]} of a shape. A round face that is cut in pieces, or goes on
    in the far wall, is one: `rows` holds its pieces."""
    from mtstudio.kernel.face_provenance import spec_hash
    from mtstudio.kernel.named_faces import faces_of as named
    key = spec_hash(spec)
    if key in _kept:
        _kept.move_to_end(key)
        return _kept[key]
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    flat, rounds = [], {}
    for row in named(spec):
        if row['kind'] == 'flat':
            plane = BRepAdaptor_Surface(row['face'], True).Plane()
            p, n = _xyz(plane.Location()), _xyz(plane.Axis().Direction())
            n = n if float(np.dot(n, row['normal'])) > 0 else -n
            flat.append({'p': p, 'n': n, 'area': row['area_mm2'] * 1e-6, 'face': row['face'], 'row': row})
        elif row['kind'] in ('round', 'wall'):
            surface = BRepAdaptor_Surface(row['face'], True)
            cylinder = surface.Cylinder()
            p, d, r = _xyz(cylinder.Axis().Location()), _xyz(cylinder.Axis().Direction()), cylinder.Radius()
            if d.sum() < -1e-9 or (abs(d.sum()) < 1e-9 and d[np.argmax(np.abs(d))] < 0):
                d, turned = -d, True
            else:
                turned = False
            low, high = sorted(-value if turned else value for value in (surface.FirstVParameter(), surface.LastVParameter()))
            foot = p - d * float(np.dot(p, d))      # the point of the axis nearest the origin: one for every face on the axis
            along = float(np.dot(p, d))
            whose = (tuple(np.round(foot, 7)), tuple(np.round(d, 6)), round(r, 7), row['kind'] == 'wall')
            found = rounds.setdefault(whose, {'p': foot, 'd': d, 'r': r, 'low': math.inf, 'high': -math.inf, 'inward': row['kind'] == 'wall', 'angle': {}, 'rows': []})
            found['low'], found['high'] = min(found['low'], low + along), max(found['high'], high + along)
            band = (round(low + along, 5), round(high + along, 5))
            found['angle'][band] = found['angle'].get(band, 0.0) + surface.LastUParameter() - surface.FirstUParameter()
            found['rows'].append((low + along, high + along, row))
    out = {'flat': flat, 'round': [item for item in rounds.values() if max(item['angle'].values()) > FULL and item['r'] > 1e-4]}
    out['n'], out['p'] = _rows([item['n'] for item in flat]), _rows([item['p'] for item in flat])
    out['axis'], out['foot'] = _rows([item['d'] for item in out['round']]), _rows([item['p'] for item in out['round']])
    _kept[key] = out
    while len(_kept) > 1000:
        _kept.popitem(last=False)
    return out


def _rows(items):
    return np.array(items, float).reshape(-1, 3)


def _xyz(item):
    return np.array([item.X(), item.Y(), item.Z()])


def _outline(flat):
    """The edges of a flat face as straight pieces in its own plane: (x axis, y axis, starts, ends). Inside is told by how many of them a ray
    crosses, so holes need nothing special."""
    if 'edges' not in flat:
        from OCP.BRep import BRep_Tool
        from OCP.BRepAdaptor import BRepAdaptor_Curve
        from OCP.GeomAbs import GeomAbs_Line
        from mtstudio.kernel.geometry_joint_options import _edges_of
        x = np.cross(flat['n'], [1.0, 0.0, 0.0] if abs(flat['n'][0]) < 0.8 else [0.0, 1.0, 0.0])
        x /= np.linalg.norm(x)
        y, starts, ends, circles = np.cross(flat['n'], x), [], [], []
        for edge in _edges_of(flat['face']):
            if BRep_Tool.Degenerated_s(edge):
                continue
            curve = BRepAdaptor_Curve(edge)
            first, last = curve.FirstParameter(), curve.LastParameter()
            count = 1 if curve.GetType() == GeomAbs_Line else 32
            points = np.array([_xyz(curve.Value(first + (last - first) * i / count)) for i in range(count + 1)]) - flat['p']
            points = np.stack([points @ x, points @ y], axis=1)
            starts.append(points[:-1])
            ends.append(points[1:])
        flat['edges'] = (x, y, np.concatenate(starts) if starts else np.zeros((0, 2)), np.concatenate(ends) if ends else np.zeros((0, 2)))
    return flat['edges']


def _inside(points, starts, ends):
    """Which of the points (n, 2) are inside the outline."""
    x, y = points[:, :1], points[:, 1:]
    ay, by = starts[:, 1], ends[:, 1]
    crosses = (ay > y) != (by > y)
    rise = np.where(np.abs(by - ay) < 1e-15, 1.0, by - ay)
    at = starts[:, 0] + (y - ay) * (ends[:, 0] - starts[:, 0]) / rise
    return (crosses & (x < at)).sum(axis=1) % 2 == 1


def _shared_area(a, pose_a, b, pose_b) -> float:
    """How much of two flat faces in one plane lies on each other (square metres), from a grid of points over the part both could cover."""
    ax, ay, start_a, end_a = _outline(a)
    bx, by, start_b, end_b = _outline(b)
    if not len(start_a) or not len(start_b):
        return 0.0
    (turn_a, shift_a), (turn_b, shift_b) = pose_a, pose_b
    ax, ay, origin = turn_a @ ax, turn_a @ ay, turn_a @ a['p'] + shift_a
    bx, by, other = turn_b @ bx, turn_b @ by, turn_b @ b['p'] + shift_b

    def on_a(points):
        there = other + points[:, :1] * bx + points[:, 1:] * by - origin
        return np.stack([there @ ax, there @ ay], axis=1)
    start_b, end_b = on_a(start_b), on_a(end_b)
    low = np.maximum(np.minimum(start_a.min(0), end_a.min(0)), np.minimum(start_b.min(0), end_b.min(0)))
    high = np.minimum(np.maximum(start_a.max(0), end_a.max(0)), np.maximum(start_b.max(0), end_b.max(0)))
    if (high - low).min() <= 1e-6:
        return 0.0
    # off the middle of each square: a face drawn on round numbers has no point of the grid on its edge
    steps = [low[i] + (high[i] - low[i]) * (np.arange(GRID) + 0.4871) / GRID for i in (0, 1)]
    points = np.stack(np.meshgrid(*steps), axis=-1).reshape(-1, 2)
    both = _inside(points, start_a, end_a) & _inside(points, start_b, end_b)
    return float(both.mean() * np.prod(high - low))


def rim(flat, pose, at, way):
    """A point on a circle round the axis (at, way) that bounds the flat face, in the face's own coordinates, or None. The smallest one: the hole."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_Circle
    from mtstudio.kernel.geometry_joint_options import _edges_of
    turn, shift = pose
    found = []
    for edge in _edges_of(flat['face']):
        curve = BRepAdaptor_Curve(edge)
        if curve.GetType() != GeomAbs_Circle:
            continue
        off = turn @ _xyz(curve.Circle().Location()) + shift - at
        if np.linalg.norm(off - way * float(np.dot(off, way))) < NEAR:
            found.append((curve.Circle().Radius(), tuple(_xyz(curve.Value((curve.FirstParameter() + curve.LastParameter()) / 2)))))
    return min(found)[1] if found else None


# ---------------------------------------------------------------- two bodies
def between(a: dict, b: dict, loose: bool = False) -> list[dict]:
    """The contacts of two standing bodies ({'faces', 'pose': (rotation, shift)}): {kind, p, d (world), area, a, b (the faces)}. The kinds:
      on       two flat faces against each other
      in       a round part in a round hole
      holes    two holes in line, one carrying the other on
      stacked  two round parts in line, one standing on the other
    loose: one of them is a fastener, whose thread may be wider than the hole it is in."""
    out = []
    (turn_a, shift_a), (turn_b, shift_b) = a['pose'], b['pose']
    fa, fb = a['faces'], b['faces']
    if len(fa['n']) and len(fb['n']):
        na, pa, nb, pb = fa['n'] @ turn_a.T, fa['p'] @ turn_a.T + shift_a, fb['n'] @ turn_b.T, fb['p'] @ turn_b.T + shift_b
        against = na @ nb.T < -1 + 1e-6
        gap = np.abs((pa * na).sum(1)[:, None] - na @ pb.T)
        for i, j in zip(*np.nonzero(against & (gap < NEAR * 2))):
            if np.linalg.norm(np.cross(na[i], nb[j])) > TURN:
                continue
            one, other = fa['flat'][i], fb['flat'][j]
            area = _shared_area(one, a['pose'], other, b['pose'])
            if area > max(1e-6, 0.005 * min(one['area'], other['area'])):
                middle = turn_a @ (np.array(one['row']['point']) / 1000) + shift_a
                out.append({'kind': 'on', 'p': middle, 'd': na[i], 'area': area, 'a': one, 'b': other})
    if len(fa['axis']) and len(fb['axis']):
        da, pa, db, pb = fa['axis'] @ turn_a.T, fa['foot'] @ turn_a.T + shift_a, fb['axis'] @ turn_b.T, fb['foot'] @ turn_b.T + shift_b
        for i, j in zip(*np.nonzero(np.abs(da @ db.T) > 1 - 1e-6)):
            if np.linalg.norm(np.cross(da[i], db[j])) > TURN:
                continue
            off = pb[j] - pa[i]
            along = float(np.dot(off, da[i]))
            if np.linalg.norm(off - along * da[i]) > NEAR:
                continue
            one, other = fa['round'][i], fb['round'][j]
            same = float(np.dot(da[i], db[j])) > 0
            low, high = (other['low'] + along, other['high'] + along) if same else (along - other['high'], along - other['low'])
            shared = min(one['high'], high) - max(one['low'], low)
            kind = _fit(one, other, shared, loose)
            if kind:
                start, end = max(one['low'], low), min(one['high'], high)
                where = ((start + end) / 2 - along) * (1 if same else -1)
                out.append({'kind': kind, 'p': pa[i] + da[i] * (start + end) / 2, 'd': da[i], 'area': max(shared, 0.0) * 2 * math.pi * min(one['r'], other['r']),
                            'a': {**one, 'row': _piece(one, (start + end) / 2)}, 'b': {**other, 'row': _piece(other, where)}})
    return out


def _piece(item, at):
    """The piece of a round face nearest a place along its axis, the larger one of two as near."""
    return min(item['rows'], key=lambda row: (round(max(row[0] - at, at - row[1], 0.0), 6), -row[2]['area_mm2']))[2]


def _fit(one, other, shared, loose):
    """What two round faces on one axis are to each other, or None."""
    if one['inward'] != other['inward']:
        hole, pin = (one, other) if one['inward'] else (other, one)
        room = hole['r'] - pin['r']
        tight = -0.35 * pin['r'] if loose else -5e-5
        return 'in' if tight <= room <= max(1e-3, 0.25 * hole['r']) and shared > min(1e-3, 0.2 * min(one['high'] - one['low'], other['high'] - other['low'])) else None
    if abs(shared) > 5e-5:      # they do not meet end to end
        return None
    if one['inward']:
        return 'holes' if abs(one['r'] - other['r']) <= 0.35 * max(one['r'], other['r']) else None
    return 'stacked'


# ---------------------------------------------------------------- what the contacts take away from a part
class Held:
    """The motions of one part that are taken: rows over (turn about the part's middle, shift), the turns scaled by the part's size."""

    def __init__(self, middle, size):
        self.middle, self.size, self.basis = np.asarray(middle, float), max(float(size), 1e-3), np.zeros((0, 6))

    def rows(self, kind, p, d):
        x = np.cross(d, [1.0, 0.0, 0.0] if abs(d[0]) < 0.8 else [0.0, 1.0, 0.0])
        x /= np.linalg.norm(x)
        y, arm = np.cross(d, x), (np.asarray(p) - self.middle) / self.size
        turn = lambda way: np.concatenate([way, np.zeros(3)])
        shift = lambda way: np.concatenate([np.cross(arm, way), way])
        rows = [turn(x), turn(y)]
        if kind != 'on':
            rows += [shift(x), shift(y)]
        if kind in ('on', 'insert'):
            rows.append(shift(d))
        return rows

    def _new(self, rows):
        basis = self.basis
        for row in rows:
            rest = row - basis.T @ (basis @ row)
            rest = rest - basis.T @ (basis @ rest)
            size = np.linalg.norm(rest)
            if size > 1e-3 * max(np.linalg.norm(row), 1e-9):
                basis = np.vstack([basis, rest / size])
        return basis

    def gain(self, kind, p, d) -> int:
        return len(self._new(self.rows(kind, p, d))) - len(self.basis)

    def take(self, kind, p, d):
        self.basis = self._new(self.rows(kind, p, d))

    @property
    def left(self) -> int:
        return 6 - len(self.basis)

    def words(self) -> str:
        """What the part can still do: "held", "can still turn about its Z axis" ..."""
        if not self.left:
            return 'held'
        if self.left == 6:
            return 'not held by anything'
        full = np.linalg.svd(self.basis)[2][len(self.basis):]      # the motions that are left: rows of (turn, shift)
        sizes, ways = np.linalg.svd(full[:, :3])[1:] if len(full) else ([], [])
        turns = sum(size > 1e-6 for size in sizes)
        slides = self.left - turns
        _, kept, mixed = np.linalg.svd(full[:, :3].T)
        still = mixed[turns:] @ full      # combinations without a turn: the straight moves
        axis = _axis_word(ways[0]) if turns == 1 else ''
        said = []
        if turns:
            said.append(f'turn about {axis}' if turns == 1 else f'turn in {turns} ways')
        if slides == 1:
            said.append(f'slide along {_axis_word(still[0][3:])}')
        elif slides:
            said.append(f'slide in {slides} directions')
        return 'can still ' + ' and '.join(said)


def _axis_word(way) -> str:
    way = np.asarray(way, float) / max(np.linalg.norm(way), 1e-12)
    for word, index in (('X', 0), ('Y', 1), ('Z', 2)):
        if abs(way[index]) > 1 - 1e-6:
            return word
    return 'a tilted axis'
