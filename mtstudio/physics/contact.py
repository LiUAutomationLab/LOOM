"""Contact between parts on the fitted mesh (fitted_fea.py): two parts that touch can press on each other, come apart and slide with friction.

The parts share the nodes where they touch; `split` gives each its own, and CalculiX solves the two faces against each other (face to face). Nothing holds a part
but its supports, the parts it is glued to and what presses on it: `unheld` finds the parts that would slide or fly off before anything is solved, and names them.
"""
from __future__ import annotations

import math
import re
from pathlib import Path

import numpy as np

STIFF = 5.0           # contact pressure for each mm the faces go into each other, as this many times the stiffness E / h of the elements there
STICK = 0.1           # the resistance to sliding before the friction limit, of that
STAGES = (.01, .1, 1.0)      # the whole load first meets faces this much softer, then stiffer ones up to STIFF: started at STIFF, a light load can chatter between open and closed and never settle
START = 1e-5          # mm: faces that touch at a point or along a line start this much into each other. CalculiX starts from nothing when no point of them is nearer than 1 / stiffness
TOUCH = 1e-3          # mm: nearer than this, two parts touch
SPARE = 0.01          # a part whose forces cannot be carried within this share of the largest force is not held


def pairs_at_faces(tets: np.ndarray, solid_row: np.ndarray, faces) -> dict:
    """{(row, row): [index of the shared faces]} from the faces two rows share, and the arrays behind them."""
    every = np.concatenate([tets[:, list(face)] for face in faces])
    owner = np.tile(np.arange(len(tets)), 4)
    _, first, back, count = np.unique(np.sort(every[:, :3], axis=1), axis=0, return_index=True, return_inverse=True, return_counts=True)
    order = np.argsort(back.ravel(), kind='stable')
    start = np.concatenate([[0], np.cumsum(count)[:-1]])[count == 2]
    one, two = order[start], order[start + 1]
    a, b = solid_row[owner[one]], solid_row[owner[two]]
    out = {}
    for x, y, p, q in zip(a.tolist(), b.tolist(), one.tolist(), two.tolist()):
        if x != y:
            out.setdefault((min(x, y), max(x, y)), []).append((p, q) if x < y else (q, p))
    return {key: np.array(rows) for key, rows in out.items()}


def split(nodes: np.ndarray, tets: np.ndarray, row: np.ndarray, contacts) -> tuple:
    """(nodes, tets, number of the node each came from) with a node of its own for each part where two parts are in contact. Parts that meet there and are glued keep one."""
    links = np.unique(np.stack([tets.ravel(), np.repeat(row, tets.shape[1])], 1), axis=0)
    start = np.concatenate([[0], np.cumsum(np.bincount(links[:, 0], minlength=len(nodes)))])
    touching = {frozenset(pair) for pair in contacts}
    new, origin, moved = tets.copy(), [np.arange(len(nodes))], {}
    count = len(nodes)
    for node in np.nonzero(np.diff(start) > 1)[0]:
        rows, groups = links[start[node]:start[node + 1], 1].tolist(), []
        for one in rows:
            mine = [group for group in groups if any(frozenset((one, other)) not in touching for other in group)]
            groups = [group for group in groups if group not in mine] + [sum(mine, []) + [one]]
        groups.sort(key=min)
        for group in groups[1:]:
            for one in group:
                moved[(int(node), one)] = count
            origin.append(np.array([node]))
            count += 1
    if moved:
        keys = np.array([node * (row.max() + 1) + one for node, one in moved])
        order = np.argsort(keys)
        mine = tets * (int(row.max()) + 1) + row[:, None]
        at = np.minimum(np.searchsorted(keys[order], mine), len(keys) - 1)
        hit = keys[order][at] == mine
        new[hit] = np.array(list(moved.values()))[order][at[hit]]
    origin = np.concatenate(origin)
    return nodes[origin], new, origin


def islands(count: int, tets: np.ndarray) -> np.ndarray:
    """Which piece each node is in: parts that only touch are separate pieces."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    links = tets[:, :1].repeat(9, axis=1).ravel(), tets[:, 1:].ravel()
    return connected_components(coo_matrix((np.ones(len(links[0])), links), shape=(count, count)), directed=False)[1]


def meets(one: list, two: list):
    """(place mm, direction out of the first part) where two parts touch at a point or along a line with their faces against each other; None when they do not touch, or
    only at a corner or an edge: what a sharp edge presses with has no true value."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepBndLib import BRepBndLib
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.Bnd import Bnd_Box
    from OCP.GeomAPI import GeomAPI_ProjectPointOnSurf
    from OCP.GeomLib import GeomLib
    from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    from OCP.gp import gp_Dir, gp_Pnt2d

    def box(shape):
        out = Bnd_Box()
        BRepBndLib.Add_s(shape, out)
        out.Enlarge(TOUCH)
        return out

    def normals(solid, at):
        """The directions out of the solid of its faces at this point."""
        out, walk, vertex = [], TopExp_Explorer(solid, TopAbs_FACE), BRepBuilderAPI_MakeVertex(at).Vertex()
        while walk.More():
            face = TopoDS.Face(walk.Current())
            walk.Next()
            if BRepExtrema_DistShapeShape(vertex, face).Value() > TOUCH:
                continue
            spot = GeomAPI_ProjectPointOnSurf(at, BRep_Tool.Surface_s(face))
            if not spot.NbPoints():
                continue
            way = gp_Dir()
            if GeomLib.NormEstim_s(BRep_Tool.Surface_s(face), gp_Pnt2d(*spot.LowerDistanceParameters()), 1e-7, way) < 3:      # works at the pole of a ball too
                out.append((-1.0 if face.Orientation() == TopAbs_REVERSED else 1.0) * np.array([way.X(), way.Y(), way.Z()]))
        return out

    for a in one:
        for b in two:
            if box(a).IsOut(box(b)):
                continue
            found = BRepExtrema_DistShapeShape(a, b)
            if not found.IsDone() or found.Value() > TOUCH:
                continue
            for number in range(1, min(found.NbSolution(), 20) + 1):
                at = found.PointOnShape1(number)
                for way in normals(a, at):
                    if any(way @ other < -0.999 for other in normals(b, at)):
                        return np.array([at.X(), at.Y(), at.Z()]), way
    return None


def _wrench(x, way):
    """(k, 6): the force and the torque about the origin of a unit push along `way` at x."""
    return np.concatenate([way, np.cross(x, way)], axis=1)


def _some(x: np.ndarray, most: int) -> np.ndarray:
    """At most this many of the points, with the outermost ones always among them."""
    if len(x) <= most:
        return np.arange(len(x))
    ways = np.array([(i, j, k) for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 0, 1) if (i, j, k) != (0, 0, 0)], float)
    return np.unique(np.concatenate([(x @ ways.T).argmax(axis=0), np.linspace(0, len(x) - 1, most).astype(int)]))


def unheld(mesh, held: np.ndarray, force: np.ndarray) -> tuple[list, list]:
    """(pieces that can slide or turn with nothing against it, pieces whose forces nothing can carry), taking every part as rigid: each piece as the rows in it.

    A contact can only push, and hold sideways with no more than friction times that push. When no set of such pushes balances the forces on a piece, it moves off:
    there is no answer to find, and a solver would run on until it gives up."""
    from scipy.optimize import linprog
    piece = islands(len(mesh.nodes), mesh.tets)
    many = piece.max() + 1
    size = float(np.linalg.norm(np.ptp(mesh.nodes, axis=0)))
    x = (mesh.nodes - mesh.nodes.mean(axis=0)) / size
    rows = [sorted(set(mesh.row[piece[mesh.tets[:, 0]] == n].tolist())) for n in range(many)]
    stops, columns, limits = [], [], []       # directions no piece can move in; what can carry a force, each with its limits
    for n in range(many):
        for axis in range(3):
            mine = np.nonzero(held[:, axis] & (piece == n))[0]
            if len(mine):
                found = _wrench(x[mine], np.tile(np.eye(3)[axis], (len(mine), 1)))
                _, scale, ways = np.linalg.svd(found, full_matrices=False)
                for way in ways[scale > 1e-6 * scale[0]]:
                    whole = np.zeros(6 * many)
                    whole[6 * n:6 * n + 6] = way
                    stops.append(whole)
                    columns += [whole, -whole]
                    limits += [None, None]
    cones = []
    for pair in mesh.pairs:
        at = (pair['at'] - mesh.nodes.mean(axis=0)) / size
        pick = _some(at, 1200)
        at, normal, one, two = at[pick], pair['normal'][pick], piece[mesh.faces[pair['a'][0], 0]], piece[mesh.faces[pair['b'][0], 0]]
        if one == two:
            continue
        side = np.cross(normal, np.eye(3)[np.abs(normal).argmin(axis=1)])
        side /= np.linalg.norm(side, axis=1)[:, None]
        ways = [-normal] + ([side, np.cross(normal, side)] if pair['friction'] else [])
        wrenches = []
        for way in ways:
            whole = np.zeros((len(at), 6 * many))
            whole[:, 6 * one:6 * one + 6], whole[:, 6 * two:6 * two + 6] = _wrench(at, way), -_wrench(at, way)
            wrenches.append(whole)
            stops.extend(whole)
        for turn in np.linspace(0, 2 * math.pi, 16, endpoint=False) if pair['friction'] else [0.0]:      # the edges of the friction cone
            lean = pair['friction'] / math.cos(math.pi / 16)
            cones.append(wrenches[0] + (lean * (math.cos(turn) * wrenches[1] + math.sin(turn) * wrenches[2]) if pair['friction'] else 0.0))
    stops = np.array(stops) if stops else np.zeros((1, 6 * many))
    _, scale, ways = np.linalg.svd(stops.T @ stops)
    loose = ways[scale < 1e-9 * max(scale[0], 1e-30)] if scale[0] > 0 else np.eye(6 * many)
    moving = [rows[n] for n in range(many) if len(loose) and np.abs(loose[:, 6 * n:6 * n + 6]).max() > 1e-3]
    if moving:
        return moving, []
    want = np.concatenate([np.concatenate([force[piece == n].sum(axis=0), np.cross(x[piece == n], force[piece == n]).sum(axis=0)]) for n in range(many)])
    largest = max(np.abs(want).max(), 1e-12)
    can = np.concatenate([np.array(columns).reshape(-1, 6 * many), *cones]).T
    count = can.shape[1]
    found = linprog(np.concatenate([np.zeros(count), np.ones(12 * many)]), A_eq=np.hstack([can, np.eye(6 * many), -np.eye(6 * many)]), b_eq=-want / largest, bounds=(0, None), method='highs')
    if found.status != 0:
        return [], []
    left = np.abs(found.x[count:count + 6 * many] - found.x[count + 6 * many:]).reshape(many, 6).max(axis=1)
    return [], [rows[n] for n in range(many) if left[n] > SPARE]


# ---- what CalculiX reads and writes ----------------------------------------------------------------------------------------------
def stages(mesh) -> tuple:
    """Faces that lie on each other need the stages; a touch at a point or along a line settles faster without, because only the faces round it are given."""
    return STAGES if any(not pair['point'] for pair in mesh.pairs) else (1.0,)


def _behavior(pair, k: float) -> tuple[list, list]:
    return ['*SURFACE BEHAVIOR, PRESSURE-OVERCLOSURE=LINEAR', f'{k:.9g}'], ['*FRICTION', f"{pair['friction']:.9g},{STICK * k:.9g}"] if pair['friction'] else []


def harder(mesh, stiffness: list, stage: int) -> list:
    """The cards at the start of a later stage: the same pairs, stiffer."""
    lines = []
    for index, (pair, k) in enumerate(zip(mesh.pairs, stiffness)):
        behavior, friction = _behavior(pair, stages(mesh)[stage] * k)
        lines += [f'*CHANGE SURFACE BEHAVIOR, INTERACTION=I{index}', *behavior, *([f'*CHANGE FRICTION, INTERACTION=I{index}', *friction] if friction else [])]
    return lines


def cards(mesh, stiffness: list) -> list:
    """The contact of every pair. stiffness: MPa/mm of each."""
    lines = []
    for index, (pair, k) in enumerate(zip(mesh.pairs, stiffness)):
        for name, side in (('A', pair['a']), ('B', pair['b'])):
            lines += [f'*SURFACE, NAME={name}{index}, TYPE=ELEMENT'] + [f'{element + 1},S{number + 1}' for element, number in mesh.face_at[side].tolist()]
        behavior, friction = _behavior(pair, stages(mesh)[0] * k)
        lines += [f'*SURFACE INTERACTION, NAME=I{index}', *behavior, *friction]
        lines += [f'*CONTACT PAIR, INTERACTION=I{index}, TYPE=SURFACE TO SURFACE', f'A{index},B{index}']
    return lines


def prints(mesh) -> list:
    out = ['*CONTACT FILE, FREQUENCY=9999', 'CDIS,CSTR']
    for index in range(len(mesh.pairs)):
        out += [f'*CONTACT PRINT, SLAVE=A{index}, MASTER=B{index}, FREQUENCY=9999', 'CF']
    return out


def _said(text: list, step: int | None = None) -> dict:
    """{pair: [force and torque, .., .., (area, normal, shear)]} at the end of a step (none: of the last) from the lines of job.dat."""
    out = {}
    for at, line in enumerate(text):
        if not line.strip().startswith('statistics for slave set') or step is not None and abs(float(line.split()[-1]) - step) > 1e-6:
            continue
        numbers = []
        for later in text[at + 1:at + 24]:
            try:
                found = [float(value) for value in later.split()]
            except ValueError:
                continue
            if found:
                numbers.append(found)
            if len(numbers) == 4:
                break
        if len(numbers) == 4:
            out[int(re.search(r'slave set A(\d+)', line).group(1))] = numbers
    return out


def totals(text: list, step: int) -> dict:
    """{pair: (area mm2, pressing force N, force along the face N)} at the end of a step."""
    return {pair: (rows[3][0], -rows[3][1], rows[3][2]) if np.isfinite(rows[3]).all() else (0.0, 0.0, 0.0) for pair, rows in _said(text, step).items()}


def read(folder: Path, mesh, moves: np.ndarray) -> list:
    """What every pair carries, in N, mm and MPa: [{'force' on the first part, 'normal', 'shear', 'area' closed, 'pressure' (n,) on the nodes of the first part's face, 'slip', 'gap'}]."""
    text = (folder / 'job.dat').read_text(encoding='utf-8', errors='replace').splitlines()
    said, field_ = _said(text), _pressure(folder / 'job.frd', len(mesh.nodes))
    out = []
    for index, pair in enumerate(mesh.pairs):
        total, _, _, (area, normal, shear) = said.get(index, ([0.0] * 6, None, None, (0.0, 0.0, 0.0)))
        if not np.isfinite([area, normal, shear]).all():      # no point of them presses: CalculiX prints the mean over none
            total, area, normal, shear = [0.0] * 6, 0.0, 0.0, 0.0
        mine = np.unique(mesh.faces[pair['a']])
        pressure = np.zeros(len(mesh.nodes))
        pressure[mine] = np.maximum(field_[mine, 3], 0.0)
        slip = np.linalg.norm(field_[mine, 1:3], axis=1)[pressure[mine] > 0].max(initial=0.0)
        gap = 0.0
        if len(pair['touch']):
            one, two = pair['touch'].T
            apart = moves[two] - moves[one]
            ways = np.zeros((len(mesh.nodes), 3))
            faces = mesh.faces[pair['a']]
            normals = np.cross(mesh.nodes[faces[:, 1]] - mesh.nodes[faces[:, 0]], mesh.nodes[faces[:, 2]] - mesh.nodes[faces[:, 0]])
            for corner in range(6):
                np.add.at(ways, faces[:, corner], normals)
            ways = ways[one] / np.maximum(np.linalg.norm(ways[one], axis=1), 1e-30)[:, None]
            open_ = np.einsum('nd,nd->n', apart, ways)
            gap = float(max(open_.max(), 0.0))
            if not pair['point']:
                closed = pressure[one] > 0
                slip = np.linalg.norm(apart - open_[:, None] * ways, axis=1)[closed].max(initial=0.0)
        out.append({'force': np.array(total[:3]), 'normal': -normal, 'shear': shear, 'area': area, 'pressure': pressure, 'slip': float(slip), 'gap': gap})
    return out


def edges(mesh, pairs: list) -> np.ndarray:
    """(k, 3) mm: where pressing ends, on the rim of the faces that press or between what presses and what is open. The stress there has no true value under a sharp edge."""
    out = []
    for pair, found in zip(mesh.pairs, pairs):
        faces, closed = mesh.faces[pair['a']], found['pressure'] > 0
        if not closed.any():
            continue
        sides = np.concatenate([faces[:, [0, 1, 3]], faces[:, [1, 2, 4]], faces[:, [2, 0, 5]]])
        _, at, count = np.unique(sides[:, 2], return_index=True, return_counts=True)
        rim = sides[at[count == 1]].ravel()
        some = closed[faces].any(axis=1) & ~closed[faces].all(axis=1)
        nodes = np.unique(np.concatenate([rim, faces[some].ravel()]))
        out.append(mesh.nodes[nodes[closed[nodes]]])
    return np.concatenate(out) if out else np.zeros((0, 3))


def _pressure(path: Path, count: int) -> np.ndarray:
    """(n, 6): opening, two slips, pressure and two shears on the nodes of the pressing faces; zero elsewhere."""
    out, reading = np.zeros((count, 6)), False
    with open(path, encoding='utf-8', errors='replace') as stream:
        for line in stream:
            head = line[:3]
            if head == ' -4':
                reading = line.split()[1] == 'CONTACT'
            elif head == ' -1' and reading:
                values = [float(line[at:at + 12]) for at in range(13, len(line.rstrip()) - 11, 12)]
                if int(line[3:13]) <= count:
                    out[int(line[3:13]) - 1, :len(values)] = values
    return out


def finished(path: Path, last: int) -> tuple[bool, int]:
    """(did the load come on in full, how many times the equations were solved), from the .sta file."""
    if not path.is_file():
        return False, 0
    rows = [line.split() for line in path.read_text(encoding='utf-8', errors='replace').splitlines()]
    rows = [row for row in rows if len(row) >= 7 and row[0].isdigit()]
    return bool(rows) and int(rows[-1][0]) == last and abs(float(rows[-1][5]) - 1) < 1e-6, sum(int(row[3]) for row in rows)
