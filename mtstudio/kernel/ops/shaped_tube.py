"""Shaped tube (Geometry.Solids.ShapedTube): a tube or bar along any path with a named cross-section (round, oval, aero, rounded rectangle,
rectangle) sized by width and height, changing from a start section to an end section; hollow with a wall. Geometry in
mtstudio.kernel.geometry_shaped_tube."""
from __future__ import annotations


def _op(raw):
    from mtstudio.kernel.geometry_shaped_tube import op_shaped_tube
    return op_shaped_tube(raw)


def _make(s):
    from mtstudio.kernel.geometry_shaped_tube import make_shaped_tube
    return make_shaped_tube(s)


INPUTS = {'path': 'Curve', 'line': 'Line', 'section': 'String', 'width': 'Length', 'height': 'Length', 'endSection': 'String', 'endWidth': 'Length',
          'endHeight': 'Length', 'wall': 'Length', 'corner': 'Length', 'rotation': 'Angle', 'orientation': 'String',
          'upX': 'Real', 'upY': 'Real', 'upZ': 'Real'}

KERNEL_OPS = {
    'shapedTube': (INPUTS, {'solid': 'Solid'}, {key: 'inputs.' + key for key in INPUTS}, _op,
                   'A tube or bar along a path with a named section (round, oval, aero, rounded rectangle, rectangle) that can change size and shape along it, hollow with a wall'),
}

BUILDERS = {'p27_shaped_tube': _make}
