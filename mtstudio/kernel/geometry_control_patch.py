"""Surfaces by control points (surfacing gap 16), as class-A tools (Alias, ICEM, Rhino) work: a patch drawn by its grid of control points at a
chosen degree, a surface rebuilt to a chosen degree and number of points, and two patches that meet along an edge merged into one.

Every result is a B-spline surface on clamped, evenly spaced knots, so its control points are the ones written (the patch) or the fewest that
hold the shape (rebuild, merge). Rebuild and merge fit those points by least squares to a fine grid of the input's own points and give the
largest distance between the two (the deviation), so the cost of a cleaner surface is known."""
from __future__ import annotations

import numpy as np

from mtstudio.kernel.geometry_surface_recipes import kind, make, recipe_of, shape


# ---------------------------------------------------------------- B-spline numbers
def clamped_knots(count, degree):
    """Clamped, evenly spaced knots for `count` control points: (distinct knots, multiplicities)."""
    spans = count - degree
    knots = [i / spans for i in range(spans + 1)]
    mults = [degree + 1] + [1] * (spans - 1) + [degree + 1]
    return knots, mults


def basis(count, degree, params):
    """The B-spline basis on clamped, even knots: one row per parameter (0..1), one column per control point (Cox-de Boor)."""
    knots, mults = clamped_knots(count, degree)
    flat = np.repeat(knots, mults)
    params = np.clip(np.asarray(params, float), 0.0, 1.0)
    rows = np.zeros((len(params), len(flat) - 1))
    for i in range(len(flat) - 1):
        inside = (flat[i] <= params) & (params < flat[i + 1])
        rows[:, i] = inside
    last = np.nonzero(flat[:-1] < flat[1:])[0][-1]
    rows[params >= 1.0, :] = 0.0
    rows[params >= 1.0, last] = 1.0          # the end of the last span belongs to it
    for p in range(1, degree + 1):
        nxt = np.zeros((len(params), len(flat) - 1 - p))
        for i in range(len(flat) - 1 - p):
            left = flat[i + p] - flat[i]
            right = flat[i + p + 1] - flat[i + 1]
            term = np.zeros(len(params))
            if left > 0:
                term += (params - flat[i]) / left * rows[:, i]
            if right > 0:
                term += (flat[i + p + 1] - params) / right * rows[:, i + 1]
            nxt[:, i] = term
        rows = nxt
    return rows


def bspline_face(poles, degree_u, degree_v):
    """A face of the B-spline surface with this grid of control points (rows along u) on clamped, even knots."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.Geom import Geom_BSplineSurface
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_surface_recipes import arrays
    Array1_double, Array1_int, _, Array2_gp_Pnt = arrays()
    poles = np.asarray(poles, float)
    nu, nv = poles.shape[:2]
    grid = Array2_gp_Pnt(1, nu, 1, nv)
    for i in range(nu):
        for j in range(nv):
            grid.SetValue(i + 1, j + 1, gp_Pnt(*map(float, poles[i, j])))

    def knot_arrays(count, degree):
        knots, mults = clamped_knots(count, degree)
        k, m = Array1_double(1, len(knots)), Array1_int(1, len(mults))
        for i, (a, b) in enumerate(zip(knots, mults)):
            k.SetValue(i + 1, a)
            m.SetValue(i + 1, b)
        return k, m
    ku, mu = knot_arrays(nu, degree_u)
    kv, mv = knot_arrays(nv, degree_v)
    surface = Geom_BSplineSurface(grid, ku, kv, mu, mv, degree_u, degree_v)
    maker = BRepBuilderAPI_MakeFace(surface, 1e-7)
    if not maker.IsDone():
        raise ValueError('The control-point surface could not be made into a face')
    return maker.Face()


def _degree(count, degree, name):
    if count < 2:
        raise ValueError(f'A control-point surface needs at least two points {name}')
    return max(1, min(int(degree), count - 1))      # a degree above the points less one is lowered to it


# ---------------------------------------------------------------- the patch
@kind('control patch')
def _patch(r):
    points, columns = np.asarray(r['points'], float), int(r['columns'])
    grid = points.reshape(len(points) // columns, columns, 3)
    return bspline_face(grid, _degree(grid.shape[0], r['degrees'][0], 'down the rows'), _degree(columns, r['degrees'][1], 'along a row'))


def op_control_patch(raw):
    from mtstudio.kernel.geometry_kernel import _num, _point
    columns = int(round(_num(raw.get('columns', 4), 'columns')))
    points = [list(_point(p, 'points')) for p in raw.get('points') or []]
    if columns < 2 or len(points) < 4 or len(points) % columns:
        raise ValueError(f'A control-point surface needs rows of {columns} points each, at least two rows: {len(points)} points do not make that')
    degrees = [int(round(_num(raw.get(key, 3), key))) for key in ('degreeU', 'degreeV')]
    if min(degrees) < 1 or max(degrees) > 7:
        raise ValueError('degreeU and degreeV are 1 (flat between the points) to 7')
    return {'surface': make({'kind': 'control patch', 'points': points, 'columns': columns, 'degrees': degrees}, 'B-spline surface by control points')}


# ---------------------------------------------------------------- rebuild and merge: a least-squares fit on even knots
def _grid_of(face, nu, nv):
    """The face's surface at an nu x nv grid of its parameter box (rows along u)."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepTools import BRepTools
    u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
    surface = BRep_Tool.Surface_s(face)      # with the face's placement applied
    out = np.empty((nu, nv, 3))
    for i, u in enumerate(np.linspace(u0, u1, nu)):
        for j, v in enumerate(np.linspace(v0, v1, nv)):
            p = surface.Value(u, v)
            out[i, j] = (p.X(), p.Y(), p.Z())
    return out


def _params(grid, axis):
    """Parameters 0..1 down one direction of a grid of points, by the mean distance between neighbours (chord length)."""
    steps = np.linalg.norm(np.diff(grid, axis=axis), axis=2).mean(axis=1 - axis)
    total = np.concatenate([[0.0], np.cumsum(steps)])
    return total / total[-1] if total[-1] > 0 else np.linspace(0, 1, len(total))


def fit_grid(grid, counts, degrees, even=False):
    """Control points (counts[0] x counts[1]) of the B-spline that comes closest to a grid of points, ends held, and the largest distance.
    even: the grid was taken at even steps of its surface's own parameters, so those are kept (a surface rebuilt to its own structure comes
    back exactly); otherwise the parameters follow the distances between the points."""
    nu, nv = counts
    du, dv = _degree(nu, degrees[0], 'one way'), _degree(nv, degrees[1], 'the other way')
    tu, tv = (np.linspace(0, 1, grid.shape[0]), np.linspace(0, 1, grid.shape[1])) if even else (_params(grid, 0), _params(grid, 1))
    bu, bv = basis(nu, du, tu), basis(nv, dv, tv)
    poles = np.empty((nu, nv, 3))
    for k in range(3):      # (Bu P Bv^T) ~ grid: two least-squares solves
        middle = np.linalg.lstsq(bu, grid[:, :, k], rcond=None)[0]
        poles[:, :, k] = np.linalg.lstsq(bv, middle.T, rcond=None)[0].T
    for k in range(3):      # the corners stay where they were
        poles[0, 0, k], poles[0, -1, k], poles[-1, 0, k], poles[-1, -1, k] = grid[0, 0, k], grid[0, -1, k], grid[-1, 0, k], grid[-1, -1, k]
    fitted = np.einsum('ia,abk,jb->ijk', bu, poles, bv)
    return poles, (du, dv), float(np.linalg.norm(fitted - grid, axis=2).max())


def _first_face(recipe, what):
    from mtstudio.kernel.geometry_surface_recipes import faces
    found = faces(shape(recipe))
    if len(found) != 1:
        raise ValueError(f'{what} works on a surface of one face; this one has {len(found)}')
    return found[0]


@kind('rebuilt')
def _rebuilt(r):
    face = _first_face(r['surface'], 'Rebuild')
    nu, nv = r['counts']
    poles, degrees, _ = fit_grid(_grid_of(face, max(4 * nu, 24), max(4 * nv, 24)), (nu, nv), r['degrees'], even=True)
    return bspline_face(poles, *degrees)


def op_rebuild_surface(raw):
    from mtstudio.kernel.geometry_kernel import _num
    recipe = recipe_of(raw['surface'], 'Rebuild')
    counts = [int(round(_num(raw.get(key, 6), key))) for key in ('pointsU', 'pointsV')]
    degrees = [int(round(_num(raw.get(key, 3), key))) for key in ('degreeU', 'degreeV')]
    if min(counts) < 2 or max(counts) > 60:
        raise ValueError('pointsU and pointsV are 2 to 60 control points')
    if min(degrees) < 1 or max(degrees) > 7:
        raise ValueError('degreeU and degreeV are 1 to 7')
    face = _first_face(recipe, 'Rebuild')
    _, _, deviation = fit_grid(_grid_of(face, max(4 * counts[0], 24), max(4 * counts[1], 24)), counts, degrees, even=True)
    value = make({'kind': 'rebuilt', 'surface': recipe, 'counts': counts, 'degrees': degrees}, 'rebuilt B-spline surface')
    return {'surface': value, 'deviation': deviation}


def _sides(face, samples=9):
    """The four boundaries of a face's parameter box, as points: {'u0', 'u1', 'v0', 'v1'}, each running the same way as its parameter."""
    grid = _grid_of(face, samples, samples)
    return {'u0': grid[0, :], 'u1': grid[-1, :], 'v0': grid[:, 0], 'v1': grid[:, -1]}


def _oriented(grid, side, flip):
    """The grid turned so its rows run away from `side` toward the opposite one... or toward it (flip): rows along the shared edge."""
    if side in ('v0', 'v1'):
        grid = np.transpose(grid, (1, 0, 2))      # rows now run along u
        side = 'u0' if side == 'v0' else 'u1'
    if flip:
        grid = grid[:, ::-1]
    return grid if side == 'u1' else grid[::-1]       # the shared edge is the last row


def _meeting(a, b, tolerance):
    """Which side of a meets which side of b, and whether b's runs the other way; or an error."""
    best = None
    for sa, pa in _sides(a).items():
        for sb, pb in _sides(b).items():
            for flip in (False, True):
                gap = float(np.linalg.norm(pa - (pb[::-1] if flip else pb), axis=1).max())
                if best is None or gap < best[0]:
                    best = (gap, sa, sb, flip)
    if best[0] > tolerance:
        raise ValueError(f'The two surfaces do not share an edge: their nearest edges are {best[0] * 1000:.3g} mm apart (tolerance {tolerance * 1000:.3g} mm)')
    return best[1:]


def merged_grid(a, b, tolerance, samples=33):
    """One grid of points across both faces, the shared edge once, rows along it."""
    side_a, side_b, flip = _meeting(a, b, tolerance)
    ga = _oriented(_grid_of(a, samples, samples), side_a, False)
    gb = _oriented(_grid_of(b, samples, samples), side_b, flip)[::-1]       # b runs away from the shared edge
    if float(np.linalg.norm(ga[-1] - gb[0], axis=1).max()) > tolerance:     # the two shared rows run opposite ways
        gb = gb[:, ::-1]
    return np.concatenate([ga, gb[1:]], axis=0)


@kind('merged')
def _merged(r):
    a, b = _first_face(r['first'], 'Merge'), _first_face(r['second'], 'Merge')
    poles, degrees, _ = fit_grid(merged_grid(a, b, r['tolerance']), r['counts'], [r['degree']] * 2)
    return bspline_face(poles, *degrees)


def op_merge_surfaces(raw):
    from mtstudio.kernel.geometry_kernel import _num
    first, second = recipe_of(raw['first'], 'Merge'), recipe_of(raw['second'], 'Merge')
    degree = int(round(_num(raw.get('degree', 3), 'degree')))
    tolerance = _num(raw.get('tolerance') or 1e-4, 'tolerance', positive=True)
    a, b = _first_face(first, 'Merge'), _first_face(second, 'Merge')
    grid = merged_grid(a, b, tolerance)
    across = int(round(_num(raw.get('points') or 0, 'points'))) or 12
    counts = [max(degree + 1, min(60, across)), max(degree + 1, 8)]
    _, _, deviation = fit_grid(grid, counts, [degree, degree])
    value = make({'kind': 'merged', 'first': first, 'second': second, 'tolerance': tolerance, 'counts': counts, 'degree': degree}, 'merged B-spline surface')
    return {'surface': value, 'deviation': deviation}
