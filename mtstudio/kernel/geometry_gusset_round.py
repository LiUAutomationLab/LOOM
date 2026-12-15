"""A gusset that fits a round tube (gap audit 2026-12-13, TR-015).

Gusset takes two clicks on faces. On a round face the plate lies in the plane through the axis of the tube, where the tube's side is a straight line, so the
triangle is found as between two flat faces; its edge is then cut to the round of the tube over the thickness of the plate, with no gap under its corners.
Tube on plate: the plate also stands square on the flat face. Tube on tube: the two axes must lie in one plane.
"""
from __future__ import annotations

import math


def _face(solid, pick, name):
    """The face clicked: {'pick', 'flat': (normal, point)} or {'pick', 'round': (axis point, axis direction, radius, its span along the axis)}."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane
    from OCP.TopAbs import TopAbs_REVERSED
    from mtstudio.kernel.geometry_frame import _dot, _face_corners, _sub, _unit
    from mtstudio.kernel.geometry_kernel import _face_normal, _facing_of, _point, _select_faces, build_shape, spec_of
    near = [list(_point(pick, name))]
    faces = _select_faces(build_shape(spec_of(solid)), '', near, _facing_of([pick]))
    if len(faces) != 1:
        raise ValueError(f'{name}: click on one face of the part (the point names {len(faces)} faces)')
    face = faces[0]
    surface = BRepAdaptor_Surface(face)
    if surface.GetType() == GeomAbs_Plane:
        place = surface.Plane().Location()
        return {'pick': near[0], 'face': face, 'flat': (_unit(list(_face_normal(face))), [place.X(), place.Y(), place.Z()])}
    if surface.GetType() != GeomAbs_Cylinder:
        raise ValueError(f'{name}: that face is neither flat nor a round tube; a gusset fits those two')
    cylinder = surface.Cylinder()
    if (face.Orientation() == TopAbs_REVERSED) == cylinder.Position().Direct():
        raise ValueError(f'{name}: click the outside of the tube, not its bore')
    place, way = cylinder.Axis().Location(), cylinder.Axis().Direction()
    place, way = [place.X(), place.Y(), place.Z()], [way.X(), way.Y(), way.Z()]
    ends = [_dot(_sub(p, place), way) for p in _face_corners(face)]
    return {'pick': near[0], 'face': face, 'round': (place, way, cylinder.Radius(), (min(ends), max(ends)))}


def _plane(a, b):
    """The unit normal of the gusset's plane and a point on it."""
    from mtstudio.kernel.geometry_frame import _cross, _dot, _mul, _sub, _unit
    one, two = (a, b) if 'round' in a else (b, a)
    place, way = one['round'][:2]
    out = _sub(one['pick'], place)
    out = _unit(_sub(out, _mul(_dot(out, way), way)))      # from the axis toward the click
    if 'flat' in two:
        normal = two['flat'][0]
        lean = _cross(way, normal)
        if math.sqrt(_dot(lean, lean)) < 1e-6:      # the tube stands square on the plate: any side of it will do, the one that was clicked
            return _unit(_cross(way, out)), place
        if abs(_dot(way, normal)) < 1e-6:
            raise ValueError('The tube lies along the flat face: there is no corner between them for a gusset')
        return _unit(lean), place
    place_2, way_2 = two['round'][:2]
    across = _cross(way, way_2)
    if math.sqrt(_dot(across, across)) < 1e-6:
        raise ValueError('The two tubes are parallel: there is no corner between them for a gusset')
    across = _unit(across)
    off = abs(_dot(_sub(place_2, place), across))
    if off > 1e-4:
        raise ValueError(f'The middle lines of the two tubes pass {1000 * off:.3g} mm from each other: a flat gusset fits tubes whose middle lines lie in one plane')
    return across, place


def _line(side, normal, on):
    """(point, direction, way out of the part) of the straight line where the gusset's plane meets a face."""
    from mtstudio.kernel.geometry_frame import _add, _cross, _dot, _mul, _planes_meet, _sub, _unit
    if 'flat' in side:
        out, place = side['flat']
        point, way = _planes_meet(out, place, normal, on, 'the gusset has no edge on that face')
        return point, way, out
    place, way, radius, _ = side['round']
    out = _unit(_cross(way, normal))
    if _dot(out, _sub(side['pick'], place)) < 0:
        out = _mul(-1.0, out)
    return _add(place, _mul(radius, out)), way, out


def _reach(side, start, way):
    from mtstudio.kernel.geometry_frame import _dot, _face_corners, _sub
    if 'flat' in side:
        return max(_dot(_sub(p, start), way) for p in _face_corners(side['face']))
    place, axis, _, span = side['round']
    return max(_dot(_sub([p + end * a for p, a in zip(place, axis)], start), way) for end in span)


def round_wrap(impl):
    """gussetAtFaces, with a round tube on one side or on both."""
    def run(raw):
        from mtstudio.kernel.geometry_frame import _add, _dot, _mm, _mul, _sub, _unit
        from mtstudio.kernel.geometry_kernel import _num, native_solid, op_assign_material, shape_of
        from mtstudio.kernel.geometry_plate_parts import plate_properties
        a, b = _face(raw['solid'], raw['faceA'], 'faceA'), _face(raw.get('other') or raw['solid'], raw['faceB'], 'faceB')
        if 'flat' in a and 'flat' in b:
            return impl(raw)
        thickness, clip = _num(raw.get('thickness', 0.006), 'thickness', positive=True), _num(raw.get('clip', 0.01), 'clip', nonnegative=True)
        for side in (a, b):
            if 'round' in side and thickness >= 2 * side['round'][2]:
                raise ValueError(f"The plate is {_mm(thickness)} mm thick and the tube {_mm(2 * side['round'][2])} mm wide: the gusset must be thinner than the tube")
        normal, on = _plane(a, b)
        (at_a, way_a, out_a), (at_b, way_b, out_b) = _line(a, normal, on), _line(b, normal, on)
        facing = _dot(way_a, way_b)
        apart = _sub(at_b, at_a)
        corner = _add(at_a, _mul((_dot(apart, way_a) - facing * _dot(apart, way_b)) / (1 - facing * facing), way_a))
        leg_a = way_a if _dot(way_a, out_b) > 0 else _mul(-1.0, way_a)      # along each face, away from the other part
        leg_b = way_b if _dot(way_b, out_a) > 0 else _mul(-1.0, way_b)
        length_b = _num(raw.get('legB', 0.0), 'legB', nonnegative=True) or max(0.01, _reach(b, corner, leg_b) - 0.005)
        length_a = _num(raw.get('legA', 0.0), 'legA', nonnegative=True) or max(0.01, min(2 * length_b, _reach(a, corner, leg_a) - 0.005))
        if clip >= min(length_a, length_b):
            raise ValueError('The clip must be shorter than both legs of the gusset')
        sink = [side['round'][2] - math.sqrt(side['round'][2] ** 2 - thickness ** 2 / 4) if 'round' in side else 0.0 for side in (a, b)]
        into = lambda point, way, out, deep: _add(point, _mul(-deep / _dot(way, out), way))      # on past the line of a face, along the other edge
        far_a, far_b = _add(corner, _mul(length_a, leg_a)), _add(corner, _mul(length_b, leg_b))
        edge = _unit(_sub(far_b, far_a))
        outline = [into(far_a, edge, out_a, sink[0]), into(far_b, _mul(-1.0, edge), out_b, sink[1])]
        if clip:
            low, high = _add(corner, _mul(clip, leg_b)), _add(corner, _mul(clip, leg_a))
            edge = _unit(_sub(high, low))
            outline += [into(low, edge, out_b, sink[1]), into(high, _mul(-1.0, edge), out_a, sink[0])]
        else:
            outline.append(into(into(corner, leg_b, out_a, sink[0]), leg_a, out_b, sink[1]))
        tubes = [{'start': _add(side['round'][0], _mul(-10.0, side['round'][1])), 'end': _add(side['round'][0], _mul(10.0, side['round'][1])), 'radius': side['round'][2]} for side in (a, b) if 'round' in side]
        solid = native_solid({'op': 'gusset_round', 'outline': outline, 'normal': normal, 'thickness': thickness, 'tubes': tubes})
        solid['properties'] = plate_properties(shape_of(solid), thickness, 'gusset, cut to the tube', normal)
        material = str(raw.get('material') or '').strip()
        return op_assign_material({'solid': solid, 'material': material}) if material else solid
    return run


def make_round_gusset(s):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.gp import gp_Pnt, gp_Vec
    from mtstudio.kernel.geometry_frame import _add, _mul
    from mtstudio.kernel.geometry_kernel import _boolean_shape, _single_solid, build_shape
    polygon = BRepBuilderAPI_MakePolygon()
    for p in s['outline']:
        polygon.Add(gp_Pnt(*_add(p, _mul(-s['thickness'] / 2, s['normal']))))
    polygon.Close()
    shape = BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(polygon.Wire(), True).Face(), gp_Vec(*_mul(s['thickness'], s['normal']))).Shape()
    for tube in s['tubes']:
        shape = _boolean_shape('difference', shape, build_shape({'op': 'cylinder', **tube}))
    return _single_solid(shape, 'Gusset')
