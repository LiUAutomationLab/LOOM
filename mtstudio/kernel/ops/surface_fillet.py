"""Work package P16, Surface Fillet (SolidCraft SC092): a rolling-ball fillet between a face of one body and a face of another, separate body
that meets or crosses it, with trim both | first | none. Geometry lives in geometry_surface_fillet."""


def _call(function):
    def run(raw):
        return getattr(__import__('mtstudio.kernel.geometry_surface_fillet', fromlist=['x']), function)(raw)
    return run


P, L, STR, SURF, S = 'Point', 'Length', 'String', 'Surface', 'Solid'

KERNEL_OPS = {
    'surfaceFillet': ({'surfaceA': SURF, 'solidA': S, 'atA': P, 'surfaceB': SURF, 'solidB': S, 'atB': P, 'radius': L, 'trim': STR},
                      {'surface': SURF, 'fillet': SURF},
                      {name: 'inputs.' + name for name in ('surfaceA', 'solidA', 'atA', 'surfaceB', 'solidB', 'atB', 'radius', 'trim')},
                      _call('op_surface_fillet'),
                      'Rolling-ball fillet (BRepFilletAPI_MakeFillet on the general-fused, sewn faces) between a face of one surface and a face of '
                      'another that meets or crosses it; trim both | first | none'),
    'surfaceFilletSolids': ({'solidA': S, 'atA': P, 'solidB': S, 'atB': P, 'radius': L, 'trim': STR}, {'solid': S, 'fillet': SURF},
                            {name: 'inputs.' + name for name in ('solidA', 'atA', 'solidB', 'atB', 'radius', 'trim')},
                            _call('op_surface_fillet_solids'),
                            'Rolling-ball fillet between a face of one solid and a face of another that crosses it: the fused solid filleted '
                            '(both), the first solid with the fillet added (first) or the fillet material alone (none)'),
}

BUILDERS = {'p16_surface_fillet': lambda s: __import__('mtstudio.kernel.geometry_surface_fillet', fromlist=['x']).make_solid_fillet(s)}
