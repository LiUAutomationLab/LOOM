"""Curves and surfaces from points: faired curves (FairCurve: the shape a thin batten takes between two ends), smooth curves fitted to
points (GeomAPI_PointsToBSpline), curves joined into one B-spline (GeomConvert_CompCurveToBSplineCurve), and surfaces fitted to a cloud of
measured points (GeomPlate: a thin plate pulled through every point), from a list or a point-cloud file in the model library."""
from __future__ import annotations

import hashlib
import math

from mtstudio.kernel.geometry_surface_recipes import (bspline_of_edge, bspline_recipe, curve_edges, curve_recipe, curve_value,
                                                     kind, make, points_of)

CLOUD_LIMIT = 400          # points a plate is pulled through; a bigger cloud is thinned evenly first
CLOUD_SUFFIXES = ('.xyz', '.csv', '.txt', '.pts', '.asc', '.ply')
CLOUD_FILTERS = ('none', 'outliers')


def _edge(curve):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
    return BRepBuilderAPI_MakeEdge(curve).Edge()


# ---------------------------------------------------------------- fit a curve
def op_fit_curve(raw):
    from mtstudio.kernel.geometry_kernel import _num
    from mtstudio.kernel.geometry_surface_recipes import fitted_curve
    points = points_of(raw['points'], 'points', least=2)
    tolerance = _num(raw.get('tolerance') or 1e-5, 'tolerance', positive=True)
    curve = fitted_curve(points, False, tolerance)
    return {'curve': curve_value(_edge(curve), bspline_recipe(curve), 'fitted B-spline'), 'deviation': _deviation(curve, points)}


def _deviation(curve, points):
    from OCP.GeomAPI import GeomAPI_ProjectPointOnCurve
    from OCP.gp import gp_Pnt
    return max(GeomAPI_ProjectPointOnCurve(gp_Pnt(*p), curve).LowerDistance() for p in points)


# ---------------------------------------------------------------- faired curve
FAIR_KINDS = ('minimal', 'batten')


def faired(start, end, normal, start_angle, end_angle, height, style, slope=0.0):
    """A faired curve from start to end in the plane through start with the given normal: the bent shape of a batten of that height (thickness)
    that leaves its ends at the given angles to the chord. 'minimal' keeps the change of curvature as small as it can (FairCurve_MinimalVariation),
    'batten' the bending energy (FairCurve_Batten)."""
    from OCP.FairCurve import FairCurve_AnalysisCode, FairCurve_Batten, FairCurve_MinimalVariation
    from OCP.GeomAPI import GeomAPI
    from OCP.GeomConvert import GeomConvert
    from OCP.gp import gp_Ax3, gp_Dir, gp_Pln, gp_Pnt, gp_Pnt2d
    n = gp_Dir(*normal)
    chord = [b - a for a, b in zip(start, end)]
    along = sum(c * k for c, k in zip(chord, normal))
    chord = [c - along * k for c, k in zip(chord, normal)]          # the end moved into the plane of the start
    length = math.sqrt(sum(c * c for c in chord))
    if length < 1e-9:
        raise ValueError('The two ends coincide (seen along the plane normal)')
    frame = gp_Ax3(gp_Pnt(*start), n, gp_Dir(*[c / length for c in chord]))
    p1, p2 = gp_Pnt2d(0.0, 0.0), gp_Pnt2d(length, 0.0)
    maker = (FairCurve_MinimalVariation if style == 'minimal' else FairCurve_Batten)(p1, p2, height, slope)
    maker.SetConstraintOrder1(1)
    maker.SetConstraintOrder2(1)
    maker.SetAngle1(start_angle)
    maker.SetAngle2(end_angle)
    maker.SetFreeSliding(False)
    if not maker.Compute(FairCurve_AnalysisCode.FairCurve_OK, 200, 1e-6):
        raise ValueError('No faired curve fits between those ends at those angles: try smaller angles')
    curve3d = GeomAPI.To3d_s(maker.Curve(), gp_Pln(frame))
    return GeomConvert.CurveToBSplineCurve_s(curve3d)


def op_faired_curve(raw):
    from mtstudio.kernel.geometry_kernel import _num, _point, _unit
    start, end = list(_point(raw['startPoint'], 'startPoint')), list(_point(raw['endPoint'], 'endPoint'))
    normal = list(_unit(raw['plane']['normal'], 'Faired curve'))
    style = str(raw.get('style') or 'minimal').strip().lower()
    if style not in FAIR_KINDS:
        raise ValueError(f"style must be one of: {', '.join(FAIR_KINDS)}")
    height = _num(raw.get('height') or 0.001, 'height', positive=True)
    curve = faired(start, end, normal, _num(raw.get('startAngle', 0) or 0, 'startAngle'), _num(raw.get('endAngle', 0) or 0, 'endAngle'), height, style)
    return {'curve': curve_value(_edge(curve), bspline_recipe(curve), 'faired curve')}


# ---------------------------------------------------------------- join curves
def joined(recipes, tolerance=1e-6):
    """One B-spline through curves that meet end to end, in the order given (each turned to start where the one before ends)."""
    from OCP.GeomConvert import GeomConvert_CompCurveToBSplineCurve
    pieces = [bspline_of_edge(edge) for recipe in recipes for edge in curve_edges(recipe)]
    if not pieces:
        raise ValueError('Nothing to join')

    def ends(c):
        a, b = c.StartPoint(), c.EndPoint()
        return [a.X(), a.Y(), a.Z()], [b.X(), b.Y(), b.Z()]
    if len(pieces) > 1:          # the first curve runs towards the second
        a0, a1 = ends(pieces[0])
        b0, b1 = ends(pieces[1])
        if min(math.dist(a0, b0), math.dist(a0, b1)) < min(math.dist(a1, b0), math.dist(a1, b1)):
            pieces[0] = pieces[0].Reversed()
    joiner = GeomConvert_CompCurveToBSplineCurve(pieces[0])
    for number, piece in enumerate(pieces[1:], start=2):
        tail = ends(joiner.BSplineCurve())[1]
        first, last = ends(piece)
        if math.dist(tail, last) < math.dist(tail, first):
            piece = piece.Reversed()
            first = last
        if math.dist(tail, first) > max(tolerance, 1e-7) * 10:
            raise ValueError(f'Curve {number} does not start where the one before it ends (a gap of {math.dist(tail, first) * 1000:.3f} mm)')
        if not joiner.Add(piece, max(tolerance, 1e-7) * 10, True):
            raise ValueError(f'Curve {number} could not be joined on')
    return joiner.BSplineCurve()


def op_join_curves(raw):
    curves = raw.get('curves') or []
    if len(curves) < 2:
        raise ValueError('Join needs at least two curves')
    curve = joined([curve_recipe(c, f'curves[{i}]') for i, c in enumerate(curves)])
    return {'curve': curve_value(_edge(curve), bspline_recipe(curve), 'joined B-spline')}


# ---------------------------------------------------------------- point clouds
def _thinned(points, limit=CLOUD_LIMIT):
    if len(points) <= limit:
        return points
    step = len(points) / limit
    return [points[int(i * step)] for i in range(limit)]


def cloud_face(points, tolerance=1e-5):
    """A smooth face through a cloud of measured points: a thin plate on the cloud's best-fit plane pulled through each point
    (GeomPlate_BuildPlateSurface with point constraints), approximated as a B-spline and bounded by the box the points cover on that plane."""
    import numpy
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.Geom import Geom_Plane
    from OCP.GeomAbs import GeomAbs_C1
    from OCP.GeomPlate import GeomPlate_BuildPlateSurface, GeomPlate_MakeApprox, GeomPlate_PointConstraint
    from OCP.gp import gp_Ax3, gp_Dir, gp_Pnt
    if len(points) < 4:
        raise ValueError('A surface needs at least four points of the cloud')
    rows = numpy.asarray(points, dtype=float)
    centre = rows.mean(axis=0)
    _, spread, axes = numpy.linalg.svd(rows - centre, full_matrices=False)
    if spread[1] < 1e-9 * max(1.0, spread[0]):
        raise ValueError('The points lie on a line: they do not span a surface')
    x_axis, normal = axes[0], axes[2]
    if normal[2] < 0 or (abs(normal[2]) < 1e-12 and normal[1] < 0):
        normal = -normal          # the same cloud always gets the same side up
    plane = Geom_Plane(gp_Ax3(gp_Pnt(*centre), gp_Dir(*normal), gp_Dir(*x_axis)))
    y_axis = numpy.cross(normal, x_axis)
    u = (rows - centre) @ x_axis
    v = (rows - centre) @ y_axis
    plate = GeomPlate_BuildPlateSurface(3, 10, 3, 1e-5, tolerance)
    plate.LoadInitSurface(plane)
    for p in _thinned(points):
        plate.Add(GeomPlate_PointConstraint(gp_Pnt(*p), 0))
    plate.Perform()
    if not plate.IsDone():
        raise ValueError('No surface could be fitted through the cloud')
    approx = GeomPlate_MakeApprox(plate.Surface(), tolerance, 30, 8, tolerance * 10, 0, GeomAbs_C1)
    maker = BRepBuilderAPI_MakeFace(approx.Surface(), float(u.min()), float(u.max()), float(v.min()), float(v.max()), 1e-7)
    if not maker.IsDone():
        raise ValueError('The fitted surface could not be bounded')
    return maker.Face()


@kind('cloud')
def _cloud(r):
    return cloud_face([list(p) for p in r['points']], r.get('tolerance', 1e-5))


@kind('cloud_file')
def _cloud_file(r):
    return cloud_face(cloud_points(r), r.get('tolerance', 1e-5))


def cloud_points(r, points=None, colours=None):
    """The points of a cloud-file recipe: read, then thinned to maxPoints, filtered and moved as the recipe says."""
    import numpy as np
    from mtstudio.kernel.geometry_mesh_import import placed_points
    if points is None:
        points = read_cloud(library_cloud(r['path']), r.get('unit', 'm'))
    if r.get('filter') == 'outliers':      # statistical outlier removal: a point whose 8 nearest neighbours are, on average, more than three
        rows = np.array(points)            # standard deviations further off than the cloud's usual spacing is dropped
        k = min(8, len(rows) - 1)
        means = np.empty(len(rows))
        for start in range(0, len(rows), 512):      # in blocks, so a large cloud does not need an n x n table at once
            block = rows[start:start + 512]
            far = np.sqrt(((block[:, None, :] - rows[None, :, :]) ** 2).sum(axis=2))
            means[start:start + 512] = np.sort(far, axis=1)[:, 1:k + 1].mean(axis=1)
        limit = means.mean() + 3 * means.std()
        points = [p for p, m in zip(points, means) if m <= limit]
        if colours is not None:
            colours[:] = [c for c, m in zip(colours, means) if m <= limit]
    limit = int(r.get('max') or 0)
    if limit and len(points) > limit:      # every k-th point, evenly through the file
        if colours is not None:
            colours[:] = [colours[i * len(points) // limit] for i in range(limit)]
        points = [points[i * len(points) // limit] for i in range(limit)]
    if r.get('place', 'file') != 'file':
        points = placed_points(points, 'm', 'Z', r['place'])
    if len(points) < 4:
        raise ValueError('Fewer than four points are left of the cloud')
    return points


def cloud_deviation(face, points):
    """The largest distance from a point of the cloud to the fitted face."""
    from mtstudio.kernel.geometry_surface_recipes import distance, vertex
    return max(distance(face, vertex(p)) for p in points)


@kind('grid')
def _grid(r):
    """A surface through every point of a grid (rows of `columns` points): a cubic B-spline interpolation, GeomAPI_PointsToBSplineSurface."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.GeomAPI import GeomAPI_PointsToBSplineSurface
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.occ_compat import array2_pnt
    points, columns = r['points'], int(r['columns'])
    rows = len(points) // columns
    array = array2_pnt(1, rows, 1, columns)
    for i in range(rows):
        for j in range(columns):
            array.SetValue(i + 1, j + 1, gp_Pnt(*points[i * columns + j]))
    fitted = GeomAPI_PointsToBSplineSurface()
    fitted.Interpolate(array)
    if not fitted.IsDone():
        raise ValueError('No surface could be interpolated through the grid')
    maker = BRepBuilderAPI_MakeFace(fitted.Surface(), 1e-7)
    if not maker.IsDone():
        raise ValueError('The grid surface could not be bounded')
    return maker.Face()


def op_grid_surface(raw):
    from mtstudio.kernel.geometry_kernel import _num
    columns = int(_num(raw['columns'], 'columns', positive=True))
    points = points_of(raw['points'], 'points', least=4)
    if columns < 2 or len(points) % columns or len(points) // columns < 2:
        raise ValueError(f'A grid surface needs rows of {columns} points each, at least two rows and two columns: {len(points)} points do not make that')
    return {'surface': make({'kind': 'grid', 'points': points, 'columns': columns}, 'surface through a grid of points')}


def op_point_cloud_surface(raw):
    from mtstudio.kernel.geometry_kernel import _num
    points = points_of(raw['points'], 'points', least=4)
    tolerance = _num(raw.get('tolerance') or 1e-5, 'tolerance', positive=True)
    surface = make({'kind': 'cloud', 'points': points, 'tolerance': tolerance}, 'surface fitted to points')
    return {'surface': surface}


def library_cloud(relative):
    from mtstudio.kernel.geometry_mesh_import import library_file
    return library_file(relative, CLOUD_SUFFIXES, 'point cloud')


def read_cloud(path, unit='m', colours=None):
    """The points of a cloud file: one point per line, x y z separated by spaces, commas, semicolons or tabs; lines that do not start with three
    numbers (a header, a comment) are skipped; any columns after the third (colour, intensity) are ignored."""
    import re
    from mtstudio.kernel.geometry_mesh_import import UNITS, read_ply
    scale = UNITS.get(unit, 1.0)
    if path.suffix.lower() == '.ply':      # a PLY cloud: its vertices (any faces are ignored)
        points = [[c * scale for c in p] for p in read_ply(path, faces_needed=False, colours=colours)[0]]
        if len(points) < 4:
            raise ValueError(f'The point cloud {path.name} has fewer than four points')
        return points
    points = []
    for line in path.read_text(encoding='utf-8', errors='replace').splitlines():
        fields = [f for f in re.split(r'[\s,;]+', line.strip()) if f]
        if len(fields) < 3:
            continue
        try:
            x, y, z = (float(f) * scale for f in fields[:3])
        except ValueError:
            continue
        if all(math.isfinite(c) for c in (x, y, z)):
            points.append([x, y, z])
            if colours is not None:
                try:
                    rgb = [float(n) for n in fields[-3:]] if len(fields) >= 6 else None
                except ValueError:
                    rgb = None
                colours.append(rgb if rgb and all(math.isfinite(n) for n in rgb) else None)
    if len(points) < 4:
        raise ValueError(f'The point cloud {path.name} has fewer than four points')
    return points


def op_insert_point_cloud(raw):
    from mtstudio.kernel.geometry_kernel import _num
    path = str(raw['path'])
    file = library_cloud(path)
    from mtstudio.kernel.geometry_mesh_import import UNITS
    unit = str(raw.get('unit') or 'm').strip().lower()
    if unit not in UNITS:
        raise ValueError('unit must be m, mm, cm, in or ft')
    tolerance = _num(raw.get('tolerance') or 1e-5, 'tolerance', positive=True)
    recipe = {'kind': 'cloud_file', 'path': path, 'sha': hashlib.sha256(file.read_bytes()).hexdigest()[:16], 'unit': unit, 'tolerance': tolerance}
    limit = raw.get('maxPoints') or 0
    if type(limit) is not int or limit < 0:
        raise ValueError('maxPoints is a whole number (0 keeps every point)')
    if limit:
        recipe['max'] = limit
    filtering = str(raw.get('filter') or 'none').strip().lower()
    if filtering not in CLOUD_FILTERS:
        raise ValueError('filter is none or outliers')
    if filtering != 'none':
        recipe['filter'] = filtering
    place = str(raw.get('origin') or 'file').strip().lower().replace('center', 'centre')
    if place not in ('file', 'centre', 'base'):
        raise ValueError('origin is file, centre or base')
    if place != 'file':
        recipe['place'] = place
    from mtstudio.kernel.ops.make import colour_hex
    mode = str(raw.get('colourBy') or 'single')
    rgb = [] if mode == 'file' else None
    original = read_cloud(file, unit, colours=rgb)
    surface = make(recipe, 'surface fitted to a point cloud')
    size = _num(raw.get('pointSize', 0), 'pointSize', nonnegative=True)
    if size:
        points = cloud_points(recipe, original, rgb)
        low, high = raw.get('heightMin', 0), raw.get('heightMax', 0)
        if mode == 'height' and low > high:
            raise ValueError('Minimum colour height must be below the maximum')
        surface['cloudDisplay'] = {'points': points, 'size': size, 'mode': mode, 'colours': rgb,
            'low': colour_hex(raw.get('pointColour') or '#0088ff'), 'high': colour_hex(raw.get('highColour') or '#ff8800'),
            'min': low, 'max': high}
    return {'surface': surface, 'count': len(original)}
