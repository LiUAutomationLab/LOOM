"""Joints of sheet metal (gap audit 2026-12-13, sheet All capabilities, TR rows): self-clinching nuts, studs and standoffs, spot welds
and clinch points."""


def _call(module, function):
    def run(raw):
        return getattr(__import__('mtstudio.kernel.' + module, fromlist=['x']), function)(raw)
    return run


def _op(inputs, outputs, call, words):
    return inputs, outputs, {key: 'inputs.' + key for key in inputs}, call, words


BUILDERS = {'clinch_part': _call('geometry_clinch_fasteners', 'make_clinch_part')}
EXTENDS = {
    'sheetBase': ({'material': 'String'}, lambda impl: __import__('mtstudio.kernel.geometry_flange_reach', fromlist=['x']).with_material(impl)),
    'edgeFlange': ({'upToFace': 'Point', 'upToSolid': 'Solid'}, lambda impl: impl),
}
KERNEL_OPS = {
    'clinchFasteners': _op({'solid': 'Solid', 'at': 'List<Point>', 'every': 'Boolean', 'fastener': 'String', 'length': 'Length', 'otherSide': 'Boolean', 'material': 'String'},
                           {'solid': 'Solid', 'parts': 'List<Solid>', 'count': 'Integer', 'hole': 'Length'}, _call('geometry_clinch_fasteners', 'op_clinch_fasteners'),
                           'Self-clinching nuts, studs or standoffs in a sheet, with the holes they need'),
    'spotWelds': _op({'solid': 'Solid', 'edge': 'Point', 'others': 'List<Solid>', 'kind': 'String', 'diameter': 'Length', 'pitch': 'Length', 'edgeDistance': 'Length', 'count': 'Integer'},
                     {'welds': 'List<Solid>', 'count': 'Integer'}, _call('geometry_spot_welds', 'op_spot_welds'), 'Spot welds or clinch points in a row along the edge of a flange'),
}
