"""Wiring (gap audit 2026-12-13, sheet All capabilities, TR-121 to TR-130): connectors with pins, cable clips, the whole harness in one operation."""


def _call(module, function):
    def run(raw):
        return getattr(__import__('mtstudio.kernel.' + module, fromlist=['x']), function)(raw)
    return run


BUILDERS = {'flat_run': _call('geometry_cable_flat', 'make_flat_run'), 'block_on_face': _call('geometry_harness_parts', 'make_block')}
R, C = 'Real', 'Curve'
SOLIDS, S, P, PS, T, TS, L, A, I = 'List<Solid>', 'Solid', 'Point', 'List<Point>', 'String', 'List<String>', 'Length', 'Angle', 'Integer'


def _op(inputs, outputs, call, words):
    return inputs, outputs, {key: 'inputs.' + key for key in inputs}, call, words


UP = {'upX': R, 'upY': R, 'upZ': R}
KERNEL_OPS = {
    'cableTray': _op({'route': C, 'kind': T, 'width': L, 'height': L, 'wall': L, 'cables': SOLIDS, 'cableTypes': TS, 'maxFill': R, **UP, 'material': T}, {'solid': S, 'fill': R},
                     _call('geometry_cable_flat', 'op_cable_tray'), 'A tray or a duct along a route, with how full the cables make it'),
    'ribbonCable': _op({'route': C, 'ways': I, 'pitch': L, 'thickness': L, **UP, 'material': T, 'color': T}, {'solid': S},
                       _call('geometry_cable_flat', 'op_ribbon_cable'), 'A flat ribbon cable along a route'),
    'harnessBundles': _op({'nodes': PS, 'nodeNames': TS, 'parts': SOLIDS, 'partNames': TS, 'segments': TS, 'wires': TS, 'connectors': TS, 'slack': L, 'covering': T, 'coverings': TS,
                           'splices': TS, 'twists': TS, 'minBendRadius': L, 'path': T, 'boardAngles': TS, 'name': T}, {'bundles': SOLIDS, 'wireEnds': SOLIDS},
                          _call('geometry_harness', 'harness_bundles'), 'A wiring harness: a bundle for every segment and the wire ends at the connector pins'),
    'connectorPart': _op({'at': P, 'solid': S, 'name': T, 'pins': I, 'rows': I, 'pinNames': TS, 'pitch': L, 'depth': L, 'breakout': L, 'angle': A, 'housing': T, 'partNumber': T,
                          'material': T}, {'solid': S}, _call('geometry_harness_parts', 'op_connector'), 'A connector with named pins that a harness ends on'),
    'cableClip': _op({'at': P, 'name': T, 'diameter': L, 'wall': L, 'width': L, 'angle': A, 'material': T}, {'solid': S},
                     _call('geometry_harness_parts', 'op_cable_clip'), 'A clip that a harness runs through'),
}
