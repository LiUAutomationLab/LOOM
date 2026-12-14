"""One Extrude with end conditions per direction, draft per direction, thin and from (Audit PF-001, PF-002, PF-004, 2026-12-08): the
operation of Geometry.Solids.Extrude. Geometry in geometry_extrude_unified; the older extrude and cut operations are not changed."""


def _extrude(raw):
    from mtstudio.kernel.geometry_extrude_unified import op_extrude
    return op_extrude(raw)


def _end(s):
    from mtstudio.kernel.geometry_extrude_unified import make_extrude_end
    return make_extrude_end(s)


S, L, A, B, STR, AT, PL = 'Solid', 'Length', 'Angle', 'Boolean', 'String', 'List<Point>', 'List<Plane>'
INPUTS = {'profile': 'ClosedProfile', 'plane': 'Plane', 'operation': STR, 'targets': 'List<Solid>', 'from': STR, 'fromOffset': L, 'fromPlane': PL,
          'reverse': B, 'end': STR, 'distance': L, 'upTo': 'List<Solid>', 'at': AT, 'vertex': AT, 'toPlane': PL, 'offset': L, 'draft': A,
          'end2': STR, 'distance2': L, 'at2': AT, 'vertex2': AT, 'toPlane2': PL, 'offset2': L, 'draft2': A,
          'thin': B, 'wall': L, 'wallSide': STR, 'wall2': L}

KERNEL_OPS = {
    'extrudeUnified': (INPUTS, {'solid': S}, {name: 'inputs.' + name for name in INPUTS}, _extrude,
                       'One extrude: an end condition per direction (blind, through all, up to next, vertex, face, body or plane, offset from surface, '
                       'mid plane), a draft per direction, a thin wall, a start plane or offset, and new, join, cut or intersect with the targets'),
}

BUILDERS = {'pf1_extrude_end': _end}
