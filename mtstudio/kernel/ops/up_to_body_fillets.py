"""Gaps 2 to 4 of docs/sketching/SOLIDWORKS_HELP_COMPARISON.md: extrude Up To Body, three more fillet types and pattern options.

* extrudeToBody: the profile runs until it meets a body (geometry_upto.op_up_to_body), with the operation / targets of the other extrudes.
* filletMultiRadius, filletBetweenFaces, filletFullRound: geometry_fillet_more.
* linearFeaturePattern and circularFeaturePattern: skip (instance numbers left out) and, for the linear one, seedOnly (geometry_arrange_options).
Up To Vertex is ExtrudeToPoint and Offset From Surface is ExtrudeToFace with offset; both already existed."""


def _extrude_to_body(raw):
    from mtstudio.kernel.geometry_feature_options import apply_operation
    from mtstudio.kernel.geometry_upto import op_up_to_body
    return apply_operation(op_up_to_body(raw), raw, 'Extrude to body')


def _fillet(function):
    return lambda raw: getattr(__import__('mtstudio.kernel.geometry_fillet_more', fromlist=['x']), function)(raw)


def _r(*names):
    return {name: 'inputs.' + name for name in names}


S, AT, L, B = 'Solid', 'List<Point>', 'Length', 'Boolean'

KERNEL_OPS = {
    'extrudeToBody': ({'solid': S, 'profile': 'ClosedProfile', 'plane': 'Plane', 'reverse': B, 'operation': 'String', 'targets': 'List<Solid>'}, {'solid': S},
                      _r('solid', 'profile', 'plane', 'reverse', 'operation', 'targets'), _extrude_to_body,
                      'Extrudes a profile along its plane normal until it meets a body, ending on the first face of the body it reaches (Up To Body)'),
    'filletMultiRadius': ({'solid': S, 'at': AT, 'radii': 'List<Length>'}, {'solid': S}, _r('solid', 'at', 'radii'), _fillet('op_fillet_multi'),
                          'One fillet with a different radius on each edge named by a point, the blends meeting at the shared corners (Multiple radius)'),
    'filletBetweenFaces': ({'solid': S, 'atA': AT, 'atB': AT, 'radius': L}, {'solid': S}, _r('solid', 'atA', 'atB', 'radius'), _fillet('op_fillet_faces'),
                           'Rounds the edges two picked faces of one solid share (Face fillet); faces with a gap between them need Surface fillet'),
    'filletFullRound': ({'solid': S, 'at': AT}, {'solid': S}, _r('solid', 'at'), _fillet('op_fillet_full_round'),
                        'Rounds away a strip face between two parallel side faces into one half-round, radius half its width (Full round)'),
}

def _pattern(name):
    return lambda impl: getattr(__import__('mtstudio.kernel.geometry_pattern_options', fromlist=['x']), name)(impl)


EXTENDS = {
    'linearFeaturePattern': ({'skip': 'List<Integer>', 'seedOnly': B}, _pattern('linear_options_wrap')),
    'circularFeaturePattern': ({'skip': 'List<Integer>'}, _pattern('circular_options_wrap')),
}

BUILDERS = {'p17_fillet': lambda s: __import__('mtstudio.kernel.geometry_fillet_more', fromlist=['x']).make_fillet(s)}
