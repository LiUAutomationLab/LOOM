"""What a part follows of its neighbour in an assembly (gap audit 2026-12-13: AS-011, SK-135, DM-134, AS-013), in the part's own coordinates.

    partLink            a corner, edge, flat face or axis of the neighbour, found by the names of its faces (kernel/named_faces), so it is the same one when
                        the neighbour changes size; or a point, line or plane a layout part gives. Out come the few points that say it:
                        corner 1; straight edge 2; arc 3 (start, middle, end); circle 4 (the first again last); axis 2; flat face 3 (anticlockwise seen from
                        outside, so a plane through them faces out).
    edgeThroughPoints   those points as the exact line, arc or circle again, inside the part's own file

language/mt_part_links.py says how the part's place is known before the part is."""
from __future__ import annotations

import math
import re

MOVES = 'the part moves when this link changes'
SAME = 1e-6      # metres: a link worked out again from the finished parts must give the same place
SPAN = 0.01      # metres between the points that say a face or an axis


def _own(solid):
    from mtstudio.kernel import named_faces as nf
    return nf.rows_of(solid), nf.own_shape(solid)[1]


def _called(solid):
    """The name the part has in the assembly."""
    from mtstudio.kernel import named_faces as nf
    name = nf._part_of(solid, nf.own_shape(solid)[0]).rsplit('.', 1)[-1]
    return re.sub(r'_free\d*$', '', name) or 'The neighbour'      # the copy a link reads (language/mt_part_links.py) is the part to its reader


def _fits(rows, name, whose):
    from mtstudio.kernel import named_faces as nf
    words = tuple(word for word in str(name).split('.') if word)
    fits = nf._matching(rows, words) if words else []
    if not fits:
        raise ValueError(f'{whose} has no face called {name} any more. It has: {nf._there(rows)}')
    return fits


def _vertices(face):
    from OCP.TopAbs import TopAbs_VERTEX
    from OCP.TopExp import TopExp_Explorer
    found, explorer = [], TopExp_Explorer(face, TopAbs_VERTEX)
    while explorer.More():
        found.append(explorer.Current())
        explorer.Next()
    return found


def _once(items):
    out = []
    for item in items:
        if not any(item.IsSame(other) for other in out):
            out.append(item)
    return out


def _xyz(point):
    return [point.X(), point.Y(), point.Z()]


def _corner(vertex):
    from OCP.BRep import BRep_Tool
    from OCP.TopoDS import TopoDS
    cast = getattr(TopoDS, 'Vertex_s', None) or TopoDS.Vertex
    return _xyz(BRep_Tool.Pnt_s(cast(vertex)))


def edge_points(edge, name='That edge'):
    """The points that say a straight edge, an arc or a circle; ValueError for another curve."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Line
    curve = BRepAdaptor_Curve(edge)
    first, last = curve.FirstParameter(), curve.LastParameter()
    at = lambda share: _xyz(curve.Value(first + (last - first) * share))
    if curve.GetType() == GeomAbs_Line:
        return [at(0), at(1)]
    if curve.GetType() == GeomAbs_Circle:
        if abs(last - first - 2 * math.pi) < 1e-9:
            start = at(0)
            return [start, at(1 / 3), at(2 / 3), list(start)]
        return [at(0), at(0.5), at(1)]
    raise ValueError(f'{name} is a free curve. Only straight edges, arcs and circles can be linked')


def _nearest_to(point, shape):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.gp import gp_Pnt
    return BRepExtrema_DistShapeShape(BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex(), shape).Value()


def _chosen(found, near, what):
    """The one that is meant: the only one, or the one clearly nearest the place it was clicked at."""
    if not found:
        raise ValueError(f'{what} is not there any more')
    if len(found) == 1:
        return found[0]
    if near is None:
        raise ValueError(f'{what}: {len(found)} fit. Pick it again')
    gaps = sorted((_nearest_to(near, item), index) for index, item in enumerate(found))
    if gaps[0][0] > 0.5 * gaps[1][0] and gaps[0][0] > SAME:
        raise ValueError(f'{what}: {len(found)} fit and it is no longer clear which one is meant. Pick it again')
    return found[gaps[0][1]]


def _between(name_rows, of):
    """The edges (or corners) every one of the named faces has."""
    sets = [_once([item for row in fits for item in of(row['face'])]) for fits in name_rows]
    return [item for item in sets[0] if all(any(item.IsSame(other) for other in more) for more in sets[1:])]


def picked_points(rows, take, names, near, whose='The neighbour'):
    """The points of a corner, edge, face or axis in the neighbour's own coordinates."""
    from mtstudio.kernel import named_faces as nf
    from mtstudio.kernel.geometry_joint_options import _edges_of
    fits = [_fits(rows, name, whose) for name in names]
    if not fits:
        raise ValueError('The link names no face')
    said = ' and '.join(names)
    if take == 'corner':
        return [_corner(_chosen(_between(fits, _vertices), near, f'The corner of {whose} where {said} meet'))]
    if take == 'edge':
        if len(fits) < 2:
            raise ValueError('An edge lies between two faces: name both')
        what = f'The edge of {whose} between {said}'
        return edge_points(_chosen(_between(fits, _edges_of), near, what), what)
    flat = take == 'face'
    mine = [row for row in fits[0] if (row['kind'] == 'flat') == flat and (flat or row['kind'] in ('round', 'wall'))]
    if not mine:
        raise ValueError(f'{said} of {whose} is not a {"flat" if flat else "round"} face')
    if len(mine) > 1 and not nf._one_surface(mine):
        face = _chosen([row['face'] for row in mine], near, f'The face {said} of {whose}')
        mine = [row for row in mine if row['face'] is face]
    found = nf._face_entity(mine[0]['face'], mine[0], None)
    if flat:
        return _plane_points(found['p'], found['d'])
    return [found['p'], [a + SPAN * b for a, b in zip(found['p'], found['d'])]]


def _plane_points(origin, normal):
    from mtstudio.kernel.ops.sketch import _plane_axes
    _, u, v, _ = _plane_axes({'origin': list(origin), 'normal': list(normal)})
    return [list(origin), [a + SPAN * b for a, b in zip(origin, u)], [a + SPAN * b for a, b in zip(origin, v)]]


def _given(raw):
    """The points of a layout part's own point, line or plane."""
    from mtstudio.kernel.geometry_kernel import _point, _unit
    if raw.get('point'):
        return [list(_point(raw['point'], 'point'))]
    if raw.get('line'):
        return [list(_point(raw['line'][key], 'line')) for key in ('startPoint', 'endPoint')]
    if raw.get('plane'):
        origin = raw['plane'].get('origin')
        return _plane_points(_point(origin, 'plane') if isinstance(origin, dict) else origin, _unit(raw['plane']['normal'], 'plane'))
    raise ValueError('The link has nothing to follow: pick something of a neighbour')


def moved_points(points, move):
    from OCP.gp import gp_Pnt
    return [_xyz(gp_Pnt(*point).Transformed(move)) for point in points]


def op_part_link(raw):
    from mtstudio.kernel.geometry_kernel import _point
    from mtstudio.kernel.named_faces import own_shape
    label = str(raw.get('label') or 'The link')
    try:
        if raw.get('neighbour'):
            rows, pose = _own(raw['neighbour'])
            whose = _called(raw['neighbour'])
            near = list(_point(raw['near'], 'near')) if raw.get('near') else None
            world = moved_points(picked_points(rows, str(raw.get('take') or 'edge'), [str(name) for name in raw.get('faces') or []], near, whose), pose)
        else:
            world = _given(raw)
    except ValueError as error:
        raise ValueError(f'{label}: {error}') from None
    points = moved_points(world, own_shape(raw['part'])[1].Inverted())
    given = [list(_point(point, 'given')) for point in raw.get('given') or []]
    if given and (len(given) != len(points) or max(math.dist(a, b) for a, b in zip(given, points)) > SAME):
        raise ValueError(f'{label}: {MOVES}, so where it stands cannot be worked out. '
                         'Mate it by a face the link does not shape, or freeze the link')
    return {'points': [{'coordinates': point} for point in points]}


def op_edge_through_points(raw):
    from mtstudio.kernel.geometry_kernel import _point
    from mtstudio.kernel.geometry_surface_recipes import curve_value, curve_wire
    points = [list(_point(point, 'points')) for point in raw.get('points') or []]
    kinds = {2: 'polyline', 3: 'arc', 4: 'circle'}
    if len(points) not in kinds or len(points) == 4 and math.dist(points[0], points[3]) > SAME:
        raise ValueError('Give 2 points for a straight edge, 3 for an arc (start, middle, end), or 4 for a circle with the first again last')
    recipe = {'mode': kinds[len(points)], 'points': points[:3], 'closed': len(points) == 4}
    curve = curve_value(curve_wire(recipe), recipe, 'linked edge')
    return {'curve': curve, 'length': curve['length']}


LINK = {'part': 'Solid', 'neighbour': 'Solid', 'take': 'String', 'faces': 'List<String>', 'near': 'Point', 'point': 'Point', 'line': 'Line', 'plane': 'Plane',
        'given': 'List<Point>', 'label': 'String'}
KERNEL_OPS = {
    'partLink': (LINK, {'points': 'List<Point>'}, {name: 'inputs.' + name for name in LINK}, op_part_link,
                 'A corner, edge, face or axis of a neighbour in the own coordinates of the part that follows it'),
    'edgeThroughPoints': ({'points': 'List<Point>'}, {'curve': 'Curve', 'length': 'Length'}, {'points': 'inputs.points'}, op_edge_through_points,
                          'The exact straight edge, arc or circle through 2, 3 or 4 points (Open CASCADE)'),
}
