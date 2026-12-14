"""Independent measurements on the two tessellated bodies in Compare bodies."""
import numpy as np


def _indexed(mesh):
    pts = np.asarray(mesh['positions'], dtype=float).reshape(-1, 3)
    points, inverse = np.unique(pts, axis=0, return_inverse=True)
    return points, inverse.reshape(-1)[np.asarray(mesh['indices'], dtype=int).reshape(-1, 3)]


def compare_meshes(before, after):
    a, b = _indexed(before), _indexed(after)
    rows = []
    try:
        import shapely
        def footprint(points, indices):
            triangles = shapely.polygons(points[indices, :2])
            return shapely.union_all(triangles[shapely.area(triangles) > 0])
        area = footprint(*a).intersection(footprint(*b)).area
        rows.append(['Shared XY footprint', area, 'm2'])
    except ImportError:
        rows.append(['Shared XY footprint', 'Requires Shapely', ''])
    try:
        from scipy.spatial import cKDTree
        separation = cKDTree(a[0]).query(b[0])[0].min()
        rows.append(['Closest pair of mesh vertices', float(separation), 'm'])
    except ImportError:
        rows.append(['Closest pair of mesh vertices', 'Requires SciPy', ''])
    try:
        from manifold3d import Manifold, Mesh64, Error
        def solid(points, indices):
            mesh = Mesh64(np.ascontiguousarray(points), np.ascontiguousarray(indices, dtype=np.uint64))
            mesh.merge()
            return Manifold(mesh)
        first, second = solid(*a), solid(*b)
        common = first ^ second
        if all(item.status() == Error.NoError for item in (first, second, common)):
            rows.append(['Shared mesh volume', common.volume(), 'm3'])
        else:
            rows.append(['Shared mesh volume', 'Requires two closed oriented meshes', ''])
    except ImportError:
        rows.append(['Shared mesh volume', 'Requires manifold3d', ''])
    return rows
