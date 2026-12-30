"""Steady flow of water, air or another plain fluid through one part, or slowly round one: OpenFOAM's simpleFoam on two meshes of snappyHexMesh.

OpenFOAM is GPL: a separate program in its own folder (MT_OPENFOAM, or openfoam-* beside this repository), called as one. Its environment is set only for the runs started here, on one core.

What it answers, and what it refuses (tools/flow_checks.py holds the known flows behind this):
    inside   laminar below Re 2300, turbulent (k-omega SST with wall functions) above Re 4000; between them no number. The cells at the wall are held at y+ about 50, where the wall model is valid.
    outside  laminar only, and only as long as such flow is steady: Re 40 for a long body, 100 for a compact one.
Smooth walls, one temperature, no compression: air above Mach 0.3 is refused.
Units: SI (m, kg, s, Pa). Pressure inside OpenFOAM is divided by the density.
"""
from __future__ import annotations

import math
import os
import re
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

LAMINAR, TURBULENT = 2300.0, 4000.0
# Re of steady flow round a body, on its smaller width across the flow. Where the wake first changes, from published computations:
#   disc 116.9, still steady, and unsteady from 121 to 125 (Meliga, Chomaz and Sipp, J. Fluid Mech. 633, 2009; 116.5 in Natarajan and Acrivos, J. Fluid Mech. 254, 1993)
#   thin plates 120 when square, down to about 99 at 1.7 times as broad as wide, 104 at 2 and 55 at 6 (Marquet and Larsson, Eur. J. Mech. B/Fluids 49, 2015); a sphere or a cube above 200
#   a very long flat plate 31.6 (Thompson et al., J. Fluid Mech. 751, 2014); a long round cylinder about 47
LONG_BODY, COMPACT, SLOWEST = 30.0, 90.0, 10.0
MACH = 0.3
YPLUS, HIGH, GOOD, SHARE = 50.0, 200.0, (30.0, 300.0), 0.20       # the wall cells wanted in the slowest opening and at most in the fastest, where the wall model is valid, and how much of the wall may lie outside
BALANCE = 0.001                                     # inflow against outflow
SETTLED = {'laminar': 0.002, 'turbulent': 0.01}      # change of the answer from the 100 iterations before to the last 100, and half its swing over both
CHANGE = 0.05                                       # between the two meshes
FINER = 1.4
ACROSS = 14                                         # cells across the narrowest opening on the first mesh
FEWEST = 8
MOST = 900_000                                      # cells of the finer mesh
ROUNDS = {'laminar': 1500, 'turbulent': 2000}       # iterations at most
PATIENT = 500                                       # rounds; until then a run goes on to half the settling limit, after it the limit itself will do
USUAL = {'laminar': 300, 'turbulent': 450}
SPEED = {'laminar': 1.7e-6, 'turbulent': 3.2e-6}     # seconds per cell and iteration on this kind of PC, for the expected time


class MissingProgram(ValueError):
    pass


class Unreliable(ValueError):
    """A check failed: there is no answer to give."""


@dataclass
class Fluid:
    name: str
    density: float          # kg/m3
    viscosity: float        # Pa s
    sound: float | None = None
    celsius: float = 20.0

    @property
    def nu(self) -> float:
        return self.viscosity / self.density


FLUIDS = {'water': Fluid('Water', 998.2, 1.002e-3, 1482.0), 'air': Fluid('Air', 1.204, 1.825e-5, 343.2)}      # at 20 °C and one atmosphere


# ---- the program ---------------------------------------------------------------------------------------------------------
# decided by the known flows of tools/flow_checks.py: behind a sudden widening 23 % of the wall falls outside the range of the wall model
NOT_STRAIGHT = ('This flow is turbulent, and turbulent flow is only solved in a straight channel of one width with one outlet. In our own test behind a sudden widening, too much of the wall was outside what the '
                'wall model is good for. No number is given. Lower the flow until it is laminar, or open a part with a straight channel.')
INSTALL = ('Flow needs OpenFOAM, which is not on this computer. Download OpenFOAM-v2606-windows-mingw.exe from the OpenFOAM project on SourceForge, unpack it into a folder named openfoam-v2606 beside '
           'the LOOM folder, or name its folder in MT_OPENFOAM.')
ONE_CORE = ('OpenFOAM is on this computer but cannot start without Microsoft MPI. To run it on one core, go to {folder}, rename libPstream.dll to libPstream.dll-msmpi, and copy '
            'libPstream.dll-dummy to libPstream.dll.')


def program() -> Path:
    """The folder of OpenFOAM's programs."""
    given = os.environ.get('MT_OPENFOAM')
    for folder in [Path(given)] if given else sorted(Path(__file__).resolve().parents[3].glob('openfoam-*'), reverse=True):
        for exe in folder.glob('**/platforms/win64*/bin/simpleFoam.exe'):
            used, plain = exe.parent / 'libPstream.dll', exe.parent / 'libPstream.dll-dummy'
            if plain.is_file() and not (used.is_file() and used.stat().st_size == plain.stat().st_size) and not (Path(os.environ.get('SystemRoot', 'C:/Windows')) / 'System32/msmpi.dll').is_file():
                raise MissingProgram(ONE_CORE.format(folder=exe.parent))
            return exe.parent
    raise MissingProgram(INSTALL)


class Foam:
    """OpenFOAM's programs run in one folder, one after another; `stop` is an event that ends the one that runs."""
    def __init__(self, folder: Path, limit: float = 3600.0, stop=None):
        self.folder, self.limit, self.stop, self.bin = Path(folder), limit, stop, program()
        root = self.bin.parents[2]
        self.env = {**os.environ, 'WM_PROJECT': 'OpenFOAM', 'WM_PROJECT_VERSION': root.name.split('-')[-1], 'WM_PROJECT_DIR': root.as_posix(), 'FOAM_SIGFPE': 'true',
                    'PATH': f"{self.bin}{os.pathsep}{os.environ.get('PATH', '')}"}
        self.took = {}

    def call(self, name, *arguments, watch=None) -> str:
        log, began = self.folder / f'log.{name}', time.monotonic()
        with log.open('w') as out:
            running = subprocess.Popen([str(self.bin / f'{name}.exe'), *arguments], cwd=self.folder, env=self.env, stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                       creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            try:
                while True:
                    try:
                        running.wait(0.25)
                        break
                    except subprocess.TimeoutExpired:
                        pass
                    if self.stop is not None and self.stop.is_set():
                        raise InterruptedError
                    if time.monotonic() - began > self.limit:
                        raise ValueError(f'The flow took longer than {self.limit / 60:.0f} minutes and was stopped. Try a shorter channel or a larger cell size.')
                    if watch:
                        watch()
            finally:
                if running.poll() is None:
                    running.kill()
                    running.wait()
        self.took[name] = time.monotonic() - began
        said = log.read_text(errors='replace')
        if running.returncode or 'FOAM FATAL' in said:
            if re.search(r'sigFpe::|Floating point exception|\bnan\b', said):
                raise Unreliable('The calculation blew up: the numbers grew without end. Try a smaller cell size.')
            at = said.find('FOAM FATAL')
            raise Unreliable(f"OpenFOAM's {name} stopped: {' '.join(said[at:].split())[:300] if at >= 0 else said[-200:].strip() or running.returncode}")
        return said


# ---- the exact shape --------------------------------------------------------------------------------------------------------
def _walk(shape, kind):
    from OCP.TopExp import TopExp_Explorer
    walk = TopExp_Explorer(shape, kind)
    while walk.More():
        yield walk.Current()
        walk.Next()


def faces_of(shape) -> list:
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopoDS import TopoDS
    return [TopoDS.Face(face) for face in _walk(shape, TopAbs_FACE)]


def triangles(faces, fine: float) -> list:
    """For each face its triangles (n, 3, 3), wound so that their normals leave the solid. The faces are meshed together, so neighbours share the points of their common edges."""
    from OCP.BRep import BRep_Builder, BRep_Tool
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.TopAbs import TopAbs_REVERSED
    from OCP.TopLoc import TopLoc_Location
    from OCP.TopoDS import TopoDS_Compound
    build, together, out = BRep_Builder(), TopoDS_Compound(), []
    build.MakeCompound(together)
    for face in faces:
        build.Add(together, face)
    BRepMesh_IncrementalMesh(together, fine, False, 0.12, True)
    for face in faces:
        place = TopLoc_Location()
        mesh = BRep_Tool.Triangulation_s(face, place)
        if mesh is None:
            raise ValueError('A face of the part could not be divided into triangles.')
        move = place.Transformation()
        points = np.array([[p.X(), p.Y(), p.Z()] for p in (mesh.Node(k).Transformed(move) for k in range(1, mesh.NbNodes() + 1))])
        rows = np.array([mesh.Triangle(k).Get() for k in range(1, mesh.NbTriangles() + 1)]) - 1
        out.append(points[rows[:, ::-1] if face.Orientation() == TopAbs_REVERSED else rows])
    return out


def write_stl(path: Path, named: dict) -> None:
    lines = []
    for name, corners in named.items():
        lines.append(f'solid {name}')
        n = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
        n /= np.maximum(np.linalg.norm(n, axis=1), 1e-300)[:, None]
        for way, (a, b, c) in zip(n, corners):
            lines += ['facet normal %.9g %.9g %.9g' % tuple(way), 'outer loop', *('vertex %.10g %.10g %.10g' % tuple(p) for p in (a, b, c)), 'endloop', 'endfacet']
        lines.append(f'endsolid {name}')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('\n'.join([*lines, '']), encoding='ascii')


def _areas(corners):
    return np.linalg.norm(np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0]), axis=1) / 2


def _gap(point, face) -> float:
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.gp import gp_Pnt
    return BRepExtrema_DistShapeShape(BRepBuilderAPI_MakeVertex(gp_Pnt(*map(float, point))).Vertex(), face).Value()


def _mm(point) -> str:
    return '(' + ', '.join(f'{1000 * float(v):.1f}' for v in point) + ') mm'


@dataclass
class Opening:
    face: object            # the flat lid over it
    rim: int                # the number of the face it is in
    edges: set
    centre: np.ndarray
    way: np.ndarray         # out of the part
    area: float
    width: float            # 4 area / edge length
    round: bool


class Channel:
    """The space inside a solid between its openings: the faces that wet the fluid and a flat lid over every opening."""
    def __init__(self, solid, inlet, outlets):
        self.faces = faces_of(solid)
        self._index()
        self.part = solid
        self.inlet = self._opening(inlet, 'inlet')
        self.outlets = []
        for point in outlets:
            found = self._opening(point, 'outlet')
            if any(found.edges & other.edges for other in (self.inlet, *self.outlets)):
                raise ValueError('The same opening is picked twice. Pick one inlet and at least one other opening as an outlet.')
            self.outlets.append(found)
        if not self.outlets:
            raise ValueError('Pick at least one outlet.')
        self._close()

    @property
    def openings(self) -> list:
        return [self.inlet, *self.outlets]

    def _index(self):
        from OCP.TopAbs import TopAbs_EDGE
        self._known, self.edges, self.at_edge = {}, [], {}
        for number, face in enumerate(self.faces):
            mine = {self._number(edge) for edge in _walk(face, TopAbs_EDGE)}
            self.edges.append(mine)
            for edge in mine:
                self.at_edge.setdefault(edge, set()).add(number)

    def _number(self, edge) -> tuple:
        """The same number for the same edge, whichever face it is met from."""
        rows = self._known.setdefault(hash(edge), [])
        for k, other in enumerate(rows):
            if other.IsSame(edge):
                return hash(edge), k
        rows.append(edge)
        return hash(edge), len(rows) - 1

    def _holes(self, number) -> list:
        """The inner edges of a flat face: [(wire, its edges)]."""
        from OCP.BRepAdaptor import BRepAdaptor_Surface
        from OCP.BRepTools import BRepTools
        from OCP.GeomAbs import GeomAbs_Plane
        from OCP.TopAbs import TopAbs_EDGE, TopAbs_WIRE
        from OCP.TopoDS import TopoDS
        face = self.faces[number]
        if BRepAdaptor_Surface(face).GetType() != GeomAbs_Plane:
            return []
        outer = BRepTools.OuterWire_s(face)
        return [(TopoDS.Wire(wire), {self._number(edge) for edge in _walk(wire, TopAbs_EDGE)}) for wire in _walk(face, TopAbs_WIRE) if not wire.IsSame(outer)]

    def _opening(self, point, name) -> Opening:
        gaps = [_gap(point, face) for face in self.faces]
        near = min(gaps)
        touched = [number for number, gap in enumerate(gaps) if gap <= near + 1e-6]
        rows = [(number, *hole) for number in touched for hole in self._holes(number)]
        if not rows:      # the wall of the channel was picked: the openings it ends in
            rows = [(other, wire, edges) for number in touched for edge in self.edges[number] for other in self.at_edge[edge] if other != number for wire, edges in self._holes(other) if edge in edges]
        if not rows:
            raise ValueError(f'There is no opening at the {name} picked at {_mm(point)}. Click the flat face round the opening, close to its edge.')
        return self._lid(*min(rows, key=lambda row: _gap(point, row[1])), name)

    def _lid(self, rim, wire, edges, name) -> Opening:
        from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
        from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
        from OCP.BRepGProp import BRepGProp
        from OCP.GProp import GProp_GProps
        from OCP.GeomAbs import GeomAbs_Circle
        from OCP.TopAbs import TopAbs_EDGE, TopAbs_REVERSED
        from OCP.TopoDS import TopoDS
        plane = BRepAdaptor_Surface(self.faces[rim]).Plane()
        made = BRepBuilderAPI_MakeFace(plane, wire, True)
        if not made.IsDone():
            raise ValueError(f'The {name} could not be closed with a flat lid.')
        face, props, length = made.Face(), GProp_GProps(), GProp_GProps()
        BRepGProp.SurfaceProperties_s(face, props)
        BRepGProp.LinearProperties_s(wire, length)
        centre, way = props.CentreOfMass(), plane.Axis().Direction()
        way = np.array([way.X(), way.Y(), way.Z()]) * (1 if plane.Direct() else -1) * (-1 if self.faces[rim].Orientation() == TopAbs_REVERSED else 1)
        area = abs(props.Mass())
        circles = [BRepAdaptor_Curve(TopoDS.Edge(edge)).GetType() == GeomAbs_Circle for edge in _walk(wire, TopAbs_EDGE)]
        width = 4 * area / length.Mass()
        return Opening(face, rim, edges, np.array([centre.X(), centre.Y(), centre.Z()]), way, area, width, all(circles) and abs(length.Mass() / (math.pi * width) - 1) < 1e-3)

    def _reach(self, start: Opening, closed: set) -> set:
        """The faces reached from an opening without crossing an edge in `closed`."""
        todo = [number for edge in start.edges for number in self.at_edge[edge] if number != start.rim]
        seen = set(todo)
        while todo:
            for edge in self.edges[todo.pop()] - closed:
                for other in self.at_edge[edge] - seen:
                    seen.add(other)
                    todo.append(other)
        return seen

    def _clear(self) -> None:
        """Nothing of the part may stand in a lid: a ring-shaped opening would be closed straight through what is inside it."""
        from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
        from OCP.BRepGProp import BRepGProp
        from OCP.GProp import GProp_GProps
        for row in self.openings:
            props = GProp_GProps()
            BRepGProp.SurfaceProperties_s(BRepAlgoAPI_Common(row.face, self.part).Shape(), props)
            if abs(props.Mass()) > 1e-6 * row.area:
                raise ValueError(f'Something of the part stands in the opening at {_mm(row.centre)}, as in a ring-shaped inlet. Flow takes openings that are free all over.')

    def _close(self):
        self._clear()
        lids = set().union(*(row.edges for row in self.openings))
        rims = {row.rim for row in self.openings}
        wet = self._reach(self.inlet, lids)
        for number, outlet in enumerate(self.outlets, 1):
            if not any(self.at_edge[edge] - {outlet.rim} & wet for edge in outlet.edges):
                raise ValueError(f'No channel joins the inlet and outlet {number}, at {_mm(outlet.centre)}.')
        if wet & rims:
            missed = self._missed(lids, rims)
            if missed:
                places = '; '.join(f'at {_mm(row.centre)}, {1000 * row.width:.1f} mm wide' for row in missed[:4])
                raise ValueError(f'The channel has {len(missed)} more opening{"s" if len(missed) > 1 else ""} that {"are" if len(missed) > 1 else "is"} not picked: {places}. Pick each as an outlet, or close it in the model.')
            raise ValueError('The channel is not closed: it is open along a side, so there is no inner volume between the inlet and the outlet.')
        self.wet = sorted(wet)
        self.solid, self.volume = self._volume()

    def _missed(self, lids: set, rims: set) -> list:
        """Openings of the channel that were not picked: holes in flat faces which lead outside."""
        holes = {number: self._holes(number) for number in range(len(self.faces))}
        rows = [(number, wire, edges) for number, found in holes.items() for wire, edges in found if not edges & lids]
        closed = set(lids).union(*(row[2] for row in rows))
        while True:      # a step inside the channel also has a hole in a flat face: open those that do not lead outside
            seen = self._reach(self.inlet, closed)
            if seen & rims:
                return []
            met = [row for row in rows if row[2] & closed and any(self.at_edge[edge] & seen for edge in row[2])]
            inner = [row for row in met if not (self._reach(self.inlet, closed - row[2]) & rims)]
            if not inner:
                return [self._lid(*row, 'opening') for row in met]
            closed -= inner[0][2]
            rows = [row for row in rows if row is not inner[0]]

    def _volume(self):
        from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeSolid, BRepBuilderAPI_Sewing
        from OCP.BRepGProp import BRepGProp
        from OCP.BRepLib import BRepLib
        from OCP.GProp import GProp_GProps
        from OCP.TopAbs import TopAbs_SHELL
        from OCP.TopoDS import TopoDS
        sew = BRepBuilderAPI_Sewing(1e-6)
        for face in [*(self.faces[k] for k in self.wet), *(row.face for row in self.openings)]:
            sew.Add(face)
        sew.Perform()
        shells = [TopoDS.Shell(shell) for shell in _walk(sew.SewedShape(), TopAbs_SHELL)]
        if len(shells) != 1 or sew.NbFreeEdges():
            raise ValueError('The channel is not closed: its walls and the lids over the openings do not make one closed volume.')
        solid, props = BRepBuilderAPI_MakeSolid(shells[0]).Solid(), GProp_GProps()
        BRepLib.OrientClosedSolid_s(solid)
        BRepGProp.VolumeProperties_s(solid, props)
        return solid, abs(props.Mass())


def widths(corners: np.ndarray, count: int = 500) -> tuple:
    """How wide the channel is across from places on its wall: (place, way into the channel, width, its share of the wall)."""
    area = _areas(corners)
    keep = area > 1e-9 * area.max()
    corners, area = corners[keep], area[keep]
    pick = np.unique(np.searchsorted(np.cumsum(area) / area.sum(), (np.arange(count) + 0.5) / count).clip(0, len(area) - 1))
    a, u, v = corners[:, 0], corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0]
    out = []
    for k in pick:
        way = np.cross(u[k], v[k])
        way /= np.linalg.norm(way)
        at = corners[k].mean(0)
        h = np.cross(way, v)
        det = np.einsum('ij,ij->i', u, h)
        good = np.abs(det) > 1e-14 * area.max()
        f = np.where(good, 1 / np.where(good, det, 1), 0)
        s = at - a
        q = np.cross(s, u)
        x, y, far = f * np.einsum('ij,ij->i', s, h), f * (q @ way), f * np.einsum('ij,ij->i', v, q)
        hit = good & (x >= -1e-9) & (y >= -1e-9) & (x + y <= 1 + 1e-9) & (far > 1e-7)
        if hit.any():
            out.append((at, way, float(far[hit].min())))
    if not out:
        return np.zeros((0, 3)), np.zeros((0, 3)), np.zeros(0)
    return np.array([row[0] for row in out]), np.array([row[1] for row in out]), np.array([row[2] for row in out])


# ---- the case ---------------------------------------------------------------------------------------------------------------
def _vec(v) -> str:
    return '(' + ' '.join(f'{x:.10g}' for x in v) + ')'


def _words(d: dict) -> str:
    return ' '.join(f'{k} {{ {_words(v)} }}' if isinstance(v, dict) else f'{k} {v};' for k, v in d.items())


def colebrook(re_: float) -> float:
    f = 0.02
    for _ in range(60):
        f = (-2 * math.log10(2.51 / (re_ * math.sqrt(f)))) ** -2
    return f


def _numbers(text: str, columns: int) -> np.ndarray:
    return np.array(text.replace('(', ' ').replace(')', ' ').split(), float).reshape(-1, columns)


def _table(path: Path) -> np.ndarray:
    rows = [[float(x) for x in re.sub(r'[()]', ' ', line).split()] for line in path.read_text().splitlines() if line.strip() and not line.startswith('#')]
    width = min(map(len, rows)) if rows else 0
    return np.array([row[:width] for row in rows if len(row) >= width])


class Mesh:
    """The mesh OpenFOAM made, and its last fields."""
    def __init__(self, folder: Path):
        inside = lambda path: (lambda text: text[text.index('\n(') + 2:text.rindex(')')])(path.read_text())
        self.folder, mesh = folder, folder / 'constant/polyMesh'
        self.points = _numbers(inside(mesh / 'points'), 3)
        self.owner = np.array(inside(mesh / 'owner').split(), int)
        self.faces = inside(mesh / 'faces').split('\n')
        self.patches = {name: (int(count), int(start)) for name, count, start in re.findall(r'(\w+)\s*\{[^}]*?nFaces\s+(\d+);\s*startFace\s+(\d+);', (mesh / 'boundary').read_text())}
        self.time = max((p for p in folder.iterdir() if re.fullmatch(r'[1-9]\d*', p.name)), key=lambda p: int(p.name))

    def corners(self, patch) -> list:
        count, start = self.patches[patch]
        rows = [row for row in self.faces if '(' in row]
        return [self.points[list(map(int, row[row.index('(') + 1:row.index(')')].split()))] for row in rows[start:start + count]]

    def areas(self, patch) -> np.ndarray:
        """Area vectors, out of the fluid."""
        out = []
        for p in self.corners(patch):
            c = p.mean(0)
            out.append(np.cross(p - c, np.roll(p, -1, 0) - c).sum(0) / 2)
        return np.array(out).reshape(-1, 3)

    def cells(self, name) -> np.ndarray:
        text = (self.time / name).read_text()
        kind = 3 if 'volVectorField' in text else 1
        found = re.search(r'internalField\s+nonuniform\s+List<\w+>\s*(\d+)\s*\(', text)
        if not found:
            value = _numbers(re.search(r'internalField\s+uniform\s+([^;]+);', text).group(1), kind)
            return np.repeat(value, self.owner.max() + 1, 0).squeeze()
        end = text.index('\n)', found.end())
        return _numbers(text[found.end():end], kind).squeeze()

    def at(self, name, patch) -> np.ndarray:
        """The values on a patch, or in the cells beside it where the file gives none."""
        text = (self.time / name).read_text()
        kind = 3 if 'volVectorField' in text else 1
        count, start = self.patches[patch]
        part = re.search(rf'\n\s*{patch}\s*\n?\s*\{{(.*?)\n\s*\}}', text[text.index('boundaryField'):], re.S).group(1)
        found = re.search(r'\bvalue\s+nonuniform\s+List<\w+>\s*\d*\s*\((.*?)\)\s*;', part, re.S)
        if found:
            return _numbers(found.group(1), kind).squeeze(1) if kind == 1 else _numbers(found.group(1), kind)
        found = re.search(r'\bvalue\s+uniform\s+([^;]+);', part)
        if found:
            value = np.repeat(_numbers(found.group(1), kind), count, 0)
            return value.squeeze(1) if kind == 1 else value
        return self.cells(name)[self.owner[start:start + count]]


class _Flow:
    """What Inside and Outside share: writing the case, running it on two meshes, and the checks."""
    kind, layers, first = 'laminar', 3, None
    planes = ()      # (point, normal, radius): more places where the mean pressure is wanted (the known flows use it)

    def _write(self, folder: Path, size: float) -> None:
        def put(path, kind, body):
            path = folder / path
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f'FoamFile {{ version 2.0; format ascii; class {kind}; object {path.name}; }}\n{body}', encoding='ascii')
        turbulent = self.kind == 'turbulent'
        coarse, level = self._levels(size)
        low, high, sides = self._box(coarse)
        count = np.maximum(1, np.round((high - low) / coarse)).astype(int)
        corner = [low + (high - low) * p for p in ((0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1))]
        put('system/blockMeshDict', 'dictionary', f"vertices ({' '.join(map(_vec, corner))}); blocks (hex (0 1 2 3 4 5 6 7) {_vec(count)} simpleGrading (1 1 1)); edges (); boundary ("
            + ' '.join(f'{name} {{ type patch; faces (({face})); }}' for name, face in zip(sides, ('0 4 7 3', '1 2 6 5', '0 1 5 4', '3 7 6 2', '0 3 2 1', '4 5 6 7'))) + ');')
        write_stl(folder / 'constant/triSurface/shape.stl', self.surface)
        put('system/surfaceFeatureExtractDict', 'dictionary', 'shape.stl { extractionMethod extractFromSurface; includedAngle 150; writeObj no; }')
        regions, near = {name: {'level': f'({level} {level})', 'patchInfo': {'type': 'wall' if name == 'wall' else 'patch'}} for name in self.surface}, self._near(level)
        boxes = {f'near{k}': {'type': 'box', 'min': _vec(a), 'max': _vec(b)} for k, (a, b, _) in enumerate(near)}
        layers = {'relativeSizes': 'false', 'firstLayerThickness': self.first, 'minThickness': self.first / 2} if self.first else {'relativeSizes': 'true', 'finalLayerThickness': 0.4, 'minThickness': 0.05}
        put('system/snappyHexMeshDict', 'dictionary', _words({
            'castellatedMesh': 'true', 'snap': 'true', 'addLayers': 'true',
            'geometry': {'shape.stl': {'type': 'triSurfaceMesh', 'name': 'shape', 'regions': {name: {'name': name} for name in self.surface}}, **boxes},
            'castellatedMeshControls': {'maxLocalCells': 20000000, 'maxGlobalCells': 20000000, 'minRefinementCells': 0, 'nCellsBetweenLevels': 3, 'resolveFeatureAngle': 30, 'allowFreeStandingZoneFaces': 'false',
                                        'features': f'({{ file "shape.eMesh"; level {level}; }})', 'refinementSurfaces': {'shape': {'level': f'({level} {level})', 'regions': regions}},
                                        'refinementRegions': {**({'shape': {'mode': 'inside', 'levels': f'((1e15 {level}))'}} if self.filled else {}), **{f'near{k}': {'mode': 'inside', 'levels': f'((1e15 {deep}))'} for k, (_, _, deep) in enumerate(near)}},
                                        'locationInMesh': _vec(self._start(size))},
            'snapControls': {'nSmoothPatch': 3, 'tolerance': 2.0, 'nSolveIter': 50, 'nRelaxIter': 5, 'nFeatureSnapIter': 10, 'implicitFeatureSnap': 'false', 'explicitFeatureSnap': 'true', 'multiRegionFeatureSnap': 'true'},
            'addLayersControls': {**layers, 'layers': {'wall': {'nSurfaceLayers': self.layers}}, 'expansionRatio': 1.2, 'nGrow': 0, 'featureAngle': 130, 'nRelaxIter': 5, 'nSmoothSurfaceNormals': 1, 'nSmoothNormals': 3,
                                  'nSmoothThickness': 10, 'maxFaceThicknessRatio': 0.5, 'maxThicknessToMedialRatio': 0.3, 'minMedialAxisAngle': 90, 'nBufferCellsNoExtrude': 0, 'nLayerIter': 50, 'slipFeatureAngle': 30},
            'meshQualityControls': {'maxNonOrtho': 65, 'maxBoundarySkewness': 20, 'maxInternalSkewness': 4, 'maxConcave': 80, 'minVol': 1e-30, 'minTetQuality': 1e-30, 'minArea': -1, 'minTwist': 0.02, 'minDeterminant': 0.001,
                                    'minFaceWeight': 0.05, 'minVolRatio': 0.01, 'minTriangleTwist': -1, 'nSmoothScale': 4, 'errorReduction': 0.75, 'relaxed': {'maxNonOrtho': 75}},
            'mergeTolerance': 1e-6}))
        put('constant/transportProperties', 'dictionary', f'transportModel Newtonian; nu {self.fluid.nu:.10g};')
        put('constant/turbulenceProperties', 'dictionary', 'simulationType RAS; RAS { RASModel kOmegaSST; turbulence on; printCoeffs off; }' if turbulent else 'simulationType laminar;')
        put('system/fvSchemes', 'dictionary', _words({
            'ddtSchemes': {'default': 'steadyState'}, 'gradSchemes': {'default': 'Gauss linear', 'grad(U)': 'cellLimited Gauss linear 1'},
            'divSchemes': {'default': 'none', 'div(phi,U)': 'bounded Gauss linearUpwind grad(U)', 'div(phi,k)': 'bounded Gauss limitedLinear 1', 'div(phi,omega)': 'bounded Gauss limitedLinear 1',
                           'div((nuEff*dev2(T(grad(U)))))': 'Gauss linear'},
            'laplacianSchemes': {'default': 'Gauss linear limited corrected 0.5'}, 'interpolationSchemes': {'default': 'linear'}, 'snGradSchemes': {'default': 'limited corrected 0.5'}, 'wallDist': {'method': 'meshWave'}}))
        put('system/fvSolution', 'dictionary', _words({
            'solvers': {'p': {'solver': 'GAMG', 'smoother': 'GaussSeidel', 'tolerance': 1e-14, 'relTol': 0.05}, 'Phi': {'solver': 'GAMG', 'smoother': 'GaussSeidel', 'tolerance': 1e-14, 'relTol': 0.01},
                        '"(U|k|omega)"': {'solver': 'smoothSolver', 'smoother': 'symGaussSeidel', 'tolerance': 1e-14, 'relTol': 0.1}},
            'potentialFlow': {'nNonOrthogonalCorrectors': 5}, 'SIMPLE': {'consistent': 'yes', 'nNonOrthogonalCorrectors': 0},
            'relaxationFactors': {'equations': {'U': 0.9, '"(k|omega)"': 0.7}}}))
        self._control(folder, 'endTime')
        names = [*sides, *self.surface]
        for name, (dimensions, start, patches) in self._fields(names).items():
            put(f'0/{name}', 'volVectorField' if name == 'U' else 'volScalarField', f'dimensions {dimensions}; internalField uniform {start}; boundaryField {{ {_words(patches)} }}')

    def _control(self, folder: Path, until: str) -> None:
        every = {'writeControl': 'timeStep', 'writeInterval': 1, 'log': 'no'}
        last = {'writeControl': 'writeTime', 'log': 'no'}
        patch = lambda name, field, how: {'type': 'surfaceFieldValue', 'libs': '(fieldFunctionObjects)', 'writeFields': 'no', **every, 'regionType': 'patch', 'name': name, 'operation': how, 'fields': f'({field})'}
        functions = {**{f'flow_{name}': patch(name, 'phi', 'sum') for name in self.ends}, 'pressure_in': patch(self.ends[0], 'p', 'areaAverage'),
                     'force': {'type': 'forces', 'libs': '(forces)', 'patches': '(wall)', 'rho': 'rhoInf', 'rhoInf': self.fluid.density, 'CofR': '(0 0 0)', **every},
                     'tracks': {'type': 'streamLine', 'libs': '(fieldFunctionObjects)', **last, 'setFormat': 'csv', 'U': 'U', 'fields': '(U)', 'direction': 'forward', 'lifeTime': 20000, 'nSubCycle': 4, 'cloud': 'tracks', 'seedSampleSet': self._seeds()},
                     'cut': {'type': 'surfaces', 'libs': '(sampling)', **last, 'surfaceFormat': 'raw', 'fields': '(U)', 'interpolationScheme': 'cellPoint',
                             'surfaces': {'cut': {'type': 'cuttingPlane', 'planeType': 'pointAndNormal', 'pointAndNormalDict': {'point': _vec(self.cut[0]), 'normal': _vec(self.cut[1])}, 'interpolate': 'true'}}}}
        for k, (point, normal, radius) in enumerate(self.planes):
            box = f'({_vec(np.asarray(point) - radius)[1:-1]}) ({_vec(np.asarray(point) + radius)[1:-1]})'
            functions[f'plane{k}'] = {'type': 'surfaceFieldValue', 'libs': '(fieldFunctionObjects)', 'writeFields': 'no', **every, 'regionType': 'sampledSurface', 'name': f'plane{k}', 'operation': 'areaAverage', 'fields': '(p)',
                                      'sampledSurfaceDict': {'type': 'plane', 'point': _vec(point), 'normal': _vec(normal), 'bounds': box, 'interpolate': 'true'}}
        if self.kind == 'turbulent':
            functions['yPlus'] = {'type': 'yPlus', 'libs': '(fieldFunctionObjects)', **last}
        rounds = ROUNDS[self.kind]
        (folder / 'system/controlDict').write_text(
            'FoamFile { version 2.0; format ascii; class dictionary; object controlDict; }\n'
            f'application simpleFoam; startFrom startTime; startTime 0; stopAt {until}; endTime {rounds}; deltaT 1; writeControl timeStep; writeInterval {rounds}; purgeWrite 1; writeFormat ascii; '
            f'writePrecision 9; timeFormat general; runTimeModifiable true; functions {{ {_words(functions)} }}', encoding='ascii')

    def _walls(self, k: float, omega: float) -> dict:
        return {'U': {'type': 'noSlip'}, 'p': {'type': 'zeroGradient'}, 'k': {'type': 'kqRWallFunction', 'value': f'uniform {k:.6g}'}, 'omega': {'type': 'omegaWallFunction', 'value': f'uniform {omega:.6g}'},
                'nut': {'type': 'nutUSpaldingWallFunction', 'value': 'uniform 0'}}

    def _fields(self, names) -> dict:
        k, omega = self._turbulence()
        out = {}
        rows = {name: self._side(name, k, omega) for name in names}
        for field, dimensions, start in (('U', '[0 1 -1 0 0 0 0]', '(0 0 0)'), ('p', '[0 2 -2 0 0 0 0]', '0'), *((('k', '[0 2 -2 0 0 0 0]', f'{k:.6g}'), ('omega', '[0 0 -1 0 0 0 0]', f'{omega:.6g}'), ('nut', '[0 2 -1 0 0 0 0]', '0')) if self.kind == 'turbulent' else ())):
            out[field] = (dimensions, start, {name: row[field] for name, row in rows.items()})
        return out

    def _side(self, name, k, omega) -> dict:
        if name == 'wall':
            return self._walls(k, omega)
        plain = {'type': 'calculated', 'value': 'uniform 0'}
        if name == 'inlet':
            return {'U': self._inflow(), 'p': {'type': 'zeroGradient'}, 'k': {'type': 'fixedValue', 'value': f'uniform {k:.6g}'}, 'omega': {'type': 'fixedValue', 'value': f'uniform {omega:.6g}'}, 'nut': plain}
        if name.startswith('outlet'):
            leave = lambda v: {'type': 'inletOutlet', 'inletValue': f'uniform {v:.6g}', 'value': f'uniform {v:.6g}'}
            return {'U': {'type': 'inletOutlet', 'inletValue': 'uniform (0 0 0)', 'value': 'uniform (0 0 0)'}, 'p': {'type': 'fixedValue', 'value': 'uniform 0'}, 'k': leave(k), 'omega': leave(omega), 'nut': plain}
        slip = {'type': 'slip'}
        return {'U': slip, 'p': slip, 'k': slip, 'omega': slip, 'nut': plain}

    def _turbulence(self) -> tuple:
        return 1.0, 1.0

    # ---- running ----
    def _trace(self, folder: Path) -> np.ndarray:
        """The number the run is judged by, at every iteration so far."""
        raise NotImplementedError

    def _still(self, trace: np.ndarray) -> float | None:
        """How much the answer still changes, as a share of itself; None: too early to say."""
        if len(trace) < 200:
            return None
        last, before = trace[-100:], trace[-200:-100]
        size = abs(last.mean()) or 1e-300
        return float(max(abs(last.mean() - before.mean()), np.ptp(trace[-200:]) / 2) / size)

    def run(self, folder: Path, size: float, stop=None, tell=lambda text: None, limit: float = 3600.0, name: str = '') -> dict:
        """One mesh: made, solved until the answer has settled, and read."""
        folder.mkdir(parents=True, exist_ok=True)
        foam = Foam(folder, limit, stop)
        self._write(folder, size)
        tell(f'{name}making the mesh')
        foam.call('blockMesh')
        foam.call('surfaceFeatureExtract')
        foam.call('snappyHexMesh', '-overwrite')
        said = foam.call('checkMesh')
        cells = int(re.search(r'cells:\s+(\d+)', said).group(1))
        patches = Mesh_patches(folder)
        lost = [name_ for name_ in self.surface if not patches.get(name_)]
        if lost:
            raise Unreliable(f'The mesh lost the {lost[0]}: the cells are too large for it. Give a smaller cell size.')
        tell(f'{name}{cells:,} cells: starting')
        foam.call('potentialFoam')
        state = {'asked': False, 'next': time.monotonic() + 2, 'left': None}

        def watch():
            if state['asked'] or time.monotonic() < state['next']:
                return
            state['next'] = time.monotonic() + 2
            try:
                trace = self._trace(folder)
            except (OSError, ValueError, IndexError, StopIteration):
                return
            state['left'] = self._still(trace)
            tell(f'{name}{cells:,} cells: round {len(trace)}' + (f", still changing {100 * state['left']:.2g} %" if state['left'] is not None else ''))
            if state['left'] is not None and state['left'] <= SETTLED[self.kind] / (2 if len(trace) < PATIENT else 1.05):      # half the limit while that comes soon, then the limit itself
                state['asked'] = True
                self._control(folder, 'writeNow')
        foam.call('simpleFoam', watch=watch)
        trace = self._trace(folder)
        still = self._still(trace)
        if still is None or not math.isfinite(still) or still > SETTLED[self.kind]:
            raise Unreliable(f'The answer kept changing, by {100 * (still or 1):.2g} % at the end, so there is no steady answer to give. The flow itself may be unsteady.')
        flows = {end: float(_table(next((folder / f'postProcessing/flow_{end}').glob('*/surfaceFieldValue.dat')))[-1, 1]) for end in self.ends}
        given = -flows[self.ends[0]]
        off = abs(sum(flows.values()) / given)
        if off > BALANCE:
            raise Unreliable(f'What flows in and what flows out differ by {100 * off:.2g} %, more than {100 * BALANCE:g} %.')
        found = {'cells': cells, 'rounds': len(trace), 'still': still, 'balance': off, 'flows': flows, 'size': size, 'seconds': sum(foam.took.values()), 'mesh_ok': 'Mesh OK' in said,
                 'planes': [float(_table(next((folder / f'postProcessing/plane{k}').glob('*/surfaceFieldValue.dat')))[-1, 1]) * self.fluid.density for k in range(len(self.planes))]}
        force = _table(next((folder / 'postProcessing/force').glob('*/force*.dat')))[-1]
        found['force'] = [float(v) for v in force[1:4]]
        found.update(self._read(Mesh(folder), found))
        return found

    def _wall_model(self, mesh: Mesh) -> dict:
        """y+ over the wall: its middle value by area, and the share of the wall outside the range the wall model is made for."""
        value, area = mesh.at('yPlus', 'wall'), np.linalg.norm(mesh.areas('wall'), axis=1)
        order = np.argsort(value)
        middle = float(value[order][np.searchsorted(np.cumsum(area[order]), area.sum() / 2)])
        return {'yplus': middle, 'yplus_low': float(area[value < GOOD[0]].sum() / area.sum()), 'yplus_high': float(area[value > GOOD[1]].sum() / area.sum())}

    def solve(self, folder: Path, stop=None, tell=lambda text: None, limit: float = 3600.0, keep=None) -> list:
        """Both meshes. The wall cells of a turbulent run are set again from what the first mesh found."""
        out = []
        for level, size in enumerate((self.size, self.size / FINER)):
            out.append(self.run(Path(folder) / f'mesh{level + 1}', size, stop, tell, limit, f'mesh {level + 1} of 2, '))
            if self.kind == 'turbulent' and level == 0:
                was = out[0]['yplus']
                wanted = YPLUS / was if was < 0.8 * YPLUS else HIGH / was if was > HIGH else 1.0
                self.first = min(self.first * min(2.0, max(0.5, wanted)), size / FINER)
        last = out[-1]
        if self.kind == 'turbulent':
            outside = last['yplus_low'] + last['yplus_high']
            if outside > SHARE:
                raise Unreliable(f"The wall model is only good for y+ from {GOOD[0]:.0f} to {GOOD[1]:.0f}, and {100 * outside:.0f} % of the wall is outside that ({100 * last['yplus_low']:.0f} % below, "
                                 f"{100 * last['yplus_high']:.0f} % above). At most {100 * SHARE:.0f} % is accepted, so no number is given.")
        return out

    # ---- pictures ----
    def tracks(self, folder: Path) -> list:
        """[[x, y, z, speed], ...] along each streamline."""
        found = sorted((folder / 'postProcessing').glob('**/tracks/**/*.csv'))
        if not found:
            return []
        rows = [line.split(',') for line in found[-1].read_text().splitlines()]
        head, data = [word.strip().strip('"') for word in rows[0]], [row for row in rows[1:] if len(row) == len(rows[0])]
        if not data:
            return []
        table = np.array(data, float)
        column = {name: k for k, name in enumerate(head)}
        place = [column[name] for name in ('x', 'y', 'z')] if 'x' in column else [0, 1, 2]
        speed = [k for name, k in column.items() if name.startswith('U')][:3] or [3, 4, 5]
        out, line = [], np.column_stack([table[:, place], np.linalg.norm(table[:, speed], axis=1)])
        jumps = np.nonzero(np.linalg.norm(np.diff(line[:, :3], axis=0), axis=1) > 4 * self.size)[0] + 1
        return [piece for piece in np.split(line, jumps) if len(piece) > 3]


def Mesh_patches(folder: Path) -> dict:
    return {name: int(count) for name, count in re.findall(r'(\w+)\s*\{[^}]*?nFaces\s+(\d+);', (folder / 'constant/polyMesh/boundary').read_text())}


class Inside(_Flow):
    """Flow through one part. `flow` is m3/s through the inlet, or `speed` the mean speed there. beyond: the known flows try turbulent shapes the app refuses. arrives: 'even' (the same speed all over the inlet) or 'pipe' (as from a long round pipe)."""
    filled = True

    def __init__(self, solid, inlet, outlets, fluid: Fluid, flow: float | None = None, arrives: str = 'even', size: float | None = None, planes=(), speed: float | None = None, beyond: bool = False):
        self.fluid, self.arrives, self.planes = fluid, arrives, tuple(planes)
        self.channel = Channel(solid, inlet, outlets)
        opening = self.channel.inlet
        self.flow = float(flow) if flow is not None else float(speed) * opening.area
        if not self.flow > 0 or not math.isfinite(self.flow):
            raise ValueError('Give a flow larger than 0.')
        if arrives == 'pipe' and not opening.round:
            raise ValueError('Flow as from a long pipe needs a round inlet. Choose an even inflow.')
        self.ends = ['inlet', *(f'outlet{k}' for k in range(1, len(self.channel.outlets) + 1))]
        self.speed = self.flow / opening.area
        self.reynolds = self.speed * opening.width / fluid.nu
        self.openings = [(row, self.flow if k == 0 else self.flow / len(self.channel.outlets)) for k, row in enumerate(self.channel.openings)]
        fine = min(row.width for row in self.channel.openings)
        corners = triangles([*(self.channel.faces[k] for k in self.channel.wet), *(row.face for row in self.channel.openings)], fine / 400)
        count = len(self.channel.wet)
        self.surface = {'wall': np.concatenate(corners[:count]), **dict(zip(self.ends, corners[count:]))}
        self.places = widths(self.surface['wall'])
        # the part's own normals leave the part, so on the channel's wall they point into the channel
        self.narrow = min(fine, float(np.quantile(self.places[2], 0.1))) if len(self.places[2]) else fine
        self.kind = self._which()
        if self.kind == 'turbulent' and not beyond and not self._straight():
            raise ValueError(NOT_STRAIGHT)
        if self.speed * (opening.area / min(row.area for row in self.channel.openings)) > MACH * (fluid.sound or math.inf):
            raise ValueError(f'The {fluid.name.lower()} would pass Mach {MACH:g}, where it compresses. Flow leaves that out, so no number is given.')
        self.size = size or self.narrow / ACROSS
        if self.kind == 'turbulent':
            width = min(row.width for row in self.channel.openings)
            friction = []      # the friction speed of fully developed flow at every opening
            for row, flow in self.openings:
                speed = flow / row.area
                friction.append(speed * math.sqrt(colebrook(max(speed * row.width / fluid.nu, TURBULENT)) / 8))
            self.first, self.layers = 2 * fluid.nu * min(YPLUS / min(friction), HIGH / max(friction)), 2
            if self.first > width / 10:
                raise ValueError(f'At Reynolds number {self.reynolds:,.0f} the flow is turbulent but still so slow that the wall model does not fit in the channel. No number is given: raise the flow until the Reynolds number is about {self._lowest():,.0f}.')
            self.size = max(self.size, FINER * 1.05 * self.first)
        self.cells = [self._count(self.size / finer) for finer in (1, FINER)]
        if self.cells[1] > MOST:
            raise ValueError(f'The channel is long and narrow: it needs about {self.cells[1] / 1e6:.1f} million cells, and {MOST / 1e6:g} million is the most here. Take a shorter piece of the channel.')
        a, way = opening.centre, -opening.way
        far = max(self.channel.outlets, key=lambda row: float(np.linalg.norm(np.cross(row.centre - a, way)))).centre - a
        across = np.cross(way, far)
        if np.linalg.norm(across) < 1e-3 * (np.linalg.norm(far) or 1):
            across = np.cross(way, np.eye(3)[int(np.argmin(np.abs(way)))])
        self.cut = (a + 1e-4 * opening.width * across / np.linalg.norm(across), across / np.linalg.norm(across))

    def _straight(self) -> bool:
        """One way in and one out, with every wall along the line between them."""
        corners = self.surface['wall'].reshape(-1, 3, 3)
        normals = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
        return len(self.channel.outlets) == 1 and float(np.abs(normals @ self.channel.inlet.way).sum()) < 1e-3 * float(np.linalg.norm(normals, axis=1).sum())

    def _lowest(self) -> float:
        re_ = TURBULENT
        while 2 * YPLUS / (re_ * math.sqrt(colebrook(re_) / 8)) > 0.1:
            re_ *= 1.05
        return round(re_, -3)

    def _which(self) -> str:
        every = [flow / row.area * row.width / self.fluid.nu for row, flow in self.openings]
        self.reynolds_all = every
        if max(every) <= LAMINAR:
            return 'laminar'
        if min(every) >= TURBULENT:
            return 'turbulent'
        raise ValueError(f'The Reynolds number is {", ".join(f"{v:,.0f}" for v in every)} at the openings. Below {LAMINAR:,.0f} the flow is laminar and above {TURBULENT:,.0f} turbulent. Between them, or with some of each, '
                         'it can be either, so no answer is reliable and none is given. Change the flow or the size of the openings.')

    def _count(self, size) -> float:
        wall = float(_areas(self.surface['wall']).sum())
        return self.channel.volume / size ** 3 + self.layers * wall / size ** 2

    def minutes(self) -> float:
        rounds = USUAL[self.kind] * (2.5 if len(self.channel.outlets) > 1 else 1)      # flow that divides settles later: the test manifold took over 600
        return sum(count * (rounds * SPEED[self.kind] + 1.3e-4) for count in self.cells) / 60 + 0.2

    def _levels(self, size):
        return 2 * size, 1

    def _box(self, coarse):
        points = np.concatenate([rows.reshape(-1, 3) for rows in self.surface.values()])
        low, high = points.min(0) - 1.37 * coarse, points.max(0) + 1.41 * coarse
        return low, low + np.ceil((high - low) / coarse) * coarse, [f'box{k}' for k in range(6)]

    def _near(self, level):
        return []

    def _start(self, size):
        rows, opening = self.surface['inlet'], self.channel.inlet
        return rows[int(np.argmax(_areas(rows)))].mean(0) - opening.way * 0.137 * self.narrow + 0.00713 * self.narrow * np.array([1, 0.61, 0.37])

    def _seeds(self):
        return {'type': 'patchSeed', 'axis': 'xyz', 'patches': '(inlet)', 'maxPoints': 40}

    def _turbulence(self):
        k = 1.5 * (0.05 * self.speed) ** 2
        return k, math.sqrt(k) / (0.09 ** 0.25 * 0.07 * self.channel.inlet.width)

    def _side(self, name, k, omega):
        if name.startswith('box'):
            return {field: {'type': 'zeroGradient'} for field in ('U', 'p', 'k', 'omega', 'nut')}
        side = super()._side(name, k, omega)
        if name == 'inlet' and self.arrives == 'pipe' and self.kind == 'turbulent':
            s, pull = self._out(0.999), self._pull()
            kinetic = f'{pull ** 2:.8g}*(0.8 + 2.5*pow({s}, 2))'      # from 1/sqrt(0.09) of the pull squared at the wall to about 0.8 in the middle
            eddy = f'({0.41 * pull * self.channel.inlet.width / 12:.8g}*(1 - pow({s}, 2))*(1 + 2*pow({s}, 2)))'      # Reichardt's eddy viscosity of a pipe
            side['k'] = {'type': 'exprFixedValue', 'value': f'uniform {k:.6g}', 'valueExpr': f'"{kinetic}"'}
            side['omega'] = {'type': 'exprFixedValue', 'value': f'uniform {omega:.6g}', 'valueExpr': f'"{kinetic}/{eddy}"'}
        return side

    def _out(self, most: float) -> str:
        """How far out a place of the round inlet is: 0 in the middle, 1 at the wall."""
        opening = self.channel.inlet
        return f'min(mag(pos() - vector({",".join(f"{v:.10g}" for v in opening.centre)}))/{opening.width / 2:.10g}, {most:g})'

    def _pull(self) -> float:
        """The friction speed of a long smooth pipe as wide as the inlet."""
        return self.speed * math.sqrt(colebrook(self.speed * self.channel.inlet.width / self.fluid.nu) / 8)

    def _inflow(self):
        opening = self.channel.inlet
        way = -opening.way
        if self.arrives == 'even':
            return {'type': 'flowRateInletVelocity', 'volumetricFlowRate': f'constant {self.flow:.10g}', 'extrapolateProfile': 'no', 'value': f'uniform {_vec(self.speed * way)}'}
        s = self._out(1 if self.kind == 'laminar' else 0.999)
        if self.kind == 'laminar':
            shape = f'(1 - pow({s}, 2))'      # the parabola
        else:      # Reichardt's profile of a long pipe: the log law of the wall, right up to the middle
            wall = self._pull() * opening.width / 2 / self.fluid.nu
            shape = f'(log(max({wall:.8g}*(1 - {s})*1.5*(1 + {s})/(1 + 2*pow({s}, 2)), 1))/0.41 + 5.5)'
        return {'type': 'exprFixedValue', 'value': f'uniform {_vec(self.speed * way)}', 'valueExpr': f'"{self.flow:.10g}*{shape}/sum(area()*{shape})*vector({",".join(f"{v:.10g}" for v in way)})"'}

    def _trace(self, folder):
        return _table(next((folder / 'postProcessing/pressure_in').glob('*/surfaceFieldValue.dat')))[:, 1] * self.fluid.density

    def _read(self, mesh: Mesh, found: dict) -> dict:
        rho = self.fluid.density
        carried = {}
        for name in self.ends:
            area, speed, p = mesh.areas(name), mesh.at('U', name), mesh.at('p', name)
            through = np.einsum('ij,ij->i', area, speed)
            size = np.linalg.norm(area, axis=1)
            carried[name] = {'p': float((p * size).sum() / size.sum()) * rho, 'total': float(((p + (speed ** 2).sum(1) / 2) * through).sum() / through.sum()) * rho, 'flow': float(through.sum())}
        out = sum(max(carried[name]['flow'], 0) for name in self.ends[1:])
        total = carried['inlet']['total'] - sum(max(carried[name]['flow'], 0) * carried[name]['total'] for name in self.ends[1:]) / out
        speed = np.linalg.norm(mesh.cells('U'), axis=1)
        given = abs(carried['inlet']['flow'])
        answer = {'loss': carried['inlet']['p'], 'total_loss': total, 'top_speed': float(speed.max()), 'split': [carried[name]['flow'] / out for name in self.ends[1:]], 'given': given}
        if abs(given / self.flow - 1) > 0.005:      # a mesh whose inlet has another size than the opening
            raise Unreliable(f'The mesh lets in {100 * (given / self.flow - 1):+.2g} % of the flow asked for. Give a smaller cell size.')
        if self.fluid.sound and answer['top_speed'] > MACH * self.fluid.sound:
            raise Unreliable(f"The highest speed, {answer['top_speed']:.0f} m/s, passes Mach {MACH:g}, where the {self.fluid.name.lower()} compresses. Flow leaves that out, so no number is given.")
        answer.update(self._wall_model(mesh) if self.kind == 'turbulent' else {})
        self._same_kind(mesh, speed)
        return answer

    def _same_kind(self, mesh, speed) -> None:
        """Whether the flow is of one kind all through the channel: the Reynolds number across it, at places all over the wall, from the highest speed there."""
        from scipy.spatial import cKDTree
        at, way, wide = self.places
        if not len(at):
            return
        tree = cKDTree(self._centres(mesh))
        across = np.array([0.15, 0.3, 0.5, 0.7, 0.85])
        points = at[:, None] + way[:, None] * (wide[:, None] * across)[:, :, None]
        local = speed[tree.query(points.reshape(-1, 3))[1]].reshape(len(at), -1).max(1) * wide / 2 / self.fluid.nu
        if self.kind == 'laminar' and (local > LAMINAR).mean() > 0.05:
            raise Unreliable(f'At the openings the flow is laminar, but in narrower places inside the Reynolds number reaches about {np.quantile(local, 0.98):,.0f}, above {LAMINAR:,.0f}. No answer is reliable there, so none is given.')

    @staticmethod
    def _centres(mesh) -> np.ndarray:
        rows = [row for row in mesh.faces if '(' in row]
        middle = np.array([mesh.points[list(map(int, row[row.index('(') + 1:row.index(')')].split()))].mean(0) for row in rows])
        text = (mesh.folder / 'constant/polyMesh/neighbour').read_text()
        near = np.array(text[text.index('\n(') + 2:text.rindex(')')].split(), int)
        cell, face = np.concatenate([mesh.owner, near]), np.concatenate([np.arange(len(mesh.owner)), np.arange(len(near))])
        total = np.stack([np.bincount(cell, middle[face, k]) for k in range(3)], 1)
        return total / np.bincount(cell)[:, None]


class Outside(_Flow):
    """Slow, steady flow round one body in open fluid. way: where the fluid flows to."""
    filled, layers = False, 3

    def __init__(self, solid, fluid: Fluid, speed: float, way=(1, 0, 0), size: float | None = None):
        self.fluid, self.speed = fluid, float(speed)
        if not self.speed > 0 or not math.isfinite(self.speed):
            raise ValueError('Give a speed larger than 0.')
        way = np.asarray(way, float)
        if np.count_nonzero(np.abs(way) > 1e-9) != 1:
            raise ValueError('The flow goes along X, Y or Z.')
        axis = int(np.argmax(np.abs(way)))
        turn = np.zeros((3, 3))       # rows: the axes of the box in the model; the flow runs along the first
        turn[0, axis] = np.sign(way[axis])
        turn[1, (axis + 1) % 3] = 1
        turn[2] = np.cross(turn[0], turn[1])
        self.turn = turn
        faces = faces_of(solid)
        rough = np.concatenate(triangles(faces, 1e-3)) @ turn.T
        span = np.ptp(rough.reshape(-1, 3), axis=0)
        self.width, self.breadth, self.length = float(min(span[1:])), float(max(span[1:])), float(span[0])
        self.reynolds = self.speed * self.width / fluid.nu
        compact = self.breadth <= 1.5 * self.width
        self.limit = COMPACT if compact else LONG_BODY
        if self.reynolds > self.limit:
            raise ValueError(f'The Reynolds number is {self.reynolds:,.0f}. Round a {"compact" if compact else "long"} body like this the flow is only sure to be steady and laminar up to about {self.limit:.0f}. Above that no drag is given: '
                             'the turbulent drag of a car body came out about 35 % wrong in our own test.')
        if self.reynolds < SLOWEST:
            raise ValueError(f'The Reynolds number is {self.reynolds:.2g}. Below {SLOWEST:.0f} the flow reaches so far from the body that the box round it changes the answer, so no drag is given.')
        self.surface = {'wall': np.concatenate(triangles(faces, self.width / 1000)) @ turn.T}
        points = self.surface['wall'].reshape(-1, 3)
        self.low, self.high = points.min(0), points.max(0)
        self.size = size or self.width / 28
        self.frontal = self._shadow()
        self.ends = ['inlet', 'outlet']
        middle = (self.low + self.high) / 2
        self.cut = (middle + np.array([0, 0, 1e-4 * self.width]), np.array([0.0, 0, 1]))
        self.cells = [self._count(self.size / finer) for finer in (1, FINER)]
        if self.cells[1] > MOST:
            raise ValueError(f'The body is long and thin: it needs about {self.cells[1] / 1e6:.1f} million cells, and {MOST / 1e6:g} million is the most here.')

    def _shadow(self) -> float:
        """The area the flow sees: the outline along the flow, on a fine grid."""
        flat = self.surface['wall'][:, :, 1:]
        low, step = self.low[1:], max(self.high[1:] - self.low[1:]) / 800
        shape = np.ceil((self.high[1:] - low) / step).astype(int) + 1
        grid = np.zeros(shape, bool)
        for a, b, c in (flat - low) / step - 0.5:
            x0, y0 = np.maximum(np.floor(np.minimum(np.minimum(a, b), c)).astype(int), 0)
            x1, y1 = np.ceil(np.maximum(np.maximum(a, b), c)).astype(int) + 1
            turn = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
            if abs(turn) < 1e-12:
                continue
            x, y = np.mgrid[x0:min(x1, shape[0]), y0:min(y1, shape[1])]
            u = ((x - a[0]) * (c[1] - a[1]) - (y - a[1]) * (c[0] - a[0])) / turn
            v = ((b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0])) / turn
            grid[x0:min(x1, shape[0]), y0:min(y1, shape[1])] |= (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9)
        return float(grid.sum() * step * step)

    def _count(self, size) -> float:
        wall = float(_areas(self.surface['wall']).sum())
        near = [np.prod(b - a) / (size * 2 ** (5 - deep)) ** 3 for a, b, deep in self._near(5)]
        return 1.4 * sum(near) + (self.layers + 6) * wall / size ** 2 + 60 * 40 * 40 / 8

    def minutes(self) -> float:
        return sum(count * (USUAL['laminar'] * SPEED['laminar'] + 1.3e-4) for count in self.cells) / 60 + 0.2

    def _levels(self, size):
        return 32 * size, 5

    def _box(self, coarse):
        far = 15 * max(self.width, 0.6 * self.breadth)
        low, high = self.low - far, self.high + far * np.array([1.8, 1, 1])
        return low, low + np.ceil((high - low) / coarse) * coarse, ['inlet', 'outlet', 'side0', 'side1', 'side2', 'side3']

    def _near(self, level):
        d = self.width
        return [(self.low - d, self.high + d * np.array([3.0, 1, 1]), level - 2), (self.low - 2.5 * d, self.high + d * np.array([8.0, 2.5, 2.5]), level - 3)]

    def _start(self, size):
        return self.low - np.array([3.0137, 3.0219, 3.0311]) * self.width

    def _seeds(self):
        middle, half = (self.low + self.high) / 2, (self.high - self.low) / 2 + 0.6 * self.width
        x = self.low[0] - 2 * self.width
        rows = [_vec((x, middle[1] + u * half[1], middle[2] + v * half[2])) for u in np.linspace(-1, 1, 7) for v in (-0.6, 0.01, 0.6)]
        return {'type': 'cloud', 'axis': 'xyz', 'points': f"({' '.join(rows)})"}

    def _inflow(self):
        return {'type': 'fixedValue', 'value': f'uniform ({self.speed:.10g} 0 0)'}

    def _trace(self, folder):
        return _table(next((folder / 'postProcessing/force').glob('*/force*.dat')))[:, 1]

    def _read(self, mesh, found) -> dict:
        speed = np.linalg.norm(mesh.cells('U'), axis=1)
        push = 0.5 * self.fluid.density * self.speed ** 2 * self.frontal
        return {'drag': found['force'][0], 'coefficient': found['force'][0] / push, 'top_speed': float(speed.max()), 'force': (np.array(found['force']) @ self.turn).tolist()}


def cut_picture(flow: _Flow, folder: Path) -> tuple:
    """(points, triangles, speed) of the plane through the flow."""
    from scipy.spatial import Delaunay, cKDTree
    found = sorted((folder / 'postProcessing/cut').glob('*/*.raw'))
    if not found:
        return np.zeros((0, 3)), np.zeros((0, 3), int), np.zeros(0)
    table = _table(found[-1])
    points, speed = table[:, :3], np.linalg.norm(table[:, 3:6], axis=1)
    origin, normal = np.asarray(flow.cut[0]), np.asarray(flow.cut[1])
    u = np.cross(normal, np.eye(3)[int(np.argmin(np.abs(normal)))])
    u /= np.linalg.norm(u)
    v = np.cross(normal, u)
    flat = np.column_stack([(points - origin) @ u, (points - origin) @ v])
    _, keep = np.unique(np.round(flat / (1e-3 * flow.size)), axis=0, return_index=True)
    points, speed, flat = points[keep], speed[keep], flat[keep]
    rows = Delaunay(flat).simplices
    sides = np.stack([np.linalg.norm(flat[rows[:, k]] - flat[rows[:, (k + 1) % 3]], axis=1) for k in range(3)], 1)
    near = cKDTree(flat).query(flat, k=min(7, len(flat)))[0][:, -1]
    return points, rows[sides.max(1) <= 2.2 * near[rows].max(1)], speed
