"""Curves by control points, rebuilt, and moved over a skin (geometry_curve_shape.py)."""


def _call(name):
    def run(raw):
        from mtstudio.kernel import geometry_curve_shape
        return getattr(geometry_curve_shape, name)(raw)
    return run


def _on_skin(raw):
    from mtstudio.kernel.geometry_surface_move import reads_surface
    return reads_surface(('solid', 'surface'))(_call('op_offset_on_surface'))(raw)


C, L, I, B = 'Curve', 'Length', 'Integer', 'Boolean'
CONTROL = {'points': 'List<Point>', 'degree': I, 'weights': 'List<Real>', 'closed': B}
REBUILD = {'curve': C, 'count': I, 'degree': I, 'tolerance': L, 'keepEnds': B}
OFFSET = {'curve': C, 'solid': 'Solid', 'surface': 'Surface', 'distance': L, 'flip': B}


def _routing(names):
    return {name: 'inputs.' + name for name in names}


KERNEL_OPS = {
    'controlCurve': (CONTROL, {'curve': C}, _routing(CONTROL), _call('op_control_curve'), 'A B-spline curve from its control points'),
    'rebuildCurve': (REBUILD, {'curve': C, 'deviation': L, 'count': I}, _routing(REBUILD), _call('op_rebuild_curve'), 'A curve fitted again with few, even control points'),
    'offsetOnSurface': (OFFSET, {'curve': C, 'length': L, 'deviation': L}, _routing(OFFSET), _on_skin, 'A curve moved sideways over a skin by a distance along it'),
}
