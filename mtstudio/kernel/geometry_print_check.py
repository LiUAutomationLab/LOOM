"""Can a part be 3D printed as it stands: what overhangs, how much support it needs, how it sits on the bed, which walls are too thin.

A layer can lean out over the one below it up to an angle (45 degrees from the vertical is the usual limit for filament); past that it needs support.
Every point of the surface is classed by its exact normal against the build direction. The support is an estimate: each overhanging piece is dropped
straight down to the part or the bed below it. Short bridges print without support and this does not know them, so a flat ceiling always counts.
"""
from __future__ import annotations

import math

BED, FINE, OVERHANG = 0, 1, 2
CLASSES = [{'label': 'On the bed', 'color': '#2f7fbf'}, {'label': 'Prints as it is', 'color': '#b9c4c9'}, {'label': 'Needs support', 'color': '#d9453b'}]
LAYER = 5e-5      # a face within this of the lowest point lies on the bed (metres)
RAYS = 400       # overhanging triangles dropped one by one; what is left is scaled up from these


def _unit(vector):
    size = math.sqrt(sum(float(c) ** 2 for c in vector))
    if not size > 0:
        raise ValueError('The build direction has no length')
    return [float(c) / size for c in vector]


def _triangles(mesh):
    """(corners, unit normals, areas, flat) of the triangles that have an area; `flat`: the surface does not bend across the triangle."""
    import numpy as np
    p, t = np.asarray(mesh['positions'], float).reshape(-1, 3), np.asarray(mesh['indices'], int).reshape(-1, 3)
    corners = p[t]
    cross = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    size = np.linalg.norm(cross, axis=1)
    real = size > 1e-18
    n = np.asarray(mesh['normals'], float).reshape(-1, 3)[t]
    flat = ((n[:, 0] * n[:, 1]).sum(1) > 1 - 1e-9) & ((n[:, 0] * n[:, 2]).sum(1) > 1 - 1e-9)
    return corners[real], cross[real] / size[real][:, None], size[real] / 2, flat[real]


def _sorted_out(corners, normals, up, limit):
    """(which triangles need support, which lie on the bed, the height of the bed along up)."""
    heights, facing = corners @ up, normals @ up
    bed = float(heights.min())
    on_bed = (facing < -0.999) & (heights.max(1) <= bed + LAYER)
    return (facing < -math.sin(limit) - 1e-6) & ~on_bed, on_bed, bed


def print_check(shape, up=(0, 0, 1), *, limit_deg=45.0, minimum_wall=None, bed=None):
    """One body. `limit_deg`: how far from the vertical a wall may lean out; `minimum_wall` (metres) also measures the walls; `bed`: the printer's
    (x, y, height) in metres. Returns the numbers and a mesh with one class per node."""
    import numpy as np
    from mtstudio.kernel.geometry_part_colours import _first_hit, _intersector, thinnest_wall
    from mtstudio.kernel.geometry_surface_quality import analysis_mesh, size_of
    if not 0 < limit_deg < 90:
        raise ValueError('The overhang limit is an angle between 0 and 90 degrees')
    up, limit, size = np.array(_unit(up)), math.radians(limit_deg), size_of(shape)
    sag = max(size * 0.0025, 1e-6)
    mesh = analysis_mesh(shape, deflection=sag, angular=0.1)
    corners, normals, areas, flat = _triangles(mesh)
    over, on_bed, floor = _sorted_out(corners, normals, up, limit)
    below = areas * -(normals @ up)      # each piece's area seen from below
    need = np.nonzero(over)[0]
    volume, at, need_area = 0.0, None, float(below[need].sum())
    if len(need):
        finder, start = _intersector(shape), max(size * 1e-6, 1e-8)
        tried = need[np.argsort(-below[need])][:RAYS]
        at = [float(c) for c in corners[tried[0]].mean(0)]
        for i in tried:
            middle = corners[i].mean(0)
            height = float(middle @ up) - floor
            # the middle of a triangle on a round face lies a little inside the part: the way out of it is not the part below
            hit = _first_hit(finder, [float(c) for c in middle], [float(-c) for c in up], start * 3 if flat[i] else sag * 1.5, size * 2)
            volume += float(below[i]) * max(height if hit is None else min(height, hit), 0.0)
        volume *= need_area / float(below[tried].sum())
    heights = np.asarray(mesh['positions'], float).reshape(-1, 3) @ up
    facing = np.asarray(mesh['normals'], float).reshape(-1, 3) @ up
    mesh['values'] = [int(c) for c in np.where((facing < -0.999) & (heights <= floor + LAYER), BED, np.where(facing < -math.sin(limit) - 1e-6, OVERHANG, FINE))]
    report = {'mesh': mesh, 'support_area_m2': need_area, 'support_volume_m3': volume, 'bed_contact_m2': float(areas[on_bed].sum()), 'height_m': float(heights.max()) - floor,
              'at_m': at, 'up': [float(c) for c in up], 'better_up': _better(corners, normals, areas, limit, need_area)}
    if bed:
        report['fits'] = _fits(corners.reshape(-1, 3), up, bed)
    if minimum_wall:
        walls = thinnest_wall(shape, minimum_wall)
        report.update(min_wall_m=walls['min_wall_m'], min_wall_at_m=walls['at_m'], thin_points=walls['thin'])
    return report


def _better(corners, normals, areas, limit, now):
    """A way to stand the part on one of its flat faces that needs half the support or less, or None."""
    import numpy as np
    if now <= 0:
        return None
    sides = {}
    for key, area in zip(map(tuple, np.round(normals, 3) + 0.0), areas):      # the directions its faces look: each may be the side to stand on
        sides[key] = sides.get(key, 0.0) + float(area)
    least, best = now * 0.5, None
    for down, _ in sorted(sides.items(), key=lambda item: -item[1])[:14]:
        way = np.array(_unit([-c for c in down]))
        over, on_bed, _ = _sorted_out(corners, normals, way, limit)
        if float(areas[on_bed].sum()) < float(areas.sum()) * 0.02:      # a face high up, or a sliver of one: nothing to stand on
            continue
        need = float((areas[over] * -(normals[over] @ way)).sum())
        if need <= least and (best is None or need < least):
            least, best = need, {'up': [round(float(c), 4) + 0.0 for c in way], 'support_area_m2': need}
    return best


def _fits(points, up, bed):
    """Does the part fit a printer of this size, turned about the build direction in steps of 5 degrees?"""
    import numpy as np
    from mtstudio.kernel.geometry_section_properties import plane_axes
    u, v, _ = plane_axes([float(c) for c in up])
    heights = points @ up
    if heights.max() - heights.min() > bed[2] + 1e-9:
        return False
    flat = np.stack([points @ np.array(u), points @ np.array(v)], 1)
    for step in range(36):
        a = math.radians(step * 5)
        x, y = flat @ np.array([math.cos(a), math.sin(a)]), flat @ np.array([-math.sin(a), math.cos(a)])
        if x.max() - x.min() <= bed[0] + 1e-9 and y.max() - y.min() <= bed[1] + 1e-9:
            return True
    return False
