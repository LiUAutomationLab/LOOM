"""Sheet-metal corner break: round or chamfer the corners of the base flange in its own plane, as a laser or punch cuts them.

The corner is found from the point `at` (put it at or near a corner of the base). The two outline edges that meet there are handed to
Open CASCADE's exact 2D fillet or chamfer (ChFi2d), which works for any corner angle and for a corner between a straight and an arc;
the waste between the corner and the new arc or chamfer is cut through the thickness. The sheet record is kept, so the flat pattern,
DXF (a true arc, not segments), bend table and sheet check follow."""
from __future__ import annotations

import math

from mtstudio.kernel.geometry_sheet import _add, _dot, _mul, _sub, sheet_of
from mtstudio.kernel.geometry_sheet_features import MARGIN, _cut

KINDS = ('round', 'chamfer')
SEARCH = 0.45        # of the distance to the next corner: how far from a corner the point `at` may be


def _vertex_point(vertex):
    from OCP.BRep import BRep_Tool
    p = BRep_Tool.Pnt_s(vertex)
    return [p.X(), p.Y(), p.Z()]


def _edge_ends(edge):
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    curve = BRepAdaptor_Curve(edge)
    a, b = curve.Value(curve.FirstParameter()), curve.Value(curve.LastParameter())
    return [a.X(), a.Y(), a.Z()], [b.X(), b.Y(), b.Z()]


def _lower_corners(shape, sheet):
    """Every vertex on the base's lower face with exactly two outline edges in that face: [(point, edge1, edge2)]."""
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_VERTEX
    from OCP.TopExp import TopExp
    from mtstudio.kernel.occ_compat import occ_edge, occ_vertex, shape_ancestor_map
    t, n, origin = sheet['thickness'], sheet['normal'], sheet['origin']
    height = lambda p: _dot(_sub(p, origin), n)
    ancestors = shape_ancestor_map()
    TopExp.MapShapesAndAncestors_s(shape, TopAbs_VERTEX, TopAbs_EDGE, ancestors)
    corners = []
    for index in range(1, ancestors.Extent() + 1):
        point = _vertex_point(occ_vertex(ancestors.FindKey(index)))
        if abs(height(point)) > 1e-3 * t + 1e-9:
            continue
        flat = []
        for edge in ancestors.FindFromIndex(index):
            edge = occ_edge(edge)
            a, b = _edge_ends(edge)
            if any(edge.IsSame(other) for other in flat) or abs(height(a)) > 1e-3 * t + 1e-9 or abs(height(b)) > 1e-3 * t + 1e-9:
                continue
            flat.append(edge)
        if len(flat) == 2:
            corners.append((point, flat[0], flat[1]))
    return corners


def _corner_tool(point, first, second, sheet, kind, size):
    """The waste piece of one corner as a sketch-extrude spec: corner, along the first edge, the new arc or chamfer, back along the second."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.ChFi2d import ChFi2d_ChamferAPI, ChFi2d_FilletAPI
    from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
    from OCP.TopoDS import TopoDS_Edge
    t, n = sheet['thickness'], sheet['normal']
    if kind == 'round':
        maker = ChFi2d_FilletAPI(first, second, gp_Pln(gp_Pnt(*point), gp_Dir(*n)))
        if not maker.Perform(size) or maker.NbResults(gp_Pnt(*point)) < 1:
            raise ValueError(f'A {size * 1000:g} mm round does not fit this corner: its edges are too short')
        made = maker.Result(gp_Pnt(*point), TopoDS_Edge(), TopoDS_Edge(), -1)
    else:
        maker = ChFi2d_ChamferAPI(first, second)
        if not maker.Perform():
            raise ValueError('This corner cannot be chamfered')
        made = maker.Result(TopoDS_Edge(), TopoDS_Edge(), size, size)
    if made.IsNull():
        raise ValueError(f'A {size * 1000:g} mm {kind} does not fit this corner: its edges are too short')
    curve = BRepAdaptor_Curve(made)
    ends = [curve.Value(curve.FirstParameter()), curve.Value(curve.LastParameter())]
    middle = curve.Value((curve.FirstParameter() + curve.LastParameter()) / 2)
    a, b, m = ([p.X(), p.Y(), p.Z()] for p in (*ends, middle))
    if min(math.dist(a, point), math.dist(b, point)) < 1e-9:
        raise ValueError(f'The {kind} did not move off the corner: the size may be too small')
    drop = _mul(-MARGIN * t, n)
    a, b, m, c = (_add(p, drop) for p in (a, b, m, point))
    trim = {'kind': 'arc', 'a': a, 'm': m, 'b': b} if kind == 'round' else {'kind': 'line', 'a': a, 'b': b}
    loop = [{'kind': 'line', 'a': c, 'b': a}, trim, {'kind': 'line', 'a': b, 'b': c}]
    return {'op': 'sketch_extrude', 'loops': [loop], 'normal': list(n), 'vector': _mul(t * (1 + 2 * MARGIN), n)}


def op_sheet_corner(raw):
    """Round (radius) or chamfer (equal setback) the base-flange corners nearest the points `at`."""
    from mtstudio.kernel.geometry_kernel import _num, _point, shape_of
    solid = raw['sheet']
    sheet = sheet_of(solid)
    if sheet.get('flat'):
        raise ValueError('Corners are broken on the folded sheet, not on its flat pattern')
    kind = str(raw.get('kind') or 'round').strip().lower()
    if kind not in KINDS:
        raise ValueError(f"kind must be one of: {', '.join(KINDS)}")
    size = _num(raw['size'], 'size', positive=True)
    points = raw.get('at') or []
    if not points:
        raise ValueError('Put at least one point at a corner of the base flange (at)')
    shape = shape_of(solid)
    corners = _lower_corners(shape, sheet)
    if not corners:
        raise ValueError('The base flange has no corners to break')
    tools, used = [], set()
    for number, raw_point in enumerate(points, 1):
        point = list(_point(raw_point, 'at'))
        foot = _sub(point, _mul(_dot(_sub(point, sheet['origin']), sheet['normal']), sheet['normal']))
        distance, index = min((math.dist(foot, corner[0]), index) for index, corner in enumerate(corners))
        others = [math.dist(corners[index][0], corner[0]) for k, corner in enumerate(corners) if k != index]
        reach = SEARCH * min(others) if others else math.inf     # nearer this corner than any other could be: never ambiguous
        if distance > reach:
            raise ValueError(f'Point {number} is {distance * 1000:.3g} mm from the nearest base corner: put it at a corner of the base flange')
        if index in used:
            raise ValueError(f'Point {number} picks a corner another point already picked')
        used.add(index)
        tools.append(_corner_tool(*corners[index], sheet, kind, size))
    return _cut(solid, tools)
