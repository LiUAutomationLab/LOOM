"""A patch for an opening that runs over more than one face of a moulded part (gap audit 2026-12-13, TR-142): a window round the corner of a box, say.

The person clicks one sharp edge of the opening. From there the rim is followed over the faces it lies in, back to where it began. Every face of the part that
the rim lies in (a skin) gets its own patch, on that face carried on; two skins share the line of the corner between them."""
from __future__ import annotations

import math

from mtstudio.kernel.geometry_model_options import _add, _cross, _dot, _mul, _sub, _unit

WHAT = 'Mould with openings'
LONGEST, STEPS = 60, 20000      # edges in a rim, and places looked at to find it


def _ends(edge):
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from mtstudio.kernel.geometry_construct import _xyz
    curve = BRepAdaptor_Curve(edge)
    a, b = curve.FirstParameter(), curve.LastParameter()
    return _xyz(curve.Value(a)), _xyz(curve.Value(b)), _xyz(curve.Value((a + b) / 2))


class _Rims:
    """The sharp outward edges of a part, with the two faces of each and what meets at their ends."""

    def __init__(self, part):
        from OCP.BRepClass3d import BRepClass3d_SolidClassifier
        from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_IN
        from OCP.TopExp import TopExp, TopExp_Explorer
        from OCP.gp import gp_Pnt
        from mtstudio.kernel.geometry_construct import surface_point
        from mtstudio.kernel.occ_compat import indexed_map_of_shape, occ_edge, occ_face, shape_ancestor_map
        self.part, self.faces, self.edges, self.at = part, indexed_map_of_shape(), {}, {}
        TopExp.MapShapes_s(part, TopAbs_FACE, self.faces)
        owners, names = shape_ancestor_map(), indexed_map_of_shape()
        TopExp.MapShapesAndAncestors_s(part, TopAbs_EDGE, TopAbs_FACE, owners)
        for k in range(1, owners.Size() + 1):
            edge, pair = occ_edge(owners.FindKey(k)), []
            for face in owners.FindFromIndex(k):
                index = self.faces.FindIndex(face)
                if index not in pair:
                    pair.append(index)
            if len(pair) != 2:      # a seam, or the point of a cone
                continue
            start, end, middle = _ends(edge)
            a, b = (surface_point(occ_face(self.faces.FindKey(f)), middle)[1] for f in pair)
            sharp = False
            if _dot(a, b) < 1 - 1e-4:      # outward: the place beside the edge, off one face and behind the other, is air
                spot = _add(middle, _mul(2e-6, _unit(_sub(a, b))))
                sharp = BRepClass3d_SolidClassifier(part, gp_Pnt(*spot), 1e-9).State() != TopAbs_IN
            ends = [self._corner(names, edge, first) for first in (True, False)]
            self.edges[k] = {'edge': edge, 'faces': pair, 'sharp': sharp, 'ends': ends, 'spots': (start, end), 'middle': middle}
            for end in set(ends):
                self.at.setdefault(end, []).append(k)

    @staticmethod
    def _corner(names, edge, first):
        from OCP.TopExp import TopExp
        from mtstudio.kernel.occ_compat import occ_edge
        vertex = TopExp.FirstVertex_s(edge) if first else TopExp.LastVertex_s(edge)
        return names.Add(vertex)

    def face(self, index):
        from mtstudio.kernel.occ_compat import occ_face
        return occ_face(self.faces.FindKey(index))

    def nearest(self, point):
        from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
        from OCP.BRepExtrema import BRepExtrema_DistShapeShape
        from OCP.gp import gp_Pnt
        spot = BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex()
        sharp = [k for k, row in self.edges.items() if row['sharp']]
        if not sharp:
            return None
        return min(sharp, key=lambda k: BRepExtrema_DistShapeShape(spot, self.edges[k]['edge']).Value())

    def _next(self, k, corner, wall, skin):
        """The edges the rim may go on with at a corner: [(edge, the side of the opening there, the skin there)]."""
        beside = {f: {g for other in self.at[corner] for g in self.edges[other]['faces'] if f in self.edges[other]['faces']} for f in (wall, skin)}
        for other in self.at[corner]:
            row = self.edges[other]
            if other == k or not row['sharp']:
                continue
            for a, b in (row['faces'], row['faces'][::-1]):      # a: the side of the opening, b: the skin
                if (a == wall or a in beside[wall]) and (b == skin or b in beside[skin]) and a != skin and b != wall:
                    yield other, a, b

    def rims(self, first):
        """Every closed rim through an edge: [[(edge, skin, corner it starts from, side of the opening)]]."""
        steps = 0
        for wall, skin in (self.edges[first]['faces'], self.edges[first]['faces'][::-1]):
            start, end = self.edges[first]['ends']
            stack = [([(first, skin, start, wall)], end, wall)]
            while stack and steps < STEPS:
                steps += 1
                path, corner, side = stack.pop()
                if corner == start:
                    yield path
                    continue
                if len(path) >= LONGEST:
                    continue
                been = {item[2] for item in path}
                for other, a, b in self._next(path[-1][0], corner, side, path[-1][1]):
                    ends = self.edges[other]['ends']
                    far = ends[1] if ends[0] == corner else ends[0]
                    if (far == start or far not in been) and all(item[0] != other for item in path):
                        stack.append(([*path, (other, b, corner, a)], far, a))


def _line(a, b):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
    from OCP.gp import gp_Pnt
    return BRepBuilderAPI_MakeEdge(gp_Pnt(*a), gp_Pnt(*b)).Edge()


def _ring(edges):
    """One closed wire of edges in any order, or None."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeWire
    from mtstudio.kernel.occ_compat import list_of_shape
    maker, rows = BRepBuilderAPI_MakeWire(), list_of_shape()
    for edge in edges:
        rows.Append(edge)
    maker.Add(rows)
    return maker.Wire() if maker.IsDone() and maker.Wire().Closed() else None


def _spot(rims, path, k):
    edge, _, corner, _ = path[k]
    row = rims.edges[edge]
    return row['spots'][0 if row['ends'][0] == corner else 1]


def _skins(rims, path):
    """The patches of a rim, one on every skin it lies in; None when the skins do not close with straight corners."""
    from mtstudio.kernel.geometry_construct import planar
    from mtstudio.kernel.geometry_mould_shutoff import _loop_face
    breaks = {}      # (skin, skin) -> the corners of the rim where it goes from one to the other
    for k, (_, skin, _, _) in enumerate(path):
        before = path[k - 1][1]
        if before != skin:
            breaks.setdefault(tuple(sorted((before, skin))), []).append(_spot(rims, path, k))
    loops = {}
    for edge, skin, _, _ in path:
        loops.setdefault(skin, []).append(rims.edges[edge]['edge'])
    if all(len(spots) == 2 for spots in breaks.values()):
        joins = [(pair, *spots) for pair, spots in breaks.items()]
    elif len(breaks) == 3 and len(loops) == 3 and all(len(spots) == 1 for spots in breaks.values()):      # over the corner of a box: the three skins meet in one point
        try:
            planes = [planar(rims.face(skin)) for skin in loops]
        except ValueError:
            return None
        (p, a), (q, b), (r, c) = planes
        volume = _dot(a, _cross(b, c))
        if abs(volume) < 1e-6:
            return None
        tip = _mul(1 / volume, _add(_add(_mul(_dot(p, a), _cross(b, c)), _mul(_dot(q, b), _cross(c, a))), _mul(_dot(r, c), _cross(a, b))))
        joins = [(pair, spots[0], tip) for pair, spots in breaks.items()]
    else:
        return None
    for pair, start, end in joins:
        line = _line(start, end)
        if not all(_on(rims.face(skin), [_add(start, _mul(k / 4, _sub(end, start))) for k in (1, 2, 3)]) for skin in pair):
            return None      # the corner between these skins is not straight
        for skin in pair:
            loops[skin].append(line)
    found = []
    for skin, edges in loops.items():
        wire = _ring(edges)
        if wire is None:
            return None
        found.append(_loop_face(wire, rims.face(skin)))
    return found


def _on(face, points):
    from OCP.BRep import BRep_Tool
    from OCP.GeomAPI import GeomAPI_ProjectPointOnSurf
    from OCP.gp import gp_Pnt
    surface = BRep_Tool.Surface_s(face)
    return all(GeomAPI_ProjectPointOnSurf(gp_Pnt(*p), surface).LowerDistance() < 1e-6 for p in points)


def _smallest(rims, first, sides=None):
    """(area, patches, rim) of the smallest way to close a rim through an edge with patches that lie in the open; None when there is none."""
    from mtstudio.kernel.geometry_plastic_halves import area_of, common
    best = None
    for path in rims.rims(first):
        if sides is not None and any(item[3] not in sides for item in path):
            continue
        patches = _skins(rims, path)
        size = sum(area_of(patch) for patch in patches or [])
        if patches and (best is None or size < best[0]) and sum(area_of(common(patch, rims.part)) for patch in patches) < 1e-3 * size:
            best = (size, patches, path)
    return best


def rim_patches(part, point):
    """The patches for the opening whose rim runs along the sharp edge nearest a click: in that rim, and in the one at the other side of the wall, so that the
    steel in the opening is a piece of its own."""
    rims = _Rims(part)
    first = rims.nearest(point)
    place = ', '.join(f'{c * 1000:g}' for c in point)
    if first is None or math.dist(point, rims.edges[first]['middle']) > 1e3:
        raise ValueError(f'{WHAT}: no sharp edge of an opening near {place} mm')
    best = _smallest(rims, first)
    if best is None:
        raise ValueError(f'{WHAT}: the edge at {place} mm is not the rim of an opening that can be closed. Click a sharp edge of the opening, on the outside or the inside of the wall. '
                         'The corners it runs over must be straight and sharp')
    sides, used = {item[3] for item in best[2]}, {item[0] for item in best[2]}
    for k, row in rims.edges.items():
        if row['sharp'] and k not in used and len(sides & set(row['faces'])) == 1:
            other = _smallest(rims, k, sides)
            if other is not None:
                return [*best[1], *other[1]]
    return best[1]
