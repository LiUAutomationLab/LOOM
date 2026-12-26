"""Topology optimisation: the stiffest shape that uses a given share of a design space, under loads and supports, as the generative and
topology tools of other CAD programs do (docs/feature-gaps/CAD_TOOL_SWEEP.md).

Method: SIMP on a voxel grid (the 3D form of the well-known 88/top3d codes). The design space solid is voxelised (cells whose centre lies
inside it are design cells; the rest are void). Each cell is an 8-node brick of linear elasticity (Young's modulus 1, Poisson's ratio
0.3: the shape found does not depend on the material), its stiffness scaled by density^penal; the cells' densities are moved by the
optimality-criteria update toward the stiffest layout that keeps `fraction` of the design space, with a density filter of `radius` cells
so the result has no checkerboard. Supports fix every node on the faces nearest the `fixedAt` points; each `loadsAt` point puts the force
(fx, fy, fz) on the nodes of the face nearest it, shared evenly.

With a stress limit (OPT-048, `optimise_with_stress`) the size of the force and the part matter: the forces are in newtons and a cell's
stress is force over cell area (it does not depend on the material's stiffness). The stiffest layout is found as above, made solid or void at
a half, and its von Mises stress measured at each kept cell's centre; cells within two cells of a support or a load are left out, as the
stress beside a fully fixed face or a point load is an artefact of the grid, not of the shape. When the highest stress is over the limit, the
share of material kept is raised (by bisection, up to 0.95) until it holds, and the share used is reported. (A stress constraint inside the
search itself, by the method of moving asymptotes, was tried on 2026-12-19 and did not settle on a test cantilever; this outer search
always gives a solid that meets the limit when one exists.)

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


def _symmetric(values, shape, axes):
    """The densities made the same on both sides of the middle plane across each axis in `axes` (0, 1, 2), by averaging with the mirror image."""
    grid = values.reshape(shape)
    for axis in axes:
        grid = (grid + np.flip(grid, axis=axis)) / 2
    return grid.ravel()


def _drawable(values, shape, draw):
    """No undercut for a tool drawn along `draw` ('+z', '-x' ...): along each line in that direction a cell is at least as dense as every cell
    before it on the far side, so every void opens towards the tool (a cumulative maximum from the side the tool leaves by)."""
    axis = 'xyz'.index(draw[-1])
    grid = values.reshape(shape)
    if draw.startswith('-'):
        grid = np.maximum.accumulate(grid, axis=axis)
    else:
        grid = np.flip(np.maximum.accumulate(np.flip(grid, axis=axis), axis=axis), axis=axis)
    return grid.ravel()


def optimise(active, fixed_nodes, loads, fraction, penal=3.0, radius=1.5, iterations=40, tolerance=0.01, report=None, symmetry=(), draw=''):
    """SIMP on a (nx, ny, nz) grid of unit cells. active: bool grid of design cells; fixed_nodes: node numbers fixed in x, y and z;
    loads: {node: (fx, fy, fz)}, or a list of those for several load cases (the shape is the stiffest for all of them together: the sum of the
    compliances). radius: the density filter in cells, which sets the thinnest member (OPT-048). symmetry: axes (0, 1, 2) whose middle plane the
    shape is mirrored across. draw: a direction such as '+z' along which a mould tool comes off, so the shape has no undercut. Returns the
    cell densities and the compliance."""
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
    cases = loads if isinstance(loads, (list, tuple)) else [loads]
    F = np.zeros((ndof, len(cases)))
    for c, case in enumerate(cases):
        for n, f in case.items():
            F[3 * n:3 * n + 3, c] += f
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
        U = np.zeros((ndof, len(cases)))
        solved = spsolve(K[free][:, free], F[free])
        U[free] = solved.reshape(len(free), -1) if hasattr(solved, 'reshape') else np.asarray(solved.todense())
        ce = np.zeros(cells)
        for c in range(len(cases)):
            ue = U[:, c][edof]
            ce += np.einsum('ij,jk,ik->i', ue, KE, ue)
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
            if symmetry:
                x_phys_new = _symmetric(x_phys_new, active.shape, symmetry)
            if draw:
                x_phys_new = _drawable(x_phys_new, active.shape, draw)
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


VON_MISES = np.zeros((6, 6))
VON_MISES[:3, :3] = -0.5
VON_MISES[np.arange(3), np.arange(3)] = 1.0
VON_MISES[3:, 3:] = np.eye(3) * 3.0


def centre_stress(nu=0.3):
    """The 6 x 24 map from a unit brick's corner displacements to its stress at the centre (E = 1)."""
    lam, mu = nu / ((1 + nu) * (1 - 2 * nu)), 1 / (2 * (1 + nu))
    C = np.zeros((6, 6))
    C[:3, :3] = lam
    C[np.arange(3), np.arange(3)] += 2 * mu
    C[3:, 3:] = np.eye(3) * mu
    corners = [(i, j, k) for k in (0, 1) for j in (0, 1) for i in (0, 1)]
    B = np.zeros((6, 24))
    for a, (cx, cy, cz) in enumerate(corners):
        dx, dy, dz = 0.25 * (1 if cx else -1), 0.25 * (1 if cy else -1), 0.25 * (1 if cz else -1)
        B[0, 3 * a], B[1, 3 * a + 1], B[2, 3 * a + 2] = dx, dy, dz
        B[3, 3 * a], B[3, 3 * a + 1] = dy, dx
        B[4, 3 * a + 1], B[4, 3 * a + 2] = dz, dy
        B[5, 3 * a], B[5, 3 * a + 2] = dz, dx
    return C @ B


def _joined(active, fixed_nodes, loads, kept):
    """Whether the kept cells join every loaded face to a support (otherwise the layout carries nothing)."""
    from scipy import ndimage
    labels, _ = ndimage.label(kept)
    nx, ny, nz = active.shape
    nnx, nny = nx + 1, ny + 1

    def groups(nodes):   # the labels of kept cells around these nodes
        found = set()
        for n in nodes:
            i, rest = n % nnx, n // nnx
            j, k = rest % nny, rest // nny
            for a in (i - 1, i):
                for b in (j - 1, j):
                    for c in (k - 1, k):
                        if 0 <= a < nx and 0 <= b < ny and 0 <= c < nz and labels[a, b, c]:
                            found.add(int(labels[a, b, c]))
        return found
    held = groups(fixed_nodes)
    return all(groups(case) & held for case in (loads if isinstance(loads, (list, tuple)) else [loads]))


def highest_stress(active, fixed_nodes, loads, densities, cell_size):
    """The highest von Mises stress (Pa) of the layout made solid or void at a half, away from supports and loads; inf when it does not join
    the loads to a support."""
    kept = np.asarray(densities) > 0.5
    if not _joined(active, fixed_nodes, loads, kept):
        return math.inf
    return float(cell_stresses(active, fixed_nodes, loads, kept, cell_size).max())


def optimise_with_stress(active, fixed_nodes, loads, fraction, stress_limit, cell_size, info=None, steps=5, **options):
    """The stiffest layout keeping `fraction` whose highest stress (Pa, forces in N, cells of cell_size m) stays under stress_limit; when it
    does not, the share kept is raised by bisection (`steps` halvings, up to 0.95). `info` gets the share used, the highest stress and whether
    the limit holds. Returns the densities and the compliance, as optimise."""
    tried = {}

    def run(share):
        if share not in tried:
            x, c = optimise(active, fixed_nodes, loads, share, **options)
            tried[share] = (x, c, highest_stress(active, fixed_nodes, loads, x, cell_size))
        return tried[share]
    chosen = fraction
    if run(fraction)[2] > stress_limit:
        top = 0.95
        if run(top)[2] > stress_limit:
            chosen = top   # even nearly all of it breaks the limit: give that, and say so
        else:
            low, high = fraction, top
            for _ in range(steps):
                middle = round((low + high) / 2, 4)
                if run(middle)[2] <= stress_limit:
                    high = middle
                else:
                    low = middle
            chosen = high
    x, c, stress = run(chosen)
    if info is not None:
        info.update({'fraction_used': chosen, 'max_stress_pa': stress, 'stress_limit_pa': stress_limit, 'meets_limit': stress <= stress_limit, 'runs': len(tried)})
    return x, c


def _watched(design, edof, fixed_nodes, loads, layers=2):
    """The design cells whose stress counts: those `layers` cells or more from a supported or loaded node."""
    touched = set(int(n) for n in fixed_nodes)
    for case in (loads if isinstance(loads, (list, tuple)) else [loads]):
        touched |= set(int(n) for n in case)
    corners = edof[:, ::3] // 3
    near = np.isin(corners, np.fromiter(touched, int, len(touched))).any(axis=1)
    for _ in range(layers - 1):   # and the layers beyond: a fixed face's corner raises the stress a cell or two in, whatever the shape
        near = np.isin(corners, np.unique(corners[near])).any(axis=1)
    return design & ~near


def cell_stresses(active, fixed_nodes, loads, kept, cell_size):
    """Von Mises stress (Pa) at the centre of each kept cell of a finished 0/1 layout, for the worst load case (forces in N, cells of
    cell_size metres); 0 elsewhere and within two cells of a support or a load. How a result is judged against its stress limit."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.linalg import factorized
    nx, ny, nz = active.shape
    nnx, nny, nnz = nx + 1, ny + 1, nz + 1
    node = lambda i, j, k: i + nnx * (j + nny * k)
    ii, jj, kk = (a.ravel() for a in np.meshgrid(np.arange(nx), np.arange(ny), np.arange(nz), indexing='ij'))
    corner_nodes = np.stack([node(ii + di, jj + dj, kk + dk) for dk in (0, 1) for dj in (0, 1) for di in (0, 1)], axis=1)
    edof = np.repeat(corner_nodes * 3, 3, axis=1) + np.tile(np.arange(3), 8)
    ndof, KE, D = 3 * nnx * nny * nnz, brick_stiffness(), centre_stress()
    solid = (np.asarray(kept).ravel() & active.ravel())
    stiff = np.where(solid, 1.0, 1e-9)
    K = coo_matrix(((KE.ravel()[None, :] * stiff[:, None]).ravel(), (np.repeat(edof, 24, axis=1).ravel(), np.tile(edof, 24).ravel())), shape=(ndof, ndof)).tocsc()
    used = np.zeros(nnx * nny * nnz, bool)
    used[corner_nodes[solid].ravel()] = True
    fixed = set(int(n) for n in fixed_nodes) | set(np.flatnonzero(~used).tolist())
    fixed_dofs = np.array(sorted(3 * n + d for n in fixed for d in range(3)), int)
    free = np.setdiff1d(np.arange(ndof), fixed_dofs)
    solve = factorized(((K + K.T) / 2)[free][:, free].tocsc())
    worst = np.zeros(nx * ny * nz)
    for case in (loads if isinstance(loads, (list, tuple)) else [loads]):
        f = np.zeros(ndof)
        for n, v in case.items():
            f[3 * n:3 * n + 3] += v
        u = np.zeros(ndof)
        u[free] = solve(f[free])
        sig = u[edof] @ D.T
        vm = np.sqrt(np.maximum(np.einsum('ij,jk,ik->i', sig, VON_MISES, sig), 0))
        worst = np.maximum(worst, np.where(solid, vm, 0.0))
    worst *= _watched(active.ravel(), edof, fixed_nodes, loads)   # beside a support or a load the stress is the grid's, not the shape's
    return worst.reshape(active.shape) / cell_size ** 2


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
