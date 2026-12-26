"""The layer a raised or cut label leaves on a body's skin (Emboss and Engrave with follow or wrap)."""


def op_skin_band(raw):
    """What lies within `thickness` of the body's skin, outside it or inside, under an outline carried through as `within`. Grown from the whole body where that works; on a free
    form only the skin under the outline is thickened, because such a body seldom takes a growth all over (surfacing audit gap 20)."""
    from mtstudio.kernel.geometry_feature_options import is_free_form
    from mtstudio.kernel.geometry_kernel import _num, _unit, native_solid, run_kernel, shape_of, spec_of
    thickness = _num(raw.get('thickness'), 'thickness', positive=True)
    side = str(raw.get('side') or 'outside').strip().lower()
    if side not in ('outside', 'inside'):
        raise ValueError('side must be outside or inside')
    if not is_free_form(shape_of(raw['solid'])):
        grown = run_kernel('offsetSolid', {'solid': raw['solid'], 'distance': thickness if side == 'outside' else -thickness, 'corners': 'sharp'})['solid']
        if side == 'outside':
            return run_kernel('booleanIntersection', {'target': raw['within'], 'tool': grown})['solid']
        return run_kernel('booleanDifference', {'target': raw['within'], 'tool': grown, 'bodies': 'keep all'})['solid']
    return native_solid({'op': 'skin_band', 'solid': spec_of(raw['solid']), 'within': spec_of(raw['within']), 'normal': _unit([float(c) for c in raw['plane']['normal']], 'plane'),
                         'thickness': thickness, 'side': side})


def make_skin_band(s):
    from mtstudio.kernel.geometry_kernel import build_shape
    from mtstudio.kernel.geometry_thick_varying import skin_band
    return skin_band(build_shape(s['solid']), build_shape(s['within']), s['normal'], s['thickness'], s['side'])


INPUTS = {'solid': 'Solid', 'within': 'Solid', 'plane': 'Plane', 'thickness': 'Length', 'side': 'String'}
KERNEL_OPS = {'skinBand': (INPUTS, {'solid': 'Solid'}, {name: 'inputs.' + name for name in INPUTS}, op_skin_band,
                           'The layer on the skin of a body under an outline: what Emboss adds and Engrave takes away when they follow the face')}
BUILDERS = {'skin_band': make_skin_band}
