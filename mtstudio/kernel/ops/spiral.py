"""Spiral (Geometry.Curves.Spiral): a curve winding round a centre from a start radius to an end radius over a number of turns, flat on a plane
or rising along its normal by `height` (a conical spiral), anticlockwise or clockwise seen from the normal side. As the spiral of other CAD
programs: a clock spring, a scroll, a spiral groove or a cam track. One exact B-spline through points every 10 degrees."""
from __future__ import annotations

import math


def _frame(plane):
    import numpy as np
    origin = np.asarray(plane.get('origin') or [0, 0, 0], float)
    normal = np.asarray(plane.get('normal') or [0, 0, 1], float)
    normal /= np.linalg.norm(normal)
    ref = np.array([1.0, 0, 0]) if abs(normal[0]) < 0.9 else np.array([0, 1.0, 0])
    x = ref - normal * np.dot(ref, normal)
    x /= np.linalg.norm(x)
    return origin, x, np.cross(normal, x), normal


def spiral_points(plane, start_radius, end_radius, turns, height=0.0, hand='anticlockwise', step_degrees=10.0):
    origin, x, y, z = _frame(plane)
    count = max(8, int(math.ceil(turns * 360.0 / step_degrees)))
    sign = 1.0 if hand == 'anticlockwise' else -1.0
    points = []
    for k in range(count + 1):
        t = k / count
        angle = sign * 2 * math.pi * turns * t
        r = start_radius + (end_radius - start_radius) * t
        p = origin + x * (r * math.cos(angle)) + y * (r * math.sin(angle)) + z * (height * t)
        points.append(tuple(float(c) for c in p))
    return points


def op_spiral(raw):
    from OCP.BRep import BRep_Tool
    from mtstudio.kernel.geometry_kernel import _num
    from mtstudio.kernel.geometry_surface_recipes import bspline_recipe, curve_value, spline_edge
    from OCP.GeomConvert import GeomConvert
    plane = raw.get('plane') if isinstance(raw.get('plane'), dict) else {}
    if isinstance(raw.get('centre'), dict) and not plane:
        from mtstudio.kernel.geometry_kernel import _point
        plane = {'origin': list(_point(raw['centre'], 'centre')), 'normal': [0, 0, 1]}
    start = _num(raw.get('startRadius', 0.0), 'startRadius', nonnegative=True)
    end = _num(raw['endRadius'], 'endRadius', positive=True)
    turns = _num(raw.get('turns', 3), 'turns', positive=True)
    height = _num(raw.get('height', 0.0), 'height')
    hand = str(raw.get('hand') or 'anticlockwise').strip().lower()
    if hand not in ('anticlockwise', 'clockwise'):
        raise ValueError('hand is anticlockwise or clockwise')
    if abs(end - start) < 1e-9 and abs(height) < 1e-9:
        raise ValueError('A spiral needs different start and end radii (or a height); with equal radii and no height it is a circle')
    edge = spline_edge(spiral_points(plane or {}, start, end, turns, height, hand))
    first, last = BRep_Tool.Range_s(edge)
    curve = GeomConvert.CurveToBSplineCurve_s(BRep_Tool.Curve_s(edge, first, last))
    return {'curve': curve_value(edge, bspline_recipe(curve), 'spiral')}


KERNEL_OPS = {
    'spiral': ({'plane': 'Plane', 'centre': 'Point', 'startRadius': 'Length', 'endRadius': 'Length', 'turns': 'Real', 'height': 'Length', 'hand': 'String'},
               {'curve': 'Curve'}, {key: 'inputs.' + key for key in ('plane', 'centre', 'startRadius', 'endRadius', 'turns', 'height', 'hand')}, op_spiral,
               'A spiral curve from a start radius to an end radius over a number of turns, flat or rising by a height'),
}
