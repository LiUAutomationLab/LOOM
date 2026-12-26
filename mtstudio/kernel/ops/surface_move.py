"""Surfaces moved and mirrored, and the curve operations that read a body reading a surface too (geometry_surface_move.py)."""


def _call(name):
    def run(raw):
        from mtstudio.kernel import geometry_surface_move
        return getattr(geometry_surface_move, name)(raw)
    return run


def _reads(*pairs):
    def wrap(impl):
        from mtstudio.kernel.geometry_surface_move import reads_surface
        return reads_surface(*pairs)(impl)
    return wrap


def _routing(*names):
    return {name: 'inputs.' + name for name in names}


SURF, L, R, B = 'Surface', 'Length', 'Real', 'Boolean'
MOVE = {'surface': SURF, 'dx': L, 'dy': L, 'dz': L, 'axis': 'Line', 'angle': 'Angle', 'scale': R, 'about': 'Point'}
MIRROR = {'surface': SURF, 'plane': 'Plane', 'point': 'Point', 'nx': R, 'ny': R, 'nz': R, 'join': B}

KERNEL_OPS = {
    'moveSurface': (MOVE, {'surface': SURF}, _routing(*MOVE), _call('op_move_surface'), 'A surface scaled, turned about an axis and shifted, rebuilt exactly'),
    'mirrorSurface': (MIRROR, {'surface': SURF}, _routing(*MIRROR), _call('op_mirror_surface'), 'The mirror image of a surface across a plane, on its own or sewn to the original'),
}

BUILDERS = {'skin': _call('_make_skin')}      # a surface read in the place of a body; never an output

EXTENDS = {
    'edgeChainCurve': ({'surface': SURF}, _reads(('solid', 'surface'))),
    'sectionCurve': ({'surface': SURF}, _reads(('solid', 'surface'))),
    'isoCurve': ({'surface': SURF}, _reads(('solid', 'surface'))),
    'intersectionCurve': ({'surfaceA': SURF, 'surfaceB': SURF}, _reads(('solidA', 'surfaceA'), ('solidB', 'surfaceB'))),
}
