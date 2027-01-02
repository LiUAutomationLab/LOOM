"""Work package P13: SolidCraft options on the Assemble and Manage features (tools/feature_gaps/options_gaps.py). The joints, couplings and
exploded views get optional inputs (EXTENDS: the names, and so every saved model, stay; every new input's default keeps today's result);
the geometry is in mtstudio.kernel.geometry_joint_options. Material and appearance options are in geometry_appearance_options."""


def _jo(name):
    def wrap(impl):
        from mtstudio.kernel import geometry_joint_options
        from mtstudio.kernel.mate_notes import told
        apply = told(getattr(geometry_joint_options, name)(impl))
        if name not in ('frame_wrap', 'origin_joint_wrap', 'as_built_wrap', 'gear_wrap', 'cam_wrap'):
            return apply
        def joint(raw):
            result = apply(raw)
            if name == 'frame_wrap':   # a frame joint gives the part (solid) and every body it moved (solids): see geometry_joint_options.frame_wrap
                result = result if isinstance(result, dict) and 'solids' in result else {'solid': result, 'solids': [result]}
            part = raw.get('solid') or (raw.get('solids') or [{}])[0]
            if str((part.get('properties') or {}).get('Grounded', '')).lower() in ('yes', 'true'):
                from mtstudio.kernel.geometry_mechanism import moves_of
                before = moves_of(part)[0]
                after = moves_of(result.get('solid', result))[0]
                if any(abs(after.Value(i, j) - before.Value(i, j)) > 1e-9 for i in range(1, 4) for j in range(1, 5)):
                    raise ValueError('This component is grounded. Choose it as the fixed part or turn off Grounded before driving it.')
            return result
        return joint
    return wrap


def _ao(name):
    def wrap(impl):
        from mtstudio.kernel import geometry_appearance_options
        return getattr(geometry_appearance_options, name)(impl)
    return wrap


def _call(module, name):
    def run(raw):
        import importlib
        return getattr(importlib.import_module(f'mtstudio.kernel.{module}'), name)(raw)
    return run


S, P, STR, B, R, L, A, I = 'Solid', 'Point', 'String', 'Boolean', 'Real', 'Length', 'Angle', 'Integer'
FRAME_OPTIONS = {'parent': S, 'fromEntity': STR, 'toEntity': STR, 'relation': STR, 'flip': B, 'axisEnds': STR, 'toFrame': STR, 'fromFrame': STR}
LINE_OPTIONS = {'parents': 'List<Solid>'}      # the joints a mate line writes (fix, hinge, slide): the bodies of a parent made of several
FRAME_JOINTS = ('rigidJoint', 'revoluteJoint', 'sliderJoint', 'cylindricalJoint', 'ballJoint', 'planarJoint', 'pinSlotJoint', 'universalJoint')
BALL = {'tilt': A, 'heading': A, 'spin': A, 'coneAngle': A, 'spinMin': A, 'spinMax': A}
PLANAR = {'offsetX': L, 'offsetY': L, 'offsetXMin': L, 'offsetXMax': L, 'offsetYMin': L, 'offsetYMax': L}
PIN_SLOT = {'slotX': R, 'slotY': R, 'slotZ': R}
MAPS = dict.fromkeys(('baseColorMap', 'roughnessMap', 'metalnessMap', 'normalMap'), STR)

EXTENDS = {
    # solids: a part made of several bodies (a welded frame and its beads, a wheel and its tyre, each with its own material) moved as one by the
    # joint; the output solids is every body as the joint placed it (solid is the first). RoadBike build, finding F2.
    **{name: ({**FRAME_OPTIONS, 'solids': 'List<Solid>'}, _jo('frame_wrap'), {'solids': 'List<Solid>'}) for name in FRAME_JOINTS},
    **{name: ({**FRAME_OPTIONS, **LINE_OPTIONS, 'solids': 'List<Solid>'}, _jo('frame_wrap'), {'solids': 'List<Solid>'}) for name in ('rigidJoint', 'revoluteJoint')},
    'sliderJoint': ({**FRAME_OPTIONS, **LINE_OPTIONS, 'solids': 'List<Solid>', 'along': P}, _jo('frame_wrap'), {'solids': 'List<Solid>'}),      # along: two flat faces, slid along an edge of them
    # Mate (MateSolid) takes the same face / edge picks as the joints (tool audit 2026-11-21: click a face or hole on each part); fromSolid is the part
    # the part-side pick lies on when that is not `solid` itself (Mate many: one frame for the whole list). No grounded guard: a component is placed by it
    'mateSolid': ({**FRAME_OPTIONS, 'fromSolid': S, 'solids': 'List<Solid>'}, _jo('mate_frame_wrap'), {'solids': 'List<Solid>'}),
    'originJoint': ({'relation': STR, **BALL, **PLANAR, **PIN_SLOT}, _jo('origin_joint_wrap')),
    'jointOrigin': ({'snap': STR, 'xx': R, 'xy': R, 'xz': R}, _jo('joint_origin_wrap')),
    'asBuiltJoint': ({'parent': S, 'parentRest': S}, _jo('as_built_wrap')),
    'gearCoupling': ({'driverRadius': L, 'followerRadius': L, 'reverse': B}, _jo('gear_wrap')),
    'camFollower': ({'followerType': STR, 'followerRadius': L, 'flip': B, 'profile': 'ClosedProfile', 'curves': 'List<Curve>',
                     'camAt': 'List<Point>'}, _jo('cam_wrap')),
    'explodeSolid': ({'dx': R, 'dy': R, 'dz': R, 'distance': L, 'step': I, 'progress': R, 'shown': B, 'trail': B, 'turn': A, 'turnNx': R, 'turnNy': R, 'turnNz': R},
                     _jo('explode_wrap')),
    'assignMaterial': ({'density': R, 'colour': STR, 'opacity': R}, _ao('material_wrap')),
    'faceAppearance': ({'opacity': R, 'finish': STR, 'selector': STR, **MAPS}, _ao('face_appearance_wrap')),
    'placeSolid': ({'axis': 'Line', 'space': STR, 'moveGrounded': B}, _ao('place_wrap')),
    'setProperty': ({'when': B, 'skipEmpty': B}, _ao('property_wrap')),
}

MATE_FRAME = {'fromPoint': P, 'fromNx': R, 'fromNy': R, 'fromNz': R, 'toPoint': P, 'toNx': R, 'toNy': R, 'toNz': R, 'angle': A, 'offset': L}

KERNEL_OPS = {
    'mateSolids': ({'solids': 'List<Solid>', **MATE_FRAME, **FRAME_OPTIONS, 'fromSolid': S}, {'mated': 'List<Solid>'},
                   {key: 'inputs.' + key for key in ('solids', *MATE_FRAME, *FRAME_OPTIONS, 'fromSolid')}, _call('geometry_joint_options', 'mate_solids'),
                   'Mate many: a list of parts put onto the parent frame by one frame, typed or snapped onto a face, hole or edge picked on one of them'),
    'standardPart': ({'family': STR, 'size': STR, 'length': L, 'axis': 'Line', 'material': STR}, {'solid': S},
                     {key: 'inputs.' + key for key in ('family', 'size', 'length', 'axis', 'material')}, _call('geometry_standard_parts', 'standard_part'),
                     'A standard part along an axis line: an ISO 2338 parallel dowel pin or an ISO 15 deep groove ball bearing (series 60, 62), with its part number'),
    'explodeTrail': ({'solid': S, 'exploded': S}, {'line': 'Line', 'length': L}, {'solid': 'inputs.solid', 'exploded': 'inputs.exploded'},
                     _call('geometry_joint_options', 'explode_trail'),
                     'The trail of an exploded part: a line from the middle of the part as designed to the middle of it exploded'),
    'bodyAppearance': ({'solid': S, 'colour': STR, 'opacity': R, **MAPS}, {'solid': S}, {key: 'inputs.' + key for key in ('solid', 'colour', 'opacity', *MAPS)},
                       _call('geometry_appearance_options', 'body_appearance'),
                       'A colour and an opacity on a whole part or component (the material and its density stay): drawn so in the 3D view and in exports'),
}

BUILDERS = {'p13_standard_part': _call('geometry_standard_parts', 'make_part')}
