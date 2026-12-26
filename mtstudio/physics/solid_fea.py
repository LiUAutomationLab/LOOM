"""Linear static and modal analysis of solid parts on a voxel mesh (audit SIM-042, SIM-012).

The part's closed triangle meshes are filled with equal cubes (voxels). Each cube is an eight-node brick with incompatible modes (Wilson-Taylor):
a plain brick is far too stiff in bending ("shear locking"), the incompatible modes take that away, and because every cube has the same size
its stiffness is worked out once. The stiffness matrix is assembled sparse and solved directly (SuperLU).

    model = VoxelModel.from_meshes(meshes, size)              # meshes: [{'vertices': [[x, y, z]...], 'triangles': [[i, j, k]...], 'material': Material}]
    model.support(at, normal=None, radius=None, dofs=(1, 1, 1))  # surface nodes on the plane at `at` (when a normal is given) within `radius`
    model.load(at, force, normal=None, radius=None)           # a force spread equally over the chosen surface nodes
    result = model.solve(gravity=1.0, modes=3)

Units are SI (m, N, Pa, kg). What this is not: no contact, no large deflection, no plasticity; steps of the voxel surface raise the stress at
sharp corners and at the edge of a support, where the true stress is also high or singular. A finer voxel size shows how much an answer moves.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import LinearOperator, eigsh, splu

GRAVITY = 9.80665
MAX_CELLS = 25000          # cubes: about 85 000 unknowns, some seconds and under 1 GB (a direct solve fills in fast in 3D)
GAUSS = (-1 / math.sqrt(3), 1 / math.sqrt(3))
CORNERS = np.array([[-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1], [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]], dtype=float)


class Unsupported(ValueError):
    """The part can move freely: a support is missing or holds too little."""


@dataclass
class SolidMaterial:
    name: str
    youngs: float           # Pa
    poisson: float
    density: float          # kg/m3
    yield_strength: float | None = None   # Pa
    ultimate_strength: float | None = None   # Pa, for the fatigue check
    category: str = ''
    curve: tuple = ()   # ((strain, stress Pa), ...) of a tensile test, from where yielding starts (Bending and yielding)


def elasticity(youngs: float, poisson: float) -> np.ndarray:
    lam = youngs * poisson / ((1 + poisson) * (1 - 2 * poisson))
    mu = youngs / (2 * (1 + poisson))
    d = np.zeros((6, 6))
    d[:3, :3] = lam
    d[np.arange(3), np.arange(3)] += 2 * mu
    d[np.arange(3, 6), np.arange(3, 6)] = mu
    return d


def _b_matrix(grads: np.ndarray) -> np.ndarray:
    """Strain-displacement rows [exx, eyy, ezz, gxy, gyz, gzx] for shape-function gradients (n x 3), interleaved (u, v, w) per function."""
    n = len(grads)
    b = np.zeros((6, 3 * n))
    for i, (gx, gy, gz) in enumerate(grads):
        b[0, 3 * i], b[1, 3 * i + 1], b[2, 3 * i + 2] = gx, gy, gz
        b[3, 3 * i], b[3, 3 * i + 1] = gy, gx
        b[4, 3 * i + 1], b[4, 3 * i + 2] = gz, gy
        b[5, 3 * i], b[5, 3 * i + 2] = gz, gx
    return b


def _gauss_points():
    return [(xi, eta, zeta) for zeta in GAUSS for eta in GAUSS for xi in GAUSS]


def _gradients(size, xi, eta, zeta):
    c, scale = CORNERS, 2.0 / size
    dn = np.stack([c[:, 0] * (1 + c[:, 1] * eta) * (1 + c[:, 2] * zeta), c[:, 1] * (1 + c[:, 0] * xi) * (1 + c[:, 2] * zeta),
                   c[:, 2] * (1 + c[:, 0] * xi) * (1 + c[:, 1] * eta)], axis=1) / 8.0 * scale
    di = np.array([[-2 * xi, 0, 0], [0, -2 * eta, 0], [0, 0, -2 * zeta]]) * scale   # incompatible 1 - xi^2, 1 - eta^2, 1 - zeta^2
    return dn, di


def brick(size: float, youngs: float, poisson: float):
    """(24 x 24 stiffness with the incompatible modes condensed out, [B at each of the 8 Gauss points with those modes recovered])."""
    d = elasticity(youngs, poisson)
    weight = (size / 2.0) ** 3
    kcc, kci, kii, parts = np.zeros((24, 24)), np.zeros((24, 9)), np.zeros((9, 9)), []
    for xi, eta, zeta in _gauss_points():
        dn, di = _gradients(size, xi, eta, zeta)
        bc, bi = _b_matrix(dn), _b_matrix(di)
        kcc += bc.T @ d @ bc * weight
        kci += bc.T @ d @ bi * weight
        kii += bi.T @ d @ bi * weight
        parts.append((bc, bi))
    recover = -np.linalg.solve(kii, kci.T)        # incompatible amplitudes from the corner displacements
    return kcc + kci @ recover, [bc + bi @ recover for bc, bi in parts]


# From the 8 Gauss points to the 8 corners: the inverse of the shape functions at the Gauss points (standard stress recovery).
_AT_GAUSS = np.array([[(1 + c[0] * xi) * (1 + c[1] * eta) * (1 + c[2] * zeta) / 8 for c in CORNERS] for xi, eta, zeta in _gauss_points()])
EXTRAPOLATE = np.linalg.inv(_AT_GAUSS)


def brick_stiffness(size: float, youngs: float, poisson: float) -> np.ndarray:
    """24 x 24 stiffness of a cube of side `size` with incompatible modes condensed out."""
    return brick(size, youngs, poisson)[0]


def centre_b(size: float) -> np.ndarray:
    """B at the centre of the cube: there the incompatible modes give no strain."""
    return _b_matrix(CORNERS / 8.0 * (2.0 / size))


def _inside(vertices: np.ndarray, triangles: np.ndarray, xs: np.ndarray, ys: np.ndarray, zs: np.ndarray) -> np.ndarray:
    """Cells (len xs, len ys, len zs) whose centres are inside the closed mesh: a ray along +z from each column, counting crossings."""
    filled = np.zeros((len(xs), len(ys), len(zs)), dtype=bool)
    hits = [[[] for _ in ys] for _ in xs]
    a, b, c = vertices[triangles[:, 0]], vertices[triangles[:, 1]], vertices[triangles[:, 2]]
    x0, dx, y0, dy = xs[0], xs[1] - xs[0] if len(xs) > 1 else 1.0, ys[0], ys[1] - ys[0] if len(ys) > 1 else 1.0
    for k in range(len(triangles)):
        lo, hi = np.minimum(np.minimum(a[k], b[k]), c[k]), np.maximum(np.maximum(a[k], b[k]), c[k])
        i0, i1 = max(0, int(math.ceil((lo[0] - x0) / dx))), min(len(xs) - 1, int(math.floor((hi[0] - x0) / dx)))
        j0, j1 = max(0, int(math.ceil((lo[1] - y0) / dy))), min(len(ys) - 1, int(math.floor((hi[1] - y0) / dy)))
        if i1 < i0 or j1 < j0:
            continue
        px, py = np.meshgrid(xs[i0:i1 + 1], ys[j0:j1 + 1], indexing='ij')
        v0, v1 = b[k][:2] - a[k][:2], c[k][:2] - a[k][:2]
        den = v0[0] * v1[1] - v1[0] * v0[1]
        if abs(den) < 1e-30:
            continue   # seen edge-on from below: no crossing
        wx, wy = px - a[k][0], py - a[k][1]
        s = (wx * v1[1] - v1[0] * wy) / den
        t = (v0[0] * wy - wx * v0[1]) / den
        inside = (s >= 0) & (t >= 0) & (s + t <= 1)
        z = a[k][2] + s * (b[k][2] - a[k][2]) + t * (c[k][2] - a[k][2])
        for i, j in zip(*np.nonzero(inside)):
            hits[i0 + i][j0 + j].append(float(z[i, j]))
    for i in range(len(xs)):
        for j in range(len(ys)):
            crossings = sorted(hits[i][j])
            for start, end in zip(crossings[0::2], crossings[1::2]):
                filled[i, j, (zs > start) & (zs < end)] = True
    return filled


@dataclass
class SolidResult:
    size: float
    cells: int
    unknowns: int
    max_displacement: float
    max_displacement_at: list
    max_von_mises: float
    max_von_mises_at: list
    safety_factor: float | None
    reaction: list
    applied: list
    frequencies: list = field(default_factory=list)
    node_von_mises: np.ndarray | None = None
    displacements: np.ndarray | None = None
    notes: list = field(default_factory=list)
    max_by_material: list = field(default_factory=list)   # [(SolidMaterial, largest von Mises in it, Pa)]


class VoxelModel:
    def __init__(self, origin: np.ndarray, size: float, cells: np.ndarray, materials: list[SolidMaterial]):
        self.origin, self.size, self.cells = np.asarray(origin, dtype=float), float(size), cells   # cells: (nx, ny, nz) int, -1 empty, else material index
        self.materials = materials
        self.fixed: dict[int, np.ndarray] = {}     # node -> flags (x, y, z)
        self.forces: dict[int, np.ndarray] = {}
        self.notes: list[str] = []
        filled = np.argwhere(cells >= 0)
        if not len(filled):
            raise ValueError('The voxel size is too large for this part: no cube falls inside it. Choose a smaller size.')
        shape = np.array(cells.shape) + 1
        self.node_shape = shape
        offsets = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0], [0, 0, 1], [1, 0, 1], [1, 1, 1], [0, 1, 1]])
        corner_ids = ((filled[:, None, :] + offsets[None]) * np.array([shape[1] * shape[2], shape[2], 1])).sum(axis=2)
        used, inverse = np.unique(corner_ids, return_inverse=True)
        self.elements = inverse.reshape(corner_ids.shape)             # (cells, 8) compact node numbers
        self.element_material = cells[tuple(filled.T)]
        grid = np.stack(np.unravel_index(used, tuple(shape)), axis=1)
        self.nodes = self.origin + grid * self.size                   # (nodes, 3)
        self.grid_index = {int(g): n for n, g in enumerate(used)}
        self.element_cells = filled
        # surface: a node of a cube face whose neighbour cube is empty
        surface = np.zeros(len(self.nodes), dtype=bool)
        faces = {(-1, 0, 0): (0, 3, 7, 4), (1, 0, 0): (1, 2, 6, 5), (0, -1, 0): (0, 1, 5, 4), (0, 1, 0): (3, 2, 6, 7), (0, 0, -1): (0, 1, 2, 3), (0, 0, 1): (4, 5, 6, 7)}
        padded = np.pad(cells >= 0, 1)
        for step, corners in faces.items():
            neighbour = padded[tuple((filled + 1 + np.array(step)).T)]
            open_ = ~neighbour
            surface[self.elements[open_][:, list(corners)].ravel()] = True
        self.surface = surface

    @classmethod
    def from_meshes(cls, meshes: list[dict], size: float) -> 'VoxelModel':
        bodies = []
        for mesh in meshes:
            vertices, triangles = np.asarray(mesh.get('vertices') or [], dtype=float), np.asarray(mesh.get('triangles') or [], dtype=int)
            if vertices.ndim == 2 and triangles.ndim == 2 and len(triangles) >= 4:
                bodies.append((vertices, triangles, mesh['material']))
        if not bodies:
            raise ValueError('The model has no closed solid to analyse.')
        lo = np.min([v.min(axis=0) for v, _, _ in bodies], axis=0)
        hi = np.max([v.max(axis=0) for v, _, _ in bodies], axis=0)
        counts = np.maximum(1, np.ceil((hi - lo) / size).astype(int))
        if int(np.prod(counts)) > 40 * MAX_CELLS:
            raise ValueError(f'A voxel size of {size * 1000:g} mm makes too many cubes for this part: choose a larger size.')
        origin = lo - (counts * size - (hi - lo)) / 2
        jitter = size * np.array([1.37e-4, 2.71e-4, 0.0])   # rays off the exact grid, so they do not run along a mesh edge
        xs, ys, zs = (origin[axis] + (np.arange(counts[axis]) + 0.5) * size + jitter[axis] for axis in range(3))
        cells = -np.ones(tuple(counts), dtype=int)
        materials = []
        for vertices, triangles, material in bodies:
            index = next((i for i, m in enumerate(materials) if m is material), None)
            if index is None:
                materials.append(material)
                index = len(materials) - 1
            cells[_inside(vertices, triangles, xs, ys, zs) & (cells < 0)] = index
        if int((cells >= 0).sum()) > MAX_CELLS:
            raise ValueError(f'{int((cells >= 0).sum())} cubes is more than {MAX_CELLS}: choose a larger voxel size.')
        return cls(origin, size, cells, materials)

    def pick(self, at, normal=None, radius=None) -> np.ndarray:
        """Surface nodes near a point: on the plane through it (when a normal is given) and within the radius (default: 1.5 cubes, or the whole
        plane with a normal)."""
        at = np.asarray(at, dtype=float)
        chosen = self.surface.copy()
        if normal is not None:
            n = np.asarray(normal, dtype=float)
            n = n / max(np.linalg.norm(n), 1e-30)
            chosen &= np.abs((self.nodes - at) @ n) <= 0.75 * self.size
        reach = radius if radius is not None else (math.inf if normal is not None else 1.5 * self.size)
        chosen &= np.linalg.norm(self.nodes - at, axis=1) <= max(reach, 0.75 * self.size)
        found = np.nonzero(chosen)[0]
        if not len(found):
            raise ValueError(f'No surface of the part at ({", ".join(f"{v:g}" for v in at)}): pick a point on the part.')
        return found

    def support(self, at, normal=None, radius=None, dofs=(1, 1, 1)) -> int:
        found = self.pick(at, normal, radius)
        for node in found:
            self.fixed[int(node)] = np.maximum(self.fixed.get(int(node), np.zeros(3)), np.asarray(dofs, dtype=float))
        return len(found)

    def load(self, at, force, normal=None, radius=None) -> int:
        found = self.pick(at, normal, radius)
        share = np.asarray(force, dtype=float) / len(found)
        for node in found:
            self.forces[int(node)] = self.forces.get(int(node), np.zeros(3)) + share
        return len(found)

    def _stiffness(self):
        size, count = self.size, len(self.nodes)
        rows, cols, vals = [], [], []
        dofs = (3 * self.elements[:, :, None] + np.arange(3)).reshape(len(self.elements), 24)
        for index, material in enumerate(self.materials):
            mine = self.element_material == index
            if not mine.any():
                continue
            ke = brick_stiffness(size, material.youngs, material.poisson)
            d = dofs[mine]
            rows.append(np.repeat(d, 24, axis=1).ravel())
            cols.append(np.tile(d, (1, 24)).ravel())
            vals.append(np.broadcast_to(ke.ravel(), (len(d), 576)).ravel())
        return coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(3 * count, 3 * count)).tocsc(), dofs

    def _mass(self):
        """Lumped: each cube's mass shared equally among its eight corners, in each direction."""
        mass = np.zeros(len(self.nodes))
        for index, material in enumerate(self.materials):
            mine = self.element_material == index
            np.add.at(mass, self.elements[mine].ravel(), material.density * self.size ** 3 / 8.0)
        return np.repeat(mass, 3)

    def solve(self, gravity: float = 1.0, modes: int = 0) -> SolidResult:
        if not self.fixed:
            raise Unsupported('Add a support: without one the part just moves.')
        k, dofs = self._stiffness()
        mass = self._mass()
        force = np.zeros(3 * len(self.nodes))
        for node, value in self.forces.items():
            force[3 * node:3 * node + 3] += value
        if gravity:
            force[2::3] -= mass[2::3] * GRAVITY * gravity
        held = np.zeros(3 * len(self.nodes), dtype=bool)
        for node, flags in self.fixed.items():
            held[3 * node:3 * node + 3] = flags > 0
        free = np.nonzero(~held)[0]
        kff = k[free][:, free].tocsc()
        try:
            lu = splu(kff, permc_spec='MMD_AT_PLUS_A')
        except RuntimeError:
            raise Unsupported('The supports leave the part free to move or turn: hold more of it.') from None
        if np.min(np.abs(lu.U.diagonal())) <= 1e-9 * float(np.max(np.abs(kff.diagonal()))):
            raise Unsupported('The supports leave the part free to move or turn: hold more of it.')   # a pivot that all but vanished is a free motion
        u = np.zeros_like(force)
        u[free] = lu.solve(force[free])
        if not np.all(np.isfinite(u)) or np.linalg.norm(kff @ u[free] - force[free]) > 1e-6 * max(np.linalg.norm(force[free]), 1e-30) + 1e-9 * float(abs(kff).max()) * float(np.linalg.norm(u[free])):
            raise Unsupported('The supports leave the part free to move or turn: hold more of it.')
        reaction_all = k @ u - force
        reaction = [float(reaction_all[held][(np.nonzero(held)[0] % 3) == axis].sum()) for axis in range(3)]
        applied = [float(force[axis::3].sum()) for axis in range(3)]
        # stress at the Gauss points, carried out to each cube's corners and averaged at the nodes: the surface value, not the cube centre's
        total, count = np.zeros((len(self.nodes), 6)), np.zeros(len(self.nodes))
        for index, material in enumerate(self.materials):
            mine = self.element_material == index
            if not mine.any():
                continue
            d = elasticity(material.youngs, material.poisson)
            _, bs = brick(self.size, material.youngs, material.poisson)
            ue = u[dofs[mine]]                                            # (cells, 24)
            at_gauss = np.stack([ue @ (d @ bg).T for bg in bs], axis=1)   # (cells, 8 Gauss points, 6)
            at_corner = np.einsum('cg,egs->ecs', EXTRAPOLATE, at_gauss)    # (cells, 8 corners, 6)
            np.add.at(total, self.elements[mine].ravel(), at_corner.reshape(-1, 6))
            np.add.at(count, self.elements[mine].ravel(), 1)
        nodal_tensor = total / np.maximum(count, 1)[:, None]
        nodal = _von_mises(nodal_tensor)
        moves = u.reshape(-1, 3)
        far = int(np.argmax(np.linalg.norm(moves, axis=1)))
        worst = int(np.argmax(nodal))
        node_material = np.full(len(self.nodes), -1)
        node_material[self.elements.ravel()] = np.repeat(self.element_material, 8)
        ratios = [m.yield_strength / nodal[node_material == i].max() for i, m in enumerate(self.materials)
                  if m.yield_strength and (node_material == i).any() and nodal[node_material == i].max() > 0]
        notes = list(self.notes)
        unrated = [m.name for m in self.materials if not m.yield_strength]
        if unrated:
            notes.append(f'No yield strength for {", ".join(unrated)}: left out of the safety factor.')
        frequencies = []
        if modes:
            frequencies = self._modes(kff, lu, mass[free], modes, notes)
        by_material = [(m, float(nodal[node_material == i].max())) for i, m in enumerate(self.materials) if (node_material == i).any()]
        return SolidResult(self.size, len(self.elements), len(free), float(np.linalg.norm(moves[far])), self.nodes[far].tolist(), float(nodal[worst]), self.nodes[worst].tolist(),
                           min(ratios) if ratios else None, reaction, applied, frequencies, nodal, moves, notes, by_material)

    def _modes(self, kff, lu, mass_free, count, notes) -> list:
        """The lowest natural frequencies, Hz: shift-invert about zero with the factor already made for the static solve."""
        try:
            inverse = LinearOperator(kff.shape, matvec=lu.solve, dtype=float)
            values = eigsh(kff, k=min(count, max(1, kff.shape[0] - 2)), M=_diagonal(mass_free), sigma=0.0, which='LM', OPinv=inverse, return_eigenvectors=False)
        except Exception as error:   # an eigen solve that does not converge must not lose the static answer
            notes.append(f'Natural frequencies not found ({type(error).__name__}).')
            return []
        return sorted(float(math.sqrt(max(value, 0.0)) / (2 * math.pi)) for value in values)


def _von_mises(t: np.ndarray) -> np.ndarray:
    sx, sy, sz, txy, tyz, tzx = np.moveaxis(t, -1, 0)
    return np.sqrt(0.5 * ((sx - sy) ** 2 + (sy - sz) ** 2 + (sz - sx) ** 2) + 3 * (txy ** 2 + tyz ** 2 + tzx ** 2))


def _diagonal(values):
    from scipy.sparse import diags
    return diags(values).tocsc()
