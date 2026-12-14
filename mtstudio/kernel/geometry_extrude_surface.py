"""Extrude surface: a spline through points, swept along a direction, is a surface (a wing skin, a duct wall, a curved panel of constant section).

The surface keeps the points, the direction and the length it was made from (`surface_spec`), so ThickenSurface can rebuild and thicken it."""
from __future__ import annotations

import math


def extrude_face(points, direction, length):
    """The face a spline through `points` (metres) sweeps when moved `length` along the unit `direction`."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.GeomAPI import GeomAPI_Interpolate
    from OCP.gp import gp_Pnt, gp_Vec
    from mtstudio.kernel.occ_compat import harray1_pnt, occ_face
    array = harray1_pnt(1, len(points))
    for number, point in enumerate(points, start=1):
        array.SetValue(number, gp_Pnt(*point))
    interpolation = GeomAPI_Interpolate(array, False, 1e-9)
    interpolation.Perform()
    if not interpolation.IsDone():
        raise ValueError('The spline could not be fitted through those points: two of them may coincide')
    edge = BRepBuilderAPI_MakeEdge(interpolation.Curve()).Edge()
    sweep = BRepPrimAPI_MakePrism(edge, gp_Vec(direction[0] * length, direction[1] * length, direction[2] * length))
    sweep.Build()
    if not sweep.IsDone():
        raise ValueError('The spline could not be extruded in that direction: it may lie along it')
    return occ_face(sweep.Shape())


def thick_extrusion(points, direction, length, thickness, side):
    """The solid of an extruded surface thickened in its own section: the spline is moved `thickness` along its in-section normal (towards -(tangent x
    direction) for 'normal', the other way for 'reverse', half each way for 'both'), the two curves are closed with a straight wall at each end, and that
    profile is swept along the direction. Exact for a section however tightly it bends, as long as the offset does not fold over itself."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.GeomAPI import GeomAPI_Interpolate
    from OCP.gp import gp_Pnt, gp_Vec
    from mtstudio.kernel.occ_compat import harray1_pnt
    base = _spline(points)
    first, last = base.FirstParameter(), base.LastParameter()
    count = max(240, 4 * len(points))
    offsets = {'normal': (0.0, -thickness), 'reverse': (0.0, thickness), 'both': (thickness / 2, -thickness / 2)}[side]

    def curve_at(shift):
        rows = []
        for i in range(count):
            u = first + (last - first) * i / (count - 1)
            p, tangent = gp_Pnt(), gp_Vec()
            base.D1(u, p, tangent)
            n = tangent.Crossed(gp_Vec(*direction))      # tangent x direction, in the section plane
            if n.Magnitude() < 1e-12:
                raise ValueError('The spline runs along the extrusion direction')
            n.Normalize()
            rows.append((p.X() + n.X() * shift, p.Y() + n.Y() * shift, p.Z() + n.Z() * shift))
        return rows
    one, two = curve_at(offsets[0]), curve_at(offsets[1])
    curve_a, curve_b = _spline(one), _spline(two)
    wire = BRepBuilderAPI_MakeWire()
    edge_a = BRepBuilderAPI_MakeEdge(curve_a).Edge()
    edge_b = BRepBuilderAPI_MakeEdge(curve_b).Edge()
    wall_1 = BRepBuilderAPI_MakeEdge(gp_Pnt(*one[0]), gp_Pnt(*two[0])).Edge()
    wall_2 = BRepBuilderAPI_MakeEdge(gp_Pnt(*one[-1]), gp_Pnt(*two[-1])).Edge()
    for edge in (edge_a, wall_2, edge_b, wall_1):
        wire.Add(edge)
    if not wire.IsDone():
        raise ValueError('The thickened section could not be closed: the offset may fold over itself where the skin bends tighter than the thickness')
    face = BRepBuilderAPI_MakeFace(wire.Wire(), True).Face()
    sweep = BRepPrimAPI_MakePrism(face, gp_Vec(direction[0] * length, direction[1] * length, direction[2] * length))
    sweep.Build()
    return sweep.Shape()


def _spline(points):
    from OCP.GeomAPI import GeomAPI_Interpolate
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.occ_compat import harray1_pnt
    array = harray1_pnt(1, len(points))
    for number, point in enumerate(points, start=1):
        array.SetValue(number, gp_Pnt(*point))
    interpolation = GeomAPI_Interpolate(array, False, 1e-9)
    interpolation.Perform()
    if not interpolation.IsDone():
        raise ValueError('The spline could not be fitted through those points: two of them may coincide')
    return interpolation.Curve()


def unit(direction):
    size = math.sqrt(sum(float(c) ** 2 for c in direction))
    if size < 1e-12:
        raise ValueError('The direction is zero: give an x, y, z to extrude along')
    return [float(c) / size for c in direction]


def make_extrude_surface(points, direction, length):
    from mtstudio.kernel.geometry_surfaces_curves import face_mesh
    mesh = face_mesh(extrude_face(points, direction, length))
    mesh.update({'representation': 'extruded surface', 'surface_spec': {'kind': 'extrude', 'points': points, 'direction': direction, 'length': length}})
    return mesh


def op_extrude_surface(raw):
    """The spline through points (or any curve: a sketch's edges, a section line) swept along a direction. extent one side sweeps it
    length; symmetric sweeps length in all, half each way; two sides sweeps length one way and length2 back. startOffset moves the start
    along the direction first."""
    from mtstudio.kernel.geometry_kernel import _num, _point
    direction = sweep_direction(raw)
    length = _num(raw['length'], 'length', positive=True)
    extent = str(raw.get('extent') or 'one side')
    if extent not in ('one side', 'symmetric', 'two sides'):
        raise ValueError('extent is one side, symmetric or two sides')
    start = _num(raw.get('startOffset') or 0.0, 'startOffset')
    if extent == 'symmetric':
        start -= length / 2
    elif extent == 'two sides':
        back = _num(raw.get('length2') or 0.0, 'length2')
        if back < 0:
            raise ValueError('length2 must not be negative')
        start, length = start - back, length + back
    curve = raw.get('curve')
    if isinstance(curve, dict) and (curve.get('kind') != 'interpolated B-spline' or not curve.get('points')):
        from mtstudio.kernel.geometry_surface_recipes import curve_recipe, make
        recipe = {'kind': 'prism', 'curve': curve_recipe(curve, 'curve'), 'direction': direction, 'start': start, 'length': length}
        return {'surface': _with_sweep(make(recipe, 'extruded surface'), curve.get('points'), direction, start, length)}
    rows = curve['points'] if isinstance(curve, dict) else raw.get('points') or []
    points = [list(_point(p, 'points')) for p in rows]
    if len(points) < 2:
        raise ValueError('An extruded surface needs a curve, or a spline through at least two points')
    if any(math.dist(a, b) < 1e-9 for a, b in zip(points, points[1:])):
        raise ValueError('Two neighbouring points of the spline are the same point')
    if start:
        points = [[p[i] + direction[i] * start for i in range(3)] for p in points]
    return {'surface': _with_sweep(make_extrude_surface(points, direction, length), points, direction, 0.0, length)}


DIRECTION_FROM = ('xyz', 'plane normal', 'line or edge')


def sweep_direction(raw):
    """The unit direction to sweep along, from directionFrom: xyz (dx, dy, dz, the default, so older files read the same), plane normal (the
    normal of plane: a sketch's plane, a datum plane; with no plane, the plane the curve itself lies in) or line or edge (axis: a line given, or
    axisAt: a click on a straight edge or a round face of axisSolid, as the axis tools take it). reverse turns it the other way."""
    from mtstudio.kernel.geometry_kernel import _line, _num, _point
    mode = str(raw.get('directionFrom') or 'xyz')
    if mode not in DIRECTION_FROM:
        raise ValueError('directionFrom is xyz, plane normal or line or edge')
    if mode == 'plane normal':
        plane = raw.get('plane')
        if isinstance(plane, dict) and plane.get('normal'):
            direction = unit(plane['normal'])
        else:
            direction = _curve_normal(raw)
    elif mode == 'line or edge':
        from mtstudio.kernel.geometry_axis_pick import axis_line
        try:
            line = axis_line(raw)
        except ValueError:
            if raw.get('axisAt'):   # a click was made: say what is wrong with it (no body, nothing round or straight there)
                raise
            raise ValueError('Give the direction: click a straight edge or a round face (axisAt), or give an axis line') from None
        start, end = _line(line, 'axis')
        direction = unit([b - a for a, b in zip(start, end)])
    else:
        direction = unit([_num(raw.get('dx', 0), 'dx'), _num(raw.get('dy', 0), 'dy'), _num(raw.get('dz', 0), 'dz')])
    if str(raw.get('reverse')).strip().lower() == 'true' or raw.get('reverse') is True:
        direction = [-c for c in direction]
    return direction


def _curve_normal(raw):
    """The normal of the plane the curve (or the points) lies in: the least-spread direction of its points. A straight curve has none."""
    import numpy
    from mtstudio.kernel.geometry_kernel import _point
    curve = raw.get('curve')
    rows = curve.get('points') if isinstance(curve, dict) else raw.get('points')
    points = numpy.array([list(_point(p, 'points')) if not isinstance(p, (list, tuple)) else [float(c) for c in p] for p in rows or []], dtype=float)
    if len(points) < 3:
        raise ValueError('plane normal needs a plane (a sketch plane) or a curve that is not straight')
    centred = points - points.mean(axis=0)
    _, spread, axes = numpy.linalg.svd(centred, full_matrices=False)
    if spread[1] < 1e-9 * max(1.0, spread[0]):
        raise ValueError('The curve is straight, so it has no plane of its own: give a plane (a sketch plane) to sweep square to')
    normal = axes[-1]
    if normal[int(numpy.argmax(numpy.abs(normal)))] < 0:     # the same way every time: its largest part positive (reverse turns it)
        normal = -normal
    if spread[-1] > 1e-6 * spread[0]:
        raise ValueError('The curve does not lie in one plane: give a plane to sweep square to, or a direction')
    return unit(normal.tolist())


def _with_sweep(surface, points, direction, start, length):
    """The surface with where it was swept from and which way (sweep_origin, sweep_direction, sweep_length), for the arrow in the 3D view."""
    if isinstance(surface, dict):
        origin = None
        if points:
            first = points[0]
            origin = [float(c) for c in (first['coordinates'] if isinstance(first, dict) else first)]
            origin = [origin[i] + direction[i] * start for i in range(3)]
        surface.update({'sweep_direction': list(direction), 'sweep_origin': origin, 'sweep_length': length})
    return surface
