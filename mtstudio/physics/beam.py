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
MAX_FREE_DOF = 4000   # a dense solve; beyond this a sparse solver is the honest answer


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


def section_from_outline(name: str, outline, torsion: float | None = None) -> Section:
    """A section from `(outer polygon, holes)` or `('circle', outer radius, inner radius)`, as the weldment profiles describe them."""
    if outline[0] == 'circle':
        outer, inner = outline[1], outline[2]
        area = math.pi * (outer ** 2 - inner ** 2)
        inertia = math.pi / 4.0 * (outer ** 4 - inner ** 4)
        return Section(name, area, inertia, inertia, math.pi / 2.0 * (outer ** 4 - inner ** 4), outer, outer)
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
    return Section(name, total, iy, iz, torsion, max(abs(y - centre_y) for y in ys), max(abs(z - centre_z) for z in zs))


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
        self.gravity = True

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

    def subdivided(self, pieces: int) -> 'Frame':
        """The same frame with every member cut into equal pieces, so deflection and stress are found between the joints as well."""
        if pieces <= 1:
            return self
        out = Frame()
        out.gravity = self.gravity
        out.nodes = [node.copy() for node in self.nodes]
        out.supports, out.loads = dict(self.supports), {key: value.copy() for key, value in self.loads.items()}
        out.ties = list(self.ties)
        for member in self.members:
            previous = member.a
            for step in range(1, pieces):
                middle = out.node(self.nodes[member.a] + (self.nodes[member.b] - self.nodes[member.a]) * step / pieces)
                out.member(previous, middle, member.section, member.material, member.name, member.roll)
                previous = middle
            out.member(previous, member.b, member.section, member.material, member.name, member.roll)
        return out

    def solve(self, stations: int = 9) -> Result:
        count = len(self.nodes)
        if count < 2 or not self.members:
            raise ValueError('The frame needs at least one member.')
        if not self.supports:
            raise Unstable('The frame has no supports, so it would simply move.')
        dof = 6 * count
        stiffness, force = np.zeros((dof, dof)), np.zeros(dof)
        prepared = []
        for member in self.members:
            start, end = self.nodes[member.a], self.nodes[member.b]
            axes = local_axes(start, end, member.roll)
            length = float(np.linalg.norm(end - start))
            t = transform(axes)
            k_local = element_stiffness(length, member.section, member.material)
            q_local = np.zeros(3)
            if self.gravity:
                q_local = axes @ (np.array([0.0, 0.0, -GRAVITY]) * member.material.density * member.section.area)
            f_local = equivalent_loads(length, q_local)
            index = np.r_[6 * member.a:6 * member.a + 6, 6 * member.b:6 * member.b + 6]
            stiffness[np.ix_(index, index)] += t.T @ k_local @ t
            force[index] += t.T @ f_local
            prepared.append((index, t, k_local, f_local, q_local, length))
        if self.ties:   # a tie is a very stiff spring on the displacements it holds equal: stiff enough to act rigid, soft enough to keep the matrix solvable
            spring = 1e4 * float(np.max(np.diag(stiffness)) or 1.0)
            for a, b, axis in self.ties:
                block = np.zeros((6, 6))
                block[:3, :3] = np.eye(3)
                block[3:, 3:] = np.eye(3) if axis is None else np.eye(3) - np.outer(axis, axis)
                index = np.r_[6 * a:6 * a + 6, 6 * b:6 * b + 6]
                stiffness[np.ix_(index, index)] += spring * np.block([[block, -block], [-block, block]])
        for node, load in self.loads.items():
            force[6 * node:6 * node + 6] += load
        fixed = np.zeros(dof, dtype=bool)
        for node, flags in self.supports.items():
            fixed[6 * node:6 * node + 6] = flags
        free = np.where(~fixed)[0]
        if len(free) > MAX_FREE_DOF:
            raise ValueError(f'The frame has {len(free)} free degrees of freedom; the built-in solver handles up to {MAX_FREE_DOF}.')
        displacement = np.zeros(dof)
        if len(free):
            reduced = stiffness[np.ix_(free, free)]
            mechanism = 'The frame can move without straining any member: it has too few supports, or a mechanism.'
            try:   # a stable frame's stiffness is positive definite: a Cholesky factorisation tells, in a fraction of the time an SVD rank would take (which dominated at 4000 unknowns)
                chol = np.linalg.cholesky(reduced)
            except np.linalg.LinAlgError:
                raise Unstable(mechanism) from None
            if np.any(np.diag(chol) ** 2 <= 1e-12 * np.diag(reduced)):   # a pivot that has all but vanished is a free motion in floating point
                raise Unstable(mechanism)
            displacement[free] = np.linalg.solve(reduced, force[free])
            if np.linalg.norm(reduced @ displacement[free] - force[free]) > 1e-6 * max(np.linalg.norm(force[free]), 1e-30):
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
            reach = max(section.cy, section.cz)
            for step in range(stations):
                x = length * step / (stations - 1)
                normal = -n1 - q_local[0] * x
                my = -my1 - x * vz1 - q_local[2] * x * x / 2
                mz = -mz1 + x * vy1 + q_local[1] * x * x / 2
                shear_y, shear_z = -vy1 - q_local[1] * x, -vz1 - q_local[2] * x
                stress = abs(normal) / section.area + abs(my) * section.cz / section.iy + abs(mz) * section.cy / section.iz
                # Shear and twist, taken conservatively: the peak transverse shear as 2 V / A (a solid rectangle peaks at 1.5, a box tube near 1.85, a round tube at 2) and
                # the torsion shear at the outermost fibre (T c / J), added; combined with the normal stress as von Mises. The web of an I or channel can peak higher.
                shear = 2.0 * math.hypot(shear_y, shear_z) / section.area + abs(t1) * reach / section.torsion
                mises = math.sqrt(stress ** 2 + 3.0 * shear ** 2)
                along.append({'x': round(x, 6), 'normal': normal, 'my': my, 'mz': mz, 'torque': -t1, 'shear': shear, 'stress': stress, 'von_mises': mises})
                peak, equivalent = max(peak, stress), max(equivalent, mises)
            allowable = member.material.yield_strength
            rows.append({'name': member.name, 'a': member.a, 'b': member.b, 'length': length, 'end_forces': ends.tolist(), 'max_stress': peak, 'max_von_mises': equivalent,
                         'safety_factor': (allowable / equivalent) if allowable and equivalent > 0 else None, 'stations': along})
            if peak > max_stress:
                max_stress, worst_member = peak, number
            if equivalent > max_equivalent:
                max_equivalent, worst_equivalent = equivalent, number
            if allowable and equivalent > 0:
                factor = min(factor, allowable / equivalent) if factor is not None else allowable / equivalent
        moved = np.linalg.norm(displacement.reshape(count, 6)[:, :3], axis=1)
        top = int(np.argmax(moved))
        total_load = force.reshape(count, 6).sum(axis=0)
        carried = sum((reaction for reaction in reactions.values()), np.zeros(6))
        error = float(np.linalg.norm((carried + total_load)[:3]))
        return Result(displacement.reshape(count, 6), reactions, rows, float(moved[top]), top, float(max_stress), worst_member, factor, error, notes, float(max_equivalent), worst_equivalent)
