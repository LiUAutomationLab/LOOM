"""Copies of a part along a curve (Component pattern, kind curve): where each copy goes, as a rigid move of the first part.

The first part stands where it is; copy i is moved the way the curve goes from its start to a distance i steps further on. With `follow` it also turns
with the curve. The turn is carried along in small steps, so a chain link keeps its upright side all the way round a closed loop (one shortest turn
from the start flips it over where the curve runs back). Closed curve, no spacing: count parts evenly all round, the last one step from the first."""
from __future__ import annotations

import math

SMALL = 1e-6      # metres: a curve whose ends are this close is closed


def curve_moves(curve, count, spacing=0.0, follow=True, reverse=False):
    """The moves (gp_Trsf) of copies 1 to count - 1 along a Curve value."""
    from OCP.BRepAdaptor import BRepAdaptor_CompCurve
    from OCP.GCPnts import GCPnts_AbscissaPoint
    from OCP.gp import gp_Pnt, gp_Quaternion, gp_Trsf, gp_Vec
    from mtstudio.kernel.geometry_construct import curve_wire
    spine = BRepAdaptor_CompCurve(curve_wire(curve))
    length = GCPnts_AbscissaPoint.Length_s(spine)
    if length < SMALL:
        raise ValueError('Component pattern: the curve has no length')

    def at(distance):
        along = length - distance if reverse else distance
        parameter = GCPnts_AbscissaPoint(spine, min(max(along, 0.0), length), spine.FirstParameter()).Parameter()
        point, way = gp_Pnt(), gp_Vec()
        spine.D1(parameter, point, way)
        if way.Magnitude() < 1e-12:
            raise ValueError('Component pattern: the curve has no direction at one of the copies')
        return point, (way.Normalized().Reversed() if reverse else way.Normalized())
    closed = at(0.0)[0].Distance(at(length)[0]) < SMALL
    step = spacing or length / (count if closed else count - 1)
    far = step * (count - 1)
    if far > length + SMALL or (closed and far > length - SMALL):
        fits = int(math.floor((length - (SMALL if closed else -SMALL)) / step)) + 1
        raise ValueError(f'Component pattern: {count} parts {1000 * step:g} mm apart run past the end of the curve, which is {1000 * length:.6g} mm long: {fits} fit')
    start, tangent = at(0.0)
    turned, moves, pieces = gp_Quaternion(), [], max(1, math.ceil(96 / (count - 1)))
    for number in range(1, count):
        for piece in range(1, pieces + 1):
            here, now = at(step * (number - 1 + piece / pieces))
            if tangent.Angle(now) > math.pi - 1e-6:
                raise ValueError('Component pattern: the curve turns straight back on itself, so the copies have no side to turn to')
            turned = gp_Quaternion(tangent, now) * turned
            tangent = now
        move = gp_Trsf()
        if follow:      # about the start point, then to the place on the curve
            move.SetRotation(turned)
            swung = start.Transformed(move)
            move.SetTranslationPart(gp_Vec(swung, here))
        else:
            move.SetTranslation(gp_Vec(start, here))
        moves.append(move)
    return moves
