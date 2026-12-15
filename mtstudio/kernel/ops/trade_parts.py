"""Standard parts and joints of the trades (gap audit 2026-12-13, sheet All capabilities, TR rows): more families of StandardPart, the strength class and
coating of fasteners."""


def _call(module, function):
    def run(raw):
        return getattr(__import__('mtstudio.kernel.' + module, fromlist=['x']), function)(raw)
    return run


def _graded(impl):
    from mtstudio.kernel.geometry_fastener_grades import graded_wrap
    return graded_wrap(impl)


STR = 'String'
def _on_axis(call):
    from mtstudio.kernel.geometry_axis_pick import part_axis_wrap
    return lambda raw: part_axis_wrap(call)(raw)


def _teeth(impl):
    """Gear coupling: the ratio from the two numbers of teeth (TR-093)."""
    def run(raw):
        driver, follower = int(raw.get('driverTeeth') or 0), int(raw.get('followerTeeth') or 0)
        if raw.get('driverSolid'):      # the teeth the two parts carry
            from mtstudio.kernel.geometry_bevel_worm import teeth_of
            read = teeth_of(raw['driverSolid'], 'driving'), teeth_of(raw['solid'], 'following')
            if (driver or follower) and (driver, follower) != read:
                raise ValueError(f'Gear coupling: the parts have {read[0]} and {read[1]} teeth, and {driver} and {follower} are typed: take the typed ones out')
            driver, follower = read
        if not driver and not follower:
            return impl(raw)
        if driver <= 0 or follower <= 0:
            raise ValueError('Gear coupling: give the teeth of both gears, or leave both at 0 and give the ratio')
        return impl({**raw, 'ratio': driver / follower})
    return run


BUILDERS = {'standard_family': _call('geometry_family_shapes', 'make_family'), 'ball_bearing': _call('geometry_family_shapes', 'make_bearing'),
            'key_slot': _call('geometry_shaft_fits', 'make_key_slot'), 'groove_ring': _call('geometry_shaft_fits', 'make_groove_ring'),
            'spur_gear': _call('geometry_gears', 'make_gear'), 'gear_rack': _call('geometry_gears', 'make_rack'), 'helix_spring': _call('geometry_springs', 'make_spring'),
            'belt_loop': _call('geometry_belts', 'make_belt'), 'turned_part': _call('geometry_pulleys', 'make_turned'), 'chain_sprocket': _call('geometry_pulleys', 'make_sprocket'),
            'disc_cam': _call('geometry_cam', 'make_cam'), 'stepped_shaft': _call('geometry_shaft_build', 'make_shaft'), 'spline_cut': _call('geometry_shaft_build', 'make_spline_cut'),
            'disc_spring': _call('geometry_shaft_build', 'make_disc_spring'),
            'bevel_gear': _call('geometry_bevel_worm', 'make_bevel'), 'worm': _call('geometry_bevel_worm', 'make_worm'), 'worm_wheel': _call('geometry_bevel_worm', 'make_wheel'),
            'room_box': _call('geometry_snap_pocket', 'make_room')}
EXTENDS = {
    'fastenerPart': ({'grade': STR, 'coating': STR, 'pastNut': 'Real'}, _graded),
    'standardPart': ({'grade': STR, 'coating': STR, 'detail': STR}, _graded),
    'gearCoupling': ({'driverTeeth': 'Integer', 'followerTeeth': 'Integer', 'driverSolid': 'Solid'}, _teeth),
}
SOLIDS, S, AT, L, R, I, B = 'List<Solid>', 'Solid', 'List<Point>', 'Length', 'Real', 'Integer', 'Boolean'


def _op(inputs, outputs, call, words):
    return inputs, outputs, {key: 'inputs.' + key for key in inputs}, call, words


A, AXIS = 'Angle', {'axis': 'Line', 'axisSolid': S, 'axisAt': AT}
GEAR = {'gearModule': L, 'pressureAngle': A, 'width': L, 'backlash': L, 'angle': A, 'material': STR, **AXIS}
COIL = {'wire': L, 'diameter': L, 'turns': R, 'leftHand': B, 'material': STR, **AXIS}


def _general_joint():
    """The joint with a tick for each way that is free, with the frame inputs of the other joints (AS-063)."""
    from mtstudio.kernel.ops.assemble_options import FRAME_OPTIONS, _jo
    from mtstudio.kernel.ops.joints_motion import FRAME
    ways = {**{f'free{k}': B for k in 'XYZ'}, **{f'turn{k}': B for k in 'XYZ'}, **{f'offset{k}': L for k in 'XYZ'}, **{f'angle{k}': A for k in 'XYZ'}, 'slideMax': L, 'turnMax': A}
    inputs, outputs, routing, call, words = _op({**FRAME, **ways, **FRAME_OPTIONS, 'solids': SOLIDS}, {'solid': S, 'solids': SOLIDS},
                                                _call('geometry_general_joint', 'general_joint'), 'A joint with a tick for each of the six ways a part is free')
    return inputs, outputs, routing, _jo('frame_wrap')(call), words


KERNEL_OPS = {
    'fastenersInHoles': _op({'joined': SOLIDS, 'holeSolid': S, 'holeAt': AT, 'every': B, 'size': STR, 'head': STR, 'washers': STR, 'nut': STR, 'pastNut': R, 'engagement': R,
                             'grade': STR, 'coating': STR, 'material': STR}, {'parts': SOLIDS, 'count': I}, _call('geometry_hole_fasteners', 'op_fasteners_in_holes'),
                            'Screws, washers and nuts for the holes through several parts, sized and long enough from the holes and the parts'),
    'holeThroughParts': _op({'solids': SOLIDS, 'at': AT, 'size': STR, 'fit': STR, 'first': STR, 'last': STR, 'depth': L}, {'parts': SOLIDS, 'count': I},
                            _call('geometry_assembly_machining', 'op_hole_through_parts'), 'One hole through several parts of an assembly, each with its own size'),
    'assemblyCut': _op({'solids': SOLIDS, 'profile': 'ClosedProfile', 'plane': 'Plane', 'depth': L, 'reverse': B, 'tools': SOLIDS}, {'parts': SOLIDS, 'count': I},
                       _call('geometry_assembly_machining', 'op_assembly_cut'), 'A cut across the chosen parts of an assembly, kept out of the part files'),
    'keyJoint': _op({'shaft': S, 'hub': S, 'at': AT, 'length': L, 'material': STR}, {'shaft': S, 'hub': S, 'key': S}, _call('geometry_shaft_fits', 'op_key_joint'),
                    'A parallel key with its slots in shaft and hub'),
    'ringGroove': _op({'solid': S, 'at': AT, 'position': L, 'material': STR}, {'solid': S, 'ring': S}, _call('geometry_shaft_fits', 'op_ring_groove'),
                      'A retaining ring and its groove in a shaft or a bore'),
    'oringGroove': _op({'solid': S, 'at': AT, 'size': STR, 'squeeze': R, 'fill': R, 'position': L, 'material': STR}, {'solid': S, 'ring': S},
                       _call('geometry_shaft_fits', 'op_oring_groove'), 'An O-ring and its groove in a shaft, a bore or a flat face'),
    'spurGear': _op({**GEAR, 'teeth': I, 'shift': R, 'bore': L}, {'solid': S}, _on_axis(_call('geometry_gears', 'op_spur_gear')), 'A spur gear with involute teeth'),
    'gearPair': _op({**GEAR, 'teeth1': I, 'teeth2': I, 'shift1': R, 'shift2': R, 'bore1': L, 'bore2': L, 'toward': A}, {'gears': SOLIDS, 'distance': L, 'driven': A, 'ratio': R},
                    _on_axis(_call('geometry_gears', 'op_gear_pair')), 'Two spur gears that mesh, at their centre distance'),
    'gearRack': _op({**GEAR, 'teeth': I, 'back': L}, {'solid': S}, _on_axis(_call('geometry_gears', 'op_gear_rack')), 'A rack for a spur gear'),
    'bevelGears': _op({**GEAR, 'teeth1': I, 'teeth2': I, 'shaftAngle': A, 'bore1': L, 'bore2': L, 'toward': A}, {'gears': SOLIDS, 'driven': A, 'ratio': R, 'coneDistance': L},
                      _on_axis(_call('geometry_bevel_worm', 'op_bevel_gears')), 'Two bevel gears that mesh, for shafts that cross'),
    'wormGear': _op({**GEAR, 'starts': I, 'teeth': I, 'wormDiameter': L, 'wormLength': L, 'wormBore': L, 'bore': L, 'leftHand': B, 'toward': A}, {'gears': SOLIDS, 'distance': L, 'driven': A, 'ratio': R},
                    _on_axis(_call('geometry_bevel_worm', 'op_worm_gear')), 'A worm and the wheel it turns'),
    'gearRatio': _op({'driver': S, 'follower': S, 'kind': STR}, {'ratio': R}, _call('geometry_bevel_worm', 'op_gear_ratio'), 'The ratio of two gears, read from the teeth of the parts'),
    'compressionSpring': _op({**COIL, 'free': L, 'length': L, 'ends': STR, 'startSolid': S, 'startAt': AT, 'endSolid': S, 'endAt': AT},
                             {'solid': S, 'rate': R, 'load': R, 'length': L}, _on_axis(_call('geometry_springs', 'op_compression_spring')),
                             'A compression spring with its ends, rate and load'),
    'extensionSpring': _op({**COIL, 'length': L}, {'solid': S, 'rate': R, 'load': R, 'length': L}, _on_axis(_call('geometry_springs', 'op_extension_spring')),
                           'An extension spring with hooks, its rate and load'),
    'torsionSpring': _op({**COIL, 'leg': L, 'turn': A}, {'solid': S, 'rate': R, 'moment': R}, _on_axis(_call('geometry_springs', 'op_torsion_spring')),
                         'A torsion spring with two legs, its rate and moment'),
    'generalJoint': _general_joint(),
    'beltDrive': _op({'pulleys': SOLIDS, 'at': AT, 'kind': STR, 'width': L, 'thickness': L, 'material': STR}, {'belt': S, 'length': L, 'standardLength': L, 'distance': L, 'count': I},
                     _call('geometry_belts', 'op_belt_drive'), 'A belt or a chain round wheels, with its length and the nearest standard one'),
    'pulley': _op({'kind': STR, 'diameter': L, 'teeth': I, 'width': L, 'bore': L, 'material': STR, **AXIS}, {'solid': S}, _on_axis(_call('geometry_pulleys', 'op_pulley')),
                  'A pulley for a V belt, a toothed belt or a flat belt'),
    'chainSprocket': _op({'chain': STR, 'teeth': I, 'bore': L, 'angle': A, 'material': STR, **AXIS}, {'solid': S}, _on_axis(_call('geometry_pulleys', 'op_sprocket')),
                         'A sprocket for an ISO 606 roller chain'),
    'discCam': _op({'angles': 'List<Angle>', 'lifts': 'List<Length>', 'law': STR, 'baseRadius': L, 'follower': STR, 'rollerRadius': L, 'width': L, 'bore': L, 'angle': A, 'material': STR, **AXIS},
                   {'solid': S}, _on_axis(_call('geometry_cam', 'op_disc_cam')), 'A disc cam from a table of angle and lift'),
    'steppedShaft': _op({'diameters': 'List<Length>', 'lengths': 'List<Length>', 'bore': L, 'chamfer': L, 'cornerRadius': L, 'undercut': STR, 'bending': R, 'torque': R, 'material': STR, **AXIS},
                        {'solid': S, 'length': L, 'stress': R, 'peakStress': R}, _on_axis(_call('geometry_shaft_build', 'op_stepped_shaft')), 'A shaft from a list of steps'),
    'splineJoint': _op({'shaft': S, 'hub': S, 'at': AT, 'length': L}, {'shaft': S, 'hub': S}, _call('geometry_shaft_build', 'op_spline_joint'), 'Parallel splines on a shaft and in its hub'),
    'discSpring': _op({'type': STR, 'diameter': L, 'parallel': I, 'series': I, 'travel': L, 'material': STR, **AXIS}, {'discs': SOLIDS, 'load': R, 'length': L, 'count': I},
                      _on_axis(_call('geometry_shaft_build', 'op_disc_spring')), 'A stack of disc springs with its force'),
    'snapPocket': _op({'solid': S, 'hook': S, 'clearance': L}, {'solid': S, 'count': I}, _call('geometry_snap_pocket', 'op_snap_pocket'),
                      'The pocket a snap hook latches into'),
}
