"""P1 Model > Construct: reference planes, axes and points worked out from picked faces, edges and vertices, a 3D arc, and exact
surface-surface and curve-surface intersections (geometry_construct.py, geometry_laws.op_arc_3d)."""


def _r(*names):
    return {name: 'inputs.' + name for name in names}


def _c(name):
    def run(raw):
        from mtstudio.kernel import geometry_construct
        return getattr(geometry_construct, name)(raw)
    return run


def _arc(raw):
    from mtstudio.kernel.geometry_laws import op_arc_3d
    return op_arc_3d(raw)


S, AT = 'Solid', 'List<Point>'

KERNEL_OPS = {
    'midPlane': ({'solid': S, 'at': AT}, {'plane': 'Plane'}, _r('solid', 'at'), _c('op_mid_plane'),
                 'The plane halfway between two flat faces picked on a solid (parallel faces), or halving the angle between two that meet'),
    'planeThroughEdges': ({'solid': S, 'at': AT}, {'plane': 'Plane'}, _r('solid', 'at'), _c('op_plane_through_edges'),
                          'The plane through two straight edges of a solid that lie in one plane'),
    'planeThroughAxisPoint': ({'axis': 'Line', 'point': 'Point', 'solid': S, 'at': AT, 'axisSource': 'String'}, {'plane': 'Plane'},
                              _r('axis', 'point', 'solid', 'at', 'axisSource'), _c('op_plane_through_axis_point'),
                              'The plane that holds an axis and a point off it'),
    'planeThroughThreePoints': ({'first': 'Point', 'second': 'Point', 'third': 'Point'}, {'plane': 'Plane'}, _r('first', 'second', 'third'),
                                _c('op_plane_through_three_points'), 'Open CASCADE GC_MakePlane: the plane through three points'),
    'tangentPlane': ({'solid': S, 'at': AT, 'flip': 'Boolean'}, {'plane': 'Plane'}, _r('solid', 'at', 'flip'), _c('op_tangent_plane'),
                     'The plane touching a face (curved or flat) at a picked point, its normal the face normal there'),
    'planeAlongPath': ({'path': 'Curve', 'measure': 'String', 'distance': 'Length', 'fraction': 'Real'}, {'plane': 'Plane', 'point': 'Point'},
                       _r('path', 'measure', 'distance', 'fraction'), _c('op_plane_along_path'),
                       'Open CASCADE GCPnts_AbscissaPoint: the plane square to a curve a distance (or a fraction of its length) along it'),
    'perpendicularPlane': ({'axis': 'Line', 'plane': 'Plane', 'point': 'Point'}, {'plane': 'Plane'}, _r('axis', 'plane', 'point'), _c('op_perpendicular_plane'),
                           'A plane through an axis square to a plane, or square to the axis through a point'),
    'axisThroughRound': ({'solid': S, 'at': AT, 'startNear': 'Point', 'flip': 'Boolean', 'standOff': 'Length'}, {'axis': 'Line', 'radius': 'Length'}, _r('solid', 'at', 'startNear', 'flip', 'standOff'),
                         _c('op_axis_through_round'),
                         'The axis of a picked cylinder, cone, torus or sphere face, as long as the face'),
    'axisNormalToFace': ({'solid': S, 'at': AT, 'length': 'Length'}, {'axis': 'Line'}, _r('solid', 'at', 'length'), _c('op_axis_normal_to_face'),
                         'An axis standing square out of a face at the picked point'),
    'axisThroughPlanes': ({'planeA': 'Plane', 'planeB': 'Plane', 'length': 'Length'}, {'axis': 'Line'}, _r('planeA', 'planeB', 'length'), _c('op_axis_through_planes'),
                          'The line where two planes meet (Open CASCADE IntAna)'),
    'axisThroughEdge': ({'solid': S, 'at': AT}, {'axis': 'Line'}, _r('solid', 'at'), _c('op_axis_through_edge'),
                        'The axis of a picked edge: a straight edge itself, or the axis of a circular edge'),
    'pointAtVertex': ({'solid': S, 'at': AT}, {'point': 'Point'}, _r('solid', 'at'), _c('op_point_at_vertex'),
                      'The corner (vertex) of a solid nearest to a pick'),
    'pointThroughEdges': ({'solid': S, 'at': AT}, {'point': 'Point', 'distance': 'Length'}, _r('solid', 'at'), _c('op_point_through_edges'),
                          'Open CASCADE BRepExtrema_DistShapeShape: where two picked edges cross (or halfway across the gap between them)'),
    'pointThroughPlanes': ({'planeA': 'Plane', 'planeB': 'Plane', 'planeC': 'Plane'}, {'point': 'Point'}, _r('planeA', 'planeB', 'planeC'), _c('op_point_through_planes'),
                           'The point three planes share (Open CASCADE IntAna_Int3Pln)'),
    'pointAtCentre': ({'solid': S, 'at': AT}, {'point': 'Point', 'radius': 'Length'}, _r('solid', 'at'), _c('op_point_at_centre'),
                      'The centre of the circular edge, sphere or torus nearest to a pick, with its axis as direction'),
    'pointAtEdgePlane': ({'solid': S, 'at': AT, 'plane': 'Plane', 'extend': 'Boolean'}, {'point': 'Point', 'count': 'Integer'}, _r('solid', 'at', 'plane', 'extend'),
                         _c('op_point_at_edge_plane'), 'Open CASCADE GeomAPI_IntCS: where a picked edge pierces a plane'),
    'pointAtEdgeFace': ({'solid': S, 'at': AT, 'target': S, 'targetAt': AT}, {'point': 'Point', 'count': 'Integer'}, _r('solid', 'at', 'target', 'targetAt'),
                        _c('op_point_at_edge_face'), 'Open CASCADE GeomAPI_IntCS: where a picked edge pierces a picked face, kept inside the face'),
    'surfaceIntersection': ({'solidA': S, 'atA': AT, 'solidB': S, 'atB': AT, 'trim': 'String'}, {'curve': 'Curve', 'length': 'Length', 'loops': 'Integer'},
                            _r('solidA', 'atA', 'solidB', 'atB', 'trim'), _c('op_surface_intersection'),
                            'Open CASCADE GeomAPI_IntSS / section: the exact line where two picked faces (or their whole surfaces) meet'),
    'arc3d': ({'start': 'Point', 'middle': 'Point', 'end': 'Point'}, {'curve': 'Curve', 'centre': 'Point', 'radius': 'Length', 'length': 'Length'},
              _r('start', 'middle', 'end'), _arc, 'Open CASCADE GC_MakeArcOfCircle: the exact arc through three points in space'),
}

# planes drawn as reference planes in the 3D view until something uses them
PLANE_OPS = ('midPlane', 'planeThroughEdges', 'planeThroughAxisPoint', 'planeThroughThreePoints', 'tangentPlane', 'planeAlongPath', 'perpendicularPlane')
