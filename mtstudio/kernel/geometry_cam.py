"""A disc cam from a table of angle and lift (gap audit 2026-12-13, TR-099). The follower slides along a line through the cam's axis and moves by the lift of the
table while the cam turns; between two rows it moves by the motion law. The outline is worked out for the follower that rides on it: a roller, a point (knife) or
a flat face, the same three as CamFollower."""
from __future__ import annotations

import math

MM = 1000.0
LAWS = ('cycloidal', 'harmonic', 'straight')
FOLLOWERS = ('roller', 'knife', 'flat')
STEPS = 360


def lift_at(rows, law, angle):
    """(lift, its first and its second derivative by the angle) of the table [(angle, lift)] (radians, metres), once round, at `angle`."""
    turn = 2 * math.pi
    first = rows[0][0]
    angle = first + (angle - first) % turn
    closed = [*rows, (first + turn, rows[0][1])]
    for (a, low), (b, high) in zip(closed, closed[1:]):
        if a <= angle <= b and b > a:
            width, rise = b - a, high - low
            t = (angle - a) / width
            if law == 'straight':
                return low + rise * t, rise / width, 0.0
            if law == 'harmonic':      # a half turn of a circle: even, with a jolt at the ends
                return low + rise * (1 - math.cos(math.pi * t)) / 2, rise / width * math.pi * math.sin(math.pi * t) / 2, rise / width ** 2 * math.pi ** 2 * math.cos(math.pi * t) / 2
            # cycloidal: starts and stops without a jolt
            return (low + rise * (t - math.sin(turn * t) / turn), rise / width * (1 - math.cos(turn * t)), rise / width ** 2 * turn * math.sin(turn * t))
    return closed[-1][1], 0.0, 0.0


def outline(rows, law, base, follower, roller, steps=STEPS):
    """The cam's outline [(x, y)] at angle 0. The follower stands on the X direction; the cam turns counter-clockwise, so the part of it that meets the
    follower at the cam angle a lies at -a. Refused where a roller is too big for the outline, or a flat face would need a hollow."""
    points = []
    for k in range(steps):
        angle = 2 * math.pi * k / steps
        lift, speed, gain = lift_at(rows, law, angle)
        cos, sin = math.cos(-angle), math.sin(-angle)
        if follower == 'flat':      # the face stands square to its line at r; it touches the cam `speed` beside the line
            r = base + lift
            if r + gain <= 1e-6:
                raise ValueError(f'A flat follower cannot follow this table at {math.degrees(angle):.0f} deg: take a larger base radius or a slower rise')
            across = -speed      # the way the touching point stands off the line
        else:
            r, across = base + lift + (roller if follower == 'roller' else 0.0), 0.0
            if follower == 'roller':
                # the middle of the roller goes along p(a) = r(a) at -a; its path bends with radius rho, and the outline lies one roller inside
                bend = (r * r + speed * speed) ** 1.5 / (r * r + 2 * speed * speed - r * gain) if abs(r * r + 2 * speed * speed - r * gain) > 1e-15 else math.inf
                if 0 < bend <= roller:
                    raise ValueError(f'The roller is too big for the cam at {math.degrees(angle):.0f} deg: there the path bends with {MM * bend:.3g} mm. Take a smaller roller or a larger base radius')
                size = math.hypot(r, speed)
                r, across = r - roller * r / size, -roller * speed / size
        points.append((r * cos - across * sin, r * sin + across * cos))
    return points


def _table(raw):
    angles, lifts = [float(v) for v in raw.get('angles') or []], [float(v) for v in raw.get('lifts') or []]
    if len(angles) != len(lifts) or len(angles) < 2:
        raise ValueError('Cam: give as many angles as lifts, two or more')
    if any(b - a < math.radians(0.1) for a, b in zip(angles, angles[1:])) or angles[-1] - angles[0] >= 2 * math.pi - math.radians(0.1):
        raise ValueError('Cam: the angles go up, from the first to less than one turn after it (360 deg is the first row again)')
    if min(lifts) < -1e-12:
        raise ValueError('Cam: a lift is 0 or more: the base radius is where the follower stands lowest')
    return list(zip(angles, lifts))


def op_disc_cam(raw):
    """The cam on an axis line, its first side on the start."""
    from mtstudio.kernel.geometry_kernel import _num
    from mtstudio.kernel.geometry_pulleys import made
    rows, law, follower = _table(raw), str(raw.get('law') or LAWS[0]), str(raw.get('follower') or FOLLOWERS[0])
    if law not in LAWS or follower not in FOLLOWERS:
        raise ValueError(f'law is one of {", ".join(LAWS)}, follower one of {", ".join(FOLLOWERS)}')
    base, width = _num(raw.get('baseRadius') or 0.02, 'baseRadius', positive=True), _num(raw.get('width') or 0.01, 'width', positive=True)
    roller, bore = (_num(raw.get('rollerRadius') or 0.005, 'rollerRadius', positive=True) if follower == 'roller' else 0.0), float(raw.get('bore') or 0.0)
    if bore < 0 or bore >= 2 * base - 1e-6:
        raise ValueError(f'The bore has to be smaller than the base circle, {2 * MM * base:g} mm')
    outline(rows, law, base, follower, roller)
    said = []
    # the angle between the follower's way and the push of the cam: above 30 degrees a sliding follower jams (the usual limit)
    if follower != 'flat':
        worst = max(((math.atan2(abs(speed), base + lift + roller), angle) for angle in (2 * math.pi * k / STEPS for k in range(STEPS)) for lift, speed, _ in [lift_at(rows, law, angle)]))
        if worst[0] > math.radians(30) + 1e-9:
            said.append(f'The pressure angle is {math.degrees(worst[0]):.0f} deg at {math.degrees(worst[1]):.0f} deg; over 30 deg a follower that slides tends to jam: take a larger base radius or a longer rise')
    if law == 'straight' and len({lift for _, lift in rows}) > 1:
        said.append('A straight law knocks at each row of the table: the follower changes speed at once there')
    top = max(lift for _, lift in rows)
    return made(raw, {'op': 'disc_cam', 'rows': [list(row) for row in rows], 'law': law, 'follower': follower, 'base': base, 'roller': roller, 'width': width, 'bore': bore},
                {'Description': f'Disc cam, lift {MM * top:g} mm, base radius {MM * base:g} mm', 'Lift': f'{MM * top:g} mm', 'Motion law': law,
                 'Follower': follower + (f', radius {MM * roller:g} mm' if roller else '')}, said)


def make_cam(s):
    """Build op disc_cam: one smooth closed curve through the outline, pushed out along the axis."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeWire
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.GeomAPI import GeomAPI_Interpolate
    from OCP.gp import gp_Pnt, gp_Vec
    from mtstudio.kernel.geometry_family_shapes import _cut, _rod
    from mtstudio.kernel.geometry_pulleys import placed
    from mtstudio.kernel.occ_compat import harray1_pnt
    points = outline([tuple(row) for row in s['rows']], s['law'], s['base'], s['follower'], s['roller'])
    if s['law'] == 'straight':      # corners stay corners
        wire = BRepBuilderAPI_MakePolygon()
        for x, y in points:
            wire.Add(gp_Pnt(x, y, 0))
        wire.Close()
        wire = wire.Wire()
    else:
        array = harray1_pnt(1, len(points))
        for k, (x, y) in enumerate(points, 1):
            array.SetValue(k, gp_Pnt(x, y, 0))
        curve = GeomAPI_Interpolate(array, True, 1e-9)
        curve.Perform()
        if not curve.IsDone():
            raise ValueError('The outline of the cam could not be drawn')
        # in eight pieces: round one closed curve the kernel's distance misses the side of the cam, and a roller on it got a wrong lift (2026-12-14)
        curve, wire = curve.Curve(), BRepBuilderAPI_MakeWire()
        first, size = curve.FirstParameter(), (curve.LastParameter() - curve.FirstParameter()) / 8
        for k in range(8):
            wire.Add(BRepBuilderAPI_MakeEdge(curve, first + k * size, first + (k + 1) * size).Edge())
        wire = wire.Wire()
    shape = BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(wire, True).Face(), gp_Vec(0, 0, s['width'])).Shape()
    if s['bore']:
        shape = _cut(shape, _rod(s['bore'] / 2, -0.001, s['width'] + 0.001))
    return placed(shape, s, 'Cam')
