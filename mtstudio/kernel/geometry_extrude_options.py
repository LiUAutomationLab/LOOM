"""Extrude options beyond a plain one-way extrusion, built on Open CASCADE: drafted (tapered) walls, a thin wall, and a cut that goes through the whole solid.

Each takes a closed profile (a sketch's exact loops or a polygon) and the plane it sits on, like Extrude does.
"""
from mtstudio.kernel.kernel_options import moved_shape
import math

TOLERANCE = 1e-9


def _loops_of(profile, plane):
    """(loops, unit normal): a sketch profile's own loops, or a polygon profile turned into line loops."""
    from mtstudio.kernel.geometry_kernel import _unit
    normal = _unit(plane['normal'], 'Extrusion')
    if 'loops' in profile:
        return profile['loops'], list(profile.get('normal') or normal)
    from mtstudio.kernel.geometry_extrusion import polygon_coordinates
    points = [list(p) for p in polygon_coordinates(profile['points'])]
    if points[0] == points[-1]:
        points = points[:-1]
    return [[{'kind': 'line', 'a': points[i], 'b': points[(i + 1) % len(points)]} for i in range(len(points))]], normal


def _face_normal(face):
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.TopAbs import TopAbs_REVERSED
    direction = BRepAdaptor_Surface(face).Plane().Axis().Direction()
    sign = -1.0 if face.Orientation() == TopAbs_REVERSED else 1.0
    return [sign * direction.X(), sign * direction.Y(), sign * direction.Z()]


def _make_drafted_extrude(s):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.LocOpe import LocOpe_DPrism
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt, gp_Trsf
    from mtstudio.kernel.geometry_kernel import _sketch_face
    face = _sketch_face(s['loops'], s['normal'])
    maker = LocOpe_DPrism(face, s['height'] / math.cos(s['angle']), s['angle'])   # the height is measured along the leaning wall: the solid is `height` tall
    shape = maker.Shape()
    if shape.IsNull():
        raise ValueError('The drafted extrusion could not be built: the angle may close the profile before the distance is reached. Use a smaller angle or distance.')
    here = _face_normal(face)
    if sum(a * b for a, b in zip(here, s['direction'])) < 0:   # it grew the other way from the one asked for: mirror it in the profile's plane
        origin = s['loops'][0][0]['a'] if s['loops'][0][0]['kind'] != 'circle' else s['loops'][0][0]['center']
        mirror = gp_Trsf()
        mirror.SetMirror(gp_Ax2(gp_Pnt(*origin), gp_Dir(*here)))
        shape = moved_shape(shape, mirror)
    return shape


def _make_thin_extrude(s):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from mtstudio.kernel.kernel_options import tuned_boolean
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset, BRepOffsetAPI_MakePipeShell  # noqa: F401  (Offset is the one used)
    from mtstudio.kernel.offset_safe import SafeOffset
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.GeomAbs import GeomAbs_Intersection
    from OCP.TopAbs import TopAbs_WIRE
    from OCP.TopExp import TopExp_Explorer
    from mtstudio.kernel.occ_compat import occ_wire
    from OCP.gp import gp_Vec
    from mtstudio.kernel.geometry_kernel import _sketch_face
    outer = _sketch_face(s['loops'][:1], s['normal'])
    offset = SafeOffset(outer, GeomAbs_Intersection)
    offset.Perform(-s['wall'])
    if not offset.IsDone() or offset.Shape().IsNull():
        raise ValueError('The wall is too thick for this profile: the inside disappears. Use a thinner wall.')
    explorer, wires = TopExp_Explorer(offset.Shape(), TopAbs_WIRE), []
    while explorer.More():
        wires.append(occ_wire(explorer.Current()))
        explorer.Next()
    if not wires:
        raise ValueError('The wall is too thick for this profile: the inside disappears. Use a thinner wall.')
    from mtstudio.kernel import history_naming
    vector = gp_Vec(*s['vector'])
    body = BRepPrimAPI_MakePrism(outer, vector, True)
    history_naming.record_prism('thin', body, outer)      # Round 4 PF-036: the walls named by the profile edges, outside and inside
    inside = BRepBuilderAPI_MakeFace(wires[0], True).Face()
    hollow = BRepPrimAPI_MakePrism(inside, vector, True)
    history_naming.record_prism('thinIn', hollow, inside)
    body, hollow = body.Shape(), hollow.Shape()
    cut = tuned_boolean(BRepAlgoAPI_Cut, body, hollow)
    if not cut.IsDone() or cut.Shape().IsNull():
        raise ValueError('The thin-wall extrusion could not be built')
    from mtstudio.kernel.geometry_kernel import _single_solid
    return _single_solid(cut.Shape(), 'Thin-wall extrusion')


def op_extrude_drafted(raw):
    """Extrude with the side walls leaning by an angle: positive narrows the solid as it grows, negative widens it. `distance` is the height."""
    from mtstudio.kernel.geometry_kernel import _num, _unit, native_solid
    distance, angle = _num(raw['distance'], 'distance'), _num(raw['angle'], 'angle')
    if abs(distance) <= TOLERANCE:
        raise ValueError('Extrusion requires a nonzero distance')
    if abs(angle) >= math.pi / 2 - 1e-6:
        raise ValueError('The draft angle must be smaller than 90 degrees')
    loops, normal = _loops_of(raw['profile'], raw['plane'])
    plane_normal = _unit(raw['plane']['normal'], 'Extrusion')
    direction = [c * (1 if distance > 0 else -1) for c in plane_normal]
    return native_solid({'op': 'drafted_extrude', 'loops': loops, 'normal': normal, 'direction': direction, 'height': abs(distance), 'angle': angle})


def op_extrude_thin(raw):
    """Extrude a closed profile into a wall `wall` thick, measured inward from the outline: an open tube, channel or tray wall without end caps on the sides."""
    from mtstudio.kernel.geometry_kernel import _num, _unit, native_solid
    distance, wall = _num(raw['distance'], 'distance'), _num(raw['wall'], 'wall')
    if abs(distance) <= TOLERANCE:
        raise ValueError('Extrusion requires a nonzero distance')
    if wall <= TOLERANCE:
        raise ValueError('The wall must be thicker than zero')
    loops, normal = _loops_of(raw['profile'], raw['plane'])
    plane_normal = _unit(raw['plane']['normal'], 'Extrusion')
    return native_solid({'op': 'thin_extrude', 'loops': loops, 'normal': normal, 'vector': [c * distance for c in plane_normal], 'wall': wall})


def op_extrude_cut_through_all(raw):
    """Cut the profile's shape out of a solid all the way through it: forward along the plane normal, backward, or both ways."""
    from mtstudio.kernel.geometry_kernel import _boolean, _num, _transformed, _unit, sketch_extrude
    solid = raw['solid']
    mode = str(raw.get('direction', 'both')).strip().lower()
    if mode not in ('forward', 'backward', 'both'):
        raise ValueError('Direction must be one of: forward, backward, both')
    bounds = solid.get('bounds')
    if not bounds:
        raise ValueError('The solid has no extent to cut through')
    origin, normal = raw['plane'].get('origin') or [0.0, 0.0, 0.0], _unit(raw['plane']['normal'], 'Extrusion')
    corners = [[bounds[i] for i in pick] for pick in ((0, 1, 2), (3, 1, 2), (0, 4, 2), (3, 4, 2), (0, 1, 5), (3, 1, 5), (0, 4, 5), (3, 4, 5))]
    along = [sum((c[i] - origin[i]) * normal[i] for i in range(3)) for c in corners]
    low, high = min(along), max(along)
    margin = max(high - low, 1e-3) * 0.1 + 1e-4
    start = min(low - margin, 0.0) if mode in ('backward', 'both') else 0.0
    end = max(high + margin, 0.0) if mode in ('forward', 'both') else 0.0
    if end - start <= TOLERANCE:
        side = 'forward' if mode == 'forward' else 'backward'
        raise ValueError(f'The solid is not on the {side} side of the profile plane, so there is nothing to cut that way. Choose the other direction or both.')
    tool = sketch_extrude(*_profile_for_sketch(raw['profile'], raw['plane']), end - start, naming='cutExtrude')
    tool = _transformed(tool, kind='translate', vector=[c * start for c in normal])
    return _boolean('difference')({'target': solid, 'tool': tool, 'bodies': True})   # a channel cut through a profile leaves two rails: both are kept


def op_extrude_cut(raw):
    """Cut a profile's shape into a solid to a depth: `distance` along the plane normal (negative goes the other way), or that far each way with direction "both ways"."""
    from mtstudio.kernel.geometry_kernel import _boolean, _num, _transformed, _unit
    distance = _num(raw['distance'], 'distance')
    if abs(distance) <= TOLERANCE:
        raise ValueError('A cut needs a depth that is not zero')
    from mtstudio.kernel.geometry_upto import flag
    if flag(raw.get('reverse')):   # the other way along the plane normal (the same as a negative distance)
        distance = -distance
    mode = str(raw.get('direction', 'one way')).strip().lower()
    if mode not in ('one way', 'both ways'):
        raise ValueError('Direction must be one of: one way, both ways')
    normal = _unit(raw['plane']['normal'], 'Extrusion')
    profile, plane = _profile_for_sketch(raw['profile'], raw['plane'])
    from mtstudio.kernel.geometry_kernel import sketch_extrude
    if mode == 'one way' and _empty_side(raw['solid'], raw['plane'], normal, distance):
        # a sketch on a face has its normal pointing out of the part, so the cut went up into the air and removed nothing (sketch pass 7):
        # as in SolidWorks, a cut from a face goes into the material. Only a side with no material at all is turned round.
        distance = -distance
    if mode == 'both ways':
        tool = _transformed(sketch_extrude(profile, plane, 2 * abs(distance), naming='cutExtrude'), kind='translate', vector=[-c * abs(distance) for c in normal])
    else:
        tool = sketch_extrude(profile, plane, distance, naming='cutExtrude')     # Round 4 PF-036: its faces are a cut's, not an extrude's
    return _boolean('difference')({'target': raw['solid'], 'tool': tool, 'bodies': True})   # a cut that splits the part keeps every piece


def _empty_side(solid, plane, normal, distance):
    """True when the solid has nothing on the side of the plane the cut goes to (it lies wholly behind it) but has something on the other."""
    bounds = (solid or {}).get('bounds')
    if not bounds or len(bounds) < 6:
        return False
    origin = plane.get('origin') or [0.0, 0.0, 0.0]
    corners = [[bounds[i] for i in pick] for pick in ((0, 1, 2), (3, 1, 2), (0, 4, 2), (3, 4, 2), (0, 1, 5), (3, 1, 5), (0, 4, 5), (3, 4, 5))]
    along = [sum((c[i] - origin[i]) * normal[i] for i in range(3)) * (1 if distance > 0 else -1) for c in corners]
    reach = max(abs(a) for a in along) or 1.0
    return max(along) <= 1e-4 * reach + TOLERANCE and min(along) < -TOLERANCE


def op_revolve_cut(raw):
    """Cut the solid a profile sweeps out when it turns about an axis (a groove, a bore, a turned neck)."""
    from mtstudio.kernel.geometry_kernel import _boolean, op_revolve
    tool = op_revolve({'profile': raw['profile'], 'axis': raw['axis'], 'angle': raw['angle']})
    return _boolean('difference')({'target': raw['solid'], 'tool': tool, 'bodies': True})   # a cut that splits the part keeps every piece


def _profile_for_sketch(profile, plane):
    """A profile in the sketch form (loops and normal), whichever form it arrived in."""
    loops, normal = _loops_of(profile, plane)
    return ({**profile, 'loops': loops, 'normal': normal} if 'loops' not in profile else profile), plane
