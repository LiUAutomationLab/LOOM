"""Plates of a weldment as parts of their own: their sizes for the cut list, and end caps and base plates that stay bodies of their own
(audit TR-011 and TR-024, 2026-12-13).

A cap or a base plate was fused into its member: the plate got no line in any list and the member was weighed with it (an SHS leg of 861 mm read 3.681 kg with
its foot). With `separate` the member stays what is sawn and the plate is a body beside it: Stock PL 10, its blank width and length, its own mass.
"""
from __future__ import annotations

import math


def blank_size(points):
    """(longer, shorter) side of the smallest rectangle round flat points [(u, v)]: the plate it is cut from. One side of it lies along a side of the outline."""
    ordered = sorted({(round(u, 9), round(v, 9)) for u, v in points})

    def half(rows):
        out = []
        for p in rows:
            while len(out) > 1 and (out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0]) <= 0:
                out.pop()
            out.append(p)
        return out[:-1]
    hull = half(ordered) + half(ordered[::-1])
    best = None
    for a, b in zip(hull, hull[1:] + hull[:1]):
        size = math.dist(a, b)
        if size <= 1e-9:
            continue
        u = ((b[0] - a[0]) / size, (b[1] - a[1]) / size)
        along, across = ([p[0] * d[0] + p[1] * d[1] for p in hull] for d in (u, (-u[1], u[0])))
        sides = sorted((max(along) - min(along), max(across) - min(across)), reverse=True)
        rank = (round(sides[0] * sides[1], 10), sides[0])      # of equal areas (any side of a triangle) the one that is least long
        if best is None or rank < best[0]:
            best = (rank, sides)
    if best is None:
        raise ValueError('The plate has no size')
    return best[1]


def plate_properties(shape, thickness, what, normal=None):
    """The cut-list properties of a flat plate, measured on its body: its stock by the thickness, and the blank it is cut from."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from mtstudio.kernel.geometry_frame import _dot, _mm
    from mtstudio.kernel.geometry_kernel import _face_normal, _unique_edges, _unique_faces
    from mtstudio.kernel.geometry_surface_recipes import area
    from mtstudio.kernel.sketch import plane_basis
    if normal is None:
        flat = [(area(face), _face_normal(face)) for face in _unique_faces(shape)]
        normal = max((row for row in flat if row[1] is not None), key=lambda row: row[0])[1]
    u, v, _ = plane_basis(list(normal))
    points = []
    for edge in _unique_edges(shape):
        curve = BRepAdaptor_Curve(edge)
        first, last = curve.FirstParameter(), curve.LastParameter()
        for step in range(33):
            p = curve.Value(first + (last - first) * step / 32)
            points.append((_dot((p.X(), p.Y(), p.Z()), u), _dot((p.X(), p.Y(), p.Z()), v)))
    length, width = blank_size(points)
    return {'Stock': f'PL {_mm(thickness)}', 'Cut length': f'{length * 1000:.1f} mm', 'End cuts': what, 'Plate': f'{length * 1000:.1f} x {width * 1000:.1f} x {_mm(thickness)} mm'}


def member_end(base, s):
    """(face, normal) of the end a point names. The middle of a hollow end counts as that end, and a point on the rim of an end is the end, not the side of
    the member beside it (audit TR-013: "No face near the point" for the centre of a tube's end)."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.BRepTools import BRepTools
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_frame import _base_member, _dot, _end_face, _span, _sub, _unit
    from mtstudio.kernel.geometry_kernel import _face_normal, _unique_faces
    member = _base_member(s['solid'])
    axis = _unit(_sub(member['end'], member['start'])) if member else None
    facing = s.get('facing') or getattr(s['at'], 'facing', None)
    problem = None
    try:
        face, normal = _end_face(base, s['at'], facing)
        if facing or axis is None or abs(_dot(normal, axis)) > 0.1:
            return face, normal
    except ValueError as error:
        face, problem = None, error
    vertex, ends = BRepBuilderAPI_MakeVertex(gp_Pnt(*s['at'])).Vertex(), []
    for found in _unique_faces(base):
        way = _face_normal(found)
        if way is None or axis is not None and abs(_dot(way, axis)) <= 0.1:
            continue
        away = BRepExtrema_DistShapeShape(vertex, BRepBuilderAPI_MakeFace(BRepTools.OuterWire_s(found), True).Face())      # the end with its opening filled in
        if away.IsDone():
            ends.append((away.Value(), found, way))
    best = min(ends, key=lambda row: row[0], default=None)
    near = 0.02 * max(high - low for low, high in (_span(base, way) for way in ((1, 0, 0), (0, 1, 0), (0, 0, 1))))
    if best is not None and best[0] <= (near if problem else 1e-6):
        return best[1], best[2]
    if problem:
        raise problem
    raise ValueError('The point is not at an end of the member: click the end face')


def _length_again(member, result):
    """The member's Cut length measured again after a cap took the end of it."""
    from mtstudio.kernel.geometry_frame import _base_member, _cut_length, _sub, _unit
    from mtstudio.kernel.geometry_kernel import spec_of
    base, props = _base_member(spec_of(member)), dict(member.get('properties') or {})
    if base is not None and props.get('Cut length'):
        props['Cut length'] = f"{_cut_length(result, {'axis': _unit(_sub(base['end'], base['start']))}) * 1000:.1f} mm"
    return props


def _wanted(value):
    return value is True or str(value).strip().lower() == 'true'


def _plate(spec, raw, what, notes=''):
    from mtstudio.kernel.geometry_kernel import native_solid, op_assign_material, shape_of
    plate = native_solid(spec)
    plate['properties'] = {**plate_properties(shape_of(plate), spec['thickness'], what), **({'Holes': notes} if notes else {})}
    material = str(raw.get('plateMaterial') or '').strip() or str(raw['solid'].get('material') or '').strip()
    return op_assign_material({'solid': plate, 'material': material}) if material else plate


def cap_wrap(impl):
    """endCap with `separate`: the member (cut back where the cap takes its end) and the cap."""
    def run(raw):
        from mtstudio.kernel.geometry_frame import _wall_at_end
        from mtstudio.kernel.geometry_kernel import _carry, native_solid, shape_of
        from OCP.BRepTools import BRepTools
        fused = impl(raw)
        spec = {**fused['build'], 'op': 'end_cap_plate'} if 'build' in fused else None
        if not _wanted(raw.get('separate')):
            return {'solid': fused, 'plate': _plate(spec, raw, 'cap')}
        member = raw['solid']
        if spec['direction'] == 'internal' and not spec.get('offset') and not spec.get('offset_ratio'):      # set into the bore: it can only be as big as the bore
            face, _ = member_end(shape_of(member), spec)
            spec = {**spec, 'offset': _wall_at_end(face, BRepTools.OuterWire_s(face))}
        plate = _plate(spec, raw, 'cap')
        if spec['direction'] == 'outward':
            return {'solid': member, 'plate': plate}
        kept = native_solid({'op': 'boolean', 'kind': 'difference', 'a': member['build'], 'b': plate['build'], 'bodies': True})
        result = _carry(kept, member)
        result['properties'] = _length_again(member, result)
        return {'solid': result, 'plate': plate}
    return run


def foot_wrap(impl):
    """basePlate with `separate`: the member as it was, and the plate."""
    def run(raw):
        fused = impl(raw)
        spec = {**fused['build'], 'op': 'base_plate_plate'}
        notes = f"4 x {spec['hole'] * 1000:g} mm" if spec.get('hole') else ''
        plate = _plate(spec, raw, 'base plate', notes)
        return {'solid': raw['solid'] if _wanted(raw.get('separate')) else fused, 'plate': plate}
    return run


def gusset_wrap(impl):
    """gusset and gussetAtFaces: the blank of the triangle in its properties, as every plate has."""
    def run(raw):
        from mtstudio.kernel.geometry_kernel import shape_of
        result = impl(raw)
        props = dict(result.get('properties') or {})
        props['Plate'] = plate_properties(shape_of(result), result['build']['thickness'], 'gusset')['Plate']
        return {**result, 'properties': props}
    return run


def make_cap_plate(s):
    from mtstudio.kernel.geometry_frame import _cap_plate
    from mtstudio.kernel.geometry_kernel import build_shape
    return _cap_plate(build_shape(s['solid']), s)


def make_foot_plate(s):
    from mtstudio.kernel.geometry_frame import _foot_plate
    from mtstudio.kernel.geometry_kernel import build_shape
    return _foot_plate(build_shape(s['solid']), s)
