"""The corner between two separate sheets (gap audit 2026-12-13, TR-052): two panels of a box that are parts of their own.

A click on each panel says which two walls meet. Where their planes meet is the corner; the edge of each panel is run on or cut back to it, square as a laser or
a shear cuts it:
    first covers        the first runs over the end of the second, to its outside; the second stops `gap` short of the first
    second covers       the other way round
    corner to corner    both stop at the inside of the other, so they meet along a line (an open corner for a weld), `gap` apart
Both stay parts of their own and keep their sheet record, so each flat pattern has its new edge. Plates that are not sheet metal work too.
"""
from __future__ import annotations

import math

KINDS = ('first covers', 'second covers', 'corner to corner')


def _panel(solid, pick, name):
    """The wall clicked: its shape, the face, the way out of it, a point on it and the thickness there."""
    from mtstudio.kernel.geometry_assembly_machining import _through
    from mtstudio.kernel.geometry_frame import _clicked_flat_face, _mul
    from mtstudio.kernel.geometry_kernel import picked_point, shape_of
    from mtstudio.kernel.geometry_surface_recipes import area
    point, normal, _, face = _clicked_flat_face(solid, pick, name, 'a corner')
    spans = _through(shape_of(solid), picked_point(pick), _mul(-1.0, normal))
    if not spans:
        raise ValueError(f'{name}: click the broad face of the wall, away from its holes')
    thick = spans[0][1] - spans[0][0]
    if thick * thick * 4 > area(face):
        raise ValueError(f'{name}: the part is {1000 * thick:.3g} mm thick behind this face: click the broad face of a wall, not its edge')
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    measure = GProp_GProps()
    BRepGProp.SurfaceProperties_s(face, measure)
    centre = measure.CentreOfMass()
    return {'shape': shape_of(solid), 'face': face, 'out': normal, 'on': point, 'thick': thick, 'middle': [centre.X(), centre.Y(), centre.Z()], 'name': name}


def _facing(a, b):
    """The wall's inside plane (toward the other wall) and its outside plane, each (way out of the wall, point)."""
    from mtstudio.kernel.geometry_frame import _add, _dot, _mul, _sub
    near = (a['out'], a['on'])
    far = (_mul(-1.0, a['out']), _add(a['on'], _mul(-a['thick'], a['out'])))
    half = _add(a['on'], _mul(-a['thick'] / 2, a['out']))
    return (near, far) if _dot(_sub(b['middle'], half), a['out']) > 0 else (far, near)


def _edge_faces(shape, way, at, on, out, thick):
    """The end faces of a wall: flat, square to `way`, at `at` along it, and within the thickness of the wall."""
    from mtstudio.kernel.geometry_frame import _dot, _face_corners, _sub
    from mtstudio.kernel.geometry_kernel import _face_normal, _unique_faces
    found = []
    for face in _unique_faces(shape):
        normal = _face_normal(face)
        if normal is None or _dot(normal, way) < 0.9999:
            continue
        corners = _face_corners(face)
        if corners and all(abs(_dot(p, way) - at) < 1e-6 and -thick - 1e-6 < _dot(_sub(p, on), out) < 1e-6 for p in corners):
            found.append(face)
    return found


def make_longer_edge(s):
    """What lengthens a wall: its end faces run on by `length`."""
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.gp import gp_Vec
    from mtstudio.kernel.geometry_kernel import _boolean_shape, build_shape
    shape = None
    for face in _edge_faces(build_shape(s['solid']), s['way'], s['at'], s['on'], s['out'], s['thick']):
        piece = BRepPrimAPI_MakePrism(face, gp_Vec(*[s['length'] * c for c in s['way']])).Shape()
        shape = piece if shape is None else _boolean_shape('union', shape, piece)
    return shape


def _to_edge(solid, a, way, along, target):
    """The part with the edge of wall `a` moved to `target` along `way`."""
    from mtstudio.kernel.geometry_frame import _add, _dot, _face_corners, _mul, _sub
    from mtstudio.kernel.geometry_kernel import _carry, native_solid, shape_of, spec_of
    from mtstudio.kernel.geometry_sheet_joined import panel_holding, with_tab
    reach = [_dot(p, way) for p in _face_corners(a['face'])]
    edge, move = max(reach), target - max(reach)
    if abs(move) < 1e-7:
        return solid
    if not _edge_faces(a['shape'], way, edge, a['on'], a['out'], a['thick']):
        raise ValueError(f"{a['name']}: this wall has no free straight edge at the corner (a bend or a slanting edge is there)")
    if -move > 0.5 * (edge - min(reach)):
        raise ValueError(f"{a['name']}: the wall would lose {-1000 * move:.4g} of its {1000 * (edge - min(reach)):.4g} mm: the two walls cross rather than meet at a corner")
    sheet = solid.get('sheet') if isinstance(solid.get('sheet'), dict) else None
    if move > 0:
        tool = {'op': 'wall_edge', 'solid': spec_of(solid), 'way': way, 'at': edge, 'on': a['on'], 'out': a['out'], 'thick': a['thick'], 'length': move}
    else:
        span = [_dot(p, along) for p in _face_corners(a['face'])]
        base = _sub(a['on'], _add(_mul(_dot(a['on'], way), way), _mul(_dot(a['on'], along), along)))      # on the clicked face, at 0 along both
        slack = 0.001 * a['thick']
        corner = _add(base, _mul(target, way), _mul(min(span) - 0.001, along), _mul(slack, a['out']))
        tool = {'op': 'sheet_strip', 'corner': corner, 'width': _mul(max(span) - min(span) + 0.002, along), 'length': _mul(0.001 - move, way), 'thickness': _mul(-a['thick'] - 2 * slack, a['out'])}
    result = _carry(native_solid({'op': 'boolean', 'kind': 'union' if move > 0 else 'difference', 'a': spec_of(solid), 'b': tool}), solid)
    if sheet:
        if move < 0:
            result['sheet'] = {**sheet, 'cuts': [*(sheet.get('cuts') or []), {'tool': tool, 'after': len(sheet['bends'])}]}
        else:
            panel = panel_holding(sheet, shape_of({'build': tool}))
            result['sheet'] = sheet if panel is None else with_tab(sheet, panel, tool)
    return result


def op_sheet_corner(raw):
    from mtstudio.kernel.geometry_frame import _add, _dot, _mul, _planes_meet, _sub, _unit
    from mtstudio.kernel.geometry_kernel import _num
    kind = str(raw.get('kind') or KINDS[0]).strip()
    if kind not in KINDS:
        raise ValueError(f'kind is one of {", ".join(KINDS)} (got {kind})')
    gap = _num(raw.get('gap') or 0.0, 'gap', nonnegative=True)
    for key in ('solid', 'other'):
        if isinstance((raw[key] or {}).get('sheet'), dict) and any(raw[key]['sheet'].get(word) for word in ('flat', 'curved')):
            raise ValueError('A corner joins folded or flat sheets, not a flat pattern or a rolled wall')
    a, b = _panel(raw['solid'], raw['faceA'], 'First wall'), _panel(raw['other'], raw['faceB'], 'Second wall')
    (in_a, out_a), (in_b, out_b) = _facing(a, b), _facing(b, a)
    spot, along = _planes_meet(in_a[0], in_a[1], in_b[0], in_b[1], 'two walls meet at a corner, and these lie side by side')
    ways = []
    for wall in (a, b):
        toward = _sub(spot, wall['middle'])
        toward = _sub(toward, _add(_mul(_dot(toward, along), along), _mul(_dot(toward, wall['out']), wall['out'])))
        if math.sqrt(_dot(toward, toward)) < wall['thick']:
            raise ValueError('The two walls cross in the middle: there is no corner between them')
        ways.append(_unit(toward))
    # where each wall ends along its own way: the corner of its square end that is nearest the other wall stands on the plane it runs to
    crossing = lambda mine, plane, way: _dot(_planes_meet(mine[0], mine[1], plane[0], plane[1], '')[0], way)
    short = lambda inside, outside, plane, way: min(crossing(inside, plane, way), crossing(outside, plane, way))
    if kind == 'corner to corner':
        back = gap / math.dist(*ways)
        ends = [crossing(in_a, in_b, ways[0]) - back, crossing(in_b, in_a, ways[1]) - back]
    else:
        over, under = (0, 1) if kind == KINDS[0] else (1, 0)
        planes = ((in_a, out_a), (in_b, out_b))
        lean = abs(_dot(ways[under], planes[over][0][0]))      # the gap is measured square to the covering wall
        ends = [0.0, 0.0]
        ends[over] = crossing(planes[over][0], planes[under][1], ways[over])
        ends[under] = short(*planes[under], planes[over][0], ways[under]) - gap / lean
    made = [_to_edge(solid, wall, way, along, end) for solid, wall, way, end in zip((raw['solid'], raw['other']), (a, b), ways, ends)]
    return {'first': made[0], 'second': made[1]}
