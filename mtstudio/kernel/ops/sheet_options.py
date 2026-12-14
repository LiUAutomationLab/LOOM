"""Work package P15: the SolidCraft options the Sheet Metal and Weldments tools still lacked after P12 (geometry_sheet_options has the sheet-metal
parts).

Sheet metal
    sheetConvertAny bends: points on the joints that become bends; every other joint between panels is ripped.
    sheetUnfoldInPlace bends and fixed: unfold only the bends picked (the others stay bent), and keep a chosen panel where it is.
    sheetRefold bends: refold only the bends picked (the others stay flat).
    sheetJog path, hold and direction (audit SM-019): a jog at a sketch line across a plain base sheet, as SolidWorks' Jog.
    sheetUnfold fixed and grain (audit SM-005): the flat pattern laid in a chosen panel's plane, and turned so a picked edge (the grain) runs along X.
    sheetPath sheet and at: a path flange off an edge of an existing sheet (the points are its centre line's corners).
    sheetContourFlange (new): a contour flange, a sketch polyline square to a sheet edge run off it as chained flanges.

Weldments
    frameMember / customFrameMember take `curves` beside `paths`: a member swept along any open curve (an arc, a spline, a sketch path), its
    section carried without twisting; it joins straight and curved neighbours at its ends like a straight member (by its end tangents).
"""
from __future__ import annotations

AT = 'List<Point>'


def _call(module, function):
    def run(raw):
        return getattr(__import__(f'mtstudio.kernel.{module}', fromlist=['x']), function)(raw)
    return run


def _with_impl(function):
    def wrap(impl):
        def run(raw):
            return getattr(__import__('mtstudio.kernel.geometry_sheet_options', fromlist=['x']), function)(raw, impl)
        return run
    return wrap


EXTENDS = {
    'sheetConvertAny': ({'bends': AT}, lambda impl: impl),                 # sheet_convert.op_convert_any reads it
    'sheetUnfoldInPlace': ({'bends': AT, 'fixed': AT}, _with_impl('unfold_in_place')),
    'sheetRefold': ({'bends': AT}, _with_impl('refold')),
    'sheetUnfold': ({'fixed': AT, 'grain': AT}, _with_impl('flat_pattern')),
    'sheetJog': ({'path': 'Line', 'hold': 'Point', 'direction': 'String'}, lambda impl: impl),      # a jog at a sketch line (audit SM-019): geometry_sheet_features.jog reads them       # Flat pattern's fixed face and grain direction (audit SM-005)
    'sheetPath': ({'sheet': 'Solid', 'at': AT, 'path': 'Curve'}, _with_impl('path_flange')),           # from an edge of an existing sheet; path: from a sketch (SM-011)
    # members along curves as well as lines (geometry_frame.structural_members reads them)
    'frameMember': ({'curves': 'List<Curve>'}, lambda impl: impl),
    'customFrameMember': ({'curves': 'List<Curve>'}, lambda impl: impl),
}

KERNEL_OPS = {
    'sheetContourFlange': ({'sheet': 'Solid', 'at': AT, 'profile': 'Curve', 'bendRadius': 'Length', 'reverse': 'Boolean', 'startOffset': 'Length', 'endOffset': 'Length'},
                           {'solid': 'Solid'},
                           {name: 'inputs.' + name for name in ('sheet', 'at', 'profile', 'bendRadius', 'reverse', 'startOffset', 'endOffset')},
                           _call('geometry_sheet_options', 'op_contour_flange'),
                           'Sheet-metal contour flange: a sketch polyline run off a sheet edge as chained flanges, a bend at every corner; along a chain of edges, mitred (audit SM-010)'),
    'sheetSweptFlange': ({'sheet': 'Solid', 'at': AT, 'profile': 'Curve', 'bendRadius': 'Length', 'startOffset': 'Length', 'endOffset': 'Length'}, {'solid': 'Solid'},
                         {name: 'inputs.' + name for name in ('sheet', 'at', 'profile', 'bendRadius', 'startOffset', 'endOffset')}, _call('geometry_sheet_swept', 'op_swept_flange'),
                         'Sheet-metal swept flange: a profile polyline (bends at its corners) run along a chain of sheet edges, curved or straight, short of its ends by the offsets'),
}

BUILDERS = {
    'sheet_swept': _call('geometry_sheet_swept', 'make_swept'),
    'p15_curved_member': _call('geometry_frame', 'make_curved_member'),
    'p15_moved_pieces': _call('geometry_sheet_options', 'make_moved_pieces'),
    'p15_kept_tools': _call('geometry_sheet_options', 'make_kept_refold_tools'),
}
