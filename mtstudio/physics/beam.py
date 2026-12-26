"""A linear-elastic 3D frame solver: Euler-Bernoulli beams joined rigidly at nodes, loaded by forces, moments and self-weight.

What it is: the direct stiffness method, the same calculation done by hand in a statics course and by the first generation of
structural software. Six degrees of freedom per node (three displacements, three rotations), a 12 by 12 stiffness matrix per
member (axial, torsion, bending about both axes), supports by elimination, a dense solve with numpy.

What it is not: no shear deformation, no warping, no buckling, no plasticity, no joint flexibility, no stress concentrations, no
contact, no dynamics. Small displacements only. Section properties come from the outline, with the centroid at the member's line
(a channel or angle is therefore treated as if the line passed through its centroid) and the product of inertia ignored, which is not
negligible for an unequal or equal angle. Stress is reported two ways: `max_stress` is the normal stress (axial plus bending) and
`max_von_mises` adds transverse shear and torsion, conservatively; the safety factor uses the second, so a frame loaded in torsion alone
is not reported as stress-free. A member's section orientation follows the weldment rule (height along world Z, along X for a member
within about 2.5 degrees of vertical); a section whose orientation matters (a rectangular tube) therefore changes sense at that threshold,
exactly as the model's own geometry does. It is the right tool for "is this frame
about strong enough, and about how stiff", and a fast first filter before anything heavier; it is not a certification.

Units are SI: metres, newtons, pascals, radians. Local axes: x along the member, z the section's height direction (up for a
horizontal member), y the width direction; bending about y uses the height, bending about z the width. Everything is checked
against closed-form results in tests/test_physics_beam.py.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

GRAVITY = 9.80665
MAX_FREE_DOF = 60000  # a sparse solve above DENSE_LIMIT (audit SIM-011)
DENSE_LIMIT = 3000    # free degrees of freedom up to which the dense Cholesky solve (and its mechanism test) is used
BUCKLING_PIECES = 4   # pieces per member for the buckling analysis


class Unstable(ValueError):
    """The structure can move without straining anything: too few supports, or a mechanism."""


@dataclass(frozen=True)
class Section:
    name: str
    area: float          # m2
    iy: float            # m4, second moment about the local y axis (bending in the x-z plane, uses the height)
    iz: float            # m4, about local z
    torsion: float       # m4, St Venant torsion constant J
    cy: float            # m, extreme fibre distance in local y
    cz: float            # m, extreme fibre distance in local z
    round: bool = False  # a circular section bends about the resultant moment, not about y and z apart (audit SIM-005)
    torsion_modulus: float | None = None   # m3, Wt with the largest torsion shear = T / Wt (audit SIM-006); None: J over the largest fibre distance

    @property
    def twist_modulus(self) -> float:
        return self.torsion_modulus or self.torsion / max(self.cy, self.cz)


@dataclass(frozen=True)
class Material:
    name: str
    youngs: float        # Pa
    poisson: float
    density: float       # kg/m3
    yield_strength: float | None = None   # Pa

    @property
    def shear(self) -> float:
        return self.youngs / (2.0 * (1.0 + self.poisson))


def polygon_properties(points: list[tuple[float, float]]) -> tuple[float, float, float, float, float]:
    """(area, centroid y, centroid z, Iyy about the centroid, Izz about the centroid) of a simple polygon in (y, z); area is signed by winding."""
    area = cy = cz = ixx = iyy = 0.0
    count = len(points)
    for index in range(count):
        y0, z0 = points[index]
        y1, z1 = points[(index + 1) % count]
        cross = y0 * z1 - y1 * z0
        area += cross
        cy += (y0 + y1) * cross
        cz += (z0 + z1) * cross
        ixx += (z0 * z0 + z0 * z1 + z1 * z1) * cross   # integral of z^2 dA (bending about y)
        iyy += (y0 * y0 + y0 * y1 + y1 * y1) * cross   # integral of y^2 dA (bending about z)
    area *= 0.5
    if abs(area) < 1e-18:
        raise ValueError('A section outline has no area.')
    cy, cz = cy / (6.0 * area), cz / (6.0 * area)
    ixx, iyy = ixx / 12.0, iyy / 12.0
    return area, cy, cz, ixx - area * cz * cz, iyy - area * cy * cy


def section_from_outline(name: str, outline, torsion: float | None = None, torsion_modulus: float | None = None) -> Section:
    """A section from `(outer polygon, holes)` or `('circle', outer radius, inner radius)`, as the weldment profiles describe them.

    The torsion modulus Wt (largest shear = T / Wt) is J / r for a round section, 2 A_m t for a closed tube (Bredt), J / t for an open
    thin-walled section and J / (shorter side) for a solid rectangle, which is a little conservative for a square (audit SIM-006)."""
    if outline[0] == 'circle':
        outer, inner = outline[1], outline[2]
        area = math.pi * (outer ** 2 - inner ** 2)
        inertia = math.pi / 4.0 * (outer ** 4 - inner ** 4)
        polar = math.pi / 2.0 * (outer ** 4 - inner ** 4)
        return Section(name, area, inertia, inertia, polar, outer, outer, round=True, torsion_modulus=polar / outer)
    polygons = [(outline[0], 1.0)] + [(hole, -1.0) for hole in outline[1]]
    total = cy_sum = cz_sum = 0.0
    parts = []
    for points, sign in polygons:
        a, cy, cz, ixx, iyy = polygon_properties(points)
        a, ixx, iyy = abs(a), abs(ixx), abs(iyy)
        parts.append((sign * a, cy, cz, sign * ixx, sign * iyy))
        total += sign * a
        cy_sum += sign * a * cy
        cz_sum += sign * a * cz
    centre_y, centre_z = cy_sum / total, cz_sum / total
    iy = sum(ixx + a * (cz - centre_z) ** 2 for a, cy, cz, ixx, iyy in parts)
    iz = sum(iyy + a * (cy - centre_y) ** 2 for a, cy, cz, ixx, iyy in parts)
    ys = [p[0] for p in outline[0]]
    zs = [p[1] for p in outline[0]]
    if torsion is None:   # thin-walled estimate: closed tube by Bredt, otherwise the open-section sum of b t^3 / 3 over the polygon's outline
        torsion = _torsion(outline, total)
    if torsion_modulus is None:
        torsion_modulus = _torsion_modulus(outline, total, torsion)
    return Section(name, total, iy, iz, torsion, max(abs(y - centre_y) for y in ys), max(abs(z - centre_z) for z in zs), torsion_modulus=torsion_modulus)


def _torsion_modulus(outline, area: float, torsion: float) -> float:
    """Wt such that the largest torsion shear is T / Wt (see section_from_outline)."""
    outer, holes = outline[0], outline[1]
    width, height = max(p[0] for p in outer) - min(p[0] for p in outer), max(p[1] for p in outer) - min(p[1] for p in outer)
    if holes:   # a closed tube: Bredt, tau = T / (2 A_m t)
        wall = area / (2.0 * (width + height))
        return 2.0 * (width - wall) * (height - wall) * wall
    if len(outer) == 4:   # a solid rectangle: T t / J with t the shorter side (Roark's exact factor is at most 1.5 lower, for a square)
        return torsion / min(width, height)
    thickness = area / (sum(math.dist(outer[i], outer[(i + 1) % len(outer)]) for i in range(len(outer))) / 2.0)   # open thin-walled: T t / J
    return torsion / thickness


def _torsion(outline, area: float) -> float:
    outer, holes = outline[0], outline[1]
    width, height = max(p[0] for p in outer) - min(p[0] for p in outer), max(p[1] for p in outer) - min(p[1] for p in outer)
    if holes:   # a hollow rectangle: Bredt-Batho with the wall estimated from the area and the perimeter
        perimeter = 2.0 * (width + height)
        wall = area / perimeter
        enclosed = (width - wall) * (height - wall)
        return 4.0 * enclosed ** 2 * wall / (2.0 * ((width - wall) + (height - wall)))
    longer, shorter = max(width, height), min(width, height)
    if len(outer) == 4:   # a solid rectangle (Roark's series, first terms)
        return longer * shorter ** 3 * (1.0 / 3.0 - 0.21 * shorter / longer * (1.0 - shorter ** 4 / (12.0 * longer ** 4)))
    thickness = area / (sum(math.dist(outer[i], outer[(i + 1) % len(outer)]) for i in range(len(outer))) / 2.0)   # open thin-walled
    return area * thickness ** 2 / 3.0


@dataclass
class Member:
    a: int
    b: int
    section: Section
    material: Material
    name: str = ''
    roll: float = 0.0    # rotation about the member axis, radians
    group: int | None = None   # the member this piece was cut from (Frame.subdivided)


@dataclass
class Result:
    displacements: np.ndarray            # n x 6
    reactions: dict                      # node -> 6 forces
    members: list[dict]                  # per member: end forces, stations, stress
    max_deflection: float
    max_deflection_node: int
    max_stress: float
    max_stress_member: int
    min_safety_factor: float | None
    equilibrium_error: float             # N: reactions plus loads, should be near zero
    notes: list[str] = field(default_factory=list)
    max_von_mises: float = 0.0           # Pa: normal and shear stress together, at the worst fibre (see Frame.solve)
    max_von_mises_member: int = 0
    yield_safety_factor: float | None = None   # yield strength over the largest von Mises stress
    buckling_factor: float | None = None       # how many times the loads may grow before the frame buckles (None: nothing in compression)
    buckling_member: str = ''
    buckling_mode: list = field(default_factory=list)   # [x, y, z, dx, dy, dz] per node of the buckling shape
    buckling_edges: list = field(default_factory=list)  # (row, row) of buckling_mode per member piece
    governs: str = ''                          # 'yield' or 'buckling': which gave min_safety_factor
    equilibrium_moment_error: float = 0.0      # N m: moments of reactions plus loads about the origin


def local_axes(start: np.ndarray, end: np.ndarray, roll: float = 0.0) -> np.ndarray:
    """Rows are the member's x, y, z in global axes. z is up for a horizontal member; a vertical member uses global X to orient its section."""
    x = end - start
    length = np.linalg.norm(x)
    if length < 1e-12:
        raise ValueError('A member has no length.')
    x = x / length
    up = np.array([0.0, 0.0, 1.0]) if abs(x[2]) < 0.999 else np.array([1.0, 0.0, 0.0])
    y = np.cross(up, x)
    y /= np.linalg.norm(y)
    z = np.cross(x, y)
    if roll:
        c, s = math.cos(roll), math.sin(roll)
        y, z = c * y + s * z, -s * y + c * z
    return np.array([x, y, z])


def element_stiffness(length: float, section: Section, material: Material) -> np.ndarray:
    e, g, a, iy, iz, j, l = material.youngs, material.shear, section.area, section.iy, section.iz, section.torsion, length
    k = np.zeros((12, 12))
    k[0, 0] = k[6, 6] = e * a / l
    k[0, 6] = k[6, 0] = -e * a / l
    k[3, 3] = k[9, 9] = g * j / l
    k[3, 9] = k[9, 3] = -g * j / l
    for (v, t1, v2, t2), inertia, sign in (((1, 5, 7, 11), iz, 1.0), ((2, 4, 8, 10), iy, -1.0)):   # bending about z (v, theta z) and about y (w, theta y)
        c = e * inertia
        k[v, v] = k[v2, v2] = 12 * c / l ** 3
        k[v, v2] = k[v2, v] = -12 * c / l ** 3
        k[t1, t1] = k[t2, t2] = 4 * c / l
        k[t1, t2] = k[t2, t1] = 2 * c / l
        k[v, t1] = k[t1, v] = k[v, t2] = k[t2, v] = sign * 6 * c / l ** 2
        k[v2, t1] = k[t1, v2] = k[v2, t2] = k[t2, v2] = -sign * 6 * c / l ** 2
    return k


def equivalent_loads(length: float, q: np.ndarray) -> np.ndarray:
    """Nodal forces and moments (local axes) that stand for a uniform distributed load q = (qx, qy, qz) per unit length."""
    qx, qy, qz = q
    l = length
    return np.array([qx * l / 2, qy * l / 2, qz * l / 2, 0.0, -qz * l * l / 12, qy * l * l / 12,
                     qx * l / 2, qy * l / 2, qz * l / 2, 0.0, qz * l * l / 12, -qy * l * l / 12])


def transform(axes: np.ndarray) -> np.ndarray:
    t = np.zeros((12, 12))
    for block in range(4):
        t[3 * block:3 * block + 3, 3 * block:3 * block + 3] = axes
    return t


class Frame:
    def __init__(self):
        self.nodes: list[np.ndarray] = []
        self.members: list[Member] = []
        self.supports: dict[int, tuple[bool, ...]] = {}
        self.loads: dict[int, np.ndarray] = {}
        self.ties: list[tuple[int, int, np.ndarray | None]] = []   # two nodes held together, free to turn about an axis (a pin) or not (None: rigid)
        self.gravity = True   # True, False, or a load factor on self-weight
        self.line_loads: dict[int, np.ndarray] = {}   # member -> uniform load along it, global axes, N/m
        self.pieces = 1       # how many pieces each original member was cut into

    def node(self, point) -> int:
        self.nodes.append(np.asarray(point, dtype=float))
        return len(self.nodes) - 1

    def member(self, a: int, b: int, section: Section, material: Material, name: str = '', roll: float = 0.0) -> int:
        self.members.append(Member(a, b, section, material, name, roll))
        return len(self.members) - 1

    def tie(self, a: int, b: int, axis=None) -> None:
        """Hold node b to node a: the three displacements equal, and the rotations too except about `axis`, which is left free (a pin or a hinge)."""
        self.ties.append((a, b, None if axis is None else np.asarray(axis, dtype=float) / np.linalg.norm(axis)))

    def support(self, node: int, fixed=(True,) * 6) -> None:
        self.supports[node] = tuple(bool(item) for item in fixed)

    def load(self, node: int, force=(0, 0, 0), moment=(0, 0, 0)) -> None:
        self.loads[node] = self.loads.get(node, np.zeros(6)) + np.array([*force, *moment], dtype=float)

    def line_load(self, member: int, per_metre=(0, 0, 0)) -> None:
        """A uniform load along a member, in global axes, N/m (audit SIM-010)."""
        self.line_loads[member] = self.line_loads.get(member, np.zeros(3)) + np.asarray(per_metre, dtype=float)

    def subdivided(self, pieces: int) -> 'Frame':
        """The same frame with every member cut into equal pieces, so deflection and stress are found between the joints as well.
        Each piece keeps the number of the member it came from (`group`), so buckling and results can be read per member."""
        if pieces <= 1:
            return self
        out = Frame()
        out.gravity = self.gravity
        out.pieces = self.pieces * pieces
        out.nodes = [node.copy() for node in self.nodes]
        out.supports, out.loads = dict(self.supports), {key: value.copy() for key, value in self.loads.items()}
        out.ties = list(self.ties)
        for number, member in enumerate(self.members):
            group = member.group if member.group is not None else number
            previous = member.a
            for step in range(1, pieces + 1):
                end = member.b if step == pieces else out.node(self.nodes[member.a] + (self.nodes[member.b] - self.nodes[member.a]) * step / pieces)
                index = out.member(previous, end, member.section, member.material, member.name, member.roll)
                out.members[index].group = group
                if number in self.line_loads:
                    out.line_loads[index] = self.line_loads[number].copy()
                previous = end
        return out

    def _assemble(self):
        """(stiffness as a sparse matrix, load vector, per member (index, t, k_local, f_local, q_local, length))."""
        from scipy import sparse
        count = len(self.nodes)
        dof = 6 * count
        rows, cols, values, force, prepared = [], [], [], np.zeros(dof), []
        weight = float(self.gravity) if not isinstance(self.gravity, bool) else (1.0 if self.gravity else 0.0)   # a number is a load factor on self-weight
        diagonal = 0.0
        for number, member in enumerate(self.members):
            start, end = self.nodes[member.a], self.nodes[member.b]
            axes = local_axes(start, end, member.roll)
            length = float(np.linalg.norm(end - start))
            t = transform(axes)
            k_local = element_stiffness(length, member.section, member.material)
            q_global = np.array([0.0, 0.0, -GRAVITY]) * member.material.density * member.section.area * weight
            if number in self.line_loads:
                q_global = q_global + self.line_loads[number]
            q_local = axes @ q_global
            f_local = equivalent_loads(length, q_local)
            index = np.r_[6 * member.a:6 * member.a + 6, 6 * member.b:6 * member.b + 6]
            k_global = t.T @ k_local @ t
            rows.append(np.repeat(index, 12)); cols.append(np.tile(index, 12)); values.append(k_global.ravel())
            diagonal = max(diagonal, float(np.max(np.diag(k_global))))
            force[index] += t.T @ f_local
            prepared.append((index, t, k_local, f_local, q_local, length))
        if self.ties:   # a tie is a very stiff spring on the displacements it holds equal: stiff enough to act rigid, soft enough to keep the matrix solvable
            spring = 1e4 * (diagonal or 1.0)
            for a, b, axis in self.ties:
                block = np.zeros((6, 6))
                block[:3, :3] = np.eye(3)
                block[3:, 3:] = np.eye(3) if axis is None else np.eye(3) - np.outer(axis, axis)
                index = np.r_[6 * a:6 * a + 6, 6 * b:6 * b + 6]
                rows.append(np.repeat(index, 12)); cols.append(np.tile(index, 12)); values.append((spring * np.block([[block, -block], [-block, block]])).ravel())
        stiffness = sparse.coo_matrix((np.concatenate(values), (np.concatenate(rows), np.concatenate(cols))), shape=(dof, dof)).tocsc()
        for node, load in self.loads.items():
            force[6 * node:6 * node + 6] += load
        return stiffness, force, prepared

    def _free(self):
        fixed = np.zeros(6 * len(self.nodes), dtype=bool)
        for node, flags in self.supports.items():
            fixed[6 * node:6 * node + 6] = flags
        return np.where(~fixed)[0]

    def solve(self, stations: int = 9, buckling: bool = True) -> Result:
        count = len(self.nodes)
        if count < 2 or not self.members:
            raise ValueError('The frame needs at least one member.')
        if not self.supports:
            raise Unstable('The frame has no supports, so it would simply move.')
        stiffness, force, prepared = self._assemble()
        dof = 6 * count
        free = self._free()
        if len(free) > MAX_FREE_DOF:
            raise ValueError(f'The frame has {len(free)} free degrees of freedom; the built-in solver handles up to {MAX_FREE_DOF}.')
        displacement = np.zeros(dof)
        mechanism = 'The frame can move without straining any member: it has too few supports, or a mechanism.'
        if len(free):
            reduced = stiffness[free][:, free]
            if len(free) <= DENSE_LIMIT:
                dense = reduced.toarray()
                try:   # a stable frame's stiffness is positive definite: a Cholesky factorisation tells, in a fraction of the time an SVD rank would take
                    chol = np.linalg.cholesky(dense)
                except np.linalg.LinAlgError:
                    raise Unstable(mechanism) from None
                if np.any(np.diag(chol) ** 2 <= 1e-12 * np.diag(dense)):   # a pivot that has all but vanished is a free motion in floating point
                    raise Unstable(mechanism)
                displacement[free] = np.linalg.solve(dense, force[free])
            else:   # a large frame: a sparse LU (audit SIM-011); a mechanism shows as a failed or wild solve
                from scipy.sparse.linalg import splu
                try:
                    factor_lu = splu(reduced.tocsc())
                except RuntimeError:
                    raise Unstable(mechanism) from None
                if np.min(np.abs(factor_lu.U.diagonal())) <= 1e-12 * float(np.max(np.abs(reduced.diagonal()))):
                    raise Unstable(mechanism)   # a pivot that has all but vanished is a free motion
                displacement[free] = factor_lu.solve(force[free])
                residual_free = reduced @ displacement[free] - force[free]
                scale = float(abs(reduced).max()) * float(np.linalg.norm(displacement[free])) + float(np.linalg.norm(force[free]))
                if not np.all(np.isfinite(displacement)) or np.linalg.norm(residual_free) > 1e-9 * max(scale, 1e-30):   # backward error: a large frame is badly scaled
                    raise Unstable(mechanism)
            if len(free) <= DENSE_LIMIT and (not np.all(np.isfinite(displacement)) or np.linalg.norm(reduced @ displacement[free] - force[free]) > 1e-6 * max(np.linalg.norm(force[free]), 1e-30)):
                raise Unstable(mechanism)   # the solve did not satisfy equilibrium: numerically singular
        residual = stiffness @ displacement - force
        reactions = {node: residual[6 * node:6 * node + 6].copy() for node in self.supports if any(self.supports[node])}
        notes, rows = [], []
        max_stress, worst_member, factor = 0.0, 0, None
        max_equivalent, worst_equivalent = 0.0, 0
        for number, (member, (index, t, k_local, f_local, q_local, length)) in enumerate(zip(self.members, prepared)):
            ends = k_local @ (t @ displacement[index]) - f_local   # forces the nodes apply on the member, local axes
            n1, vy1, vz1, t1, my1, mz1 = ends[:6]
            section, peak, equivalent = member.section, 0.0, 0.0
            along = []
            twist = section.twist_modulus
            for step in range(stations):
                x = length * step / (stations - 1)
                normal = -n1 - q_local[0] * x
                my = -my1 - x * vz1 - q_local[2] * x * x / 2
                mz = -mz1 + x * vy1 + q_local[1] * x * x / 2
                shear_y, shear_z = -vy1 - q_local[1] * x, -vz1 - q_local[2] * x
                if section.round:   # a round section bends about the resultant moment (audit SIM-005)
                    stress = abs(normal) / section.area + math.hypot(my, mz) * section.cz / section.iy
                else:   # exact at the corner of a rectangle; conservative for other shapes
                    stress = abs(normal) / section.area + abs(my) * section.cz / section.iy + abs(mz) * section.cy / section.iz
                # Shear and twist, taken conservatively: the peak transverse shear as 2 V / A (a solid rectangle peaks at 1.5, a box tube near 1.85, a round tube at 2) and
                # the torsion shear T / Wt (audit SIM-006), added; combined with the normal stress as von Mises. The web of an I or channel can peak higher.
                shear = 2.0 * math.hypot(shear_y, shear_z) / section.area + abs(t1) / twist
                mises = math.sqrt(stress ** 2 + 3.0 * shear ** 2)
                along.append({'x': round(x, 6), 'normal': normal, 'my': my, 'mz': mz, 'torque': -t1, 'shear': shear, 'stress': stress, 'von_mises': mises})
                peak, equivalent = max(peak, stress), max(equivalent, mises)
            allowable = member.material.yield_strength
            rows.append({'name': member.name, 'group': member.group, 'a': member.a, 'b': member.b, 'length': length, 'end_forces': ends.tolist(), 'axial': float(-n1 - q_local[0] * length / 2),
                         'max_stress': peak, 'max_von_mises': equivalent, 'safety_factor': (allowable / equivalent) if allowable and equivalent > 0 else None, 'stations': along})
            if peak > max_stress:
                max_stress, worst_member = peak, number
            if equivalent > max_equivalent:
                max_equivalent, worst_equivalent = equivalent, number
            if allowable and equivalent > 0:
                factor = min(factor, allowable / equivalent) if factor is not None else allowable / equivalent
        moved = np.linalg.norm(displacement.reshape(count, 6)[:, :3], axis=1)
        top = int(np.argmax(moved))
        total = (force + residual).reshape(count, 6)   # loads and reactions together, at every node
        error = float(np.linalg.norm(total[:, :3].sum(axis=0)))
        positions = np.array(self.nodes)
        moment_error = float(np.linalg.norm(np.cross(positions, total[:, :3]).sum(axis=0) + total[:, 3:].sum(axis=0)))   # audit SIM-008
        result = Result(displacement.reshape(count, 6), reactions, rows, float(moved[top]), top, float(max_stress), worst_member, factor, error, notes, float(max_equivalent), worst_equivalent)
        result.yield_safety_factor = factor
        result.equilibrium_moment_error = moment_error
        if buckling:
            self._buckle(result)
        return result

    def _buckle(self, result: Result) -> None:
        """Linear buckling of the whole frame (audit SIM-001): the load factor lambda at which (K + lambda Kg) loses stiffness, from the axial forces of the
        static solve. Each member is cut in at least BUCKLING_PIECES pieces for it (one cubic piece is 21 % high for a pinned strut). Lateral-torsional
        and local buckling are not included, which the note says."""
        frame = self if self.pieces >= BUCKLING_PIECES else self.subdivided(math.ceil(BUCKLING_PIECES / self.pieces))
        try:
            factor, mode = frame.buckling_factor()
        except Unstable:
            result.notes.append('Buckling could not be found for this frame.')
            return
        result.buckling_factor = factor
        if mode is not None:
            moved = np.linalg.norm(mode.reshape(-1, 6)[:, :3], axis=1)
            scores = {}
            for member in frame.members:   # the member that moves most in the buckling shape
                scores[member.name] = max(scores.get(member.name, 0.0), float(moved[member.a] + moved[member.b]))
            result.buckling_member = max(scores, key=scores.get) if scores else ''
            result.buckling_mode = [[float(v) for v in frame.nodes[i]] + [float(v) for v in mode.reshape(-1, 6)[i, :3]] for i in range(len(frame.nodes))]
            result.buckling_edges = [(member.a, member.b) for member in frame.members]   # to draw the shape: pairs of rows of buckling_mode
        if factor is not None and (result.min_safety_factor is None or factor < result.min_safety_factor):
            result.min_safety_factor = factor
            result.governs = 'buckling'
        elif result.min_safety_factor is not None:
            result.governs = 'yield'
        if factor is not None:
            result.notes.append(f'Buckling: the loads may grow {factor:.3g} times before the frame buckles (linear, member {getattr(result, "buckling_member", "")}); lateral-torsional and local buckling are not included.')

    def modes(self, count: int = 3) -> list[float]:
        """The lowest natural frequencies, Hz, with the supports as they are (audit SIM-012). Each member should be cut in about four pieces
        or more for its own bending modes (structure.analyse does that)."""
        from scipy import sparse
        from scipy.sparse.linalg import LinearOperator, eigsh, splu
        stiffness, _, prepared = self._assemble()
        dof = 6 * len(self.nodes)
        rows, cols, values = [], [], []
        for member, (index, t, _k, _f, _q, length) in zip(self.members, prepared):
            rows.append(np.repeat(index, 12)); cols.append(np.tile(index, 12)); values.append((t.T @ element_mass(length, member.section, member.material) @ t).ravel())
        mass = sparse.coo_matrix((np.concatenate(values), (np.concatenate(rows), np.concatenate(cols))), shape=(dof, dof)).tocsc()
        free = self._free()
        k, m = stiffness[free][:, free].tocsc(), mass[free][:, free].tocsc()
        massless = np.asarray(m.diagonal()) <= 0
        if massless.any():   # a node with no member (a tie's own node) has no mass: give it a trace so M stays positive definite
            m = m + sparse.diags(np.where(massless, 1e-9 * float(m.diagonal().max() or 1.0), 0.0)).tocsc()
        lu = splu(k)
        wanted = min(count, k.shape[0] - 2)
        if wanted < 1:
            return []
        values = eigsh(k, k=wanted, M=m, sigma=0.0, which='LM', OPinv=LinearOperator(k.shape, matvec=lu.solve, dtype=float), return_eigenvectors=False)
        return sorted(float(np.sqrt(max(value, 0.0)) / (2 * np.pi)) for value in values)

    def buckling_factor(self):
        """(lowest positive load factor, its mode over all degrees of freedom), or (None, None) when nothing is in compression."""
        from scipy import sparse
        static = self.solve(buckling=False)
        squeeze = max((-row['axial'] for row in static.members), default=0.0)
        if squeeze <= 1e-9 * max(max((abs(row['axial']) for row in static.members), default=0.0), 1e-30) or squeeze <= 0:
            return None, None   # nothing is in compression: nothing can buckle
        stiffness, _, prepared = self._assemble()
        dof = 6 * len(self.nodes)
        rows, cols, values = [], [], []
        for member, row, (index, t, _k, _f, _q, length) in zip(self.members, static.members, prepared):
            kg = geometric_stiffness(length, row['axial'])
            rows.append(np.repeat(index, 12)); cols.append(np.tile(index, 12)); values.append((t.T @ kg @ t).ravel())
        geometric = sparse.coo_matrix((np.concatenate(values), (np.concatenate(rows), np.concatenate(cols))), shape=(dof, dof)).tocsc()
        free = self._free()
        k, g = stiffness[free][:, free], geometric[free][:, free]
        # K phi = -lambda Kg phi  <=>  (-Kg) phi = mu K phi with mu = 1 / lambda: the largest mu gives the lowest lambda
        if len(free) <= 400:   # small: all eigenvalues at once; larger: Lanczos for the top one only
            import scipy.linalg
            mus, vectors = scipy.linalg.eigh(-g.toarray(), k.toarray())
            top = int(np.argmax(mus))
            mu, vector = float(mus[top]), vectors[:, top]
        else:
            from scipy.sparse.linalg import eigsh
            mus, vectors = eigsh(-g, k=1, M=k, which='LA', v0=np.ones(k.shape[0]))
            mu, vector = float(mus[0]), vectors[:, 0]
        if mu <= 1e-12:
            return None, None
        mode = np.zeros(dof)
        mode[free] = vector / (np.max(np.abs(vector)) or 1.0)
        return 1.0 / mu, mode


def element_mass(length: float, section: Section, material: Material) -> np.ndarray:
    """12 x 12 consistent mass of a beam in its own axes (audit SIM-012): axial and torsion linear, bending cubic, as element_stiffness."""
    rho, a, l = material.density, section.area, length
    m = np.zeros((12, 12))
    axial, polar = rho * a * l / 6.0, rho * (section.iy + section.iz) * l / 6.0
    for (i, j), c in (((0, 6), axial), ((3, 9), polar)):
        m[i, i] = m[j, j] = 2 * c
        m[i, j] = m[j, i] = c
    c = rho * a * l / 420.0
    for (v, t1, v2, t2), sign in (((1, 5, 7, 11), 1.0), ((2, 4, 8, 10), -1.0)):
        m[v, v] = m[v2, v2] = 156 * c
        m[v, v2] = m[v2, v] = 54 * c
        m[t1, t1] = m[t2, t2] = 4 * l * l * c
        m[t1, t2] = m[t2, t1] = -3 * l * l * c
        m[v, t1] = m[t1, v] = sign * 22 * l * c
        m[v2, t2] = m[t2, v2] = -sign * 22 * l * c
        m[v, t2] = m[t2, v] = -sign * 13 * l * c
        m[v2, t1] = m[t1, v2] = sign * 13 * l * c
    return m


def geometric_stiffness(length: float, tension: float) -> np.ndarray:
    """The 12 x 12 geometric stiffness of a beam under axial force (tension positive), local axes, bending terms only (Przemieniecki)."""
    l, kg = length, np.zeros((12, 12))
    base = tension / (30.0 * l) * np.array([[36, 3 * l, -36, 3 * l], [3 * l, 4 * l * l, -3 * l, -l * l], [-36, -3 * l, 36, -3 * l], [3 * l, -l * l, -3 * l, 4 * l * l]])
    flip = np.diag([1.0, -1.0, 1.0, -1.0])
    for indices, block in (((1, 5, 7, 11), base), ((2, 4, 8, 10), flip @ base @ flip)):
        kg[np.ix_(indices, indices)] = block
    return kg
