"""Work package P2, surfaces: Surface > Create / Edit / Convert, curves from points (faired, fitted, joined) and point-cloud surfaces.

Surface values carry a `surface_spec` recipe (mtstudio/kernel/geometry_surface_recipes.py) so every later operation rebuilds them exactly."""


def _routing(*names):
    return {name: 'inputs.' + name for name in names}


def _call(module, function, *extra):
    def run(raw):
        return getattr(__import__(f'mtstudio.kernel.{module}', fromlist=['x']), function)(raw, *extra)
    return run


C, E, F = 'geometry_surface_create', 'geometry_surface_edit', 'geometry_point_fit'
CP = 'geometry_control_patch'

KERNEL_OPS = {
    'revolveSurface': ({'profile': 'Curve', 'axis': 'Line', 'angle': 'Angle', 'extent': 'String', 'angle2': 'Angle'}, {'surface': 'Surface'},
                       _routing('profile', 'axis', 'angle', 'extent', 'angle2'),
                       _call(C, 'op_revolve_surface'), 'Open CASCADE revolution of an open curve about an axis: a surface, not a solid'),
    'sweepSurface': ({'profile': 'Curve', 'path': 'Curve', 'mode': 'String'}, {'surface': 'Surface'}, _routing('profile', 'path', 'mode'),
                     _call(C, 'op_sweep_surface'), 'Open CASCADE pipe shell: an open curve swept along a path, a surface, not a solid'),
    'boundarySurface': ({'curves': 'List<Curve>', 'adjacent': 'List<Surface>', 'method': 'String', 'continuity': 'String', 'through': 'List<Point>',
                         'continuities': 'List<String>'}, {'surface': 'Surface'}, _routing('curves', 'adjacent', 'method', 'continuity', 'through', 'continuities'), _call(C, 'op_boundary_surface'),
                        'A surface across boundary curves: BRepFill_Filling tangent (G1) or curvature-continuous (G2) to neighbouring surfaces, or a Coons patch'),
    'offsetSurface': ({'surface': 'Surface', 'distance': 'Length'}, {'surface': 'Surface'}, _routing('surface', 'distance'), _call(C, 'op_offset_surface'),
                      'Open CASCADE offset of a surface along its normal (negative: against it)'),
    'ruledSurface': ({'curveA': 'Curve', 'curveB': 'Curve'}, {'surface': 'Surface'}, _routing('curveA', 'curveB'), _call(C, 'op_ruled_surface'),
                     'A ruled surface: straight lines from each point of one curve to the matching point of the other'),
    'blendSurface': ({'surfaceA': 'Surface', 'surfaceB': 'Surface', 'nearA': 'Point', 'nearB': 'Point', 'continuity': 'String', 'continuityB': 'String'},
                     {'surface': 'Surface'}, _routing('surfaceA', 'surfaceB', 'nearA', 'nearB', 'continuity', 'continuityB'), _call(C, 'op_blend_surface'),
                     'A bridge across the gap between an edge of one surface and an edge of another, tangent to both'),
    'trimSurface': ({'surface': 'Surface', 'tool': 'Surface', 'keep': 'Point', 'plane': 'Plane', 'curves': 'List<Curve>', 'extendTool': 'Length',
                     'more': 'List<Point>', 'mutual': 'Boolean', 'toolKeep': 'Point'}, {'surface': 'Surface'},
                    _routing('surface', 'tool', 'keep', 'plane', 'curves', 'extendTool', 'more', 'mutual', 'toolKeep'),
                    _call(E, 'op_trim_surface'), 'Splits a surface where another surface cuts it and keeps the side nearest a point'),
    'untrimSurface': ({'surface': 'Surface', 'fill': 'String', 'at': 'List<Point>'}, {'surface': 'Surface'}, _routing('surface', 'fill', 'at'), _call(E, 'op_untrim_surface'),
                      'The whole underlying surface of a trimmed surface: holes and trimmed corners removed'),
    'extendSurface': ({'surface': 'Surface', 'length': 'Length', 'near': 'List<Point>'}, {'surface': 'Surface'}, _routing('surface', 'length', 'near'),
                      _call(E, 'op_extend_surface'), 'Grows a surface past the edge nearest a point (or all edges) by a length, smoothly'),
    'sewSurfaces': ({'surfaces': 'List<Surface>', 'tolerance': 'Length'}, {'surface': 'Surface'}, _routing('surfaces', 'tolerance'), _call(E, 'op_sew_surfaces'),
                    'BRepBuilderAPI_Sewing: surfaces joined along the edges they share into one surface'),
    'stitchSurfaces': ({'surfaces': 'List<Surface>', 'tolerance': 'Length'}, {'solid': 'Solid'}, _routing('surfaces', 'tolerance'), _call(E, 'op_stitch_surfaces'),
                       'Surfaces that close a volume sewn into a closed solid (BRepBuilderAPI_Sewing + MakeSolid)'),
    'unstitchSolid': ({'solid': 'Solid', 'at': 'List<Point>'}, {'first': 'Surface', 'surfaces': 'List<Surface>', 'count': 'Integer'}, _routing('solid', 'at'), _call(E, 'op_unstitch'),
                      'Every face of a solid as its own surface'),
    'unstitchSurface': ({'surface': 'Surface', 'at': 'List<Point>'}, {'first': 'Surface', 'surfaces': 'List<Surface>', 'count': 'Integer'}, _routing('surface', 'at'),
                        _call(E, 'op_unstitch'),
                        'Every face of a sewn surface as its own surface'),
    'reverseNormal': ({'surface': 'Surface', 'at': 'List<Point>'}, {'surface': 'Surface'}, _routing('surface', 'at'), _call(E, 'op_reverse_normal'),
                      'The same surface facing the other way (its normal reversed)'),
    'fairSurface': ({'surface': 'Surface', 'smoothness': 'Real', 'at': 'List<Point>', 'iterations': 'Integer', 'tolerance': 'Length'}, {'surface': 'Surface'},
                    _routing('surface', 'smoothness', 'at', 'iterations', 'tolerance'), _call(E, 'op_fair_surface'),
                    'A surface re-fitted as one smooth B-spline: less bending and fewer ripples, close to the original'),
    'surfaceFiller': ({'surface': 'Surface', 'near': 'Point', 'continuity': 'String', 'through': 'List<Point>'}, {'surface': 'Surface'},
                      _routing('surface', 'near', 'continuity', 'through'), _call(E, 'op_surface_filler'),
                      'GeomPlate: a patch across the open boundary of a surface nearest a point (a hole), tangent to the surface around it'),
    'matchSurface': ({'surface': 'Surface', 'target': 'Surface', 'near': 'Point', 'continuity': 'String'}, {'surface': 'Surface'},
                     _routing('surface', 'target', 'near', 'continuity'), _call(E, 'op_match_surface'),
                     'Rebuilds a surface so its edge nearest a point lies on the target surface\'s edge, tangent (G1) or curvature continuous (G2) to it'),
    'convertToNurbs': ({'surface': 'Surface'}, {'surface': 'Surface'}, _routing('surface'), _call(E, 'op_convert_to_nurbs'),
                       'BRepBuilderAPI_NurbsConvert: every face and edge of a surface as a B-spline'),
    'fitCurve': ({'points': 'List<Point>', 'tolerance': 'Length'}, {'curve': 'Curve', 'deviation': 'Length'}, _routing('points', 'tolerance'), _call(F, 'op_fit_curve'),
                 'GeomAPI_PointsToBSpline: a smooth B-spline within a tolerance of measured points, and how far it strays'),
    'fairedCurve': ({'startPoint': 'Point', 'endPoint': 'Point', 'plane': 'Plane', 'startAngle': 'Angle', 'endAngle': 'Angle', 'height': 'Length', 'style': 'String'},
                    {'curve': 'Curve'}, _routing('startPoint', 'endPoint', 'plane', 'startAngle', 'endAngle', 'height', 'style'), _call(F, 'op_faired_curve'),
                    'FairCurve: the fair line a thin batten takes between two ends at given angles (hull and fuselage lines)'),
    'joinCurves': ({'curves': 'List<Curve>'}, {'curve': 'Curve'}, _routing('curves'), _call(F, 'op_join_curves'),
                   'GeomConvert_CompCurveToBSplineCurve: curves that meet end to end joined into one B-spline'),
    'gridSurface': ({'points': 'List<Point>', 'columns': 'Integer'}, {'surface': 'Surface'}, _routing('points', 'columns'), _call(F, 'op_grid_surface'),
                    'GeomAPI_PointsToBSplineSurface: a surface through every point of a grid, rows of `columns` points'),
    'pointCloudSurface': ({'points': 'List<Point>', 'tolerance': 'Length'}, {'surface': 'Surface'}, _routing('points', 'tolerance'), _call(F, 'op_point_cloud_surface'),
                          'GeomPlate: a smooth surface pulled through scattered measured points'),
    'controlPointSurface': ({'points': 'List<Point>', 'columns': 'Integer', 'degreeU': 'Integer', 'degreeV': 'Integer'}, {'surface': 'Surface'},
                            _routing('points', 'columns', 'degreeU', 'degreeV'), _call(CP, 'op_control_patch'),
                            'A B-spline surface drawn by its grid of control points, at a chosen degree each way, on clamped even knots'),
    'rebuildSurface': ({'surface': 'Surface', 'pointsU': 'Integer', 'pointsV': 'Integer', 'degreeU': 'Integer', 'degreeV': 'Integer'}, {'surface': 'Surface', 'deviation': 'Length'},
                       _routing('surface', 'pointsU', 'pointsV', 'degreeU', 'degreeV'), _call(CP, 'op_rebuild_surface'),
                       'A surface rebuilt as a B-spline of a chosen degree and number of control points (least squares), with the largest deviation'),
    'mergeSurfaces': ({'first': 'Surface', 'second': 'Surface', 'degree': 'Integer', 'points': 'Integer', 'tolerance': 'Length'}, {'surface': 'Surface', 'deviation': 'Length'},
                      _routing('first', 'second', 'degree', 'points', 'tolerance'), _call(CP, 'op_merge_surfaces'),
                      'Two surfaces that meet along an edge made into one B-spline surface (least squares), with the largest deviation'),
}

BUILDERS = {'p2_stitch': lambda s: __import__('mtstudio.kernel.geometry_surface_edit', fromlist=['x']).make_stitch(s)}
