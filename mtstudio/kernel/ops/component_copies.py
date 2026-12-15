"""Component pattern and Component mirror (Geometry.Assembly.ComponentPattern, ComponentMirror): copies that read the part where it stands
(gap audit 2026-12-13). Geometry in geometry_component_copies."""


def _call(name):
    def run(raw):
        from mtstudio.kernel import geometry_component_copies
        return getattr(geometry_component_copies, name)(raw)
    return run


SOLIDS, S, P, AT, STR, R, L = 'List<Solid>', 'Solid', 'Point', 'List<Point>', 'String', 'Real', 'Length'
PATTERN = {'solids': SOLIDS, 'kind': STR, 'count': 'Integer', 'dx': L, 'dy': L, 'dz': L, 'angle': 'Angle', 'axis': 'Line', 'axisSolid': S, 'axisAt': AT, 'centre': P,
           'points': AT, 'from': P, 'holeSolid': S, 'holeAt': AT, 'skip': 'List<Integer>', 'path': 'Curve', 'spacing': L, 'turnWithCurve': 'Boolean', 'flip': 'Boolean'}
MIRROR = {'solids': SOLIDS, 'hand': STR, 'plane': 'Plane', 'faceSolid': S, 'faceAt': AT, 'point': P, 'nx': R, 'ny': R, 'nz': R, 'offset': L}

KERNEL_OPS = {
    'componentPattern': (PATTERN, {'copies': SOLIDS}, {key: 'inputs.' + key for key in PATTERN}, _call('op_component_pattern'),
                         'Copies of parts where they stand: in a row, round an axis, at points, along a curve or in every like hole of a part; they follow the first'),
    'componentMirror': (MIRROR, {'images': SOLIDS}, {key: 'inputs.' + key for key in MIRROR}, _call('op_component_mirror'),
                        'The images of parts across a plane or a clicked face: the opposite hand, or the same part copied or turned; they follow the first'),
}
