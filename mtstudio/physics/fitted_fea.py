"""Linear stress of solid parts on a fitted mesh: the exact solid in curved ten-node tetrahedra, solved by CalculiX.

    model = FittedModel([{'shape': TopoDS_Shape, 'material': SolidMaterial, 'id': 'plate'}])
    model.support(at, normal=None, radius=None, dofs=(1, 1, 1))   # the same places as solid_fea.VoxelModel takes
    model.load(at, force, normal=None, radius=None)               # spread evenly over the area of the chosen faces
    result = model.solve(gravity=1.0, modes=1)                    # on two meshes, the second finer; result.peak_change is how much the peak moved

Two programs do the work, each run as a program of its own with files in and files out, never imported and never shipped with Studio (both are GPL):
Gmsh makes the mesh and CalculiX CrunchiX (ccx) solves it. `programs()` finds them:
    Gmsh        MT_GMSH, or the `gmsh` script beside this Python (pip install gmsh==4.15.2), or `gmsh` on PATH
    CalculiX    MT_CALCULIX, or a folder calculix-* beside the project folder, or `ccx` on PATH

Units outside are SI like solid_fea; the files use mm, N, MPa and tonnes. Several solids that touch are bonded: they share the mesh where they
meet. Two that are said to `press` are not: they push, come apart and slide with friction (contact.py). What this is not: no yielding, no large movement, no shells. Stress at a perfectly sharp inside corner, or at the edge of a held
face, has no true value: it grows with every finer mesh, and then the peak does not settle.
"""
from __future__ import annotations

import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from mtstudio.language.mt_cancel import BuildCancelled, stopped
from mtstudio.physics import bolts, contact
from mtstudio.physics.solid_fea import GRAVITY, SolidMaterial, Unsupported, _von_mises

MM = 1000.0
COARSE_ELEMENTS = 7000        # the first mesh aims at about this many tetrahedra before small radii add theirs
MAX_COARSE = 22000            # buckling and thermal stress, which solve more than once: a first mesh above this is made again with larger elements
MAX_GROUP = 70000             # the same for stress, of one part or a group: parts with many small faces need it (a moulded housing 56 000)
MAX_CONTACT = 30000           # with contact the equations are solved 10 to 30 times, twice as slowly with friction, so its first mesh is smaller
MAX_CONTACT_FINE = 60000      # and its later ones
MAX_GROUP_FINE = 130000       # and its second. Measured here on one thread: 89 000 took 94 s and 3.5 GB, 144 000 took 296 s and 7.2 GB
PRESSED = 4                   # elements across half the width of a place where parts press at a point or along a line
SHARP = 25.0                  # degrees two faces turn at an inside corner before it counts as sharp
FINER = 2.5                   # and its elements round the highest stresses are this many times smaller on each later mesh
LEAST_AROUND = 6              # a group too large for that gets at least this many elements round a full circle, and says so
MAX_FINE = 75000              # the second mesh may always be this large: about 350 000 unknowns, about a minute and some GB with the direct solver
REFINE = 1.6                  # the second mesh: elements this many times smaller
AROUND = (12, 20)             # elements round a full circle on the first and second mesh, so small radii get small elements
BALANCE = 1e-3      # supports against loads, of the load
FREE = 0.01                   # a part held by nothing: its forces must balance, and its holds stay unloaded, within this share of the largest force
SOLVE_SECONDS = 9.6e-8        # one solve takes at most about this times the elements to the power 1.9 (a solid block of parts; a slender one half)
SOLVE_BYTES = 1.02e3          # and about this times the elements to the power 1.35 of memory
SETTLED = 0.05                # the peak stress has settled when the finer mesh moves it by no more than this
TIME_LIMIT = 600              # seconds for one run of either program
LOOSE = 0.5                   # mm: a corner whose edges end further apart than this is made again before parts are joined
HEAL = 0.05                   # mm: and nothing moves more than this
MESH_TIME = 240               # seconds in all for the tries at one mesh
FACES = ((0, 2, 1, 6, 5, 4), (0, 1, 3, 4, 8, 7), (1, 2, 3, 5, 9, 8), (0, 3, 2, 7, 9, 6))   # the faces of a ten-node tetrahedron, outward, corners then mid-sides
EDGES = ((0, 1, 4), (1, 2, 5), (0, 2, 6), (0, 3, 7), (1, 3, 8), (2, 3, 9))


class MissingProgram(ValueError):
    """Gmsh or CalculiX is not on this computer."""


# ---- the two programs --------------------------------------------------------------------------------------------------
def _gmsh_command() -> list | None:
    given = os.environ.get('MT_GMSH')
    if given:
        return [sys.executable, given] if _is_script(Path(given)) else [given]
    beside = Path(sys.executable).parent
    for script in (beside / 'gmsh', beside / 'Scripts' / 'gmsh'):
        if script.is_file():
            return [sys.executable, str(script)] if _is_script(script) else [str(script)]
    found = shutil.which('gmsh')
    return [found] if found else None


def _is_script(path: Path) -> bool:
    try:
        with open(path, 'rb') as stream:
            return stream.read(2) == b'#!'
    except OSError:
        return False


def _ccx_command() -> list | None:
    given = os.environ.get('MT_CALCULIX')
    if given:
        return [given]
    project = Path(__file__).resolve().parents[2]
    for folder in sorted(project.parent.glob('calculix-*'), reverse=True):
        for name in ('ccx_i4_static.exe', 'ccx_static.exe', 'ccx.exe', 'ccx'):
            if (folder / name).is_file():
                return [str(folder / name)]
    found = shutil.which('ccx') or shutil.which('ccx_static')
    return [found] if found else None


_VERSIONS: dict = {}


def _version(command: list, argument: str, name: str) -> str:
    key = tuple(command)
    if key not in _VERSIONS:
        done = _run([*command, argument], None, 60, name)
        found = re.search(r'(\d+\.\d+(?:\.\d+)?)', done.stdout + done.stderr)
        _VERSIONS[key] = found.group(1) if found else ''
    return _VERSIONS[key]


def programs() -> dict:
    """{'gmsh': command, 'ccx': command, 'name': 'CalculiX 2.24, mesh by Gmsh 4.15.2'}; says plainly which one is missing."""
    gmsh, ccx = _gmsh_command(), _ccx_command()
    missing = [text for found, text in ((gmsh, 'Gmsh (pip install gmsh==4.15.2)'), (ccx, 'CalculiX (the ccx program, from dhondt.de)')) if not found]
    if missing:
        raise MissingProgram(f'The fitted mesh needs {" and ".join(missing)} on this computer. Use the Quick solver, or install it (see the user guide).')
    return {'gmsh': gmsh, 'ccx': ccx, 'name': f'CalculiX {_version(ccx, "-v", "CalculiX")}, mesh by Gmsh {_version(gmsh, "--version", "Gmsh")}'}


def _run(command: list, folder, limit: float, name: str):
    threads = '1'      # CalculiX 2.24 for Windows on 6 threads gave a wrong answer in 11 of 60 runs of one input, and reported success; on 1 thread, none
    env = {**os.environ, 'OMP_NUM_THREADS': threads, 'CCX_NPROC_EQUATION_SOLVER': threads}
    try:
        process = subprocess.Popen(command, cwd=folder, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8', errors='replace', env=env, stdin=subprocess.DEVNULL,
                                   creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except OSError as error:
        raise MissingProgram(f'{name} could not start: {error}') from None
    end = time.monotonic() + limit
    while True:      # a run that is stopped (Optimise's Stop) ends the program it waits for
        try:
            out, err = process.communicate(timeout=min(0.5, max(end - time.monotonic(), 0.01)))
            return subprocess.CompletedProcess(command, process.returncode, out, err)
        except subprocess.TimeoutExpired:
            halted = stopped()
            if halted or time.monotonic() >= end:
                _end(process)
                raise (BuildCancelled(f'{name} was stopped.') if halted else ValueError(f'{name} took longer than {limit / 60:.0f} minutes and was stopped. Give a larger element size.')) from None


def _end(process):
    """End a program and what it started (Gmsh runs as a script inside a second Python)."""
    try:
        import psutil
        for child in psutil.Process(process.pid).children(recursive=True):
            child.kill()
    except Exception:   # noqa: BLE001  it ended by itself, or psutil is not here: the program itself is ended below
        pass
    process.kill()
    process.communicate()


# ---- the exact solid ---------------------------------------------------------------------------------------------------
def _solids(shape) -> list:
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    out, walk = [], TopExp_Explorer(shape, TopAbs_SOLID)
    while walk.More():
        out.append(walk.Current())
        walk.Next()
    return out


def _volume(shape) -> float:
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return abs(props.Mass())


def _in_mm(shape):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.gp import gp_Pnt, gp_Trsf
    scale = gp_Trsf()
    scale.SetScale(gp_Pnt(0, 0, 0), MM)
    return BRepBuilderAPI_Transform(shape, scale, True).Shape()


def _bonded(solids: list, overlaps: list | None = None) -> list:
    """[(solid, index of the row it came from)] with the faces of touching solids shared; where two overlap the first keeps the space, and
    `overlaps` gets (first row, second row, mm3)."""
    from OCP.BOPAlgo import BOPAlgo_Builder
    if len(solids) == 1:
        return solids
    builder = BOPAlgo_Builder()
    for solid, _ in solids:
        builder.AddArgument(solid)
    builder.Perform()
    if builder.HasErrors():
        raise ValueError('The parts could not be joined where they touch. Use the Quick solver for this model.')
    out, images = [], builder.Images()
    for solid, row in solids:
        pieces = list(images.Find(solid)) if images.IsBound(solid) else [solid]
        for piece in pieces:
            twin = next((at for other, at in out if piece.IsSame(other)), None)
            if twin is None:
                out.append((piece, row))
            elif overlaps is not None:
                overlaps.append((twin, row, _volume(piece)))
    return out


def _loosest(shape) -> float:
    """The largest tolerance of a corner in mm: how far from its point the edges that meet there may end."""
    from OCP.BRep import BRep_Tool
    from OCP.TopAbs import TopAbs_VERTEX
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    walk, most = TopExp_Explorer(shape, TopAbs_VERTEX), 0.0
    while walk.More():
        most = max(most, BRep_Tool.Tolerance_s(TopoDS.Vertex(walk.Current())))
        walk.Next()
    return most


def _faces_of(shape) -> int:
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp
    from mtstudio.kernel.occ_compat import indexed_map_of_shape
    found = indexed_map_of_shape()
    TopExp.MapShapes_s(shape, TopAbs_FACE, found)
    return found.Extent()


def _tight(solid):
    """The same faces with new edges and corners, each where the faces really end; None when that does not give the same solid.

    A loft can leave a corner whose edges end millimetres apart, held together by a large tolerance (a UR10e elbow: 5 mm). Joining it to its neighbours then
    draws their corners into that one point, and the faces cross. Every edge is made again from its own curve on its face; an edge marked as a point that has
    a length becomes the edge it is. Nothing moves by more than HEAL."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeSolid, BRepBuilderAPI_Sewing
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.BRepLib import BRepLib
    from OCP.BRepTools import BRepTools_WireExplorer
    from OCP.Geom2d import Geom2d_Line
    from OCP.ShapeExtend import ShapeExtend_WireData
    from OCP.ShapeFix import ShapeFix_Face, ShapeFix_Wire
    from OCP.TopAbs import TopAbs_FACE, TopAbs_FORWARD, TopAbs_REVERSED, TopAbs_SHELL, TopAbs_WIRE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    from OCP.gp import gp_Dir2d
    sew, faces = BRepBuilderAPI_Sewing(HEAL), TopExp_Explorer(solid, TopAbs_FACE)
    while faces.More():
        face, wires = TopoDS.Face(faces.Current().Oriented(TopAbs_FORWARD)), []
        surface, loops = BRep_Tool.Surface_s(face), TopExp_Explorer(face, TopAbs_WIRE)
        while loops.More():
            row, walk, data = [], BRepTools_WireExplorer(TopoDS.Wire(loops.Current()), face), ShapeExtend_WireData()
            while walk.More():
                edge = walk.Current()
                low, high = BRep_Tool.Range_s(edge, face)
                curve = BRep_Tool.CurveOnSurface_s(edge, face, 0.0, 0.0)
                ends = [curve.Value(low), curve.Value(high)]
                row.append((edge, curve, low, high, ends[::-1] if edge.Orientation() == TopAbs_REVERSED else ends))
                walk.Next()
            for index, (edge, curve, low, high, _) in enumerate(row):
                way = edge.Orientation()
                if BRep_Tool.Degenerated_s(edge):
                    start, end = row[index - 1][4][1], row[(index + 1) % len(row)][4][0]
                    if surface.Value(start.X(), start.Y()).Distance(surface.Value(end.X(), end.Y())) <= HEAL:
                        continue
                    way, made = TopAbs_FORWARD, BRepBuilderAPI_MakeEdge(Geom2d_Line(start, gp_Dir2d(end.X() - start.X(), end.Y() - start.Y())), surface, 0.0, start.Distance(end))
                else:
                    made = BRepBuilderAPI_MakeEdge(curve, surface, low, high)
                if not made.IsDone():
                    return None
                made = made.Edge()
                BRepLib.BuildCurves3d_s(made)
                data.Add(made.Oriented(way))
            fix = ShapeFix_Wire()
            fix.Load(data)
            fix.SetFace(face)
            fix.SetPrecision(HEAL)
            fix.SetMaxTolerance(HEAL)
            fix.FixReorder()
            fix.FixConnected(HEAL)
            wires.append(fix.Wire())
            loops.Next()
        made = BRepBuilderAPI_MakeFace(surface, wires[0], True)
        for wire in wires[1:]:
            made.Add(wire)
        if not made.IsDone():
            return None
        fix = ShapeFix_Face(made.Face())
        fix.SetMaxTolerance(HEAL)
        fix.FixOrientation()
        sew.Add(fix.Face())
        faces.Next()
    sew.Perform()
    shell = TopExp_Explorer(sew.SewedShape(), TopAbs_SHELL)
    if not shell.More() or sew.NbFreeEdges() or sew.NbMultipleEdges():
        return None
    out = BRepBuilderAPI_MakeSolid(TopoDS.Shell(shell.Current())).Solid()
    BRepLib.OrientClosedSolid_s(out)
    same = BRepCheck_Analyzer(out).IsValid() and _faces_of(out) == _faces_of(solid) and abs(_volume(out) / _volume(solid) - 1) < 1e-4
    return out if same and _loosest(out) <= 2 * HEAL else None


def _lumps(solids: list) -> np.ndarray:
    """Which solids hang together through a shared face: a number for each. Touching along an edge or at a point is not enough."""
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from mtstudio.kernel.occ_compat import indexed_map_of_shape
    faces, on, of = indexed_map_of_shape(), [], []
    for index, (solid, _) in enumerate(solids):
        walk = TopExp_Explorer(solid, TopAbs_FACE)
        while walk.More():
            on.append(faces.Add(walk.Current()) - 1 + len(solids))
            of.append(index)
            walk.Next()
    count = len(solids) + faces.Extent()
    return connected_components(coo_matrix((np.ones(len(on)), (of, on)), shape=(count, count)), directed=False)[1][:len(solids)]


# ---- the mesh ----------------------------------------------------------------------------------------------------------
@dataclass
class Mesh:
    nodes: np.ndarray            # (n, 3) mm
    tets: np.ndarray             # (m, 10) node numbers from 0, in the order of CalculiX C3D10
    solid: np.ndarray            # (m,) which solid each is in
    faces: np.ndarray            # (f, 6) the outside, corners then mid-sides, outward
    face_solid: np.ndarray       # (f,) the solid behind each
    face_tag: np.ndarray         # (f,) the CAD face each is on
    size: float                  # the element size asked for, mm
    straightened: int = 0
    row: np.ndarray | None = None        # with contact: (m,) which part each element is of
    face_at: np.ndarray | None = None    # (f, 2) the element of each outside face, and which of its FACES
    pairs: list = field(default_factory=list)      # [{'rows', 'a', 'b': the outside faces of each part, 'touch': [(node of one, node of the other)], 'at': points, 'normal', 'friction', 'point'}]
    pressed: np.ndarray | None = None    # (f,) faces that lie on another part from the start: no load or support goes in there


def _jacobians(nodes: np.ndarray, tets: np.ndarray) -> np.ndarray:
    """(m, 14) the volume scale at the four integration points and the ten nodes of each tetrahedron; one at or below zero is turned inside out."""
    a, b = 0.5854101966249685, 0.1381966011250105
    points = [(a, b, b, b), (b, a, b, b), (b, b, a, b), (b, b, b, a), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)]
    points += [tuple(0.5 if corner in edge[:2] else 0.0 for corner in range(4)) for edge in EDGES]
    x, out = nodes[tets], []
    for barycentric in points:
        out.append(np.linalg.det(np.einsum('nk,mnd->mkd', _slopes(barycentric), x)))
    return np.stack(out, axis=1)


def _slopes(barycentric) -> np.ndarray:
    """(10, 3) the slope of each shape function with respect to the last three barycentric coordinates."""
    lam, by_lam = barycentric, np.zeros((10, 4))
    for corner in range(4):
        by_lam[corner, corner] = 4 * lam[corner] - 1
    for one, two, mid in EDGES:
        by_lam[mid, one], by_lam[mid, two] = 4 * lam[two], 4 * lam[one]
    return by_lam[:, 1:] - by_lam[:, :1]


def _read_msh(path: Path):
    lines = path.read_text(encoding='utf-8', errors='replace').splitlines()
    try:
        at = lines.index('$Nodes')
        count = int(lines[at + 1])
        rows = np.array([line.split() for line in lines[at + 2:at + 2 + count]], dtype=float)
        at = lines.index('$Elements')
        total = int(lines[at + 1])
    except (ValueError, IndexError):
        return None
    tets, volumes, sides, surfaces = [], [], [], []
    for line in lines[at + 2:at + 2 + total]:
        row = [int(value) for value in line.split()]
        nodes = row[3 + row[2]:]
        if row[1] == 11:
            tets.append(nodes)
            volumes.append(row[4])
        elif row[1] == 9:
            sides.append(nodes)
            surfaces.append(row[4])
    if not tets:
        return None
    ids = rows[:, 0].astype(int)
    tets = np.array(tets)[:, [0, 1, 2, 3, 4, 5, 6, 7, 9, 8]]            # Gmsh writes the last two mid-sides the other way round
    used = np.unique(tets)
    place = np.full(max(ids.max(), used.max()) + 1, -1)
    place[used] = np.arange(len(used))
    where = np.full(len(place), -1)
    where[ids] = np.arange(len(ids))
    return rows[where[used], 1:4], place[tets], np.array(volumes), np.array(sides), np.array(surfaces), place


def _outside(tets: np.ndarray, sides: np.ndarray, surfaces: np.ndarray, place: np.ndarray, origin: np.ndarray | None = None):
    """The faces that belong to one tetrahedron only: (faces, tetrahedron of each, CAD face of each, which of the four it is). origin: the node of the mesher each node came from."""
    every = np.concatenate([tets[:, list(face)] for face in FACES])
    owner = np.tile(np.arange(len(tets)), 4)
    key = np.sort(every[:, :3], axis=1)
    _, first, inverse, count = np.unique(key, axis=0, return_index=True, return_inverse=True, return_counts=True)
    open_ = np.sort(first[count == 1])
    tags = {tuple(sorted(place[corners])): tag for corners, tag in zip(sides[:, :3], surfaces)} if len(sides) else {}
    named = key[open_] if origin is None else np.sort(origin[key[open_]], axis=1)
    return every[open_], owner[open_], np.array([tags.get(tuple(row), -1) for row in named]), open_ // len(tets)


# ---- loads and supports on faces ---------------------------------------------------------------------------------------
_TRIANGLE = [((2 / 3, 1 / 6, 1 / 6), 1 / 3), ((1 / 6, 2 / 3, 1 / 6), 1 / 3), ((1 / 6, 1 / 6, 2 / 3), 1 / 3)]


def _face_shares(nodes: np.ndarray, faces: np.ndarray) -> np.ndarray:
    """(f, 6) the area each node of a curved six-node triangle carries under an even pressure."""
    out = np.zeros((len(faces), 6))
    x = nodes[faces]
    for (a, b, c), weight in _TRIANGLE:
        n = np.array([a * (2 * a - 1), b * (2 * b - 1), c * (2 * c - 1), 4 * a * b, 4 * b * c, 4 * c * a])
        by_b = np.array([1 - 4 * a, 4 * b - 1, 0, 4 * (a - b), 4 * c, -4 * c])
        by_c = np.array([1 - 4 * a, 0, 4 * c - 1, -4 * b, 4 * b, 4 * (a - c)])
        area = np.linalg.norm(np.cross(np.einsum('n,fnd->fd', by_b, x), np.einsum('n,fnd->fd', by_c, x)), axis=1) / 2
        out += weight * area[:, None] * n
    return out


def _weights(nodes: np.ndarray, tets: np.ndarray) -> np.ndarray:
    """(m, 10) the volume each node of a tetrahedron carries of its weight."""
    a, b, out = 0.5854101966249685, 0.1381966011250105, np.zeros((len(tets), 10))
    x = nodes[tets]
    for point in ((a, b, b, b), (b, a, b, b), (b, b, a, b), (b, b, b, a)):
        n = np.zeros(10)
        for corner in range(4):
            n[corner] = point[corner] * (2 * point[corner] - 1)
        for one, two, mid in EDGES:
            n[mid] = 4 * point[one] * point[two]
        volume = np.linalg.det(np.einsum('nk,mnd->mkd', _slopes(point), x)) / 6
        out += 0.25 * volume[:, None] * n
    return out


def _stress_by_part(mesh: Mesh, inside: np.ndarray, part: np.ndarray):
    """The stress of each part from its own elements only: (node numbers, part of each, (k, 6) MPa). inside: (m, 4, 6) at the four points of each element.
    At a node CalculiX gives the mean over every part that meets there, which at a glued boundary is the stress of neither."""
    a, b = 0.5854101966249685, 0.1381966011250105
    points = np.full((4, 4), b) + (a - b) * np.eye(4)
    out = np.zeros((len(inside), 10, 6))
    out[:, :4] = np.einsum('cp,mps->mcs', np.linalg.inv(points), inside)
    for one, two, mid in EDGES:
        out[:, mid] = (out[:, one] + out[:, two]) / 2
    key, back, count = np.unique((part[mesh.solid][:, None] * len(mesh.nodes) + mesh.tets).ravel(), return_inverse=True, return_counts=True)
    mean = np.stack([np.bincount(back, out[:, :, s].ravel()) / count for s in range(6)], axis=1)
    return key % len(mesh.nodes), key // len(mesh.nodes), mean


@dataclass
class FittedResult:
    size: float                          # m, the finer mesh
    elements: int
    unknowns: int
    max_displacement: float
    max_displacement_at: list
    max_von_mises: float
    max_von_mises_at: list
    safety_factor: float | None
    reaction: list
    applied: list
    solver: str
    peak_change: float                   # (finer peak - first peak) / finer peak
    movement_change: float
    levels: list                         # [{size_m, elements, nodes, max_von_mises, max_displacement, mesh_s, solve_s}]
    mesh: Mesh
    node_von_mises: np.ndarray           # Pa
    node_stress: np.ndarray              # Pa: xx yy zz xy yz zx
    displacements: np.ndarray            # m
    frequencies: list = field(default_factory=list)
    notes: list = field(default_factory=list)
    max_by_material: list = field(default_factory=list)
    peak_at_support: bool = False
    peak_kind: str = ''                  # why the peak cannot be relied on: 'support' or 'corner' (no true value there), 'mesh' (too coarse); '' when it can
    clear_peak: float | None = None      # Pa: the most stress away from supports and sharp inside corners, and where, and its change between the meshes
    clear_at: list = field(default_factory=list)
    clear_change: float = 0.0
    clear_by_material: list = field(default_factory=list)
    by_part: list = field(default_factory=list)      # of a glued group: [{nodes, von_mises Pa, peak, at, near_glue, clear_peak, change, safety_factor}] for each row
    around: int = 0                      # of a group: elements round a full circle on the finer mesh
    free: dict | None = None             # a part held by nothing: {largest_force_n, force_error_n, moment_error_nm, hold_n}

    @property
    def nodes(self) -> np.ndarray:
        return self.mesh.nodes / MM

    @property
    def settled(self) -> bool:
        return abs(self.peak_change) <= SETTLED and self.peak_kind not in ('support', 'corner')


def _reach(mesh: Mesh) -> np.ndarray:
    """The longest side in mm of the elements at each node."""
    sides = np.max([np.linalg.norm(mesh.nodes[mesh.tets[:, one]] - mesh.nodes[mesh.tets[:, two]], axis=1) for one, two, _ in EDGES], axis=0)
    out = np.zeros(len(mesh.nodes))
    np.maximum.at(out, mesh.tets.ravel(), np.repeat(sides, 10))
    return out


def _inside_corners(mesh: Mesh) -> np.ndarray:
    """Which nodes lie on a sharp inside corner: an edge where two faces of the shape meet at more than SHARP degrees with the open side between them. The stress there
    grows without end as the elements shrink, so a peak on it has no true value."""
    x, sides = mesh.nodes[mesh.faces], []
    for a, b, c, ab, bc, ca in ((0, 1, 2, 3, 4, 5), (1, 2, 0, 4, 5, 3), (2, 0, 1, 5, 3, 4)):      # the slopes of the curved face at the middle of each side
        along, into = x[:, b] - x[:, a], 2 * (x[:, bc] + x[:, ca] - x[:, ab]) - x[:, a] - x[:, c]
        unit = along / np.linalg.norm(along, axis=1)[:, None]
        into = into - np.einsum('fd,fd->f', into, unit)[:, None] * unit
        normal = np.cross(along, into)
        sides.append((mesh.faces[:, ab], into / np.maximum(np.linalg.norm(into, axis=1), 1e-12)[:, None], normal / np.maximum(np.linalg.norm(normal, axis=1), 1e-12)[:, None], mesh.faces[:, [a, b, ab]]))
    middle, into, normal, nodes = (np.concatenate(rows) for rows in zip(*sides))
    tag, order = np.tile(mesh.face_tag, 3), np.argsort(middle, kind='stable')
    one, two = order[:-1], order[1:]
    pair = (middle[one] == middle[two]) & (tag[one] != tag[two])
    one, two = one[pair], two[pair]
    sharp = np.einsum('fd,fd->f', into[two], normal[one]) > math.sin(math.radians(SHARP))
    out = np.zeros(len(mesh.nodes), dtype=bool)
    out[nodes[one[sharp]].ravel()] = True
    return out


def _finest(first: int) -> int:
    """The most elements of the second mesh: twice the first where this computer can solve that."""
    return max(MAX_FINE, min(MAX_GROUP_FINE, 2 * first))


def expected(first: int, around: int = AROUND[0], friction: float | None = None) -> dict:
    """From the first mesh: the most elements of a later one, and about how long all solves take on this computer. around: under AROUND[0] there are two later ones, finer only in places."""
    local = around < AROUND[0]
    if friction is not None:      # contact: the largest friction value of its pairs. Measured: 14 to 30 rounds, each up to twice as slow with friction
        second = min(MAX_CONTACT_FINE, int(1.4 * first) if local else int(first * REFINE ** 3))
        return {'elements': second, 'minutes': round((first ** 1.9 + (2 if local else 1) * second ** 1.9) * SOLVE_SECONDS * (40 if friction else 14) / 60, 1), 'gb': round(second ** 1.35 * SOLVE_BYTES * (2 if friction else 1) / 1e9, 1)}
    second = min(MAX_GROUP_FINE, int(1.4 * first)) if local else min(_finest(first), int(first * REFINE ** 3))
    return {'elements': second, 'minutes': round((first ** 1.9 + (2 if local else 1) * second ** 1.9) * SOLVE_SECONDS / 60, 1), 'gb': round(second ** 1.35 * SOLVE_BYTES / 1e9, 1)}


class FittedModel:
    def __init__(self, rows: list, size: float | None = None, patch: float = 0.003):
        """rows: [{'shape', 'material': SolidMaterial, 'id'}]. size: element size of the finer mesh in metres (none: chosen from the volume).
        patch: how far a place with neither a face normal nor a radius reaches, in metres."""
        self.rows, self.patch, self.notes, self.healed = rows, patch * MM, [], []      # healed: [{row, loose_mm, volume}] of the solids whose loose corners were made again
        solids = [(solid, index) for index, row in enumerate(rows) for solid in _solids(_in_mm(row['shape']))]
        empty = [str(row.get('id') or index + 1) for index, row in enumerate(rows) if not any(at == index for _, at in solids)]
        if empty:
            raise ValueError(f'No closed exact solid in {", ".join(empty[:4])}: the fitted mesh needs one. Use the Quick solver for meshes and surfaces.')
        self.overlaps, self.group = [], False      # group: the stress of each part on its own
        if len(solids) > 1:
            for index, (solid, row) in enumerate(solids):
                loose = _loosest(solid)
                made = _tight(solid) if loose > LOOSE else None
                if made is not None:
                    solids[index] = (made, row)
                    self.healed.append({'row': row, 'loose_mm': loose, 'volume': _volume(made) / _volume(solid) - 1})
        self.whole, self.threads = solids, []      # as drawn; [{'screw', 'hole' rows, 'mm3', ..}] the threads that overlapped their holes, which were widened to the screws
        self.solids = _bonded(solids, self.overlaps)
        self.volumes = [_volume(solid) for solid, _ in self.solids]
        volume = sum(self.volumes)
        self.size = size * MM * REFINE if size else (volume / COARSE_ELEMENTS * 7.0) ** (1 / 3)
        self.given = bool(size)
        self.supports, self.loads = [], []
        self._touching = None
        self.wrenches, self.motion, self.free = [], None, False      # forces with a torque, the acceleration of the part, held by nothing
        self.thin = {}       # {face of the mesher: element size there} where two faces lie so close that larger elements cross
        self.contacts, self.pressing = {}, []      # {(row, row): {'friction', 'point'}} the pairs that press instead of being glued; [(place mm, reach, element size)] where they press on a point or a line
        self.bolts = []      # [{'row', 'force' N, and where its shank is free}] the bolts that are tightened: each is two solids with a cut between
        self.at_holds = None
        self.pieces = 1      # how many separate pieces the mesh is
        self.ask = None      # called with (elements, seconds of meshing) of the first mesh before anything is solved: it may refuse a run that would take too long
        self.around, self.hot, self.zone = AROUND[0], [], None      # of a group: elements round a full circle; [(place mm, reach, element size)] round the peaks; the glue of the first mesh
        self.others = []      # [(place, ...)] of what another tool puts on the part (heat), so a small patch gets small elements too

    @property
    def held(self) -> bool:
        return bool(self.supports)

    def support(self, at, normal=None, radius=None, dofs=(1, 1, 1)):
        self.supports.append((self._place(at, normal, radius), tuple(bool(flag) for flag in dofs)))

    def support_nodes(self, chosen, dofs=(1, 1, 1)):
        """Hold the nodes a rule picks: chosen((n, 3) points in metres) -> which of them. For benchmarks held along a line."""
        self.supports.append(({'nodes': chosen, 'radius': None}, tuple(bool(flag) for flag in dofs)))

    def load(self, at, force, normal=None, radius=None):
        self.loads.append((self._place(at, normal, radius), np.asarray(force, dtype=float)))

    def apart(self) -> list:
        """The rows that share no face with the main lump: [(row, distance to it in metres)]."""
        from OCP.BRep import BRep_Builder
        from OCP.BRepExtrema import BRepExtrema_DistShapeShape
        from OCP.TopoDS import TopoDS_Compound
        lump = _lumps(self.solids)
        for a, b in (pair for pair, rule in self.contacts.items() if rule['point']):      # they press at a point or along a line
            for one in [n for n, (_, row) in enumerate(self.solids) if row == a]:
                for two in [n for n, (_, row) in enumerate(self.solids) if row == b]:
                    lump[lump == lump[two]] = lump[one]
        if lump.max() == lump.min():
            return []
        main = np.bincount(lump, self.volumes).argmax()
        rest, builder = TopoDS_Compound(), BRep_Builder()
        builder.MakeCompound(rest)
        for (solid, _), mine in zip(self.solids, lump):
            if mine == main:
                builder.Add(rest, solid)
        far = {}
        for (solid, row), mine in zip(self.solids, lump):
            if mine != main:
                far[row] = min(far.get(row, math.inf), BRepExtrema_DistShapeShape(solid, rest).Value() / MM)
        return sorted(far.items())

    def touching(self) -> list:
        """Every two parts that touch: [{'rows', 'area' m2, 'point': None, or (place mm, direction out of the first part) where they touch at a point or along a line only}]."""
        if self._touching is not None:
            return self._touching
        from OCP.BRepGProp import BRepGProp
        from OCP.GProp import GProp_GProps
        from OCP.TopAbs import TopAbs_FACE
        from OCP.TopExp import TopExp_Explorer
        from mtstudio.kernel.occ_compat import indexed_map_of_shape
        faces, of, areas = indexed_map_of_shape(), {}, {}
        for solid, row in self.solids:
            walk = TopExp_Explorer(solid, TopAbs_FACE)
            while walk.More():
                of.setdefault(faces.Add(walk.Current()), set()).add(row)
                walk.Next()
        for number, rows in of.items():
            if len(rows) == 2:
                found = GProp_GProps()
                BRepGProp.SurfaceProperties_s(faces.FindKey(number), found)
                areas[tuple(sorted(rows))] = areas.get(tuple(sorted(rows)), 0.0) + abs(found.Mass())
        out = [{'rows': pair, 'area': area / MM ** 2, 'point': None} for pair, area in areas.items()]
        for a in range(len(self.rows)):
            for b in range(a + 1, len(self.rows)):
                if (a, b) not in areas:
                    spot = contact.meets([solid for solid, row in self.solids if row == a], [solid for solid, row in self.solids if row == b])
                    if spot:
                        out.append({'rows': (a, b), 'area': 0.0, 'point': spot})
        self._touching = sorted(out, key=lambda pair: pair['rows'])
        return self._touching

    def press(self, a: int, b: int, friction: float):
        """These two parts are not glued: they press, come apart, and slide when the force along the face is more than friction times the force on it."""
        if not (isinstance(friction, (int, float)) and math.isfinite(friction) and friction >= 0):
            raise ValueError('Contact needs a friction value of 0 or more.')
        pair = (min(a, b), max(a, b))
        found = next((row for row in self.touching() if row['rows'] == pair), None)
        if found is None:
            raise ValueError('These two parts do not touch, so they cannot press on each other.')
        self.contacts[pair], self.group = {'friction': float(friction), 'point': found['point']}, True

    def thread(self, screw: int, part: int) -> dict:
        """What the screw shares with its hole in this part, when it is only its thread (bolts.thread); ValueError when it is anything else."""
        solids = {row: [solid for solid, other in self.whole if other == row] for row in (screw, part)}
        if len(solids[screw]) != 1 or len(solids[part]) != 1:
            raise ValueError('is not one solid in one solid')
        return {'screw_row': screw, 'hole_row': part, **bolts.thread(solids[screw][0], solids[part][0])}

    def seat(self, pairs: list):
        """[(screw, part)]: the thread of each overlaps its hole. For this calculation the hole is cut to the screw, so the two touch along the thread, and are glued there. Before press and tighten."""
        found = [self.thread(screw, part) for screw, part in pairs]
        shapes = {row: solid for solid, row in self.whole}
        cut = {part: _solids(bolts.cut_to(shapes[part], [shapes[one] for one, other in pairs if other == part])) for part in {part for _, part in pairs}}
        for part, pieces in cut.items():
            if len(pieces) != 1:
                raise ValueError(f'{self._named([part])} falls apart when its hole is cut to the screw.')
        self.whole = [(cut[row][0] if row in cut else solid, row) for solid, row in self.whole]
        self.overlaps, self._touching = [], None
        self.solids = _bonded(self.whole, self.overlaps)
        self.volumes = [_volume(solid) for solid, _ in self.solids]
        self.threads += found

    def tighten(self, row: int, force: float) -> dict:
        """This part is a bolt, tightened to this force (N) before the loads come on. Say first what presses: the bolt must be free between its head and its thread."""
        if isinstance(force, bool) or not isinstance(force, (int, float)) or not (math.isfinite(force) and force > 0):
            raise ValueError('A bolt needs a tightening force above 0.')
        if any(bolt['row'] == row for bolt in self.bolts):
            raise ValueError(f'{self._named([row])} is tightened twice.')
        try:
            found = bolts.shank(self.solids, row, self.contacts)
        except ValueError as why:
            raise ValueError(f'{self._named([row])} cannot be tightened: it {why}. Set its pair with every part it only passes through or presses on to Contact, and leave it glued where its thread is.') from None
        self.touching()      # settled before the cut, which adds no touch
        lower, upper = bolts.halves(next(solid for solid, other in self.solids if other == row), found)
        cut = [piece for solid, other in self.solids for piece in ([(half, row) for whole in (lower, upper) for half in _solids(whole)] if other == row else [(solid, other)])]
        if sum(other == row for _, other in cut) != 2:
            raise ValueError(f'{self._named([row])} cannot be tightened: cut across its shank it is not two pieces.')
        self.solids, self.group = _bonded(cut), True
        self.volumes = [_volume(solid) for solid, _ in self.solids]
        along = (bolts._on_edges(next(solid for solid, other in self.whole if other == row)) - found['point']) @ found['axis']
        self.bolts.append({**found, 'centre': (np.asarray(found['point']) + (along.max() + along.min()) / 2 * found['axis']).tolist(), 'half': float(np.ptp(along)) / 2 + found['radius'], 'row': row, 'force': float(force)})
        return found

    def _cuts(self, mesh: Mesh) -> tuple:
        """([{'nodes': (k, 2) of the two sides, 'ref', 'faces': (element, side) below the cut, 'axis'}], the elements with nodes of their own above each cut, where the extra nodes are)."""
        if not self.bolts:
            return [], mesh.tets, np.zeros((0, 3))
        shared, tets, out, extra, count = contact.pairs_at_faces(mesh.tets, mesh.solid, FACES), mesh.tets.copy(), [], [], len(mesh.nodes)
        for bolt in self.bolts:
            lower, upper = [index for index, (_, row) in enumerate(self.solids) if row == bolt['row']]
            side = shared[(lower, upper)][:, 0]
            faces = np.stack([side % len(tets), side // len(tets)], axis=1)
            low = np.unique([mesh.tets[element, list(FACES[number])] for element, number in faces.tolist()])
            high = count + np.arange(len(low))
            above = np.nonzero(mesh.solid == upper)[0]
            mine = mesh.tets[above]
            at = np.minimum(np.searchsorted(low, mine), len(low) - 1)
            tets[above] = np.where(low[at] == mine, high[at], mine)
            count += len(low) + 1
            extra += [mesh.nodes[low], np.asarray(bolt['point'])[None]]
            out.append({'nodes': np.stack([low, high], axis=1), 'ref': count - 1, 'faces': faces, 'axis': bolt['axis']})
        return out, tets, np.concatenate(extra)

    def carry(self, shape, force, moment, about) -> dict:
        """A part that is left out: what its mass asks goes in round the nearest point of the outside, over about its own reach. {'at', 'reach', 'gap'} in metres."""
        from OCP.BRepBndLib import BRepBndLib
        from OCP.BRepExtrema import BRepExtrema_DistShapeShape
        from OCP.Bnd import Bnd_Box
        shape = _in_mm(shape)
        self._gap((0, 0, 0))                # makes the outside
        near, box = BRepExtrema_DistShapeShape(self._skin, shape), Bnd_Box()
        BRepBndLib.Add_s(shape, box)
        spot = near.PointOnShape1(1)
        reach = math.sqrt(box.SquareExtent()) / 2
        place = {'at': np.array([spot.X(), spot.Y(), spot.Z()]), 'normal': None, 'radius': reach}
        self.wrenches.append((place, np.asarray(force, float), np.asarray(moment, float) * MM, np.asarray(about, float) * MM))
        return {'at': (place['at'] / MM).tolist(), 'reach': reach / MM, 'gap': near.Value() / MM}

    def first_mesh(self) -> int:
        """How many elements the first of the two meshes has: the second has about REFINE cubed as many, up to MAX_FINE."""
        found = programs()
        with tempfile.TemporaryDirectory(prefix='mt-fitted-', ignore_cleanup_errors=True) as name:
            self._write_solid(Path(name))
            return len(self._mesh(Path(name), found['gmsh'], self.size, AROUND[0], MAX_CONTACT if self.contacts else MAX_GROUP).tets)

    def wrench(self, face: dict, force, moment=(0, 0, 0), about=(0, 0, 0)):
        """A force and a torque about a point, spread over a whole face: evenly for the force, growing with the distance for the torque.
        face: {'at', 'normal'} for the flat or curved face there, or {'cylinder': {'point', 'axis', 'radius', 'from', 'to'}} for all of a hole or a pin."""
        if face.get('cylinder'):
            c = face['cylinder']
            axis = np.asarray(c['axis'], float) / np.linalg.norm(c['axis'])
            place = {'at': np.asarray(c['point'], float) * MM, 'normal': None, 'radius': None, 'cylinder': (axis, float(c['radius']) * MM, float(c['from']) * MM, float(c['to']) * MM, bool(c.get('hole', True)))}
        else:
            place = self._place(face['at'], face['normal'], None)
        place['row'] = face.get('row')      # of a group: the face of this part only
        self.wrenches.append((place, np.asarray(force, float), np.asarray(moment, float) * MM, np.asarray(about, float) * MM))

    def accelerate(self, gravity=(0, 0, 0), acceleration=(0, 0, 0), spin=(0, 0, 0), spin_up=(0, 0, 0)):
        """The part moves as a rigid body: gravity (m/s2), the acceleration of the point of the part at the origin, how fast it turns (rad/s) and the change of that
        (rad/s2), all in the directions of the part as drawn. Every bit of it then carries its weight less its mass times its acceleration."""
        self.motion = tuple(np.asarray(v, float) for v in (gravity, acceleration, spin, spin_up))

    def _body_forces(self, mesh: Mesh) -> np.ndarray:
        """(n, 3) N: weight and acceleration forces on the nodes."""
        out = np.zeros((len(mesh.nodes), 3))
        if self.motion is None:
            return out
        gravity, start, spin, spin_up = self.motion
        density = np.array([self.rows[row]['material'].density for _, row in self.solids])[mesh.solid]
        a, b, x = 0.5854101966249685, 0.1381966011250105, mesh.nodes[mesh.tets] / MM
        for point in ((a, b, b, b), (b, a, b, b), (b, b, a, b), (b, b, b, a)):
            n = np.zeros(10)
            for corner in range(4):
                n[corner] = point[corner] * (2 * point[corner] - 1)
            for one, two, mid in EDGES:
                n[mid] = 4 * point[one] * point[two]
            at = np.einsum('n,mnd->md', n, x)
            volume = np.linalg.det(np.einsum('nk,mnd->mkd', _slopes(point), x)) / 6
            pull = gravity - start - np.cross(spin_up, at) - np.cross(spin, np.cross(spin, at))
            each = (0.25 * density * volume)[:, None, None] * n[None, :, None] * pull[:, None, :]
            for axis in range(3):
                np.add.at(out[:, axis], mesh.tets.ravel(), each[:, :, axis].ravel())
        return out

    def _spread(self, mesh: Mesh, place, total, moment, about) -> np.ndarray:
        """(n, 3) N on the nodes of a face, with exactly this force and this torque about a point."""
        chosen = self._faces_at(mesh, place)
        if place.get('row') is not None:
            chosen = chosen[np.array([row for _, row in self.solids])[mesh.face_solid[chosen]] == place['row']]
        if not len(chosen):
            raise ValueError('The face of a joint is not on the outside of the mesh: pick it again.' + (' A face that is in contact with another part cannot carry a joint force.' if mesh.pairs else ''))
        faces = mesh.faces[chosen]
        weight = np.bincount(faces.ravel(), _face_shares(mesh.nodes, faces).ravel(), len(mesh.nodes))
        mine = np.unique(faces)
        w, x = weight[mine] / weight[mine].sum(), mesh.nodes[mine]
        r = x - w @ x
        size = max(float(np.linalg.norm(r, axis=1).max()), 1e-9)
        skew = np.zeros((len(mine), 3, 3))      # b x r as a matrix on b
        skew[:, 0, 1], skew[:, 0, 2], skew[:, 1, 2] = r[:, 2], -r[:, 1], r[:, 0]
        skew = (skew - skew.transpose(0, 2, 1)) / size
        ways = np.concatenate([np.tile(np.eye(3), (len(mine), 1, 1)), skew], axis=2) * w[:, None, None]      # (nodes, 3, 6)
        lever = x - about
        sums = np.vstack([ways.sum(axis=0), np.cross(lever[:, None, :], ways.transpose(0, 2, 1)).sum(axis=0).T / size])
        want = np.concatenate([total, moment / size])
        parts = np.linalg.lstsq(sums, want, rcond=1e-10)[0]
        if np.linalg.norm(sums @ parts - want) > 1e-6 * max(np.linalg.norm(want), 1e-12):
            raise ValueError('This face cannot carry the torque of its joint: choose another face.')
        out = np.zeros((len(mesh.nodes), 3))
        out[mine] = ways @ parts
        return out

    def _three_points(self, mesh: Mesh) -> np.ndarray:
        """(n, 3) held directions: the fewest that stop a free part from drifting, on three corners far apart. With forces in balance they carry nothing."""
        faces = mesh.faces
        if mesh.pairs:      # all three on the largest piece: what they stop on one piece they would not on another
            piece = contact.islands(len(mesh.nodes), mesh.tets)
            faces = faces[piece[faces[:, 0]] == np.bincount(piece[mesh.tets[:, 0]], _weights(mesh.nodes, mesh.tets).sum(axis=1)).argmax()]
        corners = np.unique(faces[:, :3])
        x = mesh.nodes[corners]
        a = int(np.argmax(np.linalg.norm(x - x.mean(axis=0), axis=1)))
        b = int(np.argmax(np.linalg.norm(x - x[a], axis=1)))
        normal = np.cross(x[b] - x[a], x - x[a])
        c = int(np.argmax(np.linalg.norm(normal, axis=1)))
        held = np.zeros((len(mesh.nodes), 3), dtype=bool)
        held[corners[a]] = True
        held[corners[b]] = np.arange(3) != int(np.argmax(np.abs(x[b] - x[a])))
        held[corners[c], int(np.argmax(np.abs(normal[c])))] = True
        return held

    def _in_balance(self, mesh: Mesh, groups: list) -> dict:
        """Forces on a free part add up to nothing, or it is refused."""
        centre, size = mesh.nodes.mean(axis=0), float(np.linalg.norm(np.ptp(mesh.nodes, axis=0))) / 2
        totals = np.array([group.sum(axis=0) for group in groups])
        turns = np.array([np.cross(mesh.nodes - centre, group).sum(axis=0) for group in groups])
        largest = float(np.linalg.norm(totals, axis=1).max(initial=0))
        turning = max(float(np.linalg.norm(turns, axis=1).max(initial=0)), largest * size)
        largest = max(largest, turning / size)
        force, turn = float(np.linalg.norm(totals.sum(axis=0))), float(np.linalg.norm(turns.sum(axis=0)))
        if force > FREE * largest or turn > FREE * turning:
            raise Unsupported(f'The forces on this part do not balance: {force:.3g} N is left of the largest force of {largest:.3g} N, and {turn / MM:.3g} N m of {turning / MM:.3g} N m '
                              f'(more than {FREE * 100:.0f} %). Its material must be the one it moved with, and every force on it must be known.')
        return {'largest_force_n': largest, 'force_error_n': force, 'moment_error_nm': turn / MM}

    def _place(self, at, normal, radius) -> dict:
        place = {'at': np.asarray(at, dtype=float) * MM, 'normal': None, 'radius': None if radius is None else float(radius) * MM}
        if normal is not None:
            normal = np.asarray(normal, dtype=float)
            place['normal'] = normal / max(np.linalg.norm(normal), 1e-30)
        elif radius is None:
            place['radius'] = self.patch
        gap = self._gap(place['at'])
        if gap > max(0.5, 0.75 * self.size):
            raise ValueError(f'No surface of the part at ({", ".join(f"{v / MM:g}" for v in place["at"])}): pick a point on the part.')
        return place

    def _gap(self, at) -> float:
        from OCP.BRep import BRep_Builder
        from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
        from OCP.BRepExtrema import BRepExtrema_DistShapeShape
        from OCP.gp import gp_Pnt
        from OCP.TopAbs import TopAbs_FACE
        from OCP.TopExp import TopExp_Explorer
        from OCP.TopoDS import TopoDS_Compound
        if not hasattr(self, '_skin'):   # the faces alone: a point inside a solid is at distance 0 from the solid itself
            self._skin, builder = TopoDS_Compound(), BRep_Builder()
            builder.MakeCompound(self._skin)
            for solid, _ in self.solids:
                walk = TopExp_Explorer(solid, TopAbs_FACE)
                while walk.More():
                    builder.Add(self._skin, walk.Current())
                    walk.Next()
        found = BRepExtrema_DistShapeShape(BRepBuilderAPI_MakeVertex(gp_Pnt(*map(float, at))).Vertex(), self._skin)
        return float(found.Value()) if found.IsDone() else 0.0

    # ---- mesh ----
    def _write_solid(self, folder: Path):
        from OCP.BRep import BRep_Builder
        from OCP.BRepTools import BRepTools
        from OCP.TopoDS import TopoDS_Compound
        compound, builder = TopoDS_Compound(), BRep_Builder()
        builder.MakeCompound(compound)
        for solid, _ in self.solids:
            builder.Add(compound, solid)
        if not BRepTools.Write_s(compound, str(folder / 'part.brep')):
            raise ValueError('The exact solid could not be written for the mesher.')

    def _mesh(self, folder: Path, command: list, size: float, around: int, most: int) -> Mesh:
        """The mesh at about this size; made again with larger elements when it is too big, and by the other algorithm when one fails."""
        algorithm, problem, tries, counts, start = 1, '', 7, [], time.monotonic()
        for attempt in range(16):
            if attempt >= tries:
                break
            left = MESH_TIME - (time.monotonic() - start)
            if left < 5:
                raise ValueError(f'Gmsh found no mesh in {MESH_TIME / 60:.0f} minutes of trying ({problem or "it needs too many elements"}).')
            path = folder / 'part.msh'
            path.unlink(missing_ok=True)
            (folder / 'part.geo').write_text(self._recipe(size, around, algorithm), encoding='utf-8')
            try:
                done = _run([*command, 'part.geo', '-3', '-format', 'msh2', '-o', 'part.msh'], folder, left, 'Gmsh')
            except ValueError as late:
                if 'took longer' in str(late):
                    raise ValueError(f'Gmsh found no mesh in {MESH_TIME / 60:.0f} minutes of trying.') from None
                raise
            found = _read_msh(path) if path.is_file() else None
            mesh = self._checked(found, size) if found else None
            if mesh is None or isinstance(mesh, str):
                said = [line.split(':', 1)[1].strip() for line in re.sub(r'\x1b\[[0-9;]*m', '', done.stdout + done.stderr).splitlines() if line.startswith('Error') and ':' in line]
                problem = mesh or (next((line for line in said if line.strip('- ') and 'summary' not in line), 'no tetrahedra were made'))
                close = {int(tag) for line in said for pair in re.findall(r'Invalid boundary mesh \([^)]*\) on surface (\d+)(?: surface (\d+))?', line) for tag in pair if tag}
                if close and min(self.thin.get(tag, size) for tag in close) > size / 30:      # two faces close together: finer there and nowhere else
                    self.thin.update({tag: self.thin.get(tag, size) / 2 for tag in close})
                    tries = min(16, tries + 1)
                    continue
                if algorithm == 10:
                    size, around = size / 1.25, around + 4
                algorithm = 11 - algorithm      # 1 Delaunay, 10 HXT
                continue
            if len(mesh.tets) > most and self.hot and attempt < tries - 2:      # finer round the peaks in smaller places
                self.hot = [(at, 0.6 * reach, fine) for at, reach, fine in self.hot]
                continue
            if len(mesh.tets) > most:
                counts.append(len(mesh.tets))
                if len(counts) > 2 and counts[-1] > 0.85 * counts[-3]:      # larger elements no longer help: the small faces set the number
                    raise ValueError(f'It needs about {counts[-1]:,} elements and {most:,} is the most, because of its many small faces.')
                grow = min(2.0 if self.group else 1.6, max(1.12, (len(mesh.tets) / most) ** (1 / 3) * 1.05))
                size, around = size * grow, max(LEAST_AROUND if self.group else 8, int(around / grow))
                continue
            self.around = around
            return mesh
        raise ValueError(f'Gmsh could not mesh this part ({problem or "it needs too many elements"}). Use the Quick solver, or give another element size.')

    def _recipe(self, size: float, around: int, algorithm: int) -> str:
        # the size at the points is said outright: without it Gmsh never goes above a tenth of the part's diagonal, and two large sizes give the same mesh
        lines = ['SetFactory("OpenCASCADE");', 'Merge "part.brep";', f'MeshSize {{ PointsOf {{ Volume{{:}}; }} }} = {size:.9g};', f'Mesh.MeshSizeMax = {size:.9g};', f'Mesh.MeshSizeMin = {min([size / 40, *(fine / 2 for *_, fine in [*self.hot, *self.pressing])]):.9g};',
                 f'Mesh.MeshSizeFromCurvature = {around};', 'Mesh.ElementOrder = 2;', f'Mesh.HighOrderOptimize = {0 if self.group else 2};', f'Mesh.Algorithm3D = {algorithm};', 'Mesh.Optimize = 1;',
                 'Mesh.SaveAll = 1;', 'Mesh.MshFileVersion = 2.2;', 'Mesh.Binary = 0;', f'General.NumThreads = {1 if algorithm == 1 else 4};']
        fields = []
        if around < AROUND[0]:      # larger elements on the roundings, but not on a tightened bolt and what it clamps: there as many as on any other mesh, growing outward
            for bolt in self.bolts:
                (x, y, z), way, fine = bolt['centre'], (bolt['axis'] * bolt['half']).tolist(), 2 * math.pi * bolt['radius'] / AROUND[0]
                for reach, grown in ((1.15, 1.0), (2.4, 1.7), (4.0, 3.0)):
                    number = max(fields, default=0) + 1
                    fields.append(number)
                    lines += [f'Field[{number}] = Cylinder;', *(f'Field[{number}].{axis}Center = {value:.9g};' for axis, value in zip('XYZ', (x, y, z))), *(f'Field[{number}].{axis}Axis = {value:.9g};' for axis, value in zip('XYZ', way)),
                              f'Field[{number}].Radius = {reach * bolt["radius"]:.9g};', f'Field[{number}].VIn = {min(size, grown * fine):.9g};', f'Field[{number}].VOut = {size:.9g};']
        for place in [place for place, *_ in [*self.supports, *self.loads, *self.others] if place['radius'] and place['radius'] < 6 * size]:   # a small patch: about three elements across its radius
            number, (x, y, z), radius = max(fields, default=0) + 1, place['at'], place['radius']
            fields.append(number)
            lines += [f'Field[{number}] = Ball;', f'Field[{number}].XCenter = {x:.9g};', f'Field[{number}].YCenter = {y:.9g};', f'Field[{number}].ZCenter = {z:.9g};',
                      f'Field[{number}].Radius = {1.2 * radius:.9g};', f'Field[{number}].Thickness = {2 * size:.9g};', f'Field[{number}].VIn = {min(size, radius / 3):.9g};', f'Field[{number}].VOut = {size:.9g};']
        for tag, fine in self.thin.items():
            number = max(fields, default=0) + 2
            fields.append(number)
            lines += [f'Field[{number - 1}] = MathEval;', f'Field[{number - 1}].F = "{min(size, fine):.9g}";', f'Field[{number}] = Restrict;', f'Field[{number}].InField = {number - 1};', f'Field[{number}].SurfacesList = {{{tag}}};']
        for at, reach, fine, over in [*((*row, 2 * row[1]) for row in self.hot), *((*row, 4 * max(size - row[2], 0.0) + 1e-6) for row in self.pressing)]:
            number = max(fields, default=0) + 1
            fields.append(number)
            lines += [f'Field[{number}] = Ball;', *(f'Field[{number}].{axis}Center = {value:.9g};' for axis, value in zip('XYZ', at)), f'Field[{number}].Radius = {reach:.9g};',
                      f'Field[{number}].Thickness = {over:.9g};', f'Field[{number}].VIn = {min(size, fine):.9g};', f'Field[{number}].VOut = {size:.9g};']
        if fields:
            last = max(fields) + 1
            lines += [f'Field[{last}] = Min;', f'Field[{last}].FieldsList = {{{", ".join(map(str, fields))}}};', f'Background Field = {last};']
        return '\n'.join(lines) + '\n'

    def _checked(self, found, size: float):
        """The mesh made ready for the solver, or the words for what is wrong with it."""
        nodes, tets, volumes, sides, surfaces, place = found
        tags = np.unique(volumes)
        if len(tags) != len(self.solids):
            return f'{len(tags)} of {len(self.solids)} solids were filled'
        solid = np.searchsorted(tags, volumes)
        straightened, scale = 0, _jacobians(nodes, tets)
        for _ in range(4):                                    # an element a curved side turned inside out gets straight sides
            bad = np.nonzero(scale.min(axis=1) <= 1e-3 * np.abs(scale).max(axis=1))[0]
            if not len(bad):
                break
            straightened += len(bad)
            for one, two, mid in EDGES:
                nodes[tets[bad, mid]] = (nodes[tets[bad, one]] + nodes[tets[bad, two]]) / 2
            scale = _jacobians(nodes, tets)
        if scale[:, :4].min() <= 0:
            return 'some elements are turned inside out'
        filled = np.bincount(solid, _weights(nodes, tets).sum(axis=1), len(self.solids))
        if np.any(np.abs(filled / np.array(self.volumes) - 1) > 0.02):
            return 'the mesh does not fill the solid'
        if self.contacts:
            return self._touching_mesh(nodes, tets, solid, sides, surfaces, place, size, straightened)
        faces, owner, tag, _ = _outside(tets, sides, surfaces, place)
        return Mesh(nodes, tets, solid, faces, solid[owner], tag, size, straightened)

    def _touching_mesh(self, nodes, tets, solid, sides, surfaces, place, size, straightened):
        """The mesh with the parts in contact let go of each other, and the faces that press."""
        from scipy.spatial import cKDTree
        row = np.array([row for _, row in self.solids])[solid]
        shared = contact.pairs_at_faces(tets, row, FACES)
        apart, count = [pair for pair in self.contacts if pair in shared or self.contacts[pair]['point']], len(tets)
        nodes, tets, origin = contact.split(nodes, tets, row, apart)
        faces, owner, tag, number = _outside(tets, sides, surfaces, place, origin)
        mesh = Mesh(nodes, tets, solid, faces, solid[owner], tag, size, straightened, row=row, face_at=np.stack([owner, number], axis=1), pressed=np.zeros(len(faces), dtype=bool))
        where, of = number * count + owner, row[owner]
        for pair, rule in self.contacts.items():
            if pair in shared:
                a, b = (np.searchsorted(where, shared[pair][:, side]) for side in (0, 1))
                mesh.pressed[a] = mesh.pressed[b] = True
                one, two = np.unique(faces[a]), np.unique(faces[b])
                _, i, j = np.intersect1d(origin[one], origin[two], return_indices=True)
                x = nodes[faces[a]]
                normal = np.repeat(np.cross(x[:, 1] - x[:, 0], x[:, 2] - x[:, 0]), 3, axis=0)
                mesh.pairs.append({'rows': pair, 'a': a, 'b': b, 'touch': np.stack([one[i], two[j]], 1), 'at': x[:, :3].reshape(-1, 3), 'normal': normal / np.linalg.norm(normal, axis=1)[:, None], 'friction': rule['friction'], 'point': False})
            elif rule['point']:
                at, away = rule['point']
                found = []
                for part, way in zip(pair, (away, -away)):
                    mine = np.nonzero(of == part)[0]
                    x = nodes[faces[mine]]
                    normal = np.cross(x[:, 1] - x[:, 0], x[:, 2] - x[:, 0])
                    near = np.linalg.norm(x - at, axis=2).min(axis=1)
                    facing = normal @ way > 0.7 * np.linalg.norm(normal, axis=1)
                    close = facing & (near <= near[facing].min(initial=math.inf) + 1e-6)
                    if not close.any():
                        return 'the place where two parts touch was not found'
                    found.append(mine[np.isin(tag[mine], np.unique(tag[mine][close]))])
                a, b = found
                one, two = np.unique(faces[a]), np.unique(faces[b])
                _, i, j = np.intersect1d(origin[one], origin[two], return_indices=True)
                touch = np.stack([one[i], two[j]], 1)
                spots = nodes[touch[:, 0]] if len(touch) else at[None]
                # only the faces round the place: CalculiX starts with every face it is given pressed, and lets go of them a few at a time
                reach = rule.get('reach') or size / 2
                near = lambda chosen, far: chosen[(cKDTree(spots).query(nodes[faces[chosen][:, 3:]].mean(axis=1))[0] <= far)]
                a, b = near(a, reach), near(b, 1.5 * reach)
                if not len(a) or not len(b):
                    return 'the elements where two parts press are too large'
                mesh.nodes[np.unique(faces[a])] += contact.START * away
                mesh.pairs.append({'rows': pair, 'a': a, 'b': b, 'touch': touch, 'at': spots, 'normal': np.tile(away, (len(spots), 1)), 'friction': rule['friction'], 'point': True, 'reach': reach})
        return mesh

    # ---- where a load or support is ----
    def _faces_at(self, mesh: Mesh, place: dict) -> np.ndarray:
        """The outside faces a place means: the flat face(s) on its plane, the whole CAD face when it is curved, or those within its radius."""
        x = mesh.nodes[mesh.faces]
        centre = x[:, 3:].mean(axis=1)
        away = np.linalg.norm(centre - place['at'], axis=1)
        chosen = np.ones(len(x), dtype=bool) if mesh.pressed is None else ~mesh.pressed
        free = chosen.copy()
        if place.get('cylinder'):
            axis, radius, low, high, hole = place['cylinder']
            along = (x - place['at']) @ axis
            out = x - place['at'] - along[:, :, None] * axis
            off = np.abs(np.linalg.norm(out, axis=2) - radius)
            normal = np.cross(x[:, 1] - x[:, 0], x[:, 2] - x[:, 0])
            size = np.linalg.norm(normal, axis=1)
            facing = np.einsum('fd,fd->f', normal, out[:, 3:].mean(axis=1)) * (-1 if hole else 1) > 0.5 * size * radius      # not a face across the end, all its nodes on the rim, nor a pin where a hole is meant
            return np.nonzero(free & (off <= 0.02 + 1e-3 * radius).all(axis=1) & (along >= low - 0.02).all(axis=1) & (along <= high + 0.02).all(axis=1) & facing)[0]
        if place['normal'] is not None:
            off = np.abs((x - place['at']) @ place['normal'])
            loose = 0.02 + 2e-4 * np.linalg.norm(x - place['at'], axis=2)      # a pick is rounded to 0.01 mm and its normal to four decimals
            chosen = free & (off <= loose).all(axis=1)
            for tag in np.unique(mesh.face_tag[chosen]):                         # a strip of a curved face that is nearly flat at the pick is not a flat face
                if tag >= 0 and not chosen[(mesh.face_tag == tag) & free].all():
                    chosen &= mesh.face_tag != tag
            if not chosen.any():                                              # not a flat face: the curved face the point is on
                nearest = int(np.argmin(np.where(free, np.linalg.norm(x - place['at'], axis=2).min(axis=1), np.inf)))
                chosen = free & (mesh.face_tag == mesh.face_tag[nearest])
        if place['radius'] is not None:
            within = chosen & (away <= place['radius'])
            if not within.any():
                within = np.zeros(len(x), dtype=bool)
                within[np.where(chosen, away, np.inf).argmin()] = True
            chosen = within
        return np.nonzero(chosen)[0]

    def _boundary(self, mesh: Mesh):
        held = np.zeros((len(mesh.nodes), 3), dtype=bool)
        force = np.zeros((len(mesh.nodes), 3))
        for place, dofs in self.supports:
            if 'nodes' in place:
                chosen = np.nonzero(place['nodes'](mesh.nodes / MM))[0]
            else:
                chosen = np.unique(mesh.faces[self._faces_at(mesh, place)])
            held[chosen] |= np.array(dofs, dtype=bool)
        for place, total in self.loads:
            faces = mesh.faces[self._faces_at(mesh, place)]
            share = _face_shares(mesh.nodes, faces)
            for axis in range(3):
                np.add.at(force[:, axis], faces.ravel(), (share / share.sum() * total[axis]).ravel())
        groups = [self._spread(mesh, *row) for row in self.wrenches] + ([self._body_forces(mesh)] if self.motion is not None else [])
        for group in groups:
            force += group
        if self.free:
            self.balance = self._in_balance(mesh, groups + ([force - sum(groups)] if self.loads else []))
            held |= self._three_points(mesh)
        return held, force

    def _holds(self, mesh: Mesh, held: np.ndarray):
        """Every separate piece must be held against sliding and turning: six rigid motions, all stopped by the held directions."""
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        links = mesh.tets[:, :1].repeat(9, axis=1).ravel(), mesh.tets[:, 1:].ravel()
        count, piece = connected_components(coo_matrix((np.ones(len(links[0])), links), shape=(len(mesh.nodes),) * 2), directed=False)
        self.pieces = count
        for number in range(count):
            mine = piece == number
            x = mesh.nodes[mine]
            x = (x - x.mean(axis=0)) / max(np.ptp(x, axis=0).max(), 1e-9)
            rows = []
            for axis in range(3):
                y = x[held[mine, axis]]
                unit, zero, one = np.eye(3)[axis], np.zeros(len(y)), np.ones(len(y))
                turn = [np.stack([zero, y[:, 2], -y[:, 1]], 1), np.stack([-y[:, 2], zero, y[:, 0]], 1), np.stack([y[:, 1], -y[:, 0], zero], 1)][axis]
                rows.append(np.hstack([one[:, None] * unit, turn]))
            rows = np.concatenate(rows)
            if len(rows) < 6 or np.linalg.svd(rows, compute_uv=False)[-1] < 1e-4:
                raise Unsupported('The supports leave the part free to move or turn: hold more of it.' if count == 1 else
                                  f'The model is {count} separate pieces and the supports leave one of them free to move: parts must touch, or each be held.')

    def _no_true_value(self, mesh: Mesh, held: np.ndarray) -> tuple:
        """(on or beside a support, on or beside a sharp inside corner, near enough to a support to be raised by it) for each node. Beside: within an element of the
        first mesh, so both meshes leave out the same places. Near enough: at least the usual element size, because small elements at an edge do not make its reach smaller."""
        from scipy.spatial import cKDTree
        if self.zone is None:
            here = _reach(mesh)
            self.zone = [(cKDTree(mesh.nodes[marked]), reach[marked]) if marked.any() else None
                         for marked, reach in ((held.any(axis=1), here), (_inside_corners(mesh), here), (held.any(axis=1), np.maximum(here, mesh.size)))]
        out = []
        for zone in self.zone:
            far, which = zone[0].query(mesh.nodes) if zone else (np.full(len(mesh.nodes), np.inf), 0)
            out.append(far <= zone[1][which] if zone else np.zeros(len(mesh.nodes), dtype=bool))
        return tuple(out)

    def _by_part(self, mesh: Mesh, run: dict) -> list:
        """For each row its own stress in MPa. values: on every node, zero where the part is not. Near a glued boundary: on it, or in an element that touches it."""
        nodes, part, stress = _stress_by_part(mesh, run['inside'], np.array([row for _, row in self.solids]))
        glued = np.bincount(nodes, minlength=len(mesh.nodes)) > 1
        if self.zone is None:      # what is near the glue or a sharp corner is settled on the first mesh, so the same places are compared on the next
            from scipy.spatial import cKDTree
            self.zone = [(cKDTree(mesh.nodes[marked]), _reach(mesh)[marked]) if marked.any() else None for marked in (glued, _inside_corners(mesh))]
        close = []
        for zone in self.zone:
            far, which = zone[0].query(mesh.nodes) if zone else (np.full(len(mesh.nodes), np.inf), 0)
            close.append(far <= zone[1][which] if zone else np.zeros(len(mesh.nodes), dtype=bool))
        near, corner = glued | close[0], close[1]
        edge, ends = np.zeros(len(mesh.nodes), dtype=bool), contact.edges(mesh, run['pairs'])
        if len(ends):
            from scipy.spatial import cKDTree
            edge = cKDTree(ends).query(mesh.nodes)[0] <= _reach(mesh)
        rim = self._at_holds(mesh, run['held']) if self.free else []
        von_mises, out = _von_mises(stress), []
        for index, row in enumerate(self.rows):
            mine, values = part == index, np.zeros(len(mesh.nodes))
            values[nodes[mine]] = von_mises[mine]
            for inside, round_ in rim:
                values[inside] = np.minimum(values[inside], values[round_].max(initial=0.0))
            top, away = int(values.argmax()), np.where(near | corner | edge, 0.0, values)
            clear = away.max()
            limit = row['material'].yield_strength
            out.append({'values': values, 'peak': float(values[top]), 'at': (mesh.nodes[top] / MM).tolist(), 'near_glue': bool(near[top]), 'near_corner': bool(corner[top] and not near[top]), 'near_edge': bool(edge[top]), 'away': away, 'clear_peak': float(clear) or None,
                        'safety_factor': limit / 1e6 / values[top] if limit and values[top] > 0 else None})
        return out

    def _at_holds(self, mesh: Mesh, held: np.ndarray) -> list:
        """[(nodes at a hold, nodes just round them)] for the points that only stop the part drifting. What little a hold carries goes in at one node, and the stress of that
        grows without end as the elements shrink. It is not a stress of the part, so no more than the stress just outside is counted there."""
        points = np.nonzero(held.any(axis=1))[0]
        if self.at_holds is None:
            self.at_holds = float(_reach(mesh)[points].max())
        out = []
        for point in points:
            far = np.linalg.norm(mesh.nodes - mesh.nodes[point], axis=1)
            out.append((np.nonzero(far <= self.at_holds)[0], np.nonzero((far > self.at_holds) & (far <= 2 * self.at_holds))[0]))
        return out

    def _heat_up(self, mesh: Mesh, parts: list):
        """Smaller elements on the next mesh round the highest stresses of each part, away from the glue: up to three places for each."""
        reach, self.hot = _reach(mesh), []
        for part in parts:
            left = part['away'].copy()
            for _ in range(3):
                top = int(left.argmax())
                if left[top] <= 0.7 * part['away'].max() or not left[top]:
                    break
                self.hot.append((mesh.nodes[top], 3 * reach[top], reach[top] / FINER))
                left[np.linalg.norm(mesh.nodes - mesh.nodes[top], axis=1) < 4 * reach[top]] = 0.0

    # ---- parts that press on each other ----
    def _named(self, rows) -> str:
        return ' and '.join(str(self.rows[row].get('name') or self.rows[row].get('id') or f'part {row + 1}') for row in rows[:4]) + (f' and {len(rows) - 4} more' if len(rows) > 4 else '')

    def _not_loose(self, mesh: Mesh, held: np.ndarray, force: np.ndarray):
        sliding, flying = contact.unheld(mesh, held, force)
        if sliding:
            raise Unsupported(f"Nothing stops {'; '.join(self._named(rows) for rows in sliding[:4])} from sliding or turning where only contact holds it. Give the pair a friction value, or glue one of its pairs. No hidden springs are added.")
        if flying:
            raise Unsupported(f"{'; '.join(self._named(rows) for rows in flying[:4])} would come loose: contact can only press, and hold sideways with friction, and that cannot balance the forces here. "
                              'Glue a pair that a bolt or a weld holds, or type a higher friction value if the real one is higher. No hidden springs are added.')

    def _beyond(self, mesh: Mesh, pairs: list) -> bool:
        """Do parts press right to the edge of the faces that were given to it? Then those are made larger, and the mesh is solved again."""
        from scipy.spatial import cKDTree
        more = False
        for pair, found in zip(mesh.pairs, pairs):
            closed = np.nonzero(found['pressure'] > 0)[0]
            if pair['point'] and len(closed) and cKDTree(pair['at']).query(mesh.nodes[closed])[0].max() > 0.85 * pair['reach']:
                self.contacts[pair['rows']]['reach'] = 2 * pair['reach']
                more = True
        return more

    def _press_in(self, mesh: Mesh, pairs: list) -> bool:
        """Smaller elements on the next mesh where parts press at a point or along a line; True when this mesh already has PRESSED of them across half the width."""
        from scipy.spatial import cKDTree
        enough, self.pressing = True, []
        for pair, found in zip(mesh.pairs, pairs):
            if not pair['point']:
                continue
            faces = mesh.faces[pair['a']]
            closed = np.nonzero(found['pressure'] > 0)[0]
            x = mesh.nodes[closed] if len(closed) else mesh.nodes[faces[np.linalg.norm(mesh.nodes[faces[:, :3]].mean(axis=1) - pair['at'][0], axis=1).argmin()]]
            corners = mesh.nodes[faces[np.isin(faces, closed).any(axis=1)][:, :3]] if len(closed) else x[None, :3]
            side = float(np.median(np.linalg.norm(corners[:, 1] - corners[:, 0], axis=1)))
            far = float(cKDTree(pair['at']).query(x)[0].max())      # half the width: from the point or line out to where the pressure ends
            wide = max(far, side / 3)
            self.contacts[pair['rows']]['reach'] = max(1.6 * far, 2 * side)
            enough &= side <= 1.15 * wide / PRESSED
            fine, left = max(wide / PRESSED, side / 5), x
            while len(left) and len(self.pressing) < 200:
                spot = left[0]
                self.pressing.append((spot, 0.5 * wide, fine))
                left = left[np.linalg.norm(left - spot, axis=1) > 0.5 * wide]
        return enough

    def _pieces_balance(self, mesh: Mesh, pairs: list, outside: np.ndarray, holds: np.ndarray, moves: np.ndarray):
        """The forces on every piece between the contacts add up to nothing, or nothing is shown."""
        piece = contact.islands(len(mesh.nodes), mesh.tets)
        left = np.stack([np.bincount(piece, outside[:, axis] + holds[:, axis], piece.max() + 1) for axis in range(3)], axis=1)
        for pair, found in zip(mesh.pairs, pairs):
            left[piece[mesh.faces[pair['a'][0], 0]]] += found['force']
            left[piece[mesh.faces[pair['b'][0], 0]]] -= found['force']
        largest = max([float(np.linalg.norm(found['force'])) for found in pairs] + [float(np.linalg.norm(outside.sum(axis=0))), *(float(np.linalg.norm(outside[piece == n].sum(axis=0))) for n in range(piece.max() + 1))])
        self.pieces_off = float(np.linalg.norm(left, axis=1).max())
        if self.pieces_off > FREE * largest:
            raise ValueError(f'The forces between the parts do not balance: {self.pieces_off:.3g} N is left of {largest:.3g} N, more than {FREE * 100:.0f} %. Nothing is shown. The elements can be too large for a thin part such as a washer: try a smaller element size.')
        size = float(np.linalg.norm(np.ptp(mesh.nodes, axis=0)))
        if np.linalg.norm(moves, axis=1).max() > 0.05 * size:
            raise Unsupported('A part moved more than 5 % of the size of the group: it slides or comes loose, so this small-movement study does not hold. Nothing is shown.')

    def _bolted(self, folder: Path, mesh: Mesh, pairs: list, steps: int) -> list:
        """What each bolt carries when it is tightened and under the loads; every pair gets the force it was pressed with by the bolts alone."""
        text = (folder / 'job.dat').read_text(encoding='utf-8', errors='replace').splitlines()
        before, after, pressed = bolts.read(text, steps - 1), bolts.read(text, steps), contact.totals(text, steps - 1)
        for index, found in enumerate(pairs):
            found['tightened'] = pressed.get(index, (0.0, 0.0, 0.0))[1]
        out = []
        for index, bolt in enumerate(self.bolts):
            if index not in before or index not in after:
                raise ValueError('CalculiX did not give the force in every bolt. Nothing is shown.')
            area, tight = before[index][:2]
            if abs(tight / bolt['force'] - 1) > FREE:
                raise ValueError(f"{self._named([bolt['row']])} carries {tight:.4g} N when it is tightened to {bolt['force']:.4g} N, more than {FREE * 100:.0f} % off. Nothing is shown.")
            _, pull, shear, _, bending = after[index]
            limit, whole = self.rows[bolt['row']]['material'].yield_strength, math.pi * bolt['radius'] ** 2
            most = max(abs(pull), abs(tight)) / whole
            out.append({'row': bolt['row'], 'typed': bolt['force'], 'tightened': tight, 'force': pull, 'shear': shear, 'bending': bending, 'diameter': 2 * bolt['radius'], 'free': bolt['to'] - bolt['from'],
                        'stress': pull / whole, 'bending_stress': 4 * bending / (math.pi * bolt['radius'] ** 3), 'safety_factor': limit / 1e6 / most if limit else None, 'at': (np.asarray(bolt['point']) / MM).tolist()})
        return out

    # ---- solve ----
    def _solve_once(self, folder: Path, command: list, mesh: Mesh, gravity: float, modes: int) -> dict:
        held, force = self._boundary(mesh)
        if self.bolts and not mesh.pairs:
            raise Unsupported('Every pair is glued, so tightening a bolt says nothing about the joint. Set the pairs that the bolt presses together to Contact.')
        if not mesh.pairs:
            self._holds(mesh, held)
        cuts, tets, extra = self._cuts(mesh)
        materials = [self.rows[row]['material'] for _, row in self.solids]
        lines = ['*NODE, NSET=ALL'] + [f'{n + 1},{_num(x)},{_num(y)},{_num(z)}' for n, (x, y, z) in enumerate(mesh.nodes.tolist())]
        for index in range(len(self.solids)):
            mine = np.nonzero(mesh.solid == index)[0]
            lines += [f'*ELEMENT, TYPE=C3D10, ELSET=S{index}'] + [','.join(map(str, [e + 1, *(tets[e] + 1).tolist()])) for e in mine]
        if cuts:
            lines += ['*NODE'] + [f'{len(mesh.nodes) + n + 1},{_num(x)},{_num(y)},{_num(z)}' for n, (x, y, z) in enumerate(extra.tolist())]
        for index, material in enumerate(materials):
            lines += [f'*MATERIAL, NAME=M{index}', '*ELASTIC', f'{_num(material.youngs / 1e6)},{_num(material.poisson)}', '*DENSITY', _num(material.density * 1e-12),
                      f'*SOLID SECTION, ELSET=S{index}, MATERIAL=M{index}']
        any_held = np.nonzero(held.any(axis=1))[0]
        lines += ['*NSET, NSET=HELD'] + [str(n + 1) for n in any_held] + ['*BOUNDARY']
        lines += [f'{n + 1},{axis + 1},{axis + 1}' for n in any_held for axis in range(3) if held[n, axis]]
        often, stiff = '', []
        if mesh.pairs:      # the pressure where two faces lie on each other needs several solves, and only the answer at the full load is written
            often = ', FREQUENCY=9999'
            density = np.array([material.density for material in materials])[mesh.solid] * 1e-12
            weight = np.zeros((len(mesh.nodes), 3))
            if gravity:
                np.add.at(weight[:, 2], mesh.tets.ravel(), (-GRAVITY * MM * gravity * density[:, None] * _weights(mesh.nodes, mesh.tets)).ravel())
            self._not_loose(mesh, held, force + weight)
            for pair in mesh.pairs:
                corners = mesh.nodes[mesh.faces[pair['a']][:, :3]]
                near = np.linalg.norm(corners.mean(axis=1)[:, None] - pair['at'][None, :1], axis=2)[:, 0].argsort()[:20] if pair['point'] else slice(None)
                side = float(np.median(np.linalg.norm(corners[near, 1] - corners[near, 0], axis=1)))
                stiff.append(contact.STIFF * min(self.rows[row]['material'].youngs for row in pair['rows']) / 1e6 / side)
            lines += contact.cards(mesh, stiff) + bolts.cards(cuts, len(mesh.nodes))
        loaded = np.nonzero(np.abs(force).sum(axis=1))[0]
        load = []
        if len(loaded):
            load += ['*CLOAD'] + [f'{n + 1},{axis + 1},{_num(force[n, axis])}' for n in loaded for axis in range(3) if force[n, axis]]
        if gravity:
            load += ['*DLOAD'] + [f'S{index},GRAV,{_num(GRAVITY * MM * gravity)},0.,0.,-1.' for index in range(len(self.solids))]
        stages = len(contact.stages(mesh)) if mesh.pairs else 0
        first = ['*CLOAD', *(f"{cut['ref'] + 1},1,{_num(bolt['force'])}" for cut, bolt in zip(cuts, self.bolts))] if cuts else load
        for stage in range(stages):
            lines += ['*STEP, INC=200', *(contact.harder(mesh, stiff, stage) if stage else []), '*STATIC, SOLVER=SPOOLES', '1.,1.,1e-5', *first, *(['*END STEP'] if stage < stages - 1 else [])]
        if cuts:      # the bolts are tightened: now each keeps its length, and the working loads come on
            told = contact.prints(mesh)[2:] + bolts.prints(cuts)
            lines += [*told, '*END STEP', '*STEP, INC=200', '*STATIC, SOLVER=SPOOLES', '1.,1.,1e-5', '*BOUNDARY, FIXED', *(f"{cut['ref'] + 1},1,1" for cut in cuts)]
            lines += ['*CLOAD, OP=NEW', *(load[1:] if len(loaded) else ['1,1,0.', *load]), *bolts.prints(cuts)]
            stages += 1
        if not mesh.pairs:
            lines += ['*STEP', '*STATIC, SOLVER=SPOOLES', *load]
        lines += [f'*NODE FILE{often}', 'U', f'*EL FILE{often}', 'S', f'*NODE PRINT, NSET=HELD{often}', 'RF', *([f'*EL PRINT, ELSET=S{index}{often}\nS' for index in range(len(self.solids))] if self.group else []), *(contact.prints(mesh) if mesh.pairs else []), '*END STEP']
        if modes:
            lines += ['*STEP', '*FREQUENCY, SOLVER=SPOOLES', str(int(modes)), '*END STEP']
        for old in folder.glob('job.*'):
            old.unlink()
        (folder / 'job.inp').write_text('\n'.join(lines) + '\n', encoding='ascii')
        done = _run([*command, 'job'], folder, 6 * TIME_LIMIT if mesh.pairs else TIME_LIMIT, 'CalculiX')
        said = [line.strip(' *') for line in done.stdout.splitlines() if '*ERROR' in line]
        rounds = 1
        if mesh.pairs:
            whole, rounds = contact.finished(folder / 'job.sta', stages)
            if not whole:
                raise Unsupported('The contact did not settle: CalculiX could not find where the parts press on each other at the full load. Nothing is shown. '
                                  'Glue a pair that does not need contact, or check that friction and what presses the parts together can hold them.')
        fields = _read_frd(folder / 'job.frd', len(mesh.nodes))
        if cuts and fields is None:
            raise ValueError('CalculiX gave no answer for the tightened bolts. Nothing is shown.')
        if fields is None or not np.all(np.isfinite(fields[0])):
            raise ValueError(f'CalculiX could not solve this part: {said[0] if said else f"it stopped with code {done.returncode}"}.')
        moves, stress = fields
        weight = np.zeros((len(mesh.nodes), 3))
        if gravity:
            density = np.array([material.density for material in materials])[mesh.solid] * 1e-12
            np.add.at(weight[:, 2], mesh.tets.ravel(), (-GRAVITY * MM * gravity * density[:, None] * _weights(mesh.nodes, mesh.tets)).ravel())
        printed, frequencies = _read_dat(folder / 'job.dat', len(mesh.nodes))
        outside = force + weight
        reaction = np.where(held, printed - outside, 0.0).sum(axis=0)     # CalculiX prints the force inside the part at a held node: what is applied there comes off
        _balanced(reaction, outside, max(bolt['force'] for bolt in self.bolts) if cuts and not outside.any() else None)
        hold = float(np.linalg.norm(np.where(held, printed - outside, 0.0), axis=1).max())
        inside = _read_inside(folder / 'job.dat', len(mesh.tets)) if self.group else None
        pairs = contact.read(folder, mesh, moves) if mesh.pairs else []
        tight = self._bolted(folder, mesh, pairs, stages) if cuts else []
        if pairs:
            self._pieces_balance(mesh, pairs, outside, np.where(held, printed - outside, 0.0), moves)
        return {'pairs': pairs, 'bolts': tight, 'rounds': rounds, 'inside': inside, 'hold': hold, 'held': held, 'moves': moves, 'stress': stress, 'reaction': reaction, 'applied': outside.sum(axis=0), 'frequencies': frequencies, 'unknowns': int((~held).sum()), 'said': said}

    def solve(self, gravity: float = 1.0, modes: int = 0) -> FittedResult:
        if not self.supports and not self.free:
            raise Unsupported('Add a support: without one the part just moves.')
        found = programs()
        notes, levels, runs = list(self.notes), [], []
        with tempfile.TemporaryDirectory(prefix='mt-fitted-', ignore_cleanup_errors=True) as name:
            folder = Path(name)
            self._write_solid(folder)
            fine = MAX_CONTACT_FINE if self.contacts else MAX_GROUP_FINE
            size, most = self.size, MAX_CONTACT if self.contacts else MAX_GROUP
            level, around, last, grown = 0, AROUND[0], 2, 0
            self.pressing = [(rule['point'][0], size / 4, size / 6) for rule in self.contacts.values() if rule['point']]
            while level < last or (level == 2 and self.hot):
                began = time.perf_counter()
                try:
                    mesh = self._mesh(folder, found['gmsh'], size, around, most)
                except ValueError as late:
                    if level < 2:
                        raise
                    notes.append(f'A third, finer mesh was not made: {late}')      # the answer of the second stands, with the change from the first
                    break
                meshed = time.perf_counter()
                if level == 0 and self.ask:
                    self.ask(len(mesh.tets), meshed - began)
                run = self._solve_once(folder, found['ccx'], mesh, gravity, modes if level == 0 else 0)
                if self.pressing and self._beyond(mesh, run['pairs']):
                    grown += 1
                    if grown > 6:
                        raise Unsupported('The place where two parts press kept growing: they do not touch at a point or along a line for this load. Nothing is shown.')
                    if grown > 1:
                        self.pressing = [(at, 2 * reach, 1.5 * fine) for at, reach, fine in self.pressing]
                    continue
                von_mises = _von_mises(run['stress'])
                if self.group:
                    run['parts'] = self._by_part(mesh, run)
                    von_mises = np.max([row['values'] for row in run['parts']], axis=0)
                else:
                    run['near'] = self._no_true_value(mesh, run['held'])
                    run['clear'] = np.where(run['near'][1] | run['near'][2], 0.0, von_mises)
                runs.append((mesh, run, von_mises))
                levels.append({'size_m': mesh.size / MM, 'elements': len(mesh.tets), 'nodes': len(mesh.nodes), 'max_von_mises': float(von_mises.max()) * 1e6,
                               'max_displacement': float(np.linalg.norm(run['moves'], axis=1).max()) / MM, 'mesh_s': round(meshed - began, 1), 'solve_s': round(time.perf_counter() - meshed, 1)})
                level += 1
                if self.pressing and level < last:
                    if self._press_in(mesh, run['pairs']) or level == 5:      # the next is the last, finer everywhere
                        last = level + 1
                        self.pressing = [(at, reach, fine / REFINE) for at, reach, fine in self.pressing]
                    else:
                        last, size, around, most = level + 2, mesh.size, self.around, fine
                        continue
                if self.group and self.around < AROUND[0] and not self.pressing:      # too large to be fine everywhere: the next meshes are finer only where the stress is highest
                    size, around, most = mesh.size, self.around, fine
                    self._heat_up(mesh, run['parts'])
                else:
                    size, around, most = mesh.size / REFINE, min(AROUND[1], math.ceil(self.around * REFINE)), fine if self.contacts else _finest(len(mesh.tets))
        mesh, run, von_mises = runs[-1]
        if not self.hot and len(mesh.tets) < 1.3 * len(runs[0][0].tets):
            notes.append('The second mesh is hardly finer than the first, so the change in peak stress says little.')
        change = lambda key: 1 - levels[-2][key] / levels[-1][key] if levels[-1][key] > 0 else 0.0
        peak, moved = int(np.argmax(von_mises)), np.linalg.norm(run['moves'], axis=1)
        if self.group and self.around < AROUND[0]:
            notes.append(f'This group is large, so its small roundings have only about {self.around} elements round a full circle. The elements are finer only round the highest stresses of each part, made finer twice. Elsewhere the stress on a rounding can be too low.' + (' The tightened bolts keep their small elements.' if self.bolts else ''))
        if self.at_holds:
            notes.append(f'Within {self.at_holds:.2g} mm of the three points that stop the drift, no more stress is counted than just outside.')
        if mesh.straightened:
            notes.append(f'{mesh.straightened} elements at tight curves have straight sides.')
        materials = [self.rows[row]['material'] for _, row in self.solids]
        by_material, ratios = [], []
        for material in {id(m): m for m in materials}.values():
            mine = np.isin(mesh.solid, [index for index, other in enumerate(materials) if other is material])
            most_here = float(von_mises[np.unique(mesh.tets[mine])].max()) * 1e6
            by_material.append((material, most_here))
            if material.yield_strength and most_here > 0:
                ratios.append(material.yield_strength / most_here)
        unrated = [material.name for material, _ in by_material if not material.yield_strength]
        if unrated:
            notes.append(f'No yield strength for {", ".join(unrated)}: left out of the safety factor.')
        frequencies = runs[0][1]['frequencies']
        if modes and not frequencies:
            notes.append('Natural frequencies not found.')
        result = FittedResult(mesh.size / MM, len(mesh.tets), run['unknowns'], float(moved.max()) / MM, (mesh.nodes[int(moved.argmax())] / MM).tolist(), float(von_mises[peak]) * 1e6,
                              (mesh.nodes[peak] / MM).tolist(), min(ratios) if ratios else None, run['reaction'].tolist(), run['applied'].tolist(), found['name'],
                              change('max_von_mises'), change('max_displacement'), levels, mesh, von_mises * 1e6, run['stress'] * 1e6, run['moves'] / MM, frequencies, notes, by_material)
        result.pairs = [{**pair, **found} for pair, found in zip(mesh.pairs, run['pairs'])]
        result.bolts = run['bolts']
        if self.group:
            result.around = self.around
            result.by_part = [{**row, 'change': 1 - first['peak'] / row['peak'] if row['peak'] > 0 else 0.0,
                               'clear_change': 1 - (first['clear_peak'] or 0.0) / row['clear_peak'] if row['clear_peak'] else None} for first, row in zip(runs[-2][1]['parts'], run['parts'])]
            rated = [row['safety_factor'] for row in result.by_part if row['safety_factor']]
            result.safety_factor = min(rated) if rated else None
            result.max_by_material = [(self.rows[n]['material'], row['peak'] * 1e6) for n, row in enumerate(result.by_part)]
        if self.free:
            result.free = {**self.balance, 'hold_n': run['hold']}
            if run['hold'] > FREE * self.balance['largest_force_n']:
                raise Unsupported(f"The holds that only stop this part from drifting carry {run['hold']:.3g} N of its largest force of {self.balance['largest_force_n']:.3g} N, more than {FREE * 100:.0f} %: its forces do not balance.")
        result.peak_at_support = not self.free and bool(run['held'][peak].any())
        moving = abs(result.peak_change) > SETTLED
        if not self.group:
            support, corner, _wide = run['near']
            result.peak_at_support |= bool(moving and support[peak])
            result.peak_kind = 'support' if result.peak_at_support else 'corner' if corner[peak] and (moving or _inside_corners(mesh)[peak]) else 'mesh' if moving else ''
            clear, before = run['clear'], runs[-2][1]['clear'].max()
            top = int(clear.argmax())
            if clear[top] > 0:
                result.clear_peak, result.clear_at, result.clear_change = float(clear[top]) * 1e6, (mesh.nodes[top] / MM).tolist(), float(1 - before / clear[top])
                result.clear_by_material = [(material, float(clear[np.unique(mesh.tets[np.isin(mesh.solid, [index for index, other in enumerate(materials) if other is material])])].max()) * 1e6)
                                            for material, _ in by_material]
            if self.pieces > 1:
                result.notes.append(f'The model is {self.pieces} separate pieces that do not touch, each held by itself: no force goes from one to another.')
            if sum(row[2] for row in self.overlaps) > 1e-3 * sum(self.volumes):
                result.notes.append(f'Parts overlap by {sum(row[2] for row in self.overlaps):.3g} mm3 in all. Each such place is counted once and joins them.')
            if abs(result.movement_change) > SETTLED:
                result.notes.append(f'The movement has not settled either: it changed by {abs(result.movement_change) * 100:.0f} % between the two meshes.')
        if result.peak_at_support:     # said also when the two meshes happen to agree: there is nothing for them to agree on
            result.notes.insert(0, 'The peak stress is at a support. At the edge of a perfectly stiff hold it has no true value and grows with every finer mesh: read the stress a little away from it.')
        if abs(result.peak_change) > SETTLED:
            result.notes.insert(0, f'The peak stress has not settled: it changed by {abs(result.peak_change) * 100:.0f} % between the last two meshes (more than {SETTLED * 100:.0f} %).'
                                + ('' if result.peak_at_support else ' It is at a sharp inside corner, which has no true peak without a fillet: round the corner in the model.' if result.peak_kind == 'corner'
                                   else ' The mesh is too coarse there: give a smaller element size.' if result.peak_kind == 'mesh' else ' Give a smaller element size. If it keeps growing it is at a sharp inside corner, which has no true peak without a fillet.'))
        return result


# ---- what CalculiX reads and writes ----------------------------------------------------------------------------------------------
def _num(value) -> str:
    """A number for CalculiX, which reads 20 characters and drops the rest without a word: the exponent of a longer one is lost."""
    return f'{float(value):.12g}'


def _balanced(reaction: np.ndarray, outside: np.ndarray, scale: float | None = None):
    """The supports must push back what is applied. An answer that does not balance is wrong everywhere, so it is never shown."""
    off, scale = float(np.linalg.norm(reaction + outside.sum(axis=0))), float(np.linalg.norm(outside, axis=1).sum()) if scale is None else scale
    if not off <= BALANCE * scale + 1e-6:
        raise ValueError(f'CalculiX gave a wrong answer: the supports and the loads differ by {off:.4g} N of {scale:.4g} N. Nothing is shown. Run it again, or use the Quick solver.')


def _read_frd(path: Path, count: int):
    """(movement (n, 3) mm, stress (n, 6) MPa as xx yy zz xy yz zx) of the first step; None when a field is missing."""
    if not path.is_file():
        return None
    found, current = {}, None
    with open(path, encoding='utf-8', errors='replace') as stream:
        for line in stream:
            head = line[:3]
            if head == ' -4':
                name = line.split()[1]
                current = found.setdefault(name, np.full((count, 6), np.nan)) if name in ('DISP', 'STRESS') and name not in found else None
            elif head == ' -1' and current is not None:
                values = [float(line[at:at + 12]) for at in range(13, len(line.rstrip()) - 11, 12)]
                if int(line[3:13]) <= count:      # not the extra nodes of a cut bolt
                    current[int(line[3:13]) - 1, :len(values)] = values
            elif head == ' -3':
                current = None
    if 'DISP' not in found or 'STRESS' not in found or np.isnan(found['STRESS']).any() or np.isnan(found['DISP'][:, :3]).any():
        return None
    return found['DISP'][:, :3], found['STRESS']


def _read_inside(path: Path, count: int) -> np.ndarray:
    """(m, 4, 6) MPa: the stress xx yy zz xy yz zx at the four points inside each element."""
    out, reading = np.full((count, 4, 6), np.nan), False
    for line in path.read_text(encoding='utf-8', errors='replace').splitlines():
        row = line.split()
        if not row:
            continue
        if not row[0].isdigit():
            reading = row[0] == 'stresses'
        elif reading and len(row) == 8:
            xx, yy, zz, xy, xz, yz = map(float, row[2:])
            out[int(row[0]) - 1, int(row[1]) - 1] = xx, yy, zz, xy, yz, xz
    if not np.isfinite(out).all():
        raise ValueError('CalculiX did not give the stress of every element. Run it again.')
    return out


def _read_dat(path: Path, count: int):
    """(force at the held nodes (n, 3) N in the first step, natural frequencies in Hz). A frequency step prints the forces of each shape too: not those."""
    force, frequencies, part, seen = np.zeros((count, 3)), [], '', False
    for line in path.read_text(encoding='utf-8', errors='replace').splitlines() if path.is_file() else []:
        text = line.strip()
        if text.startswith('forces'):
            part, seen = '' if seen else 'force', True
        elif text.startswith('E I G E N V A L U E'):
            part = 'modes'
        elif text.startswith('P A R T I C I P A T I O N'):
            part = ''
        elif text and part:
            row = text.split()
            if row[0].isdigit() and part == 'force' and len(row) == 4:
                force[int(row[0]) - 1] = [float(value) for value in row[1:]]
            elif row[0].isdigit() and part == 'modes' and len(row) >= 4:
                frequencies.append(float(row[3]))
    return force, frequencies
