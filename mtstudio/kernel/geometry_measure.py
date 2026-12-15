"""Measure: pick one or two things on the model (a vertex, an edge, a face or a whole body) and read what they are and how they sit to each
other: distance, angle, radius, length, area. And a section on any plane: the cut outline, its area and perimeter.

A pick is {'body': <label or id>, 'point': [x, y, z] or None, 'kind': 'auto' | 'vertex' | 'edge' | 'face' | 'body', 'snap': metres}. The
point is where the pointer met the surface; the pick is the nearest topological item of that kind to it (with 'auto': a vertex within the snap
distance, else an edge within it, else the face). Everything is measured on the exact shape (BRepExtrema_DistShapeShape, BRepAdaptor, GProp).
"""
from __future__ import annotations

import math


def _xyz(item):
    return [item.X(), item.Y(), item.Z()]


def _sub_shapes(shape, kind):
    from OCP.TopExp import TopExp
    from mtstudio.kernel.occ_compat import indexed_map_of_shape
    found = indexed_map_of_shape()
    TopExp.MapShapes_s(shape, kind, found)
    return [found.FindKey(i) for i in range(1, found.Extent() + 1)]


def _vertex(point):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.gp import gp_Pnt
    return BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex()


def _gap(a, b):
    from mtstudio.kernel.true_distance import distance as true_distance
    measure = true_distance(a, b)
    return measure.Value() if measure.IsDone() else math.inf


def resolve_pick(shape, point=None, kind='auto', snap=None):
    """(kind, sub-shape) of the item picked at `point` on `shape`."""
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_VERTEX
    from mtstudio.kernel.occ_compat import occ_edge, occ_face, occ_vertex
    from mtstudio.kernel.geometry_surface_quality import size_of
    if point is None or kind == 'body':
        return 'body', shape
    snap = snap if snap is not None else size_of(shape) * 0.01
    probe = _vertex(point)
    casts = {'vertex': (TopAbs_VERTEX, occ_vertex), 'edge': (TopAbs_EDGE, occ_edge), 'face': (TopAbs_FACE, occ_face)}

    def nearest(name):
        topabs, cast = casts[name]
        rows = [(_gap(probe, item), cast(item)) for item in _sub_shapes(shape, topabs)]
        return min(rows, key=lambda row: row[0]) if rows else (math.inf, None)

    if kind in casts:
        return kind, nearest(kind)[1]
    for name in ('vertex', 'edge'):
        gap, item = nearest(name)
        if item is not None and gap <= snap:
            return name, item
    return 'face', nearest('face')[1]


CURVE_NAMES = {0: 'line', 1: 'circle', 2: 'ellipse', 3: 'hyperbola', 4: 'parabola', 5: 'Bezier curve', 6: 'B-spline curve', 7: 'offset curve', 8: 'other curve'}
SURFACE_NAMES = {0: 'plane', 1: 'cylinder', 2: 'cone', 3: 'sphere', 4: 'torus', 5: 'Bezier surface', 6: 'B-spline surface', 7: 'surface of revolution',
                 8: 'extruded surface', 9: 'offset surface', 10: 'other surface'}


def describe(kind, item):
    """What a picked item is: its type and the sizes that belong to it (length, radius, area, normal, axis...)."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
    from OCP.BRepGProp import BRepGProp
    from OCP.GCPnts import GCPnts_AbscissaPoint
    from OCP.GProp import GProp_GProps
    from OCP.TopAbs import TopAbs_REVERSED
    if kind == 'vertex':
        return {'kind': 'vertex', 'point_m': _xyz(BRep_Tool.Pnt_s(item))}
    if kind == 'edge':
        curve = BRepAdaptor_Curve(item)
        row = {'kind': 'edge', 'type': CURVE_NAMES.get(int(curve.GetType()), 'curve'), 'length_m': GCPnts_AbscissaPoint.Length_s(curve),
               'start_m': _xyz(curve.Value(curve.FirstParameter())), 'end_m': _xyz(curve.Value(curve.LastParameter()))}
        if row['type'] == 'line':
            row['direction'] = _xyz(curve.Line().Direction())
        elif row['type'] == 'circle':
            circle = curve.Circle()
            row.update(radius_m=circle.Radius(), diameter_m=2 * circle.Radius(), centre_m=_xyz(circle.Location()), axis=_xyz(circle.Axis().Direction()))
        elif row['type'] == 'ellipse':
            ellipse = curve.Ellipse()
            row.update(major_radius_m=ellipse.MajorRadius(), minor_radius_m=ellipse.MinorRadius(), centre_m=_xyz(ellipse.Location()))
        return row
    if kind == 'face':
        surface = BRepAdaptor_Surface(item)
        props = GProp_GProps()
        BRepGProp.SurfaceProperties_s(item, props)
        row = {'kind': 'face', 'type': SURFACE_NAMES.get(int(surface.GetType()), 'surface'), 'area_m2': abs(props.Mass()), 'centre_m': _xyz(props.CentreOfMass())}
        if row['type'] == 'plane':
            normal = _xyz(surface.Plane().Axis().Direction())
            row['normal'] = [-c for c in normal] if item.Orientation() == TopAbs_REVERSED else normal
            row['origin_m'] = _xyz(surface.Plane().Location())
        elif row['type'] == 'cylinder':
            cylinder = surface.Cylinder()
            row.update(radius_m=cylinder.Radius(), diameter_m=2 * cylinder.Radius(), axis=_xyz(cylinder.Axis().Direction()), axis_point_m=_xyz(cylinder.Location()))
        elif row['type'] == 'sphere':
            sphere = surface.Sphere()
            row.update(radius_m=sphere.Radius(), diameter_m=2 * sphere.Radius(), centre_m=_xyz(sphere.Location()))
        elif row['type'] == 'cone':
            cone = surface.Cone()
            row.update(half_angle_deg=math.degrees(abs(cone.SemiAngle())), axis=_xyz(cone.Axis().Direction()), axis_point_m=_xyz(cone.Location()), ref_radius_m=cone.RefRadius())
        elif row['type'] == 'torus':
            torus = surface.Torus()
            row.update(major_radius_m=torus.MajorRadius(), minor_radius_m=torus.MinorRadius(), centre_m=_xyz(torus.Location()), axis=_xyz(torus.Axis().Direction()))
        return row
    from mtstudio.kernel.occ_compat import volume_properties
    props, area = GProp_GProps(), GProp_GProps()
    volume_properties(item, props)
    BRepGProp.SurfaceProperties_s(item, area)
    return {'kind': 'body', 'volume_m3': props.Mass(), 'area_m2': area.Mass(), 'centre_m': _xyz(props.CentreOfMass())}


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _angle(a, b):
    return math.degrees(math.acos(max(-1.0, min(1.0, _dot(a, b) / math.sqrt(_dot(a, a) * _dot(b, b))))))


def _line_of(row):
    """(point, direction) of a straight thing: a line edge, or the axis of a cylinder, cone or circle; None otherwise."""
    if row.get('type') == 'line':
        return row['start_m'], row['direction']
    if 'axis' in row:
        return row.get('axis_point_m') or row.get('centre_m'), row['axis']
    return None


def _axis_gap(first, second):
    """The distance between two parallel axes, or None when they are not parallel."""
    (p, d), (q, e) = first, second
    if _angle(d, e) > 1e-6 and abs(180 - _angle(d, e)) > 1e-6:
        return None
    w = [b - a for a, b in zip(p, q)]
    along = _dot(w, d) / math.sqrt(_dot(d, d))
    return math.sqrt(max(_dot(w, w) - along * along, 0.0))


def measure_between(first, second):
    """How two picked items sit to each other: the shortest distance and its two points, the offsets along x, y and z, the angle where both
    have a direction (two planes, two lines or axes, a line and a plane), and the distance between centres or parallel axes."""
    from mtstudio.kernel.true_distance import distance as true_distance
    (kind_a, item_a, row_a), (kind_b, item_b, row_b) = first, second
    measure = true_distance(item_a, item_b)
    result = {}
    if measure.IsDone() and measure.NbSolution() > 0:
        a, b = _xyz(measure.PointOnShape1(1)), _xyz(measure.PointOnShape2(1))
        result.update(distance_m=measure.Value(), points_m=[a, b], delta_m=[y - x for x, y in zip(a, b)])
    if row_a.get('normal') and row_b.get('normal'):
        between = _angle(row_a['normal'], row_b['normal'])
        result['parallel'] = between < 1e-6 or abs(180 - between) < 1e-6
        # as a person reads it (audit DM-120): the angle through the material between the two faces, then the other one. Faces point out of the part, so a
        # 30 degree wedge has directions 150 degrees apart.
        result['angle_deg'] = 0.0 if result['parallel'] else 180 - between
        if not result['parallel']:
            result['other_angle_deg'] = between
        if result['parallel']:
            result['plane_gap_m'] = abs(_dot([y - x for x, y in zip(row_a['origin_m'], row_b['origin_m'])], row_a['normal']))
    line_a, line_b = _line_of(row_a), _line_of(row_b)
    if line_a and line_b:
        between = _angle(line_a[1], line_b[1])
        result['angle_deg'] = min(between, 180 - between)
        gap = _axis_gap(line_a, line_b)
        if gap is not None:
            result['axis_gap_m'] = gap
    elif (line_a and row_b.get('normal')) or (line_b and row_a.get('normal')):
        line, normal = (line_a, row_b['normal']) if line_a else (line_b, row_a['normal'])
        between = _angle(line[1], normal)
        result['angle_deg'] = abs(90 - min(between, 180 - between))
    if 'centre_m' in row_a and 'centre_m' in row_b and (row_a.get('type') in ('circle', 'sphere') or row_b.get('type') in ('circle', 'sphere')):
        result['centre_distance_m'] = math.dist(row_a['centre_m'], row_b['centre_m'])
    return result


MAX_PICKS = 16
MODES = ('min', 'centre', 'max')
PROJECTIONS = {'xy': [0.0, 0.0, 1.0], 'yz': [1.0, 0.0, 0.0], 'zx': [0.0, 1.0, 0.0]}


def _centre(item):
    """The centre of mass of a picked vertex, edge, face or body (a point, a curve's, a surface's or a volume's)."""
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from OCP.TopAbs import TopAbs_VERTEX, TopAbs_EDGE, TopAbs_FACE, TopAbs_SOLID, TopAbs_COMPSOLID, TopAbs_COMPOUND
    shape_type = item.ShapeType()
    if shape_type == TopAbs_VERTEX:
        from OCP.BRep import BRep_Tool
        from OCP.TopoDS import TopoDS
        return _xyz(BRep_Tool.Pnt_s(TopoDS.Vertex(item)))
    props = GProp_GProps()
    if shape_type == TopAbs_EDGE:
        BRepGProp.LinearProperties_s(item, props)
    elif shape_type in (TopAbs_SOLID, TopAbs_COMPSOLID, TopAbs_COMPOUND):
        BRepGProp.VolumeProperties_s(item, props)
        if props.Mass() <= 1e-18:
            props = GProp_GProps(); BRepGProp.SurfaceProperties_s(item, props)
    else:
        BRepGProp.SurfaceProperties_s(item, props)
    return _xyz(props.CentreOfMass())


def _outline_points(item, samples=24):
    """Points on the vertices and edges of a picked item: what the largest distance is found over (on the outlines, as SolidWorks' Max)."""
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_VERTEX
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    from OCP.BRep import BRep_Tool
    points = []
    explorer = TopExp_Explorer(item, TopAbs_EDGE)
    while explorer.More():
        points.extend(_polyline(TopoDS.Edge(explorer.Current()), samples))
        explorer.Next()
    if not points:
        explorer = TopExp_Explorer(item, TopAbs_VERTEX)
        while explorer.More():
            points.append(_xyz(BRep_Tool.Pnt_s(TopoDS.Vertex(explorer.Current()))))
            explorer.Next()
    return points


def _farthest(item_a, item_b):
    """The two points, one on each item's outline, farthest apart."""
    a_points, b_points = _outline_points(item_a), _outline_points(item_b)
    if not a_points or not b_points:
        return None
    best = max(((p, q) for p in a_points for q in b_points), key=lambda pair: math.dist(*pair))
    return [list(best[0]), list(best[1])]


def _projected(delta, project):
    """The length of ``delta`` seen on a plane (xy, yz or zx): the part along the plane's normal left out."""
    normal = PROJECTIONS[project]
    along = _dot(delta, normal)
    return math.sqrt(max(_dot(delta, delta) - along * along, 0.0))


def _distance_by_mode(first, second, mode, project):
    """Audit PF-061 (2026-12-08): the distance of two picks measured as SolidWorks' Measure does: min (the shortest), centre (centre to centre)
    or max (the largest, over the outlines); and that distance seen on a plane (projection)."""
    (_, item_a, _), (_, item_b, _) = first, second
    if mode == 'centre':
        points = [_centre(item_a), _centre(item_b)]
    elif mode == 'max':
        points = _farthest(item_a, item_b)
    else:
        between = measure_between(first, second)
        points = between.get('points_m')
    if not points:
        return {}
    delta = [b - a for a, b in zip(points[0], points[1])]
    row = {'mode': mode, 'mode_distance_m': math.dist(points[0], points[1]), 'mode_points_m': [list(points[0]), list(points[1])], 'mode_delta_m': delta}
    if project:
        row['projection'] = project
        row['projected_m'] = _projected(delta, project)
    return row


def measure(picks, mode='min', project=None):
    """picks: [(shape, point, kind, snap)], one to MAX_PICKS -> {'items': [description...], 'between': {...} for the first two, 'pairs' and
    'totals' with more. ``mode`` (min, centre, max) and ``project`` (xy, yz, zx) say how the distance between two picks is taken (audit PF-061)."""
    if not 1 <= len(picks) <= MAX_PICKS:
        raise ValueError(f'Measure takes one to {MAX_PICKS} picks')
    if mode not in MODES:
        raise ValueError(f"Unknown measure mode '{mode}': min, centre or max")
    if project and project not in PROJECTIONS:
        raise ValueError(f"Unknown projection '{project}': xy, yz or zx")
    resolved = []
    for shape, point, kind, snap in picks:
        found_kind, item = resolve_pick(shape, point, kind or 'auto', snap)
        if item is None:
            raise ValueError('Nothing to measure at that point')
        resolved.append((found_kind, item, describe(found_kind, item)))
    report = {'items': [row for _, _, row in resolved]}
    if len(resolved) >= 2:
        report['between'] = measure_between(resolved[0], resolved[1])
        if mode != 'min' or project:
            report['between'].update(_distance_by_mode(resolved[0], resolved[1], mode, project))
    if len(resolved) > 2:   # several picks: each next one from the one before, and the totals of what they are (edge lengths, face areas)
        report['pairs'] = []
        for index in range(len(resolved) - 1):
            row = _distance_by_mode(resolved[index], resolved[index + 1], mode, project)
            if row:
                report['pairs'].append({'from': index + 1, 'to': index + 2, 'distance_m': row['mode_distance_m'], **({'projected_m': row['projected_m']} if 'projected_m' in row else {})})
        totals = {}
        for key in ('length_m', 'area_m2', 'volume_m3'):
            values = [row[key] for row in report['items'] if key in row]
            if len(values) > 1:
                totals[key] = sum(values)
        report['totals'] = totals
    return report


# ---------------------------------------------------------------- section on any plane
def _polyline(edge, samples=48):
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    curve = BRepAdaptor_Curve(edge)
    first, last = curve.FirstParameter(), curve.LastParameter()
    count = 1 if int(curve.GetType()) == 0 else samples
    return [_xyz(curve.Value(first + (last - first) * s / count)) for s in range(count + 1)]


def section(shape, origin, normal):
    """The cut of `shape` by the plane through `origin` with `normal`: the outline as polylines, its length (perimeter), the area of material in
    the plane and its centroid. A box 1 x 2 x 3 m cut across its height reads 2 m2 and 6 m."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Section
    from mtstudio.kernel.kernel_options import tuned_boolean
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.BRepGProp import BRepGProp
    from OCP.GCPnts import GCPnts_AbscissaPoint
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GProp import GProp_GProps
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
    from mtstudio.kernel.occ_compat import occ_edge
    from mtstudio.kernel.geometry_surface_quality import size_of
    plane = gp_Pln(gp_Pnt(*origin), gp_Dir(*normal))
    cut = BRepAlgoAPI_Section(shape, plane, True)
    lines, perimeter = [], 0.0
    if cut.IsDone():
        for edge in _sub_shapes(cut.Shape(), TopAbs_EDGE):
            edge = occ_edge(edge)
            perimeter += GCPnts_AbscissaPoint.Length_s(BRepAdaptor_Curve(edge))
            lines.append(_polyline(edge))
    reach = size_of(shape) * 4 + math.dist([0, 0, 0], origin) * 2
    disc = BRepBuilderAPI_MakeFace(plane, -reach, reach, -reach, reach).Face()
    common = tuned_boolean(BRepAlgoAPI_Common, shape, disc)
    area, centre = 0.0, None
    if common.IsDone() and not common.Shape().IsNull():
        props = GProp_GProps()
        BRepGProp.SurfaceProperties_s(common.Shape(), props)
        area = abs(props.Mass())
        centre = _xyz(props.CentreOfMass()) if area > 0 else None
    return {'lines': lines, 'perimeter_m': perimeter, 'area_m2': area, 'centroid_m': centre, 'face': common.Shape() if area > 0 else None}
