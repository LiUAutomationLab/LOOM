"""The axis tools take a click for their axis (tool guide audit 2026-11-21, geometry_axis_pick): axisAt, a pick on a round face, a
circular edge or a straight edge of axisSolid, stands in for the axis Line. Added to the existing operations (EXTENDS: names and saved
models stay; with axisAt empty each runs on its axis line as before). Cone also gets a height (0: the axis line's own length). Cylinder
is an MT primitive of mt_compute, which reads the same inputs through geometry_axis_pick.placed_axis. Circular pattern already took
axisSolid + axisAt (P14, through CircularLayout).

Second round (2026-11-23), every other tool with an axis Line: Beam, Coil, Revolve cut, Feature revolve, Revolved rib, the joints
As-built, Gear, Screw, Rack and pinion and Cam (its camAxis, falling back to the cam), Standard part, the ISO fastener parts (Screw,
Bolt, Nut, Washer and Fastener stack pass the click on to FastenerPart), Threaded rod and Revolve surface. A click on the body worked on stands in when no axisSolid is given."""


def _w(name, *args):
    def wrap(impl):
        from mtstudio.kernel import geometry_axis_pick
        found = getattr(geometry_axis_pick, name)
        return (found(*args) if args else found)(impl)
    return wrap


S, AT = 'Solid', 'List<Point>'
AXIS_PICK = {'axisSolid': S, 'axisAt': AT}

EXTENDS = {
    'rotateSolid': (AXIS_PICK, _w('rotate_wrap')),
    'circularFeaturePattern': (AXIS_PICK, _w('feature_pattern_wrap')),
    'cone': ({**AXIS_PICK, 'height': 'Length'}, _w('cone_wrap')),
    'rectBeam': (AXIS_PICK, _w('line_wrap', None)),                        # a beam along the edge clicked (or a round face's axis)
    'coilSolid': (AXIS_PICK, _w('coil_axis_wrap')),
    'revolveCut': (AXIS_PICK, _w('line_wrap', 'solid')),
    'featureRevolve': (AXIS_PICK, _w('line_wrap', 'solid')),
    'revolvedRib': (AXIS_PICK, _w('line_wrap', 'solid')),                  # the round part's own axis: click its hub
    'asBuiltJoint': (AXIS_PICK, _w('line_wrap', 'solid')),
    'gearCoupling': (AXIS_PICK, _w('line_wrap', 'solid')),                 # the follower gear's bore
    'screwJoint': (AXIS_PICK, _w('line_wrap', 'solid')),
    'rackPinion': (AXIS_PICK, _w('line_wrap', 'solid')),                   # the rack's edge it slides along, or the pinion's bore
    'camFollower': ({**AXIS_PICK, 'followerAt': AT}, _w('cam_wrap')),      # the cam's bore; the follower's own axis (click the follower)
    'standardPart': (AXIS_PICK, _w('part_axis_wrap')),
    'fastenerPart': (AXIS_PICK, _w('part_axis_wrap')),                    # ISO screw, bolt, nut, washer and the Fastener stack pass the click on
    'threadedRod': (AXIS_PICK, _w('part_axis_wrap')),
    'revolveSurface': (AXIS_PICK, _w('line_wrap', None)),
    # third round: the plane square to an axis (a click on a shaft), the spun outline (on the solid itself unless axisSolid is given), Place about a hinge
    'perpendicularPlane': (AXIS_PICK, _w('line_wrap', None)),
    'spunProfile': (AXIS_PICK, _w('line_wrap', 'solid')),
    'placeSolid': (AXIS_PICK, _w('click_or_line_wrap', 'solid')),
}
