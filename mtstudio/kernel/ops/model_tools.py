"""P1 Model > Create, Modify and Arrange, the Plastic Web and Rest, and the Open CASCADE form features and laws (BRepFeat, fillet and
sweep laws, loft options, evolved sweeps, half-spaces and wedges). Geometry lives in geometry_bodies, geometry_face_edit, geometry_arrange,
geometry_features and geometry_laws."""


def _r(*names):
    return {name: 'inputs.' + name for name in names}


def _call(module, name):
    def run(raw):
        import importlib
        return getattr(importlib.import_module(f'mtstudio.kernel.{module}'), name)(raw)
    return run


def _solid(module, name):
    run = _call(module, name)
    return run


S, AT, P, L, B, STR = 'Solid', 'List<Point>', 'Plane', 'Length', 'Boolean', 'String'

KERNEL_OPS = {
    # create
    'boundingSolid': ({'solid': S, 'kind': STR, 'margin': L}, {'solid': S, 'length': L, 'width': L, 'thickness': L}, _r('solid', 'kind', 'margin'),
                      _call('geometry_bodies', 'op_bounding_solid'), 'The smallest box round a solid, lined up with the axes or turned to fit (Open CASCADE Bnd_OBB): stock size'),
    'boundaryFill': ({'solids': 'List<Solid>', 'planes': 'List<Plane>', 'surfaces': 'List<Surface>', 'at': AT}, {'solid': S}, _r('solids', 'planes', 'surfaces', 'at'),
                     _call('geometry_bodies', 'op_boundary_fill'), 'Open CASCADE BOPAlgo_MakerVolume: the cells that solids, planes and surfaces close, kept where the points are'),
    'wedge': ({'corner': 'Point', 'sizeX': L, 'sizeY': L, 'sizeZ': L, 'topLength': L, 'topOffset': L}, {'solid': S},
              _r('corner', 'sizeX', 'sizeY', 'sizeZ', 'topLength', 'topOffset'), _call('geometry_bodies', 'op_wedge'),
              'Open CASCADE BRepPrimAPI_MakeWedge: a box whose top is narrowed in X (a ramp, a chock, a tapered block)'),
    'web': ({'solid': S, 'points': AT, 'plane': P, 'thickness': L}, {'solid': S}, _r('solid', 'points', 'plane', 'thickness'),
            _call('geometry_features', 'op_web'), 'Open CASCADE BRepFeat_MakeLinearForm: a thin web from an open line out to the walls it meets'),
    'rest': ({'solid': S, 'plane': P, 'width': L, 'depth': L, 'at': AT}, {'solid': S}, _r('solid', 'plane', 'width', 'depth', 'at'),
             _call('geometry_features', 'op_rest'), 'A ledge round the inside of a hollow part, for a lid or a board to rest on'),
    # modify
    'offsetFaces': ({'solid': S, 'at': AT, 'distance': L}, {'solid': S}, _r('solid', 'at', 'distance'), _call('geometry_face_edit', 'op_offset_faces'),
                    'Open CASCADE BRepOffset_MakeOffset with an offset per face: picked faces (flat or curved) moved along their normals'),
    'offsetFaceSurface': ({'solid': S, 'at': AT, 'distance': L}, {'surface': 'Surface', 'area': 'Real'}, _r('solid', 'at', 'distance'),
                      _call('geometry_face_edit', 'op_offset_surface'), 'Open CASCADE BRepOffset_MakeSimpleOffset: a picked face copied as a surface a distance off it'),
    'replaceFace': ({'solid': S, 'at': AT, 'plane': P, 'target': S, 'targetAt': AT}, {'solid': S}, _r('solid', 'at', 'plane', 'target', 'targetAt'),
                    _call('geometry_face_edit', 'op_replace_face'), 'A face swapped for a plane or a face of another solid, the solid extended or cut back to it (BRepFeat_MakePrism)'),
    'reshapeFace': ({'solid': S, 'at': AT, 'through': AT}, {'solid': S}, _r('solid', 'at', 'through'), _call('geometry_face_edit', 'op_reshape_face'),
                    'A face rebuilt through its edges and given points (BRepOffsetAPI_MakeFilling) and put back with BRepTools_ReShape'),
    'splitFace': ({'solid': S, 'at': AT, 'plane': P}, {'solid': S}, _r('solid', 'at', 'plane'), _call('geometry_face_edit', 'op_split_face'),
                  'Open CASCADE BRepFeat_SplitShape: a face cut in two along the line a plane makes on it'),
    'removeBodies': ({'solid': S, 'at': AT}, {'solid': S}, _r('solid', 'at'), _call('geometry_bodies', 'op_remove_bodies'),
                     'A multi-body result without the bodies the points name; their history is kept'),
    'halfSpaceTrim': ({'solid': S, 'plane': P, 'keep': 'Point'}, {'solid': S}, _r('solid', 'plane', 'keep'), _call('geometry_bodies', 'op_half_space_trim'),
                      'Open CASCADE BRepPrimAPI_MakeHalfSpace: the part of a solid on the side of a plane that holds a point'),
    'filletLaw': ({'solid': S, 'radii': 'List<Length>', 'shape': STR, 'selector': STR, 'at': AT}, {'solid': S}, _r('solid', 'radii', 'shape', 'selector', 'at'),
                  _call('geometry_laws', 'op_fillet_law'), 'Open CASCADE fillet with a radius law through several radii along each edge, and a blend shape'),
    # arrange
    'moveCopy': ({'solid': S, 'dx': L, 'dy': L, 'dz': L, 'axis': 'Line', 'angle': 'Angle', 'copy': B, 'count': 'Integer'}, {'solid': S},
                 _r('solid', 'dx', 'dy', 'dz', 'axis', 'angle', 'copy', 'count'), _call('geometry_arrange', 'op_move_copy'),
                 'Turn and shift a solid in one step, optionally keeping the original and making several copies'),
    'rectangularPattern': ({'solid': S, 'dxA': L, 'dyA': L, 'dzA': L, 'countA': 'Integer', 'dxB': L, 'dyB': L, 'dzB': L, 'countB': 'Integer',
                            'skip': 'List<String>', 'skipInstances': 'List<Integer>', 'join': B}, {'solid': S, 'count': 'Integer'},
                           _r('solid', 'dxA', 'dyA', 'dzA', 'countA', 'dxB', 'dyB', 'dzB', 'countB', 'skip', 'skipInstances', 'join'), _call('geometry_arrange', 'op_rectangular_pattern'),
                           'A two-way grid of copies of a solid with places left out'),
    'alignSolid': ({'solid': S, 'at': AT, 'target': S, 'targetAt': AT, 'kind': STR, 'mode': STR, 'offset': L}, {'solid': S},
                   _r('solid', 'at', 'target', 'targetAt', 'kind', 'mode', 'offset'), _call('geometry_arrange', 'op_align'),
                   'Move a solid so a picked face or edge lines up with one of another solid (face to face, or axis on axis)'),
    # form features (BRepFeat)
    'featureExtrude': ({'solid': S, 'profile': 'ClosedProfile', 'plane': P, 'operation': STR, 'extent': STR, 'target': S, 'at': AT, 'distance': L, 'draft': 'Angle', 'reverse': B},
                       {'solid': S}, _r('solid', 'profile', 'plane', 'operation', 'extent', 'target', 'at', 'distance', 'draft', 'reverse'),
                       _call('geometry_features', 'op_feature_extrude'), 'Open CASCADE BRepFeat_MakePrism / MakeDPrism: a profile added or cut up to a face, through all or a distance, drafted'),
    'featureRevolve': ({'solid': S, 'profile': 'ClosedProfile', 'axis': 'Line', 'angle': 'Angle', 'operation': STR}, {'solid': S},
                       _r('solid', 'profile', 'axis', 'angle', 'operation'), _call('geometry_features', 'op_feature_revolve'),
                       'Open CASCADE BRepFeat_MakeRevol: a profile turned about an axis and added to or cut from a solid'),
    'featureSweep': ({'solid': S, 'profile': 'ClosedProfile', 'path': 'Curve', 'operation': STR}, {'solid': S}, _r('solid', 'profile', 'path', 'operation'),
                     _call('geometry_features', 'op_feature_sweep'), 'Open CASCADE BRepFeat_MakePipe: a profile swept along a path and added to or cut from a solid'),
    'glueSolids': ({'target': S, 'tool': S}, {'solid': S}, _r('target', 'tool'), _call('geometry_features', 'op_glue'),
                   'Open CASCADE BRepFeat_Gluer: two solids joined on the faces where they touch'),
    # laws
    'sweepSections': ({'path': 'Curve', 'profiles': 'List<ClosedProfile>', 'scales': 'List<Real>', 'law': STR, 'orientation': STR}, {'solid': S},
                      _r('path', 'profiles', 'scales', 'law', 'orientation'), _call('geometry_laws', 'op_sweep_sections'),
                      'Open CASCADE pipe shell through several sections, or one section scaled by a law (linear, S, smooth)'),
    'loftOptions': ({'profiles': 'List<ClosedProfile>', 'ruled': B, 'smoothing': B, 'continuity': STR, 'startPoint': 'Point', 'endPoint': 'Point', 'compatible': B},
                    {'solid': S}, _r('profiles', 'ruled', 'smoothing', 'continuity', 'startPoint', 'endPoint', 'compatible'), _call('geometry_laws', 'op_loft_options'),
                    'Open CASCADE ThruSections with its options: ruled or smooth, continuity, smoothing, a loft to a point'),
    'evolvedSweep': ({'points': AT, 'profile': AT}, {'solid': S}, _r('points', 'profile'), _call('geometry_laws', 'op_evolved_sweep'),
                     'Open CASCADE BRepOffsetAPI_MakeEvolved: a profile carried round a closed planar outline, corners by offsetting'),
}


def _builder(module, name):
    def make(spec):
        import importlib
        return getattr(importlib.import_module(f'mtstudio.kernel.{module}'), name)(spec)
    return make


BUILDERS = {
    'p1_frame_box': _builder('geometry_bodies', 'make_frame_box'),
    'p1_boundary_fill': _builder('geometry_bodies', 'make_boundary_fill'),
    'p1_remove_bodies': _builder('geometry_bodies', 'make_remove_bodies'),
    'p1_half_space': _builder('geometry_bodies', 'make_half_space'),
    'p1_wedge': _builder('geometry_bodies', 'make_wedge'),
    'p1_offset_faces': _builder('geometry_face_edit', 'make_offset_faces'),
    'p1_replace_face': _builder('geometry_face_edit', 'make_replace_face'),
    'p1_reshape_face': _builder('geometry_face_edit', 'make_reshape_face'),
    'p1_split_face': _builder('geometry_face_edit', 'make_split_face'),
    'p1_bodies': _builder('geometry_arrange', 'make_bodies'),
    'p1_feature_extrude': _builder('geometry_features', 'make_feature_extrude'),
    'p1_feature_revolve': _builder('geometry_features', 'make_feature_revolve'),
    'p1_feature_sweep': _builder('geometry_features', 'make_feature_sweep'),
    'p1_web': _builder('geometry_features', 'make_web'),
    'p1_glue': _builder('geometry_features', 'make_glue'),
    'p1_rest': _builder('geometry_features', 'make_rest'),
    'p1_fillet_law': _builder('geometry_laws', 'make_fillet_law'),
    'p1_sweep_sections': _builder('geometry_laws', 'make_sweep_sections'),
    'p1_loft_options': _builder('geometry_laws', 'make_loft_options'),
    'p1_evolved': _builder('geometry_laws', 'make_evolved'),
}
