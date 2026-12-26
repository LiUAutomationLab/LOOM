"""Bolts that are tightened, on the fitted mesh (fitted_fea.py).

A bolt is cut across its shank, between what holds its head and what holds its thread, and the two halves are pulled together by the force the person types. Then
that pull is locked, so the bolt keeps its length, and the working loads come on: the force in it is then an answer. The two sides of the cut stay flat on each
other; one more unknown, the reference, says how far they are pulled past each other: moved(upper) = moved(lower) - reference x axis, and the force on the reference
is the force in the bolt. (This is what CalculiX's own *PRE-TENSION SECTION is for, but with ten-node tetrahedra that gives another force than the one typed.)

The thread is not modelled: the bolt is glued where it is in the thread. Its stress is not checked, and nor are loosening, fatigue and stripping.
"""
from __future__ import annotations

import math

import numpy as np

THREAD = 0.7         # a hole narrower than this share of the screw is no thread for it (a tapped hole is drilled to about 0.8)
ALONG = 0.5          # a face holds the bolt along its axis when this much of its direction is along it (under a head, a cone)
MARGIN = 0.15        # the cut stays this share of the free length away from its ends


def _faces(solid) -> list:
    """[(the face, None or (point, axis, radius) of a cylinder with the material inside, direction out of the solid at a few points, those points)], in mm."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepGProp import BRepGProp_Face
    from OCP.GeomAbs import GeomAbs_Cylinder
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    from OCP.gp import gp_Pnt, gp_Vec
    out, walk = [], TopExp_Explorer(solid, TopAbs_FACE)
    while walk.More():
        face = TopoDS.Face(walk.Current())
        walk.Next()
        surface, normal_of = BRepAdaptor_Surface(face), BRepGProp_Face(face)
        a, b, c, d = surface.FirstUParameter(), surface.LastUParameter(), surface.FirstVParameter(), surface.LastVParameter()
        at, ways = [], []
        for u in np.linspace(a, b, 9):
            for v in np.linspace(c, d, 5):
                point, way = gp_Pnt(), gp_Vec()
                normal_of.Normal(float(u), float(v), point, way)
                if way.Magnitude() > 1e-12:
                    at.append((point.X(), point.Y(), point.Z()))
                    ways.append(np.array([way.X(), way.Y(), way.Z()]) / way.Magnitude())
        at, ways, round_ = np.array(at).reshape(-1, 3), np.array(ways).reshape(-1, 3), None
        if surface.GetType() == GeomAbs_Cylinder and len(at):
            cylinder = surface.Cylinder()
            line, spot = cylinder.Axis().Direction(), cylinder.Axis().Location()
            axis, point = np.array([line.X(), line.Y(), line.Z()]), np.array([spot.X(), spot.Y(), spot.Z()])
            out_ = at[0] - point - ((at[0] - point) @ axis) * axis
            if out_ @ ways[0] > 0:
                round_ = (point, axis, cylinder.Radius(), abs(b - a))
        out.append((face, round_, ways, at))
    return out


def shank(solids: list, row: int, contacts) -> dict:
    """Where the bolt `row` is free between its head and its thread: {'point' the middle, 'axis', 'radius', 'from', 'to' along the axis from that point}, mm.
    solids: [(solid, row)] with shared faces. contacts: the pairs that press."""
    from mtstudio.kernel.occ_compat import indexed_map_of_shape
    mine = [solid for solid, other in solids if other == row]
    if len(mine) != 1:
        raise ValueError('is not one solid')
    others = indexed_map_of_shape()
    whose = {}
    for solid, other in solids:
        if other != row:
            for face, *_ in _faces(solid):
                whose.setdefault(others.Add(face), set()).add(other)
    faces = _faces(mine[0])
    rounds = [r for _, r, _, _ in faces if r]
    if not rounds:
        raise ValueError('has no round shank')
    lines = []       # the axis with the most round length on it
    for point, axis, radius, turn in rounds:
        near = [r for r in rounds if abs(r[1] @ axis) > 1 - 1e-6 and np.linalg.norm(np.cross(r[0] - point, axis)) < 1e-3 * radius + 1e-3]
        lines.append((sum(r[3] for r in near), len(lines)))
    point, axis = rounds[max(lines)[1]][:2]
    bars, glued, holds = {}, [], []
    for face, round_, ways, at in faces:
        along = (at - point) @ axis
        low, high = float(along.min()), float(along.max())
        touches = whose.get(others.FindIndex(face), set())
        stuck = [other for other in touches if tuple(sorted((row, other))) not in contacts]
        if touches and (stuck or np.abs(ways @ axis).mean() > ALONG):
            holds.append((low, high))
        if round_ and abs(round_[1] @ axis) > 1 - 1e-6 and np.linalg.norm(np.cross(round_[0] - point, axis)) < 1e-3 * round_[2] + 1e-3:
            if stuck:
                glued.append((low, high))
            else:
                bars.setdefault(round(round_[2], 4), []).append((low, high, round_[3]))
    best = None
    for radius, parts in bars.items():
        stops = sorted({value for low, high, _ in parts for value in (low, high)} | {value for pair in glued for value in pair} | {value for pair in holds for value in pair})
        spans = []
        for low, high in zip(stops, stops[1:]):
            middle = (low + high) / 2
            whole = sum(turn for a, b, turn in parts if a <= middle <= b) > 2 * math.pi - 1e-3
            if high - low < 1e-3 or not whole or any(a < middle < b for a, b in glued):
                continue
            if any(b <= low + 1e-3 for _, b in holds) and any(a >= high - 1e-3 for a, _ in holds):
                if spans and abs(spans[-1][1] - low) < 1e-6:
                    spans[-1] = (spans[-1][0], high)
                else:
                    spans.append((low, high))
        for low, high in spans:
            if best is None or high - low > best[1] - best[0]:
                best = (low, high, radius)
    if best is None:
        raise ValueError('has no free round shank between what holds its head and what holds its thread')
    low, high, radius = best
    if not _filled(mine[0], point + (low + high) / 2 * axis):
        raise ValueError('is hollow')
    return {'point': point + (low + high) / 2 * axis, 'axis': axis, 'radius': radius, 'from': -(high - low) / 2, 'to': (high - low) / 2}


def _filled(solid, point) -> bool:
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.TopAbs import TopAbs_IN
    from OCP.gp import gp_Pnt
    return BRepClass3d_SolidClassifier(solid, gp_Pnt(*np.asarray(point, float).tolist()), 1e-6).State() == TopAbs_IN


def thread(screw, part) -> dict:
    """Is what these two solids (mm) share the thread of the screw in its hole: a ring between the hole and the round side of the screw, on one axis?
    {'mm3', 'screw' and 'hole' diameters, 'length' along the axis, 'at', 'axis'}, mm. ValueError with the reason when it is anything else."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.gp import gp_Pnt
    from mtstudio.physics.fitted_fea import _solids, _volume
    rounds = [(np.ptp(at @ found[1]), *found[:3]) for _, found, _, at in _faces(screw) if found]
    if not rounds:
        raise ValueError('has no round shank')
    shared = [piece for piece in _solids(BRepAlgoAPI_Common(screw, part).Shape()) if _volume(piece) > 1e-6]
    if not shared:
        raise ValueError('does not overlap it')
    _, point, axis, _ = max(rounds, key=lambda one: one[0])
    far = lambda x: np.linalg.norm(np.cross(x - point, axis), axis=1)
    on_axis = lambda way, spot: abs(way @ axis) > 1 - 1e-6 and np.linalg.norm(np.cross(spot - point, axis)) < 0.02
    slim = min((radius for length, spot, way, radius in rounds if on_axis(way, spot) and length > 0.5 * radius), default=0.0)      # the shank, not the head
    spots = np.concatenate([_on_edges(piece) for piece in shared])
    low, high = float((spots @ axis).min()), float((spots @ axis).max())
    ends = [gp_Pnt(*(point + (value - point @ axis) * axis).tolist()) for value in (low - 1, high + 1)]
    line = BRepBuilderAPI_MakeEdge(*ends).Edge()
    inner, outer = min(BRepExtrema_DistShapeShape(line, piece).Value() for piece in shared), float(far(spots).max())
    holes = [radius for radius, spot, way, at in _holes(part) if on_axis(way, spot) and (at @ axis).min() < high and (at @ axis).max() > low]
    if outer > slim + 0.02:
        raise ValueError('overlaps it with more than its shank')
    if not holes:
        beside = [np.linalg.norm(np.cross(spot - point, axis)) for radius, spot, way, at in _holes(part) if abs(way @ axis) > 1 - 1e-6 and (at @ axis).min() < high and (at @ axis).max() > low]
        raise ValueError(f'is {min(beside):.2g} mm beside the axis of its hole' if beside and min(beside) < slim else 'is not on the axis of a hole there')
    if inner < min(holes) - 0.02:
        raise ValueError('goes into solid material, beyond the hole')
    if inner < THREAD * outer:
        raise ValueError(f'is much wider than the hole ({2 * outer:.3g} mm in {2 * inner:.3g} mm), so it is no thread')
    return {'mm3': sum(_volume(piece) for piece in shared), 'screw': 2 * outer, 'hole': 2 * inner, 'length': high - low, 'at': (point + ((low + high) / 2 - point @ axis) * axis).tolist(), 'axis': axis.tolist()}


def _on_edges(shape) -> np.ndarray:
    """Points along every edge of a shape, mm."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    out, walk = [], TopExp_Explorer(shape, TopAbs_EDGE)
    while walk.More():
        curve = BRepAdaptor_Curve(TopoDS.Edge(walk.Current()))
        out += [(p.X(), p.Y(), p.Z()) for p in (curve.Value(float(u)) for u in np.linspace(curve.FirstParameter(), curve.LastParameter(), 17))]
        walk.Next()
    return np.array(out)


def _holes(part) -> list:
    """[(radius, point, axis, points on it)] of the round faces with the material outside."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Cylinder
    out = []
    for face, solid_side, ways, at in _faces(part):
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() == GeomAbs_Cylinder and solid_side is None and len(at):
            cylinder = surface.Cylinder()
            line, spot = cylinder.Axis().Direction(), cylinder.Axis().Location()
            out.append((cylinder.Radius(), np.array([spot.X(), spot.Y(), spot.Z()]), np.array([line.X(), line.Y(), line.Z()]), at))
    return out


def cut_to(part, screws: list):
    """The part with its holes widened to the screws in them: the screws keep their shape and the shared volume."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    for screw in screws:
        part = BRepAlgoAPI_Cut(part, screw).Shape()
    return part


def looks_like_one(solids: list, row: int) -> bool:
    """Is this part shaped and placed as a bolt or a screw: a solid round shank, a wider head that sits on another part, and another part on the shank or its far end?"""
    from mtstudio.kernel.occ_compat import indexed_map_of_shape
    mine = [solid for solid, other in solids if other == row]
    faces = _faces(mine[0]) if len(mine) == 1 else []
    rounds = [(np.ptp(at @ found[1]), found, at) for _, found, _, at in faces if found]
    if not rounds:
        return False
    _, (point, axis, radius, _), at = max(rounds, key=lambda one: one[0])
    whose = indexed_map_of_shape()
    for solid, other in solids:
        if other != row:
            for face, *_ in _faces(solid):
                whose.Add(face)
    out = lambda x: np.linalg.norm(np.cross(x - point, axis), axis=1).max(initial=0.0)
    middle = point + ((at - point) @ axis).mean() * axis
    if not 1.2 * radius < max(out(x) for *_, x in faces) < 4 * radius or not _filled(mine[0], middle):
        return False
    touching = [(np.abs(ways @ axis).mean() > ALONG and out(x) > 1.1 * radius, ((x - middle) @ axis).mean()) for face, _, ways, x in faces if whose.FindIndex(face)]
    return any(under for under, _ in touching) and any(not under or a * b < 0 for under, a in touching for head, b in touching if head)


def clamped(solids: list, row: int) -> list:
    """The pairs a bolt presses together, rows in order: they touch on a face across its axis, right round the bolt, between its two ends. A thread or a hole it only fills along its side is not one."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.occ_compat import indexed_map_of_shape
    mine = [face for solid, other in solids if other == row for face in _faces(solid)]
    rounds = [(np.ptp(at @ found[1]), *found[:3]) for _, found, _, at in mine if found]
    if not rounds:
        return []
    _, point, axis, radius = max(rounds, key=lambda one: one[0])
    along = np.concatenate([(at - point) @ axis for *_, at in mine])
    ends = [gp_Pnt(*(point + value * axis).tolist()) for value in (along.min(), along.max())]
    line, known, whose = BRepBuilderAPI_MakeEdge(*ends).Edge(), indexed_map_of_shape(), {}
    across = lambda face: along.min() - 1e-3 < ((_on_edges(face) - point) @ axis).mean() < along.max() + 1e-3      # between its two ends, not beyond its tip
    under = lambda both: row not in (both[0][0], both[1][0]) or np.linalg.norm(np.cross(_on_edges(both[0][1]) - point, axis), axis=1).max() > 1.1 * radius      # its head or nut, not the tip of its thread
    for solid, other in solids:
        for face, _, ways, _ in _faces(solid):
            whose.setdefault(known.Add(face), []).append((other, face, np.abs(ways @ axis).mean() > ALONG if len(ways) else False))
    out = set()
    for both in whose.values():
        if len(both) == 2 and both[0][0] != both[1][0] and both[0][2] and BRepExtrema_DistShapeShape(line, both[0][1]).Value() < 1.5 * radius and across(both[0][1]) and under(both):
            out.add(tuple(sorted((both[0][0], both[1][0]))))
    return sorted(out)


def halves(solid, found: dict) -> list:
    """The bolt as two solids, cut across the middle of its shank: the one the axis points out of first."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.BRepBndLib import BRepBndLib
    from OCP.Bnd import Bnd_Box
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    box = Bnd_Box()
    BRepBndLib.Add_s(solid, box)
    far = 2 * math.sqrt(box.SquareExtent())
    axis = found['axis']
    side = np.cross(axis, np.eye(3)[np.abs(axis).argmin()])
    side /= np.linalg.norm(side)
    corner = found['point'] - far * (side + np.cross(axis, side)) - 2 * far * axis
    below = BRepPrimAPI_MakeBox(gp_Ax2(gp_Pnt(*corner.tolist()), gp_Dir(*axis.tolist()), gp_Dir(*side.tolist())), 2 * far, 2 * far, 2 * far).Shape()
    return [BRepAlgoAPI_Common(solid, below).Shape(), BRepAlgoAPI_Cut(solid, below).Shape()]


def cards(cuts: list, count: int) -> list:
    """Before the steps: the extra nodes are count + 1 and on, each cut's reference last. The equations that hold its two sides together but for the pull."""
    lines = []
    for index, cut in enumerate(cuts):
        for low, high in cut['nodes'].tolist():
            for axis in range(3):
                lines += ['*EQUATION', '3', f"{high + 1},{axis + 1},1.,{low + 1},{axis + 1},-1.,{cut['ref'] + 1},1,{cut['axis'][axis]:.12g}"] if abs(cut['axis'][axis]) > 1e-12 else ['*EQUATION', '2', f'{high + 1},{axis + 1},1.,{low + 1},{axis + 1},-1.']
        lines += [f'*SURFACE, NAME=CUT{index}, TYPE=ELEMENT'] + [f'{element + 1},S{number + 1}' for element, number in cut['faces'].tolist()]
    return lines


def prints(cuts: list) -> list:
    return [line for index in range(len(cuts)) for line in (f'*SECTION PRINT, SURFACE=CUT{index}, NAME=N{index}, FREQUENCY=9999', 'SOF,SOM,SOAREA')]


def read(text: list, step: int) -> dict:
    """{cut: (area mm2, force N with + for a pull, shear N, torque N mm, bending N mm)} at the end of a step, from the lines of job.dat."""
    out = {}
    for at, line in enumerate(text):
        words = line.split()
        if words[:4] == ['statistics', 'for', 'surface', 'set'] and words[4].startswith('CUT') and abs(float(words[-1]) - step) < 1e-6:
            here = next(n for n in range(at, at + 30) if text[n].strip().startswith('area,'))
            out[int(words[4][3:])] = tuple(float(value) for value in next(row for row in text[here + 1:here + 4] if row.strip()).split())
    return out
