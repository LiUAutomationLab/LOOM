"""Assemble, motion and robotics operations (work package P4): ball, planar and pin-slot joints, gear / rack and pinion / screw / cam couplings,
joint origins, Constrain, bodies as components, Ground, joint positions and contact sets. The geometry is in
mtstudio.kernel.geometry_mechanism and mtstudio.kernel.geometry_contact."""
from __future__ import annotations


def _routing(*names):
    return {name: 'inputs.' + name for name in names}


def _mechanism(name):
    def run(raw):
        from mtstudio.kernel import geometry_mechanism
        from mtstudio.kernel.mate_notes import told
        return told(getattr(geometry_mechanism, name))(raw)
    return run


def _contact(name):
    def run(raw):
        from mtstudio.kernel import geometry_contact
        return getattr(geometry_contact, name)(raw)
    return run


def _make_body(spec):
    from mtstudio.kernel.geometry_mechanism import make_body
    return make_body(spec)


FRAME = {'solid': 'Solid', 'fromPoint': 'Point', 'fromNx': 'Real', 'fromNy': 'Real', 'fromNz': 'Real', 'toPoint': 'Point', 'toNx': 'Real', 'toNy': 'Real', 'toNz': 'Real'}


def _row(inputs, outputs, implementation, description):
    return (inputs, outputs, _routing(*inputs), implementation, description)


KERNEL_OPS = {
    'ballJoint': _row({**FRAME, 'tilt': 'Angle', 'heading': 'Angle', 'spin': 'Angle', 'coneAngle': 'Angle', 'spinMin': 'Angle', 'spinMax': 'Angle'}, {'solid': 'Solid'},
                      _mechanism('ball_joint'), 'Ball joint: part frame onto parent frame, tilted toward a heading within a cone and spun about its own axis'),
    # audit AS-009 round 3: a Cardan joint, and a part's point run along a path
    'universalJoint': _row({**FRAME, 'angle1': 'Angle', 'angle2': 'Angle', 'limit': 'Angle'}, {'solid': 'Solid'},
                           _mechanism('universal_joint'), 'Universal joint: part frame onto parent frame, turned about two crossed axes through one centre, no spin'),
    'pathMate': _row({'solid': 'Solid', 'fromPoint': 'Point', 'fromNx': 'Real', 'fromNy': 'Real', 'fromNz': 'Real', 'path': 'List<Curve>', 'position': 'Real',
                      'align': 'Boolean', 'flip': 'Boolean', 'pathSolid': 'Solid', 'pathAt': 'List<Point>', 'tangentChain': 'Boolean'}, {'solid': 'Solid'},
                     _mechanism('path_mate'), 'Path mate: the point of the part along a path (a chain of curves) at a position from 0 to 1, its axis along the path when aligned'),
    'planarJoint': _row({**FRAME, 'offsetX': 'Length', 'offsetY': 'Length', 'angle': 'Angle', 'offsetXMin': 'Length', 'offsetXMax': 'Length', 'offsetYMin': 'Length',
                         'offsetYMax': 'Length', 'angleMin': 'Angle', 'angleMax': 'Angle'}, {'solid': 'Solid'},
                        _mechanism('planar_joint'), 'Planar joint: part frame onto a parent plane, slid in the plane and turned about its normal within limits'),
    'pinSlotJoint': _row({**FRAME, 'slotX': 'Real', 'slotY': 'Real', 'slotZ': 'Real', 'angle': 'Angle', 'angleMin': 'Angle', 'angleMax': 'Angle', 'offset': 'Length',
                          'offsetMin': 'Length', 'offsetMax': 'Length'}, {'solid': 'Solid'},
                         _mechanism('pin_slot_joint'), 'Pin-slot joint: a pin that turns about its axis and slides along a slot across it, within limits'),
    'gearCoupling': _row({'solid': 'Solid', 'axis': 'Line', 'driverAngle': 'Angle', 'ratio': 'Real', 'kind': 'String', 'phase': 'Angle'}, {'solid': 'Solid', 'angle': 'Angle'},
                         _mechanism('gear_coupling'), 'Gear coupling: the follower turns about its axis by the driver angle times the tooth ratio, the other way for external gears'),
    'rackPinion': _row({'solid': 'Solid', 'axis': 'Line', 'drive': 'String', 'driverAngle': 'Angle', 'driverOffset': 'Length', 'radius': 'Length',
                        'pitchCircle': 'List<Profile>', 'reverse': 'Boolean'},
                       {'solid': 'Solid', 'offset': 'Length', 'angle': 'Angle'},
                       _mechanism('rack_pinion'), 'Rack and pinion: a rack slides by pitch radius times the pinion angle, or a pinion turns by rack travel over its radius'),
    'screwJoint': _row({'solid': 'Solid', 'axis': 'Line', 'angle': 'Angle', 'pitch': 'Length', 'hand': 'String', 'angleMin': 'Angle', 'angleMax': 'Angle'},
                       {'solid': 'Solid', 'offset': 'Length'},
                       _mechanism('screw_joint'), 'Screw joint: turns about an axis line and advances one pitch per turn, right or left hand, within angle limits'),
    'camFollower': _row({'solid': 'Solid', 'cam': 'Solid', 'camAxis': 'Line', 'camAngle': 'Angle', 'follower': 'Line'}, {'solid': 'Solid', 'lift': 'Length'},
                        _mechanism('cam_follower'), 'Cam follower: slides along its line so that it keeps touching the cam turned by the cam angle'),
    'jointOrigin': _row({'solid': 'Solid', 'at': 'Point', 'name': 'String', 'nx': 'Real', 'ny': 'Real', 'nz': 'Real'}, {'solid': 'Solid', 'point': 'Point'},
                        _mechanism('joint_origin'), 'Joint origin: a named point and axis kept on a part, moving with it, for joints to snap to'),
    'originPoint': _row({'solid': 'Solid', 'name': 'String'}, {'point': 'Point'}, _mechanism('origin_point'),
                        'A joint origin of a part read back where the part is now, as a point with its axis: a tool point to trace or reach with'),
    'originJoint': _row({'solid': 'Solid', 'origin': 'String', 'parent': 'Solid', 'parentOrigin': 'String', 'kind': 'String', 'flip': 'Boolean', 'angle': 'Angle',
                         'angleMin': 'Angle', 'angleMax': 'Angle', 'offset': 'Length', 'offsetMin': 'Length', 'offsetMax': 'Length'}, {'solid': 'Solid'},
                        _mechanism('origin_joint'), 'Joint between two joint origins: the part origin onto the parent origin, rigid, revolute, slider or cylindrical'),
    'constrainSolid': _row({'solid': 'Solid', 'fromPoint': 'Point', 'fromEntity': 'String', 'parent': 'Solid', 'toPoint': 'Point', 'toEntity': 'String', 'kind': 'String',
                            'distance': 'Length', 'angle': 'Angle', 'flip': 'Boolean', 'axisEnds': 'String', 'start': 'List<Real>',
                            'more': 'List<Point>', 'maxDistance': 'Length', 'maxAngle': 'Angle', 'solids': 'List<Solid>', 'parents': 'List<Solid>', 'fromFrame': 'String', 'toFrame': 'String',
                            'toPlane': 'Plane', 'toLine': 'Line', 'lockTurn': 'Boolean', 'about': 'Point'}, {'solid': 'Solid', 'solids': 'List<Solid>'},
                           _mechanism('constrain'), 'Constrain: coincident, distance, angle, parallel, perpendicular, tangent or concentric between picked faces or edges, by the smallest move'),
    'bodyCount': _row({'solid': 'Solid'}, {'solid': 'Solid', 'count': 'Integer'}, _mechanism('body_count'), 'How many separate solid bodies a part has'),
    'bodyOfSolid': _row({'solid': 'Solid', 'index': 'Integer', 'name': 'String'}, {'solid': 'Solid'},
                        _mechanism('body_of_solid'), 'One body of a multi-body part as a component of its own'),
    'groundMove': _row({'solid': 'Solid', 'grounded': 'Solid'}, {'solid': 'Solid'},
                       _mechanism('ground_move'), 'Ground: undo the moves of the grounded part on this part too, so the grounded part stays where it was drawn'),
    'contactSet': _row({'solid': 'Solid', 'solids': 'List<Solid>', 'name': 'String', 'enabled': 'Boolean', 'clearance': 'Length'}, {'solid': 'Solid', 'gap': 'Length', 'contacts': 'Integer'},
                       _contact('contact_set'), 'Contact set: parts that stop each other; an overlap is an error naming the two parts while the set is enabled'),
}

BUILDERS = {'p4_body': _make_body}
