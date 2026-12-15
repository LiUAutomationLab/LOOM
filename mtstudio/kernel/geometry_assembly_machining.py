"""Machining done after the parts are put together (gap audit 2026-12-13, AS-121 and AS-122): a hole drilled through several parts at once, and a cut
across the parts chosen. Both take the parts where they stand and give them back in the same order, machined; the part files are not touched, so the
work is done in this assembly only, and each part says so in its property "Machined in assembly".
"""
from __future__ import annotations

import math

FIRST = ('simple', 'counterbore', 'countersink')
LAST = ('clearance', 'tapped')


def _noted(solid, text):
    properties = dict(solid.get('properties') or {})
    properties['Machined in assembly'] = '; '.join(filter(None, [properties.get('Machined in assembly'), text]))
    return {**solid, 'properties': properties}


def _parts(raw, what):
    parts = [solid for solid in raw.get('solids') or [] if solid is not None]
    if not parts:
        raise ValueError(f'{what} needs the parts (solids)')
    return parts


# ---------------------------------------------------------------- a hole through several parts
def op_hole_through_parts(raw):
    """`at`: clicks on the face the drill goes in. Each part on the line gets its own hole from where the line goes into it: the first one `first`
    (simple, counterbore or countersink), the middle ones a clearance hole, the last one `last` (clearance or tapped, `depth` deep, 0 through)."""
    from mtstudio.kernel.geometry_hardware import HOLES, hole_series
    from mtstudio.kernel.geometry_kernel import picked_point, shape_of
    parts = _parts(raw, 'A hole through parts')
    first, last = (str(raw.get(key) or allowed[0]).strip() for key, allowed in (('first', FIRST), ('last', LAST)))
    if first not in FIRST or last not in LAST:
        raise ValueError(f'first is one of {", ".join(FIRST)} and last one of {", ".join(LAST)}')
    size = str(raw.get('size') or 'M6').strip()
    depth = float(raw.get('depth') or 0.0)
    points = [picked_point(point) for point in raw.get('at') or []]
    if not points:
        raise ValueError('Click the face where the drill goes in (at)')
    jobs = [[] for _ in parts]      # for each part: (kind, entry point)
    counts = set()
    for point in points:
        way = _drill_way(parts, point)
        line = []
        for number, solid in enumerate(parts):
            spans = _through(shape_of(solid), point, way)
            if spans:
                line.append((spans[0][0], number))
        line.sort()
        if len(line) < 2:
            raise ValueError('The drill goes through one part only: give every part the hole goes through (solids), or use Hole wizard on the one part')
        counts.add(len(line))
        for place, (along, number) in enumerate(line):
            kind = first if place == 0 else 'tapped' if last == 'tapped' and place == len(line) - 1 else 'simple'
            entry = [p + along * w for p, w in zip(point, way)]
            jobs[number].append((kind, place == len(line) - 1, {'coordinates': entry, 'direction': [-c for c in way]}))
    made = []
    for solid, holes in zip(parts, jobs):
        if not holes:
            solid = dict(solid)
            solid['warnings'] = [*(solid.get('warnings') or []), 'The drill does not go through this part: take it out of the parts of this hole']
        for kind, end in sorted({(kind, end) for kind, end, _ in holes}):
            at = [spot for other, last_one, spot in holes if (other, last_one) == (kind, end)]
            solid = hole_series({'solid': solid, 'at': at, 'size': size, 'kind': kind, 'fit': str(raw.get('fit') or 'normal'), 'depth': depth if end else 0.0})
            solid = _noted(solid, f'{len(at)} x {size} {"clearance" if kind == "simple" else kind}')
        made.append(solid)
    return {'parts': made, 'count': len(points)}


def _drill_way(parts, point):
    """The way into the material from a click: against the face it points out of. A click with no direction takes the face of the part nearest to it."""
    if point.facing:
        size = math.hypot(*point.facing)
        return [-c / size for c in point.facing]
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from mtstudio.kernel.true_distance import distance as true_distance
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_frame import _end_face
    from mtstudio.kernel.geometry_kernel import shape_of
    vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex()
    nearest = min((shape_of(solid) for solid in parts), key=lambda shape: true_distance(vertex, shape).Value())
    _, normal = _end_face(nearest, list(point), None)
    return [-float(c) for c in normal]


def _through(shape, point, way):
    """Where a line from `point` runs inside a shape: [(in, out)] in metres along `way`, from just behind the point on."""
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
    from OCP.TopAbs import TopAbs_IN
    from OCP.gp import gp_Dir, gp_Lin, gp_Pnt
    finder = IntCurvesFace_ShapeIntersector()
    finder.Load(shape, 1e-7)
    finder.Perform(gp_Lin(gp_Pnt(*point), gp_Dir(*way)), -1e-4, 100.0)
    stops = sorted(finder.WParameter(i) for i in range(1, finder.NbPnt() + 1))
    inside = lambda t: BRepClass3d_SolidClassifier(shape, gp_Pnt(*[p + t * w for p, w in zip(point, way)]), 1e-7).State() == TopAbs_IN
    return [(low, high) for low, high in zip(stops, stops[1:]) if high - low > 1e-6 and inside((low + high) / 2)]


# ---------------------------------------------------------------- a cut across parts
def _sketch_tool(parts, profile, plane, depth, reverse):
    """The body the sketch cuts with, one for all the parts: each part on its own would turn the cut round when it lies behind the plane (as a cut in one
    part does), and the parts on either side would be cut in opposite directions. It is turned round only when every part lies behind."""
    from mtstudio.kernel.geometry_extrude_options import _empty_side, _profile_for_sketch
    from mtstudio.kernel.geometry_kernel import _transformed, _unit, sketch_extrude
    normal, origin = _unit(plane['normal'], 'Cut'), plane.get('origin') or [0.0, 0.0, 0.0]
    if depth:
        way = -depth if reverse else depth
        if all(_empty_side(part, plane, normal, way) for part in parts):
            way = -way
        return sketch_extrude(*_profile_for_sketch(profile, plane), way, naming='cutExtrude')
    ends = [sum((part['bounds'][3 * ((k >> i) & 1) + i] - origin[i]) * normal[i] for i in range(3)) for part in parts for k in range(8)]
    low, high = min(ends) - 1e-3, max(ends) + 1e-3
    return _transformed(sketch_extrude(*_profile_for_sketch(profile, plane), high - low, naming='cutExtrude'), kind='translate', vector=[c * low for c in normal])


def op_assembly_cut(raw):
    """The parts with `tools` (bodies) or a closed sketch taken out of each: the sketch on its plane, `depth` along the plane's normal (0: right through both
    ways; reverse turns it). A part the cut misses comes back as it was; a cut that misses them all, or takes a whole part away, is refused."""
    from mtstudio.kernel.geometry_kernel import KERNEL, shape_of
    parts = _parts(raw, 'An assembly cut')
    tools = [solid for solid in raw.get('tools') or [] if solid is not None]
    profile = raw.get('profile')
    if bool(tools) == bool(profile):
        raise ValueError('Give one of these: a closed sketch to cut with (profile), or the bodies to cut with (tools)')
    if profile and not isinstance(raw.get('plane'), dict):
        raise ValueError('The sketch needs its plane: take the plane of the same sketch')
    depth = float(raw.get('depth') or 0.0)
    if depth < 0:
        raise ValueError('depth is a length, not below 0: use reverse to cut the other way')
    if profile:
        tools = [_sketch_tool(parts, profile, raw['plane'], depth, raw.get('reverse') is True)]
    made, cut, volume = [], 0, lambda solid: _volume(shape_of(solid))
    for number, solid in enumerate(parts, 1):
        before, result = volume(solid), solid
        try:
            for tool in tools:
                if _meet(shape_of(result), shape_of(tool)):
                    result = KERNEL['booleanDifference'][3]({'target': result, 'tool': tool, 'bodies': 'keep all'})
                    result = result.get('solid', result)
        except ValueError as error:
            raise ValueError(f'Part {number}: {error}') from error
        left = volume(result)
        if left < 1e-6 * before:
            raise ValueError(f'The cut takes the whole of part {number} away: make it smaller, or leave that part out')
        if before - left > 1e-6 * before:
            result, cut = _noted(result, f'cut, {1e9 * (before - left):.4g} mm3 removed'), cut + 1
        else:
            result = solid
        made.append(result)
    if not cut:
        raise ValueError('The cut does not touch any of the parts')
    return {'parts': made, 'count': cut}


def _volume(shape):
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


def _meet(a, b):
    from mtstudio.kernel.geometry_kernel import _boolean_shape
    try:
        return _volume(_boolean_shape('intersection', a, b)) > 1e-15
    except ValueError:
        return False
