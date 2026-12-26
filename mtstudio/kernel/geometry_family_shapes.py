"""The shapes of the standard families (geometry_standard_families), in millimetres along +Z from the origin, then scaled and placed.

Simplified on purpose: threads are plain cylinders, the lugs of a retaining ring are square, a seal is one ring of its outside sizes, and a bearing's balls
reach a little into its rings, which makes it one body."""
from __future__ import annotations

import math


def make_family(s):
    """Build op standard_family."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.gp import gp_Ax3, gp_Dir, gp_Pnt, gp_Trsf
    from mtstudio.kernel.geometry_kernel import _single_solid
    return _single_solid(_placed(_SHAPES[s['family']](s['row'], s['length'], s['size']), s['origin'], s['axis']), 'Standard part')


def _placed(shape, origin, axis):
    """A shape drawn in millimetres along +Z, in metres along `axis` from `origin`."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.gp import gp_Ax3, gp_Dir, gp_Pnt, gp_Trsf
    scale, place = gp_Trsf(), gp_Trsf()
    scale.SetScale(gp_Pnt(0, 0, 0), 0.001)
    place.SetTransformation(gp_Ax3(gp_Pnt(*origin), gp_Dir(*axis)), gp_Ax3())
    return BRepBuilderAPI_Transform(BRepBuilderAPI_Transform(shape, scale, True).Shape(), place, True).Shape()


def make_bearing(s):
    """Build op ball_bearing: two rings and the balls between them."""
    from mtstudio.kernel.geometry_kernel import _single_solid
    return _single_solid(_placed(_ball_bearing(s['row'], 0, ''), s['origin'], s['axis']), 'Ball bearing')


def _turned(outline):
    """A closed outline of (radius, height) turned about Z."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeRevol
    from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt
    wire = BRepBuilderAPI_MakePolygon()
    for radius, z in outline:
        wire.Add(gp_Pnt(radius, 0, z))
    wire.Close()
    return BRepPrimAPI_MakeRevol(BRepBuilderAPI_MakeFace(wire.Wire(), True).Face(), gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1))).Shape()


def _domed(radius, top, height):
    """A button head on z = 0, `height` toward -z: its side one true quarter ellipse, square to the bearing face and running smoothly into a flat top
    of radius `top`."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeRevol
    from OCP.gp import gp_Ax1, gp_Ax2, gp_Dir, gp_Elips, gp_Pnt
    at = lambda x, z: gp_Pnt(x, 0, z)
    wide = radius - top
    upright = height >= wide      # an ellipse's X axis is its longer half-axis
    long_way, turned = (gp_Dir(0, 0, -1), gp_Dir(0, -1, 0)) if upright else (gp_Dir(1, 0, 0), gp_Dir(0, 1, 0))
    ellipse = gp_Elips(gp_Ax2(at(top, 0), turned, long_way), max(height, wide), min(height, wide))
    rim, crest = at(radius, 0), at(top, -height)
    first, last = (crest, rim) if upright else (rim, crest)
    side = BRepBuilderAPI_MakeEdge(ellipse, first, last).Edge()
    wire = BRepBuilderAPI_MakeWire()
    for edge in (BRepBuilderAPI_MakeEdge(at(0, 0), rim).Edge(), side, BRepBuilderAPI_MakeEdge(crest, at(0, -height)).Edge(), BRepBuilderAPI_MakeEdge(at(0, -height), at(0, 0)).Edge()):
        wire.Add(edge)
    return BRepPrimAPI_MakeRevol(BRepBuilderAPI_MakeFace(wire.Wire(), True).Face(), gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1))).Shape()


def _tube(inside, outside, low, high):
    return _turned([(inside, low), (outside, low), (outside, high), (inside, high)])


def _rod(radius, low, high, x=0.0, y=0.0):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x, y, low), gp_Dir(0, 0, 1)), radius, high - low).Shape()


def _cross_rod(radius, way, start, length):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*start), gp_Dir(*way)), radius, length).Shape()


def _box(x0, y0, z0, x1, y1, z1):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.gp import gp_Pnt
    return BRepPrimAPI_MakeBox(gp_Pnt(x0, y0, z0), gp_Pnt(x1, y1, z1)).Shape()


def _torus(middle, section, z=0.0, way=(0, 0, 1)):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeTorus
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    return BRepPrimAPI_MakeTorus(gp_Ax2(gp_Pnt(0, 0, z), gp_Dir(*way)), middle, section).Shape()


def _hex(flats, low, high):
    from mtstudio.kernel.geometry_hardware import _hex_prism
    return _hex_prism([0.0, 0.0, 0.0], [0.0, 0.0, 1.0], low, high, flats)


def _boolean(kind, shape, others):
    from mtstudio.kernel.geometry_kernel import _boolean_shape
    for other in others:
        shape = _boolean_shape(kind, shape, other)
    return shape


def _joined(shape, *others):
    return _boolean('union', shape, others)


def _cut(shape, *others):
    return _boolean('difference', shape, others)


def _ring(outside):
    """A retaining ring as it sits in its groove: b wide opposite the gap, two lugs a wide, the gap between them."""
    def shape(row, _length, _size):
        s, _free, groove, _wide, a, b = row
        seat, gap, lug = groove / 2, max(1.0, 0.12 * groove), 0.9 * a
        if outside:
            ring = _joined(_tube(seat, seat + b, 0, s), _cut(_box(0.5 * seat, -gap / 2 - lug, 0, seat + a, gap / 2 + lug, s), _rod(seat, -1, s + 1)))
        else:
            ring = _joined(_tube(seat - b, seat, 0, s), _boolean('intersection', _box(seat - a, -gap / 2 - lug, 0, seat + 1, gap / 2 + lug, s), [_rod(seat, 0, s)]))
        return _cut(ring, _box(seat - 2 * a, -gap / 2, -1, seat + 2 * a, gap / 2, s + 1))
    return shape


def _key(row, length, _size):
    """Form A: round ends, lying along the axis, its height across it (along y)."""
    b, h = row
    return _joined(_box(-b / 2, -h / 2, b / 2, b / 2, h / 2, length - b / 2), *(_cross_rod(b / 2, (0, 1, 0), (0, -h / 2, z), h) for z in (b / 2, length - b / 2)))


def _fused(bodies, rings):
    """The bodies joined with the rings they reach into, in one go."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
    from mtstudio.kernel.occ_compat import list_of_shape
    arguments, tools = list_of_shape(), list_of_shape()
    for ring in rings:
        arguments.Append(ring)
    for body in bodies:
        tools.Append(body)
    fuse = BRepAlgoAPI_Fuse()
    fuse.SetArguments(arguments)
    fuse.SetTools(tools)
    fuse.Build()
    if not fuse.IsDone():
        raise ValueError('The bearing could not be drawn')
    return fuse.Shape()


def _round(pitch, size):
    """Where the balls or rollers stand: as many as fit with a quarter of one free between them."""
    number = int(math.pi / math.asin(min(1.0, 1.25 * size / 2 / pitch)))
    return [(pitch * math.cos(2 * math.pi * i / number), pitch * math.sin(2 * math.pi * i / number)) for i in range(number)]


def _ball(x, y, z, radius):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeSphere
    from OCP.gp import gp_Pnt
    return BRepPrimAPI_MakeSphere(gp_Pnt(x, y, z), radius).Shape()


def _ball_bearing(row, _length, _size):
    """ISO 15 gives bore, outside and width; the rest is drawn: balls 0.6 of the space between bore and outside (a 6204 has 7.94 mm ones: 0.59), the ring
    edges 0.38 of a ball from the pitch circle (the raceway grooves are not drawn: with this the mass is right)."""
    d, outside, width = row
    ball, pitch = 0.6 * (outside - d) / 2, (d + outside) / 4
    return _fused([_ball(x, y, width / 2, ball / 2) for x, y in _round(pitch, ball)],
                  [_tube(d / 2, pitch - 0.38 * ball, 0, width), _tube(pitch + 0.38 * ball, outside / 2, 0, width)])


def _roller_bearing(row, _length, _size):
    d, outside, width = row
    roller, pitch = 0.6 * (outside - d) / 2, (d + outside) / 4
    return _fused([_rod(roller / 2, 0.2 * width, 0.8 * width, x, y) for x, y in _round(pitch, roller)],
                  [_tube(d / 2, pitch - 0.3 * roller, 0, width), _tube(pitch + 0.3 * roller, outside / 2, 0, width)])


def _thrust_bearing(row, _length, _size):
    d, outside, height = row
    ball, pitch = min(0.6 * height, 0.7 * (outside - d) / 2), (d + outside) / 4
    edge = (height - 0.6 * ball) / 2
    return _fused([_ball(x, y, height / 2, ball / 2) for x, y in _round(pitch, ball)], [_tube(d / 2, outside / 2, 0, edge), _tube(d / 2, outside / 2, height - edge, height)])


def _spring_pin(row, length, size):
    r = float(size) / 2
    return _cut(_tube(r - row[0], r, 0, length), _box(0, -0.15 * r, -1, 2 * r, 0.15 * r, length + 1))


def _clevis(row, length, size):
    r, (dk, k, hole, end) = float(size) / 2, row
    if length <= end + hole:
        raise ValueError('The pin is too short for its split pin hole: give a longer one')
    return _cut(_turned([(0, -k), (dk / 2, -k), (dk / 2, 0), (r, 0), (r, length), (0, length)]), _cross_rod(hole / 2, (1, 0, 0), (-2 * r, 0, length - end), 4 * r))


def _split_pin(row, length, _size):
    """The closed pin as one round leg, with its eye as a ring behind the start."""
    d, c = row
    wire = d / 4
    return _joined(_rod(d / 2, -wire, length), _torus(c / 2 - wire, wire, wire - c / 2, (0, 1, 0)))


def _insert(_row, length, size):
    """From the inside of the M thread to the outside of the insert's own thread."""
    from mtstudio.kernel.geometry_standard_families import PITCH
    d, pitch = float(size[1:]), PITCH[size]
    return _tube((d - 1.0825 * pitch) / 2, (d + 1.299 * pitch) / 2, 0, length)


def _countersunk(row, length, size):
    dk, real, socket = row
    d = float(size[1:])
    k, land = (dk - d) / 2, (dk - real) / 2
    if length <= k:
        raise ValueError(f'A countersunk {size} screw is longer than its head: more than {k:g} mm')
    return _cut(_turned([(0, 0), (real / 2, 0), (real / 2, land), (d / 2, k), (d / 2, length), (0, length)]), _hex(socket, -1, 0.6 * k))


def _button(row, length, size):
    dk, k, socket = row
    r, top = float(size[1:]) / 2, 0.3 * dk
    head = _domed(dk / 2, top, k)
    return _cut(_joined(_turned([(0, length), (r, length), (r, 0), (0, 0)]), head), _hex(socket, -k - 1, -0.4 * k))


def _set_screw(row, length, size):
    d = float(size[1:])
    return _cut(_rod(d / 2, 0, length), _hex(row[0], -1, min(d / 2, 0.6 * length)))


def _lock_nut(row, _length, size):
    """The hex with a collar on top that holds the plastic ring."""
    flats, h = row
    body = _joined(_hex(flats, 0, 0.75 * h), _turned([(0, 0.5 * h), (0.47 * flats, 0.5 * h), (0.47 * flats, 0.92 * h), (0.42 * flats, h), (0, h)]))
    return _cut(body, _rod(float(size[1:]) / 2, -1, h + 1))


def _flanged(row, low, high):
    """A hex with a flange at its bearing side, which is at z = 0; `low` or `high` is the other end."""
    s, flange, _, edge = row
    way = -1 if low < 0 else 1
    return _joined(_hex(s, low, high), _rod(flange / 2, *sorted((0, way * edge))))


def _flange_nut(row, _length, size):
    return _cut(_flanged(row, 0, row[2]), _rod(float(size[1:]) / 2, -1, row[2] + 1))


def _washer(row, _length, _size):
    return _tube(row[0] / 2, row[1] / 2, 0, row[2])


def _chamfered(row, _length, _size):
    r0, r1, h = row[0] / 2, row[1] / 2, row[2]
    c = 0.3 * h      # ISO 7090 allows 0.25 h to 0.5 h
    return _turned([(r0, 0), (r1 - c, 0), (r1, c), (r1, h), (r0, h)])


def _spring_washer(row, _length, _size):
    """Pressed flat, as it is in a tight joint, with its slit."""
    inside, outside, s = row
    return _cut(_tube(inside / 2, outside / 2, 0, s), _box(0, -0.1 * inside, -1, outside, 0.1 * inside, s + 1))


_SHAPES = {
    'shaft retaining ring': _ring(True), 'bore retaining ring': _ring(False), 'parallel key': _key, 'o-ring': lambda row, _l, _s: _torus((row[0] + row[1]) / 2, row[1] / 2, row[1] / 2),
    'shaft seal': _washer, 'roller bearing': _roller_bearing, 'angular contact bearing': _ball_bearing, 'thrust ball bearing': _thrust_bearing,
    'plain bush': lambda row, length, _s: _tube(row[0] / 2, row[1] / 2, 0, length), 'spring pin': _spring_pin, 'clevis pin': _clevis, 'split pin': _split_pin, 'wire thread insert': _insert,
    'countersunk screw': _countersunk, 'button head screw': _button, 'set screw': _set_screw, 'part thread hex bolt': lambda row, length, size: _joined(_hex(row[0], -row[1], 0), _rod(float(size[1:]) / 2, 0, length)),
    'flange bolt': lambda row, length, size: _joined(_flanged(row, -row[2], 0), _rod(float(size[1:]) / 2, 0, length)), 'flange nut': _flange_nut,
    'stud': lambda row, length, size: _rod(float(size[1:]) / 2, -row[0], length),
    'lock nut': _lock_nut, 'large washer': _washer, 'chamfered washer': _chamfered, 'spring washer': _spring_washer,
}
