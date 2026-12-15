"""The last joints of the trades (gap audit 2026-12-13, sheet All capabilities, TR rows): rivets, gussets on round tube,
a flange merged with the sheet it reaches, bolted beam joints,
simple welds, bond layers, ladders, handrails and stairs."""


def _call(module, function):
    def run(raw):
        return getattr(__import__('mtstudio.kernel.' + module, fromlist=['x']), function)(raw)
    return run


def _wrap(module, name):
    return lambda impl: getattr(__import__('mtstudio.kernel.' + module, fromlist=['x']), name)(impl)


def _op(inputs, outputs, call, words):
    return inputs, outputs, {key: 'inputs.' + key for key in inputs}, call, words


SOLIDS, S, STR, B, L, AT, I = 'List<Solid>', 'Solid', 'String', 'Boolean', 'Length', 'List<Point>', 'Integer'
BUILDERS = {'rivet': _call('geometry_rivets', 'make_rivet'), 'gusset_round': _call('geometry_gusset_round', 'make_round_gusset'),
            'wall_edge': _call('geometry_sheet_corner', 'make_longer_edge')}
EXTENDS = {
    'gussetAtFaces': ({}, _wrap('geometry_gusset_round', 'round_wrap')),
    'edgeFlange': ({'merge': B}, _wrap('geometry_flange_reach', 'merge_wrap')),
}
BOLTS = {'bolt': STR, 'grade': STR, 'material': STR}
WELD = ({'simple': B}, _wrap('geometry_bond_layer', 'simple_wrap'))
EXTENDS |= {name: WELD for name in ('weldBead', 'weldBeadAtFaces', 'intermittentWeldAtFaces', 'weldAtContact')}
BUILDERS |= {'bond_flat': _call('geometry_bond_layer', 'make_bond_flat'), 'bond_round': _call('geometry_bond_layer', 'make_bond_round')}
CHECKED = {'yieldStrength': 'Real', 'safetyFactor': 'Real'}      # the strength check these tools make of themselves (geometry_strength)
PLACED = {'at': 'Point', 'direction': 'Angle', 'height': L, 'width': L, 'material': STR, **CHECKED}
KERNEL_OPS = {
    'bondLayer': _op({'solid': S, 'faceA': 'Point', 'other': S, 'faceB': 'Point', 'kind': STR, 'product': STR, 'density': 'Real'}, {'solid': S, 'area': 'Area'},
                     _call('geometry_bond_layer', 'op_bond_layer'), 'The glue, braze, solder or sealant between two faces'),
    'ladder': _op({**PLACED, 'rungPitch': L, 'above': L, 'wallGap': L, 'stileSize': STR, 'rungSize': STR, 'cage': B, 'cageStart': L}, {'members': SOLIDS, 'rungs': I, 'spacing': L, 'utilisation': 'Real'},
                  _call('geometry_access', 'op_ladder'), 'A fixed ladder'),
    'handrail': _op({'points': AT, 'closed': B, 'height': L, 'postPitch': L, 'middleRails': I, 'toeBoard': L, 'railSize': STR, 'middleSize': STR, 'material': STR, **CHECKED}, {'members': SOLIDS, 'posts': I, 'utilisation': 'Real'},
                    _call('geometry_access', 'op_handrail'), 'Posts and rails along points on the floor'),
    'stairFlight': _op({**PLACED, 'riser': L, 'going': L, 'stringerDepth': L, 'stringerThickness': L, 'treadThickness': L, 'flights': I, 'turn': STR, 'landing': L},
                       {'members': SOLIDS, 'risers': I, 'riserHeight': L, 'goingUsed': L, 'utilisation': 'Real'}, _call('geometry_access', 'op_stair'), 'A straight stair of one flight, or two with a landing'),
    'endPlateJoint': _op({'member': S, 'endAt': 'Point', 'support': S, 'kind': STR, 'thickness': L, 'width': L, 'rows': I, 'gauge': L, **BOLTS},
                         {'member': S, 'support': S, 'plates': SOLIDS, 'parts': SOLIDS, 'count': I}, _call('geometry_beam_joints', 'op_end_plate_joint'), 'A bolted end plate on a beam'),
    'spliceJoint': _op({'member': S, 'other': S, 'plates': STR, 'flangePlate': L, 'flangeBolts': I, 'gauge': L, 'webPlate': L, 'webBolts': I, 'webRows': I, 'pitch': L, **BOLTS},
                       {'member': S, 'other': S, 'plates': SOLIDS, 'parts': SOLIDS, 'count': I}, _call('geometry_beam_joints', 'op_splice_joint'), 'Two beams joined with bolted plates'),
    'clipAngleJoint': _op({'member': S, 'endAt': 'Point', 'support': S, 'angle': STR, 'rows': I, 'pitch': L, 'gap': L, **BOLTS},
                          {'member': S, 'support': S, 'plates': SOLIDS, 'parts': SOLIDS, 'count': I}, _call('geometry_beam_joints', 'op_clip_angle_joint'), 'A beam web bolted to a support with two angles'),
    'twoSheetCorner': _op({'solid': S, 'faceA': 'Point', 'other': S, 'faceB': 'Point', 'kind': STR, 'gap': L}, {'first': S, 'second': S},
                       _call('geometry_sheet_corner', 'op_sheet_corner'), 'The corner between two separate sheets'),
    'rivets': _op({'joined': SOLIDS, 'at': AT, 'every': B, 'kind': STR, 'rivet': STR, 'material': STR}, {'sheets': SOLIDS, 'parts': SOLIDS, 'count': I},
                  _call('geometry_rivets', 'op_rivets'), 'Solid or blind rivets through sheets, with their holes'),
}
