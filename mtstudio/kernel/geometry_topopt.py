"""Topology optimisation: the stiffest shape that uses a given share of a design space, under loads and supports, as the generative and
topology tools of other CAD programs do (docs/feature-gaps/CAD_TOOL_SWEEP.md).

Method: SIMP on a voxel grid (the 3D form of the well-known 88/top3d codes). The design space solid is voxelised (cells whose centre lies
inside it are design cells; the rest are void). Each cell is an 8-node brick of linear elasticity (Young's modulus 1, Poisson's ratio
0.3: the shape found does not depend on the material), its stiffness scaled by density^penal; the cells' densities are moved by the
optimality-criteria update toward the stiffest layout that keeps `fraction` of the design space, with a density filter of `radius` cells
so the result has no checkerboard. Supports fix every node on the faces nearest the `fixedAt` points; each `loadsAt` point puts the force
(fx, fy, fz) on the nodes of the face nearest it, shared evenly.

The kept cells (density above a half) are joined into one watertight mesh (manifold3d union of cubes), smoothed (Taubin, so it does not
shrink) and sewn into a solid.
"""
from __future__ import annotations

import math

import numpy as np

MAX_CELLS = 30000


def brick_stiffness(nu=0.3):
    """The 24 x 24 stiffness of a unit cube brick (E = 1), by 2 x 2 x 2 Gauss integration; node order: the cube's corners, x fastest."""
    lam, mu = nu / ((1 + nu) * (1 - 2 * nu)), 1 / (2 * (1 + nu))
    C = np.zeros((6, 6))
    C[:3, :3] = lam
    C[np.arange(3), np.arange(3)] += 2 * mu
    C[3:, 3:] = np.eye(3) * mu
    corners = np.array([[i, j, k] for k in (0, 1) for j in (0, 1) for i in (0, 1)], float)
    g = 0.5 / math.sqrt(3)
    K = np.zeros((24, 24))
    for gx in (0.5 - g, 0.5 + g):
        for gy in (0.5 - g, 0.5 + g):
            for gz in (0.5 - g, 0.5 + g):
                dN = np.zeros((8, 3))
                for a, (cx, cy, cz) in enumerate(corners):
                    fx = gx if cx else 1 - gx
                    fy = gy if cy else 1 - gy
                    fz = gz if cz else 1 - gz
                    sx, sy, sz = (1 if cx else -1), (1 if cy else -1), (1 if cz else -1)
                    dN[a] = [sx * fy * fz, fx * sy * fz, fx * fy * sz]
                B = np.zeros((6, 24))
                for a in range(8):
                    B[0, 3 * a] = dN[a, 0]
                    B[1, 3 * a + 1] = dN[a, 1]
                    B[2, 3 * a + 2] = dN[a, 2]
                    B[3, 3 * a] = dN[a, 1]; B[3, 3 * a + 1] = dN[a, 0]
                    B[4, 3 * a + 1] = dN[a, 2]; B[4, 3 * a + 2] = dN[a, 1]
                    B[5, 3 * a] = dN[a, 2]; B[5, 3 * a + 2] = dN[a, 0]
                K += B.T @ C @ B / 8
    return K


def optimise(active, fixed_nodes, loads, fraction, penal=3.0, radius=1.5, iterations=40, tolerance=0.01, report=None):
    """SIMP on a (nx, ny, nz) grid of unit cells. active: bool grid of design cells; fixed_nodes: node numbers fixed in x, y and z;
    loads: {node: (fx, fy, fz)}. Returns the cell densities."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.linalg import spsolve
    nx, ny, nz = active.shape
    nnx, nny, nnz = nx + 1, ny + 1, nz + 1
    node = lambda i, j, k: i + nnx * (j + nny * k)
    ii, jj, kk = np.meshgrid(np.arange(nx), np.arange(ny), np.arange(nz), indexing='ij')
    ii, jj, kk = ii.ravel(), jj.ravel(), kk.ravel()
    corner_nodes = np.stack([node(ii + di, jj + dj, kk + dk) for dk in (0, 1) for dj in (0, 1) for di in (0, 1)], axis=1)
    edof = np.repeat(corner_nodes * 3, 3, axis=1) + np.tile(np.arange(3), 8)
    cells = nx * ny * nz
    ndof = 3 * nnx * nny * nnz
    KE = brick_stiffness()
    iK = np.repeat(edof, 24, axis=1).ravel()
    jK = np.tile(edof, 24).ravel()
    F = np.zeros(ndof)
    for n, f in loads.items():
        F[3 * n:3 * n + 3] += f
    fixed = np.unique(np.concatenate([[3 * n, 3 * n + 1, 3 * n + 2] for n in fixed_nodes])) if len(fixed_nodes) else np.array([], int)
    # nodes touched by no design cell carry nothing: fix them too, so the system stays solvable
    used = np.zeros(nnx * nny * nnz, bool)
    used[corner_nodes[active.ravel()].ravel()] = True
    idle = np.flatnonzero(~used)
    fixed = np.unique(np.concatenate([fixed, 3 * idle, 3 * idle + 1, 3 * idle + 2])).astype(int)
    free = np.setdiff1d(np.arange(ndof), fixed)
    # density filter: weights to the cells within `radius`
    r = int(math.ceil(radius))
    rows, cols, weights = [], [], []
    index = lambda i, j, k: (i * ny + j) * nz + k        # the cells' order: the C-order ravel of the (nx, ny, nz) grid, as edof
    for di in range(-r, r + 1):
        for dj in range(-r, r + 1):
            for dk in range(-r, r + 1):
                w = radius - math.sqrt(di * di + dj * dj + dk * dk)
                if w <= 0:
                    continue
                a, b, c = ii + di, jj + dj, kk + dk
                ok = (a >= 0) & (a < nx) & (b >= 0) & (b < ny) & (c >= 0) & (c < nz)
                rows.append(index(ii[ok], jj[ok], kk[ok]))
                cols.append(index(a[ok], b[ok], c[ok]))
                weights.append(np.full(ok.sum(), w))
    H = coo_matrix((np.concatenate(weights), (np.concatenate(rows), np.concatenate(cols))), shape=(cells, cells)).tocsr()
    Hs = np.asarray(H.sum(axis=1)).ravel()
    design = active.ravel()
    x = np.where(design, fraction, 0.0)
    x_phys = x.copy()
    Emin = 1e-9
    for step in range(iterations):
        stiff = Emin + x_phys ** penal * (1 - Emin)
        stiff[~design] = Emin
        sK = (KE.ravel()[None, :] * stiff[:, None]).ravel()
        K = coo_matrix((sK, (iK, jK)), shape=(ndof, ndof)).tocsc()
        K = (K + K.T) / 2
        U = np.zeros(ndof)
        U[free] = spsolve(K[free][:, free], F[free])
        ue = U[edof]
        ce = np.einsum('ij,jk,ik->i', ue, KE, ue)
        compliance = float((stiff * ce).sum())
        dc = -penal * (1 - Emin) * x_phys ** (penal - 1) * ce
        dc = np.asarray(H @ (dc / Hs))
        dv = np.asarray(H @ (np.ones(cells) / Hs))
        dc[~design], dv[~design] = 0.0, 1.0
        lo, hi, move = 0.0, 1e9, 0.2
        target = fraction * design.sum()
        while (hi - lo) / (hi + lo + 1e-30) > 1e-4:
            mid = (lo + hi) / 2
            x_new = np.clip(x * np.sqrt(np.maximum(-dc / dv / mid, 0)), np.maximum(0, x - move), np.minimum(1, x + move))
            x_new[~design] = 0.0
            x_phys_new = np.asarray(H @ x_new) / Hs
            x_phys_new[~design] = 0.0
            if x_phys_new.sum() > target:
                lo = mid
            else:
                hi = mid
        change = float(np.abs(x_new - x).max())
        x, x_phys = x_new, x_phys_new
        if report:
            report(step, compliance, change)
        if change < tolerance:
            break
    return x_phys.reshape(active.shape), compliance


def kept_mesh(densities, origin, size, threshold=0.5, smooth_passes=8):
    """The kept cells as one watertight mesh (manifold3d union of cubes), smoothed without shrinking."""
    import manifold3d as m
    from mtstudio.kernel.geometry_mesh_tools import _smooth
    from scipy import ndimage
    kept = densities > threshold
    labels, count = ndimage.label(kept)            # face-connected groups (6-connectivity): cells touching only along an edge do not join a solid
    if count > 1:
        sizes = ndimage.sum(kept, labels, range(1, count + 1))
        kept = labels == (int(np.argmax(sizes)) + 1)
    cubes = []
    for (i, j, k) in zip(*np.nonzero(kept)):
        cubes.append(m.Manifold.cube((size, size, size)).translate((origin[0] + i * size, origin[1] + j * size, origin[2] + k * size)))
    if not cubes:
        raise ValueError('Topology optimisation kept no material: raise the volume fraction')
    union = m.Manifold.batch_boolean(cubes, m.OpType.Add)
    pieces = union.decompose()
    if len(pieces) > 1:            # loose islands (cells left over with no load path): the piece that carries the load is the largest
        union = max(pieces, key=lambda piece: piece.volume())
    mesh = union.to_mesh()
    vertices, triangles = np.asarray(mesh.vert_properties)[:, :3].astype(float), np.asarray(mesh.tri_verts).astype(int)
    if smooth_passes:
        vertices, triangles = _smooth([(vertices, triangles)], {'passes': smooth_passes, 'strength': 0.5})
    return np.asarray(vertices), np.asarray(triangles)
