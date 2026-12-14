"""More sheet-metal features (geometry_sheet_more): cross-break, bridge, flanged hole, stiffening rib, stamp, forming tool, normal cut, and new
sheets that are rolled or lofted: rolled wall, conical bend, hopper and lofted bend. See that module for what each does."""
from __future__ import annotations


def _call(function):
    def run(raw):
        return getattr(__import__('mtstudio.kernel.geometry_sheet_more', fromlist=['x']), function)(raw)
    return run


def _row(inputs, function, description):
    return (inputs, {'solid': 'Solid'}, {name: 'inputs.' + name for name in inputs}, _call(function), description)


def _extra(inputs, function, description):
    def run(raw):
        return getattr(__import__('mtstudio.kernel.geometry_sheet_extras', fromlist=['x']), function)(raw)
    return (inputs, {'solid': 'Solid'}, {name: 'inputs.' + name for name in inputs}, run, description)


KERNEL_OPS = {
    'sheetCrossBreak': _row({'sheet': 'Solid', 'at': 'Point', 'length': 'Length', 'width': 'Length', 'height': 'Length', 'rotation': 'Angle'}, 'cross_break',
                            'Sheet-metal cross break: a rectangle of the base flange pushed up to a shallow pyramid, its diagonals creased'),
    'sheetBridge': _row({'sheet': 'Solid', 'at': 'Point', 'length': 'Length', 'width': 'Length', 'height': 'Length', 'run': 'Length', 'slit': 'Length', 'rotation': 'Angle'},
                        'bridge', 'Sheet-metal bridge: a strip of the base flange slit along both sides and raised in the middle; the blank has the slits'),
    'sheetFlangedHole': _row({'sheet': 'Solid', 'at': 'Point', 'diameter': 'Length', 'height': 'Length'}, 'flanged_hole',
                             'Sheet-metal flanged hole: a hole with a collar standing up round it; the blank has a pilot hole'),
    'sheetDishedHole': _row({'sheet': 'Solid', 'at': 'Point', 'diameter': 'Length', 'openingDiameter': 'Length', 'depth': 'Length'}, 'dished_hole',
                            'Sheet-metal dished lightening hole: a conical dish pressed up from the sheet with a hole through its top'),
    'sheetLance': _row({'sheet': 'Solid', 'at': 'Point', 'length': 'Length', 'width': 'Length', 'height': 'Length', 'run': 'Length', 'slit': 'Length', 'rotation': 'Angle'},
                       'lance', 'Sheet-metal lance: a tab slit on three sides and raised at its free end; the blank has the slits'),
    'sheetNamedDie': _row({'sheet': 'Solid', 'at': 'Point', 'die': 'String', 'scale': 'Real', 'rotation': 'Angle'}, 'named_die',
                          'Sheet-metal standard die by name (louvre, lance, dimple, bead, round, square or slot emboss), at a point'),
    'sheetStiffeningRib': _row({'sheet': 'Solid', 'path': 'Line', 'height': 'Length', 'width': 'Length', 'run': 'Length'}, 'stiffening_rib',
                               'Sheet-metal stiffening rib: a raised strip with sloping sides and ends pressed along a line in the base flange'),
    'sheetStamp': _row({'sheet': 'Solid', 'tool': 'Solid', 'at': 'List<Point>', 'insertionPoint': 'Point', 'rotation': 'Angle', 'stopAt': 'Point', 'remove': 'List<Point>', 'flip': 'Boolean'}, 'stamp',
                       'Sheet-metal stamp: a punch solid of your own pressed into the base flange (where drawn, or at each point in at), a wall of one sheet thickness round it'),
    'sheetFormingTool': _row({'sheet': 'Solid', 'at': 'Point', 'shape': 'String', 'size': 'Length', 'width': 'Length', 'height': 'Length', 'rotation': 'Angle'}, 'forming_tool',
                             'Sheet-metal forming tool: a ready-made punch (round, square or slot) pressed into the base flange at a point'),
    'sheetNormalCut': _row({'sheet': 'Solid', 'profile': 'ClosedProfile', 'plane': 'Plane'}, 'normal_cut',
                           'Sheet-metal normal cut: a profile cut all the way through the sheet along its plane normal, through bends and flanges too'),
    'sheetRolledWall': _row({'at': 'Point', 'radius': 'Length', 'height': 'Length', 'thickness': 'Length', 'gap': 'Length', 'kFactor': 'Real'}, 'rolled_wall',
                            'Sheet-metal rolled wall: a cylinder of sheet with a slit down one side, standing on a point along +z'),
    'sheetConicalBend': _row({'at': 'Point', 'radius': 'Length', 'topRadius': 'Length', 'height': 'Length', 'thickness': 'Length', 'gap': 'Length', 'kFactor': 'Real'},
                             'conical_bend', 'Sheet-metal conical bend: a cone of sheet with a slit down one side, standing on a point along +z'),
    'sheetHopper': _row({'at': 'Point', 'bottomLength': 'Length', 'bottomWidth': 'Length', 'topLength': 'Length', 'topWidth': 'Length', 'height': 'Length',
                         'thickness': 'Length', 'kFactor': 'Real'}, 'hopper',
                        'Sheet-metal hopper: a transition from one rectangle to another above it, open at both ends, with mitred corners'),
    'sheetLoftedBend': _row({'profileA': 'ClosedProfile', 'profileB': 'ClosedProfile', 'thickness': 'Length', 'kFactor': 'Real'}, 'lofted_bend',
                            'Sheet-metal lofted bend: sheet lofted from one closed polygon profile to another, open at both ends'),
    'sheetGusset': (({'sheet': 'Solid', 'at': 'Point', 'width': 'Length', 'depth': 'Length', 'height': 'Length'}), {'solid': 'Solid'},
                    {name: 'inputs.' + name for name in ('sheet', 'at', 'width', 'depth', 'height')},
                    lambda raw: __import__('mtstudio.kernel.geometry_sheet_gusset', fromlist=['x']).gusset(raw),
                    'Sheet-metal gusset: a stiffening dent pressed across a bend from outside, a flat ramp inside joining the two panels'),
    'sheetFlangedCutout': ({'sheet': 'Solid', 'profile': 'ClosedProfile', 'plane': 'Plane', 'height': 'Length', 'angle': 'Angle', 'bendRadius': 'Length', 'flip': 'Boolean'},
                           {'solid': 'Solid'}, {name: 'inputs.' + name for name in ('sheet', 'profile', 'plane', 'height', 'angle', 'bendRadius', 'flip')},
                           lambda raw: __import__('mtstudio.kernel.geometry_sheet_curved', fromlist=['x']).flanged_cutout(raw),
                           'Sheet-metal flanged cutout: a profile cut through the sheet with a flange standing round its whole rim'),
    'sheetCornerRelief': _extra({'sheet': 'Solid', 'at': 'List<Point>', 'shape': 'String', 'size': 'Length', 'allCorners': 'Boolean'}, 'corner_relief',
                                'Sheet-metal corner relief: a relief cut where the bends of two flanges meet at a corner of the base'),
    'sheetCornerTrim': _extra({'sheet': 'Solid', 'at': 'List<Point>', 'kind': 'String', 'size': 'Length'}, 'corner_trim',
                              'Sheet-metal corner trim: reliefs or broken corners cut on the flat pattern only'),
    'sheetMapPoint': ({'sheet': 'Solid', 'point': 'Point', 'direction': 'String'}, {'point': 'Point'}, {name: 'inputs.' + name for name in ('sheet', 'point', 'direction')},
                      lambda raw: __import__('mtstudio.kernel.geometry_sheet_extras', fromlist=['x']).map_point(raw),
                      'Sheet-metal point mapping: a point of the flat pattern placed on the folded part, or the other way'),
    'sheetMapCurve': ({'sheet': 'Solid', 'curve': 'Curve', 'direction': 'String'}, {'curve': 'Curve'}, {name: 'inputs.' + name for name in ('sheet', 'curve', 'direction')},
                      lambda raw: __import__('mtstudio.kernel.geometry_sheet_extras', fromlist=['x']).map_curve(raw),
                      'Sheet-metal curve mapping: a curve on the flat pattern wrapped onto the folded part, or the other way'),
    'sheetCatalogueTool': ({'sheet': 'Solid', 'at': 'Point', 'tool': 'String', 'rotation': 'Angle'}, {'solid': 'Solid'},
                           {name: 'inputs.' + name for name in ('sheet', 'at', 'tool', 'rotation')},
                           lambda raw: __import__('mtstudio.kernel.geometry_sheet_catalogue', fromlist=['x']).catalogue_tool(raw),
                           'Sheet-metal forming tool from the catalogue by name (embosses, extruded holes, lances, louvres, ribs), pressed in at a point'),
    'sheetWallBend': _extra({'sheet': 'Solid', 'wall': 'Solid', 'at': 'Point', 'bendRadius': 'Length', 'relief': 'String'}, 'wall_bend',
                            'Sheet-metal bend between two walls: a separate plate standing on a sheet edge joined to it by a true bend'),
}


def _make_hollow(spec):
    from mtstudio.kernel.geometry_sheet_more import make_hollow
    return make_hollow(spec)


def _make_solid_at(spec):
    """The one solid of what an operation left in pieces that is nearest `point` (a flange cut by an arc leaves the cut-off end of its extension as crumbs)."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    from OCP.gp import gp_Pnt
    from mtstudio.kernel.geometry_kernel import build_shape
    vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*spec['point'])).Vertex()
    best, nearest, explorer = None, None, TopExp_Explorer(build_shape(spec['solid']), TopAbs_SOLID)
    while explorer.More():
        measure = BRepExtrema_DistShapeShape(vertex, explorer.Current())
        measure.Perform()
        if nearest is None or measure.Value() < nearest:
            best, nearest = explorer.Current(), measure.Value()
        explorer.Next()
    if best is None:
        raise ValueError('Nothing of the solid is left')
    return best


BUILDERS = {'sheet_hollow': _make_hollow, 'solid_at': _make_solid_at}
