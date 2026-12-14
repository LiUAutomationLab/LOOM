"""Work package P15, Surface options (the SolidCraft options P12 left over): added to the existing operations (EXTENDS, so every saved
model keeps its operation names and, with the new inputs at their defaults, its results), and one new operation: body edges as a curve.
Geometry lives in geometry_surface_options_more."""


def _p15(name):
    def wrap(impl):
        import importlib
        return getattr(importlib.import_module('mtstudio.kernel.geometry_surface_options_more'), name)(impl)
    return wrap


def _thicken_operation(impl):
    from mtstudio.kernel.geometry_feature_options import with_operation
    return with_operation('Thicken')(impl)


def _edge_chain(raw):
    from mtstudio.kernel.geometry_surface_options_more import op_edge_chain_curve
    return op_edge_chain_curve(raw)


S, AT, STR, B, L, SURF, CURVES = 'Solid', 'List<Point>', 'String', 'Boolean', 'Length', 'Surface', 'List<Curve>'

KERNEL_OPS = {
    'edgeChainCurve': ({'solid': S, 'at': AT}, {'curve': 'Curve', 'length': L}, {'solid': 'inputs.solid', 'at': 'inputs.at'}, _edge_chain,
                       'Edges of a solid picked by points, joined end to end into one exact curve (lines, arcs, B-splines): a sweep path or a loft guide'),
}

EXTENDS = {
    'sweepSurface': ({'solid': S, 'pathAt': AT}, _p15('sweep_path_wrap')),
    'sectionLoftSurface': ({'guides': CURVES, 'startSurface': SURF, 'endSurface': SURF, 'startContinuity': STR, 'endContinuity': STR, 'crown': L},
                           _p15('section_loft_wrap')),
    'boundarySurface': ({'crown': L, 'join': 'List<Surface>'}, _p15('boundary_wrap')),
    'fillSurface': ({'curves': CURVES, 'adjacent': 'List<Surface>', 'continuities': 'List<String>', 'crown': L}, _p15('fill_wrap')),
    'offsetFaceSurface': ({'chain': B, 'tolerance': L}, _p15('offset_faces_wrap')),
    'blendSurface': ({'bulge': 'Real', 'stitch': B, 'alignment': 'String', 'seam': 'Angle'}, _p15('blend_wrap')),
    'extendSurface': ({'mode': STR, 'upTo': 'Plane', 'extendNeighbours': 'Boolean'}, _p15('extend_wrap')),
    'surfaceFiller': ({'curves': CURVES}, _p15('filler_wrap')),
    'matchSurface': ({'targetAt': AT}, _p15('match_wrap')),
    'thickenSurface': ({'operation': STR, 'targets': 'List<Solid>'}, _thicken_operation),
}
