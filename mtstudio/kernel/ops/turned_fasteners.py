"""Turned fasteners (geometry_fastener): a rivet, collar, nut, bush or washer as a solid of revolution from its stepped outline, at a point along a
direction."""
from __future__ import annotations


def _call(function):
    def run(raw):
        return getattr(__import__('mtstudio.kernel.geometry_fastener', fromlist=['x']), function)(raw)
    return run


KERNEL_OPS = {
    'turnedFastener': ({'at': 'Point', 'dx': 'Real', 'dy': 'Real', 'dz': 'Real', 'levels': 'List<Length>', 'radii': 'List<Length>', 'bore': 'Length', 'innerLevels': 'List<Length>', 'innerRadii': 'List<Length>'},
                       {'solid': 'Solid'}, {name: 'inputs.' + name for name in ('at', 'dx', 'dy', 'dz', 'levels', 'radii', 'bore', 'innerLevels', 'innerRadii')}, _call('op_turned_fastener'),
                       'Turned fastener: a solid of revolution from stations along its axis and the outer radius at each, with an optional bore, starting at a point along a direction'),
}
