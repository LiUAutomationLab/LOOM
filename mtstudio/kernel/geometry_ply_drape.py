"""A woven ply laid on one face (gap audit TR-144, the part left for later): how the cloth shears, and the flat shape to cut.

The cloth is a fishnet: two families of threads that cannot stretch, pinned where they cross, free to turn at the pins. Two threads run straight over the
face from the start point (the shortest way over the face), one along the fibres and one square to them. Every other crossing is one cell from its two
neighbours, and that fixes it: it lies on two circles round them and on the face. The length of a cell is measured along the face, not across the chord.

A flat face, a cylinder and a cone roll out without any shear. Their flat pattern is worked out from the face itself, so it is exact, and the net is the
plain grid laid back on the face. Every other face takes the net, and its outline is read in the cells it passes through. Two checks stand behind that: no
point of the outline may lie in two places of the cloth, and the area of the cells over the face must be the area of the face.

Everything flat lies in the plane that touches the face at the start point, so a flat face gives its own outline in its own place."""
from __future__ import annotations

import csv
import io
import json
import math
from functools import lru_cache

import numpy as np

from mtstudio.kernel.ply_net import Cloth, Net, unit

MM = 1000.0
CELLS = 1200            # cells over the face when the cell size is left to the tool
MOST_CELLS = 20000
AREA_GAP = 0.03         # the cells over the face against the area of the face
BANDS = ('#2c7fb8', '#41b6c4', '#a1dab4', '#fee08b', '#fdae61')      # no shear to just under the limit, in fifths of it
OVER = '#d7301f'
TIPS = 'Move the start point, turn the fibres, or split the face and drape each piece'


def _at(p):
    return '(' + ', '.join(f'{c * MM + 0.0:.1f}' for c in p) + ') mm'


def _array(g):
    return np.array([g.X(), g.Y(), g.Z()])


# ---------------------------------------------------------------- the face
def one_face(recipe):
    """The one face of a surface; pieces of one and the same plane, cylinder ... are joined first."""
    from mtstudio.kernel.geometry_surface_recipes import faces
    from mtstudio.kernel.geometry_thicken import recipe_face
    shape = recipe_face(recipe)
    found = faces(shape)
    if len(found) > 1:
        from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
        merge = ShapeUpgrade_UnifySameDomain(shape, True, True, False)
        merge.Build()
        found = faces(merge.Shape())
    if len(found) != 1:
        raise ValueError(f'Drape ply lays a ply on one face, and this surface has {len(found)} faces. Drape them one by one, or make one face of them first')
    return found[0]


class Skin:
    """The surface under a face, also a little past its edges: how far a point stands off it, and its normal there."""

    def __init__(self, face):
        from OCP.BRep import BRep_Tool
        from OCP.BRepAdaptor import BRepAdaptor_Surface
        from OCP.BRepTools import BRepTools
        from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Plane, GeomAbs_Sphere, GeomAbs_Torus
        from OCP.TopAbs import TopAbs_FORWARD, TopAbs_REVERSED
        from mtstudio.kernel.occ_compat import occ_face
        self.sign = -1.0 if face.Orientation() == TopAbs_REVERSED else 1.0
        self.face = occ_face(face.Oriented(TopAbs_FORWARD))
        self.surface = BRep_Tool.Surface_s(self.face)
        self.box = BRepTools.UVBounds_s(self.face)
        adaptor = BRepAdaptor_Surface(self.face)
        kinds = {GeomAbs_Plane: 'plane', GeomAbs_Cylinder: 'cylinder', GeomAbs_Cone: 'cone', GeomAbs_Sphere: 'sphere', GeomAbs_Torus: 'torus'}
        self.kind = kinds.get(adaptor.GetType(), '')
        self.rolls_out = self.kind in ('plane', 'cylinder', 'cone')
        if self.kind == 'cylinder':
            self.radius = adaptor.Cylinder().Radius()
        elif self.kind == 'cone':
            self.radius, self.half = adaptor.Cone().RefRadius(), adaptor.Cone().SemiAngle()
        elif self.kind in ('sphere', 'torus'):
            body = adaptor.Sphere() if self.kind == 'sphere' else adaptor.Torus()
            frame = body.Position()
            self.centre, self.axis = _array(frame.Location()), _array(frame.Direction())
            self.out = self.sign * (1.0 if frame.Direct() else -1.0)
            self.radii = (0.0, body.Radius()) if self.kind == 'sphere' else (body.MajorRadius(), body.MinorRadius())
        u0, u1, v0, v1 = self.box
        wide = (u0 - (u1 - u0), u1 + (u1 - u0), v0 - (v1 - v0), v1 + (v1 - v0))
        self.bounds = tuple(own if abs(own) < 1e50 else far for own, far in zip(self.surface.Bounds(), wide))
        self._rims = self._near = self._class = None

    def value(self, u, v):
        return _array(self.surface.Value(u, v))

    def frame(self, u, v):
        """The point at (u, v), the two ways of growing u and v, and the normal of the face."""
        from OCP.gp import gp_Pnt, gp_Vec
        p, du, dv = gp_Pnt(), gp_Vec(), gp_Vec()
        self.surface.D1(u, v, p, du, dv)
        point, a, b = _array(p), _array(du), _array(dv)
        normal = np.cross(a, b)
        if math.sqrt(normal @ normal) <= 1e-9 * max(a @ a, b @ b):      # the pole of a dome: the normal a hair beside it
            step = 1e-5 * (self.box[3] - self.box[2])
            self.surface.D1(u, v + step if v + step <= self.box[3] else v - step, gp_Pnt(), du, dv)
            normal = np.cross(_array(du), _array(dv))
        return point, unit(a), unit(b), self.sign * unit(normal)

    def uv(self, p):
        """((u, v), distance) of the surface point square under p; (None, inf) where there is none."""
        from OCP.GeomAPI import GeomAPI_ProjectPointOnSurf
        from OCP.gp import gp_Pnt
        if self._near is None:
            self._near = GeomAPI_ProjectPointOnSurf()
            self._near.Init(self.surface, *self.bounds, 1e-10)
        self._near.Perform(gp_Pnt(*map(float, p)))
        if not self._near.NbPoints():
            return None, math.inf
        return self._near.LowerDistanceParameters(), self._near.LowerDistance()

    def rim(self, p):
        """((u, v), distance) of the nearest point on the edges where a free-form surface itself ends."""
        from OCP.GeomAPI import GeomAPI_ProjectPointOnCurve
        from OCP.gp import gp_Pnt
        u0, u1, v0, v1 = self.bounds
        if self._rims is None:
            self._rims = [] if self.surface.IsUClosed() else [(self.surface.UIso(u), v0, v1, lambda t, u=u: (u, t)) for u in (u0, u1)]
            self._rims += [] if self.surface.IsVClosed() else [(self.surface.VIso(v), u0, u1, lambda t, v=v: (t, v)) for v in (v0, v1)]
        best = (None, math.inf)
        for curve, low, high, where in self._rims:
            rows = [(math.dist(_array(curve.Value(t)), p), t) for t in (low, high)]
            try:
                found = GeomAPI_ProjectPointOnCurve(gp_Pnt(*map(float, p)), curve, low, high)
                if found.NbPoints():
                    rows.append((found.LowerDistance(), found.LowerDistanceParameter()))
            except Exception:      # a side drawn together to a point (the pole of a dome) has no length to land on
                pass
            gap, t = min(rows)
            if gap < best[1]:
                best = (where(t), gap)
        return best

    def over(self, p):
        """Whether p, a point of the surface, lies on the face itself and not in a hole or past the edge."""
        from OCP.IntTools import IntTools_FClass2d
        from OCP.TopAbs import TopAbs_OUT
        from OCP.gp import gp_Pnt2d
        if self._class is None:
            self._class = IntTools_FClass2d(self.face, 1e-9)
        uv, gap = self.uv(p)
        return uv is not None and gap < 1e-6 and self._class.Perform(gp_Pnt2d(*uv), True) != TopAbs_OUT

    def foot(self, p, reach):
        """(how far p stands off the surface along its normal, the normal there). Past the end of a free-form surface the plane that touches it there goes on:
        the cells at the edge of the face need a little more than the face. reach: a point further off than this is looked for there too."""
        if self.kind in ('sphere', 'torus'):
            rel = p - self.centre
            if self.kind == 'torus':
                rel = rel - self.radii[0] * unit(rel - (rel @ self.axis) * self.axis)
            size = math.sqrt(rel @ rel)
            return self.out * (size - self.radii[1]), self.out * rel / (size or 1.0)
        uv, gap = self.uv(p)
        if gap > reach:
            edge, off = self.rim(p)
            uv = edge if off < gap else uv
        if uv is None:
            return math.inf, np.zeros(3)
        q, _, _, normal = self.frame(*uv)
        return float((p - q) @ normal), normal


# ---------------------------------------------------------------- the outline of the face
def rims(skin):
    """The closed outlines of the face as lists of edges in order. The line where a dome closes on itself is no edge of it and is left out."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepTools import BRepTools_WireExplorer
    from OCP.TopAbs import TopAbs_WIRE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_wire
    loops, cut, wires = [], False, TopExp_Explorer(skin.face, TopAbs_WIRE)
    while wires.More():
        walk, edges = BRepTools_WireExplorer(occ_wire(wires.Current()), skin.face), []
        while walk.More():
            edges.append(walk.Current())
            walk.Next()
        if not skin.rolls_out:
            kept = [edge for edge in edges if not BRep_Tool.Degenerated_s(edge) and not BRep_Tool.IsClosed_s(edge, skin.face)]
            cut, edges = cut or len(kept) < len(edges), kept
        loops.append(edges)
        wires.Next()
    return _rejoined([edge for loop in loops for edge in loop]) if cut else [loop for loop in loops if loop]


def _ends(edge):
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.TopAbs import TopAbs_REVERSED
    curve = BRepAdaptor_Curve(edge)
    ends = [_array(curve.Value(t)) for t in (curve.FirstParameter(), curve.LastParameter())]
    return ends[::-1] if edge.Orientation() == TopAbs_REVERSED else ends


def _rejoined(edges):
    """Edges end to end in closed loops."""
    left, loops = [(edge, *_ends(edge)) for edge in edges], []
    while left:
        loop = [left.pop(0)]
        while math.dist(loop[-1][2], loop[0][1]) > 1e-6:
            k = next((k for k, row in enumerate(left) if math.dist(row[1], loop[-1][2]) <= 1e-6), None)
            if k is None:
                raise ValueError('Drape ply: the outline of this face does not close. Repair the surface first')
            loop.append(left.pop(k))
        loops.append([row[0] for row in loop])
    return loops


def walked(edge, step):
    """Places along an edge (its parameters) in the way the outline goes, both ends in, evenly spread and no further apart than step."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GCPnts import GCPnts_AbscissaPoint, GCPnts_UniformAbscissa
    from OCP.TopAbs import TopAbs_REVERSED
    curve = BRepAdaptor_Curve(edge)
    count = min(240, max(13, 1 + math.ceil(GCPnts_AbscissaPoint.Length_s(curve) / step)))
    spread = GCPnts_UniformAbscissa(curve, count)
    if spread.IsDone() and spread.NbPoints() > 1:
        params = [spread.Parameter(k) for k in range(1, spread.NbPoints() + 1)]
    else:
        params = list(np.linspace(curve.FirstParameter(), curve.LastParameter(), count))
    return params[::-1] if edge.Orientation() == TopAbs_REVERSED else params


# ---------------------------------------------------------------- the faces that roll out
class RollOut:
    """A plane, a cylinder or a cone rolled out flat: (u, v) of the face to x along the fibres and y across them, and back."""

    def __init__(self, skin, start, fibre):
        self.skin, (self.u0, self.v0) = skin, start
        _, along_u, along_v, normal = skin.frame(*start)
        across = np.cross(normal, fibre)
        self.turn = np.array([[along_u @ fibre, along_v @ fibre], [along_u @ across, along_v @ across]])
        if skin.kind == 'cone':
            self.slope = math.sin(skin.half)
            self.tip = -skin.radius / self.slope      # the v where the cone comes to its tip
            self.away, self.way = abs(self.v0 - self.tip), math.copysign(1.0, self.v0 - self.tip)
            if self.away < 1e-6:
                raise ValueError('The start point is the tip of the cone. Click beside the tip')

    def flat(self, u, v):
        if self.skin.kind == 'cone':
            angle, away = (u - self.u0) * abs(self.slope), abs(v - self.tip)
            a, b = away * math.sin(angle), self.way * (away * math.cos(angle) - self.away)
        else:
            a, b = (u - self.u0) * (self.skin.radius if self.skin.kind == 'cylinder' else 1.0), v - self.v0
        return self.turn @ np.array([a, b])

    def back(self, x, y):
        a, b = self.turn.T @ np.array([x, y])
        if self.skin.kind != 'cone':
            return self.u0 + a / (self.skin.radius if self.skin.kind == 'cylinder' else 1.0), self.v0 + b
        along = self.away + self.way * b
        low, high = self.skin.box[:2]
        turns = [self.u0 + (math.atan2(a, along) + k * 2 * math.pi) / abs(self.slope) for k in (0, 1, -1)]
        return min(turns, key=lambda u: max(low - u, u - high, 0.0)), self.tip + self.way * math.hypot(a, along)

    def segments(self, edge, step):
        """The edge rolled out: a line or an arc where it is one, a smooth curve through points where it is not."""
        from OCP.BRep import BRep_Tool
        from OCP.BRepAdaptor import BRepAdaptor_Curve2d
        from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Line
        from OCP.TopAbs import TopAbs_REVERSED
        if BRep_Tool.Degenerated_s(edge):      # the tip of a cone: no length
            return []
        curve = BRepAdaptor_Curve2d(edge, self.skin.face)
        ends = [curve.FirstParameter(), curve.LastParameter()]
        first, last = ends[::-1] if edge.Orientation() == TopAbs_REVERSED else ends

        def flat(t):
            p = curve.Value(t)
            return self.flat(p.X(), p.Y())
        kind = curve.GetType()
        if self.skin.kind == 'plane' and kind == GeomAbs_Circle:
            return _round(flat, first, last)
        if kind == GeomAbs_Line:
            p, q = curve.Value(first), curve.Value(last)
            if self.skin.kind != 'cone' or abs(p.X() - q.X()) < 1e-9:
                return [('line', flat(first), flat(last))]
            if abs(p.Y() - q.Y()) < 1e-9 * (1 + abs(p.Y())):
                return _round(flat, first, last)
        return [('curve', [flat(t) for t in walked(edge, step)])]


def _round(flat, first, last):
    """A piece of a circle: one arc, two when it is close to half round or more, or the whole circle."""
    a, q, m, r, b = (flat(first + (last - first) * k / 4) for k in range(5))
    if math.dist(a, b) < 1e-9:
        return [('circle', (a + m) / 2, math.dist(a, m) / 2)]
    return [('arc', a, q, m), ('arc', m, r, b)] if _arc(a, m, b)[2] > 3 else [('arc', a, m, b)]


# ---------------------------------------------------------------- flat outlines: loops of ('line', a, b), ('arc', a, on it, b), ('circle', centre, radius), ('curve', points)
def _arc(a, m, b):
    """The arc from a over m to b: (centre, the angle it starts at, how far it turns, radius, 1 to the left or -1 to the right)."""
    (ax, ay), (bx, by), (cx, cy) = a, m, b
    d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    squares = [x * x + y * y for x, y in (a, m, b)]
    x = (squares[0] * (by - cy) + squares[1] * (cy - ay) + squares[2] * (ay - by)) / d
    y = (squares[0] * (cx - bx) + squares[1] * (ax - cx) + squares[2] * (bx - ax)) / d
    angle = lambda p: math.atan2(p[1] - y, p[0] - x)
    start, turn = angle(a), (angle(b) - angle(a)) % (2 * math.pi)
    left = (angle(m) - start) % (2 * math.pi) < turn
    return np.array([x, y]), start, turn if left else 2 * math.pi - turn, math.hypot(ax - x, ay - y), 1.0 if left else -1.0


def ring(loop, dense=32):
    """The points round a loop, the first not repeated."""
    points = []
    for seg in loop:
        if seg[0] == 'line':
            points.append(seg[1])
        elif seg[0] == 'curve':
            points += seg[1][:-1]
        elif seg[0] == 'circle':
            points += [seg[1] + seg[2] * np.array([math.cos(t), math.sin(t)]) for t in np.linspace(0, 2 * math.pi, 4 * dense, endpoint=False)]
        else:
            centre, start, turn, radius, way = _arc(*seg[1:])
            points += [centre + radius * np.array([math.cos(start + way * turn * k / dense), math.sin(start + way * turn * k / dense)]) for k in range(dense)]
    return np.array(points)


def signed_area(points):
    x, y = points[:, 0], points[:, 1]
    return float((x * np.roll(y, -1) - np.roll(x, -1) * y).sum() / 2)


def _turned(loop, left):
    """The loop going left round (the outline) or right round (a hole)."""
    if (signed_area(ring(loop)) > 0) == left:
        return loop
    back = {'line': lambda s: ('line', s[2], s[1]), 'arc': lambda s: ('arc', s[3], s[2], s[1]), 'curve': lambda s: ('curve', s[1][::-1]), 'circle': lambda s: s}
    return [back[seg[0]](seg) for seg in loop[::-1]]


def inside(points, rings):
    """Which of the points lie in the outline and in none of the holes."""
    keep = np.zeros(len(points), bool)
    for one in rings:
        for (x0, y0), (x1, y1) in zip(one, np.roll(one, -1, axis=0)):
            if y0 != y1:
                crossed = (points[:, 1] < y0) != (points[:, 1] < y1)
                keep ^= crossed & (points[:, 0] < x0 + (points[:, 1] - y0) * (x1 - x0) / (y1 - y0))
    return keep


# ---------------------------------------------------------------- the drape
def _start(skin, at, middle, size):
    """(u, v) of the start point: the click, else the middle of the face."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.gp import gp_Pnt
    u0, u1, v0, v1 = skin.box
    if not at and skin.kind in ('cylinder', 'cone'):      # the middle of a round face lies on its axis
        return (u0 + u1) / 2, (v0 + v1) / 2
    near = BRepExtrema_DistShapeShape(BRepBuilderAPI_MakeVertex(gp_Pnt(*(at or middle))).Vertex(), skin.face)
    if not near.IsDone() or not near.NbSolution():
        raise ValueError('Drape ply found no start point on the face. Click one')
    if at and near.Value() > 0.02 * size:
        raise ValueError(f'The start point {_at(at)} is not on the face. Click a point on it')
    spot = _array(near.PointOnShape2(1))
    u, v = skin.uv(spot)[0] or skin.rim(spot)[0]
    if skin.kind in ('cylinder', 'cone'):
        u = min((u + k * 2 * math.pi for k in (0, 1, -1, 2, -2)), key=lambda w: max(u0 - w, w - u1, 0.0))
    return u, v


@lru_cache(maxsize=32)
def drape(key):
    """One ply worked out: its flat loops, the cells over the face with their shear, and where it all lies. key: the request as JSON (surface, at, way, angle, cell)."""
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from mtstudio.kernel.geometry_surfaces_curves import face_mesh
    ask = json.loads(key)
    skin = Skin(one_face(ask['surface']))
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(skin.face, props, 1e-7)
    area = props.Mass()
    bounds = np.array(face_mesh(skin.face)['bounds'])
    size = math.dist(bounds[:3], bounds[3:])
    cell = ask['cell'] or math.sqrt(area / CELLS)
    if area / cell ** 2 > MOST_CELLS:
        raise ValueError(f'A cell of {cell * MM:.3g} mm makes more than {MOST_CELLS} cells on this face. Give at least {math.sqrt(area / MOST_CELLS) * MM:.2g} mm')
    if cell > math.sqrt(area) / 4:
        raise ValueError(f'A cell of {cell * MM:.3g} mm is too large for this face. Give at most {math.sqrt(area) / 4 * MM:.2g} mm')
    start = _start(skin, ask['at'], list(_array(props.CentreOfMass())), size)
    origin, _, _, normal = skin.frame(*start)
    way = unit(np.array(ask['way'], float))
    along = way - (way @ normal) * normal
    if math.sqrt(along @ along) < 0.02:
        raise ValueError('The 0 degree direction must run along the face at the start point. This one has no length, or points straight out of the face')
    along = unit(along)
    fibre = math.cos(ask['angle']) * along + math.sin(ask['angle']) * np.cross(normal, along)

    loops = rims(skin)
    if not loops:
        raise ValueError('The face closes on itself and has no edge, so no flat ply covers it. Split it first')
    if skin.rolls_out:
        roll = RollOut(skin, start, fibre)
        flat = [[seg for edge in loop for seg in roll.segments(edge, cell / 2)] for loop in loops]
    else:
        edges = [[(edge, _places(edge, cell / 2)) for edge in loop] for loop in loops]
        net = Net(skin, origin, fibre, cell, [p for loop in edges for _, points in loop for p in points], 2000 + 4 * int(area / cell ** 2))
        cells = net.cells()
        flat = _read_in(net, cells, edges)
    flat.sort(key=lambda loop: -abs(signed_area(ring(loop))))
    flat = [_turned(loop, k == 0) for k, loop in enumerate(flat)]
    rings = [ring(loop) for loop in flat]

    # the cells over the face, each with the share of it that lies there
    (i0, j0), (i1, j1) = np.floor(rings[0].min(axis=0) / cell).astype(int), np.ceil(rings[0].max(axis=0) / cell).astype(int)
    keys = [(int(i), int(j)) for i in range(i0, i1) for j in range(j0, j1)]
    spots = np.array([[(i + (a + 0.5) / 4) * cell, (j + (b + 0.5) / 4) * cell] for i, j in keys for a in range(4) for b in range(4)])
    used = [(key, float(part)) for key, part in zip(keys, inside(spots, rings).reshape(len(keys), 16).mean(axis=1)) if part > 0]
    if skin.rolls_out:
        cells, whole = {}, abs(signed_area(rings[0])) - sum(abs(signed_area(hole)) for hole in rings[1:])
        for (i, j), _ in used:
            uv = [roll.back(x * cell, y * cell) for x, y in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1), (i + 0.5, j + 0.5))]
            cells[(i, j)] = (np.array([skin.value(*one) for one in uv[:4]]), math.pi / 2, skin.frame(*uv[4])[3])
        gap = 0.005
    else:
        missing = [(key, part) for key, part in used if key not in cells]
        if missing:
            (i, j), share = missing[0][0], sum(part for _, part in missing) / sum(part for _, part in used) * 100
            spot = min(net.nodes, key=lambda node: (node[0] - i) ** 2 + (node[1] - j) ** 2)
            raise ValueError(f'The net does not reach {max(share, 1):.0f} % of the face, near {_at(net.nodes[spot][0])}. The cloth folds there. {TIPS}')
        whole, gap = sum(part * math.sin(cells[key][1]) for key, part in used) * cell ** 2, AREA_GAP
    if abs(whole / area - 1) > gap:
        raise ValueError(f'The cloth worked out covers {whole / area * 100:.1f} % of the face, so it does not lie on it once and is not given. {TIPS}, or give a smaller cell')
    rows = [{'i': i, 'j': j, 'part': part, 'shear': abs(math.pi / 2 - cells[(i, j)][1]), 'corners': cells[(i, j)][0], 'normal': cells[(i, j)][2],
             'at': [float(c) for c in cells[(i, j)][0].mean(axis=0)]} for (i, j), part in used]
    return {'loops': flat, 'rings': rings, 'cells': rows, 'cell': cell, 'area': area, 'size': size, 'origin': origin, 'normal': normal, 'fibre': fibre,
            'across': np.cross(normal, fibre)}


def _places(edge, step):
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    curve = BRepAdaptor_Curve(edge)
    return [_array(curve.Value(t)) for t in walked(edge, step)]


def _read_in(net, cells, loops):
    """The outlines of the face in the cloth. loops: for each outline its edges, each with points along it."""
    if not cells:
        raise ValueError('The cloth cannot follow the face at the start point: the cells are too large for how much it curves there. Give a smaller cell, or move the start point')
    cloth, flat, lost, seen = Cloth(net, cells), [], [], 0
    for loop in loops:
        row = []
        for _, along in loop:
            points = []
            for p in along:
                places, seen = cloth.places(p), seen + 1
                if not places:
                    lost.append(p)
                    continue
                if any(math.dist(places[0], other) > 0.5 * net.cell for other in places[1:]):
                    raise ValueError(f'The cloth would meet itself near {_at(p)}: the face goes too far round for one piece. Split it and drape each piece')
                points.append(places[0])
            row.append(('curve', points))
        flat.append(row)
    if lost:
        raise ValueError(f'The net does not reach {max(1, len(lost) / seen * 100):.0f} % of the edge of the face, first near {_at(lost[0])}. The cloth folds before it gets there. {TIPS}')
    for row in flat:      # one corner, read once from each of its two edges
        for a, b in zip(row, row[1:] + row[:1]):
            a[1][-1] = b[1][0] = (a[1][-1] + b[1][0]) / 2
    return flat


# ---------------------------------------------------------------- what the tool gives back
def flat_profile(found):
    """The outline of the flat ply, holes in, as a closed profile in the plane that touches the face at the start point."""
    put = lambda p: [round(float(c), 12) for c in found['origin'] + p[0] * found['fibre'] + p[1] * found['across']]
    loops, samples = [], []
    for loop, points in zip(found['loops'], found['rings']):
        row = []
        for seg in loop:
            if seg[0] == 'circle':
                row.append({'kind': 'circle', 'center': put(seg[1]), 'radius': float(seg[2])})
            elif seg[0] == 'curve':
                row.append({'kind': 'spline', 'points': [put(p) for p in seg[1]], 'closed': len(loop) == 1})
            elif seg[0] == 'arc':
                row.append({'kind': 'arc', 'a': put(seg[1]), 'm': put(seg[2]), 'b': put(seg[3])})
            else:
                row.append({'kind': 'line', 'a': put(seg[1]), 'b': put(seg[2])})
        loops.append(row)
        samples.append([put(p) for p in [*points, points[0]]])
    first = samples[0][:-1]
    thin = first if len(first) <= 128 else [first[i * len(first) // 128] for i in range(128)]
    return {'points': [{'coordinates': p} for p in thin], 'closed': True, 'representation': 'flat pattern of a ply', 'loops': loops,
            'normal': [float(c) for c in found['normal']], 'samples': samples}


def net_surface(found, lock):
    """The cells on the face as one surface, each coloured by its shear: blue none, orange close to the limit, red past it. Drawn just off the face."""
    from importlib.metadata import version
    shown = [row for row in found['cells'] if row['part'] >= 0.5] or found['cells']
    bands = [[] for _ in range(len(BANDS) + 1)]
    for row in shown:
        bands[len(BANDS) if row['shear'] > lock else min(len(BANDS) - 1, int(row['shear'] / lock * len(BANDS)))].append(row)
    normals = {(row['i'], row['j']): row['normal'] for row in shown}
    lean = max((float(np.linalg.norm(np.cross(normal, normals[near]))) for (i, j), normal in normals.items() for near in ((i + 1, j), (i, j + 1)) if near in normals), default=0.0)
    lift = 0.5 * found['cell'] * lean + 0.0005 * found['size']      # the middle of a cell hangs this much under the curve of the face
    vertices, triangles, ends, tints = [], [], [], []
    for band, colour in zip(bands, (*BANDS, OVER)):
        for row in band:
            middle, base = row['corners'].mean(axis=0), len(vertices)
            vertices += [[round(float(c), 7) for c in middle + 0.94 * (p - middle) + lift * row['normal']] for p in row['corners']]
            triangles += [[base, base + 1, base + 2], [base, base + 2, base + 3]]
        if band:
            tints.append([len(ends), colour])
            ends.append(len(triangles))
    points = np.array(vertices)
    return {'backend': 'Open CASCADE / cadquery-ocp ' + version('cadquery-ocp'), 'status': 'valid', 'valid': True, 'kind': 'net of a ply', 'closed': False, 'representation': 'net of a ply',
            'face_count': len(ends), 'area': found['area'], 'bounds': [*points.min(axis=0).tolist(), *points.max(axis=0).tolist()], 'vertices': vertices, 'triangles': triangles,
            'face_ends': ends, 'face_tints': tints}


def request(raw):
    from mtstudio.kernel.geometry_kernel import _num, _point
    from mtstudio.kernel.geometry_thicken import surface_recipe
    at = [list(_point(p, 'at')) for p in raw.get('at') or []]
    if len(at) > 1:
        raise ValueError('Drape ply: click one start point')
    given = lambda name, default: default if raw.get(name) is None else raw[name]
    return {'surface': surface_recipe(raw['surface']), 'at': at[0] if at else None, 'way': [_num(given(name, default), name) for name, default in (('dx', 1.0), ('dy', 0.0), ('dz', 0.0))],
            'angle': _num(given('angle', 0.0), 'angle'), 'cell': _num(given('cell', 0.0), 'cell', nonnegative=True)}


def worked_out(ask):
    return drape(json.dumps(ask, sort_keys=True, separators=(',', ':')))


def op_ply_drape(raw):
    from mtstudio.kernel.geometry_kernel import _num
    from mtstudio.kernel.geometry_sheet import base
    ask, thickness = request(raw), _num(raw.get('thickness') or 0.00025, 'thickness', positive=True)
    lock = _num(math.radians(40) if raw.get('lockingAngle') is None else raw['lockingAngle'], 'lockingAngle', positive=True)
    found = worked_out(ask)
    profile = flat_profile(found)
    plane = {'origin': [float(c) for c in found['origin']], 'normal': profile['normal']}
    try:
        solid = base({'profile': profile, 'plane': plane, 'thickness': thickness, 'bendRadius': thickness, 'kFactor': 0.44})
    except ValueError as problem:
        raise ValueError(f'The flat pattern crosses itself, so this ply cannot be cut from one piece. {TIPS}') from problem
    solid['sheet']['along'] = [float(c) for c in found['fibre']]      # the DXF lies with the fibres along its x axis (geometry_sheet._flat_drawing)
    solid['drape'] = {**ask, 'lock': lock}      # the shear table works it out again from this
    area = solid['volume'] / thickness
    worst = max(found['cells'], key=lambda row: row['shear'])
    share = sum(row['part'] for row in found['cells'] if row['shear'] > lock) / sum(row['part'] for row in found['cells']) * 100
    degrees = lambda angle: f'{math.degrees(angle):.1f} deg'
    solid['properties'] = {'Description': f"Flat ply, {thickness * MM:g} mm, fibres at {math.degrees(ask['angle']):g} deg", 'Flat area': f'{area * 1e6:.1f} mm2', 'Face area': f"{found['area'] * 1e6:.1f} mm2",
                           'Largest shear': degrees(worst['shear']), 'Locking angle': degrees(lock), 'Past the locking angle': f'{share:.1f} % of the ply', 'Cell': f"{found['cell'] * MM:.3g} mm"}
    if worst['shear'] > lock:
        solid['warnings'] = [f"The cloth shears {degrees(worst['shear'])} near {_at(worst['at'])}. {max(share, 0.1):.1f} % of the ply is past the locking angle of {degrees(lock)} and will wrinkle there. "
                             'Move the start point, turn the fibres, or split the face and drape each piece']
    return {'solid': solid, 'net': net_surface(found, lock), 'profile': profile, 'maxShear': float(worst['shear']), 'area': area}


def shear_table(meshes):
    """The shear of every cell of every draped ply as CSV."""
    out = io.StringIO()
    write = csv.writer(out)
    write.writerow(['Part', 'Along fibres', 'Across fibres', 'X mm', 'Y mm', 'Z mm', 'Share on the face', 'Shear deg', 'Past the locking angle'])
    draped = [(number, mesh) for number, mesh in enumerate(meshes, 1) if isinstance(mesh.get('drape'), dict)]
    if not draped:
        raise ValueError('There is no draped ply in the model: make one with Drape ply')
    for number, mesh in draped:
        for row in worked_out({name: value for name, value in mesh['drape'].items() if name != 'lock'})['cells']:
            write.writerow([mesh.get('label') or mesh.get('id') or f'Part {number}', row['i'], row['j'], *[f'{c * MM + 0.0:.3f}' for c in row['at']], f"{row['part']:.2f}",
                            f"{math.degrees(row['shear']):.2f}", 'yes' if row['shear'] > mesh['drape']['lock'] else ''])
    return out.getvalue().encode('utf-8-sig')
