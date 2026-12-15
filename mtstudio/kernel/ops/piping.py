"""Piping tools of the gap audit 2026-12-13 (sheet All capabilities, TR-103 to TR-117): line class, slope, flange joint, valves and parts in a line, supports, hose."""

from mtstudio.kernel.ops.colour import _colour_wrap


def _call(module, function):
    def run(raw):
        return getattr(__import__('mtstudio.kernel.' + module, fromlist=['x']), function)(raw)
    return run


def _op(inputs, outputs, call, words):
    return inputs, outputs, {key: 'inputs.' + key for key in inputs}, call, words


BUILDERS = {'pipe_turned': _call('geometry_pipe_flanges', 'make_turned'), 'pipe_bolting': _call('geometry_pipe_flanges', 'make_bolting'),
            'pipe_valve': _call('geometry_pipe_inline', 'make_valve'), 'pipe_support': _call('geometry_pipe_supports', 'make_support')}
T, L, R, I, B, A, S, SOLIDS = 'String', 'Length', 'Real', 'Integer', 'Boolean', 'Angle', 'Solid', 'List<Solid>'
EXTENDS = {'pipeFlange': ({'flangeStandard': T, 'flangeType': T}, lambda impl: impl)}      # the tool reads them itself (geometry_pipe_flanges.pipe_flange)
IN_LINE = {'route': 'Curve', 'distance': L, 'standard': T, 'size': T, 'flangeStandard': T, 'flangeType': T, 'gasket': T, 'gasketThickness': L, 'grade': T, 'angle': A, 'material': T, 'header': SOLIDS}
CUT = {'parts': SOLIDS, 'header': SOLIDS, 'length': L}

KERNEL_OPS = {
    'pipeSpec': _op({'route': 'Curve', 'lineClass': T, 'line': T, 'size': T, 'standard': T, 'wall': L, 'elbow': T, 'material': T, 'flangeStandard': T, 'flangeType': T, 'gasket': T, 'longest': L, 'join': T},
                    {'route': 'Route', 'length': L, 'bendCount': I, 'radius': L, 'outsideDiameter': L, 'wall': L}, _call('geometry_pipe_spec', 'pipe_spec'),
                    'The line class of a route: size, wall, material, elbow, flange and gasket, read by every piece on it'),
    'pipeSlope': _op({'route': 'Curve', 'fall': R, 'hold': T}, {'route': 'Route', 'length': L, 'bendCount': I, 'drop': L}, _call('geometry_pipe_spec', 'slope_route'),
                     'A route whose level legs fall by so much per metre'),
    'pipeFittings': _op({'route': 'Curve', 'bendCount': I, 'outsideDiameter': L, 'wall': L, 'radius': L, 'standard': T, 'size': T, 'material': T, 'colour': T, 'line': T, 'longest': L, 'join': T},
                        {'pieces': SOLIDS}, _colour_wrap('pipeFittings')(_call('geometry_pipe_spec', 'pipe_fittings')), 'Every straight and every elbow of a route'),
    'pipeLengths': _op({'pieces': SOLIDS, 'route': 'Curve', 'longest': L, 'join': T}, {'pieces': SOLIDS, 'cuts': I}, _call('geometry_pipe_spec', 'pipe_lengths'),
                       'Straights cut to the length of pipe you buy, with a weld or a coupling between'),
    'flangeJoint': _op({**IN_LINE, 'joint': T, 'matingThickness': L}, {**CUT, 'bolts': T}, _call('geometry_pipe_flanges', 'flange_joint'), 'Two flanges, a gasket and the bolts in a pipe'),
    'pipeValve': _op({**IN_LINE, 'valve': T, 'faceToFace': L, 'tag': T, 'reverse': B}, CUT, _call('geometry_pipe_inline', 'pipe_valve'), 'A flanged valve of standard length in a pipe'),
    'pipeInline': _op({**IN_LINE, 'part': S, 'inlet': T, 'outlet': T, 'what': T, 'tag': T, 'reverse': B}, CUT, _call('geometry_pipe_inline', 'place_in_line'), 'Any part with two ports set in a pipe'),
    'pipeSupports': _op({'route': 'Curve', 'kind': T, 'start': L, 'pitch': L, 'count': I, 'standard': T, 'size': T, 'standoff': L, 'angle': A, 'material': T, 'line': T},
                        {'parts': SOLIDS, 'count': I, 'pitch': L, 'longest': L}, _call('geometry_pipe_supports', 'pipe_supports'), 'Clamps or hangers along a pipe'),
    'hoseAssembly': _op({'route': 'Curve', 'hoseType': T, 'size': T, 'endA': T, 'endB': T, 'roundTo': L, 'slack': L, 'radius': L, 'material': T, 'line': T},
                        {'parts': SOLIDS, 'cutLength': L, 'way': L, 'radius': L}, _call('geometry_pipe_supports', 'hose_assembly'), 'A hose with its end fittings, cut to a round length'),
}
