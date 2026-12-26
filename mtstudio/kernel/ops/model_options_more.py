"""P14 Model-tab options (tools/feature_gaps/options_gaps.py, results in options_results_p14.py): the rest of the SolidCraft options after
P11, added to existing operations (EXTENDS: the names, and so every saved model, stay; the new inputs default to today's result) and the
new operations they need. Geometry lives in geometry_model_options and geometry_placed_features."""


def _call(module, name):
    def run(raw):
        import importlib
        return getattr(importlib.import_module(f'mtstudio.kernel.{module}'), name)(raw)
    return run


def _w(name, module='geometry_model_options'):
    """A wrapper looked up when the operation table is built."""
    def wrap(impl):
        import importlib
        return getattr(importlib.import_module(f'mtstudio.kernel.{module}'), name)(impl)
    return wrap


def _r(*names):
    return {name: 'inputs.' + name for name in names}


G, M, PL, MO, AR, SW = 'geometry_model_options', 'geometry_placed_features', 'geometry_plastic_options', 'geometry_modify_options', 'geometry_arrange_options', 'geometry_sweep_options'
S, AT, P, L, B, STR, A, R, I = 'Solid', 'List<Point>', 'Plane', 'Length', 'Boolean', 'String', 'Angle', 'Real', 'Integer'
OPERATION = {'operation': STR, 'targets': 'List<Solid>'}

EXTENDS = {
    # extrude: start from an object; draft corner rule
    'extrudeToPlane': ({'fromPlane': 'List<Plane>'}, _w('from_plane_wrap')),
    'extrudeDrafted': ({'corners': STR}, _w('drafted_corners_wrap')),
    # revolve: the axis straight from an edge or round face, up to a point or a plane through the axis
    'revolveProfile': ({'axisSolid': S, 'axisAt': AT, 'upTo': AT, 'upToPlane': 'List<Plane>', 'upToSolid': S, 'upToFaceAt': AT}, _w('revolve_more_wrap')),
    # tangent plane tangent to a reference plane or through a line
    'tangentPlane': ({'reference': 'List<Plane>', 'referenceLine': 'List<Line>'}, _w('tangent_reference_wrap')),
    # holes: placed from two edges, up to a face, tap ease-out
    'holeWizard': ({'edgeAt': AT, 'edgeDistances': 'List<Length>', 'upToAt': AT, 'easeOut': STR}, _w('hole_more_wrap', M)),
    'holeSeries': ({'upToAt': AT, 'easeOut': STR}, _w('series_more_wrap', M)),
    # thread on face: up to a face, both hands
    'threadOnFace': ({'upToAt': AT, 'easeOut': L}, _w('thread_more_wrap', M)),
    # plastic: rest with round corners or along one wall, rib extended to the walls, web along the sketch normal and flipped
    'rest': ({'radius': L, 'along': AT}, _w('rest_more_wrap', PL)),
    'ribWall': ({'extend': B}, _w('rib_extend_wrap', PL)),
    'web': ({'direction': STR, 'flip': B}, _w('web_more_wrap', PL)),
    # modify: press pull an edge, offset face without healing, split face without inner loops, boundary fill keeping its tools, sheet bends
    'pressPull': ({'edgeAt': AT, 'edgeShape': STR}, _w('press_pull_edges_wrap', MO)),
    'offsetFaces': ({'heal': B}, _w('offset_heal_wrap', MO)),
    'splitFace': ({'keepLoops': B}, _w('split_loops_wrap', MO)),
    'boundaryFill': ({'keepTools': B}, _w('fill_tools_wrap', MO)),
    # sheetConvertAny bends: declared in sheet_options.py (P14 and P15 added the same input; op_convert_any reads it)
    # arrange: move about a point or face, by a matrix, several bodies; pattern alignment; two-way feature pattern; align options; path flip
    'moveCopy': ({'about': STR, 'pivot': AT, 'aboutSolid': S, 'aboutAt': AT, 'matrix': 'List<Real>', 'solids': 'List<Solid>'}, _w('move_more_wrap', AR)),
    'rectangularPattern': ({'alignment': STR, 'reverse': B}, _w('rect_more_wrap', AR)),
    'linearFeaturePattern': ({'nx2': R, 'ny2': R, 'nz2': R, 'spacing2': L, 'count2': I}, _w('feature_grid_wrap', AR)),
    'alignSolid': ({'flip': B, 'axes': STR, 'angle': A}, _w('align_more_wrap', AR)),
    'placeOnPath': ({'flip': B}, _w('place_flip_wrap', AR)),
    # sweep: the path from body edges, one or two rails with the fit
    'sweepProfile': ({'pathSolid': S, 'pathAt': AT, 'rails': 'List<Curve>', 'fit': STR}, _w('sweep_rails_wrap', SW)),
}

KERNEL_OPS = {
    'extrudeToPoint': ({'profile': 'ClosedProfile', 'plane': P, 'point': 'Point', 'offset': L, 'fromPlane': 'List<Plane>', **OPERATION}, {'solid': S},
                       _r('profile', 'plane', 'point', 'offset', 'fromPlane', 'operation', 'targets'), _call(G, 'op_extrude_to_point'),
                       'Extrude a closed profile up to a vertex or point: the end lies on the plane through it square to the extrusion, plus an offset'),
    'pointOnPlane': ({'plane': P, 'point': 'Point', 'u': L, 'v': L}, {'point': 'Point', 'distance': L}, _r('plane', 'point', 'u', 'v'),
                     _call(G, 'op_point_on_plane'), 'A point on a plane: a point dropped square onto it (or its origin), slid along its sketch axes'),
    'pointFromEdges': ({'solid': S, 'at': AT, 'edgeAt': AT, 'distances': 'List<Length>'}, {'point': 'Point'}, _r('solid', 'at', 'edgeAt', 'distances'),
                       _call(M, 'op_point_from_edges'), 'A point on a flat face at distances in from two straight edges of it'),
    'cylinderAt': ({'base': 'Point', 'direction': STR, 'dx': R, 'dy': R, 'dz': R, 'height': L, 'radius': L, 'diameter': L, 'solid': S, 'at': AT,
                    'edgeAt': AT, 'edgeDistances': 'List<Length>', **OPERATION}, {'solid': S},
                   _r('base', 'direction', 'dx', 'dy', 'dz', 'height', 'radius', 'diameter', 'solid', 'at', 'edgeAt', 'edgeDistances', 'operation', 'targets'),
                   _call(M, 'op_cylinder_at'), 'A cylinder from a base centre along X, Y, Z, a vector or out of a picked face, placed by distances from two edges'),
    'sketchPoints': ({'plane': P}, {'plane': P, 'points': AT, 'count': I}, _r('plane'), _call(M, 'op_sketch_points'),
                     'The points drawn on their own in a sketch (hole centres), read from the plane the Sketch gives'),
    'faceFrame': ({'solid': S, 'part': S, 'at': AT, 'x': L, 'y': L, 'z': L, 'spin': A, 'inverse': B}, {'solid': S},
                  _r('solid', 'part', 'at', 'x', 'y', 'z', 'spin', 'inverse'), _call(PL, 'op_face_frame'),
                  'A solid carried between a local frame at (x, y, z), +Z up, and the frame of a picked face (its outward normal as +Z)'),
    'plasticDefaults': ({'solid': S, 'use': B, 'draft': A, 'ribThickness': L, 'wall': L},
                       {'solid': S, 'draft': A, 'ribThickness': L, 'wall': L, 'nominalRadius': L, 'clearance': L, 'knifeEdge': L, 'revealHeight': L},
                        _r('solid', 'use', 'draft', 'ribThickness', 'wall'), _call(PL, 'op_plastic_defaults'),
                        "The part's plastic rule numbers for a feature: the least draft and the rib thickness (rib ratio x wall)"),
    'lipOnRim': ({'solid': S, 'at': AT, 'kind': STR, 'side': STR, 'width': L, 'height': L, 'clearance': L}, {'solid': S},
                 _r('solid', 'at', 'kind', 'side', 'width', 'height', 'clearance'), _call(PL, 'op_lip_on_rim'),
                 'A lip raised on, or a groove cut into, the rim face of a shelled body along its inside or outside edge'),
    'openFaces': ({'solid': S, 'selector': STR, 'at': AT}, {'surface': 'Surface'}, _r('solid', 'selector', 'at'), _call(MO, 'op_open_faces'),
                  'Delete face with heal off: the picked faces taken away and the gap left open, an open skin (a surface body)'),
    'circularLayout': ({'axis': 'Line', 'solid': S, 'at': AT, 'count': I, 'angle': A, 'spacing': STR, 'alignment': STR, 'reverse': B},
                       {'axis': 'Line', 'angles': 'List<Angle>'}, _r('axis', 'solid', 'at', 'count', 'angle', 'spacing', 'alignment', 'reverse'),
                       _call(AR, 'op_circular_layout'), 'The axis (given, or a round face or edge picked) and the angles of a circular pattern'),
    'pathFeaturePattern': ({'feature': S, 'path': 'Curve', 'count': I, 'spacing': L, 'orientation': STR, 'flip': B}, {'solid': S},
                           _r('feature', 'path', 'count', 'spacing', 'orientation', 'flip'), _call(AR, 'op_path_feature_pattern'),
                           'Copies of a feature (cut, hole, boss) along a path on its own body, turned with the path or slid'),
    'autoPlane': ({'solid': S, 'at': AT, 'constraints': 'List<String>', 'distance': L, 'angle': A, 'count': I}, {'plane': P, 'planes': 'List<Plane>', 'method': STR},
                  _r('solid', 'at', 'constraints', 'distance', 'angle', 'count'), _call('geometry_auto_construct', 'op_auto_plane'),
                  'A reference plane from 1 to 3 picks (faces, edges, corners): the method is chosen from what is picked, or solved from a '
                  'constraint per pick (coincident, parallel, perpendicular, angle, offset, mid); count planes (Round 3 PF-037)'),
    'autoAxis': ({'solid': S, 'at': AT, 'length': L}, {'axis': 'Line', 'method': STR}, _r('solid', 'at', 'length'), _call('geometry_auto_construct', 'op_auto_axis'),
                 'An axis from 1 or 2 picks (a round face, an edge, a flat face, corners): the method is chosen from what is picked'),
    'autoPoint': ({'solid': S, 'at': AT}, {'point': 'Point', 'method': STR}, _r('solid', 'at'), _call('geometry_auto_construct', 'op_auto_point'),
                  'A point from 1 to 3 picks (a corner, an edge, a face): the method is chosen from what is picked'),
    'guidedLoft': ({'profiles': 'List<ClosedProfile>', 'guides': 'List<Curve>', 'fit': STR, 'continuity': STR, 'pieces': STR, **OPERATION}, {'solid': S},
                   _r('profiles', 'guides', 'fit', 'continuity', 'pieces', 'operation', 'targets'), _call(SW, 'op_guided_loft'),
                   'Open CASCADE ThruSections through profiles and sections built along guide curves: a loft whose skin follows the guides'),
    'wrapProfile': ({'solid': S, 'profile': 'ClosedProfile'}, {'profile': 'ClosedProfile'}, _r('solid', 'profile'), _call(SW, 'op_wrap_profile'),
                    'A profile made ready to wrap round the cylinder face under it: projected, it lands at its true lengths round the face'),
    'faceOutline': ({'solid': S, 'at': AT}, {'profile': 'ClosedProfile', 'plane': P}, _r('solid', 'at'), _call(M, 'op_face_outline'),
                    "A flat face's outline (holes and all) as a closed profile on its plane: the face outline brought in on creation"),
    'annularSector': ({'centerX': L, 'centerY': L, 'centerZ': L, 'innerRadius': L, 'outerRadius': L, 'startAngle': A, 'endAngle': A, 'segments': I},
                      {'points': 'List<Point>', 'profile': 'ClosedProfile'},
                      _r('centerX', 'centerY', 'centerZ', 'innerRadius', 'outerRadius', 'startAngle', 'endAngle', 'segments'), _call(M, 'op_annular_sector'),
                      'A ring sector in the plane x = centerX, its two curved sides true arcs'),
}

PLANE_OPS = ('autoPlane',)      # drawn as a reference plane until something uses it

BUILDERS = {
    'p14_sections': lambda s: __import__('mtstudio.kernel.geometry_sweep_options', fromlist=['x']).make_sections(s),
    'p14_offset_slab': lambda s: __import__('mtstudio.kernel.geometry_modify_options', fromlist=['x']).make_offset_slab(s),
    'p14_lip_on_rim': lambda s: __import__('mtstudio.kernel.geometry_plastic_options', fromlist=['x']).make_lip_on_rim(s),
    'p14_rest': lambda s: __import__('mtstudio.kernel.geometry_plastic_options', fromlist=['x']).make_rest(s),
    'p14_grown': lambda s: __import__('mtstudio.kernel.geometry_plastic_options', fromlist=['x']).make_grown(s),
    'p14_sharp_draft': lambda s: __import__('mtstudio.kernel.geometry_model_options', fromlist=['x']).make_sharp_draft(s),
}
