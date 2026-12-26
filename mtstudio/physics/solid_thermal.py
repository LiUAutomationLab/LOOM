"""Steady heat conduction in solid parts on the voxel mesh of Solid stress (audit SIM-043).

The same cubes as solid_fea.VoxelModel, with one unknown per corner: the temperature. Each cube is an eight-node brick with the
conduction matrix k * integral(grad N^T grad N); every cube has the same size, so it is worked out once per material.

    model = ThermalModel(VoxelModel.from_meshes(meshes, size))    # meshes carry a ThermalMaterial-like 'material' with .conductivity
    model.temperature(at, celsius, normal=None, radius=None)         # surface held at a temperature
    model.heat(at, watts, normal=None, radius=None)                  # heat put in (negative: taken out), spread over the picked surface
    model.convection(h, ambient, at=None, normal=None, radius=None)  # W/m2K to the air at `ambient`; no point: the whole outer surface
    result = model.solve()

Units: m, W, degrees C (a difference is the same in K). What this is not: no radiation, no contact resistance between parts, no
transient (heating up over time); the conductivity does not change with temperature.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import splu

from mtstudio.physics.solid_fea import CORNERS, GAUSS, Unsupported, VoxelModel

FACES = {(-1, 0, 0): (0, 3, 7, 4), (1, 0, 0): (1, 2, 6, 5), (0, -1, 0): (0, 1, 5, 4), (0, 1, 0): (3, 2, 6, 7), (0, 0, -1): (0, 1, 2, 3), (0, 0, 1): (4, 5, 6, 7)}


def conduction(size: float, conductivity: float) -> np.ndarray:
    """The 8 x 8 conduction matrix of one cube of side `size`, W/K."""
    ke = np.zeros((8, 8))
    half = size / 2
    for xi in GAUSS:
        for eta in GAUSS:
            for zeta in GAUSS:
                p = np.array([xi, eta, zeta])
                grads = np.empty((8, 3))
                for i, c in enumerate(CORNERS):
                    terms = 1 + c * p
                    grads[i] = [c[0] * terms[1] * terms[2], c[1] * terms[0] * terms[2], c[2] * terms[0] * terms[1]]
                grads *= 1 / 8 / half
                ke += grads @ grads.T * half ** 3
    return conductivity * ke


@dataclass
class ThermalMaterial:
    name: str
    conductivity: float     # W/mK


@dataclass
class ThermalResult:
    size: float
    cells: int
    max_temperature: float
    max_temperature_at: list
    min_temperature: float
    min_temperature_at: list
    heat_in: float                  # W put in by heat inputs
    to_fixed: float                 # W that leaves through held temperatures (negative: comes in)
    to_air: float                   # W that leaves by convection
    node_temperature: np.ndarray | None = None
    max_gradient: float = 0.0       # K/m, at a cube centre
    notes: list = field(default_factory=list)


class ThermalModel:
    def __init__(self, voxels: VoxelModel):
        self.v = voxels
        self.held: dict[int, float] = {}
        self.flow = np.zeros(len(voxels.nodes))
        self.film = np.zeros(len(voxels.nodes))       # h * area at each node, W/K
        self.film_t = np.zeros(len(voxels.nodes))     # h * area * ambient, W
        self.notes: list[str] = []
        self._area = self._surface_area()

    def _surface_area(self, facing=None) -> np.ndarray:
        """The outer surface area that each node stands for: a quarter of every open cube face it is a corner of; with `facing` (a
        direction), only the cube faces that look that way, so heat on a flat face is spread evenly over it."""
        v, area = self.v, np.zeros(len(self.v.nodes))
        padded = np.pad(v.cells >= 0, 1)
        for step, corners in FACES.items():
            if facing is not None and float(np.dot(step, facing)) < 0.5:
                continue
            open_ = ~padded[tuple((v.element_cells + 1 + np.array(step)).T)]
            np.add.at(area, v.elements[open_][:, list(corners)].ravel(), v.size ** 2 / 4)
        return area

    def _weights(self, found, normal) -> np.ndarray:
        area = self._area[found]
        if normal is not None:
            n = np.asarray(normal, dtype=float) / max(float(np.linalg.norm(normal)), 1e-30)
            facing = self._surface_area(n)[found]
            if facing.sum() > 0:
                area = facing
        return area / area.sum() if area.sum() > 0 else np.full(len(found), 1 / len(found))

    def temperature(self, at, celsius: float, normal=None, radius=None) -> int:
        found = self.v.pick(at, normal, radius)
        for node in found:
            self.held[int(node)] = float(celsius)
        return len(found)

    def heat(self, at, watts: float, normal=None, radius=None) -> int:
        found = self.v.pick(at, normal, radius)
        self.flow[found] += float(watts) * self._weights(found, normal)   # spread by area, so a face takes heat evenly
        return len(found)

    def convection(self, h: float, ambient: float, at=None, normal=None, radius=None) -> int:
        found = np.nonzero(self.v.surface)[0] if at is None else self.v.pick(at, normal, radius)
        self.film[found] += float(h) * self._area[found]
        self.film_t[found] += float(h) * self._area[found] * float(ambient)
        return len(found)

    def solve(self) -> ThermalResult:
        v = self.v
        if not self.held and not self.film.any():
            raise Unsupported('Hold a face at a temperature or add cooling to the air: without one the heat has nowhere to go.')
        count = len(v.nodes)
        rows, cols, vals = [], [], []
        for index, material in enumerate(v.materials):
            mine = v.element_material == index
            if not mine.any():
                continue
            ke = conduction(v.size, material.conductivity)
            e = v.elements[mine]
            rows.append(np.repeat(e, 8, axis=1).ravel())
            cols.append(np.tile(e, (1, 8)).ravel())
            vals.append(np.broadcast_to(ke.ravel(), (len(e), 64)).ravel())
        k = coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(count, count)).tocsc()
        a = (k + _diagonal(self.film)).tocsc()
        rhs = self.flow + self.film_t
        held = np.zeros(count, dtype=bool)
        t = np.zeros(count)
        for node, value in self.held.items():
            held[node], t[node] = True, value
        free = np.nonzero(~held)[0]
        if len(free):
            aff = a[free][:, free].tocsc()
            try:
                lu = splu(aff, permc_spec='MMD_AT_PLUS_A')
            except RuntimeError:
                raise Unsupported('Part of the model has no way to lose heat: hold it at a temperature or add cooling.') from None
            t[free] = lu.solve(rhs[free] - a[free][:, held.nonzero()[0]] @ t[held])
            if not np.all(np.isfinite(t)):
                raise Unsupported('Part of the model has no way to lose heat: hold it at a temperature or add cooling.')
        to_air = float((self.film * t - self.film_t).sum())
        residual = a @ t - rhs                              # at held nodes: the heat that leaves through them
        to_fixed = -float(residual[held].sum())
        heat_in = float(self.flow.sum())
        hot, cold = int(np.argmax(t)), int(np.argmin(t))
        grads = []
        for index in range(len(v.materials)):
            mine = v.element_material == index
            if mine.any():
                te = t[v.elements[mine]]
                g = np.stack([(te[:, [1, 2, 5, 6]].mean(1) - te[:, [0, 3, 4, 7]].mean(1)), (te[:, [3, 2, 7, 6]].mean(1) - te[:, [0, 1, 4, 5]].mean(1)),
                              (te[:, 4:].mean(1) - te[:, :4].mean(1))], axis=1) / v.size
                grads.append(np.linalg.norm(g, axis=1).max())
        return ThermalResult(v.size, len(v.elements), float(t[hot]), v.nodes[hot].tolist(), float(t[cold]), v.nodes[cold].tolist(),
                             heat_in, to_fixed, to_air, t, float(max(grads) if grads else 0.0), list(self.notes))


def _diagonal(values):
    from scipy.sparse import diags
    return diags(values)

