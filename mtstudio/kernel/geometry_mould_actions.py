"""What moves in a mould besides its two halves (gap audit 2026-12-13, TR-142): the angle pin that draws a side core out while the mould opens, and the lifter
that lets go of an undercut on the inside while the part is pushed out."""
from __future__ import annotations

import math

from mtstudio.kernel.geometry_model_options import _add, _cross, _dot, _mul, _sub, _unit
from mtstudio.kernel.geometry_mould_shutoff import _moved, held
from mtstudio.kernel.geometry_plastic_halves import common, flat_faces, volume_of

MM = 1000.0
STEEL = 2e-3      # least steel round a pin hole


def _made(kind, target, tool):
    from mtstudio.kernel.geometry_kernel import KERNEL
    result = KERNEL[kind][3]({'target': target, 'tool': tool})
    return result.get('solid', result)


# ---------------------------------------------------------------- angle pin
def op_angle_pin(raw):
    """A slanted pin in one half of the mould, through the side core: as the half goes up, the pin draws the side core out."""
    from mtstudio.kernel import geometry_construct as gc
    from mtstudio.kernel.geometry_frame import _span
    from mtstudio.kernel.geometry_kernel import _carry, _num, native_solid, shape_of, spec_of
    slider, half, other = raw['slider'], raw['half'], raw['other']
    made = spec_of(slider)
    if not isinstance(made, dict) or made.get('op') != 'mould_side_core' or made.get('part') != 'slider':
        raise ValueError('Angle pin: click the side core itself, as Side core made it')
    origin, up = gc.plane_of(raw['plane'], 'Parting plane')
    way, body, steel, under = list(made['way']), shape_of(slider), shape_of(half), shape_of(other)
    if sum(_span(steel, up)) < sum(_span(under, up)):
        up = _mul(-1, up)
    if abs(_dot(way, up)) > 1e-6:
        raise ValueError('Angle pin: the side core must slide square to the way the mould opens')
    angle, wide = float(raw['angle']), _num(raw['diameter'], 'diameter', positive=True)
    if not math.radians(5) - 1e-9 <= angle <= math.radians(25) + 1e-9:
        raise ValueError('Angle pin: the angle is from 5 to 25 degrees. Steeper, the pin jams')
    travel, gap = _num(raw.get('travel') or 0.0, 'travel', nonnegative=True), _num(raw['clearance'], 'clearance', nonnegative=True)
    least = float(made.get('travel') or 0.0)
    if travel and travel < least - 1e-9:
        raise ValueError(f'Angle pin: the side core must travel {least * MM:.1f} mm to clear the hole')
    travel = travel or least + 2e-3
    if held(steel, body, up) > 1e-8:      # steel of this half under the side core would take it along
        raise ValueError('Angle pin: there is steel of this half under the side core, so it cannot stay behind when the mould opens. Give Side core more steel round the hole (margin), '
                         'so that it reaches the parting plane, or hold the pin in the other half')
    across = _cross(up, way)
    low, high = _span(body, up)
    side, start, end = sum(_span(body, across)) / 2, made['beyond'], _span(body, way)[1]
    lean, round_ = math.tan(angle), (wide / 2 + gap) / math.cos(angle)
    need, room = (high - low) * lean + 2 * round_ + 2 * STEEL, end - start
    if need > room or wide + 2 * gap + 2 * STEEL > _span(body, across)[1] - _span(body, across)[0]:
        raise ValueError(f'Angle pin: a {wide * MM:g} mm pin at {math.degrees(angle):g} degrees needs {need * MM:.1f} mm of side core along the slide and {(wide + 2 * gap + 2 * STEEL) * MM:.1f} mm across. '
                         f'It has {room * MM:.1f} and {(_span(body, across)[1] - _span(body, across)[0]) * MM:.1f} mm. Use a thinner pin, or more steel round the mould and the side core')
    top = _span(steel, up)[1]
    first = (start + end) / 2 - (high - low) * lean / 2      # where the pin enters the top of the side core
    reach = (travel + gap / math.cos(angle)) / lean      # how far the mould opens until the pin has drawn the side core out and leaves it
    spot = lambda z: _add(_add(_mul(side, across), _mul(z, up)), _mul(first + (high - z) * lean, way))
    tip, floor = high - reach, _span(under, up)[0]
    if tip - 1e-3 < floor + STEEL:
        raise ValueError(f'Angle pin: to draw the side core {travel * MM:.1f} mm the pin reaches {reach * MM:.1f} mm down, through the other half. Use a larger angle, or more steel under the part (margin)')
    rod = lambda a, b, r: native_solid({'op': 'cylinder', 'start': spot(a), 'end': spot(b), 'radius': r})
    past = top + wide
    pin = rod(top - wide / 2 * math.sin(angle), tip, wide / 2)
    pin['properties'] = {'Mould part': 'Angle pin', 'Size': f'{wide * MM:g} x {(top - tip) / math.cos(angle) * MM:.0f} mm, {math.degrees(angle):g} deg'}
    hole = rod(past, floor - wide, wide / 2 + gap)
    slide = _carry(_made('booleanDifference', slider, hole), slider)
    slide['properties'] = {**(slider.get('properties') or {}), 'Travel': f'{travel * MM:.1f} mm', 'Mould opening to clear': f'{reach * MM:.1f} mm'}
    deep = rod(past, tip - 1e-3, wide / 2 + gap)
    return {'half': _carry(_made('booleanDifference', half, rod(past, low - wide, wide / 2)), half), 'other': _carry(_made('booleanDifference', other, deep), other), 'slider': slide, 'pin': pin}


# ---------------------------------------------------------------- lifter
def _inside(shape, point):
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.TopAbs import TopAbs_IN
    from OCP.gp import gp_Pnt
    return BRepClass3d_SolidClassifier(shape, gp_Pnt(*point), 1e-9).State() == TopAbs_IN


def _column(zone, up, way, across, lean, thick):
    """The slanted column a lifter is cut from: (its four corners in the plane of `way` and `up`, its start and its length along `across`)."""
    (near, far), (low, high), (left, right), floor, top = zone
    back = lambda z: near - (top - z) * lean      # through the wall at the top of the steel, so that no steel stays over the undercut
    front = lambda z: far + thick + (z - low) * lean
    spot = lambda x, z: _add(_add(_mul(x, way), _mul(z, up)), _mul(left, across))
    return [spot(back(floor), floor), spot(front(floor), floor), spot(front(top), top), spot(back(top), top)], _mul(right - left, across)


def _catch_by(body, steel, near, up):
    """The face that holds steel of this half, closest to a click on another face of the same catch: its under side and its front are the ones in sight."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_frame import _span
    spot, best = BRepBuilderAPI_MakeVertex(gp_Pnt(*near)).Vertex(), None
    for face, point, normal in flat_faces(body):
        if _dot(normal, up) < 1e-3 or not _inside(steel, _add(point, _mul(1e-5, up))):
            continue
        side = _cross(up, [0, 0, 1] if abs(up[2]) < 0.9 else [1, 0, 0])
        size = max(high - low for low, high in (_span(face, side), _span(face, _cross(up, side))))
        far = BRepExtrema_DistShapeShape(spot, face).Value()
        if far <= size and (best is None or far < best[0]):
            best = (far, face)
    if best is None:
        raise ValueError('Lifter: this half has no steel on that face, or on a catch close to it. Click a face of the catch, or the other half')
    return best[1]


def op_lifter(raw):
    """The steel over an undercut on the inside of a part, taken out of the mould half as a slanted bar: pushed up with the part, it moves away from the wall."""
    from mtstudio.kernel import geometry_construct as gc
    from mtstudio.kernel.geometry_frame import _span
    from mtstudio.kernel.geometry_kernel import _carry, _num, native_solid, shape_of
    half, part, steel, body = raw['half'], raw['part'], shape_of(raw['half']), shape_of(raw['part'])
    near = gc.picks(raw, 'at', 1)[0][0]
    face = gc.picked_face(body, near)
    _, up = gc.plane_of(raw['plane'], 'Parting plane')
    if held(steel, body, up) < held(steel, body, _mul(-1, up)):
        up = _mul(-1, up)      # the half leaves the way that fewer of the part's faces stand in: the other way round is up here
    if _dot(gc.surface_point(face, near)[1], up) < 1e-3 or not _inside(steel, _add(near, _mul(1e-5, up))):
        face = _catch_by(body, steel, near, up)
    angle, thick = float(raw['angle']), _num(raw['thickness'], 'thickness', positive=True)
    if not math.radians(3) - 1e-9 <= angle <= math.radians(20) + 1e-9:
        raise ValueError('Lifter: the angle is from 3 to 20 degrees')
    lean, ways = math.tan(angle), []
    for _, _, normal in flat_faces(body):
        if abs(_dot(normal, up)) < 1e-6 and all(_dot(normal, way) < 1 - 1e-6 for way in ways):
            ways.append(list(normal))
    best = None
    floor, top = _span(steel, up)
    for way in ways[:24]:
        across = _cross(up, way)
        (a, b), tall, sides = _span(face, way), _span(face, up), _span(face, across)
        travel = b - a + 5e-4      # off the undercut, and half a millimetre more
        if best is not None and travel >= best[0]:
            continue
        corners, long = _column(((a, b), tall, sides, floor - 1e-3, top + 1e-3), up, way, across, lean, thick)
        try:
            lifter = _made('booleanIntersection', half, native_solid({'op': 'extrude', 'coordinates': corners, 'vector': long}))
        except ValueError:
            continue
        shape = shape_of(lifter)
        if any(volume_of(common(_moved(shape, way, travel * k / 4), body)) > 1e-13 for k in range(1, 5)):
            continue
        away = _moved(shape, way, travel)
        if any(volume_of(common(_moved(away, up, -far), body)) > 1e-13 for far in (NEAR, (top - floor) / 4, (top - floor) / 2)):
            continue
        best = (travel, lifter, corners, long)
    if best is None:
        raise ValueError('Lifter: no way was found for the steel over this face to move off it. Make the lifter thinner, or look for something of the part that stands in its way')
    travel, lifter, corners, long = best
    rest = _carry(_made('booleanDifference', half, native_solid({'op': 'extrude', 'coordinates': corners, 'vector': long})), half)
    rest['properties'] = dict(half.get('properties') or {})
    left = held(shape_of(rest), body, _mul(-1, up))
    if left > 1e-8:
        rest['warnings'] = [f'{left * 1e6:.2f} mm2 of the part still holds on this half. Each undercut needs a lifter of its own']
    lifter = _carry(lifter, half)
    lifter['properties'] = {'Mould part': 'Lifter', 'Least ejector stroke': f'{travel / lean * MM:.1f} mm', 'Moves off the part': f'{travel * MM:.1f} mm'}
    lifter.pop('warnings', None)
    return {'half': rest, 'lifter': lifter, 'stroke': travel / lean}


NEAR = 1e-4
