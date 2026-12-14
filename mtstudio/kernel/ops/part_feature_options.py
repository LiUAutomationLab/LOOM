"""Part-modelling options of the design-tools audit, batch 7 (2026-12-08). Every input added here is optional, and left at its default the
operation runs exactly as before (EXTENDS keeps the names, so saved models build the same). Geometry in geometry_part_feature_options."""


def _g(name):
    return lambda impl: getattr(__import__('mtstudio.kernel.geometry_part_feature_options', fromlist=['x']), name)(impl)


def _b(name):
    return lambda s: getattr(__import__('mtstudio.kernel.geometry_part_feature_options', fromlist=['x']), name)(s)


def _points_feature(which):
    return getattr(__import__('mtstudio.kernel.geometry_part_feature_options', fromlist=['x']), 'points_feature_wrap')(which)


S, AT, L, A, B, STR = 'Solid', 'List<Point>', 'Length', 'Angle', 'Boolean', 'String'
SCOPE = {'scopeAt': AT}
OFFSET_FROM_SURFACE = {'offsetMode': STR, 'flipOffset': B}     # PF-041, read by geometry_upto and geometry_extrude_unified

KERNEL_OPS = {
    # PF-049: Move face, translate or rotate
    'moveFace': ({'solid': S, 'at': AT, 'mode': STR, 'dx': L, 'dy': L, 'dz': L, 'axis': 'Line', 'angle': A}, {'solid': S},
                 {name: 'inputs.' + name for name in ('solid', 'at', 'mode', 'dx', 'dy', 'dz', 'axis', 'angle')},
                 lambda raw: __import__('mtstudio.kernel.geometry_part_feature_options', fromlist=['x']).op_move_face(raw),
                 'Faces moved or turned, the solid following: a hole, pocket or boss moved as a feature (Defeaturing, then put back moved), or one '
                 'flat face moved as its plane (Replace face)'),
    # PF-024: Solid sweep, a tool body (a ball or a flat end mill) moved along a path
    'sweepToolBody': ({'tool': S, 'path': 'Curve', 'operation': STR, 'targets': 'List<Solid>'}, {'solid': S},
                      {name: 'inputs.' + name for name in ('tool', 'path', 'operation', 'targets')},
                      lambda raw: __import__('mtstudio.kernel.geometry_part_feature_options', fromlist=['x']).op_sweep_tool(raw),
                      'The space a tool body sweeps moving along a path without turning (a ball or a flat-ended cylinder, as a cutter on a '
                      'machine), cut from the targets or made a body'),
}

EXTENDS = {
    # PF-052: Remove body or Keep body (geometry_bodies.op_remove_bodies reads mode)
    'removeBodies': ({'mode': STR}, lambda impl: impl),
    # PF-051: a split keeps only the pieces named
    'splitBySurfaces': ({'keepAt': AT}, _g('split_keep_wrap')),
    # PF-020: up to next / up to body with an offset, up to next with an operation of its own
    'extrudeUpToNext': ({'operation': STR, 'targets': 'List<Solid>', 'offset': L}, _g('up_to_next_wrap')),
    'extrudeToBody': ({'offset': L}, lambda impl: impl),       # geometry_upto.op_up_to_body reads it
    # PF-041: offset from surface as a true offset, and flipped
    'extrudeToFace': (dict(OFFSET_FROM_SURFACE), lambda impl: impl),
    # PF-042 (from a vertex or a surface) and PF-043 (direction along a line or edge) on the one Extrude, read by geometry_extrude_unified
    'extrudeUnified': ({**OFFSET_FROM_SURFACE, 'fromVertex': AT, 'fromAt': AT, 'fromSolid': S, 'alongAxis': 'Line', 'alongAt': AT, 'alongSolid': S,
                        'contours': AT},     # PF-022: only the sketch regions these points fall in
                       _g('contours_wrap')),
    # PF-044: rib thickness on one side, rib draft
    'ribWall': ({'side': STR, 'draft': A}, _g('rib_wrap')),
    # PF-046: fillet by chord width; PF-047: offset-face chamfer, chamfer keep features, corner chamfer with three distances
    'filletEdges': ({'chordWidth': L, 'profile': STR, 'rho': 'Real'}, _g('fillet_profile_wrap')),     # PF-046 round 4: conic profile
    'chamferEdges': ({'measure': STR, 'keepFeatures': 'List<Solid>'}, _g('chamfer_offset_wrap')),
    'chamferVertex': ({'distance2': L, 'distance3': L}, _g('chamfer_vertex_wrap')),
    # PF-048: draft with an angle per face, and about a parting line
    'draftFaces': ({'angles': 'List<Angle>', 'partingAt': AT}, _g('draft_faces_wrap')),
    # PF-028: linear feature pattern of several features, up to a reference, varied spacing; PF-050: circular spacing per instance, direction 2
    'linearFeaturePattern': ({'features': 'List<Solid>', 'upToAt': AT, 'spacingIncrement': L}, _g('linear_more_wrap')),
    'circularFeaturePattern': ({'spacing': STR, 'count2': 'Integer', 'angle2': A}, _g('circular_more_wrap')),
    # PF-029: Pattern at points and Fill pattern of a feature; solid is the patterned body (or the first copy)
    'patternAtPoints': ({'feature': S}, lambda impl: _points_feature('points')(impl), {'solid': S}),
    'fillPattern': ({'feature': S}, lambda impl: _points_feature('fill')(impl), {'solid': S}),
    # PF-026: holes placed by distances from two edges
    'holeSeries': ({'edgeAt': AT, 'edgeDistances': 'List<Length>'}, _g('hole_edges_wrap')),
    # PF-027: a failed shell names the faces that stop it and a thickness that fits (no new input)
    'shellSolid': ({}, _g('shell_wrap')),
    # PF-024: merge tangent faces of a sweep
    'sweepProfile': ({'mergeTangent': B}, _g('merge_tangent_wrap')),
    # PF-025: thin loft (open ends), loft along a centreline
    'loftOptions': ({'thin': 'Boolean', 'wall': L, 'wallSide': STR, 'centreline': 'Curve'}, _g('loft_more_wrap')),
    # PF-023: thin revolve, and an angle past (or short of) an up-to end (upToOffset, read by geometry_model_options.revolve_more_wrap)
    'revolveProfile': ({'thin': B, 'wall': L, 'wallSide': STR, 'wall2': L, 'upToOffset': A}, _g('revolve_thin_wrap')),
    # PF-021: feature scope on the cut classes
    'extrudeCut': (dict(SCOPE), _g('scope_wrap')),
    'extrudeCutThroughAll': (dict(SCOPE), _g('scope_wrap')),
    'cutToFace': ({**SCOPE, **OFFSET_FROM_SURFACE}, _g('scope_wrap')),
    'cutUpToNext': (dict(SCOPE), _g('scope_wrap')),
    'revolveCut': (dict(SCOPE), _g('scope_wrap')),
}

BUILDERS = {'b7_compound': _b('make_compound'), 'b7_from_face': _b('make_from_face'), 'b7_angle_blend': _b('make_angle_blend'),
            'b7_draft': _b('make_draft_faces'), 'b7_move_face': _b('make_move_face'),
            'b7_thin_revolve': _b('make_thin_revolve'), 'b7_sweep_tool': _b('make_sweep_tool'), 'b7_unify': _b('make_unify')}
