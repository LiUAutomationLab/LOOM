"""Plastic parts, moulds and laminates (gap audit 2026-12-13): lip and groove in two halves (TR-132), boss pair (TR-136), vent in any wall (TR-137), living
hinge (TR-138), mould halves with shut-offs and side cores (TR-142), plies (TR-144)."""
from mtstudio.kernel.ops.wiring import _call, _op

S, P, PS, T, TS, L, A, I = 'Solid', 'Point', 'List<Point>', 'String', 'List<String>', 'Length', 'Angle', 'Integer'
HALVES, MOULD, WALL = 'geometry_plastic_halves', 'geometry_mould_shutoff', 'geometry_plastic_wall'

BUILDERS = {'lip_groove': _call(HALVES, 'make_lip_groove'), 'wall_post': _call(HALVES, 'make_wall_post'), 'mould_shut_half': _call(MOULD, 'make_half'), 'mould_side_core': _call(MOULD, 'make_side_core'),
            'wall_vent': _call(WALL, 'make_vent'), 'hinge_strip': _call(WALL, 'make_hinge_strip')}

KERNEL_OPS = {
    'lipGroovePair': _op({'lipPart': S, 'groovePart': S, 'wall': L, 'height': L, 'clearance': L, 'gap': L, 'side': T}, {'lip': S, 'groove': S},
                         _call(HALVES, 'op_lip_groove_pair'), 'A lip on one half of a case and its groove in the other, along the wall where they touch'),
    'bossPair': _op({'threadPart': S, 'headPart': S, 'at': P, 'size': T, 'wall': L, 'seat': L, 'engagement': L, 'threadHole': L, 'material': T}, {'thread': S, 'head': S, 'screw': S},
                    _call(HALVES, 'op_boss_pair'), 'A screw boss in each half of a case, and the screw'),
    'shutOffHoles': _op({'solid': S, 'plane': 'Plane', 'margin': L, 'openingEdges': PS, 'pins': T}, {'core': S, 'cavity': S}, _call(MOULD, 'op_shut_off_holes'),
                        'The two halves of a mould for a part with openings, each opening closed with a patch'),
    'sideCore': _op({'half': S, 'part': S, 'at': PS, 'margin': L, 'axis': 'Line'}, {'half': S, 'slider': S}, _call(MOULD, 'op_side_core'),
                    'The steel in a side hole taken out of a mould half as a side core that slides out'),
    'anglePin': _op({'slider': S, 'half': S, 'other': S, 'plane': 'Plane', 'angle': A, 'diameter': L, 'travel': L, 'clearance': L}, {'half': S, 'other': S, 'slider': S, 'pin': S},
                    _call('geometry_mould_actions', 'op_angle_pin'), 'A slanted pin that draws a side core out while the mould opens'),
    'mouldLifter': _op({'half': S, 'part': S, 'plane': 'Plane', 'at': PS, 'thickness': L, 'angle': A}, {'half': S, 'lifter': S, 'stroke': L},
                       _call('geometry_mould_actions', 'op_lifter'), 'The steel over an undercut on the inside, as a slanted bar that moves away while the part is pushed out'),
    'plasticVent': _op({'solid': S, 'at': PS, 'shape': T, 'length': L, 'width': L, 'ribs': I, 'ribWidth': L, 'rings': I, 'ringWidth': L, 'angle': A}, {'solid': S, 'openArea': 'Area'},
                       _call(WALL, 'op_vent'), 'A vent with ribs and rings through the wall clicked, and the area that stays open'),
    'livingHinge': _op({'fixed': S, 'moving': S, 'at': PS, 'thickness': L, 'drop': L, 'inset': L, 'angle': A}, {'solid': S, 'shutGap': L}, _call(WALL, 'op_living_hinge'),
                       'Two parts joined by a thin strip that bends, flat or folded'),
    'plyStack': _op({'surface': 'Surface', 'plies': TS, 'side': T}, {'solid': S, 'mass': 'Mass', 'thickness': L}, _call('geometry_plies', 'op_ply_stack'),
                    'A laminate of plies on a surface, with the area and mass of each ply'),
    'plyDrape': _op({'surface': 'Surface', 'at': PS, 'dx': 'Real', 'dy': 'Real', 'dz': 'Real', 'angle': A, 'lockingAngle': A, 'cell': L, 'thickness': L},
                    {'solid': S, 'net': 'Surface', 'profile': 'ClosedProfile', 'maxShear': A, 'area': 'Area'}, _call('geometry_ply_drape', 'op_ply_drape'),
                    'A woven ply laid on a face as a net of threads: the shear of every cell, and the flat shape to cut'),
}
