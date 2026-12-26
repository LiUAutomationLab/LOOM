"""A scan made ready for a clean surface: holes filled, lined up, a SubD body fitted over it (geometry_scan_tools.py)."""


def _call(name):
    def run(raw):
        from mtstudio.kernel import geometry_scan_tools
        return getattr(geometry_scan_tools, name)(raw)
    return run


S, L = 'Surface', 'Length'
FILL = {'mesh': S, 'most': L}
ALIGN = {'mesh': S, 'rest': 'Boolean'}
FIT = {'mesh': S, 'countX': 'Integer', 'countY': 'Integer', 'countZ': 'Integer'}


def _routing(names):
    return {name: 'inputs.' + name for name in names}


KERNEL_OPS = {
    'meshFillHoles': (FILL, {'surface': S}, _routing(FILL), _call('op_mesh_fill_holes'), 'The holes of a mesh closed by smooth patches'),
    'meshAlign': (ALIGN, {'surface': S}, _routing(ALIGN), _call('op_mesh_align'), 'A mesh turned so its longest direction lies along X and its thinnest along Z'),
    'subdFromMesh': (FIT, {'solid': 'Solid', 'points': 'List<Point>', 'faces': 'List<Integer>', 'deviation': L}, _routing(FIT), _call('op_subd_from_mesh'),
                     'A SubD body with a box cage pulled onto a closed scan'),
}
