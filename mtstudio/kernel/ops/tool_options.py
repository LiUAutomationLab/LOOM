"""Work package P12: SolidCraft options the Surface, Sheet Metal, Weldments, Insert and Inspect tools lacked, as new operations (the
options added to existing operations live with them)."""


def _routing(*names):
    return {name: 'inputs.' + name for name in names}


def _call(module, function, *extra):
    def run(raw):
        return getattr(__import__(f'mtstudio.kernel.{module}', fromlist=['x']), function)(raw, *extra)
    return run


KERNEL_OPS = {
    'sectionLoftSurface': ({'sections': 'List<Curve>', 'ruled': 'Boolean', 'closed': 'Boolean'}, {'surface': 'Surface'},
                           _routing('sections', 'ruled', 'closed'), _call('geometry_surface_options', 'op_section_loft_surface'),
                           'Open CASCADE BRepOffsetAPI_ThruSections through any number of section curves of any shape: an open surface'),
    'ruledFromEdges': ({'solid': 'Solid', 'at': 'List<Point>', 'distance': 'Length', 'mode': 'String', 'angle': 'Angle', 'dx': 'Real', 'dy': 'Real', 'dz': 'Real',
                        'flip': 'Boolean', 'face': 'Point', 'corner': 'String'}, {'surface': 'Surface'},
                       _routing('solid', 'at', 'distance', 'mode', 'angle', 'dx', 'dy', 'dz', 'flip', 'face', 'corner'), _call('geometry_surface_options', 'op_ruled_from_edges'),
                       'A ruled surface standing off picked edges of a solid: square to the face beside them, along it, at an angle or along a direction'),
}
