"""P11 Model-tab options (tools/feature_gaps/options_gaps.py): SolidCraft options added to existing operations (EXTENDS: the names, and
so every saved model, stay; the new inputs default to today's result) and the few new operations they need. Geometry lives in
geometry_feature_options and geometry_thread_forms."""


def _call(module, name):
    def run(raw):
        import importlib
        return getattr(importlib.import_module(f'mtstudio.kernel.{module}'), name)(raw)
    return run


def _fo(name, *args):
    """A wrapper from geometry_feature_options, looked up when the operation table is built."""
    def wrap(impl):
        import importlib
        found = getattr(importlib.import_module('mtstudio.kernel.geometry_feature_options'), name)
        return (found(*args) if args else found)(impl)
    return wrap


def _tf(name):
    import importlib
    return getattr(importlib.import_module('mtstudio.kernel.geometry_thread_forms'), name)


def _both(*wraps):
    """Several wrappers in one: the first given is the innermost."""
    def wrap(impl):
        for one in wraps:
            impl = one(impl)
        return impl
    return wrap


S, AT, P, L, B, STR, A = 'Solid', 'List<Point>', 'Plane', 'Length', 'Boolean', 'String', 'Angle'
OPERATION = {'operation': STR, 'targets': 'List<Solid>'}
FO = 'geometry_feature_options'
HOLE = {'head': STR, 'headGap': L, 'cboreDiameter': L, 'cboreDepth': L, 'csinkDiameter': L, 'csinkAngle': A}


def _op(what):
    return _fo('with_operation', what)


EXTENDS = {
    'shellSolid': ({'at': AT, 'side': STR, 'thicknessAt': AT, 'thicknesses': 'List<Length>', 'tangent': B}, _fo('shell_wrap')),
    # extrude family: operation (new | join | cut | intersect with targets), and the extent options
    'extrudeSymmetric': (OPERATION, _op('Extrude both ways')),
    'extrudeTwoSides': (OPERATION, _op('Extrude two sides')),
    'extrudeToPlane': ({**OPERATION, 'startOffset': L}, _both(_fo('offset_wrap'), _op('Extrude to plane'))),
    'extrudeDrafted': ({**OPERATION, 'distance2': L, 'angle2': A}, _both(_fo('drafted_wrap'), _op('Extrude drafted'))),
    'extrudeThin': ({**OPERATION, 'side': STR, 'wall2': L}, _both(_fo('thin_wrap'), _op('Extrude thin'))),
    'extrudeToFace': ({**OPERATION, 'offset': L}, _op('Extrude to face')),
    'cutToFace': ({'offset': L}, lambda impl: impl),
    # revolve, sweep, loft, pipe, coil
    'revolveProfile': ({**OPERATION, 'angle2': A, 'symmetric': B}, _both(_fo('revolve_wrap'), _op('Revolve'))),
    'sweepProfile': (OPERATION, _op('Sweep')),
    'loftSketches': (OPERATION, _op('Loft')),
    'loftOptions': ({**OPERATION, 'startTangent': L, 'endTangent': L, 'startDirection': STR, 'endDirection': STR, 'startVector': 'Point', 'endVector': 'Point'}, _op('Loft')),
    'pipeAlongCurve': ({**OPERATION, 'diameter': L, 'wall': L}, _both(_fo('pipe_wrap'), _op('Pipe'))),
    'coilSolid': ({**OPERATION, 'drive': STR, 'height': L, 'place': STR, 'diameter': L}, _both(_fo('coil_wrap'), _op('Coil'))),
    # primitives
    'box': ({**OPERATION, 'anchor': STR}, _both(_fo('box_wrap'), _op('Box'))),
    'cone': ({**OPERATION, 'entry': STR, 'diameterStart': L, 'diameterEnd': L}, _both(_fo('cone_wrap'), _op('Cone'))),
    'torus': (OPERATION, _op('Torus')),
    'wedge': (OPERATION, _op('Wedge')),
    # plastic and fills
    'ribWall': ({**OPERATION, 'direction': STR, 'flip': B}, _both(_fo('rib_wrap'), _op('Rib'))),
    'boundaryFill': (OPERATION, _op('Boundary fill')),
    # hole wizard: the head the counterbore is for, a gap over it, and the hole's own counterbore / countersink sizes (geometry_hardware reads them)
    'holeWizard': (HOLE, lambda impl: impl),
    'holeSeries': (HOLE, lambda impl: impl),
    # chamfer: flip measures the first distance (and the angle) from the other face
    'chamferEdgesTwoDistances': ({'flip': B}, _fo('chamfer_flip_wrap')),
    'chamferEdgesAngle': ({'flip': B}, _fo('chamfer_flip_wrap')),
    # split face by bodies or sketch outlines
    'splitFace': ({'tools': 'List<Solid>', 'profiles': 'List<ClosedProfile>'}, _fo('split_face_wrap')),
    # convert to sheet metal: the panel that stays put (sheet_convert.op_convert_any reads it)
    'sheetConvertAny': ({'fixed': AT}, lambda impl: impl),
    # angle plane: about any line (hinge), or about U / V through a pivot point
    'anglePlane': ({'hinge': 'List<Line>', 'pivot': AT}, _fo('angle_plane_wrap')),
    # reference geometry: plane on a face with an offset, mid plane of two planes, plane through two lines
    'planeFromFace': ({'offset': L}, _fo('plane_from_face_wrap')),
    'midPlane': ({'planes': 'List<Plane>'}, _fo('mid_plane_wrap')),
    'planeThroughEdges': ({'lines': 'List<Line>'}, _fo('through_edges_wrap')),
    'tangentPlane': ({'angle': A}, _fo('tangent_plane_wrap')),
    # Boolean cut and intersect with more tools
    'booleanDifference': ({'tools': 'List<Solid>'}, _fo('difference_tools_wrap')),
    'booleanIntersection': ({'tools': 'List<Solid>'}, _fo('boolean_tools_wrap')),
    # bounding box round several bodies, a margin per side; web from curves; draft pull and neutral face
    'boundingSolid': ({'solids': 'List<Solid>', 'margins': 'List<Length>'}, _fo('bounding_wrap')),
    'web': ({'paths': 'List<Curve>'}, _fo('web_wrap')),
    'draftFaces': ({'pull': 'List<Real>', 'neutralAt': AT}, _fo('draft_wrap')),
    # fillet law: where along the edge each radius holds (geometry_laws reads it)
    'filletLaw': ({'positions': 'List<Real>'}, lambda impl: impl),
    # threads: forms, starts, tip chamfer
    'threadedRod': ({'form': STR, 'starts': 'Integer', 'chamfer': STR}, lambda impl: _tf('rod_wrap')(impl)),
}

KERNEL_OPS = {
    'pointOnCurve': ({'curve': 'Curve', 'fraction': 'Real'}, {'point': 'Point', 'direction': 'List<Real>', 'distance': L}, {'curve': 'inputs.curve', 'fraction': 'inputs.fraction'},
                     _call(FO, 'op_point_on_curve'), 'The point a fraction of the way along any curve (by length), and the curve direction there'),
    'pointOnFace': ({'solid': S, 'at': AT, 'u': 'Real', 'v': 'Real'}, {'point': 'Point', 'normal': 'List<Real>'},
                    {name: 'inputs.' + name for name in ('solid', 'at', 'u', 'v')}, _call(FO, 'op_point_on_face'),
                    'A point lying on a face of a solid, slid across it by u and v (0 to 1), and the face normal there'),
    'splitBySurfaces': ({'solid': S, 'surfaces': 'List<Surface>', 'paths': 'List<Curve>', 'plane': P}, {'solid': S, 'parts': 'List<Solid>', 'count': 'Integer'},
                        {name: 'inputs.' + name for name in ('solid', 'surfaces', 'paths', 'plane')}, _call(FO, 'op_split_by_surfaces'),
                        'Open CASCADE BRepAlgoAPI_Splitter: a solid cut into pieces by surfaces, or by open lines swept along a plane normal right through it'),
    'threadOnFace': ({'solid': S, 'at': AT, 'size': STR, 'pitch': STR, 'form': STR, 'starts': 'Integer', 'length': L, 'offset': L, 'reverse': B,
                      'hand': STR, 'detail': STR}, {'solid': S},
                     {name: 'inputs.' + name for name in ('solid', 'at', 'size', 'pitch', 'form', 'starts', 'length', 'offset', 'reverse', 'hand', 'detail')},
                     _call('geometry_thread_forms', 'op_thread_on_face'),
                     'A thread on an existing cylinder face: external on a shaft, internal in a bore (ISO, inch, trapezoidal, Acme or buttress, one or more starts)'),
}

BUILDERS = {
    'p11_shell': _call(FO, 'make_shell'),
    'p11_thin_extrude': _call(FO, 'make_thin_extrude'),
    'p11_form_rod': _call('geometry_thread_forms', 'make_form_rod'),
    'p11_chamfer_flip': _call(FO, 'make_chamfer_flip'),
    'p11_split_face': _call(FO, 'make_split_face'),
    'p11_split_surfaces': _call(FO, 'make_split_surfaces'),
    'p11_split_piece': _call(FO, 'make_split_piece'),
    'p11_draft': _call(FO, 'make_draft'),
    'p11_face_thread': _call('geometry_thread_forms', 'make_face_thread'),
}
