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

The kept cells (density above a half, and more of the densest where that is less than the share asked for) must be one piece that joins every load to a support; if not, the build stops and says so. Cells that touch
only along an edge or at a corner get one cell more there, and loose cells no load touches are left out: both are counted and said. The skin of
the cells is smoothed, set back to the volume of the cells, and made a solid. Flat faces of the design space square to the grid stay flat, on
their own plane, so the held and loaded faces are real faces; round and slanted ones become small facets.
"""
from __future__ import annotations

import math

import numpy as np

MAX_CELLS = 30000
LOOSE_SHARE = 0.02      # loose material up to this share of the shape is left out, and said; more than that and the shape falls apart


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


class FallsApart(ValueError):
    """The kept cells do not make one piece that joins every load to a support."""


def _cells_at(shape, nodes):
    """The cells around these nodes, as a bool grid."""
    nx, ny, nz = shape
    nnx, nny = nx + 1, ny + 1
    out = np.zeros((nx + 2, ny + 2, nz + 2), bool)
    n = np.asarray(sorted(int(v) for v in nodes), int)
    i, j, k = n % nnx, (n // nnx) % nny, n // (nnx * nny)
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                out[i + a, j + b, k + c] = True
    return out[1:-1, 1:-1, 1:-1]


def _pinched(block):
    """Whether the solid or the empty cells of a 2 x 2 x 2 block touch each other only along an edge or at a corner: no solid has such a skin."""
    from scipy import ndimage
    return ndimage.label(block)[1] > 1 or ndimage.label(~block)[1] > 1


def _closed_pinches(kept, active, densities):
    """The kept cells with a cell added wherever two of them touch only along an edge or at a corner (the densest free cell there), until the skin
    is that of a solid; where the design space has no room for one, the least dense cell there goes. Returns the cells, how many were added and how many taken."""
    grid, room, dense = np.pad(kept, 1), np.pad(active, 1), np.pad(np.asarray(densities, float), 1)
    added, removed, known = 0, 0, {}
    for _ in range(50):
        found = False
        nx, ny, nz = grid.shape
        code = sum(grid[a:nx - 1 + a, b:ny - 1 + b, c:nz - 1 + c].astype(int) << (4 * a + 2 * b + c) for a in (0, 1) for b in (0, 1) for c in (0, 1))
        for value in np.unique(code):
            if int(value) not in known:
                known[int(value)] = _pinched(np.array([(int(value) >> bit) & 1 for bit in range(8)], bool).reshape(2, 2, 2))
        for i, j, k in np.argwhere(np.isin(code, [value for value, bad in known.items() if bad])):
            block = grid[i:i + 2, j:j + 2, k:k + 2]
            if not _pinched(block):
                continue      # a cell added beside it settled this one
            free = [tuple(c) for c in np.argwhere(~block & room[i:i + 2, j:j + 2, k:k + 2])]
            if not free:      # at the rim of a round design space: the thinnest of the cells there goes instead (kept_cells looks at what still holds after)
                a, b, c = min((tuple(c) for c in np.argwhere(block)), key=lambda at: (dense[i + at[0], j + at[1], k + at[2]], at))
                grid[i + a, j + b, k + c] = room[i + a, j + b, k + c] = False      # and is not put back, so this ends
                found, removed = True, removed + 1
                continue
            a, b, c = max(free, key=lambda at: (dense[i + at[0], j + at[1], k + at[2]], at))
            grid[i + a, j + b, k + c] = found = True
            added += 1
        if not found:
            break
    else:
        raise ValueError('Topology optimisation: the shape touches itself along edges that could not be closed. Give more cells.')
    return grid[1:-1, 1:-1, 1:-1], added, removed


def kept_cells(densities, active, fixed_nodes, picks, info=None):
    """The kept cells (density above a half; where that is less material than the layout holds, the densest cells up to its volume) as one piece that joins every load to a support. `picks`: the nodes of each loaded face.
    Loose cells that touch no load are left out and counted in `info`; a load that is not joined to a support is refused (FallsApart)."""
    from scipy import ndimage
    dense = np.asarray(densities)
    share = np.sort(dense[active])[::-1][max(0, min(int(active.sum()), int(round(float(dense[active].sum())))) - 1)] if active.any() else 0.5
    kept = (dense > min(0.5, float(share) - 1e-6)) & (dense > 1e-3) & active
    if not kept.any():
        raise FallsApart('no material is left')
    found = kept
    kept, added, removed = _closed_pinches(kept, active, densities)
    labels, count = ndimage.label(kept)
    at = lambda nodes: set(np.unique(labels[_cells_at(active.shape, nodes)]).tolist()) - {0}
    held, loaded = at(fixed_nodes), [at(nodes) for nodes in picks]
    if any(not found for found in loaded):
        raise FallsApart('no material is left at a loaded face')
    joined = [label for label in held if all(label in found for found in loaded)]
    if not joined:
        raise FallsApart(f'it falls into {count} pieces and none joins every load to a support' if count > 1 else 'it does not reach a support')
    main = max(joined, key=lambda label: (int((labels == label).sum()), -label))
    others = [label for label in range(1, count + 1) if label != main]
    carrying = [label for label in others if any(label in found for found in loaded)]
    if carrying:
        raise FallsApart(f'{len(carrying)} pieces under a load are apart from the rest' if len(carrying) > 1 else 'a piece under a load is apart from the rest')
    lost = int((found & (labels != main)).sum())
    if lost > LOOSE_SHARE * found.sum():      # so much is no crumb: thin material that is left out may have joined it to the rest
        raise FallsApart(f'{lost / found.sum():.0%} of the material is apart from the rest')
    if info is not None:
        info.update({'loose_pieces': len(others), 'loose_cells': int(sum((labels == label).sum() for label in others)), 'added_cells': added, 'removed_cells': removed, 'cells': int((labels == main).sum()), 'found_cells': int(((labels == main) & found).sum())})
    return labels == main


def _skin(kept):
    """The outside of the cells: node grid indices, triangles facing outwards and, for every square of the skin, its axis, level and corners."""
    grid = np.pad(kept, 1)
    number, points, triangles, squares = {}, [], [], []

    def at(p):
        if p not in number:
            number[p] = len(points)
            points.append(p)
        return number[p]
    for axis in range(3):
        u, v = (axis + 1) % 3, (axis + 2) % 3
        for side, step in ((1, 1), (0, -1)):
            for cell in np.argwhere(grid & ~np.roll(grid, -step, axis=axis)):
                base = cell - 1
                ring = []
                for a, b in ((0, 0), (1, 0), (1, 1), (0, 1)):
                    p = [0, 0, 0]
                    p[axis], p[u], p[v] = int(base[axis]) + side, int(base[u]) + a, int(base[v]) + b
                    ring.append(at(tuple(p)))
                if side == 0:
                    ring.reverse()
                triangles += [(ring[0], ring[1], ring[2]), (ring[0], ring[2], ring[3])]
                squares.append((axis, int(base[axis]) + side, ring))
    return np.array(points, int), np.array(triangles, int), squares


def _volume(vertices, triangles):
    a, b, c = (vertices[triangles[:, k]] for k in range(3))
    return float(np.einsum('ij,ij->i', a, np.cross(b, c)).sum() / 6)


def crossings(vertices, triangles) -> int:
    """How many edges of a closed mesh pass through a triangle they do not belong to: 0 for a skin that does not cross itself."""
    from scipy.spatial import cKDTree
    a, b, c = (vertices[triangles[:, k]] for k in range(3))
    centre = (a + b + c) / 3
    reach = np.sqrt(max(((p - centre) ** 2).sum(axis=1).max() for p in (a, b, c)))
    edges = np.unique(np.sort(np.concatenate([triangles[:, [0, 1]], triangles[:, [1, 2]], triangles[:, [2, 0]]]), axis=1), axis=0)
    p, q = vertices[edges[:, 0]], vertices[edges[:, 1]]
    near = cKDTree(centre).query_ball_point((p + q) / 2, reach + np.linalg.norm(q - p, axis=1).max() / 2)
    e = np.repeat(np.arange(len(edges)), [len(n) for n in near])
    t = np.concatenate([np.asarray(n, int) for n in near])
    apart = ~(triangles[t][:, :, None] == edges[e][:, None, :]).any(axis=(1, 2))
    e, t = e[apart], t[apart]
    d, u, v = q[e] - p[e], b[t] - a[t], c[t] - a[t]
    h = np.cross(d, v)
    det = np.einsum('ij,ij->i', u, h)
    ok = np.abs(det) > 1e-12 * np.linalg.norm(d, axis=1) * np.linalg.norm(np.cross(u, v), axis=1)
    with np.errstate(divide='ignore', invalid='ignore'):
        s = p[e] - a[t]
        x = np.einsum('ij,ij->i', s, h) / det
        w = np.cross(s, u)
        y, z = np.einsum('ij,ij->i', d, w) / det, np.einsum('ij,ij->i', v, w) / det
    tiny = 1e-9
    x, y, z = (np.where(ok, part, 0.0) for part in (x, y, z))
    return int((ok & (x > tiny) & (y > tiny) & (x + y < 1 - tiny) & (z > tiny) & (z < 1 - tiny)).sum())


def kept_mesh(kept, origin, size, planes=(), smooth_passes=8, cells=None):
    """The kept cells as one closed mesh that shares its corners exactly, smoothed (Taubin). `planes`: (axis, grid level, coordinate, nodes or None):
    flat faces of the design space; the squares of the skin lying on them stay flat, on the coordinate itself. Smoothing rounds the steps and takes
    material off thin members, so the free skin is moved until the volume is that of `cells` cells again (the kept ones; without those added to close
    a pinch, so they add no material)."""
    points, triangles, squares = _skin(kept)
    vertices = np.asarray(origin, float) + points * np.asarray(size, float)
    pinned = np.zeros((len(points), 3), bool)
    nnx, nny = kept.shape[0] + 1, kept.shape[1] + 1
    target = vertices.copy()
    for axis, level, coordinate, nodes in planes:
        on = None if nodes is None else set(int(n) for n in nodes)
        for a, l, ring in squares:
            if a == axis and l == level and (on is None or all(int(p[0] + nnx * (p[1] + nny * p[2])) in on for p in points[ring])):
                pinned[ring, axis] = True
                target[ring, axis] = coordinate
    vertices = target
    wanted = _volume(vertices, triangles) * (cells / int(kept.sum()) if cells else 1.0)
    if not smooth_passes:
        return vertices, triangles
    from scipy.sparse import coo_matrix
    most = 0.25 * float(np.min(size))
    edges = np.concatenate([triangles[:, [0, 1]], triangles[:, [1, 2]], triangles[:, [2, 0]]])
    links = coo_matrix((np.ones(len(edges)), (edges[:, 0], edges[:, 1])), shape=(len(points),) * 2).tocsr()
    links = ((links + links.T) > 0).astype(float)
    count = np.asarray(links.sum(axis=1)).ravel()[:, None]
    for _ in range(smooth_passes):
        for factor in (0.5, -0.53):
            step = (links @ vertices / count - vertices) * factor
            step[pinned] = 0
            vertices = vertices + step
    for _ in range(6):
        gap = wanted - _volume(vertices, triangles)
        if abs(gap) < 1e-4 * wanted:
            break
        a, b, c = (vertices[triangles[:, k]] for k in range(3))
        normal = np.cross(b - a, c - a)
        away = np.zeros_like(vertices)
        for k in range(3):
            np.add.at(away, triangles[:, k], normal)
        length = np.linalg.norm(away, axis=1, keepdims=True)
        away = np.divide(away, length, out=np.zeros_like(away), where=length > 0)
        away[pinned] = 0
        gain = float(np.einsum('ij,ij->i', normal, away[triangles].mean(axis=1)).sum() / 2)      # volume won for each metre outwards
        if gain <= 0:
            break
        vertices = vertices + away * max(-most, min(most, gap / gain))
    return vertices, triangles
